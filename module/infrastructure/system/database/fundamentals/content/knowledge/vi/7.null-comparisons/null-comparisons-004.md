# Vì sao so sánh bằng NULL khác với kiểm tra IS NULL

Giả sử một cửa hàng lưu ngày giao hàng của từng đơn. Đơn chưa giao chưa có ngày giao, vì vậy cột `shipped_at` được để `NULL`. Lập trình viên muốn liệt kê các đơn chưa giao và viết:

```sql
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
```

Theo ngữ nghĩa SQL chuẩn, truy vấn này **không tìm được các dòng có `shipped_at` là `NULL`**. Câu đúng cho mục tiêu kiểm tra dữ liệu chưa có là:

```sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
```

Lý do nằm ở chỗ **`NULL` biểu diễn sự vắng mặt của một giá trị**, còn dấu `=` là một **phép so sánh hai giá trị**. Khi một phía không có giá trị để so sánh, kết quả thường là **`UNKNOWN` (chưa xác định)**. Trong khi đó, `IS NULL` được định nghĩa riêng để kiểm tra **một biểu thức có phải là `NULL` hay không**, nên kết quả là `TRUE` hoặc `FALSE`.

Bài học này thuộc chương **NULL và phép so sánh**, tập trung vào ngữ nghĩa SQL trong hệ quản trị cơ sở dữ liệu quan hệ. Hiểu đúng `NULL` giúp bạn viết truy vấn, kiểm tra điều kiện nghiệp vụ, dùng khóa và ràng buộc toàn vẹn, tránh sai sót khi kết hợp bảng và xử lý dữ liệu chưa có.

## 1. Sau bài học, bạn làm được gì?

- Giải thích sự khác nhau giữa `NULL`, số `0`, chuỗi rỗng `''` và giá trị logic `FALSE`.
- Phân biệt kết quả của `column = NULL`, `column <> NULL`, `column IS NULL` và `column IS NOT NULL`.
- Sử dụng **logic ba giá trị** (`TRUE`, `FALSE`, `UNKNOWN`) để lý giải điều kiện `WHERE`, `AND`, `OR` và `NOT`.
- Nhận biết lỗi lọc dữ liệu do `NOT IN`, `JOIN`, `COUNT(column)` và ràng buộc `CHECK` khi có `NULL`.
- Chọn đúng cách kiểm tra dữ liệu chưa có, so sánh có xét `NULL` và thiết kế cột có thể bỏ trống.

## 2. NULL thực sự biểu diễn điều gì?

### 2.1. NULL là dấu hiệu không có giá trị

Trong SQL, `NULL` là **dấu hiệu cho biết một giá trị vắng mặt** ở một vị trí dữ liệu. Nguyên nhân có thể là:

- **Chưa biết:** chưa nhận được số điện thoại khách hàng.
- **Chưa phát sinh:** đơn mới tạo nên chưa có ngày giao hàng.
- **Không áp dụng:** một thuộc tính không có ý nghĩa cho một loại bản ghi nhất định.

Các nguyên nhân này **khác nhau về nghiệp vụ**. Một cột `NULL` tự nó không cho biết nguyên nhân nào đang xảy ra. Nếu cần phân biệt, hệ thống nên có thêm trạng thái hoặc cấu trúc dữ liệu phù hợp.

Ví dụ với đơn hàng:

| order_id | status | shipped_at | Ý nghĩa |
|---:|---|---|---|
| 101 | `PAID` | `NULL` | Đã thanh toán nhưng chưa giao. |
| 102 | `SHIPPED` | `2026-12-05` | Đã giao vào ngày cụ thể. |
| 103 | `CANCELLED` | `NULL` | Đơn bị hủy, không có ngày giao. |
| 104 | `SHIPPED` | `2026-12-07` | Đã giao vào ngày cụ thể khác. |
| 105 | `PAID` | `NULL` | Đã thanh toán nhưng chưa giao. |

Có **ba** dòng với `shipped_at IS NULL`, nhưng chỉ có **hai** dòng có trạng thái `PAID`. Vì thế, **“chưa có ngày giao” không hoàn toàn đồng nghĩa với “đang chờ giao”**.

### 2.2. NULL không phải 0, chuỗi rỗng hay chữ "NULL"

| Giá trị | Cách hiểu |
|---|---|
| `NULL` | Không có giá trị ở vị trí dữ liệu này. |
| `0` | Một số có giá trị bằng không. |
| `''` | Một chuỗi có độ dài bằng 0 trong các DBMS phân biệt chuỗi rỗng với `NULL`. |
| `'NULL'` | Chuỗi gồm bốn chữ cái `N`, `U`, `L`, `L`. |
| `FALSE` | Một giá trị logic xác định là sai. |

Chẳng hạn `discount_percent = 0` nghĩa là **đã biết mức giảm giá và mức đó bằng 0**; `discount_percent IS NULL` có thể nghĩa là **chưa xác định mức giảm giá**, tùy nghiệp vụ.

**Lưu ý về hệ quản trị:** Oracle Database truyền thống xử lý chuỗi ký tự rỗng như `NULL` trong nhiều ngữ cảnh kiểu ký tự. Các ví dụ phân biệt `''` với `NULL` ở đây phản ánh cách làm phổ biến và không phải cam kết giống nhau ở mọi DBMS. Khi làm việc với một sản phẩm cụ thể, hãy kiểm tra hành vi của nó.

## 3. Tại sao `= NULL` không đúng để tìm giá trị NULL?

### 3.1. `=` hỏi hai giá trị có bằng nhau không

Với hai số đã biết:

```sql
SELECT CASE
    WHEN 5 = 5 THEN 'Bang nhau'
    ELSE 'Khong bang nhau'
END AS result;
```

Kết quả là `Bang nhau` vì so sánh có hai giá trị xác định.

Nhưng với `NULL`:

```sql
SELECT CASE
    WHEN NULL = NULL THEN 'TRUE'
    WHEN NOT (NULL = NULL) THEN 'FALSE'
    ELSE 'UNKNOWN'
END AS result;
```

Kết quả là **`UNKNOWN`**. Hai dấu hiệu “không có giá trị” **không chứng minh rằng hai giá trị chưa biết bằng nhau**; cũng không chứng minh chúng khác nhau.

Theo ngữ nghĩa so sánh thông thường của SQL chuẩn, nếu một toán hạng là `NULL` thì phép so sánh bằng, khác, lớn hơn hoặc nhỏ hơn cho kết quả `UNKNOWN`.

| Biểu thức SQL | Kết quả logic |
|---|---|
| `5 = 5` | `TRUE` |
| `5 = 7` | `FALSE` |
| `5 = NULL` | `UNKNOWN` |
| `NULL = 5` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> NULL` | `UNKNOWN` |
| `NULL > 5` | `UNKNOWN` |
| `NOT (NULL = 5)` | `UNKNOWN` |

**`UNKNOWN` không phải `FALSE`.** Đây là điểm quyết định để hiểu những điều kiện phức tạp có `NULL`.

### 3.2. `IS NULL` là phép kiểm tra sự vắng mặt của giá trị

`IS NULL` hỏi trực tiếp: **biểu thức có cho ra `NULL` không?** Nó không cố so sánh `NULL` với một giá trị khác.

| Biểu thức SQL | Kết quả logic |
|---|---|
| `NULL IS NULL` | `TRUE` |
| `5 IS NULL` | `FALSE` |
| `NULL IS NOT NULL` | `FALSE` |
| `5 IS NOT NULL` | `TRUE` |

Vì `IS NULL` trả về kết quả xác định nên có thể dùng để kiểm tra dữ liệu bị thiếu. Ngược lại:

- `column = NULL`: kết quả `UNKNOWN`, kể cả khi cột thực sự chứa `NULL`.
- `column <> NULL` hoặc `column != NULL`: cũng cho `UNKNOWN`, **không phải** cách tìm giá trị khác `NULL`.
- `column IS NULL`: kiểm tra cột **đang không có giá trị**.
- `column IS NOT NULL`: kiểm tra cột **có giá trị**.

`IS NULL` được áp dụng với cả biểu thức, không chỉ cột. Ví dụ, nếu `NULLIF(value, 0)` trả về `NULL` thì `NULLIF(value, 0) IS NULL` là `TRUE`, bởi `NULLIF` trả `NULL` khi hai đối số bằng nhau (và cũng có thể trả `NULL` nếu đối số thứ nhất đã là `NULL`).

### 3.3. Nhìn qua sơ đồ

```mermaid
flowchart TD
    A["shipped_at đang là NULL"] --> B{"shipped_at = NULL"}
    A --> C{"shipped_at IS NULL"}
    B --> D["UNKNOWN"]
    C --> E["TRUE"]
    D --> F["WHERE không lấy dòng"]
    E --> G["WHERE lấy dòng"]
```

Sơ đồ giả định điều kiện được đặt trực tiếp trong `WHERE`. Vì `WHERE` chỉ giữ các dòng có điều kiện `TRUE`, kết quả `UNKNOWN` không được đưa vào kết quả truy vấn.

## 4. Tự chạy truy vấn trên bảng đơn hàng

Giả sử một DBMS hỗ trợ cú pháp SQL phổ biến cho ngày như sau:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE NULL
);

INSERT INTO orders (order_id, status, shipped_at)
VALUES
    (101, 'PAID', NULL),
    (102, 'SHIPPED', DATE '2026-12-05'),
    (103, 'CANCELLED', NULL),
    (104, 'SHIPPED', DATE '2026-12-07'),
    (105, 'PAID', NULL);
```

Các ví dụ dùng kiểu `DATE` và literal `DATE 'YYYY-MM-DD'` theo cú pháp thường thấy ở DBMS quan hệ; chi tiết có thể khác giữa PostgreSQL, MySQL, SQL Server, SQLite và các sản phẩm khác.

### 4.1. Cách viết sai: `= NULL`

```sql
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
```

**Kết quả theo ngữ nghĩa SQL chuẩn:** không có dòng nào. Đối với từng hàng, phép so sánh có một toán hạng `NULL`, nên điều kiện nhận `UNKNOWN`.

### 4.2. Cách viết đúng: `IS NULL`

```sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL
ORDER BY order_id;
```

Kết quả:

```text
order_id
--------
101
103
105
```

Đây là **mọi đơn chưa có giá trị ngày giao**, bao gồm cả đơn đã hủy.

### 4.3. Tìm những hàng thực sự có ngày giao

```sql
SELECT order_id, shipped_at
FROM orders
WHERE shipped_at IS NOT NULL
ORDER BY order_id;
```

Kết quả:

```text
order_id | shipped_at
---------+-----------
102      | 2026-12-05
104      | 2026-12-07
```

Câu `WHERE shipped_at <> NULL` **không thay thế được** `IS NOT NULL`, vì `<> NULL` cũng cho `UNKNOWN`.

### 4.4. Kết hợp với điều kiện nghiệp vụ

Để tìm đơn **đã thanh toán nhưng chưa giao**:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
  AND shipped_at IS NULL
ORDER BY order_id;
```

Kết quả là `101` và `105`. Đây là truy vấn có nghĩa sát nghiệp vụ hơn `shipped_at IS NULL` đơn lẻ, vì loại được đơn đã hủy `103`.

## 5. Logic ba giá trị trong SQL

Phần lớn ngôn ngữ lập trình giới thiệu biểu thức điều kiện là đúng (`TRUE`) hoặc sai (`FALSE`). SQL cần thêm trạng thái **`UNKNOWN`** để biểu diễn điều kiện không thể xác định khi có `NULL`.

### 5.1. Phủ định `NOT` không biến UNKNOWN thành TRUE

| Điều kiện P | `NOT P` |
|---|---|
| `TRUE` | `FALSE` |
| `FALSE` | `TRUE` |
| `UNKNOWN` | `UNKNOWN` |

Nếu `shipped_at` là `NULL`:

- `shipped_at = DATE '2026-12-05'` là `UNKNOWN`.
- `NOT (shipped_at = DATE '2026-12-05')` vẫn là `UNKNOWN`.

Do đó, **“không bằng ngày 5” không tự bao gồm hàng chưa có ngày**.

Ví dụ:

```sql
SELECT order_id
FROM orders
WHERE NOT (shipped_at = DATE '2026-12-05')
ORDER BY order_id;
```

Kết quả chỉ là `104`. Nếu muốn cả những hàng chưa có ngày:

```sql
SELECT order_id
FROM orders
WHERE shipped_at <> DATE '2026-12-05'
   OR shipped_at IS NULL
ORDER BY order_id;
```

Kết quả là `101`, `103`, `104` và `105`.

### 5.2. AND và OR xử lý UNKNOWN thế nào?

Bảng dưới đây liệt kê các trường hợp chính. Hai toán hạng đều là điều kiện logic:

| P | Q | `P AND Q` | `P OR Q` |
|---|---|---|---|
| `TRUE` | `TRUE` | `TRUE` | `TRUE` |
| `TRUE` | `FALSE` | `FALSE` | `TRUE` |
| `TRUE` | `UNKNOWN` | `UNKNOWN` | `TRUE` |
| `FALSE` | `FALSE` | `FALSE` | `FALSE` |
| `FALSE` | `UNKNOWN` | `FALSE` | `UNKNOWN` |
| `UNKNOWN` | `UNKNOWN` | `UNKNOWN` | `UNKNOWN` |

Hai nguyên tắc dễ nhớ:

- Với `AND`, **một vế chắc chắn sai** thì cả biểu thức sai, kể cả vế kia chưa xác định.
- Với `OR`, **một vế chắc chắn đúng** thì cả biểu thức đúng, kể cả vế kia chưa xác định.

### 5.3. WHERE, HAVING và CASE có thể bỏ qua UNKNOWN

`WHERE` chỉ giữ những hàng mà điều kiện đánh giá thành `TRUE`; cả `FALSE` và `UNKNOWN` đều bị loại. `HAVING` lọc nhóm theo cách tương tự.

Trong `CASE WHEN ... THEN ... ELSE ... END`, nhánh `WHEN` chỉ được chọn khi điều kiện là `TRUE`. Điều kiện `UNKNOWN` không kích hoạt nhánh `THEN` và chương trình sẽ kiểm tra các nhánh tiếp theo hoặc dùng `ELSE`. **Đi vào `ELSE` không có nghĩa biểu thức ban đầu chắc chắn `FALSE`**.

Ví dụ:

```sql
SELECT order_id,
       CASE
           WHEN shipped_at IS NULL THEN 'Chua co ngay giao'
           ELSE 'Da co ngay giao'
       END AS shipping_date_state
FROM orders
ORDER BY order_id;
```

Dùng `IS NULL` ở đây giúp nhánh rẽ có ý nghĩa rõ ràng và không phụ thuộc vào phép so sánh với `NULL`.

## 6. Những lỗi thường gặp khi lọc dữ liệu

### 6.1. Dùng `<>` để lấy tất cả giá trị khác, kể cả NULL

Giả sử bảng `customers` có cột `city` có thể `NULL`.

```sql
-- Chỉ lấy khách có thành phố xác định và khác 'Ha Noi'.
SELECT customer_id
FROM customers
WHERE city <> 'Ha Noi';
```

Câu này **không** lấy khách có `city IS NULL`, vì `NULL <> 'Ha Noi'` cho `UNKNOWN`.

Nếu nghiệp vụ muốn “không có dữ liệu thành phố **hoặc** có thành phố khác Hà Nội”:

```sql
SELECT customer_id
FROM customers
WHERE city <> 'Ha Noi'
   OR city IS NULL;
```

Hai truy vấn có **ý nghĩa khác nhau**. Không có truy vấn nào tự động “đúng hơn” nếu chưa xác định cần xử lý dữ liệu thiếu như thế nào.

### 6.2. `NOT IN` có thể trả kết quả bất ngờ khi danh sách chứa NULL

Xét:

```sql
SELECT order_id
FROM orders
WHERE order_id NOT IN (101, NULL);
```

Với dữ liệu mẫu, truy vấn **không trả dòng nào**. Lý do: `NOT IN` tương đương với một điều kiện yêu cầu giá trị **khác mọi phần tử** trong danh sách. Với `order_id = 102`, biểu thức phải kiểm tra:

```text
102 <> 101     -> TRUE
102 <> NULL    -> UNKNOWN
TRUE AND UNKNOWN -> UNKNOWN
```

`WHERE` không giữ điều kiện `UNKNOWN`. Với `101`, điều kiện có phần tử bằng `101` nên thành `FALSE`.

Một tình huống thực tế hơn là truy vấn:

```sql
SELECT o.order_id
FROM orders AS o
WHERE o.order_id NOT IN (
    SELECT archived_order_id
    FROM archived_orders
);
```

Nếu truy vấn con trả về **ít nhất một `NULL`** và không có phần tử nào làm điều kiện `NOT IN` thành `FALSE` ngay lập tức, kết quả với các giá trị ngoài danh sách có thể trở thành `UNKNOWN` và bị loại. Vì thế, `NOT IN` cần được dùng cẩn thận khi dữ liệu bên trong có thể chứa `NULL`.

Một cách viết thường an toàn hơn cho bài toán **không tồn tại bản ghi liên quan** là `NOT EXISTS`:

```sql
SELECT o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM archived_orders AS a
    WHERE a.archived_order_id = o.order_id
);
```

Với `orders.order_id` là khóa chính khác `NULL`, một hàng `archived_order_id = NULL` không thể khớp bằng `=` và vì thế không làm loại hết các đơn. Ví dụ giả định bảng `archived_orders` có tồn tại; cấu trúc và khóa của bảng phải được thiết kế theo nghiệp vụ.

### 6.3. Nhầm tham số NULL với yêu cầu tìm NULL

Giả sử API nhận tham số `:search_email` và ứng dụng viết:

```sql
SELECT customer_id
FROM customers
WHERE email = :search_email;
```

Khi `:search_email` được truyền `NULL`, điều kiện `email = NULL` cho `UNKNOWN`, **không phải câu hỏi “email đang trống?”**.

Ứng dụng cần phân biệt ba ý định:

1. **Tìm một email xác định:** dùng `email = :search_email` với tham số khác `NULL`.
2. **Tìm khách chưa có email:** dùng `email IS NULL`.
3. **Không lọc email:** bỏ điều kiện về `email` trong câu truy vấn hoặc dùng một cơ chế lọc tùy chọn được thiết kế rõ ràng.

Nếu dùng `WHERE (:search_email IS NULL OR email = :search_email)`, thì khi tham số `NULL`, câu truy vấn **bỏ qua bộ lọc email**; nó **không** lọc ra hàng có email `NULL`. Cách viết này có thể tiện trong một số API tìm kiếm nhưng cần kiểm tra hiệu năng và kế hoạch chỉ mục trên DBMS cụ thể.

## 7. NULL ảnh hưởng đến JOIN, COUNT và phép tổng hợp

### 7.1. JOIN với khóa có thể NULL

Giả sử bảng `orders` có cột `coupon_id` tùy chọn và bảng `coupons` có khóa `coupon_id`. Khi thực hiện:

```sql
SELECT o.order_id, c.coupon_code
FROM orders AS o
JOIN coupons AS c
  ON o.coupon_id = c.coupon_id;
```

Các đơn có `o.coupon_id IS NULL` **không tìm được bản ghi khớp** qua điều kiện `=` thông thường. Nếu cần hiển thị **mọi đơn**, kể cả không dùng mã giảm giá, dùng `LEFT JOIN`:

```sql
SELECT o.order_id, c.coupon_code
FROM orders AS o
LEFT JOIN coupons AS c
  ON o.coupon_id = c.coupon_id;
```

Với những đơn không có bản ghi bên phải khớp, `LEFT JOIN` đưa ra `NULL` ở các cột kết quả từ `coupons`. Trong truy vấn phức tạp, **`NULL` ở phía bảng được nối có thể do không khớp** chứ không nhất thiết là một cột gốc đã chứa `NULL`.

Nếu cần tìm những đơn không có bản ghi `coupons` tương ứng, thường kiểm tra một cột **không thể NULL khi có hàng khớp** (ví dụ `c.coupon_id` là khóa chính), hoặc dùng `NOT EXISTS`; đừng dựa vào một cột được phép `NULL` để kết luận “không có hàng”.

### 7.2. COUNT(*) khác COUNT(column)

Với năm dòng trong bảng `orders` ở trên:

```sql
SELECT COUNT(*) AS total_orders,
       COUNT(shipped_at) AS orders_with_shipping_date
FROM orders;
```

Kết quả:

| total_orders | orders_with_shipping_date |
|---:|---:|
| 5 | 2 |

- `COUNT(*)` đếm **số hàng**.
- `COUNT(shipped_at)` đếm **số giá trị `shipped_at` khác `NULL`**.

Vì vậy, số đơn chưa có ngày giao có thể tính bằng:

```sql
SELECT COUNT(*) - COUNT(shipped_at) AS orders_without_shipping_date
FROM orders;
```

Kết quả là `3`. Có thể dùng `WHERE shipped_at IS NULL` với `COUNT(*)` để biểu diễn trực tiếp cùng yêu cầu.

Các hàm tổng hợp như `SUM` và `AVG` thường **bỏ qua các giá trị đầu vào `NULL`**. Với một tập hàng không có giá trị số nào khác `NULL`, `SUM(column)` thường trả `NULL` (trong khi `COUNT(column)` trả `0`). Nếu báo cáo yêu cầu hiển thị `0` thay cho giá trị tổng chưa có, phải quyết định rõ ở tầng trình bày/nghiệp vụ, tránh lẫn lộn “không có dữ liệu” với “tổng thực sự bằng 0”.

### 7.3. Thứ tự sắp xếp của NULL phụ thuộc DBMS

`ORDER BY shipped_at` có thể đặt `NULL` đầu hoặc cuối tùy DBMS, cách sắp xếp tăng/giảm và cú pháp áp dụng. Một số hệ hỗ trợ `NULLS FIRST` / `NULLS LAST`, nhưng không phải mọi DBMS và phiên bản đều giống nhau.

Khi thứ tự hiển thị dữ liệu thiếu là yêu cầu quan trọng, nên **quy định rõ và kiểm thử** trên DBMS đang sử dụng thay vì dự đoán theo dấu `ASC` hoặc `DESC`.

## 8. NULL và ràng buộc toàn vẹn

### 8.1. NOT NULL xác định dữ liệu bắt buộc

`NOT NULL` dùng để khẳng định cột phải có giá trị. Với đơn hàng, `order_id` và `status` thường là những thuộc tính không thể thiếu; còn `shipped_at` có thể chưa có giá trị ở giai đoạn tạo đơn.

```sql
CREATE TABLE sample_order_status (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE NULL
);
```

**Cho phép `NULL` không có nghĩa cột được phép nhận mọi giá trị bất kỳ.** Cột ngày vẫn phải chứa một ngày hợp lệ khi có giá trị. Các quy tắc về khóa, độ dài, phạm vi và toàn vẹn vẫn áp dụng theo schema.

### 8.2. CHECK và UNKNOWN: cạm bẫy ít được chú ý

Trong nhiều DBMS tuân theo SQL chuẩn, **ràng buộc `CHECK` không từ chối một hàng chỉ vì biểu thức kiểm tra cho `UNKNOWN`**; hàng thường bị từ chối khi biểu thức cho `FALSE`.

Ví dụ:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Nếu `quantity = NULL` thì `quantity > 0` cho `UNKNOWN`. Với `CHECK` như trên, hàng có thể vẫn hợp lệ theo quy tắc SQL của `CHECK`. Nếu nghiệp vụ yêu cầu **số lượng luôn có và phải dương**, cần viết:

```sql
CREATE TABLE valid_order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ở đây:

- `NOT NULL` cấm thiếu số lượng.
- `CHECK (quantity > 0)` cấm số lượng không dương.
- Khóa chính bảo đảm mỗi dòng được định danh duy nhất trong một đơn.

Đối với `UNIQUE` trên cột cho phép `NULL`, quy tắc về nhiều hàng `NULL` **có khác biệt giữa DBMS và tùy cấu hình/chỉ mục**. Không nên suy ra quy tắc duy nhất cho giá trị thiếu từ cách phép `=` hoạt động; hãy kiểm tra đặc tả của hệ quản trị và dùng ràng buộc đáp ứng đúng nghiệp vụ.

### 8.3. Ràng buộc nghiệp vụ cần cả trạng thái lẫn sự có mặt của giá trị

Nếu đơn có trạng thái `SHIPPED`, nghiệp vụ có thể yêu cầu **bắt buộc có ngày giao**:

```sql
CREATE TABLE tracked_orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    shipped_at DATE,
    CHECK (status <> 'SHIPPED' OR shipped_at IS NOT NULL)
);
```

Điều kiện có nghĩa:

- Nếu `status = 'SHIPPED'`, `shipped_at IS NOT NULL` phải đúng.
- Nếu trạng thái khác, ràng buộc này không ép có ngày giao.

Đây là quy tắc **phụ thuộc giữa các cột**; chỉ kiểm tra riêng `shipped_at IS NULL` không thể thay thế cách hiểu trạng thái của đơn hàng. Nếu nghiệp vụ yêu cầu không cho ngày giao với đơn hủy, phải định nghĩa và thêm quy tắc riêng.

## 9. Khi thực sự cần coi hai NULL “khớp nhau”

Đôi khi bài toán không phải “tìm dữ liệu bị thiếu” mà là **so sánh hai giá trị tùy chọn theo chính sách coi cả hai đều thiếu là khớp**. Phép `=` thông thường không đáp ứng chính sách này.

### 9.1. IS NOT DISTINCT FROM theo SQL chuẩn

Với các DBMS hỗ trợ, toán tử `IS NOT DISTINCT FROM` cung cấp phép so sánh **có xét `NULL`**:

| Giá trị A | Giá trị B | `A IS NOT DISTINCT FROM B` |
|---|---|---|
| `5` | `5` | `TRUE` |
| `5` | `6` | `FALSE` |
| `5` | `NULL` | `FALSE` |
| `NULL` | `NULL` | `TRUE` |

Ví dụ khi tìm những bản ghi có `optional_code` **khớp với tham số, kể cả trường hợp cả hai thiếu**:

```sql
-- Theo SQL chuẩn; phải xác nhận DBMS/phiên bản có hỗ trợ.
SELECT record_id
FROM records
WHERE optional_code IS NOT DISTINCT FROM :optional_code;
```

`IS DISTINCT FROM` làm phép kiểm tra ngược lại: cho `TRUE` khi khác nhau theo chính sách có xét `NULL`. Hai phép này trả `TRUE` hoặc `FALSE`, không trả `UNKNOWN` theo ngữ nghĩa chuẩn.

**Lưu ý tương thích:** PostgreSQL và nhiều DBMS hiện đại hỗ trợ `IS [NOT] DISTINCT FROM`. Trong MySQL, toán tử `<=>` dùng cho so sánh bằng có xét `NULL`; cú pháp không hoàn toàn giống SQL chuẩn. Khi viết tài liệu hoặc mã chạy nhiều DBMS, cần kiểm tra cú pháp và tác động của kiểu dữ liệu/collation ở sản phẩm đích.

### 9.2. Không tùy tiện thay NULL bằng giá trị giả để so sánh

Một cách viết dễ thấy là:

```sql
-- Không khuyến khích nếu giá trị giả có thể là dữ liệu hợp lệ.
WHERE COALESCE(optional_code, 'UNKNOWN') =
      COALESCE(:optional_code, 'UNKNOWN')
```

Nếu `'UNKNOWN'` cũng là một mã hợp lệ, một bản ghi có mã đó sẽ bị coi là bằng bản ghi thiếu mã. Ngoài ra, áp dụng hàm lên cột có thể ảnh hưởng việc dùng chỉ mục.

**`COALESCE` hữu ích để tạo giá trị thay thế có chủ đích**, chẳng hạn:

```sql
SELECT customer_id,
       COALESCE(phone_number, 'Chua cap nhat') AS phone_display
FROM customers;
```

Nhưng câu này phục vụ **hiển thị**, không thay đổi việc `phone_number` gốc có phải `NULL` hay không. Để kiểm tra dữ liệu thiếu, ưu tiên `IS NULL`; để so sánh có xét `NULL`, dùng toán tử hoặc điều kiện có ngữ nghĩa đã xác định.

## 10. Quy trình chọn điều kiện đúng trong ứng dụng

Trước khi viết SQL, hãy xác định **mục tiêu dữ liệu**:

| Yêu cầu thực tế | Cách diễn đạt SQL |
|---|---|
| Tìm đơn chưa có ngày giao | `WHERE shipped_at IS NULL` |
| Tìm đơn có ngày giao | `WHERE shipped_at IS NOT NULL` |
| Tìm đơn đã giao vào một ngày cụ thể | `WHERE shipped_at = :date_value` với tham số không `NULL` |
| Tìm đơn đã thanh toán và chưa giao | `WHERE status = 'PAID' AND shipped_at IS NULL` |
| Tìm mọi đơn có ngày khác ngày X, **loại giá trị thiếu** | `WHERE shipped_at <> :date_x` |
| Tìm mọi đơn có ngày khác ngày X, **kể cả giá trị thiếu** | `WHERE shipped_at <> :date_x OR shipped_at IS NULL` |
| Tìm bản ghi có giá trị tùy chọn khớp với tham số, kể cả khi cả hai `NULL` | `WHERE optional_code IS NOT DISTINCT FROM :code` nếu DBMS hỗ trợ |
| Tìm những bản ghi không có bản ghi liên kết tương ứng | `NOT EXISTS` với điều kiện liên kết phù hợp |

Khi triển khai:

1. **Định nghĩa ý nghĩa của `NULL` cho từng cột**: chưa biết, chưa phát sinh hay không áp dụng; có cần cột trạng thái bổ sung không?
2. **Khai báo miền và ràng buộc**: những giá trị bắt buộc cần `NOT NULL`; giá trị có điều kiện cần `CHECK` hoặc quy tắc phù hợp.
3. **Viết truy vấn theo ý định**: kiểm tra thiếu dùng `IS NULL`; so sánh giá trị xác định dùng `=`; so sánh coi hai `NULL` khớp dùng cơ chế chuyên biệt.
4. **Dùng tham số truy vấn**: không tự nối chuỗi SQL từ dữ liệu người dùng. Phân biệt tham số “không lọc” với yêu cầu “tìm các hàng có giá trị `NULL`”.
5. **Thử đủ ba nhóm dữ liệu**: `NULL`, giá trị khớp và giá trị không khớp; với `NOT IN` còn kiểm tra kết quả khi truy vấn con có `NULL`.
6. **Kiểm tra hiệu năng**: `IS NULL` có thể được tối ưu và sử dụng chỉ mục tùy DBMS, thống kê và cấu trúc dữ liệu; không cần né tránh cú pháp đúng chỉ vì giả định rằng nó luôn quét toàn bảng.

## 11. Bài tập tự kiểm tra

**Tình huống 1 — Lọc số điện thoại chưa có.** Bảng `customers` có cột `phone_number` cho phép `NULL`. Viết điều kiện tìm các khách chưa cung cấp số.

**Gợi ý:** dùng `WHERE phone_number IS NULL`. Điều kiện `phone_number = NULL` cho `UNKNOWN` nên không trả đúng các dòng cần tìm.

**Tình huống 2 — Không phải Hà Nội.** Bảng `customers` có cột `city` cho phép `NULL`. Bộ phận báo cáo muốn lấy những khách có thành phố khác `'Ha Noi'` **và những khách chưa khai báo thành phố**. Viết điều kiện.

**Gợi ý:** `WHERE city <> 'Ha Noi' OR city IS NULL`. Chỉ dùng `<>` sẽ loại những dòng chưa có thành phố.

**Tình huống 3 — NOT IN.** Danh sách mã loại trừ là `(101, NULL)`; kiểm tra đơn `102` bằng điều kiện `order_id NOT IN (101, NULL)`. Kết quả của điều kiện là gì?

**Gợi ý:** `UNKNOWN`, vì `102 <> 101` là `TRUE` nhưng `102 <> NULL` là `UNKNOWN`. `WHERE` không nhận dòng `102`. Nếu danh sách lấy từ một bảng có thể chứa `NULL`, xem xét `NOT EXISTS` theo điều kiện liên kết.

**Tình huống 4 — CHECK.** Bảng `order_items` có `CHECK(quantity > 0)` nhưng `quantity` chưa khai báo `NOT NULL`. Lệnh chèn `quantity = NULL` có chắc bị từ chối không?

**Gợi ý:** không. Theo ngữ nghĩa `CHECK` thông dụng của SQL, `UNKNOWN` không đủ để từ chối. Cần thêm `NOT NULL` nếu số lượng bắt buộc.

**Tình huống 5 — COUNT.** Bảng `orders` gồm 5 hàng; `shipped_at` chỉ có giá trị trên 2 hàng. `COUNT(*)` và `COUNT(shipped_at)` trả bao nhiêu?

**Gợi ý:** lần lượt là `5` và `2`. `COUNT(column)` không đếm các giá trị `NULL`.

**Tình huống 6 — Hai giá trị thiếu.** Ứng dụng cần so sánh hai mã tùy chọn và coi chúng khớp nếu cả hai đều thiếu. Tại sao `a = b` không đủ?

**Gợi ý:** `NULL = NULL` cho `UNKNOWN`. Có thể dùng `a IS NOT DISTINCT FROM b` ở DBMS hỗ trợ hoặc cú pháp null-safe tương ứng.

**Tình huống 7 — Trạng thái đơn hàng.** Một hàng có `status = 'CANCELLED'` và `shipped_at IS NULL`. Có nên hiển thị hàng này là “đang chờ giao” chỉ dựa vào `shipped_at` không?

**Gợi ý:** không. `NULL` ở `shipped_at` chỉ nói **không có ngày giao**. Phải kết hợp trạng thái và quy tắc nghiệp vụ; đơn bị hủy không phải đơn đang chờ giao.

**Tình huống 8 — CASE và UNKNOWN.** Điều kiện `WHEN NULL = NULL THEN 'equal' ELSE 'other'` cho nhánh nào? Điều đó có chứng minh hai giá trị chắc chắn khác nhau không?

**Gợi ý:** vào `ELSE`, vì biểu thức `WHEN` là `UNKNOWN` nên không phải `TRUE`. Kết quả `other` chỉ có nghĩa nhánh `THEN` không được chọn, không chứng minh phép so sánh là `FALSE`.

## Tổng kết

**`NULL` là dấu hiệu vắng mặt giá trị**, vì thế phép so sánh thông thường `= NULL` hay `<> NULL` không thể xác định quan hệ bằng/khác và cho `UNKNOWN`. **`IS NULL` và `IS NOT NULL`** được thiết kế để kiểm tra trực tiếp một biểu thức có hoặc không có giá trị, cho kết quả `TRUE` hoặc `FALSE`.

Từ sự khác biệt này phát sinh nhiều hệ quả: `WHERE` chỉ giữ hàng có điều kiện `TRUE`; `NOT` không biến `UNKNOWN` thành `TRUE`; `NOT IN` có thể gây bất ngờ khi chứa `NULL`; `COUNT(column)` bỏ qua `NULL`; và `CHECK` cần kết hợp `NOT NULL` khi dữ liệu bắt buộc.

Khi thiết kế và truy vấn cơ sở dữ liệu, hãy hỏi **“Tôi đang so sánh hai giá trị, kiểm tra một giá trị đang thiếu, hay muốn coi hai giá trị thiếu là tương đương?”**. Chọn đúng câu hỏi sẽ dẫn tới đúng toán tử và giúp dữ liệu, truy vấn SQL, ràng buộc toàn vẹn và kết quả nghiệp vụ nhất quán hơn.

