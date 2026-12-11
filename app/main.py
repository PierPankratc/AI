import json
from os import getenv
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel

# BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv()
API_KEY  = getenv("API_KEY")
MODEL    = getenv("MODEL")
BASE_URL = getenv("BASE_URL")
SYSTEM   = "Ты карьерный ассистент разработчика для поиска работы"

DATA = Path('data')
VACANCIES = json.loads((DATA/'vacancies.json').read_text(encoding='utf-8'))
RESUME = (DATA/'resume.md').read_text(encoding='utf-8')

client = OpenAI(
    base_url=BASE_URL, 
    api_key=API_KEY
    )

app = FastAPI()


class ChatRequest(BaseModel):
    messages: list[dict]

class Match(BaseModel):
    score: int
    strengths: list[str]
    gaps: list[str]

class VacancyAnalysis(BaseModel):
    title: str
    company: str
    salary_from: int | None
    salary_to: int | None
    format: str | None
    skills: list
    match: Match

class AnalyzeRequest(BaseModel):
    text: str

@app.post('/api/vacancies/analyze')
def analize_vacancy(req: AnalyzeRequest):
    resp = client.chat.completions.parse(
        model=MODEL,
        max_tokens=1700,
        messages=[{'role': 'user', 'content': 'Разбери вакансию и сравни её с резюме'
                   f'<vacancy>\n{req.text}\n</vacancy>\n\n<resume>\n {RESUME}\n </resume>'}],
        response_format=VacancyAnalysis
    )
    return resp.choices[0].message.parsed

def event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat")
def chat(req: ChatRequest):
    def events():
        try:
            stream = client.chat.completions.create(
                max_tokens=1200,
                model=MODEL,
                messages=[{"role": "system", "content": SYSTEM}, *req.messages],
                stream=True,
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    yield event({"type": "text", "text": delta})
            yield event({"type": "done"})
        except Exception as e:
            yield event({"type": "error", "message": str(e)})

    return StreamingResponse(events(), media_type="text/event-stream")


def get_salary(v: dict):
    SIGN = {"RUB": "₽", "USD": "$", "EUR": "€"}
    s_from = v.get("salary_from")
    s_to   = v.get("salary_to")
    cur    = v.get("currency", "RUB")
    return f'{s_from} - {s_to} {cur}'.replace(',', '')

@app.get('/api/vacancies')
def list_vacancies():
    return [
        {'id':v['id'],
        'title':v['title'],
        "company":v['company'],
        "city":v['city'],
        "format":v['format'],
        "experience": v['experience'],
        "text": v['text'],
        'salary': get_salary(v)} for v in VACANCIES
    ]

@app.get('/api/vacancies/{vac_id}')
def get_vacancy(vac_id: int):
    for v in VACANCIES:
        if v['id'] == vac_id:
            return v
    raise HTTPException(status_code=404, detail='vacancy not found')


@app.get('/api/resume')
def get_resume():
    return {'text': RESUME}


app.mount("/", StaticFiles(directory="web", html=True), name="web")


if __name__ == "__main__":
    uvicorn.run("main:app", port=8000, reload=True)

