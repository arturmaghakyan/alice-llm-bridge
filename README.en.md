# Alice LLM Bridge

> **Language:** [Русский](README.md) | **English**

A lightweight, zero-dependency serverless bridge connecting **Yandex Station (Alice)** smart speakers to any **OpenAI-compatible LLM** (DeepSeek, OpenAI, Gemini, OpenRouter, etc.) using official **Yandex Dialogs** and **Yandex Cloud Functions** — no device rooting, firmware downgrade, or external database required.

---

## Key Engineering Highlights

- **Zero external dependencies (`Python 3.12` stdlib only):** Uses `urllib.request` instead of heavy SDKs (`openai` / `pydantic` / `httpx`), cutting cold start latency from ~1.5–2 s down to **~10 ms**.
- **Strict 3-second voice latency budget:** Tracks a shared wall-clock deadline (`REQUEST_TIMEOUT`, default `2.8 s`) across fallback models so responses always arrive before Yandex Dialogs drops the connection.
- **Dual-mode handler:** Automatically handles both **HTTP Webhook** (`statusCode` + JSON `body`, including Base64) and native **Yandex Cloud Function** invocations.
- **Stateless backend, stateful dialogue:** Keeps multi-turn conversation history inside Yandex Dialogs' native `session_state` (no Redis/SQL needed).
- **Provider-agnostic:** Switch between DeepSeek, OpenRouter, ProxyAPI, or any OpenAI-compatible gateway by changing environment variables (`BASE_URL`, `API_KEY`, `MODELS`) without editing code.

---

## Architecture

```mermaid
flowchart LR
    A["Yandex Station (Alice)"] --> B["Yandex Dialogs (Private Skill + session_state)"]
    B --> C["Yandex Cloud Functions (index.py, Python 3.12)"]
    C --> D["OpenAI-Compatible LLM API (DeepSeek / OpenRouter / ProxyAPI)"]
    D --> C
    C --> B
    B --> A
```

---

## Quick Setup

1. **Deploy [`index.py`](index.py) to Yandex Cloud Functions:**
   - Runtime: `Python 3.12` (no `requirements.txt` needed)
   - Entrypoint: `index.handler`
   - Timeout: `5 s` | Memory: `256 MB` | Provisioned instances: `Off` (stays within the 1M calls/month free tier)
   - Enable **Public function** and copy the Invoke URL.
2. **Configure environment variables:**
   - `BASE_URL` — e.g. `https://api.deepseek.com/v1` or `https://openrouter.ai/api/v1`
   - `API_KEY` — your provider API key
   - `MODELS` — comma-separated priority list, e.g. `deepseek-chat`
   - `REQUEST_TIMEOUT` — total LLM time budget in seconds (default `2.8`)
   - `SYSTEM_PROMPT` *(optional)* — custom voice persona / instructions
3. **Create a Private Skill in [Yandex Dialogs](https://dialogs.yandex.ru/developer):**
   - Set **Backend** to **Webhook URL** (paste the Cloud Function URL).
   - Enable **Data Storage** (`Использовать хранилище данных в навыке`) to preserve conversation history.
   - Set **Access** to **Private** (keeps your API key private; passes automated moderation immediately).
   - Use standard Russian dictionary words for the activation name (e.g., `Личный советник`) to avoid ASR misrecognition, fill the 4 required metadata fields, and click **Publish** (wait ~10–15 min for rollout).

For the full Russian step-by-step guide, troubleshooting table, and provider comparison, see [`README.md`](README.md).

---

## License

Released under the [MIT License](LICENSE), provided as-is.
