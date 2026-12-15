# Chủ sở hữu đối tượng và tài khoản ứng dụng

> **Chương:** Bảo mật dữ liệu  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao phải phân biệt chủ sở hữu và tài khoản ứng dụng?

Một hệ thống bán hàng thường có nhiều thành phần cùng truy cập database:

- Nhân viên quản trị tạo database, schema, bảng và cấu hình quyền.
- Công cụ migration thay đổi cấu trúc bảng khi phát hành phiên bản mới.
- Dịch vụ API đọc sản phẩm, tạo đơn và cập nhật trạng thái thanh toán.
- Worker nền đọc hàng đợi công việc và cập nhật kết quả xử lý.
- Công cụ báo cáo chỉ cần đọc một số bảng hoặc view.
- Tài khoản backup thực hiện thao tác phục vụ sao lưu và phục hồi.

Nếu tất cả thành phần dùng chung một tài khoản có quyền cao, một lỗi SQL, lỗ hổng ứng dụng hoặc thông tin đăng nhập bị lộ có thể ảnh hưởng toàn bộ database. Nếu tài khoản API có thể tạo/xóa bảng, thay đổi quyền hoặc đọc mọi dữ liệu, phạm vi thiệt hại lớn hơn nhiều so với nhu cầu thực tế của API.

Thiết kế bảo mật cần trả lời hai câu hỏi riêng:

1. **Ai sở hữu đối tượng database?** Chủ sở hữu có quyền kiểm soát đối tượng như thay đổi định nghĩa, cấp quyền hoặc xóa đối tượng theo quy tắc DBMS.
2. **Tài khoản nào được phép sử dụng đối tượng?** Các quyền như `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `USAGE` hoặc `EXECUTE` được cấp cho role/user theo nhu cầu.

Trong PostgreSQL, role sở hữu bảng thường có quyền kiểm soát mạnh đối với bảng đó. Một tài khoản ứng dụng chỉ cần đọc/ghi dữ liệu nên được cấp những quyền cần thiết, không nên mặc nhiên trở thành chủ sở hữu bảng hoặc superuser.

**Nguyên tắc cốt lõi:** tách danh tính dùng để sở hữu/quản lý schema khỏi danh tính dùng để chạy ứng dụng hằng ngày; cấp quyền theo nhiệm vụ nhỏ nhất cần thiết.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt role, user/login, owner và grantee.
2. Giải thích quyền sở hữu đối tượng khác với quyền được cấp qua `GRANT`.
3. Nhận diện các cấp quyền database, schema, table, column, sequence và function.
4. Thiết kế role owner không đăng nhập và tài khoản runtime có quyền tối thiểu.
5. Tách tài khoản ứng dụng, migration, báo cáo và vận hành.
6. Dùng `GRANT`, `REVOKE`, role membership và `SET ROLE` ở mức cơ bản.
7. Cấu hình default privileges cho các đối tượng được tạo trong tương lai.
8. Hiểu giới hạn của `PUBLIC`, superuser, ownership và row-level security.
9. Tránh cấp quyền quá rộng, chia sẻ tài khoản và lưu mật khẩu không an toàn.
10. Xây dựng quy trình kiểm tra, xoay vòng và thu hồi quyền khi thay đổi nhân sự/dịch vụ.

## 2. Các khái niệm: role, account, owner và privilege

Các DBMS có thuật ngữ và mô hình danh tính khác nhau. PostgreSQL dùng **role** làm đơn vị chính cho cả danh tính có thể đăng nhập và nhóm quyền.

### 2.1. Role trong PostgreSQL

Một role có thể:
- Có thuộc tính `LOGIN` để kết nối như tài khoản.
- Không có `LOGIN` và dùng làm nhóm quyền/role sở hữu.
- Là thành viên của role khác theo quan hệ membership.
- Nhận quyền trực tiếp hoặc thông qua membership, tùy thuộc cấu hình và phiên bản.
- Được dùng làm chủ sở hữu database, schema, table, sequence hoặc function.

Ví dụ role chỉ dùng làm nhóm quyền:

```sql
CREATE ROLE app_readonly NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;
```

Các role này không phải tài khoản đăng nhập trực tiếp. Chúng đại diện cho những nhóm trách nhiệm.

Một role có thể được phép đăng nhập:

```sql
CREATE ROLE orders_api LOGIN;
CREATE ROLE reporting_api LOGIN;
CREATE ROLE migration_runner LOGIN;
```

Trong production, việc tạo tài khoản còn cần cấu hình mật khẩu/secret hoặc cơ chế xác thực an toàn, giới hạn kết nối và các thuộc tính phù hợp. Ví dụ trên chỉ minh họa thuộc tính `LOGIN`, không phải cấu hình xác thực hoàn chỉnh.

### 2.2. User và role khác nhau thế nào?

Trong PostgreSQL hiện đại, “user” thường là cách gọi một role có thuộc tính `LOGIN`. Lệnh:

```sql
CREATE USER orders_api;
```

về bản chất tương đương tạo role có quyền đăng nhập theo mặc định của cú pháp `CREATE USER`.

Điều này khác một số DBMS:
- MySQL dùng tài khoản theo cặp user/host, ví dụ `'app'@'10.%'`.
- SQL Server phân biệt login ở cấp instance và database user trong database.
- Oracle có user/schema gắn chặt hơn trong mô hình đối tượng.

Vì vậy, không nên áp dụng nguyên cú pháp hoặc giả định role của PostgreSQL cho mọi DBMS.

### 2.3. Chủ sở hữu đối tượng (object owner)

Chủ sở hữu là role mà DBMS ghi nhận có quyền kiểm soát đối tượng. Ví dụ:
- Database có owner.
- Schema có owner.
- Table/view có owner.
- Sequence có owner.
- Function/procedure có owner.

Trong PostgreSQL, owner có quyền kiểm soát đối tượng theo cơ chế sở hữu, bao gồm khả năng thay đổi định nghĩa, cấp quyền và xóa đối tượng. Quyền này không đơn thuần là một dòng `GRANT ALL` có thể thu hồi như các quyền thông thường.

Một role có `SELECT` trên bảng không vì thế trở thành owner của bảng. Ngược lại, owner có khả năng quản trị đối tượng vượt xa quyền đọc/ghi dữ liệu.

### 2.4. Grantee và privilege

- **Grantee:** role nhận quyền.
- **Grantor:** role cấp quyền.
- **Privilege:** hành động được cho phép, ví dụ `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `REFERENCES`, `TRIGGER`, `USAGE`, `EXECUTE`.

Ví dụ:

```sql
GRANT SELECT ON TABLE app.orders TO reporting_api;
```

`reporting_api` là grantee; `SELECT` là privilege; `app.orders` là đối tượng được cấp quyền. Role này không trở thành owner.

## 3. Ownership khác GRANT như thế nào?

Đây là khác biệt quan trọng nhất của bài.

### 3.1. Quyền sở hữu không chỉ là quyền đọc/ghi

Giả sử `app_owner` sở hữu bảng `app.orders`:

```sql
ALTER TABLE app.orders
ADD COLUMN source_channel VARCHAR(30);
```

Role owner có thể thay đổi định nghĩa bảng và quản lý quyền trên đối tượng theo quy tắc DBMS. Tài khoản runtime thông thường chỉ được `SELECT`, `INSERT` hoặc `UPDATE` sẽ không thể tùy ý thay đổi schema.

### 3.2. GRANT cấp quyền sử dụng đối tượng

Ví dụ:

```sql
GRANT SELECT, INSERT, UPDATE
ON TABLE app.orders
TO orders_api;
```

Ứng dụng có thể đọc, thêm và cập nhật dữ liệu theo quyền đã cấp. Nó không tự có quyền:
- `ALTER TABLE`.
- `DROP TABLE`.
- Thay đổi owner.
- Cấp mọi quyền cho role khác nếu không có grant option phù hợp.
- Tạo đối tượng trong mọi schema.

### 3.3. REVOKE không biến grantee thành owner

```sql
REVOKE UPDATE
ON TABLE app.orders
FROM orders_api;
```

Sau lệnh này, quyền `UPDATE` được thu hồi theo phạm vi và grant chain tương ứng. Nhưng nếu `orders_api` là owner, chỉ thu hồi quyền `UPDATE` không làm mất quyền kiểm soát do ownership mang lại.

Do đó, muốn tài khoản runtime không thể sửa schema, hãy bảo đảm nó **không sở hữu đối tượng** và không có membership cho phép chuyển sang role owner.

### 3.4. Ownership và quyền chuyển role

PostgreSQL có thể cho phép một tài khoản trở thành thành viên của role owner. Tùy thuộc tùy chọn membership và phiên bản, role đó có thể có khả năng `SET ROLE` sang role sở hữu.

Vì vậy, kiểm tra quyền không dừng ở các lệnh `GRANT ... ON TABLE`. Phải kiểm tra cả:
- Role membership.
- Quyền `SET`/`INHERIT` theo mô hình phiên bản.
- Role có `CREATEROLE`, `SUPERUSER`, `BYPASSRLS` hay thuộc tính đặc quyền khác không.
- Có đường membership gián tiếp tới role owner hay không.

Không cấp role owner cho tài khoản runtime chỉ để “cho tiện chạy migration”.

## 4. Các cấp đối tượng và quyền cơ bản trong PostgreSQL

PostgreSQL có quyền ở nhiều cấp. Một quyền ở cấp database không tự động thay thế quyền ở cấp schema/table.

| Cấp đối tượng | Ví dụ quyền | Ý nghĩa khái quát |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Kết nối, tạo schema/đối tượng cấp database theo phạm vi, dùng temporary objects |
| Schema | `USAGE`, `CREATE` | Tra cứu đối tượng trong schema; tạo đối tượng mới |
| Table/View | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, ... | Đọc và thay đổi dữ liệu |
| Column | `SELECT`, `INSERT`, `UPDATE` | Giới hạn quyền trên một số cột |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Dùng hoặc quản trị sequence theo hàm/thao tác |
| Function/Procedure | `EXECUTE` | Gọi routine |
| Type/Domain | `USAGE` | Tham chiếu kiểu dữ liệu theo quyền DBMS |

### 4.1. Database CONNECT

Một role cần quyền `CONNECT` để kết nối tới database, trừ khi có đặc quyền vượt qua kiểm tra quyền thông thường:

```sql
GRANT CONNECT ON DATABASE sales_db TO orders_api;
```

Được `CONNECT` chưa có nghĩa role đọc được bảng. Nó còn cần quyền `USAGE` trên schema và quyền thích hợp trên bảng/sequence/function.

### 4.2. Schema USAGE và CREATE

Ví dụ:

```sql
GRANT USAGE ON SCHEMA app TO orders_api;
```

`USAGE` cho phép role phân giải/truy cập các đối tượng trong schema nếu nó cũng có quyền trên đối tượng đó. `USAGE` không cho phép tạo bảng mới.

Quyền tạo đối tượng:

```sql
GRANT CREATE ON SCHEMA app TO migration_runner;
```

`CREATE` cho phép tạo đối tượng trong schema, nhưng đối tượng thường thuộc về role thực sự thực hiện lệnh tạo (hoặc role hiện tại sau `SET ROLE`), không tự động thuộc về schema owner.

Tài khoản API runtime thường chỉ cần `USAGE`, không cần `CREATE`.

### 4.3. Quyền table

```sql
GRANT SELECT
ON TABLE app.products
TO reporting_api;

GRANT SELECT, INSERT, UPDATE
ON TABLE app.orders
TO orders_api;
```

Không cấp `DELETE` nếu API không có nghiệp vụ xóa đơn. Nếu ứng dụng chỉ chuyển trạng thái đơn, có thể giới hạn quyền update cột:

```sql
GRANT UPDATE (status)
ON TABLE app.orders
TO orders_api;
```

Quyền cột giúp thu hẹp phạm vi, nhưng không thay thế kiểm tra nghiệp vụ và row-level security.

### 4.4. Quyền sequence

Nếu cột ID dùng `DEFAULT nextval('...')` (mẫu thường gặp với `SERIAL` hoặc sequence tự tạo), tài khoản insert có thể cần quyền trên sequence tương ứng:

```sql
GRANT USAGE
ON SEQUENCE app.orders_order_id_seq
TO orders_api;
```

Không nên cấp `UPDATE` trên sequence cho runtime nếu ứng dụng chỉ cần lấy giá trị mặc định. Quyền chính xác phụ thuộc thao tác/hàm sequence mà ứng dụng sử dụng.

**Lưu ý riêng về identity trong PostgreSQL:** khi chèn vào cột `GENERATED ... AS IDENTITY`, quyền trực tiếp trên sequence nội bộ không được kiểm tra như lời gọi `nextval()` tường minh. Vì vậy, không thêm quyền sequence một cách máy móc cho mọi identity column; kiểm tra đúng cơ chế tạo ID và nhu cầu gọi sequence trực tiếp.

### 4.5. Quyền function

Nếu API chỉ được gọi một function nghiệp vụ:

```sql
GRANT EXECUTE
ON FUNCTION app.create_order(BIGINT, NUMERIC)
TO orders_api;
```

Cần chỉ rõ chữ ký tham số khi có overload. Có thể thiết kế ứng dụng chỉ gọi function/procedure đã được kiểm soát thay vì cấp quyền rộng trực tiếp trên nhiều bảng, nhưng phải hiểu semantics transaction và bảo mật của routine.

## 5. Mô hình role owner và tài khoản runtime

Một cách thiết kế phổ biến là tách role theo trách nhiệm.

| Role/account | LOGIN? | Trách nhiệm |
|---|---:|---|
| `app_owner` | Không | Sở hữu schema và đối tượng ứng dụng |
| `app_migrator` | Có | Chạy migration có kiểm soát, có thể `SET ROLE app_owner` |
| `orders_api` | Có | Đọc/ghi đơn hàng theo quyền runtime |
| `reporting_api` | Có | Chỉ đọc dữ liệu/view báo cáo |
| `backup_operator` | Có | Thực hiện backup theo quyền chuyên biệt |
| `db_admin` | Có | Quản trị cấp database/cluster theo quy trình vận hành |

Tên role chỉ là ví dụ. Mỗi hệ thống cần tách quyền theo kiến trúc và nhiệm vụ thật.

### 5.1. Tạo role owner không đăng nhập

```sql
CREATE ROLE app_owner NOLOGIN;
```

Role này sở hữu schema và các đối tượng được tạo trong ngữ cảnh role đó. Vì không có `LOGIN`, ứng dụng không thể dùng trực tiếp role này làm tài khoản kết nối thông thường.

### 5.2. Tạo tài khoản migration và runtime

```sql
CREATE ROLE app_migrator LOGIN;
CREATE ROLE orders_api LOGIN;
CREATE ROLE reporting_api LOGIN;
```

Trong production, dùng xác thực qua secret manager, chứng thư hoặc cơ chế danh tính phù hợp; không lưu mật khẩu rõ trong source code hoặc file cấu hình được commit.

### 5.3. Cấp membership có chủ đích

```sql
GRANT app_owner TO app_migrator;
```

Đây là một ví dụ membership để migration runner có thể chuyển role trong quy trình được kiểm soát. Cần cấu hình tùy chọn membership đúng với phiên bản PostgreSQL và kiểm tra role có được phép `SET ROLE` hay không.

Không cấp membership này cho `orders_api` hoặc `reporting_api`.

### 5.4. Tạo schema dưới owner role

Một migration có thể chuyển sang role owner rồi tạo schema:

```sql
SET ROLE app_owner;

CREATE SCHEMA app AUTHORIZATION app_owner;

CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

RESET ROLE;
```

Trong ví dụ, bảng được tạo khi `app_owner` là current role nên owner của bảng là `app_owner`. Tài khoản migration thực hiện việc này theo quyền membership đã cấp.

Nếu schema đã tồn tại, việc chuyển owner hoặc thay đổi đối tượng phải thực hiện bằng migration riêng có kiểm soát; không giả định `CREATE SCHEMA` sẽ tự sửa schema cũ.

### 5.5. Cấp quyền runtime

```sql
GRANT CONNECT ON DATABASE sales_db TO orders_api;
GRANT USAGE ON SCHEMA app TO orders_api;

GRANT SELECT, INSERT
ON TABLE app.orders
TO orders_api;

GRANT UPDATE (status)
ON TABLE app.orders
TO orders_api;

GRANT CONNECT ON DATABASE sales_db TO reporting_api;
GRANT USAGE ON SCHEMA app TO reporting_api;
GRANT SELECT ON TABLE app.orders TO reporting_api;
```

Tên sequence của identity/serial nên được xác định từ schema thực tế thay vì đoán. Với PostgreSQL, có thể tra sequence gắn với cột bằng hàm `pg_get_serial_sequence('app.orders', 'order_id')`.

Ví dụ quyền trên bảng minh họa nguyên tắc. Một hệ thống thật có thể dùng view, function hoặc row-level security để giới hạn dữ liệu theo tenant/người dùng.

## 6. Tài khoản ứng dụng cần quyền tối thiểu

**Least privilege (đặc quyền tối thiểu)** nghĩa là mỗi tài khoản chỉ có những quyền cần thiết để thực hiện nhiệm vụ đã xác định.

### 6.1. Tài khoản runtime không nên là superuser

Không dùng tài khoản superuser cho:
- API web.
- Worker nền.
- Job báo cáo.
- Công cụ BI.
- Tài khoản mobile/backend dùng chung.
- Tác vụ định kỳ thông thường.

Superuser có thể vượt qua phần lớn kiểm tra quyền thông thường, thay đổi cấu hình và tác động rộng tới cluster. Nếu thông tin đăng nhập runtime bị lộ, hậu quả có thể là toàn bộ database hoặc cluster.

### 6.2. Không dùng tài khoản owner làm tài khoản ứng dụng

Nếu `orders_api` là owner:
- Nó có thể thay đổi schema.
- Có thể xóa đối tượng mà ứng dụng đang dùng.
- Có thể cấp quyền cho role khác theo quy tắc sở hữu.
- Khó tách trách nhiệm runtime và migration.
- Lỗ hổng SQL injection có thể có phạm vi tác động lớn hơn.

Tách owner role `NOLOGIN` giúp giảm khả năng ứng dụng vô tình hoặc cố ý thực hiện thao tác quản trị schema.

### 6.3. Tách tài khoản theo dịch vụ và chức năng

Không nên để API đơn hàng, báo cáo, worker thanh toán và job backup dùng cùng một credential.

Ví dụ:
- `orders_api`: thao tác đơn.
- `payment_worker`: cập nhật payment attempt và trạng thái thanh toán.
- `reporting_api`: chỉ đọc view/tập dữ liệu được phép.
- `backup_operator`: backup theo quyền và giao thức chuyên biệt.

Nếu một credential bị lộ, phạm vi tác động được giới hạn theo quyền tài khoản đó. Việc tách danh tính cũng giúp audit log xác định dịch vụ nào thực hiện thao tác.

### 6.4. Một dịch vụ có thể cần nhiều role theo nhiệm vụ

Một worker có thể có:
- Role runtime thường ngày.
- Role migration chỉ dùng trong deployment.
- Role đọc dữ liệu phục vụ kiểm tra.
- Quyền vận hành khẩn cấp được cấp tạm theo quy trình.

Không nhất thiết mỗi thao tác cần một user mới, nhưng không nên dùng một tài khoản có mọi quyền cho mọi đường chạy.

## 7. Quyền ở cấp schema và đối tượng tương lai

Một lỗi phổ biến là cấp quyền cho các bảng hiện tại nhưng quên các bảng được tạo sau này.

### 7.1. GRANT ON ALL TABLES chỉ áp dụng đối tượng hiện có

Ví dụ:

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO reporting_api;
```

Lệnh này cấp quyền trên các bảng/view hiện có trong schema theo phạm vi PostgreSQL hỗ trợ. Nó **không tự động** áp dụng cho bảng được tạo sau này.

### 7.2. ALTER DEFAULT PRIVILEGES

Để cấp quyền mặc định cho đối tượng tương lai do `app_owner` tạo:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO reporting_api;
```

Với bảng tương lai do role `app_owner` tạo trong schema `app`, `reporting_api` sẽ nhận quyền SELECT theo cấu hình default privileges này.

Điểm quan trọng:
- Default privileges gắn với **role tạo đối tượng**.
- Phải cấu hình cho đúng role thực sự chạy lệnh `CREATE`.
- Phải chỉ rõ schema nếu muốn giới hạn phạm vi.
- Cấu hình chỉ tác động đến đối tượng tạo trong tương lai, không sửa quyền của bảng đã tồn tại.
- Default privileges của role không tự động hợp nhất theo membership như nhiều người mới học thường nghĩ.

Nếu migration runner chạy `CREATE TABLE` mà không `SET ROLE app_owner`, đối tượng có thể thuộc về `app_migrator`; default privileges cấu hình cho `app_owner` sẽ không áp dụng như dự kiến.

### 7.3. Default privileges cho sequence

Nếu runtime cần dùng sequence của các bảng mới:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO orders_api;
```

Chỉ cấp nếu ứng dụng thực sự cần quyền sequence đó. Với identity, quyền sử dụng sequence nội bộ vẫn cần được kiểm tra theo cách cột được tạo và quyền runtime.

### 7.4. Quyền mặc định không thay thế kiểm tra schema

Một role có `SELECT` trên bảng nhưng không có `USAGE` trên schema có thể vẫn không truy cập được bảng bằng tên đủ schema. Phải kiểm tra từng lớp:
1. Có quyền kết nối database?
2. Có `USAGE` schema?
3. Có quyền trên bảng/cột?
4. Có quyền sequence/function nếu câu lệnh cần?
5. Có bị RLS hoặc policy khác giới hạn hàng không?

## 8. PUBLIC và quyền mặc định

Trong PostgreSQL, `PUBLIC` là pseudo-role đại diện cho tất cả role. Cấp quyền cho `PUBLIC` có nghĩa mọi role đều nhận quyền đó theo cơ chế quyền của PostgreSQL.

Ví dụ:

```sql
GRANT CONNECT ON DATABASE sales_db TO PUBLIC;
```

Lệnh này cấp quyền CONNECT cho mọi role thông qua PUBLIC. Do quyền được cộng từ các nguồn, thu hồi CONNECT trực tiếp từ một role không loại bỏ quyền mà role đó vẫn nhận qua PUBLIC. Nếu muốn giới hạn kết nối, hãy đánh giá quyền hiện có, thu hồi CONNECT khỏi PUBLIC rồi cấp lại cho những role được phép một cách có chủ đích. Không nên cấp rộng chỉ vì muốn “mọi service đều chạy được”.

### 8.1. Kiểm tra quyền PUBLIC

Có thể thu hồi một quyền cụ thể:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Lệnh này là ví dụ hardening thường gặp. Trước khi áp dụng trong môi trường hiện hữu, cần kiểm tra phiên bản PostgreSQL, quyền đang được dùng bởi extension/migration và các ứng dụng phụ thuộc.

Không nên chạy một loạt `REVOKE ALL` trên toàn database mà chưa kiểm tra quyền và dependency. Có thể làm ngừng hoạt động các công cụ hợp lệ.

### 8.2. PUBLIC không phải một user cụ thể

Không thể đăng nhập với tên `PUBLIC`. Đây là tập hợp quyền được áp dụng cho tất cả role. Khi kiểm tra quyền hiệu lực, cần tính cả quyền trực tiếp, membership và quyền PUBLIC.

### 8.3. Default privileges không đồng nghĩa quyền PUBLIC

Quyền mặc định của đối tượng mới và quyền của PUBLIC là hai vấn đề khác nhau. Một role tạo đối tượng có thể có default privileges riêng; đồng thời DBMS cũng có một số quyền mặc định tùy loại đối tượng và phiên bản. Hãy kiểm tra catalog và tài liệu DBMS thay vì giả định tất cả object đều mặc định private.

## 9. Role membership và SET ROLE

Membership cho phép role nhận quyền từ role khác hoặc chuyển sang role đó theo cấu hình.

### 9.1. Membership để gom quyền

Ví dụ:

```sql
CREATE ROLE order_reader NOLOGIN;
GRANT USAGE ON SCHEMA app TO order_reader;
GRANT SELECT ON TABLE app.orders TO order_reader;

GRANT order_reader TO reporting_api;
```

`reporting_api` có thể nhận quyền đọc thông qua membership. Cách gom quyền giúp quản lý nhiều tài khoản theo nhóm nhiệm vụ.

### 9.2. SET ROLE

Nếu `app_migrator` có quyền chuyển sang `app_owner`:

```sql
SET ROLE app_owner;

CREATE TABLE app.migration_example (
    id BIGINT PRIMARY KEY
);

RESET ROLE;
```

Đối tượng tạo trong lúc role hiện tại là `app_owner` sẽ thuộc về role owner theo ngữ cảnh tạo đối tượng.

`SET ROLE` không phải là cách để runtime tự nâng quyền tùy ý. Quyền chuyển role phải được cấp có chủ đích và kiểm soát. Không cấp membership của `app_owner` cho tài khoản API chỉ để tránh lỗi permission.

### 9.3. INHERIT và SET trong phiên bản PostgreSQL

Cách membership được kế thừa và khả năng `SET ROLE` đã có thay đổi giữa các phiên bản PostgreSQL. Các phiên bản mới hỗ trợ tùy chọn membership như `INHERIT`, `SET` và `ADMIN` ở mức grant membership; các phiên bản cũ có mô hình thuộc tính role khác.

Khi triển khai:
- Đọc tài liệu đúng phiên bản.
- Không dựa vào giả định mặc định của một phiên bản khác.
- Kiểm tra `pg_has_role`, `SET ROLE` và quyền thực tế.
- Hạn chế `ADMIN OPTION` vì nó cho phép cấp membership tiếp.

## 10. Column privileges và view để giới hạn dữ liệu

Không phải ứng dụng nào cũng cần đọc mọi cột.

### 10.1. Cấp quyền theo cột

Ví dụ bảng khách hàng có email, tên và ghi chú nội bộ:

```sql
GRANT SELECT (customer_id, customer_name)
ON TABLE app.customers
TO reporting_api;
```

Role có thể đọc hai cột được cấp, nhưng không tự có quyền đọc `email` hoặc `internal_note` nếu không được cấp ở phạm vi khác.

Quyền cột hữu ích khi muốn giới hạn dữ liệu nhạy cảm, nhưng cần kiểm tra:
- Quyền SELECT cấp ở cấp bảng có bao trùm cột hay không.
- View/function có thể làm lộ dữ liệu qua đường khác không.
- Join và filter có cho phép suy luận thông tin nhạy cảm không.
- Ứng dụng có thật sự cần cột đó không.

### 10.2. View làm lớp giao diện dữ liệu

Ví dụ tạo view chỉ hiển thị dữ liệu báo cáo:

```sql
CREATE VIEW app.customer_summary AS
SELECT
    customer_id,
    customer_name,
    region_code
FROM app.customers;
```

Sau đó:

```sql
GRANT SELECT
ON app.customer_summary
TO reporting_api;
```

Có thể chỉ cấp quyền trên view và không cấp quyền trực tiếp trên bảng nguồn, tùy cơ chế view security và owner context của DBMS. Trong PostgreSQL, view thường kiểm tra quyền trên các bảng nền theo quyền của view owner (trừ các tùy chọn `security_invoker` và cơ chế liên quan). Cần thiết kế cẩn thận để view không trở thành đường vòng làm lộ dữ liệu.

### 10.3. View không thay thế row-level security

View giới hạn cột hoặc tạo hình dữ liệu. Nếu cần mỗi tenant/user chỉ nhìn thấy các hàng thuộc phạm vi của họ, có thể cần row-level security (RLS), view có predicate an toàn hoặc logic truy vấn phù hợp.

## 11. Owner, superuser và quyền vượt qua kiểm soát thông thường

PostgreSQL có một số danh tính/quyền đặc biệt:

- **Superuser:** bỏ qua phần lớn kiểm tra quyền và có khả năng quản trị toàn cluster.
- **Object owner:** kiểm soát đối tượng sở hữu; có quyền quản trị object theo cơ chế DBMS.
- **Role có BYPASSRLS:** có thể bỏ qua row-level security theo quy tắc PostgreSQL.
- **Role có CREATEROLE/CREATEDB:** có quyền quản trị role/database ở phạm vi tương ứng.

Không cấp các thuộc tính này cho tài khoản runtime thông thường.

### 11.1. Ownership và RLS

RLS là cơ chế lọc hàng dựa trên policy. Trong PostgreSQL, table owner thường được miễn kiểm tra RLS, trừ khi bật `FORCE ROW LEVEL SECURITY`; superuser và role có `BYPASSRLS` cũng có ngoại lệ.

Điều đó có nghĩa: nếu ứng dụng kết nối bằng owner role, policy RLS có thể không bảo vệ hàng theo cách bạn mong đợi. Tách owner và runtime role giúp giảm rủi ro này, nhưng phải kiểm tra policy, session identity và quyền thực tế.

### 11.2. RLS không thay thế quyền bảng

Để truy cập bảng, role vẫn cần privilege như SELECT/INSERT/UPDATE/DELETE. RLS thêm điều kiện hàng được phép thao tác; nó không tự cấp quyền truy cập bảng.

### 11.3. Không dùng superuser để xử lý lỗi permission

Khi ứng dụng gặp `permission denied`, hãy xác định:
- Database CONNECT.
- Schema USAGE.
- Table/column privilege.
- Sequence USAGE.
- Function EXECUTE.
- Role membership.
- Owner.
- RLS policy.
- `search_path`.

Nâng ứng dụng thành superuser có thể che lỗi thiết kế quyền và mở rộng phạm vi tác động.

## 12. Function SECURITY DEFINER và rủi ro search_path

PostgreSQL hỗ trợ function chạy với quyền của người tạo/owner thay vì quyền caller bằng `SECURITY DEFINER`. Đây là cơ chế mạnh nhưng cần thiết kế an toàn.

### 12.1. Ví dụ hàm nghiệp vụ

Giả sử ứng dụng chỉ được gọi function để ghi một yêu cầu:

```sql
CREATE FUNCTION app.request_refund(p_order_id BIGINT)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, app
AS $$
BEGIN
    UPDATE app.orders
    SET refund_requested = TRUE
    WHERE order_id = p_order_id;
END;
$$;
```

Sau đó cấp:

```sql
REVOKE ALL ON FUNCTION app.request_refund(BIGINT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.request_refund(BIGINT) TO orders_api;
```

Đây chỉ là minh họa về quyền function; function thực tế cần xác thực caller có quyền yêu cầu refund cho đơn đó, kiểm tra trạng thái và ghi audit. Nếu function có quyền owner rộng mà không kiểm tra đầu vào/ủy quyền, nó có thể trở thành đường leo thang đặc quyền.

### 12.2. Vì sao search_path quan trọng?

Nếu function SECURITY DEFINER tham chiếu đối tượng không schema-qualified, kẻ tấn công có thể lợi dụng một đối tượng cùng tên trong schema mà caller có quyền tạo/đặt trước trong `search_path`.

Biện pháp:
- Đặt `search_path` an toàn, cố định cho function.
- Schema-qualify các bảng, hàm và đối tượng quan trọng.
- Thu hồi CREATE trên schema mà caller không nên kiểm soát.
- Không cho role không tin cậy tạo đối tượng trong schema được tìm kiếm trước.
- Kiểm tra mọi dynamic SQL và tham số đầu vào.
- Chỉ cấp EXECUTE cho role cần thiết.

### 12.3. SECURITY DEFINER không phải giải pháp mặc định

Chỉ dùng khi cần một thao tác được kiểm soát chạy với quyền owner. Phần lớn ứng dụng có thể dùng quyền table/view/function thông thường. Mỗi SECURITY DEFINER function cần được review như một điểm biên bảo mật.

## 13. Tài khoản ứng dụng và quản lý thông tin xác thực

Một tài khoản database là danh tính kỹ thuật; password/token/certificate là thông tin xác thực dùng để chứng minh danh tính đó.

### 13.1. Không nhúng credential vào source code

Tránh:
- Hardcode mật khẩu trong file `.env` được commit.
- Ghi password trong SQL migration.
- Đưa credential vào log hoặc thông báo lỗi.
- Dùng cùng mật khẩu cho dev, staging và production.
- Chia sẻ tài khoản DBA cho cả nhóm.

Thay vào đó:
- Secret manager hoặc vault.
- Biến môi trường được inject từ hệ thống triển khai.
- Certificate hoặc workload identity nếu hạ tầng hỗ trợ.
- Quy trình rotation có kiểm thử.
- Phân quyền đọc secret theo service identity.

### 13.2. Xoay vòng mật khẩu/credential

Khi xoay credential:
1. Tạo/đưa secret mới vào secret manager.
2. Cập nhật cấu hình dịch vụ.
3. Xác minh kết nối bằng credential mới.
4. Chuyển traffic/worker sang phiên bản mới.
5. Thu hồi credential cũ sau khi xác nhận không còn client dùng.
6. Theo dõi lỗi xác thực và connection pool.
7. Ghi lại audit trail.

Nếu thay mật khẩu trực tiếp mà connection pool hoặc nhiều instance chưa cập nhật, dịch vụ có thể mất kết nối hàng loạt.

### 13.3. Tài khoản không còn sử dụng

Khi một dịch vụ ngừng hoạt động:
- Vô hiệu hóa LOGIN hoặc thu hồi credential.
- Xác minh không còn job/worker sử dụng.
- Thu hồi role membership và grants không còn cần.
- Xử lý ownership của object nếu tài khoản cũ sở hữu đối tượng.
- Giữ audit log theo chính sách.
- Xóa role chỉ sau khi xử lý dependency.

Không xóa role owner của schema chỉ vì tài khoản migration cũ đã nghỉ; chuyển ownership theo quy trình migration rõ ràng.

## 14. Audit: biết tài khoản nào đã làm gì

Phân tách account giúp audit log có ý nghĩa. Nếu mọi dịch vụ dùng một user chung, khó xác định hành động đến từ thành phần nào.

Nên theo dõi:
- Tên role đăng nhập.
- Database/schema/object liên quan.
- Thời điểm và nguồn kết nối.
- Câu lệnh/loại hành động theo chính sách log.
- Kết quả thành công/thất bại.
- Thay đổi GRANT/REVOKE/ALTER OWNER.
- Tác vụ migration.
- Kết nối bất thường hoặc quyền đặc biệt được dùng.

Không nên ghi mật khẩu, token, dữ liệu cá nhân hoặc payload nhạy cảm vào log. Audit cần cân bằng giữa khả năng điều tra, chi phí lưu trữ và bảo vệ riêng tư.

### 14.1. Kiểm tra owner và ACL trong PostgreSQL

Một số lệnh psql hữu ích:

```sql
\du
```

Liệt kê role và thuộc tính.

```sql
\dn+
```

Xem schema và quyền.

```sql
\dp app.*
```

Xem quyền trên bảng/view/sequence trong schema.

Có thể xem owner database:

```sql
SELECT
    datname,
    pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname = 'sales_db';
```

Xem owner của bảng:

```sql
SELECT
    schemaname,
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'app'
ORDER BY tablename;
```

Catalog và view cụ thể có thể khác theo phiên bản/quyền. Những truy vấn này là điểm bắt đầu kiểm tra, không thay thế audit đầy đủ quyền hiệu lực qua membership, PUBLIC và các cơ chế khác.

## 15. Thay đổi ownership an toàn

Khi chuyển giao ứng dụng hoặc chuẩn hóa role, có thể cần chuyển owner đối tượng từ một role cũ sang role owner mới.

Ví dụ:

```sql
ALTER TABLE app.orders OWNER TO app_owner;
```

Để đổi owner, role thực hiện phải đáp ứng điều kiện quyền theo PostgreSQL: thường cần có khả năng sở hữu hiện tại, quyền SET ROLE tới role mới và role mới có quyền tạo trên schema chứa đối tượng (cùng các điều kiện liên quan).

### 15.1. Chuyển owner không phải GRANT

`GRANT SELECT` chỉ cấp quyền đọc. `ALTER TABLE ... OWNER TO ...` thay đổi role sở hữu. Hai thao tác có mục tiêu khác nhau.

### 15.2. Chuyển owner theo nhóm đối tượng

Một migration ownership có thể cần xử lý:
- Tables.
- Views/materialized views.
- Sequences.
- Functions/procedures.
- Types.
- Schemas.
- Database.
- Large objects hoặc đối tượng mở rộng nếu có.

Không chỉ chuyển owner bảng mà quên sequence mặc định, function hoặc view phụ thuộc. Cần inventory và kiểm tra dependency trước/sau.

### 15.3. REASSIGN OWNED và DROP OWNED

PostgreSQL có các lệnh quản trị như `REASSIGN OWNED` và `DROP OWNED`, nhưng phạm vi tác động rộng hơn một bảng. Chỉ dùng sau khi hiểu chính xác role, database hiện tại và đối tượng bị ảnh hưởng. Không chạy `DROP OWNED` như cách “dọn quyền” nhanh trên production mà chưa review.

## 16. Những khác biệt khái niệm giữa DBMS

Mỗi sản phẩm có cách tổ chức account, schema và ownership khác nhau.

| DBMS | Danh tính | Ownership/permission khái quát |
|---|---|---|
| PostgreSQL | Role có/không có LOGIN; membership | Role sở hữu database/schema/object; GRANT/REVOKE trên đối tượng |
| MySQL | Account theo user và host | Privileges cấp theo global/database/table/column/routine; database/schema thường đồng nghĩa trong cách dùng |
| SQL Server | Server login và database user | Schema có owner; object permissions cấp cho database principal/role |
| Oracle | User và role | User sở hữu schema objects; quyền object/system và role được cấp theo mô hình Oracle |

Không thể dịch nguyên mô hình PostgreSQL `NOLOGIN owner role` sang mọi DBMS mà không xem cơ chế tương đương. Ý tưởng bảo mật vẫn tương tự: tách danh tính quản trị khỏi runtime và cấp quyền tối thiểu.

## 17. Ví dụ hoàn chỉnh: phân quyền ứng dụng bán hàng

Phần này tổng hợp một mẫu thiết kế đơn giản cho PostgreSQL. Chạy trong database thử nghiệm, với role quản trị đủ quyền tạo role/schema/object. Tên role và bảng là minh họa; cần điều chỉnh theo hệ thống thật.

### 17.1. Tạo role

```sql
CREATE ROLE sales_owner NOLOGIN;
CREATE ROLE sales_migrator LOGIN;
CREATE ROLE sales_api LOGIN;
CREATE ROLE sales_reporter LOGIN;
```

### 17.2. Cho migration runner khả năng chuyển sang owner

```sql
GRANT sales_owner TO sales_migrator;
```

Trong môi trường production, kiểm tra tùy chọn membership và chính sách `SET ROLE` theo phiên bản PostgreSQL.

### 17.3. Tạo schema và bảng dưới owner

```sql
SET ROLE sales_owner;

CREATE SCHEMA sales AUTHORIZATION sales_owner;

CREATE TABLE sales.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES sales.orders(order_id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

RESET ROLE;
```

### 17.4. Cấp quyền cho runtime API

```sql
GRANT CONNECT ON DATABASE sales_db TO sales_api;
GRANT USAGE ON SCHEMA sales TO sales_api;

GRANT SELECT, INSERT
ON TABLE sales.orders, sales.order_items
TO sales_api;

GRANT UPDATE (status)
ON TABLE sales.orders
TO sales_api;
```

Ví dụ dùng identity column nên không cấp quyền trực tiếp trên sequence nội bộ chỉ để insert. Nếu schema dùng `SERIAL` hoặc `DEFAULT nextval(...)` và ứng dụng cần gọi sequence, hãy xác định đúng sequence rồi cấp `USAGE` theo nhu cầu; tên thực tế có thể khác theo quy tắc đặt tên.

### 17.5. Cấp quyền đọc báo cáo

```sql
GRANT CONNECT ON DATABASE sales_db TO sales_reporter;
GRANT USAGE ON SCHEMA sales TO sales_reporter;
GRANT SELECT ON sales.orders, sales.order_items TO sales_reporter;
```

Không cấp INSERT/UPDATE/DELETE cho reporter nếu chỉ cần đọc.

### 17.6. Kiểm tra từ từng tài khoản

Kết nối bằng `sales_api`:
- Có thể SELECT/INSERT các bảng được cấp.
- Có thể UPDATE cột `status`.
- Không thể ALTER/DROP bảng.
- Không thể tạo bảng trong schema nếu không có CREATE.
- Không thể truy cập bảng khác khi chưa có quyền.

Kết nối bằng `sales_reporter`:
- Có thể SELECT bảng được cấp.
- Không thể INSERT/UPDATE/DELETE.
- Không thể tạo schema/object.

Kết nối bằng `sales_migrator`:
- Có thể chạy migration theo quy trình đã cấp.
- Có thể SET ROLE `sales_owner` khi membership cho phép.
- Không nên dùng tài khoản này cho traffic API.

Kết quả phải được kiểm chứng bằng kết nối thực tế với từng role; đọc lệnh GRANT không đủ để chứng minh quyền hiệu lực vì membership, PUBLIC, ownership và RLS cũng ảnh hưởng.

## 18. Checklist review quyền trước khi phát hành

### 18.1. Ownership

- [ ] Database owner là role quản trị phù hợp.
- [ ] Schema và bảng ứng dụng thuộc role owner không đăng nhập.
- [ ] Tài khoản runtime không sở hữu bảng/schema/database.
- [ ] Tài khoản runtime không có membership tới role owner hoặc role đặc quyền.
- [ ] Ownership của sequence/function/view cũng được kiểm tra.

### 18.2. Runtime privileges

- [ ] Mỗi dịch vụ có danh tính riêng hoặc nhóm quyền có ranh giới rõ.
- [ ] Chỉ cấp CONNECT cho database cần dùng.
- [ ] Chỉ cấp USAGE trên schema cần truy cập.
- [ ] Chỉ cấp SELECT/INSERT/UPDATE/DELETE cần thiết.
- [ ] Cân nhắc quyền theo cột khi cần giới hạn trường nhạy cảm.
- [ ] Chỉ cấp USAGE trên sequence nếu cần.
- [ ] Chỉ cấp EXECUTE trên function cần thiết.
- [ ] Không cấp CREATE trên schema cho runtime nếu không cần.
- [ ] Không cấp SUPERUSER, CREATEDB, CREATEROLE hoặc BYPASSRLS cho runtime.

### 18.3. Default privileges và membership

- [ ] Default privileges cấu hình cho đúng role thực sự tạo object.
- [ ] Đã phân biệt quyền đối tượng hiện có với đối tượng tương lai.
- [ ] Membership có phạm vi và mục đích rõ.
- [ ] SET ROLE/INHERIT theo phiên bản đã được kiểm thử.
- [ ] Không cấp ADMIN OPTION rộng nếu không cần.

### 18.4. Credential và audit

- [ ] Secret không nằm trong source code/log.
- [ ] Mỗi service có credential riêng và quy trình rotation.
- [ ] Tài khoản cũ được disable/revoke khi ngừng sử dụng.
- [ ] Có audit cho thay đổi quyền và ownership.
- [ ] Có kiểm tra quyền thực tế từ từng loại tài khoản.
- [ ] Có quy trình xử lý khi credential bị lộ.

## 19. Những sai lầm thường gặp

**“Có GRANT SELECT là trở thành owner.”** Không. SELECT chỉ cấp quyền đọc; owner có quyền kiểm soát đối tượng rộng hơn.

**“REVOKE ALL sẽ loại bỏ mọi quyền của role.”** Không nhất thiết. Ownership, superuser, membership, PUBLIC và các đường quyền khác vẫn có thể cho phép hành động.

**“Tài khoản API phải là owner để chạy SQL.”** Không. Runtime chỉ cần các quyền dữ liệu cần thiết; migration/admin có thể dùng role riêng.

**“NOLOGIN owner role không cần bảo vệ.”** Vẫn cần bảo vệ membership. Nếu runtime có thể SET ROLE sang owner, việc NOLOGIN không còn đủ để tách quyền.

**“GRANT ON ALL TABLES IN SCHEMA áp dụng cho bảng tương lai.”** Không. Nó áp dụng đối tượng hiện có; cần ALTER DEFAULT PRIVILEGES cho object được tạo sau.

**“Default privileges của owner tự áp dụng khi migrator tạo bảng.”** Không nếu current role tạo object là migrator. Phải cấu hình đúng role tạo hoặc SET ROLE owner trong migration.

**“USAGE trên schema cho phép tạo bảng.”** Không. CREATE là quyền khác.

**“CONNECT vào database là đọc được mọi bảng.”** Không. Cần schema và object privileges cùng các kiểm soát khác.

**“Foreign key hoặc primary key tự cấp quyền truy cập.”** Không. Constraint và privilege là hai cơ chế khác nhau.

**“Một tài khoản dùng chung dễ quản lý hơn nên an toàn hơn.”** Không. Nó làm khó audit, rotation và giới hạn thiệt hại khi credential bị lộ.

**“View luôn bảo vệ dữ liệu nguồn.”** Không nếu view/function được thiết kế hoặc owner context không phù hợp; cần kiểm tra security semantics và đường truy cập khác.

**“RLS thay thế GRANT.”** Không. RLS lọc hàng sau khi quyền bảng đã cho phép thao tác; role vẫn cần table privileges.

**“SECURITY DEFINER chỉ là cách sửa permission denied.”** Không. Nó chạy với quyền owner và có thể tạo đường leo thang đặc quyền nếu search_path/đầu vào/ủy quyền không an toàn.

**“Đổi owner chỉ là đổi tên hiển thị.”** Không. Ownership thay đổi quyền kiểm soát đối tượng và có thể ảnh hưởng migration, default privileges và quy trình quản trị.

**“Nếu kiểm thử bằng tài khoản DBA thành công thì runtime sẽ thành công.”** Không. DBA có quyền vượt trội; phải kiểm thử bằng đúng account runtime.

## 20. Bài tập thực hành

Dựa trên mô hình PostgreSQL trong bài. Hãy xác định quyền cần thiết trước khi xem đáp án.

### Bài 1. Phân biệt owner và grantee

Role `reporting_api` được GRANT SELECT trên bảng `app.orders`. Nó có trở thành owner không?

*Đáp án:* Không. Nó chỉ là grantee nhận quyền SELECT. Owner vẫn là role được DBMS ghi nhận là chủ sở hữu bảng.

### Bài 2. Tách owner role

Vì sao `app_owner` thường được tạo `NOLOGIN`?

*Đáp án:* Để role sở hữu đối tượng không được dùng trực tiếp làm tài khoản kết nối thường ngày. Migration runner có thể được cấp membership và SET ROLE theo quy trình; runtime không nên có đường nâng quyền này.

### Bài 3. Quyền kết nối

`orders_api` đã có SELECT trên bảng nhưng không có CONNECT trên database. Nó có thể kết nối bằng quyền SELECT không?

*Đáp án:* Không. CONNECT là quyền cấp database; SELECT không thay thế nó.

### Bài 4. Quyền schema

Một role có CONNECT database và SELECT bảng nhưng thiếu USAGE schema. Vì sao truy vấn `SELECT * FROM app.orders` có thể bị từ chối?

*Đáp án:* PostgreSQL cần quyền USAGE trên schema để phân giải/truy cập đối tượng trong schema, ngoài quyền trên bảng.

### Bài 5. USAGE và CREATE

Tài khoản API chỉ cần đọc/ghi các bảng có sẵn. Có nên cấp CREATE trên schema không?

*Đáp án:* Thường không. Cấp USAGE và quyền table cần thiết; CREATE dành cho role migration/owner nếu có nhu cầu.

### Bài 6. Quyền cột

Một API chỉ được đổi trạng thái đơn, không được sửa số tiền. Hãy minh họa quyền UPDATE phù hợp.

*Đáp án:*

```sql
GRANT UPDATE (status)
ON app.orders
TO orders_api;
```

Cần đảm bảo không có quyền UPDATE cấp ở table level hoặc membership khác mở rộng quyền hơn.

### Bài 7. Sequence

API insert vào bảng có identity/default sequence nhưng gặp lỗi permission denied trên sequence. Quyền nào cần kiểm tra?

*Đáp án:* Kiểm tra USAGE trên sequence tương ứng, cùng quyền INSERT trên bảng và quyền schema. Chỉ cấp quyền sequence cần thiết.

### Bài 8. Default privileges

Đã chạy GRANT SELECT ON ALL TABLES IN SCHEMA app cho reporter. Bảng tạo ngày mai có tự được cấp SELECT không?

*Đáp án:* Không. Cần ALTER DEFAULT PRIVILEGES cho role thực sự tạo bảng trong schema đó.

### Bài 9. Role tạo object

Default privileges được cấu hình FOR ROLE `app_owner`, nhưng migration runner tạo bảng mà không SET ROLE. Vì sao quyền mặc định có thể không áp dụng?

*Đáp án:* Default privileges gắn với role tạo đối tượng. Nếu current role tạo bảng là migration runner, cấu hình của app_owner không tự áp dụng như mong đợi.

### Bài 10. PUBLIC

GRANT SELECT ON app.customers TO PUBLIC có ý nghĩa gì?

*Đáp án:* Mọi role nhận quyền theo cơ chế PUBLIC có thể được SELECT bảng đó, trừ khi các kiểm soát khác ngăn cản. Đây là cấp quyền rộng, cần cân nhắc.

### Bài 11. Membership

`orders_api` được GRANT membership vào `app_owner`. Vì sao đây là rủi ro dù `app_owner` là NOLOGIN?

*Đáp án:* Runtime có thể có khả năng kế thừa hoặc SET ROLE sang owner theo membership options/version. NOLOGIN không ngăn role khác chuyển sang role đó nếu được phép.

### Bài 12. RLS

Bảng bật RLS nhưng ứng dụng kết nối bằng owner role. Vì sao policy có thể không lọc hàng như dự kiến trong PostgreSQL?

*Đáp án:* Table owner thường được miễn RLS trừ khi FORCE ROW LEVEL SECURITY; superuser/BYPASSRLS cũng có ngoại lệ. Runtime nên dùng role không sở hữu bảng và kiểm thử policy.

### Bài 13. SECURITY DEFINER

Một function SECURITY DEFINER tham chiếu bảng không schema-qualified và dùng search_path có schema do người dùng không tin cậy tạo object. Rủi ro là gì?

*Đáp án:* Có thể bị shadow object hoặc hàm cùng tên trong search_path để thực thi dưới quyền owner. Cố định search_path an toàn, schema-qualify và hạn chế CREATE.

### Bài 14. Tài khoản dùng chung

API, worker và báo cáo dùng cùng một database user. Nêu ba bất lợi.

*Đáp án:* Khó xác định dịch vụ thực hiện hành động; quyền phải rộng cho mọi nhu cầu; rotation/thu hồi một dịch vụ ảnh hưởng dịch vụ khác; khó giới hạn thiệt hại khi credential bị lộ.

### Bài 15. Đổi ownership

Một bảng đang thuộc `old_migrator`; cần chuyển sang `app_owner`. Dùng GRANT SELECT có đủ không?

*Đáp án:* Không. GRANT SELECT chỉ cấp quyền đọc. Cần quy trình ALTER TABLE OWNER TO hoặc công cụ chuyển ownership phù hợp, đồng thời xử lý dependency và các đối tượng liên quan.

### Bài 16. Runtime migration

Ứng dụng API cần chạy một câu ALTER TABLE trong lúc khởi động để tự thêm cột nếu thiếu. Thiết kế này có vấn đề gì?

*Đáp án:* Runtime phải có quyền schema/DDL rộng, làm tăng rủi ro. Tách migration ra khỏi tiến trình runtime; deployment runner có quyền thay đổi schema, API chỉ có quyền dữ liệu.

### Bài 17. View

Reporting chỉ cần tên khách và vùng, không cần email. Có thể dùng view thế nào?

*Đáp án:* Tạo view chỉ chọn customer_id, customer_name, region_code và cấp SELECT trên view cho reporting. Kiểm tra quyền trên view/bảng nền theo semantics DBMS, không cấp trực tiếp bảng nếu không cần.

### Bài 18. Review quyền hiệu lực

Vì sao đọc riêng các lệnh GRANT trong migration chưa đủ chứng minh runtime chỉ có quyền cần thiết?

*Đáp án:* Cần tính ownership, superuser, role membership, PUBLIC, default privileges, column grants, schema/database privileges, RLS và function/view security context. Kiểm thử bằng chính tài khoản runtime.

## 21. Ghi nhớ

- **Role** là đơn vị danh tính/quyền trong PostgreSQL; role có LOGIN dùng làm tài khoản, role NOLOGIN thường dùng làm nhóm quyền hoặc owner.
- **Owner khác grantee**: owner kiểm soát đối tượng; GRANT cấp quyền cụ thể như SELECT/INSERT/UPDATE/DELETE/EXECUTE.
- Quyền được kiểm tra theo nhiều lớp: **CONNECT database → USAGE schema → object/column/sequence/function privilege**, cùng membership và cơ chế bảo mật khác.
- **Tách owner và runtime**: dùng role owner NOLOGIN để sở hữu schema/object; migration runner có quyền thay đổi schema theo quy trình; API chỉ nhận quyền dữ liệu cần thiết.
- **Least privilege** giảm phạm vi thiệt hại: không dùng superuser/owner cho ứng dụng thường ngày, không cấp CREATE/DELETE/UPDATE nếu không cần.
- `GRANT ON ALL TABLES` tác động đối tượng hiện có; **ALTER DEFAULT PRIVILEGES** cấu hình quyền cho đối tượng tương lai được tạo bởi role xác định.
- **Role membership** có thể tạo đường kế thừa hoặc SET ROLE; phải kiểm tra cả quyền gián tiếp và tùy chọn membership.
- **PUBLIC** đại diện tất cả role; cấp quyền cho PUBLIC có phạm vi rộng.
- **RLS không thay table privilege**; owner/superuser/BYPASSRLS có ngoại lệ cần hiểu rõ.
- **SECURITY DEFINER** phải cố định search_path, schema-qualify đối tượng, kiểm tra đầu vào và chỉ cấp EXECUTE cần thiết.
- Tài khoản ứng dụng cần được tách theo dịch vụ, credential được quản lý/rotation an toàn và hành động quan trọng có audit.
- **Kiểm thử bằng đúng runtime account** mới xác minh được quyền thực tế; tài khoản DBA có thể che giấu lỗi phân quyền.

Một thiết kế ownership và tài khoản ứng dụng tốt giúp phân tách trách nhiệm quản trị schema với hoạt động nghiệp vụ, giới hạn quyền của từng dịch vụ và cải thiện khả năng audit. Hãy bắt đầu từ câu hỏi “dịch vụ này thực sự cần làm gì?”, sau đó cấp đúng quyền, đúng đối tượng, đúng thời điểm và kiểm chứng bằng danh tính sẽ chạy trong production.
