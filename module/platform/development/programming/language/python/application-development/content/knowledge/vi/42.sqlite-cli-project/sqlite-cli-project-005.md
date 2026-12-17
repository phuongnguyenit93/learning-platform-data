# Quản lý migration có phiên bản và kiểm thử nâng dữ liệu từ bản cũ trên cơ sở dữ liệu tạm

> **Trọng tâm bài học:** thiết kế chuỗi migration có phiên bản và bộ kỳ vọng kiểm thử nâng dữ liệu lịch sử của CLI Taskly trên tệp SQLite tạm. **Nguyên tắc cốt lõi:** cấu trúc, dữ liệu và số phiên bản phải cùng được commit hoặc cùng rollback; chỉ tăng phiên bản khi hợp đồng dữ liệu đích đã được kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt phiên bản chương trình, phiên bản thư viện SQLite và phiên bản schema của ứng dụng.
- Đặt thứ tự migration rõ ràng, chỉ áp dụng phần còn thiếu và từ chối schema mới hơn khả năng hỗ trợ.
- Giữ thay đổi cấu trúc, chuyển đổi dữ liệu và cập nhật số phiên bản trong cùng một giao dịch.
- Dựng dữ liệu lịch sử độc lập với migration hiện tại, rồi viết assertion về việc bảo toàn dữ liệu.
- Thiết kế ca lỗi để kiểm tra rollback, mở lại tệp và kiểm tra tính lặp lại của bộ nâng cấp.

## 1. Bối cảnh và kiến thức đầu vào

Một ứng dụng CLI lưu công việc bằng SQLite không thể chỉ biết cách tạo bảng cho lần cài đặt đầu tiên. Khi phát hành bản mới, ứng dụng còn phải đọc được dữ liệu do bản cũ tạo ra, bổ sung thông tin còn thiếu và dừng an toàn nếu việc nâng cấp không hoàn tất.

Bài này thuộc dự án **CLI SQLite** trong module **PYTHON_APPLICATION_DEVELOPMENT**. Ta thiết kế đường nâng cấp dữ liệu cho ứng dụng Python hư cấu **Taskly**, từ định nghĩa schema, quản lý phiên bản đến thiết kế kiểm thử trước khi đóng gói bản phát hành. Đây là một phần của việc xây dựng ứng dụng Python có thể bảo trì, không phải bài hướng dẫn quản trị máy chủ cơ sở dữ liệu.

**Phạm vi ví dụ:** chỉ dùng dữ liệu tổng hợp và tệp SQLite nằm trong thư mục tạm do ví dụ tự tạo. Các khối mã là bản thiết kế để đọc, các kết quả là kỳ vọng tĩnh suy ra từ dữ kiện; bài không tuyên bố đã thực thi migration hoặc kiểm thử. Không trỏ ví dụ vào tệp của người dùng hay cơ sở dữ liệu thật.

Bạn cần biết `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, khóa chính, ràng buộc `CHECK`, cách dùng `sqlite3` và kiểm thử hàm Python. Ví dụ chọn **Python 3.12 trở lên**, dùng rõ `autocommit=True`; các câu SQL trong bài nhắm tới **SQLite 3.37 trở lên**, không phụ thuộc cú pháp thay đổi cột mới xuất hiện ở những bản sau. Phiên bản Python không tự quyết định số phiên bản của thư viện SQLite được liên kết.

## 2. Hợp đồng nâng cấp của Taskly

### 2.1. Vì sao `CREATE TABLE IF NOT EXISTS` chưa đủ?

Giả sử bản cũ có bảng `tasks(id, title, done)`. Bản mới cần thêm `priority`. Câu lệnh tạo bảng với `IF NOT EXISTS` sẽ không bổ sung cột vào bảng đã tồn tại. Chương trình có thể khởi động bình thường nhưng lỗi khi đọc `priority`.

Migration là một bước biến đổi **trạng thái đã biết** sang **trạng thái đã biết tiếp theo**. Nó có thể thay cấu trúc, chuyển giá trị cũ sang biểu diễn mới và tạo lại chỉ mục. Không được suy rằng “không có lỗi tạo bảng” đồng nghĩa với “đúng schema”.

### 2.2. Ba số phiên bản khác nhau

| Loại phiên bản | Ví dụ trong bài | Ý nghĩa |
|---|---|---|
| Gói ứng dụng | `Taskly 0.8.0` | Bản phát hành mã Python |
| Thư viện SQLite | `3.37` hoặc mới hơn | Khả năng của bộ máy SQL |
| Schema ứng dụng | `0`, `1`, `2`, `3` | Dữ liệu đang tuân theo hợp đồng nào |

Nhiều bản phát hành có thể cùng dùng schema 3. Ngược lại, nâng thư viện SQLite không tự biến `done` thành `status` cho Taskly.

Ta dùng `PRAGMA user_version` để lưu phiên bản schema. SQLite dành số này cho ứng dụng và không tự diễn giải nó. Không dùng `PRAGMA schema_version` làm số migration của Taskly. Tham khảo [SQLite: user_version](https://www.sqlite.org/pragma.html#pragma_user_version).

### 2.3. Các trạng thái được hỗ trợ

| Schema | Cấu trúc chính | Bước tiếp theo |
|---|---|---|
| 0 | Chưa có đối tượng schema do ứng dụng tạo | Tạo schema 1 |
| 1 | `tasks(id, title, done)` | Thêm `priority` |
| 2 | `tasks(id, title, done, priority)` và chỉ mục theo `done` | Chuyển `done` thành `status` |
| 3 | `tasks(id, title, status, priority)` và chỉ mục theo `status` | Không thay đổi |
| Lớn hơn 3 | Bản chương trình này chưa biết | Từ chối, không hạ cấp |

Trong hợp đồng này, **0 chỉ có nghĩa là cơ sở dữ liệu trống**. Một tệp chứa bảng nhưng vẫn có `user_version=0` không được tự động nhận là schema 1. Nếu một sản phẩm thực sự từng phát hành schema không đánh số, nó cần một quy trình nhập dữ liệu cũ riêng với bằng chứng nhận dạng rõ ràng; không thêm suy đoán đó vào bộ nâng cấp này.

Các nguyên tắc còn lại:

1. Chuỗi migration là `1 → 2 → 3`, không thiếu số, không trùng số.
2. Mỗi bước mang số **đích**: migration 2 chỉ xử lý schema 1.
3. Migration đã phát hành được giữ nguyên. Thay đổi mới phải thêm bước mới.
4. Dữ liệu, schema và `user_version` cùng thành công hoặc cùng rollback trong một lần nâng cấp.
5. Bộ điều phối chạy lại trên schema mới nhất là không đổi dữ liệu. Điều này không đòi hỏi từng câu `ALTER TABLE` tự chạy lặp được.

Với dự án lớn hơn, một bảng lịch sử có thể lưu số bước, tên, checksum và thông tin phát hành. Bài này chọn một số phiên bản vì chỉ có một chuỗi tuyến tính nhỏ. Đừng vừa dùng bảng lịch sử vừa dùng `user_version` làm hai nguồn sự thật độc lập mà không có quy tắc đối chiếu.

## 3. Dữ liệu lịch sử và quy tắc chuyển đổi

### 3.1. Schema 1

```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
);
```

Dữ liệu tổng hợp ở schema 1:

| id | title | done |
|---:|---|---:|
| 7 | Viết tài liệu CLI | 0 |
| 12 | Đóng gói bản thử | 1 |
| 41 | Rà soát tiếng Việt | 0 |

ID có khoảng trống có chủ đích. Ca kiểm thử phải bắt được lỗi vô tình đánh lại ID khi sao chép sang bảng mới. Không dùng thời gian hiện tại hoặc dữ liệu ngẫu nhiên để làm kỳ vọng khó tái lập.

### 3.2. Schema 2: thêm ưu tiên

Quy ước `priority`: `0` là bình thường, `1` là cao, `2` là khẩn. Tất cả công việc từ schema 1 nhận giá trị `0`, vì dữ liệu cũ không chứa thông tin ưu tiên. Không tự đoán ưu tiên từ tiêu đề.

```sql
ALTER TABLE tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 0
    CHECK (priority IN (0, 1, 2));

CREATE INDEX idx_tasks_done_priority ON tasks(done, priority, id);
```

`DEFAULT 0` vừa xác định giá trị cho công việc cũ khi đọc cột mới, vừa áp dụng khi thêm hàng mới mà bỏ qua cột này. SQLite đặt giới hạn đối với `ADD COLUMN`, chẳng hạn cột `NOT NULL` phải có mặc định khác `NULL`. Không giả định rằng mọi thay đổi đều có thể diễn đạt bằng một câu `ALTER TABLE`. Xem [SQLite: ADD COLUMN](https://www.sqlite.org/lang_altertable.html#altertabaddcol).

### 3.3. Schema 3: thay biểu diễn trạng thái

Quy tắc chuyển đổi duy nhất:

| Giá trị cũ | Giá trị mới |
|---|---|
| `done=0` | `status='todo'` |
| `done=1` | `status='done'` |

Schema đích không giữ cột `done`; ID, tiêu đề và ưu tiên phải giữ nguyên. Ta tạo bảng mới, sao chép bằng danh sách cột tường minh, bỏ bảng cũ rồi đổi tên bảng mới. Đây là lựa chọn thiết kế để biểu diễn việc đổi dữ liệu và ràng buộc, không chỉ đổi tên cột. Trình tự tạo bảng mới trước cũng tránh các vấn đề tham chiếu có thể phát sinh nếu đổi tên bảng cũ trước. Tham khảo [SQLite: thay đổi schema tổng quát](https://www.sqlite.org/lang_altertable.html#otheralter).

**Giới hạn quan trọng:** Taskly trong bài chỉ có một bảng, không có bảng con, khóa ngoại, view hay trigger tham chiếu tới `tasks`. Chỉ mục của bảng cũ sẽ được tạo lại theo hợp đồng schema 3. Không sao chép nguyên thủ tục rút gọn này cho schema có quan hệ phức tạp mà bỏ qua việc xử lý các đối tượng phụ thuộc.

## 4. Mã thiết kế cho bộ migration

Để bài tự chứa, toàn bộ phần sau được trình bày như nội dung của một module giả định `taskly_migrations.py`. Chỉ đọc mã; không có thao tác mở tệp thật hoặc thực thi nào được tiến hành trong bài.

### 4.1. Kết nối và các migration bất biến

Ta chọn quản lý giao dịch bằng các câu SQL tường minh. Với Python 3.12+, `autocommit=True` không tự mở giao dịch kiểu PEP 249; `Connection.commit()` và `Connection.rollback()` không có tác dụng trong chế độ này. Vì thế bộ nâng cấp dùng `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK` qua `execute()`, không trộn hai cách. Cũng không dùng `executescript()` trong các bước: ở chế độ legacy, phương thức này có thể commit giao dịch đang chờ trước khi chạy script. Xem [Python sqlite3: transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control) và [executescript](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Cursor.executescript).

```python
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import sqlite3


class MigrationError(RuntimeError):
    pass


def open_demo_db(path: Path) -> sqlite3.Connection:
    # Hợp đồng ví dụ: path chỉ đến tệp trong TemporaryDirectory của ca học.
    con = sqlite3.connect(path, autocommit=True, timeout=2.0)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        if con.execute("PRAGMA foreign_keys").fetchone() != (1,):
            raise MigrationError("Không bật được kiểm tra khóa ngoại")
        return con
    except BaseException:
        con.close()
        raise


SCHEMA_1 = """
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
)
"""

SCHEMA_3_NEW = """
CREATE TABLE tasks_new (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'todo'
        CHECK (status IN ('todo', 'done')),
    priority INTEGER NOT NULL DEFAULT 0
        CHECK (priority IN (0, 1, 2))
)
"""


def to_1(con: sqlite3.Connection) -> None:
    con.execute(SCHEMA_1)


def to_2(con: sqlite3.Connection) -> None:
    con.execute("""
        ALTER TABLE tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 0
            CHECK (priority IN (0, 1, 2))
    """)
    con.execute("""
        CREATE INDEX idx_tasks_done_priority
        ON tasks(done, priority, id)
    """)


def to_3(con: sqlite3.Connection) -> None:
    con.execute(SCHEMA_3_NEW)
    con.execute("""
        INSERT INTO tasks_new(id, title, status, priority)
        SELECT id, title,
               CASE done WHEN 0 THEN 'todo' WHEN 1 THEN 'done' END,
               priority
        FROM tasks
    """)
    con.execute("DROP TABLE tasks")
    con.execute("ALTER TABLE tasks_new RENAME TO tasks")
    con.execute("""
        CREATE INDEX idx_tasks_status_priority
        ON tasks(status, priority, id)
    """)


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    apply: Callable[[sqlite3.Connection], None]


MIGRATIONS = (
    Migration(1, "create_tasks", to_1),
    Migration(2, "add_priority", to_2),
    Migration(3, "replace_done_with_status", to_3),
)
```

Mỗi lần `execute()` nhận đúng một câu SQL. `CASE` liệt kê rõ hai giá trị cũ hợp lệ thay vì coi mọi giá trị khác `0` đều là “hoàn thành”. Các ràng buộc của schema lịch sử và schema đích tiếp tục kiểm soát miền giá trị.

### 4.2. Kiểm tra đầu vào và điều phối trong một giao dịch

`BEGIN IMMEDIATE` cố bắt đầu giao dịch ghi ngay. Nếu một kết nối khác đã giữ giao dịch ghi, nó có thể thất bại vì bận; điều đó không có nghĩa là cần xóa tệp hay sửa số phiên bản. Đọc phiên bản sau khi bắt đầu giao dịch giúp tránh quyết định nâng cấp dựa trên trạng thái đã cũ. Xem [SQLite: transaction](https://www.sqlite.org/lang_transaction.html).

Các kiểm tra hình dạng bên dưới là hàng rào tối thiểu của ví dụ: tên bảng, thứ tự cột và tên chỉ mục. Chúng **không phải** bộ xác minh đầy đủ kiểu dữ liệu, mọi ràng buộc hoặc tính xác thực của tệp. Phần kiểm thử còn cần kiểm tra hành vi của schema đích.

```python
EXPECTED_COLUMNS = {
    1: ("id", "title", "done"),
    2: ("id", "title", "done", "priority"),
    3: ("id", "title", "status", "priority"),
}
EXPECTED_INDEXES = {
    1: set(),
    2: {"idx_tasks_done_priority"},
    3: {"idx_tasks_status_priority"},
}


def read_version(con: sqlite3.Connection) -> int:
    return con.execute("PRAGMA user_version").fetchone()[0]


def check_shape(con: sqlite3.Connection, version: int) -> None:
    objects = con.execute("""
        SELECT type, name FROM sqlite_schema
        WHERE name NOT LIKE 'sqlite_%'
        ORDER BY type, name
    """).fetchall()
    if version == 0:
        if objects:
            raise MigrationError("Schema 0 phải trống; không tự nhận dạng dữ liệu cũ")
        return

    expected_objects = {("table", "tasks")}
    expected_objects.update(("index", name) for name in EXPECTED_INDEXES[version])
    if set(objects) != expected_objects:
        raise MigrationError("Đối tượng schema không đúng hợp đồng")

    columns = tuple(row[1] for row in con.execute("PRAGMA table_info(tasks)"))
    if columns != EXPECTED_COLUMNS[version]:
        raise MigrationError("Danh sách cột không khớp số phiên bản")


def upgrade(
    con: sqlite3.Connection,
    migrations: tuple[Migration, ...] = MIGRATIONS,
) -> tuple[int, ...]:
    if con.autocommit is not True or con.in_transaction:
        raise MigrationError("Cần kết nối autocommit=True, chưa có giao dịch")

    versions = [item.version for item in migrations]
    if versions != [1, 2, 3]:
        raise MigrationError("Ví dụ này cần chuỗi migration liên tục 1, 2, 3")

    target = versions[-1]
    applied = []
    try:
        con.execute("BEGIN IMMEDIATE")
        current = read_version(con)
        if not 0 <= current <= target:
            raise MigrationError("Phiên bản schema chưa được hỗ trợ; không hạ cấp")
        check_shape(con, current)

        for item in migrations:
            if item.version <= current:
                continue
            if item.version != current + 1:
                raise MigrationError("Thiếu bước migration")
            item.apply(con)
            check_shape(con, item.version)
            # Số nguyên chỉ lấy từ registry cố định đã kiểm tra ở trên.
            con.execute(f"PRAGMA user_version = {item.version}")
            current = item.version
            applied.append(current)

        if con.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise MigrationError("Kiểm tra toàn vẹn không đạt")
        if con.execute("PRAGMA foreign_key_check").fetchall():
            raise MigrationError("Có quan hệ khóa ngoại không hợp lệ")
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    return tuple(applied)
```

Registry được viết tường minh để dễ xem xét bản phát hành; không quét thư mục rồi sắp tên theo chuỗi. Ví dụ cố ý khóa ba bước đã biết. Khi thiết kế schema 4 trong tương lai, cần thêm định nghĩa hình dạng, migration và ca kiểm thử tương ứng, không chỉ đổi số đích.

`PRAGMA foreign_keys` được thiết lập trước `BEGIN`; thay đổi nó khi đang có giao dịch không có hiệu lực. `integrity_check` trả `ok` khi không phát hiện lỗi thuộc phạm vi của nó nhưng không kiểm tra khóa ngoại, nên có kiểm tra riêng. Hai kiểm tra này cũng không chứng minh quy tắc nghiệp vụ như “`done=1` phải thành `status='done'`”. Xem [SQLite: foreign_keys](https://www.sqlite.org/pragma.html#pragma_foreign_keys), [integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) và [foreign_key_check](https://www.sqlite.org/pragma.html#pragma_foreign_key_check).

### 4.3. Vì sao một giao dịch cho cả chuỗi?

Nếu bắt đầu từ schema 1, bước 2 thành công nhưng bước 3 lỗi, hợp đồng của bộ điều phối là trở lại **schema 1**, không phải để lại schema 2. Các lệnh cập nhật `user_version` trong vòng lặp vẫn chưa được commit cho tới cuối chuỗi.

```mermaid
flowchart TD
    A["Kết nối tệp tạm; chưa có giao dịch"] --> B["BEGIN IMMEDIATE"]
    B -->|Bắt đầu được| C["Đọc phiên bản và kiểm tra hình dạng"]
    B -->|Bận; chưa giữ giao dịch| J["Báo lỗi, không tự sửa phiên bản"]
    C -->|Không hợp lệ| H["ROLLBACK giao dịch đang mở"]
    C -->|Hợp lệ| D{"Còn migration chưa áp dụng?"}
    D -->|Có| E["Áp dụng bước kế tiếp, kiểm tra, cập nhật user_version"]
    E -->|Đạt| D
    E -->|Lỗi| H
    D -->|Không| F["Kiểm tra toàn vẹn và khóa ngoại"]
    F -->|Đạt| G["COMMIT; trả các phiên bản đã áp dụng"]
    F -->|Lỗi| H
    H --> I["Giữ schema, dữ liệu và phiên bản trước nâng cấp"]
```

Sơ đồ phân biệt lỗi không bắt đầu được giao dịch với lỗi sau khi đã giữ giao dịch. Ở schema 3 hợp lệ, vòng lặp bỏ qua các bước nhưng bộ điều phối vẫn kiểm tra trước khi hoàn tất; no-op ở đây nói về schema và dữ liệu, không có nghĩa là không lấy khóa.

```text
schema 1 đã commit
    │
    ├─ BEGIN IMMEDIATE
    ├─ thêm priority + chỉ mục         ┐
    ├─ user_version = 2                │ chưa commit
    ├─ chuyển done sang status        │
    ├─ user_version = 3                ┘
    ├─ kiểm tra
    └─ COMMIT → schema 3 đã commit

Bất kỳ lỗi nào trong khối trên → ROLLBACK → schema 1 vẫn được giữ.
```

Các hàm `to_1`, `to_2`, `to_3` không được tự commit, mở giao dịch khác hay đóng kết nối. Giao dịch lồng bằng `BEGIN` không được hỗ trợ; nếu thật sự cần phân đoạn lồng nhau phải có thiết kế `SAVEPOINT` riêng. Lựa chọn một giao dịch phù hợp với dữ liệu nhỏ của CLI này. Với dữ liệu rất lớn, thời gian khóa và dung lượng bảng mới cần được đánh giá riêng; không tự chia nhỏ việc commit mà vẫn tuyên bố toàn chuỗi là nguyên tử.

## 5. Thiết kế fixture lịch sử trên tệp tạm

### 5.1. Không dùng chính migration làm khuôn cho mọi dữ liệu đầu vào

Ca “nâng từ schema 1” sẽ yếu nếu tạo schema 1 bằng `to_1()` hiện tại rồi kiểm tra nó bằng cùng bộ mã. Khi một sửa đổi không đúng làm cả hai cùng thay đổi, ca kiểm thử vẫn có thể bỏ sót lỗi tương thích.

Ta lưu định nghĩa lịch sử riêng, coi chúng như ảnh chụp hợp đồng của từng phiên bản. Trong ví dụ văn bản dưới đây, chúng được viết lại có chủ đích, không tham chiếu `SCHEMA_1` hay gọi migration để dựng schema cũ. Tệp nhị phân thật của người dùng không cần thiết cho ba ca học tập này.

```python
# Nội dung giả định của test_taskly_migrations.py; đây là mã thiết kế tĩnh.
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from taskly_migrations import (
    MIGRATIONS, Migration, MigrationError,
    open_demo_db, read_version, upgrade,
)


HISTORICAL_V1 = """
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
)
"""

HISTORICAL_V2 = """
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    priority INTEGER NOT NULL DEFAULT 0 CHECK (priority IN (0, 1, 2))
)
"""

ROWS_V1 = [
    (7, "Viết tài liệu CLI", 0),
    (12, "Đóng gói bản thử", 1),
    (41, "Rà soát tiếng Việt", 0),
]
ROWS_V2 = [
    (7, "Viết tài liệu CLI", 0, 2),
    (12, "Đóng gói bản thử", 1, 1),
    (41, "Rà soát tiếng Việt", 0, 0),
]


def build_historical(con: sqlite3.Connection, version: int) -> None:
    if version not in (1, 2):
        raise ValueError("Fixture chỉ hỗ trợ schema 1 hoặc 2")
    try:
        con.execute("BEGIN IMMEDIATE")
        if version == 1:
            con.execute(HISTORICAL_V1)
            con.executemany(
                "INSERT INTO tasks(id, title, done) VALUES (?, ?, ?)", ROWS_V1
            )
            con.execute("PRAGMA user_version = 1")
        else:
            con.execute(HISTORICAL_V2)
            con.executemany(
                "INSERT INTO tasks(id, title, done, priority) VALUES (?, ?, ?, ?)",
                ROWS_V2,
            )
            con.execute("""
                CREATE INDEX idx_tasks_done_priority
                ON tasks(done, priority, id)
            """)
            con.execute("PRAGMA user_version = 2")
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise


def schema_snapshot(con: sqlite3.Connection) -> list[tuple]:
    return con.execute("""
        SELECT type, name, tbl_name, sql FROM sqlite_schema
        WHERE name NOT LIKE 'sqlite_%'
        ORDER BY type, name
    """).fetchall()


def task_rows_v3(con: sqlite3.Connection) -> list[tuple]:
    return con.execute("""
        SELECT id, title, status, priority FROM tasks ORDER BY id
    """).fetchall()
```

### 5.2. Vòng đời tệp kiểm thử

Mỗi ca có `TemporaryDirectory()` riêng và một đường dẫn như `Path(folder) / "tasks.db"`. Đóng mọi kết nối trước khi thư mục được thu dọn. `TemporaryDirectory` hỗ trợ context manager và tự dọn khi thoát khối, theo [tài liệu Python tempfile](https://docs.python.org/3.12/library/tempfile.html#tempfile.TemporaryDirectory).

Ta chọn **tệp trong thư mục tạm**, không chỉ `:memory:`, vì cần đóng rồi mở lại để kiểm tra trạng thái đã commit. Một cơ sở dữ liệu `:memory:` thông thường gắn với kết nối tạo ra nó nên không đại diện cho tình huống mở lại cùng tệp. Không dùng tệp chung giữa các ca, không dựa vào thứ tự chạy ca trước và ca sau.

## 6. Assertion cho nâng cấp thành công

Các phương thức ở mục 6 và mục 7 thuộc cùng lớp `UpgradeTests` bên dưới. Đây là đặc tả kiểm thử, chưa phải báo cáo đã chạy. `assertEqual` kiểm tra giá trị chính xác, `assertRaises` kiểm tra loại lỗi dự kiến; cách tổ chức này dựa trên [Python unittest](https://docs.python.org/3.12/library/unittest.html#basic-example).

### 6.1. Schema 1 lên 3: giữ ID, tiêu đề và mặc định mới

```python
class UpgradeTests(unittest.TestCase):
    def test_v1_to_v3_and_reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                build_historical(con, 1)
                self.assertEqual(upgrade(con), (2, 3))
                self.assertEqual(read_version(con), 3)

            # Kết nối mới để kiểm tra commit, không chỉ trạng thái trong RAM.
            with closing(open_demo_db(path)) as con:
                self.assertEqual(read_version(con), 3)
                self.assertEqual(task_rows_v3(con), [
                    (7, "Viết tài liệu CLI", "todo", 0),
                    (12, "Đóng gói bản thử", "done", 0),
                    (41, "Rà soát tiếng Việt", "todo", 0),
                ])
                columns = [r[1] for r in con.execute("PRAGMA table_info(tasks)")]
                self.assertEqual(columns, ["id", "title", "status", "priority"])
                indexes = {r[1] for r in con.execute("PRAGMA index_list(tasks)")}
                self.assertEqual(indexes, {"idx_tasks_status_priority"})
                index_columns = [
                    r[2] for r in con.execute(
                        "PRAGMA index_info(idx_tasks_status_priority)"
                    )
                ]
                self.assertEqual(index_columns, ["status", "priority", "id"])
                self.assertEqual(
                    con.execute("PRAGMA integrity_check").fetchall(), [("ok",)]
                )
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
```

Chỉ kiểm tra `COUNT(*)=3` chưa đủ: cả ba hàng có thể còn nhưng bị đổi ID, mất dấu tiếng Việt hoặc đều chuyển thành `todo`. Kỳ vọng nguyên bộ hàng bắt được những sai lệch đó. `ORDER BY id` làm thứ tự xác định, không giả định thứ tự tự nhiên của `SELECT`.

### 6.2. Schema 2 lên 3: không ghi đè ưu tiên đã có

Tiếp tục các phương thức bên trong `UpgradeTests`:

```python
    def test_v2_to_v3_preserves_priority(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                build_historical(con, 2)
                self.assertEqual(upgrade(con), (3,))
            with closing(open_demo_db(path)) as con:
                self.assertEqual(task_rows_v3(con), [
                    (7, "Viết tài liệu CLI", "todo", 2),
                    (12, "Đóng gói bản thử", "done", 1),
                    (41, "Rà soát tiếng Việt", "todo", 0),
                ])

    def test_empty_database_and_second_upgrade(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                self.assertEqual(read_version(con), 0)
                self.assertEqual(upgrade(con), (1, 2, 3))
                self.assertEqual(task_rows_v3(con), [])
                con.execute("INSERT INTO tasks(id, title) VALUES (?, ?)", (90, "Mới"))
                self.assertEqual(task_rows_v3(con), [(90, "Mới", "todo", 0)])
                before_rows = task_rows_v3(con)
                before_schema = schema_snapshot(con)
                self.assertEqual(upgrade(con), ())
                self.assertEqual(task_rows_v3(con), before_rows)
                self.assertEqual(schema_snapshot(con), before_schema)
                self.assertEqual(read_version(con), 3)

    def test_v3_constraints_reject_invalid_values(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                upgrade(con)
                invalid_rows = [
                    (101, "Sai trạng thái", "waiting", 0),
                    (102, "Sai ưu tiên", "todo", 9),
                    (103, "Thiếu trạng thái", None, 0),
                    (104, None, "todo", 0),
                ]
                for row in invalid_rows:
                    with self.subTest(row=row):
                        with self.assertRaises(sqlite3.IntegrityError):
                            con.execute("""
                                INSERT INTO tasks(id, title, status, priority)
                                VALUES (?, ?, ?, ?)
                            """, row)
                self.assertEqual(task_rows_v3(con), [])
```

Các giá trị không hợp lệ ở đây chỉ là ca biên tổng hợp để xác định ràng buộc của bảng do bài học sở hữu. Việc migration chạy lại trả `()` không thay thế ca kiểm tra mặc định và ràng buộc của schema mới.

## 7. Assertion cho lỗi và trường hợp phải từ chối

### 7.1. Lỗi sau thay đổi DDL và dữ liệu phải rollback cả chuỗi

Ta thay bước 3 bằng một hàm kiểm thử được viết trước: thêm một cột nháp, sửa dữ liệu rồi chủ động báo lỗi. Mục tiêu không phải kiểm tra một thông báo SQL cụ thể mà xác định ranh giới giao dịch. Bắt đầu từ schema 1 giúp kiểm tra rằng **bước 2 cũng bị hoàn tác**, dù nó đã chạy xong trước khi bước 3 lỗi.

```python
    def test_failure_rolls_back_whole_upgrade(self):
        def unfinished_step(con):
            con.execute("ALTER TABLE tasks ADD COLUMN draft_note TEXT")
            con.execute("UPDATE tasks SET title = 'Đang chuyển đổi'")
            raise RuntimeError("Lỗi mô phỏng có chủ đích trong ca học")

        broken_chain = (
            MIGRATIONS[0],
            MIGRATIONS[1],
            Migration(3, "unfinished_test_step", unfinished_step),
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                build_historical(con, 1)
                before_schema = schema_snapshot(con)
                before_rows = con.execute(
                    "SELECT id, title, done FROM tasks ORDER BY id"
                ).fetchall()
                with self.assertRaisesRegex(RuntimeError, "Lỗi mô phỏng"):
                    upgrade(con, broken_chain)
                self.assertFalse(con.in_transaction)

            with closing(open_demo_db(path)) as con:
                self.assertEqual(read_version(con), 1)
                self.assertEqual(schema_snapshot(con), before_schema)
                self.assertEqual(con.execute(
                    "SELECT id, title, done FROM tasks ORDER BY id"
                ).fetchall(), before_rows)
                # Kỳ vọng có thể thử lại bằng chuỗi đúng sau rollback.
                self.assertEqual(upgrade(con), (2, 3))
```

Snapshot ở đây so trước và sau rollback trên cùng một tệp, không dùng chuỗi SQL thô để so schema do các phiên bản SQLite khác nhau tạo ra. Không kết luận rằng hai schema có ý nghĩa khác nhau chỉ vì khác khoảng trắng trong `CREATE TABLE`.

### 7.2. Tệp mới hơn và tệp không đánh số không được tự sửa

```python
    def test_future_version_is_unchanged(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                con.execute("CREATE TABLE future_tasks(id INTEGER PRIMARY KEY)")
                con.execute("INSERT INTO future_tasks(id) VALUES (6)")
                con.execute("PRAGMA user_version = 4")
                before_schema = schema_snapshot(con)
                with self.assertRaises(MigrationError):
                    upgrade(con)
            with closing(open_demo_db(path)) as con:
                self.assertEqual(read_version(con), 4)
                self.assertEqual(schema_snapshot(con), before_schema)
                self.assertEqual(con.execute(
                    "SELECT id FROM future_tasks ORDER BY id"
                ).fetchall(), [(6,)])

    def test_unversioned_nonempty_database_is_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.db"
            with closing(open_demo_db(path)) as con:
                con.execute("CREATE TABLE personal_notes(text TEXT)")
                con.execute("INSERT INTO personal_notes(text) VALUES (?)", ("Tổng hợp",))
                before_schema = schema_snapshot(con)
                with self.assertRaises(MigrationError):
                    upgrade(con)
            with closing(open_demo_db(path)) as con:
                self.assertEqual(read_version(con), 0)
                self.assertEqual(schema_snapshot(con), before_schema)
                self.assertEqual(con.execute(
                    "SELECT text FROM personal_notes"
                ).fetchall(), [("Tổng hợp",)])
```

Không “khắc phục” lỗi phiên bản tương lai bằng cách đặt `user_version=3`. Con số chỉ mô tả hợp đồng đã hoàn tất; sửa số không chuyển dữ liệu về hợp đồng cũ.

## 8. Sản phẩm mẫu: nâng schema 2 lên 3 và nghiệm thu

**Kịch bản đầu-cuối:** một bản Taskly mới nhận fixture schema 2 do chính bài học định nghĩa, gồm ba công việc có ID `7, 12, 41`, trạng thái `done` lần lượt `0, 1, 0` và ưu tiên `2, 1, 0`. Sản phẩm thiết kế là hàm kịch bản dưới đây: tạo đầu vào tổng hợp trong thư mục tạm, áp dụng đúng bước 3, đóng kết nối, mở lại, đối chiếu toàn bộ hàng và mô tả đầu ra. Nó ghép module ở mục 4 với fixture độc lập ở mục 5; đây vẫn chỉ là mã minh họa để đọc, không phải kết quả đã chạy.

```python
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from taskly_migrations import open_demo_db, read_version, upgrade
from test_taskly_migrations import build_historical, task_rows_v3


def scenario_v2_to_v3() -> dict:
    expected = [
        (7, "Viết tài liệu CLI", "todo", 2),
        (12, "Đóng gói bản thử", "done", 1),
        (41, "Rà soát tiếng Việt", "todo", 0),
    ]
    with TemporaryDirectory() as folder:
        path = Path(folder) / "tasks.db"
        with closing(open_demo_db(path)) as con:
            build_historical(con, 2)
            applied = upgrade(con)
        with closing(open_demo_db(path)) as con:
            version = read_version(con)
            rows = task_rows_v3(con)
            assert applied == (3,)
            assert version == 3
            assert rows == expected
            assert upgrade(con) == ()
            assert task_rows_v3(con) == expected
    return {"user_version": version, "applied_versions": applied, "rows": rows}
```

Ba quyết định thiết kế cần giữ khi đọc sản phẩm:

1. **Fixture schema 2 được dựng độc lập:** dữ liệu đầu vào không do migration hiện tại tạo ra; ưu tiên khác mặc định giúp phát hiện bước 3 vô tình đặt tất cả về `0`.
2. **Đối chiếu toàn bộ hàng sau khi mở lại:** kiểm tra đồng thời ID có khoảng trống, dấu tiếng Việt, ánh xạ trạng thái và dữ liệu đã commit, thay vì chỉ đếm hàng trong cùng kết nối.
3. **Gọi lại bộ điều phối trên schema 3:** kỳ vọng `()` và dữ liệu không đổi chứng minh cơ chế bỏ qua bước cũ; không thêm `IF NOT EXISTS` vào mọi câu SQL để che lỗi trạng thái.

**Nhánh ngoại lệ:** nếu bước 3 báo lỗi sau DDL/DML, kịch bản không được trả từ điển thành công; `upgrade()` rollback về schema 2 với ưu tiên `2, 1, 0` nguyên vẹn. Ca ở mục 7.1 chỉ định cách đối chiếu snapshot sau mở lại, còn bài thực hành 4 chuyển dữ kiện sang đầu vào schema 2. **Trường hợp biên:** nếu schema 2 không có hàng, vẫn áp dụng `(3,)`, vẫn phải tạo schema và chỉ mục đích đúng; kết quả hàng là `[]`, không bỏ qua migration chỉ vì bảng trống.

### Ma trận đối chiếu và kết quả kỳ vọng tĩnh

Không có đầu ra thực thi trong bài. Bảng sau là oracle: dữ kiện và kết quả mà thiết kế kiểm thử phải đối chiếu.

| Trạng thái đầu | Các bước dự kiến | Trạng thái cuối | Điều cần chứng minh |
|---|---|---|---|
| 0 trống | `(1, 2, 3)` | 3, không có công việc | Cài mới dùng cùng đường nâng cấp |
| 1 có ba hàng mẫu | `(2, 3)` | 3, ưu tiên cả ba là 0 | Giữ ID, tiêu đề, đổi đúng trạng thái |
| 2 có ưu tiên `2, 1, 0` | `(3,)` | 3, giữ `2, 1, 0` | Không chạy lại bước thêm cột |
| 3 có dữ liệu | `()` | 3, không đổi | Lặp lại bộ điều phối là no-op về schema và dữ liệu |
| 1, bước 3 báo lỗi | Không trả kết quả thành công | 1 nguyên trạng | Rollback DDL, DML, chỉ mục và phiên bản |
| 4 tổng hợp | Từ chối | 4 nguyên trạng | Không hạ cấp hoặc đổi số cho vừa mã cũ |
| 0 có bảng | Từ chối | Không đổi | Không nhận nhầm dữ liệu không thuộc hợp đồng |

Ví dụ biểu diễn tĩnh sau đường nâng từ schema 2:

```text
user_version: 3
applied_versions: (3,)
rows ordered by id:
7  | Viết tài liệu CLI   | todo | 2
12 | Đóng gói bản thử    | done | 1
41 | Rà soát tiếng Việt  | todo | 0
```

Không thay assertion bằng việc nhìn dòng “migration thành công”. Một log thành công không chứng minh dữ liệu đã đúng hoặc đã commit. Tương tự, không bịa số ca PASS, thời gian chạy hay kết quả trên hệ điều hành nào khi chưa có bằng chứng thực thi.

## 9. Đưa thiết kế vào vòng đời CLI và phát hành

### 9.1. Tách trách nhiệm

- **Lớp CLI** quyết định khi nào yêu cầu nâng cấp, trình bày lỗi và kết thúc với mã thoát khác 0 khi thất bại.
- **Lớp migration** chịu trách nhiệm thứ tự bước và giao dịch, không đọc câu trả lời tương tác giữa lúc đang giữ giao dịch ghi.
- **Lớp thao tác công việc** chỉ chạy khi schema đã phù hợp; truy vấn schema 3 dùng `status`, không còn dùng `done`.

Với sản phẩm thực, có thể cung cấp lệnh kiểm tra phiên bản và lệnh nâng cấp tách biệt. Chỉ báo “đã nâng cấp” sau khi `upgrade()` trả thành công, không ghi thông báo đó sau từng bước chưa commit. Lỗi bận cần thông báo đóng phiên CLI khác rồi thử lại, không tự mở một giao dịch chồng lên giao dịch đang có.

### 9.2. Chọn chiến lược phục hồi rõ ràng

Rollback của một giao dịch chưa commit khác với downgrade sau khi đã phát hành. Ở schema 3, ứng dụng mới có thể tạo dữ liệu không được ứng dụng cũ hiểu. Vì thế bài này không cung cấp chức năng tự hạ cấp.

Nếu sản phẩm cần khả năng phục hồi sau nâng cấp thật, kế hoạch phát hành phải xác định bản sao lưu nhất quán, cách xác minh phục hồi và tương thích phiên bản trước khi chạm dữ liệu. Không sao chép tùy tiện một tệp đang được ghi rồi gọi đó là bản sao lưu hợp lệ. Những thao tác vận hành thật nằm ngoài ví dụ tạm của bài này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ gọi `CREATE TABLE IF NOT EXISTS` mỗi lần khởi động rồi truy vấn `priority` | Bảng cũ đã tồn tại nên câu lệnh không thêm cột; mã mới gặp lỗi dù bước tạo bảng không báo lỗi | Đọc `user_version`, đối chiếu hình dạng và áp dụng migration còn thiếu; schema 1 phải qua bước 2 trước khi mã mới truy vấn cột mới. |
| Sửa `to_2()` đã phát hành để đổi mặc định | Người đã ở schema 2 không chạy lại bước 2; hai lịch sử cài đặt cho dữ liệu khác nhau | Giữ bước cũ bất biến, thêm phiên bản mới và ghi rõ chỉ đổi mặc định hay chuyển cả dữ liệu đã lưu. |
| Tăng `user_version` bên ngoài giao dịch hoặc trước khi bước tương ứng hoàn tất | Lỗi sau đó có thể để số phiên bản tuyên bố thành công trong khi dữ liệu chưa đúng | Đặt cập nhật số phiên bản sau `item.apply()` và `check_shape()` trong cùng `BEGIN` với toàn chuỗi; chỉ báo thành công sau `COMMIT`. |
| Dùng `con.rollback()` để hoàn tác trong thiết kế `autocommit=True` của bài | Phương thức này không có tác dụng ở chế độ đã chọn; giao dịch SQL đang mở có thể chưa được hoàn tác | Dùng `con.execute("ROLLBACK")` khi `con.in_transaction` và để bộ điều phối sở hữu `BEGIN`/`COMMIT`/`ROLLBACK`, không để từng bước tự commit. |
| Dựng fixture lịch sử bằng chính `to_1()` hiện tại | Một sửa đổi sai có thể đồng thời đổi đầu vào và migration, làm kiểm thử bỏ sót tương thích với bản cũ | Giữ định nghĩa `HISTORICAL_V1`, `HISTORICAL_V2` riêng; dữ liệu gồm ID không liên tục và ưu tiên khác mặc định như `ROWS_V2`. |
| Chỉ khẳng định `COUNT(*)=3` hoặc chỉ xem log thành công | Sai ID, mất dấu hay đổi toàn bộ trạng thái thành `todo` vẫn có thể giữ đủ ba hàng; đọc cùng kết nối chưa chứng minh commit | Đối chiếu toàn bộ tuple theo `ORDER BY id` sau đóng/mở lại, đồng thời kiểm tra phiên bản, cột và chỉ mục. |
| Ép `user_version=3` để mở tệp phiên bản 4 hoặc tệp không rõ nguồn gốc | Sửa nhãn không chuyển đổi cấu trúc hay ngữ nghĩa; mã cũ có thể đọc hoặc ghi sai hợp đồng | Từ chối và giữ nguyên dữ liệu; ca tĩnh phải kỳ vọng `MigrationError` và snapshot không đổi, không tự hạ cấp. |

## Bài thực hành

Chỉ trả lời bằng mã minh họa, bảng dữ liệu kỳ vọng hoặc giải thích; không thực thi migration hay mở tệp có sẵn.

1. **Đối chiếu dữ liệu cơ bản.** Từ `ROWS_V1` gồm ba ID `7, 12, 41` với `done` lần lượt `0, 1, 0`, viết toàn bộ ba hàng mong đợi ở schema 3 theo thứ tự ID. Ghi thêm tuple phiên bản đã áp dụng và giải thích vì sao ưu tiên bằng `0`.
2. **Bảng lịch sử trống.** Thiết kế thêm ca schema 2 có **không hàng nào**, đủ cột và chỉ mục schema 2 như mục 3. Nêu các assertion về bước áp dụng, phiên bản, cột, tên/thứ tự cột chỉ mục và dữ liệu sau khi đóng rồi mở lại tệp tạm. Không được bỏ qua nâng cấp vì số hàng bằng 0.
3. **Phiên bản và hình dạng không khớp.** Thiết kế ca số phiên bản là `2` nhưng danh sách cột chỉ có `id, title, done`, dữ liệu tổng hợp đúng ba hàng `ROWS_V1`. Nêu lỗi phải nhận, bước nào không được chạy và phần nào phải giữ nguyên; trình bày bảng so trước/sau cho phiên bản, schema và dữ liệu.
4. **Tổng hợp hợp đồng rollback.** Dùng schema 2 với `ROWS_V2` và thay bước 3 bằng `unfinished_step` ở mục 7.1. Trong ca rollback, nếu bắt đầu ở schema 2 thay vì schema 1, phiên bản sau lỗi phải là bao nhiêu? Kỳ vọng ưu tiên là gì? Viết danh sách assertion tĩnh sau mở lại, gồm snapshot schema, toàn bộ hàng, trạng thái giao dịch và kết quả dự kiến khi thử lại bằng registry đúng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Ba hàng là `(7, "Viết tài liệu CLI", "todo", 0)`, `(12, "Đóng gói bản thử", "done", 0)`, `(41, "Rà soát tiếng Việt", "todo", 0)`. Dữ liệu schema 1 không có thông tin ưu tiên; mặc định là quy tắc đã công bố. Kỳ vọng các bước `(2, 3)` và phiên bản cuối `3`; ID và tiêu đề không được đổi.
2. Kỳ vọng áp dụng `(3,)`, phiên bản 3, đúng bốn cột mới, đúng chỉ mục cùng thứ tự cột, kết quả đọc hàng là `[]`; xác nhận cả sau khi mở lại tệp tạm. Cụ thể cột là `id, title, status, priority`, chỉ mục duy nhất là `idx_tasks_status_priority` với thứ tự `status, priority, id`. Dữ liệu trống không miễn yêu cầu chuyển cấu trúc, vì thao tác thêm công việc sau này vẫn cần schema 3.
3. `MigrationError` ở kiểm tra hình dạng, không chạy bước 3. Số phiên bản, schema và dữ liệu phải giữ nguyên. Không tự bổ sung cột rồi tiếp tục như thể tệp đã đúng schema 2. Bảng kỳ vọng:

   | Thành phần | Trước | Sau khi từ chối và mở lại |
   |---|---|---|
   | `user_version` | `2` | `2` |
   | Schema | Snapshot đầu vào; thiếu `priority` | Bằng đúng snapshot đầu vào, không có bảng/cột nháp |
   | Hàng | `ROWS_V1` theo ID | Ba tuple `ROWS_V1` nguyên vẹn |

4. Sau lỗi vẫn là schema 2; các ưu tiên `2, 1, 0` và dữ liệu ban đầu còn nguyên. Khác với ca bắt đầu từ schema 1, không có lý do để rollback về phiên bản 1. Ngay sau khi bắt lỗi mô phỏng, `con.in_transaction` phải là `False`. Sau mở lại, kỳ vọng `read_version(con) == 2`, snapshot bằng trước, hàng đọc bằng `SELECT id, title, done, priority FROM tasks ORDER BY id` bằng `ROWS_V2`; không còn `draft_note` và tiêu đề không thành `Đang chuyển đổi`. Registry đúng sau đó dự kiến trả `(3,)`, với ba hàng schema 3 đúng như sản phẩm mẫu. Các kiểm tra này phân biệt lỗi được rollback hoàn toàn với lỗi chỉ được bắt rồi bỏ qua.

</details>

## Câu hỏi tự kiểm tra

1. Một người định sửa `to_2()` đã phát hành để mặc định ưu tiên thành `1`. Nêu tác động tới hai người đang có schema 1 và schema 2; đề xuất cách quản lý thay đổi mới.
2. Chỉ ra một lỗi mà `integrity_check` trả `ok` vẫn không thể phát hiện trong phép đổi `done` sang `status`.
3. Vì sao số phiên bản gói Taskly và phiên bản thư viện SQLite không thay thế được phiên bản schema của ứng dụng?
4. Rollback khi nâng cấp chưa commit khác gì với downgrade sau khi schema 3 đã được dùng để ghi dữ liệu mới?
5. Vì sao `user_version=0` cùng một bảng có sẵn không đủ bằng chứng để tự coi tệp là schema 1?
6. Bộ điều phối chạy lại là no-op có đồng nghĩa với việc từng câu `ALTER TABLE` phải chạy lặp thành công không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai đường lịch sử sẽ có kết quả phụ thuộc thời điểm chạy bản mã nào. Người đã ở schema 2 không chạy lại bước 2. Giữ migration cũ; nếu nghiệp vụ thật sự muốn đổi hành vi, tạo schema mới và định nghĩa rõ chỉ đổi mặc định cho hàng mới hay chuyển cả dữ liệu cũ. Không đánh đồng hai yêu cầu đó.
2. Việc đổi cả `done=0` và `done=1` thành `status='todo'` vẫn có thể thỏa mọi ràng buộc vật lý. Assertion theo từng hàng mới chứng minh được ý nghĩa dữ liệu.
3. Phiên bản gói mô tả mã ứng dụng, còn phiên bản thư viện mô tả khả năng của bộ máy SQL. Chỉ phiên bản schema mô tả hợp đồng hiện tại của tệp dữ liệu; nhiều bản gói có thể dùng cùng schema và nâng SQLite không tự biến đổi dữ liệu Taskly.
4. Rollback hoàn tác các thay đổi chưa commit trong giao dịch hiện tại, đưa về trạng thái ban đầu của lần nâng cấp. Downgrade là một phép chuyển đổi sau commit, có thể gặp dữ liệu mới mà mã cũ không biểu diễn được; vì thế hợp đồng của bài không cung cấp tự hạ cấp.
5. Hợp đồng quy định schema 0 phải trống. Một bảng có sẵn có thể không thuộc Taskly hoặc thuộc một lịch sử chưa được hỗ trợ; tự nhận dạng sẽ đặt giả định sai lên dữ liệu. Bộ nâng cấp từ chối thay vì đổi số hay cố thêm cột.
6. Không. Bộ điều phối đọc phiên bản rồi bỏ qua bước đã áp dụng, nên câu `ALTER TABLE` thêm `priority` không bị gọi lại ở schema 2 hoặc 3. No-op là thuộc tính của việc điều phối theo trạng thái, không phải lý do để bỏ kiểm tra hợp đồng đầu vào.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát thiết kế; dấu chọn trong một tài liệu không phải bằng chứng đã chạy kiểm thử.

- [ ] Migration cũ đã phát hành không bị sửa để phù hợp với mã mới.
- [ ] Registry được đóng gói cùng ứng dụng, không phụ thuộc thư mục làm việc hiện tại.
- [ ] Có đường từ schema trống và từng schema còn được hỗ trợ đến schema mới nhất.
- [ ] Fixture lịch sử độc lập, có dữ liệu khác mặc định và ID không liên tục.
- [ ] Có kiểm tra sau khi đóng rồi mở lại tệp tạm.
- [ ] Ràng buộc, chỉ mục và hành vi thêm công việc mới được đối chiếu.
- [ ] Lỗi giữa chuỗi không để lại phiên bản đã tăng hoặc dữ liệu nửa chuyển đổi.
- [ ] Bản chương trình cũ từ chối schema mới hơn thay vì cố sửa.
- [ ] Quy trình phát hành thật có chính sách sao lưu và tương thích riêng.
- [ ] Mọi ví dụ và ca thiết kế chỉ dùng dữ liệu tổng hợp trong thư mục tạm riêng, không lấy đường dẫn cơ sở dữ liệu thật làm đầu vào.

## Tóm tắt

Một migration đáng tin cậy không chỉ làm cho bảng mới tồn tại. Nó phải biết mình xuất phát từ phiên bản nào, chuyển đúng ý nghĩa dữ liệu, ghi phiên bản cùng giao dịch và có bằng chứng kiểm thử cho cả thành công lẫn thất bại. Với CLI nhỏ, một chuỗi tuyến tính và `user_version` có thể đủ, miễn là hợp đồng rõ ràng. Fixture lịch sử độc lập, tệp tạm và assertion sau khi mở lại là những công cụ chính để kiểm tra hợp đồng đó trước khi phát hành.

## Tài liệu tham khảo

- [Python 3.12: sqlite3 và điều khiển giao dịch](https://docs.python.org/3.12/library/sqlite3.html#transaction-control)
  Tra cứu `autocommit`, khác biệt giữa giao dịch do Python quản lý và các câu SQL giao dịch tường minh trong bộ điều phối.
- [SQLite: PRAGMA user_version](https://www.sqlite.org/pragma.html#pragma_user_version)
  Tra cứu số phiên bản dành cho ứng dụng; đối chiếu với `schema_version` để không dùng nhầm làm lịch sử migration.
- [SQLite: ALTER TABLE và thay đổi schema tổng quát](https://www.sqlite.org/lang_altertable.html#otheralter)
  Tra cứu quy trình dựng bảng mới, sao chép dữ liệu và xử lý đối tượng phụ thuộc khi `ADD COLUMN` không đủ.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html)
  Tra cứu `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK` và giới hạn giao dịch lồng để xác định đúng ranh giới nguyên tử.
- [Python 3.12: unittest](https://docs.python.org/3.12/library/unittest.html#basic-example)
  Tra cứu tổ chức `TestCase` và assertion để diễn đạt kỳ vọng về dữ liệu, ngoại lệ và các trường hợp biên.
- [Python 3.12: TemporaryDirectory](https://docs.python.org/3.12/library/tempfile.html#tempfile.TemporaryDirectory)
  Tra cứu vòng đời thư mục tạm và thu dọn tài nguyên cho các fixture độc lập trên tệp.
