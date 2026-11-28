# Thiết bị truy cập — Đưa ngữ cảnh thiết bị vào quyết định phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **thiết bị truy cập** là một phần của **context** trong authorization, nhưng không thay thế **authentication, role, quyền trên đối tượng hay tenant**.
2. Phân biệt **device identity, device management, device compliance, device assurance, device posture** và **độ mới của bằng chứng**, tránh tin vào User-Agent, cookie hoặc device ID do client tự khai.
3. Xây dựng policy kết hợp **RBAC + ABAC + quyền sở hữu + tenant + thiết bị**, phân biệt hành động ít rủi ro với thao tác nhạy cảm cần thiết bị đủ tin cậy hoặc xác thực bổ sung.
4. Thiết kế luồng **PEP–PDP–PIP** tại server, xác minh nguồn dữ liệu thiết bị, liên kết bằng chứng với phiên/chủ thể, xử lý dữ liệu thiếu, lỗi và thay đổi trạng thái theo hướng **deny by default / fail closed**.
5. Kiểm thử thiết bị mới, không được quản lý, không tuân thủ, hết hạn, bị thu hồi, token bị sao chép và ranh giới tenant; thiết lập audit và giám sát không thu thập dữ liệu cá nhân quá mức.

## 1. Vì sao phân quyền cần biết thiết bị đang truy cập?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, một yêu cầu phân quyền được xét trên **subject – action – resource – context**. Subject là người hoặc service đang yêu cầu; action là thao tác; resource là đối tượng cần bảo vệ; context là các điều kiện liên quan đến request hiện tại.

**Thiết bị truy cập** có thể là một thuộc tính ngữ cảnh quan trọng: cùng một nhân viên, cùng permission và cùng tài liệu, nhưng chính sách bảo mật có thể cho phép hành động khác nhau khi dùng **máy công ty được quản lý** so với **máy lạ chưa xác minh**.

Ví dụ:

- Minh là `editor` active tại tenant `T-A`, sở hữu tài liệu `D-101` ở trạng thái `draft`.
- Trên laptop công ty được quản lý và đang đạt chuẩn bảo mật, Minh được phép sửa nội dung tài liệu.
- Trên thiết bị lạ, Minh có thể vẫn được đọc một tài liệu `normal` nếu policy cho phép, nhưng **không được export dữ liệu nhạy cảm** hoặc sửa tài liệu `restricted` khi chưa đáp ứng yêu cầu về thiết bị.

**Đăng nhập thành công không đồng nghĩa thiết bị đáng tin.** Một session hợp lệ có thể xuất hiện trên thiết bị cá nhân thiếu cập nhật, một trình duyệt không được quản lý hoặc sau khi token bị sao chép. Ngược lại, **thiết bị được quản lý không tự cấp quyền** cho người không có role, membership, ownership hay permission.

### Cấu trúc một request

~~~text
Subject:  user-minh (đã xác thực)
Action:   document.update
Resource: document D-101 (tenant T-A, owner Minh, draft)
Context:
  membership: active editor tại T-A
  device:     laptop được quản lý, compliant, bằng chứng còn hạn
  step-up:    đạt nếu policy yêu cầu

=> Chỉ Permit khi TẤT CẢ điều kiện cần đều đúng.
~~~

Context thiết bị nên **bổ sung** điều kiện hiện có, không xóa ranh giới quyền theo vai trò hoặc đối tượng.

## 2. Phân biệt danh tính, trạng thái và độ tin cậy của thiết bị

Không phải mọi tín hiệu về thiết bị đều có cùng ý nghĩa hoặc độ đảm bảo.

| Khái niệm | Ý nghĩa | Điều **không** nên suy ra |
| --- | --- | --- |
| **Device identifier** | Định danh được hệ thống gán hoặc ghi nhận cho một thiết bị | Một chuỗi ID tự khai không chứng minh máy thuộc công ty |
| **Device enrollment** | Thiết bị đã đăng ký với hệ thống quản lý hoặc kho thiết bị | Đã đăng ký không bảo đảm đang an toàn |
| **Managed device** | Thiết bị chịu quản lý bằng MDM/UEM hoặc cơ chế phù hợp | “Managed” không chứng minh mọi cấu hình hiện tại đều đạt |
| **Device compliance** | Thiết bị đáp ứng một bộ tiêu chí đã định tại thời điểm đánh giá | Compliance có thể đổi sau khi quyết định được cache |
| **Device posture** | Tập tín hiệu trạng thái: phiên bản OS, mã hóa, khóa màn hình, EDR... | Chưa chắc mọi tín hiệu đều đáng tin hoặc cập nhật tức thời |
| **Device attestation** | Bằng chứng có thể xác minh về một số thuộc tính/khóa/nền tảng thiết bị theo cơ chế hỗ trợ | Không mặc nhiên chứng minh mọi ứng dụng và dữ liệu trên máy an toàn |
| **Device-bound credential** | Credential được ràng buộc với khóa hoặc thiết bị theo cơ chế cụ thể | Không tự chứng minh user có permission nghiệp vụ |
| **Device trust/assurance** | Kết luận chính sách từ nhiều tín hiệu được xác thực | Không phải thuộc tính tuyệt đối “trusted mãi mãi” |

**Trust** trong bài này không phải nhãn do client tự chọn. Nó phải được **suy ra bởi hệ thống có thẩm quyền**, với nguồn bằng chứng rõ ràng, phạm vi áp dụng và hạn sử dụng.

### Một số tín hiệu posture

| Tín hiệu | Ví dụ điều kiện | Lưu ý khi sử dụng |
| --- | --- | --- |
| Hệ điều hành | Phiên bản nằm trong tập được hỗ trợ, bản vá trong ngưỡng | Thông tin do browser tự báo không đủ chứng minh |
| Mã hóa thiết bị | Full-disk encryption theo tiêu chuẩn tổ chức | Cần cơ chế quản lý/attestation để biết trạng thái đáng tin |
| Khóa màn hình | PIN/passcode/biometric và timeout phù hợp | Chỉ là một yếu tố trong posture |
| EDR/antimalware | Agent đang hoạt động và báo trạng thái hợp lệ | Agent có thể mất kết nối hoặc báo cáo chậm |
| Root/jailbreak | Không phát hiện dấu hiệu bị can thiệp theo cơ chế hỗ trợ | Không thể bảo đảm phát hiện 100% |
| Managed certificate | Chứng chỉ/khóa do tổ chức phát hành, còn hiệu lực | Phải kiểm tra thu hồi, ràng buộc khóa và chuỗi tin cậy |
| Quản lý thiết bị | Thiết bị đang enrolled, không bị quarantine | Enrollment có thể bị thu hồi bất kỳ lúc nào |
| Phiên thiết bị | Session được ràng buộc đúng device credential | Nếu token là bearer thuần túy, ràng buộc này có thể không tồn tại |

**Không kiểm tra posture bằng cách đọc một header như `X-Device-Compliant: true` từ HTTP request.** Trừ khi header được xác lập bởi proxy tin cậy với ranh giới chống giả mạo được bảo đảm, client có thể tự gửi header đó.

## 3. Những tín hiệu nào không đủ để coi thiết bị đáng tin?

### User-Agent và browser fingerprint

`User-Agent`, kích thước màn hình, phiên bản browser, thông số phần cứng từ JavaScript và browser fingerprint có thể hỗ trợ **phân tích rủi ro** hoặc nhận diện bất thường, nhưng phần lớn là dữ liệu client có thể thay đổi/giả mạo. Fingerprinting còn có rủi ro riêng tư.

Không nên định nghĩa:

~~~ts
// SAI: Chuỗi User-Agent không chứng minh máy được quản lý.
const trusted = request.headers.get("User-Agent")?.includes("Windows");
if (trusted) return allowExport();
~~~

### Cookie, device ID và địa chỉ IP

- Cookie `deviceId` có thể giúp tương quan phiên, nhưng bản thân nó không chứng minh thiết bị được quản lý hay compliant.
- IP công ty, VPN hoặc địa chỉ mạng nội bộ có thể là một **tín hiệu ngữ cảnh**, không chứng minh danh tính hoặc posture thiết bị; NAT, proxy và đường truyền từ xa làm giảm giá trị suy luận.
- MAC address phía client thường không có sẵn đáng tin cậy ở lớp web thông thường, và một chuỗi MAC được gửi lên cũng có thể bị giả mạo.
- Một passkey/WebAuthn assertion chứng minh một thao tác xác thực liên quan tới credential đã đăng ký theo tính chất của cơ chế đó; **không tự động chứng minh laptop đang compliant với MDM**.

### Credential bị sao chép

Nếu ứng dụng dùng bearer token thuần túy, việc PDP từng Permit trên laptop công ty **không bảo đảm token đó chỉ có thể được sử dụng trên laptop ấy**. Muốn giảm rủi ro replay trên thiết bị khác, cần thiết kế **ràng buộc credential/kênh** (ví dụ mTLS sender-constrained token hoặc proof-of-possession như DPoP khi phù hợp) và kiểm tra tại server. Những cơ chế này cũng có giới hạn: việc chứng minh sở hữu khóa **không thay thế** kiểm tra posture, vai trò và resource.

**Kết luận:** một tín hiệu dễ giả mạo có thể phục vụ giám sát, nhưng không nên là **bằng chứng duy nhất** cho policy cho phép hành động nhạy cảm.

## 4. Nguồn dữ liệu thiết bị và ranh giới tin cậy

Trong hệ thống có PEP, PDP, PAP và PIP:

- **PEP:** API/service kiểm tra kết quả và chặn hành động thực tế.
- **PDP:** đánh giá policy trên subject, action, resource và context.
- **PAP:** quản lý chính sách thiết bị, phiên bản, phê duyệt và triển khai.
- **PIP:** cung cấp dữ liệu đáng tin về role, tenant, owner, trạng thái và device posture.

Một PIP về thiết bị có thể tích hợp **MDM/UEM, EDR, kho đăng ký thiết bị, dịch vụ attestation hoặc hệ thống quản lý chứng chỉ**. Mỗi nguồn có mức đảm bảo, độ trễ và quy tắc cập nhật riêng.

~~~mermaid
sequenceDiagram
    participant U as User trên thiết bị
    participant E as Server API / PEP
    participant I as Identity + Device PIP
    participant R as Resource DB
    participant D as PDP
    U->>E: Request + session/credential
    E->>E: Authenticate actor và kiểm tra ràng buộc phiên
    E->>R: Resolve document và tenant thật
    R-->>E: owner, status, classification, tenant
    E->>I: Load membership + verified device posture
    I-->>E: role, managed, compliant, evidence freshness
    E->>D: subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate + obligations
    alt Permit cuối cùng đáng tin và obligations đạt
        E->>R: Thực thi trong phạm vi và điều kiện ghi
        E-->>U: Kết quả được phép
    else Không có Permit đáng tin
        E-->>U: Không thực thi; lỗi/từ chối phù hợp
    end
~~~

### Bằng chứng thiết bị phải gắn với ai và yêu cầu nào?

Một bản ghi posture do hệ thống tin cậy tạo có thể có:

~~~json
{
  "deviceId": "corp-laptop-42",
  "tenantId": "T-A",
  "boundSubjectId": "user-minh",
  "boundSessionId": "session-9",
  "managed": true,
  "compliant": true,
  "revoked": false,
  "verifiedAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:05:00Z",
  "evidenceSource": "trusted-device-service"
}
~~~

Đây chỉ là **dạng dữ liệu minh họa**. Ứng dụng thật phải kiểm tra tính xác thực của nguồn, chữ ký/chứng chỉ hoặc kênh đáng tin, quyền phát hành, tenant, ràng buộc session/credential, thời hạn và cơ chế thu hồi. **JSON do browser tự gửi y nguyên các trường trên vẫn không phải bằng chứng đáng tin**.

Không phải mọi hệ sinh thái đều ràng buộc posture vào `boundSessionId`; có thể ràng buộc bằng khóa, chứng chỉ hoặc session family theo một hợp đồng cụ thể. Dù lựa chọn nào, phải tránh **dùng chứng nhận thiết bị của người khác hoặc request khác** để cho phép hành động hiện tại.

## 5. Đặt yêu cầu về thiết bị theo mức nhạy cảm của action

Một sai lầm thường gặp là đặt một nhãn `trustedDevice=true` làm điều kiện cho **mọi** tác vụ, hoặc ngược lại bỏ thiết bị khỏi mọi policy. Điều kiện hợp lý phụ thuộc giá trị dữ liệu, rủi ro hành động, khả năng vận hành và người dùng hợp lệ.

Giả sử hệ thống quản lý tài liệu có các mức:

| Action / resource | Yêu cầu quyền nghiệp vụ | Điều kiện thiết bị minh họa |
| --- | --- | --- |
| `document.read` trên `normal` | Thành viên active đúng tenant | Có thể cho phép từ thiết bị chưa quản lý nếu policy của tenant cho phép |
| `document.read` trên `restricted` | Chủ sở hữu hoặc grant phù hợp | Yêu cầu bằng chứng thiết bị được quản lý và compliant |
| `document.update` trên `draft` | Editor active, owner và cùng tenant | Yêu cầu device assurance phù hợp và còn hạn |
| `document.share` ra ngoài nhóm | Quyền chia sẻ riêng, người nhận hợp lệ | Thiết bị compliant, step-up và audit/phê duyệt nếu cần |
| `report.export` dữ liệu nhạy cảm | Quyền export, lọc tập resource | Thiết bị compliant + step-up + kiểm soát dữ liệu xuất |
| `role.grant`, `policy.manage` | Quyền quản trị rất hẹp | Bằng chứng thiết bị mạnh, step-up, audit và phê duyệt theo mức rủi ro |

Đây là **một chính sách ví dụ**, không phải bộ quy tắc bắt buộc cho mọi sản phẩm. Tổ chức có thể cho BYOD dùng một tập tác vụ thấp rủi ro, hoặc áp thêm biện pháp trên dữ liệu đặc biệt nhạy cảm.

### Thiết bị là điều kiện bổ sung, không phải quyền độc lập

~~~text
PERMIT document.update WHEN
  subject authenticated
  AND activeMembership(subject, document.tenantId)
  AND role(subject, document.tenantId) == editor
  AND document.ownerId == subject.id
  AND document.status == draft
  AND trustedDeviceEvidence(subject, session, tenant)
  AND device.managed == true
  AND device.compliant == true
  AND device.revoked == false
  AND evidence còn hiệu lực

DEFAULT: không thực thi.
~~~

Laptop công ty đạt chuẩn **không cho phép** Minh sửa tài liệu của Hoa ở tenant khác. Và `editor` active, là owner **không đủ** để sửa trên thiết bị lạ nếu rule cho `document.update` có điều kiện device.

## 6. Deny, step-up, quarantine và các trạng thái chưa xác minh

Không phải lúc nào cần từ chối tuyệt đối tất cả tính năng khi thiết bị chưa đủ tin cậy. Tuy nhiên, **phương án xử lý phải được mô tả tường minh trong policy** chứ không phải bỏ qua điều kiện.

| Tình huống | Hành vi an toàn cho action nhạy cảm | Có thể hỗ trợ người dùng thế nào? |
| --- | --- | --- |
| Thiết bị chưa đăng ký | Không Permit theo rule yêu cầu managed | Hướng dẫn đăng ký, chuyển tới máy được quản lý |
| Thiết bị managed nhưng không compliant | Không thực thi action nhạy cảm | Hiển thị hướng dẫn cập nhật/khắc phục |
| Thiết bị bị thu hồi hoặc quarantine | Không dùng chứng nhận/phiên cũ để Permit | Khóa phiên, yêu cầu quy trình khôi phục được phê duyệt |
| Bằng chứng posture hết hạn | Không dùng Permit phụ thuộc chứng nhận cũ | Yêu cầu kiểm tra mới qua nguồn tin cậy |
| User chưa step-up | Không thực thi action yêu cầu step-up | Khởi tạo quy trình xác thực bổ sung |
| Device PIP timeout | Không suy ra `compliant=true` | Báo lỗi tạm thời, retry có giới hạn hoặc luồng ít rủi ro **riêng biệt** |
| BYOD hợp lệ cho tác vụ thông thường | Chỉ Permit các action mà policy cho phép BYOD | Cung cấp chức năng thấp rủi ro có giới hạn |

**Step-up không biến thiết bị không compliant thành compliant.** Nếu policy bắt buộc cả hai, người dùng phải thỏa **đồng thời**. Nếu chính sách cho phép *alternative control* (ví dụ phiên truy cập cô lập, chỉ xem không tải), đó phải là rule riêng có scope và nghĩa vụ rõ; không tự động được suy ra từ việc xác thực lại.

### Đừng coi challenge là Permit

Một PDP/authorization server có thể trả tín hiệu yêu cầu `step_up_required` hoặc một obligation trước khi được quyền tiếp tục. **Action nhạy cảm phải dừng**; sau khi user hoàn tất step-up, PEP đánh giá lại với bằng chứng mới. Không chạy action trước rồi mới kiểm tra step-up.

### Trạng thái thiết bị thay đổi theo thời gian

Một laptop compliant lúc 09:00 có thể mất compliance lúc 09:10 khi EDR bị tắt hoặc thiết bị bị báo mất. Vì thế policy cần:

1. Xác định **thời gian tối đa chấp nhận bằng chứng cũ** theo action.
2. Xác định nguồn và cách truyền **sự kiện thu hồi/quarantine**.
3. Giới hạn cache và ràng buộc cache key đủ subject/device/session/tenant/action.
4. Quyết định có cần tái đánh giá ở mỗi request, mỗi giao dịch, khi export chạy hoặc khi cấp signed URL không.
5. Ghi nhận độ trễ đồng bộ và điều kiện hoạt động khi PIP/MDM không sẵn sàng.

Không có cơ chế cache nào tự đảm bảo thu hồi **tức thời** trong mọi hệ phân tán. Rủi ro chấp nhận được phải được quy định, kiểm thử và giám sát.

## 7. Mô hình policy: RBAC + ABAC + thiết bị + tenant + object

Ví dụ chính sách:

- Người dùng phải được xác thực.
- Membership phải `active` trong **tenant thật của tài liệu**.
- `document.read` trên tài liệu `normal` được phép cho thành viên active theo role đã quy định; không cần managed device.
- `document.read` trên tài liệu `restricted` yêu cầu owner active **và** thiết bị được quản lý/compliant.
- `document.update` yêu cầu editor active, owner, tài liệu `draft` và thiết bị được quản lý/compliant; với tài liệu `restricted`, cần thêm step-up.
- Mọi action khác bị từ chối nếu chưa có policy riêng.

Đây là chính sách **được chọn cho ví dụ**, không phải mặc định của mọi doanh nghiệp.

### Phân biệt nguồn thuộc tính

| Thuộc tính | Nguồn tin cậy | Không nên lấy từ |
| --- | --- | --- |
| `subject.id` | Session/token đã được xác minh | `userId` do client gửi |
| `membership.role/status` | Tenant membership service/DB | `role=editor` trong body |
| `resource.tenantId/ownerId/status` | Resource repository | `tenantId` hay `ownerId` tự khai |
| `device.managed/compliant/revoked` | PIP đáng tin đã xác minh chứng cứ | Header `X-Device-Trusted` |
| `device.boundSessionId` | Dịch vụ kiểm chứng credential/session | Cookie đặt tùy ý |
| `context.stepUpVerified` | Authentication server sau challenge hợp lệ | Checkbox do giao diện gửi |
| `context.now` | Đồng hồ server/nguồn đồng bộ thời gian | Timestamp browser tùy ý |

### Cần tránh trộn các lớp policy

Một policy RBAC trả `Permit` vì user có role editor **không tự động là Permit cuối cùng** nếu lớp device, tenant hoặc ownership còn phải xét. Nếu các rule được kết hợp ở nhiều PDP, phải xác định rõ thuật toán kết hợp và bảo đảm ràng buộc bắt buộc không bị một Permit rộng ghi đè.

Trong mô hình đơn giản, dễ bảo đảm nhất là chỉ trả `Permit` khi **phép giao của tất cả điều kiện bắt buộc** đều đúng; nếu thiếu một điều kiện thì không thực thi.

## 8. TypeScript: đánh giá thiết bị từ bằng chứng đã được xác minh

Ví dụ sau tách riêng **nguồn cung cấp dữ liệu thiết bị** và **hàm quyết định quyền**. Điều quan trọng là ứng dụng **không được parse một JSON posture từ browser rồi coi nó là trusted**. Adapter của PIP phải xác minh chữ ký/kênh và liên kết credential/thiết bị/phiên trước khi tạo `VerifiedDeviceContext`.

~~~ts
type Action = "document.read" | "document.update";

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

// Chỉ được tạo từ adapter thiết bị đáng tin, sau kiểm chứng nguồn
// chứng nhận và ràng buộc session/credential thực tế.
type VerifiedDeviceContext = {
  deviceId: string;
  tenantId: string;
  boundSubjectId: string;
  boundSessionId: string;
  managed: boolean;
  compliant: boolean;
  revoked: boolean;
  verifiedAtMs: number;
  expiresAtMs: number;
};

type AuthzContext = {
  sessionId: string;
  nowMs: number;
  stepUpVerified: boolean;
  device: VerifiedDeviceContext | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const MAX_DEVICE_EVIDENCE_AGE_MS = 5 * 60 * 1000;
const MAX_CLOCK_SKEW_MS = 30 * 1000;

function hasCurrentTrustedDevice(
  subject: Subject,
  tenantId: string,
  context: AuthzContext
): boolean {
  const d = context.device;
  if (!d) return false;

  const timesAreValid =
    Number.isSafeInteger(d.verifiedAtMs) &&
    Number.isSafeInteger(d.expiresAtMs) &&
    Number.isSafeInteger(context.nowMs) &&
    d.verifiedAtMs <= context.nowMs + MAX_CLOCK_SKEW_MS &&
    d.verifiedAtMs >= context.nowMs - MAX_DEVICE_EVIDENCE_AGE_MS &&
    d.expiresAtMs > context.nowMs;

  return timesAreValid &&
    d.boundSubjectId === subject.id &&
    d.boundSessionId === context.sessionId &&
    d.tenantId === tenantId &&
    d.managed === true &&
    d.compliant === true &&
    d.revoked === false;
}

function decideDocumentAccess(input: {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
  context: AuthzContext;
}): Decision {
  const { subject, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Rule 1: đọc tài liệu normal trong tenant theo policy minh họa.
  if (action === "document.read" &&
      resource.classification === "normal") {
    return { effect: "Permit", ruleId: "read-normal.v1" };
  }

  // Rule 2: đọc restricted phải là owner và thiết bị đạt chuẩn.
  if (action === "document.read" &&
      resource.classification === "restricted") {
    if (resource.ownerId !== subject.id) {
      return deny("RESTRICTED_NOT_OWNER");
    }
    if (!hasCurrentTrustedDevice(subject, resource.tenantId, context)) {
      return deny("DEVICE_REQUIREMENT_NOT_MET");
    }
    return { effect: "Permit", ruleId: "read-restricted.v1" };
  }

  // Rule 3: sửa phải là editor/owner/draft và thiết bị đạt chuẩn.
  if (action === "document.update") {
    if (membership.role !== "editor") return deny("EDITOR_REQUIRED");
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft") return deny("NOT_DRAFT");
    if (!hasCurrentTrustedDevice(subject, resource.tenantId, context)) {
      return deny("DEVICE_REQUIREMENT_NOT_MET");
    }
    if (resource.classification === "restricted" &&
        !context.stepUpVerified) {
      return deny("STEP_UP_REQUIRED");
    }
    return { effect: "Permit", ruleId: "update-on-managed-device.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

Hàm `decideDocumentAccess` thể hiện **ngữ nghĩa policy** cho dữ liệu đã được kiểm chứng; việc xác thực nguồn evidence phải diễn ra trước đó. Để code thật an toàn, lớp adapter cần validate schema ở runtime, reject thiếu trường/giá trị lạ và phân biệt **không có bằng chứng** với **PIP gặp lỗi** phục vụ telemetry. **Không được cho client tự tạo `VerifiedDeviceContext` chỉ vì TypeScript có kiểu này**.

`MAX_DEVICE_EVIDENCE_AGE_MS` chỉ là tham số minh họa, không phải chuẩn an toàn cho mọi action. Action nhạy cảm hơn có thể yêu cầu dữ liệu mới hơn, kiểm tra revocation tức thời theo khả năng hệ thống hoặc chặn khi không thể xác minh.

### Kiểm tra thời điểm và chống replay

Với bằng chứng thiết bị, cần xem ít nhất:

- **Issued/verified time:** không chấp nhận dữ liệu từ tương lai bất hợp lý hoặc quá cũ.
- **Expiry:** không chấp nhận evidence hết hạn ngay cả khi trường `compliant=true`.
- **Binding:** đối chiếu subject, session/credential, tenant, và device identity theo hợp đồng.
- **Integrity:** bằng chứng phải được xác thực nguồn, không sửa được bởi bên không có thẩm quyền.
- **Revocation:** xét trạng thái quarantine/mất thiết bị/thu hồi chứng chỉ trong giới hạn độ trễ đã định.
- **Policy version:** nếu quy tắc compliance thay đổi, cache/đánh giá phải biết phiên bản nào còn chấp nhận.

Không dùng một Permit của tài liệu khác, tenant khác, actor khác hoặc thiết bị khác để thực hiện request hiện tại.

## 9. Áp dụng tại server: PEP có trách nhiệm cuối cùng

Hàm policy không tự bảo vệ được dữ liệu nếu API vẫn gọi repository không qua PEP. Đoạn handler minh họa dưới đây sử dụng các hàm service giả định:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // Các hàm auth/db/devicePip/response là API minh họa.
  const actor = await requireAuthenticatedSubject(request);
  const session = await verifiedSession(request, actor);

  let document: Document | null;
  let membership: Membership | null;
  let device: VerifiedDeviceContext | null;

  try {
    // Server lấy tenant và owner từ resource thật, không từ body.
    document = await db.findDocumentById(documentId);
    if (!document) return notFound();
    membership = await db.findMembership(actor.id, document.tenantId);

    // Device PIP tự xác minh nguồn và binding credential/session.
    // Không truyền thẳng "managed=true" do client gửi vào policy.
    device = await devicePip.loadVerifiedContext({
      subjectId: actor.id,
      tenantId: document.tenantId,
      sessionId: session.id
    });
  } catch {
    // Thiếu dữ liệu thiết yếu -> không cho phép update.
    return serviceUnavailable();
  }

  const context: AuthzContext = {
    sessionId: session.id,
    nowMs: Date.now(),
    stepUpVerified: session.stepUpVerified,
    device
  };

  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Action do server ánh xạ.
    resource: document,
    membership,
    context
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    reason: decision.effect === "Deny" ? decision.reasonCode : undefined
  });

  if (decision.effect !== "Permit") return forbidden();

  // Chỉ field nội dung: không cho body đổi owner/tenant/status.
  const changes = validateEditableDocumentFields(request);

  // Implementation phải ràng buộc lại role, owner, tenant, status,
  // version trong thao tác ghi/transaction chống TOCTOU.
  const updated = await db.updateAuthorizedDraftConditionally({
    documentId: document.id,
    verifiedTenantId: document.tenantId,
    ownerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

**Lưu ý thực thi:** handler chỉ mô tả luồng. Sản phẩm thật phải có adapter thiết bị xác minh chứng cứ bằng kênh đáng tin (hoặc cơ chế ký/attestation phù hợp), kiểm tra ràng buộc với request, handle lỗi của `verifiedSession`, audit và transaction theo hướng không mở quyền. Nếu ghi audit là nghĩa vụ bắt buộc, cần bảo đảm ghi thành công trước khi action nhạy cảm được commit (hoặc dùng transaction/outbox nhất quán).

### Từ Permit tới thao tác ghi vẫn có rủi ro TOCTOU

Giả sử policy cho Minh sửa `D-101` khi là owner và tài liệu còn draft. Một request khác có thể chuyển tài liệu sang approved hoặc thu hồi membership **sau thời điểm đánh giá**.

Một phần điều kiện có thể được giữ tại lệnh ghi:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

Nếu 0 hàng được cập nhật, PEP không được trả thành công. Đồng thời, **điều kiện compliance của thiết bị không nằm trong SQL trên**: với action rủi ro cao cần xác định độ tươi bằng chứng ngay lúc commit hoặc cơ chế ràng buộc phiên/giao dịch theo yêu cầu. Một phép kiểm tra ở đầu request không bảo đảm posture sẽ mãi đúng khi job chạy lâu.

## 10. Đọc, export và tác vụ nền: enforcement theo vòng đời dữ liệu

### Xem tài liệu trên thiết bị cá nhân

Giả sử policy cho BYOD đọc `normal` nhưng chỉ cho managed device đọc `restricted`. API `GET /documents/:id` cần kiểm tra **classification thật của tài liệu** và quyết định tương ứng. Không lấy toàn bộ dữ liệu rồi để UI ẩn tài liệu restricted.

Với `GET /documents`, hệ thống phải lọc tài liệu theo tenant, membership, quyền trên từng đối tượng và context thiết bị **trước phân trang, đếm, search hoặc aggregate**. Nếu có tài liệu restricted xen lẫn normal, danh sách có thể chỉ chứa phần tử đáp ứng rule hiện tại.

### Download và signed URL

Cho phép `document.read` không tự mở `attachment.download`. Trước khi phát URL tải, cần kiểm tra action tải, file thật, tài liệu cha, tenant, device posture và thời hạn URL. URL đã phát hành có thể tiếp tục sử dụng đến khi hết hạn dù posture đổi, trừ khi kiến trúc có cơ chế thu hồi hoặc kiểm tra lại khi tải.

### Export hoặc báo cáo

`report.export` thường có rủi ro lớn vì một yêu cầu có thể tạo file chứa hàng nghìn resource. Nếu policy yêu cầu thiết bị managed/compliant, hãy kiểm tra ở bước **tạo job**; đồng thời xác định chính sách **tái đánh giá khi worker chạy** và **khi user tải kết quả**. Job dùng service account không được bỏ qua quyền của subject yêu cầu.

### Phiên đang mở và truy cập liên tục

Một quyết định Permit cho request T1 không cấp Permit cho mọi request sau đó. Khi thiết bị bị mất compliance hoặc bị thu hồi:

- request mới phải đánh giá lại theo độ mới bằng chứng đã quy định;
- phiên/credential cần cơ chế thu hồi tương ứng;
- websocket hoặc long-running session có thể cần kiểm tra lại tại những thời điểm/nghiệp vụ quan trọng;
- các job hoặc signed URL còn hiệu lực cần xử lý theo chính sách dữ liệu đã xác định.

## 11. Quản trị và bảo vệ dữ liệu thiết bị

### Quyền riêng tư và BYOD

Thông tin posture có thể chứa dữ liệu nhạy cảm về thiết bị cá nhân hoặc hành vi làm việc. Chỉ thu thập **tín hiệu tối thiểu cần thiết** để quyết định quyền:

- Ưu tiên thuộc tính tổng hợp như `managed`, `compliant` và thời điểm xác minh thay vì gửi toàn bộ danh sách ứng dụng, lịch sử duyệt web hoặc thông tin định vị.
- Đặt thời hạn lưu và quyền xem log; không đưa toàn bộ posture cá nhân vào response API.
- Phân biệt thiết bị công ty và BYOD, cung cấp mô tả minh bạch về những tín hiệu được dùng và mục đích xử lý.
- Có quy trình sửa sai nếu thiết bị hợp lệ bị đánh dấu không compliant, hỗ trợ người dùng tiếp cận tính năng qua kênh ít rủi ro được policy cho phép.

### Đồng nhất chính sách và nguồn dữ liệu

Policy có thể định nghĩa `managed & compliant` nhưng MDM/UEM hoặc EDR khác nhau ở các hệ điều hành. Nhóm bảo mật cần đặc tả rõ:

- **Cấu hình baseline** và cách biểu diễn “compliant”.
- Những tín hiệu nào có thể chứng minh trên từng nền tảng.
- Chính sách áp dụng cho thiết bị không hỗ trợ attestation đầy đủ.
- Thời gian hiệu lực, độ trễ cập nhật, điều kiện quarantine.
- Người có quyền thay đổi baseline và quy trình audit các thay đổi đó.
- Kịch bản chuyển tenant, thay chủ thiết bị hoặc mất thiết bị.

Một cảnh báo từ EDR không nhất thiết ngay lập tức là bản án bảo mật cuối cùng; điều kiện deny/quarantine cần chính sách được review, nguồn dữ liệu đáng tin và kế hoạch xử lý sai lệch.

### Audit một quyết định có thiết bị

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-105",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "policyId": "document.update.device.v1",
  "effect": "Deny",
  "reasonCode": "DEVICE_REQUIREMENT_NOT_MET",
  "deviceReference": "corp-laptop-42",
  "postureAgeMs": 420000,
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Ví dụ chỉ lưu **tham chiếu thiết bị và tuổi bằng chứng** nếu cần điều tra; không ghi serial, token, khóa riêng, toàn bộ thông tin phần cứng hoặc dữ liệu cá nhân không cần thiết. Các reason nội bộ có thể hữu ích cho audit nhưng không nên tiết lộ cho client rằng tài liệu của tenant nào/owner nào tồn tại.

## 12. Các lỗ hổng và lỗi thiết kế thường gặp

| Sai lầm | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| Tin `X-Device-Trusted: true` từ request | Giả mạo thiết bị compliant | Dùng nguồn PIP/attestation đáng tin |
| Tin User-Agent là “laptop công ty” | Bypass policy bằng chuỗi do client kiểm soát | Không dùng UA làm bằng chứng cấp quyền |
| Chỉ có cookie device ID | Sao chép cookie hoặc giả ID | Ràng buộc credential/khóa và xác minh nguồn |
| Coi passkey là thiết bị compliant | Nhầm bằng chứng xác thực với posture | Đánh giá riêng management/compliance |
| Chỉ kiểm tra mạng nội bộ/VPN | Tài khoản trên máy không an toàn vẫn được phép | Kết hợp subject/role/device posture/resource |
| Dùng compliance cũ vô hạn | Tiếp tục cấp quyền sau revoke/quarantine | TTL, revocation, policy version |
| Kiểm tra role mà bỏ tenant/owner | Cross-tenant, IDOR/BOLA | RBAC + tenant + object + context |
| Chỉ kiểm tra thiết bị ở UI | API vẫn cho bypass | PEP server-side và các job liên quan |
| PIP lỗi thì mặc định `compliant=true` | Fail-open khi dependency hỏng | Không thực thi action cần posture |
| Cached Permit gắn sai subject/device | Token replay, cross-session reuse | Scope cache đầy đủ và kiểm tra binding |
| Khi thiếu step-up vẫn thực thi | Vượt điều kiện policy | Challenge trước, đánh giá lại |
| Export chỉ check lúc bấm nút | Job/tải file mở rộng quyền | Kiểm soát scope theo từng giai đoạn |
| Thu thập toàn bộ dữ liệu BYOD | Xâm phạm quyền riêng tư | Data minimization và retention có kiểm soát |
| Chặn mọi chức năng khi BYOD | Gây gián đoạn không cần thiết | Rule ít rủi ro tường minh, không phá rule nhạy cảm |

## 13. Ma trận kiểm thử thiết bị truy cập

Giả sử:

- Minh có role `editor` active tại `T-A`, sở hữu `D-1` và `D-2`.
- `D-1`: `normal`, `draft`, tenant `T-A`.
- `D-2`: `restricted`, `draft`, tenant `T-A`.
- `D-3`: `normal`, `draft`, tenant `T-B`, owner Hoa.
- Thiết bị `L-1` được quản lý và compliant, gắn đúng phiên của Minh, posture còn hạn.
- Thiết bị `B-1` là BYOD chưa quản lý.
- Thiết bị `L-2` được quản lý nhưng không compliant.

| Subject/action/resource/context | Quyết định kỳ vọng | Lý do |
| --- | --- | --- |
| Minh đọc `D-1` trên `B-1` | **Permit** theo policy minh họa | Tác vụ ít rủi ro, normal cùng tenant |
| Minh đọc `D-2` trên `L-1` | **Permit** | Owner, tenant đúng, trusted device |
| Minh đọc `D-2` trên `B-1` | **Deny** | Restricted yêu cầu managed/compliant |
| Minh sửa `D-1` trên `L-1` | **Permit** | Editor, owner, draft, device đạt |
| Minh sửa `D-1` trên `L-2` | **Deny** | Device không compliant |
| Minh sửa `D-1` trên `B-1` | **Deny** | Thiếu bằng chứng managed/compliant |
| Minh sửa `D-2` trên `L-1`, chưa step-up | **Deny/challenge** | Restricted update cần step-up |
| Minh sửa `D-2` trên `L-1`, step-up hợp lệ | **Permit** | Tất cả điều kiện đã đạt |
| Minh sửa `D-3` trên `L-1` | **Deny** | Device tốt không tạo quyền tenant khác |
| Token Minh dùng trên thiết bị khác, không có binding hợp lệ | **Không thực thi** action nhạy cảm | Không chứng minh đúng thiết bị/phiên |
| Client tự gửi `device.compliant=true` | **Không dùng làm căn cứ** | Thuộc tính giả mạo |
| Bằng chứng `L-1` đã hết hạn | **Deny** action nhạy cảm | Freshness không đạt |
| `L-1` bị revoke/quarantine | **Deny** khi trạng thái thu hồi có hiệu lực theo thiết kế | Không sử dụng chứng nhận cũ vượt chính sách |
| Device PIP timeout khi Minh update | **Không thực thi**, lỗi tạm thời phù hợp | Không có quyết định đáng tin |
| Resource chuyển sang approved sau Permit | **Không cập nhật**, conflict | Điều kiện tại điểm ghi không còn đúng |

### Test TypeScript cho hàm policy

Đây là unit test minh họa dùng `node:test`. Giả định import các kiểu và hàm ở mục 8 trong dự án thật:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const subject: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const document: Document = {
  id: "D-1",
  tenantId: "T-A",
  ownerId: "minh",
  classification: "normal",
  status: "draft",
  version: 1
};
const device: VerifiedDeviceContext = {
  deviceId: "L-1",
  tenantId: "T-A",
  boundSubjectId: "minh",
  boundSessionId: "S-1",
  managed: true,
  compliant: true,
  revoked: false,
  verifiedAtMs: now - 1000,
  expiresAtMs: now + 60_000
};
const context: AuthzContext = {
  sessionId: "S-1",
  nowMs: now,
  stepUpVerified: false,
  device
};

function check(
  action: string,
  overrides: {
    doc?: Document;
    member?: Membership | null;
    ctx?: AuthzContext;
  } = {}
) {
  return decideDocumentAccess({
    subject,
    action,
    resource: overrides.doc ?? document,
    membership: overrides.member === undefined
      ? membership : overrides.member,
    context: overrides.ctx ?? context
  }).effect;
}

test("đọc normal hợp lệ ngay cả khi không có device managed", () => {
  assert.equal(check("document.read", {
    ctx: { ...context, device: null }
  }), "Permit");
});

test("update phải có device compliant và chưa revoke", () => {
  assert.equal(check("document.update"), "Permit");
  assert.equal(check("document.update", {
    ctx: { ...context, device: { ...device, compliant: false } }
  }), "Deny");
  assert.equal(check("document.update", {
    ctx: { ...context, device: { ...device, revoked: true } }
  }), "Deny");
});

test("device evidence sai session, tenant hoặc hết hạn", () => {
  for (const badDevice of [
    { ...device, boundSessionId: "S-OTHER" },
    { ...device, tenantId: "T-B" },
    { ...device, expiresAtMs: now - 1 }
  ]) {
    assert.equal(check("document.update", {
      ctx: { ...context, device: badDevice }
    }), "Deny");
  }
});

test("device tốt không bypass tenant hoặc owner", () => {
  assert.equal(check("document.update", {
    doc: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(check("document.update", {
    doc: { ...document, ownerId: "lan" }
  }), "Deny");
});

test("restricted yêu cầu device đáng tin và step-up khi update", () => {
  const restricted = {
    ...document, classification: "restricted" as const
  };
  assert.equal(check("document.read", {
    doc: restricted,
    ctx: { ...context, device: null }
  }), "Deny");
  assert.equal(check("document.update", {
    doc: restricted
  }), "Deny");
  assert.equal(check("document.update", {
    doc: restricted,
    ctx: { ...context, stepUpVerified: true }
  }), "Permit");
});
~~~

**Giới hạn của unit test:** fake `VerifiedDeviceContext` không chứng minh adapter thiết bị thật xác minh chứng cứ đúng. Integration test phải giả lập **device assertion giả**, token bị replay, TLS/certificate lỗi, dữ liệu từ MDM/EDR stale hoặc sai tenant, và kiểm tra **không có data leak/side effect** khi không có Permit. Test một endpoint update không thay thế test export, file, WebSocket và worker.

## 14. Những bài thực hành suy luận

### Bài 1 — Cùng role, khác thiết bị

Minh là editor active, sở hữu tài liệu draft restricted. Khi đăng nhập từ laptop công ty, MDM xác nhận compliant và session vừa hoàn thành step-up. Minh chuyển qua trình duyệt trên máy gia đình và dùng lại một bearer token cũ.

**Câu hỏi:** Có nên Permit cập nhật từ máy gia đình vì token vẫn hợp lệ?

**Gợi ý:** Không nếu rule bắt buộc managed/compliant và credential/phiên không chứng minh đúng thiết bị hiện hành. Tính hợp lệ của token user chỉ chứng minh một phần authentication, không phải device assurance hoặc quyền trên action hiện tại. Cần ràng buộc chứng cứ hoặc từ chối action nhạy cảm.

### Bài 2 — Thiết bị compliant nhưng người dùng không phải owner

Lan dùng laptop compliant và có role editor của `T-A`, nhưng cố sửa tài liệu của Minh trong cùng tenant; policy chỉ cho phép owner update.

**Câu hỏi:** Device posture có thể “bù” cho thiếu ownership không?

**Gợi ý:** Không. Role, quan hệ đối tượng và thiết bị phải cùng đạt điều kiện. Một yếu tố tốt không thay thế các điều kiện còn thiếu.

### Bài 3 — Bằng chứng posture bị chậm

MDM vừa đánh dấu `L-1` không compliant, nhưng PIP còn cache kết quả cũ trong vài phút. API export yêu cầu device compliant.

**Câu hỏi:** Thiết kế cần điều gì để giới hạn thời gian có thể tiếp tục export?

**Gợi ý:** TTL ngắn theo rủi ro, cập nhật/thu hồi cache, kiểm tra policy version/nguồn tin cậy, quy tắc không dùng evidence stale khi PIP lỗi, audit thời điểm quyết định. Không thể chỉ nhìn cờ `compliant` từ bản ghi cũ rồi coi là chắc chắn đúng mãi.

### Bài 4 — BYOD cho tác vụ ít rủi ro

Đội sản phẩm muốn cho nhân viên dùng điện thoại cá nhân đọc thông báo công khai trong tenant, nhưng không muốn tải tài liệu restricted. Có nên tạo ngoại lệ “BYOD được bỏ qua authorization” không?

**Gợi ý:** Không. Định nghĩa một **explicit allow** riêng cho loại resource/action ít rủi ro, vẫn kiểm tra membership và tenant; cấm đọc restricted/export nếu không có bằng chứng thiết bị tương ứng. Đây là cách mở trải nghiệm mà không fail-open.

### Bài 5 — Thiết bị bị đánh dấu sai

Một nhân viên đang dùng máy công ty nhưng do sự cố đồng bộ, hệ thống báo không compliant.

**Câu hỏi:** Làm thế nào vừa bảo mật vừa hỗ trợ công việc?

**Gợi ý:** Với action có điều kiện thiết bị nghiêm ngặt, không Permit khi chưa có bằng chứng; đồng thời cung cấp hướng xử lý lỗi, đánh giá lại posture, hỗ trợ admin được kiểm soát hoặc lựa chọn tính năng ít rủi ro theo policy. Không trao quyền tạm thời bằng cách bỏ qua đánh giá.

## 15. Checklist khi triển khai context-aware access theo thiết bị

- [ ] Xác định rõ action/resource nào cần managed/compliant device, không áp dụng một nhãn trust thiếu ngữ nghĩa.
- [ ] Có tiêu chí posture và nguồn bằng chứng đáng tin cậy, cùng phiên bản chính sách.
- [ ] Không tin User-Agent, fingerprint, cookie device ID hoặc header do client tự khai làm bằng chứng quyền.
- [ ] Xác minh nguồn/chuỗi tin cậy, ràng buộc bằng chứng với subject/session/credential, tenant và thiết bị.
- [ ] Phân biệt authentication, step-up, device assurance, RBAC, ownership và tenant isolation.
- [ ] Có thời hạn evidence và quy tắc thu hồi/quarantine; cache không vượt giới hạn freshness.
- [ ] Thiếu bằng chứng hoặc PIP lỗi không tạo Permit cho action có điều kiện thiết bị.
- [ ] Trạng thái device không làm role của tenant này mở quyền ở tenant khác.
- [ ] PEP tại server/enforcement layer chặn action trước khi ghi/trả dữ liệu/phát URL.
- [ ] Kiểm tra list/search/export, attachment/signed URL, background job và phiên dài theo chính sách tương ứng.
- [ ] Kiểm tra TOCTOU và sự kiện device/role/resource đổi sau quyết định.
- [ ] Test replay token, session mismatch, wrong tenant, evidence expired, revoked và forged assertion.
- [ ] Audit reason và độ mới bằng chứng ở mức tối thiểu; không thu thập/ghi log quá mức dữ liệu BYOD.
- [ ] Có quy trình khắc phục thiết bị không compliant, hỗ trợ truy cập hợp lệ và review false positive.
- [ ] Policy thay đổi phải qua review/rollout, có test hồi quy và phương án thu hồi/rollback an toàn.

## 16. Ghi nhớ

**Thiết bị truy cập là thuộc tính ngữ cảnh, không phải giấy phép vượt qua các quy tắc phân quyền.** Một quyết định đúng cần đồng thời xét **subject, action, resource, tenant, role/quan hệ đối tượng và posture thiết bị**, với bằng chứng có **nguồn đáng tin, ràng buộc đúng phiên và độ mới phù hợp**. User-Agent, IP, cookie device ID hoặc một lần đăng nhập thành công không đủ để chứng minh thiết bị được quản lý và compliant. PEP tại server chỉ thực hiện action nhạy cảm khi có **Permit cuối cùng hợp lệ**, đáp ứng mọi obligation và điều kiện còn hiệu lực; khi thiếu dữ liệu quan trọng, hệ thống phải **deny by default / fail closed**. Chính sách BYOD và quyền riêng tư cần được thiết kế tường minh, để tăng khả năng sử dụng mà không làm mất bảo vệ tài nguyên hoặc ranh giới tenant.
