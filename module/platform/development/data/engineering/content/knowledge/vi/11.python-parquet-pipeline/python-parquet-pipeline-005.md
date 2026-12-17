# Truy vấn trực tiếp các tệp Parquet bằng DuckDB và so sánh kết quả với bộ đọc Python

Một truy vấn DuckDB có thể đọc Parquet trực tiếp mà không cần nạp trước vào một bảng lưu trữ của DuckDB. Điều đó thuận tiện để phân tích, nhưng không tự giải quyết việc chọn tệp: nếu đọc cả bản gốc và bản phát lại của một trang, tổng tiền vẫn bị cộng trùng. Cần xác định tập dữ liệu đã được công bố rồi đối chiếu cả khóa lẫn giá trị.

Bài học dùng tình huống **`doi-soat-thanh-toan` — Từ CSV đến Parquet và đối soát tiền thực nhận**. Python với PyArrow tạo một cách đọc tham chiếu; DuckDB cung cấp cách truy vấn SQL độc lập trên cùng danh sách tệp. Mục tiêu là kiểm chứng báo cáo khi trang B được phát lại, hiểu kế hoạch chọn cột/lọc và giữ bằng chứng khi phát hiện thiếu một lượt thanh toán.

Trong Data Engineering, đây là bước kiểm soát đầu vào và phép biến đổi trước khi công bố dữ liệu cho kho dữ liệu hoặc lakehouse. Các mô hình dbt, job Spark, bộ điều phối, lineage và DataOps cần giữ cùng grain và cùng phạm vi tệp; tên công cụ không thay thế hợp đồng đó.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Đọc đúng danh sách Parquet trong manifest bằng PyArrow và DuckDB.
- Tính số lượt, số đơn, số đơn đã thu và tiền thực nhận theo đúng hợp đồng.
- So kết quả tổng hợp và dữ liệu chi tiết, không để các lỗi bù nhau bị che.
- Chứng minh phát lại B không tạo thêm lượt hoặc thêm phí.
- Đọc `EXPLAIN` cho truy vấn chỉ trả mã đơn với điều kiện captured dương.
- Ghi thời gian và dung lượng theo ranh giới metric thực sự được đo.

## 2. Dữ kiện cần dùng

### 2.1. Grain và quy tắc

Tệp `12-payments.csv` có header:

```csv
order_id,attempt,captured,refunded,fee
```

Năm cột là số nguyên. `order_id` và `attempt` phải dương; ba khoản tiền không âm, cùng đơn vị; `refunded <= captured`. Mỗi cặp **`(order_id, attempt)`** nhận diện một lượt. Cùng khóa mà khác captured, refunded hoặc fee phải được báo đối soát.

Đề không đặt tên loại tiền; bài giữ nguyên đơn vị, không tự đổi thành VND. Thực nhận là tổng của **mọi lượt**:

```text
captured - refunded - fee
```

Một đơn được tính là đã thu khi có ít nhất một lượt `captured > 0`, kể cả đã hoàn toàn bộ. Hai đơn đầu có captured 100 và refunded 100 nên vẫn là đơn đã thu.

Không lọc lượt thất bại trước khi cộng phí: trong bộ dữ liệu, lượt captured 0 vẫn có fee 1. Giá trị thực nhận âm của một lượt như vậy không vi phạm hợp đồng đã cho.

### 2.2. Dữ liệu đủ để tái tạo fixture

110 dòng, không tính header, có thứ tự:

1. Đơn 1–80: attempt 1, captured 100, fee 1; đơn 1–2 refunded 100, còn lại refunded 0.
2. Đơn 81–90: attempt 1 rồi 2; attempt 1 captured/refunded 0; attempt 2 captured 100 với đơn 81–86, captured 0 với 87–90. Mọi lượt refunded 0 và fee 1.
3. Đơn 91–100: chỉ attempt 1, captured/refunded 0, fee 1.

Quy luật trên dựng đúng CSV được giao, không thêm giả định về các đơn khác. Mã thực hành có thể tạo tệp khi chưa có; nếu đã có CSV đề, nó kiểm tra nội dung và thứ tự với fixture. Đường tham chiếu trong kho học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`; người học không cần có sẵn đường dẫn đó.

Trang A là 80 dòng đầu, B là 30 dòng còn lại. Thứ tự tệp chỉ để chia trang, không quyết định lần thử nào được phép giữ. Bài này tập trung **đọc đầu ra đã công bố và đối chiếu**. Mã setup minh họa A/B/B bằng định danh batch ổn định; không triển khai lại toàn bộ giao thức cursor. Điểm lỗi của tình huống giải thích vì sao B có thể được giao lại: đầu ra B đã công bố nhưng cursor chưa được lưu.

## 3. Tập tệp được công bố là phạm vi query

```mermaid
flowchart LR
    A[CSV 110 lượt] --> B[Trang A 80, B 30, phát lại B]
    B --> C[Kiểm tra khóa, miền và nội dung batch]
    C --> D[Parquet A/B và manifest]
    D --> E[PyArrow đọc các tệp trong manifest]
    D --> F[DuckDB đọc cùng danh sách]
    E --> G[Đối chiếu khóa, tiền và chỉ số]
    F --> G
    F --> H[EXPLAIN và profile truy vấn]
```

Manifest giữ mã lô, fingerprint input, tên tệp, checksum, số dòng, tập khóa và tổng ba khoản tiền. Reader chỉ dùng danh sách đó. Một tệp `.tmp`, bản thử hoặc tệp chưa được manifest tham chiếu không tự thuộc tập báo cáo.

Không dùng glob toàn thư mục rồi kỳ vọng `DISTINCT` sửa mọi bản sao. `DISTINCT order_id` có thể làm số đơn trông đúng trong khi captured và fee vẫn bị cộng lặp.

Trước khi chạy SQL, cần xác minh manifest và các tệp. Việc hai engine đọc cùng danh sách không chứng minh danh sách đã đầy đủ so nguồn; bảng kiểm soát fixture cung cấp một tham chiếu khác cho bài này.

## 4. Mô hình thực hành và giới hạn

Mã dùng một writer và filesystem cục bộ trong một thư mục thử mới. Nó ghi tệp tạm rồi thay từng tệp qua `os.replace`, có flush/fsync tệp. Đây là setup có kiểm soát, không phải một giao thức giao dịch phân tán hoặc chứng minh mọi kịch bản mất điện và directory durability.

Trong lakehouse thật, công bố và sửa dữ liệu phải dùng giao thức bảng/catalog được hỗ trợ. Nhiều writer cùng sửa manifest JSON không có khóa hoặc điều kiện commit có thể làm mất cập nhật.

Phần đọc giữ schema rõ với năm cột int64 và kiểm tra miền. Tổng trong Python dùng số nguyên; truy vấn DuckDB chuyển các biểu thức tiền sang `HUGEINT` trước tổng để không dựa vào kiểu số thực. Khả năng và giới hạn trên nền tảng khác phải được kiểm chứng riêng.

## 5. Mã dựng dữ liệu, đọc và đối soát

Lưu khối mã thành `payments_duckdb_compare.py`, rồi chạy trong môi trường học tập:

```text
python -m pip install pyarrow duckdb
python payments_duckdb_compare.py --csv 12-payments.csv --root work/payments-query-run-01
```

Dùng root mới cho mỗi lần chạy; mã từ chối root không rỗng và không xóa dữ liệu cũ. Phiên bản thư viện được in trong kết quả. Các thông số thời gian, byte và kế hoạch phải lấy từ lần chạy thực; bài không giả định đã thực thi mã trên máy người học.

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
NAMES = ["attempts", "orders", "successful_orders",
         "captured", "refunded", "fee", "net"]
SCHEMA = pa.schema([pa.field(c, pa.int64(), nullable=False) for c in COLS])
EXPECTED = dict(zip(NAMES, [110, 100, 86, 8600, 200, 110, 8290]))


def fixture():
    rows = [(i, 1, 100, 100 if i <= 2 else 0, 1) for i in range(1, 81)]
    for i in range(81, 91):
        rows += [(i, 1, 0, 0, 1), (i, 2, 100 if i <= 86 else 0, 0, 1)]
    rows += [(i, 1, 0, 0, 1) for i in range(91, 101)]
    assert len(rows) == 110
    return rows


def unique_rows(rows):
    values = {}
    for row in rows:
        row = tuple(row)
        if len(row) != 5 or any(type(v) is not int for v in row):
            raise ValueError("five_integer_fields_required")
        if any(v < -(1 << 63) or v > (1 << 63) - 1 for v in row):
            raise ValueError("outside_int64")
        if row[0] <= 0 or row[1] <= 0:
            raise ValueError("nonpositive_order_or_attempt")
        if min(row[2:]) < 0:
            raise ValueError("negative_money")
        if row[3] > row[2]:
            raise ValueError("refunded_exceeds_captured")
        key = row[:2]
        if key in values and values[key] != row:
            raise ValueError(f"conflicting_payload:{key}")
        values[key] = row
    return [values[k] for k in sorted(values)]


def report_python(rows):
    rows = list(rows)
    return dict(zip(NAMES, [
        len(rows), len({r[0] for r in rows}),
        len({r[0] for r in rows if r[2] > 0}),
        sum(r[2] for r in rows), sum(r[3] for r in rows),
        sum(r[4] for r in rows), sum(r[2] - r[3] - r[4] for r in rows)
    ]))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_json(path, value):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as handle:
        handle.write(canonical(value))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def read_csv_fixture(path):
    expected = fixture()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLS)
            writer.writerows(expected)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        if next(reader, None) != COLS:
            raise ValueError("wrong_header")
        rows = []
        for fields in reader:
            if len(fields) != 5 or any(
                re.fullmatch(r"[+-]?[0-9]+", v) is None for v in fields
            ):
                raise ValueError("invalid_integer_csv_record")
            rows.append(tuple(int(v) for v in fields))
    unique_rows(rows)  # Validate without changing transport order.
    if rows != expected:
        raise ValueError("csv_differs_from_the_assigned_fixture")
    return rows


def read_manifest(root):
    return json.loads((root / "manifest.json").read_text(encoding="utf-8"))


def read_python(root):
    manifest = read_manifest(root)
    all_rows = []
    for batch in manifest["batches"]:
        path = root / batch["file"]
        data = path.read_bytes()
        if len(data) != batch["file_bytes"] or digest(data) != batch["sha256"]:
            raise ValueError("published_bytes_do_not_match_manifest")
        table = pq.ParquetFile(path).read()
        if not table.schema.equals(SCHEMA, check_metadata=False):
            raise ValueError("unexpected_parquet_schema")
        rows = [tuple(r[c] for c in COLS) for r in table.to_pylist()]
        normalized = unique_rows(rows)
        if len(normalized) != len(rows):
            raise ValueError("duplicate_key_inside_published_file")
        if len(rows) != batch["row_count"]:
            raise ValueError("row_count_mismatch")
        if [list(r[:2]) for r in normalized] != batch["keys"]:
            raise ValueError("key_set_mismatch")
        if report_python(rows) != batch["totals"]:
            raise ValueError("control_totals_mismatch")
        all_rows += rows
    normalized = unique_rows(all_rows)
    if len(normalized) != len(all_rows):
        raise ValueError("duplicate_key_across_published_files")
    return normalized


def published_paths(root):
    return [str(root / b["file"]) for b in read_manifest(root)["batches"]]


def prepare(root, rows, page_order):
    root.mkdir(parents=True, exist_ok=False)
    pages = {"A": rows[:80], "B": rows[80:]}
    manifest = {"format_version": 1, "batches": []}
    atomic_json(root / "manifest.json", manifest)
    for batch_id in page_order:
        page = pages[batch_id]
        normalized = unique_rows(page)
        fingerprint = digest(canonical(sorted(page)))
        previous = next((b for b in manifest["batches"]
                         if b["batch_id"] == batch_id), None)
        if previous is not None:
            if previous["input_fingerprint"] != fingerprint:
                raise ValueError("same_batch_id_different_input")
            read_python(root)  # Verify already-published output before skipping.
            print("replayed_batch_verified", batch_id)
            continue
        existing = {r[:2]: r for r in read_python(root)}
        if any(r[:2] in existing for r in normalized):
            raise ValueError("fixture_pages_must_not_overlap")
        path = root / f"batch-{batch_id}.parquet"
        temp = path.with_suffix(".parquet.tmp")
        table = pa.Table.from_pylist(
            [dict(zip(COLS, r)) for r in normalized], schema=SCHEMA
        )
        pq.write_table(table, temp, compression="snappy")
        with temp.open("r+b") as handle:
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        stored = path.read_bytes()
        batch = {
            "batch_id": batch_id, "input_fingerprint": fingerprint,
            "file": path.name, "file_bytes": len(stored),
            "sha256": digest(stored), "row_count": len(normalized),
            "keys": [list(r[:2]) for r in normalized],
            "totals": report_python(normalized)
        }
        # Read/validate the candidate before adding it to the authoritative list.
        reread = pq.ParquetFile(path).read()
        got = [tuple(r[c] for c in COLS) for r in reread.to_pylist()]
        if unique_rows(got) != normalized or len(got) != len(normalized):
            raise ValueError("candidate_readback_mismatch")
        manifest["batches"].append(batch)
        atomic_json(root / "manifest.json", manifest)
        read_python(root)
    return manifest


REPORT_SQL = """
SELECT
    COUNT(*) AS attempts,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END)
        AS successful_orders,
    COALESCE(SUM(CAST(captured AS HUGEINT)), 0) AS captured,
    COALESCE(SUM(CAST(refunded AS HUGEINT)), 0) AS refunded,
    COALESCE(SUM(CAST(fee AS HUGEINT)), 0) AS fee,
    COALESCE(SUM(CAST(captured AS HUGEINT) - refunded - fee), 0) AS net
FROM {view}
"""


def report_sql(con, view):
    if view not in {"payments", "damaged", "repaired", "expected"}:
        raise ValueError("unapproved_internal_view_name")
    row = con.execute(REPORT_SQL.format(view=view)).fetchall()[0]
    return dict(zip(NAMES, (int(v) for v in row)))


def compare_views(con, left, right):
    if left not in {"run1", "repaired"} or right not in {"run2", "expected"}:
        raise ValueError("unapproved_comparison")
    fields = ", ".join(COLS)
    for view in (left, right):
        duplicates = con.execute(f"""
            SELECT order_id, attempt FROM {view}
            GROUP BY order_id, attempt HAVING COUNT(*) <> 1
        """).fetchall()
        if duplicates:
            raise ValueError(f"nonunique_comparison_input:{view}")
    left_only = con.execute(
        f"SELECT {fields} FROM {left} EXCEPT SELECT {fields} FROM {right}"
    ).fetchall()
    right_only = con.execute(
        f"SELECT {fields} FROM {right} EXCEPT SELECT {fields} FROM {left}"
    ).fetchall()
    assert left_only == [] and right_only == []
    return {"left_minus_right": left_only, "right_minus_left": right_only}


def profile_query(paths, query, profile_path):
    con = duckdb.connect()
    con.read_parquet(paths).create_view("payments")
    con.execute("PRAGMA enable_profiling='json'")
    literal = str(profile_path).replace("'", "''")
    con.execute("PRAGMA profiling_output='" + literal + "'")
    started = time.perf_counter()
    result = con.execute(query).fetchall()
    elapsed = time.perf_counter() - started
    con.execute("PRAGMA disable_profiling")
    con.close()
    profile = {}
    if profile_path.exists():
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    return result, {
        "execute_and_fetch_seconds": elapsed,
        "profile_total_bytes_read": profile.get("total_bytes_read"),
        "profile_path": str(profile_path)
    }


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
    rows = read_csv_fixture(args.csv)
    assert report_python(rows[:80]) == dict(zip(
        NAMES, [80, 80, 80, 8000, 200, 80, 7720]))
    assert report_python(rows[80:]) == dict(zip(
        NAMES, [30, 20, 6, 600, 0, 30, 570]))

    run1, run2 = root / "run1", root / "run2"
    prepare(run1, rows, ["A", "B", "B"])
    prepare(run2, rows, ["A", "B"])
    assert len(read_manifest(run1)["batches"]) == 2

    python_started = time.perf_counter()
    python_rows = read_python(run1)
    python_seconds = time.perf_counter() - python_started
    py_totals = report_python(python_rows)
    assert py_totals == EXPECTED
    assert python_rows == unique_rows(rows)

    paths1, paths2 = published_paths(run1), published_paths(run2)
    con = duckdb.connect()
    con.read_parquet(paths1).create_view("payments")
    sql_totals = report_sql(con, "payments")
    assert sql_totals == py_totals
    print("python_report", py_totals)
    print("duckdb_report", sql_totals)

    # Compare two independently built published datasets, including all money.
    con.read_parquet(paths1).create_view("run1")
    con.read_parquet(paths2).create_view("run2")
    print("rebuild_comparison", compare_views(con, "run1", "run2"))

    # An independent expected relation comes from the assigned source fixture.
    expected_table = pa.Table.from_pylist(
        [dict(zip(COLS, r)) for r in rows], schema=SCHEMA)
    con.register("expected", expected_table)
    con.execute("""
        CREATE VIEW damaged AS SELECT * FROM payments
        WHERE NOT (order_id = 81 AND attempt = 2)
    """)
    damaged_report = report_sql(con, "damaged")
    assert damaged_report == dict(zip(
        NAMES, [109, 100, 85, 8500, 200, 109, 8191]))
    missing = con.execute("""
        SELECT order_id, attempt FROM expected
        EXCEPT SELECT order_id, attempt FROM damaged
    """).fetchall()
    assert missing == [(81, 2)]
    print("damaged_report", damaged_report, "missing_keys", missing)

    # Read-only repair candidate; do not overwrite already-published Parquet.
    con.execute("""
        CREATE VIEW repaired AS
        SELECT * FROM damaged
        UNION ALL
        SELECT order_id, attempt, captured, refunded, fee FROM expected
        WHERE order_id = 81 AND attempt = 2
    """)
    assert report_sql(con, "repaired") == EXPECTED
    print("repair_comparison", compare_views(con, "repaired", "expected"))

    print("projection_filter_plan")
    for row in con.execute("""
        EXPLAIN SELECT order_id FROM payments WHERE captured > 0
    """).fetchall():
        print(row[-1])
    con.close()

    before_invalid = (run1 / "manifest.json").read_bytes()
    try:
        unique_rows([(101, 1, 100, 120, 1)])
    except ValueError as exc:
        assert str(exc) == "refunded_exceeds_captured"
        print("invalid_row_rejected", str(exc))
    else:
        raise AssertionError("invalid_row_not_rejected")
    assert (run1 / "manifest.json").read_bytes() == before_invalid
    assert report_python(read_python(run1)) == EXPECTED

    aggregate_rows, aggregate_measure = profile_query(
        paths1, REPORT_SQL.format(view="payments"), root / "aggregate-profile.json")
    projection_rows, projection_measure = profile_query(
        paths1, "SELECT order_id FROM payments WHERE captured > 0",
        root / "projection-profile.json")
    assert tuple(int(v) for v in aggregate_rows[0]) == tuple(EXPECTED[n] for n in NAMES)
    assert len(projection_rows) == 86  # Fixture has one captured-positive attempt/order.
    file_bytes = sum(b["file_bytes"] for b in read_manifest(run1)["batches"])
    print("measurements", {
        "python_verify_and_read_seconds": python_seconds,
        "aggregate": aggregate_measure,
        "projection": projection_measure,
        "published_parquet_file_bytes": file_bytes,
        "demo_seconds": time.perf_counter() - started
    })
    print("versions", {"pyarrow": pa.__version__, "duckdb": duckdb.__version__})


if __name__ == "__main__":
    main()
```

Setup chỉ chấp nhận A/B không chồng khóa, đúng fixture; nó từ chối một batch khác chồng khóa thay vì tự thiết kế cách hợp nhất tổng quát. Replay cùng mã B được xác nhận bằng fingerprint và kiểm tra đầu ra. Khi mở rộng nguồn, cần hợp đồng chống trùng xuyên batch hoặc cơ chế sự kiện riêng phù hợp, không mặc định setup nhỏ đã hỗ trợ mọi loại giao nhận.

Lần resume cursor của toàn tình huống cần dùng manifest làm bằng chứng B đã công bố trước khi lưu next token null. Mã bài này kiểm tra hiệu ứng dữ liệu sau A/B/B; nó không tự chứng minh một triển khai cursor khác ghi đúng thứ tự.

## 6. Đọc trực tiếp Parquet bằng DuckDB có nghĩa gì?

### 6.1. Một relation trên tập tệp

Phần cốt lõi là:

```python
con = duckdb.connect()
con.read_parquet(published_file_list).create_view("payments")
```

`published_file_list` là danh sách cụ thể từ manifest đã xác minh. View cho phép truy vấn SQL; đoạn này không sao chép tất cả các dòng vào một bảng DuckDB lưu bền. Quá trình bind, đọc metadata và query vẫn có công việc thật, không có nghĩa không dùng bộ nhớ, I/O hoặc cache.

Nếu dùng tham số hoặc đường dẫn trong SQL trực tiếp, phải truyền/quote đúng qua giao diện của thư viện. Không ghép tùy ý đầu vào người dùng vào câu SQL. Mã chỉ tạo tên view cố định và dùng API danh sách đường dẫn.

### 6.2. Schema phải đồng nhất theo hợp đồng

Hai tệp có năm cột int64 không null theo schema của bài. PyArrow đọc từng tệp và kiểm tra kiểu trước khi DuckDB nhận danh sách. Một tệp thiếu cột hoặc đổi decimal/timestamp cần chính sách tương thích riêng; không tự bật hợp nhất schema rồi coi dữ liệu đã cùng nghĩa.

Không dùng suy luận tự động như bằng chứng giá trị không âm hoặc refunded không vượt captured. Đó là quy tắc miền được kiểm tra trong Python và cần bảo vệ ở ranh giới công bố.

### 6.3. PyArrow và Python thực hiện hai vai trò

PyArrow giải mã Parquet thành cột/bản ghi; Python kiểm tra grain và tính chỉ số. Reader không được âm thầm gộp trùng trong tập đã công bố rồi che lỗi. Vì vậy `read_python` phát hiện nếu số dòng nhiều hơn số khóa duy nhất, kể cả các dòng trùng có payload giống nhau.

`unique_rows` được dùng để phân loại dữ liệu đầu vào hoặc so theo khóa. Tại ranh giới dữ liệu đã công bố, mọi sự giảm số dòng do chống trùng phải là một tín hiệu vi phạm hợp đồng một dòng/lượt, không phải việc sửa ngầm ở reader.

## 7. Tính báo cáo đúng grain

| Chỉ số | Cách tính | Bẫy cần tránh |
|---|---|---|
| Lượt duy nhất | Số dòng sau khi xác nhận khóa lượt duy nhất | Số lần nhận API không phải số lượt |
| Số đơn | Distinct order_id trong phạm vi nguồn của bài | Một đơn có nhiều attempt |
| Đơn đã thu | Distinct order_id có ít nhất một captured dương | Không loại đơn đã hoàn toàn bộ |
| Thu | Tổng captured mọi lượt | Không chỉ lấy attempt cuối theo thứ tự tệp |
| Hoàn | Tổng refunded mọi lượt | Không bỏ hoàn của đơn đã thu |
| Phí | Tổng fee mọi lượt | Lượt thất bại vẫn có phí |
| Thực nhận | Tổng captured trừ refunded trừ fee | Không lọc captured dương trước tổng toàn lịch sử |

Câu SQL dùng `COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END)`. Phần điều kiện chỉ áp cho chỉ số đơn đã thu, không lọc toàn bộ đầu vào của các tổng tiền.

Trong fixture, mỗi đơn đã thu có đúng một attempt captured dương nên query `SELECT order_id ... WHERE captured > 0` trả 86 dòng. **Đó không phải tính chất chung:** nếu một đơn có nhiều lượt captured dương, query không có DISTINCT có thể trả mã đó nhiều lần; số đơn đã thu vẫn là distinct theo hợp đồng.

Amount trong Python dùng số nguyên chính xác. Trong DuckDB, biểu thức tiền được đưa sang HUGEINT trước phép tổng. Điều đó phù hợp miền nhỏ của bài; không tự bảo đảm một miền số vô hạn hoặc sự tương thích của kiểu đó với mọi công cụ downstream.

## 8. Các kết quả phải đối chiếu

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

B có 20 đơn nhưng 30 lượt. Các đơn 81–90 có hai lượt; 91–100 chỉ có một. Chỉ 81–86 có lượt captured dương trong B nên có 6 đơn đã thu. A có 80, gồm hai đơn đã hoàn. Toàn bộ có 86 đơn đã thu.

```text
A: 8.000 - 200 - 80 = 7.720
B:   600 -   0 - 30 =   570
A/B: 8.600 - 200 - 110 = 8.290
```

Sau replay không được cộng 570 lần nữa. Nếu reader lấy thêm một tệp B sao chép, số lượt có thể tăng lên 140, nhưng số đơn vẫn 100 và số đơn đã thu vẫn 86; hai số distinct không đủ phát hiện mọi cộng trùng.

## 9. So hai bộ dữ liệu theo hai chiều

### 9.1. Chỉ so tổng chưa đủ

Hai lượt có captured sai lệch trái dấu có thể giữ tổng thu. Hai tập khóa khác nhau cũng có thể có cùng số dòng. Vì vậy mã thực hiện:

1. Xác minh mỗi bên một dòng/khóa lượt.
2. So toàn bộ `(order_id, attempt, captured, refunded, fee)` theo hai chiều.
3. So các chỉ số tổng hợp theo hợp đồng.

SQL `EXCEPT` theo tập phát hiện những dòng khác giá trị hoặc thiếu/thừa giữa các bên, nhưng có thể không phát hiện multiplicity nếu dữ liệu có bản sao. Bước duy nhất ở trước là điều kiện quan trọng, không phải kiểm tra dư thừa.

### 9.2. Hai root và nguồn kiểm soát

`run1` được dựng qua A/B/B, `run2` qua A/B. Hai chiều EXCEPT phải rỗng, và mỗi root có đúng hai tệp công bố.

Hai lần dựng dùng chung logic vẫn có thể cùng mắc một lỗi. Vì vậy mã còn so dữ liệu PyArrow với fixture nguồn và giữ các giá trị kỳ vọng tính độc lập từ đề. Bảng số liệu không được sinh chỉ từ cùng truy vấn rồi gọi đó là một oracle độc lập.

Nếu khác byte Parquet nhưng cùng các giá trị đúng, chưa chắc là lỗi nghiệp vụ. Metadata, cấu hình hoặc phiên bản writer có thể làm byte khác. Checksum dùng để bảo vệ một tệp so với manifest của chính nó; đối chiếu logic giữa hai lần dựng dùng khóa và tiền.

## 10. Đọc kế hoạch cho projection và filter

Query cần xem là:

```sql
EXPLAIN
SELECT order_id
FROM payments
WHERE captured > 0;
```

Cần tìm những bằng chứng sau trong kế hoạch phiên bản DuckDB thực tế:

- Nguồn scan là các Parquet được view tham chiếu.
- Cột trả về là `order_id`.
- Điều kiện `captured > 0` xuất hiện ở nơi engine có thể áp dụng theo kế hoạch.
- Những cột như refunded và fee không cần cho query này.

Không khẳng định tên node, cách in hoặc mọi metric giống nhau ở mọi phiên bản. Lưu đầu ra thật thay vì chép một cây kế hoạch giả rồi dùng như kết quả đo.

### 10.1. Column pruning không có nghĩa chỉ đọc một cột

Dù SELECT chỉ trả order_id, điều kiện còn cần captured hoặc metadata đủ để đánh giá. Column pruning có thể tránh những cột không liên quan; nó khác việc bỏ tệp hay bỏ nhóm dữ liệu.

Hai tệp A/B đều có captured dương. Chỉ từ fixture không thể kết luận loại toàn bộ một tệp bằng bộ lọc đó. Row-group statistics có thể giúp theo cấu hình ghi và reader, nhưng phải xem số đo thực.

### 10.2. Predicate pushdown và data skipping

Bộ lọc được đẩy xuống scan có thể giảm dữ liệu đưa lên các toán tử sau. Nó không tự chứng minh tất cả các byte của dòng không phù hợp đều không được đọc.

Nếu dữ liệu dương/không dương nằm xen trong cùng đơn vị đọc, engine có thể vẫn đọc đơn vị đó rồi lọc. Tỷ lệ 86 dòng kết quả trên 110 không phải tỷ lệ byte vật lý phải đọc.

Query tổng hợp khác cần captured, refunded và fee để tính net. Không dùng kế hoạch của query chỉ lấy order_id để mô tả công việc của query tính toàn bộ báo cáo.

## 11. Thời gian và dung lượng đã đọc

Mã tạo profile riêng cho query tổng hợp và query projection/filter. Mỗi phép đo mở một kết nối DuckDB, tạo view trước khi bật profiler và bắt đầu timer, rồi execute/fetch query.

| Số đo | Ranh giới |
|---|---|
| `python_verify_and_read_seconds` | Đọc manifest, checksum, Parquet và kiểm tra dữ liệu bằng Python/PyArrow; chưa gồm phần tính report đặt sau timer |
| `execute_and_fetch_seconds` | Execute và fetch kết quả SQL trong hàm profile, không gồm tạo kết nối/view trước đó |
| `profile_total_bytes_read` | Metric JSON mà phiên bản DuckDB thực sự cung cấp, nếu có |
| `published_parquet_file_bytes` | Tổng kích thước các tệp của run1 được công bố |
| `demo_seconds` | Thời gian tổng thể theo phạm vi toàn demo trong mã |

### 11.1. Không so những phạm vi khác nhau như cùng phép thử

Timer Python gồm xác minh checksum và hợp đồng; timer SQL không gồm các bước đó. Vì vậy không lấy hai số này để kết luận DuckDB nhanh hơn hoặc chậm hơn Python ở một tác vụ tương đương.

Muốn so hiệu năng reader, thiết kế một bài đo khác giữ cùng công việc, cache, phạm vi, cấu hình và số lần chạy có ý nghĩa. Bài này dùng hai reader để kiểm chứng tính đúng và ghi bằng chứng vận hành của từng bước, không tuyên bố một bảng xếp hạng tốc độ.

### 11.2. Kích thước tệp khác byte query đọc

Byte tệp có thể gồm cột không được dùng. Query có thể đọc metadata, một phần cột, phần nhóm dữ liệu và hưởng cache theo cơ chế khác nhau. Ngược lại, quá trình verify đọc checksum có thể đọc trọn tệp ngoài query đang đo.

Nếu profile không có `total_bytes_read`, kết quả là null: ghi rõ không có metric cùng phiên bản, không thay bằng tổng kích thước tệp. Nếu yêu cầu nghiệm thu cần byte I/O vật lý, dùng công cụ đo phù hợp môi trường và ghi ranh giới của nó.

Một giá trị profile bằng 0 không tự nói query không dùng dữ liệu; cần đọc định nghĩa metric và xem cache. Kết nối mới không bảo đảm cache hệ điều hành hoặc những lớp lưu trữ khác đã nguội.

### 11.3. Ghi hồ sơ thực tế

Khi nộp, giữ lệnh, phiên bản Python/thư viện, số tệp, số dòng, snapshot/manifest, cấu hình và metric. Không điền thời gian hoặc byte từ một môi trường chưa chạy.

Fixture rất nhỏ nên overhead có thể chi phối; không suy kết quả này ra hàng TB. Khi mở rộng, cần bộ tải đại diện, đủ trường hợp dữ liệu và yêu cầu đồng thời.

## 12. Diễn tập thiếu riêng `(81,2)`

Mã dựng `damaged` bằng một view, không sửa Parquet hoặc manifest hợp lệ. Nó bỏ đúng một lượt:

```sql
CREATE VIEW damaged AS
SELECT * FROM payments
WHERE NOT (order_id = 81 AND attempt = 2);
```

Kết quả phải là:

| Lượt | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---:|---:|---:|---:|---:|---:|---:|
| 109 | 100 | 85 | 8.500 | 200 | 109 | 8.191 |

### 12.1. Vì sao số đơn vẫn 100?

Đơn 81 còn attempt 1. Attempt này captured 0, refunded 0, fee 1, nên nó vẫn làm đơn 81 tồn tại trong tập mã đơn nhưng không đủ để tính là đơn đã thu. Mất attempt 2 làm số đơn đã thu giảm từ 86 xuống 85.

Lượt bị bỏ đóng góp `100 - 0 - 1 = 99` net. Vì thế `8.290 - 99 = 8.191`, không phải 8.190. Cả tiền thu lẫn phí của lượt đều bị mất khỏi báo cáo hỏng.

### 12.2. Tìm khóa thiếu bằng tham chiếu độc lập

`expected` trong mã được tạo từ fixture nguồn đúng, trước khi dựng view mất lượt:

```sql
SELECT order_id, attempt FROM expected
EXCEPT
SELECT order_id, attempt FROM damaged;
```

Kết quả chỉ `(81,2)`. Cần so chiều ngược nếu muốn phát hiện khóa thừa, đồng thời so tiền để phát hiện cùng khóa nhưng sai giá trị.

Một manifest được tạo ngay từ tập đã thiếu lượt không tự phát hiện thiếu so nguồn. Checksum bảo vệ byte so tham chiếu của tệp; đối soát tập khóa bảo vệ một điều kiện đầy đủ khác. Không dùng một bằng chứng để tuyên bố đã kiểm tra mọi ranh giới.

### 12.3. Candidate sửa và công bố thật

View `repaired` bổ sung đúng lượt từ nguồn tham chiếu rồi so cả năm cột theo hai chiều. Nó phải về 110 lượt, 100 đơn, 86 đơn đã thu và net 8.290.

Đó là **ứng viên sửa để kiểm chứng bằng truy vấn**, chưa là một bản công bố Parquet sửa. Nếu nộp cả thao tác sửa vật lý, hãy ghi ứng viên vào một phiên bản/thư mục mới, đọc lại, cập nhật manifest mới theo giao thức và đối chiếu trước khi chuyển reader. Không sửa tệp cũ nhưng giữ checksum và số kiểm soát cũ.

Nếu lỗi xảy ra ở một bảng lakehouse, dùng giao thức bảng phù hợp và xét snapshot/reader còn cần dữ liệu cũ. Dữ liệu đúng trong view chưa tự chứng minh mọi cache, bản xuất hoặc mô hình downstream đã nhận phiên bản sửa.

## 13. Dòng sai và giữ nguyên đầu ra hợp lệ

Dòng thử riêng của tình huống là:

```csv
101,1,100,120,1
```

Lý do từ chối: refunded 120 vượt captured 100. Mã gọi cùng validator trước bất kỳ thao tác công bố nào; sau thử, manifest và report hợp lệ phải không đổi.

Không gán refunded về 100, không đổi amount và không âm thầm bỏ phần chênh để hợp thức hóa. Cần giữ lý do lỗi và metadata/phạm vi nếu được đưa vào một quy trình cách ly thật.

Khác biệt payload cùng `(order_id, attempt)` là một lỗi khác. Ví dụ `(81,2,100,0,2)` so với dòng hợp lệ fee 1 đều không âm nhưng xung đột cùng khóa. Parser kiểu số và quy tắc refunded không phát hiện hết điều này; cần kiểm tra grain/payload như `unique_rows` đã làm.

Nếu nguồn thật cho phép sửa một lượt, cần thêm phiên bản hoặc giao thức chỉnh sửa được chấp nhận. Hợp đồng bất biến của fixture không được tự đổi thành “đến sau thắng”.

## 14. Kết nối với nền tảng dữ liệu

### 14.1. Manifest và catalog

Ở quy mô lớn, danh sách mọi khóa trong một JSON có thể quá lớn. Có thể dùng bảng kiểm soát hoặc metadata nhiều cấp có quyền và cách truy vấn rõ. Không bỏ điều kiện đầy đủ chỉ vì biểu diễn nhỏ không mở rộng.

Catalog lakehouse giúp định danh bảng và metadata; định dạng bảng quản lý tập tệp/snapshot theo giao thức. Khi đọc một bảng có quản lý, không tùy tiện thay giao diện bảng bằng glob mọi tệp vật lý; dữ liệu cũ và mới có thể cùng tồn tại nhưng chỉ một tập có hiệu lực trong snapshot.

### 14.2. Spark và dbt

Spark có thể chuẩn hóa, đối soát và ghi các tập lớn hơn. Grain vẫn là lượt `(order_id, attempt)` trong sản phẩm này; tăng worker không đổi nghĩa của từng dòng.

Các mô hình dbt có thể dựng báo cáo từ bảng lượt đã được công bố. Một `unique_key` khai báo cần được hiểu theo cơ chế của engine; không tự là mọi ràng buộc vật lý được cưỡng chế. Test và đối soát vẫn cần hướng tới khóa, tiền và phạm vi nguồn.

Không chọn một attempt cuối rồi gọi đó là lịch sử tiền thực nhận của đơn. Đề yêu cầu cộng các khoản của mọi lượt hợp lệ; bỏ lượt có thể làm phí và chỉ số sai dù số đơn distinct đúng.

### 14.3. Lineage và DataOps

Liên kết report với manifest/snapshot, capture, schema, phiên bản logic và kết quả kiểm tra. Khi thiếu `(81,2)`, lineage giúp tìm mô hình downstream, còn metadata phạm vi giúp biết kỳ/nhóm nào phải tính lại.

DataOps quản lý phiên bản mã, hợp đồng, kiểm tra và runbook. Cảnh báo nên phân biệt giao lại bình thường, cùng mã batch khác nội dung, cùng khóa khác tiền và thiếu khóa so tham chiếu. Mỗi loại dẫn đến hành động khác nhau.

## 15. Bài tự làm và hồ sơ nộp

Thực hiện trên các thư mục thử riêng, giữ dữ liệu hợp lệ trước khi diễn tập:

1. Dựng A/B/B và A/B ở hai root, xác nhận mỗi manifest có hai batch.
2. Đọc bằng PyArrow/Python và DuckDB, so mọi chỉ số với bảng kiểm soát.
3. Kiểm tra duy nhất của khóa và EXCEPT hai chiều trên cả ba khoản tiền.
4. Xem kế hoạch query chỉ lấy order_id với captured dương; giải thích cột lọc và cột trả.
5. Ghi profile tổng hợp và projection riêng, cùng ranh giới thời gian/byte.
6. Thử dòng sai và xác nhận report hợp lệ giữ nguyên.
7. Bỏ riêng `(81,2)`, tìm khóa mất, dựng ứng viên sửa và đối chiếu lại.
8. Nộp lệnh chạy, sơ đồ nguồn–đích, danh sách tệp công bố, report sai lệch, plan/profile và số đo thực tế.

### Tự đối chiếu

- Report Python và DuckDB đều có 110 lượt, 100 đơn, 86 đơn đã thu; thu 8.600, hoàn 200, phí 110, thực nhận 8.290.
- B được giao lại không thêm tệp/batch nghiệp vụ, không thêm 30 lượt và 570 thực nhận.
- Hai root có cùng dữ liệu chi tiết theo khóa và cả ba khoản tiền; EXCEPT rỗng ở hai chiều sau kiểm tra duy nhất.
- Dòng 101 sai bị loại vì tiền hoàn vượt khoản đã thu; không thay đầu ra đã công bố.
- Ca mất lượt có 109 lượt, 100 đơn, 85 đơn đã thu và net 8.191. Khóa thiếu đúng `(81,2)`; ứng viên sửa trở lại giá trị gốc.
- Thời gian, kích thước tệp và byte query đọc được báo theo số quan sát, không theo một con số giả định trong bài viết.

## 16. Câu hỏi tự kiểm tra

- Vì sao đọc cùng danh sách tệp chưa chứng minh danh sách đó đã đủ so nguồn?
- Query có một cột SELECT cần những cột nào để đánh giá WHERE?
- Nếu tổng net bằng nhau nhưng một fee tăng và fee khác giảm, cần phép so nào để phát hiện?
- EXCEPT theo tập cần kiểm tra bổ sung nào để không bỏ qua bản sao?
- Vì sao đơn hoàn toàn bộ vẫn được tính là đơn đã thu trong hợp đồng này?
- Bằng chứng một view sửa đúng khác bằng chứng Parquet sửa đã được công bố như thế nào?

DuckDB đọc Parquet trực tiếp có ích khi phạm vi đầu vào và grain được giữ rõ. Đối chiếu với PyArrow/Python, bảng kiểm soát nguồn và dữ liệu chi tiết giúp chứng minh kết quả, còn kế hoạch/profile cho biết công việc thực tế trong đúng phạm vi đo. Kết hợp các bằng chứng đó tạo một giao diện dữ liệu có thể kiểm tra và vận hành sau replay hoặc sửa lỗi.
