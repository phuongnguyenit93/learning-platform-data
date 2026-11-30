# Phân biệt sai mật khẩu và lỗi hệ thống

Một yêu cầu đăng nhập thất bại **không nhất thiết có nghĩa người dùng nhập sai mật khẩu**. Mật khẩu có thể không khớp với hash đã lưu, nhưng hệ thống cũng có thể không đọc được cơ sở dữ liệu, gặp một hash hỏng, không hỗ trợ định dạng cũ, hết bộ nhớ khi chạy Argon2id hoặc bị lỗi trong quá trình xác minh. Những tình huống này cần cách xử lý, giám sát và khôi phục **khác nhau**.

Bài **“Phân biệt sai mật khẩu và lỗi hệ thống”** thuộc chương **Xác minh mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là xây dựng ranh giới rõ giữa **kết quả xác minh mật khẩu**, **lỗi vận hành của thành phần xác thực** và **phản hồi công khai an toàn**. Nội dung áp dụng cho hệ thống lưu hash bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và chi phí phù hợp, đồng thời bao quát nâng cấp hash và bảo vệ luồng đăng nhập trước dò đoán trực tuyến/ngoại tuyến.

> **Nguyên tắc quan trọng nhất:** Phân biệt nguyên nhân **bên trong hệ thống** để hành động chính xác, nhưng **không tiết lộ thông tin nhạy cảm** về tài khoản, thuật toán, hash hoặc hạ tầng cho người gửi yêu cầu. Nếu không thể xác minh đáng tin cậy, phải **không cấp phiên đăng nhập** (*fail closed*).

## 1. Xác minh mật khẩu thực sự làm gì?

Khi đăng ký, ứng dụng tạo một bản ghi password hashing từ **mật khẩu**, **salt ngẫu nhiên riêng** và **tham số chi phí**. Khi đăng nhập, ứng dụng nhận mật khẩu vừa nhập, đọc bản ghi tương ứng và dùng thuật toán **đã được ghi trong bản hash** để xác minh.

```text
ĐĂNG KÝ / ĐỔI MẬT KHẨU
  password -> password KDF với salt mới và cost hiện hành
           -> lưu thuật toán | tham số | salt | hash

ĐĂNG NHẬP
  nhập login + password
          |
          v
  kiểm soát tải và lấy bản ghi hash
          |
          v
  verify(password, encoded_hash đã lưu)
          |
          +-- MATCH ---------> tiếp tục chính sách tài khoản / MFA
          |
          +-- MISMATCH ------> từ chối: thông tin xác thực không hợp lệ
          |
          +-- VERIFY ERROR --> từ chối: lỗi xác minh cần xử lý vận hành
```

**Không** gọi `hash(password)` với salt mới rồi đem chuỗi hash mới so trực tiếp với chuỗi cũ: với salt mới, hai chuỗi thường khác ngay cả khi mật khẩu đúng. Dùng hàm `verify` của thư viện hoặc quy trình xác minh đã được kiểm chứng với đúng **salt/tham số/thuật toán** đã lưu.

Password hashing khác **mã hóa thông thường**: hệ thống không giải mã hash thành mật khẩu để so. Nếu có bản sao database hash bị lộ, đối thủ vẫn có thể thử mật khẩu **ngoại tuyến**; rate limiting của API không ngăn được việc tính thử trên máy của họ. Vì thế cần Argon2id/scrypt hoặc KDF được phê duyệt, salt riêng, work factor và kế hoạch rehash; còn ở luồng đăng nhập phải quản lý đúng **kết quả** và **lỗi**.

## 2. Ba lớp trạng thái không được nhập làm một

Nên thiết kế API nội bộ với ba nhóm ý nghĩa tách biệt:

1. **Kết quả kiểm tra bí mật:** mật khẩu khớp hash hay không khớp, trên một bản ghi hợp lệ và có thể xác minh.
2. **Khả năng thực hiện phép kiểm tra:** thành phần lưu trữ, dữ liệu định dạng, thư viện KDF và tài nguyên có hoạt động bình thường hay không.
3. **Quyết định xác thực cuối cùng:** sau khi mật khẩu đúng, tài khoản có được phép đăng nhập không, đã qua MFA chưa, phiên có được cấp hay không.

**Mật khẩu đúng** chỉ là một điều kiện để cấp phiên; chưa có nghĩa tài khoản đang hoạt động, vượt qua MFA hoặc đạt kiểm soát rủi ro. Ngược lại, **không đọc được hash** không chứng minh mật khẩu sai.

### 2.1. Bảng phân loại kết quả ở phía máy chủ

| Tình huống | Ý nghĩa nội bộ nên ghi nhận | Có được suy ra mật khẩu sai? | Hướng xử lý |
| --- | --- | --- | --- |
| Tài khoản tồn tại, hash hợp lệ, `verify` báo không khớp | `PASSWORD_MISMATCH` | **Có**, theo bản ghi được xác minh | Từ chối, áp dụng kiểm soát chống dò đoán; không rehash |
| Không tìm thấy tài khoản | `ACCOUNT_NOT_FOUND` | **Không**: không có bản ghi để kiểm tra | Từ chối thông tin đăng nhập; tránh lộ tồn tại tài khoản |
| Hash có cú pháp sai, bị cắt hoặc hỏng | `HASH_INVALID` | **Không** | Từ chối, mở cảnh báo dữ liệu/di trú; không âm thầm reset hash |
| Thuật toán/phiên bản không được cho phép | `SCHEME_UNSUPPORTED` | **Không** | Từ chối, kiểm tra chính sách migration hoặc yêu cầu reset an toàn |
| Thư viện KDF không thực hiện verify được | `VERIFY_EXECUTION_ERROR` | **Không** | Từ chối, ghi mã lỗi an toàn và điều tra |
| Không đọc được DB, timeout hoặc mất kết nối | `CREDENTIAL_STORE_UNAVAILABLE` | **Không** | Từ chối, retry có kiểm soát ở tầng phù hợp và xử lý sự cố |
| Hết RAM/CPU, worker quá tải hoặc giới hạn tài nguyên | `AUTH_CAPACITY_ERROR` | **Không** | Không cấp phiên; giới hạn đồng thời, bảo vệ dịch vụ |
| Tài khoản bị vô hiệu/khóa theo chính sách | `ACCOUNT_NOT_ELIGIBLE` | **Không đồng nghĩa** sai mật khẩu | Áp dụng chính sách tài khoản và phản hồi phù hợp |
| Mật khẩu đúng, cần MFA hoặc thử thách khác | `ADDITIONAL_AUTH_REQUIRED` | **Không** | Chưa cấp phiên hoàn chỉnh; tiếp tục bước xác thực |
| Mật khẩu đúng và mọi điều kiện được đáp ứng | `AUTH_SUCCESS` | Không | Cấp phiên theo chính sách; cân nhắc rehash hash cũ |

**Không dùng một biến Boolean duy nhất `login_ok` để đại diện cho mọi bước.** Một hàm chỉ trả `False` khi gặp bất cứ lỗi nào khiến hệ thống không phân biệt được tấn công dò mật khẩu với việc DB ngừng hoạt động; vận hành có thể khóa tài khoản sai, chậm phát hiện lỗi hoặc khôi phục không đúng.

## 3. Mục tiêu đối lập: phân biệt nội bộ, phản hồi bên ngoài nhất quán

Kẻ tấn công không nên biết một tài khoản tồn tại, đang dùng bcrypt hay Argon2id, có hash hỏng hay đang bị kiểm tra MFA thông qua thông báo của endpoint trước khi có đủ bằng chứng xác thực.

Một mẫu phản hồi cho **username không tồn tại** và **mật khẩu không khớp**:

```text
HTTP 401 Unauthorized
{
  "code": "INVALID_CREDENTIALS",
  "message": "Thông tin đăng nhập không hợp lệ."
}
```

Không nên trả:

```text
"Email không tồn tại trong hệ thống."
"Tài khoản này dùng bcrypt cũ."
"Mật khẩu đúng nhưng hash bị lỗi."
"Mật khẩu sai của người dùng alice@example.com."
```

Ở **hệ thống ghi nhận sự kiện nội bộ**, vẫn phải lưu loại lỗi chính xác, ví dụ `PASSWORD_MISMATCH`, `ACCOUNT_NOT_FOUND`, `HASH_INVALID` hoặc `DB_TIMEOUT`, với quyền truy cập và hạn chế dữ liệu phù hợp. **Thông báo công khai chung không có nghĩa phải giấu nguyên nhân với bộ phận vận hành.**

### 3.1. Có nên trả HTTP 503 khi DB bị lỗi?

Trong nhiều hệ thống, tình trạng hạ tầng xác thực thực sự không khả dụng nên được phản ánh bằng **HTTP 503 Service Unavailable** (hoặc một mã 5xx phù hợp) kèm thông điệp chung như “Tạm thời không thể xử lý đăng nhập, vui lòng thử lại sau”. Điều này giúp client không hiểu nhầm thành “mật khẩu chắc chắn sai”, tránh tạo vòng lặp người dùng đổi mật khẩu không cần thiết và hỗ trợ giám sát sự cố.

Tuy nhiên cần xem xét **khả năng liệt kê tài khoản**. Nếu chỉ một tài khoản có hash hỏng và endpoint trả 503 cho tài khoản đó nhưng 401 cho tên không tồn tại, khác biệt này có thể làm lộ sự tồn tại của tài khoản. Vì vậy thiết kế cần đồng thời:

- Giữ phản hồi và mã lỗi **giống nhau** đối với username không tồn tại và password mismatch thông thường.
- Không đưa lý do nội bộ, định danh hash, tên thuật toán hoặc trạng thái tài khoản cụ thể vào thông điệp 5xx.
- Đánh giá trường hợp lỗi dữ liệu **chỉ xảy ra trên một tài khoản**: phản hồi có thể cần được chuẩn hóa hoặc đưa qua luồng khôi phục không tiết lộ tồn tại tài khoản; phân loại **nội bộ** vẫn là lỗi dữ liệu, không được sửa thành mismatch.
- Với **sự cố hệ thống diện rộng**, có thể dùng thông báo dịch vụ tạm gián đoạn nhất quán, chỉ dẫn thử lại có kiểm soát và quan sát ở cấp dịch vụ.

Không có một bảng mã HTTP duy nhất giải quyết mọi hệ thống; nguyên tắc bất biến là **không cấp phiên khi không verify được**, **không lộ dữ liệu nhạy cảm** và **không làm mất tín hiệu lỗi nội bộ**.

### 3.2. Phân biệt các phản hồi thường dùng

| Kết quả ở tầng API | Ví dụ phản hồi công khai | Ghi chú |
| --- | --- | --- |
| Không có account hoặc password mismatch | `401` + `INVALID_CREDENTIALS` | Cùng thông điệp, giới hạn thông tin trả ra |
| Request bị hạn chế theo chính sách chống lạm dụng | `429` + thông điệp thử lại chung khi phù hợp | Thiết kế limiter tránh làm lộ account qua ngưỡng khác nhau |
| Không thể phục vụ do hạ tầng xác thực | `503` + `AUTH_TEMPORARILY_UNAVAILABLE` | Không có chi tiết lỗi DB/host; tránh tạo khác biệt riêng theo account |
| Password đúng nhưng cần MFA | Chuyển sang trạng thái/challenge an toàn | Chưa được cấp phiên đầy đủ; không công khai trước khi xác minh yếu tố đầu tiên |
| Xác thực hoàn tất | Cấp phiên/tokens theo quy trình | Chỉ sau tất cả điều kiện và kiểm tra trạng thái tài khoản |

Không cần trả thông báo “Tài khoản bị khóa” trong lần nhập username bất kỳ nếu thông tin đó làm lộ tài khoản. Có thể dùng kênh thông báo, luồng khôi phục hoặc giao diện dành cho chủ tài khoản theo mô hình bảo mật sản phẩm.

## 4. Lỗi xác minh ở các thuật toán password hashing

Việc phân loại lỗi phải dựa trên **hành vi API thật** chứ không dựa vào suy đoán như “hàm trả `False` thì chắc chắn mật khẩu sai”.

| Thuật toán/thư viện | Khi mật khẩu không khớp | Lỗi cần phân biệt |
| --- | --- | --- |
| **Argon2id / `argon2-cffi`** | `PasswordHasher.verify` thường ném `VerifyMismatchError` | `InvalidHashError` cho hash không hợp lệ; `VerificationError` hoặc lỗi tài nguyên cho tình huống xác minh khác |
| **bcrypt / các thư viện checkpw** | API `checkpw` thường trả `False` | Hash malformed, kiểu đầu vào sai, lỗi thư viện/khả năng cấp phát; chi tiết tùy phiên bản |
| **scrypt / `hashlib.scrypt`** | Hàm trả **byte**; ứng dụng dẫn xuất với salt/tham số đã lưu và so sánh | Tham số sai, giới hạn bộ nhớ, lỗi dữ liệu, thiếu salt hoặc hash đã encode sai |
| **PBKDF2 / `hashlib.pbkdf2_hmac`** | Hàm trả byte; ứng dụng so sánh digest theo cơ chế phù hợp | PRF không hỗ trợ, số vòng lặp/đầu vào sai, record thiếu metadata hoặc lỗi tài nguyên |

Với scrypt/PBKDF2 dùng API cấp thấp, nếu một phép dẫn xuất **không chạy được**, đó là **lỗi xác minh** chứ không phải password mismatch. Chỉ khi đã dẫn xuất thành công với cấu hình hợp lệ và so sánh digest không trùng mới kết luận mật khẩu không khớp bản ghi.

### 4.1. Dùng API so sánh đúng

Khi thư viện cung cấp `verify(encoded_hash, password)`, nên dùng trực tiếp API ấy. Với API KDF trả byte, sau khi kiểm tra độ dài và định dạng, dùng API phù hợp như `hmac.compare_digest(candidate, expected)`. Nó giúp tránh những sai khác thời gian không cần thiết của phép so sánh tự viết.

**Không**:

- So sánh hash mới được tạo bằng salt mới với hash cũ.
- Kết luận digest không trùng khi thực ra lỗi decode salt hoặc nhầm encoding mật khẩu.
- Bắt `Exception` rồi trả `False` ở tầng thư viện, khiến tất cả lỗi biến mất khỏi giám sát.
- Thử MD5 hoặc một thuật toán yếu làm “phương án dự phòng” khi Argon2id bị lỗi.

## 5. Ví dụ Python: phân loại lỗi Argon2id rõ ràng

Ví dụ sử dụng thư viện `argon2-cffi` (`python -m pip install argon2-cffi`). Chúng ta tách **kết quả xác minh mật khẩu** khỏi **lỗi định dạng** và **lỗi thực thi**. Đây là ví dụ về tầng adapter; chưa phải HTTP endpoint và chưa xử lý DB/rate limiting.

```python
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class PasswordCheck(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    VERIFY_FAILURE = auto()


# Cấu hình chỉ minh họa; benchmark trên môi trường triển khai thật.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB, tức 64 MiB mỗi phép băm
    parallelism=1,
    salt_len=16,
)


def check_argon2id(password: str, stored_hash: str) -> PasswordCheck:
    if not isinstance(stored_hash, str) or len(stored_hash) > 512:
        return PasswordCheck.INVALID_HASH

    # Đây chỉ là phép nhận diện sơ bộ. Production cần chính sách
    # allowlist phiên bản/tham số, bảo vệ tính toàn vẹn record và
    # giới hạn tài nguyên TRƯỚC khi chạy KDF nặng.
    if not stored_hash.startswith("$argon2id$"):
        return PasswordCheck.INVALID_HASH

    try:
        # API đọc salt và tham số gắn với stored_hash.
        hasher.verify(stored_hash, password)
        return PasswordCheck.MATCH
    except VerifyMismatchError:
        # Chỉ có lỗi này cho thấy password không khớp một hash hợp lệ
        # theo phân loại lỗi của thư viện.
        return PasswordCheck.MISMATCH
    except InvalidHashError:
        return PasswordCheck.INVALID_HASH
    except VerificationError:
        # Bao gồm lỗi xác minh khác ngoài mismatch, cần quan sát nội bộ.
        return PasswordCheck.VERIFY_FAILURE
    except (MemoryError, OSError):
        return PasswordCheck.VERIFY_FAILURE


def demo() -> None:
    fake_password = "sample-only-do-not-use-for-real-accounts"
    stored = hasher.hash(fake_password)  # salt mới sinh bởi thư viện

    assert check_argon2id(fake_password, stored) is PasswordCheck.MATCH
    assert check_argon2id("wrong-password", stored) is PasswordCheck.MISMATCH
    assert check_argon2id(fake_password, "not-a-phc-string") is (
        PasswordCheck.INVALID_HASH
    )


# Chỉ chạy demo trong môi trường thử nghiệm với tài nguyên phù hợp.
```

**Điểm quan trọng:** `VerifyMismatchError` kế thừa từ `VerificationError` trong các phiên bản phổ biến của `argon2-cffi`. Vì vậy nhánh bắt **mismatch phải đứng trước** nhánh `VerificationError`; nếu đảo thứ tự, mật khẩu sai có thể bị phân loại thành lỗi thực thi. Tương tự, chú ý quan hệ kế thừa của các ngoại lệ khi nâng cấp thư viện và kiểm thử trên phiên bản được pin.

Ví dụ cố ý từ chối format khác Argon2id; các hệ thống đang di trú bcrypt/scrypt/PBKDF2 cần một tầng dispatch chỉ cho phép **những format đã được phê duyệt** và sử dụng **đúng verifier** tương ứng. Không nên tự viết parser PHC đầy đủ chỉ vì cần đọc metadata, hoặc xem phép `startswith` là đủ để bảo đảm an toàn trước cost cực lớn.

**Ngoại lệ không lường trước** (ví dụ bug lập trình) phải được bắt ở **ranh giới request/service** nhằm không cấp phiên và đánh dấu lỗi nội bộ; không được tự động rơi sang nhánh “mật khẩu sai”. Tránh log biến cục bộ chứa `password` hoặc `stored_hash` khi báo lỗi.

### 5.1. Vì sao code chỉ trả trạng thái thay vì trả chi tiết exception?

Đối tượng exception có thể chứa thông tin từ thư viện, dữ liệu đầu vào hoặc chi tiết máy chủ. Truyền nguyên exception lên tầng HTTP hoặc công cụ telemetry khiến ứng dụng dễ vô tình lộ hash, tài khoản hoặc đường dẫn cấu hình. Tầng adapter chỉ nên xuất **mã trạng thái có kiểm soát**, còn sự kiện chẩn đoán được ghi trong phạm vi vận hành an toàn.

Ví dụ phân tách trách nhiệm:

```text
check_argon2id:
  MATCH / MISMATCH / INVALID_HASH / VERIFY_FAILURE
         |
         v
authentication service:
  xác định tài khoản, limiter, chính sách, MFA, session
         |
         v
HTTP handler:
  ánh xạ kết quả sang phản hồi công khai không tiết lộ chi tiết
         |
         v
monitoring:
  event_code + correlation_id + metrics; không lấy mật khẩu/hash
```

## 6. Tầng dịch vụ: không nhầm không có tài khoản với password mismatch

Không tồn tại account là **kết quả tra cứu**, không phải một phép verify báo mật khẩu sai. Nhìn từ giao diện người dùng, hai tình huống thường phải có **cùng phản hồi**; nhìn từ vận hành, chúng là hai sự kiện riêng.

Một mô hình luồng logic:

```python
from enum import Enum, auto


class AuthDecision(Enum):
    SUCCESS_READY = auto()     # chỉ khi còn đủ các điều kiện khác
    INVALID_CREDENTIALS = auto()
    TEMPORARILY_UNAVAILABLE = auto()
    FURTHER_AUTH_REQUIRED = auto()
    RATE_LIMITED = auto()


def decide_after_password_check(check: PasswordCheck) -> AuthDecision:
    if check is PasswordCheck.MATCH:
        # Còn phải kiểm tra trạng thái tài khoản và MFA ở tầng cao hơn.
        return AuthDecision.SUCCESS_READY
    if check is PasswordCheck.MISMATCH:
        return AuthDecision.INVALID_CREDENTIALS
    # INVALID_HASH và VERIFY_FAILURE KHÔNG phải mismatch.
    return AuthDecision.TEMPORARILY_UNAVAILABLE
```

Đây là mô hình minh họa ánh xạ trạng thái, **không thể gọi nó để cấp phiên trực tiếp**. Tầng dịch vụ hoàn chỉnh phải tra DB, nhận biết account không tồn tại, xử lý trạng thái account, các bước MFA, kiểm tra số lần thử, giới hạn tài nguyên và phát hành token an toàn. Đặc biệt, cách trả lỗi từ account-specific hash hỏng phải được đánh giá với nguy cơ **liệt kê tài khoản** như đã nêu ở mục 3.

### 6.1. Pseudocode điều phối đăng nhập

```text
function authenticate(login, password):
    validate_request_shape_and_size()

    if rate_limit_exceeded(login, request_context):
        return RATE_LIMITED

    try:
        record = credentials_repository.find(login)
    except database_unavailable_or_timeout:
        internal_event("CREDENTIAL_STORE_UNAVAILABLE")
        return TEMPORARILY_UNAVAILABLE

    if record is None:
        # Nếu cần cân bằng thời gian, có thể dùng một phép verify giả
        # được kiểm soát chặt tài nguyên; tuyệt đối không xác thực.
        internal_event("ACCOUNT_NOT_FOUND")
        return INVALID_CREDENTIALS

    if record.hash_scheme not in APPROVED_SCHEMES:
        internal_event("SCHEME_UNSUPPORTED")
        return TEMPORARILY_UNAVAILABLE

    check = verify_using_exact_scheme(
        record.hash_scheme, record.encoded_hash, password
    )

    if check == MISMATCH:
        internal_event("PASSWORD_MISMATCH")
        return INVALID_CREDENTIALS

    if check in {INVALID_HASH, VERIFY_FAILURE}:
        internal_event(safe_code_for(check))
        return TEMPORARILY_UNAVAILABLE

    if not account_is_eligible(record):
        internal_event("ACCOUNT_NOT_ELIGIBLE")
        return policy_denial_without_enumeration()

    if requires_additional_factor(record):
        return FURTHER_AUTH_REQUIRED

    # Chỉ ở đây mật khẩu và các chính sách liên quan đã được kiểm tra.
    # Nếu có rehash, tránh race với lần đổi mật khẩu diễn ra đồng thời.
    maybe_rehash_after_success_with_conditional_update(record, password)
    verify_current_account_and_credential_version_if_needed()
    return issue_session_safely()
```

**Không dùng câu `except: return INVALID_CREDENTIALS` để che mọi lỗi.** Làm vậy biến DB outage, dữ liệu hỏng và lỗi KDF thành “người dùng nhập sai”, gây hậu quả khó tìm nguyên nhân, có thể kích hoạt khóa tài khoản không cần thiết và khiến cơ chế quan sát sự cố im lặng.

## 7. Những lỗi hệ thống thường bị hiểu sai là mật khẩu sai

### 7.1. Không kết nối được cơ sở dữ liệu

Nếu DB không đọc được record, **chưa có chứng cứ mật khẩu không khớp**. Trả kết quả xác thực thất bại một cách an toàn, nhưng phải báo trạng thái vận hành nội bộ `CREDENTIAL_STORE_UNAVAILABLE`. Có thể phản hồi dịch vụ tạm thời không khả dụng để người dùng không vô ích thử lại nhiều lần hoặc reset mật khẩu.

Retry ở tầng truy cập DB cần **giới hạn số lần, deadline, backoff phù hợp**; không tạo vòng lặp khiến tất cả request chiếm thêm worker. Không dùng cache hash đã lỗi thời một cách mù quáng để “cho đăng nhập” khi nguồn sự thật không truy cập được, vì account có thể đã đổi mật khẩu hoặc bị vô hiệu.

### 7.2. Bản ghi hash bị hỏng hoặc bị cắt

Ví dụ DB trước đây dùng `VARCHAR(60)` vừa đủ cho bcrypt, sau này ghi Argon2id PHC string dài hơn nhưng cột chưa được nâng cấp. Chuỗi bị cắt khiến thư viện từ chối format.

Đây là **lỗi dữ liệu/serialization**, không phải bằng chứng mật khẩu sai. Không sửa bằng cách đổi tiền tố hash, đoán salt hoặc tạo hash từ mật khẩu người dùng vừa nhập chưa được xác minh. Hãy xác định phạm vi bản ghi bị hỏng và dùng quy trình khôi phục tài khoản an toàn khi cần.

### 7.3. Hash dùng thuật toán hoặc tham số cũ

Đôi khi hệ thống có cả bcrypt, PBKDF2 và Argon2id. Không thể gọi `PasswordHasher.verify` của Argon2id cho mọi bản ghi rồi coi mọi ngoại lệ là sai mật khẩu.

Phải nhận diện format đáng tin cậy và dùng **đúng verifier legacy đã được phê duyệt**. Nếu định dạng quá yếu hoặc không còn được hỗ trợ, cần hướng người dùng qua **đặt lại mật khẩu** thay vì thử đoán công thức hoặc âm thầm fallback sang MD5.

### 7.4. KDF hết bộ nhớ hoặc timeout

Argon2id và scrypt có thể yêu cầu RAM đáng kể cho một phép băm; với nhiều request chạy cùng lúc, instance có thể OOM hoặc hàng đợi kéo dài. Khi `verify` không hoàn tất, **không được kết luận mismatch** và cũng **không cấp phiên**.

Cần giới hạn số công việc hashing chạy đồng thời, áp dụng rate limiting và admission control, đặt ngân sách tài nguyên, theo dõi độ trễ p95/p99 và lỗi RAM. Không tự động **giảm work factor** cho một nhóm người dùng khi server quá tải; việc ấy làm yếu hash mới và có thể tạo chính sách thiếu nhất quán.

### 7.5. Unicode hoặc encoding không nhất quán

Một mật khẩu chứa dấu tiếng Việt có thể được biểu diễn thành các dãy byte Unicode khác nhau nếu nhánh đăng ký và đăng nhập xử lý normalization không giống nhau. Tương tự, tự ý `strip()` dấu cách hoặc hạ chữ thường trong một nhánh có thể dẫn đến mismatch dù người dùng tin mình đã gõ đúng.

Trong trường hợp này, KDF có thể **thực sự báo mismatch trên các byte hiện tại**, nhưng nguyên nhân gốc là **lỗi chính sách biến đổi đầu vào**, không nên kết luận người dùng nhớ sai mật khẩu. Cần ghi nhận sự cố bằng kiểm thử và quan sát an toàn, không log mật khẩu bản rõ để “so sánh”.

## 8. Thời gian phản hồi và nguy cơ liệt kê tài khoản

Nếu account tồn tại, verify Argon2id có thể tốn một khoảng thời gian đáng kể; nếu account không tồn tại, DB trả về ngay. Kẻ tấn công có thể đo chênh lệch lặp lại để suy đoán account nào có thật, ngay cả khi nội dung thông báo giống nhau.

### 8.1. Phép verify giả cho account không tồn tại

Một biện pháp có thể cân nhắc là kiểm tra một **hash giả hợp lệ được chuẩn bị trước** bằng mật khẩu vừa nhập khi account không tồn tại, nhằm giảm chênh lệch thời gian. Hash giả không gắn với tài khoản thật và **không bao giờ được tạo thành phiên hợp lệ**, kể cả nếu kết quả verify bất ngờ khớp.

Tuy nhiên:

- Mỗi phép verify giả cũng sử dụng CPU/RAM, nên có thể trở thành công cụ **tấn công DoS** nếu không giới hạn request và concurrency.
- Chênh lệch thời gian còn đến từ truy vấn DB, cache, lock, network, chính sách tài khoản và các bước xử lý khác; một phép verify giả **không bảo đảm constant-time cho toàn endpoint**.
- Không tạo hash giả **mới** ở mỗi lần đăng nhập, vì khi đó có thể phải trả thêm chi phí hashing và làm độ trễ dao động; dùng phương án đã thiết kế và đo đạc phù hợp.
- Với tài khoản có hash malformed, không nên tạo những đường xử lý chỉ rõ “record tồn tại” qua thời gian hay mã phản hồi khác biệt.

**Không cần cố hứa rằng mọi request đăng nhập đều có thời gian bằng nhau đến từng microsecond.** Hãy đánh giá rủi ro quan sát được, giới hạn khả năng đo lặp của đối thủ, kiểm soát tải và giữ phản hồi công khai tối thiểu.

### 8.2. Không bật khóa tài khoản một cách mù quáng

Nếu hệ thống tăng bộ đếm `failed_password_attempts` sau **mọi** lỗi, thì DB timeout, hash hỏng hoặc OOM có thể bị ghi thành người dùng liên tục nhập sai mật khẩu. Điều này gây khóa tài khoản hàng loạt trong sự cố.

Chỉ cập nhật bộ đếm **thất bại xác thực do thông tin đầu vào** theo chính sách được thiết kế. Sự cố hạ tầng đi vào **bộ đếm lỗi vận hành** riêng. Quy tắc chống credential stuffing và rate limiting vẫn cần bao quát mọi request gây tải, nhưng không đồng nhất **tải đáng ngờ** với **một mật khẩu đã bị chứng minh sai**.

## 9. Ghi log, metric và cảnh báo: chi tiết đúng chỗ

Hệ thống cần đủ tín hiệu để phân biệt kẻ tấn công đang đoán mật khẩu với việc thư viện/DB bị lỗi, nhưng **không được ghi mật khẩu, encoded hash, salt kèm hash, pepper hoặc token** vào log hay tracing.

Một mẫu sự kiện an toàn ở phía server:

```json
{
  "event": "authentication_password_check",
  "outcome": "VERIFY_FAILURE",
  "component": "password_verifier",
  "reason_code": "KDF_EXECUTION_ERROR",
  "correlation_id": "request-example-73",
  "latency_ms": 248
}
```

Dữ liệu trên là **ví dụ giả**; không chứa email, username, mật khẩu hay chuỗi hash. Khi cần liên hệ sự kiện với tài khoản, nên dùng định danh nội bộ hạn chế quyền truy cập hoặc giá trị pseudonymous đã được thiết kế, tránh đưa dữ liệu nhận dạng trực tiếp vào hệ thống telemetry mở rộng.

### 9.1. Tách metric bảo mật và metric độ tin cậy

| Nhóm | Chỉ số | Hành động khả thi |
| --- | --- | --- |
| Bảo mật đăng nhập | Tỉ lệ `PASSWORD_MISMATCH`, `ACCOUNT_NOT_FOUND`, yêu cầu bị limiter chặn | Phát hiện dò đoán, credential stuffing, hoạt động bất thường |
| Chất lượng dữ liệu | `HASH_INVALID`, `SCHEME_UNSUPPORTED` theo format/phiên bản được phép | Tìm lỗi migration, cột bị cắt hoặc hash hỏng |
| Khả dụng | `CREDENTIAL_STORE_UNAVAILABLE`, `VERIFY_EXECUTION_ERROR`, timeout, OOM | Cảnh báo sự cố DB/KDF, giảm tải và khôi phục dịch vụ |
| Hiệu năng | Thời gian verify p50/p95/p99, số KDF đồng thời, RAM/CPU | Hiệu chỉnh work factor và ngân sách worker |
| Nâng cấp | Số bản ghi legacy, tỉ lệ rehash, lỗi CAS/ghi DB | Theo dõi tiến độ giảm nợ kỹ thuật và lỗi cạnh tranh |

Với nhãn metric, tránh dùng username/email làm label có **cardinality cực lớn** hoặc rò dữ liệu người dùng. Nên giới hạn label theo **mã lỗi cố định** và nhóm format được phép. Đối với mức lỗi bất thường, alert phải dẫn tới runbook: kiểm tra DB, version thư viện, giới hạn tài nguyên, schema và thời điểm thay đổi cấu hình.

### 9.2. Không log stack trace một cách thiếu kiểm soát

Trace có thể chứa tham số hàm, biến cục bộ, request body hoặc dữ liệu hash do cấu hình công cụ APM/debug. Ngay cả khi thông điệp log bạn viết không có mật khẩu, một plugin thu thập lỗi vẫn có thể ghi thêm chúng. Cần redaction ở **nguồn sinh dữ liệu**, tắt thu thập biến nhạy cảm, kiểm soát truy cập/retention và thử nghiệm định kỳ với dữ liệu giả.

## 10. Rehash và các lỗi xảy ra sau khi mật khẩu đúng

Khi mật khẩu đã được xác minh thành công, ứng dụng có thể phát hiện bản ghi đang dùng chi phí cũ. Ví dụ `argon2-cffi` cung cấp `check_needs_rehash(encoded_hash)`. Nếu cần, ứng dụng tạo hash mới bằng **mật khẩu vừa nhập đúng**, **salt mới** và chính sách hiện hành.

```text
verify bằng hash cũ --> MATCH
                         |
                         v
                    cần rehash?
                    /        \
                  không       có
                   |          |
               kiểm tra       hash(password) với salt mới
               MFA/policy        |
                   |          cập nhật DB có điều kiện
                   |             |
                   +-------------+
                         |
                    cấp phiên khi mọi điều kiện được đáp ứng
```

**Lỗi khi tạo hoặc ghi hash mới** là loại lỗi **sau khi mật khẩu đúng**, không phải `PASSWORD_MISMATCH`. Cách xử lý tùy kiến trúc:

- Nếu rehash là **cải tiến best-effort** và ứng dụng vẫn xác định chắc trạng thái tài khoản, phiên bản credential và chính sách đăng nhập còn hợp lệ, có thể ghi nhận lỗi nâng cấp và retry ở lần phù hợp; không được tuyên bố hash đã nâng cấp.
- Nếu lỗi làm hệ thống **không thể xác định credential hiện còn hợp lệ** (ví dụ mất kết nối DB trước khi kiểm tra trạng thái mới hoặc có tranh chấp với đổi mật khẩu), phải **không cấp phiên** cho tới khi làm rõ điều kiện xác thực.
- Khi ghi hash mới, dùng **compare-and-swap** đối chiếu bản ghi cũ. Nếu thao tác không cập nhật được vì tài khoản đã đổi mật khẩu ở luồng khác, không được tiếp tục dựa vào bản ghi cũ một cách mù quáng.
- Không tạo hash mới từ mật khẩu vừa nhập **nếu chưa verify thành công**; không thay metadata cost trong chuỗi cũ rồi giữ digest cũ.

Việc phân tách này giúp hệ thống tránh hiển thị “mật khẩu sai” sau khi người dùng nhập đúng nhưng rehash hoặc database update thất bại. Đồng thời phải đảm bảo **fail closed** khi điều kiện cấp phiên cuối cùng không còn chắc chắn.

## 11. Kiểm thử phân loại kết quả và lỗi

Một bộ test chỉ có “mật khẩu đúng/không đúng” chưa đủ. Cần **fault injection** để kiểm tra lỗi hệ thống không bị biến thành mật khẩu sai và không dẫn đến cấp session.

| Kịch bản thử nghiệm | Kết quả nội bộ mong đợi | Điều không được xảy ra |
| --- | --- | --- |
| Mật khẩu đúng, hash hợp lệ | `MATCH`, rồi kiểm tra MFA/trạng thái | Cấp phiên trước kiểm soát tài khoản |
| Mật khẩu sai, hash hợp lệ | `PASSWORD_MISMATCH` | Rehash hoặc cấp phiên |
| Username không tồn tại | `ACCOUNT_NOT_FOUND` | Trả thông tin “email này tồn tại/không tồn tại” không phù hợp |
| Cắt ngắn PHC string Argon2id | `HASH_INVALID` | Ghi là password mismatch rồi khóa tài khoản |
| Bản ghi bcrypt truyền vào Argon2id adapter | `SCHEME_UNSUPPORTED` hoặc lỗi format theo chính sách | Tự fallback sang hash nhanh |
| DB bị ngắt kết nối | `CREDENTIAL_STORE_UNAVAILABLE` | Cấp phiên từ dữ liệu không đáng tin hoặc tăng failed-password counter |
| KDF ném lỗi thực thi/không đủ RAM | `VERIFY_EXECUTION_ERROR` | Biến thành `MISMATCH` và che cảnh báo |
| Account không có MFA hoàn tất | `ADDITIONAL_AUTH_REQUIRED` | Cấp token phiên đầy đủ |
| Rehash thất bại sau verify đúng | Lỗi nâng cấp riêng, quyết định theo trạng thái tài khoản | Kết luận password sai hoặc ghi đè đổi mật khẩu |
| Nhiều request xếp hàng khi quá tải | `RATE_LIMITED` hoặc lỗi dung lượng thích hợp | Tạo vô hạn công việc hashing |

### 11.1. Kiểm thử adapter Argon2id với trạng thái rõ ràng

```python
def test_password_check_outcomes() -> None:
    pwd = "only-test-phrase"
    encoded = hasher.hash(pwd)

    assert check_argon2id(pwd, encoded) is PasswordCheck.MATCH
    assert check_argon2id("other-password", encoded) is PasswordCheck.MISMATCH
    assert check_argon2id(pwd, "broken") is PasswordCheck.INVALID_HASH

    # Để kiểm tra VERIFY_FAILURE, dùng test double/mock tạo
    # VerificationError hoặc MemoryError trong môi trường test.
    # Không cố gây OOM thực trên môi trường chạy ứng dụng.
```

Khi kiểm thử service, dùng mock repository để tạo timeout/DB unavailable; dùng test double của verifier để phát sinh lỗi KDF; xác nhận **không tạo session**, không đổi password hash và không tăng bộ đếm nhập sai khi gặp lỗi vận hành. Kiểm tra cả status HTTP và nội dung phản hồi với tài khoản tồn tại/không tồn tại.

### 11.2. Đánh giá side-channel ở tầng ứng dụng

Không chỉ kiểm tra message text. Hãy so sánh các luồng về:

- HTTP status, trường JSON, header, redirect và cách frontend phản hồi.
- Độ trễ phân phối theo nhiều lần đo (không dựa vào một con số đơn lẻ).
- Ngưỡng rate limit/account lock và các email thông báo phát sinh.
- Hành vi khi hash bị hỏng, account vô hiệu, database timeout.

Mục tiêu không phải làm mọi yêu cầu có thời gian tuyệt đối bằng nhau; mục tiêu là **giảm tín hiệu có thể khai thác để liệt kê tài khoản** đồng thời duy trì khả năng chẩn đoán lỗi vận hành.

## 12. Bài tập tình huống

### Tình huống A: `except Exception: return False`

Một hàm `verify_password` bắt tất cả ngoại lệ và trả `False`. Khi database bị lỗi, ứng dụng hiển thị “Mật khẩu không đúng” và tăng số lần đăng nhập sai.

**Phân tích:** Đây là lỗi thiết kế. Database failure không chứng minh mật khẩu sai. Tầng repository cần trả lỗi vận hành riêng; tầng dịch vụ không cấp phiên, ghi metric/alert và đưa ra phản hồi công khai phù hợp, không tự khóa tài khoản do sự cố.

### Tình huống B: một account có PHC string bị cắt

Ứng dụng vừa nâng cấp từ bcrypt sang Argon2id nhưng chưa đổi cột `VARCHAR(60)`. Một account mới có encoded hash thiếu phần cuối. Máy chủ trả “mật khẩu sai” mỗi lần người dùng thử.

**Phân tích:** Hash hỏng là sự cố dữ liệu, phải phân loại `HASH_INVALID`, điều tra schema/ORM và xử lý khôi phục an toàn. Không có cách sửa bằng việc ghép bừa salt/digest; cũng không được hash lại password chưa xác minh để ghi đè.

### Tình huống C: thư viện báo lỗi bộ nhớ

Một lượng lớn request sai mật khẩu khiến Argon2id dùng hết RAM và verify không hoàn tất. Hệ thống ghi nhận tất cả là mismatch và khóa hàng loạt tài khoản.

**Phân tích:** Sai. Đây là `AUTH_CAPACITY_ERROR` hoặc `VERIFY_EXECUTION_ERROR`, chưa có phép so sánh hợp lệ. Cần rate limit, giới hạn hashing concurrency, admission control, theo dõi memory/queue, và không cập nhật failed-password counter như thể đã kiểm chứng mật khẩu sai.

### Tình huống D: 503 chỉ cho username tồn tại

Đối thủ thử nhiều username. Với tên không tồn tại nhận 401; với account có hash hỏng nhận 503. Không có thông điệp cụ thể nhưng đối thủ nhận ra sự khác biệt.

**Phân tích:** Khác biệt mã HTTP vẫn có thể tiết lộ sự tồn tại của account. Cần đánh giá và thống nhất hành vi ở các tình huống phù hợp, đưa sự cố vào giám sát nội bộ, không công khai lý do riêng theo tài khoản; đồng thời không làm mất phân loại lỗi phục vụ vận hành.

### Tình huống E: verify thành công nhưng rehash thất bại

Người dùng nhập mật khẩu đúng, sau đó hệ thống không thể ghi hash Argon2id mới vì database từ chối cập nhật có điều kiện.

**Phân tích:** Không thể kết luận password sai. Phải xác định nguyên nhân: chỉ lỗi nâng cấp best-effort hay account đã đổi mật khẩu/không còn hợp lệ? Nếu chưa bảo đảm trạng thái hiện tại, không cấp phiên. Nếu đã xác nhận mọi điều kiện khác, có thể trì hoãn nâng cấp theo thiết kế và ghi nhận lỗi riêng.

### Tình huống F: bcrypt record chuyển sang Argon2id

Một dịch vụ chuyển sang Argon2id và gọi duy nhất `PasswordHasher.verify` cho tất cả account. Bản ghi bcrypt cũ gây exception rồi bị tính là nhập mật khẩu sai.

**Phân tích:** Định dạng không được hỗ trợ bởi verifier đang chọn. Cần lớp dispatch theo định dạng được phép, xác minh bằng đúng thư viện bcrypt trong giai đoạn chuyển đổi, rồi rehash bằng Argon2id sau khi mật khẩu đúng. Định dạng legacy không còn được phép phải theo luồng reset thay vì fallback tùy tiện.

## 13. Checklist thiết kế xác minh mật khẩu

- [ ] Tách **mật khẩu không khớp**, **account không tồn tại**, **hash không hợp lệ**, **lỗi KDF/DB/tài nguyên** và **quyết định cấp phiên** thành trạng thái rõ ràng.
- [ ] Trong tầng adapter, chỉ kết luận mismatch khi verifier hoàn tất và trả kết quả không khớp theo hợp đồng API.
- [ ] Trả phản hồi công khai đủ chung để tránh liệt kê tài khoản; không tiết lộ thuật toán, hash, salt, tình trạng account hoặc lỗi backend.
- [ ] Lỗi hạ tầng được ghi metric/alert riêng; không cập nhật failed-password counter như một lần nhập sai đã xác minh.
- [ ] Khi không thể verify đáng tin cậy, **không cấp phiên**; không sử dụng fallback thuật toán yếu hoặc dữ liệu cache lỗi thời.
- [ ] Xác minh bằng API đúng thuật toán, với salt và tham số **đã lưu**; không hash lại bằng salt mới rồi so chuỗi.
- [ ] Chỉ hỗ trợ các scheme cũ trong allowlist có thời hạn; từ chối hash malformed và tham số chi phí gây quá tải.
- [ ] Giới hạn rate, concurrency, input size và áp dụng bảo vệ chống DoS khi KDF tốn RAM/CPU.
- [ ] Quan sát `VerifyMismatchError`, lỗi format và lỗi thực thi của `argon2-cffi` theo nhóm phù hợp; kiểm thử thứ tự bắt ngoại lệ.
- [ ] Bảo vệ khỏi side-channel qua message, HTTP status, độ trễ và hành vi của limiter; không hi sinh tín hiệu lỗi nội bộ.
- [ ] Chỉ rehash sau khi mật khẩu đúng, sinh salt mới và ghi DB có điều kiện; kiểm tra credential version trước khi cấp phiên nếu có race.
- [ ] MFA, trạng thái tài khoản và chính sách rủi ro phải được kiểm tra trước cấp phiên đầy đủ.
- [ ] Không ghi mật khẩu, hash, pepper, token hoặc request body nhạy cảm vào log/trace/error report.
- [ ] Có bài test đúng/sai, hash hỏng, DB down, KDF error, rate limit, MFA, rehash race và sự cố encoding/Unicode.

**Kết luận:** Trong xác minh mật khẩu, **“không đăng nhập được” là kết quả**, còn **“mật khẩu sai” chỉ là một trong nhiều nguyên nhân**. Thiết kế tốt phân biệt nguyên nhân bằng trạng thái và telemetry nội bộ, bảo vệ người dùng bằng thông điệp công khai tối thiểu, và luôn **fail closed** khi không thể thực hiện kiểm tra đáng tin cậy. Đó là lớp vận hành thiết yếu bên cạnh salt, Argon2id/scrypt/bcrypt/PBKDF2, work factor và chính sách nâng cấp hash để giảm rủi ro từ cả tấn công dò đoán lẫn sự cố hệ thống.
