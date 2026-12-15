# Tài khoản, vai trò và nguyên tắc cấp quyền tối thiểu

> **Chương:** Bảo mật dữ liệu  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL. Mô hình tài khoản và cú pháp quyền của các DBMS khác có thể khác.

Một ứng dụng thường có nhiều thành phần cần truy cập database: API đọc/ghi nghiệp vụ, dịch vụ báo cáo, tiến trình chạy nền, công cụ migration và người quản trị. Nếu tất cả cùng đăng nhập bằng một tài khoản có quyền cao, một lỗi trong ứng dụng hoặc một thông tin xác thực bị lộ có thể làm ảnh hưởng đến toàn bộ dữ liệu và cấu hình hệ thống.

**Tài khoản đăng nhập, vai trò và quyền** giúp phân chia trách nhiệm. Thay vì cấp quyền rộng cho mọi kết nối, hệ thống tạo role theo nhiệm vụ, cấp đúng quyền trên database/schema/table/function cần thiết, rồi cho tài khoản ứng dụng kế thừa những quyền đó. Đây là cách áp dụng **nguyên tắc cấp quyền tối thiểu (principle of least privilege)**.

Bài học dùng PostgreSQL để giải thích role và membership, quyền ở từng cấp, quyền sở hữu đối tượng, quyền mặc định cho đối tượng mới, cách kiểm tra và thu hồi quyền, cũng như các lỗi cấu hình thường gặp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tài khoản đăng nhập, role nhóm, quyền trên đối tượng và quyền sở hữu.
2. Giải thích vì sao PostgreSQL dùng role cho cả người dùng và nhóm quyền.
3. Tạo role có/không có LOGIN, cấp membership và hiểu cơ chế kế thừa quyền.
4. Phân biệt quyền ở cấp database, schema, table, column, sequence và function.
5. Thiết kế các role đọc, ghi, migration và owner tách biệt.
6. Cấp quyền bằng `GRANT` và thu hồi bằng `REVOKE` theo phạm vi cụ thể.
7. Thiết lập `ALTER DEFAULT PRIVILEGES` cho các đối tượng được tạo trong tương lai.
8. Hiểu vì sao quyền sở hữu khác quyền được GRANT và vì sao không nên để tài khoản ứng dụng sở hữu bảng.
9. Kiểm tra quyền bằng hàm hệ thống và thử bằng danh tính kết nối thực tế.
10. Nhận diện các quyền rủi ro như `SUPERUSER`, `CREATEROLE`, `CREATEDB` và `BYPASSRLS`.
11. Áp dụng quyền tối thiểu cho ứng dụng nhiều tenant, tài khoản báo cáo và tiến trình migration.
12. Lập kế hoạch rà soát, thu hồi và kiểm toán quyền truy cập.

## 2. Ba khái niệm: identity, role và privilege

Trong PostgreSQL, **role** là đối tượng trung tâm để quản lý danh tính và quyền. Một role có thể đăng nhập hoặc chỉ làm role nhóm.

- **Login role:** role có thuộc tính `LOGIN`, được dùng để xác thực kết nối.
- **Group role:** role thường có `NOLOGIN`, đại diện cho một tập quyền dùng chung.
- **Membership:** quan hệ cho phép một role trở thành thành viên của role khác.
- **Privilege:** quyền thực hiện hành động trên đối tượng, ví dụ `SELECT` bảng hoặc `USAGE` schema.
- **Ownership:** quyền sở hữu đối tượng database; owner có các quyền quản trị đặc biệt đối với đối tượng đó.

```mermaid
flowchart TD
    A["Login role<br/>app_writer_login"] -->|"membership"| B["Role nhóm<br/>app_write"]
    B -->|"kế thừa quyền đọc"| C["Role nhóm<br/>app_read"]
    B --> D["INSERT / UPDATE / DELETE"]
    C --> E["SELECT"]
    D --> F["Bảng trong schema app"]
    E --> F
    G["Role sở hữu<br/>app_owner NOLOGIN"] -->|"owns"| F
```

Trong mô hình này, `app_writer_login` là danh tính kết nối; `app_write` gom quyền ghi; `app_read` gom quyền đọc; `app_owner` sở hữu schema/bảng nhưng không cần làm tài khoản kết nối runtime.

### 2.1. PostgreSQL dùng cùng một loại đối tượng cho user và group

PostgreSQL dùng cùng một loại đối tượng cho role người dùng và role nhóm. `CREATE USER` tương đương với `CREATE ROLE ... LOGIN`; `CREATE GROUP` là cú pháp tương thích lịch sử cho role nhóm.

```sql
CREATE ROLE reporting_login LOGIN;
CREATE ROLE app_read NOLOGIN;
```

Role `reporting_login` có thể đăng nhập; `app_read` chỉ đại diện tập quyền. Cả hai đều là role trong catalog PostgreSQL.

### 2.2. Role tồn tại ở cấp cluster

Role PostgreSQL được quản lý ở cấp cluster, không được tạo riêng bên trong từng database. Tuy nhiên, quyền truy cập database/schema/table được cấp trên các đối tượng cụ thể và phải kiểm tra trong đúng database.

Một role có thể kết nối nhiều database nếu được cấp quyền tương ứng. Vì vậy, tạo role không tự động giới hạn role đó vào một database duy nhất.

## 3. LOGIN, NOLOGIN và thuộc tính role

| Thuộc tính | Ý nghĩa | Cách dùng thường gặp |
|---|---|---|
| `LOGIN` | Cho phép role đăng nhập | Tài khoản dịch vụ/người dùng |
| `NOLOGIN` | Không thể đăng nhập trực tiếp | Role nhóm, role owner |
| `INHERIT` | Kế thừa quyền từ role thành viên theo membership | Role ứng dụng |
| `NOINHERIT` | Không tự động kế thừa quyền thành viên | Role cần chủ động SET ROLE |
| `SUPERUSER` | Bỏ qua hầu hết kiểm soát quyền | Chỉ tài khoản quản trị đặc biệt |
| `CREATEDB` | Có quyền tạo database | DBA/automation cần thiết |
| `CREATEROLE` | Có thể tạo/quản lý role trong giới hạn PostgreSQL | Quản trị danh tính |
| `REPLICATION` | Quyền đặc biệt cho replication connection | Thành phần replication |
| `BYPASSRLS` | Bỏ qua row-level security | Vai trò đặc biệt được kiểm soát |

Ví dụ:

```sql
CREATE ROLE app_read NOLOGIN INHERIT;
CREATE ROLE app_write NOLOGIN INHERIT;
CREATE ROLE app_owner NOLOGIN;

CREATE ROLE app_reader_login LOGIN INHERIT;
CREATE ROLE app_writer_login LOGIN INHERIT;
CREATE ROLE migration_login LOGIN NOINHERIT;
```

Ứng dụng runtime thông thường không cần `CREATEDB`, `CREATEROLE`, `REPLICATION` hoặc `BYPASSRLS`.

### 3.1. Không cấp SUPERUSER cho ứng dụng

Tài khoản ứng dụng có `SUPERUSER` có thể vượt qua phần lớn kiểm soát quyền và thực hiện thao tác quản trị nguy hiểm. Nếu thông tin đăng nhập bị lộ, tác động có thể lan rộng tới nhiều database và đối tượng.

Không dùng `SUPERUSER` như cách sửa nhanh lỗi “permission denied”. Hãy xác định đối tượng và hành động ứng dụng thật sự cần, rồi cấp đúng privilege.

### 3.2. CREATEROLE và CREATEDB cũng không phải quyền tiện lợi

Một dịch vụ web thông thường không cần tự tạo role hoặc database trong lúc xử lý request. Cấp các quyền này làm tăng phạm vi tác động của lỗi ứng dụng và khó kiểm toán hơn.

### 3.3. LOGIN không tự cấp quyền đọc bảng

Một role có `LOGIN` chỉ có thể được dùng để xác thực kết nối. Nó không tự có quyền đọc bảng. Một role `NOLOGIN` vẫn có thể sở hữu bảng và cấp quyền cho role khác.

## 4. Tạo role và quản lý membership

### 4.1. Tạo role nhóm

```sql
CREATE ROLE app_read NOLOGIN INHERIT;
CREATE ROLE app_write NOLOGIN INHERIT;
CREATE ROLE app_owner NOLOGIN;
```

Các role này không dùng trực tiếp để mở kết nối. Chúng gom quyền theo nhiệm vụ.

### 4.2. Tạo tài khoản đăng nhập

```sql
CREATE ROLE app_reader_login LOGIN INHERIT;
CREATE ROLE app_writer_login LOGIN INHERIT;
CREATE ROLE migration_login LOGIN NOINHERIT;
```

Không ghi mật khẩu thật trong source code, migration file, Git hoặc ví dụ được chia sẻ. Cấp/đổi secret qua quy trình bảo mật của tổ chức, dùng secret manager và chính sách rotation. PostgreSQL có thể dùng SCRAM-SHA-256; cấu hình xác thực kết nối còn phụ thuộc `pg_hba.conf` và TLS.

### 4.3. Cấp membership

```sql
GRANT app_read TO app_reader_login;
GRANT app_read TO app_write;
GRANT app_write TO app_writer_login;
GRANT app_owner TO migration_login;
```

Nếu đã thu hồi CONNECT khỏi PUBLIC như phần 6.1, cấp kết nối rõ ràng cho migration identity vì nó cần kết nối trước khi có thể dùng SET ROLE:

```sql
GRANT CONNECT ON DATABASE shopdb TO migration_login;
```

Trong ví dụ, `app_write` là thành viên của `app_read` và được tạo với `INHERIT`, nên quyền đọc có thể được kế thừa cùng quyền ghi. `app_writer_login` kế thừa quyền của `app_write`.

`migration_login` được tạo `NOINHERIT` để không tự động dùng quyền của `app_owner` trong mọi câu lệnh. Khi cần chạy migration, nó chủ động chuyển role:

```sql
SET ROLE app_owner;

-- Thực hiện migration với current_user = app_owner.

RESET ROLE;
```

`SET ROLE` yêu cầu membership cho phép chuyển role. Chi tiết tùy chọn membership có thể khác giữa các phiên bản PostgreSQL; hãy kiểm tra quyền và phiên bản đang vận hành.

### 4.4. Kiểm tra danh tính hiện tại

```sql
SELECT
    session_user,
    current_user,
    current_role;
```

- `session_user` thường là role đã xác thực khi kết nối bắt đầu.
- `current_user` là role đang được dùng để kiểm tra quyền.
- Sau `SET ROLE`, `current_user` thay đổi theo role được chọn; `session_user` vẫn phản ánh danh tính kết nối ban đầu.

## 5. Quyền được cấp ở nhiều cấp đối tượng

PostgreSQL có nhiều lớp quyền. Có quyền ở một lớp không đồng nghĩa tự động có quyền ở lớp tiếp theo.

| Cấp đối tượng | Một số quyền | Tác dụng |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Kết nối, tạo schema, tạo temporary table |
| Schema | `USAGE`, `CREATE` | Tra cứu đối tượng trong schema, tạo đối tượng |
| Table/view | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` | Đọc/ghi hàng hoặc xóa toàn bảng |
| Column | `SELECT`, `INSERT`, `UPDATE` | Đọc/ghi một số cột |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Dùng nextval/currval/setval theo quyền |
| Function/procedure | `EXECUTE` | Gọi routine |
| Type/domain | `USAGE` | Dùng kiểu trong một số ngữ cảnh |

Để đọc bảng `app.customers`, thường cần:

1. Có thể kết nối database.
2. Có `USAGE` trên schema `app`.
3. Có `SELECT` trên bảng `app.customers`.

Có `CONNECT` nhưng thiếu `USAGE` schema hoặc `SELECT` bảng thì truy vấn vẫn bị từ chối.

## 6. Quyền ở cấp database

Giả sử database đã tồn tại tên `shopdb`:

```sql
GRANT CONNECT ON DATABASE shopdb TO app_read, app_write;
```

`CONNECT` cho phép role mở kết nối vào database. Nó không cấp quyền đọc bảng hay sử dụng schema.

Các quyền database phổ biến:

- `CONNECT`: cho phép kết nối.
- `CREATE`: cho phép tạo schema.
- `TEMPORARY` hoặc `TEMP`: cho phép tạo temporary table.

Tài khoản runtime thường chỉ cần `CONNECT`. Không cấp `CREATE` ở database cho ứng dụng nếu nó không cần tự tạo schema.

### 6.1. Quyền PUBLIC mặc định

`PUBLIC` là pseudo-role mà mọi role đều là thành viên. Trong PostgreSQL, database thường có quyền `CONNECT` và `TEMPORARY` cho `PUBLIC` theo mặc định ban đầu. Vì vậy, chỉ GRANT CONNECT cho app role **không có nghĩa các role khác đã bị chặn**.

Nếu hệ thống yêu cầu danh sách kết nối được kiểm soát, có thể thu hồi quyền PUBLIC:

```sql
REVOKE CONNECT, TEMPORARY ON DATABASE shopdb FROM PUBLIC;

GRANT CONNECT ON DATABASE shopdb
TO app_read, app_write;
```

Đây là thay đổi có phạm vi ảnh hưởng rộng: công cụ, người dùng và dịch vụ hiện tại có thể mất quyền kết nối hoặc tạo temporary table. Chỉ áp dụng sau khi kiểm kê các role hợp lệ và lập kế hoạch kiểm tra/triển khai.

## 7. Quyền ở cấp schema

Giả sử ứng dụng dùng schema `app`:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;

REVOKE ALL ON SCHEMA app FROM PUBLIC;

GRANT USAGE ON SCHEMA app TO app_read, app_write;
```

- `USAGE` cho phép tra cứu/định danh đối tượng trong schema nếu role còn có quyền trên đối tượng.
- `CREATE` cho phép tạo đối tượng mới trong schema.
- `USAGE` không tự cấp `SELECT` trên mọi bảng.
- Không nên cấp `CREATE` trên schema ứng dụng cho tài khoản runtime thông thường.

### 7.1. Schema public

Trong nhiều hệ thống, schema `public` tồn tại sẵn. Việc ai có quyền tạo đối tượng trong schema này phụ thuộc phiên bản PostgreSQL và quyền đã cấu hình. Có thể kiểm tra và thu hồi quyền CREATE không cần thiết:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Không áp dụng mù quáng trên database đang dùng chung; trước hết xác định ứng dụng hoặc extension nào cần tạo đối tượng trong schema đó.

### 7.2. Search path và schema không đáng tin cậy

`search_path` quyết định schema PostgreSQL tìm kiếm tên đối tượng không được ghi đầy đủ. Nếu một role không đáng tin có quyền CREATE trong schema đứng trước schema ứng dụng, nó có thể tạo đối tượng trùng tên và ảnh hưởng cách câu SQL được phân giải.

Biện pháp:

- Không cho runtime role tạo object trong schema nằm trong `search_path` của ứng dụng.
- Dùng schema riêng có owner và quyền rõ ràng.
- Cân nhắc schema-qualify đối tượng quan trọng, ví dụ `app.customers`.
- Đặt `search_path` an toàn theo role/database nếu phù hợp và kiểm thử cả function/extension.

Ví dụ cấu hình mặc định:

```sql
ALTER ROLE app_reader_login
SET search_path = pg_catalog, app;

ALTER ROLE app_writer_login
SET search_path = pg_catalog, app;
```

Schema `app` phải được bảo vệ để role không tin cậy không thể tạo đối tượng giả mạo trong đó. Không dùng schema có quyền ghi công khai làm nơi tra cứu routine nhạy cảm.

## 8. Quyền trên table: SELECT, INSERT, UPDATE và DELETE

Tạo một bảng do owner quản lý:

```sql
CREATE TABLE app.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Role đọc:

```sql
GRANT SELECT ON app.customers TO app_read;
```

Role ghi:

```sql
GRANT INSERT, UPDATE, DELETE
ON app.customers
TO app_write;
```

Trong mô hình ở phần 4, `app_write` kế thừa `app_read` nên có thể đọc và ghi bảng. Không cấp `TRUNCATE`, `REFERENCES` hoặc `TRIGGER` nếu ứng dụng không cần.

### 8.1. SELECT

Cho phép đọc dữ liệu trong bảng/view. Nếu bảng chứa email, thông tin tài chính hoặc dữ liệu nhạy cảm, hãy xác định người đọc có thực sự cần tất cả cột không.

### 8.2. INSERT

Cho phép thêm hàng. Ràng buộc NOT NULL, CHECK, FK và UNIQUE vẫn được áp dụng. Có INSERT không có nghĩa người dùng tự động được cấp quyền đọc hoặc sửa.

### 8.3. UPDATE

Cho phép sửa dữ liệu. Có thể giới hạn ở một số cột như phần 10. Câu UPDATE có thể còn cần quyền đọc các cột xuất hiện trong biểu thức hoặc điều kiện.

### 8.4. DELETE

Cho phép xóa hàng. Đây là quyền nhạy cảm vì có thể làm mất dữ liệu nghiệp vụ. Chỉ cấp cho các luồng cần xóa, có quy tắc retention/audit và constraint bảo vệ.

### 8.5. TRUNCATE khác DELETE

`TRUNCATE` là quyền riêng, có thể xóa toàn bộ nội dung bảng nhanh và có hành vi khóa khác `DELETE`. Một ứng dụng chỉ cần xóa từng bản ghi thường không cần `TRUNCATE`.

## 9. Quyền cho bảng hiện có và bảng tạo trong tương lai

`GRANT ... ON ALL TABLES IN SCHEMA` chỉ tác động các đối tượng đã tồn tại tại thời điểm chạy. Nó không tự cấp quyền cho bảng được tạo sau đó.

### 9.1. Cấp quyền cho bảng hiện có

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_read;

GRANT INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_write;
```

### 9.2. Cấp quyền sequence cần thiết

Với bảng dùng sequence (ví dụ cột SERIAL hoặc ứng dụng gọi sequence trực tiếp), role ghi có thể cần `USAGE`:

```sql
GRANT USAGE
ON ALL SEQUENCES IN SCHEMA app
TO app_write;
```

`USAGE` cho phép dùng `nextval` và `currval` theo quyền sequence. Chỉ cấp `UPDATE` nếu ứng dụng thực sự cần gọi `setval`. Hành vi quyền đối với cột identity và sequence cần được kiểm thử trên schema/driver thực tế.

### 9.3. Default privileges cho đối tượng mới

Dùng `ALTER DEFAULT PRIVILEGES` để các bảng do `app_owner` tạo trong tương lai nhận quyền đọc/ghi mặc định:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_read;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT INSERT, UPDATE, DELETE
ON TABLES TO app_write;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO app_write;
```

Các thiết lập này chỉ áp dụng cho **đối tượng được tạo sau đó bởi đúng role app_owner** trong database hiện tại. Nếu migration tạo bảng dưới một owner khác, default privileges của `app_owner` không áp dụng.

### 9.4. Quyền EXECUTE mặc định của function

PostgreSQL mặc định cấp `EXECUTE` trên function/procedure mới cho `PUBLIC`. Nếu muốn đóng quyền này theo nguyên tắc tối thiểu, thu hồi default grant toàn cục cho role tạo function:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

Để xử lý function đã tồn tại:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

Sau đó GRANT EXECUTE cho role cần gọi từng function cụ thể. Default privilege toàn cục và theo schema có quy tắc cộng dồn; một REVOKE chỉ ở phạm vi schema không thể triệt tiêu một grant mặc định toàn cục đã có. Hãy cấu hình đúng role tạo function và kiểm tra quyền sau migration.

## 10. Quyền ở cấp cột: chỉ đọc hoặc sửa phần dữ liệu cần thiết

Một bảng có thể chứa cả thông tin hiển thị và thông tin nhạy cảm: `customer_id`, `display_name`, `email`, `tax_identifier` và `internal_note`.

Nếu một vai trò báo cáo chỉ cần ID và tên hiển thị, có thể cấp quyền SELECT ở cấp cột:

```sql
CREATE ROLE app_profile_reader NOLOGIN;

GRANT CONNECT ON DATABASE shopdb TO app_profile_reader;
GRANT USAGE ON SCHEMA app TO app_profile_reader;

GRANT SELECT (customer_id, display_name)
ON app.customers
TO app_profile_reader;
```

Role này không có table-level SELECT. Truy vấn sau được phép:

```sql
SELECT customer_id, display_name
FROM app.customers;
```

Truy vấn đọc email sẽ bị từ chối nếu role không được cấp quyền đó:

```sql
SELECT email
FROM app.customers;
```

### 10.1. Quyền cột không làm mất quyền bảng đã cấp

Nếu role đã có `GRANT SELECT ON app.customers` ở cấp bảng, việc không cấp SELECT cho một cột cụ thể không thu hồi quyền đọc cột đó. Quyền bảng và quyền cột được kết hợp theo quy tắc cấp quyền.

Để áp dụng column-level restriction, không cấp table-wide SELECT cho role đó; nếu quyền bảng đã được cấp trực tiếp hoặc qua membership, cần rà soát và thu hồi nguồn quyền phù hợp.

### 10.2. UPDATE ở cấp cột

Ví dụ cho phép role sửa tên hiển thị nhưng không sửa email:

```sql
CREATE ROLE app_profile_editor NOLOGIN;

GRANT CONNECT ON DATABASE shopdb TO app_profile_editor;
GRANT USAGE ON SCHEMA app TO app_profile_editor;

GRANT SELECT (customer_id)
ON app.customers
TO app_profile_editor;

GRANT UPDATE (display_name)
ON app.customers
TO app_profile_editor;
```

Role vẫn cần các quyền liên quan tới cột được tham chiếu trong câu UPDATE/WHERE. Hãy thử bằng chính role thực tế để xác nhận câu lệnh ứng dụng cần chạy có đủ quyền.

## 11. Quyền trên sequence và function

### 11.1. Sequence

Sequence thường được dùng để sinh giá trị tự tăng. Ba quyền thường gặp:

| Quyền | Khả năng |
|---|---|
| `USAGE` | Gọi `nextval` và `currval` |
| `SELECT` | Đọc trạng thái sequence, gồm `currval`/`last_value` theo quyền |
| `UPDATE` | Gọi `nextval` và `setval` theo quyền |

Cấp đúng nhu cầu:

```sql
GRANT USAGE ON SEQUENCE app.customers_customer_id_seq
TO app_write;
```

Tên sequence thực tế phụ thuộc cách tạo cột/sequence. Không đoán tên; kiểm tra catalog hoặc schema. Đừng cấp `UPDATE` nếu ứng dụng chỉ cần sinh ID.

### 11.2. Function/procedure

Muốn role gọi một function, cần `EXECUTE`:

```sql
GRANT EXECUTE
ON FUNCTION app.customer_summary(BIGINT)
TO app_read;
```

Kiểu tham số trong định danh function phải khớp chữ ký thực tế. Quyền EXECUTE không tự cấp quyền đọc bảng nền nếu function chạy theo quyền invoker; nếu function dùng `SECURITY DEFINER`, cần xem xét kỹ quyền của owner và search_path.

### 11.3. SECURITY DEFINER cần được bảo vệ

Một function `SECURITY DEFINER` chạy với quyền của owner function, nên có thể mở rộng quyền cho người gọi. Nó hữu ích cho một thao tác hẹp nhưng có rủi ro nếu:

- Function cho phép truyền identifier hoặc SQL động tùy ý.
- Search path có schema không đáng tin cậy.
- Owner có quyền quá rộng.
- Function thực hiện thao tác mà không kiểm tra tenant/đầu vào.

Chỉ dùng `SECURITY DEFINER` khi có lý do rõ ràng; đặt search_path an toàn, schema-qualify đối tượng và GRANT EXECUTE đúng role.

## 12. Ownership khác với GRANT

Role sở hữu bảng có quyền quản trị đặc biệt đối với đối tượng: có thể sửa định nghĩa, xóa, cấp quyền cho role khác và quản lý quyền trên đối tượng đó. Các quyền này không chỉ là một hàng GRANT bình thường.

Ví dụ:

```sql
CREATE ROLE app_owner NOLOGIN;
CREATE SCHEMA app AUTHORIZATION app_owner;
```

Nếu `app_owner` là owner của schema/bảng, tài khoản runtime không cần sở hữu đối tượng. Có thể để migration role chuyển sang owner khi cần:

```sql
SET ROLE app_owner;

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

RESET ROLE;
```

### 12.1. Vì sao không nên để app_writer_login sở hữu bảng?

Nếu tài khoản ứng dụng sở hữu bảng, một lỗi SQL hoặc hành vi bị chiếm quyền có thể sửa/xóa schema, thay đổi quyền hoặc xóa đối tượng. Tách owner thành `NOLOGIN` và dùng role migration riêng làm giảm phạm vi quyền của tiến trình runtime.

### 12.2. REVOKE không xóa quyền sở hữu

`REVOKE ALL ON TABLE` không biến một owner thành role không có quyền quản trị đối tượng. Nếu cần chuyển ownership, dùng `ALTER ... OWNER TO` phù hợp và kiểm tra dependency:

```sql
ALTER TABLE app.customers
OWNER TO app_owner;
```

Thay ownership cần quyền thích hợp và có thể ảnh hưởng default privileges/migration. Lập kế hoạch trước khi áp dụng trên hệ thống đang chạy.

## 13. Role membership và kế thừa quyền

Quyền có thể đến trực tiếp từ role login, từ role nhóm mà nó là thành viên hoặc từ `PUBLIC`.

```sql
GRANT app_read TO app_write;
GRANT app_write TO app_writer_login;
```

Với các role có `INHERIT`, `app_writer_login` có thể dùng quyền được kế thừa qua chuỗi membership. Điều này thuận tiện nhưng cũng có nghĩa một membership mới có thể mở rộng quyền runtime.

### 13.1. Membership không phải object privilege

`GRANT app_read TO app_writer_login` cấp membership vào role `app_read`. Còn `GRANT SELECT ON app.customers TO app_read` cấp quyền trên bảng. Hai thao tác có vai trò khác nhau.

### 13.2. NOINHERIT và SET ROLE

Role `NOINHERIT` không tự động dùng quyền từ role thành viên, nhưng có thể chuyển role bằng `SET ROLE` nếu membership cho phép. Đây là cách giữ quyền quản trị/migration ở chế độ chủ động thay vì luôn có hiệu lực trong mọi câu lệnh.

### 13.3. Rà soát quyền gián tiếp

Khi một role có quyền ngoài dự kiến, đừng chỉ tìm GRANT trực tiếp cho login. Kiểm tra:

- Membership trực tiếp và lồng nhau.
- Thuộc tính `INHERIT`/`NOINHERIT`.
- Quyền được cấp cho `PUBLIC`.
- Quyền bảng, schema, database và function.
- Ownership của đối tượng.
- Role có `SUPERUSER` hoặc `BYPASSRLS` hay không.

## 14. Kiểm tra quyền thực tế

Không nên chỉ đọc script GRANT rồi giả định quyền cuối cùng đúng. Hãy kết nối bằng role tương ứng và kiểm tra.

### 14.1. Kiểm tra privilege bằng hàm hệ thống

```sql
SELECT
    has_database_privilege(
        'app_writer_login', 'shopdb', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_writer_login', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_writer_login', 'app.customers', 'SELECT'
    ) AS can_select,
    has_table_privilege(
        'app_writer_login', 'app.customers', 'UPDATE'
    ) AS can_update,
    has_table_privilege(
        'app_reader_login', 'app.customers', 'DELETE'
    ) AS reader_can_delete;
```

Kết quả mong đợi trong mô hình ví dụ:

| Kiểm tra | Kết quả |
|---|---|
| writer CONNECT | true |
| writer USAGE schema | true |
| writer SELECT | true (kế thừa app_read) |
| writer UPDATE | true |
| reader DELETE | false |

Các hàm kiểm tra quyền có biến thể theo database/schema/table/column/function. Dùng đúng hàm và đúng đối tượng cần kiểm tra.

### 14.2. Kiểm tra danh tính trong session

```sql
SELECT
    session_user,
    current_user,
    current_database(),
    current_schema();
```

Nếu đang dùng `SET ROLE`, so sánh `session_user` với `current_user` để biết danh tính kết nối và role hiệu lực.

### 14.3. Thử quyền bằng SET ROLE

Trong môi trường lab, superuser hoặc role quản trị có membership phù hợp có thể:

```sql
SET ROLE app_reader_login;

SELECT customer_id, display_name
FROM app.customers
LIMIT 5;

-- Thử UPDATE để xác nhận bị từ chối.
UPDATE app.customers
SET display_name = 'Test'
WHERE customer_id = -1;

RESET ROLE;
```

Lệnh UPDATE phải bị từ chối nếu reader không có quyền UPDATE. Sau lỗi trong transaction, PostgreSQL có thể đánh dấu transaction aborted; hãy rollback nếu cần trước khi dùng lại session.

**Thử quyền bằng kết nối thật của role** vẫn là kiểm tra quan trọng, vì nó xác nhận cả authentication, database CONNECT, schema và object privilege.

### 14.4. Lệnh psql hữu ích

Trong psql, các lệnh sau là meta-command của client, không phải SQL chuẩn:

- `\du` — xem role và thuộc tính.
- `\du+` — xem thêm thông tin role.
- `\dn+` — xem schema và quyền.
- `\dp` — xem quyền bảng/sequence.
- `\l+` — xem database và thông tin quyền.
- `\df+` — xem function và thuộc tính.

Có thể kết hợp catalog/hàm quyền với kiểm thử kết nối để xác nhận cấu hình.

## 15. Thu hồi quyền: REVOKE và giới hạn của nó

Ví dụ thu hồi quyền ghi:

```sql
REVOKE INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
FROM app_write;
```

Hoặc bỏ membership:

```sql
REVOKE app_write
FROM app_writer_login;
```

Thu hồi quyền EXECUTE công khai trên function hiện có:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

### 15.1. REVOKE không nhất thiết loại bỏ mọi con đường có quyền

Nếu `app_writer_login` vẫn nhận quyền từ một role khác, từ `PUBLIC` hoặc trực tiếp trên bảng, việc thu hồi một GRANT đơn lẻ chưa chắc loại bỏ quyền đó.

Quyền có thể đến từ nhiều nguồn; phải rà soát membership và privilege hiệu lực.

### 15.2. Thu hồi default privilege khác thu hồi quyền đã cấp

`REVOKE` trên đối tượng hiện có không tự xóa default privilege dùng cho đối tượng được tạo sau này. Ngược lại, sửa default privileges không tự thu hồi quyền trên bảng đã tồn tại. Cần xử lý cả hai phạm vi nếu muốn thay đổi toàn diện.

### 15.3. Thu hồi quyền có thể ảnh hưởng dịch vụ đang chạy

Trước khi revoke trên production, xác định role nào đang dùng quyền, kiểm tra truy vấn, triển khai theo thứ tự và chuẩn bị phương án khôi phục cấu hình. Không thu hồi hàng loạt quyền khi chưa biết dependency.

## 16. Bảo mật nhiều tenant và Row-Level Security

Quyền bảng `SELECT` cho phép đọc dữ liệu trong phạm vi của quyền đó. Nếu ứng dụng nhiều tenant, chỉ cấp quyền bảng không tự bảo đảm người dùng tenant 10 không đọc hàng tenant 20.

PostgreSQL hỗ trợ **Row-Level Security (RLS)** để bổ sung policy ở cấp hàng. Ví dụ bật tính năng:

```sql
ALTER TABLE app.customers ENABLE ROW LEVEL SECURITY;
```

Sau đó tạo policy giới hạn hàng được đọc/ghi theo ngữ cảnh tenant của phiên. Cách truyền tenant context phải đáng tin cậy; nếu ứng dụng có thể tự đặt tùy ý biến session mà policy tin tưởng, RLS có thể không bảo vệ được ranh giới danh tính như mong muốn.

Các điểm cần nhớ:

- RLS bổ sung kiểm soát theo hàng, không thay thế GRANT trên bảng.
- Table owner thường bỏ qua RLS trừ khi dùng `FORCE ROW LEVEL SECURITY`.
- Superuser và role có `BYPASSRLS` bỏ qua RLS.
- Runtime role không nên là owner hoặc có BYPASSRLS nếu muốn policy áp dụng.
- Kiểm thử bằng đúng role và đường kết nối production-like.

RLS là lớp phòng thủ bổ sung; authorization ở ứng dụng và mô hình tenant vẫn cần rõ ràng.

## 17. Tài khoản ứng dụng, migration và DBA nên tách biệt

| Role | LOGIN? | Trách nhiệm | Quyền điển hình |
|---|---:|---|---|
| `app_owner` | Không | Sở hữu schema/object | Ownership; không dùng làm login runtime |
| `app_read` | Không | Nhóm quyền đọc | SELECT trên bảng cần đọc |
| `app_write` | Không | Nhóm quyền ghi | INSERT/UPDATE/DELETE; kế thừa quyền đọc nếu cần |
| `app_reader_login` | Có | Dịch vụ báo cáo | Membership app_read |
| `app_writer_login` | Có | API nghiệp vụ | Membership app_write |
| `migration_login` | Có | Triển khai schema | Có thể SET ROLE app_owner theo quy trình |
| DBA role | Theo chính sách | Quản trị hệ thống | Quyền quản trị cần thiết, được kiểm toán |

Tách biệt giúp:

- API runtime không thể tự thay schema hoặc cấp quyền.
- Dịch vụ báo cáo không vô tình sửa/xóa dữ liệu.
- Migration có thể tạo đối tượng dưới owner chuẩn.
- Audit log phân biệt kết nối đọc, ghi và triển khai.
- Khi một secret bị lộ, phạm vi tác động được giới hạn theo role đó.

### 17.1. Tránh tài khoản dùng chung cho nhiều dịch vụ

Nếu API, ETL và dashboard cùng dùng một login, log database khó phân biệt nguồn truy cập và việc thu hồi quyền có thể ảnh hưởng mọi dịch vụ. Tạo identity riêng cho mỗi ứng dụng/thành phần có nhu cầu khác nhau.

### 17.2. Secret và kết nối

- Lưu secret trong secret manager hoặc cơ chế quản lý cấu hình an toàn.
- Không commit mật khẩu vào repository hoặc log.
- Dùng xác thực và mã hóa đường truyền phù hợp.
- Có quy trình rotation và thu hồi credential.
- Hạn chế quyền đọc file cấu hình chứa connection string.
- Không dùng superuser trong connection string của API.

## 18. DEFAULT PRIVILEGES và quy trình migration chuẩn

Một lỗi vận hành thường gặp: DBA cấp quyền cho mọi bảng hiện có, nhưng migration tạo bảng mới và ứng dụng lập tức gặp `permission denied`. Nguyên nhân là GRANT trên bảng hiện tại không tự áp dụng cho bảng mới.

Quy trình nên được chuẩn hóa:

1. Xác định role owner tạo đối tượng.
2. Tạo schema với owner đó.
3. Cấu hình default privileges khi đang dùng đúng owner.
4. Tạo bảng, sequence, function bằng owner chuẩn.
5. Cấp quyền cụ thể cho role runtime.
6. Kiểm tra quyền trên cả đối tượng hiện tại và mới tạo.
7. Chạy migration/test trong pipeline với role migration, sau đó kiểm thử bằng login runtime.

Ví dụ:

```sql
-- Migration identity có quyền SET ROLE app_owner.
SET ROLE app_owner;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT SELECT ON TABLES TO app_read;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT INSERT, UPDATE, DELETE
ON TABLES TO app_write;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO app_write;

CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(14,0) NOT NULL
        CHECK (total_amount >= 0)
);

RESET ROLE;
```

Nếu `app_owner` đã được cấu hình default privileges trước đó, bảng mới sẽ nhận các quyền tương ứng. Nếu migration chạy dưới role khác, cần cấu hình default privileges cho chính role tạo đối tượng hoặc chuyển role nhất quán.

## 19. Kiểm toán và rà soát quyền định kỳ

Quyền truy cập thay đổi theo thời gian: nhân viên chuyển nhóm, dịch vụ ngừng hoạt động, migration thêm bảng mới, role membership được mở rộng. Cần rà soát định kỳ thay vì chỉ cấu hình một lần.

Một đợt review nên trả lời:

- Role nào có LOGIN?
- Role nào có SUPERUSER, CREATEDB, CREATEROLE, REPLICATION hoặc BYPASSRLS?
- Login nào là thành viên của role nhóm nào?
- Có role nào không còn được sử dụng?
- Có bảng/schema/function nào cấp quyền cho PUBLIC?
- Có runtime role nào sở hữu bảng hoặc schema?
- Có role nào được CREATE trong schema nằm trên search_path?
- Có bảng mới chưa nhận default privileges?
- Có quyền UPDATE/DELETE/TRUNCATE vượt nhu cầu không?
- Có quyền đọc cột nhạy cảm không cần thiết không?
- Có tài khoản dịch vụ dùng chung nhiều ứng dụng không?

Có thể xem role và thuộc tính qua:

```sql
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolinherit,
    rolreplication,
    rolbypassrls
FROM pg_roles
ORDER BY rolname;
```

Membership có thể được kiểm tra qua catalog `pg_auth_members` và các hàm kiểm tra quyền; cấu trúc catalog có thể thay đổi theo phiên bản. Kết hợp catalog với review kết nối và log xác thực để nhận biết tài khoản thực sự còn hoạt động.

## 20. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| Dùng superuser cho API | Ứng dụng có thể vượt qua hầu hết kiểm soát | Dùng login riêng với role nhóm quyền hẹp |
| Cấp GRANT ALL cho tiện | Quyền vượt nhu cầu và khó audit | Cấp từng privilege cụ thể |
| Cấp CREATE trên schema runtime | Có thể tạo object gây shadowing qua search_path | Chỉ migration/owner được CREATE |
| Cho app login sở hữu bảng | Runtime có thể thay schema/xóa đối tượng | Owner NOLOGIN, migration SET ROLE |
| Chỉ cấp CONNECT mà quên schema/table | Kết nối được nhưng query bị từ chối | Kiểm tra chuỗi database → schema → object |
| Nghĩ NOLOGIN là không có quyền | Role NOLOGIN vẫn có thể sở hữu/cấp quyền | Phân biệt login và privilege |
| Nghĩ REVOKE một role loại bỏ mọi quyền | Có thể vẫn kế thừa từ role khác/PUBLIC | Rà soát tất cả nguồn quyền |
| GRANT ON ALL TABLES và quên bảng tương lai | Bảng mới lỗi permission denied | ALTER DEFAULT PRIVILEGES |
| Chỉ cấu hình default privileges cho sai owner | Migration tạo bảng dưới role khác không nhận quyền | Cấu hình cho đúng creator role |
| Cấp SELECT toàn bảng cho báo cáo | Lộ cột nhạy cảm | Column privilege/view/RLS phù hợp |
| Nghĩ GRANT SELECT bảng bảo vệ tenant | Người dùng có thể đọc hàng tenant khác | RLS và authorization theo tenant |
| Cho PUBLIC EXECUTE mọi function | Tăng bề mặt gọi routine | Thu hồi và grant theo role cần thiết |
| Đặt schema không tin cậy lên search_path | Có nguy cơ object/function shadowing | Search path an toàn, schema không cho CREATE tùy tiện |
| Dùng cùng login cho mọi service | Khó audit và thu hồi riêng | Identity riêng theo service |
| Ghi password trong SQL/repository | Rò rỉ credential | Secret manager, SCRAM và rotation |
| Không test bằng login thật | Cấu hình quyền có thể khác dự kiến | Kết nối bằng từng role và kiểm tra thao tác |

## 21. Bài tập tự luyện có đáp án

### Bài 1 — Role và user

Trong PostgreSQL, `CREATE USER analyst` khác `CREATE ROLE analyst LOGIN` như thế nào?

**Đáp án:** `CREATE USER` là cách viết tương đương cho việc tạo role có thuộc tính LOGIN. PostgreSQL dùng cùng mô hình role cho login và group.

### Bài 2 — NOLOGIN

Role `app_read NOLOGIN` có thể được GRANT quyền SELECT trên bảng không?

**Đáp án:** Có. NOLOGIN chỉ ngăn đăng nhập trực tiếp; role vẫn có thể nhận quyền và được login role khác kế thừa thông qua membership.

### Bài 3 — Membership

`GRANT app_read TO app_reader_login` cấp điều gì?

**Đáp án:** Cấp membership cho login role vào role nhóm app_read. Quyền SELECT cụ thể phải được GRANT cho app_read trên bảng/schema tương ứng.

### Bài 4 — Chuỗi quyền

Để đọc `app.customers`, ngoài SELECT trên bảng còn cần quyền nào?

**Đáp án:** CONNECT database và USAGE trên schema app, nếu chưa được cấp qua PUBLIC hoặc nguồn khác.

### Bài 5 — Cấp quyền tối thiểu

Một dịch vụ chỉ chạy SELECT. Có nên cấp INSERT, UPDATE, DELETE và TRUNCATE để tránh lỗi tương lai không?

**Đáp án:** Không. Chỉ cấp SELECT trên đúng đối tượng cần đọc. Nhu cầu mới được review và cấp riêng.

### Bài 6 — Owner

Vì sao không nên để tài khoản API runtime sở hữu bảng?

**Đáp án:** Owner có quyền quản trị đặc biệt, có thể sửa định nghĩa, xóa và cấp quyền. Tách owner NOLOGIN và migration role giảm tác động khi runtime bị lỗi/chiếm quyền.

### Bài 7 — Default privileges

`GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_read` có tự áp dụng cho bảng được tạo ngày mai không?

**Đáp án:** Không. Nó áp dụng cho các bảng đã tồn tại lúc chạy. Cần ALTER DEFAULT PRIVILEGES cho đúng role tạo bảng.

### Bài 8 — Sai creator role

Default privileges được cấu hình FOR ROLE app_owner, nhưng migration tạo bảng bằng migration_login mà không SET ROLE app_owner. Bảng mới có nhận quyền mặc định không?

**Đáp án:** Không theo cấu hình app_owner, vì đối tượng do migration_login tạo. Cần tạo object dưới đúng owner hoặc cấu hình default privileges cho role thực sự tạo object.

### Bài 9 — Column privilege

Role báo cáo chỉ được GRANT SELECT(customer_id, display_name). Nó có đọc email được không?

**Đáp án:** Không, nếu không có table-level SELECT hoặc quyền khác cấp email. Nếu role đã kế thừa SELECT toàn bảng thì column grant không giới hạn lại quyền đó.

### Bài 10 — Sequence

Ứng dụng cần gọi nextval trên sequence. Quyền tối thiểu thường cần là gì?

**Đáp án:** USAGE trên sequence. Không cấp UPDATE nếu ứng dụng không cần setval.

### Bài 11 — PUBLIC

PUBLIC có nghĩa là một tài khoản đặc biệt phải đăng nhập không?

**Đáp án:** Không. PUBLIC là pseudo-role mà mọi role đều là thành viên; GRANT cho PUBLIC có phạm vi rộng tới mọi role.

### Bài 12 — REVOKE

Đã REVOKE UPDATE khỏi app_write nhưng login vẫn UPDATE được. Nguyên nhân có thể là gì?

**Đáp án:** Login có thể nhận UPDATE qua role khác, GRANT trực tiếp, PUBLIC hoặc membership lồng nhau. Cần rà soát toàn bộ nguồn quyền hiệu lực.

### Bài 13 — SUPERUSER

Ứng dụng báo permission denied khi SELECT bảng. Có nên cấp SUPERUSER để sửa không?

**Đáp án:** Không. Kiểm tra CONNECT, USAGE schema, SELECT bảng, membership và ownership; cấp đúng quyền còn thiếu.

### Bài 14 — Search path

Vì sao không nên cho role không tin cậy CREATE trong schema đứng trước schema ứng dụng trong search_path?

**Đáp án:** Role đó có thể tạo đối tượng cùng tên và ảnh hưởng cách câu SQL không schema-qualify được phân giải, gây shadowing và rủi ro thực thi routine ngoài dự kiến.

### Bài 15 — RLS

Role có SELECT trên bảng và RLS đã bật. Quyền SELECT có tự cho phép đọc mọi hàng không?

**Đáp án:** Không. Policy RLS tiếp tục giới hạn hàng; tuy nhiên owner, superuser và BYPASSRLS có thể bỏ qua policy theo quy tắc PostgreSQL.

### Bài 16 — Runtime và migration

Vì sao nên dùng login riêng cho app runtime và migration?

**Đáp án:** Runtime cần quyền nghiệp vụ hẹp; migration cần quyền tạo/thay đổi schema. Tách identity giảm rủi ro và giúp audit nguồn thao tác.

### Bài 17 — Kiểm tra quyền

Hàm nào kiểm tra login có SELECT trên một bảng cụ thể?

**Đáp án:** `has_table_privilege('app_reader_login', 'app.customers', 'SELECT')`.

### Bài 18 — Secret

Có nên đặt mật khẩu database trong file migration để mọi môi trường dùng chung?

**Đáp án:** Không. Secret phải được quản lý ngoài source code bằng secret manager/cơ chế cấu hình bảo mật, có rotation và quyền truy cập hạn chế.

## 22. Checklist triển khai tài khoản và quyền tối thiểu

1. Mỗi ứng dụng/dịch vụ có login identity riêng chưa?
2. Role nhóm NOLOGIN đã gom quyền theo nhiệm vụ chưa?
3. Login chỉ là thành viên của những role thật sự cần thiết chưa?
4. Có role nào SUPERUSER, CREATEDB, CREATEROLE, REPLICATION hoặc BYPASSRLS ngoài nhu cầu không?
5. Runtime có bị tách khỏi owner và migration identity không?
6. Quyền CONNECT database đã được kiểm soát chưa?
7. Quyền USAGE/CREATE trên schema có đúng nhu cầu không?
8. Runtime có CREATE trong schema không cần thiết không?
9. SELECT/INSERT/UPDATE/DELETE có giới hạn theo bảng/cột không?
10. Có cấp TRUNCATE, TRIGGER, REFERENCES hoặc sequence UPDATE vượt nhu cầu không?
11. Quyền cho bảng/sequence/function mới đã cấu hình theo đúng creator role chưa?
12. Quyền EXECUTE mặc định cho PUBLIC có được xem xét không?
13. search_path có schema không đáng tin cậy hoặc schema runtime có thể CREATE không?
14. Có kiểm tra PUBLIC grants và membership lồng nhau không?
15. Có test bằng login thật, không chỉ SET ROLE từ tài khoản quản trị không?
16. Có kiểm tra RLS/tenant isolation nếu bảng chứa dữ liệu nhiều tenant không?
17. Secret có được lưu và xoay vòng an toàn không?
18. Có audit log và lịch review quyền định kỳ không?
19. Quy trình REVOKE có xét tác động tới dịch vụ đang chạy không?
20. Có quy trình thu hồi membership, credential và quyền khi dịch vụ/người dùng ngừng hoạt động không?

## 23. Ghi nhớ cốt lõi

**Tài khoản xác định ai kết nối; role gom quyền theo nhiệm vụ; privilege xác định thao tác nào được phép trên đối tượng; ownership xác định ai quản trị đối tượng.** Tách bốn khái niệm này giúp xây dựng mô hình truy cập có thể kiểm tra và thu hồi.

Trong PostgreSQL, hãy ưu tiên:

- Role nhóm `NOLOGIN` cho quyền đọc, ghi và sở hữu.
- Login riêng cho từng ứng dụng/thành phần.
- Runtime chỉ có `CONNECT`, `USAGE` và quyền table/column/function cần thiết.
- Owner `NOLOGIN`; migration chủ động `SET ROLE` khi tạo hoặc thay đổi schema.
- `ALTER DEFAULT PRIVILEGES` cho đúng role tạo đối tượng mới.
- Kiểm tra membership, PUBLIC, ownership, search_path và quyền hiệu lực.
- Kết hợp RLS khi cần giới hạn dữ liệu theo hàng/tenant.
- Secret manager, xác thực kết nối, audit và rà soát định kỳ.

**Nguyên tắc cấp quyền tối thiểu không phải một lệnh GRANT duy nhất.** Đó là quá trình thiết kế role, cấp đúng quyền theo lớp đối tượng, kiểm thử bằng danh tính thật, theo dõi thay đổi và thu hồi quyền không còn cần thiết. Trong **DATABASE_FUNDAMENTALS**, đây là nền tảng để bảo vệ dữ liệu và vận hành hệ quản trị cơ sở dữ liệu an toàn hơn.
