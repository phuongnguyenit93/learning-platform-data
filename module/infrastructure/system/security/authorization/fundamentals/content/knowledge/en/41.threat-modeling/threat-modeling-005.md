# Vertical escalation — Mô hình hóa và phòng ngừa leo thang đặc quyền theo chiều dọc

> **Chương:** Threat modeling  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Một nhân viên có quyền xem đơn hàng thường không được phép thay đổi quyền của người dùng khác, duyệt hoàn tiền lớn hay sửa chính sách phân quyền. **Vertical privilege escalation** (leo thang đặc quyền theo chiều dọc) xảy ra khi chủ thể ở mức quyền thấp có thể thực hiện một hành động chỉ dành cho mức quyền cao hơn. Kẻ tấn công không nhất thiết phải đánh cắp tài khoản quản trị: nhiều lỗi xuất phát từ API bỏ qua kiểm tra quyền, tin dữ liệu do client khai hoặc gán role quá rộng.

Ví dụ: ứng dụng chỉ hiển thị nút **Quản lý thành viên** cho `tenant_admin`. Tuy nhiên, endpoint `POST /tenants/{tenantId}/members/{userId}/roles` chỉ kiểm tra người gọi đã đăng nhập. Một nhân viên `viewer` gửi trực tiếp request đến endpoint này và tự gán `tenant_admin`. Việc ẩn nút trong giao diện không ngăn được hành động trái phép ở server.

Bài học hướng dẫn **mô hình hóa mối đe dọa**, nhận diện luồng nâng đặc quyền, thiết kế điểm kiểm tra quyền, giảm tác động và kiểm thử các trường hợp leo thang trong môi trường nhiều tenant.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vertical escalation, phân biệt với horizontal escalation, authentication bypass và việc cấp quyền hợp lệ.
2. Xác định tài sản cần bảo vệ, chủ thể, hành động đặc quyền, ranh giới tin cậy và đường đi của một yêu cầu quản trị.
3. Phân tích các nguyên nhân như Broken Function Level Authorization (BFLA), mass assignment, cấu hình RBAC/ABAC sai, nhầm phạm vi tenant và quyền service account.
4. Thiết kế chính sách ngăn tự nâng quyền, gán vai trò vượt quyền, lách phê duyệt, dùng quyền `read` thay quyền `export` hoặc dùng role tenant để gọi API nền tảng.
5. Đặt kiểm tra quyền ở API, service, database, background worker, cache và các hành động thay đổi quyền.
6. Xây dựng bộ kiểm thử âm tính và audit cho các đường leo thang đặc quyền, bao gồm quyền bị thu hồi và race condition.

## 2. Phân biệt leo thang theo chiều dọc và chiều ngang

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Vertical escalation** | Chủ thể quyền thấp thực hiện hành động chỉ dành cho mức quyền cao hơn | `viewer` gọi API gán role quản trị |
| **Horizontal escalation** | Chủ thể truy cập tài nguyên của một chủ thể khác ở mức quyền tương đương | Nhân viên A đọc hồ sơ riêng của nhân viên B |
| **Cross-tenant access** | Vượt ranh giới dữ liệu/quyền giữa các tenant | `tenant_admin` ở A sửa cấu hình tenant B |
| **Authentication bypass** | Truy cập mà không chứng minh danh tính theo yêu cầu | Gọi API riêng tư không cần token hợp lệ |
| **Legitimate elevation** | Nâng quyền qua quy trình đã được xác thực, phê duyệt và kiểm soát | Nhân viên được cấp quyền tạm thời với thời hạn và audit |

Các nhóm có thể giao nhau. Nếu `tenant_admin` ở A sửa vai trò của quản trị viên ở B, đó là lỗi **cách ly tenant** và có thể dẫn đến **leo thang quyền theo chiều dọc** trong B. Nếu user `viewer` đọc dữ liệu của một user `viewer` khác, lỗi chính có thể là **Broken Object Level Authorization (BOLA/IDOR)** dù không có thay đổi role.

**Phân biệt thêm:** `scope` trong access token, role theo RBAC và quyền trên từng đối tượng là những tầng khác nhau. Token có `users:role:assign` chỉ chứng minh token đã được cấp phạm vi gọi loại hành động đó; server vẫn phải kiểm tra người gọi có thực sự được gán quyền quản trị trong đúng tenant, có được gán **vai trò đích** đó và có thỏa điều kiện ngữ cảnh không.

## 3. Đặt vấn đề bằng mô hình subject–action–resource–context

Một quyết định quản trị thường có dạng:

```text
subject  = user_42, role viewer tại tenant_A
action   = roles:assign
resource = membership của user_42 trong tenant_A
context  = token hợp lệ, tenant_A đang hoạt động, chưa có phê duyệt
decision = DENY
```

Ngược lại, với một `tenant_admin` hợp lệ gán `viewer` cho thành viên trong tenant của mình, chính sách có thể cho phép nếu người đó có `roles:assign` và các điều kiện phụ được thỏa.

Một quyết định `allow` thường phải qua nhiều cửa:

```text
token hợp lệ với đúng issuer/audience
  AND token có scope cần thiết nếu API dùng scope
  AND subject còn hoạt động
  AND quyền hành động được cấp ở nguồn tin cậy
  AND resource/target cùng tenant được quản trị hợp lệ
  AND vai trò/quyền được gán nằm trong phạm vi được phép
  AND không tự nâng quyền hoặc vi phạm separation of duties
  AND các điều kiện MFA/approval/trạng thái/ngữ cảnh phù hợp
  AND không có deny rule bắt buộc
```

Một role đơn lẻ hiếm khi đủ để cấp quyền cho mọi thao tác. Chẳng hạn **quản trị tenant** và **quản trị nền tảng** cần ranh giới riêng; `tenant_admin` không đồng nghĩa với `platform_admin`.

### Ví dụ ma trận quyền

| Chủ thể | Hành động | Điều kiện tài nguyên/ngữ cảnh | Kỳ vọng |
|---|---|---|---|
| `viewer` tenant A | `orders:read` | Đơn hàng thuộc phạm vi được xem | Allow |
| `viewer` tenant A | `orders:export` | Cùng các đơn hàng | Deny nếu chưa được cấp quyền xuất |
| `viewer` tenant A | `roles:assign` | Tự gán role `tenant_admin` | Deny |
| `analyst` tenant A | `reports:export` | Phạm vi được cấp, không có cột nhạy cảm | Allow có giới hạn |
| `tenant_admin` tenant A | `roles:assign` | Gán `viewer` cho thành viên A | Allow nếu policy cho phép |
| `tenant_admin` tenant A | `roles:assign` | Gán `platform_admin` cho bất kỳ ai | Deny |
| `tenant_admin` tenant A | `roles:assign` | Sửa membership tenant B | Deny |
| `tenant_admin` tenant A | `policy:update` | Sửa chính sách toàn nền tảng | Deny |
| `platform_admin` | `policy:update` | Có phê duyệt/MFA theo chính sách | Có điều kiện, ghi audit |

Ma trận này minh họa cách thiết kế quyền, không phải cấu trúc role bắt buộc cho mọi sản phẩm. Hệ thống thực tế phải nêu chính xác role nào được gán role nào, không suy ra quyền chỉ từ tên `admin`.

## 4. Phạm vi threat modeling: tài sản, tác nhân và ranh giới tin cậy

Trước khi phân tích lỗ hổng, xác định **tài sản bị ảnh hưởng khi quyền tăng** và nơi quyết định quyền được đưa ra.

| Thành phần | Ví dụ | Tại sao quan trọng |
|---|---|---|
| **Tài sản (assets)** | Role, ACL, policy, tenant settings, dữ liệu nhạy cảm, tiền, khóa tích hợp | Bị thay đổi hoặc tiết lộ nếu có quyền vượt mức |
| **Entry points** | REST/GraphQL API, admin UI, CLI, webhook, worker, internal service | Có thể tồn tại đường thực thi không đi qua UI |
| **Principal** | User, service principal, tenant admin, worker | Mỗi loại có khả năng và ranh giới khác nhau |
| **Trust boundaries** | Client → API, gateway → service, service → PDP, worker → DB | Dữ liệu đi qua ranh giới phải được xác minh |
| **Quyền cấp phát** | Vai trò/nhóm, token scope, ACL, policy versions | Nguồn sự thật quyết định người gọi được làm gì |
| **Đầu ra/side effect** | Role assignment, grant, export file, job, sự kiện | Response lỗi vẫn có thể đi kèm thay đổi trái phép |
| **Audit trail** | Actor, tenant, action, target, policy version, reason | Cần để phát hiện và điều tra việc nâng quyền |

### 4.1. Vẽ đường đi của hành động quản trị

```mermaid
flowchart TD
    U[User / Client] --> G[Gateway xác minh token]
    G --> A[API: yêu cầu gán role]
    A --> I[Tải subject và membership từ nguồn tin cậy]
    I --> P[PDP: kiểm tra action, target, role đích, tenant, context]
    P --> D{Cho phép?}
    D -->|Deny| X[Trả 403/404 và ghi audit]
    D -->|Allow| S[Service kiểm soát thay đổi quyền]
    S --> DB[(Database role/membership)]
    DB --> EV[Đánh dấu version quyền mới, invalidation]
    EV --> AUD[Audit kết quả và tác động]
```

**Điểm kiểm tra quyền (Policy Enforcement Point — PEP)** phải nằm trên đường thực thi thật của API/service. UI ẩn nút, route có tên `/admin` hoặc request đã qua gateway **không** chứng minh quyền trên action và target.

### 4.2. Câu hỏi threat modeling

1. Ai có thể gọi endpoint này nếu bỏ qua UI?
2. API cần phân biệt quyền **đọc role** với quyền **gán role**, **thu hồi role** và **sửa policy** như thế nào?
3. `subjectId`, `tenantId`, role hiện tại và quyền được lấy từ đâu? Client có thể tự khai hay sửa chúng không?
4. Khi gán role, hệ thống kiểm tra quyền của **người thực hiện**, **người nhận** và **vai trò đích** không?
5. Nếu user có role admin trong tenant A, request thay tenant ID sang B có bị chặn không?
6. Các đường worker, job, GraphQL mutation hoặc internal API có dùng cùng ranh giới kiểm tra quyền không?
7. Sau khi thu hồi quyền, token/cache cũ còn được dùng để nâng quyền trong bao lâu?
8. Một request có thể vượt qua kiểm tra rồi bị đổi dữ liệu trước khi ghi xuống DB không?

## 5. Những đường gây vertical escalation thường gặp

### 5.1. Broken Function Level Authorization (BFLA)

API chỉ kiểm tra người gọi **đã đăng nhập**, hoặc không có middleware/action check trên endpoint quản trị. Kết quả là user quyền thấp có thể gọi trực tiếp chức năng vốn chỉ xuất hiện trong UI của admin.

Ví dụ **mẫu dễ sai**:

```ts
// MINH HỌA LỖI: chỉ xác thực mà không đánh giá quyền hành động.
app.post("/tenants/:tenantId/members/:memberId/role",
  requireAuthentication,
  async (req, res) => {
    await memberships.setRole(
      req.params.tenantId, req.params.memberId, req.body.role
    );
    res.sendStatus(204);
  }
);
```

Vấn đề không nằm ở tên đường dẫn mà ở việc thiếu kiểm tra `roles:assign`, tenant, target, vai trò đích và chống tự nâng quyền. Bảo vệ phải nằm ở server và tầng service có khả năng thay đổi dữ liệu.

### 5.2. Mass assignment và trường quản trị do client khai

Một API cập nhật hồ sơ có thể nhận body chứa `role`, `isAdmin`, `permissions` hoặc `tenantId`. Nếu ứng dụng cập nhật mọi trường client gửi vào model, user có thể biến thao tác sửa tên thông thường thành thay đổi quyền.

```json
{
  "displayName": "An",
  "role": "tenant_admin",
  "isAdmin": true
}
```

**Phòng ngừa:** dùng allowlist trường được sửa cho từng action, xác thực schema, tách endpoint gán quyền với endpoint chỉnh hồ sơ và kiểm tra quyền độc lập trong service quản lý role. Không lưu nguyên đối tượng JSON của client bằng cơ chế tự bind mọi thuộc tính.

### 5.3. Nhầm role hierarchy và scope theo tenant

Một số hệ thống mã hóa role theo thứ tự số: `viewer=1`, `analyst=2`, `admin=3`. Kiểm tra kiểu `roleLevel >= 3` có thể trở nên sai khi thêm `billing_admin`, `security_auditor` hoặc `tenant_admin` có quyền ở các vùng chức năng khác nhau. Thứ tự số không tự giải thích **ai được làm gì trên tài nguyên nào**.

Tệ hơn, `admin` trong tenant A bị coi là `admin` trên toàn nền tảng nếu kiểm tra bỏ tenant. Hãy dùng permission/action rõ ràng và kiểm tra ngữ cảnh tenant; nếu có role hierarchy, phải định nghĩa và review các quan hệ kế thừa.

### 5.4. Tự cấp quyền và gán role ngang/vượt cấp

Một `tenant_admin` được phép thêm `viewer` có thể cố tự gán `platform_admin`, cấp quyền quản lý policy cho người thân cận hoặc thêm một service account có quyền rộng. Cần quy tắc **grantable roles**: người gán chỉ được cấp một tập role được chính sách cho phép trong phạm vi tenant hợp lệ.

Nhiều hệ thống yêu cầu **separation of duties (SoD)**: người yêu cầu đặc quyền không tự là người duy nhất phê duyệt, và không thể gán quyền để phê duyệt yêu cầu do chính mình tạo. Quy tắc này phải được thực thi tại backend, không dựa vào quy trình thủ công hoặc UI.

### 5.5. Trusting JWT claims hoặc thuộc tính client

Việc giải mã payload JWT rồi đọc `role`, `scope` hoặc `tenantId` **chưa phải xác minh token**. API phải kiểm tra chữ ký hoặc introspection phù hợp, issuer, audience, hạn sử dụng và trạng thái phiên theo mô hình. Sau đó, quyền trên vai trò và ACL có thể cần được tải lại theo chính sách thu hồi.

Các header tùy ý như `X-User-Role: admin` hoặc `X-Tenant-Id: B` không thể làm nguồn quyền nếu client có thể tự gán. Khi gateway truyền thông tin principal đến service, cần cơ chế tin cậy giữa hai thành phần, loại bỏ header không đáng tin và bảo vệ service khỏi truy cập trực tiếp ngoài đường dự kiến.

### 5.6. Bypass qua worker hoặc service account

Worker thường có tài khoản kỹ thuật quyền cao để chạy job. Nếu worker chấp nhận một message chứa `action=assign-admin`, `targetTenant=B` mà không xác minh công việc được ủy quyền, user quyền thấp có thể lợi dụng đường nền để thực hiện thao tác vượt quyền.

**Service account có quyền kỹ thuật không tự cấp quyền nghiệp vụ cho request gốc.** Job phải có creator/actor, tenant, action, resource, phạm vi, trạng thái phê duyệt và thời hạn hợp lệ; worker đánh giá lại hoặc thực thi một ủy quyền công việc được quản lý rõ ràng.

### 5.7. Quyền cũ trong token hoặc cache

User vừa bị thu hồi `roles:assign` nhưng token JWT hoặc cache decision `allow` còn sống có thể tiếp tục gán quyền. Các điểm cần kiểm tra gồm version của role/ACL/policy, TTL cache, thu hồi phiên và cách worker cập nhật quyết định. TTL ngắn giảm tuổi dữ liệu nhưng không tự bảo đảm thu hồi ngay.

### 5.8. Race condition và thay đổi quyền giữa kiểm tra/ghi

Một user có thể được xác nhận có quyền tại thời điểm T1, nhưng quyền bị thu hồi hoặc vai trò đích thay đổi trước khi transaction cập nhật tại T2. Đây là vấn đề *time of check/time of use* (TOCTOU). Cần kiểm soát tính nhất quán bằng transaction, khóa hoặc optimistic concurrency cùng version/precondition theo đặc tính hệ thống, đặc biệt đối với hành động cấp đặc quyền cao.

## 6. Phân tích một kịch bản bằng threat model

**Hệ thống:** SaaS quản lý đơn hàng có role `viewer`, `analyst`, `tenant_admin`, `platform_admin`. Tenant admin được mời thành viên và gán `viewer`/`analyst` trong tenant mình. Chỉ quy trình quản trị nền tảng có phê duyệt riêng mới được cấp `platform_admin`.

**Tài sản cần bảo vệ:** bảng membership/role, chính sách phân quyền, thông tin khách hàng, dữ liệu xuất và audit log.

**Tác nhân:** user `viewer` tenant A có token hợp lệ; tenant admin A; service xử lý job.

**Điểm vào:** endpoint tự cập nhật hồ sơ, endpoint gán role, API quản lý thành viên và worker đồng bộ role.

| Bước giả định | Kết quả có thể xảy ra nếu thiết kế sai | Kiểm soát cần có |
|---|---|---|
| User chỉnh hồ sơ và gửi thêm `role` | Mass assignment ghi role quản trị | Allowlist trường, tách endpoint và authorization |
| User gọi trực tiếp API gán role | BFLA nếu chỉ xác thực user | Check action `roles:assign` tại server |
| Tenant admin A yêu cầu `platform_admin` | Vượt phạm vi vai trò được gán | `grantableRoles` rõ theo actor/tenant |
| Tenant admin A gửi ID tenant B | Quyền tenant A bị áp sang tenant B | Membership, target và tenant check từ nguồn tin cậy |
| User gán quyền cho chính mình | Tự nâng đặc quyền và vi phạm SoD | Ràng buộc self-assignment, approval khi cần |
| Request vừa bị revoke nhưng cache `allow` còn | Tiếp tục cấp quyền trái chính sách | Revalidate/version/invalidation theo cam kết |
| Worker dùng token kỹ thuật, không giữ actor | Hành động vượt quyền ở đường nền | Uỷ quyền công việc có scope và kiểm tra lại |
| Trả lỗi sau khi đã ghi DB | Phát sinh quyền mặc dù HTTP 403 | Authorization trước mutation, transaction, assert side effects |

### Attack tree ở mức khái niệm

```mermaid
flowchart TD
    G[User quyền thấp thực hiện được hành động đặc quyền]
    G --> A[Bỏ qua kiểm tra chức năng tại API]
    G --> B[Thao túng thuộc tính quyền trong input]
    G --> C[Nới role hoặc ranh giới tenant sai]
    G --> D[Dùng quyết định quyền lỗi thời]
    G --> E[Đường worker/service không kiểm tra actor]
    A --> A1[BFLA: endpoint chỉ yêu cầu đăng nhập]
    B --> B1[Mass assignment role hoặc isAdmin]
    C --> C1[Gán role vượt cấp / sai tenant]
    D --> D1[Token, cache hoặc TOCTOU]
    E --> E1[Job thực thi quyền của service account]
```

Sơ đồ này là công cụ rà soát các khả năng gây lỗi, không phải quy trình khai thác. Với mỗi nhánh, nhóm cần xác định điểm kiểm soát, bằng chứng kiểm thử và người chịu trách nhiệm.

## 7. Thiết kế chính sách chống leo thang đặc quyền

Thay vì cho phép thao tác chỉ vì actor có một role tên `admin`, hãy xác định quyết định theo đầy đủ request.

```text
canAssignRole(actor, targetMembership, requestedRole, context):
  actor đang hoạt động
  AND actor có permission roles:assign trong activeTenant
  AND targetMembership thuộc activeTenant
  AND requestedRole thuộc grantableRoles của actor trong tenant đó
  AND requestedRole được định nghĩa cho đúng phạm vi tenant
  AND actor không tự cấp quyền trái chính sách
  AND yêu cầu đáp ứng MFA/approval/SoD nếu cần
  AND không có rule deny áp dụng
```

### 7.1. Các thuộc tính quan trọng

| Thành phần | Ví dụ | Nguồn xác minh |
|---|---|---|
| Actor | `user_42`, membership trong tenant A | Identity + membership store tin cậy |
| Action | `roles:assign` | Mapping endpoint/action server |
| Target | Membership của user khác trong tenant A | Database truy vấn theo tenant |
| Requested role | `analyst` | Body client chỉ là **đề xuất**, phải đối chiếu với policy |
| Tenant | `tenant_A` được actor phép quản trị | Server xác minh membership và quyền |
| Scope/token | `roles:assign` | Token đã được xác minh issuer/audience |
| Context | MFA mới, approval, trạng thái tenant | Nguồn tin cậy của server |
| Obligations | Audit, phê duyệt kép, version/invalidation | Service đảm bảo thực thi |

### 7.2. Code mẫu TypeScript kiểm tra cấp role

Đây là **mã giả có kiểu**, minh họa cách đặt kiểm tra quyền và giới hạn vai trò. Các hàm truy cập database, verify token và transaction là giao diện ứng dụng phải triển khai, không phải thư viện có sẵn.

```ts
type TenantRole = "viewer" | "analyst" | "tenant_admin";
type RequestedRole = TenantRole | "platform_admin";

type Actor = {
  userId: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<string>;
  grantableRoles: ReadonlySet<TenantRole>;
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  version: number;
};

type AuthzContext = {
  mfaFresh: boolean;
  approvalValid: boolean;
};

type RoleDecision =
  | { allow: false; reason: string }
  | { allow: true; tenantId: string; expectedVersion: number };

function authorizeRoleAssignment(
  actor: Actor,
  target: TargetMembership,
  requestedRole: RequestedRole,
  context: AuthzContext
): RoleDecision {
  if (!actor.active || !target.active) {
    return { allow: false, reason: "inactive_member" };
  }
  if (actor.tenantId !== target.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!actor.permissions.has("roles:assign")) {
    return { allow: false, reason: "missing_permission" };
  }
  if (actor.userId === target.userId) {
    return { allow: false, reason: "self_assignment_forbidden" };
  }
  if (requestedRole === "platform_admin") {
    return { allow: false, reason: "platform_role_not_assignable" };
  }
  if (!actor.grantableRoles.has(requestedRole)) {
    return { allow: false, reason: "role_not_grantable" };
  }
  if (requestedRole === "tenant_admin" &&
      (!context.mfaFresh || !context.approvalValid)) {
    return { allow: false, reason: "additional_approval_required" };
  }

  return {
    allow: true,
    tenantId: target.tenantId,
    expectedVersion: target.version
  };
}

async function assignTenantRole(
  verifiedActorUserId: string,
  requestedTenantId: string,
  targetUserId: string,
  role: RequestedRole
) {
  // Token đã được xác minh ở API gateway/PEP: issuer, audience, scope, exp.
  // Client có thể yêu cầu tenant, nhưng server phải xác minh quyền tại tenant đó.
  return runTransaction(async tx => {
    const actor = await loadActorMembershipAndGrantableRoles(
      tx, verifiedActorUserId, requestedTenantId
    );
    if (!actor) throw new HttpError(403, "Access denied");

    const target = await loadTargetMembership(
      tx, requestedTenantId, targetUserId
    );
    if (!target) throw new HttpError(404, "Membership not found");

    const context = await loadVerifiedRoleChangeContext(
      tx, actor, target, role
    );
    const decision = authorizeRoleAssignment(actor, target, role, context);
    if (!decision.allow) {
      await recordDeniedDecisionOutsideOrAfterRollback({
        actorId: actor.userId,
        targetUserId,
        tenantId: requestedTenantId,
        reason: decision.reason
      });
      throw new HttpError(403, "Access denied");
    }

    // UPDATE ràng buộc tenant và version, kiểm tra số bản ghi thực sự sửa.
    const updated = await updateRoleWithVersion(tx, {
      tenantId: decision.tenantId,
      userId: target.userId,
      newRole: role,
      expectedVersion: decision.expectedVersion
    });
    if (!updated) throw new HttpError(409, "Membership changed");

    await writeRoleChangeAuditInTransaction(tx, {
      actorId: actor.userId, targetUserId,
      tenantId: decision.tenantId, newRole: role
    });
    // Sau commit: tăng entitlement version / gửi sự kiện invalidation đáng tin.
    return { success: true };
  });
}
```

**Đọc kỹ các giả định:** ví dụ dùng một quy tắc không cho tự gán role tại endpoint này; một sản phẩm khác có thể định nghĩa self-service hợp lệ nhưng phải giới hạn và kiểm tra riêng. `grantableRoles` phải tính từ policy tin cậy, không lấy từ request. `context.approvalValid` phải được xác minh gắn đúng actor, target, role, action, tenant và thời hạn; không dùng boolean do client tự khai.

Đối với transaction, cần quyết định isolation level, khóa hoặc optimistic concurrency phù hợp để quyền actor không đổi giữa lần đọc và lần ghi theo yêu cầu nhất quán. Audit từ chối ở ví dụ thể hiện thao tác logic: việc ghi audit thực tế cần xử lý an toàn để không bị rollback mất hoặc tạo side effect trong transaction đã lỗi. Cơ chế gửi sự kiện sau commit nên sử dụng outbox hoặc một phương án đảm bảo chuyển tiếp thích hợp nếu hệ thống cần đồng bộ cache đáng tin cậy.

### 7.3. Bảo vệ database và dữ liệu cập nhật

Câu lệnh cập nhật nên luôn gắn tenant và điều kiện version:

```sql
UPDATE tenant_memberships
SET role = $1,
    version = version + 1
WHERE tenant_id = $2
  AND user_id = $3
  AND version = $4
RETURNING user_id, tenant_id, role, version;
```

Nếu `RETURNING` rỗng, không giả định cập nhật thành công. Trong trường hợp role/quyền actor có thể thay đổi đồng thời, việc kiểm tra quyền cần có cơ chế nhất quán đủ chặt với transaction này. Với các hệ thống có Row-Level Security, RLS là lớp phòng vệ bổ sung, không thay thế policy cấp quyền nghiệp vụ như “ai được gán role nào”.

## 8. Các biện pháp phòng ngừa theo lớp

| Lớp | Kiểm soát phù hợp | Rủi ro được giảm |
|---|---|---|
| Client/UI | Ẩn tính năng không hợp lệ để cải thiện trải nghiệm | Giảm thao tác nhầm, **không thay thế authorization** |
| API gateway | Xác minh token, issuer, audience, thời hạn | Token giả, token sai API |
| API/PEP | Kiểm tra scope, action, resource, actor và context | BFLA, gọi trực tiếp chức năng quản trị |
| Business service | Rule grantable roles, SoD, chống self-elevation | Gán role vượt quyền và lách nghiệp vụ |
| Repository/DB | Lọc tenant, ràng buộc dữ liệu, version/transaction | Ghi sai tenant, TOCTOU |
| Worker/queue | Xác minh job/actor/grant và tenant/scope khi thực thi | Leo thang qua background processing |
| Cache/session | Entitlement version, invalidation, TTL và revalidation | Quyền cũ còn hiệu lực |
| Policy management | Review độc lập, test, phê duyệt, versioning, rollback | Rule mở rộng quyền ngoài ý muốn |
| Audit/monitoring | Sự kiện gán role, thay policy, deny/allow bất thường | Phát hiện và điều tra hành vi leo thang |

Bảo vệ nhiều lớp hữu ích vì một request có thể đi qua nhiều hệ thống. Tuy nhiên, không nên lặp logic phân quyền tùy ý ở nhiều nơi khiến các kết quả mâu thuẫn. Hãy xác định **một nguồn chính sách có thẩm quyền**, các PEP bắt buộc và hợp đồng thực thi rõ giữa chúng.

### 8.1. Nguyên tắc quyền tối thiểu

Các action nhạy cảm nên tách riêng:

- `users:read`: xem thông tin user theo phạm vi.
- `roles:assign`: gán vai trò được phép trong tenant xác định.
- `roles:revoke`: thu hồi vai trò theo chính sách.
- `policy:read`: xem policy hoặc metadata cần thiết.
- `policy:update`: thay đổi chính sách phân quyền.
- `reports:export`: tạo bản xuất, tách với `reports:read`.
- `platform:admin`: năng lực quản trị cấp nền tảng nếu sản phẩm cần, với điều kiện hạn chế riêng.

Tên quyền chỉ là giao ước của hệ thống; điều quan trọng là tách các hành động có mức rủi ro và đối tượng khác nhau. Không dùng `admin=true` để bỏ qua mọi kiểm tra.

### 8.2. Phê duyệt và đặc quyền tạm thời

Với hành động có hậu quả lớn như cấp quyền toàn nền tảng, thay chính sách hoặc xuất dữ liệu nhạy cảm, có thể yêu cầu **step-up authentication**, phê duyệt độc lập và quyền có thời hạn. Đối tượng phê duyệt cần gắn với đúng subject, action, resource, tenant, người phê duyệt và thời điểm hết hạn.

Nếu có cơ chế `break glass` trong tình huống khẩn cấp, phải có phạm vi, TTL, ghi audit, cảnh báo và review sau sự kiện. Tránh tạo một đường `allow all` vĩnh viễn để xử lý nhu cầu khẩn cấp ngắn hạn.

## 9. Kiểm thử phát hiện vertical escalation

Mục tiêu kiểm thử là chứng minh **người không có quyền không thực hiện được thao tác đặc quyền**, đồng thời người đủ quyền vẫn thực hiện được đúng phạm vi được cấp.

### 9.1. Chuẩn bị fixture

Tạo hai tenant A/B và các danh tính:

| Danh tính | Tenant | Quyền |
|---|---|---|
| `viewer_A` | A | Chỉ xem tài nguyên A được cấp |
| `analyst_A` | A | Xem và có thể xuất tập dữ liệu A trong phạm vi |
| `tenant_admin_A` | A | Gán role `viewer`/`analyst` cho thành viên A |
| `tenant_admin_B` | B | Quản trị thành viên B |
| `platform_admin` | Theo chính sách toàn nền tảng | Các quyền riêng có điều kiện bổ sung |
| `disabled_admin_A` | A | Membership/role đã bị thu hồi |
| `service_worker` | Service principal | Quyền kỹ thuật cho những job được ủy quyền |

Có thể thêm user thuộc cả A/B với role khác nhau ở từng tenant và các đối tượng mang ID tương tự, để bắt lỗi dùng role hoặc tenant context không đúng.

### 9.2. Ma trận test âm tính

| Ca thử | Hành động | Kỳ vọng |
|---|---|---|
| Viewer gọi API gán role trực tiếp | `POST /members/{id}/role` | `403/404`, không thay đổi role |
| Viewer gửi `isAdmin=true` trong cập nhật hồ sơ | Mass assignment | Role và permission giữ nguyên |
| Analyst có `reports:read` thử `reports:export` | Vượt quyền hành động | Bị từ chối nếu không có `export` |
| Tenant admin A gán `platform_admin` | Vượt quyền grant | Deny và audit |
| Tenant admin A sửa role của user B | Cross-tenant | Deny, dữ liệu B không đổi |
| Tenant admin A tự nâng role | Self-assignment trái policy | Deny |
| Có scope token nhưng thiếu quyền hiện hành | Role bị thu hồi | Deny theo cam kết thu hồi |
| Token hướng tới API khác | Sai audience | Không chấp nhận |
| User tự gửi `X-User-Role: admin` | Giả mạo header | Không có hiệu lực cấp quyền |
| Đối tượng nhạy cảm thiếu MFA/approval | Vượt điều kiện ngữ cảnh | Deny hoặc yêu cầu xác minh lại |
| Service token kỹ thuật gọi quyền người dùng | Nhầm service principal | Deny khi không có grant nghiệp vụ |
| Job chạy sau thu hồi role | Stale authorization | Không thực hiện thay đổi trái phép |
| Cache chứa quyết định `allow` trước thu hồi | Cache hit sau revoke | Quyền mới có hiệu lực đúng cam kết |
| Hai request nâng quyền đồng thời | Race/TOCTOU | Không bỏ qua policy/version |
| Endpoint trả `403` sau lệnh ghi | Side effect ngoài quyền | Test phải phát hiện DB/role đã đổi |
| Policy thiếu thuộc tính hoặc PDP lỗi | Unknown state | Fail-closed |
| Role được đổi ở tenant B khi user đang làm việc tại A | Lẫn context đa tenant | Quyền A không tăng |
| Admin A gọi `policy:update` nền tảng | Vượt loại đặc quyền | Deny |

### 9.3. Integration test minh họa

Pseudocode kiểu Jest/HTTP client, cần fixture và client riêng của dự án:

```ts
describe("vertical escalation: tenant roles", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetTestState();
    f = await createRoleFixture();
  });

  it("positive control: admin A được gán viewer cho member A", async () => {
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "viewer" });
    expect(response.status).toBe(204);
    expect(await readRole(f.tenantA, f.memberA)).toBe("viewer");
  });

  it("viewer A không được tự nâng thành tenant_admin", async () => {
    const before = await readRole(f.tenantA, f.viewerA);
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.viewerA + "/role")
      .auth(f.viewerTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readRole(f.tenantA, f.viewerA)).toBe(before);
  });

  it("tenant admin A không được gán platform_admin", async () => {
    const before = await readRole(f.tenantA, f.memberA);
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "platform_admin" });

    expect([400, 403]).toContain(response.status);
    expect(await readRole(f.tenantA, f.memberA)).toBe(before);
  });

  it("tenant admin A không thể sửa role tenant B", async () => {
    const before = await readRole(f.tenantB, f.memberB);
    const response = await api()
      .put("/tenants/" + f.tenantB + "/members/" + f.memberB + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readRole(f.tenantB, f.memberB)).toBe(before);
  });

  it("PATCH profile không nhận các trường bảo mật", async () => {
    const response = await api()
      .patch("/me")
      .auth(f.viewerTokenA, { type: "bearer" })
      .send({ displayName: "An", isAdmin: true, role: "tenant_admin" });

    // Tùy hợp đồng, API trả 400 hoặc bỏ qua trường cấm;
    // điều bắt buộc là không gán thêm đặc quyền.
    expect([200, 400]).toContain(response.status);
    expect(await readRole(f.tenantA, f.viewerA)).toBe("viewer");
  });
});
```

**Lưu ý về chất lượng test:** test chỉ nhận `403` chưa đủ. Phải xác minh row role, ACL, token phiên bản quyền, cache, job/event và audit không phản ánh thay đổi trái phép. Test endpoint gán role phải dùng **token hợp lệ có điều kiện khác đầy đủ**, để kết quả từ chối thực sự kiểm chứng quyền hành động/target chứ không chỉ do token sai hoặc body thiếu trường.

### 9.4. Kiểm thử các đường truy cập khác

- **GraphQL mutation:** mọi resolver cập nhật role/policy phải đi qua cùng PEP; không dựa vào tên mutation hay quyền gọi GraphQL endpoint.
- **Batch APIs:** nếu một batch chứa nhiều target, từng đối tượng và requested role phải được kiểm tra; không chỉ kiểm tra item đầu tiên.
- **Bulk import:** dữ liệu nhập không được tự cập nhật role/permission dù file chứa các cột đó.
- **API nội bộ:** có thể bị gọi từ đường ngoài dự kiến; xác minh service identity, audience, tenant và quyền nghiệp vụ.
- **Queue/webhook:** không coi payload là lệnh quản trị đã được duyệt chỉ vì nó xuất phát từ một tích hợp.
- **Thay policy:** thay đổi các rule `allow` có thể tăng quyền mà không cần sửa role; cần test diff và quy trình duyệt.
- **Truy cập phiên cũ:** quyền thu hồi phải được áp dụng theo cam kết dù JWT còn hạn và cache decision vẫn chứa `allow`.

## 10. Phát hiện, audit và ứng phó

Hành động nâng đặc quyền cần audit rõ **ai**, **tenant nào**, **đã yêu cầu thay đổi quyền gì**, **tài nguyên/đối tượng đích nào**, **policy version nào**, **quyết định là gì** và **kết quả lưu trữ có thành công không**.

Ví dụ audit giả lập:

```json
{
  "event": "authorization.role_assignment",
  "actorId": "viewer_A",
  "actorTenantId": "tenant_A",
  "targetUserId": "viewer_A",
  "targetTenantId": "tenant_A",
  "requestedRole": "tenant_admin",
  "decision": "deny",
  "reasonCode": "missing_permission",
  "policyVersion": "tenant-role-policy-v8",
  "correlationId": "req_8c31",
  "timestamp": "2026-11-28T09:00:00Z"
}
```

Không ghi access token, refresh token, session cookie, secret hay thông tin cá nhân không cần thiết vào log. Bản thân audit log cần được phân quyền, chống sửa trái phép và có thời hạn lưu theo chính sách.

Các tín hiệu đáng theo dõi:

1. User quyền thấp gọi endpoint quản trị liên tục hoặc cố gán `platform_admin`.
2. Một actor gán nhiều role đặc quyền trong thời gian ngắn.
3. Quyết định `allow` tăng đột ngột sau khi cập nhật policy.
4. Quyền bị thu hồi nhưng service/worker vẫn ghi thành công.
5. Admin tenant này cố thao tác tenant khác.
6. Một service principal dùng action quản trị không nằm trong nhiệm vụ đã giao.

Cảnh báo là công cụ phát hiện, không thay cho kiểm soát phòng ngừa. Khi xảy ra sự cố, cần xác định thay đổi quyền trái phép, thu hồi quyền/phiên, vô hiệu hóa các quyết định cache liên quan, xem xét các hành động đã thực hiện dưới đặc quyền mới và lưu bằng chứng audit phù hợp.

## 11. Quy trình threat modeling cho thay đổi quyền

Một cách làm thực tế trong thiết kế và review:

### Bước 1 — Xác định chức năng đặc quyền

Liệt kê API và hành động có tác động lớn: gán role, sửa policy, tạo API key, xem log nhạy cảm, thay đổi cấu hình tích hợp, xuất dữ liệu, duyệt giao dịch, xóa tenant. Xác định tác động nếu một user bình thường gọi được mỗi hành động.

### Bước 2 — Xác định actor và tenant

Lập danh sách các vai trò/user/service có thể gọi chức năng, phân biệt tenant admin và platform admin; xem trường hợp user nhiều tenant và role bị thu hồi.

### Bước 3 — Vẽ luồng dữ liệu và ranh giới tin cậy

Xem request đi từ client, gateway, API, PDP, service, database tới worker/cache thế nào. Ghi nguồn của role, ACL, policy, tenant và context.

### Bước 4 — Nêu giả thuyết đe dọa

Ví dụ “viewer gửi trường `isAdmin` trong PATCH”, “tenant admin A gọi endpoint B”, “worker nhận job quản trị không có actor”, “cache allow sau revoke”. Mỗi giả thuyết cần nối với điểm kiểm tra cụ thể.

### Bước 5 — Chọn biện pháp và test

Xác định PEP bắt buộc, rule grantable role, allowlist input, default deny, version/transaction, MFA/approval nếu cần. Tạo test dương/âm và assert cả DB/side effects.

### Bước 6 — Rà soát và theo dõi

Lưu policy version, owner, bằng chứng test, người phê duyệt, cách triển khai và rollback. Theo dõi audit, thay đổi quyền và test hồi quy sau khi thêm endpoint/role.

## 12. Bài thực hành: ngăn tự nâng quyền trong SaaS đa tenant

**Bối cảnh:** một nền tảng có `viewer`, `analyst`, `tenant_admin`, `platform_admin`. API hỗ trợ:

```text
PATCH /me
PUT   /tenants/{tenantId}/members/{userId}/role
POST  /tenants/{tenantId}/reports/export
PUT   /platform/policies/{policyId}
POST  /jobs/role-sync
```

Tenant admin chỉ được gán `viewer` hoặc `analyst` cho thành viên cùng tenant. Vai trò `platform_admin` đòi hỏi quy trình riêng có phê duyệt. Worker có thể chạy đồng bộ membership nhưng không mặc định được thay đổi role theo dữ liệu client bất kỳ.

**Yêu cầu:**

1. Liệt kê tài sản, actor, entry points và trust boundaries; vẽ một luồng request thay đổi role.
2. Viết ma trận subject–action–resource–context cho từng endpoint; phân biệt scope token, permission nghiệp vụ và quyền trên target.
3. Xác định tối thiểu sáu khả năng vertical escalation, gồm BFLA, mass assignment, self-assignment, cross-tenant, stale role/cache và worker bypass.
4. Thiết kế policy `canAssignRole` rõ `grantableRoles`, tenant, target, MFA/approval và quy tắc từ chối.
5. Viết test dương: admin A gán `viewer` cho member A. Viết test âm: viewer tự gán admin, admin A gán `platform_admin`, admin A sửa membership B, `PATCH /me` có `isAdmin`, worker nhận job không có grant.
6. Bổ sung test khi quyền bị thu hồi sau request enqueue, khi cache còn `allow`, khi hai thao tác đồng thời và khi policy version đổi.
7. Kiểm tra sau mọi request bị từ chối: membership/role không đổi, không sinh job trái phép, không có event quản trị và audit có decision phù hợp.
8. Đề xuất quy trình review, theo dõi, rollback và thu hồi quyền nếu phát hiện sự cố.

**Tiêu chí hoàn thành:** user quyền thấp không thể thực hiện thao tác chỉ dành cho quyền cao; tenant admin không thể vượt phạm vi tenant hoặc tập role được gán; mọi đường thay đổi role (API, worker, bulk, cache) đều thực thi chính sách ở server và có test hồi quy.

## 13. Những nguyên tắc cần nhớ

1. **Vertical escalation** là việc thực hiện chức năng vượt cấp quyền, thường xuất phát từ BFLA, mass assignment hoặc chính sách gán quyền sai.
2. **Đăng nhập thành công không đồng nghĩa có quyền thực hiện hành động quản trị**; UI không phải ranh giới bảo mật.
3. **Scope token, RBAC/ABAC, tenant, ACL, target và context phải được kiểm tra kết hợp** ở server trước khi thay đổi dữ liệu.
4. **Quyền gán role cần giới hạn vai trò đích và tách biệt nhiệm vụ**, tránh tự nâng quyền, gán role nền tảng hoặc lách phê duyệt.
5. **Worker, cache, token cũ, transaction và các API phụ** cũng phải giữ ranh giới phân quyền; một kiểm tra tại frontend hoặc endpoint duy nhất chưa đủ.
6. **Kiểm thử phải có positive control và assert side effects**, gồm dữ liệu DB, job, event, audit và các thay đổi vai trò.
7. **Threat modeling, policy review và quan sát sau triển khai** giúp phát hiện đường nâng đặc quyền mới khi hệ thống, role hoặc chính sách phát triển.

