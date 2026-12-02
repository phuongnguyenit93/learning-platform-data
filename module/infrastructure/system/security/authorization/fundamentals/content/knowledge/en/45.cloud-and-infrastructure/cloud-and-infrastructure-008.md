# Database cloud policy: chính sách phân quyền cơ sở dữ liệu trên cloud

Một ứng dụng SaaS có thể kiểm tra RBAC/ABAC đúng ở REST API nhưng vẫn để lộ dữ liệu nếu tài khoản chạy ứng dụng được quyền truy vấn mọi bảng trong database, một worker truy cập nhầm tenant, hoặc một tài khoản quản trị cloud có thể tạo snapshot rồi xuất dữ liệu ra bên ngoài. **Database cloud policy** là tập quy tắc và cơ chế kiểm soát **ai được quản trị dịch vụ database, ai được kết nối, được thực hiện thao tác SQL nào và được truy cập những bản ghi thuộc phạm vi nào**.

Bài học thuộc chương **Cloud và infrastructure** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung nối mô hình **subject – action – resource – context** với các lớp IAM, database role, quyền đối tượng/tenant, điều kiện ABAC, chính sách vận hành, kiểm toán và kiểm thử truy cập trái phép. Mục tiêu không phải chỉ cấu hình một rule cloud mà là tạo một **chuỗi thực thi quyền hoàn chỉnh, có thể giải thích và kiểm chứng**.

Ví dụ xuyên suốt: dịch vụ quản lý tài liệu chạy trên một nền tảng cloud, dùng PostgreSQL được quản lý. Tenant A và B dùng chung database nhưng dữ liệu có `tenant_id`. API chạy dưới một workload identity, kết nối database bằng một database principal hạn chế quyền. Người dùng `editor` của tenant A chỉ được sửa tài liệu mà mình sở hữu và chưa bị khóa; không được sửa tài liệu tenant B dù biết chính xác ID.

## 1. Các lớp chính sách cần phân biệt

Nói “đã có cloud IAM nên database an toàn” là một nhầm lẫn. Một kiến trúc thường có nhiều lớp kiểm soát:

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Cloud control plane** | Ai được tạo, xóa, đổi cấu hình, sao lưu, export database? | Workload A không được tạo snapshot hay sửa firewall |
| **Network boundary** | Kết nối nào có thể đến database? | Private network, firewall, security group, mTLS/TLS |
| **Database authentication** | Kết nối nào được nhận là database principal? | Tài khoản/role database hoặc liên kết với identity cloud |
| **Database authorization** | Database principal được dùng lệnh nào trên schema/table/view/function? | `GRANT SELECT`, `UPDATE(title)`, không `DROP TABLE` |
| **Row-/column-level control** | Trên bản ghi/cột nào được phép đọc hoặc sửa? | PostgreSQL RLS theo tenant; chỉ cho sửa cột `title` |
| **Application authorization** | Người dùng nghiệp vụ được hành động nào trên đối tượng thật? | `editor` và owner được `document:update` khi chưa khóa |
| **Audit và giám sát** | Ai đã cấp quyền, đọc/sửa dữ liệu, đổi policy hoặc tạo backup? | Cloud audit + database audit + application decision log |

**Authentication khác authorization:** đăng nhập database thành công chỉ chứng minh danh tính kết nối đã được chấp nhận; không đồng nghĩa kết nối được phép `SELECT` mọi bảng. Một JWT của người dùng hợp lệ cũng không chứng minh user đó được xem document cụ thể.

**Network policy không thay thế data policy:** chỉ cho phép kết nối từ mạng nội bộ giảm bề mặt truy cập, nhưng nếu workload nội bộ bị chiếm quyền, database vẫn cần giới hạn thao tác và phạm vi dữ liệu.

## 2. Tài sản, chủ thể, hành động và ngữ cảnh trong cloud database

Sử dụng cùng cấu trúc `subject – action – resource – context` ở nhiều lớp, nhưng cần tránh nhầm danh tính giữa chúng.

| Thành phần | Cloud control plane | Database/data plane | Application |
| --- | --- | --- | --- |
| Subject | Cloud identity của admin/pipeline/workload | Database role/principal của connection | User, service actor, tenant membership |
| Action | Create instance, change config, snapshot, export | Connect, SELECT, INSERT, UPDATE, DELETE, EXECUTE | `document:read`, `document:update`, `report:export` |
| Resource | DB instance/cluster, snapshot, key, backup | Database, schema, table, row, column, function | Tài liệu, báo cáo, dự án, quan hệ chia sẻ |
| Context | Environment, project/account, tags, workload trust | Session role, transaction, tenant scope, row state | Owner, membership, classification, MFA, time |
| Policy source | Cloud IAM/resource policy | GRANT/REVOKE, RLS, view, role | PDP, RBAC/ABAC, object grants |

Một workload identity của `document-service` có thể được cấp quyền kết nối DB nhưng **không** có quyền tạo snapshot, đổi security settings hay đọc secrets của service khác. Khi đã kết nối, database role `app_runtime` chỉ có những quyền trên schema/bảng cần thiết. Sau đó ứng dụng còn phải kiểm tra subject cuối, action và resource thật để bảo vệ dữ liệu khách hàng.

Các lớp này tạo **defense in depth**: một lỗi ở một lớp không nên biến thành quyền rộng vô hạn ở tất cả lớp còn lại. Tuy nhiên, không được dùng lớp bổ sung làm lý do bỏ qua authorization ở service.

## 3. Sơ đồ luồng dữ liệu và các trust boundary

```mermaid
flowchart TD
    U[Người dùng / Client] -->|Session hoặc access token| API[API PEP]
    API --> AUTH[Authentication + tenant membership]
    AUTH --> PDP[PDP: RBAC / ABAC / object policy]
    API -->|Workload identity| IAM[Cloud IAM / credential broker]
    IAM -->|DB authentication| POOL[DB connection pool]
    API -->|Trusted subject + tenant context| POOL
    POOL -->|Parameterized SQL / transaction| DB[(Managed cloud database)]
    DB --> RLS[DB grants + RLS + constraints]
    RLS --> DATA[(Rows / Columns)]
    ADMIN[Cloud admins / IaC pipeline] -->|Control-plane policies| CP[DB instance, snapshots, networking]
    CP --> DB
    API --> AUDIT[Application authorization audit]
    DB --> DBAUDIT[Database activity audit]
    CP --> CAUDIT[Cloud management audit]
```

Các ranh giới cần được kiểm chứng:

1. **Client → API:** `tenantId`, `ownerId`, `roles` trong body/query/header không phải nguồn quyền; phải xác minh danh tính và membership tại server.
2. **API → cloud identity:** workload cần dùng identity được cấp cho service, không dùng credential toàn quyền của nhà phát triển hoặc root/admin.
3. **Application → DB pool:** database connection dùng database role riêng có quyền tối thiểu; context tenant/user phải được thiết lập tin cậy và cách ly giữa các request.
4. **DB role → table/row:** role có `SELECT` trên bảng chưa chắc được xem mọi row nếu RLS được cấu hình; ngược lại RLS có thể bị bỏ qua nếu role có đặc quyền cao.
5. **Cloud management → snapshot/export:** tài khoản có thể sao lưu hoặc export dữ liệu qua control plane phải được kiểm soát độc lập với `GRANT` trong database.
6. **Database → backup, replica, analytics:** mỗi bản sao, read replica, export và pipeline ETL tạo thêm đường truy cập dữ liệu phải được cấp quyền, mã hóa và audit riêng.

## 4. Cloud IAM: quản trị dịch vụ khác với truy cập dữ liệu

**IAM cho control plane** thường giới hạn các API quản trị tài nguyên: tạo/xóa instance, sửa networking, thay cấu hình, quản lý backup/snapshot, restore, export, đọc cấu hình hoặc thay khóa mã hóa. Các thao tác này có thể tác động trực tiếp đến bảo mật dữ liệu.

Ví dụ ma trận phân quyền minh họa, không phải policy có cú pháp dùng chung cho mọi cloud:

| Principal | Connect/use database | Configure instance | Create/export snapshot | Change network | Manage IAM |
| --- | --- | --- | --- | --- | --- |
| `document-service` | Chỉ DB ứng dụng cần thiết | Deny | Deny | Deny | Deny |
| `report-worker` | Chỉ dữ liệu báo cáo được cấp | Deny | Deny | Deny | Deny |
| `migration-pipeline` | Theo cửa sổ migration có phê duyệt | Theo nhu cầu rất hẹp | Deny mặc định | Deny | Deny |
| `db-operator` | Theo nhiệm vụ và quy trình | Được duyệt trong phạm vi | Quyền đặc biệt, audit | Theo phân quyền | Không tự tăng đặc quyền |
| `security-auditor` | Quyền đọc log/metadata phù hợp | Deny | Deny | Deny | Deny |

Các nguyên tắc:

- **Least privilege:** chỉ cấp action, resource, environment và thời gian cần thiết.
- **Separation of duties:** người deploy code không mặc nhiên được quản trị IAM, KMS hoặc xuất toàn bộ snapshot.
- **Identity của workload:** ưu tiên danh tính gắn với workload và credential ngắn hạn/cơ chế federation được hỗ trợ, giảm phụ thuộc secret tĩnh.
- **Kiểm soát thực thể nhạy cảm:** backup, snapshot, restore, export, tài khoản quản trị, khóa mã hóa và network changes cần phê duyệt/giám sát.
- **Chặn leo thang quyền gián tiếp:** quyền gán role cho workload, sửa policy hoặc đọc secret có thể dẫn tới quyền dữ liệu dù principal không được `SELECT` trực tiếp.
- **Phạm vi môi trường:** principal staging không được tự dùng quyền production; quyền CI/CD tách quyền chạy ứng dụng.

Cloud IAM **không tự động chuyển một role `editor` nghiệp vụ của user thành database role có đúng quyền trên tài liệu**. Phần lớn ứng dụng dùng một hoặc vài principal của service để kết nối database rồi kiểm soát user tại application/PDP và/hoặc RLS.

## 5. Database authentication và quyền kết nối

Có nhiều cách xác thực vào database được quản lý: password/secret, certificate, cơ chế login liên kết danh tính cloud hoặc token kết nối ngắn hạn. Tên và chi tiết hỗ trợ tùy nhà cung cấp, loại engine và cấu hình cụ thể.

Bất kể chọn cách nào, cần kiểm tra:

- Database chỉ nhận principal đúng môi trường, instance, DB name và mục đích sử dụng.
- Ứng dụng không giữ credential admin hoặc tài khoản sở hữu tất cả schema.
- Credential và token có giới hạn thời hạn, được xoay vòng/thu hồi; pool xử lý refresh mà không gây lỗi diện rộng.
- Kết nối dùng kênh mã hóa phù hợp, kiểm tra danh tính server/certificate theo cấu hình bảo mật đã chọn.
- Kết nối bị từ chối không tự chuyển sang user quyền cao hoặc chuỗi kết nối khác.
- Số kết nối, thời gian chờ và quota có giới hạn để giảm cạn pool khi DB lỗi.

**Kết nối thành công không chứng minh row-level authorization**: service có thể được `CONNECT` vào database nhưng không được quyền đọc bảng nhạy cảm, hoặc chỉ được đọc row theo tenant đã xác minh.

## 6. Thiết kế role và GRANT trong database

Ở PostgreSQL, có thể dùng database role phục vụ từng nhu cầu:

| Role (minh họa) | Mục đích | Quyền nên có |
| --- | --- | --- |
| `app_runtime` | API đọc/cập nhật tài liệu | Chỉ bảng/cột và operation cần thiết |
| `report_readonly` | Worker/report | Đọc view/dataset đã lọc theo chính sách |
| `migration_owner` | Migration schema/RLS có kiểm soát | DDL theo quy trình, không dùng trong runtime |
| `audit_writer` | Ghi sự kiện audit | Chỉ append bảng/outbox phù hợp |
| `ops_break_glass` | Xử lý sự cố đặc biệt | Quyền tạm thời, approval, logging và thu hồi |

Một câu lệnh `GRANT SELECT ON app.documents TO app_runtime` có thể cần cho việc đọc, nhưng chỉ có GRANT table **chưa đủ** hạn chế row. Hãy phối hợp column privileges, view/procedure được review, RLS và logic nghiệp vụ.

Ví dụ role runtime chỉ cần xem các cột cơ bản và sửa tiêu đề:

```sql
-- Giả định role app_runtime đã được tạo bởi provisioning và không
-- có SUPERUSER, BYPASSRLS, CREATE ROLE hoặc quyền chủ sở hữu bảng.
GRANT USAGE ON SCHEMA app TO app_runtime;

GRANT SELECT (id, tenant_id, owner_id, title, locked)
  ON app.documents TO app_runtime;

GRANT UPDATE (title)
  ON app.documents TO app_runtime;

-- Không cấp UPDATE(tenant_id), UPDATE(owner_id),
-- UPDATE(locked), DELETE hay TRUNCATE chỉ vì API có quyền đổi tiêu đề.
```

Với dịch vụ có nhiều chức năng, không nhất thiết một role có thể bao phủ toàn bộ. Có thể chia role runtime theo loại workload, resource và rủi ro. Tuy vậy, tăng quá nhiều role cần quản lý vòng đời và mapping đúng; số lượng role nhiều không tự bảo đảm chính sách đúng.

**Lưu ý:** các quyền `TRUNCATE`, DDL, gọi function có `SECURITY DEFINER`, export file/snapshot hoặc quyền đọc qua view khác có thể vượt các kiểm tra dự kiến. Cần audit toàn bộ đường truy cập, không chỉ `SELECT` và `UPDATE`.

## 7. Row-Level Security (RLS) trong PostgreSQL

RLS giúp database áp dụng điều kiện xem/sửa theo **từng hàng**. Ví dụ đơn giản trên bảng tài liệu có các cột `id`, `tenant_id`, `owner_id`, `title` và `locked`:

```sql
-- Giả định schema/bảng và role app_runtime đã tồn tại,
-- bảng do migration_owner sở hữu.
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;

-- Tenant context phải được ứng dụng xác minh trước khi set.
-- Thiếu setting => NULL => không khớp row; setting UUID sai => lỗi.
CREATE POLICY documents_read_tenant
ON app.documents
FOR SELECT TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Đổi title chỉ nếu subject là owner, cùng tenant và chưa khóa.
CREATE POLICY documents_update_owner_unlocked
ON app.documents
FOR UPDATE TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id = NULLIF(current_setting('app.subject_id', true), '')::uuid
  AND locked = false
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id = NULLIF(current_setting('app.subject_id', true), '')::uuid
  AND locked = false
);
```

**Hiểu đúng `USING` và `WITH CHECK`:**

- Với `SELECT`, `USING` giới hạn hàng có thể nhìn thấy.
- Với `UPDATE`, `USING` kiểm tra hàng cũ mà operation được phép tác động; `WITH CHECK` kiểm tra hàng sau cập nhật có còn thỏa ràng buộc hay không.
- Nếu không có chính sách áp dụng, PostgreSQL RLS sử dụng mặc định từ chối đối với role bị RLS chi phối.
- Các policy thường được kết hợp theo ngữ nghĩa permissive/restrictive của PostgreSQL. Thêm một permissive `UPDATE` policy khác có thể tạo nhánh **OR** ngoài dự kiến; cần review cách kết hợp tất cả policy, không chỉ từng policy riêng.
- `GRANT UPDATE(title)` hạn chế cột được sửa; `WITH CHECK` bảo vệ điều kiện trên row. Cả hai cần thiết, và ứng dụng vẫn phải xác định action thật để chặn nghiệp vụ sai.

**Giới hạn đặc biệt quan trọng:**

1. Role có đặc quyền `BYPASSRLS` hoặc superuser có thể vượt RLS. Table owner thường được miễn RLS nếu không dùng `FORCE ROW LEVEL SECURITY`; `FORCE` không biến superuser/BYPASSRLS thành role thông thường.
2. `current_setting('app.tenant_id', true)` chỉ lấy giá trị session/transaction. **Giá trị này không phải bằng chứng độc lập về tenant.** Nếu client có thể thực thi SQL tùy ý dưới cùng DB role, client có thể tìm cách sửa setting và phá ranh giới.
3. Chỉ trusted backend được thiết lập context từ session/membership đã xác minh; ngăn SQL injection, không cho khách hàng kết nối trực tiếp bằng runtime credential và giới hạn execute/function có thể thay đổi ngữ cảnh.
4. RLS không tự bảo vệ mọi tài sản: thao tác quản trị cloud, backup, một số function/view có quyền khác, logging, file export và truy vấn qua service khác đều cần kiểm soát riêng.
5. Ví dụ là **một phần cấu hình minh họa**; production phải xem xét RLS với `INSERT`/`DELETE`, các role khác, view, function, migration và policy phiên bản thực tế.

Không dùng RLS như một lớp “thần kỳ” tự sửa mọi lỗi authorization ở API. Nếu ứng dụng sai nguồn subject hoặc tenant thì RLS dùng đúng cú pháp vẫn có thể áp dụng **sai ngữ cảnh**.

## 8. Connection pooling: tránh rò tenant context giữa các request

Cloud database thường được truy cập qua connection pool để giảm overhead tạo kết nối. Một kết nối vật lý có thể được tái sử dụng cho nhiều user và tenant.

Anti-pattern:

```text
Request tenant A:
  SET app.tenant_id = 'tenant-A';    -- setting tồn tại ở session
  SELECT ...;
  trả connection về pool

Request tenant B:
  quên đặt lại tenant context
  SELECT ...;                       -- vô tình kế thừa tenant-A
```

Cách an toàn hơn là thiết lập context **trong cùng transaction** bằng `SET LOCAL` hoặc `set_config(name, value, true)`, bảo đảm transaction kết thúc sẽ loại bỏ giá trị cục bộ:

```sql
BEGIN;

SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);
SELECT set_config('app.subject_id', :verified_subject_uuid, true);

-- Dùng cùng connection trong transaction và query parameterized.
SELECT id, title
FROM app.documents
WHERE id = :document_id;

COMMIT;
```

Với transaction rollback cũng phải bảo đảm connection được trả về pool đúng cách. Trong ứng dụng thật, kiểm tra driver và pooler có hỗ trợ transaction-local settings theo chế độ pooling đang sử dụng hay không; không giả định session affinity của transaction pooling hoặc statement pooling.

**Không dựa chỉ vào tenant GUC để bảo vệ một hệ thống cho phép người dùng gửi raw SQL.** Ở trust model như vậy, cần cơ chế mạnh hơn như vai trò/credential được tách, policy tại gateway/proxy đáng tin cậy hoặc mô hình database isolation khác. Nếu có SQL injection trong backend, kẻ tấn công có thể phá nhiều giả định về nguồn context dù RLS đang bật.

## 9. Ví dụ TypeScript: cập nhật tài liệu qua transaction và RLS

Ví dụ minh họa Node.js dùng thư viện `pg`. `VerifiedContext` phải được middleware và membership service ở server tạo ra; không nhận trực tiếp subject/tenant từ JSON body. `authorizeDocumentUpdate` là PDP/application authorization đã xác minh đúng role, grant và action trước khi truy vấn cập nhật.

```ts
import type { Pool, PoolClient } from "pg";

type VerifiedContext = Readonly<{
  subjectId: string;        // UUID từ danh tính đã xác thực
  tenantId: string;         // UUID đã đối chiếu membership
  requestId: string;
}>;

type Ports = {
  pool: Pool;
  // Bên trong port phải tải document thật theo tenant tin cậy, kiểm owner,
  // locked, role/grants và policy; không quyết định chỉ từ documentId.
  authorizeDocumentUpdate(input: {
    subjectId: string;
    tenantId: string;
    documentId: string;
    action: "document:update";
    requestId: string;
  }): Promise<"Permit" | "Deny" | "Indeterminate">;
};

class Forbidden extends Error {}
class AuthorizationUnavailable extends Error {}
class NotFoundOrForbidden extends Error {}
class InvalidInput extends Error {}

export async function renameDocument(
  ctx: VerifiedContext,
  documentId: string,
  title: string,
  ports: Ports
): Promise<{ id: string; title: string }> {
  if (!ctx.subjectId || !ctx.tenantId || !documentId) {
    throw new InvalidInput();
  }
  if (!title.trim() || title.length > 200) {
    throw new InvalidInput();
  }

  const decision = await ports.authorizeDocumentUpdate({
    subjectId: ctx.subjectId,
    tenantId: ctx.tenantId,
    documentId,
    action: "document:update",
    requestId: ctx.requestId
  });

  if (decision === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision !== "Permit") throw new Forbidden();

  const client: PoolClient = await ports.pool.connect();
  try {
    await client.query("BEGIN");

    // Chỉ trusted backend mới được gọi với context đã kiểm chứng.
    // true: setting chỉ có hiệu lực trong transaction hiện tại.
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true), " +
      "set_config('app.subject_id', $2, true)",
      [ctx.tenantId, ctx.subjectId]
    );

    const result = await client.query<{ id: string; title: string }>(
      "UPDATE app.documents " +
      "SET title = $1 " +
      "WHERE id = $2 AND tenant_id = $3 AND owner_id = $4 " +
      "AND locked = false " +
      "RETURNING id, title",
      [title, documentId, ctx.tenantId, ctx.subjectId]
    );

    if (result.rowCount !== 1) {
      // Chỉ có 0 hoặc 1 row cho ID khóa chính; 0 có thể do
      // không tồn tại, sai tenant, sai owner, locked hoặc RLS.
      throw new NotFoundOrForbidden();
    }

    await client.query("COMMIT");
    return result.rows[0];
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally {
    client.release();
  }
}
```

Mẫu này có ba ranh giới:

1. **PDP tại application** xác định `Permit` cho action `document:update` theo role, grants và policy; một token hợp lệ không tự đủ.
2. **Điều kiện WHERE** nêu rõ tenant, owner, lock và ID, hạn chế rủi ro khi lớp policy/RLS cấu hình sai.
3. **RLS + column GRANT** giới hạn thứ database role được phép thay đổi, ngay cả khi một route khác vô ý dùng query rộng hơn.

**Những việc còn phải triển khai trong production:**

- Ràng buộc tenant/subject đã xác minh với session và membership, kiểm soát revocation/grant freshness; không cho client sửa `VerifiedContext`.
- Xác định chiến lược nhất quán khi quyền/owner/lock thay đổi giữa `authorizeDocumentUpdate` và `COMMIT`. Điều kiện trong `WHERE` chống thay đổi owner/lock/tenant của row, nhưng **không tự phát hiện role/membership bị thu hồi độc lập**. Có thể cần grant version/epoch, transaction phù hợp hoặc tái kiểm tra theo yêu cầu an ninh.
- Quản lý lỗi `COMMIT`/network mà kết quả ghi chưa biết; sử dụng operation ID/idempotency với thao tác cần retry.
- Ghi application audit và audit nghiệp vụ đúng kết quả commit, có thể dùng transactional outbox với các hành động nhạy cảm. Ví dụ trên chưa có audit bền vững.
- Đảm bảo `app_runtime` không sở hữu bảng và không có `BYPASSRLS`/superuser, không thể chạy migration/DDL hoặc gọi các function tăng đặc quyền ngoài dự kiến.
- Xem xét trường hợp pooler thay đổi kết nối, transaction timeout, context reset, SQL injection và lỗi DB; không chỉ dựa vào ví dụ để kết luận đã an toàn.

## 10. Multi-tenant database: ba mô hình cô lập

Có nhiều cách lưu trữ dữ liệu nhiều tenant trên cloud:

| Mô hình | Ưu điểm | Rủi ro và yêu cầu |
| --- | --- | --- |
| **Shared DB, shared schema, `tenant_id`** | Hiệu quả chi phí, dễ vận hành nhiều tenant | Mọi truy vấn cần tenant-scope; RLS/PEP/test rất quan trọng |
| **Shared DB, schema riêng mỗi tenant** | Phân vùng object theo schema | Phải kiểm soát `search_path`, database roles, migrations, cross-schema access |
| **Database hoặc instance riêng mỗi tenant** | Cô lập mạnh về dữ liệu/cấu hình/failure domain hơn | Chi phí, provisioning, credential và vận hành tăng; control-plane access vẫn phải hạn chế |

Không có mô hình nào miễn trừ application authorization. Dù tenant A/B ở hai database riêng, người dùng A vẫn có thể cố truy cập tài liệu người khác trong A hoặc một dịch vụ chọn nhầm database connection.

Với shared schema, cần **không bỏ tenant filter** trong query list/search/bulk/export; RLS giúp phòng vệ nhưng phải kiểm thử với role runtime thật. Với schema riêng, tenant schema resolution phải đến từ context đáng tin và identifier được allowlist/quote đúng, tránh SQL injection và nhầm `search_path`. Với instance riêng, phải quản lý identity/credential, routing, snapshot và backup theo tenant.

Nếu có yêu cầu residency hoặc separation theo region, bản sao lưu/replica/export cũng phải giữ đúng ranh giới đã cam kết; đặt primary database đúng region không tự chứng minh mọi bản sao đều ở đó.

## 11. Policy cho thao tác nhạy cảm vượt SQL thông thường

Quyền kiểm soát cloud database phải bao gồm **đường ngoài SQL**:

| Thao tác | Rủi ro | Cần bảo vệ |
| --- | --- | --- |
| Tạo snapshot/backup | Sao chép dữ liệu của mọi tenant | IAM admin tách biệt, encryption, audit, retention |
| Restore snapshot | Khôi phục vào môi trường hoặc network không phù hợp | Approval, scope, credential, network, kiểm tra data handling |
| Export ra object storage | Lộ nhiều row bỏ qua RLS/API | IAM cả DB và storage, bucket policy, mã hóa, lifecycle |
| Tạo read replica | Bản sao có thể có policy/role khác | IAM provisioning, network, database authorization nhất quán |
| Đổi security setting/firewall | Mở rộng đường truy cập DB | Change control, review và drift detection |
| Thay parameter group/extension | Thay đổi bề mặt quyền thực thi | Approval, test quyền function/extension |
| Chạy migration | DDL có thể xóa/sửa RLS hoặc GRANT | Pipeline role riêng, review SQL migration, rollback |
| Quản lý encryption key | Có thể ảnh hưởng truy cập hoặc giải mã backup | KMS policy tách quyền, audit key usage |
| Đổi secrets/credential | Workload có thể mất kết nối hoặc nhận quyền sai | Rotation an toàn, phân vùng secret, phục hồi |

**Encryption at rest và in transit là cần thiết nhưng không quyết định ai được đọc row.** Đối tượng có quyền xuất snapshot hoặc tạo credential toàn quyền có thể tiếp cận dữ liệu theo con đường không qua application PEP. Vì vậy kiểm soát IAM, secret store, backup/restore và data-plane policy đều phải được threat model cùng nhau.

## 12. Quyền của workload, secret và kết nối an toàn

Một kiến trúc cloud thường có nhiều principal: API, background worker, job xuất báo cáo, migration pipeline, DBA và security auditor. Dùng chung một database credential toàn quyền cho tất cả các thành phần sẽ làm tăng tác động nếu một workload bị chiếm.

Hướng thiết kế:

1. **Identity theo workload:** phân biệt `document-api`, `report-worker` và `migration-job`; không hardcode secret trong mã nguồn hoặc container image.
2. **DB principal/role theo nhiệm vụ:** API runtime không có quyền DDL; report worker không được cập nhật bảng; migration có quyền schema theo quy trình riêng.
3. **Secret manager/credential broker:** cấp credential đúng phạm vi, có rotation và audit; phân quyền đọc secret không rộng hơn cần thiết.
4. **Network hạn chế:** private endpoint hoặc firewall thích hợp, TLS, hạn chế egress; không coi IP nội bộ là chứng cứ quyền SQL.
5. **Kết nối theo môi trường:** staging không dùng secret/DB principal production; không reuse connection string của admin trong ứng dụng.
6. **Giới hạn pool/quota:** giảm khả năng cạn connection hoặc gây gián đoạn giữa tenant/worker.
7. **Thu hồi và incident response:** có khả năng vô hiệu hóa workload credential, đóng session và rà lại quyền đã cấp.

Khi sử dụng cơ chế liên kết cloud IAM để đăng nhập database, cần biết **role nào trong database** được liên kết và các quyền `GRANT/RLS` của role đó. Chỉ thay password bằng token IAM không tự làm database role có quyền ít hơn.

## 13. Policy management, thay đổi schema và drift

Một hệ thống có thể được cấu hình an toàn ban đầu rồi mất bảo vệ sau migration:

- Tạo bảng `documents_archive` nhưng quên bật RLS.
- Thêm permissive policy mới làm phạm vi `SELECT`/`UPDATE` rộng hơn dự kiến.
- Cấp `GRANT SELECT` trên schema/table mới cho role `PUBLIC` hoặc role runtime ngoài chủ đích.
- Đưa credential của migration owner vào deployment secret của app.
- Thêm view/function chạy với quyền cao rồi expose nó qua API.
- Khôi phục snapshot có policy version, role hoặc dữ liệu không phù hợp với môi trường đích.

Quy trình quản lý thay đổi nên có:

```mermaid
flowchart TD
    A[Propose IAM / DB policy or migration] --> B[Review privilege diff and tenant impact]
    B --> C[Validate schema and policy]
    C --> D[Run authorization and negative tests]
    D --> E[Approve change and record revision]
    E --> F[Deploy with separate migration identity]
    F --> G[Verify deployed GRANT / RLS / IAM posture]
    G --> H[Monitor audit and drift]
    H -->|Unexpected change| I[Investigate / remediate / rollback]
```

**Drift detection** so sánh trạng thái thực với cấu hình được phê duyệt: cloud IAM bindings, security groups/firewall, database roles/grants, RLS-enabled tables, policy definitions, privileged functions và secret access. Không xem Git/IaC là bằng chứng duy nhất: trạng thái runtime có thể bị sửa bằng console hoặc emergency operation.

Khi rollback database migration, cần xác định có thể phục hồi **dữ liệu và policy** về trạng thái nhất quán hay không. Không tự bỏ RLS để “khôi phục nhanh” nếu việc đó mở quyền. Với tài nguyên đã có thay đổi dữ liệu, rollback schema có thể phức tạp hơn rollback một file policy.

## 14. Fail closed, sự cố và độ tươi quyết định

Availability phải đi cùng tính đúng đắn quyền:

| Sự cố | Hành vi không an toàn | Hành vi đề xuất |
| --- | --- | --- |
| Membership service timeout | Coi user có role mặc định cao | Không cho thao tác nếu không xác minh được quyền |
| PDP lỗi | Bỏ qua check để giữ HTTP 200 | Fail closed, báo lỗi dependency phù hợp |
| Cloud identity token hết hạn | Dùng credential admin dự phòng | Refresh bằng cơ chế đúng, hoặc từ chối kết nối |
| Pool trả connection còn context tenant A | Query tenant B lấy nhầm row A | Transaction-local context, test isolation |
| Database không có setting tenant | Xem tất cả row | RLS mặc định không match, reject request |
| RLS policy lỗi sau migration | Dùng role `BYPASSRLS` tạm thời | Dừng rollout, rollback/repair có kiểm soát |
| Read replica chậm membership | Dùng grant đã thu hồi để cho update | Bảo đảm freshness hoặc đọc nguồn quyền phù hợp |
| Audit bắt buộc không lưu được | Commit thay role mà không có dấu vết | Transactional outbox/rollback khi bắt buộc |
| Backup/export không đúng scope | Gửi dữ liệu sang storage rộng quyền | Kiểm tra IAM, location, encryption trước thao tác |

Nếu ứng dụng cache role hoặc policy, quy định rõ **max staleness**, `grantsVersion` và `policyRevision`. Một cache vẫn còn dữ liệu không đồng nghĩa quyền còn hiệu lực. Với thao tác nhạy cảm như đổi role, xuất dữ liệu khách hàng hoặc thay cấu hình DB, có thể yêu cầu kiểm tra quyền gần thời điểm commit hơn.

Cần phân biệt `Deny` hợp lệ (403/404 theo chính sách) với `Indeterminate` hoặc lỗi hạ tầng (5xx/503). Cả hai không cho thực thi side effect trái quyền nhưng cần audit và xử lý vận hành khác nhau.

## 15. Audit từ cloud tới row

Không một nguồn log nào bao phủ toàn bộ chuỗi quyền:

| Nguồn audit | Cho biết | Không thể tự kết luận |
| --- | --- | --- |
| Cloud management audit | Ai đổi IAM, firewall, instance, snapshot, export | User nghiệp vụ nào đã được phép xem một row |
| Database activity audit | DB principal gọi statement/table/function nào | Principal cuối/ngữ cảnh user nếu app không truyền tin cậy |
| Application authorization audit | Subject/action/resource/tenant, decision và policy revision | Commit dữ liệu đã thành công nếu chưa có action outcome |
| Business/outbox audit | Thao tác nghiệp vụ nào đã commit | Toàn bộ quyết định bị từ chối ở API |
| Secret/KMS audit | Principal đọc secret hoặc dùng key theo log hỗ trợ | Nội dung row đã được kiểm quyền đúng |

Event ứng dụng minh họa:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-doc-824",
  "subjectId": "user-A-12",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceId": "doc-A-7",
  "decision": "deny",
  "policyRevision": "authz-21",
  "reasonCode": "NOT_OWNER",
  "databaseRole": "app_runtime"
}
```

Audit phải có truy cập theo nguyên tắc tối thiểu, retention và bảo vệ khỏi sửa/xóa trái phép. Tránh log password, token kết nối DB, access token, cookie, khóa mã hóa hoặc bản ghi khách hàng đầy đủ. Nếu có yêu cầu audit bền vững khi thay đổi quyền hoặc dữ liệu nhạy cảm, cần thiết kế transaction/outbox phù hợp.

Metric nên theo dõi tỷ lệ lỗi kết nối, truy vấn RLS trả 0 row, timeout, policy decision, drift, thao tác snapshot/export và credential rotation. Không đặt `userId`, `resourceId`, token hoặc request ID làm metric labels có cardinality quá lớn.

## 16. Threat model: các đường vượt quyền cần nghĩ tới

| Mối đe dọa | Điều kiện có thể dẫn tới lỗi | Kiểm soát quan trọng |
| --- | --- | --- |
| BOLA/IDOR | API tải document theo ID mà không kiểm owner/tenant | Tenant-scoped query, PDP và RLS |
| Cross-tenant read | Pool reuse giữ tenant context cũ | `SET LOCAL` trong transaction, reset/verify |
| Mass assignment | Body được gán vào `ownerId`, `tenantId` | Field allowlist, quyền action riêng, column GRANT |
| Excessive DB privilege | Runtime dùng migration owner | Principal không có DDL/BYPASSRLS |
| RLS bypass | Role superuser/BYPASSRLS, function quyền cao | Role audit, function/view review, runtime không đặc quyền |
| SQL injection | Caller có khả năng thực thi SQL ngoài dự kiến | Parameterized query, hạn chế role, kiểm soát input và quyền DB |
| Backup exfiltration | IAM cho phép snapshot/export quá rộng | IAM resource/operation constraints, audit và review |
| Unauthorized schema change | Migration thêm bảng hoặc policy permissive | IaC/migration review, drift tests |
| Unscoped analytics | Worker xuất dataset bỏ qua object policy | Quyền export riêng, filtered dataset, job revalidation |
| Credential theft | Secret/tokens bị lộ từ log hoặc image | Secret manager, rotation, short-lived credentials |
| Stale grant | Replica/cache chưa thấy role revoked | Revocation SLO, version/epoch, fail closed |
| Function privilege escalation | `SECURITY DEFINER` chạy với quyền owner và search path không an toàn | Review và giới hạn EXECUTE, định nghĩa search_path an toàn |

Ví dụ kiểm tra một số giả thuyết trên môi trường staging được cho phép: token editor A + ID tài liệu B, role không có quyền DDL, pool dùng luân phiên A/B, RLS trên role runtime thực, grant bị thu hồi trong khi token còn hạn, và migration vô tình tạo bảng không có RLS.

Đừng chỉ kiểm tra status HTTP; cần kiểm chứng DB snapshot, file export, audit và trạng thái sau thao tác. Một API trả 403 nhưng database đã sửa tài liệu trước đó vẫn có lỗ hổng phân quyền.

## 17. Ma trận kiểm thử chính sách database cloud

| Ca kiểm thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Runtime role thử `DROP TABLE` | Kết nối như `app_runtime` | Bị từ chối |
| Runtime role thử sửa `tenant_id` | `UPDATE(tenant_id)` | Bị từ chối bởi column privilege |
| Editor A đọc document A được phép | Principal và tenant được xác minh | Chỉ trả field được phép |
| Editor A sửa document A do mình sở hữu, unlocked | RBAC/ABAC hợp lệ | Chỉ đúng row/field được cập nhật |
| Editor A sửa document A không sở hữu | Không có object grant | Bị từ chối; DB không đổi |
| Admin tenant A cố sửa document B | Role hợp lệ trong A, resource thuộc B | Bị chặn/che giấu; DB B không đổi |
| Tài liệu bị khóa | Owner/editor hợp lệ nhưng `locked=true` | Không cập nhật |
| Pool reuse A rồi B | Cùng DB connection vật lý, transaction mới | Không tái sử dụng tenant A |
| Context tenant không được set | Transaction thiếu `app.tenant_id` | Không nhìn thấy row hoặc nhận lỗi an toàn |
| GUC tenant có giá trị UUID sai | Input không hợp lệ | Lỗi, không trả dữ liệu |
| RLS policy mới bị nới rộng | Migration test | Phát hiện thay đổi phạm vi Permit |
| Bảng mới chưa bật RLS | CI schema security check | Build/deploy bị chặn theo guardrail |
| Runtime có `BYPASSRLS` | Inspect effective role attributes | Phát hiện sai cấu hình, không pass |
| Readonly worker thử update | Principal báo cáo | Bị từ chối |
| Quyền editor vừa bị thu hồi | Dùng token/session còn hạn | Bị chặn theo mục tiêu thu hồi |
| PDP/membership timeout | Inject lỗi phụ thuộc | Fail closed, không có side effect |
| Cloud workload thử tạo snapshot | Service principal runtime | IAM từ chối và có log thích hợp |
| Pipeline tạo snapshot đúng quyền | Principal vận hành được cấp | Approval/scope/encryption/audit phù hợp |
| Restore/backup vùng không được phép | Tài nguyên đích khác region/scope | Bị policy/ràng buộc quản trị chặn |
| SQL function quyền cao | Runtime gọi function được cấp nhầm | Kiểm thử phát hiện đường tăng quyền |
| Export tạo file nhiều tenant | Worker có dataset request | Chỉ đúng dữ liệu đã được cấp quyền |
| Audit/outbox bắt buộc lỗi | Transaction thay quyền | Không commit thay đổi nhạy cảm |

### 17.1. Kiểm tra phép thử với database role thật

Một unit test gọi `canEditDocument()` chỉ chứng minh logic ở tầng app. Với RLS và GRANT cần **integration test kết nối database bằng đúng role runtime**. Nếu chạy test bằng superuser hoặc table owner, kết quả không phản ánh quyền ứng dụng thực tế.

Với PostgreSQL, có thể dùng test harness riêng tạo tenant A/B và kết nối qua pool giống production, set context trong transaction. Kiểm tra truy vấn trực tiếp và qua API, gồm SELECT, UPDATE, function, view, bulk và sự cố giữa commit. Nếu role có `BYPASSRLS` hoặc test setup vô tình dùng migration owner, test phải thất bại chứ không âm thầm bỏ qua.

### 17.2. Đối chiếu policy theo người dùng với quyền database

Một `Permit` của PDP cho `document:update` không tự cấp quyền SQL để sửa mọi cột/bảng. Ngược lại, database `GRANT UPDATE` cũng không tự cho phép user nghiệp vụ thao tác mọi đối tượng. Cần test **cả hai lớp** để bảo đảm kết quả cuối là giao của các điều kiện:

```text
Có thể thực thi =
  authenticated principal
  AND authorized application action for this resource
  AND valid tenant / object / ABAC context
  AND DB principal has limited SQL privilege
  AND row / column policy permits operation
  AND transaction state and required obligations remain valid
```

Nếu thiếu một điều kiện bắt buộc, không được phát sinh tác dụng phụ trái quyền.

## 18. Bài tập thực hành: SaaS tài liệu trên cloud

Ứng dụng `DocsCloud` có hai tenant A và B trên một database PostgreSQL được quản lý. Các principal:

- `api-runtime`: service API, kết nối bằng role `app_runtime`.
- `report-worker`: tạo báo cáo theo tenant.
- `migration-job`: quản lý schema và RLS thông qua pipeline được phê duyệt.
- `cloud-operator`: quản trị tài nguyên database.
- User `u1`: `editor` trong tenant A, `viewer` trong tenant B.

Có bốn tài liệu thử: `doc-A-1` do u1 sở hữu/chưa khóa, `doc-A-2` của người khác/chưa khóa, `doc-A-3` do u1 sở hữu/đã khóa và `doc-B-1` thuộc tenant B.

Hãy thiết kế một database cloud policy đáp ứng các yêu cầu:

1. Viết ma trận IAM control plane cho 4 principal, đặc biệt quyền snapshot/export, firewall, migration, secret và audit.
2. Đề xuất database role và GRANT tối thiểu cho API, report worker và migration; giải thích tại sao runtime không nên có `BYPASSRLS` hoặc DDL.
3. Thiết kế RLS cho `SELECT` theo tenant và `UPDATE(title)` theo tenant + owner + unlocked; phân biệt `USING` và `WITH CHECK`.
4. Viết pseudocode request → xác thực user → membership → PDP → transaction `SET LOCAL` tenant/user → SQL parameterized → commit.
5. Kiểm tra ba negative cases: u1 sửa doc-A-2, doc-A-3 và doc-B-1; xác minh DB không đổi. Thêm test pool dùng lần lượt tenant A rồi B.
6. Tạo tình huống role `editor` của u1 tại A bị thu hồi giữa PDP và commit; nêu cách xác minh độ tươi quyền theo hợp đồng ứng dụng.
7. Mô phỏng migration tạo bảng mới hoặc policy permissive ngoài dự kiến; nêu cách phát hiện drift và chặn deploy.
8. Nêu audit cần thu thập khi admin cloud tạo backup, khi PDP từ chối request và khi một cập nhật được commit.

**Gợi ý đánh giá:** Một thiết kế đúng phải nối **cloud IAM → database role/GRANT → RLS/column policy → application authorization** nhưng không lẫn các principal. Trong shared schema, tenant context phải được xác minh tại server, thiết lập an toàn trong connection pool và không được coi một GUC do caller tự thay đổi là bằng chứng phân quyền.

## 19. Checklist triển khai database cloud policy

Trước khi đưa hệ thống vào production, xác nhận:

1. Đã phân biệt và kiểm soát riêng **cloud control plane, DB login, database GRANT/RLS và application authorization**.
2. Workload identities, secret access, database users/roles có quyền tối thiểu và tách môi trường.
3. Runtime không sở hữu bảng, không có superuser/BYPASSRLS/DDL ngoài nhu cầu; tài khoản migration tách biệt.
4. RLS được bật/kiểm thử trên đúng bảng, role và thao tác; policy kết hợp không vô tình mở rộng quyền.
5. Session/transaction context tenant/user được xác minh từ server và không rò qua connection pool.
6. SQL parameterized, truy vấn theo tenant, DTO/column allowlist và kiểm tra quyền trên đối tượng thật.
7. Không dùng role/tenant do client khai làm nguồn tin cậy, không dùng UUID khó đoán thay cho kiểm quyền.
8. Backup, snapshot, replica, export, object storage và KMS đều có IAM, scope, encryption/audit phù hợp.
9. Policy/GRANT/IAM thay đổi qua review, migration CI, kiểm thử negative và drift detection.
10. Timeout, grant revocation, cache/policy freshness, TOCTOU và lỗi audit có cơ chế fail closed đúng nghiệp vụ.
11. Có audit control-plane, database activity, authorization decision và kết quả commit, bảo vệ dữ liệu log.
12. Có integration tests dùng **chính database role runtime**, gồm cross-tenant, owner, lock, pool reuse, bypass và quyền sửa field.
13. Có quy trình incident response thu hồi principal, rotation credential, kiểm tra backup/export và tái xác minh quyền sau sự cố.

**Điểm cốt lõi:** Database cloud policy không phải một lệnh GRANT hoặc một IAM role riêng lẻ. Nó là một chuỗi chính sách có ranh giới rõ từ quản trị hạ tầng đến dữ liệu từng hàng. Hệ thống an toàn khi **mỗi lớp chỉ cấp những khả năng cần thiết, tenant và tài nguyên được xác minh tại server, các đường phụ được bảo vệ, và mọi thiếu sót dữ kiện quyền đều không biến thành Permit**.
