# Account enumeration: ngăn rò rỉ sự tồn tại của tài khoản trong luồng xác thực

> **Chương:** Account security
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Nhận diện và ngăn **account enumeration** qua phản hồi HTTP, nội dung, thời gian xử lý, luồng đăng ký/reset mật khẩu, MFA và telemetry. Biết dùng phản hồi chung, dummy password verification có giới hạn, rate limiting và quy trình khôi phục an toàn; đồng thời hiểu password hashing bảo vệ database trước dò đoán ngoại tuyến, còn account enumeration chủ yếu khai thác hành vi của ứng dụng khi xác thực trực tuyến.

## 1. Account enumeration là gì?

**Account enumeration** là hành vi xác định một định danh như email, username, số điện thoại hoặc account ID có tương ứng với tài khoản trong hệ thống hay không. Kẻ tấn công thường tự động gửi nhiều yêu cầu tới login, đăng ký, quên mật khẩu, MFA hoặc API tra cứu để thu thập danh sách tài khoản hợp lệ.

Ví dụ, một ứng dụng trả:

- Email chưa đăng ký: **“Không tìm thấy tài khoản.”**
- Email đã đăng ký nhưng sai mật khẩu: **“Mật khẩu không chính xác.”**

Chỉ cần quan sát phản hồi, attacker có thể phân biệt hai trường hợp mà không cần đoán được mật khẩu. Danh sách email hợp lệ sau đó có thể bị dùng cho phishing, credential stuffing, password spraying, lừa đảo hỗ trợ khách hàng hoặc nhắm vào nhân viên đặc quyền.

Enumeration không nhất thiết cần lỗi bảo mật trong KDF. Một ứng dụng có thể dùng Argon2id đúng cách nhưng vẫn làm lộ danh sách tài khoản qua **HTTP status, response body, độ dài response, thời gian, redirect, cookie, email notification hoặc telemetry public**.

### Phân biệt các rủi ro

| Rủi ro | Mục tiêu của attacker | Password hashing giúp gì? |
| --- | --- | --- |
| **Account enumeration** | Tìm tài khoản nào tồn tại. | Không ngăn được nếu ứng dụng phản hồi khác nhau. |
| **Credential stuffing** | Thử cặp username/password bị lộ từ dịch vụ khác. | KDF bảo vệ hash database nếu bị lấy; không ngăn password reuse ở endpoint login. |
| **Password spraying** | Thử một vài mật khẩu phổ biến trên nhiều account. | Cost KDF tăng chi phí đoán ngoại tuyến; online cần rate limit/MFA. |
| **Offline password cracking** | Thử đoán từ bản sao password hash. | Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình đúng làm mỗi lần đoán tốn tài nguyên. |
| **Phishing** | Lừa người dùng tiết lộ credential. | KDF không ngăn được; cần MFA chống phishing và biện pháp bảo vệ khác. |
| **User discovery qua API** | Tra cứu profile, đơn hàng, invite, reset hoặc tổ chức. | KDF thường không liên quan; cần authorization và response policy. |

**Hai lớp bảo vệ khác nhau:** password hashing bảo vệ bí mật khi database hash bị lộ; chống enumeration bảo vệ thông tin tài khoản khỏi các quan sát trực tuyến. Hệ thống cần cả hai.

## 2. Kẻ tấn công quan sát được những gì?

Không chỉ nội dung thông báo. Attacker có thể gửi cùng request với nhiều định danh và so sánh các tín hiệu sau:

| Kênh quan sát | Ví dụ rò rỉ |
| --- | --- |
| **HTTP status** | Tài khoản có thật trả 401, tài khoản không tồn tại trả 404. |
| **Response body** | Một nhánh ghi “sai mật khẩu”, nhánh kia “không tìm thấy email”. |
| **Response length/headers** | JSON có field khác nhau, Content-Length, redirect hoặc cookie khác. |
| **Timing** | Tài khoản tồn tại chạy Argon2id verify, tài khoản không tồn tại trả ngay. |
| **Retry/lockout** | Chỉ tài khoản thật mới bị khóa hoặc nhận 429 sau một số lần thử. |
| **MFA challenge** | Tài khoản có MFA trả “cần OTP”, tài khoản khác trả “không tồn tại”. |
| **Registration** | “Email đã được sử dụng” xác nhận tài khoản có thật. |
| **Password reset** | “Email đã gửi” khác với “không có tài khoản”. |
| **Recovery/support** | Mã lỗi, trạng thái ticket hoặc thời gian xử lý khác nhau. |
| **Side effects** | Cookie, token, email/SMS, webhook hoặc audit event có thể quan sát/đoán được. |

Một hệ thống có thể dùng cùng câu thông báo nhưng vẫn rò rỉ qua status code hoặc thời gian. Vì vậy cần xem **toàn bộ observable behavior** của endpoint, không chỉ chuỗi text trên giao diện.

## 3. Threat model và phạm vi bảo vệ

Trước khi chọn biện pháp, hãy xác định:

- **Attacker:** người chưa đăng nhập, bot, người dùng có tài khoản bình thường, đối tác tích hợp hoặc insider có quyền hạn chế.
- **Nguồn dữ liệu attacker biết:** danh sách email công khai, tên miền công ty, username dự đoán, dữ liệu rò rỉ từ dịch vụ khác.
- **Endpoint có thể gọi:** login, signup, password reset, account recovery, MFA enrollment, invite acceptance, user search hoặc API public.
- **Giới hạn quan sát:** status/body/timing, quota, CAPTCHA, email/SMS side effect, redirect và response headers.
- **Tài khoản mục tiêu:** user thông thường, admin, service account, nhân viên, khách hàng VIP hoặc tenant cụ thể.
- **Tác động:** phishing có mục tiêu, credential stuffing, password spraying, social engineering, lạm dụng luồng recovery hoặc dò thông tin nhân sự.

Không phải mọi API đều cần che giấu sự tồn tại của account trong mọi ngữ cảnh. Ví dụ, quản trị viên đã xác thực và có quyền quản lý người dùng có thể cần xem trạng thái tài khoản. Nhưng **API public hoặc luồng trước xác thực** nên có chính sách rõ ràng và không vô tình tiết lộ trạng thái qua lỗi.

### Nguyên tắc thiết kế

1. **Generic response:** phản hồi bên ngoài giống nhau cho các trạng thái nhạy cảm.
2. **Comparable work:** tránh nhánh không tồn tại trả về tức thì trong khi nhánh có tài khoản chạy KDF đắt tiền.
3. **Consistent state transitions:** không làm lộ lockout, MFA hoặc account status qua response.
4. **Abuse resistance:** rate limit theo IP và định danh đã chuẩn hóa, quota toàn hệ thống, KDF concurrency limit.
5. **Out-of-band delivery:** email/SMS được xử lý bất đồng bộ; không chờ gửi để quyết định response public.
6. **Internal observability:** log/metrics phân biệt nguyên nhân bên trong nhưng không đưa chi tiết đó cho caller.
7. **Recovery without disclosure:** người dùng thật có cách khôi phục tài khoản, nhưng attacker không biết định danh có tồn tại hay không.

## 4. Phản hồi chung cho login

Một API login không nên cho biết username/email có tồn tại hay không.

### Hành vi không an toàn

~~~http
POST /login
Content-Type: application/json

{"email":"alice@example.test","password":"wrong"}
~~~

Tài khoản có tồn tại:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_PASSWORD"}
~~~

Tài khoản không tồn tại:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"ACCOUNT_NOT_FOUND"}
~~~

Attacker không cần đo timing; chỉ cần so mã lỗi.

### Hành vi phù hợp hơn

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"INVALID_CREDENTIALS","message":"Thông tin đăng nhập không hợp lệ."}
~~~

Dùng cùng phản hồi công khai cho:

- Account không tồn tại.
- Password không đúng.
- Account bị vô hiệu hóa/khóa nếu policy yêu cầu che trạng thái.
- Credential không còn hợp lệ.
- MFA chưa thể hoàn tất, tùy thiết kế flow và thông tin caller đã được phép biết.

**Không nhất thiết mọi lỗi kỹ thuật phải trả 401.** Nếu DB/KMS/KDF backend thực sự unavailable, dịch vụ có thể trả lỗi tạm thời chung như 503. Tuy nhiên, không để một tài khoản cụ thể trả 503 trong khi account khác trả 401 chỉ vì trạng thái account có thể được suy ra từ dependency path. Cần phân biệt lỗi dịch vụ với mismatch, nhưng không tiết lộ account existence.

Nếu KMS/pepper chỉ được gọi ở nhánh account có thật còn nhánh dummy không dùng KMS, một KMS outage cũng có thể tạo timing/status side channel. Khi dependency bắt buộc của dịch vụ không sẵn sàng, có thể dùng readiness/circuit breaker để áp cùng phản hồi service-unavailable cho toàn bộ nhóm request bị ảnh hưởng; hoặc thiết kế dependency path tương đương đã được review. Không để response phụ thuộc vào việc định danh có account hay không.

### Hợp đồng response

- Status code, response body schema và headers phải nhất quán cho các trường hợp **credential không hợp lệ**.
- Không trả field như account_exists, account_status, mfa_enabled hoặc password_expired trước khi caller được xác thực và có quyền biết.
- Không đưa internal error code, SQL error, scheme/cost hash hoặc exception detail vào response public.
- Không redirect tới các trang khác nhau theo trạng thái tài khoản nếu redirect có thể quan sát.
- Không cache phản hồi nhạy cảm ở shared proxy; dùng Cache-Control phù hợp, thường là no-store cho auth response.
- Nội dung bản địa hóa không được vô tình dùng câu khác nhau cho cùng nhóm lỗi.

## 5. Timing side channel: vì sao tài khoản không tồn tại thường trả lời nhanh hơn?

Với account tồn tại, backend thường:

1. Chuẩn hóa định danh.
2. Tra credential.
3. Đọc scheme, salt và cost.
4. Chạy Argon2id/bcrypt/scrypt/PBKDF2 verify.
5. Kiểm tra account state/MFA/session.

Với account không tồn tại, một triển khai ngây thơ có thể trả về ngay sau bước tra DB. Sự chênh lệch hàng chục hoặc hàng trăm mili giây có thể đo được qua nhiều request, dù response body giống hệt.

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant API
    participant DB
    participant KDF

    A->>API: Login với email tồn tại
    API->>DB: Lookup credential
    DB-->>API: Hash có thật
    API->>KDF: Verify Argon2id
    KDF-->>API: Mismatch sau khi chạy KDF
    API-->>A: INVALID_CREDENTIALS

    A->>API: Login với email không tồn tại
    API->>DB: Lookup credential
    DB-->>API: Không có record
    Note over API: Triển khai ngây thơ trả ngay
    API-->>A: INVALID_CREDENTIALS
~~~

Hai response có thể giống nhau về JSON nhưng timing khác nhau. Attacker có thể lặp lại, lấy median/percentile và lọc nhiễu mạng để suy luận.

### Đo timing đúng cách

- Dùng nhiều lần thử trong môi trường được phép và so **phân phối**, không chỉ một request.
- So p50/p95 và khoảng tin cậy theo từng nhóm thử nghiệm; median giảm ảnh hưởng outlier nhưng không chứng minh timing-safe.
- Thử từ nhiều mạng/region, có và không có cache warm-up.
- Kiểm tra account hiện có với các scheme/cost khác nhau trong giai đoạn migration.
- Kiểm tra các trường hợp account disabled/locked, email chưa xác minh và MFA enrollment.
- Đo cả response time lẫn headers/body length/redirect; không chỉ thời gian KDF.

Không cần thực hiện enumeration trên tài khoản người dùng thật để test; dùng **synthetic accounts và định danh giả** trong staging.

## 6. Dummy password verification để cân bằng nhánh không tồn tại

Một biện pháp thường dùng là tạo sẵn một **dummy password hash** bằng KDF mục tiêu, rồi khi account không tồn tại vẫn gọi verifier với password ứng viên và dummy hash đó. Như vậy nhánh “không tìm thấy record” cũng thực hiện công việc KDF có chi phí gần tương đương profile được chọn.

~~~text
if account exists and credential is eligible:
    verify(candidate_password, stored_hash)
else:
    verify(candidate_password, fixed_dummy_hash)

return generic_invalid_credentials
~~~

Dummy hash:

- Được tạo **một lần khi provisioning/deploy** bằng thư viện password hashing chuẩn.
- Có scheme/variant và cost gần với profile xác minh phổ biến hiện hành.
- Dùng salt ngẫu nhiên được sinh bởi thư viện khi tạo hash.
- Không được tạo lại ngẫu nhiên cho mỗi request, vì bản thân việc tạo hash mới làm chi phí/độ trễ khác.
- Không cần lưu mật khẩu plaintext tương ứng; chỉ cần encoded hash đã tạo sẵn.
- Không được dùng để cấp session trong bất kỳ trường hợp nào.
- Khi policy KDF đổi, phải cập nhật dummy profile và kiểm thử tương thích trước khi rollout.

**Dummy hash không phải credential của một user** và không nên được đưa vào bảng người dùng như một account giả có thể đăng nhập.

### Ví dụ Python với argon2-cffi

Ví dụ sau minh họa ứng dụng chỉ sử dụng **một profile Argon2id hiện hành**. Dummy PHC được provision sẵn bằng một mật khẩu ngẫu nhiên có entropy cao; plaintext đó không được giữ lại. Encoded hash có thể được cấu hình vì nó không phải password của người dùng.

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, ví dụ 64 MiB; phải benchmark.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Được tạo offline/provisioning bằng cùng policy, không tạo mỗi request.
DUMMY_ARGON2ID_PHC = load_validated_dummy_phc_from_config()


class PasswordVerifierUnavailable(Exception):
    pass


def verify_login_candidate(candidate_password, credential):
    eligible = (
        credential is not None
        and credential.login_allowed
        and credential.scheme == "argon2id"
        and credential.profile == "current"
    )

    # Account không tồn tại hoặc không được phép password-login
    # vẫn thực hiện một phép dummy verify theo profile hiện hành.
    encoded_hash = (
        credential.encoded_hash
        if eligible
        else DUMMY_ARGON2ID_PHC
    )

    try:
        matched = hasher.verify(encoded_hash, candidate_password)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError) as exc:
        # Không chuyển lỗi backend/format thành password mismatch.
        raise PasswordVerifierUnavailable() from exc

    # Dummy hash tuyệt đối không thể tạo ra đăng nhập thành công.
    return bool(eligible and matched)
~~~

Đây là **mẫu minh họa**, cần hoàn thiện interface repository/config/error cho ứng dụng thật. Một số điểm quan trọng:

- Hàm load dummy hash cần xác nhận scheme là **Argon2id**, parameters nằm trong allowlist và có thể verify bằng phiên bản thư viện đang chạy.
- Đoạn code chỉ minh họa dịch vụ có một profile Argon2id hiện hành. Nếu hệ thống vẫn cho phép credential legacy, phải dispatch verifier legacy theo allowlist và giữ đúng input profile/cost đã lưu; không dùng ví dụ này để âm thầm từ chối tài khoản legacy. Timing khác nhau giữa các profile cần được đánh giá riêng.
- Nếu dummy PHC lỗi hoặc không tương thích, readiness/health check phải phát hiện trước khi phục vụ login.
- Không bắt mọi exception rồi trả false; lỗi KMS/native binding/DB khác với mismatch.
- Account locked/disabled có thể đi vào nhánh dummy theo policy để không lộ trạng thái; tuyệt đối không cấp session.
- Không dùng ví dụ này làm bằng chứng mọi nhánh đã constant-time; DB lookup, cache, queue và mạng vẫn tạo timing variance.

### Hạn chế khi hệ thống có nhiều thuật toán legacy

Trong quá trình chuyển từ bcrypt/PBKDF2/scrypt sang Argon2id, **cost giữa các credential có thể khác nhau**. Một dummy Argon2id hash không tự cân bằng hoàn toàn với một bcrypt hash nhanh hơn hoặc PBKDF2 có iteration khác. Attacker có thể suy ra profile hoặc sự tồn tại từ phân phối timing.

Các lựa chọn cần cân nhắc:

1. **Rút ngắn thời gian tồn tại của legacy:** ưu tiên rehash-on-login khi verify thành công và có kế hoạch recovery cho tài khoản dormant.
2. **Profile-aware workload equalization:** đánh giá các profile legacy được hỗ trợ và bổ sung công việc có giới hạn để giảm chênh lệch có thể đo; phải benchmark vì tăng KDF work cho request.
3. **Dummy profile phù hợp:** giữ một hoặc một số dummy hash cho cohort đã định nghĩa nếu cần, nhưng không cho client quyết định profile.
4. **Generic response + rate limit + monitoring:** luôn cần, ngay cả khi đã dùng dummy hash.
5. **Không tuyên bố constant-time tuyệt đối:** phân biệt thời gian mạng, database, queue, cache và thuật toán là khó; mục tiêu là giảm tín hiệu hữu ích cho attacker trong threat model đã đánh giá.

Không nên chạy tất cả KDF legacy dummy trên mỗi request để cố đạt thời gian bằng nhau; chi phí có thể trở thành DoS. Mọi equalization cần **giới hạn tài nguyên và kiểm thử tải**.

## 7. Account disabled, locked và password expired

Account status cũng có thể bị lộ nếu backend xử lý khác nhau:

| Trạng thái thật | Phản hồi dễ gây lộ | Phản hồi public phù hợp |
| --- | --- | --- |
| Account không tồn tại | 404 ACCOUNT_NOT_FOUND | Thông tin đăng nhập không hợp lệ. |
| Password sai | 401 WRONG_PASSWORD | Thông tin đăng nhập không hợp lệ. |
| Account disabled | 403 ACCOUNT_DISABLED | Phản hồi chung hoặc hướng dẫn chung đã được duyệt. |
| Account locked | 423 ACCOUNT_LOCKED | Phản hồi chung, rate limiting có kiểm soát. |
| Email chưa xác minh | 403 EMAIL_NOT_VERIFIED | Phản hồi chung; hướng dẫn xác minh chỉ khi có quyền phù hợp. |
| Password cần đổi | 403 PASSWORD_EXPIRED | Không lộ trước khi chứng minh quyền; dùng flow step-up riêng. |

Đây là **quy tắc phản hồi public**, không có nghĩa backend phải quên trạng thái thật. Nội bộ vẫn cần lưu account status và từ chối session đúng cách.

### Có nên chạy verify cho account disabled?

Tùy threat model và chính sách. Nếu account disabled trả ngay còn account active chạy Argon2id, attacker có thể phân loại. Có thể thực hiện **dummy KDF** cho các trạng thái bị chặn trước password verification. Với account có credential thật, một số hệ thống vẫn chạy verify thật rồi chỉ từ chối sau khi kiểm tra account state, nhưng cách này có thể tiết lộ qua cost khác nhau. Phải lựa chọn và đo.

**Không được cấp session chỉ vì mật khẩu khớp** khi account bị khóa/disabled, chưa xác minh email theo policy hoặc bị yêu cầu step-up. Anti-enumeration không được làm suy yếu authorization.

## 8. Đăng ký tài khoản: tránh thông báo “email đã tồn tại”

Signup thường có response rất rõ:

~~~text
Email chưa tồn tại -> "Đăng ký thành công"
Email đã tồn tại   -> "Email đã được sử dụng"
~~~

Điều này cung cấp một API kiểm tra danh sách email miễn phí.

### Response chung

Ví dụ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "Nếu địa chỉ này đủ điều kiện, bạn sẽ nhận được hướng dẫn tiếp theo."
}
~~~

Response này có thể dùng cho cả trường hợp account mới được tạo và email đã có tài khoản, tùy thiết kế sản phẩm. Nếu email đã tồn tại, hệ thống có thể gửi hướng dẫn đăng nhập/khôi phục chung cho chính chủ, nhưng phải tránh tạo email spam hoặc tiết lộ thông tin cho người gửi request.

### Xử lý backend

- Chuẩn hóa email/username theo **quy tắc định danh ổn định** trước lookup; không tự áp quy tắc đặc thù nhà cung cấp email như bỏ dấu chấm hoặc xóa phần plus-tag nếu hệ thống không định nghĩa như vậy.
- Đặt unique constraint ở database để chống hai request signup đồng thời tạo hai account cùng định danh.
- Xử lý conflict nội bộ rồi trả response public chung.
- Gửi email qua **outbox/worker bất đồng bộ**, không chờ SMTP hoặc provider phản hồi trước khi trả.
- Rate limit signup theo IP, normalized identifier và các tín hiệu abuse; không dùng response khác nhau để báo account tồn tại.
- Không tạo password hash cho account duplicate rồi bỏ đi nếu không cần; KDF vô ích có thể tạo DoS. Nếu các nhánh có timing khác biệt, xử lý bằng response policy và workload đã đo.
- Không phát token activation cho account hiện hữu chỉ vì attacker nhập email của nạn nhân.

### Cạnh tranh signup

Hai request cùng email có thể đồng thời qua bước kiểm tra “chưa tồn tại”. **Unique constraint** phải là điểm quyết định cuối cùng. Nếu một request thắng và request kia bị conflict, hai response public vẫn giống nhau; không gửi hai invitation hoặc tạo trạng thái nửa vời.

## 9. Quên mật khẩu/reset: luôn phản hồi như nhau

Password reset là endpoint enumeration phổ biến vì người dùng thường nhập email và hệ thống biết rõ có tài khoản hay không.

### Response public

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "Nếu tài khoản đủ điều kiện, hướng dẫn khôi phục sẽ được gửi."
}
~~~

Trả cùng status/body cho:

- Email không có tài khoản.
- Email có tài khoản và đủ điều kiện reset.
- Account đã bị disabled hoặc bị hạn chế recovery.
- Request đã được gửi trước đó và đang trong cooldown.

Trường hợp rate-limited hoặc dependency lỗi có thể cần response riêng theo chính sách dịch vụ, nhưng phải tránh mã lỗi riêng gắn với sự tồn tại của account. Không trả reset token, link hay trạng thái gửi email trong response.

### Luồng xử lý an toàn

1. Validate cấu trúc input và giới hạn độ dài.
2. Chuẩn hóa identifier theo quy tắc đã định nghĩa.
3. Rate limit theo IP và identifier đã bảo vệ (ví dụ HMAC của normalized identifier trong limiter), không dùng raw email làm metric label.
4. Tạo request/event nội bộ với ID duy nhất; **không tạo token cho account không tồn tại**.
5. Nếu account tồn tại và policy cho phép, tạo reset token ngẫu nhiên bằng CSPRNG, lưu **digest của token** cùng expiry/consumed/revision.
6. Ghi notification/outbox trong transaction; gửi bất đồng bộ.
7. Trả response chung, không đợi email provider.
8. Khi token được dùng, kiểm tra expiry, one-time consumption và account revision trong transaction; thay password bằng Argon2id (hoặc policy hiện hành) với salt mới.
9. Thu hồi token khác/session theo policy, tăng credential revision/session epoch.
10. Ghi audit event không chứa token hoặc mật khẩu.

**Không lưu reset token plaintext trong database/log.** Một lựa chọn phổ biến là token có entropy cao, gửi cho người dùng qua kênh đã xác minh, và chỉ lưu digest để đối chiếu. Token phải có thời hạn, dùng một lần và được ràng buộc đúng account/action.

### Tránh side channel qua email delivery

Không gửi email đồng bộ rồi trả response sau khi provider hoàn tất. Tài khoản tồn tại có thể mất 200 ms đến vài giây, tài khoản không tồn tại trả ngay. Thay vào đó:

- Ghi outbox event và trả response theo SLA đã thiết kế.
- Worker xử lý email bất đồng bộ, có retry/backoff và dedup.
- Không đưa raw reset token vào metric/log; nếu cần link trong email, chỉ worker được quyền truy cập secret theo thời gian cần thiết.
- Không cung cấp API public để kiểm tra trạng thái email đã gửi cho một địa chỉ cụ thể.
- Bounce/complaint feedback từ email provider không được phản hồi ngược cho requester chưa xác thực.

## 10. Account recovery, MFA và thay đổi thông tin bảo mật

Các luồng này có thể tiết lộ nhiều hơn login:

- “Tài khoản này đã bật MFA.”
- “Không có số điện thoại nào khớp.”
- “Recovery code không hợp lệ vì account không tồn tại.”
- “Bạn chưa đăng ký passkey.”
- “Địa chỉ email mới đã thuộc tài khoản khác.”

| Flow | Điều tránh tiết lộ | Hướng xử lý |
| --- | --- | --- |
| MFA challenge | Account có bật MFA hay không trước khi xác thực đủ. | Dùng response/flow chung; chỉ hiển thị phương thức sau bước xác minh thích hợp. |
| Recovery code | User có recovery code đã đăng ký hay không. | Không tiết lộ trạng thái; verify theo account context và one-time policy. |
| Passkey/WebAuthn | Có credential cho email/username hay không. | Dùng discoverable/conditional UI và phản hồi không làm lộ account registry; tuân thủ giao thức. |
| Thêm/đổi email | Email mới đã được dùng bởi người khác. | Phản hồi chung và xác minh quyền sở hữu; không tiết lộ chủ tài khoản hiện tại. |
| Đổi số điện thoại | Số có account hay không. | Không cung cấp API lookup public; xác minh kênh và authorization. |
| Invite acceptance | Email đã thuộc tenant/account nào. | Token invite có scope/expiry, response chung trước xác thực. |

**Sau khi người dùng đã xác thực và có quyền**, ứng dụng có thể cần hiển thị phương thức MFA đã đăng ký hoặc account profile. Khi đó cần authorization, step-up phù hợp và kiểm soát tenant. Mục tiêu không phải che mọi thông tin khỏi chính chủ, mà là không tiết lộ cho caller chưa chứng minh quyền.

### MFA không thay thế chống enumeration

MFA làm giảm nguy cơ password-only takeover, nhưng attacker vẫn có thể dùng account enumeration để chọn nạn nhân, nhắm phishing hoặc gây spam OTP. Không gửi push/SMS cho mọi request lặp lại; cần rate limit, anti-fatigue, challenge binding và giới hạn số lần gửi.

## 11. Identifier normalization: định danh phải được xử lý nhất quán

Nếu login chuẩn hóa email khác signup hoặc password reset, hệ thống có thể tạo ra hai biểu diễn khác nhau cho cùng tài khoản, hoặc tạo thêm side channel qua lỗi “email không hợp lệ”.

Nguyên tắc:

- Định nghĩa rõ canonicalization cho từng loại identifier.
- Với email, domain có thể được chuẩn hóa theo quy tắc DNS/IDNA; phần local-part có quy tắc riêng và không nên tự ý lowercase/xóa dấu chấm theo nhà cung cấp.
- Với username, quyết định rõ có phân biệt hoa/thường hay không, có hỗ trợ Unicode không và cách xử lý confusable characters.
- Sử dụng cùng logic ở registration, login, recovery và uniqueness constraint.
- Không tự động normalize **password** theo quy tắc identifier; password input profile phải theo chính sách mật khẩu đã định nghĩa và version hóa.
- Giới hạn kích thước input trước lookup/KDF để tránh request cực lớn gây DoS.
- Không trả lỗi khác nhau có thể xác nhận một identifier đã tồn tại chỉ vì nó dùng một dạng Unicode khác.

### HMAC identifier cho rate-limit key

Limiter có thể dùng key dẫn xuất thay vì raw email:

~~~text
normalized_identifier
  -> HMAC(server_limiter_key, normalized_identifier)
  -> rate_limit_key
~~~

Key HMAC phải được bảo vệ và version hóa; không dùng SHA-256(identifier) đơn thuần nếu email/username có thể đoán được và attacker có thể thực hiện dictionary lookup. HMAC này chỉ là **pseudonymous limiter key**, không biến dữ liệu thành vô danh tuyệt đối; vẫn cần giới hạn retention và quyền truy cập.

## 12. Rate limiting và chống tự động hóa enumeration

Response chung giảm tín hiệu nhưng không chặn attacker gửi hàng triệu request. Cần rate limiting nhiều lớp:

1. **IP/network:** giảm tốc độ từ một nguồn, lưu ý proxy/NAT và IP spoofing qua header không tin cậy.
2. **Normalized identifier:** giới hạn thử login/reset cho cùng định danh kể cả account chưa tồn tại.
3. **Device/session risk:** tín hiệu rủi ro đã được thu thập hợp pháp và có giới hạn.
4. **Global endpoint budget:** bảo vệ DB, KDF, email/SMS provider và queue.
5. **KDF concurrency:** giới hạn số Argon2id/scrypt verify đồng thời, queue bounded và timeout.
6. **Step-up/challenge:** chỉ kích hoạt theo policy/risk, tránh tiết lộ account-specific state.
7. **Progressive response:** 429/cooldown áp dụng theo quy tắc không phân biệt account tồn tại; tránh lockout vĩnh viễn cho phép attacker DoS nạn nhân.

### Cẩn thận với account lockout

Nếu chỉ account tồn tại mới có counter lockout và response 423, attacker có thể enumeration và đồng thời khóa tài khoản nạn nhân. Có thể dùng rate-limit theo identifier cho cả định danh chưa tồn tại, kết hợp IP/global/device risk và progressive delay. Không tạo cơ chế mà attacker chỉ cần biết email là khóa account nạn nhân mãi mãi.

**Rate limiting không được phụ thuộc duy nhất vào Redis.** Khi Redis failover/mất counter, vẫn cần edge/local fallback và KDF budget. Mode degraded phải có giới hạn; không bỏ toàn bộ kiểm soát chỉ để endpoint login luôn trả 200.

## 13. Không nhầm generic response với constant-time

Một response chung chỉ che **một phần** thông tin. Không có một câu trả lời generic nào tự biến cả hệ thống thành constant-time.

| Biện pháp | Giải quyết | Không giải quyết hoàn toàn |
| --- | --- | --- |
| Generic status/body | Tránh phân biệt trực tiếp bằng response. | Timing, email side effects, rate-limit differences. |
| Dummy KDF verify | Giảm chênh lệch giữa missing account và KDF verify. | DB/cache/network, nhiều legacy cost, queue contention. |
| Rate limit | Giảm số lần đo và lạm dụng. | Một tín hiệu rõ vẫn có thể rò sau vài request. |
| Async email/outbox | Giảm timing do provider delivery. | Bounce/notification abuse nếu flow không thiết kế tốt. |
| Uniform lockout/step-up policy | Giảm leak account status. | Không thay thế authorization/MFA thật. |
| Constant-time byte comparison | Giảm timing leakage khi so digest có độ dài phù hợp. | Không làm toàn bộ login flow constant-time. |

**Không tự viết hàm so sánh hash bằng vòng lặp byte thông thường** rồi coi là timing-safe. Hãy dùng API verify của thư viện password hashing; với raw digest cần so sánh byte, dùng primitive constant-time thích hợp sau khi kiểm tra định dạng và độ dài.

**Không dùng sleep ngẫu nhiên làm biện pháp chính.** Random delay có thể làm phép đo khó hơn trong ngắn hạn nhưng attacker có thể lấy nhiều mẫu; đồng thời tạo tài nguyên chờ và tăng DoS. Workload equalization, generic response, rate limit và observability mới là các lớp chính.

## 14. Log và telemetry nội bộ: phân biệt lỗi mà không tiết lộ ra ngoài

Bên ngoài có thể trả một lỗi chung, nhưng backend vẫn phải phân biệt nguyên nhân để vận hành:

~~~text
auth_login_outcome{result="invalid_credentials"}
auth_login_outcome{result="rate_limited"}
auth_login_outcome{result="dependency_error"}
auth_login_outcome{result="mfa_pending"}
auth_login_outcome{result="session_issued"}

auth_enumeration_dummy_verify_total
auth_password_verify_duration_seconds
auth_rate_limit_decision_total
auth_recovery_request_total
auth_recovery_delivery_total
~~~

Các metric trên chỉ là tên minh họa. Label phải là enum hữu hạn, không chứa email, username, IP, session ID, token, password, PHC hash hay exception text. Không gắn label account_exists=true/false vào hệ thống metrics có thể truy cập rộng.

### Event log an toàn

~~~json
{
  "event": "auth.login.terminal",
  "correlation_id": "opaque-request-id",
  "result": "invalid_credentials",
  "auth_method": "password",
  "kdf_scheme": "argon2id",
  "risk_action": "normal",
  "timestamp": "2026-11-29T10:00:00Z"
}
~~~

Đây là event minh họa. Nếu cần user reference để điều tra, dùng identifier nội bộ đã được kiểm soát trong **audit store riêng**, có ACL/retention; không đưa vào label metric. Không ghi request body, mật khẩu normalized, reset token hoặc encoded hash.

### Phân biệt outcome nội bộ

- **invalid_credentials:** response chung cho không tồn tại/sai mật khẩu theo policy.
- **account_policy_denied:** account bị disabled/locked nhưng không tiết lộ cho caller.
- **verifier_error:** PHC lỗi, unsupported scheme, KDF native provider hỏng.
- **dependency_error:** DB/KMS/session store không đáp ứng.
- **rate_limited:** bị chặn bởi anti-abuse policy.
- **mfa_stepup_required:** password đã qua nhưng còn bước MFA.
- **session_issued:** hoàn tất xác thực và cấp session.

Không gộp verifier_error vào invalid_credentials; nếu làm vậy, outage thư viện có thể bị nhầm thành người dùng nhập sai, gây khóa tài khoản và làm chậm phản ứng sự cố.

## 15. Kiểm thử account enumeration trong môi trường kiểm soát

Kiểm thử bằng **synthetic accounts**, không dùng danh sách email khách hàng hoặc nhân viên. Chuẩn bị:

- Một nhóm định danh giả có account thử nghiệm, hash Argon2id và trạng thái active.
- Một nhóm định danh giả không có record.
- Có thể thêm account disabled/locked, MFA-enabled và credential legacy để kiểm tra chênh lệch.
- Cùng loại request, cùng password candidate, cùng client và cùng network path.

### Ma trận kiểm thử

| Trường hợp | Phản hồi public mong đợi | Điều cần kiểm tra |
| --- | --- | --- |
| Account tồn tại, password sai | Generic invalid credentials. | Verify KDF được thực thi và result nội bộ mismatch. |
| Account không tồn tại | Cùng generic invalid credentials. | Dummy KDF hoặc equalization; không trả sớm rõ rệt. |
| Account disabled | Không lộ disabled status trước xác thực. | Không cấp session, response/timing được đánh giá. |
| Account locked | Không lộ lockout theo định danh. | Rate limit/cooldown nhất quán, chống attacker khóa nạn nhân. |
| Account có MFA | Không lộ MFA enrollment trước bước được phép. | Không cấp session khi MFA chưa hoàn tất. |
| Signup email mới | Response chung. | Account được tạo theo policy, email bất đồng bộ. |
| Signup email đã tồn tại | Cùng response signup. | Unique constraint, không phát invitation sai. |
| Password reset email mới | Response chung “nếu đủ điều kiện”. | Không tạo token cho user không tồn tại, không lộ delivery time. |
| Password reset email có account | Cùng response. | Token digest/expiry/one-time; email worker async. |
| Recovery code sai/không tồn tại | Không phân biệt trạng thái tài khoản. | Không replay code, không bypass MFA. |
| Rate limiter chặn | Cùng policy response cho identifier có/không tồn tại. | Không chỉ account thật mới bị throttle. |
| Redis/KMS/DB outage | Generic service error theo policy. | Không biến dependency error thành mismatch hoặc bypass. |
| Identifier Unicode/case variation | Kết quả theo canonicalization policy. | Không tạo alias hoặc side channel. |
| Header/body/redirect | Không khác biệt theo account existence trong nhóm lỗi tương đương. | Status, length, headers, cookie, cache behavior. |

### Kiểm thử timing

- Chạy nhiều mẫu cho từng nhóm và **ngẫu nhiên hóa thứ tự** request để giảm bias do tải/thời điểm.
- Dùng cùng candidate password và cùng loại client.
- Đo median, p95 và phân phối đầy đủ; không chỉ nhìn trung bình.
- Lặp lại khi cache warm/cold, khi có concurrency và sau failover.
- Kiểm tra legacy profiles riêng; Argon2id current và bcrypt legacy có thể tạo timing khác.
- Dùng thống kê để xác định chênh lệch có ý nghĩa thực tế, nhưng không tuyên bố constant-time chỉ vì hai median gần nhau.

**Không có một ngưỡng timing universal** áp dụng cho mọi mạng. Mục tiêu là giảm khả năng phân loại trong threat model và kết hợp rate limiting, không phải cam kết mọi response có số microsecond bằng nhau.

### Test side effects

Ngoài HTTP, kiểm tra:

- Email/SMS được gửi đúng trường hợp, không gửi đồng bộ làm lộ timing.
- Không có reset token trong response/log.
- Cookie/redirect/Location không khác nhau theo trạng thái.
- CAPTCHA/risk challenge không vô tình chỉ xuất hiện cho account tồn tại.
- Metrics/traces không chứa identifier hoặc password.
- Error tracking không ghi exception có PHC string.

## 16. Tình huống thực hành: API reset mật khẩu làm lộ danh sách email

Một dịch vụ trả JSON chung nhưng khi email có account thì gọi SMTP trực tiếp trước khi trả response. Email không tồn tại trả sau 25 ms; email tồn tại trả sau 450 ms. Attacker gửi cùng request nhiều lần, lấy median và xây dựng danh sách email hợp lệ.

### Cách sửa

1. Trả cùng **202 Accepted** và cùng response body cho mọi email có định dạng hợp lệ.
2. Chuẩn hóa identifier theo cùng policy của signup/login.
3. Rate limit theo IP và identifier HMAC; áp quota global cho reset/email provider.
4. Chỉ khi account tồn tại và policy cho phép, tạo token ngẫu nhiên và lưu digest, expiry, consumed state.
5. Ghi notification event vào outbox trong transaction; trả response không chờ SMTP.
6. Worker gửi email sau commit; retry có dedup, không log raw token.
7. Không cung cấp endpoint public hỏi “email này đã gửi chưa?”.
8. Theo dõi delivery failure nội bộ mà không phản hồi trạng thái account cho requester.
9. Test với synthetic account và non-account, cả response/timing/side effect.
10. Kiểm tra reset token dùng một lần, session revocation và password hash Argon2id mới.

**Không tạo token giả rồi gửi cho mọi địa chỉ chỉ để cân bằng thời gian.** Việc đó gây spam, tăng chi phí provider và có thể làm người dùng thật bị làm phiền. Thay vào đó, xử lý asynchronous và kiểm soát response/queue hợp lý.

## 17. Checklist production

1. **Xác định endpoint trước xác thực** có thể tiết lộ sự tồn tại account: login, signup, reset, recovery, MFA, invite và lookup.
2. **Dùng generic response** cho các trạng thái credential không hợp lệ tương đương; nhất quán status/body/headers/redirect.
3. **Đo timing side channel**, không chỉ kiểm tra câu thông báo; dùng synthetic accounts và nhiều mẫu.
4. **Dùng dummy KDF verification** cho nhánh account không tồn tại hoặc trạng thái bị chặn khi phù hợp, với hash provision sẵn và cost được benchmark.
5. **Đánh giá legacy hash heterogeneity**; dummy Argon2id không tự cân bằng bcrypt/PBKDF2/scrypt cũ.
6. **Không gọi SMTP/SMS đồng bộ** trong request reset/signup; dùng outbox và worker bất đồng bộ.
7. **Reset token ngẫu nhiên, lưu digest, expiry và consume một lần**; thay password hash/revision/session epoch nguyên tử theo policy.
8. **Rate limit nhiều lớp** theo IP, normalized identifier, global endpoint và KDF concurrency; fallback khi Redis lỗi vẫn có giới hạn.
9. **Không để account lockout thành công cụ DoS**; cooldown/step-up không tiết lộ account state.
10. **Không trả MFA enrollment/account status** trước khi caller chứng minh quyền phù hợp.
11. **Identifier canonicalization thống nhất** giữa registration/login/reset; không áp dụng quy tắc email của nhà cung cấp một cách tùy tiện.
12. **Tách nội bộ và public outcome**: mismatch khác verifier/backend error, nhưng response public không tiết lộ account existence.
13. **Không log hoặc metric label** password, email, username, IP đầy đủ, PHC hash, salt/digest, pepper hoặc reset/session token.
14. **Kiểm thử header/body/length/redirect/cookie/timing/side effects**, không chỉ status code.
15. **Kiểm thử multi-instance/failover** để limiter, dummy hash và response policy vẫn nhất quán.
16. **Giữ password hashing đúng policy**: Argon2id ưu tiên khi phù hợp, salt CSPRNG, cost được benchmark; không thay bằng SHA-256 để tiết kiệm thời gian.
17. **Có recovery an toàn** cho người dùng thật và tài khoản bị khóa/disabled; anti-enumeration không được biến thành khóa tài khoản vĩnh viễn.
18. **Review quyền truy cập telemetry/audit** và retention; synthetic secret test phải xác nhận không rò dữ liệu qua pipeline.

**Ghi nhớ:** Account enumeration khai thác khác biệt giữa cách ứng dụng phản hồi với định danh có và không có tài khoản. Cần **generic response, workload tương đương ở mức hợp lý, rate limiting, xử lý email bất đồng bộ, bảo vệ MFA/recovery và telemetry riêng tư**. Dummy Argon2id verification là một lớp hữu ích nhưng không tạo constant-time tuyệt đối, đặc biệt khi còn nhiều scheme/cost legacy. Password hashing chống dò đoán ngoại tuyến; chống enumeration cần được thiết kế xuyên suốt toàn bộ luồng xác thực trực tuyến.

**Tài liệu tham khảo:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Registration and Account Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Registration_and_Account_Management_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Cần kiểm chứng API, KDF parameters và response behavior trên đúng phiên bản thư viện/hạ tầng của hệ thống.
