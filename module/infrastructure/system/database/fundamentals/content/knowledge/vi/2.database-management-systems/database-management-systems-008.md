# Phân biệt chuẩn chung với tính năng và cách gọi riêng của từng hệ quản trị

Trong tài liệu kỹ thuật, bạn có thể gặp các câu như “SQL nào cũng giống nhau”, “`LIMIT` là lệnh SQL chuẩn”, “`schema` chính là `database`”, hoặc “đổi từ MySQL sang PostgreSQL chỉ cần thay chuỗi kết nối”. Những phát biểu đó dễ dẫn đến hiểu nhầm, vì **khái niệm chung**, **chuẩn kỹ thuật** và **cách triển khai của từng hệ quản trị cơ sở dữ liệu (DBMS)** không hoàn toàn trùng nhau.

Bài học thuộc chương **Hệ quản trị dữ liệu** của **DATABASE_FUNDAMENTALS**. Mục tiêu là xây dựng cách đọc tài liệu và chọn công nghệ chính xác trước khi đi sâu vào bảng, khóa, SQL cơ bản, chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.

Sau bài học, người học có thể:

- Nhận diện khái niệm dùng chung trong hệ CSDL và phân biệt chúng với cú pháp hoặc cơ chế riêng của từng DBMS.
- Nhận ra các khác biệt thường gặp về SQL, kiểu dữ liệu, định danh, phân trang, giao dịch, ràng buộc, chỉ mục và cách gọi đối tượng.
- Đánh giá mức độ tương thích giữa các hệ quản trị dựa trên **phiên bản, cấu hình, driver và yêu cầu thực tế**, thay vì chỉ dựa vào tên tính năng.
- Viết mô tả kỹ thuật đủ rõ để người khác hiểu chính xác hệ nào đang được sử dụng và tính năng nào được trông đợi.

## 1. Ba tầng cần phân biệt khi đọc tài liệu DBMS

| Tầng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Khái niệm và nguyên lý chung** | Hệ dữ liệu đang giải quyết bài toán gì? | Bảng, khóa chính, khóa ngoại, tính nhất quán, giao dịch, chỉ mục, truy vấn, phân quyền. |
| **Chuẩn và giao diện phổ biến** | Có quy tắc, ngôn ngữ hoặc hợp đồng nào được nhiều hệ thống cùng sử dụng? | Chuẩn SQL (ISO/IEC 9075), cú pháp `SELECT`, `JOIN`, `GROUP BY`; API kết nối như JDBC/ODBC. |
| **Triển khai của sản phẩm** | DBMS cụ thể hỗ trợ gì, bằng tên/cú pháp nào và với điều kiện gì? | PostgreSQL dùng `RETURNING`; SQL Server dùng `OUTPUT`; MySQL có `ON DUPLICATE KEY UPDATE`. |

Ví dụ, **giao dịch** là khái niệm chung: nhiều thay đổi dữ liệu có thể cần thành công hoặc thất bại như một đơn vị. Nhưng cách khởi tạo giao dịch, mức cô lập mặc định, hành vi khóa và khả năng hoàn tác một lệnh DDL có thể khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite.

Một tính năng có tên giống nhau cũng chưa chắc có hành vi giống nhau. Ngược lại, hai hệ có tên hoặc cú pháp khác nhau vẫn có thể đáp ứng cùng một nhu cầu.

> **Nguyên tắc:** Muốn kết luận “hệ A hỗ trợ tính năng X”, cần xác định **A là DBMS nào, phiên bản nào, dùng cấu hình hoặc storage engine nào, và X phải có hành vi cụ thể ra sao**.

## 2. Chuẩn SQL là gì và không đảm bảo điều gì?

**SQL** (Structured Query Language) là ngôn ngữ truy vấn và thao tác dữ liệu quan hệ. Bộ chuẩn **ISO/IEC 9075** mô tả cú pháp, ngữ nghĩa và nhiều nhóm tính năng SQL. SQL thường được gọi không chính thức là “ANSI SQL”, nhưng tên này không thể hiện chính xác phiên bản và những phần nào của chuẩn được hỗ trợ.

Các lệnh hoặc cấu trúc quen thuộc trong nhiều DBMS quan hệ gồm:

- **Truy vấn:** `SELECT`, `FROM`, `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`.
- **Thay đổi dữ liệu:** `INSERT`, `UPDATE`, `DELETE`.
- **Định nghĩa dữ liệu:** `CREATE TABLE`, `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`.
- **Biểu thức:** `CASE`, `COALESCE`, phép so sánh, kiểm tra `IS NULL`.

Ví dụ, với các bảng đã được định nghĩa phù hợp, câu truy vấn sau diễn đạt một yêu cầu phổ biến bằng cú pháp SQL có tính di động tương đối cao:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS total_orders
FROM customers AS c
LEFT JOIN orders AS o
       ON o.customer_id = c.customer_id
GROUP BY c.customer_id
HAVING COUNT(o.order_id) >= 2
ORDER BY c.customer_id;
```

Truy vấn lấy khách hàng có ít nhất hai đơn hàng. `LEFT JOIN` giữ các khách hàng chưa có đơn để quá trình nhóm được xác định, còn điều kiện `HAVING` loại họ khỏi kết quả cuối. Nếu thay `LEFT JOIN` bằng `INNER JOIN`, kết quả vẫn là các khách hàng có ít nhất hai đơn trong ví dụ này.

Tuy nhiên, **có chuẩn không đồng nghĩa mọi DBMS đều triển khai đầy đủ và giống hệt nhau**:

1. Chuẩn SQL gồm nhiều phần, nhiều phiên bản và nhóm tính năng; các sản phẩm hỗ trợ những tập con khác nhau.
2. DBMS có thể cung cấp cú pháp mở rộng ngoài chuẩn để giải quyết nhu cầu thực tế.
3. Những cú pháp có vẻ giống nhau có thể khác về giá trị `NULL`, chuyển kiểu, so sánh chuỗi, độ chính xác thời gian hoặc hành vi khóa.
4. Driver/ORM còn có quy ước riêng về cách truyền tham số, trả kết quả và ánh xạ kiểu dữ liệu.
5. Hệ NoSQL như MongoDB không có nghĩa vụ dùng SQL hay mô hình bảng của SQL.

Do đó, “viết SQL chuẩn” là **mục tiêu hữu ích để giảm phụ thuộc**, chứ không phải lời cam kết chạy được trên mọi hệ quản trị.

## 3. Cách gọi đối tượng: database, schema, collection không luôn tương đương

Các DBMS tổ chức và đặt tên đối tượng dữ liệu theo những cấp khác nhau.

| Hệ quản trị | Cách tổ chức thường gặp | Điểm cần nhớ |
| --- | --- | --- |
| **PostgreSQL** | Cụm máy chủ (cluster/instance) → database → schema → table | Một database có nhiều schema; ứng dụng thường kết nối tới một database rồi truy cập các schema theo quyền. |
| **MySQL** | Server → database/schema → table | Trong MySQL, `DATABASE` và `SCHEMA` thường là hai cách gọi của cùng không gian tên. |
| **SQL Server** | Instance → database → schema (ví dụ `dbo`) → table | Tên đối tượng có thể mang dạng `database.schema.table`; schema là không gian tên bên trong database. |
| **Oracle Database** | Database với kiến trúc container/pluggable tùy triển khai → schema và các đối tượng | Schema gắn với người dùng sở hữu đối tượng; khái niệm database không tương ứng một-một với “schema” trong MySQL. |
| **SQLite** | Kết nối tới database thường lưu trong tệp → table/index | DBMS nhúng; có các tên `main`, `temp` và database đính kèm qua `ATTACH`. |
| **MongoDB** | Deployment → database → collection → document | Document không đơn giản là “hàng SQL”; dữ liệu có mô hình và cách truy vấn riêng. |

Ví dụ cùng một ý tưởng “bảng đơn hàng thuộc nhóm bán hàng” nhưng cách đặt tên khác nhau:

```sql
-- PostgreSQL / SQL Server: bảng thuộc schema sales
SELECT * FROM sales.orders;

-- MySQL: bảng thuộc database (còn gọi là schema) shop
SELECT * FROM shop.orders;
```

Hai câu lệnh chỉ là **minh họa tên đối tượng hợp lệ ở từng hệ**, không khẳng định `sales` và `shop` có cùng vai trò trong mọi DBMS.

Vì thế, trong tài liệu kỹ thuật nên viết “PostgreSQL database `shop`, schema `sales`, table `orders`” hoặc “MySQL database `shop`, table `orders`”, thay vì chỉ ghi “schema bán hàng” mà không nói rõ sản phẩm.

## 4. Những khác biệt cú pháp SQL thường gặp

### 4.1. Giới hạn và phân trang kết quả

Giả sử cần lấy 10 đơn hàng tiếp theo, sau 20 đơn đầu tiên, theo thứ tự `order_id`:

**PostgreSQL, MySQL, SQLite:**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
LIMIT 10 OFFSET 20;
```

**SQL Server (cú pháp hỗ trợ từ SQL Server 2012):**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

**Oracle Database (cú pháp phân trang hỗ trợ từ Oracle 12c):**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

Ở đây `LIMIT` là cú pháp quen thuộc của một số hệ, còn `OFFSET ... FETCH` gần với dạng phân trang được chuẩn SQL mô tả; **không thể suy ra mọi sản phẩm chấp nhận cả hai dạng**.

Luôn có `ORDER BY` khi kết quả cần ổn định. Chọn cột sắp xếp **đủ để xác định thứ tự**, chẳng hạn thêm khóa chính khi `created_at` có thể trùng. Phân trang bằng offset còn có thể bị trượt bản ghi nếu dữ liệu thay đổi giữa các lần lấy trang; với luồng dữ liệu liên tục, có thể cần phân trang theo khóa (*keyset pagination*).

### 4.2. Tạo khóa định danh tự động

Các DBMS đều có cách tạo khóa số tự động, nhưng khai báo không giống nhau:

```sql
-- PostgreSQL (bản hiện đại)
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- MySQL
CREATE TABLE products (
    product_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- SQL Server
CREATE TABLE products (
    product_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- SQLite: khóa INTEGER PRIMARY KEY dùng định danh rowid
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
```

Oracle Database hiện đại cũng hỗ trợ cú pháp `GENERATED ... AS IDENTITY`, với các điều kiện/phiên bản riêng.

Không nên mặc định các cách trên giống nhau về số bắt đầu, bước nhảy, cấp phát giá trị, khả năng chèn giá trị thủ công hoặc hành vi khi giao dịch thất bại. **Khóa tự sinh không bảo đảm số thứ tự liên tục tuyệt đối.** Nó dùng để định danh; nếu cần mã hóa đơn có quy tắc pháp lý hoặc nghiệp vụ riêng, hãy thiết kế cơ chế tương ứng.

### 4.3. Chèn mới hoặc cập nhật khi đã tồn tại (upsert)

Nhu cầu chung: tạo bản ghi theo khóa, nếu khóa đã có thì cập nhật. Cách biểu diễn thường khác nhau:

| Hệ | Cách thường dùng |
| --- | --- |
| PostgreSQL | `INSERT ... ON CONFLICT (...) DO UPDATE`. |
| SQLite (phiên bản có hỗ trợ UPSERT) | `INSERT ... ON CONFLICT (...) DO UPDATE`, nhưng chi tiết tính năng cần kiểm tra. |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE`. |
| SQL Server | Có `MERGE` và các cách `UPDATE`/`INSERT` trong giao dịch; cần cân nhắc đồng thời và hành vi của từng cách. |
| Oracle Database | Có `MERGE`, với điều kiện khớp và cú pháp riêng. |

Ví dụ PostgreSQL với bảng `inventory(sku PRIMARY KEY, quantity)`:

```sql
INSERT INTO inventory (sku, quantity)
VALUES ('BOOK-01', 5)
ON CONFLICT (sku)
DO UPDATE SET quantity = inventory.quantity + EXCLUDED.quantity;
```

Ở đây `EXCLUDED.quantity` là giá trị từ bản ghi dự định chèn. Không nên sao chép nguyên truy vấn này sang MySQL hoặc SQL Server. Đặc biệt, một upsert đúng về cú pháp **chưa đủ** để khẳng định toàn bộ luồng nghiệp vụ an toàn khi có nhiều giao dịch đồng thời.

### 4.4. Lấy khóa vừa tạo và cách truyền tham số

| Nhu cầu | Ví dụ theo hệ |
| --- | --- |
| Trả dữ liệu của bản ghi vừa `INSERT` | PostgreSQL: `INSERT ... RETURNING id`; SQL Server: `OUTPUT INSERTED.id`; SQLite hiện đại: `RETURNING`. |
| Lấy ID được sinh tự động | MySQL có `LAST_INSERT_ID()` theo **kết nối**; các hệ khác có giao diện trả ID tương ứng. |
| Truyền tham số từ ứng dụng | Driver PostgreSQL có thể dùng `$1`; thư viện khác dùng `?`, `:name` hoặc cú pháp riêng. |

Ví dụ PostgreSQL:

```sql
INSERT INTO customers (email)
VALUES ($1)
RETURNING customer_id;
```

Ví dụ SQL Server:

```sql
INSERT INTO customers (email)
OUTPUT INSERTED.customer_id
VALUES (@email);
```

`$1` và `@email` chỉ có ý nghĩa trong **ngữ cảnh driver hoặc T-SQL tương ứng**. Một thư viện kết nối SQL Server vẫn có thể yêu cầu placeholder khác; luôn xem tài liệu của driver đang dùng. Trong ứng dụng, hãy **truyền tham số** để tránh ghép trực tiếp dữ liệu người dùng vào chuỗi SQL.

## 5. Kiểu dữ liệu có cùng mục đích nhưng không hẳn cùng ngữ nghĩa

| Nhu cầu | Khác biệt minh họa | Cần xác minh |
| --- | --- | --- |
| **Đúng/sai (boolean)** | PostgreSQL có `BOOLEAN`; SQL Server có `BIT`; MySQL thường dùng `BOOLEAN` như bí danh cho `TINYINT(1)`; SQLite thường lưu giá trị đúng/sai bằng số nguyên. | Giá trị được chấp nhận, cách driver ánh xạ và điều kiện lọc. |
| **Số tiền chính xác** | Nhiều DBMS có `DECIMAL(p, s)` / `NUMERIC(p, s)`; SQLite có hệ thống kiểu linh hoạt. | Quy tắc làm tròn, độ chính xác thực thi, chuyển kiểu và giới hạn. |
| **Ngày giờ và múi giờ** | PostgreSQL có `TIMESTAMPTZ`; SQL Server có `DATETIMEOFFSET`; MySQL phân biệt `TIMESTAMP` và `DATETIME`. | Cách lưu/hiển thị múi giờ, độ chính xác, kiểu kết quả trong driver. |
| **Chuỗi Unicode** | PostgreSQL, MySQL, SQL Server, Oracle và SQLite có cách xử lý kiểu chuỗi/collation khác nhau. | Charset, chuẩn hóa Unicode, quy tắc so sánh, không phân biệt hoa/thường và sắp xếp. |
| **JSON** | PostgreSQL có `JSON` và `JSONB`; MySQL có kiểu `JSON`; SQL Server và SQLite cung cấp các hàm JSON theo khả năng/phiên bản. | Lưu trữ, lập chỉ mục, hàm truy vấn, mức kiểm tra tính hợp lệ. |
| **ID dạng UUID** | PostgreSQL có kiểu `UUID`; hệ khác có thể dùng kiểu chuyên biệt, chuỗi hoặc dữ liệu nhị phân. | Kích thước lưu trữ, sắp xếp, lập chỉ mục và cách sinh ID. |

Ví dụ, một cột `BOOLEAN` trên MySQL có thể chấp nhận các giá trị số mà người lập trình không dự tính nếu không có kiểm tra bổ sung. Ngược lại, không nên suy ra mọi giá trị số ở SQLite đều tuân thủ chính xác quy tắc của kiểu boolean tại PostgreSQL.

**Khuyến nghị thiết kế:** Khi mô hình hóa dữ liệu, ghi rõ **miền giá trị và bất biến nghiệp vụ**, chẳng hạn “giá tiền không âm, có hai chữ số thập phân” hoặc “thời gian sự kiện lưu thành một thời điểm tuyệt đối”; sau đó chọn kiểu và ràng buộc phù hợp trong DBMS thực tế. Không chọn kiểu chỉ vì tên giống nhau.

## 6. Ràng buộc dữ liệu: cùng khái niệm, mức thực thi có thể khác

Các khái niệm **khóa chính**, **khóa ngoại**, **duy nhất** và **kiểm tra điều kiện** phổ biến trong hệ quan hệ. Nhưng cần phân biệt ba câu hỏi:

1. DBMS có **nhận cú pháp** định nghĩa ràng buộc không?
2. DBMS có **thực sự kiểm tra và từ chối dữ liệu vi phạm** không?
3. Việc kiểm tra có **ngay lập tức hay được hoãn đến cuối giao dịch**, và khi xóa/cập nhật bản ghi tham chiếu thì sao?

Ví dụ ràng buộc quan hệ thường gặp:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT ck_amount_nonnegative CHECK (amount >= 0)
);
```

Đoạn trên minh họa cấu trúc SQL quan hệ cơ bản; việc thực thi cụ thể cần kiểm tra theo sản phẩm:

- **MySQL:** `CHECK` được thực thi từ MySQL 8.0.16; các phiên bản cũ hơn có thể phân tích cú pháp mà không thực thi điều kiện. Khả năng giao dịch và khóa ngoại cũng phụ thuộc storage engine, chẳng hạn InnoDB.
- **SQLite:** việc thực thi **khóa ngoại** phụ thuộc cấu hình của kết nối, thường cần kiểm tra/bật `PRAGMA foreign_keys = ON`; đừng chỉ dựa vào việc định nghĩa `REFERENCES`.
- **PostgreSQL:** hỗ trợ ràng buộc mạnh và một số loại ràng buộc có thể trì hoãn kiểm tra (*deferrable*). Không có nghĩa tính năng này tương đương ở mọi hệ.
- **SQL Server/Oracle:** có các cơ chế và quy tắc riêng về quản lý ràng buộc, trạng thái tin cậy/hiệu lực và hành vi khi thay đổi dữ liệu.

Với `CHECK (amount >= 0)`, **`NULL` không đồng nghĩa giá trị âm**: trong SQL, biểu thức với `NULL` có thể cho kết quả *unknown*. Vì vậy cần thêm `NOT NULL` nếu nghiệp vụ không chấp nhận thiếu số tiền.

Tương tự, cách xử lý nhiều giá trị `NULL` trong cột `UNIQUE` **không hoàn toàn thống nhất** giữa các hệ. Không thể sử dụng một quy tắc suy diễn chung để thay cho kiểm tra trên DBMS cụ thể.

## 7. Giao dịch, tính đồng thời và ACID: nguyên lý chung, hành vi phụ thuộc hệ

**ACID** mô tả bốn thuộc tính thường dùng để đánh giá giao dịch: *Atomicity* (nguyên tử), *Consistency* (nhất quán), *Isolation* (cô lập), *Durability* (bền vững). Đây là khung khái niệm; không có nghĩa mọi hệ quản trị, storage engine hay chế độ chạy đều cung cấp cùng một mức bảo đảm trong mọi tình huống.

| Câu hỏi | Khác biệt cần xét |
| --- | --- |
| Bắt đầu và kết thúc giao dịch? | Nhiều DBMS có `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`; cú pháp và mặc định autocommit thay đổi. Oracle thường bắt đầu giao dịch ngầm khi có thao tác thay đổi dữ liệu; `BEGIN` trong PL/SQL mang ý nghĩa khối lệnh. |
| Mức cô lập mặc định? | PostgreSQL thường là `READ COMMITTED`; MySQL/InnoDB thường là `REPEATABLE READ`; SQL Server có tùy chọn cấu hình ảnh hưởng cách đọc; SQLite dùng cơ chế quản lý giao dịch/khóa đặc trưng. |
| Hai phiên cùng sửa một bản ghi? | Có thể dùng khóa, MVCC, cập nhật có điều kiện hoặc xử lý xung đột; phạm vi và ngữ nghĩa khác nhau. |
| Một lệnh DDL có thể rollback? | Không được giả định giống nhau giữa các DBMS; nhiều hệ có hành vi commit ngầm với DDL. |
| Có giao dịch trên nhiều thực thể? | Phải kiểm tra phạm vi giao dịch hỗ trợ, nhất là khi liên quan collection, nhiều phân vùng hay dịch vụ ngoài DBMS. |

Ví dụ hai khách mua cùng mặt hàng cuối cùng. Cách đọc `quantity` trước rồi ghi “giá trị cũ trừ một” có nguy cơ **lost update** hoặc bán vượt tồn khi nhiều giao dịch chạy đồng thời. Một kỹ thuật thường dùng trong SQL quan hệ là cập nhật có điều kiện:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01'
  AND quantity > 0;
```

Ứng dụng phải **kiểm tra số dòng được cập nhật**: nếu là 0 thì hàng có thể đã hết hoặc SKU không tồn tại. Thao tác cập nhật này và thao tác tạo đơn cần được phối hợp trong giao dịch, kèm xử lý retry hoặc lỗi phù hợp. Cú pháp lấy *affected row count* từ driver khác nhau giữa các hệ.

Trong PostgreSQL và MySQL có thể bắt gặp `SELECT ... FOR UPDATE`; SQL Server thường dùng những cơ chế và cú pháp khóa khác. **Không dịch từng câu khóa theo chữ** giữa các DBMS rồi mặc định hành vi tương đương. Hãy kiểm thử tình huống tranh chấp thực tế với mức cô lập và cấu hình cụ thể.

Với các DBMS phi quan hệ, thuật ngữ “atomic”, “transaction” và “consistency” cũng cần đọc theo **phạm vi bảo đảm**. Ví dụ tính nguyên tử của thao tác trên một document không tự chứng minh rằng nhiều document được cập nhật trong một giao dịch chung.

## 8. Chỉ mục và tối ưu truy vấn: chung mục tiêu, khác công cụ

**Chỉ mục (index)** nhằm tăng tốc một số thao tác tìm kiếm, sắp xếp hoặc kết hợp dữ liệu, đổi lại chi phí lưu trữ và cập nhật. Một lệnh cơ bản có thể gặp ở nhiều hệ SQL:

```sql
CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
```

Nhưng các tính năng nâng cao và cách gọi khác nhau:

| Nhu cầu | Ví dụ khác biệt |
| --- | --- |
| Lọc bằng điều kiện cố định | PostgreSQL có *partial index*; SQL Server có *filtered index*; không thể suy ra cú pháp giống nhau. |
| Bao gồm cột chỉ để truy vấn đọc | SQL Server và PostgreSQL có cú pháp `INCLUDE` theo phiên bản, nhưng cách tối ưu/giới hạn cần kiểm tra. |
| Đánh chỉ mục lên biểu thức | PostgreSQL và một số hệ khác có cơ chế expression/function-based index; khả năng và cú pháp khác nhau. |
| Lưu trữ theo thứ tự khóa | SQL Server phân biệt *clustered/nonclustered index*; MySQL/InnoDB có clustered primary key; đây không phải hai khái niệm hoàn toàn đồng nhất về cài đặt. |
| Tra cứu tài liệu/JSON | PostgreSQL có các loại chỉ mục như GIN; MongoDB có chỉ mục cho trường trong document; cách truy vấn và cấu trúc dữ liệu khác nhau. |
| Xem kế hoạch truy vấn | PostgreSQL/SQLite/MySQL có các dạng `EXPLAIN`; SQL Server có execution plan và công cụ khác. |

Đừng kết luận một truy vấn nhanh chỉ vì “đã tạo index”. DBMS có thể chọn không dùng chỉ mục khi thống kê, điều kiện lọc hoặc chi phí thực thi cho thấy quét bảng có lợi hơn. Khi thay DBMS, cần đo lại trên dữ liệu và tải thực tế.

## 9. Cách gọi trong API kết nối, công cụ và vận hành

Sự khác biệt không chỉ nằm ở SQL. Những khái niệm giống nhau khi đi qua **driver, ORM, công cụ quản trị, hệ thống sao lưu và giám sát** cũng có thể đổi tên hoặc đổi hành vi.

| Khái niệm chung | Các tên/cách triển khai có thể gặp | Câu hỏi nên hỏi |
| --- | --- | --- |
| Kết nối tới DBMS | Connection string, DSN, JDBC URL, driver-specific URL | Kết nối vào server, database hay tệp nào? Giao thức và TLS ra sao? |
| Vùng tên đối tượng | Database, schema, namespace, collection | Tên nào xác định duy nhất bảng hoặc document? |
| Tự sinh định danh | Identity, auto-increment, sequence, rowid | Khi nào sinh ID và lấy lại ID bằng cách nào? |
| Ghi khi xung đột khóa | Upsert, merge, on conflict, on duplicate key | Khóa nào gây xung đột, tính đồng thời ra sao? |
| Kiểm tra hiệu năng | Explain, query plan, execution plan, query profiling | Xem được chi phí ước lượng và số dòng thực tế không? |
| Bản sao và chuyển đổi dự phòng | Replication, replica, primary/secondary, leader/follower | Cách đồng bộ, độ trễ, mức nhất quán và failover thế nào? |
| Sao lưu và khôi phục | Logical dump, physical backup, snapshot, point-in-time recovery | Có phục hồi tới mốc thời gian mong muốn không; đã thử khôi phục chưa? |

Đặc biệt, **connection pool** thường thuộc lớp ứng dụng/driver hoặc proxy, không phải một đặc tính mặc định giống nhau ở mọi DBMS. Tên trường trong chuỗi kết nối, cách bật TLS và giới hạn số kết nối cần theo tài liệu của driver cụ thể.

Với **kho dữ liệu**, hãy phân biệt ngôn ngữ SQL quen thuộc với những cơ chế riêng của công cụ phân tích: phân vùng, clustering, định dạng cột, cách tính tài nguyên và chính sách cập nhật có thể khác hệ CSDL giao dịch. Hai hệ đều nói “SQL” không có nghĩa có cùng khả năng và chi phí thực thi.

## 10. Tình huống thực tế: chuyển ứng dụng từ PostgreSQL sang SQL Server

Một nhóm có backend dùng PostgreSQL và chuẩn bị hỗ trợ thêm SQL Server. Truy vấn cơ bản như `SELECT` và `JOIN` có thể giữ tương đối gần, nhưng nhóm phải rà soát ít nhất các điểm sau:

| Thành phần | Ở PostgreSQL | Khi hỗ trợ SQL Server |
| --- | --- | --- |
| Tạo khóa tự động | `GENERATED ... AS IDENTITY` hoặc sequence | Điều chỉnh sang `IDENTITY(1, 1)` hoặc cơ chế phù hợp. |
| Lấy bản ghi sau khi chèn | `RETURNING` | Đổi sang `OUTPUT INSERTED...` hoặc giao diện tương đương. |
| Phân trang | `LIMIT ... OFFSET ...` | Dùng `ORDER BY ... OFFSET ... FETCH NEXT ...`. |
| Kiểu đúng/sai | `BOOLEAN` | Ánh xạ sang `BIT` và kiểm tra biểu thức lọc. |
| Tự xử lý xung đột | `ON CONFLICT` | Thiết kế upsert đúng trên SQL Server, cân nhắc tranh chấp đồng thời. |
| Quản lý giao dịch và khóa | PostgreSQL MVCC và các mức cô lập | Kiểm tra chế độ cô lập/cấu hình đọc dữ liệu, viết lại những khóa đặc thù. |
| Migration và SQL thuần | Cú pháp DDL, hàm, kiểu dữ liệu PostgreSQL | Có bộ migration riêng hoặc tầng sinh SQL theo dialect. |

Quy trình làm việc hợp lý:

1. **Liệt kê các hành vi ứng dụng cần:** ràng buộc duy nhất, giao dịch tạo đơn, phân trang ổn định, xử lý đồng thời và sao lưu.
2. **Tách SQL chung khỏi mã phụ thuộc hệ:** xác định lệnh, kiểu dữ liệu, hàm và công cụ chỉ PostgreSQL mới hiểu.
3. **Thiết kế lớp truy cập dữ liệu phù hợp:** ORM hỗ trợ dialect có thể giúp giảm khác biệt, nhưng không tự làm tương đương mọi tính năng.
4. **Tạo migration riêng và dữ liệu thử đại diện:** kiểm tra giá trị `NULL`, Unicode, múi giờ, số thập phân, khóa ngoại, xung đột dữ liệu.
5. **Kiểm thử cả hành vi và hiệu năng:** đặc biệt các tình huống truy cập đồng thời, rollback, phân trang và truy vấn với dữ liệu lớn.
6. **Xác nhận điều kiện triển khai:** phiên bản, tài khoản, quyền, driver, cấu hình, sao lưu, theo dõi và khả năng khôi phục.

Một tài liệu kỹ thuật rõ ràng nên ghi kiểu:

> “Dịch vụ dùng PostgreSQL phiên bản đã được kiểm thử, tạo ID bằng identity column, lấy ID sau chèn bằng `RETURNING`, phân trang theo `ORDER BY (created_at, order_id)` và có kiểm thử đồng thời cho luồng trừ tồn kho.”

Câu này có giá trị hơn “hệ thống dùng SQL chuẩn” vì nêu được **hành vi cần thiết, cơ chế đang dùng và phạm vi kiểm chứng**.

## 11. Bảng tra nhanh: đâu là chuẩn chung, đâu là riêng từng hệ?

| Nhận định | Đánh giá | Giải thích |
| --- | --- | --- |
| “Khóa chính dùng để định danh bản ghi trong bảng quan hệ.” | **Khái niệm chung** | Ý tưởng nhất quán trên nhiều DBMS quan hệ, dù cú pháp tạo khóa và kiểu ID có thể khác. |
| “`SELECT`, `JOIN`, `WHERE` là thành phần của SQL.” | **Chuẩn phổ biến** | Được mô tả trong SQL chuẩn, nhưng tên hàm, kiểu dữ liệu và chi tiết thực thi vẫn khác nhau. |
| “`LIMIT 10` chạy trên tất cả DBMS có SQL.” | **Sai** | SQL Server và Oracle có cú pháp phân trang khác. |
| “`schema` có nghĩa giống nhau trong MySQL và PostgreSQL.” | **Sai** | Trong MySQL, schema thường đồng nghĩa database; PostgreSQL có schema nằm bên trong database. |
| “Mọi hệ nhận `CHECK` đều đã kiểm tra giá trị sai.” | **Sai** | Phải xét phiên bản, engine và khả năng thực thi ràng buộc. |
| “Có transaction nên hai người mua hàng cuối luôn an toàn.” | **Sai** | Cần thiết kế đúng thao tác cập nhật và kiểm tra đồng thời/cô lập. |
| “Đổi driver là đủ để chuyển DBMS.” | **Không bảo đảm** | Có thể phải đổi DDL, dialect, kiểu dữ liệu, migration, giao dịch và vận hành. |
| “Chỉ mục làm mọi truy vấn nhanh hơn.” | **Sai** | Lợi ích tùy truy vấn, dữ liệu và bộ tối ưu; có chi phí ghi và lưu trữ. |

## 12. Tự kiểm tra mức độ hiểu

**Tình huống A.** Một tài liệu ghi “định nghĩa `ON CONFLICT` là SQL chuẩn nên dùng trực tiếp trên MySQL”. Nhận định này có vấn đề gì?

**Gợi ý trả lời:** `ON CONFLICT` là cú pháp upsert của các hệ như PostgreSQL/SQLite, còn MySQL thường dùng `ON DUPLICATE KEY UPDATE`. Cần xác định DBMS, phiên bản, khóa xung đột và hành vi khi chạy đồng thời trước khi quyết định.

**Tình huống B.** Nhóm định nghĩa `FOREIGN KEY` trong SQLite nhưng ứng dụng vẫn ghi được bản ghi tham chiếu tới khách hàng không tồn tại. Nhóm nên kiểm tra điều gì?

**Gợi ý trả lời:** Ngoài cấu trúc bảng và dữ liệu, cần kiểm tra **cấu hình thực thi khóa ngoại ở từng kết nối** (chẳng hạn `PRAGMA foreign_keys`), phiên bản SQLite và đường thực thi của ứng dụng. Không suy ra rằng chỉ cần khai báo khóa ngoại là mọi kết nối đều đang thực thi ràng buộc.

**Tình huống C.** Hai DBMS đều hỗ trợ `DECIMAL`, `TRANSACTION` và `INDEX`. Có thể xem chúng thay thế được nhau ngay không?

**Gợi ý trả lời:** Chưa. Cần so sánh ngữ nghĩa kiểu, độ chính xác, mức cô lập, khóa, hành vi ràng buộc, chi phí truy vấn, driver, migration, sao lưu và khả năng đáp ứng tải. **Tên tính năng giống nhau là điểm bắt đầu đối chiếu, không phải kết luận tương thích.**

Khi gặp thuật ngữ mới trong tài liệu DBMS, hãy luôn phân loại: **khái niệm chung**, **nội dung có trong chuẩn hoặc giao diện phổ biến**, hay **tính năng và tên gọi riêng của một sản phẩm**. Sau đó đối chiếu **phiên bản, cấu hình và hành vi cần kiểm thử**. Thói quen này giúp học SQL dễ hệ thống hơn, tránh thiết kế dựa trên giả định sai và giảm rủi ro khi chọn hoặc thay đổi hệ quản trị dữ liệu.
