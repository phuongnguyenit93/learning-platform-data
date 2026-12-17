# Khôi phục sau lỗi giữa bước công bố tệp và cập nhật checkpoint rồi nạp lại cùng lô

Một pipeline có thể đã công bố trang cuối mà vẫn chưa kịp lưu checkpoint. Khi tiến trình khởi động lại, trang đó được yêu cầu thêm một lần. Nếu lần tiếp nhận mới tạo thêm tệp được báo cáo hoặc cộng lại cùng khoản tiền, dữ liệu bị trùng dù mỗi lần chạy đều có vẻ thành công.

Bài học dùng tình huống **`doi-soat-thanh-toan` — Từ CSV đến Parquet và đối soát tiền thực nhận**. Ta chủ động dừng một tiến trình Python sau khi B đã được manifest công bố, khởi động một tiến trình khác rồi nhận lại B. Bằng chứng phục hồi nằm ở trạng thái trên đĩa, tập khóa và số liệu, không chỉ một biến trong bộ nhớ.

Trong Data Engineering, đây là mô hình nhỏ của việc điều hòa tiến độ nguồn và commit đầu ra. Nó áp dụng cho dữ liệu theo lô hoặc các phần hữu hạn của luồng thời gian thực trước khi vào kho dữ liệu/lakehouse. PyArrow ghi và kiểm tra Parquet, DuckDB kiểm chứng báo cáo; dbt, Spark, bộ điều phối, lineage và DataOps ở hệ thống lớn hơn vẫn phải giữ những ranh giới tương ứng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt tệp đã ghi, dữ liệu đã công bố và checkpoint đã tiến.
- Thiết kế replay cùng lô theo định danh và fingerprint ổn định.
- Khôi phục bằng một tiến trình mới sau điểm lỗi đã xác định.
- Giữ đúng grain `(order_id, attempt)` thay vì gộp mọi lượt của cùng đơn.
- Kiểm chứng báo cáo trước/sau bằng Python và DuckDB.
- Nêu phạm vi bảo đảm của một writer cục bộ và phần cần bổ sung khi triển khai phân tán.

## 2. Hợp đồng và dữ kiện thực hành

### 2.1. Kiểu và grain

CSV có năm cột số nguyên:

```csv
order_id,attempt,captured,refunded,fee
```

Mã đơn và attempt phải dương. Ba khoản tiền cùng đơn vị, không âm; refunded không vượt captured của lượt đó. Mỗi cặp `(order_id, attempt)` xác định một lượt. Cùng khóa/cùng payload là giao lại trong phạm vi bài; cùng khóa mà khác captured, refunded hoặc fee phải được báo đối soát.

Đơn vị tiền giữ nguyên như đề, không tự gán VND hoặc quy đổi. Tiền thực nhận của toàn bộ lịch sử là:

```text
SUM(captured - refunded - fee)
```

Số đơn đã thu là distinct order_id có ít nhất một lượt captured dương, kể cả đơn đã hoàn. Một lượt captured 0 vẫn có fee 1 trong bộ dữ kiện; không lọc lượt thất bại trước khi cộng thực nhận.

### 2.2. Fixture đủ để dựng lại 110 dòng

Mã thực hành tái tạo chính xác CSV `12-payments.csv` từ quy luật sau nếu chưa có tệp:

- Đơn 1–80: attempt 1, captured 100, fee 1. Đơn 1–2 refunded 100, còn lại refunded 0.
- Đơn 81–90: attempt 1 rồi attempt 2. Attempt 1 captured/refunded 0; attempt 2 captured 100 cho 81–86, captured 0 cho 87–90. Mọi lượt refunded 0 và fee 1.
- Đơn 91–100: một attempt 1, captured/refunded 0 và fee 1.

Có 110 dòng dữ liệu, không tính header. Trang A gồm 80 dòng đầu, B gồm 30 dòng còn lại. Thứ tự CSV chỉ để chia trang, không phải quy tắc chọn lượt thanh toán mới nhất.

Nếu đã có CSV của đề, mã kiểm tra nó trùng fixture theo thứ tự. Đường tham chiếu học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`; người học có thể dùng tệp tự lưu/tạo đúng dữ kiện mà không cần đường đó.

### 2.3. Nhánh bài học

Nhánh chính là sự cố **sau công bố B, trước checkpoint**. Mục tiêu là chuỗi yêu cầu A/B/B và báo cáo không đổi sau phục hồi. Phần thiếu lượt `(81,2)` được dùng ở cuối để phân biệt idempotency với tính đầy đủ, không cộng dồn thành một lỗi mới trong diễn tập checkpoint.

## 3. Ba nguồn trạng thái và thứ tự xác nhận

| Thành phần | Trách nhiệm | Điều không tự chứng minh |
|---|---|---|
| Parquet | Giữ payload đã ghi | Tệp tồn tại chưa tự thuộc báo cáo |
| Manifest | Danh sách batch/tệp được công bố, khóa và tổng kiểm soát | Không tự nói client đã lưu token tiếp theo |
| Checkpoint | Token cần đọc tiếp và batch đã xác nhận | Không thay thế kiểm chứng manifest và dữ liệu |

Thứ tự của một trang:

```mermaid
flowchart LR
    A[Nhận trang] --> B[Kiểm tra input và định danh]
    B --> C[Ghi Parquet tạm]
    C --> D[Đưa tệp vào vị trí ứng viên và đọc lại]
    D --> E[Công bố manifest]
    E --> F[Đọc lại manifest và tệp được tham chiếu]
    F --> G[Lưu checkpoint tiếp theo]
```

Checkpoint chỉ được tiến khi dữ liệu đã có trạng thái công bố có thể kiểm tra lại. Lỗi trước checkpoint có thể tạo giao lại; manifest và khóa ổn định giúp giao lại không tạo hiệu ứng mới.

### 3.1. Nguồn thẩm quyền

Manifest là nguồn thẩm quyền của **tập dữ liệu được báo cáo**. Reader không quét mọi Parquet trong thư mục. Tệp ghi dở hoặc chưa được manifest tham chiếu không được tính vào dữ liệu hợp lệ.

Checkpoint là chỉ dẫn tiếp nhận, không phải bằng chứng độc lập về số liệu. Nếu checkpoint đi trước manifest trong mô hình này, cần báo bất nhất và điều tra thay vì tự bỏ qua phạm vi chưa có đầu ra.

## 4. Phạm vi bảo đảm của mã

Mã chạy trên filesystem cục bộ, một writer, một capture cố định. Nó dùng tệp tạm rồi `os.replace` cho từng metadata file, flush/fsync tệp trước thay. Các đường dẫn đều trong thư mục thử được tạo có chủ đích.

`os._exit(75)` mô phỏng tiến trình dừng ngay sau công bố B. Nó không chạy cleanup Python bình thường. Mã ghi đủ trạng thái cần thiết trước đó, rồi lần chạy khác đọc lại từ đĩa.

Đây không phải chứng minh mọi trường hợp mất điện, directory durability, filesystem mạng hoặc object storage. Thay nguyên tử một JSON không tạo giao dịch nhiều tệp và không tự an toàn khi nhiều writer. Sản xuất cần dùng commit bảng/catalog và kiểm soát đồng thời được nền tảng hỗ trợ.

## 5. Các lệnh diễn tập

Lưu mã phần sau thành `recover_payments.py`. Dùng một môi trường Python học tập có PyArrow và DuckDB:

```text
python -m pip install pyarrow duckdb
python recover_payments.py init --csv 12-payments.csv --root work/payment-recovery-01
python recover_payments.py run --csv 12-payments.csv --root work/payment-recovery-01 --crash-after-b
```

Lệnh run thứ nhất kết thúc với mã **75 có chủ đích**. Chạy audit ở một tiến trình mới để đọc trạng thái đĩa, rồi resume bằng một lệnh run mới:

```text
python recover_payments.py audit --csv 12-payments.csv --root work/payment-recovery-01
python recover_payments.py run --csv 12-payments.csv --root work/payment-recovery-01
python recover_payments.py audit --csv 12-payments.csv --root work/payment-recovery-01
```

Init từ chối root không rỗng và không xóa dữ liệu cũ. Run/audit chỉ làm việc với root đã init. Không gọi init lần nữa như cách phục hồi, vì sẽ làm mất ý nghĩa của trạng thái đang cần kiểm chứng.

Mã in phiên bản thư viện, thời gian và metric thực tế. Bài không giả định các lệnh đã chạy trên máy người học và không đưa số thời gian/dung lượng đo giả.

## 6. Mã Python

```python
import argparse
import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

COLS = ["order_id", "attempt", "captured", "refunded", "fee"]
NAMES = ["attempts", "orders", "successful_orders", "captured", "refunded", "fee", "net"]
SCHEMA = pa.schema([pa.field(c, pa.int64(), nullable=False) for c in COLS])
EXPECTED = dict(zip(NAMES, [110, 100, 86, 8600, 200, 110, 8290]))
CAPTURE_ID = "payments-fixture-01"


def fixture():
    rows = [(i, 1, 100, 100 if i <= 2 else 0, 1) for i in range(1, 81)]
    for i in range(81, 91):
        rows += [(i, 1, 0, 0, 1), (i, 2, 100 if i <= 86 else 0, 0, 1)]
    rows += [(i, 1, 0, 0, 1) for i in range(91, 101)]
    return rows


def normalize(rows):
    by_key = {}
    for row in rows:
        row = tuple(row)
        if len(row) != 5 or any(type(v) is not int for v in row):
            raise ValueError("five_integer_fields_required")
        if any(v < -(1 << 63) or v >= (1 << 63) for v in row):
            raise ValueError("outside_int64")
        if row[0] <= 0 or row[1] <= 0:
            raise ValueError("nonpositive_order_or_attempt")
        if min(row[2:]) < 0:
            raise ValueError("negative_money")
        if row[3] > row[2]:
            raise ValueError("refunded_exceeds_captured")
        key = row[:2]
        if key in by_key and by_key[key] != row:
            raise ValueError(f"conflicting_payload:{key}")
        by_key[key] = row
    return [by_key[k] for k in sorted(by_key)]


def totals(rows):
    rows = list(rows)
    return dict(zip(NAMES, [
        len(rows), len({r[0] for r in rows}),
        len({r[0] for r in rows if r[2] > 0}),
        sum(r[2] for r in rows), sum(r[3] for r in rows),
        sum(r[4] for r in rows), sum(r[2] - r[3] - r[4] for r in rows)
    ]))


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def atomic_json(path, value):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as handle:
        handle.write(encoded(value))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path, create=False):
    expected = fixture()
    if not path.exists() and create:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLS)
            writer.writerows(expected)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        if next(reader, None) != COLS:
            raise ValueError("wrong_csv_header")
        rows = []
        for fields in reader:
            if len(fields) != 5 or any(
                re.fullmatch(r"[+-]?[0-9]+", v) is None for v in fields
            ):
                raise ValueError("invalid_integer_csv_record")
            rows.append(tuple(int(v) for v in fields))
    normalize(rows)
    if rows != expected:
        raise ValueError("input_differs_from_the_assigned_fixture")
    return rows


def read_published(root, manifest=None):
    manifest = load(root / "manifest.json") if manifest is None else manifest
    if manifest["capture_id"] != CAPTURE_ID or manifest["format_version"] != 1:
        raise ValueError("unexpected_manifest")
    all_rows = []
    for batch_id, record in manifest["batches"].items():
        if record["batch_id"] != batch_id:
            raise ValueError("batch_id_mismatch")
        path = root / record["file"]
        data = path.read_bytes()
        if len(data) != record["file_bytes"] or digest(data) != record["sha256"]:
            raise ValueError("published_bytes_mismatch")
        table = pq.ParquetFile(path).read()
        if not table.schema.equals(SCHEMA, check_metadata=False):
            raise ValueError("schema_mismatch")
        rows = [tuple(r[c] for c in COLS) for r in table.to_pylist()]
        clean = normalize(rows)
        if len(clean) != len(rows) or len(rows) != record["row_count"]:
            raise ValueError("published_row_count_or_duplicate_error")
        if [list(r[:2]) for r in clean] != record["keys"]:
            raise ValueError("published_key_set_mismatch")
        if totals(rows) != record["totals"]:
            raise ValueError("published_totals_mismatch")
        all_rows += rows
    clean = normalize(all_rows)
    if len(clean) != len(all_rows):
        raise ValueError("duplicate_key_across_published_files")
    return clean


def publish(root, batch_id, page):
    clean = normalize(page)
    fingerprint = digest(encoded(sorted(page)))
    manifest = load(root / "manifest.json")
    existing_rows = read_published(root, manifest)
    if batch_id in manifest["batches"]:
        record = manifest["batches"][batch_id]
        if record["input_fingerprint"] != fingerprint:
            raise ValueError("same_batch_id_different_input")
        return "already_published_verified"
    if batch_id not in {"A", "B"}:
        raise ValueError("unexpected_batch")
    old = {r[:2]: r for r in existing_rows}
    if any(r[:2] in old for r in clean):
        raise ValueError("fixture_pages_must_not_overlap")
    path = root / f"batch-{batch_id}.parquet"
    temp = path.with_suffix(".parquet.tmp")
    table = pa.Table.from_pylist([dict(zip(COLS, r)) for r in clean], schema=SCHEMA)
    pq.write_table(table, temp, compression="snappy")
    with temp.open("r+b") as handle:
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)
    reread = pq.ParquetFile(path).read()
    observed = [tuple(r[c] for c in COLS) for r in reread.to_pylist()]
    if observed != clean or not reread.schema.equals(SCHEMA, check_metadata=False):
        raise ValueError("candidate_readback_mismatch")
    data = path.read_bytes()
    manifest["batches"][batch_id] = {
        "batch_id": batch_id, "input_fingerprint": fingerprint,
        "file": path.name, "file_bytes": len(data), "sha256": digest(data),
        "row_count": len(clean), "keys": [list(r[:2]) for r in clean],
        "totals": totals(clean)
    }
    atomic_json(root / "manifest.json", manifest)
    read_published(root)  # Verify disk state before caller may advance checkpoint.
    return "published_verified"


def initialize(root, csv_path):
    if root.exists() and any(root.iterdir()):
        raise ValueError("init_requires_new_empty_root")
    rows = read_csv(csv_path, create=True)
    root.mkdir(parents=True, exist_ok=True)
    fingerprint = digest(encoded(rows))
    atomic_json(root / "intent.json", {
        "capture_id": CAPTURE_ID, "input_fingerprint": fingerprint,
        "contract": "payments-five-int64-v1"
    })
    atomic_json(root / "manifest.json", {
        "format_version": 1, "capture_id": CAPTURE_ID,
        "input_fingerprint": fingerprint, "batches": {}
    })
    atomic_json(root / "checkpoint.json", {
        "capture_id": CAPTURE_ID, "next_token": "A",
        "completed": False, "confirmed_batch": None
    })
    print("initialized", str(root), flush=True)


def verify_context(root, rows):
    intent = load(root / "intent.json")
    manifest = load(root / "manifest.json")
    checkpoint = load(root / "checkpoint.json")
    if intent["capture_id"] != CAPTURE_ID:
        raise ValueError("wrong_capture_intent")
    fingerprint = digest(encoded(rows))
    if intent["input_fingerprint"] != fingerprint:
        raise ValueError("input_changed_since_init")
    if manifest["input_fingerprint"] != fingerprint:
        raise ValueError("manifest_input_mismatch")
    if checkpoint["capture_id"] != CAPTURE_ID:
        raise ValueError("checkpoint_capture_mismatch")
    confirmed = checkpoint["confirmed_batch"]
    if confirmed is not None and confirmed not in manifest["batches"]:
        raise ValueError("checkpoint_ahead_of_publication")
    if checkpoint["completed"] != (checkpoint["next_token"] is None):
        raise ValueError("inconsistent_checkpoint")
    read_published(root, manifest)
    if checkpoint["completed"]:
        if set(manifest["batches"]) != {"A", "B"}:
            raise ValueError("completed_checkpoint_without_all_batches")
        if read_published(root) != normalize(rows):
            raise ValueError("completed_capture_differs_from_expected_source")
    return checkpoint


def record_call(root, token):
    # Trace request attempts across processes; not an event deduplication key.
    with (root / "api-calls.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"token": token, "requested_at": time.time()}) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def run_capture(root, rows, crash_after_b):
    checkpoint = verify_context(root, rows)
    if checkpoint["completed"]:
        print("already_complete", totals(read_published(root)), flush=True)
        return
    pages = {"A": (rows[:80], "B"), "B": (rows[80:], None)}
    token = checkpoint["next_token"]
    while token is not None:
        if token not in pages:
            raise ValueError("unknown_api_token")
        record_call(root, token)
        page, next_token = pages[token]  # Fake API response, same snapshot.
        result = publish(root, token, page)
        print("batch", token, result, totals(read_published(root)), flush=True)
        if crash_after_b and token == "B" and result == "published_verified":
            print("SIMULATED_CRASH_AFTER_B_BEFORE_CHECKPOINT", flush=True)
            os._exit(75)
        next_checkpoint = {
            "capture_id": CAPTURE_ID, "next_token": next_token,
            "completed": next_token is None, "confirmed_batch": token
        }
        atomic_json(root / "checkpoint.json", next_checkpoint)
        if load(root / "checkpoint.json") != next_checkpoint:
            raise ValueError("checkpoint_readback_mismatch")
        token = next_token
    assert totals(read_published(root)) == EXPECTED
    print("capture_complete", flush=True)


REPORT_SQL = """
SELECT
    COUNT(*),
    COUNT(DISTINCT order_id),
    COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END),
    COALESCE(SUM(CAST(captured AS HUGEINT)), 0),
    COALESCE(SUM(CAST(refunded AS HUGEINT)), 0),
    COALESCE(SUM(CAST(fee AS HUGEINT)), 0),
    COALESCE(SUM(CAST(captured AS HUGEINT) - refunded - fee), 0)
FROM payments
"""


def audit(root, rows):
    started = time.perf_counter()
    checkpoint = verify_context(root, rows)
    published = read_published(root)
    manifest = load(root / "manifest.json")
    py_report = totals(published)
    calls_path = root / "api-calls.jsonl"
    calls = []
    if calls_path.exists():
        calls = [json.loads(line)["token"] for line in
                 calls_path.read_text(encoding="utf-8").splitlines()]
    print("checkpoint", checkpoint)
    print("published_batches", sorted(manifest["batches"]))
    print("api_attempt_tokens", calls)
    print("python_report", py_report)
    if not manifest["batches"]:
        return

    paths = [str(root / r["file"]) for r in manifest["batches"].values()]
    con = duckdb.connect()
    con.read_parquet(paths).create_view("payments")
    profile_path = root / "audit-query-profile.json"
    escaped = str(profile_path).replace("'", "''")
    con.execute("PRAGMA enable_profiling='json'")
    con.execute("PRAGMA profiling_output='" + escaped + "'")
    query_started = time.perf_counter()
    sql_row = con.execute(REPORT_SQL).fetchall()[0]
    query_seconds = time.perf_counter() - query_started
    con.execute("PRAGMA disable_profiling")
    sql_report = dict(zip(NAMES, (int(v) for v in sql_row)))
    assert sql_report == py_report
    print("duckdb_report", sql_report)
    for plan in con.execute(
        "EXPLAIN SELECT order_id FROM payments WHERE captured > 0"
    ).fetchall():
        print(plan[-1])
    con.close()
    if set(manifest["batches"]) == {"A", "B"}:
        assert published == normalize(rows)
        assert py_report == EXPECTED

    # Invalid row is a separate test; no valid file or metadata is changed.
    before = (root / "manifest.json").read_bytes()
    try:
        normalize([(101, 1, 100, 120, 1)])
    except ValueError as exc:
        assert str(exc) == "refunded_exceeds_captured"
        print("invalid_row_rejected", str(exc))
    else:
        raise AssertionError("invalid_row_not_rejected")
    assert (root / "manifest.json").read_bytes() == before
    assert totals(read_published(root)) == py_report

    profile = load(profile_path) if profile_path.exists() else {}
    print("measurements", {
        "audit_seconds": time.perf_counter() - started,
        "duckdb_execute_fetch_seconds": query_seconds,
        "published_parquet_file_bytes": sum(
            r["file_bytes"] for r in manifest["batches"].values()),
        "duckdb_profile_total_bytes_read": profile.get("total_bytes_read")
    })
    print("versions", {"pyarrow": pa.__version__, "duckdb": duckdb.__version__})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "run", "audit"])
    parser.add_argument("--csv", type=Path, default=Path("12-payments.csv"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--crash-after-b", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "init":
        initialize(root, args.csv)
        return
    rows = read_csv(args.csv)
    if args.action == "run":
        run_capture(root, rows, args.crash_after_b)
    else:
        audit(root, rows)


if __name__ == "__main__":
    main()
```

Mã validator hỗ trợ cùng khóa/cùng payload trong đầu vào nhưng phát hiện xung đột. Tại ranh giới đã công bố, nó yêu cầu không có dòng trùng cả trong và giữa các tệp. Setup fixture A/B không có khóa chồng xuyên hai trang; nếu một batch mới chồng khóa, mã từ chối theo giới hạn đó thay vì tự chọn một chiến lược hợp nhất không được đề nêu.

## 7. Trạng thái ngay sau tiến trình lỗi

Sau `run --crash-after-b`, phải kiểm tra từ tiến trình audit mới:

```text
published_batches = [A, B]
checkpoint.next_token = B
checkpoint.completed = false
checkpoint.confirmed_batch = A
api_attempt_tokens = [A, B]
```

Manifest có đúng hai record, trỏ tới hai Parquet đã được xác minh. Báo cáo từ manifest đã là 110 lượt và net 8.290. Cursor chưa phản ánh B, nên nhiệm vụ thu thập chưa được đánh dấu hoàn tất.

Đây là trạng thái **manifest đi trước checkpoint**, có thể phục hồi bằng replay idempotent. Nó không tương đương checkpoint đi trước dữ liệu, vốn có nguy cơ bỏ trang nếu lần chạy sau tin rằng đã thu xong.

### 7.1. Vì sao không chỉ đặt checkpoint thành kết thúc?

Trong fixture đã xác minh, một công cụ sửa trạng thái có thể có đủ bằng chứng để điều hòa trực tiếp, nhưng phải là một quy trình được thiết kế và kiểm tra. Đường phục hồi của bài cố ý gọi lại B, kiểm tra rằng cùng mã batch và input, xác nhận đầu ra rồi mới tiến checkpoint.

Không cho người vận hành đoán “tệp có vẻ đủ” rồi sửa JSON bằng tay. Tệp có thể có cùng tên nhưng khác nội dung, hoặc manifest đã tham chiếu thiếu phần khác. Cần dùng nguồn thẩm quyền và các kiểm tra.

### 7.2. Vì sao hash input không thay mọi kiểm tra?

Fingerprint chứng minh cùng input theo cách mã hóa đã chọn trong fixture. Checksum Parquet chứng minh byte khớp tham chiếu của manifest. Khóa và tổng kiểm soát giúp xác nhận grain/giá trị.

Không một kiểm tra nào tự chứng minh mọi điều. Cùng hash input không có nghĩa tệp đầu ra còn tồn tại; tệp checksum đúng chưa tự chứng minh nguồn đã giao đủ. Mã nối chúng với fixture nguồn, schema và tập khóa kỳ vọng.

## 8. Trạng thái sau resume

Lệnh run mới đọc cursor B. `publish` thấy B đã nằm trong manifest, có cùng fingerprint, và đọc lại đầu ra thành công. Nó trả `already_published_verified`, không ghi thêm tệp dữ liệu, rồi lưu checkpoint hoàn tất.

Audit sau resume cần thấy:

```text
published_batches = [A, B]
checkpoint.next_token = null
checkpoint.completed = true
checkpoint.confirmed_batch = B
api_attempt_tokens = [A, B, B]
```

Nếu chạy run thêm khi checkpoint hoàn tất, nó xác minh dữ liệu rồi trả `already_complete`, không gọi API lần nữa. Log request ở đây chỉ phản ánh các lệnh người học thực sự đã chạy; nếu tự khởi động thêm một run trước khi hoàn tất, số attempt có thể khác chuỗi diễn tập quy định và cần được giải thích.

Metadata attempt có thể tăng; số lượt nghiệp vụ không được tăng. Một request B mới không phải một attempt thanh toán mới.

## 9. Đối chiếu số liệu bắt buộc

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A/B đã công bố, trước resume | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau replay B và checkpoint hoàn tất | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

B có 20 đơn nhưng 30 lượt. Chỉ 81–86 có captured dương trong B, nên có 6 đơn đã thu. A có 80 đơn đã thu, kể cả 1–2 đã hoàn. Tổng là 86.

```text
Thực nhận = 8.600 - 200 - 110 = 8.290
```

Lượt thất bại vẫn có phí nên báo cáo không được lọc captured dương trước khi tính toàn bộ tổng. SQL chỉ áp điều kiện đó bên trong biểu thức distinct cho chỉ số đơn đã thu.

Sau replay, nếu số lượt thành 140 hoặc net tăng 570, có thể B đã bị công bố/đọc hai lần. Nếu chỉ đếm distinct đơn thì vẫn có thể thấy 100 và không nhận ra tiền đã bị nhân; phải kiểm tra toàn bộ grain và ba khoản tiền.

## 10. Ma trận điểm lỗi và đường phục hồi

| Điểm lỗi | Bằng chứng bền có thể có | Hành vi cần thiết kế |
|---|---|---|
| Trước ghi Parquet | Cursor vẫn trang hiện tại | Đọc lại cùng trang/phạm vi |
| Sau tệp tạm, trước hoàn tất tệp | Tệp chưa công bố | Không đọc vào báo cáo; xử lý phần dở theo giao thức |
| Tệp hoàn tất, manifest chưa cập nhật | Tệp ứng viên ngoài danh sách công bố | Không tính vào báo cáo; xác minh/ghi lại và commit đúng |
| Manifest công bố, checkpoint chưa tiến | Đầu ra đã có, token còn cũ | Replay, xác nhận cùng ý định, không tạo hiệu ứng mới |
| Checkpoint đã tiến, phản hồi thành công bị mất | Manifest/checkpoint trên đĩa đã đúng | Tra lại trạng thái, không nối thêm dữ liệu vì client timeout |
| Checkpoint đi trước manifest | Trạng thái bất nhất ngoài thứ tự bài | Báo lỗi, xác định phạm vi thiếu và phục hồi theo bằng chứng |
| Cùng batch ID nhưng input đổi | Fingerprint không khớp | Báo xung đột, không coi đã xử lý hoặc tự ghi đè |
| Hai writer cùng công bố | Mô hình một writer không đủ | Dùng kiểm soát đồng thời/giao thức khác được chứng minh |

Mã trực tiếp diễn tập điểm manifest đã công bố, checkpoint chưa tiến. Các điểm khác là yêu cầu phân tích và phép thử mở rộng phù hợp; không tuyên bố đã thử tất cả chỉ vì ca B thành công.

Tệp ứng viên chưa commit có thể được ghi lại trong mô hình một writer vì không có reader hợp lệ tham chiếu nó. Khi mở rộng, cần xử lý orphan, snapshot và những tác vụ còn ghi theo giao thức nền tảng, không xóa tệp chỉ vì tuổi hoặc hậu tố.

## 11. Dựng lại toàn bộ trong root khác

Chạy một bản dựng không lỗi, ở thư mục riêng:

```text
python recover_payments.py init --csv 12-payments.csv --root work/payment-recovery-02
python recover_payments.py run --csv 12-payments.csv --root work/payment-recovery-02
python recover_payments.py audit --csv 12-payments.csv --root work/payment-recovery-02
```

Root 01 có lịch sử gọi A/B/B; root 02 có A/B. Cả hai phải có cùng dữ liệu đã công bố theo grain và tiền. Không yêu cầu request log hoặc thời gian attempt giống nhau.

Có thể dùng đoạn sau trong một script học tập cùng thư mục module để so hai root. Điều chỉnh hai đường dẫn đúng lần chạy của bạn:

```python
from pathlib import Path
import duckdb
from recover_payments import load, read_published

left = Path("work/payment-recovery-01").resolve()
right = Path("work/payment-recovery-02").resolve()
left_rows = read_published(left)
right_rows = read_published(right)
assert left_rows == right_rows

con = duckdb.connect()
for name, root in [("run1", left), ("run2", right)]:
    files = [str(root / b["file"])
             for b in load(root / "manifest.json")["batches"].values()]
    con.read_parquet(files).create_view(name)

columns = "order_id, attempt, captured, refunded, fee"
for source, target in [("run1", "run2"), ("run2", "run1")]:
    differences = con.execute(
        f"SELECT {columns} FROM {source} EXCEPT SELECT {columns} FROM {target}"
    ).fetchall()
    assert differences == []
    print(source, "minus", target, differences)
con.close()
```

Các tên view trong ví dụ là hằng nội bộ. `read_published` đã kiểm tra duy nhất khóa; điều đó quan trọng vì `EXCEPT` theo tập không tự phát hiện mọi khác biệt số lần lặp. So cả ba khoản tiền giúp phát hiện cùng khóa nhưng payload sai.

Checksum Parquet của hai lần dựng không nhất thiết cần giống nhau về nghiệp vụ nếu phiên bản writer hoặc metadata làm byte khác. Checksum bảo vệ tệp so manifest của chính nó; so logic giữa hai bản dựng là một phép kiểm chứng khác.

Hai lần chạy cùng mã vẫn có thể cùng mắc lỗi. Vì vậy audit còn so với fixture nguồn và những tổng kỳ vọng từ đề. Không chỉ lấy kết quả lần đầu làm oracle rồi kết luận lần sau đúng vì giống nó.

## 12. Dòng không hợp lệ và dữ liệu xung đột

Dòng riêng được giao:

```csv
101,1,100,120,1
```

Validator từ chối vì refunded 120 vượt captured 100. Audit thử validator trước mọi thao tác công bố và xác nhận manifest/report hợp lệ không đổi.

Không cắt refunded xuống captured hoặc thay bằng 0 để dòng đi qua. Nếu nguồn thật sửa, cần một đầu vào mới với provenance và chính sách được chấp nhận. Ca này độc lập với sự cố checkpoint, không đưa nó vào tổng A/B.

Cùng khóa mà tiền khác cần lý do khác. Ví dụ nếu nhận `(81,2,100,0,2)` thay vì fee 1, kiểu và miền số vẫn hợp lệ nhưng payload xung đột theo hợp đồng khóa bất biến. Không xử lý bằng cách giữ dòng cuối ngẫu nhiên, `MIN(fee)` hoặc bỏ qua mọi xung đột khóa.

Nếu một nguồn cho sửa lượt thanh toán, cần thêm version/định danh điều chỉnh và quy tắc hiệu lực. Không tự áp “đến sau thắng” vào fixture hiện tại.

## 13. Phục hồi checkpoint khác phục hồi dữ liệu thiếu

Sau diễn tập chính, có thể kiểm tra riêng nhánh bỏ lượt `(81,2)` bằng một view trên các tệp đã công bố:

```sql
CREATE VIEW damaged AS
SELECT * FROM payments
WHERE NOT (order_id = 81 AND attempt = 2);
```

Kết quả của nhánh này:

| Lượt | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---:|---:|---:|---:|---:|---:|---:|
| 109 | 100 | 85 | 8.500 | 200 | 109 | 8.191 |

Đơn 81 vẫn có attempt 1 nên tổng số đơn là 100. Attempt 1 captured 0; mất attempt 2 làm đơn này không còn lượt thu được tiền, số đơn đã thu còn 85.

Lượt mất đóng góp `100 - 0 - 1 = 99` net. Do đó `8.290 - 99 = 8.191`. Không trừ 100 mà quên fee của lượt đó cũng bị bỏ khỏi tổng.

### 13.1. Vì sao chỉ replay B có thể chưa sửa lỗi vật lý?

Nếu manifest vẫn công bố B nhưng tệp B bị đổi/mất, `read_published` phải báo checksum, số dòng hoặc khóa không khớp. Nó không được coi cùng batch ID là đủ rồi tiến checkpoint.

Trong mô hình bài, replay cùng batch đã công bố **xác minh và không ghi thêm**. Nếu đầu ra đã hỏng, đó là một quy trình sửa dữ liệu riêng, không phải retry bình thường. Cần dựng ứng viên từ nguồn bền, kiểm tra, công bố phiên bản sửa và điều hòa checkpoint theo bằng chứng.

### 13.2. Tìm khóa và công bố sửa

Giữ `expected_keys` từ fixture nguồn hoặc bảng kiểm soát còn đáng tin, không tạo nó từ chính tập đã thiếu. Tìm:

```sql
SELECT order_id, attempt FROM expected_keys
EXCEPT
SELECT order_id, attempt FROM damaged;
```

Chỉ `(81,2)` phải xuất hiện. Sau khi lấy lại đúng lượt, dựng một đầu ra sửa ở vị trí/phiên bản mới, kiểm tra tập khóa cùng captured/refunded/fee theo hai chiều và tổng lại. Chỉ sau commit sửa mới cho reader chuyển sang tập đó.

Không chỉnh tệp Parquet đang được công bố rồi giữ manifest checksum cũ. Không xóa mọi checkpoint để buộc nạp lại toàn bộ mà chưa biết raw, version và cơ chế chống trùng có đáp ứng không.

Idempotency ngăn giao lại tạo thêm hiệu ứng; tính đầy đủ cần bằng chứng tất cả khóa kỳ vọng đã có. Hai thuộc tính bổ sung nhau, không thay thế nhau.

## 14. Kế hoạch truy vấn và số đo cần nộp

Audit chạy:

```sql
EXPLAIN
SELECT order_id
FROM payments
WHERE captured > 0;
```

Cần xem projection/filter thực tế theo phiên bản DuckDB. Query trả order_id nhưng còn cần captured để lọc; không nói chỉ đọc một cột vì SELECT có một cột. Attempt, refunded và fee không cần cho query này, nhưng cần cho báo cáo tiền toàn bộ.

Hai tệp A/B đều có captured dương nên không thể suy riêng điều kiện đó bỏ được cả tệp. Reader có thể tận dụng metadata hoặc row group theo khả năng thực tế. Tỷ lệ dòng kết quả không tự là tỷ lệ byte đọc.

### 14.1. Ranh giới metric

| Số đo mã in | Ý nghĩa |
|---|---|
| `audit_seconds` | Thời gian audit theo phạm vi mã, gồm kiểm tra dữ liệu và các bước liên quan |
| `duckdb_execute_fetch_seconds` | Execute/fetch query tổng hợp sau khi kết nối/view đã được tạo |
| `published_parquet_file_bytes` | Tổng kích thước các tệp trong manifest |
| `duckdb_profile_total_bytes_read` | Metric profile do DuckDB phiên bản đang dùng cung cấp, nếu có |

Profile trong mã thuộc query tổng hợp, còn EXPLAIN là query projection/filter. Không lấy profile của query này làm bằng chứng byte của query kia. Muốn đo projection riêng, bật profiler vào một tệp profile riêng quanh chính query đó.

Kích thước Parquet không tự bằng byte query vật lý đọc. Cache, metadata và đọc chọn cột có ranh giới riêng; các lần checksum/verify trong Python còn tạo I/O ngoài query DuckDB được đo.

Nếu metric không có, mã in null; ghi rõ không có cùng phiên bản và dùng công cụ đo phù hợp nếu nghiệm thu yêu cầu byte I/O. Không thay bằng số đoán. Nếu metric bằng 0, cần xem cache và định nghĩa, không suy rằng query không dùng dữ liệu.

### 14.2. Không dùng fixture nhỏ để cam kết hiệu năng lớn

Lưu lệnh, thư viện, điều kiện cache, root/capture và phạm vi đo. Một fixture 110 lượt có thể chủ yếu đo overhead; không đủ kết luận về TB dữ liệu, nhiều writer hoặc tải BI đồng thời.

Thời gian crash/resume phụ thuộc cả cách người thực hành khởi chạy lệnh, nên cần phân biệt thời gian xử lý của một process với thời gian từ phát hiện lỗi đến phục vụ lại. RTO cần định nghĩa điều kiện dữ liệu phục vụ, không chỉ thời gian tiến trình khởi động.

## 15. Chuyển sang một hệ thống sản xuất

### 15.1. Nhiều writer cần cơ chế khác

Hai writer cùng thấy B chưa công bố có thể cùng tạo đầu ra. Nếu mỗi bên thay manifest từ snapshot riêng, một bên có thể làm mất bản ghi của bên kia. Cần cơ chế duy nhất/khóa/fencing, cập nhật có điều kiện hoặc giao thức commit bảng phù hợp nền tảng.

Một lease hết hạn chưa chắc làm worker cũ dừng ghi. Cơ chế commit phải biết ai còn quyền công bố theo thiết kế. Không dùng một JSON status trong bộ nhớ như khóa đồng thời.

### 15.2. Checkpoint và đích ở hai hệ thống

Một bảng lakehouse có giao dịch không tự bao gồm cursor của API hoặc ledger trong hệ khác. Cần định danh thao tác ổn định, nguồn thẩm quyền để tra commit và một đường thử lại/điều hòa được kiểm chứng.

Ngược lại, nếu dữ liệu và ledger nằm trong cùng phạm vi giao dịch thực sự hỗ trợ, có thể tận dụng để commit nhất quán. Phải biết engine thực thi gì; không mặc định khai báo bảng hoặc constraint chỉ ở metadata đã tạo cùng bảo đảm.

### 15.3. Raw, lưu giữ và khả năng đọc lại

Nếu API không cho lấy lại B hoặc snapshot đã hết hạn, dữ liệu raw bền có thể là cơ sở replay. Cần giữ đủ payload, schema, định danh và provenance trong thời hạn được phép; tệp còn tồn tại nhưng thiếu schema/khóa giải mã vẫn chưa đủ phục hồi.

Giữ lịch sử không có nghĩa sao chép mọi trường vô thời hạn. Quyền, dữ liệu nhạy cảm, retention và việc kết thúc vòng đời áp dụng cả cho raw, log, checkpoint và bản sao.

### 15.4. dbt, Spark và DataOps

Spark có thể xử lý dữ liệu lớn qua các capture/snapshot đã công bố; cần giữ khóa lượt và semantics nguồn. Các mô hình dbt downstream phải biết phạm vi và phiên bản công bố, không đọc tệp ngoài danh sách rồi tự sửa bằng DISTINCT.

Bộ điều phối giữ ý định capture và tham số qua retry. DataOps phiên bản hóa mã, schema, ledger và runbook. Lineage nối report với capture/manifest, giúp tìm downstream cần làm mới khi một đầu ra thực sự bị sửa.

Metric cần phân biệt B giao lại đúng nội dung, cùng batch ID khác nội dung, đầu ra công bố hỏng và checkpoint đi trước dữ liệu. Những tình huống này có đường xử lý khác nhau; không gom tất cả thành retry không giới hạn.

## 16. Bài tự làm và phần đối chiếu

### 16.1. Yêu cầu

1. Chạy init và run crash trong root mới, ghi exit code.
2. Audit từ process mới, ghi manifest, checkpoint, API log và report.
3. Resume ở process mới, audit lại, xác nhận A/B/B không thêm dữ liệu.
4. Chạy run thêm khi đã hoàn tất, kiểm tra không phát request mới.
5. Dựng root thứ hai không crash, so khóa và ba khoản tiền theo hai chiều.
6. Thử riêng dòng sai và payload xung đột cùng khóa, mô tả hành vi hợp lệ.
7. Thực hiện riêng ca mất `(81,2)`, tìm khóa từ bảng kiểm soát, dựng và kiểm tra bản sửa.
8. Nộp lệnh, sơ đồ, trạng thái trước/sau, báo cáo sai lệch, plan và số đo thực tế.

### 16.2. Tự đối chiếu

Sau crash, manifest có A/B, checkpoint còn B, API log A/B; tổng đã công bố vẫn đủ 110 lượt và 8.290. Sau resume, API log A/B/B, checkpoint hoàn tất, manifest vẫn hai batch, mọi số liệu nghiệp vụ giữ nguyên.

Root có/không crash phải cùng 110 khóa lượt và cả ba khoản tiền. Các phép EXCEPT rỗng ở hai chiều sau khi xác nhận duy nhất. Log attempt có thể khác; đó là lịch sử vận hành, không phải dữ liệu tiền mới.

Dòng `101,1,100,120,1` bị loại vì refunded vượt captured; kết quả hợp lệ giữ nguyên. Khóa cùng lượt với payload khác cần báo xung đột riêng, không tự sửa theo thứ tự nhận.

Ca mất riêng `(81,2)` có 109 lượt, 100 đơn, 85 đơn đã thu và 8.191 net; sau sửa phải trở lại các giá trị hợp lệ. Nó không được coi đã sửa chỉ vì checkpoint được đặt thành completed.

Thời gian và byte lấy từ lần chạy, kèm ranh giới metric/phiên bản. Không trình bày một số lượng tệp hoặc một exit code như bằng chứng đã thử mọi tình huống mất điện, đồng thời hoặc hệ thống lưu trữ khác.

## 17. Câu hỏi tự kiểm tra

- Manifest đi trước checkpoint khác checkpoint đi trước manifest ở rủi ro nào?
- Vì sao process mới phải xác minh tệp thay vì chỉ tin một status đã lưu?
- Cùng batch ID nhưng nội dung đổi có còn là retry của cùng thao tác không?
- Nếu đầu ra đã công bố bị mất một lượt, vì sao một đường “skip batch đã có” không được xem là phục hồi đầy đủ?
- Một request B mới khác một attempt thanh toán mới thế nào?
- Những gì phải được bổ sung để mô hình một writer cục bộ có bảo đảm phù hợp khi triển khai lakehouse nhiều writer?

Phục hồi đáng tin cần một đường xử lý rõ cho khoảng trống giữa commit đầu ra và lưu tiến độ. Khi định danh lô, manifest, khóa lượt và checkpoint được kiểm chứng cùng nhau, trang B có thể được giao lại nhưng chỉ tạo một hiệu ứng nghiệp vụ. Trạng thái đĩa, tập khóa và các tổng tiền là bằng chứng để xác nhận điều đó sau khi tiến trình đã mất.
