# Tenant admin

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **tenant admin** là quản trị viên có quyền **được giới hạn trong một tenant**, phân biệt với **platform admin**, **tenant owner**, người dùng thường và service principal.
2. Xác định hành động nào tenant admin được quản lý (thành viên, vai trò, một số thiết lập, báo cáo kiểm toán) và hành động nào cần quyền riêng hoặc phê duyệt; không nhầm tên role với đặc quyền toàn hệ thống.
3. Thiết kế quyết định **subject – action – resource – context** kết hợp RBAC, ABAC, ACL và phạm vi tenant, đặc biệt khi cấp/gỡ role, mời người dùng hoặc chuyển tenant.
4. Ngăn **cross-tenant access**, leo thang quyền thông qua grant, tự nâng role, thay đổi chủ sở hữu, giả mạo tenant ID và bỏ qua xác thực ở backend/worker.
5. Thực hiện phân quyền server-side bằng PEP/PDP, kiểm toán, kiểm soát tính nhất quán và kiểm thử các lỗ hổng tenant-isolation thực tế.

## 1. Tenant admin là ai?

Trong một hệ thống **multi-tenant**, mỗi tenant thường đại diện cho một khách hàng, tổ chức hoặc không gian làm việc có dữ liệu và quản trị riêng. **Tenant admin** là principal được tổ chức cấp quyền để quản lý một số chức năng **trong một tenant nhất định**.

Ví dụ SaaS quản lý tài liệu có hai tenant:

```text
Tenant North                         Tenant South
-----------------------------        ----------------------------
Lan: tenant_admin                    Hòa: tenant_admin
Minh: editor                         Bình: editor
Tài liệu: N-D42, N-D43               Tài liệu: S-D21, S-D22
Chính sách/nhân sự của North          Chính sách/nhân sự của South
```

Lan có thể được quyền quản lý membership, role hoặc cài đặt ở **North**, nhưng điều đó **không tự cấp** quyền quản trị South. Tương tự, Hòa có quyền admin ở South không mặc định được đọc tài liệu, hóa đơn hoặc thông tin thành viên của North.

Điểm then chốt: **`tenant_admin` là role có phạm vi**. Nó là một dữ kiện đầu vào cho authorization, **không phải cờ `isSuperuser=true` dùng để bỏ qua mọi kiểm tra**.

Một người có thể đồng thời là tenant admin ở North và viewer ở South. Các permission được xác định riêng cho từng quan hệ `(principal, tenant, role, thời hạn)`.

## 2. Phân biệt tenant admin, tenant owner và platform admin

| Chủ thể / role | Phạm vi điển hình | Năng lực minh họa | Không tự được phép |
| --- | --- | --- | --- |
| **Tenant member** | Một tenant | Đọc/sửa tài nguyên theo RBAC và ACL | Quản lý role người khác |
| **Tenant admin** | **Đúng tenant được gán** | Quản lý thành viên, cấp role trong tập cho phép, chỉnh cấu hình thường | Vào tenant khác; cấp platform role; bỏ qua ACL dữ liệu nhạy cảm |
| **Tenant owner** | Tenant được sở hữu | Quyền quản trị tối cao *trong tenant* và một số quy trình chuyển giao | Sửa platform policy hoặc dữ liệu tenant khác |
| **Platform admin** | Hạ tầng/toàn nền tảng theo policy riêng | Vận hành service, incident, billing/platform configuration | Tự động đọc dữ liệu khách hàng không có workflow/consent |
| **Support operator** | Vùng hỗ trợ được phê duyệt | Hỗ trợ tenant khi có ticket, scope và thời hạn | Giả làm tenant admin vô hạn |
| **Service principal** | Workload, action và tenant xác định | Chạy job được cấp quyền riêng | Dùng role human admin hoặc bỏ qua quyền người khởi tạo |

Các role trên là **ví dụ mô hình thiết kế**, không bắt buộc một sản phẩm phải có tất cả. Tenant owner có thể là role riêng hoặc một trạng thái ownership; nhưng nếu có, cần bảo vệ khỏi việc tự ý xóa, mất chủ sở hữu cuối cùng hoặc thay owner trái quy trình.

**Platform admin không đồng nghĩa có quyền mở mọi nội dung tenant.** Quyền xử lý sự cố và quyền đọc dữ liệu khách hàng là hai năng lực khác nhau; khi cần truy cập hỗ trợ, hãy thiết kế **break-glass/JIT, phê duyệt, giới hạn phạm vi, thời hạn và audit** thay vì mặc định bypass.

## 3. Tenant context phải được xác minh từ đâu?

Request:

```http
PATCH /tenants/North/members/M42/role HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{"role":"editor"}
```

Những giá trị này có ý nghĩa khác nhau:

- **Actor (`subjectId`)**: phải từ session/token đã xác minh, không từ `body.actorId`.
- **Tenant đích (`North`)**: do client **chọn nơi muốn thao tác**, không phải bằng chứng actor quản trị North.
- **Thành viên mục tiêu (`M42`)**: là selector cần nạp bằng **membership ID + tenant ID**, tránh BOLA/IDOR.
- **Role mới (`editor`)**: là yêu cầu thay đổi quyền, **không phải tự động được cấp** chỉ vì body hợp lệ.
- **Quan hệ tenant admin**: phải lấy từ kho membership/grant có thẩm quyền, gắn đúng subject + tenant, còn hiệu lực.
- **Trạng thái tenant và người nhận**: phải lấy từ tenant/membership/account store, không do caller tự khai.

Một request có `tenantId=North` trong path và `tenantId=North` trong body **không chứng minh** quyền North. Server phải kiểm tra chính actor có grant ở North và tài nguyên được xử lý thực sự thuộc North.

### Tenant selection so với tenant permission

Việc người dùng chọn tenant trong giao diện có thể làm thay đổi context làm việc, nhưng **không tự đổi role assignment**:

```text
Lan:
  membership North = tenant_admin, active
  membership South = viewer, active

Current UI tenant = North
PATCH /tenants/South/members/M9/role
  -> phải xét role Lan tại South (viewer)
  -> DENY, không được mượn tenant_admin của North
```

Đừng dùng một biến global `session.isAdmin` không gắn tenant. Nếu hệ thống có **role activation**, khi đổi tenant phải xét lại active role trong session/ngữ cảnh đúng scope; assignment North không trở thành active role ở South.

## 4. Tenant admin có thể làm gì? Định nghĩa action tường minh

Không nên có một permission mơ hồ `admin:all` bao gồm mọi thao tác. Hãy định nghĩa action theo nghiệp vụ:

| Action | Permission minh họa | Điều kiện bổ sung |
| --- | --- | --- |
| Xem danh sách thành viên | `tenant:member:list` | Role admin trong tenant, không trả field nhạy cảm quá quyền |
| Mời thành viên | `tenant:member:invite` | Chỉ role được phép mời, email/domain policy, quota và expiry |
| Đổi role thành viên | `tenant:member:role:set` | Role đích trong tập được ủy quyền, không tự nâng role |
| Gỡ thành viên | `tenant:member:remove` | Không tự gỡ owner/cuối cùng, không làm mất quyền quản lý tenant |
| Đổi cài đặt thường | `tenant:settings:update` | Chỉ field được phép; cài đặt SSO/security có policy riêng |
| Xem audit tenant | `tenant:audit:read` | Chỉ log đúng tenant và field được phép |
| Xuất toàn bộ dữ liệu tenant | `tenant:data:export` | Quyền riêng, step-up, phê duyệt/DLP tùy rủi ro |
| Thay owner | `tenant:ownership:transfer` | Quy trình đặc biệt, xác minh người nhận, phê duyệt |
| Quản lý policy hệ thống | `platform:policy:publish` | **Không thuộc tenant_admin**; cần principal platform có quyền riêng |
| Xóa tenant | `tenant:delete` | Quyền đặc biệt, xác nhận/phê duyệt, chống xóa nhầm |

**Tách “có role admin” khỏi “có permission đặc biệt”.** Ví dụ dù Lan quản lý thành viên North, Lan không mặc nhiên được xuất dữ liệu lương, đọc private document hoặc hủy tenant. Những quyền đó có thể cần role phụ, ACL đối tượng, ABAC và phê duyệt riêng.

Nên quản lý **catalog role → permission** qua PAP có version, audit và quy tắc thu hồi; không cho API chỉnh role catalog chỉ dựa trên `tenant_admin` nếu sản phẩm không chủ đích hỗ trợ.

## 5. Ranh giới tenant isolation ở từng lớp

```mermaid
flowchart TD
    C[Client chọn tenant/action/member ID] --> G[Gateway / API PEP]
    G --> AUTHN[Session/IdP: xác thực actor]
    G --> PIP[PIP: membership actor theo tenant]
    G --> DB[(DB: tenant + target member)]
    AUTHN --> FACTS[Trusted facts]
    PIP --> FACTS
    DB --> FACTS
    G --> FACTS
    FACTS --> PDP[PDP: action + tenant + target + context]
    PDP --> DEC{PERMIT cuối?}
    DEC -->|Không| DENY[Không ghi/đọc trái quyền; audit]
    DEC -->|Có| TX[PEP transaction + scoped update]
    TX --> CHECK[Guard: tenant, version, grant và trạng thái]
    CHECK --> OUT[Commit outcome + audit/outbox]
```

| Lớp | Bảo vệ cần có | Không nên giả định |
| --- | --- | --- |
| **Gateway/API** | Xác thực request, route/action, rate limit, input schema | Authenticated nghĩa là tenant admin |
| **Service/PEP** | Kiểm tra actor + action + tenant + target member/object | Role tên admin là global |
| **PDP** | Quyết định dựa trên RBAC, ABAC, role grant ceiling, owner/ACL | `tenantId` client khai là đáng tin |
| **DB** | Query/update `WHERE tenant_id = ...`; composite keys/RLS nếu phù hợp | UUID toàn cục tự ngăn cross-tenant |
| **Queue/worker** | Job record server, workload identity, tenant/action scope, revalidation | Service chạy trong VPC được làm mọi chức năng |
| **Cache/search/storage** | Partition/cache key theo tenant và quyền; giới hạn URL/object | Dữ liệu đã lọc ở UI thì mọi export cũng an toàn |
| **Audit/observability** | Gắn actor, tenant, action, target, policy version và outcome | Logs không bao giờ tiết lộ tenant khác |

**Tenant isolation không phải một check duy nhất.** Kiểm tra quyền quản trị ở API rồi quên tenant filter ở DB vẫn có thể sửa một membership thuộc South; DB có tenant filter nhưng PDP cho admin tự grant `platform_admin` vẫn có thể leo thang quyền.

## 6. Vai trò tenant admin cần gắn với đúng scope và thời hạn

Một binding tối thiểu:

```text
membership:
  subjectId = user:lan
  tenantId = North
  role = tenant_admin
  active = true
  expiresAtMs = ...
  grantVersion = 12

request:
  subjectId = user:lan (đã xác thực)
  tenantId = North (được chọn)
  action = tenant:member:role:set (do handler ánh xạ)
  target = member:M42@North (do DB nạp)
```

**Bất biến:** Chỉ khi actor có membership/grant hiệu lực cho **tenant đích** và permission tương ứng, PDP mới có thể trả `PERMIT`. Nếu actor bị khóa, tenant suspended, grant expired, role disabled hoặc active role ở tenant khác, phải từ chối theo policy.

**Role hierarchy:** nếu `tenant_owner` kế thừa quyền tenant admin, cần định nghĩa rõ phạm vi kế thừa, cách giải quyết deny và chính sách có hiệu lực. Không để role `tenant_admin@North` “kế thừa” từ role `platform_admin` theo cách vô tình cấp quyền cross-tenant hoặc ngược lại.

**Cache:** `isTenantAdmin(userId)` là cache key thiếu scope. Cần ít nhất ràng buộc principal, tenant, action, version/expiry, và các dữ kiện liên quan. Nếu chính sách yêu cầu revoke ngay, cache TTL không thể thay cho invalidation/authorization epoch.

## 7. Ngăn leo thang quyền qua chức năng cấp role

Chức năng `tenant:member:role:set` là một điểm đặc biệt nhạy cảm vì nó thay đổi **quyền của người khác** và có thể biến người thường thành admin.

Một mô hình phân quyền được ủy quyền an toàn:

- `tenant_admin` trong ví dụ được phép đổi **giữa `viewer` và `editor`** cho thành viên thường thuộc **tenant đó**.
- Không được tự cấp `tenant_admin`, `tenant_owner`, `platform_admin` hay bất kỳ role nằm ngoài **grant ceiling** do policy quy định.
- Không được đổi role của **chính mình**, owner, platform principal hoặc một admin khác qua endpoint thành viên thường.
- Việc bổ nhiệm tenant admin mới hoặc chuyển owner đi qua **workflow riêng** có phê duyệt, MFA gần đây, audit và kiểm soát số admin còn lại.
- Không được chuyển role `editor` ở North thành `editor` ở South bằng một request sử dụng grant North.

**Grant ceiling (giới hạn quyền cấp)** phải được PDP/PAP quản trị và cưỡng chế phía server. Nó có thể phụ thuộc vào role của admin, phạm vi tenant, đơn vị tổ chức, người nhận, role đang có, yêu cầu phê duyệt và hạn dùng.

| Nỗ lực | Kết quả |
| --- | --- |
| Lan admin North đổi Minh từ viewer → editor ở North | Có thể `PERMIT` nếu policy và trạng thái hợp lệ |
| Lan admin North đổi Minh thành tenant_admin North | `DENY` qua endpoint cấp role thường |
| Lan admin North đổi chính Lan thành tenant_owner | `DENY`, không tự nâng cấp |
| Lan admin North sửa role Bình ở South | `DENY` do tenant mismatch |
| Lan admin North gửi `platform_admin` | `DENY`, role ngoài grant ceiling |
| Hòa admin South muốn thay owner North | `DENY`, dù có MFA |

Chỉ **ẩn lựa chọn role** trong dropdown UI không đủ. Attacker có thể gọi trực tiếp PATCH, sửa body hoặc dùng SDK/gRPC. Quyền cấp role phải kiểm tra cùng một cách tại service/PEP.

## 8. Invite, remove và owner transfer là những workflow riêng

### 8.1. Mời thành viên

`POST /tenants/North/invitations` có thể chứa email và role đề xuất. Server cần:

1. Xác minh actor có `tenant:member:invite` tại North.
2. Kiểm tra role đề xuất thuộc tập được phép, email/domain/seat/quota và chính sách tenant.
3. Phát hành invitation **chỉ có hiệu lực cho North**, ràng buộc role, người nhận, thời hạn và trạng thái.
4. Khi accept, xác minh người nhận và invitation; **tái kiểm tra** rule cần thiết trước khi tạo membership.
5. Audit cả create/accept/revoke; ngăn dùng token invite cho tenant khác hoặc reuse quá hạn.

**Invitation token** có thể là capability theo phạm vi được ký/đoán khó; đó là một mô hình riêng cần xác minh chữ ký, expiry, audience và điều kiện accept, không phải bằng chứng user đang là tenant admin.

### 8.2. Gỡ thành viên

Không để admin bất kỳ gỡ **tenant owner** hay **admin cuối cùng** khiến tenant không thể quản trị. Kiểm tra quy tắc kinh doanh trước khi ghi; bảo vệ bằng transaction/constraint tránh hai request đồng thời cùng xóa admin cuối.

### 8.3. Chuyển chủ sở hữu

Ownership transfer thường cần action riêng, MFA mới, phê duyệt người nhận, thông báo và audit; có thể cần hai bên xác nhận. Không cho client PATCH `tenant.ownerUserId` trong một endpoint settings tổng quát.

### 8.4. JIT và break-glass

Với support/operator, quyền hỗ trợ nên có scope/ticket/tenant/time và lý do đã được duyệt; không dùng một role `global_admin` vĩnh viễn được phép xem mọi tenant không kiểm toán. Khi hết hạn, quyền phải ngừng có hiệu lực ở API lẫn worker.

## 9. Tenant admin và quyền trên dữ liệu của tenant

Làm admin một tenant **không nhất thiết** được xem mọi object hoặc field trong tenant:

| Tài nguyên/action | Điều kiện cần |
| --- | --- |
| Xem danh sách thành viên | Permission `tenant:member:list`, field projection phù hợp |
| Đọc tài liệu private của Minh | `document:read` và owner/ACL/ABAC hoặc policy admin override tường minh |
| Xem payroll/PII | Quyền field-level riêng, mục đích hợp lệ và điều kiện context |
| Duyệt hóa đơn do chính mình lập | Cần policy SoD/object; role tenant admin không bỏ qua |
| Xuất toàn bộ dữ liệu | Action `tenant:data:export` riêng, tenant/field/object scope, audit/DLP |
| Xóa dữ liệu/tenant | Workflow đặc quyền với điều kiện và thời hạn riêng |

Điều này bảo vệ **least privilege**: admin quản trị thành viên/cài đặt không tự thành người đọc tất cả dữ liệu nội bộ. Nếu sản phẩm quyết định cho tenant admin override một số ACL, phải **định nghĩa chính xác action, resource type, điều kiện, ghi audit và test**, không dựa vào `if admin then true` dùng chung.

**Field-level:** endpoint members có thể cho admin xem `displayName`, `workEmail` và role tại tenant, nhưng không tự cho đọc mật khẩu, token, MFA secrets, billing account hay nội dung HR nhạy cảm. Việc user thuộc tenant không có nghĩa toàn bộ profile global có thể hiển thị.

## 10. TypeScript: mô hình hóa quyết định thay role thành viên

Ví dụ policy an toàn cho endpoint:

```http
PATCH /tenants/North/members/M42/role
Content-Type: application/json

{"role":"editor"}
```

**Bất biến ví dụ:**

- Actor có membership `tenant_admin` đang active tại tenant đích.
- Tenant và tài khoản actor hoạt động; session đã xác thực thuộc actor.
- Target membership tồn tại **trong cùng tenant**, còn active, role hiện tại thuộc `viewer/editor`.
- Role mới chỉ có thể là `viewer/editor`; không đổi role chính mình.
- Không thay owner/admin, không cấp platform role; quyền thay role được tính ở server, không theo body.
- Policy nhạy cảm có thể yêu cầu MFA gần đây, hạn dùng grant và phiên bản membership.

### 10.1. Types và facts đã được xác minh

```ts
type TenantRole =
  | "viewer"
  | "editor"
  | "tenant_admin"
  | "tenant_owner";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  active: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
  version: number;
};
type Membership = {
  id: string;
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
  version: number;
};
type Context = {
  verifiedSubjectId: string;
  tenantId: string;
  action: string;
  nowMs: number;
  verifiedMfaAtMs: number | null;
};
type RoleChangeFacts = {
  subject: Subject | null;
  tenant: Tenant | null;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  requestedRole: unknown;
  context: Context | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "tenant-role-management-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isAssignableOrdinaryRole(role: unknown):
  role is "viewer" | "editor" {
  return role === "viewer" || role === "editor";
}
function isRecentMfa(ms: number | null, nowMs: number): boolean {
  return typeof ms === "number" &&
    Number.isSafeInteger(ms) &&
    ms >= 0 && ms <= nowMs &&
    nowMs - ms <= MFA_MAX_AGE_MS;
}
```

### 10.2. PDP cho thao tác role:set

```ts
function authorizeTenantRoleChange(f: RoleChangeFacts): Decision {
  const { subject, tenant, actorMembership: actor,
    targetMembership: target, requestedRole, context: c } = f;
  if (!c || c.action !== "tenant:member:role:set" ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id ||
      subject.id !== c.verifiedSubjectId) {
    return decide("DENY", "INVALID_ACTOR");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !Number.isSafeInteger(tenant.version) ||
      tenant.version < 0) {
    return decide("DENY", "TENANT_NOT_ACTIVE_OR_MISMATCHED");
  }
  if (!actor || actor.active !== true ||
      actor.subjectId !== subject.id ||
      actor.tenantId !== tenant.id ||
      actor.role !== "tenant_admin" ||
      !Number.isSafeInteger(actor.expiresAtMs) ||
      actor.expiresAtMs <= c.nowMs ||
      !Number.isSafeInteger(actor.version) ||
      actor.version < 0) {
    return decide("DENY", "NO_TENANT_ADMIN_PERMISSION");
  }
  if (!target || target.active !== true ||
      typeof target.id !== "string" || !target.id ||
      typeof target.subjectId !== "string" || !target.subjectId ||
      target.tenantId !== tenant.id ||
      !Number.isSafeInteger(target.version) ||
      target.version < 0 ||
      !Number.isSafeInteger(target.expiresAtMs) ||
      target.expiresAtMs <= c.nowMs) {
    return decide("DENY", "INVALID_TARGET_MEMBERSHIP");
  }
  if (target.subjectId === subject.id) {
    return decide("DENY", "SELF_ROLE_CHANGE_FORBIDDEN");
  }
  if (!isAssignableOrdinaryRole(target.role) ||
      !isAssignableOrdinaryRole(requestedRole)) {
    return decide("DENY", "ROLE_OUTSIDE_DELEGATION_CEILING");
  }
  if (!isRecentMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }
  return decide("PERMIT", "SCOPED_ROLE_CHANGE_ALLOWED");
}
```

**Giải thích:** Đây là PDP cho **một action quản trị cụ thể**, không phải bộ permission chung. Nó không cấp quyền nếu target thuộc tenant khác, actor chỉ là editor/viewer, actor tự đổi role hoặc requested role là tenant admin/owner/platform role. Việc `tenant_owner` được quản lý qua workflow khác là thiết kế **cố ý**, không phải thiếu sót.

**Giới hạn ví dụ:** `RoleChangeFacts` là facts **server/PIP/DB đã xác minh**; TypeScript type không validate input runtime. Nếu hệ thống có **role activation**, cần bổ sung check active role của actor đúng tenant/session. Policy còn có thể yêu cầu SoD, quota, approval, actor grant version, account status của target và giới hạn quyền cho từng tổ chức; không tự xem `PERMIT` này đủ cho các chức năng khác.

## 11. PEP tại endpoint: kiểm tra đúng actor, tenant và target

Ví dụ endpoint `PATCH /tenants/:tenantId/members/:memberId/role`:

```ts
// PSEUDOCODE: các helper, HTTP và transaction phải được triển khai thật.
async function changeTenantMemberRole(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseTenantMemberPathStrict(request.params);
  const body = parseRoleChangeBodyStrict(request.body);
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, memberId } = path.value;
  // Action từ handler, không từ request.body.action.
  const action = "tenant:member:role:set";

  try {
    return await db.transaction(async tx => {
      const nowMs = tx.trustedNowMs();
      const tenant = await tx.loadTenantForUpdate(tenantId);
      const actorMembership = await tx.loadMembershipForUpdate({
        subjectId: session.subjectId,
        tenantId,
      });
      // Lookup target bắt buộc có cả memberId và tenantId.
      const targetMembership = await tx.loadMemberForUpdate({
        membershipId: memberId,
        tenantId,
      });
      const active = await tx.loadAccountActive(session.subjectId);
      const mfaAt = await loadVerifiedMfaFromSession(session);

      const facts: RoleChangeFacts = {
        subject: { id: session.subjectId, active: active === true },
        tenant,
        actorMembership,
        targetMembership,
        requestedRole: body.value.role,
        context: {
          verifiedSubjectId: session.subjectId,
          tenantId, action, nowMs,
          verifiedMfaAtMs: mfaAt,
        },
      };
      const policy = authorizeTenantRoleChange(facts);
      if (policy.effect !== "PERMIT") {
        await tx.auditDeniedRoleChangeSafely({
          actorId: session.subjectId,
          tenantId,
          targetMembershipId: memberId,
          action, policy,
        });
        return http(403);
      }

      // PDP không tạo type narrowing tự động cho TypeScript.
      // Guard tường minh trước khi dùng target và role trong DB write.
      if (!targetMembership ||
          !isAssignableOrdinaryRole(body.value.role)) {
        return http(403);
      }

      // Chỉ role đã được policy cho phép; không copy cả body.
      const updated = await tx.updateMemberRoleScoped({
        membershipId: targetMembership.id,
        tenantId,
        expectedVersion: targetMembership.version,
        newRole: body.value.role,
        nextVersion: targetMembership.version + 1,
      });
      if (updated !== 1) {
        return http(409); // Conflict; không được trả success.
      }

      await tx.insertRoleChangeAuditAndOutbox({
        actorId: session.subjectId, tenantId,
        targetMembershipId: targetMembership.id,
        oldRole: targetMembership.role,
        newRole: body.value.role,
        policyVersion: policy.policyVersion,
      });
      return http(200, {
        memberId: targetMembership.id,
        role: body.value.role,
      });
    });
  } catch (error) {
    auditRoleChangeFailureSafely({ actorId: session.subjectId, error });
    return safeRoleChangeError(error); // 403/404/409/503 tùy lỗi.
  }
}
```

**Không chạy độc lập:** Các helper cần hiện thực runtime validation, session/IdP verification, transaction, audit và error handling. `parseRoleChangeBodyStrict` chỉ nhận đúng trường `role` với enum cho phép của endpoint; nó không tự xác nhận actor có quyền.

**Lưu ý về giao dịch:** Trong ví dụ, truy vấn actor/target/tenant có lock và quyết định nằm cùng transaction. Để ngăn quyền stale, các đường **thu hồi role, đổi trạng thái tenant và thay membership** phải có giao thức nhất quán tương ứng. Nếu MFA, account hoặc permission store nằm ngoài transaction, cần kiểm tra độ mới/authorization epoch, điểm hiệu lực revoke và cách đồng bộ. **Chỉ dùng transaction không tự bảo vệ dữ liệu nằm ở hệ thống khác.**

**Audit khi DENY:** Ghi sự kiện từ chối trong transaction có thể bị rollback khi transaction abort; ứng dụng thật cần bảo đảm audit của quyết định DENY/lỗi được lưu hoặc gửi qua cơ chế an toàn phù hợp ngay cả khi không có ghi nghiệp vụ. Không trả log policy chi tiết hoặc target information cho người không có quyền.

**Atomicity:** Không trả HTTP 200 nếu việc ghi role thất bại hoặc transaction chưa commit. Trong thực thi thật, response nên được dựng/trả sau khi commit, tránh I/O bên ngoài hoặc gửi event trước commit. Event phát qua **transactional outbox** giúp phân biệt ý định phát event và side effect đã commit.

## 12. Query và cấu trúc dữ liệu chống cross-tenant update

Ngay cả khi `memberId` là UUID duy nhất toàn cục, mọi thao tác phải giữ ranh giới tenant.

```sql
-- Tải membership target đúng tenant, không chỉ theo ID.
SELECT id, subject_id, tenant_id, role, active,
       expires_at, version
FROM tenant_memberships
WHERE id = :member_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Chỉ ghi sau PERMIT với bản ghi target và actor đã kiểm chứng.
UPDATE tenant_memberships
SET role = :authorized_role,
    version = version + 1
WHERE id = :member_id
  AND tenant_id = :tenant_id
  AND active = TRUE
  AND version = :expected_version
  AND role IN ('viewer', 'editor')
RETURNING id, role, version;
```

Ví dụ SQL này bảo vệ **scope, target role và version** nhưng **không thay thế** kiểm tra actor/MFA/grant ở PDP. `:authorized_role` phải đã qua allowlist và permission check; sử dụng parameterized query. PostgreSQL hỗ trợ `FOR UPDATE`/`RETURNING`; các database khác có cú pháp và semantics khóa khác.

**Composite key và khóa ngoại có tenant** có thể ngăn một thành viên ở tenant North tham chiếu resource thuộc tenant South. Với hệ thống shared database, có thể dùng **row-level security (RLS)** như lớp bảo vệ bổ sung nếu DB role, request context, policy và connection pooling được cấu hình chính xác. Không coi RLS là thay thế hoàn toàn cho action/field authorization hoặc workflow cấp role.

### Cẩn thận với session-scoped tenant trên DB connection

Nếu ứng dụng gán biến tenant vào DB session rồi tái sử dụng connection từ pool, giá trị cũ có thể bị dùng cho request khác nếu không được reset đúng. Khi dùng RLS, hãy thiết kế cách đặt tenant context **trong transaction đúng request**, không nhận tenant context từ header không xác minh, và kiểm thử connection reuse/cross-request contamination.

## 13. Tenant admin trong chức năng đọc danh sách, export và field-level

Admin có thể đọc membership list nhưng không được đọc mọi trường của **user account toàn cục**:

```text
GET /tenants/North/members
  -> chỉ membership của North
  -> field projection: memberId, displayName, role, status
  -> không tự trả MFA recovery codes, tokens, salary, secrets

GET /tenants/South/members
  -> phải xét quyền admin của actor trong South
  -> nếu chỉ admin North: DENY/404 theo API contract
```

Tương tự:

- **Search:** Tránh tìm user/member ở tenant khác rồi làm lộ email, số lượng hoặc trạng thái account.
- **Filter/sort/aggregate:** Các cột nhạy cảm có thể bị suy ra từ số đếm, autocomplete, filter.
- **Export CSV:** `tenant:member:list` không tự cấp `tenant:data:export` hoặc quyền xuất PII; cần xét cột, row, định dạng, điểm nhận và job.
- **Audit logs:** Tenant admin có thể được phép xem log North nhưng phải lọc sự kiện và fields để không tiết lộ thông tin South.
- **Billing:** Role tenant admin không mặc nhiên được xem số thẻ, invoice của tenant khác hoặc thay phương thức thanh toán nếu permission chuyên biệt chưa được cấp.

**Không dùng `SELECT * FROM users` rồi trả raw entity** chỉ vì actor là admin một tenant. Nên có DTO/projection allowlist, tenant-filtered query và object/field policy rõ ràng.

## 14. Cập nhật cấu hình tenant: tránh thay field đặc quyền

Một endpoint settings có thể cho admin sửa tên hiển thị, locale, timezone của tenant:

```json
{
  "displayName": "North Workspace",
  "locale": "vi-VN",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Nhưng một request khác có thể cố chèn:

```json
{
  "displayName": "North Workspace",
  "ownerUserId": "user:lan",
  "securityPolicy": "disabled",
  "billingAccountId": "other-tenant-billing",
  "tenantId": "South"
}
```

**Mass assignment** có thể biến quyền chỉnh cài đặt thường thành quyền chuyển owner, vô hiệu hóa bảo vệ hoặc sửa dữ liệu tenant khác.

Biện pháp:

1. Parser strict cho mỗi action với tập field cụ thể; không map raw body vào ORM.
2. Với cài đặt nhạy cảm (SSO, IP allowlist, data residency, retention, audit export), định nghĩa **action và phê duyệt riêng**.
3. Tenant/owner và các khóa hệ thống chỉ được thay qua workflow có thẩm quyền, không qua một PATCH chung.
4. Guard version/ETag, audit before/after theo phạm vi cần thiết nhưng không log secret.
5. Thử duplicate field, nested path, JSON Patch và cách viết khác để không bypass parser.

**Một tenant admin có thể chỉnh field A nhưng không có quyền field B.** Function-level permit trên `tenant:settings:update` không tự cho ghi toàn bộ cấu hình.

## 15. Background job, queue, automation và service-to-service

Role tenant admin có thể khởi tạo job như `tenant:members:export` hoặc `tenant:reindex`, nhưng worker cần quyền riêng:

```mermaid
sequenceDiagram
    actor A as Lan, admin North
    participant API as Tenant API / PEP
    participant PDP as PDP
    participant DB as Tenant/Job DB
    participant Q as Queue
    participant W as Worker / PEP
    A->>API: POST /tenants/North/members/export
    API->>DB: Load role Lan@North + tenant facts
    API->>PDP: tenant:member:export cho North?
    PDP-->>API: PERMIT / DENY
    alt PERMIT
        API->>DB: Create job bound actor+tenant+action+expiry
        DB-->>Q: Outbox relay jobId
        Q->>W: jobId
        W->>DB: Load trusted job; revalidate actor/scope
        W->>PDP: service principal + export action + fields
        PDP-->>W: PERMIT / DENY
        W->>DB: Chỉ đọc/export member của North nếu PERMIT
    else DENY
        API-->>A: Không tạo job
    end
```

Worker chạy với service identity có quyền đọc database **không được** xuất tất cả tenant dựa vào message `{"tenantId":"*"}`. Chỉ dùng message như pointer tới **job record server tạo**, có actor, action, scope, object/field set, TTL và phiên bản.

Nếu một job được enqueue khi Lan là admin North nhưng Lan bị gỡ quyền trước khi worker chạy, hợp đồng quyền phải xác định có **revalidate lúc execute** hay grant ủy quyền có thời hạn được cấp hợp lệ lúc enqueue. Với dữ liệu nhạy cảm, nên kiểm tra lại theo chính sách hiệu lực; không dùng `PERMIT` cũ vô thời hạn.

**Cron/system job** không cần giả mạo `requestedBy=superadmin`. Nó phải có workload principal, tenant allowlist, action và giới hạn tài nguyên riêng. Service-to-service gRPC cũng cần PEP; private network hoặc mTLS chỉ chứng minh kênh/định danh, không tự cấp business permission.

## 16. Revocation, role activation và concurrency

Một số tình huống vòng đời:

| Sự kiện | Rủi ro | Hành vi cần thiết |
| --- | --- | --- |
| Lan mất role tenant_admin North | Token/session cũ vẫn báo admin | Revalidate grant theo hợp đồng thu hồi |
| Tenant North bị suspended | Admin vẫn đổi role/đọc dữ liệu | Từ chối action không được phép trong trạng thái suspended |
| Lan chuyển UI sang South | Role admin North bị giữ trong active set | Active roles phải ràng buộc tenant/session |
| Người nhận M42 bị chuyển/gỡ membership | Cập nhật nhầm membership stale | Scoped lookup + version/CAS/recheck |
| Hai admin đồng thời đổi role M42 | Ghi đè không kiểm soát | Lock/version và conflict handling |
| Hai admin cùng gỡ admin cuối | Mất mọi người quản trị tenant | Transaction/constraint đếm/khóa chính xác |
| Cấp role rồi phát event lỗi | Cache còn role cũ, audit sai | Transactional outbox và invalidation/version |
| Truy vấn PIP timeout | Backend coi thiếu dữ kiện là cho phép | Fail closed, log và retry có kiểm soát |

**Độ mới quyền:** JWT được ký hợp lệ vẫn có thể chứa role đã bị thu hồi. Nếu cần thu hồi nhanh, phải dùng token ngắn hạn, introspection, authz epoch, invalidate cache hoặc cơ chế tương đương tùy yêu cầu. TTL đơn thuần **không bảo đảm revoke tức thời**.

**Concurrency:** Quyết định `PERMIT` ở T1 không tự đảm bảo cập nhật an toàn ở T2. Những thao tác cấp/gỡ quyền phải xét tại commit, có transaction/conditional write và đồng bộ thay đổi grant. Với dữ liệu quyền nằm ở nhiều service, xác định rõ **điểm hiệu lực** và consistency guarantees; không giả định một DB lock bảo vệ quyền ở PIP bên ngoài.

## 17. Các anti-pattern tenant admin điển hình

| Thiết kế sai | Lỗ hổng | Cách sửa |
| --- | --- | --- |
| `if (user.isAdmin) allow()` | Global privilege từ role chỉ có ở một tenant | `isTenantAdmin(userId, tenantId, action)` có nguồn tin cậy |
| Tin `X-Tenant-Id` hoặc body `tenantId` là quyền | Caller tự chọn tenant khác | Nạp membership theo authenticated actor và resource tenant |
| `UPDATE memberships SET role... WHERE id=:id` | Sửa member tenant khác qua Object ID | Thêm `tenant_id` + policy + guard |
| Admin có thể assign mọi role tên bất kỳ | Tự nâng platform/owner/admin privilege | Grant ceiling, role enum, workflow riêng |
| Admin đổi role chính mình qua API chung | Self-escalation, SoD bypass | Cấm self change trong workflow thường |
| Admin có thể remove owner/admin cuối | Tenant không còn người quản trị | Constraint/transaction + workflow chuyển quyền |
| `tenant_admin` được xem toàn bộ document/billing/HR | Bỏ qua ACL và field-level | Action/resource/field policy tường minh |
| Cả tenant North/South dùng cache `isAdmin(userId)` | Cross-tenant privilege leak | Cache key ràng buộc tenant/grant version |
| Dùng DB connection RLS với tenant cũ | Rò dữ liệu qua pooled connection | Thiết lập context chính xác mỗi transaction |
| Worker nhận tenant từ queue và chạy quyền root | Confused deputy, cross-tenant export | Job record + workload principal + revalidation |
| Role bị revoke nhưng session vẫn active vô hạn | Quyền stale | Invalidation/epoch/short TTL theo rủi ro |
| UI chặn nút nhưng REST/gRPC không check | BFLA | PEP phía server mọi đường gọi |
| PAP thay đổi policy không được audit | Không truy nguyên ai mở quyền | Version, approval, audit policy changes |

**Câu hỏi kiểm tra kiến trúc:** Nếu một tenant admin sửa URL từ `/tenants/North` sang `/tenants/South`, hoặc đổi `memberId` thành ID người của South, liệu hệ thống vẫn chặn ở PDP **và** DB/transaction không? Nếu chỉ có UI cấm thao tác, tenant isolation chưa được đảm bảo.

## 18. Audit, phát hiện bất thường và quyền riêng tư

Lệnh quản trị quyền phải có audit riêng, không chỉ log request chung:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `requestId`, `timestamp` | ID server, giờ server | Nối API, PDP, DB, outbox |
| `actorId`, `principalType` | `user:lan`, `user` | Ai thực hiện yêu cầu |
| `tenantId` | North | Scope quản trị |
| `action` | `tenant:member:role:set` | Chức năng đang xin |
| `targetMembershipId`, `targetSubjectId` | M42, `user:minh` | Đối tượng quản trị |
| `oldRole`, `newRole` | viewer → editor | Thay đổi grant |
| `policyVersion`, `authorizationEpoch` | `v1`, epoch N | Lý do/quyền khi quyết định |
| `decision`, `reason` | `DENY`, `ROLE_OUTSIDE_DELEGATION_CEILING` | Truy nguyên quyết định |
| `executionOutcome` | `committed`, `blocked`, `conflict` | Phân biệt PDP permit với commit |
| `approvalId`, `ticketId` (nếu cần) | Ref được xác minh | Kiểm toán JIT/ownership transfer |

Đừng log password/token, MFA recovery code, private notes, IBAN hoặc toàn bộ user profile. Actor khác tenant không nên nhìn thấy audit chứa thông tin South qua một response North. API public có thể trả lỗi chung `403`/`404`, còn reason chi tiết được giữ trong audit bảo vệ.

Giám sát các tín hiệu: nhiều lần thử `tenantId` khác nhau, nhiều `DENY` do `ROLE_OUTSIDE_DELEGATION_CEILING`, yêu cầu nâng role chính mình, thay admin cuối, bất thường về invite, số lần break-glass, ủy quyền hết hạn nhưng vẫn sử dụng, hoặc request tài nguyên thuộc tenant khác.

## 19. Ma trận kiểm thử Tenant admin

**Fixture:** Lan có membership `tenant_admin@North` active; tại South Lan chỉ là `viewer@South`. Hòa là `tenant_admin@South`. Minh là `viewer@North` với membership M42; Bình là `editor@South` có M99. Owner North là Ngọc, membership đặc biệt không được thay qua role-set thường. User và tenant đang active, MFA của Lan được IdP xác minh 2 phút trước trừ khi test nêu khác. Endpoint role-set chỉ cho admin North/South chỉnh **viewer ↔ editor** trên người khác cùng tenant.

| Ca | Request / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Lan đổi Minh (M42) viewer → editor ở North | Có thể `PERMIT` nếu transaction guard đạt |
| 2 | Lan đổi M42 editor → viewer ở North | Có thể `PERMIT`, audit before/after |
| 3 | Lan dùng role admin North để đổi M99 tại South | `DENY`, không cập nhật Bình |
| 4 | Lan gọi `/tenants/South/members/M99/role` khi là viewer South | `DENY` |
| 5 | Hòa admin South muốn sửa M42 ở North | `DENY` |
| 6 | Lan gửi path North nhưng target M99 thuộc South | `404`/`DENY`, không cập nhật |
| 7 | Body tự khai `actorId=Hòa`, token là Lan | Không mượn identity Hòa; reject input thừa |
| 8 | Body `role=tenant_admin` cho Minh | `DENY`/reject, không bypass grant ceiling |
| 9 | Body `role=tenant_owner` | `DENY`/reject, dùng workflow ownership riêng |
| 10 | Body `role=platform_admin` | Reject, không có permission platform |
| 11 | Lan đổi role của chính mình | `DENY`, cấm self change thường |
| 12 | Lan muốn đổi role owner Ngọc | `DENY` qua endpoint thường |
| 13 | Hệ thống cho xóa admin cuối cùng | Không đạt; phải bảo vệ trạng thái tenant |
| 14 | Admin North xóa user thuộc South qua ID trong URL | `DENY`, không xóa |
| 15 | Role admin North của Lan bị revoke | Không được tiếp tục role-set sau khi revoke có hiệu lực |
| 16 | JWT còn claim admin nhưng membership DB không còn | `DENY` theo hợp đồng freshness/revoke |
| 17 | Actor account disabled | `DENY` |
| 18 | Tenant North suspended | `DENY` theo policy |
| 19 | M42 membership expired/inactive | `DENY`; không hồi sinh qua role-set thường |
| 20 | MFA Lan đã 30 phút trước | `DENY` khi policy yêu cầu trong 5 phút |
| 21 | Client gửi `mfaVerified=true` trong body | Không làm hợp lệ MFA |
| 22 | M42 đổi version giữa check và UPDATE | Conflict, không ghi đè |
| 23 | Hai admin đồng thời đổi role M42 | Mỗi commit có version/lock đúng; không lost update |
| 24 | PIP/PDP/DB timeout | Không có `PERMIT` cuối, không cập nhật |
| 25 | Policy grant ceiling đổi trước commit | Không dùng `PERMIT` stale trái hợp đồng hiệu lực |
| 26 | Lan xem membership list North | Chỉ trả North và field projection được phép |
| 27 | Lan xem membership list South | `DENY`, không dùng quyền North |
| 28 | Lan có `tenant:member:list`, thử xuất payroll/PII | Không tự `PERMIT` `tenant:data:export`/field-level |
| 29 | Lan PATCH settings thường với `ownerUserId` | Reject mass assignment |
| 30 | Lan PATCH settings thêm `securityPolicy=disabled` | Cần action/policy riêng, không tự cho qua |
| 31 | Admin mời role `platform_admin` ở North | `DENY`, không phát invitation có quyền cao |
| 32 | Invitation North được dùng để nhận quyền South | `DENY` do token/scope mismatch |
| 33 | Invitation expired/revoked được accept | Không tạo membership |
| 34 | Worker dùng job `tenantId=South` tự khai trong message North | Không tin message, không xử lý cross-tenant |
| 35 | Cache `isAdmin(Lan)` trả true khi Lan vào South | Không đạt; cache phải scope tenant |
| 36 | Pooled DB connection giữ RLS tenant North cho request South | Không đạt; context per request/transaction |
| 37 | API trả `403` nhưng DB đã đổi M42 | Không đạt; side effect phải không xảy ra |
| 38 | Audit North trả cả log hành động South | Không đạt; audit cần tenant scope và field policy |
| 39 | Support operator thiếu ticket/TTL, dùng break-glass | `DENY`, không bypass chỉ vì staff |
| 40 | GraphQL/gRPC mutation role-set bỏ qua REST middleware | Không đạt; service PEP phải enforce tương đương |

### Kiểm thử theo lớp

1. **Unit PDP:** subject/role/tenant, target role grant ceiling, self-change, owner protection, MFA, expiry, unknown action, thiếu/null facts.
2. **API integration:** thay `tenantId` path/body, `memberId` cross-tenant, role ngoài allowlist, extra field, MFA giả; assert **DB membership và audit** không có thay đổi trái quyền.
3. **DB/RLS:** kiểm tra composite tenant filter, pooled connection, RLS context và query builder; tránh transaction/test khác chia sẻ tenant context.
4. **Concurrency/revocation:** revoke admin, disable tenant, hai thay role đồng thời, remove admin cuối, CAS conflict, stale cache.
5. **Đường vào khác:** REST/GraphQL/gRPC, invite accept, queue/worker, export, search, logs, admin panel; không đường bypass.
6. **Privacy:** response và audit đúng tenant, các field nhạy cảm không xuất hiện trong danh sách/thống kê/tracing.

**Không dừng ở status code.** Trường hợp bị từ chối phải xác nhận **không có DB write, event, invitation, export hay side effect nào**. Trường hợp cho phép phải kiểm chứng **đúng target, đúng tenant, đúng role được cấp và audit outcome đã commit**.

## 20. Bài tập tình huống

Một công ty SaaS có tenant North và South. Lan là tenant admin North, viewer South. Hòa là tenant admin South. Minh là editor North; Ngọc là owner North. Nhiệm vụ quản trị thường chỉ được cấp viewer/editor cho thành viên thường, không đổi owner/admin hoặc platform role.

1. Lan dùng endpoint role-set ở South, body khai `tenantId=North`, `role=editor`. Được không?
2. Lan là admin North và muốn đọc một tài liệu private thuộc North do Minh sở hữu nhưng không share cho Lan.
3. Lan gửi body `{"role":"platform_admin"}` để cấp role cho Minh ở North.
4. Lan đổi role chính mình sang `tenant_owner` bằng PATCH role-set.
5. Hòa có quyền admin South, biết ID membership của Minh ở North và dùng endpoint South.
6. Lan mời người dùng vào North với role editor; người được mời dùng invitation link sau khi invitation hết hạn.
7. Hai admin muốn xóa hai admin còn lại, làm tenant không có admin. Phải xử lý ra sao?
8. Worker nhận job export danh sách member North, nhưng message bị sửa thành `tenantId=South`.
9. JWT của Lan vẫn chứa `tenant_admin@North` sau khi admin khác đã revoke role Lan.

**Đáp án tham khảo:**

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | `DENY` | Permission đánh giá theo **tenant đích South**; body không chứng minh quyền North/South |
| 2 | Không tự được đọc; cần `document:read` và ACL/object policy | Tenant admin quản lý tổ chức không mặc nhiên bypass dữ liệu private |
| 3 | `DENY` | Grant ceiling không có platform role |
| 4 | `DENY` | Self-escalation/ownership phải qua workflow riêng |
| 5 | `DENY`/`404` | Target member thuộc North, không thể bị cập nhật bằng quyền South |
| 6 | Từ chối accept; tạo lời mời mới sau reauthorization | Invitation có scope và expiry |
| 7 | Dùng transaction/constraint và workflow chuyển owner/admin | Bảo toàn khả năng quản trị, tránh race |
| 8 | Worker chỉ tin job record và xác minh workload/scope | Message là selector, không phải quyền |
| 9 | Không tiếp tục admin sau mốc revoke có hiệu lực | Token hợp lệ không chứng minh grant còn mới |

## 21. Checklist thiết kế và kiểm thử

- [ ] Tenant admin là **role có tenant scope**, không dùng `isAdmin` global.
- [ ] Authentication khác authorization; tenant/path/target ID từ client không tự tạo quyền.
- [ ] Mỗi action quản trị có permission riêng, không chỉ `admin:all`.
- [ ] PDP kiểm tra actor, tenant, target, trạng thái, role, expiry và context.
- [ ] Chỉ cấp role trong **delegation ceiling**; bảo vệ owner, admin và self-role change.
- [ ] Membership query/update có **tenant filter**, version và transaction guard.
- [ ] Không thể bỏ qua PEP qua UI bypass, REST/GraphQL/gRPC/worker.
- [ ] Role admin không mặc nhiên đọc mọi object/field/PII.
- [ ] Invite, remove, owner transfer, delete tenant và support access có workflow riêng.
- [ ] Bảo vệ last-admin/owner và concurrency.
- [ ] Thu hồi role, stale token/cache, tenant switch và policy change được kiểm thử.
- [ ] Audit ghi actor, action, tenant, target, quyết định, outcome, không ghi secret.
- [ ] Query/list/export/cache/search/RLS bảo vệ cross-tenant và dữ liệu nhạy cảm.
- [ ] Test không chỉ status mà còn DB, outbox, invitation và file kết quả.

## 22. Ghi nhớ

**Tenant admin chỉ có quyền quản trị trong phạm vi tenant được cấp.** Role `tenant_admin@North` **không** cấp đặc quyền South hoặc quyền platform, và cũng **không** tự cho phép đọc mọi object/field của North. Cần phân quyền theo **subject – action – resource – context**, kết hợp RBAC, ABAC, owner/ACL và tenant; ánh xạ action phía server, đọc membership/target bằng dữ kiện tin cậy, kiểm tra **grant ceiling** khi cấp role và giữ bất biến tại lúc commit. Không tin tenant ID, role, subject ID do client hoặc queue tự khai. Để bảo vệ tenant isolation và least privilege, hệ thống cần **deny by default, thu hồi quyền, bảo vệ admin/owner, audit, kiểm thử cross-tenant và concurrency** trên mọi đường thực thi.
