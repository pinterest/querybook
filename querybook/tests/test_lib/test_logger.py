from datetime import datetime
import io
import json
import logging
import sys
import uuid

from env import QuerybookSettings, get_env_config
from lib.logger import JsonFormatter, get_formatter, get_logger


def _make_unique_logger_name():
    return f"test_logger_{uuid.uuid4().hex}"


def test_get_formatter_default_text(monkeypatch):
    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", None)
    formatter = get_formatter()
    assert not isinstance(formatter, JsonFormatter)

    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", "text")
    formatter = get_formatter()
    assert not isinstance(formatter, JsonFormatter)


def test_get_formatter_json(monkeypatch):
    for value in ("json", "JSON", " Json "):
        monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", value)
        formatter = get_formatter()
        assert isinstance(formatter, JsonFormatter)


def test_json_logger_output(monkeypatch):
    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", "json")
    monkeypatch.setattr(QuerybookSettings, "LOG_LOCATION", None)
    monkeypatch.setattr(QuerybookSettings, "PRODUCTION", False)

    stream = io.StringIO()
    logger_name = _make_unique_logger_name()
    logger = get_logger(logger_name)
    try:
        stream_handlers = [
            h for h in logger.handlers if isinstance(h, logging.StreamHandler)
        ]
        assert len(stream_handlers) == 1
        assert stream_handlers[0].stream is sys.stdout
        stream_handlers[0].setStream(stream)

        logger.info("hello %s", "world", extra={"query_id": 42})

        output = stream.getvalue().strip()
        payload = json.loads(output)
        assert payload["level"] == "INFO"
        assert payload["name"] == logger_name
        assert payload["message"] == "hello world"
        assert payload["query_id"] == 42
        datetime.fromisoformat(payload["timestamp"])
    finally:
        logger.handlers.clear()


def test_json_logger_exception_and_stack_info(monkeypatch):
    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", "json")
    monkeypatch.setattr(QuerybookSettings, "LOG_LOCATION", None)

    stream = io.StringIO()
    logger_name = _make_unique_logger_name()
    logger = get_logger(logger_name)
    try:
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler):
                handler.setStream(stream)

        try:
            raise ValueError("boom")
        except ValueError:
            logger.exception("something failed", stack_info=True)

        payload = json.loads(stream.getvalue().strip())
        assert payload["level"] == "ERROR"
        assert payload["message"] == "something failed"
        assert "ValueError: boom" in payload["exc_info"]
        assert "Stack (most recent call last):" in payload["stack_info"]
    finally:
        logger.handlers.clear()


def test_json_logger_file_handler(monkeypatch, tmp_path):
    log_file = tmp_path / "querybook.log"
    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", "json")
    monkeypatch.setattr(QuerybookSettings, "LOG_LOCATION", str(log_file))

    logger_name = _make_unique_logger_name()
    logger = get_logger(logger_name)
    try:
        logger.warning("file log entry")
        for handler in logger.handlers:
            handler.flush()
            handler.close()

        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 1
        payload = json.loads(lines[0])
        assert payload["level"] == "WARNING"
        assert payload["name"] == logger_name
        assert payload["message"] == "file log entry"
    finally:
        logger.handlers.clear()


def test_text_logger_output(monkeypatch):
    monkeypatch.setattr(QuerybookSettings, "LOG_FORMAT", None)
    monkeypatch.setattr(QuerybookSettings, "LOG_LOCATION", None)

    stream = io.StringIO()
    logger_name = _make_unique_logger_name()
    logger = get_logger(logger_name)
    try:
        stream_handlers = [
            h for h in logger.handlers if isinstance(h, logging.StreamHandler)
        ]
        assert len(stream_handlers) == 1
        assert stream_handlers[0].stream is sys.stderr
        stream_handlers[0].setStream(stream)

        logger.info("plain text message")
        output = stream.getvalue().strip()
        assert f'] - {logger_name} - INFO    "plain text message"' in output
    finally:
        logger.handlers.clear()


def test_log_format_env_config(monkeypatch):
    monkeypatch.setenv("LOG_FORMAT", "json")
    assert get_env_config("LOG_FORMAT") == "json"
