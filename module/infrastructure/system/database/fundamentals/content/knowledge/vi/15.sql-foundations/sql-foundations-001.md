# SQL là ngôn ngữ khai báo và cách diễn đạt kết quả mong muốn

Hãy tưởng tượng người quản lý một cửa hàng hỏi: **“Cho tôi danh sách những đơn hàng đã xác nhận, kèm tên khách hàng và tổng tiền, sắp từ đơn có giá trị cao nhất xuống thấp nhất.”**

Nếu tự lập trình từ các mảng dữ liệu, ta có thể phải lần lượt duyệt từng đơn, tìm khách hàng, tìm những dòng hàng thuộc đơn đó, cộng tiền, kiểm tra trạng thái rồi sắp xếp. Nhưng với **SQL (Structured Query Language)**, ta có thể **mô tả tập kết quả mong muốn** bằng điều kiện lọc, phép nối, phép tổng hợp và thứ tự:

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'confirmed'
GROUP BY o.order_id, c.customer_name
ORDER BY total_vnd DESC, o.order_id ASC;
```

Trong câu lệnh này, ta **không chỉ định** DBMS phải mở file nào trước, duyệt các dòng theo thứ tự bộ nhớ nào, dùng vòng lặp nào hoặc chọn thuật toán nối nào. Ta nói **cần những cột gì, từ những quan hệ nào, hàng nào được xét, nhóm theo gì và kết quả được sắp như thế nào**. DBMS chịu trách nhiệm lập kế hoạch và thực thi để đưa ra kết quả đáp ứng ngữ nghĩa câu truy vấn.

Đó là tinh thần **khai báo (declarative)** của SQL.

Bài thuộc chương **Nền tảng SQL** của **DATABASE_FUNDAMENTALS**. Mục tiêu là hình thành cách tư duy từ **yêu cầu nghiệp vụ → kết quả mong muốn → câu truy vấn SQL**, đồng thời kết nối với mô hình quan hệ, kiểu dữ liệu, khóa, ràng buộc, chuẩn hóa, giao dịch, truy cập đồng thời và chỉ mục. Các ví dụ dùng **PostgreSQL** và một bộ dữ liệu thống nhất; phần lớn khái niệm cơ bản áp dụng cho các DBMS khác, nhưng cú pháp, kiểu dữ liệu và tính năng nâng cao có thể khác.

## 1. “Ngôn ngữ khai báo” nghĩa là gì?

Một chương trình **mệnh lệnh/thủ tục (imperative/procedural)** thường mô tả **các bước xử lý phải thực hiện**: lấy dữ liệu, lặp qua từng phần tử, kiểm tra điều kiện, cập nhật biến, gom kết quả, sắp xếp.

Một truy vấn **khai báo (declarative)** chủ yếu mô tả **tính chất của kết quả cần nhận**: đối tượng nào được chọn, điều kiện nào đúng, các giá trị được kết hợp thế nào và phải tổng hợp ra sao.

### 1.1. Cùng một yêu cầu, hai cách tư duy

Yêu cầu: “Tìm mã và tên các khách hàng có tên bắt đầu bằng chữ A.”

Cách tư duy thủ tục ở mức giả mã:

```text
result := danh sách rỗng

FOR EACH customer IN customers:
    IF customer.name bắt đầu bằng "A":
        thêm (customer.id, customer.name) vào result

RETURN result
```

Cách diễn đạt SQL:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_name LIKE 'A%';
```

Câu SQL nói *kết quả cần gồm những hàng mà tên khớp mẫu*, thay vì yêu cầu dùng một vòng lặp cụ thể. DBMS có thể sử dụng quét bảng hoặc một đường truy cập chỉ mục thích hợp tùy dữ liệu, cấu hình, collation và bộ tối ưu.

**Không phải SQL không có quy tắc thực thi.** DBMS vẫn phải đọc dữ liệu, xử lý biểu thức, nối, lọc và trả kết quả. Điểm khác nằm ở **mức độ mô tả của người viết**: họ không cần điều khiển tất cả bước xử lý vật lý để đặt câu hỏi với dữ liệu.

### 1.2. Khai báo không đồng nghĩa “chỉ đọc”

SQL không chỉ có `SELECT`. Các lệnh:

- `INSERT` diễn tả những hàng cần được thêm.
- `UPDATE` diễn tả những hàng và giá trị cần được thay đổi.
- `DELETE` diễn tả những hàng cần xóa.
- `CREATE TABLE` diễn tả cấu trúc và ràng buộc của bảng.
- `GRANT` / `REVOKE`, khi được DBMS hỗ trợ theo cú pháp tương ứng, diễn tả quyền truy cập.

Chúng vẫn thường mang tính khai báo: yêu cầu **điều gì phải đúng hoặc thay đổi trong cơ sở dữ liệu**, thay vì tự triển khai toàn bộ thuật toán ghi, khóa và lưu trữ.

Tuy nhiên, **SQL cũng có thứ tự câu lệnh và tác dụng phụ** khi sửa dữ liệu. Hơn nữa, các DBMS cung cấp thủ tục lưu trữ, vòng lặp, trigger, ngôn ngữ mở rộng (ví dụ PL/pgSQL trong PostgreSQL). Vì vậy, phát biểu chính xác là: **SQL truy vấn có cốt lõi khai báo**, chứ không phải mọi chương trình có chứa SQL đều thuần túy khai báo.

## 2. SQL làm việc với quan hệ và bảng, không phải chỉ với từng đối tượng

Trong mô hình quan hệ, dữ liệu được tổ chức theo **quan hệ (relation)** với các thuộc tính; trong DBMS SQL, người học thường thấy chúng dưới dạng **bảng**, cột và hàng.

Một bảng `customers` có thể có các cột:

```text
customer_id | customer_name | city
------------+---------------+------------
1           | An            | Hà Nội
2           | Bình          | Đà Nẵng
3           | Chi           | Cần Thơ
```

Một câu `SELECT` biểu diễn **kết quả dạng hàng và cột**, thường được gọi là **result set**:

```sql
SELECT customer_id, customer_name
FROM customers;
```

Về mặt ý nghĩa, SQL chọn một tập thuộc tính từ những hàng có trong bảng. Ta không yêu cầu “lấy khách hàng ở vị trí đầu tiên trong bộ nhớ”; **hàng trong bảng quan hệ không có vị trí tuần tự cố định theo cách một mảng có chỉ số**.

### 2.1. Tên gọi cần phân biệt

| Thuật ngữ | Ý nghĩa thực hành |
| --- | --- |
| **Database** | Tập dữ liệu, lược đồ và các đối tượng do DBMS quản lý |
| **DBMS/RDBMS** | Hệ quản trị tổ chức lưu trữ, truy vấn, transaction, quyền và chỉ mục |
| **Schema** | Mô tả các đối tượng, kiểu, ràng buộc và cách tổ chức logic |
| **Table** | Đối tượng lưu hàng dữ liệu theo những cột khai báo |
| **Column** | Thuộc tính có kiểu và ràng buộc tương ứng |
| **Row** | Một bản ghi trong bảng |
| **Query** | Yêu cầu truy xuất hoặc xử lý dữ liệu được diễn đạt bằng SQL |
| **Result set** | Những hàng và cột mà truy vấn trả về; không nhất thiết được lưu thành bảng mới |
| **View** | Một định nghĩa truy vấn đặt tên, cho phép đọc dữ liệu thông qua giao diện logic |
| **Index** | Cấu trúc giúp một số cách truy cập nhanh hơn; không phải thông tin phải xuất hiện trong mọi `SELECT` |

Một ưu điểm của SQL là **tách cách hỏi dữ liệu khỏi cách bố trí vật lý cụ thể**. Khi DBMS đổi kế hoạch thực thi từ quét bảng sang chỉ mục, câu SQL đúng về ngữ nghĩa vẫn nhằm trả cùng kết quả, trong cùng trạng thái/snapshot dữ liệu và với các quy tắc không xác định thứ tự được tôn trọng.

## 3. Xây dựng một bộ dữ liệu thực hành nhất quán

Chúng ta dùng bốn bảng: `customers`, `products`, `orders` và `order_items`. Đây là ví dụ cho **PostgreSQL** trong một schema thực hành chưa có những bảng cùng tên.

### 3.1. Lược đồ và các mối quan hệ

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
        text city
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
        text category
        numeric list_price_vnd
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        date ordered_on
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price_vnd
    }
```

Sơ đồ mô tả:

- Một khách có thể có nhiều đơn; mỗi đơn thuộc một khách.
- Một đơn có thể có nhiều dòng; một dòng thuộc một đơn.
- Một sản phẩm có thể xuất hiện ở nhiều dòng của nhiều đơn.
- Đơn giá tại lúc mua ở `order_items`, không bắt buộc bằng giá niêm yết hiện tại của sản phẩm.

### 3.2. Tạo bảng

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (btrim(customer_name) <> ''),
    city          TEXT NOT NULL
);

CREATE TABLE products (
    product_id      BIGINT PRIMARY KEY,
    product_name    TEXT NOT NULL,
    category        TEXT NOT NULL
                    CHECK (category IN ('book', 'stationery', 'electronics')),
    list_price_vnd  NUMERIC(14, 2) NOT NULL
                    CHECK (list_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL
                   CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Vì sao không gộp tất cả vào một bảng?** Tên khách là thuộc tính của khách hàng; thông tin sản phẩm thuộc sản phẩm; trạng thái của đơn thuộc đơn; số lượng và đơn giá tại lúc mua thuộc từng dòng. Tách thành các bảng có khóa/khóa ngoại giúp giảm lặp dữ liệu và hỗ trợ ràng buộc toàn vẹn.

**Lưu ý kiểu số:** `NUMERIC` phù hợp cho số tiền thập phân trong ví dụ vì tránh nhiều vấn đề làm tròn của kiểu số thực nhị phân. Quy tắc tính tiền thật vẫn cần xác định thuế, chiết khấu, tiền tệ và cách làm tròn.

### 3.3. Thêm dữ liệu mẫu

```sql
INSERT INTO customers (customer_id, customer_name, city) VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'Đà Nẵng'),
    (3, 'Chi',  'Cần Thơ');

INSERT INTO products (
    product_id, product_name, category, list_price_vnd
) VALUES
    (101, 'Sách SQL cơ bản', 'book',        120000),
    (102, 'Sổ ghi chép',    'stationery',   30000),
    (103, 'USB 32GB',       'electronics',  80000),
    (104, 'Bộ chuyển đổi',  'electronics', 150000);

INSERT INTO orders (order_id, customer_id, ordered_on, status) VALUES
    (1001, 1, DATE '2026-01-10', 'confirmed'),
    (1002, 1, DATE '2026-01-12', 'draft'),
    (1003, 2, DATE '2026-01-11', 'confirmed'),
    (1004, 2, DATE '2026-01-13', 'cancelled'),
    (1005, 1, DATE '2026-01-14', 'draft');

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 101, 2, 120000),
    (1001, 2, 102, 1,  30000),
    (1002, 1, 103, 1,  80000),
    (1003, 1, 101, 1, 120000),
    (1003, 2, 103, 2,  80000),
    (1004, 1, 104, 1, 150000);
```

Dữ liệu có chủ ý chứa một số tình huống quan trọng:

- **An** có ba đơn, trong đó một đơn `draft` (1005) **chưa có dòng hàng**.
- **Bình** có một đơn `confirmed` và một đơn `cancelled`.
- **Chi** chưa có đơn hàng nào.
- Sản phẩm 101 xuất hiện trong hai đơn; sản phẩm 104 chỉ xuất hiện trong một đơn bị hủy.

### 3.4. Một bảng tính tay để đối chiếu

| Đơn | Khách | Trạng thái | Các dòng | Tổng dòng (VND) |
| --- | --- | --- | --- | ---: |
| 1001 | An | confirmed | 2 × 120.000; 1 × 30.000 | 270.000 |
| 1002 | An | draft | 1 × 80.000 | 80.000 |
| 1003 | Bình | confirmed | 1 × 120.000; 2 × 80.000 | 280.000 |
| 1004 | Bình | cancelled | 1 × 150.000 | 150.000 |
| 1005 | An | draft | Chưa có dòng | 0 nếu quy ước tổng rỗng bằng 0 |

Chỉ có **hai đơn đã xác nhận**: 1001 và 1003. Tổng số tiền dòng hàng của hai đơn này là **550.000 VND**. Những con số trên sẽ được dùng để kiểm tra kết quả truy vấn bên dưới.

## 4. Cách chuyển câu hỏi nghiệp vụ thành SQL

Thay vì nhớ lệnh rồi đoán cách ghép, hãy bắt đầu với câu hỏi rõ ràng.

Ví dụ: **“Liệt kê mã, tên những khách hàng ở Hà Nội theo mã tăng dần.”**

Ta phân tích:

| Câu hỏi nhỏ | Câu trả lời | Thành phần SQL |
| --- | --- | --- |
| Cần hàng từ đâu? | Bảng khách hàng | `FROM customers` |
| Cần cột nào? | Mã và tên | `SELECT customer_id, customer_name` |
| Chỉ giữ ai? | Thành phố Hà Nội | `WHERE city = 'Hà Nội'` |
| Cần thứ tự nào? | Mã tăng dần | `ORDER BY customer_id ASC` |

Truy vấn:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE city = 'Hà Nội'
ORDER BY customer_id ASC;
```

Kết quả:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |

Cách diễn đạt này trả lời đúng **kết quả mong muốn**, không định nghĩa phương thức quét bảng.

### 4.1. Bốn câu hỏi nên có trước khi viết `SELECT`

1. **Đơn vị một hàng kết quả là gì?** Một khách, một đơn, một dòng đơn, hay một khách trong mỗi tháng?
2. **Những nguồn dữ liệu nào phải tham gia?** Một bảng hay phải nối nhiều bảng?
3. **Điều kiện chọn/nhóm là gì?** Chỉ đơn đã xác nhận, chỉ tháng 1, chỉ nhóm có doanh thu trên ngưỡng?
4. **Kết quả phải chứa gì và theo thứ tự nào?** Các cột thường, số đếm/tổng, sắp xếp, giới hạn số hàng?

Nếu không trả lời câu hỏi thứ nhất, rất dễ **nhân số hàng** khi JOIN hoặc dùng `GROUP BY` sai mức. Ví dụ “mỗi đơn một hàng” khác hoàn toàn “mỗi dòng sản phẩm một hàng”, dù cả hai đều dùng bảng `orders`.

## 5. `SELECT`: chọn biểu thức cần trả về

Cấu trúc đơn giản:

```sql
SELECT <danh_sach_bieu_thuc>
FROM <nguon_du_lieu>;
```

Trong SQL thật, `<...>` chỉ là ký pháp minh họa ở trên, **không phải cú pháp cần gõ nguyên văn**. Ví dụ chạy được:

```sql
SELECT
    product_id,
    product_name,
    list_price_vnd
FROM products
ORDER BY product_id;
```

Kết quả gồm bốn sản phẩm mẫu.

### 5.1. `SELECT` có thể tính biểu thức, không chỉ lấy cột

```sql
SELECT
    product_name,
    list_price_vnd,
    list_price_vnd * 2 AS price_for_two_vnd
FROM products
ORDER BY product_id;
```

Ở đây, `price_for_two_vnd` là **tên cột kết quả** cho một biểu thức. Nó **không tự tạo một cột lưu trữ** trong bảng `products`.

Có thể đặt tên bằng `AS`:

```sql
SELECT
    customer_name AS name,
    city AS residence_city
FROM customers
ORDER BY customer_id;
```

Alias giúp giao diện sử dụng tên có ý nghĩa. Alias không thay tên thật của cột trong schema.

### 5.2. Tránh phụ thuộc lâu dài vào `SELECT *`

```sql
SELECT *
FROM products;
```

Câu này lấy tất cả các cột có trong phạm vi `FROM`. Nó tiện khám phá dữ liệu, nhưng trong API hoặc báo cáo ổn định thường nên **liệt kê rõ những cột cần thiết**. Nếu bảng được thêm cột nhạy cảm hoặc lớn, `SELECT *` có thể vô tình truyền nhiều dữ liệu hơn, tăng I/O và làm thay đổi hợp đồng kết quả.

### 5.3. SQL làm việc với các hàng, không phải từng phần tử trong vòng lặp ứng dụng

```sql
SELECT product_id, list_price_vnd * 1.10 AS adjusted_price
FROM products;
```

Biểu thức được áp dụng theo các hàng do truy vấn xử lý, nhưng người viết không cần tự viết vòng lặp bên ngoài để tính giá từng sản phẩm. Đây là lợi ích của cách diễn đạt **theo tập/bảng**.

## 6. `WHERE`: diễn đạt điều kiện chọn hàng

`WHERE` lọc những hàng đáp ứng một điều kiện.

```sql
SELECT order_id, customer_id, status
FROM orders
WHERE status = 'confirmed'
ORDER BY order_id;
```

Kết quả gồm đơn 1001 và 1003.

### 6.1. Các phép so sánh thường dùng

| Điều kiện | Ý nghĩa |
| --- | --- |
| `price >= 100000` | Giá ít nhất 100.000 |
| `status = 'confirmed'` | Trạng thái đúng bằng chuỗi đã cho |
| `status <> 'cancelled'` | Trạng thái khác `cancelled`, với lưu ý `NULL` |
| `category IN ('book', 'stationery')` | Thuộc một trong hai loại |
| `ordered_on BETWEEN DATE '2026-01-10' AND DATE '2026-01-12'` | Ngày nằm trong khoảng **bao gồm hai đầu** |
| `product_name LIKE 'Sách%'` | Tên bắt đầu bằng “Sách”, theo quy tắc so khớp của DBMS |
| `city IS NULL` | Thành phố thiếu giá trị SQL |
| `quantity > 1 AND unit_price_vnd >= 80000` | Cả hai điều kiện đúng |

Ví dụ lọc sản phẩm:

```sql
SELECT product_id, product_name, list_price_vnd
FROM products
WHERE category = 'electronics'
  AND list_price_vnd >= 80000
ORDER BY product_id;
```

Kết quả là USB 32GB (80.000) và Bộ chuyển đổi (150.000).

### 6.2. Dấu ngoặc thể hiện đúng ý nghĩa logic

`AND` thường có độ ưu tiên cao hơn `OR`, nên hãy dùng dấu ngoặc khi có nhiều nhánh:

```sql
SELECT product_name, category, list_price_vnd
FROM products
WHERE (category = 'book' OR category = 'stationery')
  AND list_price_vnd >= 30000
ORDER BY product_id;
```

Không nên bỏ ngoặc rồi hy vọng người đọc hoặc DBMS hiểu theo cách mình muốn. Một biểu thức sai ưu tiên có thể trả **tập dữ liệu khác** dù cú pháp hợp lệ.

### 6.3. Phân biệt lọc theo phạm vi thời gian và chuỗi

Cột `ordered_on` có kiểu `DATE`, nên dùng literal ngày:

```sql
SELECT order_id, ordered_on
FROM orders
WHERE ordered_on >= DATE '2026-01-10'
  AND ordered_on <  DATE '2026-02-01'
ORDER BY ordered_on, order_id;
```

Mẫu **đầu bao gồm, cuối không bao gồm** thường thuận tiện khi truy vấn khoảng thời gian. Với cột `TIMESTAMP`/`TIMESTAMPTZ`, còn phải xác định múi giờ và mốc thời gian, không chỉ so sánh chuỗi hiển thị.

## 7. `ORDER BY`: mô tả thứ tự mong muốn

Bản chất khai báo của SQL có một hệ quả quan trọng: **nếu không có `ORDER BY`, kết quả không có thứ tự được bảo đảm**, dù hôm nay bạn thường nhìn thấy hàng theo thứ tự khóa chính.

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC;
```

Ở đây ta yêu cầu:

1. Ngày đặt đơn mới nhất trước (`DESC`).
2. Nếu cùng ngày, đơn có `order_id` lớn hơn đứng trước.

Vì dữ liệu mẫu có các ngày khác nhau, kết quả sẽ lần lượt là 1005, 1004, 1002, 1003, 1001.

### 7.1. Vì sao cần quy tắc phá hòa (*tie-breaker*)?

Nếu sắp theo tổng đơn giảm dần và có hai đơn cùng tổng tiền, thứ tự giữa chúng **không được xác định** nếu chỉ viết `ORDER BY total_vnd DESC`.

Để phân trang ổn định hơn, bổ sung một khóa định danh:

```sql
ORDER BY total_vnd DESC, order_id ASC
```

Ngay cả khi có `ORDER BY`, dữ liệu thay đổi giữa các trang cũng có thể gây bỏ sót/lặp hàng với `OFFSET`; các màn hình có yêu cầu phân trang bền vững nên cân nhắc *keyset pagination* và snapshot phù hợp.

### 7.2. `LIMIT` chỉ nên dùng sau khi xác định thứ tự

PostgreSQL:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Kết quả là **hai đơn mới nhất theo định nghĩa sắp xếp**: 1005 và 1004. Nếu viết `LIMIT 2` mà không có `ORDER BY`, câu lệnh chỉ mô tả “lấy tối đa hai hàng”, **không** hứa đó là hai hàng đầu theo thời gian hay theo ID.

Cú pháp giới hạn số hàng khác nhau giữa DBMS: có nơi dùng `TOP`, `FETCH FIRST` hoặc những biến thể khác. `LIMIT` ở đây là cú pháp PostgreSQL.

## 8. `JOIN`: diễn đạt mối liên hệ giữa bảng

Một câu hỏi nghiệp vụ có thể cần cột thuộc nhiều bảng. Ví dụ `orders` lưu `customer_id`, còn tên khách nằm trong `customers`. `JOIN` diễn tả cách nối các hàng có liên hệ:

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.ordered_on,
    o.status
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Kết quả:

| order_id | customer_name | ordered_on | status |
| ---: | --- | --- | --- |
| 1001 | An | 2026-01-10 | confirmed |
| 1002 | An | 2026-01-12 | draft |
| 1003 | Bình | 2026-01-11 | confirmed |
| 1004 | Bình | 2026-01-13 | cancelled |
| 1005 | An | 2026-01-14 | draft |

`JOIN ... ON ...` nói “nối các hàng có khóa phù hợp”, không nói “với mỗi đơn dùng vòng lặp tuyến tính qua mọi khách”. DBMS quyết định thuật toán và đường truy cập.

### 8.1. `INNER JOIN` và `LEFT JOIN` khác nhau ở kết quả

Câu hỏi A: **“Liệt kê các khách đã có đơn, kèm đơn của họ.”**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi không xuất hiện, vì chưa có đơn.

Câu hỏi B: **“Liệt kê mọi khách, kể cả khách chưa có đơn.”**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi xuất hiện với `order_id = NULL` trong **kết quả nối**, dù bảng `orders` không có một đơn nào có `order_id = NULL`. Giá trị `NULL` phía phải là cách `LEFT JOIN` biểu diễn **không có hàng phù hợp**.

### 8.2. Một–nhiều làm tăng số hàng kết quả

Với `customers JOIN orders`, An xuất hiện **ba hàng** vì có ba đơn. Điều này không có nghĩa bảng `customers` chứa ba bản ghi An. Số hàng **sau JOIN** phản ánh số cặp phù hợp.

Nếu nối tiếp tới `order_items`, đơn 1001 xuất hiện **hai hàng** vì có hai dòng sản phẩm. Đây là lý do khi người dùng yêu cầu “mỗi đơn một hàng”, ta cần xem xét **tổng hợp** thay vì chỉ JOIN.

### 8.3. Điều kiện trên bảng phải trong `LEFT JOIN`

Cần “mọi khách, kèm các đơn đã xác nhận nếu có”:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'confirmed'
ORDER BY c.customer_id, o.order_id;
```

Kết quả có An–1001, Bình–1003 và Chi–`NULL`.

Nếu đưa điều kiện `o.status = 'confirmed'` từ `ON` xuống `WHERE`, Chi sẽ **biến mất**: những hàng không có đơn có `o.status = NULL`, so sánh này cho `UNKNOWN` và `WHERE` loại chúng. Hai câu SQL đều hợp lệ, nhưng **diễn tả hai tập kết quả khác nhau**.

### 8.4. Vì sao `ON` cần điều kiện đúng?

Một lỗi nghiêm trọng là quên điều kiện nối:

```sql
-- Chỉ dùng khi thật sự cần mọi cặp khách × đơn.
SELECT c.customer_id, o.order_id
FROM customers AS c
CROSS JOIN orders AS o;
```

Với 3 khách và 5 đơn, `CROSS JOIN` trả **15 cặp**. Một truy vấn JOIN viết sai có thể tạo quá nhiều hàng hoặc tổng tiền bị nhân lên; số hàng kết quả bất thường là tín hiệu cần kiểm tra điều kiện nối và khóa.

## 9. `GROUP BY` và các hàm tổng hợp: hỏi về nhóm thay vì từng hàng

Câu hỏi **“Mỗi khách có bao nhiêu đơn hàng?”** yêu cầu **một hàng kết quả cho mỗi khách**, không phải một hàng cho mỗi đơn.

Các hàm tổng hợp thường gặp:

| Hàm | Ý nghĩa cơ bản |
| --- | --- |
| `COUNT(*)` | Đếm các hàng trong phạm vi đang xét |
| `COUNT(column)` | Đếm các giá trị của cột **không `NULL`** |
| `COUNT(DISTINCT column)` | Đếm các giá trị phân biệt **không `NULL`** |
| `SUM(expression)` | Tổng của các giá trị số không `NULL` |
| `AVG(expression)` | Trung bình của các giá trị số không `NULL` |
| `MIN(expression)` | Giá trị nhỏ nhất trong nhóm |
| `MAX(expression)` | Giá trị lớn nhất trong nhóm |

### 9.1. Đếm số đơn theo khách

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_name | order_count |
| --- | ---: |
| An | 3 |
| Bình | 2 |
| Chi | 0 |

**Vì sao `COUNT(o.order_id)` chứ không phải `COUNT(*)`?** Sau `LEFT JOIN`, Chi vẫn có một hàng kết quả nối rỗng, trong đó `o.order_id IS NULL`. `COUNT(*)` đếm hàng nối rỗng thành 1; `COUNT(o.order_id)` chỉ đếm các đơn thực sự khớp.

### 9.2. Tổng số tiền theo đơn

Đơn giá tại thời điểm mua thuộc `order_items`. Ta tính:

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

Kết quả gồm đơn 1001 = 270.000, 1002 = 80.000, 1003 = 280.000, 1004 = 150.000. **Đơn 1005 không có dòng nên không xuất hiện** trong truy vấn từ `order_items`.

Nếu cần **mọi đơn, kể cả đơn chưa có dòng**, hãy bắt đầu từ `orders` và `LEFT JOIN`:

```sql
SELECT
    o.order_id,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Kết quả có thêm đơn 1005 với tổng 0. `SUM` trên nhóm không có giá trị số phù hợp thường trả SQL `NULL`; `COALESCE(..., 0)` áp dụng **quy ước nghiệp vụ của ví dụ rằng đơn rỗng có tổng bằng 0**.

### 9.3. `GROUP BY` thay đổi đơn vị của hàng kết quả

Đối chiếu:

```sql
-- Một hàng cho mỗi dòng đơn.
SELECT order_id, line_no, quantity
FROM order_items
ORDER BY order_id, line_no;

-- Một hàng cho mỗi đơn có ít nhất một dòng.
SELECT order_id, SUM(quantity) AS total_units
FROM order_items
GROUP BY order_id
ORDER BY order_id;
```

Một câu trả lời đúng phải khớp **mức chi tiết (*grain*)** của yêu cầu. Nếu người dùng hỏi “mỗi đơn có bao nhiêu sản phẩm”, cần làm rõ là **bao nhiêu dòng/loại hàng** (`COUNT(*)`) hay **bao nhiêu đơn vị** (`SUM(quantity)`).

### 9.4. Cột trong `SELECT` phải có ý nghĩa theo nhóm

Trong câu có `GROUP BY`, các cột thường ở `SELECT` phải được nhóm hoặc được xác định hợp lệ theo ngữ nghĩa và quy tắc của DBMS; biểu thức tổng hợp như `SUM`, `COUNT` thì tính trên mỗi nhóm.

Ví dụ này không diễn đạt rõ một kết quả cho mỗi khách:

```sql
-- Sai về mục tiêu và thường bị PostgreSQL từ chối:
-- SELECT customer_id, order_id, COUNT(*)
-- FROM orders
-- GROUP BY customer_id;
```

Trong một nhóm khách có **nhiều order_id**, nên không có một `order_id` duy nhất để chọn một cách có ý nghĩa. Muốn mỗi khách một hàng thì bỏ `order_id` khỏi `SELECT`, hoặc thay yêu cầu bằng một phép tổng hợp phù hợp.

## 10. `HAVING`: lọc nhóm sau khi tổng hợp

`WHERE` diễn đạt điều kiện trên **những hàng đi vào phép nhóm**; `HAVING` diễn đạt điều kiện **trên nhóm kết quả**.

Yêu cầu: **“Khách hàng nào có ít nhất hai đơn?”**

```sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count
FROM orders AS o
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

Kết quả: An (`customer_id = 1`) có 3 đơn, Bình (`customer_id = 2`) có 2 đơn. Chi không có đơn nên không tạo nhóm khi bắt đầu từ `orders`.

Yêu cầu khác: **“Khách nào có ít nhất một đơn đã xác nhận?”** Ta có thể dùng `WHERE` lọc trạng thái rồi `GROUP BY`:

```sql
SELECT
    o.customer_id,
    COUNT(*) AS confirmed_count
FROM orders AS o
WHERE o.status = 'confirmed'
GROUP BY o.customer_id
HAVING COUNT(*) >= 1
ORDER BY o.customer_id;
```

Kết quả An = 1, Bình = 1. Điều kiện `WHERE` đã loại đơn `draft` và `cancelled` **trước khi nhóm theo ngữ nghĩa truy vấn**.

### 10.1. So sánh `WHERE` và `HAVING`

| Câu hỏi | Vị trí diễn đạt thường phù hợp |
| --- | --- |
| Chỉ xét đơn có trạng thái `confirmed` | `WHERE status = 'confirmed'` |
| Chỉ xét dòng có `quantity > 1` | `WHERE quantity > 1` |
| Chỉ giữ những nhóm khách có ít nhất 2 đơn | `HAVING COUNT(*) >= 2` |
| Chỉ giữ nhóm đơn có tổng tiền vượt 200.000 | `HAVING SUM(...) > 200000` |

Một sai lầm phổ biến là viết `WHERE COUNT(*) >= 2`. Điều kiện đếm nhóm không thuộc giai đoạn lọc từng hàng; hãy sử dụng `HAVING` hoặc một truy vấn con phù hợp.

## 11. Đi từ yêu cầu hoàn chỉnh tới một câu SQL

Yêu cầu đầu bài: **“Danh sách đơn đã xác nhận kèm khách hàng và tổng tiền, từ đơn lớn nhất đến nhỏ nhất.”**

Hãy tách thành các thành phần:

- **Mỗi hàng kết quả** tương ứng **một đơn đã xác nhận**.
- Nguồn tên khách là `customers`.
- Nguồn trạng thái và mã đơn là `orders`.
- Nguồn lượng mua và đơn giá là `order_items`.
- Tổng tiền là `SUM(quantity * unit_price_vnd)` theo đơn.
- Thứ tự là tổng giảm dần, rồi mã đơn tăng dần để phá hòa.

Truy vấn:

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'confirmed'
GROUP BY o.order_id, c.customer_name
ORDER BY total_vnd DESC, o.order_id ASC;
```

Kết quả từ dữ liệu mẫu:

| order_id | customer_name | total_vnd |
| ---: | --- | ---: |
| 1003 | Bình | 280.000 |
| 1001 | An | 270.000 |

**Lưu ý giới hạn của ví dụ:** vì dùng `JOIN order_items` nên một đơn đã xác nhận **không có dòng** sẽ không xuất hiện. Bộ dữ liệu mẫu không có trường hợp này. Nếu nghiệp vụ cho phép đơn `confirmed` rỗng nhưng vẫn phải hiển thị, cần `LEFT JOIN order_items` và `COALESCE(SUM(...),0)`, hoặc cấm đơn rỗng qua quy tắc xác nhận.

### 11.1. Cùng yêu cầu, cách diễn đạt SQL khác

Có thể tính tổng trước rồi JOIN:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_name,
    t.total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_totals AS t
    ON t.order_id = o.order_id
WHERE o.status = 'confirmed'
ORDER BY t.total_vnd DESC, o.order_id ASC;
```

Trên dữ liệu mẫu, truy vấn này cho **cùng hai hàng**. `WITH ... AS` đặt tên cho một **biểu thức bảng chung (Common Table Expression, CTE)**, giúp chia một yêu cầu lớn thành các phần logic dễ hiểu. Một CTE **không nhất thiết là một bảng vật lý được lưu**; cách DBMS tối ưu hoặc materialize nó phụ thuộc phiên bản, cú pháp và kế hoạch thực thi.

Chúng ta có thể mô tả cùng một ý nghĩa bằng nhiều câu SQL khác nhau; **truy vấn được chọn cần đúng trước, rõ ràng và dễ bảo trì, rồi mới đo hiệu năng**.

## 12. Thứ tự viết câu SQL và thứ tự xử lý logic

Khi nhìn truy vấn:

```sql
SELECT ...
FROM ...
JOIN ... ON ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...
LIMIT ...;
```

Người mới học có thể nghĩ DBMS sẽ thực thi chính xác **từ dòng đầu tiên xuống dòng cuối**. Đó là cách hiểu chưa đúng về **ngữ nghĩa truy vấn**.

Một mô hình học tập hữu ích về **thứ tự xử lý logic** là:

1. **`FROM` và `JOIN ... ON`**: xác định những hàng nguồn và phép nối.
2. **`WHERE`**: lọc các hàng theo điều kiện.
3. **`GROUP BY`**: nhóm những hàng còn lại.
4. **`HAVING`**: lọc các nhóm.
5. **`SELECT`**: tạo các biểu thức/cột kết quả.
6. **`DISTINCT`**, nếu có: loại những hàng kết quả trùng.
7. **`ORDER BY`**: sắp xếp kết quả theo yêu cầu.
8. **`LIMIT` / `OFFSET`**: chọn một phần hàng theo cú pháp tương ứng.

```mermaid
flowchart TD
    A["FROM + JOIN / ON<br/>Nguồn và quan hệ"] --> B["WHERE<br/>Giữ hàng phù hợp"]
    B --> C["GROUP BY<br/>Tạo nhóm"]
    C --> D["HAVING<br/>Giữ nhóm phù hợp"]
    D --> E["SELECT<br/>Tạo cột/biểu thức đầu ra"]
    E --> F["DISTINCT (nếu có)<br/>Loại hàng trùng"]
    F --> G["ORDER BY<br/>Xác định thứ tự"]
    G --> H["LIMIT / OFFSET<br/>Lấy phần kết quả"]
```

**Quan trọng:** đây là **mô hình ngữ nghĩa để lý giải câu SQL cơ bản**, **không phải** mệnh lệnh buộc DBMS phải chạy vật lý đúng thứ tự đó. Bộ tối ưu có thể đẩy điều kiện lọc, chọn chỉ mục, đổi thứ tự JOIN hoặc dùng thuật toán tổng hợp khác miễn bảo toàn ngữ nghĩa trong điều kiện áp dụng. Các tính năng như hàm cửa sổ, tập hợp, subquery, `LATERAL` và biểu thức biến động có những chi tiết bổ sung vượt ngoài sơ đồ nhập môn này.

### 12.1. Vì sao alias của `SELECT` không luôn dùng được trong `WHERE`?

```sql
-- Không đúng với PostgreSQL:
-- SELECT quantity * unit_price_vnd AS line_total
-- FROM order_items
-- WHERE line_total >= 200000;
```

`WHERE` không được diễn đạt theo một alias vừa tạo trong cùng danh sách `SELECT` của truy vấn này. Thay bằng biểu thức gốc:

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total
FROM order_items
WHERE quantity * unit_price_vnd >= 200000
ORDER BY order_id, line_no;
```

Kết quả có dòng (1001,1) với 240.000. Nếu muốn tái sử dụng alias trong điều kiện và công thức dài, có thể dùng **truy vấn con** hoặc **CTE**.

### 12.2. `ORDER BY` có thể dùng tên cột đầu ra

```sql
SELECT
    order_id,
    quantity * unit_price_vnd AS line_total
FROM order_items
ORDER BY line_total DESC, order_id;
```

Trong PostgreSQL, `ORDER BY` có thể tham chiếu alias `line_total` theo quy tắc của SQL. Đây là lý do phải phân biệt **quy tắc phạm vi tên** với sơ đồ “thứ tự logic” nói trên; DBMS không nhất thiết thực hiện các phép tính đúng thành một pipeline tuần tự duy nhất.

## 13. SQL xử lý bản ghi trùng theo ngữ nghĩa đa tập (*bag*)

Mô hình quan hệ toán học nói về **tập hợp**, nơi một bộ không xuất hiện hai lần. Nhưng câu `SELECT` trong SQL thường trả kết quả theo **ngữ nghĩa đa tập/bag**: hai hàng **giống hệt ở các cột được chọn** vẫn có thể xuất hiện nhiều lần trừ khi yêu cầu loại trùng.

Ví dụ:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả: `1, 1, 1, 2, 2` vì An có ba đơn và Bình có hai đơn.

Nếu chỉ cần **danh sách mã khách phân biệt có đơn**:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả: `1, 2`.

### 13.1. `DISTINCT` không sửa dữ liệu bảng gốc

`DISTINCT` chỉ thay cách tạo **kết quả của truy vấn**; nó không xóa những đơn hàng hoặc cột nào trong bảng `orders`.

Nếu cần bảo đảm không tồn tại **hai bản ghi nghiệp vụ trùng theo một khóa**, phải dùng `PRIMARY KEY`/`UNIQUE` hoặc ràng buộc tương ứng ở DBMS. Không dùng `DISTINCT` để che dấu một JOIN sai tạo ra dữ liệu nhân lên.

### 13.2. Đếm hàng và đếm giá trị phân biệt

```sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(DISTINCT customer_id) AS customers_with_orders
FROM orders;
```

Kết quả: `order_rows = 5`, `customers_with_orders = 2`. Câu hỏi “có bao nhiêu đơn?” và “có bao nhiêu khách đã đặt đơn?” là hai phép đếm **khác đơn vị**, dù sử dụng cùng bảng.

## 14. SQL `NULL` và logic ba giá trị

Một nền tảng quan trọng khi diễn đạt điều kiện là **SQL `NULL`**. Nó biểu diễn một giá trị vắng mặt/chưa xác định, không đồng nhất với số 0 hay chuỗi rỗng.

Trong logic điều kiện SQL, ngoài `TRUE` và `FALSE` còn có `UNKNOWN`. Ví dụ phép so sánh thông thường với `NULL` thường trả `UNKNOWN`:

```sql
SELECT
    NULL = NULL    AS equal_nulls,
    5 <> NULL      AS different_from_null,
    NULL IS NULL   AS test_is_null;
```

Hai biểu thức đầu có kết quả SQL `NULL` (diễn tả `UNKNOWN` trong ngữ cảnh điều kiện), còn `NULL IS NULL` cho `TRUE`.

### 14.1. `WHERE` chỉ giữ điều kiện `TRUE`

```sql
-- Không tìm được hàng có NULL:
-- SELECT ... WHERE some_column = NULL;

-- Đúng:
SELECT customer_id, customer_name
FROM customers
WHERE city IS NOT NULL
ORDER BY customer_id;
```

Trong dữ liệu mẫu, `city NOT NULL` nên ba khách đều được lấy. Nếu một cột được phép `NULL`, dùng `IS NULL` hoặc `IS NOT NULL` theo ý nghĩa nghiệp vụ.

### 14.2. `NULL` trong tổng hợp

Một số hàm tổng hợp như `SUM(column)` bỏ qua các giá trị đầu vào SQL `NULL`; nếu không có giá trị số hợp lệ, `SUM` có thể trả `NULL`. `COUNT(column)` không đếm những hàng có giá trị cột `NULL`, còn `COUNT(*)` đếm mọi hàng trong nhóm/kết quả đầu vào.

Trong `LEFT JOIN`, phần bên phải không có hàng phù hợp được biểu diễn bằng `NULL`, nên công thức đếm đúng thường là `COUNT(right_table.primary_key)`.

### 14.3. `NOT IN` có thể gây kết quả bất ngờ

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::BIGINT)
)
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT id FROM excluded_ids
)
ORDER BY c.customer_id;
```

Câu này có thể **không trả hàng nào** vì `NULL` ở tập con làm phép so sánh “không nằm trong” nhận `UNKNOWN` cho các mã không bằng 2. Nếu muốn loại khách có mã khớp một hàng không null, thường có thể dùng `NOT EXISTS`:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::BIGINT)
)
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_ids AS x
    WHERE x.id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả là 1 và 3. Đây là lý do **viết câu SQL đúng cú pháp** chưa đủ; phải hiểu ngữ nghĩa `NULL` của biểu thức.

## 15. Truy vấn con và CTE: chia nhỏ câu hỏi lớn

Đôi khi cách tốt nhất để diễn đạt kết quả mong muốn là chia nó thành những bước logic đặt tên, dù DBMS có thể tối ưu lại khi thực thi.

### 15.1. Truy vấn con (*subquery*) để lọc theo một tập kết quả khác

Yêu cầu: **“Liệt kê khách hàng đã từng có ít nhất một đơn xác nhận.”**

Có thể dùng `EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Kết quả: An và Bình. `EXISTS` diễn tả **sự tồn tại của ít nhất một hàng phù hợp**, không cần nhân bản khách theo số đơn.

Yêu cầu đối ngược “khách chưa từng có đơn xác nhận”:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Kết quả: Chi.

### 15.2. CTE cho phép đặt tên một kết quả trung gian logic

Yêu cầu: **“Tính tổng của các đơn đã xác nhận, rồi cộng theo khách.”**

```sql
WITH confirmed_order_totals AS (
    SELECT
        o.customer_id,
        o.order_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'confirmed'
    GROUP BY o.customer_id, o.order_id
)
SELECT
    c.customer_name,
    COALESCE(SUM(t.total_vnd), 0) AS confirmed_revenue_vnd
FROM customers AS c
LEFT JOIN confirmed_order_totals AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_name | confirmed_revenue_vnd |
| --- | ---: |
| An | 270.000 |
| Bình | 280.000 |
| Chi | 0 |

CTE `confirmed_order_totals` biểu diễn **một hàng trên mỗi đơn đã xác nhận** có dòng hàng. Câu ngoài **gom tiếp theo khách** và vẫn giữ Chi thông qua `LEFT JOIN`.

Đọc tên CTE như một khái niệm nghiệp vụ giúp người bảo trì hiểu câu hỏi. Tuy nhiên, không coi CTE là một “bảng trung gian trên đĩa” bắt buộc; bộ tối ưu có thể thay đổi cách thực thi.

### 15.3. Vì sao cần thống nhất công thức doanh thu?

Truy vấn trên cố ý chỉ tính `status='confirmed'`. Nếu đội khác tính cả `draft` hay `cancelled`, hai bảng báo cáo sẽ không đồng nhất dù từng truy vấn đều đúng cú pháp.

Khi khai báo các chỉ số như doanh thu, số lượng khách mua, số đơn hoàn tất, cần định nghĩa:

- Trạng thái nào được tính?
- Mốc thời gian dùng là khi đặt, khi xác nhận hay khi thanh toán?
- Đơn giá/thuế/giảm giá và hoàn tiền được xử lý thế nào?
- Dữ liệu chưa có dòng hoặc bị `NULL` sẽ được diễn giải ra sao?
- Một hàng kết quả đại diện cho đơn, khách hay khách–ngày?

SQL diễn đạt **chính xác yêu cầu ta viết**; nó không tự biết yêu cầu nghiệp vụ chưa được nói rõ.

## 16. Các phép tập hợp: kết hợp kết quả khai báo

SQL có thể kết hợp những result set tương thích về số lượng và kiểu cột bằng các phép như `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT` (khả năng/cú pháp tùy DBMS).

Ví dụ **“Danh sách mã khách có đơn xác nhận hoặc mã khách ở Hà Nội”**:

```sql
SELECT customer_id
FROM orders
WHERE status = 'confirmed'

UNION

SELECT customer_id
FROM customers
WHERE city = 'Hà Nội'

ORDER BY customer_id;
```

Kết quả: `1, 2`. `UNION` loại các hàng trùng theo ngữ nghĩa của phép tập hợp kết quả. Nếu dùng `UNION ALL`, các hàng từ hai vế được giữ lại kể cả khi trùng.

| Toán tử | Mục đích |
| --- | --- |
| `UNION` | Kết hợp kết quả và loại hàng trùng |
| `UNION ALL` | Kết hợp kết quả, giữ lại các hàng trùng |
| `INTERSECT` | Những hàng xuất hiện ở cả hai kết quả |
| `EXCEPT` | Những hàng có ở kết quả thứ nhất nhưng không ở kết quả thứ hai |

Điều quan trọng là **hai vế phải tương thích về cấu trúc kết quả**, và `ORDER BY` cuối thường áp dụng cho **kết quả ghép cuối cùng**, không nên dựa vào thứ tự vật lý của từng phần.

## 17. SQL không quyết định trước kế hoạch vật lý: công việc của bộ tối ưu

Xét lại truy vấn:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

DBMS có thể cân nhắc:

- Đọc bảng `orders` rồi lọc trạng thái.
- Dùng một chỉ mục nếu phù hợp.
- Nối với `customers` bằng **nested loop**, **hash join** hoặc **merge join** nếu hệ thống hỗ trợ và kế hoạch thích hợp.
- Dùng thống kê phân bố dữ liệu để ước lượng có bao nhiêu hàng qua từng bước.
- Thay đổi thứ tự các phép JOIN trong những trường hợp biến đổi bảo toàn ngữ nghĩa.

**SQL mô tả *cái gì*, bộ tối ưu quyết định phần lớn *làm như thế nào*.** Đây là tính chất nền tảng của cách viết truy vấn khai báo.

### 17.1. `EXPLAIN` cho biết kế hoạch dự kiến

PostgreSQL:

```sql
EXPLAIN
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

`EXPLAIN` giúp quan sát một kế hoạch mà DBMS chọn. Nó **không chạy truy vấn chính để thu thập thời gian thực** nếu không dùng chế độ thực thi như `EXPLAIN ANALYZE`.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

Với `ANALYZE`, PostgreSQL thực sự thực thi câu truy vấn để đo. Trong ví dụ là `SELECT`, nhưng **cẩn thận với `EXPLAIN ANALYZE` trên lệnh sửa dữ liệu**, vì nó có thể thực thi `INSERT`/`UPDATE`/`DELETE`. Khi khảo sát lệnh ghi, cần môi trường thử hoặc transaction/rollback phù hợp.

### 17.2. Chỉ mục giúp một số truy vấn nhưng không đổi ý nghĩa

Ví dụ:

```sql
CREATE INDEX idx_orders_status_customer
ON orders (status, customer_id);
```

Chỉ mục có thể có ích nếu phần lớn bảng không ở trạng thái `confirmed` hoặc nếu điều kiện lọc/ghép phù hợp. Nhưng với **5 hàng mẫu**, DBMS có thể chọn quét tuần tự vì nhanh hơn. Không có quy tắc “tạo chỉ mục là query chắc chắn chạy nhanh” hay “query khai báo luôn được tối ưu hoàn hảo”.

Chỉ mục **không thay thế** `PRIMARY KEY`/`FOREIGN KEY`/`CHECK` về ý nghĩa dữ liệu. Ngược lại, cú pháp SQL đúng không tự bảo đảm query chạy nhanh trên hàng triệu hàng. **Đúng nghĩa trước, đo kế hoạch sau**.

### 17.3. Vì sao hai câu SQL cùng ý nghĩa vẫn có thể khác hiệu năng?

Một số cấu trúc có thể làm bộ tối ưu dễ/khó ước lượng hoặc biến đổi:

- Điều kiện lọc trên cột đã có chỉ mục hay trên một biểu thức ép kiểu.
- Số lần đọc dữ liệu và mức chọn lọc của điều kiện.
- `JOIN` nhiều bảng hoặc truy vấn con tương quan.
- `GROUP BY`/`DISTINCT` trên tập trung gian lớn.
- CTE, window function và biểu thức biến động.
- Thứ tự/trang dữ liệu yêu cầu `ORDER BY`/`LIMIT`.

Không có lý do để đoán “viết ngắn nhất là nhanh nhất”. Mục tiêu của bài nhập môn là **phân biệt ngữ nghĩa khai báo với kế hoạch thực thi**, rồi học dần cách đo và tối ưu.

## 18. SQL biểu đạt cả dữ liệu cần thay đổi: `INSERT`, `UPDATE`, `DELETE`

Một phần của nền tảng SQL là hiểu việc sửa dữ liệu vẫn hướng tới **một tập hàng hoặc trạng thái mong muốn**.

### 18.1. Thêm hàng với `INSERT`

```sql
BEGIN;

INSERT INTO customers (customer_id, customer_name, city)
VALUES (4, 'Dũng', 'Huế');

SELECT customer_id, customer_name
FROM customers
WHERE customer_id = 4;

ROLLBACK;
```

Trong transaction, truy vấn thấy Dũng. Sau `ROLLBACK`, hàng vừa thêm không còn tồn tại trong trạng thái dữ liệu đã hoàn tác.

### 18.2. Sửa hàng theo điều kiện với `UPDATE`

```sql
BEGIN;

UPDATE customers
SET city = 'Hải Phòng'
WHERE customer_id = 1;

SELECT customer_id, city
FROM customers
WHERE customer_id = 1;

ROLLBACK;
```

`UPDATE` ở đây diễn tả: “các hàng khách có mã 1 phải có `city` bằng giá trị mới”. Không cần chỉ định DBMS phải tìm vị trí bản ghi trong trang đĩa thế nào.

**Cẩn thận:** nếu thiếu `WHERE`, `UPDATE customers SET city=...` sẽ áp dụng cho **mọi hàng** của bảng (nếu không có cơ chế ngăn khác). Tính khai báo không khiến SQL tự hiểu rằng “chỉ muốn sửa một người”.

### 18.3. Xóa theo điều kiện với `DELETE`

```sql
BEGIN;

DELETE FROM orders
WHERE order_id = 1005;

SELECT order_id FROM orders WHERE order_id = 1005;

ROLLBACK;
```

Đơn 1005 không có dòng hàng nên có thể xóa trong ví dụ này; đơn có dòng tham chiếu có thể bị ngăn bởi `FOREIGN KEY` và chính sách xóa tương ứng. `ROLLBACK` giữ nguyên dữ liệu mẫu.

**Không dùng `DELETE FROM orders;` nếu chỉ muốn xóa một đơn**: khi thiếu điều kiện, lệnh nhắm đến toàn bộ hàng của bảng và còn có thể bị FK ngăn tùy schema.

### 18.4. DDL: mô tả cấu trúc dữ liệu và ràng buộc

`CREATE TABLE` ở mục 3 là một ví dụ của **Data Definition Language (DDL)**. Khóa và constraint giúp DBMS bảo vệ tính đúng đắn của những thao tác ghi:

- `PRIMARY KEY`: định danh duy nhất, không `NULL`.
- `FOREIGN KEY`: tham chiếu tới hàng hợp lệ ở bảng đích theo ngữ nghĩa constraint.
- `NOT NULL`: không chấp nhận SQL `NULL` ở cột bắt buộc.
- `CHECK`: hạn chế miền giá trị theo điều kiện khai báo.
- `UNIQUE`: ngăn trùng theo quy tắc DBMS, cần lưu ý xử lý `NULL` khác nhau giữa các hệ.

**SQL không chỉ là một ngôn ngữ “lấy dữ liệu ra”**; nó còn cho phép khai báo **dữ liệu hợp lệ được phép có cấu trúc và quan hệ như thế nào**.

## 19. Giao dịch: nhiều lệnh khai báo tạo thành một thay đổi nguyên tử

Có những yêu cầu không thể mô tả đúng bằng một thao tác đơn lẻ. Ví dụ “xác nhận một đơn sau khi kiểm tra đủ dữ liệu” hoặc “chuyển tiền từ tài khoản A sang B” có thể cần nhiều bước đọc, kiểm tra và ghi.

**Transaction** nhóm những thao tác theo một ranh giới cam kết. `COMMIT` ghi nhận những thay đổi hợp lệ trong transaction; `ROLLBACK` hoàn tác những thay đổi chưa commit theo bảo đảm DBMS.

Một ví dụ an toàn để minh họa cập nhật trạng thái đơn:

```sql
BEGIN;

UPDATE orders
SET status = 'confirmed'
WHERE order_id = 1002
  AND status = 'draft';

SELECT order_id, status
FROM orders
WHERE order_id = 1002;

ROLLBACK;
```

Trong transaction, đơn 1002 có thể hiển thị `confirmed`. Sau rollback, trạng thái trở lại `draft` theo dữ liệu mẫu.

### 19.1. Ngôn ngữ khai báo không thay thế quy tắc nghiệp vụ nhiều bước

Lệnh trên **chưa kiểm tra** tồn kho, thanh toán, giới hạn tín dụng, quyền người dùng hoặc việc tạo sự kiện xác nhận. Trong hệ thực tế, transaction phải bao gồm đúng những thao tác cần nguyên tử và có cơ chế đồng thời phù hợp.

Các tính chất ACID thường được nhắc đến:

| Tính chất | Ý nghĩa khái quát |
| --- | --- |
| **Atomicity** | Các thay đổi trong transaction được commit/rollback theo ranh giới nguyên tử |
| **Consistency** | Transaction hợp lệ phải bảo toàn những bất biến được hệ thống khai báo và thực thi |
| **Isolation** | Quy định mức tác động lẫn nhau của các transaction đồng thời |
| **Durability** | Thay đổi đã commit được bảo vệ theo cam kết bền vững của DBMS |

**Không nên hiểu `BEGIN ... COMMIT` tự bảo vệ mọi quy tắc về tồn kho hoặc số dư.** Có thể cần cập nhật có điều kiện, khóa hàng, isolation thích hợp và retry. SQL cho phép khai báo điều kiện thay đổi, nhưng người thiết kế vẫn chịu trách nhiệm xác định **điều kiện nào phản ánh nghiệp vụ**.

### 19.2. Cập nhật có điều kiện để tránh dữ liệu âm

Giả sử bảng `inventory` trong một hệ thống thực tế có `stock_qty`. Một câu SQL có thể diễn đạt bất biến cần giữ trực tiếp trong điều kiện:

```sql
-- Minh họa trên một bảng inventory giả định;
-- bảng này không nằm trong bộ dữ liệu mẫu mục 3.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

Đây là **ví dụ riêng, không chạy độc lập trên bốn bảng của bài**. Ý tưởng là thay đổi có điều kiện: chỉ giảm tồn nếu số lượng còn đủ. Ứng dụng phải kiểm tra **số hàng được cập nhật**; nếu không có hàng được trả, không được tự coi giao dịch mua đã thành công. Các nghiệp vụ thực còn cần transaction phối hợp với đơn và thanh toán.

## 20. Truy vấn có tham số: khai báo kết quả nhưng không nối chuỗi đầu vào

Truy vấn SQL thường có điều kiện thay đổi theo request, ví dụ chọn đơn của một khách có `customer_id` được người dùng gửi lên.

Không nên dựng câu SQL bằng cách nối trực tiếp chuỗi không tin cậy:

```text
KHÔNG NÊN:
sql := "SELECT ... FROM orders WHERE customer_id = " + user_input
```

Dữ liệu đầu vào có thể bị diễn giải thành **một phần cú pháp SQL**, tạo lỗ hổng SQL injection.

Với PostgreSQL và driver hỗ trợ binding, dạng câu SQL có thể là:

```sql
SELECT order_id, ordered_on, status
FROM orders
WHERE customer_id = $1
ORDER BY ordered_on DESC, order_id DESC;
```

`$1` là **tham số được driver/DBMS gắn giá trị**, không phải nội dung SQL tự được thay bằng nối chuỗi. Nếu cần ví dụ chạy trực tiếp trong PostgreSQL, có thể dùng `PREPARE` / `EXECUTE`:

```sql
PREPARE orders_for_customer(BIGINT) AS
SELECT order_id, ordered_on, status
FROM orders
WHERE customer_id = $1
ORDER BY ordered_on DESC, order_id DESC;

EXECUTE orders_for_customer(1);

DEALLOCATE orders_for_customer;
```

Kết quả cho khách 1 gồm đơn 1005, 1002, 1001 theo ngày giảm dần.

**Truy vấn có tham số** giúp phân biệt **cú pháp truy vấn đã định nghĩa** và **giá trị đầu vào**. Nó không thay thế xác thực quyền và quy tắc nghiệp vụ, nhưng là thành phần quan trọng để sử dụng SQL an toàn.

## 21. Từ SQL chuẩn đến phương ngữ của từng DBMS

SQL có tiêu chuẩn quốc tế và những phần chung rất rộng như `SELECT`, `FROM`, `WHERE`, `JOIN`, `GROUP BY` và nhiều ràng buộc. Nhưng mỗi DBMS có **phương ngữ (dialect)** và tập tính năng riêng.

| Chủ đề | Khác biệt thường gặp |
| --- | --- |
| Kiểu dữ liệu | `BOOLEAN`, `NUMERIC`, `TIMESTAMP`, JSON, kiểu ngày/giờ và các biến thể |
| Giới hạn số hàng | `LIMIT`, `TOP`, `FETCH FIRST` |
| Tự sinh khóa | Identity, sequence, auto-increment |
| Xung đột khi INSERT | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE` tùy DBMS |
| Chuỗi và collation | Chữ hoa/thường, Unicode, khoảng trắng, `LIKE` |
| `NULL` | Thứ tự sắp xếp, xử lý `UNIQUE` và chuỗi rỗng |
| CTE/window/JSON | Mức hỗ trợ, cú pháp và khả năng tối ưu |
| Transaction và khóa | Isolation, cú pháp khóa, khả năng DDL trong transaction |
| Kế hoạch truy vấn | Công cụ `EXPLAIN`/query plan và thuật toán khác nhau |

Không nên học SQL bằng cách ghi nhớ cú pháp PostgreSQL rồi khẳng định **mọi đoạn SQL chạy giống nhau** trong MySQL, SQL Server, Oracle và SQLite. Hãy tách **tư duy kết quả mong muốn** khỏi **cú pháp của hệ cụ thể**.

## 22. Những lỗi tư duy thường gặp khi học SQL khai báo

| Nhầm lẫn | Vì sao sai | Cách suy nghĩ đúng |
| --- | --- | --- |
| “SQL phải chạy từ `SELECT` xuống `FROM` theo thứ tự tôi viết.” | Cấu trúc cú pháp không phải kế hoạch vật lý | Hiểu mô hình xử lý logic và vai trò của optimizer |
| “Không có `ORDER BY` mà vẫn thấy ID tăng dần nên luôn có thứ tự.” | Kết quả không cam kết thứ tự nếu không yêu cầu | Viết `ORDER BY` rõ, có khóa phá hòa |
| “`JOIN` luôn tạo một hàng trên mỗi đơn.” | Quan hệ 1:N có thể nhân hàng | Xác định **grain** của kết quả |
| “`LEFT JOIN` cộng `WHERE` bên phải luôn giữ mọi hàng trái.” | `WHERE` có thể loại những hàng nối rỗng | Phân biệt điều kiện ở `ON` và `WHERE` |
| “`COUNT(*)` sau `LEFT JOIN` đếm đúng số hàng con.” | Hàng không có con vẫn cho một hàng nối rỗng | Dùng `COUNT(child.pk)` khi đếm hàng con |
| “`SELECT DISTINCT` sửa được lỗi trùng dữ liệu.” | Chỉ loại trùng của kết quả; không bảo vệ bảng | Dùng khóa và constraint đúng |
| “`NULL = NULL` cho `TRUE`.” | SQL dùng logic ba giá trị | Dùng `IS NULL` và so sánh null-safe khi phù hợp |
| “`WHERE` dùng `COUNT(*)` để lọc nhóm.” | Điều kiện nhóm thuộc `HAVING` hoặc truy vấn ngoài | Lọc từng hàng bằng `WHERE`, lọc nhóm bằng `HAVING` |
| “Alias ở `SELECT` luôn dùng được trong `WHERE`.” | Phạm vi tên/logic truy vấn khác | Lặp biểu thức hoặc dùng CTE/truy vấn con |
| “Lấy doanh thu chỉ cần `SUM` mọi đơn.” | Cần biết trạng thái hợp lệ, tiền tệ và thời điểm | Định nghĩa nghiệp vụ trước khi viết SQL |
| “Không có chỉ mục thì SQL không chạy được.” | DBMS có thể quét bảng | Chỉ mục là đường tối ưu, không phải cú pháp truy vấn |
| “Câu SQL ngắn hơn chắc chắn nhanh hơn.” | Hiệu năng phụ thuộc plan, thống kê, I/O, dữ liệu | Dùng `EXPLAIN` và đo |
| “`SELECT *` luôn tiện và không có tác dụng phụ.” | Có thể tải dữ liệu thừa hoặc nhạy cảm | Liệt kê cột cần trả |
| “`COMMIT` tự bảo vệ mọi bất biến nghiệp vụ.” | Transaction không tự biết quy tắc chưa khai báo | Thiết kế constraint, isolation và điều kiện ghi |
| “Cứ nối chuỗi người dùng vào SQL là dễ nhất.” | Nguy cơ SQL injection | Dùng prepared statement và binding |
| “Khác tên DBMS nhưng SQL hoàn toàn đồng nhất.” | Có phương ngữ/khác biệt ngữ nghĩa | Đối chiếu phiên bản và tài liệu sản phẩm |

## 23. Thực hành: viết SQL từ câu hỏi, không từ mẫu lệnh

Sử dụng bốn bảng và dữ liệu mẫu ở mục 3. Khi làm bài, hãy **tự xác định một hàng kết quả đại diện cho gì** rồi mới viết truy vấn. Các bài thay đổi dữ liệu nên dùng `BEGIN` và `ROLLBACK` để giữ trạng thái mẫu.

### Bài 1 — Chọn cột và lọc

**Yêu cầu:** liệt kê mã và tên của tất cả sản phẩm `electronics` có giá niêm yết từ 80.000 VND trở lên, sắp theo mã tăng dần.

**Đáp án:**

```sql
SELECT product_id, product_name
FROM products
WHERE category = 'electronics'
  AND list_price_vnd >= 80000
ORDER BY product_id;
```

Kết quả: USB 32GB và Bộ chuyển đổi.

### Bài 2 — Tìm đơn đã xác nhận

**Yêu cầu:** liệt kê `order_id`, `ordered_on` của các đơn `confirmed`, mới nhất trước.

**Đáp án:**

```sql
SELECT order_id, ordered_on
FROM orders
WHERE status = 'confirmed'
ORDER BY ordered_on DESC, order_id DESC;
```

Kết quả: đơn 1003 (11/01/2026) trước đơn 1001 (10/01/2026).

### Bài 3 — Nối khách với đơn

**Yêu cầu:** lấy tên khách và mã đơn của tất cả đơn đã có, sắp theo mã khách rồi mã đơn.

**Đáp án:**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi không xuất hiện vì chưa có đơn. Nếu yêu cầu thêm “kể cả khách chưa có đơn”, thay `JOIN` bằng `LEFT JOIN`.

### Bài 4 — Đếm cả khách chưa có đơn

**Yêu cầu:** mỗi khách một hàng, kèm số lượng đơn.

**Đáp án:**

```sql
SELECT c.customer_id, c.customer_name,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Kết quả: An 3, Bình 2, Chi 0. Giải thích vì sao không dùng `COUNT(*)` sau `LEFT JOIN` nếu mục tiêu đếm hàng con.

### Bài 5 — Tổng tiền của từng đơn, kể cả đơn rỗng

**Yêu cầu:** hiển thị năm đơn, mỗi đơn một hàng, tổng tiền dòng hàng; đơn chưa có dòng hiển thị 0.

**Đáp án:**

```sql
SELECT o.order_id,
       COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
           AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Kết quả theo ID: 270.000; 80.000; 280.000; 150.000; 0.

### Bài 6 — Doanh thu của các đơn đã xác nhận

**Yêu cầu:** một con số là tổng giá trị dòng hàng của các đơn `confirmed`, không tính `draft` hoặc `cancelled`.

**Đáp án:**

```sql
SELECT COALESCE(
    SUM(oi.quantity * oi.unit_price_vnd), 0
) AS confirmed_total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'confirmed';
```

Kết quả: **550.000 VND**. Đây là tổng theo định nghĩa *giá trị các đơn xác nhận trong dữ liệu mẫu*, không tự động đồng nghĩa với doanh thu kế toán đã ghi nhận.

### Bài 7 — Lọc nhóm bằng `HAVING`

**Yêu cầu:** tìm khách đã có ít nhất hai đơn, trả mã khách và số đơn.

**Đáp án:**

```sql
SELECT customer_id, COUNT(*) AS number_of_orders
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Kết quả: mã 1 có 3 đơn; mã 2 có 2 đơn.

### Bài 8 — Khách chưa có đơn đã xác nhận

**Yêu cầu:** tên những khách **chưa từng** có đơn `confirmed`.

**Đáp án:**

```sql
SELECT c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Kết quả: Chi.

### Bài 9 — Hạn chế hai hàng kết quả đúng nghĩa

**Yêu cầu:** lấy hai đơn mới nhất, với thứ tự rõ ràng và ổn định khi trùng ngày.

**Đáp án:**

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Kết quả: 1005 và 1004. Giải thích tại sao `LIMIT 2` không có `ORDER BY` không chứng minh được “mới nhất”.

### Bài 10 — Phân biệt đơn vị đếm

**Yêu cầu:** đơn 1001 có bao nhiêu dòng sản phẩm và tổng cộng bao nhiêu đơn vị được mua?

**Đáp án:**

```sql
SELECT
    order_id,
    COUNT(*) AS line_count,
    SUM(quantity) AS unit_count
FROM order_items
WHERE order_id = 1001
GROUP BY order_id;
```

Kết quả: `line_count = 2` và `unit_count = 3`. Câu hỏi “bao nhiêu sản phẩm” cần làm rõ “dòng/loại” hay “số đơn vị”.

### Bài 11 — Vì sao `LEFT JOIN` bị mất hàng?

So sánh:

```sql
-- A: lọc sau JOIN.
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'confirmed'
ORDER BY c.customer_id;

-- B: lọc trong điều kiện JOIN.
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'confirmed'
ORDER BY c.customer_id;
```

**Đáp án:** A chỉ trả An–1001 và Bình–1003; B còn trả Chi–`NULL`. `WHERE` trong A loại Chi vì `o.status = 'confirmed'` nhận `UNKNOWN`.

### Bài 12 — Viết hai câu SQL cùng ý nghĩa

**Yêu cầu:** lấy mã đơn `confirmed` và tổng tiền theo từng đơn, sắp giảm dần.

Viết một cách dùng `JOIN + GROUP BY` trực tiếp, một cách dùng `CTE` tính tổng đơn trước. Đối chiếu kết quả và trả lời: **CTE có buộc PostgreSQL phải ghi một bảng tạm xuống ổ đĩa không?**

**Gợi ý:** dùng hai kiểu ở mục 11, bỏ tên khách nếu không cần. CTE là cấu trúc logic; DBMS có thể tối ưu hoặc materialize tùy trường hợp, không nên mặc định nó luôn là bảng vật lý.

### Bài 13 — Cập nhật có transaction

**Yêu cầu:** đổi thành phố của Chi thành Huế trong một transaction, đọc lại, rồi rollback.

**Đáp án:**

```sql
BEGIN;

UPDATE customers
SET city = 'Huế'
WHERE customer_id = 3;

SELECT customer_id, city
FROM customers
WHERE customer_id = 3;

ROLLBACK;
```

Trong transaction, thấy Huế; sau `ROLLBACK`, dữ liệu về Cần Thơ. Giải thích vì sao một lệnh `UPDATE` thiếu `WHERE` sẽ mang ý nghĩa khác.

### Bài 14 — SQL khai báo và kế hoạch thực thi

**Yêu cầu:** chạy `EXPLAIN` trên truy vấn các đơn đã xác nhận, ghi nhận DBMS chọn quét bảng hay chỉ mục. Sau đó giải thích tại sao SQL **không cần chỉ định** thuật toán nối/quét và vì sao với năm đơn, quét tuần tự có thể được chọn.

**Gợi ý:** phần `WHERE status='confirmed'` không thay đổi về nghĩa khi DBMS đổi đường truy cập; `EXPLAIN` cho biết kế hoạch, còn kết quả đúng phụ thuộc quy tắc truy vấn và dữ liệu.

### Bài 15 — Tự thiết kế truy vấn từ ngôn ngữ tự nhiên

**Đề bài:** “Mỗi khách hàng một hàng, kèm tổng giá trị các đơn **đã xác nhận**. Người chưa có đơn xác nhận vẫn phải xuất hiện với tổng bằng 0. Sắp theo tổng giảm dần, nếu hòa thì theo mã khách tăng dần.”

**Lời giải gợi ý:**

```sql
WITH totals_by_customer AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS confirmed_total_vnd
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'confirmed'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.confirmed_total_vnd, 0) AS total_vnd
FROM customers AS c
LEFT JOIN totals_by_customer AS t
    ON t.customer_id = c.customer_id
ORDER BY total_vnd DESC, c.customer_id ASC;
```

Kết quả:

| customer_id | customer_name | total_vnd |
| ---: | --- | ---: |
| 2 | Bình | 280.000 |
| 1 | An | 270.000 |
| 3 | Chi | 0 |

Cách giải này đặt tên kết quả trung gian theo **một khách**, rồi `LEFT JOIN` để giữ đủ khách hàng. Đây là ví dụ của tư duy **“mỗi hàng kết quả là gì?” trước khi viết SQL**.

## 24. Checklist khi biến câu hỏi thành truy vấn SQL

Trước khi chạy một truy vấn dùng cho API hoặc báo cáo, hãy kiểm tra:

- [ ] Có diễn đạt được **kết quả mong muốn** bằng một câu rõ ràng không?
- [ ] Đã xác định **mỗi hàng kết quả đại diện cho thực thể/nhóm nào**?
- [ ] Đã chọn đúng **bảng nguồn** và cột cần trả?
- [ ] Những điều kiện lọc phản ánh đúng trạng thái, khoảng ngày và phạm vi nghiệp vụ?
- [ ] Điều kiện `JOIN ... ON` có đúng khóa; có nguy cơ nhân hàng không?
- [ ] Có cần giữ hàng **không có liên kết** bằng `LEFT JOIN`?
- [ ] `COUNT(*)` hay `COUNT(column)` có đúng ý nghĩa đếm?
- [ ] `WHERE` và `HAVING` được dùng đúng phạm vi hàng/nhóm?
- [ ] Đã xử lý `NULL`, kết quả rỗng và giá trị mặc định theo quy tắc rõ ràng?
- [ ] Cần loại trùng thật sự hay phải sửa quan hệ/constraint ở nguồn?
- [ ] Nếu cần thứ tự hoặc phân trang, đã có `ORDER BY` và khóa phá hòa?
- [ ] Có liệt kê cột cần dùng thay vì `SELECT *` không cần thiết?
- [ ] Đã dùng tham số SQL thay cho nối chuỗi đầu vào không tin cậy?
- [ ] Với lệnh ghi, đã giới hạn `WHERE`, kiểm tra số hàng và chọn transaction phù hợp?
- [ ] Đã kiểm tra kết quả trên các ca **0, 1, nhiều** hàng liên quan?
- [ ] Sau khi đúng nghĩa, đã đo kế hoạch/độ trễ với dữ liệu đủ lớn trước khi tối ưu?
- [ ] Cú pháp đang dùng có đúng **DBMS và phiên bản** triển khai không?

## 25. Tổng kết

**SQL là một ngôn ngữ có cốt lõi khai báo:** người viết xác định **tập kết quả hoặc thay đổi mong muốn** qua bảng nguồn, điều kiện, phép nối, nhóm, tổng hợp và thứ tự; DBMS lựa chọn phần lớn các bước thực thi vật lý để đáp ứng yêu cầu đó.

Những ý chính cần nhớ:

1. **Bắt đầu từ câu hỏi nghiệp vụ.** Viết rõ một hàng kết quả đại diện cho khách, đơn, dòng hàng hay nhóm tổng hợp.
2. **Diễn đạt đúng phép toán.** `SELECT` chọn cột/biểu thức; `FROM` chỉ nguồn; `WHERE` lọc hàng; `JOIN` biểu diễn quan hệ; `GROUP BY`/`HAVING` tổng hợp và lọc nhóm; `ORDER BY` xác định thứ tự.
3. **Hiểu ngữ nghĩa, không chỉ cú pháp.** SQL thường giữ hàng trùng nếu không dùng `DISTINCT`; `NULL` dùng logic ba giá trị; `LEFT JOIN` và `COUNT` cần chú ý hàng nối rỗng.
4. **Tách truy vấn logic khỏi kế hoạch vật lý.** Chỉ mục, thống kê và optimizer ảnh hưởng hiệu năng nhưng không thay đổi điều kiện kết quả người dùng yêu cầu.
5. **Viết SQL có trách nhiệm.** Khóa và ràng buộc bảo vệ dữ liệu, transaction bảo vệ những thay đổi nhiều bước, tham số bảo vệ cú pháp khỏi đầu vào không tin cậy, và `EXPLAIN` hỗ trợ đo trước khi tối ưu.

Câu hỏi cốt lõi khi học SQL không phải **“tôi sẽ duyệt dữ liệu theo vòng lặp nào?”**, mà là **“tôi có thể mô tả chính xác những hàng và giá trị nào cần trả về, hoặc những thay đổi nào cần đạt được, để DBMS thực hiện đúng và có thể tối ưu?”**. Khi làm chủ tư duy đó, người học có nền tảng để tiến tới JOIN phức tạp hơn, subquery, view, transaction, lập chỉ mục và vận hành dữ liệu ở quy mô lớn.
