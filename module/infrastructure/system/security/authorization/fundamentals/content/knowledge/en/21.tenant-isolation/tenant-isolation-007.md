# Platform admin: quản trị nền tảng mà vẫn bảo toàn tenant isolation

Một hệ thống SaaS phục vụ các công ty `T1`, `T2` và `T3`. Nhân viên vận hành của nhà cung cấp có role `platform_admin` để giám sát sự cố, chỉnh quota hoặc tạm ngưng tenant. Nhưng liệu người đó có được tự mở hợp đồng, xem báo cáo lương hoặc sửa tài liệu riêng tư của cả ba khách hàng?

**Không nên mặc định như vậy.** Quyền **quản trị nền tảng** và quyền **truy cập dữ liệu từng tenant** là hai phạm vi khác nhau. Nếu một role `platform_admin` được triển khai thành `bypass all tenant checks`, cách ly tenant có thể sụp đổ tại đúng tài khoản có đặc quyền lớn nhất.

Bài **Platform admin** thuộc chương **Tenant isolation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung vận dụng mô hình **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, kết hợp RBAC, ABAC và quyền cấp đối tượng/tenant, thực thi tại server, quản trị policy, audit và kiểm thử lỗ hổng truy cập.

> **Thông điệp cốt lõi:** Platform admin quản lý những **chức năng nền tảng được cấp tường minh**, không đương nhiên có quyền đọc hoặc ghi mọi **tài nguyên của khách hàng**. Khi phải hỗ trợ một tenant, hãy dùng một nhánh cấp quyền có mục đích, tài nguyên, thời hạn, phê duyệt và kiểm toán rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **platform control plane**, **tenant control plane** và **tenant data plane**.
2. Xây dựng permission cho các chức năng platform admin theo **least privilege**, không dùng role superuser làm mặc định.
3. Giải thích cơ chế **support access** có phạm vi, **just-in-time grant**, tách người phê duyệt và **break-glass** có kiểm soát.
4. Áp dụng chính sách **RBAC + ABAC + resource scope** khi platform actor truy cập một tenant cụ thể.
5. Thiết kế SQL/TypeScript và API PEP, giới hạn RLS, cache, version, TOCTOU và audit.
6. Kiểm thử truy cập xuyên tenant qua API, GraphQL, search, bulk, worker, export, log và tài nguyên dẫn xuất.

## 2. Platform admin là ai?

**Platform admin** là chủ thể được giao một số công việc trên phạm vi nền tảng: quản lý trạng thái tenant, vận hành hạ tầng, phân phối policy bảo mật hoặc hỗ trợ khách hàng. Đây là **vai trò công việc**, không phải một cờ bật khả năng thực hiện mọi action.

### 2.1. Phân biệt control plane và data plane

| Phạm vi | Tài nguyên ví dụ | Action thường gặp |
| --- | --- | --- |
| **Platform control plane** | Danh mục tenant, quota, trạng thái kích hoạt, policy version | Liệt kê metadata tenant, tạm ngưng tenant, phát hành policy |
| **Tenant control plane** | Thành viên, vai trò, cấu hình riêng của `T1` | Tenant admin `T1` mời người và gán role trong `T1` |
| **Tenant data plane** | Hợp đồng, tài liệu, đơn hàng, bảng lương của `T1` | Người có quyền ở `T1` đọc/sửa đối tượng cụ thể |
| **Support/diagnostic plane** | Ticket, log đã giảm thiểu, bản ghi được hỗ trợ | Support operator xem dữ liệu được phê duyệt tạm thời |

Đây là phân chia **phạm vi chính sách**, không bắt buộc là các cụm máy chủ vật lý tách biệt.

Ví dụ role `platform_operator` có `platform:tenant-suspend`, cho phép thay đổi **trạng thái vận hành** của tenant `T2`. Điều đó không ngụ ý permission `document:read` hoặc `document:update` trên tài liệu của `T2`.

### 2.2. Platform admin khác tenant admin

| Chủ thể | Quyền có thể được cấp | Không được tự suy ra |
| --- | --- | --- |
| Member thường trong `T1` | Action nghiệp vụ theo role tại `T1` | Quản lý tenant hoặc truy cập `T2` |
| `tenant_admin` của `T1` | Quản lý thành viên và cấu hình được phép trong `T1` | Đọc mọi tài liệu private hoặc quản trị `T2` |
| `platform_operator` | Quản lý quota, trạng thái và health nền tảng | Xem hồ sơ khách hàng hoặc nội dung hợp đồng |
| `security_admin` | Quản trị/phát hành một số policy đã duyệt | Mặc nhiên giải mã dữ liệu từng tenant |
| `support_operator` | Xử lý ticket, có thể được xét cấp grant tạm | Tự chọn bất kỳ tenant/document nào để đọc |
| Service account | Thao tác máy–máy theo action/scope cụ thể | Superuser chỉ vì đang ở mạng nội bộ |

Một platform admin có thể **đồng thời** là member của tenant, nhưng đây là **hai quan hệ cấp quyền độc lập**. Nếu An là `platform_operator` đồng thời là `viewer` của `T1`, yêu cầu đọc document `T1` phải qua policy tenant/object phù hợp; không lấy vai trò platform làm đường tắt.

### 2.3. Một role không thay thế được quyết định cấp quyền

```text
isPlatformOperator(subject)
    -> Chủ thể có quyền NỀN cho một số action vận hành?

canReadTenantDocument(subject, document)
    -> Chủ thể có permission đọc tài liệu CỤ THỂ này?

Không mặc định:
isPlatformOperator(subject) => canReadTenantDocument(subject, mọi document)
```

**Authentication** chứng minh caller là ai. **Authorization** mới kết luận caller được thực hiện action cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện hành.

## 3. Những bất biến của tenant isolation

Tenant isolation nghĩa là quyền của `T1` không thể bị dùng để truy cập dữ liệu `T2`, **trừ khi** hệ thống có một luồng cross-tenant được thiết kế và phê duyệt rõ ràng. Điều này phải đúng với người dùng, admin, service account, job và mọi đường dữ liệu.

```mermaid
flowchart TD
    U[Member T1] --> T[PEP tenant API]
    T --> PDP[PDP: subject action resource context]
    PDP --> R1[(Dữ liệu T1)]
    PDP -.->|Không có grant| R2[(Dữ liệu T2)]
    A[Platform operator] --> CP[Control plane]
    CP --> M[(Metadata và trạng thái tenant)]
    CP -.->|Không mặc định có quyền| R1
    S[Support operator] --> G[Grant hỗ trợ được phê duyệt]
    G --> PDP
```

### 3.1. Bốn điều kiện thiết kế

1. **Tenant thực của tài nguyên phải được server xác minh:** ví dụ `document.tenantId` được đọc từ repository, không dùng header `X-Tenant-Id` tự khai làm bằng chứng quyền.
2. **Grant có action và scope:** permission tại `T1` không áp sang `T2`; permission platform chỉ áp dụng với chức năng control plane đã định.
3. **Không gộp action khác rủi ro:** `platform:tenant-list`, `platform:tenant-suspend`, `platform:policy-publish` và `tenant:document-read-support` cần tách.
4. **Mọi entry point thực thi cùng ranh giới:** REST, GraphQL, RPC, export, cache, search, worker, truy vấn hỗ trợ và log.

### 3.2. Metadata cũng không mặc nhiên công khai

Control plane có thể chứa tên tổ chức, địa chỉ liên hệ, gói dịch vụ hoặc thông tin bảo mật. Permission `platform:tenant-list` nên chỉ trả **metadata đã được lọc theo field**, không tự mở quyền xem audit bí mật, thông tin thanh toán chi tiết hoặc payload dữ liệu của khách hàng.

### 3.3. Tenant filter cần đi cùng object authorization

```sql
-- SAI cho endpoint cần cách ly tenant: chỉ lọc theo ID.
SELECT * FROM documents WHERE id = :document_id;

-- TỐT HƠN: truy vấn theo tenant đã được server xác minh.
SELECT id, tenant_id, title, status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id;
```

Truy vấn thứ hai là một **lớp phòng vệ**, chưa phải đủ: server vẫn phải chứng minh actor được đọc **chính document** đó. Nếu `verified_tenant_id` thực ra đến từ client tùy ý, phép lọc SQL không tạo ra authorization đúng.

## 4. Thiết kế permission cho platform admin

Định nghĩa permission theo action cụ thể, không dùng wildcard `*:*` không kiểm soát:

| Permission | Cho phép làm gì? | Điều kiện hoặc giới hạn |
| --- | --- | --- |
| `platform:tenant-list` | Xem metadata tenant đã được phép | Field filtering, audit |
| `platform:tenant-suspend` | Tạm ngưng tenant trong control plane | MFA mới, approval độc lập, thay đổi có điều kiện |
| `platform:policy-publish` | Phát hành policy có thẩm quyền | Review, separation of duties, version |
| `platform:health-read` | Xem health của dịch vụ | Không lộ payload/secret khách hàng |
| `tenant:document-read-support` | Đọc document cụ thể theo ticket | Grant theo tenant/document, expiry, approval |
| `tenant:document-update-support` | Ghi một số trường phục vụ hỗ trợ, nếu có | Action riêng, field authorization và phê duyệt mạnh hơn |
| `platform:emergency-activate` | Bật luồng ứng cứu đã được quản trị | Định danh mạnh, thời hạn, cảnh báo và hậu kiểm |

Một role map minh họa:

```text
platform_operator:
  platform:tenant-list
  platform:tenant-suspend
  platform:health-read

security_admin:
  platform:policy-publish
  platform:health-read

support_operator:
  platform:health-read
  tenant:document-read-support   (quyền nền, chưa phải permit đọc)
```

### 4.1. Phép OR có thể mở đường bypass

```ts
// KHÔNG AN TOÀN: platform role bỏ qua mọi ranh giới tenant.
if (actor.isPlatformAdmin || actor.tenantId === document.tenantId) {
  return "ALLOW";
}

// Đúng hơn: mỗi action được áp một nhánh policy tường minh:
// - Tenant API: tenant membership + object/field permission.
// - Platform API: platform permission + target + context.
// - Support API: support permission + approved scoped grant
//                + resource/classification + context.
```

Không cho một nhánh `ALLOW` vô điều kiện lấn át các rào cấm bắt buộc như sai tenant, dữ liệu `restricted` hoặc approval đã thu hồi.

## 5. Khi nào cần truy cập dữ liệu tenant để hỗ trợ?

Một số tình huống: xử lý lỗi trên một tài liệu cụ thể, điều tra sự cố có căn cứ, khôi phục dịch vụ theo quy trình, hoặc hỗ trợ khách hàng thực hiện thao tác khó. Các tình huống đó không biện minh cho quyền đọc toàn tenant **thường trực**.

### 5.1. Grant just-in-time có phạm vi cụ thể

Ví dụ Bình là `support_operator` của nhà cung cấp. Khách hàng `T1` mở ticket `SUP-2042` về tài liệu `DOC-42`.

1. **Xác định ticket và căn cứ:** mô tả mục đích, không lưu bí mật không cần thiết.
2. **Giới hạn phạm vi:** `actorId=usr_binh`, `tenantId=T1`, `documentId=DOC-42`, action `tenant:document-read-support`.
3. **Phê duyệt:** người phê duyệt có thẩm quyền, độc lập với người yêu cầu khi policy đòi hỏi; xử lý consent/hợp đồng nếu áp dụng.
4. **Cấp grant ngắn hạn:** thời điểm bắt đầu/hết hạn, ticket, approver, version và trạng thái.
5. **Đánh giá lại mỗi request:** account, role, grant, tenant/document, classification, MFA và policy hiện hành.
6. **Audit và giám sát:** ai truy cập, vì sao, tài nguyên nào, kết quả nào.
7. **Thu hồi:** khi ticket kết thúc, hết hạn hoặc policy đổi, không còn dùng cached permit cũ.

```mermaid
flowchart TD
    T[Ticket hỗ trợ hợp lệ] --> A[Phê duyệt scope]
    A --> G[Grant actor + T1 + DOC-42 + read + expiry]
    G --> R[Yêu cầu đọc]
    R --> P[PEP và PDP kiểm tra role grant context]
    P --> Q{Permit đúng scope?}
    Q -->|Không / lỗi| X[Chặn và audit]
    Q -->|Có| D[Trả trường dữ liệu đã được phép]
    D --> L[Audit hành động]
    G --> E[Grant hết hạn hoặc thu hồi]
    E --> X
```

**Một support grant không biến nhân viên hỗ trợ thành member thông thường của tenant.** Đây là một đường cross-tenant có **ngữ nghĩa riêng**, được kiểm soát và kiểm toán riêng.

### 5.2. Impersonation phải giữ danh tính người thực hiện

Với tính năng hỗ trợ đăng nhập đại diện (*impersonation*), cần phân biệt:

- **Real actor:** nhân viên hỗ trợ thực sự gọi API.
- **Represented subject:** user khách hàng được đại diện.
- **Delegation scope:** action, tenant, resource, thời hạn, mục đích và quyền hạn.
- **Audit:** lưu cả actor gốc và tài khoản được đại diện cùng lý do.

Không chỉ thay `req.userId` bằng user ID khách hàng rồi cho mọi hệ thống tin nhân viên là user đó. Điều ấy dễ làm mất dấu vết và bỏ qua policy về MFA, quyền đối tượng hoặc SoD.

### 5.3. Break-glass phải có chính sách riêng

Trong tình huống khẩn cấp, một cơ chế **break-glass** có thể được cho phép khi luồng phê duyệt thông thường không đáp ứng. Vẫn cần danh tính mạnh, phạm vi tối thiểu, thời hạn, mục đích, cảnh báo độc lập, audit và review hậu kiểm. Không tạo nhánh `catch { return true; }` hay header `X-Superuser` làm lối tắt.

Credential ứng cứu đặc quyền cao phải được quản lý tách biệt, không đưa vào request path thường ngày; số người có quyền kích hoạt và quyền thao tác sau kích hoạt cần được giới hạn.

## 6. Mô hình SQL: tách platform role và support grant

Thay vì thêm role `platform_admin` vào bảng membership của **mọi tenant**, ta có thể dùng hai loại dữ liệu:

```sql
CREATE TABLE platform_role_assignments (
  actor_id VARCHAR(64) NOT NULL,
  platform_role VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (actor_id, platform_role)
);

CREATE TABLE tenant_support_grants (
  id VARCHAR(64) PRIMARY KEY,
  actor_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  document_id VARCHAR(64) NOT NULL,
  action VARCHAR(128) NOT NULL,
  ticket_id VARCHAR(64) NOT NULL,
  approved_by VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMP NOT NULL,
  expires_at TIMESTAMP NOT NULL,
  grant_version BIGINT NOT NULL,
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (actor_id <> approved_by)
);
```

Đây là **schema minh họa**. Production cần khóa ngoại có scope tới actor/tenant/document, giới hạn operation, người phê duyệt thực sự có thẩm quyền, kiểm tra thời gian và transaction/audit. Ràng buộc `actor_id <> approved_by` thể hiện một phần SoD, không chứng minh approver hợp lệ.

### 6.1. Ví dụ grant có giới hạn

```json
{
  "id": "SG-52",
  "actorId": "usr_binh",
  "tenantId": "T1",
  "documentId": "DOC-42",
  "action": "tenant:document-read-support",
  "ticketId": "SUP-2042",
  "approvedBy": "usr_an",
  "state": "ACTIVE",
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-28T03:15:00Z",
  "grantVersion": 4
}
```

Không dùng `{"isPlatformAdmin":true,"canAccessAllTenants":true}` để thay thế. Grant trên **DOC-42 của T1** không cấp quyền trên DOC-99 cùng tenant, không cấp quyền đọc T2 và không tự cấp quyền sửa hoặc export.

### 6.2. Row-Level Security là lớp phòng vệ bổ sung

Một hệ thống dùng PostgreSQL có thể áp **Row-Level Security (RLS)** để lọc tenant:

```sql
-- Ví dụ tenant_id là text/varchar và app_tenant_api là DB role riêng.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy ON documents
  FOR ALL TO app_tenant_api
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

Ứng dụng phải đặt `app.tenant_id` từ **tenant đã được server xác minh** trong transaction/connection được kiểm soát, không nối trực tiếp từ URL. Nếu setting thiếu, so sánh với `NULL` không tạo permit. RLS vẫn **không tự** kiểm tra user có permission đọc document hay không.

Đặc biệt, DB superuser hoặc role có `BYPASSRLS` có thể bỏ qua RLS; `FORCE ROW LEVEL SECURITY` ảnh hưởng table owner nhưng **không làm superuser/BYPASSRLS bị ràng buộc**. Không dùng tài khoản bypass RLS cho request API thường hoặc luồng support. Credential migration/bảo trì cần tách biệt.

Một session setting của database cũng không tự là chứng cứ mật mã. Nếu có SQL injection hoặc người gọi được chạy SQL tùy ý, họ có thể thay đổi setting. RLS chỉ là **một lớp phòng vệ**, không thay thế authentication, authorization và chống injection.

## 7. TypeScript: quyết định quyền platform và quyền support tách biệt

Ví dụ sau minh họa bốn action:

- `platform:tenant-list`: chỉ cho xem metadata nền tảng.
- `platform:tenant-suspend`: tạm ngưng tenant với MFA và approval độc lập.
- `platform:policy-publish`: phát hành policy với approval và MFA.
- `tenant:document-read-support`: chỉ được đọc **đúng document có support grant**, không được sửa hoặc export.

### 7.1. Kiểu dữ liệu và permission nền

```ts
type Action =
  | "platform:tenant-list"
  | "platform:tenant-suspend"
  | "platform:policy-publish"
  | "tenant:document-read-support";

type PlatformRole =
  | "platform_operator"
  | "security_admin"
  | "support_operator";

const ROLE_PERMISSIONS: Readonly<Record<PlatformRole, readonly Action[]>> = {
  platform_operator: ["platform:tenant-list", "platform:tenant-suspend"],
  security_admin: ["platform:policy-publish"],
  support_operator: ["tenant:document-read-support"],
};

type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  platformRoles: readonly PlatformRole[];
  verifiedMfaAtMs: number | null;
}>;

type Resource =
  | Readonly<{ kind: "platform"; id: "platform" }>
  | Readonly<{ kind: "tenant"; tenantId: string; state: "active" | "suspended" }>
  | Readonly<{
      kind: "document";
      tenantId: string;
      documentId: string;
      status: "draft" | "published" | "archived";
      classification: "standard" | "restricted";
    }>;

type SupportGrant = Readonly<{
  id: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  action: "tenant:document-read-support";
  ticketId: string;
  approvedBy: string;
  state: "ACTIVE" | "REVOKED";
  validFromMs: number;
  expiresAtMs: number;
}>;

type ChangeApproval = Readonly<{
  actorId: string;
  action: "platform:tenant-suspend" | "platform:policy-publish";
  scopeId: string; // tenantId hoặc "platform".
  approvedBy: string;
  state: "APPROVED" | "REVOKED";
  expiresAtMs: number;
}>;

type Context = Readonly<{
  nowMs: number; // Đồng hồ server.
  supportTicketValid: boolean; // Đã xác minh từ hệ thống ticket.
}>;

type Decision =
  | { effect: "PERMIT"; basis: "platform-role" | "approved-change" | "support-grant" }
  | { effect: "DENY"; reason: string };

function freshMfa(atMs: number | null, nowMs: number, maxAgeMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs && nowMs - atMs <= maxAgeMs;
}
```

`Actor` phải đến từ IAM/session đã xác minh, `Resource` từ repository, `SupportGrant` và `ChangeApproval` từ kho quản lý có thẩm quyền. **TypeScript type không tự kiểm chứng dữ liệu ở runtime.** Nếu parser, database hoặc cache trả giá trị sai, cần chặn trước khi gọi policy.

### 7.2. Hàm quyết định: role nền + grant có scope + context

```ts
function authorizePlatformRequest(
  actor: Actor | null,
  action: Action,
  resource: Resource,
  context: Context,
  grant: SupportGrant | null = null,
  approval: ChangeApproval | null = null,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!actor?.authenticated || !actor.active || !Number.isFinite(now)) {
    return deny("INVALID_ACTOR_OR_CLOCK");
  }
  const hasRolePermission = actor.platformRoles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!hasRolePermission) return deny("PLATFORM_ACTION_NOT_GRANTED");

  // Chỉ cho phép liệt kê metadata, không suy ra quyền đọc tenant data.
  if (action === "platform:tenant-list") {
    if (resource.kind !== "platform") return deny("RESOURCE_TYPE_MISMATCH");
    return { effect: "PERMIT", basis: "platform-role" };
  }

  // Support: phải có grant riêng, đúng actor, tenant, document, action,
  // ticket có hiệu lực, approval độc lập và thời gian hiện hành.
  if (action === "tenant:document-read-support") {
    if (resource.kind !== "document") return deny("RESOURCE_TYPE_MISMATCH");
    if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_DATA_NEEDS_SEPARATE_POLICY");
    }
    if (!grant || !context.supportTicketValid ||
        grant.state !== "ACTIVE" || !grant.ticketId ||
        grant.actorId !== actor.id || grant.approvedBy === actor.id ||
        grant.tenantId !== resource.tenantId ||
        grant.documentId !== resource.documentId ||
        grant.action !== action ||
        !Number.isFinite(grant.validFromMs) ||
        !Number.isFinite(grant.expiresAtMs) ||
        now < grant.validFromMs || now >= grant.expiresAtMs) {
      return deny("NO_VALID_SCOPED_SUPPORT_GRANT");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, now, 10 * 60_000)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "support-grant" };
  }

  // Platform control plane: permission nền vẫn chưa đủ cho thao tác ghi.
  if (action === "platform:tenant-suspend" ||
      action === "platform:policy-publish") {
    const scopeId = action === "platform:tenant-suspend"
      ? resource.kind === "tenant" ? resource.tenantId : null
      : resource.kind === "platform" ? "platform" : null;
    if (!scopeId) return deny("RESOURCE_TYPE_MISMATCH");

    if (action === "platform:tenant-suspend" &&
        resource.kind === "tenant" && resource.state !== "active") {
      return deny("TENANT_NOT_ACTIVE");
    }
    if (!approval || approval.state !== "APPROVED" ||
        approval.actorId !== actor.id || approval.approvedBy === actor.id ||
        approval.action !== action || approval.scopeId !== scopeId ||
        !Number.isFinite(approval.expiresAtMs) ||
        now >= approval.expiresAtMs) {
      return deny("INDEPENDENT_APPROVAL_REQUIRED");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, now, 5 * 60_000)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "approved-change" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Cách đọc:** `platform_operator` không có `tenant:document-read-support`. `support_operator` có permission nền để **xin xét** đọc dữ liệu nhưng chỉ permit khi grant khớp đầy đủ và còn hiệu lực. `security_admin` có permission publish policy nhưng vẫn cần phê duyệt độc lập và MFA mới.

**Giới hạn của ví dụ:** `supportTicketValid` phải được **server xác minh từ ticket gắn với grant**, không lấy từ header/body. Approval cần được kiểm tra approver có thẩm quyền, ticket, phiên bản, mục tiêu và trạng thái thu hồi; không chỉ là một boolean. Code minh họa chưa xử lý toàn bộ deny rule, classification đặc biệt, legal hold, xuất dữ liệu, hoặc kiểm soát nhất quán khi grant đổi trong lúc commit.

### 7.3. Ví dụ: support grant chỉ cho một document

```ts
const now = Date.parse("2026-11-28T03:05:00Z");
const binh: Actor = {
  id: "usr_binh", authenticated: true, active: true,
  platformRoles: ["support_operator"],
  verifiedMfaAtMs: now - 60_000,
};
const doc: Resource = {
  kind: "document", tenantId: "T1", documentId: "DOC-42",
  status: "draft", classification: "standard",
};
const grant: SupportGrant = {
  id: "SG-52", actorId: "usr_binh", tenantId: "T1",
  documentId: "DOC-42", action: "tenant:document-read-support",
  ticketId: "SUP-2042", approvedBy: "usr_an", state: "ACTIVE",
  validFromMs: now - 5 * 60_000,
  expiresAtMs: now + 10 * 60_000,
};

authorizePlatformRequest(binh, "tenant:document-read-support",
  doc, { nowMs: now, supportTicketValid: true }, grant);
// PERMIT: role + đúng tenant/document + ticket + grant + MFA.

authorizePlatformRequest(binh, "tenant:document-read-support",
  { ...doc, tenantId: "T2" },
  { nowMs: now, supportTicketValid: true }, grant);
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT vì sai tenant.

authorizePlatformRequest(binh, "tenant:document-read-support",
  { ...doc, documentId: "DOC-99" },
  { nowMs: now, supportTicketValid: true }, grant);
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT vì sai document.

authorizePlatformRequest(binh, "platform:tenant-suspend",
  { kind: "tenant", tenantId: "T1", state: "active" },
  { nowMs: now, supportTicketValid: true });
// DENY: PLATFORM_ACTION_NOT_GRANTED.

authorizePlatformRequest(binh, "tenant:document-read-support",
  doc, { nowMs: now, supportTicketValid: true },
  { ...grant, state: "REVOKED" });
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT.
```

Nếu một người vốn đã là member hợp lệ của `T1`, đường tenant API bình thường phải áp RBAC/ABAC/ACL theo tenant. Không nên âm thầm thêm support operator vào tenant hoặc gắn `isPlatformAdmin=true` vào principal tenant như một cách bỏ qua cơ chế này.

## 8. PEP tại server: mỗi endpoint dùng action chính xác

### 8.1. Endpoint quản trị control plane

```ts
// Pseudocode: requireAuth, identity, tenants, approvals, audit do app cung cấp.
app.post("/platform/tenants/:tenantId/suspend", requireAuth,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedPlatformActor(req.auth);
      const target = await tenants.loadVerified(req.params.tenantId);
      if (!target) return res.sendStatus(404);

      const approval = await approvals.currentFor(
        actor?.id, "platform:tenant-suspend", target.tenantId
      );
      const decision = authorizePlatformRequest(
        actor, "platform:tenant-suspend",
        { kind: "tenant", tenantId: target.tenantId, state: target.state },
        { nowMs: Date.now(), supportTicketValid: false },
        null, approval
      );
      await audit.recordAdminDecision(actor?.id, target.tenantId, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Ghi có điều kiện: tenant/version/approval fence/idempotency.
      const applied = await tenants.suspendConditionally(target, approval);
      if (!applied) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (err) {
      reportPolicyFailure(err);
      return res.sendStatus(503);
    }
  });
```

`suspendConditionally` phải thực thi điều kiện nhất quán tại commit; approval hoặc quyền actor có thể bị thu hồi sau precheck. Đoạn này là **pseudocode tích hợp**, không phải service chạy độc lập.

### 8.2. Endpoint support chỉ đọc dữ liệu được phê duyệt

```ts
// Pseudocode: tách support path khỏi tenant API thường.
app.get("/platform/support/tenants/:tenantId/documents/:documentId",
  requireAuth, async (req, res) => {
    try {
      const actor = await identity.currentVerifiedPlatformActor(req.auth);
      const doc = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!doc) return res.sendStatus(404);

      const grant = await supportGrants.currentFor(
        actor?.id, doc.tenantId, doc.id, "tenant:document-read-support"
      );
      const context: Context = {
        nowMs: Date.now(),
        supportTicketValid: await supportTickets.isCurrentApproved(grant),
      };
      const decision = authorizePlatformRequest(
        actor, "tenant:document-read-support",
        { kind: "document", tenantId: doc.tenantId, documentId: doc.id,
          status: doc.status, classification: doc.classification },
        context, grant
      );
      await audit.recordSupportRead(actor?.id, doc.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Chỉ trả những field đã được phép; không lộ toàn bộ entity.
      return res.json(serializeApprovedSupportFields(doc));
    } catch (err) {
      reportPolicyFailure(err);
      return res.sendStatus(503);
    }
  });
```

Route này **không cấp** `document:update`, `document:export` hay quyền đọc `DOC-99`. Thậm chí khi được đọc `DOC-42`, field-level policy có thể yêu cầu ẩn email riêng, secret, dữ liệu restricted hoặc định danh không cần thiết.

**Lưu ý về audit:** Với operation đọc nhạy cảm, nếu audit là nghĩa vụ bắt buộc, phải ghi bền vững **trước khi tiết lộ dữ liệu**. Với thao tác ghi, một mã `503` được trả **sau khi DB đã commit** không có nghĩa là hành động chưa xảy ra; cần transaction/outbox, trạng thái giao dịch và idempotency phù hợp.

### 8.3. Mọi đường thực thi phải kiểm tra tenant

| Đường thực thi | Nguy cơ | Yêu cầu |
| --- | --- | --- |
| REST/GraphQL/gRPC | Một resolver quên middleware | Mapping action đúng, PEP nhất quán |
| UI quản trị | Ẩn nút nhưng API vẫn mở | Kiểm tra server; UI chỉ hỗ trợ UX |
| Search/list | Lộ snippet/count từ tenant khác | Query filter theo scope và từng item |
| Bulk/export | Một permit dùng chung cả danh sách | Kiểm tra từng resource, action export riêng |
| Background job | Chạy khi grant đã hết hạn | Re-evaluate hoặc ủy quyền scope/expiry/revoke |
| Cache/CDN | Response T1 dùng nhầm cho T2 | Phân tách key, tenant, version, auth context |
| Object storage/signed URL | Link còn hạn sau thu hồi | Policy tài nguyên dẫn xuất, TTL/revoke |
| Backup, log, analytics | Tập dữ liệu tổng hợp nhiều tenant | Phân quyền vận hành riêng, masking, audit |

## 9. Confused deputy và những đường vượt tenant kín đáo

**Confused deputy** xảy ra khi một service có quyền kỹ thuật rộng bị kẻ gọi lợi dụng thực hiện thao tác mà chính người gọi không được phép. Ví dụ API hỗ trợ chấp nhận `tenantId=T2` từ client rồi dùng credential database toàn cục tải tài liệu, nhưng chỉ kiểm tra `actor.isSupport=true`.

Các cách khắc phục:

1. Không dùng một cờ `isPlatformAdmin` hoặc `isSupport` làm permit cuối.
2. Giữ **actor thực**, action, tenant/resource và purpose/grant scope xuyên suốt chuỗi service.
3. Xác thực identity máy–máy và authorization của **người yêu cầu gốc** khi service xử lý thay mặt user.
4. Không tin header `X-Actor`, `X-Tenant` hay `X-Approved` từ client công khai.
5. Tách credential bảo trì/migration có thể bypass RLS khỏi kết nối API thường.

### 9.1. Dữ liệu dẫn xuất cũng nằm trong tenant isolation

Ngay cả khi bảng SQL đã có tenant filter, các đường sau vẫn có thể làm rò rỉ:

- Search index chứa tài liệu nhiều tenant nhưng truy vấn thiếu tenant filter.
- Cache chỉ dùng `documentId` thay vì tenant và permission.
- Pre-signed URL tải file đã cấp trước khi support grant bị thu hồi.
- Log/tracing lưu payload gốc rồi hiển thị trên dashboard platform không mask.
- Export/report nhiều tenant được tải qua endpoint metadata chung.
- Event/queue có biến `authorized=true` do client hoặc request cũ gửi.

**Ranh giới tenant phải xuyên suốt chuỗi xử lý dữ liệu**, không chỉ bảng chính của database.

### 9.2. Role database khác permission ứng dụng

Một service account có quyền truy vấn mọi bảng không có nghĩa người dùng gọi service được xem mọi bản ghi. Ngược lại, một platform admin có permission vận hành không có nghĩa được nhận credential root. Hạn chế quyền DB, kiểm soát query, chống injection và bảo vệ dữ liệu dẫn xuất cùng các kiểm tra authorization tại service.

## 10. Audit, revocation và consistency

### 10.1. Audit phân biệt actor, target tenant và grant

```json
{
  "requestId": "req-730",
  "actorId": "usr_binh",
  "actorType": "platform_support",
  "action": "tenant:document-read-support",
  "targetTenantId": "T1",
  "targetResourceId": "DOC-42",
  "supportGrantId": "SG-52",
  "ticketId": "SUP-2042",
  "policyVersion": "platform-isolation-v3",
  "decision": "PERMIT",
  "enforcement": "READ_FILTERED_FIELDS"
}
```

Audit cần ghi **ai** thực hiện, nguồn quyền, tenant/tài nguyên, policy/grant version, quyết định và kết quả thật. Không ghi token, mật khẩu, ticket secret, nội dung tài liệu hoặc dữ liệu cá nhân không cần thiết. Giới hạn quyền xem/sửa/xóa log.

### 10.2. Cache và cửa sổ quyền lỗi thời

Kết quả cấp quyền có thể phụ thuộc:

```text
actorId + action + tenantId + resourceId
+ grantId/grantVersion + policyVersion
+ MFA/assurance + resourceVersion + expiresAt
```

Cache `PERMIT` phải có TTL/invalidation không vượt thời hạn hiệu lực ngắn nhất liên quan; khi grant bị thu hồi **trước hạn**, cần invalidation, version fence hoặc kiểm tra nguồn quyền hiện hành. Role trong JWT cũ không được tự động thắng cập nhật quyền mới đã có hiệu lực.

### 10.3. TOCTOU và operation bất đồng bộ

Ở `t1`, Bình được support grant cho `DOC-42`. Ở `t2`, grant bị thu hồi hoặc document chuyển thành `restricted`. Ở `t3`, worker định xuất file. Nếu policy yêu cầu thu hồi có hiệu lực trước `t3`, phải chặn operation bằng tái đánh giá, transaction, điều kiện đồng thời hoặc epoch fence thích hợp.

`document:read` lúc `t1` không tự cấp `document:export` lúc `t3`. Đây là hai action khác nhau. Hệ thống phải nói rõ mức consistency và độ trễ thu hồi được cam kết.

### 10.4. Giám sát hành vi platform admin bất thường

Theo dõi số lần thử truy cập sai tenant/document, support grant quá rộng, MFA hoặc approval không hợp lệ, tăng bất thường lượng document đọc, break-glass, impersonation, permit từ cache stale và PDP/PIP lỗi. Phát cảnh báo theo ngưỡng phù hợp, không tự mở rộng quyền vì dịch vụ giám sát gặp lỗi.

## 11. Ma trận kiểm thử Platform admin và tenant isolation

Không chỉ assert API trả `403`. Với request bị từ chối, xác minh **không có document bị trả ra, sửa, export hoặc lưu vào nơi trái scope**.

| Ca kiểm thử | Điều kiện | Kết quả |
| --- | --- | --- |
| Platform operator xem metadata | Có `platform:tenant-list` | **PERMIT** với field được phép |
| Platform operator đọc document | Không có support permission/grant | **DENY** |
| Suspend tenant hợp lệ | Permission, approval độc lập và MFA mới | **PERMIT** |
| Suspend không có approval | Có role nhưng thiếu approval | **DENY** |
| Suspend MFA quá hạn | Approval còn nhưng MFA cũ | **DENY** |
| Support operator suspend tenant | Chỉ có support role | **DENY** |
| Security admin publish policy | Permission, approval, version, MFA hợp lệ | **PERMIT** theo policy |
| Security admin đọc tài liệu | Chỉ có permission publish | **DENY** |
| Support đọc đúng grant | T1, DOC-42, read, grant active | **PERMIT** với field được lọc |
| Support đọc tenant khác | Grant T1, request T2 | **DENY** |
| Support đọc document khác | Grant DOC-42, request DOC-99 | **DENY** |
| Support dùng grant read để update/export | Không có action phù hợp | **DENY** |
| Support bị gỡ platform role | Grant còn nhưng role đã thu hồi | **DENY** |
| Tự phê duyệt grant | `approvedBy = actorId` | **DENY** |
| Grant hết hạn | `now >= expiresAt` | **DENY** |
| Grant chưa hiệu lực | `now < validFrom` | **DENY** |
| Grant bị revoked | State `REVOKED` | **DENY** |
| Ticket không còn hiệu lực | Grant active, ticket đã đóng | **DENY** |
| Tài liệu restricted | Grant thông thường chỉ cho standard | **DENY** |
| MFA support quá hạn | Role và grant hợp lệ nhưng MFA cũ | **DENY** |
| Actor inactive | Role/grant còn lưu | **DENY** |
| Token có role stale | Role bị thu hồi nhưng token còn hạn | Không dùng quyền lỗi thời |
| Sai loại resource | Suspend action trên document | **DENY** |
| Giả platform role | Body gửi `isPlatformAdmin=true` | Không tác động principal |
| Giả tenant | Client khai T1 với document thực thuộc T2 | **DENY** |
| Query thiếu tenant filter | Tìm document chỉ theo ID toàn cục | Integration test phát hiện/chặn |
| REST/GraphQL mismatch | GraphQL resolver bỏ qua PEP | Integration test phát hiện bypass |
| Bulk nhiều tenant | Danh sách chứa T1 và T2 | Không có item ngoài scope bị lộ/sửa |
| Cache key thiếu tenant | Response T1 bị dùng cho T2 | Chặn rò rỉ; test key và invalidation |
| DB role BYPASSRLS | API thường dùng credential bypass | Test/cấu hình phát hiện, không chấp nhận |
| Signed URL còn hiệu lực | Grant thu hồi nhưng link tải còn | Áp artifact policy và revoke/TTL |
| Worker chạy trễ | Grant hết hạn trước lúc worker thực thi | Không dùng permit cũ |
| Approval bị thu hồi trước commit | Suspend đang xử lý | Transaction/fence chặn ghi trái quyền |
| PDP/PIP timeout | Không xác minh được role/grant | **Fail closed**, không thực thi |
| Audit bắt buộc lỗi | Không ghi được bằng chứng | Không commit trái contract; durable audit |
| Break-glass trái policy | Thiếu quyền/hết hạn/không có căn cứ | **DENY**, cảnh báo và audit |
| Impersonation trái quyền | Support giả danh user không có delegation | **DENY**, lưu actor thực |

**Unit test** kiểm tra role-permission mapping, approval scope, expiry và MFA. **Integration test** phải đi qua HTTP/GraphQL, IAM, PDP/PIP, DB/RLS, search, cache, object storage, worker và audit; kiểm tra cả nội dung response và thay đổi side effect thực sự.

### Bài tập tình huống

Bình có role `support_operator`. An có role `platform_operator`. Bình được cấp grant `SG-52` đang active để đọc `DOC-42` thuộc `T1` theo ticket `SUP-2042`, được người có thẩm quyền độc lập phê duyệt; Bình vừa làm MFA. `DOC-99` cùng tenant nhưng không nằm trong grant; `DOC-12` thuộc `T2`. An có quyền tạm ngưng tenant khi đủ approval và MFA, nhưng không có permission support data.

**Câu hỏi:** Bình có thể (1) đọc DOC-42, (2) đọc DOC-99, (3) đọc DOC-12, (4) sửa DOC-42, (5) tạm ngưng T1 hay không? An có thể (6) đọc DOC-42 chỉ vì là platform operator không? Nếu grant SG-52 bị thu hồi trong khi session Bình còn hạn thì sao?

**Đáp án:** (1) **Có thể PERMIT** khi grant, ticket, classification, MFA và read-field policy đều đạt. (2) **DENY** vì document khác. (3) **DENY** vì tenant khác. (4) **DENY** vì grant read không chứa update. (5) **DENY** vì support role thiếu action suspend. (6) **DENY** vì An chỉ có role vận hành control plane. Khi grant bị thu hồi, Bình mất quyền đọc theo hợp đồng revocation, dù phiên đăng nhập còn hiệu lực; cache/worker không được dùng permit cũ vượt thời hạn.

## 12. Ghi nhớ

- **Platform admin không đồng nghĩa superuser trên dữ liệu tenant.** Control plane, tenant control plane và tenant data plane cần permission rõ ràng.
- **Tenant isolation áp dụng với cả nhân viên nền tảng.** Platform role không mặc định mở quyền đọc hoặc sửa hợp đồng của khách hàng.
- **Support access, impersonation và break-glass phải có policy riêng**, ràng buộc mục đích, actor, tenant, resource, action, thời hạn, phê duyệt và audit.
- **RBAC cung cấp quyền nền; ABAC và resource scope quyết định permit cuối** theo role, tenant/document, classification, MFA, approval, policy và grant hiện hành.
- **Cách ly phải xuyên suốt mọi đường dữ liệu:** API, search, cache, CDN, export, signed URL, worker, log, backup và RLS.
- **Revocation, TOCTOU và negative tests là bắt buộc.** Khi không xác minh được quyền hoặc policy thì **deny by default/fail closed**.
