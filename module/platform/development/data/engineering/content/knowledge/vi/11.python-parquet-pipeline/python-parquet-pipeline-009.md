# Đối chiếu khóa và giá trị từng dòng giữa lần chạy tăng dần và lần dựng lại toàn bộ

Hai lần chạy cùng trả 8290 thực nhận chưa đủ chứng minh chúng tương đương. Một lượt có thể tăng sai 10, một lượt khác giảm 10, khiến tổng không đổi. Một tập dữ liệu cũng có thể thiếu lượt thứ hai của đơn 81 nhưng vẫn giữ đủ 100 mã đơn.

Đối chiếu đáng tin cậy cần xác định cùng nguồn, hợp đồng và phạm vi; kiểm tra schema và grain; so tập khóa hai chiều; sau đó so captured, refunded và fee theo từng khóa. Các tổng kiểm soát giúp giải thích ảnh hưởng nhưng không thay thế bằng chứng chi tiết.

Bài dùng Python, PyArrow và DuckDB trong tình huống **`doi-soat-thanh-toan`** để so đầu ra tăng dần có phát lại trang B với đầu ra dựng lại toàn bộ trong thư mục khác. Cách làm này áp dụng cho kiểm chứng mô hình dbt, tác vụ Spark và thay đổi pipeline warehouse hoặc lakehouse trong quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa tính tương đương theo grain, khóa, kiểu, phạm vi và ba khoản tiền.
- Phân biệt lượt thanh toán với đơn và lần nhận từ API.
- Kiểm tra khóa trùng/thiếu trước khi join đối chiếu để tránh fanout.
- Tách khóa thiếu, khóa thừa và giá trị sai, đồng thời so hai chiều toàn bộ năm cột.
- Kiểm chứng phát lại B và khởi động lại sau công bố nhưng trước lưu con trỏ.
- Tìm đúng lượt mất, sửa dữ kiện chi tiết và đối chiếu lại mà không chỉ chỉnh tổng báo cáo.

## 2. Hợp đồng dữ liệu và phạm vi so sánh

Tệp đầu vào là **`12-payments.csv`**, với header:

```text
order_id,attempt,captured,refunded,fee
```

Cả năm cột là số nguyên. order_id và attempt dương; captured/refunded/fee không âm và cùng đơn vị; refunded không vượt captured của chính lượt. Không tự gắn VND, USD hoặc nhân/chia hệ số tiền chưa được tình huống cung cấp.

### 2.1. Khóa và chỉ tiêu

- Một cặp **`(order_id, attempt)`** là một lượt.
- Một order_id có thể có nhiều lượt, mỗi lượt có phí riêng.
- Cùng khóa/cùng ba khoản tiền là gửi lại, không tạo thêm lượt nghiệp vụ.
- Cùng khóa/khác tiền phải được báo đối soát; tình huống không cho phép tự chọn first/last.
- Đơn thành công nếu có ít nhất một lượt **`captured > 0`**, kể cả đơn đã hoàn hết.
- Thực nhận là **`SUM(captured - refunded - fee)`** trên mọi lượt trong phạm vi.

Lượt `captured=0, refunded=0, fee=1` hợp lệ và có net -1. Không thêm ràng buộc net từng lượt không âm hoặc fee không vượt captured.

### 2.2. Hai đường cần so

```text
Đường tăng dần:
CSV → trang A 80 dòng → trang B 30 dòng → nhận lại B
    → công bố A/B một lần → đọc các file được công bố

Đường dựng lại:
Cùng CSV, cùng hợp đồng → đọc đủ 110 dòng vào root thử khác
    → công bố một bộ dữ liệu đầy đủ → đọc các file của root đó
```

Không tính header vào số dòng. Thứ tự tệp chỉ để chia A/B, không tạo quy tắc nghiệp vụ về lượt mới nhất. Hai root phải tách biệt; đường dựng lại không đọc file hoặc bảng khóa đã được đường tăng dần biến đổi để làm đầu vào nghiệp vụ.

### 2.3. Tương đương theo dữ kiện, không theo bytes

Hai file Parquet có thể khác codec, row group hoặc metadata mà vẫn chứa cùng dữ kiện. Mục tiêu của bài là cùng năm giá trị tại mỗi khóa và cùng multiplicity theo grain.

Checksum file bảo vệ một bản vật lý cụ thể. Nó không phải tiêu chí bắt buộc để hai lần dựng có byte giống nhau, và cũng không thay đối chiếu khóa/giá trị giữa các đầu ra có layout khác.

## 3. Có đủ dữ kiện để tái tạo bộ thực hành

Nguồn mẫu trong kho học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`. Người học dùng tệp được cấp hoặc tạo đúng bộ mẫu trong thư mục thử riêng:

```python
import csv
from pathlib import Path

rows = []
for order_id in range(1, 81):
    rows.append((order_id, 1, 100, 100 if order_id <= 2 else 0, 1))
for order_id in range(81, 91):
    rows.append((order_id, 1, 0, 0, 1))
    rows.append((order_id, 2, 100 if order_id <= 86 else 0, 0, 1))
for order_id in range(91, 101):
    rows.append((order_id, 1, 0, 0, 1))
assert len(rows) == 110

path = Path("12-payments.csv")
if path.exists():
    raise FileExistsError("Dùng tệp đã có hoặc tạo thư mục thực hành mới")
with path.open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["order_id", "attempt", "captured", "refunded", "fee"])
    writer.writerows(rows)
```

Cấu trúc này giữ nguyên 80 lượt đầu ở trang A và 30 lượt còn lại ở B. Đơn 1/2 thu 100 rồi hoàn hết 100; đơn 81–90 có hai lượt; chỉ lượt 2 của đơn 81–86 thu 100; đơn 91–100 có một lượt không thu. Mọi lượt đều có fee 1.

Các ca mất lượt, dòng hoàn vượt thu và sai số bù nhau ở phía sau là **các thử nghiệm độc lập**, không cộng vào bộ chuẩn.

## 4. Chuẩn bị hai đầu ra có kiểm soát

Đoạn mã sau tạo dữ liệu Parquet và một sổ công bố bền vững cục bộ bằng SQLite trong thư viện chuẩn Python. Python/PyArrow/DuckDB vẫn là các công cụ xử lý/đối soát; SQLite ở đây chỉ quản lý file, khóa kiểm soát và cursor của lab.

Ví dụ giả định **một writer, filesystem cục bộ được kiểm soát**, không hứa cung cấp giao dịch phân tán cho object storage hay nhiều worker. File được ghi trước khi công bố metadata. SQLite transaction công bố file và bảng khóa cùng nhau; cursor được lưu ở transaction sau để diễn tập khoảng lỗi yêu cầu.

Lưu mã thành `build_attempts.py`:

```python
import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

COLS = ["order_id", "attempt", "captured", "refunded", "fee"]
MONEY = ["captured", "refunded", "fee"]
SCHEMA = pa.schema([pa.field(name, pa.int64(), nullable=False) for name in COLS])


def validate(raw):
    if len(raw) != 5:
        raise ValueError("COLUMN_COUNT_MISMATCH")
    if any(re.fullmatch(r"[+-]?[0-9]+", item.strip()) is None for item in raw):
        raise ValueError("INTEGER_REQUIRED")
    row = dict(zip(COLS, [int(item.strip()) for item in raw]))
    if any(not -(1 << 63) <= value <= (1 << 63) - 1 for value in row.values()):
        raise ValueError("INT64_OUT_OF_RANGE")
    if row["order_id"] <= 0 or row["attempt"] <= 0:
        raise ValueError("POSITIVE_REQUIRED")
    if any(row[name] < 0 for name in MONEY):
        raise ValueError("NON_NEGATIVE_REQUIRED")
    if row["refunded"] > row["captured"]:
        raise ValueError("REFUND_EXCEEDS_CAPTURE")
    return row


def read_source(path):
    rows, seen = [], {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if next(reader, None) != COLS:
            raise ValueError("HEADER_MISMATCH")
        for record_no, raw in enumerate(reader, start=1):
            try:
                row = validate(raw)
            except ValueError as error:
                raise ValueError(f"record {record_no}: {error}") from error
            key = (row["order_id"], row["attempt"])
            if key in seen:
                if seen[key] != row:
                    raise ValueError(f"KEY_VALUE_CONFLICT: {key}")
                raise ValueError("Fixture gốc phải có 110 lượt duy nhất")
            seen[key] = row
            rows.append(row)
    if len(rows) != 110:
        raise ValueError("Fixture gốc phải có 110 dòng dữ liệu")
    return rows


def canonical(rows):
    return sorted(rows, key=lambda row: (row["order_id"], row["attempt"]))


def signature(rows):
    values = [[row[name] for name in COLS] for row in canonical(rows)]
    data = json.dumps(values, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def open_control(root, mode, source_signature):
    root.mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    db = sqlite3.connect(root / "control.sqlite")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS metadata (
            name TEXT PRIMARY KEY, value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS published_files (
            batch_id TEXT PRIMARY KEY,
            relative_path TEXT NOT NULL UNIQUE,
            row_count INTEGER NOT NULL,
            captured_sum INTEGER NOT NULL,
            refunded_sum INTEGER NOT NULL,
            fee_sum INTEGER NOT NULL,
            input_signature TEXT NOT NULL,
            file_sha256 TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS control_attempts (
            order_id INTEGER NOT NULL,
            attempt INTEGER NOT NULL,
            captured INTEGER NOT NULL,
            refunded INTEGER NOT NULL,
            fee INTEGER NOT NULL,
            batch_id TEXT NOT NULL REFERENCES published_files(batch_id),
            PRIMARY KEY (order_id, attempt)
        );
        CREATE TABLE IF NOT EXISTS cursor_state (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            next_index INTEGER NOT NULL
        );
    """)
    with db:
        for name, value in [("mode", mode), ("source_signature", source_signature)]:
            previous = db.execute(
                "SELECT value FROM metadata WHERE name = ?", [name]
            ).fetchone()
            if previous is not None and previous[0] != value:
                raise ValueError(f"Root khác {name}; dùng thư mục thử riêng")
            db.execute("INSERT OR IGNORE INTO metadata VALUES (?, ?)", [name, value])
        db.execute("INSERT OR IGNORE INTO cursor_state VALUES (1, 0)")
    return db


def publish(db, root, batch_id, rows):
    sig = signature(rows)
    old = db.execute("""
        SELECT relative_path, input_signature, file_sha256
        FROM published_files WHERE batch_id = ?
    """, [batch_id]).fetchone()
    if old is not None:
        relative_path, old_sig, old_digest = old
        target = root / relative_path
        if old_sig != sig:
            raise ValueError("BATCH_CONTENT_CONFLICT")
        if digest_file(target) != old_digest:
            raise ValueError("PUBLISHED_FILE_CHANGED")
        if canonical(pq.read_table(target).to_pylist()) != canonical(rows):
            raise ValueError("PUBLISHED_VALUE_MISMATCH")
        print("Replay, không công bố lại:", batch_id)
        return

    # Lab chặn overlap giữa hai batch khác nhau để bắt buộc đối soát.
    for row in rows:
        previous = db.execute("""
            SELECT captured, refunded, fee FROM control_attempts
            WHERE order_id = ? AND attempt = ?
        """, [row["order_id"], row["attempt"]]).fetchone()
        if previous is not None:
            incoming = tuple(row[name] for name in MONEY)
            reason = "KEY_VALUE_CONFLICT" if previous != incoming else "CROSS_BATCH_REPLAY"
            raise ValueError(reason)

    relative_path = f"data/{batch_id}.parquet"
    target = root / relative_path
    if target.exists():
        if canonical(pq.read_table(target).to_pylist()) != canonical(rows):
            raise ValueError("UNPUBLISHED_FILE_CONFLICT")
    else:
        temporary = target.with_name(target.name + ".tmp")
        table = pa.Table.from_pylist(canonical(rows), schema=SCHEMA)
        table.validate(full=True)
        pq.write_table(table, temporary)
        os.replace(temporary, target)

    totals = [sum(row[name] for row in rows) for name in MONEY]
    with db:
        db.execute("""
            INSERT INTO published_files VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, [batch_id, relative_path, len(rows), *totals, sig, digest_file(target)])
        db.executemany("""
            INSERT INTO control_attempts VALUES (?, ?, ?, ?, ?, ?)
        """, [tuple(row[name] for name in COLS) + (batch_id,) for row in rows])
    print("Đã công bố:", batch_id)


def export_manifest(db, root):
    entries = []
    for batch_id, path, count, captured, refunded, fee in db.execute("""
        SELECT batch_id, relative_path, row_count, captured_sum, refunded_sum, fee_sum
        FROM published_files ORDER BY batch_id
    """).fetchall():
        keys = db.execute("""
            SELECT order_id, attempt FROM control_attempts
            WHERE batch_id = ? ORDER BY order_id, attempt
        """, [batch_id]).fetchall()
        entries.append({
            "batch_id": batch_id, "file": path, "row_count": count,
            "keys": [list(key) for key in keys],
            "totals": {"captured": captured, "refunded": refunded, "fee": fee},
        })
    report = {
        "context_id": "doi-soat-thanh-toan",
        "pyarrow_version": pa.__version__,
        "files": entries,
    }
    (root / "manifest-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["incremental", "full"])
    parser.add_argument("source", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--crash-after-b", action="store_true")
    args = parser.parse_args()
    rows = read_source(args.source)
    db = open_control(args.root, args.mode, signature(rows))
    sequence = ([("A", rows[:80]), ("B", rows[80:]), ("B", rows[80:])]
                if args.mode == "incremental" else [("FULL", rows)])
    try:
        next_index = db.execute(
            "SELECT next_index FROM cursor_state WHERE singleton = 1"
        ).fetchone()[0]
        if not 0 <= next_index <= len(sequence):
            raise ValueError("CURSOR_OUT_OF_RANGE")
        for index in range(next_index, len(sequence)):
            batch_id, page = sequence[index]
            publish(db, args.root, batch_id, page)
            if args.crash_after_b and args.mode == "incremental" and index == 1:
                raise SystemExit("B đã công bố; cursor vẫn trước B để diễn tập")
            with db:
                db.execute("""
                    UPDATE cursor_state SET next_index = ? WHERE singleton = 1
                """, [index + 1])
        export_manifest(db, args.root)
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

Bảng `published_files` và các `control_attempts` cùng batch là danh sách file đã công bố kèm số dòng, tập khóa và tổng ba khoản tiền. `manifest-report.json` là bản xuất để xem/nộp; nguồn có thẩm quyền công bố của lab là transaction trong `control.sqlite`, không phải sự tồn tại riêng của bản JSON.

Dữ liệu input được giữ trong bộ nhớ vì bộ mẫu nhỏ. Bảng kiểm soát không thay file Parquet làm nguồn phân tích; reader ở bước sau lấy danh sách file rồi đọc chính các file đó.

### 4.1. Chạy và tiếp tục sau sự cố

Dùng môi trường có Python, PyArrow và DuckDB phù hợp, ghi lại các phiên bản đã dùng. Chọn hai root riêng cho cùng nguồn:

```text
python build_attempts.py incremental 12-payments.csv lab/incremental --crash-after-b
python build_attempts.py incremental 12-payments.csv lab/incremental
python build_attempts.py full 12-payments.csv lab/full
```

Lệnh đầu chủ động dừng sau publication B đã commit, trước update cursor. Cursor còn trước B; lần tiếp tục nhận lại B, xác minh batch/file/nội dung đã công bố rồi không tạo thêm payment. Nguồn còn trả B một lần nữa theo sequence của bài và vẫn không công bố thêm B.

Hai đường có cách chia vật lý khác nhau: tăng dần công bố A 80 và B 30 dòng; full công bố FULL 110 dòng. Chúng không cần cùng số file hoặc byte, nhưng cần cùng tập lượt và tiền.

Mã chỉ minh họa một root cục bộ/một writer, không xử lý mọi loại lỗi quyền, disk-full, mất database, nhiều tiến trình hoặc sự cố hạ tầng. Khi trạng thái công bố không thể chứng minh, dừng và đối soát bằng dữ kiện còn có thẩm quyền; không tự xóa bảng kiểm soát rồi append lại mọi file.
## 5. Trình tự đối chiếu tránh kết luận sai

Một quy trình nên đi theo các lớp:

```text
Cùng nguồn/hợp đồng/cutoff
→ đúng file đã công bố và schema
→ khóa bắt buộc, khóa duy nhất, miền giá trị
→ khóa kỳ vọng bị thiếu
→ khóa ngoài kỳ vọng
→ ba khoản tiền khác nhau trên cùng khóa
→ hiệu hai chiều toàn bộ năm cột, kể cả multiplicity
→ tổng kiểm soát và chỉ tiêu sử dụng
```

### 5.1. Vì sao kiểm tra trùng trước join?

Nếu một phía có hai dòng cho cùng `(order_id, attempt)`, join với phía còn lại có thể nhân dòng. Truy vấn đối chiếu lúc đó có thể tự tạo chênh lệch lớn hơn dữ liệu gốc.

Khóa trùng là một nhóm lỗi cần báo trước. Không dùng `MAX`, `MIN`, `DISTINCT` hoặc ROW_NUMBER chọn tùy ý để làm truy vấn diff trả ít dòng hơn. Cần xác định đó là gửi lại cùng nội dung hay xung đột giá trị, rồi áp hợp đồng có thẩm quyền.

### 5.2. Đặt tên hai phía rõ ràng

Trong bài:

```text
expected = lần dựng lại toàn bộ đã được kiểm tra
actual   = lần tăng dần đang được đối chiếu
```

- `expected - actual` theo khóa: các lượt actual thiếu.
- `actual - expected` theo khóa: các lượt actual thừa.
- Cùng khóa nhưng khác tiền: lỗi giá trị, không phải mất danh tính.

Full rebuild không mặc định luôn đúng; nó là phía tham chiếu sau khi đã kiểm tra dữ liệu nguồn và kết quả chuẩn. Hai đường dùng cùng validator có thể lặp lại cùng lỗi, nên cần fixture, ca biên và phép tính độc lập.

### 5.3. NULL và biểu diễn không được che lỗi

Năm cột trong hợp đồng bắt buộc là số nguyên không NULL. Nếu output có NULL, báo lỗi chất lượng trước khi so giá trị. Không dùng COALESCE tiền NULL thành 0 để hai phía khớp.

Phép so giá trị có xử lý NULL như `IS DISTINCT FROM` hữu ích để không bỏ sót UNKNOWN của SQL. Nhưng phép so null-safe không biến khóa NULL thành một lượt hợp lệ.

Với bộ tiền nguyên này, giá trị phải bằng nhau chính xác. Không đặt tolerance làm tròn tùy ý để bỏ qua sai số.

## 6. Chương trình đối chiếu DuckDB theo khóa và giá trị

Lưu mã sau thành `compare_attempts.py`, cùng thư mục với `build_attempts.py`. Nó đọc danh sách công bố từ SQLite, kiểm tra file/schema rồi tạo các view DuckDB từ file Parquet. Bảng kiểm soát chỉ cung cấp bằng chứng và danh sách, không thay nội dung Parquet khi tính báo cáo.

```python
import argparse
import json
import sqlite3
from pathlib import Path
from time import perf_counter

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from build_attempts import COLS, SCHEMA, digest_file

METRIC_NAMES = [
    "attempts", "orders", "successful_orders",
    "captured", "refunded", "fee", "net_received",
]


def load_published(root):
    control_path = root / "control.sqlite"
    if not control_path.is_file():
        raise FileNotFoundError(control_path)
    db = sqlite3.connect(control_path)
    try:
        metadata = dict(db.execute("SELECT name, value FROM metadata").fetchall())
        entries = db.execute("""
            SELECT batch_id, relative_path, row_count, file_sha256
            FROM published_files ORDER BY batch_id
        """).fetchall()
        control_rows = db.execute("""
            SELECT order_id, attempt, captured, refunded, fee
            FROM control_attempts ORDER BY order_id, attempt
        """).fetchall()
    finally:
        db.close()
    if not entries:
        raise ValueError("Không có file công bố")
    files, file_bytes = [], 0
    for batch_id, relative_path, row_count, expected_digest in entries:
        path = root / relative_path
        if digest_file(path) != expected_digest:
            raise ValueError(f"FILE_INTEGRITY_MISMATCH: {batch_id}")
        if not pq.read_schema(path).equals(SCHEMA, check_metadata=False):
            raise ValueError(f"SCHEMA_MISMATCH: {batch_id}")
        if pq.ParquetFile(path).metadata.num_rows != row_count:
            raise ValueError(f"FILE_ROW_COUNT_MISMATCH: {batch_id}")
        files.append(str(path))
        file_bytes += path.stat().st_size
    return {
        "metadata": metadata,
        "files": files,
        "total_file_bytes": file_bytes,
        "control_rows": [dict(zip(COLS, row)) for row in control_rows],
    }


def quality(con, view):
    # Tên view do chương trình lab tạo, không lấy từ input SQL tự do.
    invalid = con.execute(f"""
        SELECT order_id, attempt, captured, refunded, fee
        FROM {view}
        WHERE order_id IS NULL OR attempt IS NULL
           OR captured IS NULL OR refunded IS NULL OR fee IS NULL
           OR order_id <= 0 OR attempt <= 0
           OR captured < 0 OR refunded < 0 OR fee < 0
           OR refunded > captured
    """).fetchall()
    duplicates = con.execute(f"""
        SELECT order_id, attempt, COUNT(*) AS n
        FROM {view}
        GROUP BY order_id, attempt
        HAVING COUNT(*) > 1
    """).fetchall()
    return {"invalid_rows": invalid, "duplicate_keys": duplicates}


def metrics(con, view):
    row = con.execute(f"""
        SELECT
            COUNT(*),
            COUNT(DISTINCT order_id),
            COUNT(DISTINCT order_id) FILTER (WHERE captured > 0),
            SUM(captured), SUM(refunded), SUM(fee),
            SUM(captured - refunded - fee)
        FROM {view}
    """).fetchone()
    return dict(zip(METRIC_NAMES, row))


def compare(con, actual, expected):
    checks = {"actual": quality(con, actual), "expected": quality(con, expected)}
    if any(checks[side][kind]
           for side in checks for kind in ["invalid_rows", "duplicate_keys"]):
        return {"status": "BLOCKED_QUALITY", "quality": checks}

    missing = con.execute(f"""
        SELECT e.order_id, e.attempt
        FROM {expected} AS e
        LEFT JOIN {actual} AS a
          ON a.order_id = e.order_id AND a.attempt = e.attempt
        WHERE a.order_id IS NULL
        ORDER BY e.order_id, e.attempt
    """).fetchall()
    unexpected = con.execute(f"""
        SELECT a.order_id, a.attempt
        FROM {actual} AS a
        LEFT JOIN {expected} AS e
          ON e.order_id = a.order_id AND e.attempt = a.attempt
        WHERE e.order_id IS NULL
        ORDER BY a.order_id, a.attempt
    """).fetchall()
    value_mismatches = con.execute(f"""
        SELECT
            e.order_id, e.attempt,
            e.captured AS expected_captured, a.captured AS actual_captured,
            e.refunded AS expected_refunded, a.refunded AS actual_refunded,
            e.fee AS expected_fee, a.fee AS actual_fee
        FROM {expected} AS e
        JOIN {actual} AS a
          ON a.order_id = e.order_id AND a.attempt = e.attempt
        WHERE e.captured IS DISTINCT FROM a.captured
           OR e.refunded IS DISTINCT FROM a.refunded
           OR e.fee IS DISTINCT FROM a.fee
        ORDER BY e.order_id, e.attempt
    """).fetchall()
    expected_only = con.execute(f"""
        SELECT order_id, attempt, captured, refunded, fee FROM {expected}
        EXCEPT ALL
        SELECT order_id, attempt, captured, refunded, fee FROM {actual}
    """).fetchall()
    actual_only = con.execute(f"""
        SELECT order_id, attempt, captured, refunded, fee FROM {actual}
        EXCEPT ALL
        SELECT order_id, attempt, captured, refunded, fee FROM {expected}
    """).fetchall()
    mismatch_count = con.execute(f"""
        SELECT
            COUNT(*) FILTER (WHERE e.captured IS DISTINCT FROM a.captured),
            COUNT(*) FILTER (WHERE e.refunded IS DISTINCT FROM a.refunded),
            COUNT(*) FILTER (WHERE e.fee IS DISTINCT FROM a.fee)
        FROM {expected} AS e
        JOIN {actual} AS a
          ON a.order_id = e.order_id AND a.attempt = e.attempt
    """).fetchone()
    return {
        "status": "PASS" if not (
            missing or unexpected or value_mismatches or expected_only or actual_only
        ) else "FAIL",
        "quality": checks,
        "missing_keys": missing,
        "unexpected_keys": unexpected,
        "value_mismatches": value_mismatches,
        "mismatch_columns": [
            "order_id", "attempt", "expected_captured", "actual_captured",
            "expected_refunded", "actual_refunded", "expected_fee", "actual_fee",
        ],
        "mismatch_count_by_money_column": dict(zip(
            ["captured", "refunded", "fee"], mismatch_count
        )),
        "expected_only_rows": expected_only,
        "actual_only_rows": actual_only,
        "expected_metrics": metrics(con, expected),
        "actual_metrics": metrics(con, actual),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("incremental_root", type=Path)
    parser.add_argument("full_root", type=Path)
    parser.add_argument("report_path", type=Path)
    args = parser.parse_args()
    if args.incremental_root.resolve() == args.full_root.resolve():
        raise ValueError("Hai root phải tách biệt")
    if args.report_path.exists():
        raise FileExistsError("Dùng tên báo cáo mới để giữ bằng chứng cũ")

    start = perf_counter()
    actual = load_published(args.incremental_root)
    expected = load_published(args.full_root)
    verification_seconds = perf_counter() - start
    if actual["metadata"]["mode"] != "incremental":
        raise ValueError("Phía actual phải là root incremental")
    if expected["metadata"]["mode"] != "full":
        raise ValueError("Phía expected phải là root full")
    if (actual["metadata"]["source_signature"]
            != expected["metadata"]["source_signature"]):
        raise ValueError("SOURCE_SCOPE_MISMATCH")

    con = duckdb.connect()
    try:
        con.read_parquet(actual["files"]).create_view("actual")
        con.read_parquet(expected["files"]).create_view("expected")
        start = perf_counter()
        report = compare(con, "actual", "expected")
        comparison_seconds = perf_counter() - start
        report.update({
            "context_id": "doi-soat-thanh-toan",
            "duckdb_version": duckdb.__version__,
            "pyarrow_version": pa.__version__,
            "verification_seconds": verification_seconds,
            "comparison_seconds": comparison_seconds,
            "incremental_file_bytes": actual["total_file_bytes"],
            "full_file_bytes": expected["total_file_bytes"],
            "query_physical_bytes_read": None,
        })
        if report["status"] == "PASS":
            reference = (110, 100, 86, 8600, 200, 110, 8290)
            assert tuple(report["expected_metrics"][name]
                         for name in METRIC_NAMES) == reference
        args.report_path.parent.mkdir(parents=True, exist_ok=True)
        args.report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "PASS" else 2
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy sau khi hai root đã hoàn tất:

```text
python compare_attempts.py lab/incremental lab/full lab/reports/base-vs-full.json
```

Kỳ vọng status PASS, không thiếu/thừa khóa, không khác captured/refunded/fee và hiệu hai chiều rỗng. Cả hai phía có 110 lượt, 100 đơn, 86 đơn đã thu và net 8290.

Code dùng tên view do chương trình tạo để xây SQL. Không biến hàm này thành giao diện nhận tên SQL tùy ý mà bỏ kiểm soát định danh. Báo cáo lỗi chi tiết ở hệ thống thật cũng cần quyền và vòng đời phù hợp.

### 6.1. Vì sao giữ cả key diff và EXCEPT ALL?

Một lỗi captured tại cùng khóa tạo một dòng trong mỗi chiều EXCEPT ALL, nhưng không làm key xuất hiện trong missing/unexpected. Bảng value_mismatches nói rõ cột nào khác và giá trị hai phía.

`EXCEPT ALL` kiểm tra cả số lần xuất hiện, không tự gộp bản sao giống như set semantics. Trước đó, kiểm tra quality vẫn chặn khóa trùng để không thực hiện join giá trị trên quan hệ nhiều-nhiều.

Không cần hai phía có cùng thứ tự vật lý. Query có ORDER BY khi cần trình bày ổn định; ngữ nghĩa tập lượt được xác định bởi khóa và giá trị, không phải thứ tự file hay row group.

### 6.2. File nguyên vẹn khác dữ liệu nghiệp vụ tương đương

`load_published` xác minh bytes của từng file với digest trong sổ công bố, schema và số dòng vật lý. So incremental/full sau đó kiểm tra dữ kiện.

Nếu digest mismatch vì file công bố bị thay trái hợp đồng, chương trình dừng ở tầng toàn vẹn. Nếu muốn diễn tập dữ liệu sai nhưng vẫn đúng schema, tạo một artifact thử riêng và dùng compare trực tiếp như phía sau, không sửa digest của file chính thức để che lỗi.

## 7. Đối chiếu với bảng khóa kiểm soát

Bảng `control_attempts` được công bố cùng metadata file là bằng chứng những khóa nào đã được chấp nhận trong lab. Có thể so file thực đọc với bảng kiểm soát của cùng root, rồi mới so hai đường với nhau.

Trong một phiên Python:

```python
import duckdb
import pyarrow as pa
from pathlib import Path
from compare_attempts import load_published, compare
from build_attempts import SCHEMA

con = duckdb.connect()
inc = load_published(Path("lab/incremental"))
full = load_published(Path("lab/full"))
con.read_parquet(inc["files"]).create_view("inc_rows")
con.read_parquet(full["files"]).create_view("full_rows")

control = pa.Table.from_pylist(full["control_rows"], schema=SCHEMA)
con.register("full_control", control)
assert compare(con, "full_rows", "full_control")["status"] == "PASS"
assert compare(con, "inc_rows", "full_control")["status"] == "PASS"
```

Bảng kiểm soát không tự là nguồn độc lập hoàn hảo: nó được tạo bởi pipeline. Cần đối chiếu nguồn/cutoff/hợp đồng và các số chuẩn để chứng minh nó đủ. Không dựng expected keys từ chính file bị lỗi rồi nói không có khóa mất.

Nếu file thiếu một lượt trong khi control của lô vẫn có khóa đó, có căn cứ tìm ranh giới ghi/file/công bố. Nếu cả file lẫn control đều thiếu do chưa nhận nguồn, cần manifest/tập nguồn hoặc lần dựng lại đủ để phát hiện. Cùng biểu hiện thiếu khóa có thể có nguyên nhân khác nhau.

## 8. Diễn tập bỏ riêng lượt `(81, 2)`

Tạo artifact lỗi ở một thư mục mới, không sửa file incremental/full đã công bố. Dùng tiếp kết nối/view của phần trước:

```python
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq
from build_attempts import COLS, SCHEMA
from compare_attempts import compare

fault_root = Path("lab/fault-missing")
fault_root.mkdir(parents=True, exist_ok=False)
base_rows = [dict(zip(COLS, row)) for row in con.execute(
    "SELECT order_id, attempt, captured, refunded, fee FROM inc_rows"
).fetchall()]
fault_rows = [row for row in base_rows
              if (row["order_id"], row["attempt"]) != (81, 2)]
pq.write_table(
    pa.Table.from_pylist(fault_rows, schema=SCHEMA),
    fault_root / "observed.parquet",
)
con.read_parquet(str(fault_root / "observed.parquet")).create_view("missing_rows")
missing_report = compare(con, "missing_rows", "full_control")
assert missing_report["status"] == "FAIL"
assert missing_report["missing_keys"] == [(81, 2)]
assert missing_report["unexpected_keys"] == []
assert missing_report["value_mismatches"] == []
assert missing_report["actual_metrics"] == {
    "attempts": 109, "orders": 100, "successful_orders": 85,
    "captured": 8500, "refunded": 200, "fee": 109, "net_received": 8191,
}
```

Phía actual có thể hoàn toàn đúng kiểu và đúng quy tắc tiền trên 109 lượt hiện có. Lỗi là thiếu một lượt trong tập kỳ vọng; validator từng dòng không phát hiện một dòng chưa xuất hiện.

### 8.1. Giải thích số đơn vẫn bằng 100

Đơn 81 vẫn có lượt thứ nhất `(81, 1)` với captured 0. Vì vậy order_id 81 vẫn thuộc tập distinct. Lượt thứ hai mới là lượt duy nhất của đơn đó có captured dương, nên số đơn thành công giảm từ 86 xuống 85.

Đóng góp của lượt mất:

```text
captured = 100
refunded = 0
fee = 1
net = 100 - 0 - 1 = 99
```

Net giảm từ 8290 xuống 8191, không giảm 100 vì fee của lượt cũng bị mất. Chỉ kiểm tra số đơn distinct sẽ không phát hiện sự cố này.

### 8.2. Sửa dữ kiện, không chỉnh tổng

Tìm `(81, 2)` trong trang B/bản nguồn được phép, xác nhận tiền `(100, 0, 1)`, rồi đưa đúng lượt trở lại đầu ra bằng cách ghi chống trùng hoặc dựng lại phạm vi phù hợp.

Trong lab có thể dựng một root mới từ nguồn gốc và chạy compare hai chiều với full/control. Nếu sửa một artifact thử, lưu thành phiên bản khác để giữ bằng chứng trước/sau, không xóa dấu vết lỗi.

Không cộng tay 99 vào báo cáo nhưng để file chi tiết còn 109 lượt. Không append toàn B lần nữa mà không kiểm soát 29 lượt đã có. Sau sửa phải khôi phục cả khóa và ba khoản tiền, không chỉ số tổng cuối.
## 9. Diễn tập hai sai số bù nhau

Ca này độc lập với mất lượt. Bắt đầu lại từ `base_rows` đầy đủ, không lấy từ artifact thiếu:

```python
balanced_root = Path("lab/fault-balanced")
balanced_root.mkdir(parents=True, exist_ok=False)
balanced_rows = []
for original in base_rows:
    row = dict(original)
    key = (row["order_id"], row["attempt"])
    if key == (82, 2):
        row["captured"] += 10
    elif key == (83, 2):
        row["captured"] -= 10
    balanced_rows.append(row)

pq.write_table(
    pa.Table.from_pylist(balanced_rows, schema=SCHEMA),
    balanced_root / "observed.parquet",
)
con.read_parquet(str(balanced_root / "observed.parquet")).create_view("balanced_rows")
balanced_report = compare(con, "balanced_rows", "full_control")
assert balanced_report["status"] == "FAIL"
assert balanced_report["missing_keys"] == []
assert balanced_report["unexpected_keys"] == []
assert len(balanced_report["value_mismatches"]) == 2
assert balanced_report["mismatch_count_by_money_column"] == {
    "captured": 2, "refunded": 0, "fee": 0,
}
assert balanced_report["actual_metrics"] == balanced_report["expected_metrics"]
```

Kết quả đúng cần phát hiện:

| Khóa | Captured kỳ vọng | Captured quan sát | Actual trừ expected |
|---|---:|---:|---:|
| `(82, 2)` | 100 | 110 | +10 |
| `(83, 2)` | 100 | 90 | -10 |

Mọi dòng vẫn có số nguyên không âm và hoàn không vượt thu. Số lượt, số đơn, số đơn đã thu, tổng thu/hoàn/phí/net đều không đổi. Tổng chênh captured có dấu bằng 0, nhưng hai dòng sai.

Tổng chênh captured tuyệt đối trên tập khóa ghép đúng là `10 + 10 = 20`. Nó hữu ích để tránh triệt tiêu khi tổng hợp, nhưng vẫn không thay danh sách khóa và cột sai.

`expected_only_rows` và `actual_only_rows` mỗi phía có hai dòng khác. Key diff không có dòng vì danh tính không mất; value diff mới chỉ đúng bản chất sự cố.

### 9.1. Không dùng tolerance để làm ca vượt qua

Captured 110 thay vì 100 là sai trong hợp đồng tiền nguyên chính xác. Không thêm epsilon hoặc làm tròn để giảm số mismatch.

Với một sản phẩm có tính toán số thực cho phép sai số, ngưỡng cần được xác định theo chỉ tiêu/kiểu và có chủ sở hữu. Không áp một ngưỡng của sản phẩm khác vào bài này.

## 10. Thử riêng dòng sai `101,1,100,120,1`

Mã validate của bài có thể được kiểm tra trong một ca riêng, không chỉnh CSV gốc hoặc file đã công bố:

```python
from build_attempts import validate

invalid_case = {
    "context_id": "doi-soat-thanh-toan",
    "raw": "101,1,100,120,1",
    "accepted": False,
}
try:
    validate(["101", "1", "100", "120", "1"])
except ValueError as error:
    assert str(error) == "REFUND_EXCEEDS_CAPTURE"
    invalid_case["reason"] = str(error)
else:
    raise AssertionError("Dòng hoàn vượt thu phải bị loại")
print(invalid_case)
```

Năm trường đều đọc được thành số nguyên, mã dương và tiền không âm. Lý do loại là refunded 120 lớn hơn captured 100; không phải lỗi số lượng cột hay lỗi decimal.

Dữ kiện gốc hợp lệ phải giữ nguyên sau ca thử: 110 lượt, 100 đơn, 86 đơn đã thu, captured 8600, refunded 200, fee 110, net 8290. Chạy lại compare trên hai root chính thức để xác nhận không có hiệu ứng ngoài ý muốn.

Một hệ thống vận hành cần lưu metadata lỗi vào vùng cách ly: nguồn, ingest/run ID, raw reference, reason code, owner và trạng thái xử lý. Không sửa refunded thành 100, không đổi nó thành 0 và không cộng net của dòng sai vào báo cáo hợp lệ.

Nếu một lô thật còn dòng sai, bảng hợp lệ có thể được giữ theo chính sách nhưng trạng thái đầy đủ phải phản ánh phần bị loại. Việc ca thử riêng không làm đổi kết quả chuẩn không phải quyền bỏ lỗi thật khỏi mẫu số.

## 11. Tự đối chiếu các số kiểm soát

Các con số sau đến từ đúng dữ kiện tình huống, không phải kết quả benchmark được giả định đã chạy trên máy người học:

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8000 | 200 | 80 | 7720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Sau phát lại B đúng | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Mất riêng `(81, 2)` | 109 | 100 | 85 | 8500 | 200 | 109 | 8191 |
| Sai số bù nhau ở `(82, 2)`/`(83, 2)` | 110 | 100 | 86 | 8600 | 200 | 110 | 8290, nhưng value diff thất bại |

Dấu chấm trong mô tả gốc như `8.290` là phân cách hàng nghìn, nghĩa 8290 đơn vị tiền. Không đọc nó như số thập phân.

### 11.1. Phép tính độc lập

A có 80 lượt thu 100, nên captured 8000. Hai lượt hoàn 100 nên refunded 200; fee bằng 80; net là 7720.

B có 30 lượt thuộc 20 đơn. Sáu lượt thu 100, không hoàn, mỗi lượt phí 1 nên net là `600 - 0 - 30 = 570`. Các đơn 87–90 có hai lượt đều không thu; đơn 91–100 có một lượt không thu, nhưng phí của chúng vẫn tham gia tổng.

Cả bộ có net `8600 - 200 - 110 = 8290`. Đơn 1/2 vẫn tính thành công vì từng captured dương, dù đã hoàn hết. Không đổi định nghĩa thành net dương hoặc số tiền còn lại sau hoàn.

### 11.2. Nếu công bố B hai lần

Đọc A/B/B như ba lô nghiệp vụ tạo 140 dòng, captured 9200, refunded 200, fee 140, net **8860**. Chênh net là +570, đúng bằng đóng góp của B bị tính lại.

Số đơn distinct và số đơn đã thu vẫn có thể là 100/86. Có 30 khóa lượt lặp, nên hàm compare báo BLOCKED_QUALITY trước khi join giá trị. Đừng loại trùng tùy ý trong query diff để che lỗi công bố.

### 11.3. Bảng kết quả từng nhóm kiểm tra

| Ca | Kiểm tra khóa | Kiểm tra giá trị | Tổng chỉ tiêu | Kết luận |
|---|---|---|---|---|
| Incremental sau replay so full | Không thiếu/thừa/trùng | Khớp ba khoản tiền | Khớp | PASS trong phạm vi bài |
| Mất `(81, 2)` | Thiếu một khóa | Khóa chung vẫn khớp | Net 8191 | FAIL do thiếu dữ kiện |
| Hai captured bù nhau | Tập khóa khớp | Hai khóa sai captured | Mọi tổng vẫn khớp | FAIL do giá trị |
| Append lại B | Trùng 30 khóa lượt | Không join tiếp như quan hệ duy nhất | Net bị cộng thêm 570 nếu tính thô | BLOCKED_QUALITY |
| Dòng hoàn vượt thu thử riêng | Dòng không đủ điều kiện nhận | Báo REFUND_EXCEEDS_CAPTURE | Bộ hợp lệ không đổi | Bị loại, không nhập vào hai root chuẩn |

## 12. Xem kế hoạch đọc mã đơn và giữ đúng chỉ tiêu

Tình huống còn yêu cầu xem kế hoạch khi chỉ đọc mã đơn với `captured > 0`. Trên view `inc_rows` đã được tạo từ danh sách file công bố:

```python
for plan_row in con.execute("""
    EXPLAIN
    SELECT order_id FROM inc_rows WHERE captured > 0
""").fetchall():
    print(plan_row)
```

Tìm scan Parquet, cột output order_id và vị trí predicate captured. Tên toán tử/cách trình bày có thể thay đổi theo phiên bản DuckDB. Captured liên quan đến filter dù không nhất thiết nằm trong danh sách output projection của scan.

Projection/filter pushdown có thể giảm cột/dòng cần truyền lên các bước sau hoặc giúp dùng metadata bỏ phần dữ liệu. Nó không tự chứng minh số byte vật lý bằng một tỷ lệ của kích thước file; reader còn metadata, compression, row group và cache.

Không áp `WHERE captured > 0` vào net chỉ vì plan đọc ít hơn. Trong bộ chuẩn có 24 lượt không thu nhưng fee 1; bỏ chúng làm net sai thành **8314**, tăng 24 so với 8290.

Đếm đơn thành công có filter captured dương rồi distinct order_id là đúng cho chỉ tiêu đó. Tính net dùng mọi lượt trong phạm vi là một chỉ tiêu khác. Một tối ưu phải giữ phạm vi của từng phép tính.

## 13. Đo thời gian và dung lượng cần nộp

### 13.1. Tách các khoảng đo

Chương trình compare ghi riêng:

```text
verification_seconds:
  đọc sổ công bố, xác minh file digest/schema/row count

comparison_seconds:
  kiểm tra quality, key diff, value diff, hai chiều và metrics DuckDB
```

Thời gian tạo Parquet, công bố và tiếp tục sau sự cố là những khoảng khác. Có thể bổ sung `time.perf_counter()` quanh các bước đó, ghi rõ phạm vi thay vì gộp thành một con số không có định nghĩa.

Các query được chạy nhiều lần bên trong compare; thời gian comparison là tổng công việc đối soát theo thiết kế, không phải benchmark duy nhất của một câu SELECT. Nếu muốn đo query riêng, tách phép đo và mô tả cách lấy kết quả.

### 13.2. Kích thước file không tự là byte query đọc

Báo cáo có `incremental_file_bytes` và `full_file_bytes` là tổng kích thước file được công bố. `query_physical_bytes_read` để null vì mã chưa đo một metric I/O vật lý có định nghĩa phù hợp.

Không đổi null thành kích thước file rồi gọi đó là số byte đọc. Việc xác minh checksum đã đọc bytes qua tiến trình và có thể làm ấm cache, nên query sau không tự là một lần đọc lạnh.

Để đáp ứng phần dung lượng đã đọc, người học cần ghi metric thực từ profiler/engine/storage phù hợp phiên bản và nêu đó là byte quét logic, byte ở tiến trình hay byte truyền storage. Nếu chưa có metric đó, báo **chưa đo**, giữ kích thước input/output như đại lượng riêng và nêu giới hạn.

Không khẳng định tính checksum nghĩa đã có cùng lượng I/O đĩa vật lý: cache hệ điều hành hoặc lớp lưu trữ có thể thay đường đọc. Tương tự, kết quả EXPLAIN không tự là số byte đọc thực tế.

### 13.3. Hồ sơ cần nộp

- Lệnh tạo fixture hoặc nguồn đầu vào đã dùng, các lệnh build/resume/full/compare.
- Phiên bản Python, PyArrow, DuckDB cùng cấu hình liên quan.
- Sơ đồ nguồn đến đích và ranh giới công bố/cursor.
- Danh sách file, batch ID, số dòng, tập khóa và tổng captured/refunded/fee.
- Báo cáo key diff/value diff hai chiều, ca mất lượt và ca sai số bù nhau.
- Lý do loại dòng 101, bằng chứng hai root chuẩn không đổi.
- Thời gian, metric dung lượng đã đọc được định nghĩa và trạng thái cache/giới hạn.
- Kết quả sau sửa và những giả định chưa kiểm chứng ngoài lab.

Không ghi giá trị thời gian hoặc tỷ lệ nén mẫu như thể đã đo. Bộ 110 dòng chứng minh ngữ nghĩa và ranh giới sự cố được mô phỏng, chưa chứng minh khả năng vận hành nhiều worker hoặc hiệu năng dữ liệu lớn.

## 14. Sơ đồ và các giới hạn cần bảo vệ khi mở rộng

```mermaid
flowchart TD
    S[CSV chuẩn 110 lượt] --> A[API giả A: 80, B: 30, B phát lại]
    A --> V[Kiểm tra số nguyên, miền giá trị và khóa]
    V --> P[Parquet A/B bất biến theo công bố]
    P --> C[Sổ công bố và bảng khóa kiểm soát]
    C --> X[Cursor lưu sau publication]
    S --> F[Dựng lại vào root độc lập]
    F --> G[Parquet FULL và sổ công bố riêng]
    C --> I[DuckDB đọc file actual]
    G --> E[DuckDB đọc file expected]
    I --> D[Quality, key diff, value diff, hai chiều]
    E --> D
    D --> R[Báo cáo sai lệch và điều kiện công bố]
    V --> Q[Dòng sai/nhóm xung đột có lý do]
```

### 14.1. Phát lại cùng lô khác dữ liệu chồng lấn giữa lô

Code lab nhận diện B bằng batch ID và signature, rồi xác minh file/nội dung đã công bố. Với hai batch khác nhau có khóa trùng, nó chặn để đối soát, không tự loại phần trùng và công bố phần còn lại.

Hệ thống tổng quát có thể cần xử lý phần mới, gửi lại cùng giá trị và xung đột theo từng khóa xuyên nhiều lô. Khi mở rộng, phải bảo vệ danh tính ở bước ghi/công bố và đồng thời, không chỉ trong dictionary của một lần chạy.

### 14.2. Nguồn có cập nhật cần thêm hợp đồng phiên bản

Tình huống này yêu cầu báo cùng khóa khác tiền; nó chưa có source_version hay quy tắc hiệu chỉnh. Không dùng thời gian nhận hoặc thứ tự trang để tự biến conflict thành update hợp lệ.

Nếu nguồn sau này cho sửa/xóa, bổ sung operation/version, trạng thái trước/sau, quy tắc hiện hành/lịch sử và phạm vi đầu ra phải tính lại. Full rebuild và incremental phải áp cùng semantics đó trước khi so.

### 14.3. Tập tham chiếu phải ổn định

Trong vận hành, nguồn có thể đổi trong lúc hai đường chạy. Cần snapshot, source cutoff, manifest hoặc khoảng vị trí được xác nhận để hai phía thực sự cùng đầu vào.

Cùng tên CSV không chứng minh cùng nội dung nếu file bị ghi đè. Lab giữ source signature và chặn root dùng nguồn khác, nhưng không thay mọi cơ chế xác thực/vòng đời cần cho hệ thống nhiều bên.

### 14.4. Phục hồi không chỉ là chạy lại script

Nếu Parquet đã có nhưng metadata chưa commit, code kiểm tra file trước khi công bố. Nếu metadata đã commit nhưng cursor chưa tiến, code nhận diện replay. Nếu bảng kiểm soát mất/hỏng hoặc có writer khác cùng thay root, phạm vi bảo đảm của lab không còn đủ.

Cần runbook, backup/khôi phục metadata và cơ chế nhiều writer phù hợp. Không lấy file có tên lớn nhất làm con trỏ, không xóa sổ rồi append lại để “đồng bộ”.

### 14.5. Chất lượng và quyền đi theo dữ liệu chi tiết

Bảng mismatch có thể chứa thông tin nhạy cảm trong bài toán thật. Chỉ lưu các trường cần thiết, raw reference và reason trong phạm vi được phép; không mở quyền rộng chỉ vì đó là báo cáo lỗi.

Backfill/full rebuild phải tôn trọng quyết định vòng đời/xóa còn hiệu lực. Cùng source bytes cũ không tạo quyền đưa dữ liệu bị loại trở lại đầu ra sử dụng.

## 15. Phối hợp với warehouse, lakehouse, dbt và Spark

### 15.1. dbt kiểm chứng incremental theo cùng hợp đồng

Trên nền tảng được hỗ trợ, có thể tổ chức mô hình lượt, đơn và tổng hợp, cùng kiểm tra khóa ghép, giá trị và đối soát. Đừng dùng order_id làm unique key của mô hình lượt.

Một mô hình full refresh đúng chưa chứng minh incremental đúng. Cần thử phát lại, lỗi giữa ghi/cursor, lô cũ chạy sau lô mới và dữ liệu muộn nếu nguồn có. Đối chiếu ở cùng cutoff trước khi xem chênh là lỗi.

Kiểm tra tổng 8290 hữu ích nhưng chưa đủ như ca balanced chứng minh. Giữ key/value diff cho những phạm vi có rủi ro và điều kiện công bố tương ứng.

### 15.2. Spark cần giữ grain trong xử lý phân tán

Khi khối lượng lớn, Spark có thể thực hiện anti join, join so giá trị và tổng hợp theo partition. Khóa trùng cần được phát hiện trước join để không tạo fanout hoặc shuffle quá lớn.

Không thu mọi dòng mismatch về một tiến trình nếu vượt bộ nhớ. Có thể ghi chi tiết vào vùng kiểm soát, tổng hợp số lượng theo nguồn/kỳ/lỗi và truy sâu những phạm vi cần thiết.

Hash/checksum có thể hỗ trợ chia phạm vi hoặc phát hiện khác biệt với quy tắc chuẩn hóa rõ, nhưng không tự thay cho bằng chứng dữ kiện khi cần giải thích khóa/cột sai. Giữ đường drill-down và hiểu giới hạn va chạm của cơ chế chọn.

### 15.3. Lakehouse bổ sung commit và snapshot

Nhiều file Parquet chưa tự là bảng giao dịch. Khi dùng giao thức lakehouse, đọc đúng snapshot và tính năng bảng; không glob tệp nền mà bỏ qua delete hoặc lịch sử.

Nếu hai đường dùng layout khác, so dữ kiện logic ở schema chuẩn hóa. Nếu cần tái lập, ghi snapshot/input version, code, tham chiếu và cấu hình. Time travel một bảng không tự đóng băng mọi quy tắc bên ngoài.

### 15.4. DataOps gắn bằng chứng với thay đổi

Lưu query/code, hợp đồng, file/snapshot, báo cáo diff, phiên bản thư viện và kết quả nghiệm thu. Thay materialization, merge key, parser hoặc cách công bố đều có thể làm incremental lệch full theo cách khác nhau.

Chọn phép thử có khả năng phát hiện rủi ro thật, không chỉ thêm nhiều kiểm tra tổng tương tự. Sau sự cố mất lượt, ca `(81, 2)` giữ khả năng phát hiện thiếu dù số đơn không đổi; sau lỗi tiền, ca balanced giữ khả năng phát hiện sai lệch bù nhau.

Không cần chạy mọi benchmark lớn sau thay đổi nhỏ nếu không có ảnh hưởng liên quan. Tính đúng theo khóa/giá trị, phạm vi công bố, quyền và khả năng phục hồi là các điều kiện cần được chọn phù hợp với thay đổi.

## 16. Bài tập tự kiểm tra

### Bài 1: Tập nào là expected?

Hai đường chạy trên CSV cùng tên nhưng một đường đọc trước khi nguồn sửa file, một đường đọc sau. Chúng khác captured ở một số khóa.

Có thể kết luận incremental sai ngay không? Cần bằng chứng source identity/cutoff và định nghĩa nào trước khi so? Full rebuild có tự là chân lý nghiệp vụ không?

### Bài 2: Trùng khóa trước join

Actual có B được append hai lần. Expected có mỗi lượt đúng một dòng. Người kiểm tra join theo khóa rồi tổng chênh tiền.

Vì sao nên chặn ở kiểm tra grain trước? Những số thô nào của actual có thể sai trong bộ bài, còn số đơn distinct vẫn có thể giữ nguyên?

### Bài 3: Mất lượt nhưng không mất đơn

Bỏ `(81, 2)`. Hãy nêu expected-minus-actual key, số lượt, số đơn, số đơn đã thu và net. Vì sao validator không âm và COUNT DISTINCT order_id không đủ?

### Bài 4: Hai giá trị bù nhau

Captured của `(82, 2)` tăng 10, của `(83, 2)` giảm 10, các giá trị khác giữ nguyên.

Những kiểm tra nào vẫn PASS và kiểm tra nào phải FAIL? Key diff có trả hai khóa không? Vì sao hai chiều EXCEPT ALL và value diff cung cấp thông tin khác nhau?

### Bài 5: Dòng sai thử riêng

Phân loại `101,1,100,120,1`. Có được sửa refunded thành 100 hoặc thêm số âm ròng của dòng vào báo cáo không? Bộ hợp lệ cần giữ những số nào sau ca thử?

### Bài 6: Chênh bytes và chênh dữ kiện

Incremental có hai file, full có một file. Kích thước/digest khác nhưng tập khóa và năm giá trị khớp.

Có đủ lý do báo FAIL nghiệp vụ không? Checksum file và đối chiếu dòng bảo vệ những ranh giới nào? Nếu metadata một file bị thay trái công bố, cần dừng ở đâu?

### Bài 7: Sửa rồi kiểm chứng

Báo cáo missing có net 8191. Một người cộng 99 vào dashboard để đạt 8290 nhưng file vẫn thiếu lượt.

Bằng chứng nào tiếp tục FAIL? Cần sửa ở đâu và chạy lại những phép so nào trước khi coi phục hồi xong? Vì sao append toàn trang B có thể làm tình trạng nặng hơn?

## 17. Gợi ý tự đối chiếu bài tập

**Bài 1:** Chưa đủ. Cần cùng snapshot/manifest/source signature hoặc cutoff được xác nhận, schema và hợp đồng trước khi phân loại chênh. Full rebuild có thể dùng nguồn mới hơn hoặc cùng logic lỗi; phải kiểm tra với nguồn có thẩm quyền, fixture và định nghĩa nghiệp vụ. Không lấy tên tệp làm toàn bộ danh tính đầu vào.

**Bài 2:** Join nhiều-một khi actual trùng có thể nhân kết quả và làm báo cáo value diff khó diễn giải. Báo duplicate keys trước, rồi xử lý nguyên nhân công bố/dedup. Trong bộ bài, append B tạo 140 dòng, net 8860; số đơn và số đơn đã thu vẫn có thể 100/86. Không dùng DISTINCT tùy ý để che dữ liệu bị công bố hai lần.

**Bài 3:** Missing key là `(81, 2)`, còn 109 lượt, 100 đơn, 85 đơn đã thu, net 8191. Lượt còn lại của đơn 81 vẫn giữ order_id; lượt mất đóng góp net 99. Dòng không nhận không thể bị validator từng dòng kiểm tra, và distinct đơn không phản ánh số lượt. Cần tập khóa kỳ vọng và so giá trị.

**Bài 4:** Schema, miền tiền, tập khóa, số lượt/đơn/đơn đã thu và mọi tổng kiểm soát vẫn có thể PASS. Value diff phải báo hai captured sai, key diff không có thiếu/thừa vì danh tính vẫn đủ. EXCEPT ALL trả những tuple tiền không khớp ở hai chiều; bảng value diff ghép cùng khóa để giải thích expected/actual từng cột. Tổng chênh có dấu 0 không cứu tính đúng.

**Bài 5:** Lỗi REFUND_EXCEEDS_CAPTURE, vì 120 vượt 100; cú pháp số nguyên và điều kiện không âm đều đạt. Không tự sửa dữ kiện hoặc đưa dòng sai vào tổng. Bộ chuẩn vẫn 110 lượt/100 đơn/86 đơn đã thu, thu 8600/hoàn 200/phí 110/net 8290; ca lỗi có reason riêng và không làm đổi các root hợp lệ.

**Bài 6:** Không, nếu hợp đồng chỉ yêu cầu cùng dữ kiện và các điều kiện khác đạt. Bytes/layout có thể khác hợp lệ; checksum bảo vệ bản vật lý đã công bố, diff dòng chứng minh tương đương giá trị theo khóa. Nếu bytes của một file không khớp sổ công bố, dừng kiểm tra toàn vẹn và điều tra, không sửa digest để phép so tiếp tục như chưa có gì xảy ra.

**Bài 7:** Key diff vẫn thiếu `(81, 2)`, số lượt/captured/fee và file chi tiết chưa đúng dù số dashboard được chỉnh. Tìm bản nguồn đúng, áp đúng khóa hoặc dựng lại phạm vi/phiên bản, rồi so schema, grain, khóa hai chiều, ba khoản tiền và tổng. Append toàn B có thể nhân 29 lượt đã có; phục hồi cần ghi lặp an toàn, không chỉ bổ sung một số tiền.

## 18. Ghi nhớ

So incremental với full rebuild bắt đầu bằng cùng phạm vi nguồn và hợp đồng, tiếp theo là schema/grain, tập khóa hai chiều và giá trị ba khoản tiền tại từng lượt. Số đơn hoặc tổng net khớp là bằng chứng bổ sung, không thay thế diff chi tiết.

Giữ danh sách file công bố, bảng kiểm soát và cursor đủ để giải thích retry; tách các ca mất lượt, conflict và sai số bù nhau. Khi kết quả được kiểm chứng cùng thời gian/I/O có định nghĩa, Python, PyArrow, DuckDB và DataOps tạo cơ sở đáng tin để thay đổi pipeline warehouse hoặc lakehouse mà vẫn giải thích được từng sai lệch.