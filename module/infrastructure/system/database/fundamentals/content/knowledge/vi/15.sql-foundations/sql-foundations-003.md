# CREATE, ALTER và DROP: hình thành và thay đổi cấu trúc

Một hệ thống bán hàng bắt đầu bằng hai bảng **Khách hàng** và **Sản phẩm**. Khi phát triển, hệ thống cần thêm **Đơn hàng**, liên kết đơn với khách, đặt ràng buộc số lượng dương, tạo chỉ mục phục vụ danh sách đơn mới nhất. Vài tháng sau, nghiệp vụ yêu cầu thêm nguồn đặt hàng (web/cửa hàng), đổi độ dài tên sản phẩm và ngừng sử dụng một báo cáo cũ.

Các thay đổi này liên quan đến **cấu trúc cơ sở dữ liệu**, không chỉ nội dung các hàng. Trong SQL, ba nhóm lệnh nền tảng là:

- `CREATE`: tạo đối tượng mới như bảng, lược đồ (schema), chỉ mục hoặc khung nhìn (view).
- `ALTER`: thay đổi định nghĩa của đối tượng đã tồn tại.
- `DROP`: loại bỏ định nghĩa đối tượng khỏi cơ sở dữ liệu, thường kéo theo mất dữ liệu được lưu trong đối tượng đó.

Đây là những lệnh **DDL (Data Definition Language)**, dùng để thiết kế và tiến hóa lược đồ dữ liệu. Chúng ảnh hưởng trực tiếp đến khóa, ràng buộc toàn vẹn, khả năng thực thi truy vấn, giao dịch, quyền truy cập và vận hành hệ quản trị.

Bài học thuộc chương **Nền tảng SQL** của module cơ sở dữ liệu nền tảng. Ta sẽ dùng ví dụ một cửa hàng trực tuyến, đi từ **thiết kế ban đầu**, **thêm yêu cầu mới** đến **tháo bỏ cấu trúc không còn dùng**. Cú pháp chi tiết được gắn với **PostgreSQL**, đồng thời đối chiếu các điểm khác biệt quan trọng ở những DBMS khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `CREATE`, `ALTER` và `DROP` và phân biệt chúng với `SELECT`, `INSERT`, `UPDATE`, `DELETE`.
- Tạo bảng có kiểu dữ liệu, `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK` và `DEFAULT`.
- Tạo chỉ mục và view, biết hai đối tượng này phục vụ mục đích khác với bảng.
- Thêm, đổi tên, thay kiểu, đặt mặc định và loại bỏ cột hoặc ràng buộc bằng `ALTER TABLE`.
- Đánh giá rủi ro của `DROP`, quan hệ phụ thuộc, `IF EXISTS`, `RESTRICT` và `CASCADE`.
- Giải thích vì sao một thay đổi lược đồ có thể làm hỏng dữ liệu cũ, câu SQL, API hoặc ứng dụng đang chạy.
- Lập kế hoạch **migration** từng bước có kiểm tra dữ liệu, tương thích phiên bản và khả năng khôi phục.

## 2. DDL là gì? Phân biệt cấu trúc với dữ liệu

Trong SQL, các câu lệnh thường được nhóm theo mục đích:

| Nhóm thường gọi | Vai trò | Ví dụ |
|---|---|---|
| **DDL** | Định nghĩa và thay đổi cấu trúc đối tượng. | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`. |
| **DML** | Chèn, sửa và xóa hàng dữ liệu. | `INSERT`, `UPDATE`, `DELETE`. |
| **Truy vấn dữ liệu** | Đọc, kết hợp, lọc và tổng hợp hàng. | `SELECT`, `JOIN`, `GROUP BY`. |
| **Điều khiển giao dịch** | Xác nhận hoặc quay lui thay đổi theo khả năng DBMS. | `BEGIN`, `COMMIT`, `ROLLBACK`. |
| **Quản lý quyền** | Cấp hoặc thu hồi quyền trên đối tượng. | `GRANT`, `REVOKE`. |

Các nhãn nhóm là cách phân loại phổ biến để học, không phải một hợp đồng cú pháp giống hệt mọi hệ quản trị.

Hãy so sánh:

```sql
-- Đổi dữ liệu một hàng hiện có:
UPDATE products
SET product_name = 'Bình giữ nhiệt 750 ml'
WHERE product_id = 101;

-- Thay định nghĩa của bảng (PostgreSQL):
ALTER TABLE products
ADD COLUMN description TEXT;
```

Lệnh `UPDATE` đổi **giá trị** trong cột đã tồn tại; `ALTER TABLE` thêm **một cột vào lược đồ**. Trong thực tế, một migration có thể cần kết hợp cả DDL lẫn DML: **thêm cột**, **điền dữ liệu lịch sử**, rồi **siết ràng buộc**.

Ba từ khóa quan trọng nhất cần nhớ:

| Lệnh | Đối tượng đã tồn tại? | Thay đổi bản chất |
|---|---|---|
| `CREATE` | Thông thường chưa có. | Tạo cấu trúc mới. |
| `ALTER` | Phải có đối tượng cần sửa. | Chỉnh cấu trúc đang có. |
| `DROP` | Có đối tượng cần loại bỏ, trừ khi dùng điều kiện tương ứng. | Xóa định nghĩa đối tượng; dữ liệu và phụ thuộc có thể mất hoặc bị ảnh hưởng. |

**DDL không đồng nghĩa với “lệnh không làm mất dữ liệu”.** `DROP TABLE` có thể loại bỏ cả cấu trúc lẫn dữ liệu. `ALTER TABLE DROP COLUMN` có thể xóa hẳn giá trị đã lưu trong cột. Thay kiểu cột cũng có thể phải chuyển đổi dữ liệu và bị lỗi.

## 3. Chuẩn bị ví dụ: từ nhu cầu nghiệp vụ đến lược đồ

Cửa hàng muốn lưu:

1. **Khách hàng (Customer)**: mã khách duy nhất, tên, email liên hệ.
2. **Sản phẩm (Product)**: SKU duy nhất, tên, đơn giá hiện tại và trạng thái đang kinh doanh.
3. **Đơn hàng (Order)**: thuộc đúng một khách, có trạng thái và thời điểm tạo.
4. **Dòng đơn (Order Item)**: thuộc đúng một đơn và một sản phẩm, chứa số lượng, đơn giá đã chốt.

Một khách có thể có nhiều đơn; một đơn có nhiều dòng; một sản phẩm có thể nằm trong nhiều dòng đơn khác nhau.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "xuất hiện trong"
    CUSTOMERS {
        bigint customer_id PK
        string customer_code UK
        string full_name
        string email
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
        boolean is_active
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string status
        datetime created_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price_at_order
    }
```

Sơ đồ mô tả ý nghĩa dữ liệu; **DDL hiện thực hóa nó thành bảng và ràng buộc**. Một đường nối trên ERD không thay thế cho `FOREIGN KEY` trong DBMS.

### 3.1. Quy ước của các ví dụ

Các đoạn SQL chính trong bài dùng **PostgreSQL**, một DBMS quan hệ hỗ trợ lệnh tạo bảng, ràng buộc, chỉ mục và DDL giao dịch.

- Ví dụ dùng schema riêng `shop_lab` để tách thực hành khỏi bảng ứng dụng khác.
- Cột ID dùng `BIGINT GENERATED ALWAYS AS IDENTITY` để PostgreSQL cấp giá trị tự động.
- Thời điểm tạo đơn dùng `TIMESTAMPTZ` (thời điểm có thông tin múi giờ theo cách PostgreSQL quản lý).
- `NUMERIC(12,2)` dùng cho đơn giá **minh họa**, không áp dụng mặc định cho mọi loại tiền tệ.
- Các câu lệnh cố tình gây lỗi hoặc xóa đối tượng chỉ nên chạy trên **môi trường thử nghiệm có thể tạo lại**.

Ví dụ **không phải** bản thiết kế hoàn chỉnh cho thanh toán, tồn kho, khuyến mại hoặc hóa đơn. Ta tập trung vào cách hình thành và thay đổi cấu trúc.

## 4. CREATE: tạo lược đồ và bảng

### 4.1. CREATE SCHEMA: đặt đối tượng vào không gian tên

PostgreSQL cho phép tạo schema để nhóm đối tượng:

```sql
-- PostgreSQL: tạo trong database học tập.
CREATE SCHEMA shop_lab;
```

Một database có thể có nhiều schema. Trong ví dụ, `shop_lab.customers` nghĩa là bảng `customers` thuộc schema `shop_lab`. Tên đầy đủ này giúp tránh nhập nhằng khi nhiều schema có bảng cùng tên.

**Schema không đồng nghĩa database.** `CREATE SCHEMA` không tạo ra một máy chủ hay database độc lập. Phạm vi quyền, sở hữu và cách truy cập đối tượng tùy DBMS; cũng không nên dựa vào `search_path` tùy ý khi thao tác ở môi trường quan trọng.

### 4.2. CREATE TABLE: định nghĩa cột và ràng buộc

Tạo bảng khách hàng:

```sql
-- PostgreSQL
CREATE TABLE shop_lab.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL,
    email VARCHAR(254)
);
```

Phân tích:

- `customer_id BIGINT`: cột số nguyên 64 bit theo cách PostgreSQL biểu diễn.
- `GENERATED ALWAYS AS IDENTITY`: DBMS quản lý việc sinh giá trị ID; không nên tùy tiện tự nhập ID vào cột này.
- `PRIMARY KEY`: khóa chính, vừa duy nhất vừa không `NULL`.
- `customer_code VARCHAR(40) NOT NULL UNIQUE`: mã khách bắt buộc, không trùng theo quy tắc so sánh của cột.
- `full_name` bắt buộc có giá trị.
- `email` không khai báo `NOT NULL`, nên có thể `NULL` theo thiết kế minh họa.

**Không nhất thiết chọn email làm khóa chính.** Email có thể thay đổi; dùng `customer_id` làm định danh ổn định và `customer_code` là mã nghiệp vụ với ràng buộc riêng giúp phân biệt hai mục đích.

Tạo bảng sản phẩm:

```sql
CREATE TABLE shop_lab.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

Cột `current_price` không được âm nhờ `CHECK`. Cột `is_active` có **giá trị mặc định** là `TRUE` khi thao tác `INSERT` bỏ qua cột này theo ngữ nghĩa `DEFAULT`.

**`DEFAULT` không có nghĩa cột sẽ không bao giờ `NULL`.** Nếu một cột cho phép `NULL` và ứng dụng chèn `NULL` một cách tường minh, default thông thường không thay giá trị đó. Với `is_active`, `NOT NULL` còn ngăn `NULL`.

### 4.3. Khóa ngoại phải trỏ tới một khóa hợp lệ

Tạo bảng đơn hàng:

```sql
CREATE TABLE shop_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customers
        FOREIGN KEY (customer_id)
        REFERENCES shop_lab.customers(customer_id)
);
```

Ràng buộc `fk_orders_customers` yêu cầu mỗi giá trị `customer_id` khác `NULL` trong đơn phải tham chiếu một khách tồn tại; `NOT NULL` đồng thời ngăn đơn thiếu khách.

Tạo bảng dòng đơn:

```sql
CREATE TABLE shop_lab.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES shop_lab.orders(order_id),
    FOREIGN KEY (product_id)
        REFERENCES shop_lab.products(product_id)
);
```

Ở đây:

- Khóa chính **kết hợp** `(order_id, line_no)` bảo đảm một đơn không có hai dòng trùng số dòng.
- `line_no` có thể là 1 ở nhiều đơn khác nhau; chỉ cặp `(order_id, line_no)` phải duy nhất.
- `product_id` bảo đảm sản phẩm được tham chiếu tồn tại.
- `quantity > 0` ngăn số lượng bằng 0 hoặc âm.
- `unit_price_at_order` giữ giá của dòng tại thời điểm đặt, không phụ thuộc `current_price` thay đổi sau đó.

**Chưa có gì trong DDL bắt buộc mọi đơn đều có ít nhất một dòng.** `FOREIGN KEY` từ bảng con tới cha ngăn con tham chiếu sai cha, không tự yêu cầu mỗi cha phải có con. Nghiệp vụ “đơn xác nhận phải có dòng hàng” cần xử lý riêng.

### 4.4. Kiểu dữ liệu và tính toàn vẹn cần được chọn cùng nhau

| Thuộc tính | Kiểu minh họa | Ràng buộc | Lý do |
|---|---|---|---|
| `customer_id` | `BIGINT` | `PRIMARY KEY`, identity | Định danh kỹ thuật. |
| `customer_code` | `VARCHAR(40)` | `NOT NULL UNIQUE` | Mã nghiệp vụ. |
| `sku` | `VARCHAR(50)` | `NOT NULL UNIQUE` | Mã hàng không trùng. |
| `current_price` | `NUMERIC(12,2)` | `NOT NULL CHECK (>= 0)` | Tiền không âm theo quy tắc ví dụ. |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Trạng thái có giá trị mặc định. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | Thời điểm tạo đơn. |
| `quantity` | `INTEGER` | `NOT NULL CHECK (> 0)` | Số lượng nguyên dương. |

Lưu ý hai vấn đề:

1. Trong logic SQL ba giá trị, `CHECK (quantity > 0)` **không tự cấm `NULL`** khi điều kiện thành `UNKNOWN`. Vì thế, nếu số lượng bắt buộc thì cần **cả `NOT NULL` và `CHECK`**.
2. Ràng buộc `UNIQUE` đối với cột cho phép `NULL` có hành vi khác giữa DBMS và cấu hình. Mã nghiệp vụ bắt buộc nên khai báo rõ `NOT NULL` nếu không chấp nhận thiếu mã.

## 5. CREATE có thể tạo những đối tượng nào khác?

`CREATE` không chỉ dành cho bảng. Trong PostgreSQL và nhiều DBMS, nó còn dùng cho schema, view, index, sequence, function... nhưng cú pháp và phạm vi khác nhau.

### 5.1. CREATE INDEX: tạo đường truy cập cho truy vấn

Ứng dụng thường hiển thị 20 đơn mới nhất của một khách:

```sql
SELECT order_id, status, created_at
FROM shop_lab.orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Một chỉ mục ứng viên trên PostgreSQL:

```sql
CREATE INDEX idx_orders_customer_created
ON shop_lab.orders (customer_id, created_at DESC, order_id DESC);
```

Ý nghĩa thứ tự cột:

1. `customer_id` giúp giới hạn theo khách.
2. `created_at DESC` phục vụ sắp theo thời gian mới nhất.
3. `order_id DESC` giúp có thứ tự xác định khi nhiều đơn cùng thời điểm.

**Chỉ mục không phải khóa ngoại.** Một chỉ mục thường chỉ giúp truy cập/so sánh dữ liệu hiệu quả; nó không tự tạo quan hệ hợp lệ giữa hai bảng. `UNIQUE INDEX` có thể thực thi tính duy nhất theo cơ chế DBMS, nhưng không nên đồng nhất mọi chi tiết quản lý `UNIQUE` constraint và index giữa các sản phẩm.

Chỉ mục cũng có **chi phí**: tốn dung lượng và cần cập nhật khi thêm, sửa, xóa hàng. Không tạo chỉ mục cho mọi cột chỉ vì có thể viết `WHERE` trên cột đó.

### 5.2. CREATE VIEW: định nghĩa một truy vấn có tên

Một view thông thường là **truy vấn được lưu như một đối tượng lược đồ**, không phải mặc định là bản sao vật lý của dữ liệu:

```sql
CREATE VIEW shop_lab.order_line_counts AS
SELECT o.order_id,
       o.customer_id,
       o.status,
       COUNT(oi.line_no) AS line_count
FROM shop_lab.orders AS o
LEFT JOIN shop_lab.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.customer_id, o.status;
```

Truy vấn view:

```sql
SELECT order_id, line_count
FROM shop_lab.order_line_counts
WHERE customer_id = :customer_id;
```

`LEFT JOIN` giữ cả những đơn chưa có dòng; `COUNT(oi.line_no)` trả `0` với đơn không có dòng. Nếu dùng `COUNT(*)` trực tiếp sau `LEFT JOIN`, một đơn không có dòng vẫn có thể bị đếm thành 1 do hàng kết quả bảo toàn phía trái.

**View khác materialized view.** Materialized view hoặc bảng tổng hợp có thể lưu kết quả ở dạng vật lý theo DBMS và cần cơ chế làm mới, không tự cập nhật giống một view truy vấn thông thường.

### 5.3. CREATE TABLE AS không thay thế CREATE TABLE có ràng buộc

PostgreSQL hỗ trợ:

```sql
-- Mẫu minh họa: tạo bảng thử từ kết quả SELECT.
CREATE TABLE shop_lab.active_products_copy AS
SELECT product_id, sku, product_name, current_price
FROM shop_lab.products
WHERE is_active = TRUE;
```

Đây là cách tạo bảng từ một truy vấn, hữu ích cho một số thao tác thử nghiệm hoặc xử lý dữ liệu. Nhưng **đừng giả định mọi khóa chính, khóa ngoại, CHECK, DEFAULT và chỉ mục của bảng nguồn được sao chép** vào bảng đích. Nếu bảng mới là một bảng nghiệp vụ dài hạn, phải định nghĩa lại chính xác các ràng buộc cần bảo vệ.

Trong ví dụ, `active_products_copy` là bảng tách biệt, **không tự đồng bộ** khi `products` có dữ liệu mới.

## 6. Tạo dữ liệu mẫu để xác nhận cấu trúc

Sau khi chạy các `CREATE TABLE` thành công, có thể nhập dữ liệu minh họa vào database thử:

```sql
INSERT INTO shop_lab.customers (customer_code, full_name, email)
VALUES ('KH-001', 'Nguyễn Minh An', 'an@example.test');

INSERT INTO shop_lab.products (sku, product_name, current_price)
VALUES
    ('SP-001', 'Bình giữ nhiệt', 250000.00),
    ('SP-002', 'Túi giữ nhiệt', 180000.00);
```

Để tạo đơn mà không cần đoán ID vừa được sinh, trên PostgreSQL có thể dùng `INSERT ... RETURNING`:

```sql
INSERT INTO shop_lab.orders (customer_id, status)
SELECT customer_id, 'DRAFT'
FROM shop_lab.customers
WHERE customer_code = 'KH-001'
RETURNING order_id;
```

Giả sử nhận `order_id = 1` trong môi trường học tập mới. Khi đó có thể chèn dòng hàng bằng ID thực tế vừa nhận, lấy `product_id` qua SKU:

```sql
-- Giả định :new_order_id là ID trả về bởi RETURNING.
INSERT INTO shop_lab.order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
SELECT :new_order_id, 1, product_id, 2, current_price
FROM shop_lab.products
WHERE sku = 'SP-001';
```

Ví dụ ở đây minh họa **cách FK buộc dòng đơn trỏ tới một đơn và một sản phẩm đã tồn tại**. Hệ thống sản xuất còn phải xác thực giá được chấp nhận, tồn kho, quyền và giao dịch. Không nên lấy `current_price` bất kỳ thời điểm nào làm giá đã chốt mà không có chính sách chốt giá.

Các thử nghiệm cần kết quả kỳ vọng rõ ràng:

| Thử nghiệm | Kết quả mong đợi | Cơ chế |
|---|---|---|
| Chèn hai khách cùng `customer_code` | Bị từ chối. | `UNIQUE` |
| Chèn đơn cho `customer_id` không có trong bảng khách | Bị từ chối. | `FOREIGN KEY` |
| Chèn dòng hàng `quantity = 0` | Bị từ chối. | `CHECK` |
| Chèn hai dòng cùng cặp `(order_id, line_no)` | Bị từ chối. | Khóa chính kết hợp |
| Không truyền `is_active` khi chèn sản phẩm | Được gán `TRUE`. | `DEFAULT` |
| Chèn email `NULL` ở bảng khách | Được phép theo schema mẫu. | Cột không có `NOT NULL` |

Hãy thực hiện các ca **cố ý gây lỗi trong giao dịch thử nghiệm độc lập**. Một lỗi ràng buộc có thể khiến giao dịch đang mở ở PostgreSQL phải rollback trước khi tiếp tục; đừng để ca âm tính làm sai kết quả các ca sau.

## 7. ALTER TABLE: thay cấu trúc khi nghiệp vụ phát triển

Sau ba tháng vận hành, cửa hàng cần biết đơn đến từ **website**, **cửa hàng tại quầy** hay được nhập từ hệ thống cũ. Nhóm phát triển muốn thêm `source_channel` vào `orders`.

### 7.1. ADD COLUMN: thêm thuộc tính mới

```sql
-- PostgreSQL
ALTER TABLE shop_lab.orders
ADD COLUMN source_channel VARCHAR(20);
```

Cột mới mặc định **cho phép `NULL`** vì chưa có `NOT NULL`. Với những hàng cũ, giá trị mới chưa được cung cấp thường là `NULL`; ứng dụng phải xác định cách điền dữ liệu lịch sử.

Cách làm đơn giản trên một bộ dữ liệu thử nhỏ:

```sql
UPDATE shop_lab.orders
SET source_channel = 'LEGACY'
WHERE source_channel IS NULL;
```

Nhưng `LEGACY` phải là một **giá trị có ý nghĩa nghiệp vụ**. Nếu không biết đơn cũ được đặt từ đâu, ghi `LEGACY` có thể có nghĩa “đơn nhập trước lúc triển khai tính năng” chứ **không chứng minh** nó đến từ một kênh bán hàng cụ thể.

Với bảng lớn, câu `UPDATE` toàn bảng có thể tạo nhiều bản ghi thay đổi, khóa, log, độ trễ sao chép và áp lực I/O. Migration sản xuất thường cần backfill theo lô, theo dõi tiến độ và có kế hoạch rollback.

### 7.2. ALTER COLUMN SET NOT NULL: tăng yêu cầu dữ liệu

Sau khi các hàng cũ đã có giá trị hợp lệ và **mọi luồng tạo đơn mới cũng đang ghi `source_channel`**, có thể siết quy tắc:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel SET NOT NULL;
```

**Không nên thêm `NOT NULL` ngay khi bảng có hàng cũ chưa được điền**, nếu việc kiểm tra không đạt. Trên bảng lớn, xác minh cột không còn `NULL` có thể cần tài nguyên đáng kể; chi tiết thời gian khóa phụ thuộc DBMS và phiên bản.

Để kiểm tra trước:

```sql
SELECT COUNT(*) AS missing_source_channel
FROM shop_lab.orders
WHERE source_channel IS NULL;
```

Chỉ khi kết quả **0** và ứng dụng có cơ chế ngăn tạo `NULL` mới, việc đặt `NOT NULL` mới đáp ứng đúng kỳ vọng.

### 7.3. ADD CONSTRAINT: thêm quy tắc giá trị

Có thể giới hạn giá trị cho kênh đặt hàng:

```sql
ALTER TABLE shop_lab.orders
ADD CONSTRAINT chk_orders_source_channel
CHECK (source_channel IN ('WEB', 'STORE', 'LEGACY'));
```

Ràng buộc `CHECK` xác nhận những giá trị đã được khai báo. Vì cột đã `NOT NULL`, giá trị thiếu không còn được phép. Nếu trước đó cột vẫn cho `NULL`, `CHECK (source_channel IN (...))` có thể trả `UNKNOWN` với `NULL` và **không tự chặn NULL** theo ngữ nghĩa `CHECK` của SQL.

**Lưu ý:** ràng buộc mới có thể cần kiểm tra dữ liệu hiện có. Nếu bảng chứa `source_channel = 'MOBILE'` nhưng danh sách chưa có `MOBILE`, việc thêm `CHECK` sẽ thất bại. Lúc này phải quyết định giá trị `MOBILE` là dữ liệu sai hay mô hình enum/list đang thiếu giá trị hợp lệ, thay vì sửa dữ liệu hàng loạt theo cảm tính.

### 7.4. ALTER COLUMN SET DEFAULT: đặt giá trị cho các lệnh INSERT tương lai

Nếu tất cả đơn mới không ghi rõ kênh đều được tạo bởi website theo hợp đồng API, có thể đặt:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel SET DEFAULT 'WEB';
```

**DEFAULT thường chỉ áp dụng cho việc ghi mới khi không cung cấp giá trị**, không phải phép lấp đầy dữ liệu cũ đã `NULL`. Nó cũng không đồng nghĩa mọi đơn tương lai nhất thiết đến từ website; các API cửa hàng phải ghi `STORE` một cách tường minh.

Để bỏ giá trị mặc định:

```sql
ALTER TABLE shop_lab.orders
ALTER COLUMN source_channel DROP DEFAULT;
```

Đặt `DEFAULT` sai có thể **che lỗi ứng dụng**: các đơn không gửi kênh sẽ âm thầm bị gắn `WEB` dù thực tế đến từ nguồn khác. Quyết định dùng default phải dựa trên ý nghĩa nghiệp vụ, không chỉ để “cho INSERT khỏi lỗi”.

### 7.5. ALTER COLUMN TYPE: đổi kiểu hoặc độ dài

Giả sử mô hình ban đầu giới hạn tên sản phẩm `VARCHAR(160)` nhưng nay cần tối đa 200 ký tự:

```sql
-- PostgreSQL
ALTER TABLE shop_lab.products
ALTER COLUMN product_name TYPE VARCHAR(200);
```

Tăng giới hạn độ dài có thể tương đối đơn giản trong một số trường hợp, nhưng **không nên mặc định mọi thay đổi kiểu đều rẻ hoặc không khóa bảng**.

Ví dụ chuyển cột văn bản sang số:

```sql
-- PostgreSQL: chỉ minh họa cú pháp chuyển kiểu bằng USING.
-- Không áp dụng khi dữ liệu hiện có không thể đổi thành số.
ALTER TABLE shop_lab.products
ALTER COLUMN product_name TYPE INTEGER
USING product_name::INTEGER;
```

Câu lệnh này **sẽ thất bại trên dữ liệu mẫu** vì tên như `'Bình giữ nhiệt'` không thể ép thành số nguyên. Nó chỉ minh họa rằng phép chuyển đổi kiểu có thể cần biểu thức `USING` và **dữ liệu thật phải phù hợp**. Không chạy để sửa bảng sản phẩm trong bài thực hành. Muốn chuyển kiểu có rủi ro, nên tạo cột mới, viết quy tắc chuyển đổi, backfill và đối soát trước khi thay cột cũ.

### 7.6. RENAME: đổi tên mà không đổi ý nghĩa dữ liệu

PostgreSQL hỗ trợ:

```sql
-- Ví dụ riêng: đổi tên cột.
ALTER TABLE shop_lab.customers
RENAME COLUMN full_name TO display_name;
```

Lệnh này thay đổi tên cột trong schema, nhưng **các ứng dụng còn chạy câu `SELECT full_name` sẽ không tự sửa theo**. ORM, API, view, câu SQL tùy biến, báo cáo hoặc script có thể bị ảnh hưởng; cơ chế xử lý phụ thuộc của view/trigger còn tùy DBMS.

Vì vậy, trên hệ đang phục vụ nhiều phiên bản ứng dụng, **đổi tên trực tiếp** đôi khi không an toàn. Có thể cần chiến lược mở rộng – chuyển đổi – thu hẹp (expand–migrate–contract) như ở phần sau.

**Các đoạn `ALTER` trong bài dùng để minh họa từng kỹ thuật; không phải tất cả đều phải chạy liên tục như một script triển khai duy nhất.** Nếu đã đổi `full_name` thành `display_name`, những ví dụ còn tham chiếu `full_name` sẽ cần được sửa tương ứng.

## 8. ALTER TABLE với khóa, quan hệ và phụ thuộc

### 8.1. Thêm khóa ngoại khi bảng đã có dữ liệu

Một hệ thống cũ có bảng `shipments` đã lưu `order_id` nhưng chưa có FK. Khi muốn thêm quan hệ:

```sql
-- Giả định bảng shop_lab.shipments(order_id, ...) đã tồn tại.
ALTER TABLE shop_lab.shipments
ADD CONSTRAINT fk_shipments_orders
FOREIGN KEY (order_id)
REFERENCES shop_lab.orders(order_id);
```

DBMS cần bảo đảm không có dòng `shipments.order_id` trỏ tới đơn không tồn tại (trừ những trường hợp `NULL` được phép). Nếu còn dữ liệu mồ côi, thao tác thêm FK có thể bị từ chối.

Trước khi thay lược đồ, có thể dùng truy vấn đối soát:

```sql
SELECT s.order_id
FROM shop_lab.shipments AS s
LEFT JOIN shop_lab.orders AS o
    ON o.order_id = s.order_id
WHERE s.order_id IS NOT NULL
  AND o.order_id IS NULL;
```

**Đây là ví dụ giả định đã có bảng `shipments`**; đừng chạy trên đúng schema mẫu bốn bảng ở phần 4 khi chưa tạo bảng đó. Mục tiêu là nhận biết cần kiểm tra **dữ liệu hiện hữu** trước khi thêm ràng buộc mới.

### 8.2. PostgreSQL: NOT VALID và VALIDATE CONSTRAINT

Với một số loại ràng buộc như **`CHECK` và `FOREIGN KEY`**, PostgreSQL hỗ trợ thêm ràng buộc **`NOT VALID`** rồi xác thực dữ liệu cũ ở bước riêng:

```sql
-- PostgreSQL: ví dụ cho source_channel đã tồn tại.
ALTER TABLE shop_lab.orders
ADD CONSTRAINT chk_orders_channel_staged
CHECK (source_channel IN ('WEB', 'STORE', 'LEGACY'))
NOT VALID;

-- Sau khi sửa/đối soát dữ liệu lịch sử:
ALTER TABLE shop_lab.orders
VALIDATE CONSTRAINT chk_orders_channel_staged;
```

Điều quan trọng:

- `NOT VALID` tránh việc kiểm tra toàn bộ dữ liệu cũ ngay trong bước thêm constraint theo cơ chế này.
- **Những hàng được chèn/sửa mới vẫn phải thỏa constraint** theo hành vi PostgreSQL; nó không phải “tắt kiểm tra”.
- `VALIDATE CONSTRAINT` quét/xác nhận dữ liệu trước đó và có thể thất bại khi còn vi phạm.
- `NOT VALID` **không đồng nghĩa `DEFERRABLE`**. Một khái niệm nói về **xác thực dữ liệu hiện có khi triển khai**, khái niệm kia nói về **thời điểm kiểm tra trong giao dịch**.

Chỉ áp dụng `NOT VALID` cho loại constraint và phiên bản PostgreSQL thật sự hỗ trợ. Không thể giả định mọi `PRIMARY KEY` hoặc `UNIQUE` đều tạo được bằng cùng cú pháp.

**Lưu ý thực hành:** ở phần 7.3 đã thêm một `CHECK` tương tự. Khối này là một **phương án thay thế cho migration theo giai đoạn**, không nhất thiết nên tạo thêm constraint trùng chức năng nếu ràng buộc cũ đã tồn tại và được xác thực.

### 8.3. Bỏ một ràng buộc không có nghĩa dữ liệu vẫn an toàn

Ví dụ PostgreSQL:

```sql
ALTER TABLE shop_lab.orders
DROP CONSTRAINT chk_orders_source_channel;
```

Lệnh chỉ nên thực hiện sau khi xác định một quy tắc mới đang thay thế hoặc nghiệp vụ không còn yêu cầu quy tắc cũ. Khi đã bỏ ràng buộc, **các lệnh ghi trong tương lai có thể chèn dữ liệu từng bị cấm** nếu không có cơ chế khác bảo vệ.

Việc có thể chạy `ALTER` không đồng nghĩa thao tác đó là một migration đúng. Thay đổi constraint cần được review cùng với API, dữ liệu hiện có và các quy tắc nghiệp vụ.

## 9. DROP: loại bỏ đối tượng và hiểu đúng hậu quả

### 9.1. DROP TABLE không phải DELETE

Ba thao tác sau khác nhau:

```sql
-- Xóa các hàng được chọn nhưng giữ cấu trúc bảng:
DELETE FROM shop_lab.order_items
WHERE order_id = :order_id;

-- PostgreSQL: xóa toàn bộ hàng trong bảng, giữ định nghĩa:
TRUNCATE TABLE shop_lab.order_items;

-- Xóa cả đối tượng bảng:
DROP TABLE shop_lab.order_items;
```

| Thao tác | Xóa những gì? | Bảng còn tồn tại? | Cần lưu ý |
|---|---|---|---|
| `DELETE ... WHERE` | Những hàng phù hợp điều kiện. | Có. | Ràng buộc FK, trigger, log và giao dịch theo DBMS. |
| `DELETE` không `WHERE` | Toàn bộ hàng của bảng. | Có. | Vẫn là thao tác xóa hàng; có thể rất tốn kém trên bảng lớn. |
| `TRUNCATE TABLE` | Toàn bộ hàng theo cơ chế riêng của DBMS. | Có. | Khác `DELETE` về khóa, trigger, FK và giao dịch; không mặc định rollback được ở mọi hệ. |
| `DROP TABLE` | Định nghĩa bảng và dữ liệu được lưu trong bảng. | Không. | Có thể kéo theo mất chỉ mục, constraint và ảnh hưởng các đối tượng phụ thuộc. |

**`DROP` là thao tác có thể phá hủy dữ liệu.** Không dùng nó để “xóa một vài đơn sai” hoặc thay cho `DELETE ... WHERE`.

### 9.2. DROP IF EXISTS: tránh lỗi thiếu đối tượng, không bảo đảm an toàn

Ví dụ PostgreSQL:

```sql
DROP VIEW IF EXISTS shop_lab.order_line_counts;
DROP INDEX IF EXISTS shop_lab.idx_orders_customer_created;
```

`IF EXISTS` tránh lỗi khi đối tượng không tồn tại trong những DBMS/cú pháp có hỗ trợ. Tuy nhiên:

- Nó **không xác nhận** đối tượng đang có đúng định nghĩa mong muốn.
- Nếu đối tượng có tồn tại, lệnh vẫn **xóa thật**.
- Nó không tự tạo backup hoặc kiểm tra rằng ứng dụng ngừng sử dụng đối tượng.
- Đối với `DROP TABLE IF EXISTS`, một bảng sản xuất có dữ liệu vẫn có thể bị xóa nếu chạy nhầm database/schema.

Vì vậy `IF EXISTS` phục vụ **điều kiện tồn tại**, không phải biện pháp bảo vệ dữ liệu.

### 9.3. Phụ thuộc giữa các đối tượng: RESTRICT và CASCADE

Giả sử `shop_lab.orders` đang được bảng `order_items` tham chiếu qua FK.

```sql
-- PostgreSQL: ví dụ về hành vi phụ thuộc.
DROP TABLE shop_lab.orders RESTRICT;
```

Với dữ liệu/lược đồ ví dụ, thao tác này sẽ bị chặn vì còn đối tượng phụ thuộc, trừ khi các phụ thuộc liên quan đã được xử lý. Trong PostgreSQL, `RESTRICT` là hành vi mặc định đối với nhiều lệnh `DROP`.

Ngược lại:

```sql
-- NGUY HIỂM: chỉ để hiểu cú pháp, KHÔNG chạy trên dữ liệu cần giữ.
DROP TABLE shop_lab.orders CASCADE;
```

`CASCADE` cho phép DBMS **loại bỏ các đối tượng phụ thuộc thuộc phạm vi được xác định bởi DBMS**, chẳng hạn ràng buộc FK tham chiếu bảng bị xóa hoặc view phụ thuộc. **Không nên kết luận rằng nó nhất thiết xóa toàn bộ bảng con**: trong PostgreSQL, có những trường hợp bảng con vẫn tồn tại nhưng ràng buộc phụ thuộc bị gỡ. Điều này có thể phá vỡ tính toàn vẹn mà ứng dụng đang dựa vào.

Trước khi `DROP` cần kiểm kê **FK, view, function, trigger, index, ứng dụng, báo cáo và quyền** liên quan. Dùng `CASCADE` như cách “cho lệnh chạy được” là rủi ro lớn.

### 9.4. DROP COLUMN: xóa một phần cấu trúc nhưng vẫn mất dữ liệu

```sql
-- PostgreSQL: chỉ dùng sau khi xác minh cột thật sự không còn cần.
ALTER TABLE shop_lab.customers
DROP COLUMN email;
```

Cột `email` sẽ không còn trong bảng. Giá trị email ở các hàng trước đó **không còn truy vấn được từ cột này**. Nếu ứng dụng hoặc một view còn phụ thuộc, lệnh có thể thất bại hoặc phải xử lý phụ thuộc theo quy tắc của DBMS.

Khi muốn ngừng dùng cột, thường nên:

1. Ngừng các luồng ghi mới vào cột hoặc duy trì khả năng ghi tương thích theo kế hoạch.
2. Chuyển toàn bộ luồng đọc, báo cáo và API sang cấu trúc mới.
3. Kiểm tra dữ liệu đã được chuyển/đối soát.
4. Lưu phương án khôi phục hợp lệ trước khi xóa.
5. **Chỉ DROP COLUMN sau giai đoạn tương thích đã kết thúc.**

### 9.5. Dọn môi trường thực hành theo thứ tự phụ thuộc

Nếu đã hoàn thành bài thực hành trên **schema thử nghiệm được phép xóa**, có thể dọn theo thứ tự từ đối tượng phụ thuộc đến đối tượng gốc:

```sql
-- PostgreSQL: CHỈ dùng trên dữ liệu thực hành có thể xóa.
DROP VIEW IF EXISTS shop_lab.order_line_counts;
DROP TABLE IF EXISTS shop_lab.active_products_copy;

DROP TABLE IF EXISTS shop_lab.order_items;
DROP TABLE IF EXISTS shop_lab.orders;
DROP TABLE IF EXISTS shop_lab.products;
DROP TABLE IF EXISTS shop_lab.customers;

DROP SCHEMA IF EXISTS shop_lab;
```

Nếu đã thêm các bảng khác vào `shop_lab` hoặc đổi phụ thuộc, thứ tự trên có thể phải điều chỉnh. **Không dùng `DROP SCHEMA ... CASCADE` khi chưa xem toàn bộ đối tượng sẽ bị ảnh hưởng.**

## 10. ALTER, DROP và sự khác biệt giữa các hệ quản trị

Dù SQL có cú pháp chuẩn, **DDL phụ thuộc đáng kể vào DBMS, phiên bản và engine lưu trữ**. Không nên sao chép lệnh PostgreSQL sang MySQL, SQL Server hoặc SQLite rồi kỳ vọng kết quả giống nhau.

| Khía cạnh | PostgreSQL | MySQL (đặc biệt InnoDB) | SQL Server | SQLite |
|---|---|---|---|---|
| Sinh ID | `GENERATED ... AS IDENTITY`, sequence. | `AUTO_INCREMENT` phổ biến. | `IDENTITY` phổ biến. | `INTEGER PRIMARY KEY` gắn với rowid trong bảng rowid thông dụng. |
| Đổi kiểu cột | `ALTER COLUMN ... TYPE ...`; có `USING` khi cần. | Thường dùng `MODIFY COLUMN` hoặc `CHANGE COLUMN` theo cú pháp MySQL. | `ALTER COLUMN` với cú pháp của SQL Server. | Một số thay đổi không có lệnh trực tiếp và cần tái dựng bảng. |
| Chỉ mục | `CREATE INDEX`; hỗ trợ biến thể concurrent. | Hỗ trợ `CREATE INDEX` và thay đổi chỉ mục theo engine/phiên bản. | Có `CREATE INDEX` và tùy chọn online tùy phiên bản/edition. | Có `CREATE INDEX`; quy tắc và chức năng khác. |
| DDL trong giao dịch | Nhiều DDL thông thường hỗ trợ rollback; có ngoại lệ. | Nhiều DDL làm implicit commit, dù có cơ chế atomic DDL cho một số thao tác. | Nhiều DDL có thể nằm trong transaction với giới hạn riêng. | DDL thường có thể tham gia transaction, với giới hạn tính năng. |
| Thay đổi lớn trên bảng | Có thể cần khóa bảng, quét/rewrite, hoặc dùng kỹ thuật migration riêng. | Algorithm/lock phụ thuộc loại ALTER và engine. | Khóa/thời gian đổi cấu trúc và khả năng online phụ thuộc thao tác. | Nhiều kiểu thay đổi có thể cần tạo bảng mới và sao chép dữ liệu. |

### 10.1. PostgreSQL: DDL giao dịch không có nghĩa mọi lệnh đều giao dịch được

Ví dụ:

```sql
-- PostgreSQL: minh họa trên bảng thử.
BEGIN;

ALTER TABLE shop_lab.products
ADD COLUMN internal_note TEXT;

ROLLBACK;
```

Với lệnh `ALTER` thông thường hỗ trợ giao dịch, `ROLLBACK` có thể quay lại thay đổi cấu trúc. Tuy nhiên, **không phải mọi câu DDL đều được phép trong khối `BEGIN ... COMMIT`**. Chẳng hạn `CREATE INDEX CONCURRENTLY` của PostgreSQL không được chạy trong một transaction block thông thường.

Hơn nữa, DDL có thể cần khóa bảng và chặn truy vấn ghi/đọc khác trong lúc thực hiện. **Có thể rollback không đồng nghĩa không ảnh hưởng vận hành.**

### 10.2. MySQL: implicit commit khác với atomic DDL

Một số lệnh DDL trong MySQL khiến giao dịch hiện tại được commit ngầm trước hoặc sau thao tác theo quy tắc của sản phẩm. MySQL có cơ chế **atomic DDL** cho một số thao tác/engine, giúp tính nhất quán khi lỗi hoặc crash, nhưng điều đó **không đồng nghĩa lệnh DDL có thể rollback cùng giao dịch ứng dụng như DML**.

Vì thế, kế hoạch thay lược đồ phải kiểm tra:

- Phiên bản MySQL và storage engine.
- Loại `ALTER TABLE` có hỗ trợ thao tác **INSTANT/INPLACE/COPY** hay cơ chế tương đương không.
- Có khóa bảng trong bao lâu, có làm tăng độ trễ hoặc ngừng ghi không.
- Phương án rollback thực tế là gì nếu migration đã hoàn thành nhưng ứng dụng mới lỗi.

### 10.3. SQLite: thay đổi cột có những giới hạn riêng

SQLite hỗ trợ một số thao tác `ALTER TABLE` phổ biến như đổi tên bảng, đổi tên cột, thêm cột và trong các phiên bản hỗ trợ có thể bỏ cột. Nhưng các thay đổi phức tạp về ràng buộc hoặc kiểu dữ liệu có thể yêu cầu **tái dựng bảng**:

1. Tạo bảng mới có cấu trúc mong muốn.
2. Sao chép/biến đổi dữ liệu có kiểm tra.
3. Thay thế bảng cũ theo quy trình được SQLite khuyến nghị.
4. Kiểm tra FK, chỉ mục, trigger, view và tính toàn vẹn.

Không nên coi “thay một chữ trong `CREATE TABLE`” là một migration đã hoàn thành; dữ liệu, ràng buộc và đối tượng phụ thuộc phải được chuyển đúng.

## 11. Migration an toàn: mở rộng, chuyển dữ liệu, thu hẹp

Ở hệ có nhiều phiên bản ứng dụng đang chạy, **đổi cấu trúc ngay lập tức** có thể làm hỏng những truy vấn của phiên bản cũ. Một chiến lược thông dụng là **expand–migrate–contract**.

### 11.1. Ví dụ: thay tên cột `full_name` bằng `display_name`

Nếu chỉ chạy:

```sql
ALTER TABLE shop_lab.customers
RENAME COLUMN full_name TO display_name;
```

các ứng dụng cũ vẫn dùng `full_name` có thể lỗi ngay khi phát hành schema mới.

Thay vì thế, một migration theo nhiều bước có thể là:

**Bước A — Mở rộng:** thêm cột mới nhưng chưa xóa cột cũ.

```sql
ALTER TABLE shop_lab.customers
ADD COLUMN display_name VARCHAR(160);
```

**Bước B — Điền dữ liệu cũ:** chép dữ liệu trong những hàng đã tồn tại.

```sql
UPDATE shop_lab.customers
SET display_name = full_name
WHERE display_name IS NULL;
```

**Bước C — Giai đoạn tương thích:** ứng dụng mới phải bảo đảm **mọi thay đổi tên đều được phản ánh nhất quán ở cả hai cột** trong giai đoạn chuyển tiếp. Có thể dùng một đường ghi chung có giao dịch, trigger được kiểm chứng, hoặc cơ chế quản lý phiên bản ứng dụng phù hợp.

**Bước D — Chuyển đọc:** cập nhật API, ORM, view, báo cáo và ứng dụng để đọc `display_name`; chạy đối soát sai lệch, nhất là khi có ghi đồng thời trong lúc backfill.

**Bước E — Siết ràng buộc:**

```sql
ALTER TABLE shop_lab.customers
ALTER COLUMN display_name SET NOT NULL;
```

**Bước F — Thu hẹp:** chỉ khi **mọi bên sử dụng** không còn phụ thuộc `full_name`, mới xóa cột cũ:

```sql
-- Chỉ chạy sau khi đã xác nhận đủ điều kiện chuyển đổi.
ALTER TABLE shop_lab.customers
DROP COLUMN full_name;
```

Đây là **kế hoạch nhiều đợt phát hành**, không phải câu lệnh duy nhất đảm bảo tương thích. Với bảng lớn, backfill cần chia lô, theo dõi tiến độ và tính đến ghi đồng thời.

### 11.2. Khi nào cần giao dịch, khóa, sao lưu và rollback?

Trước khi triển khai một DDL quan trọng, nên xác định:

- **Tài nguyên bị khóa:** bảng nào, loại khóa nào và có chặn các câu truy vấn thiết yếu không?
- **Dung lượng và I/O:** thay kiểu cột có cần viết lại bảng hay xây lại chỉ mục không?
- **Dữ liệu cũ:** có `NULL`, giá trị trùng hoặc tham chiếu không hợp lệ làm constraint mới thất bại không?
- **Tính tương thích:** app cũ có còn chạy trong lúc app mới phát hành không?
- **Cơ chế rollback:** có thể rollback transaction DDL hay phải tạo migration đảo ngược hoặc khôi phục từ backup?
- **Độ trễ sao chép:** bản sao/warehouse có nhận kịp schema và dữ liệu mới không?
- **Quyền:** tài khoản triển khai có đủ quyền sửa cấu trúc nhưng không dùng tài khoản quyền cao hơn cần thiết không?
- **Thời gian giám sát:** có kiểm tra tỷ lệ lỗi, khóa chờ, CPU/I/O và thời gian truy vấn sau thay đổi không?

Đối với thao tác có khả năng mất dữ liệu như `DROP COLUMN`, **backup và khả năng phục hồi đã được thử nghiệm** quan trọng hơn việc chỉ có câu `ROLLBACK` trên giấy.

### 11.3. Đừng nhầm idempotent với kiểm chứng đúng schema

`CREATE TABLE IF NOT EXISTS` có thể hữu ích trong những ngữ cảnh có hỗ trợ cú pháp, nhưng nếu bảng cùng tên đã tồn tại với **cấu trúc khác mong đợi**, mệnh đề này không tự so sánh toàn bộ cột, kiểu và constraint.

Tương tự, `DROP TABLE IF EXISTS` chỉ xử lý trường hợp bảng không tồn tại; nếu bảng tồn tại thì vẫn bị xóa.

Vì thế **mỗi migration cần phiên bản, điều kiện tiền đề và bước xác minh hậu điều kiện**. Các công cụ quản lý migration thường lưu lịch sử các phiên bản đã chạy. Không nên chỉ chạy đi chạy lại một tập câu lệnh “nếu chưa có thì tạo” rồi coi lược đồ chắc chắn đúng.

## 12. Kiểm tra kết quả DDL bằng metadata và truy vấn thử

### 12.1. Xác minh cột hiện có

PostgreSQL hỗ trợ truy vấn `information_schema` để xem thông tin cột:

```sql
SELECT column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'shop_lab'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Kết quả dùng để kiểm tra `source_channel` có tồn tại không, có đang `NOT NULL` không và có default nào. Một số thông tin chi tiết đặc thù PostgreSQL (chẳng hạn identity hoặc đặc điểm chỉ mục) cần xem metadata bổ sung.

### 12.2. Xác minh các loại ràng buộc

```sql
SELECT constraint_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'shop_lab'
  AND table_name = 'orders'
ORDER BY constraint_name;
```

Các loại thường gặp: `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`. Kiểm tra tên constraint giúp biết migration đã thêm đúng đối tượng chưa, nhưng **chỉ xem danh sách tên không đủ chứng minh ràng buộc có đúng biểu thức**. Để kiểm tra đầy đủ, cần xem định nghĩa chính xác hoặc thử các giá trị hợp lệ/không hợp lệ.

Trong công cụ `psql` của PostgreSQL có lệnh `\d shop_lab.orders` để xem mô tả bảng, nhưng `\d` là **lệnh của client psql**, không phải cú pháp SQL chuẩn gửi trực tiếp đến DBMS.

### 12.3. Kiểm tra hành vi bằng dữ liệu mẫu và ca âm tính

Sau `ALTER`, nên có ít nhất:

- Một ca chèn/cập nhật **hợp lệ** được chấp nhận.
- Một ca **vi phạm CHECK/UNIQUE/FK/NOT NULL** bị từ chối đúng lý do.
- Một truy vấn cũ và một truy vấn mới đều chạy được trong giai đoạn tương thích.
- Một ca dữ liệu lịch sử có giá trị `NULL`, sai định dạng hoặc trùng cần được phát hiện.
- Một ca kiểm tra kế hoạch truy vấn khi thêm/bỏ chỉ mục quan trọng.
- Một ca xác minh dữ liệu sau rollback hoặc migration đảo ngược.

**“Lệnh `ALTER TABLE` trả thành công” không chứng minh ứng dụng hoạt động đúng**. Điều quan trọng là khả năng đọc, ghi, ràng buộc và hợp đồng API sau thay đổi.

## 13. Những lỗi thường gặp khi dùng CREATE, ALTER và DROP

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Định nghĩa ID không có `PRIMARY KEY`. | Có thể có bản ghi trùng ID. | Khai báo khóa và thử trùng. |
| Dùng `CHECK (quantity > 0)` nhưng quên `NOT NULL`. | Có thể nhận `NULL` ngoài mong muốn. | Dùng cả `NOT NULL` và `CHECK` khi bắt buộc. |
| Thêm FK vào bảng dữ liệu cũ mà không đối soát. | Migration thất bại do dữ liệu mồ côi. | Kiểm tra dữ liệu, xử lý trước hoặc dùng migration theo giai đoạn. |
| Thêm cột `NOT NULL` ngay khi hàng cũ chưa có giá trị. | Không thể xác thực hoặc triển khai bị lỗi. | Thêm cột nullable, backfill, cập nhật ứng dụng, mới siết. |
| Đổi tên cột khi app cũ vẫn chạy. | Truy vấn và API lỗi. | Dùng expand–migrate–contract. |
| Đổi kiểu mà không kiểm tra dữ liệu có chuyển đổi được. | Lỗi chuyển kiểu, mất thông tin hoặc chặn bảng. | Thử trên bản sao và có quy tắc chuyển đổi/đối soát. |
| Dùng `DEFAULT` để mong sửa dữ liệu cũ. | Hàng cũ vẫn có thể `NULL`. | Backfill rõ ràng, kiểm tra trước khi `SET NOT NULL`. |
| Tạo quá nhiều chỉ mục. | Tốn dung lượng, ghi chậm, bảo trì nặng. | Chọn theo workload và `EXPLAIN`. |
| Dùng `DROP TABLE` để xóa vài dòng sai. | Mất cả bảng và dữ liệu. | Dùng `DELETE ... WHERE` khi phù hợp và kiểm tra số dòng. |
| Thấy `CASCADE` giúp lệnh chạy được nên thêm vào. | Có thể mất view, ràng buộc hoặc phụ thuộc không dự kiến. | Kiểm kê dependency, review phạm vi tác động. |
| Tin rằng `IF EXISTS` nghĩa là an toàn. | Vẫn xóa đối tượng có thật. | Kiểm tra môi trường, tên schema, backup và phê duyệt. |
| Giả định DDL rollback được như DML ở mọi DBMS. | Không thể hoàn tác như kế hoạch. | Kiểm tra DBMS/engine, thử rollback và tạo kế hoạch phục hồi. |
| Chạy DDL trên production mà không kiểm tra khóa. | Chặn truy cập hoặc tăng lỗi ứng dụng. | Thử trên dữ liệu/tải đại diện, chọn cách triển khai phù hợp. |
| Dùng `CREATE TABLE AS SELECT` như bản sao cấu trúc đầy đủ. | Mất PK/FK/UNIQUE và default cần thiết. | Khai báo, xác minh ràng buộc và chỉ mục riêng. |

## 14. Checklist triển khai một thay đổi cấu trúc

Trước một migration, hãy hoàn thiện checklist sau:

1. **Mục đích:** thay đổi quy tắc nghiệp vụ hay chỉ tối ưu truy vấn?
2. **Đối tượng:** đúng database, schema, bảng và cột chưa? Có môi trường thử riêng không?
3. **Định nghĩa:** các kiểu dữ liệu, độ dài, `NULL`, default, PK/FK/UNIQUE/CHECK có phù hợp không?
4. **Dữ liệu hiện có:** đã kiểm tra giá trị trùng, dữ liệu mồ côi, kiểu không chuyển được, khoảng giá trị và `NULL` chưa?
5. **Ứng dụng:** truy vấn, ORM, API, worker, báo cáo và đồng bộ sẽ bị ảnh hưởng thế nào?
6. **Thứ tự phát hành:** cần thêm cột trước, backfill rồi mới đổi ứng dụng/xóa cột cũ không?
7. **Chi phí:** DDL có quét/viết lại bảng, xây lại index, giữ khóa lâu hoặc làm trễ replica không?
8. **Quyền và bảo mật:** vai trò nào được phép chạy DDL; có nguy cơ lộ dữ liệu do cấu trúc mới không?
9. **Phục hồi:** đã thử rollback/migration đảo ngược hoặc restore từ backup chưa?
10. **Xác minh:** có kiểm tra schema metadata, ca SQL đúng/sai và độ trễ sau thay đổi không?

Sơ đồ tư duy cho một thay đổi:

```mermaid
flowchart TD
    A["Nhu cầu đổi cấu trúc"] --> B["Định nghĩa schema đích và ràng buộc"]
    B --> C["Kiểm tra dữ liệu cũ, ứng dụng và phụ thuộc"]
    C --> D{"Có tương thích với bản đang chạy?"}
    D -->|"Chưa"| E["Mở rộng schema và triển khai tương thích"]
    E --> F["Backfill, đối soát, kiểm thử"]
    D -->|"Có"| F
    F --> G["Siết constraint, thêm/chỉnh index khi cần"]
    G --> H["Chuyển toàn bộ luồng đọc/ghi"]
    H --> I{"Hậu kiểm đạt?"}
    I -->|"Chưa"| J["Dừng, khôi phục/xử lý theo kế hoạch"]
    I -->|"Đạt"| K["Thu hẹp cấu trúc cũ ở đợt phát hành phù hợp"]
```

## 15. Bài tập tự kiểm tra

**Tình huống 1 — Tạo mã sản phẩm duy nhất.** Cửa hàng muốn mỗi sản phẩm có `sku` bắt buộc, không trùng. Cột `sku VARCHAR(50)` đơn thuần có đủ không?

**Gợi ý:** chưa. Cần khai báo `NOT NULL UNIQUE`, đồng thời thống nhất cách so sánh chuỗi và quy tắc chuẩn hóa SKU.

**Tình huống 2 — Thêm cột vào bảng đã có dữ liệu.** Bảng `orders` có 10 triệu hàng. Nhóm phát triển muốn thêm `source_channel NOT NULL` nhưng không biết nguồn của đơn cũ. Nên làm gì trước?

**Gợi ý:** làm rõ ý nghĩa nghiệp vụ của giá trị cũ, thêm cột nullable, cập nhật ứng dụng và backfill theo lô có kiểm tra; chỉ đặt `NOT NULL` khi dữ liệu và luồng ghi mới đáp ứng.

**Tình huống 3 — DEFAULT có sửa lịch sử không?** Sau khi thêm `source_channel`, DBA chạy `ALTER COLUMN source_channel SET DEFAULT 'WEB'`. Các hàng cũ đang `NULL` có tự thành `WEB` không?

**Gợi ý:** không theo ngữ nghĩa default thông thường. Cần `UPDATE`/backfill hoặc một cơ chế migration có chủ đích.

**Tình huống 4 — CHECK chưa đủ.** Cột `quantity INTEGER CHECK (quantity > 0)` vẫn nhận `NULL` ở hệ quản trị tuân theo ngữ nghĩa `CHECK` của SQL. Vì sao?

**Gợi ý:** `NULL > 0` là `UNKNOWN`, không phải `FALSE`; cần `NOT NULL` nếu số lượng bắt buộc.

**Tình huống 5 — Bảng được tham chiếu.** Bảng `orders` còn `order_items` tham chiếu. Điều gì cần kiểm tra trước khi chạy `DROP TABLE orders`?

**Gợi ý:** kiểm kê FK, view, trigger, index và ứng dụng; lệnh có thể bị chặn. Không thêm `CASCADE` chỉ để xóa cho được, vì có thể bỏ các phụ thuộc ngoài dự kiến.

**Tình huống 6 — DROP so với DELETE.** Muốn xóa một đơn nhập nhầm nhưng giữ bảng và các đơn khác. Dùng `DROP TABLE orders` có phù hợp không?

**Gợi ý:** không. Cần xác định nghiệp vụ được phép xóa/huỷ đơn thế nào; nếu xóa hàng vật lý thì dùng `DELETE` có điều kiện và xử lý FK/giao dịch phù hợp.

**Tình huống 7 — Bảng sao chép thiếu khóa.** Nhóm phân tích dùng `CREATE TABLE ... AS SELECT` để sao chép sản phẩm. Bảng mới không có PK và UNIQUE như bảng gốc. Đây có phải lỗi DBMS không?

**Gợi ý:** không nhất thiết. `CREATE TABLE AS` thường tạo bảng từ kết quả truy vấn, không mặc định sao chép toàn bộ ràng buộc và index. Cần định nghĩa bổ sung.

**Tình huống 8 — Đổi tên cột.** API cũ vẫn dùng `customers.full_name`; nhóm mới muốn `display_name`. Có nên chạy `RENAME COLUMN` một lần trên production mà không sửa API không?

**Gợi ý:** không. Cần kế hoạch tương thích, ví dụ thêm cột mới, backfill, đồng bộ ghi, đổi đọc và chỉ xóa cột cũ khi không còn bên phụ thuộc.

**Tình huống 9 — Chỉ mục trùng.** Đã có `UNIQUE(sku)`, nhóm mới tạo một index B-tree khác trên đúng `sku` mà không đo truy vấn. Có chắc nhanh hơn không?

**Gợi ý:** không. `UNIQUE` thường đã có chỉ mục phục vụ ràng buộc; index thứ hai có thể chỉ làm tăng chi phí lưu/ghi. Xem kế hoạch và workload trước.

**Tình huống 10 — Thay kiểu VARCHAR sang INTEGER.** Cột `product_name` chứa `'Bình giữ nhiệt'`. Chạy chuyển trực tiếp thành `INTEGER` có ổn không?

**Gợi ý:** không. Dữ liệu không chuyển thành số được. Cần làm rõ mục đích thay kiểu, đánh giá từng giá trị và sử dụng cột mới/migration nếu có quy tắc chuyển hợp lý.

**Tình huống 11 — IF EXISTS và xóa nhầm.** Một script chạy `DROP TABLE IF EXISTS shop_lab.products` nhầm vào database có dữ liệu thật. `IF EXISTS` có giúp tránh mất bảng không?

**Gợi ý:** không. Nó chỉ tránh báo lỗi khi bảng thiếu; nếu bảng tồn tại, lệnh vẫn xóa. Phải bảo vệ môi trường và quyền chạy migration.

**Tình huống 12 — DDL trong transaction.** Một đội phát triển dùng PostgreSQL và MySQL. Họ mặc định mọi `CREATE`/`ALTER` có thể rollback trong `BEGIN ... ROLLBACK` như nhau. Có rủi ro gì?

**Gợi ý:** có. PostgreSQL hỗ trợ giao dịch với nhiều DDL thông thường nhưng có ngoại lệ; MySQL có implicit commit cho nhiều DDL. Phải kiểm tra chính DBMS, phiên bản, loại lệnh và chiến lược phục hồi.

**Tình huống 13 — Constraint mới trên dữ liệu cũ.** Bảng `orders` đã có giá trị `source_channel = 'MOBILE'`. Nhóm định thêm `CHECK (source_channel IN ('WEB','STORE'))`. Nên xử lý thế nào?

**Gợi ý:** xác minh `MOBILE` là giá trị hợp lệ hay lỗi dữ liệu. Nếu hợp lệ, bổ sung vào miền được phép; nếu lỗi, lập kế hoạch sửa dữ liệu. Không cố ép constraint qua bằng cách tắt kiểm tra rồi bỏ mặc hàng sai.

**Tình huống 14 — CREATE INDEX và tiến độ.** Cần thêm index trên bảng rất lớn đang có nhiều lệnh ghi. Viết `CREATE INDEX` đúng cú pháp có đủ bảo đảm không gây gián đoạn không?

**Gợi ý:** chưa. Cần đánh giá khóa, thời gian xây index, tải I/O và tính năng tạo chỉ mục trực tuyến/tương đồng của DBMS. PostgreSQL có `CREATE INDEX CONCURRENTLY` với giới hạn riêng; không tự chạy bên trong transaction block.

## Tổng kết

**`CREATE` tạo cấu trúc, `ALTER` thay đổi cấu trúc, `DROP` loại bỏ cấu trúc.** Ba nhóm lệnh DDL này là nền tảng để biến mô hình quan hệ thành bảng có khóa, ràng buộc và đối tượng hỗ trợ truy vấn.

Tuy nhiên, **đúng cú pháp chỉ là bước đầu**. Một `CREATE TABLE` tốt phải phản ánh bản số, khóa và miền giá trị; một `ALTER TABLE` tốt phải xét dữ liệu lịch sử, ứng dụng cũ và chi phí vận hành; một `DROP` đúng phải xác nhận phạm vi mất dữ liệu và mọi phụ thuộc.

Trong hệ thống thực tế, hãy coi thay đổi lược đồ là **một migration có kiểm chứng**: thiết kế đích, đối soát dữ liệu, triển khai tương thích, kiểm thử, đo tác động và có phương án khôi phục. Cách tiếp cận này giúp cơ sở dữ liệu tiếp tục phát triển mà vẫn bảo vệ được tính toàn vẹn và khả năng hoạt động của ứng dụng.

