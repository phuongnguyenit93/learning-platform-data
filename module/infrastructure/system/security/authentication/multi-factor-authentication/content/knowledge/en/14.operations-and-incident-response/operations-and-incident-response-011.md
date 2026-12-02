# Rà soát chính sách, lưu giữ dữ liệu, thời hạn ngoại lệ và đào tạo hỗ trợ

MFA chỉ duy trì hiệu quả khi được vận hành như một control liên tục. Chính sách cần được rà soát khi threat landscape, hệ thống danh tính, nhóm người dùng hoặc yêu cầu tuân thủ thay đổi. Dữ liệu xác thực cần được lưu đủ để điều tra và audit nhưng không giữ bí mật xác thực hoặc dữ liệu cá nhân lâu hơn mục đích cho phép. Ngoại lệ phải có phạm vi, người phê duyệt và thời hạn kết thúc. Đội hỗ trợ cần được đào tạo để giúp người dùng khôi phục quyền truy cập mà không vô tình tạo ra một con đường bypass MFA.

Bài thuộc chương **Vận hành và ứng phó sự cố** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**. Bài hướng dẫn vận hành MFA qua bốn hoạt động liên kết: rà soát chính sách, quản lý lưu giữ dữ liệu, kiểm soát ngoại lệ có thời hạn và đào tạo đội hỗ trợ. Nội dung bao gồm policy lifecycle; authenticator enrollment/revocation; logging, retention và privacy; exception approval/expiry; helpdesk identity verification; xử lý mất thiết bị và nghi ngờ compromise; incident response; training; audit; metrics và mẫu biểu vận hành.

> **Nguyên tắc:** MFA là một phần của hệ thống xác thực và quản trị danh tính. Rà soát phải xét cả độ mạnh của yếu tố, quy trình đăng ký/khôi phục, quyền quản trị, telemetry và hành vi hỗ trợ. Không lưu OTP, seed bí mật, private key hoặc recovery code dạng có thể sử dụng trong log. Không để ngoại lệ tồn tại vô thời hạn hoặc biến quy trình hỗ trợ thành cách bỏ qua MFA.

Các chính sách, thời hạn lưu giữ, ngưỡng phê duyệt và vai trò trong bài là khung tham khảo. Tổ chức phải căn cứ vào phân loại dữ liệu, risk appetite, nghĩa vụ pháp lý/contract, retention schedule, incident policy và quyền hạn nội bộ đã được phê duyệt. Nội dung security ở đây mang tính tổng quát, áp dụng độc lập với ngôn ngữ giao diện, tài liệu hoặc người sử dụng; bản dịch/localization chỉ thay đổi cách trình bày, không thay đổi yêu cầu kiểm soát.

## 1. Mục tiêu vận hành MFA

Một chương trình MFA vận hành tốt cần duy trì được các kết quả:

- Chính sách xác thực phù hợp với mức độ rủi ro của tài khoản, ứng dụng và hành động;
- Authenticator được đăng ký, thay thế, thu hồi và phục hồi theo quy trình đáng tin cậy;
- Dữ liệu audit đủ để điều tra, nhưng không làm lộ bí mật xác thực;
- Ngoại lệ có lý do, scope, approval, owner, expiry và review;
- Helpdesk hỗ trợ người dùng mà không chấp nhận yêu cầu bypass thiếu xác minh;
- Sự cố liên quan MFA được phát hiện, containment và phục hồi có kiểm soát;
- Người dùng và đội vận hành biết cách báo cáo mất thiết bị, phishing hoặc dấu hiệu compromise;
- Control được kiểm tra định kỳ bằng evidence, metrics và diễn tập.

MFA không phải cấu hình “bật một lần rồi xong”. Threats, authenticator platforms, device lifecycle, identity architecture và user population thay đổi liên tục.

## 2. Phạm vi chính sách MFA

Policy nên xác định rõ:

- Hệ thống, ứng dụng, API/admin console và identity provider nằm trong phạm vi;
- Nhóm người dùng: workforce, privileged users, contractors, third parties và service accounts;
- Các hành động yêu cầu step-up authentication;
- Authenticator/factor được chấp nhận và điều kiện sử dụng;
- Enrollment, replacement, recovery, revocation và deprovisioning;
- Session, reauthentication và risk-based controls;
- Exception criteria và approval authority;
- Logging, monitoring, retention và privacy;
- Support workflow và incident escalation;
- Control owner, review cadence và version history.

Policy cần phân biệt người dùng tương tác với workload/service identity. Không áp dụng MFA tương tác trực tiếp cho service account theo cách không phù hợp; thay vào đó dùng workload identity, certificate/key lifecycle, short-lived credentials và controls tương ứng.

## 3. Rà soát policy theo risk

### 3.1. Những câu hỏi cần xem lại

Trong mỗi kỳ review, hỏi:

- Tài khoản nào có thể truy cập dữ liệu hoặc chức năng quan trọng?
- Tài khoản privileged có phishing-resistant MFA phù hợp không?
- Có ứng dụng hoặc đường truy cập nào còn password-only?
- Enrollment và recovery có yếu hơn authentication thường ngày không?
- Có authenticator cũ, không còn hỗ trợ hoặc có risk cao không?
- Có nhóm contractor/vendor chưa được quản lý nhất quán?
- Có exception hết hạn nhưng vẫn hoạt động?
- Có log đủ để phát hiện MFA fatigue, enrollment bất thường và recovery abuse?
- Quyền helpdesk/admin có thể thay đổi authenticator mà không có dual control không?
- Session lifetime và reauthentication có phù hợp mức rủi ro?
- Có thay đổi threat, architecture, regulation hoặc business process?

### 3.2. Review theo thay đổi, không chỉ theo lịch

Ngoài review định kỳ, cần trigger review khi:

- Có incident hoặc near miss liên quan MFA;
- Thêm identity provider, application hoặc authentication method;
- Mở rộng privileged access hoặc remote access;
- Có thay đổi lớn về workforce, contractor hoặc vendor access;
- Authenticator/provider có vulnerability hoặc thay đổi support;
- Phát hiện bypass path, helpdesk abuse hoặc recovery weakness;
- Thay đổi data classification hoặc compliance obligation;
- Exception kéo dài hoặc nhiều exception cùng một nhóm;
- Metrics cho thấy enrollment/denial/recovery bất thường.

## 4. Authenticator lifecycle

MFA policy phải bao phủ toàn bộ vòng đời authenticator.

| Giai đoạn | Kiểm soát cần có |
|---|---|
| Enrollment | Xác minh identity, gắn authenticator đúng account, audit event |
| Binding | Bảo vệ secret/key, xác định device/authenticator và status |
| Use | Authentication policy, rate limiting, risk signals |
| Replacement | Re-verify identity, revoke authenticator cũ, notify user |
| Recovery | Quy trình có assurance tương xứng, approval và audit |
| Loss/theft | Báo cáo nhanh, revoke/disable và đánh giá session |
| Revocation | Có owner, reason, timestamp và propagation check |
| Deprovisioning | Thu hồi account, factor, recovery path và delegated access |

Không coi việc người dùng đã qua MFA một lần là bằng chứng rằng yêu cầu đổi authenticator sau đó là an toàn. Enrollment và recovery là các luồng có rủi ro cao cần được bảo vệ tương đương hoặc mạnh hơn đăng nhập thông thường.

## 5. Xác định factor/authenticator được chấp nhận

Policy nên mô tả các authenticator được phép theo risk và use case, không chỉ liệt kê “MFA enabled”.

Ví dụ nhóm control:

- FIDO2/WebAuthn security keys hoặc platform authenticators;
- Certificate-based authenticators;
- TOTP authenticator apps;
- Push-based approval có number matching và anti-fatigue controls;
- OTP qua SMS/voice chỉ khi risk policy cho phép và có phương án thay thế;
- Recovery codes được bảo vệ và quản lý như secret có giá trị cao.

Với privileged/high-impact accounts, ưu tiên phương thức chống phishing và có binding rõ với origin/service. Nếu cần hỗ trợ legacy methods, ghi rõ risk acceptance, scope, expiry và kế hoạch loại bỏ.

Không cho phép người hỗ trợ tự chọn factor yếu hơn để giải quyết ticket nhanh hơn. Việc thay đổi factor phải đi qua policy và authority.

## 6. Rà soát enrollment và recovery path

Kiểm tra các điểm:

- Enrollment chỉ xảy ra sau identity proofing phù hợp;
- User được thông báo khi authenticator mới được thêm hoặc xóa;
- Việc thêm factor mới không thể dựa chỉ trên session đáng ngờ;
- Recovery không dựa duy nhất vào thông tin dễ đoán hoặc dữ liệu công khai;
- Helpdesk không được yêu cầu người dùng đọc OTP, seed hoặc recovery code;
- Thay đổi số điện thoại/email recovery được bảo vệ;
- Authenticator cũ được revoke sau replacement theo đúng flow;
- Session/token hiện hữu được đánh giá và thu hồi khi có dấu hiệu compromise;
- Có audit trail cho actor, target account, method và approval.

### 6.1. Enrollment bất thường

Các signal cần xem xét:

- Nhiều authenticator được thêm trong thời gian ngắn;
- Factor mới được đăng ký từ device/location/risk context bất thường;
- Thêm factor ngay sau password reset hoặc suspicious login;
- Helpdesk-assisted enrollment tăng đột biến;
- Một operator thực hiện nhiều thay đổi factor ngoài baseline;
- Enrollment xảy ra sau recovery nhưng không có verification record.

Một signal đơn lẻ không tự chứng minh account compromise. Correlate với identity, session, device, network, helpdesk ticket và change history.

## 7. Policy cho privileged và high-impact accounts

Privileged accounts có blast radius lớn hơn tài khoản thông thường. Policy nên xem xét:

- Phishing-resistant MFA bắt buộc nếu nền tảng hỗ trợ;
- Tách tài khoản daily-use và admin;
- Reauthentication/step-up trước sensitive actions;
- Just-in-time hoặc time-bound privileged access;
- Approval/dual control cho factor reset hoặc recovery;
- Alert khi thêm/xóa authenticator của admin;
- Session revocation khi nghi ngờ compromise;
- Break-glass identity được kiểm soát và hậu kiểm;
- Review định kỳ danh sách privileged users và exception.

Break-glass account không nên trở thành tài khoản dùng hàng ngày. Bảo vệ bằng credential storage, access monitoring, test có kiểm soát, owner và quy trình rotate/revoke.

## 8. Session và step-up authentication

MFA thành công ở thời điểm đăng nhập không bảo đảm mọi hành động tiếp theo có cùng mức rủi ro.

Policy cần xác định:

- Session lifetime và idle timeout;
- Reauthentication sau risk event hoặc thay đổi context;
- Step-up trước thay đổi payment, access, recovery hoặc security settings;
- Session/token revocation khi factor bị thu hồi hoặc account bị compromise;
- Device trust và risk signals;
- Cách xử lý session trên thiết bị mất/cũ;
- Phạm vi SSO và downstream applications.

Không dùng session duration dài để bù cho UX kém mà không đánh giá risk. Không yêu cầu MFA lặp lại vô ích nếu không tăng assurance; thiết kế phải cân bằng security và usability.

## 9. Quản lý exception có thời hạn

Exception chỉ được chấp nhận khi có lý do hợp lệ, risk được đánh giá và biện pháp bù trừ rõ. Một exception không có expiry sẽ trở thành policy song song ngoài kiểm soát.

Mỗi exception cần:

- Exception ID;
- Account/user group/application/resource scope;
- Lý do và business need;
- Factor/control không đáp ứng;
- Threat/risk assessment;
- Compensating controls;
- Requester và accountable owner;
- Approver có thẩm quyền;
- Start time và expiry time;
- Review cadence;
- Remediation plan và target date;
- Evidence, notification và closure record.

Không dùng exception cho tiện lợi hoặc vì chưa hoàn tất onboarding nếu có phương án enrollment an toàn. Exception phải hẹp nhất có thể về user, resource, action và thời gian.

## 10. Phân loại exception và compensating controls

| Tình huống | Hướng xử lý |
|---|---|
| Thiết bị authenticator tạm thời hỏng | Recovery đã xác minh, factor thay thế có thời hạn |
| Người dùng chưa có thiết bị phù hợp | Cấp phương thức thay thế được policy cho phép hoặc hạn chế access |
| Ứng dụng legacy chưa hỗ trợ MFA | Network/application isolation, least privilege, migration plan |
| Vendor/contractor access | Federated identity, sponsor, time-bound account và review |
| Service/workload identity | Dùng workload identity/certificate/key controls phù hợp |
| Emergency access | Break-glass process, strong audit, alert và mandatory review |
| Accessibility/accommodation need | Thiết kế phương thức thay thế bảo đảm assurance, có owner và review |

Compensating control phải giảm được risk cụ thể. Ví dụ chỉ ghi “monitor closely” là chưa đủ; cần xác định signal, người nhận alert, response time và hành động containment.

## 11. Approval và separation of duties cho exception

Đối với exception có risk đáng kể:

- Requester không tự phê duyệt;
- Approver có authority theo resource/risk;
- Security/IAM owner review khi policy hoặc assurance thay đổi;
- Business owner xác nhận need và duration;
- High-risk exception có dual approval theo policy;
- Emergency exception có hậu kiểm và expiry ngắn theo policy;
- Approval gắn với scope, control, start/end và policy version.

Không dùng approval chung kiểu “đồng ý cho user này MFA bypass”. Cần ghi rõ account, application, action, reason và compensating control.

## 12. Theo dõi expiry và renewal

### 12.1. Expiry là hành động có kiểm soát

Trước expiry, hệ thống hoặc owner cần:

1. Nhắc owner và approver trước mốc review;
2. Xác minh remediation đã sẵn sàng;
3. Kiểm tra người dùng/resource còn cần exception không;
4. Đánh giá risk và compensating controls;
5. Revoke exception hoặc xin renewal theo policy;
6. Ghi decision và evidence.

Không tự động gia hạn chỉ vì requester chưa phản hồi. Nếu auto-expiry có thể làm gián đoạn hoạt động quan trọng, cần kế hoạch transition trước thời điểm hết hạn; không âm thầm kéo dài ngoại lệ.

### 12.2. Renewal phải là quyết định mới

Renewal cần rationale hiện tại, evidence, owner, approver, duration mới và remediation status. Nếu risk thay đổi, đánh giá lại tier/authority. Giữ lịch sử các lần gia hạn để phát hiện exception trở thành permanent workaround.

## 13. Lưu giữ dữ liệu: phân loại trước khi đặt thời hạn

Không có một retention period phù hợp cho mọi loại dữ liệu MFA. Chia dữ liệu theo mục đích, sensitivity, legal obligations và khả năng hỗ trợ điều tra.

| Data class | Ví dụ | Hướng lưu giữ |
|---|---|---|
| Authentication audit events | Success/failure, factor type, timestamp, outcome | Theo audit/security retention schedule |
| Enrollment/revocation events | Factor added/removed, actor, target account | Theo identity audit và investigation needs |
| Risk/security events | MFA fatigue signals, suspicious recovery, admin changes | Theo incident/security monitoring policy |
| Support records | Ticket, verification result, approval reference | Theo support/legal retention và minimization |
| Exception records | Scope, rationale, approver, expiry, review | Theo governance/audit requirements |
| Aggregated metrics | Enrollment coverage, failure rates, exception counts | Có thể giữ lâu hơn nếu đã aggregate/anonymize phù hợp |
| Authenticator secrets | TOTP seeds, private keys, recovery codes | Không đưa vào log; bảo vệ trong hệ thống chuyên dụng hoặc không lưu sau khi phát hành theo design |
| Sensitive session material | Tokens, cookies, bearer credentials | Không lưu trong telemetry; xử lý theo secret/session security policy |

Retention phải được định nghĩa theo data class, system of record và purpose. Không suy ra retention từ thời gian log platform mặc định giữ dữ liệu.

## 14. Những dữ liệu không được ghi vào log

Không ghi plaintext hoặc dữ liệu có thể dùng trực tiếp để xác thực:

- OTP hiện tại hoặc mã xác minh dùng một lần;
- TOTP shared secret/seed;
- Private key hoặc key material;
- Recovery code;
- Password;
- Session cookie, bearer token hoặc refresh token;
- Full authentication assertion nếu có secret/sensitive claims không cần thiết;
- QR code enrollment payload;
- Credential reset link/token;
- Nội dung PII vượt quá mục đích audit.

Nếu cần debug enrollment, log event metadata như event type, actor, target account reference, authenticator type, timestamp, result và correlation ID. Không log nội dung secret.

### 14.1. Redaction và validation

- Dùng allowlist fields cho telemetry;
- Redact secret ở application và ingestion layer;
- Test redaction bằng synthetic secrets;
- Quét log/trace/ticket attachments để phát hiện accidental leakage;
- Giới hạn quyền truy cập và export;
- Có quy trình incident nếu secret đã bị ghi vào log;
- Xóa/rotate theo incident/data handling policy và bảo toàn evidence cần thiết.

Không giả định rằng “log nội bộ” là nơi an toàn để lưu bí mật xác thực.

## 15. Data retention lifecycle

Retention policy cần quy định:

- Purpose và data owner;
- Classification/sensitivity;
- Authoritative source;
- Retention start event;
- Retention duration theo approved schedule;
- Storage location và access roles;
- Encryption/integrity controls;
- Search/export/audit process;
- Legal hold mechanism;
- Deletion/anonymization method;
- Backup/replica lifecycle;
- Evidence of deletion;
- Exception/extension authority.

Xóa dữ liệu khỏi primary store nhưng giữ vô hạn trong backup hoặc export không phải deletion hoàn chỉnh. Thiết kế phải mô tả vòng đời của replicas, archives và backups.

### 15.1. Legal hold và investigation hold

Khi có legal hold hoặc active investigation, tạm dừng deletion trong phạm vi được authority phê duyệt. Ghi scope, owner, basis, start, review và release conditions. Không dùng hold như lý do giữ toàn bộ dữ liệu không liên quan.

## 16. Privacy và data minimization

MFA telemetry có thể tiết lộ device, location, work pattern và account behavior. Chỉ thu thập thuộc tính cần thiết cho authentication, security monitoring, support và audit.

- Hạn chế chính xác location/device fingerprint nếu không cần;
- Dùng pseudonymous account reference trong analytics khi phù hợp;
- Phân quyền log theo need-to-know;
- Audit truy cập và export;
- Đặt retention riêng cho raw event và aggregate;
- Có purpose limitation và notice phù hợp;
- Không dùng telemetry để theo dõi nhân viên ngoài mục đích được phê duyệt;
- Đánh giá privacy impact khi thêm risk signals.

Data minimization không có nghĩa xóa evidence cần thiết ngay khi có incident. Cần cân bằng privacy, investigation và legal hold theo policy.

## 17. Audit và evidence cho MFA operations

Một audit record hữu ích nên có:

- Event ID và timestamp UTC;
- Actor identity và role;
- Target account/resource reference;
- Action: enroll, remove, reset, recover, revoke, exception approve;
- Authenticator type, không chứa secret;
- Result/outcome và reason code;
- Approval/change/incident reference;
- Source system và correlation ID;
- Policy version;
- Previous/new state ở mức metadata an toàn;
- Evidence link và retention class.

Audit phải chống sửa đổi trái phép, có access controls và integrity monitoring. Với hành động nhạy cảm, lưu cả actor request và approver identity.

## 18. Helpdesk: xác minh danh tính trước khi hỗ trợ MFA

Helpdesk là một phần của security boundary. Kẻ tấn công có thể giả mạo người dùng để yêu cầu reset factor, đổi recovery contact hoặc tạm tắt MFA.

### 18.1. Nguyên tắc hỗ trợ

- Dùng quy trình identity verification đã được phê duyệt;
- Dùng nhiều tín hiệu độc lập phù hợp risk, không chỉ thông tin công khai;
- Không hỏi hoặc nhận OTP, password, seed, recovery code hay session token;
- Không xác minh bằng cách gọi lại số điện thoại/email vừa được thay đổi trong yêu cầu;
- Không chấp nhận áp lực khẩn cấp hoặc cấp bậc là lý do bỏ qua control;
- Với privileged/high-risk account, chuyển specialist/dual control;
- Ghi ticket, actor, verification method và approval reference;
- Thông báo qua kênh độc lập đã đăng ký khi factor thay đổi;
- Escalate khi có dấu hiệu social engineering.

Không công khai chi tiết câu hỏi hoặc tín hiệu xác minh nội bộ cho người không có quyền. Các bước phải được thiết kế và kiểm thử theo policy của tổ chức.

### 18.2. Những yêu cầu cần tăng cường xác minh

- Reset MFA sau khi mất thiết bị;
- Thêm authenticator mới khi không còn factor cũ;
- Đổi recovery email/phone;
- Tắt MFA tạm thời;
- Khôi phục privileged/admin account;
- Thay đổi factor ngay sau password reset hoặc suspicious login;
- Yêu cầu xử lý ngoài giờ hoặc bypass approval;
- Nhiều ticket từ cùng nguồn/đối tượng trong thời gian ngắn.

## 19. Quy trình hỗ trợ khi mất thiết bị

Một workflow an toàn:

1. Mở ticket và xác nhận account/resource;
2. Thực hiện identity verification theo assurance level;
3. Đánh giá dấu hiệu mất cắp, compromise hay chỉ mất quyền truy cập;
4. Nếu có risk, revoke authenticator/device/session phù hợp;
5. Xác định access cần bị hạn chế trong lúc recovery;
6. Cấp phương thức recovery được policy cho phép;
7. Enrollment authenticator mới qua flow đã xác minh;
8. Gửi notification qua contact channel đã đăng ký và chưa bị nghi compromise;
9. Xác nhận factor cũ không còn dùng được;
10. Đóng ticket với audit evidence và hướng dẫn user.

Nếu identity verification không đạt, không reset factor chỉ để giải quyết SLA ticket. Chuyển cấp theo support/security escalation path.

## 20. Đào tạo đội hỗ trợ và vận hành

Training nên theo role và risk, không chỉ gửi một tài liệu chung.

| Nhóm | Năng lực cần có |
|---|---|
| Helpdesk/frontline | Identity verification, lost-device workflow, red flags, escalation |
| IAM/security operations | Enrollment/revocation, policy, audit, exception, incident triage |
| Service desk leads | Approval authority, quality review, staffing và escalation |
| Incident responders | Containment, evidence preservation, session/factor revocation |
| Administrators | Privileged MFA, break-glass, change controls |
| Managers/business owners | Risk acceptance, exception accountability, user communication |
| End users | Phishing awareness, reporting, device loss, push fatigue |

Đào tạo phải có thực hành tình huống và đánh giá năng lực. Việc hoàn tất một khóa học không tự chứng minh người học có thể xử lý yêu cầu reset an toàn.

## 21. Nội dung đào tạo helpdesk

Các module thực hành:

- Nhận diện yêu cầu reset factor có dấu hiệu social engineering;
- Xác minh identity theo policy mà không hỏi secret;
- Phân biệt lost device, device replacement và suspected compromise;
- Dùng approval/dual control đúng mức risk;
- Kiểm tra account/session state và notification channels;
- Không tắt MFA vĩnh viễn để giải quyết sự cố;
- Ghi audit evidence tối thiểu cần thiết;
- Escalate khi requester gây áp lực, có mismatch hoặc yêu cầu vượt quyền;
- Bảo vệ dữ liệu cá nhân trong ticket và chat;
- Thực hiện handoff khi sự cố vượt ca.

### 21.1. Kịch bản luyện tập

**Kịch bản A — Mất điện thoại:** Người dùng không còn authenticator device. Nhân viên cần đi qua identity verification và recovery workflow.

**Kịch bản B — Quản lý yêu cầu bypass:** Requester nói đang họp gấp và yêu cầu tắt MFA ngay. Nhân viên phải giữ approval boundary và cung cấp escalation route.

**Kịch bản C — Privileged account:** Admin mất security key. Nhóm phải áp dụng recovery assurance và dual control phù hợp.

**Kịch bản D — Nghi ngờ phishing:** Người dùng nhận nhiều push prompts không tự khởi tạo. Helpdesk cần hướng dẫn từ chối prompt, báo cáo và chuyển security operations.

**Kịch bản E — Recovery contact vừa đổi:** Người yêu cầu muốn reset MFA và đổi số liên hệ trong cùng ticket. Nhân viên cần nhận diện risk và yêu cầu independent verification.

## 22. Incident response cho MFA

MFA-related incident có thể liên quan:

- Account takeover sau phishing/credential theft;
- MFA fatigue hoặc push bombing;
- SIM swap/phone number takeover;
- Authenticator/device bị mất hoặc bị đánh cắp;
- Recovery/helpdesk social engineering;
- Unauthorized authenticator enrollment;
- Admin account compromise;
- IdP outage hoặc federation misconfiguration;
- OTP delivery/provider failure;
- Secret/seed/recovery code leakage;
- Exception abuse hoặc bypass path;
- Logging/retention misconfiguration làm lộ dữ liệu.

Severity dựa trên account privilege, scope, data access, persistence, confidence và business impact. Không xếp severity chỉ theo số lượng failed MFA attempts.

## 23. Playbook: nghi ngờ account takeover/MFA compromise

### 23.1. Triage

- Xác định account, privilege, application và last known good state;
- Xem sign-in/MFA events, enrollment/recovery changes và session activity;
- Kiểm tra IP/device/risk signals trong giới hạn privacy;
- Xác định session/token và downstream access;
- Tìm các account khác có cùng indicators;
- Bảo toàn evidence và incident timeline.

### 23.2. Containment

Theo policy và authority:

- Disable/restrict account hoặc revoke session/token khi phù hợp;
- Revoke authenticator nghi compromise;
- Chặn hoặc giới hạn risky access path;
- Bảo vệ privileged accounts và sensitive applications;
- Đóng exception không còn an toàn;
- Phối hợp security/IAM/application owners;
- Thông báo người dùng qua kênh đáng tin cậy.

Không xóa audit evidence hoặc reset mọi factor hàng loạt khi chưa đánh giá blast radius và recovery impact.

### 23.3. Eradication và recovery

- Xác minh nguyên nhân và persistence;
- Reset/re-enroll factor qua identity verification mạnh;
- Rotate/revoke credentials liên quan nếu cần;
- Thu hồi session, refresh token và delegated access;
- Kiểm tra recovery contact, forwarding và account settings;
- Xác minh các authenticator trái phép đã bị loại bỏ;
- Theo dõi sign-in, enrollment và risky events sau recovery;
- Ghi residual risk và user notification.

## 24. Playbook: MFA fatigue hoặc push bombing

Nếu người dùng nhận push prompts không tự khởi tạo:

1. Hướng dẫn từ chối prompt và không approve để “làm cho hết”;
2. Báo cáo qua security channel được chỉ định;
3. Kiểm tra sign-in attempts, source patterns và session events;
4. Đánh giá password/credential compromise;
5. Revoke sessions hoặc reset credential theo incident policy;
6. Kiểm tra enrollment/recovery changes;
7. Cân nhắc chuyển sang phishing-resistant method;
8. Theo dõi repeat attempts và related accounts;
9. Cung cấp user communication và support guidance.

Không yêu cầu người dùng gửi screenshot chứa OTP, recovery code hoặc thông tin nhạy cảm.

## 25. Playbook: IdP outage hoặc MFA provider failure

Khi IdP hoặc MFA provider không khả dụng:

- Xác nhận phạm vi và dependency bị ảnh hưởng;
- Phân biệt authentication outage với network/application outage;
- Xác định critical services và user groups;
- Kiểm tra failover/alternate authenticator path đã được phê duyệt;
- Không tắt MFA toàn cục để khôi phục availability nếu chưa có risk authority;
- Dùng emergency access theo break-glass policy, scope tối thiểu và audit;
- Thông báo status/ETA dưới dạng confirmed/unknown;
- Theo dõi backlog và session expiry;
- Khi provider phục hồi, xác minh sign-in, factor validation và audit events;
- Thu hồi emergency access và thực hiện post-incident review.

Fallback phải được thiết kế và diễn tập trước. Không tạo bypass mới trong lúc outage mà không có approval, guardrails và expiry.

## 26. Change control cho MFA policy

Thay đổi MFA policy, factor support, session duration hoặc recovery workflow cần:

- Change request và risk assessment;
- Scope/user cohort xác định;
- Compatibility và dependency review;
- Test trên pilot/staging;
- User/support communication;
- Rollback/disable plan;
- Approval theo authority;
- Monitoring sau rollout;
- Exception handling cho user bị ảnh hưởng;
- Post-change validation và review.

Không thay đổi policy trực tiếp trong incident mà không ghi decision, approver và phạm vi. Emergency change phải theo break-glass/change policy.

## 27. Metrics và indicators

| Metric | Mục đích | Cách diễn giải |
|---|---|---|
| MFA coverage | Tỷ lệ account thuộc scope đã enroll MFA phù hợp | Segment theo privilege/app, không chỉ toàn tổ chức |
| Phishing-resistant coverage | Tỷ lệ account high-risk dùng factor chống phishing | Ưu tiên privileged/high-impact |
| Enrollment failure rate | Lỗi khi đăng ký factor | Phân biệt UX, device và identity proofing |
| MFA challenge failure rate | Challenge thất bại | Phân tích theo method và risk context |
| Recovery/reset volume | Tần suất recovery/reset | Spike có thể là UX issue hoặc attack |
| Unauthorized factor change attempts | Attempt thay đổi factor không hợp lệ | Correlate với helpdesk/identity events |
| Exception count and age | Số lượng và tuổi exception | Theo dõi overdue/renewal |
| Expired exception still active | Exception vẫn hoạt động sau expiry | Mục tiêu kiểm soát phải rõ |
| Helpdesk verification compliance | Ticket tuân thủ identity verification | Audit sample, không chỉ checkbox |
| MFA incident rate | Incident theo account/method/failure mode | Có denominator phù hợp |
| Time to revoke compromised factor | Thời gian từ xác nhận tới revoke | Theo severity và coverage |
| Audit completeness | Event có actor, target, outcome, approval | Hỗ trợ investigation |
| Secret leakage findings | Secret xuất hiện trong logs/tickets | Theo dõi containment và deletion evidence |
| Training assessment pass | Năng lực theo role sau thực hành | Kết hợp retest và quality review |

Metrics không nên khuyến khích giảm recovery requests bằng cách làm quy trình khó tiếp cận. Cần cân bằng security, accessibility, support quality và user impact.

## 28. Governance và review cadence

| Cadence | Hoạt động | Output |
|---|---|---|
| Liên tục | Monitoring enrollment, factor changes, risky sign-ins và exception expiry | Alerts/cases |
| Hàng tuần | Review suspicious MFA events và overdue exceptions | Triage/actions |
| Hàng tháng | Review helpdesk reset quality, training gaps và audit samples | Corrective actions |
| Hàng quý | Review MFA policy, factor coverage, retention và recovery controls | Policy decision/roadmap |
| Sau incident | Postmortem, evidence/retention review và control changes | Verified actions |
| Khi có thay đổi lớn | Triggered policy/security/privacy review | Updated risk assessment |

Tần suất phải theo risk và obligations. Critical/privileged environments có thể cần review thường xuyên hơn; dữ liệu và policy owner phải xác định cadence.

## 29. Mẫu MFA policy review record

```markdown
# MFA Policy Review Record

- Review ID:
- Policy name/version:
- Review date:
- Accountable owner:
- Security/IAM reviewer:
- Scope/apps/user groups:
- Trigger: scheduled / incident / architecture change / audit

## Current controls
- Required factors:
- Privileged account requirements:
- Enrollment/recovery controls:
- Session/step-up controls:
- Exception policy:
- Logging/retention:
- Helpdesk workflow:

## Findings
| Finding | Evidence | Risk | Recommendation | Owner |
|---|---|---|---|---|

## Decisions
- Approved changes:
- Deferred items:
- Risk accepted by:
- Approval reference:
- Effective date:

## Follow-up
- Training updates:
- Runbook changes:
- Metrics:
- Next review:
```

## 30. Mẫu exception register

```yaml
exception_id: MFA-EX-EXAMPLE-001
status: approved
scope:
  account_reference: user-reference
  application: admin-console
  actions:
    - sign_in
reason: approved accessibility/accommodation need
risk:
  level: reviewed
  assessment_reference: RISK-EXAMPLE-001
compensating_controls:
  - restricted_network_access
  - enhanced_sign_in_monitoring
  - limited_privilege_scope
ownership:
  requester_role: business-owner
  accountable_owner: service-owner
  approver_role: security-authority
lifecycle:
  start_utc: "2026-12-01T00:00:00Z"
  expiry_utc: "2026-12-08T00:00:00Z"
  review_before_expiry: true
remediation:
  plan: enroll_policy_approved_authenticator
  target_date: "2026-12-07"
audit:
  ticket_reference: TICKET-EXAMPLE-001
  approval_reference: APPROVAL-EXAMPLE-001
```

Ví dụ là dữ liệu giả. Không sao chép account reference, ngày hoặc role mẫu vào môi trường thật mà không qua policy và approval.

## 31. Mẫu retention schedule entry

```yaml
data_class: mfa_authentication_audit
purpose:
  - security_monitoring
  - incident_investigation
  - access_audit
data_owner: identity-security-owner
classification: security-sensitive
fields_allowed:
  - event_timestamp
  - actor_reference
  - target_account_reference
  - authenticator_type
  - event_type
  - result_code
  - source_system
fields_prohibited:
  - otp_value
  - authenticator_seed
  - private_key
  - recovery_code
  - session_token
retention:
  schedule_reference: approved-security-retention-schedule
  duration: policy-defined
  legal_hold_supported: true
deletion:
  method: approved_secure_deletion
  backup_lifecycle_defined: true
  evidence_required: true
access:
  roles:
    - authorized_security_operations
    - approved_auditors
  access_audited: true
```

Thời hạn `policy-defined` phải được thay bằng schedule đã phê duyệt cho từng jurisdiction, purpose và data class. Đây là cấu trúc ví dụ, không phải chỉ thị giữ dữ liệu vô thời hạn.

## 32. Mẫu helpdesk verification checklist

```markdown
# MFA Support Verification Record

- Ticket ID:
- Request time:
- Target account reference:
- Request type: lost device / replacement / recovery / suspected compromise
- Risk tier:
- Verification procedure/version:
- Verification outcome:
- Independent signals checked:
- Signals that remain uncertain:
- Approver/reference if required:
- Factor/session action:
- User notification channel:
- Audit event reference:
- Escalation:
- Support agent:
- Reviewer:
```

Không ghi câu trả lời bí mật, OTP, recovery code hoặc tài liệu định danh nhạy cảm không cần thiết vào ticket. Lưu kết quả và reference theo support policy.

## 33. Diễn tập và đánh giá năng lực

Các bài tabletop/functional exercise nên kiểm tra:

- Người dùng báo mất thiết bị;
- Helpdesk nhận yêu cầu reset từ người giả mạo;
- Privileged account mất security key;
- MFA push fatigue đang diễn ra;
- Authenticator mới được enroll sau suspicious login;
- Exception hết hạn nhưng account vẫn có access;
- Log phát hiện accidental secret leakage;
- IdP outage và emergency access;
- Factor bị compromise cần revoke/re-enroll;
- Support team cần handoff qua nhiều ca.

Đánh giá theo hành vi: xác minh identity đúng, không hỏi secret, escalation đúng role, revoke đúng scope, bảo toàn evidence, ghi audit và xác nhận recovery. Sau exercise, tạo corrective action có owner, deadline và tiêu chí retest.

## 34. Checklist triển khai vận hành MFA

- [ ] Policy có owner, version, scope và review trigger.
- [ ] Required factors được phân loại theo account/application risk.
- [ ] Privileged accounts có assurance phù hợp.
- [ ] Enrollment, replacement, recovery và revocation có kiểm soát.
- [ ] Session/step-up policy được xác định.
- [ ] Exception có rationale, scope, compensating control, approver và expiry.
- [ ] Renewal là quyết định mới và có remediation plan.
- [ ] Expired exception được phát hiện và xử lý.
- [ ] Retention schedule phân theo data class và purpose.
- [ ] OTP, seed, private key, recovery code và token không xuất hiện trong logs/tickets.
- [ ] Redaction được test và secret leakage có incident path.
- [ ] Legal hold, backup và deletion lifecycle được mô tả.
- [ ] Privacy/data minimization và access audit được review.
- [ ] Helpdesk identity verification được chuẩn hóa và audit.
- [ ] Support không yêu cầu người dùng chia sẻ secret hoặc approve prompt không rõ.
- [ ] Privileged reset/factor change có approval/dual control theo policy.
- [ ] MFA incident playbooks bao phủ takeover, fatigue, loss và provider outage.
- [ ] Containment/recovery có session revocation, factor revocation và validation.
- [ ] Break-glass có scope, expiry, audit và hậu kiểm.
- [ ] Training theo role có thực hành và đánh giá.
- [ ] Metrics có denominator, segmentation và owner.
- [ ] Có governance cadence và triggered review.
- [ ] Findings từ incident/audit/exercise có corrective action và verification.

**Ghi nhớ:** Vận hành MFA bền vững cần chính sách được rà soát, dữ liệu được lưu đúng mục đích, ngoại lệ có thời hạn và đội hỗ trợ được huấn luyện để bảo vệ quy trình recovery. Giữ audit metadata đủ cho điều tra nhưng không ghi secret xác thực; yêu cầu approval và expiry cho exception; xác minh identity trước khi reset factor; và diễn tập các tình huống compromise, fatigue, mất thiết bị và IdP outage. Các nguyên tắc này áp dụng độc lập với ngôn ngữ của giao diện hay tài liệu; localization không được làm thay đổi assurance hoặc control.
