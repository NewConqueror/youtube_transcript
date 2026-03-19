# YouTube Transcript Extractor / YouTube Altyazi Cikarici

A production-style Python script that can process either:
- a YouTube playlist URL
- a single YouTube video URL

Uretim odakli bir Python scripti. Su iki giris tipini destekler:
- YouTube playlist URL
- tek YouTube video URL

## English

### Features
- Menu-based terminal selection:
  - `1) Playlist`
  - `2) Video`
- Iterates all videos in playlist order
- Extracts for each video:
  - `video_id`
  - `video_title`
  - `video_url`
- Transcript fetch order:
  - manual captions first
  - auto-generated captions if manual is not available
  - language priority: `tr`, then `en`
- Removes timestamps and writes plain formatted text
- Creates one `.txt` file per video
- Safe filename generation
- Writes all outputs into `outputs/`
- Logs skipped items as:
  - `[SKIPPED] Video Title – transcript not available`
- Adds random sleep between videos to reduce rate-limit risk
- Optional `summary.txt` (enabled by default)

### Requirements
- Python 3.10+
- Dependencies listed in `requirements.txt`

### Installation

```bash
pip install -r requirements.txt
```

### Run

```bash
python youtube_playlist_transcript.py
```

Then choose mode in terminal:
- `1` for playlist
- `2` for single video

### Notes
- If YouTube returns HTTP 429, wait and retry or use a proxy/VPN.
- You can set proxy in the script with `PROXY_URL`.

## Turkce

### Ozellikler
- Terminalde secim menusu:
  - `1) Playlist`
  - `2) Video`
- Playlist videolarini sirayla isler
- Her video icin sunlari cikarir:
  - `video_id`
  - `video_title`
  - `video_url`
- Altyazi alma sirasi:
  - once manuel altyazi
  - yoksa otomatik altyazi
  - dil onceligi: `tr`, sonra `en`
- Zaman damgalarini temizler, duz ve formatli metin yazar
- Her video icin ayri `.txt` dosyasi olusturur
- Guvenli dosya adi uretir
- Tum ciktilari `outputs/` klasorune yazar
- Atlanan videolari su formatta loglar:
  - `[SKIPPED] Video Title – transcript not available`
- Rate-limit riskini azaltmak icin videolar arasina rastgele bekleme koyar
- Opsiyonel `summary.txt` (varsayilan acik)

### Gereksinimler
- Python 3.10+
- Bagimliliklar `requirements.txt` icinde

### Kurulum

```bash
pip install -r requirements.txt
```

### Calistirma

```bash
python youtube_playlist_transcript.py
```

Ardindan terminalden secim yapin:
- playlist icin `1`
- tek video icin `2`

### Notlar
- YouTube tarafinda HTTP 429 gorurseniz bir sure bekleyin veya proxy/VPN kullanin.
- Script icindeki `PROXY_URL` alanina proxy tanimlayabilirsiniz.
