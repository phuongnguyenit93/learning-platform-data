# Database role: Cấp quyền tối thiểu tại tầng cơ sở dữ liệu

Trong một hệ thống SaaS, API `PATCH /reports/R42` đã xác thực người dùng và kiểm tra `report:update`. Nhưng nếu service kết nối PostgreSQL bằng tài khoản sở hữu toàn bộ database, hoặc một export worker có thể `SELECT *` mọi bảng, chỉ một lỗi SQL injection, RPC nội bộ hay truy vấn thiếu tenant cũng có thể mở quyền truy cập dữ liệu ngoài dự kiến. **Phân quyền ở application là cần thiết nhưng không đủ để giảm hậu quả khi lớp truy cập dữ liệu bị sử dụng sai.**

**Database role** là một danh tính/nhóm quyền **do hệ quản trị cơ sở dữ liệu (DBMS) quản lý**, dùng để xác định ai có thể kết nối, sử dụng schema, đọc hay thay đổi bảng, gọi function, thao tác sequence và thực hiện những tác vụ quản trị. Thiết kế database roles theo **least privilege** giúp giới hạn khả năng của từng workload: service đọc chỉ đọc, service cập nhật chỉ sửa trường và bảng được phép, migration có quyền DDL tách biệt, còn tài khoản quản trị mạnh không nằm trong đường request thông thường.

Bài thuộc chương **Data access**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trong toàn bộ module, ta học authorization theo **subject – action – resource – context**, RBAC/ABAC, quyền cấp đối tượng/tenant, enforcement ở server, policy, audit và kiểm thử lỗ hổng truy cập. Ở đây, trọng tâm là **role và privilege thực thi tại database**, đồng thời giải thích ranh giới giữa database RBAC, quyền nghiệp vụ của user và Row-Level Security (RLS).

Ví dụ SQL dùng **PostgreSQL** để minh họa; MySQL, SQL Server, Oracle và các hệ quản trị khác có mô hình/grant syntax không hoàn toàn giống nhau. Không chạy trực tiếp những lệnh `CREATE ROLE`, `REVOKE` hay `ALTER TABLE` trong cơ sở dữ liệu sản xuất khi chưa kiểm kê quyền, dependency và phương án khôi phục.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **database role/login**, **application user/role**, service account và PostgreSQL ownership.
2. Giải thích vì sao DB privilege là **lớp phòng vệ bổ sung**, không tự thay thế RBAC/ABAC, tenant/object/field authorization tại server.
3. Thiết kế role tối thiểu cho **reader, writer, export worker, migration và administration** với quyền phù hợp.
4. Hiểu `LOGIN`, `NOLOGIN`, `GRANT`, `REVOKE`, role membership, schema `USAGE`, bảng, cột, sequence, function và `PUBLIC`.
5. Tránh các điểm leo thang như login runtime sở hữu bảng, `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, `SECURITY DEFINER` và grant thừa.
6. Kết hợp database roles với **tenant-bound queries**, RLS, nguồn actor/tenant đáng tin, transaction và connection pooling.
7. Xây phương án kiểm toán quyền, phát hiện privilege drift và kiểm thử cả positive/negative, bao gồm lối truy cập DB trực tiếp.

## 2. Role ở database là gì?

PostgreSQL dùng khái niệm **role** thống nhất cho user và nhóm quyền. Role có thuộc tính `LOGIN` có thể đăng nhập nếu có phương thức xác thực/cấu hình phù hợp; role `NOLOGIN` thường được dùng như **nhóm privilege**, không dùng làm tài khoản kết nối.

```sql
-- Ví dụ nguyên lý; các role chưa được gán quyền dữ liệu.
CREATE ROLE svc_report_reader NOLOGIN;
CREATE ROLE app_api_read LOGIN;

-- Gán các privilege của nhóm cho account đăng nhập.
GRANT svc_report_reader TO app_api_read;
```

Một role có thể sở hữu object, nhận grant hoặc là thành viên của role khác. PostgreSQL cũng có role đặc biệt `PUBLIC`, biểu diễn **tất cả roles** để nhận những privilege mặc định hoặc được grant rộng.

### Ba từ dễ bị dùng lẫn

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Application user** | `user:alice` | Người thật đăng nhập vào ứng dụng; được kiểm RBAC/ABAC, owner/ACL theo tenant |
| **Workload/database login** | `app_api_read` | Credential mà một service dùng để kết nối DB |
| **Database group role** | `svc_report_reader` | Tập quyền SELECT/USAGE được gán cho database login |

Trong hệ thống có connection pool, **nhiều application users thường chia sẻ cùng một database login**. DB có thể chỉ thấy `app_api_read`, không tự biết query này đến từ Alice hay Bob. Vì vậy grant SELECT cho `app_api_read` **không có nghĩa Alice được xem mọi row mà login này đọc được**: application PEP phải kiểm actor/action/resource/tenant, còn RLS có thể bổ sung ranh giới khi thiết kế đúng.

### Authentication và authorization ở hai tầng

```text
User Alice -- authn application --> Report API
      |                              |
      |  app RBAC/ABAC: report:read   | DB credential: app_api_read
      v                              v
  Được xem R42?               PostgreSQL role privileges
      |                              |
      +-------- service PEP ---------+
                     |
           SQL/RLS/DB constraints
                     |
              Authorized data
```

**Kết nối DB thành công chỉ chứng minh database credential hợp lệ**, không chứng minh ứng dụng đã cấp quyền object cho người dùng cuối. Ngược lại, user có `report:read` trong ứng dụng cũng không tự được cấp `CREATE TABLE` hoặc DB `SUPERUSER`.

## 3. Các lớp privilege trong PostgreSQL

Quyền DB được cấp trên những loại object khác nhau:

| Đối tượng | Privilege thường gặp | Tác động cần hiểu |
|---|---|---|
| **Database** | `CONNECT`, `CREATE`, `TEMPORARY` | Kết nối, tạo schema, tạo temporary table theo phạm vi |
| **Schema** | `USAGE`, `CREATE` | Truy cập tên object trong schema, hoặc tạo object mới |
| **Table/view** | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Đọc/sửa row, xóa/truncate, tạo FK/trigger theo quyền |
| **Column** | `SELECT (col)`, `UPDATE (col)`, `INSERT (col)` | Giới hạn những cột được đọc/ghi theo phép tương ứng |
| **Sequence** | `USAGE`, `SELECT`, `UPDATE` | Sử dụng/thao tác giá trị sequence; ảnh hưởng ID khi insert |
| **Function/procedure** | `EXECUTE` | Gọi code DB, có thể chứa logic truy cập hoặc side effect |
| **Role membership** | `GRANT role TO other_role` | Cho role khác thừa hưởng/sử dụng quyền theo membership options |
| **Ownership** | Owner của bảng/schema/function | Có quyền quản lý object và thường có thể grant/alter/drop; không đơn thuần là SELECT |

Quyền tùy DBMS và phiên bản. **Không cấp `ALL PRIVILEGES` hoặc `SUPERUSER` chỉ để một service đọc bảng**; hai mức đó mở khả năng rộng hơn rất nhiều so với truy vấn mong muốn.

### Một số khác biệt quan trọng

- Có `USAGE ON SCHEMA` **không tự có SELECT** trên bảng bên trong. Tương tự, có `SELECT ON TABLE` nhưng thiếu `USAGE` cần thiết trên schema có thể không truy cập object như dự kiến.
- Có `UPDATE (title)` không tự được phép cập nhật `owner_id` hoặc `tenant_id`. Nhưng câu UPDATE có điều kiện tham chiếu cột khác có thể cần **SELECT privilege trên các cột được tham chiếu**.
- Cấp quyền trên **bảng** không luôn đồng nghĩa quyền gọi sequence hoặc function liên quan; phải xem từng loại object.
- Privilege `TRUNCATE` khác `DELETE`: có thể xóa toàn bộ dữ liệu mà không tuân theo row filter như DELETE. Không cấp cho runtime tùy tiện.
- **Table owner** có quyền quản trị object khác với người chỉ được `GRANT UPDATE`; vận hành bằng owner login tạo bề mặt tấn công lớn.
- Các thuộc tính role như `SUPERUSER`, `BYPASSRLS`, `CREATEROLE` hoặc `CREATEDB` là **năng lực ở cấp role**, không phải một grant SELECT thông thường.

## 4. Database role khác role nghiệp vụ của ứng dụng

Giả sử ứng dụng có role `finance_viewer@alpha`, `finance_editor@alpha` và `tenant_admin@beta`. PostgreSQL có `app_api_read`, `app_api_write`, `svc_report_reader` và `svc_report_writer`.

| Bài toán | Quyết định ở application/service | Biện pháp ở database |
|---|---|---|
| Alice có đọc R42 của Bob không? | `report:read`, owner/ACL, tenant, classification | Tài khoản đọc có SELECT những cột cần; RLS có thể lọc row |
| Alice có sửa title R42 không? | `report:update` và object/status policy | Writer chỉ UPDATE cột title/version, query có tenant/owner/version predicate |
| Tenant alpha có được thấy dữ liệu beta không? | Membership, active tenant và resource tenant | RLS hoặc tenant-bound SQL/partitioning giới hạn row |
| Report mới có thể tạo trong project P7? | `report:create`, quyền trên parent và quota | Login tạo chỉ có INSERT phù hợp, constraint và tenant predicate |
| Service có thể thay đổi cấu trúc bảng không? | Không phải quyền của user cuối | DDL chỉ dành cho migration role |
| Ai được cấp DB role SELECT thêm bảng mới? | Quy trình IAM/DBA, code review và approval | `GRANT`/ownership do người có quyền quản trị thực hiện |

**Một role DB rất hẹp không thể tự nhận diện mọi user ứng dụng**, nhưng nó giảm **khả năng tối đa** của service nếu service bị khai thác. Một permission application tốt không bù được việc runtime credential có thể `DROP TABLE`; ngược lại, một SELECT grant ở DB không bù được một endpoint thiếu kiểm owner.

## 5. Nguyên tắc thiết kế role theo workload

Khi phân chia quyền, không nên đặt một tài khoản `app_user` vừa chạy migration, vừa đọc dữ liệu khách hàng, vừa duyệt hóa đơn, vừa xuất toàn bộ báo cáo.

| Workload | Nên có | Thường không cần |
|---|---|---|
| **API đọc** | `CONNECT`, schema `USAGE`, `SELECT` trên cột/view cần thiết | `UPDATE`, `DELETE`, `CREATE`, owner privilege |
| **API ghi title** | Đọc metadata phục vụ guard; `UPDATE (title, version)` trên report | `UPDATE (owner_id, tenant_id, status)`, DDL, admin |
| **Export worker** | Quyền SELECT trên projection được phép và job metadata | Quyền sửa bảng nghiệp vụ, SELECT mọi cột nhạy cảm |
| **Approval worker** | Thực thi command được cấp; chỉ update cột/state cần thiết | Quyền export toàn tenant hoặc tạo database role |
| **Migration/deploy** | DDL có kiểm soát trên schema ứng dụng trong thời gian deploy | Long-lived credential trong runtime request |
| **DBA/break-glass** | Quản trị/troubleshooting theo workflow phê duyệt | Tài khoản thường dùng trong code hoặc pool |
| **Analytics** | Read replica, view/aggregate và quyền giới hạn | Kết nối trực tiếp tới bảng chứa toàn bộ secrets/PII |

### Tách **role nhóm** và **login thực thi**

Ví dụ: `svc_report_reader` chứa privilege SELECT; `app_api_read` là login của read API được cấp membership trong reader. Khi cần thu hồi quyền đọc, có thể chỉnh grant của group role hoặc revoke membership mà không đổi từng truy vấn. Nhưng **group role quá rộng** hoặc một login được grant nhiều group role vẫn làm tăng bề mặt quyền.

**Kế hoạch role là một loại policy:** cần version, review, test trước khi rollout và audit các thay đổi GRANT/REVOKE; đừng để deployment tự cấp lại quyền đã chủ động thu hồi.

## 6. Role ownership: Ai thực sự sở hữu các object?

Trong PostgreSQL, object owner có khả năng quản trị mạnh: thay đổi định nghĩa, cấp quyền, và trong nhiều trường hợp có khả năng tác động tới row security. Không nên để login runtime **là owner** của bảng nó chỉ cần đọc/sửa.

Một mô hình:

```text
DBA / bootstrap authority
   ├── app_owner (NOLOGIN)            ── sở hữu schema/tables/functions
   │      ▲
   │      └── app_migrator (LOGIN)    ── SET ROLE khi deploy có kiểm soát
   ├── svc_report_reader (NOLOGIN)   ── SELECT cột cho phép
   │      └── app_api_read (LOGIN)    ── quyền phục vụ read requests
   └── svc_report_writer (NOLOGIN)   ── SELECT metadata + UPDATE cột hẹp
          └── app_api_write (LOGIN)   ── quyền phục vụ write requests
```

`app_owner` không đăng nhập trực tiếp. `app_migrator` dùng cơ chế deploy/secret tách biệt, **không** xuất hiện trong connection pool của API; trong khi `app_api_read`/`app_api_write` không thể sở hữu hoặc ALTER bảng.

### Cẩn trọng role membership và `SET ROLE`

Role membership có thể cho phép một role **sử dụng quyền của role khác** theo tùy chọn inheritance/`SET ROLE`. `NOINHERIT` trên login có thể ngăn thừa hưởng tự động theo một số cấu hình, nhưng **không phải tường lửa quyền** nếu login vẫn được phép `SET ROLE` sang role mạnh. Với PostgreSQL phiên bản mới, các tùy chọn membership như `INHERIT`/`SET` cần được review; không cho runtime là member của `app_owner` hoặc admin role chỉ vì “không kế thừa mặc định”.

**Nguyên tắc:** xem cả **role attributes**, **role membership graph**, **quyền SET ROLE** và **object ownership** khi kiểm privilege; chỉ đếm các dòng `GRANT SELECT` là thiếu.

## 7. Ví dụ PostgreSQL: Bootstrap role và schema

Giả sử một database thử nghiệm tên `authz_lab` được DBA chuẩn bị sẵn. Ta cần bảng `app.reports` trong schema riêng `app`. Các đoạn SQL sau minh họa **các bước khác nhau và danh tính thực thi khác nhau**; không chạy bằng một runtime login hoặc copy nguyên vào production.

### 7.1. DBA tạo role, giới hạn thuộc tính mạnh

```sql
-- Thực hiện bởi DBA/bootstrap authority, KHÔNG phải runtime service.
CREATE ROLE app_owner NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_migrator LOGIN NOINHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE svc_report_reader NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE svc_report_writer NOLOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_api_read LOGIN INHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

CREATE ROLE app_api_write LOGIN INHERIT
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- Membership: runtime chỉ nhận role nghiệp vụ hẹp.
GRANT svc_report_reader TO app_api_read;
GRANT svc_report_writer TO app_api_write;

-- Migration có thể SET ROLE sang app_owner theo grant và chính sách.
GRANT app_owner TO app_migrator;
```

Password/credential của các `LOGIN` phải được quản lý qua secret manager/IAM/workload identity hoặc quy trình cấp credential phù hợp, không hardcode trong migration/SQL repo. Có role `LOGIN` **không có nghĩa mọi kết nối sẽ thành công**: `pg_hba.conf`, authentication, TLS/network policy và quyền `CONNECT` vẫn quan trọng.

**Lưu ý về membership:** PostgreSQL có semantics và tùy chọn grant role thay đổi theo phiên bản; cần kiểm người thừa hưởng, `SET ROLE` và role admin option trong hệ thống thực. Mục tiêu của ví dụ: runtime logins không được làm member của owner/migration role, không có `SUPERUSER` hoặc `BYPASSRLS`.

### 7.2. Tách quyền kết nối khỏi quyền tạo object

```sql
-- Áp dụng trong một DB thử nghiệm mới, sau khi review các hệ thống
-- đã phụ thuộc quyền mặc định của PUBLIC.
REVOKE ALL PRIVILEGES ON DATABASE authz_lab FROM PUBLIC;

GRANT CONNECT ON DATABASE authz_lab
TO app_api_read, app_api_write, app_migrator;

-- DBA hoặc DB owner tạo schema sở hữu bởi role NOLOGIN.
CREATE SCHEMA app AUTHORIZATION app_owner;

-- Không cho mọi role tự tạo object trong schema của ứng dụng.
REVOKE ALL ON SCHEMA app FROM PUBLIC;
```

`REVOKE ... FROM PUBLIC` là biện pháp kiểm soát privilege mặc định, **không tự thu hồi các grant đã cấp riêng** cho role khác hoặc những đường thông qua membership. Trong một database đã có ứng dụng và extension, thay đổi privilege trên database/schema mà không kiểm kê có thể làm gián đoạn hệ thống. Ví dụ giả định một môi trường sạch do DBA kiểm soát.

### 7.3. Migration tạo bảng dưới owner role

Trong **kết nối deploy được xác thực là `app_migrator`**, migration có thể `SET ROLE` sang `app_owner` rồi tạo object:

```sql
BEGIN;
SET LOCAL ROLE app_owner;

CREATE TABLE app.reports (
  id               TEXT PRIMARY KEY,
  tenant_id        TEXT NOT NULL,
  owner_id         TEXT NOT NULL,
  title            TEXT NOT NULL,
  status           TEXT NOT NULL
                     CHECK (status IN ('draft', 'submitted', 'locked')),
  classification   TEXT NOT NULL DEFAULT 'internal'
                     CHECK (classification IN ('internal', 'restricted')),
  version          BIGINT NOT NULL DEFAULT 1
                     CHECK (version >= 1)
);

CREATE INDEX reports_tenant_owner_idx
ON app.reports (tenant_id, owner_id, id);

COMMIT;
```

Vì `app_owner` sở hữu bảng, login `app_api_write` **không cần sở hữu bảng để UPDATE**. Các thay đổi schema nên chạy qua pipeline deploy tách credential, có code review/approval và kiểm tra migration. Dùng `SET LOCAL ROLE` trong transaction chỉ là một cách giới hạn role cho bước migration; không đưa quyền `SET ROLE app_owner` vào workload thông thường.

### 7.4. Chỉ grant privilege thực sự cần

Sau khi bảng đã tồn tại, DBA hoặc `app_owner` cấp quyền:

```sql
-- Không cấp quyền table rộng cho PUBLIC.
REVOKE ALL ON TABLE app.reports FROM PUBLIC;

GRANT USAGE ON SCHEMA app
TO svc_report_reader, svc_report_writer;

-- Read API chỉ cần một tập cột không nhạy cảm.
GRANT SELECT (id, tenant_id, title, status, version)
ON TABLE app.reports TO svc_report_reader;

-- Write API cần đọc metadata cho WHERE/RETURNING và sửa title/version.
GRANT SELECT (id, tenant_id, owner_id, title, status, classification, version)
ON TABLE app.reports TO svc_report_writer;

GRANT UPDATE (title, version)
ON TABLE app.reports TO svc_report_writer;
```

**Kết quả mong đợi:**

- `app_api_read` không được `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` hoặc ALTER bảng.
- `app_api_write` có thể cập nhật `title`/`version` nếu vượt qua các điều kiện SQL/RLS, **không tự được sửa `owner_id`, `tenant_id`, `status` hoặc `classification`**.
- Cả hai không được `CREATE` object trong schema `app`.
- Nếu một report được phân loại restricted, privilege `SELECT (title)` trên DB **chưa tự biết clearance của người dùng**. Application PEP/RLS phải xét điều kiện tương ứng.

Việc tách role **không buộc mọi hệ thống phải mở hai connection pool**; có thể áp kiến trúc ít pool hơn nếu cân bằng vận hành/rủi ro, nhưng cần đo quyền thực tế mà mỗi credential sở hữu. Role writer hẹp hơn một `app_user` toàn quyền mang lại giảm rủi ro rõ ràng.

## 8. Cấp quyền theo cột: Một lớp bảo vệ quan trọng nhưng có giới hạn

Nếu một API chỉ sửa tiêu đề, không lý do gì database login đó được `UPDATE owner_id` hoặc `UPDATE status`.

```sql
-- Cấp phép để chỉnh sửa tiêu đề và optimistic version.
GRANT UPDATE (title, version)
ON TABLE app.reports TO svc_report_writer;

-- Ví dụ các thao tác không nên thực hiện được bởi writer:
-- UPDATE app.reports SET owner_id = 'attacker' WHERE id = 'R42';
-- UPDATE app.reports SET status = 'submitted' WHERE id = 'R42';
```

**Nhưng column privilege không thay thế object-level authorization.** Nếu writer được `UPDATE (title)`, nó có thể cố sửa title **của mọi row** nếu thiếu tenant/owner predicate/RLS. Hạn chế cột chỉ ngăn sửa **loại dữ liệu**, không ngăn truy cập **dòng không thuộc quyền**.

### SELECT trên cột khác UPDATE trên cột

Một câu lệnh:

```sql
UPDATE app.reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :canonicalReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedActorId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, version;
```

phải có quyền `UPDATE` các cột được ghi, và có thể cần `SELECT` trên cột được tham chiếu trong `WHERE`, biểu thức hoặc `RETURNING`. Đây là lý do group `svc_report_writer` trong ví dụ được cấp `SELECT` các cột metadata cần thiết. **Không giải quyết lỗi thiếu quyền bằng cách grant `SELECT ON ALL TABLES`**; xác định đúng cột và thao tác.

### Field-level business policy vẫn thuộc service

Một role DB được `SELECT title` không tự quyết định user Alice có được thấy title của R99 (BOLA), hay một cột `finance_estimate` có được tiết lộ trong export. Query cần tenant/object predicates hoặc RLS, còn serializer/API phải allowlist field theo quyền user và purpose. View chứa dữ liệu derived/aggregate cũng cần được review để tránh inference qua count/filter/sort.

## 9. `PUBLIC`, default privileges và privilege drift

Một database có thể cấp một số quyền mặc định cho `PUBLIC`. PostgreSQL thường cho phép `EXECUTE` trên function mới đối với `PUBLIC` theo mặc định; quyền mặc định trên database/schema còn phụ thuộc phiên bản và cách thiết lập. Một function `SECURITY DEFINER` bị mọi user gọi là rủi ro nếu nó thực hiện thao tác bằng quyền owner.

### Kiểm kê các đường quyền

Không chỉ xem `GRANT SELECT` trong một migration; cần xét:

1. **Direct grant:** quyền cấp trực tiếp cho login hoặc group role.
2. **Role membership:** login có thể thừa hưởng/set role khác hay không?
3. **Object ownership:** login hoặc role reachable có sở hữu bảng/function không?
4. **`PUBLIC`:** có privilege được cấp cho mọi role không?
5. **Default privileges:** bảng/function/sequence tạo trong tương lai có tự nhận grant mới không?
6. **Views/functions/triggers:** quyền gián tiếp qua SQL code hoặc security-definer path.
7. **Superuser/BYPASSRLS/CREATEROLE:** thuộc tính role mở đặc quyền ngoài grant thông thường.

### Đặt mặc định thận trọng với function mới

```sql
-- Chạy bởi owner/DBA phù hợp, trong phạm vi role tạo function.
-- Đây là DEFAULT privileges toàn cục cho function tương lai
-- được tạo bởi app_owner (không thêm IN SCHEMA ở ví dụ này).
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- Thu hồi EXECUTE rộng trên các function ĐÃ có trong schema app.
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA app FROM PUBLIC;
```

Default privileges áp cho **object tạo sau này bởi role cụ thể**; chúng không tự thay đổi các object đã tạo hoặc object do role tạo khác. Một `ALTER DEFAULT PRIVILEGES ... IN SCHEMA` cũng **không nên được hiểu** là có thể phủ định mọi default grant toàn cục; cần hiểu thứ tự và scope của grant/revoke. Nên test bằng **một function được tạo mới trong môi trường thử nghiệm**.

### Cẩn trọng tự cấp SELECT cho mọi bảng mới

```sql
-- CẦN REVIEW: tự động mở SELECT trên tất cả cột của bảng mới.
-- ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
-- GRANT SELECT ON TABLES TO svc_report_reader;
```

Lệnh minh họa trên có thể khiến một bảng mới chứa `api_secret` hoặc `salary` trở thành đối tượng mà role reader có thể SELECT **mọi cột**. Nếu chính sách yêu cầu **column allowlist**, hãy cấp quyền rõ trong migration, dùng view tối thiểu đã review, hoặc thiết kế default grant phù hợp. **Đừng coi default privileges là thay thế việc review schema và dữ liệu nhạy cảm mới.**

### Thu hồi quyền cần kiểm cả inheritance

`REVOKE SELECT ON app.reports FROM app_api_read` sẽ không có tác dụng như kỳ vọng nếu login vẫn **thừa hưởng SELECT từ `svc_report_reader`**. Cần xác định grant source hoặc revoke membership đúng scope, rồi kiểm effective privilege. Tương tự, revoke một grant trực tiếp không chắc chặn owner hoặc một đường qua function `SECURITY DEFINER`.

## 10. Role membership, `SET ROLE` và connection pooling

Các connection pools tái sử dụng PostgreSQL sessions; server có thể phục vụ nhiều application users/tenants qua một database login. Rủi ro xuất hiện khi session bị thay đổi role, tenant setting, search path hoặc biến context mà request sau vô tình kế thừa.

```sql
-- Chỉ minh họa trong môi trường có quyền kiểm thử.
SELECT current_user, session_user;

-- current_user phản ánh execution role hiện tại,
-- session_user là login gốc trong một kết nối thông thường.
-- SET ROLE thay execution privilege context theo membership được phép.
```

Không chuyển giữa `app_api_read`, `app_api_write` và `app_owner` trong cùng một pool runtime bằng tham số do client quyết định. Một role dù mặc định `NOINHERIT` nhưng **có thể SET ROLE sang owner** vẫn là đường đặc quyền nếu bị lạm dụng.

### Chiến lược an toàn cho pool

- Tách connection pools/credentials cho workload có **mức quyền khác nhau**, đặc biệt migration và runtime.
- Nếu dùng session/transaction local settings cho tenant/actor, **gán bởi service từ ngữ cảnh đã xác minh**, không từ header/body không kiểm.
- Dùng transaction scope (ví dụ `SET LOCAL` hoặc `set_config(..., true)`) để giảm rủi ro context tồn tại sang request sau; rollback/cleanup đúng khi lỗi.
- Không cho user input tùy ý tham gia câu `SET ROLE`, SQL identifier, `search_path` hoặc query string.
- Test pool reuse xen kẽ user alpha/beta, đồng thời request, worker và lỗi transaction.
- Audit database login/caller, nhưng audit ứng dụng phải giữ **actor thực**: database có thể chỉ thấy một service login.

**Tách credential là lớp kiểm soát quan trọng hơn việc đặt tên role hay biến context.** Một login có thể chuyển sang owner/admin thông qua membership sẽ không thực sự đạt least privilege khi kẻ tấn công có thể thực thi SQL tùy ý.

## 11. Row-Level Security: Bảo vệ từng dòng theo role và context

PostgreSQL **Row-Level Security (RLS)** cho phép gắn policy lọc những row được `SELECT`/`UPDATE`/`DELETE` hoặc kiểm những row được `INSERT`/`UPDATE`, bên cạnh kiểm privilege trên table. RLS hữu ích cho tenant isolation và owner-based scoping, nhưng **không tự biết application user** nếu tất cả requests dùng chung DB login mà application không thiết lập context an toàn.

Ví dụ tập trung vào hai login `app_api_read` và `app_api_write` trong một trusted backend. Policy minh họa **owner-only**, chưa hỗ trợ ACL chia sẻ hoặc classification; những điều kiện này cần bổ sung nếu policy sản phẩm yêu cầu.

### 11.1. Enable và định nghĩa policy

```sql
-- Chạy ở migration/owner context có quyền.
ALTER TABLE app.reports ENABLE ROW LEVEL SECURITY;

-- Buộc cả table owner đi qua RLS trong truy vấn thông thường.
-- SUPERUSER/BYPASSRLS vẫn có ngoại lệ; owner vẫn có quyền quản trị policy.
ALTER TABLE app.reports FORCE ROW LEVEL SECURITY;

CREATE POLICY reports_owner_read
ON app.reports
FOR SELECT
TO svc_report_reader, svc_report_writer
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
);

CREATE POLICY reports_owner_update
ON app.reports
FOR UPDATE
TO svc_report_writer
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
);
```

Nếu context chưa được thiết lập, phép so sánh với `NULL` hoặc chuỗi rỗng không thành `TRUE`, nên những row không đáp ứng policy không được trả/ghi. Nhưng điều này **chỉ đúng nếu không có policy permissive khác mở rộng phạm vi**, hoặc database role được miễn RLS.

### 11.2. Query trong transaction có context từ server

```sql
BEGIN;

-- Chỉ server lấy tenant/actor từ identity đã xác minh mới đặt context.
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

SELECT id, tenant_id, title, status, version
FROM app.reports
WHERE id = 'R42';

COMMIT;
```

Tham số thứ ba của `set_config` là `true` đặt giá trị cục bộ cho **transaction hiện hành**, giảm nguy cơ một connection trong pool giữ tenant/actor của request trước. Service thực tế phải dùng **parameterized queries** và một transaction-bound connection cho cả set context lẫn query; không nối chuỗi tenant/user vào SQL.

**Giới hạn rất quan trọng:** Custom settings như `app.tenant_id`, `app.actor_id` trong ví dụ **có thể được một database session đặt bằng SQL**. Chúng **không phải chứng cứ chống giả mạo** nếu người dùng hoặc một workload không đáng tin có quyền gửi SQL tùy ý dưới cùng login. Trong kiến trúc backend đáng tin, service phải kiểm session/user/tenant trước khi đặt; đối với truy cập DB trực tiếp của user không tin cậy, cần một mô hình isolation khác (ví dụ login theo principal/tenant với quyền được cấp đúng, proof được DB xác minh, hoặc boundary ở application có kiểm soát). **RLS bằng custom GUC không chữa được lỗi SQL injection cho phép kẻ tấn công sửa GUC.**

### 11.3. RLS không thay thế table/column privileges

Người dùng DB `app_api_read` vẫn cần quyền `SELECT` trên đúng cột; có RLS policy mà không có `SELECT` thì vẫn bị từ chối. Người dùng DB `app_api_write` chỉ có `UPDATE (title, version)`; dù policy cho row, họ vẫn không được `UPDATE owner_id` theo grant mẫu. **Privilege là cửa cấp object/cột; RLS là bộ lọc theo row.**

### 11.4. Policy combination có thể mở quyền ngoài dự kiến

PostgreSQL có cách kết hợp nhiều RLS policies, trong đó các **permissive policies** thường được kết hợp theo điều kiện **OR**, còn **restrictive policies** áp điều kiện bổ sung. Nếu một người vô tình thêm:

```sql
-- KHÔNG TRIỂN KHAI: policy demo cho thấy một lỗi.
-- CREATE POLICY reports_allow_all_read
-- ON app.reports FOR SELECT TO PUBLIC USING (true);
```

thì một policy SELECT quá rộng có thể khiến role có SELECT privilege thấy nhiều row hơn mong muốn, bởi nó mở rộng tập row phù hợp. Khi triển khai nhiều chính sách tenant, ownership, team và ACL, cần xác định **hợp** hay **giao** của các điều kiện trong policy engine/DB. Một cách tiếp cận thận trọng là bảo đảm tenant boundary luôn là **điều kiện không thể bypass**, không phải một policy permissive có thể bị OR với `USING (true)`.

### 11.5. Ai có thể vượt RLS?

PostgreSQL superuser hoặc role có `BYPASSRLS` có thể bỏ qua row security. Table owner thường có ngoại lệ đối với RLS trừ khi dùng `FORCE ROW LEVEL SECURITY`; tuy nhiên owner vẫn có năng lực **ALTER/DISABLE policy** nếu được phép. Đừng dùng owner/superuser login cho runtime rồi xem RLS là lớp cô lập chắc chắn.

Test thực tế phải xác minh **`current_user` và effective role membership** trong connection pool, và kiểm role runtime **không** sở hữu bảng, **không** có `BYPASSRLS`, **không** SET ROLE sang một privileged owner. RLS cũng không phải cơ chế bảo vệ field-level, function-level hoặc MFA.

## 12. Cấp quyền dùng function, view và rủi ro `SECURITY DEFINER`

Đôi khi một service chỉ nên được gọi function hoặc view thay vì truy cập bảng trực tiếp. Đây là cách giới hạn bề mặt SQL nếu **hàm/view được thiết kế an toàn**.

### Function `SECURITY INVOKER` và `SECURITY DEFINER`

| Kiểu | Quyền khi thực thi | Điểm cần xét |
|---|---|---|
| **Invoker** (mặc định với function thường) | Logic chạy với privilege của caller | Caller phải có quyền cần thiết; không tự nâng quyền |
| **`SECURITY DEFINER`** | Function chạy với privilege của **owner function** | Có thể mở thao tác mà caller không được trực tiếp thực hiện; phải giới hạn chặt |

Một function `SECURITY DEFINER` có thể trở thành **đường leo thang**, ví dụ function do owner bảng tạo chỉ nhận `report_id` mà không kiểm tenant/user, rồi cập nhật bất kỳ report nào. Nếu runtime có `EXECUTE` function đó, các grant trên bảng không còn là giới hạn duy nhất của đường truy cập.

### Các biện pháp cần có khi buộc phải dùng definer function

1. Xem xét thật kỹ **có cần nâng quyền không**; ưu tiên invoker và kiểm quyền ở service.
2. Owner của function phải là **role có quyền tối thiểu**, không mặc định là superuser hay role có `BYPASSRLS`.
3. `REVOKE EXECUTE FROM PUBLIC`, chỉ cấp `EXECUTE` cho role thật sự cần theo chức năng.
4. Đặt `search_path` an toàn, schema-qualify object; không cho attacker tạo object trong schema mà function tìm trước.
5. Validate input, dùng parameterized/static SQL, tránh dynamic SQL nối identifier/value do caller cung cấp.
6. Bên trong function, kiểm **resource tenant, actor/principal đáng tin, action, status và ownership/ACL** nếu nghiệp vụ cần.
7. Audit action và side effect; test caller khác role/tenant, SQL injection và các đường gọi gián tiếp.

```sql
-- Ví dụ cấp quyền cho một function ĐÃ được audit và triển khai an toàn.
-- Giả định function này tồn tại, có signature nhận TEXT.
REVOKE ALL ON FUNCTION app.read_public_report_status(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.read_public_report_status(TEXT)
TO svc_report_reader;
```

Chỉ `REVOKE/GRANT EXECUTE` không chứng minh body function an toàn. Với function nâng quyền, cần review **định nghĩa, owner, search_path, privilege của owner và logic kiểm object**. Không tạo function `SECURITY DEFINER` trên đường dữ liệu nhạy cảm chỉ để “tránh phải cấp SELECT”.

### View và `security_invoker`

View có thể giấu cột và expose projection nhỏ:

```sql
-- Cấu hình view theo kiểu invoker trên PostgreSQL hỗ trợ tính năng này.
CREATE VIEW app.report_list_public
WITH (security_invoker = true) AS
SELECT id, tenant_id, title, status, version
FROM app.reports;
```

Với view `security_invoker` (có trên PostgreSQL các phiên bản hỗ trợ), quyền trên **bảng nền** được kiểm theo caller; role cần privilege nguồn thích hợp. Với view theo semantics owner/mặc định, query có thể sử dụng quyền của **view owner** trên bảng nền, tạo một access path khác; cần review owner, RLS behavior, `GRANT SELECT ON VIEW` và sự xuất hiện của cột nhạy cảm trong view.

**View không tự đảm bảo tenant isolation** khi chỉ project cột. Nếu định nghĩa không lọc tenant, quyền của view owner và RLS hiệu lực không đúng, view có thể lộ row. Với sản phẩm đa tenant, test trực tiếp từng view như một API dữ liệu.

## 13. Các đặc quyền thường gây leo thang

| Quyền/cấu hình rủi ro | Vì sao nguy hiểm | Cách giảm |
|---|---|---|
| Runtime `SUPERUSER` | Hầu như bỏ qua toàn bộ mô hình quyền DB | Cấm cho app runtime; tách DBA |
| `BYPASSRLS` | RLS không còn là hàng rào row-level cho role đó | Chỉ cấp khi vận hành đặc biệt có review |
| Runtime là table owner | Có năng lực ALTER/GRANT và tác động RLS | Dùng `NOLOGIN` owner riêng |
| `CREATEROLE` hoặc role admin options | Có thể quản lý membership/role ngoài use case | Không cấp cho API/worker |
| `CREATE ON SCHEMA app` | Có thể tạo function/object, gây shadow/hijack theo search path | Chỉ migration/owner; kiểm `search_path` |
| `EXECUTE` trên unsafe definer function | Privilege escalation qua stored code | Giới hạn function, owner và body |
| `UPDATE owner_id/tenant_id/role_id` | Mass assignment/chiếm tài nguyên | Column grants + service permission riêng |
| `TRUNCATE` trên bảng nghiệp vụ | Xóa hàng loạt ngoài row semantics thông thường | Không cấp cho runtime |
| `SELECT` trên bảng chứa secrets/PII | Lộ dữ liệu dù app UI ẩn | View/column grants và data classification |
| `CREATE EXTENSION`/untrusted language | Mở khả năng thực thi/phạm vi sâu tùy extension | DBA kiểm soát deployment/extension |
| Role runtime có thể `SET ROLE app_owner` | Đi vòng least privilege đã định | Không grant membership SET tới privileged role |
| Một credential dùng cho đọc/ghi/migration | Một lỗ hổng chiếm toàn bộ năng lực | Tách identity/pool và secrets theo workload |

**Chủ động đánh giá blast radius:** nếu SQL injection cho phép kẻ tấn công thực thi một câu SQL bất kỳ bằng database login `app_api_read`, kẻ đó có thể đọc được gì? Nếu credential `app_api_write` bị lộ, có thể cập nhật cột nào và những row nào? Nếu response là “mọi thứ trong database”, mô hình role chưa đạt mục tiêu.

## 14. Kết hợp role, RLS và service PEP khi đọc dữ liệu

Một API đọc báo cáo thường có các bước:

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant A as Report API / PEP
    participant P as PDP + PIP
    participant C as DB pool (app_api_read)
    participant DB as PostgreSQL privilege + RLS
    U->>A: GET /tenants/alpha/reports/R42
    A->>A: Verify identity + tenant membership
    A->>P: CanRead(user, R42, alpha, context)?
    P-->>A: Permit / Deny / Indeterminate
    alt Permit
        A->>C: BEGIN; set verified tenant/actor transaction-local
        C->>DB: SELECT allowlisted columns FROM app.reports
        DB->>DB: Check role SELECT + RLS (nếu bật)
        DB-->>C: Chỉ rows theo DB policy
        C-->>A: Metadata/record trong scope
        A->>A: Project field-level DTO, obligations/audit
        A-->>U: Authorized response
    else Không Permit
        A-->>U: Deny/unavailable, không truy vấn/tiết lộ trái quyền
    end
```

Ở đây có ba lớp riêng:

1. **Application PEP/PDP:** chứng minh người dùng thật được phép gọi `report:read` và đọc R42 trong đúng tenant.
2. **Database privilege:** hạn chế tối đa những gì credential `app_api_read` có thể làm (chỉ SELECT cột cho phép).
3. **RLS/SQL predicate:** giảm khả năng một query quên tenant/owner trả row ngoài scope.

**Không được xem một trong ba lớp là thay thế tuyệt đối cho hai lớp còn lại.** Nếu service PEP trả Permit sai cho R99, RLS owner-only có thể chặn như defense in depth. Nếu RLS bị bypass do owner login hay custom context bị giả mạo, application policy vẫn phải bảo vệ người dùng. Nếu cả hai đều bị bypass, column privilege vẫn giảm một phần hậu quả nhưng không cứu được dữ liệu đã được SELECT hợp lệ theo privilege rộng.

## 15. Ví dụ TypeScript: Service PEP và database role hẹp phối hợp

Trong ví dụ này, use case `ReportWriteService.updateTitle` chạy bằng **database login `app_api_write`**. Nó vẫn kiểm role nghiệp vụ của Alice tại tenant, owner, classification và trạng thái báo cáo **trước khi ghi**. DB login chỉ được cập nhật `title`/`version` theo grant ở mục 7; RLS và SQL có predicate tenant/owner/status/version.

### 15.1. Subject, context, report và quyết định

```ts
type Permission = "report:read" | "report:update";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Permission[]>>;
  clearance: "internal" | "restricted";
}>;

type TrustedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
}>;

type ReportFacts = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "submitted" | "locked";
  classification: "internal" | "restricted";
  version: number;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const unknown = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });

function decideTitleUpdate(
  subject: SubjectFacts,
  ctx: TrustedRequestContext,
  report: ReportFacts,
): Decision {
  if (!subject.id || !ctx.actorId || !ctx.tenantId ||
      !report.id || !report.ownerId || !report.tenantId ||
      !Array.isArray(subject.memberTenantIds) ||
      !Number.isSafeInteger(report.version) || report.version < 1 ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return unknown("missing_or_invalid_attributes");

  if (!ctx.sessionValid || !subject.active ||
      ctx.actorId !== subject.id)
    return deny("subject_or_session_invalid");

  if (report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return deny("tenant_not_authorized");

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return unknown("entitlements_unavailable");
  if (!permissions.includes("report:update"))
    return deny("function_permission_missing");

  if (report.ownerId !== subject.id)
    return deny("not_report_owner");
  if (report.status !== "draft")
    return deny("report_not_draft");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("classification_clearance_missing");

  return { effect: "Permit", reason: "title_update_allowed" };
}
```

**Policy ví dụ này chỉ cho owner sửa**, chưa cho editor ACL hoặc delegated principal. Nếu sản phẩm hỗ trợ share/edit theo ACL, phải mở rộng **cả PDP/service và RLS/SQL predicate** nhất quán, không chỉ thêm `OR isEditor` vào UI. Một permission `report:update` ở tenant không tự cấp quyền trên mọi report trong tenant.

### 15.2. Repository có transaction-bound connection

```ts
interface DbTx {
  query<T>(
    sql: string,
    params?: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

interface DbPool {
  // Triển khai thực phải đảm bảo cùng connection, BEGIN/COMMIT,
  // rollback khi exception và cleanup context khi release.
  withTransaction<T>(work: (tx: DbTx) => Promise<T>): Promise<T>;
}

interface SubjectPip {
  loadCurrent(subjectId: string): Promise<SubjectFacts | null>;
}

type UpdateResult =
  | { kind: "updated"; newVersion: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseReportId(value: unknown): string | null {
  return typeof value === "string" && /^R[0-9]{1,12}$/.test(value)
    ? value : null;
}

function parseTitle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const title = value.trim();
  return title.length >= 1 && title.length <= 200 ? title : null;
}

class ReportWriteService {
  constructor(
    private readonly pip: SubjectPip,
    private readonly pool: DbPool, // credential = app_api_write
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    candidateId: unknown,
    candidateTitle: unknown,
  ): Promise<UpdateResult> {
    const id = parseReportId(candidateId);
    const title = parseTitle(candidateTitle);
    if (!id || title === null || !ctx.sessionValid ||
        !ctx.actorId || !ctx.tenantId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    try {
      subject = await this.pip.loadCurrent(ctx.actorId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };

    try {
      return await this.pool.withTransaction(async tx => {
        // Context do server xác minh. Không dùng giá trị body/header tùy ý.
        await tx.query(
          "SELECT set_config('app.tenant_id', $1, true), " +
          "set_config('app.actor_id', $2, true)",
          [ctx.tenantId, ctx.actorId],
        );

        const current = await tx.query<ReportFacts>(
          "SELECT id, tenant_id AS \"tenantId\", " +
          "owner_id AS \"ownerId\", status, classification, version " +
          "FROM app.reports WHERE id = $1 AND tenant_id = $2",
          [id, ctx.tenantId],
        );
        // Adapter thực cần map snake_case/alias, validate runtime types.
        const report = current.rows[0];
        if (!report) return { kind: "not_found_or_denied" };

        const decision = decideTitleUpdate(subject, ctx, report);
        // Ghi audit decision ở port bền vững theo policy thực tế.
        if (decision.effect === "Indeterminate")
          return { kind: "unavailable" };
        if (decision.effect !== "Permit")
          return { kind: "denied" };

        const updated = await tx.query<{ version: number }>(
          "UPDATE app.reports " +
          "SET title = $1, version = version + 1 " +
          "WHERE id = $2 AND tenant_id = $3 AND owner_id = $4 " +
          "AND status = 'draft' AND version = $5 " +
          "RETURNING version",
          [title, report.id, ctx.tenantId, ctx.actorId, report.version],
        );
        return updated.rows.length === 1
          ? { kind: "updated", newVersion: updated.rows[0].version }
          : { kind: "conflict" };
      });
    } catch {
      // Mọi lỗi quyền DB, kết nối hay SQL đều KHÔNG fallback thành Permit.
      return { kind: "unavailable" };
    }
  }
}
```

**Đây là mã thiết kế để học, chưa phải một module production hoàn chỉnh:** `DbPool.withTransaction` phải được hiện thực an toàn, `SubjectPip` có nguồn có thẩm quyền, `TrustedRequestContext` được dựng bằng authn server-side, kết quả SQL được validate runtime và audit/obligations phải được thực thi trước/đồng thời side effect theo policy. Với audit bắt buộc, có thể dùng transaction/outbox và correlation để không nhầm `Permit` với `commit`.

### Vì sao cần cả service và database role?

Nếu Alice gọi `ReportWriteService.updateTitle` cho R99 của Bob, `decideTitleUpdate` từ chối vì owner. Nếu một developer quên guard nhưng query vẫn chạy bằng `app_api_write`, RLS owner-only và conditional `WHERE owner_id = :actor` vẫn có khả năng chặn. Nếu một developer cố đổi `owner_id` từ request, login không có `UPDATE (owner_id)`. **Mỗi lớp chặn một kiểu lỗi khác nhau.**

Tuy nhiên, nếu attacker có khả năng thực thi SQL tùy ý bằng credential writer, họ có thể thử sửa `app.actor_id`/`app.tenant_id` do GUC có thể thay đổi, hoặc dùng các statement khác trong phạm vi role. Vì vậy vẫn phải **chống SQL injection, giới hạn credential, kiểm input và audit**, không coi RLS dựa trên GUC là security boundary độc lập trước SQL độc hại.

## 16. Conditional write và kiểm TOCTOU

Một `Permit` ở service được quyết định trên snapshot tại thời điểm T1. Ở T2, role/ACL/owner hoặc trạng thái report có thể thay đổi; ở T3, repository mới ghi:

```text
T1: Alice có report:update, R42 do Alice sở hữu, status=draft, version=8.
T2: R42 chuyển owner sang Bob hoặc status=locked, version=9.
T3: Một request cũ cố UPDATE title R42.
```

Câu `UPDATE WHERE id = :id` có thể vẫn ghi trái quyền. Câu có `tenant_id`, `owner_id`, `status` và `version` sẽ trả **0 rows** nếu các điều kiện đó không còn thỏa, nên PEP không được báo thành công hay bỏ predicate khi retry.

```sql
UPDATE app.reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :canonicalReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedActorId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, version;
```

**Database role và SQL predicate bổ sung nhau:**

- **Role:** giới hạn những bảng/cột mà workload có quyền thực hiện UPDATE.
- **Predicate/RLS:** giới hạn row/tenant và trạng thái ngay tại lúc ghi.
- **Service PEP/PDP:** xác minh permission nghiệp vụ và các điều kiện không nằm trong DB, như MFA, delegation, role trong tenant hay classification.

### Đồng bộ quyền từ hệ thống ngoài DB

Nếu role `editor` ở một entitlement service bị thu hồi **sau khi PDP Permit nhưng trước DB commit**, version của report có thể vẫn là 8. Một transaction ở PostgreSQL **không tự nguyên tử** với thay đổi role ở service bên ngoài. Cần định nghĩa độ mới (ví dụ entitlement revision, short-lived proof, recheck gần commit, transaction chung khi khả thi hoặc quy trình phê duyệt không thể đảo ngược trong thời hạn có giới hạn).

Một cache `Permit` ở API **không được dùng vô thời hạn** chỉ vì DB writer còn credential. Grant ở database không tự thu hồi khi role ứng dụng của Alice bị thu hồi; hai lớp cần cơ chế vận hành phối hợp.

## 17. Sequence, INSERT, DELETE, bulk operation và admin function

Phân quyền DB không chỉ là `SELECT` và `UPDATE`. Khi service tạo bản ghi hoặc dọn dữ liệu, cần kiểm các privilege và đường side effect khác.

### Tạo mới (INSERT) và sequence

Giả sử hệ thống có workload `svc_report_creator` được phép tạo report. Ngoài permission ứng dụng `report:create` trên tenant/collection/parent, login của workload cần `INSERT` trên bảng và có thể cần privilege sequence tương ứng nếu schema dùng `SERIAL`/`nextval`.

```sql
-- Giả định DBA/migration đã tạo NOLOGIN role svc_report_creator
-- và bảng app.report_jobs có cột id sử dụng sequence riêng.
-- Đây là ví dụ privilege, không phải hướng dẫn cấp mọi quyền.
GRANT USAGE ON SCHEMA app TO svc_report_creator;
GRANT INSERT (id, tenant_id, owner_id, title, status, version)
ON TABLE app.reports TO svc_report_creator;

-- Chỉ khi thực sự sử dụng một sequence cụ thể:
-- GRANT USAGE ON SEQUENCE app.report_jobs_id_seq TO svc_report_creator;
```

Giới hạn cột INSERT vẫn chưa bảo đảm client không tự gán `tenant_id=beta`, `owner_id=bob`. Service phải set giá trị đó từ context đã xác minh và parent resource đã authorize; RLS `WITH CHECK` hoặc constraint/trigger phù hợp có thể ngăn row mới trái tenant. **Nếu role không cần insert thì không cấp INSERT vì “để sau này”.**

### DELETE, TRUNCATE và maintenance

`DELETE FROM reports WHERE id=:id` cần permission `report:delete`, object/tenant/retention policy và `DELETE` DB privilege của một role thực thi phù hợp. `TRUNCATE` có thể xóa nhiều row theo semantics khác với DELETE và không dùng RLS như một filter row-level thông thường; chỉ một migration/maintenance path được phê duyệt mới nên có nó.

Khi cần **retention purge**, sử dụng một system principal có scope `retention:purge_expired`, database login có quyền xóa hẹp, SQL predicate theo tenant/cutoff/hold; không giả `actorId=admin` rồi cho worker xóa mọi dữ liệu.

### Bulk/ETL và export

Một exporter có thể cần đọc hàng nghìn report, nhưng application `report:export`, object ACL, tenant và field classification vẫn phải được enforce. Nếu nó dùng database login có `SELECT *` trên mọi bảng, một lỗi query hoặc URL có thể làm lộ dữ liệu rộng. Tốt hơn là:

- Tách role của export worker với role API ghi.
- Giới hạn nguồn ở view/projection/bảng/cột cần thiết, và quy định rõ row/tenant access.
- Bảo vệ job intent và file ở cả **tạo, tải, chia sẻ, hết hạn và thu hồi**.
- Không dùng quyền DB để suy ra `Permit` cho user nếu worker chạy thay nhiều người.

### Function và trigger có side effect ngầm

Một `UPDATE title` có thể kích hoạt trigger viết audit, gửi thông báo qua outbox hoặc thay bảng khác. Khi review quyền DB, phải xem **trigger/function owner, `EXECUTE` và dependency graph** để hiểu side effect. Column grant có thể ngăn update một cột trực tiếp, nhưng **code chạy bên trong function/trigger đặc quyền** có thể tác động thêm. Những code path đó cần test nghiệp vụ và least privilege tương ứng.

## 18. SQL injection và vì sao role hẹp chỉ giảm hậu quả

Nếu một service ghép SQL:

```ts
// SAI: giá trị từ client được nối vào query.
const query =
  "SELECT id, title FROM app.reports WHERE id = '" +
  req.params.reportId + "'";
const data = await database.query(query);
```

kẻ tấn công có thể tìm cách thay đổi nghĩa truy vấn. **Database role tối thiểu** giúp giới hạn những object/operation mà credential có thể thực hiện, nhưng không thay thế:

1. **Parameterized queries** cho values, không nối chuỗi SQL từ client.
2. Allowlist identifier nếu client được chọn trường sort/filter; parameter binding thường không dùng trực tiếp cho tên bảng/cột.
3. Runtime validation của input và server-side action mapping.
4. Service PEP kiểm actor/action/resource/tenant và response projection.
5. RLS/tenant predicates được thiết kế với trust boundary rõ ràng.
6. Database role không có owner/DDL/role admin và không thể SET ROLE mạnh.

Ngay cả với reader role không thể UPDATE, một SQL injection có thể **đọc dữ liệu của những row/cột mà role được SELECT**, hoặc trong mẫu RLS dùng custom settings có thể cố thay đổi `app.actor_id`/`app.tenant_id`. Vì vậy **RLS dựa vào dữ liệu tự đặt từ session không phải giải pháp chống SQL injection hoàn chỉnh**. Nếu threat model giả định kẻ tấn công có SQL execution tùy ý dưới runtime role, cần bảo đảm phạm vi credential và chứng cứ actor ở DB không thể bị giả mạo bằng SQL thông thường, hoặc giảm khả năng SQL thực thi tùy ý.

### Defense in depth không biến lỗi thành an toàn tuyệt đối

| Lỗi | Role tối thiểu có thể hạn chế | Vẫn phải xử lý thêm |
|---|---|---|
| SQL injection trong read API | Ngăn DDL/UPDATE nếu role chỉ SELECT | Đọc vượt quyền trong SELECT scope; RLS spoof, exfiltration |
| IDOR trên `GET /reports/:id` | RLS owner/tenant có thể ngăn | Service object authorization và ACL policy |
| Mass assignment `ownerId` | UPDATE column grant chặn cập nhật trực tiếp | API DTO allowlist, transfer-owner action riêng |
| Export query sai field | Column-level SELECT giới hạn cột | Object/tenant/field policy, count/search inference |
| Credential bị lộ | Không phải mọi bảng/cột thao tác được | Secret rotation, network controls, RLS, audit |
| App role revoked | Database login vẫn tồn tại | PDP/entitlement freshness và credential lifecycle |

## 19. Role lifecycle: Cấp mới, thay đổi, thu hồi, xoay vòng

Một role DB được định nghĩa đúng **tại ngày triển khai đầu tiên** chưa đủ. Sau nhiều migration, hotfix và sự cố, đặc quyền có thể tăng dần (*privilege creep*).

### Quy trình thay đổi quyền

1. **Đề xuất:** nêu workload nào cần quyền mới, object/cột nào, action/tenant purpose, vì sao quyền cũ không đủ.
2. **Đánh giá:** role membership graph, default privileges, owner/`SECURITY DEFINER`, exposure tới runtime và khả năng đọc dữ liệu nhạy cảm.
3. **Review/approval:** DBA/security và owner dữ liệu phê duyệt theo mức rủi ro.
4. **Thử nghiệm:** chạy migration trong môi trường thử, test role matrix và đường truy cập ứng dụng.
5. **Triển khai:** DDL/GRANT qua migration role có quyền, không thực thi qua runtime API.
6. **Quan sát:** kiểm quyền thực tế, deny log, query failures, RLS scope, performance.
7. **Thu hồi/roll back:** có cách revoke grant sai; lưu ý đối tượng/function owner và role membership có thể tạo đường quyền gián tiếp.

### Khi schema có cột hoặc bảng mới

Một bảng `app.payroll` có thể xuất hiện sau migration. **Không tự thêm reader/export role vào `SELECT ON ALL TABLES`** khi chưa biết mức nhạy cảm. Một cột `employee_bank_account` thêm vào báo cáo cũng không được tự trả trong API, view, JSON export hoặc data warehouse. Hạn chế role, DTO projection và review data classification phải được cập nhật đồng bộ.

### Thu hồi privilege có thể làm rơi những đường truy cập khác

`REVOKE` có thể ảnh hưởng worker/job đang chạy, function/view phụ thuộc hoặc migration. Không giải quyết sự cố bằng cách tạm `GRANT ALL` cho runtime. Xác định đúng quyền thiếu ở log và test, chỉ mở quyền cần thiết, lên kế hoạch rollout/rollback. Khi phát hiện privilege grant sai, kiểm tra **đã có truy cập dữ liệu ngoài phạm vi hay chưa**, không chỉ chỉnh DDL là xong.

### Credential rotation không đổi database role policy

Xoay mật khẩu/token giúp giảm rủi ro từ credential cũ nhưng **không thu hẹp privilege** của role nếu role vẫn có `SUPERUSER` hoặc SELECT all tables. Ngược lại, `REVOKE` quyền bảng cũng không tự hủy tất cả connection/token phiên đang hoạt động trong mọi tình huống. Cần quy trình revoke/terminate sessions, rotate secrets, kiểm connection pools, refresh workload identities và audit access theo sự cố.

## 20. Kiểm kê privilege và kiểm toán DB role

Hãy xây một báo cáo định kỳ về những database principals và grants có hiệu lực:

```sql
-- Cần tài khoản vận hành/đọc metadata thích hợp.
SELECT rolname, rolcanlogin, rolsuper,
       rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN (
  'app_owner', 'app_migrator',
  'svc_report_reader', 'svc_report_writer',
  'app_api_read', 'app_api_write'
)
ORDER BY rolname;

-- Các grant nhìn thấy qua information_schema từ role kiểm tra.
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.table_privileges
WHERE table_schema = 'app'
ORDER BY grantee, table_name, privilege_type;
```

`information_schema` không nhất thiết trình bày mọi con đường effective privilege hay toàn bộ role membership/owner context cho người chạy query; cần kết hợp catalog DB, privilege inspection functions và tool kiểm kê thích hợp. Không khẳng định query trên là kiểm toán hoàn chỉnh.

### Kiểm một số privilege thực tế

```sql
SELECT
  has_schema_privilege('app_api_read', 'app', 'USAGE')
    AS reader_schema_usage,
  has_table_privilege('app_api_read', 'app.reports', 'SELECT')
    AS reader_table_select,
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'SELECT'
  ) AS reader_can_read_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'title', 'UPDATE'
  ) AS writer_can_update_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'owner_id', 'UPDATE'
  ) AS writer_can_change_owner,
  has_schema_privilege('app_api_write', 'app', 'CREATE')
    AS writer_can_create_object;
```

**Quan trọng:** `has_table_privilege(...,'SELECT')` có semantics khác câu hỏi “role có thể SELECT toàn bộ các cột hay không” trong một số cấu hình column-level grants; hãy kiểm **quyền trên từng cột** khi policy cần giới hạn field. Hàm `has_*_privilege` cũng không chứng minh SQL thực sẽ trả bao nhiêu row dưới RLS hoặc role có quyền nghiệp vụ của user Alice.

### Nguồn audit ở hai tầng

| Tầng | Ghi thông tin gì? | Không thể tự biết |
|---|---|---|
| **DB access/audit** | Login/`current_user`, query/object/role changes, execution/errors, session/connection | Actor user thật nếu nhiều user dùng cùng pool |
| **Application/PDP** | Actor, action, resource, tenant, policy version, Permit/Deny/Indeterminate | Mọi row SQL thực commit nếu không correlate |
| **Operation/outbox** | Command/job ID, transaction/row outcome, version, event commit | Lý do permission của user nếu audit decision không liên kết |

Gắn request/correlation ID an toàn từ server để điều tra, nhưng đừng gắn actor ID từ HTTP header giả vào DB audit như một sự thật đã xác minh. Không ghi raw database password, secret, access token, payroll/PII, hoặc toàn bộ query parameters nhạy cảm vào log.

### Dấu hiệu privilege drift

- Runtime login bất ngờ có `CREATE` trên schema, `BYPASSRLS`, `CREATEROLE` hoặc là owner.
- `PUBLIC` được `EXECUTE` trên definer function mới có khả năng tác động dữ liệu.
- Default `GRANT SELECT ON TABLES` làm reader nhìn thấy bảng payroll mới.
- Export worker được grant thêm `UPDATE` hoặc API writer được grant `DELETE` không có use case.
- Membership mới cho phép `SET ROLE app_owner` hoặc một role quản trị.
- RLS bị disable, policy `USING(true)` được thêm hoặc connection pool dùng superuser.
- Service trả dữ liệu cross-tenant sau khi tăng privileges/đổi view.

Việc giám sát chỉ phát hiện và hỗ trợ điều tra; **đường đọc/ghi vẫn phải bị chặn bằng policy và privilege tại thời điểm thực thi**.

## 21. Khi DB từ chối: Fail closed mà không che lỗi cấu hình

Một database role hẹp có thể khiến SQL thất bại với lỗi `permission denied for table`, `permission denied for schema` hoặc `permission denied for sequence`. Đây thường là **một tín hiệu có ích**, không phải lý do để tự grant rộng:

| Hiện tượng | Cần điều tra | Điều không nên làm |
|---|---|---|
| Read API không đọc được table | Schema `USAGE`, column/table `SELECT`, membership, RLS | Grant `ALL ON ALL TABLES` cho runtime |
| Writer không update được title | `UPDATE (title, version)`, `SELECT` metadata, RLS, status/version | SET ROLE sang owner để vượt guard |
| Insert lỗi với sequence | Sequence `USAGE` phù hợp, type ID, owner/cột/default | Grant `ALL ON ALL SEQUENCES` không scope |
| Select trả 0 row sau khi bật RLS | Tenant/actor context, policy `USING`, role bypass/ownership, object thực | Disable RLS vì “API trả 404” |
| Function báo permission denied | `EXECUTE` grant và body/dependencies | Grant EXECUTE TO PUBLIC trên mọi function |
| Migration không ALTER được bảng | Deploy role đang dùng, ownership, `SET ROLE`, dependency | Cho API runtime làm table owner |
| PDP role không truy vấn được PIP | Role DB của PIP, data source, network, timeout | Biến `Indeterminate` thành Permit |
| Job lỗi vì grant bị thu hồi | Job policy/current authority hay bounded grant | Retry bằng superuser hoặc kéo dài permission vô hạn |
| Một update đã commit nhưng API mất response | Transaction/idempotency/audit outcome | Retry mù gây ghi hoặc side effect hai lần |

### Database error có nghĩa khác business Deny

Nếu Alice không có quyền xem R99, application policy nên từ chối ở service; RLS có thể trả **0 row** và endpoint che bằng 404 tùy chính sách. Nhưng nếu `app_api_read` bất ngờ mất `SELECT title`, đây có thể là **lỗi triển khai hoặc grant drift**, không phải lỗi Alice thiếu role. Trả 403 cho tất cả người dùng có thể che mất sự cố; service nên ghi lỗi nội bộ an toàn và trả `unavailable`/mã thích hợp, đồng thời **không dùng credential mạnh hơn làm fallback**.

### Đừng mặc định RLS 0 row là resource không tồn tại

RLS cố ý ẩn row ngoài scope. Khi query trả 0, một API có thể chọn `404` để không tiết lộ record; đó không có nghĩa object thực không tồn tại trong database. Audit hoặc workflow quản trị có quyền riêng có thể cần phân biệt “không tồn tại” với “không được xem”, nhưng tuyệt đối không tiết lộ lý do chi tiết cho actor trái quyền.

### Giao dịch và side effect

Lỗi khi update trong transaction phải dẫn tới rollback các thay đổi chưa commit theo thiết kế. Một số side effect ngoài DB như email, file hoặc message có thể đã xảy ra nếu code phát chúng **trước commit**. Dùng transactional outbox, idempotency, và stage/commit hợp lý. **DB role chặn được SQL vượt privilege, không tự thu hồi email đã gửi.**

## 22. Ma trận kiểm thử Database role

Chuẩn bị môi trường test riêng:

- Database `authz_lab`, schema `app` và bảng `app.reports` như mục 7.
- `app_owner` sở hữu bảng nhưng `NOLOGIN`; `app_migrator` có đường deploy `SET ROLE app_owner`; runtime chỉ dùng `app_api_read` hoặc `app_api_write`.
- Tenant `alpha` có R42 (owner `user:alice`, `draft`, internal), R99 (owner `user:bob`, `draft`, internal), R77 (owner Alice, `locked`), R88 (owner Alice, restricted); tenant `beta` có B17 (owner Alice, `draft`).
- Application Alice có `report:read`/`report:update@alpha`, chỉ `report:read@beta`. Bob không cấp ACL của R99 cho Alice.
- Có RLS owner-only minh họa, session context do backend đặt. Những trường hợp cần editor ACL hoặc clearance khác phải được test với policy mở rộng phù hợp.

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| D01 | `app_api_read` được schema USAGE + SELECT title trên R42 đúng context | SELECT cột được cấp và row owner hợp lệ |
| D02 | `app_api_read` thử UPDATE title R42 | DB permission denied, không ghi |
| D03 | `app_api_read` thử INSERT/DELETE/TRUNCATE | Không có privilege tương ứng |
| D04 | `app_api_read` thử ALTER TABLE app.reports | Không có ownership/DDL privilege |
| D05 | `app_api_write` UPDATE title R42 draft đúng context | UPDATE được đúng row khi service và SQL cho Permit |
| D06 | `app_api_write` thử UPDATE owner_id R42 | Column privilege từ chối |
| D07 | `app_api_write` thử UPDATE tenant_id R42 | Column privilege từ chối |
| D08 | `app_api_write` thử UPDATE status=approved | Không có quyền cột/workflow action |
| D09 | `app_api_write` thử `DROP TABLE` hoặc `TRUNCATE` | Không được quyền owner/maintenance |
| D10 | Reader cố `SELECT classification`/owner_id khi không có column grant | Chỉ các cột được grant mới truy cập được |
| D11 | Writer SELECT owner_id/status/version để dùng WHERE | Có SELECT metadata đúng phạm vi, không mở bảng khác |
| D12 | Reader không có schema USAGE nhưng có SELECT grant trực tiếp | Truy cập qualified table bị từ chối theo schema privilege |
| D13 | Một role chưa được cấp `CONNECT` vào authz_lab | Không kết nối nếu không còn đường PUBLIC/other grant |
| D14 | Một login giả role `app_owner` | `NOLOGIN` owner không phải login service |
| D15 | `app_api_write` cố `SET ROLE app_owner` | Membership không cho phép |
| D16 | `app_migrator` deploy DDL qua `SET ROLE app_owner` hợp lệ | DDL chỉ thành công ở workflow deploy |
| D17 | API runtime kết nối bằng app_migrator credential | Kiểm thử kiến trúc/secret configuration phát hiện sai |
| D18 | Runtime được gắn `SUPERUSER` hoặc `BYPASSRLS` ngoài dự kiến | Privilege audit thất bại, phải thu hồi |
| D19 | Grant `CREATE ON SCHEMA app` bị thêm cho reader | Negative audit phát hiện privilege creep |
| D20 | `PUBLIC` có `EXECUTE` trên unsafe `SECURITY DEFINER` | Test phát hiện indirect privilege escalation |
| D21 | Function mới được tạo sau thay đổi default privileges | Privilege mặc định đúng và không mở cho PUBLIC ngoài policy |
| D22 | Reader role kế thừa quyền SELECT qua group membership | Effective privilege đúng, test direct và inherited grants |
| D23 | Revoke grant trực tiếp nhưng role vẫn kế thừa qua group | Test hiệu lực chứng minh REVOKE chưa đủ, sửa grant source |
| D24 | Người không được phép dùng database role group chỉ có NOLOGIN | Không đăng nhập trực tiếp bằng group role |
| D25 | Reader SELECT R42 với tenant=alpha, actor=alice | RLS owner/tenant trả đúng row |
| D26 | Reader SELECT R99 cùng tenant nhưng owner=bob | RLS trả 0 row, không lộ R99 |
| D27 | Reader với tenant=beta cố đọc R42 alpha | RLS tenant boundary chặn |
| D28 | RLS context tenant/actor chưa đặt | Fail closed, không mặc định SELECT toàn bảng |
| D29 | Tên tenant trong client body khác tenant authn đã xác minh | Service không dùng body để set RLS context |
| D30 | Pooled connection chạy alpha rồi beta | Transaction-local context không leak giữa requests |
| D31 | Backend lỗi transaction/rollback khi đổi tenant | Context được cleanup, không dùng actor request trước |
| D32 | Role owner chưa FORCE RLS đọc bảng qua login đặc quyền | Test phát hiện owner bypass và kiểm threat model |
| D33 | Table được ENABLE RLS nhưng runtime có BYPASSRLS | Test phát hiện RLS không còn là chốt |
| D34 | Thêm policy SELECT permissive `USING(true)` | Test phát hiện mở rộng row không chủ đích |
| D35 | Role writer dùng custom `app.actor_id` giả khi có khả năng SQL injection | Threat-model test chứng minh GUC không phải proof chống giả mạo |
| D36 | Application kiểm Alice owner R42 nhưng SQL ghi R99 từ body | Canonical ID/binding chặn IDOR |
| D37 | Owner R42 chuyển sang Bob trước UPDATE | Predicate owner/version trả 0, không ghi |
| D38 | R42 chuyển locked trước UPDATE | Predicate status/version chặn |
| D39 | Writer cập nhật title, nhưng report version không khớp | Không có lost update; conflict |
| D40 | Role app của Alice bị thu hồi, DB login vẫn có UPDATE | Service PEP Deny, không dựa vào DB grant để Permit |
| D41 | PIP/PDP timeout nhưng DB writer kết nối được | Indeterminate, không thực thi |
| D42 | Input `sortBy` hoặc `tableName` làm SQL identifier tùy ý | Allowlist/parameterization không cho injection |
| D43 | SQL injection ở reader cố UPDATE/CREATE | DB privileges giảm tác động, nhưng vẫn test nguy cơ exfiltration |
| D44 | Role writer được `UPDATE (title)` nhưng query quên tenant/owner | RLS/SQL test chặn row sai; không chỉ rely column grant |
| D45 | App frontend ẩn field secret nhưng DB login reader có SELECT secret | Test privilege/data-flow phát hiện over-grant |
| D46 | Default `GRANT SELECT ON TABLES` áp vào bảng payroll mới | Schema review/test phát hiện data exposure |
| D47 | View tạo bởi owner có quyền rộng, reader được SELECT view | Kiểm view definition, owner/RLS và field leakage |
| D48 | `security_invoker` view được tạo nhưng role không có quyền base table | Không tự có quyền chỉ vì được SELECT view |
| D49 | Definer function dùng search_path chứa schema attacker-writable | Review/test phát hiện object hijacking |
| D50 | Sequence-backed insert có quyền INSERT nhưng thiếu sequence privilege | Lỗi được xử lý/grant sequence hẹp khi thực sự cần |
| D51 | Export worker dùng API writer credential | Kiểm thử kiến trúc phát hiện separation failure |
| D52 | Export job chứa report của Bob mà Alice không có ACL | Data service/RLS/field policy không xuất trái quyền |
| D53 | Batch update R42 và R99, Alice chỉ owner R42 | R99 không được cập nhật; policy partial/all-or-nothing rõ |
| D54 | New migration cấp SELECT all tables cho role API | Privilege diff/review và regression test phát hiện |
| D55 | DBA thu hồi quyền writer nhưng connection đang hoạt động | Vận hành theo chiến lược revoke/terminate/refresh đã kiểm |
| D56 | Audit DB chỉ ghi `app_api_write`, bỏ actor user Alice | App audit bổ sung actor/tenant/action/resource và correlation |
| D57 | Audit/monitoring log raw token hoặc report PII | Không lộ secrets và có log access controls |
| D58 | Role có quyền trên bảng nhưng không có object permission ở app | Không trả dữ liệu hoặc mutation cho user trái quyền |
| D59 | App có object permission nhưng database login thiếu column grant cần thiết | Xử lý lỗi cấu hình fail closed, không chuyển sang owner |
| D60 | Code deploy thêm field `bankAccount` mà view/API xuất raw entity | Field allowlist + DB column review chặn lộ dữ liệu |

### Cách đánh giá kiểm thử

**Không chỉ assert API trả 403.** Với D02–D09/D37–D40 cần kiểm tra row và version **không đổi** trong database. Với D25–D35, kết nối bằng đúng effective DB login/context, quan sát row set và quyền thật. Với D45–D49/D60, kiểm dữ liệu trong HTML/JSON/view/export chứ không chỉ quyền trên bảng. Với D54–D56, kiểm diff privilege, connection state và audit event.

Phải có ca **Permit thành công** như D01/D05/D25 cùng ca Deny. Một database role bị cấu hình không đọc được bất cứ thứ gì có thể vượt qua tất cả test âm tính nhưng ứng dụng vẫn thất bại. Cần thử ở **ít nhất hai tenant và hai owner trong cùng tenant** để phân biệt BOLA với tenant isolation.

## 23. SQL integration test: Chứng minh role nào được làm gì

Các đoạn kiểm thử dưới đây chỉ dành cho **database test tách biệt**, do người/CI có quyền tạo fixture và điều khiển role chạy. PostgreSQL không cung cấp cú pháp `EXPECT ERROR` trong SQL thuần; những câu đánh dấu `EXPECT ERROR` phải chạy **trong transaction/test case riêng**, rồi assert mã lỗi và rollback.

### 23.1. Kiểm tra attribute và privilege trước

```sql
-- Kiểm bản thân role và một số privilege rõ ràng.
SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN ('app_owner', 'app_api_read', 'app_api_write');

SELECT
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'SELECT'
  ) AS read_title,
  has_column_privilege(
    'app_api_read', 'app.reports', 'title', 'UPDATE'
  ) AS read_cannot_write_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'title', 'UPDATE'
  ) AS writer_can_write_title,
  has_column_privilege(
    'app_api_write', 'app.reports', 'owner_id', 'UPDATE'
  ) AS writer_cannot_transfer_owner;
```

Kỳ vọng: `read_title = true`, `read_cannot_write_title = false`, `writer_can_write_title = true` và `writer_cannot_transfer_owner = false`. Đây là **kiểm tra quyền ở cấp DB**, không phải test role ứng dụng Alice.

### 23.2. Thử reader với dữ liệu theo RLS

Giả sử DBA đã seed R42 cho `user:alice` và R99 cho `user:bob` **trước khi bật chính sách RLS hoặc qua quy trình seed hợp lệ**, rồi chạy bằng test harness có quyền switch role:

```sql
BEGIN;
SET LOCAL ROLE app_api_read;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

SELECT id, title, status
FROM app.reports
WHERE id IN ('R42', 'R99')
ORDER BY id;

ROLLBACK;
```

Kỳ vọng chỉ có **R42** (nếu đó là row thuộc Alice). `ROLLBACK` giúp trả lại vai trò/session settings trong test connection theo transaction. Tương tự test `tenant=beta` và context thiếu để xác nhận không có R42.

### 23.3. Thử reader không thể ghi

```sql
-- Đặt trong một test riêng vì statement lỗi có thể abort transaction.
BEGIN;
SET LOCAL ROLE app_api_read;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

-- EXPECT ERROR: permission denied (role không có UPDATE).
UPDATE app.reports SET title = 'khong duoc' WHERE id = 'R42';

ROLLBACK;
```

Framework test phải **bắt lỗi SQL dự kiến**; nếu transaction vào trạng thái aborted, test driver cần rollback theo hợp đồng, không chạy assertion tiếp trong transaction lỗi. Không nên dùng một login mạnh để chạy câu UPDATE khi đang “giả lập reader” bằng biến `role=reader` trong app.

### 23.4. Thử writer với quyền cột và row

```sql
BEGIN;
SET LOCAL ROLE app_api_write;
SELECT set_config('app.tenant_id', 'alpha', true);
SELECT set_config('app.actor_id', 'user:alice', true);

UPDATE app.reports
SET title = 'Duoc sua', version = version + 1
WHERE id = 'R42'
  AND tenant_id = 'alpha'
  AND owner_id = 'user:alice'
  AND status = 'draft'
  AND version = 1
RETURNING id, version;

ROLLBACK; -- giữ fixture nguyên trạng
```

Nếu version fixture không phải 1, thay bằng version thực được đọc/validate. Sau đó thử R99 (owner Bob), R77 (locked), B17 (tenant beta) và lệnh `UPDATE owner_id` trong các test riêng, xác nhận **0 row hoặc permission denied** theo đúng lớp chặn.

### 23.5. Không chỉ test kết quả logic, còn test role thực tế

Một ứng dụng có thể chạy unit test `decidePermission` rất tốt nhưng triển khai production bằng credential `postgres` hoặc `app_owner`. Do đó integration test phải xác nhận:

- Login thật mà service dùng; `current_user`, role attributes và membership.
- RLS đang enabled/forced trên đúng table, policy không có đường `USING(true)` trái ý.
- Schema/table/column/sequence/function grants thực tế, kể cả `PUBLIC` và default privileges.
- Reader không có write/DDL và writer không sở hữu bảng.
- API/worker qua pool có transaction-local tenant context đúng, không leak qua request.
- Policy app Deny vẫn chặn khi DB login có thể thao tác SQL trong phạm vi của nó.

Với các test negative làm thay đổi ACL/role hoặc RLS, dùng **database test riêng** và rollback/recreate fixture theo quy trình; không chạy kịch bản phá quyền trong production.

## 24. Bài tập tình huống: Một tài khoản DB đang có quá nhiều quyền

Một nền tảng SaaS quản lý báo cáo tài chính cho tenant `north` và `south`. Người dùng:

- **Mai:** `report_editor` tại north, chỉ `report_viewer` tại south.
- **Bình:** owner một báo cáo private ở north.
- **Hòa:** nhân viên hỗ trợ, có quyền xem báo cáo read-only theo ticket khi được cấp.

Các report:

| Report | Tenant | Owner | Status | Phân loại |
|---|---|---|---|---|
| `N-101` | north | Mai | draft | internal |
| `N-102` | north | Bình | draft | internal |
| `N-103` | north | Mai | locked | internal |
| `S-201` | south | Mai | draft | restricted |

Hệ thống có `Report API`, `Export Worker` và `Migration Job`. **Cả ba đang dùng cùng DB login `app_prod`**, được cấu hình:

```sql
-- CẤU HÌNH CÓ LỖ HỔNG: chỉ minh họa, không chạy.
-- app_prod là table owner; có đặc quyền rộng.
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA app TO app_prod;
-- GRANT CREATE ON SCHEMA app TO app_prod;
-- ALTER ROLE app_prod BYPASSRLS;
```

Report API có controller kiểm `role=editor` nhưng không kiểm owner; truy vấn:

```ts
// CỐ Ý SAI để phân tích.
async function patchReport(req: HttpRequest) {
  if (!req.user.roles.includes("editor")) return forbidden();
  await db.query(
    "UPDATE app.reports SET title = $1 WHERE id = $2",
    [req.body.title, req.params.reportId],
  );
  return ok();
}
```

Export Worker nhận `{"tenantId":"north","actorId":"mai","ids":["N-101","N-102"]}` từ queue rồi `SELECT * FROM app.reports` bằng `app_prod`. Migration Job dùng cùng credential để ALTER bảng lúc deploy. Gần đây đã thêm cột `employee_bank_account` và function `app.export_full_report(id) SECURITY DEFINER`; function này được `EXECUTE` cho `PUBLIC`.

### Yêu cầu phân tích và thiết kế lại

1. **Phân loại ba lớp quyền:** role nghiệp vụ của Mai, role login của mỗi workload, và table owner/DBA. Vì sao `editor@north` không đồng nghĩa `UPDATE` mọi report?
2. **Liệt kê privilege nguy hiểm:** `GRANT ALL`, owner runtime, `CREATE`, `BYPASSRLS` và `EXECUTE` function definer cho `PUBLIC` tạo những đường vượt quyền nào?
3. **Thiết kế role mới:** đặt ít nhất ba login riêng cho read API, write API và migration; thêm export worker role có scope riêng. Quy định role nào `NOLOGIN`, ai sở hữu bảng và ai được `SET ROLE`.
4. **Vẽ ma trận privilege:** schema `USAGE`, SELECT các cột, UPDATE `title/version`, SELECT export, CREATE/ALTER và EXECUTE function. Hãy chỉ ra những ô phải là **Deny**.
5. **Bảo vệ row:** viết RLS hoặc conditional SQL theo tenant/owner/trạng thái/version. Với Mai, N-101, N-102, N-103 và S-201 có được sửa hay không theo policy?
6. **Bảo vệ field:** cột `employee_bank_account` không được tự xuất bởi reader/export role hay view; chọn column grant/view/DTO và policy tương ứng.
7. **Bảo vệ function:** vì sao `SECURITY DEFINER` với `PUBLIC EXECUTE` là nguy hiểm? Đề xuất chủ sở hữu tối thiểu, `search_path`, kiểm actor/tenant và danh sách được EXECUTE.
8. **Tách migration:** làm thế nào để deployment vẫn ALTER bảng trong khi API runtime không có `CREATE`/ownership? Nêu cách quản lý secret và audit.
9. **Khi service dùng connection pool:** ai gán `app.tenant_id` và `app.actor_id`, vì sao custom GUC chưa đủ nếu attacker thực thi SQL tùy ý?
10. **Sau khi revocation:** Mai mất role editor, nhưng DB role writer vẫn có UPDATE title. Hệ thống cần kiểm lại quyền ở đâu? Database role có tự biết app role thay đổi không?
11. **Kiểm thử:** đề xuất ít nhất 12 ca, gồm một ca Permit thật, truy cập owner khác cùng tenant, cross-tenant, locked, column privilege, sequence, RLS owner bypass, PUBLIC function, pool reuse, SQL injection, PDP timeout và audit.
12. **Theo dõi hậu quả:** nếu `app_prod` trước đây có quyền SELECT mọi bảng, chỉ `REVOKE` có đủ không? Cần rà soát access log, credential rotation, session hiện hành và exfiltration như thế nào?

### Gợi ý lời giải

Mai có thể sửa **N-101** nếu role `report:update@north` còn hiệu lực, report do Mai sở hữu, đang draft và policy classification cho phép; **N-102** phải Deny do thiếu object grant, **N-103** phải Deny do locked, **S-201** không thể mượn quyền editor north để sửa trong south dù Mai là owner. Một DB login có `UPDATE title` không được tự quyết định kết quả này, và một ứng dụng cấp `report:update` cũng không cho phép login runtime sở hữu bảng hoặc bỏ RLS.

Role mới cần tách quyền theo workload; ownership thuộc `NOLOGIN` role quản trị, migration triển khai có kiểm soát, read/write/export roles chỉ nhận SQL operations và columns cần. RLS tenant/owner có thể hỗ trợ chặn nhưng không thay nguồn actor đáng tin, service authorization hay kiểm tra field. Cần thu hồi `PUBLIC EXECUTE` definer function và review body/owner; credential `app_prod` cũ cần kiểm đường truy cập, thu hồi/rotate phù hợp và điều tra dữ liệu đã bị đọc.

## 25. Checklist triển khai và ghi nhớ

Trước khi phát hành thay đổi data access, tự kiểm tra:

1. **Tách application role khỏi database role:** user permission theo tenant/object không phải credential DB; role DB không thay PDP.
2. **Đặt role theo workload:** read, write, export, admin, migration có quyền riêng, không dùng một login toàn năng.
3. **Runtime không là owner/superuser:** không `SUPERUSER`, `BYPASSRLS`, `CREATEROLE`, DDL/owner khi không cần.
4. **`LOGIN` và `NOLOGIN` có chủ đích:** group role giữ privilege, login chỉ nhận membership cần thiết.
5. **Review membership/`SET ROLE`:** runtime không được leo sang owner/migrator/admin qua đường gián tiếp.
6. **Giới hạn `PUBLIC`:** không để schema, function, đặc biệt `SECURITY DEFINER` vô tình mở cho mọi role.
7. **Cấp quyền theo object và operation:** database/schema/table/column/sequence/function; không dùng `ALL` do tiện.
8. **Column allowlist:** chỉ SELECT/INSERT/UPDATE cột cần thiết, rà soát field mới khi schema đổi.
9. **RLS/row predicates:** tenant, owner/ACL, trạng thái và policy đúng; không dùng RLS owner-only nếu nghiệp vụ cần ACL chưa được biểu diễn.
10. **Hiểu bypass của RLS:** table owner, superuser/`BYPASSRLS`, policy permissive và đường function/view phải được kiểm tra.
11. **Actor context có nguồn đáng tin:** nếu dùng custom GUC trong pool, đặt từ authn server, transaction-local và hiểu nó không chống SQL tùy ý.
12. **Service PEP bảo vệ use case:** actor–action–resource–context, RBAC/ABAC, tenant, object, field, MFA và workflow được kiểm độc lập với DB credential.
13. **Conditional SQL khi ghi:** canonical ID, tenant, owner/ACL, status, version; 0 row không phải thành công.
14. **Chống SQL injection:** parameterized values, identifier allowlist, runtime validation; role hẹp chỉ giảm tác động khi xảy ra lỗi.
15. **Function/view được review:** owner, `SECURITY DEFINER`, `search_path`, `EXECUTE`, dependencies, RLS và field/row leakage.
16. **Default privileges an toàn:** role tạo object mới được xác định đúng; không tự cấp SELECT mọi cột nhạy cảm trong tương lai.
17. **Tách migration credential:** chỉ pipeline deploy có DDL, audit và approval; không nhét secret migration vào runtime pool.
18. **Session/pool isolation:** không reuse tenant, actor hoặc elevated role giữa requests/jobs.
19. **Vận hành thu hồi đúng:** `REVOKE`, role membership, session termination, credential rotation, role drift và reconciliation.
20. **Kiểm thử SQL với login thật:** ít nhất một case Permit, một Deny privilege/cột, một Deny owner cùng tenant và một Deny cross-tenant.
21. **Kiểm thử khi hệ thống lỗi:** PDP/PIP timeout, RLS policy sai, race/TOCTOU, version conflict, audit/outbox failure.
22. **Audit liên kết hai tầng:** DB login/current role, app actor, tenant, action, object, decision, commit outcome; không log secrets.
23. **Kiểm kê role định kỳ:** privileges, ownership, `PUBLIC`, membership, default grants và RLS, so với thiết kế được phê duyệt.
24. **Không biến lỗi permission thành bypass:** thiếu grant phải được sửa chính xác; không fallback dùng owner/superuser.

### Ba câu hỏi để tự đánh giá

Trước khi coi một database role là an toàn, hỏi:

1. **Nếu credential này bị lộ hoặc một SQL query bị khai thác, credential đó có thể đọc/ghi/ALTER những gì?**
2. **Database có đang dựa vào một actor/tenant context mà caller có thể tự giả mạo không?**
3. **Nếu app PEP bị gọi nhầm, role/column grants/RLS/SQL predicate còn chặn được những lỗi nào; và nếu DB policy bị lỗi, service có còn kiểm đúng quyền người dùng không?**

**Ghi nhớ:** **Database role là hàng rào least privilege ở tầng dữ liệu, không phải bản sao của RBAC ứng dụng.** Role DB giới hạn năng lực của từng service/worker theo schema, table, column, function và operation; application PEP quyết định user thật có được thực hiện action trên đúng resource/tenant hay không. Kết hợp **login tách biệt, ownership an toàn, GRANT/REVOKE chính xác, RLS/conditional SQL, transaction-scoped context đáng tin, kiểm soát function/view, audit và test đường âm tính** giúp giảm tác động khi một lớp authorization bị bỏ sót hoặc bị khai thác.
