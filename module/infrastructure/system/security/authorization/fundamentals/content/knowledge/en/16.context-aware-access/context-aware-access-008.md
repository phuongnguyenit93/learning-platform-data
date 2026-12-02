# Session assurance: Mức bảo đảm phiên trong phân quyền theo ngữ cảnh

Một người dùng có thể đăng nhập thành công, có đúng vai trò và được truy cập đúng tài nguyên, nhưng **phiên làm việc hiện tại vẫn chưa đủ mức bảo đảm để thực hiện một hành động nhạy cảm**. Ví dụ, nhân viên được quyền đọc báo cáo bằng phiên đăng nhập thông thường; khi xuất toàn bộ dữ liệu khách hàng, hệ thống yêu cầu xác minh đa yếu tố gần đây. Một phiên bị đánh cắp, một lần xác thực quá lâu trước đó, hoặc một tín hiệu xác thực không được kiểm chứng không được biến thành quyền xuất dữ liệu.

**Session assurance** là mức độ tin cậy có căn cứ của **phiên đã xác thực**, bao gồm phương thức xác thực thực sự diễn ra, thời điểm xác thực/kiểm tra bổ sung, tính liên tục và hiệu lực của phiên, cùng các tín hiệu rủi ro đã được xác minh. Trong **context-aware authorization**, PDP dùng những thuộc tính này như một phần của **context** để quyết định một request có thể tiếp tục hay cần **step-up authentication** (xác thực bổ sung), hoặc phải bị từ chối.

Bài học thuộc chương **Context-aware access** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối subject, action, resource, context với RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử an toàn truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication**, **session assurance**, **authorization** và **re-authentication/step-up**.
2. Xác định các thuộc tính phiên đáng tin cậy như `auth_time`, phương thức xác thực, thời điểm MFA, hạn phiên, trạng thái thu hồi và thiết bị/ngữ cảnh đã xác minh.
3. Thiết kế yêu cầu assurance **theo hành động và tài nguyên**, thay vì chỉ theo vai trò hoặc một cờ `isLoggedIn`.
4. Tổ chức luồng PEP–PDP–PIP xử lý `Permit`, `Deny`, yêu cầu step-up và lỗi không đánh giá được mà không vô tình cấp quyền.
5. Triển khai kiểm tra “MFA gần đây” bằng thời gian do server/IdP xác thực, kết hợp tenant/ownership và trạng thái tài nguyên.
6. Phòng ngừa session fixation, session hijacking, replay, CSRF và thay đổi trạng thái giữa kiểm tra quyền với thực thi; xây dựng audit và ma trận kiểm thử.

## 2. Authentication và session assurance không phải quyền nghiệp vụ

Trong một request như:

```http
POST /api/reports/R42/export
Authorization: Bearer <verified-access-token>
```

có ba câu hỏi độc lập:

1. **Authentication:** token/phiên này có hợp lệ, được phát cho ứng dụng/API này và xác nhận đúng chủ thể không?
2. **Authorization:** chủ thể có quyền `report:export` trên báo cáo `R42` thuộc tenant tương ứng, và policy có cho phép xuất dữ liệu này không?
3. **Session assurance:** phiên đang mang **bằng chứng xác thực đủ mạnh và đủ mới** cho thao tác xuất dữ liệu hay không?

Session assurance trả lời câu hỏi thứ ba, **không** thay thế hai câu hỏi đầu. Xác thực MFA thành công không tự cấp quyền xem tài liệu của người khác; role `auditor` trong tenant A cũng không tự chứng minh phiên hiện tại đủ an toàn để xuất dữ liệu restricted.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Session validity** | Phiên còn hiệu lực, không bị thu hồi, gắn với đúng chủ thể | `session.revoked = false`, `expiresAt > now` |
| **Authentication strength** | Cách xác thực đã được thực hiện và được nhà cung cấp tin cậy xác nhận | Một hoặc nhiều yếu tố; dùng cơ chế chống phishing hay không |
| **Authentication freshness** | Bao lâu từ lần xác thực phù hợp gần nhất | MFA xác nhận cách đây 3 phút |
| **Session assurance level** | Mức bảo đảm được policy gán dựa trên bằng chứng xác thực và quản lý phiên | Yêu cầu mức xác thực cao hơn cho thao tác nhạy cảm |
| **Step-up** | Yêu cầu xác thực bổ sung khi phiên hiện tại chưa đáp ứng | Xác minh MFA trước khi export |
| **Authorization permission** | Quyền nghiệp vụ được cấp cho subject trên resource | `report:export` trong đúng tenant |

Các chuẩn/quy trình có thể dùng thuật ngữ **Authenticator Assurance Level (AAL)**, `acr` hoặc `amr`, nhưng **ý nghĩa và cách xác minh claim phải theo IdP/giao thức/chuẩn đã chọn**. Không coi việc một token tự chứa chuỗi `AAL2`, `mfa` hay `amr` là đủ nếu token không được xác minh issuer, audience, chữ ký, thời hạn, ngữ cảnh phát hành và sự phù hợp với yêu cầu hiện tại.

## 3. Thuộc tính assurance đến từ đâu?

Session assurance là một tập **attribute có nguồn gốc và thời điểm** chứ không phải một boolean tùy ý:

| Attribute / bằng chứng | Nguồn có thẩm quyền | Cách dùng |
|---|---|---|
| `subjectId`, `sessionId` | Identity provider (IdP), session store hoặc middleware authn đã xác minh | Gắn quyết định với đúng chủ thể/phiên |
| `authenticatedAt` hoặc claim `auth_time` đã kiểm chứng | IdP/session authority | Đo độ mới của lần xác thực chính |
| `mfaVerifiedAt` | Hệ thống xác thực/step-up đã chứng minh thành công | Đo độ mới của MFA thực sự hoàn tất |
| `authenticationMethods`, `acr/amr` | IdP đáng tin, theo hợp đồng claim | Xác định phương thức/mức bảo đảm thực tế |
| `phishingResistant` | Bằng chứng đã được dịch vụ xác thực đánh giá, không phải client tự khai | Áp dụng yêu cầu mạnh hơn cho action đặc biệt |
| `expiresAt`, `idleExpiresAt`, `revokedAt` | Session store/token validation/thu hồi | Chặn phiên quá hạn, không hoạt động hoặc bị hủy |
| `activeTenantId` | Ngữ cảnh phiên đã kiểm tra membership | Không dùng role tenant A cho resource tenant B |
| `riskLevel` hoặc tín hiệu thiết bị | Risk engine/MDM/gateway đáng tin theo hợp đồng | Hỗ trợ bước điều kiện, không tự thay permission |
| `now` | Đồng hồ tin cậy phía server | Tính hạn xác thực, không tin giờ client |

Một số tín hiệu như IP, địa lý, trình duyệt hay “thiết bị quen” có mức tin cậy khác nhau; chúng có thể bị thay đổi bởi VPN, mạng di động hoặc proxy. Không nên xem IP hay user-agent như bằng chứng MFA. Nếu dùng `X-Forwarded-For`, gateway phải được cấu hình nguồn proxy tin cậy và loại bỏ/ghi đè header do client tự khai.

### Vì sao không tin request body/header để nâng assurance?

```http
POST /api/reports/R42/export
X-MFA-Verified: true
X-Trusted-Device: true

{"mfaVerifiedAt":"2026-11-28T10:00:00Z"}
```

Đây chỉ là dữ liệu do client gửi. Server không được nâng assurance từ những giá trị đó. Chỉ sự kiện xác thực có bằng chứng từ IdP/session/step-up service mới được cập nhật trạng thái assurance dùng để quyết định quyền.

Nếu ứng dụng gửi cookie phiên, cần xác minh cookie thuộc phiên hợp lệ; thuộc tính `HttpOnly`, `Secure`, `SameSite` và bảo vệ CSRF khi phù hợp là các lớp phòng vệ liên quan nhưng không tự cấp permission nghiệp vụ.

## 4. Yêu cầu assurance phải gắn với action và resource

Một chính sách context-aware có thể phân biệt các thao tác theo rủi ro:

| Action | Điều kiện authorization | Yêu cầu assurance minh họa |
|---|---|---|
| `report:read` trên báo cáo công khai trong tenant | Đúng tenant, role đọc, policy resource cho phép | Phiên hợp lệ |
| `report:update` trên báo cáo `draft` do mình sở hữu | `editor`, owner, trạng thái có thể sửa | Phiên hợp lệ và MFA đã xác nhận trong 15 phút |
| `report:approve` | `approver`, không tự duyệt, trạng thái hợp lệ | MFA gần đây; có thể yêu cầu phương thức mạnh hơn |
| `report:export` với tài liệu `restricted` | `auditor`, clearance đủ, giới hạn bản ghi/trường | MFA trong 5 phút, có bằng chứng phishing-resistant nếu policy quy định |
| `tenant:change-roles` | Quản trị viên được quyền trong tenant, không vi phạm SoD | Xác thực bổ sung rất gần thời điểm thay đổi |
| `session:revoke-all` | Chỉ chủ tài khoản hoặc quản trị viên có quyền | Step-up hoặc cơ chế phục hồi danh tính phù hợp |

**Các mốc thời gian chỉ là ví dụ chính sách**, không phải hạn mức chuẩn bắt buộc. Chọn thời hạn theo mức độ nhạy cảm, mô hình đe dọa và cam kết vận hành. Một hoạt động có quyền rất rộng như export hàng loạt có thể đòi assurance cao hơn đọc một bản ghi.

Không có thứ tự “role mạnh hơn sẽ bỏ qua assurance”. Role quyết định *được làm gì*, còn session assurance quyết định *mức xác minh tại thời điểm làm việc có đủ hay không*. Một yêu cầu phải thỏa **cả hai** và mọi điều kiện tenant/ABAC liên quan.

### Phải phân biệt “không có quyền” với “chưa đủ assurance”

- **Không có permission, sai tenant, sai ownership, account bị khóa:** `Deny`. Xác thực MFA thêm không tự sửa được việc thiếu quyền nghiệp vụ.
- **Có quyền nhưng phiên hợp lệ chưa có MFA đủ mới/phù hợp:** Có thể trả yêu cầu **StepUpRequired** theo chính sách; thao tác **chưa được thực thi**.
- **Phiên không hợp lệ, không đọc được nguồn assurance bắt buộc, IdP/PIP/PDP lỗi:** Từ chối an toàn, không tạo `Permit` hoặc suy ra MFA đã hoàn tất.

Luồng này ngăn việc dùng step-up như “đường vòng” để cấp quyền cho một user vốn không có quyền đối với resource.

## 5. Chu trình đánh giá context-aware authorization

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as IdP / Session & PIP
    participant D as PDP
    participant DB as Resource DB
    C->>E: POST /reports/R42/export
    E->>I: Validate session, lấy identity + assurance
    I-->>E: Subject, session ID, auth/MFA timestamps
    E->>DB: Resolve report và tenant từ nguồn tin cậy
    DB-->>E: Owner, classification, status, version
    E->>D: Decide(subject, report:export, R42, session context)
    D-->>E: Deny / StepUpRequired / Permit / Indeterminate
    alt Thiếu quyền, không xác định được
      E-->>C: Từ chối; không xuất dữ liệu
    else Đủ quyền nhưng cần step-up
      E-->>C: Trả yêu cầu xác thực bổ sung
      C->>I: Hoàn tất step-up theo luồng an toàn
      I-->>C: Bằng chứng phiên đã được nâng assurance
      C->>E: Gửi lại yêu cầu mới
      E->>D: Đánh giá lại toàn bộ thuộc tính và quyền
      D-->>E: Permit nếu còn thỏa tất cả điều kiện
    else Permit
      E->>DB: Lấy đúng dữ liệu được phép
      DB-->>E: Dữ liệu đã lọc
      E-->>C: Kết quả xuất
    end
```

**PEP** thực thi tại server, **PDP** đưa ra quyết định từ policy, **PIP** cung cấp thuộc tính phiên/resource/role đáng tin, **PAP** quản lý policy và yêu cầu assurance. Cách phân chia có thể khác nhau: PDP tự hỏi PIP hoặc PEP lấy thuộc tính rồi gửi PDP. Bất biến chung là client không tự quyết định `assuranceLevel`, `mfaVerifiedAt` hay trạng thái resource.

### Thứ tự đánh giá để tránh lộ thông tin

1. Xác thực identity và phiên cơ bản; nếu không hợp lệ thì dừng.
2. Ánh xạ endpoint thành action ở server; resolve resource và tenant từ nguồn có thẩm quyền.
3. Kiểm tra permission, membership, object-level policy, classification và các điều kiện ABAC.
4. Chỉ khi yêu cầu **vốn có thể được cho phép** theo nghiệp vụ, kiểm tra assurance cần thiết cho action.
5. Nếu thiếu assurance nhưng có thể nâng hợp lệ, yêu cầu step-up; nếu đủ thì `Permit`.
6. PEP thực thi đúng resource đã được kiểm tra, theo độ mới/phiên bản thích hợp và audit kết quả.

Thứ tự này là khuyến nghị thiết kế để tránh tiết lộ resource hoặc yêu cầu MFA không cần thiết cho người vốn không được phép. Một số PDP có thể đánh giá các điều kiện song song, nhưng response cho client vẫn cần tuân thủ chính sách bảo vệ thông tin.

## 6. Thiết kế luồng step-up an toàn

**Step-up** chỉ thay đổi **bằng chứng xác thực của phiên**, không tự thêm permission hoặc bypass policy. Một chu trình an toàn:

1. Server xác định người gọi có permission và resource phù hợp, nhưng thiếu assurance cho action.
2. Server phát **challenge** có thời hạn ngắn, ràng buộc với `subjectId`, `sessionId`, tenant, action, resource hoặc phạm vi hành động, nonce ngẫu nhiên và mục đích rõ ràng.
3. Người dùng hoàn tất xác thực bổ sung bằng phương thức do IdP/step-up service hỗ trợ; kết quả phải được xác thực bởi server.
4. Server kiểm tra challenge chưa hết hạn, chưa dùng, đúng subject/session/phạm vi; tiêu thụ challenge một lần và cập nhật bằng chứng assurance trong session store đáng tin.
5. Client gửi **request mới**. PEP/PDP kiểm tra lại permission, resource, tenant, trạng thái, version và freshness; không tự phát lại thao tác chỉ vì callback step-up thành công.

Lược đồ dữ liệu challenge minh họa:

```json
{
  "challengeId": "ch_7bc9...",
  "subjectId": "user-17",
  "sessionId": "session-92",
  "tenantId": "alpha",
  "action": "report:export",
  "resourceId": "R42",
  "purpose": "step-up-for-sensitive-export",
  "expiresAt": "2026-11-28T10:05:00Z",
  "used": false
}
```

Những giá trị này phải được **server tạo và lưu/niêm phong để chống giả mạo**. `challengeId`/nonce phải đủ khó đoán. Thành phần callback không được tin mọi trường client trả về; cần xác minh chứng cứ từ IdP và cập nhật trạng thái challenge nguyên tử để ngăn replay.

Nếu sản phẩm sử dụng OAuth/OIDC để kích hoạt bước xác thực bổ sung, cần làm theo hợp đồng giao thức và cách IdP biểu diễn `acr`/`amr`/`auth_time` thay vì tự đặt một header `MFA=true`. Không mặc nhiên cho rằng mọi phương thức được gọi là “MFA” đều chống phishing.

## 7. Ví dụ TypeScript: Session assurance kết hợp RBAC, ABAC và tenant

Ví dụ sau giả sử PEP/PIP đã tải **identity, session, role và metadata tài nguyên từ nguồn tin cậy**, có schema runtime hợp lệ. PDP đánh giá ba lớp: **quyền nghiệp vụ**, **thuộc tính đối tượng** và **assurance của session**. Mã dùng các mốc 15/5 phút **chỉ để minh họa policy**.

```ts
type Action = "report:read" | "report:update" | "report:export";
type Role = "viewer" | "editor" | "auditor";
type Effect = "Permit" | "Deny" | "StepUpRequired" | "Indeterminate";

type Subject = {
  id: string;
  active: boolean;
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

// Được lấy từ session authority sau khi xác thực ID/chữ ký/token.
type TrustedSession = {
  id: string;
  subjectId: string;
  valid: boolean;
  revoked: boolean;
  activeTenantId: string;
  authenticatedAtMs: number;
  expiresAtMs: number;
  idleExpiresAtMs: number;
  mfa?: {                       // MỘT sự kiện MFA từ verifier tin cậy
    verifiedAtMs: number;
    phishingResistant: boolean; // Phương thức của CHÍNH sự kiện trên
  };
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibleToTenant: boolean;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type Context = { nowMs: number }; // clock tại server
type Decision = {
  effect: Effect;
  reason: string;
  requiredAssurance?: "recent-mfa" | "phishing-resistant-mfa";
};

const MAX_UPDATE_MFA_AGE_MS = 15 * 60_000;
const MAX_EXPORT_MFA_AGE_MS = 5 * 60_000;

function isRecentEvent(
  timestamp: number | undefined,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return typeof timestamp === "number" &&
    Number.isFinite(timestamp) &&
    timestamp <= nowMs &&
    nowMs - timestamp <= maxAgeMs;
}

function hasRecentMfa(
  session: TrustedSession,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return session.mfa !== undefined &&
    session.mfa.verifiedAtMs >= session.authenticatedAtMs &&
    isRecentEvent(session.mfa.verifiedAtMs, nowMs, maxAgeMs);
}

function decide(
  subject: Subject,
  session: TrustedSession,
  action: Action,
  report: Report,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const permit = (): Decision => ({ effect: "Permit", reason: "allowed" });
  const stepUp = (
    requiredAssurance: "recent-mfa" | "phishing-resistant-mfa",
  ): Decision => ({
    effect: "StepUpRequired",
    reason: "session_assurance_insufficient",
    requiredAssurance,
  });

  const now = context.nowMs;
  if (!Number.isFinite(now)) return deny("invalid_server_clock");
  if (!subject.active || !session.valid || session.revoked ||
      session.subjectId !== subject.id)
    return deny("invalid_identity_or_session");

  const sessionTimesValid =
    Number.isFinite(session.authenticatedAtMs) &&
    Number.isFinite(session.expiresAtMs) &&
    Number.isFinite(session.idleExpiresAtMs) &&
    session.authenticatedAtMs <= now &&
    now < session.expiresAtMs && now < session.idleExpiresAtMs;
  if (!sessionTimesValid) return deny("expired_or_invalid_session");

  const tenant = session.activeTenantId;
  if (!subject.memberTenants.includes(tenant) || report.tenantId !== tenant)
    return deny("tenant_boundary");
  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) return deny("missing_role_attributes");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  // Kiểm tra quyền trên đúng đối tượng TRƯỚC yêu cầu step-up.
  if (action === "report:read") {
    const canRead = roles.some(r => r === "viewer" ||
      r === "editor" || r === "auditor");
    if (!canRead || (!report.visibleToTenant &&
        report.ownerId !== subject.id))
      return deny("missing_object_read_grant");
    return permit();
  }

  if (action === "report:update") {
    if (!roles.includes("editor") ||
        report.ownerId !== subject.id || report.status !== "draft")
      return deny("missing_update_grant_or_invalid_state");
    if (!hasRecentMfa(session, now, MAX_UPDATE_MFA_AGE_MS))
      return stepUp("recent-mfa");
    return permit();
  }

  // report:export: quyền riêng, không kế thừa từ report:read.
  const canExport = roles.includes("auditor") &&
    (report.ownerId === subject.id || report.visibleToTenant);
  if (!canExport) return deny("missing_export_grant");
  if (!hasRecentMfa(session, now, MAX_EXPORT_MFA_AGE_MS) ||
      !session.mfa?.phishingResistant)
    return stepUp("phishing-resistant-mfa");
  return permit();
}
```

Điểm quan trọng của mẫu:

- Quyết định dựa trên **session do server xác minh**, không lấy timestamp MFA hoặc cờ `phishingResistant` từ JSON body, local storage hay header bất kỳ.
- Kết quả `StepUpRequired` **không phải `Permit`**. PEP phải dừng xử lý và chỉ bắt đầu challenge phù hợp, không đọc/ghi dữ liệu được bảo vệ.
- Dù user có MFA, sai tenant, thiếu role, không phải owner hoặc thiếu clearance vẫn là `Deny`.
- `isRecentEvent` bác timestamp tương lai hoặc không hữu hạn; thời gian hiện tại lấy ở server.
- `session.mfa.phishingResistant` chỉ có giá trị khi nguồn xác thực **thực sự chứng minh** phương thức tương ứng. Timestamp và phương thức cùng thuộc **một sự kiện MFA** và phải được ràng buộc với chính phiên/subject đã xác minh; không ghép timestamp MFA mới với cờ phương thức cũ từ lần xác thực khác. Adapter cần validate quan hệ đó trước khi tạo `TrustedSession`.

Mã tập trung vào **session assurance**, nên chưa biểu diễn token scope, mọi trường hợp role/ACL và các đặc tính xác thực chi tiết. Khi tích hợp cần xác minh access token (issuer, audience, signature, expiry, token type), áp scope/permission được cấp, validate dữ liệu từ PIP ở runtime, và xử lý lỗi lookup thành `Indeterminate`/từ chối an toàn thay vì coi thiếu thuộc tính là assurance thấp có thể dễ dàng vượt qua.

### PEP không được tự động thực thi khi yêu cầu step-up

```ts
// Pseudocode: các helper phụ thuộc framework, session store và IdP.
async function exportReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);
  const session = await loadTrustedSession(req); // xác thực phiên + MFA events
  const report = await loadReportFromDatabase(req.params.reportId);
  if (!report) return notFoundResponse();

  const decision = decide(
    subject, session, "report:export", report, { nowMs: Date.now() },
  );
  await auditAuthorization({
    subjectId: subject.id, tenantId: report.tenantId,
    action: "report:export", resourceId: report.id, decision,
  });

  if (decision.effect === "StepUpRequired") {
    // Challenge phải ràng buộc subject/session/action/resource và hạn dùng.
    return beginVerifiedStepUp(session, subject, report, decision);
  }
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Cần lọc trường và kiểm tra quyền tại thời điểm export thực tế.
  return exportAuthorizedFields(report, subject);
}
```

Nếu export diễn ra trong **job nền**, việc xác thực bổ sung trước khi tạo job không đồng nghĩa worker có quyền truy cập dữ liệu vô thời hạn. Worker phải mang ngữ cảnh ủy quyền có phạm vi, kiểm tra hiệu lực quyền ở thời điểm thực hiện theo chính sách, không chạy với quyền database toàn cục thay mặt mọi user. Với export nhiều báo cáo, cần áp quyền lên từng bản ghi và từng trường dữ liệu.

## 8. Bảo đảm phiên không chỉ là MFA “đã từng thành công”

### 8.1. Tuổi phiên, thời gian idle và lần xác thực gần nhất

Hệ thống có thể đặt các giới hạn độc lập:

- **Absolute expiry:** phiên hết hạn sau thời lượng tối đa, dù vẫn có hoạt động.
- **Idle expiry:** phiên hết hạn sau một khoảng không sử dụng; nguồn cập nhật hoạt động phải được server quản lý an toàn.
- **Authentication freshness:** thời gian tối đa kể từ lần xác thực phù hợp (`auth_time`).
- **Step-up freshness:** thời gian tối đa kể từ lần xác thực bổ sung đã được xác minh, có thể ngắn hơn tuổi phiên.

Làm mới access token hoặc refresh phiên **không nhất thiết là xác thực lại người dùng**. Không được đặt lại `auth_time`/`mfaVerifiedAt` chỉ vì token được refresh. Một số hành động cần xác thực lại ngay cả khi session chưa hết hạn.

### 8.2. Session hijacking, fixation và replay

MFA không giải quyết mọi vấn đề: một cookie phiên hoặc access token bị đánh cắp có thể được sử dụng bởi kẻ khác trong thời hạn hợp lệ. Biện pháp thiết kế gồm:

1. Tạo session ID ngẫu nhiên khó đoán, không chấp nhận session ID do attacker chọn (**chống fixation**); luân chuyển ID ở bước chuyển trạng thái xác thực nhạy cảm khi phù hợp.
2. Cookie dùng HTTPS, `Secure`, `HttpOnly`, `SameSite` thích hợp; hạn chế phạm vi `Domain`/`Path` và bảo vệ CSRF đối với cookie authentication.
3. Áp giới hạn absolute/idle expiry, thu hồi, kiểm soát session đồng thời và cơ chế đăng xuất.
4. Nếu chính sách yêu cầu, cân nhắc token ràng buộc người giữ khóa (sender-constrained) hoặc kiểm tra dấu hiệu chiếm phiên; không dùng IP/user-agent làm bằng chứng chắc chắn duy nhất.
5. Với challenge step-up, ràng buộc subject/session/purpose/action/resource, TTL ngắn và single-use để tránh replay.

**Freshness chỉ có ý nghĩa nếu session và sự kiện xác thực được ràng buộc đáng tin.** Không được sao chép bằng chứng MFA từ phiên của Alice sang phiên của Bob hoặc sang tài nguyên/tenant nằm ngoài phạm vi challenge.

### 8.3. Session assurance và rủi ro thay đổi trong phiên

Một ứng dụng có thể theo dõi tín hiệu như đổi thiết bị, thay đổi mạng bất thường, yêu cầu từ khu vực nhạy cảm hoặc mẫu request bất thường. Chính sách có thể yêu cầu xác thực bổ sung hoặc từ chối, nhưng:

- Rủi ro cần nguồn tín hiệu đủ tin cậy và xử lý false positive.
- Mức `risk=low` không làm role thiếu quyền trở thành có quyền.
- Khi risk engine không hoạt động, không mặc định gán `risk=low` cho action nhạy cảm.
- Quyền bảo mật phụ thuộc context cần được đánh giá lại ở **từng request liên quan**, không chỉ lúc login.

## 9. Phiên, tenant và tài nguyên có thể thay đổi sau step-up

Ví dụ một người có role `auditor` ở tenant A, hoàn tất MFA lúc 10:00 để xuất `R42`. Lúc 10:02, họ chuyển active tenant sang B và yêu cầu xuất `R55`. MFA đã được xác minh có thể còn mới về mặt thời gian, nhưng **authorization của tenant B và `R55` phải được đánh giá độc lập**. Bằng chứng xác thực không truyền permission xuyên tenant.

Nếu `R42` bị đổi thành `restricted` hoặc ACL bị thu hồi trong khi người dùng thực hiện step-up, request tiếp theo phải đọc lại resource/membership và quyết định dựa trên trạng thái mới. Không coi challenge thành công là giấy phép thực hiện hành động đã được duyệt trước đó.

### TOCTOU: Quyết định đúng lúc đánh giá nhưng sai lúc ghi

```text
T1: PDP kiểm tra session/MFA đủ mới, report ở trạng thái draft.
T2: Quyền editor bị thu hồi hoặc report chuyển sang locked.
T3: API cố thực hiện update theo quyết định T1.
```

Đối với trạng thái tài nguyên, có thể dùng conditional write:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Nếu không có dòng nào được cập nhật, không báo thành công. Với role/assurance nằm ở dịch vụ khác, cần cách kiểm soát độ mới/thu hồi theo rủi ro, chẳng hạn recheck có thẩm quyền sát thời điểm ghi hoặc cơ chế version/invalidation. Một lệnh SQL trên bảng report không tạo giao dịch nguyên tử trên mọi dịch vụ phân tán.

## 10. Cache và nguồn dữ liệu assurance

**PIP** có thể cung cấp thuộc tính session, role, resource và tín hiệu rủi ro. PDP/PEP có thể cache để giảm độ trễ, nhưng cache không được làm tăng thời gian hiệu lực vượt chính sách.

| Dữ liệu cache | Ràng buộc quan trọng |
|---|---|
| Session validity/revocation | Theo session ID và subject; độ mới phù hợp cam kết thu hồi |
| MFA event | Đúng session/subject, phương thức, thời gian, độ mới; không dùng lại giữa session |
| Role/membership | Subject và tenant; invalidation khi role bị thay đổi |
| Policy | Phiên bản chính sách và yêu cầu assurance cho action |
| Resource | Canonical ID, tenant, classification, status, version |
| Authorization decision | Subject, session assurance state, action, resource, tenant, policy version và thuộc tính phụ thuộc |

**Không cache `Permit` chỉ theo `userId`**: cùng một user có thể được xem báo cáo công khai bằng phiên thường nhưng không được xuất restricted report bằng phiên chưa MFA; kết quả có thể thay đổi từng phút khi freshness hết hiệu lực.

Nếu PDP/PIP timeout hoặc session store không xác nhận được thông tin bắt buộc, không lấy một `Permit` cũ đã hết thời hạn làm fallback mặc định. Thiết kế vận hành nên xác định deadline, retry có giới hạn, phiên bản dữ liệu và xử lý `Indeterminate` phù hợp với rủi ro hành động.

## 11. HTTP, UI và audit khi cần xác thực bổ sung

`StepUpRequired` là **trạng thái quyết định nghiệp vụ nội bộ**, không phải mã HTTP tiêu chuẩn bắt buộc. API có thể dùng phản hồi `403` với reason code và dữ liệu challenge tối thiểu, hoặc một cơ chế thách thức `401`/OAuth phù hợp giao thức đã chọn. Không nên phát mã tùy tiện mà client không xử lý đúng.

Một hợp đồng minh họa:

```json
{
  "error": "step_up_required",
  "challengeId": "ch_7bc9...",
  "requiredMethod": "verified_mfa",
  "expiresInSeconds": 180
}
```

Challenge ID chỉ là tham chiếu opaque, không tiết lộ resource metadata hay policy nội bộ. UI có thể hiển thị bước xác thực bổ sung, nhưng **server quyết định và server xác minh hoàn tất**; client không được tự đặt `stepUpCompleted=true`. Khi quay lại, phải gửi request mới, kiểm tra lại permission và resource thật.

Với audit, ghi các thành phần tối thiểu:

- `requestId`, subject/session ID dưới dạng phù hợp chính sách lưu log, active tenant, action và canonical resource ID.
- Quyết định `Permit`/`Deny`/`StepUpRequired`/`Indeterminate` cùng reason code, policy version.
- Mức assurance **được đánh giá**, phương thức đã xác minh ở dạng metadata không nhạy cảm, tuổi MFA theo nhóm nếu cần.
- Challenge được phát/hoàn tất/thất bại/hết hạn; chống replay và sự kiện thu hồi phiên.
- Kết quả nghiệp vụ thực tế tách khỏi quyết định quyền.

Không log cookie, bearer token, OTP, secret khóa, nội dung assertion nhạy cảm hoặc toàn bộ dữ liệu cá nhân. Có thể che session ID hoặc lưu định danh tham chiếu/hàm băm có kiểm soát để giảm rủi ro log.

## 12. Ma trận kiểm thử Session assurance

Giả sử Alice là `editor` ở tenant A, owner báo cáo `R42`; Bob là `auditor` ở A, có clearance `restricted`. Chính sách ví dụ: đọc cần session hợp lệ, cập nhật cần MFA trong 15 phút, export restricted cần MFA trong 5 phút và bằng chứng phishing-resistant. Kiểm thử qua cả PDP lẫn endpoint HTTP:

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| S01 | Alice đọc report được phép, session còn hạn, chưa MFA gần đây | `Permit` nếu điều kiện đọc khác hợp lệ |
| S02 | Alice update report của mình, MFA mới 2 phút | `Permit` |
| S03 | Alice update report của mình, MFA đã 20 phút | `StepUpRequired`, **không ghi** |
| S04 | Viewer không có quyền update nhưng vừa MFA | `Deny`; MFA không tạo permission |
| S05 | Editor thuộc tenant A sửa report tenant B, MFA mới | `Deny` vì tenant |
| S06 | Session đã bị thu hồi, MFA event vẫn còn mới | `Deny` |
| S07 | Session hết `expiresAt` hoặc `idleExpiresAt` | `Deny` |
| S08 | Client gửi `mfaVerifiedAtMs=now` trong body | Không làm tăng assurance |
| S09 | IdP/session store không cung cấp sự kiện MFA bắt buộc | Không cấp quyền; step-up hoặc lỗi an toàn theo nguyên nhân |
| S10 | Timestamp MFA nằm trong tương lai | Không coi là MFA gần đây hợp lệ |
| S11 | Bob export restricted với MFA 2 phút nhưng không phishing-resistant | `StepUpRequired` nếu policy yêu cầu phương thức mạnh |
| S12 | Bob export restricted với MFA xác nhận đúng phương thức và đủ mới | `Permit` nếu quyền resource hợp lệ |
| S13 | MFA đủ mới nhưng quyền `report:export` bị thu hồi | `Deny` |
| S14 | Step-up challenge sai session/subject/action/resource | Từ chối callback/challenge, không cập nhật assurance |
| S15 | Challenge đã dùng hoặc hết hạn được gửi lại | Từ chối replay |
| S16 | Tài nguyên đổi `draft` thành `locked` sau step-up | Yêu cầu mới `Deny` hoặc ghi có điều kiện thất bại |
| S17 | Đổi active tenant A → B sau step-up | Đánh giá lại role, membership và resource ở B |
| S18 | PDP/PIP timeout khi lấy assurance bắt buộc | Fail closed; không cho truy cập dựa trên dữ liệu đoán |

Không chỉ kiểm tra mã phản hồi: cần xác nhận **không có database update, export file, job được tạo hoặc webhook gửi đi** trước khi có `Permit` phù hợp.

### Unit test TypeScript minh họa

```ts
const NOW = 1_700_000_000_000;
const alice: Subject = {
  id: "alice", active: true, memberTenants: ["A"],
  rolesByTenant: { A: ["editor"] }, clearance: "standard",
};
const session: TrustedSession = {
  id: "s1", subjectId: "alice", valid: true, revoked: false,
  activeTenantId: "A", authenticatedAtMs: NOW - 60 * 60_000,
  expiresAtMs: NOW + 60 * 60_000,
  idleExpiresAtMs: NOW + 10 * 60_000,
  mfa: {
    verifiedAtMs: NOW - 2 * 60_000,
    phishingResistant: false,
  },
};
const report: Report = {
  id: "R42", tenantId: "A", ownerId: "alice",
  visibleToTenant: false, classification: "public",
  status: "draft", version: 4,
};
const context: Context = { nowMs: NOW };

expect(decide(alice, session, "report:update", report, context).effect)
  .toBe("Permit");
expect(decide(alice, {
  ...session, mfa: { verifiedAtMs: NOW - 20 * 60_000, phishingResistant: false },
},
  "report:update", report, context).effect).toBe("StepUpRequired");
expect(decide(alice, { ...session, revoked: true },
  "report:update", report, context).effect).toBe("Deny");
expect(decide(alice, {
  ...session, mfa: { verifiedAtMs: NOW + 60_000, phishingResistant: false },
},
  "report:update", report, context).effect).toBe("StepUpRequired");
expect(decide(alice, session, "report:update",
  { ...report, tenantId: "B" }, context).effect).toBe("Deny");
expect(decide({ ...alice, rolesByTenant: { A: ["viewer"] } },
  session, "report:update", report, context).effect).toBe("Deny");
```

Các lệnh `expect` giả định Jest/Vitest. Unit test này chỉ kiểm tra bộ quyết định khi đầu vào **đã được xác minh**. Integration test phải đảm bảo:

1. Middleware không tin header/body `MFA=true` và không nhận timestamp giả.
2. Session/IdP cung cấp phương thức, thời điểm và trạng thái thu hồi đúng đối tượng, đúng session.
3. Step-up challenge có TTL, nonce, ràng buộc phạm vi và single-use; callback không tự thực thi action.
4. Khi trả `StepUpRequired`, DB/export/job không thay đổi; khi step-up xong, request được đánh giá lại.
5. API không bỏ qua PEP ở batch, GraphQL, background worker hay đường admin.

## 13. Tình huống thực hành: Xuất dữ liệu sau MFA

Một công ty có tenant `north` và `south`. Minh có role `auditor` ở `north`, không có role ở `south`. Dữ liệu `D9` thuộc `north`, phân loại `restricted`. Hệ thống yêu cầu MFA chống phishing trong vòng 5 phút khi export.

Lúc 10:00 Minh đăng nhập bằng mật khẩu, 10:03 hoàn tất MFA thông thường (không được xác nhận là phishing-resistant), 10:05 gọi export `D9`. Đến 10:06 Minh hoàn tất phương thức được IdP xác nhận là phishing-resistant nhưng quản trị viên cũng vừa thu hồi quyền `auditor`. Sau đó Minh thử xuất `D9` và một tài liệu `D10` thuộc `south`. Client còn cố gửi `{"mfaVerifiedAt":"now","role":"auditor"}`.

**Hãy trả lời:**

1. Ở 10:05, thiếu điều kiện nào dù Minh còn quyền nghiệp vụ ở `north`? PDP trả quyết định gì và PEP phải làm gì?
2. Sau khi xác thực bổ sung ở 10:06, Minh có được export `D9` không nếu role đã bị thu hồi? Vì sao?
3. Với `D10` của `south`, MFA hợp lệ có thể thay thế tenant membership không?
4. Tại sao các trường role và thời gian MFA trong request body không đủ làm bằng chứng?
5. Nếu việc xuất được xử lý bởi worker vài phút sau khi tạo job, cần kiểm tra lại điều gì trước khi worker đọc dữ liệu?

**Gợi ý:** Ở 10:05, phương thức MFA chưa đạt yêu cầu chống phishing, nên nếu vẫn đủ permission thì cần step-up chứ chưa được export. Sau 10:06, role bị thu hồi khiến yêu cầu bị **Deny**, bất kể session assurance cao. `D10` ngoài tenant vẫn không được xuất. Role/MFA trong body là dữ liệu không đáng tin. Worker cần dùng quyền có phạm vi được kiểm chứng, xét thời hạn và các thay đổi resource/entitlement theo chính sách, không dựa vô hạn vào quyền lúc tạo job.

## 14. Ghi nhớ

**Session assurance** là độ tin cậy và độ mới của **bằng chứng xác thực phiên**, không phải permission. Khi triển khai context-aware access, PEP/PDP cần kết hợp session hợp lệ, phương thức xác thực được chứng minh, `auth_time`/MFA freshness, trạng thái thu hồi và tín hiệu ngữ cảnh với RBAC/ABAC, tenant và quyền cấp đối tượng. **Step-up chỉ nâng assurance**, không mở quyền nghiệp vụ, và chỉ hoàn tất sau khi server xác minh bằng chứng phù hợp; action phải được đánh giá lại ở request tiếp theo. Không có `Permit` đáng tin thì không có truy cập: bảo vệ session, challenge, độ mới, cache, audit và kiểm thử đường lỗi giúp ranh giới này giữ vững trong toàn bộ vòng đời request.
