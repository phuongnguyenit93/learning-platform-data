# Đọc kế hoạch truy vấn để kiểm tra cột được chọn và điều kiện lọc có được đẩy xuống bước đọc tệp

Một truy vấn chỉ trả mã đơn không nhất thiết chỉ cần một cột ở lớp đọc tệp. Nếu có điều kiện `captured > 0`, engine còn cần thông tin về captured để xác định dòng nào được giữ. Ngược lại, một bảng Parquet có năm cột không có nghĩa mọi truy vấn phải giải mã cả năm cột.

Kế hoạch truy vấn giúp kiểm tra nơi engine đọc dữ liệu, những cột phục vụ đầu ra và những điều kiện được đưa tới bước scan. Tuy nhiên, có filter trong kế hoạch chưa chứng minh đã bỏ qua phần lớn dữ liệu vật lý; số dòng đầu ra và byte thực đọc là những phép đo khác. Bài này trình bày cách đọc các bằng chứng đó bằng DuckDB trên dữ liệu Parquet tạo bằng Python/PyArrow.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt projection, filter, scan, aggregate và những quan hệ giữa chúng.
- Xác định cột trả về khác với cột cần cho predicate hoặc phép tính.
- Đọc `EXPLAIN` và `EXPLAIN ANALYZE` mà không nhầm ước lượng với quan sát thực tế.
- Phân biệt đẩy filter xuống scan với bỏ tệp/row group và lọc từng dòng.
- Đối chiếu hiệu năng với tính đúng, grain và tập tệp đã công bố.
- Lập báo cáo có kế hoạch, kết quả, thời gian và metric byte được định nghĩa rõ.

## 2. Tình huống và hợp đồng bắt buộc

Bài dùng tình huống **`doi-soat-thanh-toan`**, với tệp **`12-payments.csv`** gồm đúng năm cột số nguyên:

```text
order_id,attempt,captured,refunded,fee
```

Mã đơn và số lượt phải dương; ba khoản tiền cùng đơn vị, không âm; refunded không vượt captured của lượt đó. Khóa lượt là **`(order_id, attempt)`**. Cùng khóa khác tiền cần được báo đối soát, không tự chọn dòng cuối.

Một đơn có nhiều lượt. Thành công nghĩa là có ít nhất một lượt `captured > 0`, kể cả đã hoàn hết. Thực nhận là tổng `captured - refunded - fee` của mọi lượt thuộc phạm vi. Phí vẫn được tính cho lượt captured bằng 0, nên net của một lượt hợp lệ có thể âm.

Không gắn tiền tệ hoặc hệ số quy đổi chưa được tình huống cung cấp. Trong bài, số 8290 là 8290 **đơn vị tiền của bộ dữ liệu**.

### 2.1. Phạm vi API giả

- Trang A gồm 80 dòng dữ liệu đầu, không tính header.
- Trang B gồm 30 dòng còn lại.
- Nguồn trả A, B, rồi B một lần nữa.
- Thứ tự CSV chỉ để chia trang, không thay danh tính lượt hoặc quy tắc phiên bản.
- Mô phỏng dừng sau công bố B nhưng trước khi lưu cursor, rồi chạy lại.

DuckDB chỉ đọc các tệp được danh sách công bố chỉ định. Không glob cả các thư mục thử, tệp tạm hoặc output rebuild rồi cộng chúng như dữ liệu độc lập.

## 3. Tạo lại đúng bộ mẫu khi cần

Nguồn mẫu trong kho học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`. Nếu chưa có tệp trong thư mục thực hành riêng, mã sau tái tạo đúng bộ được giao mà không cần chép lại 110 dòng:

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
    raise FileExistsError("Dùng tệp đã có hoặc chọn thư mục thực hành khác")
with path.open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["order_id", "attempt", "captured", "refunded", "fee"])
    writer.writerows(rows)
```

Đơn 1/2 có captured 100 và refunded 100. Đơn 81–90 có hai lượt, nhưng chỉ lượt thứ hai của 81–86 thu 100. Mọi lượt có fee 1. Đây là những đặc điểm quan trọng để phát hiện đếm sai đơn, bỏ phí của lượt thất bại hoặc chọn riêng lượt mới nhất.

Mã sinh dữ liệu chỉ áp dụng bộ học tập này. Trong vận hành, không dùng dữ liệu sinh theo kỳ vọng để thay nguồn có thẩm quyền khi đang đối soát sự cố.

## 4. Tập tệp đúng là điều kiện trước khi tối ưu scan

Parquet có thể lưu kiểu và dữ liệu theo cột, nhưng không tự quyết định tệp nào thuộc một lần công bố. Nếu B được ghi thành hai file và cả hai đều nằm trong wildcard, engine có thể quét rất hiệu quả một tập dữ liệu sai.

Bộ chuẩn cần hai lô A/B được công bố một lần, với:

```text
batch_id và danh tính input
tệp/phiên bản tệp công bố
số dòng
tập khóa (order_id, attempt)
tổng captured, refunded, fee
bằng chứng toàn vẹn theo giao thức
```

B phát lại có thể tạo một lần nhận mới trong raw; nó không tạo thêm 30 lượt nghiệp vụ. Nếu cùng batch ID nhưng dữ kiện khác, đó là vấn đề hợp đồng/đối soát, không phải một replay vô hại.

### 4.1. Chương trình chuẩn bị Parquet và diễn tập dừng

Mã dưới đây là ví dụ thực hành **một writer, filesystem cục bộ**, với tệp dữ liệu của từng lô không được sửa sau công bố. Lưu thành `prepare_plan_lab.py`.

Nó dùng thay thế một file manifest trong cùng thư mục qua `os.replace` để minh họa ranh giới công bố, không phải giao thức chung cho object storage, nhiều writer hoặc mọi tình huống mất điện. Các nền tảng đó cần cơ chế commit/điều phối và bảo đảm riêng.

```python
import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

COLUMNS = ["order_id", "attempt", "captured", "refunded", "fee"]
SCHEMA = pa.schema([
    pa.field(name, pa.int64(), nullable=False) for name in COLUMNS
])
INT_MAX = (1 << 63) - 1


def parse_row(raw):
    if len(raw) != 5:
        raise ValueError("COLUMN_COUNT_MISMATCH")
    if any(re.fullmatch(r"[+-]?[0-9]+", value.strip()) is None for value in raw):
        raise ValueError("INTEGER_REQUIRED")
    row = dict(zip(COLUMNS, [int(value.strip()) for value in raw]))
    if any(value > INT_MAX or value < -(1 << 63) for value in row.values()):
        raise ValueError("INT64_OUT_OF_RANGE")
    if row["order_id"] <= 0 or row["attempt"] <= 0:
        raise ValueError("POSITIVE_REQUIRED")
    if any(row[name] < 0 for name in ["captured", "refunded", "fee"]):
        raise ValueError("NON_NEGATIVE_REQUIRED")
    if row["refunded"] > row["captured"]:
        raise ValueError("REFUND_EXCEEDS_CAPTURE")
    return row


def load_source(path):
    rows, by_key = [], {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if next(reader, None) != COLUMNS:
            raise ValueError("HEADER_MISMATCH")
        for record_no, raw in enumerate(reader, start=1):
            try:
                row = parse_row(raw)
            except ValueError as error:
                raise ValueError(f"record {record_no}: {error}") from error
            key = (row["order_id"], row["attempt"])
            if key in by_key:
                if by_key[key] != row:
                    raise ValueError(f"KEY_VALUE_CONFLICT: {key}")
                raise ValueError("Fixture gốc cần đúng 110 lượt không lặp")
            by_key[key] = row
            rows.append(row)
    if len(rows) != 110:
        raise ValueError("Fixture gốc cần đúng 110 dòng dữ liệu")
    return rows


def ordered(rows):
    return sorted(rows, key=lambda row: (row["order_id"], row["attempt"]))


def signature(rows):
    values = [[row[name] for name in COLUMNS] for row in ordered(rows)]
    content = json.dumps(values, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def publish(root, manifest, batch_id, rows):
    sig = signature(rows)
    existing = next((item for item in manifest["batches"]
                     if item["batch_id"] == batch_id), None)
    if existing is not None:
        if existing["content_signature"] != sig:
            raise ValueError("BATCH_CONTENT_CONFLICT")
        target = root / existing["file"]
        if file_digest(target) != existing["file_sha256"]:
            raise ValueError("PUBLISHED_FILE_CHANGED")
        if ordered(pq.read_table(target).to_pylist()) != ordered(rows):
            raise ValueError("PUBLISHED_ROWS_CHANGED")
        print("Replay không công bố thêm:", batch_id)
        return manifest

    previous_keys = {
        tuple(key) for item in manifest["batches"] for key in item["keys"]
    }
    incoming_keys = {(row["order_id"], row["attempt"]) for row in rows}
    if incoming_keys & previous_keys:
        raise ValueError("CROSS_BATCH_KEY_OVERLAP: cần đối soát")

    target = root / "data" / f"{batch_id}.parquet"
    if target.exists():
        # Có thể là file đã ghi nhưng chưa công bố trước lần dừng.
        if ordered(pq.read_table(target).to_pylist()) != ordered(rows):
            raise ValueError("UNPUBLISHED_FILE_CONFLICT")
    else:
        temporary = target.with_name(target.name + ".tmp")
        table = pa.Table.from_pylist(rows, schema=SCHEMA)
        table.validate(full=True)
        pq.write_table(table, temporary, row_group_size=32)
        os.replace(temporary, target)

    entry = {
        "batch_id": batch_id,
        "file": f"data/{batch_id}.parquet",
        "row_count": len(rows),
        "keys": [list(key) for key in sorted(incoming_keys)],
        "totals": {name: sum(row[name] for row in rows)
                   for name in ["captured", "refunded", "fee"]},
        "content_signature": sig,
        "file_sha256": file_digest(target),
    }
    updated = {**manifest, "batches": manifest["batches"] + [entry]}
    atomic_json(root / "manifest.json", updated)
    print("Đã công bố:", batch_id)
    return updated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--crash-after-b", action="store_true")
    args = parser.parse_args()
    rows = load_source(args.source)
    args.root.mkdir(parents=True, exist_ok=True)
    (args.root / "data").mkdir(exist_ok=True)
    manifest_path = args.root / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["source_signature"] != signature(rows):
            raise ValueError("Nguồn khác với lần công bố trước")
    else:
        manifest = {
            "context_id": "doi-soat-thanh-toan",
            "source_signature": signature(rows),
            "pyarrow_version": pa.__version__,
            "batches": [],
        }

    cursor_path = args.root / "cursor.json"
    next_index = (json.loads(cursor_path.read_text(encoding="utf-8"))["next_index"]
                  if cursor_path.exists() else 0)
    sequence = [("A", rows[:80]), ("B", rows[80:]), ("B", rows[80:])]
    if not 0 <= next_index <= len(sequence):
        raise ValueError("CURSOR_OUT_OF_RANGE")

    for index in range(next_index, len(sequence)):
        batch_id, page = sequence[index]
        manifest = publish(args.root, manifest, batch_id, page)
        if args.crash_after_b and index == 1:
            raise SystemExit("Diễn tập: B đã công bố, cursor vẫn trước B")
        atomic_json(cursor_path, {"next_index": index + 1})
    print("Hoàn tất; số batch công bố:", len(manifest["batches"]))


if __name__ == "__main__":
    main()
```

`content_signature` dùng cách chuẩn hóa năm giá trị nguyên theo khóa để nhận diện dữ kiện lô trong bài; `file_sha256` bảo vệ bytes của file cụ thể. Hai giá trị có mục đích khác nhau. Thay codec có thể đổi bytes mà không đổi dữ kiện; không so chúng như cùng loại checksum.

`row_group_size=32` được chọn để quan sát nhóm nhỏ trên bộ 110 dòng, không phải khuyến nghị cấu hình sản xuất. Script chặn lô khác có khóa chồng lấn để buộc đối soát, chưa hiện thực chia một lô chồng lấn thành phần mới và phần gửi lại.

### 4.2. Chạy diễn tập và tiếp tục

Trong môi trường đã có PyArrow/DuckDB phù hợp, chạy tại thư mục thực hành:

```text
python prepare_plan_lab.py 12-payments.csv lab/published --crash-after-b
python prepare_plan_lab.py 12-payments.csv lab/published
python prepare_plan_lab.py 12-payments.csv lab/rebuilt
```

Lệnh đầu chủ động dừng sau manifest đã có A/B nhưng cursor còn trước B. Lệnh sau đọc lại B, xác minh nó đã công bố và không thêm file nghiệp vụ thứ hai. `lab/rebuilt` là một root thử mới để dựng lại toàn bộ.

Không bật `--crash-after-b` ở lần tiếp tục nếu muốn hoàn thành. Không dùng root của một bài khác: ví dụ giả định nguồn và các tệp dưới root thuộc đúng lần thực hành này.

Đây là mã cho người học thực thi. Kết quả số liệu trong bài là kỳ vọng kiểm tra được từ dữ kiện, không phải lời khẳng định đã chạy trên một cấu hình cụ thể.
## 5. Đọc đúng danh sách công bố và xác nhận kết quả

Lưu đoạn sau thành một chương trình đọc kế hoạch trong thư mục thực hành. Nó mở một kết nối DuckDB và tạo view từ đúng hai tệp A/B được manifest chỉ định:

```python
import json
from pathlib import Path

import duckdb

root = Path("lab/published")
manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
assert manifest["context_id"] == "doi-soat-thanh-toan"
assert {item["batch_id"] for item in manifest["batches"]} == {"A", "B"}
assert len(manifest["batches"]) == 2
files = [str(root / item["file"]) for item in manifest["batches"]]

con = duckdb.connect()
con.read_parquet(files).create_view("payments")
print("DuckDB", duckdb.__version__)

metrics_sql = """
SELECT
    COUNT(*) AS attempts,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT order_id) FILTER (
        WHERE captured > 0
    ) AS successful_orders,
    SUM(captured) AS captured,
    SUM(refunded) AS refunded,
    SUM(fee) AS fee,
    SUM(captured - refunded - fee) AS net_received
FROM payments
"""
metrics = con.execute(metrics_sql).fetchone()
assert metrics == (110, 100, 86, 8600, 200, 110, 8290)
print(metrics)
```

View `payments` ở đây là một quan hệ đọc file, không phải một bản sao bảng vật lý mới. Cấu hình/phiên bản engine có thể ảnh hưởng cách tối ưu quan hệ đó; ghi chúng trong báo cáo.

Trước khi phân tích hiệu năng, đối soát tập khóa và các tổng của tệp với manifest. Không tối ưu một truy vấn đang đọc nhầm file. Khi cần kiểm tra checksum toàn file, tách bước đó khỏi thời gian query: nó có thể đọc toàn bộ bytes và làm ấm cache filesystem trước khi benchmark.

### 5.1. Truy vấn chính của bài

```sql
SELECT order_id
FROM payments
WHERE captured > 0;
```

Bộ chuẩn trả 86 dòng, gồm mã đơn 1–86. Trong bộ cụ thể này mỗi đơn đã thu chỉ có một lượt captured dương, nên số dòng đó bằng số đơn thành công. Không suy điều này cho mọi lịch sử thanh toán: nếu một đơn có nhiều lượt captured dương, vẫn cần `COUNT(DISTINCT order_id)` để tính chỉ tiêu được giao.

Query chỉ chọn mã đơn không tính thực nhận. Muốn net phải giữ cả captured, refunded và fee của mọi lượt theo phạm vi. Bỏ các lượt captured 0 trước khi tính net sẽ làm mất phí hợp lệ của chúng.

## 6. Hiểu các toán tử trước khi đọc hình thức kế hoạch

| Toán tử/khái niệm | Vai trò | Câu hỏi khi đọc |
|---|---|---|
| Scan tệp | Mở/đọc dữ liệu từ Parquet theo cấu hình | Đọc những file, cột và bộ lọc nào? |
| Projection | Chọn/tính những giá trị cần cho bước sau | Cột nào là output, cột nào còn cần nội bộ? |
| Filter | Giữ các dòng thỏa predicate | Được áp tại scan hay sau khi dữ liệu đã đi lên? |
| Aggregate | SUM, COUNT, DISTINCT hoặc nhóm | Đầu vào có đúng grain/phạm vi không? |
| Sort | Sắp xếp kết quả | Có cần cho output hay làm phát sinh chi phí ngoài scan? |
| Estimated cardinality | Số dòng engine dự đoán | Có phải ước lượng trước chạy không? |
| Actual cardinality/time | Quan sát khi truy vấn được thực thi | Đếm ở toán tử nào, có phải byte vật lý không? |

Đọc luồng dữ liệu từ nguồn scan qua các toán tử tới output. Vị trí scan ở phía dưới sơ đồ text là cách trình bày thường gặp, nhưng hãy theo quan hệ cha/con và mô tả thay vì chỉ nhìn thứ tự dòng in ra.

Tên có thể là `READ_PARQUET`, `PARQUET_SCAN`, `TABLE_SCAN` hoặc một nhãn khác theo phiên bản/cách biểu diễn. Bài không yêu cầu kế hoạch phải khớp từng ký tự với một ảnh cố định.

### 6.1. Projection pushdown

Nếu scan chỉ cần order_id cho đầu ra, engine có thể không đọc/giải mã refunded, fee và attempt cho query đó. Đây là một lợi ích của tổ chức theo cột khi reader hỗ trợ và kế hoạch cho phép.

Với điều kiện `captured > 0`, captured vẫn có vai trò trong truy vấn. Nó có thể xuất hiện như cột scan, điều kiện scan hoặc được dùng qua metadata; không bắt buộc tên captured phải nằm cùng danh sách output projection để chứng minh predicate được xử lý.

Đặc biệt, khi metadata đủ để biết cả nhóm dòng thỏa điều kiện, engine có thể tránh một phần giải mã captured. Điều này không làm captured biến mất khỏi ngữ nghĩa: nó vẫn là cột dùng để quyết định filter.

### 6.2. Filter pushdown

Đưa `captured > 0` tới scan có thể cho reader áp điều kiện sớm hoặc bỏ những đơn vị dữ liệu không phù hợp. Nó có thể giảm số dòng đi lên các toán tử sau.

Không suy rằng toàn bộ file không cần đọc nếu scan có dòng `Filters: captured > 0`. Reader có thể vẫn phải đọc metadata, giải mã dữ liệu phù hợp và đánh giá những dòng trong các nhóm có cả 0 lẫn số dương.

Nếu có một FILTER riêng phía trên scan, xem nó chứa điều kiện nào. Đó có thể là điều kiện chưa được đẩy xuống, phần điều kiện còn lại sau một tối ưu từng phần hoặc biểu thức được thể hiện khác. Sự tồn tại của một toán tử FILTER không tự chứng minh mọi pushdown đều thất bại.

## 7. Dùng EXPLAIN để xem kế hoạch trước chạy

Trong cùng kết nối DuckDB đã có view `payments`:

```python
queries = {
    "all_columns": """
        SELECT order_id, attempt, captured, refunded, fee
        FROM payments
    """,
    "project_order": """
        SELECT order_id FROM payments
    """,
    "filter_captured": """
        SELECT order_id FROM payments WHERE captured > 0
    """,
    "net_total": """
        SELECT SUM(captured - refunded - fee) FROM payments
    """,
}

for name, query in queries.items():
    print("QUERY", name)
    for row in con.execute("EXPLAIN " + query).fetchall():
        print(row)
```

Các chuỗi query ở ví dụ là cố định. Nếu xây SQL động trong hệ thống thật, dùng truyền tham số cho giá trị và kiểm soát định danh theo cơ chế phù hợp; không ghép input không kiểm soát chỉ để tạo một công cụ benchmark.

### 7.1. Bảng ghi nhận trước khi tự đối chiếu

Người học điền các kết quả quan sát, không điền một nhãn kỳ vọng thay dữ liệu thực:

| Query | Cột output | Cột/biểu thức liên quan ở scan | Điều kiện tại scan | Toán tử còn lại | Cardinality là ước lượng hay thực? |
|---|---|---|---|---|---|
| all_columns | Tự ghi | Tự ghi | Tự ghi | Tự ghi | Tự ghi |
| project_order | Tự ghi | Tự ghi | Tự ghi | Tự ghi | Tự ghi |
| filter_captured | Tự ghi | Tự ghi | Tự ghi | Tự ghi | Tự ghi |
| net_total | Tự ghi | Tự ghi | Tự ghi | Tự ghi | Tự ghi |

Đính kèm query, manifest version/danh tính file, DuckDB/PyArrow version và kế hoạch nguyên vẹn. Kế hoạch của một query không đại diện cho mọi query trong báo cáo.

### 7.2. Những điều nên kiểm tra

- `all_columns` cần đủ năm cột cho output.
- `project_order` không có nhu cầu nghiệp vụ đọc ba khoản tiền hoặc attempt.
- `filter_captured` có output order_id và predicate captured, kiểm tra predicate được đặt ở đâu.
- `net_total` cần ba khoản tiền để tính net; không cần order_id/attempt cho phép tính này nếu không có quy tắc khác.

Đây là yêu cầu ngữ nghĩa để đối chiếu với kế hoạch, không phải cam kết engine sẽ in chính xác một dạng projection/filter. Nếu kết quả khác kỳ vọng, kiểm tra view, schema, expression và phiên bản trước khi kết luận engine không hỗ trợ tối ưu.

### 7.3. EXPLAIN không chạy toàn truy vấn như ANALYZE

`EXPLAIN` dùng để xem cách engine dự định thực thi. Nó có thể cần binding/metadata và thực hiện các công việc lập kế hoạch, nhưng những dòng số lượng trong kế hoạch không tự là số dòng scan thực tế đã quan sát.

Một ước lượng khác 86 không tự chứng minh query sai. Kết quả và phép đối soát vẫn phải được kiểm tra bằng thực thi; ước lượng phục vụ tối ưu, không phải nguồn sự thật nghiệp vụ.

Không dùng thời gian in EXPLAIN làm thời gian hoàn thành báo cáo. Nó không bao gồm cùng phạm vi xử lý và lấy kết quả như một truy vấn đã chạy.

## 8. EXPLAIN ANALYZE: thực thi để xem quan sát

```python
query = "SELECT order_id FROM payments WHERE captured > 0"
for row in con.execute("EXPLAIN ANALYZE " + query).fetchall():
    print(row)

actual_rows = con.execute(query).fetchall()
assert len(actual_rows) == 86
assert {row[0] for row in actual_rows} == set(range(1, 87))
```

`EXPLAIN ANALYZE` thực thi truy vấn để đưa ra thông tin đo được trong phạm vi công cụ cung cấp. Lệnh SELECT ở dưới chạy một lần khác để kiểm tra output; không cộng lẫn thời gian hai lần rồi gọi đó là một lần chạy.

### 8.1. Đọc đúng cardinality

Cần phân biệt:

```text
110 lượt ở tập input logic đã công bố
86 dòng thỏa captured > 0 trong bộ chuẩn
100 order_id distinct trên toàn tập
86 order_id distinct của các lượt đã thu
Số byte/read request thực tế: cần metric riêng
```

Một scan báo output 86 dòng không tự có nghĩa reader chỉ đọc đúng 86 dòng vật lý hoặc chỉ chạm bytes tương ứng. Nó có thể đã đọc/đánh giá dữ liệu của nhiều dòng rồi trả ra 86.

Một aggregate trả một dòng net 8290 cũng không có nghĩa chỉ đọc một dòng nguồn. Luôn xác định số ở toán tử nào và đang mô tả input/output của toán tử đó.

### 8.2. Thời gian toán tử không luôn cộng trực tiếp thành đầu cuối

Các toán tử có thể được pipeline, thực hiện song song hoặc có quan hệ thời gian theo cách profiler định nghĩa. Không cộng mọi time hiển thị rồi coi chắc chắn bằng elapsed time toàn query.

Đo đầu cuối khi cần và dùng thời gian thành phần để chẩn đoán. Với bộ 110 dòng, overhead, timer resolution và cache có thể chi phối; không khẳng định tốc độ có ý nghĩa thực tế chỉ từ chênh lệch rất nhỏ giữa hai lần.

### 8.3. Không dùng ANALYZE thay việc ghi ngữ nghĩa

Một query có thể nhanh và có predicate được đẩy xuống nhưng tính sai chỉ tiêu. Ví dụ:

```sql
SELECT SUM(captured - refunded - fee)
FROM payments
WHERE captured > 0;
```

Query này bỏ phí của 24 lượt không thu trong bộ chuẩn. Nó cho **8314**, cao hơn net đúng 8290 là 24. Predicate đó phù hợp khi chọn lượt đã thu để xem mã đơn, không phù hợp nếu dùng để cắt phạm vi net được tình huống yêu cầu.

Tối ưu phải giữ câu hỏi nghiệp vụ; “lọc sớm” không có nghĩa được thêm một điều kiện làm mất dữ liệu hợp lệ.

## 9. Filter pushdown khác bỏ qua row group

### 9.1. Reader có thể dùng nhiều tầng

Một chuỗi khái niệm:

```text
Xác định file theo danh sách/phạm vi
→ đọc metadata cần thiết
→ bỏ file/row group/page khi có đủ căn cứ và khả năng hỗ trợ
→ đọc/giải mã cột cần
→ đánh giá điều kiện còn lại
→ trả các dòng phù hợp
```

Khả năng dùng thống kê, page index, bloom filter hoặc những cấu trúc khác phụ thuộc writer, định dạng, engine và cấu hình. Không suy từ tên Parquet rằng mọi cấu trúc tùy chọn đều có và được reader dùng.

### 9.2. Xem thống kê row group bằng PyArrow

```python
import pyarrow.parquet as pq

for file_path in files:
    parquet = pq.ParquetFile(file_path)
    metadata = parquet.metadata
    print(file_path, "row_groups", metadata.num_row_groups)
    for group_index in range(metadata.num_row_groups):
        group = metadata.row_group(group_index)
        for column_index in range(group.num_columns):
            column = group.column(column_index)
            if column.path_in_schema not in ["captured", "refunded"]:
                continue
            stats = column.statistics
            minimum = stats.min if stats is not None and stats.has_min_max else None
            maximum = stats.max if stats is not None and stats.has_min_max else None
            print(group_index, column.path_in_schema,
                  "rows", group.num_rows,
                  "min", minimum, "max", maximum)
```

Bước này đọc metadata để quan sát cách file thực tế được tạo. Nó cũng có thể làm ấm metadata/cache, nên ghi thứ tự thực hiện nếu sau đó benchmark đọc lạnh.

### 9.3. Dự đoán từ dữ liệu rồi kiểm tra thực tế

Với cấu hình ví dụ `row_group_size=32`:

- A có các nhóm 32, 32 và 16 dòng; captured đều 100.
- B có 30 dòng; captured gồm 0 và 100.
- `captured > 0` không có nhóm nào trong bốn nhóm mà min/max cho thấy chắc chắn mọi dòng đều không đạt: A đều đạt, B là nhóm trộn.
- Vì vậy không nên mong predicate này tự loại phần lớn row group của bộ mẫu.

Với `refunded > 0`, chỉ hai dòng đầu A có refunded 100; những dòng khác bằng 0. Thống kê có thể cho engine căn cứ bỏ qua các nhóm toàn 0 nếu writer tạo thống kê phù hợp và reader sử dụng nó.

Thử query sau, xem kế hoạch và quan sát runtime:

```sql
SELECT order_id
FROM payments
WHERE refunded > 0;
```

Kết quả đúng là hai mã đơn 1/2. Việc chỉ có hai dòng kết quả không tự chứng minh chỉ có đúng hai dòng vật lý được đọc; nhóm đầu của A vẫn chứa cả dòng phù hợp lẫn không phù hợp.

Có thể thử thêm `captured > 1000`, vốn không có dòng nào đúng trong bộ mẫu. Engine có thể dùng metadata để suy phạm vi rỗng, nhưng vẫn có công việc metadata/lập kế hoạch; không báo “0 byte I/O” chỉ từ output 0 dòng hoặc một toán tử rỗng.

## 10. Những yếu tố làm pushdown khó thấy hoặc thay đổi

### 10.1. Biểu thức bao cột

Ép kiểu, hàm, UDF hoặc phép tính phức tạp có thể làm một reader không dùng cùng dạng predicate đơn giản, hoặc optimizer có thể viết lại và vẫn đẩy được nó.

Không có quy tắc rằng cứ có hàm là chắc chắn không pushdown. So đúng kế hoạch và điều kiện được giữ lại trên phiên bản đang dùng.

Nếu nguồn tiền đã chuẩn hóa int64, một query không nên phải cast từ text ở mọi lần đọc. Chuẩn hóa kiểu một lần có thể làm cả ngữ nghĩa và kế hoạch dễ kiểm chứng hơn, nhưng vẫn phải đo.

### 10.2. View, join và aggregate

Predicate có thể đi qua một số view/truy vấn con nếu việc chuyển giữ nguyên ý nghĩa. Nó không được chuyển tùy ý qua aggregate, outer join hoặc phép window khi làm thay đổi kết quả.

Không coi một CTE là bảng tạm chắc chắn đã materialize. Engine có thể inline hoặc thực hiện theo cách khác. Đọc scan cuối cùng để biết tập file/cột/predicate thật sự được sử dụng.

Một filter sau tính đơn thành công và filter trực tiếp các lượt có thể phục vụ hai câu hỏi khác nhau. Grain và thứ tự logic cần được giữ trước khi đánh giá tối ưu.

### 10.3. Schema và metadata không giống nhau giữa các file

Các file có kiểu khác nhau có thể khiến engine thêm cast hoặc quy tắc hợp nhất. Nullability, statistics hoặc cấu trúc lồng cũng ảnh hưởng khả năng lập kế hoạch.

Không nới tùy chọn union schema để che việc một file tiền là chuỗi còn file khác là số. Đầu vào không theo hợp đồng cần được xử lý ở ranh giới chuẩn hóa/cách ly, không để mọi query tự đoán.

### 10.4. Partition pruning không phải column pruning

Lọc theo một partition có thể loại file theo vị trí/tổ chức dữ liệu. Chọn ít cột có thể giảm các cột cần đọc trong file còn lại. Filter pushdown còn có thể dùng metadata hoặc đánh giá dòng trong scan.

Ba cơ chế có thể cùng xuất hiện, nhưng cần bằng chứng riêng. Trong lab này, A/B là mã trang/lô; chúng không tự là partition ngày nghiệp vụ và không mang nghĩa một order chỉ có một lượt.

## 11. Đo thời gian và dung lượng có giới hạn rõ

### 11.1. Đo query đầu cuối

```python
from time import perf_counter

query = "SELECT order_id FROM payments WHERE captured > 0"
start = perf_counter()
rows = con.execute(query).fetchall()
elapsed_seconds = perf_counter() - start
print({"rows": len(rows), "elapsed_seconds": elapsed_seconds})
```

Phạm vi đo này gồm thực thi và lấy kết quả vào Python, trong trạng thái kết nối/cache hiện tại. Nó không bao gồm ghi CSV, chuẩn hóa và công bố Parquet trước đó.

Ghi cách khởi tạo môi trường, thứ tự query và số lần chạy. Mở kết nối mới không tự làm lạnh cache hệ điều hành; EXPLAIN, đọc checksum hoặc kiểm tra metadata trước đó cũng có thể thay trạng thái đọc.

Không cần làm những thao tác ảnh hưởng toàn máy để xóa cache chỉ cho bài nhỏ. Có thể báo “cache chưa kiểm soát” và nêu giới hạn, rồi thiết kế benchmark tách biệt nếu mục tiêu thực sự cần.

### 11.2. Các đại lượng byte không tương đương

| Đại lượng | Ý nghĩa | Không tự thay cho |
|---|---|---|
| Kích thước file | Byte object/file đang lưu | Byte query thực đọc |
| Byte cột/khối nén theo metadata | Thông tin bố cục của đơn vị dữ liệu | Đúng số byte truyền trong mỗi lần query |
| Byte quét logic do profiler báo | Theo định nghĩa cụ thể của engine | I/O vật lý hoặc phí object storage nếu semantics khác |
| Byte đọc ở tiến trình/hệ điều hành | Theo công cụ quan sát tương ứng | Byte đi qua mạng tới remote storage trong mọi trường hợp |
| Request/byte từ dịch vụ storage | Hoạt động của đường truy cập đó | Toàn thời gian/chi phí compute |

Dùng profiler/metrics được phiên bản triển khai hỗ trợ, ghi tên và định nghĩa metric. Nếu chưa có số đo byte đọc, ghi **chưa đo**, kèm kích thước file như đại lượng khác; không tự lấy kích thước file nhân tỷ lệ số cột hoặc số dòng output.

Query trả 86/110 dòng cũng không chứng minh đã đọc 86/110 byte. Các dòng có cùng độ rộng logic nhưng dữ liệu cột, nén, metadata và range request vẫn làm quan hệ khác đi.

### 11.3. Mẫu báo cáo

```text
context_id: doi-soat-thanh-toan
query và mục đích:
manifest/file/version input:
schema, DuckDB/PyArrow/Python version:
projection và predicate quan sát ở scan:
filter còn lại ở phía trên scan nếu có:
estimated/actual cardinality theo từng toán tử:
output đã đối chiếu:
thời gian và phạm vi đo:
byte metric, định nghĩa và giá trị; hoặc chưa đo:
cache, thứ tự chạy và cấu hình:
kết luận có bằng chứng và giới hạn:
```

Bộ 110 dòng thích hợp để giải thích ngữ nghĩa và kế hoạch. Nó chưa đại diện hiệu năng trên nhiều năm dữ liệu, hàng triệu file hoặc tải đồng thời của nền tảng.

## 12. Dựng lại và so hai chiều theo dữ kiện

Đọc `lab/rebuilt/manifest.json` bằng cùng cách để tạo view `rebuilt_payments`:

```python
rebuilt_root = Path("lab/rebuilt")
rebuilt_manifest = json.loads(
    (rebuilt_root / "manifest.json").read_text(encoding="utf-8")
)
rebuilt_files = [
    str(rebuilt_root / item["file"]) for item in rebuilt_manifest["batches"]
]
con.read_parquet(rebuilt_files).create_view("rebuilt_payments")

left_only = con.execute("""
    SELECT order_id, attempt, captured, refunded, fee FROM payments
    EXCEPT ALL
    SELECT order_id, attempt, captured, refunded, fee FROM rebuilt_payments
""").fetchall()
right_only = con.execute("""
    SELECT order_id, attempt, captured, refunded, fee FROM rebuilt_payments
    EXCEPT ALL
    SELECT order_id, attempt, captured, refunded, fee FROM payments
""").fetchall()
assert left_only == []
assert right_only == []
```

Hai chiều kiểm tra dòng thiếu/thừa và cả ba khoản tiền tại từng khóa. `EXCEPT ALL` giữ ý nghĩa multiplicity; vẫn kiểm tra khóa ghép duy nhất riêng trước khi diễn giải khác biệt.

Không yêu cầu byte của file rebuild phải giống file trước nếu codec/layout thay đổi hợp lệ. Tính tương đương nghiệp vụ được kiểm tra theo dữ kiện; checksum file dùng để bảo vệ từng bản đã công bố.

Dựng lại bằng cùng code có thể lặp một lỗi chung. Cần kết hợp số liệu chuẩn từ tình huống, phép tính độc lập và những ca có khả năng làm lộ lỗi, không chỉ hai output giống nhau.

## 13. Ca dòng sai và ca mất lượt là hai thử nghiệm riêng

### 13.1. Dòng sai không được dùng để đổi kết quả hợp lệ

Trong một phiên thực hành riêng:

```python
from prepare_plan_lab import parse_row

try:
    parse_row(["101", "1", "100", "120", "1"])
except ValueError as error:
    assert str(error) == "REFUND_EXCEEDS_CAPTURE"
    print({
        "context_id": "doi-soat-thanh-toan",
        "raw": "101,1,100,120,1",
        "reason": str(error),
        "accepted": False,
    })
else:
    raise AssertionError("Dòng hoàn vượt thu phải bị từ chối")
```

Không chèn dòng này vào các file đã công bố. Sau ca riêng, query metrics trên `payments` vẫn phải là 110 lượt, 100 đơn, 86 đơn đã thu, thực nhận 8290. Năm trường của dòng 101 đều parse được thành số nguyên; lỗi là quan hệ refunded 120 vượt captured 100.

Một hệ thống vận hành cần lưu lỗi vào vùng cách ly có quyền/vòng đời và raw reference phù hợp. Chỉ in exception không tự tạo quy trình redrive hoặc đối soát độ đầy đủ.

### 13.2. Tạo output lỗi riêng thiếu `(81, 2)`

Mã sau tạo một artifact thử tách biệt, không thay file A/B đã công bố:

```python
import pyarrow as pa
import pyarrow.parquet as pq
from prepare_plan_lab import SCHEMA

fault_root = Path("lab/missing-case")
fault_root.mkdir(parents=True, exist_ok=False)
source_rows = con.execute("""
    SELECT order_id, attempt, captured, refunded, fee FROM payments
""").fetchall()
fault_rows = [
    dict(zip(["order_id", "attempt", "captured", "refunded", "fee"], row))
    for row in source_rows if (row[0], row[1]) != (81, 2)
]
pq.write_table(
    pa.Table.from_pylist(fault_rows, schema=SCHEMA),
    fault_root / "missing.parquet",
)
con.read_parquet(str(fault_root / "missing.parquet")).create_view("fault_payments")

fault_metrics = con.execute("""
    SELECT
        COUNT(*),
        COUNT(DISTINCT order_id),
        COUNT(DISTINCT order_id) FILTER (WHERE captured > 0),
        SUM(captured), SUM(refunded), SUM(fee),
        SUM(captured - refunded - fee)
    FROM fault_payments
""").fetchone()
assert fault_metrics == (109, 100, 85, 8500, 200, 109, 8191)
```

Artifact lỗi không phải một phiên bản được chấp nhận để công bố. Nó mô phỏng mất dữ kiện nhằm kiểm tra báo cáo và phép đối soát, không phải cách sửa manifest để khiến một lô thiếu trông đủ.

### 13.3. Tìm khóa mất từ bảng kiểm soát

Danh sách khóa của manifest tốt đóng vai trò bảng kiểm soát trong lab. Trong vận hành, bảng đó phải được xác nhận đủ từ nguồn/quy trình bàn giao, không được dựng lại từ chính output đang thiếu.

```python
expected_keys = [
    {"order_id": key[0], "attempt": key[1]}
    for item in manifest["batches"] for key in item["keys"]
]
control_table = pa.Table.from_pylist(expected_keys, schema=pa.schema([
    pa.field("order_id", pa.int64(), nullable=False),
    pa.field("attempt", pa.int64(), nullable=False),
]))
con.register("control_keys", control_table)
missing_keys = con.execute("""
    SELECT order_id, attempt FROM control_keys
    EXCEPT
    SELECT order_id, attempt FROM fault_payments
""").fetchall()
assert missing_keys == [(81, 2)]
```

Đơn 81 vẫn còn lượt 1 nên tổng số đơn vẫn là 100. Lượt 2 bị mất là lượt duy nhất của đơn đó có captured dương, nên số đơn đã thu giảm một. Thực nhận của lượt là `100 - 0 - 1 = 99`, do đó 8290 giảm còn 8191.

Query đọc file thiếu vẫn có thể có projection/filter rất tốt. Kế hoạch scan không chứng minh tập dữ liệu đủ; bảng kiểm soát mới phát hiện dữ kiện không xuất hiện.

Tìm lại lượt `(81, 2)` từ trang B/bản nguồn được phép, áp đúng khóa với tiền `(100, 0, 1)`, kiểm tra và công bố bản sửa hoặc dựng lại trong root mới. Không chỉ cộng thêm 99 vào số tổng hoặc append lại toàn B mà bỏ qua 29 lượt đã có.
## 14. Tự đối chiếu toàn bộ tình huống

Các ca dưới đây độc lập; không cộng lỗi thử, dữ liệu rebuild hoặc bản B phát lại vào tập công bố hợp lệ.

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8000 | 200 | 80 | 7720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Sau phát lại B đúng | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Mất riêng `(81, 2)` | 109 | 100 | 85 | 8500 | 200 | 109 | 8191 |

Dấu chấm ngăn hàng nghìn trong mô tả nguồn như `8.290` có nghĩa 8290 đơn vị, không phải 8,29. Các cột tiền tiếp tục là số nguyên, không cần một sai số làm tròn để đối chiếu bộ này.

Nếu append B lần hai và đọc cả hai bản như dữ kiện mới, số dòng thành 140, thu 9200, hoàn 200, phí 140 và net **8860**, cao hơn đúng 570. Số đơn distinct và số đơn đã thu vẫn có thể là 100/86; hai chỉ số khớp không cứu được tổng tiền sai.

### 14.1. Bằng chứng của từng lớp

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Manifest có đúng A/B và checksum phù hợp | Đang đọc các bản file đã được công bố/xác minh trong giao thức lab | Nguồn luôn đầy đủ trong mọi kỳ hoặc nhiều writer an toàn |
| Đối chiếu khóa và ba khoản tiền hai chiều | Hai tập dữ kiện phù hợp trong phạm vi được so | Code không có lỗi chung nếu cả hai cùng một logic sai |
| Kế hoạch có cột/predicate tại scan | Engine đã lập kế hoạch áp các tối ưu theo hình thức quan sát | Đã đọc ít byte theo một tỷ lệ cụ thể |
| ANALYZE có 86 dòng ở output phù hợp | Quan sát kết quả/lượng dòng tại toán tử trong lần chạy | Mọi dòng vật lý không đạt đều không được đọc |
| Thời gian query đã đo | Hiệu năng của query trong môi trường/phạm vi đó | Năng lực trên dữ liệu lớn, cache khác hoặc tải đồng thời |
| Metric byte có định nghĩa | Khối lượng tương ứng đúng lớp đo | Tổng phí storage/compute hoặc mọi I/O khác của pipeline |

Một kết luận tốt có dạng: “Trong phiên bản và bộ file này, predicate captured được thể hiện tại scan; query trả 86 dòng đúng tập mã; thời gian được đo trong trạng thái cache đã nêu; metric I/O vật lý chưa đo”. Không cần nâng kết luận thành “Parquet chỉ đọc đúng hai phần năm file” khi chưa có bằng chứng đó.

## 15. Từ bài thực hành đến pipeline phân tích

### 15.1. Chất lượng trước tối ưu

Giữ schema và danh tính lượt nhất quán, báo cùng khóa khác giá trị và tách dòng hoàn vượt thu. Đầu vào hợp lệ về kiểu nhưng thiếu `(81, 2)` vẫn không đủ, nên phải có tập kỳ vọng hoặc đối soát nguồn.

Giữ định nghĩa success và net dùng chung. Filter captured dương có thể tốt cho truy vấn mã đơn nhưng làm net sai nếu dùng để loại lượt thất bại có phí. Việc đặt một filter thấp hơn trong kế hoạch không cho phép đổi phạm vi nghiệp vụ.

### 15.2. Tổ chức dữ liệu theo truy vấn, rồi kiểm chứng

Khi dữ liệu lớn hơn, file size, row group, partition và bố cục giá trị ảnh hưởng cơ hội bỏ qua dữ liệu. Quá nhiều tệp nhỏ có thể làm metadata/open overhead lớn; tệp quá lớn hoặc layout không phù hợp có thể tăng phạm vi đọc/ghi lại.

Không lấy 32 dòng/row group của lab làm cấu hình chung. Chọn theo dữ liệu và tải, đo byte, request, thời gian lập kế hoạch/thực thi cùng chi phí ghi/compaction.

Cùng một query có thể có kế hoạch hoặc lợi ích khác khi đổi codec, schema, thống kê, engine hoặc phiên bản. Lưu các cấu hình đó cùng kết quả đo.

### 15.3. dbt và Spark vẫn cần cùng cách đọc bằng chứng

Trong môi trường được hỗ trợ, dbt tổ chức SQL, phụ thuộc, kiểm tra và materialization. Engine đích quyết định kế hoạch; một tên mô hình dbt không chứng minh có pushdown. Với view, table hoặc incremental, quan sát truy vấn thực sự chạm dữ liệu và kiểm tra hợp đồng đầu ra.

Spark có kế hoạch và cơ chế quan sát riêng. Khái niệm chọn cột, predicate, scan và cardinality vẫn hữu ích, nhưng không chuyển nguyên tên toán tử hoặc cú pháp DuckDB sang Spark rồi mong mọi tính năng giống nhau.

Khi nhiều engine đọc bảng lakehouse, dùng giao thức/catalog tương thích để thấy đúng snapshot và các thay đổi/xóa. Đọc trực tiếp tệp nền để có kế hoạch “đơn giản hơn” có thể bỏ qua ngữ nghĩa bảng và làm dữ liệu đã xóa xuất hiện lại.

### 15.4. Phạm vi bảo đảm của mã công bố trong lab

Ví dụ chuẩn bị chỉ có một writer và một root cục bộ được kiểm soát. Nó minh họa B đã công bố nhưng cursor chưa tiến, rồi tiếp tục mà không công bố thêm B. Nó chưa cung cấp lease cho nhiều worker, phục hồi khi mất cả manifest, giao dịch nhiều bảng hoặc chính sách lưu giữ lịch sử.

Nếu manifest/cursor bị mất hoặc bị sửa trái hợp đồng, dừng và đối soát bằng nguồn/file/metadata còn có thẩm quyền. Không suy cursor từ tên file lớn nhất hoặc tiếp tục từ một cursor còn sót khi không thể chứng minh các lô trước đã công bố.

Trong hệ thống thật, cần cơ chế giao dịch/commit/idempotency phù hợp nền tảng, theo dõi trạng thái chưa rõ sau timeout và quyền ngăn sửa các input đã công bố ngoài quy trình.

### 15.5. DataOps giữ quyết định có thể xem lại

Lưu code/query, schema, thư viện, tập file công bố, kế hoạch, kết quả đối chiếu và metric. Khi một tối ưu được triển khai, chạy các ca có khả năng phát hiện thay đổi ngữ nghĩa: phát lại B, đơn đã hoàn hết, lượt không thu có phí, dòng hoàn vượt thu và lượt bị mất.

Không cần lặp mọi benchmark lớn cho mọi thay đổi nhỏ. Chọn phạm vi theo ảnh hưởng; thay schema/codec/layout có thể cần kiểm tra scan/I/O, thay filter cần kiểm tra phạm vi chỉ tiêu, thay công bố cần diễn tập retry/cursor.

Vùng lỗi, query history và bản ghi kiểm tra có quyền/vòng đời. Không chép payload nhạy cảm vào log chung chỉ để giải thích một kế hoạch. Lineage cần đủ để lần output về batch/manifest, file/version và code được dùng.

## 16. Bài tập tự kiểm tra

### Bài 1: Cột output và cột liên quan

Query `SELECT order_id FROM payments WHERE captured > 0` có một cột đầu ra. Người học kết luận scan không cần biết captured.

Vì sao sai? Nếu captured không nằm trong danh sách projection nhưng nằm ở filter của scan, có thể kết luận engine bỏ qua predicate không? Metadata có thể tham gia thế nào?

### Bài 2: Pushdown và số byte

Kế hoạch cho thấy captured > 0 tại scan và output thực tế là 86 dòng. Người học báo query chỉ đọc 86/110 kích thước file.

Hai bằng chứng đó đã nói được gì, chưa nói được gì? Cần metric và định nghĩa nào trước khi báo byte vật lý?

### Bài 3: Bộ lọc làm net thay đổi

Một người thêm WHERE captured > 0 vào query SUM(captured - refunded - fee), vì muốn đẩy lọc xuống scan.

Net sai bằng bao nhiêu trong bộ chuẩn? Có bao nhiêu lượt bị bỏ và điều kiện nào của hợp đồng bị thay đổi? Vì sao có plan đẹp chưa đủ để chấp nhận?

### Bài 4: Row group và min/max

A gồm các nhóm 32/32/16, captured đều 100. B có một nhóm 30 dòng, captured gồm 0 và 100.

Với captured > 0, min/max có chứng minh được một nhóm nào chắc chắn không có dòng phù hợp không? Với refunded > 0, các nhóm toàn 0 có vai trò gì? Vì sao nhóm có cả 0/100 vẫn có thể cần đọc dữ liệu để xác định dòng đúng?

### Bài 5: Kế hoạch của dữ liệu thiếu

File thử bỏ `(81, 2)` vẫn có projection/filter tại scan, không lỗi kiểu và query chạy nhanh.

Những chỉ số đúng kỳ vọng nào thay đổi, chỉ số nào không đổi? Cần bảng kiểm soát nào để tìm đúng khóa mất? Kế hoạch có tự phát hiện không?

### Bài 6: Crash sau B

Manifest đã có A/B, cursor vẫn trỏ trước B. Lần tiếp tục nhận lại B có cùng dữ kiện.

Mã lab phải kiểm tra gì và vì sao không thêm B thứ hai? Nếu chỉ glob thư mục có cả tệp tạm/lần thử, có nguy cơ nào mà EXPLAIN không tự loại bỏ?

### Bài 7: So benchmark

Lần đầu chạy query sau tính checksum mọi file; lần sau chạy lại trong cùng kết nối. Một báo cáo gọi lần đầu là cold và lần sau là warm, nhưng không đo cache hay byte.

Cách mô tả nào vượt bằng chứng? Cần ghi phạm vi, thứ tự chạy và giới hạn thế nào? Có nên lấy một chênh lệch nhỏ trên 110 dòng để dự báo toàn nền tảng không?

## 17. Gợi ý tự đối chiếu bài tập

**Bài 1:** Predicate cần thông tin captured, dù output chỉ có order_id. Scan có thể dùng dữ liệu hoặc metadata của captured và chỉ trả order_id lên trên. Danh sách projection và filter có vai trò khác nhau; thiếu captured trong danh sách output không chứng minh mất predicate. Đọc toàn mô tả scan và kiểm tra kết quả.

**Bài 2:** Đã có bằng chứng về vị trí predicate theo kế hoạch và số dòng output thực tế trong lần chạy. Chưa biết byte vật lý, row group/page đã bỏ hoặc cache tác động ra sao. Dùng profiler/metrics phù hợp, nêu rõ byte logic/process/storage và phạm vi đo. Không suy tỷ lệ byte từ tỷ lệ dòng.

**Bài 3:** Có 24 lượt captured 0 bị bỏ, mỗi lượt fee 1 và refunded 0, nên net sai tăng từ 8290 lên 8314. Hợp đồng yêu cầu tiền của mọi lượt trong phạm vi, gồm phí thất bại. Một tối ưu không được thay đầu vào nghiệp vụ chỉ để query scan ít hơn.

**Bài 4:** Không có nhóm nào được min/max của captured chứng minh hoàn toàn không đạt: A đều đạt, B là nhóm trộn. Với refunded > 0, các nhóm có max 0 không có dòng đúng và có thể được reader bỏ khi thống kê/khả năng hỗ trợ phù hợp. Nhóm trộn chỉ cho biết có thể có dòng đúng, chưa chỉ ra chính xác dòng nào bằng min/max.

**Bài 5:** Còn 109 lượt, 100 đơn, 85 đơn đã thu, thu 8500/hoàn 200/phí 109/net 8191. Đơn 81 còn lượt 1 nên distinct đơn không giảm. So tập khóa nguồn/manifest tốt với output tìm `(81, 2)`. Kế hoạch của query trên file thiếu chỉ mô tả thực thi trên tập được đưa vào, không tự tạo bằng chứng nguồn đầy đủ.

**Bài 6:** Xác minh batch/content signature, bản file đã công bố và nội dung theo hợp đồng, rồi coi B là replay và tiếp tục cursor. Không thêm file nghiệp vụ B thứ hai. Wildcard có thể kéo vào bản cũ/tệp tạm/bản thử và tạo trùng; optimizer không biết đó là file ngoài phạm vi nếu consumer đã chỉ định nó như input.

**Bài 7:** Tính checksum có thể đã đọc toàn bộ file và làm ấm cache, nên không tự gọi lần query sau đó là cold. Ghi bước đã thực hiện, kết nối, thứ tự, elapsed scope, cache chưa kiểm soát và byte chưa đo. Chênh nhỏ trên fixture có thể là overhead/nhiễu; cần tải/môi trường đại diện trước khi dự báo hiệu năng hoặc chi phí nền tảng.

## 18. Ghi nhớ

Đọc kế hoạch để tìm scan, cột cần thiết, predicate tại scan và những toán tử còn lại. Dùng ANALYZE/kết quả thực để kiểm tra cardinality và thời gian; dùng metric được định nghĩa riêng nếu muốn kết luận về byte I/O.

Giữ đúng tập file công bố và hợp đồng thanh toán trước khi tối ưu. Projection/filter pushdown không thay thế kiểm tra khóa, phát lại, lượt thiếu hay định nghĩa net. Khi bằng chứng được lưu cùng code, manifest và cấu hình, Python, PyArrow, DuckDB cùng DataOps hỗ trợ một pipeline warehouse hoặc lakehouse vừa có thể giải thích tính đúng vừa có thể đánh giá hiệu năng.