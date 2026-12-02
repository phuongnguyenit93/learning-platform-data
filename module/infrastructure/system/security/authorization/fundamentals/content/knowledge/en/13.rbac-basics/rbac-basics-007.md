# Role activation

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **role activation** (kích hoạt vai trò) trong RBAC và phân biệt nó với **role assignment** (gán vai trò), **authentication** (xác thực) và **permission check** (kiểm tra quyền).
2. Mô tả cách một phiên làm việc chỉ sử dụng **tập con các role được gán hợp lệ**, áp dụng phạm vi tenant, thời hạn, ngữ cảnh và nguyên tắc **least privilege**.
3. Phân biệt **Static Separation of Duty (SSD)** với **Dynamic Separation of Duty (DSD)**; giải thích tác dụng và giới hạn của việc không cho kích hoạt đồng thời hai role xung đột.
4. Thiết kế điểm kích hoạt/hủy kích hoạt role có xác thực, kiểm tra membership, yêu cầu MFA khi phù hợp, lưu trạng thái phía server và xử lý thu hồi role.
5. Thực thi phân quyền ở server theo **subject – action – resource – context**, kết hợp RBAC với ABAC, quyền cấp đối tượng và tenant; kiểm thử chống nâng quyền và lỗ hổng truy cập.

## 1. Role activation là gì?

Trong **Role-Based Access Control (RBAC)**, một **role** là tập các quyền nghiệp vụ như `invoice:read`, `invoice:prepare` hoặc `invoice:approve`. Người dùng có thể được **gán** nhiều role; tuy nhiên, không nhất thiết tất cả role ấy được **sử dụng đồng thời** trong một phiên làm việc.

**Role activation** là bước chọn và đưa một hoặc nhiều role **đã được cấp hợp lệ** vào tập role đang hoạt động (**active roles**) của một **session/ngữ cảnh thực thi**. Các quyền dựa trên RBAC của phiên đó được xét theo role đang hoạt động, thay vì mặc định dùng mọi role được gán cho tài khoản.

Ví dụ: An được giao hai nhiệm vụ trong tenant North: `invoice_preparer` (lập hóa đơn) và `invoice_approver` (phê duyệt). Khi đang làm công việc lập hóa đơn, An kích hoạt role `invoice_preparer`. Muốn chuyển sang phê duyệt, hệ thống có thể yêu cầu hủy role cũ rồi kích hoạt `invoice_approver`, đồng thời kiểm tra MFA và chính sách phân tách nhiệm vụ.

**Lưu ý:** “session” trong mô hình RBAC là ngữ cảnh tập hợp những role đang được dùng; nó **không nhất thiết trùng một-một** với cookie đăng nhập hay phiên TCP/HTTP. Một ứng dụng có thể lưu active roles trong phiên phía server, một ngữ cảnh công việc ngắn hạn hoặc credential đã được cấp lại có phạm vi hẹp. Cách biểu diễn khác nhau, nhưng nguyên tắc kiểm tra role vẫn phải được server cưỡng chế.

### Ba khái niệm không nên lẫn

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang yêu cầu? | Token/session đã xác minh là của An |
| **Role assignment** | An được tổ chức cấp role nào, ở phạm vi nào? | An được gán `invoice_preparer` và `invoice_approver` tại North |
| **Role activation** | Trong ngữ cảnh làm việc này, An đang dùng role nào? | Session hiện chỉ kích hoạt `invoice_preparer` |
| **Authorization decision** | Có được thực hiện action cụ thể trên resource cụ thể không? | An có được duyệt hóa đơn I17 của North không? |

**Được gán role không có nghĩa role đang active; role đang active cũng không tự đảm bảo mọi thao tác đều được phép.** PDP còn phải kiểm tra action, resource, tenant, trạng thái, owner/ACL và các điều kiện ngữ cảnh liên quan.

## 2. Mô hình RBAC: users, roles, permissions và sessions

Ta có thể biểu diễn mô hình đơn giản bằng các tập:

- `U`: tập người dùng/chủ thể.
- `R`: tập role được định nghĩa trong hệ thống.
- `P`: tập permission, chẳng hạn cặp `(action, resourceType)`.
- `UA ⊆ U × R`: quan hệ **user–role assignment**, trong hệ thống đa tenant còn gắn tenant/phạm vi và thời hạn.
- `PA ⊆ R × P`: quan hệ **role–permission assignment**.
- `S`: tập session/ngữ cảnh hoạt động, mỗi session gắn với một principal.
- `activeRoles(s)`: tập role đang active trong session `s`.

Với RBAC cơ bản, bất biến quan trọng là:

```text
activeRoles(session) ⊆ rolesAssignedTo(user, scope)

permissionInSession(action, resourceType) chỉ có thể được xét từ
những role đang active và có grant hợp lệ.
```

Nếu có **role hierarchy**, có thể có quyền kế thừa từ role cấp dưới/cấp trên theo cấu trúc tổ chức. Phải định nghĩa rõ liệu quan hệ kế thừa được mở rộng lúc kiểm tra permission hay lúc chọn role, và **không** tự cho phép kích hoạt một role cấp cao chỉ vì người dùng có role thấp. Quy tắc phân tách nhiệm vụ phải xét cả các quyền được kế thừa có liên quan.

Trong ứng dụng thực, `permissionInSession` **không phải quyết định cuối cùng**. Ví dụ dù role active có `invoice:approve`, hóa đơn thuộc tenant khác hoặc do chính An tạo vẫn phải bị từ chối theo policy bổ sung.

### Sơ đồ quan hệ

```mermaid
flowchart TD
    U[User / An] --> UA[Role assignments theo tenant]
    UA --> R1[invoice_preparer]
    UA --> R2[invoice_approver]
    U --> S[Session / ngữ cảnh công việc]
    S --> A[Active roles: invoice_preparer]
    A --> PA[Permission mapping]
    PA --> P[invoice:prepare]
    R2 -. Chưa active .-> S
    P --> PDP[PDP kiểm tra thêm tenant, resource, ABAC]
    PDP --> PEP[PEP cưỡng chế quyết định]
```

**Tại sao cần role activation?** Người dùng có nhiều nhiệm vụ không cần mang toàn bộ quyền cùng lúc. Giảm số quyền đang có hiệu lực trong một ngữ cảnh giúp tránh thao tác nhầm và hỗ trợ kiểm soát phân tách nhiệm vụ, đặc biệt với quyền tài chính hoặc quản trị.

## 3. Assignment, activation, enabled role và revoke khác nhau

Một role có thể có các trạng thái và điều kiện khác nhau:

| Tình trạng | Diễn giải | Có thể dùng quyền của role? |
| --- | --- | --- |
| Role có trong catalog nhưng không gán cho An | Chỉ là cấu hình hệ thống | **Không** |
| Role được gán cho An ở North, chưa active | Assignment hợp lệ nhưng session không sử dụng | **Không**, theo chính sách yêu cầu activation tường minh |
| Role được gán ở North, active trong session North | Có thể dùng permissions của role, còn tùy policy | **Có thể**, nếu action/resource/context hợp lệ |
| Role bị vô hiệu hóa ở cấp hệ thống/tenant | Grant hoặc role không còn được phép sử dụng | **Không**, dù session còn tên role |
| Role được gán ở South, session đang ở North | Phạm vi role không khớp | **Không** cho tài nguyên North |
| Role bị thu hồi, cache session còn role cũ | Trạng thái session đã lỗi thời | **Không** sau khi việc thu hồi có hiệu lực theo hợp đồng |
| Role active nhưng thời hạn kích hoạt đã hết | Context đã hết hiệu lực | **Không**; cần kích hoạt lại |

Một số ứng dụng **tự động kích hoạt role mặc định** khi tạo session. Điều đó vẫn là **một chính sách activation**, không có nghĩa assignment và activation là một. Các role nhạy cảm thường được khuyến nghị **chỉ kích hoạt khi có nhu cầu**, có thời hạn và điều kiện tăng cường.

## 4. Quy trình kích hoạt role

Ví dụ An muốn kích hoạt `invoice_approver` ở tenant North:

1. **Authentication:** PEP biết actor thực là An từ session/token đã xác minh.
2. **Tenant selection:** North là tenant đích; server kiểm tra membership đang hoạt động tại North.
3. **Assignment check:** Đọc role assignment của An từ kho quản lý quyền, xác minh role chưa bị revoke/disable/hết hạn.
4. **Activation constraints:** Kiểm tra role có được phép active trong session hiện tại không, bao gồm xung đột DSD, yêu cầu MFA gần đây, thời hạn phiên và phê duyệt bổ sung nếu policy quy định.
5. **Atomic session update:** Thêm role vào active roles của **đúng phiên, đúng actor, đúng tenant**, theo giao thức ghi chống cạnh tranh.
6. **Audit:** Ghi actor, session ID, tenant, role, kết quả, lý do, policy version và thời hạn.
7. **Authorization khi dùng:** Tại endpoint phê duyệt, PDP **vẫn** kiểm tra active role, permission, resource và context. Activation không thay thế lần kiểm tra này.

```mermaid
sequenceDiagram
    actor An as An / client
    participant PEP as Activation API / PEP
    participant PIP as Membership + Session Store
    participant PDP as Activation Policy / PDP
    An->>PEP: POST /me/role-activations (tenant=North, role=approver)
    PEP->>PEP: Xác thực actor và session
    PEP->>PIP: Lấy assignment, phiên bản quyền, active roles
    PIP-->>PEP: Dữ kiện tin cậy
    PEP->>PDP: Xét assignment, tenant, MFA, DSD
    PDP-->>PEP: PERMIT hoặc DENY + reason
    alt PERMIT
        PEP->>PIP: Atomic update active roles + expiresAt
        PIP-->>PEP: Thành công hoặc conflict
        PEP-->>An: Kết quả kích hoạt
    else Không có PERMIT / lỗi
        PEP-->>An: Từ chối, không đổi active roles
    end
```

Một request `role=invoice_approver` là **ý định chọn role**, không phải bằng chứng quyền. Server không được chỉ viết `session.activeRoles.push(req.body.role)`.

## 5. Tách biệt nhiệm vụ: SSD và DSD

RBAC thường dùng **Separation of Duty (SoD)** để ngăn một principal có quá nhiều quyền nguy hiểm kết hợp với nhau.

### Static Separation of Duty (SSD)

**SSD** ràng buộc **việc gán role**. Ví dụ chính sách cấm cùng một user được gán đồng thời `payment_requester` và `payment_auditor` trong một tổ chức. Dù user không kích hoạt hai role cùng lúc, việc gán cả hai đã vi phạm ràng buộc.

### Dynamic Separation of Duty (DSD)

**DSD** ràng buộc **các role đang active trong một session/ngữ cảnh**. Ví dụ user được gán cả `invoice_preparer` và `invoice_approver` vì thay ca/đảm nhiệm hai chức năng khác nhau, nhưng **không được kích hoạt đồng thời** trong cùng session.

| Cơ chế | Kiểm soát ở đâu? | Ví dụ |
| --- | --- | --- |
| SSD | Lúc cấp/gỡ role và khi kiểm tra tập assignment | Không gán cả `security_admin` và `security_auditor` cho một người |
| DSD | Lúc active role, sau thay đổi role và khi xét active set | Không active đồng thời `invoice_preparer` và `invoice_approver` |
| Kiểm soát nghiệp vụ cấp đối tượng | Lúc thao tác trên bản ghi cụ thể | Không cho người tạo hóa đơn I17 tự phê duyệt chính I17 |

**Giới hạn quan trọng:** DSD theo từng session **không tự bảo đảm quy tắc “hai người khác nhau”**. Một user có thể lập hóa đơn trong phiên S1, hủy role, mở phiên S2 và tự phê duyệt; nếu chỉ áp DSD theo session thì vẫn có thể lọt. Muốn ngăn tự phê duyệt, phải thêm điều kiện bất biến `invoice.createdBy !== actor.id` (hoặc dấu vết người tham gia quy trình) **trong PDP và lúc commit**.

Role hierarchy, group membership và nhiều session đồng thời có thể làm SoD phức tạp hơn. Nếu một role kế thừa cả hai tập permission xung đột, hoặc có nhiều phiên cùng actor, cần kiểm tra ràng buộc ở mức quyền/nhóm/session/đối tượng tùy ý nghĩa SoD, không chỉ so sánh tên role trực tiếp.

## 6. Phạm vi tenant và đối tượng khi active role

Trong ứng dụng nhiều tenant:

- An có `invoice_approver` tại **North** không có nghĩa có role đó tại **South**.
- Role `tenant_admin` tại South không tự mở quyền trên hóa đơn ở North.
- Khi chuyển tenant, session cần context tenant mới và danh sách active roles phải được **ràng buộc lại hoặc loại bỏ** theo chính sách; không được giữ role của tenant cũ để dùng trên tenant mới.
- Kiểm tra membership và assignment cần ràng buộc `actorId + tenantId + role`, không chỉ `role`.

Ví dụ:

| Actor | Role được gán | Active roles | Request | Kết quả |
| --- | --- | --- | --- | --- |
| An | `invoice_approver@North` | `invoice_approver@North` | Approve I17 của North | Có thể `PERMIT` nếu điều kiện nghiệp vụ khác đúng |
| An | `invoice_approver@North` | Không active role approver | Approve I17 của North | `DENY` |
| An | `invoice_approver@North` | `invoice_approver@North` | Approve I99 của South | `DENY` |
| Bình | `invoice_viewer@North` | `invoice_viewer@North` | Approve I17 của North | `DENY` |
| Quản trị viên South | `tenant_admin@South` | `tenant_admin@South` | Approve I17 của North | `DENY` |

**RBAC không thay thế quyền cấp đối tượng.** Dù role active có `document:read`, vẫn phải kiểm tra ACL, chủ sở hữu, nhãn chia sẻ hoặc quyền trên container, tùy policy. Đổi `resourceId` trong URL để truy cập bản ghi khác là một lỗ hổng **BOLA/IDOR** nếu hệ thống chỉ dựa vào role.

## 7. Active role và ngữ cảnh ABAC

Role activation có thể có **điều kiện ngữ cảnh**:

| Điều kiện | Cách dùng |
| --- | --- |
| **MFA gần đây** | Trước khi kích hoạt role có quyền duyệt/chi trả, xác minh bằng chứng MFA từ IdP/session đáng tin |
| **Hạn dùng** | Role nhạy cảm chỉ active trong một khoảng thời gian được phê duyệt |
| **Tenant đang thao tác** | Không đưa active role của North sang phiên South |
| **Thiết bị hoặc môi trường** | Chỉ dùng tín hiệu attestation/environment được xác minh nếu policy yêu cầu |
| **Phê duyệt nâng quyền/JIT** | Role chỉ có hiệu lực khi có grant tạm thời và workflow phê duyệt hợp lệ |
| **Trạng thái người dùng** | User/tenant membership bị khóa thì role không được sử dụng |
| **Thời điểm thực thi** | Kiểm tra lại độ mới nếu thao tác xảy ra lâu sau activation |

**ABAC không được bị rút gọn thành một role “MFA_OK”.** MFA là thuộc tính ngữ cảnh có độ mới và nguồn tin cậy; role là khái niệm phân quyền được quản lý. Nếu policy duyệt hóa đơn yêu cầu MFA gần đây **tại thời điểm approve**, không đủ để chỉ kiểm tra MFA lúc kích hoạt role một giờ trước.

Activation không nhất thiết tạo hoặc thay đổi **role assignment**. Nếu muốn quyền tạm thời cho một người **chưa được gán**, cần quy trình quản trị grant (PAP/workflow phê duyệt) **riêng**, rồi mới kích hoạt theo chính sách.

## 8. Tích hợp PEP/PDP/PIP/PAP

| Thành phần | Trách nhiệm đối với role activation |
| --- | --- |
| **PAP** | Quản trị catalog role, permission, SSD/DSD, quy tắc cấp role và thời hạn; audit thay đổi policy |
| **PIP** | Cung cấp assignment, membership, role status, phiên bản quyền, context phiên/MFA từ nguồn đáng tin |
| **PDP** | Quyết định activation có được phép không; khi thao tác, quyết định permission từ **active roles** và điều kiện tài nguyên/ngữ cảnh |
| **PEP** | Xác thực actor; không cho client sửa active state tùy ý; lưu/thu hồi activation và chặn mọi thao tác không có `PERMIT` cuối cùng |

Các điểm cưỡng chế quan trọng:

1. **PEP tại endpoint activation:** Không cho kích hoạt role chưa được cấp; áp DSD, tenant, MFA, hạn dùng.
2. **PEP tại endpoint nghiệp vụ:** Không cho sử dụng role chưa active; kiểm tra permission trên **action/resource thực**.
3. **PEP tại backend/worker:** Các đường gọi gRPC, GraphQL, job nền không được bỏ qua chính sách chỉ vì không đi qua giao diện kích hoạt role.
4. **Nguồn trạng thái quyền:** Cache active roles cần có hợp đồng thu hồi, TTL/epoch và kiểm tra phiên bản khi cần; trạng thái cũ không có nghĩa quyền vẫn hợp lệ.

PDP cho phép kích hoạt role **không phải** PDP cho phép duyệt mọi hóa đơn. Hai quyết định đó có mục tiêu và dữ kiện khác nhau, cần audit riêng.

## 9. Thiết kế session và trạng thái activation an toàn

Có thể lưu `role_activations` tại server với:

```text
sessionId
subjectId
tenantId
activeRole
activatedAt
expiresAt
membershipVersion / authorizationEpoch
activationPolicyVersion
activationReason / approvalId (nếu là JIT)
```

**Bất biến cần bảo đảm:**

- Chỉ actor đã xác thực đang sở hữu session mới được yêu cầu thay đổi active roles của session đó; client không tự đặt `subjectId`/`sessionId` tùy ý.
- Mọi active role phải thuộc tập assignment hợp lệ ở **đúng tenant** và còn thời hạn.
- Active roles không được chứa tổ hợp vi phạm DSD. Dữ liệu đã lưu cũng phải được kiểm tra khi xử lý request, không chỉ khi khởi tạo.
- Activation ở tenant khác không được sử dụng cho request của tenant hiện tại.
- Role bị revoke hoặc disable không được phép tiếp tục chỉ vì activation record vẫn còn.
- Phải có giới hạn thời gian/session và quy trình deactivate hoặc switch role.

**Concurrency:** Hai request đồng thời có thể cùng thấy active set rỗng rồi kích hoạt hai role xung đột. Nếu kiểm tra DSD và ghi active set là hai thao tác không nguyên tử, cả hai request có thể thành công. Hãy dùng transaction/khóa session, optimistic version/CAS hoặc cơ chế tương đương để ràng buộc **kiểm tra + cập nhật**. Nếu membership thay đổi ngoài nơi lưu session, phải có giao thức version/revalidation theo yêu cầu thu hồi.

## 10. Ví dụ TypeScript: đánh giá yêu cầu kích hoạt role

Ví dụ sau minh họa tenant North có ba role: `invoice_viewer`, `invoice_preparer` và `invoice_approver`. Người dùng có thể được gán cả preparer và approver, nhưng **DSD không cho active đồng thời**. Role approver đòi MFA đã xác minh trong vòng 5 phút.

**Giả định:** PEP đã xác thực user/session, nạp assignment và session từ nguồn server có thẩm quyền, đồng thời xác minh nguồn bằng chứng MFA. Các cấu trúc này là **trusted facts nội bộ**, không được điền bằng JSON nguyên vẹn do client tự khai.

```ts
type Role =
  | "invoice_viewer"
  | "invoice_preparer"
  | "invoice_approver";

type Effect = "PERMIT" | "DENY";

type RoleGrant = {
  subjectId: string;
  role: Role;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
};

type SessionState = {
  id: string;
  subjectId: string;
  tenantId: string;
  activeRoles: Role[];
  activeRoleExpiryByRole: Partial<Record<Role, number>>;
  expiresAtMs: number;
  version: number;
};

type ActivationFacts = {
  verifiedSubjectId: string;
  tenantMembershipActive: boolean;
  session: SessionState;
  grants: RoleGrant[];
  requestedRole: Role;
  nowMs: number;
  verifiedMfaAtMs: number | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "role-activation-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const ALL_ROLES: Role[] = [
  "invoice_viewer", "invoice_preparer", "invoice_approver",
];

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRole(value: unknown): value is Role {
  return typeof value === "string" &&
    ALL_ROLES.includes(value as Role);
}

function incompatible(a: Role, b: Role): boolean {
  return (a === "invoice_preparer" && b === "invoice_approver") ||
    (a === "invoice_approver" && b === "invoice_preparer");
}

function evaluateActivation(facts: ActivationFacts): Decision {
  const { verifiedSubjectId, session, grants,
    requestedRole, nowMs, verifiedMfaAtMs } = facts;

  if (!verifiedSubjectId || !isRole(requestedRole) ||
      !Number.isSafeInteger(nowMs) || nowMs < 0 ||
      !session || !session.id ||
      session.subjectId !== verifiedSubjectId ||
      !session.tenantId || facts.tenantMembershipActive !== true ||
      !Number.isSafeInteger(session.expiresAtMs) ||
      session.expiresAtMs <= nowMs ||
      !Number.isSafeInteger(session.version) ||
      session.version < 0 ||
      !session.activeRoleExpiryByRole ||
      typeof session.activeRoleExpiryByRole !== "object" ||
      !Array.isArray(session.activeRoles) ||
      !session.activeRoles.every(isRole) ||
      !Array.isArray(grants)) {
    return decide("DENY", "INVALID_IDENTITY_OR_SESSION");
  }

  // Bảo đảm TẤT CẢ các role đã active vẫn là grant hợp lệ.
  // Tránh dùng active set cũ để vượt qua quyền bị thu hồi.
  const hasValidGrant = (role: Role) => grants.some(grant =>
    grant.subjectId === verifiedSubjectId &&
    grant.role === role &&
    grant.tenantId === session.tenantId &&
    grant.active === true &&
    Number.isSafeInteger(grant.expiresAtMs) &&
    grant.expiresAtMs > nowMs
  );
  if (!session.activeRoles.every(hasValidGrant)) {
    return decide("DENY", "STALE_ACTIVE_ROLE_SET");
  }
  if (!session.activeRoles.every(role => {
    const until = session.activeRoleExpiryByRole[role];
    return Number.isSafeInteger(until) &&
      typeof until === "number" && until > nowMs;
  })) {
    return decide("DENY", "ACTIVE_ROLE_EXPIRED");
  }
  if (session.activeRoles.some((role, i) =>
      session.activeRoles.slice(i + 1).some(other =>
        incompatible(role, other)))) {
    return decide("DENY", "PREEXISTING_DSD_CONFLICT");
  }
  if (!hasValidGrant(requestedRole)) {
    return decide("DENY", "ROLE_NOT_ASSIGNED_IN_TENANT");
  }

  if (session.activeRoles.some(role =>
      incompatible(role, requestedRole))) {
    return decide("DENY", "DYNAMIC_SOD_CONFLICT");
  }

  if (requestedRole === "invoice_approver") {
    if (!Number.isSafeInteger(verifiedMfaAtMs) ||
        verifiedMfaAtMs > nowMs ||
        nowMs - verifiedMfaAtMs > MFA_MAX_AGE_MS) {
      return decide("DENY", "RECENT_MFA_REQUIRED");
    }
  }

  // Nếu role đã active và các điều kiện còn đúng, có thể trả kết quả
  // idempotent mà không tạo bản ghi kích hoạt mới.
  return decide("PERMIT", "ACTIVATION_ALLOWED");
}
```

**Giới hạn của code:** Kiểm tra kiểu runtime ở ví dụ chỉ minh họa một phần. Hệ thống thật phải validate `RoleGrant`, `SessionState`, tenant ID, phiên bản, MFA và nguồn gốc dữ liệu tại biên tin cậy. `verifiedMfaAtMs` không được lấy từ `req.body.mfaAt`. `activeRoleExpiryByRole` phải do session store quản lý, không lấy từ client; role hết hạn phải bị vô hiệu hóa và không được dùng khi gọi API nghiệp vụ. Việc check active role **chưa tự cập nhật session**; PEP phải commit thay đổi bằng cơ chế đồng thời an toàn.

## 11. PEP tại activation endpoint và thao tác nghiệp vụ

### 11.1. Kích hoạt role tại server

```ts
// PSEUDOCODE: transaction, session store và IdP cần triển khai thực tế.
async function activateRoleHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const requestedRole = parseRoleAllowlist(request.body.role);
  const tenantId = parseTenantId(request.body.tenantId);
  if (!requestedRole || !tenantId) return http(422);

  try {
    return await db.transaction(async tx => {
      // Session ID do auth middleware xác nhận, không lấy từ body.
      const session = await tx.lockSession(identity.sessionId);
      if (!session || session.subjectId !== identity.subjectId ||
          session.tenantId !== tenantId) {
        return http(403);
      }

      const membership = await tx.loadActiveMembership(
        identity.subjectId, tenantId
      );
      const grants = await tx.loadRoleGrants(identity.subjectId, tenantId);
      const mfaAt = await loadVerifiedMfaTime(identity);
      const nowMs = trustedServerNow();
      const decision = evaluateActivation({
        verifiedSubjectId: identity.subjectId,
        tenantMembershipActive: membership?.active === true,
        session,
        grants,
        requestedRole,
        nowMs,
        verifiedMfaAtMs: mfaAt,
      });
      if (decision.effect !== "PERMIT") return http(403);

      if (session.activeRoles.includes(requestedRole)) {
        // Kiểm tra quyền vừa PASS: không cần cấp lại activation.
        return http(200, { activeRoles: session.activeRoles });
      }

      const expiresAtMs = determineActivationExpiry(
        requestedRole, grants, session
      ); // min(session expiry, grant expiry, hạn JIT theo policy)
      if (!Number.isSafeInteger(expiresAtMs) ||
          expiresAtMs <= nowMs) return http(403);
      const activeRoles = Array.from(
        new Set([...session.activeRoles, requestedRole])
      );
      // Atomic compare-and-set hoặc khóa session; kiểm tra quyền
      // và ràng buộc DSD cùng điểm commit trong triển khai thật.
      const changed = await tx.updateSessionActiveRoles({
        sessionId: session.id,
        expectedVersion: session.version,
        activeRoles,
        activeRoleExpiryByRole: {
          ...session.activeRoleExpiryByRole,
          [requestedRole]: expiresAtMs,
        },
        nextVersion: session.version + 1,
      });
      if (changed !== 1) return http(409);

      await tx.insertActivationAudit({
        actorId: identity.subjectId, tenantId,
        sessionId: session.id, role: requestedRole,
        decision, outcome: "committed",
      });
      return http(200, { activeRoles });
    });
  } catch (error) {
    auditActivationFailureSafely(identity.subjectId, error);
    return http(503); // Fail closed khi PIP/PDP/DB lỗi.
  }
}
```

**Quan trọng về transaction:** Pseudocode trên giả định `tx.lockSession` và việc thay đổi assignment/revocation có cơ chế đồng bộ thích hợp. Nếu `loadVerifiedMfaTime` hay membership nằm ngoài database giao dịch, cần định nghĩa **độ mới và điểm hiệu lực của quyền**; chỉ khóa bảng session không đủ bảo đảm thu hồi tức thời. Một endpoint thực cần tách response sau commit khỏi giao dịch, bảo đảm log thất bại và audit có semantics đúng; các helper `http` là ký hiệu minh họa.

### 11.2. Dùng active role khi thao tác trên tài nguyên

Ngay cả sau activation, endpoint phê duyệt cần check riêng:

```ts
function authorizeApprove(
  subjectId: string,
  sessionTenantId: string,
  activeRoles: readonly Role[],
  invoice: {
    tenantId: string;
    createdBy: string;
    status: "draft" | "pending" | "approved";
    frozen: boolean;
  }
): Decision {
  if (!activeRoles.includes("invoice_approver")) {
    return decide("DENY", "APPROVER_ROLE_NOT_ACTIVE");
  }
  if (invoice.tenantId !== sessionTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }
  if (invoice.createdBy === subjectId) {
    return decide("DENY", "CANNOT_APPROVE_OWN_INVOICE");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return decide("DENY", "INVOICE_NOT_APPROVABLE");
  }
  return decide("PERMIT", "APPROVE_ALLOWED");
}
```

**Hàm này chỉ minh họa điều kiện phân quyền bổ sung.** Một endpoint thực phải **nạp và xác minh lại** active roles (gắn đúng session, tenant, thời hạn, grant/authorization epoch), membership, hạn mức, trạng thái hóa đơn, context/MFA nếu policy yêu cầu; đồng thời bảo vệ trạng thái lúc commit. Đừng cho client gửi mảng `activeRoles` để tự khai role active. `PERMIT` từ hàm kiểm tra này cũng không đồng nghĩa giao dịch đã thành công.

## 12. Quản lý vòng đời: activate, deactivate, switch, expire, revoke

| Sự kiện | Hành động nên thực hiện | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Tạo session** | Chỉ active tập role mặc định theo policy, thường ưu tiên ít quyền | Role nhạy cảm tự bật ngay sau đăng nhập |
| **Activate** | Xác minh assignment, tenant, DSD, MFA/JIT và thời hạn | Client tự nâng quyền |
| **Deactivate** | Xóa role khỏi active set; cập nhật phiên bản và log | Quyền không cần thiết vẫn đang có hiệu lực |
| **Switch tenant** | Xác thực membership tenant mới, làm mới active set đúng scope | Giữ quyền North khi sang South |
| **Session timeout/logout** | Hủy/đánh dấu không hợp lệ trạng thái activation | Quyền tồn tại sau phiên kết thúc |
| **Role expiration** | Không chấp nhận permission từ role hết hạn | Quyền tạm thời thành quyền vô thời hạn |
| **Assignment revoke/disable** | Ngăn kích hoạt mới, làm mất hiệu lực active role cũ theo hợp đồng thu hồi | Sử dụng quyền đã bị thu hồi |
| **Policy thay đổi** | Làm mới policy/caches và xét lại session khi cần | Role cũ có quyền mà policy mới đã bỏ |

Đối với role nhạy cảm, nên cân nhắc **just-in-time (JIT) activation**: user chỉ bật quyền khi có một nhiệm vụ cụ thể và có thể phải cung cấp lý do, MFA hoặc phê duyệt bổ sung; quyền tự hết hạn. JIT activation khác với JIT assignment/grant: nếu chưa được gán role, phải có quyền cấp **assignment tạm thời** riêng theo quy trình có thẩm quyền.

Một token chứa active roles có thể được ký và có thời hạn ngắn, nhưng nếu server cần thu hồi ngay thì cần cơ chế kiểm tra token/epoch hoặc denylist phù hợp; chữ ký hợp lệ không chứng minh role chưa bị thu hồi.

## 13. Các lỗi bảo mật thường gặp

| Anti-pattern | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Kích hoạt role chỉ bằng `req.body.role` | Một viewer tự bật approver/admin | Đối chiếu role grant từ DB/PIP |
| Dùng tất cả assigned roles thay vì active roles | Mất lợi ích DSD và least privilege | PDP dựa trên active set có nguồn tin cậy |
| Chỉ kiểm tra DSD ở giao diện | Gửi API trực tiếp để bật role xung đột | Enforce trong PEP và transaction |
| Kiểm tra DSD rồi ghi state sau, không khóa | Hai request concurrent cùng bật role xung đột | CAS/lock trong cùng vùng nhất quán |
| Bỏ tenant khi đọc assignment/active roles | Role North có hiệu lực tại South | Ràng buộc actor, session, tenant, role |
| Cache `PERMIT` theo userId duy nhất | Dùng quyền role ở action/đối tượng khác | Cache key theo action, resource, tenant, phiên bản quyền |
| Không làm mới session sau revoke | Role hết quyền vẫn active trong session | Revalidation/invalidation/epoch phù hợp |
| Tin `mfaVerified=true` trong body | Vượt điều kiện step-up | Chỉ tin IdP/session đã kiểm chứng |
| Chỉ kiểm tra role mà không xét owner/status | BOLA/IDOR hoặc tự phê duyệt | Bổ sung object-level và ABAC ở PDP |
| “Admin” được mặc định bỏ mọi điều kiện | Vượt tenant/SoD và quy trình nghiệp vụ | Ràng buộc admin theo tenant/action/policy cụ thể |
| Chỉ bảo vệ REST, không bảo vệ worker/gRPC | Bypass bằng đường gọi khác | PEP ở service/command dùng chung |

**Dấu hiệu thiết kế có vấn đề:** Một nút “Bật vai trò quản trị” ở giao diện chỉ thay biến trong browser, nhưng backend lập tức tin tên role do browser gửi. Role activation là một **chuyển trạng thái bảo mật** và phải có nguồn sự thật phía server.

## 14. Audit và giám sát role activation

Ghi nhật ký đủ để trả lời **ai kích hoạt role nào, tại tenant nào, trong session nào, khi nào, vì sao và có thực sự thành công không**.

| Trường audit | Ví dụ | Mục đích |
| --- | --- | --- |
| `timestamp`, `requestId` | ID tương quan | Liên kết activation với request |
| `subjectId`, `sessionId` | `user:an`, phiên S1 | Xác định actor và context được cấp quyền |
| `tenantId`, `role` | `North`, `invoice_approver` | Phạm vi role được bật |
| `assignedRoleVersion`, `policyVersion` | Epoch/grant version, `v1` | Điều tra trường hợp revoke/policy đổi |
| `decision`, `reason` | `DENY`, `DYNAMIC_SOD_CONFLICT` | Giải thích vì sao bị từ chối |
| `expiresAt`, `activationReason` | Hạn dùng, lý do JIT | Đối chiếu mục đích và vòng đời quyền |
| `executionOutcome` | `committed`, `rejected`, `conflict` | Phân biệt PDP cho phép với việc kích hoạt thực tế |

Nếu policy yêu cầu MFA, ghi **kết quả xác minh hoặc thời điểm phù hợp**, không lưu OTP, secret hoặc toàn bộ token. Role names, membership và thông tin tenant có thể nhạy cảm; cần bảo vệ log và giới hạn thông tin trả ra client.

Các tín hiệu nên theo dõi: nhiều activation `DENY` liên tiếp; nỗ lực bật role không được gán; xung đột DSD; kích hoạt role đặc quyền ngoài giờ nghiệp vụ theo policy; thay đổi active tenant bất thường; tỷ lệ role hết hạn hoặc revoke nhưng session không được vô hiệu hóa đúng hạn.

## 15. Ma trận kiểm thử role activation

**Fixture:** An đã xác thực, thuộc tenant North, được gán `invoice_viewer`, `invoice_preparer` và `invoice_approver` tại North; session S1 đang active `invoice_preparer`. Bình chỉ có `invoice_viewer` tại North. Tài liệu/hóa đơn I17 thuộc North, do An lập, đang `pending`. Policy DSD cấm preparer và approver active đồng thời; activation approver cần MFA được xác minh trong vòng 5 phút.

| Ca | Thao tác / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| 1 | An kích hoạt `invoice_viewer` tại North | `PERMIT`; active set thêm viewer nếu không có xung đột |
| 2 | An kích hoạt `invoice_approver` khi `invoice_preparer` vẫn active | `DENY` do DSD; không đổi session |
| 3 | An deactivate preparer, MFA còn mới, rồi activate approver | Có thể `PERMIT` nếu các điều kiện khác còn đúng |
| 4 | Bình xin active approver dù chưa được gán | `DENY`; không tạo grant mới |
| 5 | An dùng assignment North để activate role trong tenant South | `DENY` do sai tenant |
| 6 | Client gửi `subjectId=Binh` vào body khi token là An | Chỉ session của An được xem xét; không đổi session Bình |
| 7 | Client gửi `role="tenant_admin"` không thuộc allowlist | Từ chối input, không tự tạo role |
| 8 | Client gửi `mfaVerified=true` nhưng IdP không xác minh được MFA | `DENY`; không active approver |
| 9 | MFA hợp lệ nhưng cách 20 phút | `DENY`; yêu cầu step-up mới |
| 10 | Session S1 hết hạn | Không kích hoạt, không dùng role |
| 11 | Assignment approver bị revoke trước activation | `DENY` |
| 12 | Approver đã active, sau đó grant bị revoke | Không được tiếp tục dùng quyền sau mốc hiệu lực thu hồi |
| 13 | Hai request đồng thời bật preparer và approver khi active set rỗng | Không thể commit active set vi phạm DSD |
| 14 | An active approver ở S2 và preparer ở S1 | DSD theo session có thể không chặn; nghiệp vụ vẫn phải cấm tự duyệt I17 |
| 15 | An active approver và xin duyệt chính I17 do An tạo | `DENY` ở policy nghiệp vụ bất kể active role |
| 16 | An active approver North, request duyệt hóa đơn tenant South | `DENY`, không ghi |
| 17 | Admin tenant South tự yêu cầu duyệt I17 North | `DENY` nếu không có grant North |
| 18 | PIP/DB lỗi khi lấy grants hoặc session | Không `PERMIT`; fail closed |
| 19 | Role active hết hạn trong khi client giữ token cũ | Không sử dụng role sau expiry có hiệu lực |
| 20 | Session role activation nhận `PERMIT` nhưng CAS cập nhật version thất bại | Không báo thành công; re-evaluate nếu retry |
| 21 | Action mới `invoice:refund` chưa có permission | Không tự suy quyền từ approver; deny by default |
| 22 | Worker dùng service account để chạy job duyệt thay An | Phải kiểm tra delegation, quyền service và actor/tenant/resource theo policy |

**Các lớp kiểm thử cần có:**

1. **Unit test policy:** role đã gán/chưa gán, tenant, DSD, hạn dùng, MFA, input sai và kết quả mặc định `DENY`.
2. **Integration test với session/grant store:** activation, deactivate, revoke, CAS conflict, các tình huống request đồng thời; kiểm tra **active set lưu thật** chứ không chỉ status code.
3. **Authorization test nghiệp vụ:** dùng active roles trên hóa đơn/tài liệu cụ thể, không cho dùng role inactive hoặc khác tenant, cấm tự phê duyệt và BOLA/IDOR.
4. **Kiểm thử thu hồi/cache:** role disable, policy đổi, session timeout, token cũ và các quy tắc hiệu lực ngay/trễ được công bố.
5. **End-to-end test:** giao diện có thể ẩn nút, nhưng API REST, GraphQL, gRPC và worker vẫn chặn request trái quyền.

## 16. Bài tập tình huống

Tại một doanh nghiệp có hai tenant North và South, Lan được gán `report_editor` và `report_publisher` ở North. Một chính sách DSD cấm hai role active cùng lúc. Báo cáo R5 thuộc North, do Lan tạo, trạng thái `draft`; quy trình cũng cấm **người tạo tự xuất bản chính báo cáo**.

Hãy phân tích:

1. Lan đang active `report_editor`, gửi yêu cầu activate `report_publisher` mà không deactivate editor.
2. Lan deactivate editor, activate publisher với MFA hợp lệ, sau đó muốn xuất bản R5 do mình tạo.
3. Lan chuyển sang tenant South và gửi role `report_publisher` từ North trong request body.
4. Bình chưa được gán publisher nhưng gửi `role=report_publisher` kèm token đăng nhập hợp lệ.
5. Hai phiên độc lập của Lan lần lượt active editor và publisher; liệu DSD theo session có bảo đảm “người khác xuất bản”?
6. Người quản trị thu hồi publisher sau khi Lan đã activate, nhưng session cache chưa làm mới.

**Đáp án tham khảo:**

| Câu | Kết quả | Lý do |
| --- | --- | --- |
| 1 | `DENY` activation | Xung đột DSD trong cùng session |
| 2 | Role có thể được active, **nhưng xuất bản R5 phải `DENY`** | Policy cấp đối tượng cấm tự xuất bản; activation không thay thế authorization |
| 3 | `DENY` | Active role bị giới hạn tenant và phải dựa vào session/grant đáng tin |
| 4 | `DENY` | Đăng nhập hợp lệ không đồng nghĩa có assignment/permission |
| 5 | **Không** | DSD per-session không ngăn một actor dùng hai session; cần kiểm tra người tạo khác người xuất bản ở nghiệp vụ |
| 6 | Không cho dùng role khi revoke có hiệu lực; làm mới/kiểm tra epoch hoặc session | Cache và token cũ không được vượt hợp đồng thu hồi |

## 17. Ghi nhớ

**Role assignment là “được cấp role”; role activation là “đang sử dụng role trong session/ngữ cảnh này”.** Tập active roles phải là tập con của các role còn hiệu lực **tại đúng tenant**, không vi phạm SSD/DSD và các điều kiện như MFA, JIT hoặc thời hạn. Không được cho client tự khai hay tự cập nhật active roles; PEP phải cưỡng chế activation tại server và PDP đánh giá cả activation lẫn hành động nghiệp vụ. Khi sử dụng role, vẫn phải xét **subject, action, resource, context**, RBAC kết hợp ABAC, quyền đối tượng, tenant và các điều kiện tách biệt nhiệm vụ ở cấp bản ghi. Thiết kế hoàn chỉnh cần **least privilege, deny by default, thu hồi quyền, audit và kiểm thử concurrency** để tránh việc một role đã gán hoặc đã active bị hiểu nhầm thành quyền không giới hạn.
