# Nối ngoài, bán nối và phản nối ở mức khái niệm

Giả sử một cửa hàng có bốn khách hàng, nhưng chỉ ba người từng đặt hàng. Khi xây báo cáo, chúng ta có thể cần trả lời những câu hỏi khác nhau:

- **Liệt kê khách hàng kèm các đơn tương ứng**, kể cả khách chưa mua.
- **Tìm khách hàng đã từng đặt ít nhất một đơn**, nhưng mỗi khách chỉ xuất hiện một lần.
- **Tìm khách hàng chưa đặt đơn nào**.
- **Đối chiếu dữ liệu nhập từ hệ ngoài**, bao gồm các đơn có mã khách không tìm thấy trong bảng khách hàng.

Các yêu cầu này có thể cùng dùng dữ liệu đầu vào nhưng cần **những phép toán quan hệ khác nhau**: **nối ngoài (outer join)**, **bán nối (semi-join)** và **phản nối (anti-join)**. Hiểu sự khác nhau không chỉ giúp viết SQL đúng mà còn giúp đọc kế hoạch truy vấn, phát hiện dữ liệu thiếu, quản lý khóa ngoại và tránh đếm trùng trong báo cáo.

Bài học thuộc chương **Đại số quan hệ** của module **DATABASE_FUNDAMENTALS**. Phần đầu tập trung vào ngữ nghĩa khái niệm của các phép nối, sau đó ánh xạ sang cú pháp PostgreSQL phổ biến. Không nên nhầm **đại số quan hệ lý thuyết dùng tập hợp** với **SQL thực tế thường dùng ngữ nghĩa đa tập (bag/multiset) và có `NULL`**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích thế nào là **hàng khớp (matching row)** theo điều kiện nối.
2. Phân biệt **nối trong**, **nối ngoài trái/phải/đầy đủ**, **bán nối** và **phản nối**.
3. Dự đoán chính xác tập hàng đầu ra, đặc biệt khi một hàng bên trái khớp nhiều hàng bên phải hoặc không khớp hàng nào.
4. Viết SQL biểu đạt bán nối bằng `EXISTS` và phản nối bằng `NOT EXISTS`.
5. Hiểu tại sao `LEFT JOIN ... WHERE right.id IS NULL` có thể dùng cho phản nối, nhưng cần chú ý cột kiểm tra và điều kiện đặt trong `ON` hay `WHERE`.
6. Tránh lỗi thường gặp với `NULL`, `NOT IN`, `COUNT(*)` và trùng lặp do phép nối.
7. Chọn phép nối theo **mục tiêu nghiệp vụ** thay vì dùng `JOIN` một cách máy móc.

## 2. Ôn nhanh: nối dựa trên điều kiện gì?

Giả sử có hai quan hệ `R` và `S`. Một phép nối dùng **điều kiện \(\theta\)** để quyết định cặp hàng nào có liên quan:

```text
R ⋈θ S
```

Trong trường hợp thường gặp, \(\theta\) là điều kiện **bằng nhau của khóa**, chẳng hạn:

```sql
c.customer_id = o.customer_id
```

Nối theo điều kiện bằng nhau gọi là **equi-join**. Trong SQL, `ON` có thể chứa điều kiện phức tạp hơn, ví dụ khoảng thời gian hoặc đồng thời nhiều cột.

### 2.1. Nối trong làm mốc so sánh

**Nối trong (inner join)** trả về những **cặp hàng khớp** điều kiện. Nếu một hàng bên trái khớp ba hàng bên phải, kết quả có **ba cặp** tương ứng. Nếu không khớp hàng nào, hàng bên trái không xuất hiện trong kết quả.

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
INNER JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

Nối trong hữu ích khi chỉ muốn xem những bản ghi **có liên kết thực sự ở cả hai phía**.

### 2.2. Vì sao cần các phép nối khác?

Nối trong **loại bỏ hàng không khớp**. Nhưng nhiều câu hỏi cần giữ hàng không khớp hoặc chỉ quan tâm tới **sự tồn tại** của quan hệ:

- Nối ngoài: **giữ lại một hoặc cả hai phía**, ngay cả khi không khớp.
- Bán nối: **giữ hàng bên trái có ít nhất một hàng khớp**, không đưa thuộc tính bên phải vào kết quả.
- Phản nối: **giữ hàng bên trái không có bất kỳ hàng khớp nào**.

Đây là sự khác biệt về **ý nghĩa câu hỏi**, không chỉ là cách viết SQL.

## 3. Dữ liệu ví dụ dùng xuyên suốt

Xét các bảng trong hệ thống bán hàng:

**CUSTOMERS**

| customer_id | full_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**ORDERS**

| order_id | customer_id | status |
|---:|---:|---|
| 101 | 1 | PAID |
| 102 | 1 | NEW |
| 103 | 3 | PAID |
| 104 | 4 | NEW |

Các quy tắc:

- An có **hai đơn**.
- Bình **chưa có đơn**.
- Chi có **một đơn đã thanh toán**.
- Dũng có **một đơn**, nhưng chưa thanh toán.
- Mỗi đơn có đúng một `order_id` và tham chiếu một khách tồn tại.

Ví dụ SQL tạo dữ liệu trên PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'An'), (2, 'Bình'), (3, 'Chi'), (4, 'Dũng');

INSERT INTO orders (order_id, customer_id, status)
VALUES
    (101, 1, 'PAID'),
    (102, 1, 'NEW'),
    (103, 3, 'PAID'),
    (104, 4, 'NEW');
```

Tất cả truy vấn tiếp theo dùng hai bảng này, trừ nơi nêu rõ một bảng độc lập dành cho đối soát dữ liệu bên ngoài.

```mermaid
flowchart LR
    C1["An • ID 1"] --> O101["Đơn 101 • PAID"]
    C1 --> O102["Đơn 102 • NEW"]
    C2["Bình • ID 2"]
    C3["Chi • ID 3"] --> O103["Đơn 103 • PAID"]
    C4["Dũng • ID 4"] --> O104["Đơn 104 • NEW"]
```

## 4. Nối trong: chỉ giữ các cặp có quan hệ

Trước khi đi vào các biến thể, hãy xem nối trong:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | 104 | NEW |

**Bình biến mất** vì không có đơn tương ứng. **An xuất hiện hai lần** vì có hai đơn.

Lưu ý: một phép nối **không tự “gộp thành một hàng cho mỗi khách hàng”**. Số hàng kết quả phụ thuộc số cặp khớp. Đây là điểm khác biệt quan trọng khi so sánh với bán nối.

## 5. Nối ngoài trái (LEFT OUTER JOIN)

**Nối ngoài trái** giữ **mọi hàng từ quan hệ bên trái**. Với từng hàng bên trái:

1. Nếu có ít nhất một hàng bên phải khớp, trả về **mọi cặp khớp**, giống nối trong.
2. Nếu **không có hàng bên phải nào khớp**, vẫn tạo **một hàng kết quả** cho hàng bên trái đó; các thuộc tính chỉ thuộc bên phải được **bổ sung bằng `NULL`** trong SQL.

Ký hiệu mở rộng thường gặp:

```text
R ⟕θ S
```

Phát biểu “giữ mọi hàng trái” **không có nghĩa** kết quả có đúng bằng số hàng trái: một hàng bên trái có thể khớp **nhiều** hàng bên phải.

### 5.1. Ví dụ SQL

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | 104 | NEW |

Bình vẫn có mặt; các trường đơn hàng là `NULL` vì không tìm thấy đơn khớp. **Tổng số hàng là 5**, dù bảng khách hàng chỉ có 4 hàng.

### 5.2. Phân biệt “không có đơn” và “thuộc tính đơn không có giá trị”

Trong ví dụ, `orders.order_id` là **khóa chính** nên không bao giờ `NULL` ở hàng đơn thực sự. Vì vậy, khi `LEFT JOIN` tạo `o.order_id IS NULL`, ta có thể kết luận **không có hàng đơn khớp**.

Ngược lại, nếu kiểm tra một cột nullable như `o.note IS NULL`, điều kiện ấy có thể đúng cả khi **đơn có tồn tại nhưng ghi chú bị thiếu**. Vì vậy, để phát hiện hàng không khớp bằng `LEFT JOIN`, cần kiểm tra **một cột bên phải chắc chắn không `NULL` trên hàng khớp**, thường là khóa chính.

### 5.3. Khi nào dùng nối ngoài trái?

- Hiển thị tất cả khách hàng, kèm đơn nếu có.
- Danh sách tất cả lớp học, kể cả lớp chưa có sinh viên đăng ký.
- Báo cáo các sản phẩm, kể cả sản phẩm chưa bán được.
- Đối chiếu bản ghi chính với dữ liệu bổ sung có thể thiếu.
- Đếm số bản ghi con theo từng bản ghi cha, bao gồm số 0.

## 6. Nối ngoài phải (RIGHT OUTER JOIN)

**Nối ngoài phải** giữ **mọi hàng từ quan hệ bên phải**. Hàng bên phải không khớp được giữ lại với thuộc tính phía trái được bổ sung `NULL`.

Ký hiệu:

```text
R ⟖θ S
```

Về ý nghĩa, có thể chuyển thứ tự bảng để viết bằng `LEFT JOIN`:

```text
R ⟖θ S  tương đương  S ⟕θ R
```

Các tên cột và điều kiện phải được hoán đổi đúng vai trò.

### 6.1. Vì sao dữ liệu có khóa ngoại đôi khi không thấy sự khác biệt?

Trong ví dụ ban đầu, `orders.customer_id` có FK `NOT NULL` tới `customers.customer_id` nên **mọi đơn đều có khách tồn tại**. Viết:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM customers AS c
RIGHT JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

sẽ trả bốn đơn, đều khớp khách. Với dữ liệu hợp lệ và khóa ngoại được thực thi, kết quả ở đây **giống nối trong**. Nhưng điều đó **không biến `RIGHT JOIN` thành `INNER JOIN` nói chung**; chỉ vì dữ liệu và ràng buộc hiện tại không có đơn mồ côi.

### 6.2. Ví dụ riêng để thấy hàng không khớp phía phải

Một hệ có bảng đơn **được nhập từ tệp ngoài**. Dữ liệu chưa được xác thực có thể chứa mã khách không tồn tại; vì vậy bảng nhập tạm không khai báo FK tới `customers`:

```sql
CREATE TABLE imported_orders (
    import_order_id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    source_label VARCHAR(50) NOT NULL
);

INSERT INTO imported_orders
    (import_order_id, customer_id, source_label)
VALUES
    (201, 1, 'ERP'),
    (202, 99, 'ERP');
```

Khách 99 **không tồn tại** trong `customers`. Chạy:

```sql
SELECT
    c.customer_id AS known_customer_id,
    c.full_name,
    x.import_order_id,
    x.customer_id AS imported_customer_id
FROM customers AS c
RIGHT JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY x.import_order_id;
```

Kết quả:

| known_customer_id | full_name | import_order_id | imported_customer_id |
|---:|---|---:|---:|
| 1 | An | 201 | 1 |
| *NULL* | *NULL* | 202 | 99 |

Dòng nhập 202 vẫn được giữ vì thuộc **bên phải**, dù không tìm thấy khách. Đây là cách phát hiện dữ liệu nhập chưa được đối chiếu.

**Không bỏ FK trong bảng giao dịch chính chỉ để cho phép dòng mồ côi.** Bảng `imported_orders` là vùng lưu dữ liệu thô/staging có mục đích kiểm tra trước khi đưa vào bảng chính thức.

## 7. Nối ngoài đầy đủ (FULL OUTER JOIN)

**Nối ngoài đầy đủ** giữ cả:

- Các cặp hàng khớp nhau.
- Mọi hàng trái không khớp, bổ sung `NULL` vào phần phải.
- Mọi hàng phải không khớp, bổ sung `NULL` vào phần trái.

Ký hiệu:

```text
R ⟗θ S
```

### 7.1. Đối chiếu toàn bộ khách với đơn nhập ngoài

Vẫn dùng `customers` và `imported_orders` đã tạo:

```sql
SELECT
    c.customer_id AS known_customer_id,
    c.full_name,
    x.import_order_id,
    x.customer_id AS imported_customer_id
FROM customers AS c
FULL OUTER JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY
    COALESCE(c.customer_id, x.customer_id),
    x.import_order_id;
```

Kết quả:

| known_customer_id | full_name | import_order_id | imported_customer_id |
|---:|---|---:|---:|
| 1 | An | 201 | 1 |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | *NULL* | *NULL* |
| 4 | Dũng | *NULL* | *NULL* |
| *NULL* | *NULL* | 202 | 99 |

Giải thích:

- Khách 1 được ghép với đơn nhập 201.
- Khách 2, 3, 4 không có **đơn trong tệp nhập** (điều này không có nghĩa họ không có đơn ở bảng `orders`).
- Đơn nhập 202 tham chiếu khách 99 mà bảng khách hiện tại chưa biết.

Có thể tạo cột phân loại để phục vụ đối soát:

```sql
SELECT
    COALESCE(c.customer_id, x.customer_id) AS reference_customer_id,
    x.import_order_id,
    CASE
        WHEN c.customer_id IS NULL THEN 'MISSING_CUSTOMER'
        WHEN x.import_order_id IS NULL THEN 'NO_IMPORTED_ORDER'
        ELSE 'MATCHED'
    END AS match_status
FROM customers AS c
FULL JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY reference_customer_id, x.import_order_id;
```

Trong ví dụ, `customers.customer_id` và `imported_orders.import_order_id` đều là khóa chính không nullable, nên điều kiện trong `CASE` phân loại đúng bên nào vắng mặt. Nếu chọn cột nullable để phân loại, có thể nhầm hàng có thật với hàng được bổ sung `NULL`.

### 7.2. Lưu ý hỗ trợ giữa các hệ quản trị

PostgreSQL hỗ trợ `FULL OUTER JOIN`. Một số hệ SQL khác không hỗ trợ trực tiếp hoặc có cú pháp khác; khi cần, có thể tạo kết quả tương đương bằng phép hợp của nối trái và **phần chỉ có ở bên phải**. Phải cẩn thận với cách kết hợp `UNION`/`UNION ALL` để không làm mất hoặc nhân đôi hàng ngoài ý muốn.

## 8. Bán nối (SEMI-JOIN): chỉ cần biết có khớp hay không

**Bán nối trái (left semi-join)** lấy từ `R` **những hàng có ít nhất một hàng phù hợp trong `S`**, nhưng **chỉ giữ các thuộc tính của `R`**.

Một ký hiệu thường dùng:

```text
R ⋉θ S
```

Phát biểu chính xác: “Giữ một hàng của `R` nếu **tồn tại** ít nhất một hàng của `S` thỏa điều kiện `θ` với hàng ấy”.

Trong đại số quan hệ dùng tập hợp, có thể diễn đạt:

```text
R ⋉θ S = π_attributes(R) (R ⋈θ S)
```

Ở đây `π` là phép chiếu trên các thuộc tính của `R`. Với ngữ nghĩa **tập hợp**, chiếu sẽ không giữ các bộ trùng hệt nhau.

### 8.1. Dữ liệu ví dụ: khách đã từng có đơn

Với các bảng ở phần 3:

- An có hai đơn → **được giữ một lần** ở biểu diễn bán nối theo tập hợp.
- Bình không có đơn → **bị loại**.
- Chi có một đơn → **được giữ**.
- Dũng có một đơn → **được giữ**.

Kết quả mong muốn:

| customer_id | full_name |
|---:|---|
| 1 | An |
| 3 | Chi |
| 4 | Dũng |

Không cần lấy `order_id`, `status`, hay nhiều dòng riêng cho nhiều đơn.

### 8.2. SQL thường dùng EXISTS

SQL phổ biến không có từ khóa `LEFT SEMI JOIN` trong cú pháp chuẩn thông dụng; biểu diễn ý nghĩa bán nối bằng `WHERE EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Subquery được gọi là **tương quan (correlated)** vì nó tham chiếu `c.customer_id` từ truy vấn ngoài. Với mỗi hàng khách, câu hỏi logic là: **có tồn tại một đơn phù hợp hay không?**

`SELECT 1` biểu thị rằng **giá trị được chọn trong subquery không quan trọng**: `EXISTS` chỉ xem có hàng nào được trả về. Bộ tối ưu có thể thực thi theo nhiều cách, không nhất thiết chạy lại subquery đầy đủ cho từng hàng.

### 8.3. Vì sao không dùng JOIN rồi DISTINCT theo thói quen?

Có thể viết:

```sql
SELECT DISTINCT c.customer_id, c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

Với khóa chính `customers.customer_id` và dữ liệu hiện có, truy vấn này có **cùng kết quả** như `EXISTS`. Tuy nhiên:

- `JOIN` về logic tạo **mỗi cặp khớp**, rồi `DISTINCT` phải loại trùng.
- `EXISTS` diễn đạt trực tiếp mục tiêu **chỉ kiểm tra sự tồn tại**.
- Bộ tối ưu có thể nhận ra phép toán bán nối ở cả hai cách; **không được khẳng định `EXISTS` luôn nhanh hơn** khi chưa đo.

Với yêu cầu **khách có ít nhất một đơn**, `EXISTS` thường rõ ngữ nghĩa hơn.

### 8.4. Bán nối có thêm điều kiện

Muốn tìm khách có ít nhất một đơn **đã thanh toán**:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Kết quả: **An** và **Chi**. Dũng có đơn nhưng chỉ là `NEW` nên không thỏa điều kiện.

### 8.5. Bán nối phải

**Bán nối phải** giữ các hàng của `S` có ít nhất một hàng phù hợp ở `R`; vai trò hai phía bị đổi. Có thể diễn đạt bằng cách **hoán đổi quan hệ rồi dùng bán nối trái**:

```text
Các hàng S có đối tác R = S ⋉θ R
```

Bán nối không phải là một `LEFT JOIN` “chỉ chọn vài cột”: `LEFT JOIN` vẫn có thể nhân hàng trái khi bên phải có nhiều hàng khớp, còn bán nối chỉ trả lời “hàng trái có đối tác hay không”.

## 9. Phản nối (ANTI-JOIN): tìm hàng không có đối tác

**Phản nối trái (left anti-join)** trả về những hàng của `R` **không khớp với bất kỳ hàng nào ở `S`** theo điều kiện `θ`.

Ký hiệu tùy tài liệu; một ký hiệu hay dùng là:

```text
R ▷θ S
```

Trong đại số quan hệ với ngữ nghĩa tập hợp:

```text
R ▷θ S = R − (R ⋉θ S)
```

Dấu `−` là **phép hiệu tập hợp**: lấy các hàng của `R` rồi bỏ các hàng có ít nhất một đối tác theo điều kiện. Một số giáo trình dùng ký hiệu phản nối khác, nhưng **ngữ nghĩa “không tồn tại đối tác”** không đổi.

### 9.1. Khách chưa từng đặt đơn

Với dữ liệu ví dụ, chỉ có **Bình** không xuất hiện trong `orders`:

| customer_id | full_name |
|---:|---|
| 2 | Bình |

SQL nên viết:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Điểm quan trọng: `NOT EXISTS` phủ định **sự tồn tại của hàng khớp**, không phải phủ định một giá trị trả về từ subquery.

### 9.2. Khách chưa có đơn thanh toán

Câu hỏi khác: “Khách hàng nào **chưa có bất kỳ đơn `PAID` nào**?”. Truy vấn:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Kết quả: **Bình** và **Dũng**.

Dũng **có đơn**, nhưng đơn của Dũng là `NEW`. Vì vậy:

- **Không có đơn nào** → chỉ Bình.
- **Không có đơn đã thanh toán** → Bình và Dũng.

Chọn sai điều kiện nối/sự tồn tại có thể làm kết quả khác nghiệp vụ dù câu SQL vẫn chạy được.

### 9.3. Dùng LEFT JOIN kết hợp IS NULL

Phản nối với điều kiện bằng nhau có thể viết:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Điều kiện `o.order_id IS NULL` ở đây an toàn vì `order_id` là khóa chính và không thể `NULL` trên một hàng đơn thực sự. Từng khách không có đơn tạo một hàng bổ sung `NULL` và được lọc lại.

Nếu muốn **khách chưa có đơn `PAID`**, điều kiện `PAID` phải xác định **thế nào là một đối tác khớp**:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Kết quả: Bình và Dũng. Không nên chuyển `o.status = 'PAID'` xuống `WHERE` trong truy vấn này; nó sẽ thay đổi ý nghĩa một cách căn bản.

**Gợi ý thực hành:** Khi mục tiêu chỉ là tìm “không có bản ghi phù hợp”, `NOT EXISTS` thường dễ đọc và tránh nhiều lỗi do cột kiểm tra nullable hoặc điều kiện `JOIN` phức tạp.

## 10. Vị trí điều kiện: ON khác WHERE trong OUTER JOIN

Với **nối trong**, nhiều điều kiện lọc có thể được chuyển giữa `ON` và `WHERE` mà vẫn giữ kết quả, nếu xét đúng ngữ nghĩa. Nhưng với **nối ngoài**, vị trí điều kiện có thể thay đổi **những hàng được giữ lại**.

### 10.1. Điều kiện nằm trong ON

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | *NULL* | *NULL* |

**Mọi khách vẫn được giữ**, vì `LEFT JOIN` luôn bảo toàn các hàng bên trái. Đơn `NEW` không được coi là khớp theo điều kiện này; Dũng có đơn `NEW` nhưng không có đơn `PAID` nên có hàng bổ sung `NULL`.

### 10.2. Điều kiện nằm trong WHERE

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Kết quả **chỉ còn An và Chi**. Hàng của Bình có `o.status = NULL`; biểu thức `NULL = 'PAID'` trả về **UNKNOWN**, và `WHERE` không giữ kết quả `UNKNOWN`. Hàng của Dũng là đơn `NEW` nên bị loại.

Trong tình huống này, điều kiện `WHERE o.status = 'PAID'` làm truy vấn **mất tính chất giữ tất cả khách bên trái**.

### 10.3. Quy tắc chọn vị trí điều kiện

- Đặt trong **`ON`** nếu điều kiện xác định **hàng bên phải nào đủ tư cách khớp** nhưng vẫn muốn giữ mọi hàng trái.
- Đặt trong **`WHERE`** nếu sau phép nối muốn **lọc các hàng kết quả** theo điều kiện đó, chấp nhận loại một số hàng trái.
- Với phản nối, dùng `NOT EXISTS` để biểu đạt rõ điều kiện “không tồn tại đối tác”; hoặc đặt tất cả điều kiện khớp trong `ON` rồi kiểm tra một cột bên phải không nullable là `NULL`.

Đừng coi `ON` và `WHERE` luôn có thể hoán đổi.

## 11. NULL và logic ba giá trị trong phép nối

SQL sử dụng ba giá trị logic: **TRUE**, **FALSE** và **UNKNOWN**. Trong điều kiện `ON` hoặc `WHERE`, một phép so sánh bằng `NULL` thường cho **UNKNOWN**, không phải TRUE.

```sql
-- Không đúng nếu muốn kiểm tra NULL.
WHERE some_column = NULL

-- Đúng khi muốn kiểm tra NULL.
WHERE some_column IS NULL
```

### 11.1. NULL ở khóa nối có ý nghĩa gì?

Nếu `customer_id` trong một bảng staging có giá trị `NULL`, điều kiện:

```sql
x.customer_id = c.customer_id
```

không trả `TRUE` khi một hoặc cả hai phía là `NULL`. Do đó, hàng ấy được xem là **không khớp** theo điều kiện bằng nhau thông thường.

Với `FULL OUTER JOIN`, một hàng staging có mã khách `NULL` có thể được giữ ở phía phải mà các cột khách không được điền.

Nếu nghiệp vụ thật sự muốn coi hai giá trị `NULL` là “khớp nhau”, PostgreSQL có toán tử `IS NOT DISTINCT FROM`. Tuy nhiên, cần xác định xem giá trị thiếu có thực sự nên được coi là **cùng một khóa** hay không; ghép hai dữ liệu “chưa biết” với nhau thường không có ý nghĩa đúng.

### 11.2. Bẫy NOT IN khi tập bên phải có NULL

So sánh hai cách tìm ID khách **không có trong một tập ID từ nguồn ngoài**.

Giả sử tập bên ngoài là `{1, NULL}`:

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1::BIGINT), (NULL::BIGINT)
)
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT x.customer_id
    FROM imported_customer_ids AS x
)
ORDER BY c.customer_id;
```

Nhiều người kỳ vọng kết quả gồm Bình, Chi, Dũng (ID 2, 3, 4). Nhưng **truy vấn không trả hàng nào** trong trường hợp này:

- Với khách 1: `1 IN (1, NULL)` là TRUE, nên `NOT IN` là FALSE.
- Với khách 2: `2 = 1` là FALSE, nhưng `2 = NULL` là UNKNOWN; tổng điều kiện `IN` không thể xác định FALSE, nên `NOT IN` là UNKNOWN.
- `WHERE` chỉ giữ TRUE, vì vậy các khách 2, 3, 4 cũng bị loại.

Cách viết thể hiện phản nối an toàn và rõ ràng hơn trong trường hợp so khớp bằng khóa là:

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1::BIGINT), (NULL::BIGINT)
)
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM imported_customer_ids AS x
    WHERE x.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: Bình, Chi, Dũng. Hàng `x.customer_id IS NULL` không khớp bằng `=` với ID khách nào và không làm “nhiễm” phép phủ định của sự tồn tại.

Nếu chọn `NOT IN`, cần xác minh rằng **biểu thức phía phải không bao giờ `NULL`** theo lược đồ và điều kiện truy vấn, đồng thời xử lý `NULL` ở phía trái theo nghiệp vụ. Đây là lý do `NOT EXISTS` thường được ưu tiên cho phản nối.

## 12. Bán nối và phản nối khác phép chiếu, DISTINCT và EXCEPT thế nào?

### 12.1. Tập hợp trong đại số quan hệ

Trong **đại số quan hệ cổ điển**, một quan hệ là **tập các bộ (tuple)**: một bộ không xuất hiện nhiều lần. Phép chiếu `π` loại các bộ trùng.

Vì vậy:

```text
R ⋉θ S = π_attrs(R)(R ⋈θ S)
R ▷θ S = R − (R ⋉θ S)
```

là cách diễn đạt chuẩn theo ngữ nghĩa tập hợp. Bán nối trả những bộ trái **có** đối tác, còn phản nối trả những bộ trái **không có** đối tác.

### 12.2. SQL thường dùng đa tập (bag/multiset)

SQL có thể trả các hàng trùng nhau nếu không yêu cầu `DISTINCT`. Ví dụ:

```sql
SELECT c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.full_name;
```

An xuất hiện **hai lần** do có hai đơn.

Nhưng:

```sql
SELECT c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.full_name;
```

An chỉ xuất hiện **một lần trong bộ dữ liệu này**, bởi bảng `customers` có đúng một hàng mang ID 1. `EXISTS` **không nhân bản** hàng bên trái theo số lượng hàng phải khớp.

Nếu bản thân bảng bên trái có nhiều hàng trùng ở những **cột được chọn**, `EXISTS` không tự loại các hàng ấy. Ví dụ hai khách khác ID nhưng cùng tên “An” vẫn có thể tạo hai hàng `full_name = 'An'`. Muốn loại trùng giá trị hiển thị, dùng `DISTINCT` theo yêu cầu báo cáo. Đừng nhầm “một lần cho mỗi hàng trái” với “một lần cho mỗi giá trị tên”.

### 12.3. EXCEPT diễn đạt hiệu tập hợp nhưng cần giữ đúng khóa

SQL hỗ trợ phép hiệu kết quả:

```sql
SELECT c.customer_id
FROM customers AS c

EXCEPT

SELECT o.customer_id
FROM orders AS o;
```

Với các bảng nguồn có FK như ví dụ, kết quả là `2` — ID của Bình. Đây là biểu diễn **phép hiệu trên tập ID**. Nó không tự mang theo `full_name`; có thể kết hợp thêm truy vấn nếu cần.

`EXCEPT` mặc định xử lý theo **tập** (loại trùng), khác với `EXCEPT ALL` được một số hệ hỗ trợ theo đa tập. Nếu so sánh sai tập cột hoặc có giá trị `NULL`, ngữ nghĩa có thể khác với phản nối theo khóa. `NOT EXISTS` thường diễn đạt quan hệ chống khớp tốt hơn khi cần giữ các thuộc tính gốc bên trái và điều kiện tương quan phức tạp.

## 13. Đếm kết quả sau nối ngoài: COUNT(*) và COUNT(cột)

Một báo cáo phổ biến muốn thống kê **số đơn của mỗi khách, kể cả 0**.

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | full_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 0 |
| 3 | Chi | 1 |
| 4 | Dũng | 1 |

**Vì sao dùng `COUNT(o.order_id)` thay vì `COUNT(*)`?**

- `COUNT(*)` đếm **mọi hàng đầu ra**, kể cả hàng được tạo bằng `NULL` do không khớp. Bình sẽ bị đếm thành **1**.
- `COUNT(o.order_id)` chỉ đếm những hàng có `order_id` khác `NULL`; do đây là PK bên phải, kết quả 0 cho khách không có đơn.

Muốn đếm **đơn đã thanh toán** mà vẫn giữ tất cả khách:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả `paid_order_count` lần lượt là **1, 0, 1, 0** cho An, Bình, Chi, Dũng.

Đặt điều kiện `o.status = 'PAID'` trong `ON` giúp giữ cả khách không có đơn `PAID`. Nếu đưa điều kiện này xuống `WHERE`, Bình và Dũng bị loại khỏi báo cáo thay vì hiển thị số 0.

## 14. So sánh tất cả phép nối trên cùng một bộ dữ liệu

| Phép toán | Hàng trái không khớp | Hàng phải không khớp | Hàng trái khớp nhiều hàng phải | Thuộc tính phải trong kết quả? |
|---|---|---|---|---|
| **INNER JOIN** | Loại | Loại | Xuất hiện nhiều cặp | Có, khi được chọn |
| **LEFT OUTER JOIN** | **Giữ**, phần phải `NULL` | Loại | Xuất hiện nhiều cặp | Có, có thể `NULL` |
| **RIGHT OUTER JOIN** | Loại | **Giữ**, phần trái `NULL` | Xuất hiện nhiều cặp | Có |
| **FULL OUTER JOIN** | **Giữ** | **Giữ** | Xuất hiện nhiều cặp | Có, có thể `NULL` |
| **LEFT SEMI-JOIN** | Loại | Không áp dụng | **Không nhân theo số đối tác** | **Không** |
| **LEFT ANTI-JOIN** | **Giữ khi không có đối tác** | Không áp dụng | Nếu có đối tác thì loại | **Không** |

Với dữ liệu khách–đơn ở phần 3:

| Câu hỏi | Phép phù hợp | Kết quả theo khách |
|---|---|---|
| Chỉ xem các cặp khách–đơn có thật | INNER JOIN | An×2, Chi×1, Dũng×1 |
| Xem tất cả khách kèm đơn nếu có | LEFT OUTER JOIN | An×2, Bình×1 rỗng đơn, Chi×1, Dũng×1 |
| Khách có **ít nhất một** đơn | SEMI-JOIN / `EXISTS` | An, Chi, Dũng |
| Khách **không có đơn** | ANTI-JOIN / `NOT EXISTS` | Bình |
| Khách có **ít nhất một đơn PAID** | SEMI-JOIN có điều kiện | An, Chi |
| Khách **không có đơn PAID** | ANTI-JOIN có điều kiện | Bình, Dũng |
| Đối soát cả hai phía của dữ liệu nhập ngoài | FULL OUTER JOIN | Khách chưa có dòng nhập và dòng nhập thiếu khách |

Ký hiệu `An×2` mô tả **hai hàng kết quả tương ứng hai đơn**, không phải hai khách khác nhau.

## 15. Góc nhìn đại số quan hệ: phép kết hợp và phần không khớp

Nối ngoài có thể được hiểu như **nối trong cộng các hàng không khớp được bổ sung giá trị thiếu**. Trong mô hình lý thuyết **mở rộng có đánh dấu giá trị vắng mặt**, ý tưởng của nối ngoài trái là:

```text
LEFT_OUTER(R, S, θ)
  = các cặp khớp của R ⋈θ S
    ∪ các hàng của R không có đối tác S,
      được mở rộng bằng phần thuộc tính S rỗng
```

Nối ngoài phải làm tương tự theo phía phải. Nối ngoài đầy đủ hợp các cặp khớp với **hai phía không khớp**.

Quan trọng: **đại số quan hệ cổ điển không có khái niệm SQL NULL như giá trị thông thường**. Vì vậy outer join thường được xem là **phép mở rộng** của các toán tử cơ bản; không nên coi dấu `NULL` trong bảng SQL là một phần không tranh cãi của mô hình tập hợp thuần túy.

### Nối ngoài không luôn kết hợp tùy ý như nối trong

Với nối trong theo điều kiện phù hợp, có nhiều phép biến đổi đại số giúp bộ tối ưu thay đổi thứ tự nối. Nhưng **nối ngoài sinh ra các hàng bổ sung `NULL`**, nên việc tùy tiện đổi thứ tự nối, đẩy điều kiện lọc hoặc hoán đổi phép nối có thể làm kết quả khác.

Ví dụ câu hỏi “Tất cả khách, kèm các đơn đã thanh toán” khác với “Lấy khách có đơn đã thanh toán”. Việc đưa `status = 'PAID'` từ `ON` sang `WHERE` đã tạo ra đúng sự khác biệt đó.

Đây là lý do đọc kế hoạch thực thi và tối ưu truy vấn phải luôn **giữ nguyên ngữ nghĩa nghiệp vụ**, không chỉ rút ngắn câu SQL.

### Quan hệ giữa bán nối và tối ưu phân tán

Bán nối có thể giúp hệ thống **lọc ứng viên trước khi truyền dữ liệu**. Ví dụ, khi dữ liệu phân tán giữa hai nơi, nếu chỉ muốn biết những mã khách từ `R` có ít nhất một đơn ở `S`, ta có thể dùng tập khóa để giảm lượng hàng cần truyền thay vì đưa toàn bộ dữ liệu đơn về.

Đây là một ý tưởng tối ưu kinh điển, nhưng hiệu quả thực tế còn phụ thuộc độ chọn lọc, kích thước khóa, số vòng trao đổi, mạng và bộ tối ưu của hệ quản trị. **Bán nối không phải lệnh bảo đảm truy vấn phân tán luôn nhanh hơn.**

## 16. Chọn phép nối theo quy tắc nghiệp vụ

Trước khi viết SQL, hãy tự hỏi:

1. **Đối tượng chính của câu hỏi là gì?** Ví dụ danh sách khách hàng hay danh sách đơn?
2. **Có muốn giữ đối tượng không có liên kết không?** Nếu có, xem `LEFT/RIGHT/FULL OUTER JOIN`.
3. **Có cần lấy chi tiết từ bảng bên kia không?** Nếu chỉ cần biết “có/không”, xem `EXISTS`/`NOT EXISTS`.
4. **Một đối tượng có thể khớp nhiều hàng không?** Nếu có, `JOIN` có thể nhân hàng; phải tính đúng tổng và số lượng.
5. **Điều kiện khớp gồm những gì?** Chỉ theo mã khách hay chỉ tính đơn `PAID`, đơn trong khoảng ngày, trạng thái hoạt động?
6. **Có cột `NULL` hoặc dữ liệu staging chưa có FK không?** Cần hiểu cách `NULL` ảnh hưởng tới nối và phép phủ định.
7. **Có cần bảo toàn cả hai phía không?** Đối soát dữ liệu từ hai hệ thường cần `FULL OUTER JOIN` hoặc hai phép phản nối theo hai chiều.
8. **Hệ quản trị hỗ trợ cú pháp nào và bộ tối ưu thực hiện ra sao?** Xác minh đặc điểm của hệ đang dùng thay vì giả định mọi sản phẩm giống nhau.

### Ví dụ chọn nhanh

| Nghiệp vụ | Mẫu SQL thường rõ nghĩa |
|---|---|
| Hiển thị tất cả sản phẩm, kể cả chưa bán | `products LEFT JOIN order_items` |
| Tìm sản phẩm đã từng được bán | `WHERE EXISTS (...)` |
| Tìm sản phẩm chưa từng được bán | `WHERE NOT EXISTS (...)` |
| Tìm phòng ban không có nhân viên | `WHERE NOT EXISTS` từ `departments` sang `employees` |
| Liệt kê nhân viên và quản lý, kể cả người đứng đầu | `employees e LEFT JOIN employees m` |
| Đối chiếu hai danh sách mã từ hệ độc lập | `FULL OUTER JOIN` trên khóa khớp, phân loại các phía thiếu |
| Báo cáo số đơn `PAID` cho mỗi khách kể cả 0 | `LEFT JOIN` với điều kiện `PAID` trong `ON`, dùng `COUNT(o.order_id)` |
| Lấy khách không có đơn trong 30 ngày gần đây | `NOT EXISTS` có điều kiện thời gian trên bảng đơn |

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng `INNER JOIN` khi phải giữ hàng không khớp | Mất khách/sản phẩm chưa có giao dịch | Dùng `LEFT/RIGHT/FULL OUTER JOIN` theo phía cần bảo toàn |
| Nghĩ `LEFT JOIN` luôn ra đúng số hàng bên trái | Có thể đếm thiếu/đếm sai vì một trái khớp nhiều phải | Xét bội số quan hệ, nhóm/đếm trên khóa phù hợp |
| Muốn khách có đơn nhưng dùng `JOIN` và không kiểm soát trùng | Khách có nhiều đơn xuất hiện nhiều lần | Dùng `EXISTS` nếu chỉ cần sự tồn tại |
| Dùng `NOT IN` khi subquery có thể trả `NULL` | Có thể nhận tập kết quả rỗng ngoài ý muốn | Ưu tiên `NOT EXISTS` |
| Dùng `WHERE right.status = 'PAID'` sau `LEFT JOIN` mà vẫn muốn giữ mọi trái | Loại những hàng không có đơn `PAID` | Đặt điều kiện khớp trong `ON` |
| Dùng `WHERE right.note IS NULL` để tìm không khớp | Lấy nhầm hàng khớp nhưng ghi chú trống | Kiểm tra khóa bên phải không nullable hoặc dùng `NOT EXISTS` |
| Dùng `COUNT(*)` để đếm bản ghi con qua `LEFT JOIN` | Hàng con không có vẫn có thể bị đếm là 1 | `COUNT(right.id)` với cột không nullable |
| Nhầm “không có đơn `PAID`” với “không có đơn nào” | Loại sai khách có đơn `NEW` | Đưa điều kiện nghiệp vụ vào biểu thức tồn tại |
| Giả định SQL luôn có ngữ nghĩa tập hợp | Bị bất ngờ bởi hàng trùng do `JOIN` | Phân biệt set với bag và sử dụng `DISTINCT` có chủ đích |
| Coi bảng staging không có FK là thiết kế dữ liệu chính | Có thể đưa bản ghi mồ côi vào giao dịch | Đối soát trước, giữ FK ở bảng chính thức |
| Tối ưu bằng cách đổi thứ tự outer join tùy tiện | Làm biến mất các hàng bổ sung `NULL` | Chứng minh bảo toàn ngữ nghĩa trước khi biến đổi |

## 18. Bài tập vận dụng

### Bài 1. Đếm số hàng của LEFT JOIN

Cho `R` có 3 hàng `A`, `B`, `C`. Trong `S`:

- `A` khớp 2 hàng.
- `B` không khớp hàng nào.
- `C` khớp 3 hàng.

**Hỏi:** `R LEFT JOIN S` có bao nhiêu hàng?

**Đáp án:** **6 hàng**: 2 cho `A`, 1 hàng bổ sung `NULL` cho `B` và 3 cho `C`. Nối ngoài trái không bảo đảm số hàng bằng số hàng bảng trái.

### Bài 2. Dự đoán bán nối và phản nối

Dữ liệu ở phần 3: An có hai đơn, Bình không có đơn, Chi có một đơn `PAID`, Dũng có một đơn `NEW`.

**Yêu cầu:** Nêu kết quả của:

- Bán nối khách với **mọi đơn**.
- Phản nối khách với **mọi đơn**.
- Bán nối khách với **đơn PAID**.
- Phản nối khách với **đơn PAID**.

**Đáp án:** Lần lượt: **{An, Chi, Dũng}**; **{Bình}**; **{An, Chi}**; **{Bình, Dũng}**.

### Bài 3. Sửa truy vấn làm mất khách

Cho:

```sql
SELECT c.customer_id, COUNT(o.order_id)
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id;
```

**Yêu cầu:** Sửa để trả về mọi khách, kể cả khi số đơn đã thanh toán là 0.

**Một đáp án:**

```sql
SELECT c.customer_id, COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Giải thích:** Đưa điều kiện `PAID` vào `ON` và dùng `COUNT(o.order_id)`.

### Bài 4. Tìm phòng chưa có nhân viên

Có `departments(department_id, department_name)` và `employees(employee_id, department_id)`. Viết truy vấn tìm các phòng **chưa có nhân viên**, vẫn giữ tên phòng.

**Một đáp án:**

```sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM employees AS e
    WHERE e.department_id = d.department_id
);
```

Truy vấn thể hiện trực tiếp phản nối trên khóa phòng.

### Bài 5. Giải thích RIGHT JOIN

Bảng khách có ID 1, 2. Bảng nhập ngoài có đơn 201 với mã khách 1 và đơn 202 với mã khách 99. Vì sao:

```sql
customers RIGHT JOIN imported_orders
    ON customers.customer_id = imported_orders.customer_id
```

vẫn chứa đơn 202?

**Đáp án:** Vì `RIGHT JOIN` giữ **mọi hàng từ `imported_orders`**, dù không có hàng khách khớp. Các cột khách ở hàng đơn 202 nhận giá trị bổ sung `NULL`.

### Bài 6. Bẫy NOT IN

Một subquery trả hai giá trị `(1, NULL)`. Biểu thức `customer_id NOT IN (subquery)` sẽ thế nào với `customer_id = 2`?

**Đáp án:** Kết quả biểu thức là **UNKNOWN**, không phải TRUE; `WHERE` loại hàng đó. Với mục tiêu phản nối theo khóa có thể nullable ở nguồn bên phải, dùng `NOT EXISTS` thường an toàn hơn.

### Bài 7. Trắc nghiệm phân biệt phép nối

Muốn lấy **mỗi hàng khách có ít nhất một đơn** nhưng **không cần dữ liệu đơn**, cách nào mô tả trực tiếp nhất?

A. `FULL OUTER JOIN`.

B. `WHERE EXISTS (SELECT 1 FROM orders ... )`.

C. `LEFT JOIN` không điều kiện.

D. `WHERE NOT EXISTS (SELECT 1 FROM orders ... )`.

**Đáp án:** **B**, tương ứng bán nối. **D** tương ứng phản nối; các lựa chọn khác không biểu đạt trực tiếp điều kiện tồn tại.

### Bài 8. Đối soát hai nguồn

Một hệ thống có hai danh sách mã khách:

```text
CRM:      {1, 2, 3}
BILLING:  {1, 3, 5}
```

**Yêu cầu:** Theo phép đối soát đầy đủ, mã nào có ở cả hai bên, chỉ ở CRM và chỉ ở BILLING?

**Đáp án:** **Cả hai: {1, 3}**; **chỉ CRM: {2}**; **chỉ BILLING: {5}**. Có thể thực hiện bằng `FULL OUTER JOIN` và phân loại cột khóa không nullable hoặc bằng hai phép phản nối theo hai chiều kết hợp phép giao.

## 19. Ghi nhớ

- **INNER JOIN** chỉ lấy các cặp khớp; **LEFT/RIGHT/FULL OUTER JOIN** còn giữ hàng không khớp ở một hoặc cả hai phía, bổ sung `NULL` ở phần thiếu trong SQL.
- **SEMI-JOIN** trả các hàng trái **có ít nhất một đối tác**, không nhân theo số hàng phải khớp; trong SQL, `EXISTS` là cách biểu đạt rõ ràng.
- **ANTI-JOIN** trả các hàng trái **không có đối tác**; trong SQL, `NOT EXISTS` thường phù hợp và ít rủi ro hơn `NOT IN` khi có `NULL`.
- Với nối ngoài, điều kiện đặt trong **`ON`** khác điều kiện lọc trong **`WHERE`**. `LEFT JOIN` vẫn có thể loại hàng trái nếu `WHERE` lọc bỏ các hàng bổ sung `NULL`.
- **Đại số quan hệ cổ điển dùng tập hợp**, còn **SQL thường dùng đa tập và logic ba giá trị**. Vì vậy, phải xét bội số kết quả, `NULL` và lựa chọn `COUNT`/`DISTINCT` khi tổng hợp.
- Chọn phép nối từ **câu hỏi nghiệp vụ**: cần chi tiết cặp khớp, cần giữ hàng thiếu, cần kiểm tra có đối tác hay cần tìm đối tượng không có đối tác.

Hiểu đúng nối ngoài, bán nối và phản nối là nền tảng để viết truy vấn chính xác, đối soát dữ liệu, đánh giá toàn vẹn tham chiếu và lựa chọn phương án xử lý hiệu quả trên hệ quản trị cơ sở dữ liệu.

