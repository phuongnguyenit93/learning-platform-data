# Lưu dữ liệu cục bộ với giao dịch, migration và kiểm chứng dữ liệu khi mở lại ứng dụng

> **Trọng tâm bài học:** Thiết kế lớp lưu trữ SQLite cho FictionTaskLab sao cho một thao tác nghiệp vụ được lưu trọn vẹn và dữ liệu cũ còn nguyên sau migration. **Nguyên tắc cốt lõi:** Chỉ công nhận thành công sau commit; kiểm chứng bằng kết nối mới tới đúng tệp, đối chiếu cả schema lẫn từng giá trị nghiệp vụ mà không seed lại.

## Mục tiêu học tập

- Phân biệt trạng thái giao diện với dữ liệu bền vững trong tệp SQLite bằng bằng chứng đọc lại độc lập.
- Thiết kế một giao dịch gom các thay đổi cùng thao tác để hoặc lưu tất cả, hoặc hoàn tác tất cả.
- Lập lộ trình nâng schema từ phiên bản 1 lên 2, giữ nguyên ID và nội dung công việc cũ.
- Xác định kết quả dự kiến sau khi đóng và mở lại đúng tệp bằng kết nối mới, không gieo lại fixture để che khuất lỗi lưu trữ.

Một cửa sổ vẫn hiển thị công việc vừa thêm không có nghĩa là dữ liệu đã được lưu. Cửa sổ có thể chỉ đang đọc danh sách Python trong bộ nhớ. Với ứng dụng quản lý công việc desktop, phép kiểm tra có ý nghĩa là: lưu thành công, đóng kết nối, mở lại đúng tệp và đọc được đúng bản ghi, kể cả sau một lần nâng cấp cấu trúc dữ liệu.

Trong phạm vi phát triển ứng dụng Python, bài này xây dựng lớp lưu trữ cục bộ cho một ứng dụng desktop hư cấu tên **FictionTaskLab**. Trọng tâm là tích hợp cơ sở dữ liệu, ranh giới giao dịch, nâng cấp schema khi phát hành phiên bản mới và thiết kế phép kiểm chứng. Không cần máy chủ web, ORM hay dịch vụ bên ngoài để hoàn thành phần việc này.

> Toàn bộ đường dẫn, công việc và thời điểm dưới đây là fixture tổng hợp phục vụ học tập. Mã được trình bày để đọc và triển khai trong môi trường thử nghiệm do người học sở hữu; bài không thực thi mã, không mở cơ sở dữ liệu thật và không khẳng định các kết quả dự kiến đã được chạy kiểm chứng. Không thay đường dẫn fixture bằng dữ liệu cá nhân hoặc dữ liệu đang sử dụng.

## 1. Bối cảnh và hợp đồng lưu trữ

Giả định của thiết kế mẫu:

| Thành phần | Quy ước của FictionTaskLab |
|---|---|
| Môi trường mã | Python 3.12 trở lên, thư viện chuẩn `sqlite3` |
| Phạm vi dữ liệu | Một người dùng, một tệp cục bộ do ứng dụng quản lý |
| Chủ sở hữu kết nối | Một luồng xử lý lưu trữ; không dùng chung kết nối giữa các luồng |
| Schema mới nhất | `user_version = 2` |
| Thao tác mẫu | Hoàn tất một công việc cũ và thêm một công việc kế tiếp |
| Thành công | SQL đã `COMMIT`, sau đó giao diện mới hiển thị “Đã lưu” |
| Nâng cấp không hỗ trợ | Gặp schema mới hơn ứng dụng thì dừng, không hạ cấp tự động |

Luồng phụ thuộc mong muốn:

```mermaid
flowchart TD
    A["Sự kiện nút bấm"] --> B{"Đầu vào hợp lệ?"}
    B -->|Không| C["Giữ nội dung nhập và báo lỗi"]
    B -->|Có| D["Dịch vụ mở giao dịch ghi"]
    D --> E["Thực hiện SQL có tham số"]
    E --> F{"Cả hai câu ghi và commit thành công?"}
    F -->|Có| G["Đọc lại dữ liệu đã commit"]
    G --> H["Cập nhật UI và báo đã lưu"]
    F -->|Không| I["Hoàn tác nếu giao dịch còn mở"]
    I --> C
    D -->|Không lấy được quyền ghi| C
```

Không để widget tự chạy từng câu SQL và tự `commit` riêng. Nếu thao tác thứ hai thất bại sau khi thao tác thứ nhất đã được lưu, người dùng sẽ nhận một trạng thái chỉ hoàn thành một nửa.

## 2. Chọn tệp và mô hình dữ liệu

### 2.1. Đường dẫn là một phần của tính đúng đắn

Đường dẫn tương đối được tính theo thư mục làm việc của tiến trình, không nhất thiết theo nơi chứa mã nguồn. Khi mở bằng IDE, biểu tượng desktop và bản đóng gói, ba thư mục làm việc có thể khác nhau. Cùng tên `tasks.sqlite3` nhưng trỏ tới hai vị trí là một nguyên nhân điển hình của hiện tượng “mở lại thấy mất dữ liệu”.

Trong bài, dùng tên tổng hợp:

```text
<THU_MUC_FIXTURE_SO_HUU>/fiction-task-lab/desktop-006/tasks.sqlite3
```

`<THU_MUC_FIXTURE_SO_HUU>` là ký hiệu, không phải đường dẫn để sao chép nguyên vào chương trình. Khi triển khai bài thực hành, chọn một thư mục thử nghiệm riêng, xác định đường dẫn tuyệt đối một lần và truyền cùng giá trị đó cho mọi lần mở. Khi đóng gói ứng dụng thật, lớp cấu hình cần chọn thư mục dữ liệu người dùng có quyền ghi; không đặt tệp dữ liệu trong tài nguyên chỉ đọc của gói cài đặt.

Phân biệt rõ hai hành động:

- **Khởi tạo có chủ ý:** được phép tạo tệp mới trong thư mục fixture riêng.
- **Mở lại:** tệp phải tồn tại. Sai đường dẫn phải báo lỗi thay vì tạo một tệp rỗng mới.

URI SQLite với `mode=rw` hỗ trợ cách mở thứ hai. Tham số `autocommit` được thêm từ Python 3.12; bài đặt rõ giá trị, không dựa vào mặc định. Xem [tài liệu `sqlite3` của Python](https://docs.python.org/3.12/library/sqlite3.html#how-to-work-with-sqlite-uris).

### 2.2. Schema phiên bản 1 và 2

Phiên bản 1 có một bảng `tasks`:

| Cột | Ý nghĩa | Ràng buộc dự kiến |
|---|---|---|
| `id` | Định danh ổn định của công việc | Khóa chính số nguyên |
| `title` | Tiêu đề đã chuẩn hóa khoảng trắng ngoài | Không rỗng, tối đa 200 ký tự |
| `done` | Trạng thái hoàn tất | `0` hoặc `1`, không `NULL` |
| `created_at` | Thời điểm tạo | Chuỗi UTC theo quy ước của ứng dụng |
| `updated_at` | Thời điểm thay đổi gần nhất | Cùng định dạng với `created_at` |

Phiên bản 2 thêm `priority`: số nguyên `1`, `2` hoặc `3`, trong đó `1` là ưu tiên cao. Công việc cũ nhận mức `2`. Đây là quyết định nghiệp vụ của bài, không phải ý nghĩa mặc định do SQLite áp đặt.

SQLite dùng kiểu dữ liệu linh hoạt. Bài chọn `INTEGER` cho trạng thái và độ ưu tiên, `TEXT` cho thời điểm, đồng thời dùng `CHECK` và kiểm tra đầu vào thay vì tưởng rằng tên kiểu tự xác nhận toàn bộ miền dữ liệu. Tham khảo [kiểu dữ liệu SQLite](https://www.sqlite.org/datatype3.html).

Mốc giờ fixture được cố định để đối chiếu chính xác:

```text
T0 = 2030-04-08T09:00:00Z
T1 = 2030-04-08T09:30:00Z
```

Trong ứng dụng thật, thời điểm đến từ nguồn thời gian của ứng dụng. Fixture không gọi đồng hồ hiện tại để tránh kết quả khác nhau sau mỗi lượt kiểm tra.

## 3. Mở kết nối và điều khiển giao dịch rõ ràng

Các khối mã từ mục 3 đến mục 7 có thể được ghép theo thứ tự thành một lớp lưu trữ nhỏ. Chúng không có đoạn tự chạy khi nạp mô-đun. Những lời gọi ở mục thực hành chỉ là mô tả lượt kiểm chứng trên fixture.

### 3.1. Hàm mở kết nối

```python
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3

LATEST_VERSION = 2


def open_database(path: Path, *, allow_create: bool = False):
    absolute_path = path.expanduser().resolve()
    if allow_create:
        absolute_path.parent.mkdir(parents=True, exist_ok=True)

    mode = "rwc" if allow_create else "rw"
    uri = absolute_path.as_uri() + "?mode=" + mode
    conn = sqlite3.connect(
        uri,
        uri=True,
        timeout=2.0,
        autocommit=True,
    )
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        enabled = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        if enabled != 1:
            raise RuntimeError("Không bật được kiểm tra khóa ngoại")
        return conn
    except BaseException:
        conn.close()
        raise
```

Việc nối `mode` ở đây chỉ chọn giữa hai hằng do chương trình quyết định, không nối dữ liệu người dùng vào SQL. `as_uri()` xử lý biểu diễn đường dẫn; không tự ghép một URI từ tên tệp chưa được mã hóa.

`allow_create=True` có nghĩa là **cho phép** tạo nếu thiếu, không có nghĩa là mở độc quyền một tệp chắc chắn mới. Trước khi dựng fixture, phải chọn đường dẫn chưa dùng và không có tiến trình khác cùng khởi tạo. Không dùng cờ này như cách “sửa” một lần mở lại bị lỗi.

Bảng hiện tại chưa có khóa ngoại; vẫn cấu hình từ đầu để chính sách kết nối nhất quán khi bổ sung bảng sau này. Thiết lập này thuộc từng kết nối và cần thực hiện ngoài giao dịch. Xem [SQLite: `foreign_keys`](https://www.sqlite.org/pragma.html#pragma_foreign_keys).

### 3.2. Một chủ sở hữu cho mỗi giao dịch ghi

Bài chủ động chọn `autocommit=True` để sử dụng SQL `BEGIN IMMEDIATE`, `COMMIT` và `ROLLBACK` tường minh. Đây là lựa chọn của ví dụ, không phải khẳng định rằng `True` là cách mặc định được khuyến nghị cho mọi ứng dụng. Trong chế độ này, không thay `conn.execute("COMMIT")` bằng `conn.commit()`: phương thức sau không thực hiện commit giao dịch theo cách điều khiển đang chọn. Không trộn thêm `with conn:` như một ranh giới giao dịch thứ hai. Xem [Python: điều khiển giao dịch qua `autocommit`](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute).

```python
@contextmanager
def write_transaction(conn):
    if conn.in_transaction:
        raise RuntimeError("Không hỗ trợ giao dịch ghi lồng nhau")

    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
```

`BEGIN IMMEDIATE` yêu cầu quyền bắt đầu giao dịch ghi ngay từ đầu. Nếu có bên ghi khác, việc chờ hoặc thất bại xảy ra trước các thay đổi nghiệp vụ. SQLite cho phép nhiều giao dịch đọc nhưng chỉ một giao dịch ghi đồng thời; `BEGIN` không lồng nhau. Nếu cần các phần có thể hoàn tác độc lập bên trong một giao dịch lớn, phải thiết kế với savepoint, không gọi lại hàm trên. Xem [SQLite: giao dịch](https://www.sqlite.org/lang_transaction.html).

Các điểm cần đọc đúng trong mã:

- `BEGIN IMMEDIATE` nằm trước `try`: nếu chưa bắt đầu được thì không có giao dịch do hàm này mở để hoàn tác.
- `COMMIT` nằm trong `try`: nếu commit lỗi và giao dịch còn hoạt động, nhánh lỗi sẽ hoàn tác.
- Kiểm tra `in_transaction` tránh gửi `ROLLBACK` khi SQLite đã tự kết thúc giao dịch do lỗi.
- Bắt `BaseException` chỉ để dọn trạng thái rồi ném tiếp, không biến lỗi hoặc tín hiệu ngắt thành thành công.
- Nếu chính rollback lỗi, tầng sở hữu phải đóng và loại bỏ kết nối. Không tiếp tục dùng nó để báo lưu thành công.

Giữ giao dịch ngắn. Không chờ người dùng xác nhận, mở hộp thoại hay gọi mạng khi đang giữ giao dịch ghi. Đối với UI cần luôn phản hồi, đưa cả việc mở kết nối và SQL vào một luồng lưu trữ chuyên trách, rồi trả kết quả về luồng giao diện; không đưa kết nối tạo ở luồng UI sang luồng khác.

## 4. Migration có thứ tự và không làm mất dữ liệu cũ

### 4.1. Số phiên bản thuộc về ứng dụng

`PRAGMA user_version` là một số nguyên để ứng dụng tự quản lý. SQLite không tự chạy migration từ giá trị này. Không dùng `schema_version` thay thế: đó là thông tin schema do SQLite quản lý. Xem [SQLite: `user_version`](https://www.sqlite.org/pragma.html#pragma_user_version).

Lộ trình của bài:

```text
0, không có đối tượng ứng dụng
    -- tạo bảng --> 1
    -- thêm priority và chỉ mục --> 2

1 có công việc cũ
    -- giữ nguyên bản ghi, thêm priority=2 --> 2

2 -- không thay đổi dữ liệu --> 2

lớn hơn 2 -- từ chối mở bằng phiên bản ứng dụng này
```

Số `0` không đủ chứng minh đây là tệp trống. Một tệp có bảng nhưng quên gán phiên bản cần được điều tra hoặc xử lý bằng đường nâng cấp riêng, không được âm thầm coi là tệp mới.

### 4.2. Các bước migration cố định

```python
def read_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def require_blank_database(conn):
    objects = conn.execute(
        "SELECT name FROM sqlite_master "
        "WHERE name NOT GLOB 'sqlite_*'"
    ).fetchall()
    if objects:
        raise RuntimeError("Phiên bản 0 nhưng cơ sở dữ liệu không trống")


def migrate_0_to_1(conn):
    conn.execute("""
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL
                CHECK (length(trim(title)) BETWEEN 1 AND 200),
            done INTEGER NOT NULL DEFAULT 0
                CHECK (typeof(done) = 'integer' AND done IN (0, 1)),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("PRAGMA user_version = 1")


def migrate_1_to_2(conn):
    conn.execute("""
        ALTER TABLE tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 2
            CHECK (typeof(priority) = 'integer' AND priority BETWEEN 1 AND 3)
    """)
    conn.execute("""
        CREATE INDEX tasks_done_priority_id_idx
        ON tasks(done, priority, id)
    """)
    conn.execute("PRAGMA user_version = 2")


MIGRATIONS = {
    0: migrate_0_to_1,
    1: migrate_1_to_2,
}


def migrate(conn):
    with write_transaction(conn):
        version = read_version(conn)
        if version < 0 or version > LATEST_VERSION:
            raise RuntimeError("Phiên bản dữ liệu không được hỗ trợ")
        if version == 0:
            require_blank_database(conn)

        while version < LATEST_VERSION:
            step = MIGRATIONS[version]
            step(conn)
            next_version = read_version(conn)
            if next_version != version + 1:
                raise RuntimeError("Migration không tăng đúng một phiên bản")
            version = next_version
```

Các hàm `migrate_...` là bước nội bộ, chỉ được gọi khi đã có giao dịch do `migrate` hoặc bộ dựng fixture quản lý. Chúng không tự commit. Việc sửa schema, tạo chỉ mục và ghi số phiên bản cùng nằm trong một giao dịch. Với tệp trống, cả chuỗi `0 -> 1 -> 2` là một đơn vị; với tệp cũ, `1 -> 2` là một đơn vị.

Không dùng `CREATE TABLE IF NOT EXISTS` để giả vờ rằng schema đã đúng, không bắt lỗi “duplicate column” rồi tiếp tục. Hai cách ấy dễ che khuất việc số phiên bản không khớp cấu trúc thực tế. Cũng không đưa `executescript()` vào giữa cơ chế giao dịch này; mỗi câu DDL đã được gửi riêng, dễ nhìn rõ thứ tự và nơi hoàn tác.

Cột `priority` có `NOT NULL` cùng mặc định hằng `2`, phù hợp với dữ liệu cũ. Khi đọc các dòng cũ sau migration, kết quả cần là `2`; không nên mô tả thao tác này như một vòng `UPDATE` chắc chắn đã viết lại từng bản ghi trên đĩa. Các giới hạn của việc thêm cột được nêu trong [SQLite: `ALTER TABLE ADD COLUMN`](https://www.sqlite.org/lang_altertable.html#alter_table_add_column).

Nếu một thay đổi sau này yêu cầu biến đổi phức tạp, thiết kế migration riêng: tạo cấu trúc đích, chuyển dữ liệu với ánh xạ tường minh, kiểm tra và xử lý đầy đủ chỉ mục, trigger, view, khóa ngoại liên quan. Không áp dụng ví dụ thêm một cột này như công thức đủ cho mọi thay đổi schema. Không sửa migration đã phát hành để đổi ý nghĩa dữ liệu trên các máy khác nhau; thêm bước phiên bản mới.

### 4.3. Migration không phải phục hồi bản sao lưu

Rollback giúp hoàn tác một migration chưa commit. Sau khi migration đã commit, một bản phát hành cũ không tự nhiên hiểu schema mới. Vì thế quy trình phát hành còn cần bản sao lưu độc lập và chính sách phục hồi.

Với dữ liệu quan trọng, tạo bản sao lưu nhất quán trước nâng cấp bằng cơ chế backup của SQLite, lưu riêng và kiểm tra mở được. Không coi việc chép ngẫu nhiên một tệp đang được ghi là bản sao lưu đã được xác minh. Tham khảo [SQLite Online Backup API](https://www.sqlite.org/backup.html). Bài chỉ thiết kế quy trình này, không tạo hay khôi phục bản sao của cơ sở dữ liệu thật.

## 5. SQL có tham số và giao dịch nghiệp vụ

### 5.1. Kiểm tra đầu vào tại ranh giới ứng dụng

```python
def validate_title(value):
    if not isinstance(value, str):
        raise ValueError("Tiêu đề phải là chuỗi")
    clean = value.strip()
    if not 1 <= len(clean) <= 200 or "\x00" in clean:
        raise ValueError("Tiêu đề phải có 1–200 ký tự và không chứa NUL")
    return clean


def validate_priority(value):
    if type(value) is not int or value not in (1, 2, 3):
        raise ValueError("Ưu tiên phải là số nguyên 1, 2 hoặc 3")
    return value


def validate_utc_stamp(value):
    if not isinstance(value, str):
        raise ValueError("Thời điểm phải là chuỗi UTC")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValueError("Sai định dạng thời điểm UTC") from exc
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise ValueError("Thời điểm chưa ở dạng chuẩn")
    return value
```

Đây là quy ước thời gian của ứng dụng, không phải bộ chuyển đổi ngày giờ tự động của SQLite. Mã trên kiểm tra hình thức và ngày giờ hợp lệ, không kiểm tra đồng hồ máy, múi giờ người dùng hay thứ tự thời gian giữa hai sự kiện. Trong nghiệp vụ phức tạp hơn, các điều kiện ấy cần được bổ sung rõ ràng.

Kiểm tra ở Python giúp báo lỗi thân thiện; ràng buộc trong bảng là hàng rào thêm cho các đường ghi khác. Chúng không hoàn toàn tương đương: `str.strip()` xử lý nhiều khoảng trắng hơn `trim(title)` mặc định của SQLite. Vì vậy đường ghi chính thức vẫn phải đi qua kiểm tra đầu vào.

### 5.2. Hoàn tất việc cũ và tạo việc kế tiếp

```python
class TaskNotFoundError(Exception):
    pass


def finish_and_add(conn, task_id, new_title, priority, now):
    if type(task_id) is not int or task_id <= 0:
        raise ValueError("ID công việc không hợp lệ")
    clean_title = validate_title(new_title)
    clean_priority = validate_priority(priority)
    clean_now = validate_utc_stamp(now)

    with write_transaction(conn):
        changed = conn.execute(
            "UPDATE tasks SET done = 1, updated_at = ? WHERE id = ?",
            (clean_now, task_id),
        )
        if changed.rowcount != 1:
            raise TaskNotFoundError("Không tìm thấy công việc cần hoàn tất")

        inserted = conn.execute(
            "INSERT INTO tasks "
            "(title, done, created_at, updated_at, priority) "
            "VALUES (?, ?, ?, ?, ?)",
            (clean_title, 0, clean_now, clean_now, clean_priority),
        )
        new_id = inserted.lastrowid

    return new_id
```

Cả hai thay đổi dùng cùng kết nối và cùng giao dịch. `return` nằm sau khi thoát khỏi `with`, nên hàm không trả kết quả thành công trước commit. Đầu vào hợp lệ nhưng ID không tồn tại là lỗi nghiệp vụ, cũng cần làm giao dịch thất bại.

`?` đại diện cho **giá trị**, không đại diện cho tên bảng, tên cột hay chiều sắp xếp. Mọi tiêu đề, ID và thời điểm đi qua bộ tham số. Không thay bằng f-string, `%` hoặc nối chuỗi vào câu SQL. Tiêu đề chứa dấu nháy vẫn là dữ liệu bình thường. Xem [Python: cách dùng placeholder](https://docs.python.org/3.12/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries).

Nếu giao diện cho chọn thứ tự, ánh xạ lựa chọn sang vài câu SQL cố định do chương trình sở hữu. Không đưa nguyên chuỗi nhập của người dùng vào `ORDER BY`.

Hàm mẫu không bảo đảm gọi lặp là không sinh thêm việc. Nếu UI gửi cùng yêu cầu hai lần, có thể tạo hai công việc kế tiếp. Khóa nút khi đang lưu giúp tránh nhấp đôi; nếu cần khả năng thử lại an toàn sau trạng thái kết quả không rõ, thiết kế mã thao tác duy nhất và ràng buộc chống lặp riêng. Đừng tự động lặp toàn bộ giao dịch chỉ vì chưa nhận được phản hồi từ UI.

## 6. Đọc dữ liệu từ tệp, không đọc từ danh sách đang hiển thị

```python
def read_tasks(conn):
    rows = conn.execute(
        "SELECT id, title, done, created_at, updated_at, priority "
        "FROM tasks ORDER BY id"
    ).fetchall()
    return [dict(row) for row in rows]


def inspect_state(conn):
    if conn.in_transaction:
        raise RuntimeError("Cần kết nối không có giao dịch đang mở")

    conn.execute("BEGIN")
    try:
        version = read_version(conn)
        quick = [
            row[0] for row in conn.execute("PRAGMA quick_check").fetchall()
        ]
        foreign_key_errors = [
            tuple(row)
            for row in conn.execute("PRAGMA foreign_key_check").fetchall()
        ]
        columns = [
            row[1] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()
        ]
        index_names = {
            row[1] for row in conn.execute("PRAGMA index_list(tasks)").fetchall()
        }
        tasks = read_tasks(conn)
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise

    return {
        "version": version,
        "quick_check": quick,
        "foreign_key_errors": foreign_key_errors,
        "columns": columns,
        "index_names": index_names,
        "tasks": tasks,
    }
```

`inspect_state` dành cho schema 2, sau khi đã nâng cấp. Giao dịch đọc gom các truy vấn thành một ảnh chụp nhất quán. `ORDER BY id` làm thứ tự so sánh xác định; không dựa vào thứ tự SQLite tình cờ trả về.

Phải phân biệt ba lớp bằng chứng:

1. **Cấu trúc:** phiên bản, danh sách cột, chỉ mục dự kiến.
2. **Tính toàn vẹn cơ sở dữ liệu:** `quick_check`, kiểm tra khóa ngoại khi có quan hệ.
3. **Đúng dữ liệu nghiệp vụ:** từng ID, tiêu đề, trạng thái, độ ưu tiên và thời điểm khớp giá trị dự kiến.

`quick_check` không xác nhận nội dung nghiệp vụ, cũng bỏ qua một số kiểm tra tính nhất quán chỉ mục và `UNIQUE`; cần kiểm tra sâu hơn thì dùng `integrity_check` theo chính sách bảo trì. Kiểm tra khóa ngoại là phép kiểm tra riêng. Xem [SQLite: `quick_check`](https://www.sqlite.org/pragma.html#pragma_quick_check) và [SQLite: `integrity_check`](https://www.sqlite.org/pragma.html#pragma_integrity_check).

Một `COUNT(*) = 3` không chứng minh ba dòng đúng. Ba dòng có ID khác hoặc dòng cũ bị sửa sai vẫn có thể vượt phép đếm đó.

## 7. Sản phẩm mẫu: nâng cấp, lưu và mở lại

### 7.1. Đề bài và dữ kiện đầy đủ

Chỉ dùng một tệp fixture riêng chưa tồn tại, không có tiến trình khác truy cập. Không chạy toàn bộ kịch bản nhiều lần trên cùng tệp rồi diễn giải số bản ghi tăng lên như lỗi migration.

Hai công việc ban đầu ở schema 1:

| `id` | `title` | `done` | `created_at` | `updated_at` |
|---|---|---:|---|---|
| 101 | Soạn mục tiêu tuần | 0 | T0 | T0 |
| 102 | Dọn bảng ghi chú | 1 | T0 | T0 |

Yêu cầu:

1. Dựng fixture schema 1 với đúng hai dòng trên, commit rồi đóng.
2. Mở lại bằng chế độ không tạo tệp, nâng lên schema 2.
3. Xác nhận hai dòng vẫn còn và cùng có `priority=2`.
4. Tại T1, hoàn tất việc `101` và thêm việc `Sửa nhãn 'Tuần 2'`, ưu tiên `1`.
5. Đóng kết nối. Mở một kết nối mới tới cùng đường dẫn, không chạy seed và không migration trước khi thu bằng chứng.
6. So sánh toàn bộ ba dòng, phiên bản, cột và chỉ mục. Sau đó mới thử gọi migration lần nữa để kiểm tra tính lặp an toàn.

### 7.2. Bộ dựng fixture tách khỏi khởi động ứng dụng

```python
T0 = "2030-04-08T09:00:00Z"
T1 = "2030-04-08T09:30:00Z"


def seed_v1_fixture(conn):
    with write_transaction(conn):
        if read_version(conn) != 0:
            raise RuntimeError("Fixture phải bắt đầu từ phiên bản 0")
        require_blank_database(conn)
        migrate_0_to_1(conn)
        conn.executemany(
            "INSERT INTO tasks "
            "(id, title, done, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (101, "Soạn mục tiêu tuần", 0, T0, T0),
                (102, "Dọn bảng ghi chú", 1, T0, T0),
            ],
        )
```

Chỉ bộ dựng fixture gọi `seed_v1_fixture`. Ứng dụng bình thường không chèn các công việc mẫu khi mở. Hàm cố tình thất bại nếu bị gọi lại trên tệp đã có phiên bản.

Trình tự lời gọi dưới đây là mã mô tả, không có đường dẫn thực và không được thực thi trong bài. `fixture_path` phải được người học xác định là một đối tượng `Path` tuyệt đối trỏ tới tệp thử nghiệm riêng như mô tả ở mục 2.

```python
# Lượt A: chỉ dựng fixture mới có chủ ý.
conn = open_database(fixture_path, allow_create=True)
try:
    seed_v1_fixture(conn)
finally:
    conn.close()

# Lượt B: mở tệp cũ, nâng cấp và lưu một thao tác nghiệp vụ.
conn = open_database(fixture_path)
try:
    migrate(conn)
    after_upgrade = inspect_state(conn)
    new_id = finish_and_add(conn, 101, "Sửa nhãn 'Tuần 2'", 1, T1)
finally:
    conn.close()

# Lượt C: kết nối hoàn toàn mới; không seed, không sửa dữ liệu.
conn = open_database(fixture_path)
try:
    after_reopen = inspect_state(conn)
    migrate(conn)
    after_second_migration = inspect_state(conn)
finally:
    conn.close()
```

Để chứng minh hành vi ở mức tiến trình, lượt C còn cần được lặp bằng một lần khởi động ứng dụng mới, không chỉ tái tạo đối tượng kết nối trong cùng tiến trình. Giao diện phải đọc từ lớp lưu trữ, không tái dùng danh sách trong phiên trước.

### 7.3. Tự đối chiếu kết quả dự kiến

Sau `migrate` ở lượt B, hai dòng cũ phải giữ nguyên mọi trường và thêm `priority=2`. Sau `finish_and_add`, ID mới dự kiến là `103` **chỉ vì fixture này** dùng hai ID `101`, `102` và chưa có thao tác chèn/xóa khác. Ứng dụng thật phải dùng `lastrowid`, không tính `MAX(id) + 1` và không hứa ID luôn liên tiếp.

Sau mở lại ở lượt C:

| `id` | `title` | `done` | `priority` | `created_at` | `updated_at` |
|---|---|---:|---:|---|---|
| 101 | Soạn mục tiêu tuần | 1 | 2 | T0 | T1 |
| 102 | Dọn bảng ghi chú | 1 | 2 | T0 | T0 |
| 103 | Sửa nhãn 'Tuần 2' | 0 | 1 | T1 | T1 |

Biểu diễn chuẩn để đối chiếu bằng mã:

```python
expected_tasks = [
    {
        "id": 101, "title": "Soạn mục tiêu tuần", "done": 1,
        "created_at": T0, "updated_at": T1, "priority": 2,
    },
    {
        "id": 102, "title": "Dọn bảng ghi chú", "done": 1,
        "created_at": T0, "updated_at": T0, "priority": 2,
    },
    {
        "id": 103, "title": "Sửa nhãn 'Tuần 2'", "done": 0,
        "created_at": T1, "updated_at": T1, "priority": 1,
    },
]

assert new_id == 103
assert after_reopen["version"] == 2
assert after_reopen["quick_check"] == ["ok"]
assert after_reopen["foreign_key_errors"] == []
assert after_reopen["columns"] == [
    "id", "title", "done", "created_at", "updated_at", "priority"
]
assert "tasks_done_priority_id_idx" in after_reopen["index_names"]
assert after_reopen["tasks"] == expected_tasks
assert after_second_migration == after_reopen
```

Các `assert` là tiêu chí dự kiến cho bộ kiểm tra học tập, không thay thế việc xử lý lỗi trong chương trình phát hành. Ứng dụng cần lỗi tường minh và thông báo phù hợp; không dựa vào `assert` cho điều kiện an toàn nghiệp vụ.

`after_upgrade` cũng cần được so với dữ liệu phiên bản 1 cộng `priority=2`. Chỉ kiểm tra kết quả cuối có thể bỏ sót việc migration đã sửa nhầm dữ liệu rồi thao tác nghiệp vụ tiếp theo tình cờ che lỗi ấy.

### 7.4. Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm mẫu là lớp lưu trữ ghép từ các hàm mục 3–6, bộ dựng fixture mục 7.2 và bảng đầu ra cùng tiêu chí đối chiếu mục 7.3. Đây là mô tả đầu-cuối từ schema 1 đến lần mở lại schema 2; toàn bộ kết quả vẫn là **dự kiến**, không phải biên bản đã thực thi.

- **Tách seed khỏi khởi động:** Lượt A tạo dữ kiện một lần, còn lượt C chỉ đọc trước khi gọi migration lặp. Nhờ đó dữ liệu được nhìn thấy ở C không thể được giải thích bằng việc vừa gieo lại mẫu.
- **Một giao dịch cho một ý định:** Việc hoàn tất `101` và tạo `103` phải cùng thành công. `lastrowid` lấy định danh do cơ sở dữ liệu cấp, còn UI chỉ nhận thành công sau commit.
- **Đo tại hai ranh giới:** `after_upgrade` kiểm tra migration không làm đổi dữ liệu cũ; `after_reopen` kiểm tra dữ liệu nghiệp vụ thật sự còn sau đóng kết nối. Kiểm tra thêm schema, chỉ mục và toàn bộ giá trị tránh kết luận sai từ riêng số dòng.

**Ngoại lệ nghiệp vụ:** Nếu thay ID đầu vào bằng `999` trên fixture hai dòng ban đầu đã nâng cấp, `UPDATE` không tìm được dòng và `TaskNotFoundError` phải thoát khỏi giao dịch. Kết quả dự kiến là vẫn chỉ hai dòng `101`, `102`, đều có `priority=2`, nội dung và thời điểm như trước thao tác; không có việc kế tiếp và UI không báo “Đã lưu”. Nhánh lỗi sau khi một câu ghi đã thành công được phân tích riêng ở mục 8 để không nhầm lỗi ID với bằng chứng rollback giữa chừng.

## 8. Kiểm chứng đường thất bại

### 8.1. Giao dịch ghi không được thành công một nửa

Trên bản fixture đã đạt kết quả mục 7, giả lập một câu ghi thứ hai vi phạm ràng buộc bằng đoạn mô tả sau. Không gọi qua `validate_title`, vì mục đích lần này là để lỗi xuất hiện **bên trong** giao dịch tại cơ sở dữ liệu:

```python
# conn là kết nối fixture schema 2, không có giao dịch đang mở.
try:
    with write_transaction(conn):
        conn.execute(
            "UPDATE tasks SET done = 0, updated_at = ? WHERE id = ?",
            (T0, 101),
        )
        conn.execute(
            "INSERT INTO tasks "
            "(title, done, created_at, updated_at, priority) "
            "VALUES (?, ?, ?, ?, ?)",
            ("   ", 0, T1, T1, 1),
        )
except sqlite3.IntegrityError:
    # Đường lỗi dự kiến của fixture; không thông báo đã lưu.
    pass
else:
    raise AssertionError("Đáng lẽ tiêu đề chỉ có dấu cách phải bị từ chối")
```

Sau lỗi, đóng và mở lại tệp rồi so với `expected_tasks`: việc `101` vẫn phải có `done=1`, `updated_at=T1`; không có dòng thứ tư. Chỉ thấy `IntegrityError` chưa chứng minh rollback đúng. Cũng đừng chỉ dùng đầu vào sai bị Python chặn trước `BEGIN` để kết luận đã kiểm thử khả năng hoàn tác trong cơ sở dữ liệu.

### 8.2. Migration thất bại phải giữ cả schema lẫn phiên bản cũ

Dùng một fixture schema 1 độc lập, không trộn với tệp đã nâng cấp của mục 7. Về mặt kịch bản, mở giao dịch ghi, gọi bước `migrate_1_to_2`, rồi cố tình phát sinh một lỗi giả lập trước khi thoát khỏi giao dịch. Ngoại lệ phải truyền ra khỏi `with` để kích hoạt rollback.

Bằng chứng cần thu sau khi đóng và mở lại fixture độc lập ấy:

- `PRAGMA user_version` vẫn là `1`.
- `PRAGMA table_info(tasks)` chưa có cột `priority`.
- Chỉ mục `tasks_done_priority_id_idx` chưa tồn tại.
- Hai dòng phiên bản 1 vẫn đúng ID, tiêu đề, trạng thái và thời điểm.

Không gọi `inspect_state` schema 2 cho phép đối chiếu này, vì truy vấn của nó yêu cầu cột `priority`. Dùng truy vấn cột phiên bản 1 tường minh. Sau khi chứng minh rollback, bỏ lỗi giả lập và thiết kế lượt nâng cấp bình thường để thu kết quả schema 2.

Cơ chế commit nguyên tử của SQLite dựa trên giao thức lưu trữ và các giả định về hệ thống tệp, thiết bị. Một bài kiểm tra ngoại lệ Python không chứng minh mọi tình huống mất điện hoặc lỗi phần cứng. Xem [SQLite: atomic commit](https://www.sqlite.org/atomiccommit.html).

### 8.3. Ma trận tình huống cần phân biệt

| Tình huống trên fixture độc lập | Kết quả cần có | Điều không được làm |
|---|---|---|
| Tệp mới, phiên bản 0, không có bảng | Nâng tuần tự lên 2, danh sách rỗng | Tự seed dữ liệu mẫu lúc khởi động |
| Tệp phiên bản 1 có hai công việc | Lên 2, giữ nguyên dữ liệu cũ, thêm ưu tiên 2 | Xóa bảng rồi tạo lại để đạt schema |
| Gọi migration trên phiên bản 2 | Không thay đổi dữ liệu hay nhân bản bản ghi | Chạy lại bước thêm cột |
| Phiên bản cao hơn 2 | Dừng và thông báo cần ứng dụng tương thích | Gán lại `user_version=2` |
| Phiên bản 0 nhưng đã có bảng | Báo mâu thuẫn metadata/cấu trúc | Coi là tệp mới và ghi đè |
| Mở lại với đường dẫn thiếu tệp | Báo lỗi mở tệp | Tự tạo tệp rỗng rồi báo mất dữ liệu |
| Tệp không phải SQLite hoặc kiểm tra lỗi | Dừng, giữ nguyên nguồn để xử lý | Tự xóa và tạo mới |
| Bên khác giữ quyền ghi quá thời gian chờ | Báo chưa lưu, cho người dùng thử lại có kiểm soát | Lặp vô hạn hoặc báo thành công |

Các fixture này là các ca độc lập. Không cộng dồn số bản ghi hoặc phiên bản của chúng vào kết quả ba dòng của mục 7.

## 9. Tích hợp vào vòng đời ứng dụng desktop

### Khởi động

1. Xác định đường dẫn dữ liệu trước khi tải danh sách công việc.
2. Mở kết nối trong đúng luồng sở hữu. Chỉ cho tạo mới ở đường khởi tạo được thiết kế rõ ràng.
3. Nếu là tệp cũ cần nâng cấp, thực hiện chính sách sao lưu và migration trước khi cho phép sửa dữ liệu.
4. Nếu migration hoặc kiểm tra bắt buộc thất bại, không tiếp tục hiển thị một danh sách rỗng như thể đây là ứng dụng mới.
5. Đọc dữ liệu đã lưu rồi mới dựng trạng thái UI.

### Khi lưu

- Kiểm tra đầu vào trước khi mở giao dịch.
- Trong lúc tác vụ đang chờ, vô hiệu hóa thao tác gửi trùng hoặc hiển thị trạng thái đang lưu.
- Chỉ báo “Đã lưu” sau khi giao dịch commit thành công.
- Khi lỗi, giữ nội dung người dùng đang nhập để họ có thể sửa hoặc thử lại; đừng xóa biểu mẫu rồi chỉ hiện thông báo lỗi.
- Sau thành công, đọc lại dữ liệu chuẩn từ lớp lưu trữ thay vì tự dự đoán toàn bộ trạng thái bằng phép sửa danh sách UI.

### Khi đóng

Ngừng nhận tác vụ mới, xử lý rõ tác vụ đang lưu, đóng kết nối trong luồng sở hữu rồi mới kết thúc ứng dụng. Không coi `close()` là hành động thay cho commit còn thiếu. Không chờ đến lúc đóng ứng dụng mới lưu mọi thay đổi quan trọng.

Bài không bật WAL. Nếu bổ sung WAL để cải thiện phối hợp đọc/ghi, phải xem xét vòng đời các tệp phụ và quy trình backup; không chỉ sao chép riêng tệp chính khi kết nối vẫn hoạt động. WAL cũng không biến SQLite thành hệ thống nhiều bên ghi đồng thời. Tham khảo [SQLite: Write-Ahead Logging](https://www.sqlite.org/wal.html).

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mở lại thấy danh sách rỗng rồi tự tạo dữ liệu mới | Đường dẫn tương đối hoặc chế độ tạo tệp ngầm đã mở nhầm một tệp khác | Chọn một đường dẫn tuyệt đối; lần mở lại dùng `allow_create=False` với `mode=rw`, thiếu tệp thì báo lỗi |
| Dùng `conn.commit()` trong khi mẫu chọn `autocommit=True` và SQL `BEGIN` | Trộn hai cách điều khiển khiến lời gọi phương thức không commit giao dịch tường minh như dự định | Giữ cặp SQL `BEGIN IMMEDIATE` và SQL `COMMIT` trong `write_transaction`; chỉ báo thành công khi thoát khỏi khối này |
| Việc cũ đổi trạng thái nhưng việc kế tiếp không có | Hai câu ghi bị commit riêng hoặc lỗi bị nuốt bên trong khối giao dịch | Đặt cả `UPDATE` và `INSERT` trong cùng `write_transaction`; để ngoại lệ thoát ra, rồi đối chiếu trạng thái trước và sau lỗi |
| Tiêu đề có dấu nháy gây lỗi cú pháp | Nối tiêu đề vào chuỗi SQL thay vì coi nó là dữ liệu | Giữ SQL cố định với `?`, truyền tiêu đề bằng tuple tham số; tên cột hoặc thứ tự sắp xếp lấy từ lựa chọn cố định do ứng dụng sở hữu |
| Phiên bản báo 2 nhưng thiếu cột `priority` | Sửa `user_version` tách khỏi DDL hoặc bắt lỗi migration rồi tiếp tục | Thay schema, chỉ mục và phiên bản trong cùng giao dịch; nếu thất bại, dừng và đối chiếu lại schema 1, không gán phiên bản để che lỗi |
| Mở lại luôn thấy đúng hai công việc mẫu dù lần lưu thất bại | Seed chạy mỗi lần mở và tái tạo dữ liệu đã mất | Chỉ seed trong bộ dựng fixture riêng; kết nối kiểm chứng phải đọc trước mọi thao tác seed hoặc migration |
| Báo nghiệm thu chỉ từ `quick_check=ok` hoặc đúng ba dòng | Tính toàn vẹn cấu trúc và số lượng không xác nhận đúng nội dung nghiệp vụ | Đối chiếu danh sách sắp theo ID, đủ sáu trường của từng dòng, phiên bản, cột và chỉ mục; ghi rõ kết quả dự kiến hay quan sát thực tế |

## Bài thực hành

Các bài sau độc lập, chỉ yêu cầu **phân tích tĩnh trên giấy hoặc văn bản**: không chạy Python, SQL, UI hay bộ kiểm thử, không tạo hoặc mở tệp cơ sở dữ liệu. Mỗi bài dùng fixture tổng hợp riêng, không cộng dồn dữ liệu với sản phẩm mẫu. Dùng chung ký hiệu `T0 = 2030-04-08T09:00:00Z`, `T1 = 2030-04-08T09:30:00Z`.

### Bài 1. Lập bảng sau migration

Đầu vào là schema 1, `user_version=1`, chưa có cột `priority` hay chỉ mục `tasks_done_priority_id_idx`. Hai dòng theo thứ tự `(id, title, done, created_at, updated_at)` là `(201, "Chuẩn bị thẻ mẫu", 0, T0, T0)` và `(202, "Sắp xếp cột", 1, T0, T0)`.

Yêu cầu đầu ra: mô tả bước migration được chọn; lập bảng đầy đủ sáu trường sau nâng cấp thành công; nêu phiên bản và chỉ mục cần có. Chỉ ra những trường không được thay đổi và lý do không seed thêm công việc.

### Bài 2. Phân loại đầu vào tại ranh giới giao dịch

Mỗi ca bắt đầu lại từ cùng một fixture schema 2 chỉ có dòng `(301, "Ghi nhãn hộp", 0, T0, T0, 2)` theo thứ tự `(id, title, done, created_at, updated_at, priority)`. Đầu vào `task_id=301`, `now=T1`; ba ca độc lập của `finish_and_add` là:

| Ca | `new_title` | `priority` |
|---|---|---|
| A | Chuỗi ba dấu cách | `1` |
| B | `Đổi nhãn hộp` | Giá trị Python `True` |
| C | `  Đổi nhãn 'Kệ A'  ` | `1` |

Yêu cầu đầu ra: bảng A–C ghi chấp nhận hay từ chối, nơi phát hiện lỗi, có mở giao dịch hay không và trạng thái dữ liệu dự kiến. Với C, nêu tiêu đề sau chuẩn hóa và cách truyền vào SQL; không viết SQL bằng phép nối chuỗi. Giả định không có lỗi lưu trữ và không có bên ghi khác.

### Bài 3. Thiết kế bằng chứng rollback migration

Fixture độc lập ở schema 1 có hai dòng `(401, "Phân nhóm thẻ", 0, T0, T0)` và `(402, "Đổi màu nhãn", 1, T0, T0)`, thứ tự trường như bài 1. Một kịch bản giả lập gọi `migrate_1_to_2` bên trong `write_transaction`, rồi phát sinh ngoại lệ trước commit; ngoại lệ thoát khỏi khối giao dịch và rollback thành công.

Yêu cầu đầu ra: bản mô tả trạng thái dự kiến sau đóng/mở lại gồm phiên bản, cột, chỉ mục và hai dòng dữ liệu. Nêu bộ trường cần đọc, vì sao không dùng `inspect_state` schema 2, và bằng chứng nào phân biệt rollback thực sự với việc chỉ thấy thông báo lỗi.

### Bài 4. Nghiệm thu hai bản chụp mở lại

Fixture schema 2 có kết quả nghiệp vụ dự kiến theo thứ tự `(id, title, done, created_at, updated_at, priority)`:

| ID | Tiêu đề | `done` | `created_at` | `updated_at` | `priority` |
|---|---|---:|---|---|---:|
| 501 | Lập lịch mẫu | 1 | T0 | T1 | 2 |
| 502 | Dán nhãn 'B' | 0 | T1 | T1 | 1 |

Hai bản chụp tổng hợp A và B đều khai báo cùng đường dẫn fixture, phiên bản `2`, đủ sáu cột đúng thứ tự của `read_tasks`, có chỉ mục `tasks_done_priority_id_idx`, `quick_check=["ok"]`, không lỗi khóa ngoại và có đúng hai dòng. A khớp toàn bộ bảng trên; B chỉ khác `updated_at` của `501` là `T0`. Chưa bản nào có thông tin về cách mở kết nối hoặc seed.

Yêu cầu đầu ra: đánh giá riêng tính khớp giá trị của A và B; nêu bằng chứng quy trình còn thiếu trước khi kết luận lưu bền vững. Lập kế hoạch nghiệm thu tĩnh cho một lần mở tiến trình mới, một lần migration lặp và trường hợp sai đường dẫn thiếu tệp; ghi kết quả dự kiến, không ghi là đã chạy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Chọn bước `1 -> 2`; thêm `priority` mặc định `2`, tạo `tasks_done_priority_id_idx` và đặt phiên bản `2` trong cùng giao dịch. Bảng dự kiến theo thứ tự sáu trường của `read_tasks` là `(201, "Chuẩn bị thẻ mẫu", 0, T0, T0, 2)` và `(202, "Sắp xếp cột", 1, T0, T0, 2)`. Năm trường cũ giữ nguyên vì migration chỉ bổ sung thông tin ưu tiên; không seed vì đó là dữ liệu người dùng giả lập đã tồn tại, không phải một tệp trống cần dựng mẫu.

2. **Bài 2:**

   | Ca | Kết luận và nơi xử lý | Giao dịch và dữ liệu dự kiến |
   |---|---|---|
   | A | Từ chối ở `validate_title` vì sau `strip()` tiêu đề rỗng | Không mở giao dịch; dòng `301` giữ nguyên |
   | B | Từ chối ở `validate_priority` vì `type(True) is not int` | Không mở giao dịch; dòng `301` giữ nguyên dù tiêu đề hợp lệ |
   | C | Chấp nhận, tiêu đề chuẩn hóa là `Đổi nhãn 'Kệ A'` | Một giao dịch cập nhật `301` thành `done=1`, `updated_at=T1`, giữ các trường khác; thêm dòng `302`, tiêu đề đã chuẩn hóa, `done=0`, hai thời điểm `T1`, `priority=1` |

   Ở C, tiêu đề đi trong tuple `(clean_title, 0, clean_now, clean_now, clean_priority)` ứng với các placeholder của `INSERT`, nên dấu nháy là dữ liệu, không cần tự chèn ký tự thoát. ID `302` chỉ là dự kiến cho fixture một dòng `301` chưa có lịch sử chèn/xóa khác; ứng dụng nhận ID bằng `lastrowid`.

3. **Bài 3:** Dự kiến phiên bản vẫn `1`; các cột chỉ gồm `id`, `title`, `done`, `created_at`, `updated_at`; không có `priority` và không có `tasks_done_priority_id_idx`. Hai dòng vẫn là `(401, "Phân nhóm thẻ", 0, T0, T0)` và `(402, "Đổi màu nhãn", 1, T0, T0)`. Kế hoạch đọc phải chọn tường minh năm trường này, sắp theo ID, cùng phiên bản và cấu trúc. Không dùng `inspect_state` vì nó chọn cột `priority` chưa tồn tại. Đối chiếu từ kết nối mới sau khi ngoại lệ đã thoát mới mô tả được bằng chứng dữ liệu và DDL đều hoàn tác; thông báo lỗi đơn lẻ không chứng minh điều đó.

4. **Bài 4:** A khớp giá trị dự kiến; B không đạt vì `501.updated_at=T0` thay vì `T1`, dù các kiểm tra cấu trúc và số dòng đều đạt. A chưa đủ chứng minh quy trình mở lại: cần ghi nhận commit đã thành công, kết nối trước đã đóng, tiến trình mới dùng đúng đường dẫn với chế độ không tạo tệp và đọc trước seed/migration. Kế hoạch yêu cầu bản chụp đầu tiên khớp A, migration trên phiên bản 2 cho bản chụp không đổi, đường dẫn thiếu tệp phải báo lỗi chứ không dựng tệp mới. Những dòng này là tiêu chí dự kiến; không đánh dấu đã quan sát khi chưa thực thi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao danh sách trên UI vẫn đúng chưa chứng minh dữ liệu đã được ghi xuống tệp?
2. Nếu bỏ ranh giới giao dịch trong `finish_and_add`, trạng thái nào có thể xuất hiện khi câu `INSERT` thất bại?
3. Vì sao số phiên bản phải thay đổi cùng giao dịch với cấu trúc?
4. Tại sao không seed dữ liệu trước khi kiểm tra lần mở lại?
5. Vì sao `quick_check = ok` vẫn chưa đủ để kết luận nghiệp vụ đúng?
6. Tại sao một lần chạy mới cần kiểm tra cùng đường dẫn tuyệt đối và không cho tạo tệp ngầm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. UI có thể dùng bộ nhớ hoặc cache; cần kết nối mới đọc từ tệp đã xác định.
2. Việc cũ có thể đã hoàn tất nhưng việc kế tiếp không tồn tại, dù thao tác người dùng yêu cầu là một đơn vị.
3. Nếu phiên bản và schema lệch nhau, lần mở tiếp theo có thể bỏ qua bước cần thiết hoặc thực hiện sai bước.
4. Seed có thể tái tạo dòng bị mất, làm phép kiểm chứng vượt qua một cách giả tạo.
5. Một cơ sở dữ liệu hợp lệ vẫn có thể chứa nhầm tiêu đề, sai trạng thái hoặc thiếu việc.
6. Để không đọc nhầm một tệp khác hoặc âm thầm tạo tệp rỗng che khuất lỗi cấu hình.

</details>

## Checklist nghiệm thu

- [ ] Kế hoạch khởi tạo và mở lại dùng cùng đường dẫn tuyệt đối; lần mở lại thiếu tệp phải báo lỗi thay vì tạo mới.
- [ ] Các giá trị tiêu đề, ID và thời điểm đi qua placeholder cùng tham số; lựa chọn tên cột hoặc sắp xếp chỉ dùng ánh xạ cố định.
- [ ] Ranh giới giao dịch dùng nhất quán SQL `BEGIN IMMEDIATE`/`COMMIT`/`ROLLBACK` với `autocommit=True`, không trộn `with conn:` hoặc commit riêng từng câu ghi.
- [ ] Bảng dự kiến sau migration `1 -> 2` giữ đủ năm trường cũ của từng ID và chỉ thêm `priority=2` cùng chỉ mục cần thiết.
- [ ] Ca lỗi giữa hai câu ghi có tiêu chí đọc lại toàn bộ dữ liệu không đổi, không chỉ kiểm tra ngoại lệ phát sinh.
- [ ] Ca migration lỗi có tiêu chí phiên bản vẫn `1`, chưa có cột/chỉ mục mới và dữ liệu cũ nguyên vẹn.
- [ ] Bản chụp mở lại kiểm tra đủ sáu trường theo ID, phiên bản, cột, chỉ mục và các phép kiểm tra tính toàn vẹn, không chỉ số dòng.
- [ ] Lượt kết nối mới và kế hoạch tiến trình mới đọc trước seed/migration; gọi migration lại trên phiên bản `2` không đổi bản chụp.
- [ ] Phiên bản cao hơn `2`, phiên bản `0` có bảng sẵn và lỗi khóa ghi đều có nhánh dừng hoặc báo chưa lưu, không sửa phiên bản để bỏ qua.
- [ ] UI chỉ báo thành công sau commit, giữ nội dung nhập khi lỗi; mỗi kết nối có một luồng sở hữu và báo cáo phân biệt tiêu chí dự kiến với bằng chứng đã chạy.

## 10. Ghi nhớ

Hoàn thành phần lưu trữ khi có thiết kế và bằng chứng fixture cho đủ các điểm: nâng `1 -> 2` không mất dữ liệu; thao tác hai câu ghi là nguyên tử; lỗi giữa chừng hoàn tác; đóng/mở kết nối mới vẫn giữ đúng ba dòng dự kiến; mở tiến trình mới không seed vẫn đọc đúng; migration lặp không sửa dữ liệu; schema không hỗ trợ bị từ chối. Ghi rõ ca nào mới là dự kiến và ca nào đã thực sự chạy trong môi trường thử nghiệm của người học.

Điểm cốt lõi không phải là “đã gọi hàm lưu”, mà là **cùng một tệp, đúng một ranh giới giao dịch, schema có phiên bản và bằng chứng đọc lại độc lập**.

## Tài liệu tham khảo

- [Python 3.12: thư viện `sqlite3`](https://docs.python.org/3.12/library/sqlite3.html): Tra chế độ `autocommit`, kết nối URI, placeholder, `Row` và `lastrowid` dùng trong lớp lưu trữ.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html): Tra `BEGIN IMMEDIATE`, giới hạn một bên ghi và hành vi commit, rollback để thiết kế ranh giới giao dịch.
- [SQLite: ALTER TABLE](https://www.sqlite.org/lang_altertable.html#alter_table_add_column): Tra giới hạn `ADD COLUMN` và ràng buộc mặc định khi thêm `priority` vào bảng đã có dữ liệu.
- [SQLite: PRAGMA statements](https://www.sqlite.org/pragma.html): Tra `user_version`, `table_info`, `index_list`, `quick_check` và `foreign_key_check` khi lập bằng chứng mở lại.
- [SQLite: Online Backup API](https://www.sqlite.org/backup.html): Tra cách tạo bản sao nhất quán trước nâng cấp; phân biệt rollback giao dịch với phục hồi bản sao lưu.
