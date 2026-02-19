# Local Whisper Streaming Backend

This project provides a FastAPI backend running local Whisper model (via `faster-whisper`) with:

- **WebSocket streaming** at `/ws` for real-time transcription
- **HTTP upload** at `/upload` for batch file transcription  
- **Web UI** at `/ui` for live recording with real-time captions

## Use Cases

- **Live Interviews**: Capture audio from Google Meet, Zoom, Teams → real-time captions
- **Meeting Notes**: Automatic transcription for documentation
- **Privacy**: All processing local—no data sent to servers

## Requirements

- Python 3.8+
- FFmpeg (for audio codec support)

## Install

```bash
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

## Run

```bash
# device can be "cpu", "cuda" or include a GPU index such as
# "cuda:0"; the code will split the string and pass the index separately
$env:WHISPER_DEVICE = 'cpu'      # or 'cuda:0' for GPU
$env:WHISPER_MODEL = 'small'     # or 'base', 'tiny'
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open in browser: **http://127.0.0.1:8000/ui**

Click **"Start Recording"** to begin real-time transcription.

## Real-Time Interview Setup

### Capture Meeting Audio

**Option 1: Virtual Audio Cable (Recommended)**

Install:
- **Windows**: [VB-Cable](https://vb-audio.com/Cable/)
- **Mac**: [Soundflower](https://github.com/mattingalls/Soundflower)
- **Linux**: PulseAudio (built-in)

Setup:
1. Set meeting app output → virtual cable
2. Set browser mic input → virtual cable
3. Open UI and click "Start Recording"

**Option 2: Record Microphone Only**

Just use your microphone—good for recording yourself speaking.

### Performance Tips

For real-time interviews, use smaller models:

```bash
$env:WHISPER_MODEL = 'base'    # Recommended for speed/quality
# or 'tiny' for 10x faster, 'small' for better accuracy
```

With GPU:
```bash
$env:WHISPER_DEVICE = 'cuda:0'
```

## API

- `GET /ui` – Web interface
- `POST /upload` – Upload audio file
- `WS /ws` – Stream chunks in real-time

## Test

```bash
python test_ws_client.py audio.mp3
```
