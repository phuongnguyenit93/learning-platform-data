# MFA state: trạng thái xác thực đa yếu tố trong phân quyền theo ngữ cảnh

Một nhân viên đăng nhập vào ứng dụng báo cáo bằng mật khẩu và có đăng ký ứng dụng tạo mã OTP. Nhân viên được phép xem dữ liệu tổng hợp, nhưng khi yêu cầu **xuất dữ liệu lương** hệ thống yêu cầu xác thực đa yếu tố vừa thực hiện trong vòng 5 phút. Nếu backend chỉ đọc cờ `mfaEnabled=true` rồi cho phép xuất file, yêu cầu nhạy cảm có thể được thực hiện dù người dùng **chưa hoàn thành MFA trong phiên hiện tại**.

Ngược lại, một người đã hoàn thành MFA từ hôm trước có thể không đáp ứng điều kiện xác thực **đủ mới** để thay đổi quyền quản trị hôm nay. Một mã OTP đã nhập thành công cũng không tự chứng minh người đó được quyền trên tài nguyên của tenant khác.

Đây là lý do **MFA state** (trạng thái xác thực đa yếu tố) là một thuộc tính ngữ cảnh quan trọng khi ra quyết định authorization. Bài này hướng dẫn cách biểu diễn, xác minh và sử dụng trạng thái MFA trong mô hình **subject–action–resource–context**, đồng thời giữ ranh giới rõ ràng giữa **xác thực** và **cấp quyền**.

## 1. MFA state là gì và không phải là gì?

**Multi-Factor Authentication (MFA)** yêu cầu bằng chứng thuộc ít nhất hai loại yếu tố xác thực độc lập phù hợp, thường gồm:

- **Điều người dùng biết:** mật khẩu, PIN.
- **Điều người dùng sở hữu:** thiết bị hoặc bộ xác thực tạo mã dùng một lần, khóa bảo mật.
- **Đặc điểm người dùng:** yếu tố sinh trắc học dùng trong cơ chế xác thực phù hợp.

Hai mật khẩu khác nhau **không phải** hai loại yếu tố. Có đăng ký một phương thức OTP nhưng chưa sử dụng nó trong phiên này **không có nghĩa** yêu cầu đã được xác thực đa yếu tố.

Một số hệ thống sử dụng bộ xác thực đa yếu tố tích hợp, chẳng hạn một khóa bảo mật cần xác minh người dùng bằng PIN hoặc sinh trắc học. Khi thiết kế chính sách, cần xem **bằng chứng xác thực thực tế** và mức bảo đảm đã được bộ xác thực/nhà cung cấp danh tính xác minh, không đếm tùy ý số giao diện nhập liệu.

### Bốn trạng thái dễ bị nhầm lẫn

| Trạng thái hoặc thuộc tính | Câu hỏi nó trả lời | Có đủ để cho action nhạy cảm? |
| --- | --- | --- |
| **MFA enrolled / configured** | Tài khoản đã đăng ký phương thức MFA chưa? | **Không.** Chỉ nói có phương thức sẵn sàng sử dụng |
| **MFA challenged / pending** | Hệ thống đã phát yêu cầu xác thực bổ sung chưa? | **Không.** Chưa có bằng chứng thành công |
| **MFA verified / satisfied** | Người dùng đã hoàn tất kiểm tra MFA đáng tin trong một ngữ cảnh xác định chưa? | Có thể là **một điều kiện**, chưa đủ để cấp quyền |
| **MFA fresh / assurance sufficient** | Lần kiểm tra đó còn đủ mới và đạt mức bảo đảm theo action hiện tại không? | Chỉ thỏa **điều kiện MFA**; vẫn phải xét quyền hành động, resource và tenant |

Ngoài ra, hệ thống có thể lưu dấu việc yếu tố đã **bị thu hồi**, hết hiệu lực, phiên bị đăng xuất hoặc bằng chứng không còn đáng tin. Do đó trạng thái MFA không nên được rút gọn thành một boolean vĩnh viễn của user.

Ví dụ:

```text
user.mfaEnabled = true           // Đã đăng ký MFA, chưa chứng minh đã dùng.
session.mfaVerifiedAt = null     // Phiên chưa hoàn tất MFA.
stepUpChallenge.status = pending // Đang chờ; tuyệt đối chưa được Permit.

session.mfaVerifiedAt = 10:00    // Bằng chứng đã hoàn thành lúc 10:00.
request.now = 10:04             // Có thể còn mới cho action đòi <= 5 phút.
request.now = 10:20             // Hết điều kiện freshness 5 phút.
```

Ngưỡng 5 phút chỉ là **quy tắc giả định của ứng dụng minh họa**, không phải giới hạn bắt buộc chung cho mọi hệ thống.

## 2. MFA state thuộc nhóm context attribute của ABAC

Trong **Attribute-Based Access Control (ABAC)**, quyết định phân quyền có thể phụ thuộc các thuộc tính:

```text
authorize(subject, action, resource, context)
    -> PERMIT | DENY | INDETERMINATE
```

| Thành phần | Ví dụ thuộc tính | Vai trò trong quyết định |
| --- | --- | --- |
| **Subject** | `userId`, membership, role, clearance | Người gọi là ai, thuộc tenant/nhóm nào? |
| **Action** | `report.read`, `report.export`, `member.role.assign` | Thao tác nào, yêu cầu bảo đảm gì? |
| **Resource** | `reportId`, `tenantId`, `classification`, `state` | Tài nguyên cụ thể nào, có nhạy cảm không? |
| **Context** | `mfaVerifiedAt`, mức assurance, session, thời gian hiện tại | Yêu cầu có bằng chứng xác thực bổ sung đủ mới và đúng ngữ cảnh không? |

Chính sách có thể viết:

```text
ALLOW report.export nếu:
  user có membership active trong tenant của report
  AND role/action permission cho phép export
  AND user có quyền trên report cụ thể
  AND classification và trạng thái resource phù hợp
  AND purpose xuất dữ liệu đã được duyệt
  AND MFA assurance đạt yêu cầu của action
  AND MFA đủ mới, gắn với đúng user và phiên
  AND các obligation bắt buộc đã được thực thi

Nếu một điều kiện bắt buộc không được chứng minh => không xuất báo cáo.
```

**MFA không phải permission.** Một attacker đã kiểm soát tài khoản của tenant A và hoàn thành MFA vẫn không được xem báo cáo tenant B. Tương tự, một viewer hoàn thành MFA không tự có quyền `report.export` vốn chỉ dành cho analyst.

### MFA và RBAC/ABAC phối hợp như thế nào?

**RBAC** kiểm tra role có action cơ sở hay không; **ABAC** kiểm tra thuộc tính resource và context, trong đó MFA state có thể là một điều kiện. Quyền cấp từng đối tượng hoặc quan hệ nhóm tiếp tục giới hạn **resource nào** được dùng.

```mermaid
flowchart TD
    A["Request: report.export R-17"] --> B["Xác thực subject và membership"]
    B --> C{"Role có export? Đúng tenant/object?"}
    C -- "Không" --> D["DENY; không tiết lộ dữ liệu"]
    C -- "Có" --> E{"Resource và purpose hợp lệ?"}
    E -- "Không" --> D
    E -- "Có" --> F{"MFA state đủ mới, đúng session, đủ assurance?"}
    F -- "Không, có thể bổ sung" --> G["STEP_UP_REQUIRED; chưa export"]
    F -- "Không thể xác minh do lỗi" --> H["INDETERMINATE; fail closed"]
    F -- "Có" --> I["PERMIT nếu mọi policy khác thỏa"]
    I --> J["PEP hoàn thành audit/masking/obligation"]
    J --> K["Chỉ sau đó mới cấp dữ liệu"]
```

Đánh giá **quyền cơ sở** trước khi yêu cầu step-up giúp tránh phát tín hiệu cho người hoàn toàn không có quyền. Ví dụ người tenant B hỏi report R-17 của A nên nhận phản hồi từ chối/không tiết lộ tài nguyên, chứ không nhận lời nhắc MFA có thể xác nhận sự tồn tại của report A.

## 3. Mô hình trạng thái: enrolled, challenge, verified, stale, revoked

Một mô hình đơn giản của quy trình MFA:

```mermaid
stateDiagram-v2
    [*] --> no_evidence
    no_evidence --> challenge_pending: action cần step-up
    challenge_pending --> verified: xác minh thành công
    challenge_pending --> no_evidence: thất bại/hết hạn/hủy
    verified --> stale: vượt giới hạn freshness
    verified --> invalid: session/grant/bằng chứng bị thu hồi
    stale --> challenge_pending: yêu cầu step-up mới
    invalid --> challenge_pending: bắt đầu lại theo policy
    verified --> verified: request tiếp theo khi còn hiệu lực
```

Sơ đồ thể hiện **bằng chứng MFA cho phiên/yêu cầu**, không phải các trạng thái tài khoản bắt buộc. Trạng thái **enrolled** thường được quản lý độc lập: user có thể đang enrolled nhưng không có bằng chứng `verified` đủ điều kiện; hoặc có nhiều authenticator với assurance khác nhau.

Các mốc cần định nghĩa rõ:

- **`verifiedAt`:** thời điểm phương thức MFA được xác minh thành công theo nguồn đáng tin.
- **`expiresAt`:** thời hạn bằng chứng/phiên mà hệ thống cho phép dùng, có thể sớm hơn freshness.
- **`now`:** thời điểm tin cậy phía server khi đánh giá.
- **`assurance`:** mức bảo đảm hoặc loại phương thức đã được verifier chứng minh theo chính sách.
- **Session binding:** bằng chứng thuộc đúng user và phiên/thiết bị/ngữ cảnh được ủy quyền sử dụng.
- **Revocation:** khi phiên, authenticator hoặc grant bị vô hiệu hóa, bằng chứng liên quan cần được xử lý theo chính sách.

Có thể tính “fresh” như sau:

```text
fresh =
  evidence tồn tại và được xác minh đáng tin
  AND evidence.userId == authenticatedUser.id
  AND evidence.sessionId == currentSession.id
  AND now >= verifiedAt
  AND now < expiresAt
  AND (now - verifiedAt) <= maxAgeForAction
```

Cần kiểm soát độ lệch đồng hồ và dữ liệu thời gian bất thường; không lấy `Date.now()` ở trình duyệt hoặc timestamp được client tự khai làm bằng chứng MFA.

## 4. Mức assurance và khả năng chống phishing

Không phải mọi phương thức MFA có mức đảm bảo giống nhau, dù tất cả đều có thể đáp ứng chính sách MFA thông thường khi được triển khai đúng.

| Phương thức / tín hiệu | Bằng chứng có thể cung cấp | Lưu ý khi dùng trong policy |
| --- | --- | --- |
| **TOTP trên authenticator** | Mã dùng một lần từ yếu tố sở hữu kết hợp yếu tố còn lại | Có thể bị phishing; phải xác minh, giới hạn thử sai và chống replay |
| **SMS OTP** | Mã gửi đến số điện thoại đã đăng ký | Có rủi ro chuyển số/SIM swap, phishing; không mặc định mức bảo đảm cao |
| **WebAuthn/FIDO2** | Xác thực mật mã khóa công khai với kiểm tra origin/RP/challenge phù hợp | Có thể đạt tính chống phishing theo đặc tính giao thức khi **verifier triển khai và đánh giá đúng** |
| **Push approval** | Người dùng phản hồi thách thức trên thiết bị đã đăng ký | Cần phòng chống push fatigue, phê duyệt nhầm và phishing |
| **Recovery code** | Cơ chế khôi phục truy cập | Không tự coi tương đương lần MFA mạnh nếu policy không cho phép |
| **Remembered device** | Tín hiệu thiết bị từng được tin cậy | Không mặc nhiên là MFA vừa thực hiện hoặc đủ bảo đảm cho action nhạy cảm |

**Phishing-resistant** không phải một nhãn boolean client muốn đặt là được. Nếu chính sách yêu cầu mức chống phishing, server hoặc nhà cung cấp danh tính tin cậy phải kiểm tra phương thức, tham số giao thức và các điều kiện để xác định mức assurance.

Ví dụ với WebAuthn, verifier phải kiểm tra bằng chứng mật mã, challenge, credential, RP ID, origin và trạng thái xác minh người dùng theo thiết kế. Không được coi sự hiện diện của chữ `webauthn` trong payload là bằng chứng chắc chắn.

### Không đồng nhất “đăng nhập bằng MFA” và “MFA mới”

Một token có thể có claim về phương thức xác thực, nhưng được phát hành hoặc làm mới lâu sau lần MFA gốc. Chính sách đòi MFA trong 5 phút cần **mốc thời gian đáng tin của sự kiện MFA**, không đơn thuần:

- Thời điểm `iat` của access token.
- Thời điểm refresh token mới được tạo.
- Thời điểm request HTTP đi tới server.
- Cờ `mfaEnabled` trên hồ sơ người dùng.

Trong OpenID Connect, các tín hiệu như `acr`, `amr`, `auth_time` có thể hỗ trợ xác định ngữ cảnh xác thực **nếu** issuer và hợp đồng claims được tin cậy. Nhưng ngữ nghĩa và mức độ sẵn có tùy IdP. Không tự suy rằng `auth_time` luôn là thời điểm MFA gần nhất hoặc mọi giá trị `amr` đều đồng nghĩa MFA đã được hoàn tất trong cửa sổ freshness yêu cầu.

Khi không đủ bằng chứng về độ mới, ứng dụng cần yêu cầu **step-up được xác minh** hoặc từ chối action, không tự suy Permit.

## 5. Khi nào yêu cầu MFA step-up?

**Step-up authentication** là bước yêu cầu bằng chứng xác thực bổ sung khi user đã có phiên nhưng một action mới có rủi ro cao hơn ngưỡng phiên hiện tại.

Một ma trận minh họa:

| Action | Rủi ro/ngữ cảnh | Chính sách MFA ví dụ |
| --- | --- | --- |
| `report.read` dữ liệu `internal` | Đọc trong phạm vi thông thường | Phiên đã xác thực đủ; không yêu cầu MFA mới |
| `report.export` dữ liệu `internal` | Tạo bản sao dữ liệu | MFA được xác minh trong 10 phút |
| `report.export` dữ liệu `restricted` | Xuất dữ liệu nhạy cảm | Phương thức chống phishing, bằng chứng trong 5 phút; có thể còn bị cấm bởi policy |
| `invoice.approve` hạn mức cao | Chuyển trạng thái tài chính | MFA mới và thẩm quyền duyệt, SoD |
| `member.role.assign` cấp role quản trị | Có thể mở rộng quyền user khác | MFA assurance cao, approval và scope |
| `account.recovery.change` | Thay phương thức khôi phục | MFA/reauth đáng tin, chống tự khóa tài khoản |

Đây chỉ là **ví dụ chính sách rủi ro**, không phải khuyến nghị thời hạn bắt buộc cho mọi tổ chức. Một hệ thống có thể yêu cầu MFA mới cho mọi thao tác nhạy cảm, hoặc yêu cầu các phương thức khác nhau theo ngành và quy định.

### Step-up không thể cấp thêm permission

Nếu user không có `report.export`, hệ thống không nên gửi challenge rồi cho phép sau khi MFA thành công. Thứ tự:

1. **Kiểm tra quyền cơ sở** trên đúng resource, tenant và action.
2. Nếu có quyền nhưng bằng chứng MFA chưa đủ, trả trạng thái **cần step-up** mà **chưa thực hiện action**.
3. Người dùng hoàn thành challenge bằng phương thức hợp lệ.
4. Server kiểm tra bằng chứng, liên kết vào **đúng principal/session** và ghi thời điểm đáng tin.
5. **Đánh giá lại toàn bộ authorization** trước khi thực hiện action, vì membership, trạng thái resource hoặc policy có thể đã đổi.

Nếu user quay lại sau 10 phút, không được mặc định dùng lại quyết định Permission trước step-up mà không đánh giá lại.

### Bảo vệ challenge và hành động sau step-up

Cần chống trường hợp attacker lợi dụng một challenge MFA đúng để thực hiện một thao tác khác:

- Chỉ phát challenge sau khi đã xác định một phiên/chủ thể hợp lệ và đủ quyền cơ sở.
- Dùng nonce/challenge không đoán được, thời hạn ngắn, giới hạn lần thử và kiểm soát replay.
- Ràng buộc bằng chứng với phiên/người dùng; với thao tác đặc biệt quan trọng, cân nhắc ràng buộc với action/resource hoặc mã giao dịch.
- Không đặt token xác thực, challenge secret hoặc mã OTP vào log hoặc query string.
- Không xem việc client đóng cửa sổ/challenge pending là MFA thành công.
- Kiểm soát đồng thời và idempotency: sau MFA thành công, thao tác chuyển tiền/approve không được tự chạy hai lần do retry.
- Hạn chế “remember device” hoặc fallback sang phương thức yếu khi chính sách action yêu cầu assurance cao hơn.

Step-up làm tăng **độ tin cậy vào người gọi**, chứ không thay thế phê duyệt nghiệp vụ hoặc phân tách trách nhiệm.

## 6. Luồng server-side: từ request đến step-up rồi thực thi

Ví dụ API `POST /reports/R-17/export`:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API / PEP
    participant ATTR as Identity + resource store
    participant PDP as Policy
    participant IDP as MFA verifier / IdP
    participant EXP as Export service
    U->>API: Export R-17
    API->>ATTR: Xác minh user, tenant, role, report, session
    ATTR-->>API: Thuộc tính đáng tin
    API->>PDP: Subject + report.export + resource + MFA state
    alt Không có quyền hoặc sai tenant
        PDP-->>API: DENY
        API-->>U: Không thực thi / không tiết lộ resource
    else Có quyền nhưng MFA chưa đủ mới
        PDP-->>API: STEP_UP_REQUIRED
        API-->>U: Yêu cầu MFA (chưa export)
        U->>IDP: Hoàn thành challenge
        IDP-->>API: Bằng chứng đã được xác minh
        API->>ATTR: Xác nhận session, bằng chứng và resource hiện tại
        API->>PDP: Đánh giá lại policy với MFA state mới
        PDP-->>API: PERMIT hoặc DENY
        opt Chỉ khi PERMIT hợp lệ
            API->>EXP: Tạo tệp riêng tư và thực thi obligations
            EXP-->>API: Export hợp lệ
            API-->>U: Cấp quyền tải tệp
        end
    else Không thể đánh giá hoặc verifier lỗi
        PDP-->>API: INDETERMINATE
        API-->>U: Lỗi an toàn, không xuất
    end
```

Trong kiến trúc thật, IdP thường xác minh challenge trước, sau đó API kiểm tra **token/phiên mới hoặc trạng thái phiên server-side**. Sơ đồ chỉ mô tả trách nhiệm; không có nghĩa IdP có thể gửi một callback không xác thực để tự đổi `mfaVerified=true`.

Mọi kết quả không phải **Permit hợp lệ** đều **không được thực thi action**. Không có ngoại lệ “nếu MFA service down thì bỏ qua” đối với quyền nhạy cảm.

## 7. TypeScript: mô hình MFA evidence và policy ngữ cảnh

Ví dụ sau xây dựng một bộ policy đơn giản cho báo cáo nhiều tenant. Quy tắc minh họa:

- `viewer` chỉ đọc; `analyst` được đọc và xuất.
- User phải thuộc đúng tenant và dự án của report.
- Report `restricted` cần clearance phù hợp.
- Chỉ xuất report đã `published` và có purpose được phê duyệt.
- Export `internal` cần MFA trong **10 phút**.
- Export `restricted` cần assurance `phishing_resistant` trong **5 phút**.
- Bằng chứng MFA phải gắn với **đúng subject, session và tenant** và còn hạn.
- Khi dịch vụ tải bằng chứng MFA lỗi, trả `INDETERMINATE` và **không thực thi**.

### 7.1. Khai báo thuộc tính

```ts
type Action = "report.read" | "report.export";
type Role = "viewer" | "analyst";
type Classification = "internal" | "restricted";
type MfaAssurance = "mfa" | "phishing_resistant";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
  clearance: Classification;
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: Classification;
  state: "draft" | "published";
  version: number;
};

type VerifiedMfaEvidence = {
  userId: string;
  sessionId: string;
  tenantId: string;
  verifiedAtMs: number;
  expiresAtMs: number;
  assurance: MfaAssurance;
  // Chỉ được xây bởi verifier/IdP và mã server đáng tin.
};

type Context = {
  nowMs: number;
  sessionId: string;
  approvedExportPurpose: boolean;
  mfaEvidence: VerifiedMfaEvidence | null;
  mfaEvidenceLoadFailed: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | {
      effect: "STEP_UP_REQUIRED";
      reason: string;
      requiredAssurance: MfaAssurance;
    }
  | { effect: "INDETERMINATE"; reason: string };

const rolePermissions: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
};

const classificationLevel: Record<Classification, number> = {
  internal: 0,
  restricted: 1,
};

const MFA_AGE_INTERNAL_MS = 10 * 60 * 1000;
const MFA_AGE_RESTRICTED_MS = 5 * 60 * 1000;

const deny = (reason: string): Decision => ({ effect: "DENY", reason });
const unknown = (reason: string): Decision => ({
  effect: "INDETERMINATE", reason,
});
```

**Chú ý:** `VerifiedMfaEvidence` không được tạo bằng cách ép kiểu một object do client gửi. TypeScript type không tự xác minh chữ ký, challenge, phương thức MFA, độ mới hoặc session. Dữ liệu phải được tải từ verifier/IdP và được kiểm tra tại runtime ở ranh giới tin cậy.

### 7.2. Hàm kiểm tra MFA đủ mới và mức assurance

```ts
function mfaSatisfies(
  evidence: VerifiedMfaEvidence | null,
  subject: Subject,
  context: Context,
  required: MfaAssurance,
  maxAgeMs: number,
): boolean {
  if (!evidence) return false;

  const samePrincipalAndSession =
    evidence.userId === subject.id &&
    evidence.tenantId === subject.tenantId &&
    evidence.sessionId === context.sessionId;
  if (!samePrincipalAndSession) return false;

  if (!Number.isSafeInteger(evidence.verifiedAtMs) ||
      !Number.isSafeInteger(evidence.expiresAtMs) ||
      !Number.isSafeInteger(context.nowMs)) return false;

  if (evidence.verifiedAtMs > context.nowMs ||
      evidence.expiresAtMs <= context.nowMs ||
      evidence.expiresAtMs <= evidence.verifiedAtMs ||
      context.nowMs - evidence.verifiedAtMs > maxAgeMs) {
    return false;
  }

  if (required === "phishing_resistant" &&
      evidence.assurance !== "phishing_resistant") {
    return false;
  }
  return evidence.assurance === "mfa" ||
         evidence.assurance === "phishing_resistant";
}
```

Trong code thực, cần giới hạn thời hạn và nguồn gốc timestamp trong lúc phát bằng chứng. Nếu dữ liệu `expiresAtMs` có thể do client quyết định, attacker có thể đẩy hạn xa và làm sai mô hình. Cũng cần quản lý việc thu hồi phiên và bằng chứng theo chính sách thay vì chỉ dựa vào phép trừ thời gian.

### 7.3. PDP: kiểm tra quyền trước, sau đó xét MFA state

```ts
function authorizeReport(
  subject: Subject | null,
  action: Action,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active) return deny("NO_ACTIVE_SUBJECT");
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");
  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  // Action không được cấp thì MFA cũng không thể biến thành Permit.
  if (rolePermissions[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  if (!subject.projectIds.includes(report.projectId)) {
    return deny("RESOURCE_SCOPE_DENIED");
  }

  const userLevel = classificationLevel[subject.clearance];
  const resourceLevel = classificationLevel[report.classification];
  if (userLevel === undefined || resourceLevel === undefined ||
      userLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Với mọi action đều phải có thời gian server đáng tin nếu dùng
  // nó cho quyết định liên quan phiên/chính sách.
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return unknown("INVALID_TRUSTED_TIME");
  }

  if (action === "report.read") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (report.state !== "published") {
    return deny("REPORT_NOT_EXPORTABLE");
  }
  if (!context.approvedExportPurpose) {
    return deny("PURPOSE_NOT_APPROVED");
  }

  // Không có dữ liệu MFA là khác với lỗi dịch vụ MFA.
  if (context.mfaEvidenceLoadFailed) {
    return unknown("MFA_EVIDENCE_UNAVAILABLE");
  }

  const restricted = report.classification === "restricted";
  const requiredAssurance: MfaAssurance =
    restricted ? "phishing_resistant" : "mfa";
  const maxAgeMs = restricted
    ? MFA_AGE_RESTRICTED_MS
    : MFA_AGE_INTERNAL_MS;

  if (!mfaSatisfies(
    context.mfaEvidence, subject, context,
    requiredAssurance, maxAgeMs,
  )) {
    return {
      effect: "STEP_UP_REQUIRED",
      reason: "MFA_NOT_FRESH_OR_INSUFFICIENT",
      requiredAssurance,
    };
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Hàm trên là một **PDP minh họa**. Nếu ứng dụng có quyền cấp theo đối tượng/ACL riêng, hàm cũng phải kiểm tra **grant đúng action và report ID**. Ví dụ hiện dùng membership dự án làm phạm vi object-level; đây là quy tắc nghiệp vụ giả định, không có nghĩa project membership luôn đủ trong mọi sản phẩm.

Điểm đáng chú ý là nhánh `STEP_UP_REQUIRED` chỉ được trả **sau** khi user đủ điều kiện role, tenant, project, clearance, trạng thái resource và purpose. Một user không có quyền không được yêu cầu MFA rồi coi như đã được cấp thêm quyền.

### 7.4. PEP: endpoint export phải dừng khi thiếu MFA

```ts
async function exportReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const membership = await loadVerifiedMembership({
      userId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!membership) return forbidden();

    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: membership.tenantId,
    });
    if (!report) return notFound();

    const approvedPurpose = await loadApprovedExportPurpose({
      userId: principal.id,
      reportId: report.id,
      tenantId: report.tenantId,
    });

    // Hàm dưới tải evidence CHỈ từ session/IdP đáng tin; lỗi sẽ
    // throw và khiến endpoint fail closed, không tự giả định MFA đạt.
    const mfaEvidence = await loadTrustedMfaEvidence({
      principalId: principal.id,
      sessionId: principal.sessionId,
    });

    const context: Context = {
      nowMs: Date.now(),
      sessionId: principal.sessionId,
      approvedExportPurpose: approvedPurpose,
      mfaEvidence,
      mfaEvidenceLoadFailed: false,
    };

    const decision = authorizeReport(
      membership, "report.export", report, context,
    );

    if (decision.effect === "DENY") return forbidden();
    if (decision.effect === "INDETERMINATE") {
      return serviceUnavailable();
    }
    if (decision.effect === "STEP_UP_REQUIRED") {
      // Sinh challenge server-side gắn với session + yêu cầu;
      // không tạo file và không cấp URL tải.
      return await issueStepUpChallenge({
        principalId: principal.id,
        sessionId: principal.sessionId,
        action: "report.export",
        resourceId: report.id,
        requiredAssurance: decision.requiredAssurance,
      });
    }

    // Chỉ đến đây nếu chính sách đã ALLOW.
    const draft = await createPrivateExport(report, membership);
    await writeMandatoryExportAudit({
      actorId: principal.id,
      action: "report.export",
      reportId: report.id,
      tenantId: report.tenantId,
    });

    return await releaseAuthorizedExport(draft, principal.id);
  } catch (error) {
    await recordOperationalFailureSafely(error);
    return serviceUnavailable(); // Không phát dữ liệu khi lỗi.
  }
}
```

Đoạn code là **pseudocode** theo phong cách TypeScript: `authenticate`, `loadTrustedMfaEvidence`, `issueStepUpChallenge` và các helper hạ tầng cần được triển khai. Server phải xác minh tất cả giá trị nhận từ mạng/IdP ở runtime.

Khi người dùng hoàn thành step-up, một **request mới** phải đi lại qua luồng kiểm tra role, tenant, resource, purpose và MFA. Không được lưu quyết định Allow trước MFA rồi chạy export vô điều kiện từ callback xác thực. Challenge thành công **chỉ làm thay đổi trạng thái assurance hợp lệ**, không tự hoàn thành authorization.

Lưu ý rủi ro cạnh tranh: nếu report bị di chuyển tenant, bị đổi classification hoặc user bị thu hồi membership sau lúc policy kiểm tra, thao tác export còn phải bảo đảm mức nhất quán được yêu cầu trước khi phát dữ liệu. Với job nền, cần xem quyền còn hợp lệ tại thời điểm worker thực thi.

## 8. Những nguồn dữ liệu MFA có thể tin cậy

**Không được nhận MFA state trực tiếp từ body/header của người dùng**:

```json
{
  "action": "report.export",
  "mfaPassed": true,
  "mfaLevel": "phishing_resistant",
  "mfaVerifiedAtMs": 1795859700000
}
```

Client có thể tự sửa mọi trường trong payload đó. Đây không phải bằng chứng MFA.

Nguồn dữ liệu tin cậy có thể là:

- **Phiên server-side:** sau khi verifier hoàn thành MFA, server cập nhật trạng thái phiên đã được bảo vệ; request tiếp theo đối chiếu user, session và expiry.
- **Token xác thực từ IdP:** chỉ dùng sau khi xác minh chữ ký, issuer, audience, thời gian hiệu lực và **ngữ nghĩa assurance claims** theo hợp đồng của IdP.
- **Authentication event store:** bản ghi sự kiện MFA có liên kết tin cậy với phiên, chủ thể và thời điểm.
- **Bằng chứng WebAuthn đã xác minh:** server/IdP đã kiểm tra challenge, RP/origin, credential và kết quả xác thực cần thiết trước khi tạo assurance evidence.

Không dùng **header do reverse proxy chưa đáng tin**, cookie dễ giả mạo, timestamp client hoặc log của frontend để đánh dấu trạng thái đã xác minh.

### Claim `acr`, `amr` và `auth_time`

Một số tích hợp OIDC có thể đưa thông tin về ngữ cảnh/phương thức xác thực vào token. Cần phân biệt:

| Claim | Mục đích khái quát | Không nên suy diễn |
| --- | --- | --- |
| `acr` | Ngữ cảnh hoặc lớp xác thực theo quy ước issuer | Không phải mọi giá trị đều đồng nghĩa phishing-resistant |
| `amr` | Thông tin phương thức xác thực theo quy ước issuer | Không đủ để suy lần MFA vừa diễn ra bao lâu nếu thiếu bằng chứng thời điểm |
| `auth_time` | Thời điểm xác thực người dùng theo semantics của IdP | Không mặc định là timestamp của **step-up mới nhất** |
| `iat` | Thời điểm token được phát hành | Token mới không chứng minh MFA mới |

Cần cấu hình và kiểm thử **IdP cụ thể**, bao gồm quá trình step-up và refresh token. Nếu không thể chứng minh thuộc tính đáp ứng policy, không nên tự áp default `mfa=true`.

## 9. Bảo vệ chống các đường bypass MFA state

| Lỗ hổng / sai sót | Vì sao nguy hiểm? | Kiểm soát |
| --- | --- | --- |
| Chỉ xem `user.mfaEnabled` | Có đăng ký nhưng chưa xác thực trong phiên | Dùng bằng chứng MFA đã xác minh, có thời điểm và session binding |
| Chấp nhận `mfaPassed=true` trong JSON | Client tự nâng mức assurance | Lấy state từ server/IdP tin cậy |
| Dựa vào `token.iat` để tính freshness | Refresh token có thể mới dù MFA cũ | Dùng thời điểm MFA có semantics đáng tin |
| Nhầm `auth_time` với lần step-up mới | Chính sách về độ mới có thể bị vượt | Xác minh hợp đồng claims và thời điểm MFA riêng |
| Coi SMS OTP và WebAuthn luôn tương đương | Không đáp ứng chính sách assurance cao | Định nghĩa mức assurance từ verifier |
| Step-up pending nhưng mở quyền | Chưa có bằng chứng thành công | Không Permit trước khi verify hoàn tất |
| Xong MFA rồi bỏ kiểm tra authorization | Quyền/tenant/resource có thể đổi hoặc user vốn thiếu quyền | Đánh giá lại toàn bộ chính sách sau step-up |
| Dùng bằng chứng session khác | Một tài khoản/phiên được hưởng kết quả của phiên khác | Ràng buộc user, session, tenant và thời hạn |
| Cùng một challenge tái sử dụng nhiều lần | Replay hoặc chuyển mục đích xác thực | Nonce một lần, TTL, ràng buộc giao dịch khi cần |
| MFA service timeout thì cấp phép | Lỗi trở thành Permit | Fail closed và xử lý lỗi vận hành |
| API export được bảo vệ, worker thì không | Job thực thi bằng service account bỏ qua context | Xác minh actor/delegation/MFA policy tại worker |
| Cache Permit chỉ gắn user | Dùng Permit read cho export hoặc report khác | Key theo action, resource, tenant và yếu tố liên quan |
| MFA quá cũ nhưng không làm mới state | Giới hạn step-up vô tác dụng | Freshness tại thời điểm action |
| Dùng global admin để sửa mọi tình huống | Bỏ qua tenant và SoD | RBAC/ABAC độc lập với MFA, exception có policy |
| Xem MFA là cơ chế chống CSRF | CSRF vẫn có thể gây action ngoài ý muốn | CSRF/session security và authorization riêng |

### Recovery và break-glass

Người dùng mất thiết bị MFA có thể cần khôi phục quyền truy cập. Đừng làm đường “khôi phục khi quên MFA” thành **cửa hậu cấp quyền mạnh hơn**. Quy trình recovery cần xác minh danh tính phù hợp, giới hạn scope, giám sát và audit, thường có bước kiểm soát riêng cho quyền nhạy cảm.

Trong tình huống khẩn cấp (*break-glass*), ngoại lệ phải là **chính sách tường minh** về actor, action, resource, thời hạn, lý do, phê duyệt và audit — không phải `catch { return ALLOW }` khi IdP hoặc MFA verifier không khả dụng.

## 10. MFA state trong tác vụ bất đồng bộ và nhiều tenant

### Background job sau step-up

Người dùng hoàn thành MFA tại 10:00 và yêu cầu tạo báo cáo PDF. Worker bắt đầu lúc 10:20. Nếu policy yêu cầu MFA “trong 5 phút trước khi phát file” thì **không thể tự lấy mốc MFA 10:00** làm căn cứ.

Cần xác định chính xác **thời điểm yêu cầu assurance**:

1. **Khi chấp nhận job:** chứng minh action gửi yêu cầu hợp lệ và lưu bằng chứng được bảo vệ theo policy.
2. **Khi worker đọc hoặc xuất dữ liệu:** kiểm tra lại quyền và điều kiện theo hợp đồng, đặc biệt nếu scope bị thu hồi.
3. **Khi cấp file tải:** quyền và session/link có thể phải được xác minh lại tùy mức bảo vệ dữ liệu.

Không nhất thiết mọi job phải yêu cầu người dùng hoàn thành MFA trong lúc worker đang chạy; có thể dùng **ủy quyền tác vụ có scope cụ thể, thời hạn ngắn, có ràng buộc và bằng chứng ban đầu**, nếu chính sách cho phép. Điều quan trọng là không để đặc quyền service account vô tình trở thành Permit chung cho mọi resource.

### Tenant và MFA không thay thế nhau

Giả sử Minh là tenant admin của A và hoàn thành MFA phishing-resistant. Minh gọi `POST /tenants/B/members/role`. Chính sách đúng phải **DENY** vì Minh không có thẩm quyền role assignment trong tenant B, dù MFA đã đạt mức cao nhất của hệ thống.

MFA tăng độ tin cậy của phiên; **tenant isolation, action permission, object scope và Separation of Duties** vẫn là ranh giới cấp quyền độc lập.

### Session thay đổi hoặc bị thu hồi

Một user đã step-up trên session S1, rồi đăng nhập ở S2 hoặc session S1 bị revoke. Nếu bằng chứng MFA chỉ gắn user ID, S2 có thể thừa hưởng assurance không phù hợp. Hãy ràng buộc evidence với ngữ cảnh đăng nhập cần thiết, đảm bảo logout/revoke và thay đổi authentication state vô hiệu hóa bằng chứng đúng theo chính sách.

## 11. Kiểm thử MFA state như một điều kiện authorization

Bộ test phải giữ nguyên **subject, action và resource** rồi thay **MFA state**, đồng thời thay tenant, permission và trạng thái resource để chứng minh MFA không tự cấp quyền.

Giả định:

```text
Lan: analyst active tenant A, project P-1, clearance restricted
R-17: tenant A, project P-1, internal, published
R-18: tenant A, project P-1, restricted, published
R-19: tenant B, project P-1, internal, published
R-20: tenant A, project P-2, internal, published

Độ mới: internal export tối đa 10 phút;
restricted export tối đa 5 phút và phishing-resistant.
```

| Ca | Yêu cầu và MFA state | Kết quả kỳ vọng |
| --- | --- | --- |
| 1 | Lan `report.read` R-17, chưa có MFA mới | **ALLOW** nếu policy read không yêu cầu MFA |
| 2 | Lan `report.export` R-17, chưa từng MFA trong phiên | **STEP_UP_REQUIRED**, không tạo export |
| 3 | Lan export R-17, TOTP đã xác minh 3 phút trước, đúng session | **ALLOW** nếu purpose và quyền khác hợp lệ |
| 4 | Lan export R-17, TOTP 11 phút trước | **STEP_UP_REQUIRED** |
| 5 | Lan export R-18 restricted, TOTP 1 phút trước | **STEP_UP_REQUIRED** vì chưa đủ assurance |
| 6 | Lan export R-18, WebAuthn phishing-resistant xác minh 2 phút trước | **ALLOW** nếu mọi điều kiện còn lại hợp lệ |
| 7 | Lan export R-18, evidence đủ mạnh nhưng 6 phút trước | **STEP_UP_REQUIRED** |
| 8 | Lan export R-18, evidence được xác minh ở session khác | **Không được Permit** từ evidence không khớp |
| 9 | Lan export R-18, evidence có user/tenant khác | **Không được Permit** |
| 10 | Lan export R-17, client gửi `mfaPassed=true` nhưng server chưa có evidence | **STEP_UP_REQUIRED**, bỏ qua cờ client |
| 11 | Lan export R-17, verifier/IdP timeout | **INDETERMINATE / fail closed**, không xuất |
| 12 | Lan export R-17, purpose chưa được duyệt dù MFA mới | **DENY** |
| 13 | Lan export R-19 tenant B dù MFA đủ mạnh | **DENY** |
| 14 | Lan export R-20 ngoài project scope, MFA đủ mạnh | **DENY** |
| 15 | Viewer tenant A export R-17, MFA đủ mạnh | **DENY** vì role không có export |
| 16 | Report đổi trạng thái từ published sang draft sau step-up | **Không xuất** nếu policy chỉ cho xuất published |
| 17 | User bị thu hồi membership sau MFA | **DENY** trên request mới |
| 18 | Session bị revoke nhưng evidence còn cached | **Không Permit** |
| 19 | Evidence.`verifiedAtMs` nằm trong tương lai | **Không Permit** |
| 20 | Evidence.`expiresAtMs` đã qua | **STEP_UP_REQUIRED** |
| 21 | Client đổi `iat` access token nhưng MFA cũ | Không được coi là MFA vừa thực hiện |
| 22 | Callback step-up bị gửi lặp hoặc challenge quá hạn | Không xác nhận thêm lần MFA trái hợp đồng |
| 23 | API export qua GraphQL/gRPC/worker | Cùng chính sách action và MFA theo ranh giới |
| 24 | Policy Permit nhưng audit/watermark bắt buộc lỗi | **Không phát dữ liệu/file** |
| 25 | Bulk export có resource tenant khác | MFA tốt không làm hợp lệ phần tử ngoài quyền |
| 26 | Hai request approve sau một lần step-up, cùng idempotency key | Không nhân đôi tác động nghiệp vụ |

### Mẫu kiểm thử TypeScript

```ts
test("MFA enrolled không thay thế MFA đã verify", () => {
  const decision = authorizeReport(
    analystTenantA, "report.export", internalPublishedReport,
    {
      nowMs: 1_800_000_000_000,
      sessionId: "S1",
      approvedExportPurpose: true,
      mfaEvidence: null,
      mfaEvidenceLoadFailed: false,
    },
  );

  expect(decision.effect).toBe("STEP_UP_REQUIRED");
});

test("MFA đúng nhưng tenant sai vẫn phải DENY", () => {
  const decision = authorizeReport(
    analystTenantA, "report.export", reportFromTenantB,
    verifiedExportContext,
  );
  expect(decision.effect).toBe("DENY");
});

test("Không xuất khi MFA verifier lỗi", async () => {
  mfaEvidenceProvider.failNextRead();
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(await exportFiles.countFor("R-17")).toBe(0);
});
```

Đây là **pseudocode kiểm thử**, các fixture/helper là giả định. Một test chỉ kiểm tra mã HTTP là chưa đủ nếu file đã được tạo công khai hoặc business action đã chạy trước khi phát lỗi. Cần xác minh **không có dữ liệu hay tác động phụ vượt quyền**.

## 12. Audit và vận hành MFA state

Audit cần phân biệt **kết quả xác thực MFA** với **quyết định authorization** và **kết quả thực thi nghiệp vụ**.

Ví dụ event về yêu cầu step-up:

```json
{
  "eventType": "AUTHORIZATION_STEP_UP_REQUIRED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-18",
  "requiredAssurance": "phishing_resistant",
  "reasonCode": "MFA_NOT_FRESH_OR_INSUFFICIENT",
  "policyVersion": "export-abac-v5",
  "correlationId": "req-741"
}
```

Sau đó có thể có các event riêng:

```text
MFA_CHALLENGE_ISSUED
MFA_CHALLENGE_VERIFIED        // Verifier xác nhận thành công.
AUTHORIZATION_DECIDED PERMIT // Đánh giá lại toàn bộ policy.
REPORT_EXPORT_COMMITTED      // Chỉ khi export thực sự hoàn thành.
```

Nếu MFA thất bại, bị khóa hoặc hết hạn, **không được ghi `MFA_CHALLENGE_VERIFIED`**. Nếu policy vẫn Deny sau khi MFA thành công, **không được ghi sự kiện export thành công**.

**Không ghi** OTP, recovery code, khóa mật mã, credential, token, cookie hoặc toàn bộ challenge vào log. Chỉ ghi metadata cần cho audit/điều tra theo quyền truy cập và thời gian lưu trữ phù hợp. Có thể theo dõi tỷ lệ step-up thất bại, challenge lặp, verifier timeout, sự kiện dùng bằng chứng từ session khác hoặc số lần action nhạy cảm bị chặn.

Cần phân biệt **lỗi MFA verifier** với **user không vượt qua MFA** để hỗ trợ vận hành và phản hồi phù hợp, nhưng cả hai đều không làm phát sinh Permit.

## 13. Bài tập tình huống

Một ứng dụng tài chính có chính sách:

- `invoice.read` được cấp theo tenant/project.
- `invoice.approve` yêu cầu role approver, hóa đơn ở `submitted`, không tự duyệt, MFA xác minh trong 5 phút.
- `invoice.bulk_pay` yêu cầu role finance_admin, đúng tenant và phạm vi hóa đơn, bằng chứng MFA mức phishing-resistant trong 3 phút.
- `member.role.assign` là action quản trị riêng, cần MFA mới và thẩm quyền gán role trong tenant.
- Khi verifier/IdP lỗi hoặc thiếu evidence bắt buộc, hệ thống không được tự Allow.

Dữ liệu:

- An là approver của tenant A, dự án P-1.
- Bình là finance_admin tenant A, được phép thanh toán P-1.
- C là hóa đơn tenant A, P-1, state `submitted`, do An tạo.
- D là hóa đơn tenant A, P-1, state `submitted`, do Lan tạo.
- E là hóa đơn tenant B.

**Hãy phân tích:**

| Yêu cầu | Kết quả và lý do |
| --- | --- |
| An duyệt C ngay sau MFA | **DENY** vì tự duyệt, dù MFA đủ mới |
| An duyệt D với MFA 2 phút trước | **ALLOW** nếu role/scope/trạng thái và điều kiện khác hợp lệ |
| An duyệt D với MFA 10 phút trước | **STEP_UP_REQUIRED**; chưa approve |
| An duyệt E thuộc tenant B | **DENY**; MFA không vượt ranh giới tenant |
| Bình thanh toán lô hợp lệ với MFA TOTP 1 phút trước | **STEP_UP_REQUIRED** nếu policy yêu cầu phishing-resistant |
| Bình thanh toán lô hợp lệ với phishing-resistant MFA 2 phút trước | **ALLOW** nếu từng hóa đơn đủ quyền và điều kiện khác hợp lệ |
| Bình thanh toán lô có một hóa đơn tenant B | **Không được thanh toán hóa đơn tenant B**, bất kể MFA |
| User không có `member.role.assign` hoàn thành step-up | **DENY**; MFA không tạo permission |
| MFA IdP không phản hồi khi người dùng xin quyền quản trị | **INDETERMINATE / không thực thi**, không bypass |

**Câu hỏi mở:** Một quản lý hoàn thành MFA lúc 09:00, phê duyệt một hóa đơn lúc 09:02; đến 09:10 người đó mở tab thứ hai để phê duyệt hóa đơn khác. Chỉ vì tab đầu đã thành công, tab thứ hai có được Permit không?

**Gợi ý:** Phải kiểm tra **MFA state theo phiên và độ mới tại 09:10**, không dựa vào việc tab đầu đã thành công. Với cửa sổ 5 phút, evidence 09:00 đã quá cũ. Ngoài ra, hóa đơn mới có thể khác tenant, người submit, trạng thái hoặc hạn mức, nên phải đánh giá lại mọi điều kiện authorization.

## Ghi nhớ

**MFA state** là **thuộc tính ngữ cảnh đã được xác minh** mô tả liệu yêu cầu có bằng chứng xác thực đa yếu tố **đủ mới, đủ mức assurance và đúng chủ thể/phiên** hay không. **Enrolled**, **challenge pending** và **verified** không thể dùng thay nhau; token mới hoặc cờ `mfaEnabled` cũng không chứng minh MFA vừa thực hiện. Chính sách phải kết hợp MFA với **RBAC, ABAC, action thực, quyền đối tượng, tenant isolation và trạng thái resource**. Khi cần step-up, **không thực thi action cho đến khi challenge thành công và toàn bộ quyền được đánh giá lại**. Nếu thiếu bằng chứng đáng tin hoặc dịch vụ xác minh lỗi, phải **fail closed**, đồng thời kiểm thử các đường bypass, xử lý job nền, audit và thu hồi phiên.
