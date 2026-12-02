# Rehash sau xác minh: nâng cấp tham số password hashing mà không làm mất mật khẩu

## 1. Bài toán: mật khẩu đúng, nhưng hash đã dùng cấu hình cũ

Một nền tảng học tập lưu mật khẩu an toàn theo chính sách tại thời điểm người dùng đăng ký. Tài khoản được tạo năm trước có thể mang hash Argon2id với memory cost thấp hơn cấu hình hiện tại, bcrypt với cost cũ hoặc PBKDF2 với ít iterations hơn. Khi phần cứng phát triển và hệ thống nâng chuẩn bảo mật, những verifier đó cần được chuyển sang cấu hình mới.

Có một ràng buộc quan trọng: **database chỉ chứa password hash, salt và metadata; không chứa mật khẩu gốc**. Hệ thống không thể lấy `Argon2id(password_mới)` từ một verifier bcrypt/PBKDF2 cũ chỉ bằng cách sửa trường `algorithm` hay `cost`.

**Rehash sau xác minh** (*rehash after successful verification*) giải quyết bài toán này: khi người dùng nhập mật khẩu và hệ thống đã **verify thành công bằng thuật toán, salt, work factor và quy tắc input của bản ghi cũ**, ứng dụng có thể dùng **chính mật khẩu ứng viên đã được kiểm tra** để tạo verifier mới bằng cấu hình mạnh hơn, salt ngẫu nhiên mới, rồi cập nhật an toàn vào database.

Bài **“Rehash sau xác minh”** thuộc chương **Parameter upgrade** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Toàn mô-đun tập trung vào lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh cost, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài, bạn sẽ có thể:

1. Phân biệt **verify, rehash, đổi mật khẩu, reset mật khẩu và thay thuật toán**.
2. Nêu rõ vì sao chỉ rehash được khi có **password ứng viên đã verify**, không thể rehash từ một hash cũ.
3. Quyết định **khi nào thật sự cần nâng profile**, tránh vô tình hạ work factor khi thư viện đổi default.
4. Thiết kế luồng verify-then-rehash với **input policy lịch sử, MFA, rate limiting và giới hạn CPU/RAM**.
5. Dùng **conditional update/compare-and-swap** để tránh việc rehash ghi đè mật khẩu vừa đổi hoặc reset.
6. Triển khai theo giai đoạn, đo tác động, bảo đảm rollback và kiểm thử các phiên bản hash cũ.

**Điểm cốt lõi:** xác minh mật khẩu bằng **quy tắc cũ**, tạo hash mới bằng **policy đích đã được phê duyệt**, cập nhật **có điều kiện**, không đánh đồng rehash với hành động người dùng đổi bí mật.

## 2. Phân biệt những hành động thường bị gọi chung là “đổi hash”

| Hành động | Password input từ đâu? | Có thay bí mật người dùng nhớ? | Metadata/vòng đời |
| --- | --- | --- | --- |
| **Verify password** | Mật khẩu ứng viên từ request | Không | Dùng salt/cost/encoding lịch sử, không sinh salt mới |
| **Rehash cùng mật khẩu** | Mật khẩu ứng viên **vừa verify đúng** | **Không** | Tạo verifier mới, salt/cost mới; giữ `password_changed_at` |
| **Tăng cost trong metadata** mà không rehash | Không có password | Không tạo verifier hợp lệ | **Sai**: không được tự sửa iterations/`m,t,p` trong hash |
| **Đổi mật khẩu** | Mật khẩu mới sau khi người dùng được xác thực đủ | **Có** | Hash mới, salt mới, cập nhật `password_changed_at` và phiên bản credential |
| **Reset mật khẩu** | Mật khẩu mới sau quy trình recovery đã xác minh | **Có** | Token recovery đúng mục đích, hạn ngắn, một lần; xử lý session/MFA |
| **Chuyển thuật toán** | Thường là password đã verify hoặc password mới qua reset | Có thể không thay bí mật | Chuyển bcrypt/PBKDF2/scrypt sang Argon2id theo chiến lược migration |
| **Pepper rotation** | Phụ thuộc công thức/khả năng verify và quản lý khóa | Thường không | Cần quản lý version khóa, KMS/HSM, không chỉ sửa database |

Một hash mới có thể được tạo hôm nay trong khi **mật khẩu vẫn là passphrase người dùng đã chọn từ hai năm trước**. Vì thế `hash_updated_at` và `password_changed_at` có ý nghĩa khác nhau.

### 2.1. Mật khẩu không “giải mã” được từ hash

Sai:

```text
stored_hash = bcrypt(password)
password = decrypt(stored_hash)          # Không tồn tại.
new_hash = Argon2id(password)
```

Sai theo một cách khác:

```text
new_hash = Argon2id(stored_bcrypt_hash)
```

Trường hợp thứ hai chỉ băm **một chuỗi đại diện cho hash cũ**, không băm mật khẩu gốc. Nếu bản sao verifier cũ bị lộ, nó có thể trở thành password-equivalent secret hoặc làm hệ thống không còn tương thích với mật khẩu người dùng nhập. Đừng coi “hash của hash” là migration thông thường.

Đúng:

```text
1. Nhận password ứng viên qua kênh an toàn.
2. Verify bằng stored_hash + đúng thuật toán/salt/cost/input policy lịch sử.
3. Nếu khớp và chính sách cho phép nâng cấp:
      new_hash = Argon2id.hash(password_đã_verify, salt_mới, cost_mới)
4. UPDATE có điều kiện, không ghi đè thay đổi mới hơn.
```

## 3. Tại sao phải dùng salt và tham số lịch sử ở bước verify?

Một verifier mật khẩu là **kết quả gắn với thuật toán và tham số đã dùng khi tạo**. Với Argon2id, định dạng PHC thường chứa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Chuỗi trên là **mẫu format**, không phải một verifier thật. Nó mô tả variant, version, memory cost, time cost, parallelism, salt và kết quả. Hash bcrypt thường chứa prefix phiên bản và cost; PBKDF2/scrypt tùy thư viện có thể lưu metadata trong chuỗi định dạng riêng hoặc trong các cột riêng.

Một phép verify đúng có dạng:

```text
stored = (algorithm_old, salt_old, cost_old, digest_old, input_policy_old)
candidate = password người dùng vừa nhập

prepared = transform(candidate, input_policy_old)
matched = verify_with_legacy_algorithm(stored, prepared)
```

Không được:

- Sinh salt ngẫu nhiên rồi hash lại ứng viên, đem **so toàn chuỗi hash** với bản ghi cũ.
- Dùng profile cost hiện hành để **diễn giải** một verifier cũ có cost khác.
- Bỏ qua metadata `input_policy` của hash legacy rồi tự `trim()`, `casefold()` hoặc NFC/NFKC.
- Cho client gửi `algorithm=sha256` hay `iterations=1` để chọn verifier.
- Khi verifier cũ gặp lỗi, thử mọi thuật toán hoặc mọi cách chuẩn hóa có thể nghĩ đến.

**Parser và registry của server** phải chọn đúng verifier lịch sử thuộc allowlist, với giới hạn chi phí trước khi gọi KDF. Hash không rõ định dạng hoặc bị hỏng cần xử lý lỗi an toàn và đường recovery phù hợp, không có bypass.

## 4. Tham số nào được nâng cấp ở các KDF phổ biến?

| Thuật toán | Tham số quan trọng | Điểm mạnh và giới hạn cần xem |
| --- | --- | --- |
| **Argon2id** | `memory_cost (m)`, `time_cost (t)`, `parallelism (p)`, salt, output length | Memory-hard; mỗi phép verify/rehash có thể tiêu RAM đáng kể |
| **scrypt** | `N`, `r`, `p`, salt, derived-key length | Memory-hard; memory cap và concurrency phải được đánh giá |
| **bcrypt** | `cost` (logarithmic), salt, prefix/variant | Cost làm tăng chi phí; nhiều thư viện có vấn đề giới hạn 72 byte |
| **PBKDF2-HMAC-SHA256** | `iterations`, PRF, salt, output length | Được dùng khi phù hợp chính sách/provider; thường cần nhiều vòng HMAC |

**Salt phải khác nhau cho các hash mới** và được sinh bằng CSPRNG, kể cả khi password không đổi. Salt không cần giấu, có thể lưu trong chuỗi verifier hoặc metadata. **Work factor** cần được chọn dựa trên chính sách, thực nghiệm thời gian và năng lực CPU/RAM của hệ thống, không phải cứ lấy số lớn nhất có thể.

### 4.1. Không có thước đo chi phí chung tuyệt đối

Không thể so `bcrypt cost=12` với `PBKDF2 iterations=600000` bằng cách so hai con số; mô hình tính toán khác nhau. Ngay trong Argon2id, `m,t,p` tạo nhiều đánh đổi, không tồn tại phép so sánh “số nào lớn hơn” đơn giản cho mọi cấu hình.

Vì thế việc nâng tham số nên được biểu diễn bằng **profile có phiên bản do ứng dụng phê duyệt**, ví dụ:

```text
legacy_argon2id_2023:   m/t/p theo profile từng phát hành
legacy_bcrypt_2b:       cost theo bản ghi lịch sử
current_argon2id_v3:    m/t/p theo benchmark và chính sách hiện tại
```

Đây là **tên minh họa**, không phải bảng tham số mặc định áp dụng cho mọi dịch vụ. Registry xác định profile nào được phép verify, profile nào được phép **tạo mới**, và đường chuyển đổi nào hợp lệ.

### 4.2. Thư viện mới không đồng nghĩa profile mạnh hơn

Khi nâng `argon2-cffi` hoặc runtime, default của thư viện có thể đổi. Một API như `check_needs_rehash` có thể báo “khác cấu hình hiện hành”, nhưng **khác không có nghĩa tốt hơn**. Nếu cấu hình mới vô tình bị giảm memory/time cost, rehash tự động có thể làm yếu hàng loạt verifier.

Ứng dụng cần xác nhận **policy đích được duyệt** trước khi gọi `hash()`. Có thể kiểm tra profile ID, danh sách nguồn được phép nâng và version migration; không chỉ dựa trên việc thư viện báo khác.

## 5. Quy tắc ra quyết định: khi nào cần rehash?

Rehash là thao tác **vừa tốn tài nguyên vừa thay đổi dữ liệu xác thực**, không nhất thiết cần chạy ở mọi lần đăng nhập.

Một chính sách hợp lý thường xét:

1. **Password verify thành công** bằng verifier hiện tại hoặc verifier legacy được phép.
2. Account không ở trạng thái **compromise, forced reset, suspended** hoặc điều kiện đặc biệt yêu cầu quy trình khác.
3. Hash hiện tại thuộc **profile được xác định đáng tin** và nằm trong lộ trình chuyển đổi đã duyệt.
4. Profile mới **không yếu hơn** theo chính sách đã thẩm định.
5. Hệ thống có **ngân sách KDF** để chạy thêm phép hash mà không gây quá tải.
6. Đường ghi database có **CAS/transaction** để không ghi đè password change/reset đồng thời.
7. Nếu đổi thuật toán/format, cả **rolling deployment và rollback** đều có đường đọc được hash mới.

| Kết quả kiểm tra | Hành động |
| --- | --- |
| Password sai | Từ chối; **không rehash** |
| Password đúng, hash hiện hành đạt profile | Không cần rehash |
| Password đúng, profile legacy thuộc allowlist | Rehash theo policy nếu điều kiện rủi ro/tải cho phép |
| Password đúng nhưng tài khoản đang bị nghi chiếm | Ưu tiên xác minh bổ sung/recovery; không coi rehash là giải quyết compromise |
| Hash malformed hoặc không có verifier tin cậy | Không thử bừa; recovery/điều tra |
| KDF quota đầy | Trì hoãn nâng cấp theo chính sách, không hạ cost; login vẫn phải tuân thủ yêu cầu xác thực |
| KMS/pepper không sẵn | Không bypass pepper, không tuyên bố verify thành công |

### 5.1. “Rehash sau xác minh” không phải “rehash chỉ sau MFA” trong mọi kiến trúc

Việc **verify mật khẩu** và việc **đăng nhập hoàn tất MFA** là hai sự kiện khác nhau. Có hai cách bố trí thường cần cân nhắc:

- **Sau password verify, trước MFA:** password ứng viên còn trong request; có thể rehash ngay rồi xóa plaintext sớm. Tuy nhiên một request biết đúng mật khẩu nhưng chưa vượt MFA có thể gây thêm tải KDF; account state và risk policy vẫn phải được kiểm tra, và **không được cấp full session**.
- **Sau MFA/login hoàn tất:** giảm việc tạo rehash do những lượt xác thực chưa hoàn thành. Nhưng **không được giữ mật khẩu rõ trong session, database, queue hoặc job nền** để chờ MFA. Nếu secret không còn trong bộ nhớ, bỏ qua lần rehash này hoặc yêu cầu nhập lại password trong một luồng hợp lệ khác.

Không có một thứ tự duy nhất cho mọi hệ thống; hãy chọn theo threat model, thời gian sống secret và năng lực tính toán. **Bất biến:** không rehash khi verify sai, không rehash từ hash cũ và không dùng việc rehash để bỏ qua MFA.

## 6. Luồng end-to-end từ xác minh đến nâng cấp

```mermaid
flowchart TD
    A["POST /login với password qua TLS"] --> B["Validate body, rate limit, quota KDF"]
    B --> C["Tra cứu account + profile và input policy đã lưu"]
    C --> D{"Hash/profile hợp lệ và được phép?"}
    D -->|Không| E["Từ chối an toàn hoặc recovery đã xác minh"]
    D -->|Có| F["Verify bằng thuật toán, salt, cost lịch sử"]
    F --> G{"Password khớp?"}
    G -->|Không| H["Phản hồi lỗi chung, không cấp session"]
    G -->|Có| I["Đánh giá credential state, MFA/risk policy"]
    I --> J{"Có đủ điều kiện rehash?"}
    J -->|Không| K["Đi tiếp theo chính sách đăng nhập"]
    J -->|Có| L["Dành KDF budget, hash password đã verify bằng profile mới"]
    L --> M["Sinh salt mới; conditional update với version cũ"]
    M --> N{"Update thành công?"}
    N -->|Không| O["Xung đột: đọc lại trạng thái, không ghi đè"]
    N -->|Có| P["Ghi metrics/audit tối thiểu"]
    O --> K
    P --> K
    K --> Q["Chỉ tạo session sau MFA/authorization/risk policy"]
```

Sơ đồ trình bày **luồng logic**, không phải một endpoint có thể copy nguyên xi. Trong production, nếu version credential thay đổi giữa lúc verify và lúc cấp session, ứng dụng cần **đánh giá lại tính hợp lệ của kết quả xác thực trước khi cấp quyền**. Một thao tác reset password vừa hoàn tất có thể khiến kết quả verify password cũ trước đó trở nên lỗi thời, dù câu lệnh CAS rehash đã từ chối ghi đè.

### 6.1. Hạn chế account enumeration

Ứng dụng không nên trả “hash quá cũ, đang chuyển Argon2id” cho tài khoản tồn tại và “không có account” cho định danh không tồn tại. Lỗi công khai cần nhất quán, và chi tiết profile chỉ xuất hiện trong log/metrics nội bộ đã kiểm soát.

Nếu dùng dummy verify để giảm chênh lệch timing, nó vẫn tiêu CPU/RAM; đặt rate limit và concurrency budget **trước** khi chạy. Việc hash cũ và hash mới có thời gian khác nhau có thể tạo side channel về loại tài khoản; cân bằng nguy cơ và hiệu năng theo môi trường.

## 7. Ví dụ Python: verify và nhận biết nhu cầu rehash Argon2id

Đây là ví dụ **giáo dục** sử dụng `argon2-cffi`, giả định profile hiện tại đã được **đánh giá và phê duyệt**. Nó không chứa database, MFA, session, limiter hay KMS hoàn chỉnh.

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


# Các giá trị chỉ để minh họa cách PIN cấu hình.
# Phải benchmark lại dựa trên CPU/RAM, tải và chính sách thật.
CURRENT_ARGON2ID = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB ~ 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class VerificationOutcome:
    password_verified: bool
    proposed_rehash: str | None
    needs_rehash: bool


def verify_and_propose_argon2id_rehash(
    stored_hash: str,
    candidate: str,
    *,
    legacy_profile_is_approved: bool,
    target_profile_is_approved: bool,
    rehash_budget_available: bool,
) -> VerificationOutcome:
    # Ở đây giả định input_policy không đổi và hash Argon2id hợp lệ.
    # Production phải validate profile, kích thước, phiên bản, cost,
    # thuật toán và trạng thái account trước khi gọi KDF.
    if not legacy_profile_is_approved:
        return VerificationOutcome(False, None, False)

    try:
        CURRENT_ARGON2ID.verify(stored_hash, candidate)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return VerificationOutcome(False, None, False)

    # Khác profile != mạnh hơn. Chính sách đích do server quản lý.
    different = CURRENT_ARGON2ID.check_needs_rehash(stored_hash)
    if not different:
        return VerificationOutcome(True, None, False)

    # Không được tự động hạ cost do default thư viện thay đổi.
    if not target_profile_is_approved or not rehash_budget_available:
        return VerificationOutcome(True, None, True)

    # API tạo salt CSPRNG mới cho mỗi lần hash.
    new_hash = CURRENT_ARGON2ID.hash(candidate)
    return VerificationOutcome(True, new_hash, True)
```

Ví dụ kiểm tra ý tưởng:

```python
old_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

synthetic_password = "Test-Only-Long-Passphrase!🔒"
old_hash = old_hasher.hash(synthetic_password)

result = verify_and_propose_argon2id_rehash(
    old_hash,
    synthetic_password,
    legacy_profile_is_approved=True,
    target_profile_is_approved=True,
    rehash_budget_available=True,
)
assert result.password_verified
assert result.needs_rehash
assert result.proposed_rehash is not None
assert CURRENT_ARGON2ID.verify(result.proposed_rehash, synthetic_password)
assert result.proposed_rehash != old_hash
```

**Giới hạn của ví dụ:**

- `old_hasher` tạo hash bằng profile cũ **trong cùng runtime**. Kiểm thử tương thích thực tế cần fixture **được tạo bởi phiên bản thư viện đã từng dùng**.
- `legacy_profile_is_approved` và `target_profile_is_approved` là **quyết định phía server**, không phải field boolean từ client. Production nên dùng profile ID + registry đáng tin hơn là chỉ tin cờ đơn giản.
- Hàm chỉ đề xuất chuỗi hash; **không ghi database**. Không được lưu `candidate` vào job nền, cache, log hoặc session.
- `check_needs_rehash` là phép kiểm tra khác tham số, **không đánh giá độ mạnh**; migration policy phải chịu trách nhiệm cho quyết định nâng cấp.
- Nếu KDF mới lỗi vì thiếu RAM, service phải giám sát và xử lý theo policy availability; **không** fallback sang hash yếu hơn để “cho qua”.
- Với tài khoản có MFA, `password_verified=True` không tự cấp full session.

### 7.1. Đừng ghi đè hash nếu chi phí rehash chưa được dành chỗ

Đăng nhập đúng có thể phải chạy **hai phép KDF**: verify hash lịch sử rồi hash lại theo profile mới. Nếu cố rehash tất cả đồng thời trong đợt rollout, latency và RAM có thể vượt ngưỡng. Hãy dành budget riêng hoặc dùng semaphore chung phù hợp; giới hạn queue; không lưu password rõ vào message queue để xử lý muộn.

## 8. Đường chuyển đổi từ bcrypt/scrypt/PBKDF2 sang Argon2id

Không phải mọi hệ thống chỉ tăng tham số trong cùng một thuật toán. Có thể muốn loại bỏ hash quá cũ:

```text
credential.profile_id = "bcrypt_2b_legacy"
credential.hash_value = "... bcrypt ..."

candidate_password được verify bằng bcrypt adapter cũ.

Nếu hợp lệ và policy cho phép:
    new_record.profile_id = "argon2id_current"
    new_record.hash_value = Argon2id.hash(candidate_password)
    new_record.input_policy = chính sách input được xử lý nhất quán
    CAS(old_record, new_record)
```

### 8.1. Registry verifier phải do server kiểm soát

| Profile lịch sử | Cách xử lý |
| --- | --- |
| Argon2id profile cũ | Verify theo `m/t/p` trong PHC hash, sau đó rehash khi được phép |
| bcrypt variant cũ | Verify với thư viện/semantics đúng theo phiên bản, nhất là đầu vào dài |
| scrypt profile cũ | Verify bằng `N/r/p`, salt và input policy đã lưu, có memory cap |
| PBKDF2-HMAC-SHA256 cũ | Verify bằng PRF, salt và iterations lịch sử, constant-time compare nếu tự tạo verifier |
| Hash thiếu metadata/unknown | **Không đoán bừa** thuật toán; điều tra hoặc reset/recovery đã xác minh |

Không cho frontend gửi `algorithm="bcrypt"` hay `iterations=1` để quyết định verification. Nếu metadata lịch sử bị hỏng, không dùng “thử từng thuật toán đến khi một cái đúng”; đó là một dạng fallback khó kiểm toán, có thể làm yếu chính sách và gây DoS.

### 8.2. PBKDF2/scrypt cần lưu metadata riêng khi không có format chuẩn

Ví dụ PBKDF2 ghi:

```text
algorithm: pbkdf2_hmac_sha256
input_policy: raw_utf8_v0
salt: binary hoặc encoding có định nghĩa
iterations: số vòng thực tế đã dùng
digest: output với độ dài xác định
```

Khi verify, **không lấy iterations hiện tại** thay cho iterations cũ. Sau khi khớp, tạo Argon2id hash mới với salt riêng và profile đích. Nếu hệ thống thuộc chế độ tuân thủ buộc dùng một KDF/provider cụ thể, thuật toán đích phải phù hợp yêu cầu đó.

### 8.3. Bcrypt và vấn đề 72 byte

Nhiều triển khai bcrypt lịch sử chỉ dùng tối đa **72 byte đầu vào**, không phải 72 ký tự. Ví dụ:

```python
password = "🔒" * 19
assert len(password) == 19
assert len(password.encode("utf-8")) == 76
```

Một số phiên bản thư viện cũ **cắt ngầm**; phiên bản mới có thể ném exception đối với mật khẩu dài. Khi verify bcrypt legacy, cần hiểu chính xác ứng dụng đã xử lý chuỗi ra sao và có đường tương thích **được phê duyệt và giới hạn**. Không tiếp tục tạo bcrypt hash mới bằng cách cắt âm thầm.

Khi chuyển sang Argon2id sau verify legacy, việc dùng **đúng password ứng viên** hoặc đúng byte theo input policy lịch sử cần được đặc tả. Thay normalization hoặc bỏ cắt byte bừa bãi có thể thay đổi tập password được chấp nhận. Những trường hợp có rủi ro không thể giải quyết an toàn có thể cần **đổi/reset mật khẩu có xác minh**, không âm thầm “chữa” bằng mọi biến thể.

## 9. Input policy và Unicode phải được giữ tương thích

Password KDF thực tế xử lý **dãy byte**. Người dùng có thể nhập chữ tiếng Việt precomposed/decomposed, emoji, khoảng trắng, ký tự kết hợp hoặc NUL. Nếu profile cũ dùng raw UTF-8 và profile mới dùng NFC, không thể tự nói “rehash cùng mật khẩu” trong khi đã biến đổi input policy mà không đánh giá tác động.

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert (
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)
```

### 9.1. Hai lựa chọn có thể phải tách nhau

| Trạng thái legacy | Khi rehash KDF | Khi người dùng đổi/reset mật khẩu |
| --- | --- | --- |
| `raw_utf8_v0` | Có thể giữ nguyên **input policy** và đổi riêng thuật toán/cost | Có thể chuyển sang `nfc_utf8_v1` theo chính sách hiện hành |
| `nfc_utf8_v1` | Áp NFC giống lúc verify, chỉ đổi KDF/cost | Tiếp tục chính sách hiện hành hoặc migration đã được phê duyệt |
| Encoding custom không rõ | Không tự suy bằng mắt/regex | Phân tích provenance, hoặc reset đã xác minh |

Nếu rehash đồng thời đổi input policy, có thể làm một chuỗi vốn **không được verifier cũ chấp nhận** trở thành hợp lệ, hoặc khóa người dùng trên thiết bị khác. Việc thay đổi đó là **migration ngữ nghĩa mật khẩu**, cần thiết kế/test riêng; không phải hệ quả tự nhiên của tăng memory cost Argon2id.

### 9.2. Không tự ý xóa khoảng trắng hoặc case-fold

Tránh `strip()`, `trim()`, `lower()`, `casefold()`, xóa dấu hay chuyển Unicode không có version; những phép biến đổi này có thể làm password khác nhau trở thành giống nhau. Đăng nhập với hash legacy phải dùng đúng input policy lịch sử. Đừng áp policy độ dài mật khẩu **mới** để từ chối verify mật khẩu cũ trước khi cho người dùng chuyển đổi hợp lệ.

## 10. Database: cập nhật rehash phải chống ghi đè thay đổi đồng thời

Đây là lỗi nguy hiểm nhất thường xảy ra khi viết rehash-on-login một cách đơn giản.

### 10.1. Tình huống cạnh tranh

```text
T1: Request A lấy hash của password CŨ và verify thành công.
T2: Request A bắt đầu tính Argon2id hash theo profile mới.
T3: Request B hoàn tất password reset, ghi hash cho password MỚI.
T4: Request A tính xong, UPDATE password_hash theo account_id.

Nếu UPDATE không có điều kiện:
    Hash mật khẩu MỚI bị ghi đè bởi hash mật khẩu CŨ.
    => Password cũ lại hợp lệ, reset không còn ý nghĩa.
```

Không làm:

```sql
-- PHẢN VÍ DỤ: không kiểm tra trạng thái đã đọc.
UPDATE accounts
SET password_hash = :rehash_result
WHERE account_id = :account_id;
```

### 10.2. Compare-and-swap (CAS) minh họa

Giả sử hệ thống lưu:

- `password_hash` — chuỗi verifier hiện tại.
- `credential_profile_id` — profile định nghĩa thuật toán và encoding.
- `password_secret_version` — tăng khi **người dùng thực sự đổi/reset mật khẩu**, hoặc credential được thu hồi theo chính sách.
- `hash_revision` — tăng khi bản ghi verifier bị thay bởi rehash; dùng cho CAS và lịch sử bảo trì.
- `password_changed_at` — lần người dùng chọn secret mới; **không** đổi khi rehash.
- `hash_updated_at` — lần verifier được tạo mới.

Một câu lệnh SQL minh họa:

```sql
-- Chạy sau khi password đã verify bằng bản ghi đã đọc.
-- new_hash đã được tạo bằng Argon2id profile đích và salt mới.

UPDATE accounts
SET password_hash = :new_hash,
    credential_profile_id = :target_profile_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND password_hash = :observed_old_hash
  AND credential_profile_id = :observed_old_profile
  AND password_secret_version = :observed_secret_version
  AND hash_revision = :observed_hash_revision
  AND must_reset_password = FALSE;

-- Đọc số hàng cập nhật:
-- 1 hàng: đã ghi rehash vào đúng version còn hợp lệ.
-- 0 hàng: xung đột / state thay đổi / migration đã diễn ra.
--         Không ghi đè bằng password cũ. Kiểm tra lại trạng thái.
```

Lưu ý:

1. Đây là SQL **minh họa**, tên field và cú pháp phụ thuộc DB; production cần constraint, transaction, index, xử lý lỗi và test.
2. Rehash **không cập nhật `password_changed_at`**, không xóa cờ compromise/forced reset và không tự thu hồi/khôi phục session theo cách của một **password change**.
3. Khi **password change/reset thật**, hệ thống nên tăng `password_secret_version`, cập nhật `password_changed_at`, xử lý session/refresh token theo chính sách.
4. Nếu có metadata hash tách ra nhiều bảng/cột, mọi thay đổi phải **atomic**; không để password_hash đã mới nhưng profile vẫn cũ.
5. Không tự ghi lại bằng cách bỏ `WHERE` khi CAS thất bại. Chỉ đọc trạng thái mới và quyết định lại bằng quy trình đáng tin, thường **không cần rehash nữa**.

### 10.3. CAS thất bại không đồng nghĩa vẫn được cấp session

Giả sử password reset thật đã diễn ra ở request B khi request A vẫn giữ kết quả verify password **cũ**. CAS rehash từ chối ghi đè — tốt. Nhưng nếu ứng dụng sau đó vẫn phát hành full session cho A dựa trên kết quả cũ, có thể gây **race với việc thu hồi mật khẩu**.

Vì thế, trước khi cấp session/hoàn tất authentication, kiểm tra phiên bản secret/credential còn phù hợp. Nếu `password_secret_version` đã đổi kể từ khi verify, phải **hủy bằng chứng xác thực cũ hoặc yêu cầu xác minh lại theo policy**, không dùng thành công verify trước reset để vượt qua credential mới.

## 11. Lập ngân sách CPU/RAM cho verify + rehash

Một lần đăng nhập thông thường cần một phép KDF verify. Khi rehash, có thể cần **thêm một phép hash với cost mạnh hơn**. Với số lượng lớn tài khoản legacy, rollout có thể làm tải tăng đột biến ngay giờ cao điểm.

### 11.1. Tính sơ bộ RAM theo Argon2id

Ví dụ chỉ để hình dung, một profile Argon2id minh họa dùng khoảng **64 MiB RAM làm việc mỗi phép hash** và instance cho tối đa **24 tác vụ KDF đồng thời**:

```text
24 × 64 MiB = 1.536 MiB ≈ 1,5 GiB
```

Chưa tính memory overhead, runtime, queue, kết nối, các tác vụ verify khác, native allocator và page cache. Không được chọn giới hạn concurrency chỉ từ phép tính này; cần đo **peak RSS, CPU, p95/p99 latency, throughput, timeout và OOM** trên image production-like.

### 11.2. Những lớp bảo vệ nên có

| Lớp | Công dụng |
| --- | --- |
| Rate limit theo account, nguồn và toàn dịch vụ | Giảm brute force, spraying, credential stuffing và lạm dụng rehash |
| Admission control trước KDF | Không chạy KDF cho mọi request không giới hạn |
| Semaphore/concurrency cap | Giới hạn RAM/CPU tức thời |
| Quota riêng cho rehash | Không để migration chiếm hết năng lực phục vụ đăng nhập |
| Timeout/queue có giới hạn | Tránh hàng đợi dài và giữ password trong RAM quá lâu |
| Profile target đã benchmark | Kiểm soát độ trễ, không thay bằng default thiếu kiểm định |
| Metrics và feature flag | Có thể tạm ngừng rehash khi quá tải mà vẫn verify đúng |

### 11.3. Khi tài nguyên không đủ

Không tự **giảm cost** Argon2id/scrypt hoặc số vòng PBKDF2 chỉ để rehash nhanh hơn. Có thể:

- Cho phép xác minh và hoàn tất luồng xác thực hợp lệ **mà không rehash lần đó** nếu chính sách cho phép.
- Điều tiết tỷ lệ rehash, quota theo instance hoặc tenant.
- Thực hiện nâng cấp khi người dùng đăng nhập lần khác.
- Lên kế hoạch tăng năng lực phục vụ hoặc thay đổi cách triển khai.

**Không đưa mật khẩu rõ vào background job** để rehash “khi server rảnh”. Job queue, retry, log, persisted payload và worker memory đều mở rộng bề mặt lộ. Nếu muốn tách hoạt động, phải có thiết kế chứng minh secret không bị giữ và đảm bảo quyền xác thực, không coi queue là nơi lưu trữ mật khẩu.

## 12. Nguy cơ rò bí mật trong quá trình rehash

Rehash là lúc password ứng viên tồn tại trong memory để verify và hash lại. Không lưu giá trị này trong DB, log, trace, error report, event bus hay telemetry.

### 12.1. Điều gì thường bị sao chép?

```text
HTTP body
  -> parser tạo string/bytes
  -> normalization/UTF-8 tạo vùng byte khác
  -> thư viện legacy verify có thể tạo bản sao native
  -> thư viện Argon2id hash mới có thể tạo bản sao native
  -> GC/heap có thể giữ dữ liệu đã giải phóng tạm thời
```

Với Python, `str` và `bytes` bất biến nên khó zeroize; `bytearray` cho phép ghi đè buffer do ứng dụng sở hữu nhưng **không chắc xóa các bản sao**. Tốt nhất là **giữ thời gian sống của plaintext ngắn, giảm bản sao, không log secret và kiểm soát heap/core dump**.

### 12.2. Password hashing không thay TLS, MFA hoặc session security

Verify/rehash đúng không ngăn kẻ tấn công đánh cắp cookie, lừa lấy OTP hoặc chiếm kênh recovery. Luồng login vẫn cần:

- TLS/HTTPS, giới hạn input, rate limiting và kiểm tra account state.
- MFA/step-up nếu tài khoản/hành động yêu cầu.
- Cookie/session an toàn, rotate/revoke khi cần.
- Reset token entropy cao, hạn ngắn, đúng mục đích, dùng một lần.
- Log tối thiểu không chứa password, pepper, verifier đầy đủ hoặc token.

Đừng xem việc một hash được nâng cấp là bằng chứng “tài khoản đã an toàn hoàn toàn”, nhất là khi mật khẩu người dùng dễ đoán hoặc đã bị lộ.

## 13. Rehash không làm mật khẩu yếu trở nên khó đoán

Giả sử người dùng chọn `12345678`. Argon2id với salt và work factor mạnh khiến việc kiểm tra một ứng viên tốn nhiều chi phí hơn so với SHA-256 trực tiếp, nhưng **không làm passphrase `12345678` khó dự đoán hơn về mặt lựa chọn của con người**.

| Biện pháp | Giảm rủi ro nào? | Không giải quyết |
| --- | --- | --- |
| Rehash sang Argon2id mạnh hơn | Chi phí brute-force trên database hash bị lộ | Password bị lộ qua phishing hoặc tái sử dụng |
| Salt CSPRNG riêng từng hash | Ngăn trùng verifier và bảng precompute chung | Không tự tăng entropy của password |
| Blocklist mật khẩu yếu/đã lộ khi đặt mới | Giảm password dễ đoán | Không thay các biện pháp chống dò đoán online |
| MFA chống phishing/passkey | Giảm nguy cơ chiếm tài khoản chỉ bằng password | Không thay password KDF của hệ thống |
| Rate limiting | Giảm thử password trực tuyến | Không giới hạn kẻ đã lấy dump hash offline |
| Incident response/password reset | Xử lý bằng chứng compromise | Không được bỏ MFA/recovery policy |

Nếu mật khẩu đã được xác nhận bị lộ hoặc account có dấu hiệu chiếm quyền, **chỉ rehash cùng secret** không giải quyết việc kẻ tấn công đã biết bí mật. Có thể cần **đổi/reset mật khẩu có xác minh, thu hồi session, kiểm tra MFA và thông báo**.

## 14. Pepper và phiên bản khóa khi rehash

Một hệ thống có thể bổ sung **pepper** nằm ngoài database, chẳng hạn một thao tác HMAC/khóa bí mật theo thiết kế được duyệt. Pepper không phải salt: nó là bí mật cần phân quyền và quản lý vòng đời tại KMS/secret manager/HSM.

### 14.1. Metadata phiên bản

```text
credential_profile_id = legacy_argon2id_with_pepper_v1
pepper_key_id         = password-pepper-key-v1
password_hash         = <verifier>

Target:
credential_profile_id = argon2id_with_pepper_v2
pepper_key_id         = password-pepper-key-v2
password_hash         = <new-verifier>
```

Đây là **mẫu metadata**; công thức pepper cụ thể phụ thuộc thiết kế hệ thống. Không có một phép “thay chuỗi key ID” trong database để biến hash cũ thành hash mới.

### 14.2. Nguyên tắc khi đổi pepper cùng rehash

1. Verify bằng **công thức và pepper key version lịch sử**, nếu chính sách còn cho phép.
2. Khi có password ứng viên đã xác minh, tạo verifier mới bằng **công thức/secret version đích** được duyệt.
3. Ghi **hash mới, profile mới và pepper key version mới cùng một transaction/CAS**.
4. Giữ key cũ cho đến khi không còn bản ghi cần nó hoặc có đường reset đủ an toàn; không xóa key cũ trước khi reader có thể xử lý các tài khoản tồn đọng.
5. Nếu KMS lỗi, **không bỏ pepper**, không fallback tự động sang hash không pepper.

Không cho caller tự chọn key ID hoặc gửi pepper secret qua request; các thông tin này thuộc ranh giới tin cậy backend.

## 15. Triển khai nhiều phiên bản: reader trước, writer sau

Trong lúc rolling deployment, một số instance có thể chạy phiên bản cũ và một số chạy phiên bản mới. Nếu instance mới **ghi Argon2id profile mà phiên bản cũ không verify được**, một người dùng có thể đăng nhập được ở node A nhưng lỗi ở node B.

### 15.1. Compatibility matrix

| Trạng thái | Node cũ | Node mới | Chính sách |
| --- | --- | --- | --- |
| Verify hash cũ | Có | Phải có | Giữ compatibility test |
| Verify hash mới | Có thể không | Có | Không bật writer mới cho đến khi mọi reader cần thiết hỗ trợ |
| Rehash-on-login | Chưa có | Có thể có | Feature flag server-side, rollout có kiểm soát |
| Rollback code | Có thể không hiểu hash mới | Có | Chuẩn bị bản rollback vẫn đọc định dạng đã ghi |
| Schema metadata mới | Chưa có cột | Đã dùng cột | Schema additive/expand-contract khi thích hợp |

### 15.2. Quy trình triển khai gợi ý

1. Kiểm kê profile/hash hiện tại, số tài khoản legacy, input policy, pepper version và hạn chế tương thích.
2. Chuẩn bị bộ **fixture synthetic từ thư viện lịch sử**, test verifier cũ/mới và KDF budget.
3. Deploy **reader mới** biết verify cả format cũ và mới, nhưng **giữ writer theo format cũ** cho đến khi các node tương thích.
4. Kiểm tra metrics, API/login/MFA/reset và dữ liệu đang được ghi.
5. Bật rehash/new-hash writer qua **feature flag do server quản lý**, có thể canary theo một phần lưu lượng.
6. Theo dõi exception, rehash rate, memory, latency, xung đột CAS và số tài khoản legacy.
7. Sau khi ổn định, tăng rollout; chỉ loại bỏ legacy verifier khi không còn tài khoản phụ thuộc hoặc có reset đã xác minh.

### 15.3. Rollback code không đảo ngược hash đã ghi

Quay ứng dụng về một image cũ **không phục hồi** các verifier vừa được rehash bằng thuật toán/cost mới. Nếu bản rollback không đọc được format mới, nó sẽ khóa người dùng. Do đó kế hoạch rollback phải **bao gồm khả năng đọc dữ liệu đã ghi**, hoặc phải trì hoãn bật writer mới trong cửa sổ rollback.

Không hạ toàn bộ hash về cấu hình yếu để rollback dễ, không xóa metadata profile mới và không làm “recovery” bằng cách bỏ qua password verify.

## 16. Quan sát và vận hành migration tham số

Để biết rehash có hoạt động, hệ thống nên thu thập số liệu **metadata tổng hợp**, không export verifier/mật khẩu.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `credential_profile_distribution` | Tỷ lệ tài khoản ở profile current/legacy/unknown |
| `rehash_proposed`, `rehash_succeeded` | Có bao nhiêu lần nâng cấp được đề xuất/ghi thành công |
| `rehash_skipped_due_to_budget` | Tải KDF đang giới hạn mức migration |
| `rehash_cas_conflict` | Race với password change/reset hoặc node khác |
| `password_verify_failure_by_profile` | Phát hiện regression theo thuật toán lịch sử |
| `password_verify_exception_rate` | Hash malformed, library incompatibility, KMS outage |
| `password_verify_p95_p99` | Tác động độ trễ sau nâng cost |
| `argon2_memory_peak`, `kdf_concurrent_jobs` | Nguy cơ cạn RAM/CPU |
| `mfa_completion_rate` | Không nhầm password verified với login completed |
| `account_recovery_request_rate` | Người dùng có bị khóa vì migration lỗi? |
| `app_version`, `kdf_library_version` | Định vị canary/node gây lỗi |

Không log **password**, salt+hash đầy đủ, pepper, token reset, session cookie hoặc OTP. Metadata cost/profile có thể hữu ích cho audit nội bộ nhưng cần kiểm soát quyền và retention. Một số nhóm profile rất nhỏ có thể vô tình để lộ thông tin tài khoản; báo cáo tổng hợp phải phù hợp chính sách riêng tư.

### 16.1. Runbook khi tỷ lệ lỗi tăng

1. Dừng mở rộng rollout; nếu phù hợp, **tắt rehash writer** bằng feature flag nhưng vẫn giữ khả năng verify profile đã ghi.
2. So sánh exception/login failure theo profile và app version; dùng fixture tổng hợp để tái hiện.
3. Xem CPU/RAM, KDF queue, giới hạn concurrency, timeout và tình trạng KMS.
4. Kiểm tra các lỗi Unicode/bcrypt >72 byte, parser metadata và tình huống CAS.
5. Nếu rollback, bảo đảm **bản rollback đọc được tất cả verifier đã ghi**.
6. Không xử lý lỗi bằng cách trả “login success” khi verify exception, bỏ MFA hoặc giảm cost âm thầm.

## 17. Bộ kiểm thử rehash sau xác minh

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| RH-01 | Đăng nhập đúng với Argon2id profile cũ | Verify thành công bằng hash cũ, có đề xuất rehash |
| RH-02 | Sai password trên profile cũ | Không tạo hash mới; không cấp session |
| RH-03 | Hash đã đạt profile đích | Không rehash lặp lại mỗi lần login |
| RH-04 | Thư viện đổi default sang cost thấp | Không tự downgrade vì `check_needs_rehash` |
| RH-05 | Bcrypt hash lịch sử | Verify đúng variant/cost/encoding rồi chuyển profile khi hợp lệ |
| RH-06 | Bcrypt legacy có input quá 72 byte | Hành vi theo policy đã phát hành, không cắt ngầm cho hash mới |
| RH-07 | PBKDF2 iterations cũ | Verify bằng iterations/salt lịch sử, không lấy default mới |
| RH-08 | scrypt N/r/p lịch sử | Verify đúng metadata với memory cap |
| RH-09 | Hash malformed hoặc scheme không rõ | Lỗi an toàn, không thử đoán nhiều thuật toán |
| RH-10 | Argon2id profile metadata yêu cầu RAM quá lớn | Từ chối trước KDF, không OOM |
| RH-11 | Input Unicode composed/decomposed | Theo input policy lịch sử, không đổi ngầm |
| RH-12 | Mật khẩu có dấu cách đầu/cuối | Không trim/lowercase âm thầm |
| RH-13 | Salt của hash mới | Salt CSPRNG khác mỗi lần hash |
| RH-14 | Rehash đúng password thành công | Password vẫn đăng nhập được bằng verifier mới |
| RH-15 | Rehash cùng password | `password_changed_at` không đổi |
| RH-16 | User reset password giữa verify và rehash | CAS thất bại, hash mới không bị ghi đè |
| RH-17 | User reset password trước khi session được cấp | Kết quả verify cũ bị vô hiệu bởi credential version |
| RH-18 | Hai request đồng thời cùng rehash | Tối đa một CAS cập nhật record dự kiến; không làm hỏng metadata |
| RH-19 | Rehash quota đầy | Không giữ plaintext vào background queue, policy skip/delay hoạt động |
| RH-20 | Mức đồng thời KDF cao | Memory cap/queue/timeout giữ an toàn tải |
| RH-21 | Tài khoản chưa có MFA hoàn tất | Rehash không tự cấp session đầy đủ |
| RH-22 | Tài khoản có bằng chứng compromise | Chỉ rehash không xóa cờ sự cố, quy trình reset/step-up vẫn áp dụng |
| RH-23 | Pepper v1 sang v2 | Verify với key lịch sử, ghi hash/key ID mới nhất quán |
| RH-24 | KMS unavailable | Không bỏ pepper hoặc cấp login |
| RH-25 | Node cũ nhận hash mới | Reader compatibility hoặc writer mới chưa bật |
| RH-26 | Rollback sau canary | Bản rollback còn đọc được format/profile mới |
| RH-27 | App bị ngắt giữa hash và DB update | Hash cũ vẫn hoạt động, không ghi trạng thái nửa vời |
| RH-28 | Hash và profile nằm ở hai cột | Update atomic, không lệch metadata |
| RH-29 | Request bị rate-limit trước KDF | Không chạy verify hoặc rehash cho request đã bị chặn |
| RH-30 | Logger/debug khi xảy ra lỗi | Không chứa password/hash đầy đủ/pepper/token |
| RH-31 | Tài khoản không tồn tại | Không lộ account qua body/status hoặc timing dễ nhận thấy |
| RH-32 | Account lâu không đăng nhập | Có lộ trình reset/recovery khi cần ngừng hỗ trợ legacy |

### 17.1. Test cho helper minh họa

```python
def test_verified_password_can_be_rehashed():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "Synthetic-passphrase-123!🔒",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=True,
    )
    assert outcome.password_verified
    assert outcome.proposed_rehash is not None
    assert CURRENT_ARGON2ID.verify(
        outcome.proposed_rehash, "Synthetic-passphrase-123!🔒"
    )


def test_wrong_password_never_produces_new_hash():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "wrong-password",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=True,
    )
    assert not outcome.password_verified
    assert outcome.proposed_rehash is None


def test_rehash_budget_can_be_skipped_without_weakening_verify():
    old = old_hasher.hash("Synthetic-passphrase-123!🔒")
    outcome = verify_and_propose_argon2id_rehash(
        old,
        "Synthetic-passphrase-123!🔒",
        legacy_profile_is_approved=True,
        target_profile_is_approved=True,
        rehash_budget_available=False,
    )
    assert outcome.password_verified
    assert outcome.needs_rehash
    assert outcome.proposed_rehash is None
```

**Giới hạn của các unit test:** chúng kiểm tra nhánh code minh họa, chưa chứng minh compatibility với hash do thư viện nhiều năm trước tạo. Cần test **fixture lịch sử tổng hợp**, DB CAS transaction, MFA, session version, concurrency, Unicode, pepper/KMS và tải thật. Không chạy benchmark nặng hoặc fuzz endpoint trên production khi chưa được phép.

## 18. Case study: rehash làm sống lại mật khẩu vừa reset

Một dịch vụ có quy tắc:

```python
# PHẢN VÍ DỤ: không dùng trong sản phẩm.
def login(username, password):
    account = load_account(username)
    if verify_old_hash(account.password_hash, password):
        if needs_rehash(account.password_hash):
            new_hash = hash_with_new_cost(password)
            save_hash(account.id, new_hash)  # UPDATE không CAS!
        return create_session(account)
    return unauthorized()
```

Đội phát triển tin rằng code “đúng” vì đã verify password trước khi hash mới. Nhưng khi request rehash tốn vài trăm mili giây, người dùng có thể hoàn tất password reset trong một request khác.

### 18.1. Ba lỗi cần nhận ra

1. **Không CAS:** `save_hash` có thể ghi đè password đã reset bằng hash của password cũ.
2. **Không kiểm tra credential version trước cấp session:** một kết quả verify cũ có thể được dùng để cấp session sau khi mật khẩu đã bị thu hồi.
3. **Không thấy MFA/risk policy:** `create_session` có thể cấp phiên đầy đủ khi chỉ có password đúng hoặc khi tài khoản cần forced reset.

### 18.2. Sửa theo từng lớp

**Lớp verifier:** chỉ verify bằng thuật toán/metadata lịch sử được phép, có giới hạn KDF. Nếu không khớp, dừng; không hash mới.

**Lớp policy:** quyết định profile đích theo allowlist đã duyệt, account state và risk; quota rehash không được lấy hết RAM.

**Lớp ghi dữ liệu:** dùng CAS so old hash/profile/version, cập nhật atomically. CAS thất bại thì bỏ kết quả rehash, không viết đè.

**Lớp phiên:** trước khi cấp full session, kiểm tra password secret version còn phù hợp và hoàn tất MFA/step-up; revoke session khi password thực sự đổi/reset.

**Lớp vận hành:** reader trước writer, canary, metrics và rollback có khả năng verify hash mới.

### 18.3. Câu hỏi thực hành

1. Vì sao hai hash Argon2id tạo từ cùng password thường khác nhau?
2. Salt/cost nào được dùng khi verify bản ghi legacy? Salt/cost nào khi hash mới?
3. `check_needs_rehash()` trả `True` có đủ bằng chứng profile mới mạnh hơn không?
4. Nếu password đã verify nhưng MFA chưa hoàn tất, có nên cấp session không?
5. Vì sao background queue giữ mật khẩu để rehash sau có thể nguy hiểm?
6. Đổi `password_changed_at` khi rehash có thể ảnh hưởng expiration/audit thế nào?
7. CAS ngăn lỗi ghi đè ra sao, và vì sao vẫn cần check version trước cấp session?
8. Nếu bản mới đã ghi hash mà bản cũ không verify được, rollback code có an toàn không?
9. Nếu mật khẩu bị lộ, rehash cùng secret đã xử lý đủ sự cố chưa?
10. Trường hợp account không đăng nhập trong nhiều năm, rehash-on-login có tự giúp tài khoản ấy nâng cấp được không?

## 19. Checklist triển khai và kết luận

- [ ] Phân biệt verify, rehash, đổi/reset mật khẩu và chuyển thuật toán.
- [ ] **Không thể giải mã hash** hoặc chuyển hash cũ thành hash mới mà không có password ứng viên đã được xác minh.
- [ ] Verify bằng thuật toán, salt, cost và input policy **lịch sử**, không dùng default mới.
- [ ] Registry legacy verifier có allowlist và kiểm tra tham số/byte trước KDF.
- [ ] Profile đích được **phê duyệt**, không mặc định coi `check_needs_rehash` là tín hiệu “mạnh hơn”.
- [ ] Hash mới dùng KDF thích hợp, **salt CSPRNG mới**, tham số đã benchmark.
- [ ] Không rehash khi verify sai, khi account đang cần recovery đặc biệt hoặc khi policy chưa cho phép.
- [ ] Rehash không được xóa cờ compromise, forced reset hoặc thay `password_changed_at`.
- [ ] Có `hash_updated_at`, profile ID và version phục vụ CAS/audit.
- [ ] CAS/transaction ngăn rehash ghi đè password change/reset đồng thời.
- [ ] Kiểm tra lại credential version trước khi cấp phiên để tránh dùng bằng chứng verify đã lỗi thời.
- [ ] Không cấp full session trước khi hoàn tất MFA/step-up/account state.
- [ ] Duy trì Unicode/input policy lịch sử; có kế hoạch riêng nếu muốn đổi normalization.
- [ ] Xử lý đúng giới hạn 72 byte của bcrypt legacy, không cắt ngầm cho hash mới.
- [ ] Quota KDF, rate limiting, concurrency limit, bounded queue bảo vệ CPU/RAM.
- [ ] Không lưu password rõ vào queue/log/cache/session hay telemetry.
- [ ] Peppered verifier cần quản lý phiên bản khóa, không fail-open khi KMS lỗi.
- [ ] Deployment reader-first/writer-later, canary và rollback đọc được dữ liệu đã ghi.
- [ ] Có synthetic fixtures của các thư viện/profiles lịch sử, test race, MFA, Unicode và hiệu năng.
- [ ] Khi hash unknown/không thể verify hoặc secret bị compromise, dùng reset/recovery có xác minh phù hợp.

**Điểm cần ghi nhớ:** rehash sau xác minh giúp hệ thống nâng cấp chi phí chống dò đoán ngoại tuyến mà **không bắt mọi người dùng đổi mật khẩu định kỳ**. Nó chỉ an toàn khi dùng **mật khẩu ứng viên đã verify theo metadata lịch sử**, tạo **salt mới và profile đích mạnh đã duyệt**, cập nhật **có điều kiện để chống race**, giữ nguyên ngữ nghĩa đổi mật khẩu và tiếp tục bảo vệ MFA/session. Rehash không thay thế password policy, rate limiting, recovery hoặc biện pháp xử lý khi mật khẩu thật sự bị lộ.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id/scrypt/bcrypt/PBKDF2, salt, work factor, pepper và nâng cấp hash.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password verification, reauthentication, rate limiting, account state và MFA.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset có xác minh, token một lần và xử lý credential bị mất.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — `verify()`, `hash()` và `check_needs_rehash()`.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — tham số và mô hình bảo mật Argon2id.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và chi phí bộ nhớ.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification v2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 và tham số dẫn xuất.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — lưu memorized secrets, độ bảo đảm và chính sách xác thực.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, recovery và tránh bypass khi thay đổi thông tin xác thực.
