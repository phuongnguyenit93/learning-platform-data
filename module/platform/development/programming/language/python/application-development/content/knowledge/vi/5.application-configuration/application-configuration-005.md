# Thiết kế đối tượng settings và truyền cấu hình vào các thành phần

> **Trọng tâm bài học:** Thiết kế settings có kiểu, kiểm tra dữ liệu tại biên ứng dụng rồi truyền đúng nhóm cấu hình hoặc tài nguyên đến từng thành phần. **Nguyên tắc cốt lõi:** Nạp cấu hình tại điểm khởi động, không để lớp nghiệp vụ tự đọc môi trường và không nhầm giá trị cấu hình với tài nguyên cần quản lý vòng đời.

## Mục tiêu học tập

- Phân biệt cấu hình triển khai, chính sách nghiệp vụ, tài nguyên và dữ liệu của từng yêu cầu.
- Thiết kế các dataclass settings bất biến theo phạm vi sử dụng, có kiểm tra kiểu và miền giá trị khi khởi tạo.
- Xây dựng bộ nạp nhận `Mapping`, chuyển kiểu và từ chối cấu hình sai trước khi mở tài nguyên.
- Lắp ráp CLI bằng cách truyền repository và chính sách tường minh, đồng thời đóng kết nối khi có lỗi.
- Kiểm chứng cấu hình mặc định, trường hợp biên và sự độc lập giữa hai instance bằng kiểm thử không sửa môi trường thật.
- Áp dụng ranh giới cấu hình vào web và worker nền mà không lan truyền bí mật hoặc dùng chung tài nguyên sai vòng đời.

Một ứng dụng Python thường bắt đầu bằng vài lời gọi `os.getenv()`. Khi có thêm cơ sở dữ liệu, API, tác vụ nền và nhiều môi trường triển khai, cách này dễ biến cấu hình thành một mạng phụ thuộc ẩn: lớp nào cũng tự đọc biến môi trường, giá trị có thể được hiểu theo những kiểu khác nhau, và lỗi chỉ xuất hiện khi một chức năng ít dùng được gọi đến.

Đối tượng **settings** giải quyết phần biểu diễn cấu hình. **Truyền phụ thuộc tường minh** giải quyết cách đưa cấu hình và các tài nguyên được tạo từ cấu hình đến nơi cần dùng. Hai việc này liên quan nhưng không thay thế nhau.

Trong bài này, ta xây dựng một ứng dụng dòng lệnh lưu ghi chú bằng SQLite, rồi mở rộng nguyên tắc thiết kế sang dịch vụ web và tác vụ nền. Ví dụ dùng Python 3.10 trở lên và chỉ cần thư viện chuẩn.

## 1. Settings nằm ở đâu trong kiến trúc ứng dụng?

### Phân biệt bốn loại dữ liệu

| Loại | Ví dụ | Cách quản lý phù hợp |
| --- | --- | --- |
| Cấu hình triển khai | Đường dẫn cơ sở dữ liệu, thời gian chờ, địa chỉ dịch vụ | Đọc ở biên ứng dụng, chuyển kiểu, kiểm tra rồi tạo settings |
| Chính sách có thể cấu hình | Độ dài tối đa của tiêu đề, kích thước một lô xử lý | Truyền một đối tượng chính sách nhỏ vào dịch vụ nghiệp vụ |
| Tài nguyên đang hoạt động | Kết nối cơ sở dữ liệu, HTTP client, thread pool | Khởi tạo từ settings, quản lý vòng đời và đóng đúng lúc |
| Dữ liệu của một lần xử lý | Tiêu đề người dùng nhập, mã đơn hàng, nội dung yêu cầu HTTP | Truyền qua tham số của phương thức hoặc đối tượng yêu cầu |

Một kết nối cơ sở dữ liệu không phải settings. Nó có trạng thái, có thể hỏng và cần được đóng. Ngược lại, một đối tượng `DatabaseSettings` chỉ nên chứa các giá trị để tạo kết nối đó.

Không nên đưa dữ liệu người dùng của từng yêu cầu vào settings. Nếu làm vậy, một đối tượng vốn dùng chung có thể vô tình giữ dữ liệu của người dùng trước.

### Luồng phụ thuộc nên nhìn thấy được

```mermaid
flowchart TD
    A["Nguồn cấu hình"] --> B["Đọc, hợp nhất và chuyển kiểu"]
    B --> C{"Kiểm tra hợp lệ?"}
    C -->|Không| D["Báo lỗi khởi động, chưa mở tài nguyên"]
    C -->|Có| E["AppSettings bất biến"]
    E --> F["Điểm lắp ráp ứng dụng"]
    F --> G["DatabaseSettings → kết nối → repository"]
    F --> H["NotePolicy"]
    G --> I["NoteService"]
    H --> I
    I --> J["CLI, HTTP hoặc worker gọi dịch vụ"]
    J --> K["Kết thúc vòng đời: đóng tài nguyên"]
```

**Điểm lắp ráp ứng dụng** là nơi quyết định dùng triển khai nào, tạo tài nguyên và nối các thành phần với nhau. Tên thường gặp là *composition root*. Đó có thể là hàm `main()`, một hàm tạo ứng dụng web hoặc phần khởi động của tiến trình worker.

Một lớp xử lý nghiệp vụ không cần biết giá trị đến từ biến môi trường, file TOML hay tham số dòng lệnh. Nó chỉ cần nhận đúng giá trị hoặc phụ thuộc đã được chuẩn bị.

## 2. Thiết kế settings có kiểu và ranh giới rõ ràng

### Chia theo thành phần sử dụng

Thay vì một từ điển lớn gồm mọi khóa, hãy nhóm các giá trị có cùng người sử dụng:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class DatabaseSettings:
    path: str
    timeout_seconds: float


@dataclass(frozen=True)
class NotePolicy:
    max_title_length: int


@dataclass(frozen=True)
class AppSettings:
    database: DatabaseSettings
    notes: NotePolicy
```

`AppSettings` là đối tượng tổng hợp cho phần khởi động. Repository không cần nhận toàn bộ đối tượng này; nó chỉ cần kết nối cơ sở dữ liệu. Dịch vụ ghi chú chỉ cần repository và `NotePolicy`.

Kiểu `str` được dùng cho đường dẫn trong ví dụ để giữ nguyên cả giá trị đặc biệt `:memory:` của SQLite. Khi một thành phần chỉ nhận đường dẫn hệ thống tệp, `pathlib.Path` thường diễn tả ý định tốt hơn.

### Bất biến để tránh thay đổi ngầm

`frozen=True` ngăn gán lại trường theo cách thông thường sau khi khởi tạo. Khi cấu hình được dùng chung giữa nhiều thành phần, tính chất này giúp giảm lỗi do một thành phần sửa giá trị mà thành phần khác đang dựa vào.

Tuy nhiên, bất biến của dataclass không phải bất biến sâu:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class BadSettings:
    hosts: list[str]


settings = BadSettings(hosts=["api.example.test"])
settings.hosts.append("other.example.test")  # Vẫn thay đổi được danh sách.
```

Nếu không cần thay đổi sau khởi động, ưu tiên `tuple[str, ...]`, `frozenset` hoặc các đối tượng con cũng bất biến. Đừng xem `frozen=True` như một cơ chế bảo mật.

### Chú thích kiểu không tự kiểm tra dữ liệu

Dataclass vẫn cho phép tạo `NotePolicy(max_title_length="120")` tại thời gian chạy. Chú thích kiểu hỗ trợ công cụ kiểm tra tĩnh và người đọc, nhưng bản thân nó không chuyển chuỗi thành số hoặc từ chối kiểu sai.

Vì vậy, cần có ranh giới kiểm tra rõ ràng:

- Bộ nạp chuyển dữ liệu bên ngoài thành giá trị Python.
- Đối tượng settings kiểm tra các điều kiện hợp lệ của chính nó.
- Thành phần nghiệp vụ nhận đối tượng đã hợp lệ, không tự đọc lại môi trường.

Kiểm tra trong `__post_init__()` hữu ích khi settings còn được tạo trực tiếp trong kiểm thử hoặc từ một bộ nạp khác. Thư viện settings có cơ chế kiểm tra thời gian chạy cũng là một lựa chọn, nhưng không làm mất nhu cầu thiết kế ranh giới và cách truyền phụ thuộc.

## 3. Nạp một lần, kiểm tra trước khi mở tài nguyên

Biến môi trường là chuỗi. `"120"`, `"0"` và `"không-phải-số"` đều là chuỗi không rỗng nhưng không có cùng ý nghĩa. Một quy trình nạp cấu hình nên quyết định rõ:

1. Tên khóa và kiểu dữ liệu đích.
2. Giá trị mặc định, nếu có.
3. Khóa nào bắt buộc và cách xử lý giá trị rỗng.
4. Miền giá trị hợp lệ, đơn vị và quan hệ giữa các trường.
5. Thời điểm báo lỗi và thông tin được phép đưa vào thông báo.

Ví dụ, `APP_DB_TIMEOUT_SECONDS` phải là số hữu hạn lớn hơn `0`. Kiểm tra chỉ `value <= 0` là chưa đủ vì giá trị số thực `NaN` cần được loại bỏ riêng.

### Quy tắc ưu tiên phải là quyết định công khai

Nếu ứng dụng hỗ trợ nhiều nguồn, có thể chọn quy tắc:

```text
mặc định < file cấu hình < biến môi trường < tham số CLI được chỉ định
```

Đây là một quy ước của ứng dụng, không phải hành vi tự động của Python. Cần triển khai và kiểm thử nó. Đặc biệt:

- Đừng để giá trị mặc định của bộ phân tích CLI ghi đè biến môi trường khi người dùng chưa truyền cờ đó.
- Với cấu hình lồng nhau, quyết định hợp nhất từng trường hay thay cả nhóm. Thay cả nhóm có thể làm mất các giá trị bắt buộc còn lại.
- Phân biệt khóa không tồn tại với khóa tồn tại nhưng có giá trị rỗng. Ví dụ bên dưới dùng mặc định khi thiếu khóa, nhưng từ chối đường dẫn cơ sở dữ liệu rỗng.
- `os.environ` không tự đọc file `.env`. Nếu hỗ trợ file này, cần một bước nạp riêng và quy tắc ưu tiên tương ứng.

Ví dụ hoàn chỉnh ở phần tiếp theo chỉ dùng **mặc định và biến môi trường**, nhằm giữ luồng nạp dễ theo dõi.

## 4. Ví dụ hoàn chỉnh: ứng dụng ghi chú với cấu hình được truyền tường minh

**Kịch bản đầu-cuối:** Một CLI lưu tiêu đề đã bỏ khoảng trắng hai đầu. Đầu vào cụ thể là `APP_DB_PATH=:memory:`, `APP_DB_TIMEOUT_SECONDS=2.5`, `APP_MAX_TITLE_LENGTH=10` và tiêu đề `"  Mua sữa  "`. Bộ nạp tạo settings hợp lệ, điểm lắp ráp mở một cơ sở dữ liệu mới, repository lưu `"Mua sữa"`, CLI in `Đã lưu ghi chú #1` rồi đóng kết nối. Vì đây là SQLite trong bộ nhớ, bản ghi không còn sau khi tiến trình kết thúc; dùng đường dẫn file khi cần lưu bền vững.

Lưu mã sau thành `notes_app.py`.

```python
import argparse
import math
import os
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol


class ConfigError(ValueError):
    """Cấu hình không thể dùng để khởi động ứng dụng."""


@dataclass(frozen=True)
class DatabaseSettings:
    path: str
    timeout_seconds: float

    def __post_init__(self) -> None:
        if not isinstance(self.path, str) or not self.path.strip():
            raise ConfigError("APP_DB_PATH phải là chuỗi không rỗng")
        if type(self.timeout_seconds) not in (int, float):
            raise ConfigError("APP_DB_TIMEOUT_SECONDS phải là số")
        if (
            not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ConfigError(
                "APP_DB_TIMEOUT_SECONDS phải hữu hạn và lớn hơn 0"
            )


@dataclass(frozen=True)
class NotePolicy:
    max_title_length: int

    def __post_init__(self) -> None:
        if (
            type(self.max_title_length) is not int
            or self.max_title_length <= 0
        ):
            raise ConfigError(
                "APP_MAX_TITLE_LENGTH phải là số nguyên lớn hơn 0"
            )


@dataclass(frozen=True)
class AppSettings:
    database: DatabaseSettings
    notes: NotePolicy

    def __post_init__(self) -> None:
        if not isinstance(self.database, DatabaseSettings):
            raise ConfigError("database phải là DatabaseSettings")
        if not isinstance(self.notes, NotePolicy):
            raise ConfigError("notes phải là NotePolicy")


def read_int(env: Mapping[str, str], key: str, default: str) -> int:
    try:
        return int(env.get(key, default))
    except (TypeError, ValueError):
        raise ConfigError(f"{key} phải là số nguyên") from None


def read_float(
    env: Mapping[str, str], key: str, default: str
) -> float:
    try:
        return float(env.get(key, default))
    except (TypeError, ValueError):
        raise ConfigError(f"{key} phải là số") from None


def load_settings(env: Mapping[str, str] | None = None) -> AppSettings:
    # Chụp lại nguồn để mọi trường được đọc từ cùng một mapping cục bộ.
    # Trong ứng dụng thật, gọi hàm này tại thời điểm khởi động.
    source = dict(os.environ if env is None else env)
    return AppSettings(
        database=DatabaseSettings(
            path=source.get("APP_DB_PATH", "notes.db"),
            timeout_seconds=read_float(
                source, "APP_DB_TIMEOUT_SECONDS", "5"
            ),
        ),
        notes=NotePolicy(
            max_title_length=read_int(
                source, "APP_MAX_TITLE_LENGTH", "120"
            )
        ),
    )


class NoteRepository(Protocol):
    def insert(self, title: str) -> int:
        raise NotImplementedError


class SQLiteNoteRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, title: str) -> int:
        # Khối with quản lý giao dịch; không đóng kết nối SQLite.
        with self._connection:
            cursor = self._connection.execute(
                "INSERT INTO notes(title) VALUES (?)", (title,)
            )
            note_id = cursor.lastrowid
            if note_id is None:
                raise RuntimeError("Không nhận được mã ghi chú sau INSERT")
            return note_id


class NoteService:
    def __init__(
        self, repository: NoteRepository, policy: NotePolicy
    ) -> None:
        self._repository = repository
        self._policy = policy

    def create(self, title: str) -> int:
        normalized = title.strip()
        if not normalized:
            raise ValueError("Tiêu đề không được rỗng")
        if len(normalized) > self._policy.max_title_length:
            raise ValueError(
                "Tiêu đề không được dài quá "
                f"{self._policy.max_title_length} ký tự"
            )
        return self._repository.insert(normalized)


@contextmanager
def build_service(settings: AppSettings) -> Iterator[NoteService]:
    connection = sqlite3.connect(
        settings.database.path,
        timeout=settings.database.timeout_seconds,
    )
    try:
        # Chỉ để ví dụ có thể chạy độc lập.
        # Ứng dụng phát hành thực tế cần quản lý thay đổi schema riêng.
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS notes ("
                "id INTEGER PRIMARY KEY, title TEXT NOT NULL)"
            )
        repository = SQLiteNoteRepository(connection)
        yield NoteService(repository, settings.notes)
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Lưu một ghi chú")
    parser.add_argument("title", help="Tiêu đề ghi chú")
    args = parser.parse_args()

    try:
        settings = load_settings()
    except ConfigError as exc:
        parser.error(f"Cấu hình không hợp lệ: {exc}")

    try:
        with build_service(settings) as service:
            note_id = service.create(args.title)
    except ValueError as exc:
        parser.error(str(exc))
    except sqlite3.Error as exc:
        parser.exit(1, f"Lỗi cơ sở dữ liệu: {exc}\n")
    else:
        print(f"Đã lưu ghi chú #{note_id}")


if __name__ == "__main__":
    main()
```

### Chạy ví dụ

Trong shell tương thích POSIX:

```bash
APP_DB_PATH=:memory: APP_DB_TIMEOUT_SECONDS=2.5 APP_MAX_TITLE_LENGTH=10 \
  python notes_app.py "  Mua sữa  "

python notes_app.py "Đọc tài liệu cấu hình"

APP_DB_PATH=demo.db APP_MAX_TITLE_LENGTH=30 \
  python notes_app.py "Mua sữa"

APP_DB_PATH=:memory: python notes_app.py "Chỉ tồn tại trong lần chạy này"
```

Lệnh đầu thực hiện kịch bản với bộ nhớ mới và in `Đã lưu ghi chú #1`. Lệnh không gán biến môi trường minh họa mặc định `notes.db` trong thư mục làm việc hiện tại, thời gian chờ `5` giây và giới hạn tiêu đề `120` ký tự, với giả định môi trường hiện tại chưa đặt các khóa `APP_` tương ứng. Lệnh tiếp theo dùng file `demo.db`; lệnh cuối dùng cơ sở dữ liệu trong bộ nhớ và dữ liệu biến mất khi kết nối đóng.

Đường dẫn tương đối phụ thuộc thư mục mà tiến trình được khởi chạy, không mặc nhiên tương đối với file `notes_app.py`. Khi triển khai, nên cấu hình một đường dẫn đã được quyết định rõ và cấp quyền truy cập phù hợp; không dựa vào thư mục làm việc tình cờ của trình quản lý tiến trình.

Thử cấu hình sai:

```bash
APP_MAX_TITLE_LENGTH=0 python notes_app.py "Mua sữa"
APP_DB_TIMEOUT_SECONDS=nan python notes_app.py "Mua sữa"
APP_DB_PATH='' python notes_app.py "Mua sữa"
```

Cả ba trường hợp phải báo lỗi cấu hình trước khi `build_service()` mở kết nối. Đây là **thất bại sớm**: không để ứng dụng khởi động với một trạng thái mà ta đã biết là không thể sử dụng.

**Nhánh biên nghiệp vụ:** Với giới hạn `10`, tiêu đề `"1234567890"` được chấp nhận, còn `"12345678901"` bị `ValueError` trước khi gọi `insert()`. Khác với cấu hình sai, lỗi tiêu đề xảy ra sau khi điểm lắp ráp đã mở kết nối; `finally` vẫn đóng kết nối khi lỗi lan ra CLI. Tiêu đề chỉ có khoảng trắng cũng bị từ chối và không tạo bản ghi.

### Những điểm kiến trúc đáng chú ý

- Chỉ `load_settings()` biết biến môi trường. Nó cũng nhận một `Mapping` từ bên ngoài để kiểm thử mà không sửa môi trường của tiến trình.
- `AppSettings` không được tạo khi import module. Khối `if __name__ == "__main__"` giữ việc chạy CLI tách khỏi việc import các lớp để kiểm thử.
- `build_service()` nhận toàn bộ settings vì nó là điểm lắp ráp. Các lớp bên trong nhận phạm vi nhỏ hơn.
- `SQLiteNoteRepository` nhận một kết nối, không nhận tên biến môi trường hay tự tạo settings.
- `NoteService` không biết SQLite, biến môi trường hoặc cách đọc file cấu hình. Nó chỉ biết hợp đồng `insert()` và chính sách về tiêu đề.
- Context manager của ứng dụng đóng kết nối trong `finally`, kể cả khi thao tác tạo ghi chú thất bại. Việc quản lý vòng đời tài nguyên không bị nhầm với việc lưu trữ settings.

`timeout_seconds` trong ví dụ là thời gian kết nối SQLite chờ khi gặp khóa cơ sở dữ liệu, không phải giới hạn tổng thời gian của một yêu cầu hay mọi câu truy vấn. Tên và tài liệu của từng trường cần diễn tả đúng ý nghĩa thực tế như vậy.

Giới hạn tiêu đề ở đây dùng `len()` của chuỗi Python. Nó đếm điểm mã Unicode, không phải số ký tự hiển thị mà người dùng luôn cảm nhận được, cũng không phải số byte UTF-8. Nếu sản phẩm cần một định nghĩa khác, thay đổi chính sách và kiểm thử tương ứng.

## 5. Chọn cách truyền cấu hình phù hợp với từng tầng

### Truyền nhóm settings hay từng giá trị?

Cả hai đều hợp lệ, nhưng nên dựa vào độ gắn kết của các giá trị:

```python
# Ít tham số, ý nghĩa rõ và ổn định.
client = ApiClient(base_url=base_url, timeout_seconds=timeout_seconds)

# Nhiều giá trị thuộc cùng một năng lực, dùng một nhóm chuyên biệt.
client = ApiClient(settings=api_settings)
```

Đây là hai lựa chọn minh họa, không phải các lớp bổ sung cần có để chạy `notes_app.py`.

Truyền từng giá trị giúp lớp độc lập với cấu trúc settings của ứng dụng. Truyền một nhóm nhỏ giúp tránh danh sách tham số dài và giữ các giá trị liên quan đi cùng nhau. Không nên biến lựa chọn thứ hai thành `ApiClient(settings=app_settings)` nếu client chỉ dùng hai trường trong cả hệ thống.

Một câu hỏi hữu ích khi thiết kế constructor là: **“Nếu mang lớp này sang một ứng dụng khác, nó có buộc phải mang theo toàn bộ cấu hình cũ không?”** Nếu có, ranh giới phụ thuộc có thể đang quá rộng.

### Constructor, tham số phương thức và đối tượng yêu cầu

| Thời gian hiệu lực | Nên đưa vào đâu? | Ví dụ |
| --- | --- | --- |
| Giữ nguyên trong vòng đời của thành phần | Constructor | URL nền, thời gian chờ mặc định, giới hạn lô |
| Chỉ áp dụng cho một thao tác | Tham số phương thức | Giới hạn kết quả của một lần tìm kiếm |
| Thay đổi theo người dùng hoặc tenant | Ngữ cảnh yêu cầu hoặc nguồn chính sách riêng | Quyền truy cập, hạn mức thuê bao |

Đừng dùng settings toàn cục để lưu `current_user`, `request_id` hoặc tenant hiện tại. Settings theo tiến trình không có cùng vòng đời với một yêu cầu.

### Tránh bộ tìm kiếm phụ thuộc trá hình

Một đối tượng `container` hoặc `app` có phương thức `get()` cho phép lấy mọi tài nguyên có thể làm constructor trông ngắn hơn, nhưng cũng che mất nhu cầu thực của thành phần:

```python
# Khó biết dịch vụ thực sự phụ thuộc những gì.
class HiddenDependencies:
    def __init__(self, container):
        self.container = container

    def execute(self):
        repository = self.container.get("repository")
        limit = self.container.get("settings").notes.max_title_length
```

Truyền trực tiếp `repository` và `NotePolicy` như ví dụ chính giúp người đọc nhìn thấy hợp đồng ngay ở constructor. Một framework có thể hỗ trợ lắp ráp tự động ở ngoài cùng; điều đó không bắt buộc lớp nghiệp vụ phải phụ thuộc vào framework đó.

### Settings toàn cục và bộ nhớ đệm

Dạng sau tiện ở bản thử nghiệm nhưng gây khó khăn khi mở rộng:

```python
# Không dùng trong thiết kế của ví dụ chính.
SETTINGS = load_settings()
```

Nó đọc cấu hình tại thời điểm import. Bài kiểm thử import module trước khi thiết lập môi trường có thể nhận sai giá trị. Hai ứng dụng trong cùng một tiến trình cũng khó dùng hai cấu hình khác nhau.

Hàm trả về settings có bộ nhớ đệm có thể hữu ích ở biên tích hợp, nhưng cần xác định ai xóa bộ nhớ đệm trong kiểm thử và nó tồn tại bao lâu. Nếu dùng hàm đó ở mọi lớp, phụ thuộc ẩn vẫn còn. Tạo một lần tại điểm khởi động rồi truyền tường minh thường là lựa chọn đơn giản hơn.

## 6. Kiểm thử cấu hình và kiểm thử thành phần là hai việc khác nhau

Kiểm thử bộ nạp trả lời: **“Nguồn bên ngoài có được chuyển thành cấu hình đúng không?”** Kiểm thử nghiệp vụ trả lời: **“Với chính sách đã cho, thành phần có hành xử đúng không?”** Không nên bắt mọi kiểm thử nghiệp vụ phải sửa biến môi trường hoặc mở cơ sở dữ liệu thật.

Tạo file `test_notes_app.py` bên cạnh ví dụ:

```python
import unittest
from dataclasses import FrozenInstanceError

from notes_app import (
    AppSettings,
    ConfigError,
    DatabaseSettings,
    NotePolicy,
    NoteService,
    load_settings,
)


class FakeRepository:
    def __init__(self) -> None:
        self.titles: list[str] = []

    def insert(self, title: str) -> int:
        self.titles.append(title)
        return len(self.titles)


class SettingsTests(unittest.TestCase):
    def test_defaults_without_reading_real_environment(self) -> None:
        settings = load_settings({})
        self.assertEqual(settings.database.path, "notes.db")
        self.assertEqual(settings.database.timeout_seconds, 5.0)
        self.assertEqual(settings.notes.max_title_length, 120)

    def test_environment_overrides_defaults(self) -> None:
        settings = load_settings({
            "APP_DB_PATH": ":memory:",
            "APP_DB_TIMEOUT_SECONDS": "2.5",
            "APP_MAX_TITLE_LENGTH": "20",
        })
        self.assertEqual(settings.database.path, ":memory:")
        self.assertEqual(settings.database.timeout_seconds, 2.5)
        self.assertEqual(settings.notes.max_title_length, 20)

    def test_rejects_invalid_config(self) -> None:
        invalid_sources = [
            {"APP_MAX_TITLE_LENGTH": "abc"},
            {"APP_MAX_TITLE_LENGTH": "0"},
            {"APP_DB_TIMEOUT_SECONDS": "nan"},
            {"APP_DB_TIMEOUT_SECONDS": "inf"},
            {"APP_DB_TIMEOUT_SECONDS": "-1"},
            {"APP_DB_PATH": ""},
        ]
        for source in invalid_sources:
            with self.subTest(source=source):
                with self.assertRaises(ConfigError):
                    load_settings(source)

    def test_direct_construction_also_checks_policy(self) -> None:
        with self.assertRaises(ConfigError):
            NotePolicy(max_title_length=True)

    def test_policy_cannot_be_reassigned(self) -> None:
        policy = NotePolicy(max_title_length=10)
        with self.assertRaises(FrozenInstanceError):
            policy.max_title_length = 20


class NoteServiceTests(unittest.TestCase):
    def test_uses_injected_policy_and_repository(self) -> None:
        repository = FakeRepository()
        service = NoteService(repository, NotePolicy(max_title_length=4))

        self.assertEqual(service.create("  Mua  "), 1)
        self.assertEqual(repository.titles, ["Mua"])

        with self.assertRaises(ValueError):
            service.create("12345")
        self.assertEqual(repository.titles, ["Mua"])

    def test_two_instances_can_have_different_policies(self) -> None:
        repository = FakeRepository()
        strict = NoteService(repository, NotePolicy(max_title_length=3))
        relaxed = NoteService(repository, NotePolicy(max_title_length=10))

        with self.assertRaises(ValueError):
            strict.create("1234")
        self.assertEqual(relaxed.create("1234"), 1)

    def test_settings_can_be_built_without_environment(self) -> None:
        settings = AppSettings(
            database=DatabaseSettings(":memory:", 1.0),
            notes=NotePolicy(15),
        )
        self.assertEqual(settings.notes.max_title_length, 15)


if __name__ == "__main__":
    unittest.main()
```

Chạy kiểm thử:

```bash
python -m unittest -v
```

`load_settings({})` phải thực sự dùng mapping rỗng, không quay về đọc môi trường thật. Vì thế bộ nạp kiểm tra `env is None`, không dùng `env or os.environ`. Đây là khác biệt nhỏ nhưng quan trọng để kiểm thử có tính xác định.

Ngoài kiểm thử đơn vị, nên có kiểm thử tích hợp dùng cơ sở dữ liệu tạm hoặc `:memory:` để kiểm tra việc lắp ráp, ghi dữ liệu và đóng tài nguyên. Không dùng đường dẫn cơ sở dữ liệu thật của môi trường vận hành trong kiểm thử.

## 7. Áp dụng cho web, tác vụ nền và cấu hình nhạy cảm

### Ứng dụng WSGI hoặc ASGI

Ứng dụng web vẫn đi qua cùng luồng nạp và kiểm tra cấu hình. Điểm khác là vòng đời tài nguyên:

- Hàm tạo ứng dụng có thể nhận `AppSettings`, nhờ đó kiểm thử tạo được nhiều phiên bản ứng dụng với cấu hình khác nhau.
- Phần khởi động tạo các client hoặc pool thích hợp. Phần tắt ứng dụng đóng chúng.
- Cấu hình dùng chung nên bất biến. Session cơ sở dữ liệu, giao dịch và dữ liệu yêu cầu cần có vòng đời riêng.
- Với ASGI, tài nguyên bất đồng bộ cần được tạo và đóng trong vòng đời phù hợp với event loop của ứng dụng.
- Mỗi tiến trình worker có không gian nhớ riêng. Một đối tượng settings trong tiến trình này không tự được chia sẻ hoặc cập nhật sang tiến trình khác.

Đừng sao chép nguyên kết nối SQLite của ví dụ CLI vào một dịch vụ web nhiều luồng. Kết nối SQLite trong ví dụ có ràng buộc sử dụng theo luồng mặc định; cần chọn cách quản lý kết nối phù hợp với framework và mô hình đồng thời. Không phải cứ truyền phụ thuộc tường minh là tài nguyên tự trở nên an toàn khi dùng đồng thời.

Tương tự, nếu máy chủ tạo tiến trình con từ một tiến trình cha, không mặc nhiên coi mọi kết nối hoặc pool đã tạo ở cha là có thể dùng lại ở con. Nên khởi tạo tài nguyên ở đúng giai đoạn vòng đời theo hướng dẫn của máy chủ và thư viện tài nguyên đang dùng.

### Tiến trình tác vụ nền

Một worker nền có điểm khởi động riêng. Nó cần tự nạp settings, kiểm tra và tạo phụ thuộc trong tiến trình của mình. Thông điệp tác vụ nên chứa dữ liệu công việc, chẳng hạn `note_id`, không chứa toàn bộ `AppSettings` hay một kết nối đang mở.

Có thể dùng các đối tượng cấu hình nhỏ theo vai trò:

```text
Tiến trình web:    DatabaseSettings + ApiSettings
Tiến trình worker: DatabaseSettings + QueueSettings + BatchPolicy
```

Dùng chung định nghĩa của nhóm cấu hình không có nghĩa là mọi tiến trình bắt buộc phải có đủ mọi khóa của toàn hệ thống. Những cấu hình chỉ cần cho một tính năng tùy chọn nên được kiểm tra khi xác định tính năng đó được bật, thay vì bắt một CLI không gửi email phải có mật khẩu SMTP.

Ngược lại, khi tính năng được bật, đừng trì hoãn kiểm tra khóa bắt buộc đến tác vụ đầu tiên. Điều kiện liên trường cần được diễn đạt rõ, ví dụ: “nếu gửi email được bật thì host và token không được thiếu”.

### Bí mật không được lan theo toàn bộ settings

Mật khẩu, token API và khóa ký cũng là dữ liệu cấu hình, nhưng cần ranh giới chặt hơn. Chỉ thành phần cần dùng mới nên nhận chúng.

Một biện pháp giảm lộ qua biểu diễn đối tượng:

```python
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ApiSettings:
    base_url: str
    token: str = field(repr=False)
```

`repr=False` chỉ bỏ trường `token` khỏi biểu diễn dataclass được tạo tự động. Nó **không mã hóa**, không xóa bí mật khỏi bộ nhớ và không ngăn `dataclasses.asdict()` hoặc mã tùy ý đọc trường đó.

Thực hành an toàn hơn gồm:

- Không log toàn bộ settings, `os.environ`, chuỗi kết nối có thông tin đăng nhập hoặc nội dung file bí mật.
- Không đưa bí mật vào thông báo lỗi kiểm tra cấu hình. Nêu tên trường và yêu cầu thay vì in giá trị đã nhận.
- Không commit bí mật cùng mã nguồn. File cấu hình mẫu chỉ chứa khóa và giá trị giả rõ ràng.
- Với log khởi động, chọn danh sách trường không nhạy cảm được phép xuất, thay vì cố che một danh sách trường nhạy cảm có thể bị thiếu.
- Không truyền token của dịch vụ này đến thành phần không liên quan chỉ vì nó nhận cả `AppSettings`.

### Thay đổi cấu hình sau khi ứng dụng chạy

Đối tượng settings trong bài là một ảnh chụp tại lúc khởi động. Sửa biến môi trường ở bên ngoài không làm đối tượng đó tự thay đổi, và cũng không tự cấu hình lại các kết nối đã tạo.

Cách vận hành đơn giản là thay cấu hình triển khai rồi khởi động lại hoặc triển khai lại tiến trình theo quy trình đã chọn. Nếu thực sự cần nạp lại khi đang chạy, phải thiết kế riêng:

1. Nạp và kiểm tra toàn bộ phiên bản mới trước khi công bố.
2. Quyết định thao tác đang chạy tiếp tục dùng bản cũ hay chuyển sang bản mới.
3. Tạo lại những client hoặc pool bị ảnh hưởng và đóng bản cũ đúng lúc.
4. Đồng bộ thay đổi giữa các tiến trình nếu cần, không chỉ thay một biến Python cục bộ.
5. Giữ lại bản hợp lệ trước đó khi phiên bản mới lỗi và báo trạng thái rõ ràng.

Không nên bắt đầu bằng cách sửa trực tiếp các trường settings đang dùng chung. Cờ tính năng cần thay đổi liên tục có thể cần một nguồn chính sách riêng thay vì trộn vào settings khởi động.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Hệ quả | Hướng sửa |
| --- | --- | --- |
| `os.getenv()` xuất hiện trong repository và dịch vụ nghiệp vụ | Khó thấy phụ thuộc, khó kiểm thử | Chuyển việc đọc vào bộ nạp; truyền giá trị hoặc nhóm settings |
| Mọi constructor đều nhận `AppSettings` | Các thành phần bị gắn với toàn bộ ứng dụng | Chia nhóm theo người sử dụng hoặc truyền tài nguyên đã tạo |
| Kết nối, session và thread pool nằm trong dataclass settings | Lẫn cấu hình với trạng thái và vòng đời | Tách đối tượng cấu hình khỏi tài nguyên |
| Tạo settings ngay khi import | Kiểm thử và nhiều cấu hình trong một tiến trình khó kiểm soát | Tạo tại điểm khởi động; nhận settings qua tham số |
| Chỉ kiểm tra “có giá trị” | Chuỗi sai kiểu hoặc số ngoài miền vẫn đi qua | Chuyển kiểu và kiểm tra miền giá trị trước khi mở tài nguyên |
| Thành phần tự sửa settings dùng chung | Hành vi phụ thuộc thứ tự gọi | Dùng đối tượng bất biến; tạo một đối tượng mới khi cần thay đổi |
| `bool(os.getenv("APP_DEBUG"))` | Chuỗi `"false"` vẫn cho kết quả `True` | Viết bộ chuyển đổi với tập giá trị được chấp nhận rõ ràng |
| Ghi log toàn bộ cấu hình để gỡ lỗi | Có thể lộ token hoặc mật khẩu | Chỉ xuất các trường đã được cho phép |

## Bài thực hành

Bốn bài dưới đây có đầu vào riêng, không cần dịch vụ bên ngoài. Có thể dùng các lớp của `notes_app.py` làm nền; không cần hoàn thành bài trước để giải bài sau.

### Bài 1 — Kiểm thử bộ nạp bằng mapping cụ thể

Đầu vào là năm mapping độc lập:

| Ca | Mapping truyền cho `load_settings()` | Kết quả cần kiểm chứng |
| --- | --- | --- |
| A | `{}` | `path="notes.db"`, timeout `5.0`, giới hạn `120` |
| B | `{"APP_DB_PATH": ":memory:", "APP_DB_TIMEOUT_SECONDS": "2.5", "APP_MAX_TITLE_LENGTH": "4"}` | Đúng ba giá trị ghi đè, timeout là `float`, giới hạn là `int` |
| C | `{"APP_DB_TIMEOUT_SECONDS": "nan"}` | `ConfigError` |
| D | `{"APP_DB_PATH": ""}` | `ConfigError`, không thay chuỗi rỗng bằng mặc định |
| E | `{"APP_MAX_TITLE_LENGTH": "abc"}` | `ConfigError` khi chuyển kiểu |

**Đầu ra:** Viết một lớp kiểm thử `unittest` bao phủ cả năm ca, không sửa `os.environ` và không mở SQLite. Giải thích vì sao ca A vẫn đáng kiểm thử dù đã có các giá trị mặc định trong mã.

### Bài 2 — Tạo nhóm cấu hình xuất dữ liệu có kiểm tra biên

Đầu vào là mapping chứa tùy chọn `APP_EXPORT_BATCH_SIZE`. Đơn vị là **số bản ghi mỗi lô**, mặc định `100`, khoảng hợp lệ `1..1000` tính cả hai đầu. Khởi tạo trực tiếp với `True` cũng phải bị từ chối, dù `bool` là lớp con của `int`.

**Đầu ra:** Viết `ExportSettings` bất biến có `batch_size: int`, hàm `load_export_settings(env)` nhận mapping và các kiểm thử cho: thiếu khóa, `"1"`, `"1000"`, `"0"`, `"1001"`, `"abc"`, cùng `ExportSettings(True)`. Nêu cách đưa nhóm mới vào `AppSettings` để điểm lắp ráp sử dụng mà không làm `NoteService` phụ thuộc vào nó.

### Bài 3 — Truyền settings và kiểm chứng hai instance độc lập

Cho `ExportSettings` bất biến với một trường `batch_size` đã được kiểm tra trong khoảng `1..1000`; có thể dùng trực tiếp hai cấu hình hợp lệ `ExportSettings(2)` và `ExportSettings(3)`. Repository cung cấp `read_batch(offset, limit)` trả về lát cắt dữ liệu, giữ thứ tự; bộ giả có dữ liệu `['A', 'B', 'C', 'D', 'E']`.

**Đầu ra:** Viết `ExportService(repository, settings)` với phương thức `batches()` sinh từng lô; dừng khi repository trả ít bản ghi hơn giới hạn, không sinh lô rỗng. Viết bộ giả và kiểm thử kết quả:

- Instance kích thước `2`: `[['A', 'B'], ['C', 'D'], ['E']]`.
- Instance kích thước `3`: `[['A', 'B', 'C'], ['D', 'E']]`.
- Repository rỗng: `[]`; dữ liệu đúng hai bản ghi với kích thước `2`: `[['A', 'B']]`.

Không đọc biến môi trường trong dịch vụ, không truyền cả `AppSettings`, không đổi settings của instance này để cấu hình instance kia. Repository thật trong bài toán này được giả định cung cấp một tập dữ liệu ổn định trong suốt lần xuất; việc xử lý dữ liệu thay đổi đồng thời nằm ngoài bài tập.

### Bài 4 — Thiết kế lắp ráp CLI và worker, kể cả khi xảy ra lỗi

Một ứng dụng xuất dữ liệu có `DatabaseSettings` và `ExportSettings`. CLI dùng mapping `{"APP_DB_PATH": ":memory:", "APP_EXPORT_BATCH_SIZE": "2"}`; worker dùng mapping riêng `{"APP_DB_PATH": ":memory:", "APP_EXPORT_BATCH_SIZE": "3"}`. Thiếu khóa kích thước lô dùng `100`; giá trị `"0"` phải làm khởi động thất bại. Repository thật sở hữu một kết nối cần được đóng, và thao tác xuất có thể ném `RuntimeError`.

**Đầu ra:** Lập bảng phân công cho bộ nạp, điểm lắp ráp, repository và `ExportService`; vẽ luồng từ nguồn cấu hình đến dịch vụ; viết ít nhất bốn tiêu chí nghiệm thu Given–When–Then. Phải chứng minh cấu hình sai không mở kết nối, thao tác lỗi vẫn đóng kết nối, hai vai trò dùng hai kích thước lô và thông điệp tác vụ chỉ mang dữ liệu công việc. Giải thích phần thay đổi khi chuyển CLI sang worker; chưa cần mã hàng đợi.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Bài 1

```python
import unittest

from notes_app import ConfigError, load_settings


class MappingSettingsTests(unittest.TestCase):
    def test_empty_mapping_uses_only_defaults(self) -> None:
        settings = load_settings({})
        self.assertEqual(settings.database.path, "notes.db")
        self.assertEqual(settings.database.timeout_seconds, 5.0)
        self.assertEqual(settings.notes.max_title_length, 120)

    def test_explicit_mapping_is_converted(self) -> None:
        settings = load_settings({
            "APP_DB_PATH": ":memory:",
            "APP_DB_TIMEOUT_SECONDS": "2.5",
            "APP_MAX_TITLE_LENGTH": "4",
        })
        self.assertEqual(settings.database.path, ":memory:")
        self.assertEqual(settings.database.timeout_seconds, 2.5)
        self.assertIs(type(settings.database.timeout_seconds), float)
        self.assertEqual(settings.notes.max_title_length, 4)
        self.assertIs(type(settings.notes.max_title_length), int)

    def test_three_invalid_sources(self) -> None:
        for source in (
            {"APP_DB_TIMEOUT_SECONDS": "nan"},
            {"APP_DB_PATH": ""},
            {"APP_MAX_TITLE_LENGTH": "abc"},
        ):
            with self.subTest(source=source):
                with self.assertRaises(ConfigError):
                    load_settings(source)
```

Ca A kiểm chứng bộ nạp không vô tình dùng `env or os.environ`: mapping rỗng phải là một nguồn được chọn có chủ đích. Các ca C–E bao phủ ba ranh giới khác nhau: số không hữu hạn, chuỗi rỗng và lỗi chuyển kiểu; không cần mở cơ sở dữ liệu để kiểm tra chúng.

### Bài 2

```python
import unittest
from collections.abc import Mapping
from dataclasses import dataclass

from notes_app import ConfigError, read_int


@dataclass(frozen=True)
class ExportSettings:
    batch_size: int

    def __post_init__(self) -> None:
        if type(self.batch_size) is not int:
            raise ConfigError("APP_EXPORT_BATCH_SIZE phải là số nguyên")
        if not 1 <= self.batch_size <= 1000:
            raise ConfigError("APP_EXPORT_BATCH_SIZE phải trong khoảng 1..1000")


def load_export_settings(env: Mapping[str, str]) -> ExportSettings:
    source = dict(env)
    return ExportSettings(read_int(source, "APP_EXPORT_BATCH_SIZE", "100"))


class ExportSettingsTests(unittest.TestCase):
    def test_default_and_inclusive_bounds(self) -> None:
        self.assertEqual(load_export_settings({}).batch_size, 100)
        for text, expected in (("1", 1), ("1000", 1000)):
            with self.subTest(text=text):
                settings = load_export_settings({"APP_EXPORT_BATCH_SIZE": text})
                self.assertEqual(settings.batch_size, expected)

    def test_rejects_bad_values(self) -> None:
        for text in ("0", "1001", "abc"):
            with self.subTest(text=text):
                with self.assertRaises(ConfigError):
                    load_export_settings({"APP_EXPORT_BATCH_SIZE": text})
        with self.assertRaises(ConfigError):
            ExportSettings(True)
```

Khi tích hợp, thêm trường `export: ExportSettings` vào dataclass `AppSettings`, kiểm tra nhóm này trong `__post_init__()` và tạo nó trong bộ nạp từ cùng ảnh chụp nguồn. Cập nhật các nơi khởi tạo `AppSettings` trực tiếp trong kiểm thử. Điểm lắp ráp lấy `settings.export` để tạo dịch vụ xuất; `NoteService` vẫn chỉ nhận repository và `NotePolicy` nên không bị kéo theo cấu hình không liên quan.

Chuyển kiểu thuộc bộ nạp; miền giá trị thuộc đối tượng settings để cả khởi tạo trực tiếp cũng được bảo vệ. Kiểm tra `type(...) is int` loại `True`, điều mà `isinstance(..., int)` không làm được.

### Bài 3

Đoạn mã sau dùng hợp đồng `ExportSettings` đã nêu trong đề. Khi đặt cùng mã Bài 2, có thể dùng nguyên lớp đã có; nếu làm độc lập thì cung cấp lớp bất biến có trường đó và cùng điều kiện hợp lệ.

```python
from collections.abc import Iterator
from typing import Protocol


class ExportRepository(Protocol):
    def read_batch(self, offset: int, limit: int) -> list[str]:
        raise NotImplementedError


class ExportService:
    def __init__(
        self, repository: ExportRepository, settings: ExportSettings
    ) -> None:
        self._repository = repository
        self._settings = settings

    def batches(self) -> Iterator[list[str]]:
        size = self._settings.batch_size
        offset = 0
        while True:
            rows = self._repository.read_batch(offset, size)
            if not rows:
                return
            yield rows
            if len(rows) < size:
                return
            offset += len(rows)


class FakeExportRepository:
    def __init__(self, rows: list[str]) -> None:
        self._rows = tuple(rows)

    def read_batch(self, offset: int, limit: int) -> list[str]:
        return list(self._rows[offset:offset + limit])


def test_export_batches() -> None:
    repository = FakeExportRepository(["A", "B", "C", "D", "E"])
    small = ExportService(repository, ExportSettings(2))
    large = ExportService(repository, ExportSettings(3))
    assert list(small.batches()) == [["A", "B"], ["C", "D"], ["E"]]
    assert list(large.batches()) == [["A", "B", "C"], ["D", "E"]]
    empty = ExportService(FakeExportRepository([]), ExportSettings(2))
    exact = ExportService(FakeExportRepository(["A", "B"]), ExportSettings(2))
    assert list(empty.batches()) == []
    assert list(exact.batches()) == [["A", "B"]]
```

Với tập dữ liệu chia hết cho kích thước lô, một lần đọc rỗng tiếp theo là cần thiết để biết đã hết; nó không được phát thành một lô. `offset` là biến của một lần xuất, không nằm trong settings. Hai instance nhận hai đối tượng cấu hình riêng nên không cần sửa biến môi trường hoặc thay đổi trạng thái dùng chung.

### Bài 4

| Thành phần | Trách nhiệm | Không làm |
| --- | --- | --- |
| Bộ nạp | Chụp mapping, chuyển kiểu, tạo các nhóm settings hợp lệ | Mở kết nối hoặc chạy công việc |
| Điểm lắp ráp CLI/worker | Nhận settings, mở repository, tạo `ExportService`, bảo đảm đóng tài nguyên bằng `try/finally` hoặc context manager | Đẩy cả settings vào thông điệp tác vụ |
| Repository | Thực hiện truy cập dữ liệu qua kết nối đã tạo; cung cấp cách đóng cho chủ sở hữu vòng đời | Tự đọc biến môi trường trong phương thức truy vấn |
| `ExportService` | Nhận repository và `ExportSettings`, áp dụng kích thước lô | Tự tạo kết nối, biết CLI hay hàng đợi |

Luồng có thể ghi bằng chuỗi bước: `mapping riêng → nạp và kiểm tra → AppSettings → điểm lắp ráp → repository + ExportSettings → ExportService`. Nhánh kiểm tra thất bại dừng trước điểm mở repository. CLI giữ tài nguyên trong một lần chạy; worker nạp cấu hình trong tiến trình của mình và có thể giữ tài nguyên theo vòng đời tiến trình nếu thư viện hỗ trợ, nhưng giao dịch của từng tác vụ vẫn cần phạm vi riêng.

Các tiêu chí nghiệm thu cụ thể:

1. **Given** mapping có kích thước `"0"` và bộ đếm số lần mở kết nối bằng `0`; **When** khởi động; **Then** nhận `ConfigError` và bộ đếm vẫn là `0`. Nạp trước khi lắp ráp giúp ngăn tài nguyên nửa khởi tạo.
2. **Given** repository đã mở và dịch vụ ném `RuntimeError`; **When** thoát phạm vi chạy công việc; **Then** hàm đóng được gọi đúng một lần và lỗi vẫn được báo. Không nuốt lỗi nghiệp vụ chỉ để đóng kết nối.
3. **Given** hai mapping vai trò như đề và cùng tập dữ liệu năm bản ghi; **When** tạo hai dịch vụ; **Then** CLI xuất lô `2, 2, 1`, worker xuất lô `3, 2`. Cùng mã dịch vụ nhưng khác dữ liệu cấu hình đầu vào.
4. **Given** bộ điều phối tạo tác vụ xuất cho tập dữ liệu `daily-notes`; **When** tạo thông điệp; **Then** thông điệp chỉ chứa mã công việc hoặc mã tập dữ liệu, chẳng hạn `{"dataset_id": "daily-notes"}`, không chứa token, `AppSettings` hay kết nối. Worker dùng settings của chính nó để xử lý.
5. **Given** mapping không có `APP_EXPORT_BATCH_SIZE`; **When** nạp cấu hình; **Then** nhận `ExportSettings(100)`. Mặc định được quyết định ở bộ nạp, không rải rác trong CLI và worker.

Chuyển từ CLI sang worker chủ yếu thay điểm khởi động, đầu vào công việc và vòng đời tài nguyên. Không cần đổi hợp đồng của `ExportService` hay cho nó phụ thuộc vào thư viện hàng đợi. Nếu worker chạy nhiều công việc đồng thời, phải chọn mô hình kết nối/session phù hợp thay vì dùng lại tùy tiện một kết nối SQLite.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `frozen=True` không ngăn được việc thêm phần tử vào một trường kiểu `list`? Nên thay bằng kiểu gì nếu không cần thay đổi?
2. Chú thích `timeout_seconds: float` có tự loại bỏ chuỗi `"abc"` khi tạo dataclass không? Ranh giới nào chịu trách nhiệm chuyển kiểu và kiểm tra?
3. Vì sao repository nên nhận kết nối thay vì nhận cả `AppSettings`, dù cả hai cách đều giúp nó truy cập được cơ sở dữ liệu?
4. Điều gì xảy ra với settings hiện tại và kết nối đang mở nếu biến môi trường được thay đổi sau khi khởi động?
5. Vì sao `repr=False` chưa đủ để cho phép ghi log `dataclasses.asdict(settings)` khi có token?
6. Khối `with connection:` của SQLite và context manager `build_service()` trong ví dụ khác nhau về trách nhiệm gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `frozen=True` chặn gán lại trường theo cách thông thường, không làm đối tượng bên trong trở thành bất biến. `append()` sửa chính danh sách; dùng `tuple` hoặc `frozenset` cùng các phần tử bất biến nếu phù hợp với ý nghĩa dữ liệu.
2. Không. Dataclass không tự chuyển kiểu hay từ chối giá trị chỉ vì có annotation. Bộ nạp chuyển chuỗi ngoài hệ thống thành số; `__post_init__()` kiểm tra kiểu và miền giá trị để bảo vệ cả khởi tạo trực tiếp.
3. Repository nhận kết nối chỉ nhìn thấy phụ thuộc thật và không phải biết cách đọc cấu hình hay tạo tài nguyên. Điểm lắp ráp giữ quyền lựa chọn triển khai và quản lý vòng đời; truyền `AppSettings` làm phạm vi phụ thuộc rộng hơn mức cần thiết.
4. Đối tượng settings là ảnh chụp nên không tự đổi; kết nối đã tạo cũng không tự được cấu hình lại. Cần khởi động lại theo quy trình triển khai hoặc một cơ chế nạp lại có kiểm tra, thay tài nguyên và đồng bộ rõ ràng.
5. `repr=False` chỉ ảnh hưởng biểu diễn `repr` tự sinh, không loại trường khỏi `asdict()`. Token vẫn có thể bị đưa vào log; chỉ log danh sách trường không nhạy cảm được cho phép, không chuyển toàn bộ settings thành từ điển để log.
6. Context manager của kết nối quản lý commit/rollback giao dịch và không tự đóng kết nối. `build_service()` sở hữu phạm vi tài nguyên nên `finally` của nó đóng kết nối kể cả khi dịch vụ báo lỗi; hai trách nhiệm cần được giữ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Các nhóm settings được chia theo thành phần sử dụng; repository và dịch vụ nghiệp vụ không nhận cả `AppSettings` khi không cần.
- [ ] Mọi khóa ngoài hệ thống đều được chuyển kiểu, có đơn vị và miền hợp lệ; timeout từ chối `NaN`, vô cực và số không dương.
- [ ] Khóa thiếu và khóa rỗng có hành vi đã kiểm thử; `load_settings({})` không quay về đọc môi trường thật.
- [ ] Cấu hình được nạp tại điểm khởi động, không tạo settings hoặc mở kết nối khi import module.
- [ ] Cấu hình sai dừng trước bước mở tài nguyên; thông báo lỗi nêu tên trường nhưng không in bí mật.
- [ ] Settings dùng chung không chứa dữ liệu yêu cầu hoặc tài nguyên đang mở; các trường chứa tập hợp không tạo khả năng sửa ngầm ngoài ý muốn.
- [ ] Các kiểm thử kiểm chứng mặc định, ghi đè, lỗi chuyển kiểu, biên hợp lệ và hai instance có chính sách khác nhau.
- [ ] Đường dẫn SQLite tương đối được giải thích và chấp thuận cho môi trường chạy; kiểm thử không dùng cơ sở dữ liệu vận hành.
- [ ] Điểm lắp ráp đóng tài nguyên khi thành công lẫn khi dịch vụ ném lỗi; không nhầm context manager giao dịch với thao tác đóng.
- [ ] Log khởi động chỉ chứa trường không nhạy cảm trong danh sách cho phép; không log toàn bộ settings, môi trường hoặc `asdict()` chứa token.
- [ ] Với web hoặc worker, vòng đời kết nối/client phù hợp với luồng, tiến trình và event loop; thông điệp chỉ mang dữ liệu công việc.
- [ ] Quy trình thay cấu hình xác định rõ khởi động lại hay nạp lại; không hứa rằng sửa môi trường sẽ cập nhật đối tượng đang dùng.

## Tổng kết

Thiết kế tốt không phải là tạo một lớp settings thật lớn. Đó là biến dữ liệu bên ngoài thành các giá trị hợp lệ ở một ranh giới rõ ràng, rồi chỉ đưa đúng phần cần thiết đến từng thành phần. Khi làm được điều này, ứng dụng dễ kiểm thử hơn, dễ thay cách triển khai hơn và ít phụ thuộc ẩn hơn.

## Tài liệu tham khảo

- [Python — dataclasses](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen`, `field(repr=False)`, `__post_init__()` và hành vi của `asdict()` để thiết kế settings và tránh hiểu nhầm về bất biến hoặc che bí mật.
- [Python — typing.Protocol](https://docs.python.org/3/library/typing.html#typing.Protocol): Tra cứu giao thức kiểu cấu trúc để mô tả hợp đồng repository mà không buộc dịch vụ phụ thuộc vào SQLite.
- [Python — contextlib.contextmanager](https://docs.python.org/3/library/contextlib.html#contextlib.contextmanager): Tra cứu cách xây dựng context manager bằng generator và bảo đảm dọn tài nguyên khi ngoại lệ xuất hiện tại `yield`.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu `connect()`, ý nghĩa `timeout`, cơ sở dữ liệu `:memory:`, ràng buộc luồng và sự khác nhau giữa giao dịch với đóng kết nối.
