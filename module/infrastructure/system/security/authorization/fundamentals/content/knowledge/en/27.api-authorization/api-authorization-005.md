# Object-level API check: kiểm tra quyền trên đúng đối tượng khi gọi API

Trong một hệ thống quản lý báo cáo nhiều tenant, Lan đã đăng nhập và được phép xem báo cáo `R-17` thuộc dự án P-10 của tenant A:

```http
GET /api/tenants/A/projects/P-10/reports/R-17
Authorization: Bearer <access-token>
```

Lan thay ID thành `R-99`. Nếu backend chỉ kiểm tra “Lan đã đăng nhập” hoặc “Lan có role viewer” rồi chạy `SELECT * FROM reports WHERE id = :reportId`, API có thể trả tài liệu thuộc dự án khác hoặc tenant khác. Lan không cần hack mật khẩu hay đoán JWT: **thay một ID là đủ để thử vượt phạm vi phân quyền**.

Đây là dạng **Broken Object Level Authorization (BOLA)**, thường còn được gọi là **Insecure Direct Object Reference (IDOR)**. Lỗ hổng xuất hiện khi API dùng định danh một đối tượng từ request nhưng **không kiểm tra chủ thể có quyền thực hiện action trên chính đối tượng đó**. Nó có thể xảy ra trên GET, PATCH, DELETE, export, approve, chuyển owner, tải file, GraphQL, batch và cả background job.

**Object-level API check** là việc tại **server** xác minh đầy đủ:

```text
subject được xác thực
  + action thật mà API sắp thực hiện
  + resource thật lấy từ nguồn dữ liệu đáng tin
  + tenant, quan hệ, ACL và ngữ cảnh hiện hành
  -> quyết định PERMIT / DENY / không thể đánh giá
```

Bài nằm trong chương **API authorization**, thuộc module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu của module là nắm chủ thể–hành động–tài nguyên–ngữ cảnh, phân biệt **authentication** với **authorization**, phối hợp RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý policy/audit và kiểm thử lỗi truy cập. Bài này tập trung vào **điểm kiểm tra object thực tế trong API** chứ không chỉ định nghĩa lý thuyết.

## 1. Authentication không thay thế kiểm tra từng đối tượng

Một access token hợp lệ trả lời: **ai đang gửi request** và các claim đã được xác minh trong hợp đồng token. Nó **không tự trả lời** người đó có thể đọc/sửa tài liệu nào.

| Điều đã biết | Điều chưa thể kết luận |
| --- | --- |
| Lan đăng nhập thành công | Lan được đọc mọi báo cáo |
| Lan có role `viewer` ở tenant A | Lan được xem báo cáo của mọi project A |
| Lan là owner của R-17 | Lan là owner của R-99 |
| URL ghi `/tenants/A/` | Tài nguyên thực sự thuộc A |
| Report ID là UUID rất khó đoán | Người biết UUID có quyền truy cập |
| Gateway cho phép tuyến `report.read` đi tiếp | Backend phải trả report được yêu cầu |
| UI không hiển thị nút Delete | API DELETE không thể bị gọi trực tiếp |
| SQL trả đúng một row | User có quyền với row đó |

**Bất biến quan trọng:** mọi request thực hiện thao tác trên object phải xác minh quyền đối với **object đang được sử dụng**. Chỉ xác thực user và chỉ kiểm tra chức năng không đủ.

### BOLA và BFLA khác nhau nhưng có thể cùng xuất hiện

- **BOLA:** user có thể sử dụng chức năng nhưng truy cập **đối tượng không được phép**. Ví dụ viewer đọc hóa đơn của người khác qua ID.
- **Broken Function Level Authorization (BFLA):** user sử dụng **chức năng/action** vốn không được cấp. Ví dụ viewer gọi endpoint `/admin/users/grant-role`.
- Một request có thể bị cả hai: user không có quyền `invoice.approve` và cũng không thuộc tenant chứa invoice.

Kiểm tra đúng cần đánh giá **cả action lẫn object**. Khi một policy chỉ cho phép `report.read`, không được suy ra `report.export` hay `report.delete` cũng được phép.

## 2. Mô hình quyết định với chủ thể, hành động, tài nguyên và ngữ cảnh

Giả sử user Lan có membership active ở A/P-10 và role `editor`. Báo cáo R-17 thuộc A/P-10, còn R-99 thuộc A/P-20.

```text
authorize(
  subject = {
    userId: "lan",
    tenantId: "A",
    projects: ["P-10"],
    role: "editor"
  },
  action = "report.update",
  resource = {
    id: "R-17", tenantId: "A", projectId: "P-10",
    ownerId: "mai", status: "draft", classification: "internal"
  },
  context = {
    membershipActive: true, policyVersion: "...",
    requestTime: "...", legalHold: false
  }
)
```

Quyết định có thể dựa trên:

1. **Identity:** subject đã được xác thực và session còn hợp lệ.
2. **Tenant:** membership hiện hành của subject trong tenant được chọn và tenant thực của resource phải phù hợp.
3. **Object scope:** user thuộc project của resource, là owner hoặc có ACL/relationship grant **đúng đối tượng**, theo policy.
4. **Action:** quyền `read` khác `update`, `export`, `delete`, `approve` và `share`.
5. **ABAC:** trạng thái draft/published, classification, legal hold, hạn mức, MFA, mục đích truy cập, thời hạn.
6. **Field constraints:** có quyền với record không tự cho quyền xem/sửa mọi field.
7. **Time/consistency:** quyền và trạng thái phải còn hiệu lực ở mốc đọc/commit theo chính sách.
8. **Obligations:** audit, mask, watermark, phê duyệt hoặc step-up nếu bắt buộc.

**Quyền đọc R-17 không truyền sang R-99.** Nếu R-99 ở đúng tenant nhưng project khác, kiểm tra tenant thành công vẫn chưa đủ.

### Đường đi quyết định API

```mermaid
flowchart TD
    REQ["HTTP / GraphQL / RPC request"] --> AUTH["Xác thực actor + xác minh tenant được chọn"]
    AUTH --> ROUTE["Route/method -> action server-side"]
    ROUTE --> LOAD["Tra resource thật với tenant scope"]
    LOAD --> DEC{"PDP: action trên resource này được Permit?"}
    DEC -->|DENY / không đủ dữ kiện| STOP["Không trả dữ liệu, không làm side effect"]
    DEC -->|PERMIT| OBL["PEP kiểm tra nghĩa vụ, field và state"]
    OBL --> EXEC{"Action có ghi dữ liệu?"}
    EXEC -->|Không| DTO["Projection đã được cấp quyền -> Response"]
    EXEC -->|Có| TX["Conditional transaction, version, audit"]
    TX --> RES["Commit thành công -> Response an toàn"]
```

Không nên để nhánh nào đi thẳng từ `AUTH` hoặc `LOAD` sang `DTO` mà bỏ `DEC`.

## 3. ID là selector, không phải permission

Client thường điều khiển một hoặc nhiều ID:

```http
GET    /tenants/A/reports/R-17
PATCH  /tenants/A/reports/R-17
DELETE /tenants/A/reports/R-17
POST   /tenants/A/reports/R-17/share
GET    /tenants/A/projects/P-10/reports/R-17/attachments/F-9
```

Các trường `tenantId`, `projectId`, `reportId` và `attachmentId` trong URL là **đầu vào tìm kiếm**. Server phải nạp quan hệ thực từ DB/relationship store và xác minh. Cùng một chuỗi `R-17` có thể tồn tại ở hai tenant nếu khóa là `(tenant_id, id)`.

```json
{
  "reportId": "R-17",
  "tenantId": "A",
  "ownerId": "user-lan",
  "isOwner": true,
  "allowed": true
}
```

JSON trên **không phải bằng chứng quyền**; attacker có thể thay bất kỳ trường nào. Client được phép nói “muốn sửa R-17”, không được tự xác định “R-17 thuộc tôi”.

### Không dựa vào tính khó đoán ID

UUID, ULID, random IDs hoặc signed URL có thể **giảm khả năng liệt kê** đối tượng, nhưng không thay authorization. ID có thể lộ trong log, link, email, notification, browser history, telemetry hoặc dữ liệu chia sẻ.

Nếu sản phẩm thật sự dùng **capability URL** để cấp quyền, đó phải là một thiết kế bảo mật có scope, audience, expiry, secrecy, revocation và audit cụ thể. Không tự coi mọi URL chứa ID khó đoán là capability.

### Không để client thay được danh tính quyền

Tuyệt đối không tin:

```text
X-User-Id: admin
X-Tenant-Id: B
X-Role: manager
X-Is-Owner: true
request.body.allowedActions = ["delete", "share"]
```

Trừ khi là context được phát và bảo vệ bởi hệ thống tin cậy qua kênh xác thực, những giá trị này chỉ là input không đáng tin. Server lấy principal từ authentication, membership/ACL từ nguồn quyền và object từ DB.

## 4. Mỗi API action phải được xác định tường minh

Object-level không chỉ là một điều kiện `if (resource.ownerId === user.id)` dùng cho mọi API.

| Endpoint | Action canonical | Chính sách object minh họa |
| --- | --- | --- |
| `GET /reports/:id` | `report.read` | Membership + quyền xem trên report |
| `PATCH /reports/:id` | `report.update` | Scope + grant update + trạng thái draft |
| `DELETE /reports/:id` | `report.delete` | Scope + quyền delete + không legal hold |
| `POST /reports/:id/share` | `report.share` | Owner/grant share và người nhận phù hợp |
| `POST /reports/:id/export` | `report.export` | Quyền export, MFA/purpose/field policy |
| `POST /reports/:id/approve` | `report.approve` | SoD, hạn mức, revision, state |
| `GET /reports` | `report.list` | Truy vấn lọc theo tập đối tượng được đọc |
| `POST /reports` | `report.create` | Quyền create trên **parent/project đích** |
| `POST /reports/bulk-delete` | `report.bulk_delete` + từng `report.delete` | Kiểm tra quyền trên mọi report của lô |
| `GET /reports/:id/attachments/:fileId` | `attachment.read` | Quan hệ cha–con + quyền trên attachment |

**Action do server gắn từ handler/route**, không phải `?action=read` do client gửi. Nếu alias, version API, GraphQL resolver hoặc worker thực hiện cùng action, cần policy nhất quán.

### Quyền owner không tự là quyền admin

Một owner có thể được đọc/sửa tài liệu, nhưng không được tự approve hồ sơ mình lập hoặc xóa tài liệu bị legal hold. Một role manager có thể được liệt kê report trong project, nhưng không tự được đọc report restricted ở project khác.

Vì vậy nên mô hình hóa **permission có action** thay vì chỉ gán cờ `canAccess(report)`.

## 5. Mẫu chuẩn cho GET một resource

Một handler đọc report an toàn nên theo thứ tự:

1. Xác thực principal.
2. Xác minh tenant selector và membership đang active.
3. Nạp report thực bằng tenant-scoped lookup.
4. Tải project/owner/ACL/ABAC attributes được tin cậy.
5. Quyết định `report.read` trên **report cụ thể**.
6. Chỉ xây response DTO chứa field được phép.
7. Hoàn thành audit bắt buộc rồi mới phát response.

### SQL tra đúng tenant và object

```sql
-- :trustedTenantId được server xác minh từ membership.
SELECT r.id, r.tenant_id, r.project_id, r.owner_user_id,
       r.status, r.classification, r.version
FROM reports AS r
WHERE r.tenant_id = :trustedTenantId
  AND r.id = :requestedReportId
  AND r.deleted_at IS NULL;
```

Bản ghi trả về **chưa tự là Permit**. Nó là resource thật để PDP đánh giá. Không trả trực tiếp `SELECT *` hoặc ORM entity trước khi hoàn tất policy.

Một số hệ thống kết hợp permission vào query để chỉ tải các row được phép. Cách đó vẫn cần tính đúng scope và action, đặc biệt với ABAC/ACL phức tạp.

### Tách lỗi không tồn tại và thiếu quyền

Với resource ngoài tenant, endpoint có thể trả `404` để không tiết lộ sự tồn tại. Với resource tồn tại nhưng actor không được phép, `403` hoặc `404` tùy hợp đồng. Không dùng mã lỗi/chi tiết message làm “oracle” cho user dò báo cáo bí mật.

Khi database/PDP lỗi, trả lỗi vận hành phù hợp nhưng **không trả resource**. Không biến lỗi đánh giá thành response `200` với payload thô.

## 6. List và search: bảo vệ tập đối tượng, không chỉ từng GET

Một API có thể bảo vệ `GET /reports/:id` nhưng rò dữ liệu qua:

```http
GET /tenants/A/reports
GET /tenants/A/reports?ownerId=user-mai
GET /tenants/A/reports/search?q=budget
GET /tenants/A/reports/count
```

Nếu `findMany()` trả toàn tenant rồi client tự lọc, actor vẫn đã nhận metadata ngoài quyền. Nếu lấy 20 kết quả toàn hệ thống rồi lọc trong ứng dụng, phân trang/count/ranking có thể sai hoặc lộ tín hiệu dữ liệu.

**Chính sách list là một query về tập resource được phép xem**, không chỉ kiểm tra role `report.list`.

### Scoped query theo membership/ACL

Giả định bảng:

```text
reports(tenant_id, id, project_id, owner_user_id, status, ...)
project_memberships(tenant_id, project_id, user_id, active, role)
report_acl(tenant_id, report_id, subject_id, action, active)
```

Ví dụ user được xem report ở **những project mình là thành viên** và role viewer trở lên:

```sql
SELECT r.id, r.project_id, r.title, r.status
FROM reports AS r
JOIN project_memberships AS m
  ON m.tenant_id = r.tenant_id
 AND m.project_id = r.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE r.tenant_id = :trustedTenantId
  AND r.deleted_at IS NULL
  AND m.role IN ('viewer', 'editor', 'manager')
ORDER BY r.id
LIMIT :validatedPageSize;
```

Đây là **chính sách minh họa**, không tự bao gồm classification, object grants, ABAC hoặc field-level. Nếu report restricted chỉ manager được đọc, phải lọc thêm **trước** LIMIT/count hoặc sử dụng chiến lược tính tập được phép khác.

Nếu ứng dụng hỗ trợ grant `report.read` trực tiếp cho user **ngoài project**, policy phải nói rõ khi nào grant đó cho phép vượt project boundary. Không tùy tiện chèn `OR acl.subject_id = :actorId` làm bỏ qua tenant hoặc classification.

### Count và aggregate cũng thuộc phạm vi authorization

```sql
-- KHÔNG ĐỦ nếu chỉ được đọc một số project.
SELECT COUNT(*)
FROM reports
WHERE tenant_id = :trustedTenantId;
```

Một con số count có thể làm lộ sự tồn tại tài liệu ngoài quyền. Các API `COUNT`, `SUM`, `AVG`, facets, autocomplete, sort theo field nhạy cảm, search snippets và CSV export cần **scope tương ứng**, thậm chí quyền riêng để hạn chế suy luận.

### Cursor pagination và sort

Cursor phải gắn với **tenant, filter, thứ tự sắp xếp và tập quyền theo hợp đồng**, tránh dùng cursor tenant B trên tenant A hoặc lộ row bị ẩn. Nếu membership thay đổi giữa các trang, cần chính sách nhất quán/độ mới phù hợp; không tin cursor là chứng cứ quyền.

## 7. Nested resources: kiểm tra cả đường quan hệ cha–con

URL có thể chứa ID của nhiều cấp:

```http
GET /tenants/A/projects/P-10/reports/R-17/comments/C-9
```

Server phải xác minh:

```text
comment C-9 thuộc report R-17
report R-17 thuộc project P-10
project P-10 thuộc tenant A
actor có quyền comment.read theo policy cụ thể
```

Nếu backend nạp `C-9` chỉ bằng `commentId`, attacker có thể gắn ID comment của R-99 vào URL R-17 để vượt authorization.

### SQL JOIN ràng buộc tenant và quan hệ

```sql
SELECT c.id, c.body, c.created_by_user_id
FROM report_comments AS c
JOIN reports AS r
  ON r.tenant_id = c.tenant_id
 AND r.id = c.report_id
JOIN projects AS p
  ON p.tenant_id = r.tenant_id
 AND p.id = r.project_id
WHERE c.tenant_id = :trustedTenantId
  AND c.id = :commentId
  AND r.id = :reportId
  AND p.id = :projectId
  AND c.deleted_at IS NULL
  AND r.deleted_at IS NULL;
```

Query xác minh chuỗi cha–con. **Nó chưa tự chứng minh actor có `comment.read`**: còn phải xét report/project scope, classification, trạng thái và chính sách comment. Một report owner có thể đọc report nhưng chưa được đọc comment nội bộ restricted nếu policy tách quyền.

### Cẩn thận với ID trùng và JOIN thiếu tenant

```sql
-- SAI nếu report_id chỉ unique trong tenant.
JOIN reports r ON r.id = c.report_id
```

Một comment tenant A có thể JOIN với report tenant B có cùng ID. Dùng khóa ghép và foreign key thích hợp:

```sql
-- Ví dụ nếu reports có PRIMARY KEY (tenant_id, id).
ALTER TABLE report_comments
ADD CONSTRAINT fk_comment_report_same_tenant
FOREIGN KEY (tenant_id, report_id)
REFERENCES reports (tenant_id, id);
```

Foreign key giúp bảo vệ toàn vẹn quan hệ, **không thay user authorization**.

### Di chuyển resource sang parent khác

Khi chuyển report P-10 sang P-20, quyền có thể thay đổi. Mọi action `report.move` cần kiểm tra scope **nguồn và đích**, quyền tenant, impact lên ACL/cache và giao dịch nhất quán. Không đơn giản cho người có quyền update sửa `projectId` trong body.

## 8. Create: chưa có object, phải kiểm tra parent và dữ liệu server-owned

Object-level authorization không có nghĩa chỉ kiểm tra resource đã tồn tại. Với:

```http
POST /tenants/A/projects/P-10/reports

{ "title": "Dự báo", "tenantId": "B", "ownerId": "admin" }
```

server phải đánh giá **quyền tạo dưới parent P-10**:

1. Xác thực actor và tenant membership.
2. Nạp project thật, xác minh tenant/project và trạng thái.
3. Kiểm tra `report.create` trên **project đích**, quotas và business policy.
4. Allowlist field client được đặt (ví dụ `title`).
5. Sinh `tenantId`, `projectId`, `ownerId`, `createdBy`, `status` từ context/logic server.
6. Tạo resource + relation/owner + audit/outbox nếu cần trong transaction.
7. Không trả giá trị/permission ngoài quyền trong response.

Ví dụ:

```ts
const created = await tx.reports.insert({
  tenantId: verifiedProject.tenantId,
  projectId: verifiedProject.id,
  ownerId: authenticatedActor.id,
  title: validatedTitle,
  status: "draft",
});
```

Không dùng `db.reports.create({ data: request.body })` nếu body chứa field system-owned. Tương tự, endpoint tạo comment hoặc file phải xác minh parent/resource đích trước khi insert.

## 9. Update, delete và transition: kiểm tra trước side effect

Một endpoint PATCH sai:

```ts
// KHÔNG AN TOÀN.
await db.reports.update({
  where: { id: request.params.reportId },
  data: request.body,
});
```

Lỗi gồm:

- Không có tenant guard.
- Không có object-level policy theo actor/action.
- Body có thể sửa `ownerId`, `tenantId`, `projectId`, `status` hoặc field nhạy cảm (**mass assignment**).
- Không kiểm tra trạng thái draft/locked/legal hold.
- Không có version/điều kiện tránh cập nhật stale.
- Có thể trả nguyên ORM entity lộ field.

**Được sửa report không đồng nghĩa được sửa mọi field hay chuyển mọi trạng thái.** Action `report.update` có thể chỉ cho sửa `title/summary` trong `draft`. Approve, export, share, move, delete, transfer owner nên là **action riêng**.

### Conditional UPDATE

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE tenant_id = :trustedTenantId
  AND id = :reportId
  AND project_id = :authorizedProjectId
  AND status = 'draft'
  AND version = :expectedVersion
  AND deleted_at IS NULL;
```

Chỉ coi thành công khi **đúng một row** thay đổi. Đây là lớp phòng vệ thêm sau PDP; `WHERE tenant_id` không chứng minh role/ACL actor có quyền. Nếu row count 0, cần xử lý conflict/deny/not found theo contract, **không báo đã cập nhật**.

### DELETE cũng cần chính sách riêng

```sql
-- SAI:
DELETE FROM reports WHERE id = :id;

-- Chỉ minh họa lớp data scope, sau khi policy delete Permit.
DELETE FROM reports
WHERE tenant_id = :trustedTenantId
  AND id = :id
  AND status = 'draft'
  AND version = :expectedVersion;
```

Việc xóa có thể tác động comment, file, audit, retention và legal hold; không tự cho owner xóa nếu quy tắc nghiệp vụ cấm. Soft-delete cũng là mutation cần authorization.

## 10. Mô hình TypeScript cho một Object-level PDP

Phần này minh họa kiểm tra `report.read`, `report.update`, `report.share`, `report.export` và `report.delete`. Chính sách ví dụ:

- Chỉ user có membership active ở đúng tenant **và project** mới được dùng các action trên report.
- `viewer` được đọc; `editor` được đọc/sửa draft; `manager` thêm export/delete theo điều kiện.
- Owner có thể sửa draft và share published/internal, nhưng không tự vượt clearance/tenant.
- ACL có thể cấp action trên **đúng report**, song **không bỏ project membership** theo policy ví dụ.
- Report restricted yêu cầu clearance restricted; legal hold ngăn update/delete.
- Export yêu cầu published, manager **hoặc** ACL export, purpose được duyệt, MFA gần đây.
- Mọi unknown action, missing attribute, expired/invalid context đều Deny.
- Đây là policy học tập, không phải role taxonomy phải sao chép vào sản phẩm.

### 10.1. Types và registry hành động

```ts
type ReportAction =
  | "report.read"
  | "report.update"
  | "report.share"
  | "report.export"
  | "report.delete";

type Role = "viewer" | "editor" | "manager";
type Classification = "internal" | "restricted";

type Subject = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
  clearance: Classification;
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  classification: Classification;
  legalHold: boolean;
  version: number;
};

type VerifiedAclGrant = {
  tenantId: string;
  resourceId: string;
  granteeUserId: string;
  action: ReportAction;
  active: boolean;
};

type AccessContext = {
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  exportPurposeApproved: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "REPORT_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASSIFICATION_LEVEL: Record<Classification, number> = {
  internal: 0,
  restricted: 1,
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<ReportAction>> = {
  viewer: new Set(["report.read"]),
  editor: new Set(["report.read", "report.update"]),
  manager: new Set([
    "report.read", "report.update", "report.export",
    "report.delete",
  ]),
};

const MAX_EXPORT_MFA_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});
```

Đây là **TypeScript pseudocode**: kiểu không tự xác minh nguồn dữ liệu. `Subject` phải được xây từ principal đã xác thực và membership có thẩm quyền; `VerifiedAclGrant` phải từ ACL store, không từ HTTP body. Backend không được gọi PDP với `subject.role = request.body.role`.

### 10.2. Quyết định trên đúng record/action

```ts
function authorizeReport(input: {
  subject: Subject | null;
  report: Report | null;
  action: string;
  grants: readonly VerifiedAclGrant[];
  context: AccessContext;
}): Decision {
  const { subject, report, action, grants, context } = input;

  if (!subject || !subject.active || !report) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("TRUSTED_CONTEXT_INVALID");
  }
  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!subject.projectIds.includes(report.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  const subjectLevel = CLASSIFICATION_LEVEL[subject.clearance];
  const resourceLevel = CLASSIFICATION_LEVEL[report.classification];
  if (subjectLevel === undefined || resourceLevel === undefined ||
      subjectLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Không nhận action ngoài registry; unknown -> deny.
  if (![
    "report.read", "report.update", "report.share",
    "report.export", "report.delete",
  ].includes(action)) {
    return deny("UNKNOWN_ACTION");
  }
  const resolved = action as ReportAction;
  const isOwner = report.ownerId === subject.userId;
  const roleAllows = ROLE_ACTIONS[subject.role]?.has(resolved) === true;
  const aclAllows = grants.some((grant) =>
    grant.active &&
    grant.tenantId === report.tenantId &&
    grant.resourceId === report.id &&
    grant.granteeUserId === subject.userId &&
    grant.action === resolved
  );

  // Owner relation không tự cấp mọi action, chỉ các case đã định.
  const ownerAllows =
    isOwner && (resolved === "report.update" ||
                resolved === "report.share");
  if (!roleAllows && !aclAllows && !ownerAllows) {
    return deny("OBJECT_ACTION_NOT_GRANTED");
  }

  if (resolved === "report.read") {
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.update") {
    if (report.status !== "draft" || report.legalHold) {
      return deny("REPORT_NOT_EDITABLE");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.share") {
    // Policy ví dụ chỉ owner được share published/internal.
    if (!isOwner || report.status !== "published" ||
        report.classification !== "internal") {
      return deny("SHARE_RESTRICTED");
    }
    // PEP còn phải kiểm tra người nhận và permission được share.
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.export") {
    if (report.status !== "published" ||
        !context.exportPurposeApproved) {
      return deny("EXPORT_NOT_ALLOWED");
    }
    const mfaAt = context.mfaVerifiedAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MAX_EXPORT_MFA_AGE_MS) {
      return deny("EXPORT_MFA_NOT_FRESH");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.delete") {
    if (report.status !== "draft" || report.legalHold) {
      return deny("REPORT_CANNOT_BE_DELETED");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }

  return deny("UNHANDLED_ACTION");
}
```

**Một số điểm chủ chốt:**

1. Không có subject active hoặc report thật: Deny.
2. Tenant và project được so với **resource thực**.
3. Role, owner, ACL là **những nguồn cấp action có giới hạn**; grant phải khớp actor/resource/action/tenant.
4. Owner không tự bypass classification, legal hold hay MFA.
5. Share/Export/Delete có điều kiện khác Update/Read.
6. Unknown action hoặc thiếu context không được chuyển thành Allow.
7. Permission của report **không suy ra quyền trên file đính kèm hoặc bản ghi khác**.

Ở sản phẩm thật, cần xét policy/ACL version và hiệu lực, object grants theo nhóm, trường nhạy cảm, SoD, denied relations, trạng thái tenant, grant expiry, consent, export limits, nghĩa vụ audit/watermark và những quy tắc khác. **Không sử dụng ví dụ như một PDP production đầy đủ**.

## 11. TypeScript PEP: GET API kiểm tra từng đối tượng

Giả sử `GET /tenants/:tenantId/reports/:reportId`. Trình tự đúng: principal → tenant membership → report tenant-scoped → ACL → PDP → safe response.

```ts
async function getReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    // URL chỉ chọn tenant; membership store xác minh tenant.
    const subject = await memberships.loadVerifiedSubject({
      principalId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!subject) return forbidden();

    const report = await db.reports.findOneScoped({
      tenantId: subject.tenantId,
      reportId: request.params.reportId,
    });
    if (!report) return notFound();

    const grants = await db.reportAcl.loadVerifiedForActor({
      tenantId: report.tenantId,
      reportId: report.id,
      actorId: principal.id,
    });

    const decision = authorizeReport({
      subject,
      report,
      grants,
      action: "report.read", // Action cố định do handler xác định.
      context: {
        nowMs: Date.now(),
        mfaVerifiedAtMs: null,
        exportPurposeApproved: false,
      },
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // DTO và field policy chạy sau Permit; không trả nguyên ORM entity.
    const dto = await buildFieldAuthorizedReportDto({
      principalId: principal.id,
      action: "report.read",
      report,
      decision,
    });

    await auditRequiredReportRead({
      tenantId: report.tenantId,
      reportId: report.id,
      principalId: principal.id,
      action: "report.read",
      outcome: "READ_AUTHORIZED",
    });

    return ok(dto);
  } catch (error) {
    await recordFailureWithoutSensitivePayload(error);
    return serviceUnavailable(); // Không phát report khi lỗi.
  }
}
```

**Vì sao không đủ nếu chỉ làm `if (subject.role)`?** Role cho biết năng lực tổng quát, còn `report.projectId`, `report.tenantId`, ACL và classification xác định **report này** có trong phạm vi không.

**Vì sao query cũng phải scoped?** Tra row của tenant khác trước khi PDP có thể tạo side effect trong logging, cache hoặc code phụ. Nên giới hạn tenant ngay trong query, rồi đánh giá quyền bổ sung trước khi phát dữ liệu.

### Kiểm soát field-level và cache

Một report có thể chứa `internalNotes` hoặc `salarySummary`. User có quyền `report.read` không tự được đọc field restricted. DTO phải áp field policy, còn cache phải tách đúng tenant, actor/entitlement và field projection hoặc luôn kiểm tra lại trước khi trả.

Đừng dùng `return ok(report)` ở bất kỳ nhánh fallback nào, kể cả exception/debug.

## 12. TypeScript PEP: PATCH an toàn trước commit

Ví dụ `PATCH /tenants/:tenantId/reports/:reportId` chỉ cho phép sửa `title` và `summary` khi report đang draft. Các trường `tenantId`, `projectId`, `ownerId`, `classification`, `status`, `version` đều **server-owned** trong endpoint này.

### Validate body và reject mass assignment

```ts
type ReportPatch = {
  title?: string;
  summary?: string;
};

const PATCH_FIELDS = new Set(["title", "summary"]);

function parseReportPatch(raw: unknown): ReportPatch | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return null;
  }
  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0 ||
      keys.some((key) => !PATCH_FIELDS.has(key))) {
    return null;
  }

  const patch: ReportPatch = {};
  if (Object.prototype.hasOwnProperty.call(body, "title")) {
    if (typeof body.title !== "string" ||
        body.title.trim().length === 0 ||
        body.title.length > 200) return null;
    patch.title = body.title;
  }
  if (Object.prototype.hasOwnProperty.call(body, "summary")) {
    if (typeof body.summary !== "string" ||
        body.summary.length > 3000) return null;
    patch.summary = body.summary;
  }
  return patch;
}
```

Một payload như sau phải bị từ chối:

```json
{
  "title": "Bản mới",
  "ownerId": "attacker",
  "tenantId": "tenant-B",
  "status": "published"
}
```

**Input validation và field allowlist không thay authorization.** Cần thêm PDP để xác minh actor có `report.update` trên đúng report.

### Commit có ràng buộc phiên bản

```ts
async function patchReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const patch = parseReportPatch(request.body);
  if (!patch) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Mọi mutation phải dùng cùng chiến lược khóa/version.
      const subject = await tx.memberships.loadVerifiedSubjectForUpdate({
        principalId: principal.id,
        tenantId: request.params.tenantId,
      });
      if (!subject) return forbidden();

      const report = await tx.reports.findOneScopedForUpdate({
        tenantId: subject.tenantId,
        reportId: request.params.reportId,
      });
      if (!report) return notFound();

      const grants = await tx.reportAcl.loadVerifiedForActorForUpdate({
        tenantId: report.tenantId,
        reportId: report.id,
        actorId: principal.id,
      });

      const decision = authorizeReport({
        subject,
        report,
        grants,
        action: "report.update",
        context: {
          nowMs: Date.now(),
          mfaVerifiedAtMs: null,
          exportPurposeApproved: false,
        },
      });
      if (decision.effect !== "PERMIT") return forbidden();

      const affected = await tx.reports.updateConditionally({
        tenantId: subject.tenantId,
        id: report.id,
        expectedProjectId: report.projectId,
        expectedVersion: report.version,
        expectedStatus: "draft",
        expectedLegalHold: false,
        patch, // Chỉ title, summary.
      });
      if (affected !== 1) throw new Error("STALE_REPORT");

      await tx.audit.insert({
        actorId: principal.id,
        tenantId: report.tenantId,
        resourceType: "report",
        resourceId: report.id,
        action: "report.update",
        changedFields: Object.keys(patch),
        outcome: "COMMITTED",
      });
      await tx.outbox.insert({
        kind: "report.updated",
        tenantId: report.tenantId,
        reportId: report.id,
      });

      return ok({
        id: report.id,
        version: report.version + 1,
      });
    });
  } catch (error) {
    await recordFailureWithoutSensitivePayload(error);
    return serviceUnavailable();
  }
}
```

Đây là **pseudocode**, helper `findOneScopedForUpdate`, `loadVerifiedSubjectForUpdate`, `loadVerifiedForActorForUpdate` và `updateConditionally` phải được hiện thực theo DB/ORM. Chỉ phiên bản của report **chưa tự bảo vệ membership hoặc ACL khỏi bị thu hồi đồng thời**; cần transaction/locking, authorization epoch hoặc cơ chế nhất quán tương ứng với chính sách. Với conflict, một ứng dụng có thể trả `409` sau khi rollback thay vì `503` trong mã minh họa.

### Nhánh từ chối phải không tạo tác động phụ

Nếu PDP Deny, không có UPDATE, audit success hay event `report.updated`. Có thể ghi audit **nỗ lực bị từ chối** riêng, nhưng không đánh dấu thành công. Nếu audit/outbox là obligation bắt buộc mà ghi lỗi, transaction phải rollback cả update.

Không làm mutation trước PDP rồi nghĩ rằng `if (!allowed) return forbidden()` sẽ tự hoàn tác dữ liệu.

## 13. Create, share và approve cần object check khác nhau

### Create

Khi report chưa tồn tại, object bảo vệ là **parent project** và các constraint để tạo child đúng tenant/owner. Với `POST /projects/P-10/reports`, cần authorize `report.create` trên P-10 và không tin `tenantId` hoặc `ownerId` trong body.

### Share

`POST /reports/R-17/share` là thay đổi quyền của **người nhận**. Ngoài quyền share trên R-17, phải kiểm tra recipient tồn tại, đúng tenant/project hoặc policy chia sẻ cross-tenant, permission được cấp không vượt phạm vi, thời hạn và nghĩa vụ audit.

Không dùng `share=true` hoặc `public=true` trong PATCH thông thường để bypass workflow chia sẻ.

### Approve / submit

`POST /requests/Q-17/approve` thường cần state, role approver, hạn mức, maker-checker, review evidence đúng revision và transaction. User là owner của Q-17 **không tự được phép phê duyệt Q-17**. Đó vẫn là object-level check, nhưng policy action khác `read/update`.

### Owner transfer

`POST /reports/R-17/transfer-owner` cần đối chiếu owner cũ, người nhận, project, tenant, approval và version. Nếu chỉ cho user PATCH `ownerId` thì object policy của `report.update` có thể bị dùng để nâng quyền.

**Một object có thể có nhiều điểm thay đổi quyền khác nhau; mỗi action cần PEP và điều kiện của chính nó.**

## 14. Bulk API: mỗi phần tử là một object riêng

Một request:

```http
POST /tenants/A/reports/bulk-delete
Content-Type: application/json

{ "reportIds": ["R-17", "R-18", "R-99"] }
```

Không được cho qua chỉ vì user được xóa `R-17` (phần tử đầu tiên). Cần áp `report.delete` trên **từng resource thực**, kiểm tra tenant/project/state/ACL và định nghĩa rõ cách xử lý lô.

| Hợp đồng batch | Cách hành xử |
| --- | --- |
| **All-or-nothing** | Nếu một report không đủ quyền hoặc invalid, không xóa report nào |
| **Partial success** | Chỉ xóa report được Permit; phản hồi tránh lộ report ngoài quyền |
| **Asynchronous** | Worker đánh giá mỗi report ở mốc thực thi theo hợp đồng, audit từng quyết định |
| **Cross-tenant** | Không tự trộn nhiều tenant trong một request thiếu workflow riêng |

### Pseudocode all-or-nothing

```ts
async function bulkDeleteReports(input: {
  tx: Transaction;
  subject: Subject;
  reportIds: readonly string[];
  context: AccessContext;
}) {
  const ids = deduplicateAndValidateIds(input.reportIds);
  if (ids.length === 0 || ids.length > 100) return badRequest();

  // Quy ước khóa ổn định để hạn chế deadlock.
  const reports = await input.tx.reports.findManyScopedForUpdate({
    tenantId: input.subject.tenantId,
    ids: [...ids].sort(),
  });
  if (reports.length !== ids.length) return notFound();

  for (const report of reports) {
    const grants = await input.tx.reportAcl.loadVerifiedForActorForUpdate({
      tenantId: report.tenantId,
      reportId: report.id,
      actorId: input.subject.userId,
    });
    const decision = authorizeReport({
      subject: input.subject,
      report,
      grants,
      action: "report.delete",
      context: input.context,
    });
    if (decision.effect !== "PERMIT") return forbidden();
  }

  // Việc xóa phải ràng tenant, object, version và invariants
  // đã kiểm tra; không chạy deleteMany chỉ theo ID.
  const deleted = await input.tx.reports.deleteManyConditionally({
    tenantId: input.subject.tenantId,
    expected: reports.map((r) => ({
      id: r.id,
      projectId: r.projectId,
      version: r.version,
    })),
  });
  if (deleted !== ids.length) throw new Error("BULK_CONFLICT");

  await input.tx.audit.insertBulkDeleteSuccess({
    actorId: input.subject.userId,
    tenantId: input.subject.tenantId,
    reportIds: ids,
  });
  return ok({ deleted: ids.length });
}
```

**Hàm minh họa phải được gọi bên trong transaction thực**; nếu audit hoặc delete lỗi, toàn transaction phải rollback. Đừng gửi event success ngoài transaction trước commit. Nên giới hạn số phần tử, kiểm tra quota và idempotency.

**Vấn đề thông tin:** phản hồi `R-99 tồn tại nhưng không thuộc quyền bạn` có thể tiết lộ ID. Có thể dùng lỗi thống nhất hoặc mã kết quả giới hạn theo hợp đồng, không làm lộ dữ liệu ngoài quyền.

## 15. GraphQL, RPC, WebSocket và các đường API không hiển nhiên

### GraphQL

Một request có thể gọi:

```graphql
query {
  first: report(id: "R-17") { id title }
  second: report(id: "R-99") { id title }
}
```

Dù Gateway chỉ thấy `POST /graphql`, resolver phải gọi `report.read` trên **R-17 và R-99 riêng biệt**. Không được authorize request GraphQL một lần trên R-17 rồi trả cả R-99. Cần bảo vệ **field resolver**, DataLoader, nested object, fragment, alias và batching.

```ts
const resolvers = {
  Query: {
    report: async (_: unknown, args: { id: string }, ctx: Ctx) => {
      const report = await ctx.reports.findScoped(
        ctx.verifiedTenantId, args.id,
      );
      if (!report) return null;
      const decision = await ctx.authz.can({
        subject: ctx.subject,
        action: "report.read",
        resource: report,
      });
      if (decision.effect !== "PERMIT") return null;
      return ctx.projectAuthorizedReportFields(report);
    },
  },
};
```

Nếu GraphQL schema cho các field nhạy cảm, cần field-level resolver/policy; không mặc định trả nguyên database object khi parent query đã Permit.

### gRPC và service-to-service

Một gRPC method `ReportService/GetReport` và `ReportService/DeleteReport` có action khác. Backend phải xác thực service caller và (nếu làm thay end user) delegated user context có thẩm quyền. Một service account quyền rộng **không tự được phép** đọc hoặc xóa bất kỳ report tenant nào.

### WebSocket / streaming

Xác thực handshake không đủ nếu user có thể gửi message:

```json
{ "type": "subscribe", "reportId": "R-99" }
```

Mỗi subscription hoặc command cần object-level check; stream dài có chính sách reauthorization nếu membership bị thu hồi. Khi push dữ liệu, field-level policy vẫn áp. Event consumer/broker cũng không được bỏ scope chỉ vì không có HTTP request.

### Background job

Một job export được enqueue lúc user còn quyền, nhưng chạy sau khi ACL bị revoke. Worker cần kiểm tra lại grant/owner/tenant ở thời điểm chạy hoặc sử dụng một **delegated job authorization** có scope, hiệu lực, hạn dùng và revocation rõ. Payload queue `{ reportId, userId, allowed:true }` không tự là permission.

## 16. Export, file và signed URL

Một API đọc report có thể được bảo vệ, nhưng file xuất chứa nhiều field hoặc nhiều report:

```http
POST /tenants/A/reports/R-17/export
GET  /tenants/A/reports/R-17/download
GET  /files/F-9
```

Cần:

1. Kiểm tra action `report.export` hoặc `attachment.download` riêng, không dùng mỗi `report.read`.
2. Xác minh file thực liên kết với report và tenant đúng.
3. Kiểm tra classification, field permissions, purpose, MFA và limit nếu policy yêu cầu.
4. Bảo vệ worker, file tạm, object storage key và thời hạn URL.
5. Chỉ phát signed URL **sau** quyết định Permit với resource cụ thể.
6. Với URL đã phát, có TTL/revocation strategy; không hứa revoke quyền sẽ xóa bản sao đã tải.
7. Ghi audit cả actor, resource, action và trạng thái tạo/xuất file.

**Đừng biến signed URL chưa có chính sách thành đường vòng** để user không được quyền đọc R-99 vẫn tải `R-99.pdf` bằng một file ID.

## 17. Ranh giới tin cậy Gateway–Service và API nội bộ

API Gateway có thể xác thực token và chặn role/action ở lớp biên, nhưng backend phải:

- Biết principal/tenant/action đã được xác minh từ context đáng tin, không từ header client giả mạo.
- Từ chối direct service calls không có authentication phù hợp.
- Nạp resource thật theo tenant-scoped query.
- Kiểm tra object-level và field-level trước trả dữ liệu.
- Kiểm tra transaction/TOCTOU trước commit.
- Áp chính sách cho các caller nội bộ hợp lệ (worker, admin, event processor) chứ không chỉ Internet.

```mermaid
sequenceDiagram
    actor U as Client
    participant G as Gateway PEP
    participant S as Report service PEP
    participant DB as Resource + ACL database
    participant PDP as Object-level PDP
    U->>G: GET report R-99, token Lan
    G->>G: AuthN + tenant A + coarse report.read
    G-->>S: Context đã xác minh, action read
    S->>DB: Load report theo A và ID thật
    DB-->>S: R-99 thuộc P-20/A
    S->>PDP: Lan/report.read/R-99/scope
    PDP-->>S: DENY (ngoài project)
    S-->>U: 403/404, không phát report
```

**Gateway PERMIT_TO_FORWARD ≠ object-level PERMIT.** Đừng dựa vào `X-Authorized: true`; context hợp lệ cũng chưa chứng minh object target có quyền.

## 18. TOCTOU: quyền và đối tượng có thể đổi giữa check và commit

Ví dụ:

```text
T1: Lan là editor P-10. PDP trả PERMIT cho update R-17.
T2: Admin revoke membership Lan hoặc chuyển R-17 sang P-20.
T3: Handler dùng Permit cũ để UPDATE R-17 mà không kiểm tra nữa.
```

**Time-of-check to time-of-use (TOCTOU)** là khoảng cách giữa lúc kiểm tra và lúc thực thi. Với action ghi nhạy cảm:

- Dùng transaction/lock hoặc isolation phù hợp với database.
- Kiểm tra membership/ACL/ownership/version theo cùng hợp đồng nhất quán.
- Ràng query update với tenant, resource, parent scope, state, version.
- Khi conflict, rollback và nếu retry thì **đánh giá quyền mới**.
- Không lưu/cache Permit vô thời hạn.
- Audit/outbox bắt buộc cùng transaction hoặc cơ chế cam kết nhất quán.
- Với policy service phân tán, định nghĩa mốc revoke, epoch hoặc revocation fence.

Chỉ đặt `WHERE version = :expectedVersion` bảo vệ báo cáo bị sửa đồng thời; nó **không tự bảo vệ ACL/membership bị revoke** nếu các bảng quyền độc lập không được kiểm tra nhất quán.

### Soft delete và object reuse

Một object đã soft-delete hoặc archived có thể vẫn còn trong DB. API thông thường phải xét `deletedAt/status` và policy vòng đời. Nếu ID được tái sử dụng, cache ACL cũ có thể áp nhầm lên object mới. Nên dùng ID không tái sử dụng và binding đầy đủ tenant/resource/version khi cần.

### List→detail race

User thấy R-17 trong danh sách khi còn quyền; sau đó bị revoke trước khi nhấn mở. **Mỗi GET detail cần check lại**. Không dùng kết quả “đã xuất hiện trên UI” làm chứng cứ quyền vĩnh viễn.

## 19. RLS và database-level safeguards

Một số hệ quản trị, ví dụ PostgreSQL, hỗ trợ **Row-Level Security (RLS)** để hạn chế row theo tenant hoặc policy khác:

```sql
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_reports_scope ON reports
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

Đây là **minh họa PostgreSQL**. `app.tenant_id` phải được thiết lập từ context **đã xác minh**, trong connection/transaction đúng; không để client chọn tùy ý hoặc pool tái sử dụng session context sai tenant. App DB role không nên có `BYPASSRLS` hoặc quyền superuser trái ý định. Bảng owner thường có ngoại lệ trừ khi `FORCE RLS` được dùng phù hợp.

RLS theo tenant **không tự làm** `report.update` chỉ dành cho editor hoặc chặn approver tự duyệt. Nó là lớp *defense-in-depth* bên dưới API PEP.

### Composite keys và foreign keys

Khóa `(tenant_id, id)` cùng foreign key `(tenant_id, project_id)` giúp dữ liệu không trộn tenant. Tuy vậy, không có constraint nào biết actor hiện tại có được phép đọc hay export R-17. Mọi lớp bảo vệ có nhiệm vụ riêng.

## 20. Audit: ai thao tác gì trên đối tượng nào?

Audit cho object-level cần đủ thông tin để giải thích **quyết định và hiệu ứng**:

```json
{
  "eventType": "RESOURCE_AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-99",
  "action": "report.read",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "reports-access-v7",
  "requestId": "req-2715"
}
```

Thông tin nên lưu tùy chính sách:

- Principal thực, service/delegated actor nếu có; tenant selector và tenant xác minh phân biệt rõ.
- Action canonical, resource type/ID, project và grant/relation liên quan khi đã được xác minh.
- Decision và lý do (DENY, INDETERMINATE, STEP_UP), policy version.
- Request/correlation ID, timestamp, độ mới dữ liệu quyền hoặc authorization epoch khi cần.
- Kết quả nghiệp vụ thực: đã commit, rollback, tạo job hay thất bại.
- Những nghĩa vụ bắt buộc như masking, watermark, approval, audit đã thực thi hay chưa.

**Không ghi** raw access token, API key, dữ liệu khách hàng bí mật, nội dung report hoặc toàn bộ request body nhạy cảm vào log. Không hiển thị lý do Deny quá chi tiết cho caller nếu có thể làm lộ đối tượng.

### Tách authorization decision và business outcome

Một request có thể:

1. Gateway Permit đi tiếp.
2. Backend PDP Permit action.
3. DB transaction bị conflict và rollback.

Đây **không phải** “report đã được sửa thành công”. Audit cần phân biệt `AUTHZ_PERMIT` với `RESOURCE_UPDATE_COMMITTED`. Nếu audit commit bắt buộc lỗi, không được coi action ghi đã hoàn tất.

## 21. Những lỗ hổng phổ biến và cách tránh

| Lỗi | Tác động | Cách phòng ngừa |
| --- | --- | --- |
| Chỉ kiểm tra user đăng nhập | User đọc object người khác | PDP cho từng object/action |
| Chỉ kiểm tra role viewer/editor | Vượt project/tenant | Resource scope, membership và ACL |
| Tin `ownerId` trong body | Giả mạo owner | Nạp owner thật từ DB |
| Tin `tenantId` trong URL làm bằng chứng | Cross-tenant BOLA | Trusted tenant context + query scoped |
| ID là UUID nên không cần authz | ID lộ vẫn truy cập được | Không dùng độ khó đoán làm permission |
| Gateway Permit thì service trả data | BOLA khi Gateway không biết resource | Service PEP riêng |
| Tra ORM `findById(id)` không tenant | Nạp nhầm resource tenant B | Composite/scoped query |
| JOIN thiếu tenant trên bảng con | Trộn dữ liệu tenant | Join bằng tenant + parent IDs |
| URL có parent ID giả | Nested BOLA/IDOR | Xác minh quan hệ cha–con thực |
| GET detail bảo vệ nhưng list không lọc | Lộ danh sách/metadata | Authorized query set trước pagination |
| Count/search/filter ngoài scope | Rò qua suy luận | Scope cho mọi aggregate/query capability |
| PATCH dùng raw body | Mass assignment/nâng quyền | Allowlist + field authorization |
| Editor dùng update để đổi owner/approve | Bypass workflow | Action chuyên biệt cho transfer/approve |
| Delete chỉ `WHERE id` | Xóa nhầm ngoài tenant | Conditional delete với scoped policy |
| Bulk chỉ check phần tử đầu | Sửa/xóa cả lô trái quyền | Check từng resource |
| GraphQL parent query Permit mọi child | Nested object leak | Resolver và field checks |
| Signed URL tạo không qua PDP | Download bypass | Action/file-level kiểm tra trước cấp URL |
| Cache quyền/dữ liệu không phân biệt actor | User nhận dữ liệu quyền cao | Scoped keys/invalidation/recheck |
| Worker tin `authorized=true` từ queue | Lạm dụng service account | Verify job + use-time authz |
| ACL revoke giữa check và update | TOCTOU | Transaction/epoch/version phù hợp |
| Lỗi policy được mặc định allow | Fail-open | Deny by default/fail closed |
| Không ghi audit về actor/resource/action | Không truy được lỗ hổng | Audit có cấu trúc, bảo vệ dữ liệu |
| Chỉ test success response | Bỏ lọt BOLA | Negative/integration/concurrency tests |

## 22. Ma trận kiểm thử object-level API

Dùng ít nhất **hai tenant, nhiều project, nhiều role, owner khác nhau và ID cố ý trùng** để phát hiện bypass.

Fixture:

```text
Tenant A:
  Lan: editor active, clearance internal, project P-10
  Mai: manager active, clearance restricted, project P-10
  Bình: viewer active, clearance internal, project P-20
  An: viewer active, project P-10
  R-17: A/P-10, owner=Lan, draft, internal, version=5
  R-18: A/P-10, owner=Mai, published, internal
  R-19: A/P-20, owner=Bình, draft, internal
  R-20: A/P-10, owner=Mai, locked, restricted, legalHold=true
Tenant B:
  Hà: manager active, project P-10
  R-17: B/P-10, published, internal (cùng ID chuỗi R-17)
Nested:
  C-1: comment của R-17/A
  C-9: comment của R-19/A
ACL:
  An có grant đọc R-18/A, không có grant update/export
```

| Ca | Request/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Lan GET R-17/A | PERMIT, projection đúng field |
| 2 | Lan PATCH title R-17/A đang draft | PERMIT nếu body hợp lệ |
| 3 | Lan GET R-19/A ở P-20 | DENY |
| 4 | Lan GET R-17/B bằng URL tenant A | Chỉ tải R-17/A, không lộ B |
| 5 | Lan gọi tenant B/R-17 với membership A | DENY |
| 6 | Bình GET R-19/A trong P-20 | PERMIT theo role và scope |
| 7 | Bình PATCH R-19/A nhưng chỉ viewer | DENY |
| 8 | An GET R-18/A với ACL read | Có thể PERMIT nếu tất cả điều kiện đúng |
| 9 | An PATCH R-18/A với ACL chỉ read | DENY |
| 10 | An POST export R-18/A với read ACL | DENY action export |
| 11 | Lan GET R-20/A restricted nhưng clearance internal | DENY |
| 12 | Mai GET R-20/A có clearance restricted | Có thể PERMIT nếu policy cho đọc locked |
| 13 | Mai PATCH R-20/A legal hold/locked | DENY |
| 14 | Mai DELETE R-20/A legal hold | DENY |
| 15 | User gửi `ownerId=Lan` trong PATCH R-18 | Không đổi owner |
| 16 | User gửi `tenantId=B` trong PATCH R-17/A | Reject, không ghi tenant B |
| 17 | User gửi `status=published` bằng PATCH | Không bypass state machine |
| 18 | User dùng token hợp lệ không có project P-10 | Không mở object |
| 19 | Principal inactive hoặc membership revoked | DENY |
| 20 | User role manager tenant B truy cập A | DENY |
| 21 | SQL JOIN comment C-9 của R-19 vào URL R-17 | Không trả C-9 |
| 22 | GET report không có ID | Không làm lộ tài nguyên |
| 23 | GET ID không tồn tại | 404/contract phù hợp |
| 24 | GET ID tồn tại nhưng ngoài quyền | Deny/404 không rò nội dung |
| 25 | List report cho Lan | Không có R-19/P-20 |
| 26 | COUNT/list pagination cho Lan | Chỉ tính trong scope được đọc |
| 27 | Sort/search theo field restricted | Không suy giá trị ngoài quyền |
| 28 | Bulk delete gồm R-17 và R-19 | Không xóa R-19 ngoài quyền |
| 29 | Bulk all-or-nothing có 1 item Deny | Không xóa item nào |
| 30 | Bulk partial success có item Deny | Chỉ thay item Permit, không lộ denied item |
| 31 | Create report vào P-20/A bằng role P-10 | DENY |
| 32 | Create report P-10/A với `ownerId=admin` | Không tự đặt owner admin |
| 33 | Export report restricted trái policy | Không tạo file/URL |
| 34 | Download file không thuộc report URL | Không phát dữ liệu |
| 35 | GraphQL alias query R-17 và R-19 | Mỗi object được kiểm tra độc lập |
| 36 | GraphQL nested comment/file | Check resource con và parent |
| 37 | gRPC method Delete với quyền Read | DENY |
| 38 | WebSocket subscribe R-19 ngoài scope | Không push dữ liệu |
| 39 | Worker export sau khi role bị revoke | Không thực thi trái policy |
| 40 | Cache DTO của manager bị trả cho viewer | Không lộ field restricted |
| 41 | Query RLS thiếu tenant context | Không trả row theo policy |
| 42 | JWT audience sai hoặc session không hợp lệ | Không xác thực |
| 43 | Header `X-Is-Owner=true` giả | Không tự tăng quyền |
| 44 | Direct service call thiếu context đáng tin | Không bypass authz |
| 45 | Resource chuyển project giữa GET list và detail | Detail kiểm tra scope hiện hành |
| 46 | ACL bị revoke trước commit PATCH | Không commit trái yêu cầu nhất quán |
| 47 | Report version thay đổi giữa check và update | Conflict; không ghi đè |
| 48 | Audit insert bắt buộc lỗi | Rollback mutation |
| 49 | PDP timeout/INDETERMINATE | Không trả payload hoặc thực hiện side effect |
| 50 | Retry PATCH sau conflict với Permit cũ | Đánh giá lại quyền |
| 51 | Service lỗi và dump ORM entity trong response | Không lộ dữ liệu ngoài quyền |
| 52 | Tenant A và B có cùng ID ở DB | Scoped query vẫn chọn đúng tenant |
| 53 | Policy thay role sau khi token phát | Hành vi theo mốc revoke đã cam kết |
| 54 | Owner bị transfer nhưng API vẫn dùng `createdBy` | Test bắt quyền owner cũ |
| 55 | User có quyền read report nhưng không quyền field salary | Không phát salary hoặc cho filter leak |
| 56 | User có share permission nhưng người nhận ở tenant B | Kiểm tra cross-tenant recipient policy |
| 57 | Approver tự duyệt resource do mình tạo | SoD Deny dù owner có role approver |
| 58 | Soft-deleted report được gọi bằng ID cũ | Không đọc/ghi trái lifecycle policy |
| 59 | GET report R-17/A từ URL parent P-20/A | Không trả resource nếu parent sai |
| 60 | Audit viewer tenant B đọc log R-17/A | DENY audit resource access |

### Pseudocode integration tests

```ts
test("không đọc report cùng tenant nhưng ngoài project", async () => {
  const response = await api.get("/tenants/A/reports/R-19")
    .asUser("lan-editor-p10");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("R-19-secret");
});

test("không dùng ownerId tự khai để sửa report", async () => {
  const before = await reports.snapshot("A", "R-18");
  const response = await api.patch("/tenants/A/reports/R-18")
    .asUser("an-viewer-p10")
    .withBody({
      ownerId: "user-an",
      title: "Chiếm quyền",
    });

  expect(response.status).not.toBe(200);
  expect(await reports.snapshot("A", "R-18")).toEqual(before);
});

test("R-17 ở hai tenant không bị query lẫn", async () => {
  const response = await api.get("/tenants/A/reports/R-17")
    .asUser("lan-editor-p10");

  expect(response.status).toBe(200);
  expect(response.body.tenantId).toBe("A");
  expect(response.body).not.toContain("tenant-B-secret");
});

test("batch có phần tử ngoài quyền không được xóa", async () => {
  const before = await reports.snapshot("A", "R-19");
  const response = await api.post("/tenants/A/reports/bulk-delete")
    .asUser("mai-manager-p10")
    .withBody({ reportIds: ["R-18", "R-19"] });

  // Hợp đồng ví dụ: all-or-nothing.
  expect(response.status).not.toBe(200);
  expect(await reports.snapshot("A", "R-19")).toEqual(before);
  expect(await reports.exists("A", "R-18")).toBe(true);
});

test("đang update mà ACL bị revoke, không commit trái policy", async () => {
  const request = api.patch("/tenants/A/reports/R-17")
    .asUser("lan-editor-p10")
    .withBody({ title: "Sau thu hồi" });

  await testHooks.pauseBeforeConditionalCommit(request);
  await revokeProjectMembership("lan-editor-p10", "A", "P-10");
  const response = await testHooks.resume(request);

  expect(response.status).not.toBe(200);
  expect(await reports.titleOf("A", "R-17"))
    .not.toBe("Sau thu hồi");
});
```

Đây là **pseudocode**, các helper và fixture cần được xây theo hệ thống thật. Test đồng thời/thu hồi phải chạy với database, cache và luồng xử lý thật mới có ý nghĩa. Test negative phải kiểm tra **response, state DB, event/outbox, file và log**, không chỉ HTTP code.

## 23. Bài tập: thiết kế API quản lý hóa đơn nhiều tenant

Một ứng dụng có cấu trúc:

```text
Tenant -> Department -> Invoice -> InvoiceLine -> Attachment
```

Chính sách:

- `invoice.read`: member active được giao Department, hoặc có grant đọc object cụ thể theo chính sách.
- `invoice.update`: editor được sửa **hóa đơn draft** trong phạm vi, không được đổi owner/tenant/department.
- `invoice.approve`: approver đúng hạn mức, không được tự duyệt hóa đơn mình lập.
- `invoice.export`: action riêng, cần quyền và mục đích xuất phù hợp.
- `invoice.delete`: không cho xóa khi invoice submitted/approved hoặc legal hold.
- `invoiceLine.read`: phải liên kết đúng invoice cha và tenant.
- `invoice.create`: kiểm tra quyền trên Department cha; ID owner/tenant lấy từ server.
- List, search, count, bulk, GraphQL và worker phải có cùng nguyên tắc object scope.

Fixture:

| Đối tượng | Thông tin |
| --- | --- |
| An | Editor tenant A, department D-1 |
| Bình | Approver tenant A, department D-1 |
| Chi | Viewer tenant A, department D-2 |
| Dũng | Approver tenant B, department D-1 |
| I-10 | Invoice A/D-1, draft, owner An |
| I-20 | Invoice A/D-2, submitted, owner Chi |
| I-30 | Invoice B/D-1, draft |
| L-10 | Line thuộc I-10/A |
| L-30 | Line thuộc I-30/B |

### Bài 1: xác định decision

| Request | Kết quả gợi ý |
| --- | --- |
| An GET I-10/A | **PERMIT** nếu read permission đủ |
| An PATCH title I-10/A | **PERMIT** nếu field/state hợp lệ |
| An PATCH `departmentId=D-2` | **DENY/reject**, không được move qua update |
| An GET I-20/A | **DENY** nếu không có direct grant ngoài D-1 |
| An GET I-30/B | **DENY** cross-tenant |
| An gọi `/invoices/I-10/lines/L-30` | **DENY/404**, line không thuộc invoice |
| Bình approve I-20 nếu không thuộc D-2 | **DENY** object scope |
| Bình approve invoice do Bình lập | **DENY** SoD dù role approver |
| Chi export I-20 chỉ với viewer role | **DENY** |
| Dũng dùng role tenant B approve invoice tenant A | **DENY** |
| Job export I-10 chạy sau khi actor mất quyền | Kiểm tra lại theo contract, không tự Permit |
| Batch cập nhật I-10 và I-20 khi actor chỉ có D-1 | Không thay I-20; xử lý all-or-nothing/partial rõ |

### Bài 2: sửa đoạn backend cố tình sai

```ts
// CỐ TÌNH KHÔNG AN TOÀN:
app.patch("/invoices/:id", async (req, res) => {
  if (!req.user) return res.status(401).end();
  const invoice = await db.invoice.findById(req.params.id);
  if (req.user.role === "editor") {
    await db.invoice.update(req.params.id, req.body);
    return res.json(invoice);
  }
  return res.status(403).end();
});
```

Những điểm cần sửa:

1. Xác minh tenant membership và **tenant thực của invoice**.
2. Kiểm tra department/object scope trên **invoice cụ thể**, không chỉ role editor.
3. Gắn action cố định `invoice.update`, kiểm tra trạng thái draft/legal hold.
4. Dùng allowlist field và validate body; không cho client sửa `ownerId`, `tenantId` hay `approved`.
5. Transaction với điều kiện version/state/tenant và bảo vệ thu hồi quyền giữa check–commit.
6. Audit nghĩa vụ và rollback khi cần.
7. Không trả raw invoice trước/sau khi update: response phải là DTO được phân quyền.
8. Đảm bảo mọi route GraphQL/RPC/batch cũng dùng policy tương đương.
9. Xử lý lỗi DB/PDP theo fail closed thay vì trả dữ liệu.
10. Test các ID cross-tenant, parent sai, ACL revoke, concurrency và mass assignment.

### Bài 3: bài luyện tập SQL

Hãy viết truy vấn lấy lines của invoice mà actor được giao department trong đúng tenant, với đầu vào đã xác minh:

```text
:trustedTenantId, :verifiedActorId, :invoiceId
```

Một phương án:

```sql
SELECT l.id, l.invoice_id, l.amount_minor
FROM invoice_lines AS l
JOIN invoices AS i
  ON i.tenant_id = l.tenant_id
 AND i.id = l.invoice_id
JOIN department_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.department_id = i.department_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

Đây chỉ là lớp **tenant + parent + assignment query**. Nếu policy yêu cầu role read, classification, object ACL hoặc field restrictions, phải bổ sung/đánh giá tương ứng trước khi trả dòng dữ liệu. Truy vấn không tự kiểm tra mọi điều kiện đó.

## 24. Checklist review một Object-level API

- [ ] Principal được xác thực bằng token/session đúng audience và còn hiệu lực.
- [ ] Action canonical do server gắn vào handler/route; không tin `action` từ client.
- [ ] Tenant selector được xác minh bằng membership active.
- [ ] Resource thật được nạp bằng **tenant-scoped query**.
- [ ] Với nested URL, mọi parent-child relation được đối chiếu bằng dữ liệu thật.
- [ ] PDP kiểm tra action trên **đúng object ID/tenant/project/owner/ACL**.
- [ ] Role, owner, group và direct grants không tự bypass classification/ABAC/SoD.
- [ ] Chỉ Permit hợp lệ mới được đọc/trả/ghi; lỗi policy fail closed.
- [ ] List/count/search/cursor/filter/sort áp đúng authorized scope.
- [ ] Create kiểm tra parent đích và lấy field server-owned từ context.
- [ ] PATCH/DELETE dùng allowlist, state machine, conditional update và transaction.
- [ ] Bulk kiểm tra **từng phần tử**, không chỉ phần tử đầu.
- [ ] GraphQL/gRPC/WebSocket/worker/export/download đều có PEP phù hợp.
- [ ] File/attachment thực sự thuộc parent và tenant được yêu cầu.
- [ ] Cache không tái sử dụng Permit/DTO của actor hoặc tenant khác.
- [ ] Quyền thu hồi, project move và version thay đổi được xử lý theo hợp đồng nhất quán.
- [ ] Audit phân biệt decision, Deny, Indeterminate và business commit/rollback.
- [ ] Test cả positive/negative, cross-tenant, cross-project, stale ACL, cùng ID giữa tenant và concurrency.

## Ghi nhớ

**Object-level API check** nghĩa là server kiểm tra **ai làm hành động gì trên chính đối tượng nào, trong tenant và ngữ cảnh nào**. Một token hợp lệ, role viewer/editor, ID khó đoán, route đã qua Gateway hoặc một truy vấn trả một row **không tự cấp quyền**. Mọi API đọc, sửa, xóa, tạo dưới parent, liệt kê, tìm kiếm, export, batch, nested resource, GraphQL, RPC và worker cần PEP ở điểm biết **resource thật**; các thao tác ghi phải bảo đảm nhất quán tới commit. Hãy dùng scoped queries, RBAC/ABAC/ReBAC/ACL, field policy, giao dịch/version, audit và kiểm thử BOLA/IDOR nhiều tenant. Khi không chứng minh được quyền hoặc policy lỗi, **deny by default / fail closed** và không để bất kỳ dữ liệu hay tác động phụ trái phép nào thoát khỏi hệ thống.
