# Test verify sai mật khẩu: kiểm thử negative path của password hashing

## 1. Vì sao phải kiểm thử trường hợp mật khẩu sai?

Một luồng đăng nhập an toàn không chỉ cần chứng minh **mật khẩu đúng thì đăng nhập được**. Hệ thống còn phải xử lý chính xác khi người dùng nhập sai, khi verifier bị hỏng, khi thuật toán không được hỗ trợ, khi pepper/KMS tạm thời không khả dụng hoặc khi nhiều request xảy ra đồng thời.

Nếu chỉ kiểm thử happy path, các lỗi nghiêm trọng có thể bị bỏ sót:

- Mật khẩu sai nhưng service vẫn cấp session;
- Mật khẩu sai làm hệ thống rehash hoặc ghi đè verifier;
- Một verifier hỏng bị coi như password mismatch, che giấu lỗi dữ liệu;
- Response khác nhau giúp attacker dò xem tài khoản có tồn tại;
- Input quá dài hoặc tham số KDF bất thường làm cạn CPU/RAM;
- Một nhánh fallback tự thử hash yếu hơn khi verifier mới lỗi;
- Log ghi lại password ứng viên hoặc encoded verifier;
- Request sai làm tăng sai credential epoch hoặc thay đổi password history.

Bài **“Test verify sai mật khẩu”** thuộc chương **Kiểm thử chức năng** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

> **Nguyên tắc:** Password mismatch là kết quả xác minh bình thường. Verifier lỗi, format không hỗ trợ hoặc dependency mật mã không khả dụng là lỗi vận hành/bảo toàn dữ liệu. Cả hai đều không được cấp quyền, nhưng phải được phân biệt nội bộ để hệ thống không âm thầm bỏ qua lỗi hoặc hạ chuẩn bảo mật.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng test case cho password mismatch trên Argon2id, bcrypt, scrypt và PBKDF2.
2. Phân biệt `MATCH`, `MISMATCH`, `INVALID_VERIFIER` và `ERROR/UNAVAILABLE`.
3. Xác minh password sai không cấp session, không rehash và không ghi đè credential.
4. Kiểm tra input Unicode, khoảng trắng, độ dài, encoding và các trường hợp biên.
5. Kiểm thử response chống account enumeration và xử lý timing đúng cách.
6. Kiểm tra rate limiting, lockout policy, KDF resource bounds và pepper/KMS outage.
7. Kiểm thử race giữa login, rehash, đổi/reset mật khẩu và cập nhật session.
8. Xây dựng unit, integration, API và security regression tests có thể lặp lại.

## 2. Định nghĩa đúng các kết quả verify

Trước khi viết test, cần có contract rõ ràng cho kết quả xác minh:

| Kết quả nội bộ | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **MATCH** | Candidate password khớp verifier hợp lệ | Tiếp tục kiểm tra MFA, account status, policy và cấp session nếu đủ điều kiện |
| **MISMATCH** | Verifier hợp lệ, candidate không khớp | Từ chối xác thực; không rehash hoặc thay current verifier |
| **INVALID_VERIFIER** | Chuỗi hash sai format, bị cắt, cost ngoài giới hạn hoặc metadata không hợp lệ | Fail closed, cảnh báo nội bộ, không fallback sang format khác |
| **UNSUPPORTED_FORMAT** | Service không có adapter được phê duyệt cho format đã lưu | Không cấp quyền; xử lý compatibility/recovery |
| **ERROR/UNAVAILABLE** | KMS, pepper, database, KDF dependency hoặc hạ tầng cần thiết gặp lỗi | Không cấp quyền; ghi nhận lỗi vận hành và retry theo policy phù hợp |

**Không gom tất cả thành `False` ở mọi tầng.** API công khai có thể trả thông điệp trung tính để không tiết lộ tài khoản, nhưng tầng xác minh và monitoring phải giữ được phân loại lỗi đủ chính xác.

### 2.1. Mismatch không có nghĩa verifier bị hỏng

Ví dụ một verifier Argon2id hợp lệ được tạo từ password `correct-password`. Nếu người dùng gửi `wrong-password`, thư viện phải trả kết quả mismatch. Không cần reset dữ liệu, không cần đổi format và không được kết luận DB corrupt.

Ngược lại, nếu chuỗi PHC thiếu salt, sai encoding hoặc có memory cost vượt giới hạn được cho phép, đó không phải là một lần nhập sai thông thường. Coi nó như mismatch sẽ che giấu lỗi dữ liệu và có thể làm hệ thống bỏ qua cảnh báo bảo mật.

### 2.2. Lỗi vận hành không được biến thành thành công

Nếu pepper key không truy cập được, database timeout hoặc thư viện KDF lỗi, hệ thống không thể chứng minh password đúng. Kết quả phải **fail closed**: không cấp session, không bỏ pepper, không thử thuật toán yếu hơn và không giả định candidate hợp lệ.

## 3. Luồng cần kiểm thử

Một luồng đăng nhập có thể gồm:

1. Parse identifier và password input;
2. Kiểm tra kích thước/encoding đầu vào;
3. Áp dụng rate limit và risk policy;
4. Tìm account và current verifier;
5. Parse format, thuật toán, salt, cost và key version;
6. Xác minh candidate bằng đúng adapter;
7. Nếu mismatch, ghi nhận attempt theo policy và trả kết quả từ chối;
8. Nếu match, mới xem xét rehash;
9. Kiểm tra account status, MFA và authorization policy;
10. Cấp session/token và ghi audit thành công.

```mermaid
flowchart TD
    A["Login request"] --> B["Validate size / encoding"]
    B --> C["Rate limit and risk checks"]
    C --> D["Load account + verifier"]
    D --> E["Parse allowlisted format and bounded KDF parameters"]
    E --> F["Verify candidate password"]
    F --> G{"Verification result"}
    G -- "MISMATCH" --> H["Record failed attempt; no session / no rehash"]
    G -- "INVALID / ERROR" --> I["Fail closed; internal alert and safe response"]
    G -- "MATCH" --> J["Account status and MFA policy"]
    J --> K{"Authorized?"}
    K -- "No" --> L["Deny; no session"]
    K -- "Yes" --> M["Optional rehash with CAS"]
    M --> N["Issue session and audit success"]
```

### 3.1. Điều kiện quan trọng của nhánh sai mật khẩu

Khi nhận `MISMATCH`, hệ thống có thể cập nhật **failed-attempt counter**, rate-limit bucket, security audit hoặc risk signal. Tuy nhiên, không được:

- Thay `encoded_verifier` bằng hash của password sai;
- Cập nhật `password_changed_at`;
- Tăng `credential_epoch` như thể người dùng đổi mật khẩu;
- Chạy `check_needs_rehash` rồi nâng cấp verifier;
- Ghi password sai vào password history;
- Tạo reset token hoặc session;
- Đánh dấu MFA hoàn tất.

Đây là điểm cần kiểm thử ở **database integration**, không chỉ assert HTTP status.

## 4. Test đơn vị với Argon2id

Argon2id là lựa chọn ưu tiên phổ biến cho password storage khi thư viện và môi trường hỗ trợ. Thư viện cần lưu encoded verifier chứa thông tin cần để verify, bao gồm variant, version, cost, salt và digest.

### 4.1. Ví dụ pytest

```python
import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


@pytest.fixture
def password_hasher():
    # Cost nhỏ hơn để test chạy nhanh; production phải benchmark riêng.
    return PasswordHasher(
        time_cost=2,
        memory_cost=19_456,
        parallelism=1,
    )


@pytest.fixture
def stored_verifier(password_hasher):
    return password_hasher.hash("correct horse battery staple")


def test_correct_password_matches(password_hasher, stored_verifier):
    assert password_hasher.verify(
        stored_verifier,
        "correct horse battery staple",
    )


def test_wrong_password_raises_mismatch(password_hasher, stored_verifier):
    with pytest.raises(VerifyMismatchError):
        password_hasher.verify(stored_verifier, "wrong password")


def test_wrong_password_does_not_change_stored_verifier(
    password_hasher,
    stored_verifier,
):
    before = stored_verifier
    with pytest.raises(VerifyMismatchError):
        password_hasher.verify(before, "another wrong password")
    assert stored_verifier == before
```

Đây là test minh họa dùng `argon2-cffi`. Cost được giảm để test suite không quá chậm; **không sao chép các thông số test thành production policy**. Trong test mismatch, `VerifyMismatchError` là kết quả dự kiến. Các exception khác của thư viện cần được xử lý ở nhánh lỗi verifier/vận hành theo version thư viện đang dùng.

### 4.2. Không tự so sánh digest của Argon2id

Không nên tự parse PHC, tự tính digest rồi dùng `==` để quyết định password đúng/sai. Hãy dùng API verify đã được thư viện kiểm chứng. API này xử lý đúng format, salt, parameters và phép so sánh nội bộ.

### 4.3. Kiểm thử exception order

Nếu `VerifyMismatchError` là subclass của nhóm exception verification rộng hơn trong version thư viện, phải bắt mismatch **trước** exception tổng quát:

```python
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)


def classify_argon2_verify(hasher, encoded_verifier, candidate):
    try:
        hasher.verify(encoded_verifier, candidate)
        return "MATCH"
    except VerifyMismatchError:
        return "MISMATCH"
    except InvalidHashError:
        return "INVALID_VERIFIER"
    except VerificationError:
        return "ERROR"
```

Tên exception và quan hệ kế thừa cần được xác nhận theo **version argon2-cffi đang pin**. Đoạn code là ví dụ về thứ tự phân loại; adapter production cần bao gồm đúng exception types và không bắt mọi exception rồi biến thành mismatch.

## 5. Kiểm thử bcrypt, scrypt và PBKDF2

Một hệ thống có thể còn verifier legacy trong quá trình migration. Mỗi adapter phải xác minh bằng đúng thuật toán, variant, encoding, salt và cost đã dùng lúc tạo.

### 5.1. Bảng kiểm thử theo thuật toán

| Thuật toán | Positive case | Negative case | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Argon2id** | Password đúng khớp PHC hợp lệ | Password sai trả mismatch | `m/t/p`, version, salt, encoded format và resource bounds |
| **bcrypt** | Password đúng khớp modular crypt string | Password sai trả mismatch | Prefix, cost, salt và behavior input dài 72 byte theo runtime legacy |
| **scrypt** | Password đúng khớp verifier đã lưu | Password sai trả mismatch | `N/r/p`, dkLen, salt, RAM/CPU bounds |
| **PBKDF2** | Password đúng khớp PRF/iterations đã lưu | Password sai trả mismatch | PRF, iterations, salt, dkLen và encoding |

### 5.2. Ví dụ test bcrypt

```python
import bcrypt
import pytest


@pytest.fixture
def bcrypt_verifier():
    return bcrypt.hashpw(
        b"correct-password",
        bcrypt.gensalt(rounds=12),
    )


def test_bcrypt_wrong_password_is_false(bcrypt_verifier):
    assert bcrypt.checkpw(b"wrong-password", bcrypt_verifier) is False


def test_bcrypt_correct_password_is_true(bcrypt_verifier):
    assert bcrypt.checkpw(b"correct-password", bcrypt_verifier) is True
```

Ví dụ dùng API `bcrypt.checkpw`. Nếu version thư viện có thể ném exception với input không hợp lệ hoặc input quá dài, test riêng nhánh đó. **Không tự cắt password xuống 72 byte** để biến test thành pass; hành vi legacy phải được xác định và xử lý qua migration/recovery.

### 5.3. Ví dụ PBKDF2 negative test

```python
import hashlib
import hmac


def derive_pbkdf2(password: bytes, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password,
        salt,
        iterations,
        dklen=32,
    )


def test_pbkdf2_wrong_password_mismatches():
    salt = b"test-salt-unique-to-this-fixture"
    expected = derive_pbkdf2(b"correct-password", salt, 200_000)
    actual = derive_pbkdf2(b"wrong-password", salt, 200_000)
    assert not hmac.compare_digest(actual, expected)
```

Test này minh họa primitive PBKDF2-HMAC-SHA-256 và constant-time digest comparison. Production cần lấy **iterations, PRF, salt và dkLen từ verifier metadata đã được xác thực**, không hard-code cost test cho mọi record.

### 5.4. Scrypt negative test

```python
import hashlib
import hmac


def derive_scrypt(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )


def test_scrypt_wrong_password_mismatches():
    salt = b"fixture-salt-not-for-production"
    expected = derive_scrypt(b"correct-password", salt)
    actual = derive_scrypt(b"wrong-password", salt)
    assert not hmac.compare_digest(actual, expected)
```

Các tham số trong ví dụ chỉ dành cho test fixture. Production phải dùng policy được duyệt, validate `N/r/p/dklen` và memory limit trước khi gọi KDF. Không cho một encoded verifier tùy ý yêu cầu hệ thống cấp hàng gigabyte RAM.

### 5.5. Test cùng một password nhưng verifier khác nhau

Khi tạo verifier mới, salt phải ngẫu nhiên riêng. Cùng một password có thể tạo ra hai encoded verifier khác nhau, nhưng cả hai đều verify đúng password:

```python
def test_same_password_has_independent_salts(password_hasher):
    first = password_hasher.hash("same-password")
    second = password_hasher.hash("same-password")

    assert first != second
    assert password_hasher.verify(first, "same-password")
    assert password_hasher.verify(second, "same-password")
```

Test này xác nhận library sinh salt mới theo cấu hình. Nó không chứng minh CSPRNG, entropy hoặc storage production đã được cấu hình đúng; các thuộc tính đó cần review/test riêng.

## 6. Test contract của Auth service khi password sai

Unit test cho KDF chưa đủ. Cần kiểm thử toàn bộ login service để chứng minh mismatch **không tạo side effect xác thực thành công**.

### 6.1. Các assertion quan trọng

| Thành phần | Khi password sai |
| --- | --- |
| HTTP/API result | Kết quả từ chối xác thực theo contract |
| Session/token issuer | Không được gọi |
| MFA completion | Không được đánh dấu hoàn tất |
| Credential writer | Không cập nhật current verifier |
| Rehash service | Không được gọi |
| `password_changed_at` | Không đổi |
| `last_rehashed_at` | Không đổi |
| `verifier_revision` | Không tăng chỉ vì mismatch |
| `credential_epoch` | Không tăng chỉ vì mismatch |
| Password history | Không thêm password sai |
| Failed-attempt counter | Có thể tăng theo policy |
| Rate-limit bucket | Có thể cập nhật theo policy |
| Security audit | Có thể ghi failure category an toàn |

### 6.2. Test bằng mock

```python
def test_wrong_password_never_issues_session(
    auth_service,
    session_issuer,
    credential_repository,
    rehash_service,
):
    result = auth_service.login(
        identifier="alice@example.invalid",
        password="wrong-password",
    )

    assert result.authenticated is False
    session_issuer.issue.assert_not_called()
    rehash_service.rehash.assert_not_called()
    credential_repository.replace_verifier.assert_not_called()
```

Đây là pseudocode vì tên dependency và result type tùy ứng dụng. Test thật cần cấu hình repository có verifier hợp lệ cho password đúng khác với candidate gửi vào. Không mock toàn bộ KDF thành `False` trong mọi test, vì như vậy test không chứng minh adapter đang được gọi đúng.

### 6.3. Test DB integration: verifier không bị đổi

Tạo account test với verifier đã biết, đọc snapshot trước khi login sai, gọi endpoint/service, rồi đọc lại:

```text
BEFORE:
    encoded_verifier = V1
    verifier_revision = 7
    credential_epoch = 4
    password_changed_at = T1
    last_rehashed_at = T0

LOGIN(candidate = wrong password)

AFTER:
    encoded_verifier = V1
    verifier_revision = 7
    credential_epoch = 4
    password_changed_at = T1
    last_rehashed_at = T0

EXPECTED:
    no session issued
    failed_attempt_count may increase
    safe failure audit may be inserted
```

Không assert toàn bộ row phải bất biến nếu hệ thống có failed-attempt counter, lockout state hoặc audit. Hãy assert **các trường credential và session** không bị thay đổi trái phép.

## 7. Không rehash khi password sai

Rehash-on-login chỉ được thực hiện **sau khi candidate đã verify MATCH**. Nếu gọi `check_needs_rehash` trước verify hoặc rehash cả khi mismatch, attacker có thể khiến hệ thống ghi hash của một password sai vào account thật.

### 7.1. Test thứ tự

```text
EXPECTED CALL ORDER:

1. load current verifier + revision
2. parse allowlisted format and bounded parameters
3. verify(candidate, stored_verifier)
4. if MISMATCH:
       record failed attempt
       return generic auth failure
       STOP
5. if MATCH:
       check policy / needs_rehash
       optionally create new verifier
       CAS update
       continue MFA/account policy
```

### 7.2. Test không gọi rehash

```python
def test_mismatch_does_not_rehash(
    auth_service,
    rehash_service,
):
    result = auth_service.login(
        identifier="legacy-user@example.invalid",
        password="not-the-password",
    )

    assert result.authenticated is False
    rehash_service.rehash.assert_not_called()
```

Nếu hệ thống dùng legacy bcrypt/PBKDF2, password sai vẫn phải được verify bằng đúng verifier cũ. Không được tự tạo Argon2id từ candidate sai, không nâng policy version và không thay format chỉ vì client gửi request.

## 8. Test malformed, tampered và unsupported verifier

Đây là negative path khác với sai mật khẩu. Ví dụ:

- Chuỗi PHC bị cắt hoặc thiếu trường;
- Base64 salt/digest sai;
- Prefix không nằm trong allowlist;
- Version KDF không được hỗ trợ;
- Cost/iterations vượt giới hạn;
- Digest có kích thước không hợp lệ;
- Metadata format và encoded verifier mâu thuẫn;
- Pepper key ID không tồn tại hoặc không được phép dùng.

### 8.1. Bảng phân loại

| Input/state | Kết quả nội bộ mong muốn | Có cấp session? |
| --- | --- | --- |
| Verifier hợp lệ + password sai | MISMATCH | Không |
| Verifier hợp lệ + password đúng | MATCH | Chưa; còn account/MFA policy |
| Verifier malformed | INVALID_VERIFIER | Không |
| Format bị retire/không hỗ trợ | UNSUPPORTED_FORMAT | Không |
| KDF cost vượt maximum | INVALID_VERIFIER hoặc policy reject | Không |
| Pepper/KMS timeout | ERROR/UNAVAILABLE | Không |
| Database read timeout | ERROR/UNAVAILABLE | Không |
| Verifier field null khi password login bật | DATA_INTEGRITY_ERROR | Không |

### 8.2. Test không fallback xuống hash cũ

Giả sử schema đang transition có `encoded_verifier` mới và `legacy_hash` cũ. Nếu verifier mới có mặt nhưng malformed, không được tự thử `legacy_hash`:

```python
def test_malformed_current_verifier_does_not_fallback(
    auth_service,
    legacy_verifier_adapter,
):
    # Fixture có current verifier hiện diện nhưng bị malformed,
    # đồng thời còn legacy field từ giai đoạn migration.
    result = auth_service.login(
        identifier="user@example.invalid",
        password="candidate",
    )

    assert result.authenticated is False
    legacy_verifier_adapter.verify.assert_not_called()
```

Test này bảo vệ invariant **một current verifier source of truth**. Fallback chỉ được phép khi record thực sự chưa được chuyển và transition policy còn cho phép, không phải khi verifier hiện hành bị hỏng.

### 8.3. Test cost bounds trước KDF

Một verifier có thể chứa `m/t/p` hoặc iterations rất lớn. Trước khi chạy KDF, adapter phải validate giới hạn đã cấu hình:

```python
def test_rejects_argon2_memory_cost_above_limit(
    verifier_parser,
    kdf_spy,
):
    malformed_or_hostile_phc = (
        "$argon2id$v=19$m=999999999,t=3,p=1$"
        "c2FsdA$ZGlnaWVzdA"
    )

    result = verifier_parser.verify(
        malformed_or_hostile_phc,
        "candidate",
    )

    assert result == "INVALID_VERIFIER"
    kdf_spy.verify.assert_not_called()
```

Pseudocode này giả định parser có giới hạn cost và trả outcome nội bộ. Không cần gọi KDF để “xem thử” một tham số có hợp lệ không; làm vậy có thể gây resource exhaustion ngay trong test hoặc production.

## 9. Test account enumeration

Nếu API phản hồi khác nhau cho tài khoản không tồn tại và password sai, attacker có thể dò danh sách tài khoản:

```text
identifier không tồn tại -> "User not found"
identifier tồn tại + sai password -> "Incorrect password"
```

Phản hồi công khai nên có **cùng contract trung tính**, ví dụ:

```text
"Thông tin đăng nhập không hợp lệ."
```

Tùy threat model, cần đồng nhất status code, response shape, redirect, challenge behavior và các side channel có thể quan sát. Không nhất thiết phải làm mọi request mất thời gian giống hệt nhau tuyệt đối; cần giảm khác biệt có thể khai thác.

### 9.1. Test response shape

```python
def test_unknown_user_and_wrong_password_have_same_public_contract(
    client,
    existing_identifier,
):
    wrong_password = client.post(
        "/login",
        json={
            "identifier": existing_identifier,
            "password": "definitely-wrong",
        },
    )
    unknown_user = client.post(
        "/login",
        json={
            "identifier": "missing@example.invalid",
            "password": "some-candidate",
        },
    )

    assert wrong_password.status_code == unknown_user.status_code
    assert wrong_password.json() == unknown_user.json()
    assert "user_exists" not in wrong_password.json()
```

Trong test thực, fixture `existing_identifier` phải được tạo từ dữ liệu test. Không dùng tài khoản production. Một số hệ thống có thể trả response chung nhưng khác thời gian; vì vậy còn cần đánh giá timing riêng.

### 9.2. Dummy verification cho identifier không tồn tại

Một chiến lược giảm timing enumeration là chạy một lần verify giả có cost gần tương đương cho identifier không tồn tại:

- Dùng dummy verifier hợp lệ, được tạo từ test/deployment fixture riêng;
- Không dùng dummy verifier làm current credential của tài khoản thật;
- Chọn policy/cost tương ứng với hệ thống hiện hành;
- Giới hạn request trước KDF để tránh attacker dùng endpoint làm KDF DoS;
- Không tiết lộ dummy verifier hoặc thông tin format trong response/log công khai.

Đây là biện pháp giảm một side channel, không phải bảo đảm timing bằng nhau tuyệt đối. Nếu hệ thống hỗ trợ nhiều KDF cost/legacy formats, cần thiết kế ngân sách thời gian và kiểm thử phân phối thay vì giả định một dummy hash che được mọi khác biệt.

### 9.3. Không kiểm thử timing bằng một assertion cứng

Không viết test kiểu:

```python
assert abs(time_for_unknown - time_for_wrong_password) < 1
```

Timing phụ thuộc CPU scheduling, cache, network, KDF cost, load và môi trường CI. Một assertion đơn lẻ thường flaky và không chứng minh chống enumeration. Với security/performance assessment, thu nhiều mẫu trên môi trường kiểm soát, phân tích phân phối/độ lệch và xác định ngưỡng theo threat model. Unit test nên tập trung vào response contract và nhánh logic.

## 10. Test password input và Unicode

Password là dữ liệu nhạy cảm; xử lý sai encoding hoặc normalization có thể làm người dùng bị khóa khỏi tài khoản hoặc tạo khác biệt không dự kiến.

### 10.1. Không tự ý trim hoặc đổi chữ hoa/thường

Password thường được xác minh theo đúng chuỗi/bytes đã được xử lý khi enrollment. Không tự động:

- `strip()` khoảng trắng đầu/cuối;
- Lowercase/uppercase;
- Thay nhiều dấu cách thành một;
- Bỏ ký tự Unicode;
- Normalize Unicode ở login nhưng không normalize lúc tạo verifier.

Nếu hệ thống có chính sách normalization, phải áp dụng **nhất quán tại enrollment, change, reset và verify**, có versioning và test vectors.

### 10.2. Ma trận input

| Input | Mục tiêu test |
| --- | --- |
| Password đúng | MATCH |
| Một ký tự khác | MISMATCH |
| Sai chữ hoa/thường | MISMATCH nếu password gốc phân biệt case |
| Thêm khoảng trắng đầu/cuối | Theo đúng contract, không trim ngầm |
| Chuỗi Unicode tiếng Việt | Encoding nhất quán |
| Ký tự combining mark | Behavior normalization nhất quán |
| Emoji/supplementary characters | Không cắt sai UTF-8/UTF-16 |
| Chuỗi rỗng | Theo policy; không crash hoặc bypass |
| Input rất dài | Bị giới hạn an toàn trước KDF hoặc xử lý theo contract rõ |
| Ký tự null/control | Validate/reject theo policy, không truncation ngầm |
| Invalid UTF-8 ở tầng bytes | Reject an toàn, không thay bằng chuỗi khác |

### 10.3. Test bcrypt input dài

Bcrypt truyền thống có giới hạn input 72 byte trong nhiều triển khai. Một số version/library xử lý input dài khác nhau, bao gồm reject hoặc behavior legacy. Test phải phản ánh **đúng thư viện/phiên bản đã tạo verifier**, không tự truncate:

```text
Test cases:
    - candidate 71 bytes
    - candidate 72 bytes
    - candidate 73 bytes
    - multi-byte UTF-8 password whose character count differs from byte count

Expected:
    - behavior matches the pinned library contract
    - no silent truncation introduced by application code
    - legacy records use the documented historical verification path
```

Nếu cần thay đổi semantics, đó là migration/recovery decision, không phải một chỉnh sửa tiện tay trong hàm login.

## 11. Test rate limiting và failed-attempt policy

Password mismatch có thể được gửi liên tục để brute force hoặc làm cạn tài nguyên. Test chức năng phải kiểm tra rate limiting, nhưng không được làm account lockout thành công cụ DoS.

### 11.1. Các chiều rate limit

- Theo source/IP/network risk;
- Theo account identifier hoặc account bucket;
- Theo device/client/session signals nếu phù hợp;
- Theo endpoint/tenant;
- Theo workload và ngân sách KDF concurrency;
- Theo toàn hệ thống để tránh nhiều instance cùng vượt giới hạn.

Không dựa duy nhất vào IP vì nhiều người có thể dùng chung NAT, còn attacker có thể phân tán nguồn.

### 11.2. Test failed attempt

```python
def test_wrong_password_increments_failure_counter_only(
    auth_service,
    account_repository,
    session_issuer,
):
    before = account_repository.snapshot("user-1")

    auth_service.login("user-1", "wrong-password")

    after = account_repository.snapshot("user-1")

    assert after.failed_attempts == before.failed_attempts + 1
    assert after.encoded_verifier == before.encoded_verifier
    assert after.verifier_revision == before.verifier_revision
    assert after.credential_epoch == before.credential_epoch
    session_issuer.issue.assert_not_called()
```

Tên method/field là pseudocode. Nếu policy có bucket riêng hoặc ghi attempt vào bảng audit, test theo đúng thiết kế. Không bắt buộc phải khóa toàn bộ account vĩnh viễn sau N lần sai; chọn backoff/risk controls giảm khả năng attacker khóa tài khoản người khác.

### 11.3. Test rate limit và recovery

1. Gửi số lần sai dưới ngưỡng: response mismatch và counter tăng theo policy;
2. Gửi tới ngưỡng: hệ thống áp dụng backoff/challenge/rate limit;
3. Gửi từ nguồn khác: kiểm tra account-wide và global policy;
4. Password đúng trong trạng thái bị rate limit: xử lý theo contract đã công bố, không vô tình bypass;
5. Hết cửa sổ rate limit: xác thực có thể tiếp tục theo policy;
6. Không để rate-limit reset chỉ bằng cách đổi casing/encoding identifier;
7. Không tiết lộ counter chính xác hoặc trạng thái account cho attacker.

## 12. Test pepper, KMS và dependency failures

Nếu password verification dùng pepper, việc lấy key là một dependency bắt buộc của scheme. Khi key không khả dụng, service không thể xác minh đầy đủ.

### 12.1. Các ca cần kiểm thử

| Tình huống | Expected |
| --- | --- |
| Pepper key đúng và password đúng | Có thể MATCH |
| Pepper key đúng và password sai | MISMATCH |
| Key ID không tồn tại | ERROR/UNAVAILABLE hoặc key configuration error |
| KMS timeout | ERROR/UNAVAILABLE, không cấp session |
| KMS permission denied | Internal alert, không bỏ pepper |
| Key version đã retire nhưng record còn dùng | Không fallback sang key khác; recovery/rotation path |
| HMAC/pepper key sai | Không MATCH giả |
| KMS trả response malformed | Fail closed và ghi nhận lỗi |

### 12.2. Test không downgrade khi dependency lỗi

```python
def test_pepper_unavailable_does_not_fallback_to_unpeppered_hash(
    auth_service,
    pepper_provider,
    legacy_unpeppered_adapter,
    session_issuer,
):
    pepper_provider.get_key.side_effect = TimeoutError()

    result = auth_service.login(
        identifier="peppered-user",
        password="candidate",
    )

    assert result.authenticated is False
    legacy_unpeppered_adapter.verify.assert_not_called()
    session_issuer.issue.assert_not_called()
```

Đây là pseudocode cho scheme có pepper. Không phải mọi hệ thống đều có adapter unpeppered; assertion bảo vệ một invariant quan trọng: **lỗi lấy pepper không được biến thành nhánh xác minh yếu hơn**.

## 13. Test database, cache và concurrency

Một lần verify sai không được thay current credential. Nhưng trong hệ thống nhiều instance, race có thể xảy ra với login đúng, rehash, reset hoặc revoke.

### 13.1. Race giữa mismatch và reset

Một request password sai có thể đọc snapshot verifier V1. Đồng thời người dùng hợp lệ reset mật khẩu thành V2. Request sai hoàn tất sau đó không được ghi V1 trở lại hoặc cập nhật credential revision/epoch.

```mermaid
sequenceDiagram
    participant A as Login sai mật khẩu
    participant B as Password reset hợp lệ
    participant DB as Credential DB
    A->>DB: Read V1, revision=7, epoch=3
    DB-->>A: V1
    Note over A: Verify candidate -> MISMATCH
    B->>DB: Commit V2, revision=8, epoch=4
    DB-->>B: Success
    A->>DB: Record failed attempt only
    Note over A,DB: Không ghi verifier/revision/epoch
    A-->>A: Return generic auth failure
```

### 13.2. Test concurrent mismatch

- Nhiều request sai đồng thời không được làm mất failed-attempt count do lost update;
- Counter/rate-limit bucket phải có atomic update hoặc semantics đã định;
- Không request sai nào được ghi verifier;
- Không tạo nhiều session;
- Event/audit không chứa password candidate;
- Nếu account bị suspended/revoked trong lúc verify, không cấp quyền theo snapshot cũ.

### 13.3. Cache stale

Nếu cache chứa verifier hoặc account status:

- Mismatch không được cập nhật cache verifier;
- Reset/revoke phải invalidation/reconcile theo policy;
- Event cũ không ghi lùi epoch/revision;
- Cache miss/error không được fallback sang credential yếu;
- Test multi-node để xác minh hành vi nhất quán theo guarantee.

Không dùng một unit test đơn lẻ để tuyên bố đã bảo đảm linearizability. Cần integration test với database/coordination thực tế và failure injection khi phù hợp.

## 14. Test logging, audit và metrics

Password sai là input do attacker có thể kiểm soát. Nếu log nguyên request body hoặc Authorization header, negative-path test có thể vô tình tạo một kho password candidate.

### 14.1. Những gì không được ghi

- Password candidate đúng hoặc sai;
- Encoded verifier đầy đủ, salt/digest nếu không có nhu cầu được phê duyệt;
- Pepper key, HMAC key hoặc KMS plaintext response;
- Reset token, access token, session cookie;
- Raw Authorization header;
- Nội dung request body chứa credential.

### 14.2. Audit/metrics an toàn

Có thể ghi:

- Outcome category: `MISMATCH`, `INVALID_VERIFIER`, `UNAVAILABLE`;
- Algorithm family/format family theo nhãn giới hạn;
- Bounded failure reason;
- Source/risk bucket;
- KDF latency bucket và queue saturation;
- Rate-limit decision;
- Request correlation ID không chứa secret;
- Event ID và timestamp.

Không dùng email, username, password hoặc encoded hash làm metric label có cardinality cao. Nếu cần tra cứu account trong audit, dùng internal identifier được kiểm soát và store có quyền đọc riêng.

### 14.3. Test redaction

```python
def test_auth_failure_log_does_not_contain_password(
    caplog,
    auth_service,
):
    candidate = "this-is-a-secret-test-value"
    auth_service.login("user-1", candidate)

    assert candidate not in caplog.text
    assert "Authorization: Bearer" not in caplog.text
```

Trong test thực, có thể kiểm tra structured log fields và tracing exporter. Dùng secret giả duy nhất cho test; không chèn password thật của người dùng vào fixture hoặc snapshot.

## 15. Phân biệt mismatch với account state khác

Một login bị từ chối có thể do nhiều nguyên nhân ngoài password:

| Trạng thái | Kết quả xác thực | Có cấp session? | Ghi chú |
| --- | --- | --- | --- |
| Password sai | MISMATCH | Không | Failed attempt theo policy |
| Password đúng, account disabled | MATCH nhưng policy deny | Không | Không coi account disabled là mismatch nội bộ |
| Password đúng, cần MFA | MATCH | Chỉ challenge nếu policy cho phép | Chưa cấp full session |
| Password đúng, password expired theo policy | MATCH nhưng cần recovery/change | Không cấp session thường | Dùng flow thay đổi đã xác minh |
| Verifier corrupt | INVALID_VERIFIER | Không | Alert/recovery |
| KMS unavailable | ERROR | Không | Dependency failure |
| Account không tồn tại | Không có verifier thật | Không | Public response trung tính |
| Account bị rate limited | Có thể chưa chạy KDF hoặc policy từ chối | Không | Không tiết lộ trạng thái |

### 15.1. Không giả mạo MATCH để che account disabled

Ở API công khai, thông điệp có thể chung. Nhưng audit nội bộ phải phân biệt:

- Password mismatch;
- Password đúng nhưng account disabled;
- Account bị suspended;
- MFA chưa hoàn tất;
- Credential bị revoked;
- Dependency không khả dụng.

Điều này giúp incident response và support không nhầm lỗi credential với lỗi trạng thái tài khoản.

## 16. Kiểm thử API và HTTP contract

### 16.1. Bộ test endpoint tối thiểu

| Request | Expected public behavior |
| --- | --- |
| Identifier hợp lệ + password đúng + đủ MFA | Thành công theo policy |
| Identifier hợp lệ + password sai | Generic authentication failure |
| Identifier không tồn tại | Cùng contract lỗi công khai với sai password |
| Thiếu password field | Validation error không lộ account state |
| Password field sai type | Từ chối an toàn, không crash |
| Password quá dài | Từ chối theo limit trước KDF hoặc theo contract rõ |
| Verifier corrupt | Response an toàn; internal alert/error category |
| KMS/database unavailable | Không cấp session; response vận hành phù hợp |
| Rate limit hit | Response theo rate-limit contract, không lộ password |
| Account disabled | Public response trung tính; internal state riêng |

### 16.2. Test không cấp cookie/token

Khi password sai:

- Không có `Set-Cookie` session hợp lệ;
- Không có access/refresh token;
- Không tạo auth grant;
- Không cập nhật last-successful-login;
- Không đánh dấu MFA satisfied;
- Không gửi event login-success;
- Không redirect sang trang yêu cầu đăng nhập như thể đã xác thực.

Một số framework có thể tạo cookie chống CSRF hoặc correlation cookie trước xác thực; test cần phân biệt cookie kỹ thuật đó với session đã đăng nhập.

### 16.3. Không để response lộ verifier metadata

Response lỗi không nên trả:

```json
{
  "error": "wrong_password",
  "stored_algorithm": "bcrypt",
  "cost": 10,
  "pepper_key_id": "key-v1",
  "account_exists": true
}
```

Đây là **response phản ví dụ**. Nó tiết lộ account existence, thuật toán và key metadata. Dùng response công khai trung tính; giữ chi tiết ở log/audit nội bộ có phân quyền.

## 17. Test property và regression

Ngoài test case cố định, có thể dùng property-based testing để tạo input ngẫu nhiên và kiểm tra invariant:

- Password sai không bao giờ tạo session;
- Password sai không đổi current verifier;
- Verifier malformed không gọi KDF vượt giới hạn;
- Unknown format không fallback;
- Token/session chỉ được cấp sau MATCH + policy pass;
- Không có log field nào chứa candidate secret;
- Cùng verifier + cùng candidate cho cùng kết quả trong điều kiện dependency ổn định;
- Hai verifier cùng password nhưng salt khác vẫn verify đúng.

Ví dụ pseudocode:

```python
from hypothesis import assume, given, strategies as st
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import pytest


test_hasher = PasswordHasher(time_cost=1, memory_cost=8_192, parallelism=1)
enrolled_password = "synthetic-enrollment-password"
stored_verifier = test_hasher.hash(enrolled_password)


@given(candidate=st.text(min_size=1, max_size=200))
def test_mutated_password_does_not_authenticate(candidate):
    assume(candidate != enrolled_password)

    with pytest.raises(VerifyMismatchError):
        test_hasher.verify(stored_verifier, candidate)
```

Đây là ví dụ độc lập dùng password tổng hợp và cost nhỏ để minh họa; trong test suite lớn, có thể tạo verifier một lần trong fixture/session scope để tránh chạy KDF tạo hash cho từng example. `assume` loại trường hợp candidate trùng password đã enroll. Property test không thay thế test vector cho Unicode, bcrypt length, PHC parser và legacy scheme.

### 17.1. Regression sau migration thuật toán

Khi chuyển bcrypt → Argon2id:

1. Account legacy + password sai: mismatch trên bcrypt, không rehash;
2. Account legacy + password đúng: verify bcrypt rồi mới có thể rehash;
3. Account mới + password sai: mismatch trên Argon2id;
4. Record đã chuyển nhưng malformed: invalid verifier, không thử bcrypt cũ;
5. Rollback service cũ: không được chấp nhận nếu nó không đọc được current format;
6. Password reset đồng thời: rehash CAS conflict, không hồi sinh password cũ.

## 18. Test performance và khả năng chống DoS

Negative path vẫn phải chạy KDF với verifier hợp lệ. Kẻ tấn công có thể cố tình gửi rất nhiều password sai để tiêu tốn memory/CPU.

### 18.1. Điều cần đo

- Verify latency p50/p95/p99 theo KDF format/cost;
- KDF concurrency và memory peak;
- Queue wait/backpressure;
- Tỉ lệ mismatch/invalid verifier/error;
- Rate-limit rejection;
- KMS latency và timeout;
- Database pool saturation;
- Rehash workload riêng (không được xảy ra ở mismatch);
- Tác động khi nhiều instance nhận traffic đồng thời.

### 18.2. Test giới hạn concurrency

Test tải nên chứng minh hệ thống:

- Không tạo số KDF đồng thời vượt ngân sách RAM;
- Có backpressure/queue hoặc từ chối theo policy khi quá tải;
- Không bỏ qua rate limit vì request đi qua node khác;
- Không hạ cost KDF để giảm latency trong lúc tấn công;
- Không dùng verifier parameters không tin cậy để yêu cầu tài nguyên vô hạn.

### 18.3. Không đặt latency threshold quá cứng trong unit test

KDF cố ý chậm và phụ thuộc phần cứng. Unit test nên kiểm tra kết quả logic. Benchmark/performance test chạy trên môi trường ổn định với cấu hình gần production; đặt ngưỡng dựa vào ngân sách latency/RAM thực tế, không dùng một con số chung cho mọi máy.

## 19. Test fixtures và dữ liệu an toàn

### 19.1. Dùng dữ liệu tổng hợp

- Tạo account test trong DB riêng;
- Sinh verifier từ password giả;
- Không import production dump chỉ để thử password sai;
- Không dùng password thật của nhân viên làm fixture;
- Không lưu candidate vào snapshot/log;
- Xóa fixture/reset DB sau test theo quy trình.

### 19.2. Tạo fixture độc lập

Không dùng cùng một verifier được hard-code cho mọi test nếu test cần xác nhận salt/cost/parser. Sinh verifier trong fixture hoặc dùng test vector công khai đã được kiểm chứng, nhưng không dùng dữ liệu test có thể bị nhầm với production credential.

### 19.3. Tránh flaky test

- Mock clock cho expiry/rate-limit;
- Dùng fake KMS có deterministic outcomes;
- Test concurrency bằng barrier/latch thay sleep tùy tiện;
- Dùng transaction rollback/DB fixture isolation;
- Không assert timing bằng một mẫu;
- Pin thư viện KDF và test behavior khi nâng version;
- Tách performance suite khỏi unit suite.

## 20. Ma trận test tổng hợp

| Nhóm | Test case | Expected |
| --- | --- | --- |
| KDF | Argon2id password sai | MISMATCH |
| KDF | bcrypt password sai | MISMATCH |
| KDF | scrypt password sai | MISMATCH |
| KDF | PBKDF2 password sai | MISMATCH |
| KDF | Cùng password, salt khác | Hai verifier khác, đều MATCH |
| KDF | Input Unicode/space/case | Theo contract enrollment/verify |
| KDF | bcrypt trên 72 byte | Theo pinned legacy behavior, không truncate ngầm |
| Format | PHC malformed | INVALID_VERIFIER |
| Format | Unsupported prefix/version | UNSUPPORTED_FORMAT |
| Format | Cost ngoài bounds | Reject trước KDF |
| State | Password sai | Không session/token |
| State | Password sai | Không rehash/write current verifier |
| State | Password sai | Không tăng credential epoch |
| State | Password sai | Failed-attempt counter theo policy |
| State | Password đúng, account disabled | Policy deny, không full session |
| Enumeration | User không tồn tại vs password sai | Public response contract tương đương |
| Timing | Unknown user vs wrong password | Phân tích thống kê, không assertion một mẫu |
| Pepper | KMS unavailable | ERROR, không downgrade |
| DB | Concurrent reset + mismatch | Không ghi đè current credential |
| Cache | Revoke/update trong lúc verify | Không cấp quyền từ state stale theo policy |
| Rate limit | Nhiều lần sai | Áp backoff/rate limit |
| Logging | Candidate secret trong log | Không xuất hiện |
| Session | Wrong password | Không cookie/token xác thực |
| Recovery | Legacy verifier | Chỉ verify đúng adapter trong transition |
| Migration | New verifier malformed, old field tồn tại | Không fallback old verifier |
| Performance | Nhiều request sai | KDF concurrency nằm trong budget |

## 21. Những lỗi kiểm thử thường gặp

| Lỗi | Vì sao không đủ? | Cách cải thiện |
| --- | --- | --- |
| Chỉ test password đúng | Bỏ qua negative path quan trọng | Test đúng, sai, malformed và unavailable |
| Assert mọi exception đều là mismatch | Che giấu corruption/KMS outage | Phân loại outcome nội bộ |
| Mock KDF luôn trả False | Không test adapter/parser thật | Có unit test thư viện và integration test |
| Sai password nhưng test chỉ assert HTTP 401 | Không phát hiện session/DB side effect | Assert token, session, verifier, epoch và history |
| Gọi rehash trước verify | Có thể ghi password sai | Chỉ rehash sau MATCH |
| Fallback hash cũ khi hash mới lỗi | Có thể hồi sinh password đã thay đổi | Một current verifier source of truth |
| So sánh digest bằng `==` tự viết | Không đảm bảo timing behavior | Dùng library verify hoặc compare_digest cho digest phù hợp |
| Dùng Argon2id cho token random mỗi request | Tốn RAM/CPU, dễ DoS | Digest/HMAC cho token entropy cao |
| Dùng SHA-256 cho human password | Dễ dò offline | Password KDF có salt/cost |
| Trim/normalize password chỉ lúc login | Người dùng không xác minh được password gốc | Contract normalization nhất quán và có test |
| Tự cắt bcrypt input 72 byte | Có thể chấp nhận password khác | Giữ đúng legacy behavior, migration/recovery |
| Assert timing bằng một threshold cứng | Flaky, không chứng minh side-channel an toàn | Phân tích phân phối trong security test |
| Không test unknown user | Account enumeration có thể tồn tại | Response contract và dummy verify theo threat model |
| Không test KMS outage | Có thể bypass pepper | Fail closed và test dependency failure |
| Lock account vĩnh viễn sau N lần sai | Attacker có thể DoS nạn nhân | Backoff/risk policy và recovery |
| Log password sai để debug | Tạo secret archive | Redaction và structured safe audit |
| Chỉ test một instance | Cache/race đa node chưa được kiểm tra | Integration test multi-instance |
| Không pin thư viện KDF | Behavior thay đổi theo version | Dependency pin + upgrade regression suite |

## 22. Bài tập tình huống kèm lời giải

### Bài 1 — Sai password nhưng session vẫn được cấp

**Đề:** API trả HTTP 401 nhưng browser vẫn nhận refresh token hợp lệ. Test nào phát hiện?

**Lời giải:** Assert session/token issuer không được gọi; kiểm tra không có cookie session, refresh token hoặc auth grant trong DB. HTTP status riêng lẻ không chứng minh session chưa được tạo.

### Bài 2 — Rehash password sai

**Đề:** Account đang dùng bcrypt cost thấp. Người dùng nhập password sai; service vẫn gọi `check_needs_rehash` và ghi Argon2id. Lỗi ở đâu?

**Lời giải:** Rehash chạy trước MATCH. Test call order và assert rehash service không được gọi khi mismatch; verifier/revision/epoch phải giữ nguyên.

### Bài 3 — Verifier bị cắt

**Đề:** PHC string thiếu digest; service trả “wrong password” và không phát cảnh báo. Vì sao không đúng?

**Lời giải:** Đây là INVALID_VERIFIER, không phải MISMATCH. Test malformed verifier phải xác nhận fail closed, internal error category và alert; không fallback.

### Bài 4 — Account enumeration

**Đề:** User không tồn tại trả 404, user tồn tại nhưng password sai trả 401. Rủi ro?

**Lời giải:** Attacker có thể dò tài khoản. Test response status/body/headers/redirect/challenge có contract trung tính và đánh giá timing side channel riêng.

### Bài 5 — Pepper timeout

**Đề:** KMS timeout, service bỏ qua pepper rồi verify bằng hash không pepper để tăng availability. Có được không?

**Lời giải:** Không. Đây là downgrade. Test KMS timeout phải xác nhận ERROR/UNAVAILABLE, không cấp session và không gọi adapter yếu hơn.

### Bài 6 — Bcrypt input dài

**Đề:** Password 73 byte bị cắt thành 72 byte và verify MATCH. Có thể chấp nhận?

**Lời giải:** Không tự ý cắt. Test đúng behavior thư viện/version legacy, phân biệt bytes với Unicode characters và xử lý migration/recovery nếu semantics thay đổi.

### Bài 7 — Failed attempt counter bị mất

**Đề:** Hai request sai đồng thời đều đọc counter 3 rồi ghi 4; kết quả cuối cùng là 4 thay vì 5. Test gì?

**Lời giải:** Concurrent integration test kiểm tra atomic increment/transaction hoặc update expression; counter và rate limit không được mất update.

### Bài 8 — Rehash đè password vừa reset

**Đề:** Request A verify bcrypt P1; B reset P1 sang P2 và commit; A commit hash của P1 sau đó. Vì sao cần CAS?

**Lời giải:** Nếu update không điều kiện, P1 sống lại sau reset. A phải CAS theo snapshot revision/epoch; conflict thì không ghi, revalidate trạng thái trước khi tạo session.

### Bài 9 — Salt cố định

**Đề:** Hai account cùng password tạo verifier giống hệt nhau; test nào chỉ ra lỗi?

**Lời giải:** Tạo hai verifier từ cùng password và assert khác nhau, đồng thời cả hai verify đúng. Điều tra CSPRNG/salt handling nếu test thất bại.

### Bài 10 — SHA-256 cho password

**Đề:** Developer dùng SHA-256 để test password sai vì test chạy nhanh. Có thể dùng cùng cách ở production không?

**Lời giải:** Không. Test primitive có thể dùng digest để minh họa một số thuộc tính, nhưng human password production phải dùng KDF chuyên dụng. Test suite cần có adapter thực tế và benchmark.

### Bài 11 — Sai Unicode

**Đề:** Password tạo với ký tự tiếng Việt NFC, login bị normalize NFD nên mismatch. Sửa bằng lowercase/trim toàn bộ input?

**Lời giải:** Không. Xác định contract normalization tại enrollment/change/verify, version hóa nếu thay đổi và test vectors Unicode. Không thay password semantics bằng biến đổi tùy tiện.

### Bài 12 — Không log candidate

**Đề:** Security team muốn log password sai để biết attacker đang thử từ điển nào. Rủi ro?

**Lời giải:** Log tạo kho password candidate có thể bị lộ và dùng để thử offline ở nơi khác. Chỉ ghi failure category, risk/source bucket và metrics được kiểm soát; không log secret.

### Bài 13 — Cost ngoài giới hạn

**Đề:** Verifier chứa Argon2id memory cost cực lớn; test chạy verify rồi timeout. Test đúng nên làm gì?

**Lời giải:** Validate metadata/cost bounds trước khi KDF và từ chối verifier không hợp lệ. Test spy xác nhận KDF không được gọi.

### Bài 14 — Sai password bị ghi vào history

**Đề:** Mỗi login sai thêm candidate vào password history. Vì sao sai?

**Lời giải:** History dùng để kiểm tra mật khẩu đã được thiết lập trước đó, không phải kho candidate từ login. Không lưu password sai; chỉ ghi failed attempt/risk event theo policy.

### Bài 15 — Rate limit chỉ theo IP

**Đề:** Attacker phân tán request qua nhiều IP nên không bị limit. Test nào phát hiện?

**Lời giải:** Test account-level, global, tenant và source controls phối hợp; không dựa duy nhất IP. Đồng thời tránh lockout vĩnh viễn để attacker không DoS người dùng.

## 23. Checklist hoàn thành test verify sai mật khẩu

- [ ] Có contract riêng cho MATCH, MISMATCH, INVALID_VERIFIER, UNSUPPORTED_FORMAT và ERROR/UNAVAILABLE.
- [ ] Password sai được kiểm thử trên Argon2id, bcrypt, scrypt và PBKDF2 còn được hỗ trợ.
- [ ] Test dùng đúng stored salt/cost/PRF/encoding; không hard-code giả định mới cho record legacy.
- [ ] Password sai không cấp session, access token, refresh token hoặc auth grant.
- [ ] Password sai không gọi rehash, không ghi current verifier và không tăng verifier revision.
- [ ] Password sai không tăng credential epoch hoặc password_changed_at.
- [ ] Failed-attempt counter/rate-limit/audit chỉ thay đổi theo policy đã định.
- [ ] Malformed/unsupported verifier được phân loại nội bộ, fail closed và không fallback.
- [ ] KDF cost ngoài bounds bị từ chối trước khi cấp tài nguyên.
- [ ] Pepper/KMS/database outage không tạo nhánh xác minh yếu hơn.
- [ ] Response không phân biệt account tồn tại với password sai theo contract công khai.
- [ ] Timing side-channel được đánh giá bằng phương pháp thống kê phù hợp, không assertion một mẫu.
- [ ] Unicode, whitespace, case, empty, invalid encoding, long input và bcrypt 72-byte behavior có test.
- [ ] Không trim/normalize/truncate password ngoài contract nhất quán.
- [ ] Concurrent mismatch, reset, rehash, revoke và cache invalidation được kiểm thử.
- [ ] Rate limiting có account/source/global dimensions và không tạo lockout DoS.
- [ ] Logs/traces/metrics không chứa password, verifier, token, pepper hoặc Authorization header.
- [ ] Unit test, DB integration test, API test và multi-instance test được tách đúng mục tiêu.
- [ ] Fixtures dùng dữ liệu tổng hợp, không copy production credentials.
- [ ] Dependency KDF được pin và có regression tests khi nâng version.
- [ ] Performance test đo latency/RAM/concurrency riêng, không làm unit test phụ thuộc timing.
- [ ] Test suite chứng minh mismatch không thể làm sống lại credential đã reset/revoke.

**Tiêu chí hoàn thành:** Bạn xây dựng được bộ **functional negative-path tests** chứng minh password sai luôn bị từ chối và không tạo side effect xác thực thành công; đồng thời hệ thống phân biệt mismatch với verifier corrupt hoặc dependency failure, không lộ thông tin account, không downgrade KDF, không ghi đè credential và vẫn kiểm soát rate limit/tài nguyên. Các test phải chạy được lặp lại bằng dữ liệu giả, bao phủ từng KDF còn hỗ trợ và các race quan trọng của luồng đăng nhập.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper, work factor và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thông báo lỗi, account enumeration, rate limiting và xác thực.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery flow và reset token.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên ghi log và kiểm soát audit.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): xác thực, resource exhaustion và API abuse.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): hash, verify, exception và rehash check.
- [Python hashlib — PBKDF2 and scrypt](https://docs.python.org/3/library/hashlib.html): API PBKDF2-HMAC và scrypt.
- [Python hmac — compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): so sánh digest.
- [pytest documentation](https://docs.pytest.org/): fixtures, exception assertions và test isolation.
