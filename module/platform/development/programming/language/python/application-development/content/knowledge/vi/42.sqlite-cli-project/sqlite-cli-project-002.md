# Tách lõi nghiệp vụ có kiểu khỏi adapter CLI và SQLite, quy định mã thoát cùng đầu ra phù hợp tự động hóa

> **Trọng tâm bài học:** Tách quy tắc quản lý việc cá nhân có kiểu khỏi hai adapter CLI và SQLite, đồng thời xác định kết quả mà tiến trình gọi có thể đọc được. **Nguyên tắc cốt lõi:** Lõi trả đối tượng hoặc ném ngoại lệ qua cổng lưu trữ; chỉ adapter CLI chọn JSON, stdout/stderr và mã thoát, không biến lỗi lưu trữ thành thành công rỗng.

## Mục tiêu học tập

Sau khi đọc, người học có thể:

- Đặt quy tắc về tiêu đề và chuyển trạng thái trong lõi có kiểu, không phụ thuộc `argparse` hay `sqlite3`.
- Dùng một `Protocol` để diễn tả nhu cầu lưu trữ thay vì để nghiệp vụ nhận trực tiếp connection/cursor.
- Chuyển đổi hàng SQLite thành đối tượng nghiệp vụ và giới hạn transaction trong adapter.
- Chuyển lỗi nghiệp vụ, lỗi lưu trữ và lỗi cú pháp thành mã thoát, JSON và luồng xuất nhất quán.
- Đọc một tình huống tự động hóa lành tính và suy luận được tiến trình gọi nên xử lý kết quả như thế nào.

Một chương trình quản lý việc cá nhân rất dễ bắt đầu bằng một hàm vừa đọc `sys.argv`, vừa chạy SQL, vừa `print()`. Khó khăn xuất hiện khi cần đổi cách hiển thị, dùng lại quy tắc trong API hoặc phân biệt “không có việc nào” với “không đọc được cơ sở dữ liệu”. Bài này tách ba trách nhiệm đó và xem giao diện dòng lệnh như một hợp đồng mà cả người và chương trình khác đều có thể hiểu.

Trong phạm vi phát triển ứng dụng Python, cách tổ chức này tạo nền cho kiểm thử, đóng gói và tái sử dụng nghiệp vụ trong dịch vụ web. Bài không triển khai API, tác vụ nền hay máy chủ WSGI/ASGI; trọng tâm là một CLI SQLite nhỏ, có ranh giới rõ ràng.

> Toàn bộ mã, tên tệp dữ liệu và phiên làm việc bên dưới là minh họa tĩnh cho bộ theo dõi việc cá nhân với dữ liệu giả định do người học sở hữu. Các lệnh và đầu ra là đặc tả dự kiến, không phải kết quả đã chạy hay đã kiểm thử. Không cần truy cập cơ sở dữ liệu thật, tài khoản, dịch vụ mạng hoặc hệ thống của người khác.

Giả định người học đã biết hàm, ngoại lệ, lớp, type hint, `with`, câu lệnh SQL cơ bản và khái niệm transaction. Ví dụ dùng **Python 3.12 trở lên**, cụ thể lựa chọn API có từ Python 3.12; không dựa vào giá trị transaction mặc định có thể thay đổi giữa các phiên bản.

## Bài toán mẫu và quy tắc nghiệp vụ

Ứng dụng giả định có tên `taskcli`, lưu việc trong một tệp SQLite cục bộ riêng. Chỉ có bốn thao tác:

| Thao tác | Ý nghĩa | Kết quả nghiệp vụ |
|---|---|---|
| `init` | Khởi tạo bảng nếu chưa có | Không xóa hoặc làm rỗng bảng đã có |
| `add --title TEXT` | Thêm một việc chưa hoàn tất | Một `Task` mới |
| `list` | Liệt kê việc chưa hoàn tất | Một dãy, có thể rỗng |
| `list --include-done` | Liệt kê mọi việc | Một dãy sắp theo ID tăng dần |
| `done ID` | Đưa việc sang trạng thái hoàn tất | `Task` sau thao tác, hoặc lỗi không tồn tại |

Các quyết định của dự án, không phải quy tắc mặc định của Python:

1. Tiêu đề được bỏ khoảng trắng ở hai đầu, dài từ 1 đến 120 ký tự theo `len()` của Python, không chứa CR, LF hoặc NUL. Không tự gộp khoảng trắng ở giữa.
2. ID nhận vào là số nguyên dương. Không có thao tác sửa ID, xóa việc hoặc chọn tùy ý bảng/cột SQL.
3. Hai việc cùng tiêu đề vẫn là hai việc khác nhau. Không dùng tiêu đề làm khóa.
4. Gọi `done` cho một việc đã hoàn tất vẫn thành công và trả cùng trạng thái. Đây là thao tác **lặp lại an toàn về trạng thái**.
5. Danh sách rỗng là thành công, không phải lỗi “không tìm thấy”. Lỗi không tìm thấy chỉ áp dụng khi yêu cầu một ID cụ thể.
6. `init` là thao tác chuẩn bị lưu trữ, không phải quy tắc về một việc. Những lệnh khác không tự tạo cơ sở dữ liệu mới khi đường dẫn bị gõ nhầm.

Một tiêu đề như `Review Lan's outline` chỉ là dữ liệu bình thường. Adapter phải lưu được dấu nháy bằng tham số SQL, không yêu cầu người dùng tự escape.

## Ranh giới phụ thuộc: ai được biết điều gì?

```text
argv ──> CLI adapter ──> TaskService ──> TaskRepository (Protocol)
            │                                 ▲
            │ ghép các thành phần             │ thực hiện hợp đồng
            └──────────────────────> SQLiteTaskRepository ──> tệp SQLite

Task/ngoại lệ <── kết quả nghiệp vụ <── chuyển đổi hàng dữ liệu
     │
     └── CLI chuyển thành JSON, chọn stdout/stderr và mã thoát
```

Mũi tên gọi lúc chạy đi từ service đến repository cụ thể. Nhưng phụ thuộc trong mã đi từ adapter SQLite vào hợp đồng do lõi định nghĩa, không đi từ lõi ra thư viện SQLite.

Sơ đồ dưới theo dõi một lời gọi dữ liệu thông thường và các nhánh kết quả, bổ sung cho sơ đồ phụ thuộc phía trên:

```mermaid
flowchart TD
    A["Đối số argv"] --> B["CLI phân tích cú pháp"]
    B --> C["TaskService áp dụng quy tắc nghiệp vụ"]
    C --> D["Gọi cổng TaskRepository"]
    D --> E["Adapter SQLite: bind giá trị và transaction"]
    E --> F["Tệp việc cá nhân giả định"]
    F --> G["Adapter vật chất hóa Task hoặc tuple"]
    G --> H["CLI serialize kết quả sau khi transaction kết thúc"]
    H --> I["stdout: JSON thành công; mã 0"]
    B -->|Lỗi cú pháp| J["CLI ánh xạ ngoại lệ"]
    C -->|InputError hoặc TaskNotFound| J
    E -->|StorageError| J
    J --> K["stderr: JSON lỗi; mã 2, 3 hoặc 4"]
```

Nhánh `--help` và lỗi ngoài dự kiến được quy định riêng trong hợp đồng tiến trình bên dưới. Không có mũi tên nào yêu cầu lõi trực tiếp ghi ra luồng xuất.

| Thành phần | Được làm | Không nên làm |
|---|---|---|
| Lõi | Chuẩn hóa tiêu đề, kiểm tra ID, quyết định ý nghĩa “không tồn tại” | Đọc `Namespace`, gọi `print()`, biết tên bảng, trả mã thoát |
| Adapter SQLite | SQL, bind giá trị, transaction, ánh xạ hàng, dịch lỗi driver | In thông báo thành công, quyết định cách diễn giải CLI |
| Adapter CLI | Parse tham số, ghép đối tượng, serialize JSON, ánh xạ lỗi | Chứa SQL hoặc sao chép quy tắc tiêu đề |
| Điểm vào tiến trình | Chuyển giá trị trả về của `main()` thành trạng thái kết thúc | Khiến thư viện nghiệp vụ tự kết thúc toàn bộ chương trình |

Tách lõi không có nghĩa là mọi thứ đều thuần hàm. `TaskService` gọi một cổng lưu trữ nên vẫn gây hiệu ứng thông qua cổng đó; nó chỉ không biết công nghệ thực hiện hiệu ứng. Hàm chuẩn hóa tiêu đề mới là phần thuần dữ liệu.

Cấu trúc gói **minh họa**, không phải yêu cầu tạo hay chạy các tệp trong bài:

```text
taskcli/
├── __init__.py       # rỗng
├── core.py           # kiểu dữ liệu, lỗi, cổng và ca sử dụng
├── sqlite_repo.py    # adapter lưu trữ
├── cli.py            # adapter dòng lệnh và ghép phụ thuộc
└── __main__.py       # điểm vào python -m taskcli
```

## Lõi có kiểu: đối tượng, cổng và ca sử dụng

`Protocol` cho phép công cụ phân tích kiểu nhận một lớp có các phương thức phù hợp mà không buộc lớp đó kế thừa trực tiếp protocol. Type hint không tự xác thực dữ liệu khi Python chạy, vì vậy quy tắc nghiệp vụ vẫn phải có kiểm tra rõ ràng. Xem [tài liệu chính thức về typing và structural subtyping](https://docs.python.org/3.12/library/typing.html#nominal-vs-structural-subtyping).

Mã minh họa cho `core.py`:

```python
from dataclasses import dataclass
from typing import Protocol


class InputError(ValueError):
    """Dữ liệu không đáp ứng quy tắc của ca sử dụng."""


class TaskNotFound(LookupError):
    """Không tồn tại việc có ID được yêu cầu."""


class StorageError(RuntimeError):
    """Cổng lưu trữ không thể hoàn tất thao tác."""


@dataclass(frozen=True, slots=True)
class Task:
    id: int
    title: str
    done: bool


def normalize_title(title: str) -> str:
    if not isinstance(title, str):
        raise InputError("Title must be text.")
    normalized = title.strip()
    if (
        not 1 <= len(normalized) <= 120
        or any(char in normalized for char in ("\r", "\n", "\x00"))
    ):
        raise InputError(
            "Title must contain 1..120 characters and no CR, LF or NUL."
        )
    return normalized


class TaskRepository(Protocol):
    def add(self, title: str) -> Task:
        """Nhận tiêu đề đã chuẩn hóa; trả việc mới sau khi lưu thành công."""
        ...

    def list_tasks(self, *, include_done: bool) -> tuple[Task, ...]:
        """Trả ảnh chụp dữ liệu theo ID tăng dần, không trả cursor sống."""
        ...

    def mark_done(self, task_id: int) -> Task | None:
        """Trả việc đã hoàn tất; None nếu không có ID này."""
        ...


class TaskService:
    def __init__(self, repository: TaskRepository) -> None:
        self._repository = repository

    def add(self, title: str) -> Task:
        return self._repository.add(normalize_title(title))

    def list_tasks(
        self, *, include_done: bool = False
    ) -> tuple[Task, ...]:
        return self._repository.list_tasks(include_done=include_done)

    def complete(self, task_id: int) -> Task:
        # bool là lớp con của int, nhưng không phải ID hợp lệ của dự án.
        if type(task_id) is not int or task_id <= 0:
            raise InputError("Task ID must be a positive integer.")
        task = self._repository.mark_done(task_id)
        if task is None:
            raise TaskNotFound("Task does not exist.")
        return task
```

Điểm quan trọng là chữ ký không có `sqlite3.Row`, `argparse.Namespace`, `TextIO`, JSON hoặc mã thoát. Một adapter API về sau có thể gọi cùng `TaskService`, nhưng tự chuyển lỗi sang hợp đồng HTTP riêng.

`Task` là ảnh chụp kết quả. `frozen=True` ngăn gán lại các trường qua thao tác thông thường; nó không chứng minh dữ liệu hợp lệ và không tạo tính bất biến sâu cho mọi loại trường có thể bổ sung sau này. Các trường hiện tại là `int`, `str`, `bool`. Xem [hành vi của dataclass và frozen](https://docs.python.org/3.12/library/dataclasses.html#frozen-instances).

Cổng còn có hợp đồng hành vi mà kiểu không diễn tả hết:

- `add()` không được báo thành công trước khi lưu xong.
- `list_tasks()` trả dữ liệu đã được vật chất hóa, không phụ thuộc connection còn mở.
- `mark_done()` phân biệt không có hàng với không truy cập được dữ liệu.
- Lỗi kỹ thuật dự kiến của backend đi qua `StorageError`, không giả làm `None` hoặc danh sách rỗng.

Các ngoại lệ này nằm cùng hợp đồng lõi để service và adapter cùng dùng được. `StorageError` không chứa mã lỗi SQLite công khai.

## Adapter SQLite: chi tiết lưu trữ dừng ở biên

### Lược đồ bảo vệ dữ liệu, không thay thế nghiệp vụ

Bảng chỉ cần ba cột. `INTEGER PRIMARY KEY` cung cấp định danh cho hàng; `NOT NULL` và `CHECK` là hàng rào bổ sung cho trạng thái lưu. Không suy ra rằng khai báo một cột có kiểu là đủ để xác thực mọi dữ liệu ứng dụng. Chi tiết về khóa và ràng buộc được mô tả trong [CREATE TABLE của SQLite](https://www.sqlite.org/lang_createtable.html).

Adapter bên dưới cố ý không có chức năng nhận tên bảng, tên cột hoặc SQL từ người dùng. `CREATE TABLE IF NOT EXISTS` chỉ tránh lỗi khi bảng đã tồn tại, **không phải** cơ chế migration hay xác minh bảng cũ có đúng lược đồ.

### Mỗi thao tác repository có một transaction ngắn

Ví dụ chọn rõ `autocommit=False`, dùng `with connection` để kết thúc transaction và `closing()` để đóng connection. Context manager của connection không tự đóng tài nguyên. Các giá trị SQL dùng placeholder `?` với tuple tham số; placeholder dành cho giá trị, không dùng thay tên bảng/cột. Đây là những hành vi được quy định trong [sqlite3: transaction, context manager và parameter binding](https://docs.python.org/3.12/library/sqlite3.html#how-to-guides).

Mã minh họa cho `sqlite_repo.py`:

```python
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from .core import InputError, StorageError, Task, normalize_title


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
)
"""


def _decode_task(row: sqlite3.Row) -> Task:
    # Chuyển dữ liệu động từ driver thành dữ liệu có kiểu tại một chỗ.
    task_id: object = row["id"]
    title: object = row["title"]
    done: object = row["done"]
    if (
        type(task_id) is not int
        or task_id <= 0
        or not isinstance(title, str)
        or type(done) is not int
        or done not in (0, 1)
    ):
        raise StorageError("Stored task has an invalid shape.")
    try:
        normalized = normalize_title(title)
    except InputError as exc:
        raise StorageError("Stored task has an invalid title.") from exc
    if title != normalized:
        raise StorageError("Stored task has an unnormalized title.")
    return Task(id=task_id, title=title, done=(done == 1))


class SQLiteTaskRepository:
    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _transaction(
        self, *, create: bool = False
    ) -> Iterator[sqlite3.Connection]:
        try:
            # as_uri() mã hóa ký tự đặc biệt của đường dẫn thành URI tệp.
            # Chỉ init dùng rwc; các lệnh dữ liệu yêu cầu tệp đã tồn tại.
            mode = "rwc" if create else "rw"
            uri = self._path.resolve().as_uri() + "?mode=" + mode
            with closing(
                sqlite3.connect(
                    uri, uri=True, timeout=2.0, autocommit=False
                )
            ) as connection:
                connection.row_factory = sqlite3.Row
                with connection:
                    yield connection
        except (sqlite3.Error, OSError) as exc:
            raise StorageError("Storage operation could not finish.") from exc

    def initialize(self) -> None:
        with self._transaction(create=True) as connection:
            connection.execute(_SCHEMA)

    def add(self, title: str) -> Task:
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title, done) VALUES (?, 0)",
                (title,),
            )
            task_id = cursor.lastrowid
            if task_id is None:
                raise StorageError("Storage did not return a task ID.")
            return Task(id=task_id, title=title, done=False)

    def list_tasks(self, *, include_done: bool) -> tuple[Task, ...]:
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT id, title, done FROM tasks "
                "WHERE (? = 1 OR done = 0) ORDER BY id ASC",
                (int(include_done),),
            ).fetchall()
            return tuple(_decode_task(row) for row in rows)

    def mark_done(self, task_id: int) -> Task | None:
        # ID hàng SQLite không thể vượt số nguyên có dấu 64 bit.
        # ID dương lớn hơn miền này chắc chắn không tồn tại ở backend này.
        if task_id > 2**63 - 1:
            return None
        with self._transaction() as connection:
            connection.execute(
                "UPDATE tasks SET done = 1 WHERE id = ?", (task_id,)
            )
            row = connection.execute(
                "SELECT id, title, done FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
            return None if row is None else _decode_task(row)
```

Chỉ phần lựa chọn chế độ URI ghép các hằng do chương trình kiểm soát. Không giá trị tiêu đề hay ID nào được nối vào câu SQL. Tuple một phần tử phải có dấu phẩy: `(title,)`, không phải `(title)`.

Các quyết định đáng chú ý:

- `mode=rw` tránh vô tình tạo tệp mới ở các lệnh dữ liệu; `init` mới cho phép tạo tệp. Ví dụ dành cho tệp cục bộ, không hỗ trợ cơ sở dữ liệu `:memory:` vì mỗi thao tác mở connection riêng.
- `UPDATE` rồi `SELECT` diễn ra trong cùng transaction. Nếu không có hàng, adapter trả `None`; nếu đã hoàn tất thì hàng vẫn được trả về. Không dùng số hàng cập nhật để suy luận sai rằng việc đã hoàn tất là lỗi.
- Giá trị `return` trong khối `with` chỉ ra khỏi phương thức sau khi các context manager kết thúc. Nếu commit lỗi, luồng không đi đến phần in JSON thành công.
- `fetchall()` và chuyển thành tuple diễn ra trước khi đóng connection. Không trả generator đọc cursor sau đó.
- Lỗi định dạng dữ liệu đã lưu không được báo thành lỗi nhập liệu của người đang gọi. Adapter dịch nó thành `StorageError`.
- Ràng buộc SQL và kiểm tra hàng không tự sửa dữ liệu cũ. Không “chữa” một tiêu đề lỗi khi đọc rồi im lặng trả thành công.

Miền số nguyên lưu được trong SQLite là chi tiết của adapter, không cần ép mọi ca sử dụng Python sang kiểu chuỗi. Xem [kiểu dữ liệu số nguyên của SQLite](https://www.sqlite.org/datatype3.html#storage_classes_and_datatypes).

Cách mở transaction trên không phải chiến lược cho tải ghi lớn: SQLite chỉ có một writer tại một thời điểm. `timeout` là thời gian chờ khóa của connection, không phải hạn chót tổng cho toàn bộ tiến trình. Không giữ transaction trong lúc chờ nhập bàn phím, gọi mạng hay ghi báo cáo dài. Xem [read transaction và write transaction của SQLite](https://www.sqlite.org/lang_transaction.html#read_transactions_versus_write_transactions).

Nếu một ca sử dụng sau này phải cập nhật hai repository như một đơn vị nguyên tử, không gọi hai phương thức tự commit rồi giả định có thể rollback cả hai. Khi đó cần thiết kế cổng transaction/unit-of-work riêng; chưa cần thêm lớp này cho một thay đổi một việc.

## Hợp đồng tiến trình: mã thoát và hai luồng xuất

Tự động hóa lành tính ở đây có thể là một tác vụ cá nhân đọc danh sách rồi tạo bản tóm tắt riêng. Tiến trình gọi cần một hợp đồng, không cần đoán nghĩa qua câu “Done!”.

### Hình dạng dữ liệu phiên bản 1

Ngoại trừ yêu cầu trợ giúp, mỗi lần gọi thông thường tạo **một đối tượng JSON trên một dòng**, kết thúc bằng newline:

- Thành công: stdout có `{ "version": 1, "ok": true, "data": ... }`, stderr rỗng.
- Thất bại đã xử lý: stdout rỗng, stderr có `{ "version": 1, "ok": false, "error": { "code": ..., "message": ... } }`.
- Không đọc stdin, không hỏi xác nhận, không có spinner, bảng màu hoặc lời chào chen vào JSON.
- `error.code` là khóa cho chương trình; `message` dành cho người đọc và có thể đổi cách diễn đạt.
- `Task` có `id` là số nguyên, `title` là chuỗi, `done` là boolean JSON, không phải chuỗi `"false"` hoặc số 0/1.
- Danh sách luôn sắp theo ID. Thứ tự khóa và khoảng trắng của JSON không phải giao ước để so sánh chuỗi nguyên văn.
- Serializer dùng `ensure_ascii=True`: ký tự ngoài ASCII được biểu diễn bằng escape JSON; bên đọc JSON khôi phục đúng Unicode. Không suy luận rằng tiêu đề chỉ được chứa tiếng Anh. Xem [json.ensure_ascii](https://docs.python.org/3.12/library/json.html#json.dump).

| Mã thoát | `error.code` nếu có | Ý nghĩa |
|---:|---|---|
| 0 | Không có | Thao tác thành công; danh sách rỗng cũng là thành công |
| 1 | `internal_error` | Lỗi ngoài dự kiến trong phần xử lý lệnh |
| 2 | `invalid_input` | Sai cú pháp CLI hoặc vi phạm quy tắc dữ liệu |
| 3 | `not_found` | Không có việc mang ID được yêu cầu |
| 4 | `storage_error` | Không thể hoàn tất thao tác lưu trữ |
| 0 khi `--help` | Không có | Văn bản trợ giúp cho người đọc trên stdout, không phải JSON |

Các mã 1, 3, 4 ở đây là lựa chọn của dự án, không phải một chuẩn bắt buộc cho mọi CLI. Giá trị trả về của `main()` chưa tự đổi trạng thái tiến trình; điểm vào phải chuyển nó thành `SystemExit`. Python coi 0 là thành công và số khác 0 là kết thúc không thành công theo [hợp đồng sys.exit](https://docs.python.org/3.12/library/sys.html#sys.exit).

Hợp đồng JSON áp dụng khi tiến trình còn xử lý được và ghi được luồng xuất. Mất điện, bị hệ điều hành kết thúc, ngắt bàn phím hoặc đường ống xuất bị đóng có thể không để lại JSON hoàn chỉnh. Bên gọi phải xem thiếu JSON, JSON sai cấu trúc và mã thoát bất thường là thất bại giao tiếp, không tự coi là danh sách rỗng.

### Xử lý cả lỗi parser, không chỉ lỗi service

Mặc định `ArgumentParser.error()` in usage rồi thoát với mã 2. Muốn lỗi cú pháp cũng có JSON, phải xử lý ngay tại adapter parser; chỉ bọc `TaskService` là chưa đủ. Ví dụ ghi đè `error()` và `exit()` để các nhánh parser quay về một nơi ánh xạ lỗi; xem [các phương thức kết thúc của argparse](https://docs.python.org/3.12/library/argparse.html#exiting-methods).

Mã minh họa cho `cli.py`:

```python
import argparse
import json
import sys
from dataclasses import asdict
from enum import IntEnum
from pathlib import Path
from typing import NoReturn, TextIO

from .core import InputError, StorageError, TaskNotFound, TaskService
from .sqlite_repo import SQLiteTaskRepository


class ExitCode(IntEnum):
    OK = 0
    INTERNAL = 1
    INVALID = 2
    NOT_FOUND = 3
    STORAGE = 4


class UsageError(ValueError):
    pass


class HelpRequested(Exception):
    pass


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # Không chuyển thông báo parser phụ thuộc phiên bản thành API công khai.
        raise UsageError("Invalid command arguments; see --help.")

    def exit(
        self, status: int = 0, message: str | None = None
    ) -> NoReturn:
        if status == 0:
            # Action --help đã in trợ giúp trước khi gọi exit().
            raise HelpRequested()
        raise UsageError("Invalid command arguments; see --help.")


def build_parser() -> argparse.ArgumentParser:
    parser = JsonArgumentParser(prog="taskcli", allow_abbrev=False)
    parser.add_argument("--db", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", allow_abbrev=False)
    add = commands.add_parser("add", allow_abbrev=False)
    add.add_argument("--title", required=True)
    listing = commands.add_parser("list", allow_abbrev=False)
    listing.add_argument("--include-done", action="store_true")
    done = commands.add_parser("done", allow_abbrev=False)
    done.add_argument("task_id", type=int)
    return parser


def dispatch(args: argparse.Namespace) -> dict[str, object]:
    # Namespace chỉ xuất hiện ở adapter, không đi vào lõi.
    repository = SQLiteTaskRepository(args.db)
    service = TaskService(repository)
    if args.command == "init":
        repository.initialize()
        return {"initialized": True}
    if args.command == "add":
        return {"task": asdict(service.add(args.title))}
    if args.command == "list":
        tasks = service.list_tasks(include_done=args.include_done)
        return {"tasks": [asdict(task) for task in tasks]}
    if args.command == "done":
        return {"task": asdict(service.complete(args.task_id))}
    raise RuntimeError("Unreachable command.")


def emit(payload: dict[str, object], stream: TextIO) -> None:
    print(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":")),
        file=stream,
        flush=True,
    )


def fail(code: str, message: str, status: ExitCode) -> int:
    emit(
        {
            "version": 1,
            "ok": False,
            "error": {"code": code, "message": message},
        },
        sys.stderr,
    )
    return int(status)


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
        data = dispatch(args)
    except HelpRequested:
        return int(ExitCode.OK)
    except (UsageError, InputError) as exc:
        return fail("invalid_input", str(exc), ExitCode.INVALID)
    except TaskNotFound as exc:
        return fail("not_found", str(exc), ExitCode.NOT_FOUND)
    except StorageError:
        # Không đưa câu SQL, đường dẫn hoặc thông báo driver ra giao thức.
        return fail(
            "storage_error", "Storage operation could not finish.",
            ExitCode.STORAGE,
        )
    except Exception:
        # Chỉ chặn ở biên tiến trình, không dùng trong lõi/repository.
        return fail(
            "internal_error", "Unexpected internal error.",
            ExitCode.INTERNAL,
        )
    emit({"version": 1, "ok": True, "data": data}, sys.stdout)
    return int(ExitCode.OK)
```

Mã minh họa cho `__main__.py`:

```python
from .cli import main

raise SystemExit(main())
```

`--db` là tùy chọn cấp cao nhất, vì vậy trong cú pháp minh họa nó đứng **trước** tên lệnh. Parser con mặc định dùng cùng lớp parser, nên lỗi thiếu `--title` và lỗi ID không chuyển được sang số cũng đi qua `JsonArgumentParser.error()`.

`except Exception` ở cuối `main()` không khẳng định mọi lỗi đều là lỗi lưu trữ; nó dành mã riêng cho lỗi ngoài dự kiến. Không bắt `BaseException`, không nuốt `SystemExit`/`KeyboardInterrupt`, không che lỗi bằng kết quả thành công. Phiên bản phát hành thực tế còn cần kênh chẩn đoán riêng được thiết kế cẩn thận, tránh ghi dữ liệu việc cá nhân; ví dụ này không tự tạo log hay gửi báo cáo đi đâu.

Việc xuất kết quả thành công đặt sau phần xử lý lệnh. Lỗi ghi stdout không được giả làm lỗi nghiệp vụ có JSON đầy đủ. Nếu commit đã xong nhưng bên gọi không nhận được đầu ra, bên gọi vẫn phải xem kết quả thao tác là chưa xác định từ góc nhìn giao tiếp.

## Sản phẩm mẫu: phiên làm việc dự kiến, không chạy lệnh

Các khối sau là bản mô tả tĩnh. Giả định tệp `demo-tasks.sqlite3` là tệp mới trong thư mục thực hành riêng, chỉ có các thao tác được mô tả theo thứ tự này. Không dùng các ID ví dụ để suy ra ID trong một tệp có dữ liệu sẵn.

Sản phẩm mẫu gồm bốn tệp mã đầy đủ `core.py`, `sqlite_repo.py`, `cli.py`, `__main__.py` đã trình bày ở trên cùng `__init__.py` rỗng. Kịch bản đầu-cuối là khởi tạo kho riêng, thêm tiêu đề `"  Draft outline  "`, hoàn tất việc vừa thêm rồi đọc danh sách còn mở. Đầu ra nghiệm thu của kịch bản là các đối tượng JSON, luồng xuất và mã thoát bên dưới; đây không phải bằng chứng đã thực thi gói.

### Chuẩn bị và thêm một việc giả định

Lời gọi minh họa:

```text
python -m taskcli --db ./demo-tasks.sqlite3 init
```

stdout dự kiến, stderr rỗng, mã thoát 0:

```json
{"version":1,"ok":true,"data":{"initialized":true}}
```

Lời gọi minh họa tiếp theo:

```text
python -m taskcli --db ./demo-tasks.sqlite3 add --title "  Draft outline  "
```

stdout dự kiến, stderr rỗng, mã thoát 0:

```json
{"version":1,"ok":true,"data":{"task":{"id":1,"title":"Draft outline","done":false}}}
```

Khoảng trắng hai đầu mất đi vì service chuẩn hóa; không phải do CLI tự sửa hoặc SQLite tự trim.

### Hoàn tất và danh sách rỗng

Lời gọi minh họa:

```text
python -m taskcli --db ./demo-tasks.sqlite3 done 1
```

stdout dự kiến, stderr rỗng, mã thoát 0:

```json
{"version":1,"ok":true,"data":{"task":{"id":1,"title":"Draft outline","done":true}}}
```

Gọi `done 1` lần nữa trong trạng thái giả định trên vẫn trả kết quả thành công tương đương. Sau đó `list` không kèm `--include-done` có stdout dự kiến:

```json
{"version":1,"ok":true,"data":{"tasks":[]}}
```

Mã thoát vẫn là 0 và stderr rỗng. Nếu thêm `--include-done`, dãy chứa việc ID 1 với `done: true`.

### Phân biệt các đường lỗi

| Lời gọi/sự kiện giả định | stdout | stderr dự kiến | Mã |
|---|---|---|---:|
| `done 99` khi chỉ có ID 1 | Rỗng | JSON `not_found` | 3 |
| `done 0` | Rỗng | JSON `invalid_input` từ lõi | 2 |
| `done abc` | Rỗng | JSON `invalid_input` từ parser | 2 |
| `add --title "   "` | Rỗng | JSON `invalid_input` từ lõi | 2 |
| `add` thiếu `--title` | Rỗng | JSON `invalid_input` từ parser | 2 |
| `list` với tệp chưa được tạo | Rỗng | JSON `storage_error`; không tự tạo tệp | 4 |
| Không thể hoàn tất transaction | Rỗng | JSON `storage_error` | 4 |
| `--help` | Văn bản trợ giúp | Rỗng | 0 |

Các lệnh viết ngắn trong bảng vẫn giả định có tiền tố `python -m taskcli --db ./demo-tasks.sqlite3`, trừ `--help` có thể được yêu cầu trực tiếp.

Ví dụ stderr chính xác cho `done 99` trong tình huống giả định:

```json
{"version":1,"ok":false,"error":{"code":"not_found","message":"Task does not exist."}}
```

Không có dòng “đang mở cơ sở dữ liệu…” trên stdout trước JSON. Cũng không có traceback trong phản hồi lỗi đã được ánh xạ.

### Phân tích thiết kế của sản phẩm mẫu

1. **Một quy tắc tiêu đề dùng ở mọi điểm vào:** `TaskService.add()` gọi `normalize_title()` nên tiêu đề trong JSON là `Draft outline`. CLI không tự trim và adapter SQLite chỉ bind giá trị đã chuẩn hóa; một adapter API về sau dùng lại cùng quy tắc.
2. **Danh tính tách khỏi nội dung:** ID do kho cấp, tiêu đề không phải khóa. Vì vậy hai lần `add` cùng tiêu đề vẫn tạo hai việc; bên gọi không thể coi việc gửi lại `add` là an toàn chỉ vì chuỗi giống nhau.
3. **Thành công xuất sau biên transaction:** Repository chỉ trả ra ngoài sau khi các context manager kết thúc. CLI không công bố `ok: true` trước commit, và chỉ CLI có quyền chọn luồng xuất cùng mã thoát.
4. **Biên rỗng khác ngoại lệ không tồn tại:** Sau `done 1`, `list` trả `tasks: []` với mã 0. Ngược lại, `done 99` trong cùng trạng thái giả định trả lỗi `not_found` với mã 3; không có việc ID 99 không đồng nghĩa với không đọc được tệp.

## Tự động hóa cá nhân nên dựa vào điều gì?

Một bộ tạo bản tóm tắt riêng chỉ cần danh sách việc còn mở. Luồng quyết định ở mức thiết kế:

```text
Gọi đúng lệnh list với đường dẫn tệp thực hành do mình quản lý
    │
    ├─ mã 0 + JSON version 1 + ok true + data.tasks hợp lệ
    │      └─ tạo bản tóm tắt, kể cả khi tasks là []
    │
    └─ mã khác 0 hoặc phản hồi sai/thiếu
           └─ dừng bước phụ thuộc; không tạo bản tóm tắt giả là "không có việc"
```

Bên gọi nên giữ riêng stdout và stderr. Ghép hai luồng có thể làm mất khả năng đọc phản hồi máy. Không đưa nguyên tiêu đề vào chuỗi lệnh shell; khi thiết kế bộ gọi chương trình, truyền các đối số như các phần tử riêng biệt của danh sách đối số.

Không quyết định chỉ bằng việc stderr rỗng: mã thoát và hình dạng JSON đều cần đúng. Không quyết định bằng cách tìm chữ `success` trong một thông báo. Khi chưa biết `version`, cần từ chối diễn giải thay vì đoán.

Về khả năng thử lại:

- `list` không thay đổi các việc và phù hợp để đọc lại khi cần.
- `done ID` được dự án định nghĩa lặp lại an toàn về trạng thái.
- `add` **không** lặp lại an toàn: hai lần gọi tạo hai hàng. Nếu đã commit nhưng mất phản hồi, gọi lại mù quáng có thể tạo trùng. Cần thiết kế khóa yêu cầu/idempotency key riêng nếu muốn tự động thử lại thao tác thêm; bài này không cung cấp tính năng đó.
- Mã 4 không đủ để kết luận chắc chắn “chưa có thay đổi”. Nó nói adapter không xác nhận được toàn bộ thao tác. Không thêm vòng thử lại vô hạn hoặc tác vụ nền vào ví dụ.

Không có giao dịch nguyên tử chung giữa “commit SQLite” và “bên gọi đã đọc stdout”. Sự phân biệt này quan trọng hơn một câu thông báo thành công đẹp.

## Lỗi thường gặp và cách sửa

Những cách tách lớp sau trông đúng nhưng vẫn vi phạm ranh giới hoặc hợp đồng tiến trình:

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chuyển SQL sang file khác nhưng service vẫn nhận cursor | Công nghệ lưu trữ vẫn rò vào lõi | Cho service nhận `TaskRepository` |
| Kiểm tra tiêu đề chỉ trong parser | API/điểm vào khác có thể bỏ qua quy tắc | Đặt kiểm tra ở service/hàm nghiệp vụ |
| Repository trả `[]` khi SQLite lỗi | Không phân biệt hết việc với hỏng lưu trữ | Ném `StorageError` |
| Core gọi `sys.exit(3)` | Người dùng thư viện cũng bị kết thúc tiến trình | Core ném lỗi; CLI chọn mã |
| Repository tự `print()` | JSON stdout bị lẫn văn bản | Chỉ adapter CLI xuất phản hồi |
| Gắn type hint rồi coi dữ liệu DB là đã hợp lệ | Annotation không kiểm tra lúc chạy | Decode và xác thực tại biên |
| Commit xong in thông báo ở nhiều lớp | Có thể báo thành công trùng hoặc quá sớm | Một điểm xuất sau khi ca sử dụng trả về |
| Dùng một định dạng bảng cho cả người và máy | Căn cột, màu, tiêu đề thay đổi làm bộ đọc hỏng | Hợp đồng JSON riêng, `--help` riêng |

Không cần thêm framework, container phụ thuộc hoặc ORM chỉ để đạt các ranh giới này. Với dự án nhỏ, truyền repository qua constructor đã đủ biểu đạt hướng phụ thuộc.

## Bài thực hành

Chỉ suy luận trên mã và dữ liệu giả định, không chạy chương trình, mở tệp SQLite hay gọi hệ thống bên ngoài. Mỗi bài là một tình huống độc lập; không cộng dồn trạng thái giữa các bài.

1. **Lập bản đồ trách nhiệm.** Đầu vào là năm thao tác trong mã mẫu: `normalize_title(title)`, `parse_args(argv)`, `connection.execute(_SCHEMA)`, `json.dumps(payload)` và `SystemExit(main())`. Lập bảng năm hàng, mỗi hàng chọn đúng nơi sở hữu thao tác trong bốn nơi: lõi, adapter CLI, adapter SQLite, điểm vào tiến trình; ghi một lý do cho lựa chọn. Kết luận lõi có cần import `sqlite3` hay `argparse` không.
2. **Phân loại đầu vào ở đúng biên.** Xét riêng ba lời gọi CLI rút gọn `add --title "   "`, `done 0`, `done abc`; mỗi lời gọi đều có tiền tố `python -m taskcli --db ./demo-tasks.sqlite3` và parser nhận đủ các đối số còn lại. Lập bảng cho mỗi ca: lớp phát hiện lỗi, có gọi repository hay không, stdout, JSON stderr đầy đủ và mã thoát. Không cần giả định nội dung tệp vì cả ba ca đều phải bị chặn trước truy cập kho.
3. **Đọc rỗng khác đọc thất bại.** Với lệnh `list` mặc định, tình huống A: repository trả tuple rỗng; tình huống B: repository ném `StorageError` trước khi trả kết quả. Viết hai phản hồi hoàn chỉnh gồm stdout, stderr và mã thoát, rồi nêu vì sao bên gọi chỉ được tạo bản tóm tắt “không có việc” ở một tình huống.
4. **Thiết kế quyết định của bên gọi.** Một bộ tóm tắt cá nhân có bốn phản hồi giả định trong bảng dưới. Bộ này chỉ chấp nhận phiên bản 1, kiểm tra cấu trúc `Task` theo hợp đồng và không tự thử lại thao tác ghi. Lập bảng đầu ra: `Open tasks: N` hoặc `STOP`, kèm lý do cho từng ca. Sau đó phân công ba trách nhiệm: chuẩn hóa tiêu đề khi thêm, chuyển hàng DB thành `Task`, và kiểm tra phiên bản phản hồi.

   | Ca | Mã thoát | stdout | stderr |
   |---|---:|---|---|
   | A | 0 | `{"version":1,"ok":true,"data":{"tasks":[]}}` | Rỗng |
   | B | 4 | Rỗng | `{"version":1,"ok":false,"error":{"code":"storage_error","message":"Storage operation could not finish."}}` |
   | C | 0 | `{"version":2,"ok":true,"data":{"tasks":[]}}` | Rỗng |
   | D | 0 | `{"version":1,"ok":true,"data":{"tasks":[{"id":2,"title":"Plan","done":false}]}}` | Rỗng |

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bản đồ trách nhiệm:

   | Thao tác | Nơi sở hữu | Lý do |
   |---|---|---|
   | `normalize_title(title)` | Lõi | Quy tắc tiêu đề phải dùng lại được ở mọi điểm vào |
   | `parse_args(argv)` | Adapter CLI | Cú pháp dòng lệnh không phải dữ liệu nghiệp vụ |
   | `connection.execute(_SCHEMA)` | Adapter SQLite | SQL và tài nguyên connection thuộc công nghệ lưu trữ |
   | `json.dumps(payload)` | Adapter CLI | JSON là định dạng giao tiếp của tiến trình |
   | `SystemExit(main())` | Điểm vào tiến trình | Chuyển mã trả về thành trạng thái kết thúc, không kết thúc từ lõi |

   Lõi không cần import `sqlite3` hoặc `argparse`, vì nó chỉ dùng kiểu nghiệp vụ và cổng `TaskRepository`.
2. Cả ba ca đều có stdout rỗng và không gọi repository. Hai ca đầu qua parser hợp lệ rồi bị lõi từ chối; ca cuối không tạo được ID số nguyên ở parser. Mỗi JSON dưới đây là một dòng stderr kết thúc bằng newline, mã thoát đều là 2.

   | Ca | Nơi phát hiện | JSON stderr |
   |---|---|---|
   | Tiêu đề chỉ có khoảng trắng | `normalize_title()` qua service | `{"version":1,"ok":false,"error":{"code":"invalid_input","message":"Title must contain 1..120 characters and no CR, LF or NUL."}}` |
   | `done 0` | `TaskService.complete()` | `{"version":1,"ok":false,"error":{"code":"invalid_input","message":"Task ID must be a positive integer."}}` |
   | `done abc` | `JsonArgumentParser.error()` | `{"version":1,"ok":false,"error":{"code":"invalid_input","message":"Invalid command arguments; see --help."}}` |

3. A có stdout `{"version":1,"ok":true,"data":{"tasks":[]}}`, stderr rỗng, mã 0. B có stdout rỗng, stderr `{"version":1,"ok":false,"error":{"code":"storage_error","message":"Storage operation could not finish."}}`, mã 4. Mỗi JSON kết thúc bằng newline. A xác nhận đã đọc thành công nhưng không có việc còn mở; B không xác nhận được danh sách, nên diễn giải B thành “không có việc” sẽ che mất lỗi lưu trữ.
4. Bảng quyết định:

   | Ca | Đầu ra của bộ tóm tắt | Lý do |
   |---|---|---|
   | A | `Open tasks: 0` | Mã 0, phiên bản 1 và dãy rỗng hợp lệ là thành công |
   | B | `STOP` | Mã 4 báo lỗi, không có danh sách đáng tin để đếm |
   | C | `STOP` | Phiên bản 2 chưa được hỗ trợ, không suy đoán cấu trúc dù mã 0 |
   | D | `Open tasks: 1` | Có một `Task` hợp lệ với `done: false` trong phản hồi phiên bản 1 |

   Chuẩn hóa tiêu đề thuộc lõi/service, giải mã hàng DB thuộc adapter SQLite, kiểm tra phiên bản JSON thuộc bộ gọi tiến trình. Phân công này ngăn lõi phụ thuộc giao thức CLI và ngăn bên gọi tự đoán dữ liệu lưu trữ.

</details>

## Câu hỏi tự kiểm tra

Không chạy chương trình hay kiểm thử cơ sở dữ liệu. Hãy đọc mã và ghi câu trả lời cho các tình huống độc lập sau:

1. `service.add("  Read chapter  ")` sẽ truyền chuỗi nào cho repository? Quy tắc đó nằm ở đâu?
2. Tệp giả định chỉ có việc ID 7 đã hoàn tất. `complete(7)` và `complete(8)` khác nhau ở dữ liệu trả về, ngoại lệ và mã thoát như thế nào?
3. Tại sao không thể đưa `tuple(_decode_task(row) for row in rows)` ra ngoài phạm vi đọc cursor nếu `rows` được thay bằng một cursor đang đọc dở?
4. Một người đổi `list_tasks()` thành `except StorageError: return ()`. Hợp đồng tự động hóa bị phá ở điểm nào?
5. Nếu cần thêm cách hiển thị bảng cho con người, phần nào nên thay đổi và phần nào giữ nguyên?
6. Một lần `add` đã lưu nhưng đầu ra không đến bên gọi. Vì sao gọi lại khác với gọi lại `done`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Repository nhận `"Read chapter"`; `normalize_title()` được service gọi trước khi truy cập cổng lưu trữ.
2. ID 7 trả `Task(done=True)` và CLI thành công mã 0. ID 8 làm adapter trả `None`, service ném `TaskNotFound`, CLI xuất JSON lỗi trên stderr và trả mã 3.
3. Mã hiện tại đã `fetchall()` nên vật chất hóa trước khi đóng. Nếu thay bằng cursor/generator còn phụ thuộc connection mà đọc sau khi connection đóng, dữ liệu không còn có bảo đảm truy cập được. Cần hoàn tất việc đọc và chuyển đổi khi tài nguyên còn sống.
4. Lỗi lưu trữ bị đổi nghĩa thành danh sách rỗng thành công. Bộ tạo bản tóm tắt có thể kết luận sai rằng không còn việc nào.
5. Thay adapter CLI bằng bộ định dạng được chọn rõ ràng, chẳng hạn một chế độ chỉ dành cho người. Không đổi quy tắc tiêu đề, `TaskService` hoặc repository; không âm thầm đổi stdout của chế độ JSON hiện có.
6. `add` cấp danh tính mới cho mỗi lần gọi nên có thể tạo hai việc. `done` đặt cùng một trạng thái cho cùng ID nên không sinh thêm việc. Dù vậy bên gọi vẫn phải xử lý lỗi giao tiếp riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu chữ ký lõi: không nhận `Namespace`, connection/cursor, `TextIO` hoặc mã thoát.
- [ ] Kiểm tra `TaskService.add()` gọi chuẩn hóa trước repository, với độ dài 1–120 và loại CR/LF/NUL.
- [ ] Xác nhận `complete()` từ chối ID không dương và `bool`, phân biệt `None` với `StorageError`.
- [ ] Đọc mọi câu SQL để xác nhận giá trị dùng placeholder và tuple tham số; không có đầu vào chọn bảng/cột.
- [ ] Xác nhận chỉ `init` mở chế độ tạo tệp; lệnh dữ liệu dùng `mode=rw`.
- [ ] Theo dấu transaction: commit/rollback kết thúc trước khi trả kết quả ra ngoài, connection luôn được đóng.
- [ ] Xác nhận danh sách đã được vật chất hóa và kiểm tra hàng trước khi connection đóng, không trả cursor sống.
- [ ] Đối chiếu mọi nhánh parser, nghiệp vụ và lưu trữ với bảng mã 0/1/2/3/4; điểm vào dùng `SystemExit(main())`.
- [ ] Kiểm tra hợp đồng JSON một dòng có newline: thành công chỉ stdout, lỗi đã xử lý chỉ stderr; `--help` là ngoại lệ văn bản rõ ràng.
- [ ] Rà phản hồi công khai để không lộ SQL, đường dẫn hoặc traceback; các lớp dưới CLI không tự in.
- [ ] Đối chiếu các biên tĩnh: danh sách rỗng, ID không tồn tại, việc đã hoàn tất và đầu ra bị mất sau commit.
- [ ] Ghi rõ đầu ra trong bài là dự kiến; không gắn nhãn đã chạy hoặc khuyên thử lại `add` mù quáng.

## Kết luận

Một CLI SQLite dễ tích hợp không chỉ cần các phương thức được chia thành nhiều file. Nó cần **lõi diễn đạt nghiệp vụ bằng kiểu và ngoại lệ**, **adapter lưu trữ chịu trách nhiệm SQL cùng transaction**, và **adapter CLI có hợp đồng tiến trình rõ ràng**. Khi ba ranh giới này được giữ, thay cách hiển thị, đóng gói điểm vào hoặc tái sử dụng nghiệp vụ trong API không buộc phải viết lại quy tắc về một việc cá nhân.

## Tài liệu tham khảo

- [Python 3.12: typing và structural subtyping](https://docs.python.org/3.12/library/typing.html#nominal-vs-structural-subtyping): Tra cách `Protocol` mô tả cổng bằng chữ ký phương thức, không thay thế xác thực dữ liệu lúc chạy.
- [Python 3.12: sqlite3 how-to guides](https://docs.python.org/3.12/library/sqlite3.html#how-to-guides): Tra parameter binding, quản lý transaction, chế độ URI và context manager của connection.
- [SQLite: CREATE TABLE](https://www.sqlite.org/lang_createtable.html): Tra `INTEGER PRIMARY KEY`, `NOT NULL` và `CHECK` dùng trong lược đồ của adapter.
- [Python 3.12: argparse exiting methods](https://docs.python.org/3.12/library/argparse.html#exiting-methods): Tra hành vi `error()` và `exit()` khi thiết kế phản hồi lỗi cú pháp riêng cho CLI.
- [Python 3.12: sys.exit](https://docs.python.org/3.12/library/sys.html#sys.exit): Tra cách giá trị kết thúc được chuyển thành trạng thái tiến trình và vai trò của `SystemExit`.
- [Python 3.12: json.dump](https://docs.python.org/3.12/library/json.html#json.dump): Tra `ensure_ascii`, serializer và các tùy chọn định dạng để đọc hợp đồng JSON của ví dụ.
