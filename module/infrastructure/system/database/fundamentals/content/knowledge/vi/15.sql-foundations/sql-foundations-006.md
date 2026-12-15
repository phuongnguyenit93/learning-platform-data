# Biểu thức, bí danh và chuyển đổi kiểu trong câu truy vấn

Trong một hệ thống bán hàng, cơ sở dữ liệu lưu `quantity = 2`, `unit_price = 125000` và `discount_percent = 10`. Người dùng không chỉ cần xem ba giá trị thô này; họ còn muốn biết **thành tiền sau giảm giá**, **trạng thái đơn bằng tiếng Việt**, **ngày dự kiến cần xử lý**, hoặc một nhãn như “An (#101)”. Để trả lời các câu hỏi ấy, SQL dùng **biểu thức (expression)**, **bí danh (alias)** và **chuyển đổi kiểu dữ liệu (type conversion)** ngay trong câu truy vấn.

Ba công cụ này có liên quan nhưng làm những việc khác nhau:

- **Biểu thức** tính hoặc kiểm tra một giá trị từ các cột, hằng số, toán tử và hàm.
- **Bí danh** đặt tên tạm cho cột kết quả, biểu thức, bảng hoặc truy vấn con để SQL dễ đọc, dễ tham chiếu.
- **Chuyển đổi kiểu** biến một giá trị sang kiểu cần thiết để tính toán, so sánh và trình bày đúng ngữ nghĩa.

Bài học thuộc chương **Nền tảng SQL** trong module **DATABASE_FUNDAMENTALS**. Mục tiêu là xây dựng nền tảng viết câu truy vấn đúng trên cơ sở dữ liệu quan hệ, đồng thời hiểu những hệ quả của `NULL`, độ chính xác số, kiểu ngày giờ, bộ tối ưu và khả năng di chuyển SQL giữa các hệ quản trị.

> **Phạm vi ví dụ:** Cú pháp thực hành chủ yếu dành cho **PostgreSQL**. `CAST(... AS ...)`, `CASE` và `COALESCE` là những thành phần SQL phổ biến; cú pháp `::type`, `ILIKE`, `TO_CHAR` và một số cách xử lý kiểu/alias là đặc trưng hoặc chịu ảnh hưởng của từng RDBMS. Không nên mặc định mọi ví dụ đều chạy nguyên vẹn trên MySQL, SQL Server, Oracle và SQLite.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận biết các nhóm biểu thức SQL: số học, so sánh, logic, chuỗi, ngày giờ, điều kiện và tổng hợp.
2. Viết phép tính trên cột dữ liệu mà không làm thay đổi dữ liệu nguồn.
3. Dùng `AS` để đặt tên kết quả và bí danh bảng; phân biệt tên hiển thị với tên cột thực.
4. Hiểu vì sao bí danh `SELECT` không dùng trực tiếp trong `WHERE` của cùng cấp truy vấn PostgreSQL.
5. Dùng `CAST` và cú pháp `::type` của PostgreSQL, giải thích ép kiểu tường minh và chuyển đổi ngầm định.
6. Phân biệt phép chia số nguyên với phép chia số thập phân, và kiểu `NUMERIC` với số thực dấu phẩy động.
7. Xử lý `NULL` với `IS NULL`, `COALESCE`, `NULLIF` và `CASE`.
8. Viết truy vấn an toàn, rõ nghĩa, tránh mất chỉ mục do ép kiểu cột tùy tiện và tránh dùng chuyển đổi kiểu để hợp thức hóa dữ liệu sai.

## 2. Biểu thức là gì?

**Biểu thức SQL** là một cấu trúc được đánh giá để tạo ra **giá trị hoặc kết quả logic**. Một biểu thức có thể chứa:

- **Hằng số:** `100`, `12.5`, `'PAID'`, `DATE '2026-12-01'`.
- **Tham chiếu cột:** `quantity`, `i.unit_price`, `o.ordered_on`.
- **Toán tử:** `+`, `-`, `*`, `/`, `=`, `>`, `AND`, `OR`, `||`.
- **Hàm:** `ROUND(...)`, `UPPER(...)`, `COALESCE(...)`, `EXTRACT(...)`.
- **Biểu thức điều kiện:** `CASE ... END`.
- **Phép chuyển kiểu:** `CAST(... AS NUMERIC)`.

Ví dụ:

```sql
SELECT
    2 + 3 AS total_number,
    125000 * 2 AS gross_amount,
    CAST('2026-12-01' AS DATE) AS order_date;
```

Kết quả tương ứng là `5`, `250000` và một giá trị kiểu `DATE`.

Biểu thức có thể xuất hiện ở nhiều vị trí:

| Vị trí | Mục đích | Ví dụ |
|---|---|---|
| `SELECT` | Tính cột kết quả | `quantity * unit_price` |
| `WHERE` | Lọc hàng trước tổng hợp | `unit_price > 100000` |
| `JOIN ... ON` | Xác định các hàng khớp | `o.customer_id = c.customer_id` |
| `GROUP BY` | Xác định khóa nhóm | `EXTRACT(YEAR FROM ordered_on)` |
| `HAVING` | Lọc nhóm đã tổng hợp | `COUNT(*) >= 2` |
| `ORDER BY` | Sắp thứ tự kết quả | `quantity * unit_price DESC` |
| `UPDATE ... SET` | Tạo giá trị mới khi ghi | `quantity = quantity + 1` |

**Lưu ý:** Biểu thức trong `SELECT` chỉ tính ra dữ liệu trả về; nó **không tự cập nhật** hàng gốc. Chỉ các câu lệnh ghi như `INSERT`, `UPDATE` hoặc `DELETE` mới thay đổi dữ liệu khi được thực thi thành công.

## 3. Chuẩn bị một bộ dữ liệu thực hành

Để các ví dụ có thể kiểm chứng với cùng dữ liệu, sử dụng ba bảng khách hàng, đơn hàng và dòng hàng. Các lệnh sau dành cho **một cơ sở dữ liệu PostgreSQL thực hành trống**, chưa có các bảng cùng tên.

### 3.1. Tạo lược đồ

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    note TEXT
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
        CHECK (discount_percent BETWEEN 0 AND 100),
    PRIMARY KEY (order_id, line_no),
    CHECK (line_no > 0)
);
```

Mỗi dòng hàng có định danh ghép `(order_id, line_no)`. Kiểu `NUMERIC(p, s)` phù hợp để minh họa tiền và tỷ lệ vì biểu diễn giá trị thập phân chính xác trong phạm vi khai báo; `p` là tổng chữ số có nghĩa, `s` là số chữ số phần thập phân theo quy tắc của PostgreSQL.

### 3.2. Chèn dữ liệu mẫu

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders
    (order_id, customer_id, ordered_on, status, note)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID', 'Giao giờ hành chính'),
    (1002, 101, DATE '2026-12-02', 'NEW', NULL),
    (1003, 102, DATE '2026-12-03', 'PAID', '');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price, discount_percent)
VALUES
    (1001, 1, 2, 125000, 10),
    (1001, 2, 1,  80000,  0),
    (1002, 1, 3,  20000,  0),
    (1003, 1, 1, 250000,  5);
```

Số liệu cần ghi nhớ:

| Đơn | Dòng | Số lượng | Đơn giá | Giảm giá | Thành tiền sau giảm |
|---:|---:|---:|---:|---:|---:|
| 1001 | 1 | 2 | 125.000 | 10% | 225.000 |
| 1001 | 2 | 1 | 80.000 | 0% | 80.000 |
| 1002 | 1 | 3 | 20.000 | 0% | 60.000 |
| 1003 | 1 | 1 | 250.000 | 5% | 237.500 |

Khách hàng **Chi** chưa có đơn. Đơn 1002 còn ở trạng thái `NEW`, vì vậy không nên cộng nó vào doanh thu **đã thanh toán** nếu báo cáo chỉ tính các đơn `PAID`.

## 4. Biểu thức số học: tính giá trị từ các cột

Những toán tử số học thường gặp:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `+` | Cộng | `quantity + 1` |
| `-` | Trừ | `gross_amount - discount_amount` |
| `*` | Nhân | `quantity * unit_price` |
| `/` | Chia | `total_amount / 2` |
| `%` | Phần dư, trong hệ hỗ trợ | `7 % 2` |

### 4.1. Tính thành tiền trước và sau giảm giá

```sql
SELECT
    order_id,
    line_no,
    quantity,
    unit_price,
    discount_percent,
    quantity * unit_price AS gross_amount,
    ROUND(
        quantity * unit_price
        * (1 - discount_percent / 100.0),
        2
    ) AS net_amount
FROM order_items
ORDER BY order_id, line_no;
```

Cột `gross_amount` là tổng trước giảm. Cột `net_amount` là giá trị sau giảm:

```text
gross_amount = quantity × unit_price
net_amount   = gross_amount × (1 - discount_percent / 100)
```

Với dòng `(1001, 1)`:

```text
gross_amount = 2 × 125000 = 250000
net_amount   = 250000 × (1 - 10/100) = 225000
```

Dấu ngoặc trong công thức rất quan trọng. Nếu viết `quantity * unit_price * 1 - discount_percent / 100.0`, SQL sẽ áp dụng độ ưu tiên toán tử và tính một kết quả **khác hẳn** với phần trăm giảm giá.

### 4.2. Độ ưu tiên toán tử

Trong biểu thức số học thông thường, **nhân/chia có ưu tiên cao hơn cộng/trừ**. Sử dụng dấu ngoặc để làm rõ ý định:

```sql
SELECT
    2 + 3 * 4 AS result_a,
    (2 + 3) * 4 AS result_b;
```

Kết quả: `result_a = 14` và `result_b = 20`.

Với công thức nghiệp vụ phức tạp, nên **đặt ngoặc rõ ràng** ngay cả khi đã nhớ thứ tự ưu tiên. Việc này giúp người khác đọc mã và giảm nguy cơ thay đổi công thức sai trong tương lai.

### 4.3. Cẩn thận với phép chia số nguyên

Trong PostgreSQL:

```sql
SELECT
    7 / 2 AS integer_division,
    7 / 2.0 AS decimal_division,
    CAST(7 AS NUMERIC) / 2 AS casted_division;
```

Kết quả:

| integer_division | decimal_division | casted_division |
|---:|---:|---:|
| 3 | 3.500000... | 3.500000... |

Khi hai toán hạng là **số nguyên**, `7 / 2` dùng phép chia số nguyên và **bỏ phần thập phân**. Khi một toán hạng có kiểu thập phân thích hợp, phép chia có thể giữ phần lẻ.

Đây là lỗi phổ biến khi tính tỷ lệ:

```sql
-- Dễ sai khi hai toán hạng đều là số nguyên.
SELECT 1 / 4 * 100 AS wrong_percentage;

-- Đúng theo phép tính thập phân mong muốn.
SELECT 1::NUMERIC / 4 * 100 AS correct_percentage;
```

Kết quả lần lượt là `0` và `25` trong PostgreSQL.

**Quy tắc thực hành:** Khi tính tỷ lệ, trung bình hoặc phần trăm, hãy biết rõ **kiểu của từng toán hạng**, không chỉ nhìn vào giá trị được in ra.

## 5. Biểu thức so sánh và logic trong WHERE

Một truy vấn thường cần chọn những hàng thỏa điều kiện.

### 5.1. Toán tử so sánh

| Toán tử | Nghĩa | Ví dụ |
|---|---|---|
| `=` | Bằng | `status = 'PAID'` |
| `<>` | Khác | `status <> 'CANCELLED'` |
| `>`, `>=` | Lớn hơn, lớn hơn hoặc bằng | `quantity >= 2` |
| `<`, `<=` | Nhỏ hơn, nhỏ hơn hoặc bằng | `unit_price < 100000` |
| `BETWEEN ... AND ...` | Trong khoảng **bao gồm hai đầu** | `discount_percent BETWEEN 0 AND 100` |
| `IN (...)` | Thuộc một tập giá trị | `status IN ('NEW', 'PAID')` |
| `LIKE` | Khớp mẫu chuỗi | `full_name LIKE 'A%'` |
| `IS NULL` / `IS NOT NULL` | Kiểm tra giá trị thiếu | `note IS NULL` |

Ví dụ:

```sql
SELECT order_id, customer_id, status, ordered_on
FROM orders
WHERE status = 'PAID'
  AND ordered_on >= DATE '2026-12-01'
  AND ordered_on < DATE '2027-01-01'
ORDER BY ordered_on, order_id;
```

Kết quả là các đơn `1001` và `1003` đã thanh toán trong tháng 12/2026.

### 5.2. AND, OR và NOT

```sql
SELECT order_id, status
FROM orders
WHERE status = 'PAID'
   OR status = 'NEW'
ORDER BY order_id;
```

Biểu thức `AND` thường có ưu tiên cao hơn `OR`. Vì vậy:

```text
A OR B AND C
```

được hiểu là:

```text
A OR (B AND C)
```

không phải:

```text
(A OR B) AND C
```

Trong logic nghiệp vụ, nên dùng dấu ngoặc để tránh phụ thuộc vào trí nhớ về ưu tiên toán tử:

```sql
SELECT order_id, status
FROM orders
WHERE (status = 'PAID' OR status = 'NEW')
  AND customer_id = 101
ORDER BY order_id;
```

Truy vấn trả hai đơn của An: 1001 và 1002.

### 5.3. SQL dùng logic ba giá trị

Khi một biểu thức chứa `NULL`, kết quả so sánh thường là **`UNKNOWN`** thay vì TRUE hoặc FALSE:

```sql
SELECT
    NULL = NULL AS equal_unknown,
    NULL IS NULL AS is_null_true;
```

Trong PostgreSQL, `NULL = NULL` cho kết quả `NULL` (đại diện cho UNKNOWN); `NULL IS NULL` cho kết quả `TRUE`.

Trong `WHERE`, chỉ các hàng có điều kiện là **TRUE** được giữ lại. Các hàng có điều kiện FALSE hoặc UNKNOWN đều bị loại.

Không viết:

```sql
-- Sai về ngữ nghĩa khi cần tìm giá trị NULL.
SELECT order_id FROM orders WHERE note = NULL;
```

Hãy viết:

```sql
SELECT order_id
FROM orders
WHERE note IS NULL;
```

Kết quả chỉ có đơn 1002. Đơn 1003 có `note = ''` (chuỗi rỗng), **khác** `NULL`.

## 6. Biểu thức chuỗi: ghép, chuẩn hóa và tìm kiếm

### 6.1. Ghép chuỗi

Trong PostgreSQL, toán tử `||` dùng để ghép chuỗi:

```sql
SELECT
    c.customer_id,
    c.full_name || ' (#'
        || CAST(c.customer_id AS TEXT)
        || ')' AS customer_label
FROM customers AS c
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | customer_label |
|---:|---|
| 101 | An (#101) |
| 102 | Bình (#102) |
| 103 | Chi (#103) |

`CAST(c.customer_id AS TEXT)` chuyển số thành chuỗi để phép ghép có kiểu rõ ràng.

PostgreSQL còn có hàm `CONCAT(...)`:

```sql
SELECT CONCAT('Đơn ', 1001, ' đang xử lý') AS message;
```

Hàm `CONCAT` của PostgreSQL bỏ qua đối số `NULL`, trong khi toán tử `||` thông thường có thể cho kết quả `NULL` nếu một toán hạng là `NULL`. Vì hành vi khác nhau, cần quyết định khi nào giá trị thiếu nên trở thành chuỗi rỗng và khi nào nên giữ dấu hiệu “không có dữ liệu”.

### 6.2. Một số hàm chuỗi phổ biến

```sql
SELECT
    UPPER('sql') AS upper_text,
    LOWER('PostgreSQL') AS lower_text,
    TRIM('  dữ liệu  ') AS trimmed_text,
    CHAR_LENGTH('SQL') AS character_count;
```

- `UPPER`: chuyển sang chữ hoa theo quy tắc chữ và collation áp dụng.
- `LOWER`: chuyển sang chữ thường.
- `TRIM`: loại ký tự khoảng trắng mặc định ở hai đầu trong trường hợp thông dụng.
- `CHAR_LENGTH`: đếm **ký tự**, không phải số byte của biểu diễn UTF-8.

Nếu cần tìm tên khách bắt đầu bằng chữ A:

```sql
SELECT customer_id, full_name
FROM customers
WHERE full_name LIKE 'A%';
```

`%` đại diện cho một chuỗi bất kỳ, kể cả chuỗi rỗng; `_` đại diện cho một ký tự trong mẫu `LIKE`. Cách so sánh chữ hoa/chữ thường có thể chịu ảnh hưởng của hệ quản trị và collation. PostgreSQL hỗ trợ `ILIKE` cho tìm kiếm mẫu **không phân biệt chữ hoa/chữ thường** theo quy tắc áp dụng, nhưng `ILIKE` không phải cú pháp SQL di động cho mọi hệ.

### 6.3. Chuỗi rỗng khác NULL

Trong bộ dữ liệu:

- Đơn 1002 có `note IS NULL`.
- Đơn 1003 có `note = ''`.

Muốn coi cả hai là “không có ghi chú”, có thể viết:

```sql
SELECT
    order_id,
    COALESCE(NULLIF(BTRIM(note), ''), '(không có ghi chú)')
        AS display_note
FROM orders
ORDER BY order_id;
```

Giải thích:

1. `BTRIM(note)` loại khoảng trắng thông thường ở hai đầu; nếu `note` là `NULL`, kết quả là `NULL`.
2. `NULLIF(..., '')` trả `NULL` khi chuỗi sau khi cắt khoảng trắng bằng chuỗi rỗng.
3. `COALESCE(..., '(không có ghi chú)')` chọn giá trị dự phòng khi kết quả trước đó là `NULL`.

Cách xử lý khoảng trắng Unicode, ký tự điều khiển hoặc quy tắc chuẩn hóa tên có thể phức tạp hơn; không nên coi `TRIM`/`BTRIM` là một cơ chế làm sạch văn bản toàn diện.

## 7. CASE: biến điều kiện thành giá trị kết quả

`CASE` là **biểu thức điều kiện**, không phải câu lệnh điều khiển luồng ứng dụng. Nó trả về một giá trị tùy vào điều kiện.

### 7.1. Searched CASE

```sql
SELECT
    order_id,
    status,
    CASE
        WHEN status = 'PAID' THEN 'Đã thanh toán'
        WHEN status = 'NEW' THEN 'Mới tạo'
        WHEN status = 'CANCELLED' THEN 'Đã hủy'
        ELSE 'Không xác định'
    END AS status_label
FROM orders
ORDER BY order_id;
```

Kết quả:

| order_id | status | status_label |
|---:|---|---|
| 1001 | PAID | Đã thanh toán |
| 1002 | NEW | Mới tạo |
| 1003 | PAID | Đã thanh toán |

`CASE` xét các nhánh `WHEN` theo thứ tự logic và chọn nhánh thỏa điều kiện đầu tiên, hoặc `ELSE` nếu không nhánh nào đúng. Nếu bỏ `ELSE` mà không có nhánh phù hợp, kết quả thường là `NULL`.

### 7.2. Simple CASE

Có thể so sánh một biểu thức với nhiều giá trị:

```sql
SELECT
    order_id,
    CASE status
        WHEN 'PAID' THEN 'Đã thanh toán'
        WHEN 'NEW' THEN 'Mới tạo'
        ELSE 'Trạng thái khác'
    END AS status_label
FROM orders;
```

`Simple CASE` phù hợp với so sánh bằng nhau của cùng một biểu thức. `Searched CASE` linh hoạt hơn khi có điều kiện như `quantity >= 5` hoặc kết hợp `AND`, `OR`.

### 7.3. Phân loại dữ liệu dựa trên biểu thức số

```sql
SELECT
    order_id,
    line_no,
    quantity,
    CASE
        WHEN quantity >= 3 THEN 'Số lượng lớn'
        WHEN quantity = 2 THEN 'Hai sản phẩm'
        ELSE 'Một sản phẩm'
    END AS quantity_group
FROM order_items
ORDER BY order_id, line_no;
```

Bài học quan trọng: các nhánh `THEN`/`ELSE` phải cho những giá trị có **kiểu tương thích** để RDBMS xác định kiểu kết quả. Ví dụ không nên trộn một nhánh trả `NUMERIC` và một nhánh trả một chuỗi không thể chuyển thành số, trừ khi chủ động chuyển cả kết quả về một kiểu thích hợp.

Ngoài ra, không nên xem `CASE` là cơ chế bắt mọi lỗi: một số biểu thức hằng có thể được xử lý ở giai đoạn lập kế hoạch truy vấn. Với phép chia có thể gặp số 0, `NULLIF` hoặc kiểm tra dữ liệu đúng kiểu thường rõ ràng hơn.

## 8. NULLIF và COALESCE: hai công cụ kiểm soát giá trị thiếu

### 8.1. COALESCE: chọn giá trị đầu tiên không NULL

```sql
SELECT
    order_id,
    COALESCE(note, '(chưa nhập)') AS note_for_display
FROM orders
ORDER BY order_id;
```

`COALESCE(a, b, c)` trả **đối số đầu tiên không `NULL`** theo quy tắc kiểu của biểu thức. Nếu tất cả đối số là `NULL`, kết quả là `NULL`.

Không nên tự ý dùng `COALESCE(amount, 0)` nếu **`NULL` có nghĩa “chưa tính tiền”** còn 0 nghĩa “đã tính và không phải trả”. Biểu thức dự phòng phải phản ánh đúng nghiệp vụ; nếu không, nó có thể che giấu dữ liệu thiếu.

### 8.2. NULLIF: biến một giá trị đặc biệt thành NULL

`NULLIF(a, b)` trả `NULL` khi `a = b` là TRUE, còn không thì trả `a`.

```sql
SELECT
    NULLIF('', '') AS empty_becomes_null,
    NULLIF('PAID', '') AS status_remains;
```

Hữu ích để chuẩn hóa chuỗi rỗng hoặc **tránh phép chia cho 0**:

```sql
SELECT
    10::NUMERIC / NULLIF(0, 0) AS safe_ratio,
    10::NUMERIC / NULLIF(4, 0) AS normal_ratio;
```

Kết quả lần lượt là `NULL` và `2.5`. `NULLIF` không tự quyết định dữ liệu thiếu có nên chuyển thành 0 hay không; nếu cần giá trị dự phòng, có thể kết hợp `COALESCE` sau khi xét ý nghĩa nghiệp vụ.

### 8.3. Giá trị thiếu có thể làm biểu thức tính toán trở thành NULL

```sql
SELECT
    100 + NULL AS unknown_sum,
    COALESCE(NULL::INTEGER, 0) + 100 AS defaulted_sum;
```

Trong PostgreSQL, kết quả lần lượt là `NULL` và `100`. Không phải cứ số học với `NULL` là nên tự động thay bằng 0: ở dữ liệu tài chính, “không biết” và “bằng 0” có thể mang nghĩa rất khác nhau.

## 9. Bí danh cột: đặt tên có ý nghĩa cho kết quả

**Bí danh cột (column alias)** đổi **tên hiển thị của một biểu thức trong tập kết quả**. Nó không đổi tên cột lưu trong bảng.

```sql
SELECT
    order_id AS ma_don,
    quantity AS so_luong,
    quantity * unit_price AS thanh_tien_truoc_giam
FROM order_items
ORDER BY order_id, line_no;
```

Bí danh giúp:

- Tên cột kết quả thể hiện ý nghĩa nghiệp vụ.
- Biểu thức có tên để hiển thị ở dashboard, API hoặc báo cáo.
- Các cột trùng tên từ nhiều bảng được phân biệt rõ.
- `ORDER BY` có thể tham chiếu một số bí danh kết quả theo quy tắc của RDBMS.

### 9.1. AS có bắt buộc không?

Trong nhiều vị trí, PostgreSQL cho phép bỏ `AS`:

```sql
SELECT quantity * unit_price gross_amount
FROM order_items;
```

Nhưng viết rõ `AS gross_amount` dễ đọc hơn, đặc biệt khi biểu thức dài.

### 9.2. Bí danh có khoảng trắng

Có thể đặt nhãn đầu ra bằng dấu nháy kép trong PostgreSQL:

```sql
SELECT
    order_id AS "Mã đơn",
    quantity * unit_price AS "Thành tiền trước giảm"
FROM order_items;
```

Dấu nháy kép `"..."` trong SQL dùng cho **định danh**, còn nháy đơn `'...'` dùng cho **giá trị chuỗi**.

Bí danh có dấu cách, chữ hoa hoặc ký tự đặc biệt thường phải được trích dẫn khi tham chiếu. Với API và câu SQL được tái sử dụng, tên `snake_case` ngắn, ổn định thường dễ dùng hơn.

### 9.3. Bí danh không phải ràng buộc dữ liệu

Ví dụ đổi tên kết quả từ `unit_price` thành `price_vnd` không có nghĩa SQL đã thực hiện chuyển đổi tiền tệ. Bí danh chỉ là **nhãn**, không biến đổi đơn vị hay kiểu của giá trị.

Nếu cần đổi tiền tệ, phải có công thức, tỷ giá, ngày hiệu lực, quy tắc làm tròn và nguồn tỷ giá phù hợp — rồi mới đặt tên cột kết quả tương ứng.

## 10. Bí danh bảng và truy vấn con

### 10.1. Bí danh bảng giúp viết JOIN rõ ràng

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.ordered_on
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Ở đây:

- `c` là bí danh của `customers`.
- `o` là bí danh của `orders`.
- `c.customer_id` và `o.customer_id` phân biệt rõ hai cột cùng tên.

Khi một bảng đã có bí danh trong PostgreSQL, trong cùng phạm vi `FROM` thường phải tham chiếu nó qua bí danh thay vì tiếp tục dùng tên bảng gốc:

```sql
-- Không phù hợp sau khi đã đặt bí danh c cho customers.
SELECT customers.full_name FROM customers AS c;

-- Đúng.
SELECT c.full_name FROM customers AS c;
```

Không nên dùng bí danh một ký tự khi truy vấn lớn có quá nhiều bảng và khó đọc; những tên như `ord`, `cust` hoặc `item` có thể rõ nghĩa hơn.

### 10.2. Bí danh khi tự JOIN cùng một bảng

Một bảng nhân viên có thể chứa `manager_id` tham chiếu lại `employee_id`. Hai bí danh thể hiện hai **vai trò**:

```sql
-- Ví dụ minh họa cú pháp, giả định đã có bảng employees.
SELECT
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
  ON m.employee_id = e.manager_id;
```

Bí danh `e` là hàng nhân viên, `m` là hàng quản lý. Đây là ví dụ cú pháp độc lập; không chạy trên ba bảng đơn hàng của phần 3 khi chưa tạo `employees`.

### 10.3. Bí danh cho bảng dẫn xuất

```sql
SELECT
    t.order_id,
    t.gross_amount
FROM (
    SELECT
        order_id,
        quantity * unit_price AS gross_amount
    FROM order_items
) AS t
WHERE t.gross_amount > 100000
ORDER BY t.order_id;
```

Subquery trong `FROM` tạo một **bảng dẫn xuất (derived table)**. Bí danh `t` giúp truy vấn ngoài tham chiếu các cột kết quả của subquery.

**Điểm khác biệt:** `gross_amount` được tạo ở **truy vấn trong** nên đã là một cột đầu vào hợp lệ của **truy vấn ngoài**. Điều này khác với cố dùng bí danh `SELECT` trong `WHERE` của **cùng** cấp truy vấn.

## 11. Phạm vi bí danh và thứ tự xử lý logic của SELECT

Một lỗi SQL phổ biến là viết:

```sql
-- Sai trong PostgreSQL: WHERE cùng cấp không nhận bí danh SELECT.
SELECT
    quantity * unit_price AS gross_amount
FROM order_items
WHERE gross_amount > 100000;
```

Vì sao? Khi hình dung **thứ tự xử lý logic** của truy vấn, `WHERE` lọc hàng trước giai đoạn tạo danh sách biểu thức `SELECT` ở cùng cấp. Vì vậy, tên `gross_amount` chưa nằm trong phạm vi của `WHERE`.

### 11.1. Thứ tự xử lý logic, không phải thứ tự thực thi vật lý

Một cách học cơ bản:

```text
FROM / JOIN / ON
    ↓
WHERE
    ↓
GROUP BY
    ↓
HAVING
    ↓
SELECT
    ↓
DISTINCT
    ↓
ORDER BY
    ↓
LIMIT / OFFSET
```

Đây là **mô hình logic để hiểu phạm vi kết quả và phép lọc**, không phải khẳng định RDBMS thực thi tuần tự mọi bước đúng theo thứ tự này. Bộ tối ưu có thể đổi thứ tự tính toán vật lý trong phạm vi vẫn giữ ngữ nghĩa.

### 11.2. Cách 1: lặp biểu thức trong WHERE

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price AS gross_amount
FROM order_items
WHERE quantity * unit_price > 100000
ORDER BY order_id, line_no;
```

Cách này rõ ràng khi biểu thức ngắn. Kết quả có các dòng `(1001,1)` và `(1003,1)`.

### 11.3. Cách 2: dùng CTE để tính một lần về mặt biểu đạt

```sql
WITH item_values AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price AS gross_amount
    FROM order_items
)
SELECT order_id, line_no, gross_amount
FROM item_values
WHERE gross_amount > 100000
ORDER BY order_id, line_no;
```

**CTE (Common Table Expression)** đặt tên cho một kết quả trung gian. Truy vấn ngoài có thể lọc theo `gross_amount` như một cột đầu vào.

Tuy nhiên, không nên khẳng định CTE **buộc** PostgreSQL tính biểu thức đúng một lần ở bộ nhớ hoặc vật hóa một bảng. Tùy phiên bản và hình dạng truy vấn, bộ tối ưu có thể nội tuyến hoặc vật hóa CTE. Đây là công cụ **cấu trúc câu truy vấn**, còn hiệu năng phải đo.

### 11.4. ORDER BY thường dùng được bí danh kết quả

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price AS gross_amount
FROM order_items
ORDER BY gross_amount DESC, order_id, line_no;
```

Trong PostgreSQL, `ORDER BY` có thể tham chiếu tên cột đầu ra `gross_amount`. Đây là một điểm khác với `WHERE`.

### 11.5. GROUP BY và HAVING cần đặc biệt cẩn thận

PostgreSQL cho phép dùng **tên cột đầu ra** trong một số trường hợp `GROUP BY`, nhưng khi tên trùng cột đầu vào, quy tắc phân giải tên có thể khác `ORDER BY`. Vì tính di động và khả năng đọc, nên **viết rõ biểu thức nhóm hoặc tham chiếu qua CTE** khi câu SQL phức tạp.

Ví dụ tổng số đơn theo trạng thái:

```sql
SELECT
    status AS order_status,
    COUNT(*) AS order_count
FROM orders
GROUP BY status
HAVING COUNT(*) >= 1
ORDER BY order_count DESC, order_status;
```

Trong PostgreSQL, `HAVING` của cùng cấp **không dùng trực tiếp bí danh `order_count` trong biểu thức lọc**, nên phải viết `HAVING COUNT(*) >= 1`, hoặc tính số lượng trong CTE rồi lọc ở truy vấn ngoài.

```sql
WITH status_counts AS (
    SELECT status, COUNT(*) AS order_count
    FROM orders
    GROUP BY status
)
SELECT status, order_count
FROM status_counts
WHERE order_count >= 1
ORDER BY order_count DESC;
```

### 11.6. Bí danh không tự động trở thành cột vật lý

Việc `SELECT quantity * unit_price AS gross_amount` không thêm cột `gross_amount` vào `order_items`. Muốn lưu một giá trị dẫn xuất, cần thiết kế riêng như **generated column**, materialized view hoặc cột duy trì bằng logic ghi, đồng thời xét dữ liệu lặp, giao dịch và đồng bộ. Bài này chỉ tập trung **tính và đặt tên giá trị trong truy vấn**.

## 12. Chuyển đổi kiểu dữ liệu: tại sao cần?

SQL có hệ thống kiểu. Một giá trị có thể là `INTEGER`, `BIGINT`, `NUMERIC`, `TEXT`, `DATE`, `TIMESTAMP`, `BOOLEAN`... Các kiểu đó quyết định:

- Phép toán nào hợp lệ.
- So sánh và sắp xếp diễn ra theo quy tắc nào.
- Có giữ phần thập phân hay không.
- Một giá trị chuỗi có thể được hiểu là ngày hoặc số hay không.
- Chỉ mục và bộ tối ưu có thể xử lý biểu thức ra sao.

Ví dụ `'125000'` là một **giá trị được viết dưới dạng chuỗi** ở ngữ cảnh phù hợp, còn `125000` là một **hằng số số**. Việc hệ quản trị chấp nhận một phép so sánh hay phép toán giữa chúng có thể phụ thuộc cơ chế **suy luận kiểu/ép kiểu ngầm định**, không phải bằng chứng rằng hai kiểu luôn tương đương.

### 12.1. Ép kiểu tường minh

Cách theo SQL phổ biến:

```sql
CAST(expression AS target_type)
```

Ví dụ:

```sql
SELECT
    CAST('123' AS INTEGER) AS text_to_int,
    CAST('125000.50' AS NUMERIC(12, 2)) AS text_to_money_number,
    CAST('2026-12-15' AS DATE) AS text_to_date;
```

PostgreSQL còn có toán tử:

```sql
SELECT
    '123'::INTEGER AS text_to_int,
    7::NUMERIC / 2 AS exact_ratio,
    DATE '2026-12-15'::TEXT AS date_as_text;
```

`CAST(... AS ...)` thường dễ di chuyển hơn giữa các RDBMS; `::type` ngắn gọn nhưng không phải cú pháp SQL di động cho mọi hệ.

### 12.2. Chuyển đổi ngầm định

RDBMS có thể tự chọn một kiểu chung khi đánh giá biểu thức, chẳng hạn trong một số phép toán với số nguyên và số thập phân, hoặc khi đối chiếu hằng chuỗi chưa được định kiểu với cột `DATE`.

Ví dụ PostgreSQL cho phép:

```sql
SELECT *
FROM orders
WHERE ordered_on = '2026-12-01';
```

Hệ thống có thể suy luận literal `'2026-12-01'` thành kiểu phù hợp từ `ordered_on`. Tuy nhiên, viết:

```sql
SELECT *
FROM orders
WHERE ordered_on = DATE '2026-12-01';
```

thể hiện rõ hơn đây là **ngày**, không phải văn bản tùy ý.

**Không nên phụ thuộc vào mọi chuyển đổi ngầm định:** cơ chế này khác nhau giữa hệ quản trị, thậm chí giữa kiểu toán hạng, phiên bản và ngữ cảnh. Hãy dùng kiểu tham số đúng trong ứng dụng và `CAST` khi cần chuyển kiểu có chủ đích.

## 13. Phân biệt NUMERIC, INTEGER và kiểu số thực

### 13.1. Số nguyên

`SMALLINT`, `INTEGER` và `BIGINT` biểu diễn các số nguyên với khoảng giá trị tùy kiểu. Chúng phù hợp cho số lượng và các mã ID số nguyên khi miền giá trị đáp ứng.

Phép chia hai `INTEGER` trong PostgreSQL có thể **bỏ phần lẻ** như ví dụ `7 / 2 = 3`. Để tính tỷ lệ, hãy chuyển ít nhất một toán hạng sang kiểu thập phân phù hợp.

### 13.2. NUMERIC/DECIMAL

`NUMERIC(p, s)` và `DECIMAL` được dùng khi cần biểu diễn thập phân chính xác tới số chữ số khai báo, ví dụ đơn giá và tỷ lệ.

```sql
SELECT
    CAST(12.345 AS NUMERIC(6, 2)) AS rounded_value,
    CAST(125000.00 AS NUMERIC(12, 2)) AS amount;
```

Với PostgreSQL, `12.345` khi ép thành `NUMERIC(6,2)` được làm tròn thành `12.35`. Nếu giá trị không thể biểu diễn trong phạm vi `NUMERIC(p,s)`, phép chuyển có thể báo lỗi thay vì tự động biến thành giá trị hợp lệ.

Đừng giả định độ chính xác vô hạn: phép chia số thập phân, thang đo, làm tròn và việc lưu lại vào cột có `scale` cố định đều cần quy tắc rõ ràng.

### 13.3. REAL và DOUBLE PRECISION

Các kiểu số thực dấu phẩy động (*floating point*) thích hợp cho nhiều phép đo khoa học hoặc mô hình số, nhưng **không biểu diễn chính xác mọi phân số thập phân**. Ví dụ, một số thập phân như 0.1 không có biểu diễn nhị phân hữu hạn trong các kiểu dấu phẩy động thông thường.

Với tiền cần chính xác tới đơn vị nhỏ nhất, nên đánh giá:

- `NUMERIC/DECIMAL` với số chữ số phù hợp; hoặc
- Số nguyên biểu diễn **đơn vị tiền nhỏ nhất** (chẳng hạn số đồng hoặc số xu), nếu nghiệp vụ và phạm vi giá trị cho phép.

Tránh dùng `FLOAT` cho số tiền chỉ vì cú pháp ngắn hoặc phép tính có vẻ chạy nhanh. Mức chính xác cần được xác định từ yêu cầu nghiệp vụ.

## 14. CAST có thể thất bại: đừng coi dữ liệu bẩn là số hợp lệ

Không phải mọi chuỗi đều có thể biến thành số hoặc ngày.

```sql
-- Dự kiến thất bại: chuỗi có ký tự không hợp lệ cho INTEGER.
SELECT CAST('12x' AS INTEGER);

-- Dự kiến thất bại: ngày không tồn tại.
SELECT CAST('2026-02-30' AS DATE);
```

Hãy chạy các câu lỗi riêng trong môi trường thực hành. Trong PostgreSQL, lỗi nằm trong giao dịch tường minh có thể làm giao dịch phải `ROLLBACK` trước khi chạy tiếp.

### 14.1. Mã định danh không phải lúc nào cũng nên chuyển sang số

Mã `'00101'` có thể có ý nghĩa khác với `'101'` trong nghiệp vụ, dù chúng cùng cho số nguyên 101 khi ép sang `INTEGER`.

```sql
SELECT
    CAST('00101' AS INTEGER) AS as_number,
    '00101'::TEXT AS as_code;
```

Nếu mã bưu chính, mã sản phẩm, mã nhân sự hoặc số điện thoại cho phép **số 0 ở đầu**, nó thường nên được lưu bằng **kiểu chuỗi** thay vì ép thành số để tính toán.

### 14.2. Kiểm soát dữ liệu trước khi CAST

Với dữ liệu nhập từ file CSV hoặc hệ ngoài, cách an toàn là:

1. Đọc giá trị thô vào vùng staging có kiểu phù hợp, thường là `TEXT` khi dữ liệu chưa được xác thực.
2. Kiểm tra định dạng, miền giá trị, đơn vị, dấu thập phân, múi giờ và giới hạn kích thước.
3. Chỉ chuyển kiểu với những giá trị đã hợp lệ, đồng thời bắt/ghi nhận lỗi có thể xảy ra (kể cả tràn phạm vi số).
4. Chuyển sang bảng chính thức với `NOT NULL`, `CHECK`, `UNIQUE` và `FOREIGN KEY` phù hợp.

Một kiểm tra biểu thức chính quy chỉ chứng minh **hình dạng chuỗi**, không tự bảo đảm số nằm trong phạm vi `BIGINT`, ngày có thực hay định dạng phù hợp với thiết lập phiên làm việc.

Ví dụ dưới đây minh họa kiểm tra sơ bộ trước khi ép kiểu:

```sql
WITH raw_inputs(raw_amount) AS (
    VALUES ('123.45'), ('abc'), ('-5.00')
)
SELECT
    raw_amount,
    CASE
        WHEN raw_amount ~ '^[0-9]+(\.[0-9]{1,2})?$'
            THEN raw_amount::NUMERIC(12, 2)
        ELSE NULL
    END AS parsed_amount
FROM raw_inputs;
```

Trong PostgreSQL, toán tử `~` kiểm tra khớp biểu thức chính quy. Dữ liệu mẫu trả giá trị 123.45, `NULL` và `NULL`. **Đây chỉ là minh họa**, không phải parser chống lỗi hoàn chỉnh: chuỗi số quá lớn vẫn có thể vượt `NUMERIC(12,2)`, và các định dạng tiền tệ khác có thể cần xử lý riêng. Không dùng việc trả `NULL` để che giấu các dòng dữ liệu không hợp lệ trong quy trình nhập có yêu cầu kiểm toán.

## 15. Biểu thức ngày giờ và chuyển đổi kiểu thời gian

### 15.1. Ngày (DATE) và phép cộng số ngày

Cột `orders.ordered_on` có kiểu `DATE`. Trong PostgreSQL, thêm một số nguyên vào `DATE` nghĩa là cộng số ngày:

```sql
SELECT
    order_id,
    ordered_on,
    ordered_on + 7 AS followup_on
FROM orders
ORDER BY order_id;
```

Với đơn 1001, `followup_on` là **2026-12-08**.

Biểu thức này minh họa phép tính ngày, **không phải** quy tắc giao hàng “7 ngày làm việc”. Nếu nghiệp vụ tính ngày làm việc, phải xét cuối tuần, ngày lễ, múi giờ và lịch cụ thể.

### 15.2. Tách thành phần ngày

```sql
SELECT
    order_id,
    EXTRACT(YEAR FROM ordered_on) AS order_year,
    EXTRACT(MONTH FROM ordered_on) AS order_month
FROM orders
ORDER BY order_id;
```

Trong PostgreSQL, `EXTRACT` trả một giá trị kiểu số phù hợp; nếu cần số nguyên để xuất API, có thể ép kiểu có chủ đích:

```sql
SELECT
    order_id,
    EXTRACT(MONTH FROM ordered_on)::INTEGER AS month_number
FROM orders;
```

### 15.3. Tạo nhãn ngày khác với lưu kiểu DATE

```sql
SELECT
    order_id,
    TO_CHAR(ordered_on, 'DD/MM/YYYY') AS display_date
FROM orders
ORDER BY order_id;
```

`TO_CHAR` là hàm định dạng của PostgreSQL, trả về **chuỗi hiển thị**. Sau khi định dạng, `'15/12/2026'` không còn là giá trị `DATE`; sắp xếp văn bản theo ngày–tháng–năm có thể khác với sắp xếp theo thời gian thực.

**Nguyên tắc:** Giữ kiểu `DATE` hoặc `TIMESTAMP` trong lưu trữ, tính toán và bộ lọc; chỉ định dạng thành chuỗi tại tầng hiển thị hoặc khi xuất dữ liệu có yêu cầu cụ thể.

### 15.4. TIMESTAMP và múi giờ

PostgreSQL phân biệt:

- `TIMESTAMP WITHOUT TIME ZONE`: ngày giờ **không kèm thông tin múi giờ**.
- `TIMESTAMP WITH TIME ZONE` (viết ngắn `TIMESTAMPTZ`): biểu diễn một **thời điểm**; cách hiển thị chịu ảnh hưởng múi giờ phiên, và đầu vào có thông tin múi giờ được quy đổi phù hợp.

Chuyển đổi giữa hai loại này có thể phụ thuộc múi giờ phiên. Một biểu thức `::DATE` trên `TIMESTAMPTZ` có thể cho **ngày lịch khác nhau** nếu phiên dùng múi giờ khác nhau.

Vì vậy, đừng ép kiểu ngày giờ chỉ để “bỏ giờ” mà không xác định **ngày theo múi giờ nào**. Với báo cáo theo ngày, cần chọn rõ múi giờ nghiệp vụ trước khi nhóm hoặc lọc.

## 16. Biểu thức trong JOIN, GROUP BY và HAVING

Các biểu thức không chỉ thuộc `SELECT`. Chúng ảnh hưởng kết quả nối, nhóm và lọc.

### 16.1. Biểu thức điều kiện trong JOIN

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | full_name | order_id |
|---:|---|---:|
| 101 | An | 1001 |
| 102 | Bình | 1003 |
| 103 | Chi | *NULL* |

Điều kiện `o.status = 'PAID'` nằm trong `ON` nên chỉ những đơn `PAID` được coi là **đối tác khớp**. Vì dùng `LEFT JOIN`, Chi vẫn xuất hiện với phía đơn bằng `NULL`.

Nếu chuyển điều kiện `o.status = 'PAID'` sang `WHERE`, Chi sẽ bị loại khỏi kết quả. Đây là khác biệt quan trọng giữa điều kiện **xác định phép nối** và điều kiện **lọc sau nối ngoài**.

### 16.2. Tính tổng từ biểu thức

```sql
SELECT
    i.order_id,
    SUM(
        ROUND(
            i.quantity * i.unit_price
            * (1 - i.discount_percent / 100.0),
            2
        )
    ) AS order_net_total
FROM order_items AS i
GROUP BY i.order_id
ORDER BY i.order_id;
```

Theo quy tắc **làm tròn từng dòng đến hai chữ số thập phân rồi cộng**, kết quả là:

| order_id | order_net_total |
|---:|---:|
| 1001 | 305000.00 |
| 1002 | 60000.00 |
| 1003 | 237500.00 |

Lưu ý **`SUM(ROUND(line_amount, 2))`** có thể khác **`ROUND(SUM(line_amount), 2)`** khi có các phần lẻ nhỏ ở nhiều dòng. Quy tắc kế toán phải xác định điểm làm tròn; không nên tùy tiện đổi thứ tự hàm khi tối ưu.

### 16.3. Lọc nhóm bằng HAVING

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count
FROM orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 1
ORDER BY o.customer_id;
```

- `WHERE` chỉ giữ các **đơn đã thanh toán** trước khi nhóm.
- `GROUP BY` gom theo `customer_id`.
- `COUNT(*)` đếm đơn trong từng nhóm.
- `HAVING` lọc **nhóm** có ít nhất một đơn.

Nếu cần **bao gồm khách không có đơn `PAID` với số đếm 0**, phải xuất phát từ `customers` và dùng `LEFT JOIN` cùng `COUNT(o.order_id)`, hoặc một cấu trúc truy vấn tương đương. `HAVING COUNT(*) >= 1` ở ví dụ này chỉ minh họa biểu thức tổng hợp, không phù hợp để hiển thị nhóm không có đơn.

## 17. Chuyển kiểu ảnh hưởng tới khả năng dùng chỉ mục

Một RDBMS thường có thể dùng chỉ mục trên cột khi điều kiện lọc so sánh trực tiếp với giá trị **đúng kiểu**. Nếu bao cột bằng một hàm/ép kiểu, chỉ mục B-tree thông thường trên cột gốc **có thể không áp dụng theo cách tương tự**.

Ví dụ truy vấn nên viết:

```sql
SELECT order_id, ordered_on
FROM orders
WHERE ordered_on >= DATE '2026-12-01'
  AND ordered_on < DATE '2027-01-01';
```

Thay vì chuyển cột `DATE` thành chuỗi để lọc:

```sql
-- Không nên làm như một thói quen tối ưu truy vấn.
SELECT order_id, ordered_on
FROM orders
WHERE CAST(ordered_on AS TEXT) LIKE '2026-12%';
```

Cách thứ hai có các vấn đề:

- Chuyển ngày thành chuỗi chỉ để kiểm tra một khoảng thời gian vốn có thể so sánh bằng kiểu `DATE`.
- Cách hiển thị ngày phụ thuộc thiết lập liên quan và kiểu định dạng.
- Điều kiện trên **biểu thức của cột** có thể không sử dụng chỉ mục trên cột gốc như điều kiện khoảng thời gian.

PostgreSQL có hỗ trợ **expression index** cho những trường hợp phù hợp, nhưng không có nghĩa nên ép kiểu mọi cột. Trước tiên hãy viết điều kiện đúng miền dữ liệu, sau đó đo với `EXPLAIN` và dữ liệu thực tế.

### 17.1. Kiểu tham số trong ứng dụng

Nếu `customer_id` là `BIGINT`, ứng dụng nên truyền một tham số có kiểu số tương ứng, thay vì lắp một chuỗi tùy ý vào văn bản SQL.

Ví dụ ý tưởng với câu truy vấn tham số hóa ở ứng dụng:

```sql
-- $1 là tham số trong ngữ cảnh prepared/parameterized query
-- của PostgreSQL, không phải cú pháp thay giá trị bằng nối chuỗi.
SELECT order_id
FROM orders
WHERE customer_id = $1;
```

**Không ghép dữ liệu người dùng trực tiếp vào chuỗi SQL** để tạo câu truy vấn. Chuyển kiểu bằng `CAST` không phải cơ chế ngăn SQL injection; cần **tham số hóa** cùng xác thực đầu vào theo loại dữ liệu.

## 18. Những lỗi và ngộ nhận thường gặp

| Sai lầm | Hậu quả | Cách viết/hiểu phù hợp |
|---|---|---|
| Dùng `7 / 2` rồi kỳ vọng `3.5` | Phép chia số nguyên cho `3` trong PostgreSQL | Dùng `7::NUMERIC / 2` hoặc một toán hạng thập phân |
| Thiếu dấu ngoặc trong công thức giảm giá | Độ ưu tiên toán tử làm sai công thức | `gross * (1 - percent / 100.0)` |
| Dùng bí danh `SELECT` ngay trong `WHERE` cùng cấp | Lỗi không nhận diện tên ở PostgreSQL | Lặp biểu thức hoặc dùng derived table/CTE |
| Cho rằng bí danh đổi tên cột vật lý | Hiểu nhầm kết quả và lược đồ | Bí danh chỉ tồn tại trong phạm vi truy vấn |
| Dùng `= NULL` | Cho UNKNOWN, không tìm được hàng thiếu giá trị | `IS NULL` |
| Thay mọi `NULL` bằng 0 | Che giấu dữ liệu chưa biết | Chỉ `COALESCE` khi nghiệp vụ cho phép |
| Dùng `''` như thể luôn bằng `NULL` | Nhầm chuỗi rỗng với giá trị thiếu | Xét từng hệ và chuẩn hóa khi cần |
| `CAST('12x' AS INTEGER)` | Lỗi ép kiểu | Xác thực dữ liệu thô trước khi chuyển |
| Ép mã `'00101'` thành số | Mất số 0 đầu, sai định danh | Giữ kiểu chuỗi cho mã có cấu trúc văn bản |
| Lưu tiền bằng số thực không xét sai số | Có thể xuất hiện sai khác thập phân | `NUMERIC` hoặc đơn vị nhỏ nhất dạng số nguyên |
| Dùng `TO_CHAR` rồi sắp xếp thời gian | Có thể ra thứ tự chuỗi, không phải thời gian | Sắp theo `DATE/TIMESTAMP` trước khi định dạng |
| Ép kiểu cột trong `WHERE` tùy tiện | Có thể làm giảm khả năng khai thác chỉ mục | So sánh theo kiểu gốc, đo kế hoạch truy vấn |
| Dùng `LEFT JOIN` rồi đặt điều kiện cột phải trong `WHERE` | Có thể mất các hàng trái không có đối tác | Đưa điều kiện khớp vào `ON` khi cần giữ hàng trái |
| Coi `CASE` là giải pháp cho mọi lỗi | Vẫn có biểu thức không hợp lệ, kiểu không tương thích | Thiết kế biểu thức hợp kiểu, kiểm tra dữ liệu và lỗi |
| Giả định cú pháp `::type` có trên mọi SQL engine | Không di chuyển được truy vấn | Dùng `CAST(... AS ...)` khi cần SQL di động hơn |

## 19. Bài tập tự kiểm tra

### Bài 1. Tính biểu thức số học

Một dòng hàng có `quantity = 4`, `unit_price = 50000` và `discount_percent = 15`.

**Yêu cầu:** Viết biểu thức SQL tính thành tiền trước và sau giảm giá.

**Gợi ý đáp án:**

```sql
SELECT
    4 * 50000 AS gross_amount,
    4 * 50000 * (1 - 15 / 100.0) AS net_amount;
```

Kết quả là `gross_amount = 200000` và `net_amount = 170000`.

### Bài 2. Sửa phép chia số nguyên

Một truy vấn tính tỷ lệ:

```sql
SELECT 2 / 5 * 100 AS percentage;
```

**Hỏi:** Vì sao kết quả trong PostgreSQL là 0? Viết lại để có 40.

**Đáp án:**

```sql
SELECT 2::NUMERIC / 5 * 100 AS percentage;
```

Vì `2 / 5` là phép chia hai số nguyên, phần lẻ bị bỏ trước khi nhân 100.

### Bài 3. Dùng bí danh đúng phạm vi

Đoạn SQL dưới đây sai:

```sql
SELECT quantity * unit_price AS gross_amount
FROM order_items
WHERE gross_amount > 100000;
```

**Yêu cầu:** Sửa bằng CTE.

**Một đáp án:**

```sql
WITH items AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price AS gross_amount
    FROM order_items
)
SELECT *
FROM items
WHERE gross_amount > 100000;
```

Cột `gross_amount` hợp lệ ở truy vấn ngoài vì nó đã là tên cột đầu ra của CTE.

### Bài 4. CASE biểu diễn trạng thái

Viết truy vấn hiển thị `status` là `'PAID'` → “Đã thanh toán”, `'NEW'` → “Mới”, còn lại → “Khác”.

**Một đáp án:**

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'PAID' THEN 'Đã thanh toán'
        WHEN status = 'NEW' THEN 'Mới'
        ELSE 'Khác'
    END AS display_status
FROM orders;
```

### Bài 5. Phân biệt NULL và chuỗi rỗng

Dữ liệu mẫu có đơn 1002 với `note = NULL` và đơn 1003 với `note = ''`.

**Hỏi:** `WHERE note IS NULL` lấy đơn nào? `WHERE note = ''` lấy đơn nào?

**Đáp án:** Truy vấn đầu lấy `1002`, truy vấn thứ hai lấy `1003`. Muốn coi cả hai như thiếu ghi chú, hãy định nghĩa cách chuẩn hóa bằng `NULLIF`/`COALESCE` rõ ràng.

### Bài 6. Xử lý chuyển kiểu lỗi

Dữ liệu nhập ngoài chứa ba mã: `'001'`, `'002'` và `'ABC'`. Hệ thống cần bảo toàn mã sản phẩm như văn bản.

**Hỏi:** Có nên dùng `CAST(code AS INTEGER)` không?

**Đáp án:** **Không.** `'ABC'` sẽ lỗi ép kiểu; `'001'` sẽ mất số 0 đầu. Lưu mã bằng kiểu chuỗi và ràng buộc định dạng theo nghiệp vụ phù hợp hơn.

### Bài 7. Đọc kết quả GROUP BY và alias

Có ba đơn với `status` lần lượt là `PAID`, `NEW`, `PAID`.

**Hỏi:** Truy vấn sau cho kết quả gì?

```sql
SELECT status AS order_status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY order_status;
```

**Đáp án:** Có hai nhóm: `NEW → 1` và `PAID → 2`. Bí danh `order_status` được dùng để sắp kết quả; nhóm vẫn dựa trên cột nguồn `status`.

### Bài 8. Xác định lỗi khi LEFT JOIN

Một truy vấn muốn giữ **mọi khách hàng** và hiển thị đơn `PAID` nếu có:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

**Hỏi:** Vì sao khách chưa có đơn `PAID` biến mất? Sửa thế nào?

**Một đáp án:**

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
```

Điều kiện `status` nằm trong `ON` xác định đối tác khớp mà vẫn giữ khách bên trái.

### Bài 9. Chọn câu đúng

Phát biểu nào chính xác nhất?

A. Bí danh `SELECT` luôn dùng được trong `WHERE` của cùng cấp truy vấn.

B. `CAST` có thể chuyển mọi văn bản tùy ý sang `INTEGER` mà không phát sinh lỗi.

C. Khi tính tỷ lệ, việc lựa chọn kiểu số nguyên hoặc số thập phân có thể làm thay đổi kết quả.

D. Đặt tên bí danh `total_amount` sẽ tự tạo một cột vật lý có cùng tên trong bảng.

**Đáp án:** **C**. A sai về phạm vi bí danh ở PostgreSQL; B sai vì chuyển kiểu có thể thất bại; D sai vì bí danh chỉ đặt tên kết quả.

### Bài 10. Bài tập tổng hợp

Từ các bảng thực hành, hãy trả về `order_id`, ngày đặt, tên khách, trạng thái tiếng Việt và **tổng tiền sau giảm** theo từng đơn. Dữ liệu có thể có đơn chưa có dòng, nên tổng trong trường hợp ấy được biểu diễn là 0 cho mục đích hiển thị.

**Một đáp án:**

```sql
WITH totals AS (
    SELECT
        i.order_id,
        SUM(
            ROUND(
                i.quantity * i.unit_price
                * (1 - i.discount_percent / 100.0),
                2
            )
        ) AS net_total
    FROM order_items AS i
    GROUP BY i.order_id
)
SELECT
    o.order_id,
    o.ordered_on,
    c.full_name AS customer_name,
    CASE o.status
        WHEN 'PAID' THEN 'Đã thanh toán'
        WHEN 'NEW' THEN 'Mới'
        ELSE 'Đã hủy'
    END AS status_label,
    COALESCE(t.net_total, 0)::NUMERIC(14, 2) AS order_net_total
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN totals AS t
  ON t.order_id = o.order_id
ORDER BY o.order_id;
```

Kết quả theo dữ liệu mẫu: đơn 1001 của An có tổng **305000**; đơn 1002 của An có tổng **60000**; đơn 1003 của Bình có tổng **237500**. Ví dụ sử dụng một CTE để tránh nhân hàng khi lấy tổng theo đơn, bí danh để phân biệt cột, `CASE` để tạo nhãn và `COALESCE` để xử lý đơn không có dòng.

## 20. Tổng kết

- **Biểu thức SQL** tạo ra giá trị từ cột, hằng, toán tử và hàm; các biểu thức có thể được dùng trong `SELECT`, `WHERE`, `ON`, `GROUP BY`, `HAVING` và `ORDER BY`.
- **Bí danh `AS`** đặt tên cột kết quả, bảng hoặc bảng dẫn xuất; nó không đổi lược đồ vật lý. Trong PostgreSQL, `WHERE` cùng cấp không thể dùng ngay bí danh mới tạo trong `SELECT`; CTE hoặc bảng dẫn xuất giúp tái sử dụng biểu thức.
- **Chuyển đổi kiểu** bằng `CAST(... AS ...)` hoặc `::type` (PostgreSQL) giúp biểu đạt ý định rõ ràng. Kiểu của toán hạng quyết định phép chia, độ chính xác, so sánh và cách xử lý lỗi.
- **`NULL` không phải 0 hay chuỗi rỗng**. Cần hiểu logic ba giá trị và dùng `IS NULL`, `COALESCE`, `NULLIF` hoặc `CASE` theo đúng quy tắc nghiệp vụ.
- **Giữ kiểu dữ liệu gốc khi lọc và tính toán** nếu có thể; định dạng chuỗi dành cho hiển thị. Tránh ép kiểu cột tùy tiện và đo ảnh hưởng chỉ mục bằng công cụ truy vấn của hệ quản trị.
- **Thực hành SQL hiệu quả bắt đầu từ tính đúng đắn:** định nghĩa rõ công thức, đơn vị, thời điểm, kiểu dữ liệu, điều kiện nối và cách làm tròn trước khi tối ưu.

Nắm vững biểu thức, bí danh và chuyển đổi kiểu giúp người học xây dựng câu truy vấn **dễ đọc, đúng ý nghĩa, có thể kiểm chứng**, tạo nền tảng cho các chủ đề SQL nâng cao, tổng hợp dữ liệu, giao dịch và thiết kế hệ quản trị cơ sở dữ liệu.

