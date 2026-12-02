# Admin impersonation — Mô phỏng phiên người dùng dành cho quản trị viên an toàn

> **Chương:** Impersonation  
> **Module:** §SECURITY_AUTHORIZATION_FUNDAMENTALS§  
> **Trọng tâm:** Cho phép nhân sự hỗ trợ/quản trị dùng ngữ cảnh của người dùng khác để điều tra sự cố mà **không đánh mất danh tính người thao tác thật**, không tự nâng quyền, không vượt tenant và có kiểm toán rõ ràng.

Khách hàng phản ánh user §u18§ trong tenant §t1§ không thấy báo cáo. Nhân viên hỗ trợ §admin7§ muốn tái hiện trải nghiệm của §u18§. Một cách triển khai nguy hiểm là cho frontend gửi header:

~~~http
GET /api/reports
X-Impersonate-User: u18
~~~

rồi backend làm:

~~~ts
// KHÔNG AN TOÀN: user tự quyết định danh tính hiệu lực.
request.user = await users.findById(
  request.headers["x-impersonate-user"]
);
~~~

Kẻ gọi có thể thử §X-Impersonate-User: ceo§ hoặc §X-Impersonate-User: global-admin§. Ngay cả khi chỉ role hỗ trợ được đặt header, một support admin vẫn có thể vượt đối tượng, tenant, action hoặc mục đích nếu server thiếu policy chi tiết.

**Admin impersonation** (còn được gọi là *support impersonation* hoặc *login as user*) là khả năng **một actor đã được cấp quyền** dùng phiên có phạm vi hạn chế để quan sát hoặc thực hiện **một số action được cho phép** trong ngữ cảnh của target user. Điều kiện cốt lõi là hệ thống **luôn lưu cả actor thật và user đích**, và kiểm quyền ở **hai thời điểm: khi bắt đầu phiên và khi từng request được thực thi**.

Bài học thuộc module phân quyền §SECURITY_AUTHORIZATION_FUNDAMENTALS§: quyết định theo **subject – action – resource – context**, kết hợp RBAC/ABAC, cấp đối tượng và tenant, enforcement tại server, quản lý policy, audit và kiểm thử các lỗ hổng truy cập.

### Sau bài học, người học có thể

- Phân biệt admin impersonation với user login, delegation, token exchange, break-glass và session hijacking.
- Mô hình hóa **authenticated actor**, **target/effective user**, impersonation session và support scope.
- Thiết kế điều kiện start/stop: permission chuyên biệt, MFA, case/ticket, consent/approval khi cần.
- Bảo vệ token/session khỏi mất dấu actor, nhầm audience, replay và privilege escalation.
- Thực hiện **authorization kép** ở PEP/PDP cho từng action và object, trong đúng tenant.
- Chặn mặc định các thao tác nhạy cảm: cấp quyền, MFA, password, API keys, thanh toán, approval và xuất dữ liệu.
- Viết ví dụ TypeScript/SQL về policy, session state, audit và transaction/revocation.
- Kiểm thử cross-tenant, BOLA, BFLA, confused deputy, nested impersonation, stale cache và side effects.

## 1. Authentication khác với impersonation và authorization

**Authentication** xác định user nào thực sự chứng minh danh tính bằng password, MFA hoặc phương pháp khác. Trong phiên quản trị:

~~~text
authenticatedActor = admin7
selectedTarget = u18
tenant = t1
purpose = case TICKET-123
mode = IMPERSONATION
~~~

§admin7§ **không biến thành người đã đăng nhập bằng danh tính §u18§**. Mô phỏng một user không chứng minh user đó vừa xác nhận giao dịch hoặc hoàn thành MFA.

**Authorization** đặt câu hỏi:

1. §admin7§ có được tạo support session để mô phỏng §u18§ ở §t1§ không?
2. Khi đã có session, §admin7§ có được thực hiện §report.read§ trên §report:r7§ theo ngữ cảnh §u18§ không?
3. Action/field đó có bị deny bởi chính sách impersonation không?
4. Session, actor, target, resource và membership có **còn hợp lệ** tại thời điểm yêu cầu không?

Có permission §support.impersonation.start§ **không đồng nghĩa có quyền thực thi toàn bộ permission của target**.

## 2. Bốn khái niệm không được trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Actor** | Người thật đã xác thực và chịu trách nhiệm | §admin7§ |
| **Target user** | Người dùng được mô phỏng | §u18§ |
| **Effective context** | Dữ liệu/quyền target được dùng để tái hiện trải nghiệm | Feature/role của u18 trong t1 |
| **Impersonation session** | Quyền mô phỏng cụ thể được server tạo, có scope/expiry | §imp-42§ |

Trong request bình thường:

~~~text
actor = u18
effectiveUser = u18
mode = NORMAL
~~~

Trong request hỗ trợ:

~~~text
actor = admin7
effectiveUser = u18
mode = IMPERSONATION
sessionId = imp-42
tenantId = t1
ticketId = TICKET-123
~~~

**Sai:** Chỉ thay §request.userId=u18§ và không giữ §actorId=admin7§. Nếu vậy, audit sẽ nói u18 thực hiện hành động, các điều kiện SoD có thể bị lách và downstream service không biết đây là support session.

Một input cho PDP có thể dùng:

~~~text
authenticatedActor = admin7
effectiveSubject = u18
action = report.read
resource = report:r7
mode = IMPERSONATION
context = { tenantId:t1, supportSessionId:imp-42 }
~~~

## 3. Impersonation khác cơ chế ủy quyền khác

| Cơ chế | Khác biệt |
|---|---|
| **User login** | Actor và subject giống nhau, user thật xác thực |
| **Delegation** | Một người/dịch vụ được ủy quyền hành động cụ thể trong giới hạn |
| **Support impersonation** | Actor hỗ trợ quan sát hoặc thao tác giới hạn theo target |
| **Break-glass** | Truy cập khẩn cấp có policy, thời hạn và audit riêng |
| **Session hijacking/account takeover** | Dùng hoặc giả phiên không có thẩm quyền |
| **Shared support account** | Nhiều người dùng cùng một danh tính, mất truy vết |
| **View-as preview** | Mô phỏng quyền/tính năng UI, có thể không cần dữ liệu thật |
| **Service token exchange** | Dịch vụ nhận token đại diện theo semantics được thiết kế riêng |

Nếu chỉ cần biết “u18 thấy nút nào”, có thể dùng **permission simulation hoặc view-as** thay vì impersonation trên dữ liệu production. Đó thường là giải pháp ít quyền hơn.

## 4. Threat model cho admin impersonation

Các tài sản rủi ro:

- Dữ liệu và file khách hàng trong tenant.
- Role, ACL, membership, owner/relationship grants.
- Password, MFA, session/refresh tokens, API keys.
- Approval, thanh toán, giao dịch và chữ ký.
- Danh tính actor và audit provenance.

Đường tấn công:

1. User thường tự thêm header §X-Impersonate-User§.
2. Support admin hợp lệ chọn target ngoài tenant được giao.
3. Người chiếm phiên support admin bắt đầu impersonation không có MFA mới.
4. Consumer downstream chỉ đọc §sub=target§, bỏ actor.
5. Support session tự gọi chức năng §startImpersonation§ lần nữa.
6. Cache ALLOW từ target bị dùng nhầm làm quyền quản trị.
7. Target được tăng role trong thời gian support session mở.
8. Token sau STOP/REVOKE tiếp tục được sử dụng.
9. REST được bảo vệ nhưng GraphQL/worker bỏ qua chế độ impersonation.
10. Audit ghi hành động như thể do target thật thực hiện.

**Quyền bắt đầu phiên chỉ là một bước; mọi lần đọc/ghi sau đó vẫn phải kiểm authorization đúng.**

## 5. Điều kiện bắt đầu impersonation

Dùng permission riêng:

~~~text
support.impersonation.start
support.impersonation.stop
support.impersonation.viewAudit
~~~

Có thể chia phạm vi:

~~~text
support.impersonation.startReadOnly
support.impersonation.startLimitedWrite
support.impersonation.approveSensitiveAccess
~~~

Một policy start điển hình:

~~~text
actor.authenticated = true
AND actor.active = true
AND actor.hasPermission("support.impersonation.startReadOnly", tenant)
AND actor.supportTenantAssignment = tenant
AND actor.recentMFA = true
AND target.exists AND target.active
AND target.tenantId = tenant
AND target.privilegeLevel được policy cho phép
AND ticket/purpose hợp lệ
AND consent/approval hợp lệ khi policy yêu cầu
AND requestedScope <= actorAllowedSupportScope
AND sessionTTL <= maxPolicyTTL
AND noExplicitDeny
~~~

Không nên chỉ kiểm §isAdmin=true§ hoặc §role=support§. **Không mặc định global admin hoặc service account là target được phép mô phỏng**; loại tài khoản có đặc quyền cao cần policy riêng và thường bị chặn.

Nếu actor bị đình chỉ hoặc mất tenant assignment, các phiên đang mở phải mất hiệu lực theo cơ chế thu hồi đã quy định.

## 6. Tenant isolation và đối tượng đích

Ví dụ:

~~~text
admin7: support assignment tenant=t1
u18: member tenant=t1
u30: member tenant=t2
doc42: belongsTo tenant=t1
doc44: belongsTo tenant=t2
~~~

| Yêu cầu | Kết quả mong đợi |
|---|---|
| admin7 mô phỏng u18 ở t1, đủ điều kiện | Có thể PERMIT |
| admin7 mô phỏng u30 ở t2 | DENY nếu chưa có assignment t2 |
| admin7 mô phỏng u18 để đọc doc42 mà u18 có quyền | Có thể PERMIT khi đúng scope |
| admin7 dùng session t1 để đọc doc44 thuộc t2 | DENY |
| admin7 sửa §tenantId=t2§ trong URL | DENY do session tenant không khớp |
| admin7 sửa §targetUserId§ sau khi session đã tạo | DENY vì target session là bất biến |

Phải tải tenant thật của target và resource từ nguồn tin cậy. ID trên URL chỉ là **object được yêu cầu**, không phải bằng chứng quyền truy cập.

Với user có membership nhiều tenant, session vẫn phải **ràng buộc tenant cụ thể**. Không cho client chuyển active tenant của impersonation session bằng một query parameter.

## 7. Effective permissions: lấy giao, không lấy hợp

Một mô hình mặc định an toàn:

~~~text
MayActUnderImpersonation =
  ActorAuthorizedForTargetAndTenant
  AND ImpersonationSessionActive
  AND ActionInSessionScope
  AND ActionAllowedBySupportPolicy
  AND TargetAuthorizedForResourceAndAction
  AND HardConstraintsSatisfied
~~~

Trong đó quyền hữu hiệu **không phải**:

~~~text
effectivePermissions =
  actorAdminPermissions UNION targetPermissions
~~~

Ví dụ:

~~~text
Target u18: report.read = true, invoice.approve = false
Support admin7: report.read = true, invoice.approve = false

=> report.read có thể được xem xét.
=> invoice.approve bị DENY.
~~~

Khi support cần metadata chẩn đoán mà target thường không được xem, đó nên là action **§support.readDiagnosticMetadata§ độc lập**, với policy, audit và field filtering riêng. Không giả rằng target đã thực hiện action vượt chính quyền của họ.

Một số sản phẩm có workflow sửa lỗi thay khách hàng; hãy dùng action §support.performApprovedOperation§ với approval/consent và scope rõ, không mở mặc định mọi quyền ghi của target.

## 8. Read-only mặc định và những action nên bị chặn

| Action/nhóm dữ liệu | Tại sao rủi ro? |
|---|---|
| Đổi password/email đăng nhập/MFA/recovery | Dẫn tới account takeover |
| Tạo/xem/revoke API keys, refresh token | Tạo đặc quyền dài hạn |
| Đổi role, membership, owner, ACL | Nâng quyền |
| Mời tenant admin, đổi support access policy | Thay kiểm soát chính |
| Thanh toán, billing, bank details | Tác động tài chính |
| Approve/reject nhạy cảm, ký/đồng ý hợp đồng | Giả ý chí người dùng, vi phạm SoD |
| Export bulk, tải secret hoặc PII | Lộ dữ liệu quy mô lớn |
| Xóa không thể khôi phục, purge audit | Mất dữ liệu/chứng cứ |
| Gửi tin nhắn/email dưới tên target | Mạo danh |
| Start nested impersonation | Có thể mất dấu actor |

**Read-only không đồng nghĩa an toàn tuyệt đối**: đọc thông tin cá nhân, secret hay hồ sơ restricted vẫn là hành động nhạy cảm. Cần output/field-level filtering, tenant checks và ghi audit theo scope, không chỉ chặn POST/PUT/DELETE.

Không suy action chỉ từ HTTP method. Một §POST /search§ có thể là truy vấn; một API §GET§ thiết kế sai có thể chứa side effect. Policy phải kiểm **ngữ nghĩa hành động**.

## 9. Quy trình khởi tạo support session

~~~text
1. admin7 đăng nhập support console và hoàn thành MFA.
2. admin7 nhận case TICKET-123 liên quan tenant t1.
3. admin7 chọn u18 và mục đích "tái hiện lỗi báo cáo".
4. Server resolve target, tenant, support assignment.
5. PIP xác minh consent/approval theo chính sách.
6. PDP quyết định support.impersonation.startReadOnly.
7. Nếu PERMIT, server cấp session imp-42 có actor, target,
   tenant, purpose, allowlisted actions, expiry, version.
8. UI hiển thị banner "Đang xem với ngữ cảnh u18".
9. Mọi request tới backend được xác minh quyền kép.
10. Session dừng khi stop, expiry, revoke hoặc policy thay đổi.
~~~

**Support không cần biết password, TOTP, backup codes hay cookie gốc của target.** Dùng phiên hỗ trợ riêng thay vì đăng nhập thật bằng credential người dùng.

### Customer consent và approval

Yêu cầu khác nhau theo hợp đồng và loại dữ liệu. Một hệ thống có thể cần khách hàng bật support access, user/tenant admin xác nhận cho từng ticket hoặc reviewer nội bộ duyệt truy cập nhạy cảm. Có thể có workflow khẩn cấp riêng nếu cần.

**Không tin client gửi §consent=true§**. Consent/approval phải được lấy từ nguồn có thẩm quyền và ràng buộc đúng tenant, actor, target, purpose và thời gian hiệu lực.

## 10. Lifecycle, revoke và hạn dùng

~~~mermaid
flowchart TD
  A[Actor yêu cầu start] --> B[PDP kiểm quyền MFA consent scope]
  B --> C{PERMIT?}
  C -- Không --> D[DENY + audit]
  C -- Có --> E[Session ACTIVE ngắn hạn]
  E --> F[Request qua PEP]
  F --> G[PDP kiểm actor target action resource]
  G -- DENY --> H[Chặn không side effect]
  G -- PERMIT --> I[Thực thi trong scope]
  I --> J[Audit decision outcome]
  E --> K[STOPPED]
  E --> L[REVOKED]
  E --> M[EXPIRED]
  E --> N[SUSPENDED]
~~~

| State | Ý nghĩa | Chấp nhận request? |
|---|---|---|
| REQUESTED | Chờ approval nếu có | Không |
| ACTIVE | Phiên được cấp, trong TTL | Chỉ khi mọi điều kiện hiện tại đạt |
| STOPPED | Actor chủ động kết thúc | Không |
| REVOKED | Bị security/customer thu hồi | Không |
| EXPIRED | Quá hạn | Không |
| SUSPENDED | Cần xem xét lại do role/policy thay đổi | Không |

Không phụ thuộc cleanup job để chặn expiry; **§now >= expiresAt§ phải DENY** dù state DB chưa đổi.

## 11. Session token giữ cả actor và target

Một **JWT payload minh họa**, không phải token đã ký:

~~~json
{
  "iss": "https://auth.example.invalid",
  "aud": "support-impersonation-api",
  "sub": "user:u18",
  "act": {"sub": "user:admin7"},
  "jti": "imp-42",
  "tenant_id": "t1",
  "mode": "impersonation",
  "scope": ["report.read", "profile.readLimited"],
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

Hệ thống cũng có thể dùng **opaque session ID phía server** thay JWT, thường dễ revoke/kiểm trạng thái hơn. Nếu dùng JWT:

- Verify signature/algorithm, issuer, audience, issued/expiry và token type.
- §sub§ là effective user **chỉ khi consumer hiểu cấu trúc actor**; không nên tự áp giả định cho mọi service.
- §act§/actor phải được giữ qua gateway và downstream.
- §jti§ ràng buộc với server session/denylist hoặc version để hỗ trợ revoke.
- Scope/tenant/mode do server cấp; không chấp nhận JSON này từ client như bằng chứng.
- TTL ngắn; **không cấp refresh token của target**.
- Audience tách biệt: ordinary user APIs chỉ được nhận impersonation token nếu có policy xử lý actor-aware.
- Không để service chỉ đọc §sub=u18§ rồi coi u18 thật vừa xác thực/MFA.

**Audience confusion** là một nguy cơ chính: token chỉ dành cho support API không nên được sử dụng ở API thay mật khẩu, thanh toán hoặc ký hợp đồng.

## 12. Bảo vệ trình duyệt và lưu trữ phiên

- Dùng HTTPS; cookie §Secure§, §HttpOnly§ và §SameSite§ phù hợp.
- CSRF protection cho các hành động thay đổi trạng thái; §SameSite§ một mình chưa đủ với mọi mô hình.
- Không đặt bearer token vào URL, analytics, referer hoặc log.
- Tránh §localStorage§ chứa long-lived impersonation credentials.
- Không copy cookie/session thật của target.
- Session impersonation tách khỏi session admin và không mở rộng refresh grants.
- Khi stop, revoke ngay và quay về actor identity.
- UI banner nổi bật ở **mọi trang** khi đang impersonate, đồng thời hiển thị target/tenant và nút kết thúc.
- Ngăn mở tab song song làm một tab admin gửi request trong context target ngoài ý định.
- Chống XSS, session fixation, clickjacking và open redirects tại start/stop flow.

**Banner là yếu tố an toàn thao tác, không phải enforcement.** API vẫn phải kiểm quyền nếu người gọi tắt banner, sửa JavaScript hoặc gọi HTTP trực tiếp.

## 13. Session binding, replay và nested impersonation

Một record phiên phía server nên có:

~~~text
id: imp-42
actorId: admin7
targetId: u18
tenantId: t1
ticketId: TICKET-123
mode: READ_ONLY
allowedActions: ["report.read", "profile.readLimited"]
createdAt: server time
expiresAt: server time + short TTL
state: ACTIVE
policyVersion: impersonation-v4
actorAuthSessionId: admin-session-77
~~~

Khi request sử dụng §imp-42§, server phải check actor, target, tenant và state **từ record**, không từ body. Phiên không được tự đổi sang target khác, tự tăng allowedActions hoặc tự kéo dài TTL.

### Các kiểm tra chống replay

- Token có chữ ký/hợp lệ hoặc session ID khó đoán đủ entropy, không rò qua log/URL.
- Hết hạn và revoke được kiểm ở backend.
- Actor’s admin session vẫn hợp lệ theo policy.
- Không chấp nhận token ở audience khác.
- Session có giới hạn theo tenant và action; có thể rate limit và timeout không hoạt động.
- Khi support permission hoặc consent bị thu hồi, session bị vô hiệu hóa theo mức nhất quán yêu cầu.
- Không cung cấp long-lived refresh token của target.

Binding theo IP hoặc thiết bị có thể hỗ trợ phát hiện bất thường nhưng **không đủ làm lớp bảo mật duy nhất**, vì mạng di động/NAT làm IP thay đổi và attacker có thể ở cùng mạng.

### Không cho impersonation lồng nhau

~~~text
admin7 -> impersonate u18
u18 context -> startImpersonation u30
u30 context -> invite tenant-admin
~~~

Nếu API start chỉ nhìn effective user §u18§ mà quên mode/actor, có thể tạo chuỗi đổi danh tính không kiểm soát.

**Mặc định chặn:** §startImpersonation§ khi request đang ở mode IMPERSONATION. Một mô hình ủy quyền nhiều tầng thật sự đòi policy và provenance riêng, không được phát sinh ngẫu nhiên do dùng lại user token.

## 14. PEP/PDP/PIP/PAP cho request được mô phỏng

~~~mermaid
flowchart TD
  A[Support request có impersonation session] --> B[PEP xác thực credential/session]
  B --> C[PIP tải actor target tenant và state]
  D[PAP cung cấp policy support và deny list] --> E[PDP kiểm action/resource]
  C --> E
  E --> F{PERMIT cuối cùng?}
  F -- Không --> G[Chặn và audit DENY]
  F -- Có --> H[PEP kiểm obligations/filter output]
  H --> I[Repository query có tenant/object guard]
  I --> J[Audit actor + target + outcome]
~~~

Vai trò:

| Thành phần | Nhiệm vụ |
|---|---|
| **PEP** | Chặn tại gateway/controller/service, bắt buộc nhận diện mode và không mất actor |
| **PDP** | Quyết định có thể truy cập resource bằng support session cụ thể không |
| **PIP** | Cung cấp actor role/assignment, target membership, resource tenant, session state, consent |
| **PAP** | Quản lý permission, support action allowlist, deny rules, approval, TTL, policy version |
| **Repository** | Thực thi query ràng buộc tenant/object, áp output filtering |
| **Audit** | Ghi actor, target, tenant, action, resource, reason, quyết định và outcome |

Một session start §PERMIT§ **không được cache thành quyền thực thi mọi request**. PEP phải kiểm actor/session/resource/action mỗi khi request thực sự diễn ra.

## 15. TypeScript: dữ liệu chính sách impersonation

Ví dụ sau mô hình hóa support session **read-only**; không cấp quyền thay password, role hoặc billing.

~~~ts
type SupportAction =
  | "report.read"
  | "profile.readLimited"
  | "document.read"
  | "document.update"
  | "role.change"
  | "password.reset"
  | "billing.update";

type Actor = {
  id: string;
  active: boolean;
  suspended: boolean;
  supportPermission: boolean;
  supportTenantIds: readonly string[];
};

type Target = {
  id: string;
  active: boolean;
  tenantId: string;
  accountType: "human" | "service";
  privilegeLevel: "normal" | "tenant-admin" | "global-admin";
};

type ImpersonationState =
  | "ACTIVE" | "STOPPED" | "REVOKED"
  | "EXPIRED" | "SUSPENDED";

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetId: string;
  tenantId: string;
  state: ImpersonationState;
  mode: "READ_ONLY" | "LIMITED_WRITE";
  allowedActions: readonly SupportAction[];
  ticketId: string;
  createdAtMs: number;
  expiresAtMs: number;
  policyVersion: string;
  actorSessionId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  type: "report" | "profile" | "document";
  ownerId: string;
  sensitivity: "normal" | "restricted";
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "impersonation-v4";
const MAX_TTL_MS = 15 * 60_000;

const READ_ACTIONS = new Set<SupportAction>([
  "report.read",
  "profile.readLimited",
  "document.read"
]);

function deny(reasonCode: string): Decision {
  return {
    effect: "DENY", reasonCode,
    policyVersion: POLICY_VERSION
  };
}
function permit(reasonCode: string): Decision {
  return {
    effect: "PERMIT", reasonCode,
    policyVersion: POLICY_VERSION
  };
}
~~~

Giá trị §supportPermission§ và §supportTenantIds§ phải đến từ hệ thống quản trị có thẩm quyền, không phải user-supplied claims chưa verify. §READ_ACTIONS§ là action registry ví dụ; production có thể dùng PAP versioned policy.

## 16. TypeScript: quyết định bắt đầu impersonation

~~~ts
type StartContext = {
  nowMs: number;
  actorMfaAtMs: number | null;
  currentMode: "NORMAL" | "IMPERSONATION";
  targetSupportAccessAllowed: boolean;
  ticketValidated: boolean;
  requestedTenantId: string;
  requestedTtlMs: number;
};

const MFA_MAX_AGE_MS = 5 * 60_000;

function freshMfa(
  verifiedAtMs: number | null, nowMs: number
): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MFA_MAX_AGE_MS;
}

function decideStartImpersonation(
  actor: Actor,
  target: Target,
  ctx: StartContext
): Decision {
  if (ctx.currentMode !== "NORMAL") {
    return deny("NESTED_IMPERSONATION_DENIED");
  }
  if (!actor.active || actor.suspended ||
      !actor.supportPermission) {
    return deny("SUPPORT_PERMISSION_REQUIRED");
  }
  if (!target.active ||
      target.accountType !== "human" ||
      target.privilegeLevel !== "normal") {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (
    target.tenantId !== ctx.requestedTenantId ||
    !actor.supportTenantIds.includes(ctx.requestedTenantId)
  ) {
    return deny("TENANT_SCOPE_MISMATCH");
  }
  if (!ctx.targetSupportAccessAllowed ||
      !ctx.ticketValidated) {
    return deny("SUPPORT_CASE_NOT_AUTHORIZED");
  }
  if (!Number.isFinite(ctx.requestedTtlMs) ||
      ctx.requestedTtlMs <= 0 ||
      ctx.requestedTtlMs > MAX_TTL_MS) {
    return deny("TTL_OUT_OF_POLICY");
  }
  if (!freshMfa(ctx.actorMfaAtMs, ctx.nowMs)) {
    return {
      effect: "STEP_UP_REQUIRED",
      reasonCode: "RECENT_MFA_REQUIRED",
      policyVersion: POLICY_VERSION
    };
  }
  return permit("SUPPORT_START_ALLOWED");
}
~~~

**Điểm chính:** Người tạo session không thể chọn target service/global admin trong policy mẫu; actor cần support permission **và** tenant assignment; session không được nested; có ticket/consent/approval theo context; MFA mới và TTL giới hạn.

**Giới hạn:** Ví dụ đơn giản chỉ cho target có một tenant, trong khi production có thể có nhiều tenant memberships, account classifications và customer-level support grants. Khi đó PIP/ABAC phải resolve dữ kiện đúng scope; không được nới lỏng kiểm target vì mô hình mẫu đơn giản.

## 17. TypeScript: authorization kép trên từng request

Để triển khai, ta cần hai quyết định độc lập:

1. **Actor/session policy:** Support admin có quyền tiếp tục session, action có trong scope và không bị deny theo impersonation mode.
2. **Target/object policy:** Target được phép thực hiện action đó trên **resource thực** theo membership, owner, role và context.

~~~ts
type RequestContext = {
  nowMs: number;
  authenticatedActorSessionId: string;
  authenticatedActorId: string;
  requestedTenantId: string;
  isTargetAuthorized: boolean;
  isAllowedBySupportDataPolicy: boolean;
};

function decideImpersonatedRead(
  actor: Actor,
  target: Target,
  session: ImpersonationSession,
  resource: Resource,
  action: SupportAction,
  ctx: RequestContext
): Decision {
  if (!actor.active || actor.suspended ||
      !actor.supportPermission) {
    return deny("ACTOR_NOT_AUTHORIZED");
  }
  if (session.state !== "ACTIVE" ||
      session.policyVersion !== POLICY_VERSION ||
      !Number.isFinite(ctx.nowMs) ||
      ctx.nowMs >= session.expiresAtMs) {
    return deny("SESSION_NOT_ACTIVE");
  }
  if (
    session.actorId !== actor.id ||
    ctx.authenticatedActorId !== actor.id ||
    session.actorSessionId !==
      ctx.authenticatedActorSessionId ||
    session.targetId !== target.id
  ) return deny("SESSION_PRINCIPAL_MISMATCH");

  if (!target.active ||
      target.accountType !== "human" ||
      target.privilegeLevel !== "normal") {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (
    session.tenantId !== ctx.requestedTenantId ||
    target.tenantId !== session.tenantId ||
    resource.tenantId !== session.tenantId ||
    !actor.supportTenantIds.includes(session.tenantId)
  ) return deny("TENANT_SCOPE_MISMATCH");

  // Trong mẫu này mọi phiên chỉ được READ_ONLY.
  if (session.mode !== "READ_ONLY" ||
      !READ_ACTIONS.has(action) ||
      !session.allowedActions.includes(action)) {
    return deny("IMPERSONATION_ACTION_DENIED");
  }
  if (!ctx.isTargetAuthorized) {
    return deny("TARGET_NOT_AUTHORIZED_ON_RESOURCE");
  }
  if (!ctx.isAllowedBySupportDataPolicy ||
      resource.sensitivity === "restricted") {
    return deny("DATA_CLASSIFICATION_DENIED");
  }

  return permit("IMPERSONATED_READ_ALLOWED");
}
~~~

**Quan trọng:** Hai Boolean §isTargetAuthorized§ và §isAllowedBySupportDataPolicy§ là **kết quả từ PDP/PIP có thẩm quyền**, không phải body/header do client cung cấp. Service thực phải tính chúng bằng permission/object/field checks và nguồn resource hiện hành.

Ở action nhạy cảm, §mode=IMPERSONATION§ phải là một điều kiện **DENY riêng**, dù target có permission mạnh. Không tái dùng quyết định khi resource hoặc tenant thay đổi.

### Phân biệt profile và secret

Nếu target được đọc profile, support session vẫn chỉ được nhận §profile.readLimited§ và response projection an toàn. Không để một field như §passwordHash§, §apiKey§ hoặc §recoveryCodes§ bị trả chỉ vì ORM chứa nó.

## 18. Start endpoint và stop endpoint

Một luồng pseudocode:

~~~ts
async function startSupportImpersonation(request: Request) {
  const actor = request.authenticatedActor;
  if (!actor) return http(401);

  const targetId = parseUserId(request.body.targetUserId);
  const tenantId = parseTenantId(request.body.tenantId);
  const ticketId = parseTicketId(request.body.ticketId);
  if (!targetId || !tenantId || !ticketId) return http(400);

  const [trustedActor, target, caseAccess] =
    await loadSupportStartContext({
      actorId: actor.id,
      targetId,
      tenantId,
      ticketId
    });

  if (!target || !trustedActor) return http(404);

  const decision = decideStartImpersonation(
    trustedActor, target, {
      nowMs: serverClock.now(),
      actorMfaAtMs: request.authenticatedMfaAtMs,
      currentMode: request.securityMode,
      targetSupportAccessAllowed:
        caseAccess.supportConsentApproved,
      ticketValidated: caseAccess.validTicket,
      requestedTenantId: tenantId,
      requestedTtlMs: MAX_TTL_MS
    }
  );
  await auditStartDecision(actor.id, targetId, decision);

  if (decision.effect === "STEP_UP_REQUIRED") {
    return issueActorMfaChallenge();
  }
  if (decision.effect !== "PERMIT") return http(403);

  // Server chỉ ghi session nếu policy vẫn có hiệu lực.
  const result = await supportSessions.createWithGuard({
    actorId: actor.id,
    actorAuthSessionId: request.authSessionId,
    targetId,
    tenantId,
    ticketId,
    mode: "READ_ONLY",
    allowedActions: [...READ_ACTIONS],
    ttlMs: MAX_TTL_MS
  });

  return result.created
    ? http(201, { sessionId: result.opaqueSessionId })
    : http(409);
}
~~~

Ví dụ là pseudocode; §Request§, §http§, §loadSupportStartContext§ và repository là các interface minh họa. Response token/id thực phải được bảo vệ như credential, không gửi về analytics hoặc log.

Stop:

~~~ts
async function stopSupportImpersonation(request: Request) {
  const actor = request.authenticatedActor;
  const sessionId = request.supportSessionId;
  if (!actor || !sessionId) return http(401);

  const stopped = await supportSessions.stopOwnedSession({
    sessionId,
    actorId: actor.id,
    actorAuthSessionId: request.authSessionId
  });
  return stopped ? http(204) : http(404);
}
~~~

**Không cho user thường hoặc admin khác stop session tùy ý**; security team có thể có §support.impersonation.revokeAny§ qua action riêng và audit. Không dùng §sessionId§ dễ đoán làm bằng chứng một mình.

## 19. SQL: lưu session impersonation an toàn

Một schema PostgreSQL minh họa:

~~~sql
CREATE TABLE support_impersonation_sessions (
  id                  uuid PRIMARY KEY,
  actor_user_id       uuid NOT NULL,
  target_user_id      uuid NOT NULL,
  tenant_id           uuid NOT NULL,
  actor_auth_sid      uuid NOT NULL,
  ticket_id           text NOT NULL,
  mode                text NOT NULL
    CHECK (mode IN ('READ_ONLY', 'LIMITED_WRITE')),
  state               text NOT NULL
    CHECK (state IN (
      'ACTIVE', 'STOPPED', 'REVOKED', 'EXPIRED', 'SUSPENDED'
    )),
  created_at          timestamptz NOT NULL DEFAULT now(),
  expires_at          timestamptz NOT NULL,
  revoked_at          timestamptz NULL,
  policy_version      text NOT NULL,
  allowed_actions     text[] NOT NULL,
  CHECK (actor_user_id <> target_user_id),
  CHECK (created_at < expires_at)
);

CREATE INDEX ix_support_sessions_actor
  ON support_impersonation_sessions (
    tenant_id, actor_user_id, state, expires_at
  );
~~~

Schema này là **minh họa**, chưa có tất cả FK tenant-scoped, consent/reviewer provenance, immutable audit log, hash token/session secrets hay các yêu cầu DB privileges. §allowed_actions§ phải đến từ server policy; không thể cho user tự đặt arbitrary string array.

Dùng opaque token có entropy mạnh, có thể lưu hash verifier phía server thay vì lưu raw bearer token. **Không lưu mật khẩu hoặc session token thật của target**.

### Session phải được gắn với actor

Một phiên của §admin7§ không được chuyển nhượng đơn giản bằng việc người khác lấy §imp-42§. Khi kiểm token/session, server phải xác nhận **actor authenticated session** phù hợp và state/tenant còn hợp lệ.

## 20. SQL: chỉ đọc session active và actor còn quyền

Ví dụ một phần điều kiện guarded read:

~~~sql
-- $1 supportSessionId
-- $2 authenticatedActorId
-- $3 authenticatedActorSessionId
-- $4 tenantId đã resolve từ resource request
SELECT s.id, s.actor_user_id, s.target_user_id,
       s.tenant_id, s.allowed_actions,
       s.mode, s.policy_version
FROM support_impersonation_sessions AS s
JOIN users AS actor
  ON actor.id = s.actor_user_id
JOIN users AS target
  ON target.id = s.target_user_id
JOIN support_tenant_assignments AS ta
  ON ta.actor_user_id = s.actor_user_id
 AND ta.tenant_id = s.tenant_id
 AND ta.active = TRUE
WHERE s.id = $1
  AND s.actor_user_id = $2
  AND s.actor_auth_sid = $3
  AND s.tenant_id = $4
  AND s.state = 'ACTIVE'
  AND s.expires_at > CURRENT_TIMESTAMP
  AND s.policy_version = 'impersonation-v4'
  AND actor.suspended = FALSE
  AND target.suspended = FALSE
  AND target.account_type = 'human';
~~~

**Không phải query hoàn chỉnh cho PERMIT**: cần kiểm quyền actor, target membership, consent/support case, action allowlist, resource ownership và dữ liệu nhạy cảm bằng PDP trước khi truy vấn/ghi tài nguyên thực.

Query có tenant guard nhưng **không tự giải quyết mọi race** nếu support assignment/target state thay đổi trong transaction khác. Với action write, isolation/recheck gần commit càng quan trọng.

### Stop/revoke có điều kiện

~~~sql
-- $1 sessionId, $2 actorId, $3 actorAuthSid
UPDATE support_impersonation_sessions
SET state = 'STOPPED',
    revoked_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND actor_user_id = $2
  AND actor_auth_sid = $3
  AND state = 'ACTIVE'
RETURNING id, state;
~~~

Khi session đã STOPPED/REVOKED/EXPIRED, mọi request sau phải DENY theo state/time, **không cần chờ cleanup job**.

## 21. Object-level và field-level enforcement khi impersonate

Một support agent mô phỏng u18 và gọi:

~~~http
GET /tenants/t1/documents/doc42
~~~

PDP cần xác minh:

- Actor §admin7§ đủ quyền support ở t1.
- Session §imp-42§ ACTIVE và action §document.read§ có trong scope.
- Target §u18§ có quyền đọc **doc42 cụ thể** (owner/group/ACL).
- §doc42§ thật sự thuộc t1; không chỉ URL ghi t1.
- Classification cho phép support đọc.
- Các field output bị giới hạn theo quyền read của target và policy support.
- Không trả secret/internal notes chỉ vì entity có field đó.

Nếu u18 không có quyền với §doc43§, support admin cũng không được lấy doc43 qua đường impersonation mặc định, dù admin support có quyền quản trị tài khoản.

### BOLA trong impersonation

Thử:

~~~text
GET /tenants/t1/documents/doc42 -> PERMIT
GET /tenants/t1/documents/doc43 -> phải kiểm lại, có thể DENY
GET /tenants/t2/documents/doc44 -> DENY
~~~

Đừng cache §isImpersonatedUserAuthorized=true§ chỉ theo userId và áp cho mọi resource.

### Field-level filtering

Một API profile có thể trả:

~~~json
{
  "displayName": "Nguyen An",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

nhưng không được tự trả §passwordHash§, §secretResetToken§, §privateNotes§ hoặc §apiKeys§. Đọc và ghi field có permission khác nhau; support session read-only không được sửa field nào chỉ vì frontend có biểu mẫu.

## 22. SoD, MFA và hành động có ý chí của người dùng

Impersonation có thể làm sai **Separation of Duties** nếu hệ thống giả rằng target đang tự phê duyệt:

~~~text
Invoice inv42.createdBy = admin7
Target u18 là reviewer.
admin7 impersonates u18 -> invoice.approve(inv42).
~~~

Nếu policy chỉ nhìn effective user §u18§, nó có thể kết luận người duyệt khác maker trong khi **người thao tác thật vẫn là admin7**.

Các quy tắc SoD và accountability cần xét **actor thật**, target và mục đích. Với action approve, ký, chuyển tiền, xóa, thay quyền, **cách dễ an toàn nhất là DENY hoàn toàn trong impersonation mode**; nếu có workflow hỗ trợ riêng phải yêu cầu approval/attestation độc lập, không giả u18 vừa bày tỏ ý chí.

MFA của admin7 **không được xem là MFA do u18 thực hiện**. Tương tự, session support không thay sự đồng ý của target đối với hành động đòi consent hoặc legal attestation.

## 23. Time-of-check to time-of-use và thu hồi quyền

Một race:

~~~text
T0: admin7 đủ quyền support t1, start imp-42.
T1: Security team thu hồi support assignment của admin7.
T2: admin7 vẫn dùng token cũ gọi GET hoặc PATCH.
~~~

Nếu PEP chỉ kiểm token §exp§ mà không cập nhật support assignment/session state, quyền có thể sống tiếp ngoài chính sách.

Cần:

- Kiểm state session trên server hoặc token version/denylist với SLA thu hồi rõ.
- Recheck actor permission/tenant assignment và target state theo policy.
- Không dùng PERMIT cache quá hạn, nhất là khi support access đã bị revoke.
- Gắn policy version và xử lý version drift.
- Với write command: transaction/conditional update kiểm resource hiện hành ở thời điểm ghi.
- Với long-running jobs: revalidate tại execution, không tin snapshot lúc enqueue.

**TTL ngắn giảm rủi ro nhưng không tự bảo đảm thu hồi tức thời.** Nếu cần revoke ngay, phải có đường kiểm session state/consistency đáp ứng yêu cầu.

## 24. Consent, thông báo người dùng và quyền riêng tư

Impersonation có thể đụng tới dữ liệu mà người dùng và tổ chức kỳ vọng chỉ họ thấy. Vì vậy chính sách truy cập cần xem xét **minh bạch, mục đích truy cập, tối thiểu dữ liệu và thời hạn**.

Các thực hành có thể áp dụng:

1. Tenant owner có thể bật/tắt khả năng support impersonation.
2. Có customer approval hoặc user consent cho session cụ thể khi hợp đồng/chính sách yêu cầu.
3. Hiển thị mục đích, ticket, support agent, thời hạn và phạm vi.
4. Gửi thông báo trước hoặc sau truy cập tùy tính nhạy cảm và quy định áp dụng.
5. Giới hạn dữ liệu theo need-to-know; ẩn/redact field nhạy cảm.
6. Không mặc định xem mọi dữ liệu production chỉ để debug UI.
7. Có đường revoke support access của tenant/user nếu sản phẩm hỗ trợ.
8. Định nghĩa retention và quyền truy cập audit.
9. Không chụp screenshot chứa dữ liệu bí mật rồi tải lên hệ thống support không có bảo vệ tương ứng.
10. Tách support diagnostic traces khỏi nội dung cá nhân càng nhiều càng tốt.

**Consent không phải một giá trị Boolean do support admin chọn.** Nếu cần approval, phải lấy trạng thái từ hệ thống đáng tin cậy, có danh tính người duyệt, scope, thời điểm, phiên bản và khả năng thu hồi.

Một số trường hợp truy cập hợp pháp có thể không đòi consent riêng, nhưng vẫn phải tuân hợp đồng và chính sách tổ chức. Kết luận về luật cần dựa trên bối cảnh cụ thể, không suy từ tên chức năng.

## 25. Audit giữ nguyên danh tính người thao tác thật

Khi impersonation hoạt động, audit phải trả lời **ai thật sự làm gì dưới ngữ cảnh của ai**, chứ không chỉ ghi `userId=u18`.

Ví dụ event bắt đầu:

~~~json
{
  "eventType": "security.impersonation.started",
  "requestId": "req-start-8",
  "actorId": "admin7",
  "targetUserId": "u18",
  "tenantId": "t1",
  "sessionId": "imp-42",
  "ticketId": "TICKET-123",
  "purposeCode": "REPRODUCE_REPORT_ISSUE",
  "policyVersion": "impersonation-v4",
  "mode": "READ_ONLY",
  "decision": "PERMIT",
  "enforcementResult": "SESSION_CREATED"
}
~~~

Ví dụ một request được mô phỏng:

~~~json
{
  "eventType": "security.impersonated_request",
  "requestId": "req-report-92",
  "actorId": "admin7",
  "effectiveUserId": "u18",
  "impersonationSessionId": "imp-42",
  "tenantId": "t1",
  "action": "report.read",
  "resourceType": "report",
  "resourceId": "r7",
  "decision": "PERMIT",
  "decisionPath": "IMPERSONATION",
  "enforcementResult": "APPLIED",
  "policyVersion": "impersonation-v4"
}
~~~

Phân biệt rõ:

- **Start decision:** Admin có được bắt đầu support session không?
- **Request decision:** Admin/target có được thực hiện action này trên resource này không?
- **Enforcement outcome:** Repository hoặc service thực có trả dữ liệu/thay đổi gì không?
- **Stop/revoke:** Session được kết thúc theo yêu cầu nào và lúc nào?
- **Denied attempts:** Có thử role change, MFA reset, cross-tenant, restricted document hoặc nested impersonation không?

Một `PERMIT` không chứng minh DB read/write thành công; một HTTP 403 không chứng minh dữ liệu không bị tiết lộ nếu side effect xảy ra trước authorization. Audit cần liên kết với trạng thái thực thi và request correlation ID.

### Đừng log bí mật

Không ghi raw cookie/token, password, one-time codes, API keys hoặc nội dung sensitive response. Có thể ghi metadata về field/output class và kết quả filtering mà không lưu giá trị bí mật.

Audit log về quan hệ support–customer cũng là dữ liệu nhạy cảm: quyền xem theo tenant/support responsibility và retention, cùng bảo vệ tính toàn vẹn, phải được thực hiện.

## 26. Theo dõi bất thường và phản ứng sự cố

Các tín hiệu hữu ích:

| Tín hiệu | Rủi ro cần điều tra |
|---|---|
| Một admin impersonate nhiều user/tenant liên tiếp | Dò dữ liệu hoặc hỗ trợ vượt phạm vi |
| Session không có ticket/consent hợp lệ | Quy trình bị bỏ qua |
| Nhiều lần thử target là admin/service user | Leo thang đặc quyền |
| Session hoạt động sát hạn hoặc bị gia hạn liên tục | Duy trì quyền truy cập trái mục đích |
| Nhiều request bị DENY do role/password/billing | Lạm dụng phiên hỗ trợ |
| Support staff dùng bulk export nhiều | Rò dữ liệu quy mô lớn |
| Quyền actor bị thu hồi nhưng phiên còn truy cập | Revocation không hiệu quả |
| Audit thiếu actorId nhưng có effectiveUserId | Mất accountability |
| Session bị dùng từ vị trí/thiết bị lạ | Credential theft hoặc chia sẻ phiên |
| GraphQL/worker xuất hiện request thiếu context | Đường enforcement không đồng nhất |
| Người dùng báo hoạt động họ không thực hiện | Audit mạo danh hoặc nhầm actor/target |

Khi điều tra:

1. Revoke session và các credential liên quan.
2. Tạm ngưng support permission nếu cần.
3. Giữ log/trace có tính toàn vẹn theo quy trình ứng phó.
4. Đối chiếu actor login, start grant, mọi request và customer consent.
5. Xác định tài nguyên/field đã được đọc hoặc thay đổi thật.
6. Thông báo các bên liên quan theo quy trình và quy định áp dụng.
7. Fix đường bypass, thử lại các negative tests và review policy.

Không nên mặc định chặn theo IP là giải pháp duy nhất hoặc trả lời “không có vấn đề” vì chỉ thấy role admin hợp lệ trong log.

## 27. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin `X-Impersonate-User` từ client | Giả target tùy ý | Chỉ chấp nhận support session do server cấp |
| Ghi đè `request.user` rồi quên actor | Audit sai và SoD bypass | Actor + effective user tách biệt |
| Chỉ check role admin khi start | Impersonate mọi tenant/user | Action/tenant/target/purpose policy |
| Dùng union quyền admin + target | Leo thang đặc quyền | Intersection/support policy rõ |
| Token impersonation dùng như token thường | Downstream coi target là người thật | Audience/mode/actor-aware validation |
| Tạo refresh token của target | Truy cập dài hạn khó revoke | Short-lived dedicated session |
| Chỉ hiện banner, không chặn API | UI illusion | PEP enforcement server-side |
| Cho read-only nhưng trả toàn entity | Excessive data exposure | Response projection/field permissions |
| Cấm PUT/POST nhưng không check action | GET vẫn gây side effect hoặc data leak | Business-action policy |
| Không chặn nested impersonation | Mất provenance hoặc tự nâng quyền | Deny nested by default |
| Bỏ check tenant của resource | Cross-tenant BOLA | Resource tenant guard |
| Session không bind actorAuthSession | Bearer có thể bị dùng sai actor | Session binding và verifier |
| Chỉ dựa vào JWT exp khi revoke | Support permission mất nhưng token còn hợp lệ | Server-state check/version |
| Cache permission chỉ theo target | ALLOW bị áp sai object hoặc tenant | Scope-aware invalidation |
| Worker bỏ actor context | Confused deputy | Structured context, recheck tại execute |
| Không audit denied attempts | Khó phát hiện abuse | Quyết định + outcome + actor/target |
| User thật và support admin cùng một principal ID | Trách nhiệm bị nhầm | Separate authenticated/effective identities |
| Không quản lý target privilege level | Impersonate global admin | Target eligibility và deny privileged |
| Debug screenshot tải vào nơi không an toàn | Rò PII | Masking/redaction và lưu trữ đúng cấp |
| Consent có trong body `true` | Support tự tuyên bố được phép | Verified consent/approval record |

## 28. Ma trận kiểm thử end-to-end

| Test | Kết quả mong đợi |
|---|---|
| Actor không có support permission gọi start | DENY |
| Actor có permission nhưng không thuộc tenant target | DENY |
| Actor đã bị đình chỉ | DENY |
| Actor thiếu MFA mới khi policy yêu cầu | STEP_UP_REQUIRED, chưa có session |
| Target inactive/suspended | DENY |
| Target là service account | DENY theo policy mẫu |
| Target là global admin | DENY theo policy mẫu |
| Ticket không hợp lệ | DENY |
| Consent/approval bị thu hồi | Không được start/tiếp tục theo policy |
| Start từ một session đang impersonate | DENY nested |
| Client gửi spoofed impersonation header | Không đổi actor/target |
| Session hợp lệ đúng actor/target/tenant | Có thể PERMIT action trong scope |
| Dùng session từ admin khác | DENY |
| Dùng session với actorAuthSessionId khác | DENY |
| Thay target ID trong body/URL | Không thay target của session |
| Session t1 truy cập resource t2 | DENY |
| Target u18 không có quyền xem doc43 | DENY |
| Target được đọc doc42 nhưng support scope cấm | DENY |
| Support scope cho report.read và target có quyền | PERMIT nếu các điều kiện còn lại đạt |
| Action role.change | DENY |
| Action password.reset hoặc mfa.disable | DENY |
| Action billing.update hoặc invoice.approve | DENY theo read-only |
| API trả profile | Không lộ secret/passwordHash/API keys |
| GraphQL resolver đọc user khác | Cùng policy, DENY |
| Worker dùng context bị mất actor | Không thực hiện; audit lỗi |
| Token sai audience/issuer/signature | DENY |
| Token hết hạn | DENY |
| Session đã STOPPED | DENY |
| Session bị REVOKED | DENY |
| Permission actor bị thu hồi trong phiên | Không PERMIT ngoài consistency target |
| Target đổi role khi session còn mở | Re-evaluate theo policy |
| Resource đổi tenant sau lần check trước | Không truy cập trái tenant |
| Session cache cũ sau revoke | Không được tiếp tục dùng |
| Audit request bình thường | Actor=effective user, mode=NORMAL |
| Audit impersonated request | Actor=admin7, effectiveUser=u18 |
| Audit DENY và DB không thay đổi | Có decision DENY, không side effect |
| User thật đăng nhập cùng lúc support session | Hai session/provenance độc lập |
| Hai tab support khác target | Không rò context hay gửi nhầm |
| Session kết thúc rồi browser retry request | DENY |

### Unit test TypeScript minh họa

~~~ts
const now = 1_800_000_000_000;

const actor: Actor = {
  id: "admin7", active: true, suspended: false,
  supportPermission: true,
  supportTenantIds: ["t1"]
};

const target: Target = {
  id: "u18", active: true, tenantId: "t1",
  accountType: "human", privilegeLevel: "normal"
};

const session: ImpersonationSession = {
  id: "imp-42",
  actorId: "admin7", targetId: "u18",
  tenantId: "t1", state: "ACTIVE",
  mode: "READ_ONLY",
  allowedActions: ["report.read", "profile.readLimited"],
  ticketId: "TICKET-123",
  createdAtMs: now - 60_000,
  expiresAtMs: now + 300_000,
  policyVersion: POLICY_VERSION,
  actorSessionId: "admin-session-77"
};

const report: Resource = {
  id: "r7", tenantId: "t1", type: "report",
  ownerId: "u18", sensitivity: "normal"
};

const ctx: RequestContext = {
  nowMs: now,
  authenticatedActorId: "admin7",
  authenticatedActorSessionId: "admin-session-77",
  requestedTenantId: "t1",
  isTargetAuthorized: true,
  isAllowedBySupportDataPolicy: true
};

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read", ctx
).effect).toBe("PERMIT");

expect(decideImpersonatedRead(
  actor, target, session, report, "role.change", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session,
  { ...report, tenantId: "t2" },
  "report.read", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, { ...session, state: "REVOKED" },
  report, "report.read", ctx
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read",
  { ...ctx, authenticatedActorId: "other-admin" }
).effect).toBe("DENY");

expect(decideImpersonatedRead(
  actor, target, session, report, "report.read",
  { ...ctx, isTargetAuthorized: false }
).effect).toBe("DENY");
~~~

Test unit chỉ kiểm policy function. **Integration tests** cần chạy qua middleware, token verification, repository, GraphQL, queued jobs, cache, output serializer và audit, rồi xác nhận DB/response không có side effect hoặc lộ field khi DENY.

## 29. Bài tập áp dụng: hỗ trợ sự cố trong SaaS đa tenant

Giả sử:

~~~text
Actor: admin7, support.readOnly@tenant t1, MFA mới.
Target: u18, member thường tại tenant t1, active.
Session: imp-42, actor=admin7, target=u18, tenant=t1,
         state=ACTIVE, TTL còn 10 phút,
         actions={report.read, profile.readLimited}.
Resources:
  r7: report thuộc t1, u18 có quyền xem.
  r8: report thuộc t1, u18 không có quyền.
  r9: report thuộc t2, u18 không có membership ở t2.
Other target:
  u30: global admin.
~~~

**Câu hỏi:**

1. Có nên cho support biết mật khẩu của u18 để tái hiện giao diện?
2. Vì sao `actor=admin7` phải được giữ khi effectiveSubject là u18?
3. Với imp-42, `report.read` r7 có thể được PERMIT không?
4. `report.read` r8 có thể được PERMIT chỉ vì admin7 là support admin không?
5. `report.read` r9 qua URL t2 được quyết định thế nào?
6. admin7 có thể đổi `targetId=u30` bên trong session hiện tại không?
7. Nếu target u30 là global admin, có nên cho mô phỏng mặc định không?
8. `role.change` trên u18 có được cho dù target u18 tự có role admin ở một nơi khác không?
9. Nếu admin7 chưa hoàn tất MFA mới, start xử lý thế nào?
10. Nếu consent bị thu hồi khi session đang ACTIVE thì sao?
11. Tại sao access token chỉ có `sub=u18` là nguy hiểm?
12. Vì sao JWT audience impersonation phải rõ ràng?
13. Có nên cấp refresh token của u18 cho admin7 không?
14. Nếu user u18 không có quyền đọc field `apiKey`, support có được đọc không?
15. Nếu actor support bị đình chỉ trước khi worker xử lý queued request thì sao?
16. Nếu session bị stop nhưng cache vẫn PERMIT, yêu cầu mới xử lý thế nào?
17. Audit chỉ ghi `userId=u18` có đủ không?
18. Nếu u18 có quyền approve invoice do u18 không lập, có được dùng support session approve thay họ không?
19. Khi nào chỉ cần view-as/permission simulation thay impersonation thật?
20. Nếu support muốn thao tác write để sửa cấu hình cho khách, nên thiết kế ra sao?
21. Các request DENY có cần audit không?
22. Có thể dùng IP binding thay mọi kiểm tra token/session không?
23. Vì sao CSRF vẫn cần xem xét dù cookie có `SameSite`?
24. Test nào chứng minh tenant isolation không chỉ dựa vào URL?

### Đáp án gợi ý

1. **Không**, dùng support session riêng; không lấy credential khách.
2. Để giữ accountability, SoD, kiểm support permission và audit chính xác.
3. **Có thể**, khi actor/session/support scope/target/object đều hợp lệ.
4. **Không**, cần quyền target trên resource.
5. **DENY**, sai tenant và object scope.
6. **Không**, target/tenant ràng buộc bất biến với session.
7. **Không** trong policy mẫu; target đặc quyền cao cần chặn hoặc policy riêng.
8. **Không**; read-only/support deny list vẫn có hiệu lực.
9. **STEP_UP_REQUIRED**, không tạo session cho tới khi xác minh lại.
10. Revoke/suspend session hoặc recheck theo chính sách và SLA.
11. Service có thể nhầm u18 là người tự xác thực và tự đồng ý thực hiện.
12. Để downstream biết token chỉ dành cho impersonation-aware API.
13. **Không**, không tạo quyền dài hạn dưới danh tính target.
14. **Không**, cần output field-level filtering và support scope.
15. Worker recheck actor/session/target lúc execute; không dùng PERMIT cũ.
16. **DENY** bằng server-state check/version; sửa invalidation.
17. **Không**, thiếu actor thật, session, tenant, purpose và mode.
18. **Không** theo read-only policy mẫu; approval là action nhạy cảm cần workflow riêng.
19. Khi chỉ cần xem quyền/tính năng UI mà không cần dữ liệu private thực.
20. Dùng action support-specific có customer authorization/approval, scope hẹp, audit, transaction.
21. **Có**, theo mức metadata cần thiết để phát hiện abuse, không ghi secrets.
22. **Không**, IP dễ thay đổi và không chứng minh quyền.
23. SameSite không chống mọi CSRF threat; cần kiểm origin/token và kiến trúc request.
24. Dùng session t1 truy cập object thật thuộc t2 qua cả URL t1/t2, xác nhận DENY và không lộ metadata.

## 30. Checklist triển khai Admin impersonation

- [ ] Xác định khi nào cần impersonation thật và khi nào view-as đủ.
- [ ] Actor thật và effective user được lưu riêng suốt request lifecycle.
- [ ] Không yêu cầu hoặc lưu credential/cookie thật của target.
- [ ] Permission start/stop/audit/support action được quản lý riêng, deny by default.
- [ ] Actor cần authentication, MFA, support assignment và ticket/purpose hợp lệ.
- [ ] Consent/approval được lấy từ nguồn tin cậy khi policy yêu cầu.
- [ ] Target eligibility kiểm account type, trạng thái, privileged-role và tenant.
- [ ] Session được server tạo với actor, target, tenant, purpose, scope, TTL và version bất biến.
- [ ] Impersonation token có audience/mode/actor context rõ và không cấp target refresh token.
- [ ] PEP/PDP kiểm kép actor support policy và target/object policy ở mọi request.
- [ ] Quyền hữu hiệu không bằng union quyền admin và target.
- [ ] Mặc định read-only, action deny list theo nghiệp vụ, không chỉ theo HTTP method.
- [ ] Password/MFA/API key/role/ownership/billing/approval/export nhạy cảm bị chặn hoặc có workflow riêng.
- [ ] Tenant isolation và object-level authorization được thực thi ở backend/repository.
- [ ] Output serializer kiểm field-level read permission và support data policy.
- [ ] Không cho nested impersonation theo mặc định.
- [ ] Session bind actor/auth session; chống replay, CSRF, XSS và audience confusion.
- [ ] Expiry/revoke/stop có hiệu lực theo SLA; không phụ thuộc cleanup job.
- [ ] Cache/worker recheck actor assignment, target state, session revision và policy version.
- [ ] Không mất actor context khi qua gateway, GraphQL, gRPC, jobs hoặc logs.
- [ ] UI luôn hiển thị mode, target/tenant, purpose và nút kết thúc rõ ràng.
- [ ] Audit start/stop/revoke, request decision và enforcement outcome gồm actor + target.
- [ ] Monitoring phát hiện nhiều phiên, cross-tenant attempts và action nhạy cảm bất thường.
- [ ] Test negative BOLA/BFLA, target spoofing, session hijack, cross-tenant, nested, stale cache và data exposure.
- [ ] Xem xét privacy, retention, customer notification và support policy review.

**Điểm ghi nhớ:** **Admin impersonation không phải đăng nhập bằng tài khoản khách và không cho quản trị viên quyền vô hạn.** Hệ thống phải giữ **actor thật** bên cạnh **target**, ràng buộc phiên với **tenant, mục đích, thời hạn và action**, kiểm quyền **hai lớp ở server cho từng request**, chặn thao tác nhạy cảm, thu hồi kịp thời và ghi audit đầy đủ. Chỉ như vậy việc hỗ trợ người dùng mới không trở thành đường leo thang đặc quyền hoặc lỗ hổng truy cập chéo tenant.


