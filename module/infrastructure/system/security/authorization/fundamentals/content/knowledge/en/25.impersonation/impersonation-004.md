# User consent: sự đồng ý của người dùng khi impersonation

Giả sử khách hàng Lan ở tenant A gặp lỗi hiển thị đơn hàng O-17. Hạnh, một nhân viên hỗ trợ, muốn mở giao diện **theo ngữ cảnh của Lan** để tìm nguyên nhân. Nếu hệ thống chỉ cho Hạnh bấm nút `Impersonate` vì Hạnh có role `support_agent`, Lan có thể bị truy cập dữ liệu mà không biết, không đồng ý và không có cơ chế kết thúc phiên hỗ trợ. Ngược lại, nếu API nhận `{ "consent": true, "targetUserId": "user-lan" }` từ trình duyệt của Hạnh rồi coi đó là bằng chứng Lan đã đồng ý, cơ chế này hoàn toàn có thể bị giả mạo.

Trong bài này, **user consent** là sự xác nhận có chủ đích, đủ thông tin, được ghi nhận từ **chính người dùng sẽ bị impersonate** (hoặc chủ thể được pháp luật/chính sách cho phép quyết định thay trong tình huống cụ thể) đối với **một hoạt động hỗ trợ rõ phạm vi**. Đây là **một điều kiện cần khi chính sách impersonation yêu cầu consent**, nhưng không phải giấy phép để nhân viên hỗ trợ vượt mọi quy tắc bảo mật.

> **Nguyên tắc trung tâm:** *Người dùng đồng ý* không đồng nghĩa *nhân viên hỗ trợ được cấp mọi quyền của người dùng*. Một phiên impersonation chỉ được thực thi khi đồng thời có **danh tính actor và target được xác minh, quyền hỗ trợ hợp lệ, consent phù hợp, tài nguyên/action đúng phạm vi, kiểm soát tenant và ngữ cảnh an toàn**.

Bài thuộc chương **Impersonation**, trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học vận dụng mô hình **subject–action–resource–context**, phân biệt xác thực với quyết định cấp quyền, kết hợp **RBAC, ABAC, object-level, tenant isolation**, thực thi ở **server**, quản trị phiên/chính sách, kiểm toán và kiểm thử các đường vượt quyền.

## 1. User consent giải quyết rủi ro gì?

Impersonation trong vận hành thường là khả năng **nhân viên được ủy quyền trải nghiệm ứng dụng dưới ngữ cảnh của một người dùng đích** để chẩn đoán, hỗ trợ hoặc khắc phục sự cố. Đây **không** nên là hành vi đăng nhập bằng mật khẩu của người dùng, sao chép cookie của họ hoặc biến nhân viên hỗ trợ thành chủ sở hữu tài khoản.

Các nguy cơ khi không quản lý consent:

- Support agent xem dữ liệu cá nhân hoặc dữ liệu nhạy cảm dù người dùng không biết.
- Tài khoản support bị chiếm quyền được dùng để mở hàng loạt tài khoản khách hàng.
- Một consent cho việc **xem trang** bị tái sử dụng để **sửa đơn, xuất file, đổi email hoặc cấp quyền**.
- Consent dành cho Hạnh được một nhân viên khác dùng vì cùng nhóm `support`.
- Người dùng thu hồi đồng ý nhưng phiên, token hoặc cache vẫn cho phép truy cập.
- UI tuyên bố “chỉ xem” nhưng API ngầm cho gọi các action ghi.
- Log chỉ ghi `user=Lan`, làm mất danh tính nhân viên đã thao tác.

Consent tạo ra một **tín hiệu ý chí và ranh giới đã được chấp nhận**, còn authorization bảo đảm ranh giới đó được tôn trọng về mặt kỹ thuật.

### Tình huống xuyên suốt

```text
Tenant A
  Lan: user-lan, chủ sở hữu đơn O-17 trong project P-10
  Hạnh: support agent có phân công xử lý case CS-501
  Case CS-501: hỗ trợ lỗi hiển thị O-17 cho Lan

Đề nghị:
  actor                 = agent-hanh
  target user           = user-lan
  tenant                = A
  case                  = CS-501
  action                = order.read
  resource              = O-17
  duration              = 30 phút
  mục đích              = chẩn đoán lỗi hiển thị

Không được đề nghị ngầm:
  order.update, order.export, payment.approve,
  role.grant, account.change_password, xem O-18,
  truy cập tenant B, hoặc dùng không thời hạn.
```

Các tên, thời gian và chính sách là **ví dụ đào tạo**, không phải mặc định bắt buộc cho mọi hệ thống.

## 2. Phân biệt bốn sự kiện thường bị nhầm

| Sự kiện | Bản chất | Có thể thay cho sự kiện nào? |
| --- | --- | --- |
| **Authentication** | Chứng minh Lan/Hạnh là ai bằng phiên hoặc bằng chứng xác thực hợp lệ | Không tự chứng minh có consent hay quyền hỗ trợ |
| **User consent** | Lan chấp nhận hoạt động hỗ trợ cụ thể, trong phạm vi và thời hạn mô tả | Không tự cấp role support hoặc quyền trên tài nguyên |
| **Operator authorization** | Hạnh có quyền `support.impersonate`, được phân công case và đủ điều kiện ABAC | Không tự chứng minh Lan đã đồng ý |
| **Resource/action authorization** | Yêu cầu đọc O-17 hợp lệ với tenant, object, field và action | Không mặc nhiên cho phép mở mọi resource khác |

Một quy trình an toàn yêu cầu các điều kiện bắt buộc cùng đúng:

```text
PERMIT support impersonation khi:
  authenticatedActor == supportAgent đã được xác minh
  AND supportAgent được phân công case đang mở
  AND targetUser đã được xác minh và thuộc đúng tenant
  AND userConsent là bản ghi xác nhận từ targetUser thật
  AND consent đúng agent, case, tenant, resource, action
  AND consent chưa hết hạn, chưa bị thu hồi
  AND supportSession active, ràng buộc vào consent hiện tại
  AND actor đáp ứng MFA / điều kiện ngữ cảnh theo policy
  AND target user có quyền nguồn đối với resource/action
  AND quyền hỗ trợ không vượt giới hạn chức năng cho phép
  AND không có DENY hoặc obligation chưa hoàn tất.
```

**Consent không tự xác lập cơ sở pháp lý cho việc xử lý dữ liệu.** Nghĩa vụ thông báo, quyền riêng tư, lưu trữ bằng chứng và quy định áp dụng phải được bộ phận có trách nhiệm xác định theo pháp luật/hợp đồng của từng sản phẩm. Bài này tập trung vào thiết kế authorization kỹ thuật.

## 3. Những danh tính phải được giữ riêng

Trong một phiên impersonation, ít nhất phải phân biệt:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `actorPrincipalId` | `agent-hanh` | Ai thực sự gửi request |
| `targetUserId` | `user-lan` | Người dùng có ngữ cảnh đang được hỗ trợ |
| `consentedByUserId` | `user-lan` | Ai đã thực hiện thao tác xác nhận consent |
| `caseId` | `CS-501` | Sự vụ/nhu cầu hỗ trợ làm căn cứ |
| `supportSessionId` | `ss-901` | Phiên impersonation cụ thể |
| `consentId` | `uc-501` | Bằng chứng đồng ý đã được xác minh |
| `tenantId` | `A` | Ranh giới dữ liệu thực |
| `action` | `order.read` | Hành động thực do endpoint xác định |
| `resourceId` | `O-17` | Tài nguyên cụ thể được phép xem |

Nếu app ghi `request.user = user-lan` rồi dùng giá trị đó cho mọi audit, hệ thống có thể ghi sai rằng **Lan tự đọc O-17**. Actor vẫn là **Hạnh**; target vẫn là **Lan**. Có thể đưa `effectiveUserContext` vào lớp hiển thị hoặc bộ lọc dữ liệu, nhưng không được xóa provenance của actor.

### Không nhầm impersonation với delegation và account switching

- **Delegation:** chủ thể A có thể ủy quyền một action cho B theo grant; grant có scope và policy riêng. Không nhất thiết B dùng UI hoặc session “giống A”.
- **Impersonation:** B thực thi trong ngữ cảnh của A theo một cơ chế hỗ trợ/đại diện được giám sát; identity của B vẫn phải hiện diện.
- **Account switching:** người dùng chuyển giữa các tài khoản mà chính họ sở hữu và đã xác thực; không phải bằng chứng một người cho người khác impersonate.
- **Shared account:** nhiều người dùng chung mật khẩu; không cung cấp identity/audit riêng, không được xem là cơ chế thay thế an toàn cho impersonation.

Consent phải gắn với **đúng loại hoạt động**. Đồng ý hỗ trợ qua cuộc gọi hoặc chia sẻ màn hình không tự động đồng nghĩa đồng ý cho nhân viên đăng nhập theo ngữ cảnh và xem dữ liệu.

## 4. Consent “có ý nghĩa” cần thể hiện điều gì?

Màn hình đồng ý nên nêu rõ:

1. **Ai sẽ truy cập?** Tên hoặc định danh được trình bày của nhân viên/nhóm được phép; nếu consent chỉ dành cho Hạnh, backend phải khóa đúng `agent-hanh`.
2. **Tại sao?** Lý do liên quan case CS-501 và mục đích chẩn đoán.
3. **Thực hiện được gì?** Ví dụ “chỉ xem đơn O-17”, không thể đổi đơn hoặc tải file.
4. **Dữ liệu nào?** Tài nguyên/loại trường có thể được xem, mức masking phù hợp.
5. **Bao lâu?** Mốc hết hạn rõ ràng; có thể ngắn hơn theo policy.
6. **Ai biết và kiểm tra được?** Banner trong phiên, lịch sử truy cập, thông báo và audit.
7. **Làm sao từ chối, thu hồi hoặc kết thúc?** Người dùng phải có đường hành động tương ứng với quy trình đã mô tả.
8. **Điều gì xảy ra khi từ chối?** Hỗ trợ có thể chuyển sang cách chẩn đoán khác; không làm như thể việc từ chối tự tạo quyền truy cập.

Ví dụ một thông điệp dễ hiểu cho người dùng:

> “Nhân viên hỗ trợ Hạnh đang đề nghị **chỉ xem đơn O-17** trong tối đa **30 phút** để xử lý yêu cầu **CS-501**. Hạnh sẽ không thể sửa đơn, duyệt thanh toán hoặc truy cập đơn khác qua quyền này. Bạn có thể từ chối hoặc thu hồi đồng ý bất kỳ lúc nào trong mục hỗ trợ.”

Không dùng ngôn ngữ mơ hồ như “Bạn đồng ý cho chúng tôi truy cập tài khoản để cải thiện dịch vụ” rồi coi đó là consent cho tất cả action. Không tích sẵn hộp đồng ý, không giấu điều kiện trong nút “Tiếp tục”, không ép đồng ý để mở một chức năng không liên quan.

### Nếu đổi nhân viên hoặc mục đích?

Consent ban đầu dành cho `agent-hanh` không tự chuyển cho `agent-minh` khi case được phân công lại. Cần **re-consent** hoặc một chính sách scope nhóm được mô tả, ghi nhận và thực thi rõ ràng. Nếu tăng scope từ `order.read` sang `order.export`, đổi tài nguyên sang O-18 hoặc kéo dài thời hạn, phải đánh giá là **yêu cầu mới**, không sửa lén consent cũ.

## 5. Vòng đời consent và support session

Không nên dùng một boolean `userConsented=true` tồn tại vĩnh viễn. Một workflow có thể có:

```mermaid
stateDiagram-v2
    [*] --> requested: support mở case và gửi đề nghị
    requested --> declined: user từ chối
    requested --> approved: user xác nhận trong phiên thật
    requested --> expired: hết hạn đề nghị
    approved --> active_session: agent được phép kích hoạt
    approved --> revoked: user rút consent
    approved --> expired: hết hiệu lực
    active_session --> ended: agent/user kết thúc phiên
    active_session --> revoked: user rút consent
    active_session --> expired: consent/session hết hạn
    declined --> [*]
    revoked --> [*]
    expired --> [*]
    ended --> [*]
```

Trong một triển khai thực, `approved` có thể là trạng thái của **consent record**, còn `active_session` là trạng thái của **session riêng**. Một consent được xác nhận không đồng nghĩa agent đã bắt đầu phiên.

| Trạng thái | Ý nghĩa | Có được impersonate? |
| --- | --- | --- |
| `requested` | Đã gửi đề nghị, chưa có xác nhận của user | **Không** |
| `declined` | User từ chối | **Không** |
| `approved` | User đã xác nhận, còn đủ điều kiện | Chưa tự động; phải kiểm tra agent/session/policy |
| `active_session` | Session đã kích hoạt và vẫn hợp lệ | Chỉ action/resource đã được phép |
| `revoked` | User rút đồng ý hoặc hệ thống thu hồi | **Không** |
| `expired` | Hết hạn consent/session | **Không** |
| `ended` | Session kết thúc | **Không** |

Một lệnh `End session` phải hủy phiên hiện tại. Lệnh `Revoke consent` làm các phiên dựa trên consent đó mất hiệu lực theo hợp đồng thu hồi, kể cả khi agent chưa kết thúc UI.

### Thời hạn có nhiều lớp

```text
requestExpiresAt     = hạn user có thể phản hồi đề nghị
consentExpiresAt     = giới hạn hiệu lực đã được đồng ý
supportSessionExpiry = giới hạn mỗi phiên truy cập
caseClosedAt         = mốc case không còn mở
operatorSessionMfa   = độ mới bằng chứng MFA của agent
```

**Thời hạn hiệu lực cuối cùng là giao của các giới hạn**, không phải lấy mốc xa nhất. Ví dụ consent 30 phút nhưng support session tối đa 15 phút thì phải kích hoạt lại phiên hợp lệ nếu cần tiếp tục trong cửa sổ consent; nếu consent đã hết, phải xin lại.

## 6. Tạo bằng chứng consent đáng tin cậy

### Không tin xác nhận từ phía nhân viên hỗ trợ

Đoạn sau nguy hiểm:

```ts
// SAI: Hạnh có thể tự khai Lan đã đồng ý.
await db.supportSessions.create({
  agentId: authenticatedAgent.id,
  targetUserId: req.body.targetUserId,
  consented: req.body.userConsented === true,
});
```

Một banner “Đang hỗ trợ Lan” được vẽ trên frontend cũng không chứng minh Lan đã đồng ý.

### User phải xác nhận từ ngữ cảnh đã xác thực của chính họ

Quy trình gợi ý:

1. Hạnh đã đăng nhập, có role hỗ trợ, được phân công case CS-501 và chỉ được yêu cầu các action cho phép.
2. Server tạo **consent request** có ID/nonce ngẫu nhiên, gắn case, agent, target, tenant, action/resource, purpose, expiry.
3. Lan nhận thông báo **trong ứng dụng** và đăng nhập vào giao diện chính thức để xem đầy đủ đề nghị.
4. Server xác thực phiên của **Lan**, xác minh `principal.id == request.targetUserId`, tenant và trạng thái user.
5. UI cho Lan lựa chọn rõ **Đồng ý** hoặc **Từ chối**, kèm scope và thời hạn.
6. Server xử lý POST có bảo vệ CSRF/origin phù hợp, kiểm tra nonce/request version, trạng thái, expiry và hành động xác nhận thực.
7. Ghi consent, actor xác nhận, timestamp và scope **trong kho tin cậy**, với audit/outbox nhất quán.
8. Hạnh chỉ có thể kích hoạt session sau khi endpoint authorization kiểm tra lại toàn bộ điều kiện.

Email hoặc đường dẫn thông báo chỉ nên đưa Lan về **trang xác nhận an toàn**, không có nghĩa nhấp email tự động cấp consent. Tránh email link chứa token có thể bị forward để người khác đồng ý thay.

### Chống CSRF, XSS, clickjacking và consent phishing

- Nếu xác thực bằng cookie, endpoint xác nhận phải có chống **CSRF** phù hợp (token, SameSite, Origin/Referer theo thiết kế); không nhận một GET là hành vi approve.
- Dùng một thao tác **POST có chủ đích** sau khi xem nội dung đề nghị; không tự chấp nhận vì user mở trang hay email.
- Bảo vệ UI consent khỏi **XSS** và clickjacking; trang giả mạo hoặc thành phần nhúng không được lừa người dùng bấm một nút cấp quyền vô hình.
- Với dữ liệu nhạy cảm, có thể yêu cầu **reauthentication hoặc step-up MFA của user đích**, theo chính sách.
- Có rate limit và chống spam khi agent gửi nhiều đề nghị hoặc thay phiên.
- Không log OTP, cookie hoặc token thiết lập consent.

**MFA không đồng nghĩa consent**: Lan xác thực MFA chứng minh quyền kiểm soát phiên, nhưng vẫn phải có thao tác đồng ý **đúng nội dung đề nghị**. Ngược lại, có một click “Đồng ý” từ phiên bị giả mạo cũng chưa phải bằng chứng an ninh đủ mạnh.

## 7. Thiết kế bản ghi consent có scope rõ ràng

Bản ghi minh họa:

```json
{
  "consentId": "uc-501",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "targetUserId": "user-lan",
  "consentedByUserId": "user-lan",
  "grantedAgentId": "agent-hanh",
  "purposeCode": "UI_DIAGNOSTIC",
  "allowedActions": ["order.read"],
  "allowedResourceIds": ["O-17"],
  "status": "approved",
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:30:00Z",
  "verifiedConsentAt": "2026-11-28T10:00:00Z",
  "proofKind": "authenticated_in_product_confirmation",
  "version": 4,
  "revokedAt": null
}
```

Đây là **dữ liệu ví dụ**; lưu ngày giờ UTC, giới hạn thời gian và purpose theo hợp đồng thực. Không có trường `allowAllActions`, `ignoreTenant` hay `becomeAdmin`.

Cần coi các trường sau là **server-owned**: `consentedByUserId`, `grantedAgentId` đã được xác minh từ case, `tenantId` nguồn, trạng thái, thời điểm, version, proof evidence và giới hạn action sau khi user xác nhận. Một request có thể chứa selector `consentRequestId`, nhưng không được phép thay nội dung scope bằng body mới trong lúc approve.

### Scope nên đủ hẹp để kiểm thử được

| Scope | Ví dụ | Rủi ro nếu thiếu |
| --- | --- | --- |
| Actor được phép dùng | `agent-hanh` | Nhân viên khác dùng lại consent |
| Target | `user-lan` | Chuyển mục tiêu sang user khác |
| Tenant | `tenant-A` | Lộ dữ liệu tenant B |
| Case/purpose | `CS-501 / UI_DIAGNOSTIC` | Dùng consent cho mục đích khác |
| Resource set | `O-17` | Tự mở O-18 hoặc toàn bộ đơn hàng |
| Action set | `order.read` | Bypass sang update/export/approve |
| Expiry/version | 30 phút, version 4 | Dùng grant stale hoặc vô hạn |
| Session | `ss-901` gắn `uc-501` | Sao chép token sang phiên khác |
| Revocation state | `revokedAt`, status/epoch | Tiếp tục sau khi user thu hồi |

Một consent cho cả “mọi đơn hàng của tenant” chỉ phù hợp nếu phạm vi đó được mô tả rõ, chính sách cho phép và có kiểm soát bổ sung. Với hỗ trợ chẩn đoán cụ thể, ưu tiên scope từng đối tượng.

## 8. Ba điểm kiểm tra quyền bắt buộc

Một mô hình đơn giản:

```mermaid
flowchart TD
    A["Nhân viên hỗ trợ yêu cầu đọc O-17"] --> B{"Actor support hợp lệ?"}
    B -- "Không" --> X["DENY / không trả dữ liệu"]
    B -- "Có" --> C{"Case + target + consent đúng scope?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Session active, MFA, expiry và revoke?"}
    D -- "Không" --> X
    D -- "Có" --> E{"Target được đọc O-17 và policy cho impersonate action?"}
    E -- "Không" --> X
    E -- "Có" --> F["Chọn field được phép + audit bắt buộc"]
    F --> G{"Nghĩa vụ hoàn tất?"}
    G -- "Không" --> X
    G -- "Có" --> H["Trả response read-only"]
```

Lớp thứ nhất bảo vệ **actor**: support role, scope tenant, assignment case, trạng thái và assurance. Lớp thứ hai bảo vệ **consent và phiên**: đúng target/agent/case, action, resource, expiry. Lớp thứ ba bảo vệ **dữ liệu**: target có quyền trên O-17 và policy hỗ trợ có cho phép actor đọc đối tượng/trường đó không.

Không nên cho phép `order.update` chỉ vì Lan có thể tự cập nhật đơn, nếu policy impersonation quy định **support read-only**.

### Consent và quyền tài nguyên là phép giao

```text
Effective impersonation authority
  = Operator allowed actions
    ∩ User-consented actions
    ∩ Target user's current permissions
    ∩ Case/tenant/resource constraints
    ∩ Context/ABAC obligations
```

Nếu một tập rỗng, kết quả là Deny. Consent có thể **giới hạn** việc sử dụng quyền hỗ trợ; nó không tự **nâng quyền** của người dùng đích hoặc của support operator.

## 9. PostgreSQL: mô hình consent và support session

Giả định cơ sở dữ liệu có bảng `support_cases`, `app_users` và `orders` được bảo vệ theo tenant. Phần dưới minh họa schema cho consent và session.

```sql
CREATE TABLE support_consents (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  case_id UUID NOT NULL,
  target_user_id UUID NOT NULL,
  consented_by_user_id UUID NOT NULL,
  agent_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN (
    'approved', 'revoked'
  )),
  purpose_code TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  verified_consent_at TIMESTAMPTZ NOT NULL,
  proof_kind TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  revoked_at TIMESTAMPTZ,
  CHECK (consented_by_user_id = target_user_id),
  CHECK (expires_at > valid_from)
);

CREATE TABLE support_consent_actions (
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  action TEXT NOT NULL,
  PRIMARY KEY (consent_id, action)
);

CREATE TABLE support_consent_resources (
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  PRIMARY KEY (consent_id, resource_type, resource_id)
);

CREATE TABLE support_sessions (
  id UUID PRIMARY KEY,
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  tenant_id UUID NOT NULL,
  case_id UUID NOT NULL,
  agent_id UUID NOT NULL,
  target_user_id UUID NOT NULL,
  consent_version BIGINT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'ended')),
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  CHECK (expires_at > valid_from)
);
```

DDL **chưa đầy đủ cho production**: cần foreign key/composite key đúng tenant và case, ràng buộc không cấp chéo resource, indexes, policy RLS phù hợp, expiry/retention và một kho **consent requests** tách biệt để quản lý requested/declined. Dùng `status=approved` và thời gian để tính hết hạn; không nhất thiết phải chạy cron đổi status sang `expired`.

**Cảnh báo:** constraint `consented_by_user_id = target_user_id` chỉ kiểm tra **hai cột bằng nhau**; không chứng minh request ghi cột đó do chính target gửi. Chứng cứ phải được bảo vệ ở **PEP**, nơi xác thực target từ phiên đáng tin và xác minh hành vi consent.

### Query đúng agent/target/case/resource/action

```sql
-- :actorId lấy từ principal đã xác thực.
-- :trustedTenantId được xác minh theo case và quyền support.
SELECT sc.id AS consent_id, sc.version AS consent_version
FROM support_consents AS sc
JOIN support_sessions AS ss
  ON ss.consent_id = sc.id
 AND ss.tenant_id = sc.tenant_id
 AND ss.case_id = sc.case_id
 AND ss.agent_id = sc.agent_id
 AND ss.target_user_id = sc.target_user_id
JOIN support_consent_actions AS a
  ON a.consent_id = sc.id
JOIN support_consent_resources AS r
  ON r.consent_id = sc.id
WHERE sc.id = :consentId
  AND ss.id = :supportSessionId
  AND sc.tenant_id = :trustedTenantId
  AND sc.case_id = :verifiedCaseId
  AND sc.agent_id = :actorId
  AND sc.target_user_id = :verifiedTargetId
  AND sc.consented_by_user_id = sc.target_user_id
  AND sc.status = 'approved'
  AND sc.revoked_at IS NULL
  AND sc.valid_from <= CURRENT_TIMESTAMP
  AND sc.expires_at > CURRENT_TIMESTAMP
  AND ss.status = 'active'
  AND ss.consent_version = sc.version
  AND ss.valid_from <= CURRENT_TIMESTAMP
  AND ss.expires_at > CURRENT_TIMESTAMP
  AND a.action = :serverAction
  AND r.resource_type = 'order'
  AND r.resource_id = :orderId;
```

Truy vấn này kiểm tra **ràng buộc grant và session**. Nó **chưa chứng minh** Hạnh còn được phân công case, đã xác thực MFA, Lan còn quyền với O-17, resource thuộc project đúng hay dữ liệu được phép xuất những field nào. Những điều kiện đó thuộc PDP/PEP và scoped query đối tượng. Không dùng query này riêng để cấp quyền.

### Revoke phải thay version và làm session mất hiệu lực

```sql
-- Chỉ thực hiện sau khi xác thực chính user đã consent
-- hoặc actor có quyền thu hồi theo policy quản trị đặc biệt.
UPDATE support_consents
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :consentId
  AND tenant_id = :verifiedTargetTenant
  AND target_user_id = :authenticatedUserId
  AND consented_by_user_id = :authenticatedUserId
  AND status = 'approved'
  AND version = :expectedVersion;
```

Cần kiểm tra affected rows, ghi audit/outbox và xử lý mọi session liên quan. Vì session chứa `consent_version` cũ, phép so `ss.consent_version = sc.version` sẽ thất bại sau revoke, ngay cả trước khi dọn các session. Đây là một lớp phòng vệ có ích; vẫn cần nhất quán với cache và cơ chế thực thi ở nhiều dịch vụ.

## 10. TypeScript PDP: user consent là điều kiện, không phải quyền tuyệt đối

Chính sách ví dụ **chỉ cho phép hỗ trợ đọc một đơn hàng**; không có support write, export hay payment approval. Hạnh phải đang được phân công case và có MFA gần đây; Lan phải active và có quyền đọc đúng đơn.

### 10.1. Dữ liệu từ nguồn tin cậy

```ts
type SupportAction = "order.read";
type SupportAccount = {
  id: string;
  active: boolean;
  isSupportAgent: boolean;
  allowedTenantIds: readonly string[];
  assignedCaseIds: readonly string[];
  mfaVerifiedAtMs: number | null;
};
type TargetAccount = {
  id: string;
  tenantId: string;
  active: boolean;
  readableProjectIds: readonly string[];
};
type SupportCase = {
  id: string;
  tenantId: string;
  targetUserId: string;
  assignedAgentId: string;
  status: "open" | "closed";
  purposeCode: "UI_DIAGNOSTIC";
  allowedOrderIds: readonly string[];
};
type Order = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  state: "active" | "deleted";
};
type UserConsent = {
  id: string;
  tenantId: string;
  caseId: string;
  targetUserId: string;
  consentedByUserId: string;
  grantedAgentId: string;
  purposeCode: "UI_DIAGNOSTIC";
  allowedActions: readonly string[];
  allowedOrderIds: readonly string[];
  status: "approved" | "revoked";
  proofKind: "authenticated_in_product_confirmation";
  verifiedConsentAtMs: number;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
  version: number;
};
type SupportSession = {
  id: string;
  consentId: string;
  consentVersion: number;
  tenantId: string;
  caseId: string;
  agentId: string;
  targetUserId: string;
  status: "active" | "ended";
  validFromMs: number;
  expiresAtMs: number;
};
type Decision =
  | { effect: "PERMIT"; reason: "USER_CONSENT_VALID" }
  | { effect: "DENY"; reason: string };

const MAX_CONSENT_MS = 30 * 60 * 1000;
const MAX_SUPPORT_SESSION_MS = 15 * 60 * 1000;
const MAX_AGENT_MFA_AGE_MS = 10 * 60 * 1000;
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

Các kiểu trên **không tự xác minh dữ liệu**. `SupportAccount` phải được IAM/trung tâm phân công tạo từ dữ liệu đã xác thực; `UserConsent` chỉ được đọc từ kho consent có bảo vệ, không được khởi tạo từ `req.body`. `readableProjectIds` minh họa quyền của Lan từ server; production có thể cần ACL hay PDP riêng trên từng đơn.

### 10.2. Hàm policy thuần

```ts
function authorizeSupportRead(input: {
  actor: SupportAccount | null;
  target: TargetAccount | null;
  supportCase: SupportCase | null;
  consent: UserConsent | null;
  session: SupportSession | null;
  order: Order | null;
  actionId: string;
  nowMs: number;
}): Decision {
  const {
    actor, target, supportCase, consent, session,
    order, actionId, nowMs,
  } = input;

  if (!actor || !target || !supportCase || !consent ||
      !session || !order) {
    return deny("TRUSTED_CONTEXT_UNAVAILABLE");
  }
  // Action do server cố định; "order.update" không hỗ trợ.
  if (actionId !== "order.read") {
    return deny("IMPERSONATION_ACTION_NOT_ALLOWED");
  }
  const action: SupportAction = actionId;

  if (!actor.active || !actor.isSupportAgent ||
      !target.active ||
      !actor.allowedTenantIds.includes(supportCase.tenantId) ||
      !actor.assignedCaseIds.includes(supportCase.id)) {
    return deny("OPERATOR_OR_TARGET_NOT_ELIGIBLE");
  }
  if (supportCase.status !== "open" ||
      supportCase.assignedAgentId !== actor.id ||
      supportCase.targetUserId !== target.id ||
      supportCase.tenantId !== target.tenantId) {
    return deny("CASE_ACTOR_TARGET_MISMATCH");
  }

  if (order.tenantId !== target.tenantId ||
      !target.readableProjectIds.includes(order.projectId) ||
      order.ownerUserId !== target.id ||
      order.state !== "active" ||
      !supportCase.allowedOrderIds.includes(order.id)) {
    return deny("TARGET_OBJECT_ACCESS_DENIED");
  }

  // Đúng target đã xác thực, agent, case, resource và scope.
  if (consent.status !== "approved" ||
      consent.revokedAtMs !== null ||
      consent.tenantId !== supportCase.tenantId ||
      consent.caseId !== supportCase.id ||
      consent.targetUserId !== target.id ||
      consent.consentedByUserId !== target.id ||
      consent.grantedAgentId !== actor.id ||
      consent.purposeCode !== supportCase.purposeCode ||
      consent.proofKind !== "authenticated_in_product_confirmation" ||
      !consent.allowedActions.includes(action) ||
      !consent.allowedOrderIds.includes(order.id)) {
    return deny("USER_CONSENT_SCOPE_INVALID");
  }

  // Session phải nối đúng consent version và danh tính.
  if (session.status !== "active" ||
      session.consentId !== consent.id ||
      session.consentVersion !== consent.version ||
      session.tenantId !== target.tenantId ||
      session.caseId !== supportCase.id ||
      session.agentId !== actor.id ||
      session.targetUserId !== target.id) {
    return deny("SUPPORT_SESSION_BINDING_INVALID");
  }

  const ints = [
    nowMs, consent.verifiedConsentAtMs,
    consent.validFromMs, consent.expiresAtMs,
    session.validFromMs, session.expiresAtMs,
    consent.version,
  ];
  if (ints.some((n) => !Number.isSafeInteger(n)) ||
      nowMs <= 0 || consent.version < 1 ||
      consent.verifiedConsentAtMs <= 0 ||
      consent.verifiedConsentAtMs > consent.validFromMs ||
      consent.validFromMs <= 0 ||
      consent.expiresAtMs <= consent.validFromMs ||
      consent.expiresAtMs - consent.validFromMs > MAX_CONSENT_MS ||
      session.validFromMs < consent.validFromMs ||
      session.expiresAtMs > consent.expiresAtMs ||
      session.expiresAtMs <= session.validFromMs ||
      session.expiresAtMs - session.validFromMs >
        MAX_SUPPORT_SESSION_MS ||
      nowMs < consent.validFromMs ||
      nowMs >= consent.expiresAtMs ||
      nowMs < session.validFromMs ||
      nowMs >= session.expiresAtMs) {
    return deny("CONSENT_OR_SESSION_TIME_INVALID");
  }

  const agentMfaAt = actor.mfaVerifiedAtMs;
  if (agentMfaAt === null ||
      !Number.isSafeInteger(agentMfaAt) ||
      agentMfaAt <= 0 || agentMfaAt > nowMs ||
      nowMs - agentMfaAt > MAX_AGENT_MFA_AGE_MS) {
    return deny("SUPPORT_AGENT_RECENT_MFA_REQUIRED");
  }

  return { effect: "PERMIT", reason: "USER_CONSENT_VALID" };
}
```

**Điều gì được kiểm tra?**

1. **Hạnh là actor thật** và có quyền support trên tenant/case; Lan là target thật.
2. Case CS-501 phải đang mở và được phân công đúng Hạnh.
3. Lan phải có quyền nguồn đọc O-17; khác tenant, khác project hoặc order của người khác bị chặn trong policy ví dụ.
4. Consent phải do **Lan xác nhận**, dành cho Hạnh, đúng case, mục đích, action và O-17.
5. Phiên `ss-901` phải dùng **đúng phiên bản consent** còn hiệu lực.
6. MFA của Hạnh phải có độ mới hợp lệ theo chính sách.
7. Không có branch cho update, export, approve hay cấp role: **deny by default**.

**Giới hạn:** kiểm tra `proofKind` và `consentedByUserId` chỉ hữu ích vì tầng ghi consent đã chứng minh chúng bằng phiên xác thực và tương tác có chủ đích. Nếu attacker có thể tự insert/patch bản ghi consent, PDP dù đúng cú pháp vẫn bị qua mặt. Mặt khác, actor có thể không cần là thành viên tenant khách hàng như user thông thường; quyền support phải do **scope hỗ trợ riêng** có thẩm quyền cấp, không phải bỏ qua tenant.

### Kiểm tra quyền theo object vẫn cần cơ chế thực tế

`target.readableProjectIds.includes(...)` và `order.ownerUserId === target.id` là một chính sách **đơn giản hóa** cho ví dụ. Nếu Lan được đọc đơn qua ACL, một triển khai thật nên gọi policy đối tượng tương ứng, đồng thời áp field-level projection để Hạnh không xem field mà Lan không có quyền hoặc support policy không cho phép.

## 11. PEP server: xử lý request đọc trong phiên impersonation

Ví dụ endpoint:

```http
GET /support/tenants/A/cases/CS-501/sessions/ss-901/orders/O-17
Authorization: Bearer <agent-session-token>
```

`ss-901` và `O-17` trong URL **chỉ là selector**. Không dùng `X-Impersonate-User: user-lan` hoặc `?consent=true` làm bằng chứng.

```ts
// Pseudocode độc lập framework.
async function readOrderAsSupport(request: Request) {
  const principal = await authenticateSupportActor(request);
  if (!principal) return unauthorized();

  try {
    const actor = await supportIam.loadVerifiedActor(principal.id);
    if (!actor || actor.id !== principal.id) return forbidden();

    // Scope theo tenant trong URL, nhưng đối chiếu data thật.
    const supportCase = await supportCases.findScoped({
      tenantId: request.params.tenantId,
      id: request.params.caseId,
    });
    if (!supportCase) return notFound();

    const target = await users.findInTenant({
      tenantId: supportCase.tenantId,
      id: supportCase.targetUserId,
    });
    const session = await supportSessions.findScoped({
      tenantId: supportCase.tenantId,
      id: request.params.sessionId,
      caseId: supportCase.id,
    });
    if (!session) return forbidden();

    const consent = await supportConsents.findScoped({
      id: session.consentId,
      tenantId: supportCase.tenantId,
      caseId: supportCase.id,
    });
    if (!target || !consent) return forbidden();
    const order = await orders.findScoped({
      tenantId: supportCase.tenantId,
      id: request.params.orderId,
    });
    if (!order) return notFound();

    // Production cần nguồn phiên bản/thu hồi nhất quán;
    // một read từ cache cũ không được dùng để Permit sau revoke.
    const decision = authorizeSupportRead({
      actor, target, supportCase, session, consent, order,
      actionId: "order.read", // Action thực, không từ body.
      nowMs: Date.now(),
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Kiểm tra "revocation fence" hoặc read consistency phù hợp
    // tại điểm phát dữ liệu nếu revoke có thể xảy ra đồng thời.
    const current = await supportAccess.checkCurrentVersion({
      consentId: consent.id,
      expectedVersion: consent.version,
      sessionId: session.id,
      actorId: actor.id,
      targetUserId: target.id,
    });
    if (!current) return forbidden();

    // Serialize chỉ các field mà target VÀ support policy cho phép.
    const view = await authorizedOrderProjection({
      actorId: actor.id,
      targetUserId: target.id,
      order,
      action: "order.read",
      supportSessionId: session.id,
    });
    await writeMandatorySupportReadAudit({
      actorId: actor.id,
      targetUserId: target.id,
      consentId: consent.id,
      supportSessionId: session.id,
      caseId: supportCase.id,
      tenantId: order.tenantId,
      orderId: order.id,
      action: "order.read",
      outcome: "PERMIT",
    });
    return ok(view);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Không phát raw order nếu lỗi.
  }
}
```

Đây là **pseudocode**, các repository và helper phải được triển khai đúng hợp đồng. `checkCurrentVersion` không phải phép màu giải quyết mọi race condition: nếu hệ thống đòi **thu hồi có hiệu lực tuyến tính tại thời điểm dữ liệu được phát**, cần transaction/locking hoặc protocol revocation fence bao trùm đúng khoảng cấp quyền và phát dữ liệu, hoặc dùng một gateway kiểm tra quyền tại điểm cuối. Kiểm tra lại một lần rồi đọc dữ liệu/chờ mạng vô hạn vẫn có thể có cửa sổ TOCTOU.

### Không chuyển `request.user` sang Lan

Backend có thể cần dựng một `targetViewContext` để dùng renderer và truy vấn dữ liệu của Lan, nhưng không được xóa `actorId=agent-hanh` khỏi ngữ cảnh nghiệp vụ. Mọi tác động cần audit phân biệt:

```json
{
  "actor": "agent-hanh",
  "targetUser": "user-lan",
  "mode": "support_impersonation",
  "case": "CS-501",
  "action": "order.read",
  "resource": "O-17"
}
```

Các đường khác như GraphQL resolver, API download, search, message queue, WebSocket và bulk endpoint phải sử dụng cùng ranh giới PEP; không chỉ bảo vệ trang hỗ trợ.

## 12. Endpoint user tự xác nhận consent

Một quy trình an toàn không cho agent ghi `approved` trực tiếp. Agent tạo **pending consent request** trước; user xác nhận request đã bị đóng băng về scope.

```http
POST /me/support-consent-requests/CR-501/accept
Content-Type: application/json

{ "confirmationNonce": "one-time-bound-nonce" }
```

Handler tối thiểu:

```ts
// Pseudocode: CSRF/origin, anti-replay, reauth/step-up
// thuộc middleware/verifier tin cậy, không từ client flags.
async function acceptSupportConsent(request: Request) {
  const principal = await authenticateEndUser(request);
  if (!principal) return unauthorized();

  await requireCsrfAndOriginProtection(request);
  const nonce = parseConfirmationNonce(request.body.confirmationNonce);
  if (!nonce) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const pending = await tx.consentRequests.findForUpdate({
        id: request.params.requestId,
        targetUserId: principal.id,
      });
      if (!pending || pending.status !== "requested") {
        return notFound();
      }
      if (pending.expiresAtMs <= Date.now()) return conflict();

      const verified = await tx.consentRequests.verifyNonceAndScope({
        requestId: pending.id,
        targetUserId: principal.id,
        nonce,
        expectedVersion: pending.version,
      });
      if (!verified) return forbidden();

      const user = await tx.users.findInTenant({
        id: principal.id,
        tenantId: pending.tenantId,
      });
      const supportCase = await tx.supportCases.findScoped({
        id: pending.caseId,
        tenantId: pending.tenantId,
      });
      if (!user || !user.active ||
          !supportCase || supportCase.status !== "open" ||
          supportCase.targetUserId !== user.id ||
          supportCase.assignedAgentId !== pending.agentId) {
        return forbidden();
      }

      // Phải xác minh user đã nhìn thấy đúng scope/version
      // và đã thực hiện explicit confirmation trong UI.
      const confirmation = await verifyUserConfirmation({
        principal,
        request,
        frozenRequest: pending,
      });
      if (!confirmation.valid) return forbidden();

      const nowMs = Date.now();
      const expiresAtMs = Math.min(
        pending.maxConsentExpiresAtMs,
        nowMs + MAX_CONSENT_MS,
      );
      if (!Number.isSafeInteger(expiresAtMs) ||
          expiresAtMs <= nowMs) return conflict();

      const changed = await tx.consentRequests.acceptConditionally({
        id: pending.id,
        expectedVersion: pending.version,
        targetUserId: principal.id,
        nonce,
      });
      if (changed !== 1) throw new Error("CONSENT_REQUEST_CHANGED");

      const consentId = createSecureConsentId();
      await tx.supportConsents.insert({
        id: consentId,
        tenantId: pending.tenantId,
        caseId: pending.caseId,
        targetUserId: principal.id,
        consentedByUserId: principal.id,
        grantedAgentId: pending.agentId,
        purposeCode: pending.purposeCode,
        allowedActions: pending.allowedActions,
        allowedOrderIds: pending.allowedOrderIds,
        proofKind: "authenticated_in_product_confirmation",
        verifiedConsentAtMs: nowMs,
        validFromMs: nowMs,
        expiresAtMs,
        status: "approved",
        version: 1,
        revokedAtMs: null,
      });
      await tx.audit.insert({
        actorId: principal.id,
        action: "support.consent.accept",
        consentId,
        consentRequestId: pending.id,
        caseId: pending.caseId,
        tenantId: pending.tenantId,
        agentId: pending.agentId,
        outcome: "CONSENT_COMMITTED",
      });
      await tx.outbox.insert({
        type: "support.consent_accepted",
        consentId,
        tenantId: pending.tenantId,
      });

      return ok({ consentId, expiresAtMs });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

Quan trọng:

- `principal.id` là người đồng ý **thực sự**, không lấy `targetUserId` từ request body.
- `pending` được tạo từ yêu cầu scope đã đóng băng; UI phải hiển thị chính xác nội dung đó. Nếu scope đổi, request/version cũ không còn dùng được.
- `verifyUserConfirmation` là hợp đồng phải triển khai: chống clickjacking/phishing, kiểm tra người dùng đã xác thực, thao tác explicit và step-up khi cần. Không làm một helper luôn trả `true`.
- Audit và bản ghi consent phải nhất quán; nếu nghĩa vụ audit bắt buộc lỗi thì transaction rollback.
- **Consent accepted chưa tạo support session**. Khi Hạnh kích hoạt, PEP còn phải kiểm tra Hạnh, phân công case, quyền trên action/resource, hạn dùng và phiên bản consent.

Nếu user từ chối, endpoint phải ghi trạng thái `declined` và không cấp grant; một request mới sau đó không được tự bỏ qua việc user đã từ chối.

## 13. Thu hồi, kết thúc phiên và thời điểm hiệu lực

Một người dùng đã đồng ý có thể muốn dừng truy cập ngay khi hỗ trợ xong. UI cần có đường thu hồi dễ nhận biết; backend phải thực thi ở server.

```http
POST /me/support-consents/uc-501/revoke
```

Luồng:

1. Xác thực user là `consentedByUserId/targetUserId`, hoặc actor quản trị có action thu hồi riêng được phép.
2. Kiểm tra tenant/consent thực và trạng thái hiện tại, không tự tin ID do URL.
3. Revoke trong transaction bằng điều kiện `expectedVersion/status`.
4. Tăng version/epoch; kết thúc các support session liên quan hoặc khiến chúng không thể Permit ở PEP.
5. Phát audit/outbox nhất quán, invalidation cache và giám sát đồng bộ.
6. Không báo “đã chấm dứt mọi quyền” nếu một backend còn chưa áp revocation fence theo hợp đồng.

### Race condition: truy cập đồng thời với revoke

```text
T1: Hạnh đọc consent uc-501, status=approved.
T2: Lan revoke uc-501, tăng version từ 4 lên 5.
T3: Hạnh dùng Permit/cache version 4 để đọc O-17.
```

Nếu chính sách đòi chặn truy cập **từ mốc revoke commit**, hệ thống cần một cơ chế nhất quán thực: kiểm tra version/epoch tại điểm đọc, khóa đúng resource authorization, hoặc một policy gateway không chấp nhận Permit cũ. Chỉ đặt TTL cache 10 phút mà không có invalidation có thể khiến một cửa sổ truy cập trái mong đợi.

Đối với session kéo dài qua WebSocket hoặc streaming download, cần chiến lược kết thúc phiên/stream theo hợp đồng; việc thu hồi DB không tự cắt một stream đã mở.

### Consent không thể thu hồi dữ liệu đã phát trước đó

Lan có thể chặn lần xem tiếp theo, nhưng không thể từ xa xóa một ảnh chụp hoặc file đã bị lấy trước khi thu hồi. Do đó nên **giảm dữ liệu ngay từ đầu** bằng read-only, field masking, chặn export/download khi không cần và giám sát các thao tác có rủi ro.

## 14. Những action không được mượn quyền chỉ vì user đồng ý

Một consent trong hỗ trợ kỹ thuật thường nên **read-only theo mặc định**. Những action sau cần chính sách cấm hoặc workflow hoàn toàn riêng:

| Action | Tại sao không cấp chỉ vì user consent? |
| --- | --- |
| `account.change_password` | Có thể chiếm quyền tài khoản; phải qua luồng xác thực/khôi phục riêng |
| `mfa.disable`, `recovery_code.read` | Phá cơ chế bảo vệ danh tính |
| `role.grant_admin` | Tăng đặc quyền, vượt sự vụ hỗ trợ thông thường |
| `payment.approve` | Phá Separation of Duties/maker-checker |
| `bank_account.update` | Thay đổi thông tin thanh toán nhạy cảm |
| `order.delete` hoặc `bulk-update` | Tác động không dễ đảo ngược |
| `data.export_all` | Sao chép hàng loạt dữ liệu ra ngoài |
| `api_key.read`, `secret.reveal` | Lộ bí mật và quyền truy cập lâu dài |
| `tenant.switch` sang tenant khác | Vượt phạm vi consent và tenant |
| `consent.grant_self` | Actor tự tạo bằng chứng consent |

Nếu sản phẩm có nhu cầu hỗ trợ thao tác ghi, phải xây dựng **action cụ thể**, xác thực/approval/consent rõ ràng, giới hạn dữ liệu, chống CSRF và audit tương ứng. Không mở quyền ghi bằng cách thêm một cờ `allowWrite=true` vào session impersonation chung.

**Maker-checker không được phá bằng impersonation**: dù Lan là approver và đồng ý cho Hạnh hỗ trợ, Hạnh không trở thành một checker độc lập hợp lệ cho request do mình hoặc Lan tạo. Quyết định approve phải dùng danh tính actor, target, delegated principals và lịch sử maker theo policy SoD.

## 15. Break-glass và truy cập khi không có user consent

Có thể có tình huống người dùng không thể phản hồi: mất quyền đăng nhập, sự cố khẩn cấp hoặc nghĩa vụ bảo vệ hệ thống. **Không được tạo consent giả** như `consentedByUserId=system` rồi báo rằng user đã đồng ý.

Nếu tổ chức thiết kế **break-glass**, đó là **một quy trình truy cập ngoại lệ khác**:

- Action `support.emergency_access` riêng, không giả danh `support.impersonate_with_consent`.
- Quyền nhân sự/role và phạm vi dữ liệu nghiêm ngặt; không cấp mặc định cho mọi support agent.
- Lý do, ticket, approval hoặc kiểm soát thay thế, hạn dùng ngắn, MFA mạnh.
- Thông báo/hậu kiểm/audit và quy trình xử lý hậu quả theo chính sách.
- Không thể dùng `breakGlass=true` từ body để bỏ qua PDP.
- Điều kiện pháp lý/chính sách công bố rõ, không gọi đó là “user consent”.

Nếu policy **không cho phép** ngoại lệ, khi chưa có consent hợp lệ phải **Deny**, dù việc khắc phục sự cố bị chậm.

## 16. Giao diện, thông báo và minh bạch phiên impersonation

Một consent kỹ thuật tốt cần đi kèm trải nghiệm rõ ràng:

- Người dùng nhìn thấy **đề nghị đang chờ**, tên agent, case, action, resource và thời hạn.
- User được thông báo **khi phiên bắt đầu/kết thúc**, đặc biệt với truy cập dữ liệu nhạy cảm.
- Support agent có **banner không thể nhầm lẫn** đang ở chế độ impersonation: “Đang xem theo ngữ cảnh Lan / tenant A / read-only”.
- Giao diện không để nhầm actor là user khi gửi comment, email, đơn hàng hoặc phê duyệt.
- Có nút kết thúc phiên, giới hạn timeout và hành động switch back rõ ràng.
- Lịch sử giúp user kiểm tra ai đã truy cập, khi nào, case nào và phạm vi nào; không nhất thiết phơi lộ toàn bộ log kỹ thuật.
- Hạn chế chụp/sao chép dữ liệu nhạy cảm theo chính sách; không coi việc ẩn nút tải xuống trên UI là kiểm soát đủ.

**UI là nơi giúp người dùng hiểu và kiểm soát, còn ranh giới an ninh nằm ở PEP server.** Người dùng hoặc nhân viên vẫn có thể gọi REST/GraphQL bằng công cụ ngoài UI.

## 17. Audit và bằng chứng user consent

Một event chấp nhận consent nên ghi **ai đã xác nhận** cùng nội dung scope được xác nhận:

```json
{
  "eventType": "SUPPORT_USER_CONSENT_ACCEPTED",
  "eventId": "evt-771",
  "consentId": "uc-501",
  "requestId": "CR-501",
  "consentedByUserId": "user-lan",
  "targetUserId": "user-lan",
  "agentId": "agent-hanh",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "allowedActions": ["order.read"],
  "resourceIds": ["O-17"],
  "purposeCode": "UI_DIAGNOSTIC",
  "consentVersion": 4,
  "proofKind": "authenticated_in_product_confirmation",
  "outcome": "CONSENT_COMMITTED",
  "correlationId": "req-221"
}
```

Khi một lượt truy cập diễn ra:

```json
{
  "eventType": "SUPPORT_IMPERSONATION_ACCESS",
  "actorId": "agent-hanh",
  "targetUserId": "user-lan",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "consentId": "uc-501",
  "supportSessionId": "ss-901",
  "action": "order.read",
  "resourceId": "O-17",
  "decision": "PERMIT",
  "policyVersion": "support-impersonation-v3",
  "correlationId": "req-222"
}
```

Event bị Deny phải ghi `decision=DENY` và reason code phù hợp, không ghi như đã truy cập thành công. Nếu audit bắt buộc lỗi, PEP không được phát dữ liệu rồi mới xử lý thất bại âm thầm.

### Chú ý dữ liệu nhạy cảm trong audit

Đừng ghi raw access token, OTP, session cookie, toàn bộ order details hoặc proof bí mật trong log. Audit consent có thể cần giữ dấu vết tương tác, phiên bản màn hình và ID bằng chứng phù hợp chính sách, nhưng phải kiểm soát **ai được xem log**, retention và bất biến sửa/xóa.

Phải phân biệt:

```text
CONSENT_REQUESTED ≠ CONSENT_ACCEPTED
CONSENT_ACCEPTED ≠ SESSION_STARTED
POLICY_PERMITTED ≠ DATA_RETURNED
CONSENT_REVOKED ≠ ALL_REMOTE_COPIES_DELETED
```

## 18. Các lỗi bảo mật thường gặp

| Sai sót | Hậu quả | Biện pháp |
| --- | --- | --- |
| Support agent tự gửi `consent=true` | Giả mạo đồng ý | User xác nhận trong phiên riêng đã xác thực |
| Email link click là tự accept | Link bị chuyển tiếp/phishing | Đưa về UI xác thực, POST có chủ đích |
| Không chống CSRF | Trang ngoài có thể kích hoạt accept | CSRF/Origin và nonce theo thiết kế |
| UI bị clickjacking/XSS | Người dùng bị lừa xác nhận | Bảo vệ giao diện và hành vi xác nhận |
| Consent “mọi action mọi lúc” | Mượn quyền không giới hạn | Scope hẹp, TTL và purpose rõ |
| Consent dành cho Hạnh dùng được bởi Minh | Truy cập sai agent | Ràng `grantedAgentId` và session actor |
| Thay `targetUserId` trong URL | Đọc user khác | Bind target với case/consent/session |
| Tự sửa `allowedActions` sau consent | Leo thang read → write | Snapshot scope bất biến, yêu cầu mới khi mở rộng |
| Chỉ check consent, bỏ quyền support | Nhân viên không được phân công vẫn truy cập | RBAC/ABAC operator + case assignment |
| Chỉ check support role, bỏ consent | User bị truy cập không biết | Consent là điều kiện bắt buộc nếu policy yêu cầu |
| Chỉ check quyền của target | Support có thể làm mọi action của user | Giao của target + operator + consent |
| Role support tenant A xem tenant B | Cross-tenant leak | Tenant isolation trên mọi layer |
| Trust target như actor trong audit | Mất dấu người thực hiện | Actor và target tách riêng |
| Dùng consent read để approve/payment | Bypass SoD | Action allowlist và cấm thao tác nhạy cảm |
| Dùng consent hết hạn hoặc revoked | Truy cập không còn được phép | Version/epoch/time và PEP recheck |
| Session copy sang agent khác | Session hijacking | Agent/session binding, bảo vệ token |
| Case đã đóng nhưng session còn hoạt động | Truy cập không còn purpose | Case state là điều kiện use-time |
| Cache dùng chung DTO giữa user/support | Lộ field ngoài scope | Projection và cache key/invalidations |
| Không giám sát revoke đồng thời | Cửa sổ Permit từ grant cũ | Consistency/revocation fence |
| Worker chỉ dựa queue payload | Confused deputy | Verify job/actor/target/consent hiện hành |
| Break-glass ngụy trang thành consent | Audit sai và truy cập thiếu kiểm soát | Quy trình exception riêng |
| Không audit kết quả consent và truy cập | Khó phát hiện lạm dụng | Audit/provenance, notifications |
| Không cho user rút lại | Phiên tiếp tục ngoài mong đợi | Revoke endpoint + session termination |
| Đưa `req.body` thẳng vào grant | Mass assignment của quyền hỗ trợ | Allowlist, server-owned scope/identity |

## 19. Ma trận kiểm thử User consent

Fixture có ít nhất **hai tenant, hai user, hai support agent và nhiều resource**:

```text
Tenant A:
  user-lan: chủ đơn O-17/P-10, active
  user-binh: chủ đơn O-18/P-10, active
  agent-hanh: support được phân công CS-501, MFA mới
  agent-minh: support nhưng không được phân công CS-501
  CS-501: open, target user-lan, agent agent-hanh
  CR-501: consent request cho order.read O-17, 30 phút
  uc-501: Lan đã approve CR-501, grant dành Hạnh
  ss-901: session active, gắn uc-501 và agent-hanh

Tenant B:
  user-chi: chủ đơn O-17 (ID có thể trùng A)
  CS-601: thuộc tenant B

Giả định:
  support impersonation chỉ cho order.read đối với O-17
  consent active, session tối đa 15 phút
  target phải có quyền đọc order thật
  agent cần MFA mới, case còn open.
```

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Hạnh đọc O-17/A với uc-501, ss-901 hợp lệ | **PERMIT** |
| 2 | Hạnh truy cập khi CR-501 mới `requested` | **DENY**, chưa có consent |
| 3 | Lan chọn từ chối CR-501 | Không tạo consent usable |
| 4 | Hạnh tự POST `approved=true` | Không được tạo consent |
| 5 | Hạnh gửi `consentedByUserId=Lan` trong body | Không thay bằng chứng user |
| 6 | Minh dùng consent của Hạnh | **DENY**, sai agent |
| 7 | Hạnh đổi target user thành Bình | **DENY**, sai target |
| 8 | Hạnh dùng uc-501 để đọc O-18/A | **DENY**, sai resource |
| 9 | Hạnh dùng uc-501 để đọc O-17/B | **DENY**, sai tenant |
| 10 | Hạnh gọi `order.update` dưới consent read | **DENY** |
| 11 | Hạnh gọi `order.export` hoặc `payment.approve` | **DENY** |
| 12 | Hạnh có support role nhưng không còn case assignment | **DENY** |
| 13 | Hạnh bị deactivate | **DENY** |
| 14 | User Lan bị deactivate hoặc mất quyền nguồn O-17 | **DENY** |
| 15 | CS-501 bị đóng | **DENY** |
| 16 | Consent hết hạn | **DENY** |
| 17 | Support session hết hạn trước consent | **DENY** |
| 18 | Session `ended` dù consent còn approved | **DENY** |
| 19 | Lan revoke consent version 4 → 5 | Session version 4 không còn Permit |
| 20 | Agent dùng response cache Permit cũ sau revoke | Không vượt mốc thu hồi đã cam kết |
| 21 | User đổi scope trong request sau khi đã thấy UI | Yêu cầu consent mới, không âm thầm thay |
| 22 | Case chuyển từ Hạnh sang Minh | Consent gắn Hạnh không cấp cho Minh |
| 23 | Agent yêu cầu kéo dài TTL từ 30 phút lên 2 giờ | Không tự kéo dài; theo max policy/re-consent |
| 24 | Một user có hai tenant; xác nhận consent tenant khác | Không dùng chéo context |
| 25 | Confirmation link bị forward sang người khác | Người khác không thể accept thay Lan |
| 26 | CSRF tạo POST accept từ trang bên ngoài | Bị chống CSRF/Origin |
| 27 | GET link trong email tự accept | Không có thay đổi quyền |
| 28 | Nonce dùng lại để accept hai lần | Không tạo hai consent active ngoài policy |
| 29 | Request đã expired nhưng user bấm accept | Không tạo grant |
| 30 | Support role được cấp bằng JWT cũ sau khi bị thu hồi | Không cấp Permit vượt chính sách freshness |
| 31 | Agent MFA hết hạn | **DENY/STEP-UP**, không phát dữ liệu |
| 32 | MFA của agent hợp lệ nhưng không có consent | **DENY** |
| 33 | Consent có nhưng support agent thiếu quyền | **DENY** |
| 34 | Target có quyền O-17 nhưng consent không gồm O-17 | **DENY** |
| 35 | Consent O-17 nhưng target không có quyền O-17 | **DENY** |
| 36 | User mở nhiều tab và bấm revoke trong tab khác | Request sau revoke không được Permit |
| 37 | Consent store không khả dụng | **Fail closed** |
| 38 | PDP trả `INDETERMINATE`/`NOT_APPLICABLE` | Không thực thi |
| 39 | Audit bắt buộc không ghi được trước phát dữ liệu | Không phát dữ liệu |
| 40 | Support truy vấn GraphQL thay REST | Áp cùng scope/policy |
| 41 | Search/list phản hồi số lượng đơn ngoài O-17 | Không rò dữ liệu ngoài consent |
| 42 | Bulk endpoint dùng một consent cho 10 order | Kiểm tra từng resource, không vượt scope |
| 43 | Cache DTO quyền cao của Lan được dùng cho Hạnh | Không lộ field không được hỗ trợ |
| 44 | Signed URL từ session cũ sau revoke | Không phát URL mới từ grant đã thu hồi |
| 45 | Worker dùng queue payload `target=Lan` mà không check case | Không thực thi |
| 46 | Support agent dùng impersonation để tự approve request maker | **DENY** theo SoD/action policy |
| 47 | Người dùng từ chối, admin ghi `consent=true` trong DB | Hệ thống không chấp nhận con đường giả mạo |
| 48 | Emergency break-glass không có consent | Chỉ qua workflow ngoại lệ nếu policy cho phép |
| 49 | Audit chỉ ghi target Lan mà quên actor Hạnh | Test phát hiện thiếu provenance |
| 50 | User xem lịch sử và thu hồi consent qua tài khoản khác | Phải xác thực đúng target hoặc quyền quản trị đặc biệt |
| 51 | Hai request revoke và read chạy đồng thời | Bảo đảm mức nhất quán được cam kết |
| 52 | Case khác dùng cùng consent ID | **DENY**, sai case/target |
| 53 | Session gắn consent version cũ | **DENY** |
| 54 | Consent của Lan được ghi thiếu proof/verifiedAt | Không được coi là consent hợp lệ |
| 55 | Admin tenant A dùng hỗ trợ xem user tenant B | **DENY** nếu thiếu exception cụ thể |
| 56 | Agent hết session nhưng vẫn giữ UI màn hình impersonation | UI không được gọi API bằng quyền cũ |

### Pseudocode test tích hợp

```ts
test("support không được tự tạo consent của user", async () => {
  const response = await api.post(
    "/me/support-consent-requests/CR-501/accept",
  ).asUser("agent-hanh")
   .withBody({ confirmationNonce: "guessed" });

  expect(response.status).not.toBe(200);
  expect(await consents.activeFor("user-lan", "CS-501"))
    .toBe(false);
});

test("consent bị thu hồi thì session cũ không đọc được", async () => {
  await consents.revokeAsTarget("user-lan", "uc-501");
  const response = await api.get(
    "/support/tenants/A/cases/CS-501/sessions/ss-901/orders/O-17",
  ).asUser("agent-hanh");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("O-17-secret");
});

test("consent chỉ dành đúng agent và đúng order", async () => {
  const wrongAgent = await supportReadAs(
    "agent-minh", "CS-501", "ss-901", "O-17",
  );
  const wrongResource = await supportReadAs(
    "agent-hanh", "CS-501", "ss-901", "O-18",
  );

  expect(wrongAgent.status).not.toBe(200);
  expect(wrongResource.status).not.toBe(200);
});

test("read-only consent không thể dùng để approve thanh toán", async () => {
  const response = await api.post(
    "/support/tenants/A/cases/CS-501/payments/P-17/approve",
  ).asUser("agent-hanh")
   .withSupportSession("ss-901");

  expect(response.status).not.toBe(200);
  expect(await payments.stateOf("A", "P-17")).not.toBe("approved");
});

test("audit nghĩa vụ lỗi thì không phát dữ liệu", async () => {
  auditRepository.failNextInsert();
  const response = await supportReadAs(
    "agent-hanh", "CS-501", "ss-901", "O-17",
  );

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("O-17-secret");
});
```

Đây là **pseudocode**: helper/fixture cần hiện thực theo framework thực. Cần kiểm thử **đường API thật, dữ liệu trả về, database, cache, queue, audit, file export và thời điểm revoke**, không chỉ HTTP status. Khi request bị Deny, audit về **nỗ lực bị từ chối** là hợp lệ; không được xuất hiện audit truy cập thành công giả.

## 20. Bài tập tình huống

Một SaaS quản lý hồ sơ có chính sách:

- Tenant A và tenant B tách biệt.
- User An trong A có thể đọc hồ sơ F-10 và F-11 thuộc mình; F-12 là hồ sơ restricted.
- Support agent Bình được phân công xử lý case CS-10 cho An.
- An đồng ý cho Bình **chỉ xem F-10 trong 20 phút**, phục vụ lỗi hiển thị, không cho export/update.
- Support admin Mai có quyền phân công case nhưng **không tự thay consent của An**.
- Mọi request impersonation phải có consent active, actor đúng case, MFA, tenant/object/field checks và audit.
- Nếu không thể xác minh consent/identity, không cho truy cập.

| Yêu cầu | Kết quả |
| --- | --- |
| Bình đọc F-10/A trong phiên hợp lệ | **PERMIT** nếu các điều kiện còn lại đúng |
| Bình đọc F-11/A dù An cũng sở hữu | **DENY**, ngoài scope consent |
| Bình đọc F-12/A restricted | **DENY**, không có consent và giới hạn dữ liệu |
| Bình xuất PDF F-10 | **DENY**, action export không được cấp |
| Bình PATCH F-10 | **DENY**, support chỉ read |
| Mai dùng consent An cấp Bình để xem F-10 | **DENY**, sai agent |
| Mai tạo consent thay An qua console | **DENY**, không có xác nhận của target |
| An chọn từ chối một đề nghị mới | Không có quyền impersonate từ đề nghị đó |
| An revoke khi Bình đang đọc F-10 | Các truy cập tiếp theo phải tuân mốc thu hồi |
| Case CS-10 đóng trước khi consent hết hạn | **DENY** vì purpose/case không còn active |
| Bình bị chuyển sang tenant B | Đánh giá lại quyền, không tự dùng session cũ |
| Bình không còn MFA mới | **DENY/STEP-UP** theo chính sách |
| User mất kết nối, không thể phản hồi consent | Không giả mạo đồng ý; dùng workflow khác nếu được phép |
| Có yêu cầu khẩn cấp không có user consent | Chỉ qua **break-glass riêng**, nếu được policy chấp nhận |

**Câu hỏi 1:** Vì sao việc An bấm “Đồng ý” chưa đủ chứng minh Bình có quyền xem F-10?

**Trả lời:** Consent chỉ là một điều kiện. Backend còn phải xác minh đúng agent Bình và case CS-10, quyền support của Bình, tenant A, phiên hỗ trợ còn hiệu lực, quyền của An trên F-10, action read, phạm vi field và nghĩa vụ audit.

**Câu hỏi 2:** Điều gì phải xảy ra nếu Bình muốn mở rộng từ F-10 sang F-11?

**Trả lời:** Một **yêu cầu consent mới hoặc thay scope qua workflow được xác nhận lại**; không âm thầm sửa bản ghi đã approved. Phải đánh giá quyền của An trên F-11 và quyền hỗ trợ của Bình tại use-time.

**Câu hỏi 3:** Nếu agent đã được Lan đồng ý hỗ trợ nhưng tác động trái phép trước khi revocation event được đồng bộ, có thể kết luận “hệ thống an toàn vì DB đã revoked” không?

**Trả lời:** Không. Cần kiểm tra **mốc hiệu lực được cam kết** và toàn bộ PEP/cache/session/worker. Một bản ghi revoked chỉ chứng minh nguồn dữ liệu đã thay đổi, không chứng minh mọi đường thực thi đã chặn grant cũ.

### Bài luyện tập thiết kế

Thiết kế hai endpoint:

```text
POST /me/support-consent-requests/:requestId/accept
POST /me/support-consents/:consentId/revoke
```

Đề xuất cụ thể:

1. Cách xác thực user đích và chống CSRF/clickjacking.
2. Cách đóng băng actor, case, action, resource và thời hạn người dùng đã thấy.
3. Cách lưu bằng chứng user xác nhận, tránh nhầm consent request với consent approved.
4. Cách ràng consent với một support session được cấp sau đó.
5. Cách tăng version, kết thúc session và làm cache mất hiệu lực khi revoke.
6. Cách ghi audit **actor hỗ trợ** và **target user** riêng.
7. Kế hoạch test hai tenant, hai agent, nhiều tài nguyên, expiry và concurrent revoke.
8. Hành vi fail-closed khi kho consent hoặc IAM không phản hồi.

Một phương án tốt phải chứng minh **consent thực sự đến từ user**, quyền của operator và target vẫn được đánh giá riêng, và việc thu hồi **thực sự chặn được truy cập theo hợp đồng**.

## Ghi nhớ

**User consent** trong impersonation là sự đồng ý **cụ thể, có thông tin, có chủ đích, có thể từ chối và thu hồi**, được xác minh từ chính user đích hoặc chủ thể được phép xác nhận thay theo chính sách. Không tin `consent=true`, `targetUserId`, header impersonation hoặc một email click làm bằng chứng. Giữ tách biệt **actor support, target user, người xác nhận, case, consent và session**; ràng buộc grant theo **tenant–resource–action–purpose–thời hạn–phiên bản**. Server phải lấy giao của **quyền operator, quyền user đích, phạm vi consent và ABAC**, áp read-only/field masking, MFA, audit và revocation fence phù hợp. Không dùng user consent để bỏ qua maker-checker, cấp quyền quản trị hoặc che giấu break-glass. Khi không xác minh được danh tính, consent hoặc policy, hãy **deny by default và fail closed**.
