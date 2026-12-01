# Nhật ký kiểm toán và bảo vệ dữ liệu xác thực trong log

## 1. Vấn đề thực tế: ghi thiếu thì không điều tra được, ghi thừa thì lộ MFA

Một nhân viên báo tài khoản bị đăng nhập trái phép lúc 02:15. Bộ phận vận hành thấy các dòng “`MFA success`” nhưng không biết **phương thức nào được dùng, phiên nào được cấp, thiết bị nào được thêm và liệu có yêu cầu khôi phục trước đó**. Việc điều tra bị đình trệ.

Một hệ thống khác ghi “đầy đủ để debug”: toàn bộ request HTTP, header `Authorization`, cookie, OTP SMS, mã dự phòng và QR chứa bí mật TOTP. Nhật ký giúp truy vết lỗi, nhưng ai đọc được log có thể **chiếm phiên hoặc sao chép yếu tố xác thực**. Chính hệ thống giám sát trở thành điểm rò rỉ.

**Nhật ký kiểm toán bảo mật (security audit logging)** giải quyết cả hai vấn đề: **ghi đủ sự kiện, đúng ngữ cảnh để xác định điều gì xảy ra**, đồng thời **không tiết lộ bí mật xác thực và dữ liệu cá nhân vượt nhu cầu**.

Bài học thuộc chương **Vận hành và ứng phó sự cố** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, có mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **security chung**, không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp IdP/SIEM.

> **Nguyên tắc xuyên suốt:** Log phải ghi **sự kiện và quyết định bảo mật**, không ghi **bằng chứng bí mật mà sự kiện đang kiểm tra**. “Đã xác minh OTP cho thử thách R1” là thông tin kiểm toán; “OTP = 482159” là tiết lộ bí mật.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **audit log**, **debug/trace**, **access log**, **event bảo mật** và **alert**.
2. Xác định các sự kiện phải ghi trong vòng đời **đăng nhập, MFA, phiên, đăng ký yếu tố, khôi phục và thu hồi**.
3. Thiết kế bản ghi có **thời điểm, chủ thể, hành động, đối tượng, kết quả, lý do, hệ thống và correlation ID**.
4. Chỉ ra những dữ liệu **không được đưa nguyên văn vào log**: mật khẩu, OTP, secret TOTP/HOTP, private key, recovery code, token, cookie và nội dung định danh nhạy cảm.
5. Phân biệt **ẩn dữ liệu (masking)**, **loại bỏ (redaction)**, **giả danh (pseudonymization)**, **băm/HMAC có khóa** và **mã hóa** trong hệ thống log.
6. Đề xuất bảo vệ **tính bí mật, toàn vẹn, sẵn sàng, lưu giữ và quyền truy cập** cho log.
7. Liên kết sự kiện giữa **IdP, RP, thiết bị authenticator, kênh push/SMS và hệ thống trợ giúp** mà không lưu bí mật.
8. Thiết kế cảnh báo phát hiện **MFA fatigue, brute force, thêm yếu tố trái phép, recovery bất thường và chiếm phiên**.
9. Áp dụng một playbook điều tra, giữ bằng chứng và kiểm thử chống rò rỉ thông tin trong log.

## 3. Phân biệt các loại nhật ký và dữ liệu quan sát

| Loại | Mục đích chính | Ví dụ MFA | Nguy cơ nếu dùng sai |
|---|---|---|---|
| **Audit/security event** | Ghi quyết định và thay đổi liên quan bảo mật | `mfa.challenge.failed`, `factor.revoked` | Thiếu thông tin nguồn, ngữ cảnh hoặc người thực hiện |
| **Application/diagnostic log** | Chẩn đoán lỗi hoạt động | “Kênh push gặp timeout” | Vô tình in body OTP, token, stack trace chứa secret |
| **HTTP access log** | Quan sát yêu cầu mạng | Request đến endpoint xác thực | Lưu token trong query string/header/cookie |
| **Distributed trace** | Theo dõi yêu cầu qua dịch vụ | Luồng RP → IdP → dịch vụ thông báo | Span attributes chứa mã thử thách hoặc dữ liệu cá nhân |
| **Metrics** | Đếm và đo xu hướng | Tỷ lệ thất bại MFA theo phương thức | Nhãn quá chi tiết làm lộ danh tính hoặc bùng nổ cardinality |
| **Alert/incident** | Nhắc cần điều tra/ứng phó | Nhiều push lạ cho cùng tài khoản | Coi tín hiệu là kết luận bị tấn công khi chưa kiểm chứng |

**Audit log không phải bản sao HTTP.** Event kiểm toán nên được tạo tại **điểm hệ thống đưa ra quyết định**, ví dụ verifier đã từ chối challenge, thay vì chỉ dựa vào access log thấy status `200`. Nhiều API trả HTTP 200 cho cả trường hợp “MFA chờ xử lý”; mã HTTP không đủ xác định kết quả xác thực.

**Alert cũng không thay audit:** cảnh báo “nghi MFA fatigue” cần liên kết ngược đến các sự kiện nguồn để phân tích, kể cả khi kết luận cuối cùng chỉ là người dùng bấm nhầm hoặc lỗi mạng.

## 4. Mô hình dữ liệu: cần ghi đủ “khi nào, ở đâu, ai, làm gì, kết quả nào”

OWASP Logging Cheat Sheet khuyến nghị log phục vụ phân tích trả lời các câu hỏi **when, where, who, what**, đồng thời ghi **outcome/status và reason** tùy trường hợp.

| Nhóm trường | Ghi gì? | Lưu ý bảo mật |
|---|---|---|
| **When** | `event_time` UTC, `recorded_at`, múi giờ chuẩn | Thời điểm diễn ra khác thời điểm log được nhận |
| **Where** | `service_id`, `environment`, `region`, `tenant_ref` | Không cần lộ sơ đồ hạ tầng cho mọi người xem |
| **Who** | `account_ref`, `actor_type`, `actor_ref` nếu đã xác minh | Người gửi request chưa chắc là chủ tài khoản |
| **What** | `event_type`, `action`, `factor_type`, `object_ref` | Không chứa nguyên văn secret/challenge |
| **Outcome** | `success`, `failure`, `pending`, `denied`, `throttled` | Phân biệt quyết định bảo mật với tình trạng vận chuyển |
| **Why** | `reason_code` ổn định, `policy_id/version` | Không tiết lộ thuật toán chống gian lận hoặc dữ liệu bí mật |
| **Correlation** | `event_id`, `request_ref`, `trace_ref`, `session_ref` được bảo vệ | Không dùng raw cookie, token hoặc credential như ID log |
| **Risk context** | Phương thức, AAL/context khi được xác minh, tín hiệu rủi ro | Gắn nguồn dữ liệu và mức tin cậy, tránh suy đoán |
| **Administrative** | `approver_ref`, `change_ticket_ref`, thay đổi trước/sau ở mức trạng thái | Không sao chép hồ sơ định danh hoặc mã phục hồi |

**Tên trường là ví dụ thiết kế**, không phải schema bắt buộc của NIST/OWASP. Cần chuẩn hóa kiểu dữ liệu, schema version, tên event và tính tương thích với hệ thống tiếp nhận.

### Một event mẫu an toàn

~~~json
{
  "schema_version": "1",
  "event_id": "evt-demo-001",
  "event_time": "2026-12-01T03:12:40Z",
  "recorded_at": "2026-12-01T03:12:41Z",
  "service_id": "identity-verifier",
  "environment": "production",
  "tenant_ref": "tenant-demo",
  "event_type": "mfa.challenge.rejected",
  "account_ref": "account-pseudonym-17",
  "actor_type": "unverified_claimant",
  "request_ref": "authreq-demo-09",
  "session_ref": "opaque-safe-log-reference",
  "factor_ref": "factor-reference-02",
  "factor_type": "totp",
  "outcome": "failure",
  "reason_code": "invalid_or_expired_proof",
  "policy_version": "mfa-policy-v4",
  "correlation_id": "flow-demo-123"
}
~~~

Các giá trị trên là **dữ liệu giả để minh họa**. `session_ref` phải được tạo theo cơ chế an toàn, **không phải cookie phiên thật hoặc giá trị token chỉ được đổi tên**. Dữ liệu thực có thể cần thêm các trường theo chính sách và nguyên tắc tối thiểu hóa.

## 5. Danh mục sự kiện MFA cần ghi vết

### 5.1. Đăng nhập và thử thách xác thực

| Sự kiện mẫu | Điều được chứng minh | Trường cần tương quan |
|---|---|---|
| `authentication.started` | Một yêu cầu đăng nhập được tạo | account/tenant (nếu biết), request, client, thời điểm |
| `primary_factor.verified` | Yếu tố đầu tiên được kiểm chứng thành công | request, factor type, chính sách |
| `primary_factor.rejected` | Bằng chứng đầu tiên không hợp lệ | reason code, phạm vi throttling |
| `mfa.challenge.issued` | Một thử thách MFA được phát hành | request, factor ref, loại kênh, hạn dùng tham chiếu |
| `mfa.delivery.attempted` | Hệ thống cố gửi OTP/push | channel ref, trạng thái gửi, request |
| `mfa.delivery.failed` | Nhà cung cấp báo lỗi vận chuyển | lỗi phân loại, provider ref an toàn |
| `mfa.proof.verified` | Verifier đã kiểm tra thành công bằng chứng | request, authenticator, factor, outcome |
| `mfa.proof.rejected` | Bằng chứng không đạt | nguyên nhân tổng quát, giới hạn thử |
| `mfa.challenge.expired` | Challenge hết hiệu lực | request, expiry, trạng thái |
| `mfa.challenge.replayed` | Bằng chứng đã dùng bị gửi lại | request, loại replay, kết quả từ chối |
| `mfa.challenge.throttled` | Hệ thống giới hạn thử sai | scope, policy, retry semantics |
| `authentication.completed` | Đã chốt xác thực và cấp kết quả phù hợp | session ref, assurance, auth_time |
| `authentication.denied` | Kết thúc yêu cầu mà không cấp quyền | request, reason, risk decision |

**Phân biệt:** `delivery.success` nghĩa thông điệp được chấp nhận hoặc gửi tới kênh, **không phải** `proof.verified`. Một phản hồi push đến chậm hoặc callback trùng lặp cũng không nên sinh thêm một `authentication.completed`.

### 5.2. Vòng đời yếu tố và tài khoản

| Sự kiện mẫu | Tại sao quan trọng? |
|---|---|
| `factor.enrollment.requested` | Xem ai bắt đầu thêm yếu tố mới và ở phiên nào |
| `factor.enrollment.authorized` | Bằng chứng xác thực lại/step-up cho phép thay tài khoản |
| `factor.control_verified` | Yếu tố mới chứng minh được quyền kiểm soát |
| `factor.bound` | Authenticator thực sự được gắn với tài khoản |
| `factor.suspended` / `factor.revoked` | Xác định yếu tố nào không còn được phép đăng nhập |
| `factor.secret.rotated` | Biết secret TOTP/HOTP đã được thay, **không log secret cũ/mới** |
| `factor.recovery_code.used` | Theo dõi mã dự phòng đã tiêu thụ một lần |
| `recovery.requested` / `recovery.completed` | Phát hiện khôi phục tài khoản bất thường |
| `recovery.manual_override` | Giám sát ngoại lệ helpdesk có nguy cơ bypass MFA |
| `recovery.contact_changed` | Theo dõi thay email/số dùng để phục hồi |
| `policy.authentication.changed` | Ai đổi yêu cầu MFA, ngưỡng thử sai, fallback |
| `admin.privilege.changed` | Đổi quyền có thể làm tăng rủi ro phiên đã xác thực |
| `account.locked` / `account.unlocked` | Điều tra password spraying, DoS và khóa nhầm |

**NIST SP 800-63B-4** yêu cầu CSP duy trì bản ghi các authenticator gắn với tài khoản và đưa ra yêu cầu thông báo độc lập cho các sự kiện như gắn authenticator và account recovery. **Đó là yêu cầu quản lý vòng đời/notification; không có nghĩa mọi trường log ví dụ ở bảng là trường NIST bắt buộc.**

### 5.3. Phiên, liên kết danh tính và tác vụ nhạy cảm

- `session.created`, `session.renewed`, `session.terminated`, `session.invalidated`.
- `federation.assertion.accepted`, `federation.assertion.rejected` với issuer/audience và loại lỗi **đã chuẩn hóa**.
- `federation.reauthentication.requested`, `federation.step_up.completed`, `federation.freshness.rejected`.
- `token.revocation.requested`, `token.revocation.completed`; **không lưu token**.
- `sensitive_action.step_up.required` và `sensitive_action.authorized` gắn với **đúng transaction/request**.
- `anomaly.mfa_fatigue.suspected`, `anomaly.credential_stuffing.suspected`, `incident.reported_by_user`.

Với OIDC, có thể lưu thông tin **issuer, client ref, thời điểm xác thực `auth_time` đã kiểm chứng, mức assurance**; không ghi nguyên văn ID token/access token. Với SAML, ghi **assertion reference an toàn, thời điểm `AuthnInstant` và kết quả kiểm tra**, không dump XML assertion chứa claims cá nhân.

## 6. Ghi vết các trường hợp thất bại mà không làm lộ thông tin

Lỗi xác thực cần được ghi để phát hiện brute force, MFA fatigue, đoán recovery code và cấu hình sai. Nhưng thông báo công khai và nội dung log **không nhất thiết giống nhau**:

- **Trước người chưa xác minh:** dùng thông điệp trung tính, không tiết lộ tài khoản có tồn tại, yếu tố nào được đăng ký hay OTP vừa nhập “gần đúng”.
- **Trong log có kiểm soát:** ghi `reason_code` có phân loại phù hợp như `expired`, `rate_limited`, `invalid_proof`, `authenticator_revoked`; cân nhắc giảm độ chi tiết nếu nó có thể bị attacker lấy qua công cụ hỗ trợ.
- **Trong màn hình quản trị:** người có quyền mới được xem mức chi tiết phù hợp nhiệm vụ.
- **Khi nhập sai hàng loạt:** lưu tổng số lần thất bại/nguồn theo phạm vi chứ không lặp nguyên mã đoán.

**Không dùng việc đếm event log làm bộ đếm chống brute force chính.** Rate limiting phải là **kiểm soát nhất quán tại verifier**, không phụ thuộc vào việc SIEM nhận log nhanh hay chậm. Log phản ánh quyết định; nó không thay trạng thái xác thực.

## 7. Những dữ liệu không được ghi nguyên văn

| Dữ liệu | Ví dụ vị trí dễ lọt vào log | Cách xử lý |
|---|---|---|
| **Mật khẩu/PIN** | Request body, exception, debug parameter | Không ghi; redaction tại nguồn |
| **OTP SMS/email/voice** | Body xác minh, response lỗi, payload SMS | Chỉ ghi trạng thái đúng/sai, challenge reference |
| **TOTP/HOTP secret** | QR provisioning, URI `otpauth://`, database debug | Không dump; bảo vệ trong kho bí mật riêng |
| **Recovery code** | Form recovery, thông báo phát mã, ticket hỗ trợ | Không ghi giá trị; log sự kiện tiêu thụ/thu hồi |
| **WebAuthn private key/seed** | Thiết bị hoặc kho khóa, lỗi tích hợp | Không thu thập vào hệ thống log |
| **Sinh trắc học thô** | Ảnh mặt/vân tay, mẫu sinh trắc | Không dump vào log; nếu xử lý theo nghiệp vụ riêng cần cơ chế bảo vệ tương ứng |
| **Cookie/session ID** | Header `Cookie`, Set-Cookie, request trace | Không ghi raw; dùng tham chiếu phiên an toàn |
| **Access/refresh/ID token** | Header `Authorization: Bearer ...`, callback OIDC | Không ghi raw; log issuer/client/claims tối thiểu đã kiểm tra |
| **SAML assertion** | Body POST/RelayState, XML dump | Không ghi nguyên văn; lưu loại kết quả và correlation |
| **API keys/client secrets** | Config/env dump, OAuth client auth | Không ghi; thu hồi/luân chuyển nếu lộ |
| **Link reset có token** | URL path/query, referer, access log | Bỏ token khỏi log, tránh token trong URL khi có lựa chọn thiết kế an toàn |
| **Giấy tờ/PII** | Recovery ticket, ảnh/địa chỉ/số điện thoại | Tối thiểu hóa, che/giả danh, phân quyền và lưu giữ đúng mục đích |

**JWT trông giống ba phần Base64URL nhưng không phải bí mật đã được ẩn**: body token có thể chứa thông tin nhận dạng và bản thân token có thể là **bearer credential**. Đừng ghi toàn bộ JWT chỉ vì nghĩ nó “đã mã hóa”. Đa số JWT thông thường là **mã hóa định dạng, không phải mã hóa giữ bí mật nội dung**.

**Tài liệu đính kèm** cũng là nguồn log leak: file trace, ảnh chụp màn hình, crash dump, support bundle hoặc bản xuất SIEM có thể vô tình chứa QR, mã dự phòng và token dù log thông thường đã được làm sạch.

## 8. Loại bỏ, che, giả danh, băm hay mã hóa: chọn đúng công cụ

| Phương án | Sử dụng khi nào? | Giới hạn |
|---|---|---|
| **Không thu thập (omit)** | Mật khẩu, OTP, private key, bearer token | An toàn nhất với dữ liệu không cần cho audit |
| **Redaction** | Pipeline có thể gặp giá trị nhạy cảm trong field đã biết | Phải thực hiện **trước khi lưu/chuyển ra nơi không tin cậy** |
| **Masking** | Cần hiển thị một phần không nhạy cảm cho nhân viên | Một phần còn lại vẫn có thể nhận diện cá nhân |
| **Pseudonymization** | Cần tương quan tài khoản qua sự kiện | Có thể tái liên kết; vẫn là dữ liệu cần bảo vệ |
| **HMAC/keyed digest** | Cần tham chiếu ổn định mà không đưa ID gốc vào log | Phải bảo vệ và quản lý khóa HMAC; khóa có thể cần luân chuyển |
| **Encryption** | Có căn cứ thật sự cần giữ dữ liệu nhạy cảm | Dữ liệu vẫn được lưu và giải mã được; không thay nguyên tắc tối thiểu hóa |
| **Aggregation** | Chỉ cần đếm xu hướng | Không đủ để điều tra một tài khoản cụ thể |
| **Tokenization** | Dùng một ID thay thế, tra cứu trong kho quyền hạn hẹp | Bảng ánh xạ và quyền tra cứu phải được bảo vệ |

### Vì sao không nên băm thuần mọi thứ rồi tưởng an toàn?

- Email/số điện thoại có **không gian giá trị đoán được**; băm thuần dễ bị dò bằng từ điển.
- OTP sáu chữ số chỉ có khoảng một triệu khả năng; **băm OTP để đưa vào log không làm nó phù hợp để ghi log**.
- Session ID/token có giá trị cao về bảo mật; nếu không cần đối chiếu chính xác, **không thu thập** là tốt hơn.

Nếu cần tham chiếu giữa các event, có thể tạo **log_session_ref** độc lập, không phải giá trị dùng xác thực. Khi dùng digest có khóa, cần thiết kế phạm vi, quản lý khóa, quyền truy cập và cách liên kết qua các đợt luân chuyển khóa; không để một hash ID trở thành **vé truy cập**.

## 9. Cách tránh lộ bí mật qua đường thu thập log

Một chính sách “không log OTP” trên ứng dụng không đủ nếu **reverse proxy, API gateway, APM, message broker hoặc crash reporter** vẫn ghi nguyên payload.

~~~mermaid
flowchart LR
    U["Ứng dụng / IdP / RP"] --> F["Bộ lọc tại nguồn<br/>allowlist field + redaction"]
    F --> Q["Kênh chuyển log được bảo vệ"]
    Q --> V["Ingest kiểm tra schema<br/>và lọc lần hai"]
    V --> S["Kho audit tập trung<br/>mã hóa + phân quyền"]
    S --> D["Phát hiện / điều tra"]
    S --> R["Lưu giữ có kiểm soát<br/>và xóa đúng hạn"]
    X["Proxy, trace, crash, support"] --> F
~~~

**Nguyên tắc phòng thủ nhiều lớp:**

1. **Không tạo field nhạy cảm ngay từ nguồn**; không dùng dump body/header cho luồng đăng nhập.
2. Dùng **allowlist field** cho event kiểm toán, thay vì log toàn bộ object rồi cố lọc bằng regex.
3. Có **redaction tại nguồn** trước khi log đi vào console, container log, agent hoặc queue.
4. Có bộ lọc tại **ingestion** như lớp bổ sung, nhưng không coi nó là giải pháp thay thế lọc trước khi truyền.
5. **Không phụ thuộc độc nhất regex** để phát hiện mọi token; định dạng bí mật có thể thay đổi.
6. Kiểm tra cả **error paths**: exception handler, retry, timeout, debug mode và 4xx/5xx.
7. Không gửi secret vào **telemetry của bên thứ ba** nếu không có quyền, phạm vi bảo vệ và mục đích hợp lệ.
8. Phân tách quyền xem log nghiệp vụ với quyền đọc **audit bảo mật**, kể cả đối với nhóm hỗ trợ.

Một hệ thống có thể rất tốt trong việc ghi audit bảo mật nhưng vẫn rò dữ liệu ở **HTTP access log** vì URL có chứa recovery token. Bảo vệ phải bao phủ **toàn bộ đường đi dữ liệu**, không chỉ một thư viện logging.

## 10. Gắn sự kiện giữa IdP, RP và kênh xác thực mà không dùng token làm correlation ID

Một chuỗi thực tế có thể đi qua:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng RP
    participant I as IdP / Verifier
    participant D as Authenticator
    participant S as Hệ thống audit
    U->>RP: Bắt đầu đăng nhập
    RP->>I: Yêu cầu auth R1
    RP->>S: Log RP request ref R1
    I->>S: Log challenge phát cho R1
    I->>D: Gửi challenge qua kênh được bảo vệ
    D->>I: Trả lời xác thực R1
    I->>S: Log proof verified/rejected
    I->>RP: Trả kết quả liên kết theo giao thức
    RP->>S: Log assertion validated + session ref
    RP-->>U: Cấp phiên hoặc từ chối
~~~

**Các khóa nối log cần phân vai:**

- `correlation_id` / `trace_id`: hỗ trợ nối các span/điểm phục vụ của một hành trình; không tự chứng minh caller hợp lệ.
- `authentication_request_ref`: tham chiếu một yêu cầu xác thực cụ thể, tránh nối nhầm hai tab hay phiên đồng thời.
- `factor_ref`: định danh nội bộ hoặc giả danh của authenticator đã đăng ký; không chứa seed hay private key.
- `session_log_ref`: tham chiếu phục vụ audit, **không phải** cookie có thể dùng để chiếm phiên.
- `federation_event_ref`: nối kết quả IdP với RP theo **ID sự kiện an toàn**, không in assertion/token ra log.

**Không lấy token hoặc nonce bí mật làm `correlation_id`.** ID dùng để truy vết được truyền qua nhiều dịch vụ, có thể xuất hiện trong dashboard, ticket và bản xuất; vì thế nó không được có **quyền xác thực** nếu bị lộ.

### Ví dụ đối chiếu ba nguồn

| Bên ghi | Event | Ref liên kết | Kết quả |
|---|---|---|---|
| RP | `authentication.started` | `R1` | pending |
| IdP | `mfa.challenge.issued` | `R1` | issued |
| Push gateway | `delivery.completed` | `R1` | delivered |
| IdP | `mfa.proof.rejected` | `R1` | invalid/expired |
| RP | `authentication.denied` | `R1` | no session |

Nếu chỉ xem log gateway, điều tra viên thấy push “đã giao” và có thể **kết luận sai rằng MFA đã thành công**. Quyết định thật nằm ở verifier và RP.

## 11. Thời gian và thứ tự sự kiện: vì sao chỉ sắp theo timestamp dễ sai?

Trong hệ thống phân tán:

- Thiết bị có thể offline, **thời điểm sự kiện** khác **thời điểm log được nhận**.
- Các node có thể lệch đồng hồ, dẫn đến event “đã xác thực” nhìn như xảy ra trước “phát challenge”.
- Callback push có thể đến **muộn, trùng hoặc sai thứ tự**.
- Hàng đợi log có thể retry; **hai bản ghi giống nhau không nhất thiết là hai lần xác thực**.
- SIEM có thể nhận sự kiện IdP sau RP dù IdP thực hiện bước đó trước.

Cách xử lý:

1. Lưu **event_time UTC** và **ingest_time** riêng, với thông tin nguồn và độ lệch nếu có.
2. Đồng bộ đồng hồ hạ tầng bằng cơ chế được tổ chức phê duyệt.
3. Dùng **event_id duy nhất** để tránh đếm trùng, và `request_ref`/state transition để dựng lại quan hệ.
4. Phân biệt **bằng chứng quyết định** tại verifier với timestamp do thiết bị/client tự khai.
5. Không dùng log để **thay thế** state machine và khóa tiêu thụ nguyên tử của OTP/push.
6. Trong điều tra, nêu rõ **thứ tự chắc chắn** (do request/state) và **thứ tự ước lượng** (do timestamp).

**Không suy đoán** rằng ba bản ghi `mfa.proof.verified` trùng nhau có nghĩa người dùng đăng nhập thành công ba lần. Kiểm tra `event_id`, `authentication_request_ref`, `session_ref` và kết quả cấp phiên.

## 12. Bảo vệ tính bí mật của log

Nhật ký xác thực có thể cho biết người dùng đăng nhập lúc nào, sử dụng phương thức gì, từ nguồn nào và khi nào mất thiết bị. Đây là dữ liệu có thể ảnh hưởng quyền riêng tư và bảo mật tổ chức.

**Các lớp bảo vệ:**

- **Truyền tải:** dùng kênh bảo vệ xác thực bên gửi/nhận giữa agent, collector và kho log.
- **Lưu trữ:** mã hóa ổ đĩa/kho phù hợp, quản lý khóa riêng và kiểm tra khả năng khôi phục.
- **Phân quyền:** RBAC/ABAC theo nhiệm vụ; nhóm hỗ trợ không mặc nhiên xem mọi audit IdP; ngăn tự duyệt quyền xem log.
- **Tách môi trường:** log production không chảy vào sandbox/dev hoặc tài khoản cá nhân.
- **Xuất dữ liệu:** kiểm soát quyền download/share, giới hạn trường, watermark/audit khi cần.
- **Tra cứu:** hạn chế những câu truy vấn trả về dữ liệu cá nhân diện rộng.
- **Sao lưu:** backup log cũng cần mã hóa, kiểm soát quyền và thời hạn tương ứng.
- **Đối tác vận hành:** xác định rõ quyền xử lý dữ liệu trong nền tảng SIEM/APM, vị trí xử lý và yêu cầu lưu giữ.

**Mã hóa không hợp thức hóa việc log mật khẩu hoặc OTP.** Nếu dữ liệu đó **không cần được giữ**, biện pháp đúng là loại bỏ. Khi một log chứa secret đã bị sao chép, chỉ bật mã hóa từ hôm sau **không xử lý những bản sao cũ**.

## 13. Bảo vệ toàn vẹn và khả năng sẵn sàng của log

Đối tượng tấn công có thể cố **xóa dấu vết**, **chèn event giả** hoặc **làm nghẽn pipeline log** trong khi chiếm tài khoản.

| Rủi ro | Kiểm soát |
|---|---|
| Nhân viên có quyền xóa log của chính thao tác | Phân tách nhiệm vụ, cơ chế append-only/immutable phù hợp |
| Kẻ gian sửa timestamp hoặc reason code | Kiểm soát tính toàn vẹn, dấu thời gian nguồn đáng tin, checksum/chữ ký theo kiến trúc |
| Agent log bị tắt âm thầm | Health check, heartbeat và cảnh báo mất nguồn log |
| Hàng đợi đầy hoặc SIEM ngừng nhận | Bộ đệm có giới hạn, giám sát mất event, kế hoạch hồi phục |
| Quá tải bởi log debug | Giới hạn nhiễu, giữ event bảo mật ưu tiên, định mức lưu trữ |
| Event bị gửi trùng khi retry | Event ID, idempotent ingestion, phân biệt audit event với action |
| Log injection qua tên tài khoản/user-agent | Encode/sanitize, schema có kiểu, kiểm tra ký tự điều khiển |
| Truy cập sai quyền vào dashboard | IAM riêng cho người đọc log, kiểm toán mọi truy vấn nhạy cảm |

NIST SP 800-53 có nhóm kiểm soát **AU** liên quan ghi vết, bảo vệ thông tin kiểm toán, xem xét sự kiện và lưu giữ. **Mức áp dụng phụ thuộc baseline và yêu cầu tổ chức**; không suy ra mọi hệ thống MFA đều phải lưu số ngày cố định chỉ từ tên một kiểm soát.

### Log injection: ví dụ đáng chú ý

Giả sử một attacker nhập username chứa ký tự xuống dòng và nội dung trông giống event:

~~~text
Input chưa được kiểm soát:
  user="unknown
  2026-12-01 admin_login_success account=root"

Log nối chuỗi không an toàn có thể khiến người xem tưởng
dòng thứ hai là một sự kiện thành công thật.
~~~

**Bảo vệ:** sử dụng event có cấu trúc, encode ký tự điều khiển trong trường không tin cậy, xác thực độ dài/kiểu dữ liệu và **không bao giờ coi text do người dùng cung cấp là bản ghi audit do server tạo**.

## 14. Log retention: lưu đủ lâu để điều tra, không giữ vô hạn

Thời gian lưu log không thể chọn tùy tiện bằng một con số chung. Cần cân bằng:

- **Nhu cầu điều tra:** bao lâu sau sự cố người dùng mới phát hiện đăng nhập lạ hoặc thêm authenticator?
- **Yêu cầu nội bộ/chuẩn/pháp lý áp dụng:** hệ thống nào phải có thời hạn lưu cụ thể?
- **Mức nhạy cảm:** log chứa metadata tài khoản và thời điểm đăng nhập có nguy cơ riêng tư.
- **Chi phí và dung lượng:** giữ mọi debug log mãi có thể làm mất khả năng tìm event quan trọng.
- **Độ tin cậy bằng chứng:** lưu thông tin đầy đủ về schema, nguồn, chain of custody khi cần.
- **Xóa an toàn:** thực thi retention cho kho chính, bản sao, backup, môi trường phân tích và bản xuất khi đến hạn.

### Chiến lược phân tầng mang tính mẫu

| Loại dữ liệu | Mục tiêu lưu | Phương pháp |
|---|---|---|
| Debug/trace nhiều chi tiết | Xử lý sự cố vận hành ngắn hạn | Hạn ngắn, lọc mạnh, bật tạm thời có kiểm soát |
| Security event đã chuẩn hóa | Phát hiện bất thường và điều tra sự cố | Truy vấn nhanh với quyền phân tầng |
| Audit của thay authenticator/recovery | Khôi phục chuỗi quyết định, phê duyệt | Lưu dài hơn theo chính sách cụ thể |
| Bằng chứng vụ việc đang điều tra | Điều tra và đáp ứng yêu cầu bảo toàn | Legal hold/case hold có phê duyệt, giới hạn truy cập |
| Bản xuất/ticket | Trao đổi tình huống cụ thể | Bản rút gọn, ẩn dữ liệu và có hạn xóa |

**Không áp ngầm mốc “90 ngày/1 năm/7 năm” cho mọi tổ chức.** Khi cần số ngày cụ thể, phải xác định quy định áp dụng và chủ dữ liệu. Legal hold cũng phải có căn cứ và quy trình quản trị riêng, không là lý do giữ vô hạn mọi log của mọi người.

## 15. Chính sách truy cập log: ai được xem điều gì?

Một dashboard SIEM có thể chứa cả thất bại MFA của nhân viên, thay kênh recovery và thời điểm đăng nhập quản trị viên. Không phải mọi người làm kỹ thuật đều cần xem đầy đủ.

| Vai trò | Cần xem | Không nên có mặc định |
|---|---|---|
| **Security analyst** | Event bảo mật, nguồn, correlation, risk signals phù hợp | OTP/token/secret (không được lưu ngay từ đầu) |
| **Helpdesk** | Trạng thái hỗ trợ/đã gửi thông báo, kết quả tổng quát | Lịch sử chi tiết của mọi tài khoản, khả năng tải raw log |
| **Application operator** | Sức khỏe dịch vụ, timeout, lỗi tích hợp đã ẩn nhạy cảm | PII và dữ liệu yếu tố không liên quan vận hành |
| **Identity administrator** | Thay MFA, binding/revocation, chính sách, phê duyệt | Quyền xóa/sửa lịch sử của chính thao tác của mình |
| **Auditor** | Bằng chứng theo phạm vi kiểm toán, đối soát change | Truy cập trực tiếp tất cả tài khoản production không giới hạn |
| **Incident responder** | Tập event được mở rộng theo vụ việc | Bản xuất vĩnh viễn không bảo vệ, chia sẻ ngoài vụ việc |

**Kiểm toán cả việc xem log** đối với quyền truy vấn nhạy cảm: ai truy cập, tìm gì ở mức phù hợp, đã xuất dữ liệu nào, theo ticket hoặc lý do nào. Tránh để người quản lý log **được xóa dấu vết truy cập của chính mình**.

## 16. Phát hiện bất thường từ event MFA: tín hiệu, không phải kết luận

Một hệ thống giám sát đáng tin cần nối nhiều tín hiệu để đưa ra mức nghi ngờ, thay vì coi một thất bại đơn lẻ là bằng chứng chiếm tài khoản.

| Mẫu sự kiện | Có thể phản ánh | Hành động phù hợp |
|---|---|---|
| Nhiều `mfa.proof.rejected` từ các nguồn cho một account | Dò OTP, bot phân tán | Rate limiting phía verifier, cảnh báo theo rủi ro |
| Nhiều `challenge.issued` push nhưng ít xác thực thành công | MFA fatigue, spam hoặc người dùng không nhận push | Hạn chế push, hỏi “Không phải tôi”, xác minh sự cố kênh |
| Nhiều `factor.enrollment.requested` sau login bất thường | Chuẩn bị gắn yếu tố của attacker | Step-up/giới hạn binding, điều tra phiên |
| `recovery.completed` rồi `factor.bound` và `session.created` lạ | Có thể account takeover qua recovery | Xác minh chủ tài khoản, thu hồi factor/phiên nếu cần |
| `factor.revoked` rồi vẫn có `mfa.proof.verified` của factor đó | Lỗi đồng bộ trạng thái hoặc thu hồi không hiệu lực | Điều tra khẩn, kiểm tra mọi verifier |
| `federation.freshness.rejected` tăng đột biến | IdP không trả auth_time đúng hoặc policy mới không phù hợp | Kiểm tra cấu hình, không bỏ qua freshness |
| Nhiều `account.locked` cho người dùng hợp lệ | Khóa nhầm/DoS do attacker | Điều chỉnh anti-lockout, hỗ trợ người dùng |
| Log agent biến mất ngay sau admin action | Có thể tắt giám sát hoặc lỗi hạ tầng | Bảo vệ nguồn và điều tra kiểm soát logging |

**Tránh over-alerting:** nhiều thất bại MFA có thể do điện thoại mất mạng, đồng hồ TOTP lệch hoặc người dùng nhầm mã. Cần ngưỡng, mẫu hành vi, tương quan, điều kiện thời gian và con người đánh giá. Không tự động khóa hàng loạt tài khoản chỉ vì một nguồn đo lường mới bị lỗi.

**Chỉ số nên theo dõi:** tỷ lệ log quan trọng bị thiếu, độ trễ ingest, trường hợp metadata sai schema, tỷ lệ correlation thành công giữa IdP/RP, số mã/secret phát hiện trong log, số event replay được chặn, thời gian phản ứng với báo cáo yếu tố lạ.

## 17. Playbook ứng phó khi nghi có rò rỉ dữ liệu xác thực trong log

**Tình huống:** đội bảo mật phát hiện ứng dụng từng ghi nguyên văn header `Authorization` và mã TOTP provisioning vào log aggregator.

1. **Xác định phạm vi:** thời gian phát sinh, dịch vụ, loại secret, tài khoản bị ảnh hưởng, nơi dữ liệu đã được sao chép, quyền những người có thể đọc.
2. **Chặn nguồn rò rỉ:** loại field nhạy cảm tại nguồn, tắt chế độ dump, kiểm tra proxy/tracer/error handler; không chỉ sửa dashboard.
3. **Giới hạn tiếp cận:** cô lập bản log/bản xuất/ticket có chứa secret, thu hẹp quyền đọc, dừng việc chia sẻ tiếp.
4. **Xử lý credential đã lộ theo mức rủi ro:** thu hồi token/session còn hiệu lực, thay TOTP/HOTP seed, phát lại recovery code, xem xét khóa/credential khác nếu thực sự bị ảnh hưởng.
5. **Đánh giá dữ liệu đã dùng:** liệu có phiên bất thường, đăng nhập lạ, thêm yếu tố mới hoặc lạm dụng token sau thời điểm lộ?
6. **Giữ bằng chứng có kiểm soát:** bảo toàn bản gốc cần thiết trong kho hạn chế theo quy trình ứng phó; **không** sao chép secret vào biên bản hoặc kênh chat.
7. **Làm sạch bản sao:** xác định chính sách xóa/thu hồi trong hệ thống log, backup, export và bên thứ ba; không xóa bằng chứng đang được bảo toàn trái quy trình.
8. **Thông báo theo quy trình áp dụng:** phối hợp bảo mật, pháp chế/quyền riêng tư, chủ tài khoản và các bên liên quan tùy mức ảnh hưởng.
9. **Kiểm thử và đóng sự cố:** xác minh nguồn không còn ghi secret, token cũ bị từ chối, đường log đã bảo vệ, alert hoạt động; ghi bài học cải tiến.

**Một mật khẩu hoặc bearer token đã xuất hiện trong log phải được đánh giá như một bí mật có khả năng bị tiết lộ**, không chỉ là vấn đề “định dạng log”. Nhưng **public key FIDO2** không phải private key: cần xác định loại vật liệu cụ thể trước khi quyết định phạm vi rotation.

### Cách chọn mức độ ưu tiên

| Dữ liệu bị lộ | Rủi ro gần nhất | Hướng xử lý |
|---|---|---|
| OTP ngắn hạn đã hết hạn, bị từ chối và không tái sử dụng | Giá trị xác thực trực tiếp thấp hơn; vẫn có metadata nhạy cảm | Xác minh thực sự hết hạn/đã dùng, hạn chế log, điều tra thời điểm |
| **TOTP/HOTP seed còn hoạt động** | Có thể tạo mã tương lai | Thu hồi/luân chuyển seed và kiểm tra đăng nhập |
| **Recovery code chưa dùng** | Có thể mở đường khôi phục | Thu hồi bộ mã, cấp lại an toàn |
| **Access/refresh token còn hiệu lực** | Có thể cấp/truy cập phiên không cần MFA mới | Revoke, kiểm tra session/API access |
| **Private key/secret ký** | Có thể giả bằng chứng hoặc token theo phạm vi khóa | Quản lý rotation khẩn cấp theo phạm vi key và trust chain |
| **PII/địa chỉ/số điện thoại** | Quyền riêng tư, phishing, social engineering | Thu hẹp quyền, điều tra truy cập, đánh giá yêu cầu thông báo |
| **Chỉ credential ID/public key** | Không tự cho phép ký như private key | Xem quyền riêng tư, tính toàn vẹn hồ sơ, có bị sửa/binding trái phép không |

## 18. Ba tình huống thực tế cần phân tích

### Tình huống A — Log lưu mã OTP để debug lỗi

**Bối cảnh:** một nhóm ghi `otp_entered=123456` và `expected_otp=123456` để chẩn đoán lỗi xác minh. Hệ thống quản lý log có hàng chục người được quyền xem và xuất CSV.

**Lỗi:** log chứa mã xác thực và có thể giúp kẻ gian dùng mã trong thời hạn hiệu lực. Dù OTP chỉ dùng một lần, log vẫn tiết lộ bí mật, thói quen người dùng và các yếu tố khác.

**Cách sửa:** ghi `request_ref`, loại authenticator, `outcome`, `reason_code` và thời gian; nếu cần debug lệch TOTP, ghi **mức lệch đã phân loại** hoặc trạng thái đồng hồ, **không ghi mã**. Đánh giá việc thu hồi theo phạm vi rò và xử lý các bản log cũ.

### Tình huống B — Attacker thêm khóa FIDO2, log chỉ có “success”

**Bối cảnh:** một tài khoản quản trị bị chiếm phiên, sau đó xuất hiện credential WebAuthn mới. Log chỉ có dòng “`MFA setup success`” không có request, factor reference, actor hay bằng chứng reauthentication.

**Lỗi:** không thể xác định **ai cấp quyền gắn khóa**, có vượt qua bước kiểm tra người đang sở hữu tài khoản không, và credential nào cần thu hồi.

**Cách sửa:** ghi tách biệt `factor.enrollment.requested`, `factor.enrollment.authorized`, `factor.control_verified`, `factor.bound`, `notification.sent`, `factor.revoked` với correlation ID và factor reference đã bảo vệ; không lưu private key, ảnh sinh trắc hoặc attestation object nguyên văn.

### Tình huống C — Phiên IdP đã hủy nhưng RP vẫn hoạt động

**Bối cảnh:** đội hỗ trợ thu hồi phương thức MFA và khóa phiên IdP sau khi người dùng báo mất điện thoại. Tuy nhiên một ứng dụng RP còn cookie riêng và tiếp tục xử lý yêu cầu nhạy cảm.

**Lỗi:** log IdP cho thấy đã thu hồi, nhưng không có tương quan với **RP session lifecycle**; vận hành kết luận sự cố đã xử lý xong quá sớm.

**Cách sửa:** nối event IdP `session.invalidated` với event RP `session.terminated` hoặc quyết định ứng dụng từ chối, theo chính sách logout/revocation; theo dõi các token và phiên không thể thu hồi ngay; kiểm tra hành vi truy cập sau thời điểm sự cố.

## 19. Kiểm thử nghiệm thu: audit đúng và không lộ bí mật

Chỉ thử trên **môi trường và tài khoản được cấp phép**. Sử dụng credential/test token giả và bảo vệ cả dữ liệu thử nghiệm, không đưa bí mật thật vào pipeline kiểm thử.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Đăng nhập thành công bằng MFA | Có event quyết định xác thực và tham chiếu phiên an toàn |
| OTP sai, OTP hết hạn, OTP đã dùng | Có event phân loại lỗi, **không có giá trị OTP** |
| TOTP QR được provision | Không log URI `otpauth://` hoặc secret TOTP |
| Đăng ký và thu hồi FIDO2 | Có factor ref, trạng thái và nguồn thao tác; không log private key/biometric |
| Recovery code được sử dụng | Ghi trạng thái tiêu thụ, không lưu mã |
| Đăng nhập qua OIDC | Không log ID/access/refresh token, authorization code hoặc cookie |
| SAML assertion bị từ chối | Có reason code và issuer/audience an toàn; không dump XML assertion |
| Debug mode được bật tạm | Vẫn không lộ credentials trong request/response/stack trace |
| Lỗi HTTP 400/500 tại endpoint MFA | Error handler không echo body/header nhạy cảm |
| Proxy/API gateway ghi access log | Không chứa recovery token trong URL hoặc header xác thực |
| Distributed trace spans | Không chứa OTP/secret/token ở attribute/event |
| Gửi SMS/push thành công, user chưa xác minh | Chỉ có event delivery; không có `authentication.completed` giả |
| Hai phiên đồng thời R1/R2 | Correlation tách biệt, không gắn nhầm phê duyệt |
| Callback trùng/lặp | Audit có idempotency, không tạo hai quyết định thành công |
| Agent/SIEM gửi sự kiện lặp | Dedupe theo event ID; không nhân đôi số liệu sự cố |
| Đồng hồ IdP/RP lệch | Lưu event_time và ingest_time; thứ tự được dựng theo request/state |
| Username chứa xuống dòng/ký tự điều khiển | Không thể chèn bản ghi audit giả |
| Người vận hành thiếu quyền truy cập | Không xem/không export log ngoài phạm vi, có ghi event truy cập |
| Tài khoản đặc quyền sửa chính sách MFA | Có audit actor, policy version, change reference và người phê duyệt |
| Kho audit bị mất kết nối | Có cảnh báo sức khỏe, buffer/kiểm soát mất event và quy trình phản ứng |
| Lưu giữ hết hạn | Có quy trình xóa/giữ đúng policy; xử lý cả bản sao/xuất dữ liệu |
| Bộ phát hiện secret quét log thử nghiệm | Không phát hiện token, private key, recovery code hoặc OTP đã cố ý cài làm dữ liệu thử |
| Sự cố hoàn tất recovery | Dựng lại được request → chứng minh → binding → session review → notification |

**Tiêu chí nghiệm thu quan trọng nhất:** có thể trả lời “tài khoản nào bị ảnh hưởng, sự kiện nào xảy ra, quyết định nào được đưa ra, phiên/yếu tố nào liên quan” **mà không cần đọc một OTP, secret hoặc bearer token nguyên văn**.

## 20. Bài tập vận dụng

### Bài 1 — Thiết kế schema cho MFA

Một hệ thống chỉ log `user=alice, MFA OK`. Hãy đề xuất event schema có thời điểm UTC, service, account ref, request ref, factor type/ref, kết quả, reason, policy version và correlation ID. Nêu rõ **field không được đưa vào**.

### Bài 2 — Phân tích vòng đời một session

IdP có event `mfa.proof.verified` và `session.created`, nhưng RP còn xử lý giao dịch sau khi IdP đã thu hồi phiên. Bạn cần thêm event và correlation nào để xác minh tác động thực tế?

### Bài 3 — Log chứa link reset

Một proxy lưu toàn bộ URL `/reset?token=...`. Vì sao chỉ mã hóa kho log chưa đủ? Thiết kế biện pháp loại token tại nguồn, kiểm tra bản sao và cách thu hồi token còn hiệu lực.

### Bài 4 — Phát hiện MFA fatigue

Trong 10 phút, một tài khoản có 25 lần `mfa.challenge.issued`, 24 lần không có proof, 1 lần `mfa.proof.verified`. Đề xuất điều kiện cảnh báo có cân nhắc mạng yếu/lỗi thiết bị; phân biệt sự kiện **delivery** và **verification**.

### Bài 5 — Điều tra yếu tố được thêm trái phép

Bạn thấy `factor.bound` sau một đăng nhập lạ nhưng không có `factor.enrollment.authorized`. Xác định các giả thuyết (ghi log thiếu, bypass bước reauth, pipeline mất event), cách xác minh và biện pháp ứng phó.

### Bài 6 — Mức truy cập log

Helpdesk đề nghị quyền xem toàn bộ log IdP để hỗ trợ người dùng. Hãy thiết kế dashboard thay thế chỉ hiện trạng thái, mã tham chiếu và hướng xử lý, đồng thời bảo vệ metadata cá nhân và audit việc tra cứu.

### Bài 7 — Tấn công log injection

Người dùng nhập một chuỗi có xuống dòng giả event `admin_login_success`. Chỉ ra vì sao nối chuỗi log không an toàn và cách xây log có cấu trúc/encode, xác minh trường do server tạo.

### Bài 8 — Xử lý log đã lộ TOTP seed

Một bản xuất SIEM chứa secret TOTP của các tài khoản còn hoạt động. Lập quy trình bảo toàn bằng chứng, hạn chế truy cập, thu hồi secret, kiểm tra phiên, xóa bản sao sau khi đủ điều kiện và thông báo thích hợp.

## 21. Câu hỏi ôn tập ngắn

1. Audit log khác debug log ở mục đích nào?
2. Vì sao event `push.delivered` không có nghĩa MFA đã thành công?
3. Log MFA tối thiểu cần trả lời những nhóm câu hỏi nào?
4. Vì sao không nên log raw session ID hoặc access token?
5. JWT trong log đã được mã hóa bí mật chỉ vì có dạng Base64URL chưa?
6. Băm OTP sáu chữ số rồi log có an toàn không?
7. `correlation_id` có quyền xác thực nếu ai đó biết nó không?
8. Tại sao nên có `event_time` và `ingest_time` riêng?
9. Một callback lặp lại có nhất thiết là hai phiên được cấp không?
10. Có nên dùng số dòng log làm ngân sách rate limit xác thực không?
11. Vì sao cần kiểm soát truy cập vào bản xuất SIEM?
12. Một nhân viên có nên tự xóa log thao tác quản trị của mình không?
13. Log injection xảy ra như thế nào?
14. Sau khi thu hồi factor, cần xem thêm log phiên/token nào?
15. Log chứa TOTP seed khác log chứa public key FIDO2 về mức nguy cơ ra sao?
16. Vì sao log vẫn có nguy cơ quyền riêng tư khi đã loại OTP?
17. Nếu `factor.bound` xuất hiện không có `factor.enrollment.authorized`, kết luận ngay bị tấn công được không?
18. Thời gian giữ log có cùng một ngưỡng bắt buộc cho mọi dịch vụ không?
19. Nếu pipeline log mất kết nối, nên nhận biết và xử lý thế nào?
20. Một vụ việc rò bearer token từ log phải được xử lý ra sao?

**Đáp án gợi ý:** (1) bằng chứng quyết định bảo mật so với chẩn đoán lỗi; (2) vận chuyển chưa phải xác minh; (3) when/where/who/what/result/reason; (4) có thể dùng để chiếm phiên/truy cập; (5) chưa; (6) không; (7) không được thiết kế như bearer secret; (8) log đến trễ/sai thứ tự; (9) không, cần event ID và trạng thái; (10) không; (11) chứa metadata nhạy cảm; (12) không; (13) dữ liệu không tin cậy giả một dòng event; (14) IdP, RP, refresh/API token; (15) seed có thể sinh OTP, public key không ký thay private key; (16) metadata tài khoản/vị trí/thói quen; (17) chưa, cần kiểm tra cả độ đầy đủ pipeline; (18) không; (19) health monitoring, buffer, alert và response; (20) hạn chế truy cập, revoke và rà soát sử dụng, xử lý bản sao.

## 22. Checklist triển khai và vận hành

- [ ] Đã định nghĩa event taxonomy cho login/MFA/session/enrollment/recovery/revocation.
- [ ] Có schema version, UTC time, account/factor/request/session ref an toàn, outcome và reason code.
- [ ] Không log OTP, TOTP/HOTP secret, QR, recovery code, mật khẩu/PIN, private key hay sinh trắc thô.
- [ ] Không log raw cookie, access/refresh/ID token, authorization code hoặc SAML assertion.
- [ ] Có allowlist field và redaction **tại nguồn**, lọc bổ sung tại ingest.
- [ ] Đã kiểm thử proxy, APM, trace, exception, crash dump và support export.
- [ ] Có correlation giữa IdP–RP–authenticator–notification mà không dùng bearer secret.
- [ ] Tách `delivered`, `verified`, `session.created` và `transaction.authorized`.
- [ ] Có giám sát replay, brute force, MFA fatigue, thêm yếu tố lạ, recovery và khóa nhầm.
- [ ] Log có phân quyền tối thiểu, mã hóa phù hợp, bảo vệ toàn vẹn và audit người đọc.
- [ ] Có health/heartbeat cho collector, cảnh báo mất event và xử lý gián đoạn pipeline.
- [ ] Có retention/xóa an toàn theo nhu cầu và quy định áp dụng; bảo vệ backup và bản xuất.
- [ ] Có playbook xử lý khi secret/token bị ghi vào log, gồm rotation/revocation và điều tra.
- [ ] Có negative tests cho log injection, rò dữ liệu và sự kiện MFA/phiên đồng thời.
- [ ] Không đánh dấu xử lý sự cố thành công chỉ vì thấy một dòng log “MFA success”.

## 23. Tổng kết

**Nhật ký kiểm toán bảo mật** là lớp bằng chứng để vận hành và ứng phó sự cố MFA, không phải nơi giữ bằng chứng xác thực dạng rõ. Hệ thống cần ghi:

- **Đúng sự kiện:** xác thực thành công/thất bại, challenge phát/kiểm chứng, giới hạn thử, thay yếu tố, khôi phục, thay chính sách và vòng đời phiên.
- **Đủ ngữ cảnh:** thời gian, chủ thể, request, phương thức, kết quả, lý do và mối liên hệ IdP–RP–giao dịch.
- **Không lộ bí mật:** bỏ hoặc che dữ liệu tại nguồn; không thu thập OTP, seed, token, cookie, recovery code, private key và dữ liệu sinh trắc thô.
- **Bảo vệ được chứng cứ:** kiểm soát truy cập, chống sửa/xóa/chèn log, theo dõi sự sẵn sàng, lưu giữ và xóa theo chính sách.
- **Dùng được khi sự cố:** phân biệt tín hiệu với kết luận, đối chiếu nguồn, hỗ trợ thu hồi credential/phiên và đánh giá ảnh hưởng thực tế.

**Một hệ thống ghi log tốt trả lời được “điều gì xảy ra và hệ thống đã quyết định gì” mà không làm lộ “người khác cần bí mật nào để đăng nhập thay người dùng”.**

## Tài liệu tham khảo

1. [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sự kiện bảo mật, nhóm trường when/where/who/what, dữ liệu loại trừ, log injection và kiểm soát nguồn log.
2. [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): ghi nhận và giám sát xác thực thành công/thất bại, account lockout.
3. [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời session, correlation và tránh ghi session ID nguyên văn.
4. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): rủi ro MFA fatigue, thay authenticator, recovery và cảnh báo.
5. [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): quản lý vòng đời yếu tố, binding/revocation, sự kiện khôi phục và thông báo.
6. [NIST SP 800-53 Rev. 5 – Audit and Accountability (AU)](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): nhóm kiểm soát liên quan nội dung, bảo vệ, xem xét và lưu giữ audit.
7. [MITRE CWE-532 – Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html): phân loại điểm yếu do đưa dữ liệu nhạy cảm vào tệp log.
