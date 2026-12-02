# Giới hạn thời gian

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **impersonation** (thao tác thay mặt người dùng) cần **giới hạn thời gian rõ ràng**, ngoài các điều kiện về chủ thể, hành động, tài nguyên và tenant.
2. Phân biệt **thời hạn phê duyệt**, thời điểm bắt đầu được phép (`not-before`), **hạn tuyệt đối của phiên impersonation**, **idle timeout**, thời hạn access token và thời điểm thu hồi.
3. Tính hạn hiệu lực từ **giới hạn chặt nhất** của policy, approval, phiên xác thực nhân viên hỗ trợ, membership và token; không để refresh hoặc hoạt động liên tục kéo dài phiên vô hạn.
4. Thiết kế **PEP/PDP server-side** xác minh operator, target, tenant, action, resource, audience, MFA, approval/ticket và thời gian; áp dụng **deny by default**, RBAC, ABAC, object-level và tenant isolation.
5. Viết ví dụ TypeScript, audit đầy đủ actor/target, xử lý revoke, race/TOCTOU, background job và kiểm thử lỗi giả mạo thời gian, stale session, confused deputy.

## 1. Tại sao impersonation phải có giới hạn thời gian?

Trong một nền tảng SaaS nhiều tenant, nhân viên hỗ trợ có thể cần **xem giao diện trong ngữ cảnh một người dùng** để tái hiện lỗi. Đây là một quyền **rất nhạy cảm**: người hỗ trợ có thể nhìn hoặc thực hiện những gì người dùng mục tiêu được phép làm **trong phạm vi được phê duyệt**, trừ các thao tác bị policy cấm.

Ví dụ: support operator Mai cần xem một case **C42** thuộc tenant **North** trong ngữ cảnh user **Lan** để xử lý ticket. Ticket được phê duyệt trong một cửa sổ nhất định. Session impersonation chỉ nên được mở **ngắn hạn**, gắn đúng actor – target – tenant – ticket – case – hành động, và kết thúc khi hết thời hạn hay khi có yêu cầu thu hồi.

**Nếu không giới hạn thời gian**, một phiên hỗ trợ mở từ tháng trước có thể tiếp tục đọc dữ liệu sau khi ticket đóng, user rời tổ chức hoặc operator bị gỡ quyền. Việc token còn chữ ký hợp lệ không chứng minh một quyền hỗ trợ đã được phê duyệt **vẫn còn hiệu lực**.

```text
Mai (support operator, actor thật)
   |
   | Ticket T17 đã phê duyệt
   v
Impersonation session S17
   |  tenant = North
   |  target = user:lan
   |  resource = case:C42
   |  actions = [case:read, case:comment]
   |  maximum 15 phút, idle timeout 5 phút
   v
Case API: đánh giá quyền trước mỗi thao tác
```

**Quy tắc cốt lõi:** Impersonation không phải “đăng nhập thành Lan” bằng cách thay `subjectId` mà bỏ dấu vết Mai. Hệ thống luôn giữ **hai danh tính**: **actor thực** và **effective/target subject**, đồng thời giới hạn quyền theo **hành động, tài nguyên, tenant và thời gian**.

## 2. Những danh tính không được trộn lẫn

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Operator/actor** | `user:mai` | Nhân viên hỗ trợ thực sự khởi tạo/thực hiện request |
| **Target/effective user** | `user:lan` | Người dùng mà giao diện/ngữ cảnh được mô phỏng |
| **Approver** | `user:lead` | Người chấp thuận truy cập hỗ trợ theo quy trình |
| **Tenant** | `North` | Ranh giới tổ chức có dữ liệu được xem |
| **Resource** | `case:C42` | Đối tượng cụ thể trong scope |
| **Workload/executor** | `service:support-case-worker` | Service xử lý tác vụ nền nếu có |
| **Session ID** | `imp-s17` | Tham chiếu server-side đến phiên đã được cấp |
| **Ticket/approval** | `T17` / `approval-17` | Lý do và bằng chứng phê duyệt, có thời hạn |

Trong log nên ghi **Mai là người thực hiện**, **Lan là target**, **North là tenant**, chứ không thay toàn bộ identity thành Lan khiến hoạt động hỗ trợ trông như Lan chủ động thực hiện.

### Impersonation khác delegation

**Delegation** thường là chủ thể A chủ động cấp B một tập quyền giới hạn để làm thay mình. **Impersonation** trong tình huống support thường xuất phát từ **quy trình có quyền đặc biệt**, thậm chí target không trực tiếp cấp một delegation grant. Vì vậy cần **workflow hỗ trợ, phê duyệt, quyền truy cập tối thiểu và audit rõ hơn**. Một impersonation session không mặc nhiên trở thành delegation token được cấp tiếp cho người khác.

### Impersonation khác authentication

Operator đã xác thực qua IdP **chưa đủ** để bắt đầu phiên hỗ trợ. Authentication xác định Mai; authorization còn phải trả lời:

- Mai có quyền `impersonation:start` với tenant North, target Lan và case C42 không?
- Ticket/approval có đúng tenant/user/case, còn hạn và được người thích hợp phê duyệt không?
- MFA step-up đã được xác minh đủ mới không?
- Cửa sổ thời gian có còn mở không?
- Các hành động trong session có giới hạn, chẳng hạn chỉ `case:read` và `case:comment`, không có `billing:refund` hay `user:change-password`?

## 3. Năm loại đồng hồ/thời hạn cần phân biệt

| Cơ chế | Ý nghĩa | Ví dụ | Cách kiểm tra |
| --- | --- | --- | --- |
| **Approval not-before** | Chưa đến thời điểm này thì không được kích hoạt | `10:00` | `now >= approval.notBefore` |
| **Approval expires-at** | Sự phê duyệt không còn dùng được từ mốc này | `10:30` | `now < approval.expiresAt` |
| **Absolute session TTL** | Thời gian tồn tại tối đa tính từ lúc bắt đầu | 15 phút | `now < session.startedAt + 15m` |
| **Idle timeout** | Giới hạn từ lần hoạt động hợp lệ gần nhất | 5 phút | `now - lastActivityAt < 5m` |
| **Access-token TTL** | Thời hạn của token đại diện phiên hiện tại | 2 phút | Token còn hợp lệ, `now < token.exp` |

Ngoài ra cần xét **hạn phiên xác thực gốc của Mai**, **hạn membership của Lan**, **hạn role/permission của Mai**, **thời điểm ticket bị đóng**, và **revoke** thủ công. Những sự kiện có thể làm phiên mất hiệu lực **trước** khi TTL tuyệt đối kết thúc.

**Quy ước ranh giới:** Tại đúng mốc `expiresAt`, phiên **đã hết hạn**. Khoảng hiệu lực thường là **[notBefore, expiresAt)**. Đừng dùng `now <= expiresAt` làm cho phép thêm một request ngay thời điểm hết hạn.

## 4. Timeline minh họa và hạn hiệu lực thực tế

Giả sử tất cả thời điểm sau là **UTC theo đồng hồ server**:

| Mốc | Dữ kiện |
| --- | --- |
| 10:00 | Approval T17 bắt đầu hợp lệ |
| 10:01 | Mai step-up MFA thành công |
| 10:03 | Mai mở phiên impersonation S17 |
| 10:12 | Phiên đăng nhập gốc của Mai hết hạn |
| 10:18 | Hạn tuyệt đối 15 phút tính từ 10:03 |
| 10:25 | Membership của Lan ở North hết hạn |
| 10:30 | Approval T17 hết hạn |

Trong thiết kế ví dụ, **hạn tuyệt đối của S17 chỉ tới 10:12**, bởi đây là giới hạn sớm nhất: phiên xác thực operator hết hạn trước thời điểm 10:18 của session TTL, 10:25 của membership và 10:30 của approval.

```text
10:00       10:03           10:12          10:18          10:30
  |-----------|---------------|--------------|--------------|
 Approval  Session        Actor auth      Max 15m      Approval
 opens     starts         expires         would end   expires
              [===========)
              S17 thực sự hết hạn tại 10:12
```

Nếu lần hoạt động hợp lệ gần nhất của Mai lúc 10:05, giới hạn idle 5 phút có thể làm phiên **hết hiệu lực từ 10:10**, dù absolute expiry là 10:12. Mỗi request mới cần kiểm tra **cả hai**.

### Công thức tư duy

```text
absoluteEnd = min(
    startedAt + policyMaxSessionDuration,
    approval.expiresAt,
    actorAuthSession.expiresAt,
    targetMembership.expiresAt,
    operatorPermission.expiresAt (nếu có)
)

idleEnd = lastAcceptedActivityAt + policyMaxIdleDuration

request PERMIT chỉ khi:
    now >= notBefore
    AND now < absoluteEnd
    AND now < idleEnd
    AND now < signedAccessToken.exp
    AND các điều kiện quyền / tenant / resource / revoke đều hợp lệ
```

Thực tế một số dữ kiện (ví dụ role revocation, ticket status) là **boolean/state** chứ không phải timestamp; chúng cũng phải được kiểm tra, không thể thay bằng phép `min`.

## 5. Absolute TTL, idle timeout và token TTL không thay thế nhau

### Absolute TTL

**15 phút** là hạn tối đa của phiên S17 từ lúc bắt đầu, **không phải hạn được gia hạn thêm mỗi khi có request**. Một user thao tác liên tục vẫn không được tự kéo phiên thành vài giờ.

### Idle timeout

Nếu trong **5 phút** không có hoạt động **được xác thực và được phép**, phiên phải ngừng hoạt động. Không được coi request `401`/`403`, ping chưa xác minh, hoặc một background heartbeat mù là hoạt động làm mới.

### Access-token TTL

Token impersonation có thể chỉ sống **2 phút**. Hết token **không nhất thiết** đồng nghĩa session server đã hết, nhưng cấp token mới chỉ được làm nếu session server **còn hợp lệ** và quy trình chính sách cho phép. **Không có refresh token vô hạn** vượt absolute TTL.

### Approval TTL

Approval 30 phút **không cấp** một phiên impersonation 30 phút nếu policy chỉ cho 15 phút, cũng không cho phép gia hạn session cũ đến mốc approval. Nếu operator cần hỗ trợ lâu hơn, cần **đóng phiên, đánh giá lại và cấp phiên mới** theo workflow phê duyệt thích hợp, có giới hạn số lần và audit để ngăn gia hạn lặp vô hạn.

## 6. Những nguồn dữ kiện thời gian được phép tin

Client có thể gửi:

```json
{
  "targetUserId": "user:lan",
  "tenantId": "North",
  "durationMinutes": 480,
  "expiresAt": "2099-01-01T00:00:00Z",
  "mfaVerified": true
}
```

**Không** được chép `expiresAt` hay `mfaVerified` từ body làm điều kiện cấp quyền. Server phải tự giới hạn TTL dựa trên policy và các facts đã xác minh.

Nguồn tin cậy thông thường:

- **Thời gian server/DB** đã đồng bộ và kiểm soát, timestamp UTC rõ đơn vị mili-giây/giây.
- **Approval record** trong kho nội bộ, có `notBefore/expiresAt/status`, approver, ticket, tenant, actor, target và scope.
- **Authenticated operator session** do IdP/BFF xác minh, bao gồm hạn phiên và step-up MFA timestamp.
- **Target membership** và quyền operator từ PIP, có thời hạn/authorization epoch.
- **Impersonation session record** do backend phát hành, không do localStorage hoặc frontend giữ làm nguồn sự thật.

**Không tin:** thời gian máy client, HTTP header tự khai, chuỗi ngày timezone mơ hồ, JWT đã decode mà chưa verify, token `exp` đã bị bỏ kiểm tra, đồng hồ của worker không được đồng bộ hoặc trạng thái session được lưu chỉ trong browser.

**Đơn vị và timezone:** JWT NumericDate thông thường tính **giây**, trong khi JavaScript `Date.now()` là **mili-giây**. Nhầm 1.000 lần có thể làm token quá hạn được chấp nhận rất lâu. Lưu UTC epoch có kiểu/đơn vị nhất quán, chuyển đổi ở điểm kiểm soát và kiểm thử cả giá trị sát ranh giới.

**Clock skew:** Nếu nhiều node có độ lệch, cần chính sách đồng bộ NTP/DB clock và giới hạn skew được đo; không dùng “cho thêm 10 phút” tùy ý để che lệch giờ. Cho phép leeway vài giây ở tầng xác minh token (nếu policy chấp nhận) **không được âm thầm nới rộng deadline server-side của quyền impersonation**.

## 7. Quy trình bắt đầu và kết thúc phiên

```mermaid
flowchart TD
    A[Operator xác thực + step-up MFA] --> B[Đề nghị impersonate target tại tenant, case]
    B --> C[PEP nạp approval/ticket và các principal]
    C --> D[PDP: action, tenant, target, scope, not-before, expiry]
    D --> E{PERMIT?}
    E -->|Không| X[DENY + audit attempt; không tạo session]
    E -->|Có| F[Transaction: session TTL ngắn + audit + outbox]
    F --> G[Phát token ngắn hạn bound sessionId/audience]
    G --> H[Request trong impersonation context]
    H --> I[Verify token + session/approval/permission tại server]
    I --> J{Trong mọi deadline, scope và quyền?}
    J -->|Không| K[DENY; revoke/expire nếu cần; audit]
    J -->|Có| L[Thực thi action/field/object đã cho phép]
    L --> M[Atomic update lastAcceptedActivityAt trong giới hạn]
    M --> H
    H --> N[Operator dừng / timeout / admin revoke]
    N --> O[End session + invalidate token/lease + audit]
```

**Có thể hết hạn bất kỳ lúc nào:** giữa hai request, trong khi mở tab, khi ticket đóng, khi operator mất quyền hoặc khi target bị disable. UI cần chỉ rõ trạng thái và tự dừng tương tác, nhưng **backend** mới là điểm quyết định cuối.

## 8. Approval, ticket và MFA có thời hạn riêng

Một **approval** đáng tin cần gắn chính xác:

| Trường | Ví dụ | Bảo đảm |
| --- | --- | --- |
| `approvalId` / `ticketId` | `ap-17` / `T17` | Truy nguyên lý do và quy trình |
| `operatorId` | `user:mai` | Không tái sử dụng approval của operator khác |
| `targetUserId` | `user:lan` | Không đổi target sau khi duyệt |
| `tenantId` | `North` | Không dùng approval cho South |
| `caseId` | `C42` | Chỉ đúng phạm vi đối tượng |
| `allowedActions` | `case:read, case:comment` | Không mở password, billing, role, export |
| `approvedBy` | `user:lead` | Phân tách trách nhiệm nếu policy yêu cầu |
| `notBefore, expiresAt` | Cửa sổ do server lưu | Chặn dùng sớm hoặc sau hạn |
| `status, version` | `approved, 4` | Detect revoke/approval change |

**Step-up MFA** chứng minh actor vừa hoàn thành xác thực tăng cường theo IdP; nó **không thay thế** approval. Ví dụ yêu cầu MFA trong **5 phút khi bắt đầu session**, và policy có thể đòi MFA lại cho hành động nhạy cảm. Không nhận `mfaPassed=true` từ client.

**Approval không phải giấy phép toàn năng.** Nếu approver cho phép xem C42 nhưng operator có thể gửi `caseId=C99`, backend vẫn phải ngăn ở object-level PDP. Approval bị hủy giữa session phải khiến request sau bị từ chối.

## 9. Phạm vi quyền trong impersonation cũng cần giới hạn

TTL ngắn không cứu được một phiên có quyền quá rộng. Thiết kế ví dụ cho phép:

- **Chỉ tenant North**.
- **Chỉ target Lan**.
- **Chỉ case C42**.
- **Chỉ action `case:read` và `case:comment`**.
- **Chỉ service/audience `case-api`**.
- **Không được đổi mật khẩu, MFA, role, billing, owner, xuất dữ liệu hàng loạt, tạo API key, phê duyệt chuyển tiền, xóa tenant hoặc chuyển tiếp quyền**.

Ngay cả với action `case:read`, field projection có thể chỉ cho `id/title/summary`, không cho secret hoặc field không phục vụ hỗ trợ. Với `case:comment`, server cần xác định comment được gắn “support operator acting for target” thay vì giả mạo bình luận tự gửi của Lan.

**Hiệu lực = giao điểm** giữa quyền impersonation đã được duyệt và quyền hiện tại của target, policy hỗ trợ, role/tenant/object, field và context. Nếu target không được xem C42 nữa, operator không được mượn support session để tiếp tục đọc, trừ một workflow override **riêng** được cấp quyền, ghi audit đầy đủ.

## 10. Không dùng impersonation để né các ranh giới khác

| Bypass | Vì sao nguy hiểm | Phòng vệ |
| --- | --- | --- |
| Dùng `role=admin` của operator làm quyền đọc toàn bộ tenant | Trộn quyền kỹ thuật với quyền target | Xác minh cả operator support scope và quyền target/object |
| Client đổi `X-Impersonate-User` | Đăng nhập “thay” tùy ý | Không chấp nhận header chưa ký/không bind session server |
| Session North được gọi ở South | Cross-tenant | Bind tenant và PIP membership đúng tenant |
| Session C42 đọc C99 | BOLA/IDOR | Bind resource ID, query theo tenant và object |
| `case:read` dùng để gọi `case:export-all` | BFLA | Action allowlist phía server |
| Ghi comment như Lan tự tạo | Mất provenance/repudiation | Audit actor + effective subject, hiển thị attribution phù hợp |
| Dùng session đã hết hạn qua GraphQL/gRPC/worker | Đường vào thiếu PEP | Enforce trung tâm ở mọi entry point |
| Token còn hạn nhưng approval revoked | Quyền stale | Check session và approval/revoke epoch |

**Impersonation session ID không phải quyền tự thân.** Người biết `imp-s17` không mặc nhiên được bắt đầu, kéo dài, sử dụng hoặc đọc audit của phiên; server phải xác minh token/actor, tenant, action và session record.

## 11. Hợp đồng dữ liệu minh họa bằng TypeScript

Ví dụ tiếp theo mô hình hóa một phiên hỗ trợ **tối đa 15 phút**, **idle timeout 5 phút**, **access token tối đa 2 phút**, chỉ cho `case:read` và `case:comment`. Đây là **pseudocode có chủ đích giáo dục**: cần hiện thực IdP, session/token verifier, DB, transaction, audit, cache invalidation và HTTP trong hệ thống thật.

### 11.1. Subjects, tenant, approval và đối tượng

```ts
type Effect = "PERMIT" | "DENY";
type SupportAction = "case:read" | "case:comment";
type SessionStatus = "active" | "revoked" | "ended" | "expired";
type ApprovalStatus = "approved" | "revoked" | "expired";

type SupportActor = {
  id: string;
  accountActive: boolean;
  supportPermissionActive: boolean; // Từ IAM/PIP có thẩm quyền.
  permissionExpiresAtMs: number;
};
type ActorAuthSession = {
  actorId: string;
  active: boolean;
  expiresAtMs: number;
  verifiedMfaAtMs: number | null;
};
type TargetUser = {
  id: string;
  accountActive: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type TargetMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
};
type CaseResource = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  readerUserIds: string[];
  commenterUserIds: string[];
  status: "open" | "closed";
  version: number;
};
type SupportApproval = {
  id: string;
  operatorId: string;
  targetUserId: string;
  tenantId: string;
  caseId: string;
  approvedById: string;
  ticketId: string;
  ticketStatus: "open" | "closed";
  allowedActions: SupportAction[];
  status: ApprovalStatus;
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type ImpersonationSession = {
  id: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  caseId: string;
  approvalId: string;
  approvalVersion: number;
  allowedActions: SupportAction[];
  audience: "case-api";
  startedAtMs: number;
  absoluteEndMs: number;
  lastActivityAtMs: number;
  status: SessionStatus;
  securityEpoch: number; // Đổi khi session bị revoke/invalidate.
};
type VerifiedTokenProof = {
  sessionId: string;
  actorId: string;
  targetUserId: string;
  tenantId: string;
  audience: string;
  tokenType: "impersonation-access";
  issuedAtMs: number;
  expiresAtMs: number;
  securityEpoch: number;
};
type TrustedRequestContext = {
  verifiedActorId: string;
  tenantId: string;
  targetUserId: string;
  caseId: string;
  action: string;
  audience: string;  // Do API/service xác định, không do body.
  nowMs: number;      // Thời gian server.
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  absoluteEndMs?: number; // Chỉ có khi issuance PERMIT.
};

const POLICY_VERSION = "support-impersonation-time-v1";
const MAX_SESSION_MS = 15 * 60_000;
const MAX_IDLE_MS = 5 * 60_000;
const MAX_TOKEN_MS = 2 * 60_000;
const MFA_MAX_AGE_MS = 5 * 60_000;
const ALLOWED_ACTIONS: readonly SupportAction[] = [
  "case:read", "case:comment",
];

const outcome = (
  effect: Effect, reason: string, absoluteEndMs?: number
): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION, absoluteEndMs,
});

function validTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function recentMfa(n: number | null, nowMs: number): boolean {
  return validTime(n) && n <= nowMs &&
    nowMs - n <= MFA_MAX_AGE_MS;
}
function isAllowedAction(x: unknown): x is SupportAction {
  return x === "case:read" || x === "case:comment";
}
function validActionSet(a: unknown): a is SupportAction[] {
  return Array.isArray(a) && a.length >= 1 &&
    a.length <= ALLOWED_ACTIONS.length &&
    a.every(isAllowedAction) && new Set(a).size === a.length;
}
```

**Dữ kiện nguồn:** `SupportActor` đến từ IAM/PIP, `ActorAuthSession` từ session/IdP đã verify, `TargetMembership` và `CaseResource` từ hệ thống nghiệp vụ, `SupportApproval` từ workflow phê duyệt, `ImpersonationSession` từ DB do server quản lý. Client không được tự tạo một object đáp ứng TypeScript interface để qua policy.

### 11.2. Kiểm tra quyền target trên đúng case

```ts
function canTargetUseCase(
  target: TargetUser | null,
  resource: CaseResource | null,
  action: SupportAction,
  tenantId: string
): boolean {
  if (!target || target.accountActive !== true ||
      typeof target.id !== "string" || !target.id ||
      !resource || typeof resource.id !== "string" || !resource.id ||
      resource.tenantId !== tenantId ||
      resource.status !== "open" ||
      !Array.isArray(resource.readerUserIds) ||
      !Array.isArray(resource.commenterUserIds) ||
      !resource.readerUserIds.every(id => typeof id === "string") ||
      !resource.commenterUserIds.every(id => typeof id === "string") ||
      !validTime(resource.version)) return false;

  const isOwner = resource.ownerUserId === target.id;
  if (action === "case:read") {
    return isOwner || resource.readerUserIds.includes(target.id);
  }
  if (action === "case:comment") {
    return isOwner || resource.commenterUserIds.includes(target.id);
  }
  return false;
}
```

**Không dùng role support của Mai để bỏ qua quyền của Lan trên C42.** Nếu target Lan không có `case:read` C42, impersonation không cấp thêm quyền đó. Một số sản phẩm có quyền support override khác, nhưng phải là workflow/PDP action riêng, không được ngầm bật trong hàm trên.

## 12. PDP bắt đầu impersonation: xác định hạn sớm nhất

### 12.1. Facts cho lần tạo session

```ts
type StartFacts = {
  actor: SupportActor | null;
  actorAuthSession: ActorAuthSession | null;
  target: TargetUser | null;
  targetMembership: TargetMembership | null;
  tenant: Tenant | null;
  caseResource: CaseResource | null;
  approval: SupportApproval | null;
  context: TrustedRequestContext | null;
};
```

### 12.2. Quyết định phát phiên

```ts
function authorizeImpersonationStart(f: StartFacts): Decision {
  const { actor, actorAuthSession: auth, target,
    targetMembership: member, tenant, caseResource: resource,
    approval: ap, context: c } = f;

  if (!c || c.action !== "impersonation:start" ||
      c.audience !== "case-api" ||
      !validTime(c.nowMs) ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      typeof c.targetUserId !== "string" || !c.targetUserId ||
      typeof c.caseId !== "string" || !c.caseId) {
    return outcome("DENY", "INVALID_START_CONTEXT");
  }
  if (!actor || actor.accountActive !== true ||
      actor.supportPermissionActive !== true ||
      typeof actor.id !== "string" || !actor.id ||
      c.verifiedActorId !== actor.id ||
      !validTime(actor.permissionExpiresAtMs) ||
      actor.permissionExpiresAtMs <= c.nowMs) {
    return outcome("DENY", "OPERATOR_NOT_AUTHORIZED");
  }
  if (!auth || auth.actorId !== actor.id ||
      auth.active !== true ||
      !validTime(auth.expiresAtMs) ||
      auth.expiresAtMs <= c.nowMs ||
      !recentMfa(auth.verifiedMfaAtMs, c.nowMs)) {
    return outcome("DENY", "VALID_OPERATOR_SESSION_AND_MFA_REQUIRED");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !target || target.accountActive !== true ||
      target.id !== c.targetUserId ||
      target.id === actor.id ||
      !member || member.active !== true ||
      member.subjectId !== target.id ||
      member.tenantId !== tenant.id ||
      !validTime(member.expiresAtMs) ||
      member.expiresAtMs <= c.nowMs) {
    return outcome("DENY", "TARGET_OR_TENANT_INVALID");
  }
  if (!resource || resource.id !== c.caseId ||
      !canTargetUseCase(target, resource, "case:read", tenant.id)) {
    return outcome("DENY", "TARGET_HAS_NO_CASE_ACCESS");
  }
  if (!ap || ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      typeof ap.id !== "string" || !ap.id ||
      ap.operatorId !== actor.id ||
      ap.targetUserId !== target.id ||
      ap.tenantId !== tenant.id ||
      ap.caseId !== resource.id ||
      typeof ap.ticketId !== "string" || !ap.ticketId ||
      !ap.approvedById || ap.approvedById === actor.id ||
      !validActionSet(ap.allowedActions) ||
      !ap.allowedActions.includes("case:read") ||
      !validTime(ap.version) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      ap.notBeforeMs > c.nowMs ||
      ap.expiresAtMs <= c.nowMs ||
      ap.expiresAtMs <= ap.notBeforeMs) {
    return outcome("DENY", "APPROVAL_NOT_VALID_NOW");
  }

  // Không mở rộng bằng requested duration trong body.
  // Các giới hạn đều do nguồn tin cậy cung cấp.
  const policyEnd = c.nowMs + MAX_SESSION_MS;
  if (!validTime(policyEnd)) {
    return outcome("DENY", "TIME_OVERFLOW");
  }
  const absoluteEndMs = Math.min(
    policyEnd,
    ap.expiresAtMs,
    auth.expiresAtMs,
    member.expiresAtMs,
    actor.permissionExpiresAtMs
  );
  if (absoluteEndMs <= c.nowMs) {
    return outcome("DENY", "NO_REMAINING_TIME");
  }
  return outcome("PERMIT", "MAY_START_SCOPED_SESSION", absoluteEndMs);
}
```

**Tại sao dùng `Math.min`?** Nếu approval đến 10:30, actor session đến 10:12 và policy TTL đến 10:18 thì **10:12** là hạn cuối. Ngay cả khi operator gửi `durationMinutes=480`, kết quả không được lớn hơn hạn này.

**Giới hạn mã ví dụ:** Đã kiểm tra approver khác actor theo quy tắc **separation of duties (SoD)**; sản phẩm thật còn cần kiểm tra approver có quyền duyệt loại ticket/tenant này. `ap.status==="approved"` chỉ đáng tin khi record được tạo/kiểm soát bởi PAP/workflow có thẩm quyền. Nếu có thời hạn riêng cho support role hoặc điều kiện thiết bị/địa điểm, phải đưa chúng vào `StartFacts`/PDP.

## 13. PDP mỗi request: absolute, idle, token và scope

### 13.1. Facts cho lần sử dụng

```ts
type UseFacts = {
  actor: SupportActor | null;
  actorAuthSession: ActorAuthSession | null;
  target: TargetUser | null;
  targetMembership: TargetMembership | null;
  tenant: Tenant | null;
  caseResource: CaseResource | null;
  approval: SupportApproval | null;
  session: ImpersonationSession | null;
  token: VerifiedTokenProof | null; // Đã verify chữ ký/issuer/aud.
  context: TrustedRequestContext | null;
};
```

### 13.2. Quyết định sử dụng phiên

```ts
function authorizeImpersonationUse(f: UseFacts): Decision {
  const { actor, actorAuthSession: auth, target,
    targetMembership: member, tenant,
    caseResource: resource, approval: ap,
    session: s, token: t, context: c } = f;

  if (!c || !validTime(c.nowMs) ||
      !isAllowedAction(c.action) ||
      c.audience !== "case-api" ||
      typeof c.tenantId !== "string" || !c.tenantId) {
    return outcome("DENY", "UNSUPPORTED_ACTION_OR_CONTEXT");
  }
  if (!s || s.status !== "active" ||
      typeof s.id !== "string" || !s.id ||
      s.actorId !== c.verifiedActorId ||
      s.tenantId !== c.tenantId ||
      s.targetUserId !== c.targetUserId ||
      s.caseId !== c.caseId ||
      s.audience !== c.audience ||
      !validActionSet(s.allowedActions) ||
      !s.allowedActions.includes(c.action) ||
      !validTime(s.securityEpoch)) {
    return outcome("DENY", "SESSION_OR_SCOPE_INVALID");
  }
  if (!validTime(s.startedAtMs) ||
      !validTime(s.absoluteEndMs) ||
      !validTime(s.lastActivityAtMs) ||
      s.startedAtMs > c.nowMs ||
      s.absoluteEndMs <= c.nowMs ||
      s.absoluteEndMs <= s.startedAtMs ||
      s.absoluteEndMs - s.startedAtMs > MAX_SESSION_MS ||
      s.lastActivityAtMs < s.startedAtMs ||
      s.lastActivityAtMs > c.nowMs ||
      c.nowMs - s.lastActivityAtMs >= MAX_IDLE_MS) {
    return outcome("DENY", "ABSOLUTE_OR_IDLE_TIMEOUT");
  }
  if (!t || t.tokenType !== "impersonation-access" ||
      t.sessionId !== s.id ||
      t.actorId !== s.actorId ||
      t.targetUserId !== s.targetUserId ||
      t.tenantId !== s.tenantId ||
      t.audience !== s.audience ||
      t.securityEpoch !== s.securityEpoch ||
      !validTime(t.issuedAtMs) ||
      !validTime(t.expiresAtMs) ||
      t.issuedAtMs < s.startedAtMs ||
      t.issuedAtMs > c.nowMs ||
      t.expiresAtMs <= c.nowMs ||
      t.expiresAtMs <= t.issuedAtMs ||
      t.expiresAtMs - t.issuedAtMs > MAX_TOKEN_MS ||
      t.expiresAtMs > s.absoluteEndMs) {
    return outcome("DENY", "TOKEN_INVALID_OR_EXPIRED");
  }
  if (!actor || actor.accountActive !== true ||
      actor.supportPermissionActive !== true ||
      actor.id !== s.actorId ||
      !validTime(actor.permissionExpiresAtMs) ||
      actor.permissionExpiresAtMs <= c.nowMs ||
      !auth || auth.actorId !== actor.id ||
      auth.active !== true ||
      !validTime(auth.expiresAtMs) ||
      auth.expiresAtMs <= c.nowMs) {
    return outcome("DENY", "OPERATOR_AUTHORITY_EXPIRED");
  }
  if (!tenant || tenant.id !== s.tenantId ||
      tenant.status !== "active" ||
      !target || target.accountActive !== true ||
      target.id !== s.targetUserId ||
      !member || member.active !== true ||
      member.subjectId !== target.id ||
      member.tenantId !== tenant.id ||
      !validTime(member.expiresAtMs) ||
      member.expiresAtMs <= c.nowMs ||
      !resource || resource.id !== s.caseId ||
      !canTargetUseCase(target, resource, c.action, tenant.id)) {
    return outcome("DENY", "TARGET_OR_OBJECT_ACCESS_LOST");
  }
  if (!ap || ap.id !== s.approvalId ||
      ap.version !== s.approvalVersion ||
      ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      ap.operatorId !== actor.id ||
      ap.targetUserId !== target.id ||
      ap.tenantId !== tenant.id ||
      ap.caseId !== resource.id ||
      !validActionSet(ap.allowedActions) ||
      !ap.allowedActions.includes(c.action) ||
      !s.allowedActions.every(a => ap.allowedActions.includes(a)) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      c.nowMs < ap.notBeforeMs ||
      c.nowMs >= ap.expiresAtMs) {
    return outcome("DENY", "APPROVAL_OR_TICKET_NOT_VALID");
  }
  return outcome("PERMIT", "SCOPED_IMPERSONATION_USE_ALLOWED");
}
```

**Diễn giải:** `token` đã được **PEP xác minh cryptographic**; `t.expiresAtMs` trong code là timestamp **đã xác minh**, không lấy từ JWT chưa kiểm chữ ký. PDP xác nhận token, server-side session và approval gắn cùng actor – target – tenant – case – audience – security epoch; kiểm tra thời gian **tại từng request**; đồng thời đánh giá quyền hiện hành của actor và target trên C42.

**MFA ở lần dùng:** Ví dụ yêu cầu MFA gần đây **khi bắt đầu**, nhưng không bắt operator phải làm MFA lại trước mỗi request. Điều kiện này phù hợp session ngắn tối đa 15 phút và actorAuth đang active. Nếu một action nhạy cảm cần step-up mới, policy phải kiểm tra `verifiedMfaAtMs` tại action đó; tuyệt đối không suy từ việc `impersonation:start` từng `PERMIT`.

**Ranh giới bảo đảm:** PDP thuần túy đánh giá một snapshot. Để tránh revoke hoặc idle timeout xảy ra **sau PDP nhưng trước khi dữ liệu được trả/ghi**, PEP/data access phải có guard giao dịch, version/epoch và điểm hiệu lực đã được thiết kế. Không tuyên bố code thuần ở trên đã giải quyết mọi race.

## 14. PEP bắt đầu phiên: chỉ sau quyết định `PERMIT`

Ví dụ API:

```http
POST /tenants/North/support/impersonations
Authorization: Bearer <verified-operator-session>
Content-Type: application/json

{"targetUserId":"user:lan","caseId":"C42","approvalId":"ap-17"}
```

Client **không** được gửi `actorId`, `isSupportAdmin`, `expiresAt`, `idleTimeout`, `allowedActions`, `approvalStatus` hoặc `mfaVerifiedAt` để thay thế nguồn sự thật.

```ts
// PSEUDOCODE: session, ID, HTTP, DB và token API cần hiện thực thật.
async function startImpersonationHandler(request) {
  const operatorSession = await verifyOperatorSession(request);
  if (!operatorSession) return http(401);

  const path = parseSupportTenantPathStrict(request.params);
  const input = parseStartImpersonationBodyStrict(request.body);
  if (!path.ok || !input.ok) return http(422);
  const { tenantId } = path.value;
  const { targetUserId, caseId, approvalId } = input.value;
  const action = "impersonation:start";
  const nowMs = trustedServerNowMs();

  let actor: SupportActor | null;
  let actorAuthSession: ActorAuthSession | null;
  let target: TargetUser | null;
  let targetMembership: TargetMembership | null;
  let tenant: Tenant | null;
  let caseResource: CaseResource | null;
  let approval: SupportApproval | null;

  try {
    actor = await pip.loadSupportActor(operatorSession.subjectId);
    actorAuthSession = await pip.loadVerifiedOperatorAuthSession(
      operatorSession.sessionId
    );
    target = await pip.loadTargetUser(targetUserId);
    targetMembership = await pip.loadTargetMembership(
      targetUserId, tenantId
    );
    tenant = await db.tenants.findById(tenantId);
    caseResource = await db.cases.findFirst({
      where: { id: caseId, tenantId },
    });
    approval = await approvalStore.loadById({
      id: approvalId, tenantId,
    });
  } catch {
    auditSecurityDependencyFailure({
      operatorId: operatorSession.subjectId, action,
    });
    return http(503);
  }

  const facts: StartFacts = {
    actor, actorAuthSession, target, targetMembership,
    tenant, caseResource, approval,
    context: {
      verifiedActorId: operatorSession.subjectId,
      tenantId, targetUserId, caseId, action,
      audience: "case-api", nowMs,
    },
  };

  let policy: Decision;
  try {
    policy = authorizeImpersonationStart(facts);
  } catch {
    return http(503); // PDP exception không tạo session.
  }
  if (policy.effect !== "PERMIT" ||
      !validTime(policy.absoluteEndMs)) {
    auditImpersonationAttemptDenied({
      operatorId: operatorSession.subjectId,
      tenantId, targetUserId, caseId,
      reason: policy.reason,
    });
    return http(403);
  }

  // Session issuance và audit/outbox nằm cùng transaction.
  // Helper revalidate approval/membership/ticket/resource/clock
  // khi commit, giới hạn session đồng thời và chống retry trùng.
  let created;
  try {
    created = await createImpersonationSessionTransactionally({
      actorId: operatorSession.subjectId,
      targetUserId, tenantId, caseId,
      approvalId,
      expectedApprovalVersion: approval!.version,
      expectedCaseVersion: caseResource!.version,
      allowedActions: approval!.allowedActions,
      audience: "case-api",
      startedAtMs: nowMs,
      absoluteEndMs: policy.absoluteEndMs,
      lastActivityAtMs: nowMs,
      securityEpoch: 1,
      status: "active",
      policyVersion: policy.policyVersion,
      requestId: trustedRequestId(request),
    });
  } catch (error) {
    auditImpersonationIssueFailureSafely(error);
    return safeImpersonationStartError(error);
  }

  // Chỉ phát access token khi session đã commit.
  // Exp không thể vượt session deadline hoặc MAX_TOKEN_MS.
  try {
    const tokenExpiryMs = Math.min(
      trustedServerNowMs() + MAX_TOKEN_MS,
      created.absoluteEndMs
    );
    if (tokenExpiryMs <= trustedServerNowMs()) {
      throw new Error("SESSION_ALREADY_EXPIRED");
    }
    const accessToken = await issueBoundImpersonationAccessToken({
      sessionId: created.id,
      actorId: created.actorId,
      targetUserId: created.targetUserId,
      tenantId: created.tenantId,
      audience: "case-api",
      tokenType: "impersonation-access",
      securityEpoch: created.securityEpoch,
      expiresAtMs: tokenExpiryMs,
    });
    return http(201, {
      sessionId: created.id,
      expiresAtMs: created.absoluteEndMs,
      accessToken, // Gửi bằng kênh an toàn, chống lộ log/cache.
    });
  } catch (error) {
    // Tạo token thất bại sau commit: phải cố gắng revoke session
    // và cảnh báo nếu revoke cũng lỗi. Không trả 201 giả.
    await revokeUnusableSessionAndAlert(created.id, error);
    return http(503);
  }
}
```

**Điều phải hiện thực thật:**

- `createImpersonationSessionTransactionally` cần **khóa hoặc revalidate** approval, ticket, support permission, actor/target status, case ownership/ACL và giờ lúc commit theo hợp đồng nhất quán; không tin snapshot PDP cũ để tạo session sau khi ticket bị đóng.
- `absoluteEndMs` lưu lúc tạo **không được tăng** trong quá trình refresh token, activity update, retry hoặc đổi approval. Nếu cần phiên mới, chạy lại toàn bộ quy trình `start`.
- Khi thời điểm commit đã trễ hơn `nowMs` ban đầu, helper phải **tính lại giới hạn tối đa từ giờ commit** và không cấp session lâu hơn policy; nếu hạn đã qua, rollback.
- Event `impersonation.started` và outbox chỉ được phát khi transaction ghi session thực sự commit. Token issue lỗi sau commit là trường hợp cần **revoke/cảnh báo** riêng, không bịa event `start failed trước commit`.
- API có thể dùng secure cookie hoặc token gửi trong kênh TLS và client storage an toàn tùy kiến trúc; không đưa token vào URL, log, analytics, referrer hoặc cross-origin web storage thiếu kiểm soát.

## 15. PEP mỗi request: token và session cùng được kiểm tra

Một request khi impersonate:

```http
GET /tenants/North/cases/C42
Authorization: Bearer <verified-impersonation-access-token>
```

PEP không thay actor bằng Lan rồi gọi API với quyền rộng. Nó **giữ hai danh tính** trong context nội bộ, xác minh session và sử dụng đúng action của route.

```ts
// PSEUDOCODE: helper validate token, transaction và projection là API minh họa.
async function readCaseWithImpersonation(request) {
  const proof = await verifyBoundImpersonationToken(request);
  // Verify issuer, alg, signature, aud, token type, exp, nbf.
  if (!proof) return http(401);

  const path = parseTenantCasePathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, caseId } = path.value;

  let s: ImpersonationSession | null;
  let ap: SupportApproval | null;
  let actor: SupportActor | null;
  let auth: ActorAuthSession | null;
  let target: TargetUser | null;
  let member: TargetMembership | null;
  let tenant: Tenant | null;
  let resource: CaseResource | null;

  try {
    s = await sessionStore.loadById(proof.sessionId);
    if (!s) return http(401);
    ap = await approvalStore.loadById({
      id: s.approvalId, tenantId: s.tenantId,
    });
    actor = await pip.loadSupportActor(s.actorId);
    auth = await pip.loadVerifiedOperatorAuthSessionByBinding(s.id);
    target = await pip.loadTargetUser(s.targetUserId);
    member = await pip.loadTargetMembership(
      s.targetUserId, s.tenantId
    );
    tenant = await db.tenants.findById(s.tenantId);
    resource = await db.cases.findFirst({
      where: { id: caseId, tenantId },
    });
  } catch {
    return http(503); // Thiếu facts: fail closed.
  }

  const facts: UseFacts = {
    actor, actorAuthSession: auth,
    target, targetMembership: member,
    tenant, caseResource: resource, approval: ap,
    session: s, token: proof,
    context: {
      verifiedActorId: proof.actorId,
      tenantId, targetUserId: proof.targetUserId,
      caseId,
      action: "case:read", // Route xác định.
      audience: "case-api",
      nowMs: trustedServerNowMs(),
    },
  };

  let policy: Decision;
  try {
    policy = authorizeImpersonationUse(facts);
  } catch {
    return http(503);
  }
  if (policy.effect !== "PERMIT") {
    auditImpersonationDeniedSafely({
      sessionId: proof.sessionId,
      actorId: proof.actorId, targetUserId: proof.targetUserId,
      tenantId, caseId, reason: policy.reason,
    });
    return http(403);
  }

  try {
    // Guard atomically kiểm tra session ACTIVE, absolute/idle
    // deadline, securityEpoch, approval và target object/version.
    // Chỉ update activity khi request được chấp nhận.
    return await readAuthorizedCaseProjectionAndTouchActivity({
      sessionId: s!.id,
      actorId: proof.actorId, targetId: proof.targetUserId,
      tenantId, caseId,
      approvalId: s!.approvalId,
      approvalVersion: s!.approvalVersion,
      securityEpoch: s!.securityEpoch,
      expectedCaseVersion: resource!.version,
      fields: ["id", "title", "summary"],
      maxIdleMs: MAX_IDLE_MS,
    });
  } catch (error) {
    return safeImpersonationReadError(error); // 403/404/409/503.
  }
}
```

**Quan trọng:** Helper `readAuthorizedCaseProjectionAndTouchActivity` là **hợp đồng an toàn cần hiện thực**, không phải một câu lệnh DB đơn giản. Nó cần recheck session epoch/status/time tại điểm đọc, ACL/field scope, approval/ticket và điều kiện revoke theo consistency contract, không cập nhật `lastActivityAtMs` trước khi biết request được phép. Nếu cache/read model eventual consistency, phải công bố giới hạn thu hồi và xử lý phù hợp độ nhạy dữ liệu.

**Activity semantics:** Chỉ request **thực sự hợp lệ** nên được tính là hoạt động mới; nếu request `PERMIT` nhưng data read thất bại trước khi phản hồi, có thể chọn không touch để policy idle nghiêm ngặt hơn. Quyết định nên được quy định nhất quán và kiểm thử.

## 16. Stop, revoke và idle enforcement ở mức DB

Kết thúc phiên có thể do:

| Nguyên nhân | Actor/event | Hành vi |
| --- | --- | --- |
| Operator chủ động “Stop impersonating” | Mai | Chuyển active → ended, audit, invalidate token |
| TTL tuyệt đối hết | Chính sách/worker expiration | Không request nào còn `PERMIT` từ deadline |
| Idle timeout hết | Check mỗi request hoặc cleanup job | Không cho resume chỉ bằng thao tác mới |
| Approval/ticket bị thu hồi | Approver/workflow | Revoke hoặc điều kiện `use` fail closed ngay theo hiệu lực |
| Operator mất support role/khóa account | IAM/PIP | Không cho tiếp tục, dù token còn hạn |
| Target bị disable/mất membership | Identity store | Không cho impersonate target không còn hợp lệ |
| Admin bảo mật force-revoke | Security officer có permission | Bump epoch, audit và phát invalidation |
| Suspicious activity/risk threshold | Detection/control workflow | Thu hồi phiên và yêu cầu operator xác thực lại |

Một endpoint dừng:

```ts
// PSEUDOCODE: chỉ operator sở hữu phiên hoặc security officer
// có permission riêng mới được end/revoke.
async function endImpersonationSession(request) {
  const operator = await verifyOriginalOperatorIdentity(request);
  if (!operator) return http(401);
  const path = parseSessionIdStrict(request.params);
  if (!path.ok) return http(422);

  try {
    await sessionStore.endTransactionally({
      sessionId: path.value.sessionId,
      verifiedActorId: operator.subjectId,
      action: "impersonation:end",
      // Helper kiểm tra đúng actor hoặc explicit admin revoke
      // permission; CAS status active, securityEpoch++, audit
      // và outbox trong cùng transaction.
    });
    return http(204);
  } catch (error) {
    return safeSessionEndError(error);
  }
}
```

**Không** dùng `sessionId` như capability để người dùng khác kết thúc hoặc kéo dài session. Đường force-revoke có action `impersonation:revoke` riêng, cần quyền security admin/JIT và audit.

### SQL minh họa thời gian và update trạng thái

```sql
-- Các timestamp là nguồn server/DB, ví dụ kiểu epoch-ms đã chuẩn hóa.
-- Query đã qua authentication; đây chưa phải toàn bộ PDP.
SELECT id, actor_id, target_user_id, tenant_id,
       status, started_at_ms, absolute_end_ms,
       last_activity_at_ms, security_epoch
FROM impersonation_sessions
WHERE id = :session_id
  AND tenant_id = :authorized_tenant_id;

-- CAS update activity chỉ khi session còn hiệu lực.
UPDATE impersonation_sessions
SET last_activity_at_ms = GREATEST(
  last_activity_at_ms, :trusted_now_ms
)
WHERE id = :session_id
  AND tenant_id = :authorized_tenant_id
  AND actor_id = :verified_actor_id
  AND status = 'active'
  AND security_epoch = :verified_security_epoch
  AND started_at_ms <= :trusted_now_ms
  AND absolute_end_ms > :trusted_now_ms
  AND last_activity_at_ms <= :trusted_now_ms
  AND :trusted_now_ms - last_activity_at_ms < :max_idle_ms
RETURNING id, last_activity_at_ms;
```

**SQL chỉ minh họa guard trên session**, không tự kiểm tra approval, IAM hay quyền case. Thực hiện đọc dữ liệu nhạy cảm và cập nhật activity theo một giao thức bảo đảm không xuất dữ liệu sau revoke có hiệu lực. Với write operation, cần transaction/cas trên resource nữa. Nếu update trả **0 dòng**, không tiếp tục như thể phiên còn active.

**Không kéo dài tuyệt đối:** SQL chỉ thay `last_activity_at_ms`; `absolute_end_ms` **không** đổi. Revoke nên thực hiện `UPDATE ... WHERE status='active'`, tăng `security_epoch` và ghi audit/outbox cùng transaction. Access token cũ có epoch không khớp phải bị từ chối.

## 17. Token expiry, refresh và session fixation

Một token đại diện impersonation nên có các thuộc tính đã ký/xác minh:

```json
{
  "typ": "impersonation-access",
  "aud": "case-api",
  "sessionId": "imp-s17",
  "actorId": "user:mai",
  "targetUserId": "user:lan",
  "tenantId": "North",
  "securityEpoch": 1,
  "iat": 1795860000,
  "exp": 1795860120
}
```

Đây là **ví dụ payload mô phỏng**; `iat`/`exp` là giây epoch theo kiểu JWT, cần được server verify và chuyển sang mili-giây cẩn thận. Trong sản phẩm thật, `jti`, `iss`, binding thiết bị hoặc token sender-constraining có thể phù hợp theo threat model. Một JWT payload có các trường trông hợp lệ vẫn **không** có quyền nếu chữ ký/issuer/audience/type không được xác minh.

### Refresh có được phép không?

Một thiết kế chấp nhận **access token rotation/renewal** trong phiên còn hiệu lực, nhưng chỉ khi:

1. Caller là **operator thật** đã xác minh và có quyền sử dụng phiên.
2. Session server `active`, chưa absolute/idle expired, approval/ticket và quyền actor/target còn hợp lệ.
3. Thời hạn token mới **không vượt** `min(now + 2m, session.absoluteEndMs)`.
4. Không tạo refresh token sống lâu tùy ý, không thay actor/target/tenant/case/audience.
5. Renewal không kéo dài `absoluteEndMs` và không được “khôi phục” phiên đã `ended/revoked/expired`.
6. Audit token issuance/refresh và hạn chế số lần/rate theo rủi ro.

**Không gia hạn trượt vô hạn:** Một thiết kế sai đặt lại `absoluteEndMs = now + 15m` mỗi lần token refresh. Khi đó operator có thể để tab mở mãi, phá yêu cầu giới hạn thời gian.

### Session fixation và token theft

Không cho client tự chọn session ID; sinh ID có độ ngẫu nhiên cao, bind identity/audience, quản lý cookie `Secure/HttpOnly/SameSite` nếu dùng cookie, chống CSRF phù hợp, ngăn XSS và token lộ trong URL/log. TTL ngắn giảm thời gian token bị đánh cắp có thể sử dụng, nhưng **không** thay thế bảo vệ lưu trữ, sender binding, replay detection và revoke.

## 18. Concurrency, TOCTOU và multi-node clock

Một phiên có thể vượt deadline nếu hệ thống chỉ check ở đầu request:

```mermaid
sequenceDiagram
    actor M as Mai / Operator
    participant API as API / PEP
    participant PDP as PDP
    participant S as Session + Approval DB
    participant CASE as Case DB
    participant ADM as Security / Approver
    M->>API: GET C42 lúc 10:11:59
    API->>S: Load session S17 active
    API->>PDP: Check TTL, scope, actor/target
    PDP-->>API: PERMIT snapshot
    ADM->>S: Revoke S17 lúc 10:12:00
    S-->>ADM: Revoke committed, epoch tăng
    API->>CASE: Read C42 lúc 10:12:01
    Note over API,CASE: Cần guard tại điểm đọc/ghi/publish
    CASE-->>API: Chỉ được trả nếu consistency contract còn cho phép
```

**TOCTOU**: time-of-check khác time-of-use. Giải pháp tùy kiến trúc:

- Với request ngắn, revalidate session/approval epoch gần điểm truy vấn và trước khi serialize, hoặc đặt trong transaction có consistency bảo đảm.
- Với write, conditional update gồm tenant/object/version, session authorization epoch và chính sách commit.
- Với stream dài, chia nhỏ theo batch, kiểm tra lại trước mỗi batch hoặc thiết lập lease ngắn có thể thu hồi; không mặc định một `PERMIT` cho stream hàng giờ.
- Với nhiều node, chọn **authoritative time source**, đồng bộ đồng hồ và bảo đảm dịch vụ sử dụng cùng semantics; **không** coi timestamp từ client/queue là nguồn quyết định.
- Khi một dependency bắt buộc timeout, xử lý `INDETERMINATE` thành **không PERMIT**, trả lỗi/retry có kiểm soát.

**Cửa sổ race không thể “sửa” chỉ bằng một phép so sánh `now < exp` trong code.** Cần mô tả rõ điểm hiệu lực của revoke, isolation level, cache freshness và các tuyến dữ liệu ngoài DB transaction.

## 19. Background job, long-running task và impersonation TTL

Một support operator có thể bấm “Export case for debugging” rồi worker thực hiện vài phút sau. Đây là một rủi ro lớn:

1. **API enqueue** phải kiểm tra support/impersonation quyền với action thực, không chỉ quyền `jobs:create`.
2. **Job record** do server tạo lưu actor Mai, target Lan, tenant North, case C42, action, approval/session IDs, TTL, field/row scope và request provenance.
3. **Worker workload identity** cần permission riêng, nhưng không được dùng quyền service account để bỏ qua giới hạn của impersonation session.
4. **Khi execute**, revalidate session/approval/actor/target/resource **theo hợp đồng hiệu lực**; nếu phiên đã hết hạn thì không thực hiện hành động đặc quyền chỉ vì job được enqueue trước đó.
5. Nếu business cho phép tiếp tục job sau khi UI session kết thúc, đó phải là **ủy quyền công việc nền riêng** có scope/TTL và approval hợp lệ, không ngầm biến session impersonation thành grant vô hạn.
6. File kết quả hoặc download endpoint phải có authorization và thời hạn riêng, không public theo `jobId`.

```text
10:03  Mai enqueue job J17
10:05  Queue chưa chạy, session còn active
10:10  Idle timeout vì không có activity hợp lệ
10:12  Worker nhận J17

Nếu J17 chỉ dựa vào impersonation S17:
  -> DENY execution (session đã idle-expired).

Nếu J17 có một delegated job authorization tách biệt:
  -> đánh giá policy/TTL của grant job riêng; không mặc nhiên PERMIT.
```

**Heartbeat mù không được tự kéo dài quyền.** Nếu worker gửi ping để giữ session hỗ trợ active dù operator đã rời máy, đó là một dạng bypass idle timeout. Hoạt động nền phải dùng ủy quyền/lease riêng nếu được phép.

## 20. Audit và giám sát vòng đời thời gian

Một phiên impersonation phải **truy nguyên được** và **phân biệt actor với target**:

| Trường audit | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `eventType` | `impersonation.started/used/ended/expired/revoked` | Loại transition |
| `actorId` | `user:mai` | Ai thực hiện thực tế |
| `targetUserId` | `user:lan` | Ngữ cảnh người dùng mục tiêu |
| `tenantId` / `resourceId` | North / C42 | Phạm vi đã duyệt |
| `sessionId` / `approvalId` / `ticketId` | S17 / ap-17 / T17 | Truy nguyên nguồn cấp |
| `approvedById` | `user:lead` | Người phê duyệt |
| `action` / `audience` | `case:read` / `case-api` | Hành động/service thực |
| `startedAtMs` / `absoluteEndMs` | UTC server | Hạn phiên tuyệt đối |
| `lastActivityAtMs` / `idleTimeoutMs` | UTC và 5 phút | Vì sao phiên hết hạn sớm |
| `decision` / `reason` | `DENY: ABSOLUTE_OR_IDLE_TIMEOUT` | Chẩn đoán authorization |
| `policyVersion` / `securityEpoch` | v1 / 2 | Ràng buộc policy và thu hồi |
| `requestId` / `traceId` / `jobId` | Correlation IDs | Nối API, worker, DB |
| `executionOutcome` | `case-summary-returned` / `blocked` | Kết quả **thực**, khác `PERMIT` |

Ví dụ audit cho lần bị chặn sau idle timeout:

```json
{
  "eventType": "impersonation.request.denied",
  "sessionId": "imp-s17",
  "actorId": "user:mai",
  "targetUserId": "user:lan",
  "tenantId": "North",
  "resourceType": "case",
  "resourceId": "C42",
  "action": "case:read",
  "approvalId": "ap-17",
  "decision": "DENY",
  "reason": "ABSOLUTE_OR_IDLE_TIMEOUT",
  "policyVersion": "support-impersonation-time-v1",
  "executionOutcome": "blocked",
  "requestId": "req-42"
}
```

**Không ghi** raw access token, refresh token, session cookie, MFA secret, approval signing token, nội dung case hoặc dữ liệu cá nhân không phục vụ kiểm toán. Audit read/export cũng cần permission theo tenant/field; không để support operator xem log của người khác hoặc tự xóa bằng chứng hành động của mình.

### Sự kiện nên theo dõi

- Phiên bắt đầu, bị từ chối lúc bắt đầu, thực sự được sử dụng, dừng, hết absolute TTL, hết idle timeout, bị revoke.
- Request sau expiry, token refresh liên tục gần deadline, thử dùng session ở tenant/case khác.
- Approval bị hủy hoặc ticket đóng nhưng phiên vẫn cố truy cập.
- Nhiều session đồng thời cùng operator–target hoặc nhiều target trong thời gian ngắn.
- Worker thực thi sau expiry, token được dùng ở audience không đúng, PIP/PDP timeout.
- Chênh lệch timestamp bất thường giữa node, clock skew vượt ngưỡng, audit/outbox backlog.

**Audit của `PERMIT` không phải audit của thành công nghiệp vụ.** Nếu PDP cho phép nhưng DB read thất bại, `executionOutcome` phải phản ánh thất bại, không ghi “Lan đã đọc case” như một hành động hoàn tất. Các event quan trọng như `started`/`revoked` nên liên kết với transaction/outbox hoặc có cơ chế bảo đảm tính nhất quán.

## 21. Chống bypass thời gian: anti-pattern và phản ví dụ

| Anti-pattern | Sai ở đâu? | Hướng sửa |
| --- | --- | --- |
| `expiresAt` do client gửi | Client tự chọn năm 2099 | Server tính `min(policy, approval, auth, membership)` |
| Chỉ hiển thị countdown ở frontend | Backend vẫn nhận token hết hạn | Kiểm tra server-side trên **mọi request** |
| `if (user.isSupport) allow` | Support role không giới hạn tenant/target/action/time | Require approval + session + resource scope |
| Tái sử dụng session cũ bằng đổi `targetUserId` | Target-switch privilege escalation | Session bind immutable actor/target/tenant/case |
| Refresh `absoluteEndMs = now + 15m` | Sliding absolute timeout thành vô hạn | Hạn tuyệt đối bất biến |
| Token TTL 2 phút nhưng refresh token tồn tại 1 tháng | Nối dài quyền trái policy | Renew chỉ trong session active trước absolute/idle deadline |
| JWT `exp` hợp lệ nên bỏ qua approval | Approval revoked/ticket closed vẫn chạy | Check server session/approval/revoke epoch |
| Dựa vào `Date.now()` của browser | Client sửa đồng hồ | Trusted server/DB time |
| Dùng JWT exp theo giây so với millisecond không đổi đơn vị | Token hết hạn nhưng bị coi còn hạn | Normalize units, boundary tests |
| `now <= expiresAt` | Cho phép đúng tại deadline | Dùng `now < expiresAt` |
| Heartbeat/polling refresh idle deadline | Operator bỏ máy mà session vẫn sống | Chỉ hoạt động hợp lệ làm mới, không heartbeat mù |
| 401/403 cũng update `lastActivityAt` | Attacker giữ session bằng request thất bại | Touch activity **sau** authorization |
| Session idle-expired rồi “wake up” bằng refresh | Hồi sinh quyền đã chết | Deny, bắt đầu phiên mới sau phê duyệt |
| Allow 5 phút clock skew cho mọi session | Lạm dụng leeway thành TTL cộng thêm | Skew bounded cho token verifier, không nới session deadline |
| Revoke chỉ gửi event, không đổi trạng thái authoritative | Queue chậm làm quyền tiếp tục | DB/session epoch là nguồn sự thật |
| Redis cache `PERMIT` không có tenant/epoch/time | Reuse quyết định stale | Scoped key + TTL/invalidation + per-request guards |
| Admin tự impersonate mà không có approval | JIT/SoD bị bỏ qua | Approval workflow, MFA và audit riêng |
| Worker queue chạy với service role toàn quyền | Confused deputy, kéo dài session | Check job OBO + scope/time tại execute |
| Bypass REST middleware qua GraphQL/gRPC | Đường khác không check TTL | PEP trong service/handler chung |
| Comment được ghi như target tự làm | Mạo danh và mất provenance | Actor+target attribution và audit tường minh |
| Session expired nhưng file export vẫn public | Data exfiltration sau deadline | Download authorization, TTL và scope riêng |
| PIP timeout → dùng cached “isSupportAdmin” | Fail open khi quyền không xác minh được | Không PERMIT nếu thiếu facts quan trọng |

### Cách trả lỗi

| Tình huống | Phản hồi phù hợp |
| --- | --- |
| Không có actor/token xác thực | `401`, không cho impersonate |
| Input id/timestamp/body không hợp lệ | `400`/`422` |
| Approval hoặc permission không đủ | `403` (hoặc `404` để tránh tiết lộ tài nguyên) |
| Session/token đã hết hạn | `401`/`403` theo hợp đồng, không gia hạn ngầm |
| Tenant/case không tồn tại hoặc sai scope | `404` hoặc deny theo policy chống enumeration |
| Version/epoch thay đổi trong lúc thực thi | Conflict/re-evaluate; không trả dữ liệu trái quyền |
| PIP/PDP hoặc clock authoritative không khả dụng | `503`/lỗi an toàn, **không fail open** |

Không trả error body chứa approval nội bộ, thông tin case ngoài tenant, session token hoặc lý do chi tiết có thể hỗ trợ dò cấu trúc phân quyền. Lý do kỹ thuật đầy đủ nên nằm trong audit bảo vệ.

## 22. Ma trận kiểm thử “Giới hạn thời gian”

**Fixture:** Mai là support operator active, có `impersonation:start` đến 10:40 UTC, MFA thành công lúc 10:01, phiên đăng nhập gốc hết hạn 10:12. Approval `ap-17` do lead khác Mai phê duyệt, mở từ 10:00 tới 10:30, ticket T17 open, chỉ user Lan/tenant North/case C42, action `case:read, case:comment`. Lan active và có membership North đến 10:25, có quyền đọc/comment C42. Impersonation session S17 bắt đầu 10:03, hạn **absoluteEnd=10:12**, idle timeout **5 phút**, token ngắn tối đa **2 phút**. Trừ khi mỗi ca thay đổi riêng, mọi principal và resource đều hợp lệ, đồng hồ là server UTC.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Mai start lúc 10:03, approval và MFA hợp lệ | Có thể `PERMIT`; session end không muộn hơn 10:12 |
| 2 | Mai request đọc C42 lúc 10:04, token còn hạn và hoạt động mới nhất 10:03 | `PERMIT` nếu toàn bộ scope/permission đúng |
| 3 | Request đúng tại 10:12:00 | `DENY` do absolute expiry |
| 4 | Request lúc 10:12:01 | `DENY`; không tự kéo dài |
| 5 | Last activity 10:05, không request đến 10:10:00 | `DENY` do idle timeout |
| 6 | Last activity 10:05, request hợp lệ lúc 10:09:59 | Có thể `PERMIT`, chỉ cập nhật lastActivity |
| 7 | Mai thao tác liên tục đến 10:12 | Vẫn `DENY` từ absoluteEnd |
| 8 | Approval `notBefore=10:00`, Mai xin start 09:59:59 | `DENY`, không dùng sớm |
| 9 | Approval expires đúng 10:30, xin start 10:30 | `DENY` |
| 10 | Operator auth session sắp hết lúc 10:04 | Session start 10:03 chỉ có end tối đa 10:04 |
| 11 | Membership Lan hết lúc 10:06 | End không muộn hơn 10:06 |
| 12 | Support permission Mai hết lúc 10:05 | End không muộn hơn 10:05 |
| 13 | Body gửi `durationMinutes=480` | Parser reject/ignore; không vượt 15 phút |
| 14 | Body `expiresAt=2099-01-01` | Không sử dụng expiry client khai |
| 15 | Body `mfaVerified=true` nhưng IdP không ghi MFA | `DENY` |
| 16 | MFA Mai cũ 10 phút lúc start | `DENY` theo điều kiện MFA trong 5 phút |
| 17 | MFA timestamp ở tương lai | `DENY` |
| 18 | Actor account Mai bị khóa | `DENY` start/use |
| 19 | Role support Mai bị thu hồi sau start | `DENY` use dù token chưa hết |
| 20 | Operator auth session bị logout/revoked | `DENY` use theo policy |
| 21 | Lan bị disable sau start | `DENY` use |
| 22 | Lan mất membership North | `DENY` use |
| 23 | Case C42 chuyển tenant sang South | `DENY`, không lộ cross-tenant |
| 24 | Mai đổi path từ C42 thành C99 | `DENY` nếu session chỉ bind C42 |
| 25 | Mai đổi path North thành South | `DENY` dù operator có support role |
| 26 | Mai đổi `targetUserId=Hòa` trong token/body | Không đổi target; signature/session binding chặn |
| 27 | User khác biết `sessionId=imp-s17` | Không được impersonate chỉ bằng ID |
| 28 | Mai dùng impersonation token ở `admin-api` | `DENY` do audience |
| 29 | Token type là normal user token, không phải impersonation | Không đi qua route impersonation |
| 30 | Token `exp` ở quá khứ | `DENY` dù session DB còn active |
| 31 | Token `exp` sau session.absoluteEnd | `DENY` |
| 32 | Token có TTL 30 phút, policy chỉ 2 phút | `DENY` |
| 33 | JWT chưa verify chữ ký nhưng claims có vẻ đúng | Không được chuyển vào PDP như facts tin cậy |
| 34 | Timestamp JWT giây bị hiểu là mili-giây hoặc ngược lại | Test phát hiện, không chấp nhận token hết hạn |
| 35 | Node clock lệch 3 phút, config leeway 5 phút | Không được cộng 5 phút vào session absolute TTL |
| 36 | Approval `status=revoked` sau start | `DENY` use |
| 37 | Ticket T17 đóng trước khi session hết TTL | `DENY` use |
| 38 | Approval version tăng/re-scope khi session còn active | `DENY` nếu binding version cũ |
| 39 | Operator tự duyệt approval của mình | `DENY` start theo SoD policy |
| 40 | Approval đúng target nhưng caseId khác | `DENY` start/use |
| 41 | Approval có action `billing:refund` không trong allowlist | `DENY` start, không mở action cấm |
| 42 | Session chỉ có `case:read` nhưng request `case:comment` | `DENY` dù target có quyền comment |
| 43 | Target không còn quyền đọc C42 | `DENY` dù operator support role mạnh |
| 44 | Request 403 vẫn cập nhật `lastActivityAt` | Không đạt, thất bại không giữ session sống |
| 45 | Heartbeat tự động gia hạn idle sau khi operator rời máy | Không đạt, timeout không được bypass |
| 46 | Refresh token sau absoluteEnd | `DENY`, không hồi sinh S17 |
| 47 | Refresh token trước end nhưng đặt lại `absoluteEnd=now+15m` | Không đạt; absoluteEnd bất biến |
| 48 | Refresh trong session nhưng token mới `exp` vượt absoluteEnd | `DENY`/issue bị chặn |
| 49 | Revoke S17, epoch tăng, token cũ vẫn còn `exp` | `DENY` vì epoch mismatch |
| 50 | Admin force revoke nhưng không có `impersonation:revoke` | `DENY`, không sửa session người khác |
| 51 | PIP/approval store timeout | Không có `PERMIT`, fail closed |
| 52 | PEP trả `403` nhưng DB vẫn trả dữ liệu trước khi check | Không đạt; kiểm tra side effect và response |
| 53 | Worker thực thi J17 sau idle expiry | Không dùng impersonation session cũ làm quyền |
| 54 | GraphQL/gRPC read C42 không kiểm tra TTL như REST | Không đạt; service-level PEP phải enforce |
| 55 | Cache kết quả `PERMIT` của Mai được dùng cho operator khác | Không đạt; cache key theo actor/session/epoch/time |
| 56 | Mai bấm Stop, sau đó mở tab cũ gửi request | `DENY` use |
| 57 | Hai request đồng thời cập nhật lastActivity | Atomic update, deadline không bị kéo dài |
| 58 | Revoke xảy ra giữa PDP PERMIT và read DB | Guard chặn theo consistency contract |
| 59 | Mở 100 session cùng operator–target để không hết quyền | Giới hạn concurrency/rate, không bypass TTL/approval |
| 60 | Audit chỉ ghi Lan thực hiện, không ghi Mai | Không đạt; phải phân biệt actor và target |
| 61 | Session đã expired nhưng file export hỗ trợ vẫn tải công khai | Không đạt; artifact/download phải có quyền và TTL riêng |
| 62 | Lỗi khi ghi audit `started` sau insert session | Rollback theo hợp đồng audit bắt buộc; không có active session mồ côi |

**Ranh giới test:** Các ca 4–7 phải cấp **token có hạn phù hợp thời điểm request** để kết quả bị ảnh hưởng đúng bởi idle/absolute TTL; tránh dùng token đã hết hạn sớm hơn rồi kết luận sai rằng đã kiểm thử timeout session. Tương tự, khi test role revoke hay tenant mismatch, cố định các điều kiện thời gian khác còn hợp lệ để cô lập nguyên nhân.

### Các tầng kiểm thử cần có

1. **Unit PDP start:** actor/target khác nhau, MFA, role support, approval TTL, actor auth TTL, membership TTL, ticket, action/tenant/case.
2. **Unit PDP use:** bind session/token/actor/target/audience, token TTL, absolute TTL, idle TTL, action, ACL và approval revision.
3. **API integration:** body inject expiry/actor, path cross-tenant/case, normal token vs impersonation token, refresh/stale session.
4. **DB/concurrency:** atomic session issuance + audit/outbox, CAS idle touch, epoch revoke, two parallel requests, race lúc commit.
5. **Failure injection:** PIP/approval/IdP/time source unavailable, network timeout, token issue after commit fail, event relay redelivery.
6. **Cross-path:** REST, GraphQL, gRPC, WebSocket, worker, export/download, cache, search, notification.
7. **Audit/privacy:** operator/target attribution, per-tenant history, không log secrets, reconciliation expired/revoked sessions.

**Tiêu chí pass không chỉ là HTTP status.** Một request trả `403` nhưng đã update comment, gửi email hoặc lộ summary trong cache vẫn thất bại. Kiểm tra **DB data, session record, audit/outbox, response body, file/job và side effects** theo hợp đồng.

## 23. Tự động hóa kiểm thử thời gian

### 23.1. Dùng đồng hồ giả có kiểm soát

Không nên viết integration test bằng `sleep(15 phút)` cho mỗi tình huống. Dùng clock abstraction và time travel trong **test environment** để kiểm tra chính xác ranh giới, nhưng thời gian production vẫn phải đến từ nguồn server/DB đáng tin.

```ts
// PSEUDOCODE: fixtures/assert và clock do framework test cung cấp.
const t0 = 1_795_860_000_000; // Mốc thời gian ví dụ UTC, ms.
const base = makeValidUseFacts({
  nowMs: t0 + 4 * 60_000,
  startedAtMs: t0,
  absoluteEndMs: t0 + 15 * 60_000,
  lastActivityAtMs: t0 + 4 * 60_000,
  tokenExpiresAtMs: t0 + 6 * 60_000,
  approvalExpiresAtMs: t0 + 30 * 60_000,
  actorSessionExpiresAtMs: t0 + 30 * 60_000,
});

const within = cloneFacts(base);
within.context!.nowMs = t0 + 5 * 60_000;
assertEqual(authorizeImpersonationUse(within).effect, "PERMIT");

const atAbsoluteEnd = cloneFacts(base);
atAbsoluteEnd.context!.nowMs = t0 + 15 * 60_000;
// Giữ idle còn hợp lệ để kiểm tra nhánh absolute expiry.
atAbsoluteEnd.session!.lastActivityAtMs = t0 + 14 * 60_000;
// Token ràng buộc đúng sẽ hết hạn không muộn hơn session;
// PDP kiểm tra absolute deadline trước rồi mới kiểm tra token.
atAbsoluteEnd.token!.expiresAtMs = t0 + 15 * 60_000;
atAbsoluteEnd.token!.issuedAtMs = t0 + 14 * 60_000;
const boundary = authorizeImpersonationUse(atAbsoluteEnd);
assertEqual(boundary.effect, "DENY");
assertEqual(boundary.reason, "ABSOLUTE_OR_IDLE_TIMEOUT");
```

Mã trên chỉ minh họa **cách tổ chức oracle**. Với test tại absolute expiry, cần chỉnh các điều kiện khác (idle, actor auth, target membership, approval) còn hợp lệ. Một token tuân thủ scope sẽ **không thể có `exp` muộn hơn session absolute expiry**, nên tại deadline token cũng đã hết hạn; ví dụ PDP chủ động kiểm tra deadline của session **trước** token để cô lập và assert đúng reason `ABSOLUTE_OR_IDLE_TIMEOUT`. Nếu idle đã hết trước deadline, test vẫn `DENY` nhưng không chứng minh nhánh absolute đã được kiểm tra đúng.

### 23.2. Ma trận giá trị biên

Với một thời hạn `T`, kiểm tra:

| Mốc | Kỳ vọng theo semantics [start, end) |
| --- | --- |
| `T - 1 ms` | Có thể `PERMIT` nếu mọi điều kiện khác còn đúng |
| `T` | `DENY` |
| `T + 1 ms` | `DENY` |
| Timestamp không phải số nguyên an toàn | `DENY`/reject |
| Timestamp âm, null, NaN, Infinity | `DENY`/reject |
| Timestamp đơn vị giây bị dùng làm ms | Kiểm thử phát hiện, không nới quyền |
| Timestamp từ tương lai so với server time | `DENY` |

Lặp lại mẫu này riêng cho **approval.notBefore**, **approval.expiresAt**, **session.absoluteEnd**, **idleEnd**, **token.exp**, **actor permission expiry** và **membership expiry**.

### 23.3. Property-based và metamorphic tests

- **Không gia hạn tuyệt đối:** Sau mọi chuỗi thao tác hợp lệ/refresh token, `session.absoluteEndMs` không tăng.
- **Đơn điệu theo thời gian:** Khi mọi trạng thái khác giữ nguyên, một request đã hết absolute TTL thì mọi thời điểm muộn hơn cũng không `PERMIT`.
- **Idle không thể hồi sinh:** Sau `lastActivityAt + 5m`, ping/refresh/403 không thể kéo session active lại.
- **Ràng buộc danh tính:** Thay actor, target, tenant, case, audience hoặc security epoch không tạo quyền.
- **Revoke chi phối token:** `session.status=revoked` hoặc `approval.status=revoked` thì không `PERMIT`, dù token vẫn chưa `exp`.
- **Thu hẹp thời hạn:** Nếu một giới hạn của approval/membership/operator được giảm xuống, session được tạo sau đó không có deadline muộn hơn.
- **Không vượt privilege:** Role support không thay quyền target trên object/field; thời gian hợp lệ không tự mở action khác.
- **Fail closed:** Một facts bắt buộc không có/không xác minh/kiểu sai hoặc dependency lỗi không trả `PERMIT`.

Fuzzer có thể thay timestamp gần `Number.MAX_SAFE_INTEGER`, skew dương/âm, phiên bản epoch, race khi idle touch, refresh đồng thời, JSON duplicate keys, token type/audience và nhiều request trên cùng session. Tránh dùng đồng hồ giả ở đường production hoặc làm test can thiệp trạng thái tenant thật.

## 24. Bài tập tình huống

Mai là support operator đã xác thực và được lead phê duyệt impersonate Lan trong tenant North để xử lý case C42. Approval hợp lệ 10:00–10:30 UTC. Mai bắt đầu session S17 lúc **10:03**, policy tối đa **15 phút**, idle timeout **5 phút**, token mỗi lần tối đa **2 phút**; phiên xác thực của Mai hết lúc **10:12**, quyền support đến 10:40 và membership Lan đến 10:25. Mọi yêu cầu đọc case cần actor/target/tenant/action khớp.

Hãy trả lời:

1. Hạn tuyệt đối của S17 là mấy giờ? Tại sao không phải 10:18 hoặc 10:30?
2. Mai gửi một request hợp lệ lúc 10:05. Nếu không có hoạt động hợp lệ nào khác, Mai gọi tiếp lúc đúng 10:10 thì sao?
3. Mai thao tác liên tục để idle timeout không xảy ra, rồi gọi tiếp lúc 10:12:00.
4. Token đầu tiên hết hạn 10:05 nhưng session còn hiệu lực. Có được cấp token mới không? Cần xét gì?
5. Mai gửi request body `{"expiresAt":"2099-01-01","mfaVerified":true}`.
6. Mai đổi path `/tenants/North/cases/C42` thành `/tenants/South/cases/C99` khi token còn hạn.
7. Lead thu hồi approval lúc 10:07 nhưng worker đã nhận job tạo lúc 10:06; worker chạy lúc 10:09.
8. Browser tự gọi `GET /health` mỗi 30 giây để giữ `lastActivityAtMs` mới.
9. Một API GraphQL chấp nhận session S17 dù đã hết hạn vì chỉ middleware REST có check TTL.
10. Audit chỉ ghi `user:lan` làm actor của comment Mai tạo khi đang impersonate.

**Đáp án tham khảo:**

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | **10:12 UTC** | `min(10:18, 10:30, 10:12, 10:25, 10:40) = 10:12` |
| 2 | **`DENY` lúc 10:10** | Idle timeout bằng đúng 5 phút, điều kiện là `now < idleEnd` |
| 3 | **`DENY`** | Absolute TTL bị chặn bởi actor auth expiry tại 10:12 |
| 4 | Có thể, **chỉ** khi session, approval, actor/target vẫn hợp lệ và token mới kết thúc không muộn hơn deadline | Token TTL không tự kéo session |
| 5 | Không tin; reject field cấm hoặc ignore theo strict schema, vẫn lấy MFA từ IdP | Client không tự cấp thời gian/quyền |
| 6 | `DENY` | Token/session bind North, C42 và đúng target/action |
| 7 | Không dùng quyền impersonation cũ để chạy; revalidate lúc execute, hoặc yêu cầu job grant riêng | Approval revoke phải có hiệu lực theo hợp đồng |
| 8 | Không được làm mới activity bằng ping mù | Idle timeout đo hoạt động hợp lệ của operator |
| 9 | Lỗ hổng bypass | PEP/guard phải bao phủ mọi đường vào |
| 10 | Audit sai | Phải ghi Mai là actor, Lan là target và attribution rõ |

**Bài thực hành mở rộng:** Thêm chính sách “tối đa hai session impersonation đồng thời cho mỗi operator; không tạo session mới cùng target nếu đang có một session active; mỗi target switch cần approval mới”. Xác định constraint/lock khi tạo session, cách xử lý hai request start đồng thời và audit trường hợp bị từ chối.

## 25. Checklist thực thi an toàn

- [ ] Có permission `impersonation:start/use/end/revoke` riêng, không dùng global `isAdmin`.
- [ ] Luôn giữ **actor thật, target, tenant, resource, action và audience** riêng biệt.
- [ ] Approval/ticket được xác minh từ server, có approver, scope, trạng thái, `notBefore` và `expiresAt`.
- [ ] MFA step-up do IdP xác nhận; thời gian MFA được kiểm tra tại bước phù hợp.
- [ ] Session `absoluteEnd` được tính từ **giới hạn sớm nhất**, lưu bất biến.
- [ ] Idle timeout dựa trên **hoạt động hợp lệ**; ping/401/403 không làm mới.
- [ ] Access token ngắn, kiểm issuer/signature/aud/type/exp và bind session/epoch.
- [ ] Refresh không hồi sinh session đã expired/revoked và không kéo dài absolute TTL.
- [ ] Mọi request kiểm session, approval, support permission, target membership, object/field và thời gian server.
- [ ] Bảo vệ cross-tenant/BOLA/BFLA, action nhạy cảm và owner/role/billing/password không tự mở.
- [ ] Cấu hình UTC/epoch-ms rõ ràng; token epoch-seconds được chuyển đổi đúng; test exact boundaries.
- [ ] PIP/PDP lỗi phải **fail closed**, không dùng fallback superadmin/cached permit quá hạn.
- [ ] Revoke tăng epoch/cập nhật trạng thái authoritative, invalidate cache/token, audit.
- [ ] Có transaction/CAS hoặc consistency protocol giữa PDP, read/write và activity touch.
- [ ] Worker/queue chỉ dùng job record đáng tin và revalidate theo hợp đồng thời gian.
- [ ] Audit actor và target riêng, start/use/end/expire/revoke, decision/outcome và policy version.
- [ ] Không log token, MFA, raw case data; lịch sử phiên có quyền đọc giới hạn.
- [ ] Negative integration tests kiểm DB/response/cache/outbox/job, không chỉ HTTP status.

## 26. Ghi nhớ

**Giới hạn thời gian của impersonation là một phần của quyết định authorization, không phải bộ đếm ở giao diện.** Session hỗ trợ phải bị chặn bởi **hạn sớm nhất** của policy, approval, quyền operator, phiên xác thực và membership; mỗi request còn phải thỏa **idle timeout, token expiry, trạng thái thu hồi, tenant, action và quyền trên đối tượng**. Một token có chữ ký hợp lệ không chứng minh approval hoặc session server còn hợp lệ. **PEP/PDP thực thi ở server** cần phân biệt **actor thật với target**, dùng đồng hồ/timestamps đáng tin, duy trì absolute TTL bất biến, không cho heartbeat/refresh kéo dài vô hạn, xử lý race/revoke và audit đầy đủ. Kiểm thử đúng phải cô lập các mốc thời gian **trước – đúng – sau deadline**, đồng thời bảo đảm không có **dữ liệu hoặc side effect trái quyền** qua REST, GraphQL, gRPC, worker và export.
