# Sử dụng tệp .env trong phát triển và quản lý tệp mẫu cấu hình

> **Trọng tâm bài học:** Dùng `.env` để cấp cấu hình phát triển có chủ đích và quản lý `.env.example` như giao diện cấu hình chung của nhóm. **Nguyên tắc cốt lõi:** Nạp tệp tường minh, công bố thứ tự ưu tiên và xác thực trước khi chạy nghiệp vụ; tệp mẫu không chứa bí mật thật và `.gitignore` không thay thế cơ chế bảo vệ bí mật.

## Mục tiêu học tập

- Phân biệt tệp `.env`, biến môi trường của tiến trình và đối tượng cấu hình đã được kiểm tra.
- Nạp tệp phát triển một cách tường minh, không vô tình ghi đè cấu hình được hệ thống triển khai cung cấp.
- Thiết kế `.env.example` giúp người mới chạy ứng dụng mà không làm lộ thông tin thật.
- Dùng chung cách đọc cấu hình cho công cụ dòng lệnh, dịch vụ web và tác vụ nền.
- Kiểm thử thứ tự ưu tiên, phát hiện biến thiếu và xử lý đúng khi bí mật đã lọt vào Git.

## Bối cảnh và phạm vi

Một ứng dụng Python cần biết địa chỉ cơ sở dữ liệu, mức ghi log, chế độ gỡ lỗi và thông tin xác thực của dịch vụ bên ngoài. Những giá trị này thay đổi giữa máy của lập trình viên, môi trường kiểm thử và máy chủ. Chúng không nên bị chôn trong mã nguồn.

Tệp `.env` giúp người phát triển cung cấp các giá trị đó trên máy cá nhân mà không phải gõ lại từng biến trước mỗi lần chạy. Tuy nhiên, `.env` không tự tạo ra một hệ thống quản lý cấu hình an toàn. Nhóm vẫn phải quyết định tệp nào được nạp, thứ tự ưu tiên, cách kiểm tra giá trị và cách chia sẻ một bản mẫu không chứa bí mật.

Ví dụ sử dụng Python 3.10 trở lên và thư viện `python-dotenv`. Đây là một ứng dụng minh họa cấu hình, chưa thực hiện kết nối cơ sở dữ liệu hay gọi dịch vụ bên ngoài.

## 1. Ba thứ thường bị nhầm là một

### 1.1. Biến môi trường thuộc về tiến trình

Trong Python, `os.environ` thể hiện môi trường của tiến trình đang chạy. Khi một tiến trình tạo tiến trình con, tiến trình con thường nhận một bản môi trường được kế thừa từ tiến trình cha. Thay đổi môi trường của tiến trình Python không tự thay đổi môi trường của shell đã khởi chạy nó.

Giá trị trong `os.environ` là chuỗi. Ví dụ:

```python
import os

raw_debug = os.environ.get("DEBUG", "false")
print(type(raw_debug))  # <class 'str'>
```

Chuỗi `"false"` không phải giá trị Boolean `False`. `bool("false")` trả về `True` vì đây là chuỗi không rỗng. Vì vậy, đọc được một biến chưa có nghĩa là đã có cấu hình hợp lệ.

### 1.2. `.env` chỉ là một tệp văn bản

Một tệp phát triển có thể chứa:

```dotenv
APP_ENV=development
DEBUG=false
LOG_LEVEL=INFO
DATABASE_URL=sqlite:///./var/app.db
SERVICE_API_TOKEN=
```

Python không tự nạp tệp này. Muốn dùng nó, cần một thư viện, trình khởi chạy hoặc đoạn mã đọc tệp. IDE, công cụ kiểm thử và máy chủ phát triển có thể có tính năng nạp `.env`, nhưng không nên giả định mọi cách khởi chạy đều có cùng hành vi.

Tên `.env` cũng không tạo ra quyền truy cập đặc biệt. Ai đọc được tệp có thể đọc được các giá trị bên trong. Việc tệp có tên bắt đầu bằng dấu chấm hoặc bị Git bỏ qua không làm nó trở thành kho bí mật.

### 1.3. Cấu hình ứng dụng là kết quả đã chuyển kiểu và xác thực

Luồng nên được thiết kế như sau:

```mermaid
flowchart TD
    D["Giá trị mặc định an toàn"] --> M["Hợp nhất: mặc định rồi tệp rồi môi trường"]
    F["Tệp phát triển được chọn tường minh"] --> M
    E["Môi trường tiến trình"] --> M
    M --> V["Chuyển kiểu và xác thực"]
    V --> Q{"Cấu hình hợp lệ?"}
    Q -->|Không| X["Dừng khởi động, chỉ báo tên khóa"]
    Q -->|Có| S["Settings bất biến"]
    S --> C["CLI"]
    S --> W["Dịch vụ web"]
    S --> B["Worker nền"]
```

Ứng dụng nên nhận một đối tượng `Settings` thay vì gọi `os.getenv()` rải rác trong các hàm nghiệp vụ. Cách này giúp các điểm khởi chạy dùng chung quy tắc và giúp kiểm thử không phụ thuộc vào môi trường thật của máy.

## 2. Chọn một hợp đồng ưu tiên rõ ràng

Trong bài này, thứ tự từ thấp đến cao là:

| Nguồn | Vai trò | Ví dụ |
| --- | --- | --- |
| Giá trị mặc định trong mã | Giá trị ít rủi ro, có ý nghĩa chung | `DEBUG=false`, `LOG_LEVEL=INFO` |
| Tệp được chỉ định qua `--env-file` | Thiết lập phát triển riêng trên máy | Địa chỉ cơ sở dữ liệu cục bộ |
| Môi trường của tiến trình | Giá trị do shell, CI hoặc nền tảng triển khai cung cấp | Địa chỉ cơ sở dữ liệu của môi trường kiểm thử |

Hệ quả: nếu `.env` đặt `LOG_LEVEL=DEBUG`, nhưng môi trường tiến trình đặt `LOG_LEVEL=WARNING`, ứng dụng dùng `WARNING`.

Không có quy tắc phổ quát buộc mọi thư viện phải dùng thứ tự trên. Điều quan trọng là chọn quy tắc có chủ đích, triển khai nhất quán và kiểm thử nó. Nếu thêm cờ như `--log-level`, nhóm cần xác định cờ đó nằm ở đâu trong thứ tự ưu tiên; bài này chỉ dùng cờ để chọn tệp, không thêm một lớp ghi đè giá trị cấu hình.

### Phân biệt thiếu và rỗng

Ba trạng thái sau không giống nhau:

```dotenv
# Không có DATABASE_URL: khóa bị thiếu.
DATABASE_URL=
# Khóa có dấu = nhưng không có nội dung: chuỗi rỗng.
```

Ngoài ra, `python-dotenv` có thể đọc dòng chỉ có tên khóa, chẳng hạn `DATABASE_URL`, thành giá trị `None` khi dùng `dotenv_values()`. Không nên dùng kiểu khai báo không có dấu `=` trong bản mẫu.

Nếu môi trường tiến trình đặt `DATABASE_URL` thành chuỗi rỗng, cách hợp nhất của bài này vẫn để nó ghi đè giá trị trong tệp. Bước kiểm tra sau đó báo lỗi. Không tự quay về cơ sở dữ liệu cục bộ: một giá trị triển khai sai cần được phát hiện thay vì bị che khuất bằng giá trị dự phòng.

## 3. Cú pháp `.env`: dùng ít tính năng để tránh khác biệt công cụ

Một tập cú pháp đơn giản dễ chia sẻ hơn một tệp phụ thuộc nhiều vào nội suy và cú pháp riêng:

```dotenv
# Chú thích đứng riêng một dòng.
APP_ENV=development
DEBUG=false
LOG_LEVEL=INFO
DATABASE_URL=sqlite:///./var/app.db
SERVICE_API_TOKEN=
```

Một số lưu ý thực hành:

- Dùng tên biến viết hoa, có tiền tố nếu ứng dụng cần tránh xung đột tên.
- Dùng UTF-8, không chèn ký tự điều khiển vào tên hoặc giá trị.
- Đặt giá trị chứa khoảng trắng hoặc dấu `#` trong dấu nháy theo cú pháp của bộ đọc đang dùng. Chú thích ở dòng riêng giúp giảm nhầm lẫn.
- Không xem `.env` là chương trình shell. Không đặt phép thế lệnh như `$(date)` và trông chờ thư viện chạy lệnh đó.
- Không dùng `source .env` với tệp từ nguồn chưa tin cậy. Khi shell đọc một tệp như mã lệnh, tác động khác hẳn việc một thư viện phân tích các cặp khóa và giá trị.
- Không cho rằng tệp được đọc giống nhau bởi shell, Docker Compose, IDE và mọi thư viện dotenv. Nếu nhiều công cụ cùng tiêu thụ tệp, chỉ dùng phần cú pháp chung đã được kiểm tra với chính các công cụ đó.

`python-dotenv` có khả năng nội suy biến ở dạng `${NAME}`. Ví dụ dùng nội suy có thể trông thuận tiện:

```dotenv
DATA_DIR=/tmp/taskboard
CACHE_DIR=${DATA_DIR}/cache
```

Nhưng nội suy tạo thêm câu hỏi: giá trị tham chiếu được lấy từ tệp hay môi trường, và được giải trước hay sau khi hợp nhất? Trong triển khai chính của bài này, **nội suy bị tắt**. `${DATA_DIR}` sẽ được giữ là văn bản, không được mở rộng. Nhóm nên viết giá trị hoàn chỉnh hoặc tính đường dẫn dẫn xuất trong Python sau khi các giá trị đầu vào đã được kiểm tra.

Nếu chọn bật nội suy trong dự án khác, hãy quy định và kiểm thử thứ tự giải biến. Không giả định mọi bộ đọc `.env` hỗ trợ cùng cú pháp.

## 4. Nạp nhanh với `load_dotenv()` và giới hạn của cách này

Cài thư viện vào môi trường ảo đang dùng cho dự án:

```console
python -m pip install python-dotenv
```

Đồng thời khai báo phụ thuộc trong cơ chế quản lý của dự án, chẳng hạn danh sách phụ thuộc của `pyproject.toml` hoặc tệp yêu cầu. Nếu dự án dùng tệp khóa, cập nhật tệp khóa bằng công cụ mà nhóm đã thống nhất. Cài riêng trên máy cá nhân chưa đủ để CI hoặc đồng đội tái tạo môi trường.

Để nạp một tệp vào `os.environ`:

```python
from pathlib import Path
from dotenv import load_dotenv

# Ví dụ này giả sử tệp Python hiện tại nằm ở thư mục gốc dự án.
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=False)
```

`override=False` giữ các khóa đã có trong môi trường tiến trình. Dùng đường dẫn tường minh giúp tránh việc công cụ tự dò và nhặt một `.env` không đúng dự án.

Cách này phù hợp cho một điểm khởi chạy phát triển đơn giản, nhưng cần hiểu giới hạn:

- Nó thay đổi trạng thái toàn cục `os.environ` của tiến trình.
- Nó không tự chuyển `DEBUG` thành Boolean hay xác thực địa chỉ cơ sở dữ liệu.
- Một lời gọi thành công không chứng minh tất cả biến bắt buộc đã tồn tại.
- Nạp một tệp khác sau đó với `override=False` có thể giữ lại giá trị từ lần nạp trước. Không dùng việc nạp lặp làm cơ chế chuyển qua lại giữa môi trường.
- Nếu nạp lúc import một module, thứ tự import có thể quyết định cấu hình nào được sử dụng.

Không kết hợp đoạn này với bộ nạp ở phần tiếp theo trong cùng luồng khởi động. Hai cách là hai lựa chọn. Phần tiếp theo đọc tệp thành dữ liệu riêng, không sửa `os.environ`, để việc hợp nhất và kiểm thử dễ quan sát hơn.

## 5. Ví dụ hoàn chỉnh: đọc tường minh, kiểm tra sớm

**Kịch bản:** Nhóm Taskboard cần một CLI kiểm tra cấu hình trên máy phát triển trước khi dùng cùng bộ nạp cho web và worker. Đầu vào là mẫu có `APP_ENV=development`, `DEBUG=false`, `LOG_LEVEL=INFO`, `DATABASE_URL=sqlite:///./var/app.db` và token tùy chọn để rỗng. Giả sử môi trường tiến trình chưa đặt năm khóa này; không dùng bí mật hoặc dịch vụ thật.

**Sản phẩm đầu ra:** Bộ tệp dưới đây tạo được `Settings` đã chuyển kiểu, CLI in trạng thái sẵn sàng nhưng không in URL/token, và bộ kiểm thử ở mục 8 kiểm chứng hợp đồng. `.env.example` cùng `.gitignore` ở mục 6 là phần của sản phẩm, không phải cấu hình tự nạp ngầm.

### 5.1. Bố cục tối thiểu

```text
taskboard/
├── .env                 # Cấu hình cá nhân, không commit
├── .env.example         # Mẫu an toàn, được commit
├── .gitignore
├── settings.py
├── app.py
└── test_settings.py
```

Đây là bố cục nhỏ để tập trung vào cơ chế cấu hình. Khi chuyển sang bố cục `src/` hoặc đóng gói ứng dụng, có thể đặt `settings.py` trong package; nguyên tắc là module cấu hình không tự đoán vị trí tệp từ thư mục cài đặt package.

### 5.2. Đọc dữ liệu thành một đối tượng bất biến

Tạo `settings.py`:

```python
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
import os

from dotenv import dotenv_values


class ConfigurationError(ValueError):
    """Cấu hình không đủ hoặc không hợp lệ để khởi động."""


SUPPORTED_KEYS = {
    "APP_ENV",
    "DEBUG",
    "LOG_LEVEL",
    "DATABASE_URL",
    "SERVICE_API_TOKEN",
}


@dataclass(frozen=True)
class Settings:
    app_env: str
    debug: bool
    log_level: str
    database_url: str = field(repr=False)
    service_api_token: str | None = field(repr=False)


def required_text(values: Mapping[str, str], key: str) -> str:
    value = values.get(key)
    if value is None or not value.strip():
        raise ConfigurationError(f"Thiếu giá trị bắt buộc: {key}")
    return value.strip()


def read_bool(values: Mapping[str, str], key: str) -> bool:
    value = required_text(values, key).lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ConfigurationError(f"{key} phải là true hoặc false")


def load_settings(
    env_file: Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    values: dict[str, str] = {
        "APP_ENV": "development",
        "DEBUG": "false",
        "LOG_LEVEL": "INFO",
    }

    if env_file is not None:
        if not env_file.is_file():
            raise ConfigurationError("Tệp cấu hình được chọn không tồn tại")
        try:
            file_values = dotenv_values(
                dotenv_path=env_file,
                encoding="utf-8",
                interpolate=False,
            )
        except (OSError, UnicodeError) as exc:
            raise ConfigurationError("Không đọc được tệp cấu hình") from exc

        for key, value in file_values.items():
            if key not in SUPPORTED_KEYS:
                raise ConfigurationError(f"Khóa không được hỗ trợ trong tệp: {key}")
            if value is None:
                raise ConfigurationError(f"Khóa phải có dấu = trong tệp: {key}")
            values[key] = value

    # Môi trường có thể chứa PATH và nhiều biến không thuộc ứng dụng.
    # Chỉ lấy các khóa cấu hình được hỗ trợ.
    process_values = os.environ if environ is None else environ
    for key in SUPPORTED_KEYS:
        if key in process_values:
            values[key] = process_values[key]

    app_env = required_text(values, "APP_ENV").lower()
    if app_env not in {"development", "test", "production"}:
        raise ConfigurationError("APP_ENV phải là development, test hoặc production")

    debug = read_bool(values, "DEBUG")
    if app_env == "production" and debug:
        raise ConfigurationError("Không bật DEBUG trong production")

    log_level = required_text(values, "LOG_LEVEL").upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ConfigurationError("LOG_LEVEL không được hỗ trợ")

    database_url = required_text(values, "DATABASE_URL")
    token = values.get("SERVICE_API_TOKEN")
    if token == "":
        token = None
    elif token is not None and not token.strip():
        raise ConfigurationError("SERVICE_API_TOKEN không được chỉ chứa khoảng trắng")

    return Settings(
        app_env=app_env,
        debug=debug,
        log_level=log_level,
        database_url=database_url,
        service_api_token=token,
    )
```

Các quyết định đáng chú ý:

1. **Không có tác dụng phụ khi import.** Chỉ gọi `load_settings()` mới đọc môi trường hoặc tệp.
2. **Không tự dò `.env`.** Không truyền `env_file` nghĩa là không đọc tệp.
3. **Thiếu tệp được yêu cầu là lỗi.** Nếu người chạy chọn một đường dẫn sai, ứng dụng không âm thầm chạy bằng cấu hình khác.
4. **Tệp cá nhân bị kiểm tra khóa lạ.** Ví dụ `LOG_LEVLE=DEBUG` được phát hiện thay vì bị bỏ qua. Môi trường tiến trình không bị yêu cầu chỉ chứa các khóa của ứng dụng.
5. **Không có mặc định cho `DATABASE_URL`.** Ứng dụng phải nhận một giá trị không rỗng từ tệp hoặc môi trường.
6. **Bí mật không nằm trong `repr` mặc định.** `database_url` cũng có thể chứa mật khẩu nên được xử lý như thông tin nhạy cảm.

Ví dụ chưa xác thực toàn bộ cú pháp hay khả năng kết nối của `DATABASE_URL`. Việc này phụ thuộc thư viện cơ sở dữ liệu được chọn. Kiểm tra chuỗi có nội dung không thay thế cho kiểm tra URL, quyền truy cập hoặc kiểm tra kết nối. Tương tự, mã chỉ cho thấy cách nhận token; nếu ứng dụng có tính năng bắt buộc dùng dịch vụ ngoài, cần kiểm tra token khi bật tính năng đó.

`dotenv_values()` là một bộ đọc cấu hình tiện dụng, không phải bộ xác thực toàn bộ định dạng theo chính sách của nhóm. Một số dòng sai cú pháp có thể bị bỏ qua kèm cảnh báo. Bộ kiểm tra ở trên bắt được khóa lạ và giá trị bắt buộc thiếu, nhưng không bảo đảm từ chối mọi dòng lỗi hoặc khóa lặp. Nhóm cần quy ước mỗi khóa xuất hiện một lần và có thể bổ sung bước kiểm tra tệp mẫu trong CI.

### 5.3. Chọn tệp ở điểm khởi chạy

Tạo `app.py`:

```python
import argparse
from pathlib import Path

from settings import ConfigurationError, load_settings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--env-file",
        type=Path,
        help="Tệp cấu hình phát triển; đường dẫn tương đối tính từ nơi chạy lệnh",
    )
    args = parser.parse_args()
    env_file = args.env_file.resolve() if args.env_file is not None else None

    try:
        settings = load_settings(env_file=env_file)
    except ConfigurationError as exc:
        # Thông báo của bộ kiểm tra chỉ nêu tên khóa, không in giá trị bí mật.
        parser.exit(status=2, message=f"Lỗi cấu hình: {exc}\n")

    print(
        f"Ứng dụng sẵn sàng: env={settings.app_env}, "
        f"debug={settings.debug}, log_level={settings.log_level}"
    )
    # Truyền settings cho các thành phần của ứng dụng tại đây.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Từ thư mục gốc dự án, chạy:

```console
python app.py --env-file .env
```

Nếu `.env` là bản sao của mẫu ở trên và môi trường tiến trình không ghi đè các khóa, kết quả là:

```text
Ứng dụng sẵn sàng: env=development, debug=False, log_level=INFO
```

Đường dẫn tệp đã được chuyển thành tuyệt đối ở điểm khởi chạy. Tuy nhiên, điều đó **không** tự chuyển mọi đường dẫn bên trong giá trị cấu hình thành tuyệt đối. Trong ví dụ, `sqlite:///./var/app.db` thường được thư viện cơ sở dữ liệu diễn giải tương đối với thư mục làm việc của tiến trình, không phải vị trí của `.env`. Khi tích hợp cơ sở dữ liệu thật, hãy xác định quy ước đường dẫn dữ liệu, tạo thư mục theo quy trình phù hợp và kiểm tra quyền ghi.

Nếu chạy không có `--env-file`, ứng dụng chỉ dùng mặc định và môi trường tiến trình. Trong Bash hoặc một shell tương thích POSIX, có thể thử:

```console
APP_ENV=test DATABASE_URL=sqlite:///:memory: python app.py
```

Trong PowerShell, cách gán biến môi trường khác:

```powershell
$env:APP_ENV = "test"
$env:DATABASE_URL = "sqlite:///:memory:"
python app.py
```

Các giá trị PowerShell này còn nằm trong phiên shell hiện tại cho tới khi được đổi hoặc xóa. Không đặt token thật vào ví dụ lệnh dùng chung: lịch sử shell, bản ghi terminal hoặc màn hình chia sẻ có thể lưu lại chúng.

### 5.4. Nghiệm thu luồng hoàn chỉnh và nhánh lỗi

1. Tạo môi trường ảo theo công cụ của dự án, cài `python-dotenv` như mục 4; lưu nguyên các tệp `settings.py`, `app.py`, `test_settings.py` và mẫu ở mục 6 trong bố cục 5.1.
2. Nếu chưa có `.env`, sao chép `.env.example` thành `.env`. Nếu đã có, đối chiếu khóa rồi bổ sung có chọn lọc, không ghi đè tệp cá nhân. Áp dụng `.gitignore` ở mục 6 và chỉ đưa mẫu an toàn vào Git.
3. Chạy `python app.py --env-file .env` từ gốc dự án trong môi trường đầu vào đã nêu. CLI phải in đúng dòng sẵn sàng ở mục 5.3 và kết thúc với mã 0. Sau đó chạy `python -m unittest -v`; chín kiểm thử ở mục 8 phải đạt mà không cần cơ sở dữ liệu thật.
4. Kiểm tra một nhánh lỗi độc lập trong Bash: `DATABASE_URL= python app.py --env-file .env`. Kết quả phải là `Lỗi cấu hình: Thiếu giá trị bắt buộc: DATABASE_URL` và mã thoát 2, không có dòng sẵn sàng. Chuỗi rỗng từ môi trường thắng URL trong tệp rồi bị từ chối, thay vì âm thầm kết nối dữ liệu cục bộ. Cách gán biến ngay trước lệnh chỉ áp dụng cho lần chạy đó.

Ngoại lệ này kiểm chứng đồng thời hai quyết định thiết kế: nguồn có ưu tiên cao không bị bỏ qua chỉ vì giá trị rỗng, và lỗi được chặn tại điểm khởi chạy trước khi thành phần nghiệp vụ nhận cấu hình. Nếu đường dẫn `.env` được chọn không tồn tại, nhánh kiểm tra tệp cũng dừng với mã 2; không tự dò một tệp khác để thay thế.

## 6. Quản lý `.env.example` như một giao diện cấu hình

### 6.1. Bản mẫu phải đủ để hiểu, không chỉ là danh sách tên biến

Một mẫu tốt mô tả tên biến, giá trị hợp lệ, tính bắt buộc và cách lấy giá trị cá nhân khi cần. Ví dụ:

```dotenv
# Sao chép thành .env để phát triển cục bộ. Không ghi bí mật thật vào mẫu này.
# APP_ENV: development | test | production. Trên máy cá nhân dùng development.
APP_ENV=development

# DEBUG: chỉ true hoặc false; không bật trong production.
DEBUG=false

# LOG_LEVEL: DEBUG | INFO | WARNING | ERROR | CRITICAL.
LOG_LEVEL=INFO

# Bắt buộc. Đây là URL dữ liệu cục bộ, không phải cơ sở dữ liệu dùng chung.
# Thư mục var cần tồn tại nếu ứng dụng thực sự mở tệp SQLite tại đây.
DATABASE_URL=sqlite:///./var/app.db

# Tùy chọn trong ứng dụng minh họa; để rỗng sẽ không có token.
# Nếu bật tích hợp thật, lấy token cá nhân qua kênh được nhóm cho phép.
SERVICE_API_TOKEN=
```

Không đưa vào mẫu:

- Mật khẩu thật, token đang hoạt động, khóa riêng hoặc cookie phiên đăng nhập.
- URL chứa tài khoản và mật khẩu thật, dù tên biến không có chữ `SECRET`.
- Địa chỉ tài nguyên nội bộ nhạy cảm nếu người đọc kho mã không được phép biết.
- Một chuỗi trông như token thật và được sao chép từ tệp cá nhân rồi chỉ sửa vài ký tự.

Nếu một biến bí mật là bắt buộc, không nên cho một giá trị giả trông hợp lệ để ứng dụng khởi động rồi thất bại ở nơi khác. Có thể để rỗng, ghi rõ nguồn cấp giá trị và để bộ kiểm tra từ chối khởi động cho tới khi người dùng điền đúng.

### 6.2. Đưa tệp thật ra khỏi Git, giữ tệp mẫu trong Git

Với một kho mã đặt cấu hình ở thư mục gốc, `.gitignore` có thể chứa:

```gitignore
# Cấu hình cá nhân và biến thể theo môi trường.
.env
.env.*

# Chỉ mở lại các mẫu đã được nhóm thống nhất.
!.env.example
```

Quy tắc này cũng bỏ qua `.env.test` và `.env.production`; đó là chủ đích nếu chúng chứa giá trị riêng của môi trường. Nếu dự án cần một fixture kiểm thử công khai, hãy chọn tên và quy tắc rõ ràng, bảo đảm fixture không chứa bí mật. Đừng thêm ngoại lệ rộng chỉ để tiện commit một tệp cá nhân.

Kiểm tra trước khi đưa vào kho mã:

```console
git check-ignore -v .env
git ls-files -- .env .env.example
git diff --cached -- .env.example
```

Kết quả mong muốn là `.env` bị bỏ qua và `.env.example` có thể được theo dõi sau khi thêm vào Git. `git check-ignore` không thay thế kiểm tra tệp đã được theo dõi; một tệp từng được commit vẫn tiếp tục được Git theo dõi dù vừa thêm quy tắc ignore.

Nếu `.env` đã được theo dõi, `git rm --cached -- .env` chỉ gỡ tệp khỏi chỉ mục cho lần commit tiếp theo và vẫn giữ bản trên máy. Nó không xóa nội dung khỏi lịch sử Git. Trước khi thực hiện, cần phối hợp với nhóm để tránh người khác vô tình thêm lại tệp.

### 6.3. Cập nhật mẫu cùng thay đổi mã

Khi một thay đổi thêm hoặc đổi biến cấu hình, cùng một yêu cầu hợp nhất nên cập nhật:

1. Bộ đọc và bộ kiểm tra cấu hình.
2. `.env.example` và giải thích các giá trị hợp lệ.
3. Kiểm thử cho giá trị mặc định, biến thiếu và thứ tự ưu tiên.
4. Hướng dẫn triển khai hoặc danh mục bí mật, nếu môi trường chạy thật cần thêm giá trị.

Thêm một biến bắt buộc là thay đổi có thể khiến phiên bản mới không khởi động được với cấu hình cũ. Cần chuẩn bị biến trên môi trường đích trước hoặc thiết kế lộ trình chuyển đổi tương thích. Không đổi tên biến rồi để CLI, web và worker dùng ba tên khác nhau.

Không tự động sao chép đè `.env.example` lên `.env` khi khởi chạy ứng dụng. Việc đó có thể xóa thiết lập cá nhân. Khi cập nhật mẫu, người phát triển nên bổ sung các khóa mới có chủ đích, không thay toàn bộ tệp riêng.

## 7. Dùng cùng cấu hình cho CLI, web và tác vụ nền

Một dự án có thể có nhiều tiến trình:

| Điểm khởi chạy | Cách áp dụng |
| --- | --- |
| CLI | Phân tích tham số, chọn tệp nếu cần, gọi `load_settings()` một lần |
| Dịch vụ WSGI/ASGI | Gọi bộ nạp trong quá trình tạo ứng dụng trước khi nhận yêu cầu |
| Worker tác vụ nền | Kiểm tra cấu hình lúc worker khởi động, trước khi nhận tác vụ |
| Lệnh migration | Dùng cùng tên biến và quy tắc chọn môi trường với ứng dụng |

Không đọc lại `.env` cho mỗi yêu cầu HTTP hoặc mỗi tác vụ. Một tiến trình nên dùng một ảnh chụp cấu hình đã được kiểm tra lúc khởi động. Nếu cần thay đổi động, đó là một cơ chế riêng với yêu cầu đồng bộ và kiểm soát truy cập, không phải chỉ sửa tệp trên đĩa.

Với dịch vụ có nhiều worker, mỗi tiến trình phải nhận cấu hình phù hợp. Việc nạp `.env` trong một CLI riêng không làm các tiến trình web đã chạy được cập nhật. Thay đổi tệp cũng không cập nhật `Settings` đã tạo; thông thường phải khởi động lại tiến trình theo quy trình triển khai.

Trong production và CI:

- Ưu tiên nhận cấu hình từ hệ thống triển khai hoặc cơ chế quản lý bí mật được tổ chức chọn.
- Không mang `.env` cá nhân vào máy chủ, image, gói phân phối hoặc gói chẩn đoán.
- Đặt `APP_ENV` tường minh; tên tệp không tự xác định môi trường chạy.
- Nếu thực sự phải dùng tệp bí mật, cấp tệp theo quy trình bảo mật riêng và giới hạn quyền đọc theo tài khoản chạy dịch vụ.
- Kiểm tra cả danh sách tệp đóng gói và ngữ cảnh build. `.gitignore` không tự loại `.env` khỏi Docker build context; cần cấu hình `.dockerignore` và quy tắc sao chép tương ứng.
- Không chuyển bí mật máy chủ thành biến gửi xuống JavaScript phía trình duyệt. Một giá trị tới trình duyệt không còn là bí mật đối với người dùng trang.

Môi trường tiến trình cũng không phải nơi bảo vệ bí mật tuyệt đối. Log, công cụ gỡ lỗi, quyền quản trị và báo cáo sự cố đều có thể làm lộ chúng. Chỉ lưu thông tin cần thiết, hạn chế quyền và không xuất toàn bộ môi trường để kiểm tra lỗi.

## 8. Kiểm thử mà không phụ thuộc `.env` cá nhân

Dùng mapping tường minh như `environ={"DATABASE_URL": "sqlite:///:memory:"}` để tách kiểm thử khỏi biến môi trường thật. Truyền `environ={}` phải thực sự có nghĩa là môi trường rỗng; đây là lý do bộ nạp kiểm tra `environ is None`, không viết `environ or os.environ`.

Tạo `test_settings.py`:

```python
from pathlib import Path
import tempfile
import unittest

from settings import ConfigurationError, load_settings


class SettingsTests(unittest.TestCase):
    def test_process_environment_wins_over_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text(
                "DATABASE_URL=sqlite:///local.db\nLOG_LEVEL=DEBUG\n",
                encoding="utf-8",
            )
            settings = load_settings(
                env_file=path,
                environ={"LOG_LEVEL": "WARNING"},
            )
            self.assertEqual(settings.log_level, "WARNING")
            self.assertEqual(settings.database_url, "sqlite:///local.db")

    def test_empty_override_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("DATABASE_URL=sqlite:///local.db\n", encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "DATABASE_URL"):
                load_settings(env_file=path, environ={"DATABASE_URL": ""})

    def test_false_is_a_boolean_false(self):
        settings = load_settings(
            environ={"DATABASE_URL": "sqlite:///:memory:", "DEBUG": "false"}
        )
        self.assertIs(settings.debug, False)

    def test_missing_database_url_fails_without_reading_personal_file(self):
        with self.assertRaisesRegex(ConfigurationError, "DATABASE_URL"):
            load_settings(environ={})

    def test_invalid_boolean_fails(self):
        with self.assertRaisesRegex(ConfigurationError, "DEBUG"):
            load_settings(
                environ={"DATABASE_URL": "sqlite:///:memory:", "DEBUG": "maybe"}
            )

    def test_production_debug_is_rejected(self):
        with self.assertRaisesRegex(ConfigurationError, "DEBUG"):
            load_settings(
                environ={
                    "APP_ENV": "production",
                    "DATABASE_URL": "sqlite:///:memory:",
                    "DEBUG": "true",
                }
            )

    def test_unknown_file_key_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("LOG_LEVLE=DEBUG\n", encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "LOG_LEVLE"):
                load_settings(env_file=path, environ={})

    def test_template_can_be_loaded_with_an_isolated_environment(self):
        template = Path(__file__).resolve().parent / ".env.example"
        settings = load_settings(env_file=template, environ={})
        self.assertEqual(settings.app_env, "development")
        self.assertIsNone(settings.service_api_token)

    def test_sensitive_values_are_not_in_default_repr(self):
        settings = load_settings(
            environ={
                "DATABASE_URL": "sqlite:///private-demo.db",
                "SERVICE_API_TOKEN": "demo-token-not-a-real-secret",
            }
        )
        display = repr(settings)
        self.assertNotIn("private-demo.db", display)
        self.assertNotIn("demo-token-not-a-real-secret", display)


if __name__ == "__main__":
    unittest.main()
```

Chạy từ thư mục chứa các tệp ví dụ:

```console
python -m unittest -v
```

Các kiểm thử tạo tệp tạm của riêng chúng và không đọc `.env` cá nhân. Kiểm thử bản mẫu đọc đúng `.env.example` cạnh tệp kiểm thử, nên CI có thể phát hiện mẫu bị thiếu hoặc không đủ cấu hình khởi động.

`repr=False` chỉ giảm rủi ro ở biểu diễn mặc định của dataclass. Nó không ngăn được `dataclasses.asdict(settings)`, truy cập thuộc tính trực tiếp hoặc việc nhà phát triển tự ghi bí mật ra log. Hãy chỉ ghi những trường được phép công khai, như ví dụ trong `app.py`.

Có thể bổ sung kiểm thử cho tệp được chỉ định nhưng không tồn tại, tệp UTF-8 không hợp lệ, khóa không có dấu `=`, và giá trị chỉ chứa khoảng trắng. Nếu bổ sung nội suy hoặc nhiều tệp cấu hình, phải có kiểm thử mô tả chính xác thứ tự hợp nhất mới.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo dấu hiệu, không in toàn bộ cấu hình. Mỗi hàng dưới đây nêu biểu hiện sai, nguyên nhân hoặc hệ quả, và thao tác sửa để tránh lặp lại lỗi.

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa cụ thể |
| --- | --- | --- |
| Có `.env` nhưng ứng dụng báo thiếu biến | Không có bộ nạp, quên chọn tệp hoặc đường dẫn sai | Truyền `--env-file` với đường dẫn đúng cho CLI này; kiểm tra tệp tồn tại thay vì in nội dung |
| Sửa tệp nhưng giá trị không đổi | Môi trường tiến trình có ưu tiên cao hơn hoặc tiến trình chưa khởi động lại | Kiểm tra nguồn cấp theo tên khóa; sửa nguồn có ưu tiên cao hoặc bỏ biến ghi đè ngoài ý muốn, rồi khởi động lại đúng tiến trình |
| `DEBUG=false` nhưng gỡ lỗi vẫn bật | Dùng `bool()` với chuỗi không rỗng trả về `True` | Thay `bool(raw)` bằng hàm phân tích chỉ nhận `true`/`false` như `read_bool()`; kiểm thử cả hai giá trị và giá trị sai |
| Chạy từ IDE được nhưng chạy bằng lệnh lỗi | IDE tự nạp tệp hoặc dùng thư mục làm việc khác | Chọn tệp tường minh ở cả hai cách chạy, dùng đường dẫn tuyệt đối nếu cần và thống nhất thư mục làm việc cho đường dẫn dữ liệu |
| CLI kết nối đúng nhưng worker kết nối sai | Hai điểm khởi chạy dùng quy tắc khác nhau | Chuyển cả hai sang cùng `load_settings()` và cùng tên biến; nạp một lần lúc khởi động thay vì chép logic vào từng tác vụ |
| CI chỉ chạy được khi có tệp cá nhân | Kiểm thử phụ thuộc dữ liệu ngoài kho mã, khó tái tạo | Truyền `environ={}` hoặc mapping độc lập có đủ đầu vào; tạo tệp tạm cho ca cần tệp như mục 8 |
| `.env` vẫn xuất hiện trong Git | Tệp đã được theo dõi trước khi thêm ignore | Dùng `git ls-files -- .env` để xác nhận; phối hợp gỡ chỉ mục bằng `git rm --cached -- .env`, giữ quy tắc ignore và xử lý bí mật đã lộ theo quy trình dưới đây |
| Token bị lộ trong lỗi kết nối | Log URL hoặc đối tượng cấu hình chứa thông tin nhạy cảm | Chỉ ghi các trường được phép công khai như `app_env`; che URL/token trong xử lý lỗi, thu hồi hoặc luân chuyển token đã lộ theo quy trình tổ chức |

Khi báo lỗi, ưu tiên thông điệp như `Thiếu giá trị bắt buộc: DATABASE_URL` thay cho việc in toàn bộ URL. Nếu cần biết nguồn cấp, có thể ghi nhận tên khóa đến từ tệp hay môi trường mà không ghi nội dung của khóa đó.

### Nếu bí mật đã được commit

Xóa dòng khỏi commit mới nhất hoặc thêm `.gitignore` là chưa đủ. Hãy xử lý theo thứ tự:

1. Thu hồi hoặc luân chuyển bí mật tại nơi cấp, theo quy trình của tổ chức.
2. Đánh giá phạm vi lộ và các hệ thống liên quan, gồm CI, log, bản build và bản sao kho mã.
3. Gỡ tệp khỏi phần theo dõi, sửa mẫu và bổ sung kiểm tra ngăn tái diễn.
4. Nếu cần làm sạch lịch sử Git, phối hợp với người quản lý kho mã. Viết lại lịch sử ảnh hưởng bản sao của đồng đội và không bảo đảm xóa mọi bản đã phát tán.

Không tiếp tục dùng bí mật cũ chỉ vì kho mã là riêng tư. Người có quyền đọc kho, công cụ tích hợp hoặc bản sao lưu có thể đã nhìn thấy giá trị đó.

## Bài thực hành

Các bài độc lập, tăng dần từ viết mẫu đến xử lý biên và chuẩn hóa cả nhóm. Khi cần bộ nạp, dùng hợp đồng `load_settings()` ở mục 5; mỗi bài tự cung cấp đầu vào riêng, không dùng kết quả hoặc môi trường shell còn lại của bài trước.

### Bài 1. Viết bản mẫu phát triển an toàn

**Đầu vào:** Ứng dụng chỉ chấp nhận năm khóa của mục 5. Môi trường phát triển dùng `APP_ENV=development`, `DEBUG=false`, log mức `WARNING`, URL cục bộ `sqlite:///./var/training.db`; token tùy chọn chưa được cấp. Kho mã đặt cấu hình ở gốc và cần bỏ qua mọi `.env.*` ngoại trừ `.env.example`.

**Đầu ra:** Viết toàn bộ `.env.example` có chú thích về trường bắt buộc và token, cùng quy tắc `.gitignore` tương ứng. Nêu kết quả `service_api_token` khi nạp mẫu với `environ={}` và lý do mẫu có thể được commit.

### Bài 2. Kiểm chứng ưu tiên mà không sửa môi trường thật

**Đầu vào:** Tệp tạm chứa đúng `DATABASE_URL=sqlite:///file.db`, `DEBUG=true`, `LOG_LEVEL=DEBUG`, mỗi khai báo một dòng. Mapping tiến trình là `{"DEBUG": "false", "LOG_LEVEL": "ERROR"}`; dùng mặc định ở mục 5 cho khóa chưa có.

**Đầu ra:** Xác định đủ năm thuộc tính của `Settings`. Viết một phương thức kiểm thử `unittest` tạo tệp tạm và kiểm tra ba trường bị tác động trực tiếp là `database_url`, `debug`, `log_level`. Không gọi `load_dotenv()` và không thay `os.environ`.

### Bài 3. Từ chối cấu hình biên trước khi chạy nghiệp vụ

**Đầu vào:** Ba ca độc lập dùng bộ nạp mục 5: (a) tệp có `DATABASE_URL=sqlite:///local.db` nhưng mapping tiến trình là `{"DATABASE_URL": ""}`; (b) không chọn tệp, mapping có `DATABASE_URL=sqlite:///:memory:` và `SERVICE_API_TOKEN` là ba dấu cách; (c) chọn đường dẫn không tồn tại với `environ={}`.

**Đầu ra:** Lập bảng lỗi kỳ vọng của cả ba ca, nêu thứ tự kiểm tra dẫn đến lỗi đó và viết ba kiểm tra ngoại lệ. Giải thích vì sao không được dùng `value or fallback` để cứu ca (a) và vì sao ca (c) không nên tự tìm `.env` khác.

### Bài 4. Chuẩn hóa cấu hình cho một nhóm nhỏ

**Đề bài**

Một nhóm chạy công cụ dòng lệnh trên máy cá nhân và chuẩn bị dùng chung mã cấu hình cho dịch vụ web cùng worker nền. Thư mục gốc hiện có `.env` cá nhân nhưng chưa có bản mẫu. Cấu hình dự kiến:

| Khóa | Yêu cầu |
| --- | --- |
| `APP_ENV` | `development`, `test` hoặc `production`; mặc định `development` |
| `DEBUG` | Chỉ `true` hoặc `false`; mặc định `false`; không được bật trong production |
| `LOG_LEVEL` | Một trong năm mức ở ví dụ; mặc định `INFO` |
| `DATABASE_URL` | Bắt buộc, không được rỗng |
| `SERVICE_API_TOKEN` | Tùy chọn trong bài thực hành; chuỗi rỗng được xem là không có token |

Thực hiện:

1. Tạo `.env.example` có chú thích và không chứa giá trị bí mật thật.
2. Tạo `.env` từ mẫu bằng thao tác sao chép chỉ khi tệp cá nhân chưa tồn tại.
3. Nạp tệp chỉ khi được chọn tường minh; môi trường tiến trình phải thắng tệp.
4. Báo lỗi trước khi khởi động thành phần nghiệp vụ nếu cấu hình không hợp lệ.
5. Kiểm thử mà không đọc môi trường thật hoặc `.env` cá nhân.
6. Thiết lập quy tắc Git giữ mẫu nhưng bỏ qua tệp riêng.

Không cần kết nối cơ sở dữ liệu hoặc dịch vụ bên ngoài để hoàn thành bài này.

**Các ca tự đối chiếu**

| Dữ kiện độc lập | Kết quả cần có |
| --- | --- |
| Tệp đặt `LOG_LEVEL=DEBUG`, môi trường đặt `LOG_LEVEL=ERROR` | Mức hiệu lực là `ERROR` |
| Tệp có `DATABASE_URL` hợp lệ, môi trường đặt `DATABASE_URL=` | Khởi động thất bại vì giá trị hiệu lực rỗng |
| Không chọn tệp, môi trường thử nghiệm là `{}` | Lỗi thiếu `DATABASE_URL`, không tự tìm tệp cá nhân |
| Môi trường đặt `DEBUG=false` và có URL | `settings.debug` là Boolean `False` |
| Môi trường đặt `APP_ENV=production`, `DEBUG=true` và có URL | Khởi động thất bại trước khi chạy nghiệp vụ |
| Chọn đường dẫn tệp không tồn tại | Báo lỗi chọn tệp, không âm thầm dùng mặc định |
| Tệp chứa `LOG_LEVLE=INFO` | Báo tên khóa không được hỗ trợ |
| Mẫu để `SERVICE_API_TOKEN=` | Token trong đối tượng cấu hình là `None` |

Mỗi hàng là một tình huống riêng, không phải các bước cộng dồn trên cùng môi trường shell. Khi kiểm tra thủ công, xóa hoặc khôi phục các biến đã đặt để tránh tình huống trước làm sai kết quả sau. Trong kiểm thử tự động, truyền mapping độc lập cho từng ca là cách chắc chắn hơn.

**Tiêu chí hoàn thành**

- Người mới hiểu cần điền gì sau khi đọc `.env.example`.
- Không có token thật, mật khẩu hay URL nhạy cảm trong mẫu và thay đổi chuẩn bị commit.
- Cùng đầu vào tạo ra cùng `Settings`, bất kể IDE có hỗ trợ dotenv hay không.
- Biến thiếu, biến rỗng và Boolean sai được báo bằng tên khóa, không làm lộ giá trị.
- Kiểm thử chạy được khi không có `.env` trên máy.
- CLI, web và worker có thể gọi cùng bộ nạp mà không phải sao chép quy tắc cấu hình.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án của 4 bài thực hành</summary>

**Bài 1.** Bản mẫu không chứa token thật và chỉ trỏ tới tài nguyên cục bộ:

```dotenv
APP_ENV=development
DEBUG=false
LOG_LEVEL=WARNING
# Bắt buộc, không được rỗng; thư mục var cần có khi mở SQLite thật.
DATABASE_URL=sqlite:///./var/training.db
# Tùy chọn; để rỗng nếu chưa dùng tích hợp, lấy token qua kênh nhóm cho phép.
SERVICE_API_TOKEN=
```

```gitignore
.env
.env.*
!.env.example
```

Khi nạp với `environ={}`, `service_api_token` là `None` vì bộ nạp quy ước chuỗi rỗng là không dùng token. Mẫu có thể commit sau khi kiểm tra không có bí mật hoặc địa chỉ nội bộ nhạy cảm; quy tắc ngoại lệ chỉ cho phép đúng mẫu, không mở lại mọi tệp biến thể.

**Bài 2.** Kết quả là `app_env="development"`, `debug=False`, `log_level="ERROR"`, `database_url="sqlite:///file.db"`, `service_api_token=None`. Môi trường chỉ thay những khóa nó có; URL vẫn lấy từ tệp. Phương thức sau đặt trong lớp con `unittest.TestCase`, với `Path`, `tempfile` và `load_settings` đã import như mục 8:

```python
def test_explicit_merge(self):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ".env"
        path.write_text(
            "DATABASE_URL=sqlite:///file.db\nDEBUG=true\nLOG_LEVEL=DEBUG\n",
            encoding="utf-8",
        )
        settings = load_settings(
            env_file=path,
            environ={"DEBUG": "false", "LOG_LEVEL": "ERROR"},
        )
        self.assertEqual(settings.database_url, "sqlite:///file.db")
        self.assertIs(settings.debug, False)
        self.assertEqual(settings.log_level, "ERROR")
```

`False` được so sánh bằng `assertIs` để kiểm chứng kiểu Boolean, không chỉ một giá trị có vẻ tương đương. Mapping riêng giúp kết quả không phụ thuộc máy chạy.

**Bài 3.** Mỗi ca dừng ở lỗi đầu tiên tương ứng:

| Ca | Ngoại lệ kỳ vọng | Vì sao |
| --- | --- | --- |
| a | `ConfigurationError` chứa `DATABASE_URL` | Tệp được nạp, môi trường ghi đè bằng rỗng, rồi xác thực giá trị bắt buộc thất bại |
| b | `ConfigurationError` chứa `SERVICE_API_TOKEN` | URL đã đủ; token không rỗng nhưng chỉ có khoảng trắng nên không đạt quy tắc |
| c | `ConfigurationError` chứa `không tồn tại` | Kiểm tra tệp được yêu cầu diễn ra trước hợp nhất và xác thực các trường |

Một phương thức bao trọn ba kiểm tra, dùng các import ở mục 8:

```python
def test_independent_boundary_cases(self):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ".env"
        path.write_text("DATABASE_URL=sqlite:///local.db\n", encoding="utf-8")
        with self.assertRaisesRegex(ConfigurationError, "DATABASE_URL"):
            load_settings(env_file=path, environ={"DATABASE_URL": ""})
        with self.assertRaisesRegex(ConfigurationError, "SERVICE_API_TOKEN"):
            load_settings(environ={
                "DATABASE_URL": "sqlite:///:memory:",
                "SERVICE_API_TOKEN": "   ",
            })
        with self.assertRaisesRegex(ConfigurationError, "không tồn tại"):
            load_settings(env_file=Path(directory) / "missing.env", environ={})
```

`value or fallback` che khuất một giá trị triển khai sai ở ca (a), có thể đưa ứng dụng tới cơ sở dữ liệu không chủ đích. Tự tìm tệp khác ở ca (c) cũng phá hợp đồng chọn tệp tường minh và khiến kết quả phụ thuộc thư mục máy người chạy.

**Bài 4.** Một lời giải là bộ sản phẩm ở mục 5–8, với các điểm nghiệm thu sau:

1. Commit mẫu chú thích mục 6.1; chỉ sao chép thành `.env` nếu tệp cá nhân chưa có. Không tự đồng bộ đè khi thêm khóa vì có thể mất giá trị riêng.
2. Dùng `dotenv_values(interpolate=False)` để đọc riêng, hợp nhất mặc định → tệp → mapping tiến trình và xác thực bằng `required_text()`/`read_bool()`. Không dùng `load_dotenv()` cùng luồng này vì không cần sửa trạng thái toàn cục.
3. Điểm khởi chạy gọi bộ nạp trước nghiệp vụ, báo tên khóa và mã thoát 2 khi lỗi. Web và worker cũng gọi cùng bộ nạp lúc khởi động nên không lệch hợp đồng.
4. Dùng quy tắc ignore mục 6.2, kiểm tra `git ls-files` và diff mẫu trước commit. Ignore không loại tệp đã được theo dõi hoặc làm sạch lịch sử.
5. Kiểm chứng tám ca theo đúng thứ tự bảng: `ERROR`; lỗi URL rỗng; lỗi URL thiếu; Boolean `False`; lỗi production bật debug; lỗi tệp không tồn tại; lỗi khóa `LOG_LEVLE`; token `None`. Mỗi ca dùng mapping mới, không cộng dồn môi trường shell.
6. Bộ chín kiểm thử mục 8 cộng ca tệp không tồn tại ở Bài 3 bao phủ các đầu vào đó và kiểm tra thêm mẫu cùng `repr` an toàn. Không cần mở kết nối thật vì đang nghiệm thu hợp đồng cấu hình, không kiểm thử tích hợp cơ sở dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. `.env`, `os.environ` và `Settings` khác nhau ở thời điểm đọc, kiểu dữ liệu và phạm vi tác động như thế nào?
2. Vì sao `bool("false")` không thích hợp để chuyển biến `DEBUG`?
3. `override=False` của `load_dotenv()` có tự kiểm tra các biến bắt buộc hoặc làm cho việc nạp lặp thành an toàn không?
4. Khi thay đổi `.env`, tại sao một web worker đang chạy không nhất thiết nhận giá trị mới?
5. `.gitignore` và `repr=False` bảo vệ được gì, và không bảo vệ được gì đối với bí mật?
6. Vì sao bộ nạp kiểm tra `environ is None` thay vì dùng `environ or os.environ`, và vì sao ví dụ tắt nội suy?

<details>
<summary>Mở đáp án của 6 câu hỏi tự kiểm tra</summary>

1. `.env` là tệp văn bản chưa tự tác động tới Python. `os.environ` là mapping chuỗi của tiến trình, có thể được truyền cho tiến trình con nhưng sửa nó không sửa shell cha. `Settings` là ảnh chụp sau hợp nhất, chuyển kiểu và xác thực; trong ví dụ nó bất biến và được truyền cho nghiệp vụ để tránh đọc môi trường rải rác.
2. `bool()` kiểm tra chuỗi có rỗng không, không phân tích ý nghĩa từ `false`; chuỗi đó cho `True`. Bộ phân tích phải nhận đúng tập từ được công bố rồi trả về Boolean hoặc báo lỗi.
3. Không. Cờ này chỉ giữ các khóa đã có trong môi trường. Nó không xác thực URL hay biến bắt buộc; nạp lặp có thể giữ giá trị của lần trước, vì vậy không nên dùng để chuyển môi trường trong một tiến trình.
4. Worker đã giữ `Settings` từ lúc khởi động; sửa tệp không cập nhật đối tượng hoặc môi trường của tiến trình đang chạy. Cần khởi động lại đúng các tiến trình theo quy trình triển khai, trừ khi dự án có cơ chế cập nhật động riêng.
5. Ignore giúp tránh thêm tệp chưa theo dõi ngoài ý muốn, nhưng không xóa tệp đã commit, lịch sử, bản build hoặc bản sao. `repr=False` bỏ trường khỏi biểu diễn mặc định của dataclass nhưng không cấm truy cập thuộc tính, `asdict()` hoặc log thủ công. Bí mật lộ phải được thu hồi hoặc luân chuyển.
6. Mapping rỗng là đầu vào kiểm thử có chủ đích; toán tử `or` sẽ bỏ nó để lấy môi trường thật, làm kiểm thử không còn cô lập. Tắt nội suy giữ giá trị đọc được ổn định, tránh thêm một lớp ưu tiên khi `${NAME}` có thể tham chiếu nguồn khác; đường dẫn dẫn xuất nên tính sau khi xác thực đầu vào.

</details>

## Checklist trước khi xuất bản

- [ ] CLI, web, worker và lệnh migration dùng cùng tên khóa và cùng quy tắc ưu tiên mặc định → tệp → môi trường.
- [ ] Không chọn tệp thì không đọc `.env`; chọn đường dẫn thiếu phải báo lỗi, không tự dò tệp thay thế.
- [ ] `DEBUG=false` cho Boolean `False`; giá trị ngoài `true`/`false` bị từ chối và production không bật debug.
- [ ] `DATABASE_URL` thiếu, rỗng hoặc chỉ có khoảng trắng đều làm khởi động thất bại trước nghiệp vụ, kể cả khi tệp có URL dự phòng.
- [ ] `.env.example` có đủ khóa hiện hành, chỉ giá trị công khai an toàn, chú thích trường bắt buộc và cách cấp token khi cần.
- [ ] Kiểm thử nạp mẫu với `environ={}` thành công; kiểm thử ưu tiên và ngoại lệ dùng mapping hoặc tệp tạm độc lập.
- [ ] `.env` cá nhân bị ignore và không nằm trong `git ls-files`; diff chuẩn bị commit chỉ chứa mẫu đã kiểm tra, không chứa bí mật thật.
- [ ] Log và lỗi chỉ ghi thông tin được phép công khai, không in URL, token, toàn bộ môi trường hoặc `asdict(settings)`.
- [ ] Quy tắc đóng gói và build loại tệp riêng khỏi image, artifact và gói chẩn đoán; không dựa riêng vào `.gitignore`.
- [ ] Khi thêm hoặc đổi biến, mã đọc, mẫu, kiểm thử và cấu hình môi trường đích được cập nhật đồng bộ; không ghi đè `.env` cá nhân hoặc chờ tệp tự cập nhật worker đang chạy.

## Kết luận

`.env` là tiện ích cho phát triển, còn `.env.example` là hợp đồng giúp nhóm hiểu cấu hình cần cung cấp. Giá trị của chúng đến từ những quy tắc bao quanh: nạp tường minh, ưu tiên nguồn rõ ràng, chuyển kiểu và kiểm tra sớm, không commit bí mật, đồng thời giữ mẫu và kiểm thử đi cùng thay đổi mã. Khi các quy tắc đó ổn định, một ứng dụng Python có thể chuyển từ CLI sang dịch vụ web hoặc worker mà không mang theo những giả định ngầm của máy người phát triển.

## Tài liệu tham khảo

- [python-dotenv — tài liệu chính thức](https://bbc2.github.io/python-dotenv/): Tra cứu `load_dotenv`, `dotenv_values`, cờ `override`, cách nội suy và xử lý biến không có giá trị.
- [Python — os, Process Parameters](https://docs.python.org/3/library/os.html): Tra cứu `os.environ`, `os.getenv` và phạm vi môi trường tiến trình để phân biệt đọc cấu hình với sửa shell cha.
- [Python — dataclasses](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen`, `field(repr=False)` và `asdict()` để đánh giá giới hạn của đối tượng cấu hình và việc ẩn trường nhạy cảm.
- [Git — gitignore](https://git-scm.com/docs/gitignore): Tra cứu mẫu bỏ qua, ngoại lệ dấu `!` và vì sao quy tắc ignore không tác động tới tệp đã được Git theo dõi.
