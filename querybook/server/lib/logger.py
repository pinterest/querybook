from datetime import datetime, timezone
import json
import logging
import sys

from env import QuerybookSettings

_STANDARD_LOG_RECORD_ATTRS = frozenset(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()
) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        timestamp = (
            self.formatTime(record, self.datefmt)
            if self.datefmt
            else datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat()
        )
        log_record = {
            "timestamp": timestamp,
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info and not record.exc_text:
            record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            log_record["exc_info"] = record.exc_text

        if record.stack_info:
            log_record["stack_info"] = self.formatStack(record.stack_info)

        for key, value in record.__dict__.items():
            if key not in _STANDARD_LOG_RECORD_ATTRS and key not in log_record:
                log_record[key] = value

        return json.dumps(log_record, default=str)


def is_json_log_format() -> bool:
    return (QuerybookSettings.LOG_FORMAT or "").strip().lower() == "json"


def get_formatter() -> logging.Formatter:
    if is_json_log_format():
        return JsonFormatter()

    log_format = '[%(asctime)s] - %(name)s - %(levelname)-8s"%(message)s"'
    date_format = "%Y-%m-%d %a %H:%M:%S"
    return logging.Formatter(fmt=log_format, datefmt=date_format)


def get_logger(module):
    log = logging.getLogger(module)

    try:
        formatter = get_formatter()

        stream = sys.stdout if is_json_log_format() else sys.stderr
        log_stream_handler = logging.StreamHandler(stream)
        log_stream_handler.setFormatter(formatter)
        log.addHandler(log_stream_handler)

        if QuerybookSettings.LOG_LOCATION is not None:
            log_file_handler = logging.FileHandler(QuerybookSettings.LOG_LOCATION)
            log_file_handler.setFormatter(formatter)
            log.addHandler(log_file_handler)
    except IOError:
        print("{} not found".format(QuerybookSettings.LOG_LOCATION))
    finally:
        # Avoid debug logs in production
        log.setLevel(logging.INFO if QuerybookSettings.PRODUCTION else logging.DEBUG)

    return log
