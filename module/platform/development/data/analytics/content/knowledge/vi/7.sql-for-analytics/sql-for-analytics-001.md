# Đọc lược đồ bán hàng và xác định mỗi dòng kết quả SQL đại diện cho điều gì

## Mục tiêu học tập

Trong **SQL cho phân tích**, trước khi đếm đơn hàng, tính doanh thu hay phân khúc khách hàng, cần trả lời một câu cơ bản: **mỗi dòng của bảng nguồn và mỗi dòng của kết quả SQL đại diện cho thực thể hoặc nhóm nào?** Nếu bỏ qua câu hỏi này, một phép `JOIN` có thể làm tăng số dòng, một phép `COUNT(*)` có thể đếm nhầm mặt hàng thành đơn hàng, còn `SUM()` có thể nhân đôi giá trị giao dịch.

Sau bài học, bạn có thể:

1. Đọc lược đồ bán hàng, xác định khóa chính, khóa ngoại, quan hệ một-nhiều và **độ hạt (grain)** của từng bảng.
2. Diễn đạt grain của kết quả các truy vấn `SELECT`, `JOIN`, `WHERE`, `GROUP BY`, `DISTINCT` và hàm cửa sổ.
3. Phân biệt **một khách hàng, một đơn hàng, một dòng hàng, một lần thử thanh toán** và **một nhóm tổng hợp theo ngày/khách hàng**.
4. Tính đúng số đơn, số lượng sản phẩm và giá trị đơn, tránh nhân bản do nối các bảng có grain khác nhau.
5. Kiểm tra tính duy nhất, khả năng liên kết và đối soát kết quả trước khi dùng SQL làm đầu vào cho phân tích bằng Python hoặc R.

Đây là kỹ năng nền tảng của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích có căn cứ. SQL tạo tập dữ liệu đáng tin để tiếp tục khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị. Một tập dữ liệu sai grain có thể khiến mọi bước sau đều sai.

## 1. Grain là gì và vì sao phải nêu trước khi viết truy vấn?

**Grain (độ hạt/cấp chi tiết)** mô tả **mỗi dòng trong bảng hoặc tập kết quả đại diện cho điều gì**. Cách phát biểu tốt là: “Mỗi dòng = một [thực thể hoặc tổ hợp chiều] trong [phạm vi và thời điểm]”.

Ví dụ:

| Tập dữ liệu | Một dòng đại diện cho | Khóa hoặc tổ hợp xác định dòng |
|---|---|---|
| `customers` | Một khách hàng trong danh sách hiện tại | `customer_id` |
| `orders` | Một đơn hàng, với trạng thái hiện tại của đơn | `order_id` |
| `order_items` | Một dòng sản phẩm trong một đơn | `order_item_id` |
| `payment_attempts` | Một lần thử thanh toán của đơn | `payment_attempt_id` |
| Tổng hợp theo khách hàng | Một khách hàng và các chỉ số của họ trong kỳ | `customer_id` |
| Tổng hợp theo ngày và thành phố | Một cặp **ngày địa phương × thành phố** | `(order_date_vn, city)` |

**Grain không đồng nghĩa với số cột.** Một truy vấn có hàng chục cột vẫn có thể có grain **một dòng/đơn**. Một truy vấn chỉ có `order_id` và `product_id` có thể có grain **một dòng/dòng hàng**, bởi một đơn chứa nhiều sản phẩm.

**Grain cũng không tự suy ra từ tên bảng.** Một bảng tên `sales` có thể là từng giao dịch, từng dòng hàng, từng hóa đơn hoặc số liệu tổng hợp theo ngày. Phải đọc **nghĩa nghiệp vụ, khóa và quy tắc tạo bản ghi**. Nếu không có thông tin chắc chắn, kiểm tra dữ liệu và xác nhận với chủ sở hữu nguồn; không coi việc các giá trị tình cờ không trùng trong vài dòng mẫu là ràng buộc vĩnh viễn.

### 1.1. Khóa chính, khóa ngoại và quan hệ

- **Khóa chính (primary key, PK):** Định danh duy nhất một dòng ở grain đã thiết kế. Ví dụ, `orders.order_id` định danh một đơn.
- **Khóa ngoại (foreign key, FK):** Cột tham chiếu thực thể ở bảng khác. Ví dụ, `orders.customer_id` trỏ đến `customers.customer_id`.
- **Quan hệ một-nhiều (1:N):** Một khách hàng có thể có nhiều đơn; một đơn có thể có nhiều dòng hàng hoặc nhiều lần thử thanh toán.
- **Quan hệ nhiều-một (N:1):** Nhiều dòng hàng cùng trỏ về một đơn; khi nối từ dòng hàng sang bảng đơn có PK duy nhất, số dòng hàng **không bị nhân lên**.

Trong kho dữ liệu phân tích, ràng buộc PK/FK đôi khi **không được cơ sở dữ liệu thực thi**. Khi ấy bản mô tả lược đồ thể hiện grain *dự kiến*; người phân tích vẫn cần đo số khóa trùng, NULL và khóa không liên kết được.

## 2. Lược đồ bán hàng mẫu để thực hành

Xét một hệ thống bán hàng trực tuyến giả định có khách hàng, đơn hàng, sản phẩm, dòng hàng và lịch sử thử thanh toán. **Tất cả tên, mã, số tiền và thời gian dưới đây là dữ liệu minh họa**, không phải dữ liệu của một doanh nghiệp thực.

### 2.1. Bản đồ quan hệ

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    ORDERS ||--o{ PAYMENT_ATTEMPTS : has

    CUSTOMERS {
        text customer_id PK
        text customer_name
        text city
    }
    ORDERS {
        text order_id PK
        text customer_id FK
        timestamptz placed_at
        text status
        numeric order_amount_vnd
    }
    ORDER_ITEMS {
        text order_item_id PK
        text order_id FK
        text product_id FK
        int quantity
        numeric unit_price_vnd
    }
    PRODUCTS {
        text product_id PK
        text product_name
        numeric current_list_price_vnd
    }
    PAYMENT_ATTEMPTS {
        text payment_attempt_id PK
        text order_id FK
        timestamptz attempted_at
        text status
        numeric amount_vnd
    }
```

**Cách đọc:** `CUSTOMERS ||--o{ ORDERS` nghĩa là một khách hàng có thể có 0 hoặc nhiều đơn, còn mỗi đơn thuộc đúng một khách hàng trong mô hình minh họa. Tương tự, một đơn có thể có nhiều dòng hàng và nhiều lần thử thanh toán. `order_items` giữ **giá bán tại thời điểm đặt**; `products.current_list_price_vnd` là **giá danh mục hiện tại**, không thay thế giá giao dịch đã phát sinh.

### 2.2. Các bảng nguồn và grain của chúng

**`customers` — một dòng/khách hàng**

| customer_id | customer_name | city |
|---|---|---|
| C01 | An | Hà Nội |
| C02 | Bình | TP.HCM |
| C03 | Chi | Đà Nẵng |
| C04 | Dũng | Hà Nội |

**`orders` — một dòng/đơn hàng**

| order_id | customer_id | placed_at (UTC+07) | status | order_amount_vnd |
|---|---|---|---|---:|
| O101 | C01 | 01/11/2026 09:00 | paid | 250.000 |
| O102 | C01 | 02/11/2026 10:00 | cancelled | 200.000 |
| O103 | C02 | 02/11/2026 14:00 | paid | 150.000 |
| O104 | C03 | 03/11/2026 08:00 | paid | 120.000 |

`order_amount_vnd` là **giá trị đơn được lưu khi đặt**, kể cả đơn về sau bị hủy. Để ví dụ dễ tính, giả định giá trị này **bằng tổng `quantity × unit_price_vnd` của các dòng hàng**, không có thuế, phí, giảm giá hay hoàn tiền. Đơn `cancelled` **không** được tính vào tổng giá trị đơn `paid` trong bài. “Giá trị đơn paid” ở đây là một phép đo minh họa, **không mặc nhiên là doanh thu kế toán**.

**`products` — một dòng/sản phẩm trong danh mục hiện tại**

| product_id | product_name | current_list_price_vnd |
|---|---|---:|
| P10 | Sản phẩm A | 110.000 |
| P20 | Sản phẩm B | 50.000 |
| P30 | Sản phẩm C | 200.000 |

**`order_items` — một dòng/một dòng hàng thuộc đơn**

| order_item_id | order_id | product_id | quantity | unit_price_vnd | Thành tiền (VND) |
|---|---|---|---:|---:|---:|
| I001 | O101 | P10 | 2 | 100.000 | 200.000 |
| I002 | O101 | P20 | 1 | 50.000 | 50.000 |
| I003 | O102 | P30 | 1 | 200.000 | 200.000 |
| I004 | O103 | P20 | 3 | 50.000 | 150.000 |
| I005 | O104 | P10 | 1 | 120.000 | 120.000 |

`O101` có **hai dòng hàng**, nhưng vẫn là **một đơn**. Đơn `O103` mua ba đơn vị P20 được lưu thành **một dòng hàng với `quantity = 3`**. Vì vậy “số dòng hàng” khác “số đơn” và cũng khác “số đơn vị sản phẩm”. Giá P10 trong hai đơn (`100.000` và `120.000`) khác giá danh mục hiện tại (`110.000`); phép tính lịch sử phải dùng **giá đã ghi trên dòng đơn**.

**`payment_attempts` — một dòng/lần thử thanh toán**

| payment_attempt_id | order_id | status | amount_vnd |
|---|---|---|---:|
| PAY01 | O101 | succeeded | 250.000 |
| PAY02 | O103 | failed | 150.000 |
| PAY03 | O103 | succeeded | 150.000 |
| PAY04 | O104 | succeeded | 120.000 |

`O103` có **hai lần thử thanh toán**: một thất bại và một thành công. Như vậy không thể lấy `COUNT(*)` từ `payment_attempts` làm số **đơn được thanh toán**, hoặc lấy tổng số tiền của mọi lần thử làm số tiền thực thu.

### 2.3. Các phép đối soát được kỳ vọng từ bộ dữ liệu

| Đại lượng | Giá trị | Giải thích |
|---|---:|---|
| Tổng khách hàng | 4 | C01–C04. |
| Tổng đơn đã tạo | 4 | O101–O104, gồm một đơn hủy. |
| Đơn có `status = 'paid'` | 3 | O101, O103, O104. |
| Dòng hàng của đơn `paid` | 4 | I001, I002, I004, I005. |
| Số đơn vị sản phẩm trên đơn `paid` | 7 | `2 + 1 + 3 + 1`. |
| Giá trị dòng hàng của đơn `paid` | 520.000 VND | `200.000 + 50.000 + 150.000 + 120.000`. |
| Khách hàng có ít nhất một đơn `paid` | 3 | C01, C02, C03. |
| Khách hàng chưa có đơn | 1 | C04. |
| Lần thử thanh toán của ba đơn `paid` | 4 | Một đơn có hai lần thử. |

Đây là **mốc kiểm tra** cho các truy vấn tiếp theo. Nếu một phép JOIN trả về năm “đơn paid” hoặc tổng giá trị đơn paid là 770.000 VND, cần xem lại grain trước khi diễn giải kinh doanh.

## 3. Đọc truy vấn và phát biểu grain của kết quả

Các ví dụ SQL dưới đây dùng cú pháp **PostgreSQL** và giả định bảng/khóa theo lược đồ ở mục 2, với dữ liệu đã đúng ràng buộc nêu trong bài. Khi đọc một câu SQL, hãy bắt đầu từ grain của bảng trong `FROM`, sau đó lần theo `JOIN`, `WHERE`, `GROUP BY`, hàm cửa sổ và phép loại trùng.

### 3.1. Chỉ chọn cột: vẫn một dòng/khách hàng

```sql
SELECT customer_id, customer_name, city
FROM customers
ORDER BY customer_id;
```

**Grain kết quả:** Một dòng/`customer_id`. Có **4 dòng**, trong đó C04 dù không có đơn vẫn xuất hiện. Việc chọn ba cột không làm thay đổi grain nguồn.

Nếu viết `SELECT city FROM customers`, kết quả vẫn có **bốn dòng khách hàng** (thành phố Hà Nội lặp lại), dù chỉ thấy một cột. Chỉ khi thêm `DISTINCT city` thì kết quả mới có **một dòng/giá trị thành phố phân biệt**. Grain không được suy ra chỉ từ những cột hiển thị mà bỏ qua phép biến đổi.

### 3.2. Nối nhiều-một: vẫn một dòng/đơn

```sql
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.status,
    o.order_amount_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

**Grain kết quả:** Một dòng/đơn (`order_id`), dự kiến **4 dòng**. Lý do: mỗi đơn có một `customer_id`, và bảng khách hàng có **tối đa một dòng** cho khóa đó. Khách hàng C01 xuất hiện hai lần vì họ có hai đơn; không có nghĩa bản ghi khách hàng bị trùng trong bảng `customers`.

Nếu có đơn không liên kết được với `customers`, `INNER JOIN` này sẽ **loại đơn đó**. Vì vậy số dòng bằng 4 trong ví dụ chỉ khi tất cả khóa đều khớp; trong dữ liệu thật phải kiểm tra tính đầy đủ của liên kết trước khi tin vào số lượng.

### 3.3. Nối một-nhiều: grain đổi thành một dòng/dòng hàng

```sql
SELECT
    o.order_id,
    o.status,
    o.order_amount_vnd,
    oi.order_item_id,
    oi.product_id,
    oi.quantity,
    oi.quantity * oi.unit_price_vnd AS line_amount_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid'
ORDER BY o.order_id, oi.order_item_id;
```

**Grain kết quả:** Một dòng/**dòng hàng của một đơn paid**. Kết quả minh họa:

| order_id | order_amount_vnd | order_item_id | line_amount_vnd |
|---|---:|---|---:|
| O101 | 250.000 | I001 | 200.000 |
| O101 | 250.000 | I002 | 50.000 |
| O103 | 150.000 | I004 | 150.000 |
| O104 | 120.000 | I005 | 120.000 |

Có **4 dòng** nhưng chỉ **3 đơn**. Giá trị cấp đơn `250.000` của O101 được **lặp lại hai dòng** vì O101 có hai dòng hàng. Đây là hiện tượng bình thường của `JOIN`; sai lầm xuất hiện khi đem cột cấp đơn lặp lại đi cộng như thể mỗi dòng là một đơn riêng.

### 3.4. `COUNT(*)`, `COUNT(DISTINCT ...)` và `SUM(...)` đang đếm cái gì?

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS paid_orders,
    SUM(o.order_amount_vnd) AS incorrect_order_amount_sum,
    SUM(oi.quantity * oi.unit_price_vnd) AS paid_line_amount_sum
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'paid';
```

| Cột kết quả | Giá trị | Cách hiểu |
|---|---:|---|
| `joined_rows` | 4 | Bốn **dòng hàng** của các đơn paid. |
| `paid_orders` | 3 | Ba **đơn duy nhất**. |
| `incorrect_order_amount_sum` | **770.000** | Sai: `250.000` của O101 bị cộng hai lần. |
| `paid_line_amount_sum` | **520.000** | Đúng theo giả định: mỗi dòng hàng được cộng một lần. |

Phép tính sai là `250.000 × 2 + 150.000 + 120.000 = 770.000`. Phép tính đúng là `200.000 + 50.000 + 150.000 + 120.000 = 520.000`.

**Không sửa bằng `SUM(DISTINCT o.order_amount_vnd)`**: nếu hai đơn khác nhau cùng có giá trị 150.000, `SUM(DISTINCT ...)` sẽ chỉ cộng 150.000 một lần. `DISTINCT` trên **giá trị tiền** không tương đương với khử trùng theo **định danh đơn**.

## 4. Chủ động đặt grain kết quả bằng `GROUP BY`

### 4.1. Một dòng/một đơn: tổng hợp dòng hàng trước khi nối

Nếu muốn đối soát giá trị từng đơn, có thể tổng hợp `order_items` về **một dòng/`order_id`** trước:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity) AS units,
        SUM(quantity * unit_price_vnd) AS item_amount_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.status,
    o.order_amount_vnd,
    it.line_count,
    it.units,
    it.item_amount_vnd
FROM orders AS o
LEFT JOIN item_totals AS it
    ON it.order_id = o.order_id
ORDER BY o.order_id;
```

**Grain của CTE `item_totals`:** Một dòng/đơn có ít nhất một dòng hàng. **Grain của kết quả cuối:** Một dòng/đơn trong `orders` (kể cả đơn không có dòng hàng, khi đó các cột `it.*` là `NULL`). Với bộ dữ liệu minh họa, kết quả có **4 dòng**, mỗi `item_amount_vnd` trùng với `order_amount_vnd` của đơn tương ứng.

Nếu trong hệ thống thực có đơn thiếu dòng hàng do đồng bộ chậm, **không tự coi NULL bằng 0** rồi tuyên bố giá trị đơn bằng 0; cần điều tra mức độ đầy đủ. Khi có thuế, phí, giảm giá, hoàn tiền hoặc quy tắc làm tròn, phải bổ sung các thành phần đó vào công thức đối soát trước khi kết luận dữ liệu sai.

### 4.2. Một dòng/khách hàng: tính số đơn paid và giá trị đơn paid

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.order_amount_vnd), 0) AS paid_order_amount_vnd
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Grain kết quả:** Một dòng/khách hàng. Trong ví dụ:

| customer_id | paid_order_count | paid_order_amount_vnd |
|---|---:|---:|
| C01 | 1 | 250.000 |
| C02 | 1 | 150.000 |
| C03 | 1 | 120.000 |
| C04 | 0 | 0 |

`COUNT(o.order_id)` chỉ đếm đơn **có khóa khác NULL** được nối thành công; C04 không có đơn nên bằng **0**. Nếu dùng `COUNT(*)`, `LEFT JOIN` vẫn tạo **một dòng có thông tin đơn NULL** cho C04, dẫn tới `COUNT(*) = 1`, **không phải số đơn**. `COALESCE(SUM(...), 0)` được dùng ở đây vì mục tiêu là tổng giá trị **đơn paid** của người chưa có đơn paid, bằng 0 theo định nghĩa đã thống nhất.

**Vị trí bộ lọc rất quan trọng:**

```sql
-- Giữ mọi khách hàng, kể cả khách hàng chưa có đơn paid.
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'

-- Nếu đặt WHERE o.status = 'paid' sau LEFT JOIN,
-- các khách hàng không có đơn paid sẽ bị loại khỏi kết quả.
```

Ở truy vấn chính, `status = 'paid'` nằm trong điều kiện `ON` để vẫn giữ C04. Nếu di chuyển điều kiện này xuống `WHERE`, điều kiện đó loại các dòng phía phải là NULL, làm mất khách hàng không có đơn paid.

### 4.3. Một dòng/ngày đặt hàng theo múi giờ Việt Nam

```sql
SELECT
    (placed_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS order_date_vn,
    COUNT(*) AS paid_order_count,
    SUM(order_amount_vnd) AS paid_order_amount_vnd
FROM orders
WHERE status = 'paid'
  AND placed_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND placed_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
GROUP BY 1
ORDER BY 1;
```

**Grain kết quả:** Một dòng/**ngày đặt hàng theo giờ Việt Nam**, chỉ xét đơn `paid` đặt trong tháng 11/2026:

| order_date_vn | paid_order_count | paid_order_amount_vnd |
|---|---:|---:|
| 2026-11-01 | 1 | 250.000 |
| 2026-11-02 | 1 | 150.000 |
| 2026-11-03 | 1 | 120.000 |

Với dữ liệu này tổng ba ngày là **3 đơn** và **520.000 VND**. Phép `GROUP BY` thay đổi grain từ **một dòng/đơn** sang **một dòng/ngày**. Nếu thêm `c.city` vào `SELECT` và `GROUP BY` sau khi JOIN bảng khách hàng, grain sẽ thành **một dòng/ngày × thành phố**, không còn thuần “một dòng/ngày”.

`placed_at` là **ngày tạo đơn**, không nhất thiết là **ngày đơn hoàn tất hoặc ngày thanh toán thành công**. Với KPI doanh thu thực nhận theo ngày, phải xác nhận mốc nghiệp vụ và dữ liệu thanh toán/hoàn tiền phù hợp. Việc lấy ngày sau `AT TIME ZONE 'Asia/Ho_Chi_Minh'` giúp tránh nhóm sai ngày nếu nguồn lưu thời điểm UTC.

### 4.4. `GROUP BY` và hàm cửa sổ giữ grain khác nhau

Đối chiếu hai truy vấn:

```sql
-- Một dòng/khách hàng: số đơn paid được tổng hợp.
SELECT customer_id, COUNT(*) AS paid_orders
FROM orders
WHERE status = 'paid'
GROUP BY customer_id;

-- Vẫn một dòng/đơn paid: thêm số đơn paid của khách hàng.
SELECT
    order_id,
    customer_id,
    COUNT(*) OVER (PARTITION BY customer_id) AS paid_orders_of_customer
FROM orders
WHERE status = 'paid';
```

Truy vấn thứ nhất có grain **một dòng/khách hàng có đơn paid**. Truy vấn thứ hai vẫn có grain **một dòng/đơn paid** vì hàm cửa sổ `COUNT() OVER (...)` tính giá trị cho mỗi dòng mà **không gộp các dòng**. Đây là điểm dễ nhầm khi đọc SQL phân tích.

## 5. JOIN hai bảng đều một-nhiều: nguy cơ nhân dòng hai lần

Với O103, bảng `order_items` có **1 dòng**, còn `payment_attempts` có **2 lần thử**. Nếu nối cả hai bảng vào `orders` mà chưa đưa về cùng grain, phép JOIN tạo **2 dòng cho O103**. Với các đơn paid:

| order_id | Số dòng hàng | Số lần thử thanh toán | Dòng tạo ra khi nối cả hai |
|---|---:|---:|---:|
| O101 | 2 | 1 | 2 |
| O103 | 1 | 2 | 2 |
| O104 | 1 | 1 | 1 |
| **Tổng** | **4** | **4** | **5** |

Ví dụ truy vấn nguy hiểm:

```sql
SELECT
    COUNT(*) AS rows_after_join,
    SUM(oi.quantity * oi.unit_price_vnd) AS incorrect_line_amount_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN payment_attempts AS p ON p.order_id = o.order_id
WHERE o.status = 'paid';
```

**Grain kết quả trước khi tổng hợp cuối:** Một dòng/**cặp (dòng hàng, lần thử thanh toán) thuộc cùng đơn**. Vì O103 có hai lần thử, thành tiền 150.000 của I004 bị cộng hai lần. Trong bộ dữ liệu này, kết quả là **5 dòng trung gian** và tổng sai **670.000 VND** (`520.000 + 150.000`). Truy vấn cuối không có `GROUP BY` nên trả về **một dòng tổng hợp**, nhưng tổng này vẫn sai vì đầu vào đã nhân bản.

### 5.1. Cách đúng: tổng hợp từng bảng về grain một dòng/đơn

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS item_amount_vnd
    FROM order_items
    GROUP BY order_id
), payment_summary AS (
    SELECT
        order_id,
        COUNT(*) AS attempt_count,
        COUNT(*) FILTER (WHERE status = 'succeeded') AS success_count
    FROM payment_attempts
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount_vnd,
    it.item_amount_vnd,
    COALESCE(ps.attempt_count, 0) AS attempt_count,
    COALESCE(ps.success_count, 0) AS success_count
FROM orders AS o
LEFT JOIN item_totals AS it ON it.order_id = o.order_id
LEFT JOIN payment_summary AS ps ON ps.order_id = o.order_id
WHERE o.status = 'paid'
ORDER BY o.order_id;
```

**Grain của `item_totals`:** Một dòng/đơn có dòng hàng. **Grain của `payment_summary`:** Một dòng/đơn có lịch sử thanh toán. **Grain kết quả cuối:** Một dòng/đơn paid, dự kiến **3 dòng**. O103 có `attempt_count = 2`, `success_count = 1` mà không làm nhân đôi thành tiền hàng.

Lưu ý `success_count` **không tự nói lên tổng tiền thực thu**: trong nghiệp vụ thật có thể có thanh toán từng phần, hoàn tiền hoặc các lần thu khác nhau. Muốn tính dòng tiền cần định nghĩa giao dịch thanh toán hợp lệ và chính sách kế toán riêng. Bài này dùng bảng thanh toán để minh họa **cardinality và grain**.

### 5.2. Khi chỉ cần biết có bản ghi liên quan: dùng `EXISTS`

```sql
SELECT
    o.order_id,
    CASE WHEN EXISTS (
        SELECT 1
        FROM payment_attempts AS p
        WHERE p.order_id = o.order_id
          AND p.status = 'succeeded'
    ) THEN TRUE ELSE FALSE END AS has_successful_attempt
FROM orders AS o
ORDER BY o.order_id;
```

**Grain kết quả:** Một dòng/đơn, vì truy vấn không nối trực tiếp các lần thử thành nhiều dòng. `EXISTS` phù hợp với câu hỏi **“có ít nhất một lần thử thành công không?”**. Nó không thay cho phân tích số lần thử, số tiền hoặc tình trạng hoàn tiền; những câu hỏi đó cần định nghĩa grain và cách tổng hợp riêng.

## 6. Cách đọc một truy vấn SQL theo grain từng bước

Khi nhận một câu SQL lạ, hãy đọc theo trình tự sau thay vì đoán từ tên chỉ số:

1. **`FROM`:** Bảng gốc có grain gì? Một khách, một đơn, một dòng hàng hay một sự kiện?
2. **`JOIN`:** Khóa nào đang nối? Phía được nối là **1 dòng/khóa** hay **nhiều dòng/khóa**? `INNER JOIN` có làm mất dòng không khớp? `LEFT JOIN` có giữ dòng gốc nhưng làm tăng số dòng không?
3. **`WHERE`:** Tập dòng nào còn lại? Đang lọc **trạng thái đơn**, **ngày đặt**, **ngày hoàn tất** hay **ngày nhập kho**? Điều kiện trên phía phải của `LEFT JOIN` có làm mất dòng NULL không?
4. **`GROUP BY`:** Một dòng kết quả sẽ là **một tổ hợp giá trị nhóm** nào? Thêm một chiều vào nhóm có làm hạ grain không?
5. **`SELECT` và hàm:** `COUNT(*)` đếm dòng hiện tại; `COUNT(col)` đếm giá trị không NULL; `COUNT(DISTINCT key)` đếm khóa phân biệt; `SUM()` cộng trên **tất cả dòng sau JOIN và lọc**.
6. **`DISTINCT`:** Nó khử các dòng có **toàn bộ cột SELECT giống nhau**, không bảo đảm đã khôi phục đúng grain nghiệp vụ hoặc loại được nhân đôi các khoản tiền.
7. **Hàm cửa sổ:** `SUM(...) OVER (...)`, `COUNT(...) OVER (...)`, `ROW_NUMBER() OVER (...)` thường **giữ số dòng đầu vào**; `ROW_NUMBER()` chỉ tạo số thứ tự, trừ khi truy vấn ngoài lọc còn một dòng theo quy tắc rõ ràng.
8. **`ORDER BY` và `LIMIT`:** Chỉ sắp xếp hoặc cắt số dòng hiển thị; **không sửa grain**. Kết quả `LIMIT 10` không chứng minh khóa duy nhất trong cả bảng.

### 6.1. Quy tắc ghi grain vào tài liệu phân tích

Mỗi bước biến đổi nên ghi một câu ngắn:

```text
Nguồn: orders
Grain nguồn: một dòng/order_id (trạng thái đơn hiện tại)
JOIN: customers theo customer_id, kỳ vọng N:1
Lọc: status = 'paid'; placed_at thuộc tháng 11/2026 theo giờ Việt Nam
Grain trung gian: một dòng/đơn paid đủ điều kiện
Nhóm: GROUP BY order_date_vn
Grain đầu ra: một dòng/ngày đặt đơn paid (Asia/Ho_Chi_Minh)
Chỉ số: COUNT(*) = số đơn paid; SUM(order_amount_vnd) = tổng giá trị đơn paid
Giới hạn: không tự suy ra doanh thu ròng hoặc ngày tiền về
```

Việc ghi rõ grain đặc biệt hữu ích khi chuyển dữ liệu từ SQL sang Python/R. Nếu một bảng ở grain **dòng hàng** bị đưa vào mô hình như **mỗi dòng là một đơn độc lập**, cỡ mẫu và thống kê có thể bị bóp méo; một khách hàng có nhiều đơn cũng không tự động là nhiều khách hàng độc lập trong phân tích thử nghiệm.

## 7. Kiểm tra grain và khả năng liên kết trên dữ liệu thật

Các kiểm tra dưới đây không thay cho hiểu biết nghiệp vụ, nhưng giúp phát hiện khi grain **thực tế** khác grain **kỳ vọng**. Mỗi kết quả kiểm tra phải được giải thích cùng phạm vi lọc và thời điểm trích xuất.

### 7.1. Đo tính duy nhất của khóa

```sql
SELECT
    COUNT(*) AS total_order_rows,
    COUNT(order_id) AS rows_with_order_id,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) FILTER (WHERE order_id IS NULL) AS null_order_id_rows
FROM orders;

SELECT order_id, COUNT(*) AS row_count
FROM orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC, order_id;
```

**Kỳ vọng với bộ dữ liệu giả định:** `total_order_rows = 4`, `rows_with_order_id = 4`, `distinct_order_ids = 4`, `null_order_id_rows = 0`; truy vấn thứ hai **không trả dòng nào**. Nếu có `order_id` trùng trong dữ liệu thật, có thể do sự kiện cập nhật trạng thái được lưu thành nhiều phiên bản: khi đó grain thật có thể là **một dòng/đơn/phiên bản trạng thái**, không phải một dòng/đơn. Phải xác định quy tắc chọn bản ghi hiện tại hoặc thời điểm hiệu lực trước khi tổng hợp.

### 7.2. Kiểm tra dòng hàng không tìm thấy đơn cha

```sql
SELECT oi.order_item_id, oi.order_id
FROM order_items AS oi
LEFT JOIN orders AS o ON o.order_id = oi.order_id
WHERE o.order_id IS NULL;
```

**Kỳ vọng:** Không có dòng nào. Nếu xuất hiện dòng hàng không khớp, cần kiểm tra khóa NULL, phạm vi bảng, thời điểm nạp dữ liệu hoặc lỗi liên kết. Không tùy tiện loại những dòng này khỏi tổng nếu có thể khiến doanh số bị thiếu.

### 7.3. Xem JOIN làm thay đổi số dòng ra sao

```sql
SELECT
    o.order_id,
    COUNT(*) AS rows_after_item_join,
    COUNT(DISTINCT oi.order_item_id) AS distinct_items
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

**Kỳ vọng:** O101 có `rows_after_item_join = 2`; O102, O103, O104 đều bằng 1. Nếu nối thêm `payment_attempts`, cần chạy lại kiểm tra vì số dòng có thể tăng lần nữa. **Số hàng tăng không nhất thiết là lỗi JOIN:** nó phản ánh quan hệ một-nhiều; lỗi nằm ở việc tiếp tục dùng số dòng đó như số đơn.

### 7.4. Đối soát giá trị cấp đơn với các dòng hàng

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS item_amount_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount_vnd,
    it.item_amount_vnd
FROM orders AS o
LEFT JOIN item_totals AS it ON it.order_id = o.order_id
WHERE o.order_amount_vnd IS DISTINCT FROM it.item_amount_vnd;
```

Trong **mô hình minh họa không có phí, thuế, giảm giá hay hoàn tiền**, truy vấn kỳ vọng **không trả dòng nào**. `IS DISTINCT FROM` xử lý so sánh NULL rõ ràng hơn `<>`. Trong hệ thống bán hàng thật, chênh lệch có thể là **nghiệp vụ hợp lệ** do phí, chiết khấu hoặc trả hàng; chỉ kết luận lỗi sau khi biết đầy đủ công thức tính giá trị đơn. Nếu `item_amount_vnd` là NULL do chưa nạp dòng hàng, cần điều tra độ đầy đủ thay vì tự gán 0.

## 8. Các tình huống dễ làm hiểu sai ý nghĩa một dòng

| Tình huống | Grain dễ bị hiểu nhầm | Cách xác nhận hoặc sửa |
|---|---|---|
| Một đơn có nhiều sản phẩm | Đếm dòng hàng như đếm đơn | Kiểm tra `order_item_id` và `order_id`; đếm đơn ở grain đơn. |
| Một sản phẩm xuất hiện ở nhiều dòng hoặc cùng đơn nhiều lần | Coi một dòng/sản phẩm duy nhất | Phân biệt mã sản phẩm với mã dòng hàng; xác nhận quy tắc gộp dòng. |
| Một đơn có nhiều lần thanh toán | Đếm lần thử như đơn paid, cộng cả lần thất bại | Tổng hợp hoặc chọn trạng thái theo khóa đơn và định nghĩa dòng tiền. |
| Khách có nhiều đơn | Đếm dòng đơn như số khách | Dùng `COUNT(DISTINCT customer_id)` trên tập phù hợp hoặc tổng hợp về grain khách. |
| `LEFT JOIN` rồi `COUNT(*)` | Coi dòng NULL phía phải là một đơn | Đếm khóa không NULL của thực thể cần đo. |
| Hai đơn có giá trị bằng nhau | `SUM(DISTINCT amount)` loại một khoản hợp lệ | Giữ duy nhất theo `order_id`, sau đó cộng tiền. |
| Bảng trạng thái đơn lưu lịch sử | `order_id` xuất hiện nhiều lần nhưng tưởng đơn bị trùng | Xác nhận grain `order_id × version/effective_time`; chọn trạng thái as-of theo quy tắc. |
| Bảng sản phẩm chỉ có giá hiện tại | Tính lại doanh thu quá khứ bằng giá danh mục | Dùng giá tại dòng đơn và quy tắc giảm giá/thuế tại thời điểm giao dịch. |
| Phân tích doanh thu theo ngày | Nhầm ngày đặt, thanh toán và hoàn tất | Ghi rõ mốc nghiệp vụ, múi giờ và mức độ hoàn thiện dữ liệu. |
| Nhóm theo `day, city, channel` | Gọi kết quả là “một dòng/ngày” | Grain đúng là một dòng/**ngày × thành phố × kênh**. |
| Dùng `ROW_NUMBER()` | Nghĩ hàm cửa sổ tự xóa bản ghi trùng | Chỉ giữ một bản ghi nếu lọc `row_number = 1` sau khi có quy tắc chọn. |

Trong bảng fact lịch sử, grain còn có thể là **một lần thay đổi trạng thái** hoặc **một snapshot của đơn ở cuối ngày**. Khi đó “mỗi dòng đại diện một đơn” là mô tả thiếu; cần nói rõ **một đơn tại thời điểm nào**. Để đo giá trị cuối cùng, trạng thái “mới nhất” cũng phải được định nghĩa theo mốc quan sát, vì báo cáo chạy lại sau khi hoàn tiền có thể cho số khác.

## 9. Từ tập kết quả SQL sang kế hoạch Data Analytics

Trước khi chuyển tập kết quả sang notebook Python/R hoặc dashboard, hãy gắn nhãn grain cùng các thông tin giúp tái lập:

| Nội dung phải bàn giao | Ví dụ |
|---|---|
| **Câu hỏi phân tích** | Trong tháng 11/2026, có bao nhiêu đơn `paid` và tổng giá trị đơn `paid` bao nhiêu? |
| **Đơn vị kết quả** | Một dòng/ngày đặt hàng theo giờ Việt Nam. |
| **Nguồn** | `orders`, có thể đối soát bằng `order_items`. |
| **Khóa và JOIN** | `orders.order_id` duy nhất; `order_items` nhiều dòng/đơn, cần tổng hợp trước. |
| **Điều kiện lọc** | `status = 'paid'`, `placed_at` trong khoảng nửa mở tháng 11 theo `Asia/Ho_Chi_Minh`. |
| **Phép đo** | `COUNT(*)` trên bảng một dòng/đơn paid; `SUM(order_amount_vnd)` trên cùng grain. |
| **Đối soát** | 3 đơn, 520.000 VND trong bộ dữ liệu học tập. |
| **Giới hạn** | Chưa xét hoàn tiền, phí, thuế và thời điểm tiền về; không thay cho doanh thu ròng. |

Nếu bài toán kế tiếp là **phân khúc khách hàng**, nên xây bảng một dòng/khách hàng trong kỳ với số đơn, tổng giá trị và các thuộc tính được định nghĩa tại mốc phù hợp. Nếu bài toán là **A/B test phân nhóm theo khách hàng**, một khách có nhiều đơn là **nhiều giao dịch nhưng thường chỉ một đơn vị được phân ngẫu nhiên**; cần xử lý cấu trúc lặp khi ước lượng độ bất định. Nếu bài toán là **dự báo tổng số đơn theo ngày**, bảng một dòng/ngày có thể phù hợp, nhưng phải giữ ngày không có đơn (điền 0 khi hợp lệ), quy tắc kỳ và độ trễ cập nhật.

Đó là lý do câu hỏi **“mỗi dòng kết quả SQL đại diện cho điều gì?”** quan trọng trước cả việc chọn biểu đồ, phép kiểm định hay mô hình dự báo.

## 10. Bài tập tự luyện

### Bài 1 — Gọi đúng grain

Với các bảng mẫu ở mục 2, hãy xác định grain của bốn truy vấn sau:

```sql
-- A
SELECT order_id, status FROM orders;

-- B
SELECT order_id, product_id, quantity FROM order_items;

-- C
SELECT customer_id, COUNT(*) FROM orders GROUP BY customer_id;

-- D
SELECT status, COUNT(*) FROM orders GROUP BY status;
```

Ở truy vấn C, khách hàng C04 có xuất hiện không? Vì sao?

### Bài 2 — Số đếm và tổng giá trị sau JOIN

Xét những đơn có `status = 'paid'`. Khi `JOIN orders` với `order_items`, hãy tính: (a) số dòng kết quả; (b) số đơn duy nhất; (c) tổng `order_amount_vnd` **nếu cộng trực tiếp trên kết quả JOIN**; (d) tổng giá trị dòng hàng đúng theo `SUM(quantity * unit_price_vnd)`.

### Bài 3 — Khách hàng không có đơn paid

Tại sao phép `LEFT JOIN` từ `customers` sang `orders` với điều kiện `status = 'paid'` trong `ON` vẫn giữ C04? Nếu dùng `COUNT(*)` thay cho `COUNT(o.order_id)`, C04 nhận số đếm nào? Nếu chuyển điều kiện `status = 'paid'` xuống `WHERE`, C04 còn xuất hiện không?

### Bài 4 — Hai quan hệ một-nhiều

Với ba đơn paid, khi nối đồng thời `order_items` và **mọi** dòng `payment_attempts` theo `order_id`, truy vấn tạo ra mấy dòng trước `GROUP BY`? Vì sao cộng `quantity × unit_price_vnd` khi ấy ra kết quả sai? Nêu hai cách lấy thông tin thanh toán mà vẫn giữ grain một dòng/đơn.

### Bài 5 — Bảng tổng hợp không đủ chi tiết

Bạn chỉ được cung cấp bảng `daily_sales(order_date_vn, paid_order_count, paid_order_amount_vnd)` với một dòng/ngày. Người quản lý yêu cầu tính tỷ lệ khách quay lại mua lần hai trong 30 ngày. Có đủ thông tin để thực hiện không? Cần bổ sung dữ liệu ở grain nào và khóa nào?

### Bài 6 — Định nghĩa giá trị tiền

Giá danh mục hiện tại của P10 là 110.000 VND, nhưng dòng I001 của O101 có giá 100.000 VND và I005 của O104 có giá 120.000 VND. Nếu dùng bảng `products` để nhân giá hiện tại với `quantity` khi tính giá trị đơn paid, kết quả sai như thế nào? Vì sao phải dùng giá ở `order_items`?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** A: một dòng/đơn (4 dòng). B: một dòng/dòng hàng (5 dòng), không phải một dòng/cặp `(order_id, product_id)` nếu một sản phẩm có thể có nhiều dòng trong cùng đơn. C: một dòng/khách hàng **có ít nhất một đơn** (C01, C02, C03; C04 không xuất hiện vì `FROM orders`). D: một dòng/trạng thái đơn xuất hiện trong bảng (`paid`, `cancelled`).

**Bài 2.** (a) 4 dòng hàng paid; (b) 3 đơn paid; (c) **770.000 VND**, sai vì O101 bị tính hai lần; (d) **520.000 VND**, đúng theo giả định giá dòng hàng.

**Bài 3.** `LEFT JOIN` giữ dòng bên trái là C04 kể cả không có đơn paid, cột đơn nhận NULL. `COUNT(*)` cho C04 là **1** vì đếm dòng kết quả; `COUNT(o.order_id)` là **0** vì không có khóa đơn. Chuyển điều kiện trạng thái xuống `WHERE` làm C04 bị loại.

**Bài 4.** O101 có 2 × 1 = 2 dòng; O103 có 1 × 2 = 2; O104 có 1 × 1 = 1; tổng **5 dòng**. Thành tiền dòng I004 bị nhân hai, từ tổng đúng 520.000 thành **670.000 VND**. Có thể tổng hợp số lần thử về **một dòng/đơn** trước JOIN, hoặc dùng `EXISTS` nếu chỉ cần biết có lần thử thành công.

**Bài 5.** **Không đủ**: bảng theo ngày không có định danh khách và thứ tự giao dịch. Cần bảng ở grain **một dòng/đơn**, có `customer_id`, `order_id`, thời điểm mua và trạng thái hợp lệ, hoặc dữ liệu giao dịch chi tiết tương đương. Sau đó định nghĩa “lần hai” và cửa sổ 30 ngày, chỉ tính khách đủ thời gian theo dõi.

**Bài 6.** Dùng giá danh mục 110.000 cho cả hai dòng P10 khiến giá trị của I001 thành **220.000** thay vì 200.000 và I005 thành **110.000** thay vì 120.000; tổng giá trị đơn paid thành **530.000 VND** (sai, cao hơn 10.000). Giá danh mục là ảnh chụp hiện tại, còn `unit_price_vnd` ghi lại giá khi giao dịch xảy ra. Trong thực tế còn cần xét giảm giá, thuế, phí và hoàn tiền theo quy tắc doanh thu.

</details>

## Ghi nhớ

**Grain là lời giải thích cho ý nghĩa một dòng dữ liệu.** Một khách hàng có nhiều đơn, một đơn có nhiều dòng hàng và nhiều lần thử thanh toán; mỗi lần JOIN có thể thay đổi số dòng. `COUNT(*)`, `SUM()` và `GROUP BY` chỉ đúng về mặt nghiệp vụ khi được dùng trên **đúng grain**. Hãy đọc khóa và quan hệ trước, phát biểu grain sau mỗi phép JOIN hoặc tổng hợp, đối soát với số liệu có thể kiểm tra, rồi mới sử dụng kết quả SQL để phân tích, kiểm định, phân khúc hoặc dự báo.
