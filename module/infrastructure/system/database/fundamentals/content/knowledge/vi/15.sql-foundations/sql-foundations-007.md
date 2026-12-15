# JOIN và ảnh hưởng của số lượng bản ghi khớp đến kết quả

Một khách hàng có ba đơn hàng; mỗi đơn hàng lại có nhiều dòng sản phẩm. Khi viết `JOIN`, một hàng khách hàng sẽ xuất hiện **bao nhiêu lần** trong kết quả? Nếu tiếp tục nối bảng nhãn đơn hàng, vì sao tổng doanh thu có thể bất ngờ tăng gấp đôi dù không phát sinh giao dịch mới?

Muốn trả lời, cần hiểu **số lượng bản ghi khớp** (*join multiplicity* hoặc *join cardinality*): với mỗi hàng ở một phía, có **0, 1 hay nhiều hàng** phía kia thỏa điều kiện nối. `JOIN` không tự lựa chọn “một hàng đại diện”; nó tạo kết quả theo tất cả các cặp khớp mà câu SQL yêu cầu. Vì thế, thiết kế đúng khóa và điều kiện nối quan trọng không kém việc nhớ cú pháp.

Bài học thuộc chương **Nền tảng SQL** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức bảng, định danh, khóa chính/khóa ngoại, ràng buộc toàn vẹn, chuẩn hóa, giao dịch, chỉ mục và cách đọc kế hoạch truy vấn. Ví dụ thực hành dùng **PostgreSQL** và dữ liệu minh họa; nguyên lý về số hàng ghép áp dụng rộng rãi cho SQL quan hệ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải cách `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN` và `FULL OUTER JOIN` xử lý hàng khớp và không khớp.
2. Dự đoán số hàng kết quả từ quan hệ **1:1**, **1:N**, **N:M**, bao gồm trường hợp một khóa có nhiều bản ghi ở cả hai phía.
3. Phân biệt **số hàng sau JOIN**, **số thực thể duy nhất** và **số sự kiện nghiệp vụ thực**.
4. Nhận biết lỗi nối thiếu điều kiện, nối theo thuộc tính không duy nhất hoặc nối thiếu thành phần khóa ghép.
5. Giải thích vì sao hai bảng con 1:N được JOIN đồng thời có thể gây **fan-out**, nhân các dòng tiền hoặc số liệu tổng hợp.
6. Dùng `COUNT(*)`, `COUNT(cột)`, `COUNT(DISTINCT ...)`, `EXISTS`, `NOT EXISTS` và tổng hợp trước JOIN khi phù hợp.
7. Xử lý khác biệt giữa điều kiện đặt trong `ON` và `WHERE` ở **outer join**, và dùng `EXPLAIN` để kiểm tra ước lượng số hàng.

## 2. JOIN làm gì với các bản ghi?

Một **JOIN** kết hợp hàng từ hai nguồn theo một điều kiện. Trong cách viết:

```sql
SELECT ...
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

DBMS xét những cặp hàng có mã khách phù hợp. Nếu một khách có **ba đơn**, hàng khách đó xuất hiện **ba lần** trong kết quả, mỗi lần đi với một đơn khác nhau. Điều này **không phải dữ liệu khách hàng bị nhân bản trong bảng**; đó là kết quả của mối liên hệ một–nhiều.

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Điều cần đếm | Ví dụ |
|---|---|---|
| Có bao nhiêu khách hàng? | Khóa khách duy nhất ở `customers` | 4 |
| Có bao nhiêu đơn hàng? | Khóa đơn duy nhất ở `orders` | 5 |
| JOIN khách với đơn có bao nhiêu hàng? | Tất cả cặp khách–đơn khớp điều kiện | 5 với `INNER JOIN`, 6 với `LEFT JOIN` trong bộ dữ liệu bài |

Không thể suy ra số khách từ `COUNT(*)` của truy vấn JOIN mà không xem xét quan hệ khớp. Cũng không thể coi mọi hàng JOIN là một giao dịch mới: JOIN chỉ **trình bày các tổ hợp bản ghi hiện có**.

### 2.2. Phân biệt cardinality của bảng và của mối quan hệ

Trong cơ sở dữ liệu:

- **Cardinality của bảng/kết quả** thường là **số hàng**.
- **Cardinality của quan hệ ER** thường mô tả 1:1, 1:N hoặc N:M.
- **Multiplicity của JOIN** mô tả có bao nhiêu cặp/hàng khớp thực tế khi xét điều kiện nối.

Một thiết kế 1:N cho phép một khách có nhiều đơn, nhưng **không bắt buộc mỗi khách có ít nhất một đơn**. Số lượng thật được quyết định bởi dữ liệu tại thời điểm truy vấn và các bộ lọc đang có hiệu lực.

## 3. Bộ dữ liệu dùng xuyên suốt

Ta xét hệ thống bán hàng nhỏ với bốn bảng: `customers`, `orders`, `order_items` và `order_tags`.

**Customers — khách hàng**

| customer_id | full_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**Orders — đơn hàng**

| order_id | customer_id | total_amount |
|---:|---:|---:|
| 101 | 1 | 200 |
| 102 | 1 | 100 |
| 103 | 2 | 180 |
| 104 | 3 | 60 |
| 105 | 1 | 50 |

**OrderItems — các dòng hàng** (đơn giá và tổng tiền tính theo đơn vị minh họa)

| item_id | order_id | sku | quantity | unit_price | Thành tiền |
|---:|---:|---|---:|---:|---:|
| 1 | 101 | P1 | 2 | 50 | 100 |
| 2 | 101 | P2 | 1 | 100 | 100 |
| 3 | 102 | P2 | 1 | 100 | 100 |
| 4 | 103 | P1 | 3 | 50 | 150 |
| 5 | 103 | P3 | 1 | 30 | 30 |
| 6 | 104 | P3 | 2 | 30 | 60 |
| 7 | 105 | P1 | 1 | 50 | 50 |

**OrderTags — nhãn của từng đơn**

| order_id | tag_code |
|---:|---|
| 101 | GIFT |
| 101 | PRIORITY |
| 102 | GIFT |
| 103 | REFERRAL |
| 103 | REPEAT |

Giả định:

- `customers.customer_id` và `orders.order_id` là khóa chính.
- `orders.customer_id` là FK bắt buộc tới `customers`.
- `order_items.item_id` là PK; `order_items.order_id` là FK.
- `order_tags(order_id, tag_code)` là PK ghép; mỗi đơn có thể có nhiều nhãn, hoặc không có nhãn nào.
- Giá trị `orders.total_amount` bằng tổng `quantity × unit_price` của các dòng hàng trong **bộ dữ liệu minh họa**.
- Khách Dũng chưa có đơn, còn đơn 104 và 105 chưa được gắn nhãn.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "chứa"
    ORDERS ||--o{ ORDER_TAGS : "gắn nhãn"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        numeric total_amount
    }
    ORDER_ITEMS {
        bigint item_id PK
        bigint order_id FK
        integer quantity
    }
    ORDER_TAGS {
        bigint order_id PK,FK
        text tag_code PK
    }
```

Tổng số đơn là **5**, tổng số dòng hàng là **7**, tổng tiền đúng là **590** và có **1 khách chưa có đơn**. Ta sẽ dùng các con số này để phát hiện kết quả JOIN bị nhân sai.

## 4. Tạo các bảng bằng PostgreSQL

Chỉ chạy script trong **database học tập** nơi bạn có quyền tạo schema. Giả định schema `training_join_counts` chưa tồn tại.

### 4.1. DDL và ràng buộc

```sql
CREATE SCHEMA training_join_counts;

CREATE TABLE training_join_counts.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE training_join_counts.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES training_join_counts.customers(customer_id),
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0)
);

CREATE TABLE training_join_counts.order_items (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES training_join_counts.orders(order_id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE training_join_counts.order_tags (
    order_id BIGINT NOT NULL
        REFERENCES training_join_counts.orders(order_id),
    tag_code TEXT NOT NULL,
    PRIMARY KEY (order_id, tag_code)
);
```

**PK** giúp xác định hàng duy nhất; **FK** bảo vệ tồn tại tham chiếu. Hai loại constraint này góp phần xác định số hàng khớp có thể có nhưng **không tự viết điều kiện JOIN** cho truy vấn và **không bắt DBMS chỉ trả một hàng cho mỗi khách**.

### 4.2. Dữ liệu minh họa

```sql
INSERT INTO training_join_counts.customers
    (customer_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO training_join_counts.orders
    (order_id, customer_id, total_amount)
VALUES
    (101, 1, 200),
    (102, 1, 100),
    (103, 2, 180),
    (104, 3, 60),
    (105, 1, 50);

INSERT INTO training_join_counts.order_items
    (item_id, order_id, sku, quantity, unit_price)
VALUES
    (1, 101, 'P1', 2, 50),
    (2, 101, 'P2', 1, 100),
    (3, 102, 'P2', 1, 100),
    (4, 103, 'P1', 3, 50),
    (5, 103, 'P3', 1, 30),
    (6, 104, 'P3', 2, 30),
    (7, 105, 'P1', 1, 50);

INSERT INTO training_join_counts.order_tags
    (order_id, tag_code)
VALUES
    (101, 'GIFT'),
    (101, 'PRIORITY'),
    (102, 'GIFT'),
    (103, 'REFERRAL'),
    (103, 'REPEAT');
```

Các ví dụ tiếp theo giả định dữ liệu không bị sửa giữa các truy vấn.

## 5. INNER JOIN: mỗi cặp khớp tạo một hàng

### 5.1. Quan hệ khách hàng – đơn hàng (1:N)

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM training_join_counts.customers AS c
INNER JOIN training_join_counts.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 1 | An | 105 |
| 2 | Bình | 103 |
| 3 | Chi | 104 |

Có **5 hàng**, vì có 5 đơn hàng có khách tương ứng. An xuất hiện **3 lần** bởi An có 3 đơn, không phải vì bảng `customers` lưu trùng An. Dũng không xuất hiện vì không có đơn nào khớp.

**Quy tắc thực hành:** nếu điều kiện JOIN từ bảng con trỏ tới **PK/UNIQUE của bảng cha**, mỗi hàng con có **tối đa một** hàng cha khớp. Với FK `NOT NULL` được thực thi và không thêm bộ lọc, mỗi hàng con ở đây khớp **đúng một** hàng cha. Do đó, INNER JOIN giữa `orders` và `customers` cho đúng **5 hàng**.

### 5.2. Một hàng cha có nhiều hàng con

Phía ngược lại, mỗi khách có số đơn khác nhau:

| customer_id | Số đơn khớp |
|---:|---:|
| 1 | 3 |
| 2 | 1 |
| 3 | 1 |
| 4 | 0 |

Với INNER JOIN, số hàng đóng góp từ khách thứ `i` bằng **số đơn khớp với khách đó**. Tổng là `3 + 1 + 1 + 0 = 5`.

### 5.3. INNER JOIN có thể trả ít, bằng hoặc nhiều hơn đầu vào

Không có quy tắc “JOIN hai bảng sẽ trả số hàng bằng bảng lớn hơn” cho mọi trường hợp:

- Nếu mỗi hàng bên trái khớp **không có hàng nào**, kết quả có thể bằng 0.
- Nếu mỗi hàng bên trái khớp **đúng một hàng**, kết quả bằng số hàng bên trái (trong phạm vi được xét).
- Nếu một hàng bên trái khớp **nhiều hàng**, kết quả có thể **lớn hơn** số hàng bên trái.
- Nếu hai phía cùng có khóa nối **không duy nhất**, một nhóm giá trị có thể tạo nhiều cặp theo quy tắc tích.

Vì vậy, số hàng phải suy từ **điều kiện JOIN, tính duy nhất và phân bố dữ liệu**, không chỉ từ tên loại JOIN.

## 6. Công thức số bản ghi khớp

Với equijoin theo khóa `k` và không có điều kiện phụ khác, đặt:

- `f_R(k)` là số hàng ở R có khóa nối `k`.
- `f_S(k)` là số hàng ở S có khóa nối `k`.

Khi xét các giá trị `k` có thể so sánh bằng nhau theo điều kiện nối, số cặp của `INNER JOIN` là:

```text
|R ⋈_(R.k = S.k) S|
  = Σ_k [f_R(k) × f_S(k)]
```

Trong SQL, so sánh `NULL = NULL` không trả `TRUE`, nên các hàng có khóa `NULL` không đóng góp vào equijoin thông thường; các kiểu điều kiện khác như `IS NOT DISTINCT FROM` có ngữ nghĩa riêng.

### 6.1. Tại sao có phép nhân?

Nếu phía R có **2 hàng** cùng giá trị `k = X` và phía S có **3 hàng** cùng `k = X`, mỗi hàng R khớp cả 3 hàng S:

```text
2 hàng của R × 3 hàng của S
= 6 cặp JOIN cho khóa X
```

| R.row_id | S.row_id | Khóa chung |
|---|---|---|
| R1 | S1 | X |
| R1 | S2 | X |
| R1 | S3 | X |
| R2 | S1 | X |
| R2 | S2 | X |
| R2 | S3 | X |

Đó là **multiplication of matches**. Nếu bảng R có nhiều nhóm khóa, cộng số cặp của từng nhóm để ra tổng số hàng.

### 6.2. Các trường hợp theo tính duy nhất

| Tính chất của điều kiện nối | Số hàng khớp cho một giá trị khóa | Ví dụ |
|---|---|---|
| **1:1**: hai phía đều duy nhất | Tối đa `1 × 1 = 1` | Tài khoản – hồ sơ mở rộng có FK duy nhất |
| **1:N**: một phía duy nhất, phía kia lặp | `1 × N = N` | Khách hàng – đơn hàng |
| **N:M**: hai phía cùng có thể lặp | `N × M` | Hai tập sự kiện cùng gắn theo một nhãn/nhóm |
| Không có hàng khớp | `N × 0 = 0` trong INNER JOIN | Khách Dũng – Orders |

Một quan hệ **N:M** giữa hai thực thể trong mô hình ER thường nên dùng bảng liên kết; nhưng về **số cặp SQL**, bất cứ equijoin nào trên cột không duy nhất ở cả hai phía đều có thể mang bản chất nhân `N × M`, kể cả khi mục tiêu nghiệp vụ không phải quan hệ N:M.

## 7. OUTER JOIN: giữ hàng không khớp

### 7.1. LEFT JOIN và hàng NULL bổ sung

`LEFT JOIN` giữ **mọi hàng bên trái**. Với hàng có khớp, nó trả **mọi cặp khớp** như INNER JOIN; nếu một hàng trái **không khớp** hàng phải nào, truy vấn vẫn tạo một hàng kết quả với các cột phía phải là `NULL`.

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 1 | An | 105 |
| 2 | Bình | 103 |
| 3 | Chi | 104 |
| 4 | Dũng | *NULL* |

Có **6 hàng**: 5 đơn khớp + **1 hàng không khớp** cho Dũng. Hàng NULL này là **kết quả của outer join**, không phải một đơn hàng có thật với `order_id = NULL` trong bảng `orders`.

Với LEFT JOIN không có lọc sau nối, mỗi hàng bên trái đóng góp:

```text
max(1, số hàng phải khớp với hàng trái)
```

Áp dụng cho bốn khách: `max(1,3) + max(1,1) + max(1,1) + max(1,0) = 6`.

### 7.2. RIGHT JOIN và FULL OUTER JOIN

- **RIGHT JOIN** giữ mọi hàng của **bảng phải**, thêm các cột bên trái thành `NULL` nếu không khớp. Có thể hiểu bằng cách hoán đổi hai phía của LEFT JOIN, sau khi điều chỉnh điều kiện và các cột cần giữ.
- **FULL OUTER JOIN** giữ tất cả cặp khớp và thêm các hàng không khớp từ **cả hai phía**.

Trong dữ liệu hiện tại, FK `orders.customer_id NOT NULL` tới `customers` bảo đảm mọi đơn có khách, nên khi FULL JOIN theo đúng FK sẽ không có hàng đơn “mồ côi” ở phía phải. FULL JOIN vẫn bổ sung hàng Dũng không có đơn. Khi dữ liệu không có FK, có bộ lọc khác hoặc nguồn là tập kết quả trung gian, cả hai phía có thể xuất hiện hàng không khớp.

### 7.3. ON khác WHERE đối với LEFT JOIN

Hai câu dưới đây **không tương đương**.

**A — điều kiện lọc đặt trong ON:**

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
 AND o.total_amount >= 100
ORDER BY c.customer_id, o.order_id;
```

Kết quả gồm:

| full_name | order_id | total_amount |
|---|---:|---:|
| An | 101 | 200 |
| An | 102 | 100 |
| Bình | 103 | 180 |
| Chi | *NULL* | *NULL* |
| Dũng | *NULL* | *NULL* |

Có **5 hàng**. Cả Chi và Dũng vẫn xuất hiện, vì **không có đơn nào đáp ứng ngưỡng** để ghép; LEFT JOIN bảo toàn hàng trái.

**B — điều kiện lọc đặt trong WHERE:**

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.total_amount >= 100
ORDER BY c.customer_id, o.order_id;
```

Chỉ còn **3 hàng**: An–101, An–102 và Bình–103. Các hàng được bổ sung `NULL` không qua được `WHERE o.total_amount >= 100` vì phép so sánh trả `UNKNOWN`; Chi và Dũng bị loại.

**Ý nghĩa:** Với outer join, predicate ở `ON` xác định **cặp nào được ghép**, còn `WHERE` lọc **kết quả sau ghép**. Với INNER JOIN đơn giản, điều kiện lọc tương đương thường có thể đặt ở hai vị trí; với OUTER JOIN không được tự chuyển vị trí mà chưa chứng minh giữ nguyên kết quả.

## 8. Đếm chính xác sau JOIN

### 8.1. COUNT(*) không phải số đơn khi LEFT JOIN

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS real_orders
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | full_name | joined_rows | real_orders |
|---:|---|---:|---:|
| 1 | An | 3 | 3 |
| 2 | Bình | 1 | 1 |
| 3 | Chi | 1 | 1 |
| 4 | Dũng | **1** | **0** |

`COUNT(*)` đếm **mọi hàng của kết quả nhóm**, kể cả hàng có phía phải NULL do LEFT JOIN. `COUNT(o.order_id)` chỉ đếm những giá trị khác `NULL` của khóa đơn; vì khóa đơn không nullable, đây là số đơn thật theo mối nối.

### 8.2. COUNT(DISTINCT ...) và đếm định danh

Khi JOIN thêm bảng dòng hàng, cùng một `order_id` có thể xuất hiện nhiều lần. Ví dụ đơn 101 có 2 dòng hàng, nên nếu cần **số đơn duy nhất** theo khách, dùng:

```sql
SELECT
    c.customer_id,
    COUNT(DISTINCT o.order_id) AS distinct_order_count
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Kết quả số đơn vẫn là **3, 1, 1, 0**. `COUNT(DISTINCT o.order_id)` phù hợp vì câu hỏi đếm **định danh đơn khác nhau**, không phải số dòng của kết quả JOIN.

**Nhưng `DISTINCT` không sửa mọi vấn đề.** Nếu JOIN sai điều kiện hoặc tổng tiền bị nhân lên do JOIN, việc chỉ thêm `COUNT(DISTINCT ...)` có thể che một biểu hiện mà chưa sửa nguyên nhân. Ngoài ra, `SUM(DISTINCT total_amount)` **không** phải cách tính tổng doanh thu chuẩn: hai đơn khác nhau có thể có cùng giá trị tiền, và DISTINCT sẽ chỉ cộng một lần giá trị đó.

## 9. Nối qua nhiều cấp và lỗi nhân tổng tiền

### 9.1. Orders JOIN OrderItems: 5 đơn thành 7 hàng

```sql
SELECT
    o.order_id,
    o.total_amount,
    i.item_id,
    i.quantity * i.unit_price AS line_amount
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id;
```

Số hàng mỗi đơn:

| order_id | Số dòng hàng | total_amount của đơn |
|---:|---:|---:|
| 101 | 2 | 200 |
| 102 | 1 | 100 |
| 103 | 2 | 180 |
| 104 | 1 | 60 |
| 105 | 1 | 50 |

Tổng là **7 hàng**. Mỗi `o.total_amount` bị lặp theo **số dòng hàng** của đơn tương ứng.

Nếu tính:

```sql
SELECT SUM(o.total_amount) AS wrong_total
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
```

Kết quả là:

```text
200 × 2 + 100 × 1 + 180 × 2 + 60 × 1 + 50 × 1
= 970
```

Đó là **sai** nếu mục tiêu là tổng giá trị các đơn. Tổng đúng theo bảng `orders` là:

```sql
SELECT SUM(total_amount) AS correct_total
FROM training_join_counts.orders;
-- 590
```

Nếu mục tiêu là doanh thu tính từ **dòng sản phẩm**, có thể cộng giá trị dòng hàng — mỗi dòng xuất hiện một lần khi JOIN đúng đơn với dòng:

```sql
SELECT SUM(i.quantity * i.unit_price) AS line_based_total
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
-- 590
```

**Phân biệt đơn vị đo:** `o.total_amount` là **một số trên mỗi đơn**; `i.quantity × i.unit_price` là **một số trên mỗi dòng hàng**. Khi JOIN làm thay đổi mức chi tiết (*grain*) từ “đơn” sang “dòng hàng”, phải tổng hợp ở **đúng grain của đại lượng**, không cộng một đại lượng cấp đơn trên mỗi dòng.

### 9.2. Grain: một hàng đại diện cho điều gì?

| Bảng/kết quả | Grain |
|---|---|
| `customers` | Một khách hàng |
| `orders` | Một đơn hàng |
| `order_items` | Một dòng hàng trong đơn |
| `order_tags` | Một nhãn được gắn cho một đơn |
| `orders JOIN order_items` | Một dòng hàng kèm thông tin đơn |
| `orders JOIN order_items JOIN order_tags` | Một **cặp** dòng hàng–nhãn trong cùng đơn, không phải một dòng hàng duy nhất |

Khi câu hỏi nghiệp vụ nói “một đơn”, hãy kiểm tra xem truy vấn có đang ở grain “một dòng hàng” hoặc “một cặp dòng hàng–nhãn” hay không.

## 10. Fan-out khi JOIN hai bảng con một–nhiều

Giả sử một đơn có **2 dòng hàng** và **2 nhãn**. Nếu JOIN đồng thời cả hai bảng con theo `order_id`, mỗi dòng hàng khớp với mỗi nhãn của cùng đơn:

```text
Đơn 101:
    2 dòng hàng × 2 nhãn = 4 hàng JOIN

Đơn 103:
    2 dòng hàng × 2 nhãn = 4 hàng JOIN
```

Đây là dạng **fan-out nhiều nhánh**: hai mối quan hệ 1:N từ cùng một bảng cha tạo phép nhân `N × M` trong mỗi nhóm cha.

### 10.1. Truy vấn dễ gây sai

```sql
SELECT
    o.order_id,
    i.item_id,
    t.tag_code,
    i.quantity * i.unit_price AS line_amount
FROM training_join_counts.orders AS o
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN training_join_counts.order_tags AS t
  ON t.order_id = o.order_id
ORDER BY o.order_id, i.item_id, t.tag_code;
```

Số hàng dự kiến:

| order_id | Dòng hàng | Nhãn | Số hàng sau hai LEFT JOIN |
|---:|---:|---:|---:|
| 101 | 2 | 2 | 4 |
| 102 | 1 | 1 | 1 |
| 103 | 2 | 2 | 4 |
| 104 | 1 | 0 | 1 (nhãn NULL) |
| 105 | 1 | 0 | 1 (nhãn NULL) |
| **Tổng** | **7** | **5** | **11** |

Vì `LEFT JOIN` giữ ít nhất một hàng đại diện cho mỗi phía không khớp, số hàng cho một đơn trong tình huống không lọc là `max(1, số dòng hàng) × max(1, số nhãn)`.

### 10.2. Lỗi tổng hợp do fan-out

```sql
SELECT SUM(i.quantity * i.unit_price) AS wrong_total
FROM training_join_counts.orders AS o
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN training_join_counts.order_tags AS t
  ON t.order_id = o.order_id;
-- 970, không phải 590
```

Giá trị đơn 101 (**200**) bị tính **hai lần** vì có hai nhãn; tương tự đơn 103 (**180**) bị nhân hai. Kết quả 970 **không có nghĩa doanh thu tăng**. Nó chỉ phản ánh một đại lượng cấp dòng hàng đã bị nhân với số nhãn.

### 10.3. Cách sửa 1: tổng hợp riêng từng bảng con trước khi JOIN

Muốn báo cáo **mỗi đơn một hàng**, gồm tổng giá trị dòng hàng và số nhãn:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS items_amount,
        COUNT(*) AS item_count
    FROM training_join_counts.order_items
    GROUP BY order_id
),
tag_counts AS (
    SELECT
        order_id,
        COUNT(*) AS tag_count
    FROM training_join_counts.order_tags
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(i.items_amount, 0) AS items_amount,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(t.tag_count, 0) AS tag_count
FROM training_join_counts.orders AS o
LEFT JOIN item_totals AS i ON i.order_id = o.order_id
LEFT JOIN tag_counts AS t ON t.order_id = o.order_id
ORDER BY o.order_id;
```

Mỗi CTE trả **tối đa một hàng cho mỗi `order_id`** vì `GROUP BY order_id`. Khi LEFT JOIN về `orders`, không còn phép nhân giữa dòng hàng và nhãn. Tổng `items_amount` của năm đơn là **590**.

**Lưu ý:** `COALESCE(..., 0)` hợp lý khi nghiệp vụ xem “không có dòng/nhãn” là 0. Nếu “chưa biết” khác với “bằng 0”, cần giữ `NULL` hoặc mô hình hóa trạng thái riêng.

### 10.4. Cách sửa 2: chỉ kiểm tra tồn tại bằng EXISTS

Nếu mục tiêu là “đơn nào có nhãn GIFT?”, không cần JOIN để lấy tất cả cặp đơn–nhãn:

```sql
SELECT o.order_id, o.total_amount
FROM training_join_counts.orders AS o
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag_code = 'GIFT'
)
ORDER BY o.order_id;
```

Kết quả có đơn **101** và **102**, mỗi đơn **một lần**. `EXISTS` kiểm tra **có ít nhất một hàng khớp** và không nhân mỗi hàng trái theo số hàng con.

## 11. JOIN để kiểm tra “có” và “không có” quan hệ

### 11.1. Tìm khách hàng có đơn

Nếu chỉ cần **danh sách khách có ít nhất một đơn**, dùng `EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Kết quả: An, Bình, Chi, mỗi khách đúng một hàng. Nếu viết `INNER JOIN` rồi chỉ chọn tên, An sẽ xuất hiện ba lần trừ khi thêm `DISTINCT` hoặc nhóm. `EXISTS` thường thể hiện rõ ý “có ít nhất một”, và DBMS có thể tối ưu thành **semijoin**.

### 11.2. Tìm khách hàng chưa có đơn

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Kết quả: **Dũng**.

Cũng có thể dùng:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

Trong ví dụ, hai truy vấn tương đương vì `orders.order_id` là PK không `NULL`. Khi chuyển sang điều kiện phức tạp hoặc cột bên phải có thể `NULL`, nên xác định rõ “không khớp” và tránh dùng một cột nullable làm tín hiệu một cách tùy tiện.

**Tránh bẫy `NOT IN`:** nếu tập bên phải chứa `NULL`, ngữ nghĩa ba giá trị của SQL có thể khiến `NOT IN (subquery)` không trả kết quả như mong đợi. `NOT EXISTS` với điều kiện tương quan rõ ràng thường dễ kiểm soát hơn.

## 12. Lỗi nối thiếu khóa và nối theo cột không duy nhất

### 12.1. Thiếu điều kiện JOIN có thể thành tích Descartes

```sql
-- SAI nếu muốn đơn của đúng khách hàng:
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
CROSS JOIN training_join_counts.orders AS o;
```

Ở dữ liệu mẫu, câu lệnh tạo **4 × 5 = 20 hàng**: mọi khách đứng cạnh mọi đơn. Có hàng “Dũng–101” dù Dũng chưa đặt đơn nào. Đây là **tổ hợp** chứ không phải sự kiện nghiệp vụ được xác nhận.

Nối đúng:

```sql
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id;
-- 5 hàng
```

Viết `INNER JOIN ... ON TRUE` hoặc `FROM customers c, orders o` mà không có điều kiện tương ứng cũng có thể tạo hiệu ứng như CROSS JOIN. Đừng để từ khóa `JOIN` làm ta chủ quan rằng đã có điều kiện chính xác.

### 12.2. Nối theo tên không bảo đảm tính duy nhất

Hai khách khác nhau có thể cùng tên “An”; hai sản phẩm có thể cùng tên “Bàn phím”. Nếu nối các bảng theo tên hiển thị thay vì khóa định danh ổn định, một hàng có thể khớp nhiều hàng ngoài ý muốn.

Hãy ưu tiên `customer_id`, `order_id`, hoặc khóa duy nhất đã được khai báo đúng phạm vi. Nếu nghiệp vụ cố ý ghép theo thuộc tính không duy nhất, phải **dự đoán multiplicity** của điều kiện đó.

### 12.3. Thiếu một phần khóa ghép (multi-tenant)

Một hệ thống nhiều tổ chức lưu khóa đơn là **`(tenant_id, order_id)`**. Hai tenant có thể cùng có `order_id=10`.

```sql
-- Minh họa điều kiện thiếu tenant (SAI):
SELECT o.tenant_id, o.order_id, i.sku
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

Nếu chỉ ghép theo `order_id`, dòng hàng của tenant khác có thể ghép nhầm. Cần dùng **đầy đủ khóa ghép**:

```sql
SELECT o.tenant_id, o.order_id, i.sku
FROM orders AS o
JOIN order_items AS i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id;
```

Hai ví dụ này minh họa **cấu trúc JOIN** trên các bảng `orders` và `order_items` có cột tenant, **không chạy trực tiếp** trên schema `training_join_counts` phía trên vì schema ví dụ không có `tenant_id`.

### 12.4. NATURAL JOIN và USING

`NATURAL JOIN` tự sử dụng **mọi cột cùng tên** để ghép. Nếu sau này bổ sung một cột cùng tên nhưng khác ý nghĩa, truy vấn có thể âm thầm đổi kết quả. `JOIN ... USING (customer_id)` diễn đạt rõ danh sách cột trùng tên được dùng, nhưng cần cẩn thận khi có nhiều khóa. Với SQL nghiệp vụ quan trọng, `JOIN ... ON ...` thường dễ đọc và kiểm soát nhất.

## 13. Khóa và ràng buộc ảnh hưởng thế nào tới số khớp?

| Ràng buộc | Điều bảo đảm | Điều **không** bảo đảm |
|---|---|---|
| `PRIMARY KEY` trên `customers.customer_id` | Một mã khách có tối đa một hàng cha | Mỗi khách phải có đơn |
| `FOREIGN KEY` `orders.customer_id → customers.customer_id` | Mỗi mã khách không NULL trên đơn trỏ tới khách hợp lệ | Mỗi khách chỉ có một đơn |
| `UNIQUE(orders.customer_id)` nếu nghiệp vụ cho phép | Mỗi mã khách xuất hiện tối đa một lần ở bảng orders; sẽ đổi quan hệ từ 1:N thành tối đa 1:1 | Mỗi khách chắc chắn có đơn |
| `NOT NULL(orders.customer_id)` | Mỗi đơn phải có một mã khách | Mã khách tồn tại nếu không có FK |
| PK ghép `(order_id, tag_code)` | Một nhãn không lặp trong cùng một đơn | Một đơn chỉ có tối đa một nhãn |

FK trỏ tới PK hoặc khóa duy nhất thích hợp giúp ngăn **hàng con khớp nhiều hàng cha do mã cha trùng**. Nhưng **JOIN theo cột khác PK** có thể vẫn nhân số cặp, và FK không bắt truy vấn dùng khóa mà ta mong muốn.

Trong thiết kế quan hệ 1:1 theo kiểu cha–con, bảng con thường có `parent_id` vừa là FK vừa là `PRIMARY KEY`, hoặc FK kèm `UNIQUE` thích hợp. Khi đó mỗi hàng cha có **tối đa một** hàng con cùng kiểu, nhưng có thể **không có** hàng con; cần xét INNER hay LEFT JOIN để biết kết quả.

## 14. Thống kê, chi phí và kế hoạch thực thi

### 14.1. Số hàng logic khác cách thực thi vật lý

Một JOIN theo điều kiện có thể được mô tả toán học bằng **tích các bộ rồi lọc**, nhưng DBMS không bắt buộc tạo toàn bộ tích trước. PostgreSQL có thể chọn:

- **Nested Loop:** duyệt một phía rồi tìm hàng khớp ở phía kia, có thể dùng chỉ mục.
- **Hash Join:** xây dựng cấu trúc băm cho một phía và dò phía còn lại theo khóa.
- **Merge Join:** dùng các đầu vào được sắp xếp theo khóa để tìm những nhóm khớp.

Các thuật toán đều phải trả **các hàng khớp theo ngữ nghĩa SQL**, nhưng sử dụng CPU, bộ nhớ, đĩa và chỉ mục khác nhau. Nếu kết quả logic thật sự có hàng triệu cặp, tối ưu vật lý vẫn phải giải quyết khối lượng kết quả ấy.

### 14.2. Thống kê và dữ liệu lệch phân bố

Các khóa nối không phải lúc nào phân bố đều. Ví dụ đa số khách chỉ có một đơn, nhưng một khách doanh nghiệp có **100.000 đơn**; JOIN theo khách đó tạo rất nhiều hàng.

DBMS dùng thống kê về số hàng, số giá trị phân biệt, tần suất giá trị phổ biến và các thông tin khác để **ước lượng số hàng khớp**. Dữ liệu lệch (*data skew*), điều kiện tương quan hoặc thống kê cũ có thể khiến ước lượng khác thực tế, dẫn đến chọn kế hoạch kém phù hợp.

### 14.3. Dùng EXPLAIN

```sql
EXPLAIN
SELECT c.full_name, o.order_id, i.sku
FROM training_join_counts.customers AS c
JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
```

Trong kế hoạch, hãy tìm các nút JOIN và xem `rows` ước lượng, loại JOIN, các bước lọc và quét. Không kết luận một truy vấn “đúng” chỉ vì `EXPLAIN` có kế hoạch tốt: kế hoạch có thể tối ưu **một câu SQL sai nghiệp vụ**.

`EXPLAIN (ANALYZE, BUFFERS)` đo số hàng thực tế khi chạy, nhưng **thực thi câu truy vấn**. Chỉ dùng trên môi trường và dữ liệu phù hợp; với các lệnh thay đổi dữ liệu, đặc biệt cần thận trọng vì `ANALYZE` thực sự chạy lệnh.

### 14.4. Chỉ mục trên khóa nối

Trong PostgreSQL, PK và `UNIQUE` thường có chỉ mục phục vụ kiểm tra tính duy nhất. FK trên **cột bên tham chiếu** không tự động tạo chỉ mục, nên với bảng lớn có thể cân nhắc:

```sql
CREATE INDEX idx_orders_customer_id
ON training_join_counts.orders(customer_id);

CREATE INDEX idx_order_items_order_id
ON training_join_counts.order_items(order_id);

-- order_tags đã có PK (order_id, tag_code);
-- chỉ mục PK có thể hỗ trợ truy vấn theo order_id.
```

Chỉ mục có chi phí lưu trữ và duy trì khi ghi. Hãy căn cứ vào bộ lọc, kích thước bảng và kế hoạch truy vấn; **chỉ mục không sửa được JOIN sai điều kiện**, không ngăn kết quả nhân hàng hợp lệ theo logic truy vấn.

### 14.5. LIMIT và DISTINCT không thay thế việc thiết kế đúng

`LIMIT 10` giới hạn hàng trả về nhưng không đảm bảo mọi phép tính/ghép bên dưới chỉ xử lý 10 cặp, đặc biệt khi có `GROUP BY`, `ORDER BY`, `COUNT(*)` hoặc `SUM`. `DISTINCT` loại trùng ở **các cột được chọn**, nhưng có thể vừa che lỗi vừa làm mất những sự kiện khác nhau có cùng giá trị hiển thị.

Sửa **điều kiện JOIN, grain của dữ liệu và phương pháp tổng hợp** mới là cách xử lý nguyên nhân.

## 15. Quy trình kiểm tra JOIN trước khi đưa vào báo cáo

Trước khi dùng truy vấn nhiều bảng cho số liệu quan trọng:

1. **Xác định grain của kết quả:** một hàng là khách, đơn, dòng hàng hay cặp dòng hàng–nhãn?
2. **Ghi rõ khóa chính/khóa ngoại và tính duy nhất** ở từng phía; xác định khóa ghép và phạm vi tenant/kỳ.
3. **Dự đoán số hàng khớp**: một hàng trái có thể khớp 0, 1 hay N hàng phải? Hai nhánh con có đang nhân với nhau không?
4. **Chọn loại JOIN** theo yêu cầu giữ hay loại hàng không khớp.
5. **Đặt bộ lọc đúng chỗ**, đặc biệt với LEFT JOIN: `ON` điều khiển khớp; `WHERE` lọc kết quả cuối.
6. **Tính tổng ở đúng grain**: nếu cộng tiền theo đơn, tổng hợp tiền từ `orders` hoặc chuẩn hóa dòng hàng trước khi kết hợp với bảng con khác.
7. **Dùng EXISTS/NOT EXISTS khi chỉ hỏi có/không**, tránh tạo nhiều cặp không cần thiết.
8. **Đối chiếu số hàng:** dùng `COUNT(*)`, `COUNT(khóa_không_NULL)`, `COUNT(DISTINCT khóa)` và kiểm tra vài khóa có số hàng khớp lớn.
9. **Kiểm tra những khóa bất thường**: một khách có nhiều đơn, đơn có nhiều dòng, nhiều nhãn, khóa trùng giữa tenant.
10. **Đánh giá hiệu năng bằng EXPLAIN** và dữ liệu đại diện; nhớ rằng kết quả đúng nghiệp vụ quan trọng hơn kế hoạch chạy nhanh cho câu SQL sai.

### 15.1. Truy vấn đo mức fan-out theo khóa

```sql
SELECT
    o.order_id,
    COUNT(*) AS item_rows
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY item_rows DESC, o.order_id;
```

Kết quả cho biết đơn 101 và 103 có **2 dòng hàng**, các đơn còn lại có **1 dòng**. Nếu muốn bao gồm cả đơn không có dòng hàng, dùng LEFT JOIN và `COUNT(i.item_id)`.

### 15.2. So sánh số hàng trước và sau JOIN

```sql
SELECT
    (SELECT COUNT(*) FROM training_join_counts.orders)
        AS order_rows,
    (SELECT COUNT(*) FROM training_join_counts.order_items)
        AS item_rows,
    (SELECT COUNT(*)
     FROM training_join_counts.orders AS o
     JOIN training_join_counts.order_items AS i
       ON i.order_id = o.order_id)
        AS joined_rows;
```

Kết quả theo dữ liệu mẫu: `order_rows = 5`, `item_rows = 7`, `joined_rows = 7`. Đây là một phép kiểm tra **có giải thích được** vì mọi item trỏ đến đúng một đơn qua FK và các đơn mẫu đều có item. Với một bộ lọc khác hoặc dữ liệu khác, không nên mặc định mọi JOIN sẽ có số hàng bằng bảng con.

## 16. Những nhầm lẫn thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “JOIN tự lấy một hàng phù hợp nhất.” | JOIN trả **mọi cặp** thỏa điều kiện; nếu có nhiều cặp thì có nhiều hàng. |
| “Một khách xuất hiện ba lần sau JOIN là bảng khách bị lưu trùng.” | Một khách có thể có ba đơn; grain kết quả là **khách–đơn**. |
| “INNER JOIN luôn không làm tăng số hàng.” | Có thể tăng khi khóa nối không duy nhất ở phía được ghép. |
| “LEFT JOIN có tối đa một hàng cho mỗi hàng trái.” | Một hàng trái có thể khớp nhiều hàng phải; chỉ khi không khớp mới được thêm một hàng NULL. |
| “COUNT(*) sau LEFT JOIN cho số bản ghi con.” | Hàng NULL bổ sung cũng được đếm; dùng `COUNT(khóa_con)` khi phù hợp. |
| “SUM(DISTINCT total_amount) là cách xử lý nhân tổng tiền.” | Hai đơn khác nhau có thể cùng tiền; DISTINCT theo **giá trị tiền** làm mất đơn hợp lệ. |
| “Đã dùng FK thì không thể có fan-out.” | FK cho phép nhiều hàng con tham chiếu cùng cha; nó bảo vệ tồn tại, không ép 1:1. |
| “JOIN hai bảng con đều 1:N sẽ chỉ cộng số hàng.” | Nhiều nhánh cùng cha có thể tạo **tích N × M** trong một nhóm. |
| “Điều kiện ở ON và WHERE luôn tương đương.” | Với outer join, vị trí điều kiện có thể làm mất các hàng không khớp. |
| “JOIN thiếu điều kiện chỉ là vấn đề tốc độ.” | Nó có thể ghép sai thực thể, nhân báo cáo và tạo dữ liệu giả. |
| “DISTINCT và LIMIT luôn sửa được sai số hàng.” | Chúng không thay thế điều kiện JOIN và grain đúng. |
| “Có chỉ mục là JOIN chắc chắn ít hàng hơn.” | Chỉ mục có thể giảm chi phí tìm hàng, **không đổi số cặp khớp theo SQL**. |

## 17. Bài tập vận dụng

Dùng dữ liệu bốn bảng ở phần 3 (hoặc chạy script ở phần 4).

### Bài 1. Dự đoán số hàng INNER và LEFT JOIN

Không chạy SQL, hãy tính:

1. `customers INNER JOIN orders` theo `customer_id` có bao nhiêu hàng?
2. `customers LEFT JOIN orders` theo `customer_id` có bao nhiêu hàng?
3. Khách nào xuất hiện nhiều nhất và vì sao?
4. `COUNT(*)` và `COUNT(o.order_id)` cho Dũng khác nhau thế nào?

### Bài 2. Nhận diện lỗi cộng tổng tiền

Giả sử chạy `orders JOIN order_items` rồi `SUM(orders.total_amount)`. Vì sao kết quả là **970** thay vì **590**? Nêu **hai cách tính đúng** theo hai nguồn dữ liệu khác nhau.

### Bài 3. Fan-out hai nhánh

Với đơn 101 có **2 item** và **2 tag**, JOIN cả hai bảng con tạo bao nhiêu hàng? Đơn 103 có tương tự không? Tổng số hàng của `orders LEFT JOIN order_items LEFT JOIN order_tags` là bao nhiêu? Đề xuất cách truy vấn để mỗi đơn chỉ xuất hiện một lần mà vẫn có cả **số item** và **số tag**.

### Bài 4. ON hay WHERE?

Cho hai câu SQL:

```sql
-- A
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
 AND o.total_amount >= 100;

-- B
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.total_amount >= 100;
```

Vì sao câu A vẫn hiển thị Chi và Dũng, còn câu B không? Mỗi câu cho bao nhiêu hàng?

### Bài 5. Chỉ cần biết có đơn

Viết một câu SQL trả **mỗi khách có ít nhất một đơn đúng một lần**, không cần các cột đơn và không dựa vào `SELECT DISTINCT` sau INNER JOIN. Giải thích vì sao cách đó không bị nhân theo số đơn.

### Bài 6. Nối thiếu khóa ghép

Một hệ thống nhiều tenant có hai đơn `(tenant_id=1, order_id=10)` và `(tenant_id=2, order_id=10)`. Nếu mỗi đơn có hai dòng hàng và JOIN chỉ theo `order_id`, một hàng đơn có thể khớp bao nhiêu dòng hàng? Viết điều kiện JOIN đúng.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** INNER JOIN trả **5 hàng** (An 3, Bình 1, Chi 1, Dũng 0). LEFT JOIN trả **6 hàng** do bổ sung hàng Dũng với `o.order_id NULL`. An xuất hiện nhiều nhất vì có ba đơn. Với Dũng, `COUNT(*)=1` trên nhóm LEFT JOIN nhưng `COUNT(o.order_id)=0`.

**Bài 2.** Đơn 101 có hai item nên giá trị 200 bị cộng hai lần; đơn 103 có hai item nên 180 bị cộng hai lần. Tổng sai `200×2 + 100 + 180×2 + 60 + 50 = 970`. Cách đúng: (i) `SELECT SUM(total_amount) FROM training_join_counts.orders`; (ii) `SELECT SUM(quantity * unit_price) FROM training_join_counts.order_items`. Cả hai bằng **590** trong ví dụ. Với dữ liệu thực, các khoản giảm giá, thuế, phí có thể khiến hai định nghĩa tổng tiền khác nhau; cần xác nhận chính sách nghiệp vụ.

**Bài 3.** Đơn 101 tạo `2 × 2 = 4` hàng; đơn 103 cũng 4. Đơn 102 có 1 item và 1 tag nên cho 1; đơn 104/105 có 1 item và không có tag nên mỗi đơn được một hàng với tag NULL. Tổng là `4+1+4+1+1=11`. Để trả một hàng/đơn, tổng hợp `order_items` và `order_tags` **riêng theo order_id**, sau đó LEFT JOIN hai bảng đã tổng hợp về `orders`.

**Bài 4.** A có **5 hàng**: An 2, Bình 1, Chi 1 (NULL), Dũng 1 (NULL). Điều kiện trong `ON` giới hạn đơn đủ ngưỡng nhưng vẫn giữ mọi khách. B chỉ có **3 hàng**: An 2, Bình 1; `WHERE o.total_amount >= 100` loại hàng NULL của Chi/Dũng sau JOIN.

**Bài 5.** Dùng `EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

`EXISTS` chỉ kiểm tra có ít nhất một đơn; nó không thêm một hàng khách cho mỗi đơn khớp. Kết quả An, Bình, Chi.

**Bài 6.** Với `order_id=10` ở cả hai tenant, mỗi hàng đơn có thể khớp **4 dòng hàng** (2 của tenant 1 và 2 của tenant 2) nếu JOIN chỉ theo `order_id`. Đúng phải nối theo **cả hai cột**:

```sql
ON i.tenant_id = o.tenant_id
AND i.order_id = o.order_id
```

Đây là một mảnh điều kiện trong câu SQL dùng schema có `tenant_id`, không phải lệnh độc lập.

</details>

## 18. Tổng kết

- Một hàng từ phía trái có thể khớp **0, 1 hoặc nhiều** hàng phía phải. Với `INNER JOIN`, mỗi cặp khớp tạo **một hàng kết quả**.
- Với equijoin theo khóa `k`, mỗi nhóm khóa tạo `f_R(k) × f_S(k)` cặp; nhiều–nhiều có thể gây tăng số hàng mạnh.
- `LEFT JOIN` giữ những hàng trái không khớp bằng một hàng có các cột phải NULL; vì vậy `COUNT(*)` và `COUNT(khóa_phải)` có thể khác nhau.
- **Fan-out** xảy ra khi JOIN làm thay đổi grain hoặc nhân hai nhánh con 1:N; cộng đại lượng ở sai grain sẽ **nhân sai tổng tiền**.
- Khi chỉ cần biết có/không có bản ghi liên quan, `EXISTS`/`NOT EXISTS` thường phù hợp hơn việc tạo mọi cặp khớp. Khi cần nhiều chỉ tiêu từ nhiều bảng con, hãy cân nhắc **tổng hợp từng nguồn trước khi JOIN**.
- Điều kiện `ON` và `WHERE` có thể cho kết quả khác nhau với OUTER JOIN; khóa ghép phải được JOIN **đầy đủ** để tránh nối nhầm.
- PK/FK/UNIQUE, chỉ mục, `EXPLAIN` và thống kê hỗ trợ tính đúng và hiệu năng, nhưng không thay thế việc xác định **một hàng kết quả đại diện cho điều gì**.

Trước mỗi truy vấn JOIN, hãy trả lời: **“Với một hàng ở phía này, có thể có bao nhiêu hàng phía kia khớp?”**. Trả lời chính xác câu hỏi ấy giúp dự đoán số hàng, tránh trùng phép đếm, bảo vệ các báo cáo tài chính và xây dựng SQL dễ kiểm soát khi dữ liệu tăng trưởng.
