#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube Transcript Extractor (Playlist + Single Video)

Features:
- Python 3.10+
- Playlist mode and single video mode
- Language priority: tr, en
- Manual captions first, then auto captions
- Fallback between yt-dlp and youtube-transcript-api
- Per-video text output with safe filenames
- Optional summary.txt generation
"""

import os
import re
import sys
import time
import random
from datetime import datetime
from typing import Optional, Tuple, List, Dict, Any

try:
    from pytube import Playlist
    from youtube_transcript_api import YouTubeTranscriptApi
    import yt_dlp
except ImportError as e:
    print(f"[ERROR] Missing dependency: {e}")
    print("Install with:")
    print("  pip install -r requirements.txt")
    sys.exit(1)


# ============================================================================
# CONFIGURATION
# ============================================================================

OUTPUT_DIR = "outputs"
PREFERRED_LANGUAGES = ["tr", "en"]
MIN_SLEEP_SECONDS = 1.0
MAX_SLEEP_SECONDS = 2.0
ENABLE_SUMMARY = True

# Optional proxy, for example:
# PROXY_URL = "http://user:pass@proxy.example.com:8080"
PROXY_URL = None


# ============================================================================
# HELPERS
# ============================================================================

def sanitize_filename(title: str) -> str:
    """Return a filesystem-safe filename stem."""
    unsafe_chars = r'[<>:"/\\|?*\'\.\,\!\@\#\$\%\^\&\(\)\[\]\{\}\+\=\~\`]'
    safe_title = re.sub(unsafe_chars, "", title)
    safe_title = re.sub(r"\s+", "_", safe_title)
    safe_title = re.sub(r"_+", "_", safe_title).strip("_")
    if len(safe_title) > 100:
        safe_title = safe_title[:100]
    return safe_title or "video"


def extract_video_id(url: str) -> Optional[str]:
    """Extract video id from common YouTube URL formats."""
    patterns = [
        r"(?:v=|/v/|youtu\.be/)([a-zA-Z0-9_-]{11})",
        r"(?:embed/)([a-zA-Z0-9_-]{11})",
        r"(?:watch\?.*v=)([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def sleep_random() -> None:
    """Sleep between requests to reduce rate-limit pressure."""
    time.sleep(random.uniform(MIN_SLEEP_SECONDS, MAX_SLEEP_SECONDS))


def create_output_directory(dir_path: str) -> bool:
    """Create output directory if it does not exist."""
    try:
        os.makedirs(dir_path, exist_ok=True)
        return True
    except Exception as e:
        print(f"[ERROR] Could not create output directory: {e}")
        return False


def get_video_title(video_url: str, video_id: str) -> str:
    """Fetch video title using yt-dlp."""
    try:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
            if isinstance(info, dict):
                return str(info.get("title", f"Video_{video_id}"))
    except Exception as e:
        print(f"           [WARNING] Could not fetch title, fallback used: {e}")
    return f"Video_{video_id}"


def format_text_with_paragraphs(text: str, line_width: int = 80) -> str:
    """Wrap transcript text into readable paragraphs."""
    import textwrap

    sentences = re.split(r"(?<=[.!?])\s+", text)
    paragraphs: List[str] = []
    current: List[str] = []
    char_count = 0

    for sentence in sentences:
        if not sentence:
            continue
        current.append(sentence)
        char_count += len(sentence)
        if len(current) >= 4 or char_count > 400:
            paragraphs.append(textwrap.fill(" ".join(current), width=line_width))
            current = []
            char_count = 0

    if current:
        paragraphs.append(textwrap.fill(" ".join(current), width=line_width))

    return "\n\n".join(paragraphs)


def merge_transcript_text(transcript_data: Any) -> str:
    """Normalize transcript snippets and return plain formatted text."""
    texts: List[str] = []

    for item in transcript_data:
        text = getattr(item, "text", None)
        if text is None and isinstance(item, dict):
            text = item.get("text", "")
        text = str(text or "").strip()
        if not text:
            continue

        text = text.replace("&amp;", "&")
        text = text.replace("&lt;", "<")
        text = text.replace("&gt;", ">")
        text = text.replace("&quot;", '"')
        text = text.replace("&#39;", "'")
        text = text.replace("\n", " ")
        texts.append(text)

    merged = re.sub(r"\s+", " ", " ".join(texts)).strip()
    return format_text_with_paragraphs(merged) if merged else ""


def parse_json3_subtitle(filepath: str) -> Optional[str]:
    """Parse yt-dlp json3 subtitle file and return formatted text."""
    import json

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        texts: List[str] = []
        events = data.get("events", [])

        for event in events:
            for seg in event.get("segs", []):
                text = str(seg.get("utf8", "")).strip()
                if not text or text == "\\n":
                    continue
                text = text.replace("&amp;", "&")
                text = text.replace("&lt;", "<")
                text = text.replace("&gt;", ">")
                text = text.replace("&quot;", '"')
                text = text.replace("&#39;", "'")
                text = text.replace("\n", " ")
                texts.append(text)

        if not texts:
            return None

        merged = re.sub(r"\s+", " ", " ".join(texts)).strip()
        return format_text_with_paragraphs(merged)
    except Exception:
        return None


def get_transcript_with_ytdlp(video_id: str, languages: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """Try transcript extraction via yt-dlp first."""
    import tempfile

    video_url = f"https://www.youtube.com/watch?v={video_id}"

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": languages,
                "subtitlesformat": "json3",
                "outtmpl": os.path.join(tmpdir, "%(id)s"),
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_url])

            for lang in languages:
                subtitle_file = os.path.join(tmpdir, f"{video_id}.{lang}.json3")
                if os.path.exists(subtitle_file):
                    text = parse_json3_subtitle(subtitle_file)
                    if text:
                        return (text, lang)

            for filename in os.listdir(tmpdir):
                if not filename.endswith(".json3"):
                    continue
                subtitle_file = os.path.join(tmpdir, filename)
                text = parse_json3_subtitle(subtitle_file)
                if text:
                    parts = filename.replace(".json3", "").split(".")
                    lang = parts[-1] if len(parts) > 1 else "auto"
                    return (text, lang)

        return (None, None)
    except KeyboardInterrupt:
        raise
    except Exception:
        return (None, None)


def get_transcript(video_id: str, languages: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """Fetch transcript with yt-dlp fallback to youtube-transcript-api."""
    result = get_transcript_with_ytdlp(video_id, languages)
    if result[0]:
        return result

    try:
        proxies = None
        if PROXY_URL:
            proxies = {"http": PROXY_URL, "https": PROXY_URL}

        ytt_api = YouTubeTranscriptApi(proxies=proxies) if proxies else YouTubeTranscriptApi()

        for lang in languages:
            try:
                transcript_data = ytt_api.fetch(video_id, languages=[lang])
                text = merge_transcript_text(transcript_data)
                if text:
                    return (text, lang)
            except Exception:
                continue

        try:
            transcript_data = ytt_api.fetch(video_id)
            text = merge_transcript_text(transcript_data)
            if text:
                return (text, "en")
        except Exception:
            pass

        return (None, None)
    except KeyboardInterrupt:
        raise
    except Exception:
        return (None, None)


def save_transcript_to_file(filepath: str, title: str, url: str, transcript: str) -> bool:
    """Write transcript to a txt file."""
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"Video Title: {title}\n")
            f.write(f"Video URL: {url}\n")
            f.write(f"{'=' * 60}\n\n")
            f.write(transcript)
        return True
    except Exception as e:
        print(f"    [ERROR] Could not write file: {e}")
        return False


def save_summary(summary_data: List[Dict], output_dir: str) -> None:
    """Write summary report file."""
    summary_path = os.path.join(output_dir, "summary.txt")

    try:
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write("=" * 70 + "\n")
            f.write("YOUTUBE TRANSCRIPT SUMMARY REPORT\n")
            f.write(f"Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 70 + "\n\n")

            success_count = sum(1 for v in summary_data if v["has_transcript"])
            fail_count = sum(1 for v in summary_data if not v["has_transcript"])

            f.write(f"Total Videos: {len(summary_data)}\n")
            f.write(f"Successful : {success_count}\n")
            f.write(f"Skipped    : {fail_count}\n")
            f.write("\n" + "-" * 70 + "\n\n")

            for i, video in enumerate(summary_data, 1):
                status = "OK" if video["has_transcript"] else "SKIPPED"
                f.write(f"{i:03d}. {video['title']}\n")
                f.write(f"     URL: {video['url']}\n")
                f.write(f"     File: {video['filename'] if video['filename'] else 'N/A'}\n")
                f.write(f"     Status: {status}\n")
                if video.get("language"):
                    f.write(f"     Language: {video['language']}\n")
                f.write("\n")

        print(f"\n[INFO] Summary generated: {summary_path}")
    except Exception as e:
        print(f"[ERROR] Could not generate summary: {e}")


def process_single_video(
    video_url: str,
    index: int,
    total_videos: int,
    summary_data: List[Dict],
) -> bool:
    """Process one video and append its result to summary_data."""
    video_info = {
        "title": "Unknown",
        "url": video_url,
        "filename": None,
        "has_transcript": False,
        "language": None,
    }

    try:
        print(f"[{index:03d}/{total_videos:03d}] Processing...")

        video_id = extract_video_id(video_url)
        if not video_id:
            print(f"           [ERROR] Could not extract video id: {video_url}")
            summary_data.append(video_info)
            return False

        video_title = get_video_title(video_url, video_id)
        video_info["title"] = video_title

        print(f"           Title: {video_title}")
        print(f"           ID: {video_id}")

        transcript, language = get_transcript(video_id, PREFERRED_LANGUAGES)
        if transcript is None:
            print(f"           [SKIPPED] {video_title} – transcript not available")
            summary_data.append(video_info)
            return False

        safe_title = sanitize_filename(video_title)
        filename = f"{index:02d}_{safe_title}.txt"
        filepath = os.path.join(OUTPUT_DIR, filename)

        if save_transcript_to_file(filepath, video_title, video_url, transcript):
            print(f"           [SUCCESS] Saved: {filename}")
            print(f"           Language: {language}")
            video_info["filename"] = filename
            video_info["has_transcript"] = True
            video_info["language"] = language
            summary_data.append(video_info)
            return True

        summary_data.append(video_info)
        return False

    except KeyboardInterrupt:
        raise
    except Exception as e:
        print(f"           [ERROR] Unexpected error: {e}")
        summary_data.append(video_info)
        return False


# ============================================================================
# PROCESS FLOWS
# ============================================================================

def process_playlist(playlist_url: str) -> None:
    """Process an entire playlist in order."""
    print("\n" + "=" * 60)
    print("YOUTUBE PLAYLIST TRANSCRIPT EXTRACTOR")
    print("=" * 60)

    if not create_output_directory(OUTPUT_DIR):
        print("[ERROR] Exiting due to output directory error.")
        return

    print(f"\n[INFO] Output directory: {os.path.abspath(OUTPUT_DIR)}")
    print("\n[INFO] Loading playlist...")
    print(f"       URL: {playlist_url}")

    try:
        playlist = Playlist(playlist_url)
        try:
            playlist_title = playlist.title
        except Exception:
            playlist_title = "Unknown Playlist"
        print(f"       Title: {playlist_title}")
    except Exception as e:
        print(f"\n[ERROR] Could not load playlist: {e}")
        return

    try:
        video_urls = list(playlist.video_urls)
        total_videos = len(video_urls)
    except Exception as e:
        print(f"\n[ERROR] Could not fetch video list: {e}")
        return

    if total_videos == 0:
        print("\n[WARNING] No videos found in playlist.")
        return

    print(f"\n[INFO] Found {total_videos} videos.")
    print("\n" + "-" * 60)
    print("STARTING PROCESS")
    print("-" * 60 + "\n")

    success_count = 0
    skip_count = 0
    summary_data: List[Dict] = []

    for index, video_url in enumerate(video_urls, 1):
        is_success = process_single_video(video_url, index, total_videos, summary_data)
        if is_success:
            success_count += 1
        else:
            skip_count += 1

        if index < total_videos:
            sleep_random()

    if ENABLE_SUMMARY:
        save_summary(summary_data, OUTPUT_DIR)

    print("\n" + "=" * 60)
    print("DONE")
    print("=" * 60)
    print(f"\nTotal Videos: {total_videos}")
    print(f"Successful  : {success_count}")
    print(f"Skipped     : {skip_count}")
    print(f"\nFiles saved to: {os.path.abspath(OUTPUT_DIR)}")
    print("=" * 60 + "\n")


def process_single_video_mode(video_url: str) -> None:
    """Process one video URL."""
    print("\n" + "=" * 60)
    print("YOUTUBE VIDEO TRANSCRIPT EXTRACTOR")
    print("=" * 60)

    if not create_output_directory(OUTPUT_DIR):
        print("[ERROR] Exiting due to output directory error.")
        return

    print(f"\n[INFO] Output directory: {os.path.abspath(OUTPUT_DIR)}")
    print(f"[INFO] Video URL: {video_url}\n")

    summary_data: List[Dict] = []
    is_success = process_single_video(video_url, 1, 1, summary_data)

    if ENABLE_SUMMARY:
        save_summary(summary_data, OUTPUT_DIR)

    success_count = 1 if is_success else 0
    skip_count = 0 if is_success else 1

    print("\n" + "=" * 60)
    print("DONE")
    print("=" * 60)
    print("\nTotal Videos: 1")
    print(f"Successful  : {success_count}")
    print(f"Skipped     : {skip_count}")
    print(f"\nFiles saved to: {os.path.abspath(OUTPUT_DIR)}")
    print("=" * 60 + "\n")


# ============================================================================
# ENTRYPOINT
# ============================================================================

def main() -> None:
    """CLI entrypoint with mode selection."""
    print("\n" + "=" * 60)
    print("YOUTUBE TRANSCRIPT EXTRACTOR")
    print("=" * 60)
    print("\nChoose input type:")
    print("1) Playlist")
    print("2) Video")

    try:
        selection = input("\nSelection (1/2): ").strip()
    except KeyboardInterrupt:
        print("\n\n[INFO] Cancelled by user.")
        sys.exit(0)

    if selection not in {"1", "2"}:
        print("\n[ERROR] Invalid selection. Please enter 1 or 2.")
        sys.exit(1)

    try:
        if selection == "1":
            input_url = input("\nPaste YouTube playlist URL: ").strip()
        else:
            input_url = input("\nPaste YouTube video URL: ").strip()
    except KeyboardInterrupt:
        print("\n\n[INFO] Cancelled by user.")
        sys.exit(0)

    if not input_url:
        print("\n[ERROR] URL cannot be empty.")
        sys.exit(1)

    if "youtube.com" not in input_url and "youtu.be" not in input_url:
        print("\n[ERROR] Please provide a valid YouTube URL.")
        sys.exit(1)

    if selection == "1":
        if "list=" not in input_url:
            print("\n[ERROR] This does not look like a playlist URL (missing list=).")
            sys.exit(1)
        process_playlist(input_url)
    else:
        if not extract_video_id(input_url):
            print("\n[ERROR] This does not look like a valid video URL.")
            sys.exit(1)
        process_single_video_mode(input_url)


if __name__ == "__main__":
    main()
