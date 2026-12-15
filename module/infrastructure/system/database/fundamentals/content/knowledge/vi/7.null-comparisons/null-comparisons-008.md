# NULL trong khóa, ràng buộc duy nhất và khác biệt giữa các hệ quản trị

Khi thiết kế cơ sở dữ liệu, một cột có thể chưa có giá trị ở thời điểm tạo bản ghi. Ví dụ khách hàng có thể chưa cung cấp email phụ, nhân viên có thể chưa được phân công người quản lý, và một lô hàng có thể chưa có mã theo dõi. SQL dùng **`NULL`** để biểu diễn sự vắng mặt của một giá trị trong những tình huống như vậy.

Vấn đề xuất hiện khi ta dùng `NULL` trong khóa và ràng buộc: **“hai giá trị `NULL` có trùng nhau không?”, “có thể đặt `NULL` trong khóa chính không?”, “nếu cột có `UNIQUE` thì có thể lưu nhiều hàng `NULL` không?”, “nếu một thành phần của khóa ngoại ghép là `NULL` thì DBMS kiểm tra ra sao?”**. Những câu hỏi này có ảnh hưởng trực tiếp đến tính toàn vẹn dữ liệu và có câu trả lời **khác nhau giữa các hệ quản trị cơ sở dữ liệu (DBMS)**.

Bài học thuộc chương **NULL và phép so sánh** của **DATABASE_FUNDAMENTALS**, nối kiến thức về bảng, khóa và ràng buộc trong mô hình quan hệ với chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời và lựa chọn hệ quản trị. Ta sẽ dùng **PostgreSQL** cho phần thực hành có thể chạy lại, đồng thời so sánh với **SQL Server, MySQL, SQLite và Oracle** ở những điểm cần đặc biệt lưu ý khi thiết kế hoặc chuyển hệ thống.

## 1. Hiểu đúng `NULL` trước khi bàn về khóa

Trong SQL, `NULL` biểu diễn **giá trị không có sẵn hoặc chưa biết theo ngữ cảnh dữ liệu**. Nó **không phải** số `0`, chuỗi rỗng `''`, dấu cách `' '`, boolean `FALSE` hay chuỗi ký tự `'NULL'`.

Ví dụ một bảng người dùng:

| `user_id` | `email` | `middle_name` | Ý nghĩa |
| ---: | --- | --- | --- |
| 1 | `'an@example.test'` | `NULL` | Biết email, chưa có tên đệm |
| 2 | `NULL` | `'Thị'` | Chưa có email, biết tên đệm |
| 3 | `''` | `NULL` | Có chuỗi email rỗng, **khác** `NULL` trong nhiều DBMS |

Hàng thứ ba chỉ nhằm phân biệt hai kiểu giá trị: một email rỗng thường **không hợp lệ về nghiệp vụ**, nhưng DBMS không tự kết luận điều đó nếu ta chưa khai báo quy tắc. Đặc biệt, **Oracle hiện hành xử lý chuỗi ký tự độ dài bằng 0 như `NULL`** trong nhiều kiểu dữ liệu ký tự; đây là một khác biệt cần xem xét khi chuyển ứng dụng.

Cùng một `NULL` có thể mang nhiều ý nghĩa nghiệp vụ:

- **Chưa biết:** khách chưa khai báo email.
- **Không áp dụng:** sản phẩm số không có kích thước kiện hàng.
- **Chưa xảy ra:** thời điểm giao hàng `delivered_at` còn trống vì đơn chưa được giao.
- **Đang chờ xác định:** mã theo dõi chưa được hãng vận chuyển cung cấp.

SQL chỉ lưu trạng thái `NULL`, **không tự phân biệt lý do**. Nếu nghiệp vụ cần biết vì sao thiếu giá trị, hãy bổ sung trạng thái hoặc quy tắc phù hợp thay vì suy diễn từ `NULL`.

### 1.1. SQL dùng logic ba giá trị

Trong logic thông thường, điều kiện là đúng hoặc sai. Với biểu thức có `NULL`, SQL còn có trạng thái **`UNKNOWN`** (chưa biết). Những phép so sánh thông thường như `=`, `<>`, `>`, `<`, `>=`, `<=` với toán hạng `NULL` thường cho `UNKNOWN`.

```sql
-- PostgreSQL: cột kết quả của các so sánh bên dưới là SQL NULL
-- (biểu thị UNKNOWN trong logic điều kiện).
SELECT
    NULL = NULL    AS equal_nulls,
    NULL <> NULL   AS different_nulls,
    10 = NULL      AS equal_number,
    10 <> NULL     AS different_number;
```

Vì vậy **`NULL = NULL` không phải `TRUE`**, cũng không phải `FALSE`: nó là `UNKNOWN`. Không thể dùng `= NULL` để lọc các hàng thiếu giá trị.

Dùng các phép kiểm tra chuyên biệt:

```sql
SELECT
    NULL IS NULL       AS is_missing,   -- TRUE
    10 IS NOT NULL     AS has_value,    -- TRUE
    NULL IS NOT NULL   AS has_no_value; -- FALSE
```

Các toán tử `IS NULL` và `IS NOT NULL` tạo kết quả boolean xác định, không có `UNKNOWN` do chính phép kiểm tra `NULL` này.

### 1.2. Bảng chân trị của AND, OR, NOT

| A | B | `A AND B` | `A OR B` |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Và `NOT UNKNOWN` vẫn là `UNKNOWN`. Đây là lý do một số biểu thức tưởng như “phủ định lại để lấy phần còn lại” không hoạt động như dự đoán khi dữ liệu chứa `NULL`.

Một cách hình dung:

```mermaid
flowchart TD
    A["Điều kiện SQL được đánh giá"] --> B{"Kết quả"}
    B -->|TRUE| C["WHERE giữ lại hàng"]
    B -->|FALSE| D["WHERE loại hàng"]
    B -->|UNKNOWN| E["WHERE cũng loại hàng"]
    E --> F["Kiểm tra NULL bằng IS NULL<br/>hoặc dùng toán tử so sánh NULL-safe"]
```

Trong `WHERE` và `HAVING`, **chỉ hàng thỏa `TRUE` được giữ lại**; hàng có điều kiện `FALSE` hoặc `UNKNOWN` đều bị loại. Điều này ảnh hưởng trực tiếp tới lọc theo khóa, tìm dữ liệu chưa được điền và các phép nối.

## 2. `PRIMARY KEY`: không cho phép `NULL`

**Khóa chính (primary key)** định danh duy nhất mỗi hàng của một bảng. Trong SQL, khóa chính bao gồm hai yêu cầu cơ bản:

1. **Duy nhất:** không có hai hàng cùng giá trị khóa.
2. **Không `NULL`:** mỗi thành phần của khóa chính phải có giá trị hợp lệ, không thiếu.

Ví dụ PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT
);
```

Những lệnh sau dùng để phân biệt trường hợp thành công/thất bại:

```sql
-- Thành công:
INSERT INTO customers (customer_id, full_name, email)
VALUES (1, 'An', 'an@example.test');

-- Lỗi vì customer_id là PRIMARY KEY:
-- INSERT INTO customers (customer_id, full_name)
-- VALUES (NULL, 'Bình');

-- Lỗi vì khóa 1 đã tồn tại:
-- INSERT INTO customers (customer_id, full_name)
-- VALUES (1, 'Chi');
```

Ở đây `email` không phải khóa chính nên có thể `NULL`, nếu nghiệp vụ cho phép. Việc chặn `NULL` cho `customer_id` là trách nhiệm của DBMS thông qua khóa chính, không phụ thuộc giao diện người dùng.

### 2.1. Khóa chính ghép: mọi cột đều phải có giá trị

```sql
CREATE TABLE order_items (
    order_id   BIGINT NOT NULL,
    line_no    INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Khóa chính ghép `(order_id, line_no)` định danh một dòng hàng theo đơn và số thứ tự dòng. DBMS không cho phép cả:

- Hai hàng có cùng `order_id` **và** `line_no`.
- Một hàng có `order_id` hoặc `line_no` bằng `NULL`.

Khai báo `NOT NULL` ở ví dụ làm yêu cầu dễ đọc; phần `PRIMARY KEY` đã bao hàm quy tắc không `NULL` cho các cột khóa trong những DBMS quan hệ phổ biến.

### 2.2. Khóa tự nhiên và khóa thay thế

Có thể dùng email làm khóa tự nhiên nếu miền nghiệp vụ thật sự bảo đảm email **luôn có, không đổi và duy nhất**. Nhưng khi email có thể thiếu hoặc thay đổi, không nên ép nó làm khóa chính chỉ vì hiện tại thường phân biệt được khách hàng.

Một thiết kế thường gặp:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email   TEXT,
    name    TEXT NOT NULL
);
```

`user_id` là **khóa thay thế (surrogate key)** ổn định. `email` là thuộc tính nghiệp vụ có thể bổ sung ràng buộc riêng khi có quy tắc “mỗi email được dùng bởi tối đa một tài khoản”.

**Lưu ý về lý thuyết quan hệ:** một *candidate key* theo nghĩa chặt cần định danh duy nhất mỗi bộ và có giá trị xác định. Trong SQL, ràng buộc `UNIQUE` trên cột nullable không nhất thiết tạo ra một khóa ứng viên đúng nghĩa đó. Vì vậy, “cột có `UNIQUE`” và “khóa chính” không phải hai nhãn tùy ý cho cùng một bảo đảm.

## 3. `UNIQUE` trên cột có thể `NULL`: câu hỏi quan trọng nhất

Ràng buộc `UNIQUE` ngăn các giá trị trùng lặp theo **ngữ nghĩa so sánh tính duy nhất do DBMS áp dụng**. Với các giá trị không `NULL`, ý tưởng thường rõ: hai email giống nhau không được cùng tồn tại nếu ta yêu cầu duy nhất.

Nhưng hai hàng đều có `email = NULL` thì sao?

Ở **PostgreSQL mặc định**, hai `NULL` được xem là **khác nhau cho mục đích kiểm tra `UNIQUE`** (*NULLS DISTINCT*). Vì thế một cột `UNIQUE` vẫn có thể có **nhiều hàng `NULL`**. MySQL và SQLite cũng thường cho phép nhiều `NULL` trong ràng buộc duy nhất. **SQL Server** có xử lý khác: `UNIQUE` trên một cột nullable thường chỉ cho **một hàng `NULL`**. Với Oracle, ràng buộc duy nhất một cột cho phép nhiều `NULL`, đồng thời chuỗi rỗng có những quy tắc riêng.

Không được suy hành vi `UNIQUE` từ kết quả `NULL = NULL`. **So sánh `NULL` trong biểu thức SQL và việc kiểm tra tính duy nhất là hai quy tắc khác nhau.**

### 3.1. Ví dụ PostgreSQL: nhiều `NULL` vẫn hợp lệ với `UNIQUE` mặc định

```sql
CREATE TABLE customer_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT UNIQUE
);

INSERT INTO customer_contacts (contact_id, email) VALUES
    (1, 'an@example.test'),
    (2, NULL),
    (3, NULL);

-- Thành công: hai hàng NULL trong cột email được cho phép.
SELECT contact_id, email
FROM customer_contacts
ORDER BY contact_id;
```

Kết quả:

| `contact_id` | `email` |
| ---: | --- |
| 1 | an@example.test |
| 2 | `NULL` |
| 3 | `NULL` |

Nếu chạy thêm:

```sql
-- Lỗi: 'an@example.test' đã tồn tại.
-- INSERT INTO customer_contacts (contact_id, email)
-- VALUES (4, 'an@example.test');
```

thì ràng buộc `UNIQUE` sẽ từ chối vì trùng giá trị email đã biết.

**Ý nghĩa nghiệp vụ:** “Email, **nếu có**, chỉ được thuộc về một liên hệ” là quy tắc khác với “Mọi liên hệ bắt buộc phải có email”. Nếu bắt buộc có email, cần thêm `NOT NULL`; `UNIQUE` **không thay thế `NOT NULL`**.

### 3.2. Kết hợp `NOT NULL` và `UNIQUE`

```sql
CREATE TABLE required_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT NOT NULL UNIQUE
);
```

Thiết kế này thể hiện ba điều:

- `contact_id` định danh từng hàng.
- `email IS NOT NULL` là bất biến.
- Hai email không thể trùng theo quy tắc so sánh được DBMS/index áp dụng.

Ràng buộc không tự kiểm tra email có cú pháp hợp lệ hay người dùng sở hữu email đó. Nếu muốn loại chuỗi rỗng hoặc toàn dấu cách, cần chuẩn hóa/kiểm tra thêm.

```sql
CREATE TABLE verified_contact_candidates (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT NOT NULL UNIQUE,
    CONSTRAINT email_not_blank CHECK (btrim(email) <> '')
);
```

Ở PostgreSQL, `btrim` bỏ dấu cách ở hai đầu theo tập ký tự mặc định; quy tắc email thực tế có thể phức tạp hơn. **Không nên coi `UNIQUE` hoặc `NOT NULL` là bộ xác thực email đầy đủ.**

## 4. Các DBMS khác nhau thế nào?

Bảng sau chỉ mô tả **ràng buộc duy nhất trên *một cột nullable*** ở chế độ phổ biến. Hành vi khóa ghép, collation, chỉ mục lọc và phiên bản có thêm chi tiết riêng.

| Hệ quản trị | `UNIQUE(email)` với nhiều hàng `email = NULL` | Cách xử lý nên nhớ |
| --- | --- | --- |
| **PostgreSQL** | Cho phép với hành vi mặc định | Từ PostgreSQL **15** có cú pháp `NULLS NOT DISTINCT` để chọn coi các `NULL` trùng nhau cho mục đích `UNIQUE`. |
| **MySQL / InnoDB** | Cho phép nhiều `NULL` | `UNIQUE` không làm cột nullable thành bắt buộc; các lựa chọn mô phỏng “NULL trùng nhau” cần thiết kế riêng. |
| **SQLite** | Cho phép nhiều `NULL` | Có thể dùng chỉ mục `UNIQUE` theo biểu thức hoặc chỉ mục một phần cho những quy tắc nâng cao. |
| **Oracle Database** | Cho phép nhiều `NULL` ở khóa duy nhất một cột | Với kiểu ký tự thông dụng, **chuỗi rỗng được xử lý như `NULL`**; khóa ghép có quy tắc riêng, cần kiểm chứng đúng trường hợp. |
| **Microsoft SQL Server** | Ràng buộc `UNIQUE` một cột nullable **chỉ cho một `NULL`** | Muốn “duy nhất nếu có giá trị, nhiều `NULL` được phép”, thường dùng **filtered unique index** với `WHERE email IS NOT NULL`. |

**Điều kiện áp dụng:** bảng trên nói về tình huống cơ bản của **một cột**. Hành vi còn chịu ảnh hưởng bởi kiểu dữ liệu, collation, loại chỉ mục và khả năng sản phẩm/phiên bản. Không lấy bảng này làm cam kết rằng mọi khóa ghép chứa `NULL` đều được xử lý giống nhau.

### 4.1. PostgreSQL 15 trở lên: `NULLS NOT DISTINCT`

Nếu nghiệp vụ muốn **chỉ có một hàng `NULL`** ở cột `email`, PostgreSQL 15+ cho phép khai báo:

```sql
CREATE TABLE limited_null_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT UNIQUE NULLS NOT DISTINCT
);

INSERT INTO limited_null_contacts (contact_id, email)
VALUES (1, NULL);

-- Lỗi: đã có một NULL và UNIQUE NULLS NOT DISTINCT
-- không cho phép NULL thứ hai.
-- INSERT INTO limited_null_contacts (contact_id, email)
-- VALUES (2, NULL);
```

Cú pháp tương đương ở mức chỉ mục (trên bảng khác phù hợp):

```sql
-- Ví dụ chỉ mục riêng, áp dụng PostgreSQL 15+.
CREATE UNIQUE INDEX ux_limited_null_contacts_email
ON limited_null_contacts (email) NULLS NOT DISTINCT;
```

Chỉ mục thứ hai trong ví dụ **không cần thiết về chức năng** nếu bảng đã có ràng buộc `UNIQUE NULLS NOT DISTINCT`; nó được ghi để giới thiệu cú pháp, không phải khuyến nghị tạo hai chỉ mục trùng nhau trong hệ thống thực tế.

`NULLS NOT DISTINCT` nói về cách kiểm tra tính duy nhất, **không thay đổi** cách hoạt động của `NULL = NULL` trong biểu thức SQL. Muốn so sánh theo nghĩa “cùng giá trị hoặc cùng `NULL`”, dùng toán tử khác được giới thiệu ở phần sau.

### 4.2. SQL Server: filtered unique index cho nhiều `NULL`

Giả sử yêu cầu là “email có thể thiếu, nhưng mỗi email **đã cung cấp** chỉ được gán cho một tài khoản”. Vì `UNIQUE` một cột nullable của SQL Server chỉ cho một `NULL`, có thể viết:

```sql
-- Microsoft SQL Server / T-SQL:
CREATE TABLE dbo.CustomerContacts (
    contact_id BIGINT NOT NULL PRIMARY KEY,
    email NVARCHAR(320) NULL
);

CREATE UNIQUE INDEX UX_CustomerContacts_EmailPresent
ON dbo.CustomerContacts(email)
WHERE email IS NOT NULL;
```

Chỉ mục lọc này bảo vệ những hàng **có email**, còn các hàng email `NULL` được phép xuất hiện nhiều lần. Đây là cú pháp **SQL Server**, không chạy nguyên vẹn trên PostgreSQL khi giữ `dbo`/`NVARCHAR` và các chi tiết T-SQL.

### 4.3. Oracle: chuỗi rỗng và khóa duy nhất ghép cần thận trọng

Trong Oracle Database, với nhiều kiểu ký tự như `VARCHAR2`, giá trị `''` được xử lý như `NULL`. Vì vậy, một ứng dụng chuyển từ PostgreSQL sang Oracle có thể gặp sự khác nhau:

- PostgreSQL thường phân biệt `''` và `NULL`; `UNIQUE` cho phép nhiều `NULL` nhưng chỉ một giá trị chuỗi rỗng trùng nhau theo collation thích hợp.
- Oracle có thể coi các chuỗi rỗng như `NULL`; ràng buộc duy nhất **một cột** khi đó không bảo đảm “chỉ một chuỗi rỗng”, vì những giá trị này trở thành `NULL` theo cách xử lý của Oracle.

Với **khóa duy nhất ghép**, Oracle có quy tắc xử lý các thành phần `NULL` khác cách đơn giản “mọi hàng chứa `NULL` đều tự động bỏ qua kiểm tra”: trường hợp **tất cả thành phần `NULL`** khác trường hợp **chỉ một số thành phần `NULL`**. Khi chuyển DBMS hoặc cần quy tắc phức tạp, hãy tạo ca kiểm thử cụ thể cho đúng hệ và kiểu dữ liệu.

### 4.4. SQLite và MySQL: nhiều `NULL` không đồng nghĩa cùng cách so sánh chuỗi

SQLite và MySQL phổ biến cho phép nhiều `NULL` dưới `UNIQUE`. Tuy nhiên, **sự bằng nhau của giá trị không `NULL`** còn phụ thuộc collation và kiểu dữ liệu: ví dụ cùng một cặp chuỗi khác chữ hoa/thường có thể bị xem là trùng trong một cấu hình, nhưng không trong cấu hình khác.

Vì vậy, khi nói “email duy nhất”, phải trả lời thêm: **có phân biệt hoa/thường không, có loại bỏ khoảng trắng thừa không, có chuẩn hóa Unicode không, collation đang được dùng là gì?** Câu trả lời ảnh hưởng tới tất cả hệ, không riêng cách xử lý `NULL`.

## 5. `UNIQUE` ghép nhiều cột có thể cho kết quả bất ngờ

Một ràng buộc duy nhất có thể bao gồm nhiều cột, ví dụ `(tenant_id, external_ref)`. Thiết kế này muốn nói: trong mỗi tenant, mã tham chiếu bên ngoài phải duy nhất.

Trên **PostgreSQL với hành vi `NULLS DISTINCT` mặc định**:

```sql
CREATE TABLE tenant_records (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT,
    UNIQUE (tenant_id, external_ref)
);

INSERT INTO tenant_records (record_id, tenant_id, external_ref)
VALUES
    (1, 7, NULL),
    (2, 7, NULL),
    (3, 7, 'A-001'),
    (4, 8, 'A-001');
```

Cả bốn hàng đều hợp lệ:

- Hai hàng `tenant_id = 7, external_ref = NULL` **đều được phép**.
- Cùng `external_ref = 'A-001'` ở tenant 7 và 8 được phép vì khác tenant.
- Nếu thêm `(5, 7, 'A-001')`, ràng buộc sẽ từ chối vì trùng **đầy đủ khóa ghép có giá trị**.

```sql
-- Lỗi vì trùng khóa ghép (7, 'A-001'):
-- INSERT INTO tenant_records(record_id, tenant_id, external_ref)
-- VALUES (5, 7, 'A-001');
```

Nếu quy tắc nghiệp vụ lại yêu cầu **mỗi tenant chỉ được có tối đa một bản ghi chưa có `external_ref`**, `UNIQUE` mặc định ở đây không đủ.

### 5.1. Cách biểu diễn quy tắc bằng PostgreSQL 15+

```sql
CREATE TABLE tenant_records_strict (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT,
    CONSTRAINT uq_tenant_ref
        UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)
);
```

Giờ `(7, NULL)` chỉ xuất hiện **một lần** dưới ràng buộc này; `(8, NULL)` vẫn có thể xuất hiện vì khác `tenant_id`. Hai bản ghi `(7, 'A-001')` vẫn bị từ chối như bình thường.

### 5.2. Trên PostgreSQL cũ hơn: hai chỉ mục một phần

Khi chưa có `NULLS NOT DISTINCT`, ta có thể tách trường hợp **có mã** và **thiếu mã**:

```sql
CREATE TABLE tenant_records_legacy (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT
);

-- Mã có giá trị: duy nhất trong từng tenant.
CREATE UNIQUE INDEX ux_tenant_ref_present
ON tenant_records_legacy (tenant_id, external_ref)
WHERE external_ref IS NOT NULL;

-- Mã thiếu: chỉ một hàng NULL trong mỗi tenant.
CREATE UNIQUE INDEX ux_tenant_ref_missing
ON tenant_records_legacy (tenant_id)
WHERE external_ref IS NULL;
```

Hai chỉ mục bao phủ hai tập hàng **không giao nhau**. Chỉ mục thứ nhất ngăn trùng mã có giá trị; chỉ mục thứ hai ngăn nhiều hàng thiếu mã cho cùng tenant. Thiết kế dựa trên giả định `tenant_id NOT NULL` và cần đo chi phí duy trì chỉ mục khi ghi.

**Không nên sao chép máy móc** giải pháp hai chỉ mục này cho mọi DBMS: cú pháp và khả năng tạo partial/filtered index khác nhau.

## 6. `FOREIGN KEY` chứa `NULL`: có kiểm tra tham chiếu không?

Khóa ngoại (foreign key, FK) bảo đảm giá trị tham chiếu đến một khóa được phép tham chiếu ở bảng đích, **khi cần thực hiện kiểm tra tham chiếu**. Một khóa ngoại nullable có thể mang ý nghĩa “bản ghi hiện chưa liên kết với thực thể nào”.

Ví dụ một nhân viên chưa có người quản lý:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    manager_id  BIGINT NULL REFERENCES employees(employee_id)
);

INSERT INTO employees (employee_id, full_name, manager_id) VALUES
    (1, 'An', NULL),
    (2, 'Bình', 1);
```

- `manager_id = 1` hợp lệ vì đã có `employee_id = 1`.
- `manager_id = NULL` hợp lệ vì cột cho phép chưa có người quản lý.
- `manager_id = 999` sẽ bị từ chối nếu không tồn tại nhân viên 999 (giả định không có ngoại lệ cấu hình kiểm tra ràng buộc).

**Không được diễn giải `NULL` trong FK là “tham chiếu một bản ghi có khóa chính bằng `NULL`”.** Khóa chính của bảng đích không được `NULL`; ở đây đơn giản là **không khai báo một giá trị tham chiếu**.

### 6.1. Khóa ngoại ghép và `MATCH SIMPLE`

Giả sử mỗi kho hàng được định danh bằng `(region_code, warehouse_code)`. Một bản ghi giao hàng có hai cột tham chiếu:

```sql
CREATE TABLE warehouses (
    region_code    TEXT NOT NULL,
    warehouse_code TEXT NOT NULL,
    warehouse_name TEXT NOT NULL,
    PRIMARY KEY (region_code, warehouse_code)
);

INSERT INTO warehouses VALUES
    ('N', 'WH-1', 'Kho miền Bắc'),
    ('S', 'WH-2', 'Kho miền Nam');

CREATE TABLE shipments_simple (
    shipment_id    BIGINT PRIMARY KEY,
    region_code    TEXT,
    warehouse_code TEXT,
    FOREIGN KEY (region_code, warehouse_code)
        REFERENCES warehouses (region_code, warehouse_code)
        MATCH SIMPLE
);
```

Ở PostgreSQL, `MATCH SIMPLE` là chế độ mặc định: **nếu bất kỳ thành phần nào của khóa ngoại ghép là `NULL`, kiểm tra tham chiếu không yêu cầu tìm hàng đích tương ứng**.

```sql
-- Đều được phép theo MATCH SIMPLE:
INSERT INTO shipments_simple VALUES
    (1, NULL, NULL),
    (2, 'N', NULL);

-- Bị từ chối: không có cặp ('N', 'WH-999')
-- và cả hai cột đều không NULL.
-- INSERT INTO shipments_simple VALUES
--     (3, 'N', 'WH-999');
```

Hàng `('N', NULL)` có thể gây khó hiểu: biết vùng nhưng không biết mã kho, trong khi việc tham chiếu vẫn được xem là hợp lệ theo `MATCH SIMPLE`. Nếu nghiệp vụ **không muốn cho phép tham chiếu nửa vời**, cần lựa chọn khác.

### 6.2. `MATCH FULL`: hoặc tất cả có giá trị, hoặc tất cả `NULL`

PostgreSQL hỗ trợ `MATCH FULL`:

```sql
CREATE TABLE shipments_full (
    shipment_id    BIGINT PRIMARY KEY,
    region_code    TEXT,
    warehouse_code TEXT,
    FOREIGN KEY (region_code, warehouse_code)
        REFERENCES warehouses (region_code, warehouse_code)
        MATCH FULL
);
```

Với `MATCH FULL`:

| `region_code` | `warehouse_code` | Hợp lệ? | Lý do |
| --- | --- | --- | --- |
| `NULL` | `NULL` | Có | Không khai báo tham chiếu |
| `'N'` | `'WH-1'` | Có | Cặp khóa tồn tại |
| `'N'` | `'WH-999'` | Không | Cặp khóa không tồn tại |
| `'N'` | `NULL` | Không | Tham chiếu ghép chỉ có một phần |
| `NULL` | `'WH-1'` | Không | Tham chiếu ghép chỉ có một phần |

```sql
INSERT INTO shipments_full VALUES
    (1, NULL, NULL),
    (2, 'N', 'WH-1');

-- Lỗi với MATCH FULL:
-- INSERT INTO shipments_full VALUES (3, 'N', NULL);
```

Đây là ví dụ **PostgreSQL**; mức hỗ trợ `MATCH FULL` và những lựa chọn `MATCH` khác không giống nhau trên các DBMS. Khi một sản phẩm không có `MATCH FULL` phù hợp, ứng dụng có thể cần thêm `CHECK` và FK theo cách DBMS hỗ trợ.

Ví dụ `CHECK` bảo vệ tính “cùng có hoặc cùng thiếu” trong PostgreSQL:

```sql
CHECK (
    (region_code IS NULL AND warehouse_code IS NULL)
    OR
    (region_code IS NOT NULL AND warehouse_code IS NOT NULL)
)
```

Chỉ dùng `CHECK` này **không thay FK**: nó kiểm tra tính đầy đủ hai cột, không kiểm tra cặp khóa có tồn tại ở bảng `warehouses` hay không.

## 7. `CHECK` với `NULL`: một bẫy toàn vẹn dữ liệu

Nhiều người nghĩ điều kiện `CHECK (quantity > 0)` sẽ ngăn mọi giá trị không hợp lệ, kể cả `NULL`. Thực tế, trong PostgreSQL và các DBMS SQL tuân theo ngữ nghĩa `CHECK` thông thường, **một ràng buộc `CHECK` chỉ từ chối khi biểu thức cho `FALSE`**; kết quả `TRUE` hoặc `UNKNOWN` đều không bị từ chối bởi chính `CHECK` đó.

```sql
CREATE TABLE stock_checks (
    stock_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity > 0)
);

INSERT INTO stock_checks VALUES
    (1, 5),
    (2, NULL);  -- Được phép, vì CHECK(NULL > 0) là UNKNOWN.

-- Bị từ chối vì quantity > 0 là FALSE:
-- INSERT INTO stock_checks VALUES (3, -1);
```

Để yêu cầu có số lượng và phải dương, viết:

```sql
CREATE TABLE strict_stock (
    stock_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

**Không viết `CHECK (quantity <> NULL)` để cấm `NULL`.** Biểu thức `quantity <> NULL` cho `UNKNOWN` ngay cả khi `quantity` có giá trị, nên ràng buộc đó **không** áp dụng điều kiện mong muốn. Hãy dùng `NOT NULL` hoặc `CHECK (quantity IS NOT NULL)` nếu có lý do đặc biệt; `NOT NULL` thường rõ ràng và phù hợp hơn.

Ràng buộc `CHECK` và khóa chính/khóa ngoại có nhiệm vụ khác nhau:

| Quy tắc nghiệp vụ | Ràng buộc thích hợp |
| --- | --- |
| Mỗi khách có ID xác định và duy nhất | `PRIMARY KEY` |
| Email phải có | `NOT NULL` |
| Email, khi có, không trùng | `UNIQUE` hoặc unique index phù hợp DBMS |
| Số lượng tồn phải có và không âm | `NOT NULL` + `CHECK (quantity >= 0)` |
| Mã quản lý đã khai báo phải tồn tại | `FOREIGN KEY` |
| Hai thành phần tham chiếu phải cùng có/cùng thiếu | `MATCH FULL` hoặc kiểm tra logic thích hợp |
| Không có hai đơn cùng mã tham chiếu trong tenant | `UNIQUE (tenant_id, reference_code)`, sau khi định nghĩa rõ xử lý `NULL` |

Một quy tắc nghiệp vụ có thể cần **nhiều ràng buộc đồng thời**. Ví dụ `UNIQUE` không thay `NOT NULL`; `CHECK` không tự bảo vệ tham chiếu sang bảng khác.

## 8. Truy vấn `NULL` đúng cách: `IS NULL`, `IS DISTINCT FROM`

Khi truy vấn dữ liệu có khóa tùy chọn, việc so sánh phải phù hợp với ý nghĩa `NULL`.

### 8.1. `= NULL` không trả các hàng còn thiếu

```sql
SELECT contact_id, email
FROM customer_contacts
WHERE email = NULL;
```

Trong PostgreSQL và đa số DBMS SQL phổ biến, câu trên **không trả hàng nào** ngay cả khi `email` có nhiều `NULL`. Điều kiện nhận `UNKNOWN`, không phải `TRUE`.

Câu đúng:

```sql
SELECT contact_id, email
FROM customer_contacts
WHERE email IS NULL
ORDER BY contact_id;
```

Kết quả từ dữ liệu mục 3 gồm `contact_id = 2` và `3`.

### 8.2. `IS [NOT] DISTINCT FROM`: so sánh tính bằng nhau kể cả `NULL`

Trong PostgreSQL:

```sql
SELECT
    (NULL IS NOT DISTINCT FROM NULL) AS same_missing, -- TRUE
    (42   IS NOT DISTINCT FROM 42)   AS same_values,  -- TRUE
    (42   IS NOT DISTINCT FROM NULL) AS different,    -- FALSE
    (42   IS DISTINCT FROM NULL)     AS is_different; -- TRUE
```

`IS NOT DISTINCT FROM` có thể hiểu là “cùng giá trị đã biết, **hoặc cả hai đều `NULL`**”. Nó tạo kết quả xác định, hữu ích trong so sánh hai bản ghi hoặc trong thao tác đồng bộ.

Ví dụ tìm các cặp liên hệ có email bằng nhau, **tính cả những hàng đều thiếu email**:

```sql
SELECT a.contact_id AS left_id, b.contact_id AS right_id
FROM customer_contacts AS a
JOIN customer_contacts AS b
  ON a.email IS NOT DISTINCT FROM b.email
WHERE a.contact_id < b.contact_id
ORDER BY left_id, right_id;
```

Với dữ liệu mẫu, cặp `(2, 3)` được xem là khớp vì cả hai `email` đều `NULL`. Nếu dùng `a.email = b.email` thì cặp này **không xuất hiện**.

**Lưu ý:** coi hai `NULL` là bằng nhau để **so khớp truy vấn** không có nghĩa hai tài khoản thiếu email thực sự là cùng người. Đây là ngữ nghĩa do truy vấn lựa chọn; nghiệp vụ phải quyết định có nên xem các giá trị thiếu là “trùng” hay không.

Các DBMS hỗ trợ toán tử so sánh không `NULL` theo cú pháp khác nhau. Ví dụ MySQL có `<=>` (*null-safe equal*); SQL Server có `IS [NOT] DISTINCT FROM` ở các phiên bản hỗ trợ (chẳng hạn SQL Server 2022 trở lên). Không giả định đoạn PostgreSQL trên chạy được nguyên vẹn ở tất cả sản phẩm.

## 9. Vì sao `JOIN` trên hai cột `NULL` không tự ghép?

Xét quan hệ khách hàng có `manager_id` tùy chọn. Với phép nối thông thường:

```sql
SELECT e.full_name, m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Nếu `e.manager_id IS NULL`, biểu thức `e.manager_id = m.employee_id` không thể trở thành `TRUE` bằng cách so với khóa chính của hàng quản lý. Vì thế không có hàng quản lý phù hợp; `LEFT JOIN` vẫn giữ nhân viên và trả `NULL` cho `manager_name`.

Cần phân biệt:

- **`INNER JOIN`:** chỉ giữ cặp hàng có điều kiện `ON` bằng `TRUE`.
- **`LEFT JOIN`:** giữ mọi hàng bên trái; nếu không có hàng bên phải khớp, cột bên phải có giá trị `NULL` trong kết quả.
- **`IS NOT DISTINCT FROM` trong điều kiện nối:** có thể ghép hai giá trị `NULL`, nhưng chỉ dùng khi điều đó thực sự là ý nghĩa nghiệp vụ.

Không nên tự động thay tất cả dấu `=` trong `JOIN` bằng `IS NOT DISTINCT FROM`. Với các khóa định danh, `NULL` thường có nghĩa **chưa biết đối tượng cần nối**, không phải một khóa “mặc định” chung.

### 9.1. Cẩn thận với điều kiện trên bảng phải khi dùng `LEFT JOIN`

```sql
-- Có thể loại cả những hàng không có manager:
SELECT e.employee_id, m.full_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE m.full_name = 'An';
```

Điều kiện ở `WHERE` nhận `UNKNOWN` đối với những hàng không có manager, nên chúng bị loại. Nếu yêu cầu là giữ tất cả nhân viên, nhưng chỉ ghép một quản lý cụ thể khi phù hợp, đặt điều kiện phù hợp vào `ON` hoặc thiết kế truy vấn khác theo mục đích.

## 10. `NOT IN` và `NULL`: lỗi lọc phổ biến

Một câu truy vấn tưởng đúng có thể không trả bất kỳ hàng nào nếu tập giá trị ở vế phải có `NULL`.

Ví dụ:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::INTEGER)
)
SELECT x.id
FROM (VALUES (1), (2), (3)) AS x(id)
WHERE x.id NOT IN (SELECT id FROM excluded_ids)
ORDER BY x.id;
```

Nhiều người kỳ vọng `1` và `3`, nhưng câu trên **không trả hàng nào**:

- `2` trùng với phần tử 2 nên `2 NOT IN (...)` là `FALSE`.
- `1` và `3` không trùng 2 nhưng phép so với `NULL` là `UNKNOWN`; sau khi phủ định, điều kiện vẫn `UNKNOWN`.
- `WHERE` loại cả `FALSE` và `UNKNOWN`.

Nếu ý nghĩa là “lấy ID không có trong danh sách ID hợp lệ”, dùng `NOT EXISTS` với điều kiện so khớp rõ ràng:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::INTEGER)
)
SELECT x.id
FROM (VALUES (1), (2), (3)) AS x(id)
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_ids AS e
    WHERE e.id = x.id
)
ORDER BY x.id;
```

Kết quả: **1 và 3**. `NULL` trong bảng `excluded_ids` không tạo một so khớp bằng `=` nên không làm mất các ID khác.

Nếu cả khóa ở bảng ngoài cũng có thể `NULL`, cần định nghĩa xem hàng `NULL` bên ngoài có nên được giữ hay không; `NOT EXISTS` ở trên có thể giữ nó vì `NULL` không khớp `NULL` bằng `=`. Khi nghiệp vụ muốn so khớp cả các giá trị thiếu, có thể chọn điều kiện `IS NOT DISTINCT FROM` phù hợp.

## 11. `DISTINCT`, `GROUP BY` và `COUNT` nhìn `NULL` khác `UNIQUE`

Đây là điểm dễ gây ngạc nhiên: PostgreSQL mặc định cho phép nhiều `NULL` ở cột có `UNIQUE`, nhưng `SELECT DISTINCT` thường chỉ trả **một hàng `NULL`** khi chọn đúng cột đó. Khi nhóm, những hàng `NULL` cũng được gom vào **một nhóm**.

```sql
SELECT DISTINCT email
FROM customer_contacts
ORDER BY email NULLS LAST;
```

Kết quả gồm `'an@example.test'` và **một hàng `NULL`**, mặc dù bảng cơ sở có hai liên hệ thiếu email. `DISTINCT` loại những hàng trùng theo ngữ nghĩa tập kết quả, **không phải thực thi lại ràng buộc `UNIQUE` của bảng**.

### 11.1. Đếm số hàng khác đếm số giá trị có mặt

```sql
SELECT
    COUNT(*)              AS all_rows,
    COUNT(email)          AS nonnull_emails,
    COUNT(DISTINCT email) AS distinct_known_emails
FROM customer_contacts;
```

Với ba hàng của mục 3:

| all_rows | nonnull_emails | distinct_known_emails |
| ---: | ---: | ---: |
| 3 | 1 | 1 |

- `COUNT(*)` đếm **mọi hàng**.
- `COUNT(email)` đếm các hàng có `email` **không `NULL`**.
- `COUNT(DISTINCT email)` đếm các email khác nhau **không `NULL`**.

Nếu muốn đếm số tài khoản thiếu email, dùng:

```sql
SELECT COUNT(*) AS missing_email_count
FROM customer_contacts
WHERE email IS NULL;
```

Kết quả là **2**.

### 11.2. `GROUP BY` gộp các `NULL` thành một nhóm

```sql
SELECT email, COUNT(*) AS n
FROM customer_contacts
GROUP BY email
ORDER BY email NULLS LAST;
```

Kết quả có một nhóm `'an@example.test'` với `n = 1` và một nhóm `NULL` với `n = 2`. Cách phân nhóm này phục vụ **thống kê**, không có nghĩa hai hàng `NULL` đã vi phạm ràng buộc `UNIQUE` mặc định.

### 11.3. `ORDER BY` với `NULL`

Thứ tự mặc định của các hàng `NULL` khi sắp xếp **khác nhau giữa DBMS**. PostgreSQL hỗ trợ cú pháp rõ ràng:

```sql
SELECT contact_id, email
FROM customer_contacts
ORDER BY email ASC NULLS LAST, contact_id ASC;
```

Khi cần kết quả xác định để phân trang và so sánh, nên ghi rõ yêu cầu về vị trí `NULL`, rồi đối chiếu cú pháp trên sản phẩm thực tế. Không nên giả định mọi DBMS mặc định đặt `NULL` đầu hoặc cuối giống nhau.

## 12. Ràng buộc duy nhất và truy cập đồng thời

Trong hệ thống nhiều người dùng, quy tắc “email chỉ được cấp cho một người” cần được DBMS bảo vệ ngay cả khi hai yêu cầu gửi đến cùng lúc.

Một cách **không an toàn nếu chỉ dùng riêng lẻ**:

1. Request A chạy `SELECT` xem email đã tồn tại chưa → chưa thấy.
2. Request B chạy `SELECT` cùng email → cũng chưa thấy.
3. Cả hai cùng `INSERT` email đó.

Nếu không có ràng buộc duy nhất thích hợp, hai request có thể cùng ghi email trùng. Kiểm tra trước ở ứng dụng **không thay thế** `UNIQUE` vì có khoảng thời gian cạnh tranh (*race condition*).

### 12.1. Để DBMS làm trọng tài

Giả sử `customer_contacts.email` có `UNIQUE`:

```sql
-- PostgreSQL; minh họa lệnh INSERT đơn giản.
INSERT INTO customer_contacts(contact_id, email)
VALUES (10, 'binh@example.test');
```

Nếu hai giao dịch cố ghi cùng một email **không `NULL`**, ràng buộc duy nhất giúp DBMS kiểm soát kết quả; tùy thời điểm và cơ chế đồng thời, một giao dịch có thể phải chờ và/hoặc nhận lỗi khi xung đột được xác nhận. Ứng dụng cần xử lý lỗi này và quyết định phản hồi người dùng hoặc thử lại theo chính sách.

Nếu mục tiêu là “ghi nếu chưa có, nếu trùng thì bỏ qua”, PostgreSQL có thể dùng:

```sql
INSERT INTO customer_contacts(contact_id, email)
VALUES (11, 'an@example.test')
ON CONFLICT (email) DO NOTHING;
```

Do `'an@example.test'` đã tồn tại, PostgreSQL không chèn hàng mới. Nhưng với `NULL`, `UNIQUE` mặc định coi các `NULL` là khác nhau, nên **`ON CONFLICT (email) DO NOTHING` không tự từ chối một email `NULL` nữa**. Nếu cần at-most-one-NULL, phải thiết kế ràng buộc phù hợp, chẳng hạn `NULLS NOT DISTINCT` trong PostgreSQL 15+.

### 12.2. Không tự động thay `NULL` bằng giá trị giả

Đôi khi người học thay mọi email thiếu bằng `'unknown'` hoặc `''` để ép `UNIQUE` chỉ cho một giá trị. Điều này trộn lẫn **dữ liệu thiếu** với **giá trị thật** và thường tạo xung đột sai: hàng nghìn người không khai báo email không phải cùng sở hữu email `'unknown'`.

Để biểu đạt ràng buộc chính xác:

- Nếu email **bắt buộc**, dùng `NOT NULL`, kiểm tra hợp lệ và `UNIQUE`.
- Nếu email **tùy chọn và duy nhất khi có**, dùng `UNIQUE`/unique index phù hợp với cách DBMS xử lý `NULL`.
- Nếu nghiệp vụ **chỉ cho một hàng thiếu email trong một phạm vi**, dùng quy tắc duy nhất tương ứng (`NULLS NOT DISTINCT` hoặc chỉ mục có điều kiện).
- Nếu cần phân biệt **chưa cung cấp** với **không áp dụng**, bổ sung trạng thái hoặc mô hình dữ liệu có ngữ nghĩa rõ ràng, không gán chung một chuỗi giả.

## 13. Thiết kế khóa tùy chọn và chỉ mục theo nhu cầu truy vấn

Một hệ thống đăng ký học có hai loại định danh:

- `student_id`: mã nội bộ luôn có, duy nhất.
- `external_student_code`: mã ở hệ thống đối tác, có thể chưa được cấp.

Trong PostgreSQL:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    external_student_code TEXT UNIQUE,
    display_name TEXT NOT NULL,
    CONSTRAINT external_code_not_blank
        CHECK (
            external_student_code IS NULL
            OR btrim(external_student_code) <> ''
        )
);
```

Thiết kế này phản ánh:

1. Hàng có khóa nội bộ ổn định, không `NULL`.
2. Mã ngoài có thể thiếu, và nhiều học viên chưa có mã vẫn hợp lệ.
3. Một mã ngoài **có giá trị** chỉ gắn với tối đa một học viên theo so sánh do DBMS/collation áp dụng.
4. Nếu mã ngoài không `NULL`, không được là chuỗi toàn dấu cách theo `btrim`.

### 13.1. Chuẩn hóa trước khi kiểm tra duy nhất

Hãy cân nhắc ứng dụng nhận mã `'  AB-12  '` và `'AB-12'`. Nếu nghiệp vụ xem chúng là cùng một mã, `UNIQUE` trên cột gốc có thể không đủ theo phép so sánh mặc định. Các lựa chọn:

- Chuẩn hóa trước khi ghi, lưu giá trị canonical và ràng buộc nó.
- Tạo **unique expression index** phù hợp trong DBMS hỗ trợ.
- Chọn collation/kiểu dữ liệu hỗ trợ hành vi cần thiết, sau khi kiểm chứng.

Ví dụ PostgreSQL với yêu cầu không phân biệt chữ hoa/thường và khoảng trắng ở hai đầu:

```sql
CREATE TABLE partner_codes (
    id BIGINT PRIMARY KEY,
    external_code TEXT
);

CREATE UNIQUE INDEX ux_partner_code_normalized
ON partner_codes (lower(btrim(external_code)))
WHERE external_code IS NOT NULL;
```

Chỉ mục này khiến `' AB-12 '` và `'ab-12'` xung đột theo quy tắc biến đổi `lower(btrim(...))` của PostgreSQL và collation hiện hành. Nó **không tự tạo một quy tắc chuẩn hóa toàn bộ Unicode hay mọi chuẩn mã nghiệp vụ**. Ví dụ đơn giản này cũng không cấm `external_code = ''`; nếu chuỗi rỗng không hợp lệ, cần thêm kiểm tra phù hợp.

### 13.2. Chỉ mục và `NULL` trong dữ liệu lớn

Một hệ thống có nhiều hàng `NULL` nhưng hiếm khi tìm theo “chưa có mã” có thể cân nhắc chỉ mục một phần chỉ chứa giá trị đã biết trong PostgreSQL:

```sql
CREATE INDEX idx_students_external_present
ON students (external_student_code)
WHERE external_student_code IS NOT NULL;
```

Đây là ví dụ về **partial index để tối ưu truy cập**. Bảng `students` đã có `UNIQUE` trên `external_student_code`, nên trước khi tạo chỉ mục bổ sung phải kiểm tra chỉ mục tự phát sinh và kế hoạch thực thi; trong nhiều trường hợp chỉ mục mới **bị trùng lợi ích và tốn công duy trì**.

Việc có nhiều `NULL` có thể ảnh hưởng phân bố giá trị và ước lượng truy vấn; `EXPLAIN` và thống kê DBMS giúp xác định có nên tối ưu. Một chỉ mục không tự thay thế quy tắc dữ liệu “được phép có `NULL` hay không”.

## 14. Khi chuyển DBMS: một checklist về ngữ nghĩa `NULL`

Những vấn đề sau đặc biệt quan trọng nếu chuyển hệ thống từ PostgreSQL/MySQL sang SQL Server hoặc Oracle, hoặc ngược lại.

| Vấn đề cần kiểm chứng | Câu hỏi thực tế |
| --- | --- |
| **`UNIQUE` trên cột nullable** | DBMS mới có chấp nhận nhiều `NULL` không? Nếu không, cần filtered/partial unique index hay đổi ràng buộc? |
| **Khóa ghép chứa `NULL`** | Quy tắc “mỗi nhóm chỉ một giá trị thiếu” đang được thực hiện bằng cách nào? |
| **Chuỗi rỗng** | `''` có khác `NULL` không? Oracle có cách xử lý đặc biệt đối với chuỗi ký tự rỗng. |
| **Collation và chữ hoa/thường** | Hai email/mã `'Ab'` và `'ab'` có bị xem là trùng không? |
| **Khóa ngoại ghép** | `MATCH SIMPLE`/`MATCH FULL` có được hỗ trợ không? Cặp tham chiếu nửa vời xử lý ra sao? |
| **So sánh null-safe** | Sản phẩm dùng `IS NOT DISTINCT FROM`, `<=>` hay cú pháp khác? |
| **Chỉ mục có điều kiện** | Có partial/filtered index không; planner có dùng cho điều kiện truy vấn không? |
| **Mặc định khi bỏ cột lúc INSERT** | Có `DEFAULT` không; gửi `NULL` tường minh có khác với bỏ cột không? |
| **`COUNT`, `GROUP BY`, `ORDER BY`** | Nhóm/đếm `NULL` ra sao; vị trí sắp xếp `NULL` mặc định là gì? |
| **Driver và ORM** | API gửi giá trị thiếu thành SQL `NULL`, `DEFAULT` hay chuỗi rỗng? Có tự suy schema/kiểu không? |

### 14.1. `DEFAULT` không giống `NULL` tường minh

Ví dụ PostgreSQL:

```sql
CREATE TABLE order_status_examples (
    order_id BIGINT PRIMARY KEY,
    status TEXT DEFAULT 'pending'
);

INSERT INTO order_status_examples (order_id) VALUES (1);
INSERT INTO order_status_examples (order_id, status) VALUES (2, NULL);

SELECT order_id, status
FROM order_status_examples
ORDER BY order_id;
```

Kết quả: đơn 1 có trạng thái `pending`; đơn 2 có trạng thái SQL `NULL`. **Bỏ cột lúc chèn** (hoặc dùng từ khóa `DEFAULT`) khác với **chèn `NULL` tường minh**. Nếu trạng thái luôn bắt buộc, cần `NOT NULL` đồng thời có `DEFAULT` nếu muốn giá trị tự điền.

### 14.2. Không mang giả định về khóa từ hệ cũ sang hệ mới

Giả sử hệ cũ cho phép nhiều khách không có email trong bảng `UNIQUE(email)`, nhưng khi chuyển sang một DBMS xử lý `UNIQUE` nullable chỉ cho một `NULL`, quá trình tạo constraint hoặc chép dữ liệu sẽ thất bại. Hãy xác định lại **quy tắc nghiệp vụ** rồi chuyển thành cấu trúc phù hợp, thay vì xóa hàng `NULL` để thỏa ràng buộc một cách tùy tiện.

Ngược lại, nếu hệ cũ chỉ cho một mã thiếu nhưng hệ mới mặc định cho nhiều `NULL`, ứng dụng có thể **âm thầm chấp nhận nhiều bản ghi trước đây bị cấm**. Đây là vấn đề toàn vẹn dữ liệu, không chỉ khác biệt cú pháp.

## 15. Bài thực hành có dự đoán và kiểm chứng

Phần thực hành sử dụng **PostgreSQL 15+** nếu muốn chạy ví dụ `NULLS NOT DISTINCT`; những bài còn lại cũng dùng được trên nhiều phiên bản PostgreSQL trước đó. Nên chạy trên schema thực hành riêng để không trùng tên bảng đã tồn tại.

### Bài 1 — Tìm các hàng có `NULL`

Dùng bảng `customer_contacts` ở mục 3. Dự đoán số hàng của ba truy vấn:

```sql
SELECT contact_id FROM customer_contacts WHERE email = NULL;

SELECT contact_id FROM customer_contacts
WHERE email IS NULL ORDER BY contact_id;

SELECT contact_id FROM customer_contacts
WHERE email IS NOT NULL ORDER BY contact_id;
```

**Đáp án:** truy vấn đầu trả 0 hàng; truy vấn hai trả ID 2 và 3; truy vấn ba trả ID 1. Giải thích bằng logic `UNKNOWN`.

### Bài 2 — Thử `UNIQUE` với `NULL`

Thực hiện:

```sql
INSERT INTO customer_contacts (contact_id, email)
VALUES (5, NULL);
```

Trên PostgreSQL `UNIQUE` mặc định, lệnh thành công. Sau đó thử chèn email `'an@example.test'` với `contact_id` mới: DBMS từ chối trùng email. Hãy phân biệt **khóa chính** của hàng với **ràng buộc duy nhất** của thuộc tính email.

### Bài 3 — Khóa ghép và quy tắc “chỉ một giá trị thiếu”

Với bảng `tenant_records` ở mục 5, giải thích vì sao `(7,NULL)` có thể xuất hiện hai lần. Sau đó tạo `tenant_records_strict` và thử:

```sql
INSERT INTO tenant_records_strict
    (record_id, tenant_id, external_ref)
VALUES
    (1, 7, NULL),
    (2, 8, NULL);

-- Chạy riêng để thấy lỗi ở cặp (7, NULL):
-- INSERT INTO tenant_records_strict
--     (record_id, tenant_id, external_ref)
-- VALUES (3, 7, NULL);
```

**Đáp án:** hai hàng đầu hợp lệ vì tenant khác nhau; hàng thứ ba bị từ chối bởi `UNIQUE NULLS NOT DISTINCT`.

### Bài 4 — Kiểm tra khóa ngoại ghép

Với `shipments_simple` và `shipments_full`:

- Tại sao `('N', NULL)` có thể chèn vào `shipments_simple`?
- Vì sao cùng cặp đó bị từ chối ở `shipments_full`?
- `(NULL, NULL)` có được phép ở cả hai bảng không?
- Nếu `('N', 'WH-999')` không có trong bảng kho, cả hai chế độ xử lý thế nào?

**Đáp án:** `MATCH SIMPLE` bỏ qua kiểm tra tham chiếu khi ít nhất một thành phần `NULL`; `MATCH FULL` chỉ cho tất cả `NULL` hoặc tất cả có giá trị hợp lệ; cặp khóa không tồn tại bị từ chối khi đủ giá trị.

### Bài 5 — `CHECK` có đủ để cấm `NULL`?

Chạy:

```sql
INSERT INTO stock_checks(stock_id, quantity)
VALUES (5, NULL);

SELECT stock_id, quantity
FROM stock_checks WHERE stock_id = 5;
```

**Đáp án:** thành công trên PostgreSQL vì `CHECK (quantity > 0)` cho `UNKNOWN` với `NULL`. Để cấm giá trị thiếu, phải có `NOT NULL`.

### Bài 6 — Phân biệt `UNIQUE`, `DISTINCT` và `COUNT`

Từ ba hàng ban đầu của `customer_contacts`, dự đoán:

```sql
SELECT COUNT(*) AS a,
       COUNT(email) AS b,
       COUNT(DISTINCT email) AS c
FROM customer_contacts;
```

**Đáp án trên dữ liệu *ban đầu*, trước khi làm bài 2:** `a = 3`, `b = 1`, `c = 1`. Nếu đã chèn thêm `(5,NULL)` ở bài 2, `a = 4`, nhưng hai cột còn lại vẫn bằng 1. Đây là lý do bài tập phải nêu rõ trạng thái dữ liệu.

### Bài 7 — Lỗi `NOT IN` với `NULL`

Thực thi hai truy vấn ở mục 10, ghi kết quả và giải thích vì sao `NOT EXISTS` trả ID 1, 3 trong khi `NOT IN` trả 0 hàng. Sau đó thử loại bỏ `NULL` khỏi tập `excluded_ids` và dự đoán thay đổi.

**Đáp án:** khi tập con chỉ còn `(2)`, câu `NOT IN` cũng trả 1 và 3 vì không còn thành phần `NULL` làm điều kiện không thể xác định.

### Bài 8 — Thiết kế quy tắc nghiệp vụ có thể chuyển DBMS

Một nền tảng học tập có bảng học viên với:

- `student_id` bắt buộc, không trùng.
- `school_email` có thể chưa có, nhưng khi có phải duy nhất không phân biệt hoa/thường.
- `mentor_id` có thể chưa có và nếu có phải tham chiếu học viên tồn tại.
- `external_code` chỉ có giá trị khi đối tác cấp; trong mỗi tổ chức, mã có giá trị phải duy nhất.
- Mỗi học viên có `organization_id` bắt buộc.

Hãy đề xuất: PK/FK/`NOT NULL`/`UNIQUE` hoặc chỉ mục phù hợp, cách chuẩn hóa `school_email`, câu truy vấn phát hiện dữ liệu thiếu, và **điểm cần thay đổi** nếu từ PostgreSQL chuyển sang SQL Server.

**Gợi ý đánh giá:** câu trả lời cần tách rạch ròi “duy nhất khi có” với “bắt buộc có”, nói rõ cách so sánh email, không dùng chuỗi giả cho giá trị thiếu và giải thích sự khác nhau của filtered unique index SQL Server.

## 16. Nguyên tắc tổng hợp để thiết kế chính xác

1. **`NULL` không phải một giá trị bình thường.** Phép so sánh `= NULL` trả `UNKNOWN`; dùng `IS NULL` hoặc so sánh null-safe khi cần.
2. **Khóa chính luôn định danh bằng giá trị có mặt:** mọi cột trong `PRIMARY KEY` không được `NULL`.
3. **`UNIQUE` không đồng nghĩa `NOT NULL`.** Trên nhiều DBMS, `UNIQUE` nullable cho nhiều `NULL`, nhưng SQL Server có hành vi khác; PostgreSQL 15+ cung cấp `NULLS NOT DISTINCT` để lựa chọn quy tắc.
4. **Khóa ghép và khóa ngoại ghép cần quy định rõ xử lý thiếu một phần.** `MATCH SIMPLE` và `MATCH FULL` có ý nghĩa khác nhau; hãy kiểm tra tính năng thực tế của DBMS.
5. **`CHECK` với kết quả `UNKNOWN` có thể vẫn chấp nhận hàng.** Với trường bắt buộc, hãy khai báo `NOT NULL` tường minh.
6. **`SELECT DISTINCT`, `GROUP BY` và `COUNT` có ngữ nghĩa `NULL` khác cơ chế `UNIQUE`.** Không suy ra quy tắc lưu trữ từ biểu hiện khi thống kê.
7. **Tính toàn vẹn phải được bảo vệ trước các thao tác đồng thời.** Dùng constraint hoặc unique index phù hợp thay vì chỉ kiểm tra trùng trong mã ứng dụng.
8. **Chuyển DBMS phải kiểm thử trường hợp biên.** Hãy tạo dữ liệu thử cho `NULL`, chuỗi rỗng, khóa ghép, collation, FK và điều kiện lọc trước khi coi hai hệ tương đương.

Một thiết kế tốt không bắt đầu bằng câu hỏi “DBMS này cho bao nhiêu `NULL`?” mà bắt đầu bằng **quy tắc nghiệp vụ**: thuộc tính có bắt buộc không, giá trị thiếu mang ý nghĩa nào, khi có giá trị thì phải duy nhất trong phạm vi nào, và trường hợp thiếu có được tính như một bản ghi trùng hay không. Từ quy tắc đó, ta mới chọn **khóa, ràng buộc và cú pháp đúng với hệ quản trị đang dùng**.
