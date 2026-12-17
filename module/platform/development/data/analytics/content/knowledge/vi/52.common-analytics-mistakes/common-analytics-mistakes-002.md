# Đếm trùng thực thể và ghép bảng làm tăng tổng giá trị

> **Chương:** Sai lầm thường gặp  
> **Module:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu học tập:** phân biệt số dòng với số thực thể duy nhất; xác định grain của metric; nhận biết fan-out khi nối các bảng có nhiều dòng trên cùng khóa; giải thích vì sao `COUNT(DISTINCT entity_id)` có thể đúng trong khi `SUM(amount)` vẫn sai; tính distinct count theo thời gian/nhóm mà không cộng nhầm; xây dựng SQL và pandas để kiểm tra, đối soát và ngăn lỗi đếm trùng trước khi phát hành KPI.

## 1. Vấn đề: báo cáo có nhiều dòng hơn nhưng số liệu lại “đẹp” hơn

Một dashboard báo doanh thu tuần này tăng 94% so với tuần trước. Nhóm kinh doanh vui mừng, nhưng đối soát với sổ đơn hàng cho thấy doanh thu gần như không đổi. Nguyên nhân là query đã nối `orders` với `order_items` và `refunds` trước khi cộng tiền. Những đơn có nhiều item và nhiều refund bị lặp thành nhiều dòng.

Một lỗi khác xuất hiện ở báo cáo người dùng: `COUNT(*)` trên bảng sự kiện được gọi là “số khách hàng”. Một khách mở ứng dụng 20 lần bị đếm thành 20 khách. Dashboard tăng mạnh dù số người thực tế không đổi.

Hai tình huống có chung một nguyên nhân: **đơn vị đang được đếm hoặc cộng không còn khớp với đơn vị mà chỉ số muốn đo**.

| Sai lầm | Điều bị nhầm | Hậu quả |
|:--|:--|:--|
| Đếm số dòng thay cho số thực thể | Event rows ≠ users; item rows ≠ orders. | DAU, khách hàng, đơn hàng bị đếm cao. |
| Join nhiều bảng chi tiết rồi cộng measure | Một order xuất hiện nhiều lần sau join. | Doanh thu, refund, số lượng bị nhân bản. |
| Cộng distinct count giữa các nhóm chồng lấn | Một thực thể có thể nằm trong nhiều nhóm/kỳ. | Tổng các nhóm lớn hơn số thực thể duy nhất của toàn kỳ. |
| Dùng DISTINCT như thuốc chữa | Loại trùng theo giá trị thay vì theo business key. | Mất giao dịch hợp lệ hoặc vẫn giữ sai tổng. |

**Điểm cần nhớ:** số dòng là thuộc tính của tập bản ghi; số thực thể là thuộc tính của business key; tổng tiền là measure có grain và quy tắc cộng gộp riêng. Ba thứ này không thể thay thế cho nhau.

## 2. Bắt đầu từ thực thể và grain của chỉ số

### 2.1. Thực thể là đối tượng nghiệp vụ cần đếm

Tùy câu hỏi, thực thể có thể là:

- Một người dùng: `user_id`;
- Một khách hàng: `customer_id`;
- Một đơn hàng: `order_id`;
- Một phiên truy cập: `session_id`;
- Một thanh toán: `payment_id`;
- Một mặt hàng trong đơn: `order_id + item_id`;
- Một lượt tham gia chiến dịch: `customer_id + campaign_id`.

Không có một khóa “đúng” cho mọi báo cáo. Câu hỏi “có bao nhiêu khách hàng?” cần customer key; “có bao nhiêu tài khoản?” cần account key; “có bao nhiêu người dùng hoạt động?” cần user key và định nghĩa hoạt động.

### 2.2. Grain là đơn vị mà một dòng đại diện

| Bảng ví dụ | Grain | Một thực thể có thể có bao nhiêu dòng? |
|:--|:--|:--|
| `customers` | Một dòng/customer | Thường một dòng nếu là current-state dimension; lịch sử có thể nhiều phiên bản. |
| `orders` | Một dòng/order | Một customer có thể có nhiều order. |
| `order_items` | Một dòng/order-item | Một order có thể có nhiều item. |
| `payments` | Một giao dịch thanh toán | Một order có thể có nhiều payment attempt/settlement. |
| `refunds` | Một giao dịch refund | Một order có thể có nhiều refund. |
| `app_events` | Một event | Một user có thể có rất nhiều event. |
| `sessions` | Một session | Một user có thể có nhiều session. |

Nếu bảng có grain event, `COUNT(*)` đo số event. Nếu cần số user, phải đếm user key sau khi xác định event nào đủ điều kiện.

### 2.3. Viết metric contract trước khi viết COUNT

Ví dụ metric “khách hàng mua hàng trong tháng”:

| Thành phần | Định nghĩa cần chốt |
|:--|:--|
| Entity | `customer_id` |
| Eligibility | Có ít nhất một order hợp lệ, đã captured/paid theo policy. |
| Time field | `paid_at` hay `captured_at`; không tự chọn `created_at`. |
| Timezone | Ví dụ `Asia/Ho_Chi_Minh`. |
| Window | Tháng lịch theo giờ địa phương. |
| Dedup | Một customer đếm tối đa một lần trong một tháng. |
| Exclusions | Test orders, fraud, cancelled, internal accounts theo danh sách được duyệt. |
| As-of | Snapshot/watermark và chính sách late-arriving records. |
| Output grain | Một dòng/tháng hoặc một dòng/customer-tháng. |

Không ghi rõ contract thì hai query cùng tên “monthly active customers” có thể đếm hai population khác nhau.

### 2.4. Phân biệt ba phép tính thường bị đánh đồng

Giả sử bảng event có 100.000 dòng, 8.000 user và 12.000 session:

- `COUNT(*)` = **100.000 event rows**;
- `COUNT(DISTINCT user_id)` = **8.000 users**;
- `COUNT(DISTINCT session_id)` = **12.000 sessions**.

Không số nào tự động “đúng hơn”. Phép tính đúng là phép khớp với câu hỏi. Đặt tên kết quả rõ ràng để người đọc không diễn giải `event_count` thành `active_users`.

### 2.5. Đếm thực thể trong SQL

```sql
SELECT
    COUNT(*) AS event_rows,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT session_id) AS unique_sessions
FROM app_events
WHERE event_name = 'session_start';
```

Trước khi chấp nhận kết quả, cần kiểm tra `user_id`/`session_id` null, event duplicate, bot/internal traffic và thời điểm event có sẵn trong warehouse. `COUNT(DISTINCT ...)` bỏ qua NULL; nếu nhiều event thiếu user ID, số user được đếm không bao phủ toàn bộ event.

## 3. Bộ dữ liệu giả định: orders, items và refunds

Toàn bộ dữ liệu và số liệu trong bài là **fixture học tập tổng hợp**, không phải dữ liệu thật. Đơn vị tiền là VND.

### 3.1. Bảng `orders`

| order_id | customer_id | status | captured_amount_vnd |
|:--|:--|:--|--:|
| O201 | C01 | captured | 100.000 |
| O202 | C01 | captured | 200.000 |
| O203 | C02 | captured | 150.000 |
| O204 | C03 | captured | 80.000 |
| O205 | C03 | pending | 50.000 |

Trong 5 order có **4 order captured**. Gross captured đúng:

\[
100.000+200.000+150.000+80.000
=\boxed{530.000\ \text{VND}}.
\]

Có **3 customer** đã có captured order: C01, C02, C03. C01 có hai đơn, vì vậy số order là 4 còn số customer là 3.

### 3.2. Bảng `order_items`

| item_id | order_id | line_amount_vnd |
|:--|:--|--:|
| I201 | O201 | 60.000 |
| I202 | O201 | 40.000 |
| I203 | O202 | 150.000 |
| I204 | O202 | 50.000 |
| I205 | O203 | 150.000 |
| I206 | O204 | 80.000 |
| I207 | O205 | 50.000 |

O201 có 2 item, O202 có 2, O203 và O204 mỗi order có 1. O205 pending cũng có item nhưng không thuộc gross captured.

Tổng item của các captured orders:

\[
100.000+200.000+150.000+80.000
=530.000\ \text{VND}.
\]

### 3.3. Bảng `refunds`

| refund_id | order_id | refund_status | refund_amount_vnd |
|:--|:--|:--|--:|
| R201 | O201 | settled | 10.000 |
| R202 | O201 | settled | 5.000 |
| R203 | O203 | settled | 20.000 |

O201 có hai refund; O203 có một refund. O202 và O204 không có refund record. Tổng settled refund:

\[
10.000+5.000+20.000=\boxed{35.000\ \text{VND}}.
\]

### 3.4. Bảng đối chiếu đúng trước khi JOIN

| order_id | customer_id | gross captured | item total | settled refund | net |
|:--|:--|--:|--:|--:|--:|
| O201 | C01 | 100.000 | 100.000 | 15.000 | 85.000 |
| O202 | C01 | 200.000 | 200.000 | 0 | 200.000 |
| O203 | C02 | 150.000 | 150.000 | 20.000 | 130.000 |
| O204 | C03 | 80.000 | 80.000 | 0 | 80.000 |
| **Tổng** | **3 customer** | **530.000** | **530.000** | **35.000** | **495.000** |

Đây là baseline để so với mọi query sau đó. Nếu kết quả query khác, phải giải thích được bằng filter, grain hoặc định nghĩa metric trước khi phát hành.

## 4. Đếm trùng thực thể: COUNT(*) không phải COUNT(DISTINCT)

### 4.1. Một user có nhiều event

Giả sử `app_events` chứa:

| event_id | user_id | event_name |
|:--|:--|:--|
| E01 | U01 | app_open |
| E02 | U01 | product_view |
| E03 | U01 | add_to_cart |
| E04 | U01 | app_open |
| E05 | U02 | app_open |
| E06 | U02 | product_view |
| E07 | U03 | app_open |

Có **7 event rows** nhưng chỉ **3 users**. Nếu câu hỏi là “bao nhiêu người đã mở app”, query đúng phải đếm distinct `user_id` sau khi lọc event mở app:

```sql
SELECT
    COUNT(*) AS app_open_events,
    COUNT(DISTINCT user_id) AS users_opened_app
FROM app_events
WHERE event_name='app_open';
```

Kết quả: 4 app-open events, 3 users (U01, U02, U03). Cả hai con số đều có ý nghĩa nhưng tên metric phải phân biệt.

### 4.2. Đếm order và customer trên cùng bảng

Từ fixture `orders`:

```sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS customers
FROM orders
WHERE status='captured';
```

Kết quả đúng: `order_rows=4`, `orders=4`, `customers=3`. Nếu `order_id` không unique trong nguồn, `COUNT(DISTINCT order_id)` có thể che duplicate ingestion; cần kiểm uniqueness riêng.

### 4.3. Distinct count không chữa được duplicate business key

Nếu `orders` có hai dòng `O201`:

- `COUNT(*)` tăng một;
- `COUNT(DISTINCT order_id)` vẫn không tăng;
- `SUM(captured_amount_vnd)` có thể bị cộng hai lần;
- `COUNT(DISTINCT customer_id)` có thể vẫn không đổi.

Một báo cáo chỉ nhìn distinct orders/customers sẽ không phát hiện duplicate amount. Phải kiểm uniqueness của business key và xử lý duplicate theo nguồn gốc, version và quy tắc nghiệp vụ.

### 4.4. Không nhầm số dòng, số key khác null và số key duy nhất

| Phép đo | Câu hỏi nó trả lời |
|:--|:--|
| `COUNT(*)` | Có bao nhiêu dòng sau filter/join? |
| `COUNT(order_id)` | Có bao nhiêu dòng có order_id không null? |
| `COUNT(DISTINCT order_id)` | Có bao nhiêu order_id khác nhau, không null? |
| `COUNT(DISTINCT customer_id)` | Có bao nhiêu customer_id khác nhau, không null? |

Nếu `customer_id` null trên 10% event, distinct customer count không bao gồm các dòng đó. Hãy báo thêm missing-key rate:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(customer_id) AS rows_with_customer_id,
    COUNT(*)-COUNT(customer_id) AS rows_missing_customer_id,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM app_events;
```

Không tự gán mọi NULL về cùng một customer giả để tăng distinct count.

## 5. Join fan-out: vì sao tổng tiền bị nhân lên?

### 5.1. Quan hệ 1:N × 1:N tạo tích số dòng

O201 có:

- 2 dòng item: I201, I202;
- 2 refund: R201, R202.

Join `orders` → `order_items` → `refunds` chỉ theo `order_id` tạo tất cả cặp item-refund:

| order_id | item_id | refund_id |
|:--|:--|:--|
| O201 | I201 | R201 |
| O201 | I201 | R202 |
| O201 | I202 | R201 |
| O201 | I202 | R202 |

O201 xuất hiện **4 lần**, mặc dù chỉ có một order. Hai item và hai refund tạo \(2\times2=4\) tổ hợp.

### 5.2. Số dòng sau raw LEFT JOIN

Với captured orders và LEFT JOIN hai bảng chi tiết:

| Order | Số item | Số refund | Dòng kết quả |
|:--|--:|--:|--:|
| O201 | 2 | 2 | 4 |
| O202 | 2 | 0 | 2 |
| O203 | 1 | 1 | 1 |
| O204 | 1 | 0 | 1 |
| **Tổng** | | | **8 dòng** |

Với hai quan hệ con độc lập, số dòng cho một order là:

\[
\max(1,n_{\rm items})\times\max(1,n_{\rm refunds}).
\]

Đây là số dòng của phép join raw; nó không còn là số order.

### 5.3. Query sai nhưng chạy thành công

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    SUM(o.captured_amount_vnd) AS gross_vnd,
    SUM(i.line_amount_vnd) AS item_vnd,
    SUM(r.refund_amount_vnd) AS refund_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id=o.order_id
LEFT JOIN refunds AS r
  ON r.order_id=o.order_id
WHERE o.status='captured';
```

Kết quả của fixture:

| Chỉ số | Đúng | Raw JOIN | Sai lệch |
|:--|--:|--:|--:|
| Số order rows ở grain order | 4 | 8 joined rows | +4 dòng |
| Distinct orders | 4 | 4 | Không đổi |
| Gross captured | 530.000 | **1.030.000** | +500.000 |
| Item amount | 530.000 | **630.000** | +100.000 |
| Refund | 35.000 | **50.000** | +15.000 |

Điểm đáng chú ý: `COUNT(DISTINCT order_id)` vẫn là 4, nên một kiểm tra chỉ đếm distinct order có thể pass dù ba tổng tiền sai.

### 5.4. Giải thích phép tính

- **Gross:** O201 bị lặp 4 lần = 400.000; O202 bị lặp 2 lần = 400.000; O203=150.000; O204=80.000. Tổng **1.030.000 VND**.
- **Item:** hai item O201 bị lặp theo hai refund, tổng 200.000; O202=200.000; O203=150.000; O204=80.000. Tổng **630.000 VND**.
- **Refund:** hai refund O201 bị lặp theo hai item, thành 30.000; refund O203=20.000. Tổng **50.000 VND**.

### 5.5. Vì sao GROUP BY hoặc DISTINCT ở cuối không cứu được?

`GROUP BY customer_id` sẽ cộng các bản sao của O201 vào cùng nhóm C01. `COUNT(DISTINCT order_id)` chỉ sửa count ở cấp order, không sửa `SUM(gross)`.

`SUM(DISTINCT captured_amount_vnd)` cũng sai: O201 và một order khác có thể có cùng amount hợp lệ. DISTINCT theo **giá trị tiền** sẽ gộp hai giao dịch khác nhau.

**Cách sửa đúng:** tính mỗi measure ở grain nguồn của nó; aggregate từng bảng con về grain order trước khi nối; sau đó mới tổng hợp lên customer.

## 6. Cách sửa: aggregate từng bảng con trước khi JOIN

### 6.1. Quy tắc một dòng/order

Mục tiêu là tính gross, item total, refund và net theo order/customer. Ta tạo:

- `captured_orders`: một dòng/order từ nguồn orders;
- `item_by_order`: một dòng/order sau khi aggregate item;
- `refund_by_order`: một dòng/order sau khi aggregate refund;
- `order_facts`: nối các bảng đã có tối đa một dòng/order.

Sơ đồ:

```text
orders ──────────────────────────────┐
  1 row/order                       │
                                    ├── LEFT JOIN
order_items → GROUP BY order_id ────┤      ↓
  1 row/order                       │  order_facts
                                    │  1 row/order
refunds → GROUP BY order_id ────────┘      ↓
                                      GROUP BY customer
```

### 6.2. SQL PostgreSQL an toàn ở grain order

```sql
WITH captured_orders AS (
    SELECT
        order_id,
        customer_id,
        captured_amount_vnd
    FROM orders
    WHERE status='captured'
),
item_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_rows,
        COUNT(line_amount_vnd) AS item_amount_rows,
        SUM(line_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
),
refund_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS refund_rows,
        COUNT(refund_amount_vnd) AS refund_amount_rows,
        SUM(refund_amount_vnd) AS refund_total_vnd
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY order_id
),
order_facts AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.captured_amount_vnd AS gross_vnd,
        i.item_rows,
        i.item_amount_rows,
        i.item_total_vnd,
        r.refund_rows,
        r.refund_amount_rows,
        CASE
          WHEN r.refund_rows IS NULL THEN 0
          ELSE r.refund_total_vnd
        END AS refund_vnd
    FROM captured_orders AS o
    LEFT JOIN item_by_order AS i
      ON i.order_id=o.order_id
    LEFT JOIN refund_by_order AS r
      ON r.order_id=o.order_id
)
SELECT
    COUNT(*) AS captured_orders,
    COUNT(DISTINCT customer_id) AS customers,
    SUM(gross_vnd) AS gross_vnd,
    SUM(item_total_vnd) AS item_detail_vnd,
    SUM(refund_vnd) AS refund_vnd,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE refund_rows IS NOT NULL
          AND refund_amount_rows<>refund_rows
      )=0
      THEN SUM(gross_vnd-refund_vnd)
      ELSE NULL
    END AS net_vnd,
    COUNT(*) FILTER (
      WHERE item_rows IS NULL
    ) AS orders_without_item_rows,
    COUNT(*) FILTER (
      WHERE item_rows IS NOT NULL
        AND item_amount_rows<>item_rows
    ) AS orders_with_missing_item_amount,
    COUNT(*) FILTER (
      WHERE refund_rows IS NOT NULL
        AND refund_amount_rows<>refund_rows
    ) AS orders_with_missing_refund_amount
FROM order_facts;
```

Kết quả fixture:

| Metric | Kết quả |
|:--|--:|
| Captured orders | **4** |
| Customers | **3** |
| Gross captured | **530.000 VND** |
| Item detail | **530.000 VND** |
| Settled refunds | **35.000 VND** |
| Net captured | **495.000 VND** |
| Orders không có item row | **0** |
| Orders có item amount null | **0** |
| Orders có refund amount null | **0** |

Query giữ đúng một dòng/order và không tạo tổ hợp item × refund. Nếu một refund row có amount null, số refund rows sẽ khác số amount rows; query không công bố net như thể amount null bằng 0.

### 6.3. Tổng hợp customer sau khi có order facts

Thay phần SELECT cuối bằng:

```sql
SELECT
    customer_id,
    COUNT(*) AS captured_orders,
    SUM(gross_vnd) AS gross_vnd,
    SUM(refund_vnd) AS refund_vnd,
    SUM(gross_vnd-refund_vnd) AS net_vnd
FROM order_facts
GROUP BY customer_id
ORDER BY customer_id;
```

Kết quả:

| customer_id | Orders | Gross VND | Refund VND | Net VND |
|:--|--:|--:|--:|--:|
| C01 | 2 | 300.000 | 15.000 | 285.000 |
| C02 | 1 | 150.000 | 20.000 | 130.000 |
| C03 | 1 | 80.000 | 0 | 80.000 |
| **Tổng** | **4** | **530.000** | **35.000** | **495.000** |

Điều kiện để query cuối đúng: `order_facts` thực sự một dòng/order. Nếu `orders.order_id` bị duplicate từ đầu, phải xử lý/điều tra nguồn trước khi tin kết quả.

### 6.4. Nếu chỉ cần biết có refund, dùng EXISTS

Nếu câu hỏi là “có bao nhiêu order captured có ít nhất một refund settled?”, không cần nối tất cả refund rows:

```sql
SELECT
    COUNT(*) AS orders_with_refund
FROM orders AS o
WHERE o.status='captured'
  AND EXISTS (
      SELECT 1
      FROM refunds AS r
      WHERE r.order_id=o.order_id
        AND r.refund_status='settled'
  );
```

`EXISTS` chỉ kiểm tra có match hay không; nó không nhân dòng order theo số refund. Với fixture, kết quả là **2 orders** (O201 và O203).

Nếu muốn đếm số order **không có** refund, dùng `NOT EXISTS`. Không cần join detail chỉ để kiểm tra sự tồn tại.

### 6.5. Chọn measure ở grain nguồn

| Measure | Grain gốc | Cách xử lý trước khi join |
|:--|:--|:--|
| Gross captured | Order | Lấy từ một dòng/order sau filter. |
| Item revenue | Order-item | Aggregate theo order hoặc product tùy câu hỏi. |
| Refund amount | Refund transaction | Aggregate theo order; không nhân theo số item. |
| Payment attempt count | Payment attempt | Aggregate theo order nếu báo cáo ở order grain. |
| Unique customers | Customer | Đếm distinct customer ở population đã xác định. |

Nếu cần refund theo product/item nhưng refund chỉ gắn với order, không có cơ sở tự gán refund cho từng item. Cần item-level refund ID hoặc allocation rule được nghiệp vụ/Finance phê duyệt; nếu chưa có, báo gross theo item và refund theo order riêng.

## 7. Distinct count không cộng được qua các nhóm chồng lấn

### 7.1. Unique customers theo tháng

Giả sử:

| Tháng | Customer có order |
|:--|:--|
| Tháng 1 | C01, C02 |
| Tháng 2 | C01, C03 |

Distinct customers mỗi tháng:

- Tháng 1: 2;
- Tháng 2: 2.

Nhưng distinct customers của cả hai tháng là **3** (C01, C02, C03), không phải 4. C01 xuất hiện ở cả hai tháng.

| Phép tính | Kết quả | Ý nghĩa |
|:--|--:|:--|
| 2 + 2 | 4 | Customer-months / tổng số lần customer hoạt động trong tháng. |
| Distinct trên toàn kỳ | **3** | Unique customers trong cả hai tháng. |

Hai metric đều có thể hợp lệ; chỉ sai khi gọi tổng customer-months là unique customers.

### 7.2. Unique customers theo channel

Một customer có thể đi qua nhiều channel:

| Customer | Channel đã tương tác |
|:--|:--|
| C01 | Organic, Email |
| C02 | Organic |
| C03 | Paid |

Distinct customer theo channel:

| Channel | Unique customers |
|:--|--:|
| Organic | 2 |
| Email | 1 |
| Paid | 1 |
| **Tổng các channel** | **4** |

Unique customers toàn bộ là **3**. Tổng theo channel bằng 4 vì C01 thuộc hai channel. Nếu mục tiêu là tổng unique customer, không cộng các số channel; nếu mục tiêu là customer-channel touches, tổng 4 có ý nghĩa khác.

### 7.3. SQL: tính distinct theo nhóm và toàn kỳ riêng biệt

```sql
WITH eligible_orders AS (
    SELECT DISTINCT
        customer_id,
        -- paid_at là timestamptz; bucket theo giờ địa phương.
        DATE_TRUNC(
            'month',
            paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS month
    FROM orders
    WHERE status='captured'
      AND paid_at IS NOT NULL
)
SELECT
    month,
    COUNT(DISTINCT customer_id) AS monthly_customers
FROM eligible_orders
GROUP BY month
ORDER BY month;

-- Unique trong toàn bộ khoảng thời gian:
SELECT COUNT(DISTINCT customer_id) AS period_customers
FROM orders
WHERE status='captured'
  AND paid_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND paid_at <  TIMESTAMPTZ '2026-03-01 00:00:00+07';
```

Không lấy tổng `monthly_customers` để thay cho `period_customers`. Với báo cáo nhiều tháng, có thể trình bày cả hai metric và đặt tên chính xác.

### 7.4. Distinct count có tính chất không cộng (non-additive)

Các tổng như revenue thường cộng được qua các nhóm **nếu** mỗi giao dịch thuộc đúng một nhóm và filter/measure nhất quán. Distinct count thường không cộng được vì cùng entity có thể xuất hiện ở nhiều nhóm.

| Metric | Có cộng được qua nhóm không? | Điều kiện |
|:--|:--|:--|
| Gross revenue | Thường có | Nhóm loại trừ nhau, mỗi order chỉ thuộc một nhóm và không bị fan-out. |
| Number of orders | Có thể | Đếm đúng order key và mỗi order thuộc đúng một nhóm trong phép phân rã. |
| Unique customers | Thường không | Một customer có thể nằm trong nhiều tháng/channel/product segment. |
| DAU | Không cộng thành MAU | Một user có thể hoạt động nhiều ngày. |
| Customer-months | Có | Đây là số cặp customer-tháng, không phải unique customers. |
| Sessions | Có thể | Mỗi session có key duy nhất và được gán đúng một partition. |

Nếu các nhóm thật sự loại trừ nhau, unique counts có thể cộng được; phải chứng minh partition không overlap thay vì mặc định.

### 7.5. Cohort, funnel và retention cũng cần đúng đơn vị

- **Cohort size:** thường là distinct users được gán vào một cohort duy nhất theo rule đã chốt.
- **Retention:** numerator là users quay lại trong kỳ; denominator là users đủ điều kiện của cohort. Không cộng retained users qua nhiều ngày để gọi là unique retained users toàn kỳ.
- **Funnel:** cùng một user có thể tạo nhiều event ở mỗi bước. Cần định nghĩa funnel theo user/session/order và quy tắc thứ tự thời gian; không đếm raw events rồi gọi là số người chuyển bước.
- **Conversion:** numerator và denominator phải cùng population/unit. 120 orders / 100 customers không phải conversion rate 120% nếu mẫu số được định nghĩa là unique customers.

### 7.6. Khi cần tổng hợp distinct count trên dữ liệu lớn

Một số warehouse hỗ trợ approximate distinct count hoặc HyperLogLog sketches. Đây có thể là lựa chọn phù hợp cho dashboard quy mô lớn khi sai số ước lượng được chấp nhận.

Trước khi dùng:

1. Chốt entity key và population như exact count;
2. Ghi rõ đây là ước lượng, không gọi là số chính xác;
3. Hiểu sai số/độ tin cậy theo engine và cấu hình;
4. Dùng sketch có thể merge đúng cách nếu cần tổng hợp;
5. Không cộng các approximate distinct counts độc lập qua các partition chồng lấn;
6. Dùng exact count cho đối soát tài chính hoặc nơi yêu cầu độ chính xác tuyệt đối.

Approximate algorithm giải quyết chi phí tính toán; nó **không sửa sai grain, join fan-out hoặc định nghĩa entity**.

## 8. Phân biệt duplicate dữ liệu với nhiều sự kiện hợp lệ

### 8.1. Một entity có nhiều dòng chưa chắc là duplicate

| Tình huống | Có phải duplicate không? | Lý do |
|:--|:--|:--|
| Một user mở app 5 lần | Không | 5 event hợp lệ; chỉ đếm 1 user trong metric unique users. |
| Một order có 3 item | Không | 3 order-item rows hợp lệ. |
| Một order có 2 refund transaction | Không | Hai giao dịch refund có thể đều hợp lệ. |
| Cùng `event_id` được ingest hai lần do retry | Có khả năng | Cần kiểm stable event key và payload. |
| Hai payment attempt khác ID cho một order | Không | Hai lần thử thanh toán, dù chỉ một lần thành công. |
| Cùng `order_id` có hai amount khác nhau | Cần điều tra | Có thể version history, update hoặc source conflict. |

**Deduplication** là quyết định về bản ghi trùng theo business key và quy tắc nguồn. **Distinct counting** là cách đếm entity duy nhất. Hai việc này khác nhau.

### 8.2. Không dùng SELECT DISTINCT * để deduplicate tùy tiện

`SELECT DISTINCT *` chỉ loại các dòng giống nhau trên tất cả cột được chọn. Nó không biết:

- Hai dòng có cùng event ID nhưng payload khác, dòng nào đúng;
- Hai event giống hệt nội dung nhưng là hai lần xảy ra hợp lệ;
- Một bản ghi cũ và một bản cập nhật có quan hệ version;
- Một retry có thể khác `ingested_at` nhưng cùng business event.

Trước khi dedup cần xác định:

1. Stable business key (ví dụ `event_id`, `payment_id`);
2. Nguồn có thể gửi retry hay update không;
3. Quy tắc chọn version (source sequence, version number, `available_at`);
4. Xử lý trường hợp cùng key nhưng payload conflict;
5. Số dòng loại và audit trail.

### 8.3. Chọn một bản ghi theo key với ROW_NUMBER

Nếu contract xác nhận mỗi `event_id` chỉ giữ phiên bản mới nhất theo `source_version` rồi `available_at`, có thể dùng:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY source_version DESC,available_at DESC
        ) AS rn
    FROM raw_events AS e
)
SELECT *
FROM ranked
WHERE rn=1;
```

Đây là pattern có điều kiện. Không tự chọn `MAX(available_at)` nếu timestamp không đại diện cho version đúng; khi hai dòng cùng version/timestamp, cần tie-breaker ổn định hoặc báo conflict.

### 8.4. Idempotency và ingestion retry

Pipeline idempotent cần đảm bảo chạy lại cùng batch không tạo thêm business event. Có thể dùng unique constraint/merge theo stable key và source version. Tuy nhiên:

- Key không ổn định thì unique constraint sai;
- Event hợp lệ có nhiều bản ghi thì dedup theo user/order sẽ xóa dữ liệu;
- Retry có payload khác cần quarantine, không ghi đè im lặng;
- Một lần thanh toán thất bại và một lần thành công là hai payment attempts, không phải một payment record trùng.

## 9. Những trường hợp đặc biệt dễ làm COUNT và SUM sai

### 9.1. Khóa ghép và phạm vi tenant

Nếu `order_id` chỉ duy nhất trong từng tenant, khóa thực là `(tenant_id, order_id)`. Nối bằng `order_id` riêng có thể ghép chéo hai tenant có cùng ID.

```sql
ON a.tenant_id=b.tenant_id
AND a.order_id=b.order_id
```

Distinct count cũng cần đúng scope: `COUNT(DISTINCT order_id)` toàn hệ thống có thể đếm thiếu nếu nhiều tenant tái sử dụng ID. Có thể cần distinct composite key hoặc tạo surrogate key đã xác nhận.

Trong PostgreSQL có thể đếm cặp khóa bằng row constructor:

```sql
SELECT COUNT(DISTINCT (tenant_id,order_id)) AS unique_tenant_orders
FROM orders;
```

Dialect khác có thể dùng cú pháp khác; kiểm tra engine và null semantics trước khi dùng.

### 9.2. NULL trong khóa

SQL không coi `NULL = NULL` là TRUE; `COUNT(DISTINCT key)` bỏ qua NULL. pandas `merge()` có hành vi khác: các khóa null có thể khớp nhau. Vì vậy:

- Báo số dòng thiếu key;
- Không tự thay NULL thành cùng một chuỗi rồi join;
- Tách null-key records để điều tra;
- Kiểm lại behavior của công cụ đang dùng.

### 9.3. Slowly changing dimension

Một customer có nhiều phiên bản segment theo thời gian. Nếu join order với lịch sử segment chỉ bằng `customer_id`, một order có thể match nhiều version, làm tăng số order và doanh thu trong từng segment.

Join cần thêm validity interval tại thời điểm giao dịch và kiểm tra overlap. Chọn một version tùy tiện bằng `ROW_NUMBER()` có thể che lỗi lịch sử.

### 9.4. Late-arriving data và as-of

Một refund có thể phát sinh trước snapshot nhưng chỉ vào warehouse sau snapshot. Nếu query hồi cứu dùng toàn bộ dữ liệu hiện tại, kết quả lịch sử thay đổi. Ghi rõ:

- Business timestamp (`paid_at`, `refund_settled_at`);
- Availability timestamp (`available_at`);
- Snapshot/as-of và watermark;
- Chính sách restatement khi dữ liệu đến muộn.

Không so sánh hai kỳ có mức độ trưởng thành dữ liệu khác nhau mà không nêu giới hạn.

### 9.5. Nhiều-nhiều qua bridge table

User có thể thuộc nhiều campaign; campaign có nhiều user. Join user → bridge → campaign đổi grain từ user thành user-campaign. Nếu cộng lifetime revenue của user sau join, revenue có thể lặp theo số campaign.

Chỉ báo revenue theo campaign khi có attribution/allocation rule được duyệt. Nếu chỉ muốn biết user có tham gia campaign, dùng `EXISTS`; nếu muốn số membership, đếm cặp `(user_id,campaign_id)`.

### 9.6. Fan-out có thể xuất hiện trong BI semantic layer

Ngay cả khi SQL nguồn đúng, dashboard có thể đếm trùng do:

- Relationship trong semantic model khai báo sai cardinality;
- Measure từ fact table bị join với một dimension có nhiều dòng/key;
- Chọn field ở mức detail làm thay đổi grain của query;
- Một visual dùng `COUNT` thay cho distinct count;
- Filter từ bảng bridge làm thay đổi population.

Reviewer cần xem SQL thực tế được BI sinh ra và kiểm tra query plan/row grain, không chỉ đọc công thức metric trên giao diện.

### 9.7. User, account và customer không mặc nhiên là một thực thể

Một người có thể dùng nhiều thiết bị, có nhiều tài khoản hoặc mua hàng với tư cách guest. Ngược lại, một account có thể được nhiều người dùng chung. Vì vậy:

- `user_id` thường định danh một hồ sơ người dùng trong ứng dụng;
- `account_id` định danh tài khoản đăng nhập/thuộc tổ chức;
- `customer_id` định danh đối tượng khách hàng trong hệ thống nghiệp vụ;
- Person-level dedup cần identity resolution rule đã được phê duyệt.

Không gộp các ID theo email/phone tùy tiện; có thể có shared contact, thay đổi thông tin hoặc nhiều người dùng chung địa chỉ. Nếu cần báo cáo person-level, ghi rõ graph/version/as-of dùng để nối danh tính và mức bất định.

## 10. Bộ kiểm tra SQL trước và sau JOIN

### 10.1. Kiểm tra uniqueness của key nguồn

```sql
-- Mỗi order_id phải có đúng một dòng trong orders.
SELECT order_id,COUNT(*) AS rows_per_key
FROM orders
GROUP BY order_id
HAVING COUNT(*)<>1;

-- Mỗi item_id phải duy nhất.
SELECT item_id,COUNT(*) AS rows_per_key
FROM order_items
GROUP BY item_id
HAVING COUNT(*)<>1;

-- Mỗi refund_id phải duy nhất.
SELECT refund_id,COUNT(*) AS rows_per_key
FROM refunds
GROUP BY refund_id
HAVING COUNT(*)<>1;
```

Kết quả mong đợi cho fixture là không có dòng nào. Nếu key nguồn không unique, phải xác định duplicate thật hay lịch sử/version trước khi join.

### 10.2. Kiểm tra orphan bằng NOT EXISTS

```sql
SELECT i.*
FROM order_items AS i
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id=i.order_id
);

SELECT r.*
FROM refunds AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id=r.order_id
);
```

Hai query tìm item/refund không có order tương ứng. Cần kiểm NULL key riêng vì một khóa null cũng không tìm được parent qua phép so sánh bằng.

### 10.3. Đếm số dòng và số entity trước/sau join

```sql
WITH captured AS (
    SELECT *
    FROM orders
    WHERE status='captured'
),
joined AS (
    SELECT o.order_id,o.customer_id,
           i.item_id,r.refund_id
    FROM captured AS o
    LEFT JOIN order_items AS i USING(order_id)
    LEFT JOIN refunds AS r USING(order_id)
)
SELECT
    (SELECT COUNT(*) FROM captured) AS source_rows,
    (SELECT COUNT(DISTINCT order_id) FROM captured)
        AS source_orders,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS joined_orders,
    COUNT(DISTINCT customer_id) AS customers
FROM joined;
```

Fixture trả source rows=4, source orders=4, joined rows=8, joined orders=4, customers=3. Nếu chỉ nhìn joined orders, fan-out không bị phát hiện.

### 10.4. Đo fan-out theo từng key

```sql
WITH item_counts AS (
    SELECT order_id,COUNT(*) AS n_items
    FROM order_items
    GROUP BY order_id
),
refund_counts AS (
    SELECT order_id,COUNT(*) AS n_refunds
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.n_items,0) AS n_items,
    COALESCE(r.n_refunds,0) AS n_refunds,
    GREATEST(1,COALESCE(i.n_items,0))
      * GREATEST(1,COALESCE(r.n_refunds,0))
      AS expected_left_join_rows
FROM orders AS o
LEFT JOIN item_counts AS i USING(order_id)
LEFT JOIN refund_counts AS r USING(order_id)
WHERE o.status='captured'
ORDER BY o.order_id;
```

O201 dự kiến 4 dòng; O202 dự kiến 2; O203 và O204 mỗi order một dòng. Đây là cách định lượng fan-out theo key thay vì đoán từ tổng row count.

### 10.5. Đối soát measure với nguồn

Với KPI order-level, kiểm:

- Số dòng order facts = số captured orders sau khi xác minh order key unique;
- Gross ở order facts = tổng captured amount từ orders theo cùng filter;
- Item total = tổng item của captured orders theo đúng policy;
- Refund total = tổng settled refunds theo cùng snapshot;
- Net = gross − refund, chỉ khi refund amount đủ và policy cho phép;
- Distinct customers ở output = distinct customer của population nguồn.

Không dùng hệ số chia theo số item để “sửa” tổng. Số item thay đổi theo order và không giải quyết được refund fan-out hoặc row loss.

## 11. Kiểm chứng độc lập bằng pandas

### 11.1. Dựng fixture và xác minh key

Đoạn code sau tạo dữ liệu tổng hợp trong bộ nhớ. Nó không kết nối database và không đọc dữ liệu bên ngoài.

```python
import pandas as pd

orders = pd.DataFrame([
    ("O201","C01","captured",100_000),
    ("O202","C01","captured",200_000),
    ("O203","C02","captured",150_000),
    ("O204","C03","captured",80_000),
    ("O205","C03","pending",50_000),
],columns=[
    "order_id","customer_id","status","captured_amount_vnd"
])

items = pd.DataFrame([
    ("I201","O201",60_000),
    ("I202","O201",40_000),
    ("I203","O202",150_000),
    ("I204","O202",50_000),
    ("I205","O203",150_000),
    ("I206","O204",80_000),
    ("I207","O205",50_000),
],columns=["item_id","order_id","line_amount_vnd"])

refunds = pd.DataFrame([
    ("R201","O201","settled",10_000),
    ("R202","O201","settled",5_000),
    ("R203","O203","settled",20_000),
],columns=[
    "refund_id","order_id","refund_status","refund_amount_vnd"
])

assert orders["order_id"].is_unique
assert items["item_id"].is_unique
assert refunds["refund_id"].is_unique
assert orders["order_id"].notna().all()
assert items["order_id"].notna().all()
assert refunds["order_id"].notna().all()

captured = orders.loc[orders["status"].eq("captured")].copy()
assert len(captured)==4
assert captured["order_id"].nunique()==4
assert captured["customer_id"].nunique()==3
assert captured["captured_amount_vnd"].sum()==530_000
```

### 11.2. Tái hiện join sai

```python
raw_items = captured.merge(
    items,
    on="order_id",
    how="left",
    validate="one_to_many"
)

# many_to_many không kiểm chứng cardinality mong muốn;
# dùng ở đây có chủ ý để tái hiện fan-out.
raw_join = raw_items.merge(
    refunds.loc[refunds["refund_status"].eq("settled")],
    on="order_id",
    how="left",
    validate="many_to_many"
)

assert len(raw_items)==6
assert len(raw_join)==8
assert raw_join["order_id"].nunique()==4
assert raw_join["captured_amount_vnd"].sum()==1_030_000
assert raw_join["line_amount_vnd"].sum()==630_000
assert raw_join["refund_amount_vnd"].sum()==50_000
```

`validate="many_to_many"` cho phép merge mà không kiểm tra cardinality. Không xem tùy chọn này là một assertion; nó chỉ được dùng để dựng ví dụ lỗi.

### 11.3. Aggregate từng bảng con và merge one-to-one

```python
item_by_order = (
    items.groupby("order_id",as_index=False)
    .agg(
        item_rows=("item_id","size"),
        item_amount_rows=("line_amount_vnd","count"),
        item_total_vnd=(
            "line_amount_vnd",
            lambda s:s.sum(min_count=1)
        ),
    )
)

settled = refunds.loc[
    refunds["refund_status"].eq("settled")
].copy()
refund_by_order = (
    settled.groupby("order_id",as_index=False)
    .agg(
        refund_rows=("refund_id","size"),
        refund_amount_rows=("refund_amount_vnd","count"),
        refund_total_vnd=(
            "refund_amount_vnd",
            lambda s:s.sum(min_count=1)
        ),
    )
)

assert item_by_order["order_id"].is_unique
assert refund_by_order["order_id"].is_unique

safe = captured.merge(
    item_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
    indicator="item_match"
).merge(
    refund_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
    indicator="refund_match"
)

has_refund = safe["refund_rows"].notna()
refund_amount_complete = (
    (~has_refund)
    | safe["refund_amount_rows"].eq(safe["refund_rows"])
)
safe["refund_vnd"] = safe["refund_total_vnd"].where(
    refund_amount_complete
)
safe.loc[~has_refund,"refund_vnd"] = 0
safe["net_vnd"] = (
    safe["captured_amount_vnd"]-safe["refund_vnd"]
)

assert len(safe)==4
assert safe["order_id"].is_unique
assert safe["captured_amount_vnd"].sum()==530_000
assert safe["item_total_vnd"].sum()==530_000
assert safe["refund_vnd"].sum()==35_000
assert safe["net_vnd"].sum()==495_000
assert safe["refund_rows"].isna().sum()==2
assert refund_amount_complete.all()
```

Đoạn code chỉ quy refund về 0 khi **không có refund record**. Nếu có refund record nhưng thiếu amount, `refund_amount_complete` là False, `refund_vnd` và `net_vnd` của order đó vẫn là missing; cần điều tra trước khi cộng net để tránh âm thầm bỏ qua phần tiền chưa xác định.

### 11.4. Đếm distinct theo tháng và không cộng nhầm

```python
customer_month = pd.DataFrame([
    ("2026-01","C01"),
    ("2026-01","C02"),
    ("2026-02","C01"),
    ("2026-02","C03"),
],columns=["month","customer_id"])

monthly_unique = (
    customer_month.groupby("month")["customer_id"].nunique()
)
period_unique = customer_month["customer_id"].nunique()

assert monthly_unique.to_dict()=={
    "2026-01":2,
    "2026-02":2,
}
assert monthly_unique.sum()==4
assert period_unique==3
```

`monthly_unique.sum()` đo tổng customer-months bằng 4; `period_unique` đo unique customers toàn kỳ bằng 3. Chúng trả lời hai câu hỏi khác nhau.

### 11.5. Giữ unmatched rows bằng merge indicator

Pandas cung cấp cột `left_only`, `right_only`, `both` khi bật `indicator=True`. Có thể dùng để báo coverage:

```python
coverage = captured[["order_id"]].merge(
    item_by_order[["order_id"]],
    on="order_id",
    how="left",
    validate="one_to_one",
    indicator=True
)

missing_item_orders = coverage.loc[
    coverage["_merge"].eq("left_only"),"order_id"
].tolist()
assert missing_item_orders==[]
```

Trong fixture hiện tại, tất cả captured orders có item rows. Nếu một order bị thiếu item, test sẽ trả order đó trong `missing_item_orders`; reviewer quyết định đó là lỗi hay ngoại lệ được chấp nhận.

## 12. Bài tập thực hành: phân biệt entity count và join fan-out

**Bài tập này là một ca độc lập**, không cộng dồn với fixture O201–O205. Mọi dữ liệu giả định; đơn vị tiền là VND.

### 12.1. Dữ liệu

```text
orders:
order_id  customer_id  status     captured_amount
A301      U1           captured   120000
A302      U1           captured   80000
A303      U2           captured   200000
A304      U3           captured   100000

order_items:
item_id   order_id     line_amount
J301      A301         70000
J302      A301         50000
J303      A302         80000
J304      A303         100000
J305      A303         100000

refunds:
refund_id order_id     status     refund_amount
Q301      A301         settled    10000
Q302      A301         settled    5000
Q303      A303         settled    20000
```

Quan hệ:

- Có 4 captured orders và 3 customers;
- A301 có 2 items và 2 refunds;
- A302 có 1 item, không có refund;
- A303 có 2 items và 1 refund;
- A304 không có item detail và không có refund.

### 12.2. Câu hỏi

1. Tính số captured orders, unique customers, gross, item total, refund và net đúng.
2. Nếu join raw hai bảng detail bằng LEFT JOIN, mỗi order tạo bao nhiêu dòng? Tổng joined rows?
3. Tính raw `SUM(captured_amount)`, `SUM(line_amount)`, `SUM(refund_amount)`.
4. `COUNT(DISTINCT order_id)` sau raw join có phát hiện fan-out không? Giải thích.
5. INNER JOIN items sẽ loại order nào? INNER JOIN tiếp refunds còn lại order nào?
6. Viết hướng sửa bằng cách aggregate mỗi bảng con về order_id.
7. Nếu dashboard hiển thị unique customers theo tháng là 2 và 2, có thể kết luận cả hai tháng có 4 unique customers không? Cần biết gì thêm?

## 13. Đáp án và cách tự đối chiếu

### 13.1. Số đúng ở grain order

| Order | Gross | Item | Refund | Net |
|:--|--:|--:|--:|--:|
| A301 | 120.000 | 120.000 | 15.000 | 105.000 |
| A302 | 80.000 | 80.000 | 0 | 80.000 |
| A303 | 200.000 | 200.000 | 20.000 | 180.000 |
| A304 | 100.000 | 0 / missing detail | 0 | 100.000 |
| **Tổng** | **500.000** | **400.000** | **35.000** | **465.000** |

Có **4 captured orders** và **3 customers**. Item detail chỉ bao phủ 3/4 order, tổng 400.000 VND. Không được kết luận gross chỉ là 400.000 vì A304 vẫn là captured order.

### 13.2. Số dòng raw LEFT JOIN

| Order | Item rows | Refund rows | Joined rows |
|:--|--:|--:|--:|
| A301 | 2 | 2 | **4** |
| A302 | 1 | 0 | **1** |
| A303 | 2 | 1 | **2** |
| A304 | 0 | 0 | **1** |
| **Tổng** | | | **8** |

### 13.3. Tổng sai sau raw join

| Measure | Đúng | Raw join | Sai lệch |
|:--|--:|--:|--:|
| Gross | 500.000 | **1.060.000** | +560.000 |
| Item | 400.000 | **520.000** | +120.000 |
| Refund | 35.000 | **50.000** | +15.000 |
| Distinct orders | 4 | **4** | Không đổi |

Gross raw: A301 lặp 4 lần = 480.000; A302=80.000; A303 lặp 2 lần = 400.000; A304=100.000; tổng 1.060.000.

Item raw: A301 item total 120.000 lặp hai lần = 240.000; A302=80.000; A303 item total 200.000; tổng 520.000.

Refund raw: hai refund A301 lặp theo hai item = 30.000; refund A303=20.000; tổng 50.000.

### 13.4. Row loss

- INNER JOIN items loại A304 vì không có item detail.
- INNER JOIN refunds tiếp theo loại A302 và A304; chỉ còn A301 và A303.
- Nếu KPI là gross captured, phải giữ cả bốn order. Thiếu item/refund không đồng nghĩa order không hợp lệ.

### 13.5. Distinct customers theo tháng

Hai tháng có 2 unique customers mỗi tháng có thể là:

- Tháng 1: U1, U2;
- Tháng 2: U1, U3.

Khi đó tổng monthly distinct là 4 customer-months nhưng unique customers toàn kỳ là 3. Cần xem danh sách/key overlap hoặc tính distinct trực tiếp trên toàn window.

## 14. Checklist phát hiện đếm trùng và tổng bị thổi phồng

### 14.1. Trước khi tính metric

- [ ] Câu hỏi yêu cầu đếm event, session, order, user hay customer?
- [ ] Grain của bảng nguồn và output đã được viết rõ?
- [ ] Entity key có đúng scope/tenant và có null không?
- [ ] Filter, status, timezone, time window và as-of đã chốt?
- [ ] Một entity có thể xuất hiện nhiều dòng hợp lệ không?
- [ ] Duplicate ingestion được phân biệt với nhiều event hợp lệ?

### 14.2. Trước và sau JOIN

- [ ] Cardinality của từng quan hệ được xác minh.
- [ ] Các bảng con nhiều dòng đã aggregate về grain cần nối khi cần.
- [ ] Không nối raw hai bảng 1:N độc lập rồi cộng additive measures.
- [ ] INNER/LEFT JOIN và filter không vô tình đổi population.
- [ ] Đếm raw rows và distinct entity riêng.
- [ ] Kiểm fan-out theo key và unmatched entity.
- [ ] Đối soát từng measure với nguồn ở cùng filter/snapshot.

### 14.3. Khi báo cáo distinct counts

- [ ] Tên metric nêu rõ entity và window.
- [ ] Không cộng distinct counts qua tháng/channel/cohort chồng lấn.
- [ ] Phân biệt unique users với user-days/customer-months.
- [ ] Denominator và numerator cùng đơn vị.
- [ ] Approximate distinct count được ghi rõ là ước lượng.
- [ ] Null IDs và excluded population được báo.

### 14.4. Trước khi phát hành

- [ ] Có uniqueness, not-null, relationship và reconciliation tests.
- [ ] Có fixture chứa 0, 1 và nhiều match.
- [ ] Có ví dụ duplicate key và null key để kiểm behavior.
- [ ] Query cuối giữ đúng grain đã cam kết.
- [ ] Reviewer nghiệp vụ xác nhận status, allocation và định nghĩa amount.
- [ ] Ghi source snapshot, query version, kết quả kiểm và giới hạn.

**Ghi nhớ:** hãy hỏi “một dòng là gì?” trước khi hỏi “đếm bao nhiêu?”. `COUNT(DISTINCT entity_id)` giúp đếm entity nhưng không sửa các measure đã bị nhân sau JOIN. Đừng cộng distinct counts qua các nhóm chồng lấn. Tính mỗi measure ở grain nguồn, aggregate bảng detail về grain đích trước khi nối, và đối soát cả **số entity lẫn tổng giá trị** trước khi tin dashboard.

