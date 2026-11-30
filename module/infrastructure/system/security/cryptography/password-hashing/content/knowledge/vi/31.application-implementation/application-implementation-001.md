# Password hashing service

Ứng dụng thường bắt đầu bằng một dòng `hash(password)` khi đăng ký và một dòng `verify(hash, password)` khi đăng nhập. Sau vài tháng, các nhóm khác lại bổ sung đổi mật khẩu, đặt lại mật khẩu, tài khoản legacy, nâng cấp work factor và phục hồi sau sự cố. Nếu mỗi endpoint tự xử lý password hashing, chúng có thể dùng **thuật toán, salt, Unicode normalization, cost hoặc logic ngoại lệ khác nhau**, làm giảm bảo mật và tạo lỗi không đăng nhập được.

**Password hashing service** là một thành phần có trách nhiệm rõ ràng: nhận mật khẩu trong phạm vi xử lý tin cậy, sinh **password verifier** bằng thuật toán password hashing chuyên dụng, xác minh mật khẩu ứng viên với verifier đã lưu, nhận biết khi nào cần nâng cấp hash và cung cấp kết quả có kiểu rõ ràng. Nó **không** thay thế toàn bộ hệ thống xác thực: rate limiting, MFA, quản lý session, xác minh quyền đổi mật khẩu và giao dịch DB vẫn có trách nhiệm riêng, nhưng phải được tích hợp đúng chỗ.

Bài **“Password hashing service”** thuộc chương **Cài đặt ứng dụng**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Bài này chuyển những nguyên tắc đó thành **hợp đồng API, mã Python minh họa, định dạng lưu trữ, luồng nghiệp vụ và bảng kiểm triển khai** cho một ứng dụng thực.

## 1. Mục tiêu và ranh giới trách nhiệm

Một password hashing service tốt cần cung cấp những bất biến sau:

1. **Tạo verifier mới an toàn:** thuật toán được phép, salt ngẫu nhiên riêng, tham số cost theo chính sách, đầu vào Unicode/byte nhất quán.
2. **Xác minh theo metadata đã lưu:** không tự tạo salt mới để so sánh chuỗi hash; không tin algorithm/cost do client tự khai.
3. **Phân biệt kết quả:** password không khớp khác verifier hỏng, thuật toán không hỗ trợ hoặc lỗi hạ tầng; phản hồi ngoài API vẫn phải không lộ thông tin nhạy cảm.
4. **Không lưu plaintext:** service không ghi mật khẩu vào DB, log, queue, cache, analytics hoặc bản sao debug.
5. **Giới hạn tài nguyên:** không nhận một verifier có cost bị chỉnh lên cực lớn rồi đưa thẳng vào KDF; giới hạn concurrency và input trước bước hash đắt tài nguyên.
6. **Nâng cấp có điều kiện:** chỉ rehash từ mật khẩu đã xác minh đúng, có compare-and-swap (*CAS*) để không ghi đè credential bị thay đổi đồng thời.
7. **Có thể kiểm thử và quan sát:** cấu hình tập trung, lỗi có mã nội bộ, metrics tối thiểu và test vectors không chứa mật khẩu thật.

### Việc service nên làm và không nên làm

| Nhiệm vụ | Password hashing service | Thành phần khác |
| --- | --- | --- |
| Sinh salt và Argon2id verifier | **Có** | Không tự ghép SHA-256/salt bên ngoài |
| Kiểm tra password ứng viên với verifier | **Có** | Controller không tự so chuỗi PHC |
| Nhận biết verifier cần rehash | **Có** | Repository thực hiện CAS |
| Kiểm tra format, thuật toán và giới hạn cost | **Có** | Policy và vận hành quy định ngưỡng |
| Chặn mật khẩu phổ biến/bị lộ | Có thể gọi **password policy service** trước khi hash | Chủ sở hữu policy quản lý blocklist |
| Quyết định account nào có quyền đăng nhập | **Không** | Authentication orchestration |
| Rate limiting và khóa chống thử đoán online | **Không tự quyết định** | Gateway/auth controller/abuse service |
| MFA/passkey, recovery, quản lý session | **Không** | Authentication/session services |
| Giao dịch INSERT/UPDATE credential | Thông thường **không** | Repository/DB transaction |
| Ghi audit đổi mật khẩu | Không nhận plaintext vào audit | Orchestration và outbox |

Điểm quan trọng là phân biệt **password hashing** với **password authentication**. Service có thể trả `MATCH` khi biết mật khẩu ứng viên tương ứng verifier, nhưng **không có nghĩa tài khoản đã đăng nhập thành công**: còn trạng thái account, MFA, step-up, chính sách rủi ro và việc cấp session.

## 2. Kiến trúc đề xuất trong ứng dụng

```mermaid
flowchart TB
    U[Web / Mobile qua HTTPS] --> API[Auth API]
    API --> G[Request validation, rate limit và abuse checks]
    G --> O[Authentication orchestration]
    O --> P[Password policy: độ dài, blocklist, Unicode]
    O --> S[Password hashing service]
    S --> A[Argon2id hiện hành]
    S --> L[Legacy verifier dispatcher nếu có]
    A --> C[Typed result: MATCH, MISMATCH, INVALID...]
    L --> C
    C --> O
    O <--> R[Credential repository]
    R <--> DB[(DB: verifier, input_policy, credential_version)]
    O --> M[MFA / session / account state]
    O --> E[Audit và telemetry đã khử nhạy cảm]
```

Ở đây password hashing service có thể là **module/library nội bộ trong auth service**, không nhất thiết phải triển khai thành microservice có HTTP riêng. Tách thành dịch vụ mạng độc lập sẽ làm mật khẩu rõ đi qua **thêm một kết nối, thêm tracing/logging, thêm quyền truy cập và điểm lỗi**. Chỉ nên tách khi có nhu cầu tổ chức, phân quyền hoặc hạ tầng rõ ràng, đi kèm TLS/mTLS, kiểm soát identity giữa service, chính sách không log body và giới hạn lưu trữ.

Tầng orchestration chịu trách nhiệm giữ mật khẩu trong bộ nhớ thời gian cần thiết và **không gửi plaintext sang persistent queue** chỉ để hash sau. Nếu KDF cần offload khỏi event loop, phải dùng worker pool tin cậy **có giới hạn đồng thời** và không tự đưa password vào job store bền vững.

## 3. Hợp đồng API: tạo mới, xác minh, đề xuất nâng cấp

Một interface khái niệm đủ đơn giản:

```text
hash_new_password(password, input_policy) -> CredentialVerifier

verify_password(candidate, stored_credential) -> VerificationResult

VerificationResult:
    status: MATCH | MISMATCH | INVALID_VERIFIER
            | UNSUPPORTED_VERIFIER | COST_REJECTED | VERIFY_ERROR
            | INVALID_INPUT
    needs_rehash: boolean   # chỉ có ý nghĩa khi MATCH

rehash_verified_password(candidate) -> CredentialVerifier
    # Chỉ được orchestration gọi sau khi verify đúng.
```

**Hợp đồng quan trọng:**

- `hash_new_password` **không** trả ciphertext có thể giải mã và không tự ghi database.
- `verify_password` kiểm tra verifier **do server đã lưu**, không nhận hash từ client để quyết định quyền.
- `MATCH` chỉ là kết quả một phép xác minh password, **không phải token đăng nhập**.
- `MISMATCH` khác `INVALID_VERIFIER`. Với người dùng chưa xác thực, có thể cùng trả thông báo chung; nội bộ phải tách mã lỗi để điều tra.
- `needs_rehash` phải bằng `false` khi password sai hoặc verifier không hợp lệ. **Không bao giờ rehash một password chưa xác minh đúng** để “sửa” dữ liệu.
- `rehash_verified_password` chỉ được gọi trong luồng đã có bằng chứng đúng và vẫn phải kiểm soát việc ghi mới bằng CAS.

### Sai lầm khi thiết kế API

```python
# SAI: lưu hash nhanh, không salt hoặc work factor phù hợp.
password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()

# SAI: hai lần hash dùng salt mới nên so sánh chuỗi không có ý nghĩa.
if hasher.hash(candidate) == stored_phc:
    allow_login()

# ĐÚNG VỀ NGUYÊN TẮC:
hasher.verify(stored_phc, candidate)
# Sau đó controller mới xét MFA, trạng thái account và session.
```

Các ví dụ lỗi chỉ để chỉ ra anti-pattern; không triển khai `allow_login()` theo nghĩa một phép verify đơn lẻ là đủ xác thực mọi yếu tố.

## 4. Định dạng lưu trữ: verifier là dữ liệu cần bảo vệ

Một chuỗi Argon2id theo định dạng PHC thường trông như:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
   |       |      |             |            |
 algorithm  version work factor     salt         hash
```

Các đoạn `<...>` là **placeholder**, không phải verifier chạy được. Một format tự mô tả giúp thư viện biết thuật toán, phiên bản, cost và salt đã dùng để xác minh sau này; **không cần tạo salt mới khi verify**.

| Dữ liệu | Bảo mật và vai trò |
| --- | --- |
| Algorithm identifier | Chọn đúng verifier engine; không lấy từ request người dùng |
| Algorithm version | Bảo đảm định dạng/phép tính được hiểu đúng |
| Work factor | Argon2id `m,t,p`; cần có giới hạn khi đọc |
| Salt ngẫu nhiên riêng | Không cần giữ bí mật, nhưng phải đúng và đủ ngẫu nhiên |
| Derived hash | Nhạy cảm: bản sao cho phép tấn công đoán mật khẩu ngoại tuyến |
| Input encoding/normalization policy | Thường cần metadata ứng dụng riêng; không được suy chỉ từ PHC |
| Credential version | Chống cập nhật cạnh tranh, lazy rehash ghi đè password mới |

**Không trả verifier trong API user profile, log audit, error report hay analytics.** Salt không phải secret giống pepper, nhưng cả chuỗi verifier cần được bảo vệ bằng phân quyền, backup security và kiểm soát truy cập DB.

## 5. Chọn thuật toán và thư viện

Với hệ thống mới, **Argon2id** thường được ưu tiên khi có thư viện được bảo trì và ngân sách tài nguyên phù hợp. Các hệ thống cũ có thể dùng bcrypt, scrypt hoặc PBKDF2; một password hashing service thực tế cần kế hoạch hỗ trợ kiểm chứng và chuyển đổi.

| Thuật toán | Tham số chủ yếu | Đặc điểm triển khai | Điều cần tránh |
| --- | --- | --- | --- |
| **Argon2id** | Memory `m`, passes/time `t`, parallelism `p` | Memory-hard, có thư viện/PHC tự mô tả | Cost quá cao gây OOM, cost quá thấp làm giảm bảo vệ |
| **scrypt** | `N`, `r`, `p`, salt, output length | Memory-hard; chi phí bộ nhớ xấp xỉ tăng theo `128·N·r` byte | Không kiểm tra `N,r,p` khi đọc verifier |
| **bcrypt** | Cost logarit, salt, variant | Hệ sinh thái lâu đời; format thường nhận diện được | **Giới hạn đầu vào thường 72 byte** ở các triển khai truyền thống, cắt âm thầm |
| **PBKDF2-HMAC** | PRF, iterations, salt, output length | Hữu ích khi cần tương thích/tuân thủ cụ thể | Dùng iterations thấp hoặc nhầm SHA nhanh một lần với PBKDF2 |

Không so sánh `t=3` của Argon2id với `cost=12` của bcrypt hay `iterations=600000` của PBKDF2 như thể chúng có cùng đơn vị. Cần **benchmark trên môi trường chạy thật**, cân đối thời gian verify, RAM, throughput, tải đồng thời và mức bảo vệ trước dò đoán ngoại tuyến.

**Không tự thiết kế KDF** bằng cách tự lặp SHA-256 hoặc nối salt theo công thức riêng. Dùng API password hashing cấp cao đã được kiểm thử và có cơ chế quản lý định dạng/tham số.

### Salt, pepper và khóa bí mật

- **Salt:** ngẫu nhiên, riêng cho mỗi phép tạo hash; thường lưu cùng verifier, **không bí mật**. API `PasswordHasher.hash()` tự sinh salt.
- **Pepper:** một bí mật bổ sung **tùy chọn** do server quản lý ngoài DB (ví dụ secret manager/HSM). Nó **không thay salt hoặc work factor**; cần thiết kế rõ key version, rotation, quyền truy cập và tình huống pepper bị mất.
- **Encryption key:** dùng để mã hóa/giải mã dữ liệu cần đọc lại; không phải một lựa chọn thay thế trực tiếp cho password verifier một chiều.

Đưa pepper vào thuật toán bằng cách tự nối chuỗi thiếu đánh giá có thể tạo lỗi encoding, ambiguity và migration. Nếu tổ chức yêu cầu pepper, sử dụng thiết kế đã được đánh giá, tài liệu hóa mọi bước tiền/hậu xử lý và thử nghiệm kế hoạch rotate key.

## 6. Chọn work factor và ngân sách tài nguyên

Trong các ví dụ Python phía dưới, cấu hình Argon2id minh họa:

```text
memory_cost = 65536 KiB  = 64 MiB
time_cost   = 3
parallelism = 1
hash_len    = 32 byte
salt_len    = 16 byte
```

**Đây là cấu hình thực hành, không phải thông số chuẩn bất biến.** Chọn cost theo hướng dẫn bảo mật hiện hành, ngân sách RAM/CPU và benchmark thực tế. Thay đổi chính sách cost phải có rollout, khả năng verify legacy và cơ chế rehash sau xác minh.

Ví dụ: nếu **80 phép KDF** cùng lúc cần 64 MiB vùng nhớ làm việc mỗi phép, bộ nhớ làm việc lý thuyết đã gần:

```text
80 × 64 MiB = 5120 MiB = 5 GiB
```

Chưa tính bộ nhớ Python/runtime, web worker, cache, DB connections và overhead thư viện. Khi nhận hàng nghìn request đăng nhập giả, chỉ một bộ hạn mức theo account **không đủ** vì kẻ tấn công có thể đổi hàng nghìn identifier khác nhau.

Thiết kế cần:

1. Rate limiting **trước KDF** theo nguồn đáng tin, attempted identifier, tenant và toàn hệ thống khi phù hợp.
2. Giới hạn **số verify/hash đồng thời** bằng worker pool/semaphore, kể cả dummy verification và password history.
3. Queue **có giới hạn**, timeout và backpressure; không persist plaintext password vào hàng đợi.
4. Giới hạn **input** và **cost từ verifier đã lưu** trước khi gọi thư viện.
5. Theo dõi p50/p95/p99, throughput, RAM peak, CPU throttling, OOM, false positive và sự cố limiter.

Khi dùng framework bất đồng bộ, một lệnh password KDF đồng bộ chạy trực tiếp trên event loop có thể ảnh hưởng các request khác. Offload vào một pool tin cậy có giới hạn là một lựa chọn, nhưng **offload không tự giải quyết quá tải RAM**; cần giới hạn đồng thời cả trong mỗi instance lẫn trên toàn cụm.

## 7. Unicode và encoding là một phần của hợp đồng password

Thư viện KDF cuối cùng xử lý **byte**, trong khi người dùng nhập mật khẩu Unicode. Hai biểu diễn nhìn gần giống nhau như `é` (U+00E9) và `e` + dấu sắc kết hợp (U+0065 U+0301) có thể tạo hai dãy UTF-8 khác nhau.

Một chính sách có thể là:

```text
input_policy = "utf8-nfc-v1"

password_unicode
    -> NFC (nếu policy quy định)
    -> encode UTF-8 nhất quán
    -> Argon2id/scrypt/bcrypt/PBKDF2
```

**Không âm thầm `strip()`, `lower()`, `casefold()`, bỏ dấu hoặc cắt password** như khi chuẩn hóa email. NFC xử lý canonical equivalence, **không** mặc nhiên làm chữ thường hoặc xóa khoảng trắng.

Nếu hệ thống legacy từng hash **raw UTF-8**, việc áp NFC ngay ở login sẽ làm một số mật khẩu cũ không khớp. Vì vậy nên lưu `input_policy` riêng theo credential: ví dụ `utf8-raw-v0` và `utf8-nfc-v1`. Chỉ chuyển đổi sau khi verify đúng theo chính sách cũ và rehash bằng chính sách mới; không sửa metadata rồi cho rằng hash đã được nâng cấp.

Giới hạn độ dài cần được đo bằng **UTF-8 byte** và chính sách bảo vệ input phù hợp; không dùng mỗi số ký tự người dùng nhìn thấy để đánh giá cost. Bcrypt truyền thống có giới hạn đầu vào khoảng **72 byte**, nên phải kiểm tra behavior của thư viện và tránh cắt im lặng.

## 8. Python: triển khai service Argon2id với kết quả có kiểu

Đoạn mã sau là **lõi service minh họa**, không có network/database. Nó chủ ý:

- Dùng `argon2-cffi.PasswordHasher`, sinh salt tự động.
- Áp NFC theo chính sách input có phiên bản.
- Kiểm tra **độ dài verifier, algorithm và giới hạn `m,t,p`** trước phép KDF.
- Trả kết quả `MATCH/MISMATCH/...` riêng biệt để orchestration xử lý.
- Đề xuất `needs_rehash` sau khi verify thành công.

**Cài đặt phụ thuộc ở dự án** bằng công cụ quản lý gói/lockfile và kiểm tra phiên bản được phê duyệt; ví dụ import giả định `argon2-cffi` đã có sẵn. Không cần ghi password ra file để chạy code.

```python
import re
import unicodedata
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


INPUT_POLICY = "utf8-nfc-v1"
MAX_PASSWORD_UTF8_BYTES = 4096  # Giới hạn LAB, phải đánh giá cho app.
MAX_VERIFIER_CHARS = 512

# Chỉ nhận format Argon2id PHC ở policy ví dụ. Parser minh họa,
# không thay thế toàn bộ parser/validation của thư viện.
ARGON2ID_PHC = re.compile(
    r"\$argon2id\$v=(?P<v>\d{1,3})"
    r"\$m=(?P<m>\d{1,8}),t=(?P<t>\d{1,3}),p=(?P<p>\d{1,2})"
    r"\$(?P<salt>[A-Za-z0-9+/]{22,86})"
    r"\$(?P<digest>[A-Za-z0-9+/]{22,86})"
)


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    INVALID_INPUT = "invalid_input"
    INVALID_VERIFIER = "invalid_verifier"
    UNSUPPORTED_VERIFIER = "unsupported_verifier"
    COST_REJECTED = "cost_rejected"
    VERIFY_ERROR = "verify_error"


@dataclass(frozen=True)
class CredentialVerifier:
    verifier: str
    input_policy: str


@dataclass(frozen=True)
class VerificationResult:
    status: VerifyStatus
    needs_rehash: bool = False

    @property
    def matched(self) -> bool:
        return self.status is VerifyStatus.MATCH


class PasswordInputError(ValueError):
    pass


class PasswordHashingService:
    def __init__(self):
        # Cấu hình LAB. Trong production lấy policy được duyệt,
        # benchmark và quản lý bằng cấu hình triển khai tin cậy.
        self._hasher = PasswordHasher(
            type=Type.ID,
            time_cost=3,
            memory_cost=65536,  # KiB = 64 MiB
            parallelism=1,
            hash_len=32,
            salt_len=16,
        )

    @staticmethod
    def _prepare(password: str) -> str:
        if not isinstance(password, str):
            raise PasswordInputError("invalid password input")

        # Kiểm tra trước normalize để tránh input quá lớn.
        try:
            raw_byte_length = len(password.encode("utf-8", errors="strict"))
        except UnicodeEncodeError as exc:
            raise PasswordInputError("invalid Unicode") from exc
        if raw_byte_length > MAX_PASSWORD_UTF8_BYTES:
            raise PasswordInputError("input too large")

        prepared = unicodedata.normalize("NFC", password)
        if len(prepared.encode("utf-8", errors="strict")) > MAX_PASSWORD_UTF8_BYTES:
            raise PasswordInputError("normalized input too large")
        return prepared

    @staticmethod
    def _preflight(verifier: str) -> VerifyStatus | None:
        if not isinstance(verifier, str) or len(verifier) > MAX_VERIFIER_CHARS:
            return VerifyStatus.INVALID_VERIFIER
        if not verifier.startswith("$argon2id$"):
            return VerifyStatus.UNSUPPORTED_VERIFIER

        matched = ARGON2ID_PHC.fullmatch(verifier)
        if matched is None:
            return VerifyStatus.INVALID_VERIFIER

        version = int(matched["v"])
        memory = int(matched["m"])    # KiB
        time_cost = int(matched["t"])
        parallelism = int(matched["p"])

        if version != 19:
            return VerifyStatus.UNSUPPORTED_VERIFIER

        # Resource policy cho LAB, không phải chuẩn chung.
        # Đọc legacy khác cost cần policy và dispatcher riêng.
        if not (
            8192 <= memory <= 262144
            and 1 <= time_cost <= 8
            and 1 <= parallelism <= 4
            and memory >= 8 * parallelism
        ):
            return VerifyStatus.COST_REJECTED
        return None

    def hash_new(self, password: str) -> CredentialVerifier:
        prepared = self._prepare(password)
        return CredentialVerifier(
            verifier=self._hasher.hash(prepared),
            input_policy=INPUT_POLICY,
        )

    def verify(
        self, candidate: str, stored: CredentialVerifier
    ) -> VerificationResult:
        if stored.input_policy != INPUT_POLICY:
            # Legacy input policies cần nhánh verify được kiểm thử,
            # KHÔNG tự thử NFC/RAW tùy ý đến khi trùng.
            return VerificationResult(VerifyStatus.UNSUPPORTED_VERIFIER)

        preflight = self._preflight(stored.verifier)
        if preflight is not None:
            return VerificationResult(preflight)

        try:
            prepared = self._prepare(candidate)
        except PasswordInputError:
            return VerificationResult(VerifyStatus.INVALID_INPUT)

        try:
            self._hasher.verify(stored.verifier, prepared)
            needs_rehash = self._hasher.check_needs_rehash(stored.verifier)
        except VerifyMismatchError:
            return VerificationResult(VerifyStatus.MISMATCH)
        except (InvalidHashError, VerificationError, ValueError):
            # Không coi hash sai định dạng/lỗi thư viện là password sai.
            return VerificationResult(VerifyStatus.VERIFY_ERROR)

        return VerificationResult(
            status=VerifyStatus.MATCH,
            needs_rehash=needs_rehash,
        )


service = PasswordHashingService()
credential = service.hash_new("MậtKhẩuVíDụ-ĐủDài!")
assert service.verify("MậtKhẩuVíDụ-ĐủDài!", credential).matched
assert service.verify("KhácMậtKhẩu", credential).status is VerifyStatus.MISMATCH
```

**Phạm vi của ví dụ:** service chỉ minh họa Argon2id và một input policy. Không nên dùng thẳng như một module production hoàn chỉnh. Phải bổ sung policy độ mạnh mật khẩu, blocklist, dịch vụ limiter, giới hạn worker, theo dõi lỗi, quản lý transaction, hỗ trợ legacy và kiểm thử tải. Giới hạn `MAX_PASSWORD_UTF8_BYTES`, `m,t,p` trong code **là lựa chọn LAB**, không phải thông số universal. Các verifier cũ nằm ngoài biên có thể cần một luồng legacy riêng được kiểm soát thay vì từ chối vĩnh viễn mà không có kế hoạch.

### Tại sao cần preflight trước verify?

Một verifier đã được lưu có thể bị hỏng bởi migration sai, corruption, lỗi lập trình hoặc bị sửa bởi đối tượng có quyền ghi DB. Nếu trường `m` chứa số khiến thư viện cố cấp phát hàng chục GiB RAM, một request đăng nhập có thể trở thành denial of service.

Preflight cần kiểm tra **thuật toán được phép, cấu trúc PHC, độ dài, các giá trị tham số và ngân sách tài nguyên** trước khi chạy KDF. Regex trong bài chỉ kiểm tra khung định dạng và tập ký tự; **thư viện Argon2id vẫn là bên xác minh định dạng/giá trị mật mã cuối cùng**. Muốn production-grade phải đánh giá thêm phiên bản, độ dài byte salt/hash sau giải mã, encoding canonical và các biến thể legacy được cho phép.

**Không phản hồi cho người chưa xác thực** thông tin “đúng account nhưng hash bị lỗi” hay “user này dùng bcrypt cost 10”. Đó là thông tin nội bộ và có thể tạo account enumeration.

## 9. Kiểm tra kết quả service và phân biệt lỗi

| `VerifyStatus` | Ý nghĩa nội bộ | Cách xử lý ở orchestration |
| --- | --- | --- |
| `MATCH` | Mật khẩu ứng viên khớp verifier hiện tại | Tiếp tục kiểm tra account state, MFA, rate policy, cấp session nếu đủ |
| `MISMATCH` | Có verifier hợp lệ nhưng mật khẩu không đúng | Từ chối chung, ghi nhận failed attempt |
| `INVALID_INPUT` | Input không hợp lệ hoặc vượt giới hạn | Từ chối phù hợp, không log input |
| `INVALID_VERIFIER` | Cấu trúc/độ dài không hợp lệ | Fail closed, ghi mã lỗi kỹ thuật và kiểm tra dữ liệu |
| `UNSUPPORTED_VERIFIER` | Không phải Argon2id/policy hiện hỗ trợ | Dispatch sang legacy **được phép** hoặc recovery |
| `COST_REJECTED` | Cost nằm ngoài ngân sách cho phép | Fail closed, cảnh báo tài nguyên; không thử hash nhanh |
| `VERIFY_ERROR` | Lỗi thư viện, parser hoặc verifier trong quá trình xác minh | Fail closed, tách sự cố vận hành khỏi sai password |

**Phản hồi API công khai không cần phản ánh 1:1 mọi mã nội bộ.** Ví dụ với đăng nhập chưa có quyền, thông báo chung “Thông tin đăng nhập không hợp lệ” thường tránh tiết lộ account có tồn tại. Sự cố phụ thuộc hạ tầng có thể được phản hồi lỗi tạm thời phù hợp; nội bộ phải biết khác biệt để không thống kê hỏng dữ liệu thành “mật khẩu sai” hoặc tự động khóa tài khoản nhầm.

### Ngoại lệ của `argon2-cffi`

- `VerifyMismatchError` biểu thị password không khớp và là một dạng `VerificationError`.
- `InvalidHashError` biểu thị format/verifier không hợp lệ.
- `VerificationError` rộng hơn mismatch, có thể liên quan đến vấn đề xác minh khác.

**Bắt ngoại lệ cụ thể trước ngoại lệ rộng**. Tránh viết:

```python
try:
    ph.verify(stored, candidate)
except VerificationError:
    # SAI nếu muốn phân biệt corruption và sai password:
    return "WRONG_PASSWORD"
```

Việc tất cả các lỗi đều fail closed là tốt, nhưng **phân loại nội bộ phải chính xác** để điều tra sự cố và không tạo bypass “nếu hash lỗi thì bỏ qua mật khẩu”.

## 10. Tích hợp luồng đăng ký: hash trước khi INSERT

Trong đăng ký tài khoản, hệ thống cần kiểm tra chính sách và giới hạn abuse **trước** khi chạy KDF tốn CPU/RAM; lưu **verifier**, không lưu mật khẩu rõ vào một bảng tạm rồi batch hash sau.

```text
POST /register qua HTTPS
  -> validate payload/identifier/password và rate limit
  -> kiểm tra mật khẩu phổ biến/bị lộ theo policy
  -> service.hash_new(password)
  -> DB transaction INSERT account + verifier + input_policy
  -> UNIQUE constraint chống trùng identifier
  -> phát token xác minh email (không chứa password)
  -> phản hồi không chứa verifier
```

**Cần database UNIQUE constraint**, không dựa vào “SELECT email chưa tồn tại” để tránh race. Nếu đã hash xong nhưng INSERT thất bại, không ghi plaintext ở queue/cache để thử lại. Có thể thực hiện KDF **trước khi mở transaction DB ngắn**, tránh giữ lock lâu trong suốt phép hash.

### Bảng credential minh họa

```sql
-- Ví dụ PostgreSQL, không phải schema duy nhất.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    verifier TEXT NOT NULL,
    input_policy VARCHAR(40) NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Lệnh INSERT ở application dùng parameter binding.
-- KHÔNG có cột plaintext_password, temporary_plaintext hoặc debug_password.
```

Thực tế, tổ chức có thể dùng bảng account riêng, version để theo dõi các factor hoặc schema event-driven. Quan trọng là **chỉ lưu những trường cần cho verify và lifecycle**, phân quyền đọc verifier, kiểm soát export/backup và không đưa trường này vào serializer trả ra client.

## 11. Tích hợp luồng đăng nhập: verify không đồng nghĩa cấp phiên

Một đường đăng nhập đúng thứ tự thường gồm:

1. Nhận request qua HTTPS, kiểm tra input và xác định IP từ proxy tin cậy.
2. Rate limit **trước KDF** theo nguồn, attempted identifier và ngân sách toàn dịch vụ.
3. Lookup account/credential theo định danh đã chuẩn hóa. **Không áp chuẩn hóa identifier lên password**.
4. Preflight format/cost trước verify.
5. Gọi `verify_password` và xử lý mã trạng thái nội bộ.
6. Khi password khớp, kiểm tra account state, forced-change flag, MFA/step-up, rủi ro thiết bị.
7. Chỉ cấp session/full token sau khi **đủ toàn bộ chính sách xác thực**.
8. Nếu đủ điều kiện rehash, cập nhật verifier bằng CAS, không để rehash ghi đè password đã đổi.

```mermaid
flowchart TD
    A[POST login] --> B[Rate limit + kiểm tra input]
    B --> C[Lookup account/credential]
    C --> D[Verifier preflight + KDF resource budget]
    D --> E[PasswordHashingService.verify]
    E --> F{Result}
    F -->|MISMATCH| G[Từ chối chung, ghi nhận thất bại]
    F -->|INVALID/UNSUPPORTED/ERROR| H[Fail closed, mã lỗi nội bộ]
    F -->|MATCH| I[Kiểm tra trạng thái account]
    I --> J[MFA / step-up / rủi ro]
    J --> K{Hoàn tất chính sách?}
    K -->|Không| L[Không cấp full session]
    K -->|Có| M[Cấp session, xử lý nâng cấp hash nếu cần]
```

### Account không tồn tại và timing

Nếu account không tồn tại được từ chối ngay còn account có thật luôn chạy Argon2id, thời gian phản hồi có thể tiết lộ sự tồn tại. Một số hệ thống dùng **dummy verifier hợp lệ được chuẩn bị trước** để làm giảm chênh lệch, nhưng:

- Dummy KDF vẫn tốn CPU/RAM, nên phải chịu **cùng rate limiting và concurrency limit**.
- Không tạo dummy hash mới ngẫu nhiên cho mỗi request.
- Không hứa API “constant-time tuyệt đối”: DB/cache/network, KDF cost cũ/mới và scheduler vẫn tạo biến động.
- Cần kiểm thử enumeration qua cả thông điệp, status code, timing, rate-limit key và error path.

MFA không thay thế password hashing; password đúng cũng không tự đủ để bypass MFA. Nếu người dùng đăng nhập bằng password đã bị lộ, quy trình cưỡng chế thay password phải có bằng chứng độc lập theo threat model thay vì cho bất kỳ người biết password cũ tự chiếm quyền.

## 12. Thay/đặt lại mật khẩu: dùng cùng service, khác quyền thực hiện

Password hashing service có thể dùng lại để sinh verifier trong:

- **Change password:** user đang đăng nhập, có reauthentication/step-up phù hợp, có thể cần verify password hiện tại.
- **Reset password:** người dùng hoàn thành một luồng recovery có token/grant đúng account, purpose, TTL, single-use.
- **Forced change:** account bị hạn chế vì password có nguy cơ lộ; không cho password bị lộ là bằng chứng độc lập duy nhất để tự gỡ cưỡng chế.
- **Initial enrollment:** người dùng hoàn tất invitation/enrollment token có chứng cứ gắn account.

Những luồng này **không có cùng quyền**, dù cùng gọi `hash_new`. Controller không được cho client tự khai `purpose="reset"` rồi bỏ qua xác minh quyền; scope/grant phải được xác định và kiểm tra phía server.

Khi hoàn tất:

1. Đã xác minh **đúng tài khoản và đúng mục đích**.
2. Password mới được kiểm tra policy, blocklist, Unicode/byte.
3. Tạo verifier mới và **salt mới** bằng service.
4. Cập nhật verifier cùng credential version, trạng thái reset/forced-change và token/grant trong **transaction/CAS**.
5. Xử lý thu hồi session/refresh token và thông báo qua outbox/audit.

**Không lưu plaintext password trong recovery case, support ticket, queue hoặc email.** Password KDF không thể “giải mã” để đọc lại mật khẩu cũ; nếu quên, dùng reset có chứng cứ thay vì gửi lại password.

## 13. Rehash khi nâng work factor hoặc chuyển thuật toán

Khi tăng cost Argon2id hoặc chuyển từ bcrypt/scrypt/PBKDF2 sang Argon2id, verifier đã lưu **không tự đổi**. Quy trình *lazy rehash* hợp lý:

```text
1. Lookup credential đã lưu và input_policy.
2. Verify đúng bằng algorithm/cost/salt cũ.
3. Nếu password đúng và policy mới hơn:
   - chuẩn bị input theo chính sách hiện hành;
   - hash mới bằng salt mới và cost hiện hành;
   - CAS UPDATE verifier + input_policy theo version cũ.
4. Nếu CAS fail: KHÔNG ghi đè; đã có thay đổi đồng thời.
5. Không đánh dấu "người dùng đã đổi password" chỉ vì rehash.
```

**Không thể “nâng” salt hoặc cost bằng cách sửa chuỗi PHC.** Phải thực hiện KDF mới từ password ứng viên đã xác minh đúng.

### SQL cập nhật có điều kiện

```sql
UPDATE password_credentials
SET verifier = :new_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :old_credential_version
  AND verifier = :old_verifier
RETURNING credential_version;
```

Nếu UPDATE trả **0 dòng**, luồng rehash không được lặp lại một cách mù quáng hay bỏ điều kiện: có thể password đã được đổi ở request khác. Nếu transaction commit thành công, không cần cập nhật `password_changed_at` vì user **không thay mật khẩu**, chỉ thay cách lưu verifier.

Trong hệ thống có `password_change_required` hoặc security-event version, việc nâng hash **không được xóa các cờ cưỡng chế đổi mật khẩu**, không được tự đổi trạng thái MFA và không làm yếu cơ chế thu hồi phiên.

### Đăng nhập và đổi mật khẩu xảy ra đồng thời

```mermaid
sequenceDiagram
    participant Login
    participant DB
    participant Change
    Login->>DB: Read verifier H0, version 10
    Change->>DB: Read verifier H0, version 10
    Login->>Login: Verify password đúng và chuẩn bị rehash H1
    Change->>Change: Verify quyền đổi, hash password mới H2
    Change->>DB: CAS version 10 -> H2, version 11
    DB-->>Change: Commit thành công
    Login->>DB: CAS version 10 -> H1
    DB-->>Login: 0 dòng, conflict
    Note over Login,DB: Không ghi H1 đè lên mật khẩu mới H2
```

Nếu password cũ được verify trước khi account đổi mật khẩu và login request còn tiếp diễn, **MFA/session orchestration phải kiểm tra trạng thái/epoch** theo policy để không phát sinh phiên mới từ một trạng thái xác thực đã stale. CAS chỉ bảo vệ bản ghi verifier, không tự bảo vệ session.

## 14. Legacy verifier dispatcher và migration nhiều thuật toán

Nhiều ứng dụng có kho user qua nhiều đời:

```text
$argon2id$...          -> Argon2id
$2b$... hoặc $2a$...  -> bcrypt variant đã được phép
<app-defined scrypt>   -> scrypt params + salt + hash
<app-defined pbkdf2>   -> PRF + iterations + salt + hash
```

Không phải mọi định dạng scrypt/PBKDF2 đều có một PHC chuẩn thống nhất giữa các thư viện; **phải tài liệu hóa format thực tế đã dùng**, không đoán từ tên trường. Với bcrypt, phải biết biến thể, encoding và cách xử lý đầu vào dài trong thư viện lịch sử.

Thiết kế một bộ **dispatcher theo allowlist**:

```text
verify(stored_credential, password_candidate):
    algorithm = parse_stored_algorithm(stored_credential.verifier)
    if algorithm not in ALLOWED_LEGACY_AND_CURRENT:
        return UNSUPPORTED_VERIFIER
    if not bounds_ok(algorithm, stored_params):
        return COST_REJECTED
    prepared = apply_record_input_policy(candidate)
    result = verifier_for(algorithm).verify(prepared, stored_verifier)
    if result MATCH and needs_migration:
        recommend rehash with current Argon2id policy
    return result
```

**Algorithm identifier đến từ bản ghi được quản lý bởi server**, không phải parameter do client gửi. Đừng fallback từ verifier lỗi sang `SHA-256(password)` hoặc thử mọi thuật toán đến khi một hash khớp: đó là đường downgrade dễ bị khai thác và tăng KDF/DoS.

### Ví dụ PBKDF2-HMAC verify cho một format legacy rõ ràng

Đoạn mã dưới là **ví dụ ở tầng adapter**, giả định ứng dụng đã đọc một record đáng tin có PRF=HMAC-SHA256, salt/derived key dạng byte và iterations được lưu:

```python
import hashlib
import hmac


def verify_legacy_pbkdf2_sha256(
    password_bytes: bytes,
    *,
    salt: bytes,
    stored_derived_key: bytes,
    iterations: int,
) -> bool:
    # Tham số là allowlist/resource policy VÍ DỤ.
    # Giới hạn cũ hơn/quá thấp phải được đánh giá migration riêng.
    if not 100_000 <= iterations <= 2_000_000:
        raise ValueError("unsupported PBKDF2 cost")
    if not 16 <= len(salt) <= 64:
        raise ValueError("invalid salt")
    if len(stored_derived_key) != 32:
        raise ValueError("invalid derived-key length")

    candidate_key = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(candidate_key, stored_derived_key)
```

**Không tự xem code này là một verifier format đầy đủ:** adapter phải parse đúng dữ liệu lịch sử, giới hạn chi phí trước KDF, xử lý input normalization theo record, cập nhật lịch sử nếu policy cho phép, và **không** tự tạo salt mới khi verify.

Với scrypt, tham số `N,r,p` có ảnh hưởng memory/CPU; với bcrypt, cần xử lý giới hạn thường 72 byte và biến thể prefix theo thư viện. Cần kiểm chứng hành vi thực tế của thư viện legacy trước khi migrate; không âm thầm cắt hoặc prehash dữ liệu theo cách mới.

## 15. Pepper, secret management và rotation

Pepper là một bí mật tùy chọn giúp giảm tác hại khi **chỉ có DB verifier bị lộ** mà secret server chưa bị lộ. Nhưng nó tạo thêm phụ thuộc vận hành:

- **Quyền truy cập:** pepper ở secret manager/HSM, không đặt cùng bản sao DB, không log và không hard-code.
- **Định dạng:** service phải biết đã dùng phiên bản pepper nào; khi dùng HMAC hoặc cấu trúc tiền/hậu xử lý, phải có thiết kế được đánh giá, cùng encoding/order.
- **Rotation:** nếu mất pepper cũ và không còn cách verify, có thể phải yêu cầu reset mật khẩu; không thể biến mọi hash cũ sang pepper mới bằng sửa metadata.
- **Availability:** secret manager lỗi không được làm hệ thống bỏ qua pepper hoặc fallback sang hash nhanh “để login được”.
- **Threat model:** nếu kẻ tấn công chiếm cả app và secret manager, pepper không phải lớp bảo vệ độc lập vô điều kiện.

**Salt vẫn cần ngẫu nhiên riêng từng mật khẩu** dù hệ thống dùng pepper. Không đánh đồng pepper với salt do client cung cấp hoặc “secret key” để mã hóa có thể giải ngược.

Nếu chưa có nhu cầu rõ, một thiết kế Argon2id đúng, salt riêng, cost được benchmark và bảo vệ DB/log/session thường tốt hơn việc tự chế cơ chế pepper phức tạp gây hỏng tương thích.

## 16. Rate limiting và phòng chống account enumeration

Password hashing cố tình tốn tài nguyên; endpoint auth tiếp xúc Internet là nơi đối tượng tấn công có thể ép máy chủ chạy KDF. Một policy thực tế thường cần:

| Lớp | Điều cần đạt |
| --- | --- |
| Theo IP/prefix **đáng tin** | Giảm burst; không tin `X-Forwarded-For` từ client chưa qua proxy tin cậy |
| Theo attempted identifier | Giảm dò đoán một account từ nhiều IP; áp dụng cả identifier không tồn tại |
| Theo account/tenant/global | Chống spraying và tải phân tán, tránh khóa toàn tenant quá cứng |
| Số KDF đang chạy | Giữ ngân sách CPU/RAM dù request được nhiều limiter độc lập cho qua |
| Theo MFA/reset/recovery | Giới hạn thử OTP, gửi mail và token; không coi password đúng là full authentication |
| Theo dependency | Bảo vệ Redis, DB, secret manager, API provider khi lỗi |

**Không chỉ đếm password sai sau verify**: request với một tài khoản không tồn tại, một tài khoản có thật hoặc một password **đúng** nhưng chưa qua MFA vẫn phải chịu admission limit trước khi tiêu tài nguyên.

Trường hợp dùng dummy verifier để hạn chế timing enumeration không có nghĩa đã đảm bảo thời gian hằng số. Cần thử trên traffic thật, kiểm soát lỗi account không tồn tại và tài khoản có hash malformed, tránh đưa tình trạng algorithm/version trong phản hồi.

Không nên dùng khóa cứng tài khoản kéo dài chỉ sau vài lần nhập sai: kẻ xấu có thể cố tình làm nạn nhân bị lockout. Ưu tiên giãn nhịp có kiểm soát, step-up và đường recovery an toàn, kết hợp quan sát false positive khi người dùng chung NAT.

## 17. Dependency injection, cấu hình và bảo vệ secret

Không nên để nhiều controller tự khởi tạo `PasswordHasher` với tham số tùy ý. Hãy tạo **một cấu hình policy được kiểm soát** và inject service:

```text
AuthCompositionRoot:
    PolicyStore (được duyệt, versioned)
      -> PasswordHashingService
      -> CredentialRepository
      -> Login / Registration / PasswordChange / Reset orchestrators
      -> RateLimiter / KDFWorkerBudget / MFA / SessionManager
```

Một số kiểm soát:

1. **Cấu hình cost** phải có review và deployment plan; không để client gửi `m,t,p` hoặc `algorithm=md5` để chọn đường verify.
2. **Versioning:** chính sách mới tạo hash phải được mọi node biết cách verify trước khi rollout. Với multi-node, rollout theo thứ tự tương thích.
3. **Feature flag:** nếu cần di chuyển legacy, gắn cờ khả năng rehash, đo lỗi và rollback ở tầng orchestration; rollback không được làm mất khả năng đọc verifier mới.
4. **Secret manager:** chỉ sử dụng cho pepper/keys (nếu có), không để lộ trong environment dump hay log. Salt thông thường không cần secret manager.
5. **Quyền DB:** auth service có quyền phù hợp trên credential; các dịch vụ profile/reporting không cần đọc verifier.
6. **Không cache plaintext password** ở Redis/session; nếu có cache credential, phải xác định TTL/consistency/security risk và không mở rộng nơi bị lộ hash không cần thiết.
7. **Thư viện:** pin phiên bản, theo dõi cảnh báo bảo mật, test nâng cấp API/format và policy trước khi deploy.

Không đưa mọi logic vào một “god service”. Password hashing service nên **thuần logic mật mã** ở mức có thể, còn quyết định cấp quyền/session nằm ở orchestration và transaction ở repository.

## 18. Observability: đo thành công mà không lộ password

Metrics và log giúp đánh giá cost, lỗi thư viện, sự cố migration. Nhưng logging sai có thể làm hỏng mọi nỗ lực không lưu plaintext.

| Chỉ số/sự kiện nội bộ | Có ích cho | Dữ liệu **không** được ghi |
| --- | --- | --- |
| `password_verify_duration_ms` p50/p95/p99 | Benchmark và SLO | Password hoặc input bytes |
| `password_hash_duration_ms` | Cost rollout | Plaintext và full verifier |
| `verification_status_count` theo mã lỗi | Nhận diện malformed/cost issue | Username rõ rộng rãi nếu không cần |
| `needs_rehash_total` / `rehash_cas_conflict` | Tiến độ migration và race | Hash cũ/mới trong log |
| `kdf_concurrency` / `queue_depth` | Bảo vệ OOM và timeout | Payload chứa password |
| `unsupported_algorithm_count` | Dữ liệu legacy bất ngờ | Nội dung verifier full |
| `rate_limit_denied_total` | Phát hiện brute force/stuffing | OTP, reset token |
| `credential_change_event` | Audit quyền đổi và phục hồi | Mật khẩu cũ/mới, pepper |

**Không log** `repr(password)`, request body đăng nhập, password verifier, salt+hash dưới dạng PHC đầy đủ, OTP hay reset token. Nếu cần theo dõi đối tượng, dùng account ID nội bộ đã được phân quyền hoặc khóa giả danh (ví dụ HMAC), có retention và quyền truy cập rõ ràng.

Tránh đưa exception string từ thư viện KDF trực tiếp vào response hoặc công cụ giám sát chưa redact; có thể có nội dung từ verifier/payload tùy lớp bọc. Sử dụng **mã lỗi chuẩn hóa** và correlation ID.

## 19. Kiểm thử service: property, integration và tải

Việc hai lần gọi `hash()` trả chuỗi khác nhau **không chứng minh có lỗi**: salt ngẫu nhiên làm verifier khác nhau dù password giống. Điều cần kiểm thử là **cùng password phải verify đúng dưới verifier đã lưu**, password sai thất bại và trạng thái lỗi không tạo đường bypass.

### Unit test Python cho lõi minh họa

```python
def test_same_password_creates_distinct_verifiers():
    svc = PasswordHashingService()
    first = svc.hash_new("MậtKhẩuDàiDùngChoTest123!")
    second = svc.hash_new("MậtKhẩuDàiDùngChoTest123!")
    assert first.verifier != second.verifier
    assert svc.verify("MậtKhẩuDàiDùngChoTest123!", first).matched
    assert svc.verify("MậtKhẩuDàiDùngChoTest123!", second).matched


def test_wrong_password_and_invalid_format():
    svc = PasswordHashingService()
    valid = svc.hash_new("AnotherLongPassword123!")
    assert svc.verify("wrong", valid).status is VerifyStatus.MISMATCH
    corrupted = CredentialVerifier(
        verifier="$argon2id$not-a-valid-phc",
        input_policy=INPUT_POLICY,
    )
    assert svc.verify("anything", corrupted).status is VerifyStatus.INVALID_VERIFIER


def test_cost_limit_before_kdf():
    svc = PasswordHashingService()
    forged = CredentialVerifier(
        verifier=(
            "$argon2id$v=19$m=99999999,t=3,p=1$"
            "AAAAAAAAAAAAAAAAAAAAAA$BBBBBBBBBBBBBBBBBBBBBB"
        ),
        input_policy=INPUT_POLICY,
    )
    assert svc.verify("anything", forged).status is VerifyStatus.COST_REJECTED


def test_unicode_nfc():
    svc = PasswordHashingService()
    first = svc.hash_new("MotKhau_\u00e9_DuDai")
    assert svc.verify("MotKhau_e\u0301_DuDai", first).matched
```

**Không chạy benchmark tải bằng dữ liệu mật khẩu thật.** Những test ở trên dùng chuỗi tổng hợp. Khi tích hợp, cần kiểm thử thêm trạng thái database, thư viện legacy, lỗi HSM/Redis, forced-change, MFA và rollback.

### Bộ tình huống kiểm thử tích hợp

```text
01. Đăng ký hợp lệ -> DB chỉ có verifier + input_policy, không plaintext.
02. Đăng ký cùng email đồng thời -> UNIQUE constraint chặn bản ghi trùng.
03. Hai lần hash cùng password -> verifier khác salt, đều verify đúng.
04. Password sai -> MISMATCH, không cấp session, không rehash.
05. Verifier PHC malformed -> INVALID, fail closed, cảnh báo nội bộ.
06. Verifier có m/t/p cực lớn -> COST_REJECTED trước phép KDF.
07. Algorithm không được hỗ trợ -> UNSUPPORTED, không fallback SHA-256.
08. Unicode NFC equivalent -> verify đúng theo stored input policy.
09. Credential legacy raw -> verify theo raw, migrate sau match bằng CAS.
10. bcrypt password vượt 72 byte -> xử lý theo policy legacy, không cắt ẩn.
11. PBKDF2 iterations bất thường -> từ chối trước KDF hoặc policy legacy.
12. Account không tồn tại -> không lộ account qua response/timing rõ ràng.
13. Password đúng nhưng MFA chưa xong -> KHÔNG full session.
14. Login rehash và đổi mật khẩu đồng thời -> CAS không ghi đè mật khẩu mới.
15. Forced-change flag đang bật -> lazy rehash không xóa cờ.
16. Recovery grant sai account/purpose/hết hạn -> không đổi verifier.
17. Reset token đã dùng, hai request cạnh tranh -> chỉ một transaction commit.
18. Redis rate limiter lỗi -> chính sách giảm tải không mở KDF vô hạn.
19. Nhiều verify đồng thời -> worker pool bounded, không OOM.
20. Full verifier, password, OTP, pepper trong log -> tuyệt đối không xuất hiện.
21. Nâng cost Argon2id -> needs_rehash đúng sau verify thành công.
22. Repo CAS thất bại -> không lặp ghi không điều kiện.
23. Đổi password -> session/token cũ thu hồi theo chính sách.
24. Rollout nhiều node -> node cũ vẫn verify được format mới nếu được phép.
25. Secret manager/DB tạm lỗi -> không bypass KDF/pepper/proof.
26. API response -> không trả password, verifier hoặc metadata nhạy cảm.
```

## 20. Tình huống ứng dụng thực tế

### Tình huống A — Mỗi endpoint dùng một thuật toán khác nhau

Đăng ký dùng bcrypt cost 10, đổi mật khẩu dùng SHA-256 một vòng, reset dùng Argon2id. Một số account bị hạ bảo mật sau khi đổi password.

**Cách xử lý:** mọi luồng tạo verifier mới phải gọi một password hashing service/config hiện hành; chỉ adapter verify legacy có quyền đọc format cũ. Không để controller chọn “thuật toán rẻ hơn” từ request.

### Tình huống B — Nâng Argon2id cost làm đăng nhập quá tải

Đội vận hành tăng memory cost mà không benchmark tổng số request đồng thời. Máy chủ OOM khi có nhiều login.

**Cách xử lý:** benchmark single-request và concurrent workloads, giới hạn số KDF và queue, rollout có số liệu, giữ khả năng verify hash cũ. Không tự chuyển về SHA-256 để cứu hiệu năng.

### Tình huống C — Hash lỗi vẫn cho đăng nhập vì muốn “trải nghiệm tốt”

Một verifier bị corruption. Code bắt mọi ngoại lệ rồi coi là tài khoản chưa có password, tạo session để người dùng sửa.

**Cách xử lý:** fail closed; phân biệt `INVALID_VERIFIER` với `MISMATCH` trong telemetry, hướng người dùng sang recovery đủ bằng chứng, không cấp quyền đăng nhập từ dữ liệu hỏng.

### Tình huống D — Legacy bcrypt bị cắt 72 byte

Một người dùng có passphrase rất dài. Hệ thống mới dùng Argon2id nhưng adapter bcrypt cũ vẫn nhận/cắt đầu vào khác trước.

**Cách xử lý:** kiểm tra behavior của thư viện legacy và policy encoding thực tế; không âm thầm thay prehash hoặc truncation. Sau verify hợp lệ, migrate sang Argon2id với input policy rõ ràng.

### Tình huống E — Login rehash ghi đè password reset

Login đọc H0 và đang tính hash mới H1 để tăng cost. Song song, người dùng reset và lưu H2.

**Cách xử lý:** login rehash dùng CAS theo credential version và verifier cũ; nếu reset đã commit, rehash bị từ chối. Không ép H1 ghi lại bằng UPDATE không điều kiện.

### Tình huống F — Hash được đưa vào log vì “không phải plaintext”

Một developer log toàn chuỗi PHC để debug; log có nhiều người xem và được lưu dài ngày.

**Cách xử lý:** PHC verifier vẫn có giá trị cho dò đoán ngoại tuyến. Chỉ log error code, algorithm family nếu thật sự cần và không gắn với tài khoản rõ ràng ở nơi quyền rộng. Không log full salt+hash.

### Tình huống G — Password hashing được tách thành microservice

Hệ thống thêm một HTTP hashing service và vô tình bật request-body tracing; plaintext đi qua nhiều lớp.

**Cách xử lý:** đánh giá lại boundary. Có thể dùng thư viện nội bộ; nếu cần service mạng, dùng kênh xác thực/mã hóa giữa service, chống log payload, giới hạn quyền và telemetry, kiểm tra bảo vệ khi lỗi.

### Tình huống H — Một tài khoản có password bị lộ nhưng đã rehash

Hệ thống phát hiện mật khẩu đang dùng nằm trong kho bị lộ. Worker rehash sang cost cao hơn rồi xóa cờ buộc đổi.

**Cách xử lý:** rehash cùng password không thay bí mật đã biết. Cần password **mới** và recovery/step-up đủ quyền, chứ không tự gỡ trạng thái forced-change.

### Tình huống I — Thêm pepper nhưng không có kế hoạch rotation

Ứng dụng đưa một chuỗi pepper vào secret manager mà không lưu key version. Khi xoay key, không thể verify tài khoản cũ.

**Cách xử lý:** chỉ áp pepper theo thiết kế có version, khả năng verify legacy có kiểm soát và kế hoạch recovery nếu mất secret; không fallback plaintext/hash nhanh khi key lỗi.

### Tình huống J — Multi-tenant cùng IP sau NAT

Rate limit chỉ theo IP quá chặt khiến hàng nghìn nhân viên chung mạng bị chặn, trong khi botnet phân tán vẫn thử được nhiều account.

**Cách xử lý:** kết hợp nhiều khóa giới hạn, quan sát false positive và concurrency KDF, kiểm tra IP từ proxy tin cậy. Password hashing service không nên tự quyết định IP risk, nhưng orchestration phải giới hạn trước khi gọi nó.

## 21. Bảng kiểm production readiness

| Câu hỏi | Điều kiện đạt |
| --- | --- |
| Các luồng tạo verifier đều dùng một API policy chung? | Register/change/reset/enrollment không tự hash riêng |
| Thư viện password hashing được bảo trì và pin version? | Không tự triển khai KDF, có kiểm thử nâng cấp |
| Salt riêng được tạo bằng CSPRNG? | Hash mới sinh salt mới, lưu kèm verifier |
| Metadata algorithm/version/cost/input policy có đầy đủ? | Mỗi verifier được đọc/xác minh đúng |
| Argon2id cost được benchmark dưới tải thật? | Có dữ liệu p95/p99, RAM peak, KDF concurrency |
| Có kiểm soát raw input và Unicode policy? | Không trim/lower/cắt password âm thầm |
| Có preflight cost/format trước KDF? | Verifier hỏng/cost bất thường không gây OOM |
| Có phân biệt mismatch, invalid, unsupported, dependency? | Fail closed, telemetry đúng và response không lộ account |
| Có hỗ trợ bcrypt/scrypt/PBKDF2 legacy có kiểm soát? | Dispatcher allowlist, giới hạn tài nguyên và migration plan |
| Có rehash chỉ sau verify đúng và CAS? | Không tự sửa metadata, không ghi đè password mới |
| Có rate limit và worker/queue KDF bounded? | Không cho brute force/DoS gây quá tải |
| Có MFA/session/recovery policy tách khỏi hash? | MATCH không tự tạo full session |
| Có chống log/queue/cache chứa plaintext? | Không persist password ở hệ thống phụ |
| Có bảo vệ cả verifier và backup? | DB ACL, audit, retention, không trả hash cho client |
| Nếu dùng pepper, có secret manager và rotation? | Không hard-code, không mất khả năng verify đột ngột |
| Có schema/transaction chống race trên đổi/reset không? | Verifier, version, grant và audit/outbox nhất quán |
| Có test Unicode, malformed PHC, legacy và race? | Unit/integration/security tests có test vectors |
| Có giám sát lỗi thư viện, KDF memory và rehash? | Metrics không chứa password/hash/OTP |
| Có cơ chế rollback deployment tương thích với hash mới? | Node cũ không phá/không từ chối format được phê duyệt |
| Có tài liệu phục hồi account khi verifier hỏng? | Không bypass password verification để “tự sửa” |

## 22. Ghi nhớ

- **Password hashing service là ranh giới dùng chung** cho tạo và xác minh password verifier; nó không thay thế rate limiting, MFA, session hay xác minh quyền đổi password.
- **Argon2id** thường là lựa chọn ưu tiên cho hệ thống mới khi phù hợp; bcrypt, scrypt và PBKDF2 cần **adapter legacy** đúng format/cost, không downgrade sang SHA-256 đơn lẻ.
- **Salt ngẫu nhiên riêng, work factor và input policy** là một phần của dữ liệu xác minh. PHC chứa algorithm/cost/salt/hash, còn Unicode normalization có thể cần metadata ứng dụng riêng.
- **Không lưu plaintext hoặc log full verifier**. Mật khẩu rõ chỉ nên tồn tại trong phạm vi xử lý tin cậy cần thiết, không vào cache/queue/analytics.
- **Kiểm tra cấu trúc và ngân sách cost trước KDF; giới hạn số phép chạy đồng thời** để chống cạn CPU/RAM do request online hoặc verifier bị hỏng.
- **MATCH là một bước của đăng nhập, không phải full authentication**. Phải còn account state, MFA/step-up và kiểm soát phiên.
- **Rehash sau verify đúng và cập nhật bằng CAS**; không đổi metadata hash cũ, không xóa cờ forced-change và không ghi đè mật khẩu vừa được reset.
- **Thiết kế có thể kiểm thử và vận hành:** API kết quả có kiểu, policy versioned, benchmark, unit/integration tests, telemetry tối thiểu và quy trình migration.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): thuật toán, salt, pepper, work factor, rehash và lưu verifier.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ đăng nhập, reauthentication, chống enumeration và MFA.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token recovery, thay password và ngăn lạm dụng reset.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier, Unicode, bảo vệ chống thử đoán và vòng đời xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, memory hardness và các tham số.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): cấu hình và đặc tính KDF memory-hard scrypt.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salt, PRF và iterations.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `PasswordHasher.hash()`, `verify()`, `check_needs_rehash()` và các ngoại lệ.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): API `pbkdf2_hmac` và `scrypt` dùng khi thực thi adapter theo chính sách.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): Unicode normalization forms và canonical equivalence.
