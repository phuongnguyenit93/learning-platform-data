# Ghi Parquet theo lô với danh sách tệp, số dòng, tổng tiền và khóa kiểm soát

Một chương trình ghi được file Parquet chưa đủ để chứng minh pipeline đúng. File có thể thiếu một lượt thanh toán, một trang phát lại có thể bị ghi thêm lần nữa, hoặc một file tạm có thể bị truy vấn nhầm như dữ liệu đã hoàn tất. Cần một danh sách công bố có kiểm soát và các số liệu đối chiếu gắn với từng lô.

Trong pipeline kỹ thuật dữ liệu, bước ghi Parquet phải nối được bản ghi đầu vào với artifact đầu ra, kết quả kiểm tra và trạng thái công bố. Bài học dùng tình huống `doi-soat-thanh-toan` để xây dựng cơ chế đó bằng Python và PyArrow, rồi kiểm tra tập file được công bố bằng DuckDB.

Sau bài học, bạn có thể:

- Ghi mỗi lô hợp lệ thành Parquet với schema tường minh.
- Lập manifest chứa mã lô, danh sách file, số dòng, tập khóa và tổng tiền.
- Kiểm tra lại dữ liệu sau ghi thay vì chỉ dựa vào việc writer không báo lỗi.
- Phân biệt checksum file, dấu vân tay nội dung và đối soát từng khóa.
- Phục hồi khi tiến trình dừng sau công bố nhưng trước lưu con trỏ.
- So sánh hai lần dựng độc lập và tìm lượt bị thiếu.

## 1. Dữ kiện thanh toán và phạm vi kiểm soát

Dữ liệu là lịch sử thử thanh toán, có đúng năm cột integer:

```csv
order_id,attempt,captured,refunded,fee
```

Mã đơn và số lần thử phải dương. Các khoản tiền cùng đơn vị, không âm; `refunded` không vượt `captured` của cùng lượt. Khóa của một lượt là `(order_id, attempt)`. Hai hàng cùng khóa nhưng khác bất kỳ khoản tiền nào phải được báo để đối soát.

Tiền thực nhận là tổng `captured - refunded - fee`. Một đơn được tính là đã thu nếu có ít nhất một lượt `captured > 0`, kể cả đơn đã hoàn tiền. Không dùng thực nhận dương làm điều kiện thay thế.

Nguồn chuẩn `12-payments.csv` có thể được mô tả đầy đủ theo nhóm:

| Đơn | Lượt | Thu | Hoàn | Phí |
|---|---|---:|---:|---:|
| 1–2 | 1 | 100 | 100 | 1 |
| 3–80 | 1 | 100 | 0 | 1 |
| 81–86 | 1 | 0 | 0 | 1 |
| 81–86 | 2 | 100 | 0 | 1 |
| 87–90 | 1 và 2, mỗi lượt cùng giá trị | 0 | 0 | 1 |
| 91–100 | 1 | 0 | 0 | 1 |

Thứ tự file là đơn 1–80 trước, tiếp theo đơn 81–90 với lượt 1 rồi lượt 2 của từng đơn, cuối cùng đơn 91–100. Trang A gồm 80 bản ghi dữ liệu đầu; trang B gồm 30 bản ghi còn lại. Header không tính vào số dòng dữ liệu. Thứ tự này chỉ dùng để chia trang.

Nguồn mẫu trong học liệu được nêu tại `temp-module/data-analyst-checks/data/12-payments.csv`. Khi chuẩn bị thực hành, đặt file đầu vào tương ứng tại `12-payments.csv`.

Các giá trị kiểm soát bắt buộc:

| Phạm vi | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Dấu chấm trong bảng là dấu phân cách hàng nghìn. Giá trị integer dùng trong mã lần lượt là `8000`, `8600`, `8290` và các giá trị tương ứng.

Lượt `81,1,0,0,1` hợp lệ dù thực nhận bằng `-1`. Phí của một lượt chưa thu được tiền vẫn phải được giữ. Không thêm điều kiện `fee <= captured` hoặc `net >= 0`.

## 2. Ba đối tượng phải được tách biệt

### Lô dữ liệu logic

Lô xác định tập đầu vào có ý nghĩa ổn định. Trong fixture này, dùng lô A và B trong cùng một snapshot nguồn. Khi B được phát lại với cùng nội dung, nó vẫn là lô B, không phải một lô nghiệp vụ mới.

Trong triển khai thực tế, mã lô phải gắn với nguồn, snapshot hoặc phạm vi trích xuất đủ rõ. Một mã trang như `B` tự nó không duy nhất giữa các ngày, nguồn hoặc lần xuất dữ liệu.

### File vật lý

Một lô có thể tạo một hoặc nhiều file Parquet. Tên file vật lý có thể chứa mã duy nhất của lần ghi để tránh va chạm. Không lấy việc có tên file mới làm bằng chứng có dữ liệu nghiệp vụ mới.

Bài minh họa ghi một file cho mỗi lô A/B. Khi mở rộng, vẫn phải giữ quan hệ một lô → danh sách file, thay vì ngầm giả định một–một ở mọi nơi.

### Manifest công bố

Manifest xác định tập artifact được phép dùng trong báo cáo tại một phiên bản công bố. Nó không đơn thuần là danh sách mọi file có đuôi `.parquet` trong thư mục.

```text
Trang nguồn
   → kiểm tra hợp đồng và khóa
   → ghi staging
   → đọc lại, đối soát
   → hoàn thiện file vật lý
   → cập nhật manifest công bố
   → lưu con trỏ nguồn
```

Một file đã ghi xong nhưng chưa có trong manifest vẫn chưa thuộc tập dữ liệu được công bố. Ngược lại, manifest trỏ tới file thiếu hoặc hỏng là lỗi toàn vẹn cần dừng và điều tra.

## 3. Manifest cần chứa gì?

Một mục công bố cho lô nên có:

| Trường | Mục đích |
|---|---|
| `batch_id` | Nhận diện lô logic qua retry |
| `input_digest` | Phát hiện cùng mã lô nhưng nội dung khác |
| `files` | Những file cụ thể thuộc lô |
| `row_count` | Số lượt đã được ghi và kiểm tra |
| `keys` | Tập khóa `(order_id, attempt)` |
| `totals` | Tổng riêng `captured`, `refunded`, `fee` và thực nhận dẫn xuất |
| `control_rows` hoặc tham chiếu bảng kiểm soát | Giá trị từng khóa để tìm sai lệch chi tiết |
| `schema_version` | Hợp đồng kiểu và ý nghĩa dùng khi ghi |
| Thông tin artifact | Đường dẫn, số byte, checksum và phạm vi checksum |

Trong ví dụ nhỏ 110 dòng, manifest giữ cả `keys` và `control_rows` để dễ quan sát. Với dữ liệu lớn, không nhét hàng triệu khóa vào một JSON: dùng bảng kiểm soát hoặc artifact chỉ mục riêng, còn manifest giữ tham chiếu và các thống kê cần thiết.

Số dòng và tổng tiền phải được tính từ đầu vào hợp lệ, sau đó đối chiếu với dữ liệu đọc lại từ Parquet. Nếu chỉ tính mọi thống kê từ chính output đã bị thiếu hàng, các con số có thể nhất quán với nhau nhưng cùng sai so với nguồn.

### Ba kiểu đối chiếu không thay thế nhau

- **Checksum file** kiểm tra đúng chuỗi byte của artifact. Nó có thể thay đổi khi viết lại với codec, metadata hoặc cấu hình khác.
- **Dấu vân tay nội dung logic** tính trên các hàng đã chuẩn hóa theo hợp đồng, giúp phát hiện đổi nội dung mà không phụ thuộc tên file.
- **Đối chiếu khóa và giá trị** chỉ ra hàng mất, hàng thừa hoặc khoản tiền sai, giúp điều tra thay vì chỉ biết hai hash khác nhau.

Ngay cả tổng thực nhận bằng nhau cũng chưa chứng minh từng khoản tiền đúng. Ví dụ thay đổi thu và phí cùng một lượng có thể giữ nguyên hiệu số. Vì thế cần giữ ba tổng tiền riêng và kiểm tra từng khóa khi dựng lại hoặc điều tra.

## 4. Giao thức ghi và công bố cho ví dụ cục bộ

Ví dụ dùng các giả định rõ ràng:

- Chỉ một tiến trình ghi vào một thư mục output tại một thời điểm.
- File staging, file cuối và manifest nằm trên cùng filesystem cục bộ có semantics thay thế tên file phù hợp.
- Hai trang trong snapshot nguồn bất biến.
- Mỗi trang có khóa duy nhất và A/B không chồng khóa.
- Reader báo cáo chỉ đọc danh sách file trong manifest.
- Thử nghiệm dừng tiến trình; chưa tuyên bố chịu được mọi trường hợp mất điện hoặc hỏng thiết bị.

Quy trình công bố một lô:

1. Kiểm tra kiểu, miền giá trị và khóa trong lô.
2. Đọc manifest hiện tại và đối chiếu snapshot nguồn.
3. Nếu mã lô đã công bố, kiểm tra nội dung giống nhau và artifact còn nguyên vẹn, rồi trả về trạng thái không ghi thêm.
4. Kiểm tra khóa không chồng với các lô khác đã công bố.
5. Ghi Parquet vào staging, đóng writer, đọc lại toàn bộ file và đối soát.
6. Chuyển file sang tên cuối duy nhất.
7. Ghi manifest mới vào file tạm rồi thay manifest hiện tại.
8. Sau khi công bố thành công, mới tiến con trỏ nguồn.

Tài liệu Python mô tả `os.replace` thay tên đích và có thể thất bại nếu hai đường dẫn nằm trên filesystem khác nhau. Tính nguyên tử của thao tác thay tên không biến chuỗi nhiều thao tác thành một giao dịch phân tán, và không tự bảo đảm độ bền trước mọi sự cố lưu trữ. [Python: os.replace](https://docs.python.org/3/library/os.html#os.replace)

Với object storage hoặc nhiều writer, cần thiết kế bằng version/conditional write, khóa hay transaction/catalog phù hợp. Không sao chép thao tác rename cục bộ sang mọi dịch vụ lưu trữ và coi semantics giống nhau.

## 5. Mã nền: schema, validation và thống kê

Các khối mã ở phần 5–7 có thể ghép theo thứ tự vào `payments_publish_demo.py`. Chúng tạo một ví dụ tự chứa cho fixture nhỏ. Việc giữ toàn bộ 110 dòng và bảng kiểm soát trong bộ nhớ là lựa chọn phục vụ thực hành; hệ thống lớn cần đọc theo dòng/batch và quản lý trạng thái trên đĩa.

```python
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq


FIELDS = ("order_id", "attempt", "captured", "refunded", "fee")
SCHEMA_VERSION = "payments-int/v1"
SCHEMA = pa.schema([
    pa.field(name, pa.int64(), nullable=False)
    for name in FIELDS
])
INTEGER_TEXT = re.compile(r"[+-]?[0-9]+")
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1


def canonical_rows(rows):
    result = []
    known = {}
    for item in rows:
        row = tuple(item)
        if len(row) != 5:
            raise ValueError("COLUMN_COUNT")
        if any(type(value) is not int for value in row):
            raise ValueError("INTEGER_REQUIRED")
        if any(not INT64_MIN <= value <= INT64_MAX for value in row):
            raise ValueError("OUT_OF_RANGE_INT64")

        order_id, attempt, captured, refunded, fee = row
        if order_id <= 0 or attempt <= 0:
            raise ValueError("NON_POSITIVE_KEY")
        if min(captured, refunded, fee) < 0:
            raise ValueError("NEGATIVE_MONEY")
        if refunded > captured:
            raise ValueError("REFUND_EXCEEDS_CAPTURED")

        key = row[:2]
        if key in known:
            if known[key] != row[2:]:
                raise ValueError(f"KEY_CONFLICT_IN_BATCH: {key}")
            raise ValueError(f"DUPLICATE_KEY_IN_BATCH: {key}")
        known[key] = row[2:]
        result.append(row)

    return sorted(result, key=lambda row: row[:2])


def load_csv(path):
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError("HEADER_MISMATCH")
        for record_no, cells in enumerate(reader, start=1):
            if len(cells) != 5:
                raise ValueError(f"COLUMN_COUNT: record={record_no}")
            if any(INTEGER_TEXT.fullmatch(cell) is None for cell in cells):
                raise ValueError(f"INVALID_INTEGER: record={record_no}")
            rows.append(tuple(int(cell, 10) for cell in cells))

    # Validation toàn nguồn, nhưng giữ thứ tự gốc để chia A/B.
    canonical_rows(rows)
    return rows


def logical_digest(rows):
    normalized = canonical_rows(rows)
    payload = json.dumps(
        normalized, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def summarize(rows):
    return {
        "captured": sum(row[2] for row in rows),
        "refunded": sum(row[3] for row in rows),
        "fee": sum(row[4] for row in rows),
        "net": sum(row[2] - row[3] - row[4] for row in rows),
    }


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    with temporary.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def load_manifest(root, source_digest):
    path = root / "manifest.json"
    if not path.exists():
        return {
            "manifest_version": 1,
            "schema_version": SCHEMA_VERSION,
            "source_digest": source_digest,
            "batches": [],
        }

    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest["manifest_version"] != 1:
        raise ValueError("UNSUPPORTED_MANIFEST_VERSION")
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise ValueError("SCHEMA_VERSION_CHANGED")
    if manifest["source_digest"] != source_digest:
        raise ValueError("SOURCE_SNAPSHOT_CHANGED")
    return manifest


def read_parquet_rows(path):
    table = pq.read_table(path)
    if not table.schema.equals(SCHEMA, check_metadata=False):
        raise ValueError(f"PARQUET_SCHEMA_MISMATCH: {path}")
    if any(column.null_count for column in table.itercolumns()):
        raise ValueError(f"PARQUET_NULL: {path}")
    table.validate(full=True)
    return canonical_rows(
        tuple(record[name] for name in FIELDS)
        for record in table.to_pylist()
    )


def verify_entry(root, entry):
    actual = []
    for artifact in entry["files"]:
        path = root / artifact["path"]
        if path.stat().st_size != artifact["bytes"]:
            raise ValueError(f"FILE_SIZE_MISMATCH: {path}")
        if file_sha256(path) != artifact["sha256"]:
            raise ValueError(f"FILE_CHECKSUM_MISMATCH: {path}")
        file_rows = read_parquet_rows(path)
        if len(file_rows) != artifact["row_count"]:
            raise ValueError(f"FILE_ROW_COUNT_MISMATCH: {path}")
        actual.extend(file_rows)

    actual = canonical_rows(actual)
    if len(actual) != entry["row_count"]:
        raise ValueError("BATCH_ROW_COUNT_MISMATCH")
    if [list(row[:2]) for row in actual] != entry["keys"]:
        raise ValueError("KEY_SET_MISMATCH")
    if actual != canonical_rows(entry["control_rows"]):
        raise ValueError("CONTROL_VALUE_MISMATCH")
    if summarize(actual) != entry["totals"]:
        raise ValueError("MONEY_TOTAL_MISMATCH")
    if logical_digest(actual) != entry["input_digest"]:
        raise ValueError("LOGICAL_DIGEST_MISMATCH")
    return actual
```

Schema chọn integer 64 bit làm biểu diễn đích. Đây là giới hạn kỹ thuật được khai báo cho ví dụ, không phải giả định rằng mọi khoản tiền của mọi hệ thống đều có cùng miền giá trị. Không có bước chuyển qua float.

`canonical_rows` sắp xếp theo khóa chỉ để so sánh và tính dấu vân tay logic. Việc chia trang A/B xảy ra trước trên thứ tự CSV gốc. Với fixture này, trùng khóa trong một lô bị từ chối; phát lại nguyên lô B được xử lý ở cấp danh tính lô tại phần tiếp theo.

PyArrow có API ghi Table thành Parquet và đọc trở lại. Các cấu hình như codec và kích thước row group cần được chọn có chủ đích; chúng không phải cơ chế chống ghi lặp dữ liệu. [PyArrow: write_table](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.write_table.html), [PyArrow: read_table](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.read_table.html)

## 6. Hàm công bố lô và kiểm soát phát lại

Nối khối sau vào cùng file chương trình:

```python
def publish_batch(root, batch_id, rows, source_digest):
    normalized = canonical_rows(rows)
    if not normalized:
        raise ValueError("EMPTY_BATCH")
    if re.fullmatch(r"[A-Za-z0-9_-]+", batch_id) is None:
        raise ValueError("INVALID_BATCH_ID")

    input_digest = logical_digest(normalized)
    manifest = load_manifest(root, source_digest)

    # Kiểm tra các artifact đã công bố trước khi dựa vào chúng.
    published = {}
    ids = set()
    for entry in manifest["batches"]:
        if entry["batch_id"] in ids:
            raise ValueError("DUPLICATE_BATCH_ID_IN_MANIFEST")
        ids.add(entry["batch_id"])
        for row in verify_entry(root, entry):
            if row[:2] in published:
                raise ValueError("DUPLICATE_PUBLISHED_KEY")
            published[row[:2]] = row[2:]

    matching = [
        entry for entry in manifest["batches"]
        if entry["batch_id"] == batch_id
    ]
    if matching:
        if matching[0]["input_digest"] != input_digest:
            raise ValueError(f"BATCH_ID_CONTENT_CONFLICT: {batch_id}")
        return "ALREADY_COMMITTED"

    for row in normalized:
        key = row[:2]
        if key in published:
            if published[key] != row[2:]:
                raise ValueError(f"KEY_CONFLICT_WITH_PUBLISHED: {key}")
            raise ValueError(
                f"KEY_ALREADY_PUBLISHED_UNDER_OTHER_BATCH: {key}"
            )

    (root / "staging").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(parents=True, exist_ok=True)

    token = uuid4().hex
    temporary = root / "staging" / f"{batch_id}-{token}.partial"
    relative = Path("data") / f"{batch_id}-{token}.parquet"
    final = root / relative

    table = pa.Table.from_pylist(
        [dict(zip(FIELDS, row)) for row in normalized],
        schema=SCHEMA,
    )
    if any(column.null_count for column in table.itercolumns()):
        raise ValueError("NULL_BEFORE_WRITE")
    table.validate(full=True)

    pq.write_table(
        table,
        temporary,
        compression="snappy",
        row_group_size=1024,
    )

    actual = read_parquet_rows(temporary)
    if actual != normalized:
        raise ValueError("PARQUET_READBACK_VALUE_MISMATCH")
    if summarize(actual) != summarize(normalized):
        raise ValueError("PARQUET_READBACK_TOTAL_MISMATCH")

    # File cuối có tên riêng, không thay nội dung file đã công bố.
    os.replace(temporary, final)

    entry = {
        "batch_id": batch_id,
        "input_digest": input_digest,
        "row_count": len(actual),
        "keys": [list(row[:2]) for row in actual],
        "control_rows": [list(row) for row in normalized],
        "totals": summarize(actual),
        "files": [{
            "path": relative.as_posix(),
            "row_count": len(actual),
            "bytes": final.stat().st_size,
            "sha256": file_sha256(final),
        }],
    }

    manifest["batches"].append(entry)
    atomic_json(root / "manifest.json", manifest)
    return "COMMITTED"


def read_published(root, source_digest):
    manifest = load_manifest(root, source_digest)
    rows = []
    for entry in manifest["batches"]:
        rows.extend(verify_entry(root, entry))
    return canonical_rows(rows)
```

Có hai lớp chống ghi lặp trong ví dụ:

- Cùng `batch_id` và cùng nội dung: kiểm tra artifact, trả `ALREADY_COMMITTED`, không tạo file mới.
- Khác `batch_id` nhưng chồng khóa đã công bố: từ chối để tránh công bố hai lần cùng lượt.

Lựa chọn từ chối chồng khóa phù hợp với hai trang không chồng nhau của fixture. Một nguồn có trang chồng một phần cần thiết kế xử lý khóa mới/khóa lặp có transaction phù hợp; không lấy đoạn mã này làm lời giải tổng quát cho mọi API phân trang.

Nếu cùng mã B nhưng khoản tiền thay đổi, hàm báo xung đột thay vì giả định đó là phát lại an toàn. Nếu một file đã công bố biến mất hoặc bị sửa, hàm cũng không bỏ qua chỉ vì mã lô còn trong manifest.

### Trường hợp file mồ côi

Nếu tiến trình dừng sau chuyển file sang tên cuối nhưng trước thay manifest, file đó tồn tại mà chưa được công bố. Chạy lại có thể tạo một file vật lý khác; báo cáo vẫn đúng nếu chỉ dùng manifest.

Cần có quy trình kiểm kê file không được tham chiếu để xử lý về sau. Không tự xóa mọi file “chưa thấy trong manifest hiện tại” khi còn writer đang hoạt động hoặc còn snapshot/độc giả khác sử dụng; chính sách thu gom phải xét vòng đời và tham chiếu hợp lệ.

Ví dụ chỉ kiểm tra dừng tiến trình và tính đúng của tập công bố. `flush`, `fsync` file JSON và thay tên không thay thế một thiết kế độ bền đầy đủ cho mọi filesystem, thiết bị hay sự cố mất điện.

## 7. Trình chạy cho phát lại và dừng trước checkpoint

Nối phần cuối vào `payments_publish_demo.py`:

```python
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--scenario",
        choices=("replay", "crash", "resume"),
        default="replay",
    )
    args = parser.parse_args()

    started = perf_counter()
    rows = load_csv(args.csv_path)
    if len(rows) != 110:
        raise ValueError("FIXTURE_EXPECTED_110_ROWS")

    source_digest = logical_digest(rows)
    pages = {"A": rows[:80], "B": rows[80:]}
    root = args.out
    root.mkdir(parents=True, exist_ok=True)

    if args.scenario == "replay":
        # Kịch bản độc lập: nguồn trả A, B, rồi B.
        for batch_id in ("A", "B", "B"):
            outcome = publish_batch(
                root, batch_id, pages[batch_id], source_digest
            )
            print(batch_id, outcome)
    else:
        # Kịch bản sự cố độc lập: A, B; con trỏ cũ làm B được trả lại.
        cursor_path = root / "cursor.json"
        if cursor_path.exists():
            cursor = json.loads(cursor_path.read_text(encoding="utf-8"))
            if cursor["source_digest"] != source_digest:
                raise ValueError("CURSOR_SOURCE_CHANGED")
            index = cursor["next_page"]
        else:
            index = 0

        if type(index) is not int or not 0 <= index <= 2:
            raise ValueError("INVALID_CURSOR")

        ordered_ids = ("A", "B")
        while index < len(ordered_ids):
            batch_id = ordered_ids[index]
            outcome = publish_batch(
                root, batch_id, pages[batch_id], source_digest
            )
            print(batch_id, outcome)

            if args.scenario == "crash" and batch_id == "B":
                print("SIMULATED_STOP_AFTER_B_BEFORE_CURSOR")
                return 75

            index += 1
            atomic_json(cursor_path, {
                "source_digest": source_digest,
                "next_page": index,
            })

    actual = read_published(root, source_digest)
    manifest = load_manifest(root, source_digest)
    report = {
        "unique_attempts": len(actual),
        "orders": len({row[0] for row in actual}),
        "successful_orders": len({
            row[0] for row in actual if row[2] > 0
        }),
        **summarize(actual),
        "published_files": sum(
            len(entry["files"]) for entry in manifest["batches"]
        ),
        "published_parquet_bytes": sum(
            artifact["bytes"]
            for entry in manifest["batches"]
            for artifact in entry["files"]
        ),
        "source_csv_bytes": args.csv_path.stat().st_size,
        "elapsed_seconds": perf_counter() - started,
    }
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Các kịch bản dùng thư mục khác nhau để giữ bằng chứng độc lập.

### Nguồn trả A, B, B

```bash
python payments_publish_demo.py 12-payments.csv --out run-a --scenario replay
```

Lần chạy đầu vào thư mục mới có các trạng thái kỳ vọng:

```text
A COMMITTED
B COMMITTED
B ALREADY_COMMITTED
```

Manifest cuối chứa hai lô và hai file được công bố, không phải ba. Báo cáo có 110 lượt, 100 đơn, 86 đơn đã thu; thu 8.600, hoàn 200, phí 110, thực nhận 8.290.

### Dừng sau công bố B nhưng trước con trỏ

```bash
python payments_publish_demo.py 12-payments.csv --out run-crash --scenario crash
python payments_publish_demo.py 12-payments.csv --out run-crash --scenario resume
```

Lệnh đầu trả mã 75 có chủ đích tại điểm mô phỏng sự cố. Manifest đã có A và B, nhưng `cursor.json` vẫn có `next_page=1`, nghĩa là lần sau cần lấy B. Không chạy lại chế độ `crash` để tiếp tục; dùng `resume`.

Khi tiếp tục, B được trả lại, publisher tìm thấy B với cùng nội dung và kiểm tra các file đã công bố. Nó không ghi thêm file, sau đó mới lưu `next_page=2`. Báo cáo hợp lệ vẫn giữ nguyên.

Đây là mô phỏng khoảng lỗi sau công bố/trước checkpoint bằng dừng chương trình có chủ đích. Muốn đánh giá khả năng chịu kill đột ngột hoặc mất điện phải bổ sung thí nghiệm và bảo đảm lưu trữ tương ứng.

Hai kịch bản trên không cộng dồn lượt truyền vào. Kịch bản replay có A, B, B. Kịch bản sự cố riêng có A, B trước dừng và B sau tiếp tục. Cả hai đều công bố cùng 110 lượt.

### Vì sao thứ tự công bố trước, checkpoint sau?

Nếu lưu con trỏ qua B trước khi B được công bố, tiến trình dừng có thể làm bỏ qua B khi khởi động lại. Nếu công bố trước và con trỏ sau, có thể nhận lại B; publisher phải xử lý lần nhận lại an toàn.

Thiết kế này chọn khả năng phát lại và kiểm soát ghi lặp thay cho rủi ro tiến con trỏ qua dữ liệu chưa công bố. Trong hệ thống lớn, quy tắc cần gắn với transaction hoặc commit protocol của nguồn/đích cụ thể.

## 8. Dùng DuckDB đọc đúng tập công bố

Không truy vấn bằng glob toàn thư mục `data/*.parquet` khi thư mục có thể chứa file không được manifest tham chiếu. Đọc manifest một lần để chốt danh sách, rồi đưa danh sách file cụ thể cho DuckDB.

Ví dụ kiểm tra output `run-a`:

```python
import json
from pathlib import Path

import duckdb


root = Path("run-a")
manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
files = [
    str(root / artifact["path"])
    for entry in manifest["batches"]
    for artifact in entry["files"]
]
if not files:
    raise ValueError("NO_PUBLISHED_FILES")

con = duckdb.connect()
con.read_parquet(files).create_view("payments")

print(con.sql("""
    SELECT
        COUNT(*) AS attempts,
        COUNT(DISTINCT order_id) AS orders,
        COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END)
            AS successful_orders,
        SUM(captured) AS captured,
        SUM(refunded) AS refunded,
        SUM(fee) AS fee,
        SUM(captured - refunded - fee) AS net
    FROM payments
""").fetchall())

print(con.sql("""
    SELECT order_id, attempt, COUNT(*) AS occurrences
    FROM payments
    GROUP BY order_id, attempt
    HAVING COUNT(*) <> 1
""").fetchall())

print(con.sql("""
    EXPLAIN
    SELECT order_id
    FROM payments
    WHERE captured > 0
""").fetchall())
```

Truy vấn tổng hợp phải khớp các giá trị A+B. Truy vấn kiểm tra khóa không được trả hàng nào. Việc đếm `COUNT(*)` mà không kiểm tra khóa có thể bỏ sót tình trạng vừa mất một hàng vừa nhân đôi một hàng khác.

DuckDB hỗ trợ đọc danh sách file Parquet và có tối ưu chiếu cột/lọc cho Parquet. Khi xem kế hoạch, tìm các cột cần thiết và điều kiện lọc được đưa xuống scan; bộ lọc `captured > 0` vẫn cần cột `captured` dù output chỉ có `order_id`. Không suy từ kế hoạch rằng mọi byte vật lý đọc được đều bằng kích thước cột output. [DuckDB: Reading and Writing Parquet Files](https://duckdb.org/docs/2.0/data/parquet/overview)

Với dataset lớn, có thể đối chiếu thống kê theo batch hoặc partition trước khi đi sâu vào khóa. Tuy nhiên, khi xuất hiện chênh lệch, cần đọc dữ liệu chi tiết để tìm nguyên nhân; min/max hoặc tổng cộng không thay thế kiểm tra từng lượt.

## 9. Dựng lại độc lập và so sánh hai chiều

Tạo một output mới từ cùng đầu vào:

```bash
python payments_publish_demo.py 12-payments.csv --out run-b --scenario replay
```

Không dùng lại `run-a` cho lần dựng độc lập, vì khi đó publisher có thể chỉ nhận ra lô đã công bố và không thực sự ghi lại dữ liệu.

Tên file và checksum byte có thể khác giữa hai lần dựng. Điều cần chứng minh là tập giao dịch cùng các giá trị theo hợp đồng tương đương, không phải mọi byte Parquet phải giống hệt.

Có thể kiểm tra bằng Python:

```python
from pathlib import Path

from payments_publish_demo import (
    canonical_rows,
    load_csv,
    logical_digest,
    read_published,
)


def differences(left_rows, right_rows):
    left = {row[:2]: row[2:] for row in canonical_rows(left_rows)}
    right = {row[:2]: row[2:] for row in canonical_rows(right_rows)}

    missing_on_right = sorted(left.keys() - right.keys())
    extra_on_right = sorted(right.keys() - left.keys())
    changed = [
        {
            "key": key,
            "left_money": left[key],
            "right_money": right[key],
        }
        for key in sorted(left.keys() & right.keys())
        if left[key] != right[key]
    ]
    return {
        "missing_on_right": missing_on_right,
        "extra_on_right": extra_on_right,
        "changed": changed,
    }


expected = canonical_rows(load_csv(Path("12-payments.csv")))
source_digest = logical_digest(expected)
left = read_published(Path("run-a"), source_digest)
right = read_published(Path("run-b"), source_digest)

reports = {
    "source_to_run_a": differences(expected, left),
    "source_to_run_b": differences(expected, right),
    "run_a_to_run_b": differences(left, right),
}
for name, report in reports.items():
    print(name, report)
    if any(report.values()):
        raise AssertionError(f"RECONCILIATION_FAILED: {name}")
```

Kết quả đạt là cả ba loại chênh lệch đều rỗng. Đối chiếu với nguồn chuẩn giúp tránh tình huống hai lần dựng cùng mắc một lỗi nhưng vẫn giống nhau.

Kiểm tra tính duy nhất trước khi chuyển sang dictionary là điều kiện quan trọng. Nếu cứ tạo dictionary trực tiếp từ dữ liệu có khóa lặp, một hàng sẽ ghi đè hàng khác và che giấu sai lệch. Hàm `canonical_rows` trong ví dụ từ chối tình huống đó.

Nếu dùng SQL, so sánh đầy đủ năm cột ở hai chiều. Sau khi tạo hai view `left_payments` và `right_payments` từ hai danh sách công bố, có thể dùng:

```sql
SELECT order_id, attempt, captured, refunded, fee
FROM left_payments
EXCEPT ALL
SELECT order_id, attempt, captured, refunded, fee
FROM right_payments;

SELECT order_id, attempt, captured, refunded, fee
FROM right_payments
EXCEPT ALL
SELECT order_id, attempt, captured, refunded, fee
FROM left_payments;
```

Cả hai kết quả phải rỗng. Dùng đối chiếu ở hai chiều để không bỏ sót hàng thừa. Với nghiệp vụ mỗi khóa chỉ có một lượt, vẫn kiểm tra trùng khóa riêng; phép so đa tập không thay thế quy tắc khóa.

## 10. Diễn tập thiếu lượt thứ hai của đơn 81

Thực hiện diễn tập trên một nhánh thử riêng, giữ nguyên nguồn và output hợp lệ. Loại riêng khóa:

```text
(order_id, attempt) = (81, 2)
captured = 100
refunded = 0
fee = 1
```

Báo cáo sai lệch kỳ vọng:

| Chỉ số | Chuẩn | Nhánh thiếu lượt | Chênh lệch |
|---|---:|---:|---:|
| Lượt duy nhất | 110 | 109 | -1 |
| Đơn | 100 | 100 | 0 |
| Đơn đã thu | 86 | 85 | -1 |
| Thu | 8.600 | 8.500 | -100 |
| Hoàn | 200 | 200 | 0 |
| Phí | 110 | 109 | -1 |
| Thực nhận | 8.290 | 8.191 | -99 |

Số đơn không giảm vì đơn 81 vẫn còn lượt 1. Tuy nhiên, lượt 1 có `captured=0`, nên sau khi mất lượt 2, đơn này không còn được tính là đã thu.

Lượt mất đóng góp thực nhận `100 - 0 - 1 = 99`. Vì vậy `8290 - 99 = 8191`, không phải giảm 100. Đây là lý do cần giữ riêng các khoản thu, hoàn và phí thay vì chỉ lưu một cột thực nhận.

Tìm khóa mất bằng:

```text
Khóa thiếu = tập khóa kiểm soát - tập khóa quan sát
Khóa thừa = tập khóa quan sát - tập khóa kiểm soát
```

Sau đó, với các khóa chung, so từng giá trị `captured`, `refunded`, `fee`. Một khóa không mất vẫn có thể mang khoản tiền sai.

Publisher ở bài đã đọc lại và đối chiếu trước công bố, nên nếu writer làm mất hàng trước bước kiểm tra, lô phải bị chặn. Diễn tập có thể mô phỏng dữ liệu output lỗi trong thư mục thử riêng hoặc sự cố làm thay đổi artifact sau công bố.

Nếu checksum đã báo file thay đổi, đó là bằng chứng lỗi toàn vẹn đầu tiên. Để chẩn đoán sâu hơn, đọc nhánh thử và so với bảng kiểm soát độc lập để tìm khóa mất; không cập nhật checksum hoặc số dòng kỳ vọng chỉ để làm cảnh báo biến mất.

Sau sửa, phải khôi phục cả khóa và ba khoản tiền, rồi chạy lại kiểm tra tính duy nhất, đối chiếu hai chiều và báo cáo tổng. Chỉ thấy thực nhận trở về 8.290 chưa đủ nếu sửa nhầm một hàng khác để bù số tiền.

## 11. Thử riêng dòng sai và giữ nguyên kết quả đã công bố

Dòng sai bắt buộc trong tình huống là:

```csv
101,1,100,120,1
```

Nó có đủ năm integer và không có khoản tiền âm, nhưng vi phạm `refunded <= captured`. Phải trả lý do `REFUND_EXCEEDS_CAPTURED`.

Có thể thử riêng qua API publisher, sau khi đã có output chuẩn:

```python
from pathlib import Path

from payments_publish_demo import load_csv, logical_digest, publish_batch


root = Path("run-a")
source_digest = logical_digest(load_csv(Path("12-payments.csv")))
manifest_path = root / "manifest.json"
before = manifest_path.read_bytes()

try:
    publish_batch(
        root,
        "INVALID",
        [(101, 1, 100, 120, 1)],
        source_digest,
    )
except ValueError as exc:
    assert str(exc) == "REFUND_EXCEEDS_CAPTURED"
    print("REJECTED:", exc)
else:
    raise AssertionError("INVALID_ROW_WAS_ACCEPTED")

assert manifest_path.read_bytes() == before
```

Validation xảy ra trước bước ghi staging và công bố của lô sai. Manifest chuẩn không đổi, danh sách file công bố không đổi và kết quả hợp lệ vẫn có 110 lượt, thực nhận 8.290.

Không sửa `refunded=120` thành 100, không tự bỏ phí và không gộp dòng sai vào dữ liệu chuẩn rồi thay kỳ vọng. Đây là một ca thử độc lập để chứng minh lý do loại và việc không làm thay đổi kết quả hợp lệ.

Trong vận hành, cần ghi thông tin nguồn, khóa hoặc locator và mã lỗi vào kênh cách ly/đối soát phù hợp. Việc chỉ in ra màn hình là cách quan sát trong bài thực hành, chưa phải cơ chế lưu dấu vết lâu dài.

## 12. Từ ví dụ nhỏ đến pipeline vận hành

### Kích thước lô và kích thước file

Một lô thu thập có thể gồm nhiều batch trong RAM, và nhiều batch có thể được ghi vào một file qua writer có schema cố định. Không bắt buộc mỗi chunk trong RAM tạo một file riêng.

Hai file 80/30 hàng trong ví dụ nhằm làm ranh giới lô rõ ràng. Khi dữ liệu lớn, ghi quá nhiều file nhỏ làm tăng chi phí liệt kê, metadata, mở file và truy vấn. Chọn kích thước file/row group dựa trên bộ nhớ, lưu trữ và workload đọc, nhưng giữ nguyên quy tắc đối soát và công bố.

Nếu một lô tạo nhiều file, chỉ công bố lô khi mọi file của nó đã hoàn tất và tổng thống kê khớp:

```text
row_count của lô = tổng row_count các file thuộc lô
tập khóa của lô = hợp các tập khóa, không có trùng trái hợp đồng
tổng thu/hoàn/phí của lô = tổng tương ứng từ các file
```

Các phương trình trên chỉ cộng trực tiếp khi các file biểu diễn các phần không trùng của cùng đơn vị dữ liệu. Số đơn phân biệt nói chung không cộng được giữa các file, vì một đơn có thể có lượt nằm ở nhiều file.

### Metadata và nguồn gốc

Lưu tham chiếu nguồn/snapshot, contract version, phiên bản chương trình và phiên chạy cùng manifest hoặc bảng điều khiển. File nguồn có thể thay đổi, schema có thể tiến hóa và thuật toán chuẩn hóa có thể được sửa; cần biết phiên bản nào đã tạo dấu vân tay và số liệu đang đối chiếu.

`source_digest` trong ví dụ là dấu vân tay logic của toàn bộ fixture, không phải mã xác thực từ nhà cung cấp. Với nguồn lớn, dùng snapshot/export identity và cơ chế kiểm tra phù hợp để không phải tải toàn bộ nguồn chỉ để tạo một giá trị hash.

### Writer đồng thời và checkpoint

Ví dụ không bảo vệ hai writer cùng đọc một manifest cũ rồi mỗi writer thay nó bằng một phiên bản mới. Trường hợp đó có thể làm mất mục công bố dù cả hai file dữ liệu tồn tại.

Muốn chạy nhiều writer, cần serialize bước commit hoặc dùng cơ chế compare-and-swap/transaction mà nền tảng hỗ trợ. Manifest cũng cần cơ chế phiên bản, kiểm soát xung đột và chính sách giữ snapshot. Không suy ra khả năng đồng thời chỉ vì mỗi file dữ liệu có UUID riêng.

Checkpoint là trạng thái tiến độ nguồn; manifest là trạng thái công bố đích. Khi chúng không cùng transaction, bắt buộc có cách phát hiện và xử lý khoảng lỗi giữa hai bước. Kiểm thử dừng sau công bố B là một kiểm tra cụ thể cho khoảng lỗi này.

### Tích hợp Spark, dbt và DataOps

Nếu Spark hoặc một job khác đọc output, truyền tập artifact/snapshot được công bố theo kiến trúc đích. Không để mỗi công cụ tự suy tập dữ liệu từ toàn bộ file có thể nhìn thấy trong thư mục.

Ở lớp mô hình dbt hoặc SQL, thêm kiểm tra tính duy nhất của `(order_id, attempt)`, miền tiền và đối soát theo batch khi phù hợp. Các kiểm tra downstream hỗ trợ phát hiện vấn đề, nhưng không thay thế bước xác nhận file hoàn chỉnh và công bố an toàn.

Trong DataOps, lưu kết quả kiểm tra theo lần chạy, liên kết với input, manifest và output. Khi điều tra sai lệch, có thể đi từ báo cáo → file công bố → batch → tập khóa/giá trị kiểm soát → nguồn. Nhờ đó việc sửa lỗi và phát lại có bằng chứng cụ thể.

## 13. Đo thời gian và dung lượng theo đúng phạm vi

Báo cáo thực hành cần có lệnh chạy, sơ đồ nguồn đến đích, kết quả đối soát, thời gian và dung lượng. Không điền số hiệu năng giả làm kết quả đã đo.

Trong chương trình:

- `source_csv_bytes` là kích thước file CSV.
- `published_parquet_bytes` là tổng kích thước các file đang được manifest tham chiếu.
- `elapsed_seconds` là thời gian của lần chạy, gồm đọc nguồn, kiểm tra, ghi/đọc lại, hash, quản lý manifest và báo cáo.

Hai trường byte này không phải số byte I/O vật lý đã đọc. Publisher có thể đọc lại cùng file nhiều lần để checksum/đối soát; cache hệ điều hành cũng ảnh hưởng I/O thực tế. Nếu đo dung lượng đọc, ghi rõ đó là byte nguồn quét, byte artifact được mở theo thống kê logic hay số đo I/O từ hệ thống.

Có thể lập bảng đo riêng:

| Kịch bản | Kết quả đúng/sai | File công bố | Byte CSV | Byte Parquet công bố | Thời gian publisher | Thời gian DuckDB |
|---|---|---:|---:|---:|---:|---:|
| A, B, B | Điền kết quả thực đo | 2 | Đo | Đo | Đo | Đo |
| Dừng rồi resume | Điền kết quả thực đo | 2 | Đo | Đo | Đo riêng từng lần | Đo |
| Dựng độc lập | So hai chiều không lệch | 2 | Đo | Đo | Đo | Đo |

Ghi thêm phiên bản Python, PyArrow, DuckDB, cấu hình nén/row group và phạm vi timer. Kế hoạch truy vấn thể hiện lựa chọn của engine; nó không tự thay thế phép đo dung lượng hoặc độ trễ thực tế.

## 14. Bài tập thực hành

### Bài 1 — Kiểm tra danh sách công bố

Chạy kịch bản A, B, B vào một thư mục thử mới. Đọc manifest và lập bảng gồm batch ID, file, số dòng, số khóa, tổng thu, hoàn, phí và thực nhận.

Giải thích vì sao kết quả chỉ có hai file công bố dù API trả ba trang. Nêu các kiểm tra phải đạt trước khi một file được đưa vào manifest.

### Bài 2 — Phân tích điểm dừng

Dùng một output riêng để dừng sau công bố B nhưng trước checkpoint. Ghi trạng thái manifest và con trỏ trước khi resume, rồi chạy tiếp.

Nêu vì sao B được nhận lại, cách publisher xác định nó không phải dữ liệu mới và điều gì có thể xảy ra nếu checkpoint được lưu trước công bố.

### Bài 3 — Phát lại hay xung đột?

Xét ba trường hợp độc lập:

1. B được nhận lại với toàn bộ giá trị giống nhau.
2. B được nhận lại nhưng phí của `(81, 2)` đổi từ 1 thành 2.
3. Nội dung B giống hệt, nhưng được gửi bằng mã lô mới `B-copy`.

Hãy xác định phản ứng của publisher minh họa và lý do. Không cộng kết quả của ba ca thành một tập dữ liệu chung.

### Bài 4 — Tìm lượt mất

Trong nhánh thử riêng, bỏ `(81, 2)`. Lập báo cáo chênh lệch với bản chuẩn, tìm khóa mất từ bảng kiểm soát và giải thích vì sao vẫn có 100 đơn nhưng chỉ 85 đơn đã thu.

Sau khi sửa, nêu những kiểm tra cần chạy lại để chứng minh không có một giá trị khác bị sửa bù.

### Bài 5 — Dựng lại và loại dòng sai

Dựng toàn bộ sang thư mục thử khác. So từng khóa và ba khoản tiền ở hai chiều, đồng thời so mỗi output với nguồn chuẩn.

Thử riêng `101,1,100,120,1`, ghi lý do loại và kiểm tra manifest hợp lệ không đổi. Nộp lệnh chạy, sơ đồ pipeline, báo cáo sai lệch, thời gian và định nghĩa dung lượng đã đo.

## 15. Gợi ý tự đối chiếu

### Bài 1

A có 80 dòng/80 khóa, thu 8.000, hoàn 200, phí 80 và thực nhận 7.720. B có 30 dòng/30 khóa, thu 600, hoàn 0, phí 30 và thực nhận 570.

Lần B thứ hai khớp mã lô và dấu vân tay nội dung, đồng thời artifact đã công bố còn hợp lệ, nên trả `ALREADY_COMMITTED`. Không thêm mục manifest hoặc file mới.

Trước công bố cần xác nhận schema, null, miền giá trị, khóa, số dòng và giá trị đọc lại; kiểm tra tổng riêng từng khoản tiền và tạo thông tin artifact. Chỉ việc gọi writer thành công chưa đủ.

### Bài 2

Sau dừng, manifest có A và B nhưng con trỏ vẫn là `next_page=1`. Resume nhận lại B, kiểm tra nội dung/artifact rồi tiến con trỏ đến 2. Kết quả vẫn 110 lượt, thực nhận 8.290.

Checkpoint trước công bố có thể làm lần chạy sau bỏ qua B dù B chưa nằm trong tập công bố. Công bố trước checkpoint tạo khả năng phát lại; publisher phải xử lý phát lại an toàn như mô phỏng.

### Bài 3

Trường hợp 1 trả `ALREADY_COMMITTED`.

Trường hợp 2 báo `BATCH_ID_CONTENT_CONFLICT`: cùng danh tính lô nhưng nội dung thay đổi. Cần đối chiếu theo khóa để chỉ ra phí tại `(81, 2)` khác.

Trường hợp 3 bị từ chối do khóa đã công bố dưới lô khác, trong mô hình không chồng khóa của bài. Thay tên lô không biến các lượt cũ thành lượt mới. Với một thiết kế tổng quát cho trang chồng nhau, cần chính sách xử lý khóa lặp riêng thay vì chỉ đổi tên file.

### Bài 4

Khóa mất là `(81, 2)`, với thu 100, hoàn 0, phí 1. Nhánh lỗi có 109 lượt, 100 đơn, 85 đơn đã thu; thu 8.500, hoàn 200, phí 109, thực nhận 8.191.

Đơn 81 còn lượt 1 nên vẫn hiện diện, nhưng lượt này chưa thu được tiền. Khôi phục đúng lượt mất rồi kiểm tra checksum/artifact theo quy trình sửa, tính duy nhất, tập khóa hai chiều, ba khoản tiền từng khóa và mọi tổng kiểm soát.

Không sửa một hàng khác để bù 99 thực nhận vì cách đó không khôi phục lịch sử giao dịch.

### Bài 5

Hai output và nguồn chuẩn phải có cùng 110 khóa, cùng ba khoản tiền theo từng khóa và không có khóa lặp. Các tập thiếu, thừa và thay đổi đều rỗng. Tên file hoặc checksum vật lý có thể khác giữa hai lần dựng.

Dòng sai bị loại với `REFUND_EXCEEDS_CAPTURED`; manifest và tập file công bố hợp lệ không thay đổi. Output chuẩn vẫn có 100 đơn, 86 đơn đã thu và thực nhận 8.290.

Báo cáo hiệu năng dùng giá trị đo được trên môi trường thực hành, kèm định nghĩa timer và byte. Một báo cáo đầy đủ cho biết cả dữ liệu đúng đến đâu và các đại lượng vận hành thực sự đã đo là gì.
