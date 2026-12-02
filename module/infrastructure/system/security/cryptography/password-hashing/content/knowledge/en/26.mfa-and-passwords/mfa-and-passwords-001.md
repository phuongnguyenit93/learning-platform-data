# Mật khẩu và MFA: hai lớp bảo vệ, một quy trình xác thực nhất quán

## 1. Tại sao phải học mật khẩu và MFA cùng nhau?

**Mật khẩu** (*password*) là bí mật mà người dùng nhập để chứng minh quyền truy cập. **MFA** (*Multi-Factor Authentication*, xác thực đa yếu tố) yêu cầu các bằng chứng xác thực thuộc **ít nhất hai loại yếu tố độc lập** trong một quy trình xác thực, hoặc dùng authenticator đa yếu tố đáp ứng yêu cầu của hệ thống. Kết hợp phù hợp giúp giảm nguy cơ kẻ tấn công đăng nhập chỉ bằng mật khẩu đã đoán, đánh cắp hoặc bị lộ.

Tuy nhiên, **MFA không thay thế việc lưu mật khẩu an toàn**, và password hashing mạnh cũng **không thay thế MFA**. Hai biện pháp bảo vệ những bề mặt tấn công khác nhau:

- **Password hashing:** lưu một bản ghi có salt và tham số thuật toán để xác minh mật khẩu, tránh lưu plaintext và làm chậm dò đoán ngoại tuyến trên hash bị đánh cắp.
- **MFA:** yêu cầu thêm bằng chứng khi đăng nhập hoặc thực hiện thao tác nhạy cảm, hạn chế việc chỉ biết mật khẩu đã đủ chiếm tài khoản.
- **Bảo vệ luồng đăng nhập:** giới hạn thử, chống bot, ngăn phishing, quản lý phiên, khôi phục và thay đổi yếu tố an toàn.

Bài **“Mật khẩu và MFA”** thuộc chương **MFA và password** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Phạm vi module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ đăng nhập. Bài này kết nối các chủ đề đó thành **một kiến trúc xác thực nhiều lớp**, từ nhập password đến cấp phiên sau MFA.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt các nhóm **knowledge, possession, inherence** và giải thích thế nào mới là MFA thật sự.
- So sánh password + TOTP, SMS, push, khóa bảo mật/WebAuthn và passkey theo khả năng chống phishing và rủi ro vận hành.
- Phân tích sự khác nhau giữa **offline guessing**, **online guessing**, **phishing**, **chiếm phiên** và **chiếm quyền khôi phục**.
- Thiết kế quy trình **password → pending MFA → hoàn tất xác thực → phiên**, không cấp quyền quá sớm.
- Bảo vệ các giai đoạn xác thực khỏi replay, brute force, bypass MFA, race condition và rò bí mật trong log.
- Thiết kế vòng đời đăng ký, thay thế, khôi phục MFA và kết hợp chính sách đổi/nâng cấp password hash.

## 2. Các yếu tố xác thực thực sự là gì?

Một hệ thống thường phân biệt ba nhóm yếu tố:

| Nhóm yếu tố | Mô tả | Ví dụ |
| --- | --- | --- |
| **Knowledge – điều người dùng biết** | Bí mật được ghi nhớ. | Mật khẩu, PIN độc lập dùng làm bí mật xác thực. |
| **Possession – điều người dùng sở hữu/kiểm soát** | Authenticator hoặc khóa trên thiết bị được chứng minh quyền kiểm soát. | Khóa bảo mật FIDO2, ứng dụng TOTP có seed, thiết bị giữ khóa passkey. |
| **Inherence – đặc tính của người dùng** | Đặc tính được dùng trong một cơ chế xác thực phù hợp. | Sinh trắc học để mở khóa authenticator đã ràng buộc. |

**Hai bước không nhất thiết là hai yếu tố.** Ví dụ, nhập mật khẩu rồi nhập một câu trả lời bí mật khác thường vẫn là **hai knowledge secrets**, không tự biến thành MFA. Ngược lại, nhập mật khẩu và dùng khóa FIDO2 độc lập có thể chứng minh **knowledge + possession**.

Một số chi tiết dễ nhầm:

- Mã OTP không tự mang ý nghĩa “possession” chỉ vì nó gồm sáu chữ số; mức bảo đảm phụ thuộc **cách cấp, lưu, truyền và kiểm chứng authenticator** sinh ra mã.
- **Email link hoặc mã email** là kênh kiểm soát hộp thư, nhưng không nên mặc nhiên xem là yếu tố độc lập có độ bảo đảm tương đương khóa bảo mật. Hộp thư có thể đã mở trên cùng thiết bị hoặc bị chiếm quyền.
- **Sinh trắc học** thường hoạt động như bước **kích hoạt khóa trên thiết bị**. Không suy diễn rằng chỉ chụp một ảnh khuôn mặt hoặc dùng dấu vân tay riêng lẻ đã đáp ứng MFA ở mọi hệ thống.
- **PIN mở khóa thiết bị + passkey** có thể là một thành phần trong xác thực đa yếu tố khi authenticator chứng minh cả possession và user verification theo giao thức; không đồng nhất với hai chuỗi bí mật gửi lên server.

### Passwordless có thể đáp ứng MFA không?

Có, tùy thuộc **loại authenticator và cách sử dụng**. Một **multi-factor cryptographic authenticator** có thể kết hợp quyền kiểm soát khóa mật mã trên thiết bị với user verification bằng PIN/sinh trắc, theo giao thức và mức bảo đảm được yêu cầu. Vì vậy, không phải mọi trường hợp đều cần “mật khẩu rồi đến OTP” để có xác thực mạnh.

**Passkey** dựa trên FIDO/WebAuthn có thể hỗ trợ đăng nhập không mật khẩu và có khả năng chống phishing nhờ ràng buộc khóa với *relying party*. Tuy nhiên, thuộc tính đồng bộ, cách khôi phục thiết bị, attestation, user verification và chính sách của nhà cung cấp vẫn cần được đánh giá. Đừng tuyên bố **mọi passkey tự động thỏa mọi mức bảo đảm** của mọi tổ chức.

## 3. Password hashing và MFA ngăn loại tấn công nào?

### Các bề mặt tấn công khác nhau

| Tấn công | Password KDF + salt | MFA | Cần thêm gì? |
| --- | --- | --- | --- |
| **Hash database bị đánh cắp** | Argon2id/scrypt/bcrypt/PBKDF2 phù hợp làm tốn chi phí đoán plaintext ngoại tuyến. | Không ngăn kẻ tấn công chạy phép đoán trên hash đã lấy. | Phân quyền dữ liệu, bảo vệ backup, mật khẩu mạnh, xử lý sự cố. |
| **Thử nhiều mật khẩu qua API** | Máy chủ phải tính KDF để xác minh; cost quá cao còn có thể tạo tải DoS. | Có thể chặn truy cập sau khi password khớp nếu yếu tố hai còn an toàn. | Rate limit, giới hạn KDF đồng thời, phát hiện bot. |
| **Credential stuffing** | Mật khẩu đúng từ nơi khác vẫn có thể khớp lần đầu. | Thường giúp chặn khi kẻ tấn công chỉ sở hữu password. | Mật khẩu duy nhất, breach screening, MFA và giám sát. |
| **Phishing password** | KDF không ngăn người dùng tự nhập password vào site giả. | TOTP/SMS có thể bị chuyển tiếp; FIDO2/WebAuthn chống phishing tốt hơn. | Chống phishing, giáo dục, kiểm tra origin và giao thức mật mã. |
| **Đánh cắp cookie/phiên đang xác thực** | Không trực tiếp bảo vệ session token. | MFA trước đó không tự ngăn đối thủ dùng session đã bị đánh cắp. | Cookie/session security, phát hiện rủi ro và step-up. |
| **Chiếm kênh khôi phục** | KDF không ngăn reset password qua kênh yếu. | Nếu recovery cho phép gỡ MFA dễ dàng, yếu tố hai bị bypass. | Recovery factor mạnh, rate limit, kiểm soát thay đổi. |
| **MFA fatigue hoặc real-time relay** | Không giải quyết. | Push duyệt tự do hoặc OTP có thể bị lừa chấp thuận/chuyển tiếp. | Number matching, challenge context, ưu tiên phương thức chống phishing. |

**Mấu chốt:** kẻ tấn công biết mật khẩu có thể bị chặn bởi MFA, nhưng nếu lấy được **session token đã xác thực**, yếu tố hai có thể không được yêu cầu lại trừ khi có step-up phù hợp. Từng lớp cần có ranh giới tin cậy cụ thể.

### Một ví dụ thực tế

Một nhân viên dùng mật khẩu giống ở hai dịch vụ. Dịch vụ bên ngoài bị lộ plaintext; đối thủ thử mật khẩu đó với tài khoản công ty.

- Nếu chỉ có password, lượt thử đầu tiên có thể thành công dù password hash của công ty được lưu bằng Argon2id tốt.
- Nếu có password + TOTP, đối thủ còn phải chiếm mã hoặc lừa nạn nhân chuyển tiếp trong thời gian mã có hiệu lực.
- Nếu có WebAuthn/FIDO2 được triển khai đúng, website giả khác *origin/relying party* sẽ không thể nhận một assertion hợp lệ cho dịch vụ thật.
- Nếu attacker đã chiếm phiên đang đăng nhập, cần **session controls** và step-up cho thao tác nhạy cảm; MFA lúc đăng nhập trước đây không đủ.

## 4. Lưu mật khẩu đúng trước khi thêm MFA

MFA **không phải lý do** để lưu password dưới dạng plaintext, SHA-1/SHA-256 nhanh hoặc mã hóa hai chiều chỉ nhằm đăng nhập. Mật khẩu vẫn phải được lưu bằng **password KDF có salt riêng và tham số chi phí thích hợp**, ví dụ Argon2id theo điều kiện vận hành cho phép.

### So sánh KDF trong hệ thống có MFA

| Thuật toán | Đặc tính chính | Vai trò khi có MFA |
| --- | --- | --- |
| **Argon2id** | Password KDF có chi phí bộ nhớ, thời gian và song song `m,t,p`. | Thường là lựa chọn ưu tiên cho hệ thống mới nếu thư viện/nền tảng phù hợp. |
| **scrypt** | Có chi phí bộ nhớ với `N,r,p`. | Phương án memory-hard trong những môi trường phù hợp. |
| **bcrypt** | Work factor theo `cost`, lịch sử triển khai rộng; có giới hạn đầu vào của một số triển khai. | Có thể tiếp tục xác minh record legacy hoặc dùng nơi đã đánh giá, đồng thời có kế hoạch nâng cấp. |
| **PBKDF2-HMAC** | KDF tăng chi phí CPU qua số vòng lặp, PRF như SHA-256/SHA-512. | Hữu ích trong một số môi trường tương thích/quy định; cần số vòng theo hướng dẫn và benchmark hiện hành. |

**Mỗi record** cần chứa thuật toán, phiên bản, salt, work factor và derived hash để verifier dùng đúng cấu hình đã lưu. Không so hash mới được tạo với chuỗi cũ vì salt ngẫu nhiên sẽ khiến kết quả khác.

### Password hashing khác encryption

- **Hash/KDF xác minh:** password → KDF(salt, params) → record để so khớp bằng API verify; không giải mã để lấy lại password.
- **Encryption:** dữ liệu được mã hóa bằng khóa để **giải mã lại khi được phép**. Không lưu password bằng encryption hai chiều chỉ để có thể kiểm tra đăng nhập.
- **Pepper** nếu có là bí mật bổ sung được quản lý riêng; không đặt pepper trong cùng database chứa password hashes.
- **MFA secret** (ví dụ seed TOTP) có cách lưu và vòng đời riêng, không phải password hash record và không phải salt.

### KDF không nên bị biến thành công cụ DoS

Ngay cả khi yêu cầu MFA sau password, mỗi request password sai có thể khiến máy chủ tính Argon2id/scrypt tốn RAM hoặc bcrypt/PBKDF2 tốn CPU. Cần **rate limit trước KDF**, giới hạn số phép KDF song song, kiểm tra profile hash record và quản lý hàng đợi. Không cố ý tăng KDF cost vô hạn vì cho rằng MFA đã bảo vệ mọi thứ.

## 5. Các lựa chọn MFA đi kèm mật khẩu

| Cặp xác thực | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- |
| **Password + TOTP** | Có thể dùng ngoại tuyến trên thiết bị tạo mã; triển khai phổ biến. | OTP nhập tay dễ bị phishing/relay; cần chống replay, đoán mã và bảo vệ seed. |
| **Password + SMS OTP** | Tiếp cận rộng, không yêu cầu ứng dụng TOTP. | SIM swap, chuyển số, lộ SMS, phishing; không phải yếu tố chống phishing mạnh. |
| **Password + Push approval** | Dễ dùng khi có thiết bị đã đăng ký. | MFA fatigue, người dùng bấm duyệt nhầm; nên có number matching và ngữ cảnh xác nhận. |
| **Password + FIDO2/WebAuthn security key** | Chứng minh quyền sở hữu khóa, ràng buộc origin/RP, chống phishing tốt. | Cần enrollment, hỗ trợ thiết bị/trình duyệt và recovery phù hợp. |
| **Passkey có user verification (passwordless)** | Có thể xác thực mật mã mạnh mà không gửi password. | Tính chất đồng bộ/khôi phục/UV phải được đánh giá theo chính sách. |
| **Password + backup code recovery** | Giúp phục hồi khi mất yếu tố chính. | Không nên coi backup code là bước hai được dùng thường xuyên; phải bảo vệ, giới hạn thử và tiêu thụ một lần. |

**Ưu tiên phương án chống phishing** cho tài khoản nhạy cảm khi có thể. Với TOTP/SMS, cần hiểu rằng kẻ tấn công đứng giữa một phiên đăng nhập giả có thể **chuyển tiếp mật khẩu và OTP theo thời gian thực**. Việc có hai màn hình nhập dữ liệu không tự giải quyết vấn đề này.

### Khái niệm phishing-resistant MFA

Với WebAuthn/FIDO2, authenticator ký một challenge theo giao thức, gắn với *relying party* và ngữ cảnh phía client. Backend kiểm tra chữ ký, challenge, origin, RP ID và các cờ/counter cần thiết theo giao thức. Một trang web giả ở origin khác không thể chỉ lấy mã người dùng nhập rồi gửi đi để tạo assertion đúng cho relying party thật theo cách của OTP truyền thống.

Khả năng chống phishing **phụ thuộc triển khai đúng**: bảo vệ enrollment, yêu cầu user verification phù hợp, kiểm tra challenge một lần và quản lý phiên. Không tự viết parser WebAuthn hoặc chỉ kiểm tra một cờ “authenticated” do client gửi.

## 6. Luồng password + MFA đúng: chưa hoàn thành là chưa có phiên đầy đủ

Một hệ thống có hai giai đoạn cần phân biệt:

1. **Password verified:** mật khẩu ứng viên khớp record đã lưu; **chưa** chứng minh yếu tố bổ sung.
2. **Fully authenticated:** đã xác minh đủ các yếu tố/chính sách cho phiên cụ thể; lúc này mới được cấp session hoặc token với mức quyền tương ứng.

```mermaid
flowchart TD
    A["POST login qua TLS"] --> B["Giới hạn body, kiểm tra kiểu và rate limit"]
    B --> C["Tra cứu account, kiểm tra trạng thái"]
    C --> D["Kiểm tra hash record/cost và verify password"]
    D --> E{"Mật khẩu khớp?"}
    E -- "Không" --> F["Ghi thất bại an toàn, không tiết lộ account"]
    E -- "Có" --> G{"Chính sách yêu cầu MFA?"}
    G -- "Có" --> H["Tạo pending challenge ngắn hạn, quyền tối thiểu"]
    H --> I["Verify proof yếu tố hai bằng verifier chuyên dụng"]
    I --> J{"MFA hợp lệ và chưa bị replay?"}
    J -- "Không" --> K["Giới hạn thử, không cấp session đầy đủ"]
    J -- "Có" --> L["Tiêu thụ challenge, kiểm tra account/risk"]
    G -- "Không, được chính sách cho phép" --> L
    L --> M["Cấp phiên đúng mức bảo đảm, rotate session ID"]
```

**Điểm phân tách quyền:** một `pending_mfa` không được là phiên đăng nhập đầy đủ. Nếu sử dụng token ở giai đoạn chờ, token đó chỉ được quyền **tiếp tục quy trình xác thực**, không được gọi API dữ liệu tài khoản hoặc vô hiệu hóa yếu tố hai.

### Dữ liệu tối thiểu cho pending challenge

| Trường | Vai trò | Yêu cầu |
| --- | --- | --- |
| `pending_id` | Định danh ngẫu nhiên khó đoán của quy trình chờ. | Sinh bằng CSPRNG, không dùng account ID làm token. |
| `account_id` | Liên kết proof MFA với tài khoản vừa kiểm tra password. | Lưu ở server, không tin giá trị account do client gửi tại bước hai. |
| `created_at` / `expires_at` | Giới hạn thời gian chờ. | TTL ngắn theo chính sách; kiểm tra đồng hồ server. |
| `allowed_methods` | Những authenticator đã đăng ký và được phép dùng. | Không tự bổ sung kênh yếu từ request client. |
| `attempt_count` / rate-limit state | Giới hạn thử MFA. | Cập nhật nguyên tử, có phạm vi tài khoản + nguồn. |
| `challenge` / `nonce` | Dữ liệu một lần của giao thức (nếu có). | Tạo theo thư viện/giao thức, chống replay/cross-flow. |
| `auth_context` | Gắn phiên chờ với chính sách và mức bảo đảm. | Không được nâng quyền chỉ bằng trường tự khai báo của client. |

Một số hệ thống có thể dùng **cookie phiên chờ** hoặc token được ký/mã hóa phù hợp. Dù dùng cơ chế nào, backend vẫn phải có **trạng thái hoặc primitive chống replay và vô hiệu hóa**; không chỉ tin JWT tự mô tả mà bỏ qua việc người dùng đã đổi password, khóa account hoặc dùng challenge trước đó.

### Hai endpoint minh họa

```http
POST /auth/login
Content-Type: application/json

{"account":"user@example.test","password":"<user-input>"}

HTTP/1.1 202 Accepted
Content-Type: application/json

{"next":"mfa_required","pending_id":"<opaque-random-id>"}
```

```http
POST /auth/mfa/complete
Content-Type: application/json

{"pending_id":"<opaque-random-id>","proof":"<factor-specific-proof>"}

HTTP/1.1 200 OK
Set-Cookie: session=<opaque-session-id>; Secure; HttpOnly; SameSite=Lax
```

Ví dụ **chỉ minh họa shape**. Không hardcode plaintext password, pending ID, proof hoặc cookie vào mã nguồn/log. Cần CSRF protection phù hợp khi dùng cookie, chống replay, session fixation, HTTPS, hạn mức request và cách lưu phiên server-side. Cookie `SameSite=Lax` trong ví dụ không thay thế đánh giá CSRF của từng ứng dụng.

Một API có thể dùng response khác để tránh tiết lộ tài khoản/MFA enrollment; không mặc nhiên trả `mfa_required` cho bất kỳ username nào sau khi password chưa được kiểm tra đúng.

## 7. Ví dụ mã: tách xác minh password khỏi hoàn tất MFA

Đoạn pseudocode Python này nhấn mạnh ranh giới tin cậy. Các thành phần `attempt_gate`, `pending_store`, `mfa_verifier`, `session_service` là **dịch vụ phải triển khai và kiểm thử riêng**; đây **không phải endpoint hoàn chỉnh để đem lên production**.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # Demo, không phải default bắt buộc
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def check_password(candidate: str, stored_hash: str) -> bool:
    # Caller đã validate kiểu/UTF-8/giới hạn, format và cost của record.
    try:
        return password_hasher.verify(stored_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Record lỗi hoặc lỗi verifier phải được phân loại riêng.
        raise PasswordVerificationUnavailable()


def start_login(account_name, candidate_password, request_context):
    attempt_gate.require_admission(request_context, account_name)
    account = accounts.lookup(account_name)
    if account is None:
        apply_anti_enumeration_policy_with_bounded_cost()
        return generic_rejection()

    account_policy.require_eligible_for_auth(account)
    validate_password_record_profile(account.password_hash)
    if not check_password(candidate_password, account.password_hash):
        attempt_gate.record_password_failure(account.id)
        return generic_rejection()

    # Password đúng CHƯA phải là phiên đầy đủ.
    pending = pending_store.create_one_time(
        account_id=account.id,
        allowed_methods=account_policy.allowed_mfa_methods(account),
        context=request_context,
        ttl_seconds=180,  # Chỉ để minh họa.
    )
    return pending_challenge_response(pending.public_id)


def complete_mfa(pending_id, proof, request_context):
    pending = pending_store.load_and_reserve_atomically(pending_id)
    if pending is None or pending.is_expired:
        return generic_rejection()

    mfa_limits.require_admission(pending.account_id, request_context)
    evidence = mfa_verifier.verify_registered_factor(
        account_id=pending.account_id,
        allowed_methods=pending.allowed_methods,
        proof=proof,
        challenge_context=pending,
    )
    if not evidence.success:
        pending_store.record_failure_and_release_atomically(pending)
        return generic_rejection()

    # Consume/commit nguyên tử để proof và pending không dùng lại được.
    pending_store.complete_one_time_atomically(pending, evidence)
    account_policy.require_eligible_for_auth_id(pending.account_id)
    return session_service.create_fully_authenticated_session(
        pending.account_id, evidence, rotate_identifier=True
    )
```

**Đừng sao chép pseudocode này rồi coi nó đã an toàn**:

- Những hàm/dịch vụ được gọi là interface giả định; đoạn mã không chạy độc lập.
- Hệ thống thực phải bảo đảm việc **tiêu thụ pending và cấp session** không xảy ra race với đổi password, thu hồi yếu tố MFA hoặc khóa account. Nếu commit thành công nhưng tạo session thất bại, cần hành vi retry và idempotency được định nghĩa rõ.
- Nếu password verifier dùng Argon2id, một số hash lưu trữ có `m,t,p` cũ; profile phải được kiểm tra trước khi tính KDF. Với bcrypt/scrypt/PBKDF2, phải điều phối verifier đúng định dạng.
- Nếu tài khoản không yêu cầu MFA theo chính sách, luồng đơn yếu tố phải được xử lý rõ ràng **thay vì giả lập** rằng pending MFA luôn bắt buộc.
- `mfa_verifier` phải kiểm tra đúng giao thức của factor đã đăng ký; không chấp nhận `evidence.success` được gửi thẳng từ client.
- Mọi exception hạ tầng, timeout, rate limit cần được phân loại; không đồng nhất chúng với việc người dùng nhập sai.

## 8. Riêng với TOTP: mã đúng còn cần chống replay

**TOTP** (*Time-based One-Time Password*) tạo mã ngắn dựa trên seed bí mật và khoảng thời gian. TOTP phổ biến vì dễ dùng, nhưng **không chống phishing kiểu origin-binding**: đối thủ có thể lừa người dùng nhập mã và chuyển tiếp ngay trước khi mã hết hạn.

Một verifier TOTP được thiết kế đúng cần:

1. **Seed riêng cho mỗi authenticator** được tạo và liên kết sau khi người dùng xác thực phù hợp.
2. Bảo vệ seed bằng cơ chế bí mật/encryption at rest và giới hạn quyền; không log hoặc export seed ra analytics.
3. Xác minh mã trong **cửa sổ thời gian hẹp** phù hợp sai lệch đồng hồ, có giám sát drift.
4. Giới hạn **số lần thử mã ngắn**, bởi chỉ cần vài chữ số không tạo entropy đủ để thử vô hạn.
5. **Chống replay**: với những time-step đã được chấp nhận cho một account/authenticator, không chấp nhận lại cùng proof trong phạm vi chính sách. Trạng thái này cần cập nhật nguyên tử khi nhiều request đồng thời.
6. Gắn một lần xác minh TOTP với **pending login** đúng tài khoản và luồng, thay vì cho phép một mã ở account A hoàn tất pending login account B.

```text
TOTP authenticator secret
       + thời gian
       -> mã ngắn
       -> người dùng nhập mã cho pending login
       -> verifier xác nhận và khóa time-step đã chấp nhận
       -> pending login được tiêu thụ
```

**Không so TOTP code bằng cách log mã rồi kiểm tra thủ công**. Dùng thư viện được đánh giá cho HOTP/TOTP và primitive lưu trạng thái **last accepted step/used step** theo yêu cầu chống replay. Nếu chấp nhận lệch `±1` khoảng thời gian, logic phải xác định **step nào thực sự khớp** để ghi nhận chính xác, không chỉ lưu `now`.

### TOTP, SMS và push khác nhau về rủi ro

TOTP seed và SMS OTP không được coi là cùng vật chứa. SMS dựa vào hạ tầng viễn thông và quyền kiểm soát số; push dựa vào thiết bị/app và cơ chế xác nhận. Với push, **number matching, origin/transaction context và giới hạn spam** giúp giảm MFA fatigue nhưng không tự tạo bảo đảm origin-binding tương đương WebAuthn.

## 9. Với FIDO2/WebAuthn: xác minh proof mật mã, không xác minh một mã nhập tay

Một quy trình WebAuthn có thể gồm:

```text
Server sinh challenge ngẫu nhiên cho account/session
    |
Browser gọi WebAuthn API dưới origin hợp lệ
    |
Authenticator dùng private key tạo assertion theo RP/challenge
    |
Server nhận assertion
    |
Verifier kiểm tra challenge, origin, RP ID hash, chữ ký,
credential ID và các cờ/user verification theo policy
    |
Challenge được tiêu thụ, hoàn tất factor theo policy
```

Server lưu **khóa công khai và metadata** của credential; không cần lưu private key của authenticator. Điều này khác TOTP vốn yêu cầu server có cách xác minh dựa trên **shared secret**.

Những điểm phải kiểm soát:

- **Challenge ngẫu nhiên, một lần, có TTL** và ràng buộc với phiên/tài khoản dự kiến.
- Chỉ chấp nhận **origin và relying-party ID** đã được phê duyệt; không dùng origin tự khai của client làm nguồn tin cậy.
- Kiểm tra chữ ký bằng **public key tương ứng credential đã đăng ký** cho đúng tài khoản.
- Đánh giá **user presence (UP)** và **user verification (UV)** theo yêu cầu của mức bảo đảm, không tự mặc định mọi assertion đều có UV.
- Cập nhật metadata/counter theo quy tắc thư viện và loại authenticator; **counter bằng 0 không tự động chứng minh bị clone** trong mọi hệ sinh thái passkey.
- Quản lý thêm/xóa credential như thao tác nhạy cảm, cần xác thực phù hợp và audit.

Sử dụng thư viện WebAuthn/FIDO2 đã được bảo trì; không tự triển khai định dạng CBOR, clientDataJSON, authenticatorData hoặc chữ ký mật mã chỉ dựa trên ví dụ ngắn.

## 10. Rate limit và lockout cho từng giai đoạn

Password và MFA là hai cửa kiểm tra riêng, nên **giới hạn thử riêng nhưng có chính sách phối hợp**:

| Giai đoạn | Giới hạn cần xét | Lưu ý |
| --- | --- | --- |
| **Password** | Theo tài khoản, nguồn mạng, thiết bị, tín hiệu rủi ro; KDF concurrency. | Khóa cứng dễ bị lợi dụng làm DoS nhắm tài khoản. |
| **Pending login** | Số flow tạo mới, số flow đồng thời, TTL, chống replay. | Không phát hành pending vô hạn sau nhiều lần password đúng. |
| **TOTP/SMS** | Số lần đoán mã trong cửa sổ, theo account và pending flow; retry gửi OTP. | Mã ngắn cần giới hạn thử, kể cả khi bot có nhiều IP. |
| **Push** | Số push gửi/duyệt bị từ chối, rate limit thông báo. | Chống MFA fatigue/spam thông báo. |
| **WebAuthn** | Hạn mức request, challenge, credential enumeration, kích thước assertion. | Chống DoS và misuse dù giao thức không dựa vào mã sáu chữ số. |
| **Recovery** | Mã dự phòng, email reset, trợ giúp thủ công và thay factor. | Không dùng fallback yếu làm đường bypass toàn bộ chính sách. |

**Không tự cộng mọi lỗi vào bộ đếm password**. Chẳng hạn DB timeout, lỗi parser, seed TOTP không đọc được hoặc nhà cung cấp SMS tạm lỗi không chứng minh mật khẩu sai. Bộ đếm MFA cũng không nên tự động tăng với một proof **chưa hề được verifier xét hợp lệ về định dạng** theo cách làm khóa người dùng vô cớ; cần định nghĩa loại lỗi rõ ràng và giám sát lạm dụng ở tầng input/rate limit.

### Trạng thái phải an toàn khi chạy nhiều instance

Nếu hai request gửi cùng OTP cho một time-step hoặc cùng pending ID đồng thời, chỉ một request được tiêu thụ thành công. Sử dụng transaction/CAS/atomic primitive trên kho trạng thái chung để ghi dấu **used challenge** hoặc **last accepted step** và ngăn cấp hai session từ một proof một lần, tùy giao thức.

Không giữ transaction DB khóa tài khoản xuyên suốt phép Argon2id tốn thời gian nếu có thể dùng reservation ngắn và cập nhật trạng thái đúng cách. Tuy nhiên, việc tách transaction không được phá tính nhất quán của quyết định xác thực.

## 11. Enrollment, thay đổi factor và tránh MFA bypass

**Đăng ký factor mới** là hành động rất nhạy cảm: nếu đối thủ chỉ có phiên đăng nhập bị đánh cắp mà có thể thêm thiết bị của mình, hắn có thể biến tài khoản thành của mình mà không cần dùng MFA cũ nữa.

Một quy trình enrollment thường cần:

1. Người dùng đã xác thực đủ mức và thực hiện **reauthentication/step-up** khi thích hợp.
2. Chọn factor cho phép theo policy; không để client gán thẳng `mfa_enabled=true` hoặc thêm shared secret tùy ý.
3. Tạo hoặc bắt đầu đăng ký authenticator qua luồng an toàn; seed TOTP/credential challenge chỉ xuất qua kênh phù hợp.
4. **Chứng minh quyền kiểm soát factor mới** (ví dụ verify một mã TOTP thử nghiệm hoặc WebAuthn registration ceremony).
5. **Commit trạng thái factor** và audit an toàn; thông báo thay đổi đến kênh đáng tin hiện có.
6. Cấp hoặc cập nhật **recovery options** theo chính sách; không tự tắt MFA khi người dùng chưa có phương án dự phòng.

Với factor thay thế, cần kiểm soát **thao tác gỡ factor cũ**. Chỉ cần biết mật khẩu không nhất thiết đủ để xóa một security key đã đăng ký, nhất là khi chính sách đòi hai yếu tố. Thay đổi email/điện thoại khôi phục cũng phải được xem là thao tác rủi ro cao.

### “Remember this device” không phải bỏ MFA vĩnh viễn

Một số ứng dụng giảm tần suất MFA trên thiết bị đã tin cậy. Nếu sử dụng:

- Dùng **token thiết bị ngẫu nhiên, được bảo vệ và có TTL**, ràng buộc với người dùng và thiết bị/phiên theo thiết kế.
- Cho phép thu hồi khi thay mật khẩu, rủi ro tăng, mất thiết bị hoặc thay MFA.
- Không tin một boolean do client gửi như `remembered=true`, localStorage không được bảo vệ hoặc User-Agent đơn lẻ.
- Không dùng “remembered device” để vượt yêu cầu step-up của thao tác nhạy cảm.

Chính sách giảm tần suất MFA phải được đánh giá theo mức bảo đảm và đặc thù dịch vụ; “đã nhập MFA một lần từ nhiều năm trước” không tự là bằng chứng hiện tại.

## 12. Khi người dùng quên mật khẩu hoặc mất MFA

Khôi phục tài khoản là **đường vòng thường bị nhắm tới**. Nếu một link email có thể vừa đặt lại password vừa gỡ mọi yếu tố MFA, thì chiếm mailbox có thể đủ để tiếp quản tài khoản, dù luồng đăng nhập thông thường rất mạnh.

| Tình huống | Đường khôi phục cần xem xét | Điểm phải phòng thủ |
| --- | --- | --- |
| Quên password, vẫn có authenticator dự phòng | Reset password theo recovery policy, có thể yêu cầu yếu tố độc lập. | Token ngẫu nhiên, TTL, single-use, scope; tạo hash password mới với salt mới. |
| Nhớ password nhưng mất thiết bị MFA | Dùng authenticator khác/backup code hoặc proofing phù hợp. | Không cho password đơn độc tự gỡ MFA. |
| Mất cả password và MFA | Quy trình khôi phục có bằng chứng/đánh giá mạnh hơn. | Tránh chỉ hỏi dữ liệu cá nhân công khai hoặc qua một email vừa thay. |
| Recovery code đã dùng | Từ chối tái sử dụng, cho tạo bộ mới qua quy trình hợp lệ. | Tiêu thụ nguyên tử và rate limit. |
| Tài khoản nghi bị chiếm | Xác minh quyền sở hữu, quản lý phiên và thay factor có kiểm soát. | Không để người đang giữ phiên bị đánh cắp tự reset mọi yếu tố. |

**Recovery code** được tạo bởi CSPRNG có entropy cao và dùng một lần có quy tắc lưu/verify khác password do người dùng tự nghĩ ra. Không lưu mã dạng rõ hoặc đưa mã vào log. Nếu dùng HMAC/digest cho token entropy cao, vẫn cần ràng buộc **account, purpose, TTL và used state**; không dùng digest nhanh đó làm password hash.

Thông báo người dùng khi thay password/MFA hoặc dùng recovery nên đi qua **kênh đáng tin cậy và không chứa secret**. Đừng để yêu cầu recovery chưa được xác minh có thể tự khóa tài khoản hoặc thu hồi mọi phiên của nạn nhân.

## 13. Liên hệ với đổi mật khẩu và nâng cấp password hash

Một hệ thống có thể nâng từ bcrypt/PBKDF2 sang Argon2id hoặc tăng work factor theo thời gian. MFA **không** làm thay đổi nguyên tắc xác minh password:

1. Khi người dùng nhập password, verifier đọc đúng hash record cũ (algorithm/version/salt/cost).
2. Sau khi password khớp, hệ thống có thể xác định record cần **rehash**; nhưng việc thay hash/credential phải theo chính sách và trạng thái xác thực phù hợp.
3. Đối với luồng yêu cầu MFA, việc đăng nhập chỉ được coi là hoàn tất **sau khi MFA hợp lệ**; có thể thực hiện rehash sau full authentication và dùng CAS/version để tránh ghi đè thay đổi đồng thời.
4. Tạo record mới bằng **salt ngẫu nhiên mới và cấu hình KDF hiện hành**. Không sửa tham số trên chuỗi hash cũ, không hash lại digest cũ để coi như password mới.
5. Nếu mật khẩu bị xác định là đã lộ, có thể yêu cầu đổi password và xem xét phiên/rủi ro. **MFA thành công không làm mật khẩu bị lộ trở nên an toàn để tái sử dụng**.

### Khi đổi mật khẩu trong phiên đã đăng nhập

Đổi password là thao tác nhạy cảm và có thể yêu cầu **reauthentication/step-up** dù phiên hiện tại đã có MFA từ trước. Sau commit, cân nhắc thu hồi phiên/refresh token khác, xử lý remember-device token và thông báo thay đổi. Đừng tự tắt MFA để “giúp người dùng dễ đăng nhập hơn” sau khi đổi password.

### Khi reset password qua recovery

Token reset mật khẩu **không đồng nghĩa một phiên đã hoàn thành MFA**. Sau khi người dùng chọn password mới và được hệ thống lưu bằng KDF đúng chuẩn, quyền vào ứng dụng và quyền thay factor phải được quyết định riêng. Một số trường hợp cần đăng nhập lại và hoàn tất MFA bình thường.

## 14. Phiên, token và mức bảo đảm sau MFA

Một lỗi nguy hiểm là ghi `is_authenticated=true` ngay sau khi password đúng, sau đó giao diện chỉ **hiển thị** màn hình nhập OTP. Nếu API dữ liệu phía backend dựa vào boolean đó, kẻ tấn công có thể bỏ qua màn hình MFA và gọi API trực tiếp.

Thay vào đó, trạng thái phiên cần thể hiện rõ:

```text
Anonymous
  -> PasswordVerifiedPendingMFA   (quyền rất hạn chế)
  -> FullyAuthenticated           (quyền theo policy, MFA đã hoàn tất)
  -> StepUpAuthenticated          (quyền thao tác nhạy cảm trong thời hạn)
```

Ở phía server, middleware/authorization phải thực sự kiểm tra **mức xác thực và độ mới của factor** chứ không chỉ tin flag UI. Những endpoint đổi email, đổi MFA, tạo recovery codes, quản trị thanh toán hoặc xem thông tin nhạy cảm có thể yêu cầu step-up riêng.

### Những ranh giới cần giữ

- **Rotate session identifier** khi chuyển từ pre-auth/pending sang fully authenticated để giảm nguy cơ session fixation.
- **Cookie** bảo vệ bằng Secure, HttpOnly, SameSite phù hợp; phòng CSRF khi có cookie và kiểm tra quyền máy chủ.
- **Không ghi** JWT/refresh token, password, TOTP hoặc FIDO challenge nhạy cảm vào URL, log hoặc analytics.
- **Session revocation** khi mất thiết bị, đổi password/MFA hoặc có tín hiệu chiếm quyền; chính sách cụ thể tùy độ rủi ro.
- **Step-up freshness** đo từ thời điểm xác thực gần đây của factor yêu cầu, không lấy thời điểm đăng ký account hay “remembered device” làm thay thế.
- **Không gắn quyền chỉ bằng client hint** như `amr=["mfa"]` do client tự gửi; nếu dùng claim trong token, nó phải được server/identity provider tin cậy phát hành, kiểm tra chữ ký, audience, issuer và expiry.

## 15. Giám sát an toàn và riêng tư

Hệ thống cần ghi những sự kiện cần thiết để phát hiện brute force, MFA fatigue, enrollment bất thường và recovery abuse mà **không thu thập bí mật**:

| Sự kiện | Nên ghi | Tuyệt đối tránh |
| --- | --- | --- |
| `password_verify_failed` | Event code, request ID, nhóm nguồn/rate limit, thời gian. | Password ứng viên, toàn bộ password hash record. |
| `mfa_challenge_issued` | Phương thức theo loại, policy version, số flow tổng hợp. | Seed TOTP, OTP, private key, challenge/token bí mật. |
| `mfa_verify_failed` | Kết quả, số lượt thử theo bucket và thời điểm. | Mã OTP, assertion thô chứa dữ liệu không cần thiết, session token. |
| `mfa_factor_added_or_removed` | Loại factor, tài khoản định danh nội bộ có kiểm soát, mã sự kiện. | Seed, backup codes, thông tin bí mật trong QR provisioning. |
| `recovery_completed` | Loại recovery, thời điểm, trạng thái thu hồi phiên. | Reset token, recovery code, password mới. |
| `session_step_up_completed` | Phương thức/độ mới theo policy, event code. | Cookie, access token, bằng chứng xác thực thô. |

Giảm lưu PII không cần thiết, kiểm soát quyền đọc log/trace, theo dõi thời gian lưu và đảm bảo middleware/gateway/APM **không tự capture request body**. Đừng dùng việc che password bằng `type="password"` trên frontend làm bằng chứng rằng password không vào log.

### Metric phục vụ vận hành

- Tỷ lệ password verify thành công/thất bại và chi phí KDF (p95/p99, peak RAM/CPU, lượt đồng thời).
- Tỷ lệ MFA hoàn tất, từ chối, timeout, replay và phân bố theo loại factor.
- Số sự kiện MFA push fatigue, OTP bị thử nhiều lần và account bị nhắm mục tiêu.
- Tỷ lệ khôi phục/đổi factor, lỗi factor enrollment và số phiên bị thu hồi sau sự cố.
- False positive rate của rate limit/step-up, độ trễ tăng thêm và nhóm người dùng gặp vấn đề accessibility.

Chỉ ghi các metric **tổng hợp**, tránh nhãn chứa username, email, OTP hoặc giá trị password/hash; nếu cần correlating account thì dùng ID được bảo vệ theo quyền truy cập.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| “Đã có MFA nên lưu SHA-256(password) là đủ.” | Khi DB lộ, hash nhanh dễ bị dò ngoại tuyến; MFA không thay đổi chi phí tấn công đó. | Dùng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt riêng và cost được kiểm tra. |
| Coi password + hai câu hỏi bí mật là MFA. | Cả hai đều có thể là knowledge factors. | Yêu cầu yếu tố từ các nhóm độc lập hoặc authenticator đa yếu tố đủ chuẩn. |
| Coi email OTP là yếu tố độc lập mạnh trong mọi ngữ cảnh. | Email có thể cùng phiên/thiết bị bị chiếm và không chống phishing. | Đánh giá kênh, mức bảo đảm, ưu tiên factor chống phishing khi có thể. |
| Cấp access token đầy đủ ngay khi password đúng. | Client bỏ qua bước MFA mà vẫn gọi được API. | Chỉ tạo pending state quyền tối thiểu; cấp phiên sau đủ proof. |
| Dùng cùng một TOTP mã nhiều lần trong cùng cửa sổ. | OTP bị lộ có thể replay. | Lưu time-step được chấp nhận bằng thao tác nguyên tử, ràng buộc pending. |
| Không rate limit bước MFA vì đã giới hạn password. | Kẻ tấn công có password đúng có thể brute-force OTP. | Giới hạn riêng MFA, pending attempts, account và nguồn. |
| Lấy `mfa_verified=true` từ request client. | Client tự nâng quyền. | Xác minh proof tại backend bằng verifier và factor đã đăng ký. |
| Tự viết WebAuthn chỉ dựa trên token do JS trả về. | Bỏ sót challenge, origin/RP ID, chữ ký, user verification. | Dùng thư viện được đánh giá và enforce các điều kiện giao thức. |
| Cho thay/gỡ MFA chỉ bằng password khi phiên còn mở. | Password/phần phiên bị chiếm đủ tạo đường bypass. | Reauthentication/step-up, thông báo thay đổi và recovery policy mạnh. |
| Dùng “remember device” không thời hạn, không thu hồi. | Thiết bị/token bị đánh cắp được miễn MFA dài hạn. | Token có TTL, thu hồi, ràng buộc và đánh giá rủi ro. |
| Nhập OTP xong nhưng pending ID còn dùng lại vô hạn. | Chuyển tiếp hoặc replay flow tạo nhiều phiên trái phép. | Pending/challenge một lần, tiêu thụ nguyên tử, chống race. |
| Xem MFA là bảo vệ trước session hijacking đã xảy ra. | Session token bị đánh cắp có thể bypass bước đăng nhập. | Bảo vệ phiên/token và step-up thao tác nhạy cảm. |
| Ghi password/TOTP seed/backup code vào log debug. | Lộ bí mật trực tiếp hoặc giúp chiếm account. | Log chỉ metadata allowlist và kiểm soát các SDK thu telemetry. |

## 17. Tình huống thực hành

**Tình huống A — Hash database bị đánh cắp, hệ thống đã có SMS MFA.** Đội kỹ thuật kết luận password hash SHA-256 không cần sửa vì đối thủ vẫn thiếu SMS.

*Phân tích:* SQL/DB leak cho phép đoán mật khẩu ngoại tuyến không qua SMS. Mật khẩu có thể bị tái sử dụng trên dịch vụ khác. Cần chuyển password hashing sang KDF phù hợp có salt/cost và vẫn duy trì MFA.

**Tình huống B — Hai API tách rời, backend cấp JWT từ bước một.** Giao diện yêu cầu OTP nhưng response từ `/login/password` đã có access token đầy đủ.

*Phân tích:* OTP chỉ là rào cản giao diện. Token trước MFA phải bị giới hạn quyền hoặc hoàn toàn không phát hành token truy cập; backend kiểm tra trạng thái auth tại mọi endpoint.

**Tình huống C — Người dùng nhập mã TOTP lên trang phishing.** Trang giả chuyển tiếp password và OTP ngay sang dịch vụ thật.

*Phân tích:* TOTP thêm lớp bảo vệ nhưng không chống relay thời gian thực. Ưu tiên WebAuthn/FIDO2 dựa trên origin-binding cho tài khoản nhạy cảm; vẫn quản lý session và khôi phục an toàn.

**Tình huống D — Một người dùng nhận 30 push approval trong vài phút.** Hệ thống không giới hạn số lần gửi yêu cầu xác nhận.

*Phân tích:* Đây có thể là MFA fatigue. Giới hạn số challenge, dùng number matching/ngữ cảnh, cảnh báo và cho phép người dùng báo hành vi đáng ngờ. Nếu password đã lộ, cần xử lý rủi ro password theo chính sách.

**Tình huống E — Hai request dùng cùng OTP song song.** Cả hai đều xác nhận OTP trong cùng time-step, sau đó tạo hai session.

*Phân tích:* Bộ nhớ cục bộ hoặc ghi `used=true` sau khi tạo phiên có thể gây race. Cần lưu bước mã đã chấp nhận/tiêu thụ challenge nguyên tử trước khi hoàn tất quyền truy cập.

**Tình huống F — Người dùng mất điện thoại MFA.** Nhân viên hỗ trợ đề xuất tắt MFA chỉ sau khi nghe họ đọc tên, ngày sinh và mật khẩu.

*Phân tích:* Thông tin cá nhân có thể bị lộ; password đúng vẫn không tự chứng minh quyền loại bỏ factor. Dùng recovery code/authenticator dự phòng hoặc proofing được phê duyệt, có audit và bảo vệ chống social engineering.

**Tình huống G — WebAuthn đăng ký với origin không được kiểm tra.** Backend nhận dữ liệu từ client và chỉ lưu credential ID mà không kiểm tra ceremony/challenge.

*Phân tích:* Thiếu ràng buộc có thể cho phép đăng ký factor không đúng tài khoản/origin. Phải dùng WebAuthn registration verifier đúng giao thức và xác thực mạnh trước thao tác thêm credential.

**Tình huống H — Hệ thống nâng PBKDF2 lên Argon2id khi user đăng nhập.** Password khớp, đội ứng dụng rehash và cập nhật DB trước khi MFA hoàn tất; cùng lúc người dùng đổi password qua phiên khác.

*Phân tích:* Rehash cần CAS/version để không ghi đè password mới; thời điểm rehash phải tuân thủ policy về mức xác thực. **Password khớp không đồng nghĩa phiên đăng nhập đã hoàn tất MFA**.

### Ma trận kiểm thử cần có

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Password sai, dù OTP đúng/được giả mạo | Không tạo pending hợp lệ hay session đầy đủ. |
| Password đúng, MFA chưa hoàn tất | Chỉ có trạng thái chờ quyền tối thiểu. |
| MFA đúng, pending đúng account, chưa hết hạn | Cấp session sau khi kiểm tra đủ chính sách. |
| Pending hết TTL hoặc đã tiêu thụ | Từ chối; không cấp session từ pending cũ. |
| OTP đúng nhưng thuộc tài khoản khác | Từ chối, không tiết lộ enrollment của tài khoản khác. |
| Replay TOTP cùng time-step | Từ chối theo chính sách chống replay, kể cả hai request song song. |
| MFA lỗi hạ tầng hoặc timeout | Không tự coi là proof hợp lệ; xử lý fail closed và log lỗi nội bộ. |
| Nhiều lần sai mã ngắn qua nhiều IP | MFA limiter theo tài khoản/flow và nguồn có hiệu lực. |
| Truy cập API dữ liệu bằng token pre-MFA | Bị từ chối dù UI có thể che endpoint đó. |
| Thêm/gỡ factor khi thiếu step-up | Bị từ chối; không thay enrollment. |
| WebAuthn assertion sai origin, RP ID, challenge hoặc chữ ký | Bị verifier từ chối, không cấp phiên. |
| Password hash legacy còn được cho phép | Verify theo salt/cost cũ; rehash có điều kiện khi đủ quyền. |
| Mất MFA và recovery code đã dùng | Không replay được mã; dùng quy trình dự phòng hợp lệ. |
| Client gửi `mfa_verified=true` giả | Backend không tin, không nâng mức xác thực. |
| Sau đổi mật khẩu hoặc khóa authenticator | Phiên/token và trusted device được xử lý theo chính sách thu hồi. |
| Log, APM và error tracker | Không chứa password, OTP, seed, backup code hoặc full hash. |

## 18. Checklist triển khai password + MFA

- [ ] Lưu mật khẩu bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt riêng, work factor đã benchmark; không lưu plaintext hoặc digest nhanh.
- [ ] Phân biệt kiến trúc password-only, password + yếu tố độc lập, và authenticator mật mã đa yếu tố/passwordless.
- [ ] Ưu tiên MFA chống phishing như FIDO2/WebAuthn cho tài khoản nhạy cảm khi có thể.
- [ ] Không cấp session/access token đầy đủ cho bước password đúng nhưng MFA chưa xác minh.
- [ ] Pending MFA gắn account, method, challenge, TTL, nguồn/ngữ cảnh theo policy và có quyền tối thiểu.
- [ ] Verify proof bằng thư viện/giao thức thực, không tin kết quả boolean từ client.
- [ ] Chống replay và xử lý atomic đối với pending, TOTP time-step, recovery code/challenge.
- [ ] Giới hạn số lần thử password, OTP, push và khôi phục; thêm ngân sách CPU/RAM cho KDF.
- [ ] Chặn account enumeration và side channel phản hồi; phân loại lỗi nội bộ riêng.
- [ ] Dùng WebAuthn verifier kiểm tra challenge, origin, RP ID, chữ ký, credential ID và UV/UP theo chính sách.
- [ ] Enrollment và thay/gỡ factor cần xác thực lại/step-up phù hợp; kiểm tra quyền kiểm soát factor mới.
- [ ] Tạo phương án recovery code/authenticator dự phòng từ sớm, bảo vệ khỏi social engineering và email/SIM takeover.
- [ ] Không dùng remember-device không giới hạn; có TTL, thu hồi và chính sách kiểm soát rủi ro.
- [ ] Đổi mật khẩu, reset password và rehash có kiểm tra version/CAS, session revocation và thông báo an toàn.
- [ ] Log metadata an toàn, tuyệt đối không log password, hash record đầy đủ, OTP, seed, cookie hoặc recovery code.
- [ ] Kiểm thử bypass MFA qua API trực tiếp, replay, race, phishing, tài khoản legacy và khôi phục yếu tố.

## 19. Kết luận

**Mật khẩu và MFA bổ trợ nhau nhưng không thay thế nhau.** Password KDF mạnh với salt và tham số phù hợp giúp giảm nguy cơ khi **password hash database bị lộ**; MFA giúp giảm nguy cơ **chỉ biết password đã chiếm được tài khoản**. Một số dạng MFA như TOTP/SMS vẫn dễ bị phishing hoặc chuyển tiếp, trong khi FIDO2/WebAuthn được thiết kế để ràng buộc bằng chứng với relying party và chống phishing tốt hơn.

Một hệ thống đáng tin phải bảo vệ **cả vòng đời**: tạo và lưu password hash, giới hạn thử trực tuyến, xác minh yếu tố hai thực sự ở server, chỉ cấp phiên sau khi đủ yếu tố, bảo vệ token/phiên, thay đổi authenticator và khôi phục tài khoản an toàn. Chỉ khi các ranh giới này thống nhất, password hashing và MFA mới phát huy vai trò như hai lớp phòng vệ của cùng một kiến trúc xác thực.

### Tài liệu tham khảo

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — loại authenticator, mức bảo đảm xác thực, xác thực đa yếu tố và quản lý phiên.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — các phương pháp MFA, bảo vệ enrollment và recovery.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication, thông báo lỗi và chính sách đăng nhập.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor và lựa chọn Argon2id, bcrypt, scrypt, PBKDF2.
- W3C, [Web Authentication: WebAuthn](https://www.w3.org/TR/webauthn-3/) — public-key credentials, relying party, challenge, origin và user verification.
- RFC 6238, [TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238) — thuật toán và yêu cầu về thời gian/chống sử dụng lại OTP.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — bảo vệ session ID, cookie, session fixation và vòng đời phiên.
