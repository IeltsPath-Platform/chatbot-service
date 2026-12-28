import json

import httpx2 as httpx
import pytest

from chatbot import llm
from chatbot.bot import Bot
from main import print_answer


@pytest.fixture(autouse=True)
def clear_llm_environment(monkeypatch):
    for prefix in ("DEEPSEEK", "LLM"):
        for suffix in ("API_KEY", "BASE_URL", "MODEL"):
            monkeypatch.delenv(f"{prefix}_{suffix}", raising=False)


def use_transport(monkeypatch, handler):
    original_client = llm.openai.OpenAI

    def create_client(**kwargs):
        return original_client(http_client=httpx.Client(transport=httpx.MockTransport(handler)), **kwargs)

    monkeypatch.setattr(llm.openai, "OpenAI", create_client)


@pytest.mark.parametrize("api_key", ["", "   "])
def test_missing_key_reports_configuration_without_calling_api(monkeypatch, api_key, capsys):
    monkeypatch.setenv("DEEPSEEK_API_KEY", api_key)

    def unexpected_client(**kwargs):
        pytest.fail("Không được gọi API khi chưa có khóa.")

    monkeypatch.setattr(llm.openai, "OpenAI", unexpected_client)
    print_answer(Bot(), "False và Not Given khác nhau thế nào?")
    output = capsys.readouterr().out
    assert "Chưa có khóa API" in output
    assert "DEEPSEEK_API_KEY" in output
    assert ".env ở thư mục backend" in output
    assert "docker-compose" not in output


@pytest.mark.parametrize("custom_settings", [False, True])
def test_deepseek_request_uses_configured_key_endpoint_and_model(monkeypatch, custom_settings):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-key")
    if custom_settings:
        monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://deepseek.example/v1")
        monkeypatch.setenv("DEEPSEEK_MODEL", "custom-model")
        monkeypatch.setenv("LLM_API_KEY", "test-legacy-key")
        monkeypatch.setenv("LLM_BASE_URL", "https://legacy.example/v1")
        monkeypatch.setenv("LLM_MODEL", "legacy-model")

    def handle(request):
        expected_url = "https://deepseek.example/v1" if custom_settings else "https://api.deepseek.com"
        assert str(request.url) == f"{expected_url}/chat/completions"
        assert request.headers["authorization"] == "Bearer test-deepseek-key"
        payload = json.loads(request.content)
        assert payload["model"] == ("custom-model" if custom_settings else "deepseek-flash")
        assert payload["messages"] == [
            {"role": "system", "content": "Chỉ dùng bài học."},
            {"role": "user", "content": "Câu hỏi"},
        ]
        return httpx.Response(200, json={"choices": [{"message": {"content": "  Trả lời [1].  "}}]})

    use_transport(monkeypatch, handle)
    assert llm.ask_llm("Chỉ dùng bài học.", "Câu hỏi") == "Trả lời [1]."


def test_blank_new_settings_preserve_legacy_configuration(monkeypatch):
    for suffix, value in (("API_KEY", "test-legacy-key"), ("BASE_URL", "https://legacy.example/v1"), ("MODEL", "legacy-model")):
        monkeypatch.setenv(f"DEEPSEEK_{suffix}", "   ")
        monkeypatch.setenv(f"LLM_{suffix}", value)

    def handle(request):
        assert str(request.url) == "https://legacy.example/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-legacy-key"
        assert json.loads(request.content)["model"] == "legacy-model"
        return httpx.Response(200, json={"choices": [{"message": {"content": "Đã trả lời."}}]})

    use_transport(monkeypatch, handle)
    assert llm.ask_llm("Bài học", "Câu hỏi") == "Đã trả lời."


def test_provider_error_does_not_expose_key_or_error_body(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-private-key")
    use_transport(monkeypatch, lambda request: httpx.Response(
        401, json={"error": {"message": "provider-private-details test-private-key"}}
    ))
    with pytest.raises(llm.LlmUnavailable, match="Không gọi được AI") as error:
        llm.ask_llm("Bài học", "Câu hỏi")
    assert "test-private-key" not in str(error.value)
    assert "provider-private-details" not in str(error.value)


def test_dictionary_works_without_api_key():
    assert Bot().ask("mitigate").kind == "dictionary"
