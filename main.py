
from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import uuid, asyncio, os, random, json

UPLOAD_DIR = "uploads"
OUTPUT_DIR = "outputs"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

templates = Jinja2Templates(directory="templates")
JOB_STATUS = {}

def ocr_pipeline(input_path, context=None):
    return {
        "output_json": {
            "text": f"Extracted text from {os.path.basename(input_path)}",
            "context": context
        },
        "processed": random.choice(["OCR", "AWS Textract", "visLLM"]),
        "confidence": random.randint(75, 98)
    }

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/submit")
async def submit(
    files: list[UploadFile] = File(...),
    optional_text: str = Form(None),
    optional_json: UploadFile = File(None),
    output_format: str = Form("json")
):
    job_id = str(uuid.uuid4())
    JOB_STATUS[job_id] = {"total": len(files), "completed": 0, "files": {}, "output_format": output_format}

    context = optional_text

    if optional_json and optional_json.filename:
        raw = await optional_json.read()
        if raw.strip():
            try:
                context = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                return JSONResponse(
                    status_code=400,
                    content={"error": "Invalid JSON file uploaded"}
                )

    for f in files:
        path = f"{UPLOAD_DIR}/{uuid.uuid4()}_{f.filename}"
        with open(path, "wb") as out:
            out.write(await f.read())

        JOB_STATUS[job_id]["files"][f.filename] = {
            "status": "queued",
            "path": path
        }

        asyncio.create_task(run_pipeline(job_id, f.filename, path, context))

    return {"job_id": job_id}

async def run_pipeline(job_id, filename, path, context):
    JOB_STATUS[job_id]["files"][filename]["status"] = "processing"
    await asyncio.sleep(random.randint(2,4))

    result = ocr_pipeline(path, context)

    out_path = f"{OUTPUT_DIR}/{uuid.uuid4()}.json"
    with open(out_path, "w") as f:
        json.dump(result["output_json"], f)

    JOB_STATUS[job_id]["files"][filename].update({
        "status": "completed",
        "processed": result["processed"],
        "confidence": result["confidence"],
        "output_json": result["output_json"],
        "download": out_path
    })

    JOB_STATUS[job_id]["completed"] += 1

@app.get("/job-status/{job_id}")
def job_status(job_id: str):
    return JOB_STATUS[job_id]

@app.get("/download")
def download(path: str):
    return FileResponse(path, filename=os.path.basename(path))
