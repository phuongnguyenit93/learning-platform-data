# Account compromise

**Account compromise** xảy ra khi người không được phép giành được hoặc sử dụng quyền truy cập vào tài khoản của người khác. Trong ứng dụng xác thực bằng mật khẩu, việc này có thể bắt đầu từ mật khẩu bị đoán, credential stuffing, phishing, lộ database hash, chiếm email khôi phục, đánh cắp session cookie hoặc lạm dụng quy trình reset. Một hệ thống dùng **Argon2id, bcrypt, scrypt hoặc PBKDF2** đúng cách sẽ làm việc dò mật khẩu ngoại tuyến tốn kém hơn, nhưng password hashing chỉ bảo vệ một phần của vòng đời tài khoản.

Bài **“Account compromise”** thuộc chương **Account security** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Bài học trình bày cách nhận diện các con đường chiếm tài khoản, phân biệt tấn công online và offline, hiểu giới hạn của salt/work factor, phát hiện dấu hiệu bất thường, bảo vệ MFA và session, xử lý sự cố, khôi phục tài khoản và ngăn kẻ tấn công quay lại sau khi mật khẩu đã được đổi.

> **Nguyên tắc:** Khi nghi ngờ tài khoản bị chiếm, cần xử lý **toàn bộ quyền truy cập và cơ chế khôi phục**: mật khẩu, session, refresh token, MFA, passkey, API key, OAuth grant và email/điện thoại khôi phục. Chỉ đổi password hash hoặc tăng work factor không đủ nếu attacker vẫn giữ session đang hoạt động hoặc kiểm soát kênh recovery.

## 1. Account compromise là gì?

Một tài khoản bị compromise khi attacker có thể thực hiện hành động dưới danh tính hoặc quyền của chủ tài khoản mà không được phép. Việc chiếm quyền có thể là:

- **Credential compromise:** attacker biết mật khẩu hoặc có credential tương đương.
- **Session compromise:** attacker lấy cookie, bearer token, refresh token hoặc session key.
- **Recovery-channel compromise:** attacker kiểm soát email, số điện thoại, recovery code hoặc quy trình help desk.
- **MFA compromise:** attacker đánh lừa người dùng chấp thuận push, lấy OTP hoặc đăng ký thiết bị xác thực trái phép.
- **Application/account-state compromise:** attacker khai thác lỗi phân quyền, liên kết account hoặc quy trình thay đổi credential.
- **Database/secret compromise:** attacker lấy password hashes, pepper, signing keys hoặc dữ liệu hỗ trợ xác thực.

Không phải mọi lần đăng nhập thất bại đều là compromise. Một lần đăng nhập thành công từ vị trí mới cũng không tự chứng minh compromise. Cần xem **tín hiệu kết hợp, mức độ quyền, hành động sau đăng nhập và bằng chứng**.

### 1.1. Những gì attacker có thể đạt được

| Mức truy cập | Ví dụ | Tác động |
| --- | --- | --- |
| Thử mật khẩu online | Gửi nhiều login attempts | Có thể đoán hoặc kiểm tra credential bị lộ |
| Có password | Đăng nhập bằng mật khẩu đúng | Truy cập theo quyền của account |
| Có session | Dùng cookie/token đang hoạt động | Bỏ qua bước nhập mật khẩu cho tới khi session bị thu hồi |
| Có recovery channel | Reset password hoặc chiếm email | Duy trì quyền kiểm soát dù password đã đổi |
| Có MFA factor | Dùng OTP/push/passkey bị chiếm | Vượt lớp xác thực bổ sung |
| Có quyền quản trị | Thêm user, API key, OAuth grant hoặc thay policy | Mở rộng và duy trì quyền truy cập |
| Có password hash DB | Dò đoán ngoại tuyến | Khôi phục một số password yếu hoặc phổ biến |

### 1.2. Phân biệt sự cố credential và sự cố session

Đổi password thường không tự động thu hồi mọi session đã phát hành. Nếu attacker có cookie hợp lệ, họ có thể tiếp tục hoạt động ngay cả khi database đã lưu hash mới.

```text
Password compromise:
  attacker biết password
  -> reset/change password
  -> revoke sessions + tokens
  -> kiểm tra recovery/MFA và quyền duy trì

Session compromise:
  attacker có cookie/refresh token
  -> revoke session/token family
  -> kiểm tra nguồn phát hành và thiết bị
  -> re-authenticate chủ tài khoản
  -> đổi password nếu credential cũng có thể đã lộ
```

Phải xác định **loại quyền attacker đang có**. Nếu chỉ reset password mà không revoke session, incident response có thể chưa kết thúc.

## 2. Các con đường chiếm tài khoản thường gặp

### 2.1. Brute force

Attacker thử nhiều mật khẩu cho một tài khoản hoặc một tập tài khoản. Các biến thể gồm:

- Thử một danh sách mật khẩu phổ biến theo thứ tự.
- Thử các biến thể đơn giản từ tên dịch vụ, mùa, năm hoặc mẫu bàn phím.
- Tập trung vào account có quyền cao hoặc tài khoản không bật MFA.

**Rate limiting, backoff, MFA và phát hiện hành vi** giúp giảm tấn công online. Password KDF mạnh giúp chống dò offline khi hash bị lộ. Hai nhóm kiểm soát giải quyết hai bề mặt khác nhau.

### 2.2. Password spraying

Thay vì thử hàng nghìn password trên một account, attacker thử **một vài password phổ biến trên nhiều account** để tránh lockout theo từng người dùng. Nếu limiter chỉ đếm theo account, spraying có thể không bị phát hiện.

Nên theo dõi:

- Một nguồn hoặc cụm nguồn thử cùng password pattern trên nhiều account.
- Nhiều account có một số lần thất bại nhỏ trong cùng cửa sổ thời gian.
- Tỷ lệ mismatch tăng theo ASN/region/device reputation.
- Các đợt đăng nhập thành công ngay sau một cụm thất bại.

Không đưa password thử vào log hoặc metric. Tương quan theo **counter, thời gian, nguồn được phân loại và outcome** là đủ cho nhiều cảnh báo.

### 2.3. Credential stuffing

Attacker dùng username/password đã lộ từ dịch vụ khác để đăng nhập vào dịch vụ hiện tại. Nó đặc biệt hiệu quả khi người dùng **tái sử dụng mật khẩu**.

Password hashing mạnh không ngăn credential stuffing: attacker đã biết password bản rõ từ breach khác, không cần crack hash của ứng dụng mục tiêu. Cần:

- Chặn mật khẩu đã lộ hoặc phổ biến khi đặt mới.
- Rate limit và phát hiện login tự động.
- MFA/passkey và risk-based step-up.
- Thông báo hoạt động bất thường theo cách không tiết lộ account.
- Hỗ trợ người dùng thay mật khẩu bị tái sử dụng.

### 2.4. Phishing và adversary-in-the-middle

Trang giả mạo có thể lấy mật khẩu, OTP hoặc dụ người dùng chấp thuận push. Một số cuộc tấn công adversary-in-the-middle còn chuyển tiếp phiên đăng nhập và lấy session cookie sau khi người dùng hoàn tất xác thực.

Các biện pháp quan trọng:

- Ưu tiên **passkey/WebAuthn** có ràng buộc origin và khả năng chống phishing.
- Dùng MFA chống phishing cho tài khoản có quyền cao.
- Không yêu cầu người dùng gửi password/OTP qua email, chat hoặc ticket hỗ trợ.
- Hiển thị domain và hướng dẫn kiểm tra nguồn đăng nhập.
- Thu hồi session nếu nghi ngờ cookie đã bị lấy.

TOTP hoặc push approval vẫn có thể bị phishing/fatigue; có MFA không đồng nghĩa mọi con đường chiếm tài khoản đã bị chặn.

### 2.5. Session theft và token replay

Attacker có thể lấy session cookie từ thiết bị malware, extension độc hại, XSS, log, proxy hoặc máy tính dùng chung. Nếu cookie bearer còn hiệu lực, người cầm cookie có thể dùng session mà không cần password.

Phòng vệ:

- Cookie có `Secure`, `HttpOnly` và `SameSite` phù hợp.
- TLS toàn bộ đường truyền; HSTS theo kiến trúc.
- Chống XSS/CSRF và không đưa token vào URL.
- Session expiry, rotation và phát hiện reuse bất thường.
- Revoke session/token family sau incident hoặc credential reset.
- Kiểm tra session version/epoch khi cần thu hồi tập trung.

### 2.6. Password reset và recovery abuse

Quy trình reset có thể trở thành con đường chiếm account nếu token dễ đoán, thời hạn dài, dùng nhiều lần, không ràng buộc mục đích hoặc help desk xác minh yếu.

Token reset nên:

- Được sinh từ CSPRNG với entropy đủ cao.
- Có scope/purpose cụ thể và TTL ngắn phù hợp.
- Chỉ sử dụng một lần, tiêu thụ nguyên tử.
- Lưu digest/token verifier phù hợp thay vì token bản rõ nếu kiến trúc cho phép.
- Không xuất hiện trong log, analytics, URL referrer hoặc support ticket.
- Bị vô hiệu hóa khi password được reset hoặc token family bị revoke.

### 2.7. Database breach và offline cracking

Khi attacker lấy password hash database, họ có thể thử password candidates ngoại tuyến. Không có rate limiter phía ứng dụng nào chặn được quá trình này.

| Cơ chế lưu | Tác động khi DB hash bị lộ |
| --- | --- |
| MD5/SHA-1/raw SHA-256 | Rất dễ thử candidate vì hash tổng quát nhanh |
| PBKDF2-HMAC | Chi phí tăng theo iterations/PRF đã lưu |
| bcrypt | Chi phí tăng theo cost, có giới hạn byte lịch sử |
| scrypt | Memory-hard với `N/r/p` |
| Argon2id | Memory-hard với `m/t/p`, thường là lựa chọn ưu tiên cho hash mới khi phù hợp |

Salt giúp mỗi password record có kết quả riêng và ngăn tái sử dụng bảng tính trước đơn giản; **salt không phải bí mật và không ngăn đoán password yếu**. Work factor làm mỗi phép thử tốn kém hơn, nhưng không cứu được password đã lộ hoặc dễ đoán.

## 3. Password hashing bảo vệ gì và không bảo vệ gì?

### 3.1. Mục tiêu của password KDF

Password hashing là phép dẫn xuất một chiều có chi phí được thiết kế để xác minh mật khẩu mà không cần lưu plaintext. Với mỗi credential mới:

1. Nhận mật khẩu qua kênh bảo vệ.
2. Chuyển input theo profile nhất quán.
3. Sinh salt riêng bằng CSPRNG (hoặc để thư viện tự sinh).
4. Dùng Argon2id/bcrypt/scrypt/PBKDF2 với cost được benchmark.
5. Lưu encoded hash và metadata cần thiết.
6. Khi login, gọi verifier bằng password ứng viên và encoded hash đã lưu.

Không tự tạo `SHA256(password)`, không mã hóa password để giải mã lại và không so chuỗi hash mới với chuỗi cũ khi mỗi lần tạo hash sinh salt mới.

### 3.2. Bảng so sánh thuật toán

| Thuật toán | Tham số quan trọng | Đặc tính | Lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | `m`, `t`, `p`, version | Memory-hard, kết hợp đặc tính Argon2i/Argon2d | Lựa chọn mặc định tốt cho hash mới nếu thư viện/hạ tầng hỗ trợ |
| **bcrypt** | Cost, prefix/version | Password hashing lâu đời, cost điều chỉnh | Kiểm tra behavior input dài và giới hạn 72 byte ở nhiều triển khai |
| **scrypt** | `N`, `r`, `p` | Memory-hard KDF | Cần lưu metadata và giới hạn resource parameters |
| **PBKDF2-HMAC** | PRF, iterations, salt, output length | KDF dựa trên vòng lặp PRF | Có vai trò trong môi trường yêu cầu tương thích/tuân thủ; iterations cần được đánh giá |

### 3.3. Không thể “nâng cấp hash” để thay password đã bị lộ

Giả sử attacker đã biết mật khẩu `SummerExample!`. Hệ thống rehash nó bằng Argon2id cost cao hơn. Database mới được bảo vệ tốt hơn trước cracking, nhưng attacker **vẫn biết password** và có thể đăng nhập.

Vì vậy:

- **Rehash** nâng cách lưu trữ, không thay bí mật người dùng.
- **Password change/reset** thay bí mật.
- **Session revocation** thu hồi quyền truy cập đã cấp.
- **MFA/passkey recovery** xử lý yếu tố xác thực và thiết bị.

Incident response phải chọn đúng thao tác theo loại compromise.

### 3.4. Pepper là lớp bổ sung, không phải phương án cứu mọi hash

Pepper có thể làm tăng khó khăn cho attacker chỉ có database nếu bí mật pepper được lưu tách biệt trong KMS/HSM. Nhưng nếu database và pepper cùng bị lấy, lợi ích giảm đáng kể. Pepper cần key ID/version, rotation và kế hoạch phục hồi.

Không ghi pepper vào log/backup plaintext. Không tự bỏ pepper khi key service lỗi; phải fail closed hoặc đi theo quy trình recovery được phê duyệt.

## 4. Dấu hiệu nhận biết account compromise

Không có một tín hiệu duy nhất đủ chứng minh compromise. Cần kết hợp **tín hiệu xác thực, thay đổi trạng thái, thiết bị, hành động và báo cáo người dùng**.

### 4.1. Tín hiệu đăng nhập

- Nhiều password mismatch rồi có một lần success bất thường.
- Login thành công sau một đợt credential stuffing từ nguồn automation.
- Nhiều account có pattern thất bại tương tự.
- Đăng nhập từ thiết bị/browser mới cùng hành động nhạy cảm ngay sau đó.
- Một account có nhiều session đồng thời bất thường.
- Đăng nhập từ vị trí/ASN khác thường kết hợp với thay đổi recovery hoặc MFA.

Địa chỉ IP hoặc vị trí địa lý có thể thay đổi do VPN, mạng di động, proxy công ty hoặc travel. **Impossible travel** là tín hiệu để xem xét, không phải bằng chứng độc lập để tự động khóa account.

### 4.2. Tín hiệu thay đổi credential và recovery

- Password reset không do chủ account yêu cầu.
- Email/phone khôi phục bị thay đổi.
- MFA factor mới được enroll hoặc factor cũ bị xóa.
- Recovery code được tạo lại hoặc dùng bất thường.
- Passkey/security key mới được thêm.
- OAuth app/grant mới có scope nhạy cảm.
- Password đổi xong nhưng session cũ vẫn hoạt động.

### 4.3. Tín hiệu hành vi sau đăng nhập

- Export/download dữ liệu vượt mức thường lệ.
- Tạo API key hoặc service credential mới.
- Thay đổi quyền, thêm admin, tạo account phụ.
- Thay email forwarding, mailbox rules hoặc thông tin thanh toán.
- Xóa audit event, thay cấu hình bảo mật hoặc tắt cảnh báo.
- Gửi lời mời hoặc thông báo hàng loạt từ account.

### 4.4. Báo cáo trực tiếp từ người dùng

Người dùng nói họ không thực hiện login, không nhận được reset email nhưng account bị đổi password, hoặc thấy thiết bị/session lạ. Đây là tín hiệu quan trọng; cần có kênh hỗ trợ an toàn để xác minh mà không yêu cầu họ gửi password hoặc OTP.

## 5. Detection: xây dựng tín hiệu có thể hành động

### 5.1. Theo dõi outcome xác thực

Một schema metric/audit hữu ích có thể dùng:

```text
auth.login.success
auth.login.mismatch
auth.login.rate_limited
auth.login.kdf_error
auth.password.reset_requested
auth.password.reset_completed
auth.session.revoked
auth.mfa.factor_added
auth.recovery_channel.changed
```

Các event name cần được chuẩn hóa. Metric label phải có cardinality thấp; không đưa email, username, password, hash, token hoặc device fingerprint thô vào nhãn.

### 5.2. Ví dụ phát hiện password spraying

Pseudocode dưới đây mô tả ý tưởng phát hiện **nhiều account có mismatch từ một nhóm nguồn trong cửa sổ ngắn**. Nó không phải luật production hoàn chỉnh:

```text
window = last 10 minutes
group by source_cluster:
    failed_accounts = count_distinct(account_key)
    failures = count(login_mismatch)
    successes_after_failures = count(success after mismatch)

if failed_accounts > threshold
   and failures > threshold
   and source_cluster risk is elevated:
       raise PASSWORD_SPRAYING_SUSPECTED
       apply step-up / temporary rate controls
```

`account_key` ở đây là định danh nội bộ được bảo vệ trong hệ thống detection, không phải metric label công khai. Ngưỡng phải được hiệu chỉnh từ baseline; không khóa hàng loạt account chỉ vì một IP NAT của văn phòng có nhiều người dùng.

### 5.3. Correlate nhiều tín hiệu

Một risk score có thể cân nhắc:

| Tín hiệu | Mức quan tâm |
| --- | --- |
| Password mismatch tăng đột ngột | Có thể brute force/spraying |
| Login success từ thiết bị mới | Cần ngữ cảnh |
| MFA push bị từ chối nhiều lần | Có thể MFA fatigue |
| Recovery channel vừa thay đổi | Tín hiệu mạnh nếu không có step-up hợp lệ |
| Session mới thực hiện export dữ liệu | Hành vi sau đăng nhập đáng chú ý |
| API key mới được tạo | Có thể persistence |
| User báo login không phải họ | Tín hiệu trực tiếp, cần xác minh |

Không dùng một điểm số tự động thay thế incident analyst. Quyết định block/step-up phải có chính sách, audit và cơ chế appeal để tránh khóa nhầm người dùng hợp pháp.

### 5.4. Phản hồi công khai và log nội bộ

Public response nên tránh account enumeration; log nội bộ có thể phân loại mismatch, account not found, KDF error hoặc DB outage theo quyền được kiểm soát. Tuy nhiên **không log request body**, password, encoded hash, reset token hay OTP.

## 6. Rate limiting và bảo vệ đăng nhập online

### 6.1. Không chỉ limiter theo username

Kết hợp các chiều phù hợp:

- Account/credential identifier đã được bảo vệ.
- IP/network prefix hoặc source reputation.
- Device/session signal.
- Tenant/application.
- Endpoint/operation.
- Hành vi theo cửa sổ thời gian.

Mỗi chiều có thể bị lạm dụng: limiter theo IP có thể khóa cả văn phòng; limiter theo account có thể bị dùng để DoS nạn nhân; limiter theo device có thể bị né bằng automation.

### 6.2. Backoff không được tạo denial-of-service dễ dàng

Tránh khóa account vĩnh viễn chỉ vì nhiều mismatch. Kẻ tấn công có thể cố tình nhập sai password để ngăn chủ tài khoản đăng nhập.

Thay vào đó, có thể:

- Backoff tăng dần có giới hạn.
- Rate limit kết hợp account/source/device.
- Step-up MFA hoặc yêu cầu xác minh bổ sung.
- Cảnh báo người dùng khi có hoạt động bất thường.
- Khôi phục quyền truy cập qua recovery đã xác minh.

Backoff phải được lưu/áp dụng nhất quán trên nhiều instance, tránh mỗi node có bộ đếm riêng khiến attacker chỉ cần đổi node.

### 6.3. KDF cũng là tài nguyên có thể bị DoS

Argon2id và scrypt có thể tiêu tốn RAM lớn cho mỗi phép verify. Một lượng lớn login request có thể làm cạn memory nếu không giới hạn concurrency.

Ví dụ giả định Argon2id dùng `memory_cost=65536 KiB`, tương đương khoảng 64 MiB. Hai mươi phép KDF đồng thời cần khoảng:

\[
20 \times 64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

Đây chưa gồm runtime, worker, DB connection và buffer. Vì vậy cần:

- Admission control/semaphore và bounded queue.
- Rate limit trước KDF.
- Giới hạn request/password size trước phép tính đắt.
- Theo dõi queue wait, in-flight KDF, RAM và error rate.
- Không fallback sang MD5/SHA-256 thuần khi server quá tải.

## 7. MFA, passkey và bảo vệ các yếu tố xác thực

### 7.1. MFA giảm rủi ro nhưng không xóa mọi đường compromise

MFA bổ sung yếu tố thứ hai nhưng vẫn có thể bị phishing, push fatigue, SIM swap, malware hoặc recovery abuse. Cần chọn phương thức phù hợp với rủi ro:

- Passkey/WebAuthn hoặc security key chống phishing cho tài khoản nhạy cảm.
- TOTP như một lớp bổ sung khi phù hợp, nhưng không xem là phishing-resistant.
- Push approval có number matching/context và rate limiting.
- Recovery code dùng một lần, lưu an toàn và không gửi qua log.

### 7.2. Step-up cho hành động nhạy cảm

Ngay cả khi session hiện tại hợp lệ, yêu cầu xác thực lại hoặc step-up trước:

- Thay password hoặc recovery email/phone.
- Thêm/xóa MFA factor hoặc passkey.
- Tạo API key/OAuth grant.
- Thay đổi quyền, thông tin thanh toán hoặc export dữ liệu lớn.
- Thu hồi các cơ chế bảo vệ quan trọng.

Step-up nên kiểm tra yếu tố xác thực và độ mới của lần xác minh, không chỉ hỏi lại một password vừa có thể bị phishing.

### 7.3. Quản lý thiết bị xác thực

Khi thêm MFA/passkey mới, thông báo cho kênh đã đăng ký trước đó nếu phù hợp. Ghi audit event với device/factor identifier nội bộ đã giảm thiểu; không ghi private key, OTP, recovery code hoặc credential material.

Nếu nghi ngờ account bị chiếm, kiểm kê toàn bộ factor đã đăng ký, thời điểm thêm, nguồn và các session được tạo sau đó.

## 8. Session và token: thu hồi quyền truy cập đã cấp

### 8.1. Vì sao đổi password chưa đủ?

Một session bearer token có thể tiếp tục hợp lệ sau khi password hash được thay. Do đó response compromise phải có bước **revoke session**.

| Thành phần | Hành động khi compromise |
| --- | --- |
| Server-side session | Xóa/revoke session theo account hoặc session family |
| Refresh token | Revoke token family, không chỉ access token hiện tại |
| Access JWT | Dùng revocation/epoch hoặc thời hạn ngắn phù hợp kiến trúc |
| API key | Rotate/revoke key có thể bị attacker tạo hoặc lấy |
| OAuth grant | Thu hồi grant/app authorization không được phép |
| Remember-me token | Rotate/revoke persistent login token |
| Recovery token | Invalidate reset/invitation/recovery token đang còn hiệu lực |

### 8.2. Credential version hoặc session epoch

Một thiết kế có thể tăng `credential_version` mỗi lần password đổi/reset và gắn version/epoch vào session. Khi request đến, hệ thống kiểm tra version của session còn phù hợp với version hiện tại.

Pseudocode:

```text
session.credential_version = 12
account.credential_version = 13

if session.credential_version != account.credential_version:
    reject_session_and_require_reauthentication()
```

Với JWT stateless, kiểm tra epoch có thể cần truy vấn cache/store hoặc dùng cơ chế revocation phù hợp. Không thể tuyên bố “đã revoke tất cả JWT” chỉ bằng cách đổi password trong DB nếu resource server không kiểm tra bất kỳ trạng thái thu hồi nào.

### 8.3. Race và consistency

Trong hệ thống nhiều vùng, node có thể đọc credential/session state cũ từ replica hoặc cache. Khi reset/compromise:

- Ghi trạng thái thu hồi tại nguồn có thẩm quyền.
- Invalidate cache theo cơ chế nhất quán.
- Kiểm tra credential version/epoch tại bước nhạy cảm.
- Không chấp nhận stale session trong khi revocation đang lan truyền nếu policy yêu cầu thu hồi tức thì.
- Đối soát sau outage/restore để không hồi sinh session đã revoke.

## 9. Password reset và recovery an toàn

### 9.1. Reset không phải là “gửi password mới qua email”

Quy trình an toàn dùng token khôi phục ngẫu nhiên, có scope, TTL và one-time use. Người dùng tự chọn mật khẩu mới qua kênh TLS sau khi token được xác minh.

Các bước:

1. Nhận yêu cầu reset với phản hồi public không tiết lộ account tồn tại.
2. Gửi link/code qua kênh recovery đã được xác minh.
3. Token được sinh bằng CSPRNG, gắn với account/purpose/generation.
4. Lưu verifier/digest phù hợp; không lưu raw token trong log.
5. Khi redeem, xác minh expiry, purpose, trạng thái revoke và chưa consume.
6. Validate mật khẩu mới và breached-password policy.
7. Hash bằng Argon2id hoặc policy KDF hiện hành với salt mới.
8. Consume token và cập nhật credential trong cùng transaction.
9. Tăng credential version, revoke session/refresh token theo policy.
10. Gửi thông báo bảo mật qua kênh đã xác minh.

### 9.2. Atomic one-time consume

Hai request có thể cùng redeem một token. Phải tiêu thụ token theo transaction/conditional update để chỉ một request thành công.

```sql
-- Pseudocode; tên bảng/cột phụ thuộc schema thực tế.
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING account_id, credential_generation;
```

Trong cùng transaction, kiểm tra generation hiện tại và cập nhật password hash. Nếu không có hàng trả về, token không còn hợp lệ. Không cập nhật password trước rồi mới kiểm tra token đã được consume hay chưa.

### 9.3. Recovery channel cũng cần bảo vệ

Nếu email chính đã bị attacker chiếm, gửi reset link đến email đó có thể giúp attacker giữ quyền. Khi thay email/phone recovery:

- Yêu cầu re-authentication hoặc step-up đủ mạnh.
- Thông báo qua kênh cũ nếu có thể và an toàn.
- Áp dụng thời gian chờ/risk review với thay đổi có rủi ro cao.
- Thu hồi recovery token cũ và rà soát session.
- Có quy trình help desk xác minh danh tính chống social engineering.

Không dùng câu hỏi bảo mật có câu trả lời dễ đoán hoặc tìm thấy trên mạng làm bằng chứng duy nhất.

## 10. Quy trình ứng phó khi nghi ngờ account compromise

Một playbook nên phân biệt **containment**, **eradication**, **recovery** và **follow-up**. Không nên bắt đầu bằng việc xóa log hoặc đổi mọi password mà chưa xác định phạm vi; đồng thời không trì hoãn containment khi attacker vẫn đang hoạt động.

### 10.1. Sơ đồ phản ứng

```mermaid
flowchart TD
    A[Alert hoặc user report] --> B[Phân loại và xác minh tín hiệu]
    B --> C{Có nguy cơ đang hoạt động?}
    C -->|Có| D[Contain: khóa/step-up/revoke sessions]
    C -->|Chưa rõ| E[Giữ bằng chứng và tăng giám sát]
    E --> D
    D --> F[Xác định credential, session, MFA, recovery và quyền bị ảnh hưởng]
    F --> G[Reset password / revoke token / rotate secrets phù hợp]
    G --> H[Kiểm tra persistence và hành động sau đăng nhập]
    H --> I[Khôi phục account qua kênh đã xác minh]
    I --> J[Theo dõi, thông báo và hậu kiểm]
```

### 10.2. Bước 1 — Xác minh và phân loại

Thu thập bằng chứng tối thiểu cần thiết:

- Account/tenant bị ảnh hưởng và quyền của account.
- Thời gian login, reset, MFA enrollment và thay đổi recovery.
- Session/device/region/source đã được phân loại.
- Hành động nhạy cảm sau login.
- Loại credential có thể bị lộ: password, hash DB, token, cookie, MFA factor, API key.

Không yêu cầu người dùng gửi password, OTP, recovery code hoặc cookie để xác minh sự cố.

### 10.3. Bước 2 — Containment

Theo mức độ rủi ro:

- Revoke session và refresh token family.
- Tạm vô hiệu hóa account hoặc yêu cầu step-up.
- Thu hồi API key/OAuth grant/remember-me token bất thường.
- Khóa reset/invitation token còn hiệu lực nếu có nguy cơ.
- Dừng hành động nhạy cảm hoặc export đang chạy.
- Bảo vệ recovery channel và MFA factor.

Containment phải được audit, có người chịu trách nhiệm và tránh làm mất bằng chứng cần thiết. Với account quản trị, có thể cần quy trình khẩn cấp/dual control.

### 10.4. Bước 3 — Đổi credential và xử lý hash

Chọn hành động đúng theo tình huống:

| Tình huống | Hành động |
| --- | --- |
| Attacker biết password | Bắt buộc chọn password mới qua recovery an toàn; revoke session |
| Chỉ có hash DB bị lộ | Đánh giá KDF/cost/password reuse; reset nhóm có rủi ro, theo dõi cracking/credential stuffing |
| Hash legacy yếu bị lộ | Ưu tiên reset/migration theo risk; không chỉ rehash cùng password |
| Pepper bị lộ | Incident response key, đánh giá record phụ thuộc, rotate theo thiết kế và yêu cầu đổi khi cần |
| Session cookie bị lấy | Revoke session/token; password reset nếu có dấu hiệu credential cũng lộ |
| Recovery email bị chiếm | Khôi phục kênh trước hoặc dùng quy trình xác minh thay thế; revoke reset tokens |
| MFA factor bị chiếm | Gỡ factor trái phép sau xác minh, enroll lại factor an toàn, revoke sessions |

Nếu chỉ thay cost bằng cách rehash **cùng password**, attacker biết password vẫn đăng nhập được. Nếu attacker đã có session, password change đơn thuần cũng có thể không thu hồi session.

### 10.5. Bước 4 — Tìm persistence

Sau khi đổi password/revoke session, kiểm tra:

- MFA factor/passkey mới được thêm.
- Email/phone recovery hoặc forwarding rule bị thay đổi.
- API key, OAuth grant, app password hoặc service account mới.
- Role/group/permission thay đổi.
- Trusted device/remember-me token mới.
- Session khác còn hoạt động ở vùng/thiết bị khác.
- Outbox/automation hoặc tác vụ đã được lên lịch.

Nếu chỉ xử lý credential ban đầu mà bỏ persistence, attacker có thể quay lại qua một con đường khác.

### 10.6. Bước 5 — Khôi phục và xác nhận với chủ tài khoản

Chủ tài khoản cần được xác minh qua kênh an toàn, nhận hướng dẫn đặt password mới, thiết lập MFA/passkey và kiểm tra thiết bị. Thông báo không chứa chi tiết giúp attacker hiểu chính xác biện pháp phòng thủ nội bộ.

### 10.7. Bước 6 — Theo dõi sau khôi phục

Theo dõi trong khoảng thời gian theo risk:

- Login success/failure và session creation mới.
- Recovery channel/MFA changes.
- Password reset lặp lại hoặc request bất thường.
- API key/OAuth grant mới.
- Hoạt động export hoặc thay đổi quyền.
- Cảnh báo từ IdP, email provider và thiết bị nếu được tích hợp.

## 11. Database hash breach: response riêng

Nếu sự cố bắt nguồn từ credential database, cần phân biệt **database bị đọc**, **backup bị lộ**, **pepper/key bị lấy** và **ứng dụng bị xâm nhập có thể đọc password trong memory**.

### 11.1. Các câu hỏi đánh giá

1. Attacker có ciphertext backup hay plaintext dump?
2. Có encoded password hashes và metadata scheme/cost nào?
3. Có salt riêng cho từng record hay dùng salt chung/lỗi thời?
4. Pepper hoặc KMS key có nằm trong cùng phạm vi compromise không?
5. Có log/request body nào chứa password bản rõ?
6. Hash nào dùng MD5/SHA-1/raw SHA-256 hoặc cost quá thấp?
7. Người dùng có tái sử dụng password ở dịch vụ khác không?
8. Có bằng chứng attacker đã crack và đăng nhập hay chưa?

### 11.2. Mức độ ảnh hưởng

| Dữ liệu attacker có | Đánh giá |
| --- | --- |
| Hash Argon2id với cost phù hợp, salt riêng | Vẫn có thể dò offline; chi phí cao hơn nhưng không bằng không |
| bcrypt/scrypt/PBKDF2 legacy | Đánh giá cost, format và giới hạn cụ thể |
| Hash nhanh không salt hoặc salt chung | Rủi ro cao hơn, ưu tiên xử lý |
| Hash + pepper | Lợi ích phụ thuộc pepper có thực sự tách biệt và còn bí mật không |
| Plaintext request logs | Xem như password đã lộ, không dựa vào KDF để giảm nhẹ |
| Session/refresh tokens | Thu hồi token; password reset không thay thế |

### 11.3. Rehash-on-login sau breach

Rehash-on-login có thể nâng record legacy **khi người dùng nhập đúng password**, nhưng không nên là phản ứng duy nhất khi có breach:

- Nếu password được xác định đã lộ, yêu cầu **đổi password**.
- Nếu hash yếu bị lấy và chưa biết password nào bị crack, đánh giá reset theo phạm vi và rủi ro.
- Nếu attacker có session, revoke session/token.
- Nếu pepper bị lộ, xử lý key lifecycle và record phụ thuộc.
- Nếu request body log lộ password, thay password chứ không chỉ tăng KDF cost.

Không chạy batch rehash bằng cách băm lại hash cũ. Không lưu plaintext password trong queue để di trú nền.

## 12. Bảo vệ tài khoản có quyền cao

Tài khoản admin, billing, security operator và service owner có thể gây tác động lớn nếu bị chiếm.

### 12.1. Tách danh tính và quyền

- Dùng tài khoản quản trị riêng cho nhiệm vụ quản trị.
- Áp dụng least privilege và thời hạn quyền cao.
- Yêu cầu phishing-resistant MFA cho thao tác nhạy cảm.
- Dùng approval/dual control cho key rotation, bulk export, account recovery và thay đổi policy.
- Không dùng chung credential giữa người hoặc service.

### 12.2. Step-up và audit

Mỗi hành động nhạy cảm nên có:

- Người/identity thực hiện và scope quyền.
- Thời điểm, nguồn/thiết bị đã phân loại.
- Bằng chứng step-up đã đạt (không log OTP/private key).
- Kết quả và resource bị thay đổi.
- Correlation/operation ID.

Audit event không được chứa password, hash, token hoặc private key. Log cần chống sửa/xóa theo mô hình đe dọa.

### 12.3. Service accounts và machine credentials

Service account có thể không dùng password tương tác nhưng vẫn có secret/API key/certificate. Khi compromise:

- Xác định service, workload và quyền của credential.
- Rotate/revoke key/certificate theo rollout không làm outage ngoài dự kiến.
- Kiểm tra secret trong CI logs, environment dumps và artifact.
- Thu hồi token phát sinh từ credential cũ.
- Rà soát lateral movement và quyền truy cập dữ liệu.

Không đưa machine secret vào password hash database chỉ vì muốn dùng chung bảng user.

## 13. Logging và telemetry trong điều tra compromise

Điều tra cần dữ liệu, nhưng log sai có thể tạo thêm sự cố.

### 13.1. Không ghi các bí mật

Tuyệt đối tránh:

- Password hiện tại/mới, password tạm và confirmation.
- OTP, recovery code, reset/invitation token.
- Session cookie, bearer/refresh token, Authorization header.
- Encoded Argon2id/bcrypt/scrypt/PBKDF2 hash, salt, raw digest.
- Pepper, KMS plaintext key hoặc private key.
- Toàn bộ request body của login/reset/change.

Không tạo `SHA256(password)` làm fingerprint để điều tra; digest nhanh có thể bị dò offline và liên kết người dùng.

### 13.2. Event schema an toàn

Ví dụ dữ liệu giả:

```json
{
  "event": "account.security.signal",
  "signal": "new_recovery_channel",
  "outcome": "step_up_required",
  "risk_band": "elevated",
  "region": "example-region",
  "correlation_id": "example-event-9d1"
}
```

Chỉ dùng enum và label hữu hạn. Định danh account cần thiết cho audit nên nằm trong kho có quyền truy cập/retention riêng, không thành metric label công khai.

### 13.3. Bảo vệ audit trail

- Quyền đọc và quyền sửa/xóa tách biệt.
- Đồng bộ thời gian và correlation ID.
- Append-only hoặc cơ chế chống sửa phù hợp.
- Retention theo mục đích và quy định.
- Cảnh báo khi audit pipeline mất dữ liệu hoặc bị thay đổi.
- Không để operator đang bị nghi ngờ compromise có thể xóa toàn bộ bằng chứng.

## 14. Phòng chống compromise trong quy trình hàng ngày

### 14.1. Password policy

- Chấp nhận passphrase dài và password manager.
- Chặn password phổ biến/đã lộ theo cơ chế được đánh giá.
- Không ép thay password định kỳ một cách máy móc nếu không có căn cứ; yêu cầu đổi khi có dấu hiệu compromise hoặc chính sách rủi ro.
- Không yêu cầu quy tắc thành phần quá phức tạp làm người dùng chọn mẫu dễ đoán.
- Không cắt ngắn password; xác định giới hạn kỹ thuật và Unicode profile rõ ràng.

### 14.2. Password storage

- Dùng Argon2id cho hash mới nếu phù hợp, hoặc KDF được duyệt theo môi trường.
- Salt ngẫu nhiên riêng cho mỗi hash.
- Benchmark work factor theo hạ tầng, đo RAM/CPU và concurrency.
- Lưu encoded hash đầy đủ cùng metadata.
- Verify bằng API chuyên dụng; không hash lại bằng salt mới để so chuỗi.
- Có needs-rehash và migration có CAS sau MATCH.
- Không tạo hash mới bằng MD5/SHA-1/SHA-256 thuần.

### 14.3. Account recovery

- Reset token khó đoán, TTL, purpose binding và one-time consume.
- Không tiết lộ account tồn tại qua response.
- Step-up trước thay recovery channel/MFA.
- Notification tới kênh đã xác minh.
- Help desk có quy trình chống social engineering.

### 14.4. Session hygiene

- Cookie flags đúng, TLS và CSRF/XSS controls.
- Session lifetime và refresh rotation phù hợp.
- Revoke session/token family sau reset/incident.
- Kiểm tra credential version/epoch.
- Re-authenticate cho thao tác nhạy cảm.

## 15. Mẫu playbook theo loại compromise

### 15.1. Credential stuffing suspected

1. Xác nhận pattern nhiều account/source và baseline.
2. Bật/siết rate limit, bot controls và step-up theo risk.
3. Không khóa hàng loạt account chỉ theo một IP chung.
4. Xác định login success sau các đợt mismatch.
5. Yêu cầu đổi password cho account có bằng chứng bị lộ hoặc đăng nhập trái phép.
6. Thông báo và theo dõi session/recovery changes.

### 15.2. Password/hash database exposed

1. Chặn truy cập nguồn và bảo toàn bằng chứng.
2. Xác định hash schemes, cost, salts, backup copies và pepper/key exposure.
3. Đánh giá password reuse, known-breached passwords và tài khoản quyền cao.
4. Buộc reset theo phạm vi rủi ro; rehash legacy sau verify chỉ là một phần migration.
5. Revoke session/token nếu có khả năng attacker đã đăng nhập.
6. Kiểm tra backup/log replicas và thông báo theo nghĩa vụ.

### 15.3. Session cookie stolen

1. Revoke session ID và refresh token family.
2. Thu hồi session khác nếu risk cao hoặc không thể phân biệt.
3. Kiểm tra hành động từ session bị chiếm và persistence.
4. Re-authenticate chủ tài khoản qua kênh tin cậy.
5. Đổi password nếu có dấu hiệu password/session cùng bị lấy.
6. Kiểm tra XSS, malware, proxy/browser extension và cookie handling.

### 15.4. MFA/recovery takeover

1. Tạm chặn thay đổi factor/recovery và các hành động nhạy cảm.
2. Xác minh chủ tài khoản bằng quy trình độc lập, không dựa vào factor nghi bị chiếm.
3. Gỡ factor trái phép, enroll lại passkey/security key hoặc MFA.
4. Thu hồi session và recovery token.
5. Kiểm tra email forwarding, phone porting hoặc help desk actions.
6. Theo dõi login sau khi khôi phục.

## 16. Bài tập tình huống

### Tình huống A: database dùng Argon2id nhưng attacker vẫn login được

Một account có password hash Argon2id mạnh. Attacker đăng nhập thành công từ một thiết bị lạ.

**Phân tích:** Có thể attacker lấy password từ phishing/credential reuse, hoặc lấy session/token. KDF mạnh chỉ làm crack hash tốn kém; nó không ngăn attacker đã biết password. Kiểm tra session, MFA, recovery và hành vi sau login.

### Tình huống B: rehash nhưng không reset password đã lộ

Password của người dùng bị tìm thấy trong breach corpus. Hệ thống chỉ chạy rehash từ bcrypt sang Argon2id sau login.

**Phân tích:** Attacker vẫn biết password bản rõ. Cần yêu cầu chọn password mới, revoke session và kiểm tra reuse; rehash chỉ nâng storage.

### Tình huống C: password đổi nhưng session attacker còn hiệu lực

Người dùng reset password thành công nhưng attacker vẫn truy cập account bằng refresh token cũ.

**Phân tích:** Reset không tự thu hồi token. Revoke session/token family, kiểm tra credential epoch và bảo đảm resource server thực thi revocation.

### Tình huống D: MFA push bị spam

Người dùng nhận nhiều push bất ngờ và cuối cùng nhấn Approve để dừng thông báo.

**Phân tích:** Đây có thể là MFA fatigue. Giới hạn push, number matching/context, cảnh báo, step-up chống phishing và quy trình từ chối/report. Nếu đã approve, revoke session và đánh giá hành động sau login.

### Tình huống E: account recovery email bị đổi

Một email lạ được thêm làm recovery channel, sau đó password reset được yêu cầu.

**Phân tích:** Thay recovery channel là hành động nhạy cảm, cần step-up và notification qua kênh cũ. Tạm dừng reset, xác minh chủ tài khoản, revoke token và điều tra session thực hiện thay đổi.

### Tình huống F: password spraying qua nhiều IP

Limiter theo IP không phát hiện vì botnet dùng nhiều địa chỉ; limiter theo account cũng không đạt ngưỡng do chỉ thử một password/account.

**Phân tích:** Correlate theo account set, source cluster, device signals và thời gian. Kết hợp rate limiting nhiều chiều và risk-based step-up; tránh khóa account hàng loạt dựa trên một heuristic.

### Tình huống G: backup hash cũ bị lộ sau migration

Production đã nâng hết account lên Argon2id, nhưng snapshot cũ chứa PBKDF2 iterations thấp bị tải xuống trái phép.

**Phân tích:** Snapshot vẫn có hash cũ. Đánh giá cracking risk, xác định account/password reuse và reset khi cần. Rehash production không thu hồi bản copy đã lộ.

### Tình huống H: reset token bị replay sau restore

Database được restore từ snapshot trước thời điểm token được consume; token lại có vẻ chưa dùng.

**Phân tích:** Reconcile security event ledger/generation, invalidate token không chắc chắn và không mở traffic trước recovery gate. Token consume phải nguyên tử và one-time.

### Tình huống I: attacker tạo API key để duy trì truy cập

Sau khi chiếm account admin, attacker tạo một API key mới. Đội ngũ chỉ reset password và revoke web session.

**Phân tích:** Persistence qua API key vẫn tồn tại. Kiểm kê key/grant/service credentials, revoke những key không được phép và rà soát quyền đã thay đổi.

### Tình huống J: help desk bị social engineering

Attacker giả danh người dùng, yêu cầu nhân viên support reset MFA vì “mất điện thoại”.

**Phân tích:** Recovery là một phần của authentication. Cần xác minh nhiều yếu tố độc lập, approval cho account nhạy cảm, audit, thông báo kênh cũ và đào tạo chống social engineering.

## 17. Ma trận kiểm thử account security

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Nhiều mismatch trên một account | Rate limit/backoff có trần, không lockout vô hạn |
| Spraying trên nhiều account | Detection correlate, cảnh báo và step-up có kiểm soát |
| Credential stuffing từ nguồn automation | Bot/risk controls và breached-password response |
| Login thành công từ thiết bị mới | Risk evaluation, notification/step-up theo policy |
| MFA push spam | Giới hạn, number matching/context, audit |
| Reset token hết hạn/đã consume | Từ chối, không thay credential |
| Hai request redeem cùng token | Chỉ một transaction thành công |
| Password reset thành công | Hash mới, credential version tăng, session/token revoke theo policy |
| Session cookie bị revoke | Request sau đó bị từ chối ở resource server |
| Refresh token cũ bị replay | Token family revoke hoặc phát hiện reuse |
| Recovery email thay đổi | Step-up, thông báo kênh cũ, audit |
| MFA factor mới được thêm | Step-up và event/notification |
| Hash DB bị lộ | Incident workflow đánh giá KDF/cost/pepper và reset scope |
| KDF OOM | Fail closed, không fallback hash nhanh |
| Hash malformed/unknown scheme | Không thử fallback tùy ý, recovery |
| Rehash-on-login | Chỉ sau MATCH, salt mới, CAS |
| Password bị biết nhưng rehash | Vẫn yêu cầu password change; rehash không được coi là containment |
| Account disable | Session cũ không còn truy cập |
| Backup restore rollback | Password/token/session revocation được reconcile |
| Log/APM | Không có password/hash/OTP/token/cookie |
| Admin action | Step-up/dual control và audit |

### 17.1. Test nguyên tắc không log secret

Dùng canary giả:

```text
TEST_ONLY_PASSWORD_DO_NOT_LOG_5e91
TEST_ONLY_RESET_TOKEN_DO_NOT_LOG_4c22
TEST_ONLY_SESSION_DO_NOT_LOG_8a70
```

Gửi qua login/reset/session test, rồi xác nhận chúng không xuất hiện trong application logs, proxy logs, APM, traces, error tracker hoặc collector. Không dùng secret production làm canary.

## 18. Checklist bảo vệ và ứng phó account compromise

- [ ] Phân loại credential, session, recovery, MFA, database và application compromise.
- [ ] Dùng password KDF chuyên dụng; Argon2id cho hash mới khi phù hợp, salt riêng và cost được benchmark.
- [ ] Không dùng MD5/SHA-1/raw SHA-256 để lưu password; không mã hóa password để giải ngược.
- [ ] Verify bằng encoded hash đã lưu; không hash mới với salt mới rồi so chuỗi.
- [ ] Có needs-rehash/migration với allowlist và CAS; không coi rehash là password reset.
- [ ] Rate limit nhiều chiều, backoff có trần và KDF concurrency control.
- [ ] Phát hiện brute force, password spraying và credential stuffing bằng tín hiệu tương quan.
- [ ] Có MFA/passkey; ưu tiên phương thức chống phishing cho account nhạy cảm.
- [ ] Step-up trước thay password, recovery channel, MFA factor, API key hoặc quyền.
- [ ] Bảo vệ reset/invitation token bằng CSPRNG, TTL, purpose binding và one-time atomic consume.
- [ ] Thu hồi session, refresh token family, remember-me token và OAuth/API credentials khi compromise.
- [ ] Dùng credential version/session epoch nếu cần revoke tập trung; kiểm tra consistency đa vùng.
- [ ] Kiểm tra recovery channel và persistence sau khi khôi phục account.
- [ ] Không log password, hash, salt, pepper, OTP, reset token, cookie hoặc request body.
- [ ] Có audit trail chống sửa/xóa và quyền truy cập theo least privilege.
- [ ] Có incident playbook cho credential stuffing, hash breach, session theft và MFA/recovery takeover.
- [ ] Khi password bản rõ đã lộ, yêu cầu đổi password; rehash cùng password không đủ.
- [ ] Khi hash DB/backup bị lộ, đánh giá scheme/cost, pepper/key exposure, password reuse và backup copies.
- [ ] Restore database phải reconcile password changes, account disable, token consume và session revocation.
- [ ] Kiểm thử one-time token, race, CAS, session revocation, KDF resource errors và no-secret logging.
- [ ] Theo dõi sau incident và kiểm tra persistence như API key, OAuth grant, MFA factor và recovery changes.

**Kết luận:** **Account compromise** không chỉ là một mật khẩu bị đoán. Attacker có thể chiếm session, MFA, recovery channel, API key hoặc lợi dụng backup/database bị lộ. Password hashing với **Argon2id, bcrypt, scrypt hoặc PBKDF2**, salt riêng và work factor phù hợp làm giảm nguy cơ dò đoán ngoại tuyến, nhưng không ngăn phishing, credential stuffing bằng password đã biết hoặc token replay. Bảo vệ tài khoản cần kết hợp **phát hiện hành vi, rate limiting, MFA/passkey, session revocation, recovery an toàn, logging không chứa bí mật và incident response có kiểm thử**. Khi xử lý compromise, hãy thay đúng bí mật đã lộ, thu hồi mọi quyền đã cấp và loại bỏ persistence để attacker không thể quay lại.
