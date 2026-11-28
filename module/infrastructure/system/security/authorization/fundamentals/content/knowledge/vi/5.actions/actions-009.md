# Admin action: hành động quản trị trong hệ thống phân quyền

## Mục tiêu học tập

Một người dùng có thể được phép xem hoặc sửa tài liệu nhưng không được thay đổi quyền của người khác. Một người quản trị tenant có thể mời thành viên và cấu hình khóa học của tổ chức mình nhưng không được truy cập, vô hiệu hóa chính sách hoặc phân quyền tại tenant khác. Những thao tác có khả năng **quản trị tài khoản, thay đổi quyền, thay đổi chính sách, điều khiển trạng thái hệ thống hoặc truy cập dữ liệu nhạy cảm trên diện rộng** thường được gọi là **admin action** (hành động quản trị).

Admin action vẫn là một **action** trong mô hình `subject–action–resource–context`. Điểm khác biệt là mức tác động cao, phạm vi có thể rộng và nguy cơ leo thang đặc quyền nếu cấp nhầm hoặc kiểm tra không đầy đủ. Từ “admin” không tự động trao quyền cho mọi hành động: phải xác định ai đang thực hiện, quyền thuộc cấp tenant hay toàn hệ thống, tài nguyên nào chịu ảnh hưởng và các điều kiện cần đáp ứng.

Sau bài học, bạn có thể:

1. Phân biệt **admin action**, **admin role** và một API được đặt tên `/admin`.
2. Phân loại các hành động quản trị theo phạm vi, hậu quả và mức nhạy cảm.
3. Thiết kế chính sách RBAC/ABAC cho admin action dựa trên chủ thể, hành động, tài nguyên và ngữ cảnh; bảo vệ quyền cấp đối tượng và tenant.
4. Ngăn các lỗi **tự nâng quyền**, **cấp quyền vượt thẩm quyền**, **chỉnh sửa thành viên khác tenant** và **bỏ qua phê duyệt**.
5. Thực thi kiểm tra trên server, bảo vệ tác vụ nền, ghi audit và xây dựng kiểm thử theo các tình huống lạm quyền.

## 1. Admin action thực chất là gì?

Xét nền tảng quản lý khóa học nhiều tenant. Các yêu cầu sau có ý nghĩa và hệ quả khác nhau:

```text
course:read               Xem nội dung khóa học
course:update             Sửa nội dung khóa học
course:publish            Công bố khóa học
membership:invite         Mời thành viên tham gia tenant
membership:assign_role    Thay đổi vai trò của thành viên
policy:update             Thay đổi quy tắc phân quyền
audit:read                Xem nhật ký hoạt động
tenant:suspend            Tạm khóa một tổ chức
```

Thông thường, những hành động như `membership:assign_role`, `policy:update`, `tenant:suspend` được xem là **admin action**, vì chúng ảnh hưởng đến quyền hoặc hoạt động của nhiều người, nhiều tài nguyên hoặc toàn bộ một phạm vi quản trị. Tuy nhiên, **mức độ quản trị do nghiệp vụ quyết định**: với sản phẩm chỉ có nội dung công khai, `course:publish` cũng có thể là một admin action; với ứng dụng phức tạp, nó có thể thuộc một vai trò xuất bản độc lập.

Một admin action không nhất thiết sửa dữ liệu. Chẳng hạn `audit:read`, `billing:view_sensitive` hoặc `student:export_all` là **hành động đọc** nhưng có mức nhạy cảm cao do phạm vi thông tin hoặc tác động đến quyền riêng tư.

**Định nghĩa thực dụng:** admin action là thao tác nghiệp vụ được hệ thống phân loại là đặc quyền vì nó ảnh hưởng đáng kể tới cấu hình, quyền, tài khoản, dữ liệu nhạy cảm hoặc trạng thái vận hành trong một phạm vi quản trị.

### Phân biệt ba khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Admin action** | Hành động cần thẩm quyền quản trị cụ thể | `membership:assign_role` |
| **Admin role** | Một vai trò được gán cho chủ thể, thường chứa một **tập** quyền quản trị có giới hạn | `tenant_admin` của tenant A |
| **Admin endpoint/UI** | Đường API hoặc giao diện được thiết kế cho công việc quản trị | `PATCH /api/admin/members/{id}/role` |

Một endpoint có chữ `admin` **không tự bảo vệ được nó**. Ngược lại, một endpoint không có chữ `admin`, ví dụ `POST /api/reports/export`, vẫn có thể thực hiện admin action nhạy cảm.

Một người có role `tenant_admin` cũng không nhất thiết được gọi mọi admin action. Ví dụ họ có thể gán role `viewer` và `editor` cho thành viên trong tenant mình, nhưng **không** được cấp role `global_admin`, xóa log audit hoặc sửa chính sách bảo mật toàn hệ thống.

## 2. Xác định admin action bằng subject–action–resource–context

Cùng một thao tác `membership:assign_role`, quyết định có thể thay đổi tùy người thực hiện, thành viên bị ảnh hưởng, vai trò mới và tenant:

```text
authorize(
  subject = An, tenant_admin của tenant A,
  action  = membership:assign_role,
  resource = membership của Bình tại tenant A,
  context = { newRole: "editor", mfaRecent: true }
) -> Permit

authorize(
  subject = An, tenant_admin của tenant A,
  action  = membership:assign_role,
  resource = membership của Chi tại tenant B,
  context = { newRole: "editor", mfaRecent: true }
) -> Deny
```

Thay `resource` từ thành viên tenant A sang thành viên tenant B đã làm thay đổi quyết định, dù `subject` và `action` không đổi. Nếu thay `newRole` thành `global_admin` thì quyết định cũng phải là `Deny` theo chính sách minh họa, ngay cả khi người nhận đang ở tenant A.

| Thành phần | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| **Subject** | `user-17`, admin tenant A | Danh tính đã xác thực, role/membership hiện có và tình trạng tài khoản |
| **Action** | `membership:assign_role` | Đây có phải hành động được cấp cho chủ thể tại phạm vi đang xét không? |
| **Resource** | Membership `user-23@tenant-A` | Thành viên tồn tại, thuộc đúng tenant, có thuộc nhóm được phép quản lý không? |
| **Context** | Role đích `editor`, xác thực MFA mới, quy trình phê duyệt | Có đáp ứng yêu cầu cấp quyền bổ sung không? |
| **Decision** | `Permit` hoặc `Deny` | Điểm thực thi tại server có thực sự chặn khi `Deny` không? |

**Authentication khác authorization:** MFA giúp nâng độ tin cậy rằng người thực hiện là chủ thể hợp lệ, nhưng **không tự cấp thẩm quyền**. Người dùng hoàn thành MFA vẫn cần quyền `membership:assign_role`, đúng tenant và đúng loại role được phép cấp.

## 3. Phân loại hành động quản trị theo phạm vi và rủi ro

Một hệ thống thực tế nên quản lý danh mục admin action có mô tả rõ ràng, thay vì một quyền tổng quát `admin:*` cho mọi người quản trị.

| Nhóm | Ví dụ action | Rủi ro nếu cấp quá rộng |
| --- | --- | --- |
| Quản lý thành viên | `membership:invite`, `membership:disable` | Loại người khác khỏi hệ thống hoặc mời người không mong muốn |
| Quản lý quyền | `membership:assign_role`, `permission:grant`, `permission:revoke` | Leo thang đặc quyền, cấp quyền đọc/xóa dữ liệu trái phép |
| Quản trị chính sách | `policy:publish`, `policy:update` | Nới quy tắc bảo mật cho toàn bộ hệ thống |
| Quản trị tenant | `tenant:update_settings`, `tenant:suspend` | Thay đổi cấu hình hoặc gián đoạn hoạt động của tổ chức |
| Dữ liệu nhạy cảm | `student:export_all`, `audit:read` | Thu thập hàng loạt dữ liệu cá nhân hoặc thông tin điều tra |
| Vận hành hệ thống | `system:rotate_keys`, `service:configure` | Ảnh hưởng xác thực, tích hợp và tính sẵn sàng |
| Khôi phục/khẩn cấp | `access:emergency_override` | Bỏ qua quy trình thông thường nếu không giới hạn rõ |
| Quản trị nội dung | `course:approve`, `course:publish`, `course:unpublish` | Phát hành hoặc thu hồi nội dung không đúng quy trình |

Hai thao tác có thể cần quyền khác nhau ngay trong cùng nhóm. **Được mời thành viên không đồng nghĩa được gán role admin**; được xem audit log không đồng nghĩa được xóa hoặc thay đổi cấu hình lưu log; được xem báo cáo tổng hợp không đồng nghĩa được xuất danh sách cá nhân.

### Phạm vi quản trị: cấp đối tượng, tenant và toàn hệ thống

| Cấp | Resource điển hình | Ví dụ quyền |
| --- | --- | --- |
| **Object/project/course** | `course-42` hoặc nhóm cộng tác cụ thể | Moderator được duyệt bình luận trong khóa học của họ |
| **Tenant** | `tenant-A` và membership/resource của tenant A | `tenant_admin` quản lý thành viên và cấu hình tenant A |
| **System/global** | Danh mục tenant, global policy, toàn bộ cơ sở hạ tầng | `platform_admin` xử lý cấu hình ở phạm vi toàn hệ thống |

Không nên thiết kế `isAdmin === true` rồi dùng lại cho cả ba phạm vi. **Admin của tenant A không phải admin của tenant B**. Ngay cả global admin cũng có thể cần quyền riêng theo từng action, ràng buộc phê duyệt, xác thực mạnh và cơ chế audit.

Một hệ thống có thể áp dụng phân cấp role, nhưng phải khai báo **quan hệ bao hàm** và **phạm vi** tường minh. Nếu role `tenant_admin` được cấp quyền quản lý thành viên, không suy luận nó có quyền tạo `global_admin` hoặc đọc mọi dữ liệu từ mọi tenant.

## 4. Thiết kế chính sách RBAC và ABAC cho admin action

### 4.1. RBAC là điểm bắt đầu, không phải điều kiện duy nhất

Ví dụ ánh xạ vai trò sang action trong một tenant:

| Role | Action có thể được cấp | Giới hạn quan trọng |
| --- | --- | --- |
| `member` | `course:read` | Theo quyền của từng khóa học |
| `editor` | `course:update` | Chỉ khóa học được sở hữu/giao phụ trách |
| `tenant_admin` | `membership:invite`, `membership:assign_role`, `tenant:update_settings` | Chỉ trong tenant của mình, loại role mới bị giới hạn |
| `security_reviewer` | `audit:read` | Chỉ trong phạm vi được giao, không tự động có quyền sửa |
| `platform_admin` | Một tập action quản trị toàn hệ thống được chỉ định | Có thể yêu cầu phê duyệt hoặc xác thực bổ sung theo hành động |

Bảng này là **chính sách minh họa**, không phải định nghĩa mặc định cho mọi ứng dụng. Hai role có thể cùng được xem audit nhưng chỉ một role được thay chính sách; có thể tách các nhiệm vụ nhạy cảm theo nguyên tắc **separation of duties** (phân tách trách nhiệm).

### 4.2. ABAC bổ sung điều kiện theo tài nguyên và ngữ cảnh

Với `membership:assign_role`, ngoài role `tenant_admin` còn có thể cần:

- **Cùng tenant:** `actor.tenantId == target.tenantId`.
- **Tập role được phép cấp:** `newRole` chỉ thuộc `viewer` hoặc `editor`; không gồm `tenant_admin`/`platform_admin`.
- **Không tự thay đổi quyền:** `actor.id != target.userId` đối với luồng cấp role thông thường.
- **Trạng thái thành viên:** target phải đang hoạt động; không thay role của tài khoản bị khóa hay thuộc nhóm được bảo vệ nếu không có quy trình riêng.
- **Step-up authentication:** phiên đã xác thực lại hoặc MFA trong khoảng thời gian chính sách cho phép.
- **Phê duyệt:** thay đổi đặc quyền cao phải có yêu cầu được xét duyệt bởi người khác khi nghiệp vụ đòi hỏi.
- **Thời điểm/thiết bị/kênh:** một số action vận hành có thể chỉ được phép trong điều kiện an toàn cụ thể.

Chính sách có thể viết theo dạng:

```text
Permit membership:assign_role khi:
  actor đã xác thực
  AND actor có role tenant_admin trong tenant đích
  AND target thuộc cùng tenant
  AND actor != target
  AND target đang hoạt động
  AND target hiện không mang role được bảo vệ
  AND newRole thuộc {viewer, editor}
  AND xác thực MFA của actor đủ mới

Ngược lại: Deny
```

Cần dùng thuộc tính lấy từ **nguồn đáng tin cậy**: membership và role từ backend; tenant từ context đã xác minh; thời điểm MFA từ session/chứng cứ xác thực, không từ body như `{"mfa": true}`. Không để người dùng tự gán `isGlobalAdmin` trong request.

### 4.3. Không cho cấp quyền vượt quyền của người cấp

Nguyên tắc **no privilege amplification**: một người quản trị không được dùng API cấp quyền để tạo ra thẩm quyền mà bản thân họ không có quyền ủy nhiệm. Ví dụ `tenant_admin` có thể quản lý `viewer/editor` trong tenant A, nhưng không được:
 
- Cấp `platform_admin` hoặc quyền xem tất cả tenant.
- Cấp role `tenant_admin` nếu chính sách yêu cầu cấp cao hơn/phê duyệt riêng.
- Gán các capability nhạy cảm bằng cách thay tên role hoặc ID role trong payload.
- Dùng chức năng mời thành viên để âm thầm đặt role đặc quyền mặc định.
- Tự phê duyệt yêu cầu tăng quyền của mình nếu quy trình yêu cầu hai người độc lập.

Có hệ thống cho phép admin cấp các role cao hơn trong hoàn cảnh được kiểm soát. Khi đó **phải có cơ chế ủy quyền rõ** (delegation policy), giới hạn phạm vi và ghi nhận đầy đủ; không dựa trên suy luận “admin thì làm gì cũng được”.

## 5. Admin action cần xác thực mạnh và quy trình phù hợp

Các hành động rủi ro thấp như sửa tên hiển thị của tenant và hành động rủi ro cao như xoay khóa hệ thống không nhất thiết cần cùng một quy trình.

| Mức rủi ro minh họa | Action | Biện pháp có thể cân nhắc |
| --- | --- | --- |
| Thông thường | `membership:invite` trong phạm vi tenant | Xác thực phiên, role, tenant, giới hạn số lượng |
| Cao | `membership:assign_role` hoặc `student:export_all` | Kiểm tra role/target, MFA gần đây, audit, giới hạn phạm vi |
| Rất cao | `policy:publish`, `tenant:suspend`, `system:rotate_keys` | MFA, phê duyệt hai người, phân tách nhiệm vụ, cảnh báo và quy trình khôi phục |

Đây là **gợi ý phân loại rủi ro**, không phải tiêu chuẩn cứng. Cần dựa vào hậu quả thật của thao tác, chính sách bảo mật tổ chức và yêu cầu nghiệp vụ để quyết định.

### Step-up authentication khác authorization

Khi cần xác thực lại bằng MFA, luồng đúng là: trước tiên hệ thống biết action này nhạy cảm; sau đó yêu cầu bằng chứng xác thực đủ mạnh; cuối cùng **vẫn đánh giá authorization** theo role, resource, tenant và policy. MFA thành công không làm một `editor` trở thành `tenant_admin`.

Thông tin như `mfaVerifiedAt` hoặc `authnAssuranceLevel` nên nằm trong ngữ cảnh bảo mật do server kiểm soát. Một trường `mfaPassed=true` trong body không có giá trị cấp quyền.

### Phân tách nhiệm vụ và phê duyệt độc lập

Với việc sửa global policy, một quy trình có thể gồm:

1. Người có quyền `policy:propose` tạo bản nháp thay đổi chính sách.
2. Người độc lập có quyền `policy:approve` đánh giá, không được tự duyệt đề xuất của chính mình.
3. Dịch vụ triển khai đã xác minh phê duyệt còn hiệu lực, phiên bản được duyệt và quyền `policy:publish`.
4. Hệ thống ghi audit, triển khai chính sách, theo dõi ảnh hưởng và có phương án khôi phục.

Các bước nên được kiểm tra bằng dữ liệu phía server và trạng thái quy trình. Không nên chỉ ẩn nút “Phê duyệt của tôi” trong UI; API cũng phải từ chối self-approval nếu chính sách cấm.

### Tài khoản khẩn cấp (break-glass)

Một số tổ chức cần đường xử lý sự cố khi hệ thống quản lý quyền không hoạt động. Quyền khẩn cấp phải có **mục đích, phạm vi, thời hạn, người chịu trách nhiệm, ghi log và rà soát sau sử dụng**, kèm cách bảo vệ credential đặc biệt. Không nên biến ngoại lệ khẩn cấp thành một role global luôn được sử dụng hàng ngày.

## 6. Mô hình hóa admin action trên server

Luồng yêu cầu thay role:

```mermaid
flowchart TD
    A[Admin gửi yêu cầu đổi role] --> B[Server xác thực principal và MFA]
    B --> C[PEP tại API nhận action membership:assign_role]
    C --> D[Tải actor membership, target membership và tenant]
    D --> E[PDP đánh giá RBAC + ABAC + phạm vi + role đích]
    E -->|Deny hoặc thiếu dữ liệu| F[PEP từ chối và audit]
    E -->|Permit| G[Service thực hiện thay đổi trong transaction]
    G --> H[Kiểm tra lại guard và version tại lúc ghi]
    H -->|Hợp lệ| I[Ghi thay đổi và audit kết quả]
    H -->|Không còn hợp lệ| J[Từ chối hoặc báo xung đột và audit]
```

**PDP (Policy Decision Point)** trả quyết định cấp quyền. **PEP (Policy Enforcement Point)** ngăn hành động khi `Deny`. **PIP (Policy Information Point)** cung cấp membership, role và trạng thái từ backend; **PAP (Policy Administration Point)** quản lý policy, phiên bản và quy trình phê duyệt. Các thành phần không nhất thiết nằm ở các dịch vụ riêng, nhưng mọi đường thực hiện admin action phải dùng cùng quy tắc an toàn.

Khi thay role, dữ liệu có thể đổi giữa bước kiểm tra và bước ghi: ví dụ admin bị thu hồi quyền, thành viên bị chuyển tenant hoặc trở thành tài khoản được bảo vệ. Vì vậy, **điểm thực thi ghi cuối cùng phải giữ được các bất biến chính sách**, thông qua transaction, điều kiện cập nhật có guard, khóa hoặc cơ chế tương đương.

## 7. Ví dụ TypeScript: thay role trong tenant

Giả sử nền tảng cho `tenant_admin` gán `viewer` hoặc `editor` cho **thành viên khác đang hoạt động trong cùng tenant**. Họ không thể tự nâng quyền, cấp role quản trị hay sửa role của admin khác bằng luồng này. Một lần thay role yêu cầu MFA được xác minh cách đây tối đa 5 phút.

### Hàm quyết định quyền (PDP)

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Actor = {
  id: string;
  tenantId: string;                // Đã xác minh từ backend/session.
  tenantRoles: ReadonlySet<Role>;   // Role tại đúng tenant đích.
  mfaVerifiedAtMs: number | null;  // Chỉ nguồn xác thực tin cậy được đặt.
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
  version: number;
};

type AssignRoleContext = {
  nowMs: number;                   // Đồng hồ phía server.
  newRole: Role;
};

function canAssignRole(
  actor: Actor,
  target: TargetMembership,
  context: AssignRoleContext,
): boolean {
  if (!actor.tenantRoles.has("tenant_admin")) return false;
  if (actor.tenantId !== target.tenantId) return false;
  if (actor.id === target.userId) return false;
  if (target.status !== "active") return false;

  // Admin trong tenant không được sửa admin khác theo luồng này.
  if (target.role === "tenant_admin") return false;

  // Chỉ được ủy quyền hai role ít đặc quyền.
  if (context.newRole !== "viewer" && context.newRole !== "editor") {
    return false;
  }

  const verifiedAt = actor.mfaVerifiedAtMs;
  if (verifiedAt === null) return false;
  const elapsed = context.nowMs - verifiedAt;
  if (elapsed < 0 || elapsed > 5 * 60 * 1000) return false;

  return true;
}
```

Đoạn kiểm tra này không có nhánh `isAdmin -> true`. Quyết định được ràng buộc với **đúng action, đúng tenant, đúng target, đúng role mới và MFA**. Hàm cố ý không hỗ trợ tự động cấp `tenant_admin`.

### Endpoint thực thi (PEP)

```ts
// RequestContext, ResponseContext, repository và audit là
// giao diện minh họa, không phải framework hoàn chỉnh.
async function assignMemberRole(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Actor = req.authenticatedActor;
  const tenantId: string = req.trustedTenantContext.tenantId;
  const memberId: string = req.params.memberId;
  const proposedRole: unknown = req.body.role;

  // Validate schema, không cho client điều khiển role tùy ý.
  if (
    proposedRole !== "viewer" &&
    proposedRole !== "editor" &&
    proposedRole !== "tenant_admin"
  ) {
    return res.sendStatus(400);
  }
  const newRole: Role = proposedRole;

  // Không lấy role/tenant/actorId từ req.body để ra quyết định.
  const target = await membershipRepository.findInTenant(
    tenantId,
    memberId,
  );
  if (!target) return res.sendStatus(404);

  const ctx = {
    nowMs: Date.now(),
    newRole,
  };

  if (!canAssignRole(actor, target, ctx)) {
    await auditAdminAction({
      actorId: actor.id,
      tenantId,
      targetId: target.userId,
      action: "membership:assign_role",
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Phải thực thi các guard lần nữa trong transaction.
  // Service xác minh actor VẪN là tenant_admin ở tenant này,
  // target vẫn thuộc cùng tenant, version chưa đổi, target không
  // phải admin và role đích không vượt whitelist.
  const result = await membershipRepository.assignRoleWithGuards({
    actorId: actor.id,
    tenantId,
    targetUserId: target.userId,
    expectedVersion: target.version,
    newRole,
    requiredMfaVerifiedAtMs: actor.mfaVerifiedAtMs,
  });

  if (result !== "updated") {
    await auditAdminAction({
      actorId: actor.id,
      tenantId,
      targetId: target.userId,
      action: "membership:assign_role",
      decision: "DeniedOrConflict",
    });
    return res.sendStatus(result === "conflict" ? 409 : 403);
  }

  await auditAdminAction({
    actorId: actor.id,
    tenantId,
    targetId: target.userId,
    action: "membership:assign_role",
    decision: "Applied",
    newRole,
  });
  return res.sendStatus(204);
}
```

**Giả định quan trọng:** `assignRoleWithGuards` là hợp đồng yêu cầu service/repository **thực sự kiểm tra các bất biến khi ghi**, không chỉ nhận tên hàm và tin dữ liệu đã kiểm tra trước. Ở hệ thống triển khai, cần bảo đảm kiểm tra role hiện tại của actor, trạng thái target, tenant và version trong cùng cơ chế nhất quán; đồng thời cập nhật role, phiên bản và bản ghi audit đáng tin cậy theo yêu cầu giao dịch. Nếu không, nguy cơ *time-of-check/time-of-use* vẫn còn.

Ví dụ trên dùng `Date.now()` phía server để kiểm tra tính mới của MFA. Hệ thống thực tế cần bảo đảm timestamp MFA không bị giả mạo, có chính sách đồng bộ thời gian và cách xử lý khi session/cấp quyền bị thu hồi.

### Vì sao không dùng một middleware `requireAdmin()` cho tất cả?

Kiểm tra `requireAdmin()` thường chỉ xác định role chung. Nó không biết **thành viên đích thuộc tenant nào**, **role mới là gì**, **người dùng có đang tự tăng quyền không**, hay **có cần xác thực lại không**. Nếu dùng middleware, hãy dùng nó như lớp kiểm tra ban đầu; hàm quyết định theo resource và điểm ghi vẫn phải áp chính sách đầy đủ.

## 8. Chính sách cấp quyền phải được bảo vệ khỏi chính các admin action

Admin action có thể thay đổi **chính sách** mà các action khác dựa vào. Đây là một vùng rủi ro riêng:

- **Policy bootstrap:** Ai được tạo role quản trị đầu tiên? Quy trình khởi tạo phải có kiểm soát, không mở endpoint khởi tạo cho mọi khách đã đăng nhập.
- **Role mutation:** Không để người dùng tự thay `role`, `tenantId` hoặc `isAdmin` thông qua API cập nhật hồ sơ thông thường (*mass assignment*).
- **Policy editing:** Chỉ những người được cấp quyền `policy:update` trong phạm vi phù hợp mới sửa được quy tắc, và sửa xong không đồng nghĩa đã `policy:publish`.
- **Delegate/cấp lại quyền:** Ngăn tạo vai trò mới có quyền vượt trần được ủy nhiệm, kể cả khi role mới mang tên khác.
- **Self-approval:** Tách nhiệm vụ khi thay đổi quan trọng yêu cầu người đề xuất và người duyệt độc lập.
- **Admin impersonation:** Nếu hỗ trợ “đăng nhập thay người dùng”, phải có action riêng, thời hạn, phạm vi, hiển thị rõ phiên được ủy quyền và log actor gốc.
- **Audit tampering:** Người thay policy hoặc gán role không nên có khả năng âm thầm sửa/xóa bản ghi audit của chính hành động họ vừa thực hiện.

Với policy engine hỗ trợ các trạng thái `NotApplicable` hoặc `Indeterminate`, cần xác định cách kết hợp quyết định: **không biến “không có chính sách phù hợp” hay “không đọc được policy” thành Permit**. Các lỗi quan trọng thường xử lý theo nguyên tắc *deny by default/fail closed*.

### Thu hồi quyền và bộ nhớ đệm

Giả sử admin vừa bị thu hồi `tenant_admin` nhưng token hoặc cache policy còn quyền cũ. Nếu API đổi role chỉ kiểm tra claim cũ, admin vẫn có thể tiếp tục cấp quyền. Hệ thống cần định nghĩa thời gian hiệu lực tối đa, cơ chế invalidation, kiểm tra membership hiện tại ở nơi thích hợp và cách phản ứng khi thu hồi khẩn cấp.

Tương tự, cache kết quả authorization phải tính đến **subject, action, target, tenant, role đích, policy version và các điều kiện thời gian** nếu các thuộc tính đó ảnh hưởng quyết định. Cache `isAdmin=true` đơn giản dễ bị dùng nhầm ở tenant khác.

## 9. Các lỗ hổng thường gặp và cách nhận diện

### 9.1. Leo thang quyền theo chiều dọc (vertical privilege escalation)

Người dùng `editor` gửi `PATCH /members/me` với `{"role":"tenant_admin"}` và API cập nhật trực tiếp. Nguyên nhân là server cho phép sửa trường phân quyền bằng một action thông thường. Cần tách quyền đổi role và whitelist trường được sửa.

### 9.2. Leo thang quyền theo chiều ngang và tenant

Admin tenant A thay ID thành viên thuộc tenant B trong `PATCH /admin/members/{id}/role`. Nếu handler chỉ kiểm tra role admin mà không kiểm tra tenant trên **đúng target membership**, người dùng có thể thay quyền của tenant khác. Đây là lỗi phân quyền cấp đối tượng, có thể thuộc nhóm BOLA/IDOR.

### 9.3. Gán role cao hơn thẩm quyền của người cấp

Admin tenant A dùng payload `{"role":"platform_admin"}`, hoặc dùng role ID khác tên nhưng chứa quyền tương đương. Server phải kiểm tra danh mục role và **tập quyền thực** được phép ủy nhiệm; tránh giả định tên role luôn thể hiện đúng độ đặc quyền.

### 9.4. Kiểm tra ở frontend nhưng API vẫn thực thi

UI ẩn nút “Suspend tenant”, nhưng API cho phép mọi người dùng đã đăng nhập gọi trực tiếp. Điều kiện hiển thị không thay thế **PEP ở backend**.

### 9.5. Kiểm tra trước, thay đổi sau mà không chốt lại điều kiện

Đầu yêu cầu actor còn là admin; trong khi chờ job, quyền bị thu hồi, nhưng job vẫn gán role cho người khác. Worker và service ghi dữ liệu phải xử lý thẩm quyền đã thu hồi theo một quy tắc nhất quán: đánh giá lại hoặc dùng một ủy nhiệm có thời hạn/phạm vi rõ ràng.

### 9.6. Tác vụ hàng loạt vượt quyền

`POST /members/bulk-role-update` có thể chứa hàng trăm member ID. Chỉ cần một số ID thuộc tenant khác cũng đủ gây rò rỉ hoặc thay quyền nếu kiểm tra một lần trên danh sách. Mỗi target cần nằm trong phạm vi được phép; phản hồi lỗi và tính nguyên tử/phần thành công phải được thiết kế và audit rõ.

### 9.7. Service account là đường vòng cho đặc quyền

Một job dùng service principal có quyền toàn hệ thống có thể nhận request `tenantId` tùy ý rồi gán role mà không kiểm tra người khởi tạo. Đây là biến thể *confused deputy*: dịch vụ có thẩm quyền cao bị người thiếu quyền lợi dụng. Cần gắn job với actor gốc, action, tenant, target, policy/approval và chỉ thực hiện trong phạm vi được ủy quyền.

### 9.8. Đọc dữ liệu nhạy cảm bằng quyền quản trị tổng quát

`tenant_admin` được xem dashboard nhưng API export trả toàn bộ thông tin điểm số, email, nhật ký truy cập hoặc thông tin người học. **Quyền xem dashboard không tự động là quyền xuất dữ liệu cá nhân**. Cần action riêng, mức phân loại dữ liệu, quyền trên trường/bản ghi và audit phù hợp.

## 10. Audit và giám sát admin action

Do admin action có khả năng thay đổi quyền và phạm vi truy cập, cần audit có thể trả lời: **ai đã yêu cầu, thực hiện action gì, trên đối tượng/phạm vi nào, được cho phép theo policy nào, và thay đổi thực tế có xảy ra không?**

Một bản ghi minh họa:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "membership:assign_role",
  "resourceType": "membership",
  "targetUserId": "user-23",
  "previousRole": "viewer",
  "newRole": "editor",
  "authorizationDecision": "Permit",
  "operationStatus": "Applied",
  "policyVersion": "v3",
  "mfaMethod": "webauthn",
  "traceId": "req-abc123"
}
```

Dữ liệu là ví dụ. **Permit không có nghĩa cập nhật đã thành công**: một request có thể được cho phép nhưng thất bại vì xung đột version, giao dịch bị hủy hoặc dữ liệu không còn hợp lệ. Nên phân biệt **authorization decision** với **execution outcome** trong log.

Các khuyến nghị vận hành:

- Ghi nhận cả thao tác **bị từ chối** nếu có ích cho điều tra, nhất là nỗ lực gán role quản trị, sửa policy hoặc truy cập tenant khác.
- Bảo đảm log có quyền truy cập hạn chế, tính toàn vẹn và thời gian lưu thích hợp; người thực hiện hành động không nên tự sửa audit của mình.
- Không log mật khẩu, access token, khóa bí mật hay toàn bộ payload chứa dữ liệu cá nhân không cần thiết.
- Thiết kế alert cho hàng loạt thay đổi role, thay đổi bất thường ngoài giờ, thao tác xuyên tenant, tăng quyền liên tục hoặc sử dụng break-glass.
- Liên kết action có nhiều bước qua `traceId`, `requestId` hoặc `approvalId` để phân biệt yêu cầu, phê duyệt, thực thi và kết quả.

**Audit chỉ giúp phát hiện/điều tra; không thay cho authorization và access control.** Một log ghi “đã đổi role trái phép” sau khi commit không phải biện pháp chặn hành động.

## 11. Kiểm thử admin action theo ma trận quyền

Đối với chính sách `membership:assign_role` ở phần 7, giả sử actor và target đều đã được tải từ backend đáng tin cậy:

| Chủ thể | Resource/tenant | Role đích và ngữ cảnh | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| `tenant_admin` A | Thành viên khác đang hoạt động thuộc A, hiện là `viewer` | `editor`, MFA gần đây | `Permit` |
| `editor` A | Thành viên thuộc A | `viewer`, MFA gần đây | `Deny` vì thiếu role admin |
| `tenant_admin` A | Thành viên thuộc B | `editor`, MFA gần đây | `Deny` vì khác tenant |
| `tenant_admin` A | Chính mình tại A | `editor`, MFA gần đây | `Deny` vì tự đổi role |
| `tenant_admin` A | Thành viên thuộc A | `tenant_admin`, MFA gần đây | `Deny` vì vượt role được phép cấp |
| `tenant_admin` A | Thành viên thuộc A đang là `tenant_admin` | `viewer`, MFA gần đây | `Deny` vì target được bảo vệ |
| `tenant_admin` A | Thành viên bị `suspended` thuộc A | `editor`, MFA gần đây | `Deny` theo trạng thái target |
| `tenant_admin` A | Thành viên thuộc A | `editor`, MFA quá hạn | `Deny` theo điều kiện xác thực mạnh |
| Anonymous/credential không hợp lệ | Thành viên thuộc A | Bất kỳ | Không được thực thi; xử lý xác thực phù hợp |
| `tenant_admin` A vừa bị thu hồi quyền | Thành viên thuộc A | `editor`, token/cache còn role cũ | `Deny` khi áp chính sách thu hồi theo yêu cầu hệ thống |

### Hai lớp kiểm thử cần có

**Kiểm thử chính sách (unit/PDP):** Gọi `canAssignRole` với các tổ hợp subject, target, role đích và MFA; kiểm tra `Permit/Deny`, thiếu thuộc tính, role không nằm trong danh mục, tenant sai và điều kiện phiên hết hạn.

**Kiểm thử API/thực thi (integration/PEP):** Gọi trực tiếp endpoint qua HTTP, kể cả bỏ qua UI và thay ID/tenant/role trong payload. Xác nhận server trả mã phù hợp **và bản ghi membership không thay đổi** khi bị từ chối. Kiểm tra audit và mọi hiệu ứng phụ như email mời, sự kiện role-changed hoặc cache membership.

Ví dụ đặc tả:

```text
Given: An là tenant_admin của A; Bình là viewer của A; MFA của An còn mới
When:  An yêu cầu assign_role(Bình, editor)
Then:  role của Bình chuyển thành editor đúng một lần
And:   audit ghi actor, target, tenant, action và kết quả Applied

Given: An là tenant_admin của A; Chi là viewer của B
When:  An thay memberId bằng ID của Chi
Then:  server từ chối hoặc che giấu resource
And:   membership của Chi trong B không đổi
And:   không phát sự kiện đổi role của Chi

Given: An là tenant_admin của A
When:  An tự đặt role tenant_admin/platform_admin bằng payload trực tiếp
Then:  request bị từ chối theo validate/policy
And:   không có quyền bổ sung nào được tạo

Given: An còn claim tenant_admin trong token nhưng role đã bị thu hồi
When:  An gọi API cấp role
Then:  thao tác ghi không được phép theo chính sách thu hồi
And:   role của thành viên đích không đổi
```

### Kiểm thử nâng cao

Cần bổ sung các ca:

1. **Race condition:** actor bị thu hồi `tenant_admin` hoặc target chuyển trạng thái giữa khi kiểm tra và khi ghi.
2. **Bulk actions:** payload có nhiều member ID, trong đó có người của tenant khác.
3. **Quy trình phê duyệt:** người đề xuất cố tự duyệt hoặc lặp lại yêu cầu đã được duyệt/đã hết hạn.
4. **Đường truy cập phụ:** REST, GraphQL, RPC nội bộ, job nền, CLI vận hành và webhook cùng kiểm tra đúng action.
5. **Policy engine lỗi:** không tìm được policy, thiếu thuộc tính, cache sai tenant hoặc service cấp quyền không phản hồi.
6. **Audit:** action nhạy cảm được ghi nhận đầy đủ nhưng không chứa credential hay dữ liệu riêng tư không cần thiết.

Với admin action có hệ quả phá hủy như `tenant:suspend` hay `system:rotate_keys`, trong môi trường thử nghiệm nên dùng tài nguyên giả lập hoặc môi trường cô lập để xác minh chặn/quy trình phê duyệt, tránh làm ảnh hưởng hệ thống thật.

## 12. Bài tập thực hành

Nền tảng đào tạo có ba phạm vi: khóa học, tenant và toàn hệ thống. Các nhân vật:

- **Giảng viên:** sửa khóa học được giao phụ trách và có thể duyệt bình luận.
- **Tenant admin:** mời thành viên, gán role `viewer/editor` và quản lý cấu hình tenant của mình.
- **Platform security admin:** được đề xuất thay chính sách toàn hệ thống, nhưng việc xuất bản policy cần người duyệt độc lập.

Hãy tự thiết kế:

1. Danh mục action như `course:moderate_comments`, `membership:invite`, `membership:assign_role`, `tenant:update_settings`, `policy:propose`, `policy:approve` và `policy:publish`. Đánh dấu action nào là hành động quản trị, phạm vi và mức rủi ro.
2. Bảng quyền RBAC và điều kiện ABAC cho từng action, tối thiểu có **tenant, owner/target, role đích và trạng thái phê duyệt**.
3. Sơ đồ xử lý `membership:assign_role` từ request đến database, đánh dấu PDP, PEP, điểm tải membership và guard giao dịch.
4. Tối thiểu sáu ca kiểm thử: admin cấp editor hợp lệ, editor tự cấp admin, admin A đổi thành viên B, admin tự nâng quyền, MFA quá hạn và self-approval policy.
5. Mẫu log để phân biệt quyết định `Permit` với kết quả cập nhật thực tế, mà không ghi token hoặc bí mật xác thực.

**Tự đánh giá:** Nếu một người quản trị tenant A có thể thay quyền của thành viên tenant B khi đoán đúng ID, lỗi nằm ở đâu? Hệ thống đang thiếu **authorization ở cấp resource/tenant hoặc enforcement**. Việc kiểm tra người gọi có role “admin” là chưa đủ; phải kiểm tra **đúng membership đích** và chặn cập nhật trái phạm vi.

## Ghi nhớ

**Admin action là một hành động nghiệp vụ đặc quyền, không phải một vai trò hoặc một đường dẫn URL.** Cấp quyền cho nó luôn phải xét **subject, action, resource, context** và phân biệt rõ thẩm quyền ở cấp đối tượng, tenant hay toàn hệ thống. RBAC cung cấp tập quyền ban đầu; ABAC, giới hạn ủy quyền, MFA, phê duyệt độc lập và quyền cấp đối tượng bổ sung rào chắn phù hợp mức rủi ro. Mọi đường thực thi qua server, job nền và tầng dữ liệu phải áp quyết định đúng lúc, giữ các bất biến khi ghi và có audit/kiểm thử chứng minh rằng thao tác bị từ chối thực sự không thay đổi quyền hay dữ liệu.
