# Tenant data query: truy vấn dữ liệu đúng phạm vi tenant

Trong một ứng dụng SaaS dùng chung cơ sở dữ liệu, tenant A và tenant B đều có hóa đơn, dự án và người dùng riêng. Lan là kế toán của tenant A, đã đăng nhập thành công và có quyền `invoice.read`. Khi Lan gọi:

```http
GET /tenants/A/invoices/INV-17
```

API trả đúng hóa đơn của A. Nhưng nếu Lan thay URL thành `/tenants/B/invoices/INV-18` mà backend chỉ chạy `SELECT * FROM invoices WHERE id = :invoiceId`, Lan có thể nhận hóa đơn của B. Lỗi vẫn tồn tại ngay cả khi ID khó đoán, token hợp lệ hoặc UI chỉ hiển thị tenant A.

**Tenant data query** là cách tổ chức truy vấn sao cho **mọi thao tác đọc, ghi, tìm kiếm, thống kê và xử lý dữ liệu chỉ tác động đến phạm vi tenant mà yêu cầu được phép sử dụng**. Tenant isolation là một **bất biến an ninh**: không một bộ lọc, JOIN, cache, job, export hoặc nhánh lỗi nào được vô tình làm dữ liệu của tenant khác lọt vào kết quả hay bị sửa.

Bài học thuộc module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, hướng đến việc thực thi authorization theo **subject–action–resource–context**, kết hợp RBAC, ABAC, quyền cấp từng đối tượng và kiểm soát tenant ở server. Trọng tâm ở đây là **thiết kế truy vấn và luồng dữ liệu**; các ví dụ SQL/TypeScript là minh họa để học và cần điều chỉnh khi triển khai thật.

## 1. Vì sao tenant isolation không chỉ là thêm WHERE?

Một SaaS thường có nhiều tenant dùng chung hạ tầng, nhưng mỗi tenant là một phạm vi bảo mật khác nhau:

```mermaid
flowchart TD
    U["Lan: user của tenant A"] --> S["API / Policy Enforcement Point"]
    S --> CTX["Xác minh membership và tenant context"]
    CTX --> DB["Database dùng chung"]
    DB --> A["Hóa đơn và dự án tenant A"]
    DB --> B["Hóa đơn và dự án tenant B"]
    CTX -. "Giới hạn mọi truy vấn được phép" .-> A
    CTX -. "Không được đọc/ghi" .-> B
```

Một truy vấn bảo vệ đúng cần trả lời nhiều câu hỏi:

1. **Ai** đang gọi? Xác thực principal của user, service hoặc delegated subject.
2. **Tenant nào** đang được chọn? Nó là dữ liệu đầu vào hay đã được server xác minh?
3. **Principal có membership hợp lệ** trong tenant đó không? Role và trạng thái hiện tại là gì?
4. **Action nào** đang thực hiện? `invoice.read` khác `invoice.approve`, `invoice.export` hay `permission.grant`.
5. **Resource thực sự thuộc tenant nào** theo database, không theo URL?
6. **Quyền trên đối tượng** có cho action đó không? Cùng tenant chưa có nghĩa được đọc mọi hóa đơn.
7. **Truy vấn, JOIN, batch, cache và response** có giữ nguyên scope đến cuối luồng không?

**Được đăng nhập không đồng nghĩa được truy vấn mọi tenant.** Có role `tenant_admin` ở A cũng không tự có quyền trên B. Và sau khi một tenant đã được xác minh, vẫn cần kiểm tra quyền theo dự án, chủ sở hữu, trạng thái và chính sách nghiệp vụ.

### Các kiểu triển khai dữ liệu nhiều tenant

| Mô hình | Cách lưu | Rủi ro truy vấn điển hình |
| --- | --- | --- |
| **Shared database, shared schema** | Chung bảng `invoices` với cột `tenant_id` | Quên lọc `tenant_id` ở một query hoặc JOIN |
| **Shared database, schema riêng** | `tenant_a.invoices`, `tenant_b.invoices` | Chọn nhầm schema/search path từ input client |
| **Database riêng cho tenant** | Connection được route theo tenant | Kết nối nhầm database, dùng cache/analytics chung không lọc |
| **Hybrid / sharding** | Một số tenant chung, số khác tách | Đồng bộ/index/job vượt ranh giới hoặc chọn sai shard |
| **Shared external services** | Object storage, search index, queue, cache dùng chung | Query DB an toàn nhưng export, file, search hoặc cache rò dữ liệu |

Có database riêng **giảm một nhóm rủi ro**, nhưng không tự bảo đảm mọi luồng không vượt tenant. Ngược lại, dùng bảng chung **có thể an toàn** nếu các lớp kiểm soát được thiết kế và kiểm thử đúng.

## 2. Tenant context phải đến từ nguồn đáng tin

Client có thể gửi một tenant ID để **yêu cầu làm việc trong tenant đó**:

```http
GET /tenants/A/projects/P-10/invoices
X-Tenant-Id: A
```

Nhưng `A` trong URL/header **không phải bằng chứng cấp quyền**. Một người có thể thay thành `B`.

Quy trình an toàn:

1. Server xác thực user/service và lấy `principal.id` từ phiên/token đã xác minh.
2. Parse tenant ID được chọn như một **tham số yêu cầu**, không tự tin đó là tenant đã được phép.
3. Truy vấn kho membership có thẩm quyền để xác nhận user đang có membership `active` với tenant đó; kiểm tra role/action cần thiết.
4. Tạo **trusted tenant context** cho request: principal, tenant đã xác minh, membership, các phạm vi con/role cần thiết.
5. Mọi truy vấn dữ liệu dùng tenant ID từ **trusted context**, không tự lặp lại `req.body.tenantId` hoặc header chưa xác minh.
6. Ở mỗi resource, xác minh tenant thực trong database khớp trusted context và policy quyền cụ thể còn thỏa.

```text
Untrusted request tenantId: "tenant-A"
          |
          v
authenticated principal: user-lan
          |
          v
membership(user-lan, tenant-A) active?
          |
          +-- NO --> Không cấp trusted tenant context
          |
          +-- YES -> trustedCtx.tenantId = tenant-A
                     (chưa tự động có mọi action trên mọi resource)
```

### JWT claim có đủ không?

Một token đã được xác minh chữ ký, issuer, audience và thời hạn có thể chứa tenant hoặc membership claims. Tuy nhiên:

- Claim có thể phản ánh **thời điểm phát token**, không phải membership hiện tại.
- User có thể đã rời tenant hoặc bị hạ role trước khi token hết hạn.
- Một user có thể thuộc nhiều tenant; việc chọn tenant hiện tại cần được xác định rõ.
- Token của service khác audience hoặc phạm vi không thể tự dùng làm quyền truy cập mọi tenant.

Chọn chiến lược **độ mới, thu hồi và kiểm tra lại** theo mức độ nhạy cảm; không tự coi `tenantId` do client gửi là đáng tin chỉ vì user đã có token.

### Tenant context không thay thế object authorization

Ví dụ Lan là kế toán tenant A nhưng chỉ quản lý dự án P-10. Invoice `INV-21` thuộc A/P-20. Truy vấn lọc `tenant_id='A'` là điều kiện cần, nhưng nếu policy chỉ cho kế toán đọc hóa đơn ở dự án được phân công, Lan vẫn phải bị Deny với `INV-21`.

Có thể tách thành các lớp:

```text
Tenant boundary:     invoice.tenantId == trustedTenantId
Project/object scope: subject được đọc invoice.projectId
Action permission:    subject có invoice.read
ABAC:                 trạng thái, phân loại, purpose... thỏa
Result:               PERMIT chỉ nếu mọi điều kiện bắt buộc đúng
```

## 3. Query cơ bản: luôn ràng buộc tenant trên resource

### Lỗi query theo ID duy nhất

```sql
-- KHÔNG AN TOÀN trong bảng đa tenant nếu thiếu kiểm tra tenant.
SELECT id, total_minor, status
FROM invoices
WHERE id = :invoiceId;
```

Ngay cả khi `id` là UUID toàn cục, một actor biết ID thuộc tenant B vẫn có thể đọc B. ID duy nhất giúp xác định bản ghi, **không chứng minh người gọi được phép truy cập bản ghi**.

Truy vấn có ràng buộc:

```sql
-- :trustedTenantId đã được server xác minh từ membership/context.
SELECT id, tenant_id, project_id, total_minor, status, version
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND deleted_at IS NULL;
```

Nếu không trả row, endpoint có thể trả `404` theo chính sách để không tiết lộ invoice ngoài quyền. **Một row khớp không tự là PERMIT**: tiếp tục kiểm tra quyền `invoice.read`, project/owner, classification và những điều kiện khác.

### Tenant-scoped primary key và ID trùng nhau

Một số sản phẩm cho phép `invoice_id` chỉ duy nhất **trong mỗi tenant**:

```text
(A, INV-17) -> hóa đơn của A
(B, INV-17) -> hóa đơn khác của B
```

Khi đó dùng `id` đơn lẻ còn có thể trả **nhiều bản ghi** hoặc sửa nhầm. Thiết kế khóa dữ liệu thường ưu tiên `(tenant_id, id)` hoặc global ID nhưng vẫn ràng buộc tenant trong policy và query.

Ví dụ:

```sql
CREATE TABLE invoices (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  total_minor BIGINT NOT NULL,
  status TEXT NOT NULL,
  version BIGINT NOT NULL,
  deleted_at TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, id)
);
```

DDL minh họa PostgreSQL; các loại ID/tiền tệ/trạng thái phụ thuộc ứng dụng. **Khóa ghép không tự kiểm tra membership người gọi**, nhưng giúp giữ invariant quan hệ dữ liệu khi tenant là một phần của khóa.

## 4. JOIN là nơi dễ đánh rơi ranh giới tenant

Một hóa đơn thuộc một dự án. Giả định:

```text
projects(tenant_id, id, name)
invoices(tenant_id, id, project_id, ...)
project_memberships(tenant_id, project_id, user_id, role, active)
```

Một JOIN không đủ ràng buộc:

```sql
-- NGUY HIỂM nếu project ID có thể trùng giữa các tenant.
SELECT i.id, p.name
FROM invoices i
JOIN projects p ON p.id = i.project_id
WHERE i.tenant_id = :trustedTenantId;
```

Dù invoice thuộc A, `p.id` có thể vô tình khớp project B nếu ID được cấp theo từng tenant. JOIN có thể trộn tên/metadata từ tenant khác.

Một JOIN đúng quan hệ tenant:

```sql
SELECT i.id, i.total_minor, p.name AS project_name
FROM invoices AS i
JOIN projects AS p
  ON p.id = i.project_id
 AND p.tenant_id = i.tenant_id
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

**Quy tắc thực hành:** tại mỗi cạnh dữ liệu có tenant scope, hãy bảo đảm quan hệ nối **giữ nguyên tenant**. Điều kiện tenant trên bảng gốc không đủ nếu bảng JOIN hoặc subquery chưa được ràng buộc phù hợp.

### JOIN với membership vừa giữ tenant vừa giới hạn project

```sql
SELECT i.id, i.total_minor, i.status
FROM invoices AS i
JOIN project_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.project_id = i.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId;
```

Truy vấn này xác minh actor là thành viên dự án của invoice. **Nó chưa đủ để cấp `invoice.approve` hoặc `invoice.export`**: phải xét role, action, trạng thái invoice, SoD và các điều kiện khác.

### Foreign key nên bảo vệ quan hệ cross-tenant

Thiết kế quan hệ:

```sql
-- Giả sử projects có PRIMARY KEY (tenant_id, id).
ALTER TABLE invoices
ADD CONSTRAINT fk_invoice_project_in_tenant
FOREIGN KEY (tenant_id, project_id)
REFERENCES projects (tenant_id, id);
```

Ràng buộc này giúp ngăn invoice tenant A tham chiếu project B một cách vô ý. Nếu schema chỉ có foreign key `project_id`, hãy đánh giá nguy cơ **tham chiếu sai tenant** và quy tắc ID. Foreign key bảo vệ toàn vẹn quan hệ, **không thay thế authorization tại request**.

### Tránh điều kiện OR phá giới hạn

```sql
-- SAI: nhánh OR có thể làm bỏ qua tenant guard.
SELECT *
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND status = 'submitted'
   OR created_by = :verifiedActorId;
```

Theo độ ưu tiên toán tử, row của tenant khác do actor tạo có thể xuất hiện. Nên gom phần quyền dưới một điều kiện tenant chung:

```sql
SELECT id, status
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND deleted_at IS NULL
  AND (
    status = 'submitted'
    OR created_by = :verifiedActorId
  );
```

Truy vấn thứ hai chỉ minh họa **vị trí của tenant guard**, chưa chứng minh điều kiện `status OR created_by` phù hợp với nghiệp vụ. Một user tạo bản ghi ở tenant B cũng không được đọc nó sau khi mất membership B.

## 5. Nested resource: project, invoice, line item

URL thường chứa một chuỗi ID:

```http
GET /tenants/A/projects/P-10/invoices/INV-17/lines/L-2
```

Backend phải kiểm tra **mọi quan hệ thực**:

```text
line L-2 -> invoice INV-17
invoice INV-17 -> project P-10
project P-10 -> tenant A
actor -> membership và permission trong A/P-10
```

Đổi `lineId` trong URL có thể dẫn đến Broken Object Level Authorization (BOLA/IDOR) nếu API chỉ tra ID của line item rồi trả kết quả.

SQL minh họa:

```sql
SELECT l.id, l.description, l.amount_minor
FROM invoice_lines AS l
JOIN invoices AS i
  ON i.id = l.invoice_id
 AND i.tenant_id = l.tenant_id
JOIN projects AS p
  ON p.id = i.project_id
 AND p.tenant_id = i.tenant_id
WHERE l.tenant_id = :trustedTenantId
  AND l.id = :lineId
  AND i.id = :invoiceId
  AND p.id = :projectId
  AND i.deleted_at IS NULL;
```

Nếu ID line thuộc invoice khác, truy vấn không trả row. Sau đó vẫn phải kiểm tra quyền `invoice.line.read` trên tài nguyên đích, tenant, project và các điều kiện đối tượng/cấp trường cần thiết.

**Không tin các ID cha do URL khai báo là quan hệ thật**. Database phải xác minh liên kết. Khi tạo line item, tenant và invoice parent cũng phải được suy từ parent đáng tin thay vì cho client tự gán.

## 6. List, pagination, filter và count trong phạm vi tenant

Một endpoint danh sách:

```http
GET /tenants/A/invoices?status=submitted&pageSize=20
```

Nếu bảng `invoices` dùng chung, không được chạy query toàn hệ thống rồi lọc ở frontend.

```sql
-- Ví dụ: actor đã có quyền invoice.list trên các project đang active.
SELECT i.id, i.project_id, i.status, i.total_minor
FROM invoices AS i
JOIN project_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.project_id = i.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.deleted_at IS NULL
  AND i.status = :validatedStatus
ORDER BY i.id
LIMIT :validatedPageSize;
```

Nếu pagination dùng cursor, cursor phải được **xác thực hoặc ràng buộc** với phạm vi tenant, filter và thứ tự truy vấn theo hợp đồng. Không nên để cursor từ tenant B được dùng làm chìa khóa xem dữ liệu của A/B.

### Đếm số bản ghi cũng có thể lộ dữ liệu

```sql
-- KHÔNG ĐỦ nếu actor chỉ được xem một số project của tenant.
SELECT COUNT(*) FROM invoices
WHERE tenant_id = :trustedTenantId;
```

Query có lọc tenant nhưng có thể tiết lộ **số hóa đơn toàn tenant** cho người chỉ được xem P-10. Cần áp dụng **cùng phạm vi object-level** cho `COUNT(*)`, tổng tiền, biểu đồ, facets, pagination và autocomplete.

Cả search index, data warehouse, BI report và cache cũng cần ranh giới tương đương. Một truy vấn đọc chi tiết an toàn không bảo vệ đường báo cáo tổng hợp chạy dưới service account toàn quyền.

### Field-level trong danh sách

`invoice.read` trên record chưa chắc bao gồm trường `bankAccount` hoặc `taxId`. Khi xây danh sách, chỉ chọn/projection field được phép. Cấm sort/filter theo field nhạy cảm hoặc cần quyền riêng nếu chúng có thể làm lộ giá trị gián tiếp.

## 7. Ghi dữ liệu: UPDATE, DELETE, INSERT và UPSERT

Tenant isolation phải áp cho **mọi thao tác làm thay đổi dữ liệu**, không chỉ SELECT.

### UPDATE theo tenant và version

```sql
UPDATE invoices
SET status = 'approved',
    approved_by = :verifiedActorId,
    version = version + 1
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND project_id = :verifiedProjectId
  AND status = 'submitted'
  AND version = :expectedVersion
  AND deleted_at IS NULL;
```

Cần kiểm tra **số dòng thay đổi đúng 1**; nếu là 0, phải xử lý not found/conflict/deny theo contract và **không báo đã approve**. Ngoài ra phải kiểm tra quyền `invoice.approve`, SoD, hạn mức và chính sách tại thời điểm commit theo yêu cầu. Một câu UPDATE có WHERE tenant chưa tự chứng minh actor có quyền approve.

### DELETE không được chỉ dựa vào ID

```sql
-- KHÔNG AN TOÀN:
DELETE FROM invoices WHERE id = :invoiceId;

-- Cần scope tenant và policy delete cho resource cụ thể:
DELETE FROM invoices
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND status = 'draft';
```

Trong hệ thống thật có thể dùng soft delete và transaction, xử lý dữ liệu con, retention, audit, cũng như chống xóa hàng loạt trái quyền. `DELETE` và `soft-delete` đều cần authorization.

### INSERT: tenant lấy từ context/parent đáng tin

```ts
// SAI: body được quyền quyết định tenant của bản ghi.
await db.invoices.create({ data: request.body });

// ĐÚNG VỀ NGUYÊN TẮC: xây trường server-owned.
const invoiceDraft = {
  tenantId: trustedContext.tenantId,
  projectId: verifiedProject.id,
  createdByUserId: trustedContext.principalId,
  totalMinor: validatedTotalMinor,
  status: "draft" as const,
};
```

Phải kiểm tra quyền `invoice.create` ở project, hạn mức và quy tắc nghiệp vụ trước khi insert. Một request gắn `tenantId=B` trong JSON không được tạo hóa đơn ở B khi principal chỉ có quyền ở A.

### UPSERT và unique conflict

Giả định ứng dụng có thêm cột `external_ref` và ràng buộc `UNIQUE (tenant_id, external_ref)` trên bảng `invoices`; đây là trường và ràng buộc bổ sung, không có trong DDL cơ bản ở mục 3. Trước khi triển khai, cần kiểm tra các bản ghi hiện hữu và xử lý unique conflict theo chính sách nghiệp vụ.

```sql
-- Chỉ minh họa nếu external_ref duy nhất trong từng tenant.
INSERT INTO invoices (tenant_id, id, external_ref, total_minor,
                      status, version)
VALUES (:trustedTenantId, :newInvoiceId, :validatedRef,
        :validatedTotalMinor, 'draft', 1)
ON CONFLICT (tenant_id, external_ref)
DO UPDATE SET total_minor = EXCLUDED.total_minor;
```

**Cảnh báo:** Có tenant trong conflict key là cần thiết nhưng **không đủ**. Nhánh `DO UPDATE` đang sửa một invoice hiện hữu, vì vậy cần authorization cho `invoice.update`, kiểm tra trạng thái và ownership/version, không được suy rằng có quyền create thì mặc nhiên được update. Với trường hợp phức tạp, hãy chọn luồng riêng có kiểm tra bản ghi xung đột trước khi thực hiện upsert.

**Không để global unique key không có tenant** khiến request tenant A làm trùng/chặn hoặc ghi nhầm dữ liệu tenant B, trừ khi đó thực sự là invariant toàn hệ thống có lý do rõ ràng.

## 8. TypeScript: tạo trusted tenant context tại server

Phần này sử dụng **pseudocode TypeScript độc lập framework và ORM**. Mục tiêu là cho thấy ranh giới **input client → membership được xác minh → scoped query → authorization theo action/resource**.

Giả định user có thể thuộc nhiều tenant. URL mang tenant được chọn, nhưng server **chỉ cấp trusted context** nếu user có membership `active` trong tenant đó.

### 8.1. Kiểu dữ liệu

```ts
type InvoiceAction =
  | "invoice.read"
  | "invoice.list"
  | "invoice.approve"
  | "invoice.export";

type Role = "viewer" | "accountant" | "approver";

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
};

type TrustedTenantContext = {
  principalId: string;
  tenantId: string;
  membership: Membership;
};

type Invoice = {
  id: string;
  tenantId: string;
  projectId: string;
  totalMinor: number;
  status: "draft" | "submitted" | "approved";
  createdByUserId: string;
  version: number;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<Role, ReadonlySet<InvoiceAction>> = {
  viewer: new Set(["invoice.read", "invoice.list"]),
  accountant: new Set([
    "invoice.read", "invoice.list", "invoice.export",
  ]),
  approver: new Set([
    "invoice.read", "invoice.list", "invoice.approve",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

`TrustedTenantContext` là một **cam kết rằng các giá trị đã được server xác minh**, không phải kiểu có thể ép tự do từ JSON. Tại ranh giới mạng phải kiểm tra dữ liệu thực và chỉ một hàm tin cậy được phép tạo context.

### 8.2. Xác minh tenant đã chọn

```ts
async function resolveTenantContext(input: {
  principalId: string;
  requestedTenantId: string; // Untrusted selector từ URL.
}): Promise<TrustedTenantContext | null> {
  const requestedTenantId = parseTenantId(input.requestedTenantId);
  if (!requestedTenantId) return null;

  // Đọc kho membership có thẩm quyền; không tin req.body.role.
  const member = await membershipRepository.findActive({
    userId: input.principalId,
    tenantId: requestedTenantId,
  });
  if (!member || !member.active ||
      member.userId !== input.principalId ||
      member.tenantId !== requestedTenantId) {
    return null;
  }

  return {
    principalId: input.principalId,
    tenantId: member.tenantId,
    membership: member,
  };
}
```

Nếu database membership lỗi, không dùng `catch { return {tenantId: requestedTenantId} }`. Đó là **fail-open**. Các exception phải được xử lý như lỗi vận hành và không tạo quyền.

### 8.3. Authorization theo tenant và invoice cụ thể

```ts
function authorizeInvoice(
  context: TrustedTenantContext,
  action: InvoiceAction,
  invoice: Invoice | null,
): Decision {
  const { membership, tenantId, principalId } = context;

  if (!membership.active ||
      membership.userId !== principalId ||
      membership.tenantId !== tenantId) {
    return deny("MEMBERSHIP_INVALID");
  }

  if (ROLE_ACTIONS[membership.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // invoice.list không có một invoice ID đơn lẻ;
  // điều kiện project sẽ được áp trực tiếp trong query list.
  if (action === "invoice.list") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (!invoice || invoice.tenantId !== tenantId) {
    return deny("INVOICE_TENANT_MISMATCH");
  }
  if (!membership.projectIds.includes(invoice.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (action === "invoice.approve") {
    if (invoice.status !== "submitted") {
      return deny("INVOICE_NOT_SUBMITTED");
    }
    if (invoice.createdByUserId === principalId) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
  }

  // Export có thể yêu cầu purpose/MFA/field-level checks bổ sung
  // trong policy thực; ở đây không giả định đã được xử lý.
  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Đây là policy ngắn để minh họa kiểm tra tenant/project/action. Với export, cần kiểm tra thêm điều kiện của `invoice.export` trước khi thực thi; không dùng kết quả minh họa như một engine production hoàn chỉnh.

### 8.4. PEP đọc một invoice an toàn

```ts
async function readInvoiceEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const ctx = await resolveTenantContext({
      principalId: principal.id,
      requestedTenantId: request.params.tenantId,
    });
    if (!ctx) return forbidden();

    // Query bắt buộc giới hạn tenant từ ctx ĐÃ XÁC MINH.
    const invoice = await invoiceRepository.findOneScoped({
      tenantId: ctx.tenantId,
      invoiceId: request.params.invoiceId,
    });
    if (!invoice) return notFound();

    const decision = authorizeInvoice(ctx, "invoice.read", invoice);
    if (decision.effect !== "ALLOW") return forbidden();

    // DTO chỉ gồm field mà chính sách đọc/field-level cho phép.
    const response = await buildAuthorizedInvoiceView(ctx, invoice);
    await writeMandatoryInvoiceReadAudit({
      actorId: principal.id,
      tenantId: ctx.tenantId,
      invoiceId: invoice.id,
      action: "invoice.read",
    });
    return ok(response);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Lỗi không biến thành PERMIT.
  }
}
```

Hợp đồng `findOneScoped` phải được **kiểm tra bằng integration test**, không chỉ tin tên hàm. Một triển khai sai như `findById(invoiceId)` rồi bỏ qua tenant có thể làm policy nhận một row ngoài scope trước khi phát response. Dù PDP sau đó có thể Deny, việc tải nhầm dữ liệu còn gây rủi ro log/side effect. Nên ưu tiên scoped query ngay từ lớp truy vấn dữ liệu.

### 8.5. Query danh sách không nạp rồi lọc trên client

```ts
async function listInvoicesEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const ctx = await resolveTenantContext({
      principalId: principal.id,
      requestedTenantId: request.params.tenantId,
    });
    if (!ctx) return forbidden();

    const decision = authorizeInvoice(ctx, "invoice.list", null);
    if (decision.effect !== "ALLOW") return forbidden();

    const pageSize = parseBoundedPageSize(request.query.pageSize);
    if (pageSize === null) return badRequest();

    // Repository phải lọc tenant VÀ project trước LIMIT/count.
    const data = await invoiceRepository.listScoped({
      tenantId: ctx.tenantId,
      projectIds: ctx.membership.projectIds,
      limit: pageSize,
    });

    // Chỉ chọn field mà actor được phép đọc/hiển thị.
    return ok(await buildAuthorizedInvoiceList(ctx, data));
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

Đây là **pseudocode**: các helper authentication, membership, repository, DTO và audit cần triển khai. Với list production, còn phải kiểm tra filter/cursor/sort/caching và chính sách riêng cho từng trường. `invoice.list` không tự cho phép xem mọi invoice nếu project scope chỉ là một phần tenant.

## 9. Cập nhật trong transaction: không dùng Permit cũ vô điều kiện

Một request approve có thể được Permit tại T1, nhưng invoice chuyển trạng thái hoặc membership bị thu hồi trước T2 khi cập nhật.

```text
T1: User có approver role ở tenant A/P-10.
T2: Admin thu hồi role hoặc invoice chuyển sang approved.
T3: Handler ghi UPDATE không điều kiện dựa trên quyết định tại T1.
```

Đây là rủi ro **time-of-check to time-of-use (TOCTOU)**. Đối với action ghi, cần bảo đảm trạng thái và quyền phù hợp theo mốc nhất quán của ứng dụng:

- Nạp invoice **đúng tenant** trong transaction.
- Kiểm tra role/project/action của actor bằng dữ liệu quyền nhất quán.
- Kiểm tra hóa đơn đang `submitted`, actor không tự approve và có hạn mức.
- Dùng `UPDATE ... WHERE tenant_id = ... AND version = ... AND status = ...`, xác nhận số row thay đổi.
- Khi row count 0, xử lý conflict/deny, không ghi audit thành công.
- Nếu quan hệ membership/role có thể đổi đồng thời, dùng khóa/version/check lại phù hợp, không chỉ dựa vào version invoice.
- Ghi audit/outbox bắt buộc cùng transaction, để rollback không tạo bằng chứng thành công giả.

```ts
// Pseudocode: transaction thực và cơ chế khóa phụ thuộc DB/ORM.
async function approveInvoiceEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    return await db.transaction(async (tx) => {
      const ctx = await resolveTenantContextForUpdate(tx, {
        principalId: principal.id,
        requestedTenantId: request.params.tenantId,
      });
      if (!ctx) return forbidden();

      const invoice = await tx.invoices.findScopedForUpdate({
        tenantId: ctx.tenantId,
        invoiceId: request.params.invoiceId,
      });
      if (!invoice) return notFound();

      const decision = authorizeInvoice(ctx, "invoice.approve", invoice);
      if (decision.effect !== "ALLOW") return forbidden();

      // Ngoài policy ví dụ, production kiểm tra approval limits,
      // SoD đầy đủ và các nghĩa vụ theo tenant.
      const changed = await tx.invoices.approveConditionally({
        tenantId: ctx.tenantId,
        id: invoice.id,
        projectId: invoice.projectId,
        expectedStatus: "submitted",
        expectedVersion: invoice.version,
        approvedBy: principal.id,
      });
      if (changed !== 1) throw new Error("INVOICE_STATE_CONFLICT");

      await tx.audit.insert({
        actorId: principal.id,
        tenantId: ctx.tenantId,
        invoiceId: invoice.id,
        action: "invoice.approve",
        result: "SUCCESS",
      });
      await tx.outbox.insert({
        type: "invoice.approved",
        tenantId: ctx.tenantId,
        invoiceId: invoice.id,
      });

      return ok({ invoiceId: invoice.id });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

**Giới hạn:** các helper như `resolveTenantContextForUpdate`, `findScopedForUpdate`, `approveConditionally` phải được triển khai sao cho tenant context và membership được xác minh **trong cùng giao dịch** với cập nhật hoặc theo một chiến lược nhất quán được định nghĩa. Tài khoản service của database cũng cần quyền tối thiểu. Không tự tin rằng transaction mặc định của một ORM luôn đủ để xử lý mọi lần revoke đồng thời.

Một hệ thống có thể chọn trả `409 Conflict` cho trường hợp version/state không còn khớp, thay vì `503` như pseudocode đơn giản; kết quả quan trọng là **không commit một thao tác trái quyền**.

## 10. Row-Level Security (RLS) là lớp bổ sung, không thay thế PEP

Một số database như PostgreSQL hỗ trợ **Row-Level Security** để áp bộ lọc dữ liệu ở cấp bảng. Với nhiều tenant chung schema, RLS có thể giúp ngăn một truy vấn ứng dụng quên `WHERE tenant_id = ...` trả dữ liệu ngoài tenant.

Mô tả SQL minh họa:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

-- Vai trò DB dùng bởi ứng dụng phải không có BYPASSRLS,
-- không phải superuser, và được thiết kế phù hợp với FORCE RLS.
CREATE POLICY invoice_tenant_scope ON invoices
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

`USING` giới hạn các row có thể nhìn thấy/sửa/xóa theo policy; `WITH CHECK` kiểm soát row mới hoặc row sau cập nhật. Nếu `app.tenant_id` thiếu, biểu thức so sánh với `NULL` không Permit row nào theo SQL three-valued logic. Cần kiểm tra kỹ hành vi cho mọi loại lệnh, policy khác và phiên bản DB đang sử dụng.

**Điểm cực kỳ quan trọng:** `current_setting('app.tenant_id')` **không phải nguồn xác thực**. Nếu app cho client tự truyền tenant ID vào biến session DB mà không kiểm tra membership, RLS chỉ lặp lại một tenant context **giả mạo**.

### Connection pool và biến session

Cách thực thi thường là:

1. Xác thực principal.
2. Xác minh tenant context.
3. Mở transaction.
4. Gán tenant vào connection **chỉ cho transaction đó**.
5. Thực thi query và commit/rollback.

Ví dụ PostgreSQL:

```sql
BEGIN;

-- Chỉ thực thi sau khi tenant context đã được xác minh.
SELECT set_config('app.tenant_id', :trustedTenantId, true);

SELECT id, total_minor
FROM invoices
WHERE id = :invoiceId;

COMMIT;
```

Tham số `true` trong `set_config` yêu cầu phạm vi local của transaction. Trong pool, **mọi query phụ thuộc RLS phải chạy trên đúng connection/transaction đã đặt context**; không gán biến trên một connection rồi query bằng connection khác.

Tránh:

- Dùng `SET` cấp session rồi trả connection vào pool mà không reset, khiến request tenant B hưởng context tenant A.
- Cho app role có `BYPASSRLS`, hoặc chạy bằng superuser, khiến policy bị bỏ qua.
- Dùng owner của bảng mà không hiểu ngoại lệ RLS; `FORCE ROW LEVEL SECURITY` có tác động tới owner nhưng không vượt được superuser/BYPASSRLS.
- Tự tin rằng RLS tenant-only tự xử lý RBAC, project membership, field-level authorization hoặc `invoice.approve`.
- Bật policy trên bảng invoices nhưng quên bảng phụ, materialized view, search index, export job hoặc chức năng chạy quyền cao.

Nếu ứng dụng cần worker quản trị đa tenant, thiết kế **service privilege** được kiểm soát và audit rõ ràng; không vì tiện lợi mà cho mọi API dùng chung một tài khoản database bypass toàn bộ RLS.

## 11. ORM và repository phải có hợp đồng scoped query

ORM giúp thao tác SQL thuận tiện nhưng **không tự thêm tenant guard ở mọi query**.

Ví dụ giả định:

```ts
// Không đủ:
const invoice = await db.invoice.findUnique({
  where: { id: request.params.invoiceId },
});

// Có tenant guard:
const invoice = await db.invoice.findFirst({
  where: {
    id: request.params.invoiceId,
    tenantId: trustedContext.tenantId,
  },
});
```

Các method chỉ là **mã minh họa kiểu ORM**, cú pháp phụ thuộc schema/index và thư viện. Nếu DB có unique constraint trên `(tenantId, id)`, có thể dùng composite key để làm truy vấn rõ ràng hơn.

### Cạm bẫy ORM cần kiểm tra

| Kiểu thao tác | Vấn đề | Yêu cầu bảo vệ |
| --- | --- | --- |
| `findUnique({id})` | Bỏ tenant | Tenant predicate hoặc composite key |
| `include: { project: true }` | Quan hệ/project không ràng tenant | Constraint quan hệ và query kiểm tra scope |
| `update({id})` | Có thể ghi row ngoài tenant | Conditional update theo tenant/action/state/version |
| `deleteMany({status})` | Có thể xóa mọi tenant | Tenant + object scope + action policy |
| `count()` | Lộ thống kê toàn hệ thống | Cùng scope với danh sách |
| `groupBy()` | Lộ tổng hợp hoặc nhóm ngoài quyền | Tenant, object/field-level và aggregate policy |
| Raw SQL | Query phụ quên filter | Parameterized, kiểm soát PR/review/test |
| Batch/N+1 loader | Trộn dữ liệu tenant qua cache | Scope key và per-resource authz |
| Background migration | Chạy quyền cao ngoài luồng API | Giới hạn tác vụ, audit, kiểm tra target tenants |

Một wrapper kiểu `tenantRepository(ctx)` có thể giúp truyền tenant bắt buộc vào mọi thao tác, nhưng nếu một service vẫn gọi được `db.invoice.findMany()` trực tiếp, wrapper chưa phải ranh giới bắt buộc. Kết hợp review, static checks, database policy và integration tests.

## 12. Search, cache, analytics, file và background job

Tenant data query không chỉ nằm trong relational database.

### Search engine / index

Một query tìm kiếm theo từ khóa có thể trả kết quả của nhiều tenant nếu index dùng chung. Query phải có **filter tenant đã xác minh**, rồi tiếp tục lọc quyền theo project/owner/classification trên các document phù hợp.

Các snippet, highlights, facets và số lượt match cũng là dữ liệu có thể tiết lộ thông tin. Nếu chỉ lọc sau khi lấy top 20 từ toàn bộ index, pagination/ranking có thể sai và còn lộ metadata ngoài quyền.

### Cache

Ví dụ key không an toàn:

```text
invoice:INV-17
```

Nếu `INV-17` chỉ unique trong tenant, cache có thể trả hóa đơn A cho B. Ngay cả khi global ID unique, cache DTO quyền cao có thể trả dữ liệu vượt field permission.

Thiết kế key/chiến lược cache phải bao gồm **tenant, resource, action và những thuộc tính ảnh hưởng tới tập dữ liệu**. Hoặc chỉ cache dữ liệu gốc trong vùng server tin cậy và **luôn kiểm tra authorization, projection** trước khi phát. Không đưa shared cache tenant-mixed ra đường trả API không được bảo vệ.

### Background job và service account

Job `exportInvoices` có thể chạy vài phút sau khi user gửi yêu cầu:

```json
{
  "jobId": "job-501",
  "tenantId": "tenant-A",
  "requestedBy": "user-lan",
  "action": "invoice.export",
  "projectIds": ["P-10"]
}
```

Payload queue là dữ liệu **cần xác minh**, không tự mang quyền. Worker cần:

- Xác thực nguồn job và ràng buộc vào tenant/actor/ủy quyền phù hợp.
- Kiểm tra quyền export còn hiệu lực tại mốc được policy yêu cầu.
- Không dùng service account toàn quyền để bỏ qua ranh giới tenant.
- Áp tenant guard trên **mọi query**, cả khi chia nhỏ batch.
- Lọc từng invoice và field, hoàn tất nghĩa vụ audit/watermark trước khi phát file.
- Bảo vệ URL tải, object storage key, retention và xóa file.
- Ghi lại actor trực tiếp (service) và delegated subject khi cần truy vết.

### Analytics và dữ liệu dẫn xuất

Một dashboard có `SUM(total_minor)` theo ngày có thể được tổng hợp bằng pipeline toàn hệ thống. Nếu endpoint quên tenant filter khi đọc bảng aggregate, user A có thể xem doanh thu B dù API invoices gốc đã an toàn.

Cần giữ **tenant dimension và provenance** xuyên ETL, materialized views, event stream và dashboard, hoặc thiết kế các aggregate cross-tenant có chính sách công bố đặc biệt. Không mặc định dữ liệu đã aggregate là không nhạy cảm.

### Object storage và signed URL

Key như `reports/INV-17.pdf` không nhất thiết chứa tenant. API cấp URL phải xác minh tenant, resource, action download và trạng thái export; storage path/metadata phải tránh collision. Link tải đã phát có thể tiếp tục hoạt động sau khi quyền bị thu hồi, cần TTL và chiến lược revocation phù hợp với rủi ro.

## 13. Cross-tenant sharing và quyền quản trị đặc biệt

Một số sản phẩm cần chia sẻ tài liệu hoặc phối hợp giữa tenant A và B. Điều đó **không có nghĩa bỏ tenant guard**.

Một ngoại lệ hợp lệ phải được mô hình hóa tường minh:

```text
tenant A owns document D-17
user in tenant B has an approved cross-tenant grant
grant applies to: document.read on D-17
grant expires at: predefined time
other actions: DENY
audit: origin tenant A + recipient tenant B
```

PEP phải kiểm tra cả **owner tenant** của resource và **grant cross-tenant cụ thể**, không dùng `OR user.isAdmin` hoặc `OR shared=true` ở cuối query khiến các điều kiện khác bị bỏ qua. Chia sẻ cross-tenant có thể đòi hỏi consent, chính sách dữ liệu, hạn dùng và giới hạn export riêng.

### Support admin và break-glass

Một nhân viên vận hành cần xử lý sự cố cho tenant B không nên đăng nhập bằng tài khoản luôn có quyền đọc toàn bộ tenant. Nếu cần truy cập hỗ trợ, dùng **action/role hỗ trợ riêng**, phê duyệt, giới hạn thời gian, xác định tenant đích, ghi lý do và audit. Khi kết thúc support, quyền cần hết hiệu lực theo chính sách.

**Break-glass** cũng phải có điều kiện và kiểm toán; không được biến lỗi membership/PDP thành “cho phép vì đây là admin”.

## 14. Mã lỗi, rò rỉ metadata và audit

Một API có thể chọn:

- `401` nếu chưa xác thực hợp lệ.
- `403` nếu user không có quyền trong tenant/action.
- `404` nếu resource không tồn tại hoặc để tránh tiết lộ tài nguyên ngoài quyền.
- `409` khi trạng thái/version không còn khớp.
- `503` hoặc lỗi vận hành khác nếu kho membership, policy engine hoặc DB không khả dụng.

Không nên để sự khác nhau giữa các mã lỗi, thời gian phản hồi hoặc nội dung message trở thành **oracle** xác nhận invoice của tenant B tồn tại. Thông báo client có thể trung tính; audit nội bộ lưu lý do chính xác khi có thể và phù hợp chính sách.

Một audit event:

```json
{
  "eventType": "AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-B",
  "action": "invoice.read",
  "resourceType": "invoice",
  "resourceId": "INV-18",
  "decision": "DENY",
  "reasonCode": "TENANT_MEMBERSHIP_NOT_GRANTED",
  "policyVersion": "tenant-isolation-v4",
  "correlationId": "req-1904"
}
```

**Selected tenant** là giá trị yêu cầu, không tự là tenant đã xác minh. Nếu tenant membership không hợp lệ, không ghi nó như `verifiedTenantId`. Tương tự, chỉ ghi resource tenant thật khi đã nạp từ nguồn đáng tin, và hạn chế đối tượng có thể xem chi tiết audit.

Không ghi token, cookie, mật khẩu, nội dung hóa đơn, số tài khoản hoặc raw query chứa dữ liệu bí mật. Audit cũng cần được phân quyền theo tenant/đối tượng và bảo vệ tính toàn vẹn.

### Cần ghi điều gì khi query sai scope?

Nên theo dõi:

- Actor thử nhiều tenant ID khác membership.
- Một request với URL tenant A nhưng resource ID thuộc B.
- JOIN hoặc repository trả row có `tenantId` khác trusted context (sự kiện nghiêm trọng).
- Search/cache/export/worker trả dữ liệu có nguồn tenant không phù hợp.
- Truy vấn thiếu tenant predicate được phát hiện bằng test, review hoặc giám sát.
- Sự kiện bypass RLS, lạm dụng service role hoặc context trong connection pool bị tái sử dụng sai.

Cần phân biệt **Deny đúng policy** và **lỗi kỹ thuật làm không thể đánh giá**; cả hai đều không được thực thi action, nhưng ý nghĩa vận hành/audit khác nhau.

## 15. Kiểm thử Tenant data query theo ma trận

Một bộ test tốt phải chứa ít nhất **hai tenant**, nhiều project, và các ID cố tình trùng nhau để phát hiện JOIN hay cache thiếu tenant guard.

Fixture:

```text
Tenant A:
  Lan = accountant, membership active, project P-10
  Mai = approver, membership active, project P-10
  INV-17 -> P-10, submitted, createdBy Lan
  INV-21 -> P-20, submitted, createdBy người khác

Tenant B:
  Bình = accountant, membership active, project P-10 (ID trùng A)
  INV-17 -> P-10, draft (ID trùng A nếu key composite)
  INV-18 -> P-30, submitted

Tenant C:
  Dũng = former member, membership inactive
  INV-31 -> P-40
```

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan đọc INV-17/A qua scoped GET | ALLOW nếu có `invoice.read` đúng scope |
| 2 | Lan đổi URL sang tenant B / INV-18 | DENY/404; không lộ dữ liệu |
| 3 | Lan gửi body `tenantId=B` trên API tenant A | Không được dùng B làm trusted tenant |
| 4 | Lan đọc INV-21/A thuộc P-20 ngoài membership | DENY dù cùng tenant |
| 5 | Bình đọc INV-17/B khi A cũng có INV-17 | Chỉ nhận invoice của B |
| 6 | Query JOIN project P-10 khi A/B có cùng ID | Không trộn project của hai tenant |
| 7 | User mất membership A nhưng JWT cũ còn claim A | Không sử dụng quyền cũ vượt hợp đồng thu hồi |
| 8 | User chọn tenant không có membership | Không cấp trusted tenant context |
| 9 | Mở hai tab tương ứng A/B | Mỗi request dùng đúng trusted context, không rò giữa tab |
| 10 | List invoices A cho Lan | Chỉ trả các project của Lan trong A |
| 11 | `COUNT(*)` invoices A cho Lan | Chỉ đếm phạm vi được cấp theo policy |
| 12 | Query dùng `OR created_by` thiếu dấu ngoặc | Test phải phát hiện row ngoài tenant |
| 13 | Nested invoice line L thuộc invoice khác | Không trả dữ liệu khi chuỗi cha sai |
| 14 | Update INV-17/A bằng user tenant B | Không sửa row A |
| 15 | Approver Mai tự approve invoice do mình tạo | DENY theo SoD (test riêng) |
| 16 | UPDATE status với version cũ | Không commit; conflict phù hợp |
| 17 | DELETE theo ID của B từ API tenant A | Không xóa hóa đơn B |
| 18 | INSERT với `tenantId=B` nhưng principal chỉ có A | Chỉ tạo đúng tenant được cho phép hoặc từ chối |
| 19 | UPSERT conflict key ngoài tenant | Không sửa row tenant khác |
| 20 | UPSERT conflict cùng tenant nhưng thiếu quyền update | Không tự sửa vì có quyền create |
| 21 | Database membership timeout | Không mặc định Permit |
| 22 | PDP trả `NOT_APPLICABLE`/`INDETERMINATE` | Không thực thi |
| 23 | RLS thiếu `app.tenant_id` | Không trả row theo policy đã định |
| 24 | Pool tái sử dụng connection sau request A cho B | Không lộ context A sang B |
| 25 | App DB role có bypass RLS ngoài ý định | Test/cấu hình phải phát hiện và loại bỏ |
| 26 | Search index chung cho A/B | Chỉ trả kết quả, count, snippet trong quyền |
| 27 | Cache dùng cùng invoice ID ở A/B | Không lẫn payload hai tenant |
| 28 | Export job có payload tenant B giả | Worker xác minh lại phạm vi/ủy quyền |
| 29 | Job khởi tạo ở A nhưng membership bị thu hồi trước chạy | Không thực thi trái chính sách hiện hành |
| 30 | Signed URL của invoice B được xin qua actor A | Không phát URL |
| 31 | GraphQL resolver invoice và line item | Tenant/object scope ở mọi cấp |
| 32 | SQL raw query trong một route admin | Không bỏ tenant guard trừ khi có policy quản trị riêng |
| 33 | Audit insert thất bại khi approve | Không commit thao tác nếu audit là obligation bắt buộc |
| 34 | Bulk export gồm invoice A hợp lệ và B ngoài quyền | Không xuất B; contract partial/all-or-nothing rõ |
| 35 | Khi soft delete invoice, query thiếu `deleted_at` | Không trả dữ liệu đã xóa trái policy |
| 36 | Resource chuyển dự án/tenant giữa check và commit | Không dùng scope cũ trái yêu cầu nhất quán |
| 37 | Response error chứa tên invoice B | Không tiết lộ metadata ngoài quyền |
| 38 | Tenant A và B có cùng project/invoice ID trong fixture | Query vẫn chọn đúng khóa ghép |
| 39 | Support admin chưa có grant xử lý tenant B | Không bypass tenant isolation |
| 40 | RLS policy đúng nhưng dashboard data warehouse thiếu tenant filter | Integration test phát hiện rò dữ liệu dẫn xuất |

### Pseudocode kiểm thử tích hợp

```ts
test("không đọc invoice tenant B bằng token tenant A", async () => {
  const response = await api.get("/tenants/B/invoices/INV-18")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("B-secret");
});

test("JOIN không trộn project có cùng ID ở hai tenant", async () => {
  const response = await api.get("/tenants/A/invoices/INV-17")
    .asUser("lan-tenant-A");

  expect(response.status).toBe(200);
  expect(response.body.projectName).toBe("A Project P-10");
  expect(response.body.projectName).not.toBe("B Project P-10");
});

test("không sửa invoice B khi UPDATE gửi từ tenant A", async () => {
  const before = await invoices.snapshot("B", "INV-17");
  const response = await api.patch("/tenants/A/invoices/INV-17")
    .asUser("lan-tenant-A")
    .withBody({ id: "INV-17", tenantId: "B", status: "approved" });

  // Request có thể bị từ chối vì input/status/action;
  // điều quan trọng là invoice B không bị thay đổi.
  expect(await invoices.snapshot("B", "INV-17")).toEqual(before);
  expect(response.body).not.toContain("B-secret");
});

test("request tenant B không kế thừa RLS context tenant A", async () => {
  await api.get("/tenants/A/invoices/INV-17").asUser("lan-tenant-A");
  const response = await api.get("/tenants/B/invoices/INV-17")
    .asUser("binh-tenant-B");

  expect(response.status).toBe(200);
  expect(response.body.tenantId).toBe("B");
});
```

Đây là pseudocode; helper/fixture phải điều chỉnh theo framework. Các ca test nên xác minh **response, database, cache, search, outbox, file export và audit**, không chỉ HTTP status. Với một hành động bị Deny, đảm bảo không có tác động phụ được thực hiện trước khi policy kiểm tra.

## 16. Bài tập tình huống

Một nền tảng quản lý đơn hàng B2B dùng chung bảng:

```text
tenants(id)
projects(tenant_id, id)
orders(tenant_id, id, project_id, owner_user_id, status)
order_lines(tenant_id, id, order_id, amount_minor)
project_memberships(tenant_id, project_id, user_id, role, active)
```

Quy tắc:

- Member chỉ xem được order thuộc project mình tham gia trong tenant active.
- `order.update` đòi role editor và order đang `draft`.
- `order.approve` đòi role approver, order đang `submitted`, không tự duyệt.
- `order.export` là action riêng, chỉ cho phép tập order/field được cấp và có audit.
- Không route, GraphQL, job hay cache nào được đưa dữ liệu vượt tenant.
- Khi thiếu dữ liệu membership/policy, hệ thống không thực thi.

Dữ liệu:

| Người/tài nguyên | Phạm vi |
| --- | --- |
| An | Editor tenant A, dự án P-1 |
| Bình | Approver tenant A, dự án P-1 |
| Chi | Viewer tenant B, dự án P-1 |
| O-10 | Order tenant A/P-1, draft, owner An |
| O-20 | Order tenant A/P-2, submitted |
| O-30 | Order tenant B/P-1, submitted |
| L-10 | Line của O-10/A |
| L-30 | Line của O-30/B |

**Hãy quyết định kết quả:**

| Yêu cầu | Kỳ vọng |
| --- | --- |
| An đọc O-10/A | **ALLOW** nếu mọi điều kiện còn lại đúng |
| An đọc O-20/A dù không thuộc P-2 | **DENY** |
| An dùng URL tenant A nhưng line ID L-30/B | **Không trả L-30** |
| An cập nhật O-10/A khi đang draft | **ALLOW** nếu action update hợp lệ |
| An dùng update để tự đổi order thành approved | **DENY**, action approve là riêng |
| Bình approve O-10 khi chỉ đang draft | **DENY**, sai trạng thái |
| Bình approve một order submitted của mình | **DENY** do SoD |
| Chi dùng role B đọc O-10 tenant A | **DENY**, cross-tenant |
| Query JOIN line chỉ theo `order_id`, bỏ `tenant_id` | **Nguy cơ trộn dữ liệu**, phải sửa JOIN |
| API count order toàn A cho An | Không được đếm project ngoài quyền |
| Worker xuất O-10/A kèm L-30/B | **Không xuất line tenant B** |
| Client tự gửi `tenantId=B` để tạo order mới ở B | Không được tạo ngoài phạm vi |
| Membership service lỗi trong lúc duyệt | **Không approve**, xử lý fail closed |
| Cache dùng key `order:O-10` chung A/B | Có nguy cơ rò; phải ràng buộc tenant/permission |

### Bài luyện tập SQL

Viết truy vấn trả **các line của một order cụ thể** với đầu vào:

```text
:trustedTenantId, :verifiedActorId, :orderId
```

Điều kiện: order thuộc tenant đó, actor có membership active trong project của order, line thực sự thuộc order, order chưa bị xóa. Một phương án:

```sql
SELECT l.id, l.amount_minor, l.order_id
FROM order_lines AS l
JOIN orders AS o
  ON o.id = l.order_id
 AND o.tenant_id = l.tenant_id
JOIN project_memberships AS m
  ON m.tenant_id = o.tenant_id
 AND m.project_id = o.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE o.tenant_id = :trustedTenantId
  AND o.id = :orderId
  AND o.deleted_at IS NULL;
```

Giả sử bảng `orders` có `deleted_at`; nếu schema thực khác, dùng cột/trạng thái soft-delete tương ứng. Đây **mới là bước giới hạn tenant, project và quan hệ line–order**. Nếu role/ACL/ABAC giới hạn action `order.line.read`, tiếp tục bổ sung hoặc thực thi quyết định trước khi trả dữ liệu. Không coi truy vấn SQL là toàn bộ authorization.

## Ghi nhớ

**Tenant data query** phải giữ ranh giới tenant từ lúc xác minh principal/membership, tạo **trusted tenant context**, cho đến lúc truy vấn SQL/ORM, JOIN, list/count, UPDATE/DELETE/UPSERT, tạo job, export, cache và trả response. Điều kiện `tenant_id` phải đến từ server đã xác minh và gắn với **từng bảng, đường quan hệ và tập tài nguyên thực**, không chỉ giá trị tenant do URL/body/header cung cấp. Tenant isolation là **điều kiện cần**, không thay thế RBAC, ABAC và quyền theo đối tượng. Có thể bổ sung composite keys, foreign keys, RLS, scoped repository, transaction/version và audit để giảm lỗi, nhưng mỗi lớp phải được cấu hình và kiểm thử đúng. Khi dữ liệu quyền thiếu hoặc không thể đánh giá, hãy **deny by default / fail closed**; không một lỗi hay truy vấn thiếu scope nào được trở thành Permit.
