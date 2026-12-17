# Đọc biến môi trường, tệp cấu hình và đối số dòng lệnh

> **Trọng tâm bài học:** Xây dựng một điểm nạp cấu hình từ tệp, biến môi trường và dòng lệnh, có thứ tự ưu tiên và thông tin nguồn rõ ràng. **Nguyên tắc cốt lõi:** Chỉ ghi đè khóa thực sự được cung cấp, kiểm tra kiểu và ràng buộc của từng nguồn, rồi mới chuyển cấu hình hợp lệ cho ứng dụng; không dùng giá trị mặc định để che lỗi hoặc in bí mật khi chẩn đoán.

## Mục tiêu học tập

- Phân biệt biến môi trường vắng mặt, chuỗi rỗng và giá trị `False` được cung cấp có chủ đích.
- Thiết kế hợp đồng cấu hình có kiểu dữ liệu, miền giá trị và thứ tự ưu tiên giữa ba nguồn bên ngoài.
- Áp dụng `os.environ`, `tomllib` và `argparse` để tạo bộ nạp chạy được bằng thư viện chuẩn Python.
- Kiểm chứng giá trị cùng nguồn cuối cùng của từng khóa và xử lý cấu hình sai trước khi tạo tài nguyên ứng dụng.
- Tách đầu vào kiểm thử khỏi môi trường thật, đồng thời kiểm soát dữ liệu bí mật trong đầu ra chẩn đoán.

Một ứng dụng Python không nên phải sửa mã nguồn chỉ để đổi cổng lắng nghe, số worker hoặc địa chỉ cơ sở dữ liệu. Những giá trị thay đổi theo máy, môi trường triển khai hay từng lần chạy thuộc về cấu hình. Tuy nhiên, chuyển chúng ra ngoài mã nguồn mới chỉ là bước đầu: ứng dụng còn phải đọc đúng nguồn, xác định nguồn nào được ưu tiên, chuyển kiểu và từ chối cấu hình không hợp lệ trước khi bắt đầu phục vụ yêu cầu.

Bài này xây dựng một bộ nạp cấu hình bằng thư viện chuẩn Python. Cách làm áp dụng được cho công cụ dòng lệnh, tiến trình nền và lớp khởi động dịch vụ web chạy với máy chủ WSGI hoặc ASGI. Ví dụ dùng **Python 3.11 trở lên**, vì cần `tomllib` để đọc TOML. Chương trình minh họa chỉ nạp và hiển thị cấu hình an toàn; nó chưa khởi động máy chủ hay kết nối cơ sở dữ liệu.

## 1. Ba nguồn cấu hình và trách nhiệm của từng nguồn

| Nguồn | Phù hợp với | Đặc điểm cần nhớ |
| --- | --- | --- |
| Tệp cấu hình | Nhóm thiết lập có cấu trúc, dễ xem lại và dùng chung | Phải xác định định dạng, đường dẫn và chính sách xử lý tệp thiếu hoặc hỏng |
| Biến môi trường | Giá trị khác nhau giữa các môi trường triển khai; giá trị được nền tảng cấp cho tiến trình | Khi đọc bằng `os.environ`, giá trị là chuỗi; biến vắng mặt khác biến có chuỗi rỗng |
| Đối số dòng lệnh | Thay đổi có chủ đích cho một lần chạy | Cần trợ giúp rõ ràng, báo lỗi cú pháp và phân biệt “không truyền” với “truyền giá trị mặc định” |

Ví dụ, tệp có thể đặt `workers = 2`; môi trường staging ghi đè thành `APP_WORKERS=3`; người vận hành chạy một lần với `--workers 1` để chẩn đoán. Không nên để ba nơi tự đọc cấu hình độc lập, vì khi ấy mỗi thành phần có thể thấy một giá trị khác nhau.

Hãy có **một điểm nạp cấu hình**, sau đó truyền một đối tượng đã kiểm tra cho các thành phần cần dùng:

```mermaid
flowchart TD
    A["Phân tích đối số và chọn đường dẫn tệp"] --> B["Kiểm tra và nạp mặc định"]
    B --> C["Đọc, kiểm tra và hợp nhất tệp nếu được chọn"]
    C --> D["Kiểm tra và hợp nhất biến môi trường"]
    D --> E["Kiểm tra và hợp nhất khóa dòng lệnh đã truyền"]
    E --> F["Tạo Settings và bản đồ nguồn"]
    F --> G["Truyền cấu hình cho ứng dụng, cơ sở dữ liệu, worker"]
    A -->|Đối số sai| H["Dừng khởi động và báo lỗi an toàn"]
    B -->|Giá trị sai| H
    C -->|Tệp hoặc giá trị sai| H
    D -->|Giá trị sai| H
    E -->|Giá trị sai| H
```

Mỗi bước hợp nhất kiểm tra lớp dữ liệu tương ứng **trước** khi ghi đè. Do đó, nhánh lỗi ở một lớp dừng quy trình, không đi tiếp để chờ nguồn ưu tiên cao hơn sửa hộ giá trị sai.

Đọc cấu hình ở bước khởi động cũng giúp lỗi xuất hiện trước khi mở socket, tạo connection pool hoặc nhận công việc nền.

## 2. Định nghĩa hợp đồng cấu hình trước khi đọc dữ liệu

Trong ví dụ, ứng dụng có hợp đồng sau:

| Khóa nội bộ | Kiểu sau khi nạp | Mặc định | Ràng buộc |
| --- | --- | --- | --- |
| `host` | `str` | `127.0.0.1` | Không rỗng |
| `port` | `int` | `8000` | Từ 1 đến 65535 |
| `workers` | `int` | `1` | Ít nhất 1 |
| `debug` | `bool` | `False` | Chỉ nhận tập biểu diễn boolean đã công bố |
| `database_url` | `str` hoặc `None` | `None` | Nếu cung cấp thì không được rỗng |

`database_url` được để tùy chọn nhằm cho phép chạy chương trình minh họa mà chưa có cơ sở dữ liệu. Một ứng dụng thực sự bắt buộc có cơ sở dữ liệu phải kiểm tra thêm điều kiện này ở cuối quá trình nạp. Bộ nạp trong bài không xác nhận URL có kết nối được, có đúng loại trình điều khiển hay có đủ quyền truy cập hay không.

Quy tắc ưu tiên được chọn là:

```text
mặc định < tệp cấu hình < biến môi trường < dòng lệnh
```

Nguồn ở bên phải chỉ thay thế **những khóa nó thực sự cung cấp**. Ví dụ, `--port 9000` không được làm mất `workers = 2` đọc từ tệp.

Không phải khóa nào cũng cần được đưa lên mọi giao diện. Trong bài, `database_url` không có tùy chọn dòng lệnh, để hạn chế việc vô tình đưa thông tin đăng nhập vào lịch sử shell hoặc danh sách đối số tiến trình. Nó vẫn có thể đến từ tệp hoặc môi trường.

Hai quyết định quan trọng khác:

- Không có tệp được chỉ định thì dùng các nguồn còn lại. Đã chỉ định tệp mà không đọc được thì báo lỗi, không âm thầm bỏ qua.
- Mỗi nguồn được kiểm tra trước khi hợp nhất. Một giá trị sai trong tệp vẫn gây lỗi dù dòng lệnh có giá trị ghi đè đúng. Chính sách này giúp phát hiện cấu hình hỏng đang bị che khuất.

Các dự án có thể chọn chính sách khác, nhưng cần ghi rõ và kiểm thử thay vì để hành vi phát sinh ngẫu nhiên từ cách viết mã.

## 3. Đọc biến môi trường: chuỗi, giá trị thiếu và giá trị rỗng

### 3.1. Đọc một biến

```python
import os

host = os.environ.get("APP_HOST", "127.0.0.1")
required_value = os.environ["APP_REQUIRED_VALUE"]
```

`get()` cho phép đặt mặc định khi biến không tồn tại. Dấu `[]` phát sinh `KeyError` khi thiếu biến. Với cấu hình bắt buộc, nên chuyển lỗi đó thành thông báo rõ tên biến còn thiếu, thay vì để người vận hành đọc một traceback dài.

Đừng dùng `or` nếu chuỗi rỗng cần được coi là một lỗi riêng:

```python
# Trộn lẫn hai tình huống: không có biến và có biến nhưng rỗng.
port = os.environ.get("APP_PORT") or "8000"

# Phân biệt hai tình huống.
raw_port = os.environ.get("APP_PORT")
if raw_port is None:
    raw_port = "8000"
elif not raw_port.strip():
    raise ValueError("APP_PORT không được rỗng")
```

Đối với danh sách, URL, thời gian chờ hay kích thước bộ đệm, cũng cần xác định định dạng và đơn vị. Chẳng hạn, tên `APP_TIMEOUT_SECONDS` rõ hơn `APP_TIMEOUT` nếu đơn vị có thể bị hiểu nhầm.

### 3.2. Chuyển kiểu có chủ đích

Sai lầm phổ biến là dùng `bool()` trực tiếp:

```python
bool("false")  # True, vì đây là một chuỗi không rỗng.
bool("0")      # Cũng là True.
```

Một bộ phân tích boolean nên công bố các giá trị được chấp nhận, chẳng hạn:

- Đúng: `true`, `1`, `yes`, `on`.
- Sai: `false`, `0`, `no`, `off`.
- Không phân biệt chữ hoa, chữ thường; cho phép khoảng trắng bên ngoài.
- Mọi giá trị khác, kể cả chuỗi rỗng, đều là lỗi.

Với số nguyên, chuyển kiểu chưa đủ: `70000` là số nguyên nhưng không phải cổng hợp lệ theo hợp đồng ở đây. Cũng không nên chuyển `3.5` thành `3` một cách âm thầm.

### 3.3. Môi trường thuộc về tiến trình

Ứng dụng thường nhận môi trường khi tiến trình được tạo. Đổi biến trong một terminal khác không cập nhật tiến trình Python đang chạy. Sửa `os.environ` trong Python cũng không sửa môi trường của shell cha.

Khi dùng nhiều worker, nên bảo đảm mọi worker nhận cùng bộ cấu hình. Cách nạp một lần hay nạp theo từng worker phụ thuộc máy chủ và mô hình khởi động, nhưng không nên trông chờ vào các thay đổi môi trường tùy hứng sau khi worker đã chạy.

Tệp `.env` chỉ là một quy ước lưu biến dưới dạng văn bản; Python không tự đọc nó vào `os.environ`. Nếu dự án dùng một thư viện hỗ trợ `.env`, phải quy định rõ khi nào nạp và có ghi đè biến môi trường sẵn có hay không. Không dùng `source` hoặc `eval` đối với nội dung không đáng tin chỉ để đọc cấu hình.

## 4. Đọc tệp cấu hình: chọn định dạng và kiểm tra cấu trúc

### 4.1. Các lựa chọn thường gặp

| Định dạng | Cách đọc trong Python | Điểm cần cân nhắc |
| --- | --- | --- |
| TOML | `tomllib` từ Python 3.11 | Có kiểu số, boolean, bảng và chú thích; `tomllib` chỉ đọc, không ghi TOML |
| JSON | `json` trong thư viện chuẩn | Phổ biến, kiểu dữ liệu rõ; không hỗ trợ chú thích theo cú pháp JSON chuẩn |
| INI | `configparser` trong thư viện chuẩn | Thuận tiện cho nhóm khóa đơn giản; phần lớn giá trị cần được chuyển kiểu, có hành vi nội suy cần hiểu rõ |
| YAML | Cần thư viện ngoài | Linh hoạt nhưng thêm phụ thuộc; phải chọn chế độ đọc dữ liệu an toàn, không khởi tạo đối tượng tùy ý |

Định dạng không thay thế cho schema. TOML đọc được `port = "abc"` về mặt cú pháp, nhưng ứng dụng vẫn phải từ chối vì `port` cần là số nguyên.

### 4.2. Tệp TOML của ví dụ

Tạo `settings.toml` trong thư mục chạy chương trình:

```toml
[app]
host = "127.0.0.1"
port = 8100
workers = 2
debug = false
```

Giá trị boolean TOML là `false`, không phải chuỗi `"false"`. Bộ nạp minh họa cũng chấp nhận một số biểu diễn dạng chuỗi để dùng chung quy tắc với biến môi trường, nhưng viết đúng kiểu gốc trong tệp vẫn dễ đọc hơn.

Cách đọc cơ bản:

```python
from pathlib import Path
import tomllib

path = Path("settings.toml")
with path.open("rb") as stream:
    document = tomllib.load(stream)
```

Dùng chế độ nhị phân `rb` với `tomllib.load()`. Khi đã có nội dung dạng chuỗi, dùng `tomllib.loads(text)` thay vì truyền chuỗi nội dung cho `load()`.

Sau khi phân tích cú pháp, kiểm tra tiếp:

1. Có bảng `[app]` hay không?
2. Có bảng hoặc khóa lạ, chẳng hạn `workres`, hay không?
3. Mỗi khóa có kiểu và miền giá trị hợp lệ hay không?
4. Khi ghép các nguồn, có vi phạm điều kiện chung của ứng dụng hay không?

Từ chối khóa lạ giúp phát hiện lỗi đánh máy. Nếu chỉ bỏ qua `workres = 4`, ứng dụng vẫn dùng `workers = 1`, và người vận hành có thể tưởng rằng thay đổi đã có hiệu lực.

### 4.3. Đường dẫn cần có quy tắc rõ ràng

Đường dẫn tương đối như `settings.toml` được tính từ **thư mục làm việc hiện tại**, không tự động từ thư mục chứa mã Python. Chạy từ terminal, service manager hoặc container có thể tạo ra các thư mục làm việc khác nhau.

Trong ví dụ:

- `--config` có ưu tiên cao hơn `APP_CONFIG_PATH`.
- Không có cả hai thì không đọc tệp nào.
- Cho phép `~` bằng `Path.expanduser()`.
- Không tự mở rộng `${HOME}` bên trong chuỗi đường dẫn do Python nhận được.
- Nếu đã chọn một tệp mà tệp thiếu, không có quyền đọc hoặc là thư mục thì dừng với lỗi.

Không tìm ngược nhiều thư mục hay đọc một tệp cùng tên tình cờ xuất hiện. Trong triển khai, có thể dùng đường dẫn tuyệt đối để loại bỏ sự phụ thuộc vào thư mục làm việc.

## 5. Đọc đối số dòng lệnh với `argparse`

`argparse` cung cấp phân tích tùy chọn, thông báo lỗi và trợ giúp `--help` mà không cần thư viện ngoài.

```python
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=argparse.SUPPRESS)
parser.add_argument(
    "--debug",
    action=argparse.BooleanOptionalAction,
    default=argparse.SUPPRESS,
)
args = parser.parse_args()
print(vars(args))
```

`BooleanOptionalAction` tạo cả `--debug` và `--no-debug`. Để tắt chế độ debug đã được bật ở nguồn thấp hơn, dùng `--no-debug`; không dùng `--debug false` hay `--debug=false` với kiểu tùy chọn này.

`default=argparse.SUPPRESS` đặc biệt quan trọng khi kết hợp nhiều nguồn. Nếu không truyền `--port`, khóa `port` không xuất hiện trong `vars(args)`. Nhờ đó, bộ nạp biết người dùng chưa ghi đè giá trị từ tệp hoặc môi trường.

Nếu đặt mặc định `8000` ngay trong parser rồi cập nhật toàn bộ `vars(args)` lên cấu hình, `8000` có thể vô tình ghi đè một cổng hợp lệ từ tệp dù người dùng không truyền `--port`.

Trong chương trình hoàn chỉnh dưới đây, các đối số số được giữ dạng chuỗi ở parser rồi chuyển kiểu cùng các nguồn khác. Đây là một lựa chọn để tập trung quy tắc kiểm tra vào một nơi. Cũng có thể dùng `type=int` trong parser, nhưng vẫn phải kiểm tra miền giá trị và bảo đảm hành vi giữa các nguồn nhất quán.

## 6. Sản phẩm mẫu: bộ nạp hoàn chỉnh có kiểm tra và theo dõi nguồn

**Kịch bản đầu-cuối:** Một công cụ báo cáo nội bộ cần chạy trên máy phát triển và staging bằng cùng mã nguồn. Đầu vào của ca thành công gồm `settings.toml` ở mục 4 (`port = 8100`, `workers = 2`, `debug = false`), môi trường `APP_PORT=8200`, `APP_DEBUG=true`, và dòng lệnh `--config ./settings.toml --port 8300 --no-debug`. Giả sử không có biến `APP_*` liên quan nào khác; chưa cung cấp kết nối cơ sở dữ liệu.

**Sản phẩm cần nhận:** Tệp `settings_demo.py` dưới đây, chỉ dùng thư viện chuẩn Python 3.11 trở lên, tạo đối tượng `Settings` và in JSON an toàn. Mục 7 cung cấp lệnh chạy, toàn bộ JSON của ca thành công và các nhánh lỗi để đối chiếu; chương trình chỉ minh họa khâu cấu hình, không tự triển khai dịch vụ web.

Lưu mã sau thành `settings_demo.py`. Chương trình không yêu cầu cài thêm gói ngoài.

```python
from __future__ import annotations

import argparse
from collections.abc import Mapping
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import sys
import tomllib


class ConfigError(Exception):
    """Cấu hình không thể dùng để khởi động ứng dụng."""


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    workers: int
    debug: bool
    database_url: str | None = field(repr=False)


DEFAULTS = {
    "host": "127.0.0.1",
    "port": 8000,
    "workers": 1,
    "debug": False,
    "database_url": None,
}

ENV_KEYS = {
    "APP_HOST": "host",
    "APP_PORT": "port",
    "APP_WORKERS": "workers",
    "APP_DEBUG": "debug",
    "APP_DATABASE_URL": "database_url",
}


def as_host(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("cần chuỗi không rỗng")
    return value.strip()


def as_integer(value: object) -> int:
    # bool là lớp con của int; không chấp nhận True như số 1.
    if type(value) is int:
        return value
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[+-]?[0-9]+", text):
            return int(text)
    raise ValueError("cần số nguyên, không nhận boolean hoặc số thực")


def as_port(value: object) -> int:
    number = as_integer(value)
    if not 1 <= number <= 65535:
        raise ValueError("cần nằm trong khoảng 1..65535")
    return number


def as_workers(value: object) -> int:
    number = as_integer(value)
    if number < 1:
        raise ValueError("cần ít nhất 1 worker")
    return number


def as_boolean(value: object) -> bool:
    if type(value) is bool:
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off"}:
            return False
    raise ValueError("cần true/false, 1/0, yes/no hoặc on/off")


def as_database_url(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("cần chuỗi không rỗng nếu được cung cấp")
    # Không tự cắt khoảng trắng hoặc biến đổi nội dung bí mật.
    return value


CONVERTERS = {
    "host": as_host,
    "port": as_port,
    "workers": as_workers,
    "debug": as_boolean,
    "database_url": as_database_url,
}


def read_file(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except OSError as exc:
        raise ConfigError(f"không đọc được tệp cấu hình: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        # Không đưa toàn bộ nội dung dòng lỗi lên log.
        raise ConfigError(f"tệp TOML không hợp lệ: {path}") from exc

    if set(document) != {"app"} or not isinstance(document["app"], dict):
        raise ConfigError("tệp phải có đúng bảng gốc [app]")
    return document["app"]


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Nạp cấu hình cho ứng dụng báo cáo."
    )
    parser.add_argument(
        "--config", default=argparse.SUPPRESS,
        help="Đường dẫn TOML; ưu tiên hơn APP_CONFIG_PATH",
    )
    parser.add_argument("--host", default=argparse.SUPPRESS)
    parser.add_argument("--port", default=argparse.SUPPRESS)
    parser.add_argument("--workers", default=argparse.SUPPRESS)
    parser.add_argument(
        "--debug", action=argparse.BooleanOptionalAction,
        default=argparse.SUPPRESS,
    )
    return parser


def load_settings(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> tuple[Settings, dict[str, str]]:
    env = dict(os.environ if environ is None else environ)
    cli = vars(make_parser().parse_args(argv))
    values: dict[str, object] = {}
    sources: dict[str, str] = {}

    def merge_layer(layer: Mapping[str, object], source: str) -> None:
        unknown = set(layer) - set(CONVERTERS)
        if unknown:
            raise ConfigError(
                f"{source}: khóa không được hỗ trợ: {', '.join(sorted(unknown))}"
            )
        for key, raw_value in layer.items():
            try:
                value = CONVERTERS[key](raw_value)
            except ValueError as exc:
                # Chỉ nêu khóa và quy tắc, không in raw_value.
                raise ConfigError(f"{source}: {key}: {exc}") from None
            values[key] = value
            sources[key] = source

    merge_layer(DEFAULTS, "default")

    raw_path = cli.pop("config", None)
    if raw_path is None:
        raw_path = env.get("APP_CONFIG_PATH")
    if raw_path is not None:
        if not raw_path.strip():
            raise ConfigError("đường dẫn cấu hình không được rỗng")
        try:
            path = Path(raw_path).expanduser()
        except RuntimeError as exc:
            raise ConfigError("không xác định được thư mục home") from exc
        merge_layer(read_file(path), "file")

    environment_values = {
        key: env[variable]
        for variable, key in ENV_KEYS.items()
        if variable in env
    }
    merge_layer(environment_values, "env")
    merge_layer(cli, "cli")

    # Đặt các điều kiện liên quan nhiều trường ở đây, nếu ứng dụng cần.
    return Settings(**values), sources


def main() -> int:
    try:
        settings, sources = load_settings()
    except ConfigError as exc:
        print(f"Lỗi cấu hình: {exc}", file=sys.stderr)
        return 2

    # Danh sách trường được phép hiển thị, không dùng asdict(settings).
    visible = {
        "host": settings.host,
        "port": settings.port,
        "workers": settings.workers,
        "debug": settings.debug,
        "database_configured": settings.database_url is not None,
        "sources": sources,
    }
    print(json.dumps(visible, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Vì sao tổ chức như vậy?

- `Settings` là đối tượng có kiểu rõ ràng. `frozen=True` ngăn gán lại các trường theo cách thông thường, tránh để một thành phần vô tình đổi cấu hình dùng chung. Nó không tự kiểm tra kiểu lúc chạy; các hàm chuyển đổi mới thực hiện việc đó.
- Mặc định chỉ được khai báo ở một nơi. Parser không có mặc định riêng cạnh tranh với tệp.
- Bộ nạp chỉ đọc các biến thuộc hợp đồng `ENV_KEYS`, không biến toàn bộ môi trường tiến trình thành cấu hình ứng dụng.
- `merge_layer()` từ chối khóa lạ và kiểm tra từng giá trị trước khi ghi đè. Vì vậy lỗi có thể xác định được cả nguồn lẫn khóa, như `env: port`.
- `sources` giải thích vì sao một giá trị có hiệu lực mà không cần in bí mật. Đó là nguồn cung cấp cuối cùng, không phải lịch sử mọi giá trị từng xuất hiện.
- `argv` và `environ` được truyền vào tùy chọn, giúp kiểm thử mà không thay đổi môi trường toàn cục. `None` nghĩa là dùng dữ liệu thật; `environ={}` nghĩa là môi trường rỗng có chủ đích.
- `repr=False` tránh để `database_url` xuất hiện trong biểu diễn mặc định của dataclass. Điều này không tự bảo vệ mọi hình thức tuần tự hóa, logging hoặc truy cập trường.

Bộ nạp dùng schema phẳng nên hợp nhất từng khóa bằng cập nhật dictionary là đủ. Nếu chuyển sang cấu hình lồng nhau, `dict.update()` không thực hiện “deep merge”. Ví dụ, ghi đè `server.port` bằng cách thay toàn bộ dictionary `server` có thể làm mất `server.host`. Khi đó cần định nghĩa quy tắc hợp nhất theo từng trường hoặc từng mô hình có kiểu.

## 7. Chạy ví dụ và đọc kết quả

Các lệnh dưới đây dùng cú pháp shell kiểu POSIX, chẳng hạn Bash. Đứng trong thư mục có `settings_demo.py` và `settings.toml`.

### 7.1. Chỉ dùng mặc định

Trong môi trường không có các biến `APP_*` liên quan:

```bash
python settings_demo.py
```

Cấu hình có `host = "127.0.0.1"`, `port = 8000`, `workers = 1`, `debug = false`; mọi khóa có nguồn `default`. Chương trình không tự tìm `settings.toml` chỉ vì tệp đó đang tồn tại.

### 7.2. Tệp, môi trường và dòng lệnh cùng xuất hiện

Với tệp TOML ở phần trước:

```bash
APP_PORT=8200 APP_DEBUG=true python settings_demo.py \
  --config ./settings.toml --port 8300 --no-debug
```

Các trường chính trong kết quả:

```json
{
  "host": "127.0.0.1",
  "port": 8300,
  "workers": 2,
  "debug": false,
  "database_configured": false,
  "sources": {
    "host": "file",
    "port": "cli",
    "workers": "file",
    "debug": "cli",
    "database_url": "default"
  }
}
```

`host` có giá trị giống mặc định nhưng nguồn vẫn là `file`, vì tệp đã chủ động cung cấp khóa đó. `--no-debug` được ghi nhận là một giá trị `False` có chủ đích, không bị nhầm với việc không truyền tùy chọn.

Ca thành công trả mã thoát `0`. Kết quả cho thấy ba lựa chọn thiết kế cùng hoạt động: hợp nhất từng khóa giữ được `workers` từ tệp, `SUPPRESS` giữ được ý nghĩa “không truyền”, và bản đồ `sources` giải thích kết quả mà không lộ URL cơ sở dữ liệu. Các nhánh ngoại lệ ở mục 7.4 kiểm chứng chính sách dừng sớm thay vì âm thầm chạy tiếp.

### 7.3. Chọn tệp qua môi trường

```bash
APP_CONFIG_PATH=./settings.toml python settings_demo.py
```

Nếu truyền thêm `--config ./other.toml`, chương trình chỉ đọc `other.toml`. Một `APP_CONFIG_PATH` sai không làm hỏng lần chạy này nếu đã có `--config` hợp lệ, vì lựa chọn đường dẫn đã được giải quyết trước khi đọc tệp.

### 7.4. Những lần chạy phải thất bại

```bash
APP_PORT=hello python settings_demo.py
APP_PORT=70000 python settings_demo.py
APP_DEBUG=maybe python settings_demo.py
APP_WORKERS='' python settings_demo.py
python settings_demo.py --config ./khong-ton-tai.toml
python settings_demo.py --workers 0
python settings_demo.py --debug=false
```

Các lỗi dữ liệu được in ra `stderr` với mã thoát `2`; lỗi cú pháp dòng lệnh do `argparse` xử lý cũng dùng mã thoát `2`. Có thể kiểm tra mã thoát ngay sau lệnh bằng `echo $?` trong Bash.

Trường hợp sau cũng thất bại theo chính sách kiểm tra từng nguồn:

```bash
APP_PORT=hello python settings_demo.py --port 8300
```

Cổng trên dòng lệnh đúng không che giấu được biến môi trường sai. Trái lại, một giá trị mặc định không được khai báo trong nguồn thấp hơn sẽ không cản trở nguồn cao hơn.

Không nên dùng `except Exception: dùng_mặc_định()` bao quanh toàn bộ quy trình. Cách đó có thể làm một dịch vụ tưởng đã kết nối đúng hệ thống nhưng thực ra đang chạy với cấu hình khác.

## 8. Tích hợp vào ứng dụng và kiểm thử

### 8.1. Nạp ở ranh giới khởi động

Trong công cụ dòng lệnh, điểm nạp thường nằm trong `main()`. Trong ứng dụng web, đặt nó ở lớp khởi động hoặc application factory trước khi tạo các tài nguyên phụ thuộc cấu hình.

Không tự đọc `sys.argv` từ một thư viện được máy chủ WSGI/ASGI nhập vào: các đối số lúc đó có thể là của máy chủ, không phải của ứng dụng. Có thể tách lệnh launcher riêng, hoặc gọi bộ nạp với `argv=[]` để chỉ dùng tệp và môi trường. Việc này cần ăn khớp với cách máy chủ thực sự tạo worker.

Đối tượng cấu hình nên được truyền vào lớp dịch vụ hoặc hàm tạo thay vì để nhiều module tự gọi `os.getenv()` lúc import. Điều đó giúp kiểm thử, tránh trạng thái khó thay đổi và làm rõ thành phần nào cần những thiết lập nào.

`workers` trong ví dụ mới là dữ liệu đã đọc, không tự tạo tiến trình. Muốn thay đổi số worker thực tế, lớp khởi động phải chuyển nó sang cơ chế mà máy chủ hỗ trợ. Cũng tương tự, `debug=True` không tự bật một tính năng nào nếu ứng dụng không sử dụng trường đó.

### 8.2. Kiểm thử mà không phụ thuộc máy đang chạy

Hai phép kiểm tra nhỏ có thể đặt trong một tệp kiểm thử riêng của dự án:

```python
from settings_demo import ConfigError, load_settings


def test_cli_overrides_environment():
    settings, sources = load_settings(
        ["--port", "9300", "--no-debug"],
        {"APP_PORT": "9200", "APP_DEBUG": "true"},
    )
    assert settings.port == 9300
    assert settings.debug is False
    assert sources["port"] == "cli"


def test_invalid_environment_is_not_hidden():
    try:
        load_settings(["--port", "9300"], {"APP_PORT": "wrong"})
    except ConfigError as exc:
        assert "env: port" in str(exc)
    else:
        raise AssertionError("Phải từ chối APP_PORT không hợp lệ")
```

Các hàm trên minh họa nội dung cần kiểm tra; cần được test runner của dự án gọi thì mới thực sự chạy. Khi bổ sung kiểm thử tệp, dùng thư mục tạm và truyền đường dẫn bằng `--config`, không dựa vào tệp cấu hình thật của người phát triển.

Ma trận kiểm thử nên bao gồm:

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Không cung cấp nguồn ngoài | Dùng đủ các mặc định, không tự tìm tệp |
| Mỗi nguồn cung cấp một vài khóa | Các khóa còn lại vẫn được giữ |
| Cùng khóa ở nhiều nguồn | Thứ tự ưu tiên đúng và có thông tin nguồn |
| `--no-debug` ghi đè `true` | Kết quả thật sự là `False` |
| Biến vắng mặt và biến rỗng | Không bị đánh đồng |
| Số thực, boolean ở trường số, số ngoài miền | Bị từ chối |
| Tệp thiếu, hỏng cú pháp, sai bảng, sai khóa | Thông báo lỗi có thể hành động được |
| Giá trị sai ở nguồn bị ghi đè | Vẫn thất bại theo chính sách đã chọn |
| Cấu hình có thông tin đăng nhập | Không xuất hiện trong đầu ra chẩn đoán |

### 8.3. Bảo vệ bí mật và tính ổn định

Biến môi trường không phải kho bí mật tuyệt đối. Chúng có thể bị lộ qua công cụ chẩn đoán, dump hoặc quy trình vận hành có quyền truy cập. Với môi trường triển khai, dùng cơ chế cấp bí mật phù hợp của nền tảng, hạn chế quyền truy cập và không ghi toàn bộ môi trường lên log.

Tệp chứa mật khẩu không được đưa vào kho mã nguồn chỉ vì có đuôi `.toml` hay `.env`. Có thể đưa tệp ví dụ không có bí mật vào kho mã nguồn, còn giá trị thật phải được quản lý riêng. Bỏ qua một tệp trong Git không xóa bí mật đã từng được commit.

Không in toàn bộ `Settings`, toàn bộ dictionary sau hợp nhất hoặc toàn bộ URL kết nối khi báo lỗi. Ngay cả URL cũng có thể chứa tên người dùng, mật khẩu hoặc token. Cách hiển thị theo danh sách cho phép trong chương trình an toàn hơn việc cố đoán mọi trường cần che.

Cấu hình trong bài được đọc thành một snapshot tại thời điểm khởi động. Sửa tệp không tự thay đổi cấu hình của tiến trình đang chạy. Nếu cần nạp lại khi đang hoạt động, phải thiết kế thêm việc kiểm tra cấu hình mới, thay thế đồng bộ và xử lý các tài nguyên như connection pool; không chỉ đọc lại tệp trong từng request.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `bool(os.getenv("APP_DEBUG"))` bật debug dù nhận `"false"` | Chuỗi không rỗng được coi là đúng; có thể bật chức năng chẩn đoán ngoài ý muốn | Sai: `bool("false")` → Đúng: `as_boolean("false")`, kết quả `False`; từ chối biểu diễn ngoài tập đã công bố |
| Dùng `os.getenv("APP_PORT") or "8000"` và chấp nhận biến rỗng | Toán tử `or` đánh đồng vắng mặt với `""`, che cấu hình hỏng | So sánh với `None` để nhận biết thiếu; để bộ chuyển đổi từ chối chuỗi rỗng |
| Parser đặt `default=8000`, rồi cập nhật cả `vars(args)` | Giá trị mặc định CLI ghi đè tệp dù người dùng không truyền `--port` | Đặt `default=argparse.SUPPRESS`; chỉ hợp nhất những khóa thực sự xuất hiện |
| Chạy với `--debug false` hoặc `--debug=false` | `BooleanOptionalAction` không nhận đối số boolean; parser dừng vì sai cú pháp | Dùng `--debug` để bật và `--no-debug` để tắt; kiểm thử cả hai nhánh |
| Tệp có `workres = 4` nhưng ứng dụng vẫn chạy như một worker | Bộ nạp bỏ qua khóa lạ khiến lỗi đánh máy bị che giấu | Kiểm tra `set(layer) - set(CONVERTERS)` và báo khóa không hỗ trợ, rồi sửa thành `workers` |
| Mở TOML bằng `open(path, "r")`, hoặc cho rằng đọc được TOML là cấu hình đã đúng | `tomllib.load()` cần tệp nhị phân; cú pháp đúng vẫn có thể chứa kiểu hoặc miền giá trị sai | Mở bằng `path.open("rb")`, sau đó kiểm tra bảng, khóa và từng giá trị bằng schema |
| Tệp được chỉ định bị thiếu nhưng chương trình bắt mọi lỗi và dùng mặc định | Ngoại lệ bị nuốt, ứng dụng có thể chạy sai môi trường hoặc sai kết nối | Không chọn tệp thì mới bỏ qua lớp tệp; đã chọn thì báo `ConfigError`, trả mã `2` và không khởi tạo tài nguyên |
| In `os.environ`, `asdict(settings)` hoặc URL kết nối để tìm lỗi | Đầu ra có thể chứa mật khẩu và token; `repr=False` không bảo vệ các cách xuất này | Chỉ xuất trường được phép như `port`, `debug`, `database_configured` và `sources`; thông báo lỗi nêu khóa, không nêu giá trị thô |

## Bài thực hành

Thực hiện mỗi bài với đầu vào riêng bên dưới; không kế thừa môi trường hoặc tệp của bài khác. Có thể gọi `load_settings(argv, environ)` để chủ động cô lập biến môi trường.

### Bài 1. Tính ưu tiên theo từng khóa

Tệp `settings.toml` chứa:

```toml
[app]
host = "127.0.0.1"
port = 8400
workers = 3
debug = true
```

Giả sử môi trường chỉ có các biến liên quan này:

```text
APP_PORT=8500
APP_WORKERS=4
APP_DEBUG=false
```

Ứng dụng nhận đối số:

```text
--config ./settings.toml --workers 2 --debug
```

**Yêu cầu đầu ra:** Lập bảng giá trị và nguồn cuối cùng của `port`, `workers`, `debug`. Tính lại riêng trường `debug` nếu bỏ `--debug`, đồng thời giải thích vì sao các khóa không được truyền trên CLI vẫn được giữ.

### Bài 2. Từ chối dữ liệu sai dù có ghi đè

Không chọn tệp cấu hình. Xét ba lần gọi độc lập:

```python
load_settings(["--port", "8300"], {"APP_PORT": "70000"})
load_settings(["--workers", "2"], {"APP_WORKERS": "two"})
load_settings([], {"APP_WORKERS": ""})
```

**Yêu cầu đầu ra:** Với mỗi lần gọi, ghi loại ngoại lệ và phần thông báo chỉ ra nguồn, khóa, quy tắc bị vi phạm. Nêu mã thoát nếu đầu vào tương đương đi qua `main()`, và lý do không được dùng giá trị CLI để che lỗi môi trường. Không đưa giá trị thô vào thông báo lỗi mới.

### Bài 3. Chọn tệp và phát hiện khóa đánh máy

Trong tình huống giả định này, thư mục làm việc là `/srv/report`; cả hai tệp dưới đây đều tồn tại và đọc được. Môi trường chỉ chứa `APP_CONFIG_PATH=./bad.toml`.

`good.toml`:

```toml
[app]
port = 8600
workers = 2
debug = true
```

`bad.toml`:

```toml
[app]
port = 8600
workres = 5
```

**Yêu cầu đầu ra:** Với CLI `--config ./good.toml --no-debug`, xác định đường dẫn được đọc, giá trị và nguồn của `host`, `port`, `workers`, `debug`. Sau đó bỏ riêng `--config ./good.toml`, giữ `--no-debug`: xác định lỗi và sửa tối thiểu nội dung `bad.toml` để lần chạy thành công. Phân biệt việc chọn đường dẫn tệp với việc kiểm tra giá trị cấu hình đã đọc.

### Bài 4. Mở rộng hợp đồng với thời gian chờ

Từ bộ nạp hiện có, thêm `timeout_seconds`, mặc định `10`, nhận từ `[app]`, `APP_TIMEOUT_SECONDS` và `--timeout-seconds`; chỉ chấp nhận số nguyên dương, đơn vị giây.

**Yêu cầu đầu ra:** Chỉ rõ các thay đổi ở dataclass, mặc định, ánh xạ môi trường, bộ chuyển đổi, parser và JSON được phép hiển thị. Viết kiểm thử cho mặc định, ưu tiên CLI trên môi trường, giá trị `0`, chuỗi rỗng, số thực và boolean. Bổ sung một kiểm thử tệp có `timeout_seconds = 20` kết hợp môi trường `30` và CLI `40`, rồi một ca tệp sai `0` vẫn bị từ chối dù CLI là `40`. Đầu vào môi trường của kiểm thử phải được truyền tường minh, không phụ thuộc máy đang chạy.

## Câu hỏi tự kiểm tra

1. `os.environ.get("APP_PORT")` trả gì khi biến vắng mặt và khi biến tồn tại nhưng rỗng? Tại sao không luôn dùng `or` để đặt mặc định?
2. Vì sao `bool("false")` trả `True`, còn `as_boolean("false")` của bài trả `False`?
3. `default=argparse.SUPPRESS` khác đặt mặc định `8000` trong parser như thế nào khi có tệp cấu hình?
4. Một tệp TOML đọc được bằng `tomllib` có chắc đáp ứng hợp đồng ứng dụng không? Nêu hai kiểm tra vẫn phải thực hiện.
5. Vì sao `APP_PORT=hello` vẫn gây lỗi khi có `--port 8300`, nhưng `APP_CONFIG_PATH` sai có thể không gây lỗi khi có `--config` hợp lệ?
6. `frozen=True` và `repr=False` bảo vệ những gì? Vì sao vẫn cần danh sách trường được phép xuất JSON?
7. Điều gì có thể xảy ra nếu một thư viện được máy chủ WSGI/ASGI import tự gọi `parse_args()`? Khi nào nên gọi `load_settings(argv=[])`?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Khóa | Giá trị cuối cùng | Nguồn |
| --- | --- | --- |
| `port` | `8500` | `env` |
| `workers` | `2` | `cli` |
| `debug` | `True` | `cli` |

Bỏ `--debug` thì `debug = False` từ `env`; giá trị `true` trong tệp bị ghi đè. Parser dùng `SUPPRESS`, nên không tạo một giá trị debug mặc định để ghi đè môi trường khi tùy chọn bị bỏ. Hợp nhất theo từng khóa cũng giữ `port` từ môi trường vì CLI chỉ cung cấp `workers` và `debug`.

### Bài 2

| Lần gọi | Ngoại lệ và thông báo từ bộ nạp |
| --- | --- |
| `APP_PORT` ngoài miền | `ConfigError: env: port: cần nằm trong khoảng 1..65535` |
| `APP_WORKERS` không phải số nguyên | `ConfigError: env: workers: cần số nguyên, không nhận boolean hoặc số thực` |
| `APP_WORKERS` rỗng | `ConfigError: env: workers: cần số nguyên, không nhận boolean hoặc số thực` |

`load_settings()` phát sinh ngoại lệ, chưa tự đặt mã thoát. Nếu đi qua `main()`, hàm bắt lỗi, in tiền tố `Lỗi cấu hình:` lên `stderr` và trả `2`. Chính sách kiểm tra từng nguồn phát hiện môi trường hỏng trước khi hợp nhất CLI, nên ngay cả `--workers 2` hợp lệ cũng không sửa hộ `APP_WORKERS=two`. Hai ca chuỗi sai và chuỗi rỗng có cùng thông báo quy tắc nhưng vẫn đều bị từ chối thay vì rơi về mặc định.

### Bài 3

Đọc `/srv/report/good.toml`; `--config` chọn tệp trước, nên không mở `bad.toml`. Đường dẫn tương đối dựa vào thư mục làm việc đã cho, không phải vị trí `settings_demo.py`.

| Khóa | Giá trị | Nguồn |
| --- | --- | --- |
| `host` | `"127.0.0.1"` | `default` |
| `port` | `8600` | `file` |
| `workers` | `2` | `file` |
| `debug` | `False` | `cli` |

Khi bỏ `--config`, bộ nạp mở `/srv/report/bad.toml`, rồi báo `ConfigError: file: khóa không được hỗ trợ: workres`. Sửa `workres = 5` thành `workers = 5` là đủ: khi đó cổng `8600` và số worker `5` đến từ tệp, debug `False` từ CLI. Đây không phải bỏ qua giá trị sai trong lớp cấu hình: đường dẫn môi trường không được chọn trong ca đầu nên không có lớp dữ liệu nào từ tệp đó để kiểm tra.

### Bài 4

Thêm trường `timeout_seconds: int` vào `Settings`. Cập nhật các dictionary và định nghĩa hàm chuyển đổi **trước** khi thêm nó vào `CONVERTERS`:

```python
DEFAULTS["timeout_seconds"] = 10
ENV_KEYS["APP_TIMEOUT_SECONDS"] = "timeout_seconds"


def as_timeout_seconds(value: object) -> int:
    number = as_integer(value)
    if number <= 0:
        raise ValueError("cần số nguyên dương, đơn vị giây")
    return number


CONVERTERS["timeout_seconds"] = as_timeout_seconds
```

Các dòng cập nhật dictionary phải nằm sau phần khai báo dictionary tương ứng và trước lần nạp cấu hình đầu tiên. Trong `make_parser()`, thêm dòng sau trước `return parser`:

```python
parser.add_argument("--timeout-seconds", default=argparse.SUPPRESS)
```

Tên tùy chọn được `argparse` chuyển thành khóa `timeout_seconds`. Trong `visible` của `main()`, thêm `"timeout_seconds": settings.timeout_seconds`; đây là trường không chứa bí mật nên có thể công bố. Cập nhật cả bảng hợp đồng với đơn vị giây. Chỉ thêm khóa TOML mà không cập nhật schema sẽ bị coi là khóa lạ; bỏ trường dataclass thì `Settings(**values)` không nhận được khóa mới.

Ví dụ kiểm thử sau dùng `unittest` thuộc thư viện chuẩn; đặt vào tệp kiểm thử của dự án sau khi đã sửa `settings_demo.py`. `TemporaryDirectory` giữ dữ kiện tệp độc lập với cấu hình thật:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from settings_demo import ConfigError, load_settings


class TimeoutSettingsTests(unittest.TestCase):
    def test_default_and_cli(self):
        settings, sources = load_settings([], {})
        self.assertEqual(settings.timeout_seconds, 10)
        self.assertEqual(sources["timeout_seconds"], "default")
        settings, sources = load_settings(
            ["--timeout-seconds", "40"],
            {"APP_TIMEOUT_SECONDS": "30"},
        )
        self.assertEqual(settings.timeout_seconds, 40)
        self.assertEqual(sources["timeout_seconds"], "cli")

    def test_invalid_environment(self):
        for raw in ("0", "", "1.5", "true"):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(
                    ConfigError, "env: timeout_seconds"
                ):
                    load_settings([], {"APP_TIMEOUT_SECONDS": raw})

    def test_file_and_precedence(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text(
                "[app]\ntimeout_seconds = 20\n", encoding="utf-8"
            )
            settings, sources = load_settings(
                ["--config", str(path)], {}
            )
            self.assertEqual(settings.timeout_seconds, 20)
            self.assertEqual(sources["timeout_seconds"], "file")
            settings, sources = load_settings(
                ["--config", str(path), "--timeout-seconds", "40"],
                {"APP_TIMEOUT_SECONDS": "30"},
            )
            self.assertEqual(settings.timeout_seconds, 40)
            self.assertEqual(sources["timeout_seconds"], "cli")
            for invalid in ("0", "1.5", "true"):
                path.write_text(
                    f"[app]\ntimeout_seconds = {invalid}\n",
                    encoding="utf-8",
                )
                with self.subTest(toml_value=invalid):
                    with self.assertRaisesRegex(
                        ConfigError, "file: timeout_seconds"
                    ):
                        load_settings(
                            ["--config", str(path), "--timeout-seconds", "40"],
                            {},
                        )


if __name__ == "__main__":
    unittest.main()
```

`as_integer()` từ chối số thực và cả boolean TOML trước khi kiểm tra tính dương, tránh chấp nhận `True` như `1`. Các kiểm thử xác nhận cả nguồn cuối cùng và lỗi ở lớp thấp hơn; truyền `{}` giúp biến môi trường thật không chen vào kết quả.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. Biến vắng mặt cho `None`, biến tồn tại nhưng rỗng cho `""`. `or` xem cả hai là sai nên tự thay bằng mặc định; bộ nạp cần phân biệt để từ chối giá trị rỗng được cung cấp sai.
2. `bool()` kiểm tra tính đúng/sai của đối tượng, không diễn giải ngôn ngữ cấu hình; mọi chuỗi không rỗng đều đúng. `as_boolean()` đối chiếu tập biểu diễn đã công bố nên hiểu `"false"` là tắt và báo lỗi với chuỗi không được hỗ trợ.
3. `SUPPRESS` bỏ hẳn khóa chưa được truyền khỏi namespace, để tệp hoặc môi trường giữ quyền cung cấp giá trị. Mặc định `8000` trong parser tạo một khóa có mặt dù người vận hành không chọn nó, có thể ghi đè nhầm nguồn thấp hơn.
4. Không. Ngoài cú pháp, phải kiểm tra cấu trúc chỉ có bảng gốc `[app]` và khóa được hỗ trợ, rồi kiểm tra kiểu cùng miền giá trị như cổng `1..65535`; TOML có thể chứa `port = "abc"` mà vẫn đúng cú pháp.
5. Hai cơ chế ở hai bước khác nhau: `APP_PORT` thuộc lớp cấu hình được chọn và phải hợp lệ trước khi hợp nhất CLI; còn đường dẫn là lựa chọn giữa `--config` và `APP_CONFIG_PATH`. Khi CLI đã chọn tệp, tệp từ môi trường không được đọc, nên lỗi của đường dẫn không được chọn không tác động lần chạy.
6. `frozen=True` ngăn gán lại trường theo cách thông thường, không tự kiểm tra kiểu; `repr=False` chỉ bỏ trường khỏi biểu diễn mặc định của dataclass. `asdict()`, truy cập trực tiếp hay JSON tự viết vẫn có thể lộ URL, vì vậy chỉ xuất trường thuộc danh sách cho phép.
7. Parser có thể nhận nhầm đối số của máy chủ thành đối số ứng dụng và làm worker dừng vì tùy chọn không nhận ra. Dùng `argv=[]` khi cần nạp tệp/môi trường mà không tiêu thụ `sys.argv` của máy chủ, hoặc tách launcher có giao diện CLI riêng phù hợp cách triển khai.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố đủ tên khóa, kiểu, đơn vị, mặc định và miền hợp lệ trong hợp đồng cấu hình.
- [ ] Kiểm thử thứ tự mặc định → tệp → môi trường → CLI với các khóa trùng và không trùng nhau; xác nhận cả giá trị lẫn `sources`.
- [ ] Bỏ tùy chọn CLI không tạo khóa ghi đè; `--no-debug` thực sự ghi đè `true` thành `False`.
- [ ] Phân biệt biến vắng mặt với chuỗi rỗng; kiểm thử boolean, số thực và số ngoài miền tại đúng bộ chuyển đổi.
- [ ] Tệp được chọn nhưng thiếu, sai cú pháp, sai bảng hoặc có khóa lạ đều chặn khởi động, không rơi về mặc định.
- [ ] Kiểm thử một giá trị sai ở nguồn thấp vẫn gây lỗi dù nguồn cao cung cấp giá trị đúng, đúng chính sách đã công bố.
- [ ] Xác định rõ thư mục làm việc và thứ tự chọn `--config`/`APP_CONFIG_PATH`; không tự dò tệp ngoài quy tắc.
- [ ] Đầu ra lỗi không in giá trị thô; JSON chẩn đoán chỉ chứa trường được phép, không chứa URL hoặc toàn bộ môi trường.
- [ ] Bộ kiểm thử truyền `argv` và `environ` tường minh, dùng tệp tạm và bao phủ nhánh thành công lẫn nhánh lỗi.
- [ ] Lớp khởi động WSGI/ASGI không phân tích nhầm đối số máy chủ; chỉ tạo tài nguyên sau khi cấu hình hợp lệ và không giả định sửa tệp sẽ tự nạp lại.

## Tổng kết

Điểm cốt lõi không nằm ở số lượng nguồn cấu hình được hỗ trợ. Một bộ nạp tốt phải trả lời được bốn câu hỏi: **giá trị đến từ đâu, có được cung cấp thật hay không, có đúng kiểu và ràng buộc không, và khi có lỗi thì ứng dụng dừng như thế nào**.

## Tài liệu tham khảo

- [Python — `os.environ`](https://docs.python.org/3/library/os.html#os.environ): Tra cứu ánh xạ biến môi trường của tiến trình và hành vi đọc, cập nhật môi trường qua Python.
- [Python — `tomllib`](https://docs.python.org/3/library/tomllib.html): Tra cứu `load()`, `loads()`, các kiểu dữ liệu TOML được chuyển đổi và lỗi phân tích cú pháp.
- [Python — `argparse`](https://docs.python.org/3/library/argparse.html): Tra cứu `SUPPRESS`, `BooleanOptionalAction`, namespace và hành vi trợ giúp/báo lỗi của giao diện dòng lệnh.
- [Python — `pathlib`](https://docs.python.org/3/library/pathlib.html): Tra cứu `Path`, mở tệp và `expanduser()` khi thiết kế quy tắc đường dẫn cấu hình.
