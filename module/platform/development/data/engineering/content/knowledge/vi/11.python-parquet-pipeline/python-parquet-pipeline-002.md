# Mô phỏng API phân trang trả lại trang cuối và lưu con trỏ sau khi đầu ra đã được xác nhận

Một client có thể đã nhận trang B, ghi Parquet và công bố danh sách tệp, rồi dừng trước khi lưu con trỏ. Khi chạy lại, nó vẫn xin B. Đây là một lần giao lại có thể dự đoán; vấn đề là lần thứ hai có tạo thêm hiệu ứng nghiệp vụ hay không.

Bài sử dụng tình huống **`doi-soat-thanh-toan` — Từ CSV đến Parquet và đối soát tiền thực nhận**. Mục tiêu chính là mô phỏng chuỗi **A, B, B**, đặt đúng ranh giới xác nhận đầu ra và chứng minh phát lại B không làm đổi báo cáo. Python quản lý giao thức, PyArrow ghi/đọc Parquet, DuckDB đối chiếu các tệp đã công bố. Đây là một mô hình nhỏ của trách nhiệm Data Engineer khi đưa dữ liệu theo lô vào kho dữ liệu hoặc lakehouse, trước khi các mô hình dbt, Spark và sản phẩm downstream sử dụng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt request token, mã lô, mã attempt và khóa lượt thanh toán.
- Lưu trang bền, công bố manifest và chỉ sau đó cập nhật con trỏ.
- Phục hồi sau lỗi giữa công bố B và lưu con trỏ mà không tạo tệp nghiệp vụ thứ ba.
- Phát hiện cùng khóa nhưng khác payload thay vì bỏ qua xung đột.
- Tính báo cáo bằng Python và DuckDB theo cùng grain.
- Ghi thời gian và số đo byte với ranh giới rõ.

## 2. Dữ kiện và hợp đồng của tình huống

### 2.1. Grain và công thức

CSV có năm cột số nguyên:

```text
order_id,attempt,captured,refunded,fee
```

Mỗi cặp **`(order_id, attempt)`** xác định một lượt thử thanh toán. Mã đơn và số lần thử phải dương; ba khoản tiền cùng đơn vị, không âm; `refunded <= captured`. Cùng khóa và cùng ba khoản tiền là bản gửi lại trong phạm vi bài. Cùng khóa nhưng khác bất kỳ khoản tiền nào là xung đột cần báo đối soát.

Đề không gán tên loại tiền; bài giữ nguyên đơn vị, không tự quy đổi thành VND. Tiền thực nhận là:

```text
SUM(captured - refunded - fee)
```

Số đơn đã thu là số mã đơn khác nhau có **ít nhất một lượt `captured > 0`**, kể cả đơn đã hoàn. Vì vậy đơn 1 và 2 vẫn là đơn đã thu dù `captured = refunded = 100`.

Một lượt không thu tiền vẫn có phí 1 trong dữ liệu. Không lọc `captured > 0` trước khi tính thực nhận toàn lịch sử, vì sẽ bỏ phí những lượt thất bại.

### 2.2. Đủ dữ kiện để dựng lại CSV

Có đúng 110 dòng dữ liệu, không tính header, theo thứ tự:

1. Đơn 1–80: mỗi đơn có attempt 1, captured 100, fee 1. Đơn 1–2 refunded 100; còn lại refunded 0.
2. Đơn 81–90: mỗi đơn có attempt 1 rồi attempt 2. Attempt 1 có captured/refunded 0, fee 1. Attempt 2 của 81–86 captured 100; attempt 2 của 87–90 captured 0; tất cả refunded 0, fee 1.
3. Đơn 91–100: mỗi đơn chỉ có attempt 1, captured/refunded 0, fee 1.

Quy luật này tái tạo đúng CSV của tình huống. Mã bên dưới tạo `12-payments.csv` khi tệp chưa tồn tại. Nếu đã có CSV đề bài, mã đọc và kiểm tra đúng nội dung theo thứ tự trên. Đường dẫn tham chiếu học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`; bài không cần người học có sẵn đường dẫn đó.

### 2.3. API và điểm dừng

Token A trả 80 dòng đầu, next B. Token B trả 30 dòng còn lại, next null. Lần đầu nhận A/B rồi mô phỏng dừng **sau công bố B nhưng trước lưu con trỏ kết thúc**. Lần tiếp tục vẫn yêu cầu B; cần xác minh B đã được công bố đúng rồi mới lưu hoàn tất.

Thứ tự CSV chỉ để chia trang, không quyết định phiên bản hoặc ưu tiên lượt thanh toán.

## 3. Kiến trúc và nguồn thẩm quyền

```mermaid
flowchart LR
    A[CSV 110 lượt] --> B[API giả A, B, B]
    B --> C[Kiểm tra kiểu, miền và khóa]
    C --> D[Parquet theo mã lô]
    D --> E[Đọc lại và kiểm tra]
    E --> F[Manifest được công bố]
    F --> G[Xác minh đầu ra đã công bố]
    G --> H[Lưu con trỏ tiếp theo]
    F --> I[DuckDB chỉ đọc tệp trong manifest]
```

**Manifest** là nguồn thẩm quyền của tập tệp được báo cáo. **Cursor** chỉ cho biết trang cần yêu cầu tiếp. **Mã lô A/B** giữ nguyên qua retry; **khóa lượt** là `(order_id, attempt)`. Mã attempt kỹ thuật mới không tạo một lượt nghiệp vụ mới.

Fingerprint đầu vào giúp phân biệt cùng mã lô/cùng nội dung với cùng mã lô nhưng dữ liệu đã đổi. Không chỉ kiểm tra tệp tên B có tồn tại. Đọc glob mọi Parquet trong thư mục còn có thể nhặt tệp chưa công bố hoặc bị bỏ lại sau lỗi.

| Điểm lỗi | Manifest | Cursor | Cách tiếp tục |
|---|---|---|---|
| Trước ghi B | Chỉ A | B | Đọc và xử lý B |
| Sau ghi tệp B, trước công bố | Chỉ A | B | Không tính tệp B chưa công bố; lập lại ghi/commit an toàn |
| Sau công bố B, trước cursor | A và B | B | Xác minh lô đã có, không nối thêm |
| Sau lưu kết thúc | A và B | Hoàn tất | Không gọi API thêm |

Tiến cursor trước đầu ra có thể làm mất trang khi lỗi. Ghi trước cursor tạo khả năng giao lại; giao lại phải được xử lý bằng idempotency.

## 4. Phạm vi của mô hình cục bộ

Mã dùng filesystem cục bộ và **một writer**. Nó ghi tệp tạm, flush/fsync tệp rồi `os.replace` từng tệp. Đây là mô hình phục hồi khi phần xử lý dừng tại điểm chỉ định, không phải chứng minh mọi tình huống mất điện, directory durability, mount mạng hoặc object storage.

Thay một JSON không tạo giao dịch nhiều tệp. Nhiều writer cần kiểm soát đồng thời và nguồn thẩm quyền phù hợp. Trong lakehouse thật, dùng giao thức commit bảng/catalog được hỗ trợ, không sửa transaction log bằng mẫu JSON của bài.

## 5. Mã Python tự chứa

Lưu mã thành `payments_cursor_demo.py` và chạy trong môi trường học tập có PyArrow/DuckDB:

```text
python -m pip install pyarrow duckdb
python payments_cursor_demo.py --csv 12-payments.csv --root work/payments-cursor-run-01
```

Dùng root mới cho mỗi lần diễn tập. Mã từ chối thư mục không rỗng và không xóa dữ liệu cũ. Ngoại lệ mô phỏng dừng phần capture; lần tiếp tục trong demo nạp lại cursor và manifest từ đĩa. Lệnh bên trên thực hiện cả diễn tập và resume trong cùng lần chạy chương trình.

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
METRICS = [
    "attempts", "orders", "successful_orders",
    "captured", "refunded", "fee", "net"
]
SCHEMA = pa.schema([pa.field(c, pa.int64(), nullable=False) for c in COLS])
LIMIT64 = (1 << 63) - 1


class SimulatedCrash(RuntimeError):
    pass


def fixture_rows():
    rows = []
    for order_id in range(1, 81):
        rows.append((order_id, 1, 100, 100 if order_id <= 2 else 0, 1))
    for order_id in range(81, 91):
        rows.append((order_id, 1, 0, 0, 1))
        rows.append((order_id, 2, 100 if order_id <= 86 else 0, 0, 1))
    for order_id in range(91, 101):
        rows.append((order_id, 1, 0, 0, 1))
    assert len(rows) == 110
    return rows


def validate_row(row):
    if len(row) != 5 or any(type(v) is not int for v in row):
        raise ValueError("five_integer_fields_required")
    if any(v < -LIMIT64 - 1 or v > LIMIT64 for v in row):
        raise ValueError("outside_int64")
    order_id, attempt, captured, refunded, fee = row
    if order_id <= 0 or attempt <= 0:
        raise ValueError("nonpositive_order_or_attempt")
    if min(captured, refunded, fee) < 0:
        raise ValueError("negative_money")
    if refunded > captured:
        raise ValueError("refunded_exceeds_captured")


def normalize(rows):
    by_key = {}
    for row in rows:
        row = tuple(row)
        validate_row(row)
        key = row[:2]
        if key in by_key and by_key[key] != row:
            raise ValueError(f"conflicting_payload_for_key:{key}")
        by_key[key] = row
    return [by_key[k] for k in sorted(by_key)]


def read_or_create_csv(path):
    expected = fixture_rows()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLS)
            writer.writerows(expected)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        if next(reader, None) != COLS:
            raise ValueError("unexpected_csv_header")
        rows = []
        for line_no, values in enumerate(reader, start=2):
            if len(values) != 5 or any(
                re.fullmatch(r"[+-]?[0-9]+", v) is None for v in values
            ):
                raise ValueError(f"invalid_integer_csv_record:{line_no}")
            row = tuple(int(v) for v in values)
            validate_row(row)
            rows.append(row)
    if rows != expected:
        raise ValueError("csv_differs_from_the_assigned_110_row_fixture")
    return rows


def json_bytes(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_bytes(value):
    return hashlib.sha256(value).hexdigest()


def input_fingerprint(rows):
    # Ignore transport order; retain repeated rows in the fingerprint.
    return sha256_bytes(json_bytes(sorted(tuple(r) for r in rows)))


def atomic_json(path, value):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as handle:
        handle.write(json_bytes(value))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def load_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def load_manifest(root):
    return load_json(root / "manifest.json", {"format_version": 1, "batches": {}})


def python_report(rows):
    rows = list(rows)
    return {
        "attempts": len(rows),
        "orders": len({r[0] for r in rows}),
        "successful_orders": len({r[0] for r in rows if r[2] > 0}),
        "captured": sum(r[2] for r in rows),
        "refunded": sum(r[3] for r in rows),
        "fee": sum(r[4] for r in rows),
        "net": sum(r[2] - r[3] - r[4] for r in rows),
    }


def verify_batch(root, record):
    path = root / record["file"]
    data = path.read_bytes()
    if len(data) != record["file_bytes"]:
        raise ValueError("published_file_size_mismatch")
    if sha256_bytes(data) != record["file_sha256"]:
        raise ValueError("published_file_checksum_mismatch")
    table = pq.read_table(path)
    if not table.schema.equals(SCHEMA, check_metadata=False):
        raise ValueError("published_schema_mismatch")
    rows = [tuple(item[c] for c in COLS) for item in table.to_pylist()]
    unique_rows = normalize(rows)
    if len(rows) != len(unique_rows):
        raise ValueError("published_file_contains_duplicate_key")
    if len(rows) != record["published_rows"]:
        raise ValueError("published_row_count_mismatch")
    if [list(r[:2]) for r in unique_rows] != record["keys"]:
        raise ValueError("published_key_set_mismatch")
    if python_report(unique_rows) != record["totals"]:
        raise ValueError("published_money_totals_mismatch")
    return unique_rows


def verify_manifest(root, manifest=None):
    manifest = load_manifest(root) if manifest is None else manifest
    if manifest["format_version"] != 1:
        raise ValueError("unsupported_manifest_version")
    all_rows = {}
    for batch_id, record in manifest["batches"].items():
        if record["batch_id"] != batch_id:
            raise ValueError("manifest_batch_id_mismatch")
        for row in verify_batch(root, record):
            key = row[:2]
            if key in all_rows:
                raise ValueError(f"duplicate_key_across_published_files:{key}")
            all_rows[key] = row
    return all_rows


def publish_page(root, batch_id, input_rows):
    incoming = normalize(input_rows)  # Validate before any publication.
    fingerprint = input_fingerprint(input_rows)
    manifest = load_manifest(root)
    existing = verify_manifest(root, manifest)

    if batch_id in manifest["batches"]:
        record = manifest["batches"][batch_id]
        if record["input_fingerprint"] != fingerprint:
            raise ValueError("same_batch_id_with_different_input")
        return "already_published_verified"

    new_rows = []
    for row in incoming:
        key = row[:2]
        if key in existing:
            if existing[key] != row:
                raise ValueError(f"conflicting_published_key:{key}")
        else:
            new_rows.append(row)
    if batch_id not in {"A", "B"}:
        raise ValueError("unexpected_batch_id")

    file_name = f"batch-{batch_id}.parquet"
    path = root / file_name
    temp = root / (file_name + ".tmp")
    table = pa.Table.from_pylist(
        [dict(zip(COLS, row)) for row in new_rows], schema=SCHEMA
    )
    pq.write_table(table, temp, compression="snappy")
    with temp.open("r+b") as handle:
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)
    stored = path.read_bytes()
    record = {
        "batch_id": batch_id,
        "input_fingerprint": fingerprint,
        "input_rows": len(input_rows),
        "file": file_name,
        "file_bytes": len(stored),
        "file_sha256": sha256_bytes(stored),
        "published_rows": len(new_rows),
        "keys": [list(r[:2]) for r in new_rows],
        "totals": python_report(new_rows),
    }
    verify_batch(root, record)
    manifest["batches"][batch_id] = record
    atomic_json(root / "manifest.json", manifest)
    verify_manifest(root)  # Confirm the manifest actually on disk.
    return "published_verified"


class FakeAPI:
    def __init__(self, rows):
        self.pages = {"A": (rows[:80], "B"), "B": (rows[80:], None)}
        self.calls = []

    def get_page(self, token):
        self.calls.append(token)
        if token not in self.pages:
            raise ValueError("unknown_api_token")
        rows, next_token = self.pages[token]
        return {"batch_id": token, "rows": list(rows), "next_token": next_token}


def run_capture(root, api, crash_after_b=False):
    cursor_path = root / "cursor.json"
    cursor = load_json(cursor_path, {"next_token": "A", "completed": False})
    if cursor["completed"]:
        verify_manifest(root)
        return
    token = cursor["next_token"]
    while token is not None:
        page = api.get_page(token)
        action = publish_page(root, page["batch_id"], page["rows"])
        print("page", page["batch_id"], action)
        print("report", python_report(verify_manifest(root).values()))
        if crash_after_b and page["batch_id"] == "B":
            raise SimulatedCrash("after_B_publication_before_cursor")
        next_cursor = {
            "next_token": page["next_token"],
            "completed": page["next_token"] is None,
            "confirmed_batch": page["batch_id"],
        }
        atomic_json(cursor_path, next_cursor)
        if load_json(cursor_path, None) != next_cursor:
            raise ValueError("cursor_readback_mismatch")
        token = page["next_token"]


def published_paths(root):
    manifest = load_manifest(root)
    verify_manifest(root, manifest)
    return [str(root / r["file"]) for r in manifest["batches"].values()]


def sql_literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def duckdb_report(root, profile_path=None):
    paths = published_paths(root)
    con = duckdb.connect()
    con.read_parquet(paths).create_view("payments")
    if profile_path is not None:
        con.execute("PRAGMA enable_profiling='json'")
        con.execute("PRAGMA profiling_output=" + sql_literal(profile_path))
    started = time.perf_counter()
    result = con.execute("""
        SELECT
            COUNT(*) AS attempts,
            COUNT(DISTINCT order_id) AS orders,
            COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END)
                AS successful_orders,
            COALESCE(SUM(captured), 0) AS captured,
            COALESCE(SUM(refunded), 0) AS refunded,
            COALESCE(SUM(fee), 0) AS fee,
            COALESCE(SUM(captured - refunded - fee), 0) AS net
        FROM payments
    """).fetchall()[0]
    elapsed = time.perf_counter() - started
    con.close()
    return dict(zip(METRICS, (int(v) for v in result))), elapsed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=Path("12-payments.csv"))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if root.exists() and any(root.iterdir()):
        raise ValueError("use_a_new_empty_demo_root")
    root.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    rows = read_or_create_csv(args.csv)
    api = FakeAPI(rows)
    expected_a = dict(zip(METRICS, [80, 80, 80, 8000, 200, 80, 7720]))
    expected_b = dict(zip(METRICS, [30, 20, 6, 600, 0, 30, 570]))
    expected_all = dict(zip(METRICS, [110, 100, 86, 8600, 200, 110, 8290]))
    assert python_report(rows[:80]) == expected_a
    assert python_report(rows[80:]) == expected_b

    try:
        run_capture(root, api, crash_after_b=True)
    except SimulatedCrash as exc:
        print("simulated_crash", str(exc))
    assert api.calls == ["A", "B"]
    assert load_json(root / "cursor.json", None)["next_token"] == "B"
    assert python_report(verify_manifest(root).values()) == expected_all
    before_replay = (root / "manifest.json").read_bytes()

    run_capture(root, api)
    assert api.calls == ["A", "B", "B"]
    assert load_json(root / "cursor.json", None)["completed"] is True
    assert (root / "manifest.json").read_bytes() == before_replay
    assert python_report(verify_manifest(root).values()) == expected_all
    assert len(published_paths(root)) == 2

    before_invalid = (root / "manifest.json").read_bytes()
    try:
        publish_page(root, "INVALID", [(101, 1, 100, 120, 1)])
    except ValueError as exc:
        assert str(exc) == "refunded_exceeds_captured"
        print("rejected", str(exc))
    else:
        raise AssertionError("invalid_refund_was_not_rejected")
    assert (root / "manifest.json").read_bytes() == before_invalid
    assert python_report(verify_manifest(root).values()) == expected_all

    profile_path = root / "duckdb-profile.json"
    sql_totals, query_seconds = duckdb_report(root, profile_path)
    assert sql_totals == expected_all
    print("duckdb_report", sql_totals)

    con = duckdb.connect()
    con.read_parquet(published_paths(root)).create_view("payments")
    print("projection_and_filter_plan")
    for row in con.execute("""
        EXPLAIN SELECT order_id FROM payments WHERE captured > 0
    """).fetchall():
        print(row[-1])
    con.close()

    profile = load_json(profile_path, {})
    manifest = load_manifest(root)
    published_bytes = sum(r["file_bytes"] for r in manifest["batches"].values())
    print("api_calls", api.calls)
    print("versions", {"pyarrow": pa.__version__, "duckdb": duckdb.__version__})
    print("measurement", {
        "demo_elapsed_seconds": time.perf_counter() - started,
        "duckdb_aggregate_seconds": query_seconds,
        "published_parquet_file_bytes": published_bytes,
        "duckdb_profile_total_bytes_read": profile.get("total_bytes_read"),
    })


if __name__ == "__main__":
    main()
```

Mã là vật liệu để người học thực thi. Thời gian, kích thước Parquet, kế hoạch và profile phải lấy từ lần chạy thực; bài viết không giả định đã đo các giá trị đó trên máy người học.

## 6. Phân tích giao thức A, B, B

### 6.1. Xác nhận đầu ra trước cursor

Sau A, Parquet được đọc lại và kiểm tra schema, khóa, tổng tiền, checksum. Manifest được công bố rồi đọc lại cùng các tệp nó tham chiếu. Chỉ sau đó cursor mới thành B.

Sau B, mã ném ngoại lệ mô phỏng trước khi cursor được lưu hoàn tất. Manifest có A/B và báo cáo đã đủ 110 lượt, nhưng client vẫn cần B. Hai trạng thái khác nhau tạm thời có một đường phục hồi rõ ràng.

Khi B được giao lại, hàm thấy cùng mã lô/cùng fingerprint và kiểm tra đầu ra đã công bố. Nó không ghi Parquet B thứ hai, không sửa manifest, rồi mới lưu cursor hoàn tất. Cần cả fingerprint lẫn xác minh tệp; chỉ tên B hoặc status trong bộ nhớ không đủ.

### 6.2. Tính idempotent theo grain

Cùng khóa lượt/cùng payload không tạo lượt mới; khác payload bị báo lỗi. Capture ID không thay thế khóa lượt vì một sự kiện có thể được giao lại trong một lô khác.

Fixture chính không có khóa chồng giữa A và B. Vì vậy số dòng mới được công bố của mỗi batch bằng số dòng input riêng của nó. Trong trường hợp tổng quát có chồng xuyên lô, cần tách `input_rows` với `published_rows`, như mã đã làm.

Manifest giữ tập khóa và tổng tiền của phần thực sự được công bố. Raw hoặc log attempt có thể giữ nhiều lần nhận hơn; chúng không được cộng như các lượt nghiệp vụ mới.

### 6.3. Các bất biến sau replay

```text
API calls = A, B, B
Batches trong manifest = A, B
Tệp được manifest tham chiếu = 2
Lượt duy nhất = 110
Đơn = 100
Đơn đã thu = 86
Thực nhận = 8.290
```

Đây là bảo đảm trong mô hình một writer và fixture của bài. Một dấu COMMITTED ở ledger riêng không tự tạo bảo đảm nếu dữ liệu chưa có hoặc bị đổi ngoài giao thức.

## 7. Bảng số liệu đối chiếu

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

B có 20 mã đơn 81–100 và 30 lượt. Chỉ các đơn 81–86 có captured dương nên B có 6 đơn đã thu. A có 80 đơn đã thu, bao gồm cả 1 và 2 đã hoàn. Toàn bộ là `80 + 6 = 86`.

Phí của tất cả 110 lượt là 110:

```text
8.600 - 200 - 110 = 8.290
```

Nếu sau replay có 140 lượt hoặc net tăng thêm 570, cần kiểm tra tập tệp đọc và grain. `COUNT(DISTINCT order_id)` có thể che số dòng tăng ở một chỉ số nhưng không sửa tổng tiền đã cộng lặp.

## 8. Kế hoạch truy vấn và ranh giới phép đo

Query cần xem kế hoạch:

```sql
EXPLAIN
SELECT order_id
FROM payments
WHERE captured > 0;
```

`order_id` được trả, `captured` cần cho điều kiện; `attempt`, `refunded`, `fee` không cần cho query này. Cách thể hiện projection/filter tùy phiên bản DuckDB. Không nói chỉ đọc một cột chỉ vì SELECT có một cột: cột lọc vẫn phải được đánh giá qua dữ liệu hoặc metadata.

Parquet có thể hỗ trợ column pruning và bỏ nhóm dữ liệu nhờ thống kê theo reader. Hai tệp A/B đều có captured dương, nên điều kiện này không tự chứng minh bỏ được toàn bộ một tệp. Fixture nhỏ cũng không chứng minh hiệu năng ở quy mô lớn.

| Số đo mã in ra | Nghĩa |
|---|---|
| `demo_elapsed_seconds` | Thời gian của demo theo phạm vi mã đo |
| `duckdb_aggregate_seconds` | Thời gian execute/fetch query tổng hợp trong hàm |
| `published_parquet_file_bytes` | Tổng kích thước tệp trong manifest |
| `duckdb_profile_total_bytes_read` | Metric do profiler phiên bản đang dùng xuất, nếu có |

Kích thước tệp không tự bằng byte vật lý query đọc. Cache, đọc phạm vi và định nghĩa profiler có ranh giới riêng. Nếu profile không cung cấp `total_bytes_read`, mã in null: ghi rõ metric không có cùng phiên bản, dùng phương tiện đo phù hợp nếu yêu cầu nghiệm thu cần byte vật lý; không thay bằng số đoán.

Giá trị profile bằng 0 cũng cần giải thích theo cache và định nghĩa metric, không suy query không dùng dữ liệu. Các lần xác minh checksum/Parquet tạo I/O ngoài phạm vi query được profile. Khi nộp, ghi lệnh, phiên bản, phạm vi đo và điều kiện cache ảnh hưởng.

## 9. Dựng lại vào thư mục khác và đối chiếu hai chiều

Chạy lại toàn bộ demo với root mới:

```text
python payments_cursor_demo.py --csv 12-payments.csv --root work/payments-cursor-run-02
```

Không chỉ so net 8.290. Đọc đúng danh sách tệp từng manifest, tạo hai view DuckDB `run1` và `run2` bằng `read_parquet`, rồi so cả năm cột:

```sql
SELECT order_id, attempt, captured, refunded, fee FROM run1
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM run2;

SELECT order_id, attempt, captured, refunded, fee FROM run2
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM run1;
```

Cả hai kết quả phải rỗng, **đồng thời** từng bên duy nhất theo `(order_id, attempt)`. `EXCEPT` theo tập không tự phát hiện mọi khác biệt multiplicity nếu bỏ kiểm tra bản sao.

Checksum Parquet giữa hai root không nhất thiết là điều kiện nghiệp vụ phải bằng nhau: metadata hoặc phiên bản writer có thể thay byte dù giá trị tương đương. Trọng tâm là cùng tập khóa cùng captured/refunded/fee theo hợp đồng.

Muốn có một đoạn đối chiếu tự chạy sau hai lần dựng, lưu phần dưới vào cùng module hoặc một script học tập có thể import các hàm đã khai báo:

```python
def compare_published_roots(root1, root2):
    con = duckdb.connect()
    con.read_parquet(published_paths(root1)).create_view("run1")
    con.read_parquet(published_paths(root2)).create_view("run2")
    fields = "order_id, attempt, captured, refunded, fee"
    left = con.execute(
        f"SELECT {fields} FROM run1 EXCEPT SELECT {fields} FROM run2"
    ).fetchall()
    right = con.execute(
        f"SELECT {fields} FROM run2 EXCEPT SELECT {fields} FROM run1"
    ).fetchall()
    assert left == [] and right == []
    for view in ("run1", "run2"):
        duplicates = con.execute(f"""
            SELECT order_id, attempt
            FROM {view}
            GROUP BY order_id, attempt
            HAVING COUNT(*) <> 1
        """).fetchall()
        assert duplicates == []
    con.close()
    return {"left_minus_right": left, "right_minus_left": right}
```

Tên view trong hàm là hai hằng nội bộ, không lấy từ đầu vào tùy ý. Các đường tệp vẫn do manifest của từng root đã được xác minh cung cấp.

## 10. Dòng sai và xung đột khóa

### 10.1. Dòng sai được giao

```csv
101,1,100,120,1
```

Lý do loại là **refunded 120 vượt captured 100**. Mã kiểm tra trước khi tạo tệp hoặc thêm bản công bố; manifest và báo cáo hợp lệ phải giữ nguyên. Ngay cả root có ba đơn hoặc các lần retry khác, dòng sai này là ca độc lập, không được đưa vào tổng hợp hợp lệ.

Một lượt captured 0, refunded 0, fee 1 trong CSV gốc vẫn hợp lệ theo hợp đồng. Net âm của lượt thất bại không tự là lỗi, vì đề cho phép phí trong lượt không thu tiền.

### 10.2. Cùng khóa khác giá trị

Nếu nhận `(81,2,100,0,2)` sau khi đã công bố `(81,2,100,0,1)`, từng dòng đều có tiền không âm nhưng fee khác trên cùng khóa. Cần báo xung đột, không tự giữ một bên bằng `DISTINCT`, `MIN(fee)` hay thứ tự đến.

Nếu nguồn muốn sửa lượt, phải thêm giao thức phiên bản/định danh sửa và quy tắc hiệu lực. Hợp đồng khóa bất biến của bài không tự cho phép một payload khác ghi đè.

## 11. Diễn tập mất riêng lượt thứ hai của đơn 81

Nhánh sự cố của tình huống chỉ bỏ **`(81,2)`**, không bỏ cả đơn 81. Có thể tạo view để điều tra mà không sửa tệp đã công bố:

```sql
CREATE VIEW damaged AS
SELECT *
FROM payments
WHERE NOT (order_id = 81 AND attempt = 2);
```

Báo cáo từ `damaged` phải là:

| Lượt | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---:|---:|---:|---:|---:|---:|---:|
| 109 | 100 | 85 | 8.500 | 200 | 109 | 8.191 |

Đơn 81 vẫn có attempt 1 nên số đơn vẫn 100. Nhưng attempt 1 captured 0; mất attempt 2 làm đơn này không còn lượt captured dương, nên đơn đã thu giảm 1.

Lượt mất đóng góp `100 - 0 - 1 = 99`, do đó `8.290 - 99 = 8.191`. Không trừ 100 mà quên phí của lượt cũng bị bỏ khỏi tổng.

Bảng kiểm soát cần giữ tập khóa kỳ vọng từ ranh giới trước lỗi hoặc nguồn đáng tin. Ví dụ, tạo `expected_keys` từ fixture đã được xác nhận độc lập với view mất dữ liệu, rồi:

```sql
SELECT order_id, attempt FROM expected_keys
EXCEPT
SELECT order_id, attempt FROM damaged;
```

Kết quả chỉ `(81,2)`. Sau đó đọc lại đúng lượt từ capture/nguồn hợp lệ, xây đầu ra sửa bằng phiên bản mới hoặc thay phạm vi có kiểm chứng, đối soát hai chiều và tổng lại. Không sửa tệp Parquet rồi giữ nguyên checksum/manifest cũ.

Nếu manifest cũng được tạo từ dữ liệu đã mất lượt, nó không tự là bằng chứng độc lập phát hiện thiếu. Checksum/số dòng trong mã phát hiện thay tệp so manifest cũ; đối soát nguồn phát hiện một dạng đầy đủ khác. Cần biết từng bằng chứng bảo vệ ranh giới nào.

## 12. Từ mô hình học tập đến vận hành

### 12.1. Danh sách tệp và bảng kiểm soát

Manifest giữ mã lô, fingerprint, tệp, checksum, số dòng, tập khóa và tổng từng khoản tiền. Ở quy mô lớn, toàn bộ khóa trong một JSON có thể không phù hợp; có thể chuyển sang bảng kiểm soát hoặc manifest nhiều cấp được quản lý.

Không bỏ bằng chứng chỉ vì biểu diễn JSON nhỏ không mở rộng. Chọn nơi lưu có quyền, truy vấn theo phạm vi và khả năng đối soát phù hợp.

### 12.2. Đồng thời và nguồn thẩm quyền

Hai writer cùng đọc một manifest rồi thay nó có thể làm một bên mất bản công bố của bên kia. Bài chỉ dùng một writer. Sản xuất cần khóa/fencing, cập nhật có điều kiện, ràng buộc hoặc giao thức commit bảng phù hợp.

Một transaction log của bảng không tự kéo cursor ở hệ khác vào cùng transaction. Cần tra commit, retry idempotent hoặc một cơ chế điều hòa có thể phục hồi, dựa trên giao diện nền tảng thực tế.

### 12.3. Công cụ và DataOps

Spark có thể xử lý phân tán các capture đã công bố. Không để các task tự gọi API ngoài quy tắc cursor/quota. dbt có thể dựng báo cáo từ bảng lượt đã có grain rõ; không chọn duy nhất attempt cuối của mỗi đơn nếu chỉ số cần tổng phí/thu/hoàn toàn lịch sử lượt.

Bộ điều phối giữ ý định capture qua retry. DataOps quản lý phiên bản mã, schema, cấu hình, kiểm tra và runbook. Lineage nối báo cáo với lô/tệp và logic, giúp tìm đúng phạm vi khi có xung đột hoặc thiếu lượt.

Các số đo retry, bản giao lại, cursor chờ, lỗi đối soát và tuổi dữ liệu cần có chủ sở hữu. Một lần B được giao lại bình thường khác một lần cùng batch ID nhưng payload đổi; metric và mã lỗi cần giữ được khác biệt.

## 13. Bài tự làm và hồ sơ nộp

Trước khi đối chiếu, hãy:

1. Dự đoán cursor và manifest ngay sau điểm dừng B.
2. Giải thích vì sao B được gọi lại dù báo cáo đã có đủ dữ liệu.
3. Nêu điều phải xác minh trước khi coi một B là lô đã xử lý.
4. Tính riêng B và A/B: lượt, đơn, đơn đã thu, thu, hoàn, phí và thực nhận.
5. Dựng hai root mới, so từng khóa cùng cả ba khoản tiền theo hai chiều.
6. Thử riêng dòng sai, giữ nguyên kết quả hợp lệ.
7. Mô phỏng mất `(81,2)`, tìm khóa từ bảng kiểm soát và mô tả/triển khai bản công bố sửa.
8. Nộp lệnh chạy, sơ đồ, manifest, report/plan, báo cáo sai lệch, thời gian và dung lượng đọc thực tế.

### Tự đối chiếu

Ngay sau crash, cursor B, manifest A/B. Replay phải xác minh fingerprint cùng ý định, tệp tồn tại/đọc được, checksum, schema, khóa và tổng trước khi lưu hoàn tất. API A/B/B; manifest có hai batch và hai tệp được công bố.

Sau replay vẫn 110 lượt, 100 đơn, 86 đơn đã thu, captured 8.600, refunded 200, fee 110, net 8.290. Hai chiều so dữ liệu giữa hai root rỗng, từng bên duy nhất theo khóa.

Dòng sai bị loại vì refunded vượt captured, không đổi đầu ra hợp lệ. Ca mất `(81,2)` có 109 lượt, 100 đơn, 85 đơn đã thu và net 8.191. Sau sửa, tập khóa và mọi chỉ số phải trở về giá trị đúng.

Thời gian và byte phải do lần chạy sinh ra. Ghi phiên bản, phạm vi metric và điều kiện cache; không tự điền số của một môi trường chưa thực thi hoặc đồng nhất kích thước tệp với byte vật lý của query.

## 14. Câu hỏi tự kiểm tra

- Nếu cursor kết thúc được lưu trước manifest B, lỗi nào có thể làm mất 30 lượt?
- Tệp B tồn tại nhưng chưa thuộc manifest có được report đọc không?
- Vì sao cùng mã B chưa đủ khi nguồn có thể gửi bản sửa khác nội dung?
- Khóa lượt và mã đơn khác nhau thế nào khi chống trùng?
- Vì sao lọc captured dương đúng cho số đơn đã thu nhưng sai khi đặt trước tổng phí toàn lịch sử?
- Cơ chế một writer cục bộ phải được thay bằng bảo đảm nào khi mở rộng theo kiến trúc thực tế?

Lưu con trỏ sau xác nhận đầu ra tạo đường phục hồi khi trang được giao lại. Khi manifest, khóa lượt và phép kiểm tra giữ cùng hợp đồng, A/B/B vẫn tạo một tập dữ liệu nghiệp vụ đúng; nhóm chứng minh điều đó bằng trạng thái đã công bố, đối chiếu khóa và các tổng tiền.
