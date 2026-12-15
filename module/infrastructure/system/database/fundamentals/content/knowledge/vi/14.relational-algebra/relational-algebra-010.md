# Từ yêu cầu bằng lời đến chuỗi phép toán trên các quan hệ

> **Chương:** Đại số quan hệ  
> **Module:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ/phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu.  
> **Ngữ cảnh xuyên suốt:** Cửa hàng trực tuyến có khách hàng, sản phẩm, đơn hàng và dòng đơn hàng. Các ví dụ SQL dùng **PostgreSQL**. Đại số quan hệ ở đây là mô hình **tập hợp**; SQL trong thực tế còn có bản ghi trùng, `NULL`, thứ tự trình bày và các phép mở rộng.

Người dùng hiếm khi yêu cầu “hãy thực hiện phép chọn \(\sigma\), phép chiếu \(\pi\) rồi phép nối \(\bowtie\)”. Họ nói: **“Tìm các khách hàng ở Hà Nội đã mua chuột trong đơn được xác nhận trong tháng 10”**, **“Sản phẩm nào chưa từng được bán trong đơn xác nhận?”**, hoặc **“Khách nào đã mua tất cả sản phẩm thuộc nhóm phụ kiện?”**.

Để chuyển các câu ấy thành truy vấn đúng, cần xác định **tập dữ liệu cần trả**, **điều kiện của từng thực thể**, **quan hệ nối**, và **ngữ nghĩa của các từ như “có”, “không có”, “cả hai”, “tất cả”**. Đại số quan hệ cung cấp một ngôn ngữ toán học đủ chặt để mô tả các bước trước khi chọn cú pháp SQL.

Mục tiêu không phải viết một biểu thức dài nhất có thể, mà là **xây một chuỗi phép toán rõ nghĩa, kiểm tra được bằng dữ liệu mẫu và dịch sang SQL mà không làm thay đổi yêu cầu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **hạt kết quả (result grain)**, thực thể liên quan, điều kiện và định lượng trong một yêu cầu tiếng Việt.
2. Sử dụng các phép toán đại số quan hệ cơ bản: **chọn** \(\sigma\), **chiếu** \(\pi\), **đổi tên** \(\rho\), **tích Descartes** \(\times\), **nối** \(\bowtie\), **hợp** \(\cup\), **giao** \(\cap\), **hiệu** \(-\).
3. Mô tả “có ít nhất một” bằng phép nối/bán nối hoặc `EXISTS`; “không có” bằng hiệu tập hợp hoặc `NOT EXISTS`.
4. Diễn đạt yêu cầu **“đối với mọi”** bằng phép chia quan hệ hoặc phương pháp “không tồn tại phần tử bắt buộc còn thiếu”.
5. Chia một câu hỏi phức tạp thành những **quan hệ trung gian** và giải thích mục đích của từng bước.
6. Dịch biểu thức sang PostgreSQL với `JOIN`, `WHERE`, `SELECT DISTINCT`, `UNION`, `INTERSECT`, `EXCEPT` và `CTE`.
7. Phân biệt **ngữ nghĩa tập hợp của đại số quan hệ** với **ngữ nghĩa đa tập (bag)** và **logic ba giá trị** trong SQL.
8. Nhận biết phạm vi ngoài đại số quan hệ cổ điển: `GROUP BY`, tổng hợp, thứ tự, `LIMIT`, phân trang và truy vấn đệ quy.
9. Kiểm thử bằng các trường hợp biên: không có dòng, dữ liệu trùng, nhiều quan hệ một–nhiều, tập bắt buộc rỗng và giá trị `NULL`.

## 2. Bước đầu tiên: hiểu quan hệ và hạt kết quả

Trong mô hình quan hệ, một **quan hệ** là tập các bộ (tuple) có cùng lược đồ thuộc tính. Ở cách nhìn ứng dụng, nó thường tương ứng với một **bảng logic**; một hàng là một bộ, một cột là một thuộc tính.

Ví dụ ta ký hiệu:

- \(C(\text{customer\_id},\text{customer\_code},\text{full\_name},\text{city})\): quan hệ khách hàng.
- \(O(\text{order\_id},\text{customer\_id},\text{status},\text{ordered\_at})\): quan hệ đơn hàng.
- \(I(\text{order\_id},\text{line\_no},\text{product\_id},\text{quantity},\text{unit\_price\_vnd})\): dòng đơn.
- \(P(\text{product\_id},\text{sku},\text{category},\text{current\_price\_vnd})\): sản phẩm.

**Hạt kết quả** trả lời “một dòng đầu ra biểu diễn một cái gì?”:

| Yêu cầu bằng lời | Hạt kết quả đúng |
|---|---|
| “Liệt kê khách ở Hà Nội” | Một khách hàng |
| “Liệt kê đơn đã xác nhận của Lan” | Một đơn hàng |
| “Liệt kê từng dòng đơn O100” | Một dòng hàng |
| “Liệt kê sản phẩm xuất hiện trong đơn xác nhận” | Một **sản phẩm phân biệt**, nếu không cần số lần xuất hiện |
| “Tổng số lượng chuột bán theo tháng” | Một tháng (và có thể một SKU) |
| “Các khách đã mua tất cả phụ kiện” | Một khách hàng thỏa điều kiện “mọi” |

Nếu không chốt hạt kết quả từ đầu, truy vấn rất dễ trả **một hàng cho mỗi dòng đơn** khi người dùng chỉ muốn **một hàng cho mỗi khách**. Đây là lỗi logic truy vấn, không nhất thiết là lỗi thiết kế khóa hoặc `JOIN`.

### 2.1. Phát biểu điều kiện có phạm vi rõ ràng

Xét câu “Khách đã mua chuột trong tháng 10”:

- **Thực thể đầu ra:** khách hàng.
- **Thực thể trung gian:** đơn, dòng đơn, sản phẩm.
- **Điều kiện thời gian:** tháng 10 của năm nào? Ở bài học dùng **tháng 10/2026** theo ngày đặt hàng.
- **“Mua” nghĩa là gì?** Giả định chỉ tính đơn `status='confirmed'`, không tính đơn `pending` hoặc `cancelled`.
- **“Chuột” nhận diện bằng gì?** Giả định mã sản phẩm `sku='P102'`, tránh tìm theo tên tự do.
- **Một khách mua chuột ở ba đơn:** trả một khách hay ba dòng? Ở đây trả **một khách**.

Làm rõ các điều kiện này trước khi gõ SQL giúp hạn chế lỗi hơn việc liên tục thêm `WHERE` sau khi truy vấn đã quá dài.

## 3. Bộ dữ liệu mẫu dùng xuyên suốt bài

Để tất cả ví dụ có thể kiểm tra được, hãy chạy một lần lược đồ và dữ liệu dưới đây trong **database thực hành rỗng**. Các ID được khai báo trực tiếp cho dễ đối chiếu ký hiệu và bảng kết quả; trong hệ thống thật có thể dùng `IDENTITY` hoặc `UUID`.

### 3.1. Lược đồ PostgreSQL

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL
        CHECK (category IN ('electronics', 'accessory', 'book')),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('confirmed', 'pending', 'cancelled')),
    ordered_at DATE NOT NULL
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY` định danh hàng; `FOREIGN KEY` định nghĩa đường nối hợp lệ. `orders.customer_id` không `UNIQUE` vì một khách có thể đặt nhiều đơn. Một đơn có nhiều dòng; mỗi dòng trỏ tới một sản phẩm. Do đó quan hệ Order–Product là N:M **thông qua `order_items`**.

### 3.2. Nạp dữ liệu minh họa

```sql
INSERT INTO customers
    (customer_id, customer_code, full_name, city)
VALUES
    (1, 'C001', 'Lan',  'Hà Nội'),
    (2, 'C002', 'Minh', 'Đà Nẵng'),
    (3, 'C003', 'Hoa',  'Hà Nội'),
    (4, 'C004', 'Bình', 'Hồ Chí Minh'),
    (5, 'C005', 'An',   'Huế');

INSERT INTO products
    (product_id, sku, product_name, category, current_price_vnd)
VALUES
    (10, 'P101', 'Laptop',   'electronics', 20000000),
    (11, 'P102', 'Chuột',    'accessory',     250000),
    (12, 'P103', 'Bàn phím', 'accessory',     650000),
    (13, 'P104', 'Sách SQL', 'book',          120000),
    (14, 'P105', 'SSD',      'electronics',  1800000),
    (15, 'P106', 'Màn hình', 'electronics',  3500000);

INSERT INTO orders
    (order_id, customer_id, status, ordered_at)
VALUES
    (100, 1, 'confirmed', DATE '2026-10-01'),
    (101, 1, 'cancelled', DATE '2026-10-12'),
    (102, 2, 'confirmed', DATE '2026-10-06'),
    (103, 3, 'pending',   DATE '2026-10-07'),
    (104, 2, 'confirmed', DATE '2026-11-03'),
    (105, 4, 'confirmed', DATE '2026-10-15');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (100, 1, 10, 1, 20000000),
    (100, 2, 11, 2,   250000),
    (101, 1, 13, 1,   120000),
    (102, 1, 11, 1,   250000),
    (102, 2, 12, 1,   650000),
    (103, 1, 12, 1,   650000),
    (104, 1, 14, 1,  1800000),
    (105, 1, 13, 2,   120000);
```

Bảng tóm tắt dữ liệu (không phải bảng thật bổ sung):

| Đơn | Khách | Trạng thái | Ngày | Sản phẩm trong dòng |
|---|---|---|---|---|
| 100 | Lan | confirmed | 01/10/2026 | P101, P102 |
| 101 | Lan | cancelled | 12/10/2026 | P104 |
| 102 | Minh | confirmed | 06/10/2026 | P102, P103 |
| 103 | Hoa | pending | 07/10/2026 | P103 |
| 104 | Minh | confirmed | 03/11/2026 | P105 |
| 105 | Bình | confirmed | 15/10/2026 | P104 |

**An chưa có đơn nào.** **Màn hình P106 chưa xuất hiện trong bất kỳ dòng đơn nào.** Hai trường hợp này được cố ý đưa vào để kiểm tra các yêu cầu “không tồn tại”.

### 3.3. Sơ đồ đường nối

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"

    CUSTOMERS {
        bigint customer_id PK
        text customer_code UK
        text full_name
        text city
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
        date ordered_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        text category
    }
```

Khi làm đại số quan hệ, nên giữ sơ đồ này bên cạnh: nó cho biết muốn đi từ khách hàng tới sản phẩm phải qua hai mắt xích **Orders** và **OrderItems**.

## 4. Các phép toán nền tảng: nhận diện từ khóa tiếng Việt

Trong các biểu thức, \(R\) và \(S\) là những quan hệ, \(\theta\) là điều kiện, và \(A,B\) là tên thuộc tính.

| Phép toán | Ký hiệu | Ý nghĩa | Gợi ý nhận diện từ lời nói |
|---|---|---|---|
| Chọn (selection) | \(\sigma_{\theta}(R)\) | Giữ các hàng thỏa điều kiện | “ở Hà Nội”, “đã xác nhận”, “giá trên…” |
| Chiếu (projection) | \(\pi_{A,B}(R)\) | Chỉ giữ các thuộc tính yêu cầu, theo ngữ nghĩa tập hợp | “lấy mã và tên”, “liệt kê các mã khác nhau” |
| Đổi tên (rename) | \(\rho_{X}(R)\) | Đổi tên quan hệ/thuộc tính để phân biệt | “hai vai trò khác nhau của cùng một bảng” |
| Tích Descartes | \(R \times S\) | Ghép mọi bộ của R với mọi bộ của S | Khung xây phép nối, thường cần lọc sau |
| Nối có điều kiện | \(R\bowtie_{\theta} S\) | Giữ các cặp hàng khớp điều kiện liên kết | “đơn của khách”, “sản phẩm trong đơn” |
| Hợp | \(R \cup S\) | Lấy phần tử thuộc ít nhất một tập | “A **hoặc** B” |
| Giao | \(R \cap S\) | Lấy phần tử thuộc cả hai tập | “A **và** B”, khi so hai tập cùng kiểu |
| Hiệu | \(R - S\) | Lấy phần tử thuộc R nhưng không thuộc S | “có trong danh sách này nhưng không…” |
| Chia | \(R \div S\) | Tìm đối tượng liên hệ với **mọi** phần tử của S | “đã mua **tất cả** phụ kiện” |

**Đại số quan hệ cổ điển dùng tập hợp**: một bộ xuất hiện tối đa một lần; vị trí hàng không có ý nghĩa. Trong SQL, `SELECT` thông thường **giữ hàng trùng**, và kết quả không có thứ tự được bảo đảm nếu thiếu `ORDER BY`. Cần xử lý khác biệt này khi dịch biểu thức.

### 4.1. Phép chọn \(\sigma\)

Ví dụ:

\[
C_{\mathrm{HN}}=\sigma_{\text{city}='Hà Nội'}(C)
\]

Nó trả những **bộ khách hàng** có `city='Hà Nội'`, vẫn giữ **mọi thuộc tính khách hàng**. Trên mẫu là Lan và Hoa.

SQL:

```sql
SELECT customer_id, customer_code, full_name, city
FROM customers
WHERE city = 'Hà Nội';
```

Phép chọn **lọc hàng**, không chọn cột.

### 4.2. Phép chiếu \(\pi\)

\[
C_{\mathrm{names}}=\pi_{\text{customer\_code},\text{full\_name}}(C)
\]

Nó giữ hai thuộc tính của khách hàng. Nếu các hàng nguồn có cùng cặp giá trị, **đại số quan hệ theo tập hợp chỉ giữ một bộ**.

SQL phù hợp sát ngữ nghĩa tập:

```sql
SELECT DISTINCT customer_code, full_name
FROM customers;
```

`SELECT` không có `DISTINCT` có thể trả trùng, nhất là sau khi đã nối qua quan hệ 1:N. Nếu truy vấn SQL lấy cột khóa chính duy nhất, `DISTINCT` đôi khi thừa, nhưng không nên bỏ qua vấn đề khi **hạt kết quả** là một khách còn phép nối sinh ra nhiều dòng cho cùng khách.

### 4.3. Phép đổi tên \(\rho\)

\(\rho_{X}(R)\) có thể dùng để đặt tên mới cho kết quả trung gian hoặc phân biệt hai bản sao của cùng quan hệ.

Trong SQL:

```sql
SELECT c.customer_code
FROM customers AS c;
```

`AS c` là **bí danh quan hệ**. Với self-join, đổi tên trở thành bắt buộc về mặt diễn đạt: hai bản sao bảng phải được phân biệt bằng hai alias khác nhau.

### 4.4. Phép nối \(\bowtie\)

Nếu muốn nối đơn với khách, điều kiện là `O.customer_id = C.customer_id`:

\[
C\bowtie_{C.customer\_id=O.customer\_id}O
\]

SQL:

```sql
SELECT
    c.customer_code,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

Phép nối này có thể tạo **nhiều bộ cho một khách** nếu khách có nhiều đơn. Nó không làm hàng khách trong bảng nguồn bị nhân bản; chỉ **kết quả trung gian** có một bộ cho mỗi cặp khớp.

Tránh dùng `NATURAL JOIN` trong ví dụ học thuật hoặc ứng dụng khi có các cột trùng tên không chủ ý: nó có thể nối trên tất cả thuộc tính cùng tên và thay đổi hành vi khi schema thêm cột. Hãy viết điều kiện `ON` rõ ràng.

## 5. Quy trình chuyển ngôn ngữ tự nhiên thành chuỗi phép toán

Một quy trình có thể dùng lại cho hầu hết các yêu cầu cơ bản:

1. **Xác định đầu ra:** cần một khách, một đơn, một sản phẩm hay một số liệu theo nhóm? Cột nào cần hiển thị?
2. **Liệt kê tập quan hệ:** cần \(C\), \(O\), \(I\), \(P\) hay chỉ một bảng?
3. **Tách điều kiện cục bộ:** thành phố chỉ liên quan \(C\); trạng thái/ngày chỉ liên quan \(O\); SKU/nhóm chỉ liên quan \(P\).
4. **Xác định đường nối:** dựa vào FK, ví dụ \(C\to O\to I\to P\).
5. **Nhận diện lượng từ và logic tập:** “có ít nhất một” → tồn tại; “không có” → hiệu/phủ định tồn tại; “cả A và B” → giao; “tất cả” → phép chia hoặc kiểm tra không có phần tử thiếu.
6. **Đặt tên các quan hệ trung gian:** ví dụ \(C_{\mathrm{HN}}\), \(O_{\mathrm{confirmed}}\), \(P_{\mathrm{mouse}}\).
7. **Thực hiện nối/lọc theo hạt kết quả**, rồi chiếu về các thuộc tính yêu cầu; cân nhắc ngữ nghĩa trùng.
8. **Dịch sang SQL** với điều kiện và bí danh rõ ràng.
9. **Kiểm tra trên dữ liệu mẫu và trường hợp biên**, không chỉ trên dữ liệu đang khớp trực giác.
10. **Tối ưu sau khi đã đúng**, bảo đảm các phép biến đổi không thay đổi tập kết quả hoặc ngữ nghĩa đa tập cần giữ.

### Mẫu đi từ lời nói tới biểu thức

```text
YÊU CẦU:
"Liệt kê mã và tên khách ở Hà Nội
 có đơn confirmed trong tháng 10/2026 chứa chuột P102."

Đầu ra       : Customer, mã + tên, không trùng
Quan hệ      : C, O, I, P
Điều kiện C  : city = 'Hà Nội'
Điều kiện O  : status = 'confirmed'
               ordered_at >= 2026-10-01
               ordered_at <  2026-11-01
Điều kiện P  : sku = 'P102'
Đường nối    : C.customer_id = O.customer_id
               O.order_id = I.order_id
               I.product_id = P.product_id
Lượng từ     : tồn tại ít nhất một dòng đơn thỏa điều kiện
Kết quả      : chiếu customer_code, full_name
```

Đây là “bản thiết kế truy vấn”. Cùng một thiết kế có thể được triển khai bằng `JOIN + DISTINCT` hoặc `EXISTS` mà vẫn trả cùng **tập khách** nếu điều kiện được viết đúng.

## 6. Ví dụ A — Một bảng: “khách ở Hà Nội”

**Yêu cầu:** “Liệt kê mã và tên khách hàng ở Hà Nội.”

### Bước 1: chọn hàng

\[
R_1=\sigma_{\text{city}='Hà Nội'}(C)
\]

### Bước 2: chiếu thuộc tính

\[
R_2=\pi_{\text{customer\_code},\text{full\_name}}(R_1)
\]

Gộp:

\[
\pi_{\text{customer\_code},\text{full\_name}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

SQL:

```sql
SELECT customer_code, full_name
FROM customers
WHERE city = 'Hà Nội'
ORDER BY customer_code;
```

Kết quả: **C001 – Lan**, **C003 – Hoa**.

Trong ví dụ, `customer_code` có `UNIQUE` nên bản thân phép chiếu hai cột không gây trùng; `ORDER BY` chỉ phục vụ cách hiển thị. **Sắp xếp không phải phép toán của đại số quan hệ cổ điển.**

## 7. Ví dụ B — Hai bảng: “đơn xác nhận của khách Lan”

**Yêu cầu:** “Liệt kê ID đơn và ngày đặt của Lan, chỉ tính đơn confirmed.”

### 7.1. Xác định quan hệ trung gian

\[
C_{\mathrm{Lan}}=\sigma_{\text{customer\_code}='C001'}(C)
\]

\[
O_{\mathrm{ok}}=\sigma_{\text{status}='confirmed'}(O)
\]

\[
J=C_{\mathrm{Lan}}
  \bowtie_{C.customer\_id=O.customer\_id}
  O_{\mathrm{ok}}
\]

\[
R=\pi_{\text{order\_id},\text{ordered\_at}}(J)
\]

### 7.2. Dịch sang SQL

```sql
SELECT o.order_id, o.ordered_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_code = 'C001'
  AND o.status = 'confirmed'
ORDER BY o.order_id;
```

Kết quả: **100 – 2026-10-01**. Đơn **101** cũng thuộc Lan, nhưng `cancelled` nên không được trả.

### 7.3. Điều kiện đặt ở đâu?

Với **inner join**, việc lọc điều kiện chỉ thuộc bảng đơn trước khi nối thường tương đương lọc sau khi nối, nếu không làm thay đổi ngữ nghĩa biểu thức:

\[
C\bowtie\sigma_{\text{status}='confirmed'}(O)
\]

và

\[
\sigma_{\text{status}='confirmed'}(C\bowtie O)
\]

có thể trả kết quả tương đương với cùng điều kiện nối và lược đồ phù hợp.

Nhưng với **outer join**, việc chuyển điều kiện từ `ON` sang `WHERE` có thể **loại bỏ khách không có đơn**, biến mục tiêu “giữ mọi khách” thành một kết quả khác. Phần tối ưu sẽ nêu rõ giới hạn này.

## 8. Ví dụ C — Bốn bảng: “khách Hà Nội mua chuột trong tháng 10”

Đây là ví dụ chuyển từ **một câu tự nhiên** thành **một chuỗi phép toán có nhiều quan hệ**.

### 8.1. Lọc từng tập theo điều kiện địa phương

\[
C_{\mathrm{HN}}=\sigma_{\text{city}='Hà Nội'}(C)
\]

\[
O_{\mathrm{Oct}}=
\sigma_{\text{status}='confirmed'
\land\text{ordered\_at}\geq '2026\text{-}10\text{-}01'
\land\text{ordered\_at}<'2026\text{-}11\text{-}01'}(O)
\]

\[
P_{\mathrm{mouse}}=\sigma_{\text{sku}='P102'}(P)
\]

### 8.2. Nối đúng chuỗi khóa ngoại

\[
J_1=C_{\mathrm{HN}}
\bowtie_{C.customer\_id=O.customer\_id}O_{\mathrm{Oct}}
\]

\[
J_2=J_1
\bowtie_{O.order\_id=I.order\_id}I
\]

\[
J_3=J_2
\bowtie_{I.product\_id=P.product\_id}P_{\mathrm{mouse}}
\]

### 8.3. Chiếu về hạt khách hàng

\[
R=\pi_{\text{customer\_code},\text{full\_name}}(J_3)
\]

Nếu một khách có hai đơn confirmed chứa chuột, phép nối tạo hai bộ trung gian. **Phép chiếu theo ngữ nghĩa tập hợp** loại trùng cặp mã–tên và trả một khách.

### 8.4. SQL tương ứng

```sql
SELECT DISTINCT
    c.customer_code,
    c.full_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS i
    ON i.order_id = o.order_id
JOIN products AS p
    ON p.product_id = i.product_id
WHERE c.city = 'Hà Nội'
  AND o.status = 'confirmed'
  AND o.ordered_at >= DATE '2026-10-01'
  AND o.ordered_at < DATE '2026-11-01'
  AND p.sku = 'P102'
ORDER BY c.customer_code;
```

Kết quả: **C001 – Lan**.

Hoa cũng ở Hà Nội và có dòng bàn phím, nhưng đơn `103` là `pending`, không có chuột. Minh mua chuột ở đơn confirmed trong tháng 10 nhưng không ở Hà Nội. Những trường hợp **gần đúng nhưng không đủ điều kiện** là dữ liệu thử hữu ích để bắt lỗi lọc thiếu điều kiện.

### 8.5. Vì sao dùng khoảng ngày nửa mở?

Biểu thức:

```sql
o.ordered_at >= DATE '2026-10-01'
AND o.ordered_at < DATE '2026-11-01'
```

bao trọn tháng 10. Với `TIMESTAMP`, cách viết “từ đầu kỳ, nhỏ hơn đầu kỳ sau” còn tránh phải đoán thời điểm cuối ngày như `23:59:59.999999`. Ở thực tế, cần xác định **múi giờ nghiệp vụ** trước khi tính tháng theo timestamp.

## 9. Dùng `EXISTS` khi đầu ra là một tập thực thể, không phải mọi cặp nối

Nếu người dùng nói “khách nào **có ít nhất một** đơn confirmed chứa chuột”, cấu trúc lượng từ tồn tại có thể diễn đạt trực tiếp.

### 9.1. SQL bằng `EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
      AND p.sku = 'P102'
)
ORDER BY c.customer_code;
```

Kết quả: **Lan** và **Minh**.

Điểm quan trọng:

- `EXISTS` chỉ hỏi **có ít nhất một bộ khớp** hay không.
- Một khách mua chuột ở nhiều đơn vẫn xuất hiện **một lần** vì SQL ngoài quét mỗi khách một hàng.
- Không cần `DISTINCT` trong truy vấn ngoài để sửa các bản sao do `JOIN` sinh ra.
- Về ý tưởng đại số, đây gần với **bán nối trái (left semijoin)**: giữ các hàng \(C\) có đối tác khớp, nhưng không mang cột và độ bội của bảng bên phải ra kết quả.

### 9.2. Biểu diễn tập hợp tương đương

Tập ID khách mua chuột:

\[
B=\pi_{\text{customer\_id}}
\left(
  \sigma_{\text{status}='confirmed'\land\text{sku}='P102'}
  (O\bowtie I\bowtie P)
\right)
\]

Trong biểu thức trên, các phép \(\bowtie\) được hiểu là **nối trên khóa FK đã nêu**; khi viết chính thức cho công cụ thực thi nên ghi đủ điều kiện và bí danh để tránh nhầm cột.

Sau đó:

\[
R=\pi_{\text{customer\_code},\text{full\_name}}
(C\bowtie_{C.customer\_id=B.customer\_id}B)
\]

Đây là cách diễn đạt “**chọn khách có ID thuộc tập người mua**” thay vì giữ tất cả dòng mua.

## 10. “Không có”: hiệu tập hợp và `NOT EXISTS`

**Yêu cầu:** “Liệt kê khách **không có bất kỳ đơn confirmed nào**.”

Những người cần trả gồm:

- **Hoa:** có đơn `pending`, nhưng không có đơn confirmed.
- **An:** chưa có đơn nào.

Không nên hiểu “không có confirmed” thành “chưa đặt đơn”, vì hai phát biểu khác nhau.

### 10.1. Đại số: lấy tập khách trừ tập khách đã có confirmed

Tập toàn bộ ID khách:

\[
A=\pi_{\text{customer\_id}}(C)
\]

Tập ID khách có đơn confirmed:

\[
B=\pi_{\text{customer\_id}}
\left(\sigma_{\text{status}='confirmed'}(O)\right)
\]

Tập ID khách cần tìm:

\[
M=A-B
\]

Cuối cùng nối \(M\) về \(C\) và chiếu mã/tên:

\[
R=\pi_{\text{customer\_code},\text{full\_name}}
(C\bowtie_{C.customer\_id=M.customer\_id}M)
\]

**Chú ý tính tương thích:** \(A\) và \(B\) đều là **quan hệ một cột `customer_id`**, cùng miền. Không thể áp dụng hiệu tập hợp trực tiếp giữa toàn bộ bảng \(C\) và toàn bộ bảng \(O\), vì lược đồ khác nhau.

### 10.2. SQL bằng `NOT EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_code;
```

Kết quả: **C003 – Hoa**, **C005 – An**.

### 10.3. SQL bằng `EXCEPT`

```sql
WITH missing_ids AS (
    SELECT customer_id
    FROM customers

    EXCEPT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
)
SELECT c.customer_code, c.full_name
FROM customers AS c
JOIN missing_ids AS m
    ON m.customer_id = c.customer_id
ORDER BY c.customer_code;
```

`EXCEPT` của PostgreSQL (không có `ALL`) trả **kết quả phân biệt**, gần phép hiệu tập hợp. Kết quả vẫn là Hoa và An.

### 10.4. Không nên thay bằng điều kiện “khác confirmed”

Truy vấn sau **không** giải đúng yêu cầu:

```sql
-- SAI logic: "có một đơn không confirmed"
-- không đồng nghĩa "không có đơn nào confirmed".
SELECT DISTINCT c.customer_code
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status <> 'confirmed';
```

Lan có một đơn `cancelled` nhưng **cũng có đơn confirmed**, vậy Lan **không** thuộc tập “khách chưa từng có confirmed”. Đoạn SQL sai sẽ đưa Lan vào. Từ “**không có bất kỳ**” phải được hiểu là **phủ định sự tồn tại**, không phải tìm một hàng có trạng thái khác.

## 11. “Hoặc”, “đồng thời” và “khác”: hợp, giao, hiệu

Phép toán tập hợp phù hợp khi **hai nhánh truy vấn tạo cùng một loại đối tượng**, ví dụ **hai tập `customer_id`**.

### 11.1. Hợp \(\cup\): “ở Hà Nội hoặc có đơn confirmed tháng 10”

Gọi:

\[
A=\pi_{\text{customer\_id}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

\[
B=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{ordered\_at}\geq '2026\text{-}10\text{-}01'
\land\text{ordered\_at}<'2026\text{-}11\text{-}01'}(O)
\right)
\]

Kết quả ID là \(A\cup B\). SQL:

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    UNION

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
      AND ordered_at >= DATE '2026-10-01'
      AND ordered_at < DATE '2026-11-01'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id
ORDER BY c.customer_code;
```

Kết quả: **Lan, Minh, Hoa, Bình**. An không ở Hà Nội và chưa có đơn confirmed.

`UNION` loại trùng; `UNION ALL` giữ độ bội SQL. Nếu mục tiêu là tập khách **khác nhau**, `UNION` sát đại số tập hợp hơn.

### 11.2. Giao \(\cap\): “vừa ở Hà Nội vừa có confirmed tháng 10”

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    INTERSECT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
      AND ordered_at >= DATE '2026-10-01'
      AND ordered_at < DATE '2026-11-01'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id;
```

Kết quả: **Lan**. Hoa ở Hà Nội nhưng chỉ có pending; Minh có confirmed tháng 10 nhưng ở Đà Nẵng.

### 11.3. Hiệu \(-\): “ở Hà Nội nhưng chưa có confirmed”

```sql
WITH chosen_ids AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'

    EXCEPT

    SELECT customer_id
    FROM orders
    WHERE status = 'confirmed'
)
SELECT c.customer_code, c.full_name
FROM chosen_ids AS ids
JOIN customers AS c
    ON c.customer_id = ids.customer_id;
```

Kết quả: **Hoa**.

### 11.4. Hai cách hiểu chữ “và” không giống nhau

- “Khách **ở Hà Nội và** có confirmed”: có thể dùng **điều kiện giao** trên hai tập khách.
- “Khách đã mua **chuột và bàn phím**”: yêu cầu **cùng một khách có hai sự kiện/mối quan hệ**, không được viết `p.sku = 'P102' AND p.sku = 'P103'` trên **một hàng sản phẩm** (vì một hàng không thể đồng thời có hai SKU khác nhau).

Muốn “đã mua cả chuột lẫn bàn phím”, hãy lập **hai tập người mua riêng** rồi lấy giao.

## 12. “Cả hai sản phẩm”: hai tập người mua và phép giao

**Yêu cầu:** “Khách nào đã mua cả chuột P102 và bàn phím P103 trong các đơn confirmed?” Hai sản phẩm có thể được mua ở **hai đơn khác nhau**, không nhất thiết cùng một đơn.

### 12.1. Đại số

\[
B_{\mathrm{mouse}}=
\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'\land\text{sku}='P102'}
(O\bowtie I\bowtie P)
\right)
\]

\[
B_{\mathrm{keyboard}}=
\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'\land\text{sku}='P103'}
(O\bowtie I\bowtie P)
\right)
\]

\[
B_{\mathrm{both}}=
B_{\mathrm{mouse}}\cap B_{\mathrm{keyboard}}
\]

### 12.2. SQL bằng `INTERSECT`

```sql
WITH bought_both AS (
    SELECT o.customer_id
    FROM orders AS o
    JOIN order_items AS i ON i.order_id = o.order_id
    JOIN products AS p ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P102'

    INTERSECT

    SELECT o.customer_id
    FROM orders AS o
    JOIN order_items AS i ON i.order_id = o.order_id
    JOIN products AS p ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P103'
)
SELECT c.customer_code, c.full_name
FROM bought_both AS b
JOIN customers AS c ON c.customer_id = b.customer_id;
```

Kết quả: **Minh**.

Lan chỉ mua P102 trong đơn confirmed; Hoa có P103 trong đơn pending, không được tính. Vì hai nhánh trả **một cột `customer_id`**, `INTERSECT` là một phép toán hợp lệ.

### 12.3. Nếu yêu cầu là “cùng một đơn”?

Khi đó **hạt lượng từ thay đổi**: phải chứng minh tồn tại **một Order** chứa cả P102 và P103, thay vì chỉ chứng minh **một Customer** có hai đơn khác nhau.

Một cách là tìm những `order_id` chứa cả hai sản phẩm, rồi mới nối về khách. Chọn đúng hạt của phép giao quyết định kết quả khi cùng khách mua hai sản phẩm ở các đơn khác nhau.

## 13. “Không hề được bán”: anti-join và sản phẩm chưa xuất hiện

**Yêu cầu:** “Sản phẩm nào không xuất hiện trong **bất kỳ đơn confirmed nào**?”

### 13.1. Đại số

Tập mọi product ID:

\[
A=\pi_{\text{product\_id}}(P)
\]

Tập product ID có mặt trong đơn confirmed:

\[
B=\pi_{\text{product\_id}}
\left(\sigma_{\text{status}='confirmed'}(O\bowtie I)\right)
\]

Kết quả ID cần tìm: \(A-B\).

### 13.2. SQL dùng `NOT EXISTS`

```sql
SELECT p.sku, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS i
    JOIN orders AS o ON o.order_id = i.order_id
    WHERE i.product_id = p.product_id
      AND o.status = 'confirmed'
)
ORDER BY p.sku;
```

Kết quả: **P106 – Màn hình**.

**Giải thích phần phủ định:** Sản phẩm P103 xuất hiện trong đơn pending `103`, nhưng cũng xuất hiện trong confirmed `102`, nên không thuộc tập “chưa từng được bán confirmed”. Truy vấn chỉ tìm một dòng pending sẽ nhầm.

### 13.3. Anti-join khác `JOIN` thông thường

Một phép nối thường tìm **đối tượng có đối tác**. Anti-join về ý nghĩa tìm **đối tượng không có đối tác thỏa điều kiện**. Trong PostgreSQL, `NOT EXISTS` thường diễn đạt rõ câu hỏi này, không cần tự giả định một phép toán anti-join thành cú pháp SQL chuyên biệt.

Có thể dùng `LEFT JOIN ... WHERE right_pk IS NULL` nếu điều kiện đúng và không gây nhân hàng, nhưng `NOT EXISTS` thường tránh những nhầm lẫn khi thêm lọc bảng phải.

## 14. “Tất cả”: từ lời nói tới lượng từ phổ quát

**Yêu cầu:** “Khách hàng nào đã mua **tất cả sản phẩm thuộc danh mục phụ kiện** trong các đơn confirmed?”

Đây là câu hỏi khó hơn “có mua phụ kiện”. Cần hiểu:

\[
\forall p \in \text{Accessories},\quad
\text{PurchasedConfirmed}(c,p)
\]

Tức là **với mỗi sản phẩm phụ kiện**, khách phải có ít nhất một dòng trong đơn confirmed chứa sản phẩm ấy.

Trong dữ liệu mẫu, nhóm `accessory` có:

- P102 — Chuột
- P103 — Bàn phím

Minh mua cả hai trong đơn confirmed `102`. Lan chỉ mua chuột; Hoa có bàn phím nhưng đơn pending; Bình chỉ mua sách; An chưa mua gì.

Kết quả: **Minh**.

### 14.1. Cách diễn đạt bằng phép chia \(\div\)

Xác định quan hệ:

\[
\mathrm{Required} =
\pi_{\text{product\_id}}
\left(\sigma_{\text{category}='accessory'}(P)\right)
\]

\[
\mathrm{Purchased} =
\pi_{\text{customer\_id},\text{product\_id}}
\left(\sigma_{\text{status}='confirmed'}(O\bowtie I)\right)
\]

Vì `Purchased` có hai thuộc tính `(customer_id, product_id)` và `Required` có `(product_id)`, ta có thể viết:

\[
\mathrm{Qualified} =
\mathrm{Purchased} \div \mathrm{Required}
\]

Đọc: “Những customer ID trong Purchased mà **mọi** product ID trong Required đều xuất hiện cùng”.

**Lưu ý phạm vi ứng viên:** Nếu `Required` rỗng, định nghĩa thực hành của phép chia thường trả các customer ID có trong phép chiếu cột còn lại của `Purchased`, không tự động trả **mọi khách hàng trong C**. Nếu hợp đồng nghiệp vụ nói “tập bắt buộc rỗng thì mọi khách đều thỏa”, cần đưa **toàn bộ tập ứng viên C** vào biểu thức một cách rõ ràng, như ở phần tiếp theo.

### 14.2. Cách tổng quát: tìm “cặp còn thiếu”

Đây là cách suy luận ít phụ thuộc vào phiên bản định nghĩa phép chia:

1. Lập tập **mọi khách**: \(\mathrm{AllC}=\pi_{\text{customer\_id}}(C)\).
2. Lập tập sản phẩm **bắt buộc**: \(\mathrm{Required}\).
3. Lập tập cặp **khách–sản phẩm đã mua confirmed**: \(\mathrm{Purchased}\).
4. Lập tập cặp **phải có**: \(\mathrm{Expected}=\mathrm{AllC}\times\mathrm{Required}\).
5. Tìm cặp **còn thiếu**: \(\mathrm{Missing}=\mathrm{Expected}-\mathrm{Purchased}\).
6. Loại những khách còn thiếu ít nhất một cặp:

\[
\mathrm{Qualified} =
\mathrm{AllC}
-
\pi_{\text{customer\_id}}(\mathrm{Missing})
\]

Đây chính là cách chuyển **“mọi”** thành **“không tồn tại một phần tử bắt buộc bị thiếu”**. Nếu `Required` rỗng thì `Expected` rỗng, `Missing` cũng rỗng và tập kết quả là **mọi khách**, phù hợp với quy ước logic phổ quát trên tập rỗng. Nếu nghiệp vụ không chấp nhận kết quả ấy, phải quy định rõ điều kiện “danh mục phụ kiện phải có ít nhất một sản phẩm”.

### 14.3. SQL bằng hai lớp `NOT EXISTS`

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    -- Không được có sản phẩm phụ kiện nào còn thiếu...
    SELECT 1
    FROM products AS p
    WHERE p.category = 'accessory'
      AND NOT EXISTS (
          -- ... nghĩa là không tìm được đơn confirmed
          -- của khách này có sản phẩm đang xét.
          SELECT 1
          FROM orders AS o
          JOIN order_items AS i
              ON i.order_id = o.order_id
          WHERE o.customer_id = c.customer_id
            AND o.status = 'confirmed'
            AND i.product_id = p.product_id
      )
)
ORDER BY c.customer_code;
```

Kết quả: **C002 – Minh**.

Cách đọc từ trong ra ngoài:

- Lớp `NOT EXISTS` bên trong là: **khách chưa mua sản phẩm phụ kiện p**.
- Lớp `NOT EXISTS` bên ngoài là: **không tồn tại sản phẩm phụ kiện nào mà khách chưa mua**.
- Hai lần phủ định đúng ý nghĩa “đã mua mọi sản phẩm phụ kiện”.

### 14.4. Bẫy của `COUNT(DISTINCT)`

Một cách khác có thể là đếm số SKU phụ kiện phân biệt khách đã mua và so với số SKU phụ kiện bắt buộc. Phương pháp đó đúng **nếu tập đếm được lọc chính xác theo danh mục, trạng thái confirmed, ID sản phẩm và phạm vi thời gian**.

Nếu chỉ dùng `COUNT(*)` số dòng đơn rồi so với số phụ kiện, một khách mua chuột **hai lần** có thể được đếm 2 nhưng chưa từng mua bàn phím. **Số dòng đúng bằng số yêu cầu không chứng minh đã bao phủ mọi phần tử**.

Khi dạy/kiểm tra tính đúng, biểu thức **không có phần tử thiếu** thường minh bạch hơn.

## 15. Đổi tên và self-join: quan hệ với chính nó

Đôi khi một câu yêu cầu chứa hai vai trò thuộc cùng một quan hệ: “Liệt kê nhân viên và quản lý trực tiếp”. Giả sử bảng nhân viên có một `manager_id` tự tham chiếu.

### 15.1. Lược đồ riêng cho ví dụ

```sql
CREATE TEMP TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id)
);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (1, 'Trưởng nhóm', NULL),
    (2, 'Nhân viên A', 1),
    (3, 'Nhân viên B', 1);
```

### 15.2. Phép đổi tên

Gọi hai bản sao:

\[
E_{\mathrm{staff}}=\rho_{\mathrm{staff}}(E)
\]

\[
E_{\mathrm{boss}}=\rho_{\mathrm{boss}}(E)
\]

Nối theo:

\[
E_{\mathrm{staff}}.manager\_id =
E_{\mathrm{boss}}.employee\_id
\]

Chiếu:

\[
\pi_{\mathrm{staff.full\_name},
\mathrm{boss.full\_name}}
\left(
E_{\mathrm{staff}}\bowtie E_{\mathrm{boss}}
\right)
\]

SQL:

```sql
SELECT
    staff.full_name AS employee_name,
    boss.full_name AS manager_name
FROM employees AS staff
JOIN employees AS boss
    ON boss.employee_id = staff.manager_id
ORDER BY staff.employee_id;
```

Kết quả: Nhân viên A → Trưởng nhóm; Nhân viên B → Trưởng nhóm. **Trưởng nhóm** không có quản lý nên không xuất hiện trong `INNER JOIN`.

Muốn giữ cả những người không có quản lý, dùng `LEFT JOIN` và nhận biết đó là **phép mở rộng kiểu outer join**, không phải phép nối trong đại số quan hệ cổ điển.

## 16. Truy vấn tổng hợp: phép mở rộng ngoài đại số quan hệ cổ điển

**Yêu cầu:** “Mỗi khách có bao nhiêu đơn confirmed, kể cả khách chưa có đơn?”

Số lượng, `SUM`, `AVG`, `GROUP BY` và các hàm cửa sổ không thuộc bộ phép toán tập hợp cơ bản của đại số quan hệ cổ điển. Trong **đại số quan hệ mở rộng**, thường dùng ký hiệu gom nhóm \(\gamma\).

### 16.1. Ý tưởng với phép nhóm \(\gamma\)

Trước tiên lọc đơn:

\[
O_{\mathrm{ok}}=\sigma_{\text{status}='confirmed'}(O)
\]

Sau đó tính số đơn theo khách:

\[
G=
\gamma_{\text{customer\_id};\,
\operatorname{COUNT}(\text{order\_id})\to n}
(O_{\mathrm{ok}})
\]

Nhưng \(G\) **chỉ có những khách có ít nhất một đơn confirmed**. Để giữ cả khách có 0 đơn, cần ghép với \(C\) theo kiểu giữ phía trái và thay giá trị đếm không có thành 0 trong mô hình đọc phù hợp.

### 16.2. SQL trả đủ khách

```sql
SELECT
    c.customer_code,
    c.full_name,
    COUNT(o.order_id) FILTER (
        WHERE o.status = 'confirmed'
    ) AS confirmed_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_code, c.full_name
ORDER BY c.customer_code;
```

Kết quả:

| Khách | Số đơn confirmed |
|---|---:|
| Lan | 1 |
| Minh | 2 |
| Hoa | 0 |
| Bình | 1 |
| An | 0 |

**Không dùng `COUNT(*)` để đếm đơn** sau `LEFT JOIN` nếu muốn khách An có 0: một hàng của phía khách vẫn được giữ ngay cả khi phía đơn không khớp. `COUNT(o.order_id)` bỏ qua trường hợp khóa đơn `NULL`.

### 16.3. Khác biệt giữa đếm đơn và đếm dòng hàng

Nếu nối `C → O → I` rồi đếm `o.order_id`, đơn 100 có hai dòng sẽ làm `COUNT(o.order_id)` tăng **2** cho một đơn. Cần:

- Đếm `COUNT(DISTINCT o.order_id)` khi đúng với yêu cầu;
- Hoặc tính tập ID đơn confirmed trước, rồi mới nối vào báo cáo khách;
- Hoặc tránh nối bảng dòng hàng nếu không cần thông tin dòng.

**Truy vấn được thiết kế theo hạt kết quả**, không chỉ theo số bảng nó nối.

## 17. Chia vấn đề lớn thành các quan hệ trung gian có tên

Với yêu cầu dài, một biểu thức đại số lồng quá sâu sẽ khó đọc. Có thể tách thành quan hệ trung gian và chuyển sang `WITH ... AS` (CTE) của SQL.

**Yêu cầu:** “Khách ở Hà Nội đã có ít nhất một đơn confirmed tháng 10 chứa chuột, nhưng chưa từng có đơn confirmed chứa bàn phím.”

Phân rã:

1. `HanoiCustomers`: khách ở Hà Nội.
2. `OctMouseBuyers`: customer ID mua chuột trong confirmed tháng 10.
3. `AnyKeyboardBuyers`: customer ID từng mua bàn phím trong confirmed, không giới hạn tháng.
4. Kết quả: \(\mathrm{HanoiCustomers}\cap\mathrm{OctMouseBuyers}-\mathrm{AnyKeyboardBuyers}\) trên cùng thuộc tính `customer_id`.

### 17.1. Biểu thức tập hợp

\[
H=\pi_{\text{customer\_id}}
\left(\sigma_{\text{city}='Hà Nội'}(C)\right)
\]

\[
M=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{sku}='P102'
\land\text{ordered\_at trong tháng 10/2026}}
(O\bowtie I\bowtie P)
\right)
\]

\[
K=\pi_{\text{customer\_id}}
\left(
\sigma_{\text{status}='confirmed'
\land\text{sku}='P103'}
(O\bowtie I\bowtie P)
\right)
\]

\[
R_{\mathrm{id}}=(H\cap M)-K
\]

Kết quả trên mẫu: **Lan**.

### 17.2. SQL bằng CTE đặt tên theo nghĩa nghiệp vụ

```sql
WITH hanoi_customers AS (
    SELECT customer_id
    FROM customers
    WHERE city = 'Hà Nội'
),
oct_mouse_buyers AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND o.ordered_at >= DATE '2026-10-01'
      AND o.ordered_at < DATE '2026-11-01'
      AND p.sku = 'P102'
),
keyboard_buyers AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    JOIN order_items AS i
        ON i.order_id = o.order_id
    JOIN products AS p
        ON p.product_id = i.product_id
    WHERE o.status = 'confirmed'
      AND p.sku = 'P103'
),
qualified_ids AS (
    (
        SELECT customer_id FROM hanoi_customers
        INTERSECT
        SELECT customer_id FROM oct_mouse_buyers
    )
    EXCEPT
    SELECT customer_id FROM keyboard_buyers
)
SELECT c.customer_code, c.full_name
FROM customers AS c
JOIN qualified_ids AS q
    ON q.customer_id = c.customer_id
ORDER BY c.customer_code;
```

CTE ở đây có mục đích **tách bài toán thành các tập có tên**; không nên khẳng định mỗi CTE tự tạo bảng tạm hay luôn giúp query nhanh hơn. PostgreSQL có thể tối ưu/gộp các CTE theo phiên bản, khả năng tham chiếu và cú pháp. Cần đọc plan thực tế nếu hiệu năng quan trọng.

### 17.3. Lợi ích trong kiểm thử

Có thể chạy riêng từng nhánh:

- `hanoi_customers` → customer ID 1, 3.
- `oct_mouse_buyers` → customer ID 1, 2.
- `keyboard_buyers` → customer ID 2.
- Giao đầu tiên → 1; trừ tập thứ ba → vẫn 1.

Phân tích từng tập trung gian giúp phát hiện điều kiện thiếu hoặc sai đơn vị trước khi đọc câu SQL cuối.

## 18. Từ chuỗi phép toán đến cây đại số

Một chuỗi có thể được biểu diễn thành **cây**: lá là quan hệ nguồn; node là phép toán; kết quả chạy từ các lá lên gốc.

Ví dụ “khách Hà Nội mua chuột trong confirmed tháng 10”:

```mermaid
flowchart TB
    OUT["π customer_code, full_name<br/>Loại trùng theo tập"]
    J3["⋈ I.product_id = P.product_id"]
    J2["⋈ O.order_id = I.order_id"]
    J1["⋈ C.customer_id = O.customer_id"]
    CF["σ city = Hà Nội"]
    OF["σ confirmed và tháng 10/2026"]
    PF["σ sku = P102"]
    C[("Customers")]
    O[("Orders")]
    I[("OrderItems")]
    P[("Products")]

    OUT --> J3
    J3 --> J2
    J3 --> PF
    J2 --> J1
    J2 --> I
    J1 --> CF
    J1 --> OF
    CF --> C
    OF --> O
    PF --> P
```

Cây này thể hiện **thứ tự suy luận logic**. Nó không bảo đảm DBMS sẽ thực hiện các node theo đúng thứ tự vật lý, vì **query optimizer** có thể chọn kế hoạch khác để giảm chi phí.

### 18.1. Thứ tự cú pháp SQL không phải thứ tự xử lý vật lý

Về mặt logic, truy vấn SQL có các tầng `FROM/JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `DISTINCT`, `ORDER BY`, `LIMIT`, nhưng cơ sở dữ liệu có thể tái cấu trúc phép lọc/nối dựa trên điều kiện tương đương và thống kê.

Vì vậy, “đặt `WHERE` ở cuối câu SQL” **không có nghĩa** máy phải tạo toàn bộ tích Descartes khổng lồ rồi mới lọc. PostgreSQL có thể chọn dùng chỉ mục, đẩy bộ lọc hoặc đổi thứ tự inner join.

### 18.2. Đẩy điều kiện chọn xuống gần lá

Một phép tương đương cổ điển:

\[
\sigma_{a\land b}(R)
=
\sigma_a(\sigma_b(R))
\]

Với inner join, nếu điều kiện \(a\) chỉ tham chiếu cột của \(R\), thường có thể đẩy điều kiện ấy xuống trước phép nối:

\[
\sigma_a(R\bowtie S)
=
(\sigma_a R)\bowtie S
\]

Đó là lý do cây lọc khách Hà Nội, đơn confirmed và sản phẩm P102 **trước khi ghép**, làm các quan hệ trung gian dễ hiểu và có thể giảm chi phí.

**Đây là quy tắc tương đương có điều kiện, không phải giấy phép biến đổi mọi câu SQL.** Outer join, `NULL`, phép tổng hợp, `LIMIT` và các biểu thức không thuần túy có thể làm phép biến đổi không giữ nguyên kết quả.

## 19. Phân biệt đại số quan hệ với SQL trong hệ thống thật

### 19.1. Quan hệ là tập; SQL thường là đa tập

Giả sử Lan có hai dòng đơn đều mua P102. Phép chiếu:

\[
\pi_{\text{customer\_id}}(O\bowtie I\bowtie P_{\mathrm{mouse}})
\]

trả ID Lan **một lần** theo ngữ nghĩa tập. SQL:

```sql
SELECT o.customer_id
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
JOIN products AS p ON p.product_id = i.product_id
WHERE p.sku = 'P102';
```

có thể trả Lan **nhiều lần** nếu có nhiều dòng mua. Cần `SELECT DISTINCT` hoặc đổi chiến lược sang `EXISTS` nếu câu hỏi là “những khách nào”.

`UNION`, `INTERSECT` và `EXCEPT` trong SQL thường **loại trùng mặc định**; các dạng `ALL` thực hiện ngữ nghĩa đa tập theo quy tắc từng toán tử.

### 19.2. Đại số quan hệ cổ điển không có `NULL` như SQL

Trong toán học hai giá trị, một vị từ thường đúng hoặc sai. SQL có `NULL` và logic ba giá trị:

```sql
SELECT
    NULL::INTEGER = 1 AS eq_one,
    NULL::INTEGER IS NULL AS is_missing;
-- eq_one = NULL/UNKNOWN, is_missing = TRUE
```

Điều kiện `WHERE` chỉ giữ hàng có biểu thức là **TRUE**, loại cả FALSE và UNKNOWN. Vì vậy một quy tắc biến đổi logic nhìn có vẻ tương đương theo hai giá trị có thể không tương đương khi **`NULL` và các toán tử SQL** tham gia.

Với bộ dữ liệu chính của bài, các cột khóa nối đều `NOT NULL`, nên ví dụ rõ ràng hơn. Với dữ liệu thực tế có cột tùy chọn, phải bổ sung chính sách `NULL` trước khi dịch biểu thức.

### 19.3. `NOT IN` có bẫy với `NULL`

```sql
SELECT 5 NOT IN (1, NULL::INTEGER) AS test;
-- Kết quả là NULL/UNKNOWN, không phải TRUE.
```

Nếu truy vấn con trả `NULL`, `NOT IN` có thể tạo ra kết quả ngoài dự kiến. Khi diễn đạt “không có đối tác nào thỏa điều kiện”, `NOT EXISTS` thường rõ nghĩa hơn, nhất là khi cột ở phía phải có thể `NULL`.

### 19.4. Kết quả không có thứ tự tự nhiên

Đại số quan hệ là tập hợp nên **không lưu thứ tự hàng**. SQL có thể xuất theo thứ tự tình cờ của plan/index nhưng không được cam kết. Muốn “10 đơn mới nhất” cần `ORDER BY ordered_at DESC, order_id DESC LIMIT 10`; đây là ngữ nghĩa **thứ tự và top-k**, ngoài đại số quan hệ cổ điển.

### 19.5. Các phép nối ngoài là phép mở rộng

`INNER JOIN` gần phép nối cổ điển. `LEFT JOIN` giữ cả hàng không có đối tác và đưa `NULL` cho thuộc tính phía phải, tức một phép **mở rộng của ngôn ngữ truy vấn**. Vì vậy đẩy điều kiện `WHERE right_col = ...` qua `LEFT JOIN` có thể khiến hàng không khớp bị loại.

Ví dụ nếu cần “mọi khách cùng số đơn confirmed” thì đặt điều kiện trong phép đếm `FILTER` hoặc trong `ON` của `LEFT JOIN` (đúng theo mục tiêu), không đặt điều kiện `o.status='confirmed'` ở `WHERE` rồi mong An vẫn hiện với số 0.

## 20. Từ đại số tới truy vấn hiệu quả mà vẫn đúng nghĩa

Đại số giúp xác định các phép biến đổi hợp lệ về mặt logic. DBMS quyết định **kế hoạch thực thi** dựa trên số liệu thống kê, chỉ mục và khả năng tối ưu.

### 20.1. Ba mẹo quan trọng

**Mẹo 1 — Lọc sớm theo một bảng:** điều kiện `category='accessory'` chỉ liên quan Products nên có thể được xét sớm trong inner join. Không lặp việc tải tất cả sản phẩm nếu truy vấn chỉ cần phụ kiện.

**Mẹo 2 — Giữ khóa nối khi chiếu sớm:** nếu muốn chiếu bớt cột để giảm kích thước trung gian, **không được bỏ cột cần cho phép nối tiếp theo**. Ví dụ nếu chiếu `Orders` chỉ còn `status` rồi mới muốn nối `OrderItems` theo `order_id`, đã làm mất khóa cần thiết.

**Mẹo 3 — Chọn tồn tại thay vì nhân hàng khi chỉ cần sự tồn tại:** với “khách có ít nhất một đơn”, `EXISTS` hoặc bán nối phù hợp ngữ nghĩa hơn `JOIN` tạo nhiều hàng rồi `DISTINCT`. Tuy nhiên, không khẳng định `EXISTS` luôn nhanh hơn trong mọi trường hợp: hãy kiểm tra kế hoạch.

### 20.2. Không sửa SQL đúng bằng biến đổi không tương đương

| Thao tác “tối ưu” | Rủi ro |
|---|---|
| Chuyển điều kiện của bảng phải từ `ON` sang `WHERE` khi đang `LEFT JOIN` | Làm mất các hàng không có đối tác |
| Bỏ `DISTINCT` khi chỉ trả mã khách sau JOIN 1:N | Trả nhiều bản ghi cho cùng khách |
| Dùng `LIMIT 20` trước phép lọc cần thiết | Bỏ các hàng hợp lệ nằm ngoài 20 dòng được chọn |
| Thay `NOT EXISTS` bằng `status <> 'confirmed'` | Đổi “không có bất kỳ confirmed” thành “có một non-confirmed” |
| Dùng `COUNT(*)` để chứng minh đã mua đủ mọi SKU | Mua một SKU nhiều lần vẫn có thể thiếu SKU khác |
| Thay công thức tiền dòng bằng giá sản phẩm hiện tại | Tính sai dữ liệu lịch sử |
| Dùng `NATURAL JOIN` để tiết kiệm điều kiện | Lược đồ thay đổi có thể âm thầm đổi khóa nối |

### 20.3. Đọc kế hoạch PostgreSQL sau khi có kết quả đúng

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS i ON i.order_id = o.order_id
JOIN products AS p ON p.product_id = i.product_id
WHERE o.status = 'confirmed'
  AND p.category = 'accessory';
```

`EXPLAIN ANALYZE` **chạy** câu truy vấn để đo thực tế. Với dữ liệu lớn, cần cân nhắc môi trường và chi phí. Khi đọc kết quả, xem:

- Số hàng ước lượng so với số hàng thực tế.
- `Seq Scan` hay `Index Scan` có hợp với kích thước/tính chọn lọc không.
- Vị trí lọc `status/category`, các join node và lượng hàng trung gian.
- Chi phí `HashAggregate`/`Unique` nếu cần loại trùng.
- Số block đọc/bị cache hit và thời gian thực tế.

Một sơ đồ đại số có thể đúng về **ngữ nghĩa** nhưng vẫn cần chỉ mục và kế hoạch phù hợp để đáp ứng workload. Bài học đại số quan hệ giúp thiết kế **đúng trước**; tối ưu vật lý là bước sau.

## 21. Phương pháp tự kiểm thử một chuỗi phép toán

Trước khi tin vào kết quả của một truy vấn, hãy đặt ra các trường hợp dễ gây nhầm:

| Trường hợp thử | Lỗi dễ lộ |
|---|---|
| Một khách có nhiều đơn confirmed | `JOIN` làm trùng khách ở đầu ra |
| Một đơn có nhiều dòng cùng sản phẩm | `COUNT(*)` không chứng minh có đủ các sản phẩm khác nhau |
| Khách chỉ có đơn pending/cancelled | “Không confirmed” khác “không có đơn” |
| Khách chưa có đơn nào | `INNER JOIN` loại mất khách cần xuất hiện |
| Sản phẩm chưa từng xuất hiện | Phép hiệu/`NOT EXISTS` phải trả đúng sản phẩm |
| Một khách mua chuột và bàn phím **ở hai đơn khác nhau** | Truy vấn tự ép “cùng một đơn” dù yêu cầu không nói |
| Điều kiện tháng giao giữa năm khác nhau | Quên năm hoặc dùng khoảng ngày sai |
| Tập các sản phẩm bắt buộc rỗng | Cần định nghĩa logic “mọi” trên tập rỗng |
| Khóa nối nullable | `NULL`/logic ba giá trị làm thay đổi kết quả |
| Hai bảng con 1:N cùng được nối | Hàng trung gian bị nhân và số tổng bị sai |

### 21.1. Kiểm tra ở từng cấp

1. **Kiểm tra tập nguồn:** có bao nhiêu Customers, Orders, Items, Products?
2. **Kiểm tra điều kiện cục bộ:** bao nhiêu đơn confirmed; bao nhiêu sản phẩm accessory?
3. **Kiểm tra từng phép nối:** đơn nào nối được với dòng, dòng nào nối với sản phẩm?
4. **Kiểm tra hạt kết quả:** một khách có xuất hiện nhiều lần trước khi chiếu không?
5. **Kiểm tra tập kết quả kỳ vọng:** trường hợp dương, âm và ranh giới.
6. **Kiểm tra SQL tương đương:** nếu có `JOIN + DISTINCT` và `EXISTS`, hai cách có trả cùng **tập khách** không?
7. **Kiểm tra performance** chỉ sau khi logic đúng với dữ liệu đại diện.

### 21.2. Dùng `EXCEPT` so hai tập kết quả

Khi so hai câu SQL trả cùng lược đồ, có thể kiểm tra hai hướng hiệu tập hợp. Ví dụ, nếu `query_a` và `query_b` đều tạo quan hệ một cột `customer_id`:

```sql
WITH query_a AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o
    WHERE o.status = 'confirmed'
),
query_b AS (
    SELECT c.customer_id
    FROM customers AS c
    WHERE EXISTS (
        SELECT 1
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.status = 'confirmed'
    )
)
(
    SELECT customer_id FROM query_a
    EXCEPT
    SELECT customer_id FROM query_b
)
UNION ALL
(
    SELECT customer_id FROM query_b
    EXCEPT
    SELECT customer_id FROM query_a
);
```

Nếu không có hàng nào, hai truy vấn trả **cùng tập `customer_id`** trên bộ dữ liệu đang xét. Điều này **không chứng minh tương đương cho mọi cơ sở dữ liệu có thể có**: vẫn cần phân tích logic và kiểm thử trường hợp biên. Với truy vấn có ý nghĩa đa tập, hai chiều `EXCEPT` mặc định không kiểm tra số lần trùng; cần `EXCEPT ALL` hoặc cách kiểm tra độ bội thích hợp.

## 22. Bài tập tự luyện có đáp án

### Bài 1 — Phép chọn hay phép chiếu?

“Lấy mã và tên khách có `city='Hà Nội'`”. Hãy chỉ ra phép nào lọc hàng, phép nào chọn cột.

**Đáp án:** \(\sigma_{\text{city}='Hà Nội'}(C)\) lọc hàng; \(\pi_{\text{customer\_code},\text{full\_name}}\) chọn cột. Biểu thức đầy đủ:

\[
\pi_{\text{customer\_code},\text{full\_name}}
(\sigma_{\text{city}='Hà Nội'}(C))
\]

### Bài 2 — Vì sao chỉ một bảng là chưa đủ?

“Liệt kê tên khách đã mua P102 trong đơn confirmed.” Cần những quan hệ nào?

**Đáp án:** `Customers`, `Orders`, `OrderItems` và `Products` theo đường \(C\to O\to I\to P\). Dùng điều kiện `O.status='confirmed'`, `P.sku='P102'`, nối qua FK rồi chiếu khách.

### Bài 3 — Vì sao `DISTINCT` có thể cần?

Lan mua chuột trong hai đơn confirmed khác nhau. `SELECT c.full_name` sau khi JOIN các dòng mua có thể trả Lan mấy lần?

**Đáp án:** Có thể **hai lần** hoặc hơn theo số dòng khớp. Nếu câu hỏi là “khách nào”, cần `DISTINCT` hoặc cấu trúc `EXISTS` để trả một khách theo hạt kết quả.

### Bài 4 — Tập khách không có confirmed

Hãy lập biểu thức đại số cho những customer ID chưa từng có đơn confirmed.

**Đáp án:**

\[
\pi_{\text{customer\_id}}(C)
-
\pi_{\text{customer\_id}}
(\sigma_{\text{status}='confirmed'}(O))
\]

Trên mẫu: Hoa và An.

### Bài 5 — Sản phẩm chưa từng nằm trong đơn confirmed

Trên dữ liệu mẫu, sản phẩm nào thỏa? Viết ý tưởng phép hiệu.

**Đáp án:** P106 – Màn hình. Lấy tập mọi `product_id` trong \(P\), trừ tập `product_id` từ `OrderItems` nối `Orders` có `status='confirmed'`.

### Bài 6 — Phép hợp và phép giao

Tập A gồm khách ở Hà Nội: {Lan, Hoa}. Tập B gồm khách có đơn confirmed tháng 10: {Lan, Minh, Bình}. A ∪ B và A ∩ B bằng gì?

**Đáp án:** \(A\cup B=\{\text{Lan, Hoa, Minh, Bình}\}\); \(A\cap B=\{\text{Lan}\}\). Thứ tự trình bày phần tử không quan trọng trong tập.

### Bài 7 — Chữ “và” trong hai mệnh đề mua hàng

“Khách mua P102 và P103” có nên dùng điều kiện `p.sku='P102' AND p.sku='P103'` trong cùng một hàng sản phẩm không?

**Đáp án:** Không. Phải lập hai tập customer ID đã mua từng SKU rồi lấy **giao**, hoặc dùng hai `EXISTS` / truy vấn gom nhóm đủ phân biệt.

### Bài 8 — Mua tất cả phụ kiện

Với nhóm phụ kiện {P102, P103}, ai mua đủ qua đơn confirmed? Vì sao `COUNT(*) = 2` có thể sai?

**Đáp án:** Minh. `COUNT(*)=2` có thể là mua P102 **hai lần**, chưa hề mua P103; cần kiểm tra mọi SKU bắt buộc hoặc `COUNT(DISTINCT product_id)` sau bộ lọc đúng.

### Bài 9 — Điều kiện thời gian

Trong cột `ordered_at TIMESTAMP`, vì sao dùng khoảng `>= '2026-10-01'` và `< '2026-11-01'` thường rõ hơn `BETWEEN '2026-10-01' AND '2026-10-31'`?

**Đáp án:** `BETWEEN` với mốc cuối là **đầu ngày 31/10** sẽ bỏ phần lớn ngày cuối nếu là timestamp. Khoảng nửa mở bao trọn tháng khi đã chọn đúng múi giờ nghiệp vụ.

### Bài 10 — `EXISTS` hay `JOIN`?

Khi chỉ muốn biết những khách có ít nhất một đơn confirmed, dùng `EXISTS` có lợi gì về cách diễn đạt?

**Đáp án:** Diễn đạt trực tiếp lượng từ **“tồn tại”**, tránh tạo nhiều hàng kết quả cho một khách vì nhiều đơn. Hiệu năng cần đo; không mặc định luôn nhanh hơn.

### Bài 11 — Đếm khách không có đơn

Với `LEFT JOIN customers → orders`, tại sao không nên `COUNT(*)` để đếm đơn của khách An?

**Đáp án:** `LEFT JOIN` vẫn tạo một hàng với `orders` là `NULL`. Dùng `COUNT(o.order_id)` hoặc `COUNT(...) FILTER (...)` theo điều kiện.

### Bài 12 — Self-join

Bảng `employees(employee_id, manager_id)` tự tham chiếu. Vì sao dùng hai bí danh `staff` và `boss`?

**Đáp án:** Vì cùng quan hệ đóng hai **vai trò** trong một phép nối. `staff.manager_id = boss.employee_id` xác định người quản lý của nhân viên.

### Bài 13 — Tập bắt buộc rỗng

Nếu không có sản phẩm accessory nào, truy vấn `NOT EXISTS (required_product chưa được mua)` trả những khách nào theo logic phổ quát?

**Đáp án:** Theo cách hiểu toán học “mọi phần tử của tập rỗng”, **mọi khách** đều thỏa. Nếu nghiệp vụ muốn không trả ai, phải thêm điều kiện tập phụ kiện **không rỗng**. Phép chia quan hệ thuần túy có thể có phạm vi ứng viên khác nếu không đưa \(C\) vào biểu thức.

### Bài 14 — Lỗi của `status <> 'confirmed'`

Khách Lan có một đơn confirmed và một đơn cancelled. Truy vấn tìm một đơn `status <> 'confirmed'` có chứng minh Lan “chưa từng có confirmed” không?

**Đáp án:** Không. Nó chỉ chứng minh **có tồn tại một đơn không confirmed**. Phủ định tồn tại đơn confirmed cần `NOT EXISTS` hoặc phép hiệu trên tập customer ID.

### Bài 15 — Tương đương tập hợp

Hai truy vấn A và B trả cùng tập khách nhưng A có mỗi khách một hàng, B trả Lan ba hàng. Theo ngữ nghĩa tập hợp chúng có tương đương không? Theo kết quả SQL `SELECT` thông thường thì sao?

**Đáp án:** Theo **tập**, có thể tương đương nếu sau loại trùng cùng bộ. Theo **đa tập SQL**, chúng khác nhau vì độ bội khác; cần `DISTINCT`, `EXISTS` hoặc xác định hạt phù hợp.

### Bài 16 — Phân biệt tối ưu logic và kế hoạch vật lý

Có phải cây đại số ghi “lọc trước, nối sau” bắt buộc PostgreSQL quét/lọc từng bảng trước rồi mới thực hiện JOIN như đúng vị trí node?

**Đáp án:** Không. Cây mô tả **logic tương đương**; optimizer có thể chọn kế hoạch vật lý khác, dùng chỉ mục, đổi thứ tự inner join, đẩy điều kiện và thống kê. Hãy đọc `EXPLAIN ANALYZE` nếu cần đánh giá.

## 23. Checklist trước khi viết và duyệt truy vấn

1. **Một dòng kết quả đại diện cho đối tượng gì?** Khách, đơn, dòng hàng, sản phẩm hay một nhóm thống kê?
2. **Từ nào quyết định định lượng?** “Có ít nhất một”, “không có”, “cả hai”, “chỉ”, “tất cả”?
3. **Mọi điều kiện có phạm vi rõ không?** Ngày, múi giờ, trạng thái đơn, loại sản phẩm, nguồn ID?
4. **Đã xác định đường FK đúng chưa?** Có bỏ mất bảng liên kết N:M không?
5. **Có điều kiện nào nên lọc ở một quan hệ trước khi nối không?**
6. **Tập đầu vào của phép \(\cup,\cap,-\) có tương thích thuộc tính và miền không?**
7. **Khi chỉ cần sự tồn tại, có thể dùng `EXISTS` thay vì nhân bản dòng bởi JOIN không?**
8. **Khi cần không tồn tại, đã dùng hiệu/`NOT EXISTS` thay vì tìm một bản ghi “khác” chưa?**
9. **Khi cần mọi phần tử, đã kiểm tra từng phần tử yêu cầu và trường hợp tập rỗng chưa?**
10. **Có vô tình áp một điều kiện A và B lên cùng một hàng dù thực ra cần hai sự kiện không?**
11. **Khi chiếu, kết quả có cần `DISTINCT` theo hạt nghiệp vụ không?**
12. **Có `NULL` làm thay đổi logic ba giá trị hoặc `NOT IN` không?**
13. **Nếu dùng `LEFT JOIN`, điều kiện ở `WHERE` có loại mất hàng bên trái không?**
14. **Có dùng `COUNT(child_key)` đúng khi phải giữ các hàng cha không có con không?**
15. **Có JOIN hai quan hệ 1:N rồi làm tổng bị nhân bản không?**
16. **`ORDER BY`, `LIMIT`, phân trang, tổng hợp có được tách khỏi đại số quan hệ cổ điển không?**
17. **Đã kiểm thử trên dữ liệu âm, dữ liệu biên và kết quả kỳ vọng chưa?**
18. **Chỉ tối ưu sau khi chứng minh kết quả đúng và đo được chi phí thực tế chưa?**

## 24. Ghi nhớ cốt lõi

**Từ yêu cầu bằng lời đến đại số quan hệ là quá trình dịch ngữ nghĩa**, không phải thay từng danh từ bằng tên bảng. Hãy chốt **hạt kết quả**, xác định **đường nối**, tách **điều kiện cục bộ**, nhận diện **lượng từ**, sau đó xây những tập trung gian với phép chọn \(\sigma\), chiếu \(\pi\), nối \(\bowtie\), hợp \(\cup\), giao \(\cap\), hiệu \(-\) hoặc phép chia \(\div\) khi cần “mọi”.

Với SQL, đặc biệt chú ý:

- **Đại số quan hệ theo tập hợp** không giữ bộ trùng, còn SQL `SELECT` thông thường có thể giữ trùng; `DISTINCT` và `EXISTS` phải được chọn theo hạt kết quả.
- **“Không có”** là phủ định sự tồn tại, không phải “có một hàng khác điều kiện”.
- **“Tất cả”** có thể chuyển thành “không có phần tử bắt buộc nào còn thiếu”, cần xét trường hợp tập yêu cầu rỗng.
- **`NULL`, `OUTER JOIN`, tổng hợp, `ORDER BY` và `LIMIT`** là những điểm khác hoặc mở rộng so với đại số quan hệ cổ điển.
- **Cây đại số mô tả logic**, không phải lời hứa về thứ tự vật lý mà hệ quản trị sẽ chạy.

Trong **DATABASE_FUNDAMENTALS**, năng lực chuyển một câu nghiệp vụ thành các phép quan hệ là cầu nối giữa **thiết kế bảng, khóa và ràng buộc toàn vẹn, SQL, chuẩn hóa, chỉ mục và tối ưu truy vấn**. Hiểu câu hỏi đúng là tiền đề để viết truy vấn đúng; phép biến đổi và số liệu thực thi mới giúp truy vấn chạy hiệu quả mà không làm sai ý nghĩa dữ liệu.
