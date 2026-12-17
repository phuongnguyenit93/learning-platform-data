# Thực hiện sao lưu và phục hồi SQLite bằng quy trình nhất quán, đối chiếu dữ liệu sau khi khôi phục

> **Trọng tâm bài học:** thiết kế một lượt sao lưu nhất quán và phục hồi vào vùng cách ly, rồi chứng minh schema cùng từng hàng khớp gói đã chọn. **Nguyên tắc cốt lõi:** kiểm tra toàn vẹn không thay thế đối chiếu dữ liệu; chỉ kết luận thành công sau khi cả hai đạt, không ghi đè nguồn để thử vận may.

## Mục tiêu học tập

- Phân biệt tính nhất quán của bản sao, tính toàn vẹn SQLite và tính đúng của dữ liệu phục hồi bằng bằng chứng riêng cho từng lớp.
- Thiết kế thứ tự tạo database sao lưu, manifest và dấu `READY`, chỉ rõ bước nào chặn công bố gói khi lỗi.
- Giải thích chiều gọi `source.backup(destination)` và lý do dùng nguồn chỉ đọc cùng đích mới trong vùng cách ly.
- Đối chiếu schema, hai bảng, giá trị `NULL` và dấu tiếng Việt theo cùng một snapshot có thứ tự.
- Viết kết luận phục hồi gắn với mã gói và mốc dữ liệu, không đánh đồng bản ứng viên đạt với chuyển đổi ứng dụng đang dùng.

Một CLI quản lý công việc có thể thêm, sửa và liệt kê dữ liệu đúng nhưng vẫn chưa sẵn sàng để phát hành nếu không trả lời được câu hỏi: **bản sao lưu này có khôi phục được đúng dữ liệu mà nó đại diện hay không?** Tệp có đuôi `.db` và thông báo “backup thành công” chưa đủ để trả lời.

Bài học thuộc dự án CLI SQLite trong lộ trình xây dựng và phát hành ứng dụng Python. Ta thiết kế lớp sao lưu, phục hồi và đối chiếu cho một CLI công việc hư cấu. Cách tổ chức này cũng giúp tách việc truy cập dữ liệu khỏi giao diện dòng lệnh, thuận tiện cho kiểm thử trước khi đóng gói ứng dụng.

**Phạm vi:** toàn bộ tên, đường dẫn, dữ liệu và kết quả dưới đây là giả lập cho học tập. Đây là thiết kế và mã tham khảo, không phải biên bản đã chạy. Không thao tác với cơ sở dữ liệu thật, không ghi đè nguồn, không phục hồi vào ứng dụng đang hoạt động. Đích phục hồi luôn là một thư mục mới, tách biệt.

## 1. Xác định điều kiện thành công trước khi viết lệnh

Sau bài học, người học cần phân biệt và kiểm chứng được ba lớp:

| Lớp | Câu hỏi cần trả lời | Bằng chứng trong ví dụ |
|---|---|---|
| Tính nhất quán của bản sao | Dữ liệu có thuộc một trạng thái hợp lệ của SQLite không? | Sao chép qua Online Backup API, không sao chép thô tệp đang thay đổi |
| Tính toàn vẹn của cơ sở dữ liệu | Cấu trúc và quan hệ có lỗi được công cụ kiểm tra phát hiện không? | `integrity_check` trả đúng `ok`; `foreign_key_check` không có dòng lỗi |
| Tính đúng của dữ liệu phục hồi | Đích có đúng schema và từng hàng của bản sao đã chọn không? | Đối chiếu phiên bản schema, định nghĩa schema và toàn bộ dữ liệu được sắp thứ tự |

Ba lớp không thay thế nhau. Một database bị xóa nhầm một công việc rồi được commit vẫn có thể vượt qua kiểm tra toàn vẹn. Ngược lại, hai truy vấn `COUNT(*)` cùng trả về 6 không chứng minh sáu công việc giống nhau.

Quy ước của thiết kế:

- Python **3.12 trở lên**, dùng thư viện chuẩn `sqlite3`, `pathlib`, `json`, `hashlib` và `contextlib`.
- Chỉ một database có tên schema là `main`, gồm hai bảng ứng dụng `projects` và `tasks`. Không có database `ATTACH`, tệp đính kèm ngoài database hay bảng ảo trong tình huống này.
- Fixture đã được commit. Kết nối sao lưu là kết nối riêng, không phải kết nối đang giữ transaction ghi của CLI.
- Thư mục bài tập do một người học quản lý, không có tiến trình khác sửa gói sao lưu hoặc đích phục hồi. Mã không giải quyết tranh chấp tệp giữa nhiều tiến trình.
- “Phục hồi đạt” chỉ có nghĩa bản ứng viên trong vùng cách ly đã khớp gói sao lưu. Nó không đồng nghĩa đã chuyển ứng dụng sang dùng bản ứng viên.

## 2. Chọn đúng đơn vị sao lưu và mốc đối chiếu

### Không coi một lần copy tệp là quy trình sao lưu

Ở chế độ WAL, một giao dịch đã commit có thể còn nằm trong tệp `-wal`, chưa được chuyển vào tệp database chính. Vì vậy chỉ nhìn hoặc sao chép `tasks.db` khi ứng dụng đang hoạt động có thể bỏ sót dữ liệu. Không tự xóa `-wal`, `-shm` hay journal để “làm sạch” thư mục. Cơ chế WAL được mô tả trong [tài liệu SQLite về Write-Ahead Logging](https://www.sqlite.org/wal.html).

Bài này dùng Online Backup API qua `source_connection.backup(destination_connection)`. Đích là một database mới và riêng biệt. API tạo bản sao nhất quán khi hoàn tất; việc chia thành các nhóm trang cho phép không giữ khóa đọc suốt toàn bộ thời gian sao chép. Đây không phải cam kết rằng không có chờ khóa. Xem [SQLite Online Backup API](https://www.sqlite.org/backup.html).

Có thể gặp các phương án khác như SQL dump hoặc `VACUUM INTO`, nhưng không cần ghép chúng vào cùng một lượt sao lưu ở đây. Chọn một cơ chế, định nghĩa rõ đầu ra và kiểm chứng được đầu ra đó trước.

### Không so với nguồn đang tiếp tục thay đổi

Xét chuỗi thời gian giả định:

```text
T0: nguồn có 6 công việc đã commit
T1: tạo xong gói sao lưu B, gói này có 6 công việc
T2: người dùng thêm công việc số 7 vào nguồn và commit
T3: phục hồi B vào vùng cách ly R
```

Ở T3, R có 6 công việc không phải là mất dữ liệu trong thao tác phục hồi. R phải khớp **B**, không phải trạng thái mới hơn của nguồn. Không khẳng định bản sao phản ánh chính xác thời điểm bắt đầu gọi hàm khi nguồn có ghi đồng thời; ghi nhận khoảng bắt đầu–kết thúc của thao tác và mô tả dữ liệu thực có trong bản sao.

Ta tạo một **manifest**: tệp JSON mô tả gói sao lưu, phiên bản định dạng và dấu vân tay logic của dữ liệu. Manifest được lập từ bản sao đã đóng kết nối ghi và đã kiểm tra, không từ một loạt truy vấn rời rạc trên nguồn đang thay đổi. Với nguồn giả lập đứng yên, có thể đối chiếu thêm fixture với bản sao để kiểm tra khâu chọn nguồn.

Nếu một loạt truy vấn cần nhìn cùng một trạng thái, đặt chúng trong một transaction đọc. SQLite giữ góc nhìn nhất quán trong transaction đó, kể cả khi kết nối khác commit thay đổi; xem [tài liệu về transaction đọc](https://www.sqlite.org/lang_transaction.html). Trong ví dụ, bản sao và bản phục hồi còn được giữ không có bên ghi trong suốt lúc kiểm tra.

## 3. Tình huống dữ liệu giả và bố trí vùng cách ly

Giả định thư mục cha cho bài tập đã được chuẩn bị riêng. Cây dưới đây là **bố trí mong muốn**, không phải danh sách tệp có sẵn trên máy:

```text
/tmp/taskcli-lesson-example/
├── source/
│   └── tasks.db                   # nguồn fixture, không bị ghi đè
├── backups/
│   └── demo-001/                  # mỗi lượt dùng một thư mục mới
│       ├── tasks.db
│       ├── manifest.json
│       └── READY                  # chỉ xuất hiện sau khi kiểm tra thành công
└── restores/
    └── trial-001/                 # đích mới, không phải source/
        └── tasks.db
```

`demo-001` và `trial-001` là mã lượt học tập, không phải dấu thời gian thật. Nếu tên đã tồn tại, chọn tên lượt khác. Không tự ghi đè rồi coi đó là một lượt mới.

### Schema và fixture tham chiếu

Khối SQL này mô tả nội dung fixture cho một database mới hoàn toàn trong bài tập. Các mốc ngày là dữ liệu cố định; `NULL` nghĩa là chưa đặt hạn, không phải chuỗi `"NULL"`.

```sql
PRAGMA foreign_keys = ON;
PRAGMA application_id = 1413567307;
PRAGMA user_version = 1;

BEGIN;

CREATE TABLE projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('todo', 'doing', 'done')),
    due_date TEXT
);

CREATE INDEX idx_tasks_project_status ON tasks(project_id, status);

INSERT INTO projects(id, name) VALUES
    (1, 'Vườn giấy'),
    (2, 'Thư viện nhỏ');

INSERT INTO tasks(id, project_id, title, status, due_date) VALUES
    (1, 1, 'Chọn màu bìa',          'todo',  '2030-05-11'),
    (2, 1, 'Gấp mẫu thử',           'done',  '2030-05-10'),
    (3, 1, 'Viết hướng dẫn',        'doing', '2030-05-12'),
    (4, 2, 'Đặt nhãn kệ',           'todo',  NULL),
    (5, 2, 'Kiểm đếm sách mẫu',     'done',  '2030-05-09'),
    (6, 2, 'Soạn phiếu mượn',       'todo',  NULL);

COMMIT;
```

`application_id` là nhãn nhận diện định dạng do ứng dụng ví dụ quy ước; `user_version = 1` là phiên bản schema. Chúng giúp phát hiện chọn nhầm loại database hoặc nhầm phiên bản, nhưng không chứng minh đã chọn đúng bộ dữ liệu cụ thể. Đường dẫn nguồn và fixture vẫn phải được xác nhận.

Kết quả kỳ vọng từ fixture:

| Thuộc tính | Giá trị |
|---|---|
| Số dự án | 2 |
| Số công việc | 6 |
| Phân bố trạng thái | `todo = 3`, `doing = 1`, `done = 2` |
| Công việc có `due_date IS NULL` | ID 4 và 6 |
| ID công việc | 1, 2, 3, 4, 5, 6 |
| Công việc ID 3 | Dự án 1, `Viết hướng dẫn`, `doing`, hạn `2030-05-12` |

Giữ nguyên dấu tiếng Việt và giá trị `NULL` trong đối chiếu. Không chỉ kiểm tra các hàng có hạn, vì như vậy có thể bỏ lọt hai công việc còn lại.

## 4. Quy trình có điểm dừng rõ ràng

```mermaid
flowchart TD
    A["Nguồn fixture đã commit"] --> B["Mở kết nối nguồn chỉ đọc riêng"]
    B --> C["Backup API tới database trong gói mới"]
    C --> D["Đóng kết nối sao chép và kiểm tra bản sao"]
    D --> E{"Toàn vẹn và định dạng đạt?"}
    E -- "Không" --> X["Dừng và không công bố thành công"]
    E -- "Có" --> F["Thu snapshot có thứ tự và ghi manifest"]
    F --> G["Ghi READY cuối cùng"]
    G --> H["Chọn gói và kiểm lại với manifest"]
    H --> I{"Gói hoàn chỉnh và khớp?"}
    I -- "Không" --> X
    I -- "Có" --> J["Backup API từ gói tới đích cách ly mới"]
    J --> K["Kiểm tra toàn vẹn và đối chiếu schema cùng dữ liệu đích"]
    K --> L{"Đích khớp manifest?"}
    L -- "Không" --> X
    L -- "Có" --> M["Ứng viên đạt trong vùng cách ly"]
```

Sơ đồ mô tả nhánh kiểm tra chính, không phải nhật ký thực thi. Bất kỳ lỗi mở tệp, sao chép hay ghi manifest nào trên các bước cũng đi tới điểm dừng; thiếu `READY` không được đi tiếp sang phục hồi.

### Điểm kiểm soát khi sao lưu

1. Xác nhận đúng đường dẫn nguồn; không dùng cách mở có thể âm thầm tạo database rỗng khi gõ sai tên.
2. Tạo thư mục gói bằng thao tác yêu cầu **chưa tồn tại**. Đích database chỉ được nằm trong thư mục mới này.
3. Sao lưu `main` bằng API; không chia sẻ kết nối đích cho phần việc khác trong khi sao chép.
4. Đóng kết nối, kiểm tra bản sao, lập manifest từ bản sao.
5. Chỉ ghi `READY` sau tất cả các bước trên. Nếu lỗi giữa chừng, thư mục thiếu `READY` là gói chưa hoàn tất, không được tự chọn để phục hồi.

### Điểm kiểm soát khi phục hồi

1. Chọn rõ mã gói, không đoán “tệp mới nhất” chỉ từ tên hoặc thời gian sửa tệp.
2. Yêu cầu đủ database, manifest hợp lệ và `READY`.
3. Kiểm tra bản sao hiện tại vẫn khớp manifest trước khi dùng làm nguồn phục hồi.
4. Tạo thư mục phục hồi mới. Không có nhánh “nếu đã tồn tại thì thay thế”.
5. Sao chép từ gói sang đích bằng API, rồi đóng kết nối ghi.
6. Kiểm tra toàn vẹn, schema, dữ liệu, truy vấn nghiệp vụ trên đích. Ghi nhận kết quả đạt hoặc không đạt; không sửa dữ liệu để làm kết quả khớp.

`READY` là quy ước xuất bản gói của bài tập, không phải cơ chế giao dịch giữa ba tệp. Nếu chương trình dừng đột ngột, lần đọc sau vẫn phải kiểm tra nội dung. Ví dụ chưa triển khai bảo đảm bền vững qua mất điện, đồng bộ tệp xuống thiết bị lưu trữ, lưu giữ nhiều thế hệ hay lưu trữ ngoài máy.

## 5. Sản phẩm mẫu: lớp sao lưu và phục hồi cho CLI công việc

**Kịch bản đầu-cuối:** người học sở hữu fixture tĩnh của mục 3, gồm 2 dự án và 6 công việc đã commit. Đầu vào thiết kế là `source/tasks.db`; gói mong muốn là `backups/demo-001/`, đích thử là `restores/trial-001/` dưới thư mục học tập đã nêu. Hai thư mục lượt chưa tồn tại, các thư mục cha đã có, và không có bên ghi đồng thời. Sản phẩm gồm lớp chức năng Python đầy đủ dưới đây, gói có `tasks.db`/`manifest.json`/`READY`, bản ứng viên cách ly và bộ bằng chứng dự kiến ở mục 6. Tất cả đều là mô tả tĩnh, không khẳng định các tệp đó đã được tạo.

Các khối Python trong mục này ghép thành một lớp chức năng độc lập với trình phân tích tham số CLI. Chúng **không được thực thi trong tài liệu** và không có phần tự chạy vào một đường dẫn mặc định. Khi tích hợp vào CLI bài tập, truyền đường dẫn fixture rõ ràng.

### Mở nguồn chỉ đọc và tạo bản sao mới

```python
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import sqlite3
import time

APP_ID = 1413567307
SCHEMA_VERSION = 1


def open_readonly(path: Path) -> sqlite3.Connection:
    # strict=True giúp phát hiện đường dẫn không tồn tại trước khi kết nối.
    absolute = path.resolve(strict=True)
    if not absolute.is_file():
        raise ValueError("Đường dẫn nguồn không phải tệp database")
    return sqlite3.connect(
        absolute.as_uri() + "?mode=ro",
        uri=True,
        autocommit=True,
        timeout=1.0,
    )


def copy_main_to_new(source: Path, destination: Path) -> None:
    # Thư mục đích phải do bên gọi vừa tạo riêng, chưa có bên khác sử dụng.
    if destination.exists():
        raise FileExistsError("Từ chối sao chép vào tệp đã tồn tại")

    deadline = time.monotonic() + 30.0

    def progress(status: int, remaining: int, total: int) -> None:
        # Callback chỉ kiểm tra ngân sách thời gian, không truy vấn kết nối đích.
        if time.monotonic() > deadline:
            raise TimeoutError("Vượt ngân sách thời gian của lượt sao chép")

    with closing(open_readonly(source)) as src:
        with closing(sqlite3.connect(
            destination,
            autocommit=True,
            timeout=1.0,
        )) as dst:
            src.backup(
                dst,
                name="main",
                pages=128,
                progress=progress,
                sleep=0.05,
            )
```

Chiều gọi phải là **nguồn `.backup(đích)`** cho cả hai thao tác. Khi phục hồi, nguồn là database trong gói, không phải nguồn fixture ban đầu. `pages` là số trang mỗi bước, không phải số hàng. `sleep` điều chỉnh khoảng nghỉ giữa các lần thử lại trong backup; `timeout` của kết nối không phải giới hạn tổng thời gian sao lưu. Callback trên kiểm tra ngân sách giữa các bước, không phải bộ ngắt chính xác ở giây thứ 30. Tham số và hành vi được mô tả trong [Python `Connection.backup`](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup).

Ví dụ dùng `autocommit=True` để không giữ transaction ngầm giữa các thao tác của lớp bảo trì. Khi cần nhiều truy vấn đọc cùng một góc nhìn, ta sẽ dùng `BEGIN` và `ROLLBACK` bằng SQL một cách tường minh. `closing(...)` đóng kết nối kể cả khi có lỗi; chỉ dùng `with connection:` không có nghĩa tự đóng kết nối. Nguồn mở bằng URI `mode=ro` cũng không tự tạo database mới; xem [Python về URI SQLite](https://docs.python.org/3.12/library/sqlite3.html#how-to-work-with-sqlite-uris).

### Kiểm tra và thu biểu diễn logic có thứ tự

```python
def inspect_database(path: Path) -> dict:
    with closing(open_readonly(path)) as con:
        con.execute("BEGIN")
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchall()
            if integrity != [("ok",)]:
                raise ValueError(f"Kiểm tra toàn vẹn không đạt: {integrity}")

            fk_errors = con.execute("PRAGMA foreign_key_check").fetchall()
            if fk_errors:
                raise ValueError(f"Quan hệ khóa ngoại không đạt: {fk_errors}")

            app_id = con.execute("PRAGMA application_id").fetchone()[0]
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if (app_id, version) != (APP_ID, SCHEMA_VERSION):
                raise ValueError("Không đúng định dạng hoặc phiên bản bài tập")

            schema = con.execute("""
                SELECT type, name, tbl_name, sql
                FROM sqlite_schema
                WHERE name NOT GLOB 'sqlite_*'
                ORDER BY type, name
            """).fetchall()
            projects = con.execute("""
                SELECT id, name
                FROM projects
                ORDER BY id
            """).fetchall()
            tasks = con.execute("""
                SELECT id, project_id, title, status, due_date
                FROM tasks
                ORDER BY id
            """).fetchall()
            by_status = dict(con.execute("""
                SELECT status, COUNT(*)
                FROM tasks
                GROUP BY status
                ORDER BY status
            """).fetchall())

            # JSON biểu diễn tuple thành array; dùng list ngay từ đầu để
            # so sánh với dữ liệu đọc lại từ manifest không lệch kiểu chứa.
            return {
                "application_id": app_id,
                "user_version": version,
                "schema": [list(row) for row in schema],
                "projects": [list(row) for row in projects],
                "tasks": [list(row) for row in tasks],
                "counts": {
                    "projects": len(projects),
                    "tasks": len(tasks),
                    "by_status": by_status,
                },
            }
        finally:
            # Kết thúc transaction đọc, kể cả nhánh phát hiện lỗi.
            con.execute("ROLLBACK")


def logical_sha256(snapshot: dict) -> str:
    payload = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def require_equal(expected: dict, actual: dict, label: str) -> None:
    keys = sorted(set(expected) | set(actual))
    changed = [key for key in keys if expected.get(key) != actual.get(key)]
    if changed:
        raise ValueError(f"{label}: khác các mục {', '.join(changed)}")
```

`integrity_check` kiểm tra cấu trúc và tính nhất quán ở mức SQLite, nhưng không phát hiện lỗi khóa ngoại; vì vậy cần `foreign_key_check` riêng. Kiểm tra khóa ngoại đạt khi không trả về dòng nào. Không dùng `quick_check` rồi mặc nhiên tuyên bố đã kiểm tra tương đương mọi nội dung của `integrity_check`. Xem [SQLite PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) và [foreign_key_check](https://www.sqlite.org/pragma.html#pragma_foreign_key_check).

Hàm thu toàn bộ dữ liệu phù hợp với fixture nhỏ. Nó không phải bộ so sánh tổng quát cho mọi schema SQLite:

- Hai bảng và danh sách cột được viết rõ, không lấy `SELECT *` rồi phụ thuộc thứ tự cột ngầm định.
- Từng tập hàng có `ORDER BY id`. Không có `ORDER BY`, thứ tự trả về không phải hợp đồng để so sánh.
- `None` được JSON ghi thành `null`; tiêu đề tiếng Việt vẫn được mã hóa UTF-8.
- Schema bao gồm bảng và index do ứng dụng tạo; loại trừ đối tượng nội bộ có tên bắt đầu bằng `sqlite_`. Fixture không dùng `AUTOINCREMENT`, nên không cần so sánh trạng thái `sqlite_sequence`.
- Với hai schema được tạo độc lập nhưng tương đương ngữ nghĩa, chuỗi SQL định nghĩa có thể khác khoảng trắng. Ở đây mục tiêu là bản sao từ cùng một gói, nên so sánh chặt chuỗi schema là có chủ đích, không phải phép chứng minh hai schema bất kỳ tương đương.
- Khi mở rộng database, phải bổ sung bảng và trạng thái liên quan vào phép đối chiếu. Với dữ liệu lớn, cần đọc theo lô và giữ snapshot đọc ổn định thay vì đưa toàn bộ vào bộ nhớ.

### Tạo gói sao lưu và công bố sau kiểm tra

```python
def utc_now_text() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_backup(source: Path, package_dir: Path) -> Path:
    source = source.resolve(strict=True)
    # Thư mục cha đã có trong vùng học tập. Không tái dùng package_dir cũ.
    package_dir.mkdir(parents=False, exist_ok=False)
    started = utc_now_text()
    database = package_dir / "tasks.db"

    copy_main_to_new(source, database)
    snapshot = inspect_database(database)
    manifest = {
        "format_version": 1,
        "backup_id": package_dir.name,
        "started_utc": started,
        "completed_utc": utc_now_text(),
        "sqlite_version": sqlite3.sqlite_version,
        "logical_sha256": logical_sha256(snapshot),
        "snapshot": snapshot,
    }

    with (package_dir / "manifest.json").open("x", encoding="utf-8") as file:
        json.dump(manifest, file, ensure_ascii=False, indent=2)
        file.write("\n")
    with (package_dir / "READY").open("x", encoding="utf-8") as file:
        file.write("READY\n")
    return package_dir
```

Manifest ở đây chứa toàn bộ snapshot để người học tìm khác biệt theo từng hàng. Đây là lựa chọn cho dữ liệu giả nhỏ, không phải khuyến nghị ghi toàn bộ dữ liệu người dùng vào log. `logical_sha256` là dấu vân tay của biểu diễn JSON theo quy ước trên, không phải SHA-256 của byte trong tệp `.db`.

Nếu phát sinh ngoại lệ trước khi ghi xong `READY`, không báo thành công. Giữ thư mục chưa hoàn tất để nhận diện lỗi; một lượt thử lại phải dùng tên mới. Không bắt mọi ngoại lệ rồi vẫn trả mã thoát 0. Các trường thời gian là thời gian thực hiện của chương trình khi người học chạy trong vùng giả lập, không gán sẵn một thời gian thành công trong mã.

### Phục hồi vào đích chưa tồn tại và kiểm tra lại

```python
def restore_isolated(package_dir: Path, restore_dir: Path) -> Path:
    package_dir = package_dir.resolve(strict=True)
    if (package_dir / "READY").read_text(encoding="utf-8") != "READY\n":
        raise ValueError("Gói chưa có dấu hoàn tất hợp lệ")

    with (package_dir / "manifest.json").open(encoding="utf-8") as file:
        manifest = json.load(file)
    if manifest.get("format_version") != 1:
        raise ValueError("Không hỗ trợ phiên bản manifest này")
    if manifest.get("backup_id") != package_dir.name:
        raise ValueError("Mã gói không khớp thư mục đã chọn")

    expected = manifest["snapshot"]
    if logical_sha256(expected) != manifest["logical_sha256"]:
        raise ValueError("Dấu vân tay không khớp nội dung manifest")

    backup_database = package_dir / "tasks.db"
    current_backup = inspect_database(backup_database)
    require_equal(expected, current_backup, "Gói sao lưu không khớp manifest")

    # Bị từ chối nếu restore_dir đã tồn tại, kể cả thư mục rỗng.
    restore_dir.mkdir(parents=False, exist_ok=False)
    restored_database = restore_dir / "tasks.db"
    copy_main_to_new(backup_database, restored_database)
    restored = inspect_database(restored_database)
    require_equal(expected, restored, "Dữ liệu phục hồi không khớp")
    return restored_database
```

Nhờ yêu cầu thư mục mới, truyền nhầm thư mục `source/` đã tồn tại sẽ dừng trước khi ghi đích. Trong phạm vi thư mục học tập không có bên ghi đồng thời, cách này cũng tránh dùng lại một tệp đích từ lần thử trước. Không thêm tùy chọn ghi đè chỉ để bỏ qua lỗi này.

Khâu tích hợp CLI cần chuyển `FileExistsError`, `FileNotFoundError`, lỗi JSON, `sqlite3.Error`, `TimeoutError` và lỗi đối chiếu thành thông báo thất bại cùng mã thoát khác 0. Chỉ in đường dẫn bản phục hồi khi hàm trả về thành công. Đây là lớp chức năng tham khảo, chưa bao gồm `argparse`, giao diện xác nhận, gói cài đặt hay một cơ chế thay thế database của ứng dụng.

### Phân tích thiết kế và nhánh ngoại lệ của sản phẩm

1. **Lập chuẩn từ bản sao, không từ nguồn biến động:** `create_backup` hoàn tất sao chép rồi mới thu snapshot và manifest. Nhờ vậy bộ dữ liệu chuẩn dùng để đối chiếu thuộc chính gói `demo-001`, không ghép kết quả của nhiều thời điểm đọc nguồn.
2. **Tách điều kiện hoàn tất khỏi sự có mặt của tệp:** `READY` ghi cuối cùng và vẫn phải kiểm lại manifest khi đọc. Có `tasks.db` đơn lẻ không biến một lượt dở dang thành gói hợp lệ.
3. **Đích mới thay cho ghi đè:** `restore_isolated` kiểm gói trước, sau đó mới yêu cầu thư mục `trial-001` chưa tồn tại. Một lỗi phục hồi không thay đổi nguồn fixture hay một bản ứng viên cũ.
4. **So logic có phạm vi rõ ràng:** snapshot chứa schema, từng hàng của cả hai bảng và số liệu tổng hợp. Phân bố trạng thái giúp giải thích kết quả, nhưng phép so hàng mới phát hiện đổi tiêu đề mà số hàng không đổi; không tuyên bố thuật toán bao phủ bảng ngoài fixture.

**Ngoại lệ cụ thể:** nếu `trial-001/` đã tồn tại dù rỗng, đầu ra dự kiến là thất bại ở bước tạo đích, mã thoát CLI khác 0 và không có thông báo `PASS_ISOLATED`. Không xóa thư mục để tiếp tục; một lượt khác phải dùng tên mới. Nếu bản sao không khớp manifest, dừng sớm hơn, trước khi tạo thư mục phục hồi. Nhánh thành công chỉ kết thúc khi bộ bằng chứng mục 6 khớp; không bao gồm đổi cấu hình ứng dụng sang bản ứng viên.

## 6. Đối chiếu sau phục hồi: từ tổng hợp đến từng hàng

### Bộ bằng chứng cần ghi nhận

Với gói `demo-001` từ fixture cố định, báo cáo **dự kiến** có thể là:

```text
backup_id: demo-001
restore_target: /tmp/taskcli-lesson-example/restores/trial-001/tasks.db
integrity_check: ok
foreign_key_check: 0 violations
application_id: 1413567307
user_version: 1
projects: 2
tasks: 6
status_counts: doing=1, done=2, todo=3
schema_equal: true
projects_equal: true
tasks_equal: true
result: PASS_ISOLATED
```

Đây không phải đầu ra đã đo. Không tự điền chuỗi hash minh họa rồi coi nó là giá trị chuẩn. Hash chuẩn phải được tính từ snapshot của gói thực sự được tạo trong lượt học tập.

Khi cần giải thích khác biệt, báo rõ nhóm nào lệch rồi đối chiếu khóa chính và cột:

| Tình huống giả định | Số hàng | Có được chấp nhận không? |
|---|---|---|
| Thiếu công việc ID 6 | Đích còn 5 | Không, thiếu khóa và dữ liệu |
| Đổi `doing` của ID 3 thành `done` | Vẫn 6 | Không, khác trạng thái và phân bố |
| Đổi tiêu đề ID 1 nhưng không đổi trạng thái | Vẫn 6, phân bố vẫn đúng | Không, chỉ so số lượng sẽ bỏ lọt lỗi |
| Đổi `NULL` của ID 4 thành chuỗi rỗng | Vẫn 6 | Không, khác giá trị nghiệp vụ |
| Nguồn đã thêm ID 7 sau khi gói được tạo | Gói và đích vẫn 6 | Có thể đạt đối chiếu gói, nhưng phải nói rõ mốc dữ liệu |

Phân biệt “khớp bản sao” với “đúng thời điểm mong muốn”. Nếu người học chọn nhầm một gói cũ hoàn chỉnh, toàn bộ phép kiểm tra kỹ thuật có thể đạt nhưng yêu cầu thời điểm dữ liệu vẫn sai. Mã gói và thông tin thời gian cần được kiểm tra trước, không đợi đến sau phục hồi.

### Truy vấn nghiệp vụ trên bản cách ly

Ngoài so sánh từng hàng, kiểm tra cách CLI sử dụng quan hệ dự án–công việc. Chỉ trỏ truy vấn tới database đã phục hồi trong vùng cách ly:

```sql
SELECT t.id, p.name AS project_name, t.title, t.status, t.due_date
FROM tasks AS t
JOIN projects AS p ON p.id = t.project_id
ORDER BY t.id;
```

Với fixture, truy vấn phải có 6 dòng. Dòng ID 3 phải hiển thị dự án `Vườn giấy`, tiêu đề `Viết hướng dẫn`, trạng thái `doing`, hạn `2030-05-12`. Các dòng ID 4 và 6 vẫn có hạn `NULL`. Kiểm tra thêm chức năng liệt kê/lọc của CLI với cấu hình database chỉ rõ bản cách ly; việc một truy vấn SQL đơn lẻ thành công chưa chứng minh CLI đã trỏ đúng tệp.

Không chạy thêm migration trước lượt đối chiếu ban đầu: migration có thể làm schema khác gói sao lưu một cách có chủ đích và che khuất câu hỏi liệu phục hồi có đúng hay không. Nếu muốn nghiên cứu migration, dùng một bản ứng viên mới và một mục tiêu kiểm thử riêng sau khi đã ghi nhận kết quả phục hồi.

### Vì sao không lấy hash tệp làm tiêu chí duy nhất?

Hash byte hữu ích khi kiểm tra việc chuyển một tệp đóng, bất biến có giữ nguyên byte hay không. Tuy nhiên, tệp database khác bố trí vật lý hoặc metadata có thể chứa cùng dữ liệu logic; cách đóng gói WAL cũng ảnh hưởng việc chọn đúng tập tệp cần xét. Đối với bài này, tiêu chí chính là schema và dữ liệu logic, kèm kiểm tra toàn vẹn.

Ngược lại, dấu vân tay logic chỉ bao phủ những gì đã đưa vào snapshot. Bỏ quên một bảng thì hash cũng không kiểm tra được bảng đó. Manifest cùng bản sao còn không tự chứng minh rằng người tạo đã chọn đúng nguồn; vì vậy fixture, đường dẫn và mã gói vẫn là các bằng chứng riêng cần xác nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Không mở được nguồn rồi đổi sang cách mở tự tạo tệp | Gõ sai đường dẫn hoặc thiếu quyền có thể bị che bởi một database rỗng vừa tạo | Xác nhận đường dẫn giả lập và quyền; giữ `resolve(strict=True)` cùng `mode=ro`, dừng nếu không mở được |
| Tái dùng thư mục gói hoặc đích đã tồn tại | Dữ liệu từ lượt trước có thể bị ghi đè hoặc bị nhầm là đầu ra lượt mới | Giữ `exist_ok=False`; từ chối lượt này và chọn mã lượt mới, không xóa tự động |
| Chờ khóa hoặc vượt ngân sách nhưng vẫn chờ vô hạn | Transaction ghi dài làm lượt sao chép không hoàn tất trong ngân sách | Không công bố gói hoàn tất; khi transaction giả lập đã kết thúc, thiết kế lại lượt với mã mới, không bỏ giới hạn để che lỗi |
| Ghi `READY` dù có lỗi hết dung lượng hoặc I/O | Gói dở dang bị nhận nhầm là đã hoàn tất | Để ngoại lệ chặn bước công bố; ghi nhận thất bại và kiểm tra môi trường học tập trước lượt mới |
| Có `.db` nhưng thiếu `READY` hoặc JSON lỗi vẫn đem phục hồi | Chỉ xét sự tồn tại tệp bỏ qua trạng thái gói và chuẩn đối chiếu | Từ chối gói chưa hoàn tất/không hợp lệ; kiểm đủ database, JSON hợp lệ và `READY` thay vì đoán |
| Bỏ qua kết quả `integrity_check` không phải đúng một dòng `ok` | Công cụ đã phát hiện vấn đề toàn vẹn; so số hàng không làm vấn đề biến mất | Dừng và giữ bản sao để đối chiếu, không gọi kết quả là phục hồi đạt |
| Chấp nhận dòng lỗi `foreign_key_check` vì toàn vẹn đã `ok` | `integrity_check` không thay thế kiểm tra khóa ngoại, quan hệ dự án–công việc vẫn có thể sai | Yêu cầu `foreign_key_check` không có dòng lỗi; có dòng thì dừng, không tắt kiểm tra để đi tiếp |
| Sửa `user_version` hoặc `application_id` cho qua kiểm tra | Sai gói hoặc không tương thích định dạng bị che đi, schema thực không được chứng minh đúng | Chọn lại đúng gói/phiên bản; không sửa nhãn, không chạy migration trước đối chiếu ban đầu |
| Số hàng đúng nên bỏ qua tiêu đề hoặc `NULL` khác nhau | Thống kê tổng hợp không bao phủ từng cột, dẫn đến báo đạt sai | So `projects` và `tasks` có thứ tự theo khóa, chỉ rõ khóa/cột lệch; không sửa dữ liệu hoặc báo cáo để ép khớp |
| Nguồn mới hơn gói nhưng kết luận đã lấy lại mọi thay đổi | Nhầm mốc dữ liệu mong muốn với tính đúng của thao tác phục hồi | Kiểm mã gói và khoảng thời gian; kết luận chỉ khớp gói đã chọn, đánh giá lại mốc trước một lượt khác |

Ghi nhật ký tối thiểu gồm mã lượt, mã gói, giai đoạn thất bại, đường dẫn giả lập, thời gian bắt đầu–kết thúc và thông báo lỗi. Không ghi `PASS_ISOLATED` trong khối dọn dẹp `finally`, vì khối đó cũng chạy sau ngoại lệ.

Một bản sao nằm cạnh nguồn trên cùng thiết bị chỉ giúp ích cho việc hoàn tác lỗi logic trong phạm vi hẹp, không tự giải quyết sự cố mất thiết bị. Chiến lược lưu giữ và vị trí lưu là vấn đề riêng; trước hết phải chứng minh được một gói có thể phục hồi đúng trong vùng cách ly. Bài học dừng ở đó, không thực hiện chuyển đổi database đang dùng.

## Bài thực hành

Các bài độc lập dùng dữ kiện tĩnh, chỉ viết thiết kế và bằng chứng kỳ vọng. Không tạo database, không chạy mã, không thực hiện sao lưu/phục hồi hay chạy ca kiểm thử; không sửa hoặc làm hỏng bất kỳ database nào.

1. **Lập luồng cơ bản.** Nguồn là fixture đã commit gồm 2 dự án, 6 công việc; các thư mục cha đã có, `demo-001/` và `trial-001/` chưa tồn tại, không có bên ghi đồng thời. Vẽ luồng tạo gói `demo-001` rồi phục hồi vào `trial-001`. Đầu ra: một sơ đồ ghi rõ nguồn của manifest, thời điểm ghi `READY`, tối thiểu ba điểm dừng khi lỗi, và điều kiện cuối để ghi `PASS_ISOLATED`.
2. **Chặn nguồn bị gõ sai.** Đường dẫn được nhập là `soruce/tasks.db`, tệp này không tồn tại; nguồn được định danh trong kế hoạch là `source/tasks.db`. Viết bảng ba cột “cách mở / điều có thể xảy ra / kết luận phải đưa ra”, so sánh kết nối cho phép tạo mới với `open_readonly`. Giải thích thêm vì sao một database khác có cùng `application_id` và `user_version` vẫn chưa đủ chứng minh chọn đúng nguồn. Không mở tệp để thử.
3. **Kết luận đúng mốc dữ liệu.** Gói `demo-001` chứa ID 1–6; sau khi tạo xong gói, nguồn được thêm ID 7. Bản ứng viên có 6 công việc, khớp schema, manifest và từng hàng của gói. Đầu ra: một câu kết luận đạt có giới hạn và một câu trả lời cho yêu cầu “cần cả ID 7”, không khẳng định đã lấy lại mọi thay đổi mới nhất.
4. **Phát hiện lỗi bị thống kê che khuất.** Xét độc lập một bản ứng viên có 6 công việc, phân bố `todo=3`, `doing=1`, `done=2`, khóa ngoại hợp lệ, schema giữ nguyên; riêng tiêu đề ID 1 là `Chọn màu bìa mới` thay vì `Chọn màu bìa`. Đầu ra: bảng đạt/không đạt dự kiến cho số hàng, phân bố, toàn vẹn, khóa ngoại, đối chiếu `tasks` và hash logic; chỉ rõ khóa/cột phải báo lệch. Không cần và không được bịa giá trị hash cụ thể.
5. **Thiết kế bảng nghiệm thu tổng hợp.** Bảy ca độc lập là: gói hoàn chỉnh khớp fixture; thiếu `READY`; manifest không đọc được do JSON lỗi; `trial-001/` đã tồn tại; bản sao có `user_version=2` thay vì 1; manifest giữ dữ liệu chuẩn nhưng bản sao khác tiêu đề ID 1; lỗi I/O khi tạo gói trước khi ghi `READY`. Các điều kiện không được nêu đều hợp lệ. Đầu ra: bảng ghi giai đoạn dừng, mã thoát dự kiến (`0` hoặc `khác 0`), có được công bố thành công hay không và cách xử lý bằng chứng. Đây chỉ là bảng kỳ vọng, không viết hay chạy kiểm thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Luồng:** nguồn chỉ đọc → Backup API tới gói mới → đóng kết nối sao chép → kiểm tra toàn vẹn/định dạng → thu snapshot có thứ tự từ bản sao → ghi manifest → ghi `READY` → kiểm lại gói → Backup API tới đích cách ly mới → kiểm tra đích và đối chiếu → `PASS_ISOLATED`. Lỗi sao chép, kiểm tra toàn vẹn và đối chiếu dữ liệu đều chặn thành công; lỗi manifest cũng không được đi tới công bố. Thứ tự này làm chuẩn đối chiếu thuộc chính bản sao đã kiểm tra, không phải nguồn có thể thay đổi.
2. **Bảng so sánh:**

   | Cách mở | Điều có thể xảy ra | Kết luận phải đưa ra |
   |---|---|---|
   | Cho phép tạo mới tại đường dẫn gõ sai | Nếu thư mục cha tồn tại và có quyền, xuất hiện một database rỗng thay vì lỗi không có nguồn | Không coi việc kết nối thành công là bằng chứng đã chọn đúng fixture |
   | `open_readonly` | `resolve(strict=True)` chặn đường dẫn không tồn tại; URI `mode=ro` không âm thầm tạo nguồn mới | Báo nguồn không hợp lệ, dừng lượt; xác nhận lại đường dẫn trong kế hoạch |

   Kiểm tra nhãn ứng dụng, phiên bản và các bảng giúp loại database sai định dạng. Một nguồn cùng định dạng nhưng sai dữ liệu vẫn cần fixture và định danh nguồn được xác nhận riêng, vì các nhãn không xác nhận danh tính từng hàng.
3. **Kết luận:** “Bản phục hồi cách ly khớp gói `demo-001` gồm sáu công việc; thay đổi ID 7 sau mốc của gói không nằm trong lần phục hồi này.” Nếu cần cả ID 7, gói này không đáp ứng mốc dữ liệu mong muốn; cần một gói khác có bằng chứng chứa ID 7 và một lượt đối chiếu độc lập. Không sửa bản ứng viên bằng tay rồi gọi đó là kết quả phục hồi nguyên gói.
4. **Kỳ vọng:**

   | Kiểm tra | Kết quả dự kiến | Vì sao |
   |---|---|---|
   | Số hàng | Đạt | Vẫn 6 hàng |
   | Phân bố trạng thái | Đạt | Không có trạng thái nào đổi |
   | Toàn vẹn | Có thể đạt | Đổi một tiêu đề hợp lệ không nhất thiết làm hỏng cấu trúc SQLite |
   | Khóa ngoại | Đạt theo dữ kiện | Không đổi quan hệ dự án–công việc |
   | Đối chiếu `tasks` | Không đạt | Khóa `id=1`, cột `title` khác giá trị chuẩn |
   | Hash logic | Dự kiến khác | Biểu diễn snapshot gồm tiêu đề đã đổi; hash không chỉ dựa vào số lượng |

   Vì vậy số hàng, phân bố và kiểm tra toàn vẹn có thể đều đạt mà đối chiếu dữ liệu vẫn thất bại. Kết luận phục hồi không đạt không cần dựa duy nhất vào hash: đã có khác biệt từng cột để giải thích.
5. **Bảng nghiệm thu tĩnh:**

   | Ca | Giai đoạn dừng hoặc kết thúc | Mã thoát dự kiến | Công bố thành công? | Xử lý bằng chứng |
   |---|---|---|---|---|
   | Gói hoàn chỉnh, mọi kiểm tra đạt | Sau kiểm tra và đối chiếu đích | `0` | Có, chỉ `PASS_ISOLATED` | Ghi mã gói, đích cách ly và kết quả kiểm tra |
   | Thiếu `READY` | Kiểm điều kiện gói, trước tạo đích | Khác `0` | Không | Ghi thiếu dấu hoàn tất, giữ nguyên gói |
   | JSON manifest lỗi | Đọc manifest, trước tạo đích | Khác `0` | Không | Ghi lỗi định dạng, không đoán dữ liệu chuẩn |
   | Đích đã tồn tại | Yêu cầu tạo thư mục đích mới | Khác `0` | Không | Giữ nguyên đích cũ, lượt khác dùng mã mới |
   | `user_version=2` | Kiểm định dạng bản sao trước phục hồi | Khác `0` | Không | Ghi sai phiên bản, không sửa nhãn cho qua |
   | Bản sao khác tiêu đề ID 1 | Đối chiếu bản sao với manifest | Khác `0` | Không | Ghi nhóm `tasks` lệch, giữ nguyên dữ liệu, chưa tạo đích |
   | I/O lỗi khi tạo gói trước `READY` | Sao lưu chưa hoàn tất | Khác `0` | Không | Giữ lượt dở dang không có `READY`, ghi giai đoạn lỗi |

   Chỉ ca đầy đủ và mọi kiểm tra đạt mới có mã thoát 0. Các mã lỗi số cụ thể do lớp CLI quy định vì mã tham khảo chưa có phần đó; không ghi đè đích cũ hoặc công bố bản phục hồi dùng được chỉ để hoàn tất bảng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `integrity_check` trả `ok` không chứng minh đã khôi phục đúng dữ liệu nghiệp vụ?
2. Trong lời gọi `source.backup(destination)`, `pages=128` đếm gì và có nghĩa sao chép 128 công việc không?
3. Nếu đã có `READY`, tại sao lúc đọc vẫn phải kiểm manifest và database trong gói?
4. Hash logic và hash byte của tệp `.db` trả lời hai câu hỏi khác nhau như thế nào?
5. Khi dùng `autocommit=True`, vì sao `inspect_database` vẫn dùng `BEGIN` rồi `ROLLBACK` cho nhiều truy vấn đọc?
6. Một ứng viên đạt `PASS_ISOLATED` có đồng nghĩa CLI đang hoạt động đã chuyển sang ứng viên đó không? Vì sao không chạy migration trước đối chiếu ban đầu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `integrity_check` kiểm tra cấu trúc và tính nhất quán ở mức SQLite, không biết hàng nào đáng lẽ phải có. Xóa nhầm nhưng commit hợp lệ vẫn có thể trả `ok`; còn cần kiểm khóa ngoại riêng và so schema/từng hàng với gói đúng mốc.
2. `pages` đếm trang database mỗi bước backup, không đếm hàng ứng dụng. Một trang có thể chứa dữ liệu theo bố trí lưu trữ của SQLite, nên không suy số công việc từ giá trị này.
3. `READY` chỉ ghi nhận trình tự công bố dự kiến, không xác nhận ba tệp luôn nguyên vẹn hay cùng nhau bền vững sau mọi sự cố. Kiểm lại manifest và database ngăn dùng gói thiếu, không đọc được hoặc không còn khớp dữ liệu chuẩn.
4. Hash byte xét nội dung byte của tệp đã chọn; hash logic xét biểu diễn schema/dữ liệu đã đưa vào snapshot. Hai tệp khác bố trí vật lý có thể cùng dữ liệu logic, và bảng bị bỏ khỏi snapshot sẽ không được hash logic kiểm tra.
5. Các truy vấn tách rời có thể nhìn các trạng thái khác nhau nếu có bên ghi. Transaction đọc tường minh giữ cùng một góc nhìn; `ROLLBACK` ở đây kết thúc transaction chỉ đọc, không phải hoàn tác dữ liệu ứng dụng đã commit.
6. Không. Đây chỉ là chứng nhận ứng viên trong vùng cách ly, chưa có thao tác chuyển cấu hình hay thay database đang dùng. Migration có thể đổi schema/dữ liệu có chủ đích trước khi ta chứng minh phục hồi khớp gói; nếu nghiên cứu migration thì dùng bản ứng viên khác và mục tiêu riêng sau đối chiếu ban đầu.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát thiết kế và bộ bằng chứng dự kiến của bài, không yêu cầu thực hiện thao tác database.

- [ ] Đường dẫn nguồn trỏ đúng fixture do người học quản lý; kế hoạch mở nguồn chỉ đọc và không tự tạo tệp khi sai tên.
- [ ] Phạm vi ghi rõ chỉ schema `main`, hai bảng `projects`/`tasks`, phiên bản 1 và không có thành phần ngoài database cần phục hồi.
- [ ] Thiết kế dùng đúng chiều Backup API và không sao chép thô mỗi tệp `.db` đang thay đổi, không xóa WAL/journal.
- [ ] Gói và đích cách ly là hai thư mục lượt mới; nhánh đích tồn tại dẫn tới từ chối, không ghi đè nguồn hay đích cũ.
- [ ] Manifest lấy từ bản sao đã đóng kết nối ghi và kiểm tra; `READY` chỉ được ghi sau manifest thành công.
- [ ] Điều kiện đọc gói yêu cầu đủ tệp, JSON hợp lệ, mã gói đúng và nội dung bản sao khớp manifest trước tạo đích.
- [ ] Bằng chứng đích dự kiến yêu cầu `integrity_check` đúng một dòng `ok`, khóa ngoại không lỗi và hai nhãn định dạng đúng.
- [ ] Đối chiếu bao phủ schema, index ứng dụng và từng cột của cả hai bảng với thứ tự ổn định; không chỉ dựa `COUNT(*)`.
- [ ] Bộ kỳ vọng giữ nguyên tiếng Việt, `NULL` ở ID 4/6 và nhận diện được đổi tiêu đề dù thống kê vẫn đúng.
- [ ] Tất cả nhánh lỗi chặn thông báo thành công, giữ bằng chứng và yêu cầu mã lượt mới nếu cần thử lại; không ghi thành công trong `finally`.
- [ ] Kết luận nêu mã gói, mốc dữ liệu, đích cách ly; không hứa lấy lại thay đổi ngoài gói hay tự chuyển database ứng dụng.
- [ ] Báo cáo được ghi rõ là kỳ vọng chưa chạy; không điền hash, thời gian hoặc kết quả đo giả làm bằng chứng thực nghiệm.

## Tổng kết

Tiêu chí hoàn thành bài là trình bày được **gói nào**, **được tạo bằng cơ chế nhất quán nào**, **phục hồi vào đâu**, và **bằng chứng dữ liệu khớp là gì**. “Đã copy xong tệp” không phải tiêu chí thay thế. Kết quả cách ly đạt cũng không tự giải quyết lưu giữ ngoài thiết bị hay chuyển đổi ứng dụng đang hoạt động.

## Tài liệu tham khảo

- [SQLite Online Backup API](https://www.sqlite.org/backup.html): tra cách tạo bản sao nhất quán qua API và quan hệ giữa kết nối nguồn với kết nối đích.
- [Python 3.12: Connection.backup](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup): tra chiều gọi, `pages`, callback tiến độ và `sleep` của giao diện Python dùng trong mã tham khảo.
- [SQLite Write-Ahead Logging](https://www.sqlite.org/wal.html): tra vai trò của WAL và lý do tệp database chính không phải lúc nào cũng đại diện đủ dữ liệu đã commit khi đang hoạt động.
- [SQLite PRAGMA](https://www.sqlite.org/pragma.html): tra `integrity_check`, `foreign_key_check`, `application_id` và `user_version` để phân biệt các lớp kiểm tra.
- [SQLite Transactions](https://www.sqlite.org/lang_transaction.html): tra transaction đọc, snapshot và cách kết thúc transaction dùng cho nhóm truy vấn đối chiếu.
- [Python 3.12: SQLite URI](https://docs.python.org/3.12/library/sqlite3.html#how-to-work-with-sqlite-uris): tra kết nối bằng URI và chế độ `mode=ro` để tránh âm thầm tạo nguồn không tồn tại.
