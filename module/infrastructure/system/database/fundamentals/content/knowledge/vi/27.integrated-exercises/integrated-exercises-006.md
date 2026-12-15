# Tạo cấu trúc, nạp dữ liệu mẫu và thử các trường hợp vi phạm

Trong bài thực hành này, người học xây dựng một cơ sở dữ liệu bán hàng nhỏ bằng PostgreSQL. Bài tập bắt đầu từ thiết kế bảng, chọn kiểu dữ liệu và khai báo khóa/ràng buộc; tiếp theo nạp dữ liệu mẫu, truy vấn để xác minh quan hệ và chủ động thử những thao tác không hợp lệ. Mỗi lỗi được liên hệ với ràng buộc đã bảo vệ dữ liệu.

Mục tiêu là hiểu cách các thành phần nền tảng của hệ quản trị cơ sở dữ liệu phối hợp với nhau: schema, bảng, kiểu dữ liệu, khóa chính, khóa ngoại, UNIQUE, NOT NULL, CHECK, DEFAULT, giao dịch và chỉ mục. Người học cũng thực hành đọc thông báo lỗi, kiểm tra catalog và giải thích vì sao một thao tác bị từ chối.

Bài sử dụng PostgreSQL và SQL thuần để các bước có thể chạy trong psql hoặc công cụ quản trị PostgreSQL tương thích. Cú pháp identity, PL/pgSQL và một số catalog query có thể khác ở hệ quản trị khác. Nếu dùng MySQL, SQL Server hoặc Oracle, hãy chuyển cú pháp tương ứng và không giả định mọi hành vi ràng buộc giống hệt PostgreSQL.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Tạo schema và các bảng theo mô hình quan hệ đơn giản.
2. Chọn kiểu dữ liệu phù hợp cho định danh, văn bản, số tiền, số lượng và thời gian.
3. Khai báo PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK và DEFAULT.
4. Giải thích khóa đơn, khóa ghép và quan hệ một-nhiều.
5. Nạp dữ liệu mẫu theo thứ tự phụ thuộc giữa các bảng.
6. Truy vấn JOIN và tổng hợp để kiểm tra dữ liệu đã nạp.
7. Tạo ra các thao tác vi phạm ràng buộc và nhận biết SQLSTATE tương ứng.
8. Phân biệt lỗi cú pháp, lỗi kiểu dữ liệu và lỗi toàn vẹn dữ liệu.
9. Kiểm tra hành vi ON DELETE RESTRICT và ON DELETE CASCADE.
10. Dùng transaction để bảo đảm nhiều thao tác liên quan được commit hoặc rollback cùng nhau.
11. Xem định nghĩa constraint và index trong PostgreSQL catalog.
12. Giải thích giới hạn của CHECK và các quy tắc cần xử lý ở transaction hoặc tầng nghiệp vụ.

## 2. Bối cảnh và yêu cầu dữ liệu

Một cửa hàng trực tuyến cần lưu:

- Khách hàng với họ tên, email và số điện thoại.
- Sản phẩm với mã SKU, tên, giá hiện tại và tồn kho.
- Đơn hàng thuộc về một khách hàng.
- Các dòng hàng trong đơn, mỗi dòng tham chiếu một sản phẩm, số lượng và đơn giá tại thời điểm mua.

Các quy tắc nghiệp vụ cơ bản:

1. Mỗi khách hàng có một mã định danh duy nhất.
2. Email khách hàng không được để trống và không được trùng.
3. Mỗi sản phẩm có SKU duy nhất, giá không âm và tồn kho không âm.
4. Mỗi đơn hàng phải thuộc về một khách hàng tồn tại.
5. Trạng thái đơn hàng chỉ nhận một trong các giá trị đã quy định.
6. Mỗi dòng hàng phải thuộc về một đơn hàng và một sản phẩm tồn tại.
7. Số lượng trong dòng hàng phải lớn hơn 0; đơn giá tại thời điểm đặt hàng không âm.
8. Một sản phẩm chỉ xuất hiện một lần trong cùng một đơn hàng ở mô hình đơn giản này; số lượng được lưu trong dòng đó.
9. Không xóa khách hàng còn đơn hàng hoặc sản phẩm còn được tham chiếu.
10. Xóa đơn hàng sẽ xóa các dòng hàng trực thuộc đơn đó.

## 3. Mô hình quan hệ

### 3.1. Các bảng và quan hệ

| Bảng | Khóa chính | Quan hệ |
|---|---|---|
| customers | customer_id | Một khách hàng có nhiều đơn hàng |
| products | product_id | Một sản phẩm có thể xuất hiện trong nhiều dòng hàng |
| orders | order_id | Mỗi đơn thuộc một khách hàng |
| order_items | (order_id, product_id) | Mỗi dòng nối một đơn hàng với một sản phẩm |

Sơ đồ quan hệ:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text email UK
        text phone
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text order_no UK
        text status
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        numeric unit_price
        integer stock_qty
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        bigint product_id PK, FK
        integer quantity
        numeric unit_price_at_order
    }
~~~

### 3.2. Vì sao order_items dùng khóa ghép?

Khóa chính (order_id, product_id) ngăn cùng một sản phẩm xuất hiện thành hai dòng riêng trong cùng đơn. Nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm với biến thể, lô hoặc mức giảm giá khác nhau, mô hình có thể cần order_item_id riêng và các thuộc tính phân biệt khác.

### 3.3. Vì sao lưu unit_price_at_order?

Bảng products lưu giá hiện tại. Giá sản phẩm có thể thay đổi sau khi khách đã mua. Vì vậy order_items lưu một bản chụp đơn giá tại thời điểm đặt hàng để tổng tiền lịch sử không bị thay đổi khi cập nhật giá sản phẩm.

Đây là một ví dụ của việc lưu dữ liệu theo ngữ cảnh nghiệp vụ. Không nên tính lại lịch sử đơn hàng bằng cách JOIN vào giá hiện tại của products.

### 3.4. Phạm vi bài thực hành

Bài tập tập trung vào cấu trúc quan hệ và ràng buộc. Nó chưa xây dựng đầy đủ hệ thống thanh toán, giảm giá, hoàn hàng hoặc cập nhật tồn kho đồng thời. Những quy tắc phụ thuộc nhiều bảng hoặc nhiều bước sẽ được nhận diện và thảo luận ở phần mở rộng.

## 4. Chuẩn bị môi trường

### 4.1. Yêu cầu

- Một PostgreSQL database mà người học được phép tạo schema và bảng.
- psql hoặc công cụ SQL như pgAdmin, DBeaver hay IDE tương đương.
- Một tài khoản có quyền CREATE trong database thử nghiệm.

Không chạy bài thực hành trong database production hoặc database có dữ liệu thật.

### 4.2. Tạo schema phòng lab

Script hoàn chỉnh dưới đây dùng schema riêng tên db_fundamentals_lab. Để chạy lại từ đầu, script sẽ xóa schema này nếu đã tồn tại rồi tạo lại. Chỉ chạy phần reset trong database học tập mà bạn kiểm soát; lệnh DROP SCHEMA CASCADE xóa mọi object nằm trong schema có tên đó.

~~~sql
DROP SCHEMA IF EXISTS db_fundamentals_lab CASCADE;

CREATE SCHEMA db_fundamentals_lab;

SET search_path TO db_fundamentals_lab, public;
~~~

Nếu không muốn xóa schema cũ, hãy dùng một database thử nghiệm mới hoặc đổi tên schema trong toàn bộ bài. Không bỏ qua cảnh báo về CASCADE.

## 5. Tạo cấu trúc bảng

### 5.1. Bảng customers

~~~sql
CREATE TABLE db_fundamentals_lab.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email
        UNIQUE (email),
    CONSTRAINT ck_customers_full_name_not_blank
        CHECK (BTRIM(full_name) <> '')
);
~~~

Giải thích:

- BIGINT phù hợp cho định danh số có thể tăng theo thời gian.
- IDENTITY để PostgreSQL cấp giá trị tự động.
- NOT NULL bắt buộc có họ tên và email.
- UNIQUE(email) ngăn hai hàng có cùng email.
- CHECK loại bỏ chuỗi chỉ gồm khoảng trắng.
- DEFAULT CURRENT_TIMESTAMP tự điền thời điểm tạo nếu INSERT không cung cấp created_at.

UNIQUE trên TEXT phân biệt chữ hoa/chữ thường theo collation và kiểu so sánh đang dùng. Trong thiết kế thực tế, nếu email không phân biệt hoa thường, cần chuẩn hóa email khi ghi hoặc dùng kiểu/cấu hình index phù hợp; UNIQUE(email) đơn giản không tự động chuẩn hóa mọi cách viết.

### 5.2. Bảng products

~~~sql
CREATE TABLE db_fundamentals_lab.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    stock_qty INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_products
        PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku
        UNIQUE (sku),
    CONSTRAINT ck_products_name_not_blank
        CHECK (BTRIM(product_name) <> ''),
    CONSTRAINT ck_products_price_nonnegative
        CHECK (unit_price >= 0),
    CONSTRAINT ck_products_stock_nonnegative
        CHECK (stock_qty >= 0)
);
~~~

NUMERIC(12, 2) lưu số thập phân chính xác phù hợp với tiền tệ ở phạm vi bài tập. Tránh dùng REAL hoặc DOUBLE PRECISION cho giá trị tiền cần tính toán chính xác.

### 5.3. Bảng orders

~~~sql
CREATE TABLE db_fundamentals_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_no TEXT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'PENDING',
    notes TEXT,

    CONSTRAINT pk_orders
        PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_order_no
        UNIQUE (order_no),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES db_fundamentals_lab.customers (customer_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status
        CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED'))
);
~~~

Khóa ngoại fk_orders_customer yêu cầu customer_id phải tồn tại trong customers. ON DELETE RESTRICT ngăn xóa khách hàng khi vẫn còn đơn hàng tham chiếu tới khách đó.

### 5.4. Bảng order_items

~~~sql
CREATE TABLE db_fundamentals_lab.order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_at_order NUMERIC(12, 2) NOT NULL,

    CONSTRAINT pk_order_items
        PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id)
        REFERENCES db_fundamentals_lab.orders (order_id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id)
        REFERENCES db_fundamentals_lab.products (product_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,
    CONSTRAINT ck_order_items_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price_nonnegative
        CHECK (unit_price_at_order >= 0)
);
~~~

Khóa chính ghép bảo đảm mỗi cặp order_id/product_id chỉ có một dòng. ON DELETE CASCADE trên order_id có nghĩa xóa đơn hàng sẽ xóa dòng hàng trực thuộc. ON DELETE RESTRICT trên product_id ngăn xóa sản phẩm đang được đơn hàng sử dụng.

### 5.5. Tạo index cho các đường truy vấn

PostgreSQL tự tạo index cho PRIMARY KEY và UNIQUE. Tuy nhiên, PostgreSQL không tự động tạo index ở phía cột tham chiếu của mọi FOREIGN KEY. Ta tạo index cho các truy vấn thường lọc theo khách hàng và sản phẩm:

~~~sql
CREATE INDEX idx_orders_customer_id
    ON db_fundamentals_lab.orders (customer_id);

CREATE INDEX idx_order_items_product_id
    ON db_fundamentals_lab.order_items (product_id);
~~~

Khóa ghép (order_id, product_id) đã tạo index bắt đầu bằng order_id, phù hợp cho truy vấn lọc theo order_id. Index riêng trên product_id hỗ trợ truy vấn các đơn có chứa sản phẩm.

### 5.6. Tạo view tổng hợp đơn hàng

~~~sql
CREATE VIEW db_fundamentals_lab.v_order_summary AS
SELECT
    o.order_id,
    o.order_no,
    c.customer_id,
    c.full_name AS customer_name,
    o.ordered_at,
    o.status,
    COALESCE(SUM(oi.quantity * oi.unit_price_at_order), 0)::NUMERIC(14, 2)
        AS total_amount,
    COALESCE(SUM(oi.quantity), 0)::BIGINT AS total_items
FROM db_fundamentals_lab.orders AS o
JOIN db_fundamentals_lab.customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN db_fundamentals_lab.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_no,
    c.customer_id,
    c.full_name,
    o.ordered_at,
    o.status;
~~~

View không lưu bản sao tổng tiền; nó tính từ các dòng hàng khi truy vấn. COALESCE trả 0 cho đơn chưa có dòng hàng.

## 6. Nạp dữ liệu mẫu

### 6.1. Nạp khách hàng

~~~sql
INSERT INTO db_fundamentals_lab.customers
    (full_name, email, phone)
VALUES
    ('Nguyen An', 'an@example.test', '0901000001'),
    ('Tran Binh', 'binh@example.test', '0901000002'),
    ('Le Chi', 'chi@example.test', NULL);
~~~

Số điện thoại là thuộc tính tùy chọn nên cho phép NULL. Email bắt buộc vì được khai báo NOT NULL.

### 6.2. Nạp sản phẩm

~~~sql
INSERT INTO db_fundamentals_lab.products
    (sku, product_name, unit_price, stock_qty)
VALUES
    ('KB-001', 'Ban phim co', 650000.00, 25),
    ('MS-001', 'Chuot khong day', 250000.00, 40),
    ('MN-001', 'Man hinh 24 inch', 3200000.00, 12),
    ('CB-001', 'Cap USB-C', 90000.00, 100);
~~~

### 6.3. Nạp đơn hàng

Không tự đoán customer_id; dùng email đã biết để tìm đúng khách hàng:

~~~sql
INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-001', customer_id, 'PAID', 'Da thanh toan'
FROM db_fundamentals_lab.customers
WHERE email = 'an@example.test';

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-002', customer_id, 'PENDING', 'Cho xac nhan'
FROM db_fundamentals_lab.customers
WHERE email = 'binh@example.test';

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-003', customer_id, 'SHIPPED', 'Dang giao hang'
FROM db_fundamentals_lab.customers
WHERE email = 'an@example.test';
~~~

### 6.4. Nạp các dòng hàng

Các dòng hàng tham chiếu order_no và SKU để lấy khóa được DBMS cấp:

~~~sql
INSERT INTO db_fundamentals_lab.order_items
    (order_id, product_id, quantity, unit_price_at_order)
SELECT o.order_id, p.product_id, v.quantity, v.price
FROM (
    VALUES
        ('ORD-2026-001', 'KB-001', 1, 650000.00),
        ('ORD-2026-001', 'MS-001', 2, 250000.00),
        ('ORD-2026-001', 'MN-001', 1, 3200000.00),
        ('ORD-2026-002', 'CB-001', 3, 90000.00),
        ('ORD-2026-003', 'MS-001', 1, 240000.00)
) AS v(order_no, sku, quantity, price)
JOIN db_fundamentals_lab.orders AS o
    ON o.order_no = v.order_no
JOIN db_fundamentals_lab.products AS p
    ON p.sku = v.sku;
~~~

Lưu ý đơn ORD-2026-003 có đơn giá tại thời điểm mua là 240.000, trong khi giá hiện tại của sản phẩm MS-001 là 250.000. Điều này minh họa vì sao đơn giá lịch sử được lưu trong order_items.

### 6.5. Xác nhận số lượng bản ghi

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM db_fundamentals_lab.customers
UNION ALL
SELECT 'products', COUNT(*)
FROM db_fundamentals_lab.products
UNION ALL
SELECT 'orders', COUNT(*)
FROM db_fundamentals_lab.orders
UNION ALL
SELECT 'order_items', COUNT(*)
FROM db_fundamentals_lab.order_items
ORDER BY table_name;
~~~

Kết quả mong đợi:

| table_name | row_count |
|---|---:|
| customers | 3 |
| order_items | 5 |
| orders | 3 |
| products | 4 |

Nếu số lượng khác, kiểm tra lỗi khi INSERT và xác minh điều kiện JOIN có tìm thấy đúng mã khách hàng, đơn hàng và SKU hay không.

## 7. Truy vấn kiểm tra dữ liệu

### 7.1. Xem khách hàng và đơn hàng

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    c.email,
    o.order_no,
    o.status
FROM db_fundamentals_lab.customers AS c
LEFT JOIN db_fundamentals_lab.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_no;
~~~

LEFT JOIN vẫn hiển thị khách hàng chưa có đơn hàng. Nếu dùng INNER JOIN, khách hàng chưa có đơn sẽ không xuất hiện trong kết quả.

### 7.2. Xem chi tiết từng dòng hàng

~~~sql
SELECT
    o.order_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_at_order,
    oi.quantity * oi.unit_price_at_order AS line_total
FROM db_fundamentals_lab.order_items AS oi
JOIN db_fundamentals_lab.orders AS o
    ON o.order_id = oi.order_id
JOIN db_fundamentals_lab.products AS p
    ON p.product_id = oi.product_id
ORDER BY o.order_no, p.sku;
~~~

### 7.3. Xem tổng tiền theo đơn hàng

~~~sql
SELECT
    order_no,
    customer_name,
    status,
    total_items,
    total_amount
FROM db_fundamentals_lab.v_order_summary
ORDER BY order_no;
~~~

Kết quả mong đợi:

| order_no | customer_name | status | total_items | total_amount |
|---|---|---|---:|---:|
| ORD-2026-001 | Nguyen An | PAID | 4 | 4350000.00 |
| ORD-2026-002 | Tran Binh | PENDING | 3 | 270000.00 |
| ORD-2026-003 | Nguyen An | SHIPPED | 1 | 240000.00 |

### 7.4. Tổng doanh thu theo trạng thái

~~~sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM db_fundamentals_lab.v_order_summary
GROUP BY status
ORDER BY status;
~~~

Đây là tổng giá trị đơn hàng theo trạng thái hiện tại trong dữ liệu mẫu. Trong hệ thống thực, cần định nghĩa rõ trạng thái nào được tính là doanh thu đã ghi nhận; không mặc định PENDING hoặc CANCELLED là doanh thu.

### 7.5. Kiểm tra dòng hàng không có đơn hoặc sản phẩm

Với các khóa ngoại đang bật, truy vấn sau phải trả về 0 hàng:

~~~sql
SELECT oi.*
FROM db_fundamentals_lab.order_items AS oi
LEFT JOIN db_fundamentals_lab.orders AS o
    ON o.order_id = oi.order_id
LEFT JOIN db_fundamentals_lab.products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id IS NULL
   OR p.product_id IS NULL;
~~~

Nếu truy vấn trả về hàng, cần điều tra ràng buộc có bị tắt, dữ liệu có được nạp qua cơ chế bỏ qua constraint hay schema có đúng như thiết kế không.

## 8. Thử các trường hợp vi phạm ràng buộc

### 8.1. Cách chạy test lỗi an toàn

Trong PostgreSQL, một lỗi SQL bên trong transaction thường đánh dấu transaction là aborted; cần rollback trước khi tiếp tục. Để có thể chạy nhiều test liên tiếp và xác nhận lỗi mong đợi, bài dùng khối PL/pgSQL với block con có EXCEPTION. Block con hoạt động như một subtransaction: thao tác lỗi được rollback trong phạm vi block đó và test tiếp theo vẫn chạy.

Mỗi test dưới đây chỉ bắt đúng loại lỗi dự kiến. Nếu INSERT bất ngờ thành công hoặc phát sinh loại lỗi khác, test sẽ thất bại và cần điều tra.

### 8.2. Vi phạm UNIQUE – email bị trùng

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name, email)
        VALUES ('Khach hang trung email', 'an@example.test');

        RAISE EXCEPTION 'TEST FAILED: email duplicate was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate email was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. SQLSTATE của unique_violation là 23505. Ràng buộc uq_customers_email ngăn tạo hai khách hàng có cùng email.

### 8.3. Vi phạm NOT NULL – thiếu email

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name)
        VALUES ('Khach hang thieu email');

        RAISE EXCEPTION 'TEST FAILED: NULL email was accepted';
    EXCEPTION
        WHEN not_null_violation THEN
            RAISE NOTICE 'PASS: missing email was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. SQLSTATE là 23502. NOT NULL khác CHECK: nó cấm giá trị SQL NULL; CHECK kiểm tra biểu thức trên giá trị được cung cấp.

### 8.4. Vi phạm CHECK – giá sản phẩm âm

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('BAD-PRICE', 'Gia khong hop le', -100.00, 1);

        RAISE EXCEPTION 'TEST FAILED: negative price was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: negative price was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. SQLSTATE là 23514. ck_products_price_nonnegative bảo đảm unit_price không âm.

### 8.5. Vi phạm CHECK – số lượng bằng 0

~~~sql
DO $lab$
DECLARE
    v_order_id BIGINT;
    v_product_id BIGINT;
BEGIN
    SELECT order_id INTO v_order_id
    FROM db_fundamentals_lab.orders
    WHERE order_no = 'ORD-2026-001';

    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'CB-001';

    BEGIN
        INSERT INTO db_fundamentals_lab.order_items
            (order_id, product_id, quantity, unit_price_at_order)
        VALUES
            (v_order_id, v_product_id, 0, 90000.00);

        RAISE EXCEPTION 'TEST FAILED: zero quantity was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: zero quantity was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. ck_order_items_quantity_positive yêu cầu quantity > 0.

### 8.6. Vi phạm FOREIGN KEY – đơn hàng tham chiếu khách không tồn tại

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.orders
            (order_no, customer_id, status)
        VALUES
            ('ORD-BAD-CUSTOMER', 999999999, 'PENDING');

        RAISE EXCEPTION 'TEST FAILED: unknown customer was accepted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: unknown customer was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. SQLSTATE là 23503. fk_orders_customer yêu cầu customer_id phải có trong customers.

### 8.7. Vi phạm CHECK – trạng thái đơn hàng không hợp lệ

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
BEGIN
    SELECT customer_id INTO v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test';

    BEGIN
        INSERT INTO db_fundamentals_lab.orders
            (order_no, customer_id, status)
        VALUES
            ('ORD-BAD-STATUS', v_customer_id, 'DELIVERED_NOW');

        RAISE EXCEPTION 'TEST FAILED: unknown order status was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: unknown order status was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. ck_orders_status chỉ chấp nhận PENDING, PAID, SHIPPED hoặc CANCELLED.

### 8.8. Vi phạm khóa chính ghép – dòng hàng bị trùng

~~~sql
DO $lab$
DECLARE
    v_order_id BIGINT;
    v_product_id BIGINT;
BEGIN
    SELECT order_id INTO v_order_id
    FROM db_fundamentals_lab.orders
    WHERE order_no = 'ORD-2026-001';

    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'KB-001';

    BEGIN
        INSERT INTO db_fundamentals_lab.order_items
            (order_id, product_id, quantity, unit_price_at_order)
        VALUES
            (v_order_id, v_product_id, 2, 650000.00);

        RAISE EXCEPTION 'TEST FAILED: duplicate order/product pair was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate composite key was rejected';
    END;
END
$lab$;
~~~

Kết quả mong đợi: NOTICE PASS. Cặp order_id/product_id đã tồn tại nên khóa chính ghép pk_order_items từ chối dòng thứ hai.

### 8.9. Vi phạm UNIQUE – SKU bị trùng

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('KB-001', 'Ban phim khac', 500000.00, 5);

        RAISE EXCEPTION 'TEST FAILED: duplicate SKU was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate SKU was rejected';
    END;
END
$lab$;
~~~

### 8.10. Vi phạm CHECK – tên chỉ có khoảng trắng

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name, email)
        VALUES ('   ', 'blank-name@example.test');

        RAISE EXCEPTION 'TEST FAILED: blank name was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: blank name was rejected';
    END;
END
$lab$;
~~~

### 8.11. Vi phạm CHECK – tồn kho âm

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('BAD-STOCK', 'Ton kho am', 1000.00, -1);

        RAISE EXCEPTION 'TEST FAILED: negative stock was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: negative stock was rejected';
    END;
END
$lab$;
~~~

## 9. Thử hành vi xóa theo khóa ngoại

### 9.1. Không thể xóa khách hàng còn đơn hàng

Khóa ngoại orders.customer_id dùng ON DELETE RESTRICT. Test sau phải bị từ chối:

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
BEGIN
    SELECT customer_id INTO v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test';

    BEGIN
        DELETE FROM db_fundamentals_lab.customers
        WHERE customer_id = v_customer_id;

        RAISE EXCEPTION 'TEST FAILED: customer with orders was deleted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: customer with orders cannot be deleted';
    END;
END
$lab$;
~~~

Khách hàng vẫn còn trong bảng. Muốn xóa khách hàng, nghiệp vụ phải quyết định xử lý đơn hàng liên quan như thế nào; không nên tự động xóa lịch sử đơn chỉ để lệnh DELETE thành công.

### 9.2. Xóa đơn hàng sẽ xóa dòng hàng trực thuộc

Để kiểm tra ON DELETE CASCADE, tạo một đơn thử riêng, thêm một dòng hàng rồi xóa đơn. Dùng biến riêng cho khóa khách hàng và khóa đơn hàng để tránh nhầm lẫn:

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
    v_order_id BIGINT;
    v_product_id BIGINT;
    v_remaining_items BIGINT;
BEGIN
    SELECT customer_id INTO STRICT v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'chi@example.test';

    INSERT INTO db_fundamentals_lab.orders
        (order_no, customer_id, status)
    VALUES
        ('ORD-CASCADE-TEST-2', v_customer_id, 'PENDING')
    RETURNING order_id INTO v_order_id;

    SELECT product_id INTO STRICT v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'CB-001';

    INSERT INTO db_fundamentals_lab.order_items
        (order_id, product_id, quantity, unit_price_at_order)
    VALUES
        (v_order_id, v_product_id, 1, 90000.00);

    DELETE FROM db_fundamentals_lab.orders
    WHERE order_id = v_order_id;

    SELECT COUNT(*) INTO v_remaining_items
    FROM db_fundamentals_lab.order_items
    WHERE order_id = v_order_id;

    IF v_remaining_items <> 0 THEN
        RAISE EXCEPTION 'TEST FAILED: child rows remain after deleting order';
    END IF;

    RAISE NOTICE 'PASS: child rows were deleted by ON DELETE CASCADE';
END
$lab$;
~~~

Sau khi chạy test, truy vấn order_items theo order_id vừa tạo không còn dòng nào. Trong ứng dụng, thao tác xóa đơn và xử lý dòng hàng phải tuân theo chính sách lưu trữ/audit của nghiệp vụ.

### 9.3. Không thể xóa sản phẩm còn được tham chiếu

~~~sql
DO $lab$
DECLARE
    v_product_id BIGINT;
BEGIN
    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'KB-001';

    BEGIN
        DELETE FROM db_fundamentals_lab.products
        WHERE product_id = v_product_id;

        RAISE EXCEPTION 'TEST FAILED: referenced product was deleted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: referenced product cannot be deleted';
    END;
END
$lab$;
~~~

## 10. NULL, UNIQUE và CHECK cần hiểu đúng

### 10.1. NULL không giống chuỗi rỗng

- NULL biểu thị không có/không biết giá trị theo ngữ nghĩa cột.
- Chuỗi rỗng là một giá trị văn bản có độ dài bằng 0.
- Chuỗi chỉ có khoảng trắng vẫn là một giá trị văn bản.

Trong schema này, phone cho phép NULL; full_name không cho phép NULL và CHECK loại bỏ chuỗi chỉ có khoảng trắng.

### 10.2. UNIQUE và NULL

Trong PostgreSQL, UNIQUE mặc định xem các giá trị NULL là khác nhau, vì vậy cột nullable có thể chứa nhiều NULL. Từ PostgreSQL 15, nếu nghiệp vụ cần xem NULL là một giá trị trùng, có thể khai báo UNIQUE NULLS NOT DISTINCT. Cú pháp và khả năng này phụ thuộc phiên bản; không áp dụng máy móc cho hệ quản trị khác.

email trong bài vừa NOT NULL vừa UNIQUE, nên quy tắc nhiều NULL không áp dụng cho cột này.

### 10.3. CHECK có thể chấp nhận UNKNOWN

CHECK chỉ từ chối khi biểu thức trả về FALSE. Nếu biểu thức trả về UNKNOWN do một toán hạng là NULL, PostgreSQL vẫn xem CHECK là đạt. Vì vậy quantity được khai báo cả NOT NULL lẫn CHECK (quantity > 0); chỉ có CHECK là chưa đủ để cấm NULL.

### 10.4. CHECK không thay thế FOREIGN KEY

CHECK phù hợp để kiểm tra một hàng, ví dụ giá không âm hoặc số lượng lớn hơn 0. Nó không phải cơ chế để bảo đảm một customer_id tồn tại ở bảng khác; việc đó cần FOREIGN KEY.

Một CHECK cũng không nên được dùng để kiểm tra tồn kho ở bảng products khi INSERT order_items. Quy tắc quantity <= stock_qty phụ thuộc bảng khác và có thể thay đổi đồng thời; cần transaction có khóa/kiểm soát đồng thời, trigger được thiết kế cẩn thận hoặc logic nghiệp vụ phù hợp.

## 11. Thực hành transaction với nhiều thao tác liên quan

### 11.1. Tạo đơn và dòng hàng trong cùng transaction

Một đơn hàng không nên được tạo thành công nếu dòng hàng cần thiết không được ghi. Có thể gom các thao tác vào một transaction:

~~~sql
BEGIN;

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-TX-001', customer_id, 'PENDING', 'Tao trong transaction'
FROM db_fundamentals_lab.customers
WHERE email = 'chi@example.test';

INSERT INTO db_fundamentals_lab.order_items
    (order_id, product_id, quantity, unit_price_at_order)
SELECT
    o.order_id, p.product_id, 2, p.unit_price
FROM db_fundamentals_lab.orders AS o
CROSS JOIN db_fundamentals_lab.products AS p
WHERE o.order_no = 'ORD-TX-001'
  AND p.sku = 'MS-001';

COMMIT;
~~~

Nếu bước thêm dòng hàng lỗi, transaction đang ở trạng thái aborted; cần chạy ROLLBACK. Khi đó đơn hàng vừa tạo cũng bị hoàn tác. Trong ứng dụng, cần kiểm tra mỗi câu INSERT/UPDATE ảnh hưởng đúng số hàng mong đợi trước khi COMMIT.

### 11.2. Thử ROLLBACK

~~~sql
SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';

BEGIN;

UPDATE db_fundamentals_lab.products
SET stock_qty = stock_qty - 1
WHERE sku = 'KB-001'
  AND stock_qty > 0;

SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';

ROLLBACK;

SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';
~~~

Giá trị stock_qty sau ROLLBACK phải trở về giá trị trước transaction. Điều này cho thấy thay đổi chưa COMMIT có thể được hoàn tác.

### 11.3. Cập nhật tồn kho an toàn khi có nhiều request

Nếu nhiều giao dịch cùng mua một sản phẩm, thao tác đọc tồn kho rồi cập nhật tách rời có thể gây race condition. Có thể dùng một câu UPDATE có điều kiện:

~~~sql
UPDATE db_fundamentals_lab.products
SET stock_qty = stock_qty - 2
WHERE sku = 'KB-001'
  AND stock_qty >= 2
RETURNING product_id, stock_qty;
~~~

Nếu trả về một hàng, hai sản phẩm đã được trừ kho. Nếu không trả về hàng, SKU không tồn tại hoặc tồn kho không đủ; ứng dụng phải phân biệt hai trường hợp nếu nghiệp vụ cần. Khi thao tác này thuộc quy trình tạo đơn, nó phải nằm trong cùng transaction với việc ghi orders và order_items. Nếu bất kỳ bước nào thất bại, rollback toàn bộ.

Đây là mẫu cập nhật có điều kiện giúp DBMS kiểm tra và thay đổi tồn kho trong một statement. Với quy trình phức tạp hơn, có thể khóa hàng bằng SELECT ... FOR UPDATE và thực hiện các bước tiếp theo trong transaction.

## 12. Xem lại cấu trúc và ràng buộc trong PostgreSQL

### 12.1. Xem các cột và kiểu dữ liệu

~~~sql
SELECT
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default,
    is_identity,
    identity_generation
FROM information_schema.columns
WHERE table_schema = 'db_fundamentals_lab'
ORDER BY table_name, ordinal_position;
~~~

Quan sát cột nào NOT NULL, cột nào nullable và cột nào có DEFAULT/identity.

### 12.2. Xem định nghĩa constraint

~~~sql
SELECT
    t.relname AS table_name,
    c.conname AS constraint_name,
    CASE c.contype
        WHEN 'p' THEN 'PRIMARY KEY'
        WHEN 'f' THEN 'FOREIGN KEY'
        WHEN 'u' THEN 'UNIQUE'
        WHEN 'c' THEN 'CHECK'
        WHEN 'x' THEN 'EXCLUSION'
        ELSE c.contype::TEXT
    END AS constraint_type,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint AS c
JOIN pg_class AS t
    ON t.oid = c.conrelid
JOIN pg_namespace AS n
    ON n.oid = t.relnamespace
WHERE n.nspname = 'db_fundamentals_lab'
ORDER BY t.relname, c.conname;
~~~

Các mã contype thường gặp trong PostgreSQL: p là primary key, f là foreign key, u là unique, c là check và x là exclusion constraint.

### 12.3. Xem index

~~~sql
SELECT
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'db_fundamentals_lab'
ORDER BY tablename, indexname;
~~~

Xác định index nào được tạo tự động bởi PRIMARY KEY/UNIQUE và index nào được tạo chủ động cho foreign key/query pattern.

### 12.4. Quan sát kế hoạch truy vấn

~~~sql
EXPLAIN
SELECT order_id, order_no, status
FROM db_fundamentals_lab.orders
WHERE customer_id = (
    SELECT customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test'
);
~~~

EXPLAIN hiển thị kế hoạch dự kiến. Với bảng mẫu rất nhỏ, PostgreSQL có thể chọn sequential scan thay vì index scan vì đọc toàn bảng rẻ hơn; điều đó không chứng minh index vô dụng. Dùng dữ liệu đủ lớn và EXPLAIN (ANALYZE, BUFFERS) trong môi trường thử nghiệm để so sánh chi phí thực tế. EXPLAIN ANALYZE thực thi câu lệnh; cần đặc biệt cẩn thận với câu UPDATE/DELETE.

## 13. Đọc lỗi và xử lý sự cố trong bài lab

| SQLSTATE | Tên lỗi PostgreSQL | Nguyên nhân thường gặp trong bài |
|---|---|---|
| 23502 | not_null_violation | Bỏ qua email hoặc quantity bắt buộc |
| 23503 | foreign_key_violation | Tham chiếu customer/order/product không tồn tại hoặc xóa hàng đang được tham chiếu |
| 23505 | unique_violation | Email, SKU, order_no hoặc khóa ghép bị trùng |
| 23514 | check_violation | Giá âm, tồn kho âm, quantity không dương hoặc status không hợp lệ |
| 22P02 | invalid_text_representation | Chuyển chuỗi không hợp lệ sang kiểu số/boolean |
| 22003 | numeric_value_out_of_range | Giá trị vượt phạm vi kiểu số đã khai báo |

Khi gặp lỗi:

1. Đọc SQLSTATE và tên constraint trong thông báo.
2. Xác định bảng/cột hoặc hàng bị ảnh hưởng.
3. Kiểm tra dữ liệu đầu vào và quy tắc nghiệp vụ.
4. Không xóa constraint chỉ để INSERT thành công.
5. Sửa dữ liệu hoặc câu lệnh rồi chạy lại trong transaction sạch.
6. Nếu transaction đã aborted, ROLLBACK trước khi tiếp tục.

Thông báo lỗi có thể khác nhau theo phiên bản, driver và công cụ. SQLSTATE là mã ổn định hơn văn bản lỗi để ứng dụng phân loại tình huống.

## 14. Bài tập mở rộng

Thực hiện các yêu cầu sau trong schema db_fundamentals_lab:

1. Thêm bảng categories với category_id làm PRIMARY KEY và category_name có UNIQUE, NOT NULL.
2. Thêm category_id vào products làm FOREIGN KEY tham chiếu categories. Chọn hành vi ON DELETE phù hợp và giải thích.
3. Thêm một category tên 'Phu kien' và gán cho các sản phẩm KB-001, MS-001, CB-001.
4. Viết truy vấn liệt kê category, số sản phẩm và tổng tồn kho.
5. Thử thêm hai category cùng tên và giải thích lỗi.
6. Thử xóa category đang có sản phẩm và quan sát hành vi khóa ngoại.
7. Tạo một sản phẩm với stock_qty bỏ qua để kiểm tra DEFAULT 0.
8. Tạo một khách hàng có phone NULL và xác nhận INSERT thành công.
9. Viết truy vấn tìm khách hàng chưa có đơn hàng.
10. Viết truy vấn tìm sản phẩm chưa từng xuất hiện trong order_items.
11. Thử thay đổi giá sản phẩm MS-001 rồi kiểm tra tổng tiền lịch sử ORD-2026-003 có thay đổi không.
12. Thiết kế transaction tạo đơn, thêm dòng hàng và trừ tồn kho; nếu tồn kho không đủ, toàn bộ thao tác phải rollback.

### Gợi ý kiểm tra kết quả

- PRIMARY KEY và UNIQUE ngăn trùng định danh/category name.
- FOREIGN KEY ngăn sản phẩm tham chiếu category không tồn tại.
- ON DELETE RESTRICT giữ category đang được sử dụng.
- DEFAULT 0 được áp dụng khi INSERT bỏ qua stock_qty.
- phone NULL hợp lệ vì cột không khai báo NOT NULL.
- LEFT JOIN kết hợp điều kiện IS NULL tìm thực thể chưa có quan hệ.
- unit_price_at_order giữ giá lịch sử khi products.unit_price thay đổi.
- Transaction phải kiểm tra số hàng UPDATE tồn kho trước khi COMMIT.

## 15. Câu hỏi tự kiểm tra và đáp án

### Câu 1. Vì sao customers.customer_id cần PRIMARY KEY?

**Đáp án:** để mỗi khách hàng có định danh duy nhất, không NULL và được bảng khác tham chiếu ổn định.

### Câu 2. UNIQUE khác PRIMARY KEY ở điểm nào?

**Đáp án:** một bảng chỉ có một PRIMARY KEY (có thể gồm nhiều cột), còn có thể có nhiều UNIQUE constraint. PRIMARY KEY luôn NOT NULL; UNIQUE mặc định có semantics riêng với NULL theo DBMS.

### Câu 3. Vì sao orders.customer_id vừa NOT NULL vừa FOREIGN KEY?

**Đáp án:** FOREIGN KEY bảo đảm giá trị nếu có thì phải tham chiếu khách hàng tồn tại; NOT NULL bảo đảm đơn hàng bắt buộc phải thuộc một khách hàng.

### Câu 4. Vì sao quantity cần cả NOT NULL và CHECK?

**Đáp án:** CHECK (quantity > 0) có thể cho qua biểu thức UNKNOWN khi quantity là NULL. NOT NULL loại bỏ trường hợp đó.

### Câu 5. Vì sao không lưu tổng tiền vào orders.total_amount trong bài này?

**Đáp án:** tổng tiền được tính từ quantity và unit_price_at_order ở order_items qua view, tránh lưu trùng giá trị dẫn xuất và nguy cơ lệch khi cập nhật dòng hàng. Hệ thống thực tế có thể lưu snapshot tổng tiền vì lý do hiệu năng/audit nhưng phải có quy tắc đồng bộ.

### Câu 6. Vì sao order_items có khóa chính ghép?

**Đáp án:** để mỗi sản phẩm chỉ có một dòng trong một đơn theo quy tắc bài tập. Khóa ghép cũng chính là hai khóa ngoại tạo nên quan hệ nhiều-nhiều giữa orders và products.

### Câu 7. ON DELETE CASCADE có phù hợp với mọi khóa ngoại không?

**Đáp án:** không. Chỉ dùng khi vòng đời hàng con phụ thuộc hàng cha và việc xóa hàng cha được phép xóa hàng con. Không nên cascade từ customers sang orders nếu cần giữ lịch sử giao dịch.

### Câu 8. Vì sao index trên cột foreign key có thể cần thiết?

**Đáp án:** giúp JOIN và truy vấn lọc theo khóa tham chiếu hiệu quả hơn; đồng thời hỗ trợ DBMS kiểm tra một số thao tác xóa/cập nhật hàng cha. PostgreSQL không tự tạo index cho cột tham chiếu trong mọi trường hợp.

### Câu 9. Vì sao một dòng INSERT có thể thất bại dù cú pháp SQL đúng?

**Đáp án:** dữ liệu có thể vi phạm NOT NULL, UNIQUE, CHECK hoặc FOREIGN KEY. Cú pháp hợp lệ không đồng nghĩa dữ liệu hợp lệ.

### Câu 10. Khi transaction đã aborted do lỗi, vì sao cần ROLLBACK?

**Đáp án:** PostgreSQL không cho tiếp tục các câu lệnh thông thường trong transaction đang lỗi. ROLLBACK kết thúc transaction và giải phóng trạng thái lỗi.

### Câu 11. Nếu giá products.unit_price thay đổi, vì sao order_items.unit_price_at_order không nên tự đổi?

**Đáp án:** nó là giá đã thỏa thuận tại thời điểm mua, cần giữ để lịch sử đơn hàng và tổng tiền cũ không thay đổi.

### Câu 12. CHECK có thể bảo đảm tồn kho đủ khi tạo dòng hàng không?

**Đáp án:** không phù hợp để kiểm tra dữ liệu ở bảng khác và không giải quyết race condition. Cần transaction với UPDATE có điều kiện hoặc khóa hàng, sau đó commit/rollback toàn bộ quy trình.

## 16. Tổng kết và checklist hoàn thành

Một bài lab đạt yêu cầu khi:

- [ ] Schema db_fundamentals_lab và bốn bảng đã được tạo.
- [ ] PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, CHECK và DEFAULT đã được khai báo.
- [ ] Index cần thiết đã được tạo và giải thích.
- [ ] Dữ liệu mẫu gồm 3 khách hàng, 4 sản phẩm, 3 đơn hàng và 5 dòng hàng.
- [ ] Truy vấn JOIN và view tổng hợp trả về kết quả mong đợi.
- [ ] Test UNIQUE, NOT NULL, CHECK và FOREIGN KEY bị từ chối đúng loại.
- [ ] Test khóa chính ghép và hành vi DELETE RESTRICT/CASCADE chạy đúng.
- [ ] Đã thử COMMIT/ROLLBACK và giải thích tính atomicity.
- [ ] Đã truy vấn catalog để xem constraint và index.
- [ ] Đã trả lời câu hỏi về NULL, giá lịch sử và giới hạn CHECK.

Điều cần ghi nhớ: cấu trúc bảng mô tả cách dữ liệu được tổ chức; khóa xác định và liên kết hàng; ràng buộc bảo vệ quy tắc toàn vẹn; transaction gom nhiều thay đổi thành một đơn vị; index hỗ trợ truy cập. Thực hành cố ý tạo dữ liệu sai giúp xác nhận DBMS đang bảo vệ những quy tắc đó như thế nào.

## 17. Tài liệu tham khảo

1. [PostgreSQL – CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html): tạo bảng, kiểu dữ liệu và constraint.
2. [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK và NOT NULL.
3. [PostgreSQL – Data Types](https://www.postgresql.org/docs/current/datatype.html): các kiểu dữ liệu PostgreSQL.
4. [PostgreSQL – INSERT](https://www.postgresql.org/docs/current/sql-insert.html): nạp dữ liệu và RETURNING.
5. [PostgreSQL – Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): BEGIN, COMMIT và ROLLBACK.
6. [PostgreSQL – System Catalogs](https://www.postgresql.org/docs/current/catalogs.html): tra cứu metadata của database.
