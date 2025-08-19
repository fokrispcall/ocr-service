from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from typing import List
import pytesseract
from PIL import Image
from pdf2image import convert_from_bytes
import io
import uvicorn
import os
import re

app = FastAPI(title="OCR Service", version="1.0.0")

@app.get("/health")
def health():
    return {"status": "ok"}

def _ocr_image(img: Image.Image, lang: str = "eng") -> str:
    return pytesseract.image_to_string(img, lang=lang)

def _is_pdf(filename: str) -> bool:
    return filename.lower().endswith(".pdf")

@app.post("/ocr")
async def ocr(file: UploadFile = File(...), lang: str = "eng"):
    try:
        content = await file.read()
        texts: List[str] = []
        if _is_pdf(file.filename or ""):
            try:
                pages = convert_from_bytes(content, fmt="png")
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"PDF processing error: {e}")
            for page in pages:
                texts.append(_ocr_image(page, lang=lang))
        else:
            try:
                img = Image.open(io.BytesIO(content))
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Image processing error: {e}")
            texts.append(_ocr_image(img, lang=lang))
        full_text = "\n".join(texts).strip()
        return JSONResponse({"text": full_text})
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\-\s().]{6,}\d)")

@app.post("/extract")
async def extract(file: UploadFile = File(...), lang: str = "eng"):
    ocr_result = await ocr(file=file, lang=lang)
    text = ocr_result.body.decode("utf-8")
    emails = list(set(EMAIL_RE.findall(text)))
    phones = list(set([re.sub(r"[^\d+]", "", p) for p in PHONE_RE.findall(text)]))
    return JSONResponse({"raw_text": text, "emails": emails, "phones": phones})
    
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
