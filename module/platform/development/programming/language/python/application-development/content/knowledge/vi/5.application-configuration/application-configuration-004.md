# Phân tích kiểu, kiểm tra hợp lệ và báo lỗi cấu hình khi khởi động

> **Trọng tâm bài học:** Thiết kế ranh giới cấu hình để phân tích kiểu, kiểm tra miền giá trị và quan hệ liên trường trước khi ứng dụng nhận công việc. **Nguyên tắc cốt lõi:** Chỉ tạo Settings khi toàn bộ dữ liệu có hiệu lực đã hợp lệ; nếu có lỗi, báo điều kiện cần sửa mà không tiết lộ bí mật rồi dừng khởi động.

## Mục tiêu học tập

- Phân biệt lỗi phân tích kiểu, lỗi miền giá trị và lỗi quan hệ liên trường qua tên khóa và mã lỗi.
- Thiết kế bộ nạp nhận nguồn dữ liệu tường minh, phân biệt thiếu với rỗng và chỉ tạo Settings bất biến sau khi kiểm tra thành công.
- Áp dụng chính sách Boolean, số hữu hạn, lựa chọn đóng và URL có kiểm tra cấu trúc cho dữ liệu môi trường.
- Xử lý nhiều lỗi độc lập trong một lượt mà không sinh lỗi dây chuyền hoặc làm lộ dữ liệu nhạy cảm.
- Kiểm chứng luồng khởi động bằng kiểm thử cô lập và xác định vị trí kiểm tra trong CLI, WSGI, ASGI hoặc worker nền.

Một ứng dụng Python có thể chạy dưới dạng công cụ dòng lệnh, tác vụ nền hoặc dịch vụ web. Dù điểm vào khác nhau, ứng dụng đều cần trả lời cùng một câu hỏi trước khi làm việc: **cấu hình nhận được có đủ, đúng kiểu và phù hợp với cách chạy hiện tại không?**

Biến môi trường `APP_BIND_PORT=8000` chứa chuỗi ký tự, không phải số nguyên. Chuỗi `APP_DEBUG=false` không tự trở thành giá trị Boolean `False`. Ngay cả khi chuyển kiểu thành công, cổng `80000` vẫn không phải cổng TCP hợp lệ. Nếu bỏ qua các bước này, lỗi cấu hình thường chỉ xuất hiện khi có yêu cầu đầu tiên, khi tác vụ đã lấy thông điệp khỏi hàng đợi hoặc khi một phần tiến trình đã khởi động.

Bài học này xây dựng một ranh giới cấu hình cho ứng dụng Python: nhận dữ liệu thô, chuyển thành mô hình có kiểu, kiểm tra điều kiện và chỉ cho ứng dụng khởi chạy khi tất cả điều kiện bắt buộc đều đạt. Ví dụ dùng thư viện chuẩn để làm rõ cơ chế, không phụ thuộc vào framework web hay thư viện quản lý settings cụ thể.

## 1. Ba công việc khác nhau ở ranh giới cấu hình

### 1.1. Phân tích kiểu: chuỗi này biểu diễn điều gì?

Phân tích kiểu biến dữ liệu bên ngoài thành giá trị Python có ý nghĩa:

- `"8000"` thành `8000` thuộc kiểu `int`.
- `"false"` thành `False` thuộc kiểu `bool`.
- `"2.5"` thành `2.5` thuộc kiểu `float`, theo hợp đồng đơn vị giây.
- `"production"` thành một phần tử của `Enum` môi trường chạy.

Phép chuyển đổi phải có quy tắc rõ ràng. Không nên để mỗi nơi sử dụng cấu hình tự diễn giải chuỗi theo cách riêng.

### 1.2. Kiểm tra hợp lệ: giá trị đã có kiểu có được phép không?

Kiểu đúng chưa đủ:

| Giá trị | Chuyển kiểu | Vấn đề còn lại |
| --- | --- | --- |
| `APP_BIND_PORT=80000` | Thành công: `int` | Ngoài khoảng 1–65535 |
| `APP_WORKERS=0` | Thành công: `int` | Không tạo được worker nào |
| `APP_REQUEST_TIMEOUT_SECONDS=nan` | `float()` chấp nhận | Không phải thời lượng hữu hạn |
| `APP_MODE=production`, `APP_DEBUG=true` | Cả hai đều phân tích được | Vi phạm chính sách môi trường sản xuất |
| `DATABASE_URL=postgresql://db/app` | Có thể phân tích cấu trúc URL | Chưa chứng minh DNS, mạng, tài khoản hay cơ sở dữ liệu hoạt động |

Cần phân biệt kiểm tra từng trường với kiểm tra quan hệ giữa nhiều trường. Ví dụ, yêu cầu có khóa bí mật khi chạy production là một ràng buộc liên trường, không chỉ là kiểm tra kiểu chuỗi.

### 1.3. Báo lỗi: người vận hành cần sửa gì?

Một lỗi hữu ích cho biết:

1. Tên cấu hình cần sửa.
2. Nguồn cấu hình đang xét.
3. Mã lỗi ổn định để kiểm thử hoặc phân loại.
4. Điều kiện mong đợi, không chỉ thông báo nội bộ của thư viện.

Ví dụ:

```text
APP_BIND_PORT [out_of_range; environment]: Phải nằm trong khoảng 1–65535.
APP_DEBUG [incompatible; environment]: Phải là false khi APP_MODE=production.
```

Không cần in giá trị gốc để thông báo có ích. Điều này đặc biệt quan trọng với URL cơ sở dữ liệu, token và khóa ký.

## 2. Thiết kế luồng khởi động

Một trình tự phù hợp là:

```mermaid
flowchart TD
    A["Nguồn cấu hình"] --> B["Hợp nhất độ ưu tiên và giữ nguồn gốc"]
    B --> C["Phân tích kiểu và thu thập lỗi từng trường"]
    C --> D["Kiểm tra miền và quan hệ hợp lệ"]
    D --> E{"Có lỗi cấu hình?"}
    E -->|Có| F["Báo lỗi an toàn qua stderr"]
    F --> G["Thoát khác 0, không tạo tài nguyên"]
    E -->|Không| H["Tạo Settings bất biến"]
    H --> I["Tạo tài nguyên đúng vòng đời"]
    I --> J["Khởi động ứng dụng và nhận công việc"]
```

Nếu sử dụng nhiều nguồn, hãy quyết định thứ tự trước, chẳng hạn giá trị mặc định, tệp cấu hình, biến môi trường rồi tham số CLI. Đây chỉ là một lựa chọn thiết kế, không phải quy tắc chung cho mọi ứng dụng. Kiểm tra kiểu và hợp lệ trên **giá trị có hiệu lực cuối cùng**; nếu không, chương trình có thể kiểm tra giá trị trong tệp rồi lại chạy bằng một biến môi trường chưa được kiểm tra.

Khi có nhiều nguồn, nên giữ cả nguồn gốc của giá trị sau khi hợp nhất. Ví dụ, `APP_BIND_PORT` có hiệu lực từ môi trường thì lỗi phải nói `environment`, không nói tệp TOML. Không dùng toán tử `or` để hợp nhất vì `False`, `0` hoặc chuỗi rỗng có thể là những giá trị được truyền tường minh.

### Phân biệt thiếu, rỗng và sai

- **Thiếu:** khóa không có trong nguồn. Có thể dùng mặc định nếu trường không bắt buộc.
- **Rỗng:** khóa có mặt nhưng giá trị là `""` hoặc chỉ có khoảng trắng. Thường là lỗi triển khai, không nên âm thầm đổi thành mặc định.
- **Sai kiểu hoặc sai miền:** giá trị có mặt nhưng không đáp ứng hợp đồng.

Ví dụ, thiếu `APP_BIND_PORT` có thể dùng cổng 8000. Nhưng `APP_BIND_PORT=""` nên báo lỗi để phát hiện biến môi trường được khai báo thiếu giá trị.

## 3. Những bẫy chuyển kiểu thường gặp

### 3.1. Boolean không dùng `bool(chuỗi)`

```python
bool("false")  # True: đây là chuỗi không rỗng
bool("0")      # True
```

Hãy định nghĩa tập giá trị được chấp nhận, ví dụ `true`, `false`, `1`, `0`, không phân biệt hoa thường. Giá trị như `maybe` phải là lỗi, không được tự hiểu là `False`. Nếu muốn hỗ trợ `yes/no` hoặc `on/off`, thêm chúng vào hợp đồng, tài liệu và kiểm thử cùng lúc.

### 3.2. Số cần cả cú pháp, miền giá trị và đơn vị

Số nguyên biểu diễn cổng không nên nhận `"8000.0"`. Số thực biểu diễn thời lượng phải hữu hạn và dương. Tên `APP_REQUEST_TIMEOUT_SECONDS` rõ hơn `APP_TIMEOUT`, vì người cấu hình không phải đoán đơn vị là giây hay mili giây.

`float("nan")` và `float("inf")` không ném `ValueError`. Đặc biệt, phép so sánh với NaN không hoạt động như nhiều người mong đợi, vì vậy phải kiểm tra `math.isfinite()` trước khi kiểm tra khoảng.

Đừng dùng `assert port <= 65535` để xác thực dữ liệu bên ngoài. Python có thể bỏ các lệnh `assert` khi chạy chế độ tối ưu; lỗi cấu hình phải được kiểm tra bằng nhánh điều kiện và ngoại lệ thông thường.

### 3.3. Enum tốt hơn chuỗi tự do cho lựa chọn đóng

Nếu ứng dụng chỉ có `development`, `test`, `production`, hãy xác định ba giá trị này. Lỗi chính tả `prodution` phải bị từ chối, thay vì rơi vào nhánh mặc định development. Tương tự, mức log nên nằm trong tập được hỗ trợ.

### 3.4. Chuỗi không phải lúc nào cũng được cắt khoảng trắng

Có thể chuẩn hóa khoảng trắng quanh tên mức log hoặc số cổng. Với mật khẩu, khóa ký và token, tự động `.strip()` có thể thay đổi bí mật. Một lựa chọn an toàn hơn là giữ nguyên hoặc từ chối khoảng trắng biên theo chính sách đã công bố, thay vì sửa âm thầm.

Tương tự, một danh sách như `APP_ALLOWED_HOSTS=a.example,b.example` cần quy định dấu phân cách, khoảng trắng, phần tử rỗng và giá trị trùng lặp. Nếu phần tử có thể chứa dấu phẩy, một định dạng có cấu trúc như mảng JSON thích hợp hơn việc gọi `.split(",")` tùy tiện.

## 4. Ví dụ hoàn chỉnh: mô hình Settings và bộ thu thập lỗi

**Kịch bản đầu-cuối:** Nhóm vận hành cần một chương trình kiểm tra cấu hình trước khi triển khai dịch vụ Python. Đầu vào là các chuỗi từ môi trường; ca hợp lệ dùng `DATABASE_URL=postgresql://db.example/app`, `APP_BIND_PORT=8010`, `APP_WORKERS=2`, `APP_DEBUG=false`, các khóa còn lại dùng mặc định. Sản phẩm gồm `config.py`, `main.py` và `test_config.py` trình bày ở các phần 4, 5, 8: nạp dữ liệu, tạo Settings có kiểu, báo kết quả hoặc tập hợp lỗi an toàn và trả mã thoát phù hợp, không kết nối mạng trong bộ kiểm tra.

Ví dụ sau dành cho Python 3.10 trở lên. Lưu nội dung mẫu vào `config.py` khi thực hành. Hợp đồng cấu hình của ứng dụng minh họa:

| Khóa | Kiểu sau phân tích | Mặc định khi thiếu | Điều kiện |
| --- | --- | --- | --- |
| `APP_MODE` | `Mode` | `development` | Một trong ba môi trường đã định nghĩa |
| `APP_DEBUG` | `bool` | `false` | Không bật trong production |
| `APP_BIND_HOST` | `str` | `127.0.0.1` | Không rỗng; tên host chưa được phân giải ở bước này |
| `APP_BIND_PORT` | `int` | `8000` | 1–65535 |
| `APP_WORKERS` | `int` | `1` | 1–32 theo chính sách của ví dụ |
| `APP_REQUEST_TIMEOUT_SECONDS` | `float` | `30.0` | Hữu hạn, lớn hơn 0, không quá 300 giây |
| `APP_LOG_LEVEL` | `str` | `INFO` | DEBUG, INFO, WARNING, ERROR hoặc CRITICAL |
| `DATABASE_URL` | `str` đã kiểm tra cấu trúc | Không có | Bắt buộc, URL `postgresql` có host và tên database |
| `APP_SECRET` | `str` | Chuỗi rỗng khi thiếu ngoài production | Production cần tối thiểu 32 ký tự theo chính sách minh họa |

Giới hạn worker, timeout và độ dài bí mật là chính sách của ứng dụng mẫu, không phải giới hạn chung của Python. Độ dài 32 ký tự **không chứng minh bí mật đủ ngẫu nhiên**. Với hệ thống thật, dùng khóa được sinh bằng bộ sinh ngẫu nhiên mật mã và yêu cầu đúng định dạng của thuật toán; không lấy chuỗi mẫu trong bài để bảo vệ dữ liệu.

```python
# config.py
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Mapping, TypeVar
from urllib.parse import urlsplit


class Mode(str, Enum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


@dataclass(frozen=True)
class ConfigIssue:
    key: str
    code: str
    message: str
    source: str = "environment"


class ConfigError(Exception):
    def __init__(self, issues: list[ConfigIssue]) -> None:
        self.issues = tuple(sorted(issues, key=lambda item: (item.key, item.code)))
        # Không đưa giá trị cấu hình vào message hoặc args của ngoại lệ.
        lines = [
            f"{item.key} [{item.code}; {item.source}]: {item.message}"
            for item in self.issues
        ]
        super().__init__("\n".join(lines))


class InvalidValue(Exception):
    """Chỉ chứa mã và thông báo công khai, không chứa dữ liệu gốc."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def parse_integer(raw: str) -> int:
    text = raw.strip()
    if re.fullmatch(r"[+-]?[0-9]+", text) is None:
        raise InvalidValue("invalid_integer", "Phải là số nguyên hệ thập phân.")
    try:
        return int(text, 10)
    except ValueError:
        # Bao gồm trường hợp Python từ chối chuỗi số quá dài.
        raise InvalidValue("invalid_integer", "Phải là số nguyên hệ thập phân.") from None


def parse_boolean(raw: str) -> bool:
    text = raw.strip().lower()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    raise InvalidValue("invalid_boolean", "Chỉ chấp nhận true, false, 1 hoặc 0.")


def parse_finite_float(raw: str) -> float:
    try:
        value = float(raw.strip())
    except ValueError:
        raise InvalidValue(
            "invalid_number", "Phải là số dùng dấu chấm thập phân, đơn vị giây."
        ) from None
    if not math.isfinite(value):
        raise InvalidValue("not_finite", "Phải là số hữu hạn, không phải NaN hay vô cực.")
    return value


def parse_mode(raw: str) -> Mode:
    try:
        return Mode(raw.strip().lower())
    except ValueError:
        raise InvalidValue(
            "invalid_choice", "Chỉ chấp nhận development, test hoặc production."
        ) from None


def parse_log_level(raw: str) -> str:
    value = raw.strip().upper()
    if value not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise InvalidValue(
            "invalid_choice", "Chỉ chấp nhận DEBUG, INFO, WARNING, ERROR hoặc CRITICAL."
        )
    return value


def parse_text(raw: str) -> str:
    return raw.strip()


def parse_secret(raw: str) -> str:
    if raw != raw.strip():
        raise InvalidValue(
            "invalid_secret", "Không được có khoảng trắng ở đầu hoặc cuối bí mật."
        )
    return raw


def parse_database_url(raw: str) -> str:
    message = "Cần URL postgresql có host, tên database và cổng hợp lệ nếu khai báo."
    if any(character.isspace() for character in raw):
        raise InvalidValue("invalid_url", message)
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        port = parts.port  # Truy cập thuộc tính này cũng có thể ném ValueError.
    except ValueError:
        raise InvalidValue("invalid_url", message) from None
    if (
        parts.scheme != "postgresql"
        or not host
        or parts.path in {"", "/"}
        or parts.fragment
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise InvalidValue("invalid_url", message)
    return raw


@dataclass(frozen=True)
class Settings:
    mode: Mode
    debug: bool
    bind_host: str
    bind_port: int
    workers: int
    request_timeout_seconds: float
    log_level: str
    database_url: str = field(repr=False)
    app_secret: str = field(repr=False)


T = TypeVar("T")


class Reader:
    def __init__(self, values: Mapping[str, str]) -> None:
        self.values = values
        self.issues: list[ConfigIssue] = []

    def add(self, key: str, code: str, message: str) -> None:
        self.issues.append(ConfigIssue(key, code, message))

    def has_issue(self, key: str) -> bool:
        return any(item.key == key for item in self.issues)

    def read(
        self,
        key: str,
        parser: Callable[[str], T],
        *,
        default: T,
        required: bool = False,
    ) -> T:
        if key not in self.values:
            if required:
                self.add(key, "missing", "Thiếu cấu hình bắt buộc.")
            return default
        raw = self.values[key]
        if not raw.strip():
            self.add(key, "empty", "Đã khai báo nhưng giá trị rỗng.")
            return default
        try:
            return parser(raw)
        except InvalidValue as error:
            self.add(key, error.code, error.message)
            # Chỉ là giá trị tạm để thu thập tiếp lỗi, không cho phép khởi chạy.
            return default


KNOWN_KEYS = {
    "APP_MODE", "APP_DEBUG", "APP_BIND_HOST", "APP_BIND_PORT",
    "APP_WORKERS", "APP_REQUEST_TIMEOUT_SECONDS", "APP_LOG_LEVEL",
    "DATABASE_URL", "APP_SECRET",
}


def load_settings(values: Mapping[str, str]) -> Settings:
    reader = Reader(values)

    # Chỉ kiểm soát namespace APP_ của ứng dụng, không cấm PATH, HOME, v.v.
    for key in sorted(values):
        if key.startswith("APP_") and key not in KNOWN_KEYS:
            reader.add(key, "unknown", "Tên cấu hình APP_ không được hỗ trợ.")

    mode = reader.read("APP_MODE", parse_mode, default=Mode.DEVELOPMENT)
    debug = reader.read("APP_DEBUG", parse_boolean, default=False)
    host = reader.read("APP_BIND_HOST", parse_text, default="127.0.0.1")
    port = reader.read("APP_BIND_PORT", parse_integer, default=8000)
    workers = reader.read("APP_WORKERS", parse_integer, default=1)
    timeout = reader.read(
        "APP_REQUEST_TIMEOUT_SECONDS", parse_finite_float, default=30.0
    )
    log_level = reader.read("APP_LOG_LEVEL", parse_log_level, default="INFO")
    database_url = reader.read(
        "DATABASE_URL", parse_database_url, default="", required=True
    )
    secret = reader.read("APP_SECRET", parse_secret, default="")

    if not reader.has_issue("APP_BIND_PORT") and not 1 <= port <= 65535:
        reader.add("APP_BIND_PORT", "out_of_range", "Phải nằm trong khoảng 1–65535.")
    if not reader.has_issue("APP_WORKERS") and not 1 <= workers <= 32:
        reader.add("APP_WORKERS", "out_of_range", "Phải nằm trong khoảng 1–32.")
    if not reader.has_issue("APP_REQUEST_TIMEOUT_SECONDS") and not 0 < timeout <= 300:
        reader.add(
            "APP_REQUEST_TIMEOUT_SECONDS", "out_of_range",
            "Phải lớn hơn 0 và không quá 300 giây.",
        )

    # Không kiểm tra liên trường bằng một mode đã phân tích lỗi.
    if not reader.has_issue("APP_MODE") and mode is Mode.PRODUCTION:
        if not reader.has_issue("APP_DEBUG") and debug:
            reader.add(
                "APP_DEBUG", "incompatible", "Phải là false khi APP_MODE=production."
            )
        if not reader.has_issue("APP_SECRET"):
            if not secret:
                reader.add("APP_SECRET", "missing", "Production bắt buộc có khóa bí mật.")
            elif len(secret) < 32:
                reader.add(
                    "APP_SECRET", "too_short", "Production yêu cầu ít nhất 32 ký tự."
                )

    if reader.issues:
        raise ConfigError(reader.issues)

    # Điểm duy nhất tạo mô hình cấu hình được phép đưa vào ứng dụng.
    return Settings(
        mode=mode,
        debug=debug,
        bind_host=host,
        bind_port=port,
        workers=workers,
        request_timeout_seconds=timeout,
        log_level=log_level,
        database_url=database_url,
        app_secret=secret,
    )
```

### Những quyết định quan trọng trong ví dụ

**Không đọc môi trường ngay khi import.** `load_settings()` nhận `Mapping[str, str]`, nên có thể kiểm thử bằng một dictionary. Hàm không tự đọc `.env`, không tìm tệp và không mở kết nối mạng. Điểm vào của chương trình chịu trách nhiệm lấy nguồn thực tế.

**Không dùng giá trị dự phòng để che lỗi.** `Reader.read()` trả một giá trị tạm sau khi ghi lỗi để có thể kiểm tra những trường khác. Nhưng `load_settings()` luôn ném `ConfigError` nếu có bất kỳ lỗi nào. Không được bỏ nhánh này hoặc trả Settings trong một khối `finally`.

**Không tạo lỗi dây chuyền.** Nếu cổng không phân tích được, không báo thêm lỗi miền giá trị trên cổng tạm. Nếu mode sai, không suy diễn chính sách production từ một giá trị thay thế. Điều này giúp báo cáo lỗi ngắn và đúng nguyên nhân.

**Chỉ bắt lỗi dữ liệu đã dự kiến.** Bộ đọc bắt `InvalidValue`, không bắt mọi `Exception` rồi đổi thành “cấu hình sai”. Một lỗi lập trình như gọi sai hàm vẫn phải được nhận diện là lỗi phần mềm, không nên bị che mất trong thông báo dành cho người vận hành.

**Chặn tên khóa lạ trong namespace riêng.** `APP_WOKERS` sẽ được báo lỗi thay vì bị bỏ qua và dùng mặc định một worker. Với ứng dụng chia sẻ namespace cho nhiều thành phần, cần xác định quyền sở hữu khóa trước khi áp dụng chính sách nghiêm ngặt này.

**Settings bất biến ở mức thuộc tính.** `frozen=True` ngăn gán lại thuộc tính theo cách thông thường. Với trường kiểu list hoặc dictionary, nó không tự làm các phần tử bên trong bất biến; khi cần hãy dùng tuple hoặc cấu trúc phù hợp. Ví dụ chỉ dùng các giá trị bất biến.

**Không xem parser URL là trình kiểm định PostgreSQL hoàn chỉnh.** Hàm mẫu chỉ kiểm tra một hợp đồng cấu trúc tối thiểu. Nó chưa kiểm tra mọi dạng escape, tùy chọn driver, chứng chỉ TLS hay sự tồn tại của database. Driver vẫn phải phân tích DSN thực tế; các yêu cầu đặc thù của hệ thống phải có validator tương ứng. Nếu dùng dialect như `postgresql+psycopg`, sửa hợp đồng và parser có chủ đích, không tự mở rộng mọi scheme.

## 5. Nối bộ kiểm tra vào điểm vào chương trình

Một công cụ CLI hoặc chương trình bao quanh server có thể làm như sau:

```python
# main.py
import os
import sys

from config import ConfigError, load_settings


def main() -> int:
    try:
        settings = load_settings(dict(os.environ))
    except ConfigError as error:
        print("Không thể khởi động vì cấu hình không hợp lệ:", file=sys.stderr)
        print(error, file=sys.stderr)
        return 78  # Quy ước mã thoát lỗi cấu hình của chương trình mẫu.

    # Chỉ sau điểm này mới tạo app, connection pool hoặc consumer.
    # Truyền settings vào hàm tạo ứng dụng thật tại đây.
    print(
        f"Cấu hình hợp lệ: mode={settings.mode.value}, "
        f"bind={settings.bind_host}:{settings.bind_port}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

`main.py` ở đây là chương trình kiểm tra cấu hình có thể chạy độc lập, chưa phải một HTTP server. Trong ứng dụng thật, thay phần thông báo thành bước tạo và chạy ứng dụng. Chỉ in các trường công khai được chọn trước, không in toàn bộ `os.environ`, `settings.__dict__` hay URL kết nối.

Với ca hợp lệ của kịch bản, chạy trong shell tương thích POSIX như sau. `env -i` tạo môi trường tối thiểu để các khóa `APP_` có sẵn trên máy không làm thay đổi kết quả; giữ `PATH` để tìm trình thông dịch đã cài.

```sh
env -i PATH="$PATH" \
DATABASE_URL="postgresql://db.example/app" \
APP_BIND_PORT="8010" APP_WORKERS="2" APP_DEBUG="false" \
python main.py
```

Kết quả trên standard output là `Cấu hình hợp lệ: mode=development, bind=127.0.0.1:8010`, mã thoát 0 và không có lỗi cấu hình trên standard error. Đây là nghiệm thu bộ kiểm tra, không phải bằng chứng database đã truy cập được.

**Nhánh ngoại lệ:** Giữ URL có cấu trúc đúng nhưng đổi cổng ra ngoài miền và Boolean thành giá trị không được hỗ trợ. Ví dụ chạy trong shell tương thích POSIX:

```sh
env -i PATH="$PATH" \
DATABASE_URL='postgresql://db.example/app' \
APP_BIND_PORT='80000' \
APP_DEBUG='maybe' \
python main.py
```

Kết quả lỗi dự kiến, trên standard error:

```text
Không thể khởi động vì cấu hình không hợp lệ:
APP_BIND_PORT [out_of_range; environment]: Phải nằm trong khoảng 1–65535.
APP_DEBUG [invalid_boolean; environment]: Chỉ chấp nhận true, false, 1 hoặc 0.
```

Chương trình thoát với mã 78 theo quy ước của ví dụ. Mã cụ thể có thể khác giữa các sản phẩm, nhưng lỗi khởi động phải trả mã khác 0. Không chỉ ghi log rồi tiếp tục chạy với cấu hình mặc định.

### CLI, WSGI, ASGI và worker nền

- **CLI:** kiểm tra cấu hình trước thao tác có tác dụng phụ như ghi tệp, gửi API hoặc thay đổi database. Lỗi cú pháp tham số CLI có thể do `argparse` xử lý trước; sau đó vẫn cần kiểm tra quan hệ giữa CLI, môi trường và các nguồn khác.
- **WSGI:** đặt bước kiểm tra trong hàm tạo ứng dụng hoặc quy trình khởi động phù hợp với server. Không đợi đến request đầu tiên mới gọi `load_settings()`. Lỗi ở factory phải làm worker khởi động thất bại thay vì tạo ứng dụng nửa chừng.
- **ASGI:** nếu cấu hình được kiểm tra trong lifespan startup, lỗi phải làm startup thất bại trước khi nhận request. Nếu kiểm tra trong factory, cũng phải để lỗi truyền ra bước khởi động. Không bắt lỗi rồi vẫn báo startup thành công.
- **Worker nền:** kiểm tra trước khi đăng ký consumer hoặc lấy job. Một worker có cấu hình sai không được chiếm job rồi mới phát hiện không thể xử lý.

Trong triển khai nhiều process, thời điểm factory chạy phụ thuộc vào server và tùy chọn preload. Có thể kiểm tra dữ liệu tĩnh trước khi fork, nhưng không vì thế mà mở sẵn socket hoặc connection pool để các process con dùng chung ngoài thiết kế của thư viện. Tài nguyên sống cần được tạo và dọn đúng vòng đời từng process.

Nếu server và ứng dụng đều có tham số cổng hoặc số worker, cần xác định một nguồn có thẩm quyền. Kiểm tra `APP_BIND_PORT` sẽ không giúp gì nếu lệnh chạy server lại dùng một giá trị khác không đi qua mô hình này.

## 6. Kiểm tra cấu hình không đồng nghĩa với kiểm tra phụ thuộc

Nên tách hai tầng lỗi:

| Tầng | Ví dụ | Cách xử lý điển hình |
| --- | --- | --- |
| Dữ liệu cấu hình | Thiếu URL, sai Boolean, cổng ngoài khoảng | Báo đủ lỗi an toàn, dừng ngay, cần sửa cấu hình |
| Khởi tạo hoặc phụ thuộc | Không phân giải được host, DB từ chối kết nối, API chưa sẵn sàng | Timeout hữu hạn, chính sách retry có giới hạn nếu phù hợp, báo trạng thái sẵn sàng đúng |

Không gọi DNS, database và API từ từng parser trường. Nếu có mạng chập chờn, việc phân tích một dictionary cấu hình không nên treo hàng phút hoặc sinh thông báo sai rằng “URL không hợp lệ”.

Với tệp cấu hình như đường dẫn chứng chỉ, có thể cần kiểm tra thêm quyền đọc và định dạng trước khi phục vụ. Kiểm tra “tệp tồn tại” một lần không bảo đảm tệp vẫn còn khi sử dụng; vẫn phải xử lý lỗi ở thao tác mở thực tế. Không tự tạo thư mục, ghi tệp hay sửa quyền bên trong một hàm được gọi là validator thuần.

Một công cụ `check-config` có thể tái sử dụng cùng `load_settings()` để phát hiện lỗi trước triển khai. Nó phải dùng đúng nguồn, cùng quy tắc hợp nhất và cùng phiên bản chương trình sẽ chạy. Kiểm tra trên máy phát triển không chứng minh secret mount hoặc biến môi trường trong container sản xuất đã đúng.

## 7. Thông báo lỗi phải hỗ trợ sửa lỗi mà không làm lộ bí mật

### 7.1. Thu thập nhiều lỗi, nhưng chỉ những lỗi độc lập

Báo ngay lỗi đầu tiên giúp cài đặt đơn giản, nhưng tạo vòng lặp triển khai chậm: sửa cổng, triển khai lại, rồi mới thấy thiếu secret. Với dữ liệu cấu hình cục bộ, thường có thể thu thập các lỗi độc lập trong một lượt.

Không cố kiểm tra bước phụ thuộc khi dữ liệu đầu vào của nó chưa hợp lệ. Ví dụ, chỉ kiểm tra chính sách production sau khi phân tích được mode; chỉ kiểm tra khoảng sau khi phân tích được số.

### 7.2. Dùng mã lỗi ổn định

Các mã như `missing`, `empty`, `invalid_integer`, `out_of_range`, `incompatible` giúp kiểm thử mà không phụ thuộc từng dấu câu trong thông báo tiếng Việt. Nếu xuất lỗi dạng JSON cho hệ thống triển khai, chỉ xuất các trường đã cho phép như `key`, `code`, `source`, `message`; không kèm dữ liệu thô hoặc toàn bộ exception của thư viện bên dưới.

### 7.3. Không phụ thuộc vào che giấu ở một chỗ duy nhất

`repr=False` giúp `repr(settings)` không hiện hai trường nhạy cảm, nhưng không bảo vệ khi gọi `dataclasses.asdict()`, đọc thuộc tính hoặc tự serialize đối tượng. Biến môi trường và tham số CLI chứa bí mật cũng có thể bị công cụ vận hành thu thập. Dùng cơ chế cấp bí mật phù hợp của môi trường triển khai và giới hạn quyền xem log.

Nếu thư viện cấu hình tự tạo thông báo chứa `input_value`, cần chuyển lỗi sang định dạng công khai hoặc cấu hình che dữ liệu đầu vào trước khi log. Không chỉ dùng phép thay thế một mật khẩu cố định vì bí mật có thể xuất hiện dưới dạng URL-encoded, bị cắt đoạn hoặc nằm trong ngoại lệ lồng nhau.

## 8. Kiểm thử bộ nạp mà không phụ thuộc máy đang chạy

Không viết kiểm thử dựa trên giả định máy kiểm thử không có `APP_DEBUG`. Truyền nguồn rõ ràng vào hàm, mỗi ca tạo dictionary riêng.

```python
# test_config.py
import unittest

from config import ConfigError, Mode, load_settings


def base_env() -> dict[str, str]:
    # Chỉ là dữ liệu kiểm thử, không mở kết nối.
    return {"DATABASE_URL": "postgresql://db.example/app"}


class SettingsTests(unittest.TestCase):
    def test_defaults_and_false_are_typed(self) -> None:
        settings = load_settings({**base_env(), "APP_DEBUG": "false"})
        self.assertIs(settings.mode, Mode.DEVELOPMENT)
        self.assertIs(settings.debug, False)
        self.assertEqual(settings.bind_port, 8000)
        self.assertIsInstance(settings.bind_port, int)
        self.assertEqual(settings.request_timeout_seconds, 30.0)

    def test_explicit_empty_is_not_a_default(self) -> None:
        with self.assertRaises(ConfigError) as caught:
            load_settings({**base_env(), "APP_BIND_PORT": ""})
        self.assertIn(
            ("APP_BIND_PORT", "empty"),
            {(issue.key, issue.code) for issue in caught.exception.issues},
        )

    def test_reports_multiple_independent_errors(self) -> None:
        with self.assertRaises(ConfigError) as caught:
            load_settings({
                **base_env(),
                "APP_BIND_PORT": "80000",
                "APP_WORKERS": "many",
                "APP_REQUEST_TIMEOUT_SECONDS": "nan",
                "APP_MODE": "production",
                "APP_DEBUG": "true",
            })
        codes = {(issue.key, issue.code) for issue in caught.exception.issues}
        self.assertEqual(codes, {
            ("APP_BIND_PORT", "out_of_range"),
            ("APP_WORKERS", "invalid_integer"),
            ("APP_REQUEST_TIMEOUT_SECONDS", "not_finite"),
            ("APP_DEBUG", "incompatible"),
            ("APP_SECRET", "missing"),
        })

    def test_valid_production_configuration(self) -> None:
        settings = load_settings({
            **base_env(),
            "APP_MODE": "production",
            "APP_DEBUG": "0",
            "APP_SECRET": "x" * 32,  # Dữ liệu test, không phải secret thực.
        })
        self.assertIs(settings.mode, Mode.PRODUCTION)
        self.assertIs(settings.debug, False)

    def test_typo_in_application_namespace_is_rejected(self) -> None:
        with self.assertRaises(ConfigError) as caught:
            load_settings({**base_env(), "APP_WOKERS": "4", "PATH": "/bin"})
        self.assertEqual(
            [(issue.key, issue.code) for issue in caught.exception.issues],
            [("APP_WOKERS", "unknown")],
        )

    def test_secret_values_do_not_appear_in_public_error(self) -> None:
        marker = "DO_NOT_LEAK_SECRET"
        with self.assertRaises(ConfigError) as caught:
            load_settings({
                "APP_MODE": "production",
                "APP_SECRET": marker,
                "DATABASE_URL": f"postgresql://user:{marker}@db.example:notaport/app",
            })
        error = caught.exception
        self.assertNotIn(marker, str(error))
        self.assertNotIn(marker, repr(error))
        self.assertIn("DATABASE_URL", str(error))
        self.assertIn("APP_SECRET", str(error))


if __name__ == "__main__":
    unittest.main()
```

Chạy bộ kiểm thử khi thực hành:

```sh
python -m unittest -v test_config
```

Các ca cần bổ sung khi mở rộng ứng dụng:

- Giá trị biên: cổng 1, 65535, 0, 65536; timeout 0, 300 và lớn hơn 300.
- Boolean hoa thường, khoảng trắng, `1`, `0` và từ không được hỗ trợ.
- Thiếu `DATABASE_URL`, URL không có database, cổng URL sai, khóa chỉ có khoảng trắng.
- Sai mode không gây lỗi liên trường giả; sai số không sinh lỗi miền giá trị thứ hai.
- Secret có khoảng trắng biên bị từ chối, không tự sửa; lỗi không tiết lộ giá trị.
- Khi có nhiều nguồn: khóa nào thắng, nguồn lỗi có chính xác không, giá trị `False` hoặc `0` có bị bỏ qua không.
- Kiểm thử tiến trình điểm vào: cấu hình sai trả mã khác 0, ghi vào stderr và không tạo tài nguyên hay nhận công việc.

Kiểm thử cấu hình hợp lệ chỉ chứng minh hợp đồng dữ liệu được thỏa mãn. Kiểm thử kết nối database hoặc HTTP server thuộc tầng tích hợp, không được suy ra từ các unit test này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `bool(raw)` nên `APP_DEBUG=false` lại bật debug. | Mọi chuỗi không rỗng đều có truth value là `True`; production có thể bật tính năng không mong muốn. | Dùng `parse_boolean()` với tập giá trị công bố; kiểm thử `false`, `0` và từ không hỗ trợ như `maybe`. |
| Dùng `values.get(key) or default`, khiến chuỗi rỗng bị thay bằng mặc định. | Không phân biệt thiếu với khai báo rỗng; lỗi manifest triển khai bị che và ứng dụng có thể chạy sai cổng. | Kiểm tra `key not in values` trước; nếu có khóa nhưng `not raw.strip()` thì ghi `empty`, không cho khởi động. Khi hợp nhất nguồn đã có kiểu, cũng không dùng `or` làm mất `False` hoặc `0`. |
| Chỉ gọi `float(raw)` rồi coi mọi kết quả là thời lượng hợp lệ. | `nan` và `inf` phân tích thành công nhưng không phải thời lượng hữu hạn; logic so sánh hoặc timeout có thể sai. | Kiểm tra `math.isfinite()` trước rồi mới xét `0 < timeout <= 300`; giữ đơn vị giây trong tên khóa và thông báo. |
| Báo `invalid_integer` và thêm `out_of_range` cho cùng cổng sai cú pháp. | Validator dùng giá trị tạm sau lỗi parser, sinh thêm lỗi không phản ánh dữ liệu thật. | Chỉ xét khoảng khi `not reader.has_issue(key)`; chỉ xét quan hệ sau khi cả hai trường đều không có lỗi. |
| Bắt `ConfigError`, ghi log nhưng vẫn tạo app hoặc để request đầu tiên mới kiểm tra. | Tiến trình có vẻ sẵn sàng dù cấu hình hỏng, có thể nhận job rồi thất bại. | Nạp và kiểm tra trước factory/consumer; CLI trả mã khác 0, WSGI/ASGI làm startup thất bại. Không cho giá trị tạm trở thành Settings dùng thật. |
| In `os.environ`, `asdict(settings)` hoặc lỗi URL nguyên gốc để dễ chẩn đoán. | URL có thể chứa mật khẩu; `repr=False` không bảo vệ mọi cách serialize và log có thể lưu bí mật lâu dài. | Chỉ xuất danh sách trường công khai `key`, `code`, `source`, `message`; chuyển ngoại lệ parser thành thông báo an toàn và kiểm thử bằng chuỗi đánh dấu. |
| Kết luận database hoạt động vì `urlsplit()` đã tách được URL. | Kiểm tra cấu trúc không xác nhận DNS, thông tin xác thực, TLS hay dịch vụ sẵn sàng. | Giữ validator thuần; kiểm tra kết nối ở tầng khởi tạo với timeout hữu hạn và thông báo riêng, không gắn lỗi mạng thành lỗi cú pháp URL. |

## Bài thực hành

Các bài dùng mã mẫu trong phần 4, 5, 8 và dữ liệu giả định, không cần mở kết nối mạng. Mỗi bài 1–3 bắt đầu từ bộ nạp gốc, không phụ thuộc thay đổi của bài khác; bài 4 là một nhánh mở rộng riêng.

### Bài 1. Lập bảng kết quả phân tích và miền giá trị

Mỗi ca bắt đầu bằng `{"DATABASE_URL": "postgresql://db.example/app"}` rồi thêm đúng các khóa ở bảng dưới; các khóa không nêu đều vắng mặt.

| Ca | Dữ liệu bổ sung |
| --- | --- |
| A | Không thêm khóa |
| B | `APP_DEBUG=" 0 "`, `APP_BIND_PORT="65535"` |
| C | `APP_BIND_PORT=""` |
| D | `APP_BIND_PORT="8000.0"` |
| E | `APP_BIND_PORT="65536"` |
| F | `APP_REQUEST_TIMEOUT_SECONDS="inf"` |

**Đầu ra:** Một bảng sáu dòng ghi hợp lệ/không hợp lệ; ca hợp lệ ghi kiểu và giá trị `debug`, `bind_port`, `request_timeout_seconds`; ca lỗi ghi đúng tập cặp `(key, code)`. Giải thích vì sao C, D, E không dùng chung một mã lỗi.

### Bài 2. Kiểm thử lỗi an toàn và tránh lỗi dây chuyền

Dùng nguồn sau, không dựa vào môi trường thật của máy:

```python
values = {
    "APP_MODE": "production",
    "APP_DEBUG": "false",
    "APP_SECRET": "DO_NOT_LEAK_SECRET",
    "DATABASE_URL": "postgresql://user:DO_NOT_LEAK_DB@db.example:notaport/app",
}
```

**Đầu ra:** Hai ca kiểm thử với `unittest`. Ca thứ nhất kiểm tra tập mã lỗi dự kiến và chứng minh cả hai chuỗi đánh dấu bí mật không nằm trong `str(error)` hoặc `repr(error)`. Ca thứ hai chỉ đổi `APP_MODE` thành `prodution`, kiểm tra tập lỗi mới và giải thích vì sao không được báo thêm `APP_SECRET/too_short` theo chính sách production.

### Bài 3. Chứng minh cổng khởi động chặn tác dụng phụ

Viết hàm `run(values, start) -> int`: gọi bộ nạp gốc, nếu sai thì in lỗi đã chuẩn hóa vào stderr, trả 78 và không gọi `start`; nếu đúng thì gọi `start(settings)` đúng một lần rồi trả 0. `start` là hàm giả ghi nhận lời gọi, không mở socket hay database.

Hai nguồn độc lập:

- Hợp lệ: `{"DATABASE_URL": "postgresql://db.example/app", "APP_DEBUG": "false"}`.
- Không hợp lệ: cùng URL trên, `APP_WORKERS="0"`, `APP_BIND_PORT="abc"`.

**Đầu ra:** Hàm `run` và kiểm thử chứng minh số lần gọi, mã trả về, hai tên khóa xuất hiện trên stderr của ca lỗi và `Settings.debug is False` ở ca thành công. Không bắt mọi `Exception` để đổi lỗi trong `start` thành lỗi cấu hình.

### Bài 4. Thêm chính sách timeout liên trường

Mở rộng ứng dụng mẫu bằng `APP_DB_CONNECT_TIMEOUT_SECONDS`, mặc định 5 giây, là số hữu hạn lớn hơn 0 và không quá 60 giây. Thêm yêu cầu: timeout kết nối database phải **nhỏ hơn** `APP_REQUEST_TIMEOUT_SECONDS`.

Để tập trung vào quy tắc, giả định mỗi request trong bài thực hành cần thiết lập một kết nối mới và hai timeout sử dụng cùng đơn vị giây. Đây là mô hình học tập; với connection pool, các loại timeout và ngân sách thời gian cần được thiết kế lại theo cách dùng thực tế.

Yêu cầu:

1. Thêm trường có kiểu vào `Settings` và khóa vào `KNOWN_KEYS`.
2. Tái sử dụng parser số hữu hạn, không tự viết một cách chuyển số khác.
3. Không kiểm tra quan hệ nếu một trong hai trường đã có lỗi phân tích hoặc lỗi miền giá trị.
4. Gắn lỗi liên trường vào `APP_DB_CONNECT_TIMEOUT_SECONDS` với mã `incompatible`.
5. Bổ sung kiểm thử cho dữ liệu dưới đây; không mở kết nối database.

Mỗi ca đều có `DATABASE_URL=postgresql://db.example/app`, mode mặc định development và các khóa khác không khai báo:

| Ca | DB connect timeout | Request timeout | Việc cần xác định |
| --- | --- | --- | --- |
| A | Không khai báo | Không khai báo | Giá trị sau mặc định và kết quả |
| B | `30` | `30` | Có thỏa quy tắc “nhỏ hơn” không? |
| C | `nan` | `30` | Lỗi số hữu hạn hay lỗi liên trường? |
| D | `5` | `0` | Nên báo mấy lỗi và ở trường nào? |
| E | `2` | `3` | Giá trị có kiểu và kết quả |

**Đầu ra:** Các thay đổi vào bộ nạp và mô hình, bảng kết quả A–E, cùng kiểm thử đối chiếu giá trị có kiểu hoặc tập cặp `(key, code)` tương ứng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1.** Kết quả trên bộ nạp gốc:

| Ca | Kết quả | Giá trị hoặc tập lỗi |
| --- | --- | --- |
| A | Hợp lệ | `debug=False` (`bool`), `bind_port=8000` (`int`), `request_timeout_seconds=30.0` (`float`) |
| B | Hợp lệ | `debug=False` (`bool`), `bind_port=65535` (`int`), `request_timeout_seconds=30.0` (`float`) |
| C | Không hợp lệ | `{("APP_BIND_PORT", "empty")}` |
| D | Không hợp lệ | `{("APP_BIND_PORT", "invalid_integer")}` |
| E | Không hợp lệ | `{("APP_BIND_PORT", "out_of_range")}` |
| F | Không hợp lệ | `{("APP_REQUEST_TIMEOUT_SECONDS", "not_finite")}` |

C là khóa có mặt nhưng không có nội dung, D không đúng cú pháp số nguyên đã công bố, còn E là số nguyên nhưng vượt miền cổng cho phép. Không thay cả ba bằng mặc định vì sẽ che ba nguyên nhân triển khai khác nhau. B hợp lệ vì parser Boolean chuẩn hóa khoảng trắng và cổng biên trên được chấp nhận.

**Bài 2.** Có thể thêm phương thức sau vào `SettingsTests` đã có; mỗi vòng tạo dictionary độc lập:

```python
def test_safe_errors_and_invalid_mode(self) -> None:
    cases = [
        ("production", {
            ("DATABASE_URL", "invalid_url"),
            ("APP_SECRET", "too_short"),
        }),
        ("prodution", {
            ("DATABASE_URL", "invalid_url"),
            ("APP_MODE", "invalid_choice"),
        }),
    ]
    for mode, expected in cases:
        with self.subTest(mode=mode):
            values = {
                "APP_MODE": mode,
                "APP_DEBUG": "false",
                "APP_SECRET": "DO_NOT_LEAK_SECRET",
                "DATABASE_URL": (
                    "postgresql://user:DO_NOT_LEAK_DB@db.example:notaport/app"
                ),
            }
            with self.assertRaises(ConfigError) as caught:
                load_settings(values)
            error = caught.exception
            self.assertEqual(
                {(item.key, item.code) for item in error.issues}, expected
            )
            for marker in ("DO_NOT_LEAK_SECRET", "DO_NOT_LEAK_DB"):
                self.assertNotIn(marker, str(error))
                self.assertNotIn(marker, repr(error))
```

Trong ca production, secret ngắn hơn 32 ký tự và cổng URL không phân tích được. Khi mode sai chính tả, không biết môi trường có phải production hay không, nên chỉ báo lỗi mode và lỗi URL độc lập; dùng mode dự phòng để quyết định chính sách liên trường sẽ làm thông báo sai nguyên nhân. Kiểm tra `str` và `repr` chỉ bao phủ các đường xuất đó, không thay thế rà soát toàn bộ hệ thống log.

**Bài 3.** Một sản phẩm tối thiểu cho hàm chạy và kiểm thử:

```python
import io
import sys
import unittest
from contextlib import redirect_stderr

from config import ConfigError, load_settings


def run(values, start) -> int:
    try:
        settings = load_settings(values)
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 78
    start(settings)
    return 0


class StartupGateTests(unittest.TestCase):
    def test_invalid_input_does_not_start(self) -> None:
        calls = []
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = run({
                "DATABASE_URL": "postgresql://db.example/app",
                "APP_WORKERS": "0",
                "APP_BIND_PORT": "abc",
            }, calls.append)
        self.assertEqual(code, 78)
        self.assertEqual(calls, [])
        self.assertIn("APP_WORKERS", stderr.getvalue())
        self.assertIn("APP_BIND_PORT", stderr.getvalue())

    def test_valid_input_starts_once(self) -> None:
        calls = []
        code = run({
            "DATABASE_URL": "postgresql://db.example/app",
            "APP_DEBUG": "false",
        }, calls.append)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertIs(calls[0].debug, False)
```

`start` nằm ngoài khối bắt `ConfigError` của bước nạp để không gắn nhãn sai cho lỗi xảy ra sau ranh giới cấu hình. Số lời gọi bằng 0 ở ca lỗi chứng minh tác dụng phụ chưa bắt đầu; chỉ kiểm tra mã trả về không đủ chứng minh điều đó.

**Bài 4.** Thêm `db_connect_timeout_seconds: float` vào dataclass `Settings`, thêm chuỗi `"APP_DB_CONNECT_TIMEOUT_SECONDS"` vào `KNOWN_KEYS`, rồi thêm phần đọc sau các trường timeout trong `load_settings()`:

```python
db_connect_timeout = reader.read(
    "APP_DB_CONNECT_TIMEOUT_SECONDS", parse_finite_float, default=5.0
)
```

Sau các kiểm tra miền giá trị hiện có, nhưng trước `if reader.issues`, thêm kiểm tra miền của trường mới và quan hệ sau:

```python
if (
    not reader.has_issue("APP_DB_CONNECT_TIMEOUT_SECONDS")
    and not 0 < db_connect_timeout <= 60
):
    reader.add(
        "APP_DB_CONNECT_TIMEOUT_SECONDS", "out_of_range",
        "Phải lớn hơn 0 và không quá 60 giây.",
    )

if (
    not reader.has_issue("APP_DB_CONNECT_TIMEOUT_SECONDS")
    and not reader.has_issue("APP_REQUEST_TIMEOUT_SECONDS")
    and db_connect_timeout >= timeout
):
    reader.add(
        "APP_DB_CONNECT_TIMEOUT_SECONDS",
        "incompatible",
        "Phải nhỏ hơn APP_REQUEST_TIMEOUT_SECONDS.",
    )
```

Cuối cùng thêm `db_connect_timeout_seconds=db_connect_timeout` vào lời gọi tạo `Settings` đang có. Các đoạn này cần được đặt vào đúng vị trí của bộ nạp; riêng nhánh ràng buộc liên trường không tạo thành một bộ nạp hoàn chỉnh nếu chưa thêm thuộc tính và đọc khóa.

- **A:** 5.0 và 30.0 giây, hợp lệ.
- **B:** hai giá trị riêng lẻ hợp lệ, nhưng bằng nhau; báo `incompatible` ở timeout kết nối database.
- **C:** báo `not_finite` ở timeout kết nối database; không báo thêm quan hệ dựa trên giá trị tạm.
- **D:** báo `out_of_range` ở request timeout; bỏ kiểm tra quan hệ vì trường đó chưa hợp lệ.
- **E:** 2.0 và 3.0 giây, hợp lệ.

Kiểm thử các ca lỗi bằng so sánh **toàn bộ tập lỗi**, không chỉ tìm một mã mong đợi, để phát hiện lỗi dây chuyền bị thêm nhầm. Có thể thêm hai phương thức sau vào `SettingsTests` của nhánh mở rộng:

```python
def test_db_timeout_valid_cases(self) -> None:
    for extra, expected in [
        ({}, (5.0, 30.0)),
        ({"APP_DB_CONNECT_TIMEOUT_SECONDS": "2",
          "APP_REQUEST_TIMEOUT_SECONDS": "3"}, (2.0, 3.0)),
    ]:
        with self.subTest(extra=extra):
            settings = load_settings({**base_env(), **extra})
            self.assertIsInstance(settings.db_connect_timeout_seconds, float)
            self.assertIsInstance(settings.request_timeout_seconds, float)
            self.assertEqual(
                (settings.db_connect_timeout_seconds,
                 settings.request_timeout_seconds), expected
            )


def test_db_timeout_invalid_cases(self) -> None:
    for db_raw, request_raw, expected in [
        ("30", "30", {("APP_DB_CONNECT_TIMEOUT_SECONDS", "incompatible")}),
        ("nan", "30", {("APP_DB_CONNECT_TIMEOUT_SECONDS", "not_finite")}),
        ("5", "0", {("APP_REQUEST_TIMEOUT_SECONDS", "out_of_range")}),
    ]:
        with self.subTest(db=db_raw, request=request_raw):
            with self.assertRaises(ConfigError) as caught:
                load_settings({
                    **base_env(),
                    "APP_DB_CONNECT_TIMEOUT_SECONDS": db_raw,
                    "APP_REQUEST_TIMEOUT_SECONDS": request_raw,
                })
            self.assertEqual(
                {(item.key, item.code) for item in caught.exception.issues},
                expected,
            )
```

Các test chỉ kiểm tra hợp đồng dữ liệu; giả định request luôn mở kết nối mới là ràng buộc học tập, không phải khuyến nghị dùng database trong sản phẩm thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `bool("false")` trả `True`, và parser Boolean nên làm gì với từ `maybe`?
2. Khóa không tồn tại khác gì khóa có giá trị chỉ chứa khoảng trắng khi áp dụng mặc định?
3. Vì sao URL database có host và tên database vẫn chưa chứng minh ứng dụng sẵn sàng phục vụ?
4. Tại sao bộ đọc có thể trả giá trị tạm để thu thập lỗi nhưng bộ nạp không được trả Settings khi có lỗi?
5. `frozen=True` và `repr=False` bảo vệ những gì, và có thay thế kiểm soát việc serialize hoặc log bí mật không?
6. Điều gì xảy ra nếu chỉ kiểm tra cấu hình ở request đầu tiên hoặc sau khi worker đã lấy job, thay vì trong quá trình khởi động?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. `bool()` kiểm tra truth value, không phân tích nghĩa của chữ `false`; mọi chuỗi không rỗng có truth value là `True`. Parser phải đối chiếu tập giá trị cho phép và báo `invalid_boolean` cho `maybe`, tránh tự diễn giải thành `False`.
2. Khóa vắng mặt có thể nhận mặc định đã công bố, còn khóa chỉ có khoảng trắng thể hiện một khai báo tường minh nhưng thiếu nội dung nên báo `empty`. Phân biệt này giúp phát hiện lỗi điền biến trong triển khai thay vì che bằng một cấu hình có vẻ hợp lệ.
3. URL đúng cấu trúc chỉ vượt qua hợp đồng dữ liệu cục bộ. DNS, mạng, chứng chỉ và tài khoản có thể vẫn sai; tầng khởi tạo phụ thuộc phải xử lý riêng với thời hạn hữu hạn và trạng thái sẵn sàng chính xác.
4. Giá trị tạm giúp kiểm tra các trường độc lập mà không dừng ngay lỗi đầu tiên, nhưng không đại diện dữ liệu đã được chấp nhận. Phải ném `ConfigError` trước khi tạo Settings để ngăn ứng dụng chạy bằng dữ liệu đã bị từ chối và tránh lỗi dây chuyền.
5. `frozen=True` ngăn gán lại thuộc tính thông thường, không tự đóng băng sâu list/dictionary; `repr=False` loại trường khỏi repr do dataclass sinh, không chặn truy cập hoặc `asdict()`. Vì vậy vẫn cần chọn trường công khai trước khi serialize và kiểm thử đường log để không lộ bí mật.
6. Ứng dụng có thể bị đánh dấu đã chạy hoặc đã chiếm công việc dù chưa có cấu hình dùng được, gây lỗi muộn và tác dụng phụ dở dang. Kiểm tra trước khi nhận công việc, trả mã khác 0 ở CLI hoặc để startup server thất bại giúp chặn tình trạng đó.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi khóa cấu hình có hợp đồng kiểu, đơn vị, mặc định khi thiếu và miền giá trị được công bố.
- [ ] Bộ nạp kiểm tra dữ liệu có hiệu lực sau hợp nhất; nguồn gốc của mỗi lỗi phản ánh đúng nguồn thắng.
- [ ] Kiểm thử phân biệt khóa thiếu, chuỗi rỗng và chuỗi chỉ có khoảng trắng, không thay lỗi khai báo bằng mặc định.
- [ ] Boolean được phân tích theo tập giá trị rõ ràng, từ lạ bị từ chối; không dùng `bool(raw)`.
- [ ] Cổng có kiểm thử 1, 65535, 0, 65536; timeout kiểm tra NaN, vô cực và biên theo đơn vị công bố.
- [ ] Kiểm tra quan hệ chỉ chạy sau khi các trường liên quan không có lỗi, và test so sánh đủ tập mã để phát hiện lỗi dây chuyền.
- [ ] Các lỗi độc lập được thu thập ổn định, có tên khóa, mã, nguồn, thông báo; không kèm dữ liệu thô hay ngoại lệ chứa bí mật.
- [ ] Kiểm thử chuỗi đánh dấu bí mật không xuất hiện trong đường log/lỗi công khai; không coi `repr=False` là cơ chế chống lộ toàn diện.
- [ ] Bộ kiểm tra cấu hình không mở kết nối mạng hoặc tạo tài nguyên; lỗi phụ thuộc được xử lý ở tầng khởi tạo riêng.
- [ ] Kiểm thử cổng khởi động chứng minh cấu hình sai dừng trước khi tạo app/consumer; cấu hình đúng chỉ khởi tạo một lần và các giá trị dùng thật đã đi qua bộ nạp.
- [ ] Unit test truyền dictionary cô lập, không phụ thuộc biến `APP_` trên máy; công cụ kiểm tra trước triển khai dùng cùng nguồn và phiên bản với ứng dụng chạy thật.

## 9. Kết luận

Ranh giới cấu hình tốt không chỉ ép chuỗi thành kiểu Python. Nó xác định hợp đồng dữ liệu, phân biệt thiếu với rỗng, kiểm tra từng trường và quan hệ giữa chúng, rồi tạo một mô hình nhất quán cho toàn ứng dụng.

Đặt ranh giới này trước mọi tác dụng phụ và trước khi nhận công việc. Khi dữ liệu sai, báo các lỗi độc lập bằng tên khóa, mã lỗi và điều kiện cần sửa, không kèm bí mật, rồi dừng với mã khác 0. Khi dữ liệu đúng, truyền Settings đã được kiểm tra vào CLI, dịch vụ WSGI/ASGI hoặc worker nền thay vì để từng thành phần tự đọc lại biến môi trường.

## Tài liệu tham khảo

- [Python — `os.environ`](https://docs.python.org/3/library/os.html#os.environ): Tra cứu ánh xạ biến môi trường và cách dữ liệu môi trường được biểu diễn trong Python trước khi chuyển kiểu.
- [Python — Built-in Functions](https://docs.python.org/3/library/functions.html): Tra cứu hành vi `bool()`, `int()` và `float()` để phân biệt truth value với phân tích chuỗi cấu hình.
- [Python — `math.isfinite()`](https://docs.python.org/3/library/math.html#math.isfinite): Tra cứu phép kiểm tra số hữu hạn, dùng để từ chối NaN và vô cực trước khi xét miền timeout.
- [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen`, `field(repr=False)` và `asdict()` để thiết kế Settings cùng giới hạn bảo vệ của chúng.
- [Python — `urllib.parse`](https://docs.python.org/3/library/urllib.parse.html): Tra cứu `urlsplit()`, thuộc tính cổng và cảnh báo về kiểm tra URL; không nhầm tách cấu trúc với xác nhận kết nối hay kiểm định toàn diện.
