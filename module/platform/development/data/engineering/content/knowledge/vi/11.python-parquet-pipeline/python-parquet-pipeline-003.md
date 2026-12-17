# Dùng PyArrow chuẩn hóa kiểu tiền, tách dòng sai và xuất báo cáo nguyên nhân

Một cột tiền đọc được thành chuỗi chưa phải cột tiền có thể tính toán an toàn. Nếu thư viện suy ra số dấu phẩy động, một mã lượt bị thiếu hoặc một khoản hoàn lớn hơn khoản thu bị đổi thành null rồi bỏ qua, pipeline có thể xuất được Parquet nhưng số liệu đã sai.

Trong bài này, PyArrow được dùng để tạo bảng có schema rõ ràng từ dữ liệu đã được kiểm tra. Phần kiểm tra quyết định dòng nào hợp lệ, dòng nào phải cách ly và vì sao. Báo cáo chất lượng giữ cả phần được chấp nhận lẫn phần chưa được dùng, thay vì để lỗi biến mất sau bước chuyển định dạng.

Tình huống thực hành xuyên suốt có mã **`doi-soat-thanh-toan`**: chuyển CSV lịch sử thử thanh toán sang Parquet, nhận lại trang B và chứng minh phần dữ liệu hợp lệ không đổi. Đây là một bước chuẩn hóa có thể đặt trước các mô hình warehouse hoặc lakehouse, rồi mở rộng sang điều phối, dbt, Spark và vận hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn kiểu Arrow phù hợp với tiền nguyên và nhận diện giới hạn phạm vi.
- Kiểm tra riêng cú pháp số, miền giá trị, quan hệ giữa các trường và danh tính lượt thanh toán.
- Tách dòng sai với mã nguyên nhân, vị trí nguồn và dữ liệu đủ để đối soát.
- Phân biệt gửi lại cùng giá trị với cùng khóa nhưng khác giá trị.
- Ghi Parquet từ schema đã định và đối chiếu kết quả đọc lại bằng DuckDB.
- Giải thích vì sao dữ liệu đủ kiểu vẫn có thể thiếu lượt, và vì sao số đơn không phát hiện mọi sự cố.

## 2. Hợp đồng của tình huống thực hành

Tệp đầu vào tên **`12-payments.csv`**, có đúng năm cột:

```text
order_id,attempt,captured,refunded,fee
```

Các quy tắc bắt buộc:

1. Cả năm giá trị là số nguyên.
2. `order_id` và `attempt` phải dương.
3. `captured`, `refunded`, `fee` dùng cùng đơn vị tiền và không âm.
4. `refunded <= captured` cho từng lượt.
5. Cặp `(order_id, attempt)` định danh một lượt thanh toán.
6. Cùng khóa và cùng cả ba khoản tiền là gửi lại, không tạo lượt mới.
7. Cùng khóa nhưng khác khoản tiền phải được báo để đối soát, không chọn tùy ý một dòng.

Bộ dữ liệu không đặt tên tiền tệ hay hệ số quy đổi. Bài dùng nguyên **đơn vị tiền của bộ dữ liệu**, không tự gắn VND, USD, đồng hay xu.

### 2.1. Lượt khác với đơn

Một đơn có thể có nhiều lượt thử. Vì vậy:

```text
Grain dữ liệu: một lượt thanh toán
Khóa lượt: (order_id, attempt)
Khóa đơn: order_id
```

Đơn thành công nếu có **ít nhất một lượt `captured > 0`**, kể cả khoản đã thu sau đó được hoàn hết. Không dùng `captured - refunded > 0` làm định nghĩa đơn thành công.

Tiền thực nhận của phạm vi là:

```text
SUM(captured - refunded - fee)
```

Phí vẫn tồn tại ở lượt có captured bằng 0. Một lượt `captured=0, refunded=0, fee=1` hợp lệ và có thực nhận **-1**. Hợp đồng không yêu cầu `fee <= captured` và không yêu cầu thực nhận của mỗi lượt không âm.

### 2.2. Phân trang và sự cố được giao

- Trang A là **80 dòng dữ liệu đầu**, không tính header.
- Trang B là **30 dòng còn lại**.
- API giả trả **A, B, rồi B một lần nữa**.
- Thứ tự CSV chỉ phục vụ chia trang, không thay khóa lượt hoặc thứ tự nghiệp vụ.
- Mô phỏng dừng sau khi B được công bố nhưng trước khi lưu con trỏ; chạy lại phải không làm báo cáo tăng.

Phần chuẩn hóa trong bài tạo bảng lượt duy nhất và bằng chứng lỗi. Nó chưa tự cung cấp một giao dịch công bố nhiều tệp/checkpoint bền vững. Ranh giới đó được làm rõ ở phần xử lý phát lại.

## 3. Chuẩn bị dữ liệu mà không chép toàn bộ 110 dòng

Tình huống có nguồn mẫu trong kho học liệu tại `temp-module/data-analyst-checks/data/12-payments.csv`. Người học dùng tệp được cung cấp hoặc tạo lại **đúng bộ mẫu** bằng mã dưới đây trong thư mục thực hành riêng:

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
assert len(rows[:80]) == 80
assert len(rows[80:]) == 30

fixture_path = Path("12-payments.csv")
if fixture_path.exists():
    raise FileExistsError("Dùng tệp đã có hoặc chọn thư mục thực hành mới")

with fixture_path.open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["order_id", "attempt", "captured", "refunded", "fee"])
    writer.writerows(rows)
```

Cấu trúc này tái tạo đúng dữ kiện tình huống: 80 đơn đầu có một lượt thu 100; đơn 1/2 hoàn hết 100. Đơn 81–90 có hai lượt; chỉ lượt 2 của đơn 81–86 thu 100. Đơn 91–100 có một lượt không thu. Mọi lượt đều có phí 1.

Mã sinh fixture chỉ dành cho bộ dữ liệu này, không phải cách tạo một nguồn tham chiếu thay thế hệ thống thật. Không dùng nó để tự sửa dữ liệu nguồn khi phát hiện chênh lệch trong vận hành.

## 4. Chọn kiểu tiền và thời điểm dùng PyArrow

### 4.1. Giữ số nguyên, không đi qua float

Với hợp đồng năm cột số nguyên, có thể chọn `int64` cho bảng Arrow nếu giá trị nằm trong khoảng biểu diễn. Python `int` có thể giữ giá trị lớn hơn `int64`, nên bước kiểm tra cần phát hiện giới hạn trước khi tạo bảng.

Không chuyển `"100"` thành `100.0` rồi ép ngược số nguyên; cách đó có thể nhận nhầm `"100.5"`, tạo làm tròn ngoài hợp đồng hoặc làm mất độ chính xác với số lớn.

Trong ví dụ, phép phân tích dùng chuỗi số nguyên có dấu tùy chọn. Khoảng trắng hai đầu được bỏ theo quy ước chuẩn hóa của bài. Chuỗi thập phân, ký hiệu tiền tệ, dấu phân cách hàng nghìn, `NaN`, `inf`, chuỗi rỗng và chữ không hợp lệ đều bị từ chối.

### 4.2. Khi nào mới cần decimal?

Nếu nguồn sau này dùng phần lẻ tiền, phải chọn precision, scale, đơn vị và quy tắc làm tròn theo hợp đồng mới. Arrow có kiểu decimal cho các yêu cầu phù hợp, nhưng không cần tự đổi bộ nguyên của bài sang thập phân hoặc nhân thêm 100.

Đừng dùng cùng một cột để trộn tiền nguyên ở nguồn này và đơn vị nhỏ nhất ở nguồn khác. Kiểu giống nhau không tự chứng minh cùng đơn vị.

### 4.3. Schema không thay validator

```python
import pyarrow as pa

PAYMENT_SCHEMA = pa.schema(
    [
        pa.field("order_id", pa.int64(), nullable=False),
        pa.field("attempt", pa.int64(), nullable=False),
        pa.field("captured", pa.int64(), nullable=False),
        pa.field("refunded", pa.int64(), nullable=False),
        pa.field("fee", pa.int64(), nullable=False),
    ],
    metadata={
        b"grain": b"one_payment_attempt",
        b"money_unit": b"dataset_unit",
        b"contract": b"doi-soat-thanh-toan-v1",
    },
)
```

`int64` không tự bảo vệ điều kiện dương, không âm, hoàn không vượt thu hoặc khóa duy nhất. `nullable=False` là phần mô tả schema; validator và phép kiểm tra dữ liệu vẫn phải chứng minh không có giá trị thiếu hoặc sai.

## 5. Thiết kế nguyên nhân lỗi và quyết định chấp nhận

| Mã | Điều kiện | Phạm vi xử lý trong bài |
|---|---|---|
| COLUMN_COUNT_MISMATCH | Dòng không có đúng năm trường | Cách ly dòng đã xác định được ranh giới |
| INTEGER_REQUIRED | Trường không là biểu diễn số nguyên được cho phép | Cách ly, không gán 0 |
| INT64_OUT_OF_RANGE | Số nguyên vượt phạm vi kiểu đích | Cách ly, không cắt hoặc làm tròn |
| POSITIVE_REQUIRED | order_id hoặc attempt không dương | Cách ly |
| NON_NEGATIVE_REQUIRED | Một khoản tiền âm | Cách ly |
| REFUND_EXCEEDS_CAPTURE | refunded lớn hơn captured | Cách ly |
| KEY_VALUE_CONFLICT | Cùng khóa lượt, khác ba khoản tiền | Báo cả nhóm; chặn xuất Parquet của lần xử lý đó |

Cùng khóa/cùng tiền được ghi là `duplicate_same_value`, không phải một lỗi nghiệp vụ cần sửa và cũng không phải lượt mới.

### 5.1. Giữ nhiều nguyên nhân khi có thể đánh giá

Một dòng có thể sai cả order_id lẫn fee. Báo cáo có thể giữ danh sách lỗi, kèm field và mã. Tuy nhiên, nếu amount không đọc được thành số, chưa thể kết luận kiểm tra `refunded <= captured` đã đạt hay thất bại; nó chưa được đánh giá.

Không dùng một mã exception không ổn định làm toàn bộ danh mục lỗi. Exception kỹ thuật có thể là chi tiết phụ, còn reason code cần đủ ổn định để tổng hợp và giao việc.

### 5.2. Mức chặn công bố cần rõ

Bài cho phép tách dòng sai độc lập ra và tạo bảng hợp lệ dưới trạng thái `PARTIAL`. Nếu có xung đột cùng khóa, không tự chọn first/last; lần đó có trạng thái `BLOCKED_CONFLICT` và không xuất bảng Parquet hợp lệ.

Đây là chính sách phòng ngừa cho bài thực hành. Với sản phẩm khác, có thể chặn cả lô ngay khi có một dòng sai, hoặc công bố một phần có hợp đồng riêng. Không tự suy từ việc đã có file `valid.parquet` rằng báo cáo đã đầy đủ hay đã được công bố chính thức.

## 6. Chương trình chuẩn hóa và xuất báo cáo

Đoạn sau là chương trình thực hành hoàn chỉnh, lưu thành `normalize_payments.py`. Nó dùng Python và PyArrow đã được cài trong môi trường thực hành, ghi phiên bản PyArrow vào báo cáo và không ghi đè thư mục kết quả đã tồn tại.

Các chế độ là những ca **độc lập**:

- `base`: đọc bộ gốc 110 dòng.
- `replay-b`: giả lập A, B, B, tức 140 lần nhận.
- `invalid-row`: thêm riêng dòng `101,1,100,120,1` vào bộ gốc.
- `missing-81-2`: bỏ riêng lượt `(81, 2)` khỏi bộ gốc.

```python
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

COLUMNS = ["order_id", "attempt", "captured", "refunded", "fee"]
MONEY = ["captured", "refunded", "fee"]
INT_MIN, INT_MAX = -(1 << 63), (1 << 63) - 1
INTEGER_TEXT = re.compile(r"[+-]?[0-9]+")
SCHEMA = pa.schema(
    [pa.field(name, pa.int64(), nullable=False) for name in COLUMNS],
    metadata={
        b"grain": b"one_payment_attempt",
        b"money_unit": b"dataset_unit",
        b"contract": b"doi-soat-thanh-toan-v1",
    },
)


def validate_row(raw):
    if len(raw) != len(COLUMNS):
        return None, [{"code": "COLUMN_COUNT_MISMATCH"}]

    row, errors = {}, []
    for field, text in zip(COLUMNS, raw):
        token = text.strip()
        if INTEGER_TEXT.fullmatch(token) is None:
            errors.append({"code": "INTEGER_REQUIRED", "field": field})
            continue
        try:
            value = int(token)
        except ValueError:
            errors.append({"code": "INTEGER_REQUIRED", "field": field})
            continue
        if not INT_MIN <= value <= INT_MAX:
            errors.append({"code": "INT64_OUT_OF_RANGE", "field": field})
            continue
        row[field] = value

    if errors:
        return None, errors

    for field in ["order_id", "attempt"]:
        if row[field] <= 0:
            errors.append({"code": "POSITIVE_REQUIRED", "field": field})
    for field in MONEY:
        if row[field] < 0:
            errors.append({"code": "NON_NEGATIVE_REQUIRED", "field": field})
    if row["refunded"] > row["captured"]:
        errors.append({"code": "REFUND_EXCEEDS_CAPTURE", "field": "refunded"})
    return (None, errors) if errors else (row, [])


def read_fixture(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, None)
        if header != COLUMNS:
            raise ValueError(f"Header phải là {COLUMNS!r}, nhận {header!r}")
        # CSV không đọc được ranh giới sẽ gây lỗi và chặn cả tệp.
        return list(reader)


def received_rows(base, scenario):
    if len(base) != 110:
        raise ValueError("Bộ thực hành phải có đúng 110 dòng dữ liệu")
    pages = [("A", base[:80]), ("B", base[80:])]
    if scenario == "replay-b":
        pages.append(("B_REPLAY", base[80:]))
    elif scenario == "invalid-row":
        pages.append(("INVALID_TEST", [["101", "1", "100", "120", "1"]]))
    elif scenario == "missing-81-2":
        pages = [
            (page, [raw for raw in rows if raw[:2] != ["81", "2"]])
            for page, rows in pages
        ]

    receipt_no = 0
    for page, rows in pages:
        for page_row, raw in enumerate(rows, start=1):
            receipt_no += 1
            yield {
                "receipt_no": receipt_no,
                "page": page,
                "page_row": page_row,
                "raw": raw,
            }


def summarize(rows):
    captured = sum(row["captured"] for row in rows)
    refunded = sum(row["refunded"] for row in rows)
    fee = sum(row["fee"] for row in rows)
    return {
        "unique_attempts": len(rows),
        "orders": len({row["order_id"] for row in rows}),
        "successful_orders": len({
            row["order_id"] for row in rows if row["captured"] > 0
        }),
        "captured": captured,
        "refunded": refunded,
        "fee": fee,
        "net_received": captured - refunded - fee,
    }


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8", newline="") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def run(source, output, scenario):
    base = read_fixture(source)
    groups, rejected, duplicates = {}, [], []
    input_receipts = 0
    for receipt in received_rows(base, scenario):
        input_receipts += 1
        row, errors = validate_row(receipt["raw"])
        if errors:
            rejected.append({**receipt, "errors": errors})
            continue
        key = (row["order_id"], row["attempt"])
        groups.setdefault(key, []).append({**receipt, "typed": row})

    valid, conflict_keys = [], []
    for key, entries in groups.items():
        values = {tuple(entry["typed"][field] for field in MONEY)
                  for entry in entries}
        if len(values) > 1:
            conflict_keys.append(list(key))
            for entry in entries:
                rejected.append({
                    **entry,
                    "errors": [{"code": "KEY_VALUE_CONFLICT"}],
                })
            continue
        valid.append(entries[0]["typed"])
        for entry in entries[1:]:
            duplicates.append({
                "receipt_no": entry["receipt_no"],
                "page": entry["page"],
                "page_row": entry["page_row"],
                "key": list(key),
                "classification": "duplicate_same_value",
            })

    valid.sort(key=lambda row: (row["order_id"], row["attempt"]))
    reason_counts = Counter(
        error["code"]
        for record in rejected
        for error in record["errors"]
    )
    status = ("BLOCKED_CONFLICT" if conflict_keys else
              "PARTIAL" if rejected else "VALIDATED")
    report = {
        "context_id": "doi-soat-thanh-toan",
        "scenario": scenario,
        "source": str(source),
        "pyarrow_version": pa.__version__,
        "input_receipts": input_receipts,
        "accepted_unique_attempts": len(valid),
        "duplicate_receipts": len(duplicates),
        "rejected_receipts": len(rejected),
        "reason_counts": dict(reason_counts),
        "conflict_keys": conflict_keys,
        "status": status,
        "parquet_written": False,
        "metrics": summarize(valid) if not conflict_keys else None,
    }
    assert input_receipts == len(valid) + len(duplicates) + len(rejected)

    output.mkdir(parents=True, exist_ok=False)
    write_jsonl(output / "rejected.jsonl", rejected)
    write_jsonl(output / "duplicates.jsonl", duplicates)
    if not conflict_keys:
        table = pa.Table.from_pylist(valid, schema=SCHEMA)
        table.validate(full=True)
        pq.write_table(table, output / "valid.parquet")
        report["parquet_written"] = True
    with (output / "report.json").open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if conflict_keys else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--scenario",
        choices=["base", "replay-b", "invalid-row", "missing-81-2"],
        default="base",
    )
    args = parser.parse_args()
    raise SystemExit(run(args.source, args.output, args.scenario))
```

Chương trình giữ dữ liệu trong bộ nhớ để tập trung vào bộ 110 dòng. Đây không phải cam kết mở rộng cho nguồn lớn. `Table.validate(full=True)` kiểm tra cấu trúc Arrow theo khả năng thư viện, không thay thế validator nghiệp vụ hoặc đối soát tập khóa nguồn.

Nếu gặp lỗi I/O khi ghi các output, thư mục kết quả có thể mới được ghi một phần. Consumer vận hành không được tự coi sự tồn tại của `valid.parquet` là công bố hoàn tất. Cần lớp ghi chuẩn bị/manifest/commit phù hợp như phần ranh giới công bố bên dưới.
## 7. Chạy các ca thực hành trong thư mục riêng

Giả sử môi trường Python hiện tại đã có PyArrow và DuckDB tương thích. Ghi lại phiên bản Python và các thư viện trước khi đối chiếu; không chỉ ghi “phiên bản mới nhất”.

```text
python normalize_payments.py 12-payments.csv lab/base --scenario base
python normalize_payments.py 12-payments.csv lab/replay --scenario replay-b
python normalize_payments.py 12-payments.csv lab/invalid --scenario invalid-row
python normalize_payments.py 12-payments.csv lab/missing --scenario missing-81-2
python normalize_payments.py 12-payments.csv lab/rebuilt --scenario base
```

Chọn các thư mục chưa tồn tại. Chương trình cố ý không ghi đè kết quả một lần chạy cũ; điều đó giúp tránh dùng nhầm `report.json` mới với Parquet cũ. Không cần xóa dữ liệu gốc để làm lại; dùng một tên thư mục thử mới.

Mỗi ca không có xung đột tạo:

```text
valid.parquet       — các lượt duy nhất đủ điều kiện
rejected.jsonl      — những lần nhận bị từ chối với nguyên nhân
duplicates.jsonl    — các lần gửi lại đã nhận diện
report.json         — số đo và trạng thái của lần chuẩn hóa
```

Các lệnh này là hướng dẫn cho người học. Những bảng số liệu ở phần tự đối chiếu là **kết quả kỳ vọng từ dữ kiện**, không phải báo cáo rằng đã benchmark trên máy cụ thể.

### 7.1. Ca dòng sai được giữ riêng

`invalid-row` thêm đúng dòng:

```csv
101,1,100,120,1
```

Cả năm trường parse được thành số nguyên, khóa dương và tiền không âm. Lỗi là **`REFUND_EXCEEDS_CAPTURE`**, vì 120 lớn hơn 100. Không gắn lỗi `INTEGER_REQUIRED`, không sửa refunded thành 100 và không cộng khoản thực nhận của dòng sai vào báo cáo hợp lệ.

Trong ca này, bảng hợp lệ vẫn có 110 lượt và giữ nguyên kết quả tiền. Báo cáo có 111 lần nhận, một lần bị từ chối, trạng thái `PARTIAL`. Giữ kết quả hợp lệ không có nghĩa biến dòng 101 thành một khoản thanh toán được chấp nhận.

### 7.2. Trường hợp sai kiểu khác với sai quan hệ tiền

Có thể gọi hàm validator trong một phiên Python thực hành riêng:

```python
from normalize_payments import validate_row

_, errors = validate_row(["101", "1", "100", "120", "1"])
assert [error["code"] for error in errors] == ["REFUND_EXCEEDS_CAPTURE"]

row, errors = validate_row(["81", "1", "0", "0", "1"])
assert errors == []
assert row["captured"] - row["refunded"] - row["fee"] == -1

row, errors = validate_row(["101", "1", "100.5", "0", "1"])
assert row is None
assert any(error["code"] == "INTEGER_REQUIRED" for error in errors)
```

Đây là các ca độc lập để kiểm tra hợp đồng, không bổ sung chúng vào bộ chuẩn rồi tiếp tục so 8290. Những khẳng định này kiểm tra một rủi ro cụ thể: tiền thập phân bị nhận nhầm, hoàn vượt thu không bị chặn hoặc lượt thất bại có phí bị loại sai.

## 8. Đọc lại Parquet và đối chiếu bằng DuckDB

Dùng đúng đường dẫn file của từng kết quả, tránh wildcard kéo cả `base`, `replay`, `rebuilt` vào một truy vấn rồi cộng chúng như những lô độc lập.

```python
from pathlib import Path
import json
import duckdb
import pyarrow.parquet as pq

folder = Path("lab/base")
parquet_path = folder / "valid.parquet"

arrow_table = pq.read_table(parquet_path)
print(arrow_table.schema)
assert arrow_table.num_rows == 110
assert arrow_table.column_names == [
    "order_id", "attempt", "captured", "refunded", "fee"
]

con = duckdb.connect()
print("DuckDB", duckdb.__version__)
result = con.execute(
    """
    SELECT
        COUNT(*) AS unique_attempts,
        COUNT(DISTINCT order_id) AS orders,
        COUNT(DISTINCT order_id) FILTER (
            WHERE captured > 0
        ) AS successful_orders,
        SUM(captured) AS captured,
        SUM(refunded) AS refunded,
        SUM(fee) AS fee,
        SUM(captured - refunded - fee) AS net_received
    FROM read_parquet(?)
    """,
    [str(parquet_path)],
).fetchone()

with (folder / "report.json").open(encoding="utf-8") as handle:
    report = json.load(handle)
metric_names = [
    "unique_attempts", "orders", "successful_orders",
    "captured", "refunded", "fee", "net_received",
]
assert result == tuple(report["metrics"][name] for name in metric_names)
assert result == (110, 100, 86, 8600, 200, 110, 8290)
print(result)
```

SQL tính số đơn thành công bằng điều kiện trên từng lượt rồi distinct order_id. Đơn 1/2 vẫn thuộc tập thành công vì từng captured 100 dù refunded cũng 100. Nếu dùng net dương để đếm, sẽ đổi chỉ tiêu.

Đối chiếu Python với DuckDB là bằng chứng rằng dữ liệu ghi/đọc và cách tổng hợp phù hợp trên phạm vi này. Hai đường vẫn có thể cùng bị tác động bởi dữ liệu chuẩn hóa sai, nên phải kết hợp hợp đồng, fixture đã biết và kiểm tra theo khóa ở các phần sau.

### 8.1. Kiểm tra khóa và miền giá trị trên file đã ghi

```sql
SELECT order_id, attempt, COUNT(*) AS row_count
FROM payment_attempts
GROUP BY order_id, attempt
HAVING COUNT(*) <> 1;
```

Trong SQL minh họa này, `payment_attempts` là quan hệ đọc **một file Parquet kết quả** bằng `read_parquet` như trên. Không tự coi tên quan hệ đó là một bảng đã tồn tại trong mọi môi trường.

Thêm kiểm tra các cột không NULL và các điều kiện dương/không âm/hoàn không vượt thu theo hợp đồng. Một khóa chỉ bị lặp hai lần cùng tiền vẫn làm SUM tăng nếu consumer bỏ qua bước chuẩn hóa.

Tính duy nhất theo order_id là một kiểm tra sai cho fact này: các đơn 81–90 có hai lượt hợp lệ. Khóa đúng là hai cột, không phải một cột đại diện cho đơn.

### 8.2. Xem kế hoạch chỉ đọc mã đơn với điều kiện captured

```python
plan_rows = con.execute(
    """
    EXPLAIN
    SELECT order_id
    FROM read_parquet(?)
    WHERE captured > 0
    """,
    [str(parquet_path)],
).fetchall()
for plan_row in plan_rows:
    print(plan_row)
```

Truy vấn chỉ trả order_id nhưng cần captured để đánh giá bộ lọc. Hãy quan sát kế hoạch xem scan/projection/filter được engine biểu diễn ra sao. Không yêu cầu refunded và fee chỉ vì chúng nằm trong cùng file nếu engine không cần đọc chúng cho truy vấn đó.

Không khẳng định chỉ đọc đúng một cột vật lý vì đầu ra có một cột: captured vẫn liên quan đến predicate. Cũng không suy số byte đọc chỉ bằng `2/5` kích thước file; metadata, encoding, compression, row group, bộ lọc và cache đều ảnh hưởng.

Kế hoạch logical/physical không tự là số byte đã truyền từ storage. Nếu cần số đo I/O, dùng profiler/metrics được phiên bản engine và đường lưu trữ hỗ trợ, ghi rõ metric là byte quét logic, byte đọc ở tiến trình hay byte request storage. Không ghi một con số chưa đo như kết quả thực nghiệm.

## 9. Phát lại B: chứng minh chuẩn hóa và bảo vệ công bố

### 9.1. Tập A, B, B trong một lần chạy

Ca `replay-b` đưa 140 lần nhận vào cùng bộ kiểm tra. Nó phải cho:

```text
110 lượt hợp lệ duy nhất
30 lần nhận trùng cùng giá trị
0 lần nhận bị loại trong bộ chuẩn
140 = 110 + 30 + 0
```

Ba khoản tiền của mọi khóa B được so với khóa đã có. Không chỉ dùng `order_id` để bỏ trùng, vì lượt 1/2 của cùng đơn có thể khác captured và đều cần giữ phí.

Nếu cùng `(order_id, attempt)` nhưng captured/refunded/fee khác, chương trình báo `KEY_VALUE_CONFLICT`, ghi các dòng liên quan và không xuất Parquet của lần xử lý đó. Không chọn last row dựa trên thứ tự A/B/B vì tình huống không cung cấp quy tắc phiên bản để phân xử.

### 9.2. Dừng sau công bố B là một ranh giới bền vững riêng

Trong một pipeline nhiều lần chạy, dictionary của chương trình không còn khi tiến trình dừng. Chuẩn hóa `A,B,B` trong RAM chứng minh logic nhận diện khóa, nhưng chưa đủ chứng minh công bố/chạy lại an toàn qua sự cố.

Cần danh sách tệp **đã được công bố** có mã lô, số dòng, tập khóa và tổng từng cột tiền như tình huống yêu cầu. Một bản ghi khái niệm:

```text
batch_id: B
input_identity: trang B của phạm vi bài
published_file: một phiên bản tệp xác định
row_count: 30
keys: tập 30 cặp (order_id, attempt)
captured_sum: 600
refunded_sum: 0
fee_sum: 30
publication_status: COMMITTED theo cơ chế đã chọn
```

Consumer đọc danh sách công bố, không glob mọi file tạm/lần thử trong thư mục. Danh tính lô không thay khóa lượt: hai lô khác nhau vẫn có thể chứa cùng khóa, cần đối soát theo hợp đồng.

### 9.3. Lịch sự cố cần diễn tập

```text
A được kiểm tra, ghi và công bố
B được kiểm tra, ghi và công bố
Tiến trình dừng trước khi lưu con trỏ sau B
Nguồn trả lại B khi khởi động lại
Pipeline xác minh B đã được công bố với cùng dữ kiện
Không công bố tệp B thứ hai có cùng các lượt được cộng lại
Con trỏ được tiếp tục theo cơ chế phục hồi đã chọn
```

Nếu output B đã có mà metadata công bố chưa rõ, cần xác minh file/khóa/tổng và trạng thái commit theo cơ chế thực tế. Không coi timeout đồng nghĩa chưa công bố; cũng không coi một file bất kỳ tên B là bằng chứng đã hoàn tất.

Việc ghi tệp, commit manifest và lưu cursor cần cơ chế phù hợp nền tảng. `exist_ok=False` trong chương trình minh họa chỉ ngăn ghi đè thư mục cũ, không phải giao thức transaction cho toàn pipeline.

### 9.4. Không che thiết kế lỗi bằng DISTINCT ở báo cáo

Một truy vấn DISTINCT đúng trên năm cột có thể tạm bỏ các bản sao giống nhau. Nó chưa phát hiện cùng khóa khác tiền nếu cả hai được giữ, và vẫn phải đọc dữ liệu lặp.

Bảng báo cáo chính thức cần grain/khóa đã bảo vệ và tập tệp công bố có thẩm quyền. Nếu mỗi dashboard tự loại trùng theo quy tắc khác nhau, số liệu có thể lệch dù cùng đọc Parquet.

## 10. Dựng lại vào thư mục khác và so hai chiều

`lab/rebuilt` được tạo từ bộ nguồn gốc, độc lập về đường output với `lab/base`. Cần so từng cặp khóa và ba khoản tiền, không chỉ tổng 8290.

```python
import duckdb

con = duckdb.connect()
left_path = "lab/base/valid.parquet"
right_path = "lab/rebuilt/valid.parquet"

left_only = con.execute(
    """
    SELECT order_id, attempt, captured, refunded, fee
    FROM read_parquet(?)
    EXCEPT ALL
    SELECT order_id, attempt, captured, refunded, fee
    FROM read_parquet(?)
    """,
    [left_path, right_path],
).fetchall()

right_only = con.execute(
    """
    SELECT order_id, attempt, captured, refunded, fee
    FROM read_parquet(?)
    EXCEPT ALL
    SELECT order_id, attempt, captured, refunded, fee
    FROM read_parquet(?)
    """,
    [right_path, left_path],
).fetchall()

assert left_only == []
assert right_only == []
```

Hai chiều phát hiện thiếu lẫn thừa. `EXCEPT ALL` còn giữ ý nghĩa số lần xuất hiện thay vì tự gộp mọi dòng giống nhau; đồng thời vẫn kiểm tra khóa duy nhất riêng để diễn giải lỗi.

Có thể dùng cùng phép đối chiếu giữa `base` với `replay` và giữa `base` với phần hợp lệ của `invalid`. Mỗi lần đều chọn đúng hai output cần so, không đọc hợp các thư mục đó như một nguồn nghiệp vụ duy nhất.

Dựng lại bằng cùng code có thể lặp lại cùng một lỗi logic. Bằng chứng cần kết hợp các con số đã kiểm tra từ dữ kiện, ca lỗi có kỳ vọng và tập khóa nguồn/manifest, không chỉ hai lần chạy giống nhau.

## 11. Diễn tập mất lượt thứ hai của đơn 81

Ca `missing-81-2` bỏ đúng `(81, 2)` khỏi phần nhận trong bài. Các dòng còn lại đều có thể đúng kiểu, không âm và không có xung đột. Validator từng dòng vì vậy không phát hiện được một dòng **không bao giờ xuất hiện**.

### 11.1. Dùng tập khóa kiểm soát đã xác nhận

Trong bài thực hành, `lab/base` sau khi đã đối soát đóng vai trò bản kiểm soát chuẩn. Trong vận hành, tập kỳ vọng nên đến từ manifest/tập khóa nguồn đã được xác nhận trước sự cố; không dựng mẫu số từ chính output đang bị mất dòng.

```python
missing_keys = con.execute(
    """
    SELECT order_id, attempt
    FROM read_parquet(?)
    EXCEPT
    SELECT order_id, attempt
    FROM read_parquet(?)
    """,
    ["lab/base/valid.parquet", "lab/missing/valid.parquet"],
).fetchall()
assert missing_keys == [(81, 2)]
```

Trước phép so cần kiểm tra khóa của hai bên. `EXCEPT` ở đây phù hợp vì đang so tập khóa, không dùng nó để che bản sao trong dữ liệu tiền.

### 11.2. Vì sao số đơn vẫn là 100?

Đơn 81 vẫn có lượt `(81, 1)` với captured 0. Vì vậy `COUNT(DISTINCT order_id)` không giảm. Đơn đó không còn lượt captured dương nên số đơn thành công giảm một.

Lượt bị mất có thực nhận `100 - 0 - 1 = 99`. Bỏ nó làm:

```text
Lượt duy nhất: 110 → 109
Đơn: 100 → 100
Đơn thành công: 86 → 85
Captured: 8600 → 8500
Refunded: 200 → 200
Fee: 110 → 109
Thực nhận: 8290 → 8191
```

Không trừ 100 rồi quên phí 1 của lượt bị mất. Số 8191 phản ánh giảm cả captured lẫn fee theo công thức tình huống.

### 11.3. Sửa đúng khóa và đối chiếu lại

Tìm lại `(81, 2)` từ trang B/bản nguồn được phép, xác minh giá trị `(100, 0, 1)`, áp theo khóa không tạo trùng và công bố lại output phù hợp. Có thể dựng lại vào một thư mục thử mới để so hai chiều với bản kiểm soát.

Không thêm thủ công 99 vào tổng rồi giữ file chi tiết thiếu lượt. Cũng không nạp lại toàn B bằng append mà bỏ qua 29 lượt đã có.

Báo cáo sự cố nên ghi khóa mất, vị trí/nguồn, số đo trước/sau, nguyên nhân đã xác nhận, cách sửa và trạng thái đối chiếu. Không suy một nguyên nhân như lỗi API chỉ từ kết quả thiếu khóa; cần metadata tiếp nhận/công bố để xác nhận ranh giới gây mất.

## 12. Tự đối chiếu số liệu của tình huống

Các số dưới đây là kỳ vọng học tập theo đúng bộ dữ liệu, không cộng các ca độc lập vào nhau:

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8000 | 200 | 80 | 7720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Sau phát lại B đúng | 110 | 100 | 86 | 8600 | 200 | 110 | 8290 |
| Mất riêng `(81, 2)` | 109 | 100 | 85 | 8500 | 200 | 109 | 8191 |

Trong bảng, “đơn đã thu” dùng cùng định nghĩa đơn thành công: có ít nhất một lượt captured dương, kể cả đã hoàn. Dấu chấm phân cách hàng nghìn trong mô tả tình huống như `8.290` có nghĩa 8290 đơn vị tiền, không phải số thập phân 8,29.

Giải thích độc lập:

- A có 80 lượt thu 100: tổng 8000; hai lượt hoàn 100: tổng 200; 80 phí: net 7720.
- B có 30 lượt, sáu lượt thu 100: tổng 600; không hoàn; 30 phí: net 570.
- Cả bộ: 8000 + 600 - 200 - 110 = 8290.
- Phát lại B không tạo lượt mới, nên không thêm 600 thu hoặc 30 phí.
- Nếu append B lần hai không kiểm soát, có 140 dòng, thu 9200, hoàn 200, phí 140, thực nhận **8860**, cao hơn đúng 570.

Đếm đơn hoặc đơn thành công có thể vẫn giữ 100/86 khi B bị append lặp, nên chúng không thay phép kiểm tra lượt và tiền. Một vài chỉ số khớp không chứng minh toàn bộ báo cáo đúng.

### 12.1. Kỳ vọng báo cáo nguyên nhân

| Ca | Lần nhận | Lượt hợp lệ duy nhất | Gửi lại | Bị loại | Trạng thái chuẩn hóa |
|---|---:|---:|---:|---:|---|
| base | 110 | 110 | 0 | 0 | VALIDATED |
| replay-b | 140 | 110 | 30 | 0 | VALIDATED |
| invalid-row | 111 | 110 | 0 | 1 | PARTIAL |
| missing-81-2 | 109 | 109 | 0 | 0 | VALIDATED từng dòng, chưa đạt đối soát đầy đủ |

`VALIDATED` trong chương trình chỉ nói đã qua các kiểm tra được hiện thực, không phải “đủ mọi dữ liệu nguồn”. Ca missing cho thấy cần tập kỳ vọng ở ngoài validator từng dòng.

`reason_counts` đếm lần phát hiện mã lỗi. Một dòng có thể có nhiều mã, nên tổng reason_counts không bắt buộc bằng rejected_receipts. Phép bảo toàn lần nhận dùng ba nhóm chấp nhận duy nhất, gửi lại và bị loại, không dùng tổng mã lỗi.

## 13. Báo cáo nguyên nhân và bằng chứng cần nộp

Một báo cáo hữu ích nên có:

```text
context_id và contract version
Nguồn, page/batch identity, run/attempt identity
Phiên bản Python/PyArrow/DuckDB và cấu hình liên quan
Số lần nhận, unique attempts, duplicate receipts, rejected receipts
Các mã lỗi, field và vị trí nguồn được phép
Tập khóa và tổng captured/refunded/fee của các tệp công bố
Số đơn, số đơn đã thu và thực nhận
Kết quả đối chiếu hai chiều theo năm cột
Khóa mất/xung đột và trạng thái xử lý
Thời gian đo, phạm vi đo và số byte tương ứng
Giới hạn chưa kiểm chứng và điều kiện công bố
```

### 13.1. Sơ đồ nguồn đến đích

```mermaid
flowchart LR
    C[CSV 110 dòng] --> A[Trang A: 80]
    C --> B[Trang B: 30]
    A --> V[Kiểm tra kiểu, miền và khóa]
    B --> V
    B --> R[Phát lại B]
    R --> V
    V --> P[Arrow schema và Parquet hợp lệ]
    V --> Q[JSONL dòng sai và nguyên nhân]
    V --> D[JSONL lần gửi lại]
    P --> M[Danh sách tệp công bố và bảng kiểm soát]
    M --> K[DuckDB đọc đúng tệp công bố]
    K --> O[Đối soát tiền, khóa và báo cáo]
```

Danh sách công bố trong sơ đồ là ranh giới vận hành cần được hiện thực cho diễn tập dừng/khởi động lại. Nó không tự xuất hiện vì script đã ghi `report.json` của một lần chuẩn hóa.

### 13.2. Đo thời gian và dung lượng đúng phạm vi

Có thể dùng đồng hồ đơn điệu của Python như `time.perf_counter()` để đo một đoạn xử lý. Ghi rõ có tính đọc CSV, validator, ghi Parquet, đọc lại và đối soát không. Không trộn thời gian toàn pipeline với thời gian một truy vấn rồi so như cùng đại lượng.

Kích thước `Path(file).stat().st_size` cho biết byte của file, không tự là byte query thực đọc. Một lần query chỉ lấy order_id với filter captured có thể đọc metadata và những phần dữ liệu cần thiết theo engine; cache có thể thay đường I/O.

Báo cáo cần tách:

- Byte nguồn CSV được đọc trong bước chuẩn hóa.
- Byte Parquet được ghi/lưu.
- Những byte/query metrics mà engine thực sự cung cấp, cùng định nghĩa.
- Trạng thái cache, số lần chạy, phiên bản và môi trường.

Không thể suy tỷ lệ nén hay tốc độ từ bộ 110 dòng cho mọi nguồn sản xuất. Bộ nhỏ dùng để chứng minh ngữ nghĩa; đo hiệu năng cần dữ liệu/tải đại diện.

## 14. Đưa bước chuẩn hóa vào nền tảng dữ liệu

### 14.1. Chuẩn hóa sớm, giữ raw đủ để giải thích

Giữ dữ kiện đầu vào được phép cùng page/batch/run metadata giúp xử lý lại. Raw có thể giữ lần nhận B phát lại, trong khi fact hợp lệ chỉ giữ 110 lượt duy nhất. Hai lớp có grain khác nhau và cần tên phép đo khác.

Không ghi đè raw dòng sai thành dòng đúng để làm lịch sử trông sạch. Nếu nguồn phát hành hiệu chỉnh, cần hợp đồng phiên bản riêng; tình huống hiện tại chỉ yêu cầu báo cùng khóa khác giá trị, chưa cho phép chọn bản mới theo thứ tự nhận.

### 14.2. dbt và các chỉ tiêu dùng schema đã chuẩn hóa

Trên engine được hỗ trợ, các mô hình dbt có thể dùng bảng lượt đã định kiểu, kiểm tra khóa ghép, trường bắt buộc và phép đối soát. Không dùng NOT NULL của order_id làm bằng chứng một đơn chỉ có một lượt.

Nếu xây bảng một dòng mỗi đơn, định nghĩa success là bất kỳ captured dương, tiền là tổng mọi lượt trong phạm vi, gồm phí của lượt thất bại. Không chọn riêng attempt cao nhất để tính toàn bộ tiền nếu hợp đồng yêu cầu lịch sử mọi lượt.

### 14.3. Spark khi dữ liệu vượt phạm vi bộ nhớ

Quy tắc vẫn giữ nguyên khi chuyển sang Spark: schema rõ, lỗi có reason, khóa ghép và so ba khoản tiền. Việc phân tán xử lý không tự giải quyết conflict giữa các partition hoặc nhiều lô.

Không dùng `dropDuplicates` theo order_id vì sẽ mất lượt; không chọn tùy ý một dòng theo `(order_id, attempt)` khi tiền xung đột. Cần kiểm tra nhóm xung đột rồi áp chính sách công bố.

Nếu dùng Python để chuẩn hóa dữ liệu lớn hơn, có thể xử lý theo batch Arrow và duy trì bảng khóa có khả năng mở rộng; dictionary của ví dụ không phải một index bền vững cho sản xuất. Thiết kế lại phải giữ ngữ nghĩa giữa các batch, không chỉ giảm bộ nhớ.

### 14.4. Parquet không tự tạo transaction bảng

Parquet giữ schema và bố cục theo cột, nhưng nhiều file Parquet chưa tự có atomic commit của cả sản phẩm, snapshot, chống nhiều writer hoặc khóa nghiệp vụ.

Warehouse/lakehouse cần cơ chế bảng/công bố phù hợp. Nhiều engine đọc được file chưa chứng minh cùng hỗ trợ mọi kiểu, metadata, update/delete hoặc quyền.

### 14.5. Vùng lỗi cũng cần quyền và vòng đời

Bộ học tập chỉ có số tổng hợp, nhưng payload lỗi trong hệ thống thật có thể chứa thông tin hạn chế. Báo cáo nguyên nhân thường cần mã lỗi, trường, định danh đối chiếu và raw reference; không mặc định phải chép toàn bộ dữ liệu vào log chung.

Đặt owner, thời hạn và cách redrive. Xóa hàng lỗi quá hạn không có nghĩa nó đã được đưa vào báo cáo đúng. Backfill từ raw phải tôn trọng các quyết định vòng đời còn hiệu lực.

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn kiểu và quy tắc tiền

Nguồn bài dùng tiền nguyên. Một người chuyển toàn bộ sang float để parser dễ nhận, làm tròn về int64 rồi yêu cầu thực nhận từng lượt không âm.

Ba quyết định này có thể vi phạm hợp đồng thế nào? Dùng lượt `(81, 1, 0, 0, 1)` để giải thích.

### Bài 2: Dòng sai 101

Phân loại `101,1,100,120,1`. Các kiểm tra cú pháp/miền nào đạt, quan hệ nào sai? Nếu đổi refunded thành captured hoặc bỏ toàn dòng mà không báo, dữ liệu và độ đầy đủ bị hiểu nhầm ra sao?

### Bài 3: Gửi lại hay xung đột?

Hai dòng cùng `(82, 2)` và cùng captured/refunded/fee được nhận hai lần. Trong ca khác độc lập, cùng khóa đó có captured 100 và 101.

Cần xử lý hai ca thế nào? Vì sao DISTINCT theo cả năm cột hoặc lấy dòng cuối chưa thực hiện được hợp đồng báo xung đột?

### Bài 4: Lượt và đơn

Tính số lượt và số đơn của B. Những đơn nào tạo thêm sáu đơn thành công? Đơn 1/2 hoàn hết có còn thuộc số đơn đã thu của A không?

### Bài 5: Mất `(81, 2)`

Vì sao số đơn vẫn 100, số đơn đã thu giảm còn 85 và thực nhận giảm 99? Phép kiểm tra nào tìm được đúng khóa, trong khi một validator chỉ nhìn từng dòng không tìm được?

### Bài 6: Projection và bằng chứng đọc

Query chỉ trả order_id với điều kiện captured > 0. Cần quan sát những cột nào liên quan trong scan? Có thể lấy kích thước file nhân 1/5 để báo số byte đã đọc không? Cần ghi metric và trạng thái môi trường nào?

### Bài 7: Dừng sau công bố B

Tiến trình dừng trước lưu cursor nhưng B đã có trong danh sách công bố. Khi nhận lại B, chỉ có dictionary trong RAM từ lần chạy mới là rỗng.

Cần thêm bằng chứng bền vững và cơ chế ghi/công bố nào để không cộng B lần nữa? Vì sao script xử lý A/B/B trong một lần chạy chưa đủ chứng minh ranh giới sự cố này?

## 16. Gợi ý tự đối chiếu bài tập

**Bài 1:** Float/làm tròn có thể nhận dữ liệu không phải số nguyên hoặc mất độ chính xác ngoài ý muốn. Hợp đồng yêu cầu giữ nguyên đơn vị, không tự quy đổi. Lượt captured 0/refunded 0/fee 1 hợp lệ và có net -1, nên điều kiện net không âm là một quy tắc bịa thêm làm mất phí của lượt thất bại.

**Bài 2:** Năm trường là số nguyên, khóa dương, tiền không âm; refunded 120 lớn hơn captured 100 nên mã đúng là REFUND_EXCEEDS_CAPTURE. Không sửa tay thành 100. Cách ly có reason và giữ phần hợp lệ không đổi, đồng thời báo input có một dòng bị loại; bỏ im lặng sẽ che chất lượng/độ đầy đủ.

**Bài 3:** Cùng khóa/cùng ba khoản tiền là một lượt với một lần gửi lại, không tăng tổng. Cùng khóa khác tiền là conflict cần báo, không tự chọn giá trị 100 hay 101. DISTINCT toàn cột giữ cả hai dòng xung đột; last-row-wins dựa vào thứ tự nhận không có căn cứ trong hợp đồng này.

**Bài 4:** B có 30 lượt, 20 đơn 81–100. Lượt thứ hai của đơn 81–86 có captured 100, tạo sáu đơn đã thu. Đơn 1/2 vẫn có captured dương nên thuộc 80 đơn đã thu của A dù refunded bằng captured. Success không đồng nghĩa net dương hoặc chưa hoàn.

**Bài 5:** Lượt 1 của đơn 81 vẫn tồn tại, nên đơn chưa mất khỏi tập order_id. Lượt 2 là lượt duy nhất của đơn đó có captured dương và đóng góp net 99. Đối chiếu tập `(order_id, attempt)` kỳ vọng với output trả đúng `(81, 2)`; validator từng dòng không phát hiện một lượt không được nhận.

**Bài 6:** order_id là cột trả về, captured cần cho filter; cách engine đọc được xem trong kế hoạch và profiler thích hợp. File có metadata/encoding/nén/cache nên không suy byte bằng tỷ lệ số cột. Ghi metric thực, định nghĩa, phiên bản, cache và phạm vi thời gian đo; không ghi số chưa quan sát như benchmark.

**Bài 7:** Cần manifest/bảng công bố có danh tính B, file/version, khóa và tổng, cùng khả năng xác minh commit/effect đích khi retry. Reader chỉ dùng tệp đã công bố một lần theo hợp đồng, đường ghi chống trùng/xung đột. Dictionary mất sau tiến trình nên chỉ chứng minh nhận diện trong một lần chạy, không giữ trạng thái bền vững qua crash.

## 17. Ghi nhớ

PyArrow tạo bảng có kiểu và ghi Parquet từ dữ liệu đã được kiểm tra; nó không tự xác định grain, tính hợp lệ tiền hay dữ liệu nguồn đầy đủ. Giữ tiền nguyên theo đơn vị của bài, bảo vệ khóa `(order_id, attempt)`, tách lỗi có reason và phân biệt gửi lại với conflict.

Đối chiếu Python/DuckDB, so hai chiều theo khóa và ba khoản tiền, dùng tập kỳ vọng để tìm lượt mất. Kết hợp chuẩn hóa với công bố/checkpoint bền vững và vòng đời vùng lỗi để pipeline Python trở thành một bước có thể kiểm chứng trong warehouse hoặc lakehouse và quy trình DataOps.