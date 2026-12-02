# Impersonation là gì? Hành động dưới ngữ cảnh người dùng khác mà vẫn giữ trách nhiệm của người thực hiện

Hãy tưởng tượng một khách hàng báo rằng họ không thấy hóa đơn `INV-42` trong ứng dụng SaaS. Nhân viên hỗ trợ cần tái hiện giao diện và **quyền truy cập của khách hàng** để xác định nguyên nhân. Nếu nhân viên đăng nhập bằng mật khẩu của khách hàng, giả mạo `userId` trong request hoặc được cấp quyền admin đọc tất cả hóa đơn, hệ thống có thể che giấu ai thực sự truy cập dữ liệu, tạo nguy cơ lộ thông tin và leo thang đặc quyền.

**Impersonation** (đăng nhập/hoạt động dưới danh nghĩa một người dùng khác theo cơ chế được kiểm soát) là việc hệ thống cho phép **một actor đã xác thực** thao tác trong **ngữ cảnh của một target user** vì mục đích được cho phép, thường là hỗ trợ khách hàng hoặc điều tra vận hành. Người dùng được “đóng vai” là **effective user/target**, còn người thực hiện là **original actor/impersonator**. Cả hai danh tính **phải được giữ và kiểm chứng**, không được biến việc “đóng vai” thành một phiên không thể phân biệt với phiên chính chủ.

Ví dụ, nhân viên hỗ trợ `support:lan` được phép **xem** giao diện hóa đơn của `user:an` trong tenant `alpha` trong 10 phút, theo ticket đã duyệt. Việc này không cho Lan quyền sửa thông tin thanh toán, xuất dữ liệu hàng loạt, đọc tenant khác hoặc ủy quyền tiếp. Quyền thực thi được xác định từ **chính sách impersonation** kết hợp với **quyền của user An trên tài nguyên thật** và **những giới hạn riêng của phiên hỗ trợ**.

Bài này thuộc chương **Impersonation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Mục tiêu của module là phân quyền theo **subject – action – resource – context**, phân biệt authentication với authorization, thực hành RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập. Nội dung tập trung vào khái niệm impersonation, mô hình tin cậy và cách ngăn “giả danh hợp lệ” biến thành quyền vượt phạm vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **impersonation** và phân biệt **actor thực tế**, **effective user**, **resource owner**, **tenant** và **session**.
2. Phân biệt impersonation với **authentication**, **delegation**, **role assignment**, **admin access** và **break-glass emergency access**.
3. Mô tả các chốt chặn trước khi bắt đầu, khi sử dụng và khi kết thúc một phiên impersonation.
4. Thiết kế chính sách **hai tầng**: actor được phép impersonate target hay không, và một thao tác cụ thể có hợp lệ trong ngữ cảnh bị giới hạn hay không.
5. Hiểu vì sao phải giữ audit hai danh tính, giới hạn tenant/action/resource/field/thời hạn, chống chain impersonation và chặn mọi đường vòng server-side.
6. Phân tích ví dụ TypeScript, SQL, ma trận kiểm thử và tình huống BOLA/IDOR thường gặp.

## 2. Impersonation không có nghĩa là biết mật khẩu người khác

Ở góc độ ứng dụng, impersonation hợp lệ phải là **một chế độ truy cập được cấp bằng policy**, chứ không phải thủ thuật đăng nhập bằng thông tin bí mật của người khác.

Ví dụ:

```text
Người thực hiện:  actor = support:lan
Người được đóng vai: effectiveUser = user:an
Tenant mục tiêu:   alpha
Mục đích:          xử lý ticket SUP-481
Phạm vi:           read-only, chỉ giao diện/đối tượng được phép
Thời hạn:          10 phút
Phiên:             imp-session-opaque-id
```

Khi Lan yêu cầu xem `INV-42`, hệ thống cần biết **Lan là ai**, **An là ai**, **vì sao Lan được phép đại diện An**, **An có quyền xem INV-42 không**, và **phiên hỗ trợ có cho phép hành động đọc này không**.

| Khái niệm | Câu hỏi được giải đáp |
|---|---|
| **Authentication** | Credential của Lan có chứng minh đúng người thực hiện không? |
| **Authorize impersonation start** | Lan có quyền bắt đầu phiên đóng vai An trong tenant, với ticket/phê duyệt này không? |
| **Effective user context** | An là ai, thuộc tenant nào và thông thường có quyền gì? |
| **Authorize action under impersonation** | Thao tác Lan đang làm có được phép theo **cả** quyền An và giới hạn phiên hỗ trợ không? |
| **Audit** | Ai thực sự thực hiện hành động, đang đóng vai ai, theo phiên/ticket nào, kết quả ra sao? |

**Một token xác thực Lan không tự cho phép Lan trở thành An.** Tương tự, claim hoặc request body `{"userId":"an","impersonate":true}` do client gửi không chứng minh một phiên impersonation được cấp hợp lệ.

### Hợp lệ và trái phép

- **Impersonation hợp lệ:** cơ chế được tổ chức cho phép, yêu cầu được xét theo policy, có danh tính actor gốc, target, phạm vi, thời hạn, audit và khả năng thu hồi.
- **Impersonation trái phép:** tự sửa user ID/header/cookie, sử dụng tài khoản người khác, chiếm token/session hoặc lợi dụng endpoint “login as” không kiểm tra quyền.

Đối với lập trình viên, ranh giới quan trọng là **ai được quyền làm việc thay người khác và trong phạm vi nào**, không phải chỉ là nút “View as user” trên giao diện.

## 3. Phân biệt impersonation, delegation và các cơ chế gần giống

| Cơ chế | Danh tính và nguồn quyền | Tình huống ví dụ | Điều không được suy ra |
|---|---|---|---|
| **Impersonation** | Actor thật được cấp quyền vận hành dưới một effective user; giữ **hai danh tính** | Nhân viên support tái hiện giao diện khách hàng | Không được nhận toàn bộ quyền của target hoặc che giấu actor |
| **Delegated authorization** | Principal/owner cấp một phần quyền cho delegatee, thường qua grant có phạm vi | An cho Bình đọc R42 trong 2 giờ | Không biến Bình thành An, không tự có quyền khác |
| **Role assignment** | Gán role trực tiếp cho actor trong scope | Lan được gán `support_viewer` tại alpha | Role không chứng minh được phép đóng vai **An cụ thể** |
| **Normal authentication** | User tự đăng nhập với danh tính thật | An đăng nhập bằng MFA của mình | Không có actor thứ hai |
| **Administrative access** | Admin hoạt động với danh tính và permission riêng | Admin sửa cấu hình tenant | Không phải impersonation; có thể không phản ánh quyền khách hàng |
| **Break-glass** | Truy cập khẩn cấp theo chính sách đặc biệt, thường cần phê duyệt/audit tăng cường | Ứng cứu sự cố khẩn | Không dùng như lối tắt vô hạn để impersonate tùy ý |

Một số sản phẩm gọi tính năng “view as user”, “login as”, “assume user”, “support session” hoặc “switch user”. Tên gọi không xác định mức an toàn; cần xem **actor có được lưu riêng không, action được chặn ra sao, tenant nào có hiệu lực và có quyền kết thúc/thu hồi không**.

### Điểm khác nhau then chốt với delegation

Trong **delegation**, người nhận thường được cấp một quyền hẹp theo resource/action, không cần một trải nghiệm phiên “như người khác”. Trong **impersonation**, ứng dụng cố tình tính/hiển thị nhiều hành vi dựa trên target user để tái hiện trải nghiệm, nên rủi ro **nhầm danh tính, nhầm quyền và mất audit** lớn hơn. Hai cơ chế có thể dùng chung hạ tầng grant có phạm vi, nhưng **không được gộp chung điều kiện policy** hoặc coi mọi delegated token là giấy phép impersonate.

## 4. Hai danh tính phải tồn tại đồng thời

Một mô hình phiên impersonation:

```json
{
  "impersonationSessionId": "imp_opaque_491",
  "actorId": "support:lan",
  "effectiveUserId": "user:an",
  "tenantId": "alpha",
  "purpose": "support-ticket",
  "ticketRef": "SUP-481",
  "allowedActions": ["invoice:read", "invoice:list"],
  "startedAt": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T09:10:00Z",
  "revokedAt": null
}
```

Đây là **bản ghi server-side minh họa**, không phải JSON mà client có thể tự gửi để trở thành An.

| Thành phần | Cần dùng để |
|---|---|
| `actorId` | Xác thực **ai thực sự thao tác**; kiểm tra permission `support:impersonate` và audit |
| `effectiveUserId` | Tính quyền/visibility mà An thông thường có trên từng resource |
| `tenantId` | Buộc phiên hỗ trợ vào tenant đã được xác minh; chặn cross-tenant |
| `allowedActions` | Giới hạn action ngoài quyền của target; mặc định nên read-only nếu chỉ hỗ trợ xem |
| `ticketRef`/purpose | Xác minh mục đích, scope phê duyệt; dùng cho audit/governance |
| `expiresAt`/`revokedAt` | Kiểm soát vòng đời, chặn session hết hạn hoặc bị hủy |
| `impersonationSessionId` | Tương quan audit và thu hồi phiên; ID opaque không thay permission |

Một mô hình ứng dụng tốt dùng những tên biến tách biệt như `actor`, `effectiveUser`, `impersonationContext`. Tránh:

```ts
// SAI: thay mất identity actor và làm các downstream service nghĩ An đang gọi.
req.user = await loadUser(req.body.targetUserId);
```

Nếu logic nghiệp vụ cần một `effectiveSubject` để tính quyền, hãy tạo nó có nguồn xác minh, nhưng **giữ `actor` gốc và chế độ impersonation** trong ngữ cảnh truy vấn/telemetry; đừng làm các service hạ nguồn không thể phân biệt actor với target.

### Ai là “người dùng thực” trong hệ thống log?

Nếu Lan là người đã thực hiện `GET /invoices/INV-42`, event không được chỉ ghi `userId=an`. Log thích hợp thể hiện `actorId=lan`, `effectiveUserId=an`, `mode=impersonation`, `sessionId` và action/resource đã truy cập. Nếu An tự truy cập, `mode=normal` và không cần impersonation actor thứ hai.

## 5. Khi nào nên dùng impersonation và khi nào nên tránh?

Một số use case hợp lệ nếu đã được tổ chức phê duyệt:

1. **Hỗ trợ kỹ thuật có kiểm soát:** tái hiện màn hình mà khách hàng nhìn thấy để xử lý ticket.
2. **Điều tra lỗi phân quyền:** xác minh vì sao user không thấy một object, trong chế độ chỉ đọc và có audit.
3. **Kiểm thử/quản trị môi trường riêng:** “view as role/user” với dữ liệu thử nghiệm hoặc quyền vận hành được khoanh vùng.

Nhiều trường hợp **không cần** impersonation thật: có thể dùng account test, feature flag, ảnh chụp đã được người dùng cho phép, chế độ mô phỏng policy không đọc dữ liệu thật, hoặc công cụ hỗ trợ chỉ đọc **metadata**. Không sử dụng impersonation như cách nhanh nhất để truy cập secret, xác nhận giao dịch tài chính hoặc vượt các bước xác minh danh tính của khách hàng.

### Trường hợp cần chính sách riêng

Các hành động như đổi mật khẩu, đăng ký MFA, tạo API key, quản lý billing, chuyển tiền, xóa dữ liệu hàng loạt, approve, chuyển owner hoặc xuất PII rất nhạy cảm. **Không mặc định** cho phép chỉ vì effective user có quyền thực hiện khi tự đăng nhập. Nếu thật sự cần thao tác hỗ trợ ở mức đó, phải có **workflow đặc biệt với quyền riêng, lý do, phê duyệt và audit**, không mở rộng ngầm impersonation read-only.

## 6. Chính sách hai tầng: Được impersonate và được làm gì khi đang impersonate

Một phép kiểm an toàn phải qua **hai cửa độc lập**:

**Cửa A – bắt đầu impersonation:**

```text
CanStartImpersonation(actor, target, tenant, context) khi:
  actor đã xác thực và chưa bị khóa
  AND actor có permission support:impersonate trong tenant/phạm vi được cấp
  AND target active và là thành viên đúng tenant
  AND tenant active và nằm trong phạm vi quản trị hỗ trợ
  AND ticket/approval hợp lệ theo policy
  AND actor vừa hoàn tất MFA/step-up nếu cần
  AND không có phiên impersonation lồng nhau
  AND thời hạn/phạm vi hỗ trợ không vượt chính sách
```

**Cửa B – sử dụng phiên để làm action trên object:**

```text
CanPerform(actor, target, impersonationSession, action, resource) khi:
  actor/session impersonation được xác thực, chưa thu hồi/hết hạn
  AND actor == impersonationSession.actor
  AND target == impersonationSession.effectiveUser
  AND action thuộc allowedActions của phiên và policy hỗ trợ
  AND target có permission thực tế trên resource trong đúng tenant
  AND resource.tenant == session.tenant == requestContext.tenant
  AND object-level/field-level/classification/context conditions thỏa
  AND không có Deny ưu tiên hoặc lỗi không xác định được quyền
```

Điểm cốt lõi: **không lấy hợp (union) quyền của actor và target**. Lan có role hỗ trợ còn An có role chủ tài khoản; nếu ứng dụng gộp hai bộ permission, Lan có thể được cả quyền support admin và quyền owner của An. Một chính sách hỗ trợ chỉ đọc thường xét **quyền nhìn thấy của An ∩ quyền action cho phép trong phiên impersonation ∩ ràng buộc dữ liệu**.

Về mặt cấu trúc, actor có quyền **bắt đầu chế độ hỗ trợ** không có nghĩa actor có permission business `invoice:delete` khi đóng vai. Tương tự, nếu An không được xem hóa đơn của Bob, Lan cũng không được mở hóa đơn đó khi đang impersonate An.

### “Bắt đầu thành công” không phải giấy phép cho mọi API

API `POST /support/impersonations` trả thành công chỉ có nghĩa đã tạo **một phiên hỗ trợ theo policy**. Các endpoint `GET /invoices`, `PATCH /invoices`, `POST /exports`, GraphQL và WebSocket vẫn phải đánh giá đúng action/resource/field. Không dùng `if (session.impersonating) return true` ở middleware.

## 7. Luồng cấp phiên impersonation an toàn

```mermaid
sequenceDiagram
    autonumber
    participant L as Lan / Support client
    participant E as API / PEP
    participant I as PIP / Identity, Tenant, Ticket
    participant D as PDP
    participant S as Impersonation session store
    participant R as Resource API
    L->>E: POST /support/impersonations {targetUserId, tenantId, ticketRef}
    E->>I: Xác thực actor, target, membership, scope, approval, MFA
    I-->>E: Attributes từ nguồn đáng tin
    E->>D: CanStartImpersonation(actor, target, tenant, context)?
    D-->>E: Permit / Deny / StepUpRequired / Indeterminate
    alt Permit
        E->>S: Tạo phiên opaque, TTL ngắn, actor + target + tenant + scope
        S-->>E: Session ID + server-verified context
        E-->>L: Phiên hỗ trợ được cấp
        L->>R: GET /invoices/INV-42 bằng credential hợp lệ
        R->>S: Xác minh session, actor binding, expiry, revocation
        R->>D: Quyền target ∩ scope hỗ trợ trên INV-42?
        D-->>R: Permit hoặc từ chối
        R-->>L: Dữ liệu đã lọc hoặc lỗi an toàn
    else Không Permit
        E-->>L: Không tạo phiên
    end
```

**PEP** bảo vệ điểm bắt đầu và mọi API sau đó; **PDP** quyết định quyền; **PIP** cung cấp actor, target, tenant, ticket/approval, session và resource từ nguồn tin cậy; **PAP** quản lý chính sách impersonation, role hỗ trợ, action cấm, TTL và yêu cầu kiểm toán.

Phiên impersonation **không** phải phiên đăng nhập bình thường mới của An. Server có thể dùng session riêng, opaque reference hoặc credential có tuyên bố actor/effective user được ký và kiểm chứng. Mỗi cách vẫn cần giữ hai danh tính, audience, tenant, expiry, revocation và kiểm tra action. Không cấp cho Lan refresh token hoặc mật khẩu của An để “đỡ phức tạp”.

## 8. Yêu cầu tối thiểu cho một phiên impersonation

Một hệ thống hỗ trợ khách hàng có thể chọn chính sách:

| Thuộc tính | Ví dụ | Quy tắc |
|---|---|---|
| `actorId` | `support:lan` | Khớp credential thực tế ở **mọi request** |
| `targetUserId` | `user:an` | Được resolve từ identity service; không thể đổi trong phiên |
| `tenantId` | `alpha` | Được kiểm chứng, ràng buộc vào target và phạm vi hỗ trợ |
| `allowedActions` | `invoice:read`, `invoice:list` | Tập **allowlist**, không có wildcard quyền admin |
| `allowedResources` | Nhóm tài nguyên hợp lệ theo policy | Không bỏ qua object-level của target |
| `ticket/approval` | `SUP-481` được chấp thuận | Xác minh tại nguồn, không chỉ nhận một chuỗi ticket |
| `authenticatedAt/MFA` | MFA vừa xác minh cho actor | Tạo session nếu đáp ứng yêu cầu assurance |
| `expiresAt` | Sau 10 phút | Ngắn và bị chặn khi hết hạn; thời gian từ server |
| `revokedAt` | Có thể thu hồi ngay | Mỗi request kiểm tra trạng thái/độ mới phù hợp |
| `parentImpersonation` | `null` | Không cho **impersonate tiếp** trong phiên impersonation |
| `policyVersion` | `support-impersonation-v3` | Theo dõi thay đổi policy, invalidation và audit |

**Không có quy tắc thời hạn 10 phút bắt buộc cho mọi ứng dụng.** Đây là ví dụ thiết kế; doanh nghiệp chọn TTL, step-up, approval và điều kiện consent theo dữ liệu, mức rủi ro và yêu cầu pháp lý. Với đối tượng chứa PII/PHI hoặc giao dịch nhạy cảm, có thể cần quy trình riêng hoặc hoàn toàn không cho impersonation.

### Cần xác minh consent, ticket hay approval đến mức nào?

Không phải mọi trường hợp có một hình thức consent giống nhau. Có sản phẩm cho khách hàng **đồng ý trực tiếp** để support xem màn hình; có hệ thống dựa trên **ticket/approval nội bộ**; có truy cập khẩn theo chế độ **break-glass**. Điểm chung là **căn cứ sử dụng phải được policy cho phép và có bằng chứng kiểm chứng được**, không phải người hỗ trợ tự gõ `reason="urgent"` rồi được cấp quyền.

Nếu cần approval, dữ liệu từ workflow phải ràng buộc **actor, target, tenant, phạm vi, thời hạn, trạng thái đã duyệt và người duyệt**. Một ticket có thật nhưng không chỉ định An hoặc đã đóng không tự cho phép Lan impersonate An.

## 9. TypeScript: Chính sách bắt đầu phiên và thực hiện action dưới danh nghĩa target

Ví dụ này triển khai **chính sách hỗ trợ chỉ đọc**. Hệ thống lấy actor, target, ticket, session và invoice từ PIP/server; chỉ dùng input client để **yêu cầu** target. Một request sau khi bắt đầu phiên chỉ được xem hóa đơn nếu **An được phép xem** hóa đơn đó và **phiên hỗ trợ cũng cho phép hành động đọc**.

```ts
type Action = "invoice:list" | "invoice:read" | "invoice:update";
type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

type SupportActor = {
  id: string;
  active: boolean;
  // Đã tính từ role/grant hỗ trợ có thẩm quyền theo từng tenant.
  supportTenantIds: string[];
  mfaVerifiedAtMs?: number;
};

type TargetUser = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Action[]>;
  clearance: "standard" | "restricted";
};

type SupportApproval = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  approved: boolean;
  revoked: boolean;
  validUntilMs: number;
};

type ImpersonationSession = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  approvalId: string;
  allowedActions: readonly Action[];
  startedAtMs: number;
  expiresAtMs: number;
  revoked: boolean;
  parentImpersonationId: null;
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWithUserIds: string[];
  classification: "normal" | "restricted";
  status: "draft" | "paid";
};

const MAX_IMPERSONATION_MS = 10 * 60_000;
const MAX_START_MFA_AGE_MS = 5 * 60_000;
const SUPPORT_READ_ACTIONS: readonly Action[] = ["invoice:list", "invoice:read"];
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string): Decision => ({ effect: "Permit", reason });

function hasRecentMfa(actor: SupportActor, nowMs: number): boolean {
  const at = actor.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= MAX_START_MFA_AGE_MS;
}

function authorizeStartImpersonation(
  actor: SupportActor,
  target: TargetUser,
  tenantId: string,
  approval: SupportApproval,
  nowMs: number,
  alreadyImpersonating: boolean,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(approval.validUntilMs))
    return deny("invalid_time");
  if (!actor.active || !target.active || alreadyImpersonating ||
      actor.id === target.id)
    return deny("invalid_actor_target_or_nested_session");
  if (!actor.supportTenantIds.includes(tenantId) ||
      !target.memberTenantIds.includes(tenantId))
    return deny("tenant_or_support_scope");
  if (!approval.approved || approval.revoked ||
      approval.actorId !== actor.id ||
      approval.targetUserId !== target.id ||
      approval.tenantId !== tenantId ||
      nowMs >= approval.validUntilMs)
    return deny("approval_not_valid_for_scope");
  if (!hasRecentMfa(actor, nowMs))
    return deny("actor_step_up_required");
  return permit("start_read_only_impersonation");
}

function authorizeImpersonatedInvoiceRead(
  actor: SupportActor,
  target: TargetUser,
  session: ImpersonationSession,
  approval: SupportApproval,
  invoice: Invoice,
  action: Action,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(session.startedAtMs) ||
      !Number.isFinite(session.expiresAtMs) ||
      session.startedAtMs > nowMs ||
      nowMs >= session.expiresAtMs ||
      session.expiresAtMs - session.startedAtMs > MAX_IMPERSONATION_MS ||
      session.revoked || session.parentImpersonationId !== null)
    return deny("impersonation_session_not_effective");

  if (!actor.active || !target.active ||
      session.actorId !== actor.id ||
      session.targetUserId !== target.id ||
      !actor.supportTenantIds.includes(session.tenantId) ||
      !target.memberTenantIds.includes(session.tenantId))
    return deny("actor_target_or_membership_changed");

  // Phê duyệt nguồn cũng có thể hết hiệu lực trước phiên.
  if (session.approvalId !== approval.id ||
      approval.actorId !== actor.id ||
      approval.targetUserId !== target.id ||
      approval.tenantId !== session.tenantId ||
      !approval.approved || approval.revoked ||
      !Number.isFinite(approval.validUntilMs) ||
      nowMs >= approval.validUntilMs)
    return deny("support_approval_revoked_or_expired");

  // Không cho phép action write, kể cả nếu target có quyền update.
  if (!SUPPORT_READ_ACTIONS.includes(action) ||
      !session.allowedActions.includes(action))
    return deny("action_outside_impersonation_scope");

  const targetPermissions = target.permissionsByTenant[session.tenantId];
  if (!Array.isArray(targetPermissions))
    return { effect: "Indeterminate", reason: "target_entitlement_unavailable" };
  if (!targetPermissions.includes(action))
    return deny("effective_user_lacks_action");

  if (invoice.tenantId !== session.tenantId)
    return deny("resource_tenant_mismatch");
  const targetHasObjectGrant =
    invoice.ownerId === target.id ||
    invoice.sharedWithUserIds.includes(target.id);
  if (!targetHasObjectGrant)
    return deny("effective_user_lacks_object_access");
  if (invoice.classification === "restricted" &&
      target.clearance !== "restricted")
    return deny("effective_user_clearance_insufficient");

  return permit("impersonated_read_allowed");
}
```

### Ý nghĩa và giới hạn của ví dụ

- `actor.supportTenantIds` là kết quả phân quyền **support actor trong tenant** do PIP cung cấp, không phải chuỗi tenant của request; nó phải phản ánh quyền hiện hành. Actor **không cần** được gán mọi role nghiệp vụ của target.
- `target.permissionsByTenant[session.tenantId]` phản ánh permission của **target trong tenant này**. Không lấy role ở tenant khác hay hợp quyền với role của Lan.
- `action` phải do **route/PEP** quyết định. Một JSON body `{"action":"invoice:read"}` không được thay việc handler thực sự đang thực hiện `invoice:update`.
- `Invoice` được resolve từ database bằng ID canonical và tenant. `ownerId`/ACL không lấy từ request body. Khi invoice restricted, clearance của target vẫn được áp dụng, nhưng chính sách hỗ trợ có thể còn đặt điều kiện chặt hơn như **không hỗ trợ xem restricted**.
- Đoạn mã chỉ cho `invoice:read`; một API list cần **lọc từng invoice**, không gọi hàm đọc với một invoice giả để cấp cả collection.
- `Indeterminate` không phải `Permit`. PEP phải từ chối an toàn khi entitlement hoặc nguồn bắt buộc không có, timeout hay sai schema.

**Các kiểu TypeScript ở đây mô tả dữ liệu đã được xác minh**, không tự xác thực dữ liệu mạng. Trong production, phải runtime-validate `actor`, `target`, `session`, `approval`, `invoice` và timestamps; xác minh session/credential và policy version, tenant trạng thái active, kiểm soát expiry/thu hồi nhất quán. Nếu cần giới hạn resource cụ thể ngoài quyền của target, thêm allowlist resource vào session và kiểm tra trong PDP.

### Có cần dùng quyền target để bypass điều kiện MFA của target không?

Không. Nếu một hành động đòi **MFA của chính target, user presence hoặc xác nhận giao dịch của chủ tài khoản**, một lần MFA của Lan **không tự thay thế** điều kiện đó. Chính sách hỗ trợ read-only cần **cấm những action này**, hoặc thiết kế quy trình nghiệp vụ riêng được phê duyệt để không giả mạo ý chí của target. Việc Lan đã MFA là bằng chứng assurance của **actor**, không chứng minh An vừa đồng ý hay xác thực giao dịch.

## 10. PEP và session store: Tạo phiên, sử dụng và kết thúc

Một handler có thể dùng hai lớp xác thực: credential thực tế chứng minh Lan, còn **opaque impersonation session reference** xác định một phiên đã được server cấp và liên kết với Lan/An.

```ts
// Pseudocode: các adapter thuộc ứng dụng/framework, không chạy độc lập.
async function startSupportImpersonation(req: HttpRequest) {
  const actor = await requireVerifiedSupportActor(req);
  await enforceCsrfIfCookieAuthenticated(req);
  const targetId = validateTargetUserId(req.body.targetUserId);
  const requestedTenant = validateTenantId(req.body.tenantId);

  // Ticket và target phải được resolve từ nguồn có thẩm quyền.
  const target = await identityPip.getTargetUser(targetId);
  const approval = await ticketPip.getApproval(req.body.ticketRef);
  const now = Date.now();
  if (!target || !approval) return genericNotAuthorizedResponse();

  const decision = authorizeStartImpersonation(
    actor, target, requestedTenant, approval, now,
    await sessionStore.hasActiveImpersonation(actor.id),
  );
  await auditSupportStartAttempt({
    actorId: actor.id, targetUserId: target.id,
    tenantId: requestedTenant, decision,
  });
  if (decision.effect !== "Permit") return denyOrStepUp(decision);

  // Phải ghi có điều kiện: recheck trạng thái actor, approval, target
  // theo consistency đã chọn; ngăn tạo 2 phiên lồng hoặc song song trái policy.
  const issued = await sessionStore.issueScopedSessionConditionally({
    actorId: actor.id, targetUserId: target.id, tenantId: requestedTenant,
    approvalId: approval.id,
    allowedActions: ["invoice:list", "invoice:read"],
    expiresAtMs: Math.min(now + MAX_IMPERSONATION_MS, approval.validUntilMs),
  });
  return issued ? createdScopedSessionResponse(issued) :
    genericNotAuthorizedResponse();
}

async function readInvoiceAsSupport(req: HttpRequest) {
  const actor = await requireVerifiedSupportActor(req);
  const impSession = await sessionStore.requireBoundActiveSession(
    req, actor.id, "reports-or-billing-api",
  );
  const target = await identityPip.getTargetUser(impSession.targetUserId);
  const approval = await ticketPip.getApprovalById(impSession.approvalId);
  const invoice = await invoiceRepo.getInTenant(
    validateInvoiceId(req.params.id), impSession.tenantId,
  );
  if (!target || !approval || !invoice) return genericNotAuthorizedResponse();

  const decision = authorizeImpersonatedInvoiceRead(
    actor, target, impSession, approval, invoice, "invoice:read", Date.now(),
  );
  await auditImpersonatedAction({
    actorId: actor.id, effectiveUserId: target.id,
    tenantId: impSession.tenantId, invoiceId: invoice.id,
    impersonationSessionId: impSession.id, decision,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);
  return respondWithAllowedInvoiceFields(invoice, target, actor);
}
```

Hai helper `requireBoundActiveSession` và `issueScopedSessionConditionally` **phải kiểm tra ở server**, không chỉ đọc một token hoặc cookie chưa xác minh. Audience thực phải do protected API xác định; ví dụ chuỗi trong pseudocode là chỗ gắn cấu hình, không phải giá trị an toàn lấy từ client.

### Kết thúc phiên

API như `POST /support/impersonations/:id/end` nên:

1. Xác thực actor thực tế; cho actor kết thúc chính phiên của họ và cho bộ phận quản trị được cấp permission riêng thu hồi khi cần.
2. Đánh dấu session revoked/ended một cách nguyên tử, tăng revision/invalidate cache phù hợp.
3. Không tự động cấp lại token đặc quyền hoặc giữ effective user ở frontend; UI quay về ngữ cảnh actor thông thường.
4. Ghi sự kiện `impersonation.ended` cùng actor, target, tenant, thời điểm và lý do; không xóa audit lịch sử.

Với các request đã bắt đầu trước khi end/revoke, cần xác định cam kết hiệu lực: kiểm tra lại session ngay trước side effect nhạy cảm hoặc từ chối với context revision đã cũ. Không coi kết thúc UI là đã thu hồi ở mọi worker/download nếu hệ thống chưa có cơ chế thực thi.

## 11. Session, token và chống nhầm hai danh tính

Một số cách thực hiện được dùng tùy kiến trúc:

| Cách | Ý tưởng | Điều phải bảo vệ |
|---|---|---|
| **Opaque server-side impersonation session** | Client giữ tham chiếu khó đoán; server tra cứu actor + target + scope | Binding actor, TTL, revocation, tránh session fixation và replay |
| **Access token có ngữ nghĩa actor/effective user riêng** | Authority phát token có claim được ký theo profile nội bộ | Issuer/audience/type/signature/expiry, actor claim đáng tin, scope không mơ hồ |
| **Backend support proxy** | Server hỗ trợ gọi downstream với ngữ cảnh hai danh tính đã xác minh | Không dùng quyền service rộng làm quyền target, giữ context xuyên service |

Không tự tạo token có `sub=an` **mà làm mất Lan**, rồi dùng như token đăng nhập thật của An trong toàn hệ thống. Nếu triển khai token exchange/on-behalf-of, cần dùng đúng contract của authorization server và downstream resource server; một trường `act`/`impersonator` tự thêm vào JSON chưa ký không đủ.

### Giới hạn session và giao diện

- **Session ID mới, ngẫu nhiên khó đoán**, không tái sử dụng session ID do client chọn; có chế độ end/revoke rõ ràng.
- Cookie phù hợp: HTTPS, `Secure`, `HttpOnly`, `SameSite`, hạn chế scope; nếu dùng cookie để start/end session, có CSRF protection thích hợp.
- UI hiển thị rõ **“Bạn đang xem với tư cách An”**, có tenant, hạn dùng và nút thoát, tránh nhân viên tưởng mình đang hoạt động bằng danh tính cá nhân.
- Không trộn dữ liệu của actor và target vào cùng client cache key; không để tab cũ mang impersonation context mới một cách mơ hồ.
- Khi hết hạn hoặc bị thu hồi, server từ chối request tiếp theo, kể cả UI chưa cập nhật.

Nếu sản phẩm hỗ trợ nhiều tab, cần xác định impersonation **theo tab/request token** hay **theo toàn bộ browser session**. Nếu toàn browser, tab khác có thể bất ngờ được phục vụ dưới target. Giải pháp là xác thực rõ phiên impersonation trong từng request và tránh mutable global `currentUser`; dùng generation/version để bỏ response cũ khi đổi chế độ.

## 12. Tenant, ownership và field-level permission khi đang đóng vai

Giả sử An thuộc tenant `alpha` và có quyền đọc INV-42, còn Lan có quyền support trong `alpha`. Lan **không** được đọc invoice `INV-99` của Bob chỉ vì đang đóng vai An.

| Điều kiện | Phải kiểm tra |
|---|---|
| Actor hỗ trợ tenant | `support:lan` được quản lý hỗ trợ `alpha` theo scope hiện hành |
| Target là thành viên tenant | `user:an` còn active trong `alpha` |
| Phiên impersonation ràng buộc tenant | `impSession.tenantId = alpha`, không lấy tenant của body tự khai |
| Resource thật trong tenant | `invoice.tenantId = alpha` từ database |
| Object-level của target | An là owner hoặc có ACL trên chính invoice đó |
| Field-level và classification | Chỉ trả trường An được xem **và** chính sách hỗ trợ được phép tiết lộ |
| Action | Cho read, không dùng read để update/export/delete |

Truy vấn object scoped:

```sql
SELECT i.id, i.tenant_id, i.owner_id, i.status, i.classification
FROM invoices i
WHERE i.id = :canonicalInvoiceId
  AND i.tenant_id = :verifiedImpersonationTenantId;
```

Đây mới là **định vị resource**; cần thêm quyền target và field policy. Trong ví dụ chỉ owner được đọc, query có thể giới hạn tiếp:

```sql
SELECT i.id, i.status
FROM invoices i
WHERE i.id = :canonicalInvoiceId
  AND i.tenant_id = :verifiedImpersonationTenantId
  AND i.owner_id = :verifiedEffectiveUserId;
```

Đối với invoice chia sẻ theo ACL, phải dùng predicate ACL tương ứng, không bỏ điều kiện owner rồi trả toàn tenant. Một số tổ chức có chính sách cấm support nhìn dữ liệu nhạy cảm ngay cả khi target được phép xem; khi đó áp **chính sách support field-level chặt hơn**, ví dụ mask số tài khoản và không tiết lộ secret, OTP, token, private notes.

### Sở hữu resource khác với được phép impersonate owner

Lan có quyền `support:impersonate` không đồng nghĩa Lan trở thành **owner** của hóa đơn, khách hàng hoặc file của An. Khi update/delete/transfer được cấm, chủ thể thực là Lan không thể dùng quyền ownership của An để làm side effect. Nếu một tác vụ cấp quyền cần sự xác nhận của chính An, chương trình không được coi hành động của Lan là sự chấp thuận của An.

## 13. Rủi ro bảo mật điển hình

| Sai lầm | Lỗ hổng có thể xảy ra | Cách xử lý |
|---|---|---|
| API cho start bằng `targetUserId` client đưa, không kiểm tra support permission | Bất kỳ user nào cũng có thể đóng vai người khác | PEP xác thực actor và PDP kiểm tra scope support/target/tenant |
| Ghi đè `req.user` bằng target và bỏ actor | Không biết ai thật sự làm; quyền actor có thể bị che giấu | Giữ actor và effective user thành **hai danh tính bất biến** |
| `isImpersonating=true` tự động bypass authorization | Target/object ACL, tenant, classification bị bỏ qua | Hai tầng quyết định, deny by default ở mọi endpoint |
| Gộp role actor + target | Hợp quyền làm Lan mạnh hơn cả hai khi đứng riêng | Giới hạn action theo **giao** của target permission và support policy |
| Lan có thể impersonate bất kỳ tenant bằng header | Lộ dữ liệu liên tenant | Kiểm tra actor scope, target membership, session tenant, resource tenant |
| Phiên không giới hạn thời hạn | Truy cập hỗ trợ tồn tại sau khi ticket đã đóng | TTL ngắn, approval expiry, revocation/invalidation |
| Session token chỉ có `sub=target` | Downstream coi request là An tự gửi | Actor claim/opaque session verified, tách identity ở service |
| Support dùng luôn password/refresh token của target | Không audit được actor, dễ chiếm tài khoản | Không lấy/tiết lộ credential target; tạo phiên hỗ trợ riêng |
| Bỏ qua bảo vệ CSRF khi start/end dưới cookie | Website khác có thể kích hoạt mutation trên phiên hỗ trợ | POST + CSRF/origin defenses phù hợp |
| Cho impersonation lồng nhau | Lan → An → Bình, mơ hồ nguồn và phạm vi | Mặc định non-nested, chain policy riêng nếu thật sự cần |
| User target bị khóa/thu hồi membership nhưng phiên vẫn dùng | Quyền tồn tại ngoài cam kết thu hồi | Kiểm tra target/account/tenant và revocation theo độ mới |
| API download chỉ kiểm tra file ID hoặc signed URL dài hạn | File còn tải được dù phiên hỗ trợ kết thúc | File/job permission, TTL, kiểm tra tại download khi cần |
| GraphQL resolver trả raw object | Một field/attachment ngoài quyền bị lộ | Field/object-level tại resolver và downstream |
| Session của tab A bị đổi target bởi tab B | Người hỗ trợ thao tác nhầm người | Session binding theo request, version/generation và UI banner |
| Support có thể đổi email, MFA hoặc API key của target | Chiếm tài khoản/đổi credential | Cấm trong impersonation; recovery qua workflow riêng |
| Role support bị rút nhưng cache vẫn `Permit` | Truy cập tiếp sau khi bị thu hồi | Cache key theo actor/target/scope, invalidation/recheck |

### Impersonation có thể trở thành confused deputy

Service hỗ trợ A chạy dưới credential hạ tầng có thể gọi mọi API. Client gửi `target=an` và `resource=INV-42`, A gọi billing service B bằng service credential rộng. Nếu B chỉ tin “A là dịch vụ nội bộ” mà không kiểm tra **actor người thật, effective target, scope hỗ trợ và quyền trên invoice**, B đã trở thành *confused deputy*. Tín nhiệm hệ thống với **dịch vụ gọi** không tự chứng minh nhân viên hỗ trợ đang có quyền đối với object.

Điểm khắc phục là truyền **ngữ cảnh được server xác minh** hoặc credential có scope/dual identity phù hợp và **kiểm tra lại tại PEP cuối cùng**. Không chỉ chuyển `X-Acting-As` do frontend đặt, kể cả khi service A chạy trong mạng nội bộ.

### Rủi ro dùng impersonation như một chức năng “quản trị mọi thứ”

Một policy `role=support_admin ⇒ allow all` làm mất nghĩa impersonation. Support có thể cần biết khách hàng **không thấy** tài liệu nào; nếu support admin luôn thấy mọi thứ thì không tái hiện đúng lỗi. Vì vậy **không mặc định admin bypass** trong chế độ impersonation. Nếu có nhu cầu break-glass, sử dụng action và session loại khác, có phê duyệt, phạm vi, thời hạn, thông báo và audit tăng cường.

## 14. Impersonation qua API phụ, job nền, export và cache

### REST và GraphQL

Khi đang ở chế độ hỗ trợ:

```http
GET   /invoices/INV-42
GET   /invoices?status=paid
POST  /invoices/INV-42/refund
POST  /invoices/export
GET   /customers/C9
```

Không thể chỉ bảo vệ `GET /invoices/:id` rồi bỏ các route còn lại. Với list, mọi row cần điều kiện tenant/object ACL của **target**, ngoài giới hạn support. Với `refund` và `export`, chính sách read-only ví dụ **Deny** ngay cả nếu target tự có quyền tương ứng. Với `customers/C9`, đó là resource/action khác, phải có allowlist rõ; không tự chuyển từ “được xem hóa đơn” sang “được xem toàn bộ PII”.

GraphQL alias, nested relation, fragment và resolver cũng cần kiểm tra object/field-level. Cấm introspection hay ẩn nút UI không thay thế việc kiểm soát giá trị dữ liệu khi resolver được gọi trực tiếp.

### Background job và webhook

Một job tạo trong phiên impersonation có thể chạy sau khi phiên đã hết hạn. Có hai lựa chọn chính sách cần tách bạch:

1. **Không cho job khi impersonate:** phù hợp phiên hỗ trợ chỉ đọc; chặn export, gửi email, refund hoặc tác vụ bất đồng bộ.
2. **Cho phép một job rất hẹp:** bắt buộc có grant/authorization riêng cho action của job, scope tenant/resource/actor/target, TTL và cơ chế recheck tại lúc chạy.

Không lưu một boolean `impersonating=true` trong hàng đợi rồi để worker dùng service account toàn quyền. Một event/webhook gửi ra ngoài dưới tên target có thể bị hệ thống khác hiểu là An **tự** đồng ý; nếu thực sự cần, sự kiện phải thể hiện actor và ngữ cảnh hỗ trợ theo contract hoặc không phát sự kiện ấy trong impersonation.

### Export, file và signed URL

Ngay cả khi GET được phép, export có thể kéo hàng nghìn row và trường nhạy cảm. Do đó `invoice:export` cần quyền riêng, không được suy từ `invoice:read`. File được tạo là **resource mới**: API tạo file, xem job, tải file và chia sẻ link cần kiểm tra tương ứng. Khi phiên hỗ trợ kết thúc, signed URL đã phát có thể còn hiệu lực đến khi hết hạn; muốn thu hồi ngay phải có biện pháp kiểm soát tại download/object storage.

### Cache phân tách actor, target và tenant

Không cache response `invoice:INV-42` chỉ theo ID. Một user đăng nhập trực tiếp và một nhân viên support impersonate user đó có thể được xem **những field khác nhau**. Các key hoặc lớp kiểm tra cache cần xét:

| Cache | Cần bảo đảm |
|---|---|
| Data/record | Tenant, canonical resource ID, version/ACL |
| Authorization decision | Actor, effective user, mode impersonation, tenant, action, resource, support policy version, approval/session state |
| Response JSON | Field visibility, actor/target/tenant/session scope hoặc luôn thực thi projection lại |
| Session/approval | TTL, revocation/invalidation và actor binding |
| Frontend | Key theo tenant + target + impersonation mode; reset khi end/switch |

Không dùng `Permit` đã cache lúc Lan đang impersonate An làm quyền của Lan trong chế độ thường, hoặc làm quyền khi Lan chuyển sang impersonate Bình. Cache phải tôn trọng thời điểm role support, membership, owner, ticket/approval và session bị thu hồi.

## 15. Bảo vệ quyền riêng tư và kiểm toán hai danh tính

Một luồng impersonation có thể truy cập thông tin đặc biệt nhạy cảm. Quản trị quyền **không chỉ là cho phép về mặt kỹ thuật**: nên xem xét mục đích sử dụng, giới hạn người được hỗ trợ, thông báo/consent theo chính sách và những dữ liệu tuyệt đối không được hiển thị cho nhân viên.

### Audit cần phân biệt ba loại sự kiện

1. **Bắt đầu:** ai yêu cầu, target nào, tenant, lý do/ticket/approval, policy version, thời hạn, kết quả xét quyền và kết quả tạo session thực.
2. **Sử dụng:** mỗi lần actor truy cập resource/action, effective user, session ID, tenant, decision `Permit/Deny/Indeterminate`, các nhóm field được cho phép, kết quả nghiệp vụ.
3. **Kết thúc/thu hồi:** actor hoặc quản trị viên nào kết thúc, khi nào, vì sao, cache/token/job nào bị vô hiệu hóa theo thiết kế.

Ví dụ audit:

```json
{
  "eventType": "impersonation.resource_access",
  "requestId": "req-6492",
  "actorId": "support:lan",
  "effectiveUserId": "user:an",
  "impersonationSessionId": "imp_opaque_491",
  "tenantId": "alpha",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "ticketRef": "SUP-481",
  "policyVersion": "support-impersonation-v3",
  "decision": "Permit",
  "operationOutcome": "response_sent"
}
```

Không log password, cookie, bearer token, access/refresh token, OTP, API secret, toàn bộ hóa đơn hoặc nội dung trường nhạy cảm. Ticket có thể chứa thông tin cá nhân; audit nên ghi **tham chiếu** và chỉ người có thẩm quyền mới được xem nội dung. Với hệ thống có yêu cầu cao, áp kiểm soát truy cập log, lưu trữ chống sửa trái phép, retention policy và giám sát hành vi support bất thường.

### Thông báo và trải nghiệm minh bạch

Giao diện support nên có nhãn chế độ rõ, target đang hỗ trợ, tenant, hạn dùng và cách kết thúc. Tùy chính sách sản phẩm, có thể thông báo cho khách hàng khi phiên bắt đầu/kết thúc hoặc yêu cầu họ xác nhận. Không giả định một event `impersonation.started` đã thực sự xảy ra nếu DB commit tạo session thất bại: **decision** và **operation outcome** là hai bằng chứng khác nhau.

### Ai được xem lịch sử impersonation?

Nhân viên hỗ trợ có thể xem lịch sử phiên của chính mình trong phạm vi công việc; đội bảo mật có thể điều tra toàn hệ thống theo quyền riêng; khách hàng có thể được xem những phiên truy cập tài khoản họ tùy sản phẩm và quy định. **Không mở endpoint `GET /impersonation-sessions/:id` cho mọi nhân viên chỉ vì biết session ID**. Bản ghi session và lịch sử audit cũng là tài nguyên cần RBAC/ABAC/object-level authorization.

## 16. SQL và tính nhất quán khi tạo, tra cứu, thu hồi phiên

Trong hệ thống lưu trạng thái phiên tại PostgreSQL, có thể dùng schema **minh họa** sau:

```sql
CREATE TABLE support_impersonation_sessions (
  id              UUID PRIMARY KEY,
  actor_id        TEXT NOT NULL,
  target_user_id  TEXT NOT NULL,
  tenant_id       TEXT NOT NULL,
  approval_id     TEXT NOT NULL,
  allowed_actions TEXT[] NOT NULL,
  started_at      TIMESTAMPTZ NOT NULL,
  expires_at      TIMESTAMPTZ NOT NULL,
  revoked_at      TIMESTAMPTZ,
  policy_version  TEXT NOT NULL,
  CHECK (actor_id <> target_user_id),
  CHECK (expires_at > started_at)
);

CREATE INDEX support_impersonation_actor_idx
ON support_impersonation_sessions (actor_id, tenant_id, expires_at);
```

Đây chỉ là cấu trúc học thuật: hệ thống thật cần foreign key/định danh canonical có namespace, cơ chế session credential an toàn, giới hạn thời hạn, nguồn approval, tính nhất quán khi actor/target bị vô hiệu hóa, concurrency và audit append-only phù hợp. **ID bản ghi phiên không tự là bằng chứng đăng nhập**; nếu dùng opaque bearer token phải tạo giá trị bí mật đủ ngẫu nhiên, bảo vệ việc phát/truyền/lưu trữ (chẳng hạn chỉ lưu digest phù hợp), ràng buộc và kiểm chứng với actor credential.

Tra cứu phiên sau khi **đã xác thực actor và xác thực tham chiếu phiên**:

```sql
SELECT id, actor_id, target_user_id, tenant_id,
       approval_id, allowed_actions, started_at, expires_at,
       revoked_at, policy_version
FROM support_impersonation_sessions
WHERE id = :verifiedSessionId
  AND actor_id = :verifiedActorId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND started_at <= CURRENT_TIMESTAMP
  AND expires_at > CURRENT_TIMESTAMP;
```

Câu `SELECT` mới chứng minh **phiên còn tồn tại và ràng buộc cơ bản**; không thay kiểm tra actor role, ticket approval, target membership, permission target, object/field và classification trên mỗi request theo cam kết độ mới.

Thu hồi một phiên bởi chính actor:

```sql
UPDATE support_impersonation_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :verifiedSessionId
  AND actor_id = :verifiedActorId
  AND revoked_at IS NULL
RETURNING id, actor_id, target_user_id, tenant_id, revoked_at;
```

Nếu bộ phận an ninh hoặc target được phép thu hồi phiên, cần **authorization action riêng** và predicate tương ứng, không tùy tiện bỏ `actor_id`. Endpoint thu hồi phải chặn IDOR: một nhân viên support không được kết thúc hoặc đọc metadata phiên của nhân viên khác nếu không được cấp quyền.

### Race và time-of-check to time-of-use

```text
T1: PDP xác nhận session hỗ trợ còn hiệu lực và invoice thuộc An.
T2: Ticket approval bị thu hồi hoặc invoice chuyển owner.
T3: API chuẩn bị xuất file/tạo refund dựa trên Permit cũ.
```

Với chính sách **read-only**, T3 phải bị chặn trước hết vì action export/refund không trong phạm vi. Với những chức năng có side effect được cho phép qua workflow đặc biệt, phải recheck trạng thái owner/version, approval/session và permission ở điểm thực thi theo consistency đã chọn, hoặc dùng transaction/conditional write khi dữ liệu cùng nguồn. Một transaction ở service A **không tự nguyên tử** với việc revoke ticket ở service B.

## 17. Ma trận kiểm thử impersonation

Giả sử tenant `alpha` có An (target) và Lan (support); Lan chỉ được phép hỗ trợ `alpha`, có MFA mới và ticket `SUP-481` được duyệt cho An. An có `invoice:read` trên INV-42, không có quyền trên INV-99 của Bob. Tenant `beta` có INV-B7. Phiên impersonation chỉ cho `invoice:list` và `invoice:read` trong 10 phút.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| I01 | Lan có support scope alpha, ticket duyệt, MFA mới, target active | Bắt đầu phiên read-only hợp lệ |
| I02 | Lan đọc INV-42 của An qua phiên còn hạn | `Permit`, trả đúng các field hỗ trợ được phép |
| I03 | Người dùng thường không có `support:impersonate` cố bắt đầu phiên | Từ chối trước khi tạo session |
| I04 | Lan yêu cầu impersonate user thuộc beta | Từ chối do support scope/tenant target không khớp |
| I05 | Lan sửa `targetUserId` trong request body sau khi có session | Không thay effective user của session đã phát |
| I06 | Client gửi `X-Acting-As: an` không có credential/session hợp lệ | Không cho truy cập tài nguyên của An |
| I07 | Actor khác dùng ID session của Lan | Từ chối vì actor binding |
| I08 | Session impersonation hết `expiresAt` hoặc bị revoked | Không có `Permit` |
| I09 | Lan cố impersonate An → An tiếp tục impersonate Bình | Từ chối phiên lồng theo policy |
| I10 | Ticket tồn tại nhưng chỉ duyệt actor khác hoặc target khác | Từ chối; không tự coi ticket ID là đủ |
| I11 | Ticket đã hết hạn hoặc bị revoke | Phiên hiện hành không còn quyền theo chính sách |
| I12 | Lan có MFA cũ khi bắt đầu phiên | Yêu cầu step-up/từ chối, không commit session |
| I13 | User An bị khóa hoặc xóa membership alpha | Request trong phiên bị chặn theo cam kết độ mới |
| I14 | Quyền support của Lan bị thu hồi sau khi start | Quyết định mới không dựa vô điều kiện vào session cũ |
| I15 | An mất `invoice:read` dù còn owner theo dữ liệu cũ | Không đọc invoice bằng permission đã thu hồi |
| I16 | Lan cố gọi `PATCH /invoices/INV-42` | `Deny`, không thay DB |
| I17 | Lan cố đổi mật khẩu, MFA hoặc tạo API key cho An | Chặn action nhạy cảm, không coi là An tự thao tác |
| I18 | Lan cố đọc INV-99 của Bob trong alpha | `Deny` theo object-level của An |
| I19 | Lan cố đọc INV-B7 beta trong phiên alpha | `Deny` và không lộ metadata beta |
| I20 | Invoice restricted mà An không đủ clearance | `Deny` dù impersonation session còn hạn |
| I21 | An có quyền đọc field PII nhưng support policy cấm PII | Không trả PII cho Lan |
| I22 | Client đổi `role`/`ownerId`/`tenantId` trong header/body | Không làm tăng quyền hay đổi resource đáng tin |
| I23 | Hai browser tab chuyển qua lại giữa mode normal/impersonation | Không trộn effective user/cache/response giữa các mode |
| I24 | Mở GraphQL nested attachment của INV-42 | Kiểm tra quyền object con/field, không tự kế thừa mọi quyền |
| I25 | List/filter/count trả bản ghi ngoài scope của An | Không lộ row hoặc metadata ngoài quyền |
| I26 | Bắt đầu impersonation qua cookie nhưng thiếu CSRF protection hợp lệ | Mutation bị chặn theo CSRF policy |
| I27 | Worker nhận job từ phiên đã hết hạn với scope read-only | Không thực hiện export/refund dựa vào boolean impersonation |
| I28 | Signed URL đã phát trước khi revoke | Hành vi theo TTL/revocation model; không giả định revoke tức thời |
| I29 | PDP/PIP hoặc approval service timeout | Fail closed, không dùng cached `Permit` sai độ mới |
| I30 | DB schema thiếu owner/tenant/classification | Không mặc định các field thuận lợi cho access |
| I31 | Một request bắt đầu trước khi session kết thúc, đến lúc ghi sau khi end | Không thực hiện side effect theo Permit quá hạn policy |
| I32 | Admin support thông thường cố dùng break-glass không approval | Không bypass qua cùng endpoint impersonation |
| I33 | Audit ghi mỗi `effectiveUserId=An`, không ghi Lan | Test thất bại; phải giữ actor/target |
| I34 | GET trạng thái/metadata session khác khi biết session ID | Chặn IDOR đối với session resource |
| I35 | Policy version thay đổi giữa phiên, action bị cấm mới | Không dùng quyền cũ trái chiến lược invalidation |
| I36 | Support impersonate An ở alpha trong khi An có role admin ở beta | Không dùng role beta hoặc union role actor |

Để kiểm thử có ý nghĩa, cần khẳng định **không xảy ra side effect** khi quyết định không phải `Permit`: không update DB, không gửi email, không tạo job, không phát signed URL hoặc token target. Với ca được phép, kiểm tra chính xác những field response chứa, giới hạn tenant, và audit actor/effective user. Chỉ kiểm tra mã `403` mà không kiểm tra dữ liệu bên dưới có thể bỏ sót lỗi.

### Kiểm thử tích hợp luồng end-to-end

1. Đăng nhập thật bằng tài khoản support có scope `alpha`; tạo một approval có ràng buộc actor/target/ticket.
2. Bắt đầu phiên; xác nhận DB chứa **hai ID** actor và target, TTL và allowedActions được server tính, client không thể tự tăng.
3. Đọc một invoice target có quyền, một invoice không có quyền trong cùng tenant và một invoice tenant khác; so sánh body thật.
4. Thử API update/export, GraphQL, job, download và refresh phiên; không đường nào bỏ PEP.
5. Thu hồi ticket, session hoặc role support; kiểm tra các request mới không `Permit` theo cam kết, bao gồm response cache/CDN và worker.
6. Đối chiếu audit sự kiện `started`, `access`, `ended`, tách outcome từ decision; không chứa secret.

## 18. Unit test TypeScript: Chỉ xem được dữ liệu của target trong scope

Các test dưới đây dùng kiểu/hàm ở mục 9 và cú pháp `expect` của Jest/Vitest. Chúng kiểm tra **policy thuần**, chưa chứng minh PEP đã xác thực session/token, PIP đúng nguồn hay database query tuân thủ tenant boundary.

```ts
const NOW = 1_800_000_000_000;
const actor: SupportActor = {
  id: "support:lan",
  active: true,
  supportTenantIds: ["alpha"],
  mfaVerifiedAtMs: NOW - 60_000,
};
const target: TargetUser = {
  id: "user:an",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["invoice:list", "invoice:read", "invoice:update"],
  },
  clearance: "standard",
};
const approval: SupportApproval = {
  id: "approval-481",
  actorId: "support:lan",
  targetUserId: "user:an",
  tenantId: "alpha",
  approved: true,
  revoked: false,
  validUntilMs: NOW + 9 * 60_000,
};
const session: ImpersonationSession = {
  id: "imp-491", actorId: "support:lan",
  targetUserId: "user:an", tenantId: "alpha",
  approvalId: "approval-481",
  allowedActions: ["invoice:list", "invoice:read"],
  startedAtMs: NOW - 1_000,
  expiresAtMs: NOW + 8 * 60_000,
  revoked: false, parentImpersonationId: null,
};
const invoice: Invoice = {
  id: "INV-42", tenantId: "alpha",
  ownerId: "user:an", sharedWithUserIds: [],
  classification: "normal", status: "paid",
};

expect(authorizeStartImpersonation(
  actor, target, "alpha", approval, NOW, false,
).effect).toBe("Permit");
expect(authorizeStartImpersonation(
  { ...actor, supportTenantIds: ["beta"] },
  target, "alpha", approval, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  actor, target, "alpha",
  { ...approval, targetUserId: "user:binh" }, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  { ...actor, mfaVerifiedAtMs: NOW - 8 * 60_000 },
  target, "alpha", approval, NOW, false,
).effect).toBe("Deny");
expect(authorizeStartImpersonation(
  actor, target, "alpha", approval, NOW, true,
).effect).toBe("Deny"); // không cho phiên lồng

expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval, invoice, "invoice:read", NOW,
).effect).toBe("Permit");

// Dù target có permission update, support session read-only vẫn Deny.
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval, invoice, "invoice:update", NOW,
).effect).toBe("Deny");

expect(authorizeImpersonatedInvoiceRead(
  { ...actor, id: "support:khac" }, target,
  session, approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval,
  { ...invoice, ownerId: "user:binh" }, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, approval,
  { ...invoice, tenantId: "beta" }, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, { ...session, revoked: true },
  approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target, session, { ...approval, revoked: true },
  invoice, "invoice:read", NOW,
).effect).toBe("Deny");
expect(authorizeImpersonatedInvoiceRead(
  actor, target,
  { ...session, expiresAtMs: NOW - 1 },
  approval, invoice, "invoice:read", NOW,
).effect).toBe("Deny");

const targetWithoutRead: TargetUser = {
  ...target, permissionsByTenant: { alpha: ["invoice:update"] },
};
expect(authorizeImpersonatedInvoiceRead(
  actor, targetWithoutRead, session, approval,
  invoice, "invoice:read", NOW,
).effect).toBe("Deny");
```

**Các test trên chưa thay thế integration test** với hai user thật, hai tenant, các endpoint write/GraphQL/export, session issuance, cookie/CSRF, ticket approval service, cache, job và SQL. Đặc biệt cần test trường hợp **quyền của target bị thu hồi khi session support còn hạn**, cũng như ticket bị đóng và role support bị rút giữa hai request. Test đối chứng thành công giúp tránh một implementation luôn `Deny` nhưng vẫn vượt toàn bộ test âm tính.

## 19. Bài tập tình huống: Điều tra hóa đơn bị ẩn

Một nền tảng có tenant `north` và `south`. Nhân viên hỗ trợ Hòa có quyền `support:impersonate_read_only` trong `north`, không có quyền trong `south`. Khách hàng Minh đang ở `north`, sở hữu hóa đơn `N-42` và có quyền đọc hóa đơn này; `N-99` là hóa đơn riêng của khách hàng khác, còn `S-42` thuộc `south`.

Ticket `SUP-901` được duyệt cho Hòa hỗ trợ Minh trong 15 phút, chỉ để xem danh sách và chi tiết hóa đơn. Hòa đã xác thực MFA bằng phiên riêng rồi yêu cầu impersonate Minh. Khi làm việc:

1. Hòa gọi `GET /invoices/N-42` và `GET /invoices/N-99`.
2. Một người khác gửi `{"targetUserId":"minh","ticketRef":"SUP-901"}` với credential của chính họ.
3. Hòa thử chuyển `tenantId=south` và đọc `S-42`.
4. Hòa nhấn nút hoàn tiền `POST /invoices/N-42/refund`. Minh có thể tự thực hiện hoàn tiền trong tài khoản bình thường.
5. Hòa mở GraphQL query trả cả `invoice.customer.bankAccount`.
6. Sau 5 phút, bảo mật thu hồi ticket. Trong cache còn `Permit` của lần đọc trước.
7. Hòa tạo một CSV trước khi ticket hết hiệu lực và giữ URL tải có chữ ký dài hạn.
8. Nhật ký hiện ghi `userId=minh` mà không có `actorId=hoa`.

**Hãy phân tích:**

1. Trong tình huống này, ai là **actor thực**, ai là **effective user**, ai là **resource owner** và tenant nào có hiệu lực?
2. Cần những điều kiện nào để bắt đầu phiên? Hạn 15 phút do ticket cho phép đã đủ để bỏ qua giới hạn thời hạn tối đa của policy chưa?
3. Với N-42, N-99 và S-42, kết quả object-level/tenant authorization nên như thế nào?
4. Tại sao người khác biết ticket ID vẫn không được impersonate Minh?
5. Vì sao action hoàn tiền phải bị từ chối trong phiên read-only dù Minh tự có thể hoàn tiền?
6. Field `bankAccount` và các quan hệ nested cần áp những lớp permission nào?
7. Thu hồi ticket và signed URL có tác động như thế nào? Cần thiết kế cache/job/storage ra sao?
8. Audit thiếu những thông tin nào để truy trách nhiệm của Hòa?
9. Viết ít nhất **mười ca kiểm thử**, gồm ba ca thành công/từ chối theo object, khác actor, khác tenant, token hết hạn, role support thu hồi, write action, nested field, cache và end session.

**Gợi ý:** Phiên hỗ trợ có hiệu lực tối đa là **giá trị nhỏ hơn** giữa hạn ticket và hạn policy; actor phải khớp approval, MFA và support scope. Read N-42 có thể được phép, N-99 và S-42 bị từ chối. Refund không thuộc allowed actions; nested bankAccount có field policy riêng và có thể bị cấm cho support. Ticket bị revoke phải ảnh hưởng tới quyết định mới theo cam kết độ mới. Signed URL đã phát có thể vẫn dùng được đến hạn nếu thiếu cơ chế thu hồi bổ sung. Audit phải ghi đủ **Hòa + Minh + session + ticket + action + resource + outcome**.

## 20. Checklist triển khai và ghi nhớ

Khi thiết kế tính năng impersonation, tự kiểm tra:

1. **Xác định mục đích rõ:** cần hỗ trợ thực sự hay có cách an toàn hơn như test account, mô phỏng quyền, metadata không nhạy cảm?
2. **Hai danh tính được giữ:** actor thực và effective user đều xuất hiện trong request context, policy và audit; không ghi đè identity actor.
3. **Chính sách bắt đầu độc lập:** actor có support permission trong đúng tenant, target active, ticket/consent/approval có hiệu lực, MFA/step-up phù hợp.
4. **Phiên được server cấp:** opaque/token đúng audience, giới hạn tenant, target, action, TTL, không lồng nhau, có cơ chế kết thúc/thu hồi.
5. **Quyền khi sử dụng bị giới hạn:** chỉ action nằm trong scope **và** target thật sự được quyền trên object; không hợp vai trò actor với role target.
6. **Object/field-level trên mọi endpoint:** REST, list, search, GraphQL, batch, report, attachment, admin tool, export/download và webhook đều áp chính sách.
7. **Action nhạy cảm không mặc định được đóng vai:** password, MFA, API key, billing, refund, approve, ownership transfer, delete/export hàng loạt cần cấm hoặc workflow riêng.
8. **Tenant isolation liên tục:** actor scope, target membership, impersonation session và resource tenant phải được xác minh đồng thời.
9. **Không dùng quyền dịch vụ làm quyền người dùng:** mọi downstream PEP giữ hai danh tính và chặn confused deputy.
10. **Thu hồi và độ mới được thực thi:** approval, actor role, target permission, session, cache và job tuân thủ TTL/invalidation đã định.
11. **Audit và minh bạch:** ghi start/use/end, actor/effective user, ticket, tenant, action, resource, policy version và operation outcome, không log bí mật.
12. **Kiểm thử cả đường thành công lẫn tấn công:** sai actor, sai target, sai tenant, token giả, nested, CSRF, concurrent session, stale cache, PIP lỗi và BOLA/IDOR.

**Ghi nhớ:** **Impersonation không phải việc biến nhân viên hỗ trợ thành khách hàng.** Nó là **một chế độ hoạt động được cấp quyền và giới hạn** trong đó hệ thống luôn biết *ai đang làm* và *đang xem dưới ngữ cảnh ai*. Authentication của actor, authorization để bắt đầu impersonation và authorization của từng action/resource là **những phép kiểm độc lập**. Giữ hai danh tính, giới hạn tenant/action/field/thời hạn, không hợp quyền, fail closed, thu hồi kịp thời và kiểm toán đầy đủ là nền tảng để hỗ trợ người dùng mà không phá vỡ ranh giới phân quyền.
