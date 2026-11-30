# Privileged account: bảo vệ tài khoản có quyền cao

## 1. Vì sao privileged account cần được bảo vệ đặc biệt?

Trong chương **Account security**, bài **“Privileged account”** tập trung vào những tài khoản có thể thay đổi cấu hình hệ thống, truy cập dữ liệu nhạy cảm, cấp quyền cho người khác hoặc kiểm soát hạ tầng. Đây có thể là tài khoản quản trị ứng dụng, cloud administrator, database administrator, domain/root account, security operator, CI/CD administrator hoặc tài khoản break-glass dùng trong sự cố.

Một tài khoản người dùng thông thường bị chiếm có thể gây thiệt hại trong phạm vi một người hoặc một dịch vụ. Một tài khoản đặc quyền bị chiếm có thể cho phép đối thủ:

- Đọc hoặc xuất dữ liệu của nhiều người dùng/tenant.
- Tạo tài khoản quản trị mới, nâng quyền hoặc tắt MFA.
- Thay đổi policy, firewall, network, backup hoặc logging.
- Truy cập secret manager, KMS, signing keys và database credentials.
- Phát hành phần mềm độc hại qua CI/CD hoặc thay đổi cấu hình production.
- Xóa audit trail, backup hoặc cơ chế khôi phục.
- Duy trì quyền truy cập sau khi mật khẩu của một người đã được đổi.

Vì vậy, **privileged account là mục tiêu có blast radius lớn**. Chỉ yêu cầu một mật khẩu “đủ phức tạp” là chưa đủ. Cần kết hợp password hashing mạnh, MFA chống phishing, danh tính quản trị tách biệt, least privilege, cấp quyền đúng thời điểm, kiểm soát phiên, recovery có dual control và audit không thể bị sửa tùy tiện.

Module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** giúp người học lưu và xác minh password an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Những nguyên tắc này áp dụng cho cả tài khoản đặc quyền; khác biệt là **hậu quả khi credential bị lộ lớn hơn**, nên yêu cầu xác thực và vận hành cần nghiêm ngặt hơn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện human privileged accounts, emergency accounts và machine/service identities.
2. Giải thích vì sao tài khoản quản trị cần mức bảo đảm xác thực cao hơn.
3. Thiết kế password verifier dùng KDF chuyên dụng, salt riêng và cost được benchmark.
4. Kết hợp password với MFA chống phishing, passkeys hoặc security keys.
5. Tách tài khoản công việc hằng ngày khỏi danh tính quản trị.
6. Áp dụng least privilege, just-in-time access, approval và privileged access management.
7. Bảo vệ phiên quản trị, token, reauthentication và các thao tác rủi ro cao.
8. Thiết kế onboarding, password change, recovery và break-glass không tạo đường bypass.
9. Bảo vệ service accounts, API keys, CI/CD identities và secret manager.
10. Ghi audit đủ điều tra mà không log password, hash, OTP hoặc token.
11. Ứng phó khi password/hash/session/admin key bị lộ.
12. Xây checklist và mô hình vận hành có thể kiểm chứng.

## 2. Xác định phạm vi: tài khoản nào là privileged?

Không phải mọi tài khoản có chữ “admin” trong tên đều có quyền như nhau. Cần xác định **quyền thực tế**, tài nguyên mà tài khoản kiểm soát và khả năng leo thang quyền.

| Loại danh tính | Ví dụ | Quyền/rủi ro |
|---|---|---|
| **Application administrator** | Quản trị tenant, user, billing hoặc policy | Có thể đọc dữ liệu hoặc thay đổi quyền trong ứng dụng |
| **Infrastructure/cloud administrator** | Cloud account owner, subscription/project admin | Tạo tài nguyên, thay IAM/network, truy cập workload |
| **Operating system administrator** | root, local administrator, domain admin | Kiểm soát host, process, file, credential trên máy |
| **Database administrator** | DBA, database owner, superuser | Đọc/sửa/xóa dữ liệu, backup, role và extension |
| **Security administrator** | IAM, SIEM, EDR, KMS operator | Thay policy, key, alert, detection và audit access |
| **CI/CD administrator** | Pipeline owner, artifact registry admin | Phát hành code/config vào production |
| **Backup/recovery operator** | Backup restore, snapshot manager | Phục hồi hoặc truy cập nhiều bản dữ liệu |
| **Break-glass identity** | Tài khoản khẩn cấp khi SSO/IdP lỗi | Có quyền cao, thường ít dùng, cần kiểm soát riêng |
| **Service/workload identity** | Service principal, workload role, robot account | Tự động gọi API/DB/KMS; có thể chạy không giám sát |
| **Delegated support identity** | Support có quyền impersonate hoặc reset user | Có thể tác động tài khoản khách hàng hoặc dữ liệu cá nhân |

### 2.1. Phân loại theo năng lực, không chỉ chức danh

Một nhân viên support có quyền reset MFA cho hàng nghìn tài khoản có thể mang rủi ro đặc quyền cao dù không có vai trò “system administrator”. Một service account chỉ đọc log nhưng có thể sửa pipeline export dữ liệu cũng cần được xếp loại theo tác động.

Hãy hỏi:

- Danh tính này có thể đọc dữ liệu nào?
- Có thể thay đổi quyền của người khác không?
- Có thể tạo credential hoặc identity mới không?
- Có thể tắt logging, backup, MFA hoặc detection không?
- Có thể truy cập production, KMS, secret manager hoặc CI/CD không?
- Có thể impersonate người dùng/service khác không?
- Một lần chiếm tài khoản có thể ảnh hưởng bao nhiêu tenant, hệ thống hoặc môi trường?

### 2.2. Phân biệt human và machine identity

**Human privileged account** thường đăng nhập qua IdP/SSO, có MFA, session và quy trình phê duyệt. **Machine identity** nên dùng workload identity, service principal, certificate hoặc cơ chế xác thực giữa dịch vụ được quản lý; không nên dùng chung password của một kỹ sư hoặc tài khoản admin tương tác.

Machine identity vẫn cần owner, scope, rotation/expiry, audit và quy trình revoke. Một API key sống lâu với quyền administrator có thể nguy hiểm tương đương mật khẩu quản trị bị lộ.

### 2.3. Không dùng tài khoản đặc quyền chung cho nhiều người

Một tài khoản dùng chung như shared-admin làm mất khả năng xác định ai thực hiện thao tác, khó thu hồi quyền cho một cá nhân và khiến password/MFA phải chia sẻ. Ưu tiên **mỗi người một danh tính quản trị**, gắn quyền với nhóm/role và ghi lại người phê duyệt.

Nếu nền tảng có tài khoản hệ thống không thể cá nhân hóa, cần dùng PAM/vault, checkout có kiểm soát, session recording, rotation sau khi sử dụng và audit người mượn. Chia sẻ password qua chat/email hoặc lưu trong tài liệu chung là không phù hợp.

## 3. Threat model: điều gì xảy ra khi admin credential bị chiếm?

### 3.1. Các đường tấn công thường gặp

1. **Password reuse:** quản trị viên dùng cùng password ở forum, email hoặc dịch vụ bên ngoài đã bị breach.
2. **Phishing/AiTM:** trang giả mạo thu password và đánh cắp session cookie hoặc token.
3. **Offline cracking:** đối thủ lấy database hash rồi thử password candidates.
4. **Credential stuffing:** dùng password đã lộ để thử đăng nhập nhiều dịch vụ.
5. **Malware/keylogger:** lấy password, OTP, cookie hoặc session từ endpoint quản trị.
6. **MFA fatigue/social engineering:** dụ người dùng chấp nhận push hoặc tiết lộ mã.
7. **Recovery abuse:** khai thác helpdesk, email, số điện thoại hoặc quy trình reset yếu.
8. **Session theft:** lấy refresh token, cookie, browser profile hoặc token cache.
9. **Privilege escalation:** chiếm account thường rồi khai thác quyền support/delegation để nâng lên admin.
10. **Machine secret exposure:** lấy API key, CI secret, cloud credential hoặc token trong repo/log.
11. **Insider misuse:** người có quyền hợp lệ thực hiện hành động vượt mục đích.
12. **Persistence:** tạo identity mới, key mới, role binding hoặc backdoor sau khi chiếm quyền.

### 3.2. Vì sao blast radius quan trọng?

Một admin có thể thay đổi hàng loạt tài khoản hoặc hạ hệ thống bảo vệ. Vì vậy risk assessment cần xét cả:

- **Privilege scope:** quyền trên một resource, tenant, project hay toàn tổ chức.
- **Duration:** quyền tồn tại vài phút hay vô thời hạn.
- **Reachability:** đăng nhập từ internet, endpoint cá nhân hay workstation được quản lý.
- **Recoverability:** có backup, second admin, break-glass và audit ngoài hệ thống không?
- **Separation:** một người có thể tự tạo quyền, tự phê duyệt và tự xóa bằng chứng không?
- **Detection:** thao tác bất thường có tạo cảnh báo độc lập không?

### 3.3. Mô hình đường chiếm quyền

~~~mermaid
flowchart TD
    A["Password reuse / phishing / malware"]
    B["Lộ password hoặc session"]
    C{"MFA chống phishing có bảo vệ?"}
    D["Attacker bị chặn hoặc cần yếu tố khác"]
    E["Đăng nhập vào privileged identity"]
    F["Nhận quyền admin/JIT role"]
    G["Đọc dữ liệu / thay IAM / tạo credential"]
    H["Tắt log hoặc xóa bằng chứng"]
    I["Persistence qua role, key, token"]
    A --> B --> C
    C -- "Có" --> D
    C -- "Không hoặc bị bypass" --> E
    E --> F --> G --> H --> I
~~~

MFA chống phishing làm giảm nhiều nguy cơ từ password phishing, nhưng không loại bỏ endpoint compromise, session theft, recovery abuse hoặc quyền admin đã bị cấp sẵn. Do đó cần nhiều lớp kiểm soát.

## 4. Password hashing cho tài khoản đặc quyền

### 4.1. Mật khẩu admin vẫn cần password KDF chuyên dụng

Nếu hệ thống hỗ trợ password login, verifier của admin phải được tạo bằng password KDF phù hợp:

- **Argon2id:** thường là lựa chọn ưu tiên cho hệ thống mới khi thư viện và chính sách cho phép; điều chỉnh memory/time/parallelism theo benchmark.
- **scrypt:** memory-hard, phù hợp khi có implementation được bảo trì và profile được phê duyệt.
- **bcrypt:** có hệ sinh thái triển khai rộng; chú ý cost và giới hạn đầu vào theo byte, thường là 72 byte trong nhiều implementation.
- **PBKDF2-HMAC:** phù hợp trong môi trường cần tương thích hoặc yêu cầu tuân thủ; chọn PRF và iteration count theo policy hiện hành.

Không có một giá trị cost áp dụng cho mọi hệ thống. Hãy benchmark trên phần cứng production, giới hạn KDF concurrency và bảo vệ login khỏi DoS.

### 4.2. Salt riêng, không dùng chung salt cho nhóm admin

Mỗi credential cần salt ngẫu nhiên riêng từ CSPRNG. Không tạo salt bằng username, email, ngày sinh, tenant ID hoặc chuỗi cố định. Salt không cần bí mật và thường được lưu cùng encoded hash.

Hai quản trị viên dùng cùng password vẫn cần hai verifier độc lập với salt khác nhau. Không dùng một hash chung cho “nhóm admin” để tiết kiệm storage hoặc dễ đồng bộ.

### 4.3. Không lưu password có thể giải mã

Không lưu password admin bằng AES hoặc mã hóa đối xứng với mục đích “để khôi phục khi quên”. Nếu key bị lộ, toàn bộ password có thể được giải mã. Hãy cung cấp reset/recovery có xác minh danh tính và tạo verifier mới.

Password hash cũng không nên bị ghi vào log, ticket, dashboard hoặc telemetry. Full encoded hash có thể bị dùng để dò đoán offline nếu một hệ thống quan sát bị lộ.

### 4.4. Password admin nên độc nhất và khó đoán

Khuyến khích password dài, ngẫu nhiên và duy nhất cho từng dịch vụ quản trị; password manager dành cho tổ chức có thể hỗ trợ tạo/lưu an toàn. Không bắt người dùng tự nhớ nhiều chuỗi biến đổi ngắn, không dùng mẫu theo tên công ty hoặc mùa/năm.

Sàng lọc password mới khỏi danh sách password phổ biến/bị lộ khi phù hợp. Không áp đặt thay đổi password định kỳ tùy tiện nếu không có tín hiệu compromise hoặc yêu cầu cụ thể; việc thay đổi vô nghĩa có thể khiến người dùng chọn mẫu dễ đoán hơn. Khi có dấu hiệu lộ, reset/revoke cần được thực hiện theo incident response.

### 4.5. Nâng cấp hash của tài khoản admin

Nếu admin đang có bcrypt cost cũ hoặc profile legacy, có thể dùng **verify-then-rehash** sau khi password ứng viên xác minh thành công, tạo salt mới và hash bằng profile hiện hành. Không thể tạo Argon2id(password) chỉ từ hash cũ vì password hashing là một chiều.

Với tài khoản đặc quyền có profile quá yếu hoặc đã bị lộ, có thể yêu cầu reset bắt buộc thay vì tiếp tục cho legacy verifier hoạt động. Cập nhật credential bằng CAS/version để rehash không ghi đè password change chạy đồng thời. Khi đổi password hoặc xử lý compromise, đánh giá session revocation riêng; transparent rehash không tự động đồng nghĩa password đã đổi.

## 5. MFA chống phishing: lớp xác thực cần thiết cho privileged account

### 5.1. Ưu tiên phishing-resistant MFA

Với quyền quản trị, nên ưu tiên **FIDO2/WebAuthn security keys hoặc passkeys** được triển khai đúng RP ID/origin và chính sách user verification. Chúng ràng buộc phản hồi mật mã với website/service hợp lệ, giúp chống nhiều dạng phishing giả mạo domain.

Các lựa chọn có mức bảo đảm khác nhau:

| Yếu tố | Đặc điểm | Nhận xét với admin |
|---|---|---|
| **Hardware security key FIDO2** | Khóa riêng không rời thiết bị, challenge gắn origin | Lựa chọn mạnh cho admin; cấp ít nhất một khóa dự phòng theo policy |
| **Platform passkey** | Authenticator tích hợp thiết bị, có thể đồng bộ tùy hệ sinh thái | Phù hợp nếu device/account sync được quản lý và policy chấp nhận |
| **TOTP authenticator** | Mã ngắn theo thời gian | Tốt hơn password đơn yếu tố nhưng có thể bị phishing real-time |
| **Push approval** | Người dùng chấp nhận challenge trên thiết bị | Cần number matching/context, chống MFA fatigue; không tương đương FIDO |
| **SMS/voice OTP** | Mã gửi qua kênh viễn thông | Yếu hơn trước SIM swap/interception; không nên là yếu tố chính cho quyền cao |
| **Email code** | Mã qua mailbox | Phụ thuộc bảo vệ email, dễ tạo vòng recovery yếu |
| **Recovery code** | Mã dự phòng dùng một lần | Phải giữ bí mật, có giới hạn và audit khi sử dụng |

### 5.2. Hai security keys cho admin

Với người quản trị quan trọng, policy có thể yêu cầu ít nhất hai authenticator được đăng ký: một thiết bị chính và một dự phòng được cất giữ an toàn. Thiết bị dự phòng cần được kiểm kê, bảo vệ vật lý và thử định kỳ. Không để cả hai khóa trong cùng một túi/laptop dễ bị mất cùng lúc.

Không đăng ký khóa mới chỉ dựa trên một session yếu hoặc một email reset chưa được xác minh. Thay đổi authenticator là thao tác nhạy cảm, có thể cần reauthentication bằng yếu tố hiện có và approval/notification.

### 5.3. MFA không sửa được password storage yếu

MFA làm giảm khả năng password bị đoán hoặc phishing đơn lẻ đủ để truy cập. Nhưng nếu database hash bị lộ, đối thủ vẫn có thể crack password và tái sử dụng ở nơi khác; nếu token/session bị đánh cắp sau MFA, họ có thể bỏ qua challenge mới cho tới khi session bị revoke.

Vì vậy vẫn cần KDF mạnh, salt riêng, password độc nhất, token protection và session lifecycle.

## 6. Tách danh tính quản trị khỏi tài khoản hằng ngày

### 6.1. Hai identity cho hai mục đích

Một người có thể có:

- **Daily identity:** email, chat, tài liệu, browsing và công việc thông thường.
- **Privileged identity:** chỉ dùng cho console/admin tasks được phê duyệt.

Không dùng privileged identity để mở email, duyệt web tùy tiện, cài phần mềm hoặc làm công việc hằng ngày. Điều này giảm khả năng phishing/malware thông thường tiếp cận session có quyền cao.

### 6.2. Workstation quản trị chuyên dụng

Đối với môi trường nhạy cảm, dùng privileged access workstation hoặc thiết bị được quản lý với:

- OS và browser được cập nhật, EDR/endpoint protection.
- Disk encryption, screen lock và secure boot phù hợp.
- Hạn chế extension, local admin và phần mềm không cần thiết.
- Không lưu session/token trong profile dùng chung.
- Kiểm soát clipboard, file transfer và remote access theo policy.
- Phân vùng mạng/identity khi threat model yêu cầu.

Một thiết bị admin chuyên dụng không thay MFA hoặc least privilege; nó giảm exposure của session và credential.

### 6.3. Không đăng nhập admin bằng browser profile cá nhân

Browser profile cá nhân có thể có extension, password sync, session cookie và history từ nhiều dịch vụ. Dùng profile/thiết bị quản trị riêng giúp giảm việc chia sẻ credential giữa ngữ cảnh. Không export cookie hoặc copy token sang công cụ debug.

## 7. Least privilege, JIT và PAM

### 7.1. Least privilege

Chỉ cấp quyền cần thiết cho nhiệm vụ cụ thể. Một admin quản lý user không nhất thiết cần quyền đọc KMS keys; DBA không nhất thiết cần quyền thay đổi cloud IAM; người triển khai code không nhất thiết có quyền xóa backup.

Phân quyền theo:

- **Role:** chức năng công việc.
- **Resource scope:** project, tenant, database, environment.
- **Action:** read, write, approve, delete, grant.
- **Condition:** thiết bị, mạng, thời gian, risk context.
- **Separation of duties:** người yêu cầu, phê duyệt và thực thi có thể phải khác nhau.

### 7.2. Just-in-time (JIT) access

JIT cấp quyền cao trong thời gian ngắn khi có nhu cầu cụ thể:

1. Người dùng đăng nhập bằng identity đã được xác thực mạnh.
2. Chọn role/resource và nêu lý do/ticket.
3. Hệ thống kiểm tra policy, thiết bị và MFA.
4. Người có thẩm quyền phê duyệt nếu cần.
5. Role được cấp trong thời hạn giới hạn.
6. Hành động được audit; quyền tự hết hạn.
7. Phiên bị thu hồi khi kết thúc hoặc có tín hiệu rủi ro.

JIT giảm thời gian quyền admin tồn tại. Nhưng nếu quy trình approval chỉ là nút bấm tự động không kiểm tra context, nó không tạo thêm bảo đảm thực chất.

### 7.3. PAM và session brokering

Privileged Access Management có thể quản lý credential checkout, session proxy/recording, approval, password rotation và discovery tài khoản đặc quyền. Cần phân biệt:

- **Credential vault:** giữ và phát credential theo quyền.
- **Session broker/proxy:** trung gian kết nối và ghi lại phiên.
- **JIT/PIM:** cấp role tạm thời.
- **Approval workflow:** kiểm soát người yêu cầu/người duyệt.
- **Audit:** bằng chứng hành động và phiên.

PAM không tự đảm bảo an toàn nếu vault master key, admin role hoặc break-glass của chính PAM bị chiếm. Nó cũng không nên khiến nhiều người biết password chung.

## 8. Phân tách nhiệm vụ và kiểm soát thao tác nguy hiểm

Một tài khoản admin không nên tự làm mọi bước có thể ảnh hưởng tới toàn tổ chức.

| Tác vụ | Kiểm soát phù hợp |
|---|---|
| Tạo global administrator | Dual approval hoặc quy trình quản trị riêng |
| Thay policy MFA/password | Reauthentication, change review, audit |
| Tắt audit/EDR | Approval độc lập, cảnh báo ngoài hệ thống |
| Export dữ liệu hàng loạt | Justification, scope, approval và alert |
| Thay KMS key policy | Separation of duties, review, recovery plan |
| Xóa backup/snapshot | Dual control, retention lock/immutable backup |
| Thay CI/CD production secret | Approval, scoped identity, rotation |
| Impersonate customer | Reason code, time limit, session audit và thông báo phù hợp |

**Break-glass** là ngoại lệ được thiết kế trước, không phải lý do để bỏ dual control vĩnh viễn. Với thao tác khẩn cấp, có thể cho phép thực hiện nhanh nhưng phải tạo cảnh báo độc lập, ghi lý do, giới hạn scope và review sau sự kiện.

## 9. Bảo vệ phiên quản trị và token

### 9.1. MFA khi login chưa đủ

Sau khi hoàn tất MFA, session cookie hoặc refresh token có thể tồn tại lâu. Nếu token bị đánh cắp, attacker có thể dùng session đó mà không cần nhập password/MFA lần nữa.

Cần:

- Session lifetime phù hợp với mức quyền.
- Idle timeout và absolute lifetime.
- Secure, HttpOnly, SameSite cookies khi dùng browser cookie phù hợp.
- Token audience, issuer, scope và expiry giới hạn.
- Refresh token rotation/reuse detection nếu thiết kế hỗ trợ.
- Revoke session khi account disable, role removed, password reset hoặc incident.
- Không lưu bearer token trong local logs, URL hoặc analytics.
- Giám sát session từ thiết bị/vị trí bất thường theo privacy policy.

### 9.2. Step-up authentication

Yêu cầu xác thực lại trước thao tác nhạy cảm như:

- Thêm/xóa administrator.
- Thay MFA factor hoặc recovery method.
- Export dữ liệu quy mô lớn.
- Thay KMS/IAM/CI production permissions.
- Tắt logging/monitoring.
- Xóa backup hoặc rotate signing key.

Step-up nên dùng yếu tố mạnh phù hợp và có thời hạn ngắn; không chỉ kiểm tra session đã login từ nhiều giờ trước.

### 9.3. Ràng buộc hành động và context

Với thao tác có hậu quả lớn, UI/API có thể yêu cầu người dùng xác nhận resource, scope và action rõ ràng. Một bước “approve” mơ hồ dễ bị social engineering. Nên hiển thị chính xác đang cấp quyền gì, cho ai, trên môi trường nào, trong bao lâu.

## 10. Login policy và chống KDF denial-of-service

Tài khoản admin là mục tiêu của credential stuffing và brute force. Nhưng khóa tài khoản ngay sau vài lần sai có thể cho attacker tự gây denial-of-service đối với admin.

### 10.1. Phòng thủ nhiều lớp

- Rate limit theo account/identity, IP/network, device/risk signal và tenant.
- Backoff có kiểm soát, phát hiện password spraying và credential stuffing.
- MFA chống phishing, conditional access và thiết bị quản trị phù hợp.
- Alert cho nhiều lần login thất bại, MFA reset, thêm authenticator và role elevation.
- Không cho client chọn KDF algorithm/cost.
- Giới hạn KDF concurrency, queue và memory budget.
- Dùng response công khai phù hợp để giảm user enumeration.
- Quy trình hỗ trợ mở khóa có xác minh danh tính, không bypass MFA dễ dàng.

### 10.2. Lockout không được biến thành công cụ tấn công

Có thể dùng progressive delay, risk-based challenge và giới hạn theo nhiều chiều thay vì hard lockout vô thời hạn chỉ theo username. Nếu cần khóa account vì rủi ro, quy trình unlock phải có bằng chứng danh tính và audit.

### 10.3. KDF cost cao cũng tiêu tốn server

Argon2id/scrypt memory-hard làm tăng chi phí offline guessing nhưng mỗi lần verify cũng dùng tài nguyên server. Với privileged login, không được đặt cost vượt khả năng vận hành hoặc để dummy verification bị lạm dụng.

Benchmark trên phần cứng thật; bounded worker pool, bounded queue, deadline và backpressure. Khi quá tải, trả lỗi tạm thời/429/503 theo policy, **không bỏ password verification hoặc hạ cost của credential mới**.

## 11. Password change, reauthentication và rotation

Đổi password quản trị nên yêu cầu reauthentication hoặc step-up theo policy. Password mới phải độc nhất, không nằm trong danh sách bị lộ, được hash bằng profile hiện hành và salt riêng.

Nếu password cũ hoặc hash bị compromise:

1. Thu hồi hoặc hạn chế session/token theo threat model.
2. Xác minh danh tính qua kênh đáng tin cậy.
3. Đặt password mới bằng flow an toàn.
4. Kiểm tra MFA authenticator/recovery methods có bị thay trái phép không.
5. Kiểm tra role, API keys, SSH keys, cloud credentials và delegated access.
6. Audit hành động trong khoảng thời gian nghi ngờ.
7. Đánh giá password reuse ở các hệ thống liên quan theo quy trình bảo vệ quyền riêng tư.

**Không đồng nhất rotation của password người dùng với rotation của machine secret.** API key, service credential, SSH key, signing key và KMS key có vòng đời, phạm vi và cách revoke riêng.

## 12. Recovery và break-glass: không để khôi phục trở thành đường bypass

Tài khoản đặc quyền cần recovery vì người quản trị có thể mất thiết bị, security key, điện thoại hoặc quyền truy cập IdP. Nhưng nếu recovery yếu hơn đăng nhập thông thường, attacker sẽ nhắm vào helpdesk hoặc quy trình cấp lại authenticator.

### 12.1. Recovery phải có mức bảo đảm tương xứng với quyền

Một quy trình recovery tốt cần:

- Xác minh danh tính qua nguồn độc lập đã được tổ chức phê duyệt.
- Không dựa duy nhất vào mailbox hoặc số điện thoại có thể đang bị chiếm.
- Với quyền cao, yêu cầu **dual control** hoặc người phê duyệt thứ hai.
- Thu hồi session/token và authenticator cũ khi có bằng chứng mất/chiếm.
- Đăng ký authenticator mới bằng quy trình có kiểm soát.
- Gửi thông báo ngoài phiên cho các thay đổi quan trọng.
- Lưu audit event có actor, approver, scope, reason code và kết quả.
- Có thời gian chờ/step-up bổ sung khi rủi ro cao, nếu nghiệp vụ cho phép.

Không yêu cầu support đọc password cũ, gửi password mới qua email hoặc tắt MFA chỉ dựa vào câu trả lời câu hỏi bảo mật.

### 12.2. Recovery codes

Recovery code là secret có thể dùng để khôi phục quyền. Hãy tạo mã có entropy cao, chỉ hiển thị khi phát hành, giới hạn số lần và dùng một lần. Lưu verifier của code theo cách phù hợp; không ghi raw code vào log, ticket hoặc email.

Nếu recovery code được sinh ngẫu nhiên đủ mạnh, một verifier keyed/HMAC hoặc password-hash phù hợp có thể được chọn theo threat model và implementation. Không lưu plaintext trong DB chỉ vì “người dùng có thể quên”; cũng không coi mã ngắn, dễ đoán là an toàn chỉ vì dùng một lần.

### 12.3. Break-glass identity

Break-glass là danh tính khẩn cấp dùng khi IdP/SSO hoặc hệ thống cấp quyền bình thường không hoạt động. Nó phải được thiết kế **trước sự cố**:

- Có owner và mục đích rõ ràng.
- Số lượng rất ít, không dùng cho công việc thường ngày.
- Credential độc nhất, không dùng lại ở nơi khác.
- Có MFA mạnh nếu kiến trúc cho phép; thiết bị/secret dự phòng được giữ an toàn.
- Quyền được giới hạn trong phạm vi cần thiết, nhưng đủ để khôi phục hệ thống.
- Secret/thiết bị được lưu theo quy trình vật lý hoặc vault có dual control.
- Mọi lần sử dụng tạo alert độc lập và audit không thể bị account đó tự xóa.
- Có người chịu trách nhiệm review ngay sau mỗi lần sử dụng.
- Được kiểm thử định kỳ trong diễn tập có kiểm soát.

Không tạo một tài khoản admin không MFA, password dễ nhớ và không giám sát rồi gọi đó là break-glass. Nó sẽ trở thành backdoor lâu dài.

### 12.4. Break-glass không nên phụ thuộc hoàn toàn vào chính hệ thống đang lỗi

Nếu SSO/IdP là thành phần gặp sự cố, break-glass không thể chỉ đăng nhập qua cùng SSO đó. Tuy nhiên, một đường đăng nhập độc lập phải được bảo vệ bằng cơ chế khác được phê duyệt, có kiểm soát vật lý/dual control và alert. Độc lập không có nghĩa bỏ xác thực.

## 13. Service accounts và machine identities

### 13.1. Ưu tiên workload identity thay password con người

Dịch vụ nên xác thực bằng workload identity, service principal, certificate, managed identity hoặc cơ chế token ngắn hạn được nền tảng hỗ trợ. Tránh tạo một “admin user” với password dài hạn rồi nhúng vào source code hoặc environment của mọi worker.

Machine identity cần:

- Một owner là team hoặc service chịu trách nhiệm.
- Mục đích và resource scope rõ.
- Credential/token có lifetime ngắn nếu có thể.
- Cấp quyền tối thiểu theo operation.
- Rotation/renewal/revocation có tự động hóa và alert.
- Audit mọi lần cấp, đổi, revoke và sử dụng bất thường.
- Không chia sẻ giữa môi trường dev/staging/prod.
- Không dùng interactive login nếu service không cần tương tác.

### 13.2. Nếu buộc phải dùng API key hoặc client secret

- Sinh bằng CSPRNG, đủ entropy và gắn với một identity/service cụ thể.
- Lưu trong secret manager, không trong repository, image, ticket hoặc log.
- Giới hạn scope, audience, expiry và resource.
- Không dùng key admin toàn cục cho một tác vụ chỉ cần read-only.
- Có key ID để rotation và inventory; không dùng chính secret làm identifier.
- Hỗ trợ overlap có thời hạn khi chuyển key cũ sang key mới.
- Revoke ngay khi lộ; kiểm tra usage log sau thời điểm nghi ngờ.
- Không in secret trong startup diagnostics hoặc exception.

Không đưa API key vào URL query string. URL thường xuất hiện trong access logs, browser history, referrer và telemetry.

### 13.3. CI/CD và deployment identities

Pipeline có thể deploy code vào production nên thường là danh tính đặc quyền. Bảo vệ bằng:

- Federation/workload identity thay long-lived cloud key khi khả thi.
- Protected branches, signed artifacts và approval cho production.
- Environment-scoped secrets; không dùng chung token cho mọi repository.
- Runner được quản lý, cô lập job và hạn chế quyền host.
- Không cho pull request không tin cậy đọc production secrets.
- Audit ai khởi chạy pipeline, commit/artifact nào được deploy và approver.
- Rotation/revoke token khi runner hoặc repository bị compromise.

Một pipeline identity bị chiếm có thể cài mã độc trong ứng dụng, sau đó thu password ứng viên, token hoặc signing key từ runtime. Vì vậy CI/CD là một phần của threat model tài khoản đặc quyền.

## 14. Audit privileged actions mà không ghi credential

### 14.1. Event audit cần trả lời điều gì?

Một audit record hữu ích thường mô tả:

- **Who:** actor/identity đã được xác minh.
- **What:** action và resource type.
- **When:** thời điểm và nguồn thời gian.
- **Where:** service, environment, tenant/project hoặc network context phù hợp.
- **Why:** ticket/reason code hoặc approval reference khi cần.
- **Result:** success, denied, failed, partially completed.
- **Approval:** approver/approval workflow nếu có.
- **Session context:** session/correlation reference đã được thiết kế, không phải bearer token.

Ví dụ:

~~~json
{
  "event_code": "PRIVILEGED_ROLE_GRANTED",
  "actor_ref": "opaque-admin-reference",
  "target_ref": "opaque-user-reference",
  "role": "database_read_only",
  "scope": "project-alpha",
  "approval_ref": "change-4821",
  "duration_seconds": 1800,
  "result": "success",
  "correlation_id": "random-independent-id"
}
~~~

Các giá trị trên chỉ là dữ liệu minh họa. Không đưa password, full password hash, OTP, recovery code, API key, cookie hoặc raw access token vào audit record.

### 14.2. Audit log phải độc lập với quyền admin đang được audit

Nếu một global administrator có thể sửa/xóa mọi audit event cùng nơi họ quản lý, bằng chứng có thể bị xóa sau khi tài khoản bị chiếm. Với hệ thống nhạy cảm, gửi audit tới sink độc lập, append-only/immutable hoặc có kiểm soát chống sửa đổi; quyền quản trị audit tách khỏi quyền thao tác production.

Đồng bộ thời gian, chống mất event và kiểm tra pipeline cũng quan trọng. Audit log bị thiếu hoặc sai timestamp có thể làm điều tra không đáng tin cậy.

### 14.3. Những event nên theo dõi

- Admin login, failed login và step-up authentication.
- MFA/security key enrollment, removal và recovery.
- Role grant/revoke, JIT activation/expiry và approval.
- Thay đổi password policy/KDF profile hoặc identity provider.
- Tạo/xóa privileged account và service identity.
- Secret/key rotation, KMS policy changes và access denied.
- Data export, backup restore, snapshot share và bulk read.
- Disable logging/EDR/alerting, thay đổi retention.
- Break-glass use và post-incident review.
- Session revocation và refresh-token reuse detection.

### 14.4. Audit không phải operational log

Operational telemetry có thể aggregate và retention ngắn hơn. Audit có thể cần danh tính actor và bằng chứng lâu hơn. Không copy mọi audit field sang metric label hoặc dashboard rộng; áp dụng phân loại, quyền truy cập và retention riêng.

## 15. Onboarding, thay đổi vai trò và offboarding

### 15.1. Onboarding admin

Trước khi cấp quyền cao:

1. Xác nhận nhu cầu công việc và resource scope.
2. Có owner/manager phê duyệt.
3. Tạo identity quản trị riêng nếu policy yêu cầu.
4. Cấp thiết bị và authenticator đã được quản lý.
5. Đăng ký MFA chống phishing; thiết lập recovery dự phòng có kiểm soát.
6. Gán role theo least privilege/JIT.
7. Hướng dẫn dùng password manager, security key, session hygiene và báo cáo phishing.
8. Kiểm tra audit trail, alert và quy trình break-glass.
9. Xác nhận user biết cách báo mất thiết bị hoặc nghi ngờ compromise.

Không gửi mật khẩu tạm qua chat/email. Nếu có bootstrap credential, phải dùng cơ chế enrollment one-time, TTL ngắn và bắt buộc đổi/thiết lập trước khi cấp quyền thực.

### 15.2. Thay đổi công việc (mover)

Khi nhân viên chuyển team hoặc vai trò, rà soát role cũ và quyền mới. Không chỉ thêm quyền mới mà quên thu hồi quyền cũ. JIT/role assignment có expiry giúp giảm tích lũy quyền qua thời gian.

### 15.3. Offboarding

Khi người có quyền cao rời tổ chức hoặc mất quyền:

- Disable/revoke privileged identity theo quy trình.
- Thu hồi session, refresh token, API token và SSH/certificate credentials.
- Xóa role assignment, delegated access và emergency access không còn cần.
- Chuyển ownership của service identities, pipeline và key.
- Rotation các secret mà người đó có thể đã biết/chia sẻ nếu cần.
- Thu hồi thiết bị/keys và xóa dữ liệu công việc theo policy.
- Kiểm tra audit gần đây và các thay đổi chưa được review.
- Đảm bảo tài khoản break-glass còn owner và có thể dùng trong tình huống thật.

Không giả định disable email đồng nghĩa đã thu hồi mọi token/cloud role hoặc machine secret mà nhân viên từng truy cập.

## 16. Phát hiện và ứng phó khi privileged account bị compromise

### 16.1. Tín hiệu cảnh báo

- Login từ thiết bị/vị trí mới hoặc thời điểm bất thường.
- Nhiều failed logins/password spraying hoặc MFA fatigue.
- Thêm authenticator, thay recovery method hoặc tắt MFA.
- Role elevation, tạo admin mới hoặc cấp quyền rộng.
- Tạo API key/SSH key/service principal ngoài quy trình.
- Export dữ liệu lớn, đọc nhiều tenant hoặc thay đổi backup.
- Tắt audit, EDR, alerting hoặc thay log retention.
- Thay đổi CI/CD, artifact, deployment hoặc KMS policy.
- Token refresh từ nguồn lạ hoặc reuse token đã rotate.
- Break-glass account được dùng ngoài diễn tập/sự cố.

### 16.2. Các bước phản ứng

1. **Contain:** khóa hoặc hạn chế privileged identity bị nghi ngờ; revoke session/token và dừng JIT role nếu phù hợp.
2. **Preserve evidence:** bảo toàn audit ở sink độc lập, không để attacker xóa bằng quyền đã chiếm.
3. **Verify scope:** xác định actor, session, resource, role, key và khoảng thời gian.
4. **Rotate credentials:** password, API keys, SSH keys, certificates, signing/KMS secrets theo thứ tự phụ thuộc.
5. **Check persistence:** tìm admin mới, role binding, token, service principal, pipeline runner, scheduled task và backdoor.
6. **Recover safely:** xác minh danh tính, cấp lại authenticator và quyền theo dual control.
7. **Assess data exposure:** DB dump, backups, exports, password hashes, PII và secret trong logs.
8. **Review sessions:** thu hồi refresh/session token ở resource servers; kiểm tra JWT còn hiệu lực.
9. **Notify/comply:** phối hợp security, privacy, legal và chủ hệ thống theo mức ảnh hưởng.
10. **Harden and monitor:** kiểm tra lại MFA, JIT, KDF, endpoint, telemetry và alert sau khi khôi phục.

Không chỉ đổi password rồi coi sự cố đã kết thúc. Attacker có thể đã tạo credential khác hoặc lấy token có thời hạn dài.

### 16.3. Nếu password hash của admin bị lộ

Xác định scheme, salt, cost, profile version và liệu hash có phải hash nhanh/legacy. Hash KDF chậm làm tăng chi phí đoán, nhưng không bảo đảm password mạnh không bị crack. Cân nhắc reset bắt buộc, thu hồi session, MFA/passkey, password reuse và credential stuffing.

Rehash trong database hiện tại không xóa snapshot cũ mà attacker đã lấy. Nếu password đã bị đoán hoặc plaintext lộ, phải thay password và thu hồi các phiên liên quan; không chỉ tăng work factor.

### 16.4. Nếu session token bị lộ

Revoke refresh token/session family và đảm bảo resource server kiểm tra trạng thái thu hồi hoặc auth epoch theo kiến trúc. JWT tự xác minh có thể còn dùng tới expiry nếu API chỉ kiểm chữ ký và thời hạn. Đổi password không tự động làm JWT cũ mất hiệu lực trừ khi có cơ chế liên kết/revocation.

## 17. Ví dụ policy cho privileged access

Một policy khái niệm có thể mô tả các yêu cầu tối thiểu:

~~~yaml
privileged_access:
  identity:
    separate_from_daily_account: true
    named_human_identity: true
    shared_password_accounts: prohibited

  authentication:
    password_kdf_profiles:
      new_credentials: approved_current_profile
      legacy_credentials: verify_only_with_expiry
    unique_password_per_service: required
    phishing_resistant_mfa: required
    recovery_requires_dual_control: true

  authorization:
    default_role: none
    least_privilege: required
    just_in_time: preferred
    approval_for_global_admin: required
    privileged_session_max_age: policy_defined

  endpoint:
    managed_device_required: true
    privileged_browser_profile: separate
    endpoint_protection: required

  audit:
    privileged_actions: required
    independent_sink: required
    secrets_in_telemetry: prohibited

  emergency_access:
    break_glass_owner: required
    use_alerting: required
    post_use_review: required
~~~

Đây là **policy mẫu**, không phải cấu hình áp dụng trực tiếp cho mọi IdP/cloud. Tổ chức cần chọn đúng cách triển khai, exception và deadline. Các trường như session max age phải dựa trên risk/SLO; không có một giá trị cố định cho mọi admin.

## 18. Ví dụ luồng cấp quyền admin có step-up và JIT

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant I as Identity Provider
    participant P as Privilege Manager
    participant A as Approver
    participant R as Resource
    participant L as Audit Sink
    U->>I: Đăng nhập bằng identity quản trị
    I->>I: Phishing-resistant MFA + device policy
    I-->>U: Session giới hạn
    U->>P: Yêu cầu role + scope + reason
    P->>I: Kiểm tra session/step-up
    I-->>P: Auth context hợp lệ
    P->>A: Approval nếu policy yêu cầu
    A-->>P: Approve/deny
    P->>R: Cấp JIT role có expiry
    P->>L: Ghi role grant + approver + scope
    U->>R: Thực hiện thao tác
    R->>L: Ghi privileged action
    P->>R: Thu hồi khi hết hạn
    P->>L: Ghi role expiry/revoke
~~~

Sơ đồ minh họa trách nhiệm của các thành phần. Trong hệ thống thực, cần bảo đảm approval không thể bị giả mạo, session context được xác thực, resource enforce expiry và audit sink độc lập.

## 19. Case study: cloud administrator bị chiếm qua password reuse

Một tổ chức giả định có:

- Một global cloud administrator dùng email công việc và password cũng được dùng trên một dịch vụ bên ngoài.
- Database của dịch vụ bên ngoài bị lộ, password hash cũ dùng KDF yếu.
- Tài khoản cloud chỉ bật password + TOTP, không dùng security key.
- Admin dùng cùng browser profile cho email, tài liệu và cloud console.
- Quyền global admin tồn tại thường trực, không JIT.
- Refresh token có thời hạn dài; audit được lưu trong cùng account mà admin có thể sửa.
- Helpdesk có thể reset MFA sau khi xác minh qua email đơn giản.

### 19.1. Chuỗi tấn công

1. Attacker lấy hash từ dịch vụ bên ngoài và đoán được password reuse.
2. Attacker phishing real-time để lấy password và TOTP hoặc chiếm email.
3. Session cloud được tạo và giữ bằng refresh token.
4. Attacker dùng global role để tạo API key/service principal mới.
5. Tắt một số alert và thay đổi log retention.
6. Nếu helpdesk recovery yếu, attacker có thể duy trì quyền ngay cả sau khi password bị reset.

### 19.2. Những điểm kiểm soát đã thiếu

- Password không độc nhất và hash legacy yếu.
- MFA chưa chống phishing.
- Không tách danh tính và endpoint quản trị.
- Global privilege thường trực, không có JIT/approval.
- Session lifetime/revocation chưa phù hợp.
- Audit có thể bị actor bị audit sửa.
- Recovery dựa vào một kênh có thể bị chiếm.
- Không có inventory và rotation machine credentials.

### 19.3. Kế hoạch khắc phục

- Reset password duy nhất, KDF hiện hành và salt riêng cho các tài khoản bị ảnh hưởng.
- Thu hồi session/refresh token và kiểm tra các API keys/service principals mới.
- Enforce FIDO2/WebAuthn hoặc passkeys theo policy; quản lý recovery key dự phòng.
- Tách daily/admin identities và dùng managed privileged workstation.
- Chuyển global role sang JIT, scope hẹp và approval độc lập.
- Siết helpdesk recovery bằng dual control và audit.
- Gửi audit đến sink độc lập, cảnh báo thay đổi log/retention.
- Rotate machine credentials có thể đã bị truy cập.
- Rà soát dữ liệu, backup, key và pipeline trong khoảng thời gian compromise.
- Kiểm thử lại toàn bộ luồng login, step-up, recovery và revoke session.

### 19.4. Bài học

Một password KDF mạnh giảm nguy cơ cracking từ database dump nhưng không ngăn password reuse, phishing, token theft hoặc recovery abuse. **Privileged account cần bảo vệ cả credential, yếu tố xác thực, thiết bị, quyền, phiên và quy trình vận hành.**

## 20. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng sửa |
|---|---|---|
| Dùng một shared admin cho cả team | Không quy trách nhiệm, khó revoke riêng | Named identity và role riêng |
| Daily account có global admin | Phishing/browsing exposure lớn | Tách daily/admin identity |
| Password admin dùng lại | Một breach có thể mở nhiều hệ thống | Password độc nhất, password manager |
| Lưu password admin bằng AES để khôi phục | Key lộ làm lộ plaintext hàng loạt | Password KDF + recovery/reset |
| Dùng hash nhanh MD5/SHA-256 một vòng | Offline guessing rẻ | Argon2id/bcrypt/scrypt/PBKDF2 profile phù hợp |
| Dùng salt chung | Hash trùng và tối ưu đoán theo lô | Salt ngẫu nhiên riêng |
| MFA chỉ qua SMS cho quyền cao | Rủi ro SIM swap/interception | Phishing-resistant MFA |
| Chấp nhận push không context | MFA fatigue và approval nhầm | Number matching/context hoặc FIDO |
| Tài khoản admin không expiry | Quyền tồn tại lâu, blast radius lớn | JIT và periodic access review |
| Recovery chỉ dựa email | Email compromise có thể takeover admin | Independent verification + dual control |
| Break-glass không giám sát | Trở thành backdoor | Alert, vault, test, post-use review |
| Service account dùng password con người | Rotation và attribution yếu | Workload identity/scoped secret |
| API key admin nằm trong repo | Rò rỉ rộng và khó revoke | Secret manager, scope, expiry |
| Rehash khi quá tải bằng cost thấp | Dynamic downgrade | Tạm hoãn rehash nếu policy cho phép |
| Đổi password nhưng không revoke session | Token cũ có thể còn dùng | Auth epoch/session revocation |
| Chỉ audit login, không audit role grant | Bỏ lỡ privilege escalation | Audit mọi privileged action |
| Admin có thể xóa audit của chính mình | Mất bằng chứng | Independent append-only sink |
| Log raw token/hash để điều tra | Tạo kho credential mới | Event allowlist, opaque reference |
| Dùng hard lockout theo username | Attacker có thể tự khóa admin | Progressive throttling và recovery |
| Dùng một KDF worker pool không giới hạn | KDF DoS/OOM | Bounded concurrency/queue |
| Tắt MFA để xử lý sự cố nhanh | Tạo đường bypass | Break-glass độc lập, dual control |
| Offboard chỉ disable email | Token, role, API key còn hiệu lực | Revoke toàn bộ identity/session/secret |

## 21. Checklist bảo vệ privileged account

### 21.1. Identity và quyền

- [ ] Đã kiểm kê human, service, cloud, database, CI/CD, backup và break-glass identities.
- [ ] Có owner và business purpose cho từng privileged identity.
- [ ] Không dùng shared admin password cho nhiều người.
- [ ] Daily identity được tách khỏi privileged identity.
- [ ] Role theo least privilege, scope và action rõ.
- [ ] JIT/PIM/JEA được áp dụng khi phù hợp.
- [ ] Global admin và thao tác nguy hiểm có approval/dual control.
- [ ] Quyền được review định kỳ và tự hết hạn khi không còn cần.
- [ ] Offboarding thu hồi role, session, token và machine secret.

### 21.2. Password và MFA

- [ ] Password login dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt, salt riêng và cost benchmark.
- [ ] Không lưu password có thể giải mã hoặc hash nhanh một vòng.
- [ ] Password admin độc nhất, dài và được tạo/lưu bằng password manager.
- [ ] Password mới được kiểm tra với danh sách password phổ biến/bị lộ theo policy.
- [ ] Hash profile legacy có kế hoạch verify-then-rehash/reset và deadline.
- [ ] MFA chống phishing được yêu cầu cho quyền cao.
- [ ] Có authenticator dự phòng được quản lý an toàn.
- [ ] Recovery/MFA reset có xác minh độc lập và dual control.
- [ ] Không log password, full hash, OTP, recovery code, pepper hoặc token.

### 21.3. Endpoint, session và vận hành

- [ ] Admin dùng managed device/workstation và browser profile riêng.
- [ ] Session lifetime/idle timeout phù hợp với mức quyền.
- [ ] Reauthentication/step-up trước thao tác rủi ro cao.
- [ ] Refresh token rotation/reuse detection và session revocation hoạt động.
- [ ] KDF concurrency/queue có giới hạn để chống DoS.
- [ ] Service identities có scope, owner, expiry/rotation và audit.
- [ ] CI/CD identity được cô lập, approval và bảo vệ production secrets.
- [ ] Break-glass được giữ độc lập, giám sát và diễn tập.
- [ ] Audit sink độc lập, chống sửa/xóa và có alert cho hành động nguy hiểm.
- [ ] Có incident runbook cho password/hash/session/key compromise.

### 21.4. Kiểm thử và review

- [ ] Thử login bằng password giả, sai password và rate-limit boundary.
- [ ] Kiểm thử phishing-resistant MFA và recovery.
- [ ] Kiểm thử thêm/xóa authenticator và role elevation.
- [ ] Kiểm thử JIT expiry, approval, revoke và session invalidation.
- [ ] Kiểm thử break-glass khi IdP/SSO không khả dụng.
- [ ] Kiểm tra audit không chứa secret và không thể bị admin đơn lẻ xóa.
- [ ] Kiểm tra backup/restore và key/secret rotation.
- [ ] Diễn tập compromise của global admin hoặc service identity.
- [ ] Kiểm tra alert về bulk export, role grant, MFA reset và logging disabled.

## 22. Câu hỏi tự kiểm tra

1. Điều gì làm privileged account có blast radius lớn hơn tài khoản thông thường?
2. Những loại identity nào cần được xem là privileged dù không mang tên admin?
3. Vì sao machine identity cần owner, scope và rotation như human identity?
4. Password hashing bảo vệ admin credential trước nguy cơ nào?
5. Vì sao encryption có thể giải mã không phù hợp để lưu password đăng nhập?
6. Salt riêng và work factor đóng vai trò gì trong offline guessing?
7. Argon2id, bcrypt, scrypt và PBKDF2 có những tradeoff vận hành nào?
8. Vì sao admin nên dùng password độc nhất và password manager?
9. Tại sao phishing-resistant MFA tốt hơn OTP dễ bị phishing trong quyền cao?
10. Passkey/security key ràng buộc xác thực với origin như thế nào?
11. Vì sao nên đăng ký authenticator dự phòng nhưng phải quản lý recovery?
12. Tách daily identity và privileged identity giảm rủi ro nào?
13. Privileged access workstation cần những kiểm soát nào?
14. Least privilege khác JIT access như thế nào?
15. PAM, credential vault và session broker có vai trò khác nhau ra sao?
16. Vì sao người yêu cầu và người phê duyệt thao tác global admin có thể phải tách biệt?
17. Step-up authentication nên được yêu cầu trước những loại hành động nào?
18. Session cookie/refresh token bị lộ có thể vượt qua MFA mới như thế nào?
19. Vì sao đổi password không tự động thu hồi mọi JWT đã phát hành?
20. Lockout theo username có thể bị lạm dụng ra sao?
21. Vì sao KDF cost cao cần bounded concurrency và queue?
22. Break-glass cần độc lập với IdP đang lỗi nhưng vẫn phải giữ xác thực như thế nào?
23. Recovery của privileged account cần những bằng chứng/dual control nào?
24. Vì sao không dùng password con người cho service account hoặc CI/CD?
25. Audit sink độc lập bảo vệ bằng chứng trước admin bị chiếm như thế nào?
26. Khi password hash admin bị lộ, rehash có đủ không? Khi nào cần reset?
27. Khi refresh token bị lộ, cần revoke ở đâu để thực sự chặn sử dụng?
28. Những tín hiệu nào có thể cho thấy attacker đã tạo persistence sau khi chiếm admin?
29. Offboarding cần thu hồi những loại quyền và credential nào ngoài email?
30. Làm thế nào kiểm thử break-glass và recovery mà không tạo một backdoor thường trực?

**Ghi nhớ:** **Bảo vệ privileged account là bảo vệ toàn bộ đường đi từ danh tính đến quyền và phiên làm việc.** Hãy dùng password KDF chuyên dụng với salt riêng và cost phù hợp nếu có password login; yêu cầu MFA chống phishing; tách tài khoản quản trị và thiết bị; cấp quyền tối thiểu, ưu tiên JIT và approval; bảo vệ session/token; xây recovery và break-glass có dual control; quản lý machine identities; ghi audit độc lập nhưng không chứa secret. Khi có compromise, thu hồi session và credential, tìm persistence và đánh giá mọi tài nguyên mà tài khoản có thể đã truy cập.
