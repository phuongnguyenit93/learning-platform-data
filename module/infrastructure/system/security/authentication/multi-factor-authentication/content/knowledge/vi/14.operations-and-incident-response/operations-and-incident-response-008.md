# Quản lý bí mật, khóa và quyền truy cập của dịch vụ MFA

Dịch vụ xác thực đa yếu tố (Multi-Factor Authentication — MFA) có thể bảo vệ tài khoản bằng cách yêu cầu nhiều yếu tố độc lập, nhưng chính dịch vụ MFA cũng cần được bảo vệ bằng một hệ thống quản lý bí mật, khóa và quyền truy cập có kỷ luật. Nếu khóa mã hóa TOTP seed bị lộ, API credential của nhà cung cấp SMS bị chiếm dụng, quyền quản trị bị cấp quá rộng hoặc khóa ký challenge bị thay thế trái phép, kẻ tấn công có thể làm suy yếu hoặc phá vỡ cơ chế xác thực mà tổ chức đang dựa vào.

Quản lý bí mật của MFA không chỉ là cất password vào một secret vault. Dịch vụ có nhiều loại tài sản với vòng đời và ranh giới tin cậy khác nhau: khóa mã hóa dữ liệu, khóa ký, credential tích hợp, TOTP shared secret của từng người dùng, recovery code, cấu hình WebAuthn, khóa TLS, khóa backup và quyền truy cập vận hành. Mỗi loại cần được phân loại, giới hạn người và workload có thể truy cập, giám sát việc sử dụng, xoay vòng hoặc thu hồi đúng cách, đồng thời có kế hoạch khôi phục khi KMS/HSM hoặc secret store gặp sự cố.

Bài **“Quản lý bí mật, khóa và quyền truy cập của dịch vụ MFA”** thuộc chương **Vận hành và ứng phó sự cố**, module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**. Nội dung trình bày nguyên tắc bảo vệ tài sản MFA một cách tổng quát, không gắn với ngôn ngữ lập trình hay một nền tảng triển khai cụ thể. Bài đi từ inventory và phân loại, thiết kế lưu trữ, phân quyền, lifecycle, rotation, audit, backup/restore tới xử lý compromise và diễn tập vận hành.

> **Nguyên tắc:** Bí mật chỉ được truy cập bởi identity và workload có nhu cầu cụ thể, trong phạm vi và thời gian tối thiểu; việc sử dụng phải có thể kiểm toán; khi nghi ngờ compromise, phải có quy trình containment, rotation/revocation và xác minh tác động tới người dùng.

Các ví dụ, role và cấu hình trong bài là mô hình đào tạo. Hãy áp dụng chính sách mật mã, identity governance, privacy, retention, change management và incident response đã được tổ chức phê duyệt. Không sao chép secret thật vào ticket, log, chat, source control hoặc tài liệu vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt server-side secrets với authenticator secrets và public credentials.
2. Lập inventory cho khóa, credential, seed, recovery material và service identities của MFA.
3. Phân loại tài sản theo mức nhạy cảm, blast radius và yêu cầu availability.
4. Thiết kế lưu trữ secret bằng secret manager, KMS hoặc HSM phù hợp.
5. Áp dụng least privilege, separation of duties và just-in-time access.
6. Quản lý vòng đời tạo, phân phối, sử dụng, rotation, revocation và destruction.
7. Bảo vệ TOTP seed, recovery code, WebAuthn credential metadata và provider credentials.
8. Thiết kế audit trail và phát hiện hành vi truy cập bất thường.
9. Chuẩn bị backup, key recovery và continuity khi secret infrastructure gặp lỗi.
10. Ứng phó khi secret, key hoặc privileged account bị nghi ngờ compromise.
11. Phân biệt rotation, revocation, re-enrollment và recovery.
12. Kiểm tra hiệu quả kiểm soát bằng drill, evidence và operational metrics.

## 2. Phạm vi tài sản cần bảo vệ

### 2.1. Không phải mọi “key” đều là cùng một loại

Trong hệ thống MFA, có thể gặp:
- **Service secret:** bí mật mà workload dùng để xác thực với service khác.
- **Cryptographic key:** khóa dùng để mã hóa, giải mã, ký hoặc xác minh.
- **Authenticator secret:** bí mật gắn với yếu tố xác thực của người dùng, ví dụ TOTP seed.
- **Recovery material:** mã hoặc phương tiện dự phòng để người dùng khôi phục quyền truy cập.
- **Public credential:** dữ liệu công khai dùng để xác minh chữ ký, ví dụ WebAuthn public key.
- **Privileged identity:** danh tính người hoặc workload có quyền quản trị hệ thống MFA.

Phân biệt đúng loại tài sản giúp chọn đúng control. Không nên dùng cùng một quy trình rotation cho TOTP seed, API token và WebAuthn public key.

### 2.2. Asset inventory tham khảo

| Tài sản | Mục đích | Rủi ro nếu lộ hoặc bị sửa | Kiểm soát chính |
|---|---|---|---|
| TOTP seed encryption key | Giải mã seed được lưu | Có thể phơi lộ seed hàng loạt | KMS/HSM, envelope encryption, scoped access |
| TOTP seed của user | Sinh OTP dùng chung giữa authenticator và verifier | Có thể tạo OTP giả cho tài khoản đó | Mã hóa, hạn chế hiển thị, reset/re-enroll khi compromise |
| Challenge/signing key | Ký challenge hoặc token phía dịch vụ | Giả mạo assertion/token nếu kiến trúc phụ thuộc khóa này | HSM/KMS, key version, rotation, verify policy |
| Recovery code verifier material | Xác minh recovery code | Có thể làm yếu account recovery | Hash/KDF phù hợp, salt, pepper bảo vệ riêng nếu dùng |
| SMS/email provider credential | Gửi OTP hoặc thông báo | Lạm dụng gửi tin, chiếm kênh hoặc phát sinh chi phí | Secret manager, quota, rotation, provider audit |
| Push notification credential | Gửi yêu cầu xác thực | Giả mạo/lạm dụng push hoặc làm gián đoạn | Scoped credential, app binding, monitoring |
| Webhook signing secret | Xác thực callback | Giả mạo event tích hợp | Signature verification, timestamp/replay protection |
| TLS private key | Bảo vệ kết nối | Giả mạo endpoint hoặc giải mã traffic tùy tình huống | Certificate lifecycle, protected key storage |
| Database/backup encryption key | Bảo vệ dữ liệu lưu trữ và bản sao | Phơi lộ dữ liệu MFA khi key bị chiếm | Key separation, access control, tested recovery |
| Admin/service identity | Vận hành, triển khai và truy cập API | Thay đổi policy hoặc đọc dữ liệu trái phép | Least privilege, MFA for admins, JIT, audit |

### 2.3. WebAuthn và passkeys: ranh giới khóa

Với WebAuthn, authenticator tạo và giữ private key của credential. Dịch vụ xác minh thường lưu public key, credential ID và metadata cần thiết; private key không được gửi về server trong quy trình xác thực thông thường.

Vì vậy:
- Bảo vệ public key và credential metadata khỏi bị sửa/xóa trái phép.
- Bảo vệ challenge generation, origin/RP ID configuration và server-side signing keys nếu kiến trúc sử dụng.
- Không thiết kế quy trình backup private key WebAuthn ở phía dịch vụ như thể đó là TOTP seed.
- Nếu người dùng mất authenticator, recovery dựa trên authenticator khác, recovery policy hoặc quy trình xác minh danh tính đã được phê duyệt.

Một số hệ sinh thái passkey hỗ trợ đồng bộ credential giữa thiết bị theo mô hình của nhà cung cấp. Đây là ranh giới tin cậy riêng; dịch vụ MFA cần hiểu assurance và recovery semantics của phương thức được chấp nhận.

### 2.4. Data classification và blast radius

Với mỗi tài sản, ghi:
- Owner và business purpose.
- Classification.
- Nơi lưu và các bản sao.
- Workload/person có quyền truy cập.
- Mức độ ảnh hưởng nếu bị lộ, sửa, xóa hoặc không khả dụng.
- Thời gian rotation/revocation mục tiêu.
- Dependency vào KMS/HSM, identity provider và network.
- Recovery method và evidence kiểm thử.

Một khóa có thể giải mã seed của toàn bộ tenant có blast radius lớn hơn credential giới hạn một integration. Classification cần phản ánh phạm vi tác động, không chỉ tên loại secret.

## 3. Threat model cho secret và key của MFA

### 3.1. Các tình huống cần xem xét

- Secret bị commit nhầm vào source repository.
- API token xuất hiện trong log, crash report hoặc support ticket.
- Privileged account bị phishing hoặc session hijack.
- Workload bị compromise và đọc được secret runtime.
- Kẻ tấn công sửa key alias hoặc key mapping để chuyển sang key do họ kiểm soát.
- Backup chứa encrypted seed nhưng key backup bị lưu chung và bị lộ.
- Nhân viên có quyền rộng truy cập dữ liệu ngoài nhiệm vụ.
- Secret store hoặc KMS bị outage khiến MFA không thể xác thực.
- Rotation thực hiện sai làm toàn bộ user không thể xác thực.
- Provider credential bị lạm dụng gửi OTP hàng loạt.
- Recovery workflow bị lợi dụng để bypass MFA.
- Audit log bị xóa hoặc bị chỉnh sửa sau một lần truy cập trái phép.

### 3.2. Các thuộc tính cần bảo đảm

- **Confidentiality:** secret không bị đọc bởi người/workload không được phép.
- **Integrity:** key, policy, credential metadata và mapping không bị sửa trái phép.
- **Availability:** hệ thống có thể truy cập key cần thiết trong điều kiện bình thường và recovery.
- **Authenticity:** xác định được workload, người dùng và nguồn phát hành key.
- **Accountability:** truy cập và thay đổi có audit trail.
- **Recoverability:** có thể khôi phục theo quy trình đã kiểm thử mà không tạo bypass yếu hơn.

### 3.3. Phân tích failure mode

Đặt câu hỏi:
- Nếu secret manager mất kết nối, MFA login có fail closed hay dùng cache?
- Cache secret tồn tại bao lâu và được bảo vệ thế nào?
- Nếu KMS key bị disable nhầm, ai có thể khôi phục?
- Nếu key bị nghi compromise, có thể chuyển traffic sang key mới không?
- Nếu admin account bị chiếm, attacker có thể export seed hoặc thay đổi factor policy?
- Nếu provider bị compromise, có thể giới hạn tenant, quota và route không?
- Nếu audit pipeline lỗi, hành động nhạy cảm có bị chặn hay vẫn tiếp tục?

Không có một đáp án duy nhất cho mọi tổ chức. Các quyết định fail-open/fail-closed cần được đánh giá theo risk và recovery design, có approval và test.

## 4. Bảo vệ TOTP seed và dữ liệu xác thực

### 4.1. TOTP seed là shared secret nhạy cảm

TOTP dựa trên shared secret được provision cho authenticator và verifier. Bất kỳ ai có seed cùng thuật toán/tham số phù hợp đều có thể tạo mã dùng để xác thực tài khoản đó trong thời gian tương ứng.

Do đó:
- Mỗi enrollment tạo seed riêng cho từng credential/user.
- Không lưu seed dạng plaintext trong database.
- Mã hóa seed bằng cơ chế được phê duyệt, thường thông qua envelope encryption.
- Giới hạn decrypt operation cho verifier service có nhu cầu.
- Không ghi seed, QR provisioning URI hoặc OTP vào log.
- Không cho support xem lại seed sau enrollment.
- Không gửi seed qua email/chat hoặc kênh không bảo vệ.
- Khi seed bị lộ, xử lý như credential compromise và yêu cầu reset/re-enrollment theo policy.

### 4.2. Provisioning an toàn

Trong enrollment:
1. Xác minh người dùng đang ở trong session và quy trình enrollment hợp lệ.
2. Tạo seed bằng cryptographic random generator đã được nền tảng phê duyệt.
3. Hiển thị QR/provisioning URI qua TLS trong phiên đã xác thực.
4. Giới hạn thời gian và số lần truy cập enrollment material.
5. Yêu cầu người dùng xác minh bằng OTP đầu tiên trước khi kích hoạt.
6. Chỉ lưu seed đã được bảo vệ.
7. Hủy provisioning session và không cho xem lại seed.
8. Ghi audit về enrollment result, không ghi secret.

Nếu enrollment bị bỏ dở, seed pending cần expiry và cleanup. Không để một seed chưa xác minh trở thành factor active.

### 4.3. Envelope encryption

Một mô hình phổ biến:
- Data Encryption Key (DEK) mã hóa TOTP seed.
- Key Encryption Key (KEK) hoặc KMS/HSM key bảo vệ DEK.
- Database lưu ciphertext và encrypted DEK/reference.
- Workload có quyền decrypt theo policy và scope.

Nguyên tắc:
- Tách key material khỏi ciphertext.
- Không hardcode key trong source/config.
- Không đặt plaintext DEK vào log hoặc memory dump có thể truy cập rộng.
- Hạn chế quyền decrypt thay vì chỉ hạn chế quyền đọc database.
- Audit key usage và cảnh báo decrypt volume bất thường.
- Xem xét cache lifetime, memory protection và process isolation.

### 4.4. TOTP seed recovery

Thông thường seed không nên được hiển thị lại cho support hoặc khôi phục bằng cách gửi seed cũ. Khi người dùng mất authenticator:
- Xác minh danh tính theo recovery policy.
- Thu hồi factor cũ nếu không còn kiểm soát.
- Cấp seed mới và yêu cầu enrollment lại.
- Ghi audit và thông báo khi policy yêu cầu.
- Xem xét session/token hiện hữu và revoke nếu có dấu hiệu compromise.

### 4.5. Không nhầm OTP với seed

OTP là mã ngắn hạn do authenticator tạo; seed là bí mật dài hạn hơn dùng để sinh OTP. Không lưu OTP trong log hoặc analytics trừ trường hợp kiểm thử có kiểm soát và dữ liệu đã được xử lý an toàn. Không dùng OTP vừa nhập làm bằng chứng thay thế cho việc bảo vệ seed.

## 5. Recovery code và yếu tố dự phòng

### 5.1. Recovery code là credential

Recovery code thường có entropy cao, dùng một lần hoặc số lần rất giới hạn. Ai sở hữu code có thể vượt qua một phần quy trình factor recovery, do đó phải bảo vệ như credential nhạy cảm.

### 5.2. Lưu trữ và xác minh

- Hiển thị code một lần khi tạo theo policy.
- Không lưu plaintext để support có thể đọc lại.
- Lưu verifier bằng password hashing/KDF phù hợp với entropy và threat model; dùng salt riêng.
- Nếu có pepper, bảo vệ pepper riêng trong secret manager/HSM.
- Không log code hoặc kết quả có thể tiết lộ code.
- Rate limit và alert khi thử recovery code.
- Đánh dấu code đã dùng theo cách atomic để ngăn replay.
- Cho phép thu hồi và phát hành bộ code mới sau recovery.

### 5.3. Khi phát hành bộ recovery mới

- Xác minh người dùng theo policy.
- Thu hồi bộ code cũ.
- Tạo code mới với entropy phù hợp.
- Chỉ hiển thị theo kênh đã xác thực.
- Ghi nhận issuance và revocation event.
- Thông báo tới người dùng qua kênh đã đăng ký nếu có dấu hiệu bất thường.

Không dùng câu hỏi bảo mật yếu hoặc thông tin dễ tìm trên mạng làm phương thức xác minh thay thế.

## 6. Quản lý credential tích hợp với nhà cung cấp

### 6.1. Phân loại integration credential

Dịch vụ MFA có thể tích hợp:
- SMS/voice provider để gửi OTP.
- Email provider để gửi notification.
- Push notification gateway.
- Identity provider hoặc directory.
- Fraud/risk engine.
- Audit/SIEM.
- Customer support hoặc ticketing system.

Mỗi integration nên có credential riêng, scope tối thiểu và owner.

### 6.2. Nguyên tắc cấp credential

- Tách credential theo environment, tenant hoặc integration khi khả thi.
- Chỉ cấp API scope cần thiết.
- Không dùng tài khoản admin toàn quyền cho việc gửi OTP.
- Giới hạn quota, rate và destination theo policy.
- Lưu trong secret manager.
- Dùng workload identity hoặc short-lived credential khi nền tảng hỗ trợ.
- Có expiry/rotation owner và alert trước ngày hết hạn.
- Thu hồi credential ngay khi integration ngừng sử dụng hoặc có dấu hiệu compromise.

### 6.3. Webhook signing secret

Nếu provider gửi callback:
- Xác minh chữ ký trên raw payload theo tài liệu provider.
- Kiểm tra timestamp và replay window.
- Hỗ trợ key version trong giai đoạn rotation.
- Không tin IP allowlist là control duy nhất.
- Không xử lý callback trước khi xác minh authenticity.
- Ghi kết quả verification và request ID, không log secret.

### 6.4. Phát hiện lạm dụng provider credential

Theo dõi:
- Tăng đột biến OTP send volume.
- Gửi tới nhiều destination bất thường.
- Tăng chi phí hoặc quota consumption.
- Tăng tỷ lệ request không gắn với login/enrollment hợp lệ.
- Provider API call từ workload/region lạ.
- Credential được dùng ngoài thời gian hoặc scope dự kiến.

Có cơ chế rate limit, kill switch và escalation tới provider/security owner. Kill switch cần được kiểm thử để tránh vô tình chặn toàn bộ người dùng hợp lệ.

## 7. Lưu trữ secret và quản lý khóa

### 7.1. Secret manager, KMS và HSM

Các thành phần có vai trò khác nhau:
- **Secret manager:** quản lý secret, version, access policy và phân phối tới workload.
- **KMS:** quản lý key lifecycle và thực hiện cryptographic operation theo policy.
- **HSM:** bảo vệ key material trong hardware security boundary và thực hiện operation được hỗ trợ.

Chọn kiến trúc theo assurance, threat model, scale, availability và yêu cầu compliance. Không giả định mọi secret cần nằm trong HSM; cũng không giả định secret manager tự động bảo vệ mọi key khỏi privileged administrator.

### 7.2. Tách nhiệm vụ

Ví dụ phân tách:
- Key custodian quản lý key policy/lifecycle.
- MFA service owner chịu trách nhiệm ứng dụng.
- Platform operator vận hành runtime.
- Security approver phê duyệt quyền nhạy cảm.
- Auditor xem log và evidence.
- Incident Commander điều phối sự cố.

Một người không nên có khả năng tự tạo key, cấp quyền cho chính mình, đọc plaintext secret và xóa audit mà không có kiểm soát bù.

### 7.3. Least privilege cho workload

Mỗi workload chỉ được:
- Đọc secret cụ thể cần thiết.
- Decrypt đúng loại dữ liệu.
- Dùng đúng key purpose.
- Gọi đúng provider endpoint/API.
- Truy cập đúng environment/tenant.
- Trong thời hạn và điều kiện policy cho phép.

Tránh wildcard permission, shared admin identity và credential dùng chung giữa dev/test/prod.

### 7.4. Just-in-time và break-glass

Với quyền quản trị nhạy cảm:
- Cấp theo yêu cầu có lý do.
- Approval theo risk.
- Thời hạn ngắn và auto-expiry.
- Ghi actor, ticket/incident, scope và action.
- Alert khi break-glass được kích hoạt.
- Review sau sử dụng và thu hồi quyền thừa.
- Có fallback khi identity provider chính lỗi nhưng vẫn giữ xác minh và audit.

Break-glass không phải tài khoản dùng chung với password dán trong runbook. Emergency access cần được thiết kế, phê duyệt và diễn tập riêng.

### 7.5. Phân tách environment

- Dev/test dùng key và provider sandbox riêng.
- Production secret không được copy sang test.
- Không dùng production TOTP seed để debug.
- Không để developer local environment có quyền decrypt dữ liệu production mặc định.
- Quy trình data export phải loại bỏ hoặc bảo vệ authentication secret.
- CI/CD chỉ nhận credential cần thiết cho deployment task.

### 7.6. Tránh secret trong runtime artifacts

Kiểm tra các nơi dễ rò rỉ:
- Source control và commit history.
- CI/CD variables và build logs.
- Container image và deployment manifest.
- Environment dump và crash dump.
- Application logs, traces và analytics.
- Support ticket, screenshot và chat.
- Backup, export và local cache.
- Monitoring labels hoặc error messages.

Dùng secret scanning và policy enforcement, nhưng vẫn cần response process cho secret đã lộ; xóa khỏi file hiện tại không làm credential cũ mất hiệu lực.

## 8. Vòng đời key và secret

### 8.1. Các trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Active
    Active --> RotationPending
    RotationPending --> DualUse
    DualUse --> ActiveNew
    ActiveNew --> RetiredOld
    Active --> Revoked
    RotationPending --> Revoked
    RetiredOld --> Destroyed
    Revoked --> Destroyed
~~~

Các hệ thống có thể dùng state khác, nhưng cần phân biệt rõ active, pending, retired, revoked và destroyed.

### 8.2. Generate

- Dùng approved cryptographic random source.
- Chọn algorithm/key size theo cryptographic standard hiện hành của tổ chức.
- Ghi purpose, owner, environment và key ID.
- Không tự tạo thuật toán mật mã.
- Ghi nhận người/automation tạo key và approval cần thiết.

### 8.3. Distribute

- Phân phối qua secret manager/KMS integration được phê duyệt.
- Xác thực workload trước khi cấp.
- Không gửi secret qua email/chat hoặc file đính kèm.
- Tránh secret xuất hiện trong command-line history.
- Có expiry và audit.

### 8.4. Use

- Giới hạn operation theo purpose.
- Theo dõi usage pattern và error.
- Không expose secret trong response.
- Không log plaintext hoặc cryptographic material.
- Có timeout và fail-safe khi dependency không khả dụng.

### 8.5. Rotate

Rotation có thể là:
- **Scheduled rotation:** theo policy/crypto lifecycle.
- **Event-driven rotation:** khi có nghi ngờ compromise, nhân sự rời vai trò hoặc provider yêu cầu.
- **Routine credential renewal:** thay credential sắp hết hạn.
- **Re-enrollment:** thay authenticator secret của người dùng.

Không phải mọi loại secret đều xoay vòng bằng cùng một quy trình.

### 8.6. Revoke và destroy

- Revoke ngăn sử dụng key/credential theo cơ chế hệ thống.
- Destroy loại bỏ key material theo policy và có thể không đảo ngược.
- Trước destroy, kiểm tra dependency, backup và legal retention.
- Ghi approval và evidence.
- Xác nhận không còn workload cần key cũ.
- Không destroy key đang bảo vệ backup cần khôi phục nếu chưa có kế hoạch rewrap/migration.

### 8.7. Rotation không gián đoạn

Một pattern thường gặp:
1. Tạo key version mới.
2. Cấu hình verifier/consumer chấp nhận key mới và key cũ trong thời gian chuyển tiếp.
3. Chuyển writer/signer sang key mới.
4. Xác minh dữ liệu hoặc token mới hoạt động.
5. Re-encrypt/rewrap dữ liệu cần thiết nếu phù hợp.
6. Xác minh không còn traffic hợp lệ dùng key cũ.
7. Revoke key cũ theo approval.
8. Theo dõi lỗi sau rotation.

Dual-key window phải ngắn, có mục đích và có expiry. Không giữ key cũ vô thời hạn chỉ để tránh điều tra dependency.

### 8.8. Rotation TOTP seed khác rotation encryption key

- Đổi encryption key của database có thể dùng envelope rewrap để bảo vệ ciphertext mà không cần đổi seed của từng người dùng.
- Nếu TOTP seed bị lộ, rewrap không giải quyết compromise; cần revoke/reset factor và enroll seed mới.
- Không nên reset toàn bộ TOTP seed chỉ vì một API credential khác bị lộ nếu không có evidence liên quan.
- Xác định đúng tài sản bị compromise trước khi chọn hành động.

## 9. Quản lý quyền truy cập và privileged operations

### 9.1. Role-based access

Role có thể gồm:
- MFA service operator.
- Security administrator.
- Key custodian.
- Enrollment/recovery support.
- Auditor.
- Incident responder.
- Service workload identity.

Mỗi role cần permission matrix và approval owner. Tránh role “MFA admin” có mọi quyền nếu nhiệm vụ thực tế có thể tách.

### 9.2. Sensitive operation cần kiểm soát riêng

Ví dụ:
- Export hoặc decrypt TOTP seed.
- Disable/re-enable factor cho user.
- Reset factor hoặc recovery.
- Thay đổi authenticator policy.
- Thêm/chuyển key version.
- Thay provider credential.
- Tắt rate limit hoặc fraud control.
- Thay đổi WebAuthn RP ID/origin.
- Thay đổi privileged role hoặc break-glass policy.

Các thao tác này cần xác thực mạnh cho admin, authorization riêng, audit và approval theo risk.

### 9.3. Access review

Theo cadence:
- Review người dùng/role có quyền đọc secret.
- Review workload identity và permission.
- Review quyền decrypt/key use.
- Kiểm tra account không còn owner.
- Thu hồi access không dùng.
- Kiểm tra emergency/break-glass account.
- Đối chiếu quyền thực tế với role và ticket/approval.

### 9.4. Separation of duties

Với thao tác có blast radius lớn, cân nhắc:
- Requester khác approver.
- Operator khác auditor.
- Key custodian khác application owner.
- Hai người xác nhận export/decrypt nhạy cảm.
- Change reviewer độc lập với người thực hiện.

Mức độ phân tách tùy risk; không tạo quy trình nhiều approval đến mức cản trở response cần thiết.

### 9.5. Access recertification khi nhân sự thay đổi

Khi nhân viên chuyển nhóm, nghỉ việc hoặc thay nhiệm vụ:
- Thu hồi quyền cũ đúng thời điểm.
- Rotate credential dùng chung nếu policy yêu cầu.
- Xóa session/token còn hiệu lực.
- Kiểm tra ownership của automation và secret.
- Chuyển giao duty/approval.
- Ghi evidence trong identity governance system.

## 10. Audit, monitoring và phát hiện bất thường

### 10.1. Sự kiện cần audit

- Secret/key created, read, decrypted, used, rotated, revoked hoặc deleted.
- Permission granted, changed hoặc removed.
- Privileged login và break-glass activation.
- TOTP seed enrollment/reset/revocation.
- Recovery code issued/used/revoked.
- Provider credential changed.
- WebAuthn credential added/removed.
- Policy/rate-limit/configuration changed.
- Backup/restore và key recovery operation.

### 10.2. Trường audit hữu ích

- Timestamp và timezone.
- Actor identity/workload identity.
- Action và target resource/key ID.
- Environment/tenant/scope.
- Approval/ticket/incident reference.
- Source context phù hợp.
- Result/success/failure.
- Correlation ID.
- Policy decision.
- Reason code.

Không ghi plaintext secret, TOTP seed, recovery code, OTP hoặc private key vào audit log.

### 10.3. Alert đáng quan tâm

- Decrypt volume tăng bất thường.
- Một workload truy cập secret ngoài scope.
- Secret được đọc từ network/region/identity lạ.
- Nhiều lần recovery/reset factor cho cùng user hoặc cohort.
- Provider credential tạo send volume đột biến.
- Key policy hoặc alias thay đổi ngoài change window.
- Break-glass access không có ticket/approval.
- Audit pipeline bị gián đoạn hoặc log integrity failure.
- Nhiều người dùng bị đăng xuất hoặc không thể verify sau rotation.

### 10.4. Correlate sự kiện

Kết hợp:
- Secret manager/KMS audit.
- MFA authentication events.
- Admin activity.
- Provider usage/billing.
- Identity provider events.
- Change/deployment records.
- Support reports.
- Network/security telemetry.

Một event đơn lẻ có thể hợp lệ; chuỗi event bất thường mới cho thấy compromise hoặc misuse. Giữ correlation ID để dựng timeline.

### 10.5. Bảo vệ audit log

- Gửi log tới hệ thống tập trung có access độc lập.
- Hạn chế quyền xóa/sửa.
- Dùng retention và integrity control.
- Alert khi log ingestion dừng.
- Có quy trình ghi nhận dự phòng nếu SIEM/audit platform unavailable.
- Review quyền đọc log vì log có thể chứa metadata nhạy cảm.

## 11. Backup, restore và continuity

### 11.1. Backup phải bảo vệ cả ciphertext lẫn key recovery

Backup database đã mã hóa nhưng không có đường khôi phục key là backup không thể dùng. Ngược lại, backup chứa key material trong cùng failure domain có thể làm tăng rủi ro.

Thiết kế cần:
- Backup dữ liệu mã hóa.
- Key backup/escrow theo policy.
- Separation of duties cho key recovery.
- Bản sao ở failure domain phù hợp.
- Inventory mapping giữa ciphertext, key version và metadata.
- Retention và destruction policy.
- Test restore định kỳ.

### 11.2. RTO/RPO và MFA availability

Đánh giá:
- RTO của authentication service.
- RPO của factor enrollment/recovery metadata.
- Availability của KMS/HSM.
- Secret manager regional failover.
- Provider outage và fallback channel.
- Admin access khi identity provider chính lỗi.

Không tự động fail open khi KMS/HSM lỗi. Bất kỳ fallback nào giảm assurance đều cần threat analysis, approval, scope và expiry.

### 11.3. Restore test

Một drill có thể kiểm tra:
1. Khôi phục metadata và ciphertext từ backup.
2. Khôi phục key access theo quy trình được phê duyệt.
3. Xác minh key version và integrity.
4. Thử xác thực bằng test account.
5. Kiểm tra recovery code/factor status.
6. Kiểm tra audit trail và access control.
7. Xác minh không dùng production user secret ngoài phạm vi test.
8. Ghi RTO/RPO thực tế và gap.

### 11.4. KMS/HSM unavailable

- Xác định operation nào đang phụ thuộc key.
- Phân biệt login verification, enrollment, recovery và admin operation.
- Dùng failover/continuity design đã được kiểm thử.
- Không export key bằng tay để “tạm thời sửa”.
- Thông báo Incident Commander và security/key owner.
- Ghi rõ user impact và cách hỗ trợ an toàn.
- Sau recovery, kiểm tra key usage và integrity.

## 12. Ứng phó khi nghi ngờ secret hoặc key bị compromise

### 12.1. Trigger

Mở security incident hoặc escalate theo policy khi:
- Secret xuất hiện trong repository/log/ticket không được phép.
- Có decrypt/read activity bất thường.
- Privileged identity bị compromise.
- Provider báo credential misuse.
- Key policy/alias bị sửa trái phép.
- TOTP seed hoặc recovery material có thể bị export.
- Có bằng chứng MFA bypass hoặc fraudulent factor enrollment.

### 12.2. Các bước response

1. **Declare and coordinate:** chỉ định Incident Commander/security lead; xác định incident scope.
2. **Preserve evidence:** giữ audit, access log, provider event, change history và timeline.
3. **Contain:** khóa session/identity/permission bị nghi ngờ; giới hạn workload hoặc provider route theo policy.
4. **Assess exposure:** xác định loại secret, key version, tenant/user, thời gian và operation có thể bị ảnh hưởng.
5. **Rotate/revoke:** thay hoặc thu hồi đúng tài sản; tránh rotation mù gây outage.
6. **Protect users:** reset/re-enroll factor hoặc recovery material nếu có bằng chứng cần thiết.
7. **Verify:** xác nhận credential cũ không còn dùng, key mới hoạt động và không có side effect.
8. **Communicate:** thông báo stakeholder/user theo policy và nghĩa vụ liên quan.
9. **Recover:** khôi phục service và quyền tối thiểu.
10. **Learn:** post-incident review, corrective action và drill lại.

### 12.3. Xác định blast radius

Cần biết:
- Secret/key nào bị lộ?
- Key version và purpose?
- Dữ liệu nào được bảo vệ bởi key?
- Có bao nhiêu user/tenant/credential?
- Có operation decrypt/export nào xảy ra?
- Khoảng thời gian exposure?
- Có evidence key bị dùng trái phép?
- Có bản backup hoặc replica liên quan?
- Admin/workload identity nào có thể truy cập?

Không mặc định mọi người dùng đều bị compromise nếu chỉ một provider token bị lộ. Cũng không thu hẹp phạm vi khi không có audit đủ tin cậy.

### 12.4. Chọn response đúng theo loại tài sản

| Tài sản nghi bị lộ | Hành động chính | Điều cần xác minh |
|---|---|---|
| Provider API token | Revoke/rotate token, giới hạn send route/quota | Token cũ bị vô hiệu, usage bất thường dừng |
| TOTP seed encryption key | Contain decrypt access, đánh giá dữ liệu seed có thể bị đọc; rotate/rewrap theo kế hoạch | Key exposure, decrypt history, seed re-enrollment có cần thiết không |
| TOTP seed của một user | Revoke factor, xác minh danh tính và enroll seed mới | Seed cũ không còn accepted; session risk được xử lý |
| Recovery code | Revoke bộ code, cấp lại sau identity verification | Code cũ bị từ chối và không replay được |
| Webhook signing secret | Hỗ trợ key version/rotate, reject key cũ theo cutover | Callback mới verify; replay/forged event được kiểm tra |
| Admin/service identity | Disable/revoke session, rotate credential và review privilege | Persistence, role change, secret access và audit |
| TLS private key | Replace certificate/key theo incident procedure | Endpoint chain hợp lệ, key cũ bị thu hồi/không dùng |
| Database encryption key | Theo key recovery/rewrap plan có kiểm soát | Backup, replica và ciphertext vẫn truy cập đúng |

### 12.5. Khi nào cần re-enroll user?

Chỉ yêu cầu re-enroll khi loại tài sản và evidence cho thấy factor secret hoặc authenticator bị ảnh hưởng. Ví dụ:
- TOTP seed bị lộ: reset/re-enroll factor đó.
- API token SMS provider bị lộ: xử lý token/provider, không mặc định reset TOTP của mọi user.
- WebAuthn public key bị xóa hoặc sửa: xử lý credential registration/integrity theo user; private key vẫn ở authenticator.
- Recovery code bị lộ: revoke và cấp lại recovery material.

Nếu compromise có thể dẫn tới session theft hoặc account takeover, xem xét revoke session/refresh token và yêu cầu re-authentication theo policy.

## 13. Tình huống thực hành: provider credential bị lộ

### 13.1. Bối cảnh

Monitoring phát hiện SMS provider usage tăng gấp 8 lần trong 10 phút. Secret manager cho thấy provider credential vừa được truy cập từ một workload identity không thuộc MFA production service. Support nhận phản ánh nhiều OTP SMS không được yêu cầu.

### 13.2. Mục tiêu ứng phó

- Ngăn tiếp tục gửi SMS trái phép.
- Xác định credential và workload liên quan.
- Bảo toàn evidence.
- Giữ phương thức MFA hợp lệ khác hoạt động nếu an toàn.
- Không làm lộ hoặc reset yếu tố không liên quan.
- Xác minh provider và người dùng không còn chịu tác động.

### 13.3. Phân công

| Workstream | Owner role | Nhiệm vụ |
|---|---|---|
| Incident Command | IC | Severity, priority, decision và communication |
| Secret/KMS | Key custodian | Access audit, revoke/rotate và key policy |
| MFA platform | Service owner | Disable credential path, verify service |
| Provider | Integration owner | Confirm usage, revoke token, preserve provider logs |
| Security | Security lead | Scope, identity compromise, threat hunting |
| Support | Support lead | User reports, safe guidance và escalation |
| Communications | Authorized comms | Stakeholder/customer updates |

### 13.4. Timeline minh họa

- 10:02 — Alert phát hiện SMS usage bất thường.
- 10:05 — Security xác nhận workload identity lạ truy cập provider secret.
- 10:08 — Incident declared; IC và workstream được chỉ định.
- 10:12 — Provider token bị revoke theo emergency approval; route SMS bị giới hạn.
- 10:18 — Token mới được cấp qua secret manager và chỉ workload đúng scope được truy cập.
- 10:25 — Usage trở về baseline; audit được đối chiếu.
- 10:40 — Support xác nhận không còn SMS bất thường mới; incident tiếp tục theo dõi theo policy.

Mốc thời gian chỉ là ví dụ. Trong thực tế, không cấp token mới cho workload chưa được xác minh hoặc chưa xử lý nguyên nhân identity compromise.

### 13.5. Điều kiện kết thúc

- Credential cũ đã bị revoke và provider xác nhận.
- Workload identity không hợp lệ đã bị contain.
- Secret access policy đã được sửa.
- Không còn usage bất thường trong monitoring window.
- Audit evidence được bảo toàn.
- User/support communication đã hoàn tất theo policy.
- Follow-up action có owner và effectiveness test.

## 14. Runbook vận hành: quản lý và ứng phó secret của MFA

~~~text
RUNBOOK — MFA secret, key and access operations

A. INVENTORY
   - List service keys, TOTP seed protection keys, provider credentials,
     webhook secrets, recovery material and privileged identities.
   - Record owner, purpose, scope, version, expiry and dependencies.
   - Separate user authenticator data from server-side service secrets.

B. PROTECT
   - Store secrets in approved secret manager/KMS/HSM.
   - Encrypt TOTP seeds and restrict decrypt operations.
   - Keep WebAuthn private keys on authenticators; protect server public-key
     records and credential metadata.
   - Never put plaintext secret in logs, source control or tickets.

C. AUTHORIZE
   - Grant least privilege to named people and workload identities.
   - Require approval/JIT for sensitive operations.
   - Separate requester, approver, operator and auditor where risk requires.
   - Review access and remove stale privileges.

D. OPERATE
   - Monitor key use, secret reads, decrypt volume and provider usage.
   - Audit enrollment, reset, recovery, rotation and revocation.
   - Review expiry and rotation schedule.
   - Validate integration quota and fallback behavior.

E. RESPOND TO SUSPECTED COMPROMISE
   - Declare/escalate and preserve evidence.
   - Identify asset, version, scope, owner and blast radius.
   - Contain suspicious identity/workload and limit access.
   - Revoke/rotate the affected credential or key.
   - Re-enroll only affected user factors when justified.
   - Verify old material is rejected and new path works.

F. RECOVER
   - Restore key access only through approved recovery procedure.
   - Validate backup integrity and key mapping.
   - Test with designated test accounts.
   - Verify audit and user impact.

G. CLOSE
   - Confirm containment, rotation/revocation and verification.
   - Record residual risk and user communication.
   - Assign corrective actions and run a follow-up drill.
~~~

Không dùng runbook này để tự ý export key, bypass MFA hoặc cấp quyền admin ngoài policy. Khi thao tác ảnh hưởng production, cần authority, scope, rollback và audit phù hợp.

## 15. Metrics cho quản lý secret và quyền truy cập

| Metric | Ý nghĩa |
|---|---|
| Secret inventory coverage | Tỷ lệ secret/key đã có owner, purpose, scope và expiry |
| Privileged access review completion | Tỷ lệ quyền nhạy cảm được recertify đúng hạn |
| Stale credential count | Credential quá hạn hoặc không còn owner |
| Rotation compliance | Tỷ lệ rotation hoàn tất theo policy |
| Revocation latency | Thời gian từ quyết định revoke tới khi credential không còn accepted |
| Unauthorized access attempts | Số lần truy cập bị policy từ chối, phân tích theo risk |
| Secret exposure incidents | Sự cố secret xuất hiện ở vị trí không được phép |
| Key usage anomaly rate | Tần suất key operation lệch baseline |
| Break-glass review completion | Tỷ lệ emergency access được review sau sử dụng |
| Restore test success | Tỷ lệ key/secret recovery drill đạt tiêu chí |
| MFA factor reset anomalies | Reset/re-enrollment bất thường theo user/cohort |
| Provider abuse indicators | Send volume, quota và destination bất thường |

Không tối ưu một metric đơn lẻ. Ví dụ rotation compliance 100% không chứng minh key được bảo vệ nếu quyền decrypt quá rộng; revocation latency thấp không hữu ích nếu hệ thống vẫn chấp nhận key cũ ở một replica.

## 16. Diễn tập và kiểm thử vận hành

### 16.1. Các drill nên thực hiện

- Secret lộ trong repository hoặc log.
- Provider API credential bị lạm dụng.
- TOTP encryption key bị nghi compromise.
- KMS/HSM unavailable.
- Rotation có dual-key window.
- Admin account bị compromise.
- Recovery code bị lộ.
- Backup restore cần key recovery.
- Break-glass khi IdP chính lỗi.
- Webhook signing secret rotation.

### 16.2. Tiêu chí kiểm thử

- Đúng owner/authority được gọi.
- Asset và blast radius được xác định.
- Evidence được bảo toàn.
- Containment không tạo bypass yếu hơn.
- Credential/key cũ bị từ chối đúng lúc.
- Credential/key mới hoạt động trong scope.
- User factor bị reset đúng phạm vi.
- Audit log có đầy đủ actor/action/time/result.
- Recovery không làm mất dữ liệu hoặc khóa backup.
- Residual risk và follow-up owner được ghi nhận.

### 16.3. Không drill bằng secret production thật nếu không được phê duyệt

Dùng test tenant, sandbox provider hoặc synthetic credential. Nếu policy yêu cầu production exercise, phải có approval, scope, rollback, notification và controller. Không cố tình làm lộ key thật để thử quy trình.

## 17. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Lưu TOTP seed plaintext | Một lần đọc database có thể lộ factor | Encrypt bằng key được bảo vệ, giới hạn decrypt |
| Cho support xem seed | Tạo thêm người có thể chiếm factor | Reset/re-enroll theo identity verification |
| Coi WebAuthn private key là server secret | Thiết kế sai boundary và backup | Private key ở authenticator; server bảo vệ public key/metadata |
| Dùng chung provider token mọi môi trường | Blast radius lớn | Credential riêng, scope riêng |
| Wildcard decrypt permission | Workload bị compromise có thể đọc quá nhiều dữ liệu | Scoped identity/key policy |
| Secret nằm trong CI log | Khó thu hồi và lan qua artifact | Masking, secret manager và incident rotation |
| Rotation không có overlap plan | MFA outage hoặc token validation failure | Versioned key và cutover có kiểm thử |
| Giữ key cũ vô thời hạn | Tăng thời gian exposure | Expiry và revoke có evidence |
| Backup không có key recovery | Dữ liệu restore không giải mã được | Test data + key recovery end-to-end |
| Break-glass account dùng chung | Không attribution và khó audit | Named/JIT access, approval và expiry |
| Reset toàn bộ MFA khi provider token lộ | Tác động user không cần thiết | Scope response theo tài sản bị compromise |
| Xóa secret khỏi repo rồi coi xong | Credential cũ vẫn hợp lệ | Revoke/rotate và kiểm tra usage |
| Tắt MFA để khôi phục nhanh | Hạ assurance trên diện rộng | Safe fallback có scope, approval và expiry |
| Chỉ đo rotation compliance | Không phản ánh quyền truy cập và misuse | Kết hợp access review, audit, anomaly và drill |

## 18. Checklist review

### 18.1. Inventory và classification

- [ ] Tất cả key/secret có owner, purpose, environment và scope.
- [ ] TOTP seed, recovery code, WebAuthn public key và service credential được phân biệt.
- [ ] Blast radius và dependency được ghi.
- [ ] Không có secret thật trong source, log, ticket hoặc tài liệu.

### 18.2. Storage và access

- [ ] Secret được lưu trong hệ thống được phê duyệt.
- [ ] TOTP seed được mã hóa và decrypt access giới hạn.
- [ ] Workload identity có least privilege.
- [ ] Privileged action có approval/JIT phù hợp.
- [ ] Separation of duties áp dụng cho thao tác rủi ro cao.
- [ ] Break-glass có audit, expiry và review.
- [ ] Dev/test/prod secret được tách.

### 18.3. Lifecycle và recovery

- [ ] Key version, expiry và rotation owner rõ.
- [ ] Rotation có migration/cutover plan.
- [ ] Revoke và destroy có approval/evidence.
- [ ] TOTP seed compromise dẫn tới reset/re-enrollment đúng phạm vi.
- [ ] Recovery code dùng một lần và có revocation.
- [ ] Backup có key recovery và restore test.
- [ ] KMS/HSM outage có continuity plan đã diễn tập.

### 18.4. Detection và response

- [ ] Secret/key usage có audit.
- [ ] Decrypt volume và provider usage có anomaly monitoring.
- [ ] Có playbook compromise theo từng loại tài sản.
- [ ] Có quy trình preserve evidence và xác định blast radius.
- [ ] Verify credential cũ không còn accepted.
- [ ] User/stakeholder communication theo policy.
- [ ] Post-incident actions có owner và effectiveness test.

## 19. Bài tập áp dụng có lời giải

### Bài A — TOTP seed xuất hiện trong log

Log debug ghi provisioning URI của một user.

**Câu hỏi:** Xử lý thế nào?

**Gợi ý:** Hạn chế truy cập và preserve evidence; xác định log replicas/retention; xử lý như seed exposure, revoke factor và yêu cầu re-enrollment theo policy; loại bỏ logging path và kiểm tra lại.

### Bài B — API token SMS provider bị lộ

Một token xuất hiện trong CI log.

**Câu hỏi:** Chỉ xóa log có đủ?

**Gợi ý:** Không. Revoke/rotate token, kiểm tra provider usage, giới hạn credential mới, sửa CI secret handling và kiểm tra các bản sao/log export.

### Bài C — WebAuthn private key bị yêu cầu export

Một nhóm muốn backup private key passkey từ server.

**Câu hỏi:** Có đúng boundary?

**Gợi ý:** Không trong mô hình WebAuthn thông thường. Private key được giữ trong authenticator; server lưu public key/credential metadata. Thiết kế recovery qua authenticator khác hoặc identity recovery policy.

### Bài D — KMS key bị disable

MFA verification lỗi sau một thao tác key administration.

**Câu hỏi:** Hành động đầu tiên?

**Gợi ý:** Declare/escalate theo impact, xác minh key state và approval, dùng recovery procedure được phê duyệt, không export key thủ công hoặc bypass KMS.

### Bài E — Decrypt volume tăng đột biến

Một workload có số decrypt operation gấp 20 lần baseline.

**Câu hỏi:** Kiểm tra gì?

**Gợi ý:** Identity, source, key ID, tenant, request correlation, deployment/change, data access và workload integrity. Contain theo policy khi có evidence đáng tin.

### Bài F — Rotation làm token cũ bị từ chối

Provider webhook gửi event ký bằng key cũ trong thời gian cutover.

**Câu hỏi:** Thiết kế rotation ra sao?

**Gợi ý:** Có key version và dual-verify window ngắn, writer chuyển sang key mới, theo dõi key usage, expiry và revoke key cũ sau khi xác nhận provider đã cutover.

### Bài G — Recovery code bị lộ

Một user báo screenshot recovery code bị gửi nhầm.

**Câu hỏi:** Có cần đổi TOTP seed?

**Gợi ý:** Revoke bộ recovery code và phát hành mới sau identity verification. Chỉ reset TOTP seed nếu có evidence seed cũng bị ảnh hưởng.

### Bài H — Support muốn reset MFA qua cuộc gọi

Support nhận cuộc gọi tự xưng là nhân viên cấp cao, yêu cầu reset factor khẩn cấp.

**Câu hỏi:** Cần control nào?

**Gợi ý:** Identity verification độc lập, approval theo policy, callback tới contact đã đăng ký, audit và dual control khi risk cao. Không tin caller ID hoặc chức danh tự khai.

### Bài I — Backup encrypted nhưng không restore được

Bản backup có ciphertext nhưng key reference đã bị xóa.

**Câu hỏi:** Bài học?

**Gợi ý:** Backup/restore test phải gồm dữ liệu, key version, metadata mapping và approved key recovery. Kiểm tra retention và dependency trước khi destroy key.

### Bài J — Admin rời tổ chức

Admin có quyền key management nghỉ việc nhưng account chưa bị disable.

**Câu hỏi:** Làm gì?

**Gợi ý:** Thu hồi identity/session/privilege đúng quy trình, review action gần đây, chuyển owner và rotate shared credential nếu có.

### Bài K — Secret manager outage

MFA service không lấy được provider credential.

**Câu hỏi:** Có hardcode credential dự phòng?

**Gợi ý:** Không. Dùng failover/recovery design đã phê duyệt, scoped cache nếu được threat model cho phép, hoặc degrade chức năng an toàn. Ghi user impact và không tạo bypass.

### Bài L — TOTP encryption key bị nghi lộ

Chưa có evidence decrypt trái phép.

**Câu hỏi:** Có reset mọi user ngay?

**Gợi ý:** Xác định exposure, key purpose, access log và blast radius. Contain/rotate encryption key theo kế hoạch; re-enroll TOTP khi seed có khả năng bị lộ, không chỉ vì ciphertext key bị nghi ngờ mà chưa đánh giá.

### Bài M — Workload có quyền decrypt toàn bộ tenant

Một service chỉ cần decrypt seed của tenant A nhưng policy cho phép toàn bộ.

**Câu hỏi:** Cải thiện?

**Gợi ý:** Scope permission theo tenant/resource, tách key hoặc context binding khi kiến trúc hỗ trợ, kiểm tra audit và negative authorization test.

### Bài N — Break-glass không có audit

Trong incident, operator dùng shared admin account nhưng không ghi nhận ai thực hiện.

**Câu hỏi:** Cải thiện sau incident?

**Gợi ý:** Named emergency identity, request/approval, expiry, independent audit và review sau sử dụng. Có fallback logging khi audit service down.

### Bài O — OTP gửi hàng loạt

Provider usage tăng mạnh từ một workload hợp lệ nhưng có thể bị abuse.

**Câu hỏi:** Phân biệt lỗi hay compromise?

**Gợi ý:** Correlate login/enrollment events, destination, tenant, rate, deployment và identity. Giới hạn quota/route trong phạm vi an toàn, bảo toàn evidence và phối hợp provider.

### Bài P — Rotation định kỳ nhưng không ai kiểm tra

Dashboard báo rotation success, nhưng application vẫn dùng key cũ.

**Câu hỏi:** Metric nào thiếu?

**Gợi ý:** Key usage by version, old-key residual traffic, verification success và revocation latency. Rotation job success không chứng minh consumer cutover.

### Bài Q — Admin thay đổi RP ID

Một thay đổi WebAuthn RP ID làm credential không còn hợp lệ.

**Câu hỏi:** Cần phối hợp thế nào?

**Gợi ý:** Treat as high-impact authentication configuration change; review domain/origin compatibility, canary, rollback, user impact, support readiness và recovery. Không đổi RP ID tùy tiện.

### Bài R — Incident đóng sau khi token mới hoạt động

Token mới gửi được SMS, nhưng chưa kiểm tra token cũ và usage bất thường.

**Câu hỏi:** Đã đủ exit criteria?

**Gợi ý:** Chưa. Xác nhận token cũ revoked, workload lạ bị contain, usage trở về baseline, audit được bảo toàn và follow-up action có owner.

## 20. Kết luận thực hành

Dịch vụ MFA bảo vệ tài khoản người dùng nên các bí mật, khóa và quyền quản trị của chính dịch vụ phải được xem là tài sản có giá trị cao. Hãy bắt đầu bằng inventory và threat model, phân biệt rõ server-side key với authenticator secret và public credential, rồi thiết kế storage, authorization, lifecycle, audit và recovery cho từng loại.

TOTP seed cần được bảo vệ như shared secret; recovery code là credential có thể dùng để khôi phục; WebAuthn private key thông thường nằm trong authenticator, còn server bảo vệ public key và metadata. Provider token, webhook secret, encryption key và privileged identity có mục đích, scope và quy trình rotation khác nhau. Dùng secret manager/KMS/HSM, least privilege, separation of duties và just-in-time access theo risk; kiểm tra cả backup và key recovery.

Khi có nghi ngờ compromise, bảo toàn evidence, xác định đúng tài sản và blast radius, contain identity/workload, revoke hoặc rotate theo kế hoạch, bảo vệ người dùng và xác minh credential cũ không còn được chấp nhận. Không reset mọi factor hoặc tắt MFA theo phản xạ; hành động phải tương xứng với evidence và được kiểm soát.

**Một hệ thống MFA đáng tin cậy không chỉ xác minh đúng yếu tố của người dùng; nó còn phải bảo vệ được những bí mật, khóa và quyền vận hành làm nền tảng cho quá trình xác minh đó.**
