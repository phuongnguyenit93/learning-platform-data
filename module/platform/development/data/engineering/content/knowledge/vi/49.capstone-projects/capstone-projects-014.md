# Diễn tập xử lý sai lệch doanh thu do bỏ mất lượt thử rồi viết biên bản nguyên nhân và cách phòng ngừa

## Mục tiêu và phạm vi

Bài thực hành tổng hợp này đặt bạn vào vai người trực vận hành một luồng dữ liệu thanh toán: CSV hoặc API phân trang → kiểm tra hợp đồng → Parquet được công bố → DuckDB → báo cáo tiền thực nhận. Nhiệm vụ không chỉ là làm số tổng khớp, mà còn phải chỉ ra bản ghi nào mất, phục hồi có kiểm soát và để lại bằng chứng người khác có thể kiểm tra.

Đây là một bài toán Data Engineering thu nhỏ. Những nguyên tắc về khóa nghiệp vụ, công bố dữ liệu, đối soát và phát lại sẽ tiếp tục áp dụng khi thay Python bằng Spark, tổ chức các lớp dữ liệu trong lakehouse, hoặc dùng dbt và công cụ điều phối để xuất bản bảng phục vụ phân tích.

Sau bài học, bạn cần làm được bốn việc:

- Phân biệt mất một lượt thử với mất một đơn hàng.
- Đối chiếu từ nguồn đến đích bằng cả khóa, giá trị và số tổng.
- Sửa dữ liệu mà không cộng trùng khi phát lại.
- Viết biên bản sự cố tách rõ điều đã chứng minh, giả thuyết và biện pháp phòng ngừa.

Các khoản tiền dùng **cùng một đơn vị nguyên**. Không tự gắn đơn vị VND, không đổi sang số thực và không coi kết quả này là quy tắc ghi nhận doanh thu kế toán.

## 1. Hợp đồng dữ liệu và chỉ tiêu cần bảo vệ

Dùng tình huống `doi-soat-thanh-toan`. Tệp nguồn tên `12-payments.csv`, có năm cột:

```text
order_id,attempt,captured,refunded,fee
```

Tệp mẫu trong kho học liệu nằm ở `temp-module/data-analyst-checks/data/12-payments.csv`. Sao chép tệp vào thư mục thực hành trước khi chạy. Nếu chưa có tệp, phần mã bên dưới có thể tạo một bản dữ liệu tương đương từ các quy tắc được nêu đầy đủ trong bài.

Hợp đồng bắt buộc:

| Thành phần | Quy tắc |
|---|---|
| Kiểu dữ liệu | Cả năm cột đều là số nguyên |
| Khóa | `(order_id, attempt)`; cả hai thành phần phải dương |
| Tiền | Không âm; `refunded <= captured` trên từng lượt |
| Trùng giống hệt | Phát lại không được làm tăng số lượt đã công bố |
| Trùng khóa, khác giá trị | Báo xung đột để đối soát, không tự chọn dòng mới nhất |
| Phạm vi đọc | Chỉ đọc danh sách tệp trong bản công bố, không quét mọi Parquet trong thư mục |

Mỗi lượt có thể bị tính phí, kể cả khi không thu được tiền. Vì vậy:

```text
tiền thực nhận = SUM(captured) - SUM(refunded) - SUM(fee)
đơn đã thu = COUNT(DISTINCT order_id có ít nhất một lượt captured > 0)
```

Một đơn đã hoàn toàn bộ tiền vẫn thuộc tập “đơn đã thu”. Số đơn là số mã đơn phân biệt, không phải số lượt và cũng không phải số dòng có `captured > 0`.

### Dữ liệu đầy đủ để tái tạo tình huống

Thứ tự bên dưới chỉ dùng để chia trang, không phải một cam kết thứ tự của hệ thống nguồn:

1. Đơn 1–80: mỗi đơn một lượt `attempt=1`, `captured=100`, `fee=1`. Đơn 1 và 2 có `refunded=100`; các đơn còn lại có `refunded=0`.
2. Đơn 81–90: mỗi đơn có lượt 1 và lượt 2, đều phí 1 và hoàn 0. Lượt 1 thu 0. Lượt 2 của đơn 81–86 thu 100; lượt 2 của đơn 87–90 thu 0.
3. Đơn 91–100: mỗi đơn một lượt `attempt=1`, thu 0, hoàn 0, phí 1.

Trang A là 80 dòng dữ liệu đầu, trang B là 30 dòng còn lại, không tính tiêu đề. API giả trả A, B, rồi B lần nữa.

## 2. Đề bài diễn tập

Thực hiện trong thư mục thử riêng, không sửa nguồn hoặc ghi đè bằng chứng ban đầu.

1. Lập bảng kiểm soát nguồn cho A và B trước bước biến đổi. Lưu mã lô, số dòng, tập khóa và tổng ba cột tiền.
2. Cố ý bỏ riêng khóa `(81, 2)` khi tạo đầu ra B. Đây là lỗi được tiêm vào cho bài tập, không phải một bộ lọc nghiệp vụ hợp lệ.
3. Công bố A và B lỗi, chạy báo cáo, ghi nhận cảnh báo. Tìm khóa mất bằng đối chiếu dữ liệu; không viết sẵn khóa đó vào truy vấn chẩn đoán.
4. Bảo toàn bản lỗi. Tạo bản đã sửa, đọc lại bằng Python và DuckDB, rồi so từng khóa và cả ba khoản tiền ở hai chiều.
5. Giả lập dừng sau khi đã công bố B nhưng trước khi lưu con trỏ. Khi chạy lại, API trả B lần nữa. Chứng minh bản công bố và báo cáo không đổi.
6. Dựng lại toàn bộ từ nguồn vào một thư mục khác. So bản dựng lại với bản sửa bằng cả khóa và giá trị.
7. Thử riêng dòng `101,1,100,120,1`. Ghi lý do loại, không đưa dòng này vào tập hợp lệ.
8. Nộp lệnh chạy, sơ đồ nguồn đến đích, báo cáo sai lệch, thời gian xử lý, dung lượng đọc có định nghĩa rõ và biên bản nguyên nhân.

**Không lấy một bảng kiểm soát được tính từ chính đầu ra lỗi làm bằng chứng đầu ra đã đầy đủ.** Một tệp 29 dòng có thể có manifest mô tả đúng 29 dòng, nhưng vẫn thiếu so với 30 dòng nguồn B.

## 3. Sơ đồ và các điểm đối soát

```mermaid
flowchart LR
    S[CSV 110 lượt] --> API[API giả: A, B, B]
    API --> V[Kiểm tra hợp đồng và khóa]
    V --> C[Bảng kiểm soát nguồn A và B]
    V --> T[Biến đổi theo lô]
    T --> P[Tệp Parquet]
    P --> M[Manifest bản công bố]
    M --> Q[DuckDB và báo cáo]
    C --> D[Đối soát nguồn với đích]
    M --> D
    D --> G{Đủ khóa và đúng giá trị?}
    G -->|Không| H[Chặn công bố cho người dùng]
    G -->|Có| R[Bản đã xác minh]
```

Trong diễn tập, cố ý cho bản lỗi đi qua để quan sát hậu quả. Trong luồng thật, cổng đối soát phải nằm **trước** khi đổi con trỏ báo cáo sang bản mới.

Có ba lớp bằng chứng khác nhau:

- **Kiểm soát nguồn:** trang nào đã nhận, gồm những khóa nào, số tiền bao nhiêu.
- **Manifest đầu ra:** tệp nào thuộc bản công bố và nội dung mà người ghi dự kiến trong từng tệp.
- **Đọc lại độc lập:** nội dung thực sự đọc được từ các tệp công bố, không chỉ các biến còn trong bộ nhớ của tác vụ ghi.

Lưu dấu vết `source page → batch_id → file path → snapshot → report`. Trong hệ thống lớn, thêm mã phiên bản mã nguồn, thời điểm lấy dữ liệu và định danh lần chạy để truy nguyên.

## 4. Mã thực hành có thể chạy

Mã sau là một phòng thí nghiệm cục bộ, không phải dịch vụ ingestion đa tiến trình. Nó dùng manifest JSON và đổi tên nguyên tử trong cùng thư mục trên hệ thống tệp cục bộ. Khi chuyển sang object storage hoặc nhiều writer, cần cơ chế giao dịch/catalog, điều phối và kiểm soát đồng thời phù hợp; không giả định thao tác đổi tên có cùng bảo đảm.

Lưu mã thành `incident_lab.py`. Mã chỉ ghi trong thư mục đầu ra mới, từ chối dùng lại thư mục đã tồn tại để tránh xóa bằng chứng.

```bash
python -m venv .venv
# Kích hoạt môi trường theo hệ điều hành đang dùng.
python -m pip install pyarrow duckdb
python incident_lab.py --csv 12-payments.csv --out lab-14
```

Nếu chưa có CSV:

```bash
python incident_lab.py --csv 12-payments.csv --out lab-14 --make-fixture
```

```python
import argparse
import csv
import hashlib
import io
import json
import os
import re
import time
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

COLS = ["order_id", "attempt", "captured", "refunded", "fee"]
MONEY = COLS[2:]
SCHEMA = pa.schema([(name, pa.int64()) for name in COLS])


def fixture():
    rows = []
    for order in range(1, 81):
        rows.append((order, 1, 100, 100 if order <= 2 else 0, 1))
    for order in range(81, 91):
        rows.append((order, 1, 0, 0, 1))
        rows.append((order, 2, 100 if order <= 86 else 0, 0, 1))
    for order in range(91, 101):
        rows.append((order, 1, 0, 0, 1))
    return rows


def checked(raw):
    if len(raw) != 5:
        raise ValueError("expected_five_columns")
    if any(re.fullmatch(r"[+-]?\d+", str(v).strip()) is None for v in raw):
        raise ValueError("integer_required")
    row = tuple(int(v) for v in raw)
    order, attempt, captured, refunded, fee = row
    if order <= 0 or attempt <= 0:
        raise ValueError("positive_key_required")
    if min(captured, refunded, fee) < 0:
        raise ValueError("negative_money")
    if refunded > captured:
        raise ValueError("refunded_exceeds_captured")
    return row


def unique(rows):
    seen = {}
    for raw in rows:
        row = checked(raw)
        key = row[:2]
        if key in seen and seen[key] != row:
            raise ValueError(f"conflicting_key: {key}")
        seen[key] = row
    return list(seen.values())


def arrow(rows):
    return pa.Table.from_pylist(
        [dict(zip(COLS, row)) for row in rows], schema=SCHEMA
    )


def control(batch, rows):
    canonical = json.dumps(sorted(rows), separators=(",", ":")).encode()
    return {
        "batch_id": batch,
        "row_count": len(rows),
        "keys": [list(row[:2]) for row in sorted(rows)],
        "totals": {
            name: sum(row[COLS.index(name)] for row in rows) for name in MONEY
        },
        "content_sha256": hashlib.sha256(canonical).hexdigest(),
    }


def save_json(path, data):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.replace(temporary, path)


def publish_once(root, batch, rows):
    # Một writer; nguồn cung cấp batch_id ổn định, không dùng cursor làm khóa.
    clean = unique(rows)
    if len(clean) != len(rows):
        raise ValueError("duplicate_key_inside_batch")
    proposed = control(batch, clean)
    manifest_path = root / "published.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists() else []
    )
    old = next((entry for entry in manifest if entry["batch_id"] == batch), None)
    if old:
        if old["content_sha256"] != proposed["content_sha256"]:
            raise ValueError(f"batch_content_conflict: {batch}")
        return "replay_noop"
    existing_keys = {
        tuple(key) for entry in manifest for key in entry["keys"]
    }
    if existing_keys.intersection(row[:2] for row in clean):
        raise ValueError("cross_batch_key_overlap_requires_reconciliation")
    final_path = root / f"{batch}.parquet"
    if final_path.exists():
        # Không tự đưa tệp mồ côi vào báo cáo.
        raise RuntimeError(f"orphan_file_requires_review: {final_path}")
    temporary = root / f"{batch}.parquet.tmp"
    pq.write_table(arrow(clean), temporary)
    os.replace(temporary, final_path)
    proposed["path"] = str(final_path.resolve())
    save_json(manifest_path, manifest + [proposed])
    return "published"


def stats(rows):
    return {
        "attempts": len(rows),
        "orders": len({row[0] for row in rows}),
        "collected_orders": len({row[0] for row in rows if row[2] > 0}),
        "captured": sum(row[2] for row in rows),
        "refunded": sum(row[3] for row in rows),
        "fee": sum(row[4] for row in rows),
        "net": sum(row[2] - row[3] - row[4] for row in rows),
    }


def difference(left, right):
    # EXCEPT so sánh đủ năm cột, không chỉ order_id hay số tổng.
    con = duckdb.connect()
    try:
        con.register("left_rows", arrow(left))
        con.register("right_rows", arrow(right))
        return con.sql(
            "SELECT * FROM left_rows EXCEPT SELECT * FROM right_rows"
        ).fetchall()
    finally:
        con.close()


def audit(root, expected):
    started = time.perf_counter()
    entries = json.loads((root / "published.json").read_text(encoding="utf-8"))
    actual, byte_count, paths = [], 0, []
    scan_started = time.perf_counter()
    for entry in entries:
        path = Path(entry["path"])
        blob = path.read_bytes()
        # Số byte thực đưa vào lượt đọc Parquet bằng Python này.
        byte_count += len(blob)
        table = pq.read_table(pa.BufferReader(blob))
        local = [tuple(row[name] for name in COLS) for row in table.to_pylist()]
        observed = control(entry["batch_id"], local)
        for field in ("row_count", "keys", "totals", "content_sha256"):
            if observed[field] != entry[field]:
                raise AssertionError(f"manifest_file_mismatch: {path}, {field}")
        actual.extend(local)
        paths.append(str(path))
    scan_seconds = time.perf_counter() - scan_started
    if len(unique(actual)) != len(actual):
        raise AssertionError("duplicate_keys_across_published_files")
    python_result = stats(actual)

    con = duckdb.connect()
    try:
        # Đọc đúng danh sách công bố, không dùng glob.
        con.read_parquet(paths).create_view("published")
        result = con.sql("""
            SELECT
                count(*) AS attempts,
                count(DISTINCT order_id) AS orders,
                count(DISTINCT CASE WHEN captured > 0 THEN order_id END)
                    AS collected_orders,
                sum(captured) AS captured,
                sum(refunded) AS refunded,
                sum(fee) AS fee,
                sum(captured - refunded - fee) AS net
            FROM published
        """).fetchone()
        duckdb_result = dict(zip(python_result.keys(), result))
        if python_result != duckdb_result:
            raise AssertionError("python_duckdb_disagreement")
        plan = con.sql("""
            EXPLAIN SELECT order_id FROM published WHERE captured > 0
        """).fetchall()
    finally:
        con.close()

    missing_or_changed = difference(expected, actual)
    extra_or_changed = difference(actual, expected)
    report = {
        "expected": stats(expected),
        "actual": python_result,
        "missing_or_changed": missing_or_changed,
        "extra_or_changed": extra_or_changed,
        "python_parquet_bytes_read": byte_count,
        "python_parquet_scan_seconds": scan_seconds,
        "audit_seconds": time.perf_counter() - started,
        "duckdb_explain": plan,
    }
    save_json(root / "audit.json", report)
    return actual, report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--make-fixture", action="store_true")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Use a new --out directory; preserve old evidence")
    if args.make_fixture:
        # Chế độ x tránh ghi đè nguồn có sẵn.
        with args.csv.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLS)
            writer.writerows(fixture())

    source_blob = args.csv.read_bytes()
    reader = csv.reader(io.StringIO(source_blob.decode("utf-8-sig")))
    if next(reader) != COLS:
        raise ValueError("unexpected_csv_header")
    raw = list(reader)
    rows = unique(raw)
    if len(rows) != len(raw) or len(rows) != 110:
        raise ValueError("fixture_requires_110_unique_attempts")
    # Cổng kiểm tra đúng dữ liệu của phòng thí nghiệm, không phải luật chung.
    if sorted(rows) != sorted(fixture()):
        raise ValueError("source_differs_from_exercise_contract")
    pages = {"A": rows[:80], "B": rows[80:]}
    args.out.mkdir()
    save_json(args.out / "source-control.json", [
        control(batch, page) for batch, page in pages.items()
    ])

    broken = args.out / "broken"
    repaired = args.out / "repaired"
    rebuilt = args.out / "rebuilt"
    for root in (broken, repaired, rebuilt):
        root.mkdir()

    publish_once(broken, "A", pages["A"])
    # Tiêm lỗi ở sau điểm lập kiểm soát nguồn.
    faulty_b = [row for row in pages["B"] if row[:2] != (81, 2)]
    publish_once(broken, "B", faulty_b)
    actual, bad = audit(broken, rows)
    if bad["extra_or_changed"]:
        raise AssertionError("Not a pure omission: investigate before repair")
    recovered = unique(actual + bad["missing_or_changed"])
    if difference(rows, recovered) or difference(recovered, rows):
        raise AssertionError("repair_candidate_not_equal_to_source")
    recovered_by_key = {row[:2]: row for row in recovered}
    for batch, page in pages.items():
        publish_once(repaired, batch, [recovered_by_key[row[:2]] for row in page])

    # B đã công bố nhưng con trỏ vẫn ở A: mô phỏng lần chạy bị dừng.
    save_json(repaired / "cursor.json", {"last_committed_page": "A"})
    before = (repaired / "published.json").read_bytes()
    replay_status = publish_once(repaired, "B", pages["B"])
    if (repaired / "published.json").read_bytes() != before:
        raise AssertionError("replay_changed_publication")
    if replay_status != "replay_noop":
        raise AssertionError("replay_not_idempotent")
    save_json(repaired / "cursor.json", {"last_committed_page": "B"})
    good_rows, good = audit(repaired, rows)

    # Nhánh dựng lại đọc nguyên nguồn, không dùng recovered_by_key.
    for batch, page in pages.items():
        publish_once(rebuilt, batch, page)
    rebuilt_rows, rebuilt_report = audit(rebuilt, rows)
    if difference(good_rows, rebuilt_rows) or difference(rebuilt_rows, good_rows):
        raise AssertionError("rebuild_differs_from_repair")
    if good["missing_or_changed"] or good["extra_or_changed"]:
        raise AssertionError("repair_reconciliation_failed")

    try:
        checked((101, 1, 100, 120, 1))
    except ValueError as error:
        rejection = str(error)
    else:
        raise AssertionError("invalid_row_was_accepted")
    if rejection != "refunded_exceeds_captured":
        raise AssertionError("unexpected_rejection_reason")

    summary = {
        "source_csv_bytes_read": len(source_blob),
        "broken": bad["actual"],
        "repaired": good["actual"],
        "rebuilt": rebuilt_report["actual"],
        "replay": replay_status,
        "rejected_row_reason": rejection,
        "repaired_equals_rebuilt": True,
    }
    save_json(args.out / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
```

### Những điều mã cố ý làm rõ

- Việc xác nhận nguồn đúng bộ bài tập được tách khỏi kiểm tra hợp đồng chung. Một bản ghi khác dữ liệu mẫu không đương nhiên là dữ liệu xấu trong hệ thống thật.
- Khóa trùng hoàn toàn được nhận diện bằng đầy đủ giá trị; xung đột không bị che bằng `drop_duplicates(order_id)`.
- Mã lô A/B ổn định chỉ phù hợp API giả này. Với nguồn thật, cần định danh lần trích xuất hoặc khoảng offset cùng nội dung nguồn ổn định.
- Manifest của nhánh lỗi phản ánh đúng tệp lỗi. Đối soát với **nguồn độc lập** mới phát hiện thiếu dữ liệu.
- Phát lại B sau sửa là no-op. Nếu gửi B đúng vào nhánh lỗi, nội dung cùng mã lô sẽ khác và bị chặn bằng `batch_content_conflict`, không âm thầm coi là đã xử lý.
- Chỉ con trỏ nằm sau bước công bố. Bản công bố bền vững quyết định lô đã tồn tại hay chưa; con trỏ cũ chỉ làm phát lại, không làm cộng trùng.
- Nhánh dựng lại tái tính từ nguồn, không sao chép các Parquet của nhánh sửa. Tuy nhiên hai nhánh vẫn dùng chung mã ghi; kiểm thử này không chứng minh mã dùng chung hoàn toàn không có lỗi.

## 5. Đọc báo cáo sai lệch đúng cách

Hai hướng so sánh là:

```sql
-- Có ở nguồn nhưng không có bản ghi giống hệt ở đích.
SELECT order_id, attempt, captured, refunded, fee FROM expected
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM actual;

-- Có ở đích nhưng không có bản ghi giống hệt ở nguồn.
SELECT order_id, attempt, captured, refunded, fee FROM actual
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM expected;
```

Trong đoạn mã, các quan hệ tương ứng được đăng ký trong hàm `difference`.

Không gọi mọi dòng ở hướng thứ nhất là “khóa mất”. Nếu khóa vẫn có nhưng `fee` thay đổi, cả hai hướng đều trả về một phiên bản của cùng khóa. Khi đó phải ghép theo `(order_id, attempt)` để phân loại:

| Quan sát | Diễn giải |
|---|---|
| Khóa chỉ có ở nguồn | Mất lượt ở đích |
| Khóa chỉ có ở đích | Lượt dư hoặc sai phạm vi |
| Có khóa hai bên, khác tiền | Sai giá trị |
| Một khóa xuất hiện nhiều lần ở đích | Trùng, kể cả khi các giá trị giống nhau |

`EXCEPT` có ngữ nghĩa tập hợp nên có thể che bội số dòng. Đó là lý do mã còn kiểm tra trùng khóa trước khi kết luận hai bản dữ liệu bằng nhau. Chỉ so tổng tiền cũng không đủ: hai sai lệch trái dấu có thể triệt tiêu nhau.

Đối chiếu thêm bảng kiểm soát theo lô để khoanh vùng. Nếu A đúng cả 80 khóa, còn B thiếu một khóa, chưa cần quét lại toàn bộ các thành phần không liên quan.

### Kế hoạch truy vấn và giới hạn đo lường

Mở `duckdb_explain` trong `audit.json`. Với câu lệnh chỉ chọn `order_id` và lọc `captured > 0`, tìm phép đọc Parquet, cột xuất ra và điều kiện lọc. Công cụ vẫn cần `captured` để đánh giá điều kiện dù không trả cột đó cho người dùng.

Projection và filter pushdown không tự chứng minh đã bỏ qua toàn bộ row group hoặc đã giảm số byte vật lý. Với bộ dữ liệu rất nhỏ, chi phí metadata có thể đáng kể và không có row group nào bỏ được. Không báo một tỷ lệ tiết kiệm nếu chưa đo.

Mã ghi hai loại thời gian và một số đo dung lượng:

- `python_parquet_scan_seconds`: thời gian đọc byte và giải mã Parquet bằng Python trong một lần audit.
- `python_parquet_bytes_read`: tổng số byte thực được nạp vào Python qua `read_bytes()` cho lần audit đó. Mã cố ý đọc trọn từng tệp.
- `audit_seconds`: toàn bộ thời gian audit, gồm cả truy vấn DuckDB và đối chiếu.

`python_parquet_bytes_read` **không bao gồm** lượt DuckDB tự đọc tệp, các thao tác ghi, hay lượt audit khác; cũng không phải số byte đọc từ thiết bị lưu trữ vì bộ nhớ đệm có thể tham gia. Nếu cần tổng I/O của DuckDB, thu profile riêng cho truy vấn và ghi rõ trường đo, phiên bản công cụ và điều kiện cache. Không suy ra số byte đã đọc từ mỗi kích thước tệp rồi gọi đó là I/O thực của DuckDB.

Với mọi số đo thời gian, ghi cấu hình máy, phiên bản Python/PyArrow/DuckDB và lần chạy nóng hay lạnh. Không điền số thời gian hoặc dung lượng giả định vào biên bản.

## 6. Tự đối chiếu sau khi hoàn thành

### Các mốc phải khớp

Dấu chấm trong bảng là dấu phân cách hàng nghìn:

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B đúng | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B đúng | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| A và B lỗi | 109 | 100 | 85 | 8.500 | 200 | 109 | 8.191 |
| Bản sửa và sau phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Bản dựng lại toàn bộ | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Sai lệch của bản lỗi so với nguồn:

```text
khóa mất:          (81, 2)
bản ghi nguồn:     (81, 2, 100, 0, 1)
lượt:              -1
đơn:                0
đơn đã thu:        -1
captured:        -100
refunded:           0
fee:               -1
thực nhận:        -99
```

Vì đóng góp của lượt này là `100 - 0 - 1 = 99`, khôi phục nó làm thực nhận tăng từ 8.191 lên 8.290, không phải tăng 100.

Số đơn vẫn là 100 vì lượt `(81, 1, 0, 0, 1)` còn tồn tại. Nhưng đơn 81 không còn lượt nào có `captured > 0`, nên số đơn đã thu giảm từ 86 xuống 85. Kiểm tra chỉ số đơn hoặc tính hợp lệ từng dòng sẽ không bắt được sự cố này.

### Bằng chứng kết thúc sự cố

- So nguồn với bản sửa: không còn dòng ở cả hai chiều.
- So bản sửa với bản dựng lại: không còn dòng ở cả hai chiều.
- Không có khóa trùng hoặc xung đột; manifest khớp dữ liệu đọc lại.
- Python và DuckDB đồng ý trên các chỉ tiêu.
- Bản công bố không đổi khi B được phát lại.
- Dòng sai bị loại với lý do `refunded_exceeds_captured`; tổng hợp hợp lệ giữ nguyên.
- Người tiêu thụ báo cáo đã được chuyển sang bản đã xác minh; bản lỗi vẫn được giữ để truy nguyên.

Mã tạo các thư mục và bằng chứng sau:

```text
lab-14/
  source-control.json
  summary.json
  broken/
    A.parquet, B.parquet, published.json, audit.json
  repaired/
    A.parquet, B.parquet, published.json, cursor.json, audit.json
  rebuilt/
    A.parquet, B.parquet, published.json, audit.json
```

Không dùng `lab-14/**/*.parquet` để lập báo cáo: glob đó sẽ trộn cả bản lỗi, bản sửa và bản dựng lại.

## 7. Quy trình ứng phó khi xảy ra trên luồng thật

1. **Khoanh vùng ảnh hưởng.** Xác định snapshot, lô, cửa sổ báo cáo và người tiêu thụ bị ảnh hưởng. Nếu còn nghi ngờ, giữ báo cáo ở bản đã xác minh gần nhất hoặc gắn trạng thái chưa đối soát.
2. **Bảo toàn bằng chứng.** Giữ đầu vào thô, con trỏ, manifest, phiên bản mã, log và kết quả sai. Không sửa trực tiếp tệp đã công bố.
3. **Xác định sai lệch đầu tiên.** So kiểm soát nguồn với từng bước trung gian. Bước đầu tiên làm mất khóa là nơi điều tra, không phải mặc nhiên đổ lỗi cho DuckDB hay Parquet.
4. **Lập ứng viên sửa.** Lấy lượt mất từ nguồn đáng tin cậy, xác minh đầy đủ ba khoản tiền. Không bù một số tiền tổng bằng bản ghi tổng hợp không có khóa nguồn.
5. **Xác minh trong vùng cách ly.** Chạy hợp đồng, đối soát hai chiều, kiểm tra trùng và thử phát lại. Thực hiện lại truy vấn mà người dùng thật đang chạy.
6. **Công bố bản thay thế.** Thay tham chiếu snapshot sau khi mọi kiểm tra đạt. Giữ bản cũ và kế hoạch quay lại; đừng vừa xóa bản lỗi vừa thêm bản sửa bằng các thao tác rời rạc mà người đọc có thể thấy nửa chừng.
7. **Theo dõi sau sửa.** Kiểm tra lần chạy kế tiếp và backfill các bảng phụ thuộc nếu có. Đóng sự cố khi đã xử lý cả dữ liệu lẫn điểm kiểm soát bị thiếu.

Một lệnh backfill chạy thành công chỉ chứng minh tác vụ hoàn thành, không chứng minh dữ liệu đúng.

## 8. Mẫu biên bản nguyên nhân và cách phòng ngừa

Dùng mẫu ngắn sau, điền số đo của chính lần chạy. Không biến một lỗi được tiêm trong phòng thí nghiệm thành kết luận về hệ thống sản xuất.

### Biên bản diễn tập: bỏ mất một lượt thử thanh toán

**Phạm vi:** luồng `doi-soat-thanh-toan`, trang B, bản công bố lỗi tại `[định danh]`. Mọi số tiền dùng đơn vị nguyên của dữ liệu mẫu.

**Phát hiện:** đối soát nguồn–đích cho thấy thiếu khóa `(81, 2)`. Manifest của tệp lỗi tự khớp với tệp, nhưng không khớp bảng kiểm soát nguồn. Đường dẫn các bằng chứng: `[source-control.json]`, `[broken/audit.json]`.

**Ảnh hưởng đã xác minh:** thiếu 1 lượt; số đơn vẫn 100; số đơn đã thu từ 86 thành 85; thu thiếu 100, phí thiếu 1 và thực nhận thiếu 99. Chưa kết luận người dùng đã xem báo cáo lỗi nếu chưa có bằng chứng truy cập.

**Dòng thời gian:** ghi các mốc tạo đầu vào, công bố lỗi, phát hiện, xác định khóa, tạo bản sửa, xác minh, đổi bản phục vụ và kiểm tra sau sửa. Nêu múi giờ; không tự tạo thời điểm chưa ghi nhận.

**Nguyên nhân trực tiếp trong diễn tập:** bộ lọc tiêm lỗi ở bước biến đổi đã loại `(81, 2)` khỏi trang B trước khi ghi Parquet. Đối soát toàn bộ bản ghi nguồn với đích chứng minh mất dữ liệu, không phải chỉ sai công thức tổng hợp.

**Điều kiện để lỗi lọt qua:** manifest chỉ xác nhận những gì đã được ghi; luồng không buộc so tập khóa và số tiền với kiểm soát nguồn trước khi cho báo cáo đọc. Kiểm tra chỉ số đơn vẫn đạt vì lượt thứ nhất của đơn 81 còn tồn tại.

**Điều chưa được chứng minh:** trong hệ thống thật, các khả năng như phân trang, bỏ qua thử lại, lọc nhầm, xử lý xung đột sai hoặc lỗi publication đều cần log và dữ liệu trung gian để xác nhận. Không dùng phỏng đoán làm nguyên nhân gốc.

**Khắc phục:** giữ bản lỗi, phục hồi từ nguồn vào bản mới; kiểm tra hai chiều đủ năm cột, kiểm tra trùng; xác minh các chỉ tiêu trở về đúng mốc. Thử lại B sau khi con trỏ bị lùi không làm đổi manifest hoặc báo cáo. Dựng lại ở thư mục độc lập và đối chiếu không có sai lệch.

**Số đo:** `[thời gian audit]`, `[thời gian quét Python]`, `[byte Python đã đọc]`; ghi rõ phạm vi và điều kiện cache. Nếu không đo được I/O DuckDB thì ghi “chưa đo”, không dùng số 0 thay thế.

### Hành động phòng ngừa phải có tiêu chí nghiệm thu

| Hành động | Chủ trì gợi ý | Tiêu chí hoàn thành |
|---|---|---|
| Dùng đúng khóa lượt thử | Nhóm ingestion | Bài kiểm tra giữ được cả lượt 1 và 2 của cùng một đơn |
| Đối soát nguồn–đích trước publication | Nhóm pipeline | Bỏ một khóa làm tác vụ thất bại và không đổi snapshot phục vụ |
| Kiểm tra xung đột giá trị | Nhóm chất lượng | Cùng khóa, khác tiền được cách ly, không bị ghi đè âm thầm |
| Khóa phát lại bền vững | Nhóm nền tảng | Dừng sau công bố trước cursor rồi chạy lại không tăng lượt hoặc tiền |
| Bảo vệ danh sách tệp công bố | Nhóm lakehouse | Tệp tạm, tệp mồ côi và bản lịch sử không lọt vào truy vấn báo cáo |
| Kiểm tra dữ liệu đa lớp | Nhóm analytics/dbt | Kiểu, khóa, quan hệ tiền và đối soát chi tiết đều được chạy |
| Quan sát và truy nguyên | Nhóm DataOps | Cảnh báo chỉ rõ batch, snapshot, khóa lệch và nơi lấy bằng chứng |
| Diễn tập dựng lại | Nhóm vận hành | Bản dựng lại khớp hai chiều với bản sửa; lưu kết quả và số đo |

Trong công cụ điều phối, tách các bước lấy dữ liệu, kiểm tra, ghi tạm, đọc lại, đối soát, công bố và cập nhật con trỏ. Một tác vụ kiểm tra thất bại phải ngăn bước công bố phụ thuộc nó. Với Spark, tránh thu toàn bộ tập khóa lớn về driver; thực hiện đối chiếu phân tán theo khóa. Với dbt, kiểm tra uniqueness và not-null là cần thiết nhưng không thay thế phép đối chiếu nguồn–đích hoặc kiểm tra tính đầy đủ của từng lô.

Mỗi hành động trong biên bản thật cần thêm người chịu trách nhiệm, hạn thực hiện và liên kết kiểm thử. “Theo dõi kỹ hơn” hoặc “nhắc người vận hành cẩn thận” không phải biện pháp đủ để ngăn lỗi tái diễn.

## 9. Danh sách nộp bài

- Lệnh tái tạo, môi trường và phiên bản thư viện.
- Sơ đồ nguồn → kiểm soát → Parquet → manifest → báo cáo.
- Bảng kiểm soát A/B và danh sách tệp công bố của từng bản.
- Báo cáo chỉ ra khóa mất, các giá trị nguồn–đích và ảnh hưởng lên chỉ tiêu.
- Bằng chứng sửa, phát lại B và dựng lại khớp hai chiều.
- Lý do loại dòng không hợp lệ và kết quả hợp lệ không đổi.
- Thời gian, dung lượng đọc với đúng phạm vi đo.
- Biên bản nguyên nhân có bằng chứng và hành động phòng ngừa có tiêu chí nghiệm thu.

Tiêu chuẩn đạt không phải “đã có lại 8.290”, mà là **giải thích được vì sao từng lượt thuộc bản công bố, chứng minh không mất hoặc trùng lượt, và phục hồi lặp lại được từ nguồn**.
