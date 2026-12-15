# NULL trong điều kiện lọc, phép phủ định và NOT IN

Giả sử hệ thống bán hàng cần lọc **những đơn không dùng mã giảm giá `SALE10`**. Một lập trình viên viết:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

Truy vấn trả về các đơn dùng mã khác `SALE10`, nhưng **không trả những đơn chưa có mã giảm giá**, nếu chúng được lưu bằng `NULL`. Kết quả có thể gây ngạc nhiên: “không dùng `SALE10`” theo ngôn ngữ đời thường có vẻ bao gồm cả trường hợp không có mã, còn SQL phải tuân theo **logic ba giá trị** của `NULL`.

Một bẫy khác nguy hiểm hơn xuất hiện trong `NOT IN`: chỉ **một giá trị `NULL`** trong danh sách hoặc truy vấn con có thể khiến những hàng không khớp với bất kỳ giá trị thực nào **không được chọn**. Bài học này giải thích cách hoạt động ấy và cách sửa đúng theo yêu cầu nghiệp vụ.

Trong chương **NULL và phép so sánh** của mô-đun **DATABASE_FUNDAMENTALS**, việc hiểu `NULL` là nền tảng để viết SQL chính xác, thiết kế cột và ràng buộc toàn vẹn, kết hợp bảng theo khóa, kiểm soát dữ liệu thiếu và xây dựng truy vấn báo cáo đáng tin cậy. Các ví dụ dưới đây sử dụng SQL thông dụng, lấy PostgreSQL làm ngữ cảnh minh họa; một vài cú pháp và tối ưu hóa có thể khác theo DBMS.

## 1. NULL đại diện cho điều gì?

`NULL` là dấu hiệu **không có một giá trị xác định được lưu cho thuộc tính đó**. Nó không mặc nhiên có nghĩa “sai”, “không”, “bằng 0” hay “chuỗi rỗng”.

| Giá trị lưu | Diễn giải trong ví dụ mã giảm giá |
| --- | --- |
| `'SALE10'` | Đơn được ghi nhận với mã `SALE10`. |
| `'VIP'` | Đơn được ghi nhận với mã `VIP`. |
| `''` | Chuỗi rỗng; nếu được phép lưu, ý nghĩa phải do ứng dụng định nghĩa. |
| `NULL` | Không có mã giảm giá xác định trong cột; có thể là “không áp dụng”, “chưa biết” hoặc “chưa ghi nhận” tùy hợp đồng dữ liệu. |

Điểm cuối rất quan trọng: **SQL không tự biết nguyên nhân thiếu dữ liệu**. Nếu cần phân biệt “không có mã”, “chưa kiểm tra” và “dữ liệu bị lỗi”, một cột nullable có thể không đủ. Có thể cần cột trạng thái bổ sung hoặc quy tắc nhập liệu để làm rõ ý nghĩa.

Trong biểu thức SQL:

- `2 = 2` cho `TRUE`.
- `2 = 3` cho `FALSE`.
- `2 = NULL`, `NULL = 2` và `NULL = NULL` đều cho **UNKNOWN** theo ngữ nghĩa so sánh SQL thông thường.

`UNKNOWN` là một **kết quả chân lý của biểu thức**, không phải một giá trị Boolean thực được lưu trong cột. Việc dùng `IS NULL` là cách kiểm tra trực tiếp tình trạng thiếu giá trị.

## 2. Ba giá trị chân lý: TRUE, FALSE và UNKNOWN

SQL áp dụng **logic ba giá trị** trong các biểu thức điều kiện có liên quan đến `NULL`. Có ba kết quả có thể xảy ra:

| Kết quả điều kiện | Ý nghĩa trong SQL |
| --- | --- |
| **TRUE** | Điều kiện được xác định là đúng. |
| **FALSE** | Điều kiện được xác định là sai. |
| **UNKNOWN** | Không thể xác định đúng hay sai theo quy tắc logic SQL. |

### 2.1. Phép phủ định NOT

| Điều kiện `p` | `NOT p` |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Vì vậy `NOT (discount_code = 'SALE10')` **không biến** kết quả UNKNOWN thành TRUE. Khi `discount_code` là `NULL`, phép so sánh `discount_code = 'SALE10'` là UNKNOWN; phủ định nó vẫn UNKNOWN.

### 2.2. AND và OR

| `p AND q` | q = TRUE | q = FALSE | q = UNKNOWN |
| --- | --- | --- | --- |
| p = TRUE | TRUE | FALSE | UNKNOWN |
| p = FALSE | FALSE | FALSE | FALSE |
| p = UNKNOWN | UNKNOWN | FALSE | UNKNOWN |

| `p OR q` | q = TRUE | q = FALSE | q = UNKNOWN |
| --- | --- | --- | --- |
| p = TRUE | TRUE | TRUE | TRUE |
| p = FALSE | TRUE | FALSE | UNKNOWN |
| p = UNKNOWN | TRUE | UNKNOWN | UNKNOWN |

Các bảng này giúp kiểm tra đúng các tổ hợp:

- `FALSE AND UNKNOWN` là FALSE: chỉ cần một điều kiện đã sai thì cả phép AND sai.
- `TRUE OR UNKNOWN` là TRUE: chỉ cần một điều kiện đúng thì cả phép OR đúng.
- `TRUE AND UNKNOWN` và `FALSE OR UNKNOWN` đều là UNKNOWN.
- `NOT UNKNOWN` vẫn là UNKNOWN.

**Không thể đồng nhất UNKNOWN với FALSE trong mọi phép logic.** Chúng chỉ có cùng tác động ở một số ngữ cảnh lọc, đặc biệt là `WHERE`.

### 2.3. WHERE chỉ giữ những hàng có kết quả TRUE

Giả sử điều kiện `WHERE` được đánh giá như sau:

| Bản ghi | Kết quả điều kiện | `WHERE` có giữ hàng? |
| --- | --- | --- |
| A | TRUE | Có |
| B | FALSE | Không |
| C | UNKNOWN | Không |

Vì `WHERE` chỉ giữ **TRUE**, một hàng bị loại **không có nghĩa** điều kiện đã được chứng minh là FALSE; nó cũng có thể là UNKNOWN.

Điều này giúp lý giải gần như tất cả lỗi lọc phổ biến liên quan đến `NULL`, `NOT` và `NOT IN`.

## 3. Dữ liệu mẫu: đơn hàng và khách hàng

Để các ví dụ có thể kiểm chứng, giả sử tạo ba bảng. Đây là lược đồ minh họa bằng SQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status VARCHAR(20) NOT NULL,
    discount_code VARCHAR(20),
    delivered_at DATE
);

CREATE TABLE blocked_customers (
    entry_id BIGINT PRIMARY KEY,
    customer_id BIGINT
);

INSERT INTO customers (customer_id, full_name) VALUES
    (1, 'Lan'),
    (2, 'Minh'),
    (3, 'Hòa'),
    (4, 'An');

INSERT INTO orders
    (order_id, customer_id, status, discount_code, delivered_at)
VALUES
    (101, 1, 'paid',      NULL,     NULL),
    (102, 2, 'shipped',   'SALE10', NULL),
    (103, 1, 'delivered', NULL,    '2026-12-10'),
    (104, 3, 'cancelled', 'VIP',    NULL),
    (105, 4, 'pending',   NULL,     NULL);

INSERT INTO blocked_customers (entry_id, customer_id) VALUES
    (1, 2),
    (2, NULL);
```

Tập dữ liệu `orders` hiện có:

| order_id | customer_id | status | discount_code | delivered_at |
| ---: | ---: | --- | --- | --- |
| 101 | 1 | paid | **NULL** | NULL |
| 102 | 2 | shipped | SALE10 | NULL |
| 103 | 1 | delivered | **NULL** | 2026-12-10 |
| 104 | 3 | cancelled | VIP | NULL |
| 105 | 4 | pending | **NULL** | NULL |

Và `blocked_customers` có hai dòng:

| entry_id | customer_id |
| ---: | ---: |
| 1 | 2 |
| 2 | **NULL** |

`blocked_customers.customer_id` cố ý **cho phép `NULL`** nhằm mô tả dữ liệu thiếu hoặc chưa được làm sạch. Trong thiết kế nghiệp vụ thực tế, nếu một mục “khách bị chặn” bắt buộc phải có mã khách hàng, nên dùng `NOT NULL` và kiểm soát dữ liệu nguồn. Bài này giữ `NULL` để phân tích hệ quả truy vấn.

## 4. So sánh bằng =, <>, IS NULL và IS NOT NULL

### 4.1. So sánh thông thường không nhận diện NULL

Truy vấn sau **không trả về đơn nào**:

```sql
SELECT order_id
FROM orders
WHERE discount_code = NULL;
```

Kể cả những đơn 101, 103, 105 có `discount_code IS NULL`, phép `discount_code = NULL` vẫn đánh giá UNKNOWN, không phải TRUE.

Điều tương tự xảy ra với phép khác:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> NULL;
```

Kết quả vẫn **không có hàng nào**. Toán tử `<>` không thể tự tìm “giá trị khác NULL”.

### 4.2. Dùng IS NULL và IS NOT NULL

Tìm những đơn **không có giá trị mã giảm giá**:

```sql
SELECT order_id
FROM orders
WHERE discount_code IS NULL
ORDER BY order_id;
```

Kết quả: **101, 103, 105**.

Tìm những đơn có **mã giảm giá xác định**:

```sql
SELECT order_id
FROM orders
WHERE discount_code IS NOT NULL
ORDER BY order_id;
```

Kết quả: **102, 104**.

| Điều kiện | Khi cột là `'VIP'` | Khi cột là `NULL` |
| --- | --- | --- |
| `col = 'SALE10'` | FALSE | UNKNOWN |
| `col <> 'SALE10'` | TRUE | UNKNOWN |
| `NOT (col = 'SALE10')` | TRUE | UNKNOWN |
| `col IS NULL` | FALSE | TRUE |
| `col IS NOT NULL` | TRUE | FALSE |

`IS NULL` và `IS NOT NULL` là **vị từ kiểm tra tình trạng thiếu giá trị**, luôn trả TRUE hoặc FALSE trong ngữ nghĩa SQL thông thường.

### 4.3. Khi “không bằng X” có bao gồm NULL?

Hỏi: **“Những đơn không dùng mã `SALE10`”** có bao gồm đơn không có mã giảm giá không?

Nếu **không bao gồm trường hợp thiếu giá trị**, có thể viết:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
ORDER BY order_id;
```

Kết quả: **104**. Đây là các đơn có **mã đã biết và khác `SALE10`**.

Nếu **bao gồm cả đơn thiếu mã giảm giá**, phải diễn đạt:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
   OR discount_code IS NULL
ORDER BY order_id;
```

Kết quả: **101, 103, 104, 105**.

Hai câu SQL đều có thể hợp lệ; khác biệt là **định nghĩa nghiệp vụ đối với `NULL`**.

## 5. Phủ định NOT không đơn giản là “lấy mọi hàng còn lại”

Xét truy vấn:

```sql
SELECT order_id
FROM orders
WHERE discount_code = 'SALE10';
```

Nó trả về **102**.

Đổi thành phủ định:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

Kết quả chỉ có **104**, không phải bốn đơn còn lại. Các đơn 101, 103, 105 có `NULL` khiến điều kiện phủ định là **UNKNOWN**, nên `WHERE` loại bỏ.

| order_id | discount_code | `col = 'SALE10'` | `NOT (col = 'SALE10')` | Được giữ trong truy vấn phủ định? |
| ---: | --- | --- | --- | --- |
| 101 | NULL | UNKNOWN | UNKNOWN | Không |
| 102 | SALE10 | TRUE | FALSE | Không |
| 103 | NULL | UNKNOWN | UNKNOWN | Không |
| 104 | VIP | FALSE | TRUE | Có |
| 105 | NULL | UNKNOWN | UNKNOWN | Không |

### 5.1. Phủ định biểu thức kết hợp AND/OR

Ví dụ cần lọc những đơn **không bị hủy và không dùng SALE10**, theo quy tắc **đơn không có mã được tính là không dùng SALE10**.

Viết ngắn:

```sql
SELECT order_id
FROM orders
WHERE NOT (
    status = 'cancelled'
    OR discount_code = 'SALE10'
);
```

**Không trả hàng nào.** Các đơn 101, 103, 105 có `status = 'cancelled'` là FALSE, nhưng `discount_code = 'SALE10'` là UNKNOWN. Khi đó `FALSE OR UNKNOWN` là UNKNOWN; `NOT UNKNOWN` vẫn UNKNOWN.

Viết đúng theo quy tắc đã nêu:

```sql
SELECT order_id
FROM orders
WHERE status <> 'cancelled'
  AND (
      discount_code <> 'SALE10'
      OR discount_code IS NULL
  )
ORDER BY order_id;
```

Kết quả: **101, 103, 105**.

### 5.2. Luật De Morgan vẫn có ý nghĩa, nhưng UNKNOWN không biến mất

Trong logic ba giá trị SQL thông thường, hai biểu thức sau tương đương về giá trị chân lý:

```sql
NOT (p OR q)
(NOT p) AND (NOT q)
```

Tương tự:

```sql
NOT (p AND q)
(NOT p) OR (NOT q)
```

Tuy nhiên, **đổi hình thức bằng luật De Morgan không biến UNKNOWN thành TRUE**. Nếu `p` hoặc `q` có thể UNKNOWN, hai vế tương đương vẫn có thể là UNKNOWN.

Khi dùng `AND`, `OR`, `NOT`, nên **dùng ngoặc** để làm rõ ý định và tránh dựa vào thứ tự ưu tiên toán tử khi mã được chỉnh sửa.

## 6. IN kiểm tra thành viên; NOT IN có thể gây bẫy NULL

`IN` là cách viết ngắn để kiểm tra một biểu thức có khớp với **ít nhất một** giá trị trong tập hay không:

```sql
discount_code IN ('SALE10', 'VIP')
```

Với các giá trị **không chứa `NULL`**, có thể hình dung:

```text
x IN (a, b)     tương đương logic với (x = a) OR (x = b)
x NOT IN (a, b) tương đương logic với (x <> a) AND (x <> b)
```

Với `NULL`, các phép so sánh bên trong có thể là UNKNOWN, khiến `IN` hoặc `NOT IN` cũng thành UNKNOWN.

### 6.1. Một NULL trong tập bên phải thay đổi điều gì?

Xét:

```sql
SELECT 1
WHERE 1 NOT IN (2, NULL);
```

Trực giác có thể nghĩ “1 khác 2 và không khớp NULL, vậy chọn 1”. Nhưng SQL đánh giá:

```text
1 NOT IN (2, NULL)
≡ (1 <> 2) AND (1 <> NULL)
≡ TRUE AND UNKNOWN
≡ UNKNOWN
```

`WHERE` không giữ hàng có điều kiện UNKNOWN, nên truy vấn không trả hàng nào.

| Biểu thức | Kết quả `IN` | Kết quả `NOT IN` |
| --- | --- | --- |
| `2 IN (2, NULL)` | TRUE | FALSE |
| `1 IN (2, NULL)` | UNKNOWN | UNKNOWN |
| `NULL IN (2, NULL)` | UNKNOWN | UNKNOWN |
| `1 IN (2, 4)` | FALSE | TRUE |
| `2 IN (2, 4)` | TRUE | FALSE |

**Quy tắc:** nếu tập bên phải của `NOT IN` chứa `NULL`, một giá trị bên trái **không khớp với giá trị xác định nào** sẽ dẫn đến UNKNOWN, chứ không tự động TRUE. Nếu đã có một giá trị bằng nhau, `NOT IN` là FALSE.

### 6.2. Bẫy với truy vấn con NOT IN

Yêu cầu: **“Lấy những khách hàng không nằm trong danh sách bị chặn.”**

Viết:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
)
ORDER BY c.customer_id;
```

Tập phía phải lấy từ `blocked_customers` là **`{2, NULL}`**.

| Khách | So với 2 | So với NULL | Kết quả `NOT IN` | Được giữ? |
| --- | --- | --- | --- | --- |
| Lan (ID 1) | `1 <> 2` → TRUE | `1 <> NULL` → UNKNOWN | UNKNOWN | Không |
| Minh (ID 2) | `2 <> 2` → FALSE | `2 <> NULL` → UNKNOWN | FALSE | Không |
| Hòa (ID 3) | TRUE | UNKNOWN | UNKNOWN | Không |
| An (ID 4) | TRUE | UNKNOWN | UNKNOWN | Không |

**Kết quả: không có hàng nào**, mặc dù chỉ có ID 2 bị chặn theo dữ liệu xác định.

```mermaid
flowchart TD
    A["customer_id NOT IN (2, NULL)"] --> B{"Có khớp một giá trị xác định?"}
    B -->|Có, ví dụ ID 2| C["FALSE: không chọn"]
    B -->|Không, ví dụ ID 1| D["Phải so với NULL"]
    D --> E["UNKNOWN"]
    E --> F["WHERE loại hàng"]
    G["Giải pháp: NOT EXISTS hoặc loại NULL ở tập phải"] --> H["Chọn đúng theo ngữ nghĩa nghiệp vụ"]
```

Hệ quả này đặc biệt dễ gặp khi danh sách loại trừ lấy từ **một cột nullable trong subquery** và người viết không kiểm soát chất lượng dữ liệu nguồn.

### 6.3. Trường hợp đặc biệt: tập phải rỗng

Đừng ghi nhớ quy tắc sai rằng “toán hạng bên trái là `NULL` thì `NOT IN` **luôn** trả UNKNOWN”. Nếu **truy vấn con bên phải không có hàng nào**, phép kiểm tra `IN` với tập rỗng là FALSE và `NOT IN` là TRUE, kể cả khi bên trái là `NULL`.

Ví dụ:

```sql
SELECT CASE
    WHEN NULL NOT IN (
        SELECT b.customer_id
        FROM blocked_customers AS b
        WHERE 1 = 0
    )
    THEN 'TRUE'
    ELSE 'NOT_TRUE'
END AS result;
```

Kết quả là **`TRUE`** vì truy vấn con chắc chắn rỗng.

Tương tự, `NOT EXISTS` với truy vấn con rỗng cũng trả TRUE. Đây là tính chất của kiểm tra **thành viên trong một tập rỗng**, không có phép so sánh trực tiếp `NULL <> value` nào được thực hiện.

## 7. Cách viết an toàn hơn: NOT EXISTS, lọc NULL và anti join

Một truy vấn loại trừ đúng cần xác định **quan hệ nào được coi là một kết quả khớp**. Với yêu cầu “khách không bị chặn bằng mã khách hàng”, mã phải bằng nhau và dữ liệu `NULL` ở bảng chặn không được coi là một mã khách hàng hợp lệ.

### 7.1. NOT EXISTS: kiểm tra không có hàng khớp

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | full_name |
| ---: | --- |
| 1 | Lan |
| 3 | Hòa |
| 4 | An |

**Vì sao hoạt động?** Với khách 1, 3 và 4, truy vấn con không tìm thấy hàng `b.customer_id = c.customer_id` có kết quả TRUE. Hàng `b.customer_id IS NULL` không thỏa điều kiện bằng, nên không tạo ra một kết quả khớp. `NOT EXISTS` trả TRUE khi **không có hàng khớp**.

`EXISTS` / `NOT EXISTS` trả TRUE hoặc FALSE tùy **truy vấn con có hàng hay không**, không bị “nhiễm UNKNOWN” chỉ vì một cột của hàng nào đó có `NULL`. Điều kiện bên trong truy vấn con vẫn sử dụng logic ba giá trị bình thường.

`SELECT 1` chỉ nêu rằng **không cần giá trị cột cụ thể**, vì `EXISTS` kiểm tra sự tồn tại của hàng; `SELECT *` thường cho cùng ngữ nghĩa trong trường hợp này.

### 7.2. Lọc NULL khỏi tập phải trước khi dùng NOT IN

Nếu **cột bên trái được bảo đảm `NOT NULL`** như `customers.customer_id` là khóa chính, có thể dùng:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
    WHERE b.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

Kết quả cũng là **1, 3, 4**. Bộ lọc `IS NOT NULL` loại giá trị có thể khiến `NOT IN` cho UNKNOWN ở các khách không khớp.

**Lưu ý:** cách này vẫn cần xem xét **NULL ở vế trái** nếu cột so sánh cho phép thiếu giá trị. Với vế trái nullable và tập phải không rỗng, `NULL NOT IN (...)` thường vẫn UNKNOWN; `NOT EXISTS` lại có thể coi hàng bên trái thiếu mã là “không có hàng khớp”. Phải định nghĩa rõ có muốn đưa các bản ghi thiếu mã vào kết quả hay không.

### 7.3. LEFT JOIN ... IS NULL để chọn hàng không khớp

Một cách diễn đạt khác:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN blocked_customers AS b
    ON b.customer_id = c.customer_id
WHERE b.entry_id IS NULL
ORDER BY c.customer_id;
```

Kết quả: **1, 3, 4**.

Ở đây `b.entry_id` là khóa chính **không thể `NULL` khi thật sự có hàng `b` khớp**. Vì vậy `b.entry_id IS NULL` là dấu hiệu đáng tin cậy rằng `LEFT JOIN` không tìm thấy hàng tương ứng.

Không nên chọn tùy tiện **một cột nullable của phía phải** để kiểm tra không khớp: nếu cột đó là `NULL` trong một hàng khớp có thật, `WHERE right_column IS NULL` có thể giữ nhầm hàng.

### 7.4. Chọn cách nào?

| Cách | Khi nào dễ dùng | Điều kiện cần kiểm tra |
| --- | --- | --- |
| `NOT EXISTS` với tương quan khóa | Mặc định dễ diễn đạt “không tồn tại bản ghi khớp”. | Xác định đúng điều kiện khớp, đặc biệt với khóa nullable và ngữ nghĩa của `NULL`. |
| `NOT IN` + lọc `IS NOT NULL` ở subquery | Vế trái được bảo đảm không `NULL`; muốn giữ `NOT IN`. | Subquery không trả `NULL`; xem xét khi tập phải rỗng và khi vế trái nullable. |
| `LEFT JOIN ... WHERE right_non_null_key IS NULL` | Cần biểu diễn anti join bằng phép nối trái. | Kiểm tra bằng cột phía phải được bảo đảm không `NULL` khi có hàng khớp. |

Không có cách nào luôn nhanh hơn trong mọi DBMS. Hệ quản trị có thể tối ưu các dạng thành phép **anti join** tương đương tùy ràng buộc, thống kê và chỉ mục. Để quyết định về hiệu năng, cần xem **kế hoạch thực thi** trên dữ liệu thực tế; trước hết phải chọn **ngữ nghĩa đúng**.

## 8. NULL ở vế trái: làm rõ “không khớp” hay “thiếu định danh”

Giả sử một hệ nhập dữ liệu có bảng `external_orders` với cột `customer_id` cho phép `NULL`. Có hai yêu cầu nghiệp vụ khác nhau:

1. **Loại trừ khách bị chặn; bản ghi chưa biết khách thuộc hàng cần xác minh**. Khi đó có thể cần **loại riêng các hàng có `customer_id IS NULL`** khỏi truy vấn danh sách hợp lệ.
2. **Chỉ tìm các bản ghi không có quan hệ khớp trong danh sách bị chặn**, kể cả khi chưa biết mã khách. Khi đó `NOT EXISTS` với phép `=` thông thường có thể giữ hàng thiếu mã, vì không có phép so sánh nào ra TRUE.

Ví dụ cho cách thứ nhất:

```sql
SELECT e.external_order_id
FROM external_orders AS e
WHERE e.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers AS b
      WHERE b.customer_id = e.customer_id
  );
```

`external_orders` là **bảng giả định** trong ví dụ này. Điều kiện `e.customer_id IS NOT NULL` thể hiện rõ rằng bản ghi thiếu mã không được coi là khách hợp lệ.

### 8.1. So sánh NULL an toàn: IS DISTINCT FROM

Một số hệ SQL, trong đó có PostgreSQL, hỗ trợ:

```sql
a IS DISTINCT FROM b
a IS NOT DISTINCT FROM b
```

Hai vị từ này xử lý `NULL` theo quy tắc so sánh có kết quả xác định:

| a | b | `a = b` | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` |
| --- | --- | --- | --- | --- |
| 1 | 1 | TRUE | TRUE | FALSE |
| 1 | 2 | FALSE | FALSE | TRUE |
| 1 | NULL | UNKNOWN | FALSE | TRUE |
| NULL | NULL | UNKNOWN | TRUE | FALSE |

Nếu nghiệp vụ muốn coi **hai giá trị `NULL` là cùng một giá trị thiếu** khi so khớp, có thể dùng `IS NOT DISTINCT FROM`. Chẳng hạn:

```sql
SELECT e.external_order_id
FROM external_orders AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id IS NOT DISTINCT FROM e.customer_id
);
```

Trong ví dụ này, một hàng `b.customer_id IS NULL` sẽ **khớp với** hàng `e.customer_id IS NULL`; do đó `NOT EXISTS` loại hàng thiếu mã. Đây là **một quy tắc nghiệp vụ cụ thể**, không phải mặc định đúng trong mọi trường hợp.

Các DBMS khác nhau về hỗ trợ cú pháp so sánh an toàn với `NULL`. Khi cần tính di động của SQL, hãy kiểm tra cú pháp và hành vi trên hệ đích.

### 8.2. COALESCE có thể che lấp khác biệt nghiệp vụ

`COALESCE(x, fallback)` trả giá trị đầu tiên không `NULL`. Ví dụ:

```sql
SELECT order_id,
       COALESCE(discount_code, 'NO_CODE') AS display_discount
FROM orders
ORDER BY order_id;
```

Hàm này hữu ích để **hiển thị nhãn** hoặc chủ động ánh xạ giá trị thiếu. Nhưng:

```sql
COALESCE(discount_code, 'NONE') <> 'SALE10'
```

chỉ đúng với ngữ nghĩa “thiếu mã được coi là mã khác SALE10” nếu `'NONE'` là ký hiệu thay thế được lựa chọn và không gây trùng lẫn với mã nghiệp vụ thật. Đừng tự động đổi `NULL` thành `0` hoặc `FALSE` trong mọi phép tính: “chưa biết”, “không có” và “bằng không” có thể là ba trường hợp khác nhau.

## 9. NULL khi JOIN: điều kiện ON và WHERE có thể làm thay đổi kết quả

Với **INNER JOIN**, hàng chỉ tham gia nối khi điều kiện `ON` là TRUE. Nếu so sánh hai giá trị bằng nhau mà một bên là `NULL`, biểu thức thường UNKNOWN, nên không tạo ghép.

Với **LEFT JOIN**, khác biệt còn rõ hơn: các hàng bên trái vẫn được giữ khi không có hàng bên phải khớp, và các cột bên phải được điền `NULL`.

Ví dụ cần hiển thị **mọi khách** cùng mã thuộc danh sách bị chặn nếu có:

```sql
SELECT c.customer_id, c.full_name, b.entry_id
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Khách 2 có `entry_id = 1`; khách 1, 3, 4 có `entry_id IS NULL` vì không khớp.

Nếu đặt một điều kiện lọc phía phải trong `WHERE`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
WHERE b.customer_id = 2;
```

những hàng không khớp bị loại do `b.customer_id` là `NULL`, nên phép nối trái trong ví dụ **cho kết quả tương tự inner join khi lọc**. Điều kiện lọc này không giúp giữ mọi khách như ý định ban đầu.

Nếu muốn **giữ mọi khách**, đồng thời chỉ ghép thông tin bên phải khi mã bị chặn là 2, có thể đặt điều kiện phụ trong `ON`:

```sql
SELECT c.customer_id, c.full_name, b.entry_id
FROM customers AS c
LEFT JOIN blocked_customers AS b
  ON b.customer_id = c.customer_id
 AND b.customer_id = 2
ORDER BY c.customer_id;
```

**Phân biệt:** `ON` định nghĩa điều kiện ghép, còn `WHERE` lọc các hàng kết quả sau ghép logic. Với outer join, chuyển điều kiện từ `ON` sang `WHERE` có thể thay đổi tập hàng, đặc biệt khi cột của phía không khớp chứa `NULL`.

## 10. NULL trong CHECK, HAVING và hàm tổng hợp

Cách xử lý UNKNOWN khác nhau theo ngữ cảnh SQL; không nên lấy quy tắc của `WHERE` áp dụng máy móc cho mọi nơi.

### 10.1. CHECK thường chấp nhận UNKNOWN

Ví dụ:

```sql
CREATE TABLE discount_rules (
    rule_id BIGINT PRIMARY KEY,
    percent_off DECIMAL(5, 2),
    CHECK (percent_off >= 0 AND percent_off <= 100)
);
```

Nếu `percent_off` là `NULL`, biểu thức `CHECK` có thể đánh giá thành UNKNOWN, nhưng **ràng buộc `CHECK` trong SQL thông thường không coi UNKNOWN là vi phạm**. Muốn bắt buộc phải có phần trăm, khai báo thêm:

```sql
percent_off DECIMAL(5, 2) NOT NULL
```

Đây là lý do `CHECK (col IN (...))` không thay thế được `NOT NULL` khi cột là bắt buộc.

### 10.2. HAVING cũng chỉ giữ nhóm có điều kiện TRUE

Với một bảng tổng hợp hoặc truy vấn nhóm, `HAVING` lọc những nhóm có điều kiện TRUE. Một biểu thức `HAVING` cho UNKNOWN không giữ nhóm đó.

Lấy ví dụ:

```sql
SELECT customer_id, MAX(delivered_at) AS latest_delivery
FROM orders
GROUP BY customer_id
HAVING MAX(delivered_at) >= DATE '2026-12-01';
```

Chỉ khách **1** có đơn đã giao với `delivered_at` xác định và từ ngày 01/12/2026. Với khách chỉ có `NULL` trong `delivered_at`, `MAX(delivered_at)` trả `NULL`, phép so sánh là UNKNOWN và nhóm bị loại.

### 10.3. COUNT(*) và COUNT(col) khác nhau

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(discount_code) AS orders_with_known_code
FROM orders;
```

Kết quả:

| total_orders | orders_with_known_code |
| ---: | ---: |
| 5 | 2 |

`COUNT(*)` đếm mọi hàng; `COUNT(discount_code)` chỉ đếm các giá trị không `NULL`. Nhiều hàm tổng hợp như `SUM`, `AVG` và `MAX` thường bỏ qua giá trị `NULL`; nếu không có giá trị đầu vào xác định, kết quả của nhiều hàm tổng hợp này có thể là `NULL`, trong khi `COUNT` trả một số đếm.

Vì vậy, khi phân tích số liệu, phải phân biệt “không có dữ liệu đo”, “kết quả đo bằng 0” và “không có bản ghi”.

## 11. Cách thiết kế để giảm lỗi NOT IN và phủ định

Quy tắc tốt nhất không chỉ nằm ở SQL; nó bắt đầu từ **lược đồ và quy định dữ liệu**.

1. **Dùng `NOT NULL` cho dữ liệu bắt buộc.** Nếu một hàng trong danh sách bị chặn bắt buộc phải có mã khách, cột `blocked_customers.customer_id` nên được kiểm soát chặt, và có thể cần khóa ngoại hoặc ràng buộc duy nhất.
2. **Xác định ý nghĩa của `NULL`.** Nếu một cột dùng chung `NULL` cho “không áp dụng”, “chưa biết” và “lỗi đồng bộ”, truy vấn và báo cáo sẽ khó diễn giải đúng.
3. **Dùng `IS NULL` / `IS NOT NULL` để kiểm tra thiếu giá trị.** Không thay bằng `= NULL` hoặc `<> NULL`.
4. **Với truy vấn loại trừ theo tập, ưu tiên diễn đạt “không tồn tại hàng khớp” bằng `NOT EXISTS`** khi phù hợp. Nếu dùng `NOT IN`, kiểm tra `NULL` ở cả hai vế và trường hợp tập phải rỗng.
5. **Viết điều kiện phủ định kèm ngữ nghĩa thiếu dữ liệu.** `NOT (x = a)` không có nghĩa bao gồm tất cả hàng `x IS NULL`.
6. **Dùng tham số hóa an toàn từ ứng dụng** và xử lý danh sách đầu vào rỗng một cách có chủ đích. Cú pháp `IN ()` không hợp lệ trong nhiều DBMS; đừng tạo SQL bằng cách nối chuỗi không kiểm soát.
7. **Thử với dữ liệu biên.** Mỗi truy vấn lọc nên có ca thử giá trị khớp, không khớp, `NULL` bên trái, `NULL` bên phải và tập phải rỗng.
8. **Đo hiệu năng trên dữ liệu thật.** `NOT EXISTS`, anti join và `NOT IN` có thể được bộ tối ưu chuyển đổi theo những cách khác nhau. Kiểu dữ liệu, chỉ mục và điều kiện tương quan ảnh hưởng kế hoạch thực thi.

Đặc biệt, **không nên “sửa” lỗi truy vấn bằng cách tự động đổi mọi `NULL` thành một giá trị mặc định**. Điều này có thể làm mất thông tin về dữ liệu thiếu, dẫn tới báo cáo sai hoặc hợp đồng nghiệp vụ không rõ ràng.

### Một luồng kiểm tra khi truy vấn trả thiếu hàng

```mermaid
flowchart TD
    A["WHERE hoặc HAVING trả thiếu hàng"] --> B["Có cột hoặc kết quả subquery nullable?"]
    B -->|Có| C["Đánh giá TRUE / FALSE / UNKNOWN trên dữ liệu mẫu"]
    B -->|Không| D["Kiểm tra JOIN, điều kiện và tập dữ liệu"]
    C --> E{"Dùng NOT, <> hoặc NOT IN?"}
    E -->|Có| F["Xác định ý nghĩa của NULL ở cả hai vế"]
    E -->|Không| G["Kiểm tra IS NULL, AND, OR, ngoặc và ON/WHERE"]
    F --> H["Cân nhắc NOT EXISTS, lọc NULL hoặc vị từ null-safe"]
    G --> I["Viết truy vấn phản ánh đúng nghiệp vụ"]
    H --> I
    D --> I
    I --> J["Thử ca khớp / không khớp / NULL / rỗng"]
```

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`NULL` là `FALSE`.” | `NULL` biểu thị không có giá trị xác định; phép so sánh có thể cho UNKNOWN. |
| “`NULL = NULL` là TRUE.” | So sánh bằng thông thường với `NULL` cho UNKNOWN; dùng `IS NULL` hoặc vị từ null-safe phù hợp. |
| “`WHERE col <> 'X'` lấy cả các hàng `NULL`.” | Hàng `NULL` cho UNKNOWN, không được `WHERE` giữ. |
| “`NOT` biến mọi trường hợp bị lọc thành được chọn.” | `NOT UNKNOWN = UNKNOWN`, nên phủ định không tự bao gồm hàng thiếu dữ liệu. |
| “`NOT IN` luôn là cách viết an toàn để loại mọi hàng trong truy vấn con.” | Một `NULL` ở vế phải có thể khiến mọi giá trị không khớp trở thành UNKNOWN. |
| “Thêm `IS NOT NULL` ở subquery luôn đủ.” | Cần xét vế trái nullable và ý nghĩa khi tập phải rỗng. |
| “`NOT EXISTS` tự coi hai `NULL` là bằng nhau.” | Với điều kiện `a = b`, hai `NULL` không tạo ra khớp TRUE; cần vị từ null-safe nếu nghiệp vụ muốn coi là khớp. |
| “`LEFT JOIN` và lọc cột phải trong `WHERE` luôn giữ mọi hàng bên trái.” | Bộ lọc trong `WHERE` có thể loại các hàng không khớp do cột phía phải là `NULL`. |
| “`CHECK` loại mọi hàng có biểu thức UNKNOWN.” | Trong SQL thông thường, `CHECK` chấp nhận TRUE hoặc UNKNOWN; dùng thêm `NOT NULL` khi cần. |
| “`COUNT(col)` đếm tất cả bản ghi.” | Nó đếm các giá trị không `NULL`; `COUNT(*)` đếm tất cả hàng. |

## 13. Bài tập vận dụng có lời giải

### Bài 1 — Tìm đúng giá trị thiếu

Với bảng `orders`, câu nào lấy được các đơn chưa có `discount_code`?

```sql
-- A
SELECT order_id FROM orders WHERE discount_code = NULL;

-- B
SELECT order_id FROM orders WHERE discount_code IS NULL;
```

**Đáp án:** B. Kết quả là **101, 103, 105**. Câu A cho UNKNOWN ở từng hàng nên không giữ hàng nào.

### Bài 2 — Phủ định một điều kiện

Truy vấn:

```sql
SELECT order_id
FROM orders
WHERE NOT (discount_code = 'SALE10');
```

trả về những đơn nào, và làm sao lấy cả đơn `discount_code IS NULL`?

**Đáp án:** Chỉ trả về **104**. Muốn bao gồm đơn thiếu mã:

```sql
SELECT order_id
FROM orders
WHERE discount_code <> 'SALE10'
   OR discount_code IS NULL
ORDER BY order_id;
```

Kết quả là **101, 103, 104, 105**.

### Bài 3 — Tính giá trị logic

Cho `p = UNKNOWN`, `q = FALSE`. Hãy tính:

1. `NOT p`.
2. `p AND q`.
3. `p OR q`.
4. `NOT (p OR q)`.

**Đáp án:** lần lượt là **UNKNOWN, FALSE, UNKNOWN, UNKNOWN**.

### Bài 4 — NOT IN có NULL ở tập phải

Hãy tính `3 NOT IN (1, 2, NULL)` và `2 NOT IN (1, 2, NULL)`.

**Đáp án:** Biểu thức thứ nhất cho **UNKNOWN** vì 3 không khớp giá trị nào đã biết nhưng còn so sánh với `NULL`. Biểu thức thứ hai cho **FALSE** vì có giá trị `2` trùng với vế trái.

### Bài 5 — Sửa truy vấn danh sách chặn

Vì sao truy vấn dưới đây không trả khách nào dù chỉ mã 2 bị chặn theo thông tin xác định?

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id FROM blocked_customers
);
```

**Đáp án:** Truy vấn con trả cả `NULL`; `NOT IN` của các khách không khớp thành UNKNOWN. Có thể sửa bằng:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Kết quả: **1, 3, 4**.

### Bài 6 — NULL ở vế trái

Một bảng dữ liệu nhập ngoài có `customer_id = NULL`. Có nên kết luận “khách này không bị chặn” chỉ vì `NOT EXISTS` không tìm thấy mã khớp?

**Đáp án:** Chưa đủ thông tin nghiệp vụ để kết luận. `NOT EXISTS` với điều kiện `b.customer_id = e.customer_id` có thể trả TRUE vì không có so sánh nào ra TRUE. Nếu khách **chưa có mã** phải được giữ để kiểm tra riêng, cần lọc `e.customer_id IS NOT NULL` khi lập danh sách khách hợp lệ.

### Bài 7 — CHECK với cột nullable

Đoạn khai báo:

```sql
percent_off DECIMAL(5, 2)
    CHECK (percent_off BETWEEN 0 AND 100)
```

có ngăn `NULL` không?

**Đáp án:** Không theo ngữ nghĩa `CHECK` SQL thông thường. Nếu cột bắt buộc có số phần trăm, thêm `NOT NULL`.

### Bài 8 — LEFT JOIN và xác định “không khớp”

Vì sao trong truy vấn anti join nên kiểm tra `b.entry_id IS NULL`, với `entry_id` là khóa chính không `NULL`, thay vì kiểm tra một cột mô tả phía phải vốn có thể `NULL`?

**Đáp án:** Hàng `b` khớp thực sự luôn có `entry_id` khác `NULL`; khi không khớp, `LEFT JOIN` tạo các giá trị `NULL` ở phía phải. Nếu kiểm tra một cột mô tả nullable, hàng đã ghép thật nhưng cột mô tả thiếu giá trị có thể bị nhận nhầm là “không khớp”.

## Ghi nhớ

**`NULL` không có nghĩa là `FALSE`.** Khi dùng so sánh, `NOT`, `AND`, `OR` và `IN`/`NOT IN`, SQL có thể tạo ra **UNKNOWN**; `WHERE` chỉ giữ các hàng có điều kiện **TRUE**. Vì vậy, phủ định một điều kiện không nhất thiết lấy mọi hàng còn lại.

**`NOT IN` đặc biệt cần kiểm soát giá trị `NULL` trong tập bên phải.** Với bài toán “không tồn tại hàng liên quan”, `NOT EXISTS` thường biểu đạt rõ hơn; khi dùng `NOT IN` phải xác định tập phải không chứa `NULL` và hiểu vế trái nullable được xử lý ra sao. Cuối cùng, hãy để **ý nghĩa nghiệp vụ của dữ liệu thiếu** quyết định có bao gồm hay loại bỏ một hàng — rồi thể hiện quy tắc ấy tường minh trong SQL.
