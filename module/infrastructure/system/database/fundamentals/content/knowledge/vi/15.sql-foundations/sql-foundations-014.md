# Chuẩn SQL, phương ngữ và giới hạn tính di động

Một nhóm phát triển viết ứng dụng bán hàng dùng PostgreSQL. Các câu truy vấn quen thuộc như `SELECT`, `JOIN` và `GROUP BY` chạy tốt. Sau đó, doanh nghiệp muốn triển khai phiên bản nhỏ trên SQLite, tích hợp một khách hàng sử dụng SQL Server và cân nhắc chuyển một phần hệ thống sang MySQL. Nhóm phát triển thử sao chép toàn bộ mã SQL sang hệ quản trị mới nhưng gặp các vấn đề:

- `LIMIT 20` hoạt động ở một số hệ nhưng không phải cú pháp phân trang mà SQL Server sử dụng.
- Cột `TIMESTAMP` trong PostgreSQL và SQL Server không cùng ý nghĩa.
- `ON CONFLICT DO UPDATE` của PostgreSQL không thể thay bằng câu lệnh giống hệt trong MySQL.
- Hai chuỗi chỉ khác chữ hoa có thể được coi là **trùng** ở một hệ nhưng **khác nhau** ở hệ khác do collation.
- Các ràng buộc, thời điểm kiểm tra khóa ngoại và hành vi `ROLLBACK` khi chạy DDL có thể khác.

Vấn đề không phải SQL “không có chuẩn”, mà là **chuẩn SQL, phần tính năng được triển khai và phương ngữ (dialect) của mỗi DBMS không hoàn toàn trùng nhau**. Ngay cả khi hai hệ chấp nhận cùng một câu SQL, chúng vẫn có thể khác về **kiểu dữ liệu, so sánh, giao dịch, chỉ mục và vận hành**.

Bài học thuộc chương **Nền tảng SQL** trong module `DATABASE_FUNDAMENTALS`. Nội dung xây dựng một cách tiếp cận thực tế: hiểu chuẩn SQL bảo đảm điều gì, xác định phần nào mang tính đặc thù, và kiểm chứng khả năng chuyển đổi giữa các hệ quản trị mà **không đánh mất tính đúng đắn và toàn vẹn dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của bộ tiêu chuẩn **ISO/IEC 9075 (SQL)** và phân biệt chuẩn với sản phẩm DBMS.
- Nhận biết **phần lõi tương đối phổ biến** của SQL và các cú pháp đặc thù PostgreSQL, MySQL, SQLite, SQL Server, Oracle.
- Phân loại sự khác biệt thành **cú pháp**, **ngữ nghĩa dữ liệu**, **ràng buộc/giao dịch**, **hiệu năng** và **vận hành**.
- Viết các truy vấn đơn giản theo hướng dễ di chuyển, đồng thời biết khi nào cần dùng SQL đặc thù để giải quyết yêu cầu.
- So sánh cách viết phân trang, sinh ID, UPSERT, trả về ID vừa tạo, kiểu thời gian, chuỗi, giá trị logic và phép so sánh với `NULL`.
- Đánh giá những rủi ro ít thấy khi chuyển DBMS: collation và khóa duy nhất, độ chính xác số tiền, thực thi khóa ngoại, mặc định của giao dịch.
- Lập **ma trận tương thích**, chiến lược tách lớp SQL và bộ kiểm thử hồi quy xuyên DBMS.

## 2. Chuẩn SQL là gì?

### 2.1. SQL là ngôn ngữ khai báo

SQL thường được gọi là **ngôn ngữ khai báo**: người viết mô tả **kết quả dữ liệu mong muốn**, còn DBMS lựa chọn kế hoạch thực thi phù hợp.

Ví dụ:

```sql
SELECT customer_id, display_name
FROM customers
WHERE customer_id = 101;
```

Người viết không cần chỉ ra DBMS phải đọc trang đĩa nào trước hoặc sử dụng cấu trúc cây chỉ mục ra sao. Bộ tối ưu truy vấn sẽ quyết định theo dữ liệu, thống kê, chỉ mục và khả năng của sản phẩm.

Tuy nhiên, SQL không chỉ để đọc dữ liệu. Nó còn dùng để:

- **Định nghĩa cấu trúc**: `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`.
- **Thay đổi hàng dữ liệu**: `INSERT`, `UPDATE`, `DELETE`.
- **Thiết lập toàn vẹn**: `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`.
- **Điều khiển giao dịch và quyền**: các cơ chế giao dịch, `GRANT` và `REVOKE` theo phạm vi DBMS.

### 2.2. ISO/IEC 9075 và các phiên bản

**ISO/IEC 9075** là họ tiêu chuẩn quốc tế mô tả SQL. Tiêu chuẩn đã phát triển qua nhiều phiên bản, thường được nhắc đến bằng các mốc như **SQL-92, SQL:1999, SQL:2003, SQL:2011, SQL:2016 và SQL:2023**. Các bản mở rộng bổ sung hoặc hoàn thiện những tính năng như truy vấn nâng cao, xử lý XML/JSON, khả năng phân tích và các thành phần khác.

Một điều cần hiểu: **tiêu chuẩn không có nghĩa mọi DBMS bắt buộc hỗ trợ toàn bộ mọi tính năng của phiên bản mới nhất**. SQL có nhiều phần và nhóm tính năng, một số khả năng là tùy chọn; việc đáp ứng tiêu chuẩn cần được xem xét theo **tính năng và mức hỗ trợ cụ thể**, không chỉ dựa vào câu quảng cáo “SQL compliant”.

Cụm từ **“ANSI SQL”** được dùng phổ biến trong trao đổi kỹ thuật để ám chỉ SQL tiêu chuẩn hoặc cú pháp SQL chung, nhưng khi cần xác minh độ tương thích, nên nói chính xác: **tính năng nào**, **theo tiêu chuẩn hoặc cú pháp nào**, **DBMS và phiên bản nào**.

### 2.3. SQL chuẩn khác SQL mà một hệ quản trị chấp nhận

Mỗi DBMS có thể:

1. Triển khai những tính năng được mô tả trong chuẩn SQL.
2. Triển khai một phần của chuẩn, hoặc chỉ ở các phiên bản mới.
3. Bổ sung **cú pháp/hàm/kiểu dữ liệu riêng** nhằm tăng tính tiện lợi hoặc hiệu năng.
4. Áp dụng một số quy tắc mặc định khác, đôi khi vì lịch sử tương thích.
5. Được cấu hình theo các chế độ làm thay đổi hành vi.

Ví dụ, `LIMIT` là cú pháp phổ biến ở PostgreSQL, MySQL và SQLite; nhưng **phân trang theo chuẩn SQL** sử dụng các mệnh đề như `OFFSET` và `FETCH`, với mức hỗ trợ không giống nhau giữa sản phẩm.

**Phương ngữ SQL không nhất thiết là lỗi thiết kế.** Nhiều tính năng đặc thù rất hữu ích. Vấn đề chỉ xuất hiện khi ứng dụng **phụ thuộc vào chúng mà không nhận diện và kiểm thử**.

## 3. “Di động” có nhiều cấp độ khác nhau

Nói một ứng dụng “chạy được trên nhiều database” có thể mang những nghĩa rất khác nhau.

| Cấp độ | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Cú pháp** | Câu SQL được parser chấp nhận không? | `LIMIT` có chạy được ở SQL Server không? |
| **Kiểu dữ liệu** | Giá trị có được lưu và đọc lại cùng ý nghĩa không? | `TIMESTAMP` hoặc `BOOLEAN` có cùng nghĩa không? |
| **Ngữ nghĩa truy vấn** | Cùng dữ liệu cho kết quả tương đương không? | Chuỗi `An` và `an` có so sánh bằng nhau không? |
| **Ràng buộc và giao dịch** | Dữ liệu sai có bị từ chối ở cùng thời điểm không? | FK có được kiểm tra và có thể hoãn không? |
| **Hiệu năng** | Truy vấn vẫn đạt độ trễ và tải mong muốn không? | DBMS mới có dùng chỉ mục cho `ORDER BY` không? |
| **Vận hành** | Migration, backup, khôi phục, sao chép và quyền có tương đương không? | `ALTER TABLE` có tự commit hay giữ khóa bảng không? |

Một câu `SELECT` có thể **đúng cú pháp** trên hai DBMS nhưng vẫn **không di động về ngữ nghĩa**. Ví dụ, phép lọc chuỗi có thể trả số hàng khác vì collation mặc định; `DECIMAL(12,2)` có thể bị xử lý khác về kiểm tra kiểu và độ chính xác trong các hệ có cơ chế lưu dữ liệu khác nhau.

Do đó, độ di động cần được định nghĩa như một **hợp đồng kiểm chứng được**:

> Cùng mô hình nghiệp vụ, cùng bộ dữ liệu kiểm thử và cùng thao tác, kết quả và các điều kiện toàn vẹn quan trọng phải tương đương; sự khác biệt được chấp nhận phải được ghi rõ.

## 4. Phân loại phần SQL tương đối phổ biến và phần cần kiểm tra

### 4.1. Một “lõi chung” hữu ích

Những cấu trúc thường gặp trên nhiều hệ quản trị quan hệ:

- `SELECT ... FROM ... WHERE ...` để đọc và lọc hàng.
- `INNER JOIN`, `LEFT JOIN` và các điều kiện `ON`.
- `GROUP BY`, `HAVING`, `COUNT`, `SUM`, `MIN`, `MAX`.
- `CASE WHEN`, `COALESCE`, `NULLIF`, `IS NULL`.
- `INSERT`, `UPDATE`, `DELETE` và một số dạng `CREATE TABLE` cơ bản.
- `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `FOREIGN KEY`, `CHECK` ở mức tính năng được sản phẩm hỗ trợ.

Dù phổ biến, mỗi cấu trúc vẫn có **rìa tương thích**. Chẳng hạn `CHECK` từng không được thực thi ở các phiên bản MySQL cũ, và SQLite có cấu hình bắt buộc riêng để thực sự kiểm tra khóa ngoại trên một kết nối.

### 4.2. Những khu vực thường khác biệt

| Chủ đề | Vì sao khác biệt dễ xuất hiện? |
|---|---|
| Phân trang | `LIMIT`, `TOP`, `OFFSET ... FETCH` có cú pháp và yêu cầu `ORDER BY` khác nhau. |
| Sinh định danh | `IDENTITY`, `AUTO_INCREMENT`, sequence, rowid. |
| UPSERT | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE` và quy tắc xung đột. |
| Trả ID vừa chèn | `RETURNING`, `OUTPUT`, API/biến theo kết nối. |
| Kiểu boolean | `BOOLEAN`, `BIT`, số nguyên và biểu diễn đúng/sai. |
| Ngày/giờ | Kiểu thời gian, timezone, độ chính xác và hàm xử lý. |
| Chuỗi | Ghép chuỗi, ký tự Unicode, collation, khoảng trắng và chuỗi rỗng. |
| DDL | Đổi kiểu/cột, ràng buộc, chỉ mục và giao dịch khi sửa schema. |
| Khóa/đồng thời | `SELECT ... FOR UPDATE`, mức cô lập và ngữ nghĩa khóa hàng. |
| Phần mở rộng | JSON, array, full-text search, spatial, hàm cửa sổ, index đặc thù. |

**Đừng giả định cứ giống tên lệnh là giống toàn bộ hành vi.** Cùng gọi là `TIMESTAMP`, `SERIALIZABLE` hoặc `UNIQUE` nhưng ý nghĩa thực tế có thể cần đánh giá riêng.

## 5. Xây bộ dữ liệu tối thiểu để thử tính di động

Để tránh so sánh chỉ bằng lý thuyết, ta dùng ví dụ cửa hàng nhỏ gồm khách hàng, đơn hàng và dòng đơn.

### 5.1. DDL minh họa theo hướng ít phụ thuộc phương ngữ

```sql
-- SQL tương đối phổ biến; cần điều chỉnh/kiểm tra trên DBMS đích.
-- ID được cung cấp rõ ràng để chưa phải chọn cơ chế tự tăng.
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    customer_code VARCHAR(30) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE (customer_code)
);

CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    created_on DATE NOT NULL,
    PRIMARY KEY (order_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CHECK (quantity > 0),
    CHECK (unit_price >= 0)
);
```

Lược đồ dùng `DATE` thay vì `TIMESTAMP` để tránh một khác biệt kiểu dữ liệu nổi bật ở SQL Server. Nhưng **đây chỉ là thiết kế ít phụ thuộc hơn, không phải tuyên bố chắc chắn cùng hiệu lực trên mọi DBMS**:

- SQLite áp dụng **type affinity** và cơ chế lưu kiểu linh hoạt; khai báo `DECIMAL(12,2)` không tự đảm bảo quy tắc precision/scale giống PostgreSQL.
- MySQL cần xem phiên bản/engine và chế độ SQL để khẳng định constraint được thực thi theo kỳ vọng.
- Bộ mã và collation của chuỗi `customer_code` có thể khác nhau.
- Các cơ chế cấp ID, quyền và cách kiểm tra schema vẫn phải thiết lập riêng.

### 5.2. Dữ liệu mẫu có hàng 0 quan hệ

```sql
INSERT INTO customers (customer_id, customer_code, display_name)
VALUES
    (1, 'KH-001', 'Nguyễn An'),
    (2, 'KH-002', 'Trần Bình'),
    (3, 'KH-003', 'Lê Chi');

INSERT INTO orders (order_id, customer_id, order_status, created_on)
VALUES
    (101, 1, 'PAID', '2026-12-10'),
    (102, 1, 'NEW', '2026-12-11'),
    (103, 2, 'PAID', '2026-12-12');

INSERT INTO order_items (order_id, line_no, quantity, unit_price)
VALUES
    (101, 1, 2, 150000.00),
    (101, 2, 1, 50000.00),
    (102, 1, 1, 200000.00),
    (103, 1, 3, 100000.00);
```

Các literal ngày ở đây được đưa vào cột `DATE`; việc chuyển từ chuỗi định dạng ISO như `'2026-12-10'` sang ngày cần được kiểm tra với driver và DBMS. Trong ứng dụng, **tham số có kiểu ngày** thường an toàn và rõ hơn việc ghép literal ngày vào SQL.

### 5.3. Truy vấn gần với lõi SQL chung

Lấy tổng số đơn đã thanh toán của từng khách, kể cả khách không có đơn:

```sql
SELECT c.customer_id,
       c.display_name,
       COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.display_name
ORDER BY c.customer_id;
```

**Kết quả dự kiến:**

| customer_id | display_name | paid_order_count |
|---:|---|---:|
| 1 | Nguyễn An | 1 |
| 2 | Trần Bình | 1 |
| 3 | Lê Chi | 0 |

Đây là ví dụ tốt về tính di động vì:

- `LEFT JOIN` giữ khách chưa có đơn.
- Lọc trạng thái trong `ON` để không loại bỏ hàng khách không có đơn.
- `COUNT(o.order_id)` đếm đơn có ID khớp, không đếm hàng trống phía bên phải.
- `GROUP BY` liệt kê đầy đủ cột không tổng hợp trong `SELECT`, tránh phụ thuộc cách DBMS suy diễn nhóm.

Nếu đặt `o.order_status = 'PAID'` trong `WHERE`, khách `3` biến mất vì phép lọc loại hàng có phía đơn `NULL`. Đây là **lỗi ngữ nghĩa truy vấn**, không phải lỗi của một phương ngữ.

### 5.4. Một truy vấn dùng chung chưa bảo đảm dữ liệu giống nhau

Hãy thử hai mã `'KH-A'` và `'kh-a'` trên cột có `UNIQUE`. Một DBMS/collation có thể coi chúng là khác nhau; một DBMS/collation khác có thể coi là trùng. Nếu không định nghĩa quy tắc so sánh mã từ đầu, lược đồ phía trên có thể bảo vệ **hai quy tắc duy nhất khác nhau** ở hai hệ.

Bài học: **viết SQL ít phụ thuộc phương ngữ là một bước; khẳng định hợp đồng dữ liệu có nghĩa như nhau mới là mục tiêu**.

## 6. Khác biệt 1: phân trang và giới hạn số hàng

Một ứng dụng cần lấy **10 đơn mới nhất**, sắp theo thời điểm và ID để thứ tự không mơ hồ.

### 6.1. PostgreSQL, MySQL và SQLite

```sql
-- PostgreSQL / MySQL / SQLite: cú pháp LIMIT phổ biến.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
LIMIT 10 OFFSET 20;
```

Câu trên lấy tối đa 10 hàng sau khi bỏ qua 20 hàng đầu theo thứ tự đã chỉ định.

### 6.2. SQL Server

```sql
-- SQL Server: phân trang bằng OFFSET ... FETCH.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

Đối với việc chỉ lấy 10 hàng đầu, SQL Server còn có cú pháp riêng:

```sql
-- SQL Server
SELECT TOP (10) order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC;
```

### 6.3. Cú pháp hướng tiêu chuẩn và Oracle

Cú pháp `FETCH FIRST ... ROWS ONLY` thuộc họ tính năng giới hạn số hàng trong các phiên bản SQL hiện đại; mức hỗ trợ tùy DBMS:

```sql
-- PostgreSQL và Oracle hiện đại hỗ trợ dạng này;
-- không mặc định mọi DBMS khác hỗ trợ nguyên văn.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
FETCH FIRST 10 ROWS ONLY;
```

Một câu SQL **“đúng theo hướng chuẩn” không bảo đảm chạy trên mọi sản phẩm**. Chẳng hạn, MySQL thường dùng `LIMIT`; SQL Server thường dùng `TOP` hoặc `OFFSET ... FETCH` với `ORDER BY`.

**Điểm chung quan trọng hơn cú pháp:** cần `ORDER BY` xác định. Nếu không sắp xếp, cơ sở dữ liệu **không bảo đảm “10 hàng đầu” là mười hàng nào**. Với dữ liệu thay đổi liên tục, phân trang bằng `OFFSET` vẫn có nguy cơ trùng/bỏ sót giữa các trang; nên cân nhắc **keyset pagination** khi phù hợp.

## 7. Khác biệt 2: tự sinh khóa chính

Các hệ quản trị dùng nhiều cơ chế sinh ID, dù mục đích đều là cấp định danh cho bản ghi.

| DBMS | Ví dụ khai báo cột ID | Điểm lưu ý |
|---|---|---|
| PostgreSQL | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | Dùng identity hoặc sequence, có quy tắc riêng khi chèn ID tường minh. |
| MySQL (InnoDB) | `id BIGINT AUTO_INCREMENT PRIMARY KEY` | Cơ chế cấp số và thông tin sequence phụ thuộc sản phẩm. |
| SQLite | `id INTEGER PRIMARY KEY` | Trong bảng rowid thông thường, đây là alias của rowid; không cần dùng `AUTOINCREMENT` cho mọi bảng. |
| SQL Server | `id BIGINT IDENTITY(1,1) PRIMARY KEY` | Giá trị identity không bảo đảm liên tục không có khoảng trống. |
| Oracle hiện đại | `id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY` | Phụ thuộc phiên bản và dạng identity được chọn. |

Một số điều cần thống nhất:

- **Khóa chính không mặc định được sinh tự động.** `BIGINT PRIMARY KEY` thuần túy không cho biết ID đến từ đâu.
- **ID tự tăng không bảo đảm dãy liên tục**: rollback, cache, lỗi và thao tác cấp số có thể tạo khoảng trống.
- **ID không tự bảo vệ quyền truy cập**; biết số ID không có nghĩa người dùng được xem hàng đó.
- Nếu cần phát sinh ID offline hoặc trên nhiều nút, có thể dùng UUID hoặc chiến lược cấp ID khác, nhưng kiểu lưu và trình sinh phải được kiểm tra riêng.

### 7.1. Vì sao không thể chỉ thay tên từ khóa?

Khác biệt không chỉ là `IDENTITY` so với `AUTO_INCREMENT`:

- PostgreSQL sequence có thể được truy vấn/quản lý qua các hàm và đối tượng riêng.
- MySQL có trạng thái ID tự tăng được liên kết với bảng và kết nối.
- SQLite `INTEGER PRIMARY KEY` có liên hệ đặc biệt với rowid; những cột kiểu `INT PRIMARY KEY` hoặc bảng `WITHOUT ROWID` có hành vi khác.
- SQL Server có cơ chế `IDENTITY_INSERT` để chèn ID tường minh trong những tình huống có quyền và cấu hình phù hợp.

Khi chuyển DBMS, hãy kiểm tra **giá trị ID hiện có**, cách cấp ID mới, phạm vi dãy, xung đột sau nhập dữ liệu và các bảng con đang tham chiếu. Không chỉ thay thế chuỗi trong tệp DDL.

## 8. Khác biệt 3: UPSERT khi có xung đột khóa duy nhất

**UPSERT** thường được hiểu là: nếu chưa có hàng thì chèn; nếu hàng theo khóa được xác định đã tồn tại thì cập nhật hoặc bỏ qua. Nhu cầu này phổ biến trong nhập dữ liệu từ API hoặc đồng bộ danh mục.

Giả sử bảng `products` có `sku` là khóa duy nhất, và cần cập nhật tên khi SKU đã tồn tại.

### 8.1. PostgreSQL

```sql
-- PostgreSQL: giả định products(sku UNIQUE, product_name).
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON CONFLICT (sku)
DO UPDATE SET product_name = EXCLUDED.product_name;
```

`EXCLUDED` đại diện cho giá trị dự định chèn trong nhánh xung đột.

### 8.2. SQLite

```sql
-- SQLite hiện đại hỗ trợ cú pháp UPSERT tương tự.
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON CONFLICT (sku)
DO UPDATE SET product_name = excluded.product_name;
```

SQLite có những phiên bản và quy tắc parser riêng; không thể mặc định mọi SQLite cũ hỗ trợ cùng cú pháp.

### 8.3. MySQL

```sql
-- MySQL: minh họa với giá trị cập nhật rõ ràng.
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON DUPLICATE KEY UPDATE
    product_name = 'Bình giữ nhiệt';
```

MySQL không dùng cùng cú pháp `ON CONFLICT (sku)` trong ví dụ trên. Quan trọng hơn, `ON DUPLICATE KEY UPDATE` phản ứng với các xung đột khóa `PRIMARY KEY` hoặc `UNIQUE` phù hợp của bảng, nên **không nhất thiết xác định riêng một khóa xung đột theo cách PostgreSQL làm**. Nếu bảng có nhiều khóa duy nhất, phải hiểu rõ điều kiện nào kích hoạt cập nhật.

### 8.4. SQL Server

SQL Server có `MERGE` và nhiều cách viết khác để kết hợp chèn/cập nhật, nhưng không có cú pháp `INSERT ... ON CONFLICT` giống PostgreSQL. Một quy trình an toàn có thể dùng **`UPDATE` có điều kiện rồi `INSERT` trong transaction**, kết hợp ràng buộc `UNIQUE` và cách xử lý xung đột/khóa phù hợp với SQL Server. `MERGE` có những điều kiện cạnh tranh và giới hạn hành vi cần kiểm tra khi dùng.

**Đừng chuyển đổi UPSERT bằng thay thế văn bản đơn giản.** Cần thử trường hợp hai yêu cầu đồng thời, xung đột với nhiều khóa duy nhất, cập nhật 0 hàng, lỗi transaction và cách retry. Chính ràng buộc duy nhất của DBMS là hàng rào cuối cùng chống tạo trùng dữ liệu.

## 9. Khác biệt 4: trả lại ID hoặc hàng vừa ghi

Ứng dụng thêm một đơn mới và cần `order_id` để tạo các dòng hàng liên quan. Các DBMS cung cấp API/cú pháp khác nhau.

### 9.1. PostgreSQL và SQLite hiện đại

```sql
-- PostgreSQL; SQLite phiên bản có hỗ trợ RETURNING.
INSERT INTO orders (order_id, customer_id, order_status, created_on)
VALUES (104, 1, 'NEW', '2026-12-13')
RETURNING order_id;
```

Với bảng ID sinh tự động, cột `order_id` thường được **bỏ khỏi danh sách INSERT**, sau đó `RETURNING` trả giá trị được DBMS cấp. Trong lược đồ chung ở phần 5, ta đã cố ý cung cấp ID tường minh để tránh khác biệt bộ sinh số.

### 9.2. SQL Server

```sql
-- SQL Server: OUTPUT xuất giá trị hàng được chèn.
INSERT INTO orders (order_id, customer_id, order_status, created_on)
OUTPUT INSERTED.order_id
VALUES (104, 1, 'NEW', '2026-12-13');
```

Trong SQL Server, `OUTPUT INSERTED...` có cú pháp và giới hạn riêng, nhất là khi bảng có trigger hoặc khi dùng `OUTPUT ... INTO`. Không thể chỉ đổi từ khóa `RETURNING` thành `OUTPUT` và giữ nguyên vị trí mọi mệnh đề.

### 9.3. MySQL và API driver

Với bảng `AUTO_INCREMENT`, ứng dụng MySQL có thể dùng kết quả sinh ID được driver cung cấp hoặc kiểm tra `LAST_INSERT_ID()` trên **cùng kết nối** theo phạm vi thích hợp. Không được lấy `MAX(id)` từ bảng để suy ra ID vừa tạo: một giao dịch khác có thể chèn bản ghi cùng lúc, và quy tắc đó không đáng tin cậy.

**Nguyên tắc thiết kế lớp truy cập dữ liệu:** tạo phương thức nghiệp vụ như `createOrder() -> orderId`; cách trả ID cụ thể nằm trong adapter SQL tương ứng. Logic ứng dụng không nên phải tự chọn giữa `RETURNING`, `OUTPUT` và API theo kết nối ở khắp các màn hình.

## 10. Khác biệt 5: kiểu dữ liệu có cùng tên nhưng không cùng nghĩa

### 10.1. BOOLEAN không phải lúc nào cũng có cùng kiểu lưu trữ

| DBMS | Cách biểu diễn thông dụng | Điều cần kiểm tra |
|---|---|---|
| PostgreSQL | `BOOLEAN` với `TRUE`/`FALSE`. | Cách truyền/nhận qua driver, `NULL`, phép so sánh. |
| MySQL | `BOOLEAN`/`BOOL` thường là bí danh của `TINYINT(1)`. | Không mặc định chỉ lưu được 0 và 1 nếu không có constraint phù hợp. |
| SQLite | Không có lớp lưu trữ boolean chuyên biệt trong mô hình type affinity phổ biến. | `TRUE`/`FALSE` thường là 1/0, cần kiểm tra constraint khi muốn chỉ có hai giá trị. |
| SQL Server | `BIT`, thường dùng 0/1/`NULL`. | Cách viết literal và binding khác PostgreSQL. |

Vì vậy câu:

```sql
WHERE is_active = TRUE
```

có thể được chấp nhận hoặc có cách viết phù hợp khác tùy DBMS và kiểu cột. Với SQL Server, một dạng thông dụng là `WHERE is_active = 1` khi cột `BIT`.

Nếu ứng dụng quản lý trạng thái có nhiều hơn hai giá trị — ví dụ `DRAFT`, `ACTIVE`, `SUSPENDED` — không nên cố ép tất cả thành một cột boolean. Đó là **vấn đề mô hình nghiệp vụ**, không phải riêng vấn đề phương ngữ.

### 10.2. TIMESTAMP đặc biệt dễ gây hiểu nhầm

Một ví dụ rất quan trọng:

- Trong **PostgreSQL**, `TIMESTAMP` là kiểu thời gian **không kèm múi giờ**; `TIMESTAMPTZ` thể hiện một thời điểm theo cách PostgreSQL quản lý và hiển thị dựa trên cấu hình múi giờ.
- Trong **SQL Server**, `TIMESTAMP` là tên lịch sử/bí danh của **`ROWVERSION`**, một giá trị nhị phân dùng cho phiên bản hóa hàng, **không phải kiểu ngày giờ**. Để lưu thời điểm, SQL Server thường dùng `DATETIME2` hoặc `DATETIMEOFFSET` theo mục đích.
- Trong **MySQL**, `TIMESTAMP` và `DATETIME` có những khác biệt về chuyển đổi múi giờ và phạm vi biểu diễn; không nên tự coi chúng tương đương.
- Trong **SQLite**, thời gian thường được biểu diễn bằng các dạng lưu như văn bản ISO, số nguyên hoặc số thực, cùng hàm ngày giờ và quy ước ứng dụng.

Chỉ dựa vào tên `TIMESTAMP` rồi tạo DDL bằng thay thế chuỗi có thể làm **mất hoàn toàn ý nghĩa cột**.

### 10.3. DATE, thời điểm tuyệt đối và múi giờ

Một lịch học ngày `2027-01-10` là **ngày lịch**, không nhất thiết là một thời điểm UTC. Một sự kiện thanh toán tại 10:30 giờ Việt Nam là **một thời điểm cụ thể**, cần quy tắc chuyển đổi/hiển thị theo múi giờ.

Khi thiết kế khả năng di động, hãy phân biệt:

1. **Ngày lịch**: dùng kiểu/ngữ nghĩa ngày, không tự thêm múi giờ.
2. **Thời điểm tuyệt đối**: lưu/trao đổi theo quy ước rõ, chẳng hạn UTC hoặc một kiểu dữ liệu có hỗ trợ offset.
3. **Giờ địa phương dự kiến**: cần quy tắc múi giờ/vùng và cách xử lý giờ chuyển mùa ở những nơi áp dụng.

Tránh đưa chuỗi ngày không có kiểu vào mọi truy vấn rồi hi vọng DBMS hiểu như nhau. Ưu tiên **binding tham số có kiểu dữ liệu** qua driver và kiểm tra trường hợp biên về múi giờ, thời gian mùa hè, độ chính xác microsecond/millisecond.

### 10.4. DECIMAL/NUMERIC không bảo đảm cùng chế độ lưu trên mọi hệ

`DECIMAL(12,2)` hoặc `NUMERIC(12,2)` thường thể hiện ý định lưu số thập phân chính xác với giới hạn chữ số và phần lẻ. Nhưng:

- PostgreSQL, MySQL và SQL Server có quy tắc và giới hạn về precision/scale cần kiểm tra.
- SQLite với type affinity thông dụng không mặc định thực thi precision/scale như các DBMS có kiểu số thập phân cố định; phép tính tiền có thể cần mô hình/lớp xử lý khác.
- Hành vi làm tròn khi ghi hoặc khi tính toán có thể khác giữa sản phẩm và cấu hình.

Với tiền, không nên chọn `FLOAT/DOUBLE` chỉ để tránh phân tích kiểu số. Nếu di chuyển dữ liệu tài chính, hãy dùng **bộ test số liệu cực trị, số lẻ, số âm nếu nghiệp vụ cho phép, phép cộng/trừ/nhân và làm tròn**. Có thể cân nhắc lưu đơn vị nhỏ nhất bằng số nguyên nếu hợp đồng tiền tệ phù hợp, nhưng phải xác định rõ scale và giới hạn.

## 11. Khác biệt 6: chuỗi, Unicode, dấu và collation

### 11.1. Cùng một `VARCHAR` chưa chắc cùng tập ký tự

Các DBMS có lựa chọn encoding và kiểu cột khác nhau:

- PostgreSQL thường dùng encoding `UTF8` cho database nếu được cấu hình như vậy, cùng cơ chế chuyển mã phía client.
- MySQL dùng charset như `utf8mb4` cùng collation riêng ở cấp database/bảng/cột; cần tránh nhầm với các tên cũ giới hạn tập ký tự.
- SQL Server có `NVARCHAR` cho Unicode theo cơ chế của sản phẩm; các lựa chọn UTF-8 cho `VARCHAR` phụ thuộc phiên bản và collation.
- SQLite lưu chuỗi theo các cơ chế encoding của engine và type affinity; collation đi kèm có giới hạn ngôn ngữ riêng.

**Encoding** trả lời “ký tự được biểu diễn bằng byte thế nào?”, **collation** trả lời “hai chuỗi so sánh/sắp xếp thế nào?”. Đây là hai câu hỏi độc lập.

### 11.2. Trùng mã nghiệp vụ phụ thuộc ngữ nghĩa so sánh

Giả sử mã khách `'KH-An'` và `'KH-an'`:

| Chính sách | Kết quả mong đợi |
|---|---|
| Mã phân biệt hoa–thường | Hai giá trị khác nhau. |
| Mã không phân biệt hoa–thường | Hai giá trị trùng. |
| Mã chỉ cho phép chữ cái ASCII viết hoa và số | Cần chuẩn hóa hoặc từ chối dữ liệu không phù hợp trước khi kiểm tra trùng. |

Một `UNIQUE (customer_code)` chỉ có ý nghĩa đúng khi **collation, bộ ký tự được phép và quy tắc normalization** phù hợp với nghiệp vụ. Từ MySQL sang PostgreSQL hoặc SQL Server, chỉ chuyển câu `CREATE TABLE` có thể khiến những mã trước đây không trùng nay bị coi là trùng, hoặc ngược lại.

### 11.3. NULL, chuỗi rỗng và khoảng trắng cuối

Một số khác biệt cần đặc biệt kiểm thử:

- Chuỗi rỗng `''` khác `NULL` trong nhiều DBMS, nhưng **Oracle Database truyền thống** xử lý chuỗi ký tự rỗng tương đương `NULL` trong những ngữ cảnh ký tự thông dụng.
- So sánh chuỗi có khoảng trắng cuối có thể phụ thuộc kiểu `CHAR`/`VARCHAR`, collation và DBMS.
- So sánh có/không phân biệt dấu, hoa–thường, và các dạng Unicode tương đương có thể khác.
- `LOWER()` không có nghĩa là “bỏ mọi dấu” hoặc “chuẩn hóa Unicode hoàn chỉnh”.

Dữ liệu tiếng Việt cần bộ test đặc biệt: `An`/`an`, `Hoa`/`Hòa`, `d`/`đ`, ký tự tiền hợp thành và chuỗi có dấu kết hợp. **Không suy từ tên collation rằng tất cả ký tự sẽ được xử lý như nhau ở mọi hệ**.

### 11.4. Ghép chuỗi và hàm xử lý chuỗi

Theo SQL chuẩn, phép nối chuỗi thường dùng `||`:

```sql
-- PostgreSQL / SQLite / Oracle: dạng nối chuỗi phổ biến.
SELECT 'Ma: ' || customer_code AS label
FROM customers;
```

Trong MySQL mặc định, `||` thường được hiểu như một toán tử logic, trừ khi cấu hình SQL mode phù hợp; có thể dùng `CONCAT`:

```sql
-- MySQL
SELECT CONCAT('Ma: ', customer_code) AS label
FROM customers;
```

Trong SQL Server, `CONCAT` cũng có sẵn trong các phiên bản hiện đại; toán tử `+` được dùng cho nối chuỗi trong những ngữ cảnh nhưng có quy tắc riêng về kiểu và `NULL`.

Không nên thay `||` bằng `CONCAT` mà quên kiểm thử `NULL`: **ngữ nghĩa khi một đối số là `NULL` có thể khác giữa các hàm/DBMS**. Với dữ liệu có thể thiếu, hãy xác định rõ giá trị hiển thị mong muốn và dùng `COALESCE` phù hợp nếu cần.

## 12. Khác biệt 7: NULL và logic ba giá trị

### 12.1. Quy tắc nền tảng tương đối phổ biến

Trong SQL chuẩn, `NULL` biểu thị không có giá trị tại vị trí dữ liệu đó. Phép so sánh thông thường với `NULL` thường trả `UNKNOWN`:

```sql
SELECT customer_id
FROM customers
WHERE display_name = NULL;
```

Điều kiện trên không phải cách tìm tên bị thiếu. Câu đúng là:

```sql
SELECT customer_id
FROM customers
WHERE display_name IS NULL;
```

`WHERE` chỉ giữ hàng mà điều kiện đánh giá thành `TRUE`. `FALSE` và `UNKNOWN` không được giữ.

### 12.2. So sánh hai giá trị tùy chọn theo cách coi hai NULL là khớp

Đôi khi ứng dụng cần coi **hai giá trị đều thiếu là tương đương**. Cú pháp không hoàn toàn thống nhất:

| DBMS | Cách dùng minh họa |
|---|---|
| PostgreSQL | `a IS NOT DISTINCT FROM b` |
| MySQL | `a <=> b` |
| SQLite | `a IS b` đối với ngữ nghĩa so sánh phù hợp, hoặc `IS NOT DISTINCT FROM` ở phiên bản hỗ trợ. |
| SQL Server 2022 trở lên | `a IS NOT DISTINCT FROM b` |

Không được tự mặc định `a = b` coi `NULL = NULL` là `TRUE`. Với SQL Server đời cũ hoặc nơi không có toán tử tương đương, có thể diễn đạt bằng điều kiện kết hợp, nhưng phải kiểm tra kiểu, `NULL` và kế hoạch chỉ mục.

### 12.3. NULL trong UNIQUE và CHECK

Ngay cả khi cú pháp `UNIQUE`/`CHECK` có mặt ở nhiều hệ, một số quy tắc cụ thể vẫn khác:

- **UNIQUE và nhiều hàng NULL:** PostgreSQL mặc định cho phép nhiều `NULL` đối với nhiều trường hợp khóa duy nhất; SQL Server có hành vi khác với `UNIQUE` chứa `NULL`; SQLite/MySQL có quy tắc riêng. PostgreSQL còn có tùy chọn `NULLS NOT DISTINCT` trong các phiên bản hỗ trợ.
- **CHECK và UNKNOWN:** theo ngữ nghĩa SQL thông dụng, `CHECK (quantity > 0)` không tự cấm `quantity = NULL`, vì `NULL > 0` là `UNKNOWN` chứ không phải `FALSE`. Cần `NOT NULL` khi bắt buộc.
- **Thời điểm kiểm tra:** có DBMS cho phép trì hoãn một số constraint tới `COMMIT`, DBMS khác không hỗ trợ.

**Tính di động không chỉ là lệnh `CREATE TABLE` chạy được**; phải thử xem dữ liệu bất hợp lệ có thật sự bị từ chối cùng cách không.

## 13. Khác biệt 8: GROUP BY và các hàm tổng hợp

Một truy vấn dễ gây bất tương thích:

```sql
-- Không an toàn nếu customer_id có nhiều display_name hoặc
-- DBMS không chấp nhận cột ngoài GROUP BY.
SELECT customer_id, display_name, COUNT(*)
FROM customers
GROUP BY customer_id;
```

Một số hệ quản trị có quy tắc nhận diện phụ thuộc hàm hoặc chế độ cho phép truy vấn như vậy; hệ khác từ chối. Trong SQLite, việc chọn một cột không có trong nhóm/tổng hợp có thể được xử lý linh hoạt hơn và dẫn đến giá trị không có ý nghĩa nghiệp vụ rõ ràng; MySQL có thể khác theo chế độ `ONLY_FULL_GROUP_BY`.

**Mẫu dễ chuyển đổi hơn** là nhóm theo những biểu thức không tổng hợp cần xuất hiện:

```sql
SELECT customer_id, display_name, COUNT(*) AS row_count
FROM customers
GROUP BY customer_id, display_name;
```

Tương tự, `COUNT(*)` khác `COUNT(column)`: cái thứ nhất đếm hàng, cái thứ hai bỏ qua các giá trị `NULL`. Đây là ngữ nghĩa cần giữ khi di chuyển, không phải khác biệt chỉ về hiệu năng.

### 13.1. Đếm có điều kiện thay vì phụ thuộc hàm đặc thù

Ví dụ, cần đếm số đơn đã thanh toán theo khách. Một cách dùng rộng rãi là:

```sql
SELECT c.customer_id,
       SUM(
           CASE
               WHEN o.order_status = 'PAID' THEN 1
               ELSE 0
           END
       ) AS paid_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

Với mỗi khách, `LEFT JOIN` tạo ít nhất một hàng kết quả, nên nhánh `ELSE 0` giúp khách không có đơn nhận số 0. Cần xét logic `NULL` khi cột điều kiện có thể thiếu.

PostgreSQL có cú pháp tổng hợp có điều kiện như `COUNT(*) FILTER (WHERE ...)`; một số DBMS khác không hỗ trợ tương đương. **Không nên cấm dùng tính năng tốt chỉ vì không dùng chung**, nhưng adapter hoặc lớp truy vấn cần biết cách diễn đạt tương ứng.

## 14. Khác biệt 9: DDL, khóa ngoại và giao dịch

### 14.1. Định nghĩa bảng tương tự, thời điểm kiểm tra có thể khác

Bốn DBMS phổ biến có những khác biệt quan trọng:

| Chủ đề | PostgreSQL | MySQL (InnoDB) | SQLite | SQL Server |
|---|---|---|---|---|
| Khóa ngoại được thực thi | Có theo cấu hình/ràng buộc hợp lệ. | Có với InnoDB và khai báo phù hợp. | Cần bật kiểm tra FK ở từng kết nối và xác minh cấu hình. | Có, nhưng constraint có thể ở trạng thái disabled/untrusted tùy quản trị. |
| FK hoãn tới COMMIT | Có thể với `DEFERRABLE`. | Không có chế độ deferred tương đương chuẩn. | Có với FK khai báo deferred/cơ chế được hỗ trợ, khi kiểm tra FK được bật. | Không có cú pháp `DEFERRABLE INITIALLY DEFERRED` tương đương. |
| UNIQUE/PK deferred | Có cho constraint được khai báo deferrable. | Không có cùng cơ chế. | Không có cơ chế tương đương PostgreSQL cho UNIQUE/PK. | Không có cơ chế tương đương. |
| DDL trong transaction | Nhiều lệnh hỗ trợ rollback, có ngoại lệ. | Nhiều DDL làm implicit commit. | DDL thường có thể tham gia transaction, tùy lệnh. | Nhiều DDL tham gia transaction theo giới hạn sản phẩm. |

Với SQLite, một quy trình kiểm tra cơ bản là:

```sql
-- SQLite: bật và kiểm tra ở từng kết nối, trước khi BEGIN.
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
```

Nếu ứng dụng dùng connection pool, **mỗi kết nối** cần cấu hình theo yêu cầu. Không nên bật trên một kết nối rồi cho rằng toàn bộ pool đều tự bật.

Trong MySQL, **tắt `foreign_key_checks` không phải là hoãn FK đến commit**; dữ liệu sai chèn khi kiểm tra tắt không tự được xác thực lại hoàn toàn khi bật lên. Phải phân biệt hai cơ chế.

### 14.2. DDL giao dịch và implicit commit

Một migration trên PostgreSQL thường có thể dùng:

```sql
-- PostgreSQL: ví dụ thay đổi schema có giao dịch.
BEGIN;
ALTER TABLE orders ADD COLUMN source_channel VARCHAR(20);
ROLLBACK;
```

Với `ALTER` thuộc nhóm hỗ trợ giao dịch, `ROLLBACK` có thể quay lại thay đổi định nghĩa. Nhưng không phải mọi DDL PostgreSQL đều được phép đặt trong transaction block; ví dụ `CREATE INDEX CONCURRENTLY` có giới hạn riêng.

Trong MySQL, nhiều câu DDL làm **implicit commit**, nên `BEGIN ... ROLLBACK` không có nghĩa ta sẽ hoàn tác chúng như `INSERT`. Một số tính năng **atomic DDL** giúp trạng thái nhất quán khi xảy ra sự cố, nhưng không đồng nghĩa rollback DDL trong cùng giao dịch ứng dụng.

**Bài kiểm tra migration bắt buộc:** nếu lệnh thứ hai lỗi, lệnh đầu đã được commit chưa? Ứng dụng có thể tiếp tục chạy với nửa schema cũ, nửa schema mới không?

### 14.3. Cách ALTER TABLE cũng khác

Ví dụ:

- PostgreSQL: `ALTER TABLE products ALTER COLUMN product_name TYPE VARCHAR(200)`.
- MySQL: nhiều trường hợp dùng `ALTER TABLE products MODIFY COLUMN product_name VARCHAR(200)`.
- SQL Server: có cú pháp `ALTER TABLE products ALTER COLUMN product_name VARCHAR(200) NOT NULL` theo trạng thái nullable mong muốn.
- SQLite: một số thay đổi cần **tạo bảng mới và sao chép/biến đổi dữ liệu**, không chỉ đổi kiểu bằng `ALTER COLUMN`.

Ngoài cú pháp, cần kiểm tra **thời gian khóa, việc viết lại bảng, sự tương thích của index/trigger/view và khả năng rollback**. Hai câu lệnh cho ra cùng cấu trúc đích vẫn có thể có chi phí vận hành rất khác nhau.

## 15. Khác biệt 10: giao dịch, mức cô lập và khóa khi ghi

### 15.1. Cùng tên mức cô lập chưa đủ để suy ra hành vi

Các tên mức cô lập như `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` xuất hiện trong tiêu chuẩn SQL và tài liệu DBMS. Nhưng thực thi phụ thuộc kiến trúc **MVCC, khóa, snapshot và cơ chế phát hiện xung đột** của từng sản phẩm.

Ví dụ:

- PostgreSQL có các mức cô lập với cơ chế MVCC và phát hiện xung đột theo tính năng đang dùng.
- MySQL InnoDB có cơ chế khóa và cách đọc nhất quán đặc trưng, cùng ảnh hưởng của transaction isolation.
- SQL Server có các cơ chế khóa và tùy chọn snapshot/read committed snapshot theo cấu hình.
- SQLite có mô hình giao dịch và điều phối người ghi, không tương đương trực tiếp với mọi tên mức cô lập của DBMS phía server.

**Khi di chuyển ứng dụng, test đồng thời quan trọng hơn kiểm tra câu `SET TRANSACTION ISOLATION LEVEL ...` có chạy được**.

### 15.2. Khóa hàng không dùng cùng một cú pháp

Ở PostgreSQL và MySQL InnoDB, một mẫu quen thuộc là:

```sql
-- PostgreSQL / MySQL InnoDB: khóa hàng phù hợp theo DBMS.
SELECT available
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;
```

SQL Server không dùng nguyên cùng cú pháp `FOR UPDATE` cho truy vấn thông thường; nó có các gợi ý khóa như `UPDLOCK` theo ngữ cảnh, nhưng cách phối hợp với mức cô lập và bộ tối ưu khác nhau.

SQLite cũng có mô hình khóa ghi riêng, với các lựa chọn như `BEGIN IMMEDIATE`; không thay bằng một từ khóa `FOR UPDATE` mà mong cùng hành vi.

### 15.3. Cách diễn đạt theo điều kiện nghiệp vụ có thể dễ chuyển đổi hơn

Với tồn kho, thay vì chỉ `SELECT` rồi tin giá trị vẫn còn đúng ở lúc ghi, hãy dùng cập nhật có điều kiện:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

Ứng dụng cần:

- Xác thực `:quantity > 0`.
- Kiểm tra **số hàng thực sự được cập nhật** (1 là thành công, 0 là không đủ kho hoặc không có sản phẩm).
- Thực hiện cùng một giao dịch với việc tạo đơn, theo cơ chế DBMS.
- Xử lý xung đột, deadlock, timeout và retry.

Câu SQL gần như giống nhau trên nhiều DBMS, nhưng **ngữ nghĩa giao dịch và cơ chế khóa** vẫn cần kiểm thử. Nếu có nhiều dòng sản phẩm trong cùng đơn, mọi thao tác trừ kho phải cùng thành công hoặc cùng rollback.

## 16. Khác biệt 11: kiểu tham số và API truy cập dữ liệu

Trong tài liệu SQL, người ta thường viết `:customer_id` hoặc `:from_date` để chỉ **tham số**. Đây là **ký hiệu minh họa**, không phải một cú pháp nguyên văn mà mọi console SQL đều chấp nhận.

| Ngữ cảnh | Hình thức thường gặp | Ghi chú |
|---|---|---|
| PostgreSQL phía server với lệnh chuẩn bị | `$1`, `$2` trong những API/cú pháp thích hợp. | Driver ORM có thể hỗ trợ cách viết khác ở phía ứng dụng. |
| MySQL prepared statements/driver | Dấu `?` hoặc binding riêng của thư viện. | Không ghép dữ liệu người dùng thành SQL bằng chuỗi. |
| SQLite prepared statements | `?`, `?1` hoặc dạng named parameter theo API. | Quy tắc binding phụ thuộc thư viện sử dụng. |
| SQL Server | `@customer_id` trong T-SQL và tham số driver. | Cách khai báo/chuyển kiểu phụ thuộc API. |

**Không xây SQL bằng nối chuỗi từ dữ liệu người dùng**:

```text
SQL không an toàn:
  "SELECT * FROM customers WHERE customer_code = '" + input + "'"
```

Thay vào đó, dùng prepared statement với **tham số ràng buộc đúng kiểu**. Điều này vừa chống SQL injection trên các giá trị đầu vào, vừa giúp tránh nhiều lỗi nháy đơn, encoding và chuyển kiểu.

**Giới hạn:** tham số thường thay thế được **giá trị**, không tự thay thế an toàn tên bảng, tên cột hoặc từ khóa `ORDER BY`. Nếu ứng dụng cho phép chọn cột sắp xếp, cần ánh xạ qua **danh sách tên cột được phép**, không chèn nguyên văn đầu vào vào SQL.

Vì vậy, độ di động thường cần tách:

```mermaid
flowchart TD
    A["Quy tắc nghiệp vụ và mô hình quan hệ"] --> B["Repository / Query API"]
    B --> C["Adapter PostgreSQL"]
    B --> D["Adapter MySQL"]
    B --> E["Adapter SQL Server / SQLite"]
    C --> F[("PostgreSQL")]
    D --> G[("MySQL")]
    E --> H[("DBMS tương ứng")]
    I["Bộ kiểm thử hành vi dùng chung"] --> B
```

Ý tưởng là **cùng hợp đồng nghiệp vụ, nhiều cách biểu diễn kỹ thuật**. Không nhất thiết phải tạo adapter hoàn toàn riêng cho mọi câu SQL; chỉ những điểm có khác biệt thực sự mới cần được cô lập.

## 17. Phần mở rộng mạnh nhưng kém di động

### 17.1. JSON, mảng, văn bản và dữ liệu địa lý

Các DBMS hiện đại thường có những khả năng vượt SQL bảng truyền thống:

- PostgreSQL: `JSONB`, mảng, những kiểu và toán tử đặc thù, chỉ mục GIN/GiST cho các tình huống phù hợp.
- MySQL: kiểu `JSON` và các hàm truy vấn JSON riêng, cơ chế chỉ mục phù hợp theo phiên bản.
- SQL Server: các hàm JSON và kiểu dữ liệu/tính năng liên quan theo phiên bản.
- SQLite: các hàm JSON ở các bản hỗ trợ và những đặc trưng lưu trữ riêng.
- Oracle: các tính năng JSON, phân tích và kiểu dữ liệu riêng theo phiên bản.

Không thể chỉ đổi tên `JSONB` thành `JSON` rồi suy ra **cùng phép so sánh, toán tử, khả năng lập chỉ mục và bảo đảm dữ liệu**.

### 17.2. Index không phải một phần “hoàn toàn đồng nhất” của mọi SQL

Dù `CREATE INDEX` được nhiều DBMS hỗ trợ, **loại chỉ mục và tùy chọn** rất khác nhau: B-tree, hash, full-text, functional/expression index, partial/filtered index, covering index, clustered index, chỉ mục không gian...

Ví dụ, trong PostgreSQL:

```sql
CREATE INDEX idx_orders_paid_recent
ON orders (created_on DESC, order_id DESC)
WHERE order_status = 'PAID';
```

Đây là **partial index**. SQL Server có khái niệm **filtered index** với cú pháp khác; MySQL và SQLite có tập khả năng riêng. Đừng đưa một chỉ mục đặc thù vào script chung rồi mặc định tất cả DBMS đều hỗ trợ.

**Cách cân bằng:** lược đồ logic và hợp đồng truy vấn được giữ nhất quán ở mức nghiệp vụ; **chiến lược chỉ mục có thể tùy DBMS và workload**. Kết quả mong đợi phải giống nhau, nhưng kế hoạch thực thi không cần giống nhau.

### 17.3. View, procedure, trigger và ngôn ngữ thủ tục

Một stored procedure trong PL/pgSQL, T-SQL hoặc PL/SQL không thể giả định chuyển được nguyên văn giữa PostgreSQL, SQL Server và Oracle. Trigger cũng có cú pháp, thời điểm kích hoạt và cách truy cập hàng cũ/mới khác nhau.

Nếu hệ thống dựa vào trigger để cập nhật tổng tiền, kiểm tra quy tắc đa hàng hoặc ghi audit, **chuyển DBMS là chuyển cả logic nghiệp vụ**, không chỉ bảng.

Không phải lúc nào cũng nên đưa toàn bộ logic ra ứng dụng. Đôi khi constraint, trigger hoặc stored procedure của DBMS là cách hiệu quả và an toàn nhất. Nhưng mức phụ thuộc đó phải được **ghi nhận như một quyết định kiến trúc**.

## 18. Trường hợp chuyển đổi: PostgreSQL sang MySQL

Giả sử một ứng dụng hiện dùng PostgreSQL và doanh nghiệp muốn triển khai trên MySQL InnoDB. Các bước kiểm tra nên bắt đầu từ **hợp đồng dữ liệu và workload**, không phải tìm mọi từ khóa để thay thế.

### 18.1. Ma trận chuyển đổi

| Thành phần PostgreSQL | Điều cần đối chiếu ở MySQL | Rủi ro nếu bỏ qua |
|---|---|---|
| `GENERATED ... AS IDENTITY` | `AUTO_INCREMENT` và cấp ID hiện có. | ID trùng/khác khi import, lỗi FK. |
| `BOOLEAN` | `BOOLEAN` là bí danh số nguyên nhỏ. | Giá trị ngoài 0/1 nếu không có constraint phù hợp. |
| `TIMESTAMPTZ` | `TIMESTAMP`/`DATETIME` và quy tắc timezone. | Sai thời điểm, sai báo cáo theo ngày. |
| `ON CONFLICT ...` | `ON DUPLICATE KEY UPDATE` với tập xung đột có thể khác. | Cập nhật nhầm hàng khi nhiều unique key. |
| `RETURNING` | Driver và cơ chế ID theo kết nối. | Không lấy đúng khóa vừa tạo. |
| `CREATE INDEX ... WHERE ...` | Khả năng/thiết kế index thay thế phù hợp. | DDL lỗi hoặc truy vấn chậm. |
| `DEFERRABLE` trên một số constraint | InnoDB không có FK deferred tương đương. | Quy trình chèn con trước cha bị lỗi. |
| DDL trong transaction | Nhiều DDL MySQL implicit commit. | Không rollback migration như dự tính. |
| Collation mặc định | Charset `utf8mb4` và collation được chọn. | UNIQUE hoặc ORDER BY đổi nghĩa. |
| `CHECK` | Xác nhận MySQL phiên bản hỗ trợ thực thi (như 8.0.16+), không chỉ parser nhận. | Dữ liệu sai được phép ghi ở phiên bản cũ. |

### 18.2. Chiến lược chuyển một cách có kiểm soát

1. **Đóng băng đặc tả nghiệp vụ:** khóa nào phải duy nhất, có phân biệt hoa/thường không, số tiền và thời điểm được hiểu thế nào.
2. **Trích lược đồ và các tính năng đặc thù đang dùng:** identity, trigger, procedure, view, index, JSON, transaction và phân quyền.
3. **Thiết kế lược đồ MySQL có ngữ nghĩa tương đương:** không chỉ đổi kiểu dữ liệu theo tên giống nhau.
4. **Chuyển dữ liệu mẫu có chủ đích:** chữ tiếng Việt, `NULL`, ngày giờ, số tiền cận biên, trùng mã tiềm ẩn, khóa ngoại.
5. **Chạy bộ test đọc/ghi:** kết quả `SELECT`, `JOIN`, số tổng, lỗi constraint, thao tác concurrent, UPSERT và retry.
6. **Đo hiệu năng:** kế hoạch truy vấn, dung lượng index, thời gian giao dịch và tải cao điểm.
7. **Kiểm tra migration và rollback:** cách tạo/chỉnh bảng, khóa, implicit commit, phương án restore.
8. **Đối soát sau khi triển khai:** số hàng, giá trị khóa, tổng tiền, dữ liệu mồ côi, tỷ lệ lỗi API và chênh lệch báo cáo.

Không nên đưa ra tuyên bố “hệ thống hỗ trợ hai DBMS” khi chỉ mới thực thi thành công `CREATE TABLE` và một câu `SELECT`.

## 19. Chiến lược thiết kế SQL dễ di chuyển

### 19.1. Đừng biến “khả năng di động” thành mục tiêu duy nhất

Có những lựa chọn hợp lý:

| Chiến lược | Cách làm | Khi nào phù hợp |
|---|---|---|
| **Lõi SQL chung** | Ưu tiên cấu trúc phổ biến, ít extension. | Ứng dụng nhỏ, nhiều DBMS mục tiêu, truy vấn đơn giản. |
| **Adapter theo DBMS** | Cô lập pagination, UPSERT, DDL, JSON, khóa, returning. | Cần hỗ trợ nhiều hệ thật sự. |
| **ORM/query builder** | Sinh SQL theo dialect; vẫn cần kiểm tra SQL đầu ra. | Nhiều thao tác CRUD, đội muốn giảm mã SQL lặp. |
| **Chọn một DBMS làm chuẩn** | Dùng sâu tính năng DBMS đã chọn, ghi rõ chi phí đổi hệ. | Hệ lớn cần tối ưu và độ đúng chuyên biệt. |
| **Kết hợp** | Lõi nghiệp vụ chung, dùng tính năng đặc thù khi có giá trị đo được. | Phần lớn ứng dụng thực tế có nhiều nhu cầu. |

ORM giúp với cú pháp thông thường nhưng **không xóa hết khác biệt** về collation, `NULL` trong UNIQUE, transaction, kiểu tiền, DDL, hiệu năng hay hành vi driver. Nếu ORM hỗ trợ nhiều dialect, vẫn phải chạy kiểm thử trên **từng DBMS thực tế**.

### 19.2. Phân chia “được phép phụ thuộc” theo loại mã

Một cách tổ chức:

```text
domain/
  Quy tắc khách hàng, đơn hàng, tồn kho

repository-interface/
  createOrder(), findOrders(), reserveStock()

database-adapters/
  postgres/
    Queries và migration PostgreSQL
  mysql/
    Queries và migration MySQL

tests/
  Bộ test cùng hợp đồng cho mọi adapter
```

Sơ đồ thư mục chỉ mang tính minh họa, không phải yêu cầu dùng một kiến trúc duy nhất. Điểm quan trọng là **phần nghiệp vụ không phải tự trộn nhiều nhánh điều kiện DBMS trong mọi câu truy vấn**.

### 19.3. Tạo “sổ đăng ký khác biệt” thay vì cố che chúng đi

Ví dụ:

| Khác biệt | Quyết định kiến trúc | Test cần có |
|---|---|---|
| Phân trang | Adapter dùng `LIMIT` hoặc `OFFSET ... FETCH`. | 0, 1, nhiều hàng; cùng thời điểm tạo; trang sâu. |
| Sinh ID | DBMS sinh, API repository trả ID đã cấp. | Nhiều yêu cầu đồng thời, retry, import ID cũ. |
| Chuỗi | Quy tắc mã ASCII/Unicode, normalization và collation đã chốt. | Chữ hoa/thường, dấu tiếng Việt, khoảng trắng, `NULL`. |
| Ngày giờ | Giao thức truyền thời điểm và timezone rõ. | Qua ngày, múi giờ, DST khi áp dụng. |
| Tiền | Kiểu/lớp số chính xác và scale theo đơn vị tiền. | Làm tròn, cực trị, nhân số lượng. |
| UPSERT | Chọn khóa xung đột và chính sách update rõ. | Hai yêu cầu trùng đồng thời, nhiều unique key. |
| FK/DDL | Migration riêng, xác thực dữ liệu và rollback. | Vi phạm FK, nhập lô, lỗi giữa migration. |
| Tồn kho | Cập nhật có điều kiện trong giao dịch. | Hai người mua đơn vị cuối, deadlock, timeout. |

**Càng có ít sự khác biệt không được ghi nhận, khả năng di chuyển càng đáng tin cậy.**

## 20. Bộ kiểm thử tương thích tối thiểu

Một bài kiểm tra nghiêm túc không chỉ xác nhận truy vấn trả về hàng mà phải xác nhận cả **những giá trị bị từ chối**, thứ tự, ngoại lệ và tính nhất quán.

### 20.1. Test cú pháp và dữ liệu

- Tạo schema từ đầu trên mỗi DBMS, không sửa thủ công để bỏ qua lỗi.
- Chèn các giá trị `NULL`, chuỗi rỗng, Unicode tiếng Việt, giá trị số tiền có phần lẻ và ngày hợp lệ.
- Truy vấn `LEFT JOIN` với khách chưa có đơn.
- Kiểm tra `GROUP BY` không phụ thuộc cột không được nhóm.
- Phân trang với nhiều hàng có cùng giá trị sắp xếp.
- So sánh `COUNT(*)` và `COUNT(column)`.

### 20.2. Test ràng buộc toàn vẹn

- Trùng khóa chính và khóa nghiệp vụ.
- Giá trị FK trỏ tới hàng chưa tồn tại.
- `quantity = 0` hoặc số âm; `quantity = NULL`.
- Trùng mã chỉ khác hoa/thường, dấu hoặc biểu diễn Unicode.
- Giá trị ngày/giờ và số vượt phạm vi kiểu.
- Nhập liệu từ bản sao/batch với constraint đang bật đúng cách.

Một test âm tính được coi là đạt khi **DBMS từ chối đúng tình huống theo hợp đồng**, không phải chỉ khi câu lệnh bất kỳ phát ra lỗi.

### 20.3. Test giao dịch và đồng thời

```mermaid
sequenceDiagram
    participant A as Giao dịch A
    participant DB as DBMS
    participant B as Giao dịch B
    A->>DB: UPDATE inventory nếu available >= 1
    DB-->>A: 1 hàng được cập nhật
    B->>DB: UPDATE cùng product_id nếu available >= 1
    Note over DB: Khóa/chờ hoặc xử lý xung đột theo DBMS
    A->>DB: COMMIT
    DB-->>A: Xác nhận
    DB-->>B: 0 hàng hoặc lỗi xung đột theo cơ chế phù hợp
```

Đây là một **kịch bản kiểm thử**, không phải dự đoán chính xác lịch trình khóa của mọi DBMS. Test cần xác minh **không có hai đơn được xác nhận cùng giữ đơn vị hàng cuối**, đồng thời ứng dụng biết xử lý kết quả 0 hàng, lỗi đồng thời và retry.

Các test khác:

- UPSERT đồng thời cùng mã.
- Giao dịch lỗi sau khi đã thay một bảng và trước khi thay bảng còn lại.
- Lệnh DDL lỗi giữa kế hoạch migration.
- Giao dịch đã commit nhưng phản hồi mạng bị mất.
- Đọc sau ghi khi có bản sao dữ liệu trễ.

### 20.4. Test hiệu năng và vận hành

Ngoài kết quả đúng:

- Dùng bộ dữ liệu có độ lớn và phân bố đại diện.
- Đo số query, độ trễ p50/p95/p99, CPU/I/O và khóa chờ.
- Xem kế hoạch thực thi qua công cụ DBMS tương ứng, ví dụ `EXPLAIN` hoặc execution plan.
- Đo độ trễ khi tạo/chỉnh chỉ mục, backup, restore và sao chép.
- Đánh giá hiệu năng sau khi thay collation hoặc kiểu dữ liệu.

Tính di động thực tế bao gồm khả năng **duy trì chất lượng dịch vụ**, không chỉ chạy được SQL.

## 21. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “SQL có chuẩn nên mọi câu SQL chạy như nhau.” | Chuẩn có nhiều tính năng, DBMS triển khai và mở rộng khác nhau. |
| “Truy vấn chạy được trên hai DBMS thì kết quả chắc chắn tương đương.” | Có thể khác về kiểu, collation, NULL, ngày giờ và mức cô lập. |
| “Dùng ORM thì không cần quan tâm phương ngữ.” | ORM hỗ trợ dịch cú pháp, không loại bỏ mọi khác biệt dữ liệu/giao dịch. |
| “Dùng SQL tiêu chuẩn thì không bao giờ phải đổi code.” | Một tính năng chuẩn có thể không được DBMS đích hỗ trợ hoặc hoạt động khác do cấu hình. |
| “`TIMESTAMP` là ngày giờ ở mọi hệ.” | Trong SQL Server, `TIMESTAMP`/`ROWVERSION` không phải kiểu thời gian. |
| “`BOOLEAN` luôn chỉ lưu TRUE/FALSE.” | Một số hệ dùng kiểu số hoặc type affinity, cần ràng buộc thêm. |
| “`LIMIT` là câu phân trang dùng chung.” | SQL Server dùng `TOP` hoặc `OFFSET ... FETCH`. |
| “`UPSERT` luôn cập nhật theo cùng một khóa duy nhất.” | Cách chọn xung đột khác nhau, nhất là khi có nhiều UNIQUE. |
| “`UNIQUE` đảm bảo trùng chuỗi giống nhau ở mọi DBMS.” | Collation và quy tắc `NULL` có thể khác. |
| “SQLite có khai báo FK là tự được thực thi ở mọi kết nối.” | Phải xác minh cấu hình thực thi FK theo từng kết nối. |
| “`ROLLBACK` sẽ hoàn tác mọi DDL trên MySQL.” | Nhiều DDL có implicit commit. |
| “Chỉ cần chuyển `CREATE TABLE` là di chuyển được toàn bộ hệ thống.” | Cần chuyển cả dữ liệu, logic SQL, giao dịch, index, migration và vận hành. |
| “Càng ít dùng tính năng DBMS riêng càng tốt.” | Có tính năng riêng giúp tăng độ đúng/hiệu năng; cần quản lý phụ thuộc có chủ đích. |

## 22. Bài tập tình huống

**Tình huống 1 — Trang đơn hàng:** Ứng dụng dùng `LIMIT 20 OFFSET 40` trong PostgreSQL. Khi chuyển sang SQL Server, cần xem xét những gì?

**Gợi ý:** đổi cú pháp sang `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` hoặc dùng `TOP` trong tình huống phù hợp; phải có thứ tự xác định và thử lại phân trang khi có dữ liệu mới.

**Tình huống 2 — Kiểu thời gian:** Một migration tạo cột `updated_at TIMESTAMP` trên PostgreSQL. Nhóm muốn chạy nguyên lệnh trên SQL Server. Có an toàn không?

**Gợi ý:** không. `TIMESTAMP` của SQL Server là `ROWVERSION`, không lưu thời điểm. Cần chọn `DATETIME2` hoặc `DATETIMEOFFSET` theo quy tắc thời gian và test round-trip.

**Tình huống 3 — Chuỗi trùng:** Trên database cũ, `'KH-An'` và `'KH-an'` có thể cùng tồn tại. Trên database mới, việc import vào cột `UNIQUE` thất bại. Có thể do đâu?

**Gợi ý:** collation hoặc chính sách case-sensitivity khác. Cần chốt quy tắc mã, phát hiện xung đột trước migration và không xóa/gộp dữ liệu tùy tiện.

**Tình huống 4 — BOOLEAN:** Một ứng dụng dùng MySQL có cột `BOOLEAN` nhưng giá trị `2` lọt vào. Khi chuyển PostgreSQL, nên xử lý thế nào?

**Gợi ý:** chuẩn hóa dữ liệu, xác định quy tắc đúng/sai và thêm ràng buộc. MySQL `BOOLEAN` thường là bí danh `TINYINT(1)`, không tự mặc định mọi giá trị ngoài 0/1 bị chặn.

**Tình huống 5 — UPSERT nhiều khóa duy nhất:** Bảng sản phẩm có `UNIQUE(sku)` và `UNIQUE(barcode)`. Ứng dụng dựa vào `ON CONFLICT (sku)`. Có thể chuyển thẳng sang MySQL `ON DUPLICATE KEY UPDATE` không?

**Gợi ý:** không nên. MySQL có thể kích hoạt xử lý do bất kỳ khóa duy nhất thích hợp nào bị xung đột; phải xác định chính xác hàng nào được phép cập nhật và kiểm thử tình huống barcode trùng nhưng SKU khác.

**Tình huống 6 — Lấy ID vừa chèn:** Sau khi thêm đơn mới, một lập trình viên viết `SELECT MAX(order_id)` để lấy ID. Tại sao nguy hiểm?

**Gợi ý:** giao dịch khác có thể chèn hàng đồng thời. Dùng `RETURNING`, `OUTPUT` hoặc cơ chế ID theo driver/kết nối đúng DBMS.

**Tình huống 7 — CHECK:** Bảng có `CHECK(quantity > 0)`, nhưng `quantity = NULL` không bị chặn. Đây là lỗi engine hay lỗi mô hình?

**Gợi ý:** theo ngữ nghĩa `CHECK` thông dụng, `UNKNOWN` không bị coi là vi phạm. Nếu số lượng bắt buộc thì cần `NOT NULL`, đồng thời kiểm tra DBMS có thực thi `CHECK` không.

**Tình huống 8 — SQLite và FK:** Ứng dụng chạy thành công câu `CREATE TABLE` có FK trên SQLite nhưng vẫn chèn được bản ghi con trỏ tới cha không tồn tại. Phải kiểm tra gì?

**Gợi ý:** trạng thái `PRAGMA foreign_keys` ở kết nối đó, phiên bản/build, thời điểm bật trước giao dịch, định nghĩa FK và dữ liệu cha.

**Tình huống 9 — Phân nhóm:** Truy vấn `SELECT customer_id, display_name, COUNT(*) GROUP BY customer_id` chạy ở một môi trường nhưng lỗi ở môi trường khác. Nên sửa thế nào để ít phụ thuộc hơn?

**Gợi ý:** liệt kê các cột không tổng hợp cần thiết trong `GROUP BY` hoặc thiết kế lại truy vấn; không dựa vào việc engine chọn giá trị tùy ý.

**Tình huống 10 — DDL rollback:** Nhóm triển khai MySQL chạy `BEGIN; ALTER TABLE ...; ROLLBACK;` rồi cho rằng thay đổi sẽ mất. Có hợp lý không?

**Gợi ý:** không. Nhiều DDL MySQL có implicit commit; phải thử quy trình rollback/migration đảo và backup theo DBMS, không suy từ lệnh `BEGIN`.

**Tình huống 11 — Tiền và SQLite:** Cơ sở dữ liệu PostgreSQL dùng `NUMERIC(12,2)` để lưu giá. Khi chuyển sang SQLite, có được đảm bảo cùng cách thực thi precision/scale và làm tròn không?

**Gợi ý:** không. SQLite có type affinity linh hoạt; cần xác định cách lưu tiền, giới hạn, thư viện tính toán và test đối soát số lẻ/cực trị.

**Tình huống 12 — Cùng tên SERIALIZABLE:** Ứng dụng đặt isolation level cùng tên ở hai DBMS. Có thể bỏ toàn bộ test đồng thời không?

**Gợi ý:** không. Triển khai mức cô lập, xử lý xung đột, khóa và retry có thể khác. Phải thử tính đúng nghiệp vụ dưới tải cạnh tranh.

**Tình huống 13 — Chuyển JOIN sang báo cáo:** Một báo cáo JOIN `orders` với `order_items` và `payments`, sau chuyển DBMS thì tổng tiền tăng gấp đôi. Đó chắc chắn là lỗi phương ngữ?

**Gợi ý:** chưa chắc. Truy vấn có thể nhân số hàng theo bội số quan hệ và cộng sai từ trước. Xác định một hàng đại diện cho gì, tổng hợp ở đúng cấp và đối soát dữ liệu nguồn trước khi kết luận.

**Tình huống 14 — Một chức năng đặc thù cần thiết:** PostgreSQL có partial index phục vụ truy vấn cực kỳ quan trọng. Có nên bỏ tính năng chỉ vì một DBMS khác không có cú pháp giống hệt?

**Gợi ý:** không mặc định. Có thể thiết kế index riêng cho từng DBMS trong adapter/migration; giữ hợp đồng kết quả giống nhau và đo hiệu năng.

**Tình huống 15 — Nhiều cơ sở dữ liệu trong sản phẩm:** Nhóm dùng một ORM hỗ trợ PostgreSQL, MySQL và SQL Server. Có thể tuyên bố sản phẩm “đa DBMS” trước khi chạy test không?

**Gợi ý:** không. Cần test hành vi với dữ liệu mẫu, ràng buộc, collation, kiểu tiền/ngày giờ, transaction, migration và hiệu năng trên những phiên bản DBMS chính thức được hỗ trợ.

## 23. Checklist trước khi công bố khả năng hỗ trợ nhiều DBMS

1. **Chốt danh sách hỗ trợ:** nêu đúng DBMS, phiên bản tối thiểu, engine và cấu hình liên quan.
2. **Định nghĩa dữ liệu:** khóa, `NULL`, kiểu tiền, ngày giờ, Unicode/collation, phạm vi mã nghiệp vụ.
3. **Phân loại SQL:** câu nào thuộc lõi chung, câu nào cần adapter theo phương ngữ.
4. **Kiểm tra DDL:** tạo schema từ đầu, migration từ schema cũ, rollback/khôi phục.
5. **Kiểm tra ràng buộc:** PK/FK/UNIQUE/CHECK/NOT NULL và thời điểm áp dụng, kể cả ca dữ liệu sai.
6. **Kiểm tra truy vấn:** JOIN, GROUP BY, ORDER BY, LIMIT/OFFSET, aggregate và kết quả `NULL`.
7. **Kiểm tra thao tác ghi:** ID tự sinh, UPSERT, RETURNING/OUTPUT, trigger/procedure nếu có.
8. **Kiểm tra giao dịch:** cạnh tranh ghi, deadlock, rollback, retry và timeout ở `COMMIT`.
9. **Kiểm tra dữ liệu ngoài:** file import/export, encoding, ngày giờ, kết nối/driver, phân quyền.
10. **Kiểm tra hiệu năng:** kế hoạch truy vấn và index tương ứng, tải thực tế và độ trễ cao điểm.
11. **Ghi nhận phần khác biệt:** trường hợp được chấp nhận khác nhau và cách ứng dụng diễn giải.
12. **Duy trì test liên tục:** mỗi thay đổi schema hoặc nâng cấp DBMS phải chạy lại bộ kiểm thử liên quan.

## Tổng kết

**Chuẩn SQL là ngôn ngữ chung, không phải lời cam kết mọi hệ quản trị giống nhau.** Các DBMS có nhiều tính năng trùng nhau như `SELECT`, `JOIN`, `GROUP BY`, khóa và ràng buộc; đồng thời khác nhau về `LIMIT`/`FETCH`, sinh khóa, UPSERT, kiểu dữ liệu, chuỗi, collation, DDL và giao dịch.

**Tính di động thực sự** có nghĩa là cùng quy tắc nghiệp vụ được giữ đúng khi thay DBMS: dữ liệu được hiểu giống nhau, dữ liệu sai bị chặn, truy vấn trả kết quả tương đương, giao dịch không làm mất toàn vẹn và hiệu năng được kiểm chứng. Chỉ chạy được câu SQL là chưa đủ.

Cách tiếp cận hiệu quả là **dùng một lõi SQL dễ hiểu**, **cô lập phụ thuộc phương ngữ có chủ đích**, **ghi rõ DBMS/phiên bản được hỗ trợ** và **kiểm thử xuyên hệ quản trị bằng dữ liệu thường, dữ liệu biên và thao tác đồng thời**. Khi một tính năng đặc thù mang lại lợi ích lớn, hãy sử dụng có kiểm soát thay vì né tránh tuyệt đối. Đó là nền tảng để thiết kế cơ sở dữ liệu vừa đúng nghiệp vụ vừa có khả năng phát triển bền vững.

