import base64
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
API_KEY = os.environ.get("API_KEY", "").strip()
MODELS = [
    m.strip()
    for m in os.environ.get("MODELS", "deepseek-chat").split(",")
    if m.strip()
]
# Total time budget for LLM calls (Yandex Dialogs hard timeout is ~3 seconds)
REQUEST_TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "2.8"))
MAX_HISTORY = int(os.environ.get("MAX_HISTORY", "4"))

SYSTEM_PROMPT = os.environ.get(
    "SYSTEM_PROMPT",
    "Ты голосовой ассистент в умной колонке. "
    "Отвечай на русском языке максимально кратко и ёмко — строго 1–2 предложения, "
    "так как текст озвучивается вслух. Без списков, звёздочек, решёток и лишних вступлений.",
)

EXIT_COMMANDS = {"хватит", "выход", "стоп", "пока", "закончили"}


def clean_text(text: str) -> str:
    for ch in ("*", "#", "`"):
        text = text.replace(ch, "")
    text = " ".join(text.split())
    return text[:1024]


def ask_llm(history: list) -> str:
    if not API_KEY or API_KEY.startswith("REPLACE_"):
        return "Мост работает! Осталось добавить API-ключ нейросети в переменные окружения функции."

    url = f"{BASE_URL}/chat/completions"
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history
    deadline = time.monotonic() + REQUEST_TIMEOUT

    for model in MODELS:
        remaining = deadline - time.monotonic()
        if remaining < 0.4:
            break

        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "max_tokens": 160,
                "temperature": 0.5,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {API_KEY}",
                "User-Agent": "alice-llm-bridge/1.0",
                "HTTP-Referer": "https://dialogs.yandex.ru",
                "X-Title": "Alice LLM Bridge",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=remaining) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                answer = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )
                if answer:
                    return clean_text(answer)
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            print(f"HTTP {e.code} for model {model}: {err_body}")
        except Exception as e:
            print(f"Error/timeout for model {model}: {e}")

    return "Нейросеть не успела ответить. Попробуй спросить короче."


def parse_event(event: dict):
    """Supports both HTTP Webhook invocation and native Yandex Dialogs invocation."""
    if not isinstance(event, dict):
        return {}, False

    is_http = "httpMethod" in event or "body" in event
    if not is_http:
        return event, False

    body = event.get("body")
    if isinstance(body, str):
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body).decode("utf-8")
        req = json.loads(body) if body else {}
    elif isinstance(body, dict):
        req = body
    else:
        req = {}
    return req, True


def format_response(payload: dict, is_http: bool):
    if is_http:
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps(payload, ensure_ascii=False),
        }
    return payload


def handler(event, context):
    req, is_http = parse_event(event)
    version = req.get("version", "1.0")

    user_text = req.get("request", {}).get("original_utterance", "").strip()
    is_new_session = req.get("session", {}).get("new", False)
    session_state = req.get("state", {}).get("session", {})
    history = list(session_state.get("history", []))

    # Yandex Dialogs health check
    if user_text.lower() == "ping":
        return format_response(
            {
                "version": version,
                "response": {"text": "pong", "end_session": True},
            },
            is_http,
        )

    if is_new_session and not user_text:
        return format_response(
            {
                "version": version,
                "response": {
                    "text": "Слушаю! Задай вопрос.",
                    "end_session": False,
                },
                "session_state": {"history": []},
            },
            is_http,
        )

    if user_text.lower() in EXIT_COMMANDS:
        return format_response(
            {
                "version": version,
                "response": {
                    "text": "До связи!",
                    "end_session": True,
                },
            },
            is_http,
        )

    history.append({"role": "user", "content": user_text})
    history = history[-MAX_HISTORY:]

    reply_text = ask_llm(history)
    history.append({"role": "assistant", "content": reply_text})

    return format_response(
        {
            "version": version,
            "response": {
                "text": reply_text,
                "end_session": False,
            },
            "session_state": {"history": history[-MAX_HISTORY:]},
        },
        is_http,
    )
