# Thêm đơn B đặt tháng 2 giá 120, thu 50 trong tháng và thu 70 vào tháng 3

Một đơn hàng được tạo trong tháng 2 với tổng giá trị 120 đơn vị tiền tệ. Khách thanh toán 50 trong tháng 2 và thanh toán nốt 70 trong tháng 3. Nếu báo cáo chỉ dựa vào ngày đặt đơn, toàn bộ giá trị 120 xuất hiện ở tháng 2. Nếu báo cáo dựa vào ngày nhận tiền, dòng tiền xuất hiện thành hai phần ở hai tháng. Hai góc nhìn này đều hữu ích, nhưng trả lời hai câu hỏi khác nhau.

Đây là tình huống capstone để kiểm tra một năng lực nền tảng của Data Analyst: chuyển dữ liệu sự kiện thành các chỉ số đúng ngữ nghĩa, đối soát được và đủ rõ để hỗ trợ quyết định. Analyst phải theo dõi vòng đời đơn hàng, phân biệt giá trị đơn, khoản thu và doanh thu được ghi nhận; sau đó xây dựng báo cáo theo tháng, giải thích số dư chưa thu và trình bày giới hạn dữ liệu.

Bài **“Thêm đơn B đặt tháng 2 giá 120, thu 50 trong tháng và thu 70 vào tháng 3”** thuộc chương **Dự án tổng hợp Data Analyst**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Dữ kiện bắt buộc của tình huống:** đơn B được đặt trong tháng 2, giá trị 120; thu 50 trong tháng 2 và thu 70 trong tháng 3. Để minh họa code, bài giả định năm phân tích là 2026, ngày đặt là 10/02/2026, hai lần thu là 20/02/2026 và 05/03/2026. Các ngày cụ thể và đơn vị tiền tệ “ĐV” chỉ là giả định kỹ thuật; không phải dữ liệu thật. Không có thông tin về ngày giao hàng/nghiệm thu, hóa đơn hoặc chính sách ghi nhận doanh thu, vì vậy không suy ra doanh thu kế toán từ ngày đặt đơn hay ngày thu tiền.

## 1. Mục tiêu capstone

Hoàn thành dự án, người học có thể:

1. Chuyển một tình huống giao dịch thành câu hỏi phân tích, phạm vi và đầu ra cần bàn giao.
2. Phân biệt giá trị đơn đặt (booked order value), tiền thu (cash collection) và doanh thu được ghi nhận (recognized revenue).
3. Mô hình hóa đơn hàng và các lần thanh toán thành hai bảng có grain riêng.
4. Tổng hợp số liệu theo tháng đặt đơn và tháng nhận tiền mà không đếm trùng.
5. Tính số tiền đã thu, số tiền còn lại theo giá trị đơn và tỷ lệ thu lũy kế.
6. Xây dựng bảng luân chuyển số dư chưa thu theo tháng.
7. Viết truy vấn SQL và pipeline Python để đối soát dữ liệu.
8. Kiểm tra khóa, khóa ngoại, khoản thu trùng, khoản thu vượt giá trị đơn và kỳ dữ liệu thiếu.
9. Thiết kế dashboard giúp người quản lý phân biệt bookings với collections.
10. Trình bày kết luận, giới hạn và câu hỏi cần thêm dữ liệu để trả lời.
11. Đề xuất kiểm soát dữ liệu và KPI theo dõi vòng đời thanh toán.
12. Bàn giao phân tích có thể tái lập, kiểm tra và giải thích.

## 2. Đề bài và câu hỏi kinh doanh

Nhóm kinh doanh muốn biết:

- Đơn B đóng góp bao nhiêu vào giá trị đơn đặt trong tháng 2?
- Thực tế tiền được thu ở tháng nào và số tiền mỗi tháng là bao nhiêu?
- Cuối tháng 2 còn bao nhiêu giá trị đơn chưa thu?
- Đến cuối tháng 3, đơn đã được thu đủ hay chưa?
- Báo cáo bookings, collections và doanh thu ghi nhận nên được trình bày thế nào để người đọc không hiểu nhầm?
- Cần bổ sung dữ liệu nào để xác định doanh thu kế toán, công nợ phải thu và hiệu quả bán hàng?

**Đơn vị tiền tệ trong ví dụ là ĐV.** Không gán ký hiệu VND/USD vì đề bài không chỉ định loại tiền. Khi triển khai thực tế, phải ghi currency code và quy tắc quy đổi.

### 2.1. Dữ kiện được cung cấp

| Thuộc tính | Giá trị |
| --- | --- |
| Mã đơn | B |
| Tháng đặt đơn | Tháng 2 |
| Giá trị đơn | 120 ĐV |
| Tiền thu trong tháng 2 | 50 ĐV |
| Tiền thu trong tháng 3 | 70 ĐV |
| Tổng tiền đã thu | 120 ĐV |
| Ngày giao hàng/nghiệm thu | Chưa được cung cấp |
| Ngày xuất hóa đơn | Chưa được cung cấp |
| Chính sách ghi nhận doanh thu | Chưa được cung cấp |

### 2.2. Giả định kỹ thuật để minh họa

Để code có thể chạy với ngày cụ thể, giả định:

- Kỳ phân tích là tháng 2 và tháng 3 năm 2026.
- Ngày đặt đơn là 10/02/2026.
- Khoản thu 50 được ghi nhận ngày 20/02/2026.
- Khoản thu 70 được ghi nhận ngày 05/03/2026.
- Cả hai khoản thu được phân bổ cho đơn B.
- Không có hủy đơn, hoàn tiền, phí, thuế, chiết khấu hoặc điều chỉnh.
- Tất cả số tiền dùng cùng một loại tiền tệ.
- Không có số dư đầu kỳ của đơn B trước khi đơn được đặt.

Các giả định này chỉ phục vụ ví dụ. Trong dự án thật, dùng ngày và trạng thái từ hệ thống nguồn, không tự điền ngày còn thiếu.

## 3. Phân biệt ba khái niệm cốt lõi

Một lỗi báo cáo phổ biến là gọi mọi con số liên quan đến đơn hàng là “doanh thu”. Cần tách ít nhất ba khái niệm:

| Khái niệm | Ý nghĩa | Thời điểm trong tình huống B |
| --- | --- | --- |
| **Giá trị đơn đặt (booked order value)** | Giá trị đơn được ghi nhận khi đơn được xác nhận theo định nghĩa nghiệp vụ | Tháng 2: 120 ĐV |
| **Tiền thực thu (cash collection)** | Tiền đã nhận và được đối soát vào khoản thanh toán | Tháng 2: 50 ĐV; tháng 3: 70 ĐV |
| **Doanh thu ghi nhận (recognized revenue)** | Giá trị được ghi nhận khi đáp ứng điều kiện theo chính sách kế toán và nghĩa vụ thực hiện | Chưa xác định vì thiếu dữ liệu giao hàng/nghiệm thu và chính sách ghi nhận |

Ngày đặt đơn không tự động là ngày ghi nhận doanh thu. Ngày thu tiền cũng không tự động là ngày ghi nhận doanh thu. Một khoản thanh toán trước có thể là tiền nhận trước hoặc khoản nợ phải trả theo chính sách áp dụng; một khoản phải thu có thể được ghi nhận khi quyền thu tiền trở nên vô điều kiện. Cần tham chiếu chính sách kế toán, hợp đồng và sự kiện thực hiện nghĩa vụ.

Trong bài này, chỉ tính **giá trị đơn đặt** và **tiền thu**. Không tính recognized revenue hoặc trade accounts receivable vì thiếu bằng chứng cần thiết.

### 3.1. Vì sao không thể gọi 120 là doanh thu tháng 2?

Đề bài cho biết đơn được đặt trong tháng 2. Thông tin đó đủ để đưa 120 vào bookings tháng 2 nếu trạng thái đơn đáp ứng định nghĩa “đặt thành công”. Nhưng để xác định doanh thu ghi nhận, cần biết hàng hóa/dịch vụ được cung cấp khi nào, nghĩa vụ nào đã hoàn thành và chính sách ghi nhận nào áp dụng.

### 3.2. Vì sao không thể gọi 50 và 70 là doanh thu của hai tháng?

Đây là các khoản tiền thu theo ngày thanh toán. Chúng mô tả dòng tiền, không tự mô tả thời điểm doanh nghiệp hoàn thành nghĩa vụ cung cấp hàng hóa/dịch vụ.

## 4. Mô hình dữ liệu đúng grain

Không nên lưu một dòng đơn B với các cột “tháng 2 thu 50” và “tháng 3 thu 70” trong bảng đơn hàng nếu hệ thống cần hỗ trợ nhiều lần thanh toán. Nên tách thực thể đơn hàng và sự kiện thanh toán.

### 4.1. Bảng orders

Grain: một dòng cho một đơn hàng.

| order_id | order_date | order_value | currency |
| --- | --- | ---: | --- |
| B | 2026-02-10 | 120 | UNIT |

### 4.2. Bảng payments

Grain: một dòng cho một sự kiện thanh toán/thu tiền.

| payment_id | order_id | paid_at | amount | currency |
| --- | --- | --- | ---: | --- |
| PB-01 | B | 2026-02-20 | 50 | UNIT |
| PB-02 | B | 2026-03-05 | 70 | UNIT |

Mỗi payment có mã riêng, liên kết về order_id. Nếu một khoản thanh toán được hoàn lại, cần ghi sự kiện refund riêng hoặc mô hình hóa điều chỉnh có dấu và trạng thái; không âm thầm sửa lịch sử thanh toán ban đầu.

### 4.3. Bảng fulfillment hoặc revenue recognition cần có trong hệ thống thật

Để tính recognized revenue, cần thêm dữ liệu tối thiểu như:

- order_id hoặc contract/performance obligation id.
- Ngày giao hàng, nghiệm thu hoặc thời điểm nghĩa vụ được hoàn thành.
- Giá trị phân bổ cho từng nghĩa vụ nếu hợp đồng có nhiều thành phần.
- Trạng thái hoàn thành/hủy/hoàn trả.
- Chính sách và phương pháp ghi nhận được phê duyệt.
- Ngày hiệu lực và lịch sử điều chỉnh.

Nếu chỉ có orders và payments, dashboard nên ghi “recognized revenue: chưa đủ dữ liệu” thay vì tự gán bằng booked value hoặc cash received.

## 5. Tính toán thủ công cho đơn B

### 5.1. Bookings theo tháng đặt đơn

Đơn B được đặt trong tháng 2 với giá trị 120:

| Tháng | Đơn mới đặt | Booked order value |
| --- | ---: | ---: |
| Tháng 2 | 1 | 120 ĐV |
| Tháng 3 | 0 | 0 ĐV |
| **Tổng** | **1** | **120 ĐV** |

### 5.2. Collections theo tháng nhận tiền

| Tháng | Sự kiện thu tiền | Cash collected |
| --- | --- | ---: |
| Tháng 2 | PB-01 | 50 ĐV |
| Tháng 3 | PB-02 | 70 ĐV |
| **Tổng** |  | **120 ĐV** |

### 5.3. Số dư giá trị đơn chưa thu

Trong phạm vi ví dụ không có hủy, hoàn tiền hoặc điều chỉnh:

\[
OutstandingOrderValue_t
=
CumulativeBookedValue_t
-
CumulativeCashCollected_t
\]

| Chỉ số | Cuối tháng 2 | Cuối tháng 3 |
| --- | ---: | ---: |
| Giá trị đơn lũy kế | 120 | 120 |
| Tiền thu lũy kế | 50 | 120 |
| Giá trị đơn chưa thu lũy kế | 70 | 0 |
| Tỷ lệ thu lũy kế | 41,67% | 100% |

Lưu ý: “giá trị đơn chưa thu” là phép đối soát thương mại đơn giản trong tình huống. Nó chỉ tương đương số dư công nợ phải thu khi thỏa điều kiện ghi nhận khoản phải thu và không có các khoản điều chỉnh khác. Không tự gọi số dư 70 là trade receivable nếu chưa biết hóa đơn, điều khoản thanh toán và thời điểm quyền thu tiền trở nên vô điều kiện.

### 5.4. Tỷ lệ thu lũy kế

Cuối tháng 2:

\[
CollectionRate_{Feb}=\frac{50}{120}\times100
=41,67\%
\]

Cuối tháng 3:

\[
CollectionRate_{Mar}=\frac{50+70}{120}\times100
=100\%
\]

Tỷ lệ thu tháng 3 theo **dòng tiền phát sinh trong tháng** so với giá trị đơn là \(70/120=58,33\%\). Tỷ lệ thu lũy kế cuối tháng 3 là 100%. Hai cách tính trả lời hai câu hỏi khác nhau; khi hiển thị cần đặt tên rõ.

## 6. Bảng luân chuyển số dư theo tháng

Một báo cáo quản trị có thể trình bày:

\[
ClosingBalance_t
=
OpeningBalance_t
+
NewBookedValue_t
-
CashApplied_t
-
Adjustments_t
\]

Với ví dụ không có điều chỉnh:

| Chỉ tiêu | Tháng 2 | Tháng 3 |
| --- | ---: | ---: |
| Số dư đầu kỳ | 0 | 70 |
| Giá trị đơn mới | 120 | 0 |
| Tiền thu áp dụng cho đơn | 50 | 70 |
| Hủy/hoàn/điều chỉnh | 0 | 0 |
| **Số dư cuối kỳ** | **70** | **0** |

Kiểm tra từng kỳ:

- Tháng 2: \(0+120-50=70\).
- Tháng 3: \(70+0-70=0\).

Số dư được mang từ tháng 2 sang tháng 3. Không ghi khoản thu 70 vào bookings tháng 3; nó là collection của một đơn đã đặt trong tháng 2.

## 7. Những chỉ số nên đưa vào báo cáo

| KPI | Công thức/định nghĩa | Đơn B |
| --- | --- | ---: |
| Booked order value | Tổng giá trị đơn đặt trong kỳ | Tháng 2: 120 |
| Cash collected | Tổng khoản thu được đối soát trong kỳ | Tháng 2: 50; tháng 3: 70 |
| Cumulative collection | Tổng cash applied lũy kế đến cuối kỳ | Tháng 2: 50; tháng 3: 120 |
| Uncollected order value | Booked value lũy kế − cash applied lũy kế | Tháng 2: 70; tháng 3: 0 |
| Collection rate to date | Cumulative cash / eligible booked value | Tháng 2: 41,67%; tháng 3: 100% |
| Order count | Số đơn đặt thành công trong kỳ | Tháng 2: 1; tháng 3: 0 |
| Recognized revenue | Theo sự kiện hoàn thành nghĩa vụ và chính sách ghi nhận | Chưa xác định |

Không dùng collection rate của một tháng bằng cash tháng đó chia booked value của tháng đó nếu các khoản thu trong tháng đến từ đơn của nhiều tháng khác nhau. Nếu muốn đo collection performance theo cohort đặt đơn, hãy liên kết từng khoản thu với đơn gốc và tính lũy kế theo tuổi đơn (days/months since order).

## 8. SQL: tổng hợp bookings và collections riêng

Ví dụ dùng PostgreSQL. Các tham số thời gian dùng đầu kỳ inclusive và đầu kỳ kế tiếp exclusive. Cột paid_at được giả định là timestamptz; lọc và gom tháng theo múi giờ Asia/Ho_Chi_Minh. Dữ liệu giả định đã dùng cùng currency và payment đã được đối soát.

### Ô 1 — Tạo bảng tổng hợp bookings và collections theo tháng

~~~sql
WITH months AS (
    SELECT generate_series(
        DATE '2026-02-01',
        DATE '2026-03-01',
        INTERVAL '1 month'
    )::date AS month_start
),
cohort_orders AS (
    SELECT
        order_id,
        order_date,
        order_value
    FROM orders
    WHERE order_date >= DATE '2026-02-01'
      AND order_date < DATE '2026-04-01'
      AND order_status = 'confirmed'
),
monthly_orders AS (
    SELECT
        DATE_TRUNC('month', order_date)::date AS month_start,
        COUNT(DISTINCT order_id) AS orders_booked,
        SUM(order_value) AS booked_order_value
    FROM cohort_orders
    GROUP BY 1
),
monthly_collections AS (
    SELECT
        DATE_TRUNC(
            'month',
            p.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(p.amount) AS cash_collected
    FROM payments p
    JOIN cohort_orders o
      ON o.order_id = p.order_id
    WHERE p.paid_at >= TIMESTAMPTZ '2026-02-01 00:00:00+07'
      AND p.paid_at < TIMESTAMPTZ '2026-04-01 00:00:00+07'
      AND p.payment_status = 'settled'
    GROUP BY 1
),
monthly_flow AS (
    SELECT
        m.month_start,
        COALESCE(o.orders_booked, 0) AS orders_booked,
        COALESCE(o.booked_order_value, 0) AS booked_order_value,
        COALESCE(p.cash_collected, 0) AS cash_collected
    FROM months m
    LEFT JOIN monthly_orders o
      ON o.month_start = m.month_start
    LEFT JOIN monthly_collections p
      ON p.month_start = m.month_start
)
SELECT
    month_start,
    orders_booked,
    booked_order_value,
    cash_collected,
    SUM(booked_order_value) OVER (
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_booked,
    SUM(cash_collected) OVER (
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_collected,
    SUM(booked_order_value - cash_collected) OVER (
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_uncollected_net_flow
FROM monthly_flow
ORDER BY month_start;
~~~

Truy vấn trên phù hợp để minh họa tổng luồng khi các khoản thu trong kỳ được áp dụng cho các đơn thuộc phạm vi phân tích. Trong dữ liệu thật có thể có thu tiền từ đơn cũ, thu trước, hoàn tiền hoặc khoản thu chưa phân bổ. Khi đó không được lấy bookings tháng trừ collections tháng rồi gọi phần chênh lệch là số dư công nợ chính xác. Cần phân bổ payment về order_id và xây dựng roll-forward theo từng đơn.

### Ô 2 — Đối soát tiền thu theo từng đơn trước khi tổng hợp

~~~sql
WITH payments_by_order AS (
    SELECT
        order_id,
        SUM(amount) AS total_collected
    FROM payments
    WHERE payment_status = 'settled'
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_date,
    o.order_value,
    COALESCE(p.total_collected, 0) AS total_collected,
    o.order_value - COALESCE(p.total_collected, 0)
        AS uncollected_order_value
FROM orders o
LEFT JOIN payments_by_order p
  ON p.order_id = o.order_id
WHERE o.order_id = 'B';
~~~

Tổng hợp payments về một dòng/order trước khi join để tránh nhân bản order_value khi một đơn có nhiều lần thanh toán. Trong hệ thống thực tế, cần kiểm tra khoản thu vượt giá trị đơn và phân biệt overpayment với dữ liệu lỗi.

## 9. Python: dựng dữ liệu sự kiện và đối soát

### Ô 3 — Tạo hai bảng với grain riêng

~~~python
import numpy as np
import pandas as pd

orders = pd.DataFrame(
    [
        {
            "order_id": "B",
            "order_date": "2026-02-10",
            "order_value": 120.0,
            "currency": "UNIT",
            "order_status": "confirmed",
        }
    ]
)

payments = pd.DataFrame(
    [
        {
            "payment_id": "PB-01",
            "order_id": "B",
            "paid_at": "2026-02-20",
            "amount": 50.0,
            "currency": "UNIT",
            "payment_status": "settled",
        },
        {
            "payment_id": "PB-02",
            "order_id": "B",
            "paid_at": "2026-03-05",
            "amount": 70.0,
            "currency": "UNIT",
            "payment_status": "settled",
        },
    ]
)

orders["order_date"] = pd.to_datetime(
    orders["order_date"],
    errors="raise",
)
payments["paid_at"] = pd.to_datetime(
    payments["paid_at"],
    errors="raise",
)

# Fixture dùng ngày lịch địa phương không kèm timezone.
# Với timestamp production, chuyển về timezone nghiệp vụ trước khi lấy tháng.

assert orders["order_id"].is_unique
assert payments["payment_id"].is_unique
assert payments["order_id"].isin(orders["order_id"]).all()
assert (payments["amount"] > 0).all()
assert orders["currency"].nunique() == 1
assert payments["currency"].nunique() == 1
assert set(orders["currency"]) == set(payments["currency"])
~~~

### Ô 4 — Tổng hợp thanh toán theo đơn và đối soát

~~~python
payments_by_order = (
    payments.loc[payments["payment_status"].eq("settled")]
    .groupby("order_id", as_index=False)
    .agg(
        total_collected=("amount", "sum"),
        payment_count=("payment_id", "nunique"),
    )
)

order_reconciliation = orders.merge(
    payments_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
)

order_reconciliation["total_collected"] = (
    order_reconciliation["total_collected"].fillna(0)
)
order_reconciliation["uncollected_order_value"] = (
    order_reconciliation["order_value"]
    - order_reconciliation["total_collected"]
)

assert np.isclose(
    order_reconciliation.loc[0, "total_collected"],
    120.0,
)
assert np.isclose(
    order_reconciliation.loc[0, "uncollected_order_value"],
    0.0,
)
assert (
    order_reconciliation["total_collected"]
    <= order_reconciliation["order_value"]
).all()
~~~

Điều kiện khoản thu không vượt giá trị đơn phù hợp với tình huống này. Với dữ liệu thực tế, không nên loại mọi khoản thu vượt giá trị đơn như lỗi một cách tự động: có thể là tiền đặt cọc cho nhiều đơn, overpayment, phí bổ sung hoặc khoản chưa phân bổ. Hãy đưa vào hàng đợi kiểm tra.

### Ô 5 — Tính bookings và collections theo tháng

~~~python
orders["order_month"] = (
    orders["order_date"].dt.to_period("M").dt.to_timestamp()
)
payments["payment_month"] = (
    payments["paid_at"].dt.to_period("M").dt.to_timestamp()
)

cohort_orders = orders.loc[
    orders["order_status"].eq("confirmed")
    & orders["order_date"].ge(pd.Timestamp("2026-02-01"))
    & orders["order_date"].lt(pd.Timestamp("2026-04-01"))
].copy()

monthly_orders = (
    cohort_orders
    .groupby("order_month")
    .agg(
        orders_booked=("order_id", "nunique"),
        booked_order_value=("order_value", "sum"),
    )
)

cohort_payments = payments.loc[
    payments["payment_status"].eq("settled")
    & payments["order_id"].isin(cohort_orders["order_id"])
].copy()

monthly_collections = (
    cohort_payments
    .groupby("payment_month")
    .agg(cash_collected=("amount", "sum"))
)

calendar = pd.date_range(
    "2026-02-01",
    "2026-03-01",
    freq="MS",
)

monthly = pd.DataFrame(index=calendar)
monthly.index.name = "month"

monthly = monthly.join(monthly_orders).join(monthly_collections)
monthly = monthly.fillna(0)

monthly["cumulative_booked"] = (
    monthly["booked_order_value"].cumsum()
)
monthly["cumulative_collected"] = (
    monthly["cash_collected"].cumsum()
)
monthly["closing_uncollected_order_value"] = (
    monthly["cumulative_booked"]
    - monthly["cumulative_collected"]
)
monthly["collection_rate_to_date"] = (
    monthly["cumulative_collected"]
    / monthly["cumulative_booked"].replace(0, np.nan)
)

assert monthly["orders_booked"].tolist() == [1, 0]
assert monthly["booked_order_value"].tolist() == [120.0, 0.0]
assert monthly["cash_collected"].tolist() == [50.0, 70.0]
assert monthly["closing_uncollected_order_value"].tolist() == [
    70.0, 0.0
]
assert np.isclose(
    monthly.loc["2026-02-01", "collection_rate_to_date"],
    50 / 120,
)
assert np.isclose(
    monthly.loc["2026-03-01", "collection_rate_to_date"],
    1.0,
)

print(monthly)
~~~

### Ô 6 — Kiểm tra roll-forward theo tháng

~~~python
monthly["opening_uncollected_order_value"] = (
    monthly["closing_uncollected_order_value"].shift(1).fillna(0)
)

monthly["calculated_closing"] = (
    monthly["opening_uncollected_order_value"]
    + monthly["booked_order_value"]
    - monthly["cash_collected"]
)

assert np.allclose(
    monthly["calculated_closing"],
    monthly["closing_uncollected_order_value"],
)

assert np.isclose(
    monthly.loc["2026-02-01", "calculated_closing"],
    70.0,
)
assert np.isclose(
    monthly.loc["2026-03-01", "calculated_closing"],
    0.0,
)
~~~

Phép roll-forward trên giả định mọi khoản thu trong hai tháng thuộc các đơn trong cùng population và không có hủy/hoàn/điều chỉnh. Nếu có payment của đơn cũ, cần phân bổ theo order_id trước rồi mới tính số dư từng đơn; không thể suy ra chính xác chỉ từ hai bảng tổng tháng.

## 10. Tránh lỗi join fanout và double counting

Nếu join trực tiếp một order với hai payment rows, order B xuất hiện hai dòng. Khi đó, nếu cộng order_value sau join, kết quả thành \(120+120=240\), sai gấp đôi.

Ví dụ sai:

~~~sql
SELECT
    SUM(o.order_value) AS booked_value,
    SUM(p.amount) AS cash_collected
FROM orders o
JOIN payments p
  ON p.order_id = o.order_id
WHERE o.order_id = 'B';
~~~

Kết quả sai của booked_value là240, trong khi cash_collected là120.

Cách đúng là:

- Tổng hợp payment theo order_id trước khi join, hoặc
- Tính bookings và collections ở hai query riêng, sau đó join theo kỳ đã tổng hợp.
- Dùng kiểm tra uniqueness và join validation.
- Không dùng DISTINCT để che lỗi fanout nếu chưa hiểu nguyên nhân.

Một lỗi khác là join theo tháng thay vì order_id. Khi một tháng có nhiều đơn và nhiều lần thu, join hai bảng fact theo month có thể tạo tích Descartes trong từng tháng. Hãy tổng hợp từng fact về cùng grain tháng trước khi join.

## 11. Dashboard capstone

Dashboard nên có các vùng thông tin tách biệt:

### 11.1. KPI cards

- Booked order value trong tháng.
- Cash collected trong tháng.
- Cumulative cash collected.
- Closing uncollected order value.
- Collection rate to date.
- Recognized revenue: chỉ hiển thị khi có nguồn và quy tắc ghi nhận hợp lệ.

### 11.2. Biểu đồ theo tháng

Dùng biểu đồ cột nhóm hoặc đường riêng cho:

- Booked order value theo order month.
- Cash collected theo payment month.
- Closing uncollected order value theo tháng.

Không đặt bookings và collections thành một chuỗi “revenue” duy nhất. Nếu dùng chung biểu đồ, phải ghi nhãn và đơn vị rõ ràng.

### 11.3. Bảng drill-down theo đơn

| Order | Order month | Order value | Collected to date | Uncollected | Latest payment date |
| --- | --- | ---: | ---: | ---: | --- |
| B | Tháng 2 | 120 | 120 | 0 | 05/03/2026 |

Với dữ liệu nhiều đơn, bổ sung trạng thái, tuổi khoản chưa thu, số lần thanh toán, khoản chưa phân bổ và cảnh báo quá hạn theo điều khoản thanh toán.

### 11.4. Ghi chú định nghĩa trên dashboard

Hiển thị tooltip hoặc phần mô tả:

- Booked value theo ngày đơn được xác nhận.
- Collections theo ngày tiền được đối soát.
- Uncollected order value là giá trị đơn còn chưa được đối chiếu tiền thu theo mô hình đơn giản.
- Recognized revenue theo chính sách kế toán và dữ liệu hoàn thành nghĩa vụ; không đồng nhất với bookings hoặc collections.

## 12. Phân tích nâng cao khi có thêm dữ liệu

Tình huống B chỉ có một đơn và hai lần thu. Khi có nhiều đơn, có thể mở rộng:

### 12.1. Collection cohort

Nhóm đơn theo tháng đặt rồi theo dõi tỷ lệ thu sau 0, 1, 2, 3 tháng. Ví dụ cohort tháng 2 có thể thu 41,67% ngay trong tháng đặt và 100% vào tháng kế tiếp trong tình huống B.

Cần bảo đảm cohort đủ maturity trước khi so sánh. Cohort mới chưa có đủ thời gian thu tiền không nên bị xem là thu kém hơn cohort cũ.

### 12.2. Aging của số dư chưa thu

Nếu có ngày đến hạn và điều khoản thanh toán, chia số dư thành:

- Chưa đến hạn.
- Quá hạn 1–30 ngày.
- Quá hạn 31–60 ngày.
- Quá hạn 61–90 ngày.
- Quá hạn trên 90 ngày.

Không thể tính aging chính xác chỉ từ ngày đặt đơn; cần due date, invoice/receivable recognition và lịch sử phân bổ tiền thu.

### 12.3. Dự báo collections

Với nhiều đơn lịch sử, có thể dự báo xác suất và thời điểm thu theo tuổi đơn, điều khoản, nhóm khách hàng và lịch sử thanh toán. Phải tránh dùng thông tin tương lai khi tạo feature tại thời điểm dự báo và đánh giá trên các cohort đã trưởng thành.

Không xây mô hình dự báo từ một đơn B. Dữ liệu đơn lẻ chỉ minh họa phép đối soát, không đủ để huấn luyện hay kiểm định mô hình.

## 13. Kiểm soát chất lượng dữ liệu

| Kiểm tra | Điều kiện cần xem | Xử lý khi lỗi |
| --- | --- | --- |
| Khóa đơn | order_id duy nhất trong bảng orders | Kiểm tra duplicate hoặc versioning |
| Khóa thanh toán | payment_id duy nhất | Chặn duplicate ingestion |
| Liên kết | payment.order_id tồn tại trong orders | Đưa khoản thu orphan vào hàng đợi |
| Số tiền | amount dương cho settled payment | Xem refund/adjustment riêng |
| Currency | Payment và order cùng currency hoặc có FX record | Không cộng khác tiền tệ trực tiếp |
| Đối soát | Tổng thu được phân bổ không vượt giá trị có thể thu nếu không có overpayment hợp lệ | Kiểm tra phân bổ/overpayment |
| Trạng thái | Chỉ lấy trạng thái confirmed/settled theo canonical rule | Không đếm pending hoặc failed |
| Thời gian | Timestamp hợp lệ và cùng timezone rule | Chuẩn hóa và ghi as-of |
| Hoàn tiền | Refund được ghi nhận riêng và liên kết giao dịch gốc | Không xóa payment ban đầu |
| Tính đầy đủ | Kỳ đã đủ thời gian ingest/backfill | Gắn cờ preliminary nếu chưa hoàn chỉnh |

## 14. Khuyến nghị và giới hạn kết luận

Từ dữ kiện B, analyst có thể kết luận:

- Booked order value tháng 2 là120 ĐV.
- Cash collected tháng 2 là50 ĐV.
- Cash collected tháng 3 là70 ĐV.
- Tổng tiền đã thu đến cuối tháng 3 là120 ĐV.
- Giá trị đơn chưa thu theo phép đối soát đơn giản là70 ĐV cuối tháng 2 và0 cuối tháng 3.

Analyst **chưa thể** kết luận:

- Recognized revenue tháng 2 hoặc tháng 3.
- Số dư trade accounts receivable chính xác.
- Khoản thu 70 có đúng hạn hay quá hạn.
- Biên lợi nhuận hoặc hiệu quả kinh doanh của đơn.
- Tỷ lệ thu tiền của toàn bộ khách hàng/doanh nghiệp.
- Thời gian thu tiền trung bình hoặc xác suất chậm thanh toán.

Để trả lời các câu hỏi còn thiếu, yêu cầu thêm dữ liệu về hóa đơn, điều khoản thanh toán, due date, giao hàng/nghiệm thu, refund, chi phí, currency, customer và các đơn tương tự trong lịch sử.

### 14.1. Mẫu khuyến nghị quản trị

> “Đơn B được đặt trong tháng 2 với giá trị120 ĐV. Doanh nghiệp thu50 ĐV trong tháng 2 và70 ĐV trong tháng 3; tổng tiền thu đến cuối tháng 3 đạt120 ĐV. Số dư giá trị đơn chưa thu giảm từ70 ĐV cuối tháng 2 về0 cuối tháng 3 theo đối soát đơn giản. Báo cáo bookings cần ghi nhận120 ĐV trong tháng 2, trong khi báo cáo cash collections ghi nhận50 ĐV tháng 2 và70 ĐV tháng 3. Chưa đủ dữ liệu để xác định thời điểm ghi nhận doanh thu kế toán hoặc aging công nợ. Cần đối chiếu hóa đơn, ngày hoàn thành nghĩa vụ và điều khoản thanh toán trước khi kết luận về recognized revenue và receivables.”

### 14.2. Sản phẩm bàn giao và rubric đánh giá

Một bộ bàn giao capstone nên có các tệp hoặc phần nội dung sau:

| Sản phẩm | Nội dung cần có | Tỷ trọng đánh giá |
| --- | --- | ---: |
| Metric contract | Định nghĩa bookings, collections, recognized revenue, currency và trạng thái | 15% |
| Mô hình dữ liệu | Grain, khóa, quan hệ orders/payments và xử lý refund/unapplied cash | 15% |
| SQL/Python | Truy vấn, tổng hợp đúng kỳ, kiểm tra join fanout và tái lập kết quả | 25% |
| Đối soát | Bảng tháng, tỷ lệ thu, roll-forward và assertion khớp số | 20% |
| Dashboard | KPI cards, xu hướng theo tháng, drill-down và chú thích định nghĩa | 10% |
| Diễn giải | Kết luận đúng phạm vi, nêu dữ kiện thiếu và hành động tiếp theo | 10% |
| Tái lập | Code/query version, as-of timestamp và kiểm tra chất lượng | 5% |
| **Tổng** |  | **100%** |

Không đạt yêu cầu nếu báo cáo gọi 120 là recognized revenue chỉ vì đơn được đặt trong tháng 2, gọi 50/70 là doanh thu chỉ vì đã thu tiền, hoặc cộng trực tiếp raw orders với raw payments làm nhân bản giá trị đơn. Điểm số cần phản ánh tính đúng ngữ nghĩa và khả năng đối soát, không chỉ hình thức dashboard.

## 15. Bài tập thực hành

**Bài 1 — Phân loại chỉ số.** Với đơn B, xác định con số nào thuộc booked order value, cash collection và recognized revenue. Giải thích vì sao không thể suy ra recognized revenue.

**Bài 2 — Tổng hợp theo tháng.** Tạo bảng tháng 2 và tháng 3 gồm số đơn đặt, booked value và cash collected.

**Bài 3 — Tỷ lệ thu.** Tính collection rate lũy kế cuối tháng 2 và cuối tháng 3. Phân biệt tỷ lệ thu tháng 3 với tỷ lệ thu lũy kế cuối tháng 3.

**Bài 4 — Roll-forward.** Tính opening, new booked value, cash applied và closing uncollected order value cho từng tháng.

**Bài 5 — Grain dữ liệu.** Vì sao orders và payments cần hai bảng riêng? Nêu grain của từng bảng và khóa liên kết.

**Bài 6 — Join fanout.** Nếu join một order với hai payment rows rồi SUM(order_value), kết quả sẽ là bao nhiêu? Giải thích cách sửa.

**Bài 7 — SQL.** Viết truy vấn tổng hợp payments theo order_id trước khi join orders. Thêm điều kiện để lọc settled payments.

**Bài 8 — Python.** Viết assertion kiểm tra tổng tiền thu bằng120, số dư cuối tháng2 bằng70 và cuối tháng3 bằng0.

**Bài 9 — Refund.** Nếu tháng 4 hoàn lại20 ĐV cho khách, cần thêm sự kiện và điều chỉnh báo cáo thế nào? Vì sao không xóa khoản thu tháng2/tháng3?

**Bài 10 — Khoản thu chưa phân bổ.** Nếu có khoản thu50 nhưng chưa xác định order_id, có được gán vào đơn B không? Cần làm gì?

**Bài 11 — Công nợ.** Vì sao uncollected order value chưa chắc bằng trade accounts receivable? Nêu các trường cần có để tính receivable và aging.

**Bài 12 — Revenue recognition.** Liệt kê dữ liệu cần có để xác định recognized revenue của đơn B theo chính sách ghi nhận.

**Bài 13 — Dashboard.** Đề xuất tối thiểu năm KPI/visual và tên nhãn để tránh nhầm bookings với collections.

**Bài 14 — Capstone review.** Viết một đoạn kết luận cho quản lý chỉ dùng dữ kiện đã có; phân biệt điều đã biết, điều chưa biết và hành động cần tiếp theo.

## 16. Đáp án tự đối chiếu

1. **Bài 1:** Booked order value là120 ĐV trong tháng2. Cash collection là50 ĐV tháng2 và70 ĐV tháng3. Recognized revenue chưa xác định vì thiếu ngày và bằng chứng hoàn thành nghĩa vụ cùng chính sách ghi nhận.

2. **Bài 2:** Tháng2: một đơn, booked value120, cash50. Tháng3: không có đơn mới, booked value0, cash70. Tổng hai tháng: booked120, cash120.

3. **Bài 3:** Cuối tháng2:50/120=41,67%. Cuối tháng3:120/120=100%. Cash tháng3 chia giá trị đơn là70/120=58,33%, đây là tỷ lệ dòng tiền riêng tháng3 so với giá trị đơn, không phải collection rate lũy kế.

4. **Bài 4:** Tháng2 opening0 + booked120 − cash50 = closing70. Tháng3 opening70 + booked0 − cash70 = closing0.

5. **Bài 5:** Orders có một dòng/đơn; payments có một dòng/sự kiện thu. Một đơn có thể có nhiều lần thu nên tách bảng để lưu lịch sử và tránh nhân bản order value. Khóa liên kết là order_id; payment_id là khóa riêng của payment.

6. **Bài 6:** Join tạo hai dòng order B, nên SUM(order_value)=240 thay vì120. Tổng hợp payments theo order_id trước khi join hoặc tổng hợp hai fact riêng theo tháng rồi mới join.

7. **Bài 7:** Dùng CTE payments_by_order với GROUP BY order_id, SUM(amount), WHERE payment_status='settled', rồi LEFT JOIN vào orders theo order_id. Không join raw payment rows trực tiếp trước khi tổng hợp.

8. **Bài 8:** Các kiểm tra cần có: tổng payment settled=120; order B collected=120; closing balance tháng2=70; tháng3=0; balance không âm trong fixture. Dùng np.isclose cho số thực khi cần.

9. **Bài 9:** Thêm refund event−20 có refund_id, original payment/order reference, refund date và status. Báo cash refund tháng4 và net cash flow sau refund; giữ nguyên lịch sử khoản thu gốc để audit. Nếu refund ảnh hưởng revenue/receivable, áp dụng chính sách tương ứng.

10. **Bài 10:** Không tự gán. Giữ khoản thu ở trạng thái unapplied/unallocated cash, tìm chứng từ hoặc xác nhận từ nguồn có thẩm quyền, rồi phân bổ có audit trail. Nếu chưa xác định, không tính vào collection của B.

11. **Bài 11:** Quyền đòi tiền có thể phụ thuộc hóa đơn, điều khoản và việc hoàn thành nghĩa vụ; giá trị đơn chưa thu chỉ là chênh lệch đơn giản. Cần invoice_id, issue date, due date, receivable recognition date, payment allocation, credit note, refund và write-off để tính AR/aging.

12. **Bài 12:** Cần contract/performance obligation, ngày giao hàng/nghiệm thu, trạng thái hoàn thành, giá trị phân bổ, chính sách ghi nhận, điều chỉnh và bằng chứng hệ thống. Ngày đặt và ngày thu tiền riêng lẻ không đủ.

13. **Bài 13:** KPI gồm booked value theo order month, cash collected theo payment month, cumulative collection, uncollected order value, collection rate to date và recognized revenue nếu có nguồn. Dùng nhãn riêng cho bookings, collections, outstanding và recognized revenue.

14. **Bài 14:** Kết luận mẫu ở mục14.1. Chỉ nêu bookings120 tháng2, collections50 tháng2 và70 tháng3, số dư đơn chưa thu giảm70 về0; nêu recognized revenue và AR chưa thể xác định; yêu cầu thêm invoice, fulfillment và payment terms.

## 17. Checklist bàn giao capstone

### Phạm vi và ngữ nghĩa
- [ ] Câu hỏi kinh doanh và kỳ báo cáo được xác định.
- [ ] Booked order value, cash collection và recognized revenue có định nghĩa riêng.
- [ ] Currency, timezone, trạng thái đơn và trạng thái thanh toán được ghi.
- [ ] Không suy ra doanh thu kế toán từ ngày đặt hoặc ngày thu tiền.

### Mô hình và đối soát
- [ ] Orders có grain một dòng/đơn và khóa duy nhất.
- [ ] Payments có grain một dòng/sự kiện và payment_id duy nhất.
- [ ] Payment được liên kết đúng order_id.
- [ ] Payments được tổng hợp trước khi join orders.
- [ ] Khoản thu settled, refund và unapplied cash được xử lý riêng.
- [ ] Bookings theo order month và collections theo payment month.
- [ ] Roll-forward số dư khớp opening + additions − applications ± adjustments.
- [ ] Số liệu tháng và lũy kế được đối soát với nguồn.

### Báo cáo và bàn giao
- [ ] Dashboard dùng nhãn bookings/collections rõ ràng.
- [ ] Số dư chưa thu không bị tự động gọi là trade receivable khi thiếu điều kiện.
- [ ] Recognized revenue chỉ xuất hiện khi có dữ liệu và chính sách hợp lệ.
- [ ] Kết luận tách điều đã biết, điều chưa biết và giả định.
- [ ] Code, query, metric contract và as-of timestamp được lưu.
- [ ] Có owner xử lý khoản thu chưa phân bổ và sai lệch đối soát.

## 18. Ghi nhớ

- Đơn B có giá trị120 ĐV và được đặt trong tháng2.
- Tiền thu là50 ĐV trong tháng2 và70 ĐV trong tháng3.
- Bookings gắn với ngày đơn được xác nhận; collections gắn với ngày nhận tiền.
- Recognized revenue phụ thuộc việc hoàn thành nghĩa vụ và chính sách ghi nhận, không tự bằng bookings hoặc cash.
- Cuối tháng2, giá trị đơn chưa thu theo đối soát đơn giản là70 ĐV; cuối tháng3 là0.
- Orders và payments có grain khác nhau; một đơn có thể có nhiều sự kiện thu.
- Tổng hợp payments theo order_id trước khi join để tránh join fanout và double counting.
- Khoản thu chưa phân bổ, refund, overpayment và điều chỉnh cần trạng thái/sự kiện riêng.
- Uncollected order value không tự động bằng trade accounts receivable.
- Báo cáo quản trị phải tách bookings, cash collections, outstanding balance và recognized revenue.
- Với dữ liệu chỉ có một đơn, không thể suy ra xu hướng, tỷ lệ thu chung hoặc xây mô hình dự báo đáng tin cậy.

Quy trình **“chốt ngữ nghĩa → tách orders/payments → tổng hợp đúng grain → phân bổ khoản thu → tính bookings và collections theo tháng → roll-forward số dư → đối soát → công bố giới hạn → yêu cầu dữ liệu còn thiếu”** giúp DATA_ANALYTICS biến một giao dịch có nhiều lần thanh toán thành báo cáo đúng nghĩa và có thể kiểm tra.

