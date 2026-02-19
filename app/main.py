import os
import json
import base64
import tempfile
import logging
from fastapi import FastAPI, WebSocket, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL_SIZE = os.getenv("WHISPER_MODEL", "small")
raw_device = os.getenv("WHISPER_DEVICE", "cpu")
DEVICE_INDEX = None
if ":" in raw_device:
    # e.g. "cuda:0" or "cuda:1"
    parts = raw_device.split(":", 1)
    DEVICE = parts[0]
    try:
        DEVICE_INDEX = int(parts[1])
    except ValueError:
        DEVICE_INDEX = parts[1]
else:
    DEVICE = raw_device


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

model_kwargs = {}
if DEVICE_INDEX is not None:
    model_kwargs["device_index"] = DEVICE_INDEX

model = WhisperModel(MODEL_SIZE, device=DEVICE, **model_kwargs)


@app.get("/")
async def root():
    return {"message": "Whisper streaming backend. WebSocket at /ws, upload at /upload, UI at /ui"}


@app.get("/ui")
async def ui():
    html_path = os.path.join(os.path.dirname(__file__), "..", "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path, media_type="text/html")
    return {"error": "UI not found"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            msg = await ws.receive_text()
            try:
                obj = json.loads(msg)
            except Exception as e:
                logger.error(f"JSON parse error: {e}")
                await ws.send_text(json.dumps({"error": "invalid json"}))
                continue

            if obj.get("type") == "chunk":
                b64 = obj.get("data")
                ext = obj.get("ext", ".wav")
                if not b64:
                    await ws.send_text(json.dumps({"error": "no data"}))
                    continue

                try:
                    audio_bytes = base64.b64decode(b64)
                    logger.info(f"Received chunk: ext={ext}, size={len(audio_bytes)} bytes")
                    
                    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                        tmp.write(audio_bytes)
                        tmp_path = tmp.name

                    try:
                        logger.info(f"Starting transcription of {tmp_path}")
                        segments, info = model.transcribe(tmp_path, beam_size=1, language="en")
                        text = "".join([s.text for s in segments]).strip()
                        logger.info(f"Transcription complete, text length: {len(text)}")
                        if text:
                            await ws.send_text(json.dumps({"text": text}))
                        else:
                            logger.warning("No text detected in audio")
                    except Exception as e:
                        logger.error(f"Transcription error: {e}", exc_info=True)
                        await ws.send_text(json.dumps({"error": str(e)}))
                    finally:
                        try:
                            os.remove(tmp_path)
                        except Exception:
                            pass
                except Exception as e:
                    logger.error(f"Chunk processing error: {e}", exc_info=True)
                    await ws.send_text(json.dumps({"error": str(e)}))

            elif obj.get("type") == "close":
                logger.info("Close requested")
                await ws.close()
                break
            else:
                await ws.send_text(json.dumps({"error": "unknown message type"}))

    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        try:
            await ws.close()
        except Exception:
            pass


@app.post("/upload")
async def upload_audio(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
        raise HTTPException(status_code=400, detail="Unsupported file type")

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        segments, info = model.transcribe(tmp_path, language="en")
        text = "".join([s.text for s in segments])
    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass

    return JSONResponse({"text": text})
