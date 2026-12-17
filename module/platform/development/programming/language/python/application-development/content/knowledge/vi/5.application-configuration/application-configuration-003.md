# Thứ tự ưu tiên giữa giá trị mặc định và các nguồn cấu hình

> **Trọng tâm bài học:** Xác định giá trị hiệu lực và nguồn thắng của từng khóa khi ứng dụng Python nhận cấu hình từ mặc định, tệp, môi trường và CLI. **Nguyên tắc cốt lõi:** Chỉ giá trị thực sự được khai báo mới tham gia ghi đè; thứ tự ưu tiên, chính sách kiểm tra lỗi và cách chọn tệp phải là một hợp đồng được kiểm thử, không phải suy đoán.

## Mục tiêu học tập

- Tính đúng giá trị và nguồn của từng khóa theo hợp đồng `mặc định < tệp < môi trường < CLI`.
- Phân biệt khóa vắng mặt với giá trị `False`, chuỗi rỗng, `null` và giá trị sai kiểu để chọn cách xử lý phù hợp.
- Xây dựng bộ nạp tách chọn tệp, chuyển kiểu, kiểm tra từng lớp và hợp nhất có theo dõi nguồn.
- Kiểm chứng thứ tự ưu tiên bằng ca thử độc lập, bao gồm ghi đè thành `False` và lỗi ở lớp bị che.
- Chẩn đoán cấu hình không thay đổi mà không nhầm tham số của ứng dụng với tham số của máy chủ WSGI/ASGI hoặc làm lộ bí mật.

Một ứng dụng Python có thể nhận cùng một tham số từ nhiều nơi: giá trị viết sẵn trong mã, tệp JSON hoặc TOML, biến môi trường, tham số dòng lệnh hay một dịch vụ quản lý cấu hình. Khi những nơi này đưa ra giá trị khác nhau, ứng dụng cần một quy tắc rõ ràng để quyết định giá trị nào có hiệu lực.

Quy tắc ấy không chỉ phục vụ lập trình viên. Người triển khai dịch vụ web cần biết vì sao tiến trình vẫn nghe ở cổng cũ; người vận hành tác vụ nền cần biết cấu hình kết nối nào được dùng; người chạy công cụ dòng lệnh cần biết một tùy chọn chỉ ảnh hưởng lần chạy hiện tại hay đã thay đổi mặc định lâu dài.

Bài này xây dựng một cơ chế ưu tiên có thể giải thích và kiểm thử được. Ví dụ dùng thư viện chuẩn Python, không phụ thuộc một framework web cụ thể.

## 1. Cấu hình hiệu lực là kết quả của một quy trình

Cần phân biệt bốn việc:

1. **Phát hiện nguồn:** đọc tệp nào, tên biến môi trường nào, cờ dòng lệnh nào.
2. **Xác định nguồn có cung cấp giá trị hay không:** một khóa vắng mặt khác với một khóa có giá trị rỗng.
3. **Giải quyết xung đột:** nếu nhiều nguồn cùng cung cấp một khóa thì nguồn nào thắng.
4. **Chuyển kiểu và kiểm tra:** giá trị có đúng kiểu, đúng miền và đáp ứng ràng buộc của ứng dụng không.

Kết quả cuối cùng gọi là **cấu hình hiệu lực**: tập giá trị mà ứng dụng thực sự sử dụng sau khi hoàn tất quy trình trên. Việc một giá trị tồn tại trong tệp không có nghĩa là nó đang có hiệu lực.

Với một khóa `k`, có thể diễn đạt quy tắc chọn như sau:

```text
Các nguồn được sắp từ ưu tiên thấp đến cao.
Giá trị của k lấy từ nguồn ưu tiên cao nhất có khai báo k.
Nếu không có nguồn nào khai báo k, dùng mặc định nếu có.
Nếu k bắt buộc mà vẫn thiếu, dừng khởi động với lỗi rõ ràng.
```

“Mặc định” cũng có thể được coi là lớp cấu hình thấp nhất. Nhưng một bí mật như mật khẩu cơ sở dữ liệu thường không nên có giá trị mặc định dùng được. Thiếu bí mật bắt buộc thì báo lỗi, không tự chuyển sang thông tin đăng nhập mẫu.

Không có thứ tự ưu tiên chung áp dụng tự động cho mọi chương trình Python. Thứ tự là hợp đồng do ứng dụng hoặc thư viện cấu hình quy định. Cần đọc và kiểm thử hợp đồng thực tế thay vì suy đoán từ tên nguồn.

## 2. Xây dựng một hợp đồng ưu tiên dễ dự đoán

Trong ví dụ của bài, chọn thứ tự từ thấp đến cao:

```text
Giá trị mặc định < Tệp cấu hình được chọn < Biến môi trường < Tham số CLI
```

Sơ đồ dưới đây mô tả đường đi thành công và nhánh dừng khi cấu hình không hợp lệ. Quyết định chọn đường dẫn tệp xảy ra trước việc hợp nhất nội dung từng khóa:

```mermaid
flowchart TD
    A["Đọc CLI và môi trường tiến trình"] --> B["Chọn tệp: --config thắng APP_CONFIG"]
    B --> C{"Có đường dẫn tệp được khai báo?"}
    C -->|Có| D["Đọc tệp thành JSON object"]
    C -->|Không| E["Dùng lớp tệp rỗng"]
    D -->|Thành công| F["Xếp lớp: mặc định, tệp, môi trường, CLI"]
    D -->|Lỗi đọc hoặc JSON| X["Dừng khởi động với ConfigError"]
    E --> F
    F --> G["Chuẩn hóa và kiểm tra từng lớp"]
    G --> H{"Mọi giá trị khai báo hợp lệ?"}
    H -->|Không| X
    H -->|Có| I["Hợp nhất thấp đến cao và lưu nguồn từng khóa"]
    I --> J["Trả về Settings bất biến và bảng nguồn"]
```

Sơ đồ gom các bước kiểm tra thành một nút để dễ đọc. Trong mã, mỗi lớp được kiểm tra rồi mới hợp nhất; chỉ khi mọi lớp hợp lệ mới trả về kết quả cuối cùng.

| Lớp | Mục đích trong ví dụ | Ví dụ |
|---|---|---|
| Mặc định trong mã | Cho phép chạy an toàn ở máy phát triển | `port = 8000`, `debug = False` |
| Tệp cấu hình | Khai báo một bộ cấu hình dùng cùng nhau | `app.json` có `port: 8100` |
| Biến môi trường | Thay đổi theo môi trường triển khai | `APP_PORT=8200` |
| CLI | Ghi đè có chủ đích cho lần chạy này | `--port 8300` |

Thứ tự này phù hợp với một công cụ có CLI là điểm điều khiển cuối cùng. Một nền tảng triển khai khác có thể bắt buộc cấu hình quản trị thắng cả CLI. Khi đó cần đổi hợp đồng, mã hợp nhất và bộ kiểm thử đồng thời.

### Ưu tiên được áp dụng theo từng khóa

Giả sử các nguồn cung cấp:

| Nguồn | `host` | `port` | `debug` |
|---|---|---:|---|
| Mặc định | `127.0.0.1` | `8000` | `False` |
| Tệp | `0.0.0.0` | `8100` | `true` |
| Biến môi trường | Không khai báo | `8200` | Không khai báo |
| CLI | Không khai báo | `8300` | `--no-debug` |

Kết quả:

```text
host  = "0.0.0.0"   nguồn: tệp
port  = 8300        nguồn: CLI
debug = False       nguồn: CLI
```

Không phải “CLI thắng nên chỉ dùng CLI và bỏ cả tệp”. Chỉ những khóa CLI thực sự cung cấp mới thay thế giá trị của các lớp thấp hơn.

Việc hợp nhất này thường không có tính giao hoán: nạp A rồi B có thể khác nạp B rồi A. Vì thế, thứ tự gọi hàm hoặc thứ tự tạo đối tượng cũng là một phần hành vi của hệ thống.

### Phân biệt chọn tệp với ghi đè nội dung tệp

Cờ `--config` trả lời câu hỏi “đọc tệp nào”; cờ `--port` trả lời câu hỏi “cổng nào có hiệu lực”. Đây là hai quyết định khác nhau.

Bài này quy định:

- Có `--config PATH` thì đọc đúng `PATH`.
- Nếu không có cờ đó, dùng đường dẫn trong `APP_CONFIG` nếu biến này tồn tại.
- Nếu cả hai đều không tồn tại, không đọc tệp nào.
- Đường dẫn đã khai báo nhưng rỗng, không tồn tại hoặc không đọc được là lỗi. Không âm thầm bỏ qua rồi chạy bằng mặc định.
- Đường dẫn tương đối được hiểu theo thư mục làm việc hiện tại của tiến trình.

Nếu ứng dụng tự tìm `app.json` ở nhiều thư mục, nó cần một hợp đồng tìm kiếm riêng. Không để cách gọi chương trình từ thư mục khác vô tình chọn một tệp ngoài dự kiến.

## 3. Những trường hợp không thể giải quyết bằng “giá trị mới ghi đè giá trị cũ”

### Vắng mặt không đồng nghĩa với rỗng, sai hoặc có giá trị false

| Đầu vào | Ý nghĩa cần xác định | Chính sách trong bài |
|---|---|---|
| Không có `APP_PORT` | Nguồn môi trường không cung cấp khóa | Giữ giá trị từ lớp thấp hơn |
| `APP_PORT=""` | Khóa có mặt nhưng chuỗi rỗng | Báo lỗi |
| `APP_PORT="abc"` | Khóa có mặt nhưng sai kiểu | Báo lỗi |
| `APP_PORT="0"` | Chuyển được sang số, nhưng ngoài miền cổng lắng nghe đã chọn | Báo lỗi |
| `APP_DEBUG="false"` | Giá trị boolean hợp lệ | Ghi đè thành `False` |
| Tệp có `"port": null` | Có khóa với giá trị JSON null | Báo lỗi, không coi là thiếu |

Cổng `0` có ý nghĩa riêng trong một số API mạng, nhưng ví dụ này chủ động chỉ cho phép `1..65535`. Miền giá trị phải theo yêu cầu của ứng dụng, không theo việc phép chuyển kiểu có thành công hay không.

Đừng dùng toán tử `or` để mô phỏng cơ chế ưu tiên cho mọi kiểu:

```python
# Sai khi False, 0 hoặc chuỗi rỗng là giá trị hợp lệ của tham số.
effective = cli_value or env_value or file_value or default_value
```

Biểu thức này chọn giá trị “truthy” đầu tiên, không chọn nguồn đầu tiên **có khai báo**. Với `debug`, nó có thể bỏ qua yêu cầu tắt chế độ gỡ lỗi.

Tương tự, không chuyển boolean bằng `bool(text)`:

```python
bool("false")  # True, vì đây là chuỗi không rỗng.
```

Cần một bộ chuyển đổi tường minh cho những chuỗi được chấp nhận.

### Nguồn ưu tiên cao bị lỗi không nên biến thành “không tồn tại”

Giả sử tệp chứa `port = 8100`, còn `APP_PORT=oops`. Nếu bỏ qua biến môi trường hỏng rồi chạy ở `8100`, người vận hành có thể tưởng thay đổi đã được áp dụng. Cách xử lý an toàn hơn cho trường hợp này là dừng khởi động và nêu tên tham số bị lỗi.

Có hai chính sách kiểm tra thường gặp:

- **Kiểm tra từng lớp:** mọi giá trị được khai báo trong các lớp tham gia phải hợp lệ, kể cả giá trị sau đó bị ghi đè. Cách này phát hiện sớm cấu hình cũ bị hỏng.
- **Chỉ kiểm tra giá trị sau hợp nhất:** giá trị sai ở lớp thấp có thể được một lớp cao sửa lại. Chính sách này cần được mô tả rõ vì lỗi có thể nằm im cho đến khi lớp ghi đè bị bỏ đi.

Mã minh họa dưới đây chọn **kiểm tra từng lớp**, sau đó mới hợp nhất. Không trộn lẫn hai chính sách giữa các tham số mà không có lý do.

### Đối tượng lồng nhau và danh sách cần thêm quy tắc

Với cấu hình phẳng, `dict.update()` biểu diễn khá rõ việc ghi đè theo khóa. Với đối tượng lồng nhau, nó chỉ hợp nhất nông:

```python
base = {"database": {"host": "db.internal", "port": 5432}}
override = {"database": {"port": 6432}}

base.update(override)
# base == {"database": {"port": 6432}}
# host đã bị mất, không được tự giữ lại.
```

Nếu muốn kết quả giữ `host`, ứng dụng phải định nghĩa cơ chế hợp nhất sâu, hoặc biểu diễn các khóa lá thành các trường rõ ràng như `database_host` và `database_port`. Dù chọn cách nào cũng cần quy định:

- Danh sách được thay toàn bộ hay nối thêm?
- `null` nghĩa là xóa giá trị, đặt giá trị rỗng hay là lỗi?
- Ghi đè một đối tượng bằng chuỗi có được phép không?
- Khóa không nhận diện được bị từ chối hay được bỏ qua?

Ví dụ, danh sách `allowed_hosts` thường cần được thay toàn bộ theo cấu hình mới. Nối tự động với danh sách cũ có thể giữ lại một máy chủ mà người triển khai muốn loại bỏ. “Hợp nhất sâu” không tự động đồng nghĩa với hành vi đúng.

## 4. Sản phẩm mẫu: bộ nạp cấu hình Python đầu-cuối

Bối cảnh: xây dựng công cụ kiểm tra cấu hình địa chỉ trước khi truyền cấu hình cho dịch vụ web. Sản phẩm là một tệp `settings.py` chạy được, trả về đối tượng cấu hình và nguồn từng khóa; ca chạy dùng `app.json`, môi trường và cờ CLI cụ thể ở dưới.

Ví dụ sau dành cho Python 3.10 trở lên, dùng `argparse`, `json` và `dataclasses` trong thư viện chuẩn. Nó chỉ quản lý ba khóa để làm rõ thứ tự ưu tiên:

- `host`: chuỗi không rỗng.
- `port`: số nguyên từ `1` đến `65535`, không nhận boolean.
- `debug`: boolean; biến môi trường hoặc chuỗi trong tệp có thể dùng các cách viết được bộ chuyển đổi cho phép.

Cấu hình cuối là một đối tượng bất biến. Bộ nạp còn trả về nguồn gốc của từng khóa để hỗ trợ chẩn đoán mà không cần in toàn bộ giá trị.

Lưu đoạn sau trong `settings.py` khi thực hành:

```python
import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    pass


def parse_host(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("phải là chuỗi không rỗng")
    return value.strip()


def parse_port(value):
    # bool là lớp con của int trong Python, nên phải loại riêng.
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("phải là số nguyên hoặc chuỗi số nguyên")
    try:
        port = int(value)
    except ValueError:
        raise ValueError("phải là số nguyên") from None
    if not 1 <= port <= 65535:
        raise ValueError("phải nằm trong khoảng 1..65535")
    return port


def parse_debug(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "1", "yes", "on"}:
            return True
        if text in {"false", "0", "no", "off"}:
            return False
    raise ValueError("phải là boolean hoặc chuỗi boolean được hỗ trợ")


DEFAULTS = {"host": "127.0.0.1", "port": 8000, "debug": False}
CONVERTERS = {"host": parse_host, "port": parse_port, "debug": parse_debug}
ENV_NAMES = {"host": "APP_HOST", "port": "APP_PORT", "debug": "APP_DEBUG"}


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    debug: bool


def normalize_layer(raw, source):
    unknown = set(raw) - set(CONVERTERS)
    if unknown:
        raise ConfigError(f"{source}: khóa không hỗ trợ: {sorted(unknown)}")
    normalized = {}
    for key, value in raw.items():
        try:
            normalized[key] = CONVERTERS[key](value)
        except ValueError as exc:
            # Nêu khóa và nguồn, không chèn giá trị đầu vào vào thông báo.
            raise ConfigError(f"{source}, khóa {key}: {exc}") from None
    return normalized


def read_json_file(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ConfigError(
            f"Không đọc được tệp JSON hợp lệ tại {path}"
        ) from None
    if not isinstance(raw, dict):
        raise ConfigError("Gốc của tệp cấu hình phải là một JSON object")
    return raw


def read_cli(argv):
    # Không tạo giá trị mặc định cho các cờ không xuất hiện.
    parser = argparse.ArgumentParser(argument_default=argparse.SUPPRESS)
    parser.add_argument("--config")
    parser.add_argument("--host")
    parser.add_argument("--port")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--debug", dest="debug", action="store_const", const=True)
    group.add_argument("--no-debug", dest="debug", action="store_const", const=False)
    return vars(parser.parse_args(argv))


def load_settings(argv=None, environ=None):
    env = dict(os.environ if environ is None else environ)
    cli = read_cli(argv)

    # Quy tắc chọn đường dẫn tệp tách khỏi quy tắc hợp nhất các khóa.
    if "config" in cli:
        config_path = cli.pop("config")
    elif "APP_CONFIG" in env:
        config_path = env["APP_CONFIG"]
    else:
        config_path = None

    file_values = {}
    if config_path is not None:
        if not config_path.strip():
            raise ConfigError("Đường dẫn tệp cấu hình không được rỗng")
        file_values = read_json_file(config_path)

    # Chỉ các biến trong danh sách cho phép mới trở thành khóa cấu hình.
    env_values = {
        key: env[name]
        for key, name in ENV_NAMES.items()
        if name in env
    }

    layers = [
        ("mặc định", DEFAULTS),
        ("tệp", file_values),
        ("biến môi trường", env_values),
        ("CLI", cli),
    ]
    effective = {}
    origins = {}
    for source, raw in layers:
        values = normalize_layer(raw, source)
        effective.update(values)
        origins.update({key: source for key in values})

    return Settings(**effective), origins


if __name__ == "__main__":
    try:
        settings, origins = load_settings()
    except ConfigError as exc:
        raise SystemExit(f"Cấu hình không hợp lệ: {exc}") from None
    print(f"Cấu hình địa chỉ: {settings.host}:{settings.port}")
    print(f"Nguồn của port: {origins['port']}")
```

Chương trình chỉ nạp và hiển thị cấu hình địa chỉ, chưa mở máy chủ web. `host` mới được kiểm tra là chuỗi không rỗng, không phải một phép xác minh DNS hay một chính sách bảo vệ mạng.

### Vì sao CLI phải bỏ qua các cờ không xuất hiện?

Nếu viết `parser.add_argument("--port", default=8000)` rồi luôn hợp nhất kết quả CLI sau cùng, người dùng không truyền `--port` vẫn tạo một giá trị `8000` ở lớp cao nhất. Nó sẽ che cả `APP_PORT=8200`.

`argparse.SUPPRESS` làm cho khóa đó không xuất hiện trong kết quả phân tích khi người dùng không khai báo cờ. Mặc định chỉ được định nghĩa tại lớp thấp nhất, không được sao chép ngầm vào mọi lớp.

Hai cờ `--debug` và `--no-debug` cũng cần phân biệt ba trạng thái:

```text
Không có cờ nào  → CLI không đưa ra quyết định về debug.
--debug         → CLI đặt debug=True.
--no-debug      → CLI đặt debug=False.
```

### Theo dõi một lần chạy cụ thể

Tạo tệp `app.json`:

```json
{
  "host": "127.0.0.1",
  "port": 8100,
  "debug": true
}
```

Trong shell theo cú pháp POSIX, giả sử không có các biến `APP_` ngoài những biến được nêu trong ca chạy:

```sh
APP_PORT=8200 python settings.py --config app.json --port 8300 --no-debug
```

Kết quả được in ra:

```text
Cấu hình địa chỉ: 127.0.0.1:8300
Nguồn của port: CLI
```

Giá trị hiệu lực là `host="127.0.0.1"`, `port=8300`, `debug=False`. Nguồn của `host` là tệp, còn hai khóa kia là CLI.

Nếu bỏ `--port 8300`, cổng thành `8200`. Nếu bỏ tiếp `APP_PORT=8200`, cổng thành `8100`. Nếu không chỉ định tệp và không có nguồn ghi đè nào, cổng thành `8000`.

Trong ví dụ, `127.0.0.1` giới hạn địa chỉ lắng nghe dự kiến ở máy hiện tại. Việc đặt `0.0.0.0` cho dịch vụ trong container có thể phù hợp với cách triển khai, nhưng đó là một quyết định mở phạm vi lắng nghe, không phải mặc định nên áp dụng cho mọi ứng dụng.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Tách chọn tệp khỏi ghi đè giá trị:** `--config` chỉ chọn một đầu vào, không trở thành trường của `Settings`. Vì thế, việc đổi đường dẫn không làm thay đổi quy tắc CLI ghi đè `port`.
2. **Chuẩn hóa từng lớp trước khi dùng:** mọi `port` hợp lệ đều trở thành `int`, mọi `debug` hợp lệ đều trở thành `bool`. Cách này ngăn một chuỗi `"false"` lọt vào nhánh điều kiện như một giá trị đúng và thực thi nhất quán chính sách từ chối cả giá trị sai bị che.
3. **Chỉ một nơi quản lý mặc định:** `DEFAULTS` chứa giá trị dự phòng, còn CLI dùng `SUPPRESS`. Nhờ đó, cờ vắng mặt không tạo ra ghi đè giả ở lớp cao nhất.
4. **Tách giá trị khỏi thông tin nguồn:** `Settings` bất biến được truyền cho thành phần ứng dụng, còn `origins` hỗ trợ giải thích nguồn thắng. Khi mở rộng thêm bí mật, công cụ chẩn đoán có thể báo tên nguồn mà không cần in giá trị nhạy cảm.

Nhánh ngoại lệ cụ thể: giữ nguyên `app.json`, nhưng đặt môi trường sai dù CLI có cổng hợp lệ:

```sh
APP_PORT=oops python settings.py --config app.json --port 8300
```

Chương trình kết thúc với thông báo sau, không trả về `Settings` và không chạy tiếp bằng cổng `8300`:

```text
Cấu hình không hợp lệ: biến môi trường, khóa port: phải là số nguyên
```

Đây là kết quả có chủ đích của kiểm tra từng lớp, không phải lỗi thứ tự ưu tiên. Một trường hợp biên khác là tệp có `"port": true`: phải từ chối vì `bool` là lớp con của `int`, nhưng không phải số cổng mà hợp đồng chấp nhận.

## 5. Kiểm thử hợp đồng thay vì chỉ thử từng bộ chuyển đổi

Chuyển `"8200"` thành `8200` đúng chưa đủ. Cần chứng minh ứng dụng chọn đúng nguồn khi nhiều nguồn cùng có giá trị.

Một ma trận kiểm thử tối thiểu:

| Trường hợp | Đầu vào đáng chú ý | Kết quả mong đợi |
|---|---|---|
| Không ghi đè | Không tệp, môi trường rỗng, không cờ | Cổng `8000`, nguồn mặc định |
| Chỉ tệp | Tệp đặt cổng `8100` | Cổng `8100` |
| Môi trường và tệp | Tệp `8100`, môi trường `8200` | Cổng `8200` |
| Có đủ các lớp | Tệp `8100`, môi trường `8200`, CLI `8300` | Cổng `8300` |
| CLI vắng mặt | Môi trường `8200`, không có `--port` | Không bị CLI mặc định che mất |
| Ghi đè thành false | Tệp hoặc môi trường bật debug, CLI `--no-debug` | `False` |
| Giá trị rỗng | `APP_PORT=""` | Lỗi, không quay về `8000` |
| Giá trị bị che nhưng sai | Tệp có cổng sai, CLI có cổng đúng | Vẫn lỗi theo chính sách kiểm tra từng lớp |
| Tệp được yêu cầu bị thiếu | `--config` trỏ tới tệp không tồn tại | Lỗi |
| Khóa gõ sai | Tệp có `prto` | Lỗi khóa không hỗ trợ |

Có thể kiểm thử bằng `unittest` mà không sửa môi trường thật của tiến trình. Tham số `environ` giúp các ca thử không phụ thuộc máy người chạy:

```python
import json
import tempfile
import unittest
from pathlib import Path

from settings import ConfigError, load_settings


class SettingsTests(unittest.TestCase):
    def test_defaults_and_environment(self):
        settings, origins = load_settings([], {})
        self.assertEqual(settings.port, 8000)
        self.assertEqual(origins["port"], "mặc định")

        settings, origins = load_settings([], {"APP_PORT": "8200"})
        self.assertEqual(settings.port, 8200)
        self.assertEqual(origins["port"], "biến môi trường")

    def test_precedence_and_explicit_false(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "app.json"
            path.write_text(
                json.dumps({"port": 8100, "debug": True}),
                encoding="utf-8",
            )
            settings, origins = load_settings(
                ["--config", str(path), "--port", "8300", "--no-debug"],
                {"APP_PORT": "8200", "APP_DEBUG": "true"},
            )
            self.assertEqual(settings.port, 8300)
            self.assertFalse(settings.debug)
            self.assertEqual(origins["port"], "CLI")
            self.assertEqual(origins["host"], "mặc định")

    def test_invalid_declared_value_is_not_absence(self):
        with self.assertRaises(ConfigError):
            load_settings([], {"APP_PORT": ""})

        # Kể cả CLI có giá trị hợp lệ, lớp môi trường sai vẫn bị từ chối.
        with self.assertRaises(ConfigError):
            load_settings(["--port", "8300"], {"APP_PORT": "oops"})


if __name__ == "__main__":
    unittest.main()
```

Nếu lưu phần kiểm thử trong `test_settings.py`, có thể chạy:

```sh
python -m unittest -v test_settings
```

Bổ sung các dòng còn lại của ma trận thành ca thử độc lập. Khi đổi hợp đồng ưu tiên, sửa kỳ vọng có chủ đích; đừng chỉ cập nhật kết quả để làm bộ kiểm thử hết lỗi.

## 6. Giữ cùng một cách hiểu khi đóng gói và triển khai

### Tệp `.env` không phải một lớp tự động của Python

Python không tự đọc `.env` để điền vào `os.environ`. Nếu sử dụng công cụ nạp `.env`, cần chỉ rõ nó chạy lúc nào và có được ghi đè biến đã có hay không.

Có thể xem `.env` là một lớp riêng nằm dưới biến môi trường thật:

```text
Mặc định < Tệp ứng dụng < .env phục vụ phát triển < Môi trường tiến trình < CLI
```

Cũng có thể nạp `.env` vào môi trường trước khi gọi bộ nạp. Nhưng sau đó, nếu không lưu thông tin nguồn, ứng dụng khó phân biệt biến do shell cung cấp với biến lấy từ `.env`. Đừng vừa xem `.env` là tệp ưu tiên thấp, vừa để nó ghi đè môi trường triển khai ưu tiên cao.

Ví dụ `settings.py` ở trên không đọc `.env`. Muốn thêm lớp này cần sửa hợp đồng và bộ kiểm thử, không chỉ thêm một lời gọi nạp tệp ở vị trí ngẫu nhiên.

### Có thể có nhiều tầng ưu tiên bên ngoài Python

Trong container hoặc hệ thống triển khai, môi trường tiến trình có thể được tổng hợp từ cấu hình image, tệp triển khai, kho bí mật và tùy chọn của lệnh khởi chạy. Python chỉ nhìn thấy kết quả cuối cùng trong môi trường của nó.

Do đó, cần tách hai câu hỏi:

1. Hệ thống triển khai đã tạo `APP_PORT` bằng quy tắc nào?
2. Sau khi nhận được `APP_PORT`, ứng dụng Python so sánh nó với tệp và CLI như thế nào?

Thông tin `origins["port"] = "biến môi trường"` trả lời câu hỏi thứ hai, không chứng minh được nguồn ban đầu của biến ở tầng triển khai.

Tương tự, khi chạy qua WSGI hoặc ASGI, cổng lắng nghe có thể do chương trình máy chủ quyết định. Một trường `Settings.port` bên trong ứng dụng không tự thay đổi cổng của tiến trình máy chủ. Phải xác định ai sở hữu tham số: ứng dụng, máy chủ web, trình quản lý tiến trình hay proxy phía trước. Không nhầm cờ CLI của máy chủ với cờ CLI của `settings.py`.

### Nạp một lần tại điểm khởi động có chủ đích

Nên xây dựng cấu hình, kiểm tra rồi truyền đối tượng cấu hình cho thành phần cần dùng:

```python
settings, origins = load_settings()
# app = create_app(settings)
# worker = create_worker(settings)
```

Không để mỗi module tự đọc môi trường ở một thời điểm khác nhau và tự đặt mặc định khác nhau. Cách đó dễ khiến HTTP API dùng một URL cơ sở dữ liệu còn tác vụ nền dùng URL khác.

Với máy chủ import ứng dụng qua WSGI/ASGI, dùng điểm khởi tạo phù hợp với máy chủ; không nhất thiết gọi bộ phân tích CLI của ứng dụng khi import module. Có thể tái sử dụng phần đọc môi trường, tệp và kiểm tra kiểu, còn việc phân tích cờ phải thuộc đúng chương trình sở hữu CLI.

Đổi biến môi trường trong shell khác không làm thay đổi môi trường của một tiến trình đã chạy. Đổi tệp cấu hình cũng không có tác dụng nếu ứng dụng chỉ đọc tệp lúc khởi động. Quy tắc ưu tiên quyết định **chọn giá trị nào**, không tự cung cấp cơ chế nạp lại.

Nếu hỗ trợ nạp lại khi đang chạy, cần tái tạo một cấu hình hoàn chỉnh, kiểm tra trước rồi thay thế nhất quán. Một bản cập nhật không hợp lệ không nên làm hệ thống rơi vào trạng thái “một nửa cũ, một nửa mới”. Khi có nhiều tiến trình, mỗi tiến trình còn cần nhận đúng phiên bản cấu hình.

### Quan sát được nhưng không lộ bí mật

Nên ghi nhận nguồn của từng khóa và phiên bản cấu hình triển khai khi có. Có thể hiển thị giá trị đối với những khóa đã xác định không nhạy cảm, chẳng hạn số worker hoặc cổng.

Không in toàn bộ `os.environ`, đối tượng cấu hình hoặc chuỗi kết nối để tìm lỗi ưu tiên. Khi thêm mật khẩu, token hay khóa ký, cần che chúng ngay trong thông báo lỗi và công cụ chẩn đoán. Đưa bí mật lên CLI còn có thể làm chúng xuất hiện trong lịch sử shell hoặc thông tin tiến trình; “CLI ưu tiên cao nhất” không có nghĩa “mọi loại dữ liệu đều nên truyền qua CLI”. Biến môi trường cũng không tự nó là một kho lưu bí mật an toàn.

## 7. Chẩn đoán một giá trị “không chịu thay đổi”

Khi người triển khai nói “tôi đã sửa cổng mà ứng dụng vẫn dùng cổng cũ”, xử lý theo thứ tự sau:

1. **Xác định đúng tiến trình và người sở hữu tham số.** Đang kiểm tra ứng dụng, máy chủ ASGI hay proxy?
2. **Xác định khóa chuẩn.** Ứng dụng đọc `APP_PORT`, không phải một tên tương tự do người vận hành tự đoán.
3. **Xác định đúng tệp được chọn.** Kiểm tra `--config`, `APP_CONFIG` và thư mục làm việc, không chỉ kiểm tra tệp đang mở trong trình soạn thảo.
4. **Đối chiếu nguồn thắng.** Nếu CLI đang đặt `--port 8300`, sửa cổng trong tệp sẽ không có tác dụng.
5. **Kiểm tra thời điểm nạp.** Tiến trình có được khởi động lại hoặc thực sự nạp lại cấu hình chưa?
6. **Kiểm tra tất cả bản sao.** Nhiều worker hoặc nhiều container có thể chưa cùng nhận một phiên bản triển khai.

Một lỗi ưu tiên khác là đưa mặc định vào nhiều chỗ: mã ứng dụng mặc định `8000`, parser CLI mặc định `8080`, còn factory tạo máy chủ lại mặc định `5000`. Giải pháp không phải đổi cả ba số cho giống nhau rồi thôi. Cần xác định một nơi chịu trách nhiệm mặc định, một nơi hợp nhất và một đối tượng cấu hình cuối cùng được truyền đi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn `cli or env or file or default` | Kiểm tra truthiness thay vì sự hiện diện; `False` hợp lệ bị bỏ qua nên yêu cầu tắt debug có thể mất tác dụng. | Kiểm tra `key in layer` rồi hợp nhất từng lớp; kiểm thử `--no-debug` phải thắng tệp có `debug=true`. |
| Đặt `default=8000` cho `--port` rồi hợp nhất CLI sau cùng | Parser tạo khóa ngay cả khi người dùng không nhập cờ, khiến môi trường `8200` luôn bị che thành `8000`. | Dùng `argument_default=argparse.SUPPRESS`, bỏ default ở đối số; chỉ đặt `8000` trong `DEFAULTS`. |
| Dùng `bool("false")` hoặc nhận `True` làm cổng `1` | Chuỗi không rỗng có giá trị truthy và `bool` kế thừa `int`; ứng dụng có thể bật debug hoặc nhận cổng ngoài ý định. | Chuyển boolean bằng tập chuỗi cho phép; loại `isinstance(value, bool)` trước khi chuyển cổng. |
| Bỏ qua `APP_PORT=""` hoặc `APP_PORT=oops` để dùng tệp | Coi dữ liệu sai là dữ liệu thiếu, che giấu lỗi triển khai và chạy với cổng không mong đợi. | Nếu khóa có mặt, bắt buộc chuẩn hóa; phát sinh `ConfigError` nêu nguồn và khóa, không chèn giá trị nhạy cảm. |
| Tệp `--config other.json` thiếu thì tự đọc `APP_CONFIG` | Lẫn chọn tệp với cơ chế dự phòng; một lần chạy có thể dùng cấu hình khác hoàn toàn mà người vận hành không biết. | Chỉ chọn một đường dẫn theo hợp đồng; đường dẫn đã chọn không đọc được phải dừng, không thử tệp thứ hai. |
| Dùng `dict.update()` và tưởng `database.host` vẫn được giữ | Hợp nhất nông thay cả đối tượng lồng nhau, làm mất các trường không xuất hiện trong lớp mới. | Dùng khóa lá rõ ràng hoặc viết hợp đồng hợp nhất sâu có kiểm thử; quy định riêng việc thay danh sách và ý nghĩa của `null`. |
| Sửa `Settings.port` nhưng cổng ASGI thực tế không đổi | Máy chủ sở hữu socket; trường trong ứng dụng không tự cấu hình máy chủ, hoặc tiến trình chưa nạp lại. | Xác định CLI/cấu hình của máy chủ đang chạy, thay đúng nguồn rồi khởi động lại theo quy trình; kiểm tra cả các worker. |

## Bài thực hành

Các bài độc lập và tăng dần từ suy luận nguồn đến thiết kế mở rộng. Dùng Python 3.10 trở lên và hợp đồng kiểm tra từng lớp trong bài; các lệnh chỉ cần thực hiện ở máy thực hành của người học.

### Bài 1 — Suy luận cấu hình trước khi chạy

Áp dụng đúng hợp đồng và chính sách kiểm tra từng lớp của bài. Tệp `demo.json` chứa:

```json
{
  "host": "127.0.0.1",
  "port": 8100,
  "debug": true
}
```

Môi trường có:

```text
APP_CONFIG=demo.json
APP_PORT=8200
APP_DEBUG=false
```

Thực hiện từng tình huống độc lập, không cộng dồn thay đổi của ca trước sang ca sau:

1. Chạy không có cờ CLI. Hãy ghi giá trị và nguồn của ba khóa.
2. Chạy với `--port 8300 --debug`. Khóa nào đổi nguồn?
3. Giữ môi trường như đề, nhưng `APP_PORT` là chuỗi rỗng. Chạy với `--port 8300`. Ứng dụng có khởi động được không?
4. Không có `APP_PORT`, không có `APP_DEBUG`, không có cờ CLI, vẫn có `APP_CONFIG=demo.json`. Kết quả ra sao?
5. Có `--config other.json` trong khi môi trường vẫn trỏ `APP_CONFIG=demo.json`; `other.json` không tồn tại. Có nên quay về đọc `demo.json` không?

Đầu ra cần nộp: bảng năm tình huống, mỗi dòng ghi trạng thái thành công/lỗi; nếu thành công, ghi cả giá trị và nguồn của ba khóa; nếu lỗi, ghi nguồn hoặc tệp gây lỗi.

### Bài 2 — Kiểm chứng chuyển kiểu và ghi đè thành false

Không dùng tệp; môi trường chỉ có `APP_DEBUG="true"`, `APP_PORT="8200"`. Dùng `load_settings` và các hàm chuyển đổi trong sản phẩm mẫu để viết `unittest` cho ba nhóm dữ kiện:

- CLI rỗng và CLI `--no-debug`: ghi rõ giá trị/nguồn của `debug` và `port` trong cả hai lần gọi.
- Các đầu vào `parse_debug`: `" OFF "`, `"1"`, `False`, `"maybe"`; xác nhận ba giá trị đầu được chuyển đúng và giá trị cuối gây `ValueError`.
- Các đầu vào `parse_port`: `"65535"`, `0`, `65536`, `True`; xác nhận chỉ trường hợp đầu hợp lệ.

Đầu ra: các ca thử có assertion cho giá trị hợp lệ và `assertRaises` cho lỗi. Truyền môi trường tường minh để kết quả không phụ thuộc shell người chạy.

### Bài 3 — Tệp lỗi và lớp bị che

Dùng thư mục tạm, tạo `bad-port.json` chứa `{"port": "abc"}` và `good.json` chứa `{"port": 8100}`. Đường dẫn `missing.json` không tồn tại. Mỗi ca dưới đây dùng một lần gọi độc lập:

1. CLI chọn `bad-port.json` và đặt `--port 8300`, môi trường rỗng.
2. CLI chọn `missing.json`, môi trường có `APP_CONFIG` trỏ tới `good.json`.
3. CLI chọn `good.json`, môi trường có `APP_PORT=""`.

Đầu ra: ba ca `unittest` chứng minh đều phát sinh `ConfigError`; giải thích vì sao không ca nào được âm thầm rơi về cổng hợp lệ ở nguồn khác. Không dựa vào đường dẫn tệp có sẵn trên máy.

### Bài 4 — Mở rộng hợp đồng với thời gian chờ

Thêm khóa phẳng `request_timeout` cho ứng dụng gọi API: mặc định `30` giây, tệp dùng cùng tên khóa, môi trường dùng `APP_REQUEST_TIMEOUT`, CLI dùng `--request-timeout`. Chấp nhận `int` hoặc chuỗi số nguyên trong miền `1..120`, từ chối boolean; `null` và chuỗi rỗng đều là lỗi. Giữ nguyên thứ tự ưu tiên và chính sách kiểm tra từng lớp.

Đầu ra: đoạn bổ sung bộ chuyển đổi, khai báo trường cấu hình và các điểm nối nguồn vào sản phẩm mẫu; kèm ma trận kiểm thử có kỳ vọng giá trị/nguồn hoặc lỗi. Tối thiểu kiểm tra: không khai báo; tệp `45` cùng môi trường `"60"` và CLI `"90"`; cùng dữ kiện nhưng bỏ cờ CLI; môi trường rỗng dù CLI hợp lệ; giá trị biên `1` và `120`; giá trị ngoài miền `121` và boolean. Nêu cách bảo đảm các khóa cũ vẫn hoạt động khi thêm trường mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 — Năm tình huống độc lập**

1. `host="127.0.0.1"` từ tệp, `port=8200` từ môi trường, `debug=False` từ môi trường. `False` vẫn là một giá trị ghi đè hợp lệ.
2. `port=8300` và `debug=True` từ CLI vì hai cờ được khai báo ở lớp cao nhất; `host="127.0.0.1"` vẫn từ tệp vì CLI không cung cấp khóa này.
3. Không. `APP_PORT` có mặt nhưng không hợp lệ. Chính sách kiểm tra từng lớp không cho CLI che lỗi đó.
4. Cả ba giá trị đến từ tệp: `host="127.0.0.1"`, `port=8100`, `debug=True`, vì không còn lớp môi trường hay CLI ghi đè các khóa đó.
5. Không. `--config` đã chọn một tệp cụ thể. Lỗi của tệp được yêu cầu phải được báo, không âm thầm đổi nguồn.

**Bài 2 — Chuyển kiểu tường minh**

CLI rỗng cho `debug=True`, `port=8200`, cả hai từ môi trường. Với `--no-debug`, chỉ `debug` chuyển thành `False` từ CLI, `port` vẫn là `8200` từ môi trường. Khóa CLI vắng mặt không được thay đổi nguồn của cổng.

Có thể đặt phương thức sau vào một lớp `unittest.TestCase`, sau khi import `load_settings`, `parse_debug`, `parse_port` từ `settings`:

```python
def test_converters_and_false_override(self):
    env = {"APP_DEBUG": "true", "APP_PORT": "8200"}
    for argv, expected_debug, source in [
        ([], True, "biến môi trường"),
        (["--no-debug"], False, "CLI"),
    ]:
        with self.subTest(argv=argv):
            settings, origins = load_settings(argv, env)
            self.assertIs(settings.debug, expected_debug)
            self.assertEqual(origins["debug"], source)
            self.assertEqual(settings.port, 8200)
            self.assertEqual(origins["port"], "biến môi trường")
    for raw, expected in [(" OFF ", False), ("1", True), (False, False)]:
        with self.subTest(debug=raw):
            self.assertIs(parse_debug(raw), expected)
    with self.assertRaises(ValueError):
        parse_debug("maybe")
    self.assertEqual(parse_port("65535"), 65535)
    for raw in [0, 65536, True]:
        with self.subTest(port=raw):
            with self.assertRaises(ValueError):
                parse_port(raw)
```

Các lỗi chuyển đổi không được đổi thành mặc định. Kiểm tra giá trị `False` bằng `assertIs` còn phân biệt đúng boolean với số nguyên `0`.

**Bài 3 — Dừng thay vì dự phòng sai**

Có thể thêm phương thức sau vào lớp kiểm thử đã import `tempfile`, `Path`, `ConfigError`, `load_settings`:

```python
def test_file_and_shadowed_errors(self):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        bad = root / "bad-port.json"
        good = root / "good.json"
        missing = root / "missing.json"
        bad.write_text('{"port": "abc"}', encoding="utf-8")
        good.write_text('{"port": 8100}', encoding="utf-8")
        cases = [
            (["--config", str(bad), "--port", "8300"], {}),
            (["--config", str(missing)], {"APP_CONFIG": str(good)}),
            (["--config", str(good)], {"APP_PORT": ""}),
        ]
        for argv, env in cases:
            with self.subTest(argv=argv, env=env):
                with self.assertRaises(ConfigError):
                    load_settings(argv, env)
```

Ca 1 lỗi tại lớp tệp dù CLI hợp lệ vì mọi lớp đều được kiểm tra. Ca 2 lỗi đọc tệp đã chọn; `APP_CONFIG` chỉ là nguồn chọn đường dẫn khi CLI không khai báo `--config`. Ca 3 lỗi tại môi trường vì chuỗi rỗng là một giá trị được khai báo nhưng không hợp lệ, không phải vắng mặt.

**Bài 4 — Thêm khóa mà không thêm một quy tắc ưu tiên riêng**

Đặt bộ chuyển đổi sau trước khai báo `CONVERTERS`:

```python
def parse_request_timeout(value):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("phải là số nguyên hoặc chuỗi số nguyên")
    try:
        timeout = int(value)
    except ValueError:
        raise ValueError("phải là số nguyên") from None
    if not 1 <= timeout <= 120:
        raise ValueError("phải nằm trong khoảng 1..120 giây")
    return timeout
```

Bổ sung trước khi gọi `load_settings`:

```python
DEFAULTS["request_timeout"] = 30
CONVERTERS["request_timeout"] = parse_request_timeout
ENV_NAMES["request_timeout"] = "APP_REQUEST_TIMEOUT"
```

Thêm trường `request_timeout: int` vào lớp `Settings`, cùng cấp với `host`, `port`, `debug`. Trong `read_cli`, thêm `parser.add_argument("--request-timeout", dest="request_timeout")` trước `parse_args`; không đặt default tại parser. Tệp JSON đã dùng cùng tên khóa nên không cần cơ chế ánh xạ mới, và vòng lặp hợp nhất hiện tại không phải sửa.

| Ca độc lập | Kỳ vọng | Lý do |
|---|---|---|
| Không nguồn nào khai báo timeout | `30`, nguồn mặc định | Chỉ `DEFAULTS` cung cấp khóa. |
| Tệp `45`, môi trường `"60"`, CLI `"90"` | `90`, nguồn CLI | Các lớp đều hợp lệ, CLI cao nhất. |
| Tệp `45`, môi trường `"60"`, không cờ | `60`, nguồn môi trường | `SUPPRESS` không tạo khóa CLI. |
| Môi trường `""`, CLI `"90"` | `ConfigError` tại môi trường | Kiểm tra từng lớp không cho phép che lỗi. |
| Chỉ môi trường `"1"`, rồi ca khác chỉ môi trường `"120"` | `1` và `120`, nguồn môi trường | Hai đầu miền đều được chấp nhận. |
| Tệp có timeout `121`, rồi ca khác có `true` | Cả hai gây `ConfigError` | Một giá trị ngoài miền, một giá trị sai kiểu dù boolean kế thừa `int`. |

Thêm ca cho tệp có `null` và môi trường rỗng để khóa chặt chính sách giá trị thiếu/sai. Chạy lại toàn bộ các ca cũ về `port`, `host`, `debug`, đồng thời xác nhận timeout mặc định trong các ca đó; như vậy việc mở rộng không vô tình thay hành vi khóa cũ.

</details>

## Câu hỏi tự kiểm tra

1. Ưu tiên được áp dụng cho cả nguồn hay cho từng khóa? Vì sao CLI chỉ đặt `port` không làm mất `host` từ tệp?
2. Khóa vắng mặt khác `False`, chuỗi rỗng và JSON `null` ở điểm nào? Các giá trị này có cùng chính sách chấp nhận không?
3. Vì sao `argparse.SUPPRESS` phù hợp hơn việc đặt cùng một mặc định ở cả CLI và `DEFAULTS`?
4. Kiểm tra từng lớp khác chỉ kiểm tra sau hợp nhất như thế nào? Điều gì xảy ra khi lớp thấp sai nhưng lớp cao hợp lệ?
5. Nếu chương trình báo nguồn `port` là môi trường, đã đủ chứng minh biến đó đến từ kho bí mật hay tệp triển khai nào chưa?
6. Vì sao thay `APP_PORT` trong một shell khác hoặc sửa `Settings.port` chưa chắc làm cổng máy chủ ASGI đang chạy thay đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Theo từng khóa.** CLI chỉ ghi đè những khóa thực sự cung cấp; các khóa vắng mặt ở CLI tiếp tục giữ giá trị thắng của lớp thấp hơn. Chọn một nguồn ưu tiên cao không có nghĩa thay toàn bộ cấu hình bằng nguồn đó.
2. **Vắng mặt là không đưa ra quyết định; ba giá trị còn lại là đã khai báo.** `False` hợp lệ với `debug`, còn chuỗi rỗng hoặc `null` không hợp lệ theo các bộ chuyển đổi trong bài. Không dùng truthiness để quyết định sự hiện diện hay giả định mọi giá trị false-like đều có cùng ý nghĩa.
3. **Để cờ vắng mặt không che nguồn khác.** `SUPPRESS` loại khóa không khai báo khỏi kết quả parser, còn mặc định chỉ nằm ở lớp thấp nhất. Lặp default trong CLI biến một giá trị dự phòng thành một ghi đè giả có ưu tiên cao.
4. **Khác thời điểm và tập giá trị phải hợp lệ.** Kiểm tra từng lớp từ chối giá trị sai kể cả bị che; chỉ kiểm tra sau hợp nhất có thể chấp nhận khi lớp cao sửa được giá trị đó. Bài chọn chính sách thứ nhất để không giấu cấu hình triển khai hỏng.
5. **Chưa đủ.** `origins` chỉ phản ánh các lớp mà ứng dụng thấy; hệ thống triển khai đã tổng hợp môi trường từ trước. Muốn truy nguồn sâu hơn phải đối chiếu cấu hình triển khai tương ứng mà không in toàn bộ môi trường hoặc bí mật.
6. **Vì thời điểm nạp và chủ sở hữu tham số khác nhau.** Môi trường của tiến trình đang chạy không tự đổi theo shell khác; bộ nạp cũng không tự nạp lại. Máy chủ ASGI có thể sở hữu cổng bằng CLI/cấu hình riêng, nên phải thay đúng nguồn và áp dụng cơ chế khởi động lại hoặc nạp lại được hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Tài liệu và mã cùng mô tả một thứ tự `mặc định < tệp < môi trường < CLI`, áp dụng theo từng khóa.
- [ ] `--config` thắng `APP_CONFIG`; đường dẫn đã chọn bị thiếu, rỗng hoặc không đọc được phải gây lỗi thay vì đổi tệp ngầm.
- [ ] CLI không khai báo cờ thì không tạo khóa; đã có kiểm thử môi trường `APP_PORT=8200` không bị default CLI che mất.
- [ ] Giá trị `False` được giữ là ghi đè hợp lệ; ca `--no-debug` thắng tệp hoặc môi trường bật debug đã đạt.
- [ ] Chuỗi rỗng, `null`, cổng ngoài miền và boolean dùng làm cổng đều bị từ chối với lỗi rõ nguồn/khóa.
- [ ] Giá trị sai tại lớp bị che vẫn gây lỗi đúng chính sách kiểm tra từng lớp đã công bố.
- [ ] Tệp phải có gốc JSON object; khóa lạ như `prto` bị từ chối thay vì âm thầm bỏ qua.
- [ ] Ca kiểm thử truyền `argv` và `environ` tường minh, dùng tệp tạm để không phụ thuộc môi trường máy chạy.
- [ ] Cấu hình cuối có kiểu nhất quán và nguồn của từng khóa khớp với ma trận ưu tiên; thành phần ứng dụng dùng cùng đối tượng cấu hình.
- [ ] Thông báo chẩn đoán chỉ hiển thị giá trị được phép; không ghi toàn bộ môi trường, token hay chuỗi kết nối vào log.
- [ ] Đã xác định ứng dụng hay máy chủ WSGI/ASGI sở hữu từng tham số; tài liệu nêu rõ cần khởi động lại hay nạp lại để áp dụng thay đổi.

## Tổng kết

Điểm cốt lõi là làm cho cấu hình trở thành một hợp đồng có thể quan sát: mỗi khóa có một giá trị hiệu lực, có nguồn giải thích được, có quy tắc cho trường hợp thiếu hoặc sai, và có kiểm thử chứng minh thứ tự ưu tiên. Nhờ vậy, cùng một gói ứng dụng Python có thể chạy ở máy phát triển, trong kiểm thử và trên hệ thống triển khai mà không cần sửa mã chỉ để đổi cấu hình.

## Tài liệu tham khảo

- [Python — argparse](https://docs.python.org/3/library/argparse.html): Tra `argument_default`, `SUPPRESS`, `store_const` và nhóm loại trừ lẫn nhau để phân biệt cờ vắng mặt với giá trị ghi đè được khai báo.
- [Python — os](https://docs.python.org/3/library/os.html): Tra `os.environ` để đối chiếu cách Python truy cập môi trường của tiến trình, không nhầm với việc tự đọc tệp `.env`.
- [Python — Built-in Types](https://docs.python.org/3/library/stdtypes.html): Tra truth value testing, quan hệ boolean/số nguyên và `dict.update()` để kiểm chứng các bẫy khi chọn giá trị hoặc hợp nhất nông.
- [Python — json](https://docs.python.org/3/library/json.html): Tra ánh xạ kiểu JSON sang Python và `JSONDecodeError` khi kiểm tra tệp cấu hình, đặc biệt `null`, boolean và gốc dữ liệu không phải object.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra `assertRaises` và `subTest` để xây dựng ma trận kiểm thử thứ tự ưu tiên cùng các nhánh lỗi độc lập.
