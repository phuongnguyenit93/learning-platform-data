# Kiểm tra hash cần nâng cấp

Một hệ thống lưu mật khẩu có thể chạy hàng năm trong khi phần cứng, thư viện và khuyến nghị về **password hashing** liên tục thay đổi. Một bản ghi tạo từ trước vẫn có thể **xác minh đúng mật khẩu** nhưng dùng tham số quá thấp so với chính sách hiện hành. Khi ấy ứng dụng cần nhận ra bản ghi **cần được nâng cấp** và thay thế nó bằng hash mới tại thời điểm có đủ bằng chứng xác thực — thường là sau khi người dùng nhập đúng mật khẩu.

Bài **“Kiểm tra hash cần nâng cấp”** thuộc chương **Parameter upgrade** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là đánh giá bản ghi Argon2id, bcrypt, scrypt, PBKDF2 theo **thuật toán, tham số chi phí, salt, định dạng, input profile và chính sách phiên bản**; thực hành `check_needs_rehash`; phân biệt phát hiện cần nâng cấp với **xác minh mật khẩu**; và thiết kế cập nhật an toàn khi đăng nhập, đổi hoặc đặt lại mật khẩu.

> **Nguyên tắc:** Hash cũ dùng được để `verify` không có nghĩa nó vẫn đáp ứng chính sách hôm nay. Tuy nhiên, **tham số khác cấu hình hiện tại không tự chứng minh tham số cũ yếu hơn**. Không sửa metadata để “nâng cấp”, không băm lại chính chuỗi hash đã lưu, không thay credential trước khi xác minh và không cho một lần rehash ghi đè mật khẩu vừa đổi.

## 1. Vấn đề cần giải quyết

Giả sử ứng dụng khởi đầu với một cấu hình password KDF được coi là phù hợp ở thời điểm triển khai. Sau một thời gian, tổ chức đánh giá lại rủi ro đoán mật khẩu ngoại tuyến và tăng chi phí cho các bản ghi mới. Database lúc này chứa cả hash **cũ** và hash **mới**.

```text
Thời điểm A:
  user_1 -> Argon2id (m_A, t_A, p_A, salt_1, digest_1)
  user_2 -> Argon2id (m_A, t_A, p_A, salt_2, digest_2)

Thời điểm B, policy mới:
  user_3 -> Argon2id (m_B, t_B, p_B, salt_3, digest_3)

User_1 đăng nhập:
  verify bằng đúng (m_A, t_A, p_A) của bản ghi cũ
  nếu MATCH -> kiểm tra bản ghi có cần nâng cấp không
  nếu cần -> hash password vừa nhập với policy mới và SALT MỚI
  -> cập nhật DB có điều kiện, không ghi đè thay đổi đồng thời
```

**Không được** chuyển toàn bộ các bản ghi cũ sang tham số mới bằng một lệnh sửa text. Digest của mỗi hash đã được tính với bộ tham số ban đầu; thay `m/t/p` trong chuỗi PHC sẽ khiến thông tin mô tả **không còn khớp** kết quả băm.

### 1.1. Vì sao kiểm tra nâng cấp cần tồn tại lâu dài?

- Chi phí mà đối thủ có thể bỏ ra cho việc dò đoán ngoại tuyến tăng theo khả năng phần cứng.
- Các thư viện có thể phát hành phiên bản mới với mặc định, API hoặc định dạng khác.
- Một số account vẫn ở bcrypt, scrypt, PBKDF2 hoặc hash lỗi thời và cần di trú dần.
- Chính sách tổ chức có thể đổi vì yêu cầu tuân thủ, đánh giá rủi ro hoặc sự cố.
- Nhiều ứng dụng có hơn một phiên bản server chạy đồng thời; không phải bản ghi nào cũng được tạo bằng cùng policy.

**Kiểm tra nâng cấp hash** là một bước trong vòng đời credential, không chỉ là một script chạy một lần.

## 2. Phân biệt ba thao tác: verify, assess và rehash

Ba thao tác cần tách rõ vì **đầu vào, bằng chứng và tác dụng phụ khác nhau**.

| Thao tác | Đầu vào | Kết quả | Có được thay DB hash? |
| --- | --- | --- | --- |
| **Verify** | Mật khẩu người dùng nhập + bản ghi hash đã lưu | `MATCH`, `MISMATCH` hoặc lỗi | **Không tự động** |
| **Assess / needs rehash** | Scheme, version, cost, policy, metadata bản ghi | Giữ nguyên / cần nâng cấp / cần xem xét / không thể xử lý | **Không** |
| **Rehash** | **Mật khẩu vừa được verify đúng** + policy tạo hash mới | Encoded hash mới, salt mới | Chỉ khi được phép và cập nhật có điều kiện |

Một hàm `check_needs_rehash(stored_hash)` có thể đọc thông số cũ **mà không biết mật khẩu**. Điều đó cho phép lập báo cáo bao nhiêu record có khả năng cần nâng cấp; nó **không cung cấp mật khẩu gốc** để tạo hash mạnh hơn.

```mermaid
flowchart TD
    A[Đọc bản ghi password hash] --> B[Kiểm tra scheme, format và cost]
    B --> C{Có thể verify an toàn?}
    C -->|Không| D[Recovery / điều tra / hỗ trợ legacy theo policy]
    C -->|Có| E[Verify password vừa nhập]
    E --> F{Kết quả?}
    F -->|MISMATCH| G[Từ chối; không thay hash]
    F -->|ERROR| H[Fail closed; không thay hash]
    F -->|MATCH| I[Đánh giá needs rehash theo policy]
    I --> J{Quyết định}
    J -->|Giữ| K[Tiếp tục chính sách account/MFA/session]
    J -->|Nâng cấp| L[Hash mới từ password vừa nhập + salt mới]
    J -->|Review| M[Không tự đổi; xử lý migration riêng]
    L --> N[CAS cập nhật theo version/hash cũ]
    N -->|Thành công| K
    N -->|Conflict| O[Đánh giá credential mới; không ghi đè]
```

**Đặc biệt:** Kết quả `MATCH` từ password verifier chưa phải quyền đăng nhập hoàn chỉnh. Trạng thái tài khoản, MFA/passkey step-up, rủi ro phiên và chính sách cần đổi mật khẩu vẫn phải được xử lý.

## 3. Những thông tin cần kiểm tra trong bản ghi

Một quyết định nâng cấp đúng đòi hỏi phân biệt **tham số có sẵn trong encoded hash** và **metadata do ứng dụng quản lý bên ngoài**.

### 3.1. Bản ghi Argon2id dạng PHC

Ví dụ hình thức, không phải một hash thật:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

| Trường | Ý nghĩa | Khi đánh giá nâng cấp |
| --- | --- | --- |
| `argon2id` | Biến thể thuật toán | Kiểm tra có thuộc danh sách scheme cho phép không |
| `v=19` | Phiên bản Argon2 trong format | Kiểm tra thư viện/verifier được duyệt có hỗ trợ không |
| `m` | Bộ nhớ theo tham số, thông thường tính bằng KiB | Đối chiếu profile và ngân sách RAM |
| `t` | Số lượt tính | Đối chiếu profile, benchmark độ trễ |
| `p` | Tham số song song | Không suy rằng `p` lớn hơn luôn mạnh hơn; đánh giá profile |
| `salt` | Giá trị ngẫu nhiên riêng cho bản ghi | Kiểm tra sự hiện diện/định dạng/độ dài theo policy |
| `digest` | Kết quả dẫn xuất | Kiểm tra format/độ dài, không sửa bằng tay |

Salt không phải là khóa bí mật và được lưu trong hash để verify. Khi **tạo lại hash**, thư viện phải sinh **salt mới**, không giữ lại salt cũ cho “tiết kiệm”.

### 3.2. Bcrypt, scrypt và PBKDF2

| Thuật toán | Tham số/metadata để đánh giá | Điều cần lưu ý |
| --- | --- | --- |
| **bcrypt** | Prefix/version, cost, salt và digest | Cost có mức tăng chi phí; một số triển khai lịch sử giới hạn hiệu lực khoảng 72 **byte** |
| **scrypt** | `N`, `r`, `p`, salt, output length, format | `N` lớn hơn có thể tăng RAM/CPU; đổi `r/p` cũng làm thay đổi chi phí, không chỉ so một số |
| **PBKDF2-HMAC** | PRF, iterations, salt, digest length, encoding | Số vòng lặp, PRF và policy môi trường/tuân thủ đều quan trọng |
| **Argon2id** | `m`, `t`, `p`, version, hash/salt length | Không đánh giá độ mạnh bằng cách so riêng từng số |

Một bản ghi legacy có thể thiếu scheme/metadata vì hệ thống cũ chỉ lưu raw digest hoặc cột `algorithm` không chuẩn hóa. **Không đoán scheme vĩnh viễn bằng độ dài chuỗi** rồi cho mọi API thử tất cả thuật toán. Trước tiên phải kiểm kê và gán metadata đáng tin cho dữ liệu lịch sử.

### 3.3. Metadata ngoài hash

Chuỗi PHC hay bcrypt thường **không tự chứa**:

- Mật khẩu đã được chuyển sang byte theo `utf8-raw-v1`, `utf8-nfc-v1` hay profile nào khác.
- Phiên bản chính sách tạo credential và kế hoạch thay thế.
- Cờ bắt buộc đổi mật khẩu hoặc tình trạng tài khoản.
- Phiên bản/định danh khóa **pepper** nếu tổ chức có dùng lớp khóa bí mật tách khỏi database.
- `credential_version` phục vụ CAS và vô hiệu hóa session.

Những thông tin này cần được quản lý theo schema/migration đáng tin cậy. **Không thể suy ra** cách normalize password gốc bằng cách nhìn tiền tố `$argon2id$`.

## 4. “Cần nâng cấp” không chỉ là “khác cấu hình hiện tại”

Có ba câu hỏi riêng:

1. **Bản ghi có hợp lệ và được phép verify không?**
2. **Bản ghi có đáp ứng mức an toàn tối thiểu của policy hiện hành không?**
3. **Có một cấu hình mới tốt hơn đã được phê duyệt và có nên chuyển bản ghi này sang đó không?**

Ví dụ:

```text
Policy mới dùng Argon2id:
  memory_cost = 64 MiB
  time_cost   = 3

Record A:
  memory_cost = 32 MiB
  time_cost   = 2
  -> nếu profile A được đánh giá là yếu: ứng viên nâng cấp

Record B:
  memory_cost = 128 MiB
  time_cost   = 3
  -> KHÔNG tự coi là yếu vì khác profile hiện tại

Record C:
  memory_cost = 64 MiB
  time_cost   = 4
  -> cần đánh giá mục tiêu/chi phí; không tự hạ xuống t=3
```

**Cảnh báo:** Những con số trên chỉ để minh họa so sánh, không phải khuyến nghị chuẩn cho môi trường thực. Hai profile Argon2id có tham số `m/t/p` khác nhau không luôn có một thứ tự “mạnh hơn” đơn giản. Tăng `p` không thể hiểu trực tiếp là tăng work factor; profile phải được chọn theo phân tích chi phí tấn công, benchmark và ngân sách máy chủ.

### 4.1. Phân loại quyết định

| Quyết định nội bộ | Ý nghĩa | Bước tiếp theo |
| --- | --- | --- |
| `KEEP` | Đạt chính sách được duyệt, chưa cần chuyển | Giữ nguyên hash, vẫn verify bình thường |
| `UPGRADE_ON_MATCH` | Bản ghi an toàn để verify nhưng nên tạo lại theo policy mới | Chờ MATCH rồi rehash từ mật khẩu vừa nhập |
| `REVIEW_POLICY` | Khác cấu hình nhưng chưa rõ yếu hơn; format lạ hoặc profile chưa phân loại | Không tự hạ cấp; đánh giá/migration thủ công theo quy trình |
| `UNSAFE_TO_VERIFY` | Cost nguy hiểm, metadata bị hỏng hoặc scheme không được phép | Không chạy KDF; recovery/điều tra |
| `RESET_REQUIRED` | Không thể nâng cấp từ bản ghi hiện tại bằng chứng xác thực đáng tin | Luồng reset/recovery có xác minh độc lập |

Một hàm thư viện trả Boolean `needs_rehash` là tín hiệu hữu ích, nhưng **tầng chính sách** nên có các trạng thái như trên, đặc biệt khi ứng dụng đang di trú nhiều scheme/profile.

### 4.2. Tránh nâng cấp tự động thành hạ cấp

Ví dụ, `argon2-cffi` thường coi encoded hash **không khớp cấu hình của `PasswordHasher`** là cần rehash. Đây là cách báo “khác target” thuận tiện, không phải bằng chứng đã phân tích độ an toàn của mọi profile.

Nếu một bản ghi đang dùng cấu hình đã được phê duyệt với cost mạnh hơn hoặc profile đặc thù, việc băm lại theo target mặc định **có thể giảm chi phí chống đoán**. Do đó:

- Dùng **policy ID**, allowlist các profile hợp lệ và tiêu chí nâng cấp rõ ràng.
- Phân biệt “khác tham số” với “không đạt mức tối thiểu”.
- Xem xét các profile **m/t/p phối hợp**, không đặt luật `if any param differs: upgrade` cho mọi record.
- Không để cập nhật package vô tình đổi target mà không có review và benchmark.

## 5. Thực hành Python: `check_needs_rehash` với Argon2id

Thư viện `argon2-cffi` cung cấp `PasswordHasher.hash`, `PasswordHasher.verify` và `PasswordHasher.check_needs_rehash`.

```bash
python -m pip install argon2-cffi
```

Trong ví dụ này, chỉ minh họa một **profile tạo hash** của ứng dụng. Các tham số phải được đánh giá theo môi trường thực tế; không lấy chúng làm chuẩn cố định cho mọi sản phẩm.

### 5.1. Khởi tạo hasher được cấu hình rõ ràng

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB (~64 MiB), chỉ để học API
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def create_new_hash(password: str) -> str:
    # Trước đó tầng service phải kiểm tra password policy,
    # input profile/độ dài byte và quyền sử dụng KDF.
    return CURRENT_HASHER.hash(password)
```

Khi `hash` được gọi, thư viện sinh salt mới; encoded PHC lưu tham số và salt cần cho verify. Mật khẩu bản rõ chỉ tồn tại tạm thời trong luồng xử lý và **không được ghi log**, gửi qua URL hay lưu trong DB.

### 5.2. Kiểm tra format/khác cấu hình mà không có mật khẩu

```python
def differs_from_current_hasher(encoded_hash: str) -> bool:
    # Chỉ nhận encoded hash do server lưu sau khi đã
    # kiểm tra scheme, format, giới hạn tham số và độ dài.
    if not isinstance(encoded_hash, str):
        raise ValueError("Expected encoded hash")
    if not encoded_hash.startswith("$argon2id$"):
        raise ValueError("Unsupported scheme for this adapter")
    return CURRENT_HASHER.check_needs_rehash(encoded_hash)
```

Đây là **phép so cấu hình**, không phải xác minh mật khẩu. Nếu hàm trả `False`, bản ghi có thể phù hợp với cấu hình `CURRENT_HASHER`; nếu trả `True`, nó **khác cấu hình**. Cả hai trường hợp **chưa chứng minh mật khẩu đúng** và **không cho phép** tạo hash mới từ một chuỗi bất kỳ.

**Quan trọng về an toàn:** kiểm tra tiền tố `$argon2id$` không đủ kiểm chứng PHC. Production cần parser/allowlist giới hạn `m/t/p`, version và chiều dài các trường **trước lời gọi KDF**. Không để một bản ghi bị sửa trái phép yêu cầu hàng GiB RAM trong `verify`.

### 5.3. Verify rồi mới quyết định rehash

```python
from dataclasses import dataclass
from enum import Enum, auto

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerificationStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    differs_from_target: bool = False


def verify_and_check_upgrade(
    password: str,
    encoded_hash: str,
) -> VerificationResult:
    if not isinstance(password, str):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerificationResult(VerificationStatus.INVALID_HASH)
    if not encoded_hash.startswith("$argon2id$"):
        return VerificationResult(VerificationStatus.UNSUPPORTED_SCHEME)

    # Production: cần validate PHC cost/format/allowlist bằng bộ
    # kiểm tra đã được thẩm định TRƯỚC KHI gọi verify.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return VerificationResult(VerificationStatus.MISMATCH)
    except InvalidHashError:
        return VerificationResult(VerificationStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)

    # Chỉ sau MATCH, đọc tín hiệu khác target.
    try:
        differs = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)

    return VerificationResult(
        VerificationStatus.MATCH,
        differs_from_target=differs,
    )
```

Thứ tự exception quan trọng: trong những phiên bản phổ biến, `VerifyMismatchError` là một loại `VerificationError`, nên phải **bắt mismatch trước lỗi verification tổng quát**. Mismatch chứng minh password không khớp một hash có thể xác minh; lỗi KDF hoặc hash không hợp lệ **không chứng minh mật khẩu sai**.

Ví dụ này trả `differs_from_target` thay vì tự động báo `must_upgrade`: **chính sách ứng dụng còn phải đánh giá** liệu target là một bước tăng cường thực sự. `check_needs_rehash` không tự phân tích lịch sử tuân thủ, Unicode profile, pepper hoặc tính mạnh yếu tương đối của mọi tổ hợp cost.

### 5.4. Test với hai profile Argon2id

```python
OLDER_EXAMPLE_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # 32 MiB, ví dụ lịch sử
    time_cost=2,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

DEMO_PASSWORD = "demo-independent-long-passphrase"
old_record = OLDER_EXAMPLE_HASHER.hash(DEMO_PASSWORD)
current_record = CURRENT_HASHER.hash(DEMO_PASSWORD)

old_result = verify_and_check_upgrade(DEMO_PASSWORD, old_record)
current_result = verify_and_check_upgrade(DEMO_PASSWORD, current_record)

assert old_result.status is VerificationStatus.MATCH
assert old_result.differs_from_target is True

assert current_result.status is VerificationStatus.MATCH
assert current_result.differs_from_target is False

assert verify_and_check_upgrade(
    "incorrect-password", old_record
).status is VerificationStatus.MISMATCH
```

Với profile cũ được tổ chức xác định là thấp hơn profile mới, ứng dụng có thể chuyển `differs_from_target=True` thành `UPGRADE_ON_MATCH`. Nhưng nếu đó là profile mạnh hơn hoặc khác theo một trục chi phí khó so sánh, cần **`REVIEW_POLICY`** thay vì băm lại mù quáng.

### 5.5. Các giới hạn của ví dụ

Đây là code minh họa chức năng thư viện, **không phải lớp xác thực có thể copy nguyên vào production**:

- Chưa có parser PHC/cost bounded và chính sách Unicode đầy đủ.
- Chưa giới hạn độ dài mật khẩu và request body ở gateway/service.
- Chưa thực hiện rate limiting, KDF admission/semaphore hoặc MFA.
- Chưa tích hợp database transaction, CAS và session policy.
- Chưa hỗ trợ verifier legacy với các scheme khác.
- Chưa có cơ chế cảnh báo an toàn hoặc xử lý backend timeout.

Nếu thư viện nâng phiên bản, phải kiểm thử lại hợp đồng API, default cost và exceptions, không giả định mọi phiên bản có hành vi giống hệt.

## 6. Thiết kế bộ đánh giá policy ở tầng ứng dụng

Một bộ quyết định nâng cấp tốt không chỉ gọi `check_needs_rehash`. Nó cần một **chính sách có phiên bản**:

```yaml
password_hash_policy:
  policy_id: example-argon2id-v2
  new_hash_scheme: argon2id
  new_hash_profile: server-benchmarked-profile
  accepted_verify_schemes:
    - argon2id
    - bcrypt-legacy
    - scrypt-legacy
    - pbkdf2-legacy
  rejected_new_hash_schemes:
    - md5
    - sha1
    - raw-sha256
  input_profile: utf8-policy-v1
  upgrade_mode: after-successful-verify
```

**Chỉ là YAML minh họa tư duy**, không phải file cần tạo hoặc thay đổi trong bài tập. Các tên policy ở đây không mang ý nghĩa chuẩn kỹ thuật. Tham số thực, danh sách scheme legacy và hạn mức verify phải được xác định riêng cho triển khai.

### 6.1. Một thuật toán đánh giá theo tầng

```text
function assess_stored_credential(record, policy):
    if record is missing:
        return NO_CREDENTIAL

    if record.scheme not in policy.verify_allowlist:
        return UNSAFE_TO_VERIFY / RESET_REQUIRED

    if not format_is_valid(record):
        return UNSAFE_TO_VERIFY

    if not resource_parameters_within_safe_verify_limits(record):
        return UNSAFE_TO_VERIFY

    if record.scheme is supported legacy:
        return UPGRADE_ON_MATCH

    if record.input_profile is unknown or incompatible:
        return REVIEW_POLICY

    if record matches an approved current profile:
        return KEEP

    if record matches an approved weaker-but-verifiable profile:
        return UPGRADE_ON_MATCH

    return REVIEW_POLICY
```

Ở đây “supported legacy” không có nghĩa bất kỳ hash cũ nào cũng đủ an toàn để chạy hoặc đủ điều kiện chuyển đổi. Một record MD5, bcrypt wrapper đặc thù hoặc format nghi ngờ bị hỏng có thể cần **reset** thay vì cố chạy verifier chưa được kiểm chứng.

### 6.2. Vì sao cần allowlist profile?

Giả sử policy mới dùng `m=64 MiB, t=3`, trong khi một nhóm account trước kia dùng `m=128 MiB, t=3` và nhóm khác dùng `m=32 MiB, t=2`. So sánh “khác target” cho cả hai trả `True`; nếu cứ băm lại cả hai, nhóm đầu có thể bị **hạ cost** không chủ ý.

**Allowlist profile** giúp định nghĩa rõ:

| Profile | Trạng thái minh họa | Kết quả |
| --- | --- | --- |
| Argon2id A: profile cũ thấp đã được đánh giá | Verifiable legacy | `UPGRADE_ON_MATCH` |
| Argon2id B: profile hiện tại | Accepted | `KEEP` |
| Argon2id C: profile mạnh hơn đã được duyệt | Accepted stronger | `KEEP` hoặc kế hoạch migration riêng |
| Argon2id D: tham số nằm ngoài phạm vi đã đánh giá | Unknown/untrusted | `REVIEW_POLICY` hoặc `UNSAFE_TO_VERIFY` |
| MD5/SHA-1 thuần | Deprecated password storage | Chỉ lộ trình legacy chặt chẽ hoặc reset |

Đừng đánh giá một bộ tham số bằng một phép `m_old < m_new || t_old < t_new` đơn giản: chi phí memory/time có thể đánh đổi; một tham số tăng nhưng tham số khác giảm không có thứ tự tổng quát rõ ràng.

## 7. Bcrypt, scrypt và PBKDF2: kiểm tra nâng cấp khác nhau ra sao?

### 7.1. Bcrypt

Một chuỗi bcrypt phổ biến lưu prefix/version, cost, salt và digest. Chi phí bcrypt thường được biểu diễn dưới dạng số mũ của lượng công việc. Có thể đánh giá sơ bộ rằng **cost thấp hơn mức được phê duyệt** là ứng viên nâng cấp.

Nhưng cần kiểm tra thêm:

- Prefix/version và thư viện lịch sử thực sự đã tạo record.
- Quy tắc byte encoding và giới hạn hiệu lực khoảng **72 byte** ở nhiều triển khai.
- Có wrapper pre-hash/HMAC hoặc biến đổi password trước bcrypt không.
- Thư viện mới **từ chối** hay **truncate** password vượt 72 byte.
- Nâng cấp sang Argon2id có phù hợp hạ tầng/tuân thủ không.

**Không “nâng cost” bằng cách thay hai chữ số trong chuỗi bcrypt.** Digest vẫn là kết quả cũ. Sau verify thành công, cần tạo **hash mới** bằng password vừa nhập theo policy mới.

### 7.2. Scrypt

Scrypt dùng các tham số `N`, `r`, `p`. Một record có `N` thấp và dữ liệu khác phù hợp có thể là ứng viên nâng cấp. Nhưng chi phí của scrypt phụ thuộc **phối hợp các tham số**; thay riêng `p` hoặc `r` không tự chứng minh policy mạnh hơn trên mọi khía cạnh.

Ngoài ra phải giữ `salt`, `dklen` và encoding, vì nhiều API cấp thấp chỉ trả raw derived key, không tự đóng gói thành một encoded hash.

```text
Legacy scrypt record:
  scheme, N, r, p, salt, dklen, digest

Verify:
  scrypt(input_password_bytes, salt, N, r, p, dklen)
  compare_digest(derived, stored_digest)

Upgrade after MATCH:
  Argon2id hoặc scrypt policy mới
  SALT MỚI, metadata mới
```

Không nhận `N/r/p` vô giới hạn từ record chưa được kiểm tra: giá trị bất thường có thể gây hết RAM, CPU hoặc bị thư viện từ chối. Điều này cũng áp dụng cho hash lưu trong DB vì DB có thể bị hỏng hoặc bị sửa trái phép.

### 7.3. PBKDF2-HMAC

Khi đánh giá PBKDF2, cần xét **PRF** (ví dụ HMAC-SHA-256), **iterations**, độ dài salt, digest và yêu cầu tuân thủ. `PBKDF2-HMAC-SHA256` không phải SHA-256 thuần: số vòng tạo work factor, nhưng số vòng được dùng nhiều năm trước có thể không còn đủ theo policy.

```text
Legacy PBKDF2:
  prf = sha256
  iterations = c_old
  salt = S_old
  digest = D_old

Sau MATCH:
  sinh salt mới S_new
  tạo password hash với KDF và policy hiện tại
  cập nhật có điều kiện
```

Không thể thay `iterations=c_old` thành `c_new` trong metadata và giữ nguyên `D_old`. Để có digest mới phải **dẫn xuất lại từ mật khẩu bản rõ vừa được xác minh**.

### 7.4. Bảng quyết định tóm tắt

| Loại record | Tín hiệu cần nâng cấp | Điều kiện bắt buộc trước khi ghi mới |
| --- | --- | --- |
| Argon2id profile cũ thấp | `m/t/p` hoặc format không đạt policy đã đánh giá | `MATCH`, KDF mới, salt mới, CAS |
| Bcrypt cost thấp | Cost dưới policy, hoặc tổ chức chuyển sang Argon2id | Legacy verify đúng byte/scheme, sau đó CAS |
| Scrypt profile cũ | `N/r/p/dklen` không còn thuộc accepted profile | Verify bằng metadata cũ; tạo format mới đủ metadata |
| PBKDF2 profile cũ | Iterations/PRF/cost không đạt policy | Verify bằng PRF/salt/iterations cũ; rehash bằng policy mới |
| MD5/SHA-1/SHA-256 thuần | Không phù hợp password storage | Quy trình legacy được đánh giá hoặc reset; không tạo record mới |
| Không có hash (SSO/passkey only) | Không thuộc bài toán rehash password | Dùng cơ chế xác thực tương ứng, không tạo hash giả |

## 8. Rehash-on-login: thao tác an toàn từ đầu đến cuối

**Thời điểm hợp lý nhất để nâng cấp hash là sau khi người dùng vừa chứng minh đúng mật khẩu hiện tại**, vì database không lưu plaintext và bản thân hash một chiều không thể “đổi tham số” mà không có password gốc.

### 8.1. Chuỗi bước

1. Nhận login request qua TLS; giới hạn kích thước body và password.
2. Áp dụng rate limit, backoff và hạn mức KDF concurrency.
3. Đọc account cùng encoded hash, scheme, input profile và `credential_version` từ DB.
4. Kiểm tra format/scheme/cost theo allowlist để không kích hoạt KDF nguy hiểm.
5. **Verify** mật khẩu vừa nhập bằng thuật toán, salt và cost của hash cũ.
6. Chỉ khi kết quả **`MATCH`**, tiếp tục account policy, MFA và đánh giá nâng cấp.
7. Nếu policy quyết định `UPGRADE_ON_MATCH`, tạo hash mới từ **mật khẩu vừa nhập**, salt mới và tham số hiện hành.
8. Ghi hash bằng **compare-and-swap** nếu bản ghi/version chưa thay đổi.
9. Nếu có conflict hoặc lỗi commit, xử lý theo trạng thái xác thực và phiên; không ghi đè bằng kết quả cũ.
10. Chỉ cấp session theo chính sách; không coi “hash đã cập nhật” là điều kiện đủ để đăng nhập.

### 8.2. Vì sao rehash cần chạy sau MATCH?

```python
# SAI: không thể nâng cấp bằng cách băm lại chuỗi hash cũ.
replacement = CURRENT_HASHER.hash(old_encoded_hash)

# SAI: chưa xác minh password nhưng đã ghi credential mới.
replacement = CURRENT_HASHER.hash(unverified_login_password)

# ĐÚNG về nguyên lý: chỉ tạo từ password vừa verify đúng.
if verification.status is VerificationStatus.MATCH:
    replacement = CURRENT_HASHER.hash(verified_login_password)
    # Còn cần CAS, rate limit và session policy.
```

**Rehash** giữ nguyên bí mật mật khẩu người dùng về mặt ngữ nghĩa nhưng thay đổi **salt, thuật toán/cost và encoded representation**. **Đổi mật khẩu** lại là thao tác người dùng chọn một bí mật mới. Nếu mật khẩu cũ đã bị lộ, chỉ rehash không làm chuỗi đã lộ trở lại bí mật; cần yêu cầu thay mật khẩu khi rủi ro chính sách đòi hỏi.

### 8.3. Rehash và bước MFA

Đăng nhập với mật khẩu đúng nhưng chưa qua MFA có thể cần một **trạng thái xác thực hạn chế**. Một số hệ thống thực hiện rehash ngay sau password MATCH, số khác đợi tới khi hoàn tất điều kiện xác thực; cả hai cần chính sách rõ về **quyền ghi credential** và tài nguyên KDF.

Trong mọi trường hợp, **không** cấp phiên đầy đủ chỉ vì password verifier trả MATCH hoặc vì rehash thành công. Người dùng còn có thể bị khóa, chưa kích hoạt hoặc phải hoàn tất bước xác thực khác.

## 9. Compare-and-swap: tránh ghi đè mật khẩu vừa đổi

Race condition điển hình:

```text
Login A                               Change/Reset B
-------                               --------------
Đọc version=8, hash=H_old
Verify password cũ -> MATCH
Đang tính hash mới H_upgraded
                                      Đổi mật khẩu mới H_changed
                                      DB version thành 9
Login A ghi H_upgraded không điều kiện
                                      -> mật khẩu mới bị ghi đè!
```

Khi login A đã verify `H_old`, điều đó **không có nghĩa** nó được phép thay record bất kể DB đang lưu gì. **CAS** là ranh giới bảo vệ.

### 9.1. SQL minh họa

```sql
-- Pseudocode gần với PostgreSQL, tham số phải được bind.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

Nếu trả đúng **một hàng**, bản ghi đã được thay trong transaction đang xử lý. Nếu trả **0 hàng**, có thể mật khẩu đã được đổi/reset hoặc một request khác đã rehash. **Không bỏ điều kiện version để thử lại cho thành công**.

Việc so `password_hash = :expected_old_hash` phải dùng so sánh **chính xác byte/ký tự**, tránh collation text không phân biệt hoa/thường khiến encoded Base64 bị coi tương đương sai. `credential_version` cung cấp một ranh giới xung đột rõ ràng.

### 9.2. Khi CAS conflict

Ứng dụng cần đọc lại trạng thái và đánh giá:

- Nếu một lần **rehash khác** đã hoàn tất với cùng credential, có thể không cần lặp rehash.
- Nếu credential đã **đổi hoặc reset**, chứng cứ password cũ của request A có thể đã hết hiệu lực; không mặc định cấp session từ trạng thái cũ.
- Nếu tài khoản bị vô hiệu hóa, MFA/session policy thay đổi hoặc credential bị revoke, xử lý theo chính sách hiện tại.
- Nếu DB timeout quanh `COMMIT`, outcome có thể **không rõ**; không tuyên bố cập nhật thành công hoặc retry thao tác mù quáng.

Để giải quyết trạng thái commit không rõ, có thể dùng `operation_id` hoặc cơ chế đối soát theo version/update event có kiểm soát. Tính idempotent trong phản hồi **không đồng nghĩa cho phép chạy lại side effect thay mật khẩu**.

### 9.3. Mẫu repository/service

```text
credential = repository.load(account_id)
if credential is unavailable:
    return AUTHENTICATION_UNAVAILABLE

verify_result = verifier.for_scheme(credential.scheme).verify(
    user_password,
    credential.encoded_hash,
    credential.input_profile
)

if verify_result == MISMATCH:
    return INVALID_CREDENTIALS
if verify_result != MATCH:
    return AUTHENTICATION_UNAVAILABLE

perform_required_account_and_mfa_checks()
upgrade = policy.assess(credential)

if upgrade == UPGRADE_ON_MATCH:
    new_hash = current_hasher.hash_new(user_password)
    result = repository.compare_and_swap(
        account_id,
        expected_version=credential.version,
        expected_hash=credential.encoded_hash,
        new_hash=new_hash,
        new_scheme="argon2id"
    )
    if result == CONFLICT:
        return RECHECK_CREDENTIAL_AND_SESSION_POLICY
    if result == UNKNOWN_COMMIT:
        return RESOLVE_OUTCOME_BEFORE_CLAIMING_SUCCESS

return SESSION_DECISION_UNDER_POLICY
```

Đây là pseudocode, không phải endpoint runnable. Trong production, khi rehash lỗi do thiếu tài nguyên mà **password verify đã thành công**, tổ chức phải có chính sách rõ việc chặn đăng nhập hay cho phép tiếp tục với credential cũ còn hợp lệ. Không được âm thầm cấp quyền khi **credential vừa thay đổi** hoặc khi **xác minh ban đầu thất bại**.

## 10. Khi nào không nên rehash tự động?

### 10.1. Bản ghi không thể verify an toàn

Nếu hash bị hỏng, scheme không được hỗ trợ hoặc tham số metadata yêu cầu tài nguyên vượt ngân sách, không chạy KDF vô hạn để “thử”. Cần **phân loại dữ liệu lỗi** và đưa người dùng qua recovery/reset theo chính sách.

### 10.2. Hash đã mạnh hơn target hiện tại

Một hash Argon2id đã được duyệt có thể dùng memory/time cost cao hơn profile mà một thư viện mới mặc định chọn. `check_needs_rehash` báo “khác” nhưng việc đổi ngay có thể là **hạ cấp**. Đánh giá bằng profile/policy allowlist; không chỉ Boolean.

### 10.3. Chính sách đã thay đổi cách xử lý mật khẩu

Nếu hệ thống cũ hash raw UTF-8, bản mới muốn áp dụng NFC, hai dãy byte có thể khác nhau dù nhìn giống. Rehash tự động với quy tắc mới từ mật khẩu vừa nhập có thể được cân nhắc **chỉ trong một migration đã thiết kế**, có input profile version và kế hoạch rollback. Không tự sửa mọi record chỉ vì thay Unicode helper.

### 10.4. Mật khẩu bị phát hiện đã lộ hoặc quá yếu

Nếu mật khẩu cũ có trong corpus breached-password đáng tin cậy, tăng work factor không giải quyết việc đối thủ **đã biết chính chuỗi đó**. Cần chính sách **đổi sang mật khẩu mới**, không chỉ rehash giữ nguyên password.

### 10.5. Không biết mật khẩu gốc

Đối với account chưa đăng nhập, database chỉ chứa hash. Bạn **không thể tính** hash mới từ hash cũ như thể có mật khẩu bản rõ. Có thể đánh dấu record cần nâng cấp để xử lý khi đăng nhập hoặc buộc reset cho trường hợp nguy cơ cao; không giải ngược được password.

## 11. Parameter upgrade ở đăng ký, đổi mật khẩu và reset

| Luồng | Có password bản rõ đáng tin để hash mới không? | Quyết định chính |
| --- | --- | --- |
| **Đăng ký** | Có mật khẩu mới sau khi qua policy | Tạo trực tiếp bằng policy mới, không cần rehash |
| **Đăng nhập** | Có sau khi verify `MATCH` | Assess -> rehash-on-login/CAS nếu hợp lệ |
| **Đổi mật khẩu** | Có mật khẩu mới; current password phải được xác minh/reauth theo policy | Hash mật khẩu mới với policy mới, CAS |
| **Đặt lại mật khẩu** | Có mật khẩu mới sau khi reset token được chứng minh hợp lệ | Hash mới, token one-time, transaction nguyên tử |
| **Initial credential / invitation** | Có mật khẩu mới do người dùng chọn khi hoàn tất onboarding | Hash policy hiện tại, tiêu thụ token/cấp quyền có kiểm soát |
| **Quét database offline** | **Không có password bản rõ** | Chỉ thống kê scheme/cost và đánh dấu; không tạo hash mới |

### 11.1. Không áp đặt min-length mới trước verify legacy

Một người dùng có mật khẩu cũ 10 ký tự hợp lệ theo policy cũ, trong khi policy mới yêu cầu độ dài lớn hơn. Nếu login từ chối **ngay** vì password nhập ngắn, người dùng không còn cơ hội verify để chuyển đổi. Nên:

- Kiểm tra **giới hạn kỹ thuật** để ngăn request quá lớn.
- Verify credential hiện có bằng scheme/input profile cũ được phê duyệt.
- Sau MATCH, áp dụng chính sách nâng cấp hoặc yêu cầu người dùng **đặt mật khẩu mới** nếu độ dài/độ an toàn không đạt.

### 11.2. Reset token không phải password hash

Token reset ngẫu nhiên 256 bit có thể được lưu dạng digest/HMAC để lookup, không cần xử lý như password do con người chọn. Nếu người dùng đổi mật khẩu qua reset, phải **kiểm tra token đúng purpose/TTL/one-time** và cập nhật hash mới **trong cùng transaction** với consume token; không coi việc nâng parameter là một cách thay thế xác minh token.

## 12. Unicode, bcrypt 72 byte và metadata input profile

KDF xử lý byte đầu vào, còn form login thường nhận Unicode string. Một ký tự có thể có dạng dựng sẵn hoặc tổ hợp:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

Nếu phiên bản cũ không normalize và phiên bản mới tự dùng NFC, việc verify/rehash có thể thay đổi ý nghĩa của password. Nên dùng một **input profile có phiên bản** được quản lý riêng và không tự thử nhiều biến thể mã hóa/truncation.

### 12.1. Bcrypt và byte truncation

Nhiều triển khai bcrypt lịch sử chỉ xử lý hiệu lực khoảng **72 byte** mật khẩu; một số bỏ phần sau, một số phiên bản hiện đại có thể từ chối đầu vào quá dài. Đặc biệt với tiếng Việt/emoji, **72 byte khác 72 ký tự**.

Một bản ghi bcrypt legacy có thể đã kiểm tra **chỉ tiền tố 72 byte**; không có cách lấy từ hash cũ những byte hậu tố đã bị bỏ. Khi di trú sang Argon2id, tổ chức nên xem xét yêu cầu người dùng chọn một **mật khẩu mới được kiểm tra toàn bộ byte**, nhất là khi có nguy cơ hiểu nhầm tính đồng nhất mật khẩu.

### 12.2. Không trim/lowercase/cắt ngắn để “tối ưu”

```python
# KHÔNG làm các phép biến đổi ngầm lên password.
password = password.strip()
password = password.lower()
password = password.encode("utf-8")[:72]
```

Những biến đổi này có thể hợp nhất các bí mật khác nhau. Nếu cần normalization theo tiêu chuẩn sản phẩm, phải mô tả rõ, áp dụng nhất quán ở tạo và verify, đồng thời quản lý phiên bản cho các bản ghi legacy.

## 13. Parameter upgrades và rủi ro DoS

Nâng chi phí Argon2id/scrypt giúp tăng gánh nặng cho **người đoán ngoại tuyến**, nhưng cũng làm login/signup/reset của máy chủ tốn RAM/CPU hơn.

### 13.1. Ngân sách bộ nhớ

Giả sử một policy Argon2id mới có `memory_cost=65536 KiB`, tức khoảng **64 MiB** bộ nhớ theo tham số cho mỗi phép KDF. Nếu đồng thời chạy 20 phép verify hoặc hash:

\[
20\times 64\,\text{MiB}=1280\,\text{MiB}\approx1.25\,\text{GiB}.
\]

Chưa kể runtime, buffers, DB/HTTP, thread và các phần khác. Ví dụ chỉ để minh họa ngân sách, **không phải thông số chuẩn bắt buộc**.

### 13.2. Hai chiều kiểm soát tham số

- **Sàn policy cho hash mới:** không tạo record mới với cost thấp hơn mức đã được phê duyệt.
- **Trần an toàn cho verify:** không để một hash có `m/t/p` cực lớn ép server cấp phát vượt ngân sách.

Điều này tạo ra một bài toán tinh tế: có thể tồn tại hash **mạnh hơn target nhưng quá đắt để verify một cách an toàn** trong hạ tầng mới. Không nên âm thầm chạy bằng mọi giá, cũng không được kết luận password sai; cần quy trình review/recovery hoặc thay đổi hạ tầng có kiểm soát.

### 13.3. Admission control và backoff

- Giới hạn request và password size trước Unicode normalization/KDF.
- Rate limiting theo account/actor/source; phát hiện password spraying/credential stuffing.
- Backoff có trần, không dùng `sleep()` giữ worker HTTP.
- Dùng semaphore/admission control cho số KDF đồng thời, tách hashing mới và verify nếu cần.
- Có timeout, circuit breaker phù hợp và metric OOM/latency.
- Không hạ work factor hoặc fallback SHA-256 thuần chỉ vì quá tải.

Thời gian verify chậm hơn sau nâng cấp không phải bằng chứng chính sách hiệu quả hay không. Cần so cả **mức độ giảm rủi ro ngoại tuyến** và **khả năng vận hành online**.

## 14. Rollout một chính sách nâng cấp tham số

### 14.1. Giai đoạn 1: đo hiện trạng

Kiểm kê tỉ lệ record theo thuật toán, policy, cost, format, input profile; đo latency p50/p95/p99, RAM peak, CPU, tỉ lệ mismatch và KDF errors. Không cần đọc mật khẩu bản rõ để lập thống kê.

### 14.2. Giai đoạn 2: chốt cấu hình mục tiêu

Benchmark các profile trên phần cứng, runtime và mức concurrency thực. Đặt **minimum accepted profile**, danh sách **legacy verifiable** và **maximum safe verification budget** rõ ràng. Không sao chép thông số của một môi trường khác mà không đo.

### 14.3. Giai đoạn 3: mở rộng khả năng verify trước

Trong hệ thống nhiều instance, triển khai khả năng **đọc/verify hash format và cost mới** trước khi bắt đầu tạo hash mới. Nếu một instance cũ chưa hiểu định dạng mới, request login qua load balancer có thể thất bại.

```text
Phase A: tất cả instance biết verify format mới
Phase B: bật new-hash writer cho một nhóm nhỏ
Phase C: mở rộng ghi mới và rehash-on-login có giới hạn
Phase D: đo lỗi, latency, CAS conflicts và legacy share
Phase E: lên kế hoạch kết thúc verifier legacy
```

Đây là chiến lược **expand-then-migrate**. Cần thiết kế **rollback**: code cũ quay lại phải vẫn có khả năng đọc các hash vừa được tạo, hoặc rollback phải nằm trong phạm vi đã được thẩm định.

### 14.4. Giai đoạn 4: rehash có giới hạn

Không nhất thiết cho mọi lần login đúng chạy **cả verify cũ lẫn hash mới** đồng thời trong một đợt traffic lớn. Có thể:

- Dùng admission budget riêng cho rehash để không làm nghẽn login.
- Chạy rehash theo chính sách rủi ro/kênh xử lý đã phê duyệt.
- Theo dõi tỉ lệ thành công và conflict của CAS.
- Nếu phải trì hoãn việc ghi mới, **không đưa mật khẩu bản rõ vào queue bền vững** hoặc event bus để xử lý sau.
- Với account lâu không đăng nhập, cân nhắc reset khi cần thiết; không có password bản rõ để batch rehash.

### 14.5. Giai đoạn 5: theo dõi và loại bỏ nhánh cũ

Đặt mục tiêu giảm tỉ lệ record còn ở scheme/cost cũ, rà soát tỷ lệ account không thể nâng cấp, xử lý reset có bằng chứng độc lập và kế hoạch hết hạn cho verifier legacy. Không coi “đã cập nhật thư viện” đồng nghĩa “database đã hết hash cũ”.

## 15. Metrics, logging và đánh giá rủi ro

### 15.1. Các chỉ số nên theo dõi

| Metric hoặc sự kiện | Ý nghĩa |
| --- | --- |
| `credential_scheme_distribution` | Tỉ lệ Argon2id/bcrypt/scrypt/PBKDF2 và legacy theo chính sách |
| `credential_profile_distribution` | Tỉ lệ cost profiles được lưu |
| `rehash_needed_rate` | Bao nhiêu lượt xác thực đúng còn cần upgrade |
| `rehash_success_rate` | Tiến độ migration |
| `rehash_cas_conflict_rate` | Xung đột do đổi/reset/rehash đồng thời |
| `rehash_resource_error_rate` | RAM/CPU/capacity không đáp ứng policy mới |
| `verify_latency_bucket` | p50/p95/p99 dưới cost cũ và mới |
| `unsafe_record_count` | Bản ghi scheme/cost/format không thể verify an toàn |
| `legacy_reset_required_count` | Account phải chuyển qua recovery do không thể migrate |

Đừng dùng **email, username, password, encoded hash, salt, token, pepper** làm nhãn metric. Những dữ liệu này có thể tạo rò rỉ bí mật, xâm phạm quyền riêng tư hoặc cardinality quá lớn.

### 15.2. Log an toàn

```json
{
  "event": "password_hash_upgrade",
  "outcome": "CAS_CONFLICT",
  "from_scheme": "bcrypt",
  "target_scheme": "argon2id",
  "policy_id": "example-profile-v2",
  "reason_code": "CREDENTIAL_VERSION_CHANGED",
  "correlation_id": "example-request-123",
  "latency_bucket": "250-500ms"
}
```

Đây là **dữ liệu giả**. Không ghi mật khẩu người dùng vừa nhập hoặc encoded hash để “so sánh xem rehash có đúng không”. Một bộ phận observability cần quyền truy cập riêng và chính sách retention phù hợp.

### 15.3. Phân biệt sự cố hash DB bị lộ với chi phí tham số cũ

Nếu kẻ tấn công đã lấy bản sao database hash trước khi upgrade, các hash cũ trong bản sao **vẫn có thể bị dò ngoại tuyến**. Chỉ tăng cost trong database hiện tại không thu hồi được bản sao đã mất. Có thể phải **bắt buộc đổi mật khẩu**, thu hồi session và thông báo theo phạm vi sự cố. Rehash-on-login không phải một phản ứng sự cố đầy đủ.

## 16. Những lỗi triển khai phổ biến

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Thấy `check_needs_rehash=True` là rehash ngay mọi record | Có thể hạ cấp profile mạnh hơn hoặc sai policy | Policy allowlist và quyết định `UPGRADE_ON_MATCH` |
| Chưa verify đã hash password người dùng nhập rồi ghi DB | Chiếm quyền/đổi credential không có bằng chứng | Chỉ nâng sau `MATCH` |
| Băm lại chuỗi hash cũ | Không còn là hash của password gốc | Rehash từ password vừa verify |
| Sửa `m/t/p` trong PHC string | Digest không tương thích metadata | Tạo hash mới với salt mới |
| Đổi salt nhưng giữ digest cũ | Verify thất bại | Salt/digest được sinh thành một record mới |
| Chỉ so `m_old < m_new` | Bỏ qua time/parallelism và profile tương đương | Đánh giá profile phối hợp đã phê duyệt |
| Chạy `verify` trên `m` cực lớn trong DB | DoS do metadata sai/bị sửa | Giới hạn cost trước KDF |
| Rehash không CAS | Ghi đè mật khẩu vừa đổi/reset | `credential_version`, old hash và transaction |
| Hash mới dùng Unicode profile khác mà không quản lý version | Login legacy thất bại hoặc đổi nghĩa password | Input profile và migration rõ |
| Bcrypt cũ bị truncate, bản mới thay behavior mù quáng | Sai nghĩa mật khẩu dài | Hiểu legacy version, recovery/change |
| Không giới hạn KDF concurrency khi tăng cost | RAM/CPU cạn, auth outage | Benchmark, admission/semaphore và rollout |
| Rehash bất đồng bộ bằng cách lưu plaintext password vào queue | Tạo kho bí mật dễ bị lộ | Rehash trong phạm vi request an toàn hoặc không lưu plaintext |
| Bắt mọi lỗi KDF thành `MISMATCH` | Lockout sai và che sự cố | Error taxonomy, fail closed |
| Xóa verifier cũ ngay khi bật hash mới | Account cũ không login được | Expand-then-migrate, kế hoạch reset |
| Rollback code không đọc được PHC/cost mới | Outage sau deployment | Kiểm thử rollback và khả năng đọc trước |
| Cho rằng đổi hash loại bỏ nguy cơ breach cũ | Bản sao hash bị đánh cắp vẫn tồn tại | Incident response, reset/MFA/session revocation |

## 17. Kiểm thử đánh giá hash cần nâng cấp

Một bộ test đúng không chỉ kiểm tra hàm Boolean; phải kiểm tra **kết quả policy, đường verify, tác dụng phụ DB và lỗi hạ tầng**.

### 17.1. Ma trận tình huống

| Test | Kết quả mong đợi |
| --- | --- |
| Hash Argon2id theo current profile | Verify MATCH; không cần rehash |
| Hash Argon2id profile cũ thấp đã duyệt | Verify MATCH; `UPGRADE_ON_MATCH` |
| Hash Argon2id profile đã duyệt mạnh hơn target | Không tự hạ cấp; `KEEP` hoặc review |
| Hash có tham số khác target nhưng chưa được phân loại | `REVIEW_POLICY`, không tự ghi |
| Hash bị cắt/malformed | `INVALID_HASH`, không chạy migration mù quáng |
| `m/t/p` quá giới hạn | `UNSAFE_TO_VERIFY` trước KDF |
| Password không khớp | `MISMATCH`, không tạo/rewrite hash |
| Password đúng, rehash tạo hash khác | Salt mới, PHC có profile mới và verify vẫn MATCH |
| Bcrypt cost cũ | Legacy verifier đúng format; sau MATCH chuyển scheme bằng CAS |
| Scrypt record cũ | Verify đúng `N/r/p/salt/dklen` rồi mới nâng |
| PBKDF2 cũ | Verify đúng PRF/iterations/salt, không sửa digest cũ |
| Legacy MD5/unknown scheme | Lộ trình legacy được phê duyệt hoặc reset; không tạo MD5 mới |
| KDF OOM khi verify | `VERIFY_ERROR`, không quy là password sai |
| KDF OOM khi tạo hash nâng cấp | Không ghi credential yếu, xử lý failure policy |
| Hai login cùng rehash | Tối đa một CAS cập nhật từ cùng version, không lost update |
| Password change/reset song song với rehash | CAS conflict; password mới không bị ghi đè |
| Timeout quanh DB commit | Đối soát, không tuyên bố kết quả chưa xác nhận |
| Rollback deployment | Instance cũ vẫn hiểu record mới hoặc rollback bị chặn |
| Input Unicode raw/NFC | Verify theo profile cũ; không tự đổi profile |
| Login rate limit/KDF concurrency | Hạn mức được giữ trong đợt migrate |
| Log/traces/metrics | Không chứa password, encoded hash hoặc token |

### 17.2. Unit test cho `check_needs_rehash`

```python
def test_argon2id_upgrade_signal() -> None:
    password = "test-only-independent-passphrase"

    older = OLDER_EXAMPLE_HASHER.hash(password)
    current = CURRENT_HASHER.hash(password)

    assert verify_and_check_upgrade(password, older).status is (
        VerificationStatus.MATCH
    )
    assert verify_and_check_upgrade(password, older).differs_from_target

    assert verify_and_check_upgrade(password, current).status is (
        VerificationStatus.MATCH
    )
    assert not verify_and_check_upgrade(
        password, current
    ).differs_from_target

    assert verify_and_check_upgrade(
        "wrong", older
    ).status is VerificationStatus.MISMATCH
```

Không dùng mật khẩu hoặc encoded hash production làm fixture. Test này chỉ xác nhận **tín hiệu khác cấu hình**; cần test riêng policy có quyết định `KEEP` cho profile mạnh hơn mục tiêu.

### 17.3. Integration test cho CAS

```text
GIVEN account A version = 5, hash = H_old
AND login request L đã verify password P -> MATCH
AND L quyết định tạo H_new bằng policy mới

WHEN cùng lúc password change C commit trước, đưa version = 6
THEN CAS của L theo version = 5 trả zero rows
AND H_changed của C không bị H_new ghi đè
AND L phải đánh giá lại credential/session theo policy

GIVEN hai login cùng verify H_old
WHEN cả hai cố CAS H_old -> hash mới
THEN chỉ một request được thay từ cùng version
AND phiên bản cuối tăng theo đúng số lần cập nhật thành công
```

Dùng fake clock và test double cho retry/DB failure; integration test trên database thử nghiệm với transaction thật. Không cần gây OOM thực tế trên production để kiểm tra xử lý lỗi cấp phát.

## 18. Bài tập tình huống có phân tích

### Tình huống A: hash mạnh hơn lại bị “nâng cấp”

Một account có Argon2id memory cost cao hơn cấu hình hiện tại. `check_needs_rehash` trả `True` vì tham số khác; service hash lại ngay theo cấu hình thấp hơn.

**Phân tích:** Đây có thể là **downgrade**. `needs_rehash` của thư viện là tín hiệu khác target; dùng policy allowlist để giữ profile mạnh hơn hoặc yêu cầu review, không băm lại chỉ vì khác.

### Tình huống B: thay `m/t` ngay trong database

Nhóm vận hành muốn nâng các record Argon2id cũ bằng cách tìm `m=32768,t=2` rồi thay thành `m=65536,t=3` trong tất cả PHC string.

**Phân tích:** Metadata sẽ mô tả sai digest vốn đã tính theo cost cũ. Verifier không tự tính lại hash; phải tạo hash mới từ **password vừa xác minh đúng**, với salt mới và CAS.

### Tình huống C: nâng chi phí và gây OOM

Sản phẩm tăng memory cost cho hash mới nhưng không điều chỉnh giới hạn số request đồng thời. Trong giờ cao điểm, login và rehash-on-login cùng chạy khiến RAM cạn.

**Phân tích:** Nâng cost phải đi kèm benchmark, admission/concurrency, bảo vệ limiter và triển khai theo giai đoạn. Không fallback SHA-256 hoặc tự giảm cost cho một số request.

### Tình huống D: rehash đè mật khẩu vừa reset

Login A verify hash cũ thành công rồi chuẩn bị hash mới. Cùng lúc B hoàn tất reset mật khẩu. A cập nhật không có điều kiện version và vô tình đưa mật khẩu cũ trở lại.

**Phân tích:** Đây là lỗi mất cập nhật. Dùng CAS theo `credential_version` và old hash; khi conflict, không retry bỏ điều kiện và không mặc định cấp session từ credential cũ.

### Tình huống E: PBKDF2 vẫn verify được

Một account dùng PBKDF2-HMAC với số vòng quá thấp so với chính sách mới. Nhóm cho rằng vì thư viện vẫn verify thành công nên không cần thay.

**Phân tích:** Verify thành công chỉ nói password khớp; **không** chứng minh cost còn phù hợp. Đánh giá record theo profile hiện hành rồi rehash sau MATCH hoặc yêu cầu reset nếu cần.

### Tình huống F: một tài khoản không đăng nhập suốt ba năm

Database chỉ có hash bcrypt cũ, người dùng chưa đăng nhập lại; nhóm muốn chạy batch chuyển tất cả sang Argon2id.

**Phân tích:** Không có mật khẩu bản rõ để tạo Argon2id hash mới. Chỉ có thể **đánh dấu cần nâng cấp**, chờ xác thực thành công hoặc yêu cầu reset an toàn. Không băm lại chuỗi bcrypt cũ.

### Tình huống G: hồ sơ Unicode không nhất quán

Ứng dụng cũ dùng raw UTF-8, bản mới dùng NFC. Ngay sau khi verify password cũ, code tự tạo hash NFC nhưng không lưu input profile.

**Phân tích:** Những chuỗi Unicode có biểu diễn tổ hợp có thể đổi byte. Cần thiết kế migration profile/version trước, xác định chính xác input được verify và cách xử lý account khi rollback.

### Tình huống H: account bị khóa do lỗi hash

Database có PHC string bị cắt vì schema quá ngắn. Verifier ném exception; service coi đó là mismatch và tăng số lần nhập sai đến khi account bị backoff dài.

**Phân tích:** Hash malformed là **lỗi dữ liệu/operational failure**. Fail closed, không tăng bộ đếm mật khẩu sai, cảnh báo và cho người dùng recovery theo chính sách.

## 19. Checklist triển khai “kiểm tra hash cần nâng cấp”

- [ ] Có **chính sách hashing có phiên bản**: scheme mới, cost profile, input profile, danh sách legacy verify được phép.
- [ ] Bản ghi lưu đủ **algorithm/version/salt/cost/digest**, không bị cắt trong DB/ORM.
- [ ] Phân biệt **hash hợp lệ để verify** với **hash còn đáp ứng yêu cầu bảo vệ**.
- [ ] Dùng `check_needs_rehash` như **tín hiệu khác cấu hình**, không tự xem mọi khác biệt là yếu hơn.
- [ ] Có `KEEP`, `UPGRADE_ON_MATCH`, `REVIEW_POLICY`, `UNSAFE_TO_VERIFY` và hướng recovery/reset rõ.
- [ ] Đánh giá phối hợp `m/t/p` của Argon2id, `N/r/p` của scrypt, bcrypt cost và PRF/iterations của PBKDF2 theo profile đã duyệt.
- [ ] Không tự tạo hash mới bằng MD5/SHA-1/SHA-256 thuần, kể cả khi legacy verifier còn tồn tại.
- [ ] **Verify trước**, rehash chỉ từ **mật khẩu vừa MATCH**; không hash lại encoded hash cũ.
- [ ] Rehash tạo **salt mới**, giữ metadata format được hỗ trợ, không sửa `m/t/p` hoặc digest bằng text manipulation.
- [ ] Dùng **CAS/credential_version** và transaction để không ghi đè đổi/reset mật khẩu đồng thời.
- [ ] Khi CAS conflict/commit unknown, kiểm tra lại credential và session policy, không tự retry bỏ điều kiện.
- [ ] Kiểm tra PHC format, scheme allowlist và **cost trần an toàn** trước khi thực thi KDF.
- [ ] Có giới hạn password/request size, rate limiting, backoff, KDF concurrency và ngân sách RAM phù hợp.
- [ ] Không áp min-length policy mới để chặn verify account legacy trước khi người dùng có đường nâng cấp.
- [ ] Quản lý Unicode normalization/profile và bcrypt 72-byte legacy có chủ đích, không truncate/trim âm thầm.
- [ ] Password bị lộ hoặc quá yếu có chính sách **đổi password**, không chỉ rehash.
- [ ] Rollout theo **expand-then-migrate**, kiểm thử khả năng đọc hash mới trước khi bật đường ghi mới.
- [ ] Theo dõi tỷ lệ legacy, rehash success/conflict, latency/OOM và lỗi dữ liệu bằng metrics an toàn.
- [ ] Không log password, encoded hash, pepper, token, raw request body hoặc SQL parameters nhạy cảm.
- [ ] Có test wrong password, invalid hash, profile stronger/unknown, metadata DoS, concurrency/race, Unicode, rollback và incident response.

**Kết luận:** **Kiểm tra hash cần nâng cấp** là quá trình so sánh bản ghi password hash với **chính sách bảo mật và khả năng vận hành hiện hành**, không chỉ là gọi một hàm Boolean. Hãy dùng metadata để xác định bản ghi có thể verify và có thực sự thấp hơn profile được duyệt hay không; sau **MATCH**, tạo hash mới với **mật khẩu người dùng vừa nhập, salt mới, thuật toán và cost phù hợp**, rồi cập nhật bằng CAS để tránh ghi đè. Khi kết hợp quy trình này với Argon2id/scrypt/bcrypt/PBKDF2, giới hạn tài nguyên, MFA, rate limiting và xử lý lỗi đúng nghĩa, hệ thống có thể **nâng dần khả năng chống dò đoán ngoại tuyến** mà vẫn duy trì luồng đăng nhập an toàn cho các tài khoản cũ.
