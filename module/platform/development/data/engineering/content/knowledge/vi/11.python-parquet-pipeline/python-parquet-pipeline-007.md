# Phân biệt khử trùng theo lượt thử với gộp theo đơn hàng khi tính tỷ lệ thu thành công

Một đơn hàng có thể được thử thanh toán nhiều lần. Nếu gộp quá sớm theo mã đơn, pipeline sẽ làm mất lịch sử lượt thử và phí. Nếu giữ mọi bản sao do phát lại trang, số lượt và tổng tiền lại bị nhân lên. Hai lỗi này xuất phát từ việc nhầm đơn vị mà mỗi hàng dữ liệu đại diện.

Trong pipeline Python, Parquet và DuckDB, cần tách hai thao tác: **khử bản sao của cùng một lượt** và **tổng hợp các lượt khác nhau về một đơn hàng**. Bài học sử dụng tình huống `doi-soat-thanh-toan` để làm rõ hai thao tác và cách tính tỷ lệ tương ứng.

Sau bài học, bạn có thể:

- Xác định khóa của lượt thử và khóa của đơn hàng.
- Loại bản sao giống nhau nhưng báo xung đột khi cùng khóa có giá trị khác.
- Tính đúng số lượt đã thu, số đơn đã thu và mẫu số của từng tỷ lệ.
- Giữ đủ tiền thu, tiền hoàn và phí trong khi tổng hợp theo đơn.
- Đối chiếu kết quả Python với DuckDB và kiểm tra ảnh hưởng của phát lại hoặc mất lượt.

## 1. Mỗi hàng đang đại diện cho điều gì?

Độ chi tiết của dữ liệu, thường gọi là *grain*, là ý nghĩa của một hàng trong một tập dữ liệu. Với lịch sử thanh toán, có ít nhất ba cấp:

| Cấp | Một hàng đại diện cho | Định danh |
|---|---|---|
| Lượt truyền/quan sát | Một lần hệ thống nhận bản ghi | Có thể thêm delivery ID, batch ID, vị trí nguồn |
| Lượt thử thanh toán | Một lượt thử logic | `(order_id, attempt)` |
| Đơn hàng | Một đơn với các chỉ số tổng hợp từ các lượt | `order_id` |

Một lượt thử có thể xuất hiện nhiều lần ở cấp quan sát vì retry hoặc phát lại. Một đơn hàng có thể có nhiều lượt thử logic khác nhau. Vì vậy, các phép chuyển cấp cần làm theo thứ tự:

```text
Các lần nhận bản ghi
    ↓ kiểm tra hợp đồng và xung đột
Một hàng cho mỗi (order_id, attempt)
    ↓ tổng hợp theo order_id
Một hàng cho mỗi đơn hàng
    ↓ cộng tử số, mẫu số
Tỷ lệ thu thành công theo đơn
```

Khử trùng không đồng nghĩa với “chỉ giữ một hàng cho mỗi đơn”. Gộp theo đơn cũng không phải cách sửa lỗi cùng một lượt bị nhận hai lần.

Trước mỗi phép `DISTINCT`, `GROUP BY` hoặc chuyển dữ liệu sang dictionary, hãy nêu được: khóa nào đang xác định thực thể và trường nào được phép khác giữa các hàng?

## 2. Hợp đồng và dữ kiện thanh toán

File `12-payments.csv` có năm cột integer:

```csv
order_id,attempt,captured,refunded,fee
```

Mã đơn và số lần thử phải dương. Các khoản tiền cùng đơn vị và không âm. `refunded` không vượt `captured` của cùng lượt. Mỗi cặp `(order_id, attempt)` xác định một lượt. Hai dòng cùng khóa nhưng khác giá trị tiền cần được báo để đối soát.

Định nghĩa nghiệp vụ của tình huống:

```text
Thực nhận của lượt = captured - refunded - fee
Đơn đã thu = có ít nhất một lượt captured > 0
```

Đơn đã hoàn tiền vẫn được tính là đơn đã thu nếu từng có `captured > 0`. Đây là định nghĩa phải giữ trong bài; không thay bằng “còn tiền sau hoàn” hoặc “thực nhận dương”.

Tập chuẩn gồm 110 lượt của 100 đơn, mô tả đầy đủ theo nhóm:

| Đơn | Lượt | Thu | Hoàn | Phí |
|---|---|---:|---:|---:|
| 1–2 | 1 | 100 | 100 | 1 |
| 3–80 | 1 | 100 | 0 | 1 |
| 81–86 | 1 | 0 | 0 | 1 |
| 81–86 | 2 | 100 | 0 | 1 |
| 87–90 | 1 và 2, mỗi lượt cùng giá trị | 0 | 0 | 1 |
| 91–100 | 1 | 0 | 0 | 1 |

Thứ tự nguồn là đơn 1–80 trước, sau đó đơn 81–90 với lượt 1 rồi lượt 2 của từng đơn, cuối cùng đơn 91–100. Trang A chứa 80 dòng dữ liệu đầu; B chứa 30 dòng còn lại. Header không được tính. Thứ tự này chỉ để chia trang, không phải hợp đồng thứ tự thời gian cho mọi nguồn thanh toán.

Nguồn mẫu trong học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`. Khi tự thực hành, dùng file `12-payments.csv` tương ứng hoặc dựng fixture theo phần 6.

Các số liệu chuẩn:

| Phạm vi | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Dấu chấm trong bảng phân cách hàng nghìn; mã sử dụng các integer như `8600`, `200`, `110` và `8290`.

## 3. Khử trùng theo khóa lượt, kiểm tra cả giá trị

Xét các quan sát:

```csv
81,1,0,0,1
81,2,100,0,1
81,2,100,0,1
```

Hai dòng cuối là cùng một lượt và cùng giá trị. Có thể giữ một bản tại cấp lượt logic, đồng thời đếm một bản sao giống nhau. Dòng đầu có `attempt=1`, nên là một lượt khác và phải được giữ.

Nếu nhận thêm:

```csv
81,2,100,0,2
```

thì đây là xung đột: khóa giống lượt 2 nhưng phí khác. Không tự lấy dòng đầu hoặc dòng cuối làm đúng. Nếu nguồn hỗ trợ sửa phiên bản một lượt, cần một hợp đồng cập nhật có version/thứ tự đáng tin cậy; tình huống hiện tại chưa cung cấp quy tắc ấy.

Khóa và payload cần được phân biệt:

```text
Khóa lượt:       (order_id, attempt)
Payload nghiệp vụ: (captured, refunded, fee)
Metadata nhận:   batch, thời điểm ingest, vị trí truyền...
```

Hai bản sao của cùng lượt có thể khác thời điểm nhận mà vẫn có payload nghiệp vụ giống nhau. Không đưa delivery timestamp vào tiêu chí so sánh bản sao của lượt nếu nó chỉ mô tả lần nhận.

Ngược lại, không chỉ kiểm tra khóa rồi bỏ mọi lần xuất hiện tiếp theo: cách đó che giấu cùng khóa khác số tiền. Trước khi công nhận tập lượt duy nhất, cần hoàn thành kiểm tra xung đột.

## 4. Hai tỷ lệ có mẫu số khác nhau

### Tỷ lệ theo lượt thử

```text
Số lượt đã thu
    = số khóa (order_id, attempt) duy nhất có captured > 0

Tỷ lệ lượt đã thu
    = số lượt đã thu / tổng lượt duy nhất
```

Trong tập chuẩn có 86 lượt `captured > 0` trên 110 lượt:

```text
86 / 110 ≈ 78,18%
```

### Tỷ lệ theo đơn hàng

Đầu tiên tính cờ của từng đơn:

```text
order_has_capture(order)
    = OR(captured > 0 trên các lượt duy nhất của đơn đó)
```

Sau đó:

```text
Tỷ lệ đơn đã thu
    = số đơn có order_has_capture = true
      / số đơn xuất hiện trong tập đang xét
```

Trong tập chuẩn có 86 đơn đã thu trên 100 đơn:

```text
86 / 100 = 86%
```

Tử số cùng bằng 86 trong fixture là vì mỗi đơn đã thu ở đây có đúng một lượt thu tiền. Không được suy rằng số lượt đã thu luôn bằng số đơn đã thu trong mọi dữ liệu.

| Phạm vi | Lượt đã thu / lượt duy nhất | Tỷ lệ theo lượt | Đơn đã thu / đơn | Tỷ lệ theo đơn |
|---|---|---:|---|---:|
| A | 80/80 | 100% | 80/80 | 100% |
| B | 6/30 | 20% | 6/20 | 30% |
| A+B | 86/110 | Khoảng 78,18% | 86/100 | 86% |

Mẫu số 100 chỉ gồm các đơn xuất hiện trong dữ liệu thử thanh toán. Không thể gọi đây là tỷ lệ trên mọi đơn được tạo trong toàn hệ thống nếu chưa có bảng đơn hàng làm mẫu số.

Khi không có đơn hoặc không có lượt trong phạm vi, tỷ lệ tương ứng chưa xác định. Trả `NULL`/`None` hoặc trạng thái không có dữ liệu theo hợp đồng, không tự coi là 0% hoặc 100%.

## 5. Python: tách khử trùng và tổng hợp

Các khối mã ở phần 5–6 có thể ghép vào `payment_grains.py`. Chương trình phục vụ fixture nhỏ; bảng tra khóa trong RAM chưa thay thế trạng thái bền vững khi xử lý nguồn lớn hoặc phục hồi sau crash.

Khối đầu định nghĩa hợp đồng và cách đọc:

```python
from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


FIELDS = ("order_id", "attempt", "captured", "refunded", "fee")
INTEGER_TEXT = re.compile(r"[+-]?[0-9]+")


@dataclass(frozen=True)
class Payment:
    order_id: int
    attempt: int
    captured: int
    refunded: int
    fee: int

    @property
    def key(self):
        return (self.order_id, self.attempt)

    @property
    def money(self):
        return (self.captured, self.refunded, self.fee)


class KeyConflictError(ValueError):
    def __init__(self, conflicts):
        self.conflicts = conflicts
        super().__init__(f"{len(conflicts)} conflicting observations")


def validate(payment):
    values = (
        payment.order_id,
        payment.attempt,
        payment.captured,
        payment.refunded,
        payment.fee,
    )
    if any(type(value) is not int for value in values):
        raise ValueError("INTEGER_REQUIRED")
    if payment.order_id <= 0 or payment.attempt <= 0:
        raise ValueError("NON_POSITIVE_KEY")
    if min(payment.money) < 0:
        raise ValueError("NEGATIVE_MONEY")
    if payment.refunded > payment.captured:
        raise ValueError("REFUND_EXCEEDS_CAPTURED")


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError("HEADER_MISMATCH")
        for record_no, cells in enumerate(reader, start=1):
            if len(cells) != len(FIELDS):
                raise ValueError(f"COLUMN_COUNT: {record_no}")
            if any(INTEGER_TEXT.fullmatch(cell) is None for cell in cells):
                raise ValueError(f"INVALID_INTEGER: {record_no}")
            payment = Payment(*(int(cell, 10) for cell in cells))
            validate(payment)
            yield payment
```

Khối tiếp theo chỉ khử bản sao của lượt, chưa gộp theo đơn:

```python
def normalize_attempts(observations):
    known = {}
    conflicts = []
    delivered = 0
    identical_duplicates = 0

    for payment in observations:
        delivered += 1
        validate(payment)
        previous = known.get(payment.key)

        if previous is None:
            known[payment.key] = payment
        elif previous.money == payment.money:
            identical_duplicates += 1
        else:
            conflicts.append({
                "key": payment.key,
                "reference_money": previous.money,
                "incoming_money": payment.money,
            })

    if conflicts:
        # Không trả tập đã chuẩn hóa như một kết quả đáng tin cậy.
        raise KeyConflictError(conflicts)

    unique = sorted(known.values(), key=lambda item: item.key)
    return {
        "attempts": unique,
        "delivered": delivered,
        "identical_duplicates": identical_duplicates,
    }
```

Hàm dùng bản đầu làm giá trị tham chiếu để mô tả xung đột, nhưng khi có xung đột thì từ chối trả một snapshot đã được công nhận. Nó không có chính sách “dòng đầu thắng”.

Cuối cùng, tổng hợp từ các lượt duy nhất:

```python
def aggregate_orders(unique_attempts):
    orders = {}
    seen_keys = set()

    for payment in unique_attempts:
        validate(payment)
        if payment.key in seen_keys:
            raise ValueError("INPUT_NOT_UNIQUE_BY_ATTEMPT")
        seen_keys.add(payment.key)

        order = orders.setdefault(payment.order_id, {
            "attempts": 0,
            "has_capture": False,
            "captured": 0,
            "refunded": 0,
            "fee": 0,
        })
        order["attempts"] += 1
        order["has_capture"] = (
            order["has_capture"] or payment.captured > 0
        )
        order["captured"] += payment.captured
        order["refunded"] += payment.refunded
        order["fee"] += payment.fee

    return orders


def metrics(unique_attempts):
    orders = aggregate_orders(unique_attempts)
    attempts_count = len(unique_attempts)
    successful_attempts = sum(
        payment.captured > 0 for payment in unique_attempts
    )
    orders_count = len(orders)
    successful_orders = sum(
        order["has_capture"] for order in orders.values()
    )

    captured = sum(order["captured"] for order in orders.values())
    refunded = sum(order["refunded"] for order in orders.values())
    fee = sum(order["fee"] for order in orders.values())

    return {
        "unique_attempts": attempts_count,
        "successful_attempts": successful_attempts,
        "orders": orders_count,
        "successful_orders": successful_orders,
        "attempt_rate": (
            Fraction(successful_attempts, attempts_count)
            if attempts_count else None
        ),
        "order_rate": (
            Fraction(successful_orders, orders_count)
            if orders_count else None
        ),
        "captured": captured,
        "refunded": refunded,
        "fee": fee,
        "net": captured - refunded - fee,
    }


def percentage(value):
    return None if value is None else f"{100 * float(value):.2f}%"
```

Tiền được cộng bằng integer. `Fraction` giữ chính xác tỷ số để đối chiếu; việc chuyển sang float ở `percentage` chỉ phục vụ hiển thị phần trăm. Nên kiểm thử tử số và mẫu số, không chỉ so chuỗi phần trăm đã làm tròn.

Đối với đơn 81, tổng hợp đúng cho kết quả hai lượt, có thu tiền, tổng thu 100, hoàn 0, phí 2 và thực nhận 98. Giữ cả hai lượt là cần thiết để không làm mất phí của lượt đầu.

## 6. Chạy A, B và phát lại B

Nối phần sau vào `payment_grains.py`:

```python
from time import perf_counter


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()

    started = perf_counter()
    source = list(read_csv(args.csv_path))
    if len(source) != 110:
        raise ValueError("FIXTURE_EXPECTED_110_ROWS")

    page_a = source[:80]
    page_b = source[80:]
    cases = {
        "A": page_a,
        "B": page_b,
        "A+B": page_a + page_b,
        "A+B+B": page_a + page_b + page_b,
    }

    for name, observations in cases.items():
        normalized = normalize_attempts(observations)
        report = metrics(normalized["attempts"])
        report["attempt_rate"] = percentage(report["attempt_rate"])
        report["order_rate"] = percentage(report["order_rate"])
        report["delivered"] = normalized["delivered"]
        report["identical_duplicates"] = normalized["identical_duplicates"]
        print(name, json.dumps(report))

    print(json.dumps({
        "input_file_bytes": args.csv_path.stat().st_size,
        "elapsed_seconds": perf_counter() - started,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Lệnh thực hành:

```bash
python payment_grains.py 12-payments.csv
```

Các nhánh A, B, A+B và A+B+B được phân tích độc lập, không cộng báo cáo của chúng thành một tổng mới.

Kỳ vọng ở hai nhánh toàn bộ:

| Chỉ số | A+B | A+B+B |
|---|---:|---:|
| Lượt truyền vào | 110 | 140 |
| Bản sao giống nhau | 0 | 30 |
| Lượt logic duy nhất | 110 | 110 |
| Lượt đã thu | 86 | 86 |
| Đơn | 100 | 100 |
| Đơn đã thu | 86 | 86 |
| Tỷ lệ theo lượt | Khoảng 78,18% | Khoảng 78,18% |
| Tỷ lệ theo đơn | 86% | 86% |
| Thực nhận | 8.290 | 8.290 |

Trong bài minh họa, reader nạp fixture nhỏ vào RAM để chia đúng 80/30. Với nguồn lớn, dùng reader theo lô và trạng thái khóa phù hợp; giữ nguyên phân biệt giữa trang nguồn, batch xử lý và thực thể lượt thử.

### Tạo fixture nếu chưa có CSV

Có thể dùng mô tả nhóm ở phần 2 để dựng đúng nguồn. Đoạn sau tạo file mới với đúng thứ tự chia trang:

```python
import csv

from payment_grains import FIELDS


def sample_rows():
    for order_id in range(1, 81):
        yield (
            order_id, 1, 100,
            100 if order_id in (1, 2) else 0,
            1,
        )

    for order_id in range(81, 91):
        yield (order_id, 1, 0, 0, 1)
        yield (order_id, 2, 100 if order_id <= 86 else 0, 0, 1)

    for order_id in range(91, 101):
        yield (order_id, 1, 0, 0, 1)


with open("12-payments.csv", "x", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(FIELDS)
    writer.writerows(sample_rows())
```

Chế độ tạo mới `"x"` giúp tránh vô tình thay file chuẩn đang dùng. Không chạy đoạn dựng fixture như một bước ghi đè nguồn trước mỗi lần đối soát.

## 7. DuckDB: kiểm tra xung đột trước khi DISTINCT

Để đối chiếu với Python, cần giữ cùng định nghĩa khóa và thành công. Giả sử view `observations` có đúng năm cột integer theo hợp đồng.

Một hàm chuẩn bị view lượt duy nhất:

```python
def prepare_attempt_view(con):
    invalid = con.sql("""
        SELECT *
        FROM observations
        WHERE order_id IS NULL OR attempt IS NULL
           OR captured IS NULL OR refunded IS NULL OR fee IS NULL
           OR order_id <= 0 OR attempt <= 0
           OR captured < 0 OR refunded < 0 OR fee < 0
           OR refunded > captured
    """).fetchall()
    if invalid:
        raise ValueError(f"INVALID_PAYMENT_ROWS: {invalid}")

    conflicts = con.sql("""
        SELECT
            order_id,
            attempt,
            COUNT(DISTINCT captured) AS captured_variants,
            COUNT(DISTINCT refunded) AS refunded_variants,
            COUNT(DISTINCT fee) AS fee_variants
        FROM observations
        GROUP BY order_id, attempt
        HAVING COUNT(DISTINCT captured) > 1
            OR COUNT(DISTINCT refunded) > 1
            OR COUNT(DISTINCT fee) > 1
    """).fetchall()
    if conflicts:
        raise ValueError(f"KEY_CONFLICTS: {conflicts}")

    con.execute("""
        CREATE OR REPLACE TEMP VIEW canonical_attempts AS
        SELECT DISTINCT
            order_id, attempt, captured, refunded, fee
        FROM observations
    """)
```

Thứ tự có ý nghĩa:

1. Kiểm tra null và miền giá trị.
2. Báo xung đột giá trị trong cùng khóa.
3. Chỉ sau đó loại các hàng giống nhau trên năm cột nghiệp vụ.

Nếu cùng khóa có hai payload khác nhau, `SELECT DISTINCT` trên năm cột vẫn giữ cả hai. Nó không giải quyết xung đột khóa. Nếu `DISTINCT` chỉ trên hai cột khóa thì lại không xác định được các khoản tiền phải giữ.

Không thêm metadata lần nhận vào danh sách `DISTINCT` nghiệp vụ, vì hai lần nhận cùng lượt thường có metadata khác nhau. Đồng thời, giữ metadata riêng cho audit và truy vết.

DuckDB phân biệt `COUNT(*)`, `COUNT(expression)` và `COUNT(DISTINCT expression)`; các phép tổng hợp có quy tắc riêng với null và nhóm rỗng. Đó là lý do không dùng hành vi aggregate để âm thầm hợp thức hóa cột bắt buộc bị null. [DuckDB: Aggregate Functions](https://duckdb.org/docs/2.0/sql/functions/aggregates)

### Tổng hợp về một hàng mỗi đơn

Sau khi view `canonical_attempts` đã được chuẩn bị:

```sql
CREATE OR REPLACE TEMP VIEW order_summary AS
SELECT
    order_id,
    COUNT(*) AS attempts,
    MAX(CASE WHEN captured > 0 THEN 1 ELSE 0 END) AS has_capture,
    SUM(captured) AS captured,
    SUM(refunded) AS refunded,
    SUM(fee) AS fee,
    SUM(captured - refunded - fee) AS net
FROM canonical_attempts
GROUP BY order_id;
```

`has_capture` là phép “có ít nhất một lượt đã thu” dưới dạng 0/1. Tổng tiền của đơn lấy từ toàn bộ các lượt duy nhất, gồm lượt thu bằng 0 và lượt đã hoàn tiền.

Tỷ lệ theo đơn:

```sql
SELECT
    COUNT(*) AS orders,
    COALESCE(SUM(has_capture), 0) AS successful_orders,
    100.0 * SUM(has_capture) / NULLIF(COUNT(*), 0)
        AS order_success_percent,
    COALESCE(SUM(captured), 0) AS captured,
    COALESCE(SUM(refunded), 0) AS refunded,
    COALESCE(SUM(fee), 0) AS fee,
    COALESCE(SUM(net), 0) AS net
FROM order_summary;
```

Tỷ lệ theo lượt là một truy vấn khác:

```sql
SELECT
    COUNT(*) AS unique_attempts,
    COALESCE(
        SUM(CASE WHEN captured > 0 THEN 1 ELSE 0 END), 0
    ) AS successful_attempts,
    100.0 * SUM(CASE WHEN captured > 0 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS attempt_success_percent
FROM canonical_attempts;
```

Với tập chuẩn, truy vấn theo đơn trả 100 đơn, 86 đơn đã thu và 86%. Truy vấn theo lượt trả 110 lượt, 86 lượt đã thu và khoảng 78,18%. Tử số/mẫu số rỗng được xử lý riêng với phần hiển thị tổng tiền bằng 0.

Không lấy mẫu số từ view lượt và tử số từ view đơn rồi gọi kết quả là một tỷ lệ thành công có ý nghĩa. Cả tử số lẫn mẫu số phải ở cùng đơn vị và cùng phạm vi dữ liệu.

## 8. Đọc Parquet đã công bố và tạo dữ liệu kiểm thử

Đối với pipeline Parquet, đọc đúng danh sách file được công bố. Ví dụ quy ước manifest có trường `batches`, mỗi lô có danh sách `files`, mỗi file có `path` tương đối so với thư mục output:

```python
import json
from pathlib import Path

import duckdb


root = Path("published")
manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
files = [
    str(root / artifact["path"])
    for batch in manifest["batches"]
    for artifact in batch["files"]
]
if not files:
    raise ValueError("NO_PUBLISHED_FILES")

con = duckdb.connect()
con.read_parquet(files).create_view("observations")
prepare_attempt_view(con)
```

Manifest thực tế có thể có cấu trúc khác; điều cần giữ là danh tính batch, danh sách artifact chính xác và bằng chứng công bố. Không truy vấn cả thư mục chỉ vì file có đuôi Parquet.

Tập file công bố hợp lệ sau phát lại B phải có 110 lượt logic, không có 30 bản sao. Nếu query khử trùng phát hiện 30 bản sao trong chính vùng đã cam kết duy nhất, đó vẫn là lỗi công bố cần báo, dù báo cáo cuối đã loại bản sao và ra đúng số.

| Tầng quan sát | Số hàng kỳ vọng | Bản sao giống nhau được kỳ vọng |
|---|---:|---:|
| Luồng nhận A, B, B | 140 | 30 |
| Tập lượt công bố chuẩn | 110 | 0 |
| Tập đơn tổng hợp | 100 | Không còn ở grain lượt |

Không dùng query khử trùng để làm biến mất chỉ số lỗi chất lượng của tầng trước.

### Kiểm thử SQL trên 140 lượt truyền vào

Nếu muốn kiểm thử riêng logic SQL khử trùng mà chưa cần viết file, có thể đăng ký một Arrow Table vào một kết nối DuckDB mới:

```python
from dataclasses import asdict
from pathlib import Path

import duckdb
import pyarrow as pa

from payment_grains import FIELDS, read_csv


source = list(read_csv(Path("12-payments.csv")))
observations = source[:80] + source[80:] + source[80:]
schema = pa.schema([
    pa.field(name, pa.int64(), nullable=False)
    for name in FIELDS
])
table = pa.Table.from_pylist(
    [asdict(payment) for payment in observations],
    schema=schema,
)
if any(column.null_count for column in table.itercolumns()):
    raise ValueError("UNEXPECTED_NULL")

test_con = duckdb.connect()
test_con.register("observations", table)
prepare_attempt_view(test_con)
```

Đây là nhánh kiểm thử trong bộ nhớ cho 140 quan sát. Nó không thay thế bước đối chiếu với Parquet đã công bố. Schema được truyền tường minh; nếu dữ liệu nguồn lớn hơn phạm vi int64, cần lựa chọn kiểu đích khác theo hợp đồng.

Sau khi chuẩn bị view, chạy các truy vấn ở phần 7 trên `test_con`. Tập canonical phải có 110 hàng và cho cùng kết quả với Python. Với nhánh đọc manifest hợp lệ, canonical cũng có 110 hàng nhưng không cần loại bản sao nào.

## 9. Những cách làm sai dễ cho ra con số có vẻ hợp lý

### Chỉ giữ một dòng cho mỗi order_id

Nếu chọn dòng đầu theo thứ tự fixture, các đơn 81–86 chỉ còn lượt đầu chưa thu tiền. Số đơn đã thu giảm còn 80, dù dữ liệu nguồn có 86 đơn đã thu.

Nếu chọn lượt có `attempt` lớn nhất, cờ đã thu trong fixture này vẫn có thể ra 86 đơn. Tuy nhiên, các lượt đầu của 81–90 bị bỏ, làm mất tổng phí 10. Thực nhận bị tăng từ 8.290 lên 8.300.

Với đơn 81, giữ lượt 2 cho thu 100, phí 1 và thực nhận 99; đúng theo toàn bộ lịch sử phải là phí 2 và thực nhận 98. Tỷ lệ đơn đúng không chứng minh tổng tiền đúng.

Một chỉ số “kết quả lượt cuối” là chỉ số khác và chỉ có nghĩa khi hợp đồng xác định cách chọn lượt cuối. Nó không thay thế định nghĩa “có ít nhất một lượt captured > 0”.

### Dùng số dòng sau phát lại làm mẫu số

Nếu không khử bản sao của B, luồng A+B+B có 140 dòng và 92 dòng `captured > 0`. Tính `92/140` cho khoảng 65,71%, nhưng đây là tỷ lệ trên lượt truyền, không phải tỷ lệ trên lượt logic duy nhất.

Nếu tiếp tục cộng tiền trên dữ liệu truyền lặp, thu thành 9.200, hoàn 200, phí 140, thực nhận 8.860. Những giá trị đó khác tập hợp lệ đã công bố.

### Chỉ nhìn COUNT(DISTINCT order_id)

Với bản sao giống nhau, số đơn phân biệt vẫn là 100 và số đơn có thu phân biệt vẫn là 86. Tỷ lệ theo đơn 86% có thể không đổi ngay cả khi tiền bị cộng hai lần.

Điều này không làm khử trùng trở nên thừa. Nó cho thấy một phép tổng hợp có thể bất biến với bản sao, trong khi các phép tổng khác không bất biến. Cần kiểm tra đồng thời số lượt, khóa, tiền và trạng thái công bố.

### SUM(DISTINCT fee) hoặc DISTINCT trên các khoản tiền

Trong fixture, mọi lượt có `fee=1`. `SUM(DISTINCT fee)` chỉ cộng giá trị 1 một lần, không phải 110 lần. Những đơn hoặc lượt khác nhau được phép có cùng khoản tiền.

Tương tự, `DISTINCT captured, refunded, fee` sẽ gộp các lượt độc lập có cùng bộ giá trị. Danh tính nghiệp vụ không được suy từ số tiền.

### Tự chọn giá trị tiền bằng MIN/MAX

Lấy `MAX(captured)`, `MIN(refunded)`, `MIN(fee)` của cùng khóa xung đột có thể tạo ra một bộ giá trị không tương ứng bất kỳ hàng nguồn nào. Khử trùng hợp lệ phải dựa vào việc payload giống nhau hoặc một quy tắc cập nhật đã được định nghĩa, không phải một cách aggregate tiện lợi.

## 10. Gộp kết quả từ nhiều trang hoặc nhiều batch

Không lấy trung bình đơn giản các phần trăm của trang để tính tỷ lệ toàn bộ.

Trong fixture, tỷ lệ theo đơn của A là 100%, B là 30%. Trung bình không trọng số là 65%, trong khi kết quả đúng của A+B là 86%.

Vì A và B của fixture có tập đơn không chồng nhau, có thể cộng tử số và mẫu số:

```text
(80 + 6) / (80 + 20) = 86 / 100 = 86%
```

Trong dữ liệu tổng quát, cùng một đơn có thể có lượt nằm ở nhiều trang. Khi đó số đơn phân biệt không cộng trực tiếp được giữa các trang. Phải hợp nhất theo `order_id`, gộp cờ “đã thu” bằng OR và giữ đủ các lượt trước khi tính tỷ lệ.

Tương tự, khi xử lý phân tán:

- Khử bản sao theo khóa lượt trên phạm vi cần bảo đảm duy nhất.
- Cộng số lượt và tiền chỉ sau khi đã tránh trùng giữa các phần.
- Hợp nhất trạng thái theo đơn; một đơn chỉ đóng góp một lần vào mẫu số đơn.
- Tính tỷ lệ từ tử số và mẫu số tổng hợp cuối cùng, không từ trung bình các tỷ lệ đã làm tròn.

Nếu dùng Spark hoặc mô hình dbt, đặt tên và kiểm tra độ chi tiết của bảng: bảng lượt duy nhất theo `(order_id, attempt)`; bảng tổng hợp duy nhất theo `order_id`. Không dùng cùng một kiểm tra khóa cho cả hai cấp.

## 11. Tỷ lệ đúng vẫn cần đối soát đầy đủ

Một báo cáo nên giữ cả các số lượng và khoản tiền:

```text
Lượt truyền vào
Lượt duy nhất
Bản sao giống nhau
Khóa xung đột
Đơn
Đơn đã thu
Lượt đã thu
Tổng thu, hoàn, phí, thực nhận
```

Mỗi số đo có phạm vi riêng. Không cộng số quan sát của các lần retry rồi gọi là số lượt duy nhất, và không dùng tỷ lệ theo đơn làm bằng chứng duy nhất rằng các khoản tiền đã được nạp đúng.

Với pipeline công bố Parquet, cần liên kết báo cáo với snapshot hoặc danh sách file cụ thể. Một query chạy trước và một query chạy sau khi tập công bố thay đổi có thể không so sánh cùng dữ liệu.

Khi dừng sau công bố B nhưng trước lưu con trỏ, nguồn có thể trả lại B. Cơ chế công bố phải nhận ra B đã được công nhận hoặc áp dụng kiểm soát khóa tương đương trước khi ghi thêm. Khử trùng trong một query phân tích không thay thế hoàn toàn bảo đảm đó: nó có thể làm báo cáo đúng nhưng vẫn để dữ liệu trùng, chi phí và metadata sai ở tầng lưu trữ.

Bảng tra trong RAM của ví dụ mất khi tiến trình kết thúc. Để phục hồi sau crash, dùng trạng thái khóa/manifest/commit bền vững theo thiết kế hệ thống. Nếu không có bằng chứng lô đã công bố, cần đối soát với đích trước khi quyết định nạp lại.

## 12. Diễn tập mất lượt và ảnh hưởng tới tỷ lệ

Trong nhánh thử độc lập, bỏ lượt thứ hai của đơn 81:

```text
Khóa mất: (81, 2)
captured=100, refunded=0, fee=1
```

Kết quả:

| Chỉ số | Chuẩn | Thiếu (81, 2) |
|---|---:|---:|
| Lượt duy nhất | 110 | 109 |
| Lượt đã thu | 86 | 85 |
| Đơn | 100 | 100 |
| Đơn đã thu | 86 | 85 |
| Tỷ lệ theo lượt | Khoảng 78,18% | Khoảng 77,98% |
| Tỷ lệ theo đơn | 86% | 85% |
| Thu | 8.600 | 8.500 |
| Hoàn | 200 | 200 |
| Phí | 110 | 109 |
| Thực nhận | 8.290 | 8.191 |

Số đơn vẫn là 100 vì đơn 81 còn lượt 1. Lượt đó có `captured=0`, nên không còn lượt nào chứng minh đơn 81 đã thu. Số đơn đã thu giảm một.

Lượt mất có thực nhận 99, vì vậy tổng giảm từ 8.290 xuống 8.191. Không giảm tròn 100 vì đồng thời mất một đơn vị phí.

Một kiểm tra kiểu, miền giá trị và tính duy nhất có thể vẫn vượt qua: mọi hàng còn lại hợp lệ và không trùng. Cần thêm kiểm tra tính đầy đủ bằng tập khóa kiểm soát hoặc nguồn chuẩn độc lập.

Ví dụ chẩn đoán:

```python
from pathlib import Path

from payment_grains import metrics, normalize_attempts, read_csv


source = list(read_csv(Path("12-payments.csv")))
expected = normalize_attempts(source)["attempts"]
observed = [
    payment for payment in expected
    if payment.key != (81, 2)
]

expected_by_key = {payment.key: payment.money for payment in expected}
observed_by_key = {payment.key: payment.money for payment in observed}

missing = expected_by_key.keys() - observed_by_key.keys()
extra = observed_by_key.keys() - expected_by_key.keys()
changed = {
    key for key in expected_by_key.keys() & observed_by_key.keys()
    if expected_by_key[key] != observed_by_key[key]
}

print("missing:", sorted(missing))
print("extra:", sorted(extra))
print("changed:", sorted(changed))
print("observed metrics:", metrics(observed))
```

Kỳ vọng là thiếu đúng `(81, 2)`, không có khóa thừa và không có khóa chung đổi khoản tiền. Đối chiếu hai chiều vẫn cần thiết: chỉ tìm khóa thiếu sẽ bỏ sót trường hợp output có thêm lượt không thuộc nguồn.

Sau sửa, kiểm tra lại từng khóa và ba khoản tiền trước khi đối chiếu tỷ lệ/tổng. Không thay số tiền của một lượt khác để đưa tổng hoặc phần trăm trở lại giá trị mong muốn.

## 13. Các ranh giới nghiệp vụ cần nói rõ

### Hoàn tiền không xóa lịch sử đã thu

Hai đơn 1 và 2 có `captured=100, refunded=100, fee=1`. Mỗi đơn vẫn được tính là đã thu theo định nghĩa của bài, dù thực nhận là `-1`.

Nếu chuyển điều kiện thành `captured - refunded > 0` cho fixture này, số đơn đạt giảm từ 86 xuống 84. Đó là một chỉ số khác về trạng thái tiền còn lại, không phải cách sửa công thức đã thu.

Muốn đo chỉ số khác, đặt tên và định nghĩa tử số/mẫu số riêng. Không thay điều kiện trong cùng một chỉ số rồi so các lần chạy như thể chúng có cùng ngữ nghĩa.

### Không lọc mất mẫu số trước khi tổng hợp

Nếu đặt `WHERE captured > 0` trước khi xây toàn bộ tập đơn, các đơn chưa thu bị loại khỏi dữ liệu. Sau đó đếm số đơn từ tập đã lọc sẽ chỉ thấy 86 đơn; lấy 86 chia 86 cho 100%.

Lọc như vậy phù hợp khi cần danh sách đơn đã thu. Nó không tự cung cấp mẫu số tất cả đơn trong phạm vi. Có thể tính tử số có điều kiện và mẫu số trên toàn tập canonical trong cùng một truy vấn, hoặc tách rõ hai tập có cùng phạm vi.

### “Có từng thu” khác “kết quả cuối cùng”

Điều kiện của bài là tồn tại ít nhất một lượt đã thu. Chỉ số kết quả cuối cần thông tin đủ để xác định thứ tự và trạng thái cuối theo hợp đồng nguồn.

Không lấy thứ tự file, thời gian ingest hoặc lần xuất hiện cuối sau replay làm thứ tự nghiệp vụ. Dữ liệu thực hành không cung cấp timestamp sự kiện để xây tỷ lệ theo ngày hoặc độ trễ từ tạo đơn đến thu tiền.

### Phạm vi dữ liệu là một phần của định nghĩa tỷ lệ

Một tỷ lệ phải nêu tập đơn nào được xét: các đơn có lượt trong fixture, một cohort đơn được tạo trong kỳ hay các đơn có lượt thanh toán trong kỳ. Những mẫu số đó có thể khác nhau.

Với input của bài, có thể tính chính xác trên 100 đơn xuất hiện. Không suy ra số đơn chưa từng có lượt hoặc gán thêm một kỳ thời gian mà dữ liệu không cung cấp.

## 14. Kiểm thử và vận hành theo từng cấp dữ liệu

Các kiểm tra nên gắn với nơi chúng có ý nghĩa:

| Cấp | Bất biến hoặc quy tắc cần kiểm tra |
|---|---|
| Quan sát nguồn | Đếm được lượt nhận, biết batch/phiên và lý do phát lại |
| Validation | Integer, khóa dương, tiền không âm, hoàn không vượt thu |
| Khử trùng | Cùng khóa cùng payload mới là bản sao; xung đột phải được báo |
| Lượt canonical | Mỗi `(order_id, attempt)` đúng một hàng |
| Đơn tổng hợp | Mỗi `order_id` đúng một hàng; số lượt và tiền bảo toàn |
| Báo cáo | Tử số/mẫu số cùng grain, cùng phạm vi, không vượt miền hợp lệ |
| Đối soát output | Khóa và giá trị khớp nguồn/đối chứng ở hai chiều |

Có thể kiểm tra bảo toàn khi chuyển lượt → đơn:

```text
Tổng số lượt ghi trong các đơn = số lượt canonical
Tổng captured theo đơn = tổng captured theo lượt
Tổng refunded theo đơn = tổng refunded theo lượt
Tổng fee theo đơn = tổng fee theo lượt
Số đơn có has_capture = số order_id phân biệt có captured > 0
```

Các phép kiểm tra này phát hiện việc gộp làm mất phí hoặc bỏ lượt. Chúng không tự chứng minh nguồn đã đủ; vẫn cần đối soát với manifest hoặc bảng kiểm soát độc lập như bài mất `(81, 2)`.

Khi có xung đột, lưu khóa, payload tham chiếu/đến sau, nguồn, batch và locator theo chính sách. Không biến xung đột thành một cảnh báo vô hại rồi công bố chỉ số như không có vấn đề.

### Thử riêng dòng sai

Dòng `101,1,100,120,1` phải bị loại do hoàn vượt thu. Có thể kiểm tra độc lập:

```python
from pathlib import Path

from payment_grains import (
    Payment, metrics, normalize_attempts, read_csv,
)


baseline = normalize_attempts(
    list(read_csv(Path("12-payments.csv")))
)["attempts"]
before = metrics(baseline)

try:
    normalize_attempts([Payment(101, 1, 100, 120, 1)])
except ValueError as exc:
    assert str(exc) == "REFUND_EXCEEDS_CAPTURED"
else:
    raise AssertionError("INVALID_PAYMENT_ACCEPTED")

assert metrics(baseline) == before
```

Ca sai không được cộng vào mẫu số đơn, mẫu số lượt hoặc tổng tiền hợp lệ. Kết quả chuẩn vẫn 110 lượt, 100 đơn, 86 đơn đã thu và thực nhận 8.290.

### Thử riêng cùng khóa khác giá trị

```python
from payment_grains import KeyConflictError, Payment, normalize_attempts


try:
    normalize_attempts([
        Payment(81, 2, 100, 0, 1),
        Payment(81, 2, 100, 0, 2),
    ])
except KeyConflictError as exc:
    print(exc.conflicts)
else:
    raise AssertionError("KEY_CONFLICT_WAS_NOT_REPORTED")
```

Hai hàng này đều hợp lệ ở cấp từng dòng. Lỗi chỉ xuất hiện khi đối chiếu danh tính lượt. Điều đó cho thấy validation miền giá trị và kiểm tra tính nhất quán theo khóa là hai việc khác nhau.

### Bằng chứng vận hành

Báo cáo nên lưu số đếm gốc bên cạnh phần trăm: `successful_orders=86`, `orders=100`; `successful_attempts=86`, `unique_attempts=110`. Nhờ vậy, thay đổi mẫu số và sai lệch do làm tròn có thể được phân biệt.

Liên kết báo cáo với schema, phiên bản logic, snapshot đầu vào và tập file công bố. Với Spark/dbt hoặc nhiều công cụ đọc cùng dữ liệu, giữ định nghĩa grain và chỉ số trong hợp đồng chung để tránh mỗi nơi dùng một mẫu số khác.

Khi nộp thời gian và dung lượng, đo trên lần chạy thực tế. `input_file_bytes` trong chương trình là kích thước nguồn, không phải số byte I/O vật lý đã đọc. `elapsed_seconds` bao gồm đọc, các nhánh phân tích và in báo cáo; không gọi đó là thời gian khử trùng thuần túy. Ghi phạm vi đo và phiên bản Python/PyArrow/DuckDB khi so sánh.

## 15. Bài tập thực hành

### Bài 1 — Xác định grain và tỷ lệ

Dùng nhánh B có 30 lượt của 20 đơn, trong đó 6 lượt thu tiền thuộc 6 đơn.

Tính tỷ lệ theo lượt và theo đơn. Giải thích vì sao hai tỷ lệ khác nhau dù tử số đều bằng 6. Nêu khóa duy nhất của bảng lượt và bảng tổng hợp đơn.

### Bài 2 — Một dòng mỗi đơn có đủ không?

Với đơn 81, dữ liệu có:

```csv
81,1,0,0,1
81,2,100,0,1
```

Tính cờ đã thu, tổng phí và thực nhận khi giữ đủ lịch sử. So với cách chỉ giữ lượt đầu và cách chỉ giữ lượt 2.

Sau đó giải thích vì sao chỉ giữ lượt có attempt lớn nhất trên toàn fixture có thể cho đúng 86% nhưng sai thực nhận.

### Bài 3 — Trang B được phát lại

Nhận A, B, B. Hãy lập các số đếm trước và sau khử trùng, tính hai tỷ lệ và đối chiếu tổng thu, hoàn, phí, thực nhận.

Giải thích tại sao `COUNT(DISTINCT order_id)` và số đơn có thu phân biệt có thể không thay đổi ngay cả khi B bị cộng tiền hai lần.

### Bài 4 — Mất lượt và nguyên nhân

Trong nhánh thử riêng, bỏ `(81, 2)`. Tính số lượt, số đơn, số đơn đã thu, hai tỷ lệ và thực nhận. Tìm khóa mất bằng đối chiếu với bảng kiểm soát.

Nêu vì sao kiểm tra kiểu và tính duy nhất vẫn có thể đạt, và cần làm gì sau sửa để tránh một hàng khác bị sửa bù.

### Bài 5 — Đổi định nghĩa mà không đổi tên chỉ số

Một truy vấn đổi điều kiện thành công từ `captured > 0` sang `captured - refunded > 0`. Một truy vấn khác lọc `WHERE captured > 0` trước rồi dùng số đơn còn lại làm mẫu số.

Tính tỷ lệ mà mỗi truy vấn có thể trả cho fixture. Giải thích vì sao chúng không còn đo cùng chỉ số 86/100.

### Bài 6 — Bản sao, xung đột và dữ liệu sai

Thử riêng ba ca:

1. Hai hàng giống hệt `81,2,100,0,1`.
2. Hai hàng cùng khóa `(81,2)` nhưng phí lần lượt là 1 và 2.
3. Hàng `101,1,100,120,1`.

Nêu tầng kiểm tra, kết quả kỳ vọng và bằng chứng cần giữ. Chứng minh baseline hợp lệ không đổi sau các ca thử độc lập.

## 16. Gợi ý tự đối chiếu

### Bài 1

Tỷ lệ theo lượt là `6/30 = 20%`. Tỷ lệ theo đơn là `6/20 = 30%`. Mẫu số lượt đếm các lần thử logic, còn mẫu số đơn đếm các đơn phân biệt.

Bảng lượt duy nhất theo `(order_id, attempt)`. Bảng tổng hợp đơn duy nhất theo `order_id`. Hai khóa không thể dùng thay thế nhau cho cùng một nhiệm vụ.

### Bài 2

Giữ đủ lịch sử: đơn 81 đã thu, tổng phí 2 và thực nhận `100 - 0 - 2 = 98`.

Giữ lượt đầu: không thấy thu, phí 1, thực nhận `-1`; kết luận thành công sai. Chỉ giữ lượt 2: thấy thu, phí 1, thực nhận 99; cờ thành công đúng nhưng tiền sai.

Trong fixture, chọn lượt lớn nhất bỏ 10 lượt đầu có phí của các đơn 81–90, nên tổng phí còn 100 thay vì 110. Thực nhận thành 8.300 thay vì 8.290. Tỷ lệ đơn vẫn có thể 86% vì các cờ của fixture tình cờ không đổi theo lựa chọn đó.

### Bài 3

Trước khử trùng có 140 lượt truyền; sau khử có 110 lượt logic và 30 bản sao giống nhau. Có 86 lượt đã thu, 100 đơn và 86 đơn đã thu. Hai tỷ lệ đúng là khoảng 78,18% theo lượt và 86% theo đơn.

Các tổng đúng vẫn là thu 8.600, hoàn 200, phí 110, thực nhận 8.290. Nếu cộng cả B phát lại, chúng thành 9.200, 200, 140 và 8.860.

Các phép đếm đơn phân biệt và cờ “có ít nhất một lượt thu” không tăng vì một bản sao giống nhau. Sự bất biến này chỉ bảo vệ các phép đo đó, không bảo vệ tổng tiền hoặc số lượt.

### Bài 4

Nhánh lỗi có 109 lượt, 100 đơn, 85 đơn đã thu và 85 lượt đã thu. Tỷ lệ theo đơn là 85%; theo lượt là `85/109`, khoảng 77,98%. Thực nhận bằng 8.191.

Đơn 81 vẫn hiện diện nhờ lượt 1 nhưng không còn lượt thu tiền. Khóa thiếu là `(81, 2)`, có đóng góp thực nhận 99.

Mọi hàng còn lại đều có thể hợp lệ và duy nhất. Sau sửa, kiểm tra tập khóa hai chiều, ba khoản tiền từng khóa, số lượt/đơn, hai tử số/mẫu số và các tổng tiền; không chỉ nhìn phần trăm hoặc một hiệu số tiền.

### Bài 5

Điều kiện chưa hoàn hết loại hai đơn 1 và 2 khỏi tử số, trả `84/100 = 84%` cho fixture. Nó đo một thuộc tính khác với “đã từng thu”.

Lọc chỉ các hàng có thu trước khi lấy mẫu số làm còn 86 đơn, nên có thể trả `86/86 = 100%`. Nó đã bỏ các đơn chưa thu khỏi quần thể đánh giá.

Kết quả 86% của bài cần tử số 86 đơn có ít nhất một lượt thu và mẫu số đầy đủ 100 đơn xuất hiện trong phạm vi.

### Bài 6

Ca 1 là bản sao giống nhau: hai quan sát, một lượt duy nhất, một bản sao. Ca 2 là xung đột payload của cùng lượt: báo `KeyConflictError`, không công nhận một snapshot bằng cách tùy chọn một hàng. Ca 3 bị chặn ở validation miền giá trị với `REFUND_EXCEEDS_CAPTURED`.

Lưu khóa/locator, payload liên quan, mã lỗi và nguồn/batch khi áp dụng trong pipeline. Các ca được thử độc lập, không đưa vào tập chuẩn. Baseline vẫn 110 lượt, 100 đơn, 86 đơn đã thu, tỷ lệ đơn 86% và thực nhận 8.290.
