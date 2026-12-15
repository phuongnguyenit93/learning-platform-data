# Truy vấn con, EXISTS và biểu thức bảng chung (CTE): nhập môn

> **Chương:** Nền tảng SQL  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành dữ liệu.

## 1. Khi một câu hỏi cần kết quả của câu hỏi khác

Một hệ thống bán hàng lưu khách hàng và đơn hàng thành hai bảng riêng. Người quản lý đặt những câu hỏi:

- Đơn hàng **đã thanh toán** nào lớn hơn **giá trị trung bình của các đơn đã thanh toán**?
- Khách hàng nào **có ít nhất một đơn**?
- Khách hàng nào **chưa có đơn hàng nào**?
- Khách hàng nào có **tổng tiền đã thanh toán** từ 200.000 trở lên?
- Làm sao viết báo cáo thành những bước dễ đọc, thay vì một câu SQL dài khó bảo trì?
- Nếu danh sách cần loại trừ chứa `NULL`, vì sao `NOT IN` có thể cho kết quả bất ngờ?

Để trả lời, ta thường phải lấy **một kết quả trung gian** rồi dùng nó cho bước tiếp theo. SQL cung cấp ba nhóm công cụ liên quan:

1. **Truy vấn con (*subquery*)**: câu `SELECT` nằm bên trong một câu SQL khác; có thể trả một giá trị, một cột nhiều hàng hoặc một quan hệ tạm trong truy vấn.
2. **`EXISTS` / `NOT EXISTS`**: kiểm tra **có / không có** hàng thỏa một điều kiện; thường phù hợp để diễn đạt quan hệ tồn tại.
3. **Biểu thức bảng chung (*Common Table Expression*, CTE)**: định nghĩa một kết quả trung gian có tên bằng `WITH` để những bước tiếp theo của **cùng một câu lệnh** tham chiếu.

Ba công cụ này không tự tạo thêm một bảng dữ liệu thường trực. Chúng là cách **diễn đạt truy vấn**: hệ quản trị cơ sở dữ liệu (DBMS) sẽ lập kế hoạch thực thi phù hợp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện và viết truy vấn con trong `SELECT`, `WHERE`, `HAVING` và `FROM`.
2. Phân biệt truy vấn con **độc lập** với truy vấn con **tương quan** (*correlated subquery*).
3. Phân biệt truy vấn con **vô hướng** (*scalar*), truy vấn con một cột nhiều hàng và bảng dẫn xuất (*derived table*).
4. Sử dụng `IN`, `EXISTS` và `NOT EXISTS` đúng ý nghĩa, đặc biệt khi có `NULL`.
5. Giải thích vì sao `EXISTS` không giống một `JOIN` trả ra mọi hàng khớp.
6. Viết CTE bằng `WITH`, ghép nhiều CTE và hiểu phạm vi tên của chúng.
7. Nhận biết cấu trúc một CTE đệ quy bằng `WITH RECURSIVE`.
8. Kiểm thử, đọc kết quả và đánh giá hiệu năng mà không dựa vào những khẳng định tuyệt đối như “`EXISTS` luôn nhanh hơn `IN`”.

## 2. Bộ dữ liệu mẫu: dùng chung cho cả bài

Để các kết quả có thể kiểm tra được, bài sử dụng một bộ dữ liệu PostgreSQL nhỏ. Có bốn khách hàng và năm đơn hàng. Các câu lệnh minh họa dùng cú pháp PostgreSQL; ý tưởng chính áp dụng rộng rãi, nhưng một số hàm và cú pháp có thể khác giữa DBMS.

### 2.1. Tạo bảng khách hàng

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    region_code VARCHAR(10) NOT NULL
);

INSERT INTO customers
    (customer_id, customer_name, region_code)
VALUES
    (1, 'An',   'BAC'),
    (2, 'Bình', 'NAM'),
    (3, 'Chi',  'BAC'),
    (4, 'Dũng', 'NAM');
```

| customer_id | customer_name | region_code |
|---:|---|---|
| 1 | An | BAC |
| 2 | Bình | NAM |
| 3 | Chi | BAC |
| 4 | Dũng | NAM |

### 2.2. Tạo bảng đơn hàng

```sql
CREATE TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED')),
    created_on DATE NOT NULL
);

INSERT INTO sales_orders
    (order_id, customer_id, total_amount, status, created_on)
VALUES
    (101, 1, 120000.00, 'PAID',     DATE '2026-12-01'),
    (102, 1, 220000.00, 'DRAFT',    DATE '2026-12-03'),
    (103, 2,  60000.00, 'PAID',     DATE '2026-12-02'),
    (104, 2, 150000.00, 'PAID',     DATE '2026-12-04'),
    (105, 4,  30000.00, 'CANCELED', DATE '2026-12-05');
```

| order_id | customer_id | total_amount | status | created_on |
|---:|---:|---:|---|---|
| 101 | 1 | 120.000 | PAID | 2026-12-01 |
| 102 | 1 | 220.000 | DRAFT | 2026-12-03 |
| 103 | 2 | 60.000 | PAID | 2026-12-02 |
| 104 | 2 | 150.000 | PAID | 2026-12-04 |
| 105 | 4 | 30.000 | CANCELED | 2026-12-05 |

Từ dữ liệu này:

- **An** có hai đơn, trong đó một đơn `PAID`.
- **Bình** có hai đơn, cả hai `PAID`.
- **Chi** chưa có đơn nào.
- **Dũng** có một đơn `CANCELED` và chưa có đơn `PAID`.

Có **5 đơn** tất cả và **3 đơn PAID**. Trung bình số tiền của ba đơn PAID là \((120000+60000+150000)/3=110000\). Tất cả ví dụ sau dùng chính những dữ liệu này, trừ khi nói rõ đang tạo bảng khác để minh họa.

### 2.3. Hãy xác định đơn vị kết quả trước khi truy vấn

Một hàng kết quả có thể đại diện cho:

- **Một đơn hàng**, ví dụ tìm những đơn lớn hơn trung bình.
- **Một khách hàng**, ví dụ tìm khách có ít nhất một đơn đã thanh toán.
- **Một nhóm khách hàng**, ví dụ tổng tiền theo từng khách.
- **Một giá trị chung**, ví dụ trung bình đơn đã thanh toán.

Việc xác định đúng **đơn vị kết quả (*grain*)** tránh lỗi sinh nhiều hàng ngoài dự kiến khi thay truy vấn con bằng `JOIN`.

## 3. Truy vấn con là gì?

**Truy vấn con** là một biểu thức truy vấn nằm trong một câu SQL bao ngoài. Ở mức cơ bản, nó thường được viết trong ngoặc đơn:

```sql
SELECT ...
FROM ...
WHERE some_column > (
    SELECT ...
    FROM ...
);
```

Truy vấn ở **bên trong** tạo ra giá trị hoặc tập giá trị để truy vấn **bên ngoài** sử dụng. Tùy vị trí và toán tử, kết quả của truy vấn con có thể được xem là:

| Loại kết quả | Ví dụ vị trí | Dùng để làm gì? |
|---|---|---|
| **Một giá trị** (*scalar subquery*) | `SELECT`, so sánh trong `WHERE` | So sánh một số với mức trung bình |
| **Một cột nhiều hàng** | `IN (SELECT ...)` | Kiểm tra một giá trị có thuộc tập không |
| **Nhiều cột/nhiều hàng** | `FROM (SELECT ...) AS x` | Tạo bảng dẫn xuất để nối/lọc/tổng hợp tiếp |
| **Sự tồn tại của hàng** | `EXISTS (SELECT ...)` | Kiểm tra có ít nhất một hàng thỏa điều kiện |

Truy vấn con có thể **độc lập** (không dùng cột của truy vấn ngoài) hoặc **tương quan** (có tham chiếu đến cột của truy vấn ngoài). Cần phân biệt hai khía cạnh này: một truy vấn con `EXISTS` thường là tương quan, nhưng không phải mọi truy vấn con tương quan đều dùng `EXISTS`.

### 3.1. Cách đọc theo thứ tự logic

Với ví dụ:

```sql
SELECT order_id, total_amount
FROM sales_orders
WHERE total_amount > (
    SELECT AVG(total_amount)
    FROM sales_orders
    WHERE status = 'PAID'
);
```

Ta đọc về mặt **ngữ nghĩa**:

1. Truy vấn con xác định trung bình tiền của các đơn PAID, bằng **110.000**.
2. Truy vấn ngoài chọn những đơn có `total_amount > 110000`.
3. Kết quả gồm các đơn **101, 102, 104**; đơn 102 vẫn xuất hiện vì truy vấn **ngoài** chưa lọc `status = 'PAID'`.

Điều này không có nghĩa DBMS luôn thực thi truy vấn con trước theo đúng trình tự mô tả. Trình tối ưu có thể biến đổi kế hoạch nếu kết quả tương đương.

### 3.2. Hai bộ lọc ở hai cấp là hai trách nhiệm khác nhau

Muốn tìm **chính các đơn PAID** lớn hơn **trung bình đơn PAID**:

```sql
SELECT order_id, total_amount
FROM sales_orders
WHERE status = 'PAID'
  AND total_amount > (
      SELECT AVG(total_amount)
      FROM sales_orders
      WHERE status = 'PAID'
  )
ORDER BY order_id;
```

Kết quả chỉ còn **101 (120.000)** và **104 (150.000)**.

Đừng nhầm bộ lọc trong truy vấn con đã tự động áp dụng cho truy vấn ngoài. Phải xác định phạm vi của mỗi điều kiện.

## 4. Truy vấn con vô hướng (*scalar subquery*)

Một truy vấn con vô hướng phải có **đúng một cột** và được dùng ở nơi cần **một giá trị**.

```sql
SELECT
    order_id,
    total_amount,
    (SELECT AVG(total_amount)
     FROM sales_orders
     WHERE status = 'PAID') AS average_paid_amount
FROM sales_orders
ORDER BY order_id;
```

Trên dữ liệu mẫu, mỗi hàng sẽ hiển thị cùng `average_paid_amount = 110000`. Đây là một ví dụ truy vấn con trong danh sách `SELECT`.

### 4.1. Điều gì xảy ra nếu truy vấn con trả nhiều hàng?

Ví dụ không hợp lệ cho ngữ cảnh vô hướng:

```sql
-- PostgreSQL: lỗi vì truy vấn con trả nhiều hơn một hàng.
SELECT order_id
FROM sales_orders
WHERE total_amount = (
    SELECT total_amount
    FROM sales_orders
    WHERE status = 'PAID'
);
```

Có **ba** đơn PAID, nên truy vấn con trả ba giá trị `120000`, `60000`, `150000`. Trong PostgreSQL, biểu thức `= (subquery)` dạng vô hướng yêu cầu tối đa một hàng; nhiều hàng gây lỗi, không phải “lấy ngẫu nhiên một hàng”.

Cách sửa tùy câu hỏi:

- **So với một số tổng hợp:** dùng `AVG`, `MIN`, `MAX` nếu hợp ngữ nghĩa.
- **So với một tập giá trị:** dùng `IN (SELECT ...)` hoặc `EXISTS`.
- **Chọn một hàng theo tiêu chí rõ:** dùng thứ tự xác định và giới hạn số hàng theo cú pháp DBMS.

Không nên tự thêm `LIMIT 1` chỉ để làm hết lỗi nếu không biết **hàng nào** mới đúng nghiệp vụ.

### 4.2. Nếu truy vấn con trả 0 hàng?

Theo ngữ nghĩa SQL chuẩn thường gặp, một truy vấn con vô hướng không trả hàng được xem như giá trị `NULL`. Ví dụ:

```sql
SELECT
    (SELECT total_amount
     FROM sales_orders
     WHERE order_id = -999) AS missing_amount;
```

Kết quả `missing_amount = NULL`. Nếu đem so `total_amount > NULL`, kết quả là **UNKNOWN** và hàng không được `WHERE` giữ lại.

**Phân biệt:** một truy vấn tổng hợp không có `GROUP BY` như `SELECT COUNT(*) FROM ... WHERE ...` vẫn trả **một hàng** với `COUNT(*) = 0` khi không có dữ liệu khớp. Với `AVG(...)`, một hàng vẫn được trả nhưng giá trị tổng hợp thường là `NULL` khi không có giá trị đầu vào khác NULL.

### 4.3. Giá trị vô hướng trong mệnh đề WHERE

Ví dụ lấy đơn PAID lớn hơn trung bình:

```sql
SELECT o.order_id, o.total_amount
FROM sales_orders AS o
WHERE o.status = 'PAID'
  AND o.total_amount > (
      SELECT AVG(x.total_amount)
      FROM sales_orders AS x
      WHERE x.status = 'PAID'
  )
ORDER BY o.order_id;
```

Ở đây truy vấn con **không tham chiếu cột của `o`**. Ta gọi nó là truy vấn con **độc lập** (*uncorrelated subquery*).

## 5. Truy vấn con một cột nhiều hàng với IN

Khi một truy vấn con trả **một tập giá trị** cùng kiểu phù hợp, ta có thể dùng `IN` để kiểm tra thành viên.

Câu hỏi: **khách hàng nào đã có ít nhất một đơn PAID?**

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM sales_orders AS o
    WHERE o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Truy vấn con tạo các mã khách **1, 2, 2**. Dù mã 2 xuất hiện hai lần, điều kiện `IN` chỉ kiểm tra mã của mỗi khách có thuộc tập giá trị không; nó **không nhân hàng của customers theo số lần mã được trả về**.

Kết quả:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 2 | Bình |

### 5.1. IN khác với JOIN ở số hàng trả về

Nếu viết equijoin trực tiếp:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
JOIN sales_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Kết quả có **3 hàng**: An một lần, Bình hai lần. Vì Bình có **hai đơn PAID**, JOIN tạo hai cặp bộ; `IN` chỉ kiểm tra một giá trị của khách có nằm trong tập mã hay không.

Nếu câu hỏi là **“khách hàng nào?”** và chỉ muốn một hàng mỗi khách, `IN`, `EXISTS` hoặc `JOIN` với cách xử lý tập kết quả phù hợp sẽ rõ hơn. Đừng mặc nhiên dùng `JOIN` rồi thêm `DISTINCT` mà không xác định đơn vị kết quả.

### 5.2. Không cần DISTINCT trong truy vấn con chỉ để IN hoạt động

```sql
SELECT customer_id
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM sales_orders
    WHERE status = 'PAID'
);
```

Truy vấn con có thể trả lặp mã 2; ý nghĩa “có nằm trong tập hay không” không thay đổi. Bộ tối ưu có thể xử lý tương ứng. Có thể dùng `DISTINCT` khi cần vì lý do khác, nhưng nó **không phải điều kiện bắt buộc** để `IN` đúng.

### 5.3. Chỉ dùng IN khi ngữ nghĩa là kiểm tra thành viên

Ví dụ “lấy các khách có đơn PAID” phù hợp với `IN`. Nhưng khi muốn lấy **tổng tiền của từng đơn**, chỉ `IN` không đủ: cần truy vấn trực tiếp bảng đơn hoặc `JOIN` để lấy các cột tương ứng.

## 6. EXISTS: điều quan trọng là có ít nhất một hàng

`EXISTS (subquery)` là một **biểu thức điều kiện** trả:

- **TRUE** nếu truy vấn con có ít nhất một hàng.
- **FALSE** nếu truy vấn con không có hàng nào.

`EXISTS` không trả giá trị của những cột được chọn và **không có trạng thái UNKNOWN** chỉ do tập kết quả trống hoặc chứa `NULL`. Các điều kiện **bên trong** truy vấn con vẫn tuân logic ba giá trị của SQL.

### 6.1. Viết EXISTS để tìm khách đã có đơn PAID

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Kết quả vẫn là **An (1)** và **Bình (2)**.

Cách đọc:

> Giữ khách hàng `c` nếu **tồn tại ít nhất một** đơn `o` sao cho mã khách của đơn bằng mã của khách hàng đó và trạng thái là PAID.

Đây là một **truy vấn con tương quan** vì `o.customer_id = c.customer_id` tham chiếu cột `c.customer_id` của truy vấn ngoài.

### 6.2. Vì sao trong EXISTS thường SELECT 1?

Trong ví dụ:

```sql
EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

giá trị `1` **không phải** mã đơn và không có nghĩa hệ quản trị phải trả số 1. Nó chỉ là một cách diễn đạt rằng **các cột cụ thể không quan trọng**; chỉ sự tồn tại của hàng mới quan trọng.

Trong nhiều ngữ cảnh, `SELECT *` hoặc `SELECT NULL` cũng có cùng ý nghĩa tồn tại:

```sql
-- PostgreSQL: EXISTS là TRUE dù biểu thức được SELECT là NULL,
-- miễn truy vấn bên trong thật sự có ít nhất một hàng.
SELECT EXISTS (
    SELECT NULL
    FROM sales_orders
    WHERE order_id = 101
) AS order_exists;
```

Kết quả: `TRUE`. Một số cú pháp đặc biệt của truy vấn con có thể áp đặt yêu cầu lên danh sách SELECT; ở mức nhập môn, `SELECT 1` là cách viết quen thuộc, dễ đọc.

### 6.3. EXISTS không yêu cầu lấy toàn bộ cột của bảng bên trong

Nếu mục tiêu là “có đơn hay không”, ta **không cần** mang `order_id`, `total_amount` hoặc `status` của mọi đơn lên kết quả. `EXISTS` giúp diễn đạt đúng mục đích **kiểm tra sự tồn tại**, giống ý tưởng *semi-join* trong lý thuyết truy vấn.

Một số DBMS có thể dùng kế hoạch *semi join* hoặc biến đổi tương đương. Tuy nhiên, **không nên khẳng định DBMS sẽ chạy một truy vấn con vật lý riêng cho từng khách** hoặc luôn dừng đọc sớm theo cách ta tưởng tượng: cách thực thi do trình tối ưu quyết định.

## 7. NOT EXISTS: tìm những đối tượng không có hàng liên quan

`NOT EXISTS` là phép phủ định của kiểm tra tồn tại: trả TRUE khi truy vấn con **không có hàng** thỏa điều kiện.

### 7.1. Khách hàng chưa từng có đơn nào

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **Chi (3)**. Dũng không có đơn PAID, nhưng vẫn có **đơn CANCELED 105**, nên không thuộc kết quả của câu hỏi “chưa từng có đơn”.

### 7.2. Khách hàng chưa có đơn PAID

Chỉ thay đổi điều kiện bên trong:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Kết quả: **Chi (3)** và **Dũng (4)**.

Điểm khác biệt nằm ở **định nghĩa hàng liên quan**:

- `NOT EXISTS` với mọi đơn → khách **chưa có bất kỳ đơn nào**.
- `NOT EXISTS` chỉ với `PAID` → khách **chưa có đơn đã thanh toán**.

### 7.3. Cách đọc NOT EXISTS để không nhầm phủ định

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
```

Không nên đọc thành “tồn tại đơn không PAID”. Câu SQL này nghĩa là:

> **Không tồn tại bất kỳ đơn nào PAID của khách này.**

Hai câu khác nhau:

- **Không có đơn PAID**: đúng với Chi và Dũng.
- **Có đơn không PAID**: đúng với An (DRAFT) và Dũng (CANCELED), không đúng với Chi.

Phân biệt phủ định **trước EXISTS** và phủ định **trong điều kiện** là điểm quan trọng để tránh lỗi logic.

## 8. Bẫy NULL của NOT IN và cách dùng NOT EXISTS

Một trong những lỗi SQL thường gặp nhất là dùng `NOT IN` trên một danh sách có `NULL`. Trong SQL, các phép so sánh thông thường với `NULL` cho kết quả `UNKNOWN`.

Để minh họa, tạo một bảng loại trừ độc lập:

```sql
CREATE TABLE campaign_exclusions (
    customer_id INTEGER,
    reason VARCHAR(100) NOT NULL
);

INSERT INTO campaign_exclusions (customer_id, reason)
VALUES
    (2,    'Không gửi chiến dịch'),
    (NULL, 'Chưa xác định khách hàng');
```

**Giả định:** `customer_id` nullable nhằm minh họa dữ liệu thiếu. Trong thiết kế thật, nếu mỗi dòng loại trừ bắt buộc liên quan một khách hàng xác định, nên cân nhắc `NOT NULL` và FK theo nghiệp vụ.

### 8.1. NOT IN có NULL

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT e.customer_id
    FROM campaign_exclusions AS e
)
ORDER BY c.customer_id;
```

Với dữ liệu mẫu, truy vấn **không trả hàng nào**.

Vì sao?

- Với khách Bình (ID 2), danh sách có mã 2; `2 NOT IN (2, NULL)` là FALSE.
- Với khách An (ID 1), không khớp 2, nhưng chưa thể quyết định phép so sánh với phần tử `NULL`; `1 NOT IN (2, NULL)` là UNKNOWN.
- Tương tự Chi (3), Dũng (4) cũng cho UNKNOWN.
- `WHERE` chỉ giữ hàng có điều kiện TRUE; nó loại cả FALSE lẫn UNKNOWN.

Không phải DBMS “bỏ quên” các khách còn lại. Truy vấn đang có ngữ nghĩa ba giá trị không giống trực giác “mã không nằm trong danh sách những số tôi nhìn thấy”.

### 8.2. NOT EXISTS tránh vấn đề NULL trong bảng phụ

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM campaign_exclusions AS e
    WHERE e.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **An (1), Chi (3), Dũng (4)**.

Dòng `e.customer_id = NULL` không khớp với ID đã biết của khách nào, nên không thể tạo một hàng thỏa điều kiện `e.customer_id = c.customer_id`. `EXISTS` trả FALSE nếu không có hàng khớp và `NOT EXISTS` đảo kết quả thành TRUE.

### 8.3. Nếu vẫn muốn dùng NOT IN

Vì `customers.customer_id` là khóa chính không `NULL`, ta có thể loại `NULL` khỏi truy vấn con:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT e.customer_id
    FROM campaign_exclusions AS e
    WHERE e.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

Kết quả cũng là **1, 3, 4**.

Nhưng khi **cột bên trái cũng nullable**, hoặc phạm vi “không có hàng liên quan” phức tạp, cần suy luận lại ngữ nghĩa. `NOT EXISTS` thường diễn đạt trực tiếp hơn câu hỏi **không tồn tại bản ghi phù hợp**. Không nên biến nó thành tuyên bố “`NOT EXISTS` luôn nhanh hơn mọi dạng `NOT IN`”; hiệu năng là vấn đề riêng.

### 8.4. Bảng chân trị tóm tắt

| Biểu thức | Kết quả logic |
|---|---|
| `1 IN (1, NULL)` | TRUE |
| `3 IN (1, NULL)` | UNKNOWN |
| `1 NOT IN (1, NULL)` | FALSE |
| `3 NOT IN (1, NULL)` | UNKNOWN |
| `EXISTS (SELECT 1 WHERE 1 = 1)` | TRUE |
| `EXISTS (SELECT 1 WHERE 1 = 2)` | FALSE |
| `NOT EXISTS (SELECT 1 WHERE 1 = 2)` | TRUE |

Bảng trên dùng cách viết theo ngữ nghĩa PostgreSQL. Với các câu `SELECT` không có `FROM`, một số DBMS yêu cầu cú pháp riêng, nhưng quy tắc nền tảng của `EXISTS`, `NOT EXISTS` và logic ba giá trị vẫn cần được hiểu.

## 9. Truy vấn con tương quan (*correlated subquery*)

Một truy vấn con tương quan dùng **ít nhất một tham chiếu tới truy vấn ngoài**. Ví dụ:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM sales_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | customer_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 2 |
| 3 | Chi | 0 |
| 4 | Dũng | 1 |

Truy vấn con dùng `c.customer_id` từ truy vấn ngoài, nên kết quả đếm phụ thuộc khách hàng đang được xét về mặt **ngữ nghĩa**.

### 9.1. Phạm vi bí danh và cách đọc

- `c` là bí danh khách hàng của truy vấn ngoài.
- `o` là bí danh đơn hàng chỉ có hiệu lực trong truy vấn con.
- `o.customer_id = c.customer_id` là **điều kiện tương quan**.
- `COUNT(*)` không có `GROUP BY` trả **một hàng chứa số đếm**, kể cả 0.

Đặt bí danh khác nhau ở mỗi cấp giúp tránh lỗi tham chiếu nhầm. Không nên cố tình dùng cùng bí danh `o` ở cả truy vấn ngoài và truy vấn con nếu có thể làm câu SQL khó đọc.

### 9.2. Tìm đơn lớn hơn trung bình của chính khách hàng đó

```sql
SELECT o.order_id, o.customer_id, o.total_amount
FROM sales_orders AS o
WHERE o.total_amount > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
    WHERE x.customer_id = o.customer_id
)
ORDER BY o.order_id;
```

Phân tích theo từng khách hàng:

- An: hai đơn 120.000 và 220.000; trung bình **170.000** → đơn **102** lớn hơn trung bình.
- Bình: hai đơn 60.000 và 150.000; trung bình **105.000** → đơn **104** lớn hơn trung bình.
- Dũng: chỉ một đơn 30.000; trung bình cũng 30.000 → không lớn hơn.
- Chi không có đơn, nên không có hàng bên ngoài để xét.

Kết quả: **order_id 102 và 104**.

Ở đây truy vấn con không thể được hiểu như một mức trung bình chung **duy nhất** cho mọi khách, vì nó tham chiếu `o.customer_id` của hàng đang xét. Trình tối ưu vẫn có thể biến đổi sang kế hoạch tính/tổng hợp theo nhóm nếu thấy phù hợp.

### 9.3. Correlated không đồng nghĩa chậm trong mọi trường hợp

Cách viết tương quan **có thể** tạo nhiều lần tra cứu hoặc phép tính trong một số kế hoạch; nhưng DBMS hiện đại có thể biến đổi sang semi-join, anti-join hoặc các kế hoạch khác tùy truy vấn. Đánh giá hiệu năng phải dựa trên dữ liệu, chỉ mục và `EXPLAIN`, không chỉ dựa vào việc có tham chiếu cột ngoài.

## 10. Truy vấn con trong FROM: bảng dẫn xuất (*derived table*)

Một truy vấn con trong `FROM` được đối xử như một nguồn hàng có các cột đầu ra. Thường cần đặt **bí danh** để tham chiếu dễ dàng và tương thích giữa DBMS.

Ví dụ đếm số đơn của mỗi khách trong một kết quả trung gian:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(s.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM sales_orders
    GROUP BY customer_id
) AS s
    ON s.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Kết quả **2, 2, 0, 1** cho An, Bình, Chi, Dũng.

### 10.1. Vì sao dùng LEFT JOIN và COALESCE?

Bảng dẫn xuất `s` chỉ có hàng cho khách **đang có đơn**: mã 1, 2 và 4. Chi (ID 3) không xuất hiện trong `s`.

- `LEFT JOIN` giúp giữ mọi hàng `customers`.
- Với Chi, các cột của `s` có giá trị `NULL` ở kết quả nối ngoài.
- `COALESCE(s.order_count, 0)` hiển thị 0 theo quy tắc “không có đơn thì số đếm bằng 0”.

Nếu dùng `INNER JOIN` thay cho `LEFT JOIN`, Chi sẽ biến mất khỏi kết quả — điều đó có thể đúng hoặc sai tùy yêu cầu báo cáo.

### 10.2. Bảng dẫn xuất khác gì bảng vật lý?

`(SELECT ... GROUP BY ...) AS s` là **nguồn tạm trong câu SQL hiện tại**, không phải lệnh `CREATE TABLE`. Nó không có vòng đời dữ liệu độc lập sau câu lệnh. Bộ tối ưu có thể thực hiện các bước tính theo kế hoạch phù hợp; không nhất thiết vật lý hóa toàn bộ bảng dẫn xuất.

### 10.3. Khi nào nên dùng derived table?

- Cần tổng hợp trước rồi nối để tránh nhân số dòng.
- Cần đặt tên cho các cột tính toán.
- Cần giới hạn một tầng kết quả trước khi lọc/tổng hợp tiếp.
- Muốn làm rõ “mỗi hàng kết quả trung gian đại diện cho gì”.

Khi các tầng lồng nhau quá sâu, CTE có tên thường làm SQL dễ đọc hơn.

## 11. Truy vấn con trong HAVING

`HAVING` lọc **nhóm** sau `GROUP BY` theo ngữ nghĩa truy vấn. Truy vấn con có thể cung cấp một ngưỡng chung để so sánh với giá trị tổng hợp của từng nhóm.

Câu hỏi: khách hàng nào có **tổng giá trị tất cả đơn**, không phân biệt trạng thái, lớn hơn **giá trị trung bình một đơn**?

```sql
SELECT
    o.customer_id,
    SUM(o.total_amount) AS customer_total
FROM sales_orders AS o
GROUP BY o.customer_id
HAVING SUM(o.total_amount) > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
)
ORDER BY o.customer_id;
```

Tổng tất cả năm đơn là 580.000, nên **trung bình một đơn** là 116.000. Tổng theo khách:

- An: 120.000 + 220.000 = **340.000**.
- Bình: 60.000 + 150.000 = **210.000**.
- Dũng: 30.000.
- Chi không có đơn nên **không có nhóm** trong truy vấn này.

Kết quả: **khách 1 và 2**.

Đừng nhầm **trung bình theo đơn** (116.000) với **trung bình tổng theo khách hàng**. Hai chỉ tiêu có cách nhóm và đơn vị khác nhau.

### 11.1. Khi nào lọc WHERE, khi nào lọc HAVING?

- `WHERE` lọc các hàng đầu vào **trước bước tổng hợp logic**.
- `HAVING` lọc các nhóm **sau khi tổng hợp logic**.

Nếu chỉ tính các đơn PAID, cần đưa `WHERE o.status = 'PAID'` vào truy vấn ngoài, và xem có cần điều chỉnh định nghĩa ngưỡng trong truy vấn con hay không.

Ví dụ không có `GROUP BY` nhưng có hàm tổng hợp vẫn có thể có `HAVING` tùy DBMS và cú pháp; ở mức nhập môn nên nắm chắc mô hình nhóm thông thường trước.

## 12. CTE là gì? Đặt tên cho một bước truy vấn

**Common Table Expression (CTE)** là một biểu thức truy vấn có tên, thường viết ở đầu câu lệnh bằng `WITH`:

```sql
WITH some_name AS (
    SELECT ...
)
SELECT ...
FROM some_name;
```

Có thể hiểu CTE như một **bước có tên** trong quá trình diễn đạt câu hỏi. Tên đó có hiệu lực **trong phạm vi câu lệnh chứa WITH**; không tự tạo bảng thường trực.

CTE giúp:

1. Chia một truy vấn lớn thành các bước có ý nghĩa rõ ràng.
2. Đặt tên cho tập đầu vào đã lọc hoặc đã tổng hợp.
3. Tránh phải đọc nhiều lớp ngoặc của bảng dẫn xuất lồng nhau.
4. Dùng lại một kết quả trung gian bằng tên trong câu lệnh nếu hợp ngữ nghĩa.
5. Viết truy vấn đệ quy ở DBMS có hỗ trợ.

**CTE không tự đồng nghĩa với cache nhanh, bảng tạm vật lý hay cơ chế tăng hiệu năng.** Cách tối ưu, inline/materialize phụ thuộc DBMS, phiên bản và hình dạng truy vấn.

### 12.1. CTE đơn giản: đơn hàng PAID

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT order_id, customer_id, total_amount
FROM paid_orders
ORDER BY order_id;
```

Kết quả: đơn **101, 103, 104**.

Đọc theo hai bước:

1. `paid_orders` là tập các đơn có trạng thái PAID.
2. Truy vấn cuối trả các cột cần thiết từ tập đó.

CTE này không làm một việc mà SQL không thể viết bằng `WHERE status='PAID'` trực tiếp. Giá trị của nó nằm ở **tổ chức logic** khi câu hỏi lớn hơn.

### 12.2. CTE có thể có tên cột tường minh

```sql
WITH paid_stats(paid_order_count, paid_total) AS (
    SELECT COUNT(*), COALESCE(SUM(total_amount), 0)
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT paid_order_count, paid_total
FROM paid_stats;
```

Kết quả: **paid_order_count = 3**, **paid_total = 330000**.

Danh sách tên cột sau `paid_stats(...)` hữu ích khi muốn đặt tên kết quả tập trung. Nếu không khai báo danh sách đó, ta thường dùng alias cho các biểu thức trong `SELECT` của CTE.

## 13. Ghép nhiều CTE thành một luồng phân tích dễ đọc

Câu hỏi: với **mọi khách hàng**, hiển thị **số đơn PAID** và **tổng tiền PAID**; khách chưa có đơn PAID phải hiện 0.

Ta chia thành hai CTE:

```sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM sales_orders
    WHERE status = 'PAID'
),
paid_by_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS paid_total
    FROM paid_orders
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(p.paid_order_count, 0) AS paid_order_count,
    COALESCE(p.paid_total, 0) AS paid_total
FROM customers AS c
LEFT JOIN paid_by_customer AS p
       ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | customer_name | paid_order_count | paid_total |
|---:|---|---:|---:|
| 1 | An | 1 | 120.000 |
| 2 | Bình | 2 | 210.000 |
| 3 | Chi | 0 | 0 |
| 4 | Dũng | 0 | 0 |

### 13.1. Vai trò của từng bước

- **`paid_orders`:** chỉ giữ đơn đã thanh toán và các cột cần dùng.
- **`paid_by_customer`:** tổng hợp theo mã khách, mỗi mã khách có đơn PAID tạo **một hàng**.
- **Truy vấn cuối:** lấy bảng khách hàng làm tập nền, `LEFT JOIN` tổng hợp và chuyển `NULL` thành 0 theo định nghĩa báo cáo.

Điều kiện `status = 'PAID'` chỉ xuất hiện tại bước đầu; các bước tiếp theo dùng đúng tập đã được đặt tên.

### 13.2. Thứ tự khai báo và sự phụ thuộc

Trong CTE **không đệ quy**, một CTE thường có thể tham chiếu đến CTE được khai báo **trước** nó. Trong ví dụ, `paid_by_customer` có thể đọc `paid_orders`.

Không được tưởng rằng các CTE đã khai báo có vòng đời toàn phiên làm việc. Câu SQL sau không thể tự đọc `paid_orders` nếu câu đó không định nghĩa lại tên hoặc dùng một đối tượng thật cùng tên.

### 13.3. Dùng bảng dẫn xuất hay CTE?

Hai cách có thể biểu đạt cùng phép biến đổi. Với truy vấn đơn giản, bảng dẫn xuất trong `FROM` có thể đủ ngắn; với nhiều bước tính có tên và quan hệ phụ thuộc, `WITH` thường dễ kiểm tra hơn. Chọn cách viết làm **ý định rõ** và **hiệu năng đo được** tốt, không dựa trên khẩu hiệu.

## 14. CTE và phép tổng hợp: tránh nhân bản dữ liệu sau JOIN

Một lỗi thường gặp là nối nhiều quan hệ **một–nhiều**, rồi `SUM` bị nhân bởi các cặp ghép. CTE có thể giúp xác định **đúng đơn vị dữ liệu** trước khi nối.

Giả sử hệ mở rộng có bảng đơn hàng, dòng chi tiết và các sự kiện thanh toán. Nếu mỗi đơn có ba dòng và hai sự kiện, JOIN thẳng hai bảng con có thể tạo **3 × 2 = 6 hàng** cho một đơn. Khi đó cộng `line_amount` trên kết quả JOIN có nguy cơ đếm gấp đôi.

Một hướng biểu đạt đúng ý tưởng:

```sql
-- Ví dụ thiết kế khái niệm: order_items và payment_events
-- phải tồn tại trong hệ có lược đồ tương ứng.
WITH item_totals AS (
    SELECT order_id, SUM(line_amount) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(paid_amount) AS paid_total
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM sales_orders AS o
LEFT JOIN item_totals AS i ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p ON p.order_id = o.order_id;
```

**Lưu ý:** đoạn này minh họa kiến trúc truy vấn khi có thêm hai bảng, không phải câu chạy ngay trên dataset nhỏ của mục 2. Cả `item_totals` và `payment_totals` được tổng hợp **một hàng mỗi đơn**, rồi mới nối, nên tránh nhân các dòng từ hai bảng một–nhiều.

### 14.1. Không phải cứ dùng CTE là tự loại trùng

Nếu CTE trả nhiều hàng cho cùng `order_id`, JOIN tiếp vẫn có thể sinh nhiều hàng. Điều quan trọng là **grain** và **khóa của kết quả trung gian**, không phải riêng sự xuất hiện của từ `WITH`.

### 14.2. CTE giúp kiểm tra các bước độc lập

Khi gỡ lỗi, có thể chạy riêng phần `SELECT` của một CTE, kiểm tra số hàng và giá trị tổng hợp; sau đó mới ghép vào toàn truy vấn. Cách làm này hữu ích cho truy vấn báo cáo nhiều tầng, miễn kết quả kiểm tra cùng trạng thái dữ liệu với câu truy vấn cuối.

## 15. CTE kết hợp EXISTS và NOT EXISTS

CTE và `EXISTS` không cạnh tranh nhau. CTE **đặt tên nguồn dữ liệu**, còn `EXISTS` **kiểm tra sự tồn tại** từ nguồn đó.

Ví dụ: tìm khách hàng **chưa có đơn PAID**, nhưng định nghĩa danh sách PAID chỉ một lần:

```sql
WITH paid_orders AS (
    SELECT customer_id, order_id
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM paid_orders AS p
    WHERE p.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **Chi (3)** và **Dũng (4)**.

Ở đây:

- `paid_orders` là CTE không đệ quy.
- Truy vấn con trong `NOT EXISTS` là **tương quan** vì tham chiếu `c.customer_id`.
- `NOT EXISTS` kiểm tra không có hàng PAID phù hợp trong CTE.

CTE không làm `NOT EXISTS` tự trở thành một phép kiểm tra khác. Nó chỉ giúp tách nguồn dữ liệu khỏi câu hỏi cuối.

### 15.1. Muốn “tất cả đơn đã thanh toán” phải cẩn thận với tập rỗng

Yêu cầu: **khách hàng có đơn hàng và tất cả các đơn của họ đều PAID**.

Ta có thể diễn đạt:

1. **Tồn tại ít nhất một đơn** của khách.
2. **Không tồn tại đơn nào chưa PAID** của khách.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status <> 'PAID'
)
ORDER BY c.customer_id;
```

Kết quả: **Bình (2)**.

**Vì sao cần điều kiện EXISTS thứ nhất?** Nếu chỉ viết `NOT EXISTS (đơn chưa PAID)`, Chi không có đơn nào cũng thỏa — vì **không tồn tại một đơn chưa PAID** của Chi. Trong logic toán học, phát biểu “mọi phần tử của tập rỗng đều thỏa điều kiện” được xem là đúng (*vacuous truth*). Nghiệp vụ “có ít nhất một đơn và tất cả đã thanh toán” cần ghi rõ cả hai mệnh đề.

Ở ví dụ, `status` được khai báo `NOT NULL`. Nếu cột trạng thái cho phép `NULL`, điều kiện `status <> 'PAID'` không bắt được NULL; cần xác định riêng “trạng thái chưa biết” được xếp là chưa thanh toán hay không.

## 16. CTE đệ quy: đọc một cấu trúc lặp lại

Một CTE **không đệ quy** chỉ đặt tên cho bước trung gian. CTE **đệ quy** có thể xây dựng kết quả bằng cách liên tục dùng những hàng đã tìm được để tạo hàng mới.

Trong PostgreSQL, cú pháp bắt đầu bằng `WITH RECURSIVE`. Ví dụ đơn giản nhất là tạo dãy số từ 1 đến 5:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n
FROM numbers
ORDER BY n;
```

Kết quả:

| n |
|---:|
| 1 |
| 2 |
| 3 |
| 4 |
| 5 |

### 16.1. Hai thành phần của CTE đệ quy

- **Phần neo (*anchor*):** `SELECT 1` khởi tạo hàng đầu tiên.
- **Phần đệ quy:** `SELECT n + 1 FROM numbers WHERE n < 5` tạo ra những giá trị tiếp theo dựa trên những giá trị đã có qua quá trình đánh giá đệ quy.
- `UNION ALL` nối các kết quả của hai phần theo quy tắc truy vấn đệ quy.
- **Điều kiện dừng:** `n < 5` ngăn việc sinh vô hạn.

Đây là **mô hình lặp có điểm dừng**, thường dùng cho cây tổ chức, danh mục phân cấp hoặc đồ thị liên kết có giới hạn.

### 16.2. Không để CTE đệ quy lặp vô hạn

Nếu bỏ điều kiện `WHERE n < 5` trong ví dụ, truy vấn có thể tạo giá trị liên tục cho tới khi bị giới hạn tài nguyên, lỗi kiểu dữ liệu hoặc cơ chế bảo vệ của DBMS. Luôn xác định:

1. Điều kiện dừng đúng nghiệp vụ.
2. Có thể xuất hiện chu trình trong dữ liệu không?
3. Cần giới hạn độ sâu hoặc phát hiện đường đi đã thăm không?
4. DBMS có giới hạn đệ quy hoặc cú pháp riêng không?

Một `LIMIT` ở truy vấn ngoài **không phải giải pháp tổng quát đáng tin cậy** để ngăn mọi kiểu truy vấn đệ quy tốn tài nguyên, đặc biệt khi có sắp xếp hoặc JOIN khiến hệ phải tạo nhiều hàng trước khi áp dụng giới hạn.

### 16.3. Khi nào cần học sâu hơn?

Bài này chỉ giới thiệu cấu trúc. Khi xây cây nhân viên–quản lý hoặc danh mục cha–con, cần học thêm về:

- Suy diễn thứ tự cấp và độ sâu.
- Phát hiện và xử lý chu trình.
- Truy vấn tổ tiên/hậu duệ.
- Khác biệt giữa `UNION` và `UNION ALL` về loại trùng.
- Cách DBMS bảo đảm/không bảo đảm thứ tự kết quả.

**Chú ý tính tương thích:** SQL Server hỗ trợ recursive CTE nhưng không dùng cùng từ khóa `RECURSIVE` như PostgreSQL; SQLite có hỗ trợ `WITH RECURSIVE` ở phiên bản phù hợp. Kiểm tra tài liệu của DBMS đích trước khi sao chép cú pháp.

## 17. Truy vấn con, CTE và JOIN: chọn công cụ theo ý định

Một yêu cầu đôi khi có thể diễn đạt bằng nhiều cách. Hãy chọn theo **ngữ nghĩa, khả năng đọc và kế hoạch thực thi**, không dựa vào số dòng SQL ít nhất.

| Câu hỏi | Cách diễn đạt thường rõ | Lý do |
|---|---|---|
| Đơn nào lớn hơn trung bình? | Scalar subquery trong `WHERE` | Cần một ngưỡng chung |
| Khách nào có đơn PAID? | `EXISTS` hoặc `IN` | Chỉ cần kiểm tra có bản ghi liên quan |
| Khách nào chưa có đơn? | `NOT EXISTS` | Phủ định trực tiếp sự tồn tại |
| Hiển thị từng đơn cùng tên khách | `JOIN` | Cần dữ liệu cột từ hai bảng |
| Tổng PAID theo từng khách kể cả khách chưa thanh toán | Derived table/CTE tổng hợp + `LEFT JOIN` | Chốt một hàng mỗi khách trước khi nối |
| Nhiều bước lọc/tổng hợp có tên | `WITH` | Tổ chức logic và dễ kiểm tra |
| Dữ liệu cấp cha–con nhiều tầng | CTE đệ quy hoặc cơ chế thích hợp | Có quy tắc lặp theo đường liên kết |

**Không có phương pháp nào luôn thắng về hiệu năng.** Hai SQL khác nhau có thể được DBMS tối ưu thành kế hoạch tương tự; ngược lại một CTE nhiều bước có thể bị materialize hoặc inline khác nhau theo phiên bản và ngữ cảnh.

### 17.1. Về hiệu năng IN và EXISTS

Một mẹo truyền miệng là “`EXISTS` luôn nhanh hơn `IN`”. Phát biểu này **quá đơn giản**. Với các điều kiện tương đương và kiểu dữ liệu phù hợp, nhiều DBMS có thể tối ưu cả hai thành semi-join. Chọn dựa trên:

- Câu hỏi đang so sánh **một giá trị với tập** hay hỏi **có bản ghi liên quan**.
- Có giá trị `NULL` hoặc tập rỗng không?
- Các bộ lọc và cột nối có rõ ràng không?
- Kế hoạch và dữ liệu thực tế cho thấy điều gì?

Với phủ định, `NOT EXISTS` thường là lựa chọn **rõ nghĩa và an toàn hơn** khi tập con có thể chứa `NULL`, nhưng vẫn cần kiểm tra ý nghĩa cột ngoài và ràng buộc.

### 17.2. Về hiệu năng của CTE

Trong PostgreSQL, cách xử lý CTE đã thay đổi theo phiên bản: một CTE không đệ quy, không có tác dụng phụ có thể được **gộp vào truy vấn ngoài** trong một số tình huống; một số CTE có thể được vật lý hóa. PostgreSQL cũng có các chỉ dẫn `MATERIALIZED` / `NOT MATERIALIZED` cho những trường hợp thích hợp.

Ở mức nhập môn, cần nhớ:

- `WITH` **không đảm bảo** tạo bảng tạm để dùng lại nhanh hơn.
- Việc tham chiếu một CTE nhiều lần **không mặc nhiên** có cùng chi phí ở mọi DBMS.
- CTE đệ quy có yêu cầu đánh giá khác CTE thông thường.
- Hãy dùng `EXPLAIN`, thống kê và dữ liệu đại diện để kiểm chứng khi hiệu năng quan trọng.

## 18. Tối ưu truy vấn: khóa, chỉ mục, số hàng và EXPLAIN

### 18.1. Điều kiện tương quan có thể được hỗ trợ bởi chỉ mục

Các ví dụ `EXISTS` dùng:

```sql
WHERE o.customer_id = c.customer_id
  AND o.status = 'PAID'
```

Trong PostgreSQL, một chỉ mục phù hợp có thể là:

```sql
CREATE INDEX idx_sales_orders_customer_status
    ON sales_orders (customer_id, status);
```

Chỉ mục này **có thể** giúp tìm đơn của một khách với trạng thái cụ thể. Nhưng trên bảng mẫu chỉ có năm đơn, trình tối ưu có thể chọn quét tuần tự vì rẻ hơn. Không nên cho rằng khai báo chỉ mục buộc mọi `EXISTS` sử dụng nó.

### 18.2. COUNT và EXISTS có mục tiêu khác nhau

```sql
-- Câu hỏi: có ít nhất một đơn hay không?
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

khác với:

```sql
-- Câu hỏi: chính xác có bao nhiêu đơn?
SELECT COUNT(*)
FROM sales_orders AS o
WHERE o.customer_id = c.customer_id
```

Nếu chỉ cần biết **có/không**, cách viết `EXISTS` thường trực tiếp hơn. Nếu thực sự cần số lượng, dùng `COUNT`. Không nên bắt DB phải tính số đếm đầy đủ chỉ vì người viết quen `COUNT(*) > 0`; nhưng quyết định hiệu năng vẫn cần xem kế hoạch thực tế.

### 18.3. Quan sát kế hoạch với EXPLAIN

```sql
EXPLAIN
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

PostgreSQL có thể hiển thị các node như `Seq Scan`, `Index Scan`, `Hash Join` hoặc các dạng join tương đương tùy thống kê/cấu hình. **Không nên dự đoán chính xác một plan duy nhất** cho mọi môi trường.

`EXPLAIN ANALYZE` thực thi truy vấn thật để đo; trên `SELECT` đọc dữ liệu ở môi trường thử nghiệm thường an toàn, nhưng với câu lệnh sửa dữ liệu có thể tạo tác động thật. Khi dùng để khảo sát hệ thống đang vận hành, cần tuân quy trình và quyền phù hợp.

### 18.4. Những dấu hiệu nên xem lại truy vấn

- Câu SQL tạo số hàng lớn bất thường sau `JOIN`.
- Truy vấn con vô hướng trả nhiều hàng và gây lỗi.
- `EXISTS` thiếu điều kiện liên kết khiến mọi khách đều được giữ hoặc bị loại.
- `NOT IN` trên cột chứa `NULL`.
- CTE che giấu một phép tổng hợp với grain không đúng.
- Dùng quá nhiều tầng truy vấn con khiến khó kiểm tra.
- Chỉ mục ở cột khóa ngoại hoặc cột lọc quan trọng chưa được đánh giá.
- CTE đệ quy thiếu điều kiện dừng hoặc không xử lý chu trình.

Trước khi tối ưu, hãy kiểm tra **tính đúng nghiệp vụ** rồi mới điều chỉnh kế hoạch thực thi.

## 19. An toàn, phạm vi và khả năng bảo trì

### 19.1. Truy vấn con không thay thế phân quyền

Một truy vấn `EXISTS` có thể khẳng định “khách hàng có đơn” nhưng **không chứng minh người dùng hiện tại có quyền xem đơn đó**. API phải xác thực danh tính, kiểm soát phạm vi và thực hiện lọc bảo mật thích hợp trước khi trả dữ liệu.

### 19.2. Dùng tham số thay cho ghép chuỗi SQL

Nếu API nhận `customer_id` từ người dùng, nên truyền qua **tham số truy vấn** theo cú pháp driver/DBMS:

```sql
-- PostgreSQL prepared statement; $1 là tham số số nguyên.
PREPARE paid_orders_for_customer(INTEGER) AS
SELECT order_id, total_amount
FROM sales_orders
WHERE customer_id = $1
  AND status = 'PAID';

EXECUTE paid_orders_for_customer(1);
```

Tránh nối trực tiếp chuỗi nhập từ bên ngoài vào SQL; kiểm tra giao diện **không thay thế** truy vấn có tham số hoặc kiểm tra quyền.

### 19.3. Đừng coi kết quả kiểm tra tồn tại là khóa nghiệp vụ

Ví dụ backend kiểm tra:

```sql
SELECT EXISTS (
    SELECT 1
    FROM customers
    WHERE customer_id = 10
);
```

Nếu trả TRUE, một thao tác ghi khác vẫn có thể thay đổi hoặc xóa dữ liệu trước lúc backend chèn bản ghi tham chiếu tùy giao dịch. **FOREIGN KEY** mới là cơ chế bảo vệ tính tham chiếu ngay khi ghi, và giao dịch/khóa thích hợp xử lý các bất biến đồng thời khác.

Tương tự, kiểm tra bằng `NOT EXISTS` trước khi đăng ký một khóa học **không thay thế** ràng buộc `UNIQUE` ngăn trùng đăng ký khi hai request cùng chạy.

### 19.4. CTE không sống qua nhiều câu lệnh

Ví dụ:

```sql
WITH paid_orders AS (
    SELECT * FROM sales_orders WHERE status = 'PAID'
)
SELECT COUNT(*) FROM paid_orders;
```

CTE `paid_orders` chỉ thuộc phạm vi **câu lệnh đó**. Nếu muốn một đối tượng truy vấn lại ở câu SQL kế tiếp, có thể xem xét `VIEW`, `MATERIALIZED VIEW`, bảng tạm hoặc bảng vật lý, với vòng đời và tính cập nhật khác nhau. Không đánh đồng chúng với `WITH`.

## 20. Những sai lầm thường gặp và cách sửa

**“Truy vấn con luôn chạy đúng một lần trước truy vấn ngoài.”** Không phải lúc nào cũng đúng. Truy vấn tương quan phụ thuộc giá trị ngoài về mặt logic; trình tối ưu có thể viết lại kế hoạch. Hãy phân biệt **ngữ nghĩa** và **cách thực thi**.

**“Dùng dấu bằng với truy vấn con trả nhiều hàng cũng được.”** Trong ngữ cảnh scalar, nhiều hàng gây lỗi hoặc không hợp lệ theo DBMS. Dùng `IN`/`EXISTS` khi ý định là kiểm tra một tập hàng, hoặc bảo đảm truy vấn con cho đúng một giá trị.

**“`IN` làm khách hàng xuất hiện lặp theo số đơn.”** Không. `IN` kiểm tra thành viên; JOIN mới tạo một cặp kết quả cho mỗi hàng khớp.

**“`EXISTS` kiểm tra giá trị được SELECT khác NULL.”** Sai. Nó kiểm tra **có ít nhất một hàng**, bất kể biểu thức SELECT là gì trong trường hợp thông thường.

**“`NOT EXISTS` là có một đơn chưa thanh toán.”** Sai. `NOT EXISTS (đơn PAID)` nghĩa là **không có đơn nào PAID**; nó cũng đúng với khách chưa có đơn.

**“`NOT IN` luôn lấy phần bù của IN như logic đúng/sai thông thường.”** Với `NULL`, `UNKNOWN` làm nhiều hàng bị loại. Xem xét `NOT EXISTS` hoặc lọc rõ NULL theo nghiệp vụ.

**“Truy vấn con có tên trong WITH là bảng vật lý.”** CTE có phạm vi câu lệnh, không phải `CREATE TABLE` hoặc cache bắt buộc.

**“Dùng WITH sẽ chắc chắn nhanh hơn subquery trong FROM.”** Không. Bộ tối ưu có thể inline/materialize khác nhau; phải đo kế hoạch, thời gian và tài nguyên.

**“CTE không cần đặt bí danh cột vì ai cũng hiểu công thức.”** Với nhiều bước phân tích, nên đặt tên rõ cho chỉ tiêu và grain để tránh dùng nhầm `COUNT(*)` với `SUM(quantity)` hay tổng theo khách với trung bình theo đơn.

**“Thấy CTE đệ quy là có thể bỏ điều kiện dừng.”** Sai. Cần điều kiện dừng, kiểm soát chu trình và tài nguyên.

**“`COUNT(*) = 0` và `NOT EXISTS` là cách viết giống nhau ở mọi tình huống.”** Chúng có thể thể hiện cùng điều kiện tồn tại trong trường hợp thích hợp, nhưng cách tính, khả năng tối ưu và phạm vi điều kiện cần được xét. Không thay máy móc khi truy vấn đang dùng nhóm, `HAVING` hoặc nhiều cấp tham chiếu.

**“Các hàng không có đơn PAID nên bị loại khỏi báo cáo tổng PAID.”** Không nhất thiết. Nếu yêu cầu **mọi khách hàng**, dùng `LEFT JOIN` và `COALESCE` để thể hiện 0 theo định nghĩa báo cáo.

**“Một khách không có đơn mà thỏa NOT EXISTS nghĩa là dữ liệu lỗi.”** Không. Phủ định tồn tại trên tập rỗng thường là TRUE; nghiệp vụ cần thêm điều kiện nếu yêu cầu có ít nhất một phần tử.

**“Hai truy vấn nhìn giống nhau thì kết quả và tốc độ chắc chắn giống.”** SQL phụ thuộc NULL, tính trùng, phạm vi lọc, kiểu dữ liệu, chỉ mục, DBMS và trạng thái giao dịch. Cần kiểm tra trường hợp biên trước khi đánh giá hiệu năng.

## 21. Bài tập thực hành

Dùng ba bảng `customers`, `sales_orders` và `campaign_exclusions` ở các mục trước. Các câu trả lời giả định dữ liệu chưa bị chỉnh sửa sau khi tạo.

### Bài 1. Xác định truy vấn con độc lập

```sql
SELECT order_id
FROM sales_orders
WHERE total_amount > (
    SELECT AVG(total_amount)
    FROM sales_orders
);
```

**Hỏi:** Truy vấn con có tương quan không? Ngưỡng trung bình là bao nhiêu?

*Đáp án:* **Không tương quan** vì không tham chiếu bảng ngoài. Tổng năm đơn là 580.000 nên trung bình **116.000**. Những đơn lớn hơn ngưỡng là **101, 102, 104**.

### Bài 2. Chỉ đơn PAID lớn hơn trung bình PAID

Hãy viết SQL và dự đoán ID kết quả.

*Đáp án tham khảo:*

```sql
SELECT order_id
FROM sales_orders
WHERE status = 'PAID'
  AND total_amount > (
      SELECT AVG(total_amount)
      FROM sales_orders
      WHERE status = 'PAID'
  )
ORDER BY order_id;
```

Kết quả **101, 104** vì trung bình PAID = **110.000**.

### Bài 3. Truy vấn con vô hướng trả nhiều hàng

Vì sao câu dưới đây không phù hợp?

```sql
SELECT order_id
FROM sales_orders
WHERE total_amount = (
    SELECT total_amount
    FROM sales_orders
    WHERE status = 'PAID'
);
```

*Đáp án:* Truy vấn con trả ba hàng PAID, trong khi `= (subquery)` dạng scalar đòi tối đa một giá trị. Nếu muốn kiểm tra tổng tiền bằng **một trong các giá trị PAID**, dùng `IN`; nếu cần ngưỡng trung bình, dùng `AVG`.

### Bài 4. IN so với JOIN

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM sales_orders
    WHERE status = 'PAID'
);
```

**Hỏi:** Có bao nhiêu khách hàng và có lặp Bình không?

*Đáp án:* Có **hai khách: An và Bình**, mỗi người một hàng từ bảng `customers`. Truy vấn con có mã Bình lặp nhưng `IN` không nhân hàng ngoài.

### Bài 5. Đọc EXISTS tương quan

```sql
SELECT customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'CANCELED'
);
```

**Hỏi:** Trả tên nào?

*Đáp án:* **Dũng**, vì chỉ Dũng có đơn CANCELED (105).

### Bài 6. Khách chưa có bất kỳ đơn nào

Viết truy vấn dùng `NOT EXISTS` và cho biết kết quả.

*Đáp án:*

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **Chi (3)**.

### Bài 7. Khách chưa có đơn PAID

Thêm `o.status = 'PAID'` vào truy vấn con của bài 6. Kết quả thay đổi ra sao?

*Đáp án:* **Chi (3)** và **Dũng (4)** vì không ai trong hai người có đơn PAID.

### Bài 8. Bẫy NOT IN với NULL

Bảng loại trừ có mã khách `2` và `NULL`. Vì sao:

```sql
WHERE c.customer_id NOT IN (
    SELECT customer_id
    FROM campaign_exclusions
)
```

không trả An (1)?

*Đáp án:* `1 <> 2` là TRUE nhưng `1 <> NULL` là UNKNOWN, khiến `NOT IN` cho UNKNOWN; `WHERE` không giữ hàng. Dùng `NOT EXISTS` tương quan theo mã hoặc lọc `NULL` trong truy vấn con nếu đúng ngữ nghĩa.

### Bài 9. Truy vấn con tương quan trong SELECT

Viết câu `SELECT` trả tên khách và **số đơn** của họ.

*Đáp án:*

```sql
SELECT
    c.customer_name,
    (SELECT COUNT(*)
     FROM sales_orders AS o
     WHERE o.customer_id = c.customer_id) AS order_count
FROM customers AS c
ORDER BY c.customer_id;
```

Kết quả đếm **2, 2, 0, 1** cho An, Bình, Chi, Dũng.

### Bài 10. Lớn hơn trung bình của chính khách

```sql
SELECT o.order_id
FROM sales_orders AS o
WHERE o.total_amount > (
    SELECT AVG(x.total_amount)
    FROM sales_orders AS x
    WHERE x.customer_id = o.customer_id
)
ORDER BY o.order_id;
```

**Hỏi:** Trả những đơn nào?

*Đáp án:* **102 và 104**. An có trung bình 170.000, Bình có trung bình 105.000, Dũng có trung bình 30.000.

### Bài 11. Derived table và khách không có đơn

Nếu dùng `INNER JOIN` thay cho `LEFT JOIN` khi nối `customers` với bảng dẫn xuất đếm đơn theo khách, ai sẽ biến mất?

*Đáp án:* **Chi**, vì trong bảng dẫn xuất không có nhóm cho khách ID 3. Dùng `LEFT JOIN` và `COALESCE(order_count, 0)` nếu báo cáo yêu cầu đủ bốn khách.

### Bài 12. Một CTE dễ đọc

Viết CTE tên `paid_orders` chứa các đơn PAID, sau đó lấy `order_id` tăng dần.

*Đáp án:*

```sql
WITH paid_orders AS (
    SELECT order_id
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT order_id
FROM paid_orders
ORDER BY order_id;
```

Kết quả **101, 103, 104**.

### Bài 13. Tổng PAID theo khách

CTE `paid_by_customer` tổng hợp `SUM(total_amount)` của các đơn PAID theo `customer_id`. Dùng `LEFT JOIN` với `customers`. Số tiền theo An, Bình, Chi, Dũng lần lượt là bao nhiêu?

*Đáp án:* **120.000; 210.000; 0; 0**, khi dùng `COALESCE` để hiển thị 0 ở khách không có nhóm PAID. Không được đưa đơn DRAFT 220.000 của An vào tổng PAID.

### Bài 14. HAVING với một ngưỡng từ subquery

Truy vấn nhóm đơn theo `customer_id` và lọc các nhóm có `SUM(total_amount) > (SELECT AVG(total_amount) FROM sales_orders)`. Kết quả gồm mã khách nào?

*Đáp án:* **1 và 2** vì tổng tiền là 340.000 và 210.000, lớn hơn trung bình một đơn 116.000; Dũng có 30.000, Chi không có nhóm.

### Bài 15. Logic “mọi đơn đều PAID”

Chỉ viết `NOT EXISTS (đơn có status <> 'PAID')` thì Chi có được trả không? Nếu muốn **có ít nhất một đơn và tất cả đơn đều PAID**, sửa thế nào?

*Đáp án:* **Chi vẫn được trả** khi chỉ dùng `NOT EXISTS`, vì Chi không có đơn nào trái điều kiện. Cần thêm `EXISTS (bất kỳ đơn nào)`. Với dữ liệu này chỉ **Bình** thỏa cả hai.

### Bài 16. Phân biệt EXISTS và giá trị SELECT

```sql
SELECT EXISTS (
    SELECT NULL
    FROM sales_orders
    WHERE order_id = 101
);
```

**Hỏi:** Trả TRUE hay FALSE?

*Đáp án:* **TRUE**, vì truy vấn con có một hàng, dù danh sách SELECT là `NULL`. `EXISTS` kiểm tra sự tồn tại của hàng, không kiểm tra giá trị biểu thức được chọn.

### Bài 17. CTE đệ quy tạo dãy

Hoàn thiện phần đệ quy để tạo các số 1, 2, 3, 4:

```sql
WITH RECURSIVE seq(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM seq
    WHERE ...
)
SELECT n FROM seq ORDER BY n;
```

*Đáp án:* Điền `n < 4`. Phần neo tạo 1, phần đệ quy sinh 2, 3, 4 và dừng.

### Bài 18. Hiệu năng IN và EXISTS

Một đồng nghiệp nói: “Đổi mọi `IN` thành `EXISTS` chắc chắn tăng tốc.” Bạn nên phản hồi thế nào?

*Gợi ý đáp án:* `IN` và `EXISTS` có thể được tối ưu thành kế hoạch tương tự trong nhiều trường hợp, nhưng cách viết phụ thuộc ngữ nghĩa tập giá trị, sự tồn tại, NULL và sự tương quan. Đo bằng `EXPLAIN`, chỉ mục và dữ liệu thực tế; không có luật luôn nhanh hơn.

### Bài 19. CTE có sống sang câu SQL tiếp theo?

Sau:

```sql
WITH paid_orders AS (
    SELECT * FROM sales_orders WHERE status = 'PAID'
)
SELECT COUNT(*) FROM paid_orders;
```

ta chạy một `SELECT * FROM paid_orders;` độc lập. Có chắc chạy được không?

*Đáp án:* **Không**. CTE chỉ nằm trong câu lệnh định nghĩa nó. Nếu không có bảng/view thật mang tên đó, câu SQL sau không tìm được quan hệ.

### Bài 20. Đọc yêu cầu thay vì vội viết SQL

Yêu cầu: “Khách hàng có đơn hàng giá trị lớn”. Điều gì còn mơ hồ trước khi chọn subquery, EXISTS, JOIN hay CTE?

*Gợi ý đáp án:* “Giá trị lớn” là lớn hơn số cố định, trung bình toàn hệ hay trung bình của chính khách? Chỉ tính đơn PAID hay mọi trạng thái? Trả **một hàng mỗi khách** hay **mọi đơn lớn**? Có xét thời gian, tiền tệ và đơn bị hủy không? Trước tiên chốt **đơn vị kết quả, công thức và phạm vi**, sau đó chọn cú pháp.

## 22. Checklist viết truy vấn con, EXISTS và CTE

- [ ] Đã xác định **một hàng kết quả cuối đại diện cho gì**.
- [ ] Đã xác định truy vấn con cần trả **một giá trị, một tập giá trị hay nhiều cột/hàng**.
- [ ] Nếu dùng scalar subquery, đã xem xét khả năng **0 hoặc nhiều hơn 1 hàng**.
- [ ] Đã phân biệt **truy vấn con độc lập** và **tương quan**; bí danh cột ngoài/trong rõ ràng.
- [ ] `EXISTS`/`NOT EXISTS` đang kiểm tra đúng **loại bản ghi liên quan** được mô tả bởi nghiệp vụ.
- [ ] Đã kiểm tra tác động của `NULL` trong `IN`, `NOT IN` và phép so sánh.
- [ ] Không dùng `NOT EXISTS (điều kiện sai)` khi thật ra muốn “tồn tại điều kiện sai”.
- [ ] Đã xem xét **tập rỗng** nếu yêu cầu chứa từ “mọi”, “tất cả”, “ít nhất một”.
- [ ] Khi dùng derived table/CTE tổng hợp, đã xác định **khóa và grain** của tập trung gian.
- [ ] `LEFT JOIN`/`INNER JOIN` được chọn theo yêu cầu bảo toàn những hàng không khớp.
- [ ] `COALESCE` chỉ chuyển NULL thành 0 khi đúng định nghĩa chỉ tiêu.
- [ ] CTE có tên có ý nghĩa, phạm vi đúng một câu lệnh và không bị hiểu nhầm là bảng vật lý.
- [ ] Nếu CTE đệ quy, có điều kiện dừng và chiến lược xử lý chu trình/tài nguyên.
- [ ] Đã thử trường hợp không hàng khớp, nhiều hàng khớp, NULL và dữ liệu trùng.
- [ ] Nếu truy vấn chậm, đã xem `EXPLAIN`, chỉ mục, thống kê và số hàng thực tế.
- [ ] Đã dùng tham số truy vấn, kiểm soát quyền và không coi kiểm tra `EXISTS` là thay thế constraint ở DB.

## 23. Ghi nhớ

- **Truy vấn con** là câu `SELECT` nằm trong một câu SQL khác; có thể dùng trong `SELECT`, `WHERE`, `HAVING`, `FROM` và nhiều ngữ cảnh khác.
- **Scalar subquery** phục vụ nơi cần một giá trị; **`IN`** so một giá trị với tập, còn **`EXISTS`** quan tâm tới việc có ít nhất một hàng.
- **Truy vấn con tương quan** tham chiếu thuộc tính của truy vấn ngoài; cần đặt bí danh rõ để tránh nhầm phạm vi.
- **`EXISTS`** trả TRUE/FALSE theo sự tồn tại của hàng; **`NOT EXISTS`** diễn đạt không có hàng thỏa điều kiện.
- **`NOT IN` với `NULL`** dễ tạo UNKNOWN và loại những hàng không mong muốn. Cần xác định ngữ nghĩa NULL hoặc dùng `NOT EXISTS` phù hợp.
- **CTE** là kết quả truy vấn có tên bằng `WITH` trong phạm vi **một câu lệnh**; nó giúp tổ chức các bước nhưng không tự bảo đảm nhanh hơn hoặc được lưu vật lý.
- **CTE đệ quy** có phần neo, phần đệ quy và điều kiện dừng; phù hợp với mô hình lặp/cây khi được thiết kế an toàn.
- **JOIN, subquery, EXISTS và CTE** không phải bốn công cụ loại trừ nhau. Chọn chúng theo đơn vị kết quả và mục đích: lấy dữ liệu, kiểm tra thành viên, kiểm tra tồn tại hay chia bước tính toán.
- **Tính đúng đi trước tối ưu**: kiểm tra số hàng, nhóm, NULL, tập rỗng và kết quả mong muốn; sau đó đo kế hoạch thực thi và bổ sung chỉ mục khi cần.
- **Ràng buộc DBMS và phân quyền vẫn cần thiết**. Một truy vấn kiểm tra tồn tại trước khi ghi không bảo đảm chống race condition hoặc thay thế `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` và giao dịch phù hợp.

Biết dùng truy vấn con, `EXISTS`, `NOT EXISTS` và CTE giúp bạn chuyển những câu hỏi nghiệp vụ nhiều bước thành SQL **rõ ý định, kiểm chứng được và dễ bảo trì**. Đây là nền tảng để học các kỹ thuật truy vấn nâng cao, lập báo cáo, phân tích dữ liệu và tối ưu hóa SQL trong hệ quản trị cơ sở dữ liệu.
