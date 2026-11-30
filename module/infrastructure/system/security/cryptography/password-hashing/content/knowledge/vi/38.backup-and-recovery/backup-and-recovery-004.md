# Restore vào non-production

Một nhóm phát triển cần khôi phục bản backup database production để tái hiện lỗi đăng nhập. Backup có bảng `auth.password_credentials` với verifier Argon2id, salt, work factor, trạng thái MFA, reset grant, refresh token và thông tin tài khoản thật. Nếu chỉ restore database rồi mở staging cho kỹ sư dùng, môi trường non-production có thể trở thành **một bản sao chứa đầy đủ tài sản xác thực của production**. Người có quyền đọc staging có thể lấy password verifier để dò đoán ngoại tuyến; một token còn hiệu lực có thể bị replay; ứng dụng staging có thể gửi email reset hoặc gọi webhook thật.

**Restore vào non-production** là quy trình khôi phục dữ liệu backup sang development, test, QA hoặc staging với các kiểm soát để **không làm lộ, tái kích hoạt hoặc sử dụng nhầm credential và dữ liệu production**. Với module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, đây là một phần quan trọng của vòng đời lưu và xác minh mật khẩu: password verifier, salt, tham số Argon2id/bcrypt/scrypt/PBKDF2, MFA và session state phải được xử lý đúng sau restore. Mục tiêu là tạo một môi trường đủ dữ liệu để kiểm thử hành vi, nhưng có ranh giới quyền, bí mật và kết nối riêng.

Bài **“Restore vào non-production”** thuộc chương **Backup và khôi phục**. Nội dung đi qua threat model, phân loại dữ liệu, thứ tự restore, làm sạch/giả danh, xử lý password hash và token, cô lập môi trường, thay secret, vô hiệu hóa outbound integrations, xác minh sau restore và ứng phó khi dữ liệu production bị lộ.

## 1. Vì sao restore production backup vào staging có rủi ro cao?

Backup là ảnh chụp dữ liệu tại một thời điểm. Nó thường giữ nguyên cả những thông tin mà ứng dụng đã thay đổi hoặc thu hồi sau đó:

- Password verifier cũ, gồm thuật toán, salt, cost và derived hash.
- Credential version, forced-change flag, account status và security event.
- TOTP seed, recovery code verifier, WebAuthn credential metadata và factor binding.
- Reset token/grant, invitation token, refresh token, session ID hoặc digest của chúng.
- API key, integration secret, webhook signing secret, OAuth refresh token và service credentials.
- Email, số điện thoại, địa chỉ, thông tin định danh và dữ liệu hành vi thật.
- Audit trail, lịch sử login, IP, thiết bị và metadata có thể hỗ trợ reconnaissance.

**Password verifier không phải plaintext nhưng vẫn là dữ liệu nhạy cảm.** Khi một attacker có verifier và salt, họ có thể thử password offline mà không đi qua rate limiter của production. Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt riêng và work factor phù hợp làm tăng chi phí đoán; chúng không biến verifier thành dữ liệu vô hại. Nếu backup được restore sang staging có nhiều developer, extension hoặc công cụ debug, phạm vi người có thể tiếp cận hash đã mở rộng.

### Các đường rủi ro sau restore

| Đường rủi ro | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Password cracking offline** | Dev đọc bảng credential hoặc dump SQL | Có thể thử mật khẩu người dùng trên máy riêng |
| **Session/token replay** | Staging chứa refresh token hoặc session chưa hết hạn | Có thể truy cập hệ thống thật nếu token vẫn được chấp nhận |
| **MFA secret reuse** | TOTP seed thật được restore và hiển thị cho QA | Tạo mã dùng được cho account production |
| **Password reset email thật** | Job staging gửi reset link đến email khách hàng | Gây nhầm lẫn, phishing-like message hoặc chiếm account nếu flow sai |
| **Outbound API thật** | Staging gọi payment, SMS, identity provider hoặc webhook production | Tạo giao dịch/gửi thông báo/đổi dữ liệu thật |
| **Privilege reuse** | DB role hoặc cloud secret production được copy | Staging có thể truy cập production resources |
| **Backup leakage** | Snapshot, dump hoặc artifact restore được lưu trong thư mục chung | Tăng số bản sao dữ liệu nhạy cảm |
| **Data re-identification** | Giả danh email nhưng giữ ID, timestamp, IP và quan hệ thật | Có thể suy ra người dùng ban đầu |
| **Security control bị reset** | Staging xóa forced-change/MFA để tiện test | Kết quả kiểm thử không còn phản ánh hành vi bảo mật |

**Restore thành công về mặt kỹ thuật không đồng nghĩa môi trường đã an toàn để sử dụng.** Chỉ mở quyền cho người dùng non-production sau khi hoàn tất các bước cô lập, làm sạch dữ liệu, thay secret và kiểm tra.

## 2. Threat model và mục tiêu bảo vệ

Trước khi chạy restore, xác định ai có thể truy cập backup, môi trường đích và các hệ thống được kết nối:

| Chủ thể | Khả năng | Kiểm soát cần có |
| --- | --- | --- |
| Developer/QA | Đọc DB, shell, logs, artifact | Dữ liệu đã được làm sạch, least privilege, access audit |
| CI/CD runner | Tải backup, chạy migration/seed | Workload identity riêng, ephemeral workspace, không giữ artifact lâu |
| DBA/SRE | Restore, tạo role, cấu hình network | Approval, break-glass, audit độc lập |
| Extension/debug tooling | Dump object, gửi telemetry | Tắt hoặc kiểm soát extension, redact và giới hạn outbound |
| Staging application | Gọi mail/SMS/payment/OAuth | Mock/sandbox endpoint, deny egress mặc định |
| Attacker có được backup | Thử password offline | Không dùng verifier production trong non-production nếu không thật sự cần |
| Người có token production | Replay session/refresh token | Không copy token; revoke/rotate nếu đã restore ngoài ý muốn |

Các mục tiêu tối thiểu:

1. **Confidentiality:** không để người non-production đọc dữ liệu/credential production không cần thiết.
2. **Credential isolation:** password, MFA, reset và session của staging không thể xác thực vào production.
3. **Environment isolation:** network, IAM, secrets, databases và external integrations không trộn lẫn.
4. **Integrity:** dữ liệu sau sanitize vẫn giữ các quan hệ cần thiết cho test, không tạo ra account/quyền ngoài ý muốn.
5. **Traceability:** biết ai yêu cầu, ai phê duyệt, backup nào được dùng, ai restore và bước sanitization nào đã chạy.
6. **Repeatability:** quy trình có thể chạy lại và kiểm tra, không phụ thuộc vào thao tác tay không ghi nhận.
7. **Recoverability:** nếu restore/sanitization thất bại, môi trường đích không được mở cho người dùng và dữ liệu trung gian được xử lý an toàn.

## 3. Phân biệt loại môi trường non-production

Không phải mọi môi trường non-production đều cần cùng mức dữ liệu:

| Môi trường | Mục đích | Dữ liệu phù hợp |
| --- | --- | --- |
| **Local development** | Lập trình và debug | Synthetic data, fixture; tránh production dump |
| **CI/unit test** | Test logic lặp lại | Synthetic deterministic data, password test không dùng thật |
| **Integration test** | Kiểm tra DB, KDF, queue, MFA mock | Synthetic hoặc dữ liệu đã giả danh có kiểm soát |
| **QA/UAT** | Kiểm thử quy trình gần thực tế | Dataset đã sanitize, account test và secret riêng |
| **Staging/pre-production** | Kiểm thử cấu hình/triển khai | Dữ liệu đã giảm thiểu, token/secret riêng; không mặc định cần verifier production |
| **Forensic/incident lab** | Điều tra sự cố đặc biệt | Có thể cần bản sao nguyên trạng nhưng là môi trường **restricted**, không phải staging thông thường |

**Không dùng tên “staging” để suy ra quyền được truy cập production data.** Nếu một nhóm thật sự cần bản sao nguyên trạng để điều tra, hãy xem đó là một môi trường nhạy cảm với quyền hạn, network, logging, retention và phê duyệt riêng. Không mở nó như môi trường QA chung.

## 4. Phân loại trường trước khi restore

Tạo inventory cho bảng, cột, object storage và các dịch vụ liên quan. Với password hashing, phân biệt những thành phần sau:

| Dữ liệu | Ví dụ | Cách xử lý mặc định cho non-production |
| --- | --- | --- |
| **Plaintext password** | Có trong dump lỗi, import file hoặc test fixture | Không bao giờ đưa vào; xóa khỏi artifact và điều tra nguồn |
| **Password verifier** | Argon2id PHC, bcrypt hash, scrypt/PBKDF2 salt + derived key | Thay bằng verifier của account test hoặc synthetic credential; chỉ giữ khi có nhu cầu điều tra được duyệt |
| **Salt** | Salt trong PHC hoặc cột riêng | Không bí mật, nhưng gắn với verifier; không cần giữ nếu thay verifier |
| **Work factor metadata** | Argon2id `m,t,p`, bcrypt cost, scrypt `N,r,p`, PBKDF2 iterations | Có thể giữ policy/version để test migration; không cần giữ hash production |
| **Pepper/key ID** | Phiên bản key ở secret manager | Không restore secret; dùng key riêng non-production |
| **TOTP seed/recovery code** | MFA secret và recovery verifier | Xóa/thay bằng factor test; không giữ seed production |
| **Password reset/invitation token** | Raw token hoặc digest | Vô hiệu hóa mọi grant production; tạo token test mới |
| **Session/refresh token** | Session digest, refresh token family | Revoke/clear, reset session state |
| **Account/profile PII** | Email, phone, address | Synthetic/tokenize/generalize theo mục đích và khả năng re-identification |
| **Role/permission** | Admin, support, tenant owner | Chuyển về role non-production; không cấp quyền production |
| **Audit/log history** | IP, user agent, actor, request metadata | Giảm thiểu, giả danh hoặc loại bỏ trường không cần |
| **Integration credentials** | SMTP, OAuth, payment, webhook | Không restore; thay bằng sandbox/mock secret |

**Không chỉ sanitize bảng `users`.** Credential có thể nằm trong schema khác, bảng lịch sử, bảng archive, queue, outbox, JSON column, cache dump hoặc object storage. Inventory cần bao gồm quan hệ và đường sao chép.

## 5. Restore pipeline an toàn: cô lập trước, làm sạch trước khi mở

Một trình tự tham khảo:

```mermaid
flowchart TD
    A[Request restore + approval] --> B[Chọn backup, xác minh nguồn và checksum]
    B --> C[Tạo isolated non-prod target]
    C --> D[Restore vào network restricted]
    D --> E[Disable application workers / outbound integrations]
    E --> F[Run schema inventory + sanitization]
    F --> G[Replace credentials, sessions, MFA and secrets]
    G --> H[Validate no production access or secrets]
    H --> I[Run functional/security smoke tests]
    I --> J{All checks pass?}
    J -->|No| K[Keep quarantined, investigate or destroy]
    J -->|Yes| L[Grant scoped non-prod access]
    L --> M[Audit, retention and cleanup]
```

**Thứ tự quan trọng:**

1. Chuẩn bị môi trường đích có network/IAM tách biệt **trước** khi nạp dữ liệu.
2. Restore khi ứng dụng, scheduler, queue consumers và outbound workers đang **tắt hoặc bị chặn**.
3. Chạy sanitization trước khi cấp quyền truy cập cho developer/QA hoặc bật ứng dụng.
4. Thay/revoke token, session, MFA, secret và integration credentials.
5. Kiểm tra bằng truy vấn và thử nghiệm kết nối âm tính rằng staging không thể xác thực vào production.
6. Chỉ mở dịch vụ sau khi các kiểm tra bắt buộc đạt và có audit event.

Nếu restore job tự động chạy startup hooks gửi email, phát event, chạy webhook hoặc xử lý queue ngay khi DB sẵn sàng, nó có thể tác động production **trước khi sanitizer kịp chạy**. Cần tắt những worker này bằng cấu hình môi trường và network policy, không dựa vào lời hứa “chúng tôi sẽ chạy sanitize ngay sau”.

## 6. Xác minh backup và chuỗi cung ứng artifact

Trước restore, xác minh:

- Backup đến từ nguồn được phép, đúng database/tenant/snapshot/time range.
- Checksum hoặc signature được xác minh theo quy trình, artifact không bị thay.
- Người yêu cầu và người phê duyệt được ghi nhận.
- Backup có phân loại dữ liệu, retention và quyền tải rõ ràng.
- Kênh tải và nơi lưu tạm được bảo vệ, mã hóa theo policy.
- Artifact không nằm trong thư mục public, shared drive mở rộng hoặc workspace CI có nhiều job không liên quan.
- Bản sao tạm, file dump, WAL/PITR segments và log chứa dữ liệu credential có kế hoạch cleanup.

**Checksum chứng minh tính toàn vẹn so với giá trị checksum đã biết, không chứng minh dữ liệu đã được sanitize hoặc nguồn backup có quyền sử dụng.** Nếu attacker kiểm soát cả backup và checksum, cần xác minh qua trust chain độc lập.

### Không đưa dump nguyên trạng vào repository

Không commit SQL dump, PHC verifier, TOTP seed, reset token hoặc production PII vào Git để “mọi người có thể tái tạo staging”. Repository thường có lịch sử, clone, fork, CI artifact và nhiều bản sao. Nếu cần reproducible test, lưu **script sanitizer và synthetic fixtures**, không lưu bản dump credential thật.

## 7. Cô lập môi trường đích trước khi restore

Non-production phải có boundary riêng:

| Thành phần | Kiểm soát |
| --- | --- |
| **Cloud account/project/subscription** | Tách theo environment; không dùng chung quyền admin mặc định |
| **VPC/VNet/subnet** | Không route trực tiếp vào production database hoặc internal admin endpoints |
| **IAM/workload identity** | Role riêng, chỉ resource non-production |
| **Database principal** | Role riêng; không copy production connection string |
| **Secret manager/KMS** | Namespace/key riêng; không mount secret production |
| **DNS/service discovery** | Tên miền và service endpoint non-production, tránh nhầm production |
| **Outbound network** | Deny by default; chỉ allow sandbox/mock endpoints |
| **Mail/SMS/push** | Sink mailbox, fake provider hoặc sandbox credentials |
| **Payment/identity/webhook** | Mock server hoặc sandbox tenant |
| **CI/CD** | Environment approval, ephemeral credentials, không lưu backup lâu |
| **Monitoring/logging** | Project/tenant riêng, redaction, không phát credential production vào telemetry |

### Egress deny-by-default

Chỉ thay `SMTP_HOST` trong `.env` không đủ nếu code có đường gọi HTTP trực tiếp. Cần network egress policy ở firewall/security group/service mesh hoặc proxy cho phép rõ các đích sandbox đã duyệt. Nếu ứng dụng staging bị chiếm, attacker không nên có đường tới production DB, secret manager, payment gateway hay mail provider.

**Không chỉ dựa vào application flag `ENV=staging`**: một cấu hình sai hoặc biến môi trường bị override có thể làm app dùng production endpoint. Kết hợp IAM, network và secret boundary để lỗi cấu hình không tự mở quyền.

## 8. Xử lý password verifier sau restore

Đây là điểm đặc thù của module password hashing.

### Phương án mặc định: thay verifier production bằng credential test

Với QA/dev/staging, thường không cần người dùng thật đăng nhập bằng password thật. Một quy trình tốt:

1. Xác định tất cả bảng/cột chứa password verifier và lịch sử verifier.
2. Thay verifier cho account test bằng hash được tạo trong **non-production** bằng Argon2id policy hiện hành.
3. Với account không cần đăng nhập, vô hiệu hóa password credential hoặc gắn trạng thái không thể đăng nhập.
4. Xóa/revoke reset grant, invitation token, recovery code và session cũ.
5. Dùng password test được quản lý riêng; không tái sử dụng password production hoặc secret thật.
6. Nếu cần test migration bcrypt/scrypt/PBKDF2, tạo fixture tổng hợp bằng các thư viện chính thức và cost được định nghĩa, không copy verifier người dùng thật.

**Không tạo một verifier chung cho mọi account test bằng cùng salt cố định.** Dùng API password hasher để sinh salt riêng từng verifier. Một số fixture có thể deterministic cho unit test nếu chỉ chứa password/hash tổng hợp và không được dùng trong môi trường có tài khoản thật; phải đánh dấu rõ là test-only.

### Khi nào cần giữ verifier production?

Chỉ trong môi trường điều tra hoặc tương thích rất đặc biệt, khi có mục tiêu cụ thể không thể đạt bằng synthetic data. Khi đó:

- Có phê duyệt bằng văn bản, người chịu trách nhiệm và phạm vi/thời hạn.
- Môi trường là **restricted forensic lab**, không phải staging chung.
- Tách identity, network, storage, audit sink và quyền người đọc.
- Mã hóa và giới hạn truy cập backup/restore; cấm export raw verifier.
- Không chạy password cracking hoặc xử lý password người dùng ngoài phạm vi được phép.
- Có kế hoạch destroy bản sao và backup phụ theo retention/incident hold.
- Đánh giá rủi ro password reuse và yêu cầu đổi password nếu verifier bị truy cập trái phép.

**Đừng giữ verifier thật chỉ vì “có thể sau này cần test”.** Cần chỉ rõ test case nào đòi hỏi chúng và vì sao synthetic/metadata không đáp ứng.

## 9. Tạo verifier test an toàn bằng Argon2id

Ví dụ Python dùng `argon2-cffi`. Thư viện tự sinh salt cho mỗi hash:

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


# LAB configuration: benchmark và duyệt lại trước khi dùng trong sản phẩm.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Chỉ password tổng hợp dành cho non-production.
test_password = "NonProd-Only-Example-Password!"

test_verifier_a = hasher.hash(test_password)
test_verifier_b = hasher.hash(test_password)

# Salt ngẫu nhiên riêng làm hai verifier khác nhau.
assert test_verifier_a != test_verifier_b
assert hasher.verify(test_verifier_a, test_password)
assert hasher.verify(test_verifier_b, test_password)

# Không print verifier hoặc password vào log CI.
```

**Không đưa `test_verifier_a` vào audit log**; bảng credential non-production cũng cần ACL và retention. Cấu hình `memory_cost=65536` chỉ là ví dụ để minh họa, không phải một chuẩn áp dụng cho mọi staging. Môi trường test có thể cần cost thấp hơn để chạy nhanh, nhưng phải đánh dấu rõ và **không được nhầm với policy production**. Với test hiệu năng/security, cần một bộ cấu hình riêng được duyệt.

### Test các thuật toán legacy

Nếu cần kiểm thử migration, hãy tạo fixture bằng đúng adapter:

- bcrypt: `bcrypt.gensalt()` và `bcrypt.hashpw()` với test password phù hợp giới hạn đầu vào của implementation.
- scrypt: CSPRNG salt riêng và metadata `N,r,p`.
- PBKDF2: CSPRNG salt riêng, PRF/iterations/derived key length.
- Argon2id: PHC tự mô tả do thư viện sinh.

Không tạo hash giả bằng cách đổi prefix hoặc sửa tham số PHC. Không coi một chuỗi trông giống `$argon2id$...` là verifier hợp lệ.

## 10. Sanitization: thay credential, không chỉ xóa password hash

Một bản restore an toàn cần xử lý **toàn bộ vòng đời xác thực**, không chỉ password verifier:

| Thành phần | Hành động sau restore |
| --- | --- |
| Password verifier | Thay bằng verifier test riêng hoặc vô hiệu hóa credential |
| Credential version | Đặt version non-production mới theo schema/policy |
| Password change timestamp | Ghi nhận mốc tạo credential test, không giả vờ user vừa đổi password thật |
| Forced-change/compromise flags | Giữ nếu cần test; nếu reset trạng thái cho fixture, phải có policy và account test rõ |
| MFA binding | Xóa/thay binding production; tạo authenticator test mới |
| TOTP secret | Thay bằng secret test chỉ có ở non-production |
| Recovery codes | Vô hiệu hóa; sinh bộ test mới nếu cần |
| Reset/invitation grants | Xóa/revoke toàn bộ grant đã restore |
| Sessions/refresh tokens | Thu hồi, xóa hoặc đổi session namespace |
| API/OAuth/webhook secrets | Thay bằng secret non-production; revoke bản production nếu có khả năng đã lộ |
| Service accounts/DB roles | Thay bằng principal non-production và quyền tối thiểu |
| Audit trail | Giữ phần cần cho test sau khi giả danh/giảm thiểu; không để token/hash cũ tồn tại |

**Đừng chỉ xóa cột password_verifier rồi giữ reset token và refresh token.** Kẻ có token vẫn có thể truy cập production dù password đã bị thay. Ngược lại, xóa mọi credential nhưng vẫn giữ production MFA seed hoặc API key cũng không giải quyết rủi ro.

### Thứ tự làm sạch trong môi trường đã quarantine

1. Chặn app/worker và egress.
2. Tạo account/service role non-production; đổi DB password/connection secret.
3. Thu hồi hoặc xóa session/refresh token/reset/invitation/recovery grants.
4. Thay password verifier và MFA credential cho account test; disable account không dùng.
5. Thay integration secret, webhook signing keys, OAuth client secrets, API keys.
6. Giả danh PII, audit identifiers, email/phone và dữ liệu liên kết.
7. Đặt auth epoch/session version mới theo policy và xác minh mọi token cũ bị từ chối.
8. Chạy kiểm tra tìm credential/secret còn sót; chỉ sau đó mới bật ứng dụng.

Nếu có một hệ thống token opaque hoặc JWT được xác minh bởi production, **đổi auth_epoch trong database non-production không làm production tự biết token đã được copy**. Cần không copy token, và nếu token production có thể đã bị lộ ra ngoài, xử lý thu hồi tại production theo incident policy.

## 11. SQL minh họa: làm sạch credential trong transaction

Schema thực tế khác nhau giữa ứng dụng, vì vậy ví dụ dưới chỉ minh họa **ý tưởng và thứ tự**, không phải script chạy nguyên trạng trên mọi database. Giả định có các bảng password, MFA, session và reset grant:

```sql
-- Chạy trong DB non-production đã quarantine.
-- Trước khi chạy, xác minh đúng database/cluster và backup nguồn.
-- Không dùng connection string production.

BEGIN;

-- 1. Vô hiệu hóa các grant/reset/session đã restore.
UPDATE auth.password_reset_grants
SET consumed_at = CURRENT_TIMESTAMP,
    revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

UPDATE auth.refresh_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

UPDATE auth.login_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

-- 2. Gỡ MFA binding production.
-- Không giữ TOTP secret cũ để QA "tiện đăng nhập".
DELETE FROM auth.totp_credentials;
DELETE FROM auth.webauthn_credentials;
DELETE FROM auth.recovery_code_verifiers;

-- 3. Mỗi account test có verifier riêng được tạo trong non-production.
-- test_fixture_credentials được tạo từ synthetic password fixtures;
-- mỗi lần hasher.hash() tự sinh salt riêng cho từng account.
UPDATE auth.password_credentials AS pc
SET password_verifier = fixture.password_verifier,
    input_policy = fixture.input_policy,
    credential_version = pc.credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
FROM test_fixture_credentials AS fixture
WHERE pc.account_id = fixture.account_id;

-- 4. Disable password credential cho account không cần đăng nhập.
UPDATE auth.accounts
SET password_login_disabled = TRUE
WHERE account_id NOT IN (
    SELECT account_id FROM test_fixture_accounts
);

-- Loại bỏ verifier production khỏi account không cần đăng nhập.
-- Nếu schema cần giữ credential row, thay bằng cơ chế disabled/NULL
-- đã được thiết kế; không để PHC production nằm lại chỉ vì account bị khóa.
DELETE FROM auth.password_credentials AS pc
WHERE NOT EXISTS (
    SELECT 1
    FROM test_fixture_accounts AS fixture
    WHERE fixture.account_id = pc.account_id
);

-- Chỉ bật password login cho account fixture đã được duyệt.
UPDATE auth.accounts
SET password_login_disabled = FALSE
WHERE account_id IN (
    SELECT account_id FROM test_fixture_accounts
);

-- 5. Reset session epoch để mọi fixture bắt đầu từ state mới.
UPDATE auth.account_security_state
SET auth_epoch = auth_epoch + 1,
    security_event_version = security_event_version + 1
WHERE account_id IN (
    SELECT account_id FROM auth.accounts
);

COMMIT;
```

**Các lưu ý bắt buộc trước khi chuyển ví dụ thành script thật:**

- Tên bảng/cột, khóa ngoại, thứ tự update/delete và chính sách giữ lịch sử phải được điều chỉnh theo schema thực tế.
- Không giả định test_fixture_accounts tồn tại hoặc có thể được xác định chỉ bằng email pattern; danh sách account test cần được quản lý đáng tin cậy.
- Mỗi fixture.password_verifier phải là verifier hợp lệ được tạo bằng password hashing library; **không dùng chung một PHC/salt cho mọi account** và không nhận verifier do client tự cung cấp.
- Account không dùng phải không còn password verifier production trong current table; chỉ đặt cờ disabled mà giữ PHC cũ vẫn để lại dữ liệu có thể dò đoán offline.
- Nếu schema có foreign key/partition/audit trigger, cần hiểu cascade và event side effects. Có thể cần disable worker, không tùy tiện disable trigger bảo mật.
- Transaction lớn có thể tạo lock/bloat; chia batch theo kế hoạch nếu cần, nhưng giữ môi trường quarantine xuyên suốt.
- Không log SQL bind values có chứa PHC. Query log/debug logging phải được cấu hình/redact trước.
- Nếu transaction thất bại, không mở app. Giữ trạng thái quarantine, sửa script và chạy lại theo quy trình idempotent đã thiết kế.
- Một số bảng history/archive có thể vẫn giữ verifier/token cũ; cần inventory và xử lý chúng, không chỉ bảng current state.

### Vì sao không dùng TRUNCATE toàn bộ bảng auth?

TRUNCATE có thể phá foreign key, audit trail, identity mapping và fixture quan hệ cần cho test. Một số bảng cần giữ schema/record để kiểm thử; một số dữ liệu phải được thay hoặc disable chứ không xóa. Hãy quyết định theo **data classification và test requirement**, sau đó dùng thao tác có kiểm tra số dòng và audit. Không dùng lệnh xóa rộng chỉ để “chắc chắn sạch”.

## 12. Token, session và reset grant: vô hiệu hóa có chủ đích

Một số token có thể tiếp tục hợp lệ sau khi restore vì chữ ký/secret của chúng vẫn đúng:

| Loại token/state | Rủi ro khi restore | Xử lý non-production |
| --- | --- | --- |
| Opaque session token | Session thật còn sống trong DB hoặc session store | Revoke/clear; đổi signing/session secret; không copy token |
| JWT access token | Có thể được verify offline bằng production signing key cho tới exp | Không restore signing key; dùng issuer/audience/key riêng; reject token production |
| Refresh token | Có thể đổi lấy access token mới | Revoke toàn bộ family; rotate client secret |
| Password reset token | Có thể đặt lại password account thật | Mark consumed/revoked; đổi token HMAC/pepper nếu dùng |
| Invitation/enrollment token | Có thể kích hoạt account thật | Revoke và tạo invitation test mới |
| Recovery code | Có thể bypass một factor | Xóa verifier hoặc tạo bộ test mới |
| API key/service token | Có thể gọi API production | Không restore; revoke nếu có nguy cơ lộ |
| Webhook signing secret | Staging có thể tạo chữ ký được production tin | Thay secret và endpoint riêng |

**Xóa record session trong DB staging không vô hiệu hóa token production** nếu token được ký bằng secret production và resource server production vẫn chấp nhận. Cách an toàn là **không mang signing/verification secret production sang staging**, dùng key/issuer/audience riêng và không để staging kết nối production identity service. Nếu token production bị copy, thực hiện revocation/rotation ở production theo thiết kế token.

### Kiểm tra JWT isolation

Một kiểm tra sau restore nên chứng minh:

- Staging chỉ tin issuer và key non-production.
- Production không tin issuer/key staging.
- Audience staging và production khác nhau, được kiểm tra ở resource server.
- Signing private key production không có trong filesystem, env, secret manager mount hoặc CI artifact non-production.
- JWKS/cache key không trộn lẫn environment.
- Access/refresh token đã restore không tạo được session ở staging hoặc production.

Không chỉ đổi JWT_SECRET trong một file config mà quên key trong secret manager, Kubernetes secret, CI variables, backup table hoặc một service khác.

## 13. MFA và authenticator sau restore

MFA thường có dữ liệu nhiều loại:

- TOTP shared secret cần được giữ bí mật.
- WebAuthn credential ID và public key metadata có thể được dùng để nhận diện authenticator; private key thường ở authenticator của người dùng, nhưng binding production vẫn không nên được xem là fixture đăng nhập staging.
- Recovery code thường được lưu dưới dạng verifier/hash; chúng là credential dùng một lần.
- Trạng thái mfa_enabled, mfa_required, factor_set_version và trusted-device metadata ảnh hưởng luồng xác thực.

Mặc định:

1. **Không giữ TOTP seed production** trong staging.
2. Xóa/revoke recovery code và token enroll đã restore.
3. Gỡ binding WebAuthn production khỏi account test hoặc thay bằng credential test được đăng ký trên origin non-production.
4. Dùng MFA sandbox/test authenticator riêng.
5. Nếu test migration MFA, tạo fixture tổng hợp và kiểm thử parser/state transition, không copy seed thật.
6. Kiểm tra forced MFA và recovery policy không bị tắt ngoài ý muốn.

### TOTP seed và mã test

Không đưa TOTP seed vào .env chung, source code, issue tracker hoặc audit log. Nếu test cần seed cố định cho vector unit test, dùng **test-only fixture** không liên quan tài khoản thật và chỉ chạy trong môi trường test cô lập. Production seed phải được bảo vệ bằng secret management/encryption phù hợp; backup có chứa seed vẫn là tài sản nhạy cảm.

Nếu staging gửi mã TOTP qua kênh thật hoặc dùng identity provider production, test có thể vô tình kích hoạt factor của người dùng thật. Tách issuer, account, origin, redirect URI và endpoint cho non-production.

## 14. Secret và integration: thay toàn bộ, không chỉ database password

Sau restore, ứng dụng có thể lấy secret từ nhiều nguồn ngoài database:

| Nguồn | Secret/endpoint cần thay |
| --- | --- |
| Environment variables | DB URL, SMTP, OAuth, JWT signing, API key |
| Secret manager | KMS key alias, pepper, service credential, webhook key |
| Kubernetes/containers | Secret objects, service account, mounted files |
| CI/CD | Environment variables, deploy token, artifact credentials |
| Database tables | Integration secret, OAuth refresh token, webhook signing secret |
| Queue/outbox | Pending messages có thể gửi reset/email/payment |
| Config repository | Endpoint, DNS, issuer, redirect URI, bucket name |
| Monitoring/telemetry | Export destination, error-reporting DSN, log credentials |
| Backup/restore tooling | Cloud credentials và temporary download links |

**Không copy production pepper sang staging** chỉ để xác minh password hash thật. Nếu test cần pepper behavior, tạo key riêng non-production và verifier test mới bằng key đó. Pepper không thay salt, và không thể rotate pepper cho verifier cũ bằng cách sửa metadata mà không có password đúng hoặc quy trình reset.

### Disable outbound side effects

Tối thiểu phải kiểm soát:

- Email/SMS/push: sink hoặc sandbox; không gửi tới user thật.
- Payment/billing: sandbox credentials, không có route tới production endpoint.
- Webhook: URL allowlist; không replay event production.
- OAuth/SSO: client ID/secret, redirect URI, issuer và tenant riêng.
- Identity proofing/KYC: mock hoặc sandbox account.
- Analytics/telemetry: project riêng, không gửi PII/hash.
- Queue consumer/scheduler: tắt trong restore, bật lại sau sanitization và kiểm tra.

**Không chỉ purge queue sau khi app đã chạy.** Consumer có thể đã xử lý một message trước khi purge; cần chặn worker/network trước restore.

## 15. PII sanitization và giả danh có kiểm soát

Credential không phải dữ liệu duy nhất cần bảo vệ. Email/phone/ID có thể giúp attacker thử password reuse hoặc gửi phishing. Cần xác định dữ liệu tối thiểu để tái hiện bug:

| Kỹ thuật | Mục đích | Giới hạn |
| --- | --- | --- |
| **Synthetic data** | Sinh account/tenant/order hoàn toàn giả | Có thể không tái hiện phân phối dữ liệu production |
| **Tokenization** | Thay identifier bằng token ổn định để giữ quan hệ | Mapping vault vẫn là dữ liệu nhạy cảm; tách quyền |
| **Pseudonymization** | Thay email/ID bằng giá trị giả nhưng nhất quán | Vẫn có thể re-identify qua metadata/quan hệ |
| **Generalization** | Làm thô timestamp/tuổi/địa chỉ/khu vực | Có thể giảm độ chính xác của test |
| **Suppression** | Xóa cột/record không cần | Có thể phá foreign key hoặc test coverage |
| **Masking** | Che một phần giá trị hiển thị | Giá trị gốc vẫn tồn tại trong DB, không đủ nếu mục tiêu là giảm quyền đọc |

**Masking giao diện không phải sanitization dữ liệu.** Nếu cột vẫn chứa email thật và developer có quyền SQL, họ có thể đọc nguyên giá trị. Phải thay hoặc xóa dữ liệu ở storage layer theo mục tiêu, không chỉ hiển thị p***@example.com.

### Duy trì quan hệ dữ liệu mà không giữ danh tính thật

Ví dụ, thay email bằng một giá trị tổng hợp ổn định:

```text
Production:
    account_id = 9182
    email = customer.real@example.com
    tenant_id = 51

Non-production:
    account_id = 9182 (hoặc ID test được ánh xạ)
    email = user-0009182@example.test
    tenant_id = 51 (hoặc tenant giả)
```

Đây chỉ là minh họa. Nếu giữ account ID, timestamp, IP, tổ chức và lịch sử liên quan, vẫn có thể nhận diện người thật. Domain .test dành cho kiểm thử; không dùng domain có thể gửi tới hộp thư khách hàng. Với identifier cần khớp giữa bảng, dùng mapping/tokenization có kiểm soát và **không đưa mapping secret vào staging**.

## 16. Phân quyền sau restore

Không restore nguyên trạng các DB role, grants hoặc application permissions từ production rồi cấp quyền rộng cho nhóm test:

1. Tạo principal database non-production riêng.
2. Thu hồi quyền superuser/owner không cần thiết và quyền truy cập production.
3. Tách read/write role; không cấp quyền đọc password_verifier cho reporting/helpdesk.
4. Tạo role QA/developer theo nhiệm vụ; hạn chế export và backup download.
5. Không dùng production workload identity hoặc service account trong pod staging.
6. Kiểm tra quyền cloud, KMS, object storage, queue, cache, secret manager và CI runner.
7. Bật audit cho thao tác restore, sanitize, quyền và export.

Nếu ứng dụng cần test luồng đăng nhập, chỉ auth service non-production nên đọc verifier test. Nhóm QA có thể gọi endpoint test, không cần xem trực tiếp PHC hoặc TOTP seed. **Không dùng quyền DBA để debug một lỗi application login** khi có thể thu thập mã lỗi và trace đã khử nhạy cảm.

## 17. Thứ tự restore database và dữ liệu phụ thuộc

Một hệ thống có thể lưu credential ở DB chính, MFA ở schema riêng, session trong Redis, reset grants ở DB khác, file audit ở object storage và token ở queue. Restore từng nguồn độc lập có thể tạo trạng thái không nhất quán.

Một kế hoạch:

| Thứ tự | Nguồn | Hành động |
| --- | --- | --- |
| 1 | Schema/database | Restore vào target cô lập, không bật app |
| 2 | Credential tables | Inventory verifier, version, input policy, status |
| 3 | MFA/recovery | Revoke/replace factor và grants |
| 4 | Session/refresh store | Clear/revoke; đổi key namespace |
| 5 | Queue/outbox/scheduler | Không replay production events; purge/transform theo policy |
| 6 | Object storage | Tách bucket/prefix và ACL; sanitize file/exports |
| 7 | Audit/log | Giảm thiểu/giả danh; giữ integrity nếu dùng để test |
| 8 | Integration/config | Thay secret, issuer, endpoint và credentials |
| 9 | Identity/role | Tạo account/role non-production và least privilege |
| 10 | Validation | Cross-check không còn production access/token/secret |

**Không phải mọi bảng phải được restore từ cùng timestamp.** Nếu database restore tới thời điểm T1 nhưng Redis snapshot tới T0 hoặc JWT signing key hiện tại khác backup, trạng thái có thể mâu thuẫn. Cần quyết định dữ liệu nào là authoritative và **sanitization sẽ đưa tất cả về một trạng thái test mới** thay vì cố replay nguyên vẹn credential production.

### Không replay outbox production

Outbox có thể chứa event PASSWORD_RESET, SEND_EMAIL, PAYMENT_CAPTURE, WEBHOOK_DELIVER chưa được xử lý tại thời điểm backup. Khi restore, worker staging có thể đọc và thực thi chúng.

- Tắt consumer trước restore.
- Xóa/đánh dấu các event external side-effect là không được phát trong non-production.
- Chỉ tạo event test mới trong namespace non-production.
- Không gửi token/password trong payload audit/outbox.
- Kiểm tra retry/dead-letter queues và scheduled jobs, không chỉ bảng queue chính.

## 18. Quy trình vận hành mẫu: runbook từng bước

### Trước khi restore

- [ ] Xác định môi trường đích, mục tiêu test và data scope tối thiểu.
- [ ] Có owner, requester, approver và ticket.
- [ ] Chọn backup đã xác minh nguồn/checksum/signature.
- [ ] Chuẩn bị cloud project, VPC, IAM, DB, KMS và secret manager non-production.
- [ ] Cấu hình egress deny-by-default và endpoint sandbox.
- [ ] Tắt application workers, scheduler, email/SMS, webhook, payment và queue consumers.
- [ ] Chuẩn bị sanitizer versioned, test data và kiểm tra số dòng.
- [ ] Xác định bảng credential, MFA, session, reset, audit, archive, CDC và backup phụ.

### Trong khi restore

- [ ] Tải backup qua kênh được phép vào storage tạm mã hóa.
- [ ] Ghi audit metadata: backup ID, source, requester, approver, target, start time.
- [ ] Restore vào database non-production chưa mở cho developer.
- [ ] Xác nhận DB principal và endpoint là non-production.
- [ ] Chạy schema inventory và sanitizer theo transaction/batch có kiểm soát.
- [ ] Thay verifier account test bằng hash mới sinh tại non-production.
- [ ] Revoke session, refresh, reset, invitation và recovery grants.
- [ ] Thay MFA binding và integration credentials.
- [ ] Giả danh PII, role và tenant theo test scope.
- [ ] Xóa/transform outbox, queue, retry và scheduled side effects.

### Sau khi restore

- [ ] Quét credential/secret còn sót theo schema và secret scanning phù hợp.
- [ ] Kiểm tra staging không kết nối production DB/IdP/KMS/mail/payment/webhook.
- [ ] Xác minh token production bị từ chối trong staging; token staging bị từ chối trong production.
- [ ] Test login account tổng hợp, password sai, MFA, reset và forced-change.
- [ ] Kiểm tra password verifier chỉ do auth service non-production đọc.
- [ ] Kiểm tra audit/log không chứa plaintext, PHC, pepper, TOTP seed hoặc token.
- [ ] Chạy functional/security smoke tests và lưu kết quả.
- [ ] Phê duyệt mở quyền QA/developer có scope và thời hạn.
- [ ] Xóa artifact tạm theo retention, trừ khi có legal/incident hold.

## 19. Xác minh sau restore: kiểm tra dương và âm

Một quy trình chỉ kiểm tra “staging login thành công” là chưa đủ. Cần cả:

**Kiểm tra dương (positive):**

- Account test đăng nhập bằng password test và verifier test.
- MFA test hoạt động theo origin/issuer non-production.
- Password change/reset tạo verifier mới, salt riêng và credential version đúng.
- Lazy rehash theo policy non-production không ghi đè password mới.
- Audit ghi đúng event metadata mà không lưu secret.
- Các quan hệ tenant/role/fixture cần cho test vẫn hợp lệ.

**Kiểm tra âm (negative):**

- Không có session/refresh/reset token production nào được chấp nhận.
- Không có signing key, pepper, TOTP seed hoặc API key production trong env/filesystem/secret manager mount.
- Staging không kết nối production DB, identity provider, mail, payment, SMS hoặc webhook.
- Developer/reporting/helpdesk không đọc được password verifier nếu không thuộc role auth cần thiết.
- Queue không replay event production.
- Không còn raw production email/phone/IP/hash trong các bảng/exports cần sanitize.
- Backup/dump tạm không nằm ở vị trí có quyền rộng.

### SQL kiểm tra mẫu

Tên bảng và cột dưới đây là minh họa; điều chỉnh theo schema thực tế:

```sql
-- Số password credential còn tồn tại; phân loại theo policy.
SELECT input_policy, COUNT(*)
FROM auth.password_credentials
GROUP BY input_policy;

-- Không xuất giá trị verifier. Chỉ đếm các record chưa được gắn
-- trạng thái test theo quy ước non-production.
SELECT COUNT(*) AS unexpected_credentials
FROM auth.password_credentials pc
JOIN auth.accounts a USING (account_id)
WHERE a.environment_tag <> 'NONPROD_TEST';

-- Grant/session còn active sau sanitization.
SELECT
  (SELECT COUNT(*) FROM auth.password_reset_grants
   WHERE revoked_at IS NULL AND consumed_at IS NULL) AS active_reset_grants,
  (SELECT COUNT(*) FROM auth.refresh_sessions
   WHERE revoked_at IS NULL) AS active_refresh_sessions;

-- Không SELECT PHC, TOTP seed hoặc token vào terminal/log.
```

**Không đưa kết quả chứa email, account ID hoặc PHC vào kênh chat/log rộng.** Query chỉ trả số lượng/metadata tổng hợp. Điều kiện environment_tag chỉ có ý nghĩa nếu tag được tạo/kiểm soát đáng tin; không thay thế data inventory hoặc kiểm tra PII.

### Secret scanning không thay thế schema-aware validation

Secret scanner có thể tìm chuỗi trông giống API key hoặc token, nhưng không chắc nhận diện mọi Argon2id PHC, TOTP seed đã mã hóa, opaque session digest hoặc dữ liệu giả danh có thể re-identify. Kết hợp:

- Query/schema inventory cho cột auth và bảng history.
- Scanner trên filesystem, env, config, dump, logs và CI artifacts.
- Kiểm tra IAM/network để xác nhận không có đường production.
- Thử token/key test trong môi trường cô lập để xác nhận issuer/audience separation.
- Kiểm tra sample đã giả danh với data owner/privacy reviewer nếu phù hợp.

## 20. Khôi phục phục vụ điều tra: khi nào cần dữ liệu nguyên trạng?

Đôi khi điều tra incident cần khôi phục snapshot nguyên trạng để xác định verifier bị sửa, reset grant bị tạo hoặc account state thay đổi. Đó là trường hợp khác với staging.

Một forensic lab nên có:

- Phê duyệt incident commander/data owner và phạm vi điều tra.
- Snapshot chỉ đọc hoặc bản sao làm việc có checksum/chain-of-custody.
- Tài khoản/role chuyên biệt, quyền theo thời hạn và audit mọi lần đọc/export.
- Network cô lập, không có production egress, không bật ứng dụng/worker.
- Secret access chỉ theo need-to-know; pepper/key không tự động restore từ backup vào mọi công cụ.
- Log sink tách biệt và bảo vệ integrity.
- Quy trình kết thúc: preserve evidence theo legal hold, xóa working copy và bản sao tạm khi được phép.

**Không sanitize bản evidence gốc nếu việc đó làm mất chứng cứ.** Tạo working copy và giữ bản gốc theo quy trình chứng cứ; chỉ dùng dữ liệu nguyên trạng trong lab hạn chế, không chuyển sang QA/staging chung.

## 21. Nếu phát hiện verifier production đã bị restore hoặc lộ

Phản ứng phụ thuộc dữ liệu nào đã ra khỏi boundary:

1. **Cô lập môi trường non-production** và chặn truy cập/download/export.
2. Xác định backup, snapshot, dump, CI artifacts, local copies và người/service đã đọc.
3. Kiểm tra có password verifier, plaintext password, pepper, TOTP seed, reset/refresh token hoặc signing key không.
4. Nếu chỉ có verifier bị lộ: đánh giá thuật toán/cost, password policy, account privilege, password reuse và mức exposure; lập kế hoạch theo rủi ro.
5. Nếu plaintext password hoặc password-equivalent secret bị lộ: xử lý như credential compromise, yêu cầu thay bí mật theo policy và thu hồi session/factor liên quan.
6. Nếu TOTP seed, reset token, refresh token hoặc signing key bị lộ: revoke/rotate theo cơ chế của từng loại; không chỉ thay password verifier.
7. Nếu pepper bị lộ cùng database: xử lý key compromise theo kế hoạch secret rotation/recovery, xác định có thể verify/migrate ra sao.
8. Bảo toàn audit/control-plane evidence, kiểm tra backup/CDC/replica và các đường sao chép.
9. Thông báo cho security/data owner/privacy/legal theo quy trình; không tự kết luận nghĩa vụ thông báo pháp lý khi chưa đánh giá.
10. Sau containment, rebuild non-production từ pipeline sạch và xác minh bằng negative tests.

**Rehash cùng password không khắc phục việc mật khẩu rõ đã bị lộ.** Nếu attacker biết password, đổi Argon2id memory cost từ 19 MiB lên 64 MiB chỉ làm verifier mới đắt hơn để đoán; nó không làm password cũ trở nên bí mật. Cần một password khác và xử lý session/MFA/token theo loại compromise.

## 22. Quan sát, audit và retention của bản restore

Restore/sanitize cũng là hoạt động đặc quyền và cần audit:

| Event | Metadata nên ghi | Không ghi |
| --- | --- | --- |
| Backup requested/approved | Request ID, actor, backup ref, purpose, approver | Credential data |
| Backup downloaded | Workload identity, source/target, bytes, time | URL có signed token, secret |
| Restore started/completed | Target environment, DB instance ref, backup ID, result | SQL dump, PHC |
| Sanitization run | Script/version, row counts, checksum of result metadata | Raw before/after record |
| Credential replacement | Count, algorithm/policy ID, status | Password, verifier, salt+hash |
| Token/session revocation | Count, token family/type, epoch/version | Raw token |
| Secret rotation | Secret identifier/version, actor, outcome | Secret value |
| Egress/network check | Policy version, allowed destinations, test result | Credentials |
| Access granted | Actor, role, scope, expiry, approver | Unnecessary PII |
| Temporary artifact deleted | Artifact reference, deletion result, time | Content of artifact |

Log restore phải được lưu ngoài DB được restore hoặc gửi tới sink có quyền tách biệt. Nếu attacker/insider có quyền sửa staging DB, họ không nên có quyền xóa audit ghi nhận ai đã tải backup và ai đã chạy sanitizer.

Retention cần theo chính sách dữ liệu và yêu cầu áp dụng. Bản dump/working copy có thể cần thời hạn ngắn; forensic evidence có thể có legal hold. **Không đặt một TTL chung cho mọi loại artifact** và không xóa bằng chứng đang bị yêu cầu bảo toàn.

## 23. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Restore xong rồi mới cô lập network | App có thể gọi production ngay khi khởi động | Tạo boundary trước restore |
| Chỉ thay DB connection string | Các secret/endpoint khác vẫn trỏ production | IAM, egress, KMS, DNS và secret boundary |
| Chỉ xóa password hash | Token/MFA/session production vẫn còn | Sanitization toàn bộ auth lifecycle |
| Giữ verifier thật để tiện QA | Tăng người đọc hash, offline cracking risk | Synthetic/test credentials |
| Copy production pepper sang staging | Mở rộng bí mật và phạm vi compromise | Key riêng non-production |
| Chỉ mask email trên UI | Raw PII vẫn ở DB | Thay/suppress dữ liệu ở storage |
| Restore rồi bật queue consumer ngay | Replay reset/payment/webhook thật | Disable worker trước restore, transform outbox |
| Giữ JWT signing key production | Token production có thể được staging verify/forge | Key/issuer/audience riêng |
| Xóa session DB nhưng giữ refresh token khác | Token có thể cấp session mới | Revoke token family và secret phù hợp |
| Giữ TOTP seed production | Có thể tạo OTP thật cho account thật | Thay factor, test secret riêng |
| Hash tất cả account test bằng một salt | Vi phạm salt uniqueness và dễ lộ quan hệ | Dùng hasher tự sinh salt riêng |
| Sửa prefix PHC để tạo fixture | Verifier giả, test sai và có thể lỗi login | Tạo fixture bằng API chính thức |
| Bỏ forced-change/MFA để test dễ | Kiểm thử sai security state | Fixture policy riêng, giữ test coverage |
| Dùng quyền DBA chung cho QA | Developer có thể đọc/export credential | Least privilege và audit |
| Chỉ quét bảng users | Bỏ sót archive, history, queue, JSON, cache | Inventory toàn data lineage |
| Xóa outbox nhưng không tắt consumer | Event có thể đã gửi trước khi xóa | Chặn worker/egress trước restore |
| Không kiểm tra backup/CI artifact | Dump vẫn nằm ở nơi quyền rộng | Cleanup và retention kiểm soát |
| Cho rằng checksum nghĩa là safe | Artifact toàn vẹn nhưng vẫn chứa credential thật | Integrity check + classification + sanitization |
| Rehash password đã lộ và coi incident đóng | Attacker vẫn biết bí mật cũ | Thay password thật, revoke session/token |
| Restore forensic snapshot vào staging chung | Evidence trở thành data source rộng | Restricted forensic lab |
| Không kiểm tra restore rollback | Dump/WAL/temp artifact vẫn còn | Cleanup toàn bộ bản sao và xác minh deletion |

## 24. Tình huống thực tế

### Tình huống A — Staging login được bằng password production

QA phát hiện có thể đăng nhập staging bằng password thật của khách hàng sau restore.

**Phân tích:** verifier production vẫn được giữ và ứng dụng staging đang xác minh chúng. Cần quarantine, thay verifier bằng account test, revoke session/grant/MFA liên quan và kiểm tra ai đã có quyền đọc database. Nếu verifier đã bị truy cập, đánh giá nguy cơ offline cracking; không chỉ đổi config.

### Tình huống B — Staging gửi reset email đến khách hàng

Sau restore, scheduler chạy job pending và gửi hàng nghìn reset link.

**Phân tích:** worker/outbound chưa bị chặn trước restore. Dừng job, xác định token nào được phát, thu hồi grant/session nếu cần, kiểm tra mail provider logs và dựng lại môi trường với egress deny-by-default cùng sink mailbox.

### Tình huống C — Production JWT được staging chấp nhận

Developer dùng access token production để gọi API staging vì hai môi trường dùng chung signing secret và issuer.

**Phân tích:** token boundary không được tách. Dùng issuer/audience/key riêng, không restore private signing key, kiểm tra resource server và cache JWKS, thử cả hai chiều staging↔production.

### Tình huống D — Hash production bị copy vào CI artifact

Một pipeline tạo dump để integration test và upload artifact không giới hạn retention. Nhiều contributor có thể download.

**Phân tích:** CI artifact trở thành kho verifier. Thu hồi quyền và xóa các bản sao theo incident/retention policy, điều tra download history, thay pipeline bằng synthetic data hoặc sanitizer trước khi upload, hạn chế artifact access.

### Tình huống E — Xóa password nhưng giữ TOTP seed

Một script reset cột password_verifier nhưng không xóa bảng totp_credentials.

**Phân tích:** staging vẫn chứa factor production và có thể dùng để test/chiếm account nếu endpoint còn kết nối IdP thật. Thay/gỡ MFA binding, recovery codes và token; không chỉ xử lý password.

### Tình huống F — Backup có reset grant chưa tiêu thụ

Snapshot được tạo trước khi token reset hết hạn. Staging restore và chạy lại grant.

**Phân tích:** grant có thể còn hợp lệ ở môi trường gắn nhầm identity/secret. Revoke toàn bộ token/grant đã restore, dùng token test mới và key riêng non-production; xác minh token production bị từ chối.

### Tình huống G — Dữ liệu được mask nhưng vẫn re-identify

Email được thay bằng user-123@example.test, nhưng account ID, IP, timestamp, tenant và lịch sử giao dịch thật được giữ nguyên.

**Phân tích:** pseudonymization chưa loại khả năng nhận diện. Đánh giá dữ liệu kết hợp và giảm thiểu các trường liên kết, thay tenant/account IDs nếu test không cần, giới hạn quyền và review với data owner.

### Tình huống H — Restore forensic backup cho QA

Incident team cần bản gốc để điều tra verifier bị thay, nhưng file được copy vào staging chung.

**Phân tích:** trộn forensic evidence với môi trường dùng chung. Giữ bản evidence nguyên trạng trong restricted lab, tạo working copy có chain-of-custody, không bật app/outbound và chỉ cấp quyền điều tra theo thời hạn.

### Tình huống I — Production pepper được mount từ secret manager

Database staging đã sanitize nhưng pod vẫn dùng secret name chung, nên đọc pepper production.

**Phân tích:** dữ liệu DB sạch không đủ khi secret boundary còn chung. Tách secret namespace, workload identity, KMS policy và kiểm tra quyền truy cập thực tế; rotate pepper production nếu có bằng chứng đã lộ.

### Tình huống J — Queue replay tạo giao dịch thanh toán

Worker staging tiêu thụ pending outbox event từ backup và gọi payment production.

**Phân tích:** tắt consumer và egress trước restore, transform/drop external side-effect events và chỉ dùng sandbox payment credentials. Kiểm tra cả retry/dead-letter/scheduled jobs.

### Tình huống K — Rehash password test dùng salt cố định

Một script tạo cùng một PHC cho mọi account test để seed nhanh.

**Phân tích:** không mô phỏng đúng salt lifecycle và làm các verifier trùng. Dùng password hasher sinh salt riêng; nếu cần fixture deterministic cho unit test, giới hạn trong test harness không có account thật và ghi rõ mục đích.

### Tình huống L — Restore rollback nhưng artifact vẫn tồn tại

Restore job thất bại, DB đích bị xóa nhưng dump, WAL, temp file và CI artifact vẫn còn.

**Phân tích:** cleanup phải bao phủ mọi bản sao và log. Theo dõi artifact inventory, deletion result, retention/legal hold và quyền download; không coi drop database là xóa toàn bộ dữ liệu.

## 25. Bộ kiểm thử sau restore

Các kiểm tra sau đây dùng synthetic account và môi trường cô lập:

```text
01. Backup source/checksum/approval hợp lệ trước restore.
02. Target DB, cloud project, VPC và IAM là non-production.
03. App workers/scheduler/queue consumers bị disable trước restore.
04. Egress tới production DB/IdP/mail/payment/webhook bị chặn.
05. Production DB credentials không tồn tại trong environment/secret mounts.
06. Production KMS/pepper/signing key không truy cập được từ staging.
07. Verifier production không còn trong current credential tables theo policy.
08. Verifier production không còn trong archive/history/JSON/cache dump.
09. Account test có verifier Argon2id mới, salt riêng và verify đúng.
10. Hai account test cùng password có verifier khác nhau do salt riêng.
11. Account không dùng được disable password login.
12. bcrypt/scrypt/PBKDF2 fixture được tạo bằng API đúng, không sửa prefix.
13. Password test không được ghi vào log, trace hoặc CI artifact.
14. Reset/invitation grants đã restore bị revoke/consumed.
15. Session/refresh token đã restore không tạo phiên mới.
16. JWT production bị từ chối bởi staging issuer/audience/key policy.
17. JWT staging bị production từ chối.
18. TOTP seed production không còn; test MFA dùng secret riêng.
19. WebAuthn production binding không thể đăng nhập staging test account.
20. Recovery code production không thể dùng trong staging.
21. Forced-change/MFA-required flags được giữ hoặc reset đúng fixture policy.
22. Role/admin privilege production không được copy sang account QA.
23. DB reporting/helpdesk không đọc được password verifier.
24. Audit restore/sanitization có actor, approval, backup ID và kết quả.
25. Audit event không chứa password, PHC, pepper, TOTP seed hoặc token.
26. Outbox production không được replay.
27. Retry/dead-letter/scheduled events không tạo external side effect.
28. Email/SMS chỉ đi tới sink/sandbox.
29. Payment/identity/webhook chỉ dùng endpoint sandbox/mock.
30. PII/email/phone/IP được xử lý theo data scope.
31. Pseudonymization không để lộ mapping secret trong staging.
32. Backup/dump/WAL/temp artifacts có ACL và cleanup policy.
33. Restore job thất bại thì target vẫn quarantined.
34. Sanitizer chạy lại không tạo thêm account/credential sai (idempotency).
35. Credential version/auth epoch sau sanitize đúng trạng thái test.
36. Password reset test tạo salt mới và revoke session test cũ.
37. Lazy rehash test không ghi đè password đã đổi đồng thời.
38. KDF cost/preflight phù hợp budget non-production.
39. CI artifact không chứa raw dump hoặc production verifier.
40. Negative network tests chứng minh staging không truy cập production.
41. Developer/QA chỉ có role/scope được duyệt.
42. Forensic evidence (nếu có) nằm riêng, read-only/restricted và audit đủ.
43. Secret scanning/schema inventory không phát hiện credential production ngoài exception được duyệt.
44. Monitoring/audit sink non-production không gửi dữ liệu nhạy cảm sang project production.
45. Sign-off và quyền mở môi trường được ghi nhận.
```

## 26. Sanitizer có thể chạy lại và phải fail closed

Một restore pipeline thường bị gián đoạn bởi timeout, worker restart, DB failover hoặc lỗi một bước thay secret. Nếu sanitizer chỉ là một script chạy một lần không có trạng thái, người vận hành có thể không biết bước nào đã hoàn tất, bước nào chạy dở và liệu ứng dụng đã được mở trước khi dữ liệu sạch hay chưa.

Hãy mô hình hóa restore như một state machine:

```text
REQUESTED
  -> APPROVED
  -> TARGET_ISOLATED
  -> RESTORED_QUARANTINED
  -> SANITIZING
  -> SANITIZED
  -> VALIDATING
  -> VALIDATED
  -> RELEASED

Bất kỳ lỗi bắt buộc nào:
  -> QUARANTINED_FAILED
  -> INVESTIGATION / RETRY / DESTROY
```

**Chỉ state RELEASED mới cho phép developer/QA truy cập ứng dụng.** Không suy ra trạng thái từ việc database đang online hoặc deployment health check trả HTTP 200.

### Nguyên tắc idempotency

- Mỗi lần restore có một **restore run ID** và backup reference riêng.
- Sanitizer có version, checksum/script revision và danh sách bước.
- Mỗi bước ghi trạng thái/row count/kết quả vào control plane audit; không ghi raw record.
- Thay verifier test dùng mapping fixture theo account; chạy lại cùng run không được tạo account trùng hoặc thay credential ngoài scope.
- Revoke session/grant là thao tác có thể chạy lại mà không tái kích hoạt token.
- Secret rotation dùng version và trạng thái xác nhận; không ghi secret value vào audit.
- Outbox/queue transform có event ID/dedup; không gửi lại side effect production.
- Nếu một bước có kết quả không chắc chắn, **giữ quarantine và kiểm tra state**, không giả định bước đó thất bại hay thành công.

### Pseudocode điều phối restore

```python
def run_nonprod_restore(run, services):
    # Pseudocode: mọi API là interface được triển khai riêng.
    # Không chứa backup bytes, password hoặc secret trong audit event.
    if not services.approvals.is_valid(run.approval_id, run.target):
        raise PermissionError("restore approval invalid")

    services.target.ensure_isolated(run.target)
    services.target.block_all_unapproved_egress(run.target)
    services.workers.disable_all(run.target)
    services.state.transition(run.id, "TARGET_ISOLATED")

    services.backup.verify_source_and_integrity(run.backup_ref)
    services.backup.restore_to_quarantined_target(
        run.backup_ref, run.target
    )
    services.state.transition(run.id, "RESTORED_QUARANTINED")

    # Sanitizer phải idempotent theo run ID và scope.
    services.state.transition(run.id, "SANITIZING")
    services.sanitizer.apply_versioned_plan(
        run_id=run.id,
        target=run.target,
        plan_version=run.sanitizer_version,
    )
    services.state.transition(run.id, "SANITIZED")

    services.state.transition(run.id, "VALIDATING")
    report = services.validator.run_all_required_checks(run.target)
    if not report.all_required_checks_pass:
        services.state.transition(run.id, "QUARANTINED_FAILED")
        raise RuntimeError("non-production restore validation failed")

    services.state.transition(run.id, "VALIDATED")
    # Chỉ release sau khi approval/validation và audit acknowledgment.
    services.audit.require_release_event(run.id, run.target)
    services.access.grant_scoped_access(run.target, run.approved_roles)
    services.state.transition(run.id, "RELEASED")
```

Pseudocode không phải thư viện restore chạy được. Production implementation cần transaction, locking theo restore run, retry có giới hạn, timeout, audit sink, quyền gọi từng service và cách xử lý partial failure. **Không cho một job bất kỳ tự gọi `grant_scoped_access`**; release phải được bảo vệ bởi approval và validator độc lập.

### Nếu sanitizer thất bại giữa chừng

1. Giữ target network-isolated và workers disabled.
2. Ghi nhận run ID, bước cuối thành công, error code và số lượng record tổng hợp.
3. Không ghi exception/request body chứa PHC, PII, token hoặc secret vào log.
4. Kiểm tra trạng thái transaction và các side effect bên ngoài đã xảy ra chưa.
5. Nếu có thể retry, chạy lại theo idempotent step; nếu không chắc, hủy target và tạo lại từ backup đã xác minh.
6. Không mở quyền truy cập cho tới khi toàn bộ negative tests đạt.

**Idempotent không có nghĩa “mọi lệnh SQL chạy lại an toàn”.** Một lần gửi email, tạo payment hoặc phát reset token có thể không idempotent nếu không có event ID/dedup. Vì vậy cách phòng ngừa tốt nhất là **không bật consumer/outbound trước khi sanitization xong**.

## 27. Ghi nhớ

- **Restore production backup vào non-production là một thao tác xử lý dữ liệu nhạy cảm**, không chỉ là lệnh phục hồi DB. Backup có thể giữ password verifier, MFA, reset/session token, pepper references, PII và pending side effects.
- **Cô lập trước, restore sau, sanitize trước khi mở.** Network, IAM, secret manager, DB principal, workers, queues, mail/payment/webhooks phải được tách trước khi nạp dữ liệu.
- **Password verifier vẫn nhạy cảm dù không phải plaintext.** Không mặc định giữ hash production trong staging; dùng synthetic/test credentials và salt riêng cho từng verifier.
- **Xử lý toàn bộ authentication lifecycle:** password, MFA, recovery, reset, session, refresh, JWT signing, auth epoch, API key và service credential.
- **Không chỉ mask giao diện hoặc xóa một cột.** Sanitization phải xét schema, history, archive, JSON, Redis, queue, CDC, backup, log và artifact.
- **Thay secret và endpoint, không dùng production key ở staging.** Egress deny-by-default và IAM/network boundary bảo vệ trước lỗi cấu hình.
- **Outbox/queue có thể replay side effects.** Tắt consumers trước restore, transform event và chỉ bật sau khi xác minh.
- **Verifier test được tạo bằng password hashing API**, không sửa prefix/cost hoặc dùng salt cố định. Argon2id/scrypt/bcrypt/PBKDF2 fixture cần đúng adapter và metadata.
- **Restore forensic khác staging.** Nếu cần bản sao nguyên trạng, dùng restricted lab, approval, chain-of-custody, audit và retention riêng.
- **Nếu verifier hoặc password/token production bị lộ, xử lý theo loại compromise.** Rehash cùng password đã lộ không làm bí mật cũ an toàn; có thể cần đổi password, revoke session, rotate factor/key và điều tra backup/CDC.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lưu verifier, salt, pepper, Argon2id/scrypt/bcrypt/PBKDF2 và work factor.
- [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html): phân quyền, bảo vệ database, kết nối và backup.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời secret, rotation và phân quyền.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, invalidation và bảo vệ token/cookie.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset token, một lần dùng, recovery và session invalidation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi secret, bảo vệ log và audit trail.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): lập kế hoạch dự phòng, backup, recovery và kiểm thử khôi phục.
- [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final): sanitization và xử lý media chứa dữ liệu nhạy cảm.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier, authenticator và vòng đời xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id và các tham số memory/time/parallelism.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt và tham số memory-hard.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salt và iterations.
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): phương pháp backup/restore và lưu ý khôi phục database.
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): tạo dump logic và lựa chọn restore.
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): khôi phục archive và điều khiển thứ tự thao tác.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): Unicode normalization nếu cần giữ input policy nhất quán trong fixture.
