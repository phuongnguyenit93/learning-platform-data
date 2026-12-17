# Xây dựng công cụ theo dõi công việc cá nhân bằng CLI và SQLite

> **Trọng tâm bài học:** Thiết kế CLI theo dõi công việc với hợp đồng rõ cho thêm, sửa, hoàn thành, liệt kê, lọc và xóa theo ID. **Nguyên tắc cốt lõi:** Kiểm tra đối số trước khi mở tệp, bind giá trị riêng khỏi cấu trúc SQL và chỉ công bố thành công sau khi giao dịch đã commit.

## Mục tiêu học tập

- Thiết kế hợp đồng lệnh con, tùy chọn và mã thoát nhất quán cho công cụ theo dõi công việc.
- Phân biệt bỏ qua trường sửa, đặt ngày mới và xóa ngày bằng giá trị NULL.
- Áp dụng placeholder cho dữ liệu và bảng lựa chọn cố định cho cấu trúc sắp xếp.
- Giải thích ranh giới commit, rollback và đóng kết nối trong một lệnh CLI.
- Suy luận đầu ra của bộ lọc kết hợp, lệnh hoàn thành lặp lại và ID không tồn tại từ dữ liệu tổng hợp.

Một công cụ dòng lệnh hữu ích cần làm được nhiều hơn việc nhận chuỗi rồi ghi xuống đĩa: nó phải hiểu yêu cầu, kiểm tra dữ liệu, lưu thay đổi nhất quán và báo đúng kết quả. Trong chương **Dự án CLI SQLite**, ta thiết kế `tasker`, một ứng dụng Python quản lý công việc của chính người dùng trên máy cá nhân.

Bài học thuộc phạm vi **PYTHON_APPLICATION_DEVELOPMENT**: đi từ giao diện CLI đến lớp lưu trữ, tổ chức luồng xử lý và chuẩn bị một ứng dụng nhỏ để có thể kiểm thử, đóng gói về sau. Dự án này không cần API, máy chủ web hay tác vụ nền. Tập trung vào một lát cắt hoàn chỉnh trước khi mở rộng sang các kiểu ứng dụng đó.

> Toàn bộ tên việc, ngày tháng, tên tệp và kết quả bên dưới là dữ liệu học tập tổng hợp. Mã và lệnh chỉ là ví dụ để đọc, cùng kết quả dự kiến để đối chiếu; không phải bản ghi đã chạy hay bằng chứng kiểm thử. Phạm vi là tệp SQLite mới dành riêng cho bài tập, không phải dữ liệu hoặc cơ sở dữ liệu của người khác.

## 1. Sản phẩm cần có và kiến thức đầu vào

Sau bài học, người học có thể giải thích và hiện thực một CLI có các khả năng:

- Thêm việc mới, nhận lại mã định danh do cơ sở dữ liệu cấp.
- Sửa tiêu đề, đặt hoặc bỏ hạn hoàn thành mà không làm mất trường không được sửa.
- Đánh dấu hoàn thành; gọi lại lệnh này không tạo thêm việc và không báo lỗi giả.
- Liệt kê, kết hợp bộ lọc trạng thái, một phần tiêu đề và hạn công việc.
- Xóa một việc theo ID với lựa chọn xác nhận rõ ràng để khép kín CRUD.
- Phân biệt lỗi cú pháp lệnh, lỗi nghiệp vụ và lỗi lưu trữ; không báo thành công trước khi giao dịch được xác nhận.

Cần biết hàm, ngoại lệ, `with`, danh sách, từ điển và SQL cơ bản gồm `INSERT`, `SELECT`, `UPDATE`, `DELETE`, `WHERE`, `ORDER BY`.

Ví dụ chọn **Python 3.12 trở lên**, có mô-đun `sqlite3`. Không cần gói bên thứ ba, ORM hoặc tiến trình máy chủ cơ sở dữ liệu. Mốc 3.12 được chọn vì mã truyền rõ `autocommit=False` thay vì phụ thuộc chế độ giao dịch mặc định. Tra cứu API theo [tài liệu `sqlite3` của Python 3.12](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.connect).

## 2. Chốt hợp đồng dòng lệnh trước khi viết SQL

Quy ước gọi chương trình:

```text
python tasker.py [--db PATH] COMMAND [ARGUMENTS]
```

`--db` là tùy chọn của parser gốc, vì vậy trong thiết kế này nó đứng **trước** tên lệnh con. Tùy chọn riêng của một lệnh đứng sau tên lệnh đó.

| Lệnh | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| `add` | `add "Đọc tài liệu Python" --due 2026-06-10` | Thêm việc chưa hoàn thành |
| `edit` | `edit 1 --title "Đọc chương SQLite"` | Chỉ thay tiêu đề của việc số 1 |
| `edit` | `edit 1 --clear-due` | Đặt hạn thành `NULL` |
| `done` | `done 1` | Chuyển việc số 1 sang hoàn thành |
| `list` | `list --status pending --contains "Python"` | Kết hợp hai bộ lọc bằng AND |
| `list` | `list --due-by 2026-06-10 --sort due` | Có hạn không muộn hơn ngày đã cho |
| `delete` | `delete 1 --yes` | Xóa đúng một việc theo ID |

Các quyết định nghiệp vụ của phiên bản đầu:

1. Tiêu đề sau khi chuẩn hóa khoảng trắng phải dài 1–200 ký tự và chỉ chứa ký tự in được. Cho phép trùng tiêu đề vì hai việc có thể mang cùng tên.
2. ID là số nguyên dương trong miền số nguyên 64 bit có dấu; không phải số thứ tự dòng đang hiển thị.
3. Ngày hạn là ngày lịch `YYYY-MM-DD`, không chứa giờ hoặc múi giờ. Không có hạn được lưu bằng `NULL`, không bằng chuỗi rỗng.
4. Mọi việc mới có trạng thái `pending`. Lệnh `done` chuyển sang `done`; gọi lại trả thông báo “đã hoàn thành từ trước”. Bản tối thiểu chưa có lệnh mở lại.
5. Bỏ qua một tùy chọn trong `edit` nghĩa là giữ nguyên trường đó. `--clear-due` mới có nghĩa là xóa hạn.
6. Mặc định `list` lấy cả hai trạng thái, sắp theo ID tăng dần và giới hạn 50 dòng; có thể chọn 1–500 dòng. Đây là giới hạn hiển thị, không phải tổng số việc trong tệp.
7. `--due-by` bao gồm chính ngày mốc và loại các việc không có hạn. Nó không tự động có nghĩa “quá hạn”, cũng không ngầm bỏ việc đã hoàn thành.
8. Không tìm thấy kết quả khi liệt kê là một kết quả hợp lệ. Sửa, hoàn thành hoặc xóa một ID không tồn tại là lỗi nghiệp vụ.

Chuẩn đầu ra giúp dùng CLI trong các quy trình khác:

| Tình huống | Luồng đầu ra | Mã thoát |
|---|---|---:|
| Lệnh thành công, danh sách rỗng, hoặc `done` lặp lại | stdout | 0 |
| Không tìm thấy ID, lỗi truy cập tệp hoặc SQLite | stderr | 1 |
| Sai tham số, ngày không hợp lệ, thiếu nội dung sửa, thiếu `--yes` | stderr | 2 |

`argparse` chịu trách nhiệm phân tích lệnh con và cung cấp trợ giúp; nhóm loại trừ nhau phù hợp với `--due` và `--clear-due`. Đây là cách dùng các cơ chế được mô tả trong [tài liệu `argparse`](https://docs.python.org/3.12/library/argparse.html#sub-commands), không cần tự tách chuỗi `sys.argv`.

## 3. Thiết kế bảng và ý nghĩa dữ liệu

Lược đồ của bản minh họa:

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    due_date TEXT
);
```

| Cột | Vai trò | Lựa chọn thiết kế |
|---|---|---|
| `id` | Nhận diện một việc | Ứng dụng không tự nhập hay sửa ID |
| `title` | Nội dung hiển thị | Không bắt buộc duy nhất |
| `done` | Trạng thái | `0` là chưa xong, `1` là đã xong |
| `due_date` | Ngày hạn tùy chọn | Chuỗi chuẩn hóa hoặc `NULL` |

SQLite không có lớp lưu trữ Boolean hoặc ngày giờ riêng. Thiết kế này chọn số nguyên cho trạng thái và văn bản cho ngày. Đây là lựa chọn của ứng dụng, không phải việc ghi tên cột `due_date` khiến SQLite tự kiểm tra lịch. Xem [kiểu dữ liệu SQLite](https://www.sqlite.org/datatype3.html#boolean_datatype).

`NOT NULL` và `CHECK` giữ một số bất biến ngay tại lớp lưu trữ. Riêng ngày lịch hợp lệ được kiểm tra ở Python. Nếu sau này có đường nhập dữ liệu khác, đường đó cũng phải tuân thủ quy tắc này. `IF NOT EXISTS` chỉ tránh lỗi tạo lại bảng đã có, **không** nâng cấp hoặc xác nhận một bảng cũ tương thích. Xem [ràng buộc khi tạo bảng](https://www.sqlite.org/lang_createtable.html).

Ở đây chọn `AUTOINCREMENT` vì người dùng có thể lưu lại ID từ đầu ra CLI và ứng dụng có lệnh xóa: không muốn ID tự cấp của một việc đã xóa, đã commit, được dùng lại cho một việc mới trong cùng bảng. Đổi lại có thêm chi phí ghi và quản lý. Một ứng dụng không cần tính chất này có thể chỉ dùng `INTEGER PRIMARY KEY`. Dù có `AUTOINCREMENT`, không được giả định ID luôn liên tiếp hoặc bằng số lượng bản ghi. Xem [cơ chế cấp ID của SQLite](https://www.sqlite.org/autoinc.html).

## 4. Luồng xử lý và ranh giới giao dịch

```mermaid
flowchart TD
    A["Đối số CLI"] --> B["Phân tích và kiểm tra giá trị, tổ hợp tham số"]
    B -->|Không hợp lệ| X["stderr, mã 2; chưa mở kết nối"]
    B -->|Hợp lệ| C["Xác định đường dẫn tệp riêng của ứng dụng"]
    C --> D["Mở kết nối, tạo bảng trong giao dịch"]
    D --> E["Xử lý một lệnh, giữ kết quả trong bộ nhớ"]
    E --> F["Commit"]
    C -->|Lỗi tệp| R["Rollback và đóng tài nguyên nếu đã mở"]
    D -->|Lỗi lưu trữ| R
    E -->|Lỗi nghiệp vụ hoặc lưu trữ| R
    F -->|Thất bại| R
    F -->|Thành công| G["Đóng kết nối"]
    G --> H["In kết quả, mã 0"]
    R --> I["stderr, mã 1"]
```

Giữ kết quả trong bộ nhớ rồi mới in sau khi khối giao dịch kết thúc. Nếu ghi dữ liệu hoặc commit thất bại, người dùng phải nhận lỗi thay vì thông báo “đã thêm” không đúng sự thật.

Hai lớp `with` trong mã có trách nhiệm khác nhau:

- `with conn:` quản lý commit/rollback cho giao dịch, không đóng kết nối.
- `closing(...)` bảo đảm gọi `close()` khi rời khối, kể cả khi có lỗi. Xem [`contextlib.closing`](https://docs.python.org/3.12/library/contextlib.html#contextlib.closing).

Với `autocommit=False`, Python quản lý giao dịch theo chế độ PEP 249. Không trộn thêm `BEGIN` thủ công vào ví dụ này. Cách quản lý kết nối và placeholder được quy định trong [hướng dẫn dùng `sqlite3`](https://docs.python.org/3.12/library/sqlite3.html#how-to-use-the-connection-context-manager).

Phiên bản đầu giả định một người dùng chạy từng lệnh ngắn trên tệp cục bộ. SQLite cho phép nhiều kết nối đọc nhưng chỉ một giao dịch ghi tại một thời điểm; không nên giữ giao dịch mở để chờ người dùng trả lời hoặc chờ mạng. Mã để lỗi khóa trở thành thông báo thất bại, không tự thử lại việc ghi một cách mù quáng. Xem [giao dịch SQLite](https://www.sqlite.org/lang_transaction.html#read_transactions_versus_write_transactions).

## 5. Mã minh họa đầy đủ trong một tệp

Ví dụ dưới đây là nội dung minh họa cho `tasker.py`. Nó gộp các phần vào một tệp để người học nhìn được toàn bộ đường đi của một lệnh, nhưng vẫn tách parser, thao tác dữ liệu và trình bày thành các hàm.

Đường dẫn mặc định là `tasks.sqlite3` cạnh tệp chương trình. Khi đưa vào một dự án thực tế, nên cấu hình thư mục dữ liệu người dùng có quyền ghi thay vì giả định thư mục cài đặt ghi được. `--db` cho phép chỉ rõ một tệp thực hành; đường dẫn tương đối được hiểu theo thư mục làm việc hiện tại. Chương trình không tự tạo các thư mục cha còn thiếu.

```python
import argparse
from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import sys


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    due_date TEXT
)
"""

ORDER_BY = {
    "oldest": "id ASC",
    "newest": "id DESC",
    "due": "due_date IS NULL, due_date ASC, id ASC",
}


class TaskError(Exception):
    """Lỗi nghiệp vụ có thể trình bày trực tiếp cho người dùng."""


def text_value(raw):
    value = " ".join(raw.split())
    if not 1 <= len(value) <= 200 or not value.isprintable():
        raise argparse.ArgumentTypeError(
            "cần 1–200 ký tự in được sau khi chuẩn hóa khoảng trắng"
        )
    return value


def task_id(raw):
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("ID phải là số nguyên") from None
    if not 1 <= value <= 2**63 - 1:
        raise argparse.ArgumentTypeError("ID phải nằm trong 1..9223372036854775807")
    return value


def date_value(raw):
    try:
        value = date.fromisoformat(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("ngày phải hợp lệ, dạng YYYY-MM-DD") from None
    if value.isoformat() != raw:
        raise argparse.ArgumentTypeError("ngày phải có đúng dạng YYYY-MM-DD")
    return raw


def limit_value(raw):
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("giới hạn phải là số nguyên") from None
    if not 1 <= value <= 500:
        raise argparse.ArgumentTypeError("giới hạn phải nằm trong 1..500")
    return value


def build_parser():
    parser = argparse.ArgumentParser(
        prog="tasker", description="Theo dõi công việc cá nhân bằng SQLite"
    )
    parser.add_argument(
        "--db", type=Path,
        default=Path(__file__).resolve().with_name("tasks.sqlite3"),
        help="đường dẫn tệp SQLite của ứng dụng",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="thêm việc")
    add.add_argument("title", type=text_value)
    add.add_argument("--due", type=date_value)

    edit = commands.add_parser("edit", help="sửa tiêu đề hoặc hạn")
    edit.add_argument("id", type=task_id)
    edit.add_argument("--title", type=text_value)
    due = edit.add_mutually_exclusive_group()
    due.add_argument("--due", type=date_value)
    due.add_argument("--clear-due", action="store_true")

    done = commands.add_parser("done", help="đánh dấu hoàn thành")
    done.add_argument("id", type=task_id)

    listing = commands.add_parser("list", help="liệt kê và lọc việc")
    listing.add_argument("--status", choices=("all", "pending", "done"), default="all")
    listing.add_argument("--contains", type=text_value)
    listing.add_argument("--due-by", type=date_value)
    listing.add_argument("--sort", choices=tuple(ORDER_BY), default="oldest")
    listing.add_argument("--limit", type=limit_value, default=50)

    delete = commands.add_parser("delete", help="xóa một việc theo ID")
    delete.add_argument("id", type=task_id)
    delete.add_argument("--yes", action="store_true", help="xác nhận xóa vĩnh viễn")
    return parser


def render_rows(rows):
    if not rows:
        return "Không có công việc phù hợp."
    lines = ["ID | Trạng thái | Hạn | Công việc"]
    for row in rows:
        status = "done" if row["done"] else "pending"
        due = row["due_date"] if row["due_date"] is not None else "-"
        lines.append(f'{row["id"]} | {status} | {due} | {row["title"]}')
    return "\n".join(lines)


def list_tasks(conn, args):
    clauses = []
    params = []
    if args.status != "all":
        clauses.append("done = ?")
        params.append(1 if args.status == "done" else 0)
    if args.contains is not None:
        clauses.append("instr(title, ?) > 0")
        params.append(args.contains)
    if args.due_by is not None:
        clauses.append("due_date IS NOT NULL AND due_date <= ?")
        params.append(args.due_by)

    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    order = ORDER_BY[args.sort]
    sql = (
        "SELECT id, title, done, due_date FROM tasks"
        + where + " ORDER BY " + order + " LIMIT ?"
    )
    params.append(args.limit)
    rows = conn.execute(sql, params).fetchall()
    return render_rows(rows)


def execute_command(conn, args):
    if args.command == "add":
        cursor = conn.execute(
            "INSERT INTO tasks (title, due_date) VALUES (?, ?)",
            (args.title, args.due),
        )
        return f"Đã thêm #{cursor.lastrowid}."

    if args.command == "list":
        return list_tasks(conn, args)

    if args.command == "edit":
        assignments = []
        params = []
        if args.title is not None:
            assignments.append("title = ?")
            params.append(args.title)
        if args.due is not None:
            assignments.append("due_date = ?")
            params.append(args.due)
        elif args.clear_due:
            assignments.append("due_date = ?")
            params.append(None)
        params.append(args.id)
        cursor = conn.execute(
            "UPDATE tasks SET " + ", ".join(assignments) + " WHERE id = ?",
            params,
        )
        if cursor.rowcount == 0:
            raise TaskError(f"Không tìm thấy công việc #{args.id}.")
        return f"Đã cập nhật #{args.id}."

    if args.command == "done":
        cursor = conn.execute(
            "UPDATE tasks SET done = 1 WHERE id = ? AND done = 0",
            (args.id,),
        )
        if cursor.rowcount == 1:
            return f"Đã hoàn thành #{args.id}."
        exists = conn.execute(
            "SELECT 1 FROM tasks WHERE id = ?", (args.id,)
        ).fetchone()
        if exists is None:
            raise TaskError(f"Không tìm thấy công việc #{args.id}.")
        return f"Công việc #{args.id} đã hoàn thành từ trước."

    if args.command == "delete":
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (args.id,))
        if cursor.rowcount == 0:
            raise TaskError(f"Không tìm thấy công việc #{args.id}.")
        return f"Đã xóa #{args.id}."

    raise TaskError("Lệnh chưa được hỗ trợ.")


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "edit":
        if args.title is None and args.due is None and not args.clear_due:
            parser.error("edit cần --title, --due hoặc --clear-due")
    if args.command == "delete" and not args.yes:
        parser.error("delete cần --yes để xác nhận xóa vĩnh viễn")

    try:
        db_path = args.db.expanduser().resolve()
        with closing(sqlite3.connect(db_path, timeout=5.0, autocommit=False)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                conn.execute(SCHEMA)
                result = execute_command(conn, args)
    except TaskError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    except sqlite3.Error as exc:
        print(f"Lỗi SQLite: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Lỗi tệp: {exc}", file=sys.stderr)
        return 1

    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Mã không truy cập một dịch vụ bên ngoài và không có thông tin người dùng thật. Nó chỉ thao tác với tệp đã chọn khi người học chủ động sử dụng ví dụ trong môi trường của mình. Không trỏ `--db` vào một tệp SQLite có sẵn không thuộc dự án này.

### Vì sao kiểm tra ngày bằng hai bước?

`date.fromisoformat` có thể chấp nhận nhiều dạng ISO 8601 hơn hợp đồng của CLI. Do đó mã vừa kiểm tra ngày lịch, vừa so sánh lại với `isoformat()` để chỉ nhận dạng có dấu gạch nối. Chỉ kiểm tra độ dài hoặc biểu thức hình dạng sẽ không đủ để loại ngày không tồn tại như `2026-02-30`. Xem [`date.fromisoformat`](https://docs.python.org/3.12/library/datetime.html#datetime.date.fromisoformat).

### Vì sao `main` nhận `argv=None`?

Mặc định parser nhận đối số dòng lệnh thật. Khi tách riêng tham số `argv`, người phát triển về sau có thể truyền một danh sách đối số tổng hợp trong kiểm thử mà không thay `sys.argv` toàn cục. Bài này chỉ mô tả các tình huống và kết quả dự kiến, chưa cung cấp hoặc thực thi bộ kiểm thử.

## 6. Đọc kỹ các thao tác dữ liệu

### Thêm và nhận ID

Không tính `max(id) + 1` trong Python. `INSERT` bỏ cột `id` để SQLite cấp ID, sau đó dùng `lastrowid` của chính cursor vừa thêm. Giá trị này chỉ được đưa ra ngoài sau khi giao dịch thành công. Hai việc trùng tiêu đề vẫn là hai bản ghi khác ID.

### Sửa một phần, không ghi đè vô ý

`edit` có ba trạng thái đối với ngày hạn:

| Đầu vào | Giá trị Python | Hành vi |
|---|---|---|
| Không có tùy chọn hạn | `args.due is None`, `clear_due=False` | Không đưa cột hạn vào `SET` |
| `--due 2026-06-12` | Chuỗi ngày hợp lệ | Gán ngày mới |
| `--clear-due` | `clear_due=True` | Bind `None`, lưu `NULL` |

Nếu luôn gán `due_date = args.due`, một lệnh chỉ sửa tên cũng sẽ vô tình xóa hạn. Ngược lại, nếu dùng “`None` nghĩa là không sửa” ở mọi nơi, người dùng lại không thể chủ động xóa hạn. Cờ tường minh giải quyết sự nhập nhằng này.

Các mảnh `title = ?`, `due_date = ?` do chương trình định nghĩa sẵn. Đầu vào của người dùng chỉ được đưa vào danh sách `params`; không dùng nó làm tên cột hay biểu thức SQL. Parser và kiểm tra tổ hợp trong `main` bảo đảm danh sách trường sửa không rỗng.

### Hoàn thành và tính lặp an toàn

Lệnh `done` chỉ thay dòng còn `done = 0`. Nếu không có dòng đổi trạng thái, cần phân biệt:

- ID không tồn tại: lỗi mã thoát 1.
- ID tồn tại và đã hoàn thành: thông báo bình thường, mã thoát 0.

Đây là **tính lặp an toàn về trạng thái**: đánh dấu nhiều lần vẫn giữ đúng một việc hoàn thành. Nó không có nghĩa mọi lệnh trong ứng dụng đều như vậy. Gọi `add` hai lần cố ý tạo hai việc; tự động thử lại lệnh thêm sau một sự cố đầu ra có thể gây trùng dữ liệu.

### Xóa là hành động riêng với điều kiện cụ thể

`DELETE` luôn có `WHERE id = ?`. Cờ `--yes` được kiểm tra trước khi mở kết nối và không bật mặc định. Mã không nhận danh sách ID, điều kiện xóa tùy ý hoặc lệnh xóa toàn bộ. Xóa trong dự án này là xóa vĩnh viễn một bản ghi của tệp thực hành, không có thùng rác hay lệnh hoàn tác sau commit.

`rowcount` trong các thao tác sửa/xóa được dùng để nhận biết không có dòng phù hợp. Không dùng thuộc tính này để đếm kết quả `SELECT`; danh sách lấy từ `fetchall()` mới là dữ liệu cần hiển thị. Chi tiết cursor có trong [tham chiếu `sqlite3.Cursor`](https://docs.python.org/3.12/library/sqlite3.html#cursor-objects).

## 7. Kết hợp bộ lọc mà vẫn tách dữ liệu khỏi SQL

Xét một yêu cầu hợp lệ:

```text
list --status pending --contains "Python" --due-by 2026-06-10 --sort due --limit 20
```

Về mặt cấu trúc, hàm liệt kê tạo câu truy vấn:

```sql
SELECT id, title, done, due_date
FROM tasks
WHERE done = ?
  AND instr(title, ?) > 0
  AND due_date IS NOT NULL AND due_date <= ?
ORDER BY due_date IS NULL, due_date ASC, id ASC
LIMIT ?;
```

Các giá trị được bind theo đúng thứ tự:

```python
[0, "Python", "2026-06-10", 20]
```

Có hai loại thành phần cần xử lý khác nhau:

- **Giá trị** như tiêu đề, ID, ngày, giới hạn: truyền qua placeholder `?`. Một tham số đơn cần tuple `(args.id,)`, dấu phẩy là có ý nghĩa.
- **Cấu trúc** như tên cột sắp xếp và chiều tăng/giảm: chọn từ bảng `ORDER_BY` cố định. Placeholder không thay thế tên cột hay từ khóa SQL.

Việc nối những mảnh cấu trúc đã do lập trình viên viết sẵn không làm mất nguyên tắc bind dữ liệu. Không có đoạn nào đưa trực tiếp chuỗi tùy ý từ người dùng vào `ORDER BY`, `SET` hoặc `WHERE`.

Bộ lọc tiêu đề dùng `instr(title, ?) > 0` để tìm chuỗi con theo đúng văn bản, có phân biệt hoa/thường. Ví dụ `Python` không đồng nghĩa với `python`. Nó không cung cấp tìm không dấu, chuẩn hóa Unicode hay tìm toàn văn. Lựa chọn này giữ hợp đồng rõ ràng, không phải lời khẳng định mọi cách tìm văn bản khác đều sai. Xem [hàm `instr` của SQLite](https://www.sqlite.org/lang_corefunc.html#instr).

Ngày `YYYY-MM-DD` đã chuẩn hóa có cùng độ dài, thứ tự năm–tháng–ngày, nên so sánh chuỗi theo thứ tự mặc định phù hợp với thứ tự ngày trong miền dữ liệu đã chọn. Nhận xét này không áp dụng cho các chuỗi lẫn dạng `DD/MM/YYYY` hoặc văn bản ngày không hợp lệ.

`--sort due` đưa việc không có hạn xuống cuối bằng biểu thức `due_date IS NULL`, sau đó sắp ngày tăng dần và dùng ID để phá hòa. Cần thứ tự tường minh trước `LIMIT` để kết quả ổn định; không dựa vào thứ tự tình cờ của tệp. Xem [quy tắc `ORDER BY` và `LIMIT`](https://www.sqlite.org/lang_select.html#orderby).

## 8. Sản phẩm mẫu — Một phiên sử dụng tổng hợp và kết quả dự kiến

Giả định riêng cho toàn bộ phiên dưới đây:

- Tệp `tasks-demo.sqlite3` chưa tồn tại trước lệnh đầu tiên.
- Thư mục làm việc được phép ghi, Python đáp ứng phiên bản đã nêu.
- Không có tiến trình khác cùng ghi, không có thay đổi ngoài các lệnh minh họa.
- Các khối “kết quả dự kiến” là suy luận theo thiết kế, chưa được thực thi.

### Thêm ba việc

```text
python tasker.py --db tasks-demo.sqlite3 add "Đọc tài liệu Python" --due 2026-06-10
python tasker.py --db tasks-demo.sqlite3 add "Viết ghi chú SQLite" --due 2026-06-12
python tasker.py --db tasks-demo.sqlite3 add "Dọn thư mục thực hành"
```

Kết quả dự kiến, lần lượt cho từng lệnh:

```text
Đã thêm #1.
Đã thêm #2.
Đã thêm #3.
```

ID 1, 2, 3 là giả định hợp lý cho tệp mới và chuỗi thao tác này, không phải giá trị được mã hóa cứng trong chương trình.

### Sửa và hoàn thành

```text
python tasker.py --db tasks-demo.sqlite3 edit 2 --title "Viết ghi chú Python và SQLite" --due 2026-06-09
python tasker.py --db tasks-demo.sqlite3 done 1
python tasker.py --db tasks-demo.sqlite3 done 1
```

Kết quả dự kiến:

```text
Đã cập nhật #2.
Đã hoàn thành #1.
Công việc #1 đã hoàn thành từ trước.
```

### Lọc theo nhiều điều kiện

```text
python tasker.py --db tasks-demo.sqlite3 list --status pending --contains "Python" --due-by 2026-06-10 --sort due
```

Kết quả dự kiến:

```text
ID | Trạng thái | Hạn | Công việc
2 | pending | 2026-06-09 | Viết ghi chú Python và SQLite
```

Giải thích từng bản ghi:

- Việc 1 chứa `Python` và hạn đáp ứng, nhưng đã hoàn thành nên bị loại.
- Việc 2 đáp ứng cả ba điều kiện nên được chọn.
- Việc 3 không có hạn và không chứa `Python` nên bị loại.

### Bỏ hạn, liệt kê rồi xóa một việc

```text
python tasker.py --db tasks-demo.sqlite3 edit 2 --clear-due
python tasker.py --db tasks-demo.sqlite3 list --sort due
```

Kết quả dự kiến:

```text
Đã cập nhật #2.
ID | Trạng thái | Hạn | Công việc
1 | done | 2026-06-10 | Đọc tài liệu Python
2 | pending | - | Viết ghi chú Python và SQLite
3 | pending | - | Dọn thư mục thực hành
```

Sau đó, lệnh xóa tường minh trên đúng tệp thực hành:

```text
python tasker.py --db tasks-demo.sqlite3 delete 3 --yes
```

Kết quả dự kiến:

```text
Đã xóa #3.
```

Sau các bước này, bộ lọc `--status pending --due-by 2026-06-10` dự kiến không trả việc nào: việc 1 đã xong, việc 2 không còn hạn, việc 3 đã bị xóa. Danh sách rỗng phải in `Không có công việc phù hợp.` và kết thúc thành công.

### Phân tích thiết kế của sản phẩm mẫu

1. **Một tệp dữ liệu mới, ID do SQLite cấp:** Chuỗi lệnh đi từ bảng trống đến danh sách cuối, nên dễ theo dõi thay đổi theo ID thay vì dựa vào tiêu đề có thể trùng. Các ID minh họa chỉ có ý nghĩa trong giả định của phiên này.
2. **Sửa riêng từng trường:** Việc đổi tiêu đề kèm hạn, rồi chủ động bỏ hạn bằng cờ riêng, thể hiện đầy đủ ba ý nghĩa giữ nguyên, đặt mới và xóa hạn. Thiết kế không biến tùy chọn bị bỏ qua thành yêu cầu xóa dữ liệu.
3. **Lọc và hiển thị có hợp đồng:** Ba điều kiện kết hợp bằng AND, giá trị được bind và thứ tự sắp xếp được chọn từ bảng cố định. Nhờ vậy có thể giải thích vì sao từng việc được chọn hoặc bị loại mà không phụ thuộc thứ tự lưu trữ.

**Nhánh biên trong chính phiên mẫu:** Lần gọi `done 1` thứ hai không tạo việc mới và vẫn trả mã 0; sau khi bỏ hạn và xóa việc 3, bộ lọc cuối trả danh sách rỗng nhưng không phải lỗi. Nếu thay bằng yêu cầu sửa ID không tồn tại, hợp đồng chuyển sang stderr và mã 1, không in thành công.

## 9. Các tình huống lỗi cần đọc cùng trạng thái mong đợi

Bảng này là đặc tả để người học tự đối chiếu hoặc chuyển thành kiểm thử sau này, không phải báo cáo thực thi.

| Tình huống tổng hợp | Kết quả mong đợi | Điều không được xảy ra |
|---|---|---|
| Thêm tiêu đề chỉ có khoảng trắng | Parser báo lỗi, mã 2 | Tạo một việc trống |
| Nhập `--due 2026-02-30` | Parser báo ngày không hợp lệ, mã 2 | Lưu chuỗi ngày sai |
| Nhập ID `0` | Parser báo ID ngoài miền, mã 2 | Gửi lệnh cập nhật đến DB |
| Gọi `edit 2` không có trường sửa | Báo cần tùy chọn sửa, mã 2 | Ghép một câu `UPDATE` thiếu `SET` hợp lệ |
| Cùng truyền `--due` và `--clear-due` | Nhóm loại trừ báo lỗi, mã 2 | Đoán ý người dùng rồi ghi |
| Gọi `delete 3` không có `--yes` | Báo cần xác nhận, mã 2 | Mở DB rồi xóa |
| Sửa ID `999` không tồn tại trong dữ liệu giả định | Thông báo không tìm thấy, mã 1 | In “đã cập nhật” |
| Gọi `done` trên việc đã xong | Thông báo đã xong từ trước, mã 0 | Tạo việc khác hoặc đổi ID |
| Lọc được 0 dòng | Thông báo danh sách rỗng, mã 0 | Coi đây là lỗi kết nối |
| Đường dẫn có thư mục cha chưa tồn tại | Lỗi tệp hoặc SQLite, mã 1 | Tự chuyển sang một tệp khác rồi báo thành công |
| DB bị khóa lâu hơn khả năng chờ | Lỗi SQLite, mã 1 | In thông báo thành công của việc ghi |

Không bắt mọi lỗi bằng `except Exception: return 0`: cách đó che lỗi lập trình và tạo tín hiệu thành công sai. Các lỗi lưu trữ dự kiến được xử lý sau khi giao dịch đã có cơ hội rollback và kết nối được đóng.

Có một giới hạn thực tế khác: commit và việc in ra terminal không phải một giao dịch chung. Nếu commit đã thành công nhưng terminal không nhận được thông báo, chạy lại `add` không chắc là hành động đúng. Với ứng dụng có cơ chế tự thử lại hoặc đồng bộ về sau, cần thiết kế khóa chống trùng yêu cầu thay vì suy đoán từ việc có nhìn thấy đầu ra hay không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ sửa tiêu đề nhưng hạn cũ biến mất | Luôn gán `due_date = args.due` dù không có tùy chọn hạn; giá trị mặc định None bị hiểu thành yêu cầu xóa | Chỉ thêm phép gán hạn khi có `--due` hoặc `--clear-due`; bỏ cả hai thì giữ nguyên cột |
| Truyền một ID bằng `(args.id)` rồi gặp lỗi bind | Đây là một giá trị đơn, không phải tuple một phần tử; driver không nhận đúng tập tham số | Dùng `(args.id,)` cho một placeholder; với nhiều placeholder, giữ đúng số lượng và thứ tự phần tử |
| Sắp xếp không theo cột mong muốn khi bind tên cột | Placeholder biểu diễn giá trị, không biểu diễn tên cột hay chiều sắp xếp | Chọn khóa `oldest`, `newest` hoặc `due` qua parser và lấy biểu thức từ `ORDER_BY` cố định |
| Gọi `done` lần hai bị báo không tìm thấy | Coi `rowcount == 0` của UPDATE có điều kiện `done = 0` là bằng chứng ID không tồn tại | Tra cứu sự tồn tại theo ID khi không đổi dòng; đã xong trả mã 0, vắng ID trả mã 1 |
| In “đã thêm” nhưng commit sau đó thất bại | In ngay trong khối giao dịch làm đầu ra đi trước kết quả lưu trữ | Trả chuỗi kết quả từ hàm xử lý, chỉ print sau khi khối `with conn:` kết thúc thành công |
| Giới hạn hai dòng nhưng thứ tự thay đổi hoặc việc không hạn đứng sai chỗ | Thiếu ORDER BY tường minh hoặc thiếu tiêu chí phá hòa; NULL không có ý nghĩa ngày xa nhất tự động | Với kiểu sắp hạn, dùng `due_date IS NULL, due_date ASC, id ASC` trước LIMIT; bind giới hạn đã kiểm tra |

## 10. Tổ chức dự án và hướng phát triển có kiểm soát

Trong một ứng dụng lớn hơn, các trách nhiệm có thể tách thành:

```text
CLI/parser             → đổi đối số thành yêu cầu đã kiểm tra
Dịch vụ công việc      → quyết định trạng thái và lỗi nghiệp vụ
Kho dữ liệu SQLite     → SQL và ánh xạ hàng dữ liệu
Điểm vào ứng dụng      → cấu hình, giao dịch, mã thoát
```

Đây là sơ đồ tổ chức về sau, không phải các tệp đã tạo trong bài. Tránh tách nhiều lớp ngay khi còn chưa chốt hành vi của `edit` hoặc `done`.

Những việc cần bổ sung trước khi phát hành cho người dùng khác:

- **Cấu hình và phân phối:** đặt dữ liệu trong thư mục người dùng có quyền ghi, khai báo Python tối thiểu và thêm console entry point. Tệp DB là dữ liệu khi chạy, không phải một thành phần phải đóng gói vào mã nguồn.
- **Quản lý phiên bản lược đồ:** thay `CREATE TABLE IF NOT EXISTS` đơn lẻ bằng chiến lược migration khi thêm cột. Không coi việc ứng dụng khởi động được là bằng chứng bảng cũ đúng phiên bản.
- **Kiểm thử cô lập:** mỗi tình huống dùng tệp tạm hoặc kết nối trong bộ nhớ phù hợp; kiểm tra cả dữ liệu sau thao tác, stdout, stderr và mã thoát. Không dùng tệp công việc cá nhân thật làm fixture.
- **Khối lượng dữ liệu:** cân nhắc phân trang và chỉ mục theo truy vấn thực tế. Chỉ mục trạng thái/ngày có thể hữu ích cho một số bộ lọc; không mặc định nó làm truy vấn tìm chuỗi con bằng `instr` trở nên nhanh.
- **Bảo vệ dữ liệu:** giới hạn quyền truy cập tệp và sao lưu theo quy trình nhất quán. Tệp SQLite thông thường trong ví dụ không được mã hóa chỉ vì dùng SQLite.
- **Đầu ra cho máy:** bảng văn bản hiện tại dành cho người đọc, không nên tách cột của nó như một giao thức máy. Nếu cần tích hợp, định nghĩa riêng đầu ra JSON hoặc CSV ổn định.

Không thêm máy chủ WSGI/ASGI, API hoặc hàng đợi chỉ để làm dự án trông lớn hơn. Các khả năng đó chỉ cần khi có yêu cầu như nhiều người dùng, truy cập từ xa hoặc tác vụ kéo dài.

## 11. Bài tập thiết kế và phần tự đối chiếu

### Đề bài

Dùng một tình huống tổng hợp độc lập, không cộng dồn với phiên ở mục 8:

| ID | Tiêu đề | Trạng thái | Hạn |
|---:|---|---|---|
| 10 | Ôn Python cơ bản | pending | 2026-07-02 |
| 11 | Ôn SQLite | done | 2026-07-01 |
| 12 | Ghi chú Python | pending | Không có |
| 13 | Đọc sách | pending | 2026-07-01 |

Không cần thực thi mã để trả lời:

1. `list --status pending --contains "Python" --due-by 2026-07-02` phải chọn ID nào? Vì sao?
2. `list --sort due --limit 2` phải hiển thị hai ID nào theo thứ tự nào?
3. Sau yêu cầu `edit 10 --title "Ôn Python nâng cao"`, hạn của việc 10 là gì?
4. Nếu gọi `done 11` hai lần, có mấy việc ID 11 và mã thoát mong đợi là gì?
5. Đề xuất giao diện `reopen ID`, nêu trạng thái đích, xử lý ID không tồn tại và hành vi khi việc đã ở trạng thái đích. Chưa cần viết hoặc chạy phần mở rộng.

<details>
<summary>Đáp án tình huống tổng hợp ở mục 11</summary>


1. Chỉ **10**. Việc 12 có từ khóa và chưa xong nhưng không có hạn, nên không đáp ứng `--due-by`.
2. **11 rồi 13**. Cả hai cùng ngày 2026-07-01, nên ID tăng dần quyết định thứ tự. `list` mặc định không lọc trạng thái.
3. Vẫn là **2026-07-02**. Không có tùy chọn sửa hạn nghĩa là giữ nguyên.
4. Vẫn chỉ **một** việc ID 11, ở trạng thái hoàn thành; mỗi lời gọi đều có mã thoát **0** nếu không có lỗi lưu trữ.
5. Một hợp đồng nhất quán là chuyển về `pending`, ID không tồn tại trả lỗi mã 1, việc đã `pending` trả thông báo bình thường mã 0. Chỉ nên thêm lệnh sau khi chốt đặc tả như vậy và bổ sung các tình huống đối chiếu tương ứng.

</details>

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với phiên ở mục 8, chỉ yêu cầu đọc mã và suy luận trên giấy. Mọi bản ghi đều là giả định; không tạo tệp DB, không chạy lệnh hoặc bộ kiểm thử để làm bài.

### Bài 1 — Chuẩn hóa dữ liệu khi thêm

Giả định thao tác thêm hợp lệ được SQLite cấp ID 22 và không có lỗi lưu trữ. Đối số là `add "  Ghi   chú  Python  " --due 2026-08-10`. Hãy viết tuple giá trị truyền cho INSERT, các trường của bản ghi mới, stdout và mã thoát dự kiến. Không giả định ID 22 được tính từ số dòng.

### Bài 2 — Phân biệt giữ nguyên và xóa hạn

Dữ liệu ban đầu riêng của bài: việc 7 có tiêu đề “Đọc tài liệu”, trạng thái pending, hạn 2026-08-12. Xét ba yêu cầu độc lập, mỗi yêu cầu đều bắt đầu lại từ dữ liệu này: `edit 7 --title "Ôn tài liệu"`; `edit 7 --clear-due`; và `edit 7`. Hãy lập bảng kết quả tiêu đề, hạn, mã thoát và cho biết trường hợp nào bị chặn trước khi mở kết nối.

### Bài 3 — Suy luận bộ lọc và tham số

Dữ liệu độc lập:

| ID | Tiêu đề | Trạng thái | Hạn |
|---:|---|---|---|
| 31 | Đọc Python | pending | 2026-08-09 |
| 32 | Ghi chú Python | pending | Không có |
| 33 | Ôn Python | done | 2026-08-08 |
| 34 | Viết ví dụ Python | pending | 2026-08-10 |

Với `list --status pending --contains "Python" --due-by 2026-08-10 --sort due --limit 2`, hãy nêu các ID theo thứ tự đầu ra, danh sách tham số bind và biểu thức ORDER BY được chọn. Giải thích vì sao hai bản ghi còn lại không xuất hiện.

### Bài 4 — Thiết kế bảng quyết định cho nhánh biên

Dữ liệu riêng của bài gồm việc 60 đã done, việc 61 đang pending; không có ID 99. Giả định lưu trữ hoạt động bình thường. Xét độc lập `done 60`, `done 61`, `done 99`, `delete 61` không có `--yes`. Lập bảng gồm thông báo chính, stdout hay stderr, mã thoát và trạng thái sau yêu cầu. Nêu ranh giới trong luồng xử lý bảo đảm không xóa việc 61 ở yêu cầu cuối.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Tuple là `("Ghi chú Python", "2026-08-10")`. Bản ghi có id 22, title “Ghi chú Python”, done 0 và due_date “2026-08-10”. stdout dự kiến là `Đã thêm #22.`, mã thoát 0 sau commit. Hàm text_value gộp khoảng trắng; INSERT không truyền ID và dùng giá trị mặc định cho trạng thái.

### Bài 2

| Yêu cầu độc lập | Tiêu đề sau yêu cầu | Hạn sau yêu cầu | Mã thoát | Mở kết nối? |
|---|---|---|---:|---|
| Sửa tiêu đề | Ôn tài liệu | 2026-08-12 | 0 | Có |
| Bỏ hạn | Đọc tài liệu | NULL | 0 | Có |
| Không đưa trường sửa | Đọc tài liệu | 2026-08-12 | 2 | Không |

Hai trường hợp đầu dự kiến in `Đã cập nhật #7.` trên stdout sau commit. Trường hợp cuối parser.error báo cần tùy chọn sửa trên stderr: kiểm tra tổ hợp tham số nằm trước khối mở DB. Không truyền tùy chọn hạn không đồng nghĩa với truyền None để ghi đè hạn.

### Bài 3

Đầu ra chọn **31 rồi 34**. Danh sách bind là `[0, "Python", "2026-08-10", 2]`, theo thứ tự điều kiện trạng thái, chuỗi con, mốc hạn, giới hạn. ORDER BY lấy từ khóa due: `due_date IS NULL, due_date ASC, id ASC`, không lấy từ tham số bind. Việc 32 bị loại do không có hạn; việc 33 bị loại do đã done. Hai việc đạt điều kiện có hạn tăng dần như thứ tự đã nêu.

### Bài 4

| Yêu cầu | Thông báo chính dự kiến | Luồng | Mã | Trạng thái sau yêu cầu |
|---|---|---|---:|---|
| done 60 | Công việc #60 đã hoàn thành từ trước. | stdout | 0 | Việc 60 vẫn done |
| done 61 | Đã hoàn thành #61. | stdout | 0 | Việc 61 thành done |
| done 99 | Lỗi: Không tìm thấy công việc #99. | stderr | 1 | Không tạo việc 99 |
| delete 61 thiếu xác nhận | delete cần --yes để xác nhận xóa vĩnh viễn | stderr | 2 | Việc 61 vẫn pending trong ca độc lập này |

UPDATE không đổi dòng chưa đủ kết luận vắng ID, nên done cần nhánh kiểm tra tồn tại. Riêng delete thiếu cờ bị parser.error chặn trước khi mở kết nối; không có lệnh xóa nào được gửi. Các ca độc lập nên không đem trạng thái done từ ca thứ hai sang ca cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuẩn hóa ngày thành YYYY-MM-DD rồi mới dùng phép so sánh văn bản cho mốc hạn?
2. AUTOINCREMENT có bảo đảm ID liên tiếp hoặc bằng số lượng công việc không? Vì sao?
3. `with conn:` và `closing(conn)` khác trách nhiệm ở đâu?
4. Vì sao CREATE TABLE IF NOT EXISTS không thay thế migration khi phát hành phiên bản có thêm cột?
5. Tại sao tiêu đề “python” không nhất thiết khớp bộ lọc chứa “Python” trong thiết kế này?
6. Nếu commit đã xong nhưng terminal không hiển thị thông báo, có nên tự động gọi lại add không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chuỗi hợp lệ cùng định dạng năm–tháng–ngày có thứ tự văn bản phù hợp thứ tự ngày. Chỉ so sánh văn bản chưa kiểm tra lịch có thể chấp nhận ngày không tồn tại hoặc sắp sai chuỗi khác định dạng.
2. Không. Cơ chế này tránh tái sử dụng ID tự cấp của bản ghi đã xóa và commit trong cùng bảng, không lấp khoảng trống hay biểu diễn số dòng; ứng dụng phải coi ID là định danh.
3. Khối với connection chịu trách nhiệm commit hoặc rollback theo kết quả khối. closing bảo đảm đóng kết nối; dùng một cơ chế không tự thay thế trách nhiệm của cơ chế kia.
4. Nếu bảng đã tồn tại, câu lệnh không tự thêm cột mới hay kiểm tra phiên bản phù hợp. Cần một chiến lược thay đổi lược đồ có phiên bản trước khi mã mới dựa vào cột đó.
5. Mã dùng instr để tìm chuỗi con có phân biệt hoa/thường, không phải cơ chế tìm không dấu hoặc tìm không phân biệt kiểu chữ. Đây là hợp đồng cần nói rõ cho người dùng.
6. Không tự động gọi lại chỉ vì không nhìn thấy đầu ra. Dữ liệu có thể đã commit, trong khi add không lặp an toàn; gọi lại có thể tạo thêm việc. Cần cơ chế chống trùng yêu cầu nếu sản phẩm phải hỗ trợ tự thử lại.

</details>

## Checklist trước khi xuất bản

- [ ] Đặc tả nêu Python tối thiểu 3.12 và mã truyền rõ autocommit=False.
- [ ] Ví dụ chỉ định tệp dữ liệu thực hành riêng; không dùng dữ liệu cá nhân thật và không ngầm đổi đường dẫn khi gặp lỗi.
- [ ] Đối số được kiểm tra đủ miền ID, độ dài tiêu đề, ngày lịch và giới hạn 1–500 trước khi mở kết nối.
- [ ] Ba trường hợp edit giữ hạn, đặt hạn và xóa hạn có đầu ra mong đợi tách biệt; edit không có trường sửa bị từ chối.
- [ ] Mọi giá trị SQL gồm ID, tiêu đề, ngày và LIMIT đi qua placeholder; tham số đơn có tuple đúng dạng.
- [ ] Cấu trúc ORDER BY chỉ được lấy từ bảng cố định; tiêu chí phá hòa và vị trí việc không hạn được nêu rõ.
- [ ] Đặc tả phân biệt done lặp lại, ID không tồn tại và danh sách rỗng bằng thông báo, luồng đầu ra, mã thoát.
- [ ] Delete bắt buộc cờ xác nhận trước kết nối và chỉ nhắm một ID; không có nhánh xóa toàn bộ.
- [ ] Luồng mã rollback khi cần, đóng kết nối và không in thông báo thành công trước commit.
- [ ] Tất cả kết quả trong tài liệu được ghi là dự kiến; việc kiểm thử và kiểm tra dữ liệu sau thao tác vẫn là bước riêng trước phát hành, không được coi ví dụ này là bằng chứng đã chạy.

## 12. Điều cốt lõi cần giữ lại

Một CLI SQLite đáng tin cậy có ba ranh giới rõ: đối số phải được kiểm tra trước khi ghi, giá trị phải được bind thay vì ghép vào SQL, và thông báo thành công phải đợi giao dịch thành công. Phần khó của dự án không nằm ở bốn động từ CRUD mà ở ý nghĩa của “không sửa”, “xóa hạn”, “đã hoàn thành”, “không tìm thấy” và “không có kết quả”.

Khi những hợp đồng đó nhất quán, ứng dụng nhỏ này đã có nền tảng tốt để tiến tới kiểm thử tự động, đóng gói và phát hành mà không cần đổi toàn bộ thiết kế.

## Tài liệu tham khảo

- [Python 3.12 — sqlite3](https://docs.python.org/3.12/library/sqlite3.html): Tra cứu placeholder, cursor, autocommit và hành vi context manager của connection dùng trong mã mẫu.
- [Python 3.12 — argparse](https://docs.python.org/3.12/library/argparse.html): Tra cứu lệnh con, kiểu đối số tùy chỉnh, nhóm loại trừ và cách báo lỗi tham số.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): Tra cứu giao dịch đọc/ghi, COMMIT, ROLLBACK và giới hạn một giao dịch ghi tại một thời điểm.
- [SQLite — SELECT](https://www.sqlite.org/lang_select.html): Tra cứu WHERE, ORDER BY và LIMIT để đối chiếu hợp đồng lọc và thứ tự đầu ra.
