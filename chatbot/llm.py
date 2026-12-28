"""Gọi DeepSeek qua API tương thích OpenAI; khóa được đọc từ môi trường."""

import os

import openai


def _setting(name, legacy_name, default=""):
    return os.environ.get(name, "").strip() or os.environ.get(legacy_name, "").strip() or default


class LlmUnavailable(Exception):
    """Không gọi được model. Giống class extends Exception."""


def ask_llm(instructions, question):
    api_key = _setting("DEEPSEEK_API_KEY", "LLM_API_KEY")
    if not api_key:
        raise LlmUnavailable("Chưa có khóa API. Hãy điền DEEPSEEK_API_KEY trong file .env ở thư mục backend.")

    base_url = _setting("DEEPSEEK_BASE_URL", "LLM_BASE_URL", "https://api.deepseek.com")
    model = _setting("DEEPSEEK_MODEL", "LLM_MODEL", "deepseek-flash")
    try:
        with openai.OpenAI(base_url=base_url, api_key=api_key, timeout=120, max_retries=1) as client:
            response = client.chat.completions.create(
                model=model,
                temperature=0,  # 0: trả lời ổn định, ít "sáng tác"
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": question},
                ],
            )
    except openai.OpenAIError as error:
        raise LlmUnavailable("Không gọi được AI. Hãy kiểm tra kết nối, cấu hình API và hạn mức tài khoản.") from error
    return (response.choices[0].message.content or "").strip()
