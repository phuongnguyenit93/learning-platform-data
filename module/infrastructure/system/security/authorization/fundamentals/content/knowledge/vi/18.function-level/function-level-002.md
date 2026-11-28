# Admin endpoint: bảo vệ chức năng quản trị bằng authorization ở server

Một hệ thống quản lý khách hàng có API `POST /tenants/T1/members/U2/roles` để gán vai trò cho thành viên. Giao diện chỉ hiển thị nút **Gán vai trò** với người quản trị, nhưng người dùng thường vẫn có thể tự gửi HTTP request đến API. Nếu backend tin vào việc nút đã được ẩn, chỉ kiểm tra đăng nhập hoặc chấp nhận trường `isAdmin=true` trong body, người dùng có thể tự nâng quyền thành quản trị viên.

Đó là lỗi **phân quyền cấp chức năng** (*function-level authorization*): ứng dụng không kiểm tra **ai được gọi một thao tác nhạy cảm**, dù API có thể đang hoạt động đúng về mặt cú pháp và nghiệp vụ. Admin endpoint là nơi rủi ro này đặc biệt lớn vì thường có khả năng quản lý tài khoản, role, policy, cấu hình, dữ liệu nhạy cảm hoặc thực hiện hành động ảnh hưởng toàn tenant.

**Nguyên tắc cốt lõi:** Mọi admin endpoint phải được bảo vệ ở **server** bằng permission/action cụ thể, phạm vi quản trị và các điều kiện theo đối tượng/ngữ cảnh. Có session hợp lệ, đi qua URL chứa `/admin` hoặc đang dùng giao diện quản trị **không tự là bằng chứng được phép**.

Bài **Admin endpoint** thuộc chương **Function-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta áp dụng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, thực hành RBAC/ABAC, quyền cấp đối tượng và tenant, PEP/PDP, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện admin endpoint và lỗi **Broken Function Level Authorization (BFLA)**, phân biệt với lỗi cấp đối tượng **BOLA/IDOR**.
2. Thiết kế permission riêng cho thao tác quản trị thay vì kiểm tra cờ `admin` chung chung.
3. Phân biệt **platform admin**, **tenant admin**, **resource owner** và **service account** theo phạm vi thực sự được cấp.
4. Triển khai kiểm tra ở API/worker gồm role, action, tenant, đối tượng mục tiêu, trạng thái phiên/MFA và giới hạn cấp quyền.
5. Kiểm toán, thu hồi, vận hành khẩn cấp và kiểm thử các đường vượt quyền trong REST, GraphQL, batch và tác vụ nền.

## 2. Admin endpoint là gì?

Admin endpoint là điểm truy cập cho một **chức năng quản trị hoặc thao tác đặc quyền**. Nó có thể nằm dưới `/admin`, nhưng cũng có thể là một route bình thường, GraphQL mutation, RPC method hoặc command trong worker.

| Ví dụ endpoint/chức năng | Action authorization đề xuất | Rủi ro chính |
| --- | --- | --- |
| `POST /tenants/:id/members/invite` | `member:invite` | Thêm người vào tenant trái phép |
| `POST /tenants/:id/members/:uid/roles` | `member:assign-role` | Tự nâng quyền hoặc gán role quá cao |
| `DELETE /tenants/:id/members/:uid` | `member:remove` | Khóa người dùng khác, mất khả năng quản trị |
| `GET /tenants/:id/audit-events` | `audit:read` | Lộ dữ liệu và dấu vết vận hành |
| `POST /tenants/:id/settings/security` | `security-settings:update` | Vô hiệu hóa biện pháp bảo vệ |
| `POST /platform/policies/publish` | `policy:publish` | Thay đổi quy tắc cấp quyền toàn hệ thống |
| `POST /platform/impersonation-sessions` | `support:impersonate` | Hành động dưới danh tính người khác |
| `POST /platform/break-glass` | `emergency:activate` | Quyền đặc biệt trong tình huống khẩn cấp |

Không suy ra permission từ **HTTP method**: `GET /admin/audit-events` vẫn có thể chứa dữ liệu bí mật; `POST /invoices/search` có thể chỉ là truy vấn. **Một action nghiệp vụ phải được ánh xạ rõ ràng tại server**, kể cả khi endpoint không có chữ `admin` trong URL.

### 2.1. Admin UI không phải ranh giới bảo mật

Ẩn nút, khóa màn hình, dùng JavaScript router guard hoặc kiểm tra role trong trình duyệt giúp trải nghiệm nhưng **không thay thế** authorization API. Người dùng có thể gửi request trực tiếp bằng cURL, chỉnh request trong DevTools, gọi GraphQL hoặc sử dụng token còn hiệu lực trên client khác.

```http
POST /tenants/T1/members/U2/roles HTTP/1.1
Authorization: Bearer <session-token>
Content-Type: application/json

{"role":"tenant_admin"}
```

Đây là **yêu cầu người dùng có thể tự gửi**, không phải bằng chứng được phép. Backend phải quyết định người gửi có được thực hiện `member:assign-role` trên thành viên `U2` của `T1` và có được cấp **role cụ thể** `tenant_admin` hay không.

### 2.2. Xác thực thành công chưa đủ

Authentication xác minh tài khoản hoặc service nào đang gọi. Authorization xác định **chủ thể đó có quyền thực hiện admin action cụ thể** hay không. Một người dùng hợp lệ có thể được xem tài liệu nhưng không được quản lý role; một tenant admin được mời thành viên nhưng không tự có quyền phát hành policy toàn nền tảng.

```text
Token hợp lệ                 -> Đã biết principal
Principal là tenant_admin?  -> Xác minh membership tại tenant của mục tiêu
Action có được cấp?         -> Kiểm tra member:assign-role
Role được phép gán?         -> Kiểm tra cấp quyền tối đa/SoD
MFA và điều kiện bổ sung?    -> Kiểm tra theo độ nhạy cảm action
Quyết định cuối             -> Chỉ PERMIT hợp lệ mới thực thi
```

## 3. Function-level khác object-level authorization

Hai lớp kiểm tra bổ sung nhau:

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Function-level** | User có được gọi **hành động** `member:assign-role` không? | User `viewer` gọi được API gán role của admin: **BFLA** |
| **Object-level** | Với action hợp lệ, user có được tác động tới **đối tượng/tenant cụ thể** không? | Tenant admin `T1` sửa membership của user trong `T2`: **BOLA/IDOR** |
| **Property-level** | User có được sửa **trường/thuộc tính** này không? | `member:profile-update` tự ghi `roles=["admin"]`: vượt quyền cấp thuộc tính/mass assignment |

Đánh giá function-level một lần không đủ. Ví dụ tenant admin có `member:remove`, nhưng việc xóa người quản trị cuối cùng, xóa chính mình hoặc xóa thành viên tenant khác vẫn có thể bị policy cấm.

### 3.1. Dạng tấn công thường gặp

- **Vertical privilege escalation:** user thông thường gọi endpoint dành cho admin.
- **Horizontal privilege escalation:** admin tenant `T1` gọi chức năng quản trị trên tenant `T2`.
- **Self-escalation:** admin bị giới hạn khả năng gán role nhưng tự gán role cao hơn.
- **Privilege delegation:** người có quyền mời thành viên lại có thể tạo tài khoản với quyền vượt quá giới hạn của mình.
- **Mass assignment:** endpoint cập nhật hồ sơ chấp nhận cả trường `isAdmin`, `tenantId`, `roleIds` trong body.
- **Alternate path bypass:** route cũ, GraphQL resolver hoặc background job gọi cùng logic mà thiếu PEP.

Mỗi dạng cần test riêng vì một check `if (isAdmin)` có thể chặn user thường nhưng **không chặn tenant admin vượt scope hoặc cấp vượt thẩm quyền**.

## 4. Mô hình permission theo chức năng quản trị

Thay vì role `admin` có toàn bộ quyền, hãy định nghĩa action cụ thể:

| Permission | Chức năng | Không mặc nhiên cho phép |
| --- | --- | --- |
| `member:invite` | Mời thành viên mới trong tenant | Gán `tenant_admin`, xem toàn bộ dữ liệu private |
| `member:assign-role` | Gán role trong phạm vi và danh mục được phép | Tự gán quyền cao, sửa role của tenant khác |
| `member:remove` | Thu hồi membership hợp lệ | Xóa quản trị viên cuối cùng hoặc vượt tenant |
| `audit:read` | Xem log theo phạm vi được cấp | Xem mọi tenant, đọc secret, thay đổi log |
| `security-settings:update` | Đổi một số cấu hình an ninh | Tắt MFA tổ chức nếu không có phê duyệt riêng |
| `policy:publish` | Phát hành phiên bản policy có thẩm quyền | Bỏ qua review hoặc tự cấp quyền khi policy hỏng |
| `support:impersonate` | Hỗ trợ theo quy trình được duyệt | Trở thành user khác vô điều kiện, vô hạn |

**RBAC** có thể gắn permission vào các role như `tenant_admin`, `membership_manager`, `security_admin`. **ABAC** tiếp tục kiểm tra tenant, loại tài nguyên, role được gán, trạng thái đối tượng, mức độ MFA, thời gian và yêu cầu phê duyệt. Sự hiện diện của permission hành động là **điều kiện cần nhưng chưa đủ**.

### 4.1. Tách platform admin và tenant admin

Giả sử một nền tảng phục vụ nhiều tenant:

| Chủ thể | Phạm vi thường được cấp | Ví dụ bị cấm |
| --- | --- | --- |
| **Member thường ở T1** | Chức năng nghiệp vụ được role T1 cấp | Gọi `member:assign-role` |
| **Tenant admin của T1** | Quản lý thành viên/cấu hình **T1** trong giới hạn | Quản lý T2, phát hành policy toàn nền tảng |
| **Platform security admin** | Chức năng bảo mật nền tảng được cấp tường minh | Tự động đọc dữ liệu khách hàng private khi không có permission đó |
| **Service account** | Action máy–máy có scope, mục đích và tuổi thọ cụ thể | Mọi admin action chỉ vì gọi từ mạng nội bộ |

**Đừng định nghĩa `platformAdmin = unrestrictedDataAccess` nếu công việc quản trị không đòi hỏi.** Có thể cần quản lý policy toàn hệ thống nhưng không cần quyền đọc hợp đồng riêng tư hoặc giải mã dữ liệu khách hàng. Nếu có ngoại lệ, phải có chính sách riêng, phê duyệt, giới hạn và audit.

### 4.2. Quyền gán role có mức trần

Một tenant admin có thể được gán `viewer` và `editor` cho thành viên trong tenant mình nhưng **không được gán `tenant_admin`**, `security_admin` hoặc một permission có quyền cao hơn. Một platform security admin có thể được phép gán `tenant_admin` theo chính sách khác; không thể tự động được cấp mọi role của mọi hệ thống.

Một rule quản lý role minh họa:

```text
PERMIT member:assign-role WHEN
    actor.active = true
    AND target.active = true
    AND actor.id != target.id
    AND target.tenantId là tenant đã xác minh
    AND actor có grant quản lý role tại target.tenantId
    AND requestedRole thuộc tập actor được phép gán
    AND bằng chứng MFA mới và hợp lệ
    AND trạng thái/phiên bản membership còn hiệu lực

OTHERWISE DENY
```

Chính sách này **chỉ** mô tả thao tác gán role, không tự cho phép sửa bảng `role_permissions`, tạo role tùy chỉnh, xóa người quản trị cuối cùng hoặc vượt quy trình phê duyệt.

## 5. Ranh giới authorization trong kiến trúc

```mermaid
flowchart TD
    A[Client gửi yêu cầu admin] --> B[Authentication tại API]
    B --> C[PEP xác định action cố định]
    C --> D[PIP lấy principal, membership và resource]
    E[PAP: policy đã phát hành] --> F[PDP đánh giá RBAC + ABAC]
    D --> F
    F --> G{Có PERMIT đáng tin cậy?}
    G -->|Không, lỗi, thiếu dữ liệu| H[PEP từ chối, ghi audit]
    G -->|Có| I[Kiểm tra điều kiện thực thi và obligation]
    I -->|Không đạt| H
    I -->|Đạt| J[Thao tác admin có điều kiện]
    J --> K[Audit kết quả và theo dõi]
```

- **PEP (Policy Enforcement Point)**: có mặt tại API/gateway/worker; thực thi quyết định và nghĩa vụ bắt buộc.
- **PDP (Policy Decision Point)**: đánh giá `subject + action + resource + context` với các policy hiện hành.
- **PIP (Policy Information Point)**: trả role, tenant membership, trạng thái người dùng, đối tượng mục tiêu, bằng chứng MFA đáng tin cậy.
- **PAP (Policy Administration Point)**: quản lý phiên bản, phê duyệt và phát hành policy. Bản policy cũ đã bị thu hồi không được tiếp tục cấp permit.

### 5.1. Kiểm tra ở đúng điểm vào

Một request `POST /tenants/T1/members/U2/roles` phải kiểm tra `member:assign-role` ở API. Nếu có GraphQL mutation `assignMemberRole`, admin console cũ hoặc command từ hàng đợi thực hiện cùng nghiệp vụ, tất cả cũng phải qua điểm thực thi tương ứng.

Một PEP ở frontend không đủ. Ngay cả middleware chung `requireAuthenticated()` cũng chỉ xác nhận session; mỗi handler cần **đúng action**, **đúng tenant/resource** và **ngữ cảnh cần thiết**.

### 5.2. Không để tên đường dẫn hay HTTP method quyết định quyền

```ts
// SAI: mọi request bắt đầu bằng /admin được chạy sau khi đã login.
app.use("/admin", requireAuthenticated);

// SAI: app tin client tự gửi rằng mình là admin.
if (req.body.isAdmin === true) await grantRole(req.body);

// SAI: kiểm tra quyền đọc thay cho quyền cấp role.
if (hasPermission(actor, "member:read")) await assignRole();
```

Yêu cầu `GET /admin/audit` có thể cần `audit:read`, còn `POST /admin/roles` có thể cần `role:configure` hoặc `policy:publish`. Đừng dùng wildcard `admin:*` quá rộng khi các trách nhiệm nên được tách biệt.

## 6. Ví dụ TypeScript: kiểm tra quyền gán role an toàn

Tình huống: tenant admin chỉ có thể gán role `viewer` hoặc `editor` trong tenant mình; platform security admin có permission riêng để gán thêm `tenant_admin`. Không ai được **tự gán role cho chính mình** qua operation này. Mọi role và membership phải được kiểm chứng từ nguồn server.

### 6.1. Hàm quyết định thuần

```ts
type GrantableRole = "viewer" | "editor" | "tenant_admin";
type PlatformRole = "none" | "security_admin";

type AdminActor = Readonly<{
  userId: string;
  authenticated: boolean;
  active: boolean;
  platformRole: PlatformRole;
  tenantAdminOf: readonly string[];
  verifiedMfaAtMs: number | null;
}>;

type TargetMember = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly GrantableRole[];
  version: number;
}>;

type AssignRoleQuery = Readonly<{
  action: "member:assign-role";
  tenantId: string;
  targetUserId: string;
  requestedRole: GrantableRole;
  expectedMembershipVersion: number;
  nowMs: number;
}>;

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function hasRecentMfa(verifiedAtMs: number | null, nowMs: number): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= 5 * 60_000;
}

function authorizeRoleAssignment(
  actor: AdminActor | null,
  target: TargetMember | null,
  query: AssignRoleQuery,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ADMIN_PRINCIPAL");
  }
  if (!target || !target.active) return deny("TARGET_NOT_ACTIVE");
  if (!query.tenantId || !query.targetUserId ||
      target.tenantId !== query.tenantId ||
      target.userId !== query.targetUserId) {
    return deny("TARGET_SCOPE_MISMATCH");
  }
  if (actor.userId === target.userId) return deny("SELF_ASSIGNMENT_FORBIDDEN");
  if (!Number.isSafeInteger(target.version) || target.version < 0 ||
      query.expectedMembershipVersion !== target.version) {
    return deny("STALE_MEMBERSHIP_VERSION");
  }

  const isSecurityAdmin = actor.platformRole === "security_admin";
  const isTenantAdmin = actor.tenantAdminOf.includes(target.tenantId);
  if (!isSecurityAdmin && !isTenantAdmin) return deny("ADMIN_PERMISSION_MISSING");

  // Tenant admin không thể gán chức năng quản trị tenant cho người khác.
  if (query.requestedRole === "tenant_admin" && !isSecurityAdmin) {
    return deny("ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN");
  }

  // Điều kiện tăng cường minh họa: 5 phút kể từ MFA gần nhất.
  if (!hasRecentMfa(actor.verifiedMfaAtMs, query.nowMs)) {
    return deny("FRESH_MFA_REQUIRED");
  }

  // Đối với operation minh họa, gán role đã có không phát sinh thay đổi.
  if (target.roles.includes(query.requestedRole)) {
    return deny("ROLE_ALREADY_ASSIGNED");
  }
  return { effect: "PERMIT" };
}
```

Trong ví dụ trên, `tenantAdminOf` là kết quả membership **đã được kiểm chứng và còn hiệu lực**; `platformRole` là một grant quản trị có thẩm quyền. Không được tạo `AdminActor` trực tiếp từ dữ liệu client, và không thể coi TypeScript type là kiểm chứng runtime.

**Giới hạn quan trọng:** Logic này không cho phép tự cấp role và có giới hạn role `tenant_admin`, nhưng sản phẩm thực có thể cần giới hạn thêm việc **gán role cho người có cấp quản trị cao hơn**, tách người đề xuất/phê duyệt, tenant policy, chuỗi trách nhiệm và quy tắc SoD. Nếu có role khác hoặc custom role, phải cập nhật policy rõ ràng; không tự coi mọi chuỗi tên role là role được phép gán.

### 6.2. Thử các quyết định

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const tenantAdmin: AdminActor = {
  userId: "usr_lan", authenticated: true, active: true,
  platformRole: "none", tenantAdminOf: ["T1"],
  verifiedMfaAtMs: now - 60_000,
};
const target: TargetMember = {
  userId: "usr_binh", tenantId: "T1", active: true,
  roles: ["viewer"], version: 8,
};
const request: AssignRoleQuery = {
  action: "member:assign-role", tenantId: "T1",
  targetUserId: "usr_binh", requestedRole: "editor",
  expectedMembershipVersion: 8, nowMs: now,
};

authorizeRoleAssignment(tenantAdmin, target, request);
// PERMIT: tenant admin T1 gán editor cho member T1, MFA mới.

authorizeRoleAssignment(tenantAdmin, target, {
  ...request, requestedRole: "tenant_admin",
});
// DENY: ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN.

authorizeRoleAssignment(tenantAdmin, { ...target, tenantId: "T2" }, {
  ...request, tenantId: "T2",
});
// DENY: ADMIN_PERMISSION_MISSING vì actor chỉ quản trị T1.

authorizeRoleAssignment(tenantAdmin, { ...target, userId: "usr_lan" }, {
  ...request, targetUserId: "usr_lan",
});
// DENY: SELF_ASSIGNMENT_FORBIDDEN.

authorizeRoleAssignment(tenantAdmin, target, {
  ...request, expectedMembershipVersion: 7,
});
// DENY: STALE_MEMBERSHIP_VERSION.
```

Các kết quả là minh họa một bộ policy cụ thể. Một hệ thống có thể quy định tenant admin có thể đề cử người quản trị khác **qua luồng phê duyệt riêng**; đó là action/policy khác và không đồng nghĩa được phép tự gán trực tiếp trong endpoint này.

### 6.3. PEP và kiểm soát thay đổi khi ghi database

```ts
// Pseudocode: requireAuth, identity, members, audit, metrics do app triển khai.
app.post("/tenants/:tenantId/members/:userId/roles", requireAuth,
  async (req, res) => {
    try {
      // Allowlist role do API định nghĩa, không chấp nhận bất kỳ string nào.
      const role = req.body?.role;
      const allowedRoles = ["viewer", "editor", "tenant_admin"];
      if (!allowedRoles.includes(role)) return res.sendStatus(400);

      const expectedVersion = req.body?.expectedVersion;
      if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
        return res.sendStatus(400);
      }

      const actor = await identity.loadVerifiedAdminActor(
        req.auth.subjectId, req.auth.sessionId,
      );
      const target = await members.findByTenantAndUser(
        req.params.tenantId, req.params.userId,
      );
      if (!target) return res.sendStatus(404);

      const decision = authorizeRoleAssignment(actor, target, {
        action: "member:assign-role", // Endpoint cố định action.
        tenantId: target.tenantId,
        targetUserId: target.userId,
        requestedRole: role as GrantableRole,
        expectedMembershipVersion: expectedVersion,
        nowMs: Date.now(),
      });
      await audit.recordAuthorizationAttempt(actor?.userId, target, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Repository phải thực thi nguyên tử với ràng buộc phiên bản và
      // tenant; bảo vệ khỏi race giữa authorize và lưu thay đổi.
      const changed = await members.assignRoleIfVersionMatches({
        tenantId: target.tenantId,
        userId: target.userId,
        role: role as GrantableRole,
        expectedVersion,
        actorId: actor!.userId,
      });
      if (!changed) return res.sendStatus(409);
      await audit.recordRoleAssigned(actor!.userId, target.userId, role);
      return res.sendStatus(204);
    } catch (error) {
      reportAdminEndpointFailure(error);
      return res.sendStatus(503); // Không cấp quyền nếu policy/dữ liệu lỗi.
    }
  });
```

**Đây là pseudocode tích hợp**, không phải API sẵn chạy. `assignRoleIfVersionMatches` phải kiểm tra **cùng phiên bản membership, phạm vi tenant và các bất biến cần duy trì trong transaction**; `expectedVersion` từ client chỉ phục vụ phát hiện xung đột, **không chứng minh người gọi có quyền**. Nếu quyền của *actor* có thể bị thu hồi giữa kiểm tra và commit, hệ thống cần version/epoch fence hoặc tái kiểm tra có mức nhất quán đáp ứng cam kết thu hồi.

**Lưu ý về audit và lỗi:** Nếu role đã được ghi thành công nhưng ghi audit bắt buộc sau đó thất bại, trả `503` **không có nghĩa là thao tác đã được rollback**. Với nghĩa vụ audit bắt buộc, cần thiết kế transaction/outbox hoặc cơ chế ghi bằng chứng bền vững **trước hay đồng thời với commit**, có thể xác định trạng thái cuối và xử lý idempotency. Không tuyên bố fail-closed chỉ dựa trên mã HTTP khi side effect đã xảy ra.

## 7. Ngăn tự nâng quyền và cấp vượt phạm vi

### 7.1. Người quản lý role không được sửa chính sách gán role của mình

Nếu người có `member:assign-role` được tùy ý sửa bảng `role_permissions` hoặc tự thêm `role:assign`, họ có thể vượt giới hạn delegation. Tách rõ các thao tác:

```text
member:assign-role  -> Gán role được phép cho membership cụ thể
role:configure      -> Thay đổi định nghĩa role và tập permission
policy:publish      -> Phát hành policy mới có thẩm quyền
```

Mỗi thao tác cần permission, quy trình review và ranh giới riêng. Không cho tenant admin sửa định nghĩa role dùng chung trên toàn nền tảng nếu điều đó ảnh hưởng các tenant khác.

### 7.2. SoD và người quản trị cuối cùng

Một số admin action yêu cầu **Separation of Duties (SoD)**: người đề xuất không tự duyệt quyền đặc biệt, không tự nâng quyền hoặc không vừa cấu hình chính sách vừa phê duyệt chính thay đổi đó. Cũng cần tránh xóa/khóa quản trị viên cuối cùng khiến tenant mất khả năng quản trị, trừ khi có thủ tục khôi phục được thiết kế và phê duyệt.

### 7.3. Step-up authentication cho action nhạy cảm

Ví dụ `policy:publish`, `member:assign-role` hoặc `security-settings:update` có thể yêu cầu MFA mới, phê duyệt bổ sung hoặc thiết bị đáp ứng chính sách. MFA thành công **không tự cấp** admin permission. Sau step-up, server phải **đánh giá lại toàn bộ yêu cầu** vì role, target, policy hoặc tenant có thể đã đổi trong lúc xác thực.

### 7.4. Break-glass và impersonation không phải cách bỏ qua kiểm tra

Kênh truy cập khẩn cấp (*break-glass*) có thể cần để khắc phục sự cố nhưng phải là **một cơ chế được quản trị riêng**: danh tính mạnh, lý do và phê duyệt theo quy định, phạm vi quyền tối thiểu, thời gian giới hạn, cảnh báo và audit bất biến. Không dùng `catch { return true; }` hoặc header `X-Superuser` để làm đường dự phòng.

Impersonation trong hỗ trợ khách hàng cũng cần permission riêng, có thể yêu cầu đồng ý/phê duyệt tùy chính sách, giới hạn hành động và lưu rõ actor thực cùng danh tính đang được đại diện. Không được xóa dấu vết ai thực sự đã thực hiện admin action.

## 8. Bảo vệ mọi đường gọi đến admin action

| Đường thực thi | Rủi ro đặc trưng | Bảo vệ |
| --- | --- | --- |
| **REST** | Endpoint cũ `/api/v1/admin`, route theo ID | PEP nhất quán, action cố định, kiểm tra scope |
| **GraphQL** | Mutation `assignRole` không qua middleware REST | Resolver/service policy riêng và object checks |
| **RPC/gRPC** | Method nội bộ bị lộ, service account quá rộng | mTLS/authentication, service identity và action authorization |
| **Background job** | Job role-grant chạy sau khi actor bị thu hồi | Kiểm tra lúc thực thi hoặc ủy quyền có scope/expiry |
| **Bulk API** | Một lô chứa target thuộc nhiều tenant | Kiểm tra từng target; bảo vệ kết quả từng item |
| **Admin console** | UI ẩn nút nhưng API không kiểm tra | Frontend chỉ hỗ trợ UX; server là điểm thực thi |
| **Webhook/integration** | Sự kiện từ bên ngoài có trường `admin=true` | Xác thực nguồn và action scope, không tin payload tự khai |

### 8.1. CSRF và CORS là vấn đề bổ sung

Với admin API dùng cookie tự động đính kèm, cần bảo vệ **CSRF** phù hợp (ví dụ token chống CSRF và SameSite cookie tùy kiến trúc). Cấu hình CORS chặt giúp kiểm soát web origin nhưng **không thay authorization**: client không phải trình duyệt có thể gửi HTTP trực tiếp. Với bearer token, cần bảo vệ token trước XSS/rò rỉ và kiểm tra scope tại server.

### 8.2. Enumeration và thông tin lỗi

Thông báo lỗi không nên tiết lộ membership/tài nguyên của tenant khác. API có thể dùng `404` cho resource không tồn tại trong phạm vi được phép và `403` cho thiếu quyền đã xác định, tùy contract. Nếu PIP/PDP không phản hồi, trả `503` có thể phù hợp, **nhưng không thực thi admin action**. Log nội bộ cần đủ nguyên nhân để phân biệt sai quyền với lỗi hạ tầng.

### 8.3. Rate limit, idempotency và phòng chống lạm dụng

Admin endpoint vẫn cần giới hạn tần suất, phát hiện hành vi bất thường và bảo vệ thao tác có side effect. Một request cấp role bị retry sau timeout có thể tạo hai sự kiện hoặc làm sai trạng thái nếu thiết kế không idempotent; nên dùng khóa idempotency, expected version hoặc cơ chế tương đương khi thích hợp. Tuy nhiên rate limit và idempotency **không thay thế kiểm tra authorization**.

## 9. Quản lý policy và vòng đời admin permission

Gắn `member:assign-role` vào role là một thay đổi rủi ro cao vì có thể mở quyền cho nhiều người. Cần:

1. **Danh mục action rõ ràng:** mỗi endpoint/worker được gắn action bảo mật cụ thể, không dựa vào đường dẫn hay tên UI.
2. **Least privilege:** role `tenant_admin` chỉ chứa các admin permission thực sự cần; admin nền tảng không mặc nhiên có quyền tài nguyên private.
3. **Phê duyệt thay đổi:** thay role-permission, policy publish hoặc delegation rule phải được review, version và kiểm thử.
4. **Thu hồi kịp thời:** khi admin rời tổ chức hoặc tenant, token, cache, worker, sidecar và grant phải phản ánh mức thu hồi yêu cầu.
5. **Rollback có kiểm soát:** không tự dùng last-known-good policy cấp quyền rộng hơn bản mới khi PDP lỗi.
6. **Deny by default:** action mới hoặc policy không áp dụng/không đánh giá được phải bị chặn tới khi có permit hợp lệ.

Nếu admin permission có hiệu lực tại một tenant, việc chuyển sang tenant khác trong UI không chuyển permission theo. `tenantId` phải luôn được xác minh từ đối tượng và membership tương ứng.

## 10. Audit và quan sát admin endpoint

Audit cần ghi **cả quyết định lẫn thay đổi thực tế**, kể cả yêu cầu bị từ chối, vì đây là những hành động có khả năng gây leo thang đặc quyền. Một mẫu sự kiện:

```json
{
  "requestId": "req_904",
  "actorId": "usr_lan",
  "actorScope": "tenant:T1",
  "action": "member:assign-role",
  "targetUserId": "usr_binh",
  "targetTenantId": "T1",
  "requestedRole": "tenant_admin",
  "policyVersion": "admin-functions-v4",
  "decision": "DENY",
  "reason": "ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN",
  "enforcement": "BLOCKED"
}
```

Nếu cấp role thành công, lưu rõ actor thực, target, tenant, role trước/sau, thời điểm, phiên bản policy, kết quả transaction và mã truy vết. Với impersonation phải phân biệt **actor gốc** và **subject được đại diện**. Không ghi access token, cookie, mã MFA, API key hoặc dữ liệu nhạy cảm không cần thiết. Bảo vệ log, quy định thời gian lưu và hạn chế người đọc.

Những tín hiệu nên giám sát: số yêu cầu admin bị từ chối, nỗ lực self-assignment, gán role ngoài tenant, cập nhật role cấp cao, truy cập endpoint cũ, lỗi PDP/PIP, permit cache còn hiệu lực sau thu hồi và sự khác biệt giữa kết quả authorization với thay đổi thật ở database.

## 11. Ma trận kiểm thử bảo vệ admin endpoint

Không chỉ unit test hàm `authorizeRoleAssignment()`: phải kiểm tra **REST/GraphQL/worker thực tế**, database, transaction, audit và cache quyền.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| User thường gọi API quản trị | Member `viewer` gọi gán role | **DENY**; không đổi DB |
| Tenant admin cấp role được phép | Tenant admin `T1` gán `editor` ở `T1` | **PERMIT** nếu mọi điều kiện đạt |
| Tenant admin cấp role vượt mức | Tenant admin gán `tenant_admin` | **DENY** |
| Platform admin cấp role theo policy | Security admin được phép gán `tenant_admin` | **PERMIT** trong giới hạn được phê duyệt |
| Cross-tenant | Tenant admin `T1` gán role cho người thuộc `T2` | **DENY** |
| Self-assignment | Admin tự gán `editor`/`tenant_admin` qua route này | **DENY** theo policy minh họa |
| Target không tồn tại | ID không tìm thấy trong tenant scope | Không tạo membership/role tùy ý |
| Target inactive | Đối tượng đã bị vô hiệu hóa | **DENY** |
| Actor bị thu hồi role | Token vẫn còn hạn nhưng membership đổi | **DENY** theo cơ chế thu hồi |
| MFA không mới | Admin có permission nhưng MFA quá hạn | **DENY/STEP-UP**; chưa thao tác |
| MFA giả từ client | Header `mfaFresh=true` | Bỏ qua, dùng bằng chứng từ server |
| Role không đăng ký | Client gửi `role=super_owner` | Từ chối input và không ghi DB |
| Mass assignment | Body chứa `isAdmin`, `permissions`, `tenantId` | Không sử dụng để nâng quyền |
| Thay action | Client gửi `action=member:read` đến route gán role | Server vẫn kiểm tra `member:assign-role` |
| Stale version | Membership đã đổi từ version 8 sang 9 | Conditional update thất bại, không ghi đè |
| Race thu hồi quyền | Actor mất quyền sau check, trước commit | Cơ chế nhất quán/epoch đã thiết kế chặn trái quyền |
| Role mới qua wildcard | Thêm permission nhạy cảm vào role cũ | Không tự cấp action nếu chưa có chính sách rõ |
| GraphQL mutation | `assignRole` gọi từ GraphQL | Phải kiểm tra cùng ranh giới như REST |
| RPC/worker bypass | Service gọi logic cấp role không qua PEP | Test phát hiện và chặn bypass |
| Bulk nhiều tenant | Một danh sách target có T1 và T2 | Không cấp quyền cho target ngoài scope |
| Không có policy | Policy load lỗi, PDP timeout | **Fail closed**, không cấp role |
| Audit bắt buộc lỗi | Không thể bảo đảm lưu bằng chứng đổi role | Không commit hoặc xử lý theo transaction/outbox có bảo đảm |
| Xóa admin cuối cùng | Gọi `member:remove` cho admin cuối | Chặn hoặc áp quy trình khôi phục/phê duyệt rõ |
| Gọi trực tiếp không qua UI | Tài khoản gọi HTTP bằng cURL | Vẫn bị kiểm tra policy server |
| Route cũ | `/api/v1/admin/...` còn tồn tại | Không được trở thành đường vượt quyền |

**Kiểm thử hệ quả**, không chỉ status code: với request bị từ chối, phải xác minh bảng role/membership **không đổi**, policy không bị phát hành, dữ liệu không bị lộ và audit phản ánh đúng tình trạng. Một API có thể trả `403` sau khi đã sửa DB; đó vẫn là lỗi bảo mật. Với thao tác bất đồng bộ hoặc nhiều service, kiểm tra cả job và event đã phát.

### Bài tập tình huống

Hệ thống có hai tenant `T1`, `T2`. Lan là `tenant_admin` ở `T1`; Bình là `viewer` ở `T1`; An là `viewer` ở `T2`. Quy tắc: tenant admin chỉ gán `viewer` hoặc `editor` cho **người khác** trong tenant mình, MFA phải mới trong 5 phút. `security_admin` toàn nền tảng có permission riêng để gán `tenant_admin`, nhưng không tự được quyền xem hợp đồng private.

**Câu hỏi:** Lan có thể (1) gán `editor` cho Bình, (2) gán `tenant_admin` cho Bình, (3) gán `editor` cho An, (4) tự gán `editor` hay không? Nếu Lan vừa làm MFA hợp lệ, có thay đổi các quyết định bị cấm không?

**Đáp án:** (1) **Có thể PERMIT** nếu MFA mới, target active, version đúng và các điều kiện bổ sung đạt. (2) **DENY** vì tenant admin không được cấp role `tenant_admin`. (3) **DENY** vì An ở tenant `T2`, ngoài scope. (4) **DENY** vì policy ví dụ cấm self-assignment. MFA mới **chỉ đáp ứng một điều kiện ngữ cảnh**, không cấp thêm permission, không vượt tenant và không bỏ quy tắc role tối đa.

## 12. Ghi nhớ

- **Admin endpoint là chức năng đặc quyền**, không chỉ là route có tiền tố `/admin`. Mọi điểm truy cập REST, GraphQL, RPC và worker phải có PEP ở server.
- **BFLA** là gọi được chức năng không có quyền; **BOLA/IDOR** là tác động tới đối tượng/tenant ngoài phạm vi. Một admin action an toàn phải chống cả hai.
- **Gắn permission theo action cụ thể** và role có phạm vi rõ: `member:assign-role` không kéo theo `policy:publish`, `role:configure` hoặc quyền dữ liệu private.
- **RBAC chỉ là quyền nền**; tenant, target, role được phép gán, MFA, SoD và trạng thái hiện hành tiếp tục giới hạn admin operation.
- **Deny by default, fail closed và revocation** giữ an toàn khi policy/PIP lỗi, role bị thu hồi hoặc token/cache chứa quyền cũ. Không cấp quyền chỉ vì request được xác thực.
- **Audit và kiểm thử cả thay đổi DB thực tế**, đồng bộ quyền trên mọi đường thực thi, chống mass assignment, tự nâng quyền, cross-tenant và race condition.
