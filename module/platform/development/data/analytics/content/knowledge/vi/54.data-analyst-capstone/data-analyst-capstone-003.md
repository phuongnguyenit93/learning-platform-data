# Tạo dữ liệu mẫu gồm đơn hàng, dòng hàng, thanh toán và giao dịch hoàn

> **Mục tiêu:** Xây dựng một bộ dữ liệu thương mại điện tử giả lập có cấu trúc quan hệ. Mỗi đơn hàng có thể gồm nhiều dòng hàng, nhiều lần thử thanh toán và một hoặc nhiều giao dịch hoàn tiền. Dữ liệu phải nhất quán về khóa, số tiền, trạng thái và thời gian để có thể dùng cho SQL, Python hoặc R trong các bài phân tích tiếp theo.

Bài học thuộc chương **Dự án tổng hợp Data Analyst** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Một dự án phân tích chỉ có thể kiểm chứng được khi dữ liệu đầu vào có cấu trúc, quy tắc nghiệp vụ và khả năng tái tạo. Bài này tạo nền dữ liệu cho quy trình phân tích từ giá trị đơn hàng đến tiền thực thu và tiền đã hoàn.

**Phạm vi:** Toàn bộ khách hàng, sản phẩm, đơn hàng, số tiền, thời điểm, xác suất trạng thái và thuế trong bài là **dữ liệu tổng hợp phục vụ học tập**. Không dùng dữ liệu cá nhân thật. Thuế suất 8% chỉ là tham số giả lập để minh họa cách tính, không đại diện cho mức thuế hoặc tư vấn thuế thực tế.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Xác định grain của orders, order_items, payments và refunds.
2. Thiết kế khóa chính, khóa ngoại và quan hệ một-nhiều.
3. Mô tả quy tắc tổng tiền, thanh toán thành công và hoàn tiền thành công.
4. Tạo dimension khách hàng và sản phẩm.
5. Sinh dữ liệu giả lập có seed cố định.
6. Giữ nhất quán giữa trạng thái đơn và giao dịch liên quan.
7. Xuất CSV và manifest mô tả dataset.
8. Kiểm tra khóa, số tiền, trạng thái, thời gian và đối soát.
9. Nạp dữ liệu vào cơ sở dữ liệu quan hệ và chạy SQL validation.
10. Tránh double counting khi join các bảng một-nhiều.
11. Phân biệt giá trị đơn, tiền đã thu, tiền đã hoàn và tiền thu ròng.

## 2. Bài toán kinh doanh và phạm vi dữ liệu

Giả sử một ứng dụng đặt mua hàng cần trả lời:

- Có bao nhiêu đơn được tạo, đã thanh toán, hoàn tất và bị hủy?
- Giá trị đơn hàng được cấu thành từ những dòng hàng nào?
- Số tiền thanh toán thành công và số tiền hoàn thành công là bao nhiêu?
- Đơn nào đã thanh toán nhưng sau đó bị hủy và hoàn tiền?
- Sản phẩm hoặc danh mục nào đóng góp nhiều vào giá trị dòng hàng?
- Tỷ lệ đơn có refund thay đổi theo tháng, vùng hoặc phương thức thanh toán ra sao?

Một bảng duy nhất thường không đủ. Mỗi bảng có một mức chi tiết khác nhau:

| Bảng | Grain — ý nghĩa một dòng |
|---|---|
| customers | Một khách hàng giả lập |
| products | Một sản phẩm giả lập |
| orders | Một đơn hàng |
| order_items | Một sản phẩm thuộc một đơn |
| payments | Một lần thử hoặc giao dịch thanh toán |
| refunds | Một giao dịch hoàn tiền |

Bốn bảng orders, order_items, payments và refunds là trọng tâm. Hai bảng customers và products cung cấp thuộc tính mô tả để phân tích theo vùng và danh mục.

## 3. Xác định grain và quan hệ

**Grain** là ý nghĩa của một dòng dữ liệu. Nếu không xác định grain, người phân tích dễ cộng nhầm số tiền hoặc nhân bản bản ghi khi join.

Một đơn có thể có nhiều dòng hàng. Một đơn cũng có thể có nhiều payment record vì khách hàng thử thanh toán thất bại trước khi thành công hoặc chia thanh toán thành nhiều lần. Một payment thành công có thể có nhiều refund record nếu tiền được hoàn theo nhiều đợt.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    ORDERS ||--o{ PAYMENTS : has_attempts
    PAYMENTS ||--o{ REFUNDS : may_generate
```

- Một khách hàng có thể tạo nhiều đơn; mỗi đơn thuộc một khách hàng.
- Một đơn có ít nhất một dòng hàng; một sản phẩm có thể xuất hiện ở nhiều đơn.
- Một đơn có thể chưa có payment thành công hoặc có nhiều payment attempt.
- Một payment có thể không được hoàn, được hoàn một phần hoặc được hoàn thành nhiều giao dịch.

## 4. Quy tắc nghiệp vụ phải đúng

Đây là phần quan trọng hơn số lượng dòng dữ liệu. Hãy xác định invariant trước khi viết generator.

### 4.1. Tính tiền dòng hàng

\[
\text{gross\_line}=\text{quantity}\times\text{unit\_price}
\]

\[
\text{line\_total}
=\text{gross\_line}-\text{discount\_amount}+\text{tax\_amount}
\]

- quantity là số lượng nguyên dương.
- unit_price là giá một đơn vị.
- discount_amount là mức giảm của cả dòng, không phải mỗi sản phẩm.
- tax_amount được tính trên giá trị dòng sau giảm.
- line_total là tiền dòng hàng sau giảm và cộng thuế.

### 4.2. Tính tiền đơn hàng

Trong ví dụ, phí vận chuyển được cộng sau tổng dòng hàng và không tính thêm thuế để giữ bài toán đơn giản:

\[
\text{item\_subtotal}=\sum \text{gross\_line}
\]

\[
\text{item\_discount}=\sum \text{discount\_amount}
\]

\[
\text{item\_tax}=\sum \text{tax\_amount}
\]

\[
\text{total\_amount}
=\text{item\_subtotal}-\text{item\_discount}
+\text{item\_tax}+\text{shipping\_fee}
\]

Không lưu total_amount tùy ý. Tổng đơn phải tái tính được từ dòng hàng và phí.

### 4.3. Thanh toán và hoàn tiền

- Chỉ payment_status = succeeded được tính vào tiền đã thu.
- pending và failed là lần thử, không phải tiền đã thu.
- Với đơn paid hoặc fulfilled, tổng payment thành công bằng total_amount.
- Với đơn pending_payment, chưa có payment thành công.
- Với đơn cancelled, hoặc chưa thu tiền, hoặc đã thu đủ và được hoàn đủ trong dataset minh họa.
- Chỉ refund_status = succeeded được tính là tiền đã hoàn.
- Tổng refund thành công của một payment không được vượt số tiền payment thành công đó.
- Refund phải gắn với đúng payment và cùng order.
- Refund của đơn cancelled được tạo sau cancelled_at; refund của đơn fulfilled được tạo sau fulfilled_at.
- Đơn cancelled đã thu tiền sẽ được hoàn đủ trong quy tắc giả lập này; đơn fulfilled có thể được hoàn một phần.

### 4.4. Thời gian

- Đơn hàng được tạo trước payment.
- Payment thành công có completed_at sau created_at.
- Refund được tạo sau payment thành công.
- Refund thành công có completed_at sau created_at.
- Đơn fulfilled có fulfilled_at; đơn cancelled có cancelled_at.
- Tất cả timestamp dùng UTC; báo cáo địa phương cần chuyển timezone ở lớp phân tích.

## 5. Data dictionary

### 5.1. customers và products

| Bảng | Cột | Ý nghĩa |
|---|---|---|
| customers | customer_id | Khóa khách hàng giả lập |
| customers | region | North, Central, South hoặc Mekong |
| customers | signup_at | Thời điểm đăng ký |
| products | product_id | Khóa sản phẩm giả lập |
| products | category | Home, Electronics, Beauty, Sports hoặc Books |
| products | unit_price | Giá catalog, VND nguyên |

Không tạo tên, email, số điện thoại hoặc địa chỉ thật. customer_id chỉ là mã tổng hợp, không liên kết hệ thống thật.

### 5.2. orders

| Cột | Kiểu gợi ý | Ý nghĩa |
|---|---|---|
| order_id | TEXT | Khóa đơn |
| customer_id | TEXT | Khóa ngoại tới customers |
| created_at | TIMESTAMPTZ | Thời điểm tạo đơn |
| order_status | TEXT | pending_payment, paid, fulfilled, cancelled |
| currency | CHAR(3) | VND trong bài |
| item_subtotal | BIGINT | Tổng dòng trước giảm và thuế |
| item_discount | BIGINT | Tổng giảm giá dòng hàng |
| item_tax | BIGINT | Tổng thuế giả lập |
| shipping_fee | BIGINT | Phí vận chuyển |
| total_amount | BIGINT | Tổng phải trả |
| fulfilled_at | TIMESTAMPTZ, nullable | Thời điểm hoàn tất |
| cancelled_at | TIMESTAMPTZ, nullable | Thời điểm hủy |

### 5.3. order_items

| Cột | Kiểu gợi ý | Ý nghĩa |
|---|---|---|
| order_item_id | TEXT | Khóa dòng hàng |
| order_id | TEXT | Khóa ngoại tới orders |
| product_id | TEXT | Khóa ngoại tới products |
| quantity | INTEGER | Số lượng |
| unit_price | BIGINT | Giá tại thời điểm mua |
| discount_amount | BIGINT | Giảm giá của cả dòng |
| tax_rate | NUMERIC | Thuế suất giả lập |
| tax_amount | BIGINT | Thuế của dòng |
| line_total | BIGINT | Tổng tiền dòng sau giảm và thuế |

Giữ unit_price ngay trên dòng hàng vì giá catalog có thể thay đổi sau thời điểm mua. Không dùng giá hiện tại trong products để tái tạo giá lịch sử.

### 5.4. payments

| Cột | Kiểu gợi ý | Ý nghĩa |
|---|---|---|
| payment_id | TEXT | Khóa giao dịch |
| order_id | TEXT | Khóa ngoại tới orders |
| payment_method | TEXT | card, bank_transfer, e_wallet |
| payment_status | TEXT | succeeded, failed, pending |
| amount | BIGINT | Số tiền của lần thử/giao dịch |
| currency | CHAR(3) | VND |
| provider_reference | TEXT | Mã tham chiếu giả lập duy nhất |
| created_at | TIMESTAMPTZ | Thời điểm tạo |
| completed_at | TIMESTAMPTZ, nullable | Có giá trị khi thành công |

Một payment attempt thất bại vẫn có amount vì đó là số tiền được thử thanh toán. Khi tính tiền đã thu, luôn lọc payment_status = succeeded.

### 5.5. refunds

| Cột | Kiểu gợi ý | Ý nghĩa |
|---|---|---|
| refund_id | TEXT | Khóa giao dịch hoàn |
| order_id | TEXT | Đơn hàng gốc |
| payment_id | TEXT | Payment được hoàn |
| refund_status | TEXT | succeeded, failed, pending |
| amount | BIGINT | Số tiền hoàn |
| reason | TEXT | order_cancelled, item_issue, customer_request |
| created_at | TIMESTAMPTZ | Thời điểm tạo yêu cầu |
| completed_at | TIMESTAMPTZ, nullable | Có giá trị khi hoàn thành công |

Giữ cả payment_id và order_id để truy vấn thuận tiện; dùng khóa ngoại ghép để bảo đảm payment thuộc đúng order.

## 6. Tạo bảng bằng SQL

Ví dụ DDL dùng PostgreSQL. Nếu dùng SQLite, BigQuery, SQL Server hoặc DuckDB, cần điều chỉnh kiểu timestamp, kiểu số và cú pháp constraint.

```sql
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    signup_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    unit_price BIGINT NOT NULL CHECK (unit_price > 0)
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL,
    order_status TEXT NOT NULL CHECK (
        order_status IN (
            'pending_payment', 'paid', 'fulfilled', 'cancelled'
        )
    ),
    currency CHAR(3) NOT NULL CHECK (currency = 'VND'),
    item_subtotal BIGINT NOT NULL CHECK (item_subtotal >= 0),
    item_discount BIGINT NOT NULL CHECK (item_discount >= 0),
    item_tax BIGINT NOT NULL CHECK (item_tax >= 0),
    shipping_fee BIGINT NOT NULL CHECK (shipping_fee >= 0),
    total_amount BIGINT NOT NULL CHECK (total_amount >= 0),
    fulfilled_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    CHECK (item_subtotal >= item_discount),
    CHECK (
        total_amount =
        item_subtotal - item_discount + item_tax + shipping_fee
    ),
    CHECK (
        (order_status = 'fulfilled') = (fulfilled_at IS NOT NULL)
    ),
    CHECK (
        (order_status = 'cancelled') = (cancelled_at IS NOT NULL)
    )
);

CREATE TABLE order_items (
    order_item_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price BIGINT NOT NULL CHECK (unit_price > 0),
    discount_amount BIGINT NOT NULL CHECK (discount_amount >= 0),
    tax_rate NUMERIC(5,4) NOT NULL CHECK (
        tax_rate >= 0 AND tax_rate <= 1
    ),
    tax_amount BIGINT NOT NULL CHECK (tax_amount >= 0),
    line_total BIGINT NOT NULL CHECK (line_total >= 0),
    UNIQUE (order_id, product_id),
    CHECK (discount_amount <= quantity * unit_price),
    CHECK (
        line_total =
        quantity * unit_price - discount_amount + tax_amount
    )
);

CREATE TABLE payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    payment_method TEXT NOT NULL CHECK (
        payment_method IN ('card', 'bank_transfer', 'e_wallet')
    ),
    payment_status TEXT NOT NULL CHECK (
        payment_status IN ('succeeded', 'failed', 'pending')
    ),
    amount BIGINT NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL CHECK (currency = 'VND'),
    provider_reference TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    UNIQUE (payment_id, order_id),
    CHECK (
        (payment_status = 'succeeded') = (completed_at IS NOT NULL)
    ),
    CHECK (completed_at IS NULL OR completed_at >= created_at)
);

CREATE TABLE refunds (
    refund_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    payment_id TEXT NOT NULL,
    refund_status TEXT NOT NULL CHECK (
        refund_status IN ('succeeded', 'failed', 'pending')
    ),
    amount BIGINT NOT NULL CHECK (amount > 0),
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    FOREIGN KEY (payment_id, order_id)
        REFERENCES payments(payment_id, order_id),
    CHECK (
        (refund_status = 'succeeded') = (completed_at IS NOT NULL)
    ),
    CHECK (completed_at IS NULL OR completed_at >= created_at)
);
```

Một số quy tắc không thể kiểm bằng CHECK trên một dòng:
- tổng dòng hàng phải bằng tổng các trường tiền trong order;
- tổng payment thành công phải khớp total_amount theo trạng thái;
- tổng refund thành công không vượt payment thành công;
- đơn hủy sau khi thu tiền phải được hoàn đủ theo quy tắc giả lập.

Các quy tắc nhiều dòng cần query đối soát hoặc pipeline validation.

## 7. Sinh dữ liệu tổng hợp có thể tái tạo bằng Python

Dùng numpy để sinh số ngẫu nhiên có seed và pandas để tổ chức bảng. Không dùng thông tin cá nhân thật. Cùng seed, tham số, code và phiên bản thư viện sẽ tái tạo cùng dataset trong cùng môi trường.

### 7.1. Cài đặt môi trường

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
# source .venv/bin/activate

python -m pip install numpy pandas
```

Lưu phiên bản dependency bằng lockfile hoặc environment file. Bài này không cần Faker vì ID, vùng và danh mục được sinh từ danh sách giả lập; tránh tạo thông tin liên hệ giống dữ liệu người thật.

### 7.2. Script sinh sáu bảng

Code tạo 300 khách hàng, 50 sản phẩm, 1.200 đơn hàng, 1–4 dòng hàng mỗi đơn, payment attempts có thể thành công/thất bại/đang chờ và refund toàn phần/một phần. Tỷ lệ trạng thái chỉ để tạo đủ tình huống học tập, không phải tỷ lệ thực tế.

```python
from pathlib import Path
import json

import numpy as np
import pandas as pd


SEED = 20261215
CURRENCY = "VND"
SYNTHETIC_TAX_RATE = 0.08

ORDER_START = pd.Timestamp("2025-01-01T00:00:00Z")
ORDER_END = pd.Timestamp("2025-12-31T23:59:59Z")
SIGNUP_START = pd.Timestamp("2024-01-01T00:00:00Z")
SIGNUP_END = pd.Timestamp("2024-12-31T23:59:59Z")


def random_timestamp(rng, start, end):
    seconds = int((end - start).total_seconds())
    offset = int(rng.integers(0, seconds + 1))
    return start + pd.to_timedelta(offset, unit="s")


def generate_dataset(
    n_customers=300,
    n_products=50,
    n_orders=1200,
    seed=SEED,
):
    if n_customers < 1 or n_products < 4 or n_orders < 1:
        raise ValueError("customers/orders >= 1 and products >= 4")

    rng = np.random.default_rng(seed)

    customers = pd.DataFrame([
        {
            "customer_id": f"C{i:06d}",
            "region": str(rng.choice(
                ["North", "Central", "South", "Mekong"]
            )),
            "signup_at": random_timestamp(
                rng, SIGNUP_START, SIGNUP_END
            ),
        }
        for i in range(1, n_customers + 1)
    ])

    categories = ["Home", "Electronics", "Beauty", "Sports", "Books"]
    products = pd.DataFrame([
        {
            "product_id": f"PR{i:05d}",
            "category": str(rng.choice(categories)),
            "unit_price": int(rng.integers(20, 501)) * 1_000,
        }
        for i in range(1, n_products + 1)
    ])

    customer_ids = customers["customer_id"].to_numpy()
    product_rows = products.to_dict("records")
    order_rows, item_rows = [], []

    statuses = ["pending_payment", "paid", "fulfilled", "cancelled"]
    status_probabilities = [0.08, 0.22, 0.62, 0.08]

    for order_no in range(1, n_orders + 1):
        order_id = f"O{order_no:07d}"
        created_at = random_timestamp(rng, ORDER_START, ORDER_END)
        customer_id = str(rng.choice(customer_ids))
        item_count = int(rng.integers(1, 5))
        product_indexes = rng.choice(
            n_products, size=item_count, replace=False
        )

        current_items = []
        for line_no, product_index in enumerate(product_indexes, start=1):
            product = product_rows[int(product_index)]
            quantity = int(rng.integers(1, 4))
            unit_price = int(product["unit_price"])
            gross_line = quantity * unit_price
            discount_rate = float(rng.choice(
                [0.00, 0.05, 0.10], p=[0.70, 0.20, 0.10]
            ))
            discount_amount = int(round(gross_line * discount_rate))
            taxable_amount = gross_line - discount_amount
            tax_amount = int(round(
                taxable_amount * SYNTHETIC_TAX_RATE
            ))
            line_total = taxable_amount + tax_amount

            current_items.append({
                "order_item_id": f"{order_id}-L{line_no:02d}",
                "order_id": order_id,
                "product_id": product["product_id"],
                "quantity": quantity,
                "unit_price": unit_price,
                "discount_amount": discount_amount,
                "tax_rate": SYNTHETIC_TAX_RATE,
                "tax_amount": tax_amount,
                "line_total": line_total,
            })

        item_rows.extend(current_items)
        item_subtotal = sum(
            row["quantity"] * row["unit_price"]
            for row in current_items
        )
        item_discount = sum(
            row["discount_amount"] for row in current_items
        )
        item_tax = sum(row["tax_amount"] for row in current_items)
        shipping_fee = int(rng.choice(
            [0, 15_000, 25_000, 35_000],
            p=[0.15, 0.25, 0.40, 0.20],
        ))
        total_amount = (
            item_subtotal - item_discount + item_tax + shipping_fee
        )

        order_status = str(rng.choice(
            statuses, p=status_probabilities
        ))
        fulfilled_at = (
            created_at + pd.Timedelta(hours=int(rng.integers(4, 73)))
            if order_status == "fulfilled" else pd.NaT
        )
        cancelled_at = (
            created_at + pd.Timedelta(days=int(rng.integers(1, 8)))
            if order_status == "cancelled" else pd.NaT
        )

        order_rows.append({
            "order_id": order_id,
            "customer_id": customer_id,
            "created_at": created_at,
            "order_status": order_status,
            "currency": CURRENCY,
            "item_subtotal": item_subtotal,
            "item_discount": item_discount,
            "item_tax": item_tax,
            "shipping_fee": shipping_fee,
            "total_amount": total_amount,
            "fulfilled_at": fulfilled_at,
            "cancelled_at": cancelled_at,
        })

    orders = pd.DataFrame(order_rows)
    order_items = pd.DataFrame(item_rows)
    payment_rows, payments_by_order = [], {}

    def add_payment(order, amount, status):
        payment_id = f"PAY{len(payment_rows) + 1:08d}"
        created_at = order["created_at"] + pd.Timedelta(
            minutes=int(rng.integers(5, 121))
        )
        completed_at = (
            created_at + pd.Timedelta(
                minutes=int(rng.integers(1, 16))
            )
            if status == "succeeded" else pd.NaT
        )
        payment = {
            "payment_id": payment_id,
            "order_id": order["order_id"],
            "payment_method": str(rng.choice(
                ["card", "bank_transfer", "e_wallet"]
            )),
            "payment_status": status,
            "amount": int(amount),
            "currency": CURRENCY,
            "provider_reference": f"PSP-{len(payment_rows) + 1:08d}",
            "created_at": created_at,
            "completed_at": completed_at,
        }
        payment_rows.append(payment)
        payments_by_order.setdefault(
            order["order_id"], []
        ).append(payment)
        return payment

    for order in orders.to_dict("records"):
        total = int(order["total_amount"])
        status = order["order_status"]

        if status == "pending_payment":
            add_payment(order, total, str(rng.choice(["pending", "failed"])))
        elif status == "cancelled":
            if rng.random() < 0.55:
                add_payment(order, total, "succeeded")
            else:
                add_payment(order, total, "failed")
        else:
            if rng.random() < 0.10:
                add_payment(order, total, "failed")
            if rng.random() < 0.20:
                first_part = int(total * 0.40)
                add_payment(order, first_part, "succeeded")
                add_payment(order, total - first_part, "succeeded")
            else:
                add_payment(order, total, "succeeded")

    payments = pd.DataFrame(payment_rows)
    refund_rows = []

    def add_refund(order, payment, amount, status, reason):
        refund_id = f"REF{len(refund_rows) + 1:08d}"
        order_id = order["order_id"]
        order_event_at = (
            order["cancelled_at"]
            if order["order_status"] == "cancelled"
            else order["fulfilled_at"]
        )
        refund_base_at = max(order_event_at, payment["completed_at"])
        created_at = refund_base_at + pd.Timedelta(
            hours=int(rng.integers(1, 73))
        )
        completed_at = (
            created_at + pd.Timedelta(
                hours=int(rng.integers(1, 25))
            )
            if status == "succeeded" else pd.NaT
        )
        refund_rows.append({
            "refund_id": refund_id,
            "order_id": order_id,
            "payment_id": payment["payment_id"],
            "refund_status": status,
            "amount": int(amount),
            "reason": reason,
            "created_at": created_at,
            "completed_at": completed_at,
        })

    for order in orders.to_dict("records"):
        order_id = order["order_id"]
        successful = [
            p for p in payments_by_order.get(order_id, [])
            if p["payment_status"] == "succeeded"
        ]

        if order["order_status"] == "cancelled" and successful:
            for payment in successful:
                add_refund(
                    order, payment, payment["amount"],
                    "succeeded", "order_cancelled"
                )
        elif order["order_status"] == "fulfilled" and successful:
            if rng.random() < 0.12:
                payment = successful[0]
                amount = max(
                    1, int(payment["amount"] * rng.uniform(0.10, 0.35))
                )
                add_refund(
                    order, payment, amount,
                    "succeeded", "item_issue"
                )
            if rng.random() < 0.04:
                payment = successful[-1]
                amount = max(1, int(payment["amount"] * 0.05))
                pending_status = str(rng.choice(["pending", "failed"]))
                add_refund(
                    order, payment, amount,
                    pending_status, "customer_request"
                )

    refunds = pd.DataFrame(
        refund_rows,
        columns=[
            "refund_id", "order_id", "payment_id", "refund_status",
            "amount", "reason", "created_at", "completed_at",
        ],
    )

    tables = {
        "customers": customers,
        "products": products,
        "orders": orders,
        "order_items": order_items,
        "payments": payments,
        "refunds": refunds,
    }
    manifest = {
        "dataset_name": "synthetic_order_payment_refund",
        "schema_version": "1.0.0",
        "seed": seed,
        "currency": CURRENCY,
        "synthetic_tax_rate": SYNTHETIC_TAX_RATE,
        "order_period_utc": [
            ORDER_START.isoformat(), ORDER_END.isoformat()
        ],
        "row_counts": {
            name: int(len(frame)) for name, frame in tables.items()
        },
    }
    return tables, manifest


def validate_dataset(tables):
    customers = tables["customers"]
    products = tables["products"]
    orders = tables["orders"]
    items = tables["order_items"]
    payments = tables["payments"]
    refunds = tables["refunds"]

    assert customers["customer_id"].is_unique
    assert products["product_id"].is_unique
    assert orders["order_id"].is_unique
    assert items["order_item_id"].is_unique
    assert payments["payment_id"].is_unique
    assert refunds["refund_id"].is_unique

    assert set(orders["customer_id"]).issubset(
        set(customers["customer_id"])
    )
    assert set(items["order_id"]).issubset(set(orders["order_id"]))
    assert set(items["product_id"]).issubset(
        set(products["product_id"])
    )
    assert set(payments["order_id"]).issubset(set(orders["order_id"]))

    payment_order = payments.set_index("payment_id")["order_id"]
    assert all(
        payment_order.loc[row.payment_id] == row.order_id
        for row in refunds.itertuples()
    )

    assert (items["quantity"] > 0).all()
    assert (
        items["discount_amount"]
        <= items["quantity"] * items["unit_price"]
    ).all()
    assert (
        items["line_total"]
        == items["quantity"] * items["unit_price"]
        - items["discount_amount"] + items["tax_amount"]
    ).all()

    item_totals = items.assign(
        gross=items["quantity"] * items["unit_price"]
    ).groupby("order_id").agg(
        subtotal=("gross", "sum"),
        discount=("discount_amount", "sum"),
        tax=("tax_amount", "sum"),
        line_total=("line_total", "sum"),
    )
    order_check = orders.set_index("order_id").join(item_totals)

    assert (order_check["item_subtotal"] == order_check["subtotal"]).all()
    assert (order_check["item_discount"] == order_check["discount"]).all()
    assert (order_check["item_tax"] == order_check["tax"]).all()
    assert (
        order_check["total_amount"]
        == order_check["line_total"] + order_check["shipping_fee"]
    ).all()

    captured = (
        payments.loc[payments["payment_status"] == "succeeded"]
        .groupby("order_id")["amount"].sum()
        .reindex(orders["order_id"], fill_value=0)
    )
    refunded = (
        refunds.loc[refunds["refund_status"] == "succeeded"]
        .groupby("order_id")["amount"].sum()
        .reindex(orders["order_id"], fill_value=0)
    )
    indexed_orders = orders.set_index("order_id")
    settled = indexed_orders["order_status"].isin(["paid", "fulfilled"])
    pending = indexed_orders["order_status"].eq("pending_payment")
    cancelled = indexed_orders["order_status"].eq("cancelled")

    assert (
        captured.loc[settled]
        == indexed_orders.loc[settled, "total_amount"]
    ).all()
    assert (captured.loc[pending] == 0).all()
    cancelled_captured = captured.loc[cancelled]
    cancelled_total = indexed_orders.loc[cancelled, "total_amount"]
    assert (
        (cancelled_captured == 0)
        | (cancelled_captured == cancelled_total)
    ).all()
    assert (refunded <= captured).all()

    cancelled_paid = cancelled & (
        captured == indexed_orders["total_amount"]
    )
    assert (
        refunded.loc[cancelled_paid] == captured.loc[cancelled_paid]
    ).all()

    refunds_by_payment = (
        refunds.loc[refunds["refund_status"] == "succeeded"]
        .groupby("payment_id")["amount"].sum()
    )
    payments_by_id = (
        payments.loc[payments["payment_status"] == "succeeded"]
        .set_index("payment_id")["amount"]
    )
    assert (
        refunds_by_payment
        <= payments_by_id.reindex(refunds_by_payment.index)
    ).all()

    # Payment phải hoàn tất trước khi đơn được fulfil/cancel; refund phải
    # phát sinh sau payment thành công và sau sự kiện fulfil/cancel tương ứng.
    successful_payments = payments.loc[
        payments["payment_status"] == "succeeded"
    ]
    order_payment_times = successful_payments.groupby(
        "order_id"
    )["completed_at"].max()
    for order in orders.to_dict("records"):
        latest_payment = order_payment_times.get(order["order_id"])
        if pd.notna(latest_payment) and order["order_status"] == "fulfilled":
            assert order["fulfilled_at"] >= latest_payment
        if pd.notna(latest_payment) and order["order_status"] == "cancelled":
            assert order["cancelled_at"] >= latest_payment

    refund_timing = refunds.merge(
        payments[["payment_id", "completed_at"]],
        on="payment_id",
        suffixes=("_refund", "_payment"),
    ).merge(
        orders[["order_id", "order_status", "fulfilled_at", "cancelled_at"]],
        on="order_id",
    )
    assert (
        refund_timing["created_at"]
        >= refund_timing["completed_at_payment"]
    ).all()
    for row in refund_timing.itertuples():
        event_at = (
            row.cancelled_at
            if row.order_status == "cancelled"
            else row.fulfilled_at
        )
        assert row.created_at >= event_at


def write_dataset(
    tables,
    manifest,
    output_dir="data/synthetic_orders",
):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(output_path / f"{name}.csv", index=False)
    (output_path / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    dataset, manifest = generate_dataset()
    validate_dataset(dataset)
    write_dataset(dataset, manifest)
    print(manifest["row_counts"])
    print(Path("data/synthetic_orders").resolve())
```

### 7.3. Seed và manifest

np.random.default_rng(seed) tạo bộ sinh số ngẫu nhiên có thể tái lập. Để tái tạo dataset, giữ nguyên seed, tham số số lượng, code và phiên bản thư viện.

Manifest lưu tên dataset, schema version, seed, currency, thuế suất giả lập, khoảng thời gian và row count từng bảng. Trong dự án thật, có thể bổ sung code version, dependency lock hash, checksum file và mô tả thay đổi schema.

## 8. File đầu ra mong đợi

Sau khi chạy script, thư mục data/synthetic_orders/ có:

| File | Nội dung | Khóa chính |
|---|---|---|
| customers.csv | Khách hàng giả lập | customer_id |
| products.csv | Sản phẩm giả lập | product_id |
| orders.csv | Đơn hàng | order_id |
| order_items.csv | Dòng hàng | order_item_id |
| payments.csv | Payment attempts/transactions | payment_id |
| refunds.csv | Refund transactions | refund_id |
| manifest.json | Metadata và row count | Không áp dụng |

Số dòng order_items, payments và refunds thay đổi theo seed và xác suất giả lập. Không hardcode rằng mỗi đơn có đúng một dòng hàng hoặc đúng một payment.

## 9. Đối soát dữ liệu bằng SQL

Sau khi nạp CSV vào PostgreSQL và tạo schema, hãy chạy các kiểm tra độc lập. Constraint chặn một số lỗi lúc insert; query vẫn hữu ích khi kiểm tra dữ liệu nhập từ nguồn ngoài hoặc staging chưa bật constraint.

### 9.1. Tổng tiền đơn so với dòng hàng

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS calc_subtotal,
        SUM(discount_amount) AS calc_discount,
        SUM(tax_amount) AS calc_tax,
        SUM(line_total) AS calc_line_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.item_subtotal,
    i.calc_subtotal,
    o.item_discount,
    i.calc_discount,
    o.item_tax,
    i.calc_tax,
    o.total_amount,
    i.calc_line_total + o.shipping_fee AS calc_order_total
FROM orders AS o
JOIN item_totals AS i ON i.order_id = o.order_id
WHERE o.item_subtotal <> i.calc_subtotal
   OR o.item_discount <> i.calc_discount
   OR o.item_tax <> i.calc_tax
   OR o.total_amount <> i.calc_line_total + o.shipping_fee;
```

Kết quả kỳ vọng là **0 dòng**. Nếu có dòng, truy ngược dòng hàng, công thức giảm giá, thuế và phí vận chuyển; không sửa tổng đơn bằng tay để che lỗi.

### 9.2. Thanh toán và hoàn tiền theo trạng thái đơn

```sql
WITH payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'succeeded'
        ) AS captured_amount
    FROM payments
    GROUP BY order_id
),
refund_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE refund_status = 'succeeded'
        ) AS refunded_amount
    FROM refunds
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_status,
    o.total_amount,
    COALESCE(p.captured_amount, 0) AS captured_amount,
    COALESCE(r.refunded_amount, 0) AS refunded_amount
FROM orders AS o
LEFT JOIN payment_totals AS p USING (order_id)
LEFT JOIN refund_totals AS r USING (order_id)
WHERE
    (
        o.order_status IN ('paid', 'fulfilled')
        AND COALESCE(p.captured_amount, 0) <> o.total_amount
    )
    OR (
        o.order_status = 'pending_payment'
        AND COALESCE(p.captured_amount, 0) <> 0
    )
    OR (
        o.order_status = 'cancelled'
        AND COALESCE(p.captured_amount, 0)
            NOT IN (0, o.total_amount)
    )
    OR COALESCE(r.refunded_amount, 0)
        > COALESCE(p.captured_amount, 0)
    OR (
        o.order_status = 'cancelled'
        AND COALESCE(p.captured_amount, 0) = o.total_amount
        AND COALESCE(r.refunded_amount, 0) <> o.total_amount
    );
```

Kết quả kỳ vọng là **0 dòng** theo quy tắc giả lập. Nếu đổi quy tắc nghiệp vụ, cập nhật cả generator và validation; không sửa query để che lỗi dữ liệu.

### 9.3. Refund trên từng payment

```sql
SELECT
    p.payment_id,
    p.amount AS payment_amount,
    COALESCE(
        SUM(r.amount) FILTER (
            WHERE r.refund_status = 'succeeded'
        ),
        0
    ) AS successful_refund_amount
FROM payments AS p
LEFT JOIN refunds AS r ON r.payment_id = p.payment_id
GROUP BY p.payment_id, p.amount
HAVING COALESCE(
    SUM(r.amount) FILTER (
        WHERE r.refund_status = 'succeeded'
    ),
    0
) > p.amount;
```

Kết quả kỳ vọng là 0 dòng. Query phát hiện trường hợp hoàn nhiều lần vượt số tiền đã thu của một payment.

## 10. Tránh double counting khi join

Giả sử một đơn có 3 dòng hàng, 2 payment attempts và 2 refund transactions. Join trực tiếp các bảng con theo order_id có thể tạo \(3 \times 2 \times 2 = 12\) dòng. total_amount và các số tiền ở bảng cha bị lặp; tổng dòng hàng/payment/refund cũng có thể bị nhân bản.

Cách an toàn là **tổng hợp từng bảng con về grain đơn hàng trước**, rồi mới join:

```sql
WITH item_summary AS (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity) AS unit_count,
        SUM(line_total) AS item_value
    FROM order_items
    GROUP BY order_id
),
payment_summary AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'succeeded'
        ) AS captured_amount
    FROM payments
    GROUP BY order_id
),
refund_summary AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE refund_status = 'succeeded'
        ) AS refunded_amount
    FROM refunds
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_status,
    o.total_amount,
    i.line_count,
    i.unit_count,
    COALESCE(p.captured_amount, 0) AS captured_amount,
    COALESCE(r.refunded_amount, 0) AS refunded_amount,
    COALESCE(p.captured_amount, 0)
        - COALESCE(r.refunded_amount, 0) AS net_collected
FROM orders AS o
LEFT JOIN item_summary AS i USING (order_id)
LEFT JOIN payment_summary AS p USING (order_id)
LEFT JOIN refund_summary AS r USING (order_id);
```

net_collected ở đây là **payment thành công trừ refund thành công**. Nó không nhất thiết bằng doanh thu kế toán hoặc doanh thu ghi nhận; ghi nhận doanh thu còn phụ thuộc chính sách kế toán, thời điểm giao hàng, thuế và điều khoản áp dụng.

## 11. Phân biệt các chỉ số tiền

Không dùng chung một từ “doanh thu” cho các đại lượng khác nhau.

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| Created order value | Tổng orders.total_amount của đơn được tạo | Giá trị đơn tạo ra, kể cả đơn chưa thu hoặc bị hủy |
| Captured amount | Tổng payments.amount với status succeeded | Tiền thanh toán đã thành công |
| Successful refund | Tổng refunds.amount với status succeeded | Tiền đã hoàn thành công |
| Net collected | Captured amount − successful refund | Tiền thu ròng theo giao dịch |
| Fulfilled order value | Tổng total_amount của đơn fulfilled | Giá trị đơn đã hoàn tất theo trạng thái giả lập |

Payment thất bại có amount nhưng không được cộng vào captured amount. Refund pending có amount nhưng không được trừ khỏi net collected. Đơn cancelled có total_amount dương nhưng net collected bằng 0 nếu đã thu và hoàn đủ.

## 12. Nạp dữ liệu và khám phá nhanh

Thứ tự nạp theo quan hệ khóa ngoại:

1. Tạo schema và bảng theo DDL.
2. Nạp customers và products.
3. Nạp orders.
4. Nạp order_items và payments.
5. Nạp refunds.
6. So row count từng bảng với manifest.
7. Chạy query kiểm tra tổng tiền và trạng thái.
8. Lưu phiên bản schema và seed cùng dataset.

Khi đọc CSV bằng pandas:
- parse created_at, completed_at, fulfilled_at, cancelled_at thành datetime có timezone;
- giữ tiền ở kiểu số nguyên 64-bit;
- không đọc ID thành số vì có thể mất số 0 đầu;
- giá trị rỗng ở timestamp phải thành null/NaT;
- kiểm tra currency trước khi cộng tiền.

Không cộng trực tiếp số tiền của nhiều currency. Nếu mở rộng đa tiền tệ, cần tỷ giá, thời điểm áp dụng tỷ giá và currency quy đổi riêng.

Ví dụ khám phá bằng pandas:

```python
orders = dataset["orders"]
payments = dataset["payments"]
refunds = dataset["refunds"]
items = dataset["order_items"]

print(orders["order_status"].value_counts(dropna=False))

captured_by_order = (
    payments.loc[payments["payment_status"] == "succeeded"]
    .groupby("order_id")["amount"]
    .sum()
)
refunded_by_order = (
    refunds.loc[refunds["refund_status"] == "succeeded"]
    .groupby("order_id")["amount"]
    .sum()
)

order_view = orders.set_index("order_id").copy()
order_view["captured_amount"] = (
    captured_by_order.reindex(order_view.index, fill_value=0)
)
order_view["refunded_amount"] = (
    refunded_by_order.reindex(order_view.index, fill_value=0)
)
order_view["net_collected"] = (
    order_view["captured_amount"] - order_view["refunded_amount"]
)

print(
    order_view.groupby("order_status")[
        ["total_amount", "captured_amount",
         "refunded_amount", "net_collected"]
    ].sum()
)
print(
    items.groupby("product_id").agg(
        units=("quantity", "sum"),
        line_value=("line_total", "sum"),
    ).sort_values("line_value", ascending=False).head(10)
)
```

Tỷ lệ status, refund và payment failure phản ánh code tạo dữ liệu, không phải hành vi khách hàng ngoài đời.

## 13. Sai lầm thường gặp và cách mở rộng

Các lỗi thường gặp:

1. Không xác định grain: một dòng payment bị hiểu là một đơn.
2. Dùng một bảng phẳng: dòng hàng và payment bị lặp khi join.
3. Chỉ tạo đơn đã thanh toán: thiếu pending, failed, cancelled và refund.
4. Tổng đơn không khớp dòng hàng: không thể đối soát.
5. Cộng mọi payment attempt: payment failed bị tính thành tiền thu.
6. Trừ mọi refund request: refund pending/failed bị tính như tiền đã hoàn.
7. Refund vượt payment: không kiểm soát tổng refund theo giao dịch gốc.
8. Không lưu giá tại thời điểm mua: lịch sử bị thay đổi khi catalog cập nhật.
9. Dùng float cho tiền: sai số dấu phẩy động gây lệch số tiền.
10. Không có seed hoặc manifest: khó tái lập và kiểm tra phiên bản.
11. Timestamp không có timezone: báo cáo theo ngày có thể lệch.
12. Join nhiều bảng con rồi mới sum: tổng tiền bị nhân bản.
13. Gọi order value là revenue: nhầm đơn được tạo với tiền đã thu hoặc doanh thu ghi nhận.

Chỉ mở rộng dataset sau khi phiên bản cơ bản đạt validation:

| Mở rộng | Bổ sung | Câu hỏi có thể trả lời |
|---|---|---|
| Promotions | promotion_id, campaign, coupon | Giảm giá liên hệ với giá trị đơn thế nào? |
| Shipping | carrier, delivery status, delivered_at | Thời gian giao ảnh hưởng hủy/hoàn ra sao? |
| Payment provider | provider, failure_code, latency | Phương thức nào có tỷ lệ thất bại cao? |
| Refund detail | reason code, item_id | Danh mục nào có tỷ lệ hoàn cao? |
| Inventory | stock snapshot, stock movement | Hết hàng ảnh hưởng đơn và hủy thế nào? |
| Multi-currency | currency, fx_rate, fx_at | Giá trị quy đổi theo tiền báo cáo là bao nhiêu? |
| Returns | returned quantity, condition | Refund có gắn với hàng trả lại không? |

Khi thêm bảng, cập nhật grain, khóa, data dictionary, quy tắc nghiệp vụ, generator, manifest/schema version và validation. Không thêm cột chỉ để dataset trông thật hơn nếu không có định nghĩa hoặc cách kiểm tra.

## 14. Checklist nghiệm thu dataset

### Cấu trúc
1. Mỗi bảng có grain được mô tả?
2. Primary key không null và không trùng?
3. Foreign key trỏ đến bản ghi tồn tại?
4. Quan hệ một-nhiều được thể hiện đúng?
5. Tiền dùng integer/decimal, không dùng float?

### Nghiệp vụ
6. Số lượng dòng hàng lớn hơn 0?
7. Discount không vượt gross line?
8. Line total đúng công thức?
9. Order total khớp tổng dòng hàng và shipping?
10. Chỉ payment thành công được tính là captured?
11. Payment thành công khớp order theo quy tắc status?
12. Refund thành công không vượt payment thành công?
13. Đơn hủy đã thu tiền được hoàn đủ theo quy tắc giả lập?
14. Refund và payment có thứ tự thời gian hợp lý?

### Tái lập và phân tích
15. Seed được cố định và lưu trong manifest?
16. Row count được lưu cho từng bảng?
17. CSV parse lại không làm hỏng ID, timestamp hoặc tiền?
18. Có thể chạy lại validation sau import?
19. Query tổng hợp tránh double counting?
20. Metric created order value, captured, refunded và net collected được định nghĩa riêng?

## 15. Bài tập thực hành

Tất cả bài tập dùng dataset giả lập trong bài. Không suy diễn tỷ lệ trong dataset thành tỷ lệ thực tế của doanh nghiệp.

**Bài 1 — Grain.** Nêu grain của bốn bảng cốt lõi và giải thích vì sao payments có thể có nhiều dòng cho một order.

**Bài 2 — Tính line total.** Một dòng có quantity 2, unit price 100.000 VND, discount 10.000 VND và tax 8% trên phần sau giảm. Tính tax_amount và line_total theo quy tắc làm tròn số nguyên.

**Bài 3 — Tính order total.** Đơn có item subtotal 500.000, item discount 20.000, item tax 38.400 và shipping fee 25.000 VND. Tính total_amount.

**Bài 4 — Payment attempt.** Một đơn có payment failed 200.000 VND và payment succeeded 200.000 VND. Captured amount là bao nhiêu? Vì sao không cộng cả hai?

**Bài 5 — Split payment.** Đơn 1.000.000 VND được thanh toán thành hai giao dịch succeeded 400.000 và 600.000 VND. Kiểm tra invariant nào?

**Bài 6 — Refund một phần.** Payment succeeded 500.000 VND có hai refund succeeded 50.000 và 75.000 VND. Tính refunded amount và net collected.

**Bài 7 — Refund pending.** Payment 300.000 VND thành công, refund 100.000 VND đang pending. Net collected tạm tính là bao nhiêu?

**Bài 8 — Hủy đơn.** Đơn 800.000 VND đã thanh toán thành công rồi bị hủy. Theo quy tắc dataset cơ bản, tổng refund thành công phải bằng bao nhiêu?

**Bài 9 — Khóa ngoại.** Vì sao refunds nên kiểm tra cặp payment_id, order_id thay vì chỉ kiểm tra payment_id?

**Bài 10 — Double counting.** Một order có 4 order items và 2 payment records. Join trực tiếp hai bảng con có thể sinh bao nhiêu dòng? Điều này ảnh hưởng thế nào tới tổng tiền?

**Bài 11 — Giá lịch sử.** Vì sao order_items lưu unit_price tại thời điểm mua thay vì luôn lấy giá từ products?

**Bài 12 — Tái lập.** Nêu bốn thành phần cần giữ để có thể tái tạo dataset.

**Bài 13 — Metric.** Phân biệt created order value, captured amount, successful refund và net collected.

**Bài 14 — Validation.** Nêu ba kiểm tra cross-row mà một CHECK constraint trên một dòng không thể đảm bảo.

**Bài 15 — Mở rộng.** Đề xuất hai bảng hoặc trường mới để nghiên cứu nguyên nhân refund; nêu grain và khóa của phần mở rộng.

## 16. Đáp án và ghi nhớ

### 16.1. Đáp án

1. orders: một đơn; order_items: một sản phẩm trong đơn; payments: một payment attempt/transaction; refunds: một refund transaction. Có nhiều payment vì retry, nhiều lần capture hoặc chia khoản thu.
2. Gross line = \(2 \times 100.000 = 200.000\). Sau giảm = 190.000. Thuế = \(190.000 \times 8\% = 15.200\). Line total = 205.200 VND.
3. \(500.000 - 20.000 + 38.400 + 25.000 = 543.400\) VND.
4. Captured = 200.000 VND. Chỉ succeeded là tiền đã thu; failed chỉ là lần thử.
5. Tổng payment succeeded theo order phải bằng 1.000.000 VND; cả hai payment phải cùng order và currency.
6. Refund = 125.000 VND; net collected = \(500.000 - 125.000 = 375.000\) VND.
7. Net collected tạm tính = 300.000 VND vì refund pending chưa hoàn thành công.
8. Tổng refund succeeded phải bằng 800.000 VND theo quy tắc đơn hủy đã thu tiền.
9. Khóa ghép bảo đảm payment được tham chiếu thuộc đúng order; nếu chỉ kiểm tra payment ID, order ID trong refund có thể không khớp giao dịch.
10. Có thể tạo \(4 \times 2 = 8\) dòng. Tổng order/payment bị lặp theo số dòng join; phải aggregate từng bảng con về order trước.
11. Giá catalog có thể thay đổi; dòng hàng cần giữ giá đã áp dụng tại thời điểm giao dịch để tái tạo lịch sử.
12. Seed, code version, tham số đầu vào và phiên bản dependency/schema; manifest giúp kiểm row count và cấu hình.
13. Created order value là tổng giá trị đơn được tạo; captured là tiền payment thành công; refund là tiền đã hoàn thành công; net collected là captured trừ refund.
14. Ví dụ: tổng dòng hàng bằng tổng trên order; tổng payment succeeded khớp total theo status; tổng refund theo payment không vượt payment. Các điều kiện này cần aggregate/query hoặc pipeline test.
15. Ví dụ refund_items có grain một sản phẩm được hoàn trong một refund, khóa refund_item_id, FK tới refund_id và order_item_id; hoặc return_cases có grain một hồ sơ trả hàng, khóa return_case_id, FK tới order/customer. Cần quy tắc quantity hoàn không vượt quantity mua.

### 16.2. Ghi nhớ

- Xác định grain trước khi tạo bảng hoặc join.
- orders, order_items, payments và refunds có mức chi tiết khác nhau.
- Tổng đơn phải tính lại được từ dòng hàng, giảm giá, thuế giả lập và phí vận chuyển.
- Chỉ payment/refund succeeded được tính vào captured/refunded amount.
- Giữ giá tại thời điểm mua và liên kết refund với đúng payment/order.
- Kiểm tra constraint từng dòng lẫn invariant nhiều dòng.
- Cố định seed, lưu manifest và phiên bản môi trường để tái tạo.
- Tổng hợp bảng con trước khi join để tránh double counting.
- Phân biệt order value, captured amount, refund và net collected.
- Dữ liệu giả lập tốt là dữ liệu có quy tắc rõ, có lỗi có thể phát hiện và có thể dùng để trả lời câu hỏi phân tích.

