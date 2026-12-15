# Viết truy vấn đọc, nối bảng, tổng hợp và kiểm tra kết quả

Một cửa hàng trực tuyến cần báo cáo doanh thu theo khách hàng, tìm sản phẩm bán chạy, xem chi tiết đơn hàng và phát hiện đơn đã ghi nhận thanh toán nhưng số tiền chưa khớp với giá trị hàng. Dữ liệu nằm trong nhiều bảng: khách hàng, sản phẩm, đơn hàng, dòng đơn hàng và thanh toán. Một câu SELECT riêng lẻ không đủ giải quyết yêu cầu; người viết cần hiểu quan hệ giữa bảng, chọn đúng kiểu JOIN, tổng hợp đúng cấp dữ liệu và kiểm tra kết quả trước khi đưa vào báo cáo.

Bài thực hành này đưa người học qua một quy trình hoàn chỉnh: **đọc yêu cầu → hiểu schema → nạp dữ liệu mẫu → viết truy vấn → nối bảng → tổng hợp → kiểm tra sai lệch → giải thích kết quả**. Các truy vấn dùng cùng một bộ dữ liệu để có thể chạy lại và so sánh kết quả. Một số dữ liệu được cố ý tạo ra để minh họa lỗi thường gặp, như khách hàng chưa có đơn hàng, thành phố chưa được cung cấp, một đơn có nhiều lần thanh toán và một đơn có số tiền thanh toán chưa khớp.

Bài thuộc chương **Thực hành tổng hợp** của module **DATABASE_FUNDAMENTALS**. Ví dụ dùng PostgreSQL và mô hình quan hệ. Trọng tâm là khả năng viết truy vấn đọc, JOIN, GROUP BY, HAVING và xác minh kết quả theo quy tắc nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc schema và xác định khóa chính, khóa ngoại cùng quan hệ giữa các bảng.
2. Dùng SELECT, WHERE, ORDER BY, LIMIT và biểu thức tính toán để đọc dữ liệu.
3. Chọn INNER JOIN, LEFT JOIN và NOT EXISTS theo yêu cầu nghiệp vụ.
4. Tổng hợp dữ liệu bằng COUNT, SUM, AVG, GROUP BY và HAVING.
5. Nhận biết hiện tượng nhân bản hàng khi nối nhiều bảng con.
6. Tách tổng hợp theo từng cấp dữ liệu trước khi JOIN để tránh đếm hoặc cộng trùng.
7. Xử lý NULL và phân biệt không có bản ghi liên quan với một cột có giá trị NULL.
8. Viết truy vấn kiểm tra dữ liệu và đối soát kết quả.
9. Đọc kết quả, giải thích giả định và phát hiện số liệu không hợp lý.
10. Tổ chức truy vấn nhiều bước bằng CTE để dễ đọc và bảo trì.

## 2. Bối cảnh nghiệp vụ và quy tắc tính toán

Cửa hàng có các đối tượng chính:

- **Customer:** người mua hàng.
- **Product:** sản phẩm được bán.
- **Order:** đơn hàng do một khách hàng tạo.
- **Order item:** từng dòng sản phẩm trong một đơn hàng.
- **Payment:** lần thanh toán gắn với đơn hàng.

Quan hệ cơ bản:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    ORDERS ||--o{ PAYMENTS : receives
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text city
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
        text category
        numeric unit_price
    }
    PAYMENTS {
        bigint payment_id PK
        bigint order_id FK
        numeric amount
        text payment_status
    }
```

Một khách hàng có thể có nhiều đơn hàng. Một đơn hàng có nhiều dòng hàng và có thể có nhiều lần thanh toán. Một sản phẩm có thể xuất hiện trong nhiều dòng hàng.

### 2.1. Quy tắc nghiệp vụ dùng trong bài

Để kết quả có thể đối chiếu, thống nhất các quy tắc sau:

- Giá trị dòng hàng = quantity × unit_price được lưu trên dòng đơn hàng.
- Tổng giá trị hàng của đơn = tổng giá trị các dòng hàng.
- Chỉ đơn có trạng thái PAID hoặc SHIPPED được tính vào báo cáo doanh thu hàng đã xác nhận trong bài này.
- Chỉ payment có trạng thái SUCCEEDED được tính vào số tiền đã thu.
- Payment FAILED hoặc REFUNDED không được cộng vào số tiền đã thu.
- Một đơn có thể có nhiều payment; phải cộng các payment thành công trước khi so với tổng hàng.
- Phí giao hàng, thuế và chiết khấu không được mô hình hóa trong dataset này. Vì vậy tổng hàng là cơ sở so sánh thanh toán của ví dụ.
- Dữ liệu của đơn 1004 được cố ý tạo lệch 50.000 đồng để thực hành truy vấn đối soát.

Các quy tắc này là giả định của bài tập. Trong hệ thống thật, cần xác nhận cách ghi nhận doanh thu, hoàn tiền, thuế, phí và thanh toán một phần với bộ phận nghiệp vụ.

## 3. Chuẩn bị schema và dữ liệu mẫu

Chạy script trong một database học tập riêng. Schema có tên integrated_lab_007 để tách dữ liệu thực hành khỏi các bảng khác. Script tạo schema mới; nếu đã tồn tại, hãy dùng database lab mới hoặc chỉ xóa schema do chính bạn tạo sau khi xác minh không có dữ liệu cần giữ.

### 3.1. Tạo schema và các bảng

```sql
CREATE SCHEMA integrated_lab_007;

SET search_path TO integrated_lab_007, public;

CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    city TEXT,
    created_at DATE NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE payments (
    payment_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    paid_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    payment_status TEXT NOT NULL
        CHECK (payment_status IN ('SUCCEEDED', 'FAILED', 'REFUNDED'))
);
```

### 3.2. Nạp khách hàng và sản phẩm

```sql
INSERT INTO customers
    (customer_id, full_name, email, city, created_at)
VALUES
    (1, 'An Nguyen', 'an@example.com', 'Ho Chi Minh City', DATE '2025-10-01'),
    (2, 'Binh Tran', 'binh@example.com', 'Ha Noi', DATE '2025-10-05'),
    (3, 'Chi Le', 'chi@example.com', 'Da Nang', DATE '2025-11-12'),
    (4, 'Dung Pham', 'dung@example.com', NULL, DATE '2025-12-01'),
    (5, 'Em Vo', 'em@example.com', 'Can Tho', DATE '2025-12-15');

INSERT INTO products
    (product_id, product_name, category, unit_price, is_active)
VALUES
    (101, 'Keyboard', 'Accessories', 500000.00, TRUE),
    (102, 'Mouse', 'Accessories', 200000.00, TRUE),
    (103, 'Monitor', 'Display', 3500000.00, TRUE),
    (104, 'USB Hub', 'Accessories', 300000.00, TRUE),
    (105, 'Laptop Stand', 'Accessories', 450000.00, TRUE),
    (106, 'Old Webcam', 'Camera', 0.00, FALSE);
```

Khách hàng Dung chưa có thông tin city. Khách hàng Em chưa có đơn hàng. Sản phẩm Old Webcam chưa xuất hiện trong dòng đơn hàng. Đây là các trường hợp được dùng trong phần LEFT JOIN, IS NULL và NOT EXISTS.

### 3.3. Nạp đơn hàng và dòng hàng

```sql
INSERT INTO orders
    (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 1, TIMESTAMPTZ '2026-01-03 09:00:00+07', 'PAID'),
    (1002, 1, TIMESTAMPTZ '2026-01-04 10:30:00+07', 'SHIPPED'),
    (1003, 2, TIMESTAMPTZ '2026-01-05 14:00:00+07', 'CANCELLED'),
    (1004, 3, TIMESTAMPTZ '2026-01-06 11:15:00+07', 'PAID'),
    (1005, 4, TIMESTAMPTZ '2026-01-07 16:45:00+07', 'PENDING'),
    (1006, 2, TIMESTAMPTZ '2026-01-08 08:20:00+07', 'PAID');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 101, 1, 500000.00),
    (1001, 2, 102, 2, 200000.00),
    (1002, 1, 103, 1, 3500000.00),
    (1002, 2, 104, 1, 300000.00),
    (1003, 1, 102, 1, 200000.00),
    (1004, 1, 104, 2, 300000.00),
    (1004, 2, 105, 1, 450000.00),
    (1005, 1, 102, 1, 200000.00),
    (1006, 1, 101, 1, 500000.00);
```

### 3.4. Nạp các lần thanh toán

```sql
INSERT INTO payments
    (payment_id, order_id, paid_at, amount, payment_status)
VALUES
    (1, 1001, TIMESTAMPTZ '2026-01-03 09:05:00+07', 900000.00, 'SUCCEEDED'),
    (2, 1002, TIMESTAMPTZ '2026-01-04 10:35:00+07', 2000000.00, 'SUCCEEDED'),
    (3, 1002, TIMESTAMPTZ '2026-01-04 10:40:00+07', 1800000.00, 'SUCCEEDED'),
    (4, 1003, TIMESTAMPTZ '2026-01-05 14:10:00+07', 200000.00, 'REFUNDED'),
    (5, 1004, TIMESTAMPTZ '2026-01-06 11:20:00+07', 1000000.00, 'SUCCEEDED'),
    (6, 1005, TIMESTAMPTZ '2026-01-07 16:50:00+07', 200000.00, 'FAILED'),
    (7, 1006, TIMESTAMPTZ '2026-01-08 08:25:00+07', 500000.00, 'SUCCEEDED');
```

Đơn 1002 có hai lần thanh toán thành công. Đơn 1004 có tổng hàng 1.050.000 đồng nhưng chỉ có 1.000.000 đồng thanh toán thành công. Đơn 1005 có một payment thất bại. Các tình huống này giúp kiểm tra tổng hợp và đối soát.

### 3.5. Kiểm tra dữ liệu đã nạp

```sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM customers
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'orders', COUNT(*) FROM orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL
SELECT 'payments', COUNT(*) FROM payments;
```

Kết quả mong đợi:

| Bảng | Số hàng |
|---|---:|
| customers | 5 |
| products | 6 |
| orders | 6 |
| order_items | 9 |
| payments | 7 |

Nếu số hàng không khớp, hãy kiểm tra xem script có chạy một phần, chạy lặp hoặc dùng nhầm schema không. Không tiếp tục đối chiếu các truy vấn nếu dữ liệu đầu vào chưa đúng.

## 4. Đọc dữ liệu bằng SELECT, WHERE và ORDER BY

Trước khi JOIN, hãy kiểm tra từng bảng riêng để hiểu dữ liệu và xác nhận bộ lọc.

### 4.1. Đọc toàn bộ cột cần thiết

```sql
SELECT
    product_id,
    product_name,
    category,
    unit_price,
    is_active
FROM products
ORDER BY category, product_name;
```

Trong truy vấn ứng dụng, nên chọn cột cần dùng thay vì mặc định lấy tất cả cột. Điều này làm rõ kết quả và tránh truyền dữ liệu không cần thiết.

### 4.2. Lọc theo nhiều điều kiện

```sql
SELECT
    product_id,
    product_name,
    unit_price
FROM products
WHERE is_active = TRUE
  AND unit_price >= 300000
ORDER BY unit_price DESC, product_id;
```

Điều kiện WHERE lọc hàng trước khi trả kết quả. ORDER BY xác định thứ tự; nếu cần phân trang ổn định, nên thêm khóa duy nhất làm tiêu chí phụ.

### 4.3. Tạo biểu thức tính toán

```sql
SELECT
    order_id,
    line_no,
    product_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_total
FROM order_items
ORDER BY order_id, line_no;
```

line_total là giá trị được tính từ số lượng và đơn giá lưu trên dòng đơn hàng. Trong bài này, dùng đơn giá tại thời điểm đặt hàng để tránh thay đổi giá sản phẩm hiện tại làm sai lịch sử.

### 4.4. Giới hạn kết quả

```sql
SELECT product_id, product_name, unit_price
FROM products
WHERE is_active = TRUE
ORDER BY unit_price DESC, product_id
LIMIT 3;
```

LIMIT giới hạn số hàng trả về. Nếu dùng phân trang sâu, cần cân nhắc keyset pagination và index phù hợp; LIMIT không tự làm cho một truy vấn lọc hoặc sắp xếp tốn kém trở nên rẻ.

## 5. Nối bảng để xem chi tiết đơn hàng

JOIN kết hợp hàng từ nhiều bảng theo điều kiện liên hệ. Hãy xác định câu hỏi trước khi chọn kiểu JOIN.

### 5.1. INNER JOIN lấy đơn có dòng hàng

Yêu cầu: xem các dòng của đơn 1001 cùng tên khách hàng và tên sản phẩm.

```sql
SELECT
    o.order_id,
    o.ordered_at,
    c.full_name,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM orders o
JOIN customers c
    ON c.customer_id = o.customer_id
JOIN order_items oi
    ON oi.order_id = o.order_id
JOIN products p
    ON p.product_id = oi.product_id
WHERE o.order_id = 1001
ORDER BY oi.line_no;
```

Kết quả mong đợi:

| order_id | full_name | product_name | quantity | unit_price | line_total |
|---:|---|---|---:|---:|---:|
| 1001 | An Nguyen | Keyboard | 1 | 500.000 | 500.000 |
| 1001 | An Nguyen | Mouse | 2 | 200.000 | 400.000 |

INNER JOIN chỉ giữ hàng có cặp khớp ở cả hai phía. Đây là lựa chọn phù hợp khi báo cáo chỉ cần đơn có dòng hàng và khóa ngoại bảo đảm các tham chiếu tồn tại.

### 5.2. LEFT JOIN giữ cả khách hàng chưa có đơn

Yêu cầu: đếm số đơn của mọi khách hàng, kể cả người chưa từng mua.

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả mong đợi:

| customer_id | full_name | order_count |
|---:|---|---:|
| 1 | An Nguyen | 2 |
| 2 | Binh Tran | 2 |
| 3 | Chi Le | 1 |
| 4 | Dung Pham | 1 |
| 5 | Em Vo | 0 |

Điểm quan trọng: dùng COUNT(o.order_id), không dùng COUNT(*). Với khách hàng chưa có đơn, LEFT JOIN vẫn tạo một hàng kết quả có các cột của orders là NULL. COUNT(*) đếm hàng kết quả đó và trả 1; COUNT(o.order_id) bỏ qua NULL và trả 0.

### 5.3. Tìm khách hàng chưa từng đặt hàng

Có thể dùng LEFT JOIN rồi kiểm tra khóa bên phải là NULL:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

Hoặc dùng NOT EXISTS:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

Cả hai truy vấn đều trả về Em Vo. NOT EXISTS diễn đạt trực tiếp yêu cầu “không tồn tại đơn hàng” và thường dễ mở rộng khi điều kiện trở nên phức tạp.

### 5.4. Tìm sản phẩm chưa từng được bán

Nếu chỉ cần tìm sản phẩm không xuất hiện trong bất kỳ dòng đơn hàng nào:

```sql
SELECT
    p.product_id,
    p.product_name
FROM products p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

Kết quả mong đợi là Old Webcam. Nếu nghiệp vụ chỉ quan tâm sản phẩm chưa xuất hiện trong đơn không bị hủy, hãy nối thêm orders và lọc trạng thái trong subquery.

## 6. Tổng hợp bằng GROUP BY, COUNT và SUM

GROUP BY gom các hàng thành nhóm. Mỗi cột trong SELECT cần được nhóm hoặc tổng hợp bằng hàm như COUNT, SUM, AVG, MIN, MAX.

### 6.1. Đếm đơn theo trạng thái

```sql
SELECT
    status,
    COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;
```

Kết quả mong đợi:

| status | order_count |
|---|---:|
| CANCELLED | 1 |
| PAID | 3 |
| PENDING | 1 |
| SHIPPED | 1 |

### 6.2. Tính tổng giá trị từng đơn

```sql
SELECT
    o.order_id,
    o.status,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.status
ORDER BY o.order_id;
```

Kết quả mong đợi:

| order_id | status | item_total |
|---:|---|---:|
| 1001 | PAID | 900.000 |
| 1002 | SHIPPED | 3.800.000 |
| 1003 | CANCELLED | 200.000 |
| 1004 | PAID | 1.050.000 |
| 1005 | PENDING | 200.000 |
| 1006 | PAID | 500.000 |

### 6.3. Dùng HAVING để lọc nhóm

WHERE lọc hàng trước khi nhóm; HAVING lọc nhóm sau khi tổng hợp.

Ví dụ tìm khách hàng có ít nhất hai đơn:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(o.order_id) >= 2
ORDER BY order_count DESC, c.customer_id;
```

Kết quả là An Nguyen và Binh Tran, mỗi người có hai đơn.

Ví dụ tìm sản phẩm có tổng số lượng bán trong các đơn PAID/SHIPPED từ hai đơn vị trở lên:

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
HAVING SUM(oi.quantity) >= 2
ORDER BY units_sold DESC, p.product_id;
```

Kết quả mong đợi:

| product_name | units_sold |
|---|---:|
| USB Hub | 3 |
| Keyboard | 2 |
| Mouse | 2 |

Mouse ở đơn bị hủy và đơn đang chờ không được tính vì WHERE chỉ giữ PAID/SHIPPED.

### 6.4. Tính doanh thu theo khách hàng

Có thể tổng hợp giá trị dòng hàng theo đơn trước, sau đó nối với khách hàng:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(SUM(ot.item_total), 0) AS confirmed_sales
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status IN ('PAID', 'SHIPPED')
LEFT JOIN order_totals ot
    ON ot.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả mong đợi:

| customer_id | full_name | confirmed_sales |
|---:|---|---:|
| 1 | An Nguyen | 4.700.000 |
| 2 | Binh Tran | 500.000 |
| 3 | Chi Le | 1.050.000 |
| 4 | Dung Pham | 0 |
| 5 | Em Vo | 0 |

Điều kiện trạng thái được đặt trong ON để LEFT JOIN vẫn giữ khách hàng không có đơn PAID/SHIPPED. Nếu đặt điều kiện này trong WHERE, các khách hàng không có đơn phù hợp sẽ bị loại.

COALESCE ở đây thay tổng NULL của khách không có đơn được xác nhận bằng 0 cho mục đích báo cáo doanh thu. Đây là quy tắc nghiệp vụ cụ thể của báo cáo; không có nghĩa mọi NULL trong database đều nên chuyển thành 0.

### 6.5. Tổng hợp doanh số theo sản phẩm

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold,
    SUM(oi.quantity * oi.unit_price) AS gross_sales
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
ORDER BY gross_sales DESC;
```

Kết quả mong đợi:

| product_name | units_sold | gross_sales |
|---|---:|---:|
| Monitor | 1 | 3.500.000 |
| Keyboard | 2 | 1.000.000 |
| USB Hub | 3 | 900.000 |
| Laptop Stand | 1 | 450.000 |
| Mouse | 2 | 400.000 |

Thứ tự thực tế theo gross_sales giảm dần: Monitor, Keyboard, USB Hub, Laptop Stand, Mouse. Bảng trên minh họa số liệu; hãy dùng ORDER BY của truy vấn để xác định thứ tự chính xác khi chạy.

## 7. Lỗi JOIN làm nhân bản hàng và tổng tiền

Đây là lỗi rất phổ biến khi nối nhiều bảng có quan hệ một-nhiều.

### 7.1. Vì sao xảy ra?

Đơn 1002 có hai dòng hàng và hai lần thanh toán thành công. Nếu nối orders với order_items rồi nối tiếp payments, database tạo mọi cặp phù hợp giữa hai tập con:

- Dòng hàng 1 kết hợp payment 1.
- Dòng hàng 1 kết hợp payment 2.
- Dòng hàng 2 kết hợp payment 1.
- Dòng hàng 2 kết hợp payment 2.

Kết quả có bốn hàng cho một đơn. Khi SUM giá trị dòng hàng hoặc SUM payment trực tiếp trên kết quả này, mỗi giá trị bị lặp.

### 7.2. Truy vấn sai thường gặp

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total,
    SUM(
        CASE
            WHEN p.payment_status = 'SUCCEEDED' THEN p.amount
            ELSE 0
        END
    ) AS paid_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
LEFT JOIN payments p
    ON p.order_id = o.order_id
WHERE o.order_id = 1002
GROUP BY o.order_id;
```

Kết quả sai cho đơn 1002:

| order_id | item_total | paid_total |
|---:|---:|---:|
| 1002 | 7.600.000 | 7.600.000 |

Cả hai tổng đều bị nhân đôi. Đây không phải lỗi của SUM; nguyên nhân là tập hàng sau JOIN đã bị nhân lên.

### 7.3. Không sửa bằng SUM(DISTINCT ...)

SUM(DISTINCT amount) không phải cách sửa tổng quát. Nếu hai payment hợp lệ có cùng số tiền, DISTINCT sẽ loại một khoản và làm tổng bị thiếu. Tương tự, hai dòng hàng có cùng line_total vẫn là hai dòng nghiệp vụ riêng.

Phải sửa cấu trúc truy vấn theo đúng cấp dữ liệu.

### 7.4. Tổng hợp từng bảng con trước khi JOIN

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(it.item_total, 0) AS item_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM orders o
LEFT JOIN item_totals it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals pt
    ON pt.order_id = o.order_id
WHERE o.order_id = 1002;
```

Kết quả đúng:

| order_id | item_total | paid_total |
|---:|---:|---:|
| 1002 | 3.800.000 | 3.800.000 |

Mỗi CTE trả tối đa một hàng cho mỗi order_id. Khi nối các kết quả đã tổng hợp theo order_id, các bảng con không còn nhân bản lẫn nhau.

**Quy tắc:** trước khi nối nhiều bảng một-nhiều, hãy xác định cấp dữ liệu mà báo cáo cần. Nếu báo cáo một hàng cho mỗi đơn, mỗi nguồn dữ liệu con nên được tổng hợp về một hàng cho mỗi đơn trước khi JOIN.

## 8. Kiểm tra NULL và dữ liệu không có quan hệ

### 8.1. Tìm khách hàng chưa có thành phố

```sql
SELECT
    customer_id,
    full_name
FROM customers
WHERE city IS NULL;
```

Kết quả là Dung Pham. Không dùng city = NULL vì phép so sánh tạo UNKNOWN.

### 8.2. Phân biệt không có đơn với đơn không có payment thành công

Tìm khách hàng không có đơn:

```sql
SELECT c.customer_id, c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

Tìm đơn chưa có payment thành công:

```sql
SELECT o.order_id, o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM payments p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'SUCCEEDED'
)
ORDER BY o.order_id;
```

Kết quả gồm đơn 1003, 1005. Đơn 1003 có payment đã REFUNDED; đơn 1005 có payment FAILED. Cả hai đều không có payment thành công theo quy tắc bài tập.

### 8.3. Dùng LEFT JOIN để kiểm tra dữ liệu thiếu

```sql
SELECT
    o.order_id,
    o.status,
    p.payment_id,
    p.payment_status
FROM orders o
LEFT JOIN payments p
    ON p.order_id = o.order_id
   AND p.payment_status = 'SUCCEEDED'
WHERE p.payment_id IS NULL
ORDER BY o.order_id;
```

Điều kiện trạng thái được đặt trong ON để chỉ tìm payment thành công; các đơn không có payment thành công vẫn được giữ lại. Cột payment_id NULL trong kết quả cho biết không có payment phù hợp, không nhất thiết bảng payments không có bất kỳ hàng nào.

## 9. Đối soát và kiểm tra tính hợp lý của kết quả

Truy vấn báo cáo không chỉ cần chạy được. Người viết phải chứng minh kết quả phù hợp với quy tắc nghiệp vụ và phát hiện sai lệch.

### 9.1. So sánh tổng hàng với payment thành công

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.status,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total,
    it.item_total - COALESCE(pt.paid_total, 0) AS difference
FROM orders o
JOIN item_totals it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals pt
    ON pt.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
  AND it.item_total <> COALESCE(pt.paid_total, 0)
ORDER BY o.order_id;
```

Kết quả mong đợi:

| order_id | status | item_total | paid_total | difference |
|---:|---|---:|---:|---:|
| 1004 | PAID | 1.050.000 | 1.000.000 | 50.000 |

Đơn 1004 có số tiền thanh toán thấp hơn tổng giá trị hàng 50.000 đồng. Đây là sai lệch được cài sẵn trong dữ liệu mẫu. Trong hệ thống thật, cần kiểm tra quy tắc thanh toán một phần, giảm giá, thuế, phí và hoàn tiền trước khi kết luận là lỗi.

### 9.2. Kiểm tra đơn không có dòng hàng

```sql
SELECT
    o.order_id,
    o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items oi
    WHERE oi.order_id = o.order_id
)
ORDER BY o.order_id;
```

Không có hàng nào trong dataset mẫu vì mỗi đơn đều có ít nhất một dòng hàng. Đây vẫn là một truy vấn kiểm tra hữu ích nếu quy trình import hoặc migration có thể tạo đơn thiếu chi tiết.

### 9.3. Kiểm tra đơn có trạng thái đã thanh toán nhưng chưa có payment thành công

```sql
SELECT
    o.order_id,
    o.status
FROM orders o
WHERE o.status IN ('PAID', 'SHIPPED')
  AND NOT EXISTS (
      SELECT 1
      FROM payments p
      WHERE p.order_id = o.order_id
        AND p.payment_status = 'SUCCEEDED'
  );
```

Trong dataset, truy vấn không trả hàng vì cả bốn đơn PAID/SHIPPED đều có payment thành công. Tuy nhiên, đơn 1004 vẫn bị phát hiện ở truy vấn đối soát số tiền vì payment thành công nhưng thiếu 50.000 đồng. Hai kiểm tra trả lời hai câu hỏi khác nhau.

### 9.4. Đối chiếu tổng doanh thu ở các cấp

Tổng hàng của các đơn PAID/SHIPPED là:

```sql
SELECT
    SUM(oi.quantity * oi.unit_price) AS confirmed_item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED');
```

Kết quả mong đợi là 6.250.000 đồng.

Tổng theo khách hàng ở mục 6.4 phải cộng lại thành cùng giá trị 6.250.000 đồng. Nếu hai kết quả không khớp, hãy kiểm tra:

- Điều kiện trạng thái có giống nhau không.
- Có đơn nào bị loại bởi INNER JOIN không.
- Có bảng con nào làm nhân bản hàng không.
- Có giá trị NULL hoặc dòng thiếu không.
- Có nhóm nào bị loại bởi HAVING không.
- Có dùng nhầm giá hiện tại của sản phẩm thay cho đơn giá lịch sử không.

### 9.5. Kiểm tra các khóa tham chiếu

Foreign key đã ngăn các tham chiếu không tồn tại khi nạp dữ liệu. Trong một hệ thống không có ràng buộc hoặc khi dữ liệu được import từ nguồn ngoài, có thể kiểm tra bằng anti-join:

```sql
SELECT oi.*
FROM order_items oi
LEFT JOIN products p
    ON p.product_id = oi.product_id
WHERE p.product_id IS NULL;
```

Tương tự, kiểm tra dòng đơn hàng không có đơn cha:

```sql
SELECT oi.*
FROM order_items oi
LEFT JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.order_id IS NULL;
```

Trong schema thực hành này, hai truy vấn phải trả 0 hàng do FOREIGN KEY. Đây là ví dụ kiểm tra dữ liệu khi ràng buộc không được áp dụng hoặc khi kiểm tra dữ liệu trước khi nạp vào bảng chính.

## 10. Tổ chức truy vấn bằng CTE

CTE (Common Table Expression) cho phép đặt tên cho các tập kết quả trung gian bằng WITH. Nó giúp tách các bước logic và làm truy vấn dễ đọc hơn.

Ví dụ báo cáo theo khách hàng:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
customer_sales AS (
    SELECT
        o.customer_id,
        SUM(ot.item_total) AS sales_total
    FROM orders o
    JOIN order_totals ot
        ON ot.order_id = o.order_id
    WHERE o.status IN ('PAID', 'SHIPPED')
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(cs.sales_total, 0) AS sales_total
FROM customers c
LEFT JOIN customer_sales cs
    ON cs.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Cách đọc:

1. order_totals tính tổng hàng cho từng đơn.
2. customer_sales cộng các đơn đủ điều kiện theo khách hàng.
3. Truy vấn cuối giữ tất cả khách hàng và điền 0 cho khách không có doanh thu xác nhận theo quy tắc báo cáo.

CTE là cách tổ chức logic, không mặc định luôn làm truy vấn nhanh hơn. Hãy kiểm tra kế hoạch thực thi khi hiệu năng quan trọng.

## 11. Kiểm tra hiệu năng và chỉ mục

Khi truy vấn bắt đầu chạy trên dữ liệu lớn, cần đo kế hoạch thực thi thay vì chỉ nhìn câu SQL.

### 11.1. Tạo index theo đường truy cập

Một số index có thể hỗ trợ workload trong bài:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);

CREATE INDEX order_items_product_idx
ON order_items (product_id, order_id);

CREATE INDEX payments_order_status_idx
ON payments (order_id, payment_status);
```

Index có chi phí lưu trữ và làm tăng chi phí INSERT/UPDATE/DELETE. Chỉ tạo index dựa trên truy vấn thường dùng và kết quả đo; không tạo mọi index có thể nghĩ ra.

### 11.2. Xem kế hoạch thực thi

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.customer_id = 1
  AND o.status IN ('PAID', 'SHIPPED')
GROUP BY o.order_id;
```

EXPLAIN ANALYZE thực thi truy vấn và đo thời gian thực tế. BUFFERS cho biết hoạt động buffer. Trên hệ thống đang vận hành, cần thận trọng với truy vấn tốn tài nguyên và chỉ chạy khi có quyền, phạm vi cùng thời điểm phù hợp.

Với dataset nhỏ của bài tập, PostgreSQL có thể chọn sequential scan thay vì index scan; điều đó không nhất thiết là lỗi. Planner chọn kế hoạch dựa trên chi phí ước lượng và quy mô dữ liệu.

## 12. Quy trình giải một bài toán truy vấn tổng hợp

Khi nhận yêu cầu báo cáo, làm theo trình tự:

1. **Viết lại câu hỏi nghiệp vụ:** báo cáo một hàng cho mỗi khách hàng, đơn hàng hay sản phẩm?
2. **Xác định cấp dữ liệu:** mỗi bảng có bao nhiêu hàng cho một khóa của kết quả?
3. **Xác định phạm vi:** trạng thái, khoảng thời gian, tenant và các bộ lọc.
4. **Chọn bảng gốc:** thường là bảng đại diện cho đối tượng cần liệt kê đầy đủ.
5. **Chọn JOIN:** INNER nếu chỉ cần cặp khớp; LEFT nếu cần giữ đối tượng không có bản ghi liên quan; NOT EXISTS nếu câu hỏi là không tồn tại.
6. **Tổng hợp trước khi nối:** nếu có nhiều bảng con một-nhiều, tổng hợp mỗi bảng về đúng cấp dữ liệu.
7. **Chọn hàm tổng hợp:** COUNT, SUM, AVG, MIN hoặc MAX; hiểu cách chúng xử lý NULL.
8. **Đặt điều kiện đúng chỗ:** WHERE lọc hàng, ON xác định điều kiện khớp, HAVING lọc nhóm.
9. **Kiểm tra kết quả:** row count, tổng kiểm soát, nhóm thiếu, trùng lặp và các invariant.
10. **Đo hiệu năng:** xem EXPLAIN khi dữ liệu và workload đủ lớn.

## 13. Bài thực hành tổng hợp

Dùng schema và dữ liệu đã tạo ở mục 3. Hãy tự viết truy vấn trước khi xem lời giải.

### Bài 1. Danh sách đơn hàng

Hiển thị order_id, thời điểm đặt, tên khách hàng và trạng thái; sắp xếp mới nhất trước.

**Yêu cầu kiểm tra:** Có đúng sáu đơn hàng không? Mỗi đơn có đúng một tên khách hàng không?

### Bài 2. Chi tiết một đơn hàng

Hiển thị sản phẩm, số lượng, đơn giá và thành tiền của đơn 1002.

**Yêu cầu kiểm tra:** Có hai dòng hàng và tổng là 3.800.000 đồng không?

### Bài 3. Đếm đơn của mọi khách hàng

Hiển thị tất cả khách hàng và số đơn, kể cả khách chưa mua.

**Yêu cầu kiểm tra:** Khách Em có order_count bằng 0 không?

### Bài 4. Khách hàng chưa từng đặt hàng

Tìm khách hàng không có đơn hàng bằng NOT EXISTS.

**Yêu cầu kiểm tra:** Có đúng Em Vo không?

### Bài 5. Số đơn theo trạng thái

Dùng GROUP BY để đếm đơn theo status.

**Yêu cầu kiểm tra:** Tổng số nhóm đếm cộng lại bằng sáu không?

### Bài 6. Khách có từ hai đơn trở lên

Dùng GROUP BY và HAVING.

**Yêu cầu kiểm tra:** An Nguyen và Binh Tran có được chọn không?

### Bài 7. Sản phẩm bán ít nhất hai đơn vị

Chỉ tính đơn PAID/SHIPPED. Tổng hợp số lượng theo sản phẩm và lọc bằng HAVING.

**Yêu cầu kiểm tra:** USB Hub có ba đơn vị, Keyboard và Mouse mỗi loại hai đơn vị không?

### Bài 8. Doanh thu theo khách hàng

Tính tổng giá trị hàng của các đơn PAID/SHIPPED. Vẫn giữ khách hàng không có doanh thu xác nhận.

**Yêu cầu kiểm tra:** Tổng doanh thu tất cả khách hàng bằng 6.250.000 đồng không?

### Bài 9. Đơn không có payment thành công

Tìm đơn không có payment SUCCEEDED. Phân biệt đơn không có payment với đơn có payment thất bại hoặc hoàn tiền.

**Yêu cầu kiểm tra:** Đơn 1003 và 1005 có được tìm thấy không?

### Bài 10. Đối soát tổng hàng và tiền đã thu

Tính item_total và paid_total theo từng đơn PAID/SHIPPED. Chỉ trả đơn có chênh lệch.

**Yêu cầu kiểm tra:** Đơn 1004 lệch 50.000 đồng có được phát hiện không?

### Bài 11. Phát hiện lỗi nhân bản JOIN

Nối order_items và payments trực tiếp rồi tính SUM cho đơn 1002. Giải thích vì sao kết quả bị nhân đôi. Viết lại bằng hai CTE tổng hợp.

**Yêu cầu kiểm tra:** Truy vấn sửa đúng phải trả 3.800.000 đồng cho cả item_total và paid_total.

### Bài 12. Báo cáo tháng

Tính tổng giá trị hàng theo tháng đặt đơn, chỉ lấy PAID/SHIPPED.

```sql
SELECT
    date_trunc('month', o.ordered_at) AS order_month,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY date_trunc('month', o.ordered_at)
ORDER BY order_month;
```

**Yêu cầu kiểm tra:** Dataset chỉ có tháng 01/2026 và tổng là 6.250.000 đồng.

## 14. Lời giải tham khảo cho bài thực hành

### Lời giải 1. Danh sách đơn hàng

```sql
SELECT
    o.order_id,
    o.ordered_at,
    c.full_name,
    o.status
FROM orders o
JOIN customers c
    ON c.customer_id = o.customer_id
ORDER BY o.ordered_at DESC, o.order_id DESC;
```

### Lời giải 2. Chi tiết đơn 1002

```sql
SELECT
    oi.line_no,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM order_items oi
JOIN products p
    ON p.product_id = oi.product_id
WHERE oi.order_id = 1002
ORDER BY oi.line_no;
```

### Lời giải 3. Đếm đơn của mọi khách hàng

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

### Lời giải 4. Khách hàng chưa từng đặt hàng

```sql
SELECT c.customer_id, c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

### Lời giải 5. Đếm đơn theo trạng thái

```sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;
```

### Lời giải 6. Khách có ít nhất hai đơn

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(*) AS order_count
FROM customers c
JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(*) >= 2
ORDER BY c.customer_id;
```

### Lời giải 7. Sản phẩm bán ít nhất hai đơn vị

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
HAVING SUM(oi.quantity) >= 2
ORDER BY units_sold DESC, p.product_id;
```

### Lời giải 8. Doanh thu theo khách hàng

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(SUM(ot.item_total), 0) AS confirmed_sales
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status IN ('PAID', 'SHIPPED')
LEFT JOIN order_totals ot
    ON ot.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

### Lời giải 9. Đơn không có payment thành công

```sql
SELECT o.order_id, o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM payments p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'SUCCEEDED'
)
ORDER BY o.order_id;
```

### Lời giải 10. Đối soát thanh toán

```sql
WITH item_totals AS (
    SELECT order_id, SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total,
    it.item_total - COALESCE(pt.paid_total, 0) AS difference
FROM orders o
JOIN item_totals it ON it.order_id = o.order_id
LEFT JOIN payment_totals pt ON pt.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
  AND it.item_total <> COALESCE(pt.paid_total, 0);
```

### Lời giải 11. Tránh nhân bản khi JOIN

```sql
WITH item_totals AS (
    SELECT order_id, SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM orders o
LEFT JOIN item_totals it ON it.order_id = o.order_id
LEFT JOIN payment_totals pt ON pt.order_id = o.order_id
WHERE o.order_id = 1002;
```

### Lời giải 12. Báo cáo tháng

```sql
SELECT
    date_trunc('month', o.ordered_at) AS order_month,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY date_trunc('month', o.ordered_at)
ORDER BY order_month;
```

## 15. Tự kiểm tra kết quả trước khi bàn giao truy vấn

Một truy vấn có thể chạy không lỗi nhưng vẫn sai nghiệp vụ. Trước khi dùng kết quả cho báo cáo hoặc ứng dụng, hãy kiểm tra:

- **Cấp dữ liệu:** mỗi hàng kết quả đại diện cho một khách hàng, đơn hàng hay dòng hàng?
- **Số lượng hàng:** số hàng có hợp lý với phạm vi và kiểu JOIN không?
- **Tổng kiểm soát:** tổng các nhóm có khớp tổng chung không?
- **Nhân bản:** có bảng con một-nhiều nào làm tăng số hàng ngoài ý muốn không?
- **Dữ liệu thiếu:** NULL có bị vô tình đổi thành 0 hoặc loại khỏi kết quả không?
- **Trạng thái:** điều kiện PAID/SHIPPED/FAILED/REFUNDED có được áp dụng đúng không?
- **Thời gian:** timezone, khoảng ngày và ranh giới tháng có rõ ràng không?
- **Độ chính xác:** tiền dùng NUMERIC và phép tính có đúng scale không?
- **Đối chiếu:** có thể truy ngược một dòng báo cáo về các bản ghi nguồn không?
- **Hiệu năng:** có cần index, giới hạn kết quả hoặc tối ưu kế hoạch thực thi không?

Một số kiểm tra hữu ích:

```sql
-- Tổng số đơn
SELECT COUNT(*) FROM orders;

-- Tổng số dòng hàng
SELECT COUNT(*) FROM order_items;

-- Tổng giá trị các đơn đã xác nhận
SELECT SUM(oi.quantity * oi.unit_price)
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED');

-- Tổng doanh thu theo khách hàng phải khớp tổng chung
WITH per_customer AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS sales_total
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status IN ('PAID', 'SHIPPED')
    GROUP BY o.customer_id
)
SELECT SUM(sales_total)
FROM per_customer;
```

Hai tổng doanh thu ở hai truy vấn cuối phải bằng nhau với cùng định nghĩa phạm vi. Nếu không bằng, hãy kiểm tra JOIN, filter và cấp tổng hợp.

## 16. Bài tập tự kiểm tra kiến thức

### Bài 1. Chọn INNER JOIN hay LEFT JOIN

Cần liệt kê tất cả khách hàng, kể cả người chưa có đơn.

**Đáp án:** Dùng LEFT JOIN từ customers sang orders. INNER JOIN sẽ loại khách chưa có đơn.

### Bài 2. COUNT trong LEFT JOIN

Vì sao COUNT(*) có thể trả 1 cho khách hàng không có đơn?

**Đáp án:** LEFT JOIN vẫn tạo một hàng kết quả với các cột orders là NULL. COUNT(*) đếm hàng đó; COUNT(o.order_id) bỏ qua giá trị NULL và trả 0.

### Bài 3. WHERE hay HAVING

Cần lọc các đơn PAID trước khi tính tổng, rồi chỉ lấy khách có tổng từ một triệu đồng.

**Đáp án:** Đặt điều kiện status trong WHERE trước GROUP BY; dùng HAVING SUM(...) >= 1000000 để lọc nhóm sau tổng hợp.

### Bài 4. Nối hai bảng con

Một đơn có ba dòng hàng và hai payment. JOIN trực tiếp hai bảng tạo tối đa bao nhiêu hàng cho đơn đó?

**Đáp án:** Sáu hàng (3 × 2) nếu mọi dòng đều khớp. Tổng hợp từng bảng theo order_id trước khi JOIN để tránh nhân bản.

### Bài 5. SUM(DISTINCT)

Vì sao SUM(DISTINCT amount) không phải cách sửa fan-out?

**Đáp án:** Hai payment khác nhau có thể có cùng amount hợp lệ. DISTINCT loại giá trị trùng nhau và làm thiếu tổng thật.

### Bài 6. NULL trong NOT IN

Một subquery của NOT IN chứa NULL. Điều kiện loại trừ có thể bị ảnh hưởng thế nào?

**Đáp án:** So sánh với NULL tạo UNKNOWN; các hàng không khớp có thể không được giữ. NOT EXISTS thường biểu đạt yêu cầu không tồn tại rõ hơn.

### Bài 7. Đặt filter ở ON

Vì sao điều kiện payment_status = 'SUCCEEDED' trong ON khác với đặt trong WHERE khi dùng LEFT JOIN?

**Đáp án:** Đặt trong ON chỉ giới hạn payment được ghép nhưng vẫn giữ đơn không có payment thành công. Đặt trong WHERE loại các hàng có payment NULL, làm mất tác dụng giữ hàng của LEFT JOIN.

### Bài 8. GROUP BY

Nếu báo cáo cần một hàng cho mỗi sản phẩm, cần nhóm theo những cột nào?

**Đáp án:** Nhóm theo khóa sản phẩm và các thuộc tính tên cần hiển thị, ví dụ product_id và product_name. Không nhóm theo từng dòng order_items nếu mục tiêu là tổng theo sản phẩm.

### Bài 9. HAVING

Có thể dùng WHERE SUM(quantity) >= 2 trong cùng cấp SELECT không?

**Đáp án:** Không. WHERE lọc hàng trước tổng hợp. Dùng HAVING để lọc nhóm theo kết quả SUM.

### Bài 10. Đối soát

Đơn 1004 có item_total 1.050.000 và paid_total 1.000.000.

**Hỏi:** Difference theo công thức item_total - paid_total là bao nhiêu?

**Đáp án:** 50.000 đồng. Đây là khoản còn thiếu theo giả định không có thuế, phí hoặc giảm giá trong bài.

### Bài 11. Tổng doanh thu

Tổng giá trị hàng của các đơn PAID/SHIPPED trong dataset là bao nhiêu?

**Đáp án:** 6.250.000 đồng, gồm đơn 1001, 1002, 1004 và 1006.

### Bài 12. Trắc nghiệm

Phát biểu nào đúng nhất khi viết báo cáo nối orders, order_items và payments?

A. JOIN tất cả bảng trước rồi SUM mọi cột; database tự tránh đếm trùng.

B. Dùng SUM(DISTINCT amount) cho mọi khoản tiền để loại bản ghi nhân đôi.

C. Xác định cấp dữ liệu của báo cáo, tổng hợp từng bảng con về cấp đó rồi JOIN, sau đó đối soát kết quả.

D. Luôn dùng INNER JOIN để truy vấn nhanh hơn.

**Đáp án:** **C**. Cách này kiểm soát fan-out và bảo toàn ý nghĩa tổng hợp. A và B có thể làm sai số liệu; D có thể loại các đối tượng không có bản ghi liên quan.

## 17. Tổng kết

Truy vấn đọc và tổng hợp dữ liệu cần kết hợp hiểu biết về schema, quan hệ, kiểu JOIN, hàm tổng hợp và quy tắc nghiệp vụ. Viết SQL đúng cú pháp mới chỉ là bước đầu; kết quả cần được kiểm tra về số hàng, tổng tiền, dữ liệu thiếu và khả năng truy vết.

- **Bắt đầu từ câu hỏi nghiệp vụ và cấp dữ liệu** mà mỗi hàng kết quả đại diện.
- **Dùng INNER JOIN hoặc LEFT JOIN có chủ đích**; dùng NOT EXISTS khi cần tìm đối tượng không có bản ghi liên quan.
- **WHERE lọc hàng, HAVING lọc nhóm**; GROUP BY xác định cấp tổng hợp.
- **Tổng hợp bảng con trước khi nối** khi nhiều quan hệ một-nhiều có thể nhân bản hàng.
- **Hiểu NULL và COUNT:** COUNT(*) đếm hàng, COUNT(column) bỏ qua NULL.
- **Đối soát bằng các tổng kiểm soát và invariant**, không chỉ nhìn truy vấn có chạy thành công.
- **Dùng CTE để chia truy vấn thành bước dễ đọc**, rồi đo bằng EXPLAIN khi hiệu năng quan trọng.

Khi thực hành theo quy trình này, người học có thể xây dựng truy vấn nhiều bảng đáng tin cậy, giải thích được số liệu tạo ra và phát hiện sai lệch trước khi kết quả được sử dụng trong báo cáo hoặc ứng dụng.

