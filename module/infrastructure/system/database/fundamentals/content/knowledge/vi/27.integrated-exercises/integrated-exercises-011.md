# Phân quyền tài khoản ứng dụng và kiểm tra truy cập bị từ chối

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Phân biệt xác thực danh tính (authentication) với phân quyền truy cập (authorization).
2. Thiết kế nhóm role theo nguyên tắc quyền tối thiểu (least privilege), tách quyền sở hữu schema khỏi tài khoản ứng dụng dùng khi chạy.
3. Cấp và thu hồi quyền ở các phạm vi database, schema, table, sequence và function.
4. Cấu hình default privileges để các bảng và đối tượng mới cũng nhận đúng quyền.
5. Kiểm tra cả thao tác được phép và thao tác phải bị từ chối bằng tài khoản/role ứng dụng.
6. Đọc lỗi permission denied, SQLSTATE và xác định nguyên nhân nằm ở lớp quyền nào.
7. Nhận diện các rủi ro từ quyền PUBLIC, role có đặc quyền cao, quyền sở hữu đối tượng và Row-Level Security.

Bài thuộc chương **Thực hành tổng hợp** của module DATABASE_FUNDAMENTALS. Một ứng dụng kết nối được tới database chưa có nghĩa là nó được phép đọc hoặc thay đổi mọi dữ liệu. Quyền truy cập cần được cấp theo công việc thực tế của từng thành phần, có thể kiểm tra và thu hồi khi vai trò thay đổi.

Các ví dụ sử dụng PostgreSQL. Hãy chạy trong database thử nghiệm do người học quản lý, với tên database và đối tượng được điều chỉnh theo môi trường. Không đưa mật khẩu thật vào mã nguồn, file migration hoặc lịch sử lệnh.

## 1. Tình huống và yêu cầu nghiệp vụ

Một ứng dụng bán hàng có database **shop_db**, schema **app** và các bảng:

- **app.customer**: thông tin khách hàng.
- **app.sales_order**: đơn hàng.
- **app.order_item**: các dòng hàng trong đơn.
- **app.payment**: các lần thanh toán.

Ứng dụng có hai thành phần:

1. **Ứng dụng giao dịch:** đọc dữ liệu cần thiết, tạo đơn, cập nhật trạng thái đơn và ghi nhận thanh toán.
2. **Ứng dụng báo cáo:** chỉ đọc dữ liệu để tổng hợp, không được sửa hoặc xóa.

Nhóm phát triển cũng cần một role sở hữu đối tượng để quản lý schema và chạy migration. Tài khoản ứng dụng lúc runtime không được tự tạo bảng, thay đổi schema, tạo role hay quản trị database.

### 1.1. Ma trận quyền mong muốn

| Chủ thể | Đọc bảng | Ghi dữ liệu | Tạo/đổi cấu trúc | Quản trị role/database |
| --- | --- | --- | --- | --- |
| app_owner | Có | Có | Có, vì sở hữu đối tượng | Không cấp quyền đăng nhập runtime |
| app_writer | Có | INSERT/UPDATE theo phạm vi được cấp | Không | Không |
| app_status_updater | Đọc theo quyền được cấp riêng | Chỉ UPDATE cột status của sales_order | Không | Không |
| app_reader | Có | Không | Không | Không |
| app_runtime | Thông qua app_writer | Thông qua app_writer | Không | Không |
| app_reporting | Thông qua app_reader | Không | Không | Không |

Đây là mô hình đơn giản để thực hành. Ở hệ thống thực tế, có thể tách thêm role chỉ được ghi một số bảng hoặc chỉ được cập nhật một số cột, như app_status_updater.

## 2. Authentication khác authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication – xác thực:** ai đang kết nối? Ví dụ xác minh username/password, chứng chỉ client hoặc danh tính từ cơ chế xác thực bên ngoài.
- **Authorization – phân quyền:** danh tính đã xác thực được phép làm gì? Ví dụ được kết nối database, truy cập schema, đọc bảng hay cập nhật hàng.

Một kết nối có thể xác thực thành công nhưng vẫn nhận lỗi permission denied khi truy cập đối tượng. Ngược lại, một role có quyền trên bảng nhưng không thể đăng nhập thì cũng không thể tự tạo kết nối.

Trong PostgreSQL, role có thuộc tính LOGIN có thể được dùng để đăng nhập. Role NOLOGIN thường được dùng làm nhóm quyền hoặc chủ sở hữu đối tượng. Mật khẩu, chứng chỉ và cấu hình xác thực kết nối được quản lý riêng với các lệnh GRANT trên bảng.

### 2.1. Nguyên tắc least privilege

Chỉ cấp quyền tối thiểu cần cho một công việc:

- Ứng dụng runtime không nên là superuser.
- Không cấp CREATEDB, CREATEROLE, REPLICATION hoặc BYPASSRLS cho tài khoản ứng dụng thông thường.
- Không dùng role sở hữu bảng làm tài khoản kết nối của ứng dụng.
- Không cấp ALL PRIVILEGES trên toàn database nếu ứng dụng chỉ cần một vài thao tác.
- Không cấp quyền CREATE trên schema cho runtime nếu không có yêu cầu rõ ràng.
- Tách role đọc báo cáo khỏi role giao dịch để giảm hậu quả khi tài khoản bị lộ.

Least privilege cần được xem xét cả theo đối tượng, thao tác và phạm vi dữ liệu. Quyền UPDATE toàn bảng cho phép cập nhật mọi cột mà role được cấp quyền; nếu chỉ cần cập nhật một số cột, có thể cấp quyền theo cột.

## 3. Thiết kế role cho ứng dụng

PostgreSQL dùng role cho cả người đăng nhập và nhóm quyền. Có thể tạo nhóm role NOLOGIN, rồi cấp nhóm đó cho các tài khoản LOGIN.

Ví dụ dưới đây cần được chạy bởi quản trị viên database hoặc role có quyền tạo role:

```sql
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_status_updater NOLOGIN;

CREATE ROLE app_runtime LOGIN;
CREATE ROLE app_reporting LOGIN;

GRANT app_writer TO app_runtime;
GRANT app_reader TO app_reporting;
```

Ý nghĩa:

- app_owner sẽ sở hữu schema và các bảng.
- app_reader gom quyền đọc.
- app_writer gom quyền đọc và ghi dữ liệu giao dịch.
- app_runtime là danh tính kết nối của dịch vụ ứng dụng.
- app_reporting là danh tính kết nối của dịch vụ báo cáo.

Với cấu hình role membership mặc định cho phép kế thừa quyền, tài khoản thành viên sử dụng được quyền của nhóm. Quyền INHERIT, khả năng SET ROLE và các tùy chọn membership có thể được cấu hình khác nhau theo phiên bản PostgreSQL; cần kiểm tra nếu hệ thống chủ động thay đổi các thuộc tính đó.

Hai role LOGIN ở ví dụ chưa cấu hình mật khẩu. Trong môi trường triển khai, hãy cấu hình phương thức xác thực qua secret manager, chứng chỉ hoặc cơ chế được tổ chức phê duyệt. Không dùng mật khẩu minh họa hoặc ghi secret vào Git.

### 3.1. Tạo schema với role sở hữu riêng

Giả sử database shop_db đã tồn tại. Quản trị viên tạo schema và giao quyền sở hữu cho role không đăng nhập:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;
```

Role runtime cần quyền CONNECT trên database và USAGE trên schema để truy cập đối tượng trong schema. USAGE trên schema không tự cấp quyền SELECT hoặc INSERT trên bảng.

```sql
GRANT CONNECT ON DATABASE shop_db
TO app_runtime, app_reporting;

GRANT USAGE ON SCHEMA app
TO app_reader, app_writer;
```

Nếu ứng dụng không cần tạo đối tượng, không cấp CREATE ON SCHEMA app cho runtime. Quyền tạo bảng nên thuộc về role sở hữu hoặc role migration được kiểm soát.

## 4. Cấp quyền trên bảng và sequence

### 4.1. Cấp quyền đọc

Role báo cáo chỉ cần SELECT:

```sql
GRANT SELECT ON ALL TABLES IN SCHEMA app
TO app_reader;
```

### 4.2. Cấp quyền giao dịch

Role ghi cần các thao tác phù hợp với chức năng:

```sql
GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA app
TO app_writer;
```

Không phải ứng dụng nào cũng cần đủ bốn quyền. Nếu một dịch vụ chỉ tạo đơn và không được xóa, hãy bỏ DELETE; nếu một bảng chỉ được đọc, cấp SELECT riêng cho bảng đó thay vì cấp quyền ghi toàn schema.

### 4.3. Sequence và cột sinh tự động

Với cột dùng sequence như serial hoặc sequence được gọi trực tiếp, thao tác tạo giá trị có thể cần quyền trên sequence. Ví dụ:

```sql
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

USAGE cho phép dùng sequence qua các thao tác như nextval; SELECT cho phép đọc trạng thái sequence trong những trường hợp cần thiết. Chỉ cấp quyền phù hợp với cách ứng dụng dùng sequence. Với cột IDENTITY, quyền trên sequence nội bộ có chi tiết riêng theo PostgreSQL; hãy thử bằng đúng câu INSERT và phiên bản triển khai thay vì mặc định rằng mọi loại cột sinh tự động cần cùng một tập quyền.

### 4.4. Quyền theo cột

Nếu một nhóm chỉ được cập nhật trạng thái đơn hàng, có thể giới hạn quyền UPDATE ở cột:

```sql
GRANT USAGE ON SCHEMA app TO app_status_updater;

GRANT SELECT (order_id, status)
ON app.sales_order
TO app_status_updater;

GRANT UPDATE (status)
ON app.sales_order
TO app_status_updater;
```

Đây là role riêng, không được cấp membership app_writer và không nhận UPDATE toàn bảng. Nếu một role đã được cấp UPDATE trên toàn bảng, quyền cột hẹp hơn không làm mất quyền rộng đã có. Muốn giới hạn thật sự, phải tránh cấp UPDATE toàn bảng hoặc thu hồi quyền UPDATE rộng trước khi cấp quyền theo cột.

## 5. Default privileges cho bảng tạo mới

Một lỗi vận hành thường gặp: các bảng hiện tại đã được cấp quyền nhưng bảng mới do migration tạo ra không tự động có cùng quyền.

GRANT ON ALL TABLES IN SCHEMA chỉ áp dụng cho những bảng đã tồn tại tại thời điểm chạy. Để các đối tượng tương lai nhận quyền mặc định, dùng ALTER DEFAULT PRIVILEGES.

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE
ON TABLES TO app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
```

Điểm quan trọng: default privileges áp dụng cho đối tượng được tạo bởi role chỉ định (app_owner). Nếu migration tạo bảng bằng một role khác, các quyền mặc định ở trên không tự áp dụng. Quy trình migration phải tạo đối tượng với đúng owner/role hoặc cấu hình default privileges cho role thực sự tạo đối tượng. Lệnh này cần được chạy bởi app_owner, role có quyền phù hợp để quản lý default privileges của app_owner hoặc superuser.

Có thể kiểm tra người sở hữu bảng:

```sql
SELECT
    schemaname,
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'app'
ORDER BY tablename;
```

Nếu bảng được tạo bởi một tài khoản migration thay vì app_owner, hãy xác nhận lại quyền sở hữu và default privileges trước khi đưa ứng dụng vào sử dụng.

## 6. Kiểm soát quyền PUBLIC và quyền thực thi function

PUBLIC là nhóm đặc biệt bao gồm mọi role. Một quyền cấp cho PUBLIC có thể áp dụng cho cả role ứng dụng mới tạo sau này.

Không nên giả định mọi database/schema đều có cùng quyền mặc định giữa các phiên bản PostgreSQL. Hãy kiểm tra quyền thực tế của môi trường. Nếu không có yêu cầu cho người dùng chung tạo object trong schema public, có thể cân nhắc thu hồi quyền CREATE:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Chỉ chạy lệnh này sau khi xác nhận ứng dụng, migration và công cụ triển khai không phụ thuộc vào quyền CREATE trên schema public. Nó không tự xóa đối tượng hiện có và không thay thế việc kiểm tra quyền ở schema app.

Trong PostgreSQL, function thường có quyền EXECUTE cho PUBLIC theo mặc định nếu không thay đổi default privileges. Có thể thu hồi quyền thực thi công khai trong schema ứng dụng:

```sql
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

Sau đó cấp EXECUTE cho đúng role nếu function được thiết kế để ứng dụng gọi:

```sql
GRANT EXECUTE ON FUNCTION app.calculate_order_total(BIGINT)
TO app_writer;
```

Tên hàm và kiểu tham số trong ví dụ phải khớp function thực tế. PostgreSQL phân biệt overload theo chữ ký tham số; cấp quyền cho một chữ ký không tự cấp cho mọi overload.

## 7. Thu hồi quyền khi vai trò thay đổi

Khi ứng dụng không còn cần quyền ghi, cần thu hồi cả quyền trực tiếp lẫn quyền thông qua membership. Nếu quyền đã được cấp qua default privileges, cũng cần thu hồi cấu hình mặc định để các bảng tạo sau không nhận lại quyền đó.

Nếu một role từng được cấp quyền xóa trong cấu hình cũ, có thể thu hồi grant đó như sau:

```sql
REVOKE DELETE ON ALL TABLES IN SCHEMA app
FROM app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
REVOKE DELETE ON TABLES FROM app_writer;
```

Ví dụ thu hồi membership ghi khỏi tài khoản runtime:

```sql
REVOKE app_writer FROM app_runtime;
```

Nếu tài khoản vẫn nhận quyền từ một role khác hoặc từ PUBLIC, thao tác trên chưa chắc loại bỏ được quyền hiệu lực. Cần kiểm tra toàn bộ đường cấp quyền.

Một số điểm cần nhớ:

- REVOKE loại bỏ grant tương ứng; nó không nhất thiết thu hồi quyền mà role nhận qua membership khác.
- Quyền sở hữu đối tượng không giống quyền được cấp bằng GRANT. Owner có quyền quản lý đối tượng và có thể cấp quyền cho người khác.
- Superuser có thể vượt qua nhiều kiểm tra quyền thông thường.
- Không dùng DROP OWNED hoặc xóa role chỉ để thử nghiệm quyền; các thao tác đó có thể ảnh hưởng nhiều đối tượng hơn dự kiến.

## 8. Thực hành: tạo cấu trúc thử nghiệm và phân quyền

Thực hiện trong database thử nghiệm. Giả sử các role ở phần 3 và schema ở phần 3.1 đã được tạo.

### Bước 1 — Tạo bảng bằng owner

Quản trị viên hoặc migration role có quyền phù hợp chuyển sang role sở hữu trước khi tạo bảng:

```sql
SET ROLE app_owner;

CREATE TABLE app.customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE app.sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES app.customer(customer_id),
    status TEXT NOT NULL
);

RESET ROLE;
```

SET ROLE yêu cầu phiên hiện tại có quyền chuyển sang role đích. Trong thực tế, migration nên chạy bằng danh tính chuyên biệt và có quy trình phê duyệt; không cấp membership app_owner cho runtime chỉ để thuận tiện.

### Bước 2 — Cấp quyền cho các nhóm

```sql
GRANT USAGE ON SCHEMA app TO app_reader, app_writer;

GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader;

GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA app TO app_writer;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

Trong ví dụ này app_writer không có DELETE. Đó là một quyết định có chủ đích: ứng dụng giao dịch có thể tạo và cập nhật nhưng không được xóa hồ sơ. Nếu nghiệp vụ cần xóa, phải bổ sung quyền đúng phạm vi và đánh giá quy trình audit/retention.

### Bước 3 — Kiểm tra quyền hiệu lực

PostgreSQL cung cấp các hàm kiểm tra privilege:

```sql
SELECT
    has_database_privilege(
        'app_runtime', 'shop_db', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_runtime', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_runtime', 'app.customer', 'SELECT'
    ) AS can_read_customer,
    has_table_privilege(
        'app_runtime', 'app.customer', 'INSERT'
    ) AS can_insert_customer,
    has_table_privilege(
        'app_runtime', 'app.customer', 'DELETE'
    ) AS can_delete_customer;
```

Kết quả dự kiến trong cấu hình ví dụ: can_connect, can_use_schema, can_read_customer và can_insert_customer là true; can_delete_customer là false. Kết quả thực tế còn phụ thuộc quyền trực tiếp, membership, PUBLIC, owner và các thiết lập khác.

Kiểm tra thuộc tính role:

```sql
SELECT
    rolname,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolreplication,
    rolbypassrls
FROM pg_roles
WHERE rolname IN (
    'app_owner',
    'app_reader',
    'app_writer',
    'app_status_updater',
    'app_runtime',
    'app_reporting'
)
ORDER BY rolname;
```

Các role runtime thông thường không nên có đặc quyền superuser, tạo database, tạo role, replication hoặc bypass RLS.

## 9. Kiểm tra truy cập được phép và bị từ chối

Kiểm tra quyền phải thực hiện bằng danh tính ứng dụng hoặc role hiệu lực tương đương. Không chạy phép thử trong phiên superuser: superuser vượt qua kiểm tra quyền và làm sai kết quả. Nếu dùng SET LOCAL ROLE, phiên hiện tại phải được phép chuyển sang role đó; tốt nhất kiểm tra lại bằng kết nối mới của app_reporting hoặc app_runtime.

### 9.1. Kiểm tra role báo cáo chỉ đọc

Mở transaction và chuyển sang role báo cáo. Ví dụ SET LOCAL ROLE giả định phiên kiểm thử là một role không phải superuser nhưng được phép chuyển sang app_reporting. Cách sát với production nhất là kết nối trực tiếp bằng app_reporting và bỏ dòng SET LOCAL ROLE:

```sql
BEGIN;
SET LOCAL ROLE app_reporting;

SELECT COUNT(*) FROM app.customer;
```

Truy vấn SELECT phải thành công nếu schema và quyền bảng được cấp đúng.

Thử thao tác ghi trong một savepoint:

```sql
SAVEPOINT before_denied_insert;

INSERT INTO app.customer (full_name, email)
VALUES ('Khach hang thu nghiem', 'denied@example.invalid');
-- Kết quả mong đợi: ERROR: permission denied for table customer

ROLLBACK TO SAVEPOINT before_denied_insert;
COMMIT;
```

Lệnh INSERT phải bị từ chối. Khi chạy trong psql hoặc công cụ SQL, hãy bảo đảm client tiếp tục xử lý sau lỗi để thực hiện ROLLBACK TO SAVEPOINT; nếu client tự dừng toàn bộ script, chạy bước rollback trong cùng phiên trước khi kết thúc transaction.

### 9.2. Kiểm tra runtime không được tạo bảng

Role runtime chỉ có quyền sử dụng schema và thao tác trên bảng được cấp. Nó không có quyền CREATE:

```sql
BEGIN;
SET LOCAL ROLE app_runtime;

SAVEPOINT before_denied_ddl;

CREATE TABLE app.permission_probe (
    id INTEGER
);
-- Kết quả mong đợi: ERROR: permission denied for schema app

ROLLBACK TO SAVEPOINT before_denied_ddl;
COMMIT;
```

Nếu câu lệnh CREATE TABLE thành công, hãy kiểm tra quyền CREATE trực tiếp, quyền nhận qua membership và quyền PUBLIC trên schema. Không để lại bảng thử nghiệm trong schema ứng dụng.

### 9.3. Kiểm tra quyền được cấp cho runtime

```sql
BEGIN;
SET LOCAL ROLE app_runtime;

SELECT COUNT(*) FROM app.customer;

INSERT INTO app.customer (full_name, email)
VALUES ('Khach hang thu nghiem', 'test@example.invalid')
RETURNING customer_id;

ROLLBACK;
```

SELECT và INSERT dự kiến thành công nếu role đã nhận đúng quyền. Transaction được rollback để không giữ dữ liệu thử nghiệm.

Nếu muốn kiểm tra đăng nhập thật, hãy tạo kết nối mới bằng app_runtime hoặc app_reporting thông qua cấu hình xác thực đã thiết lập. SET ROLE kiểm tra authorization trong phiên hiện tại; nó không kiểm tra password, chứng chỉ, pg_hba.conf, DNS hoặc kết nối mạng của ứng dụng.

## 10. Đọc lỗi permission denied

Khi thao tác bị từ chối, hãy xác định lớp quyền còn thiếu thay vì cấp thêm quyền rộng ngay lập tức.

| Thông báo thường gặp | Nguyên nhân cần kiểm tra |
| --- | --- |
| permission denied for database shop_db | Thiếu CONNECT hoặc database bị giới hạn kết nối. |
| permission denied for schema app | Thiếu USAGE để truy cập đối tượng hoặc thiếu CREATE khi tạo object. |
| permission denied for table customer | Thiếu quyền SELECT/INSERT/UPDATE/DELETE tương ứng. |
| permission denied for sequence ... | Thiếu quyền cần thiết trên sequence được gọi. |
| permission denied for function ... | Thiếu EXECUTE trên function cụ thể. |
| must be owner of ... | Thao tác yêu cầu owner hoặc role có quyền quản trị đối tượng. |
| permission denied to set role ... | Phiên hiện tại không có membership/quyền SET ROLE phù hợp. |

Lỗi thiếu quyền thường có SQLSTATE 42501 (insufficient_privilege). Phân biệt lỗi này với:

- 42P01 — undefined_table: bảng không tồn tại hoặc tên/schema không đúng.
- 3F000 — invalid_schema_name: schema không tồn tại.
- 28P01 — invalid_password: lỗi xác thực mật khẩu.
- Lỗi kết nối mạng hoặc server không sẵn sàng: không phải lỗi GRANT trên bảng.

Khi điều tra, kiểm tra theo thứ tự:

1. Ứng dụng đã kết nối đúng database và đúng role chưa?
2. Role có CONNECT trên database không?
3. Role có USAGE trên schema không?
4. Role có privilege trên đúng object và đúng thao tác không?
5. Quyền có đến từ membership, PUBLIC hoặc owner không?
6. Có default privileges cho các object mới chưa?
7. Có policy RLS hoặc function security context ảnh hưởng kết quả không?

## 11. Quyền theo hàng với Row-Level Security

Quyền ở cấp bảng chỉ trả lời role có được phép truy cập bảng hay không. Nếu nhiều khách hàng/tenant dùng chung một bảng và mỗi tenant chỉ được xem hàng của mình, cần thêm kiểm soát ở cấp hàng.

PostgreSQL hỗ trợ **Row-Level Security (RLS)**. Các lệnh bật RLS và tạo policy cần được chạy bởi role sở hữu bảng hoặc role có quyền quản trị phù hợp:

```sql
ALTER TABLE app.customer ENABLE ROW LEVEL SECURITY;
```

Khi bật RLS, policy xác định hàng nào được phép đọc hoặc thay đổi. Nếu không có policy áp dụng, PostgreSQL dùng hành vi mặc định từ chối hàng đối với role chịu RLS.

Ví dụ khái niệm về policy tenant:

```sql
CREATE POLICY customer_tenant_policy
ON app.customer
TO app_runtime
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
)
WITH CHECK (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
);
```

Đây là ví dụ minh họa điều kiện lọc; bảng cần có cột tenant_id và kiểu dữ liệu tương thích. USING giới hạn hàng được đọc/cập nhật/xóa; WITH CHECK giới hạn hàng được tạo hoặc sau cập nhật.

**Ranh giới tin cậy rất quan trọng:** custom setting như app.tenant_id có thể được session đặt. Nếu người dùng cuối có thể gửi SQL tùy ý bằng cùng database role, họ có thể tự đổi setting và giả mạo tenant. Chỉ dùng cách truyền tenant context này khi một lớp ứng dụng đáng tin cậy kiểm soát câu lệnh, kết nối và context; với mô hình đe dọa cao, cần thiết kế danh tính tenant không thể tự giả mạo hoặc cô lập bằng role/connection phù hợp.

Table owner thường có thể bỏ qua RLS trừ khi bật FORCE ROW LEVEL SECURITY; superuser và role có BYPASSRLS cũng bỏ qua RLS. Vì vậy tài khoản runtime không nên là owner và không được có BYPASSRLS.

## 12. Function có quyền cao và SECURITY DEFINER

Function có thể chạy với quyền của người gọi (SECURITY INVOKER, mặc định) hoặc quyền của owner (SECURITY DEFINER). SECURITY DEFINER hữu ích khi cần cho phép một thao tác hẹp mà không cấp trực tiếp toàn bộ quyền trên bảng.

Tuy nhiên, function kiểu này cần được thiết kế cẩn thận:

- Đặt search_path an toàn để tránh object shadowing.
- Dùng schema-qualified name cho bảng và function nhạy cảm.
- Kiểm tra và xác thực tham số.
- Chỉ cấp EXECUTE cho role cần dùng.
- Không cho người dùng không tin cậy sửa function hoặc schema mà function tra cứu.
- Tránh dynamic SQL ghép chuỗi từ input không được kiểm soát.

Không chuyển function thành SECURITY DEFINER chỉ để làm biến mất lỗi permission denied. Hãy hiểu thao tác nào cần được ủy quyền và giới hạn đúng phạm vi.

## 13. Kiểm tra quyền định kỳ

Quyền ứng dụng thay đổi theo chức năng và vòng đời triển khai. Nên có quy trình rà soát:

- Danh sách role LOGIN đang hoạt động và chủ sở hữu của chúng.
- Membership giữa role đăng nhập và role nhóm.
- Role có đặc quyền cao hoặc thuộc tính bất thường.
- Quyền trực tiếp trên database, schema, bảng, sequence và function.
- Quyền PUBLIC và default privileges.
- Đối tượng mới sau mỗi migration.
- Quyền còn lại của tài khoản cũ hoặc dịch vụ đã ngừng.
- Kết quả kiểm tra truy cập được phép và truy cập bị từ chối.

Có thể xem quyền bảng mà role có thể thấy qua information_schema:

```sql
SELECT
    grantee,
    table_schema,
    table_name,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'app'
ORDER BY grantee, table_name, privilege_type;
```

View này hữu ích để rà soát nhưng không thay thế kiểm tra quyền hiệu lực. Membership, owner, PUBLIC và các lớp quyền khác có thể ảnh hưởng kết quả. Các hàm has_database_privilege, has_schema_privilege, has_table_privilege và has_sequence_privilege giúp kiểm tra quyền hiệu lực cụ thể.

## 14. Bài thực hành tổng hợp

Hãy thực hiện theo thứ tự trong database thử nghiệm:

1. Tạo role owner, reader, writer và hai role LOGIN cho runtime/reporting.
2. Tạo schema app do app_owner sở hữu.
3. Tạo hai bảng customer và sales_order bằng role owner.
4. Cấp CONNECT, USAGE, SELECT và quyền ghi theo ma trận ở phần 1.
5. Cấu hình default privileges cho đối tượng do app_owner tạo.
6. Kiểm tra app_reporting đọc được customer nhưng không INSERT được.
7. Kiểm tra app_runtime đọc/ghi được nhưng không CREATE TABLE hoặc DELETE nếu quyền DELETE chưa cấp.
8. Kiểm tra quyền hiệu lực bằng các hàm has_*_privilege.
9. Thu hồi membership app_writer khỏi app_runtime, sau đó chạy lại phép thử INSERT và xác nhận bị từ chối.
10. Ghi lại SQLSTATE, role đang thử, object, thao tác, kết quả mong đợi và kết quả thực tế.

Mẫu bảng ghi kết quả:

| Role thử nghiệm | Đối tượng | Thao tác | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- | --- | --- |
| app_reporting | app.customer | SELECT | Cho phép | ... |
| app_reporting | app.customer | INSERT | Từ chối | ... |
| app_runtime | app.customer | INSERT | Cho phép khi còn app_writer | ... |
| app_runtime | app.customer | DELETE | Từ chối trong cấu hình ví dụ | ... |
| app_runtime | schema app | CREATE TABLE | Từ chối | ... |

Không ghi mật khẩu, token hoặc dữ liệu khách hàng thật vào báo cáo thực hành.

## 15. Những lỗi thường gặp

**Lỗi 1 — Dùng một tài khoản superuser cho ứng dụng.**  
Ứng dụng có thể vượt qua gần như mọi kiểm soát quyền; một lỗi SQL hoặc tài khoản bị lộ có phạm vi ảnh hưởng rất lớn.

**Lỗi 2 — Cấp quyền bảng nhưng quên quyền schema.**  
Role cần USAGE trên schema để truy cập đối tượng trong schema đó.

**Lỗi 3 — Nghĩ USAGE trên schema đã cho phép SELECT bảng.**  
USAGE chỉ cho phép tra cứu/đi qua schema; quyền trên bảng vẫn cần cấp riêng.

**Lỗi 4 — Chỉ GRANT ON ALL TABLES rồi nghĩ bảng tương lai tự có quyền.**  
Lệnh đó chỉ áp dụng cho bảng đang tồn tại; cần ALTER DEFAULT PRIVILEGES theo đúng role tạo object.

**Lỗi 5 — Cấp quyền default privileges cho sai role.**  
Default privileges gắn với role tạo đối tượng; migration tạo bảng bằng role khác sẽ không nhận cấu hình của app_owner.

**Lỗi 6 — Quên sequence khi dùng serial hoặc nextval.**  
INSERT có thể thất bại dù đã có quyền bảng; kiểm tra quyền sequence theo cách sinh khóa đang sử dụng.

**Lỗi 7 — Nghĩ REVOKE một grant là loại bỏ mọi quyền.**  
Role có thể vẫn nhận quyền qua membership, PUBLIC, owner hoặc grant khác.

**Lỗi 8 — Kiểm tra bằng superuser.**  
Superuser không phản ánh quyền thực tế của tài khoản ứng dụng; phải thử bằng role hiệu lực phù hợp.

**Lỗi 9 — Nghĩ SET ROLE kiểm tra được đăng nhập.**  
SET ROLE chỉ chuyển ngữ cảnh quyền trong phiên hiện tại, không kiểm tra password, chứng chỉ hoặc cấu hình kết nối.

**Lỗi 10 — Dùng RLS với tenant context mà người gọi có thể tự sửa.**  
Nếu người dùng có thể tự đặt tenant_id, policy dựa trên setting đó không tạo ranh giới tin cậy.

## 16. Bài tập tự kiểm tra

**Câu 1.** Authentication và authorization khác nhau như thế nào?

*Gợi ý đáp án:* Authentication xác minh danh tính; authorization xác định danh tính đó được phép thực hiện thao tác nào.

**Câu 2.** Vì sao nên dùng role NOLOGIN làm nhóm quyền?

*Gợi ý đáp án:* Có thể gom quyền theo chức năng, cấp nhóm cho nhiều tài khoản và thu hồi tập quyền nhất quán.

**Câu 3.** CONNECT, USAGE trên schema và SELECT trên bảng khác nhau như thế nào?

*Gợi ý đáp án:* CONNECT cho phép kết nối database; USAGE cho phép truy cập tên đối tượng trong schema; SELECT cho phép đọc dữ liệu bảng.

**Câu 4.** Vì sao default privileges phải gắn với role tạo đối tượng?

*Gợi ý đáp án:* PostgreSQL áp dụng default privileges theo role tạo object; cấu hình cho role A không tự áp dụng khi role B tạo bảng.

**Câu 5.** Vì sao quyền trên sequence có thể cần thiết khi INSERT?

*Gợi ý đáp án:* Cột sinh khóa bằng sequence có thể gọi nextval; role cần quyền sequence tương ứng.

**Câu 6.** PUBLIC có ý nghĩa gì trong PostgreSQL?

*Gợi ý đáp án:* Đây là nhóm đặc biệt bao gồm mọi role; quyền cấp cho PUBLIC có thể áp dụng cho cả role tạo sau này.

**Câu 7.** Vì sao tài khoản runtime không nên sở hữu bảng?

*Gợi ý đáp án:* Owner có quyền quản lý đối tượng và có thể cấp quyền; tách owner khỏi runtime giảm khả năng thay đổi schema ngoài quy trình.

**Câu 8.** SQLSTATE 42501 thường biểu thị lỗi gì?

*Gợi ý đáp án:* insufficient_privilege, tức role không có quyền thực hiện thao tác.

**Câu 9.** Vì sao SET ROLE không đủ để kiểm tra authentication?

*Gợi ý đáp án:* Nó chỉ chuyển ngữ cảnh quyền trong phiên hiện tại, không tạo kết nối mới hay kiểm tra thông tin xác thực.

**Câu 10.** Khi nào cần RLS ngoài quyền ở cấp bảng?

*Gợi ý đáp án:* Khi nhiều người dùng/tenant cùng truy cập một bảng nhưng mỗi danh tính chỉ được xem hoặc thay đổi một tập hàng cụ thể.

## Tổng kết

Phân quyền ứng dụng cần tách xác thực khỏi quyền thao tác và bắt đầu từ ma trận quyền theo chức năng. Dùng role NOLOGIN để gom quyền, role LOGIN cho kết nối, role owner riêng để sở hữu đối tượng và cấp đúng CONNECT, USAGE, quyền bảng, sequence hoặc function cần thiết. Default privileges phải được cấu hình cho đúng role tạo đối tượng; quyền PUBLIC, membership và quyền sở hữu đều cần được rà soát.

Kiểm thử phân quyền phải chứng minh cả thao tác được phép lẫn thao tác bị từ chối bằng đúng role ứng dụng. Lỗi permission denied là bằng chứng hữu ích khi nó khớp với chính sách mong muốn; hãy ghi nhận SQLSTATE, role, đối tượng và thao tác để truy vết. Với dữ liệu nhiều tenant, quyền bảng có thể chưa đủ và cần RLS cùng một cơ chế nhận diện tenant đáng tin cậy.
