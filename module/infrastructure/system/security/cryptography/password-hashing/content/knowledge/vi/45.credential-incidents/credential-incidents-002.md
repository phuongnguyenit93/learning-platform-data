# Containment credential: khoanh vùng và ngăn chặn sự cố lộ thông tin xác thực

## 1. Containment credential là gì?

**Credential containment** là tập hợp hành động khẩn cấp nhằm ngăn thông tin xác thực bị lộ tiếp tục được sử dụng, giới hạn phạm vi truy cập của attacker và bảo vệ các tài khoản/hệ thống liên quan trong khi đội ứng cứu điều tra sự cố.

Credential có thể là password, password verifier, pepper, reset token, session cookie, access/refresh token, API key, SSH key, MFA seed hoặc thông tin xác thực workload. Mỗi loại có cách khai thác và cách thu hồi khác nhau. Vì vậy, “đổi password” không đủ để xử lý mọi sự cố credential.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, cần phân biệt rõ:

- **Password plaintext bị lộ:** attacker có thể thử đăng nhập trực tiếp và thử tái sử dụng password ở dịch vụ khác.
- **Password verifier bị lộ:** attacker có thể dò đoán ngoại tuyến; mức rủi ro phụ thuộc KDF, tham số, password strength và phạm vi dữ liệu.
- **Pepper/key bị lộ:** lớp bảo vệ bổ sung có thể bị suy yếu; phạm vi phụ thuộc kiến trúc và key version.
- **Session/token bị lộ:** attacker có thể sử dụng quyền đã cấp mà không cần biết password.
- **API/service credential bị lộ:** có thể ảnh hưởng workload, tích hợp hoặc nhiều tài nguyên ngoài tài khoản người dùng.

> **Nguyên tắc:** Xác định loại credential và quyền mà nó cấp, ngăn attacker tiếp tục sử dụng, bảo toàn bằng chứng cần thiết, thu hồi/rotate đúng loại bí mật và xác minh hệ thống đã trở lại trạng thái an toàn.

## 2. Containment khác eradication và recovery

Incident response thường có nhiều giai đoạn. Containment là bước giới hạn thiệt hại trong lúc điều tra và loại bỏ nguyên nhân:

| Giai đoạn | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Preparation** | Sẵn sàng trước sự cố | Inventory credential, owner, revoke path, runbook |
| **Detection / analysis** | Xác nhận sự cố và phạm vi | Phân loại secret, timeline, account/workload bị ảnh hưởng |
| **Containment** | Ngăn truy cập tiếp diễn, giảm blast radius | Revoke token, disable credential, isolate workload |
| **Eradication** | Loại bỏ nguyên nhân và persistence | Vá logger, xóa backdoor, sửa quyền, thay key bị lộ |
| **Recovery** | Khôi phục dịch vụ có kiểm soát | Re-enable account, phát hành credential mới, theo dõi |
| **Lessons learned** | Ngăn tái diễn | Regression test, policy, alert, ownership |

Không nên chờ điều tra hoàn tất mới containment nếu credential còn khả năng bị sử dụng. Ngược lại, hành động vội vàng không theo phạm vi có thể làm ngừng dịch vụ, xóa bằng chứng hoặc khóa nhầm người dùng.

## 3. Khi nào kích hoạt quy trình containment?

Tín hiệu kích hoạt có thể đến từ:

- Password, verifier, token hoặc key xuất hiện trong log, ticket, repository hay artifact ngoài phạm vi.
- Database dump hoặc backup chứa credential bị truy cập trái phép.
- Phát hiện credential stuffing, password spraying hoặc đăng nhập từ session đáng ngờ.
- Người dùng báo phishing, malware hoặc thiết bị bị chiếm.
- Secret scanner phát hiện key có khả năng đang hoạt động.
- Vendor/CI/telemetry provider thông báo dữ liệu nhạy cảm bị truy cập.
- Pepper, KMS key, API key hoặc service credential bị lộ.
- Một account có dấu hiệu takeover sau password reset hoặc MFA change.

Không phải mọi cảnh báo đều xác nhận compromise. Ghi rõ mức tin cậy: **suspected**, **confirmed exposure**, **confirmed misuse**. Dù vậy, credential đang có quyền truy cập cần được đánh giá nhanh ngay khi có dấu hiệu đáng tin cậy.

## 4. Phân loại mức độ nghiêm trọng

Đánh giá severity theo khả năng sử dụng, phạm vi, đặc quyền và thời gian phơi nhiễm:

| Yếu tố | Câu hỏi |
| --- | --- |
| Loại secret | Plaintext, verifier, token, pepper, API key hay MFA seed? |
| Phạm vi | Một account, một tenant, nhiều người dùng hay toàn bộ hệ thống? |
| Quyền | User thường, admin, database, cloud control plane hay production workload? |
| Khả năng sử dụng | Secret còn hiệu lực? Có thể dùng từ Internet hay chỉ trong mạng nội bộ? |
| Thời gian | Lộ trong vài giây, nhiều ngày hay đã có bản sao lâu dài? |
| Bằng chứng misuse | Có login, token use, privilege escalation hoặc data access bất thường? |
| Tái sử dụng | Password có thể được dùng ở dịch vụ khác? Key có được chia sẻ giữa nhiều workload? |
| Khả năng containment | Có thể revoke ngay hay cần rotation có overlap để tránh outage? |

### Ví dụ phân loại

- **Critical:** production signing/identity key hoặc admin credential bị lộ và có bằng chứng attacker sử dụng.
- **High:** plaintext password, active refresh token hoặc database credential bị lộ với phạm vi đáng kể.
- **Elevated:** password verifier dump bị truy cập, chưa có bằng chứng cracking; vẫn cần đánh giá offline attack và KDF strength.
- **Contained / low residual risk:** synthetic test marker xuất hiện trong sink test cô lập, không có credential thật hoặc quyền thực.

Đây là ví dụ để tổ chức thiết kế severity matrix. Dùng tiêu chí và thời gian phản ứng đã được phê duyệt của tổ chức, không coi nhãn trên là chuẩn bắt buộc.

## 5. Thiết lập incident command và phạm vi quyền hạn

Một sự cố credential thường liên quan nhiều nhóm: identity/authentication, database, cloud/platform, SOC, application owner, privacy/legal, support và communications.

Vai trò cần được xác định trước:

- **Incident commander:** quyết định ưu tiên, severity, phạm vi và thời điểm chuyển giai đoạn.
- **Identity/security lead:** phân loại credential, chọn revoke/reset/rotation.
- **Platform/database lead:** khóa đường truy cập, bảo vệ dữ liệu và phục hồi.
- **Evidence owner:** thu thập và kiểm soát chain of custody.
- **Service owner:** xác định phụ thuộc và kiểm thử hoạt động sau rotation.
- **Communications/privacy/legal:** đánh giá nghĩa vụ thông báo và nội dung liên lạc.

Chỉ người có quyền phù hợp mới thực hiện hành động trên production. Ghi lại actor, approval, timestamp, ticket/incident ID và kết quả; tránh chia sẻ secret trong chat hoặc ticket.

## 6. Sơ đồ quy trình containment

~~~mermaid
flowchart TD
    A["Alert / report received"] --> B["Open incident and assign commander"]
    B --> C["Classify credential type and severity"]
    C --> D["Preserve minimum necessary evidence"]
    D --> E["Stop ongoing exposure / isolate source"]
    E --> F["Revoke or rotate affected credentials"]
    F --> G["Invalidate sessions and dependent grants"]
    G --> H["Check account/workload and data access"]
    H --> I["Remove root cause and persistence"]
    I --> J["Issue replacement credentials safely"]
    J --> K["Validate recovery and monitor"]
    K --> L["Close containment / lessons learned"]
~~~

Thứ tự có thể thay đổi theo mức nguy hiểm. Nếu attacker đang sử dụng active token, revoke có thể cần diễn ra trước khi thu thập toàn bộ telemetry; hãy bảo toàn bằng chứng khả thi mà không kéo dài cửa sổ bị khai thác.

## 7. Triage ban đầu: 15 phút đầu

Trong giai đoạn đầu, tập trung trả lời các câu hỏi có thể thay đổi quyết định containment:

1. Secret nào bị lộ hoặc có khả năng bị lộ?
2. Secret có thật và còn hiệu lực không?
3. Nó thuộc account, tenant, workload hoặc environment nào?
4. Ai hoặc thành phần nào có thể đọc được sink?
5. Dữ liệu đã được truy cập, tải xuống, export hoặc replicate chưa?
6. Có dấu hiệu sử dụng trái phép sau thời điểm phơi nhiễm không?
7. Có credential khác dùng chung key/password/secret không?
8. Có thể revoke ngay hay cần rotation có overlap để tránh outage?
9. Ai là owner và ai có quyền phê duyệt?
10. Cần giữ bằng chứng nào trước khi thay đổi hệ thống?

Không cần tìm ra toàn bộ root cause mới bắt đầu ngăn chặn. Hãy ghi rõ giả định, thông tin chưa biết và người chịu trách nhiệm xác minh.

## 8. Bảo toàn bằng chứng mà không làm lộ thêm secret

Evidence hữu ích có thể gồm:

- Timestamp và timezone của sự kiện.
- Event/request/trace ID đã được redacted.
- Tên sink, object ID, index, bucket hoặc artifact reference.
- Access audit: principal, operation, source và kết quả.
- Credential reference pseudonymous, loại credential và key version.
- Phiên bản ứng dụng/config và thời điểm deploy.
- Số lượng record/account bị ảnh hưởng ở dạng aggregate.

### Không sao chép secret vào incident ticket

- Không paste password, verifier đầy đủ, token, pepper hoặc private key vào chat/email/ticket.
- Không chụp ảnh màn hình có secret rồi gửi cho nhóm rộng.
- Không tải dump về máy cá nhân để “xem nhanh”.
- Không chạy query export toàn bộ credential nếu chỉ cần count hoặc metadata.
- Không xóa log/backup trước khi xác định yêu cầu evidence preservation.

Nếu cần kiểm tra một record, dùng công cụ có phân quyền, audit và redaction. Ghi reference tới vị trí evidence thay vì nhân bản nội dung bí mật.

## 9. Containment khi password plaintext bị lộ

Plaintext password là credential có thể sử dụng trực tiếp. Khi xác nhận password thật bị lộ:

1. Xác định account và thời gian phơi nhiễm.
2. Yêu cầu reset password cho các account bị ảnh hưởng theo phạm vi đã xác minh.
3. Vô hiệu hóa password cũ sau khi reset/disable có hiệu lực.
4. Revoke session, refresh token và remember-me credential liên quan theo risk policy.
5. Kiểm tra MFA, recovery channel, trusted devices và password reset gần thời điểm lộ.
6. Đánh giá khả năng password được tái sử dụng ở dịch vụ khác; hướng dẫn người dùng thay đổi ở nơi khác nếu phù hợp.
7. Gửi thông báo qua kênh liên lạc đã xác minh, không đưa password cũ vào nội dung.
8. Theo dõi login, reset, MFA enrollment và session issuance bất thường.

### Nếu plaintext xuất hiện trong log

Containment phải xử lý cả **nguồn tạo log** và các bản sao:

- Tắt hoặc sửa instrumentation gây capture request body.
- Giới hạn quyền truy cập log index và export.
- Xác định replica, archive, vendor, SIEM, backup và ticket có chứa dữ liệu.
- Thực hiện purge/retention action theo incident policy và nghĩa vụ bảo toàn chứng cứ.
- Reset credential bị ảnh hưởng; xóa log đơn thuần không làm password cũ mất hiệu lực.

Không mặc định mọi password trong log đều thuộc account đang hoạt động; xác định record, môi trường test/production và phạm vi trước khi gửi reset hàng loạt.

## 10. Containment khi password verifier bị lộ

Verifier không phải plaintext password, nhưng có thể cho phép attacker **dò đoán ngoại tuyến** mà không cần tương tác với login endpoint. Salt thường không bí mật; nó ngăn precomputation và khiến mỗi verifier có salt riêng, nhưng không ngăn đoán password yếu.

Đánh giá số account và loại account trong dump, scheme (Argon2id/bcrypt/scrypt/PBKDF2/legacy), cost, salt length, output format, pepper, password policy, phạm vi tải xuống và bằng chứng password đã bị crack hoặc dùng để đăng nhập.

### Hành động containment

1. Ngăn truy cập tiếp vào database/export/log source.
2. Xác định account và verifier records bị ảnh hưởng ở dạng aggregate.
3. Kiểm tra KDF scheme/cost và reader policy; không chạy benchmark tốn tài nguyên trên production database trong lúc incident.
4. Ưu tiên reset/step-up cho account đặc quyền, password yếu hoặc có dấu hiệu bị crack.
5. Xem xét reset bắt buộc theo phạm vi và rủi ro đã đánh giá; không mặc định một verifier leak luôn tương đương plaintext leak.
6. Revoke session/token nếu có dấu hiệu credential stuffing hoặc account takeover.
7. Tăng giám sát login bất thường, breached-password signals và reset abuse.
8. Lập kế hoạch nâng KDF legacy khi người dùng xác thực hợp lệ hoặc qua reset.

**Không thể rehash verifier bị lộ thành verifier mới nếu không có password plaintext.** KDF là một chiều. Không tạo “hash của hash” như cách thay password; hãy dùng reset được xác minh hoặc nâng verifier opportunistically sau lần verify thành công.

## 11. Khi pepper bị lộ

Pepper là secret bổ sung được giữ ngoài database và kết hợp vào password hashing theo kiến trúc đã chọn. Nếu pepper và verifier cùng bị lộ, lợi ích của lớp bổ sung này có thể mất.

Trước khi rotate, xác định pepper version, key dùng cho bao nhiêu account/service/environment, cách tích hợp trước/sau KDF, reader có hỗ trợ nhiều key version không, có thể rewrap hay cần password plaintext, và secret manager audit/backup/replica.

### Rotation không đơn giản là thay một biến môi trường

Nếu pepper tham gia đầu vào KDF, hệ thống cần pepper cũ để verify verifier cũ. Không thể tính verifier mới chỉ từ verifier cũ khi không có password.

Một chiến lược migration có thể là:

1. Cấp key version mới trong KMS/secret manager.
2. Reader hỗ trợ key version cũ và mới trong giai đoạn migration được kiểm soát.
3. Writer dùng key mới cho password mới/reset.
4. Khi user đăng nhập hợp lệ, verify bằng key version ghi trong record, sau đó rehash bằng key mới với salt mới và CAS.
5. Theo dõi số verifier còn phụ thuộc key cũ.
6. Khi không còn record cần key cũ, thu hồi key cũ theo phê duyệt.

Nếu pepper đã bị compromise và giữ key cũ tiếp tục tạo rủi ro, tổ chức có thể cần reset bắt buộc cho nhóm account liên quan để loại bỏ phụ thuộc nhanh hơn. **Không xóa key cũ trước khi có kế hoạch cho verifier còn phụ thuộc**, nếu không sẽ khóa người dùng hợp lệ.

## 12. Containment khi reset token bị lộ

Reset token thường là bearer credential có quyền đặt password mới. Xử lý:

- Revoke token/challenge bị ảnh hưởng và mọi token cùng batch có khả năng lộ.
- Kiểm tra token đã được sử dụng chưa, thời gian tạo/expiry và account reference.
- Xác minh password reset có xảy ra sau khi token bị lộ không.
- Nếu password đã bị thay trái phép, xử lý như account takeover: reset lại qua recovery đáng tin, revoke sessions và review MFA.
- Không gửi token mới qua cùng kênh đang bị compromise.
- Dùng token purpose-bound, TTL ngắn, one-time use và lưu digest thay vì token thô nếu kiến trúc hỗ trợ.
- Kiểm tra URL query, email click tracking, proxy/access logs và analytics có capture token không.

Nếu token chỉ lộ trong test fixture cô lập và không có quyền thật, ghi nhận kết quả test thay vì vô hiệu hóa account production.

## 13. Containment khi session hoặc access/refresh token bị lộ

Token đang hoạt động có thể cấp quyền mà không cần password. Hành động phụ thuộc loại token:

| Credential | Containment |
| --- | --- |
| Web session cookie | Revoke session ID/server-side session; yêu cầu đăng nhập lại |
| Refresh token | Revoke token family/rotation chain; kiểm tra reuse detection |
| Opaque access token | Introspection/denylist hoặc revoke tại authorization server |
| Self-contained JWT | Kiểm tra auth version, denylist, key rotation hoặc TTL; token có thể còn hiệu lực tới expiry |
| Remember-me token | Thu hồi token family và xóa trusted-device binding theo policy |
| OAuth grant | Revoke grant/consent và token liên quan |

### JWT không tự biến mất khi xóa refresh token

Nếu resource server chỉ kiểm tra chữ ký và `exp`, JWT đã phát hành có thể còn được chấp nhận tới khi hết hạn. Containment cần hiểu chính xác có introspection/auth-version lookup không, có denylist theo `jti` không, access token TTL còn bao lâu, signing key có dùng chung cho nhiều service/tenant không và rotate signing key có ảnh hưởng token hợp lệ toàn hệ thống không.

Không tuyên bố “đã revoke toàn bộ” khi chỉ mới revoke refresh token. Ghi rõ phần nào đã vô hiệu và phần nào còn cửa sổ hiệu lực.

## 14. Containment khi API key hoặc service credential bị lộ

API key có thể cấp quyền rộng và được nhúng trong workload, pipeline hoặc tích hợp đối tác. Trước khi rotate, xác định owner, scope, audience, environment, dependency và lịch sử sử dụng.

Một quy trình an toàn:

1. Xác định key ID/reference, không đưa key value vào ticket.
2. Kiểm tra log sử dụng, scope và tài nguyên truy cập sau thời điểm nghi lộ.
3. Tạo key mới với scope tối thiểu và owner rõ ràng.
4. Cập nhật consumer/workload theo chiến lược overlap có thời hạn nếu cần.
5. Xác minh request dùng key mới thành công và không còn consumer dùng key cũ.
6. Revoke key cũ, xác nhận bị từ chối ở mọi gateway/resource server.
7. Kiểm tra CI variables, container image, config, backup và vendor copy.

Không rotate key của một workload mà không xác định dependency nếu việc đó có thể làm ngừng production. Nhưng cũng không kéo dài overlap vô thời hạn; đặt deadline, owner và alert cho key cũ.

## 15. Service identity, workload và credential dùng chung

Một secret có thể được chia sẻ bởi nhiều job hoặc nhiều environment. Việc rotate một key có thể làm hỏng workload chưa được inventory.

Containment cần:

- Lập danh sách consumer từ secret manager audit, deployment config và service ownership.
- Phân biệt production, staging, development và local test.
- Ưu tiên workload identity/short-lived credentials khi nền tảng hỗ trợ.
- Cấp credential riêng theo service, scope và environment.
- Không dùng một API key cho nhiều tenant hoặc nhiều service không liên quan.
- Thay secret theo rolling deployment có health check.
- Revoke credential cũ sau khi xác minh toàn bộ consumer đã chuyển.
- Alert mọi lần credential cũ tiếp tục được sử dụng trong thời gian overlap.

Nếu chưa xác định hết consumer, cô lập workload có rủi ro cao và giới hạn quyền key cũ trong khi inventory tiếp tục; không âm thầm tạo thêm bản sao secret để “giữ cho chạy”.

## 16. Containment khi MFA seed hoặc recovery code bị lộ

MFA seed cho phép tạo OTP trong tương lai; recovery code thường là credential dùng một lần. Khi bị lộ:

- Vô hiệu seed/factor bị ảnh hưởng và yêu cầu enrollment lại bằng quy trình xác minh đáng tin.
- Revoke recovery code đã phát hành và tạo bộ mới sau xác minh.
- Kiểm tra factor change, recovery use, password reset và session issuance quanh thời điểm phơi nhiễm.
- Thu hồi session nếu có dấu hiệu attacker đã vượt MFA.
- Thông báo cho người dùng qua kênh đã xác minh.
- Không log OTP, seed, QR enrollment secret hoặc recovery code.

Nếu chỉ một mã OTP ngắn bị lộ, đánh giá time window và việc đã sử dụng; không mặc định cùng cách xử lý với seed dài hạn.

## 17. Account takeover: containment theo tài khoản

Khi có bằng chứng account bị chiếm:

1. Chặn hoặc hạn chế đăng nhập theo incident policy.
2. Revoke toàn bộ session và refresh token liên quan.
3. Reset password bằng recovery channel đã xác minh độc lập.
4. Kiểm tra email/phone, MFA factor, passkey, trusted device và OAuth grants bị thay đổi.
5. Thu hồi API/PAT hoặc quyền tạo trong thời gian compromise.
6. Review hoạt động sau login: đọc dữ liệu, export, thay đổi quyền, tạo credential mới.
7. Khôi phục recovery factor và thông báo bảo mật.
8. Theo dõi re-entry attempts, password reset abuse và session reuse.

Không chỉ reset password rồi đóng ticket. Attacker có thể đã tạo persistence qua OAuth grant, API key, recovery method hoặc thiết bị tin cậy.

## 18. Giới hạn blast radius và ngăn lateral movement

Sau khi xác định credential bị lộ, xem xét quyền mà credential có thể cấp:

- Tenant/project scope.
- Role và privilege escalation.
- Database read/write.
- Cloud IAM và secret manager.
- CI/CD deployment permissions.
- Source repository/package registry.
- Internal service-to-service access.
- Backup, export và data warehouse.

Biện pháp containment có thể gồm disable principal, revoke grants, giảm scope, isolate workload/network, rotate downstream credentials và chặn đường truy cập từ nguồn bị compromise.

**Không chỉ thay credential đầu tiên** nếu nó có thể đọc các secret khác. Xác định chuỗi tin cậy: account → token → service → secret store → database/production.

## 19. Password reset bắt buộc và thông báo người dùng

Khi cần reset hàng loạt, chuẩn bị:

- Danh sách account bị ảnh hưởng đã được xác minh, tránh reset toàn bộ tenant nếu không cần.
- Cơ chế buộc đổi password ở lần đăng nhập tiếp theo hoặc khóa credential cũ ngay.
- Recovery channel và step-up được xác minh.
- Rate limit để reset wave không làm quá tải KDF/email/support.
- Nội dung thông báo rõ sự kiện, hành động người dùng cần làm và kênh hỗ trợ chính thức.
- Hỗ trợ người dùng không còn kiểm soát email/phone cũ.
- Theo dõi reset completion, failed recovery và account takeover attempts.

Không gửi password tạm thời qua email/chat. Không yêu cầu người dùng trả lời password hoặc OTP. Không tiết lộ account list trong thông báo nhóm.

### Tránh phishing giả danh incident response

Thông báo nên hướng người dùng tự mở domain chính thức hoặc dùng ứng dụng đã cài. Tránh link rút gọn, file đính kèm không cần thiết và yêu cầu nhập bí mật vào form không quen thuộc.

## 20. Bảo vệ hệ thống trong lúc rotate credential

Rotation có thể tạo tải lớn lên KDF, KMS, database, notification và session services.

Theo dõi số account cần reset/rotate và tốc độ hoàn tất, KDF hash/verify latency và concurrency, queue email/notification, KMS quota/latency, DB write load/lock contention, session revoke throughput/backlog, reset failure và account support requests.

Chia batch theo tenant/risk tier khi phù hợp. Có rate limit và backpressure. Không để một đợt reset khiến authentication service quá tải đến mức người dùng không thể khôi phục tài khoản.

## 21. Thu hồi và rotation phải có xác nhận

Không coi một lệnh API trả 200 là bằng chứng tất cả consumer đã dừng dùng secret cũ.

Xác minh credential cũ bị từ chối tại resource server; refresh token family không thể cấp access token mới; session store không còn session hợp lệ; consumer/workload đã chuyển sang key mới; secret manager version/IAM policy đúng; cache, replica, queue và job runner không giữ credential cũ; access JWT cũ hết hạn hoặc bị chặn theo revocation design; alert theo dõi việc dùng credential cũ sau revoke.

Ghi nhận timestamp revoke request, timestamp confirmed, scope và phần còn chưa được xác minh. Nếu một thành phần offline, nêu rõ thời hạn còn rủi ro và owner xử lý.

## 22. Eradication: loại bỏ nguồn rò rỉ và persistence

Sau containment, loại bỏ nguyên nhân:

- Sửa logger/APM middleware capture request body hoặc authorization header.
- Thu hẹp DB grants, secret manager IAM và CI permissions.
- Xóa secret khỏi source/config/artifact và rotate nếu từng được commit.
- Vá endpoint hoặc dependency gây lộ dữ liệu.
- Kiểm tra persistence: OAuth grant, API key, SSH key, new admin, recovery factor, scheduled job.
- Xử lý backup/replica/export theo retention và evidence policy.
- Cập nhật secret scanning, redaction và regression tests.

Nếu secret bị lộ do account có quyền quá rộng, giảm privilege và tách credential theo workload. Nếu do pipeline build, sửa cả source, artifact và deployment process.

## 23. Recovery: khôi phục dịch vụ an toàn

Trước khi mở lại account hoặc workload:

1. Root cause đã được xử lý hoặc có mitigation được phê duyệt.
2. Credential mới được tạo bằng quy trình an toàn, scope tối thiểu và owner rõ.
3. Password verifier dùng KDF writer policy hiện hành, salt mới và format được reader hỗ trợ.
4. Session/token cũ đã được revoke hoặc có expiry/revocation plan cụ thể.
5. MFA/recovery factor đã được xác minh và enrollment hợp lệ.
6. Workload health check và dependency test thành công.
7. Audit/alert/telemetry không chứa secret.
8. Có monitoring tăng cường sau khi khôi phục.

Không re-enable account chỉ vì người dùng nhập đúng password nếu account còn suspended vì điều tra hoặc legal hold. Recovery cần đúng người phê duyệt và có audit trail.

## 24. Theo dõi sau containment

Trong giai đoạn heightened monitoring, theo dõi login success từ thiết bị/location/source mới, password reset/MFA reset/recovery channel change, refresh token reuse hoặc session sau revoke, credential cũ tiếp tục được dùng, API key/service identity hoạt động bất thường, failed login/password spraying sau reset wave, privilege change/OAuth grant mới/export dữ liệu và KDF errors/latency tăng do rotation wave.

Đặt thời gian theo dõi theo loại credential, TTL, thời gian lưu log và threat model. Không kết thúc monitoring chỉ vì không có alert trong vài phút.

## 25. Timeline và incident record

Incident record nên ghi:

| Mốc | Nội dung |
| --- | --- |
| `T_detected` | Thời điểm nhận cảnh báo |
| `T_confirmed` | Thời điểm xác nhận loại/scope secret |
| `T_containment_started` | Bắt đầu hành động ngăn chặn |
| `T_revoke_requested` | Yêu cầu revoke/rotate |
| `T_revoke_confirmed` | Có bằng chứng credential cũ không còn hiệu lực |
| `T_root_cause_fixed` | Nguồn rò rỉ/persistence được xử lý |
| `T_recovery` | Account/service được khôi phục |
| `T_monitoring_end` | Kết thúc heightened monitoring theo phê duyệt |

Mỗi hành động ghi actor, approval, timestamp, system, scope, kết quả, lỗi và evidence reference. Tránh ghi secret value vào timeline.

## 26. Ví dụ playbook: verifier dump bị truy cập trái phép

**Tình huống:** Một database export có password verifier được tải bởi principal không nằm trong nhóm DBA được phép. Chưa có bằng chứng plaintext password hoặc pepper bị lộ.

### Triage

1. Xác minh audit log, principal, thời điểm và object được tải.
2. Xác định export có bao nhiêu account và có verifier/pepper/token nào khác.
3. Xác định bản export có được copy sang bucket, máy cá nhân, vendor hoặc backup không.
4. Kiểm tra scheme/cost distribution và account đặc quyền.
5. Kiểm tra login anomaly, password spraying và dấu hiệu cracking/reuse.

### Containment

1. Thu hồi quyền principal trái phép và khóa đường export.
2. Bảo toàn audit evidence và reference của object.
3. Hạn chế quyền đọc các bản copy đã xác định; xử lý theo evidence/retention policy.
4. Ưu tiên step-up/reset cho account đặc quyền và account có risk signal.
5. Xem xét phạm vi reset rộng hơn theo KDF strength, password policy và bằng chứng truy cập.
6. Revoke session/token của account có dấu hiệu takeover.

### Recovery và prevention

1. Sửa IAM/export policy và bổ sung approval.
2. Kiểm tra verifier format, KDF parameters và legacy inventory.
3. Nâng verifier khi người dùng đăng nhập hợp lệ hoặc reset.
4. Thêm alert cho bulk export và truy cập ngoài giờ/ngoài owner.
5. Thêm regression test cho quyền export và secret scanning.

Không khẳng định attacker đã crack password chỉ vì tải verifier; cũng không coi verifier leak là vô hại. Ghi rõ bằng chứng, giả định và quyết định reset.

## 27. Ví dụ playbook: API key của workload bị commit vào repository

**Tình huống:** Secret scanner phát hiện một API key có vẻ thật trong commit của repository.

1. Xác định key ID/owner qua secret manager; không paste key value vào ticket.
2. Kiểm tra key còn hiệu lực, scope, environment và lịch sử sử dụng.
3. Xác định commit, fork, mirror, CI log, package/artifact và clone có thể đã chứa key.
4. Tạo key mới scope tối thiểu; cập nhật workload theo rolling rotation.
5. Xác minh traffic chuyển sang key mới.
6. Revoke key cũ và kiểm tra request bị từ chối.
7. Xử lý commit history/artifact theo policy; **đừng coi force-push là rotation**.
8. Kiểm tra downstream resource access trong thời gian key có thể bị lộ.
9. Thêm secret scanning gate và test cho CI output.

Nếu key có quyền rộng, xem xét rotate các secret khác mà key đó có thể đọc, đồng thời kiểm tra persistence hoặc data export.

## 28. Kiểm thử quy trình containment

Diễn tập bằng synthetic credential trong môi trường test/staging được kiểm soát. Không cố tình làm lộ password hoặc key thật.

| Scenario | Kết quả cần kiểm tra |
| --- | --- |
| Password plaintext trong log test | Canary phát hiện; nguồn log bị chặn; reset flow hoạt động |
| Verifier dump bị truy cập | Alert export; phạm vi record aggregate; decision/reset được audit |
| Pepper key version lộ | Key owner được xác định; migration/forced reset plan rõ |
| Reset token lộ | Token bị revoke; replay thất bại |
| Session cookie lộ | Session revoke được xác nhận |
| JWT access token lộ | Revocation/TTL behavior đúng như thiết kế |
| API key trong repository | Rotation, consumer migration và old-key rejection |
| Service credential dùng chung | Dependency inventory và rolling rotation |
| MFA seed lộ | Factor revoke/re-enrollment |
| KMS outage trong rotation | Fail closed, retry có kiểm soát, không fallback secret |
| Notification outage | Credential state nhất quán, outbox retry |
| Mass reset wave | KDF/DB/email capacity không bị quá tải |
| Attacker tạo OAuth grant | Persistence được phát hiện và revoke |
| Account bị disable nhưng JWT còn hạn | Resource server thực thi đúng auth version/TTL policy |

### Tiêu chí diễn tập

- Đúng người được thông báo và đúng người có quyền phê duyệt.
- Thời gian từ phát hiện tới containment được đo.
- Credential cũ bị từ chối và có bằng chứng xác nhận.
- Không lộ secret trong ticket, chat, log hoặc report.
- Service phụ thuộc được khôi phục theo kế hoạch.
- Evidence còn nguyên và có chain of custody.
- Runbook có owner và action rõ ràng, không phụ thuộc một cá nhân duy nhất.

## 29. Những sai lầm thường gặp

**“Đổi password là xử lý xong mọi credential leak.”** Sai. Token, API key, pepper, MFA seed và service credential có vòng đời riêng.

**“Verifier bị lộ nghĩa là plaintext password đã lộ.”** Không. Nhưng verifier có thể bị dò đoán ngoại tuyến, đặc biệt với password yếu hoặc KDF/cost cũ.

**“Salt phải rotate như secret.”** Không. Salt không phải secret; verifier mới được tạo với salt ngẫu nhiên mới.

**“Có thể rehash verifier cũ mà không cần password.”** Không. Cần password hợp lệ hoặc reset được xác minh.

**“Xóa log là thu hồi credential.”** Sai. Password/token/key có thể đã được copy; cần reset/revoke/rotate và xử lý bản sao.

**“Xóa refresh token làm mọi JWT hết hiệu lực ngay.”** Sai nếu resource server không kiểm tra revocation và JWT chưa hết hạn.

**“Rotate service key ngay lập tức mà không cần inventory consumer.”** Có thể làm ngừng workload và khiến rollback khó; cần kế hoạch overlap có deadline, trừ khi rủi ro buộc phải revoke khẩn.

**“Giữ key cũ vô thời hạn để tránh outage.”** Sai. Overlap phải có owner, deadline, monitoring và tiêu chí revoke.

**“Pepper bị lộ chỉ cần thay environment variable.”** Sai. Verifier cũ có thể phụ thuộc key version cũ; cần migration hoặc reset.

**“Force-push xóa secret khỏi Git là đủ.”** Sai. Clone, fork, CI log, artifact và cache có thể vẫn giữ bản cũ; phải rotate key.

**“Đã gửi revoke request nghĩa là credential đã bị revoke.”** Chưa đủ. Phải xác nhận resource server/consumer từ chối credential cũ.

**“Có thể gửi password tạm thời qua email.”** Không. Dùng reset flow có token ngắn hạn và xác minh.

**“Reset mọi account ngay luôn là an toàn nhất.”** Không nhất thiết. Cần phạm vi và risk-based decision để tránh outage, support overload và reset abuse.

**“Không có alert nghĩa là attacker chưa sử dụng credential.”** Không. Telemetry có thể thiếu, bị xóa hoặc không bao phủ mọi consumer.

## 30. Checklist containment credential

- [ ] Kích hoạt incident record, severity, incident commander và owner.
- [ ] Xác định loại secret: plaintext, verifier, pepper/key, reset/session token, MFA, API/service credential.
- [ ] Ghi rõ suspected exposure, confirmed exposure hay confirmed misuse.
- [ ] Xác định account, tenant, workload, environment, privilege và thời gian bị ảnh hưởng.
- [ ] Bảo toàn audit/evidence reference mà không sao chép secret vào ticket/chat.
- [ ] Chặn nguồn rò rỉ và giới hạn quyền đọc sink/bản export.
- [ ] Với plaintext password: reset account bị ảnh hưởng và đánh giá password reuse/session.
- [ ] Với verifier: đánh giá KDF/cost, phạm vi, offline guessing và risk-based reset.
- [ ] Với pepper: inventory key version, reader/writer compatibility, migration hoặc forced reset.
- [ ] Với reset/session token: revoke token family/session và xác minh old token bị từ chối.
- [ ] Với JWT: hiểu TTL, introspection, denylist và auth-version enforcement.
- [ ] Với API/service key: inventory consumer, rotate, migrate, revoke key cũ và kiểm tra scope.
- [ ] Với MFA seed/recovery code: revoke factor/code và re-enroll an toàn.
- [ ] Kiểm tra OAuth grants, trusted devices, SSH keys, PAT và persistence.
- [ ] Xác minh revoke tại resource server/consumer; không chỉ dựa vào API response.
- [ ] Theo dõi capacity khi reset/rotation wave diễn ra.
- [ ] Khôi phục bằng credential mới, KDF policy hiện hành, salt mới và owner rõ.
- [ ] Gửi thông báo qua kênh đã xác minh, chống phishing và không chứa secret.
- [ ] Theo dõi login, token reuse, recovery change, old-key usage và data access.
- [ ] Xử lý log, backup, replica, queue, artifact, vendor copy theo evidence/retention policy.
- [ ] Sửa root cause, giảm privilege, thêm regression test và hoàn tất lessons learned.

## 31. Câu hỏi tự kiểm tra

1. **Containment credential nhằm mục đích gì?** Ngăn credential bị lộ tiếp tục được sử dụng và giới hạn blast radius.
2. **Verifier leak có giống plaintext password leak không?** Không; verifier cho phép dò đoán offline, còn plaintext có thể dùng trực tiếp.
3. **Vì sao không chỉ xóa dòng log chứa password?** Secret có thể đã được index, export, replicate hoặc tải xuống; cần reset/revoke và xử lý bản sao.
4. **Salt có cần rotate như pepper không?** Salt không cần giữ bí mật; verifier mới dùng salt ngẫu nhiên mới.
5. **Có thể batch rehash verifier bị lộ không?** Không thể nếu không có password; nâng khi verify hợp lệ hoặc reset.
6. **Pepper bị lộ thì cần xác định điều gì trước?** Key version, phạm vi account, cách tích hợp KDF và reader compatibility.
7. **Vì sao không xóa pepper cũ ngay?** Verifier hiện tại có thể vẫn phụ thuộc key đó và người dùng sẽ không verify được.
8. **Reset token bị lộ cần làm gì?** Revoke token/challenge, kiểm tra đã dùng chưa và xử lý takeover nếu có.
9. **Revoke refresh token có luôn vô hiệu JWT access token không?** Không, phụ thuộc TTL và cơ chế revocation/introspection.
10. **API key rotation cần inventory gì?** Owner, scope, environment, consumer và dependency.
11. **Vì sao key overlap phải có deadline?** Để tránh credential cũ tiếp tục tạo cửa sổ tấn công vô thời hạn.
12. **MFA seed lộ khác OTP lộ thế nào?** Seed có thể tạo OTP liên tục; OTP đơn lẻ có cửa sổ và trạng thái sử dụng ngắn hơn.
13. **Account takeover có thể để lại persistence ở đâu?** OAuth grants, API keys, recovery factor, trusted device hoặc quyền mới.
14. **Làm sao xác nhận revoke thực sự hoàn tất?** Thử xác minh tại resource server/consumer rằng credential cũ bị từ chối, kèm audit.
15. **Vì sao cần bảo toàn evidence trước khi xóa log?** Phục vụ điều tra, xác định phạm vi và nghĩa vụ; đồng thời phải hạn chế quyền truy cập.
16. **Khi nào cần forced password reset?** Khi plaintext bị lộ, có bằng chứng compromise hoặc risk assessment/policy yêu cầu.
17. **Vì sao không nên reset mọi account mà không phân tích?** Có thể gây outage, support overload và tạo cơ hội reset abuse.
18. **Điều gì cần theo dõi sau containment?** Old credential use, login bất thường, reset/MFA changes, token reuse và data access.

**Ghi nhớ:** Containment credential bắt đầu bằng việc xác định **loại bí mật, quyền nó cấp và phạm vi bị ảnh hưởng**. Password plaintext cần reset; verifier cần đánh giá nguy cơ dò đoán ngoại tuyến; pepper cần kế hoạch key-version migration hoặc reset; token/API key cần revoke/rotate và xác nhận tại consumer. Bảo toàn bằng chứng, ngăn persistence, xử lý bản sao, khôi phục có kiểm soát và theo dõi sau sự cố. **Không coi xóa log, force-push hay gửi lệnh revoke là bằng chứng credential đã mất hiệu lực.**
