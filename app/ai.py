from os import getenv

from openai import OpenAI, PermissionDeniedError
from dotenv import load_dotenv

load_dotenv()
API_KEY = getenv('API_KEY')
MODEL = getenv('MODEL')
BASE_URL = getenv('BASE_URL')

client = OpenAI(
    base_url=BASE_URL,
    api_key=API_KEY,
)

try:
    r = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "who are u"}],
        max_tokens=300,
    )
    print(r.choices[0].message.content)
    print(r.usage.total_tokens)
except PermissionDeniedError as e:
    print("STATUS:", e.response.status_code)
    print("BODY:", e.response.text)