# Chi phí cho reset mật khẩu

**Chương:** Work factor  
**Chủ đề:** Chi phí cho reset  
**Phạm vi:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân tích **chi phí tính toán của từng bước** trong quy trình quên mật khẩu, xác thực reset token và đặt mật khẩu mới.
2. Giải thích vì sao mật khẩu mới cần password KDF với **work factor hiện hành**, trong khi token khôi phục ngẫu nhiên đủ mạnh có thể được lưu bằng digest nhanh.
3. Ước lượng tác động của Argon2id, scrypt, bcrypt và PBKDF2 lên **CPU, bộ nhớ, độ trễ, thông lượng và mức đồng thời** trong luồng reset.
4. Thiết kế giới hạn thử, điều tiết tải và cơ chế một lần sử dụng để tránh biến endpoint reset thành công cụ gây từ chối dịch vụ hoặc chiếm tài khoản.
5. Xây dựng quy trình nâng cấp password hash khi reset, ghi nhận sự kiện an toàn và kiểm thử các trường hợp tranh chấp.

## 1. “Chi phí cho reset” là chi phí nào?

**Password reset** là quá trình cấp cho chủ tài khoản một cách đặt mật khẩu mới khi họ không còn sử dụng được mật khẩu cũ, hoặc khi hệ thống yêu cầu thay đổi sau sự cố. Quy trình thường gồm hai giai đoạn riêng:

1. **Yêu cầu khôi phục:** nhận yêu cầu, xác định luồng khôi phục phù hợp, tạo token/mã xác nhận ngẫu nhiên, lưu bộ xác minh token và gửi hướng dẫn qua một kênh đã đăng ký.
2. **Hoàn tất khôi phục:** xác minh token hoặc bằng chứng khôi phục, kiểm tra trạng thái tài khoản, xử lý mật khẩu mới bằng password KDF, thay password hash cũ và thu hồi các quyền truy cập cần thiết.

Từ **chi phí** ở đây có ít nhất bốn lớp:

| Lớp chi phí | Nguồn phát sinh | Cần tối ưu cho |
| --- | --- | --- |
| **Chi phí password KDF** | Hash mật khẩu mới bằng Argon2id/scrypt/bcrypt/PBKDF2 | Tăng chi phí đoán offline nhưng giữ hiệu năng xác thực hợp lệ |
| **Chi phí kiểm tra token** | Kiểm tra token ngẫu nhiên và trạng thái hết hạn/một lần sử dụng | Xác thực đúng, nhanh, tránh tiêu hao KDF vô ích |
| **Chi phí hệ thống** | Database, Redis, hàng đợi gửi mail, KMS/secret manager, log, bộ nhớ và mạng | Tính sẵn sàng và khả năng chịu tải |
| **Chi phí bảo mật/vận hành** | Chống lạm dụng, khóa tranh chấp, hỗ trợ tài khoản, phản ứng sự cố | Không tạo đường chiếm tài khoản hoặc gây DoS |

**Nguyên tắc cốt lõi:** đặt lại mật khẩu không phải lý do để dùng hash nhanh cho mật khẩu mới, nhưng cũng **không phải** lý do để chạy Argon2id trước khi kiểm tra tính hợp lệ của một reset token. Mỗi bí mật có nguồn gốc và mô hình đe dọa riêng.

## 2. Tách mật khẩu của người dùng và reset token ngẫu nhiên

Một **mật khẩu do con người chọn** thường có entropy thấp hơn chuỗi ngẫu nhiên có cùng độ dài; đối phương có thể thử các từ, mẫu phổ biến hoặc dữ liệu rò rỉ. Khi database password hash bị lộ, kẻ tấn công có thể thử ứng viên offline. Password KDF cố ý đắt để giảm hiệu quả của việc thử hàng loạt.

Một **reset token được tạo bởi CSPRNG** có thể có entropy rất cao, ví dụ 32 byte ngẫu nhiên tương ứng **256 bit entropy** trước khi mã hóa URL-safe. Không có tập từ điển thực tế để ưu tiên như mật khẩu người dùng. Với token được tạo đúng cách, lưu `SHA-256(token)` trong database là phương án khả thi: nếu DB bị lộ, việc tìm token gốc từ digest ngẫu nhiên 256 bit vẫn bất khả thi trong điều kiện thực tế. Không cần áp dụng password KDF tốn tài nguyên chỉ để băm loại token này.

| Bí mật được xử lý | Nguồn sinh | Cách lưu/xác minh điển hình | Vì sao |
| --- | --- | --- | --- |
| Mật khẩu mới | Người dùng hoặc password manager | Argon2id có salt riêng và tham số phù hợp; hoặc KDF khác được chọn đúng | Giảm tốc độ thử đoán offline |
| Reset token dài, ngẫu nhiên | CSPRNG của backend | Chỉ lưu SHA-256 digest (hoặc cơ chế token verifier có khóa phù hợp), hết hạn ngắn, dùng một lần | Token có entropy cao; tra cứu/kiểm tra nhanh |
| Mã OTP số ngắn | Máy chủ xác thực | Bảo vệ riêng bằng giới hạn thử nghiêm ngặt, hạn ngắn và cơ chế verifier phù hợp | Không được coi mã ngắn là bí mật 256 bit; digest nhanh đơn thuần không đủ khi DB bị lộ |
| Salt của password hash | Thư viện KDF/CSPRNG | Lưu cùng hash và tham số | Salt không phải bí mật, ngăn tái sử dụng kết quả tính trước |
| Pepper (nếu có) | Bí mật hệ thống | Secret manager/KMS/HSM, ngoài database | Bổ sung ranh giới bảo vệ khi chỉ DB bị lộ |

**Lưu ý:** token dài ngẫu nhiên và mã OTP sáu chữ số là hai mô hình khác nhau. Không lấy kết luận “SHA-256 đủ cho reset token 256 bit” áp dụng một cách máy móc cho mọi mã khôi phục. Với token khôi phục, đặc biệt chú ý cách gửi, thời hạn, sử dụng một lần và giới hạn số lần thử.

## 3. Work factor áp dụng ở thời điểm nào?

Work factor là cấu hình khiến phép dẫn xuất/xác minh mật khẩu tốn một lượng công việc xác định. Nó **phải được áp dụng khi tạo hash cho mật khẩu mới**, kể cả mật khẩu xuất hiện từ luồng reset.

| Bước của reset | Có cần password KDF? | Giải thích |
| --- | --- | --- |
| Người dùng bấm “Quên mật khẩu” | **Không** | Chỉ tiếp nhận yêu cầu, giới hạn tần suất và chuẩn bị mã khôi phục |
| Tạo reset token 256 bit | **Không** | Sử dụng CSPRNG, lưu digest/token verifier phù hợp |
| Xác minh reset token | **Thông thường không** | Tra cứu digest, kiểm tra hạn, trạng thái và ràng buộc tài khoản |
| Kiểm tra chính sách mật khẩu mới | **Chưa cần** | Kiểm tra độ dài, tính hợp lệ và danh sách mật khẩu bị lộ theo quy trình |
| Tạo password hash mới | **Có** | Chạy Argon2id hoặc KDF đã chọn với salt mới, work factor hiện hành |
| Tùy chọn kiểm tra mật khẩu mới có trùng mật khẩu cũ | **Có thể** | Nếu chính sách bắt buộc so với hash cũ, mỗi lần verify thêm sẽ tiêu thụ tài nguyên |
| Ghi hash và tiêu thụ token | **Không chạy thêm KDF nếu đã tính hash** | Cần transaction/điều kiện nguyên tử để cập nhật nhất quán |
| Thu hồi phiên và refresh token cũ | **Không** | Dùng cơ chế quản lý session/token, độc lập với KDF |

Không yêu cầu người dùng nhớ **mật khẩu cũ** trong luồng quên mật khẩu đã xác thực bằng reset token đáng tin cậy; đây là điểm khác với luồng **đổi mật khẩu khi đã đăng nhập**, nơi thường cần xác minh lại mật khẩu hiện tại hoặc step-up authentication. Nếu tổ chức có chính sách xác thực bổ sung, hãy định nghĩa rõ kênh và bằng chứng được chấp nhận.

## 4. Vì sao không giảm work factor riêng cho reset?

Một lỗi thiết kế là lưu password hash mới sau reset với tham số thấp hơn tham số khi đăng ký: “Reset phải nhanh hơn vì lúc này người dùng đang chờ email”. Kết quả là một số tài khoản có password verifier dễ bị dò đoán hơn phần còn lại nếu DB bị lộ.

Ví dụ:

```text
Đăng ký thông thường:
  Argon2id(memory_cost = M, time_cost = T, parallelism = P)

Reset password (thiết kế SAI):
  Argon2id(memory_cost = M/8, time_cost = 1, parallelism = P)
  vì muốn API reset chạy nhanh
```

Nếu hash được lưu với chi phí thấp hơn, kẻ tấn công **offline** có thể nhắm đến các bản ghi đó để tiết kiệm tài nguyên. Điều này đặc biệt nguy hiểm khi luồng reset tạo một phân nhóm hash yếu mà hệ thống không theo dõi.

**Chính sách đúng:** mọi đường **tạo mật khẩu mới** dùng cùng chính sách KDF hiện hành hoặc một chính sách mạnh tương đương đã được phê duyệt. Nếu tham số được nâng cấp, reset là một cơ hội tạo hash mới với cấu hình mới, salt mới. Không cần kiểm tra mật khẩu cũ để “nâng cấp” trong trường hợp reset hợp lệ: mật khẩu mới vừa được người dùng cung cấp sẽ được hash trực tiếp.

Khi muốn giảm thời gian reset, hãy tối ưu phần không cần KDF (tra token, queue gửi thư, giới hạn tài nguyên, caching an toàn) và benchmark lại cấu hình KDF thay vì tự ý giảm độ mạnh của hash chỉ trên một endpoint.

## 5. So sánh chi phí của Argon2id, bcrypt, scrypt và PBKDF2 khi reset

| Thuật toán | Cách cấu hình work factor | Tài nguyên chính | Điều phải lưu ý trong luồng reset |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | CPU và bộ nhớ làm việc | Chọn RAM/mức đồng thời phù hợp; salt do thư viện sinh; lưu tham số trong hash |
| **scrypt** | `N`/`n`, `r`, `p` | CPU, bộ nhớ và băng thông bộ nhớ | Đo tải theo tham số và thư viện; giới hạn số hash đồng thời |
| **bcrypt** | `cost` (thang logarit) | CPU, bộ nhớ tương đối ít hơn KDF memory-hard | Nhiều triển khai có giới hạn **72 byte** đầu vào; không cắt mật khẩu âm thầm |
| **PBKDF2-HMAC** | Số vòng `iterations`, hàm HMAC | Chủ yếu CPU | Cần điều chỉnh số vòng theo hướng dẫn hiện hành; không memory-hard như Argon2id/scrypt |
| **SHA-256 trực tiếp** | Không có work factor dùng cho mật khẩu | Rất nhanh | **Không dùng để lưu mật khẩu**, dù có salt; có thể dùng cho token đủ ngẫu nhiên |

Những giá trị như `cost=12` của bcrypt, `time_cost=3` của Argon2id và `iterations=600000` của PBKDF2 **không thể so sánh bằng con số**. Chúng là tham số cho các thuật toán khác nhau, với đặc tính CPU/bộ nhớ khác nhau.

Một cấu hình minh họa Argon2id là `m=65536 KiB` (64 MiB), `t=3`, `p=1`. Giá trị này được đưa vào bài để minh họa phép tính tài nguyên, **không phải khuyến nghị cứng**. Cần đối chiếu hướng dẫn hiện hành và benchmark trên phần cứng triển khai trước khi áp dụng.

## 6. Tính chi phí tài nguyên và sức chứa cho reset

Giả sử máy chủ sử dụng Argon2id với bộ nhớ làm việc xấp xỉ **64 MiB cho một phép hash** và đồng thời cho phép 30 lần hoàn tất reset:

```text
RAM KDF xấp xỉ = concurrency × memory_cost
                = 30 × 64 MiB
                = 1.920 MiB ≈ 1,875 GiB

RAM thực tế cần thêm:
  - tiến trình ứng dụng và runtime
  - HTTP request body/serialization
  - kết nối database, hàng đợi, cache và hệ điều hành
  - overhead của thư viện KDF và biên an toàn
```

Con số trên **không phải kết quả benchmark** và cũng không đảm bảo 30 phép hash luôn chạy trơn tru. CPU, băng thông bộ nhớ, giới hạn container và số phiên đăng nhập khác cũng tiêu thụ tài nguyên.

Một phép ước lượng thông lượng đơn giản có thể dựa trên định luật Little:

```text
Số phép hash đang chạy trung bình ≈
    tốc độ hash được chấp nhận (phép/giây) ×
    thời gian một phép hash (giây)
```

Ví dụ nếu máy chủ chấp nhận trung bình 8 phép hash/giây, mỗi phép mất 0,25 giây trong điều kiện đo, thì trung bình có khoảng 2 phép cùng chạy. Tuy nhiên, **đỉnh tải có thể cao hơn nhiều mức trung bình**; khi có đợt gửi request tự động, cần hàng đợi/giới hạn đồng thời và cơ chế giảm tải chủ động.

Chọn `max_concurrent_kdf` theo ngân sách của **cả dịch vụ**, vì đăng nhập, đăng ký, đổi mật khẩu và reset đều có thể chạy cùng một thư viện trên cùng máy. Nếu mỗi endpoint tự cho phép 30 phép, tổng số thực thi có thể vượt 30 đáng kể.

### Những chỉ số cần đo

- p50/p95/p99 của **thời gian hash mật khẩu mới**, tách khỏi gửi email và transaction DB.
- CPU, peak RSS/bộ nhớ, thời gian chờ bộ nhớ/GC, số phép KDF đang chạy và đang chờ.
- Số yêu cầu reset nhận vào, tỷ lệ token hợp lệ, số lần bị rate limit.
- Độ trễ toàn luồng từ yêu cầu đến hoàn tất reset, tách latency do gửi mail.
- Số lỗi timeout, OOM, token hết hạn và sự kiện concurrent reset.

Không suy diễn “kẻ tấn công chậm gấp 10 lần” từ việc nâng độ trễ máy chủ lên 10 lần: hạ tầng GPU/ASIC, băng thông bộ nhớ và tối ưu song song của đối phương có thể khác. Benchmark giúp **chọn chi phí phù hợp cho máy chủ**; mô hình đe dọa giúp đánh giá khả năng chống dò đoán offline.

## 7. Thiết kế luồng reset để chỉ chạy KDF khi cần

```mermaid
flowchart TD
    A["Người dùng yêu cầu reset"] --> B["Rate limit; phản hồi chung"]
    B --> C["Sinh token ngẫu nhiên và lưu digest + TTL"]
    C --> D["Gửi hướng dẫn qua kênh được xác minh"]
    D --> E["Người dùng gửi token và mật khẩu mới"]
    E --> F["Giới hạn kích thước, kiểm tra token, hạn và trạng thái"]
    F --> G{"Token hợp lệ và chưa dùng?"}
    G -->|Không| H["Từ chối chung; không chạy password KDF"]
    G -->|Có| I["Điều tiết tải; claim token để tránh xử lý đồng thời"]
    I --> J["Kiểm tra chính sách mật khẩu mới"]
    J --> K["Hash mật khẩu mới với KDF hiện hành + salt mới"]
    K --> L["Transaction: kiểm tra claim; lưu hash; tiêu thụ token; thu hồi quyền cũ"]
    L --> M["Thông báo đổi mật khẩu; giám sát sự kiện"]
```

### Giai đoạn A — Nhận yêu cầu

Endpoint `POST /forgot-password` cần phản hồi nhất quán để không giúp kẻ tấn công nhận biết một địa chỉ có tài khoản hay không. Giới hạn tốc độ theo nhiều chiều như tài khoản, IP/nguồn, thiết bị và dấu hiệu bất thường; không cho phép gửi email khôi phục hàng loạt vô hạn.

Tạo token bằng CSPRNG, có entropy cao và hạn dùng ngắn. Lưu **digest**, tài khoản, thời điểm hết hạn và trạng thái một lần sử dụng ở kho dữ liệu thích hợp. Token gửi cho người dùng qua kênh đã xác minh; không ghi token nguyên văn vào log, analytics, crash report hoặc đường truy vết.

### Giai đoạn B — Nhận token và mật khẩu mới

Trước khi tính password KDF:

1. Giới hạn HTTP body, độ dài và định dạng input để ngăn cấp phát dữ liệu khổng lồ.
2. Tính digest token và tìm bản ghi; kiểm tra mục đích sử dụng, chủ tài khoản, hạn, trạng thái đã dùng, quyền và trạng thái tài khoản.
3. Áp dụng rate limit cho cả thử token sai và số lần submit cùng một token.
4. Nếu có nhiều request hợp lệ với **cùng token**, dùng trạng thái claim/reservation hoặc khóa thích hợp để một token không kích hoạt vô số phép KDF cùng lúc.
5. Kiểm tra mật khẩu mới theo chính sách (độ dài, danh sách mật khẩu bị lộ, không cắt chuỗi âm thầm), rồi mới bắt đầu hash.

Một kẻ tấn công chỉ có token sai ngẫu nhiên **không nên** được phép dùng endpoint reset như một dịch vụ miễn phí chạy hàng nghìn phép Argon2id.

### Giai đoạn C — Commit thay đổi

Hash mới phải có **salt riêng** và tham số work factor hiện hành. Việc lưu password hash, đánh dấu token đã dùng, tăng phiên bản xác thực và ghi sự kiện thu hồi phiên nên được phối hợp bằng transaction và cơ chế đồng bộ phù hợp.

Không giữ database transaction/row lock kéo dài trong lúc chạy Argon2id nếu có thể thiết kế an toàn hơn; điều này làm tăng lock contention và giảm thông lượng. Một quy trình có thể **claim token ngắn hạn**, tính hash bên ngoài transaction rồi commit sau khi kiểm tra lại claim và trạng thái tài khoản.

Nếu KDF thất bại hoặc tiến trình chết, claim cần hết hạn hoặc được thu hồi an toàn để người dùng có thể thử lại. Nếu commit thành công, token phải trở nên **không thể dùng lần hai**, kể cả có request race.

## 8. Token reset không phải mật khẩu: ví dụ Python

Ví dụ sau minh họa các thao tác mật mã. Nó **không** thay cho controller, transaction, giới hạn request, hệ thống gửi thư hoặc chính sách kiểm tra danh tính trong ứng dụng thật.

```python
import hashlib
import hmac
import secrets
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

# Giá trị minh họa: benchmark trên phần cứng triển khai trước khi chốt.
password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def issue_reset_token() -> tuple[str, bytes]:
    # token_urlsafe(32) lấy 32 byte ngẫu nhiên trước mã hóa.
    token = secrets.token_urlsafe(32)
    # Chỉ digest được lưu trong DB; plaintext gửi tới chủ tài khoản.
    digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, digest

def matches_token(candidate: str, stored_digest: bytes) -> bool:
    # Đây chỉ là phép so digest; hệ thống còn phải kiểm tra hạn,
    # trạng thái, mục đích và quyền của token.
    try:
        digest = hashlib.sha256(candidate.encode("ascii")).digest()
    except (UnicodeEncodeError, AttributeError):
        return False
    return hmac.compare_digest(digest, stored_digest)

def hash_new_password(new_password: str) -> str:
    # Đầu vào phải qua kiểm tra chính sách độ dài, Unicode và
    # mật khẩu bị lộ ở tầng ứng dụng trước hàm này.
    # Thư viện sinh salt ngẫu nhiên cho lần tạo hash mới.
    return password_hasher.hash(new_password)

def verify_account_password(candidate: str, encoded_hash: str) -> bool:
    try:
        return password_hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False
```

Kết quả từ `issue_reset_token()` cần được xử lý tách biệt: **chỉ lưu digest**, còn token gốc gửi qua kênh khôi phục. Nếu token được đặt trong URL, cần tránh đưa query chứa token vào access log, analytics, bên thứ ba hoặc `Referer`; dùng chính sách referrer phù hợp, trang reset hạn chế tài nguyên bên ngoài, và xử lý token cẩn thận trong client.

Nếu hệ thống dùng **mã OTP ngắn**, cần cơ chế verifier và giới hạn thử thích hợp cho không gian mã nhỏ; không dùng mẫu lưu digest này rồi coi như bảo vệ tương đương token 256 bit.

### Pseudocode hoàn tất reset có kiểm soát

```text
finish_reset(token, proposed_password):
    reject_if_body_too_large()
    apply_rate_limit_and_abuse_controls()

    record = find_reset_record_by_digest(SHA256(token))
    require(record exists, not expired, not consumed, correct purpose)
    require(account active and eligible for password reset)
    check_password_policy(proposed_password)

    claim = atomically_claim_token(record, lease_ttl)
    require(claim succeeded)

    try:
        acquire_bounded_kdf_capacity()
        new_hash = password_kdf.hash(proposed_password)
        release_kdf_capacity()

        transaction:
            require(claim is still valid and account eligible)
            update_password_hash_with_new_salt_and_policy(account, new_hash)
            consume_token_atomically(record, claim)
            revoke_sessions_and_refresh_tokens_or_record_outbox(account)
            increment_auth_version(account)
            commit
    finally:
        release_kdf_capacity_if_held()
        release_or_expire_unused_claim_safely()

    enqueue_security_notification_without_secrets()
```

Đây là mô hình kiến trúc, **không phải mã có thể chạy trực tiếp**. Cần xác định rõ thứ tự và tính nguyên tử của các bước đối với hệ quản trị dữ liệu thực tế. Đặc biệt, nếu phiên/token được giữ ở kho khác DB, dùng outbox hoặc cơ chế thu hồi có xác nhận; tránh tuyên bố đã thu hồi mọi phiên trong khi worker ở dịch vụ khác chưa xử lý.

## 9. Các tình huống tranh chấp và tái sử dụng token

### Hai tab cùng gửi một token

Người dùng có thể bấm xác nhận ở hai tab; kẻ tấn công cũng có thể phát lại một token đã nhìn thấy. Nếu cả hai request cùng qua kiểm tra ban đầu và đều chạy KDF, hệ thống vừa tốn tài nguyên vừa có nguy cơ ghi đè hash theo thứ tự khó đoán.

**Yêu cầu thiết kế:** token chỉ được claim/tiêu thụ một lần theo thao tác nguyên tử. Request thua cuộc phải dừng **trước KDF nếu có thể**. Commit cuối cần kiểm tra lại claim hợp lệ, trạng thái token và tài khoản.

### KDF hoàn thành nhưng transaction commit thất bại

Mật khẩu mới đã được tính hash nhưng DB chưa được cập nhật. Không được thông báo thành công. Giải phóng tài nguyên, ghi lỗi không chứa bí mật và cho phép thử lại theo cơ chế claim/TTL. Không lưu hash tạm ở log hoặc queue để “dùng lại cho nhanh”.

### Token hết hạn khi KDF đang chạy

Nếu chính sách quy định token phải còn hiệu lực tại thời điểm commit, giao dịch cuối phải kiểm tra hạn lại. Cần ghi rõ semantics này vì token có thể gần hết hạn khi người dùng nhấn nút. Thời hạn đủ rộng và độ trễ hợp lý giảm lỗi gây khó chịu mà vẫn bảo vệ an toàn.

### Reset thành công trong lúc đang có phiên đăng nhập cũ

Phải định nghĩa liệu reset có thu hồi **toàn bộ phiên và refresh token** hay không. Với tình huống quên mật khẩu hoặc nghi ngờ lộ credential, thu hồi phiên cũ thường là lựa chọn an toàn. Với access JWT tự chứa, chỉ xóa refresh token **không** ngay lập tức thu hồi access token đã phát hành; cân nhắc `auth_version`/revocation list hoặc access token ngắn hạn.

## 10. Chi phí reset và nguy cơ từ chối dịch vụ

Không phải mọi request hợp lệ về mặt cú pháp đều đáng được chạy KDF đắt. Một endpoint reset chịu hai dạng lạm dụng chính:

**Lạm dụng yêu cầu reset:** gửi hàng loạt yêu cầu tới nhiều tài khoản để gây spam thư, tăng chi phí email, lộ trạng thái tài khoản hoặc gây quá tải lưu trữ token. Đây là tải ở **giai đoạn tạo token**, không phải giai đoạn hash mật khẩu mới.

**Lạm dụng hoàn tất reset:** thử token sai liên tục, hoặc gửi rất nhiều request sau khi có một token hợp lệ, để gây tải cho các bước xác minh và password KDF. Đây là nơi phải kiểm tra token nhanh trước, điều tiết KDF và bảo đảm một lần dùng.

Các biện pháp nên phối hợp:

- Rate limit theo tài khoản, nguồn, phiên và mức rủi ro; tránh cơ chế khóa vĩnh viễn gây DoS cho nạn nhân.
- Giới hạn kích thước token, mật khẩu mới và HTTP body trước khi cấp phát lớn.
- Hạn chế số reset token còn hiệu lực và có quy tắc vô hiệu hóa token cũ phù hợp khi phát hành token mới.
- Kiểm tra token/claim trước khi đưa tác vụ vào pool KDF.
- Giới hạn **tổng số** hash/verify KDF chạy đồng thời trên cùng tài nguyên, gồm login, đăng ký và reset.
- Hàng đợi hữu hạn, timeout hợp lý, xử lý backpressure; không để retry vô hạn khi DB/KMS lỗi.
- Phản hồi không tiết lộ tài khoản tồn tại hay không; giám sát độ lệch thời gian và tải nhưng không hi sinh an toàn vận hành vì cố làm mọi nhánh xử lý tốn tài nguyên như nhau.
- MFA/passkey hoặc bước xác minh bổ sung theo chính sách khi có tín hiệu rủi ro cao.

Không dùng **cố ý tăng work factor lên cực lớn** như cơ chế rate limit cho reset. Tấn công gây cạn tài nguyên có thể thành công nhanh hơn chính việc đoán mật khẩu.

## 11. Reset là cơ hội nâng cấp hash cũ

Đối với tài khoản đang lưu bcrypt, scrypt hoặc PBKDF2 với tham số cũ, reset mật khẩu hợp lệ là một cơ hội áp dụng chính sách hash mới.

Giả sử DB có bản ghi:

```text
old_verifier: bcrypt(cost = legacy_setting, salt = old_salt)
new_policy:  Argon2id(m, t, p theo benchmark hiện hành)
```

Sau khi người dùng chứng minh quyền reset bằng token hoặc cơ chế khôi phục được hệ thống chấp nhận:

1. Nhận **mật khẩu mới** và kiểm tra chính sách đầu vào.
2. Tạo **Argon2id hash từ mật khẩu mới** với salt mới và tham số hiện hành.
3. Thay bộ xác minh cũ bằng bộ xác minh mới trong thao tác nhất quán.
4. Tiêu thụ token, xử lý lịch sử hash và thu hồi quyền truy cập phù hợp.
5. Ghi nhận loại/hash policy mới để theo dõi tỷ lệ migration.

**Không cần và không thể giải mã hash cũ** để thực hiện reset. Password hashing khác mã hóa hai chiều; mật khẩu gốc không được lưu hoặc khôi phục từ hash. Cũng không nên “bọc thêm Argon2id ngoài chuỗi bcrypt hash cũ” như thể đó là quá trình chuyển đổi tương đương.

Nếu luồng **đổi mật khẩu khi đang đăng nhập** yêu cầu kiểm tra mật khẩu hiện tại, có thể có thêm chi phí verify hash cũ trước khi tạo hash mới. Nếu luồng **quên mật khẩu** đã chứng minh quyền bằng token đủ mạnh và hợp lệ, không cần xác minh mật khẩu cũ. Hai luồng có budget KDF khác nhau; tài liệu vận hành nên phân biệt.

## 12. Work factor, pepper và ranh giới bí mật trong reset

Nếu hệ thống dùng **pepper** bên ngoài database, reset phải dùng đúng quy tắc tiền/hậu xử lý và khóa hiện hành khi tạo verifier mới. Pepper có thể nằm trong secret manager, KMS/HSM; nếu không truy cập được, việc tạo password verifier cần **thất bại an toàn**, không âm thầm chuyển sang một scheme không có pepper.

Ngoài CPU/RAM của KDF, phải tính:

- Độ trễ và quota gọi secret manager/KMS/HSM.
- Cơ chế cache bí mật trong bộ nhớ nếu có, cùng rủi ro rò rỉ và chính sách thu hồi.
- Cách gắn `pepper_id`/scheme version với hash mới.
- Điều kiện chuyển đổi sang pepper mới khi reset; không giả định chỉ sửa key ID là đủ.
- Quy trình khôi phục khi kho bí mật lỗi để tránh khóa người dùng hoặc bỏ qua bảo vệ.

**Salt và pepper khác nhau:** salt được sinh riêng cho từng lần hash, lưu cùng verifier; pepper là bí mật hệ thống tách khỏi DB, thường dùng chung cho nhóm tài khoản và cần vòng đời quản lý khóa riêng. Work factor vẫn cần mạnh ngay cả khi có pepper, vì pepper có thể bị lộ trong một sự cố khác.

## 13. Tính nhất quán của chính sách mật khẩu mới

Chi phí tính toán chỉ có ý nghĩa nếu hash thực sự bao phủ **toàn bộ mật khẩu mới**. Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte** đầu vào; một số thư viện từ chối đầu vào quá dài, một số triển khai cũ có thể cắt âm thầm.

Do đó, cả form reset, API đăng ký, đổi mật khẩu và đăng nhập phải thống nhất:

- Đơn vị giới hạn độ dài: Unicode code point, UTF-8 byte hay đơn vị khác.
- Có hoặc không chuẩn hóa Unicode; nếu có, dùng cùng phiên bản và thuật toán ở mọi đường xác thực.
- Không `trim`, đổi hoa/thường hoặc cắt chuỗi âm thầm.
- Kiểm tra giới hạn của KDF và hash format; ưu tiên thuật toán hỗ trợ passphrase dài như Argon2id cho hệ thống mới khi phù hợp.
- Không ghi mật khẩu mới, mật khẩu xác nhận hoặc bản đầu vào đã tiền xử lý vào log và event.

Nếu migration sang thuật toán mới được thực hiện trong reset, phải chấp nhận và xác minh mật khẩu mới theo chính sách mới, không giữ lại giới hạn đầu vào cũ một cách không cần thiết.

## 14. Kiểm thử chi phí và bảo mật của reset

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Yêu cầu quên mật khẩu cho tài khoản có/không tồn tại | Phản hồi không tiết lộ tình trạng tài khoản, rate limit và lưu lượng email được kiểm soát |
| Token ngẫu nhiên hợp lệ | Có digest lưu, TTL và trạng thái một lần dùng |
| Token giả, hết hạn hoặc đã dùng | Thất bại **trước** khi chạy password KDF đắt |
| Hai request hoàn tất cùng token gửi đồng thời | Tối đa một lần commit thành công; việc claim tránh tính KDF lặp không cần thiết |
| Token hợp lệ nhưng mật khẩu mới quá dài | Từ chối theo chính sách trước KDF; không cắt chuỗi |
| Reset thành công | Hash mới với salt mới, KDF/work factor hiện hành, token bị tiêu thụ |
| Hash cũ bcrypt/PBKDF2, chính sách mới Argon2id | Sau reset, bộ xác minh chuyển sang Argon2id đúng định dạng |
| KDF lỗi hoặc worker bị hủy giữa chừng | Không thông báo thành công; claim có thể được giải phóng/hết hạn an toàn |
| DB commit thất bại | Mật khẩu cũ không bị thay đổi nửa chừng; token và trạng thái nhất quán |
| Session/refresh token tồn tại trước reset | Thu hồi phù hợp; access token tự chứa được xử lý theo chính sách |
| Reset với pepper khi KMS lỗi | Fail closed và có cơ chế khôi phục, không lưu hash theo scheme yếu |
| 30 phép Argon2id cùng chạy, m=64 MiB | Giám sát RAM, CPU, hàng đợi và giới hạn đồng thời; không OOM |
| Reset request tăng đột biến | Hạn mức, backpressure và cảnh báo có tác dụng |
| Kiểm tra log, trace và email | Không ghi mật khẩu mới, token gốc, pepper, raw hash vào nơi không được phép |
| Khôi phục từ backup cũ | Reset sau thời điểm backup không bị “đảo ngược” mà thiếu đối soát, phiên/token cũ không tái hoạt động |

Ngoài kiểm thử chức năng, cần **benchmark** để có số liệu riêng cho cấu hình sản xuất: độ trễ hash p50/p95/p99, memory peak khi đồng thời, hiệu năng ở mức tải bình thường và trong một đợt reset lớn có kiểm soát. Không điền các số đo dựa trên phỏng đoán.

## 15. Bài tập tình huống

Một ứng dụng có 100.000 tài khoản. Bộ phận kỹ thuật chuyển từ bcrypt sang Argon2id. Hệ thống dự kiến giữ ngân sách **64 MiB cho một lần hash**, tối đa 20 phép KDF đồng thời trên một instance. Trong một sự cố, bộ phận hỗ trợ yêu cầu hàng nghìn người dùng đổi mật khẩu.

**Câu hỏi 1.** Nếu 20 phép hash cùng chạy, chỉ riêng vùng nhớ KDF cần khoảng bao nhiêu?

**Gợi ý trả lời:** `20 × 64 MiB = 1.280 MiB ≈ 1,25 GiB`, chưa tính bộ nhớ ứng dụng, DB, hàng đợi và overhead. Cần kiểm tra giới hạn RAM của instance.

**Câu hỏi 2.** Có nên giảm Argon2id xuống một cấu hình rẻ hơn chỉ cho những người reset trong sự cố không?

**Gợi ý trả lời:** Không nên tự ý tạo phân nhóm password hash yếu. Thiết kế đúng là duy trì chính sách KDF hiện hành, kiểm soát tốc độ xử lý, hàng đợi và khả năng mở rộng tài nguyên.

**Câu hỏi 3.** Endpoint `/forgot-password` có cần chạy Argon2id mỗi khi gửi email reset không?

**Gợi ý trả lời:** Không. Giai đoạn phát hành token ngẫu nhiên đủ entropy không cần hash mật khẩu. Argon2id dành cho mật khẩu mới khi token đã được xác minh.

**Câu hỏi 4.** Nếu reset token là 32 byte ngẫu nhiên, tại sao SHA-256 digest có thể phù hợp để lưu trong DB?

**Gợi ý trả lời:** Token có 256 bit entropy do CSPRNG tạo ra, không chịu cấu trúc từ điển mật khẩu con người. Digest nhanh vẫn khó bị đảo để tìm token; nhưng phải có hết hạn, một lần dùng và kiểm soát truy cập. Điều này **không** áp dụng trực tiếp cho OTP ngắn.

**Câu hỏi 5.** Nếu một người gửi cùng token ở hai tab, làm sao tránh chạy hai KDF và commit hai hash khác nhau?

**Gợi ý trả lời:** Dùng claim hoặc trạng thái in-progress nguyên tử với TTL, rồi xác minh lại claim khi commit. Một token chỉ có một lần hoàn tất; các request trùng phải bị dừng sớm.

**Câu hỏi 6.** Password reset có thể tự động nâng cấp bcrypt hash cũ sang Argon2id mà không biết mật khẩu cũ không?

**Gợi ý trả lời:** Có thể tạo **hash Argon2id của mật khẩu mới** vì người dùng đã chứng minh quyền reset. Không thể “chuyển đổi” hash bcrypt cũ thành hash của mật khẩu gốc nếu không biết mật khẩu gốc.

## 16. Câu hỏi tự kiểm tra

**1. Tăng work factor giúp phòng kiểu tấn công nào quan trọng nhất?**  
Tăng chi phí mỗi phép thử đoán, đặc biệt khi kẻ tấn công có bản sao password hash và salt để thử **offline**. Nó không thay thế rate limit/MFA trên đường xác thực trực tuyến.

**2. Token reset và mật khẩu mới có cần cùng thuật toán hash không?**  
Không. Token reset được sinh ngẫu nhiên đủ entropy có thể lưu digest SHA-256 và xác minh nhanh; mật khẩu do người dùng chọn cần password KDF chuyên dụng với salt và work factor.

**3. Khi nào nên bắt đầu hash mật khẩu mới bằng Argon2id trong luồng reset?**  
Chỉ sau khi token/quyền reset đã được kiểm tra hợp lệ, yêu cầu qua giới hạn lạm dụng, input được xác minh theo chính sách và hệ thống đã điều tiết số phép KDF đồng thời.

**4. Vì sao không đo một lần hash ở laptop rồi chọn tham số production?**  
Vì độ trễ và sức chứa thay đổi theo phần cứng, mức đồng thời, container limits, băng thông bộ nhớ và lưu lượng các endpoint khác. Cần benchmark ở tải đại diện.

**5. Nếu hash cũ được tạo với work factor thấp, việc sửa cấu hình mặc định có nâng cấp hash đó không?**  
Không. Phải tạo verifier mới từ mật khẩu đúng khi có thể: trong reset hợp lệ là **mật khẩu mới**, còn trong đăng nhập hợp lệ là mật khẩu vừa verify thành công.

**6. Reset thành công nhưng refresh token cũ chưa thu hồi có thể gây vấn đề gì?**  
Một thiết bị hoặc tác nhân giữ token cũ có thể tiếp tục cấp phiên mới. Cần chính sách thu hồi phiên và kiểm soát access token đã phát hành.

**7. HMAC với pepper ngoài database có thay thế công việc của Argon2id không?**  
Không. Pepper là bí mật bổ sung để giảm rủi ro khi chỉ DB bị lộ; password KDF vẫn cần đủ chi phí trong kịch bản pepper cũng bị lộ.

## Ghi nhớ cốt lõi

**Chi phí cho reset cần đặt đúng nơi.** Đừng chạy password KDF tốn tài nguyên để xử lý những reset token dài, ngẫu nhiên và chưa được xác minh. Khi người dùng đã chứng minh quyền đặt lại mật khẩu, hãy tạo password hash mới với **salt riêng và work factor hiện hành**, không giảm tham số vì muốn endpoint chạy nhanh. Đo CPU/RAM, hạn chế số phép KDF đồng thời, xử lý token một lần dùng bằng thao tác nguyên tử, thu hồi phiên phù hợp và tận dụng reset để nâng cấp hash cũ. Sự an toàn nằm ở sự kết hợp giữa password hashing, quản lý token, kiểm soát tài nguyên và bảo vệ toàn bộ luồng đăng nhập.

## Tài liệu tham khảo

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — bảo vệ yêu cầu reset, token, hạn dùng, thông báo và xử lý tài khoản.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limit, MFA, phòng brute force và thiết kế endpoint xác thực.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — quản lý password verifier và các yếu tố xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — tham số CPU/bộ nhớ và đặc tính Argon2id.
