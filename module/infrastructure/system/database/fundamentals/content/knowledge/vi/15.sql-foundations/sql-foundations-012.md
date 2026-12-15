# Thứ tự xử lý logic và thứ tự viết các mệnh đề

Khi mới học SQL, người học thường thấy câu truy vấn bắt đầu bằng `SELECT`, rồi tới `FROM`, `WHERE`, `GROUP BY` và `ORDER BY`. Từ đó rất dễ suy nghĩ rằng cơ sở dữ liệu sẽ thực hiện các bước **theo đúng thứ tự chúng được viết từ trên xuống dưới**.

Nhưng hãy xét câu hỏi: **“Lấy hai đơn hàng đã thanh toán có tổng tiền cao nhất, kèm tên khách hàng; chỉ xét những đơn có tổng ít nhất 150.000 đồng.”**

Một câu SQL cho yêu cầu này có thể là:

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
WHERE o.status = 'paid'
GROUP BY o.order_id, c.customer_name
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

Tại sao `SUM(...)` trong `SELECT` lại có thể tính được, dù việc **tạo nhóm** chỉ xuất hiện ở `GROUP BY` viết phía dưới? Tại sao không thể đặt `SUM(...) >= 150000` vào `WHERE`? Và tại sao alias `total_vnd` dùng được trong `ORDER BY` nhưng thường không dùng được trong `WHERE`?

Để trả lời, cần phân biệt **ba thứ tự**:

1. **Thứ tự viết cú pháp (syntactic order):** vị trí các mệnh đề trong một câu SQL hợp lệ.
2. **Thứ tự xử lý logic (logical query processing):** mô hình giải thích *ngữ nghĩa* của kết quả, chẳng hạn lọc hàng trước khi nhóm.
3. **Thứ tự thực thi vật lý (physical execution order):** kế hoạch thật mà bộ tối ưu của hệ quản trị cơ sở dữ liệu chọn khi chạy câu SQL.

Đây là một bài học trong chương **Nền tảng SQL** của **DATABASE_FUNDAMENTALS**. Nội dung gắn SQL với mô hình quan hệ, khóa và ràng buộc toàn vẹn, chuẩn hóa, truy cập đồng thời, chỉ mục và nguyên tắc truy vấn/vận hành kho dữ liệu. Các ví dụ được thiết kế cho **PostgreSQL**; phần thứ tự logic là một mô hình nhập môn có tính khái quát, còn quy tắc alias, phân trang và tính năng nâng cao có thể khác giữa DBMS.

## 1. Vì sao phải phân biệt ba thứ tự?

SQL là ngôn ngữ truy vấn có tính **khai báo**: người viết mô tả dữ liệu cần nhận, DBMS quyết định phần lớn cách thực thi. Hai câu SQL có cách trình bày khác nhau vẫn có thể trả cùng kết quả; cùng một câu SQL cũng có thể được thực thi bằng các kế hoạch vật lý khác nhau khi số hàng, chỉ mục hoặc thống kê thay đổi.

### 1.1. Thứ tự viết

Trong một truy vấn `SELECT` đơn giản, các mệnh đề thường được viết theo cấu trúc:

```sql
SELECT [DISTINCT] <cột_hoặc_biểu_thức>
FROM <nguồn>
    [JOIN <nguồn_khác> ON <điều_kiện_nối>]
[WHERE <điều_kiện_hàng>]
[GROUP BY <khóa_nhóm>]
[HAVING <điều_kiện_nhóm>]
[ORDER BY <khóa_sắp_xếp>]
[LIMIT <số_hàng> OFFSET <số_hàng_bỏ_qua>];
```

Đoạn trên là **sơ đồ cú pháp**, không phải SQL chạy trực tiếp. Dấu `[ ]` biểu thị thành phần tùy chọn; những từ giữa `< >` là chỗ điền nội dung. Các biến thể `WITH`, hàm cửa sổ, `UNION`/`INTERSECT`/`EXCEPT` và `FETCH` sẽ được trình bày riêng.

Không thể tự do đổi thành `WHERE ... FROM ... SELECT ...` mà vẫn coi đó là câu SQL chuẩn. **Thứ tự viết do cú pháp SQL quy định.**

### 1.2. Thứ tự xử lý logic

Để hiểu **ý nghĩa** của câu hỏi, mô hình nhập môn thường tưởng tượng:

```text
FROM / JOIN / ON
    ↓
WHERE
    ↓
GROUP BY và các phép tổng hợp
    ↓
HAVING
    ↓
SELECT (tạo các biểu thức đầu ra)
    ↓
DISTINCT (nếu có)
    ↓
ORDER BY
    ↓
LIMIT / OFFSET
```

Phần lớn lỗi SQL khi mới học xuất phát từ nhầm **điều kiện chọn hàng** với **điều kiện chọn nhóm**, hoặc nhầm **tập kết quả** với **thứ tự hàng**.

### 1.3. Thứ tự thực thi vật lý

Bộ tối ưu PostgreSQL có thể:

- Dùng chỉ mục để tìm những đơn `paid` thay vì quét mọi đơn.
- Đẩy những điều kiện lọc an toàn xuống các bước truy cập sớm.
- Chọn hash join, nested-loop join hoặc merge join tùy kế hoạch.
- Thay đổi thứ tự ghép các bảng khi phép biến đổi bảo toàn ngữ nghĩa.
- Chọn hash aggregate hoặc sort aggregate.
- Kết hợp sắp xếp với cách lấy `LIMIT` hiệu quả.

Vì vậy **mô hình xử lý logic không phải lời cam kết rằng DBMS vật lý đọc đúng từ bước FROM đến bước LIMIT**. Nó là công cụ để giải thích vì sao câu truy vấn đúng hay sai về ngữ nghĩa. Bộ tối ưu được phép đổi thuật toán và trình tự vật lý **trong phạm vi bảo toàn kết quả và các quy tắc ngôn ngữ**.

### Ba thứ tự đặt cạnh nhau

| Khía cạnh | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Cú pháp** | “Tôi phải viết mệnh đề ở đâu?” | Viết `SELECT` trước `FROM` |
| **Logic** | “Điều kiện tác động lên hàng hay nhóm?” | `WHERE` lọc hàng trước `GROUP BY`; `HAVING` lọc nhóm |
| **Vật lý** | “DBMS dùng thuật toán và chỉ mục nào?” | Quét chỉ mục, hash join, sort, aggregate |

Mỗi loại giải quyết một vấn đề riêng; học đúng cần giữ chúng tách bạch.

## 2. Bản đồ thứ tự viết và thứ tự xử lý

Bảng sau dùng cho một truy vấn `SELECT` cơ bản, chưa xét hết tính năng SQL nâng cao:

| Mệnh đề | Vị trí khi **viết** | Vai trò trong **xử lý logic** |
| --- | ---: | --- |
| `SELECT` | 1 | Tạo biểu thức/cột của kết quả sau khi hàng đã được lọc và (nếu có) nhóm |
| `FROM`, `JOIN ... ON` | 2 | Xác định các hàng nguồn, quan hệ nối; là phần đầu trong mô hình logic |
| `WHERE` | 3 | Lọc những hàng không đạt điều kiện |
| `GROUP BY` | 4 | Gom các hàng thành nhóm |
| `HAVING` | 5 | Lọc nhóm sau khi xét điều kiện tổng hợp |
| `ORDER BY` | 6 | Xác định thứ tự của kết quả cần trả |
| `LIMIT`/`OFFSET` | 7 | Chỉ lấy một phần những hàng đã được xác định thứ tự |

Nếu có `DISTINCT`, nó được viết gần `SELECT` nhưng có ý nghĩa **loại trùng hàng kết quả**. Nếu có **hàm cửa sổ**, việc tính window function được hiểu sau lọc/nhóm/`HAVING` nhưng trước bước chọn kết quả cuối cùng và loại trùng trong cách giải thích thường dùng. Chi tiết sẽ có ở mục 12.

Sơ đồ tổng quan:

```mermaid
flowchart TD
    A["FROM / JOIN / ON<br/>Xác định hàng nguồn"] --> B["WHERE<br/>Lọc từng hàng"]
    B --> C["GROUP BY<br/>Tạo nhóm và tổng hợp"]
    C --> D["HAVING<br/>Lọc nhóm"]
    D --> W["Window functions (nếu có)<br/>Tính theo partition và thứ tự cửa sổ"]
    W --> E["SELECT<br/>Tạo danh sách cột đầu ra"]
    E --> F["DISTINCT (nếu có)<br/>Loại hàng kết quả trùng"]
    F --> G["ORDER BY<br/>Sắp theo yêu cầu"]
    G --> H["OFFSET / LIMIT / FETCH<br/>Chọn phần kết quả"]
```

**Giới hạn của sơ đồ:** nó là thứ tự khái niệm để học `SELECT` thông thường, không là một mô hình hình thức đầy đủ cho mọi biểu thức, toán tử tập hợp, CTE, tập hợp nhóm nâng cao, phép nối ngoài hoặc biểu thức có tác dụng phụ. PostgreSQL cũng có các quy tắc đánh giá biểu thức đặc thù và cơ chế tối ưu có thể làm trình tự vật lý khác. Không dùng sơ đồ này để suy rằng một biểu thức “chắc chắn chỉ được tính sau” một bước vật lý nào đó.

## 3. Dữ liệu mẫu để quan sát từng giai đoạn

Để tránh trả lời chung chung, ta tạo **bốn khách hàng, bảy đơn hàng và bảy dòng hàng**. Có hai đơn cùng tổng 250.000 đồng; có một đơn chưa có dòng hàng; có một khách chưa từng đặt đơn. Nhờ vậy có thể quan sát rõ `JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY` và `LIMIT`.

Ví dụ sử dụng PostgreSQL trên một schema thực hành chưa có các bảng cùng tên.

### 3.1. Tạo ba bảng

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    city          TEXT NOT NULL
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('draft', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Vai trò của các khóa và ràng buộc:**

- `customers.customer_id` và `orders.order_id` định danh hàng tương ứng.
- `orders.customer_id` là khóa ngoại tới khách hàng.
- `order_items` có khóa chính ghép `(order_id, line_no)`, tức mỗi đơn không có hai dòng cùng số thứ tự.
- `NOT NULL` và `CHECK` bảo vệ những trường bắt buộc/miền giá trị.
- `NUMERIC` được dùng cho tiền thập phân trong ví dụ; nghiệp vụ thật cần quy tắc thuế, giảm giá, làm tròn và tiền tệ.

Chúng ta cố ý **không** tạo cột `total_vnd` trong `orders`. Tổng tiền là giá trị **dẫn xuất từ các dòng hàng** và sẽ được tính bằng SQL.

### 3.2. Dữ liệu khách hàng

```sql
INSERT INTO customers (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'Đà Nẵng'),
    (3, 'Chi',  'Hà Nội'),
    (4, 'Dũng', 'Huế');
```

### 3.3. Dữ liệu đơn hàng

```sql
INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (101, 1, DATE '2026-10-01', 'paid'),
    (102, 1, DATE '2026-10-02', 'draft'),
    (103, 2, DATE '2026-10-03', 'paid'),
    (104, 2, DATE '2026-10-04', 'cancelled'),
    (105, 3, DATE '2026-10-05', 'paid'),
    (106, 3, DATE '2026-10-06', 'draft'),
    (107, 2, DATE '2026-10-07', 'paid');
```

Học viên trong các ví dụ trước có thể được thay bằng khách hàng; nguyên lý về mô hình quan hệ và SQL không đổi. Ở đây, **Dũng chưa có đơn**, và **đơn 106 là đơn nháp chưa có dòng hàng**.

### 3.4. Dữ liệu dòng hàng

```sql
INSERT INTO order_items (
    order_id, line_no, quantity, unit_price_vnd
) VALUES
    (101, 1, 2, 100000.00),
    (101, 2, 1,  50000.00),
    (102, 1, 1,  20000.00),
    (103, 1, 2,  80000.00),
    (104, 1, 1, 150000.00),
    (105, 1, 1, 100000.00),
    (107, 1, 1, 250000.00);
```

Bảng kết quả tính tay:

| `order_id` | Khách | Trạng thái | Số dòng | Tổng theo dòng (VND) |
| ---: | --- | --- | ---: | ---: |
| 101 | An | paid | 2 | 250.000 |
| 102 | An | draft | 1 | 20.000 |
| 103 | Bình | paid | 1 | 160.000 |
| 104 | Bình | cancelled | 1 | 150.000 |
| 105 | Chi | paid | 1 | 100.000 |
| 106 | Chi | draft | 0 | 0 nếu quy ước tổng rỗng bằng 0 |
| 107 | Bình | paid | 1 | 250.000 |

Kiểm tra vài con số nền:

- Số khách: **4**; số đơn: **7**; số dòng hàng: **7**.
- Số đơn `paid`: **4** (101, 103, 105, 107).
- Tổng các đơn `paid`: **760.000 VND**.
- Hai đơn có tổng tiền bằng nhau cao nhất: **101** và **107**, mỗi đơn **250.000 VND**.
- Đơn 106 vẫn có hàng trong `orders` nhưng không có hàng tương ứng trong `order_items`.

Tất cả ví dụ phía sau đều dựa trên dữ liệu này nếu không nói rõ là thao tác trong transaction được hoàn tác.

## 4. Ví dụ trung tâm: theo dõi từng bước logic

Yêu cầu: **“Lấy hai đơn paid có tổng ít nhất 150.000 đồng, xếp tổng giảm dần rồi mã đơn tăng dần; kèm tên khách.”**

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
WHERE o.status = 'paid'
GROUP BY o.order_id, c.customer_name
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

### 4.1. Giai đoạn 1 — `FROM` và `JOIN ... ON`

Trước hết, mô hình logic xác định những hàng được kết hợp từ ba bảng qua các điều kiện nối:

```sql
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
```

Sau hai `INNER JOIN`, đơn 106 **không có dòng hàng** nên không còn trong tập ghép. Đơn 101 có **hai dòng hàng** nên xuất hiện **hai hàng** trong kết quả nối.

Để tự quan sát bước này:

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.status,
    oi.line_no,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
ORDER BY o.order_id, oi.line_no;
```

Kết quả, **7 hàng**:

| Đơn | Khách | Trạng thái | Dòng | Thành tiền |
| ---: | --- | --- | ---: | ---: |
| 101 | An | paid | 1 | 200.000 |
| 101 | An | paid | 2 | 50.000 |
| 102 | An | draft | 1 | 20.000 |
| 103 | Bình | paid | 1 | 160.000 |
| 104 | Bình | cancelled | 1 | 150.000 |
| 105 | Chi | paid | 1 | 100.000 |
| 107 | Bình | paid | 1 | 250.000 |

**Quan trọng:** `JOIN` có thể làm **số hàng tăng** so với số đơn do quan hệ một–nhiều. Nếu không xác định rõ “một hàng sau JOIN đại diện cho gì”, người học rất dễ tính sai số đếm hay tổng tiền.

### 4.2. Giai đoạn 2 — `WHERE` lọc từng hàng

Sau khi hình thành các hàng nguồn, điều kiện:

```sql
WHERE o.status = 'paid'
```

chỉ giữ hàng thuộc đơn 101, 103, 105, 107. Vì đơn 101 có hai dòng, số hàng từ JOIN còn lại là **5**, không phải 4.

| Đơn | Dòng | Thành tiền |
| ---: | ---: | ---: |
| 101 | 1 | 200.000 |
| 101 | 2 | 50.000 |
| 103 | 1 | 160.000 |
| 105 | 1 | 100.000 |
| 107 | 1 | 250.000 |

Tại thời điểm giải thích `WHERE`, **chưa tạo các nhóm tổng tiền theo đơn**. Vì vậy `WHERE SUM(...) >= 150000` không phải cách viết đúng của yêu cầu chọn nhóm có tổng lớn.

### 4.3. Giai đoạn 3 — `GROUP BY` gom hàng theo đơn

```sql
GROUP BY o.order_id, c.customer_name
```

Tập 5 hàng được chia thành **4 nhóm**:

- Nhóm (101, An): hai dòng, tổng 250.000.
- Nhóm (103, Bình): một dòng, tổng 160.000.
- Nhóm (105, Chi): một dòng, tổng 100.000.
- Nhóm (107, Bình): một dòng, tổng 250.000.

Các hàm tổng hợp như `SUM` được hiểu trên **các hàng thuộc mỗi nhóm**. Cú pháp của `SELECT` vẫn nằm ở đầu câu truy vấn, nhưng ngữ nghĩa kết quả phụ thuộc vào cách nhóm được xác định sau `FROM` và `WHERE`.

### 4.4. Giai đoạn 4 — `HAVING` lọc nhóm

```sql
HAVING SUM(oi.quantity * oi.unit_price_vnd) >= 150000
```

Chỉ giữ ba nhóm:

| Đơn | Khách | Tổng |
| ---: | --- | ---: |
| 101 | An | 250.000 |
| 103 | Bình | 160.000 |
| 107 | Bình | 250.000 |

Nhóm đơn 105 bị loại vì tổng chỉ 100.000.

**Điểm khác `WHERE`:** `WHERE` xét điều kiện của từng hàng **đầu vào cho phép nhóm**; `HAVING` xét điều kiện **sau khi hình thành nhóm**.

### 4.5. Giai đoạn 5 — `SELECT` tạo cột đầu ra

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
```

Kết quả logic ở giai đoạn này có ba cột: mã đơn, tên khách và tổng tiền. `total_vnd` là **alias của biểu thức kết quả**, không phải một cột được tạo tự động trong bảng `orders`.

### 4.6. Giai đoạn 6 — `ORDER BY` sắp xếp

```sql
ORDER BY total_vnd DESC, o.order_id ASC
```

Hai đơn 101 và 107 cùng tổng 250.000 nên cần tiêu chí thứ hai `order_id ASC` để sắp ổn định: **101 trước 107**. Đơn 103 với tổng 160.000 đứng sau.

### 4.7. Giai đoạn 7 — `LIMIT` chọn số hàng

```sql
LIMIT 2
```

Lúc này chỉ lấy hai hàng đầu trong thứ tự đã định. Kết quả cuối:

| `order_id` | `customer_name` | `total_vnd` |
| ---: | --- | ---: |
| 101 | An | 250.000 |
| 107 | Bình | 250.000 |

Nếu đặt `LIMIT 2` trong truy vấn con **trước khi tính tổng**, đó sẽ là một câu hỏi khác và có thể trả sai kết quả. SQL không “lấy hai dòng hàng bất kỳ rồi mới cộng” khi `LIMIT` được đặt ở ngoài cùng như trên.

### 4.8. Tóm tắt số hàng qua các giai đoạn

| Bước logic | Đơn vị hàng ở bước đó | Số hàng/nhóm |
| --- | --- | ---: |
| `FROM` + hai `INNER JOIN` | Một dòng hàng đã nối với đơn và khách | 7 |
| `WHERE status='paid'` | Một dòng của đơn đã thanh toán | 5 |
| `GROUP BY order_id, customer_name` | Một nhóm cho mỗi đơn | 4 nhóm |
| `HAVING SUM(...) >= 150000` | Một nhóm đạt ngưỡng | 3 nhóm |
| `SELECT` | Một hàng kết quả cho mỗi nhóm còn lại | 3 |
| `ORDER BY` | Vẫn 3 hàng, có thứ tự xác định | 3 |
| `LIMIT 2` | Hai hàng đầu | **2** |

Bảng này mô tả **ngữ nghĩa**. Nó không khẳng định PostgreSQL thực sự tạo và ghi toàn bộ các bảng trung gian xuống đĩa ở từng bước.

## 5. `JOIN ... ON` và `WHERE`: sai một vị trí có thể mất hàng

Với **`INNER JOIN`** đơn giản, nhiều điều kiện có thể được chuyển giữa `ON` và `WHERE` mà vẫn cho cùng tập hàng trong những trường hợp thích hợp. Nhưng với **`OUTER JOIN`**, không được suy luận như vậy một cách máy móc.

Yêu cầu: **“Liệt kê mọi khách, kể cả khách không có đơn paid, cùng các đơn paid nếu có.”**

### 5.1. Đúng: đặt điều kiện ở `ON` khi cần giữ hàng trái

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | customer_name | order_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 2 | Bình | 103 |
| 2 | Bình | 107 |
| 3 | Chi | 105 |
| 4 | Dũng | `NULL` |

Lý do:

1. `LEFT JOIN` lấy mỗi khách làm phía trái cần giữ.
2. Điều kiện `ON` quyết định **đơn paid nào phù hợp**.
3. Nếu một khách không có đơn paid, `LEFT JOIN` vẫn tạo một hàng kết quả với các cột phía đơn là SQL `NULL`.

### 5.2. Khác nghĩa: đặt cùng điều kiện ở `WHERE`

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
```

Kết quả **không còn Dũng**. Vì với hàng nối rỗng, `o.status` là `NULL`; phép so sánh `NULL = 'paid'` cho `UNKNOWN`, nên `WHERE` loại hàng.

Đây không phải chuyện DBMS “chạy sai thứ tự”, mà là **đúng ngữ nghĩa**: `ON` mô tả điều kiện khớp khi nối; `WHERE` áp dụng phép lọc sau kết quả nối ngoài theo mô hình logic.

### 5.3. Một bẫy tinh vi hơn: có đơn nhưng không có đơn paid

Khách chỉ có đơn `draft` cũng phải xuất hiện trong câu hỏi “mọi khách, kèm đơn paid nếu có”. Điều kiện `status='paid'` ở `ON` vẫn bảo vệ điều đó.

Nếu thay `WHERE` bằng:

```sql
-- Không tương đương với cách lọc ở ON trong mọi tình huống:
-- WHERE o.status = 'paid' OR o.order_id IS NULL
```

một khách **có đơn draft nhưng không có đơn paid** có thể bị loại: `LEFT JOIN` đã tìm được hàng draft, nên không tạo hàng null-extended; sau đó `WHERE` loại draft. Đừng cố sửa outer join bằng `OR ... IS NULL` nếu chưa phân tích toàn bộ trường hợp.

## 6. `WHERE` và `HAVING`: lọc hàng hay lọc nhóm?

Ta xét hai yêu cầu có vẻ giống nhau:

- **A:** “Mỗi khách có bao nhiêu đơn `paid`?”
- **B:** “Chỉ những khách có ít nhất hai đơn `paid`.”

A cần lọc **những đơn đầu vào** rồi đếm; B cần **lọc nhóm sau khi đếm**.

### 6.1. Lọc các hàng đầu vào bằng `WHERE`

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_count
FROM orders AS o
WHERE o.status = 'paid'
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Kết quả:

| customer_id | paid_count |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 1 |

Dũng không xuất hiện vì không có hàng `orders` để tạo nhóm. Để vẫn hiển thị Dũng với 0, cần chọn bảng `customers` làm phía trái và dùng `LEFT JOIN` có điều kiện như mục 5.

### 6.2. Lọc các nhóm bằng `HAVING`

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_count
FROM orders AS o
WHERE o.status = 'paid'
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

Kết quả chỉ có **Bình (customer_id=2, paid_count=2)**.

Không nên viết:

```sql
-- Sai với PostgreSQL: aggregate không hợp lệ trong WHERE cùng mức truy vấn.
-- SELECT customer_id
-- FROM orders
-- WHERE COUNT(*) >= 2
-- GROUP BY customer_id;
```

`COUNT(*)` mô tả tính chất **của nhóm**, trong khi `WHERE` lọc **những hàng trước nhóm**.

### 6.3. Hai câu hỏi tạo hai kết quả khác nhau

Câu thứ nhất: **“Khách nào có từ hai đơn trở lên, rồi trong kết quả chỉ muốn xem những đơn paid?”** Nếu dùng `HAVING COUNT(*) >= 2` trên tất cả trạng thái trước khi xét `paid` ở một tầng ngoài, điều kiện là tổng số đơn.

Câu thứ hai: **“Khách nào có từ hai đơn paid trở lên?”** Cần lọc trạng thái trước, rồi mới đếm.

Với dữ liệu mẫu:

- An có **2 đơn tổng**, nhưng chỉ **1 đơn paid**.
- Bình có **3 đơn tổng**, trong đó **2 đơn paid**.
- Chi có **2 đơn tổng**, nhưng chỉ **1 đơn paid**.

Nếu mục tiêu là khách có **ít nhất hai đơn paid**, chỉ **Bình** thỏa. Nếu mục tiêu là khách có ít nhất hai đơn **bất kỳ trạng thái**, cả An, Bình và Chi thỏa. Khác nhau xuất phát từ **phạm vi hàng được nhóm**.

### 6.4. `FILTER` trên phép tổng hợp trong PostgreSQL

Một cách khác để **giữ tất cả khách** và đếm riêng theo trạng thái là dùng aggregate `FILTER`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS all_orders,
    COUNT(o.order_id) FILTER (WHERE o.status = 'paid')
        AS paid_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Kết quả:

| Khách | all_orders | paid_orders |
| --- | ---: | ---: |
| An | 2 | 1 |
| Bình | 3 | 2 |
| Chi | 2 | 1 |
| Dũng | 0 | 0 |

`FILTER (WHERE ...)` ở đây **chọn các hàng đóng góp vào riêng phép tổng hợp đó**, không đồng nghĩa với `WHERE` của toàn bộ câu truy vấn. Đây là một cách thể hiện rõ hai số đếm với hai tập đầu vào khác nhau. Hỗ trợ và cú pháp aggregate `FILTER` cần kiểm tra theo DBMS.

## 7. `GROUP BY` thay đổi “một hàng kết quả” có nghĩa gì

Trước `GROUP BY` trong ví dụ đơn hàng, mỗi hàng sau nối có thể đại diện cho **một dòng của đơn**. Sau `GROUP BY order_id`, mỗi hàng kết quả đại diện cho **một đơn**.

Ta gọi đơn vị chi tiết đó là **grain**.

### 7.1. Một hàng cho mỗi đơn

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

Có **6 hàng** kết quả (101, 102, 103, 104, 105, 107), vì đơn 106 không có dòng.

### 7.2. Một hàng cho mỗi khách

```sql
SELECT
    o.customer_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS all_statuses_total_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Vì chưa lọc trạng thái, kết quả cộng cả đơn `draft` và `cancelled`:

| Khách | Tổng giá trị dòng theo mọi trạng thái |
| --- | ---: |
| An | 270.000 |
| Bình | 560.000 |
| Chi | 100.000 |

Dũng không xuất hiện vì không có đơn. Đây **không phải tổng doanh thu đã thanh toán**; tổng trả lời đúng câu hỏi “tổng tất cả các dòng đang có trong dữ liệu mẫu”.

### 7.3. Một hàng cho mỗi khách, có cả khách không mua

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS all_statuses_total_vnd
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Kết quả thêm **Dũng = 0**. `COALESCE` thể hiện quy ước tổng của khách chưa có dòng hàng là 0, không làm thay đổi dữ liệu nguồn.

### 7.4. Vì sao không chọn một cột bất kỳ của nhóm?

Ví dụ sai về mặt mục tiêu:

```sql
-- PostgreSQL sẽ từ chối vì order_id không được nhóm hoặc tổng hợp
-- trong trường hợp này.
-- SELECT customer_id, order_id, COUNT(*)
-- FROM orders
-- GROUP BY customer_id;
```

Một khách có nhiều đơn, nên không có **một** `order_id` duy nhất đại diện cho nhóm khách. Nếu muốn danh sách mã đơn theo từng khách, phải xác định **phép tổng hợp danh sách** phù hợp, ví dụ `array_agg` trên PostgreSQL, hoặc đổi đơn vị hàng thành từng đơn.

Một số DBMS hỗ trợ các quy tắc suy ra phụ thuộc hàm hay xử lý cột không nhóm theo cách khác. Người mới học nên ưu tiên **liệt kê cột nhóm rõ ràng** và tính tổng các biểu thức thực sự cần tổng hợp.

### 7.5. Không nhầm `GROUP BY` với `DISTINCT`

`GROUP BY city` có thể trả mỗi thành phố một hàng, giống kết quả `SELECT DISTINCT city` khi chỉ lấy tên thành phố. Nhưng `GROUP BY` còn cho phép **tổng hợp theo nhóm**, còn `DISTINCT` chỉ **loại trùng hàng đầu ra** trong ngữ nghĩa `SELECT` thông thường.

```sql
-- Mỗi thành phố một hàng, không tính tổng hợp.
SELECT DISTINCT city
FROM customers
ORDER BY city;

-- Mỗi thành phố một hàng, kèm số khách.
SELECT city, COUNT(*) AS customer_count
FROM customers
GROUP BY city
ORDER BY customer_count DESC, city;
```

Hà Nội có 2 khách; Đà Nẵng và Huế mỗi nơi có 1.

## 8. `SELECT` nằm đầu câu nhưng alias không có sẵn ở mọi mệnh đề

Đây là điểm dễ gây bối rối nhất trong bài học này.

```sql
SELECT
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
WHERE line_total_vnd >= 100000;
```

Trong PostgreSQL, truy vấn trên **không hợp lệ**: `line_total_vnd` là **alias được khai báo ở danh sách `SELECT` cùng mức truy vấn**, không phải tên cột nguồn có sẵn cho `WHERE`.

### 8.1. Cách 1 — Lặp biểu thức ở `WHERE`

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
WHERE quantity * unit_price_vnd >= 100000
ORDER BY order_id, line_no;
```

Kết quả:

| Đơn | Dòng | Thành tiền |
| ---: | ---: | ---: |
| 101 | 1 | 200.000 |
| 103 | 1 | 160.000 |
| 104 | 1 | 150.000 |
| 105 | 1 | 100.000 |
| 107 | 1 | 250.000 |

Dòng 101-2 (50.000) và 102-1 (20.000) bị loại.

### 8.2. Cách 2 — Đặt phép tính trong truy vấn con

```sql
SELECT order_id, line_no, line_total_vnd
FROM (
    SELECT
        order_id,
        line_no,
        quantity * unit_price_vnd AS line_total_vnd
    FROM order_items
) AS lines_with_totals
WHERE line_total_vnd >= 100000
ORDER BY order_id, line_no;
```

Ở **truy vấn ngoài**, `line_total_vnd` là **cột đầu ra của nguồn `lines_with_totals`** và có thể được tham chiếu trong `WHERE`. Điều này minh họa rõ ý nghĩa **phạm vi tên (name resolution/scope)**, không chỉ là một mẹo “chạy sau thì thấy alias”.

### 8.3. Cách 3 — Dùng CTE để đặt tên kết quả logic

```sql
WITH lines_with_totals AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price_vnd AS line_total_vnd
    FROM order_items
)
SELECT *
FROM lines_with_totals
WHERE line_total_vnd >= 100000
ORDER BY order_id, line_no;
```

CTE giúp đặt tên một phép tính có nghĩa và có thể đọc lại trong các phần SQL khác của câu lệnh. **CTE không mặc nhiên buộc PostgreSQL phải tạo một bảng vật lý trên đĩa**; bộ tối ưu có thể inline/materialize tùy biểu thức và phiên bản.

### 8.4. `ORDER BY` dùng alias được

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total_vnd
FROM order_items
ORDER BY line_total_vnd DESC, order_id ASC, line_no ASC;
```

PostgreSQL cho phép tham chiếu **tên cột đầu ra** trong `ORDER BY`. Đây là quy tắc cú pháp/phạm vi tên của SQL; không nên dùng nó để suy rằng PostgreSQL thực sự thực thi một bước vật lý `SELECT` hoàn chỉnh rồi mới tính mọi `ORDER BY`.

### 8.5. `GROUP BY` và `HAVING` có quy tắc riêng

Trên PostgreSQL, `GROUP BY` **có thể** dùng tên cột đầu ra trong một số trường hợp:

```sql
SELECT city AS residence_city, COUNT(*) AS customer_count
FROM customers
GROUP BY residence_city
ORDER BY residence_city;
```

Nhưng không nên suy ra `HAVING` cũng nhận alias `customer_count` từ `SELECT` cùng mức:

```sql
-- Không hợp lệ trên PostgreSQL:
-- SELECT city, COUNT(*) AS customer_count
-- FROM customers
-- GROUP BY city
-- HAVING customer_count >= 2;
```

Viết đúng:

```sql
SELECT city, COUNT(*) AS customer_count
FROM customers
GROUP BY city
HAVING COUNT(*) >= 2
ORDER BY city;
```

Kết quả: **Hà Nội, 2 khách**.

**Lưu ý khác biệt DBMS:** một số hệ cho phép alias trong những vị trí khác PostgreSQL. Không xem quy tắc alias là giống nhau tuyệt đối giữa MySQL, SQL Server, PostgreSQL, Oracle và SQLite. Khi tên alias trùng tên cột nguồn, `GROUP BY` và `ORDER BY` còn có quy tắc phân giải tên khác nhau; nên đặt tên rõ ràng và tránh nhập nhằng.

## 9. `DISTINCT` được viết sát `SELECT` nhưng loại trùng sau khi tạo hàng đầu ra

Trong SQL, `SELECT` theo mặc định thường có ngữ nghĩa **đa tập (bag)**: nhiều hàng kết quả có thể giống nhau ở những cột được chọn.

Ví dụ:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả theo giá trị:

```text
1
1
2
2
2
3
3
```

Nếu chỉ muốn **mỗi mã khách một lần**, dùng:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Kết quả: **1, 2, 3**. Dũng (mã 4) không có trong `orders`, nên không xuất hiện.

### 9.1. `DISTINCT` áp dụng trên toàn bộ bộ giá trị đã chọn

```sql
SELECT DISTINCT customer_id, status
FROM orders
ORDER BY customer_id, status;
```

Trong dữ liệu mẫu có các cặp khác nhau:

```text
(1, draft)
(1, paid)
(2, cancelled)
(2, paid)
(3, draft)
(3, paid)
```

Cặp (2, paid) chỉ xuất hiện một lần trong kết quả, dù Bình có **hai đơn paid** (103, 107). `DISTINCT customer_id, status` không có nghĩa “chỉ một hàng cho mỗi customer_id”, vì tính phân biệt xét **cả hai cột**.

### 9.2. `DISTINCT` không tự sửa một phép `JOIN` sai

Nếu nối nhiều bảng và vô tình nhân đôi hàng, thêm `DISTINCT` có thể làm **kết quả trông đúng** mà che mất lỗi về số lượng hoặc tổng hợp. Hãy kiểm tra trước:

- Khóa nào nối hai bảng?
- Một hàng phía trái có bao nhiêu hàng tương ứng ở phía phải?
- Một hàng kết quả đại diện cho một đơn hay một dòng?
- Có cần tổng hợp trước khi nối hai quan hệ một–nhiều không?

**`DISTINCT` loại hàng trùng trong kết quả, không thay thế `PRIMARY KEY` hoặc `UNIQUE` để bảo vệ dữ liệu nguồn.**

### 9.3. `ORDER BY` với `DISTINCT` có thêm hạn chế

Trong PostgreSQL, khi dùng `SELECT DISTINCT`, các biểu thức của `ORDER BY` phải phù hợp với danh sách đầu ra theo quy tắc ngôn ngữ (thông thường phải xuất hiện trong danh sách `SELECT`). Ví dụ muốn lấy **một mã khách duy nhất** nhưng sắp theo **ngày đặt đơn mới nhất**, phải định nghĩa phép lấy ngày mới nhất, thay vì viết tùy tiện:

```sql
-- Không đúng yêu cầu và bị PostgreSQL từ chối:
-- SELECT DISTINCT customer_id
-- FROM orders
-- ORDER BY ordered_on DESC;
```

Đúng về nghĩa:

```sql
SELECT
    customer_id,
    MAX(ordered_on) AS latest_order_date
FROM orders
GROUP BY customer_id
ORDER BY latest_order_date DESC, customer_id ASC;
```

Khi câu hỏi là “ngày đơn gần nhất theo khách”, `MAX(ordered_on)` thể hiện rõ công thức chọn ngày.

## 10. `ORDER BY`, `LIMIT` và `OFFSET`: hai quy tắc khác với nhiều ngôn ngữ lập trình

### 10.1. Không có `ORDER BY` thì không có thứ tự kết quả được bảo đảm

```sql
SELECT order_id
FROM orders;
```

Không được dựa vào việc PostgreSQL tình cờ trả mã đơn theo thứ tự tăng dần trong một lần chạy. Kế hoạch truy vấn, chỉ mục, cập nhật bảng, chạy song song và các yếu tố khác có thể thay đổi thứ tự.

Muốn mã đơn tăng dần:

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC;
```

Muốn đơn mới nhất trước, xác định ngày và khóa phá hòa:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC;
```

### 10.2. `LIMIT` phụ thuộc thứ tự khi yêu cầu “đầu tiên”, “mới nhất”, “cao nhất”

Ví dụ:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 3;
```

Kết quả có ID **107, 106, 105**, theo ngày từ mới đến cũ. Nếu chỉ viết `LIMIT 3`, đó là “tối đa 3 hàng bất kỳ theo kế hoạch thực thi”, **không phải 3 đơn mới nhất** theo cam kết ngôn ngữ.

### 10.3. Cần khóa phá hòa để kết quả ổn định

Hai đơn 101 và 107 đều có tổng **250.000**. Truy vấn:

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, total_vnd
FROM totals
ORDER BY total_vnd DESC
LIMIT 1;
```

không bảo đảm chọn 101 hay 107 trong trường hợp bằng điểm. Nếu cần một kết quả duy nhất **theo quy tắc**, hãy thêm khóa phá hòa:

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, total_vnd
FROM totals
ORDER BY total_vnd DESC, order_id ASC
LIMIT 1;
```

Kết quả là **101**.

### 10.4. `OFFSET` bỏ qua hàng theo thứ tự đã xác định

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC
LIMIT 3 OFFSET 2;
```

Vì các mã theo thứ tự là `101,102,103,104,105,106,107`, câu lệnh bỏ qua 101 và 102 rồi lấy **103,104,105**.

**Giới hạn vận hành:** phân trang dùng `OFFSET` có thể kém hiệu quả khi bỏ qua rất nhiều hàng. Nếu dữ liệu thay đổi giữa các lần đọc trang, một hàng có thể bị lặp hoặc bỏ sót. Ứng dụng lớn có thể dùng **keyset pagination** và chính sách snapshot thích hợp.

### 10.5. `NULLS FIRST`/`NULLS LAST` là phần của thứ tự

Trên PostgreSQL, có thể điều khiển vị trí giá trị `NULL` khi sắp xếp:

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY total_vnd DESC NULLS LAST, o.order_id;
```

Ở đây đơn 106 không có dòng sẽ có `SUM(...) IS NULL`, và `NULLS LAST` bảo đảm nó đứng sau các đơn có tổng. Nếu muốn **đơn rỗng = 0**, ta nên thay đổi **biểu thức nghiệp vụ** bằng `COALESCE(SUM(...), 0)`; quy tắc sắp xếp `NULL` không thay thế được quy tắc đó.

PostgreSQL có mặc định vị trí `NULL` khác nhau khi `ASC`/`DESC`; không nên mặc định các DBMS đều giống nhau. Viết `NULLS FIRST/LAST` khi có yêu cầu hiển thị rõ.

## 11. `NULL` và logic ba giá trị tác động đến các giai đoạn

SQL `NULL` không phải số 0, chuỗi rỗng hay một giá trị bình thường mà ta có thể so sánh bằng `= NULL`.

Khi một biểu thức điều kiện có kết quả **`UNKNOWN`**, `WHERE` và `HAVING` không giữ hàng/nhóm đó theo cách `TRUE` được giữ.

### 11.1. `WHERE` với `NULL`

```sql
SELECT
    NULL = NULL AS null_equality,
    NULL IS NULL AS null_test;
```

Trên PostgreSQL, biểu thức đầu cho SQL `NULL` (tương ứng `UNKNOWN` trong logic điều kiện), biểu thức sau cho `TRUE`.

Muốn tìm giá trị thiếu dùng:

```sql
WHERE some_column IS NULL
```

thay vì:

```sql
-- Không đúng:
-- WHERE some_column = NULL
```

### 11.2. `COUNT(*)` và `COUNT(child.pk)` sau `LEFT JOIN`

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS real_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | joined_rows | real_orders |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 2 | 3 | 3 |
| 3 | 2 | 2 |
| 4 | 1 | 0 |

Dũng có **một hàng nối rỗng** ở kết quả `LEFT JOIN` nhưng **không có đơn thật**. `COUNT(*)` đếm hàng nối rỗng; `COUNT(o.order_id)` không đếm `NULL`.

### 11.3. `SUM` trên tập không có giá trị

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS raw_total_vnd,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS displayed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 106
GROUP BY o.order_id;
```

Kết quả:

| order_id | raw_total_vnd | displayed_total_vnd |
| ---: | --- | ---: |
| 106 | `NULL` | 0 |

**`COALESCE`** không tự sửa dữ liệu nguồn. Nó chỉ cho ra giá trị thay thế của biểu thức kết quả theo quy tắc đang dùng.

### 11.4. `NOT IN` và `NULL`

`NOT IN` có thể cho kết quả bất ngờ khi tập phía phải chứa `NULL`. Với bài toán “không có liên kết phù hợp”, `NOT EXISTS` thường là cách diễn đạt dễ kiểm chứng hơn.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả **Dũng**. Truy vấn mô tả **không tồn tại hàng đơn liên kết** và không phụ thuộc vào việc giả định bảng con có cột tham chiếu nullable.

## 12. Hàm cửa sổ nằm ở đâu trong thứ tự logic?

**Window function** cho phép tính một giá trị liên quan đến **nhiều hàng trong một cửa sổ/partition**, nhưng vẫn giữ từng hàng kết quả ở mức chi tiết hiện tại, thay vì bắt buộc co chúng thành một hàng mỗi nhóm như `GROUP BY`.

Ví dụ các đơn đã thanh toán, tính tổng từng đơn trước, sau đó xếp hạng.

### 12.1. Tính tổng từng đơn rồi dùng `RANK`

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    order_id,
    customer_id,
    total_vnd,
    RANK() OVER (ORDER BY total_vnd DESC) AS value_rank,
    ROW_NUMBER() OVER (
        ORDER BY total_vnd DESC, order_id ASC
    ) AS row_position
FROM paid_order_totals
ORDER BY row_position;
```

Kết quả:

| Đơn | Khách | Tổng | value_rank | row_position |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 250.000 | 1 | 1 |
| 107 | 2 | 250.000 | 1 | 2 |
| 103 | 2 | 160.000 | 3 | 3 |
| 105 | 3 | 100.000 | 4 | 4 |

`RANK()` cho hai đơn bằng nhau cùng hạng 1 rồi bỏ qua hạng 2; `ROW_NUMBER()` gán vị trí riêng cho mỗi hàng dựa trên thứ tự đã định.

### 12.2. Vì sao hàm cửa sổ không đặt trực tiếp ở `WHERE` cùng mức?

Trên PostgreSQL, window function không được dùng trực tiếp trong `WHERE`/`HAVING` cùng mức truy vấn:

```sql
-- Không hợp lệ trên PostgreSQL:
-- SELECT order_id,
--        ROW_NUMBER() OVER (ORDER BY order_id) AS rn
-- FROM orders
-- WHERE ROW_NUMBER() OVER (ORDER BY order_id) <= 2;
```

Muốn lấy các hàng có `row_position <= 2`, tính cửa sổ trong một truy vấn con/CTE rồi lọc ở truy vấn ngoài:

```sql
WITH numbered_orders AS (
    SELECT
        order_id,
        ordered_on,
        ROW_NUMBER() OVER (
            ORDER BY ordered_on DESC, order_id DESC
        ) AS row_position
    FROM orders
)
SELECT order_id, ordered_on, row_position
FROM numbered_orders
WHERE row_position <= 2
ORDER BY row_position;
```

Kết quả: đơn 107 vị trí 1 và đơn 106 vị trí 2.

Về mô hình logic, hàm cửa sổ được đánh giá **sau khi xác định những hàng/nhóm còn lại từ `WHERE`, `GROUP BY`, `HAVING`**; vì vậy một điều kiện `WHERE` cùng mức không thể dựa trên kết quả window đã tính ở mức đó.

### 12.3. `ORDER BY` bên trong `OVER` khác `ORDER BY` cuối câu

Trong:

```sql
SELECT
    order_id,
    ROW_NUMBER() OVER (ORDER BY ordered_on DESC, order_id DESC) AS rn
FROM orders
ORDER BY order_id ASC;
```

- `ORDER BY` **trong `OVER(...)`** xác định thứ tự dùng **để tính số thứ tự cửa sổ**.
- `ORDER BY` **cuối câu** xác định **thứ tự hiển thị của result set**.

Hai thứ tự có thể khác nhau và đều hợp lệ. Không có `ORDER BY` cuối câu, dù có `ROW_NUMBER() OVER (ORDER BY ...)`, **không được tự suy rằng các hàng được trả theo thứ tự của cửa sổ**.

### 12.4. `QUALIFY` là một tính năng của một số phương ngữ, không phải cú pháp PostgreSQL chuẩn ở ví dụ này

Một số hệ phân tích có mệnh đề `QUALIFY` để lọc theo kết quả hàm cửa sổ. Ví dụ học ở đây dùng **CTE/truy vấn ngoài** vì đó là cách tương thích với PostgreSQL như đã minh họa. Không chép nguyên câu `QUALIFY` từ một dialect khác rồi kỳ vọng chạy trên mọi DBMS.

## 13. `WITH` và truy vấn con có phải “chạy trước” theo nghĩa vật lý?

CTE thường xuất hiện **trước `SELECT` về mặt cú pháp**:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'paid'
)
SELECT p.order_id, c.customer_name
FROM paid_orders AS p
JOIN customers AS c
    ON c.customer_id = p.customer_id
ORDER BY p.order_id;
```

Nó giúp đặt tên một kết quả có ý nghĩa và dùng trong câu truy vấn ngoài.

Nhưng từ vị trí `WITH` ở đầu câu không thể kết luận:

> “PostgreSQL luôn ghi toàn bộ CTE ra một bảng tạm trước khi chạy SELECT.”

Tùy phiên bản, biểu thức và cách dùng, PostgreSQL có thể **gộp/inlining** CTE vào kế hoạch chung hoặc **materialize** kết quả. Các tùy chọn như `MATERIALIZED`/`NOT MATERIALIZED` cũng có quy tắc riêng. Nên học **ngữ nghĩa của CTE là một biểu thức quan hệ được đặt tên**, không nhầm nó với cam kết cố định về thuật toán.

### 13.1. Truy vấn con tạo phạm vi logic mới

```sql
SELECT customer_id, order_count
FROM (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
) AS counts
WHERE order_count >= 2
ORDER BY customer_id;
```

Kết quả có An, Bình, Chi theo mã 1,2,3 với số đơn 2,3,2. Alias `order_count` dùng được ở `WHERE` của **truy vấn ngoài** vì tại mức này nó là cột của nguồn `counts`.

Đây là một cách chuyển yêu cầu “lọc theo giá trị đã tính ở mức trong” thành hai tầng ngữ nghĩa rõ ràng, không cần giả định DBMS vật lý tạo bảng trung gian bằng cách nào.

### 13.2. Một số biểu thức có thể được optimizer biến đổi

Ví dụ hai cách viết:

```sql
-- Lọc status trong một CTE.
WITH paid_orders AS (
    SELECT * FROM orders WHERE status = 'paid'
)
SELECT COUNT(*) FROM paid_orders;

-- Lọc trực tiếp ở truy vấn ngoài.
SELECT COUNT(*) FROM orders WHERE status = 'paid';
```

Hai câu có cùng kết quả **4** trên dữ liệu mẫu. Nhưng không có nghĩa mọi CTE luôn được tối ưu y hệt, và cũng không có nghĩa CTE luôn chậm hơn. Chỉ có thể kết luận sau khi xem kế hoạch và đo trên workload cần quan tâm.

## 14. Thứ tự các phép tập hợp và `ORDER BY`

SQL có các toán tử kết hợp result set như `UNION`, `UNION ALL`, `INTERSECT` và `EXCEPT`. Ở mức khái niệm, mỗi nhánh cung cấp kết quả để toán tử tập hợp kết hợp; `ORDER BY` ngoài cùng thường quy định **thứ tự của kết quả cuối**.

Ví dụ:

```sql
SELECT customer_id
FROM orders
WHERE status = 'paid'

UNION

SELECT customer_id
FROM customers
WHERE city = 'Hà Nội'

ORDER BY customer_id;
```

Kết quả: **1, 2, 3**. Tập khách có đơn paid là `{1,2,3}`; khách ở Hà Nội là `{1,3}`, nên hợp không có thêm mã khác.

Nếu dùng `UNION ALL`, các hàng trùng vẫn được giữ. Lúc đó số hàng không đơn giản là số mã khách khác nhau.

### Vì sao không nên dựa vào `ORDER BY` ở từng nhánh?

Thứ tự của một nhánh không tự quyết định thứ tự của kết quả hợp cuối. Nếu nghiệp vụ cần “hai đơn mới nhất của nhóm A và hai đơn mới nhất của nhóm B rồi ghép”, cần **truy vấn con có giới hạn và điều kiện sắp xếp cho từng nhóm**, cùng `ORDER BY` cuối để xác định thứ tự kết quả trình bày. Phải xác định rõ *giới hạn nằm trong nhánh hay trên toàn kết quả*, vì hai yêu cầu khác nhau.

### Dấu ngoặc cũng quan trọng trong tổ hợp

Thứ tự ưu tiên và cách kết hợp `UNION`, `INTERSECT`, `EXCEPT` có quy tắc SQL; có thể khác kỳ vọng từ việc đọc nhanh từ trái sang phải. Khi một biểu thức dài có nhiều toán tử tập hợp, nên dùng **dấu ngoặc để làm rõ ý nghĩa** và thử kết quả, thay vì dựa vào suy đoán.

## 15. Thứ tự logic không phải thứ tự vật lý: quan sát bằng `EXPLAIN`

Xét truy vấn đếm số đơn `paid` theo khách:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

Về mô hình logic:

1. Lấy hàng từ `orders`.
2. Giữ hàng có `status='paid'`.
3. Nhóm theo `customer_id`.
4. Tính `COUNT(*)`.
5. Tạo kết quả và sắp.

Nhưng PostgreSQL có thể tối ưu đường đọc/nhóm/sắp theo thống kê và chỉ mục. Quan sát kế hoạch dự kiến bằng:

```sql
EXPLAIN
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

### 15.1. Các node kế hoạch có thể gặp

| Thành phần kế hoạch PostgreSQL | Vai trò khái quát |
| --- | --- |
| `Seq Scan` | Quét bảng |
| `Index Scan` / `Index Only Scan` | Đọc qua chỉ mục theo điều kiện cho phép |
| `Hash Join` | Nối dùng bảng băm theo điều kiện thích hợp |
| `Nested Loop` | Nối lặp theo các hàng nguồn và đường truy cập phù hợp |
| `Merge Join` | Nối trên dữ liệu được sắp theo khóa nối |
| `HashAggregate` / `GroupAggregate` | Tính tổng hợp theo nhóm |
| `Sort` | Sắp xếp |
| `Limit` | Giới hạn hàng trả |
| `WindowAgg` | Xử lý một số hàm cửa sổ |

Tên node không phải toàn bộ ngữ nghĩa của truy vấn, và **một node có thể xuất hiện trên/dưới node khác theo một cây kế hoạch**. DBMS không bắt buộc “node FROM đứng trước rồi node SELECT đứng sau” theo cách viết SQL.

### 15.2. `EXPLAIN ANALYZE` và dữ liệu thực tế

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY paid_count DESC, customer_id;
```

`ANALYZE` chạy truy vấn để đo thời gian/số hàng thực. Với `SELECT` của bài, việc này dùng được trong môi trường thực hành. Nhưng nếu viết `EXPLAIN ANALYZE UPDATE ...`, PostgreSQL **có thể thực thi lệnh ghi thật**; phải dùng môi trường thử hoặc transaction/rollback thích hợp.

### 15.3. Chỉ mục không thay đổi ý nghĩa điều kiện

Ví dụ:

```sql
CREATE INDEX idx_orders_status_customer
ON orders (status, customer_id);
```

Sau khi tạo chỉ mục, truy vấn `WHERE status='paid'` **vẫn có cùng ý nghĩa**. PostgreSQL có thể chọn dùng chỉ mục hoặc không; với chỉ bảy đơn, quét tuần tự có thể rẻ hơn.

**Điểm chính:** thứ tự logic giúp **lập luận kết quả**. `EXPLAIN` và chỉ số vận hành giúp **hiểu chi phí thực thi**. Không thay thế cái này bằng cái kia.

### 15.4. Đừng đánh đồng hiệu quả vật lý với tính đúng đắn logic

Một truy vấn tính nhầm tổng tiền vì `JOIN` nhân đôi hàng vẫn có thể được DBMS tối ưu cực tốt. Kế hoạch nhanh không làm phép tính sai trở thành đúng. Trước khi thêm chỉ mục, hãy chắc chắn:

- Tập hàng đầu vào đúng?
- Điều kiện ở `ON` hay `WHERE` đúng?
- Mỗi hàng sau JOIN là gì?
- `GROUP BY` đúng mức?
- `HAVING` và `ORDER BY` phản ánh đúng yêu cầu?
- `LIMIT` có khóa phá hòa và thứ tự xác định?

## 16. Những ngoại lệ và giới hạn của “thứ tự logic” đơn giản

Một bài nhập môn cần công cụ dễ nhớ, nhưng cũng phải hiểu **nó không giải thích mọi câu SQL**.

### 16.1. `HAVING` có thể xuất hiện khi không viết `GROUP BY`

Trong nhiều trường hợp, truy vấn có aggregate nhưng không `GROUP BY` được hiểu là **một nhóm trên toàn bộ tập hàng đầu vào**.

```sql
SELECT COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
HAVING COUNT(*) >= 4;
```

Kết quả là một hàng chứa `4`. Nếu `HAVING COUNT(*) >= 5`, kết quả là **0 hàng** theo điều kiện nhóm, không phải một hàng có giá trị 0. Khi tổng hợp trên tập rỗng, ngữ nghĩa một số hàm như `COUNT`/`SUM` cũng cần phân biệt.

### 16.2. `GROUP BY` và `HAVING` không bắt buộc có ở mọi truy vấn

Một câu:

```sql
SELECT order_id, status
FROM orders
WHERE status='paid'
ORDER BY order_id;
```

không cần tạo nhóm; phần `GROUP BY`/`HAVING` của sơ đồ không áp dụng. Người học không nên nghĩ mọi truy vấn nhất thiết “chạy qua” một bảng nhóm ảo.

### 16.3. Hàm cửa sổ có ngữ nghĩa và giới hạn riêng

Window functions được phép ở những vị trí xác định trong SQL như danh sách `SELECT` và `ORDER BY` theo quy tắc PostgreSQL, chứ không phải dùng tự do ở mọi biểu thức. Khi vừa có `GROUP BY` vừa có cửa sổ, **cửa sổ nhìn thấy các hàng/nhóm còn lại sau tổng hợp**, không mặc nhiên nhìn thấy từng dòng nguồn đã bị gom mất.

### 16.4. `DISTINCT ON` là tính năng riêng của PostgreSQL

PostgreSQL có cú pháp `DISTINCT ON (...)` để lấy một hàng trên mỗi nhóm khóa theo quy tắc `ORDER BY`, ví dụ lấy đơn mới nhất mỗi khách. Nhưng đây **không phải** cách diễn đạt phổ thông của mọi DBMS.

```sql
SELECT DISTINCT ON (customer_id)
    customer_id, order_id, ordered_on
FROM orders
ORDER BY customer_id, ordered_on DESC, order_id DESC;
```

Kết quả: An–102, Bình–107, Chi–106. Dũng không có đơn nên không xuất hiện.

**Với PostgreSQL, biểu thức của `DISTINCT ON` phải khớp những biểu thức ở đầu `ORDER BY` theo quy tắc của tính năng.** Thứ tự trong mỗi nhóm quyết định hàng được chọn; thiếu tiêu chí phá hòa khiến việc chọn một hàng không ổn định nếu các hàng có cùng khóa sắp.

### 16.5. Không suy rằng biểu thức trong `SELECT` luôn được tính đúng ở một “thời điểm” vật lý cố định

Bộ tối ưu có quyền thay đổi cách thực thi những phép biến đổi an toàn; một số biểu thức được xử lý theo quy tắc riêng về phạm vi, kiểu và tính biến động. **Không dùng mô hình “SELECT là bước 5” để tạo chương trình dựa vào tác dụng phụ hoặc thứ tự gọi hàm**. Câu hỏi SQL nên diễn tả bằng các quan hệ và biểu thức rõ ràng; các chi tiết về hàm có tác dụng phụ hoặc biến động phải tuân theo tài liệu DBMS.

### 16.6. Thứ tự giữa các lần đọc không bảo đảm ảnh chụp cùng một thời điểm

Hai lần chạy cùng câu `SELECT` có thể trả dữ liệu khác nhau vì **giao dịch khác đã commit thay đổi**. Điều này liên quan transaction isolation/snapshot, **không phải chỉ** `ORDER BY` hay thứ tự logic các mệnh đề. Khi báo cáo đòi hỏi một ảnh chụp nhất quán qua nhiều câu SQL, cần chọn transaction và mức cô lập phù hợp.

## 17. Viết đúng một yêu cầu bằng cách chia thành các tầng truy vấn

Không cần cố giải mọi việc trong một `SELECT` dài. Một cách hiệu quả là:

1. **Xác định đơn vị hàng đầu ra.**
2. **Chọn dữ liệu nguồn và cách nối.**
3. **Lọc các hàng trước tổng hợp.**
4. **Tổng hợp theo đúng đơn vị cần trả.**
5. **Lọc kết quả đã tổng hợp.**
6. **Xếp hạng hoặc làm phép tính cửa sổ nếu cần.**
7. **Chọn các cột đầu ra, sắp xếp, phân trang.**

Ví dụ yêu cầu: **“Mỗi khách một hàng, kể cả người chưa mua; tính tổng tiền từ các đơn paid; chỉ hiển thị khách có tổng ít nhất 200.000 đồng, xếp tổng giảm dần.”**

Vì **một khách có nhiều đơn** và **một đơn có nhiều dòng**, cách dễ hiểu là tính tổng `paid` theo khách trong một CTE rồi nối ra `customers`:

```sql
WITH paid_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS paid_total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.paid_total_vnd, 0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_totals AS t
    ON t.customer_id = c.customer_id
WHERE COALESCE(t.paid_total_vnd, 0) >= 200000
ORDER BY paid_total_vnd DESC, c.customer_id;
```

Kết quả:

| customer_id | customer_name | paid_total_vnd |
| ---: | --- | ---: |
| 2 | Bình | 410.000 |
| 1 | An | 250.000 |

Chi chỉ có 100.000; Dũng không có đơn nên tổng 0, cả hai không đạt ngưỡng.

### Vì sao `WHERE` ngoài cùng được dùng để lọc tổng?

Ở truy vấn ngoài, `t.paid_total_vnd` là **cột của nguồn `paid_totals`**; phép tổng hợp đã được xác định **trong CTE**. Vì vậy điều kiện `WHERE COALESCE(t.paid_total_vnd,0) >= 200000` là hợp lệ ở **mức truy vấn ngoài**.

Trong CTE, muốn lọc nhóm tổng tiền >=200000 ngay tại nơi `SUM`, có thể dùng `HAVING`, nhưng làm vậy sẽ chỉ tạo hàng cho những khách đạt ngưỡng. Nếu cần hiển thị **mọi khách với tổng 0 hoặc giá trị nhỏ**, phải cẩn thận không loại họ quá sớm. Vị trí điều kiện quyết định ý nghĩa.

### Một ví dụ giữ đủ khách thay vì lọc theo ngưỡng

```sql
WITH paid_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS paid_total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.paid_total_vnd, 0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_totals AS t
    ON t.customer_id = c.customer_id
ORDER BY paid_total_vnd DESC, c.customer_id;
```

Kết quả: Bình 410.000, An 250.000, Chi 100.000, Dũng 0. **Cùng cấu trúc CTE nhưng bỏ điều kiện ngoài** làm thay đổi tập kết quả theo đúng yêu cầu mới.

## 18. Chứng minh bằng các phản ví dụ ngắn

Hãy xem bốn ý tưởng có vẻ hợp lý nhưng dễ sai:

### 18.1. “Muốn hai đơn lớn nhất, chỉ cần lấy hai dòng hàng đầu”

Sai, vì một đơn có thể có nhiều dòng. Đơn 101 có hai dòng (200.000 và 50.000); phải **tổng hợp theo đơn trước** rồi chọn hai đơn lớn nhất, không phải chọn hai dòng hàng lớn nhất.

### 18.2. “`HAVING` luôn giống `WHERE` nhưng viết sau”

Sai, vì `HAVING` xét **nhóm**, `WHERE` xét **hàng**. Tổng hợp sau khi loại hàng làm đổi số đếm và tổng. Ví dụ An có 2 đơn tổng nhưng chỉ 1 đơn `paid`; thay vị trí/lớp điều kiện có thể thay nghĩa.

### 18.3. “Có `ORDER BY` trong hàm cửa sổ thì kết quả đã tự được sắp”

Sai. `ROW_NUMBER() OVER (ORDER BY ordered_on DESC)` xác định thứ tự **đánh số**, không tự cam kết thứ tự **result set**. Cần `ORDER BY` cuối câu khi yêu cầu hiển thị.

### 18.4. “DBMS chạy SELECT sau FROM, vậy chắc chắn alias của SELECT không thể dùng ở ORDER BY”

Sai. Quy tắc phân giải tên của SQL cho phép alias ở `ORDER BY` trong PostgreSQL. Mô hình logic dùng để hiểu ý nghĩa, **không phải một luật duy nhất để suy mọi quy tắc tên**.

## 19. Bảng các lỗi SQL liên quan thứ tự mệnh đề

| Lỗi | Điều xảy ra | Cách hiểu/sửa |
| --- | --- | --- |
| Viết `WHERE` trước `FROM` | Sai cú pháp | Tuân thủ thứ tự viết |
| Dùng `WHERE SUM(...) > ...` cùng mức | Không hợp lệ | Dùng `HAVING` hoặc tầng ngoài |
| Dùng alias `SELECT` ở `WHERE` cùng mức | PostgreSQL không tìm thấy tên cột | Lặp biểu thức hoặc subquery/CTE |
| `HAVING paid_count > 1` với alias trong cùng `SELECT` | Không hợp lệ trên PostgreSQL | `HAVING COUNT(*) > 1` |
| Đưa điều kiện phía phải của `LEFT JOIN` xuống `WHERE` | Có thể loại hàng trái không khớp | Đưa điều kiện khớp vào `ON` khi phù hợp |
| `COUNT(*)` sau `LEFT JOIN` để đếm hàng con | Có thể đếm hàng nối rỗng là 1 | `COUNT(child.pk)` |
| Đưa `LIMIT` vào trước tổng hợp mong muốn | Chỉ tính trên một phần hàng | Tổng hợp đầy đủ rồi giới hạn kết quả |
| Không có `ORDER BY` khi dùng `LIMIT` | Không chọn “mới nhất/lớn nhất” có bảo đảm | Sắp theo điều kiện rõ ràng trước |
| Chỉ sắp theo giá trị có thể hòa | Thứ tự hai hàng cùng giá trị không ổn định | Thêm khóa phá hòa |
| `DISTINCT` để chữa lỗi JOIN nhân hàng | Có thể che sai tổng hoặc sai mức dữ liệu | Kiểm tra khóa, grain và điều kiện nối |
| `SELECT customer_id, order_id, COUNT(*) GROUP BY customer_id` | Cột order_id không xác định theo nhóm | Nhóm thêm cột hoặc tổng hợp nó theo nghiệp vụ |
| Dùng `ORDER BY` trong CTE rồi giả định kết quả ngoài theo thứ tự đó | Không bảo đảm thứ tự đầu ra ngoài | `ORDER BY` ngoài cùng |
| Dùng window function trong `WHERE` cùng mức | Không hợp lệ trên PostgreSQL | Tính cửa sổ trong CTE/truy vấn con |
| Tưởng `GROUP BY` là bước vật lý luôn chạy trước sắp xếp | Không nhất thiết | Xem `EXPLAIN`, phân biệt logic/vật lý |
| Tưởng `EXPLAIN ANALYZE` chỉ quan sát lệnh ghi | Nó thực sự chạy lệnh | Thử trên dữ liệu an toàn/transaction |
| Quên `NULL` ở điều kiện | `UNKNOWN` có thể loại hàng ngoài dự tính | Dùng `IS NULL`, `COALESCE` và kiểm tra logic |

## 20. Bài thực hành có đáp án

Các bài dưới đây dùng **chính dữ liệu mục 3**. Mọi kết quả giả định không có thao tác ghi nào thay đổi dữ liệu. Khi tự làm, hãy ghi rõ *một hàng kết quả đại diện cho gì* và phân biệt điều kiện chọn hàng với chọn nhóm.

### Bài 1 — Sắp đúng thứ tự các mệnh đề

Cho các từ `HAVING`, `SELECT`, `FROM`, `WHERE`, `ORDER BY`, `GROUP BY`. Hãy xếp theo **thứ tự viết** và **thứ tự logic**.

**Đáp án:**

```text
Thứ tự viết:
SELECT → FROM → WHERE → GROUP BY → HAVING → ORDER BY

Mô hình logic:
FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY
```

Nếu truy vấn không có nhóm, bỏ phần `GROUP BY`/`HAVING` không áp dụng.

### Bài 2 — Đếm số hàng sau nối

```sql
SELECT o.order_id, oi.line_no
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id;
```

Có bao nhiêu hàng? Vì sao không bằng số đơn?

**Đáp án:** **7 hàng**. Đơn 101 có hai dòng nên tạo hai hàng; đơn 106 không có dòng nên không xuất hiện. Tổng số hàng bằng tổng số dòng hàng được nối hợp lệ.

### Bài 3 — Lọc trước nhóm

```sql
SELECT customer_id, COUNT(*) AS n
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY customer_id;
```

Dự đoán kết quả.

**Đáp án:** `(1,1)`, `(2,2)`, `(3,1)`. Dũng không có hàng đơn nên không xuất hiện.

### Bài 4 — Dùng `HAVING`

**Yêu cầu:** chỉ khách có **từ hai đơn paid trở lên**, trả ID và số lượng.

**Đáp án:**

```sql
SELECT customer_id, COUNT(*) AS paid_count
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Kết quả: **customer_id=2, paid_count=2**.

### Bài 5 — Chuyển alias sai phạm vi thành đúng

Đoạn này lỗi trên PostgreSQL:

```sql
-- SELECT quantity * unit_price_vnd AS total
-- FROM order_items
-- WHERE total >= 150000;
```

Hãy sửa bằng cách lặp biểu thức và bằng cách dùng CTE.

**Đáp án:** với cách thứ nhất, dùng `WHERE quantity * unit_price_vnd >= 150000`. Với cách thứ hai, tạo `WITH line_totals AS (SELECT ..., quantity * unit_price_vnd AS total FROM order_items)` rồi `SELECT ... FROM line_totals WHERE total >= 150000`. Điều kiện ở **mức ngoài** được tham chiếu tới cột của nguồn.

### Bài 6 — `LEFT JOIN` và vị trí của điều kiện

Yêu cầu mọi khách, kèm đơn `paid` nếu có. Viết hai câu: điều kiện trạng thái trong `ON` và trong `WHERE`. Khách nào bị mất ở câu thứ hai?

**Đáp án:** dùng câu ở mục 5. Đặt `o.status='paid'` ở `ON` giữ Dũng với `o.order_id = NULL`; đặt ở `WHERE` loại Dũng.

### Bài 7 — Đếm đúng số đơn kể cả khách không có đơn

```sql
SELECT c.customer_id, COUNT(*) AS n
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id=c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Tại sao kết quả của Dũng là 1, và cách sửa?

**Đáp án:** hàng nối rỗng vẫn được `COUNT(*)` đếm. Đổi thành `COUNT(o.order_id)`. Kết quả đúng theo ID khách: **2, 3, 2, 0**.

### Bài 8 — Tính tổng đơn 106

Viết truy vấn trả `raw_total_vnd` và `display_total_vnd` cho đơn 106. Vì sao chúng khác nhau?

**Đáp án:** dùng `SUM(...)` và `COALESCE(SUM(...),0)` trên `LEFT JOIN` như mục 11. `raw_total_vnd` là `NULL` do không có giá trị dòng hàng, `display_total_vnd` là 0 theo quy ước được chọn.

### Bài 9 — Hai đơn paid lớn nhất

**Yêu cầu:** tổng theo đơn `paid`, sắp giảm dần, rồi mã đơn tăng dần, chỉ lấy hai hàng.

**Đáp án:**

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id=o.order_id
WHERE o.status='paid'
GROUP BY o.order_id
ORDER BY total_vnd DESC, o.order_id ASC
LIMIT 2;
```

Kết quả: **101 và 107**, cùng tổng **250.000**.

### Bài 10 — `DISTINCT` khác `GROUP BY`

Đếm số khách **đã có ít nhất một đơn** theo hai cách: `COUNT(DISTINCT ...)` và `GROUP BY` rồi đếm số nhóm ở truy vấn ngoài.

**Đáp án cách 1:**

```sql
SELECT COUNT(DISTINCT customer_id) AS customer_count
FROM orders;
```

Kết quả: **3**.

**Đáp án cách 2:**

```sql
SELECT COUNT(*) AS customer_count
FROM (
    SELECT customer_id
    FROM orders
    GROUP BY customer_id
) AS unique_customers;
```

Kết quả cũng là **3**. Hai cách cùng trả lời yêu cầu này, nhưng không có nghĩa `DISTINCT` và `GROUP BY` luôn có thể thay thế trong mọi truy vấn tổng hợp.

### Bài 11 — Phân biệt `WHERE` trong `ON` và `WHERE` ngoài

Dự đoán số hàng:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id=c.customer_id AND o.status='paid';
```

**Đáp án:** **5 hàng** (An–101; Bình–103 và 107; Chi–105; Dũng–`NULL`). Không tính thứ tự nếu không có `ORDER BY`.

### Bài 12 — Xếp hạng khi hòa

Trên các đơn `paid`, `RANK() OVER (ORDER BY total_vnd DESC)` cho hai đơn 250.000 hạng mấy? Đơn 160.000 hạng mấy?

**Đáp án:** hai đơn cùng hạng **1**, đơn 160.000 hạng **3**. Nếu dùng `DENSE_RANK()`, đơn 160.000 sẽ hạng **2**. `ROW_NUMBER()` gán vị trí khác nhau nếu ta bổ sung thứ tự phá hòa.

### Bài 13 — Vì sao window function không dùng trực tiếp ở `WHERE`?

Viết câu lấy hai đơn mới nhất bằng `ROW_NUMBER()`, không dùng `LIMIT` trực tiếp.

**Đáp án:**

```sql
WITH ordered_orders AS (
    SELECT
        order_id,
        ROW_NUMBER() OVER (
            ORDER BY ordered_on DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT order_id, rn
FROM ordered_orders
WHERE rn <= 2
ORDER BY rn;
```

Kết quả: `(107,1)`, `(106,2)`. Window được tính trong CTE; `WHERE` ngoài chỉ lọc cột đã tạo.

### Bài 14 — Xác định đơn vị hàng khi nối nhiều bảng

Yêu cầu “mỗi khách có tổng tiền của **đơn paid** là bao nhiêu?”, kể cả Dũng.

**Đáp án:**

```sql
WITH paid_customer_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id=o.order_id
    WHERE o.status='paid'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    COALESCE(p.total_vnd,0) AS paid_total_vnd
FROM customers AS c
LEFT JOIN paid_customer_totals AS p
    ON p.customer_id=c.customer_id
ORDER BY c.customer_id;
```

Kết quả: An **250.000**, Bình **410.000**, Chi **100.000**, Dũng **0**. CTE gom mỗi khách một hàng trước khi nối, tránh phải suy luận từ nhiều dòng đơn của mỗi đơn ở truy vấn ngoài.

### Bài 15 — Phân biệt `ORDER BY` logic với kế hoạch vật lý

Chạy `EXPLAIN` trên:

```sql
EXPLAIN
SELECT order_id
FROM orders
WHERE status='paid'
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Câu hỏi: DBMS **bắt buộc** dùng một node `Sort` riêng? Có thể dựa vào thứ tự vật lý nếu bỏ `ORDER BY`?

**Gợi ý đáp án:** không bắt buộc có node `Sort` riêng; nếu có chỉ mục/đường đọc cho phép, bộ tối ưu có thể lấy dữ liệu đã có thứ tự phù hợp. Bỏ `ORDER BY` thì không còn cam kết hai đơn “mới nhất”. Đúng về ngữ nghĩa không phụ thuộc vào tên node kế hoạch.

### Bài 16 — Kết hợp `HAVING` và `LIMIT`

**Yêu cầu:** khách có từ hai đơn **bất kỳ trạng thái** trở lên, sắp theo số đơn giảm dần rồi mã khách tăng dần, lấy tối đa hai khách.

**Đáp án:**

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY order_count DESC, customer_id ASC
LIMIT 2;
```

Kết quả: **Bình (3 đơn)**, sau đó **An (2 đơn)**. Chi cũng có 2 đơn nhưng đứng sau An vì mã khách lớn hơn, nên bị `LIMIT 2` loại. **HAVING** giữ ba nhóm An/Bình/Chi trước; **ORDER BY** sắp; **LIMIT** mới chọn hai.

### Bài 17 — Xác định lỗi của một lời giải

Người học muốn “mỗi khách ít nhất hai đơn paid” và viết:

```sql
SELECT customer_id, COUNT(*) AS n
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Vì sao sai yêu cầu dù SQL chạy hợp lệ?

**Đáp án:** câu truy vấn đếm **mọi trạng thái**, không chỉ `paid`. Nó sẽ trả cả An, Bình, Chi. Cần thêm `WHERE status='paid'` trước `GROUP BY`; sau đó chỉ Bình đủ hai đơn paid.

### Bài 18 — Tự diễn giải một truy vấn từ ngoài vào trong

```sql
WITH recent_paid AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_on
    FROM orders AS o
    WHERE o.status='paid'
)
SELECT
    c.customer_name,
    COUNT(r.order_id) AS paid_count
FROM customers AS c
LEFT JOIN recent_paid AS r
    ON r.customer_id=c.customer_id
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(r.order_id) >= 1
ORDER BY paid_count DESC, c.customer_id;
```

Hãy giải thích từng tầng, không chỉ nêu thứ tự từ khóa.

**Đáp án:** CTE tạo nguồn logic gồm bốn đơn paid. Truy vấn ngoài giữ các khách qua `LEFT JOIN`, gom theo từng khách và đếm số đơn paid, sau đó `HAVING` chỉ lấy nhóm có ít nhất một đơn và `ORDER BY` sắp giảm dần theo số đơn. Kết quả: **Bình 2**, **An 1**, **Chi 1**. Dũng bị `HAVING` loại dù đã được giữ qua `LEFT JOIN`.

## 21. Checklist khi viết và phân tích một câu `SELECT`

Trước khi kết luận kết quả SQL đúng, hãy tự hỏi:

- [ ] **Mỗi hàng kết quả đại diện cho gì?** Một đơn, một dòng hàng, một khách hay một nhóm khách–ngày?
- [ ] Đã viết mệnh đề theo **thứ tự cú pháp** đúng chưa?
- [ ] Đã xác định đúng các bảng ở `FROM` và khóa ở `JOIN ... ON`?
- [ ] Có `LEFT JOIN` không? Điều kiện phía phải đặt ở `ON` có cần để giữ các hàng không khớp?
- [ ] `WHERE` đang lọc **hàng nguồn** theo đúng phạm vi nghiệp vụ?
- [ ] `GROUP BY` đang nhóm đúng **grain**?
- [ ] Các biểu thức `SUM`, `COUNT`, `AVG` có xét đúng hàng và xử lý `NULL` đúng?
- [ ] Điều kiện trên kết quả tổng hợp nằm ở `HAVING` hoặc **truy vấn ngoài**?
- [ ] Có dùng alias `SELECT` sai phạm vi trong `WHERE`/`HAVING` cùng mức không?
- [ ] `DISTINCT` có thật sự cần loại trùng kết quả hay đang che lỗi JOIN?
- [ ] Nếu dùng window function, đã phân biệt `ORDER BY` trong `OVER` với `ORDER BY` cuối câu?
- [ ] Nếu cần “cao nhất”, “mới nhất”, “đầu tiên”, đã có **`ORDER BY` rõ ràng và khóa phá hòa** trước khi `LIMIT`?
- [ ] Nếu cần phân trang, đã nghĩ đến thay đổi dữ liệu và chi phí `OFFSET` chưa?
- [ ] Có xử lý `NULL` và logic ba giá trị thay vì so bằng `= NULL`?
- [ ] Đã thử các ca **0, 1, nhiều** hàng liên kết và các trường hợp cùng giá trị sắp xếp?
- [ ] Có phân biệt **mô hình logic giải thích ngữ nghĩa** với **kế hoạch vật lý của optimizer**?
- [ ] Sau khi truy vấn đúng, đã dùng `EXPLAIN` và số liệu workload để đánh giá hiệu năng nếu cần?
- [ ] Có xác nhận cú pháp và quy tắc alias/window/`LIMIT` đúng với **DBMS đang dùng**?

## 22. Tổng kết

**Thứ tự viết** là cấu trúc mà SQL yêu cầu khi diễn đạt truy vấn:

```text
SELECT → FROM/JOIN → WHERE → GROUP BY → HAVING → ORDER BY → LIMIT
```

**Thứ tự xử lý logic** thường được dùng để giải thích kết quả:

```text
FROM/JOIN/ON → WHERE → GROUP BY/aggregate → HAVING
→ window functions (nếu có) → SELECT → DISTINCT
→ ORDER BY → OFFSET/LIMIT
```

**Thứ tự thực thi vật lý** do PostgreSQL/DBMS tối ưu dựa trên dữ liệu, chỉ mục, thống kê và chi phí; không bắt buộc trùng nguyên xi với sơ đồ logic.

Năm ý cần ghi nhớ:

1. **`FROM` và `JOIN` xác định hàng nguồn.** Trước khi tổng hợp, JOIN một–nhiều có thể khiến một thực thể xuất hiện nhiều hàng.
2. **`WHERE` lọc hàng, `HAVING` lọc nhóm.** Đặt sai điều kiện có thể đổi số đếm, tổng tiền hoặc làm mất hàng bên trái của `LEFT JOIN`.
3. **Alias có quy tắc phạm vi tên.** `ORDER BY` dùng alias đầu ra được trên PostgreSQL; `WHERE`/`HAVING` cùng mức không tự nhận alias của `SELECT`. Truy vấn con/CTE tạo phạm vi mới.
4. **`ORDER BY` diễn đạt thứ tự kết quả, còn `LIMIT` chỉ chọn sau đó về mặt logic.** Không có thứ tự rõ ràng thì “hai hàng đầu” không đồng nghĩa “hai hàng lớn nhất”; khi hòa cần khóa phá hòa.
5. **Ngữ nghĩa đúng và hiệu năng tốt là hai việc cần kiểm tra riêng.** Dùng thứ tự logic để lập luận kết quả, dùng `EXPLAIN` và đo thực tế để hiểu kế hoạch.

Câu hỏi hữu ích nhất khi đọc một câu SQL không phải “dòng nào được máy tính thực hiện trước?”, mà là **“tại mỗi mệnh đề, tập hàng hoặc tập nhóm đang có ý nghĩa gì, và điều kiện này sẽ làm thay đổi kết quả mong muốn ra sao?”**. Trả lời được câu hỏi đó giúp người học viết SQL rõ ràng, tránh lỗi nhóm và nối bảng, đồng thời có nền tảng vững chắc để học tối ưu truy vấn, chỉ mục, transaction và phân tích dữ liệu.
