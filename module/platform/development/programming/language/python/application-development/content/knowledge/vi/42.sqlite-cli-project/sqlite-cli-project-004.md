# Nhập, xuất CSV hoặc JSON với xác thực dữ liệu, xử lý bản ghi trùng và quy tắc nhập lỗi có thể kiểm chứng

> **Trọng tâm bài học:** thiết kế hợp đồng nhập/xuất CSV và JSON sao cho dữ liệu hợp lệ, cách xử lý trùng và báo cáo giao dịch luôn đối chiếu được với nhau. **Nguyên tắc cốt lõi:** xác thực trước khi xét trùng, tách chính sách trùng khỏi chính sách lỗi và chỉ coi thay đổi đã lưu khi giao dịch commit thành công.

## Mục tiêu học tập

- Phân biệt lỗi cấp tệp, lỗi bản ghi và lỗi kho dữ liệu để chọn đúng phạm vi dừng hoặc bỏ qua.
- Chuẩn hóa bản ghi CSV/JSON về mô hình bốn trường với kiểu và miền giá trị đã công bố.
- Dự đoán trạng thái cuối cho ba chính sách trùng khi kết hợp với `atomic` hoặc `skip`.
- Đối chiếu `received`, `staged`, `applied`, `ignored`, `rejected` và mã thoát bằng fixture tĩnh.
- Thiết kế phép đối chiếu xuất–nhập lại có thứ tự ổn định, giữ nguyên kiểu số và không ghi đè tệp cũ.

Trong dự án CLI SQLite, lệnh nhập không chỉ là vòng lặp `INSERT`, còn lệnh xuất không chỉ là ghi vài dòng ra tệp. Một lệnh đáng tin phải trả lời được: dữ liệu nào hợp lệ, trùng theo khóa nào, một lỗi có hủy cả đợt không, và báo cáo có khớp với trạng thái đã lưu không?

Bài học xây dựng một lát cắt của ứng dụng quản lý công việc hư cấu, thuộc phạm vi **PYTHON_APPLICATION_DEVELOPMENT**: nhận dữ liệu ở ranh giới CLI, chuyển thành mô hình Python, lưu bằng SQLite và xuất theo hợp đồng ổn định. Cách tách parser, quy tắc nghiệp vụ và kho dữ liệu cũng hữu ích khi ứng dụng phát triển thêm API hoặc tác vụ nền; bài này chỉ triển khai CLI, không cần dịch vụ web hay thư viện ngoài.

> **Phạm vi minh họa:** toàn bộ tệp, công việc và cơ sở dữ liệu dưới đây là fixture học tập do người học sở hữu. Mã, lệnh và đầu ra đều là tài liệu tĩnh; không có lệnh nào được thực thi để tạo các kết quả trong bài. Mọi kết quả đều được ghi rõ là **kỳ vọng**, không phải nhật ký chạy thử. Không dùng dữ liệu thật để đối chiếu.

## 1. Chốt hợp đồng trước khi viết vòng lặp nhập

Sau bài này, người học cần giải thích và thiết kế được ba việc: chuyển đổi CSV/JSON về cùng một mô hình; tách chính sách trùng khỏi chính sách lỗi; và đối chiếu báo cáo với dữ liệu thực sự được commit.

### 1.1. Mô hình công việc

Mỗi bản ghi có đúng bốn trường, không tự điền mặc định cho trường bị thiếu:

| Trường | Kiểu trong mô hình Python/JSON | Quy tắc của ứng dụng |
|---|---|---|
| `id` | Số nguyên | Từ 1 đến 2.147.483.647; là khóa nhận diện công việc |
| `title` | Chuỗi | Bỏ khoảng trắng ở hai đầu bằng `strip()`, sau đó dài 1–120 ký tự Python |
| `status` | Chuỗi | Đúng một trong `todo`, `doing`, `done`; phân biệt hoa/thường, không tự sửa |
| `priority` | Số nguyên | Từ 1 đến 5; 1 là mức ưu tiên cao nhất |

Giới hạn `id` ở trên là quyết định của ứng dụng, không phải toàn bộ miền số nguyên của SQLite. Hai công việc có cùng tiêu đề nhưng khác `id` không bị coi là trùng. Ngược lại, cùng `id` nhưng khác tiêu đề vẫn là một xung đột danh tính.

Chuỗi không được chuyển ngầm thành số trong JSON. `true` cũng không phải số nguyên nghiệp vụ: mã dùng `type(value) is int` thay vì chấp nhận mọi đối tượng kế thừa `int`. Quy tắc này tránh việc hai định dạng có hai cách hiểu khác nhau về công việc.

### 1.2. Hợp đồng của từng định dạng

**CSV:** UTF-8, chấp nhận BOM ở đầu khi đọc; dấu phân cách là dấu phẩy, dấu bao trường là dấu nháy kép. Header phải đúng thứ tự `id,title,status,priority`. Trường số dùng chữ số ASCII, không có dấu, khoảng trắng hay số 0 ở đầu. Các ô CSV ban đầu là chuỗi, nên ứng dụng phải tự chuyển kiểu. Tệp CSV được mở với `newline=""` và đọc bằng thư viện `csv`, không dùng `split(",")`; thư viện xử lý trường có dấu phẩy/nháy kép. [Tài liệu Python về CSV](https://docs.python.org/3.12/library/csv.html)

**JSON:** một mảng các đối tượng, mỗi đối tượng có đúng bốn khóa trên; thứ tự khóa không quan trọng. Một đối tượng có tên khóa lặp bị từ chối ở cấp tệp, không âm thầm lấy giá trị cuối. `object_pairs_hook` cho phép kiểm soát điều này; `parse_constant` được dùng để từ chối hằng số số ngoài chuẩn JSON. Khi xuất, tạo một mảng duy nhất, không nối nhiều lần `dump()` vào cùng tệp. [Tài liệu Python về JSON](https://docs.python.org/3.12/library/json.html)

Các lựa chọn như header cố định, không nhận khóa thừa và không nhận số viết dưới dạng chuỗi JSON là **hợp đồng riêng của dự án**, không phải yêu cầu chung của mọi tệp CSV/JSON.

CSV chỉ có header và JSON `[]` đều biểu diễn tập rỗng hợp lệ. Tệp CSV rỗng hoàn toàn không có header nên không hợp lệ. Một dòng CSV trống được xem là một bản ghi sai số cột, không tự bỏ qua. Chỉ số `record` trong báo cáo bắt đầu từ 1, không tính header, đếm **bản ghi logic**, không phải số dòng vật lý của tệp.

## 2. Hai chính sách độc lập: trùng và lỗi

### 2.1. Trùng được xác định tại thời điểm xử lý

Xét bản ghi theo thứ tự đầu vào. Một `id` bị coi là trùng nếu đã có trong bảng hoặc đã được bản ghi hợp lệ trước đó thêm trong cùng giao dịch.

| `--duplicates` | Khi `id` đã tồn tại | Tác động |
|---|---|---|
| `error` | Ghi lỗi `DUPLICATE_ID` | Bản ghi bị từ chối; chính sách lỗi quyết định có hủy cả đợt hay không |
| `ignore` | Giữ nguyên bản đang có | Tăng `ignored`, không tính là lỗi |
| `update` | Ghi đè ba trường còn lại | Tăng `updated`; bản ghi hợp lệ xuất hiện sau cùng thắng |

Luôn xác thực **trước** khi xét trùng. Vì vậy, một bản ghi sai `priority` vẫn bị từ chối dù đã chọn `ignore` và `id` của nó có sẵn. Bản ghi không hợp lệ không chiếm chỗ cho một `id`; bản ghi hợp lệ đến sau vẫn có thể được thêm.

Không dùng một lệnh bỏ qua mọi ràng buộc để thay cho chính sách trên. Đặc biệt, `INSERT OR REPLACE` không đồng nghĩa với cập nhật: khi xung đột khóa, SQLite có thể xóa bản cũ rồi chèn bản mới. Bài này dùng `UPDATE` tường minh để tránh nhập nhằng ý nghĩa. [Quy tắc xung đột của SQLite](https://www.sqlite.org/lang_conflict.html)

### 2.2. Quy tắc nhập lỗi

| `--on-error` | Lỗi của một bản ghi | Kết quả cuối đợt |
|---|---|---|
| `atomic` mặc định | Thu thập lỗi, tiếp tục phân loại các bản ghi còn lại | Có bất kỳ bản ghi bị từ chối nào thì rollback toàn bộ thay đổi của đợt |
| `skip` | Bỏ bản ghi lỗi, ghi rõ chỉ số và mã lỗi | Commit các bản ghi hợp lệ nếu không có lỗi hệ thống |

`skip` không có nghĩa là commit từng dòng. Cả hai chế độ đều dùng **một giao dịch**; khác nhau ở quyết định cuối đợt khi gặp lỗi nghiệp vụ đã biết.

Phân loại lỗi phải được quyết định trước:

| Cấp lỗi | Ví dụ thông thường | Cách xử lý ở cả hai chế độ |
|---|---|---|
| Tệp/định dạng | Không đọc được tệp, sai UTF-8, CSV không phân tích được, header sai, JSON sai cú pháp, gốc JSON không phải mảng | Dừng trước khi nhập; không thay đổi bảng |
| Bản ghi | Sai số cột, thiếu/thừa khóa, tiêu đề rỗng, kiểu hoặc miền giá trị sai | Tăng `rejected`; áp dụng `atomic` hoặc `skip` |
| Trùng | `id` tồn tại và chọn `error` | Lỗi bản ghi có mã `DUPLICATE_ID` |
| Hệ thống/kho dữ liệu | Khóa ghi không lấy được, lỗi I/O, schema không đúng, ràng buộc DB bất ngờ thất bại | Hủy giao dịch; không biến thành một bản ghi được bỏ qua |

Toàn bộ tệp được phân tích xong trước khi mở giao dịch nhập. Nhờ đó, lỗi cú pháp ở cuối tệp không dẫn đến tình huống một phần đầu tệp đã được commit. Cách làm này phù hợp fixture nhỏ; đổi sang luồng cho tệp lớn đòi hỏi giữ nguyên các cam kết trên, không chỉ thay `list` bằng generator.

## 3. Ranh giới giao dịch và báo cáo

Luồng nhập được chia như sau:

```mermaid
flowchart TD
    A["Đọc toàn bộ tệp fixture"] --> B{"Cấu trúc tệp hợp lệ?"}
    B -->|Không| X["Dừng cấp tệp, không nhập"]
    B -->|Có| C["BEGIN IMMEDIATE"]
    C --> D{"Còn bản ghi?"}
    D -->|Có| E{"Xác thực hợp lệ?"}
    E -->|Không| H["Ghi lỗi bản ghi"]
    H --> D
    E -->|Có| F["Áp dụng chính sách trùng"]
    F --> G["Ghi tạm, giữ nguyên hoặc ghi lỗi trùng"]
    G --> D
    D -->|Không| I{"atomic và có lỗi bản ghi?"}
    I -->|Có| R["ROLLBACK, applied bằng 0"]
    I -->|Không| S["COMMIT, applied bằng staged"]
    R --> T["Trả báo cáo và mã thoát"]
    S --> T
```

`BEGIN IMMEDIATE` xin quyền ghi trước khi kiểm tra xem `id` tồn tại hay chưa. Trong thiết kế này, tiến trình khác không thể chen một giao dịch ghi giữa bước kiểm tra và bước thêm. SQLite chỉ cho một giao dịch ghi đồng thời; nếu quyền ghi đang bận, việc bắt đầu có thể thất bại. Đây là lỗi toàn đợt, không phải lỗi riêng của một công việc. [Giao dịch SQLite](https://www.sqlite.org/lang_transaction.html)

Mã minh họa chọn **Python 3.12 trở lên**, dùng `autocommit=True` rồi điều khiển giao dịch bằng các câu SQL `BEGIN`, `COMMIT`, `ROLLBACK`. Không trộn cách này với `con.commit()`/`con.rollback()`, vì hai phương thức đó không có tác dụng khi `autocommit=True`. Kết nối được đóng tường minh trong `finally`. [Điều khiển giao dịch trong sqlite3](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute)

Báo cáo tách hai nhóm số liệu:

- `staged`: số thao tác thêm/cập nhật đã thực hiện trong giao dịch, **chưa chứng minh đã lưu**.
- `applied`: số thao tác thêm/cập nhật của đợt đã commit thành công; bằng 0 nếu rollback.
- `ignored`: số lần gặp trùng và chủ động giữ nguyên; `rejected`: số bản ghi lỗi nghiệp vụ.
- `issues`: danh sách `{record, code}` theo thứ tự đầu vào, không chép nguyên nội dung bản ghi.
- `committed`: quyết định cuối cùng của giao dịch; `exit_code`: mã thoát do CLI trả về.

Khi hàm nhập trả báo cáo bình thường, phải có:

```text
received = staged.inserted + staged.updated + ignored + rejected

committed = false  ⇒  applied.inserted = applied.updated = 0
committed = true   ⇒  applied = staged
```

Các số đếm là **số lần xử lý bản ghi**, không phải số `id` khác nhau. Với `update`, cùng một `id` xuất hiện ba lần hợp lệ có thể tạo một lần thêm và hai lần cập nhật. Một lần cập nhật vẫn được đếm dù giá trị mới bằng giá trị cũ. Nếu rollback, `ignored` và lỗi trùng vẫn mô tả quá trình phân loại trên trạng thái tạm thời, không khẳng định trạng thái đó còn tồn tại sau cùng.

Quy ước mã thoát: `0` hoàn thành không có bản ghi bị từ chối; `2` đợt `atomic` bị từ chối; `3` đợt `skip` đã commit nhưng có bản ghi bị từ chối; `1` lỗi tệp hoặc hệ thống. `argparse` cũng dùng `2` cho cách gọi CLI sai, nhưng lúc đó không có báo cáo nhập dạng JSON và chưa mở giao dịch.

## 4. Mã tham chiếu tự chứa

Đây là nội dung minh họa cho tệp `task_io.py`, không phải tệp đã được tạo hoặc chương trình đã chạy trong bài. Chỉ dùng thư viện chuẩn. Bảng `tasks` thuộc riêng ứng dụng, không có trigger hay khóa ngoại bổ sung. Lệnh `init` chỉ dành cho đường dẫn fixture mới; `import` yêu cầu DB đã tồn tại; `export` mở DB chỉ đọc và yêu cầu đường dẫn đầu ra mới.

### 4.1. Parser và xác thực

```python
import argparse
import csv
import io
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

FIELDS = ("id", "title", "status", "priority")
STATUSES = {"todo", "doing", "done"}
MAX_ID = 2_147_483_647

SCHEMA = """
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 2147483647),
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
    status TEXT NOT NULL CHECK (status IN ('todo', 'doing', 'done')),
    priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 5)
)
"""


class FileProblem(ValueError):
    pass


class RowProblem(ValueError):
    pass


@dataclass(frozen=True)
class RawRecord:
    number: int
    value: object
    problem: str | None = None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise FileProblem("JSON_KEY_REPEAT")
        result[key] = value
    return result


def reject_constant(_value):
    raise FileProblem("JSON_NUMBER")


def read_records(path, fmt):
    if fmt == "csv":
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.reader(source, strict=True)
                if next(reader, None) != list(FIELDS):
                    raise FileProblem("CSV_HEADER")
                records = []
                for number, row in enumerate(reader, start=1):
                    if len(row) != len(FIELDS):
                        records.append(RawRecord(number, None, "CSV_COLUMNS"))
                    else:
                        records.append(RawRecord(number, dict(zip(FIELDS, row))))
                return records
        except csv.Error as exc:
            raise FileProblem("CSV_SYNTAX") from exc

    if fmt == "json":
        try:
            with path.open("r", encoding="utf-8-sig") as source:
                data = json.load(
                    source,
                    object_pairs_hook=unique_object,
                    parse_constant=reject_constant,
                )
        except json.JSONDecodeError as exc:
            raise FileProblem("JSON_SYNTAX") from exc
        if type(data) is not list:
            raise FileProblem("JSON_ROOT")
        return [RawRecord(i, value) for i, value in enumerate(data, start=1)]

    raise FileProblem("FORMAT")


def integer_field(value, field, fmt, upper):
    code = field.upper()
    if fmt == "csv":
        if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]*", value):
            raise RowProblem(code + "_TYPE")
        if len(value) > 10:
            raise RowProblem(code + "_RANGE")
        value = int(value)
    elif type(value) is not int:
        raise RowProblem(code + "_TYPE")
    if not 1 <= value <= upper:
        raise RowProblem(code + "_RANGE")
    return value


def normalize_task(record, fmt):
    if record.problem is not None:
        raise RowProblem(record.problem)
    raw = record.value
    if type(raw) is not dict or set(raw) != set(FIELDS):
        raise RowProblem("FIELDS")
    task_id = integer_field(raw["id"], "id", fmt, MAX_ID)
    if not isinstance(raw["title"], str):
        raise RowProblem("TITLE_TYPE")
    title = raw["title"].strip()
    if not 1 <= len(title) <= 120:
        raise RowProblem("TITLE_RANGE")
    status = raw["status"]
    if not isinstance(status, str) or status not in STATUSES:
        raise RowProblem("STATUS_VALUE")
    priority = integer_field(raw["priority"], "priority", fmt, 5)
    return {"id": task_id, "title": title, "status": status, "priority": priority}
```

`strict=True` giúp phát hiện lỗi parser CSV; nó không kiểm tra tiêu đề, số cột hay miền `priority`. Đó vẫn là trách nhiệm của các hàm ứng dụng. `RawRecord` giữ lỗi số cột ở cấp bản ghi để chính sách `skip` có thể xử lý, còn lỗi khiến parser không nhận ra cấu trúc tệp sẽ dừng toàn đợt.

Ràng buộc SQL là lớp kiểm tra bổ sung, không thay thế `normalize_task`. SQLite có quy tắc kiểu riêng; không nên dựa vào khai báo `INTEGER` để diễn đạt toàn bộ hợp đồng đầu vào Python/JSON của dự án.

### 4.2. Nhập trong một giao dịch

Tiếp nối cùng tệp minh họa:

```python
def import_records(con, records, fmt, duplicates="error", on_error="atomic"):
    if duplicates not in {"error", "ignore", "update"}:
        raise ValueError("duplicates")
    if on_error not in {"atomic", "skip"}:
        raise ValueError("on_error")

    staged = {"inserted": 0, "updated": 0}
    ignored = 0
    issues = []
    committed = False

    try:
        con.execute("BEGIN IMMEDIATE")
        for record in records:
            try:
                task = normalize_task(record, fmt)
            except RowProblem as exc:
                issues.append({"record": record.number, "code": str(exc)})
                continue

            exists = con.execute(
                "SELECT 1 FROM tasks WHERE id = ?", (task["id"],)
            ).fetchone() is not None

            if exists and duplicates == "error":
                issues.append({"record": record.number, "code": "DUPLICATE_ID"})
                continue
            if exists and duplicates == "ignore":
                ignored += 1
                continue

            if exists:
                con.execute(
                    "UPDATE tasks SET title = ?, status = ?, priority = ? WHERE id = ?",
                    (task["title"], task["status"], task["priority"], task["id"]),
                )
                staged["updated"] += 1
            else:
                con.execute(
                    "INSERT INTO tasks (id, title, status, priority) VALUES (?, ?, ?, ?)",
                    tuple(task[field] for field in FIELDS),
                )
                staged["inserted"] += 1

        if issues and on_error == "atomic":
            con.execute("ROLLBACK")
        else:
            con.execute("COMMIT")
            committed = True
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise

    rejected = len(issues)
    applied = dict(staged) if committed else {"inserted": 0, "updated": 0}
    exit_code = (3 if rejected else 0) if committed else 2
    return {
        "received": len(records),
        "staged": staged,
        "applied": applied,
        "ignored": ignored,
        "rejected": rejected,
        "committed": committed,
        "issues": issues,
        "exit_code": exit_code,
    }
```

Các giá trị dữ liệu được truyền bằng placeholder `?`. Tên bảng và tên cột do mã nguồn cố định. Hàm chỉ bắt `RowProblem` để bỏ một bản ghi. Mọi lỗi từ SQLite đi ra ngoài vòng lặp, qua nhánh rollback, rồi được CLI báo là lỗi toàn đợt. Nhánh `BaseException` chỉ dọn giao dịch rồi ném lại, không biến thao tác ngắt chương trình thành thành công.

Không commit bên trong vòng lặp: nếu đã commit công việc đầu tiên thì rollback ở công việc thứ ba không thể khôi phục tính nguyên khối của cả đợt. Cũng không dùng số đếm thay đổi tích lũy của kết nối thay cho `applied`, vì báo cáo cần thể hiện rõ quyết định commit của **đợt hiện tại**.

### 4.3. Xuất và ghép CLI

Quy tắc xuất: bốn trường theo thứ tự cố định, bản ghi tăng dần theo `id`, giữ nguyên số nguyên trong JSON, CSV tự bao trường khi cần, UTF-8 không BOM khi ghi. Tập rỗng xuất CSV có header hoặc JSON `[]` kèm ký tự xuống dòng cuối tệp.

```python
def export_text(con, fmt):
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, title, status, priority FROM tasks ORDER BY id"
    ).fetchall()
    tasks = [
        normalize_task(RawRecord(i, dict(row)), "json")
        for i, row in enumerate(rows, start=1)
    ]
    if fmt == "json":
        text = json.dumps(tasks, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    elif fmt == "csv":
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(tasks)
        text = stream.getvalue()
    else:
        raise FileProblem("FORMAT")
    return text, len(tasks)


def write_new(path, text):
    created = False
    try:
        with path.open("x", encoding="utf-8", newline="") as target:
            created = True
            target.write(text)
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise


def open_existing(path, mode):
    uri = path.resolve().as_uri() + "?mode=" + mode
    return sqlite3.connect(uri, uri=True, autocommit=True, timeout=5.0)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fixture task CSV/JSON I/O")
    parser.add_argument("--db", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    imp = commands.add_parser("import")
    imp.add_argument("file", type=Path)
    imp.add_argument("--format", choices=("csv", "json"), required=True)
    imp.add_argument("--duplicates", choices=("error", "ignore", "update"), default="error")
    imp.add_argument("--on-error", choices=("atomic", "skip"), default="atomic")
    exp = commands.add_parser("export")
    exp.add_argument("file", type=Path)
    exp.add_argument("--format", choices=("csv", "json"), required=True)
    args = parser.parse_args(argv)

    con = None
    try:
        if args.command == "init":
            if args.db.exists():
                raise FileProblem("DB_ALREADY_EXISTS")
            con = sqlite3.connect(args.db, autocommit=True)
            con.execute(SCHEMA)
            print(json.dumps({"initialized": True}))
            return 0

        if args.command == "import":
            records = read_records(args.file, args.format)
            con = open_existing(args.db, "rw")
            report = import_records(
                con, records, args.format, args.duplicates, args.on_error
            )
            print(json.dumps(report, ensure_ascii=False))
            return report["exit_code"]

        if args.file.resolve() == args.db.resolve():
            raise FileProblem("OUTPUT_IS_DATABASE")
        con = open_existing(args.db, "ro")
        text, count = export_text(con, args.format)
        write_new(args.file, text)
        print(json.dumps({"exported": count, "format": args.format}))
        return 0
    except FileProblem as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    except UnicodeError:
        print(json.dumps({"error": "TEXT_ENCODING"}), file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, RowProblem):
        print(json.dumps({"error": "IO_OR_DATABASE"}), file=sys.stderr)
        return 1
    finally:
        if con is not None:
            con.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Nhánh xuất đọc và xác thực toàn bộ dữ liệu trước khi mở tệp đích. Chế độ `"x"` từ chối nếu đích đã tồn tại, kể cả khi người dùng chọn nhầm một tệp đầu ra cũ. Khi ghi/đóng thất bại trong tiến trình, mã cố xóa tệp mới chưa hoàn chỉnh; nó không xóa tệp có sẵn vì `created` vẫn là `False` nếu mở độc quyền thất bại.

Đây **không phải** cơ chế xuất chống mọi sự cố: tiến trình bị kết thúc đột ngột có thể để lại tệp mới dở dang; người đọc đồng thời có thể thấy tệp trước khi ghi xong. Không có giao dịch chung giữa SQLite và hệ thống tệp. Nếu cần công bố bản xuất nguyên khối cho nhiều tiến trình, phải thiết kế thêm bước ghi tệp tạm và công bố, chính sách ghi đè, dọn dẹp và kiểm thử phù hợp. `init` cũng giả định một người học quản lý các đường dẫn fixture, không phải nhiều tiến trình tranh nhau khởi tạo.

## 5. Sản phẩm mẫu: Fixture A xác minh trùng và lỗi không lẫn nhau

### 5.1. Đề đối chiếu

Giả sử **mỗi ca A bắt đầu độc lập** từ bảng `tasks` đúng schema trên, có hai dòng sau; đây là trạng thái cho trước, không phải kết quả của lệnh đã chạy:

| id | title | status | priority |
|---:|---|---|---:|
| 101 | Soạn lịch tuần | todo | 2 |
| 104 | Rà soát tài liệu | doing | 3 |

Tệp fixture hư cấu `tasks-a.csv`:

```csv
id,title,status,priority
102,"Chuẩn bị bảng, bút",todo,2
101,Cập nhật lịch tuần,done,1
103,,todo,3
102,Chuẩn bị phòng học,doing,4
105,Kiểm tra bảng tin,doing,2
```

Trước khi xem phần tự đối chiếu, hãy phân loại từng bản ghi và dự đoán bảng cuối cùng cho bốn cấu hình. Không lấy DB của ca này làm đầu vào cho ca tiếp theo.

**Lệnh minh họa tĩnh cho ca A1, chưa thực thi:** `lab-a.db` được giả định đã có đúng trạng thái đầu vào của ca.

```text
python task_io.py --db lab-a.db import tasks-a.csv --format csv --duplicates error --on-error atomic
```

### 5.2. Tự đối chiếu theo từng bản ghi

| record | Diễn giải | `error` | `ignore` | `update` |
|---:|---|---|---|---|
| 1 | `102` chưa tồn tại, tiêu đề có dấu phẩy hợp lệ | Thêm tạm | Thêm tạm | Thêm tạm |
| 2 | `101` có từ trước | Từ chối | Giữ bản cũ | Cập nhật |
| 3 | `103` có tiêu đề rỗng | Từ chối | Từ chối | Từ chối |
| 4 | `102` đã được record 1 thêm tạm | Từ chối | Giữ bản record 1 | Cập nhật bằng record 4 |
| 5 | `105` mới và hợp lệ | Thêm tạm | Thêm tạm | Thêm tạm |

**Báo cáo JSON kỳ vọng của A1: `error + atomic`, không phải đầu ra đã chạy:**

```json
{"received": 5, "staged": {"inserted": 2, "updated": 0}, "applied": {"inserted": 0, "updated": 0}, "ignored": 0, "rejected": 3, "committed": false, "issues": [{"record": 2, "code": "DUPLICATE_ID"}, {"record": 3, "code": "TITLE_RANGE"}, {"record": 4, "code": "DUPLICATE_ID"}], "exit_code": 2}
```

Bảng cuối A1 kỳ vọng vẫn chỉ có `101` và `104`, giữ nguyên mọi trường. `staged.inserted = 2` không có nghĩa là `102` và `105` đã được lưu.

**Các ca độc lập còn lại, số liệu kỳ vọng:**

| Ca | Cấu hình | staged thêm/cập nhật | applied thêm/cập nhật | ignored | rejected | committed | Mã thoát |
|---|---|---|---|---:|---:|---|---:|
| A2 | `error + skip` | 2 / 0 | 2 / 0 | 0 | 3 | true | 3 |
| A3 | `ignore + skip` | 2 / 0 | 2 / 0 | 2 | 1 | true | 3 |
| A4 | `update + skip` | 2 / 2 | 2 / 2 | 0 | 1 | true | 3 |

A2 có cùng danh sách `issues` với A1. A3 và A4 chỉ có `[{"record": 3, "code": "TITLE_RANGE"}]`.

**Trạng thái bảng kỳ vọng sau A2 hoặc A3:**

| id | title | status | priority |
|---:|---|---|---:|
| 101 | Soạn lịch tuần | todo | 2 |
| 102 | Chuẩn bị bảng, bút | todo | 2 |
| 104 | Rà soát tài liệu | doing | 3 |
| 105 | Kiểm tra bảng tin | doing | 2 |

A2 và A3 cho cùng dữ liệu cuối, nhưng báo cáo khác vì `ignore` là một quyết định hợp lệ, còn `error` là một lỗi nghiệp vụ.

**Trạng thái bảng kỳ vọng sau A4:**

| id | title | status | priority |
|---:|---|---|---:|
| 101 | Cập nhật lịch tuần | done | 1 |
| 102 | Chuẩn bị phòng học | doing | 4 |
| 104 | Rà soát tài liệu | doing | 3 |
| 105 | Kiểm tra bảng tin | doing | 2 |

Nếu đổi A4 thành `update + atomic`, record 3 vẫn buộc hủy cả đợt: staged là 2 thêm/2 cập nhật, applied là 0/0 và bảng trở lại trạng thái ban đầu. Cho phép cập nhật trùng không phải là cho phép nhập dữ liệu sai.

### 5.3. Khép kín sản phẩm từ CSV nhập đến CSV xuất

Sản phẩm của ca A4 gồm mã tham chiếu tự chứa ở mục 4, fixture đầu vào `tasks-a.csv`, báo cáo dưới đây và bản CSV xuất từ trạng thái cuối A4. Các thành phần này mô tả trọn đường đi đọc → xác thực → cập nhật DB → báo cáo → xuất; tất cả vẫn là đặc tả tĩnh, chưa thực thi.

**Báo cáo JSON đầy đủ kỳ vọng của A4:**

```json
{"received": 5, "staged": {"inserted": 2, "updated": 2}, "applied": {"inserted": 2, "updated": 2}, "ignored": 0, "rejected": 1, "committed": true, "issues": [{"record": 3, "code": "TITLE_RANGE"}], "exit_code": 3}
```

Giả định `lab-a4.db` là DB fixture có đúng trạng thái cuối A4 và `exported-a4.csv` là đường dẫn mới, lệnh minh họa tĩnh là:

```text
python task_io.py --db lab-a4.db export exported-a4.csv --format csv
```

**Nội dung tệp xuất hoàn chỉnh kỳ vọng:**

```csv
id,title,status,priority
101,Cập nhật lịch tuần,done,1
102,Chuẩn bị phòng học,doing,4
104,Rà soát tài liệu,doing,3
105,Kiểm tra bảng tin,doing,2
```

Báo cáo xuất kỳ vọng là `{"exported": 4, "format": "csv"}`, mã thoát 0. Không có dòng `103` vì bản ghi đó chưa bao giờ hợp lệ; không có dấu phẩy trong tiêu đề `102` sau A4 vì record 4 đã thay tiêu đề của record 1.

Ba quyết định thiết kế cần giải thích được:

1. **Dùng `id` làm danh tính:** record 4 cập nhật đúng công việc `102`, không tạo thêm dòng chỉ vì tiêu đề khác; do đó 5 lượt xử lý không đồng nghĩa 5 dòng cuối.
2. **Xác thực trước chính sách trùng:** record 3 bị từ chối độc lập với lựa chọn `update`; ứng dụng không ghi tiêu đề rỗng chỉ để hoàn tất đợt nhập.
3. **Tách đếm tạm khỏi đếm đã áp dụng:** A4 commit nên hai nhóm số bằng nhau; biến thể `update + atomic` ở trên rollback nên cùng thao tác tạm nhưng `applied` bằng 0. Báo cáo không thể chỉ có một bộ đếm “đã nhập”.

Nhánh ngoại lệ thông thường: nếu đường dẫn xuất đã tồn tại, lệnh xuất kỳ vọng trả mã 1 với lỗi `IO_OR_DATABASE`, giữ nguyên tệp cũ và không thay đổi DB A4. Lỗi công bố tệp xuất không đảo ngược đợt nhập đã commit; đây là hai thao tác khác nhau, không phải một giao dịch chung.

## 6. Fixture B: xuất, nhập lại và tính ổn định

Ca B độc lập với A, bắt đầu từ bảng `tasks` rỗng, dùng tệp hư cấu `tasks-b.json`:

```json
[
  {"id": 106, "title": "Gửi bản nháp", "status": "todo", "priority": 2},
  {"id": 107, "title": "Đọc hướng dẫn", "status": "done", "priority": 1}
]
```

**Chuỗi lệnh minh họa tĩnh, chưa thực thi; mọi đường dẫn đích đều là fixture mới:**

```text
python task_io.py --db lab-b.db init
python task_io.py --db lab-b.db import tasks-b.json --format json --duplicates error --on-error atomic
python task_io.py --db lab-b.db export exported-b.csv --format csv
python task_io.py --db lab-b.db export exported-b.json --format json
python task_io.py --db lab-roundtrip.db init
python task_io.py --db lab-roundtrip.db import exported-b.csv --format csv --duplicates error --on-error atomic
```

Báo cáo nhập JSON kỳ vọng: `received=2`, staged và applied đều 2 thêm/0 cập nhật, `ignored=0`, `rejected=0`, `committed=true`, `issues=[]`, `exit_code=0`. Hai lệnh xuất kỳ vọng báo `exported=2`, định dạng tương ứng và mã thoát 0.

**Nội dung CSV xuất kỳ vọng, chưa được tạo bằng chương trình:**

```csv
id,title,status,priority
106,Gửi bản nháp,todo,2
107,Đọc hướng dẫn,done,1
```

JSON xuất kỳ vọng là mảng hai công việc trên, với số nguyên không đặt trong nháy kép và các khóa theo thứ tự `id`, `title`, `status`, `priority`. Mã dùng thụt lề 2 khoảng trắng và có một ký tự xuống dòng cuối tệp; không yêu cầu giữ cách xuống dòng hay khoảng trắng của tệp nhập.

Phép đối chiếu vòng khứ hồi là:

```text
normalize(nhập JSON) = dữ liệu DB B
                    = dữ liệu DB mới sau khi nhập CSV được xuất từ B
```

So sánh tập bộ giá trị đã chuẩn hóa và sắp theo `id`, không so từng byte CSV với JSON. Bản CSV của công việc có dấu phẩy trong fixture A phải bao tiêu đề bằng nháy kép, nhưng khi đọc lại, dấu bao đó không phải một phần tiêu đề.

Nhập lại fixture B vào **chính DB B** có kết quả kỳ vọng khác với nhập vào DB rỗng:

- `error + atomic`: 2 bản ghi bị từ chối vì trùng, không đổi dữ liệu, mã thoát 2.
- `ignore + atomic`: ignored bằng 2, không thêm/cập nhật, commit không có thay đổi, mã thoát 0.
- `update + atomic`: updated bằng 2 dù giá trị giống hệt, không thêm dòng, mã thoát 0.

Tính lặp ổn định của **trạng thái dữ liệu** không đồng nghĩa với báo cáo của hai lần nhập phải giống nhau.

## 7. Kế hoạch kiểm chứng bằng fixture, không dựa vào thông báo thành công

Bảng dưới là đặc tả ca kiểm tra tĩnh. Mỗi ca dùng DB ban đầu được mô tả riêng; cột kết quả là kỳ vọng, chưa được kiểm chứng bằng thực thi trong bài.

| Ca | Thay đổi fixture hoặc điều kiện | Kỳ vọng cần đối chiếu |
|---|---|---|
| C1 | CSV chỉ có header đúng, DB rỗng | received 0, commit true, không lỗi; xuất CSV còn header, JSON là `[]` |
| C2 | JSON `[]`, DB có hai công việc B | Nhập không xóa hai công việc có sẵn |
| C3 | Header CSV thiếu `priority` | `CSV_HEADER`, mã 1, không có giao dịch nhập |
| C4 | Một bản ghi CSV thiếu ô cuối, chọn `skip` | `CSV_COLUMNS` đúng record; các bản ghi hợp lệ còn lại được commit |
| C5 | Một đối tượng JSON thiếu `title` hoặc có thêm `note` | `FIELDS`; `atomic` hủy đợt, không tự điền trường |
| C6 | `priority` JSON là `"2"`, `2.0` hoặc `true` | `PRIORITY_TYPE`; không chuyển kiểu ngầm |
| C7 | `priority` JSON là số nguyên 6 | `PRIORITY_RANGE`; không tự kẹp về 5 |
| C8 | `id` JSON là số nguyên 0 | `ID_RANGE`; không để SQLite tự chọn ID |
| C9 | `status` là `Todo` | `STATUS_VALUE`; không tự đổi chữ hoa/thường |
| C10 | Tiêu đề chỉ có khoảng trắng | `TITLE_RANGE` sau `strip()` |
| C11 | Một bản ghi sai có `id=108`, sau đó bản hợp lệ có cùng ID | Bản sai bị từ chối; với `skip`, bản hợp lệ vẫn được thêm |
| C12 | JSON đúng cú pháp nhưng gốc là một đối tượng đơn | `JSON_ROOT`, không tự bọc thành mảng |
| C13 | Tên khóa bị lặp trong một đối tượng JSON | `JSON_KEY_REPEAT`, dừng cấp tệp, không ghi DB |
| C14 | Tệp CSV/JSON sai cú pháp ở phần cuối | Mã 1, không lưu các bản ghi đầu tệp |
| C15 | Tệp đích xuất đã tồn tại | Mã 1, nội dung tệp cũ và DB không đổi |
| C16 | Không lấy được quyền ghi hoặc phát sinh lỗi DB trong đợt | Không báo partial thành công; rollback thay đổi chưa commit, mã 1 |

Với một ca nhập, bằng chứng mong muốn gồm: trạng thái bảng trước, nội dung fixture, các cờ CLI, mã thoát, báo cáo và trạng thái bảng sau. Một dòng `committed=true` không thay thế phép đối chiếu dữ liệu; một lỗi được in ra cũng chưa chứng minh các thay đổi trước nó đã rollback.

Với lỗi hệ thống, hàm không trả báo cáo nghiệp vụ đầy đủ. Không tự suy ra `applied` từ các số đếm tạm trong log. Nếu mất kết nối hoặc mất tiến trình ngay thời điểm commit, lần vận hành tiếp theo cần đối chiếu DB trước khi quyết định nhập lại; các fixture trên không mô phỏng tình huống sự cố đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tách CSV bằng `split(",")`, khiến tiêu đề `Chuẩn bị bảng, bút` thành hai ô | Nhầm ký tự phân cách với dấu phẩy nằm trong trường được bao; lệch số cột | Dùng `csv.reader` với `newline=""`, kiểm tra header rồi số ô; khi xuất dùng `csv.DictWriter` để bao trường đúng |
| Ép `int()` cho mọi giá trị JSON hoặc chấp nhận `true` là số nguyên | Hợp đồng kiểu bị nới ngầm; `"2"`, `2.0`, `true` có thể bị coi như `2` hoặc `1` | CSV chuyển kiểu sau khi kiểm tra chữ số; JSON yêu cầu `type(value) is int`, sau đó kiểm tra miền |
| Dùng `INSERT OR REPLACE` để thực hiện chính sách `update` | Cơ chế thay thế có thể xóa rồi chèn, không diễn đạt cùng ý nghĩa với sửa ba trường của bản đang có | Xác định tồn tại theo `id`; dùng `UPDATE` tường minh như mục 4.2 |
| Thấy `id` trùng và `ignore` thì bỏ qua luôn bước xác thực | Bản ghi sai bị tính `ignored` thay vì `rejected`; báo cáo che mất lỗi dữ liệu | Chạy `normalize_task` trước tra cứu trùng; chỉ tăng `ignored` khi bản ghi đã hợp lệ |
| Commit từng dòng rồi báo `atomic`, hoặc in `staged` như số đã lưu | Thay đổi đầu đợt đã bền vững nên rollback cuối đợt không còn nguyên khối; báo cáo sai trạng thái | Dùng một giao dịch cho cả đợt; chỉ gán `applied=staged` sau COMMIT, nếu rollback thì `applied=0/0` |
| Bắt mọi lỗi DB rồi tiếp tục như `skip` | Nhầm lỗi hệ thống với lỗi nghiệp vụ dự kiến; phần xử lý còn lại không đáng tin | Chỉ bắt `RowProblem` trong vòng lặp; lỗi SQLite đi ra nhánh rollback và CLI trả mã 1 |
| Mở tệp xuất bằng `"w"` hoặc coi xuất lỗi là nhập đã thất bại | Có thể mất bản xuất cũ; nhầm phạm vi giữa giao dịch DB và ghi tệp | Xác thực dữ liệu trước, mở đích mới bằng `"x"`; báo lỗi xuất riêng, không tuyên bố đã rollback một lần nhập trước đó |

## Bài thực hành

Không chạy chương trình. Mỗi bài là một ca độc lập với DB đầu vào riêng; chỉ viết trạng thái và báo cáo **kỳ vọng** theo hợp đồng, không dùng kết quả bài trước làm đầu vào bài sau.

1. **Nhập bổ sung cơ bản.** DB có đúng hai công việc B: `106, Gửi bản nháp, todo, 2` và `107, Đọc hướng dẫn, done, 1`. Tệp JSON là `[{"id":108,"title":"Sắp xếp tài liệu","status":"todo","priority":3}]`, chọn `error + atomic`. Hãy ghi các bộ đếm, `committed`, `issues`, mã thoát và toàn bộ ID cuối; giải thích có xóa `106`, `107` vì vắng trong tệp hay không.
2. **Biên giữa trùng và dữ liệu sai.** Bắt đầu lại từ hai dòng đầu của fixture A (`101`, `104`), nhập đúng `tasks-a.csv` nhưng chọn `ignore + atomic`. Hãy ghi báo cáo kỳ vọng đầy đủ, trạng thái bảng cuối và giải thích vì sao cho phép bỏ qua trùng vẫn chưa đủ để commit.
3. **Lỗi trước bản ghi hợp lệ cùng ID.** DB rỗng, chọn JSON `error + skip` với đúng bốn bản ghi dưới đây. Hãy ghi mã lỗi theo `record`, báo cáo tổng và hai dòng cuối đã chuẩn hóa; xác định bản ghi lỗi có giữ chỗ cho `202` hay không.

   ```json
   [
     {"id":201,"title":"  Chuẩn bị phiếu  ","status":"todo","priority":2},
     {"id":202,"title":"Đọc bản nháp","status":"doing","priority":"2"},
     {"id":202,"title":"Đọc bản nháp","status":"doing","priority":2},
     {"id":203,"title":"   ","status":"todo","priority":1}
   ]
   ```

4. **Xuất–nhập lại có đối chiếu.** DB riêng có hai dòng: `302, Chuẩn bị giấy, bút, doing, 2` (toàn bộ `Chuẩn bị giấy, bút` là một tiêu đề) và `301, Tổng hợp nội dung, done, 1`. Hãy viết toàn bộ CSV xuất kỳ vọng, sau đó dự đoán bộ đếm khi nhập CSV này vào một DB rỗng với `error + atomic`. Dự đoán thêm lần nhập lại vào chính DB vừa nhập với `ignore + atomic`, và nêu đối tượng cần so sánh để xác minh vòng khứ hồi.
5. **Thiết kế mở rộng báo cáo, không sửa mã tham chiếu.** DB ban đầu có `401, Rà soát phiếu, doing, 3`. Ba bản ghi JSON hợp lệ lần lượt là cùng dòng `401` đó, rồi `401, Rà soát phiếu, doing, 2`, rồi `402, Sắp xếp bàn, todo, 2`; chọn `update + atomic`. Nhóm muốn không đếm bản giống hệt vào `updated`. Hãy đề xuất trường `unchanged`, vị trí so sánh, bất biến tổng số bản ghi mới và báo cáo kỳ vọng; giải thích vì sao không thể chỉ bỏ tăng `updated`.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `received=1`, `staged={inserted:1, updated:0}`, `applied={inserted:1, updated:0}`, `ignored=0`, `rejected=0`, `committed=true`, `issues=[]`, `exit_code=0`. ID cuối là `106,107,108`; cả hai dòng cũ giữ nguyên. Đây là nhập bổ sung/cập nhật, không phải đồng bộ thay thế toàn bộ bảng. Việc xóa công việc vắng mặt là tính năng khác và cần hợp đồng riêng.
2. Báo cáo kỳ vọng:

   ```json
   {"received":5,"staged":{"inserted":2,"updated":0},"applied":{"inserted":0,"updated":0},"ignored":2,"rejected":1,"committed":false,"issues":[{"record":3,"code":"TITLE_RANGE"}],"exit_code":2}
   ```

   Bảng cuối chỉ còn `101, Soạn lịch tuần, todo, 2` và `104, Rà soát tài liệu, doing, 3`, đúng trạng thái ban đầu. Record 3 có tiêu đề rỗng, không phải lỗi trùng; `ignore` không làm nó hợp lệ và `atomic` buộc rollback cả hai lần thêm tạm.
3. `issues=[{record:2, code:PRIORITY_TYPE},{record:4, code:TITLE_RANGE}]`. `received=4`, staged và applied cùng `{inserted:2, updated:0}`, `ignored=0`, `rejected=2`, `committed=true`, `exit_code=3`. Bảng cuối là `201, Chuẩn bị phiếu, todo, 2` và `202, Đọc bản nháp, doing, 2`. Tiêu đề `201` được `strip()`; record 2 sai kiểu nên chưa đi tới thao tác DB, không chiếm ID của record 3.
4. CSV xuất kỳ vọng:

   ```csv
   id,title,status,priority
   301,Tổng hợp nội dung,done,1
   302,"Chuẩn bị giấy, bút",doing,2
   ```

   Lần nhập vào DB rỗng: `received=2`, staged/applied cùng 2 thêm, 0 cập nhật; ignored/rejected đều 0, commit true, issues rỗng, mã 0. Lần nhập lại với `ignore`: `received=2`, staged/applied cùng 0/0, ignored 2, rejected 0, commit true, issues rỗng, mã 0. So sánh các bộ bốn giá trị đã chuẩn hóa, sắp theo `id` giữa DB gốc và DB nhập lại; không so byte CSV với JSON. Dấu nháy bao trường không thuộc tiêu đề trong DB.
5. Đây là **hợp đồng mở rộng được đề xuất**, không phải hành vi của mã hiện tại. Sau xác thực và sau khi tìm thấy ID, đọc ba trường hiện có để so sánh trước `UPDATE`: giống hệt thì tăng `unchanged`, khác thì UPDATE và tăng `staged.updated`. Kỳ vọng `received=3`, staged/applied là 1 thêm/1 cập nhật, `unchanged=1`, ignored/rejected 0, commit true, issues rỗng, mã 0. Bất biến mới là `received = staged.inserted + staged.updated + unchanged + ignored + rejected`; `unchanged` đếm lượt được nhận diện là giống nhau trong giao dịch, không phải số dòng được ghi. Phải cập nhật mã, hợp đồng báo cáo, fixture và kỳ vọng mã thoát nếu cần. Chỉ bỏ tăng `updated` sẽ làm mất một lượt khỏi phép đối chiếu tổng. Với mã gốc chưa mở rộng, kết quả vẫn là 1 thêm/2 cập nhật.

</details>

## Câu hỏi tự kiểm tra

1. `csv.reader(strict=True)` đã đủ chứng minh header, kiểu số và miền `priority` hợp lệ chưa? Vì sao?
2. Nếu cuối tệp JSON sai cú pháp, `skip` có được giữ các bản ghi đầu tệp không? Điều gì trong thứ tự xử lý ngăn ghi một phần?
3. Vì sao nhập lại với `update` có thể giữ nguyên toàn bộ trạng thái dữ liệu nhưng vẫn có `updated > 0`?
4. Vì sao JSON `true` phải bị từ chối ở trường số dù trong Python `bool` kế thừa `int`?
5. Sau rollback, `ignored > 0` và `staged.inserted > 0` có mâu thuẫn với `applied.inserted=0` không?
6. Những thuộc tính nào phải giữ khi xuất CSV rồi nhập lại để so với DB gốc? Có cần giữ nguyên từng byte tệp nhập ban đầu không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. `strict=True` chỉ hỗ trợ kiểm tra cấu trúc CSV mà parser nhận diện; ứng dụng còn phải so header, đếm cột, chuyển kiểu theo hợp đồng và kiểm tra miền giá trị.
2. Không. Lỗi cú pháp là lỗi cấp tệp, không phải bản ghi được phép bỏ qua; chương trình đọc và phân tích toàn bộ tệp trước `BEGIN IMMEDIATE`, nên chưa bắt đầu nhập vào DB.
3. Hợp đồng gốc đếm lượt UPDATE cho mọi bản ghi hợp lệ có ID tồn tại, kể cả ba trường không đổi. Tính ổn định của trạng thái không kéo theo tính bất biến của số thao tác trong báo cáo.
4. Mô hình yêu cầu số nguyên nghiệp vụ, không phải giá trị logic. `type(value) is int` phân biệt chúng; chấp nhận `True` như 1 sẽ làm lệch hợp đồng kiểu JSON đã công bố.
5. Không. `ignored` và `staged` ghi lại quá trình phân loại trên trạng thái tạm; `applied` mới thể hiện phần đã commit. Rollback xóa thay đổi tạm nhưng không xóa lịch sử phân loại trong báo cáo.
6. Phải giữ ID, tiêu đề sau chuẩn hóa, trạng thái, giá trị và kiểu số, đủ bốn trường; so các bộ giá trị theo thứ tự ID ổn định. Không cần giữ byte, khoảng trắng hay kiểu bao trường của nguồn vì chúng là biểu diễn định dạng, không phải dữ liệu mô hình.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ hợp đồng CSV: UTF-8/BOM khi đọc, header đúng thứ tự, quy tắc bao trường và chuyển số.
- [ ] Ghi rõ hợp đồng JSON: gốc là mảng, đủ đúng bốn khóa, không chấp nhận khóa lặp hay số viết thành chuỗi.
- [ ] Đối chiếu kiểu và miền từng trường, có trường hợp `priority=6`, JSON boolean và tiêu đề chỉ có khoảng trắng.
- [ ] Chứng minh xác thực diễn ra trước xét trùng; bản ghi sai không chiếm ID của bản hợp lệ đến sau.
- [ ] Phân biệt trùng với DB sẵn có và trùng trong cùng đợt; dự đoán đúng `error`, `ignore`, `update`.
- [ ] Tách lỗi cấp tệp, bản ghi và hệ thống; chỉ lỗi bản ghi dự kiến được xử lý bằng `skip`.
- [ ] Giữ một giao dịch cho cả đợt, không commit trong vòng lặp; đối chiếu trạng thái đầu/cuối của ca rollback.
- [ ] Kiểm tra tổng `received`, staged/applied, danh sách issues theo record và mã thoát cho cả ca thành công lẫn có lỗi.
- [ ] Đặc tả tập rỗng và bản xuất tăng theo ID, giữ kiểu số JSON, bao đúng tiêu đề CSV có dấu phẩy; đối chiếu vòng khứ hồi theo giá trị.
- [ ] Xác nhận đích xuất phải là đường dẫn mới, tệp cũ không bị ghi đè; mọi kết quả trong tài liệu là kỳ vọng từ fixture hư cấu, không nhận là nhật ký thực thi.

## Tổng kết

Kết quả cần đạt là một giao diện nhập/xuất có thể giải thích từ đầu vào đến trạng thái cuối: parser quyết định đọc được gì, validator quyết định cái gì đúng, chính sách trùng quyết định giữ hay đổi bản cũ, và giao dịch quyết định thay đổi nào thật sự được lưu.

## Tài liệu tham khảo

- [Python 3.12 — csv](https://docs.python.org/3.12/library/csv.html): tra cứu `reader`, `DictWriter`, `newline` và cách xử lý trường CSV được bao.
- [Python 3.12 — json](https://docs.python.org/3.12/library/json.html): tra cứu `load`, `dump`, `object_pairs_hook`, `parse_constant` và kiểu dữ liệu JSON.
- [Python 3.12 — sqlite3: transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute): đối chiếu hành vi `autocommit=True` và việc điều khiển giao dịch tường minh.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): tra cứu `BEGIN IMMEDIATE`, COMMIT, ROLLBACK và giới hạn một giao dịch ghi đồng thời.
- [SQLite — The ON CONFLICT Clause](https://www.sqlite.org/lang_conflict.html): phân biệt chính sách xung đột SQL, đặc biệt tác động của REPLACE so với UPDATE.
