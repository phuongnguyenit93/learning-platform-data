# Column-level security — Bảo vệ quyền truy cập ở cấp cột dữ liệu

> **Chương:** Data access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Quyền đọc một bản ghi **không đồng nghĩa** quyền đọc tất cả cột của bản ghi đó; quyền chỉnh sửa một trường **không đồng nghĩa** quyền cập nhật mọi thuộc tính. **Column-level security (CLS)** ràng buộc quyền đọc và ghi theo từng cột/nhóm cột, kết hợp **row-level, object-level, tenant-level authorization** và thực thi ở server.

Một ứng dụng quản lý nhân sự có bản ghi:

~~~json
{
  "employeeId": "e42",
  "tenantId": "t1",
  "displayName": "An",
  "department": "Engineering",
  "workEmail": "an@example.invalid",
  "personalEmail": "an.personal@example.invalid",
  "salaryMinor": 85000000,
  "bankAccountLast4": "1234",
  "internalInvestigationNote": "Restricted"
}
~~~

Một đồng nghiệp có thể được xem tên, phòng ban và email công việc, nhưng **không được tự động xem lương, email cá nhân hoặc ghi chú điều tra**. Một quản lý được cập nhật phòng ban của cấp dưới cũng không mặc nhiên được sửa lương, role, tenant hoặc trạng thái tài khoản.

Nếu API dùng:

~~~ts
// SAI: thiếu field-level authorization.
const employee = await employeeRepo.findById(req.params.id);
return res.json(employee);
~~~

hoặc:

~~~ts
// SAI: client có thể mass-assign role, salary, owner...
await employeeRepo.update(req.params.id, req.body);
~~~

thì hệ thống có thể gặp **excessive data exposure**, **mass assignment** và **broken authorization**, dù người dùng đã đăng nhập và bản ghi nằm trong tenant hợp lệ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Định nghĩa CLS và phân biệt với **row-level security (RLS)**, object-level, tenant-level và field-level authorization ở API.
- Thiết kế ma trận quyền **đọc/ghi riêng theo cột**, vai trò, chủ thể, tài nguyên và ngữ cảnh.
- Phân loại dữ liệu nhạy cảm, lập permission catalog và áp dụng nguyên tắc least privilege.
- Thực hành PostgreSQL `GRANT SELECT(column)`, `GRANT UPDATE(column)`, views và phối hợp RLS.
- Hiểu giới hạn của database column privileges khi end users đi qua cùng application DB role.
- Thực thi **projection allowlist**, DTO input allowlist, conditional writes, field mask/redaction và audit ở server.
- Ngăn rò qua `SELECT *`, ORM, GraphQL, search, export, cache, analytics, errors và aggregates.
- Xử lý chính sách động RBAC/ABAC, purpose, consent, revoke, policy cache và lỗi hệ thống.
- Xây dựng kiểm thử chứng minh cột cấm **không bị đọc, ghi, trả về hoặc suy luận trái phép**.

## 1. Column-level security là gì?

**Column-level security** kiểm soát ai được **SELECT/đọc**, **INSERT/khởi tạo**, **UPDATE/thay đổi** hoặc nhận dữ liệu của **một cột cụ thể**.

~~~text
Employee record e42
  display_name           -> team members may read
  work_email             -> team members may read
  personal_email         -> authorized HR or data subject
  salary_minor           -> authorized payroll/HR
  bank_account_last4     -> payroll for approved purpose
  investigation_note     -> designated investigators only
  mfa_recovery_codes     -> never expose as raw stored secret
~~~

CLS trả lời:

1. Actor có được xem nhân viên `e42` không?
2. Với `e42`, actor có được xem `salary_minor` không?
3. Actor được **sửa** `salary_minor` hay chỉ đọc?
4. Actor được đọc `personal_email` cho mục đích hiện tại không?
5. Nếu actor gọi export, có được xuất cột đó ra file không?
6. Khi dữ liệu đến cache/event/log, cột nhạy cảm có còn bị bảo vệ không?

**Quyền trên hàng và quyền trên cột là hai chiều độc lập:** được đọc bản ghi chưa chắc đọc được mọi cột; được quyền xem cột lương chưa chắc được xem lương của mọi nhân viên.

## 2. Phân biệt row-, object-, tenant- và column-level

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Chủ thể là ai? | User u17 đã xác thực |
| Function-level | Được gọi chức năng gì? | `employee.viewProfile` |
| Tenant-level | Được sử dụng tenant nào? | u17 active trong t1 |
| Row-level | Được truy cập hàng nào? | Chỉ nhân sự thuộc scope đã được ủy quyền |
| Object-level | Được tác động đối tượng nào? | `employee:e42` nhưng không phải `e44` |
| Column-level | Cột nào được đọc/ghi? | Đọc `work_email`, không đọc `salary_minor` |
| Context-aware | Khi nào/vì sao? | Payroll task được duyệt, session assurance |
| Data-layer | Hạn chế thực thi ở đâu? | Query projection, DB grants/RLS, guarded writes |

Một quyết định:

~~~text
ALLOW_READ(user, employee, column, context) =
  authenticated(user)
  AND tenantAccess(user, employee.tenant)
  AND objectAccess(user, employee)
  AND columnReadPermission(user, column, employee, context)
  AND noExplicitDeny(user, employee, column, context)
~~~

Không chỉ kiểm `employee.read` chung rồi trả toàn bộ object.

## 3. Ví dụ SaaS hai tenant

Giả sử:

~~~text
Tenant t1:
  employee e42: Engineering, owner u42, salary 85m
  employee e43: Finance, owner u43, salary 90m
  u17: Engineering team member
  u18: HR analyst, chỉ được xem payroll scope được phân công
  u19: payroll approver, được sửa salary nếu workflow hợp lệ
  u20: security investigator, đọc note trên case được phân công

Tenant t2:
  employee e44: owner u44, salary 95m
  u17: không có membership t2
~~~

Các quyền mẫu:

- `u17` được xem danh bạ của `e42`, không xem lương, email cá nhân hoặc investigation notes.
- `u18` có `employee.salary.read` với một tập nhân viên t1 được phê duyệt; **không tự có salary.update**.
- `u19` có `employee.salary.update` nếu payroll workflow đã approve, nhưng không tự đọc investigation notes.
- `u20` có `employee.investigationNote.read` cho case được phân công, không tự được xem salary.
- Không user t1 nào được dùng ID đoán được để đọc `e44@t2`.
- MFA recovery secrets không được trả thô qua profile API của bất kỳ role nào.

| Cột / thao tác | u17 teammate | u18 HR analyst | u19 approver | u20 investigator |
|---|---|---|---|---|
| `display_name` đọc trong scope | Có | Có | Có | Theo case |
| `work_email` đọc trong scope | Có | Có | Có | Theo case |
| `personal_email` đọc | Không | Theo purpose | Không mặc định | Theo case |
| `salary_minor` đọc | Không | Theo HR scope | Theo workflow | Không |
| `salary_minor` sửa | Không | Không | Chỉ khi approved | Không |
| `bank_account_last4` đọc | Không | Theo payroll purpose | Theo nhu cầu | Không |
| `investigation_note` đọc | Không | Không | Không | Theo case |
| `tenant_id` sửa | Không | Không | Không | Không |
| MFA recovery codes đọc raw | Không | Không | Không | Không |

Các ô “Có” **luôn phụ thuộc quyền trên hàng/object/tenant**, không phải toàn tenant hoặc toàn bảng.

## 4. Thiết kế permission theo action và cột

Một permission catalog:

~~~text
employee.directory.read
employee.workEmail.read
employee.personalEmail.read
employee.salary.read
employee.salary.update
employee.bankAccountSummary.read
employee.investigationNote.read
employee.department.update
employee.profile.export
employee.payroll.export
employee.sensitiveFields.breakGlass
~~~

Các permission **đọc và ghi tách biệt**:

~~~text
read(employee.salary) != update(employee.salary)
update(employee.department) != update(employee.role)
read(employee.profile) != export(employee.payroll)
~~~

Một PDP input:

~~~json
{
  "subject": {"id":"u18","tenantId":"t1","role":"hr_analyst"},
  "action": "employee.salary.read",
  "resource": {
    "type":"employee",
    "id":"e42",
    "tenantId":"t1",
    "column":"salary_minor"
  },
  "context": {
    "purpose":"approved_payroll_review",
    "caseId":"payroll-cycle-42"
  }
}
~~~

**Không tin `purpose` hoặc `caseId` chỉ vì client gửi chuỗi này.** Server cần xác minh workflow/approval còn hiệu lực, gắn actor/tenant/resource/action.

## 5. PEP/PDP/PIP/PAP và enforcement

~~~mermaid
flowchart TD
    A[Client yêu cầu xem/sửa employee] --> B[PEP authenticate and map action]
    B --> C[PIP: tenant, object, column classification]
    D[PAP: field policy, RBAC ABAC version] --> E[PDP: decide row, column, context]
    C --> E
    E --> F{PERMIT?}
    F -- No --> G[DENY or omit field]
    F -- Yes --> H[Projected SELECT or guarded UPDATE]
    H --> I[Field-aware serializer]
    I --> J[Audit decision + enforcement outcome]
    G --> J
~~~

- **PEP:** API handler, GraphQL resolver, service, worker hoặc repository chặn đường truy cập dữ liệu.
- **PDP:** Tính PERMIT/DENY cho subject/action/resource/column/context, trả obligations về masking/redaction nếu được policy định nghĩa.
- **PIP:** Role, group, membership, case assignment, classification, consent/approval, object state.
- **PAP:** Quản lý permission catalog, policy version, approvals và revoke.
- **Data layer:** Query chính xác columns, SELECT/INSERT/UPDATE có guard, không chỉ ẩn field trên frontend.
- **Audit:** Ghi quyền và kết quả thực thi, tránh ghi giá trị bí mật/lương.

**Không để PEP đưa dữ liệu bí mật vào response rồi trông chờ frontend tự lọc.**

## 6. Phân loại dữ liệu để thiết kế column policy

| Classification | Ví dụ | Chính sách gợi ý |
|---|---|---|
| Public | Public profile display name | Được xem khi resource/API scope phù hợp |
| Internal | Work email, department | Authenticated + tenant/object scope |
| Confidential | Personal email, address | Role/purpose/need-to-know |
| Restricted | Salary, fraud notes, compensation decisions | Narrow roles, approval, audit |
| Secret | Reset token, MFA recovery secret, API credentials | Không trả raw qua generic API; secret manager/workflow riêng |

**Classification không tự cấp quyền:** `salary_minor` là restricted vẫn cần rule nêu ai được xem/sửa, vì sao và trong phạm vi tài nguyên nào.

Quyết định có thể chịu ảnh hưởng của:

- Role (`hr_analyst`, payroll approver, investigator).
- Relation với employee/case/project.
- Purpose và approval đã được server xác minh.
- Mức nhạy cảm, consent/retention và điều kiện pháp lý liên quan.
- Trạng thái nhân viên, case, incident hoặc legal hold.
- Session assurance/MFA/time window theo policy.
- Explicit deny và Separation of Duties (SoD).

**Một role `HR` không tự cho đọc lương trong mọi tenant.**

## 7. Database column privilege khác API field-level authorization

**DB column privileges** kiểm một **database role** có thể trực tiếp SELECT/INSERT/UPDATE cột nào.

**API field-level authorization** kiểm một **end user/service actor** được xem hay sửa field nào trên resource nào, theo business policy.

Giả sử mọi request từ u17, u18, u19 đi qua một pool PostgreSQL role:

~~~text
Database sees: app_runtime
Business identities: user u17, u18, u19
~~~

Nếu role `app_runtime` được `GRANT SELECT(salary_minor)` để phục vụ HR endpoint, database **không tự phân biệt u17 với u18**. Một controller lỗi dùng cùng role vẫn có thể đọc lương cho u17 nếu thiếu PEP/PDP/guard đúng.

Các lớp nên kết hợp:

1. PEP/PDP kiểm actor/action/tenant/object/column.
2. Repository dùng projection và allowlisted updates.
3. Tách DB roles theo chức năng/service khi khả thi.
4. RLS/guarded SQL bảo vệ tenant/row.
5. Views, column privileges, restricted roles làm defense in depth.
6. Output serializer/DTO tiếp tục thực thi chính sách API.
7. Kiểm permissions của worker, BI/admin tools, không chỉ HTTP routes.

**Không thể suy “DB đã có column GRANT nên mọi API user được bảo vệ”.**

## 8. Bảo vệ xuyên nhiều lớp

~~~text
Frontend:
  Ẩn field/button không được phép -> trải nghiệm
  KHÔNG là ranh giới bảo mật.

HTTP/GraphQL/gRPC:
  Authenticate + PDP per actor, action, object, field.
  Bắt buộc ở server.

Repository:
  Explicit SELECT columns + guarded UPDATE fields.
  Ngăn query rộng, field injection và TOCTOU.

Database:
  Least-privilege role, column GRANTs,
  RLS + constraints + views/functions nếu phù hợp.

Search/cache/export/warehouse:
  Authorized row/field projection theo mỗi consumer.
  Không để dữ liệu dẫn xuất thành đường bypass.
~~~

Một request được quyền đọc profile không được làm hệ thống log cả salary, đưa full employee entity vào cache công khai hoặc gửi full payload trong SSE notification. Ranh giới quyền phải theo dữ liệu đến mọi kênh tiêu thụ.

## 9. Schema PostgreSQL cho ví dụ nhân sự

~~~sql
CREATE TABLE public.employee_profiles (
  tenant_id uuid NOT NULL,
  employee_id uuid NOT NULL,
  display_name text NOT NULL,
  department text NOT NULL,
  work_email text,
  personal_email text,
  salary_minor bigint,
  bank_account_last4 char(4),
  investigation_note text,
  classification text NOT NULL DEFAULT 'internal',
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, employee_id)
);

CREATE INDEX employee_profiles_by_department
  ON public.employee_profiles (tenant_id, department);
~~~

- Composite primary key giúp tránh joins/foreign keys lệch tenant khi được dùng nhất quán.
- `salary_minor` là số nguyên đơn vị tiền nhỏ nhất; cần định nghĩa currency/scale.
- `classification` có thể phản ánh sensitivity của object, **không thay classification riêng của column**.
- `version` hỗ trợ optimistic concurrency cho updates.
- DDL bảng chưa tạo authorization: vẫn cần DB roles, RLS, permission/constraints.
- Không lưu raw MFA codes trong generic employee table.

Có thể tách bảng theo độ nhạy:

~~~text
employee_directory
employee_private_contacts
employee_compensation
employee_investigation_records
identity_credentials / secret manager
~~~

**Tách bảng không tự bảo vệ** nếu service vẫn JOIN rồi trả tất cả, nhưng giúp tách DB privileges, service ownership và giới hạn `SELECT *`.

## 10. SQL: column-level GRANT trên PostgreSQL

Các DB roles theo chức năng:

~~~sql
-- Do migration/admin role thực hiện.
CREATE ROLE directory_reader NOLOGIN;
CREATE ROLE hr_salary_reader NOLOGIN;
CREATE ROLE payroll_salary_writer NOLOGIN;

GRANT USAGE ON SCHEMA public
TO directory_reader, hr_salary_reader, payroll_salary_writer;

-- Ngăn quyền mặc định trên bảng cho PUBLIC.
REVOKE ALL PRIVILEGES
ON TABLE public.employee_profiles FROM PUBLIC;

-- Chỉ những cột danh bạ cần đọc.
GRANT SELECT (
  tenant_id,
  employee_id,
  display_name,
  department,
  work_email
) ON TABLE public.employee_profiles
TO directory_reader;

-- Reader lương chỉ đọc cột phù hợp chức năng.
GRANT SELECT (
  tenant_id,
  employee_id,
  salary_minor
) ON TABLE public.employee_profiles
TO hr_salary_reader;

-- Writer cần nhận diện hàng/version và cập nhật cột hẹp.
GRANT SELECT (
  tenant_id,
  employee_id,
  version
) ON TABLE public.employee_profiles
TO payroll_salary_writer;

GRANT UPDATE (
  salary_minor,
  version
) ON TABLE public.employee_profiles
TO payroll_salary_writer;
~~~

Kết quả kỳ vọng **nếu role thực sự chỉ có các grants nêu trên**:

~~~sql
-- Thực thi bằng directory_reader.
SELECT employee_id, display_name, work_email
FROM public.employee_profiles;
-- Các cột này có thể được SELECT theo quyền cột,
-- song vẫn chịu RLS/row scope.

SELECT employee_id, salary_minor
FROM public.employee_profiles;
-- Permission denied nếu thiếu quyền salary_minor.
~~~

**Lưu ý các điều dễ sai:**

- `GRANT SELECT(column)`/`UPDATE(column)` cấp quyền cho **DB role**, không cho mỗi HTTP user.
- Nếu role còn **table-level SELECT**, quyền cột riêng không làm bảng bị hạn chế theo kiểu deny.
- PostgreSQL kiểm quyền cho các cột được tham chiếu trong `WHERE`, `ORDER BY`, `JOIN` hoặc `RETURNING`, không chỉ cột hiện ra.
- `SELECT *` thường yêu cầu quyền đọc các cột được expand; nên tránh trong code nhạy cảm dù DB có thể chặn.
- `REVOKE ... FROM PUBLIC` không gỡ grants qua role khác; phải audit **effective privileges**.
- `GRANT UPDATE(salary_minor)` không kiểm user được sửa salary của **employee nào**.
- Role writer không nên có `DELETE`, `TRUNCATE` hoặc table owner privileges nếu không cần.
- Quyền database không thay approval, SoD, tenant, resource và session policies.

### INSERT và DELETE không cùng semantics

PostgreSQL có column-specific privileges cho `SELECT`, `INSERT` và `UPDATE`. Tuy nhiên một command tạo employee phải đặt tenant/owner từ server context; được INSERT một cột không có nghĩa client được tự khai giá trị cột đó.

`DELETE` là thao tác trên **hàng**, không phải “xóa cột”; cần DELETE grant và row/action policy riêng. `TRUNCATE` là thao tác ở mức bảng, không được lọc theo RLS như DELETE, nên không cấp cho runtime role thông thường.

## 11. Quyền hiệu lực là tập hợp các GRANT

Một DBA viết:

~~~sql
REVOKE SELECT (salary_minor)
ON TABLE public.employee_profiles FROM directory_reader;
~~~

**Chưa chắc ngăn directory_reader đọc salary** nếu role còn kế thừa table-level `GRANT SELECT ON employee_profiles` hoặc membership có quyền rộng.

Hiệu lực có thể đến từ:

~~~text
GRANT trực tiếp trên table
GRANT trực tiếp trên column
Role membership / inherited privileges
GRANT cho PUBLIC
Owner/superuser/privileged execution
View/function chạy với owner/definer privileges
~~~

Do đó:

1. Tạo runtime roles riêng theo trách nhiệm.
2. Tránh table-level SELECT rộng khi mục tiêu là hạn chế cột.
3. Dùng DB introspection và thử truy vấn bằng **runtime role thật**.
4. Review default privileges và grants sau schema migrations.
5. Kiểm views/functions/materialized views/reporting roles có thể chứa lại salary.
6. Không dùng migration owner/superuser để test CLS.
7. Ghi rõ service nào dùng role nào; không dùng một DB role toàn quyền cho mọi API.

**`REVOKE` không phải explicit deny của business policy**. Nếu role còn quyền qua một grant khác, quyền có thể vẫn hiệu lực.

## 12. RLS và column privileges: hai trục đồng thời

**Row-Level Security (RLS)** giới hạn **hàng**, còn column privileges giới hạn **cột**:

~~~text
directory_reader:
  SELECT display_name, department, work_email
  NOT SELECT salary_minor

RLS tenant guard:
  only rows tenant = t1

Effective data:
  authorized rows intersect authorized columns
~~~

Một RLS policy tenant:

~~~sql
ALTER TABLE public.employee_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.employee_profiles FORCE ROW LEVEL SECURITY;

CREATE POLICY employee_tenant_read
ON public.employee_profiles
FOR SELECT
TO directory_reader, hr_salary_reader, payroll_salary_writer
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Caveats quan trọng:**

- `app.tenant_id` phải do server xác minh rồi đặt trên **đúng transaction/connection**; user không được tự chọn tenant authority.
- Runtime role không là superuser hoặc có `BYPASSRLS`; tránh table owner privileges.
- Tenant-only RLS vẫn có thể cho role thấy **mọi rows cùng tenant**, nên cần object-level guards.
- Nhiều **permissive policies** cùng command/role có thể kết hợp bằng **OR**, không tự thành tenant AND owner.
- RLS ở DB role không tự xét mỗi user HTTP khi cùng dùng app role.
- Custom GUC có thể bị thay nếu attacker chạy SQL tùy ý dưới app role; dùng như defense in depth.

### Transaction-local tenant context

~~~ts
async function withTrustedTenant<T>(
  db: Database,
  tenantId: string, // Server verified.
  work: (tx: DbTransaction) => Promise<T>
): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [tenantId]
    );
    return work(tx);
  });
}
~~~

`true` đặt setting trong transaction. `set_config` và truy vấn phải cùng connection; commit/rollback không để context của t1 rò sang t2 khi pool dùng lại connection.

## 13. Database views: chỉ xuất cột cần, nhưng phải review privileges và RLS

Một view danh bạ:

~~~sql
-- Một cách thay thế cho app role đọc trực tiếp bảng gốc.
CREATE VIEW public.employee_directory_view AS
SELECT tenant_id, employee_id, display_name,
       department, work_email
FROM public.employee_profiles;

GRANT SELECT ON public.employee_directory_view
TO directory_reader;
~~~

View chỉ chứa các cột đã liệt kê. Nhưng:

- View **không thu hồi** quyền caller đang có trên bảng gốc. Nếu muốn view là đường duy nhất, cần review và hạn chế base-table grants theo kiến trúc.
- Trong PostgreSQL, views có các semantics về privileges/RLS của owner hoặc invoker tùy phiên bản/cấu hình. Không mặc định RLS của caller áp y hệt qua view.
- Tùy phiên bản, các tùy chọn như `security_invoker` và `security_barrier` ảnh hưởng cách xác thực/quá trình truy vấn, không tự bảo đảm field/tenant policies.
- View bảo vệ **cột được trả** nhưng không tự kiểm user được đọc **hàng nhân viên nào**.
- View với điều kiện tenant lấy từ body/URL chưa chắc đủ nếu không xác minh actor/tenant.
- `SECURITY DEFINER` stored functions cần được review owner, `search_path`, `EXECUTE` grants và dynamic SQL.

**View hoặc column grants là các thiết kế có thể kết hợp/điều chỉnh**, không cần dùng mọi cơ chế đồng thời nếu quyền hiệu lực và các đường truy cập đã được bảo vệ.

## 14. Query projection: chỉ đọc cột cho chức năng

Một API danh bạ:

~~~sql
-- $1 trustedTenantId, $2 employeeId
SELECT employee_id, display_name,
       department, work_email
FROM public.employee_profiles
WHERE tenant_id = $1 AND employee_id = $2;
~~~

Tốt hơn `SELECT *`, nhưng **chưa đủ object-level authorization** nếu không phải ai ở t1 cũng được đọc e42. Cần PDP/guard về owner/team/ACL.

Một ORM projection minh họa:

~~~ts
const directory = await db.employeeProfile.findFirst({
  where: {
    tenantId: trustedTenantId,
    employeeId: requestedEmployeeId
    // Thêm object scope theo policy.
  },
  select: {
    employeeId: true,
    displayName: true,
    department: true,
    workEmail: true
  }
});

if (!directory) return http(404);
return http(200, directory);
~~~

Anti-pattern:

~~~ts
// SAI: full entity có salary/privateNote.
const employee = await db.employeeProfile.findUnique({
  where: { employeeId: requestedEmployeeId }
});
logger.info("employee", employee);
return employee;
~~~

Ngay cả khi serializer xóa salary khỏi HTTP response, salary có thể đã vào log/cache/error reporting. **Projection sớm** giảm dữ liệu nằm trong memory và trong các bản sao không kiểm soát.

### Truy vấn salary có guard riêng

~~~sql
-- $1 tenantId, $2 employeeId, $3 authenticated HR actorId
SELECT e.employee_id, e.salary_minor
FROM public.employee_profiles AS e
WHERE e.tenant_id = $1
  AND e.employee_id = $2
  AND EXISTS (
    SELECT 1 FROM hr_salary_assignments AS a
    WHERE a.tenant_id = e.tenant_id
      AND a.employee_id = e.employee_id
      AND a.actor_id = $3
      AND a.active = TRUE
      AND a.expires_at > CURRENT_TIMESTAMP
  );
~~~

Đây là **guard theo object minh họa**; service PEP vẫn phải kiểm permission `employee.salary.read`, membership/purpose/approval nếu policy yêu cầu. Không dùng SQL này với actor ID tự khai.

## 15. Masking, redaction và transformation khác quyền đọc raw

| Kết quả PDP | Ví dụ | Ý nghĩa |
|---|---|---|
| `DENY` | Omit `salaryMinor` | Actor không có quyền |
| `MASK` | `"****1234"` | Chỉ thấy một phần số tài khoản |
| `TRANSFORM` | Salary band thay exact salary | Chỉ được xem khoảng |
| `AGGREGATE` | Tổng payroll nhóm đã kiểm ngưỡng | Chỉ có quyền báo cáo tổng |
| `PERMIT_RAW` | Salary exact | Đủ permission/approval |

**Masking không thay authorization**: nếu actor không được biết tài khoản ngân hàng tồn tại thì trả `"****1234"` vẫn có thể lộ thông tin.

### Omit và null khác nhau

~~~json
{"displayName":"An","workEmail":"an@example.invalid"}
~~~

so với:

~~~json
{"displayName":"An","salaryMinor":null}
~~~

`null` có thể mang nghĩa “giá trị chưa có”, “không được xem” hoặc “giá trị thực NULL”. API phải định nghĩa output contract rõ, tránh error/redaction metadata làm lộ sự tồn tại của cột nhạy cảm.

### Masking và encryption không đồng nhất

- **Encryption at rest** bảo vệ dữ liệu lưu trữ nhưng không tự phân quyền một truy vấn đã giải mã.
- **Transport TLS** bảo vệ mạng nhưng không chứng minh user được xem salary.
- **Masking** giảm độ chi tiết output, không loại bỏ bản raw trong logs/DB.
- **Tokenization/secret manager** hạn chế việc lấy giá trị gốc nhưng vẫn cần quyền giải token.
- **CLS** quyết định khi nào, cho ai và ở mức nào được đọc/ghi/biến đổi.

Không dùng lý do “cột đã mã hóa” để trả tất cả ciphertext hoặc decryption keys cho mọi service.

## 16. TypeScript: mô hình actor, column và nguồn ngữ cảnh

Một ví dụ PDP mô phỏng các business fields:

~~~ts
type ReadableColumn =
  | "displayName"
  | "department"
  | "workEmail"
  | "personalEmail"
  | "salaryMinor"
  | "bankAccountLast4"
  | "investigationNote";

type Actor = {
  id: string;
  tenantId: string; // Server-verified active tenant.
  active: boolean;
  roles: readonly ("employee" | "hr_analyst" |
                   "payroll_approver" | "investigator")[];
};

type EmployeeResource = {
  id: string;
  tenantId: string;
  department: string;
  ownerUserId: string;
  classification: "internal" | "restricted";
};

type VerifiedAccessContext = {
  isTenantMember: boolean;
  canViewEmployeeObject: boolean;
  hasApprovedHrAssignment: boolean;
  hasApprovedPayrollPurpose: boolean;
  hasActiveInvestigationCase: boolean;
  strongSessionAssurance: boolean;
  policyVersion: string;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode };
}

function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode };
}

const POLICY_VERSION = "employee-column-v4";
~~~

`Actor` đến từ authentication, `EmployeeResource` đến từ tenant-scoped PIP/DB. Các Boolean trong `VerifiedAccessContext` **là kết quả server đáng tin**, không phải flags từ request JSON.

Ví dụ `hasApprovedHrAssignment` phải được xác minh là assignment cho **u18, e42, tenant t1**, đúng mục đích và còn hiệu lực. Không cache một Boolean u18 được xem salary rồi reuse cho employee e43.

## 17. TypeScript: PDP đọc từng cột

~~~ts
function decideReadColumn(
  actor: Actor,
  employee: EmployeeResource,
  column: ReadableColumn,
  ctx: VerifiedAccessContext
): Decision {
  if (!actor.active ||
      !ctx.isTenantMember ||
      !ctx.canViewEmployeeObject ||
      actor.tenantId !== employee.tenantId ||
      ctx.policyVersion !== POLICY_VERSION) {
    return deny("RESOURCE_OR_CONTEXT_DENIED");
  }

  switch (column) {
    case "displayName":
    case "department":
    case "workEmail":
      return permit("DIRECTORY_FIELD_ALLOWED");

    case "personalEmail":
      if (employee.ownerUserId === actor.id ||
          (actor.roles.includes("hr_analyst") &&
           ctx.hasApprovedHrAssignment)) {
        return permit("PERSONAL_CONTACT_ALLOWED");
      }
      return deny("PERSONAL_CONTACT_DENIED");

    case "salaryMinor":
      if (actor.roles.includes("hr_analyst") &&
          ctx.hasApprovedHrAssignment &&
          ctx.hasApprovedPayrollPurpose &&
          ctx.strongSessionAssurance) {
        return permit("SALARY_READ_ALLOWED");
      }
      return deny("SALARY_READ_DENIED");

    case "bankAccountLast4":
      if (actor.roles.includes("hr_analyst") &&
          ctx.hasApprovedPayrollPurpose &&
          ctx.hasApprovedHrAssignment) {
        return permit("BANK_SUMMARY_ALLOWED");
      }
      return deny("BANK_SUMMARY_DENIED");

    case "investigationNote":
      if (actor.roles.includes("investigator") &&
          ctx.hasActiveInvestigationCase &&
          ctx.strongSessionAssurance) {
        return permit("INVESTIGATION_NOTE_ALLOWED");
      }
      return deny("INVESTIGATION_NOTE_DENIED");
  }
}
~~~

TypeScript union giúp tránh field lạ trong code được type-check. **Runtime requests vẫn cần parse/allowlist**, vì JSON đầu vào không tuân TypeScript. Nếu thêm field mới mà không có rule, policy phải **deny by default**; không thêm default `permit`.

### Không sử dụng quyền cột sai đối tượng

Một user được xem salary của e42 qua HR approval không vì thế được xem salary của e43. Tương tự, một `investigationNote` thuộc case khác không được tiết lộ chỉ vì actor có role investigator. Resource- và context-binding là bắt buộc.

## 18. TypeScript: kiểm field list do client yêu cầu

Client có thể gọi:

~~~json
{"fields":["displayName","workEmail","salaryMinor"]}
~~~

Server parse field catalog, rồi kiểm PDP cho **từng field**:

~~~ts
const FIELD_CATALOG = [
  "displayName", "department", "workEmail",
  "personalEmail", "salaryMinor",
  "bankAccountLast4", "investigationNote"
] as const;

function parseColumns(raw: unknown): ReadableColumn[] | null {
  if (!Array.isArray(raw) || raw.length === 0 ||
      raw.length > FIELD_CATALOG.length) {
    return null;
  }
  const names = new Set<string>(FIELD_CATALOG);
  const result: ReadableColumn[] = [];

  for (const value of raw) {
    if (typeof value !== "string" ||
        !names.has(value) ||
        result.includes(value as ReadableColumn)) {
      return null;
    }
    result.push(value as ReadableColumn);
  }
  return result;
}

type ProjectionDecision =
  | { allowed: true; fields: readonly ReadableColumn[] }
  | { allowed: false };

function authorizeRequestedColumns(
  actor: Actor,
  employee: EmployeeResource,
  requested: readonly ReadableColumn[],
  ctx: VerifiedAccessContext
): ProjectionDecision {
  const allAllowed = requested.every(
    (col) => decideReadColumn(
      actor, employee, col, ctx
    ).effect === "PERMIT"
  );
  return allAllowed
    ? { allowed: true, fields: requested }
    : { allowed: false };
}
~~~

Ví dụ chọn **strict mode**: nếu client yêu cầu field cấm thì từ chối toàn bộ request. Một API có thể chọn **partial projection**, chỉ trả allowed fields, nhưng cần contract rõ về missing fields và không leak metadata qua lý do bị omit.

**Không ghép tên cột do client gửi trực tiếp vào SQL**. SQL parameters dùng cho **giá trị**, không thay an toàn được identifiers. Query builder cần map field đã authorize sang tên cột cố định từ allowlist server; không dùng một chuỗi `SELECT <client-provided-columns> FROM ...`.

### Cẩn thận với TypeScript cast

Cast `value as ReadableColumn` trong ví dụ chỉ an toàn vì đã kiểm catalog. Nếu code bỏ bước `names.has(value)`, cast **không validate runtime** và không phải biện pháp bảo mật.

## 19. Write permissions: ngăn mass assignment

Một endpoint chung nguy hiểm:

~~~http
PATCH /api/tenants/t1/employees/e42
Content-Type: application/json

{
  "displayName": "An",
  "department": "Engineering",
  "salaryMinor": 1,
  "tenantId": "t2",
  "role": "admin"
}
~~~

Nếu server dùng:

~~~ts
// SAI: những thuộc tính nhạy cảm do client chọn.
await db.employeeProfile.update({
  where: { employeeId: req.params.employeeId },
  data: req.body
});
~~~

thì permission `employee.department.update` có thể bị nâng thành thay salary/tenant/role. **Validation input shape không thay kiểm quyền từng field**, nhưng strict allowlist giúp không có field trái ý len vào write.

### Tách command theo business action

~~~text
PATCH /employees/:id/display-name
  permission: employee.displayName.update

PATCH /employees/:id/department
  permission: employee.department.update

POST /payroll/employee/:id/salary-changes
  permission: employee.salary.changeRequest

POST /payroll/salary-changes/:requestId/approve
  permission: employee.salary.approve

POST /payroll/salary-changes/:requestId/apply
  permission: employee.salary.update
~~~

Đây không bắt buộc là số lượng endpoints phải có, nhưng **business actions phải riêng**, không dùng một generic `employee.write` để sửa mọi cột.

### Strict DTO + explicit mapping

~~~ts
type SalaryChangeInput = {
  proposedSalaryMinor: number;
  expectedEmployeeVersion: number;
  approvalId: string;
};

function parseSalaryChangeInput(
  raw: unknown
): SalaryChangeInput | null {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) return null;

  const r = raw as Record<string, unknown>;
  const allowed = [
    "proposedSalaryMinor",
    "expectedEmployeeVersion",
    "approvalId"
  ];
  if (Object.keys(r).some((k) => !allowed.includes(k))) {
    return null;
  }
  if (!Number.isSafeInteger(r.proposedSalaryMinor) ||
      Number(r.proposedSalaryMinor) < 0 ||
      !Number.isSafeInteger(r.expectedEmployeeVersion) ||
      Number(r.expectedEmployeeVersion) < 0 ||
      typeof r.approvalId !== "string" ||
      r.approvalId.length === 0) {
    return null;
  }
  return {
    proposedSalaryMinor: Number(r.proposedSalaryMinor),
    expectedEmployeeVersion: Number(r.expectedEmployeeVersion),
    approvalId: r.approvalId
  };
}
~~~

DTO không có `tenantId`, `employeeId`, `actorId`, `role` hoặc `salaryApproved` do client được tùy ý khai. Server lấy tenant/actor từ authentication và employee ID từ route rồi **resolve resource thật**.

## 20. PDP cho updateSalary khác readSalary

Một actor được đọc salary **không tự có quyền sửa**.

~~~ts
type VerifiedSalaryUpdateContext = {
  actorTenantMembershipActive: boolean;
  actorPayrollWriteGrantActive: boolean;
  approvalValidForEmployeeAndAmount: boolean;
  requesterAndApproverIndependent: boolean;
  strongSessionAssurance: boolean;
  policyVersion: string;
};

function decideSalaryUpdate(
  actor: Actor,
  employee: EmployeeResource,
  ctx: VerifiedSalaryUpdateContext
): Decision {
  if (!actor.active ||
      actor.tenantId !== employee.tenantId ||
      !actor.roles.includes("payroll_approver") ||
      !ctx.actorTenantMembershipActive ||
      !ctx.actorPayrollWriteGrantActive ||
      !ctx.approvalValidForEmployeeAndAmount ||
      !ctx.requesterAndApproverIndependent ||
      !ctx.strongSessionAssurance ||
      ctx.policyVersion !== POLICY_VERSION) {
    return deny("SALARY_UPDATE_DENIED");
  }
  return permit("SALARY_UPDATE_ALLOWED");
}
~~~

Các flags ở đây là **PIP outputs đã xác minh và ràng employee, amount, actor, tenant, approval ID và time**. Nếu không, client có thể đưa approval của e42 để cập nhật e43 hoặc đưa salary ngoài số đã duyệt.

### Phân biệt người yêu cầu và người duyệt

Trong workflow thay lương, `requester` và `approver` có thể phải là hai người khác nhau theo SoD. Actor áp dụng thay đổi cũng có thể cần danh tính khác, tùy policy. Không lấy `approvedBy` hoặc `isApproved=true` trong body làm bằng chứng; dùng approval record có integrity và trạng thái được quản lý ở server.

## 21. SQL: guarded UPDATE đúng cột và đúng đối tượng

Giả sử `salary_change_approvals` lưu bằng chứng approval từ quy trình có thẩm quyền. Một guard minh họa:

~~~sql
-- $1 tenantId trusted
-- $2 employeeId
-- $3 authenticated payroll actorId
-- $4 proposedSalaryMinor validated
-- $5 expectedEmployeeVersion
-- $6 verified approvalId
UPDATE public.employee_profiles AS e
SET salary_minor = $4,
    version = e.version + 1
WHERE e.tenant_id = $1
  AND e.employee_id = $2
  AND e.version = $5
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = e.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
      AND m.can_update_salary = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM salary_change_approvals AS a
    WHERE a.tenant_id = e.tenant_id
      AND a.employee_id = e.employee_id
      AND a.approval_id = $6
      AND a.approved_salary_minor = $4
      AND a.status = 'approved'
      AND a.used_at IS NULL
      AND a.expires_at > CURRENT_TIMESTAMP
      AND a.approved_by <> a.requested_by
  )
RETURNING e.employee_id, e.version;
~~~

Điểm tốt:

- Câu `UPDATE` chỉ sửa `salary_minor` và `version`, không sửa `owner`/`tenant`/`department`.
- Tenant/employee/version/membership/approval đều được kiểm.
- Approval phải khớp **employee và amount**.
- Nếu `RETURNING` không có hàng, **không báo APPLIED**.
- Không trả raw salary trong `RETURNING` khi writer không có permission đọc salary.
- `expectedVersion` giúp ngăn stale updates sau khi object đổi.

**Chú ý:** SQL là **giải thích guarded write**, chưa đủ quy trình production. Nó giả định database privileges, RLS `UPDATE` policy, schema và các bảng grant đã được cấu hình tương thích. Ví dụ RLS mục 12 chỉ có SELECT policy; muốn chạy UPDATE phải có policy UPDATE/`USING`/`WITH CHECK` phù hợp. Không tắt RLS hoặc dùng superuser để né việc thiếu policy.

### One-time approval phải được tiêu thụ nguyên tử

Kiểm `a.used_at IS NULL` trong `EXISTS` **không tự tiêu thụ approval**. Nếu approval chỉ dùng một lần, phải:

~~~text
BEGIN TRANSACTION
  1. Lock approval row (SELECT ... FOR UPDATE)
     và kiểm actor/action/tenant/employee/amount/expiry.
  2. Lock hoặc guarded UPDATE employee theo version.
  3. Update approval used_at / status consumed
     có điều kiện, kiểm affected rows.
  4. Ghi audit và outbox.
COMMIT nếu mọi bước đạt; ngược lại ROLLBACK.
~~~

Bảo đảm concurrency còn phụ thuộc isolation/locking và membership revocation policy. Không giả một câu `UPDATE` có `EXISTS` tự giải quyết mọi race với role/approval ở bảng khác hoặc service khác.

## 22. TOCTOU, optimistic concurrency và thu hồi quyền

Race:

~~~text
T0: u19 có salary.update trên e42, workflow approved.
T1: PDP PERMIT.
T2: Approval bị revoke hoặc e42 chuyển tenant/owner.
T3: Repository UPDATE salary WHERE employee_id=e42.
T4: Ghi trái điều kiện quyền hiện hành.
~~~

Biện pháp:

1. Tenant/employee/action/approval/state/version có mặt trong guarded write.
2. Dùng `expectedVersion`, xử lý `CONFLICT` khi stale.
3. Với nhiều rows liên quan, transaction/locks và isolation phù hợp.
4. Nếu PDP ở service khác, xác định consistency/revision của permission và approval.
5. Không giữ cached PERMIT salary.update quá lâu hoặc dùng nó cho employee khác.
6. Role/approval/membership revoke phải ảnh hưởng đến writes trong SLA được xác định.
7. Approval one-time phải được consume nguyên tử với update.
8. Audit tách policy decision và enforcement outcome.
9. Side effects qua email/queue cần outbox/idempotent consumer.
10. Nếu không đủ dữ kiện, fail closed; không fallback generic UPDATE.

Không đồng nhất **một câu SQL có WHERE** với bảo đảm toàn bộ authorization đã nhất quán giữa nhiều dịch vụ. Mức consistency cần tương xứng với độ nhạy và hậu quả thao tác.

## 23. Indirect leakage: WHERE, ORDER BY và COUNT cũng là truy cập

API có thể không trả `salary_minor` nhưng vẫn tiết lộ qua:

~~~http
GET /employees?salaryMin=80000000
GET /employees?sortBy=salaryMinor
GET /employees?department=Engineering&salaryMax=90000000
~~~

Các đường suy luận:

- Lọc theo salary làm lộ ai vượt một ngưỡng.
- Sắp xếp theo salary tiết lộ thứ hạng dù không trả giá trị.
- Đếm kết quả với nhiều ngưỡng cho phép ước tính salary.
- `DISTINCT`/`GROUP BY`/facets có thể làm lộ distribution.
- Error message với điều kiện salary có thể tiết lộ sự tồn tại của field.
- Derived field `highIncomeFlag` có thể phản ánh dữ liệu cấm.

**Server phải authorize việc dùng cột cho filter, sort, group và predicate**, không chỉ fields trong JSON response.

Trong PostgreSQL, một query tham chiếu salary trong `WHERE` hoặc `ORDER BY` thường cần quyền `SELECT` trên salary column. Nhưng nếu ứng dụng dùng chung app DB role có quyền salary để phục vụ HR, public endpoint lỗi có thể dùng cùng role để lộ kết quả lọc. Business PEP/PDP vẫn bắt buộc.

### Allowlist sort/filter

~~~ts
const DIRECTORY_SORTS = [
  "displayName",
  "department"
] as const;

function isAllowedDirectorySort(raw: unknown): boolean {
  return typeof raw === "string" &&
    DIRECTORY_SORTS.some((s) => s === raw);
}
~~~

Không cho user danh bạ chọn `salaryMinor` làm sort chỉ vì kết quả không có salary field. Với user chỉ được đọc salary của một phần employee, sort theo salary trên **toàn tập** cũng có thể leak thứ tự của các rows không được phép.

## 24. Aggregate/reporting cũng có thể tiết lộ dữ liệu

~~~sql
SELECT department,
       AVG(salary_minor) AS average_salary
FROM public.employee_profiles
WHERE tenant_id = $1
GROUP BY department;
~~~

Nếu nhóm chỉ có một người, average salary chính là salary. Ngay cả nhóm lớn, nhiều query với bộ lọc khác nhau có thể suy ra salary của cá nhân.

Cần chính sách riêng cho:

1. `employee.payroll.aggregateRead` và `employee.payroll.export`.
2. Row/tenant/department scope trước khi aggregate.
3. Quyền sử dụng salary trong filter/sort/group.
4. Minimum group-size thresholds và suppress small groups khi cần.
5. Kiểm drill-down và differencing attacks khi query lặp với biến thể nhỏ.
6. Giới hạn precision, granularity, filters và query budget.
7. Với trường hợp nhạy cảm, có thể cần privacy techniques bổ sung; chỉ dùng group-size threshold không bảo đảm chống mọi suy luận.
8. Audit query scope/results sensitivity, không log giá trị salary raw.

**Aggregate là dữ liệu dẫn xuất cần phân quyền**, không mặc định public chỉ vì không trả một hàng nhân viên thô.

## 25. ORM, GraphQL và nested field authorization

~~~graphql
query Employee {
  employee(id: "e42") {
    displayName
    workEmail
    salaryMinor
    investigationNote
  }
}
~~~

Nếu resolver `employee` chỉ check object-level `employee.read` rồi trả full ORM entity, nested field resolvers có thể làm lộ các cột nhạy cảm.

Cần:

- Kiểm quyền **từng field** hoặc dùng policy-aware projection layer ở server.
- Không dùng DataLoader/cache full entity chung giữa actor/tenant/field scope khác nhau.
- Áp policy với fragments, aliases, variables, nested lists, relations và mutation response fields.
- Không coi field ẩn khỏi UI/schema là security boundary; client có thể tự viết query.
- Không prefetch `salaryMinor` rồi ghi vào log trước khi field resolver từ chối.
- Với GraphQL subscriptions/events, recheck field-level output khi phát từng update.

Một query aliases:

~~~graphql
query {
  a: employee(id: "e42") { displayName }
  b: employee(id: "e42") { salaryMinor }
}
~~~

Dù `a` và `b` trỏ cùng employee, phần `b` vẫn cần `employee.salary.read` trên e42. Nếu dùng GraphQL error/null cho field cấm, bảo vệ không để message tiết lộ giá trị hoặc resource existence ngoài quyền.

## 26. JSONB và derived fields vẫn phải có policy

Một cột `metadata jsonb` chứa:

~~~json
{
  "publicNote": "Team updated",
  "salaryAdjustmentReason": "Restricted",
  "fraudCaseId": "case42"
}
~~~

DB `GRANT SELECT(metadata)` là quyền trên **toàn cột JSONB**, không tự cấp quyền khác nhau cho `publicNote` và `fraudCaseId`. Cần tách private keys sang bảng/cột riêng hoặc project JSON qua query/view/function và áp field policy tại API.

Ví dụ:

~~~sql
SELECT employee_id,
       jsonb_build_object(
         'publicNote', metadata ->> 'publicNote'
       ) AS safe_metadata
FROM employee_extended
WHERE tenant_id = $1 AND employee_id = $2;
~~~

Projection chỉ là lớp output; phải bổ sung row/object authorization và review quyền database trên `metadata`. Không nhận JSON path tùy ý từ client để bypass field policy.

### Derived fields có độ nhạy riêng

~~~text
salaryBand          = derive(salaryMinor)
totalCompensation   = salaryMinor + bonus
highIncomeFlag      = salaryMinor > threshold
bankAccountLast4    = mask(bankAccountNumber)
~~~

Các giá trị này có thể lộ thông tin dù raw salary/account number không xuất hiện. Đánh giá **quyền đối với derived output**, không mặc định cho phép chỉ vì field name khác cột gốc.

## 27. Search index, cache, object storage và logs

Một luồng dữ liệu có thể đi xa hơn bảng PostgreSQL:

~~~text
PostgreSQL HR tables
  -> search index (autocomplete, snippets, facets)
  -> Redis cache (directory/full profile)
  -> SSE event stream (employee.updated)
  -> CSV/Excel/PDF export
  -> analytics warehouse/dashboard
  -> observability traces/logs
~~~

CLS phải theo data scope trên mọi đường:

**Search index:** Không index salary/privateNote vào một search index public. Search hits, facets, autocomplete, suggestions và count đều có thể làm lộ field. Nếu index lag ACL revocation, recheck trước khi hiển thị dữ liệu nhạy cảm.

**Cache:** Cache key/data cần xét actor/tenant/resource/field projection/policy revision; không tái sử dụng full HR entity từ u18 cho u17. Invalidate sau role/ACL/purpose/classification changes.

**Events:** `employee.salaryChanged` không được phát salary raw cho mọi subscriber. Cần per-recipient event permission và projection; `eventType`/`changedFields`/employee ID cũng có thể là metadata nhạy cảm.

**Exports:** CSV/Excel/PDF/report cần action riêng và allowlist fields, không tự suy từ quyền đọc UI. File tạm/private links cần bảo vệ, TTL và quyền xem/download phù hợp.

**Warehouse:** PostgreSQL RLS và column GRANT không tự áp lên bản sao analytics. BI dashboard/datasets phải có row/column policies và functional service accounts riêng.

**Logs/traces:** Không ghi full ORM entities, raw salary, tokens, decryption keys, investigative notes hoặc SQL bind values nhạy cảm. Audit giữ metadata đủ truy vết mà không trở thành kho secrets thứ hai.

## 28. Worker và export bất đồng bộ

Một job:

~~~json
{
  "jobId": "export-42",
  "requestedBy": "u18",
  "tenantId": "t1",
  "fields": ["employeeId", "displayName", "salaryMinor"],
  "status": "QUEUED"
}
~~~

`202 Accepted`/`QUEUED` **không chứng minh mọi field trong job đã được cấp quyền**.

Worker cần:

1. Verify producer/job provenance và requester/delegated grant.
2. Check action `employee.payroll.export`.
3. Resolve đúng tập employees theo tenant và object scope.
4. Authorize từng field/row hoặc tập hợp đã được chứng minh hợp lệ.
5. Recheck expiry/role/purpose tại execution theo policy, hoặc dùng committed authorization artifact có provenance, scope, TTL và revoke semantics rõ.
6. Giới hạn số hàng/cột, batch size, concurrency và sensitive export rate.
7. Lưu export trong storage riêng, download URL chỉ cấp theo permission.
8. Ghi audit job/fields/scope/commit outcome, không log raw salary.
9. Dọn file tạm và quản lý link expiry/revocation.
10. Không chạy worker bằng DB superuser/owner chỉ để bỏ qua grants.

**Confused deputy:** Worker có DB role mạnh bị user ít quyền lợi dụng để export lương cả tenant nếu nó tin body `fields=["salaryMinor"]`. Worker phải áp per-field policy giống API đồng bộ.

### Bulk update

Một bulk salary update phải kiểm actor/action/tenant/employee/approval/version **cho từng item**. Với all-or-nothing, thiếu quyền một employee phải rollback cả lô. Với partial, chỉ item được phép có thể APPLIED, response không tiết lộ tài nguyên ngoài scope. Không dùng một PDP PERMIT của item đầu cho mọi items.

## 29. Policy cache, revocation và fail-closed

Cache quá rộng:

~~~text
canRead[u18] = true
canRead[hr_analyst] = true
~~~

không chứa tenant, resource, column, action hoặc purpose.

Một cache key/snapshot có thể cần:

~~~text
actor/service identity
tenantId + employeeId
column + action (read/write/export)
policy version + role/membership/ACL revision
purpose/approval/case assignment khi cần
classification + relevant session context + expiry
~~~

**Cache key đủ không thay invalidation.** Nếu u18 mất HR assignment mà cache salary PERMIT còn sống, response mới có thể lộ dữ liệu. Quyền nhạy cảm cần recheck sát query/commit và SLA revoke rõ.

Khi PDP/PIP unavailable:

- Không fallback `SELECT *` để “giữ ứng dụng hoạt động”.
- Không trả full entity rồi nhờ UI ẩn field.
- Trả error/403/503 hoặc partial-error theo contract, nhưng không phát field cấm.
- Không dùng cached ALLOW đã stale ngoài consistency policy.
- Audit ERROR/NOT_APPLIED và metrics, không log sensitive values.

**Deny by default áp cho cả column**: một field mới chưa có rule phải bị từ chối, không tự cấp cho mọi role.

## 30. Audit theo field: decision khác enforcement outcome

Một sự kiện đọc field:

~~~json
{
  "eventType": "authorization.column_read",
  "requestId": "req-employee-42",
  "actorId": "u18",
  "tenantId": "t1",
  "resourceType": "employee",
  "resourceId": "e42",
  "action": "employee.salary.read",
  "column": "salary_minor",
  "decision": "PERMIT",
  "policyVersion": "employee-column-v4",
  "enforcementResult": "RETURNED"
}
~~~

Một yêu cầu ghi được PDP cho phép nhưng không commit:

~~~json
{
  "eventType": "authorization.column_update",
  "actorId": "u19",
  "tenantId": "t1",
  "resourceId": "e42",
  "action": "employee.salary.update",
  "column": "salary_minor",
  "decision": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "expectedVersion": 8
}
~~~

**PERMIT là quyết định chính sách; APPLIED/RETURNED là hiệu ứng thực.** Repository có thể trả 0 rows vì version/state/ACL đã đổi; không được báo thành công dựa chỉ vào PDP.

Audit nên ghi request ID, actor/service identity, tenant/resource, cột/action, policy/version, reason code phù hợp, approval ID/provenance và outcome, nhưng **không ghi old/new salary, personal email, investigation note hoặc raw secrets**. Dùng data minimization, retention, quyền xem audit và correlation ID.

Đối với bulk/export, audit số lượng rows/fields theo phạm vi được phép, không tự động in danh sách đầy đủ các field values. Nếu audit data có thể tiết lộ sự tồn tại của e44@t2, quyền xem log cũng phải tenant/object-scoped.

## 31. Kịch bản tấn công và phòng vệ

### A. SELECT * rồi serialize đầy đủ

~~~ts
const employee = await repo.findById("e42");
res.json(employee);
~~~

User có permission `employee.directory.read` nhưng nhận thêm salary/personal notes. **Phòng vệ:** Projection allowlist ở repository và field-aware serializer; negative test response JSON/bytes/logs.

### B. Role HR nhưng cross-tenant

~~~http
GET /tenants/t2/employees/e44?fields=salaryMinor
Cookie: session=u18@t1
~~~

Role HR thuộc t1 không có giá trị mặc định ở t2. **Phòng vệ:** Tenant context từ authentication/membership, object tenant từ DB, PEP/PDP kiểm role/resource và query guard.

### C. Mass assignment salary và tenant

~~~json
{"department":"Engineering","salaryMinor":1,"tenantId":"t2"}
~~~

Endpoint `department.update` có thể bị nâng quyền nếu ORM nhận cả body. **Phòng vệ:** Strict DTO, explicit mapping, business action riêng và conditional UPDATE cột hẹp.

### D. Employee có quyền đọc object nhưng không có salary

Một user xem e42 và thêm query parameter `includeSalary=true`. Nếu server chỉ kiểm `employee.read`, salary bị lộ. **Phòng vệ:** Permission `employee.salary.read` độc lập, field catalog/response projection.

### E. Salary inference qua lọc và sắp xếp

~~~http
GET /employees?salaryMin=84000000&salaryMax=86000000
~~~

Response chỉ có employee IDs nhưng vẫn tiết lộ ai nằm trong salary band. **Phòng vệ:** Kiểm quyền sử dụng cột trong predicate/filter/sort/aggregate, không chỉ quyền đọc raw value.

### F. Column GRANT nhưng table-level SELECT kế thừa

`directory_reader` thiếu direct salary grant nhưng kế thừa `employee_profiles SELECT` qua role cha. **Phòng vệ:** Kiểm effective privileges trên runtime role, revoke grants rộng/role inheritance và regression tests.

### G. View vô tình bypass row policy

Một view do database owner tạo trả salary hoặc row vượt scope vì caller/RLS semantics không như giả định. **Phòng vệ:** Review view owner, RLS behavior, `security_invoker`/`security_barrier` khi thích hợp, query logic và test role runtime thực.

### H. GraphQL nested field bỏ PDP

Parent resolver `employee(id)` có object permission, nhưng `Employee.salaryMinor` resolver trả thẳng ORM property. **Phòng vệ:** PDP per field hoặc policy-aware projection, tests aliases/fragments/nested relations.

### I. Cache HR reused cho teammate

Cache key chỉ `employee:e42` chứa full profile từ u18; u17 đọc lại cache và thấy salary. **Phòng vệ:** Cache theo projection/actor/tenant/policy revision hoặc cache chỉ các dữ liệu non-sensitive phù hợp, invalidation.

### J. Export worker dùng DB role toàn quyền

Worker nhận body `fields=["salaryMinor"]` và xuất mọi người t1 vì tin request đã qua gateway. **Phòng vệ:** Job provenance, action export riêng, authorization từng field/row, runtime DB role hạn chế và kiểm lúc execution.

### K. Secrets trong error/log

API trả dữ liệu đã lọc, nhưng exception handler log full ORM object hoặc serializes query parameters chứa salary/private email. **Phòng vệ:** Safe logging, redaction ở source, tránh đọc data không cần, kiểm tracing/observability.

### L. Approval bị sử dụng lặp

Hai requests cùng approval ID update salary e42 hai lần hoặc dùng approval e42 cho e43. **Phòng vệ:** Approval ràng tenant/employee/amount, one-time consumption trong transaction, expectedVersion, idempotency.

## 32. Ma trận kiểm thử Column-level security

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| u17 đọc display name e42 đúng team | Trả field được phép |
| u17 đọc salary e42 qua REST | DENY/omit, không leak |
| u17 đọc personal email e42 | DENY/omit theo policy |
| u18 HR đọc salary e42 có assignment hợp lệ | Có thể PERMIT |
| u18 HR đọc salary e43 không có assignment | DENY |
| u18 có salary.read nhưng gọi salary.update | DENY |
| u19 có approved salary.update e42 | Có thể update đúng cột |
| u19 sửa salary không có approval | 0 rows/DENY |
| u19 thay salary khác approved amount | DENY |
| u19 dùng approval e42 cho e43 | DENY |
| u19 dùng approval đã consumed/expired | DENY |
| u17 đọc e44 thuộc t2 | Không trả object/field |
| u17 đoán e44 UUID | Không bypass BOLA |
| u17 gọi `?fields=salaryMinor` | Không trả salary |
| u17 gọi `?includeSensitive=true` | Không tăng permission |
| u17 PATCH department kèm salaryMinor | Reject/không sửa salary |
| u17 PATCH role/tenantId qua profile endpoint | Reject/không sửa |
| u17 gửi JSON key lạ trong write DTO | Reject strict schema |
| `SELECT *` bằng directory_reader | DB chặn cột ngoài grant |
| directory_reader SELECT salaryMinor | Permission denied nếu không có inherited grant |
| hr_salary_reader query department khi thiếu privilege | DB chặn cột chưa cấp |
| Payroll DB role thử DELETE/TRUNCATE | Không có quyền |
| DB role có table-level SELECT inherited | Config/privilege test phát hiện |
| RLS tenant context chưa set | Fail closed |
| RLS tenant=t1 cố đọc e44@t2 | Không trả row |
| RLS policy OR làm mở quyền | Regression test phát hiện |
| Query Salary WHERE không có SELECT privilege | Database chặn |
| App DB role rộng nhưng public API salary filter | PEP chặn inference |
| Sort salary của rows actor không được đọc lương | DENY/không leak thứ tự |
| Count/AVG nhóm chỉ một employee | Theo aggregate privacy policy |
| Differential queries có nguy cơ suy luận | Quota/cohort/threshold controls |
| GraphQL aliases truy vấn salaryMinor | Resolver bảo vệ |
| GraphQL fragments/nested relations | Không bypass field authz |
| JSONB raw metadata với restricted keys | Không trả keys cấm |
| Derived `highIncomeFlag` | Có permission output riêng |
| Cache HR entity trả cho teammate | Không cross-actor data leak |
| Search autocomplete trên salary/private fields | Không lộ |
| Event stream employee salary changed | Không phát raw salary trái quyền |
| CSV export thiếu permission payroll.export | DENY |
| Export worker nhận fields client tự khai | Không coi là grant |
| Worker role có quyền DB rộng | Architectural test phát hiện |
| API response omit salary nhưng logs chứa raw salary | Log test phát hiện |
| Salary UPDATE expectedVersion stale | CONFLICT/0 rows |
| Approval bị reuse hai transactions đồng thời | Không consume hai lần |
| Role/approval revoke sau PDP PERMIT | Không ghi ngoài consistency policy |
| DB affectedRows=0 nhưng PDP PERMIT | Audit NOT_APPLIED |
| PDP/PIP timeout | Fail closed |
| Policy chưa có rule cho column mới | DENY mặc định |
| Audit user không đủ quyền xem salary log | Không lộ sensitive values |

### Unit test minh họa

~~~ts
const actor: Actor = {
  id: "u17",
  tenantId: "t1",
  active: true,
  roles: ["employee"]
};

const employee: EmployeeResource = {
  id: "e42",
  tenantId: "t1",
  department: "Engineering",
  ownerUserId: "u42",
  classification: "internal"
};

const ctx: VerifiedAccessContext = {
  isTenantMember: true,
  canViewEmployeeObject: true,
  hasApprovedHrAssignment: false,
  hasApprovedPayrollPurpose: false,
  hasActiveInvestigationCase: false,
  strongSessionAssurance: true,
  policyVersion: POLICY_VERSION
};

expect(decideReadColumn(
  actor, employee, "displayName", ctx
).effect).toBe("PERMIT");

expect(decideReadColumn(
  actor, employee, "salaryMinor", ctx
).effect).toBe("DENY");

expect(decideReadColumn(
  actor, { ...employee, tenantId: "t2" },
  "workEmail", ctx
).effect).toBe("DENY");

expect(decideReadColumn(
  { ...actor, roles: ["hr_analyst"] },
  employee, "salaryMinor",
  { ...ctx, hasApprovedHrAssignment: true,
    hasApprovedPayrollPurpose: true }
).effect).toBe("PERMIT");

expect(decideReadColumn(
  actor, employee, "investigationNote", ctx
).effect).toBe("DENY");
~~~

Đây là **pseudocode test theo policy**; test production phải chạy dưới DB roles thực, kiểm REST/GraphQL/export/worker, response bytes, logs/cache, concurrency/approval và role/tenant membership. **Chỉ mock PDP DENY không chứng minh mọi đường đọc/ghi đã được bảo vệ.**

## 33. Bài tập thực hành

Áp dụng dữ liệu ở mục 3:

~~~text
Employee e42: tenant t1, department Engineering,
              salary=85m, owner=u42.
Employee e43: tenant t1, department Finance,
              salary=90m, owner=u43.
Employee e44: tenant t2, salary=95m.

u17: member Engineering t1, directory reader.
u18: HR analyst t1, được duyệt salary.read e42,
     không có assignment e43.
u19: payroll approver t1, có approval thay salary e42
     thành 87m, approval chưa consumed.
u20: investigator case42, chỉ được xem
     investigationNote trong case42.
~~~

**Câu hỏi:**

1. `u17` đọc `displayName` của e42 có được không?
2. `u17` đọc `salaryMinor` của e42 có được không?
3. Vì sao được đọc một row chưa có quyền trên mọi column?
4. `u18` có `salary.read` của e42, có được sửa salary e42 không?
5. `u18` có được đọc salary e43 cùng tenant khi thiếu assignment không?
6. `u18` có được dùng URL `/tenants/t2/employees/e44` để đọc salary không?
7. Database role `directory_reader` có column `SELECT(display_name)`, có thể đọc salary nhờ đó không?
8. Nếu role này còn table-level SELECT từ role cha, điều gì thay đổi?
9. `REVOKE SELECT(salary_minor)` có chắc là explicit deny khi còn inherited grants không?
10. Nếu DB role `app_runtime` được đọc salary phục vụ HR, tại sao API còn cần PDP?
11. Một view chỉ chứa danh bạ có chắc RLS của user cuối áp đúng không?
12. `RLS tenant=t1` có chứng minh u18 được đọc salary mọi nhân viên t1 không?
13. Vì sao `SELECT *` và full-entity logs nguy hiểm dù response đã lọc?
14. `u17` gửi `?fields=salaryMinor` nên được xử lý ra sao?
15. Có được nối raw `fields` từ request vào SQL SELECT clause không?
16. User không có salary.read có được dùng `sortBy=salaryMinor` không?
17. Vì sao `AVG(salaryMinor)` trên nhóm một người làm lộ salary?
18. Một JSONB column chứa `salaryAdjustmentReason` có cần kiểm quyền từng key không?
19. `salaryBand`/`highIncomeFlag` có thể mặc định public vì không trả raw salary không?
20. API trả `salaryMinor:null` có thể làm client hiểu nhầm điều gì?
21. Mask bốn số cuối của bank account có thay full authorization không?
22. Encryption at rest có tự ngăn một authorized DB role xem plaintext ở app không?
23. `u19` PATCH department kèm `salaryMinor=1` có thể được ORM nhận không?
24. Approval thay salary e42 thành 87m có dùng cho e43 không?
25. Nếu approval e42 đã consumed, `u19` được dùng lại không?
26. Nếu version e42 đổi sau PDP PERMIT, SQL guarded update nên làm gì?
27. DB UPDATE trả 0 rows mà PDP PERMIT, audit nên ghi gì?
28. Export worker dùng service role rộng và tin `fields` từ client có nguy cơ gì?
29. Nếu u18 bị revoke HR assignment nhưng cached ALLOW vẫn còn, cần xử lý thế nào?
30. Tại sao phải kiểm cả GraphQL, search, aggregate, cache và audit logs?
31. Nếu một column mới được thêm mà chưa có policy, mặc định thế nào?
32. Vì sao negative integration tests phải chạy bằng runtime database roles thật?

### Đáp án gợi ý

1. **Có thể PERMIT** khi đúng object/team/tenant policy.
2. **Không**, `employee.salary.read` là quyền riêng.
3. Row scope chỉ chọn tài nguyên; column scope chọn thuộc tính được đọc/ghi.
4. **Không**, salary.read khác salary.update.
5. **Không**, HR assignment phải gắn đúng employee/tenant/purpose.
6. **Không**, u18 chỉ được cấp quyền t1.
7. Không, phải có quyền salary column riêng và row policy phù hợp.
8. Table-level SELECT có thể mở quyền đọc salary, cần kiểm effective grants.
9. Không; grants kế thừa/role membership còn có thể cấp lại quyền.
10. Database thấy app_runtime, không tự phân biệt user HTTP u17/u18.
11. Không; phải review view owner/invoker và RLS semantics thực tế.
12. Không; RLS tenant-only thiếu object/column business policy.
13. Full entity đã vào memory/log/cache trước khi response bị lọc.
14. Reject hoặc omit theo field contract, tuyệt đối không trả salary.
15. Không, identifiers phải được server allowlist/map cố định.
16. Không nếu salary sort làm lộ rank của rows không được phép.
17. Trung bình của nhóm một người chính là lương người đó.
18. Có; quyền trên JSONB column không tự khác nhau theo key.
19. Không; derived outputs vẫn có sensitivity/inference risk.
20. `null` có thể là không có dữ liệu hoặc không có quyền; cần contract rõ.
21. Không; masking là một mức dữ liệu được policy cho phép, không thay authorization.
22. Không; khi app/DB giải mã, quyền business vẫn cần enforce.
23. Không; strict DTO và update column allowlist phải chặn.
24. Không; approval phải ràng employee, tenant, amount và action.
25. Không; approval one-time phải được consume nguyên tử.
26. Không ghi stale, trả CONFLICT/NOT_APPLIED và re-evaluate nếu cần.
27. Decision PERMIT, enforcement CONFLICT hoặc NOT_APPLIED, affectedRows 0.
28. Confused deputy, lộ salary hàng loạt và vượt tenant/column scope.
29. Invalidate/revision-aware recheck theo revoke SLA, không dùng cached final ALLOW vô hạn.
30. Chúng là các đường khác có thể làm lộ cùng column hoặc derived data.
31. **DENY by default** cho đến khi có permission/policy rõ.
32. Mock PDP hoặc chạy superuser không kiểm được privilege/RLS thực tế.

## 34. Checklist triển khai Column-level security

- [ ] Đã lập danh mục cột nhạy cảm và classification/purpose phù hợp.
- [ ] Phân biệt function, tenant, row/object và column permissions.
- [ ] Quyền `read`, `insert`, `update`, `delete` và `export` được xác định riêng.
- [ ] Permission catalog dùng business actions rõ thay wildcard `employee.*`.
- [ ] Actor/tenant/resource/context lấy từ authentication và PIP/DB có thẩm quyền.
- [ ] PEP/PDP kiểm object, column và context trước truy vấn/side effect.
- [ ] Có deny-by-default cho field mới, unknown action và PDP/PIP failure.
- [ ] Query SELECT explicit fields, không `SELECT *` ở đường nhạy cảm.
- [ ] Response DTO/serializer chỉ trả fields được phép.
- [ ] ORM `select`, eager loading/nested relations và GraphQL resolvers tuân field policy.
- [ ] Strict input DTO và allowlisted UPDATE/INSERT fields chặn mass assignment.
- [ ] Client không thể sửa `tenantId`, `ownerId`, `role` qua endpoint generic.
- [ ] Salary/payroll update có business action/approval/SoD riêng.
- [ ] Approval có scope actor/tenant/resource/amount/time và consumption đúng transaction.
- [ ] Guarded SQL có tenant/object/state/version/permission predicates và `RETURNING`.
- [ ] Kiểm affected rows, không báo APPLIED khi UPDATE không commit.
- [ ] Transaction/revision/locking giải quyết TOCTOU theo mức rủi ro.
- [ ] Database roles tách theo chức năng, không dùng superuser runtime.
- [ ] Column `GRANT SELECT/INSERT/UPDATE` được cấp đúng cột và review inherited privileges.
- [ ] Table-level grants, PUBLIC, role membership và default privileges đã kiểm.
- [ ] Views/functions có owner/invoker/RLS semantics đã kiểm, không bypass.
- [ ] RLS bảo vệ tenant/row bổ sung CLS, không tự thay object-level policy.
- [ ] DB context tenant truyền từ server trong đúng transaction/connection.
- [ ] DB SELECT/UPDATE permissions được test bằng runtime role thực.
- [ ] SQL parameterized; dynamic column identifiers phải lấy từ server allowlist.
- [ ] `WHERE`, `ORDER BY`, `GROUP BY`, filters/count/aggregates có field policy.
- [ ] Reporting/aggregation kiểm cohort, threshold/inference/rate limits theo risk.
- [ ] JSONB keys và computed/derived fields có policy nhạy cảm riêng.
- [ ] Masking/redaction được policy cho phép, không xem như quyền đọc raw.
- [ ] Encryption, tokenization và secret manager không bị coi là thay thế CLS.
- [ ] Search index, Redis cache và background event payload không lộ field cấm.
- [ ] CSV/Excel/PDF exports dùng row/field scope và permission riêng.
- [ ] Worker/queue/job kiểm requester/provenance/expiry và field list khi execute.
- [ ] Warehouse/BI/replicas/backups được kiểm quyền row/column độc lập.
- [ ] Audit quyết định và enforcement outcome, không log raw salary/secrets.
- [ ] Revoke và policy changes invalidate permission cache theo SLA.
- [ ] Unit tests có PERMIT/DENY per field, tenant, role, purpose, classification.
- [ ] Integration tests kiểm REST/GraphQL/worker/export/cache/DB role/audit.
- [ ] Negative tests thử mass assignment, `SELECT *`, GraphQL alias, salary sort và report inference.
- [ ] Không dùng “đã ẩn cột trên frontend” làm bằng chứng an toàn.

**Điểm ghi nhớ:** **Column-level security là phân quyền theo từng cột/field, không chỉ theo một bảng hay một bản ghi.** Một actor phải có **đúng quyền trên object, tenant, action và cột**, được thực thi ở server và data layer. **Database column GRANT, RLS, API projection, guarded writes và field-aware serialization** bổ sung cho nhau; không lớp nào đơn lẻ thay được business authorization. Cần bảo vệ cả dữ liệu dẫn xuất, search/export/cache/log, đồng thời phân biệt **PERMIT của chính sách** với **kết quả đọc/ghi thực tế**.





