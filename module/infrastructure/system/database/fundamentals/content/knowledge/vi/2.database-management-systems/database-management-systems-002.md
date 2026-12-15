# RDBMS và mối liên hệ giữa hệ quản trị quan hệ với ngôn ngữ SQL

Khi một ứng dụng cần lưu khách hàng, đơn hàng và các mối liên hệ giữa chúng, **hệ quản trị cơ sở dữ liệu quan hệ (Relational Database Management System – RDBMS)** là một lựa chọn phổ biến. **SQL (Structured Query Language)** là ngôn ngữ chuẩn hóa giúp ứng dụng và người dùng định nghĩa, đọc, thay đổi và kiểm soát dữ liệu trong hệ thống đó.

Hai khái niệm gắn bó chặt chẽ nhưng không đồng nhất: **RDBMS là phần mềm quản trị dữ liệu và thực thi các quy tắc; SQL là ngôn ngữ dùng để diễn đạt yêu cầu đối với dữ liệu**. Bài này tập trung vào vai trò của chúng trong nền tảng quản trị cơ sở dữ liệu, đồng thời kết nối với cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, giao dịch, truy cập đồng thời và chỉ mục.

## 1. Phân biệt cơ sở dữ liệu, DBMS, RDBMS và SQL

| Khái niệm | Bản chất | Vai trò chính | Ví dụ |
|---|---|---|---|
| **Cơ sở dữ liệu (database)** | Tập hợp dữ liệu được tổ chức và lưu trữ | Chứa thông tin cần quản lý | Dữ liệu khách hàng và đơn hàng của một cửa hàng |
| **DBMS (Database Management System)** | Phần mềm quản trị cơ sở dữ liệu nói chung | Lưu trữ, truy xuất, bảo vệ và điều phối truy cập dữ liệu | Một hệ quản trị quan hệ hoặc một hệ quản trị tài liệu |
| **RDBMS** | DBMS dựa trên mô hình quan hệ | Quản lý bảng, quan hệ logic, khóa, ràng buộc và các thao tác trên dữ liệu | PostgreSQL, MySQL, Microsoft SQL Server, Oracle Database, SQLite |
| **SQL** | Ngôn ngữ khai báo để làm việc với dữ liệu | Mô tả dữ liệu cần lấy hoặc thao tác cần thực hiện | `SELECT`, `INSERT`, `CREATE TABLE`, `COMMIT` |

Một RDBMS thường hỗ trợ SQL như giao diện truy cập chính. Tuy vậy, một câu lệnh SQL tự nó không lưu dữ liệu: RDBMS phải phân tích câu lệnh, kiểm tra quyền và ràng buộc, lựa chọn cách thực thi, rồi đọc hoặc ghi dữ liệu. Ngược lại, SQL còn xuất hiện trong nhiều công cụ phân tích dữ liệu và một số hệ thống không thuần quan hệ hoặc có giao diện SQL tương thích.

Luồng tương tác khái quát:

```mermaid
flowchart LR
    A["Ứng dụng / người dùng"] -->|"Gửi câu lệnh SQL"| B["RDBMS"]
    B --> C["Phân tích và kiểm tra câu lệnh"]
    C --> D["Lập kế hoạch, thực thi"]
    D <--> E[("Bảng, chỉ mục, dữ liệu")]
    D -->|"Kết quả hoặc lỗi"| A
```

Ví dụ, khi ứng dụng gửi câu lệnh `SELECT full_name FROM customers WHERE customer_id = 1;`, SQL mô tả **kết quả mong muốn**; hệ quản trị quyết định có quét bảng hay dùng chỉ mục, áp dụng kiểm tra quyền và trả về kết quả. Người viết truy vấn thường không cần chỉ ra từng bước đọc dữ liệu vật lý.

## 2. Mô hình quan hệ là nền tảng của RDBMS

Trong mô hình quan hệ, một **quan hệ (relation)** về mặt lý thuyết là tập các bộ giá trị (**tuple**) theo một tập thuộc tính (**attribute**). Khi triển khai bằng SQL, ta thường làm việc với:

- **Bảng (table)**: cấu trúc lưu dữ liệu theo cột và hàng; một bảng thường biểu diễn một loại thực thể hoặc một mối liên hệ.
- **Cột (column)**: thuộc tính có tên và kiểu dữ liệu, ví dụ `email VARCHAR(255)`.
- **Hàng (row)**: một bản ghi gồm các giá trị của các cột, ví dụ một khách hàng.
- **Lược đồ (schema)**: định nghĩa các bảng, cột, kiểu dữ liệu, khóa, ràng buộc và đối tượng liên quan.
- **Khóa chính (primary key – PK)**: định danh duy nhất một hàng; giá trị khóa chính phải duy nhất và không `NULL`.
- **Khóa ngoại (foreign key – FK)**: cột hoặc nhóm cột tham chiếu tới khóa được phép tham chiếu ở bảng khác (hoặc cùng bảng), giúp duy trì liên kết và toàn vẹn tham chiếu.

Ví dụ, một khách hàng có thể có nhiều đơn hàng:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "có"
    CUSTOMERS {
        integer customer_id PK
        varchar full_name
        varchar email UK
    }
    ORDERS {
        integer order_id PK
        integer customer_id FK
        date ordered_at
        numeric total_amount
        varchar status
    }
```

Mối quan hệ **một–nhiều (1–N)** được biểu diễn bằng `orders.customer_id` tham chiếu `customers.customer_id`. Không cần lặp lại toàn bộ tên và email khách hàng trong mỗi đơn hàng; phép `JOIN` sẽ kết hợp dữ liệu khi cần.

**Lưu ý về lý thuyết và SQL thực tế:** quan hệ toán học là tập hợp nên không có bộ trùng lặp hoặc thứ tự cố định. Kết quả truy vấn SQL thường có thể chứa các hàng trùng nhau (*bag/multiset semantics*); dùng `DISTINCT` khi cần loại trùng. Bảng và kết quả truy vấn cũng **không có thứ tự được bảo đảm** nếu thiếu `ORDER BY`.

### Khóa và ràng buộc bảo vệ chất lượng dữ liệu

| Ràng buộc | Ý nghĩa | Ví dụ |
|---|---|---|
| `PRIMARY KEY` | Định danh hàng duy nhất, không được rỗng | Mỗi khách hàng có một `customer_id` |
| `FOREIGN KEY` / `REFERENCES` | Dữ liệu tham chiếu phải hợp lệ theo quy tắc của FK | Đơn hàng không được trỏ đến khách hàng không tồn tại |
| `NOT NULL` | Không cho phép thiếu giá trị tại cột | Mỗi khách hàng phải có tên |
| `UNIQUE` | Ngăn giá trị hoặc tổ hợp giá trị bị trùng theo quy tắc của hệ quản trị | Không cho hai khách hàng sử dụng cùng email |
| `CHECK` | Ràng buộc điều kiện logic | Tổng tiền không âm; trạng thái thuộc tập cho phép |
| `DEFAULT` | Cấp giá trị mặc định nếu khi thêm hàng không cung cấp giá trị | Trạng thái đơn hàng mặc định là `NEW` |

Ràng buộc do RDBMS kiểm tra có tác dụng dù dữ liệu được ghi từ ứng dụng web, tác vụ nhập liệu hay công cụ quản trị. Chỉ kiểm tra ở giao diện ứng dụng sẽ không bảo đảm mọi đường ghi dữ liệu đều tuân thủ cùng quy tắc.

## 3. SQL là giao diện khai báo của RDBMS

SQL được gọi là **ngôn ngữ khai báo** vì người viết thường mô tả *muốn dữ liệu nào hoặc muốn thay đổi gì*; bộ máy RDBMS xác định phương án thực thi. Các nhóm câu lệnh thường gặp:

| Nhóm | Mục đích | Câu lệnh tiêu biểu |
|---|---|---|
| **DDL** – Data Definition Language | Định nghĩa và thay đổi cấu trúc | `CREATE`, `ALTER`, `DROP` |
| **DML** – Data Manipulation Language | Thêm, sửa và xóa dữ liệu | `INSERT`, `UPDATE`, `DELETE` |
| **Truy vấn dữ liệu** (thường gọi DQL) | Đọc và tổng hợp dữ liệu | `SELECT` |
| **DCL** – Data Control Language | Cấp và thu hồi quyền | `GRANT`, `REVOKE` |
| **TCL** – Transaction Control Language | Điều khiển giao dịch | `BEGIN` / `START TRANSACTION`, `COMMIT`, `ROLLBACK` |

Đây là cách **phân nhóm để học**, không phải mọi tài liệu hoặc mọi hệ quản trị đều tách DQL khỏi DML theo cùng một cách.

Các lệnh này được gửi qua trình dòng lệnh, công cụ quản trị, thư viện kết nối hoặc API từ ứng dụng. Trong ứng dụng thực tế, nên truyền dữ liệu người dùng bằng **truy vấn tham số hóa (prepared/parameterized queries)** thay vì ghép trực tiếp chuỗi đầu vào vào SQL, nhằm tránh SQL injection.

## 4. Ví dụ thực hành xuyên suốt: khách hàng và đơn hàng

Các ví dụ SQL bên dưới sử dụng **cú pháp PostgreSQL**; có thể thực hành trong một cơ sở dữ liệu trống. Các RDBMS khác có thể cần điều chỉnh cú pháp tạo cột định danh tự động, kiểu dữ liệu, giới hạn kết quả hoặc xử lý giao dịch.

### Bước 1: Tạo bảng bằng DDL

```sql
CREATE TABLE customers (
    customer_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_at   DATE NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(12) NOT NULL DEFAULT 'NEW'
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

Ở đây:

- `IDENTITY` để RDBMS tạo mã định danh tự động khi thêm hàng.
- `orders.customer_id` là khóa ngoại: không thể thêm đơn hàng cho mã khách hàng không tồn tại.
- `NUMERIC(12, 2)` phù hợp hơn kiểu dấu phẩy động cho các giá trị tiền tệ cần biểu diễn chính xác tới hai chữ số thập phân trong ví dụ.
- `CHECK` ngăn dữ liệu không hợp lệ như `total_amount = -100` hoặc `status = 'UNKNOWN'`.

Thiết kế này mô tả số tiền tổng của mỗi đơn hàng; ở hệ thống bán hàng đầy đủ, thường còn có bảng sản phẩm, dòng hàng của đơn và các quy tắc tính tiền.

### Bước 2: Thêm dữ liệu bằng DML

```sql
INSERT INTO customers (full_name, email)
VALUES
    ('An',   'an@example.com'),
    ('Bình', 'binh@example.com'),
    ('Chi',  'chi@example.com');

INSERT INTO orders (customer_id, ordered_at, total_amount, status)
VALUES
    ((SELECT customer_id FROM customers WHERE email = 'an@example.com'),
     DATE '2026-12-01', 500000, 'PAID'),
    ((SELECT customer_id FROM customers WHERE email = 'an@example.com'),
     DATE '2026-12-02', 200000, 'NEW'),
    ((SELECT customer_id FROM customers WHERE email = 'binh@example.com'),
     DATE '2026-12-03', 300000, 'PAID');
```

Dữ liệu tạo ra ba khách hàng: An có hai đơn hàng, Bình có một đơn, Chi chưa có đơn hàng. Các truy vấn con tìm `customer_id` theo email giúp ví dụ không phụ thuộc vào việc mã định danh bắt đầu từ số nào.

Nếu thử thêm khách hàng khác có email `an@example.com`, RDBMS sẽ từ chối do vi phạm `UNIQUE`. Nếu thêm một đơn hàng với `customer_id` không tồn tại, RDBMS sẽ từ chối do vi phạm khóa ngoại.

### Bước 3: Đọc và lọc dữ liệu bằng SELECT

```sql
-- Chỉ lấy các đơn hàng đã thanh toán.
SELECT order_id, customer_id, ordered_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC;
```

`SELECT` xác định cột cần trả về; `FROM` xác định nguồn; `WHERE` lọc bản ghi; `ORDER BY` bảo đảm thứ tự theo tiêu chí chỉ định. Trong dự án thực tế, nên chọn những cột cần dùng thay vì mặc định lấy `SELECT *`, đặc biệt ở các bảng lớn hoặc có cột nhạy cảm.

### Bước 4: Kết hợp bảng bằng JOIN

```sql
SELECT
    o.order_id,
    c.full_name,
    o.ordered_at,
    o.total_amount
FROM orders AS o
INNER JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY o.order_id;
```

`INNER JOIN` trả về các cặp hàng thỏa điều kiện nối: trong dữ liệu mẫu, kết quả là đơn đã thanh toán của An và Bình. Khóa ngoại bảo vệ mối liên hệ khi ghi dữ liệu; `JOIN` **đọc** dữ liệu từ các bảng liên quan để tạo kết quả cần dùng. Hai cơ chế phục vụ hai vai trò khác nhau.

### Bước 5: Tổng hợp dữ liệu và giữ khách hàng chưa có đơn

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS so_don_da_thanh_toan,
    COALESCE(SUM(o.total_amount), 0) AS tong_tien_da_thanh_toan
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY tong_tien_da_thanh_toan DESC, c.customer_id;
```

Kết quả theo dữ liệu mẫu **trước khi có cập nhật tiếp theo**:

| Khách hàng | Số đơn đã thanh toán | Tổng tiền đã thanh toán |
|---|---:|---:|
| An | 1 | 500000 |
| Bình | 1 | 300000 |
| Chi | 0 | 0 |

`LEFT JOIN` giữ tất cả khách hàng ở bảng bên trái, kể cả Chi không có đơn hàng. Điều kiện `o.status = 'PAID'` nằm trong `ON` để không làm mất các khách hàng chưa có đơn thanh toán. Nếu chuyển điều kiện này sang `WHERE` mà không xử lý thích hợp, các hàng có giá trị `NULL` ở phía đơn hàng sẽ bị loại khỏi kết quả.

`COUNT(o.order_id)` đếm số đơn có mã không `NULL`, nên trả về 0 cho Chi; `COUNT(*)` sau `LEFT JOIN` lại có thể tính cả hàng được mở rộng với giá trị `NULL`. `SUM` trên tập không có giá trị cần cộng trả về `NULL`, vì vậy dùng `COALESCE(..., 0)` để hiển thị 0.

### Bước 6: Cập nhật dữ liệu trong giao dịch

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE customer_id = (
    SELECT customer_id
    FROM customers
    WHERE email = 'an@example.com'
)
  AND status = 'NEW';

COMMIT;
```

Ví dụ này chuyển đơn đang ở trạng thái `NEW` của An thành `PAID`. Sau khi `COMMIT`, chạy lại truy vấn tổng hợp sẽ thấy An có **2 đơn đã thanh toán, tổng cộng 700000**. Trong quy trình thực tế, nghiệp vụ thanh toán phải kiểm tra thêm điều kiện về quyền, trạng thái, idempotency và kết quả giao dịch với cổng thanh toán; cập nhật trạng thái trực tiếp ở đây chỉ minh họa SQL.

`BEGIN` mở giao dịch; `COMMIT` chốt thay đổi; nếu cần hủy toàn bộ thay đổi *chưa chốt* trong giao dịch, dùng `ROLLBACK`. Một giao dịch có thể bao gồm nhiều câu lệnh SQL để nhóm các thay đổi cần nhất quán. Khả năng quay lui một thay đổi đã `COMMIT` không được bảo đảm chỉ nhờ `ROLLBACK`.

## 5. SQL và các phép toán quan hệ liên hệ với nhau thế nào?

Mô hình quan hệ cung cấp nền tảng toán học để mô tả dữ liệu và phép biến đổi; SQL cung cấp cú pháp thực dụng để diễn đạt những yêu cầu tương ứng:

| Ý tưởng trong mô hình quan hệ | Biểu đạt SQL thường gặp | Ví dụ ý nghĩa |
|---|---|---|
| **Chọn hàng** (*selection*) | `WHERE` | Lấy đơn có `status = 'PAID'` |
| **Chọn thuộc tính** (*projection*) | Danh sách cột trong `SELECT` | Chỉ lấy `order_id` và `total_amount` |
| **Kết hợp quan hệ** (*join*) | `INNER JOIN`, `LEFT JOIN` | Kèm tên khách hàng vào đơn |
| **Hợp, giao, hiệu** | `UNION`, `INTERSECT`, `EXCEPT` | Gộp hoặc so sánh các tập kết quả |
| **Nhóm và tổng hợp** | `GROUP BY`, `COUNT`, `SUM` | Tính doanh thu theo khách hàng |

SQL mở rộng mô hình quan hệ thuần túy, đáng chú ý ở khả năng biểu diễn giá trị `NULL`, các phép tổng hợp và việc giữ dòng trùng trong kết quả mặc định. Vì vậy, không thể đồng nhất mọi quy tắc của quan hệ toán học với hành vi của bảng SQL.

**Thứ tự viết và thứ tự xử lý logic khác nhau.** Một truy vấn thường được viết:

```sql
SELECT customer_id, COUNT(*) AS so_don
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY so_don DESC;
```

Có thể hiểu logic ở mức khái niệm là **FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY**. `WHERE` lọc các hàng trước khi nhóm; `HAVING` lọc các nhóm sau khi tổng hợp. Đây là trình tự **để suy luận kết quả**, không phải cam kết về thứ tự đọc và xử lý vật lý: bộ tối ưu của RDBMS có thể chọn một kế hoạch thực thi tương đương và hiệu quả hơn.

### Giá trị NULL cần được xử lý có chủ ý

`NULL` biểu thị giá trị chưa biết hoặc không có giá trị theo cách mô hình hóa hiện tại; nó không đồng nghĩa với số 0 hay chuỗi rỗng. Trong SQL, biểu thức `total_amount = NULL` không được dùng để tìm giá trị thiếu. Hãy viết `IS NULL` hoặc `IS NOT NULL`. Các phép so sánh với `NULL` thường cho kết quả logic `UNKNOWN`; `WHERE` chỉ giữ các hàng có điều kiện là `TRUE`.

## 6. RDBMS bảo đảm điều gì ngoài khả năng chạy SELECT?

### Giao dịch và ACID

RDBMS thường cung cấp cơ chế giao dịch với các thuộc tính **ACID**:

- **Atomicity – tính nguyên tử:** các thay đổi trong giao dịch được chốt như một đơn vị hoặc được hoàn tác khi giao dịch không thành công.
- **Consistency – tính nhất quán:** giao dịch thành công phải duy trì các ràng buộc mà cơ sở dữ liệu được cấu hình để thực thi; tính đúng đắn của toàn bộ nghiệp vụ vẫn cần được thiết kế.
- **Isolation – tính cô lập:** giao dịch đồng thời quan sát và ảnh hưởng lẫn nhau theo mức cô lập đã chọn, không mặc nhiên tương đương việc mọi giao dịch chạy tuần tự.
- **Durability – tính bền vững:** dữ liệu đã được chốt được hệ thống bảo vệ theo cơ chế lưu trữ và phục hồi của RDBMS.

**Truy cập đồng thời** phát sinh khi nhiều người dùng cùng đọc/ghi dữ liệu. Ví dụ, hai giao dịch cùng đọc số lượng tồn kho trước khi trừ có thể gây cập nhật sai nếu thiếu điều kiện phù hợp. RDBMS dùng khóa, quản lý phiên bản đa bản (*MVCC*) hoặc các kỹ thuật tương đương tùy hệ quản trị. Để tránh cập nhật mất mát và các bất thường, cần chọn mức cô lập, thao tác cập nhật có điều kiện, khóa hoặc cơ chế kiểm soát xung đột phù hợp với nghiệp vụ.

### Chỉ mục và bộ tối ưu truy vấn

**Chỉ mục (index)** là cấu trúc dữ liệu bổ trợ giúp RDBMS tìm hoặc sắp xếp dữ liệu hiệu quả hơn cho một số mẫu truy vấn. Ví dụ:

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, ordered_at);
```

Chỉ mục này **có thể** hữu ích khi truy vấn các đơn của một khách hàng theo ngày; hiệu quả phụ thuộc kích thước bảng, độ chọn lọc, phân bố dữ liệu và kế hoạch thực thi. Chỉ mục có chi phí lưu trữ, bảo trì khi ghi và không bảo đảm được chọn ở mọi truy vấn. Khóa chính và `UNIQUE` thường được hỗ trợ bằng chỉ mục duy nhất trong các RDBMS phổ biến; **không nên giả định mọi khóa ngoại đều tự được tạo chỉ mục**.

Có thể kiểm tra kế hoạch truy vấn bằng công cụ của từng hệ, chẳng hạn `EXPLAIN` trong PostgreSQL. Việc tối ưu hiệu năng cần dựa vào truy vấn và dữ liệu thực tế, không chỉ dựa vào số lượng chỉ mục.

### Phân quyền, sao lưu và phục hồi

RDBMS thường quản lý tài khoản, vai trò và quyền như đọc, sửa hoặc tạo bảng. Các thao tác quản trị còn gồm sao lưu, giám sát, cấu hình kết nối, phục hồi và quản lý tài nguyên. SQL có các lệnh cấp quyền nhưng việc bảo đảm an toàn tổng thể còn phụ thuộc cấu hình hệ thống, kiểm soát truy cập và vận hành.

## 7. Thiết kế quan hệ tốt giúp SQL dễ viết và dữ liệu ít lỗi hơn

**Chuẩn hóa (normalization)** là quá trình tổ chức dữ liệu nhằm giảm lặp lại thông tin không cần thiết và tránh các bất thường khi thêm, sửa, xóa. Chẳng hạn, nếu bảng `orders` lưu thêm tên và email khách hàng trong *từng đơn*, một lần đổi email có thể buộc sửa nhiều hàng; nếu bỏ sót một hàng, dữ liệu sẽ bất nhất.

Khi tách `customers` và `orders`, thông tin khách hàng có một nơi quản lý, đơn hàng chỉ lưu `customer_id` để tham chiếu. SQL `JOIN` cho phép kết hợp trở lại khi cần. Đó là sự bổ sung giữa **thiết kế dữ liệu quan hệ** và **khả năng truy vấn của SQL**.

Ở mức nhập môn, có thể nhớ các dạng chuẩn thường gặp:

- **1NF:** mỗi ô chứa giá trị đơn trong phạm vi mô hình đã chọn, không lặp nhóm cột cùng chức năng.
- **2NF:** đạt 1NF và thuộc tính không khóa không phụ thuộc vào chỉ một phần của khóa ứng viên gồm nhiều thuộc tính.
- **3NF:** đạt 2NF và loại bỏ các phụ thuộc bắc cầu không phù hợp từ khóa tới thuộc tính không khóa, theo định nghĩa chuẩn chính xác về phụ thuộc hàm.

Không phải cứ tách thành nhiều bảng là tốt hơn. Việc chuẩn hóa, phi chuẩn hóa có kiểm soát, lựa chọn chỉ mục và cấu trúc báo cáo cần cân nhắc yêu cầu ghi/đọc, độ nhất quán, khối lượng dữ liệu và chi phí vận hành.

## 8. Quan hệ giữa RDBMS, SQL và hệ dữ liệu phi quan hệ

| Tiêu chí | Hệ quản trị quan hệ (RDBMS) | Hệ quản trị phi quan hệ (ví dụ document, key–value, graph) |
|---|---|---|
| Mô hình phổ biến | Bảng và quan hệ qua các khóa | Tài liệu, cặp khóa–giá trị, đỉnh–cạnh hoặc mô hình khác |
| Cách truy vấn | Thường dùng SQL | Có thể dùng API, ngôn ngữ truy vấn riêng hoặc giao diện SQL |
| Cấu trúc dữ liệu | Schema và ràng buộc được hệ quản trị thực thi | Khả năng schema/ràng buộc thay đổi đáng kể theo sản phẩm |
| Liên kết dữ liệu | Khóa ngoại và `JOIN` là cơ chế phổ biến | Có thể nhúng, tham chiếu hoặc dùng phép duyệt đồ thị |
| Giao dịch | Thường hỗ trợ giao dịch ACID đầy đủ | Phải xem khả năng và phạm vi giao dịch của từng hệ cụ thể |

RDBMS thường phù hợp khi dữ liệu có cấu trúc tương đối rõ, quan hệ giữa thực thể quan trọng, cần ràng buộc chặt chẽ và truy vấn kết hợp nhiều bảng. Hệ phi quan hệ có thể phù hợp hơn với những yêu cầu dữ liệu và truy cập cụ thể khác, chẳng hạn tài liệu linh hoạt hoặc truy vấn đường đi trên đồ thị. **Không có kết luận rằng hệ phi quan hệ luôn thiếu giao dịch, hay RDBMS luôn chậm hơn**; phải đánh giá từng sản phẩm và tải công việc.

Ngay trong họ RDBMS, **SQL có các phương ngữ (dialect)**: PostgreSQL, MySQL, SQL Server, Oracle và SQLite khác nhau về một số kiểu dữ liệu, hàm, cú pháp tạo ID, giới hạn kết quả, upsert và DDL trong giao dịch. Khi chuyển hệ quản trị, cần kiểm tra khả năng tương thích và thử nghiệm lại truy vấn, ràng buộc, ứng dụng.

## 9. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| “SQL là một hệ quản trị cơ sở dữ liệu.” | SQL là ngôn ngữ; RDBMS mới là phần mềm quản trị và thực thi. |
| “Có khóa ngoại thì dữ liệu hai bảng tự ghép vào nhau.” | Khóa ngoại kiểm tra tính hợp lệ của tham chiếu; `JOIN` tạo kết quả kết hợp khi truy vấn. |
| “Dữ liệu được trả theo thứ tự đã thêm.” | Không có bảo đảm thứ tự nếu không chỉ định `ORDER BY`. |
| “Mọi kết quả SELECT đều tự loại dòng trùng.” | SQL thường giữ các dòng trùng; dùng `DISTINCT` khi cần. |
| “Chỉ mục luôn khiến truy vấn nhanh hơn.” | Chỉ mục có chi phí và chỉ hiệu quả trong các mẫu truy vấn phù hợp. |
| “Đã dùng giao dịch thì không thể có lỗi cạnh tranh.” | Kết quả phụ thuộc mức cô lập và cách triển khai nghiệp vụ đồng thời. |
| “Mọi RDBMS chạy được cùng một cú pháp SQL.” | SQL có tiêu chuẩn chung nhưng từng hệ có phương ngữ và khác biệt hành vi. |

## 10. Tự kiểm tra và vận dụng

**Câu 1.** Vì sao `orders.customer_id` nên là khóa ngoại, còn truy vấn vẫn cần `JOIN` để lấy tên khách hàng?

**Gợi ý:** FK bảo vệ quan hệ giữa hai bảng khi ghi dữ liệu; `JOIN` kết hợp các cột cần đọc từ hai bảng.

**Câu 2.** Tại sao truy vấn tính tổng thanh toán dùng `LEFT JOIN` và đặt `status = 'PAID'` trong điều kiện `ON`?

**Gợi ý:** Để giữ khách hàng chưa có đơn thanh toán; điều kiện ở `WHERE` có thể loại họ khỏi kết quả.

**Câu 3.** Hãy viết SQL tìm những khách hàng chưa có bất kỳ đơn hàng nào.

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

Với dữ liệu mẫu, truy vấn trả về Chi. Cách khác là sử dụng `NOT EXISTS`.

**Câu 4.** Nếu có hai ứng dụng đồng thời trừ số dư cùng một tài khoản, vì sao chỉ đặt `balance >= 0` bằng `CHECK` chưa chắc đã đáp ứng đầy đủ quy tắc nghiệp vụ?

**Gợi ý:** Cần thiết kế thao tác trừ tiền, điều kiện kiểm tra số dư, mức cô lập hoặc kiểm soát xung đột phù hợp để xử lý việc hai giao dịch cùng đọc trạng thái cũ. Ràng buộc bảo vệ điều kiện lưu trữ nhưng không tự thay thế toàn bộ quy trình nghiệp vụ.

### Ghi nhớ

RDBMS hiện thực hóa mô hình dữ liệu quan hệ và cung cấp các cơ chế **lưu trữ, ràng buộc, giao dịch, kiểm soát đồng thời và tối ưu truy vấn**. SQL là ngôn ngữ để **định nghĩa và thao tác** với dữ liệu do RDBMS quản lý. Hiểu sự phân vai này giúp thiết kế bảng và khóa chính xác hơn, viết `JOIN` và truy vấn tổng hợp đúng hơn, đồng thời tránh hiểu nhầm rằng một câu lệnh SQL tự nó bảo đảm tính toàn vẹn, hiệu năng hoặc an toàn của toàn bộ hệ thống.
