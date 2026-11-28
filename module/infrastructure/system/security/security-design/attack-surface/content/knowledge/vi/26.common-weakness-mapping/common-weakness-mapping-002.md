# Authentication weakness

Authentication weakness là điểm yếu trong cách hệ thống xác minh một người dùng, thiết bị, service hoặc workload đang yêu cầu truy cập. Điểm yếu có thể nằm ở việc chấp nhận credential không đủ mạnh, không kiểm tra đúng bằng chứng danh tính, cho phép thử mật khẩu không giới hạn, xử lý sai MFA, khôi phục tài khoản quá dễ, quản lý session không an toàn hoặc tin cậy token từ issuer/audience không phù hợp. Khi xác thực thất bại, attacker có thể truy cập bằng danh tính giả, chiếm tài khoản hợp lệ hoặc duy trì quyền truy cập sau khi credential đã bị thu hồi.

Authentication là một phần của attack surface vì mọi điểm vào có thể tạo hoặc tiếp tục một phiên truy cập đều phụ thuộc vào cơ chế xác minh danh tính. Các điểm vào đó gồm web login, mobile app, API, CLI, VPN, remote administration, identity provider, password reset, MFA enrollment, OAuth/OIDC callback, SAML assertion consumer, service-to-service endpoint và thiết bị quản trị. Một hệ thống có trang đăng nhập mạnh vẫn có thể bị chiếm qua endpoint recovery yếu, API cũ không yêu cầu authentication hoặc service account dùng secret lâu dài.

Cần phân biệt authentication với authorization. Authentication trả lời “caller là ai và bằng chứng có hợp lệ không”; authorization trả lời “caller đó được phép làm hành động nào trên tài nguyên nào”. Xác thực thành công không có nghĩa người dùng được phép đọc mọi tenant, gọi mọi API hoặc thực hiện mọi thao tác quản trị. Hai lớp cần được kiểm tra riêng và liên kết đúng với principal, session, token và resource.

Trong common weakness mapping, authentication weakness nên được ánh xạ từ biểu hiện kỹ thuật tới nguyên nhân, điểm vào, tác động, CWE hoặc nhóm kiểm soát liên quan. Ví dụ, chấp nhận danh tính mà không xác minh đầy đủ có thể liên quan CWE-287; thiếu bước xác thực ở một chức năng nhạy cảm có thể liên quan CWE-306; giới hạn thử xác thực không phù hợp có thể liên quan CWE-307; mật khẩu yếu có thể liên quan CWE-521; credential hardcoded có thể liên quan CWE-798; session không hết hạn đúng cách có thể liên quan CWE-613. Một lỗi thực tế có thể thuộc nhiều nhóm, vì vậy mã CWE hỗ trợ phân loại và trao đổi, không thay thế phân tích root cause.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích authentication weakness và phân biệt authentication với authorization.
- Lập inventory các điểm xác thực cho human, device, service và workload.
- Nhận diện lỗi mật khẩu, credential storage, MFA, recovery và account lifecycle.
- Phân tích credential stuffing, password spraying, brute force, phishing và session theft.
- Đánh giá session cookie, bearer token, refresh token, JWT và federation.
- Nhận diện missing authentication, weak authentication và authentication bypass.
- Ánh xạ biểu hiện sang CWE và nhóm kiểm soát phù hợp.
- Thiết kế authentication policy theo mức rủi ro và loại principal.
- Bảo vệ API, machine identity, service account và emergency access.
- Thiết lập logging, monitoring và detection cho hoạt động xác thực.
- Kiểm thử authentication bằng test identity và dữ liệu giả trong phạm vi được duyệt.
- Xử lý sự cố chiếm tài khoản, thu hồi session và cải thiện quy trình identity lifecycle.

## 1. Phạm vi của authentication

### 1.1. Authentication là gì?

Authentication là quá trình xác minh một principal dựa trên bằng chứng được hệ thống chấp nhận. Principal có thể là:

- Human user: nhân viên, khách hàng, quản trị viên, nhà cung cấp.
- Device: laptop, mobile device, appliance, IoT.
- Service/workload: microservice, job runner, serverless function, container.
- Automation identity: CI/CD runner, scheduled job, deployment agent.
- External organization: partner hoặc identity được liên kết qua federation.

Bằng chứng xác thực có thể thuộc một hoặc nhiều nhóm:

- **Knowledge factor:** điều người dùng biết, như password hoặc PIN.
- **Possession factor:** thứ người dùng sở hữu, như security key, authenticator device hoặc certificate.
- **Inherence factor:** đặc điểm sinh trắc học như vân tay hoặc khuôn mặt.
- **Workload/device identity:** certificate, hardware-backed key, attestation hoặc token được cấp cho workload.

Hai bằng chứng chỉ là MFA nếu chúng thuộc các yếu tố độc lập theo thiết kế. Hai password hoặc password và câu hỏi bí mật không tạo ra hai factor độc lập.

### 1.2. Authentication và authorization

| Khía cạnh | Authentication | Authorization |
|---|---|---|
| Câu hỏi | Ai đang gọi? | Được làm gì? |
| Đầu vào | Credential, certificate, token, assertion | Principal, action, resource, context |
| Kết quả | Principal/session đã xác minh hoặc từ chối | Allow, deny hoặc yêu cầu điều kiện bổ sung |
| Ví dụ | Xác minh password và security key | Cho phép user đọc hồ sơ của chính mình |
| Lỗi điển hình | Credential giả được chấp nhận | User hợp lệ truy cập object ngoài quyền |

Một API cần xác minh token trước khi sử dụng principal, sau đó kiểm tra permission và resource scope. Không dùng một cờ authenticated do client gửi làm bằng chứng xác thực.

### 1.3. Authentication surface

Inventory cần bao gồm:

- Login, logout và session renewal.
- Registration, invitation và account activation.
- Password change, reset và recovery.
- MFA enrollment, challenge, reset và removal.
- SSO, OIDC, OAuth và SAML endpoints.
- API key, personal access token và machine credential.
- SSH, VPN, bastion, remote desktop và admin console.
- Service account và workload identity.
- Device enrollment, certificate issuance và attestation.
- Support impersonation và emergency access.
- Legacy API, mobile deep link, CLI và alternate hostname.
- Login fallback khi identity provider hoặc MFA provider lỗi.

Một chức năng có thể không có giao diện nhưng vẫn là authentication entry point. Cần kiểm tra route, protocol, API và runtime behavior.

### 1.4. Trust boundary

Authentication thường xảy ra tại một hoặc nhiều trust boundary:

- Internet tới application.
- Browser/mobile tới API.
- Application tới identity provider.
- Gateway tới backend.
- Workload tới cloud control plane.
- Organization tới partner identity.
- Human operator tới management plane.
- Device tới enrollment service.

Mỗi boundary cần xác định issuer, trust anchor, credential type, validation rules, audience, expiry, revocation và fallback behavior.

## 2. Phân loại authentication weakness

### 2.1. Nhóm lỗi phổ biến

| Nhóm | Biểu hiện | Tác động có thể có |
|---|---|---|
| Missing authentication | Chức năng nhạy cảm không xác minh caller | Truy cập trái phép |
| Improper authentication | Xác minh identity không đầy đủ hoặc sai | Giả mạo danh tính |
| Weak password policy | Mật khẩu dễ đoán hoặc tái sử dụng | Account takeover |
| Credential exposure | Secret trong source, log, image hoặc URL | Credential compromise |
| Brute-force weakness | Không giới hạn thử hoặc không có detection | Đoán credential |
| MFA weakness | MFA dễ bị phishing, bypass hoặc fatigue | Vượt lớp xác thực |
| Recovery weakness | Reset account dựa trên bằng chứng yếu | Chiếm tài khoản |
| Session weakness | Session fixation, token theft, expiry sai | Chiếm phiên |
| Federation weakness | Sai issuer, audience, signature hoặc redirect | Token/assertion spoofing |
| Machine identity weakness | Shared key hoặc token dài hạn | Lateral movement |
| Lifecycle weakness | Account cũ vẫn active | Truy cập từ principal không còn hợp lệ |
| Fallback weakness | Khi provider lỗi thì bỏ xác thực | Fail-open |

### 2.2. Mã CWE tham khảo

| CWE | Chủ đề | Ví dụ liên quan |
|---|---|---|
| CWE-287 | Improper Authentication | Xác minh danh tính không đúng |
| CWE-306 | Missing Authentication for Critical Function | Chức năng nhạy cảm không yêu cầu xác thực |
| CWE-307 | Improper Restriction of Excessive Authentication Attempts | Cho phép thử xác thực quá nhiều |
| CWE-521 | Weak Password Requirements | Yêu cầu mật khẩu yếu |
| CWE-522 | Insufficiently Protected Credentials | Credential không được bảo vệ đủ |
| CWE-256 | Plaintext Storage of a Password | Lưu password dạng rõ |
| CWE-798 | Use of Hard-coded Credentials | Credential nhúng trong source/image |
| CWE-613 | Insufficient Session Expiration | Session tồn tại quá lâu |
| CWE-384 | Session Fixation | Session identifier không được thay đúng lúc |
| CWE-640 | Weak Password Recovery Mechanism for Forgotten Password | Recovery dễ bị lạm dụng |
| CWE-916 | Use of Password Hash With Insufficient Computational Effort | Password hash không đủ cost |

Ánh xạ CWE phụ thuộc vào bằng chứng và nguyên nhân thực tế. Ví dụ một endpoint thiếu xác thực có thể được mô tả bằng CWE-306; nếu vấn đề là logic xác minh danh tính không đúng trong nhiều luồng, CWE-287 có thể phù hợp hơn. Không gán mã chỉ dựa vào tên finding.

### 2.3. Mapping từ symptom tới root cause

| Symptom | Root cause cần kiểm tra | Evidence cần thu thập |
|---|---|---|
| Login không cần credential | Route thiếu auth middleware hoặc trust sai | Route config, request trace |
| Password spraying thành công | Rate control và MFA yếu | Auth logs, account policy |
| Reset password chiếm account | Recovery factor yếu | Reset flow, token lifecycle |
| Token dùng ở API khác | Audience không được kiểm tra | Token claims, verifier config |
| Logout nhưng token còn dùng | Revocation/expiry không phù hợp | Session store, token test |
| Admin session không yêu cầu MFA | Policy không áp dụng theo action | Policy decision, admin route |
| Service dùng shared secret | Identity provisioning yếu | Secret inventory, deployment config |
| Account nhân viên cũ còn hoạt động | Deprovisioning không đồng bộ | HR/IdP/app lifecycle logs |

## 3. Credential và password weakness

### 3.1. Password yếu hoặc dễ đoán

Password yếu có thể ngắn, phổ biến, dựa trên tên/tên công ty, mẫu bàn phím hoặc thông tin công khai. Password reuse làm một vụ lộ credential ở dịch vụ khác có thể ảnh hưởng tài khoản nội bộ.

Kiểm soát:

- Cho phép password dài và sử dụng password manager.
- Chặn password phổ biến và password đã biết bị lộ.
- Không yêu cầu thay password định kỳ vô lý nếu không có dấu hiệu compromise hoặc yêu cầu chính sách; ưu tiên thay khi có evidence.
- Không dùng thông tin cá nhân hoặc thông tin công khai làm gợi ý password.
- Hỗ trợ paste và autofill để người dùng dùng password manager.
- Không cắt ngắn password âm thầm.
- Giới hạn độ dài tối đa hợp lý và xử lý Unicode nhất quán.
- Áp chính sách riêng cho account đặc quyền và account khôi phục.

### 3.2. Password storage

Ứng dụng không được lưu password dạng rõ. Password cần được xử lý bằng password hashing chuyên dụng, có salt riêng cho mỗi credential và cost phù hợp với năng lực hệ thống.

Các lựa chọn thường dùng gồm Argon2id, scrypt hoặc bcrypt với cấu hình được đánh giá và cập nhật. PBKDF2 có thể được sử dụng trong môi trường cần tương thích hoặc theo yêu cầu chuẩn, với tham số phù hợp. Không dùng SHA-256 đơn thuần hoặc hash nhanh chung cho password.

Nếu hệ thống dùng pepper, cần lưu pepper ngoài database trong secret/key manager và có quy trình rotation/recovery. Khi người dùng đăng nhập thành công bằng hash cũ, có thể rehash theo tham số mới nếu chính sách cho phép.

### 3.3. Hardcoded credential

Credential có thể bị nhúng trong:

- Source code và git history.
- Mobile application bundle.
- JavaScript/browser bundle.
- Container image và VM image.
- IaC, Helm values và deployment manifest.
- CI/CD variable hoặc build log.
- Test fixture và sample config.
- Firmware hoặc appliance image.

Xóa secret khỏi file hiện tại không thu hồi secret đã được commit hoặc đóng gói. Khi phát hiện, cần revoke/rotate, tìm nơi credential đã được sử dụng và rebuild artifact phù hợp.

### 3.4. Credential transmission

Không gửi password, API key hoặc bearer token qua query string. URL có thể xuất hiện trong browser history, proxy log, referrer hoặc analytics. Dùng HTTPS, request body/header phù hợp và redaction ở logging layer. Không ghi raw Authorization header, cookie hoặc reset token.

### 3.5. API key và personal access token

- Mỗi key có owner, purpose, scope và expiry.
- Tách key theo application và environment.
- Dùng token ngắn hạn hoặc workload identity khi có thể.
- Có khả năng revoke mà không ảnh hưởng unrelated integration.
- Không cấp admin scope cho use case chỉ cần read.
- Theo dõi key creation, last use và unusual source.
- Không coi API key tĩnh là MFA.
- Không nhúng secret vào client-side application.

## 4. Brute force, password spraying và credential stuffing

### 4.1. Phân biệt

- **Brute force:** thử nhiều password cho một account hoặc một tập account.
- **Password spraying:** thử một số password phổ biến trên nhiều account để tránh lockout theo account.
- **Credential stuffing:** dùng username/password đã lộ từ dịch vụ khác.
- **Enumeration:** tìm account tồn tại qua response, timing hoặc hành vi reset.
- **MFA fatigue:** gửi nhiều challenge để người dùng chấp thuận do mệt mỏi hoặc nhầm lẫn.

### 4.2. Giới hạn thử xác thực

Không dựa vào một ngưỡng lockout cố định duy nhất. Có thể kết hợp:

- Rate limit theo account, source, device và risk signal.
- Progressive delay hoặc challenge bổ sung.
- Detection theo nhiều account và nhiều IP.
- Adaptive risk controls.
- Credential breach screening.
- Phishing-resistant MFA cho tài khoản nhạy cảm.
- Alert khi có pattern password spraying.
- Temporary restriction có recovery path an toàn.

IP-only rate limiting dễ bị phân tán qua proxy; account-only lockout có thể bị lạm dụng để gây denial of service. Cần nhiều tín hiệu và có cơ chế bảo vệ availability.

### 4.3. Account enumeration

Login và recovery nên tránh tiết lộ account tồn tại qua message khác nhau. Ví dụ response tổng quát có thể thông báo yêu cầu đã được nhận mà không xác nhận địa chỉ email có đăng ký hay không. Timing và status code cũng cần được xem xét.

Không được hy sinh khả năng hỗ trợ người dùng hợp lệ; cung cấp thông báo riêng sau khi user đã chứng minh quyền kiểm soát mailbox hoặc kênh recovery.

### 4.4. Detection

Theo dõi:

- Nhiều account bị thử từ cùng source.
- Một account bị thử từ nhiều source.
- Nhiều lần login thất bại theo pattern.
- Login thành công ngay sau chuỗi thất bại.
- Credential stuffing từ nguồn threat intelligence.
- User-agent/device mới và bất thường.
- Login bất thường tiếp theo là export hoặc đổi MFA.

## 5. Multi-factor authentication

### 5.1. Mục tiêu của MFA

MFA giảm rủi ro khi một factor bị lộ. Mức bảo vệ phụ thuộc loại factor, cách challenge được ràng buộc với phiên và khả năng chống phishing.

### 5.2. Phân biệt phương thức

| Phương thức | Đặc điểm | Lưu ý |
|---|---|---|
| SMS OTP | Mã qua mạng di động | Rủi ro SIM swap, interception và phishing |
| Email OTP | Mã qua mailbox | Mailbox có thể là cùng điểm yếu với recovery |
| TOTP | Mã từ authenticator | Có thể bị phishing theo thời gian thực |
| Push approval | Challenge trên thiết bị | Cần number matching và chống fatigue |
| Hardware security key | Khóa vật lý | Có thể chống phishing khi dùng đúng WebAuthn/FIDO |
| Passkey | Public-key credential gắn với origin | Có khả năng chống phishing theo giao thức |
| Client certificate | Certificate gắn với device/workload | Cần quản lý issuance và revocation |

Không nên gọi mọi phương thức là có mức chống phishing tương đương. Với tài khoản đặc quyền, ưu tiên phương thức phishing-resistant như FIDO2/WebAuthn hoặc passkey được triển khai đúng.

### 5.3. MFA enrollment

- Yêu cầu user xác thực bằng factor hiện có trước khi thêm factor mới.
- Gửi notification khi factor được thêm hoặc xóa.
- Không cho recovery channel yếu tự động thay factor mạnh.
- Cho phép đăng ký nhiều phương thức dự phòng theo policy.
- Lưu recovery code an toàn và chỉ hiển thị một lần.
- Có quy trình xác minh khi mất thiết bị.
- Ghi audit actor, device, timestamp và outcome.

### 5.4. MFA reset

MFA reset là thao tác nhạy cảm vì có thể loại bỏ factor bảo vệ. Yêu cầu bằng chứng mạnh, approval theo risk và thông báo qua kênh độc lập. Support agent không nên được reset MFA chỉ dựa vào thông tin dễ tìm như ngày sinh hoặc câu hỏi bí mật.

### 5.5. MFA fatigue và push abuse

- Dùng number matching hoặc challenge context.
- Hiển thị rõ ứng dụng, hành động và vị trí khi có thể.
- Giới hạn số push challenge.
- Phát hiện nhiều challenge bị từ chối.
- Có nút báo cáo request không mong muốn.
- Không tự động approve.
- Dùng phishing-resistant factor cho admin và high-risk access.

## 6. Account registration, activation và lifecycle

### 6.1. Registration

Kiểm tra email/phone verification, invitation token, duplicate identity, account linking và default role. Không cho client tự chọn role hoặc tenant privilege. Token activation cần entropy cao, one-time use và expiry.

### 6.2. Account linking

Khi liên kết local account với SSO/social identity, xác minh cả hai danh tính. Không tự liên kết chỉ vì email claim chưa được xác minh hoặc vì hai provider trả cùng chuỗi email. Xem xét issuer, subject và email_verified claim theo protocol.

### 6.3. Deprovisioning

Khi nhân sự hoặc partner rời tổ chức:

- Disable identity tại source of truth.
- Revoke active sessions và refresh tokens.
- Thu hồi API key, certificate và personal access token.
- Xóa hoặc chuyển ownership của service account.
- Kiểm tra local account và legacy application.
- Thu hồi group membership và federation assignment.
- Giữ audit theo retention policy.
- Xác minh propagation tới downstream systems.

Chỉ disable account ở IdP có thể chưa chấm dứt session/token đã phát hành ở ứng dụng nếu ứng dụng không có expiry hoặc revocation phù hợp.

## 7. Password recovery và account recovery

### 7.1. Recovery là authentication path

Password reset, MFA reset, account unlock và helpdesk verification đều là đường xác thực. Kẻ tấn công thường tìm cách đi qua recovery khi login chính đã được bảo vệ tốt.

### 7.2. Reset token

Reset token cần:

- Được tạo bằng secure random generator.
- Gắn với một account và một mục đích.
- Có thời hạn ngắn.
- Dùng một lần.
- Được lưu dưới dạng hash hoặc bảo vệ tương đương.
- Không xuất hiện trong log hoặc analytics.
- Bị vô hiệu hóa sau khi sử dụng hoặc khi có reset mới.
- Không chứa account identifier nhạy cảm nếu có thể tránh.

Sau reset, cân nhắc revoke session và refresh token, đặc biệt nếu có dấu hiệu compromise.

### 7.3. Recovery channel

Email, SMS, phone support và recovery code đều có risk riêng. Không dùng cùng một mailbox bị chiếm làm yếu tố duy nhất để phục hồi một account quan trọng. Với tài khoản đặc quyền, yêu cầu xác minh độc lập hoặc dual control.

### 7.4. Helpdesk recovery

- Quy trình xác minh danh tính rõ ràng.
- Không dựa trên câu hỏi bí mật dễ đoán.
- Không tiết lộ thông tin account cho người chưa xác minh.
- Ghi ticket, agent, approver và evidence reference.
- Thông báo cho user qua kênh đã đăng ký.
- Giới hạn thời gian và quyền của recovery session.
- Review hành vi agent và reset bất thường.

### 7.5. Account enumeration trong recovery

Response cho email chưa đăng ký và đã đăng ký nên tránh tiết lộ khác biệt. Không gửi reset link tới địa chỉ do caller tự nhập mà không có liên kết đã xác minh. Rate limit và abuse monitoring cần áp dụng theo account, source và destination.

## 8. Session management

### 8.1. Session là bằng chứng truy cập đang tiếp diễn

Sau authentication, ứng dụng thường tạo session cookie hoặc token. Nếu session bị đánh cắp, attacker có thể truy cập mà không cần biết password. Vì vậy, bảo vệ session là phần tiếp nối của authentication.

### 8.2. Session identifier

- Sinh bằng secure random generator.
- Không dùng user ID hoặc timestamp làm session ID.
- Thay session ID sau login và privilege change.
- Không nhận session ID từ URL.
- Không ghi session ID vào log.
- Hủy session phía server khi logout hoặc revoke.
- Không cho session cũ tiếp tục sau account recovery nếu policy yêu cầu revoke.

### 8.3. Cookie controls

Với web session cookie, xem xét:

- Secure để chỉ gửi qua HTTPS.
- HttpOnly để hạn chế JavaScript đọc cookie.
- SameSite phù hợp với luồng ứng dụng.
- Path và Domain hẹp.
- Không đặt cookie domain quá rộng nếu không cần.
- Expiry và server-side session lifetime.
- CSRF protection cho state-changing request.

Cookie flags giảm một số nguy cơ nhưng không thay authorization, XSS prevention hoặc CSRF design.

### 8.4. Session timeout

Phân biệt:

- Idle timeout: hết hạn sau thời gian không hoạt động.
- Absolute timeout: hết hạn sau tổng thời gian tối đa.
- Re-authentication: yêu cầu xác minh lại trước action nhạy cảm.
- Token expiry: thời điểm token không còn hợp lệ.
- Refresh token lifetime: thời gian có thể xin access token mới.

Chọn thời hạn theo risk và usability. Admin session cần giới hạn chặt hơn session đọc nội dung thông thường.

### 8.5. Session fixation và rotation

Sau login, session identifier phải được rotate để attacker không thể ép user sử dụng session ID mà attacker đã biết. Cũng nên rotate khi nâng privilege hoặc chuyển từ anonymous sang authenticated state.

### 8.6. Concurrent sessions và device binding

Có thể cho user xem và revoke session theo device. Device binding cần cân nhắc khả năng mất thiết bị, đổi IP và roaming. Không dùng IP đơn lẻ làm định danh session. Với high-risk action, yêu cầu step-up thay vì dựa hoàn toàn vào device continuity.

## 9. Token, JWT và API authentication

### 9.1. Bearer token

Bearer token cho phép người nắm giữ sử dụng token. Vì vậy, bảo vệ token quan trọng tương đương credential. Không đưa token vào URL, log, screenshot hoặc client storage không phù hợp.

### 9.2. JWT validation

Resource server cần kiểm tra:

- Signature bằng key/algorithm được cấu hình.
- Issuer chính xác.
- Audience phù hợp service.
- Expiry và not-before.
- Subject/client identity.
- Scope/role theo policy.
- Token type và intended use.
- Key rotation và trusted key source.

Không chấp nhận thuật toán none, algorithm không được cho phép hoặc key được chọn từ nguồn do attacker kiểm soát. Không chỉ decode JWT rồi tin claims.

### 9.3. Access token và refresh token

Access token thường có lifetime ngắn hơn. Refresh token có thể tạo access token mới nên cần bảo vệ mạnh, rotation/reuse detection khi nền tảng hỗ trợ, và revocation khi account compromise. Không cấp refresh token cho client hoặc flow không cần.

### 9.4. API key

API key phù hợp với một số integration nhưng thường không chứng minh user identity và không tự mang MFA. Gắn key với principal/service, scope, environment, expiry, quota và owner. Có quy trình rotate/revoke và theo dõi last use.

### 9.5. Client authentication

Với OAuth client, dùng phương thức phù hợp như private_key_jwt hoặc mTLS khi được hỗ trợ cho confidential client. Tránh nhúng client secret vào public client như browser/mobile app vì secret có thể bị trích xuất.

## 10. Federation và Single Sign-On

### 10.1. OpenID Connect

OIDC cung cấp identity layer trên OAuth 2.0. Client cần xác minh ID token theo issuer, audience, signature, nonce và thời hạn. Với Authorization Code Flow, dùng PKCE cho public client và redirect URI exact matching. Không tin access token như ID token hoặc ngược lại.

### 10.2. SAML

SAML assertion cần kiểm tra signature, issuer, audience, recipient, destination, time condition, subject confirmation và replay. Không chấp nhận assertion ngoài recipient hoặc không đúng service provider. Xử lý XML signature và canonicalization bằng thư viện chuẩn đã được kiểm chứng.

### 10.3. Federation trust

- Allowlist issuer và signing keys.
- Kiểm tra issuer/audience và tenant.
- Quản lý key rollover.
- Hạn chế redirect URI/ACS endpoint.
- Bảo vệ state và nonce.
- Chống replay.
- Đồng bộ account lifecycle.
- Review group/role mapping.
- Không tự động map mọi external group thành admin.

### 10.4. SSO không giải quyết mọi vấn đề

SSO giảm số password nhưng vẫn cần bảo vệ IdP, recovery, MFA, token, local fallback và downstream session. Nếu IdP bị compromise hoặc application chấp nhận assertion sai, nhiều service có thể bị ảnh hưởng.

## 11. Authentication cho service và workload

### 11.1. Human identity và workload identity

Không dùng tài khoản nhân viên để chạy service hoặc dùng service account chung cho mọi workload. Workload identity cần gắn với service cụ thể, owner, environment, audience và permission.

### 11.2. Workload authentication

Có thể dùng:

- mTLS với certificate riêng.
- OIDC workload identity federation.
- Short-lived signed token.
- Cloud managed identity.
- Hardware-backed key hoặc attestation khi phù hợp.

### 11.3. Service credential lifecycle

- Không hardcode secret trong image.
- Không chia sẻ key giữa dev/staging/prod.
- Cấp quyền tối thiểu.
- Token audience chỉ tới callee dự kiến.
- Rotate và revoke khi workload thay đổi.
- Ghi owner và purpose.
- Monitor source workload và behavior.
- Xóa identity khi workload decommission.

### 11.4. Authentication không thay authorization

mTLS chứng minh peer identity ở mức kết nối. Service đích vẫn cần kiểm tra action, resource, tenant và delegation. Một certificate hợp lệ không nên mở mọi API.

## 12. Device authentication và device trust

### 12.1. Device identity

Thiết bị có thể xác thực qua certificate, managed device identity hoặc hardware-backed key. Không dùng serial number hoặc MAC address như secret. Enrollment cần xác minh ownership và trạng thái thiết bị.

### 12.2. Device posture

Có thể đánh giá:

- OS và patch level.
- Disk encryption.
- EDR/endpoint protection.
- Secure boot hoặc hardware attestation.
- Screen lock và device management.
- Jailbreak/root status theo policy.

Device posture là context hỗ trợ quyết định, không tự động thay user authentication.

### 12.3. Device lifecycle

Khi thiết bị mất, bị bán hoặc decommission:

- Revoke certificate và device token.
- Xóa device registration.
- Revoke sessions.
- Remote wipe nếu được phép.
- Xác minh key không còn được dùng.
- Ghi audit và owner.

## 13. Authentication fallback và fail-safe

### 13.1. Identity provider outage

Nếu IdP không khả dụng, ứng dụng có thể gặp áp lực mở local login hoặc bỏ qua MFA. Đây là rủi ro lớn. Fallback phải được thiết kế trước, giới hạn principal, action, thời gian và audit.

### 13.2. Fail-open và fail-closed

- Với chức năng nhạy cảm, policy hoặc identity verification không xác định thường cần fail-closed.
- Với chức năng ít rủi ro, có thể có fallback hạn chế đã được đánh giá.
- Không để timeout của MFA biến thành allow.
- Không tự động chuyển sang anonymous hoặc default account.
- Break-glass phải là workflow riêng, có owner, expiry và audit.

### 13.3. Fallback account

Nếu có local emergency account:

- Không dùng chung cho vận hành thường ngày.
- Credential riêng và được lưu an toàn.
- Chỉ bật khi điều kiện được định nghĩa.
- Có dual control hoặc approval phù hợp.
- Alert khi sử dụng.
- Rotate/revoke sau khi dùng.
- Kiểm thử định kỳ mà không mở rộng quyền.

## 14. Logging, monitoring và detection

### 14.1. Authentication events

Ghi các sự kiện:

- Login success/failure.
- MFA challenge/approval/denial.
- Password reset/change.
- Recovery request/completion.
- Account activation/disable.
- Session creation/revocation.
- Token issue/refresh/revoke.
- Federation assertion validation result.
- API key/certificate create/rotate/revoke.
- Privilege step-up.
- Break-glass activation.

### 14.2. Log fields

- Timestamp đồng bộ.
- Principal/account ID đã chuẩn hóa.
- Authentication method và assurance level.
- Source IP/network metadata.
- Device/workload identity.
- Application/client ID.
- Issuer/audience hoặc key ID reference.
- Outcome và reason code.
- Session/request/correlation ID.
- Risk signal và policy decision.
- MFA factor type, không ghi OTP/secret.
- Recovery ticket/approval reference.

Không ghi password, OTP, raw token, private key, recovery code hoặc session cookie.

### 14.3. Detection signals

| Tín hiệu | Điều cần điều tra |
|---|---|
| Nhiều account fail từ một nguồn | Password spraying |
| Một account fail từ nhiều nguồn | Distributed brute force |
| Login success sau chuỗi fail | Credential compromise |
| MFA push bất thường | MFA fatigue |
| MFA factor vừa bị reset trước login mới | Recovery abuse |
| Login từ device/workload mới | Identity misuse |
| Token audience mismatch | Token substitution/config error |
| Session dùng sau logout/revoke | Revocation weakness |
| Account inactive nhưng login thành công | Lifecycle gap |
| Service identity từ runtime lạ | Workload credential compromise |
| Local fallback được dùng bất thường | IdP outage abuse |

### 14.4. Correlation

Một chuỗi đáng điều tra có thể gồm password reset, MFA reset, login từ thiết bị mới, tạo API key, rồi thực hiện export dữ liệu. Không kết luận compromise từ một event đơn lẻ; kết hợp context, user confirmation và evidence khác.

## 15. Common weakness mapping và risk prioritization

### 15.1. Mapping workflow

Với mỗi finding:

1. Ghi biểu hiện quan sát được, endpoint và principal.
2. Xác định authentication mechanism đang được dùng.
3. Xác định expected behavior từ policy hoặc design.
4. Tái hiện bằng test identity trong môi trường được phép.
5. Xác định root cause: code, configuration, protocol, lifecycle hoặc operation.
6. Map CWE phù hợp.
7. Ghi impact, precondition, affected asset và trust boundary.
8. Xác định remediation và regression test.
9. Gắn owner, severity, due date và evidence.

### 15.2. Ví dụ mapping

| Finding | CWE tham khảo | Root cause | Remediation chính |
|---|---|---|---|
| Admin endpoint không yêu cầu login | CWE-306 | Missing authentication middleware | Enforce authentication và authorization ở server |
| Login chấp nhận identity không xác minh | CWE-287 | Validation logic sai | Xác minh credential/assertion đầy đủ |
| Không giới hạn attempt | CWE-307 | Abuse control thiếu | Rate controls và detection |
| Password policy quá yếu | CWE-521 | Password requirements không phù hợp | Blocklist, length, MFA |
| Secret hardcoded trong app | CWE-798 | Secret management yếu | Revoke, rotate, runtime secret |
| Password lưu dạng rõ | CWE-256 | Storage design sai | Salted password hashing |
| Session không hết hạn | CWE-613 | Lifecycle/expiry thiếu | Idle/absolute timeout và revoke |
| Session ID không rotate sau login | CWE-384 | Session fixation | Regenerate session identifier |
| Recovery dựa trên câu hỏi dễ đoán | CWE-640 | Recovery assurance yếu | Strong recovery proof và audit |

### 15.3. Severity

Đánh giá dựa trên:

- Mức nhạy cảm của account/data.
- Khả năng truy cập từ Internet hoặc network rộng.
- Có MFA hay không.
- Quyền của principal sau authentication.
- Có thể chiếm admin/service identity không.
- Có thể vượt tenant hoặc trust boundary không.
- Khả năng phát hiện và thu hồi.
- Số asset/tenant chịu ảnh hưởng.

Một lỗi login trên trang public ít quyền có thể khác đáng kể lỗi recovery của platform administrator. Severity cần xét impact và exploitability thực tế.

## 16. Secure authentication design

### 16.1. Policy theo loại principal

| Principal | Kiểm soát thường cần |
|---|---|
| Customer user | Password/passkey, MFA theo risk, secure recovery |
| Employee | SSO, MFA, device policy, session controls |
| Administrator | Phishing-resistant MFA, step-up, PAM/JIT |
| Support agent | SSO, MFA, ticket context, impersonation audit |
| Service/workload | Workload identity, mTLS/token ngắn hạn |
| CI/CD identity | Federation, protected environment, scope hẹp |
| Emergency identity | Credential riêng, dual control, expiry, alert |
| Device | Certificate/enrollment, revocation, posture |

### 16.2. Authentication flow mẫu

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as Identity Provider
    participant P as Policy Engine
    U->>A: Request protected resource
    A->>I: Start authentication
    I-->>U: Credential and MFA challenge
    U->>I: Authentication proof
    I-->>A: Signed identity result
    A->>A: Validate issuer, audience, signature, expiry
    A->>P: Evaluate principal, action, resource, context
    P-->>A: Allow or deny
    A-->>U: Protected response or denial
    A->>A: Record security audit event
~~~

### 16.3. Login pseudocode

~~~text
function authenticate(request):
    validateRequestShape(request)

    account = lookupAccount(normalizeIdentifier(request.identifier))
    if account is missing:
        performComparablePasswordWork()
        recordAuthFailure(reason = "invalid_credentials")
        return genericFailure()

    if account.isDisabled or account.isLockedByPolicy:
        recordAuthFailure(reason = "account_unavailable")
        return genericFailure()

    if not verifyPassword(request.password, account.passwordHash):
        updateRiskAndAttemptCounters(account, request.context)
        recordAuthFailure(reason = "invalid_credentials")
        return genericFailure()

    if requiresMFA(account, request.context):
        result = verifyMFAChallenge(account, request.challenge)
        if not result.valid:
            recordAuthFailure(reason = "mfa_failed")
            return genericFailure()

    session = createFreshSession(account)
    recordAuthSuccess(account, session.idReference)
    return successWithoutExposingSecrets(session)
~~~

Đây là pseudocode minh họa. Implementation cần xử lý concurrency, timing, lockout abuse, password hashing, CSRF, session storage, MFA replay, recovery và error handling. Không trả thông tin khác nhau làm lộ account tồn tại.

### 16.4. Example policy

~~~yaml
authentication_policy:
  principal_type: workforce_admin
  entry_points:
    - admin_web
    - admin_api
  identity:
    issuer: approved_workforce_idp
    audience: platform_admin
    mfa:
      required: true
      phishing_resistant: preferred
  session:
    idle_timeout_minutes: 15
    absolute_timeout_minutes: 60
    rotate_after_authentication: true
    revoke_on_password_reset: true
  recovery:
    require_independent_verification: true
    approval_for_mfa_reset: true
  abuse_protection:
    rate_limit: enabled
    account_enumeration_resistant: true
    risk_detection: enabled
  authorization:
    enforced_server_side: true
    default: deny
  audit:
    success_and_failure: true
    secret_redaction: required
~~~

Các field là metadata minh họa, không phải schema tiêu chuẩn của một identity provider. Cần ánh xạ vào IdP, application session manager, API gateway, policy engine và SIEM thực tế.

## 17. Kiểm thử authentication an toàn

Kiểm thử phải dùng test account, test device, synthetic data và môi trường được phê duyệt. Không thử password spraying, credential stuffing hoặc MFA fatigue trên tài khoản thật.

### 17.1. Authentication coverage

- Mọi route nhạy cảm đều yêu cầu authentication.
- Legacy API và alternate host không bỏ qua auth.
- Method, path rewrite và version đều áp dụng policy.
- Direct backend không chấp nhận identity giả.
- API và UI có hành vi xác minh nhất quán.
- Anonymous và invalid credential bị từ chối.

### 17.2. Password và abuse tests

- Password phổ biến/test weak bị chặn theo policy.
- Password hash được lưu đúng cơ chế.
- Rate limit hoạt động theo account và source.
- Error response không tiết lộ account tồn tại.
- Login success không xảy ra sau credential invalid.
- Không log password hoặc raw credential.

### 17.3. MFA tests

- Action yêu cầu MFA không thể bỏ qua bằng alternate route.
- Factor bị revoke không còn hợp lệ.
- Challenge hết hạn hoặc dùng lại bị từ chối.
- Push challenge không tự động approve.
- MFA reset yêu cầu recovery assurance.
- Phương thức dự phòng không yếu hơn ngoài policy.

### 17.4. Recovery tests

- Reset token có expiry và one-time use.
- Token cũ bị vô hiệu hóa.
- Recovery không tiết lộ account enumeration.
- Recovery không thể thay email/phone trước khi xác minh.
- Session và refresh token bị revoke theo policy.
- Helpdesk action có audit và approval.

### 17.5. Session và token tests

- Session ID được rotate sau login.
- Logout revoke session theo thiết kế.
- Idle và absolute timeout hoạt động.
- JWT sai signature, issuer, audience hoặc expiry bị từ chối.
- Token không thể dùng ở API khác audience.
- Refresh token reuse được xử lý theo policy.
- Role change và account disable có hiệu lực đúng thời hạn.

### 17.6. Federation tests

- Wrong issuer/audience bị từ chối.
- Assertion hết hạn hoặc replay bị từ chối.
- Redirect URI/ACS endpoint được kiểm soát.
- Key rollover không mở trust với issuer lạ.
- Group mapping không cấp role ngoài policy.
- Account linking cần xác minh cả hai identity.

### 17.7. Điều kiện dừng

Dừng kiểm thử nếu:

- Test chạm tài khoản hoặc hệ thống ngoài scope.
- Có nguy cơ lockout user thật hoặc gây gián đoạn IdP.
- Token/certificate thật bị lộ.
- Test tạo hoặc thay đổi role production.
- Recovery flow tác động tới mailbox/phone thật.
- Có side effect ngoài dự kiến.

Ghi test principal, endpoint, factor type, timestamp, correlation ID và kết quả. Không ghi password, OTP, reset token, cookie hoặc private key. Báo đầu mối theo Rules of Engagement.

## 18. Ứng phó khi phát hiện authentication weakness

### 18.1. Triage

1. Xác định principal, authentication endpoint và asset.
2. Xác định loại credential/factor/token liên quan.
3. Xác định thời điểm và phạm vi có thể bị khai thác.
4. Kiểm tra login, recovery, MFA, session và token event.
5. Xác định action sau authentication.
6. Bảo toàn audit, IdP log, application log và endpoint evidence.
7. Đánh giá account khác có dùng chung credential hoặc trust path không.

### 18.2. Containment

Tùy bằng chứng:

- Revoke session, refresh token và API key.
- Reset credential qua quy trình an toàn.
- Disable account hoặc service identity bị compromise.
- Bắt buộc re-authentication hoặc step-up.
- Revoke/re-enroll MFA factor nếu bị chiếm.
- Chặn endpoint hoặc fallback yếu.
- Thu hồi certificate và workload identity.
- Giới hạn login/recovery trong thời gian điều tra.
- Bảo vệ audit log và thông báo incident owner.

Không reset hàng loạt account hoặc disable IdP mà không đánh giá blast radius và continuity plan. Chọn containment tương xứng với scope.

### 18.3. Scope analysis

- Tìm login thành công bất thường.
- Xác định session/token được phát hành.
- Tìm MFA enrollment/reset và recovery.
- Kiểm tra password/API key reuse.
- Xác định resource và action được truy cập.
- Tìm role change, key creation và persistence.
- Xác định tenant/customer bị ảnh hưởng.
- Kiểm tra credential đã bị dùng ở service khác.

### 18.4. Recovery

- Sửa root cause ở code/config/protocol.
- Rotate credential và signing key nếu cần.
- Revoke session/token cũ.
- Revalidate federation trust và audience.
- Thêm detection và regression test.
- Xác minh account lifecycle.
- Review support/recovery process.
- Cập nhật CWE mapping, risk owner và evidence.

## 19. Sai lầm thường gặp

**Chỉ bảo vệ login page.** Recovery, API, CLI và legacy route có thể bỏ qua cơ chế chính. Inventory toàn bộ authentication surface.

**Coi MFA là đủ.** Recovery yếu hoặc session bị đánh cắp vẫn có thể chiếm tài khoản. Bảo vệ cả lifecycle.

**Dùng SMS OTP cho mọi tài khoản đặc quyền.** Phương thức này có rủi ro riêng. Ưu tiên factor chống phishing cho admin.

**Không giới hạn login attempt.** Attacker có thể thử password quy mô lớn. Dùng adaptive abuse control và detection.

**Lockout account theo IP đơn giản.** Có thể bị abuse để gây từ chối dịch vụ. Kết hợp nhiều tín hiệu.

**Lưu password bằng hash nhanh.** Hash nhanh không phù hợp bảo vệ password. Dùng password hashing chuyên dụng.

**Không rotate session sau login.** Có thể tạo session fixation. Cấp session ID mới sau authentication.

**JWT chỉ được decode.** Decode không xác minh signature. Kiểm tra issuer, audience, algorithm, expiry và key.

**Không revoke refresh token.** Session có thể tiếp tục sau reset hoặc deprovisioning. Quản lý token lifecycle.

**Dùng email claim chưa xác minh để link account.** Có thể liên kết sai identity. Kiểm tra issuer, subject và trạng thái verification.

**Recovery dùng câu hỏi bí mật.** Thông tin có thể đoán hoặc thu thập. Dùng proof độc lập và approval.

**Service dùng credential người thật.** Khó rotate và audit. Dùng workload identity.

**Fail-open khi IdP lỗi.** Outage trở thành đường bypass. Thiết kế break-glass riêng.

**Log raw token để debug.** Log trở thành nguồn credential mới. Redact trước khi ghi.

**Không thu hồi account khi nhân sự rời đi.** Local account và token có thể còn sống. Đồng bộ deprovisioning và xác minh downstream.

## 20. Quy trình rà soát authentication weakness

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê human, device, service, CI/CD và emergency principal.
2. Kiểm kê login, registration, recovery, MFA, federation, API và remote access endpoint.
3. Ghi credential type, issuer, audience, factor, session và owner.
4. Xác định trust boundary và fallback behavior.
5. Review password policy, password storage và credential exposure.
6. Kiểm tra rate limit, account enumeration và abuse detection.
7. Đánh giá MFA enrollment/reset và phishing resistance.
8. Rà soát session cookie, token expiry, refresh và revocation.
9. Kiểm tra OIDC/SAML validation, redirect và account linking.
10. Review service/workload identity và secret lifecycle.
11. Kiểm tra deprovisioning, support recovery và break-glass.
12. Map findings tới CWE phù hợp với root cause.
13. Kiểm thử bằng test identity và synthetic credential.
14. Khắc phục, revoke credential và thêm regression test.
15. Cập nhật inventory, evidence, owner và risk status.

Mỗi finding cần ghi: asset, endpoint, principal type, expected control, observed behavior, precondition, impact, root cause, CWE mapping, remediation, owner và evidence. Không gộp mọi lỗi authentication vào một finding chung nếu chúng có nguyên nhân hoặc remediation khác nhau.

## Kết luận

Authentication weakness xuất hiện khi hệ thống không xác minh đúng danh tính hoặc không bảo vệ bằng chứng xác thực xuyên suốt vòng đời. Điểm yếu có thể nằm ở password, credential storage, brute-force protection, MFA, recovery, session, token, federation, device hoặc workload identity. Một login flow mạnh không đủ nếu API cũ, support reset, refresh token hoặc fallback vẫn yếu. Phòng vệ cần inventory toàn bộ authentication surface, áp dụng factor phù hợp, bảo vệ password/token/session, xác minh issuer và audience, giới hạn abuse, quản lý lifecycle, ghi audit và kiểm thử các đường thay thế. CWE giúp phân loại finding theo nguyên nhân; remediation cần dựa trên evidence và risk thực tế. Khi mọi principal và mọi đường xác thực có owner, policy, expiry và khả năng revoke, tổ chức có thể giảm nguy cơ giả mạo danh tính và chiếm tài khoản trên toàn bộ attack surface.
