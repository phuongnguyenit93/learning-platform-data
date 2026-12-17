# Đối chiếu ngày đặt hàng với ngày thanh toán và ngày hoàn tiền

Một đơn thuê thiết bị có thể được **đặt trong tháng 11**, **thanh toán trong tháng 12** và **hoàn tiền vài ngày sau đó**. Nếu nhóm phân tích gộp cả ba sự kiện vào ngày tạo đơn, báo cáo theo tháng có thể làm sai lệch lượng tiền thu, tỷ lệ thanh toán và số tiền hoàn thực tế. Ngược lại, nếu chỉ nhìn giao dịch thanh toán trong tháng 12, ta có thể kết luận nhầm rằng mọi khoản thu đó đều bắt nguồn từ đơn mới của tháng 12.

Bài học nằm trong chương **Bài toán kinh doanh với SQL** thuộc học phần **DATA_ANALYTICS**. Học phần hướng đến chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, SQL giúp tạo hai góc nhìn bổ sung nhau: **báo cáo theo thời điểm xảy ra sự kiện** và **theo dõi kết quả của cùng một nhóm đơn hàng (cohort)**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ngày đặt hàng**, **ngày thanh toán thành công** và **ngày hoàn tiền thành công**.
2. Xác định thời điểm và đơn vị đếm đúng cho câu hỏi về đơn mới, đơn đã thanh toán, tiền thu và tiền hoàn.
3. Dùng SQL tổng hợp sự kiện theo tháng và theo **cohort ngày đặt hàng** mà không trộn hai cách nhìn.
4. Tránh nhân bản tiền khi JOIN bảng đơn hàng, giao dịch thanh toán và các lần hoàn tiền có quan hệ một-nhiều.
5. Tính thời gian từ đặt đến thanh toán, từ thanh toán đến hoàn và nhận biết dữ liệu còn **chưa đủ thời gian quan sát**.
6. Xử lý múi giờ, giao dịch thất bại, hoàn tiền một phần, dữ liệu đến trễ và kiểm tra tính nhất quán trước khi công bố KPI.

## 2. Ba đồng hồ, ba câu hỏi kinh doanh

Một đơn có thể phát sinh ba sự kiện tại ba thời điểm khác nhau:

| Mốc thời gian | Khi nào ghi nhận? | Câu hỏi phù hợp | Điều không thể tự kết luận |
|---|---|---|---|
| **ordered_at** — đặt hàng | Khi hệ thống chấp nhận tạo đơn | Trong kỳ có bao nhiêu đơn mới? Giá trị đơn được tạo là bao nhiêu? | Đã thu được tiền hoặc đã ghi nhận doanh thu kế toán |
| **paid_at** — thanh toán | Khi giao dịch thu tiền **thành công** theo quy ước nguồn | Trong kỳ có bao nhiêu giao dịch thu thành công? Thu được bao nhiêu? | Tất cả giao dịch là của đơn tạo trong kỳ |
| **refunded_at** — hoàn tiền | Khi giao dịch hoàn **thành công** theo quy ước nguồn | Trong kỳ đã hoàn lại bao nhiêu? | Tất cả hoàn tiền thuộc các đơn tạo hay thanh toán trong kỳ |

Ví dụ:

~~~mermaid
flowchart LR
    O["29/11: đặt đơn O02"] --> P["01/12: thanh toán 300.000 đ"]
    P --> R["04/12: hoàn 50.000 đ"]
    R --> N["Giá trị thu trừ hoàn của đơn: 250.000 đ"]
~~~

Trong ví dụ này:

- **Tháng 11** có thêm một đơn được tạo, dù chưa nhận thanh toán.
- **Tháng 12** có khoản thanh toán thành công 300.000 đồng và hoàn tiền thành công 50.000 đồng.
- Nhìn theo **cohort đơn tháng 11** sau khi các sự kiện trên đã được ghi nhận, đơn này có tổng thu 300.000 đồng, tổng hoàn 50.000 đồng, chênh lệch thu trừ hoàn 250.000 đồng.

Không gọi chênh lệch thu trừ hoàn là **doanh thu kế toán** hay **số tiền đã vào ngân hàng** nếu chưa xác nhận quy tắc ghi nhận doanh thu, thời điểm đối soát của đơn vị thanh toán và các khoản phí liên quan. Trong bài, đó chỉ là một **thước đo dòng tiền theo các giao dịch được hệ thống ghi nhận là thành công**.

### 2.1. Chọn thời điểm theo mục tiêu

| Yêu cầu của người quản lý | Mốc thời gian chính | Chỉ số cơ sở |
|---|---|---|
| “Lượng đơn mới trong tháng có giảm không?” | ordered_at | Số đơn tạo, tổng giá trị đơn tạo |
| “Tiền thu qua cổng thanh toán tháng này thế nào?” | paid_at | Số giao dịch thu thành công, tổng tiền thu |
| “Khách được hoàn bao nhiêu tiền trong tháng?” | refunded_at | Số giao dịch hoàn thành công, tổng tiền hoàn |
| “Đơn tạo tháng trước cuối cùng thu được bao nhiêu?” | ordered_at để tạo cohort; liên kết tất cả sự kiện thanh toán và hoàn | Tiền thu, tiền hoàn, thu trừ hoàn của cohort |
| “Mất bao lâu từ đặt đến thanh toán?” | ordered_at và paid_at | Độ trễ giữa các sự kiện, xét đơn có thanh toán |
| “Tỷ lệ đơn được hoàn trong 30 ngày kể từ thanh toán?” | Cohort thanh toán + cửa sổ 30 ngày | Đơn có ít nhất một hoàn thành công / đơn thanh toán đủ thời gian theo dõi |

**Quy tắc:** mỗi KPI phải chỉ rõ **sự kiện**, **thời điểm**, **đơn vị**, **trạng thái hợp lệ** và **cửa sổ quan sát**. Một nhãn chung “doanh thu tháng” không đủ để biết nên dùng cột ngày nào.

## 3. Thiết kế dữ liệu trước khi viết truy vấn

Giả sử hệ thống đặt thuê lưu ba bảng:

| Bảng | Cấp bản ghi (grain) | Khóa chính | Các trường liên quan |
|---|---|---|---|
| **orders** | Một dòng cho một đơn | order_id | customer_id, ordered_at, order_amount_vnd |
| **payments** | Một dòng cho một **lần giao dịch thu tiền** | payment_id | order_id, paid_at, payment_amount_vnd, status |
| **refunds** | Một dòng cho một **lần hoàn tiền** | refund_id | payment_id, refunded_at, refund_amount_vnd, status |

Quan hệ cơ bản:

~~~mermaid
flowchart LR
    O["orders: 1 đơn"] -->|"1 → nhiều"| P["payments: giao dịch thu"]
    P -->|"1 → nhiều"| R["refunds: giao dịch hoàn"]
~~~

Những giả định dùng trong bài:

- **orders.order_id**, **payments.payment_id** và **refunds.refund_id** là khóa duy nhất, không NULL.
- Một đơn có thể có nhiều lần thử thanh toán, nhiều khoản thu thành công nếu thanh toán chia kỳ, và một khoản thu có thể có nhiều lần hoàn một phần.
- Chỉ **payments.status = 'succeeded'** được xem là thu tiền thành công, và **refunds.status = 'succeeded'** được xem là hoàn tiền thành công. Các trạng thái khác, gồm **failed**, không đóng góp vào tổng tiền thu/hoàn.
- **paid_at** và **refunded_at** là thời điểm nghiệp vụ xác nhận giao dịch thành công, không phải thời điểm bắt đầu thao tác hoặc thời điểm webhooks được nhận. Quy ước này cần được xác nhận với hệ thống thanh toán thực tế.
- Tiền được biểu diễn bằng **số nguyên VND**, tất cả ví dụ cùng tiền tệ và chưa xét phí cổng thanh toán, thuế, điều chỉnh kế toán hay chargeback ngoài các bản ghi refund.
- Timestamp lưu dạng **UTC** và các bảng ví dụ được trích xuất **sau khi những sự kiện đến ngày 06/12/2026 đã được ghi đầy đủ**. Báo cáo theo tháng ở phần đầu sử dụng lịch **UTC** để có thể đối soát trực tiếp số mẫu.

Trong triển khai thực tế, cần bổ sung trạng thái đơn, nguyên tắc xử lý tiền tệ, mã giao dịch của đối tác thanh toán, nguồn sự kiện, thời điểm ghi nhận hệ thống (**ingested_at**) và quy tắc chống trùng webhook.

## 4. Dữ liệu giả định xuyên suốt

Bộ dữ liệu dưới đây **hoàn toàn giả định**, dùng để học SQL và đối chiếu số học; không phải dữ liệu vận hành thực tế.

### 4.1. Bảng đơn hàng

| order_id | customer_id | ordered_at (UTC) | order_amount_vnd |
|---|---|---|---:|
| O01 | C01 | 28/11/2026 09:00 | 500.000 |
| O02 | C02 | 29/11/2026 10:00 | 300.000 |
| O03 | C03 | 30/11/2026 18:30 | 400.000 |
| O04 | C04 | 01/12/2026 07:00 | 200.000 |
| O05 | C02 | 02/12/2026 11:00 | 250.000 |
| O06 | C05 | 25/11/2026 08:00 | 150.000 |
| O07 | C06 | 03/12/2026 10:00 | 350.000 |

Có **4 đơn đặt trong tháng 11**, tổng giá trị tạo đơn **1.350.000 đồng**; và **3 đơn đặt trong tháng 12**, tổng giá trị tạo đơn **800.000 đồng**. O06 chưa có giao dịch thanh toán thành công.

### 4.2. Bảng giao dịch thu tiền

| payment_id | order_id | paid_at (UTC) | payment_amount_vnd | status |
|---|---|---|---:|---|
| P01 | O01 | 28/11 09:10 | 500.000 | succeeded |
| P02 | O02 | 01/12 01:00 | 300.000 | succeeded |
| P03 | O03 | 30/11 19:00 | 400.000 | succeeded |
| P04 | O04 | 01/12 07:15 | 200.000 | succeeded |
| P05 | O05 | 02/12 11:15 | 250.000 | succeeded |
| P06 | O07 | 03/12 11:00 | 350.000 | succeeded |
| P07 | O03 | 30/11 18:45 | 400.000 | **failed** |

Các ngày trong bảng đều thuộc **năm 2026, múi giờ UTC**. P07 là lần thử thu tiền thất bại của O03 trước khi P03 thành công: **không được cộng 400.000 đồng của P07 vào tiền đã thu**.

Tổng giao dịch thu thành công: **6 giao dịch**, **2.000.000 đồng**. Riêng tháng 11 thu **900.000 đồng** (P01, P03); tháng 12 thu **1.100.000 đồng** (P02, P04, P05, P06).

### 4.3. Bảng giao dịch hoàn tiền

| refund_id | payment_id | refunded_at (UTC) | refund_amount_vnd | status |
|---|---|---|---:|---|
| R01 | P01 | 02/12 12:00 | 200.000 | succeeded |
| R02 | P03 | 03/12 13:00 | 400.000 | succeeded |
| R03 | P02 | 04/12 14:00 | 50.000 | succeeded |
| R04 | P05 | 05/12 15:00 | 250.000 | succeeded |
| R05 | P04 | 06/12 15:00 | 50.000 | **failed** |

Đây đều là ngày tháng **năm 2026, UTC**. R01 và R03 là **hoàn một phần**; R02 và R04 hoàn toàn bộ khoản thu tương ứng. R05 thất bại nên **không được trừ** 50.000 đồng.

Tổng tiền hoàn thành công: **900.000 đồng**, đều xảy ra trong tháng 12. Không có giao dịch hoàn thành công trong tháng 11.

## 5. Đối chiếu theo tháng xảy ra sự kiện

Tổng hợp theo lịch UTC (số tiền trong bảng tính bằng **nghìn đồng**):

| Tháng UTC | Đơn được tạo | Giá trị đơn được tạo | Giao dịch thu thành công | Tiền thu thành công | Giao dịch hoàn thành công | Tiền hoàn thành công | Thu trừ hoàn trong tháng |
|---|---:|---:|---:|---:|---:|---:|---:|
| **11/2026** | 4 | 1.350 | 2 | 900 | 0 | 0 | **900** |
| **12/2026** | 3 | 800 | 4 | 1.100 | 4 | 900 | **200** |
| **Tổng** | **7** | **2.150** | **6** | **2.000** | **4** | **900** | **1.100** |

Cách đọc:

- **Đơn tạo tháng 11** và **tiền thu tháng 11** khác nhau vì O02 đặt trong tháng 11 nhưng thanh toán ngày 01/12.
- **Tiền hoàn tháng 12** chủ yếu liên quan đến **các đơn đã tạo từ tháng 11** (R01, R02, R03), cộng thêm R04 của đơn tháng 12.
- Thu trừ hoàn tháng 12 chỉ còn **200.000 đồng** dù tiền thu thành công là **1.100.000 đồng**.
- Tổng thu trừ hoàn cả hai tháng là **2.000.000 − 900.000 = 1.100.000 đồng**. Đây là chênh lệch theo **sự kiện thành công trong hai tháng**, không phải phép đo doanh thu ghi nhận theo thời điểm cung cấp dịch vụ.

### 5.1. SQL PostgreSQL có thể chạy độc lập

Khối SQL sau tạo cả ba bảng mẫu bằng **CTE VALUES**, đưa **đơn tạo**, **thu tiền thành công** và **hoàn tiền thành công** về một cấu trúc có chung tháng, sau đó tổng hợp. Mỗi nhánh UNION ALL có các cột cùng thứ tự và đơn vị.

~~~sql
WITH
orders(order_id, customer_id, ordered_at, order_amount_vnd) AS (
  VALUES
    ('O01', 'C01', TIMESTAMPTZ '2026-11-28 09:00:00+00', 500000::bigint),
    ('O02', 'C02', TIMESTAMPTZ '2026-11-29 10:00:00+00', 300000::bigint),
    ('O03', 'C03', TIMESTAMPTZ '2026-11-30 18:30:00+00', 400000::bigint),
    ('O04', 'C04', TIMESTAMPTZ '2026-12-01 07:00:00+00', 200000::bigint),
    ('O05', 'C02', TIMESTAMPTZ '2026-12-02 11:00:00+00', 250000::bigint),
    ('O06', 'C05', TIMESTAMPTZ '2026-11-25 08:00:00+00', 150000::bigint),
    ('O07', 'C06', TIMESTAMPTZ '2026-12-03 10:00:00+00', 350000::bigint)
),
payments(payment_id, order_id, paid_at, payment_amount_vnd, status) AS (
  VALUES
    ('P01', 'O01', TIMESTAMPTZ '2026-11-28 09:10:00+00', 500000::bigint, 'succeeded'),
    ('P02', 'O02', TIMESTAMPTZ '2026-12-01 01:00:00+00', 300000::bigint, 'succeeded'),
    ('P03', 'O03', TIMESTAMPTZ '2026-11-30 19:00:00+00', 400000::bigint, 'succeeded'),
    ('P04', 'O04', TIMESTAMPTZ '2026-12-01 07:15:00+00', 200000::bigint, 'succeeded'),
    ('P05', 'O05', TIMESTAMPTZ '2026-12-02 11:15:00+00', 250000::bigint, 'succeeded'),
    ('P06', 'O07', TIMESTAMPTZ '2026-12-03 11:00:00+00', 350000::bigint, 'succeeded'),
    ('P07', 'O03', TIMESTAMPTZ '2026-11-30 18:45:00+00', 400000::bigint, 'failed')
),
refunds(refund_id, payment_id, refunded_at, refund_amount_vnd, status) AS (
  VALUES
    ('R01', 'P01', TIMESTAMPTZ '2026-12-02 12:00:00+00', 200000::bigint, 'succeeded'),
    ('R02', 'P03', TIMESTAMPTZ '2026-12-03 13:00:00+00', 400000::bigint, 'succeeded'),
    ('R03', 'P02', TIMESTAMPTZ '2026-12-04 14:00:00+00',  50000::bigint, 'succeeded'),
    ('R04', 'P05', TIMESTAMPTZ '2026-12-05 15:00:00+00', 250000::bigint, 'succeeded'),
    ('R05', 'P04', TIMESTAMPTZ '2026-12-06 15:00:00+00',  50000::bigint, 'failed')
),
events AS (
  SELECT
    date_trunc('month', ordered_at AT TIME ZONE 'UTC')::date AS month_utc,
    1::bigint AS orders_created,
    order_amount_vnd AS booked_vnd,
    0::bigint AS payment_events,
    0::bigint AS collected_vnd,
    0::bigint AS refund_events,
    0::bigint AS refunded_vnd
  FROM orders

  UNION ALL

  SELECT
    date_trunc('month', paid_at AT TIME ZONE 'UTC')::date,
    0::bigint, 0::bigint,
    1::bigint, payment_amount_vnd,
    0::bigint, 0::bigint
  FROM payments
  WHERE status = 'succeeded'

  UNION ALL

  SELECT
    date_trunc('month', refunded_at AT TIME ZONE 'UTC')::date,
    0::bigint, 0::bigint,
    0::bigint, 0::bigint,
    1::bigint, refund_amount_vnd
  FROM refunds
  WHERE status = 'succeeded'
)
SELECT
  month_utc,
  SUM(orders_created) AS orders_created,
  SUM(booked_vnd) AS booked_vnd,
  SUM(payment_events) AS successful_payment_events,
  SUM(collected_vnd) AS collected_vnd,
  SUM(refund_events) AS successful_refund_events,
  SUM(refunded_vnd) AS refunded_vnd,
  SUM(collected_vnd) - SUM(refunded_vnd) AS net_event_cash_vnd
FROM events
GROUP BY month_utc
ORDER BY month_utc;
~~~

**Kết quả mong đợi** (VND):

| month_utc | orders_created | booked_vnd | successful_payment_events | collected_vnd | successful_refund_events | refunded_vnd | net_event_cash_vnd |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-11-01 | 4 | 1350000 | 2 | 900000 | 0 | 0 | 900000 |
| 2026-12-01 | 3 | 800000 | 4 | 1100000 | 4 | 900000 | 200000 |

**Vì sao dùng UNION ALL thay cho JOIN ở đây?** Mục tiêu là cộng các **sự kiện thuộc từng tháng**, không nối từng đơn thành một dòng có cả ba ngày. Mỗi bảng có cấp bản ghi khác nhau; đưa từng nguồn vào cùng cấu trúc rồi tổng hợp giúp giữ đúng lượng sự kiện và tránh một khoản thu bị nhân theo số lần hoàn.

**Giới hạn:** COUNT giao dịch thanh toán trong truy vấn không tự bằng COUNT **đơn duy nhất đã thanh toán** nếu có thanh toán nhiều lần hoặc chia kỳ cho cùng đơn. Muốn biết số đơn hoặc số khách, phải đếm DISTINCT theo đúng khóa ở bảng giao dịch thành công đã lọc.

## 6. Đối chiếu theo cohort ngày đặt hàng

Báo cáo theo tháng sự kiện trả lời **tháng nào tiền thực sự được ghi nhận là thu hoặc hoàn**. Một câu hỏi khác là:

> “Những đơn được tạo trong tháng 11 cuối cùng thu được bao nhiêu, đã hoàn lại bao nhiêu và còn chênh lệch bao nhiêu?”

Cần **gắn tất cả giao dịch thanh toán và hoàn tiền trở lại đơn gốc**, sau đó nhóm theo **tháng ordered_at**.

### 6.1. Kết quả theo cohort của bộ dữ liệu mẫu

Các sự kiện được xem xét đến hết **06/12/2026 UTC** theo dữ liệu mẫu:

| Cohort đơn theo UTC | Số đơn tạo | Số đơn có ít nhất một thu thành công | Tổng thu của cohort | Tổng hoàn của cohort | Thu trừ hoàn của cohort |
|---|---:|---:|---:|---:|---:|
| **Đơn tháng 11/2026** | 4 | 3 | 1.200.000 đ | 650.000 đ | **550.000 đ** |
| **Đơn tháng 12/2026** | 3 | 3 | 800.000 đ | 250.000 đ | **550.000 đ** |
| **Tổng** | **7** | **6** | **2.000.000 đ** | **900.000 đ** | **1.100.000 đ** |

Giải thích:

- Đơn tháng 11 gồm O01, O02, O03 và O06. O06 chưa thu tiền. Thu thành công cho O01/O02/O03 là **500.000 + 300.000 + 400.000 = 1.200.000 đồng**.
- Hoàn tiền của cohort tháng 11 là **200.000 (O01) + 50.000 (O02) + 400.000 (O03) = 650.000 đồng**.
- Đơn tháng 12 gồm O04/O05/O07, thu **800.000 đồng**; hoàn của O05 **250.000 đồng**; chênh lệch **550.000 đồng**.

**Không so trực tiếp “thu theo tháng thanh toán” với “thu theo tháng đặt hàng” rồi coi chênh lệch là lỗi.** Hai bảng dùng **hai cách gán thời gian** khác nhau. Trong cùng một phạm vi sự kiện đầy đủ, tổng cộng qua tất cả cohort và tất cả tháng sự kiện phải đối soát được, sau khi kiểm tra giao dịch mồ côi và các bộ lọc.

### 6.2. SQL: cộng từng nguồn theo đơn trước khi JOIN

Giả sử ba bảng vật lý **orders, payments, refunds** có schema và dữ liệu như mô tả ở mục 3–4. Truy vấn sau tổng hợp ở cấp **order_id** trước khi nối các bảng:

~~~sql
WITH
paid_per_order AS (
  SELECT
    order_id,
    SUM(payment_amount_vnd) AS paid_vnd,
    MIN(paid_at) AS first_paid_at
  FROM payments
  WHERE status = 'succeeded'
  GROUP BY order_id
),
refunded_per_order AS (
  SELECT
    p.order_id,
    SUM(r.refund_amount_vnd) AS refunded_vnd
  FROM refunds AS r
  JOIN payments AS p
    ON p.payment_id = r.payment_id
  WHERE r.status = 'succeeded'
    AND p.status = 'succeeded'
  GROUP BY p.order_id
),
order_summary AS (
  SELECT
    o.order_id,
    date_trunc('month', o.ordered_at AT TIME ZONE 'UTC')::date
      AS order_month_utc,
    COALESCE(p.paid_vnd, 0) AS paid_vnd,
    COALESCE(r.refunded_vnd, 0) AS refunded_vnd,
    (p.first_paid_at IS NOT NULL) AS has_paid
  FROM orders AS o
  LEFT JOIN paid_per_order AS p
    ON p.order_id = o.order_id
  LEFT JOIN refunded_per_order AS r
    ON r.order_id = o.order_id
)
SELECT
  order_month_utc,
  COUNT(*) AS orders_created,
  COUNT(*) FILTER (WHERE has_paid) AS paid_orders,
  SUM(paid_vnd) AS collected_for_cohort_vnd,
  SUM(refunded_vnd) AS refunded_for_cohort_vnd,
  SUM(paid_vnd - refunded_vnd) AS net_for_cohort_vnd
FROM order_summary
GROUP BY order_month_utc
ORDER BY order_month_utc;
~~~

Trong bộ dữ liệu mẫu, truy vấn sẽ ra hai dòng tương ứng bảng mục 6.1. Truy vấn dùng cú pháp **PostgreSQL**; hàm **FILTER**, biểu thức múi giờ và hàm ngày có thể phải đổi theo hệ quản trị.

**Nguyên tắc quan trọng:** phải tổng hợp tiền **mỗi bảng nhiều dòng theo khóa phù hợp trước khi JOIN**. Nếu JOIN trực tiếp payments với refunds rồi SUM(payment_amount_vnd), một payment có hai lần hoàn sẽ xuất hiện hai dòng, làm tổng tiền thu bị **nhân đôi**. DISTINCT trên số tiền cũng không giải quyết đúng: hai giao dịch hợp lệ có cùng số tiền vẫn cần được cộng cả hai.

Lưu ý: nếu có một giao dịch hoàn được gắn với payment **không tồn tại**, nó có thể không xuất hiện trong refunded_per_order; cần kiểm tra lỗi tham chiếu ở mục 9 và không dùng phép đối soát im lặng để coi là đã sửa.

### 6.3. Khác biệt giữa hai bảng là hữu ích cho quyết định

Báo cáo **theo sự kiện** cho thấy trạng thái thu/hoàn của từng tháng, hỗ trợ vận hành thanh toán và quản lý dòng tiền theo giao dịch. Báo cáo **theo cohort đơn** cho thấy một nhóm đơn mới cuối cùng tạo ra bao nhiêu thu và hoàn, hỗ trợ phân tích chất lượng đơn, quy trình xác nhận và trải nghiệm sau thuê.

Nếu so sánh cohort tháng 12 với tháng 11 vào ngày 06/12, kết quả **không cùng độ trưởng thành**: đơn tháng 11 đã có nhiều thời gian để thanh toán hoặc hoàn hơn đơn tạo tháng 12. Phải dùng cùng cửa sổ quan sát sau ngày đặt, hoặc chờ các cohort đủ thời gian, trước khi kết luận nhóm nào có “tỷ lệ hoàn cao hơn”.

## 7. Tính độ trễ giữa các mốc thời gian

Ngày đặt hàng, thanh toán và hoàn tiền không chỉ dùng để nhóm tháng; chúng còn giúp đo **thời gian chờ**.

### 7.1. Ba thước đo khác nhau

| Chỉ số | Cách tính | Lưu ý |
|---|---|---|
| **Thời gian từ đặt đến thu đầu tiên** | first_successful_paid_at − ordered_at | Chỉ xác định cho đơn có thu thành công |
| **Thời gian từ thu đến hoàn đầu tiên** | first_successful_refunded_at − paid_at của payment liên quan | Một đơn có thể có nhiều payment và refund |
| **Tỷ lệ đơn thanh toán trong 48 giờ** | Đơn có ít nhất một thu thành công trong 48 giờ / số đơn đủ điều kiện có đủ 48 giờ quan sát | Phải chọn quần thể, cutoff và xử lý đơn chưa trả |

Với O02, đơn được tạo **29/11 10:00 UTC** và thu thành công **01/12 01:00 UTC**: chênh lệch **39 giờ**, dù ngày lịch cách hai ngày. Đừng lấy số ngày lịch rồi nhân 24 để thay cho khoảng thời gian thực.

### 7.2. SQL tính thời gian từ đặt đến thu lần đầu

~~~sql
WITH first_paid AS (
  SELECT
    order_id,
    MIN(paid_at) AS first_paid_at
  FROM payments
  WHERE status = 'succeeded'
  GROUP BY order_id
)
SELECT
  o.order_id,
  o.ordered_at,
  p.first_paid_at,
  ROUND(
    (EXTRACT(EPOCH FROM (p.first_paid_at - o.ordered_at)) / 3600)::numeric,
    2
  ) AS hours_to_first_payment
FROM orders AS o
LEFT JOIN first_paid AS p
  ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

Theo bộ dữ liệu mẫu: O01 **0,17 giờ** (10 phút), O02 **39 giờ**, O03 **0,5 giờ**, O04/O05 **0,25 giờ**, O07 **1 giờ**, O06 **NULL** vì chưa thanh toán. Với đơn O06, NULL phản ánh **chưa có sự kiện thu thành công** trong dữ liệu; không nên tự đổi thành 0 giờ.

### 7.3. Khi đơn chưa thanh toán hoặc chưa hoàn

Không thể tính “thời gian hoàn trung bình” bằng cách chỉ lấy các đơn đã được hoàn và sau đó suy ra toàn bộ đơn sẽ được hoàn nhanh như vậy. Những đơn chưa hoàn có thể đang được quan sát hoặc không bao giờ hoàn.

Để đánh giá tỷ lệ hoàn trong 30 ngày từ lúc thanh toán:

1. Tạo cohort **các đơn đã thanh toán** với mốc bắt đầu đo được xác định trước (ví dụ thời điểm thu thành công đầu tiên).
2. Chỉ đưa vào mẫu số những đơn có **ít nhất 30 ngày theo dõi** tại thời điểm chốt dữ liệu, hoặc dùng phương pháp thống kê phù hợp cho dữ liệu bị kiểm duyệt phải.
3. Tính tỷ lệ có **ít nhất một refund thành công trong 30 ngày**, không lấy số refund chia cho số đơn nếu một đơn có thể được hoàn nhiều lần.
4. Đo cả **tỷ lệ đơn có hoàn** và **tỷ lệ tiền hoàn trên tiền thu**, vì số đơn và giá trị tiền là hai câu hỏi khác nhau.

Không thể kết luận tỷ lệ hoàn sau 30 ngày của cohort tháng 12 từ dữ liệu chốt ngày 06/12: **chưa đủ cửa sổ theo dõi**.

## 8. Ngày UTC khác ngày kinh doanh ở Việt Nam

Cùng một sự kiện có thể rơi vào **hai ngày hoặc hai tháng khác nhau** tùy múi giờ. Ví dụ O03 được đặt lúc **30/11/2026 18:30 UTC**, tương đương **01/12/2026 01:30 ở Asia/Ho_Chi_Minh**. P03 thành công lúc 30/11 19:00 UTC, tương đương **01/12 02:00 theo giờ Việt Nam**.

Vì vậy:

- Với **báo cáo UTC**, O03 thuộc **cohort tháng 11**.
- Với **báo cáo theo giờ Việt Nam**, O03 và P03 đều thuộc **tháng 12**.

Không thể so một bảng GROUP BY theo **ngày UTC** với một bảng GROUP BY theo **ngày Việt Nam** mà không điều chỉnh.

### 8.1. Tạo ngày kinh doanh rõ ràng

PostgreSQL:

~~~sql
SELECT
  order_id,
  ordered_at,
  (ordered_at AT TIME ZONE 'UTC')::date AS order_day_utc,
  (ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
    AS order_day_vietnam
FROM orders;
~~~

Với dữ liệu chứa **TIMESTAMPTZ**, phép chuyển này hiển thị cùng một thời điểm tại các múi giờ được chỉ định.

### 8.2. Lọc tháng theo múi giờ mà không làm sai ranh giới

Để lấy đơn đặt trong **tháng 11 theo giờ Việt Nam**, có thể chuyển ranh giới tháng địa phương thành thời điểm tuyệt đối:

~~~sql
SELECT
  COUNT(*) AS orders_created_in_november_vietnam
FROM orders
WHERE ordered_at >=
  (TIMESTAMP '2026-11-01 00:00:00'
   AT TIME ZONE 'Asia/Ho_Chi_Minh')
  AND ordered_at <
  (TIMESTAMP '2026-12-01 00:00:00'
   AT TIME ZONE 'Asia/Ho_Chi_Minh');
~~~

Tháng 11 theo giờ Việt Nam tương ứng khoảng từ **31/10/2026 17:00 UTC** đến trước **30/11/2026 17:00 UTC**. Trong dữ liệu mẫu, O03 bị chuyển sang tháng 12 theo giờ Việt Nam, nên tháng 11 có **3 đơn** (O01, O02, O06), không phải 4 đơn như lịch UTC.

Nên dùng khoảng **đầu kỳ bao gồm, cuối kỳ không bao gồm** thay vì đặt mốc 23:59:59 cuối kỳ; cách sau có thể làm mất các bản ghi có phần mili giây hoặc micro giây.

## 9. Kiểm tra sai lệch và lỗi JOIN trước khi công bố

### 9.1. Các phép đối soát thiết yếu

| Kiểm tra | Vì sao cần? | Hành động khi vi phạm |
|---|---|---|
| payment_id, refund_id duy nhất | Tránh cộng trùng giao dịch do webhook hoặc đồng bộ | Xác định khóa sự kiện thực, cách loại lặp đã được chấp nhận |
| Mỗi payment có order_id hợp lệ | Tiền thu phải gắn được với đơn | Cách ly giao dịch mồ côi, điều tra nguồn |
| Mỗi refund có payment_id hợp lệ | Hoàn phải gắn đúng khoản thu | Không gán refund vào đơn bằng phỏng đoán |
| Chỉ cộng trạng thái succeeded | Failed/pending không phải thu hay hoàn đã thành công | Lọc và kiểm tra mapping trạng thái |
| refunded_at không trước paid_at tương ứng | Xác nhận trình tự sự kiện | Kiểm tra đồng bộ, múi giờ, bản ghi sửa trạng thái |
| Tổng refund thành công trên một payment không vượt khoản thu thành công | Phát hiện số tiền bất thường | Rà soát đa tiền tệ, tranh chấp, phí và điều chỉnh |
| Cùng đơn vị VND, cùng loại giao dịch | Không cộng lẫn đơn vị tiền | Chuẩn hóa theo quy tắc chính thức |
| Có dữ liệu ingested_at và cutoff | Báo cáo có thể thay đổi khi sự kiện đến muộn | Chốt snapshot/phiên bản và thông báo khi số liệu restate |

**Ví dụ kiểm tra khoản hoàn vượt khoản thu:**

~~~sql
SELECT
  p.payment_id,
  p.payment_amount_vnd,
  COALESCE(
    SUM(r.refund_amount_vnd)
      FILTER (WHERE r.status = 'succeeded'),
    0
  ) AS refunded_vnd
FROM payments AS p
LEFT JOIN refunds AS r
  ON r.payment_id = p.payment_id
WHERE p.status = 'succeeded'
GROUP BY p.payment_id, p.payment_amount_vnd
HAVING COALESCE(
    SUM(r.refund_amount_vnd)
      FILTER (WHERE r.status = 'succeeded'),
    0
  ) > p.payment_amount_vnd;
~~~

Trong dữ liệu giả định, truy vấn **không trả dòng nào**. Nếu trả kết quả trong dữ liệu thật, phải xác minh trước khi tiếp tục tính tiền ròng.

**Ví dụ phát hiện refund không tham chiếu được tới payment:**

~~~sql
SELECT r.refund_id, r.payment_id
FROM refunds AS r
LEFT JOIN payments AS p
  ON p.payment_id = r.payment_id
WHERE p.payment_id IS NULL;
~~~

Nếu bảng nguồn thiếu giao dịch, báo cáo hoàn tiền theo sự kiện có thể ghi nhận khoản hoàn, nhưng báo cáo **theo cohort đơn** không gán được khoản hoàn đó. Chênh lệch đối soát là tín hiệu cần kiểm tra, không nên tự động bỏ sự kiện.

### 9.2. Vì sao JOIN trực tiếp có thể làm tổng tiền tăng giả?

Giả sử một payment **P01 = 500.000 đồng** bị hoàn hai lần, mỗi lần **100.000 đồng**. JOIN payments với refunds tạo **hai dòng P01**. Khi SUM trực tiếp:

- **SUM(payment_amount_vnd)** sau JOIN thành **1.000.000 đồng**: bị nhân đôi.
- **SUM(refund_amount_vnd)** là **200.000 đồng**: đúng tổng hoàn của hai dòng.
- Kết quả “tiền ròng” được tính từ JOIN thô là **800.000 đồng**, sai so với đúng **500.000 − 200.000 = 300.000 đồng**.

Cách sửa: tổng hợp **refund theo payment_id** rồi JOIN với payment; hoặc tổng hợp cả tiền thu lẫn tiền hoàn **theo order_id trong hai CTE riêng** trước khi JOIN như mục 6.2. Dùng SUM(DISTINCT payment_amount_vnd) không an toàn vì hai payment thật có thể có cùng số tiền.

### 9.3. Đừng coi mọi chênh lệch đối soát đều là lỗi kỹ thuật

Có thể có các khác biệt hợp lệ:

- Một khoản thu thành công từ đơn tạo tháng trước.
- Hoàn tiền một phần hoặc nhiều lần ở tháng sau.
- Cổng thanh toán có thời điểm ghi nhận thành công khác thời điểm ngân hàng hạch toán.
- Khoản tiền bị giữ, phí xử lý, chargeback hoặc điều chỉnh chưa được mô hình hóa trong ba bảng mẫu.
- Dữ liệu được nạp trễ hoặc trạng thái giao dịch được thay đổi sau lần trích xuất.

Trước khi “sửa cho hai bảng bằng nhau”, phải xác nhận chúng có **cùng mục đích, phạm vi, trạng thái, đơn vị tiền, mốc thời gian và thời điểm chốt dữ liệu** hay không.

## 10. Tránh thiên lệch do dữ liệu đến trễ và cohort chưa trưởng thành

### 10.1. Thời điểm sự kiện khác thời điểm hệ thống nhận

Ngoài paid_at hoặc refunded_at, nên có **ingested_at**: thời điểm bản ghi đi vào kho dữ liệu. Ví dụ, refund thành công ngày 30/11 nhưng webhook tới kho ngày 01/12. Báo cáo chạy sáng 30/11 và báo cáo chạy ngày 02/12 có thể khác nhau dù cùng lọc **refunded_at trong tháng 11**.

Để tái lập báo cáo “những gì hệ thống biết ở thời điểm chốt”, cần lưu snapshot hoặc lịch sử ingest và **lọc ingested_at theo cutoff**. Nếu bản ghi có cập nhật/trạng thái thay đổi, còn cần lịch sử phiên bản đủ để tái dựng trạng thái tại thời điểm đó. Chỉ lọc refunded_at không tái tạo được snapshot cũ.

### 10.2. Cohort cần cùng độ trưởng thành

Giả sử KPI là **tỷ lệ đơn được thanh toán thành công trong 7 ngày từ lúc tạo**. Một đơn tạo ngày 05/12 chưa đủ 7 ngày nếu báo cáo chốt ngày 06/12. Đưa đơn này vào mẫu số như một đơn “không thanh toán trong 7 ngày” khiến cohort mới trông kém giả tạo.

Với KPI này:

\[
\text{Tỷ lệ thanh toán trong 7 ngày}
=
\frac{\text{Số đơn có ít nhất một thu thành công trong 7 ngày kể từ tạo}}
{\text{Số đơn đủ điều kiện có đủ 7 ngày quan sát}}.
\]

Tương tự, tỷ lệ hoàn tiền trong 30 ngày cần đủ thời gian theo dõi sau mốc bắt đầu đã định nghĩa. Trường hợp sử dụng phân tích sống sót hoặc mô hình xử lý dữ liệu bị kiểm duyệt cần ghi rõ giả định riêng, không trộn với tỷ lệ thô.

### 10.3. Không suy nhân quả từ sự chênh lệch giữa các tháng

Việc tiền hoàn tháng 12 tăng **không tự chứng minh** chất lượng đơn tháng 12 giảm: nhiều khoản hoàn trong tháng 12 có thể đến từ **đơn tháng 11**. Thay đổi còn có thể do chính sách hoàn, độ trễ xử lý, cơ cấu sản phẩm và nhu cầu theo mùa.

Nếu muốn đánh giá “đổi chính sách hủy có làm tăng hoàn tiền không?”, cần thiết kế so sánh hợp lệ (chẳng hạn thử nghiệm hoặc bán thực nghiệm có giả định được kiểm tra). SQL giúp lập chỉ số và cohort đúng; **không thay thế thiết kế suy luận nhân quả**.

## 11. Lập bộ chỉ số thực tế cho người ra quyết định

Một dashboard hữu ích nên tách hai góc nhìn:

| Trang/bảng | KPI chính | Mẫu số/cách nhóm | Quyết định hỗ trợ |
|---|---|---|---|
| **Vận hành theo sự kiện** | Đơn tạo, tiền thu thành công, tiền hoàn thành công, thu trừ hoàn | Nhóm theo tháng của **từng sự kiện** | Theo dõi tải vận hành, xử lý thanh toán/hoàn |
| **Chất lượng cohort đơn** | Tỷ lệ đơn có thu thành công, tiền thu/đơn, tiền hoàn/đơn, tỷ lệ đơn có hoàn trong N ngày | Nhóm theo **ordered_at**, chuẩn hóa cửa sổ theo dõi | Cải thiện quy trình đặt và thu tiền |
| **Độ trễ thanh toán/hoàn** | Thời gian trung vị, phân vị 90, tỷ lệ xử lý đúng thời hạn | Dùng cặp mốc sự kiện đúng và mẫu đủ điều kiện | Phát hiện tắc nghẽn và ưu tiên xử lý |
| **Chất lượng dữ liệu** | Refund mồ côi, payment thiếu đơn, webhook trùng, trễ ingest | Đơn vị theo bảng và lần nạp | Phân biệt lỗi nghiệp vụ với lỗi tracking |

Các chỉ số bảo vệ nên có: tỷ lệ hoàn một phần/toàn phần, khiếu nại, phí xử lý, lỗi thanh toán và tỷ lệ giao dịch cần can thiệp thủ công. Không lấy số tiền thu trừ hoàn làm duy nhất thước đo thành công nếu chất lượng phục vụ hoặc giá trị đơn bị thay đổi.

## 12. Bài tập thực hành

### Đề bài

Chỉ sử dụng **bộ dữ liệu giả định trong mục 4**, theo **UTC** và chỉ tính giao dịch có **status = 'succeeded'**.

1. Trong tháng 11 và tháng 12/2026, có bao nhiêu **đơn mới**, bao nhiêu **giao dịch thu thành công** và bao nhiêu **giao dịch hoàn thành công**? Giải thích vì sao các cột có thể khác nhau.
2. Tính tổng **tiền thu**, **tiền hoàn** và **thu trừ hoàn** của riêng **tháng 12**.
3. Đối với **cohort đơn tháng 11**, tính tổng tiền thu và hoàn đến hết ngày 06/12. Vì sao kết quả này khác tiền thu/hoàn được ghi trong tháng 11?
4. Một đồng nghiệp viết SQL JOIN trực tiếp orders → payments → refunds rồi SUM tiền thu. Khi một payment có **hai lần hoàn**, phép tính có thể sai thế nào? Nêu một cách sửa.
5. O03 đặt lúc **30/11 18:30 UTC** và thanh toán lúc **30/11 19:00 UTC**. Theo **giờ Việt Nam**, hai sự kiện thuộc tháng nào?
6. Vì sao không nên so tỷ lệ hoàn trong 30 ngày của các đơn tạo ngày 28/11 với các đơn tạo ngày 05/12 tại thời điểm chốt **06/12**?
7. Từ ví dụ, xác định giao dịch nào **không được cộng** vào tiền thu/hoàn và nêu nguyên nhân.
8. Đề xuất một phép kiểm tra chất lượng dữ liệu để đảm bảo **mỗi refund thuộc đúng một payment**; chỉ rõ nên xử lý thế nào khi kiểm tra không đạt.

### Gợi ý tự đối chiếu

1. **Tháng 11:** 4 đơn tạo, 2 giao dịch thu thành công, 0 giao dịch hoàn thành công. **Tháng 12:** 3 đơn tạo, 4 giao dịch thu thành công, 4 giao dịch hoàn thành công. Chúng dùng ba mốc thời gian khác nhau.
2. Tháng 12 thu **1.100.000 đồng**, hoàn **900.000 đồng**, thu trừ hoàn **200.000 đồng**.
3. Cohort đơn tháng 11 thu **1.200.000 đồng**, hoàn **650.000 đồng**, chênh lệch **550.000 đồng**. O02 tạo trong tháng 11 nhưng trả tiền tháng 12; R01, R02, R03 hoàn trong tháng 12.
4. Khoản thu bị lặp hai lần sau JOIN với hai refund, dẫn tới SUM tiền thu bị phóng đại. Tổng hợp payment và refund riêng theo **payment_id/order_id** rồi JOIN ở cấp khóa đã tổng hợp.
5. Cả hai thuộc **01/12/2026 theo giờ Việt Nam**, vì UTC+7.
6. Cohort 05/12 chưa có 30 ngày quan sát nên tỷ lệ hoàn thô bị thấp giả. Cần cohort đủ thời gian, cùng cửa sổ theo dõi hoặc phương pháp xử lý kiểm duyệt phù hợp.
7. **P07** là lần thanh toán **failed**, không tính vào tiền thu. **R05** là lần hoàn **failed**, không tính vào tiền hoàn.
8. Kiểm tra **refund.payment_id** không NULL và tồn tại duy nhất trong payments theo khóa chính; đồng thời kiểm tra giao dịch thành công, thứ tự thời gian và tổng hoàn không vượt số thu. Nếu không khớp, cách ly refund/đánh dấu chưa đối soát, báo nguồn để sửa và chạy lại trước khi tính cohort chính thức.

## 13. Checklist trước khi công bố báo cáo đặt hàng – thanh toán – hoàn tiền

- [ ] KPI có câu hỏi kinh doanh, **ngày sự kiện đúng** và người sử dụng rõ ràng.
- [ ] Đã định nghĩa “đơn tạo”, “thu thành công”, “hoàn thành công”, “khách đã trả tiền”.
- [ ] Biết cấp bản ghi và khóa của **orders**, **payments**, **refunds**.
- [ ] Lọc trạng thái giao dịch đúng; không cộng failed/pending vào tiền.
- [ ] Có quy tắc tiền tệ, hoàn một phần/toàn phần, phí và các giao dịch điều chỉnh.
- [ ] Không SUM tiền sau JOIN nhiều-nhiều hoặc một-nhiều khi chưa tổng hợp theo khóa.
- [ ] Tách **tháng sự kiện** và **cohort tháng đặt**; không so hai bảng như cùng định nghĩa.
- [ ] Dùng múi giờ kinh doanh nhất quán và khoảng ngày **[đầu kỳ, cuối kỳ)**.
- [ ] Chốt kỳ dữ liệu, biết **ingested_at**, xử lý bản ghi đến trễ và phiên bản đã công bố.
- [ ] Cohort so sánh tỷ lệ đều có **cửa sổ quan sát tương đương**.
- [ ] Kiểm tra payment/refund trùng, mồ côi, thứ tự thời gian và hoàn vượt số thu.
- [ ] Đối soát các tổng theo **cùng phạm vi**; nêu chênh lệch do thời điểm khác nhau.
- [ ] Nêu rõ báo cáo **thu trừ hoàn từ sự kiện** khác số thực nhận ngân hàng và doanh thu kế toán.
- [ ] Khi đề xuất nguyên nhân hoặc can thiệp, có thiết kế phân tích thích hợp; không suy nhân quả từ bảng tổng hợp.

**Ghi nhớ:** **ngày đặt hàng** đo đơn được tạo, **ngày thanh toán** đo giao dịch thu thành công, còn **ngày hoàn tiền** đo giao dịch hoàn thành công. SQL đối chiếu đúng phải giữ riêng từng thời điểm, từng cấp bản ghi và từng trạng thái; chỉ sau đó mới nhóm theo tháng sự kiện hoặc liên kết về cohort đơn gốc. Cách làm này giúp báo cáo minh bạch, tìm đúng điểm bất thường và đề xuất hành động dựa trên dữ liệu đáng tin cậy.
