# Bảng thường, bảng tạm và phạm vi tồn tại của dữ liệu

Khi một hệ thống bán hàng lưu một đơn hàng, bản ghi đó cần tồn tại sau khi câu lệnh SQL kết thúc, sau `COMMIT` và sau khi ứng dụng ngắt kết nối. Ngược lại, khi ứng dụng tạm tính tổng doanh thu để xuất báo cáo, nó có thể chỉ cần một bảng trung gian **trong một phiên làm việc** hoặc **trong một giao dịch**; giữ bảng trung gian ấy mãi sẽ tạo ra dữ liệu và công việc quản trị không cần thiết.

Đây là sự khác biệt quan trọng giữa **bảng thường (permanent table)** và **bảng tạm (temporary table)** trong hệ quản trị cơ sở dữ liệu quan hệ (**RDBMS**). Hiểu đúng “tạm” không chỉ là biết cú pháp `CREATE TEMP TABLE`, mà còn phải hiểu **đối tượng bảng tồn tại bao lâu**, **dữ liệu còn lại sau `COMMIT` hay không**, **phiên nào nhìn thấy dữ liệu**, và **điều gì xảy ra khi ứng dụng dùng connection pool**.

Bài thuộc chương **Đối tượng lược đồ** của module **DATABASE_FUNDAMENTALS**. Các ví dụ SQL thực hành sử dụng **PostgreSQL**; những hệ khác như SQL Server, MySQL, Oracle và SQLite có những quy tắc về bảng tạm khác nhau. Bài phân biệt rõ các hành vi của PostgreSQL với các khái niệm tổng quát để tránh áp dụng nhầm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bảng thường và bảng tạm về **định nghĩa bảng**, **dữ liệu**, **phạm vi truy cập** và **vòng đời**.
2. Phân biệt **phiên kết nối (session)** với **giao dịch (transaction)** và từng **câu lệnh (statement)**.
3. Dự đoán dữ liệu của bảng thường và bảng tạm có còn sau `COMMIT`, `ROLLBACK` và ngắt phiên hay không.
4. Thực hành ba chế độ PostgreSQL: `ON COMMIT PRESERVE ROWS`, `ON COMMIT DELETE ROWS` và `ON COMMIT DROP`.
5. Tạo bảng tạm từ `SELECT`; dùng bảng trung gian cho truy vấn nhiều bước, thêm chỉ mục hoặc ràng buộc khi cần.
6. Phân biệt bảng tạm với **CTE**, **bảng dẫn xuất**, **view**, **materialized view** và **UNLOGGED table**.
7. Nhận diện rủi ro về **connection pooling**, che khuất tên bảng, tài nguyên lưu trữ, quyền truy cập và tính nhất quán.
8. Chọn loại đối tượng thích hợp dựa trên yêu cầu lưu trữ và vận hành thay vì chỉ dựa vào cảm giác “nhanh hơn”.

## 2. Bảng là một đối tượng lược đồ

Trong SQL, câu lệnh `CREATE TABLE` tạo ra một **đối tượng bảng** với tên, các cột, kiểu dữ liệu và những ràng buộc. Bảng có thể có dữ liệu hoặc còn trống, nhưng **định nghĩa bảng** và **những hàng đang lưu** là hai khía cạnh khác nhau.

Ví dụ bảng thường:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);
```

Ở đây:

- **Định nghĩa (schema/metadata):** bảng tên `customers` có `customer_id`, `full_name` và khóa chính.
- **Dữ liệu (rows):** các hàng được thêm bằng `INSERT`.
- **Quyền truy cập:** vai trò SQL nào được `SELECT`, `INSERT`, `UPDATE` hoặc `DELETE`.
- **Vòng đời:** bảng tồn tại qua các phiên và giao dịch, cho tới khi có hành động quản trị làm thay đổi/xóa nó.

**Lược đồ (schema)** cũng có thể là một **không gian tên (namespace)** trong RDBMS, chẳng hạn `public` ở PostgreSQL. Đừng nhầm thuật ngữ “lược đồ” chỉ tập cột của một bảng với đối tượng namespace của cơ sở dữ liệu; từ này có thể được dùng ở cả hai nghĩa tùy ngữ cảnh.

## 3. Ba phạm vi thời gian: statement, transaction và session

Muốn hiểu bảng tạm, cần phân biệt các đơn vị sau.

| Đơn vị | Bắt đầu khi nào? | Kết thúc khi nào? | Minh họa |
|---|---|---|---|
| **Câu lệnh SQL (statement)** | Khi một câu SQL được thực thi | Khi câu SQL hoàn tất hoặc lỗi | Một `SELECT` hoặc `UPDATE` |
| **Giao dịch (transaction)** | `BEGIN` hoặc giao dịch tự động của hệ | `COMMIT` hoặc `ROLLBACK` | Chuyển trạng thái đơn và ghi log cùng nhau |
| **Phiên kết nối (session)** | Khi kết nối cơ sở dữ liệu được thiết lập | Khi phiên kết nối vật lý kết thúc | Một kết nối PostgreSQL từ ứng dụng |

Trong PostgreSQL, nếu ứng dụng bật **autocommit**, mỗi câu lệnh độc lập thường chạy trong giao dịch riêng và được chốt khi câu lệnh thành công. Với giao dịch tường minh:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001;

INSERT INTO audit_log (event_type)
VALUES ('order-1001-paid');

COMMIT;
```

Hai câu lệnh `UPDATE` và `INSERT` thuộc **một giao dịch**. Ví dụ này chỉ minh họa phạm vi giao dịch; bảng `orders` và `audit_log` không được tạo ở đây.

Một **session** có thể chứa **nhiều transaction**. Kết thúc giao dịch **không có nghĩa** kết thúc session. Ngược lại, một kết nối vật lý khi bị đóng không còn phiên để giữ những đối tượng tạm gắn với phiên đó.

```mermaid
flowchart LR
    S["Phiên kết nối A"] --> T1["Giao dịch 1"]
    S --> T2["Giao dịch 2"]
    S --> T3["Giao dịch 3"]
    T1 --> C1["COMMIT"]
    T2 --> R2["ROLLBACK"]
    T3 --> C3["COMMIT"]
```

Bảng tạm có thể được quy định tồn tại qua **nhiều giao dịch trong một session** hoặc chỉ tới cuối **giao dịch hiện tại**, tùy cách tạo và RDBMS. Đây là lý do không thể dùng từ “tạm” để suy đoán chính xác thời điểm xóa.

## 4. Bảng thường (permanent table)

**Bảng thường** là bảng có định nghĩa và dữ liệu được quản lý như một phần lâu dài của cơ sở dữ liệu. Nó không tự mất đi khi phiên tạo bảng ngắt kết nối hoặc sau một `COMMIT`.

Ví dụ:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0)
);

INSERT INTO products (product_id, product_name, unit_price)
VALUES (501, 'Bàn phím', 350000);

COMMIT;
```

Trong môi trường bật autocommit, `INSERT` có thể đã được chốt ở cuối câu lệnh; `COMMIT` tường minh khi không có giao dịch đang mở có thể không cần thiết. Để thực hành rõ ràng, có thể đặt `INSERT` trong `BEGIN ... COMMIT`.

Sau khi **phiên hiện tại ngắt** và một phiên khác kết nối với cùng cơ sở dữ liệu, nếu người dùng có quyền thích hợp, hàng `(501, 'Bàn phím', 350000)` vẫn có thể được truy vấn. Cơ sở dữ liệu được thiết kế để duy trì dữ liệu đã chốt qua các phiên và, theo cơ chế khôi phục/durability của hệ quản trị, qua khởi động lại bình thường.

Không nên diễn đạt “bảng thường là bất biến”:

- Có thể `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` dữ liệu.
- Có thể `ALTER TABLE` cấu trúc hoặc `DROP TABLE` đối tượng nếu có quyền.
- Một thay đổi chưa `COMMIT` có thể bị `ROLLBACK`.
- Việc mất điện, hỏng ổ đĩa, cấu hình độ bền và chiến lược sao lưu vẫn liên quan tới an toàn dữ liệu.

**Tồn tại lâu dài** nghĩa là **không gắn vòng đời với một phiên kết nối**, chứ không có nghĩa không thể xóa.

## 5. Bảng tạm (temporary table) là gì?

**Bảng tạm** là bảng được RDBMS cung cấp để lưu dữ liệu trung gian với **phạm vi tồn tại và phạm vi truy cập giới hạn**, thường là **một session** hoặc **một transaction**.

Ví dụ trong PostgreSQL:

```sql
CREATE TEMP TABLE temp_product_ids (
    product_id BIGINT PRIMARY KEY
);

INSERT INTO temp_product_ids (product_id)
VALUES (501), (502);
```

Các hàng này dành cho công việc trung gian của **phiên hiện tại**. Một kết nối PostgreSQL khác không thể truy vấn trực tiếp bảng tạm của phiên này như một bảng chung. Khi phiên kết thúc, đối tượng bảng tạm mặc định sẽ được loại bỏ.

**Điểm quan trọng:**

- “Tạm” không nhất thiết có nghĩa “dữ liệu nằm trong RAM”.
- “Tạm” không đồng nghĩa “dữ liệu bị xóa ngay sau mỗi câu lệnh”.
- “Tạm” không đồng nghĩa “một biến tạm trong ứng dụng”.
- Bảng tạm vẫn có **tên, cột, kiểu dữ liệu, hàng, ràng buộc và có thể có chỉ mục**.
- Vòng đời chi tiết phụ thuộc RDBMS và cú pháp `ON COMMIT` hoặc cơ chế tương đương.

Trong PostgreSQL, hai phiên có thể cùng tạo bảng tạm tên `temp_product_ids` mà mỗi phiên có **một đối tượng riêng biệt**.

## 6. So sánh bảng thường và bảng tạm

| Tiêu chí | Bảng thường | Bảng tạm PostgreSQL |
|---|---|---|
| Cú pháp cơ bản | `CREATE TABLE` | `CREATE TEMP TABLE` hoặc `CREATE TEMPORARY TABLE` |
| Định nghĩa bảng | Duy trì cho tới khi bị thay đổi/xóa | Mặc định duy trì đến **cuối session**, trừ `ON COMMIT DROP` |
| Dữ liệu sau `COMMIT` | Hàng đã chốt còn tồn tại | **Tùy `ON COMMIT`**: giữ, xóa hàng hoặc xóa bảng |
| Dữ liệu sau khi session tạo kết thúc | Còn, nếu đã chốt và không bị xóa | Bảng và dữ liệu không còn |
| Phạm vi nhìn thấy | Những phiên có quyền phù hợp | Phạm vi riêng của session tạo bảng |
| Dùng giữa nhiều phiên | Có thể | Không dùng như bảng dùng chung giữa các phiên |
| Khóa/ràng buộc/chỉ mục | Hỗ trợ theo loại bảng và RDBMS | Hỗ trợ nhiều ràng buộc và chỉ mục; có khác biệt theo RDBMS |
| Vai trò điển hình | Giao dịch chính thức, danh mục, lịch sử | Kết quả trung gian, dữ liệu staging theo phiên, báo cáo nhiều bước |
| Sao lưu/khôi phục | Thuộc cơ chế lưu trữ lâu dài | Không kỳ vọng bảng tạm tồn tại sau khi phiên kết thúc |
| Connection pool | Thường không phụ thuộc session đã tạo | Cần quản lý chặt phiên vật lý và dọn tài nguyên |

Bảng so sánh mô tả **PostgreSQL** ở cột cuối. SQL Server, MySQL, Oracle và SQLite có thể khác về cách đặt tên, phạm vi hoặc hành vi khi giao dịch kết thúc.

## 7. PostgreSQL: ba chế độ ON COMMIT

Ở PostgreSQL, `ON COMMIT` điều khiển hành vi của **bảng tạm tại thời điểm giao dịch được chốt**.

| Chế độ | Hành vi khi `COMMIT` | Đối tượng bảng còn không? | Hàng đã chốt còn không? |
|---|---|---|---|
| `ON COMMIT PRESERVE ROWS` | Giữ dữ liệu | Có, đến hết phiên | **Có** |
| `ON COMMIT DELETE ROWS` | Xóa toàn bộ hàng của bảng tạm | Có, đến hết phiên | **Không** |
| `ON COMMIT DROP` | Xóa chính đối tượng bảng tạm | **Không** | Không |

**Mặc định PostgreSQL:** `ON COMMIT PRESERVE ROWS` nếu không chỉ định chế độ.

Ba ví dụ độc lập sau minh họa từng hành vi. Để thực hành thuận tiện, nên chạy các lệnh trong **cùng một phiên PostgreSQL** và dùng tên bảng tạm riêng cho từng thử nghiệm.

### 7.1. PRESERVE ROWS: giữ hàng qua nhiều giao dịch của cùng phiên

```sql
CREATE TEMP TABLE temp_preserved (
    value INTEGER NOT NULL
) ON COMMIT PRESERVE ROWS;

BEGIN;
INSERT INTO temp_preserved (value) VALUES (10), (20);
COMMIT;

-- Vẫn trong phiên kết nối đã tạo bảng.
SELECT * FROM temp_preserved ORDER BY value;
```

Kết quả:

| value |
|---:|
| 10 |
| 20 |

`COMMIT` kết thúc giao dịch nhưng **không kết thúc session**. Vì thế bảng `temp_preserved` vẫn tồn tại và chứa hai hàng đã chốt. Nếu thực hiện một giao dịch mới trong **cùng session**, vẫn có thể đọc hoặc sửa hai hàng.

Khi session vật lý kết thúc, bảng tạm này **không tồn tại để phiên sau tiếp tục đọc**.

### 7.2. DELETE ROWS: giữ bảng, xóa mọi hàng ở cuối giao dịch

```sql
CREATE TEMP TABLE temp_cleared (
    value INTEGER NOT NULL
) ON COMMIT DELETE ROWS;

BEGIN;
INSERT INTO temp_cleared (value) VALUES (30), (40);

-- Trong giao dịch: có hai hàng.
SELECT COUNT(*) AS count_before_commit FROM temp_cleared;

COMMIT;

-- Bảng vẫn tồn tại, nhưng đã rỗng.
SELECT COUNT(*) AS count_after_commit FROM temp_cleared;
```

Kết quả logic:

| Thời điểm | Số hàng |
|---|---:|
| Trước `COMMIT` | 2 |
| Sau `COMMIT` | 0 |

Chế độ này phù hợp khi muốn giữ **cấu trúc bảng tạm** để sử dụng trong nhiều giao dịch của cùng phiên, nhưng mỗi giao dịch bắt đầu với **dữ liệu trống** sau lần chốt trước.

**Lưu ý với autocommit:** Nếu tạo bảng bằng `ON COMMIT DELETE ROWS` rồi thực hiện từng câu `INSERT` riêng lẻ mà không có `BEGIN ... COMMIT` bao ngoài, mỗi `INSERT` thành công có thể được chốt ngay và hàng bị xóa trước khi câu `SELECT` kế tiếp chạy. Muốn quan sát dữ liệu trong quá trình xử lý, phải hiểu ranh giới giao dịch.

### 7.3. DROP: xóa đối tượng bảng ngay khi giao dịch chốt

```sql
BEGIN;

CREATE TEMP TABLE temp_dropped (
    value INTEGER NOT NULL
) ON COMMIT DROP;

INSERT INTO temp_dropped (value) VALUES (50);

-- Bảng đang tồn tại trong giao dịch.
SELECT * FROM temp_dropped;

COMMIT;

-- Từ đây temp_dropped đã bị xóa; truy vấn sau sẽ báo không có bảng.
-- SELECT * FROM temp_dropped;
```

Ở chế độ này, **định nghĩa và dữ liệu** đều bị loại bỏ tại `COMMIT`.

**Cảnh báo thực hành quan trọng:** Nếu dùng autocommit, tạo `ON COMMIT DROP` bằng một câu `CREATE TEMP TABLE` độc lập sẽ khiến bảng bị xóa **ngay cuối giao dịch của câu CREATE**. Vì vậy hãy bắt đầu bằng `BEGIN` và kết thúc bằng `COMMIT` sau khi hoàn tất công việc.

### 7.4. DROP không phải DELETE ROWS

Hai câu sau **khác nhau**:

```sql
CREATE TEMP TABLE temp_a (id INTEGER) ON COMMIT DELETE ROWS;
CREATE TEMP TABLE temp_b (id INTEGER) ON COMMIT DROP;
```

`temp_a` được giữ về mặt định nghĩa (nhưng rỗng sau chốt), còn `temp_b` biến mất sau chốt. Nếu ứng dụng tiếp tục `INSERT` vào `temp_b` ở giao dịch sau mà không tạo lại, sẽ gặp lỗi **không tìm thấy bảng**.

### 7.5. Điều gì xảy ra với ROLLBACK?

`ROLLBACK` hủy các thay đổi trong giao dịch chưa chốt theo quy tắc giao dịch PostgreSQL. Ví dụ:

```sql
CREATE TEMP TABLE temp_rollback_demo (
    value INTEGER NOT NULL
) ON COMMIT PRESERVE ROWS;

INSERT INTO temp_rollback_demo (value) VALUES (100);

BEGIN;

INSERT INTO temp_rollback_demo (value) VALUES (200);

SELECT * FROM temp_rollback_demo ORDER BY value;
-- Trong giao dịch hiện có 100 và 200.

ROLLBACK;

SELECT * FROM temp_rollback_demo ORDER BY value;
-- Sau rollback chỉ còn 100.
```

Ở đây bảng đã được tạo và có hàng 100 **trước** khi bắt đầu giao dịch minh họa; hàng 200 được chèn trong giao dịch bị rollback nên không tồn tại sau đó.

Nếu tạo **chính đối tượng bảng tạm bên trong một giao dịch** rồi `ROLLBACK` giao dịch tạo bảng, PostgreSQL sẽ hoàn tác cả thao tác `CREATE TEMP TABLE` đó. Không nên đồng nhất `ROLLBACK` với `ON COMMIT DELETE ROWS` hoặc `ON COMMIT DROP`: các chế độ `ON COMMIT` được xác định theo hành vi **khi chốt giao dịch**, không thay thế cơ chế rollback.

## 8. Hình dung vòng đời bảng và hàng dữ liệu

Một cách tóm tắt:

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as PostgreSQL
    participant B as Session B
    A->>DB: CREATE TEMP TABLE t (ON COMMIT PRESERVE ROWS)
    A->>DB: BEGIN; INSERT INTO t; COMMIT;
    A->>DB: SELECT FROM t
    DB-->>A: Trả hàng đã chốt
    B->>DB: SELECT FROM t
    DB-->>B: Không có bảng t của Session A trong phạm vi B
    A->>DB: Kết thúc kết nối vật lý
    Note over DB: Bảng tạm t của A bị loại bỏ
```

Sơ đồ trên dùng chế độ mặc định PostgreSQL. Nếu chọn `ON COMMIT DELETE ROWS`, hàng bị xóa ở `COMMIT`; nếu chọn `ON COMMIT DROP`, cả bảng bị xóa ở `COMMIT`.

### Dữ liệu bền vững so với dữ liệu phiên

```text
BẢNG THƯỜNG
CREATE TABLE -> INSERT -> COMMIT -> session đóng -> session mới SELECT được

BẢNG TẠM (PRESERVE ROWS)
CREATE TEMP  -> INSERT -> COMMIT -> cùng session SELECT được
                                      -> session đóng -> bảng mất

BẢNG TẠM (DELETE ROWS)
CREATE TEMP  -> INSERT -> COMMIT -> bảng còn, hàng bị xóa

BẢNG TẠM (DROP)
BEGIN -> CREATE TEMP -> INSERT -> COMMIT -> bảng không còn
```

Đây là mô hình nhận thức cốt lõi của bài: **thời điểm tồn tại của một hàng không chỉ phụ thuộc loại dữ liệu mà còn phụ thuộc đối tượng lưu nó và ranh giới phiên/giao dịch**.

## 9. Thực hành: dữ liệu bán hàng thường và bảng tạm phục vụ báo cáo

Ở phần này, chúng ta tạo dữ liệu nguồn **bền vững** rồi dùng bảng tạm để xử lý kết quả trung gian. Các lệnh dùng PostgreSQL và giả định cơ sở dữ liệu thực hành **chưa có các bảng `customers`, `orders`, `order_items`**.

### 9.1. Tạo bảng thường

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Khóa chính và khóa ngoại bảo vệ tính duy nhất và tính hợp lệ của quan hệ. Bảng thường được sử dụng làm **nguồn dữ liệu có thẩm quyền** cho các đơn hàng, không phải chỉ là vùng lưu trung gian.

### 9.2. Chèn dữ liệu nguồn

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID'),
    (1002, 101, DATE '2026-12-02', 'NEW'),
    (1003, 102, DATE '2026-12-03', 'PAID');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price)
VALUES
    (1001, 1, 2, 125000),
    (1001, 2, 1,  80000),
    (1002, 1, 3,  20000),
    (1003, 1, 1, 250000);
```

Tổng theo dòng:

| Đơn | Trạng thái | Thành tiền tính từ dòng |
|---:|---|---:|
| 1001 | PAID | 330.000 |
| 1002 | NEW | 60.000 |
| 1003 | PAID | 250.000 |

Khách 101 (An) có một đơn đã thanh toán trị giá **330.000**; khách 102 (Bình) có một đơn đã thanh toán trị giá **250.000**; khách 103 (Chi) chưa có đơn.

### 9.3. Tạo bảng tạm từ kết quả SELECT

Giả sử một phiên làm báo cáo chỉ cần tính tổng **những đơn đã thanh toán**. Trong PostgreSQL có thể viết:

```sql
CREATE TEMP TABLE temp_paid_order_totals
ON COMMIT PRESERVE ROWS
AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(i.quantity * i.unit_price)::NUMERIC(14, 2)
        AS order_amount
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.order_id, o.customer_id;
```

Bảng tạm chứa kết quả đã tính:

| order_id | customer_id | order_amount |
|---:|---:|---:|
| 1001 | 101 | 330000.00 |
| 1003 | 102 | 250000.00 |

Bảng `temp_paid_order_totals` chỉ được nhìn thấy **trong session đang tạo nó**. Nó không tự làm thay đổi `orders` hoặc `order_items`.

Sau khi tạo, có thể tiếp tục dùng kết quả này cho các bước báo cáo khác trong cùng session, chẳng hạn tổng tiền theo khách:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(t.order_id) AS paid_order_count,
    COALESCE(SUM(t.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN temp_paid_order_totals AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | full_name | paid_order_count | paid_amount |
|---:|---|---:|---:|
| 101 | An | 1 | 330000.00 |
| 102 | Bình | 1 | 250000.00 |
| 103 | Chi | 0 | 0.00 |

### 9.4. Vì sao dùng TEMP TABLE thay vì truy vấn trực tiếp?

Nếu kết quả tổng hợp trung gian được dùng **nhiều lần trong cùng một phiên**, hoặc cần thêm chỉ mục rồi xử lý tiếp, bảng tạm có thể phù hợp. Nhưng nếu kết quả chỉ cần **một lần**, một truy vấn `WITH` hoặc subquery đơn giản có thể dễ quản lý hơn.

Bảng tạm tạo ra công việc bổ sung: tạo đối tượng, ghi dữ liệu, đôi khi lập chỉ mục và dọn dẹp. **Không nên mặc định bảng tạm nhanh hơn `JOIN` hay CTE**; lợi ích thực tế phụ thuộc lượng dữ liệu, số lần tái sử dụng và kế hoạch thực thi.

### 9.5. Bảng tạm tạo bằng AS SELECT không tự sao chép toàn bộ ràng buộc

`CREATE TEMP TABLE ... AS SELECT ...` tạo các cột từ kết quả truy vấn, nhưng **không nên giả định khóa chính, khóa ngoại, chỉ mục hoặc trigger của các bảng nguồn được sao chép** sang bảng tạm.

Nếu cần bảo đảm `order_id` chỉ xuất hiện một lần trong bảng tạm, có thể thêm ràng buộc phù hợp:

```sql
ALTER TABLE temp_paid_order_totals
ADD CONSTRAINT temp_paid_order_totals_pk
PRIMARY KEY (order_id);
```

Ràng buộc trên phù hợp với truy vấn đã nhóm theo mỗi `order_id` và dữ liệu mẫu. Nếu kết quả thực tế có hai hàng cùng `order_id`, thao tác thêm PK sẽ thất bại. Cần hiểu cấu trúc kết quả trước khi thêm ràng buộc, không thêm PK theo thói quen.

### 9.6. Thay đổi nguồn không tự động thay đổi dữ liệu tạm

Giả sử sau khi đã tạo `temp_paid_order_totals`, một phiên có quyền cập nhật `orders.status` của đơn 1002 thành `PAID`:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1002;
```

Bảng tạm `temp_paid_order_totals` **không tự chạy lại câu `SELECT` ban đầu**. Nó vẫn chứa tập dữ liệu đã chụp khi `CREATE TEMP TABLE AS` chạy; nếu cần số liệu mới, phải **làm lại/đồng bộ** bảng tạm theo quy tắc ứng dụng.

Để đưa ví dụ về trạng thái đầu, có thể sửa lại:

```sql
UPDATE orders
SET status = 'NEW'
WHERE order_id = 1002;
```

Không nên dùng bảng tạm có dữ liệu cũ làm cơ sở cho quyết định giao dịch đòi hỏi trạng thái hiện hành mà không có cơ chế xác minh lại.

## 10. Quản lý vòng đời của bảng tạm trong một phiên

### 10.1. Đọc, xóa hàng và xóa bảng khác nhau thế nào?

Ba thao tác sau không đồng nghĩa:

```sql
-- Chỉ đọc.
SELECT COUNT(*) FROM temp_paid_order_totals;

-- Xóa toàn bộ hàng nhưng vẫn giữ định nghĩa bảng.
TRUNCATE TABLE temp_paid_order_totals;

-- Xóa chính đối tượng bảng tạm.
DROP TABLE temp_paid_order_totals;
```

`TRUNCATE` làm bảng tạm trống nhưng không xóa đối tượng. `DROP TABLE` làm tên và cấu trúc bảng không còn tồn tại trong session.

**Chỉ chạy tuần tự nếu muốn thực sự xóa dữ liệu mẫu**. Nếu `DROP TABLE` đã chạy, mọi truy vấn sau tới bảng ấy phải tạo lại bảng hoặc dùng tên khác.

### 10.2. Cần dọn bảng tạm chủ động không?

Trong PostgreSQL, bảng tạm mặc định tự bị xóa khi session vật lý kết thúc. Tuy nhiên, nếu một kết nối còn tồn tại rất lâu, bảng tạm có thể tiếp tục chiếm chỗ và giữ tên trong session ấy. Vì thế, với các quy trình chạy nhiều lần trên cùng kết nối, nên cân nhắc:

- `DROP TABLE` khi không còn dùng.
- `TRUNCATE` và nạp lại nếu muốn tái sử dụng cấu trúc.
- `ON COMMIT DELETE ROWS` hoặc `ON COMMIT DROP` khi vòng đời mong muốn gắn với giao dịch.
- Đặt tên riêng có quy ước, tránh đụng độ và che khuất bảng quan trọng.

Trong một session đã có bảng tạm cùng tên, chạy lại `CREATE TEMP TABLE tên_đó` thường gây lỗi **relation already exists**. Dùng `CREATE TEMP TABLE IF NOT EXISTS` cũng không tự bảo đảm **cấu trúc và dữ liệu cũ đúng như yêu cầu chạy lần này**; đôi khi xóa/tạo lại rõ ràng hơn.

## 11. Phạm vi nhìn thấy: session này khác session kia

Với bảng thường, người dùng khác có thể đọc nếu có quyền và tùy mức cô lập giao dịch. Với bảng tạm PostgreSQL, **phiên kết nối tạo bảng là phạm vi sở hữu bảng tạm**.

### Minh họa hai phiên độc lập

**Session A:**

```sql
CREATE TEMP TABLE temp_session_note (
    note TEXT
);

INSERT INTO temp_session_note(note)
VALUES ('Chỉ dùng trong phiên A');

SELECT * FROM temp_session_note;
```

**Session B (một kết nối PostgreSQL khác):**

```sql
-- Nếu B chưa tự tạo bảng cùng tên, câu này không tìm thấy
-- bảng tạm của A.
SELECT * FROM temp_session_note;
```

Session B **không** thấy `temp_session_note` của Session A. Nhưng B hoàn toàn có thể tạo **một bảng tạm riêng cũng mang tên `temp_session_note`**, với dữ liệu riêng.

Vì vậy:

- Bảng tạm không phải nơi chia sẻ kết quả giữa nhiều ứng dụng hoặc nhiều máy chủ ứng dụng.
- Hai phiên có thể xử lý dữ liệu trung gian mà không ghi đè bảng tạm của nhau chỉ vì tên trùng nhau.
- Tính độc lập giữa session **không thay thế** việc kiểm soát quyền truy cập ở các bảng thường nguồn.

### Một phiên và một người dùng không phải cùng một khái niệm

Một tài khoản cơ sở dữ liệu có thể mở **nhiều session**. Mỗi session vẫn có phạm vi bảng tạm riêng. Ngược lại, một session do connection pool quản lý có thể lần lượt được sử dụng cho **nhiều yêu cầu ứng dụng**, ngay cả khi các yêu cầu ấy liên quan đến người dùng cuối khác nhau. Đây là vấn đề vận hành rất quan trọng ở phần 16.

## 12. PostgreSQL đặt bảng tạm ở đâu trong namespace?

PostgreSQL tạo các bảng tạm của phiên trong **temporary schema** riêng, thường được tham chiếu qua bí danh `pg_temp` trong session tương ứng. Nó không tạo `public.temp_name` dùng chung.

Một hệ quả cần nhớ là **xung đột tên**.

Giả sử database đã có bảng thường:

```sql
CREATE TABLE public.reports (
    report_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
);
```

Sau đó trong một session:

```sql
CREATE TEMP TABLE reports (
    report_id BIGINT,
    title TEXT
);

INSERT INTO reports VALUES (1, 'Bản nháp riêng phiên');
```

Khi viết `SELECT * FROM reports` không kèm tên schema, PostgreSQL có thể ưu tiên bảng tạm `reports` trong quá trình phân giải tên quan hệ. Điều đó gây nhầm lẫn nghiêm trọng nếu người viết SQL tưởng đang truy vấn `public.reports`.

Để chỉ rõ bảng thường, dùng:

```sql
SELECT * FROM public.reports;
```

Để chỉ rõ bảng tạm của session hiện tại:

```sql
SELECT * FROM pg_temp.reports;
```

**Khuyến nghị:** đặt tên bảng tạm khác tên bảng nghiệp vụ, ví dụ bắt đầu bằng `temp_` hoặc `tmp_`, và dùng tên schema rõ khi cần truy cập một bảng thường quan trọng.

Bảng tạm có thể che khuất tên bảng thường trong phiên nhưng **không xóa** bảng thường. Khi bảng tạm bị xóa và câu truy vấn không đủ schema, cách phân giải tên lại có thể trỏ tới bảng thường — một lý do khác để tránh lạm dụng tên trùng.

## 13. Ràng buộc, chỉ mục và kiểu dữ liệu trên bảng tạm

Bảng tạm vẫn là **một quan hệ có cấu trúc**, không phải một mảng tùy ý.

```sql
CREATE TEMP TABLE temp_validation (
    item_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
) ON COMMIT PRESERVE ROWS;

INSERT INTO temp_validation (item_id, quantity, amount)
VALUES (1, 2, 50000);

-- Chạy riêng để quan sát lỗi CHECK.
-- INSERT INTO temp_validation VALUES (2, -1, 10000);
```

Ở đây, `PRIMARY KEY`, `NOT NULL` và `CHECK` vẫn kiểm tra các hàng được thêm. Dù dữ liệu chỉ tồn tại theo session, **bản thân dữ liệu trung gian cũng có thể cần tính toàn vẹn** nếu nó tham gia nhiều bước biến đổi.

### 13.1. Chỉ mục có tồn tại trên bảng tạm không?

PostgreSQL cho phép tạo chỉ mục trên bảng tạm:

```sql
CREATE INDEX temp_validation_amount_idx
ON temp_validation (amount);
```

Chỉ mục này phục vụ thao tác với bảng `temp_validation` trong session hiện tại và bị loại bỏ khi bảng tạm bị xóa. Nhưng xây dựng chỉ mục tốn thời gian và dung lượng. Với bảng tạm nhỏ chỉ đọc một lần, chỉ mục có thể **không đáng chi phí**.

### 13.2. Thống kê truy vấn

PostgreSQL không tự động xử lý bảng tạm bằng **autovacuum** theo cách như bảng thường; vì vậy, với bảng tạm chứa dữ liệu lớn, sau khi nạp dữ liệu đáng kể có thể cần chủ động chạy:

```sql
ANALYZE temp_paid_order_totals;
```

để cung cấp thống kê phục vụ bộ tối ưu. Không chạy `ANALYZE` chỉ vì mọi bảng tạm “bắt buộc cần”; nó có chi phí và giá trị phụ thuộc kích thước bảng, phân bố dữ liệu và các truy vấn tiếp theo.

**Quan trọng:** cùng một bảng tạm có thể nhận dữ liệu khác nhau theo từng lần chạy. Thống kê cũ có thể không phản ánh dữ liệu mới nếu đã `TRUNCATE` và nạp lại; khi cần tối ưu, phải đánh giá sau khi thay đổi lớn.

### 13.3. Bảng tạm không nhất thiết nằm trong RAM

PostgreSQL có thể sử dụng bộ đệm, bộ nhớ và lưu trữ đĩa cho các hoạt động liên quan bảng tạm. Khái niệm `TEMP TABLE` mô tả **vòng đời và phạm vi đối tượng**, không cam kết toàn bộ hàng luôn ở bộ nhớ.

Ngoài ra, file tạm mà bộ tối ưu sử dụng để sắp xếp hay hash join dữ liệu lớn **không phải** là một bảng tạm do người dùng tạo với `CREATE TEMP TABLE`. Đây là hai loại tài nguyên khác nhau dù có chữ “temp”.

## 14. Bảng tạm so với các cấu trúc không lưu dữ liệu lâu dài khác

### 14.1. Bảng dẫn xuất (derived table)

Một truy vấn con trong `FROM` tạo ra một biểu diễn trung gian **trong phạm vi câu truy vấn**:

```sql
SELECT
    t.order_id,
    t.order_amount
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_amount
    FROM order_items
    GROUP BY order_id
) AS t
WHERE t.order_amount > 100000
ORDER BY t.order_id;
```

`t` là **bí danh bảng dẫn xuất**. Nó không phải bảng tạm tồn tại sau câu `SELECT`. Truy vấn kế tiếp không thể viết `SELECT * FROM t` vì `t` chỉ là tên trong câu SQL hiện tại.

### 14.2. Common Table Expression (CTE)

`WITH` tạo tên cho tập kết quả hoặc truy vấn trung gian được tham chiếu **trong một câu SQL**:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_amount
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, order_amount
FROM order_totals
WHERE order_amount >= 100000
ORDER BY order_id;
```

Sau câu lệnh, `order_totals` **không trở thành một đối tượng bảng để phiên dùng lại**. PostgreSQL có thể nội tuyến hoặc vật hóa CTE theo kế hoạch thực thi, nhưng điều đó **không làm CTE thành bảng tạm SQL có tên tồn tại qua nhiều câu lệnh**.

Nếu cần tái sử dụng kết quả qua nhiều câu SQL, cần xem xét bảng tạm, view hoặc phương án khác phù hợp.

### 14.3. VIEW thường

`VIEW` lưu **định nghĩa một truy vấn** như đối tượng lược đồ. Trong PostgreSQL, view thông thường **không lưu bản sao hàng kết quả như bảng vật lý**:

```sql
CREATE VIEW paid_orders AS
SELECT order_id, customer_id, ordered_on
FROM orders
WHERE status = 'PAID';
```

`paid_orders` có định nghĩa tồn tại qua các session cho tới khi bị thay đổi/xóa, nhưng hàng được trả về phản ánh phép truy vấn trên nguồn theo quy tắc nhất quán của thời điểm đọc. View khác với bảng tạm **lưu một bộ hàng trung gian**.

### 14.4. MATERIALIZED VIEW

`MATERIALIZED VIEW` trong PostgreSQL lưu **kết quả truy vấn ở dạng dữ liệu vật lý**, cho phép tái sử dụng và cần cơ chế làm mới thích hợp:

```sql
CREATE MATERIALIZED VIEW paid_order_counts AS
SELECT customer_id, COUNT(*) AS paid_order_count
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Khi nguồn thay đổi, materialized view PostgreSQL **không tự cập nhật theo từng `INSERT` hoặc `UPDATE`**. Cần chạy:

```sql
REFRESH MATERIALIZED VIEW paid_order_counts;
```

theo quy trình phù hợp. Định nghĩa và dữ liệu của materialized view có vòng đời lâu dài hơn bảng tạm session, trừ khi bị xóa hoặc thay đổi. Khác biệt chính ở đây là **khả năng tái sử dụng liên phiên và trách nhiệm refresh**.

### 14.5. UNLOGGED TABLE trong PostgreSQL

PostgreSQL có `UNLOGGED TABLE`:

```sql
CREATE UNLOGGED TABLE import_staging (
    batch_id BIGINT,
    raw_payload TEXT
);
```

Đây là loại bảng **không ghi WAL cho dữ liệu theo cách như bảng thường** nhằm giảm một số chi phí ghi, nhưng nó **không phải bảng tạm theo session**. Định nghĩa và dữ liệu bảng có thể được nhiều session truy cập theo quyền thích hợp.

**Giới hạn quan trọng:** dữ liệu của `UNLOGGED TABLE` không có cùng bảo đảm crash-safety như bảng thường; PostgreSQL có thể tự làm rỗng dữ liệu unlogged sau một lần khởi động lại do sự cố hoặc dừng không sạch. Nội dung bảng unlogged cũng không được sao chép tới standby theo cơ chế streaming replication thông thường. Không dùng bảng unlogged để lưu dữ liệu duy nhất không thể phục hồi.

**Không đồng nhất ba khái niệm:**
- `TEMP TABLE`: phạm vi và vòng đời theo session/transaction.
- `UNLOGGED TABLE`: thay đổi cách ghi log và bảo đảm khôi phục, không hạn chế theo session.
- `MATERIALIZED VIEW`: lưu kết quả truy vấn để tái sử dụng, phải làm mới theo quy tắc.

### 14.6. Bảng so sánh tổng hợp

| Cấu trúc | Có đối tượng có tên sau statement? | Có dữ liệu vật lý để tái dùng? | Phạm vi thông dụng |
|---|---|---|---|
| Bảng thường | Có | Có | Liên phiên, cho tới khi bị xóa |
| Bảng tạm PostgreSQL | Có, nếu session/`ON COMMIT` còn giữ | Có | Session hoặc transaction |
| Bảng dẫn xuất | Không | Không như một bảng có tên độc lập | Câu truy vấn hiện tại |
| CTE | Không như đối tượng lược đồ riêng | Có thể materialize nội bộ, không lưu thành bảng SQL độc lập | Câu truy vấn hiện tại |
| `VIEW` thường | Có, lưu định nghĩa | Thông thường không lưu hàng kết quả | Liên phiên |
| `MATERIALIZED VIEW` | Có | Có, cần refresh | Liên phiên |
| `UNLOGGED TABLE` | Có | Có, nhưng kém an toàn khi crash | Liên phiên, có nguy cơ mất dữ liệu sau crash |

## 15. Cập nhật đồng thời và tính nhất quán của dữ liệu tạm

### 15.1. Không nhìn thấy bảng tạm của session khác

Việc hai session không chia sẻ bảng tạm giúp tránh **tranh chấp trực tiếp trên cùng bảng tạm có tên riêng phiên**. Nhưng nếu cả hai session đọc hoặc cập nhật cùng bảng thường `orders`, chúng vẫn chịu các quy tắc:

- Mức cô lập giao dịch.
- Khóa và các xung đột ghi.
- Toàn vẹn tham chiếu, `UNIQUE`, `CHECK` và ràng buộc dữ liệu.
- Quy tắc khi truy vấn đọc dữ liệu đã chốt hoặc đang thay đổi.

Bảng tạm **không loại bỏ** nhu cầu quản lý giao dịch đúng cách trên dữ liệu nguồn.

### 15.2. Bảng tạm có thể chứa kết quả đã cũ

`temp_paid_order_totals` trong phần 9 lưu kết quả của câu truy vấn tại thời điểm được tạo. Nếu `orders` hoặc `order_items` thay đổi sau đó, bảng tạm không tự biết.

Ví dụ báo cáo dùng bảng tạm để xét một đơn có đủ tồn kho hay không. Nếu quyết định dựa trên số liệu cache tạm mà không kiểm tra lại dữ liệu kho theo giao dịch thích hợp, hệ thống vẫn có thể bán quá tồn. **Bảng tạm là phương tiện lưu trung gian, không tự bảo đảm tính mới hoặc tính nguyên tử của dữ liệu nghiệp vụ.**

### 15.3. Tạo bảng tạm trong giao dịch có giúp rollback được không?

Trong PostgreSQL, thao tác tạo và thay đổi bảng tạm tham gia cơ chế giao dịch của hệ quản trị. Ví dụ:

```sql
BEGIN;

CREATE TEMP TABLE temp_created_in_tx (
    value INTEGER
);

INSERT INTO temp_created_in_tx VALUES (1);

ROLLBACK;

-- Sau ROLLBACK, việc CREATE TEMP TABLE cũng bị hoàn tác.
-- SELECT * FROM temp_created_in_tx; -- sẽ lỗi nếu chưa có bảng cùng tên.
```

Điểm cần phân biệt:

- `ROLLBACK` hoàn tác các thay đổi **trong giao dịch hiện tại**.
- `ON COMMIT DELETE ROWS`/`DROP` điều khiển hành vi **khi COMMIT**.
- Kết thúc **session** loại bỏ bảng tạm gắn với session dù đã có nhiều giao dịch thành công.

## 16. Connection pool: lỗi dễ mắc khi dùng bảng tạm

Nhiều ứng dụng sử dụng **connection pool** để tái sử dụng các kết nối tới RDBMS. Khi một request ứng dụng “đóng kết nối” trong mã, nó có thể chỉ **trả kết nối vật lý về pool**, chứ không kết thúc session PostgreSQL thật sự.

Điều đó tạo ra hai rủi ro trái ngược:

### Rủi ro A: tưởng bảng tạm đã biến mất nhưng thực ra vẫn còn

Request thứ nhất tạo `temp_user_results` và chèn dữ liệu vào đó. Sau khi request hoàn tất, kết nối vật lý được trả về pool nhưng session **chưa kết thúc**. Request thứ hai có thể được cấp lại đúng kết nối đó.

Nếu bảng tạm dùng `ON COMMIT PRESERVE ROWS` và không được xóa, request thứ hai có thể gặp:

- Tên bảng tạm đã tồn tại.
- Dữ liệu trung gian còn sót từ request trước.
- Nguy cơ lộ thông tin giữa các request nếu ứng dụng dùng chung vai trò database và không dọn session cẩn thận.

Không được giả định “request kết thúc = session PostgreSQL kết thúc”.

### Rủi ro B: tưởng được dùng lại bảng tạm nhưng gặp session khác

Request đầu chạy trên kết nối A, tạo bảng tạm. Request sau lại lấy kết nối B từ pool. B **không có** bảng tạm của A, nên `SELECT ... FROM temp_user_results` sẽ báo lỗi không tìm thấy đối tượng.

Vì vậy, bảng tạm **không phải nơi lưu trạng thái phiên người dùng web giữa các HTTP request** trừ khi ứng dụng đã quản lý rõ ràng một kết nối DB vật lý cố định và vòng đời phù hợp; thông thường nên dùng mô hình lưu trạng thái khác.

### 16.1. Transaction pooling

Một số bộ ghép nối như **PgBouncer** có chế độ **transaction pooling**, trong đó các giao dịch liên tiếp của cùng kết nối logic có thể chạy trên **các kết nối PostgreSQL vật lý khác nhau**. Mô hình **giữ bảng tạm qua nhiều giao dịch** bằng `ON COMMIT PRESERVE ROWS` không phù hợp với giả định đó.

Một hướng an toàn hơn khi thật sự cần bảng tạm là giữ **toàn bộ công việc phụ thuộc bảng tạm trong một giao dịch rõ ràng** và dùng `ON COMMIT DROP`, đồng thời xác minh giới hạn và cấu hình của bộ pool. Tuy nhiên, không phải mọi cách dùng đối tượng phiên đều được hỗ trợ trong mọi chế độ pooling; cần xem tài liệu của bộ pool cụ thể.

### 16.2. Gợi ý thiết kế cho ứng dụng dùng pool

- Ưu tiên **CTE/subquery** nếu chỉ cần kết quả trung gian trong một câu lệnh.
- Nếu dùng bảng tạm, xác định rõ **vòng đời theo transaction hay session**.
- Khi dùng `ON COMMIT DROP`, phải tạo và sử dụng bảng trong **cùng một giao dịch tường minh**.
- Nếu dùng bảng tạm dài hơn một giao dịch, phải bảo đảm phiên vật lý được giữ cho toàn bộ công việc và được dọn sạch trước khi tái sử dụng.
- Không đặt dữ liệu nhạy cảm vào một bảng tạm session tồn tại vô hạn mà không có chính sách dọn và kiểm thử quyền truy cập.
- Đo hành vi thực tế ở tầng ứng dụng và pool, không chỉ chạy thử bằng một cửa sổ SQL đơn lẻ.

## 17. Khi nào nên dùng bảng thường, bảng tạm hoặc CTE?

### Dùng bảng thường khi

- Dữ liệu là **hồ sơ chính thức**, cần tồn tại qua nhiều session và sau khi ứng dụng khởi động lại.
- Các tiến trình/ứng dụng khác nhau phải **chia sẻ dữ liệu** có quyền truy cập thích hợp.
- Cần ràng buộc lâu dài, lịch sử, sao lưu, audit và cơ chế khôi phục.
- Dữ liệu phục vụ quyết định nghiệp vụ như đơn hàng, khách hàng, tồn kho và thanh toán.

### Dùng bảng tạm khi

- Có **nhiều bước biến đổi** trong một session/giao dịch.
- Một tập trung gian lớn được **tái sử dụng nhiều lần** trong cùng công việc.
- Cần tạm thêm chỉ mục hoặc kiểm tra cấu trúc dữ liệu trước khi xử lý tiếp.
- Muốn tránh để dữ liệu trung gian của các phiên **trộn lẫn** trong một bảng dùng chung.
- Có thể kiểm soát rõ vòng đời bảng, cách dọn dẹp và tính tương thích với connection pool.

### Dùng CTE hoặc bảng dẫn xuất khi

- Chỉ có **một câu truy vấn** cần kết quả trung gian.
- Muốn biểu đạt truy vấn thành các bước logic dễ đọc mà không tạo đối tượng bảng tồn tại sau statement.
- Không cần truy vấn lại kết quả trung gian qua nhiều câu lệnh độc lập.
- Có thể để bộ tối ưu của RDBMS quyết định cách tính toán, vật hóa hoặc nội tuyến.

### Dùng VIEW hay MATERIALIZED VIEW khi

- Cần **tái sử dụng một định nghĩa truy vấn** qua nhiều session: cân nhắc `VIEW`.
- Cần lưu kết quả truy vấn để đọc lặp lại và có chiến lược **refresh**: cân nhắc `MATERIALIZED VIEW`.
- Nhiều người dùng/dịch vụ cần truy vấn chung một nguồn dẫn xuất, không phải dữ liệu riêng session.

### Bảng quyết định nhanh

| Nhu cầu | Lựa chọn ban đầu hợp lý | Điểm phải xác minh |
|---|---|---|
| Lưu đơn hàng lâu dài | Bảng thường | PK, FK, giao dịch, backup |
| Biến đổi trung gian trong một `SELECT` | CTE hoặc subquery | Logic SQL, bộ tối ưu |
| Nhiều câu SQL trong cùng session dùng chung kết quả tạm | `TEMP TABLE` | Vòng đời session, dọn và tái nạp |
| Chỉ cần kết quả tới cuối một giao dịch | `TEMP TABLE ... ON COMMIT DROP` | `BEGIN ... COMMIT`, pooling |
| Giữ cấu trúc bảng qua nhiều giao dịch nhưng xóa dữ liệu mỗi lần | `ON COMMIT DELETE ROWS` | Tương thích autocommit/pool |
| Chia sẻ kết quả giữa nhiều phiên | Bảng thường hoặc vật thể dùng chung có vòng đời rõ | Phân quyền, TTL/xóa, mức nhất quán |
| Tập truy vấn được dùng nhiều nơi, luôn dựa trên dữ liệu nguồn | `VIEW` | Chi phí truy vấn khi đọc |
| Báo cáo đọc lặp lại, chấp nhận số liệu refresh theo đợt | `MATERIALIZED VIEW` | Độ trễ, lịch refresh, đối soát |

Không có quy tắc rằng **bảng tạm luôn nhanh hơn bảng thường** hoặc **CTE luôn tốt hơn bảng tạm**. Hãy chọn theo chức năng trước, rồi đo hiệu năng khi có nút thắt thực tế.

## 18. Hiệu năng, tài nguyên và quản trị

### 18.1. Chi phí tạo và xóa đối tượng

`CREATE TEMP TABLE` và `DROP TABLE` vẫn cần thao tác trên metadata hệ thống. Tạo rất nhiều bảng tạm trong vòng lặp truy vấn có thể làm tăng chi phí quản trị đối tượng, không chỉ chi phí dữ liệu.

Nếu một request cần xử lý vài hàng và thực hiện một câu `SELECT`, tạo bảng tạm mỗi lần có thể là phương án đắt hơn dùng CTE hoặc truyền tham số đúng cách.

### 18.2. Dung lượng, ghi đĩa và chỉ mục

Một bảng tạm lớn có thể sử dụng dung lượng lưu trữ đáng kể. Xây chỉ mục, thực hiện `ORDER BY`, `JOIN` và cập nhật hàng trong bảng tạm vẫn cần tài nguyên.

Với PostgreSQL, `temp_buffers` là một tham số liên quan bộ đệm cho bảng tạm; nó **không có nghĩa mọi bảng tạm bắt buộc nằm trọn trong bộ nhớ**. Việc điều chỉnh tham số cần dựa trên đo lường và quản trị hệ thống, không phải mẹo tối ưu áp dụng mọi nơi.

### 18.3. Sao lưu và phục hồi

Bảng thường đã chốt được quản lý trong cơ chế lưu trữ và sao lưu của hệ thống. Bảng tạm theo session được thiết kế là dữ liệu trung gian, không nên là **bản duy nhất của dữ liệu không thể tái tạo**.

Nếu một kết quả trung gian cần tồn tại để tiếp tục sau sự cố hoặc giữa các lần chạy quy trình, hãy cân nhắc **bảng thường có khóa batch, trạng thái xử lý và chính sách dọn dẹp**, thay vì dựa vào một bảng tạm session.

### 18.4. Phân quyền

Bảng thường cần các quyền theo vai trò. Với PostgreSQL, việc tạo bảng tạm có thể phụ thuộc quyền `TEMPORARY` trên cơ sở dữ liệu; quyền tạo bảng tạm **không cho phép** vượt qua quyền truy cập dữ liệu nguồn.

Ví dụ, người dùng chỉ có quyền tạo bảng tạm nhưng **không có quyền `SELECT` trên `orders`** thì không thể dùng `CREATE TEMP TABLE ... AS SELECT * FROM orders` để tự động vượt qua kiểm soát truy cập.

Khi thiết kế quy trình ETL hoặc ứng dụng có dữ liệu nhạy cảm, phải kiểm tra quyền, tài khoản dùng chung, log truy cập và cách dọn dữ liệu sau khi chạy.

## 19. Điểm khác biệt giữa các hệ quản trị

Không nên sao chép cú pháp và hành vi bảng tạm của một hệ sang hệ khác mà không kiểm tra tài liệu phiên bản.

| Hệ quản trị | Hình thức phổ biến | Cần lưu ý |
|---|---|---|
| **PostgreSQL** | `CREATE TEMP TABLE`; `ON COMMIT PRESERVE ROWS/DELETE ROWS/DROP` | Bảng tạm riêng session; mặc định giữ hàng qua `COMMIT`; pool ảnh hưởng khả năng tái sử dụng |
| **MySQL** | `CREATE TEMPORARY TABLE` | Bảng tạm gắn với session; không mặc định có cùng bộ chế độ `ON COMMIT` như PostgreSQL; cần kiểm tra giao dịch theo storage engine |
| **SQL Server** | Bảng tạm cục bộ tên `#name` và bảng tạm toàn cục `##name` | Phạm vi và vòng đời phụ thuộc loại bảng tạm, phiên và các ngữ cảnh thực thi |
| **Oracle** | `GLOBAL TEMPORARY TABLE` với `ON COMMIT DELETE ROWS` hoặc `PRESERVE ROWS` | **Định nghĩa bảng có thể tồn tại lâu dài**, còn dữ liệu là tạm theo transaction/session; không giống mô hình PostgreSQL |
| **SQLite** | Đối tượng trong temporary schema, có thể dùng `CREATE TEMP TABLE` | Phạm vi gắn với connection SQLite, khác với kết nối tới server RDBMS |
| **Các hệ khác** | Có cú pháp/loại đối tượng riêng | Kiểm tra giới hạn về transaction, quyền, khóa, chỉ mục và vòng đời |

Đặc biệt, **bảng tạm toàn cục** không có một nghĩa thống nhất trên mọi hệ. Trong Oracle, `GLOBAL TEMPORARY TABLE` là một **định nghĩa dùng chung** với dữ liệu tạm riêng phiên/giao dịch; trong SQL Server, khái niệm `##global_temp` có quy tắc chia sẻ và hủy khác. Vì vậy, từ “global” không đủ để suy ra tính riêng tư hoặc độ bền của dữ liệu.

Các ví dụ PostgreSQL trong bài không phải chuẩn di động nguyên trạng. Khi chuyển hệ, phải kiểm tra **cú pháp và ngữ nghĩa**, không chỉ đổi tên hàm.

## 20. Lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Hệ quả | Cách hiểu và khắc phục |
|---|---|---|
| “Bảng tạm luôn mất sau `COMMIT`.” | Dự đoán sai trạng thái dữ liệu | PostgreSQL mặc định `PRESERVE ROWS`; xem chế độ `ON COMMIT` |
| “Bảng tạm luôn nằm trong RAM.” | Đánh giá sai tài nguyên | TEMP mô tả vòng đời/phạm vi, không bảo đảm vị trí vật lý |
| “`COMMIT` đóng kết nối.” | Nhầm transaction với session | `COMMIT` chỉ chốt giao dịch; session thường còn |
| “Kết thúc HTTP request là bảng tạm bị xóa.” | Rò rỉ dữ liệu/tên bảng qua connection pool | Phân biệt trả kết nối về pool với đóng session vật lý |
| “Có thể dùng bảng tạm từ session A ở session B.” | Lỗi không tìm thấy bảng | Bảng tạm PostgreSQL riêng theo session |
| “`ON COMMIT DROP` dùng được qua nhiều statement autocommit.” | Bảng biến mất ngay sau `CREATE` | Đặt trong `BEGIN ... COMMIT` |
| “`ON COMMIT DELETE ROWS` xóa luôn định nghĩa bảng.” | Không hiểu sao vẫn dùng được tên bảng | Chế độ này chỉ làm trống hàng ở cuối transaction |
| “`CREATE TEMP TABLE AS SELECT` sao chép mọi ràng buộc bảng nguồn.” | Kết quả trung gian có thể trùng/không hợp lệ | Khai báo kiểm tra riêng nếu cần |
| “Bảng tạm là nguồn dữ liệu bền vững.” | Mất dữ liệu khi session kết thúc | Giữ hồ sơ quan trọng trong bảng thường |
| “Bảng tạm luôn nhanh hơn CTE.” | Có thể tạo overhead thay vì lợi ích | Đo truy vấn; dùng CTE cho một statement nếu phù hợp |
| “Không cần chỉ mục/thống kê với bảng tạm.” | Truy vấn trên tập trung gian lớn có thể kém | Cân nhắc chỉ mục và `ANALYZE` sau khi nạp |
| “Bảng tạm cùng tên sẽ thay thế bảng thường.” | Truy vấn nhầm đối tượng hoặc che khuất tên | Dùng tên khác nhau và schema-qualified references |
| “UNLOGGED đồng nghĩa TEMP.” | Hiểu sai phạm vi và khả năng phục hồi | UNLOGGED là chế độ log/durability, không phải scope session |
| “Bảng tạm tự cập nhật khi bảng nguồn đổi.” | Báo cáo dùng dữ liệu cũ | Tạo lại/đồng bộ kết quả nếu cần dữ liệu mới |

## 21. Bài tập thực hành

### Bài 1. Dự đoán vòng đời của bảng thường

Trong PostgreSQL, một chương trình tạo bảng thường `customers`, chèn dữ liệu và `COMMIT`. Sau đó đóng kết nối. Chương trình thứ hai kết nối cùng database, có quyền `SELECT`.

**Hỏi:** Bảng và dữ liệu có còn không?

**Đáp án:** **Có**, nếu bảng chưa bị xóa/thay đổi và dữ liệu đã chốt thành công. Bảng thường không phụ thuộc vòng đời của kết nối tạo ra nó.

### Bài 2. PRESERVE ROWS

Chạy trong một session:

```sql
CREATE TEMP TABLE temp_test_a (id INTEGER)
ON COMMIT PRESERVE ROWS;

BEGIN;
INSERT INTO temp_test_a VALUES (1), (2);
COMMIT;

SELECT COUNT(*) FROM temp_test_a;
```

**Hỏi:** Kết quả là bao nhiêu?

**Đáp án:** **2**. `COMMIT` không xóa dữ liệu theo chế độ `PRESERVE ROWS`; bảng vẫn tồn tại trong session hiện tại.

### Bài 3. DELETE ROWS

```sql
CREATE TEMP TABLE temp_test_b (id INTEGER)
ON COMMIT DELETE ROWS;

BEGIN;
INSERT INTO temp_test_b VALUES (1), (2), (3);
COMMIT;

SELECT COUNT(*) FROM temp_test_b;
```

**Đáp án:** **0**. Định nghĩa bảng vẫn còn nhưng dữ liệu bị xóa ở cuối giao dịch.

### Bài 4. DROP

```sql
BEGIN;

CREATE TEMP TABLE temp_test_c (id INTEGER)
ON COMMIT DROP;

INSERT INTO temp_test_c VALUES (1);

COMMIT;
```

**Hỏi:** Sau `COMMIT` có thể `SELECT * FROM temp_test_c` không?

**Đáp án:** **Không**; đối tượng bảng đã bị xóa. Muốn dùng tiếp, phải tạo lại trong giao dịch khác.

### Bài 5. Hai phiên độc lập

Session A tạo `CREATE TEMP TABLE temp_x (id INTEGER)` và chèn một hàng. Session B tạo kết nối PostgreSQL khác, không tự tạo bảng nào.

**Hỏi:** Session B có thể `SELECT * FROM temp_x` để đọc dữ liệu của A không?

**Đáp án:** **Không**. Bảng tạm của A là đối tượng riêng session. Nếu B có bảng thường tên `temp_x` ở schema khác, phép phân giải tên không được dùng để kết luận B đang đọc bảng tạm của A; cần phân biệt rõ đối tượng.

### Bài 6. CTE hay TEMP TABLE?

Một báo cáo chỉ cần dùng kết quả tổng hợp `order_items` **một lần duy nhất** trong một câu `SELECT`. Báo cáo không phải tái sử dụng dữ liệu qua nhiều statement.

**Hỏi:** Nên thử phương án nào trước?

**Đáp án:** **CTE hoặc bảng dẫn xuất**, vì không cần tạo đối tượng bảng tạm tồn tại sau câu lệnh. Nếu xuất hiện điểm nghẽn khi tính lặp hoặc cần nhiều bước, mới đánh giá temp table.

### Bài 7. Connection pool

Request A dùng `CREATE TEMP TABLE temp_user_results ... ON COMMIT PRESERVE ROWS` và trả kết nối về pool mà không xóa bảng. Request B nhận lại đúng kết nối vật lý.

**Hỏi:** Điều gì có thể xảy ra?

**Gợi ý đáp án:** B có thể thấy bảng tạm và dữ liệu còn sót; việc tạo lại cùng tên có thể thất bại. Cần dọn session, dùng vòng đời transaction phù hợp hoặc chọn cách lưu trung gian khác.

### Bài 8. Phân biệt các đối tượng SQL

Ghép đối tượng với mô tả:

1. `VIEW`
2. `MATERIALIZED VIEW`
3. `TEMP TABLE`
4. `UNLOGGED TABLE`

Mô tả:

A. Định nghĩa truy vấn có thể tái sử dụng liên phiên, thường không lưu riêng hàng kết quả.

B. Kết quả truy vấn được lưu vật lý và cần refresh theo cơ chế thích hợp.

C. Vòng đời dữ liệu/đối tượng thường giới hạn theo session/transaction.

D. Dữ liệu ít được WAL bảo vệ hơn, không có cùng mức an toàn khi crash, nhưng không giới hạn theo session.

**Đáp án:** **1–A, 2–B, 3–C, 4–D**.

### Bài 9. Dự đoán hành vi với autocommit

Một ứng dụng PostgreSQL bật autocommit và chạy riêng:

```sql
CREATE TEMP TABLE temp_auto (id INTEGER) ON COMMIT DELETE ROWS;
INSERT INTO temp_auto VALUES (10);
SELECT COUNT(*) FROM temp_auto;
```

**Hỏi:** Kết quả `COUNT(*)` thường là bao nhiêu?

**Đáp án:** **0**. Lệnh `INSERT` thuộc một giao dịch được tự động chốt; `ON COMMIT DELETE ROWS` làm trống hàng ngay khi chốt. Nếu cần đọc dữ liệu trước khi xóa, hãy dùng giao dịch tường minh.

### Bài 10. ROLLBACK khác COMMIT

```sql
CREATE TEMP TABLE temp_test_d (id INTEGER)
ON COMMIT PRESERVE ROWS;

INSERT INTO temp_test_d VALUES (1);

BEGIN;
INSERT INTO temp_test_d VALUES (2);
ROLLBACK;

SELECT * FROM temp_test_d ORDER BY id;
```

**Đáp án:** Chỉ còn **`id = 1`**. `ROLLBACK` hoàn tác hàng 2 được chèn trong giao dịch bị hủy; không xóa hàng đã tồn tại trước giao dịch.

### Bài 11. Dọn bảng tạm

Một quy trình chạy nhiều lần trong cùng session. Ở lần chạy đầu, nó tạo `temp_results`; lần tiếp theo lại chạy nguyên câu `CREATE TEMP TABLE temp_results (...)`.

**Hỏi:** Rủi ro và hướng xử lý?

**Gợi ý đáp án:** Có thể lỗi trùng tên bảng. Hãy chủ động `DROP` khi xong, hoặc `TRUNCATE` rồi tái nạp nếu muốn giữ cấu trúc; nếu dùng `IF NOT EXISTS`, phải xác minh bảng cũ thực sự có đúng schema và không còn dữ liệu sai.

### Bài 12. Tình huống thiết kế

Một tổ chức cần chuyển 10 triệu dòng dữ liệu đã xác minh từ hệ bên ngoài vào database. Dữ liệu phải còn sau khi phiên nhập kết thúc để người vận hành đối chiếu trong vài ngày, nhưng được xóa sau khi phê duyệt.

**Hỏi:** Bảng tạm theo session có đáp ứng không?

**Gợi ý đáp án:** **Không** nếu cần tái sử dụng dữ liệu liên phiên sau khi kết nối nhập kết thúc. Nên cân nhắc **bảng staging thường** có `batch_id`, trạng thái xử lý, quyền truy cập, chính sách lưu/xóa và backup phù hợp. Có thể dùng bảng tạm **bên trong từng bước xử lý** nếu cần, nhưng không làm nơi lưu bản duy nhất của batch chờ phê duyệt.

## 22. Tổng kết

**Bảng thường** là đối tượng dữ liệu của cơ sở dữ liệu có vòng đời **không phụ thuộc vào phiên tạo nó**. Dữ liệu đã chốt có thể được sử dụng bởi các phiên khác khi có quyền và còn tồn tại theo chính sách lưu trữ.

**Bảng tạm** dùng cho dữ liệu trung gian với phạm vi giới hạn. Trong PostgreSQL, bảng tạm mặc định gắn với **session**, còn hành vi khi `COMMIT` được điều khiển bằng:

- `ON COMMIT PRESERVE ROWS`: giữ cả bảng và hàng qua nhiều giao dịch trong cùng phiên.
- `ON COMMIT DELETE ROWS`: giữ cấu trúc bảng nhưng xóa hàng khi chốt giao dịch.
- `ON COMMIT DROP`: xóa bảng khi chốt giao dịch.

Điểm then chốt là **không nhầm statement, transaction, session và request ứng dụng**. Một request có thể dùng connection pool; việc trả kết nối về pool không nhất thiết kết thúc phiên PostgreSQL.

Khi lựa chọn đối tượng, hãy hỏi: **Dữ liệu cần tồn tại bao lâu? Ai cần đọc nó? Nó có cần bền vững, chia sẻ, khôi phục hay chỉ phục vụ một chuỗi xử lý ngắn?** Dùng bảng thường cho dữ liệu nghiệp vụ, CTE cho trung gian trong một truy vấn và bảng tạm khi thật sự cần một tập trung gian có tên qua nhiều thao tác. Hiểu đúng vòng đời dữ liệu sẽ giúp hệ thống **an toàn hơn, ít lỗi hơn và dễ vận hành hơn**.

