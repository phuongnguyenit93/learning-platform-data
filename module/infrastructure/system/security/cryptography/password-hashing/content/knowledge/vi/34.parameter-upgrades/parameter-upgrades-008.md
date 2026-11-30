# Rollback tham số password hashing: quay lại cấu hình mà không làm hỏng verifier

Hệ thống đang lưu mật khẩu với **Argon2id** và muốn tăng memory cost để bảo vệ tốt hơn trước **dò đoán ngoại tuyến**. Đội kỹ thuật thử cấu hình mới trên một phần lưu lượng. Sau khi triển khai, một số pod vượt giới hạn RAM, thời gian đăng nhập p99 tăng mạnh và tỷ lệ lỗi 503 xuất hiện. Cần **rollback tham số** để khôi phục dịch vụ. Nhưng trong thời gian canary, nhiều password verifier mới đã được ghi với memory cost cao hơn.

Nếu chỉ sửa biến cấu hình về giá trị cũ, những verifier đã được tạo với tham số mới **không tự quay lại**. Nếu quay về phiên bản ứng dụng cũ không đủ RAM hoặc không hiểu định dạng mới, người dùng có thể không đăng nhập được. Ngược lại, nếu cứ gặp một hash có tham số khác rồi tự động rehash theo cấu hình rollback, hệ thống có thể **âm thầm hạ độ khó của những mật khẩu đã được nâng cấp**.

**Rollback tham số** trong bài này là quá trình **đưa chính sách tạo verifier mới về một cấu hình đã được phê duyệt**, trong khi vẫn duy trì cách xác minh an toàn những verifier đã tồn tại với tham số khác nhau. Nó không phải việc sửa các số `m/t/p`, `iterations` hay `cost` trong chuỗi hash đã lưu bằng SQL; các số này là một phần của phép tính tạo digest, không phải nhãn trang trí.

Bài học thuộc chương **Parameter upgrade** của module **Security Cryptography Password Hashing**. Nội dung gắn với Argon2id, scrypt, bcrypt, PBKDF2; sử dụng salt riêng, benchmark work factor, rehash và bảo vệ luồng đăng nhập. Mục tiêu là thiết kế **rollback có thể thực hiện được, quan sát được và không làm mất quyền truy cập của người dùng**.

## 1. Phân biệt tham số tạo hash và tham số xác minh

Một password verifier lưu trong CSDL thường chứa:

- Thuật toán và phiên bản: ví dụ `argon2id`, `bcrypt`, `pbkdf2-sha256`.
- **Salt ngẫu nhiên riêng**, cần thiết để tính lại kết quả cho mật khẩu ứng viên.
- **Work factor** như Argon2id `m/t/p`, bcrypt cost, scrypt `N/r/p` hoặc PBKDF2 iterations.
- Digest và đôi khi metadata về policy/encoding đã áp dụng.

Khi tạo tài khoản hoặc đặt mật khẩu mới, dịch vụ dùng **write policy hiện hành** để tạo verifier. Khi đăng nhập, dịch vụ cần **verify đúng theo thuật toán và tham số nằm trong record đã lưu**, chứ không dùng các tham số mới để “đoán lại” hash cũ.

| Khái niệm | Chịu trách nhiệm | Hành vi đúng khi rollback |
| --- | --- | --- |
| **Write policy** | Chọn thuật toán/cost cho hash **được tạo từ bây giờ** | Có thể quay về một policy đã được phê duyệt và được giám sát |
| **Read/verify compatibility** | Chấp nhận các format/cost **đã tồn tại** trong CSDL | Phải tiếp tục hiểu và xác minh các verifier hợp lệ đã ghi trong canary |
| **Resource admission policy** | Giới hạn RAM/CPU, số KDF đang chạy, queue và thời gian | Phải bảo đảm mọi phép verify được phép đều nằm trong ngân sách |
| **Rehash policy** | Quyết định khi nào tạo verifier mới sau khi verify mật khẩu đúng | Không được tự động biến rollback write policy thành downgrade |
| **Credential version** | Phát hiện đổi/reset/rehash xảy ra đồng thời | Phải được cập nhật nguyên tử để không khôi phục mật khẩu cũ |

**Bất biến quan trọng:** một thay đổi write policy **không** được làm thay đổi cách xác minh một record đã lưu nếu record đó vẫn hợp lệ và còn trong phạm vi hỗ trợ. Còn khi một record đòi hỏi tài nguyên vượt mức an toàn hiện tại, hệ thống phải có **phương án xử lý được thiết kế trước**, không cố chạy tới khi hết RAM.

## 2. Ba kiểu rollback không giống nhau

| Kiểu | Làm gì? | Có thay đổi dữ liệu password hash đã lưu không? | Rủi ro |
| --- | --- | --- | --- |
| **Rollback policy tạo hash** | Chuyển cấu hình cho các lần `hash()` tiếp theo về baseline | **Không** | Nếu read path không hỗ trợ tham số canary thì vẫn lỗi login |
| **Rollback code/deployment** | Quay lại image hoặc binary trước đó | **Không trực tiếp** | Image cũ có thể thiếu parser/thuật toán mới hoặc chịu RAM thấp hơn |
| **Hạ tham số verifier hiện có** | Tạo một verifier khác với cost thấp hơn | **Có**, chỉ khi có mật khẩu ứng viên đúng hoặc recovery hợp lệ | Có thể làm suy yếu bảo vệ offline; không làm tự động chỉ vì rollback |

**Một lệnh đổi config không phải migration ngược dữ liệu.** Ví dụ, hash Argon2id có `m=131072` vẫn được tạo theo `m=131072` sau khi ứng dụng đổi write policy về `m=65536`. Khi verify, thư viện cần sử dụng tham số đã được encode trong hash, nếu nằm trong allowlist và khả năng tài nguyên cho phép.

**Không sửa metadata của verifier** để biến `m=131072` thành `m=65536` rồi giữ nguyên digest. Kết quả verify sẽ không đúng vì digest được tính từ tham số ban đầu.

## 3. Ví dụ vận hành: tăng rồi rollback Argon2id

Giả sử đội kỹ thuật có ba cấu hình **minh họa**, không phải khuyến nghị tham số cho mọi hệ thống:

| Tên policy | Argon2id memory `m` | Passes `t` | Lanes `p` | Vai trò |
| --- | ---: | ---: | ---: | --- |
| `legacy-v1` | 32 MiB | 2 | 1 | Một số tài khoản cũ vẫn đang dùng |
| `baseline-v2` | 64 MiB | 3 | 1 | Cấu hình write đã kiểm thử trước canary |
| `canary-v3` | 128 MiB | 3 | 1 | Cấu hình write mạnh hơn, đang gặp vấn đề công suất |

Trong định dạng Argon2id, tham số `m` thường được biểu diễn bằng **KiB**: 32 MiB = 32768 KiB, 64 MiB = 65536 KiB và 128 MiB = 131072 KiB.

Giả sử 10% tài khoản phát sinh thao tác đặt/đổi mật khẩu trong canary đã được tạo verifier với `canary-v3`. Sau khi phát hiện p99 quá cao, đội vận hành quyết định:

1. **Dừng tạo hash mới theo `canary-v3`**; write policy quay về `baseline-v2`.
2. **Giữ đọc/verify cả ba nhóm verifier** nếu ngân sách tài nguyên cho phép.
3. **Không tự động rehash từ `canary-v3` xuống `baseline-v2`**.
4. Giới hạn KDF concurrency, điều chỉnh công suất hoặc dùng tuyến xác minh có năng lực phù hợp cho hash 128 MiB.
5. Điều tra và cải thiện benchmark trước khi thử nâng tham số trở lại.

Nếu pod hiện tại **không thể verify an toàn** bất kỳ hash nào có `m=131072`, một rollback chỉ sửa write policy **chưa giải quyết được vấn đề**. Cần phương án đọc riêng đủ năng lực, bổ sung RAM có giới hạn, hoặc recovery đã xác minh cho tài khoản bị ảnh hưởng. Không được tuyên bố mật khẩu đúng khi verify chưa hoàn tất.

## 4. Ma trận khả năng đọc/ghi khi thay cấu hình

Đội kỹ thuật nên xây bảng tương thích trước khi rollout:

| Phiên bản dịch vụ | Đọc legacy 32 MiB | Đọc baseline 64 MiB | Đọc canary 128 MiB | Tạo hash mới |
| --- | --- | --- | --- | --- |
| `release-A` cũ, ít RAM | Có | Có | **Chưa xác nhận** | Baseline |
| `release-B` đã chuẩn bị rollback | Có | Có | Có, với quota riêng | Baseline |
| `release-C` thử nghiệm | Có | Có | Có, với quota riêng | Canary |
| `release-B` sau rollback | Có | Có | Có, với quota riêng | Baseline |

Đây là **bảng kế hoạch giả định**. “Đọc được” phải bao hàm cả **parser hỗ trợ định dạng và đủ tài nguyên để chạy KDF đúng**; chỉ xây dựng code mà không có RAM thực tế không đủ.

**Quy tắc verify-before-write:** trước khi bất kỳ phiên bản nào bắt đầu **ghi** tham số mới, mọi phiên bản có thể phục vụ đăng nhập hoặc được dùng làm rollback phải **xác minh được** verifier mới, hoặc có tuyến phục vụ tương thích được kiểm soát. Điều này đặc biệt quan trọng khi hệ thống đang chạy nhiều pod, blue/green hoặc rolling deployment.

## 5. Những giá trị work factor không thể so sánh trực tiếp

**Rollback** không đơn giản là giảm một con số:

| Thuật toán | Tham số chính | Khi cần rollback phải cân nhắc |
| --- | --- | --- |
| **Argon2id** | `m` (bộ nhớ KiB), `t` (số lượt), `p` (lanes) | RAM đỉnh, CPU, thời gian và parallelism trong mỗi KDF |
| **scrypt** | `N`, `r`, `p` | Chi phí bộ nhớ liên quan `128 × N × r` byte cho vùng ROMix, các chi phí khác tùy implementation |
| **bcrypt** | Cost theo lũy thừa của hai | Thời gian CPU có thể tăng nhiều khi tăng mỗi bậc cost; legacy có giới hạn đầu vào 72 byte |
| **PBKDF2** | PRF, iteration count, salt, derived length | CPU latency, tính tương thích và yêu cầu tuân thủ theo deployment |

Không có phép quy đổi kiểu “Argon2id `t=3` bằng bcrypt cost 12 bằng PBKDF2 450.000 rounds”. Cũng không nên dùng phép so sánh đơn `m_new > m_old` để kết luận một cấu hình bất kỳ “mạnh hơn” khi `t` hoặc `p` đồng thời thay đổi.

**Trong bài này, để minh họa quy tắc tránh downgrade, chỉ xét các Argon2id profile có cùng variant/version, `p=1` và cùng policy encoding/hash length.** Khi nhiều tham số thay đổi theo chiều ngược nhau, cần **đánh giá và phê duyệt riêng**, không áp dụng một luật sắp thứ tự tổng quát.

## 6. Định dạng verifier và cơ chế đọc nhiều tham số

Ví dụ Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Đây chỉ là **mẫu cấu trúc**, không phải verifier hoàn chỉnh của một mật khẩu thật.

Khi mật khẩu ứng viên được xác minh, một thư viện cấp cao như `argon2-cffi` đọc các tham số đã encode trong verifier. Thay đổi cấu hình mặc định của đối tượng `PasswordHasher` **không** làm phép `verify()` bỏ qua `m/t/p` được lưu, nhưng có thể ảnh hưởng tới `hash()` hoặc `check_needs_rehash()`.

**Không tạo một hash mới bằng cost rollback rồi so chuỗi với hash cũ**: salt khác nhau sẽ làm chuỗi khác nhau ngay cả khi mật khẩu giống nhau. Phải gọi **verify API** phù hợp với verifier đã lưu.

### Chỉ cho phép những định dạng đã phê duyệt

Một record có thể bị hỏng hoặc bị thay đổi thành `m` cực lớn, `t` bất thường hoặc phiên bản không hỗ trợ. Nếu đưa thẳng vào KDF mà không kiểm soát tài nguyên, attacker có quyền sửa dữ liệu hoặc lỗi import có thể khiến request tiêu tốn RAM/CPU cực cao.

Do đó, đường đọc phải có:

- **Allowlist thuật toán/variant/version**, không nhận thuật toán tùy client gửi.
- **Giới hạn độ dài chuỗi PHC, salt, digest và format**.
- **Giới hạn từng tham số và tổ hợp tham số** theo các profile thực sự được hỗ trợ.
- **Giới hạn số KDF chạy đồng thời** theo loại verifier/cost.
- **Phân loại lỗi**: mismatch khác format invalid, unsupported hay resource failure.

Nếu một hash hợp lệ được ghi trong canary lại nằm **ngoài allowlist đọc sau rollback**, đó là sai thiết kế rollout. Tuy nhiên, khi giới hạn RAM mới thấp đến mức không thể verify an toàn, phải ưu tiên bảo vệ khả năng sẵn sàng và đưa ra đường khôi phục, không cho phép unlimited allocation.

## 7. Bẫy `check_needs_rehash()`: rollback có thể gây downgrade

Nhiều thư viện cung cấp API phát hiện hash có khác cấu hình hiện tại không. Ví dụ `PasswordHasher.check_needs_rehash(encoded_hash)` trong `argon2-cffi` kiểm tra verifier có khớp chính sách của đối tượng hay không.

**Khác cấu hình không tự đồng nghĩa yếu hơn.** Khi write policy chuyển từ 128 MiB về 64 MiB:

```text
Stored verifier:  Argon2id(m=131072,t=3,p=1)
Current writer:   Argon2id(m=65536,t=3,p=1)
```

Nếu code dùng mẫu:

```python
# ANTI-PATTERN: chỉ minh họa lỗi, KHÔNG triển khai.
if hasher.check_needs_rehash(stored_hash):
    stored_hash = hasher.hash(correct_password)
```

thì **có thể** thay hash 128 MiB bằng hash 64 MiB sau một lần đăng nhập đúng, chỉ vì cấu hình hiện hành khác. Đây là downgrade không được chủ động phê duyệt và làm giảm chi phí thử đoán trên bản ghi mới.

### Quy tắc an toàn hơn

Tách hai câu hỏi:

1. **Có khác policy viết hiện tại không?** Có thể dùng `check_needs_rehash` hoặc so sánh format.
2. **Có cần và có được phép thay verifier này không?** Phải dựa vào **upgrade policy** độc lập, xét thuật toán, phiên bản, cost, tài nguyên, compliance và nguy cơ downgrade.

Trong giai đoạn rollback, một chính sách bảo thủ thường là **không rehash hash canary mạnh hơn về baseline thấp hơn**. Với hash cũ yếu hơn baseline trên mọi tham số có thể so sánh trong profile đã phê duyệt, vẫn có thể rehash lên baseline sau verify đúng.

**Không dùng thứ tự so sánh tự chế cho mọi cấu hình Argon2id**: tăng `m` nhưng giảm `t`, thay `p`, đổi variant, đổi length hoặc đổi phiên bản cần phân tích threat model và benchmark riêng.

## 8. Python: tách write policy, read bounds và rehash policy

Ví dụ sau dùng `argon2-cffi`, Python chuẩn và ba profile giả định. Mục tiêu là cho thấy cách **rollback chỉ đường tạo hash mới**, vẫn verify được record đã ghi và **không tự downgrade**.

Đoạn mã không phải một triển khai hoàn chỉnh cho production. Parser minh họa **chỉ hỗ trợ PHC Argon2id v=19 với salt 16 byte, digest 32 byte** do chính ví dụ tạo; format khác cần parser đã được kiểm chứng và policy riêng.

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class ArgonPolicy:
    name: str
    memory_kib: int
    passes: int
    lanes: int = 1


LEGACY = ArgonPolicy("legacy-v1", 32768, 2)
BASELINE = ArgonPolicy("baseline-v2", 65536, 3)
CANARY = ArgonPolicy("canary-v3", 131072, 3)

# Sau rollback: tạo hash mới theo baseline.
# Nhưng verify vẫn có thể gặp mọi profile đã được ghi.
WRITE_POLICY = BASELINE
APPROVED_READ_POLICIES = {
    (p.memory_kib, p.passes, p.lanes)
    for p in (LEGACY, BASELINE, CANARY)
}


class PasswordStatus(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class CheckResult:
    status: PasswordStatus
    replacement_hash: str | None = None


def make_hasher(policy: ArgonPolicy) -> PasswordHasher:
    return PasswordHasher(
        type=Type.ID,
        memory_cost=policy.memory_kib,
        time_cost=policy.passes,
        parallelism=policy.lanes,
        salt_len=16,
        hash_len=32,
    )


writer = make_hasher(WRITE_POLICY)

# Ví dụ minh họa format THẤY Ở DỮ LIỆU ĐÃ PHÊ DUYỆT.
# Parser này không phải parser PHC tổng quát.
PHC = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]{0,7}),"
    r"t=([1-9][0-9]{0,2}),p=([1-9][0-9]{0,2})"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)


def parse_approved_cost(stored_hash: str) -> ArgonPolicy:
    if not isinstance(stored_hash, str) or len(stored_hash) > 180:
        raise ValueError("Invalid verifier type or size")
    match = PHC.fullmatch(stored_hash)
    if match is None:
        raise ValueError("Unsupported or malformed PHC")

    memory_kib, passes, lanes = map(int, match.groups())
    cost = (memory_kib, passes, lanes)
    if cost not in APPROVED_READ_POLICIES:
        raise ValueError("Cost not in the approved read allowlist")
    return ArgonPolicy("read-profile", *cost)


def should_upgrade_without_downgrade(
    stored: ArgonPolicy, target: ArgonPolicy
) -> bool:
    # Chỉ một phần nhỏ các profile Argon2id đã được
    # đánh giá, cùng variant/version/lanes và digest policy.
    if stored.lanes != target.lanes:
        return False  # cần review riêng; không tự đổi p
    return (
        stored.memory_kib <= target.memory_kib
        and stored.passes <= target.passes
        and (
            stored.memory_kib < target.memory_kib
            or stored.passes < target.passes
        )
    )


def verify_after_rollback(
    candidate: str, stored_hash: str
) -> CheckResult:
    if not isinstance(candidate, str):
        return CheckResult(PasswordStatus.UNAVAILABLE)
    try:
        too_long = len(candidate.encode("utf-8")) > 1024
    except UnicodeError:
        return CheckResult(PasswordStatus.UNAVAILABLE)
    if too_long:
        return CheckResult(PasswordStatus.UNAVAILABLE)

    # Validate cost TRƯỚC khi gọi thư viện KDF.
    try:
        old_cost = parse_approved_cost(stored_hash)
    except ValueError:
        return CheckResult(PasswordStatus.UNAVAILABLE)

    try:
        # verify() lấy m/t/p từ verifier đã lưu.
        if not writer.verify(stored_hash, candidate):
            return CheckResult(PasswordStatus.MISMATCH)
    except VerifyMismatchError:
        return CheckResult(PasswordStatus.MISMATCH)
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return CheckResult(PasswordStatus.UNAVAILABLE)

    # Mật khẩu đúng; KHÔNG hạ canary từ 128 MiB xuống 64 MiB.
    if not should_upgrade_without_downgrade(old_cost, WRITE_POLICY):
        return CheckResult(PasswordStatus.MATCH)

    try:
        new_encoded = writer.hash(candidate)  # salt mới
    except (HashingError, ValueError, MemoryError):
        return CheckResult(PasswordStatus.UNAVAILABLE)
    return CheckResult(PasswordStatus.MATCH, new_encoded)


# Kiểm tra quyết định policy; không chạy KDF để test hàm này.
assert should_upgrade_without_downgrade(LEGACY, BASELINE)
assert not should_upgrade_without_downgrade(CANARY, BASELINE)
assert not should_upgrade_without_downgrade(BASELINE, BASELINE)
```

### Cách đọc ví dụ

- `WRITE_POLICY = BASELINE` áp dụng **cho việc tạo hash mới**.
- `APPROVED_READ_POLICIES` vẫn bao gồm `CANARY` để không từ chối hash đã ghi hợp lệ.
- `parse_approved_cost()` hạn chế dạng và tham số trước khi cấp phát bộ nhớ. Trong production cần parser PHC chặt và được duy trì, cùng giới hạn byte/password/algorithm phù hợp dữ liệu legacy.
- `writer.verify()` đọc tham số từ verifier cũ, không sử dụng memory cost của writer để tự viết lại giá trị cũ.
- `should_upgrade_without_downgrade()` chỉ cho phép **một số chuyển đổi đã so sánh an toàn trong các profile minh họa**; không tự downgrade 128 MiB xuống 64 MiB.
- `replacement_hash` là giá trị đề nghị cập nhật; code chưa ghi CSDL, chưa thực hiện CAS, MFA hoặc session management.
- Đường `UNAVAILABLE` không đồng nghĩa `MISMATCH`. Không được tăng bộ đếm “sai mật khẩu” khi parser/KDF/nguồn lực lỗi.

**Quan trọng:** một allowlist phù hợp không bảo đảm dịch vụ có sẵn RAM. Trước khi gọi `verify()` phải còn có **admission control và semaphore/capacity pool** tương ứng với profile. Nếu node chỉ có thể chạy KDF 64 MiB, việc thêm profile 128 MiB vào allowlist mà không bổ sung tài nguyên **không giải quyết được sự cố**.

Để xác minh hash được tạo bởi library hoặc phiên bản khác, cần test vectors/cross-language. Parser demo cố ý chỉ nhận thứ tự tham số `m,t,p`, phiên bản 19 và độ dài salt/hash cụ thể; không nên dùng nó để từ chối mọi PHC hợp lệ ngoài phạm vi ứng dụng.

## 9. Python: minh họa rollback bằng dữ liệu tổng hợp

Ví dụ tiếp theo dùng lại các hàm ở mục 8. Mật khẩu là **fixture tổng hợp**; các phép tính Argon2id sử dụng RAM thật theo tham số nên chỉ chạy trong môi trường test được giới hạn tài nguyên, không chạy như một bài stress trên máy production.

```python
# Phần này chạy sau định nghĩa ở mục 8 và khi đã được phép
# sử dụng tài nguyên KDF cho bài kiểm thử.

password = "Passphrase kiểm thử chỉ sử dụng trong staging"

legacy_hash = make_hasher(LEGACY).hash(password)
baseline_hash = make_hasher(BASELINE).hash(password)
canary_hash = make_hasher(CANARY).hash(password)

# Sau rollback chỉ WRITE_POLICY quay về BASELINE.
legacy_result = verify_after_rollback(password, legacy_hash)
assert legacy_result.status is PasswordStatus.MATCH
assert legacy_result.replacement_hash is not None
assert parse_approved_cost(
    legacy_result.replacement_hash
).memory_kib == BASELINE.memory_kib

# Hash canary vẫn verify được, KHÔNG được auto downgrade.
canary_result = verify_after_rollback(password, canary_hash)
assert canary_result.status is PasswordStatus.MATCH
assert canary_result.replacement_hash is None

# Hash baseline không cần rehash lần nữa.
baseline_result = verify_after_rollback(password, baseline_hash)
assert baseline_result.status is PasswordStatus.MATCH
assert baseline_result.replacement_hash is None

wrong_result = verify_after_rollback("sai mật khẩu", canary_hash)
assert wrong_result.status is PasswordStatus.MISMATCH
assert wrong_result.replacement_hash is None

# Metadata bị thay đổi sang cost không được phê duyệt.
modified_hash = baseline_hash.replace("m=65536", "m=99999999")
assert verify_after_rollback(
    password, modified_hash
).status is PasswordStatus.UNAVAILABLE
```

**Không dùng assert hoặc các test này như một lời chứng nhận an toàn** cho production. Cần test thêm lỗi thư viện, parser Unicode, giới hạn bộ nhớ, nhiều worker, lock contention, record đồng thời bị đổi và khả năng rollback thật. Nếu canary hash tốn 128 MiB không thể verify trên môi trường test, bài kiểm tra phải dùng node/tầng có công suất tương ứng hoặc bỏ cấu hình đó khỏi kế hoạch rollout trước khi ghi bất kỳ hash nào.

## 10. Cập nhật verifier có điều kiện: CAS khi rollback/rehash

Một lỗi phổ biến là **ghi đè mật khẩu đã đổi** khi nhiều request xác thực chạy đồng thời:

1. Request A đọc verifier legacy và verify thành công.
2. Request B hoàn tất reset password, ghi một verifier mới và tăng version.
3. A hoàn tất rehash từ mật khẩu cũ rồi ghi đè credential của B.

Kết quả có thể làm mật khẩu **đã bị thay thế** tiếp tục có hiệu lực. Vì vậy, mọi đường cập nhật verifier (đổi/reset/rehash) phải sử dụng cơ chế atomic phù hợp như **CAS**.

```sql
-- Pseudocode SQL: chỉ cập nhật nếu bản ghi vẫn đúng phiên bản
-- đã được xác minh trước đó. Không chạy Argon2id bên trong
-- transaction giữ lock CSDL lâu.

UPDATE users
SET password_hash = :replacement_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    credentials_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id
  AND credential_version = :verified_version
  AND password_hash = :verified_old_hash;
```

Nếu **0 hàng cập nhật**, không dùng cách UPDATE không điều kiện để “cứu migration”. Có thể credential đã được reset hoặc thay đổi bởi một phiên đăng nhập khác; cần đọc lại và xử lý như một trạng thái stale. Nếu **1 hàng**, việc cập nhật chỉ chứng minh verifier đã được thay hợp lệ ở DB, chưa chứng minh MFA và các chính sách cấp phiên đã hoàn tất.

**Rollback write policy không có nghĩa phải chạy UPDATE trên mọi account.** Các hash đã tồn tại được giữ nguyên nếu còn thuộc read policy và ngân sách vận hành cho phép.

### CAS thất bại sau khi password verify thành công

Một login có thể đã verify password cũ trong lúc người dùng đổi mật khẩu trên thiết bị khác. Trong tình huống này, **không cấp phiên mới dựa vào credential version cũ** chỉ vì password từng khớp. Tầng session cần kiểm tra trạng thái/credential epoch khi cấp quyền, hoặc yêu cầu xác minh lại theo policy.

## 11. Flow chuẩn: rollback một đợt nâng tham số

```mermaid
flowchart TD
    A[Canary tham số mới đang được ghi] --> B[Quan sát p99, peak RSS, 429/503]
    B --> C{Vi phạm guardrail?}
    C -->|Không| D[Tiếp tục canary có kiểm soát]
    C -->|Có| E[Dừng write canary bằng feature flag]
    E --> F[Write về baseline đã phê duyệt]
    F --> G[Giữ reader hỗ trợ verifier canary]
    G --> H{Đủ RAM/CPU để verify bản ghi canary?}
    H -->|Có| I[Giới hạn concurrency / route và queue]
    H -->|Không| J[Chặn overload, phục hồi tài nguyên hoặc recovery an toàn]
    I --> K[Canary/rollback validation và giám sát]
    J --> K
    K --> L[Phân tích nguyên nhân, quyết định roll-forward]
```

**Tách ba nút điều khiển:**

1. **`write_policy_version`**: giá trị được chọn cho *hash mới*.
2. **`read_policy_version` hoặc allowlist**: những verifier đã lưu được phép xác minh.
3. **`resource_policy_version`**: concurrency cap, queue, routing hoặc capacity cho mỗi nhóm hash.

Một kill switch chỉ tắt **ghi hash cost mới** không được xóa ngay **khả năng đọc hash đã ghi**. Nếu hệ thống có nhiều service cùng tạo hoặc verify password hash, phải đảm bảo flag và schema được áp dụng nhất quán; không chỉ sửa một web pod rồi coi quá trình rollback đã hoàn tất.

### Điều tra nhưng không làm lộ dữ liệu

Các metric có thể nêu phiên bản policy, cost bucket, thời gian hash/verify, số lần rehash và mã lỗi tổng hợp. **Không log mật khẩu, digest đầy đủ, salt, pepper, session/reset token** vào trace hoặc ticket. Khi cần điều tra thư viện native hoặc OOM, tránh tự động bật core dump chứa plaintext password từ tiến trình xác thực.

## 12. Canary, cảnh báo và ngưỡng kích hoạt rollback

Quyết định rollback phải dựa vào **điều kiện định nghĩa trước**, không phải chỉ cảm giác “hình như chậm hơn”.

| Nhóm guardrail | Chỉ số cần quan sát | Câu hỏi khi vượt giới hạn |
| --- | --- | --- |
| **Trải nghiệm** | p50/p95/p99 toàn login và password verify | Tăng vì cost, queue, DB, MFA hay retry? |
| **Bộ nhớ** | Peak RSS, OOM-kill, container headroom | Node có đủ chỗ cho 128 MiB/KDF và overhead không? |
| **CPU** | CPU utilization/throttling, active KDF | Tham số cao làm giảm throughput bao nhiêu? |
| **Hàng đợi** | Queue length/wait/drop | Admission control đang xử lý burst ra sao? |
| **Lỗi** | `KDF_RESOURCE_FAILURE`, 503, timeout | Có tài khoản không thể verify được vì tham số mới không? |
| **Bảo mật online** | Thử đoán được phát hiện, 429 theo nguồn, account lockout FP | Rollback có vô tình mở quá nhiều cơ hội thử? |
| **Độ phủ rollout** | Số hash theo policy version/cost | Có bao nhiêu verifier đã dùng cost canary? |
| **Tính tương thích** | Unsupported hash format, errors by replica version | Có pod cũ không đọc được verifier mới không? |

**Đặt ngưỡng cụ thể là quyết định theo SLO và dữ liệu của tổ chức.** Ví dụ “rollback khi p99 vượt ngưỡng đã duyệt trong N phút, đồng thời xác nhận đủ mẫu và tăng memory pressure” là mẫu quyết định; các giá trị N, p99 và RAM phải do nhóm vận hành xác nhận.

### Ví dụ kết quả đo hoàn toàn giả định

| Policy đang ghi | p50 login | p99 login | Peak RSS pod | Kết luận điều tra |
| --- | ---: | ---: | ---: | --- |
| Baseline 64 MiB | 180 ms | 420 ms | 1,8 GiB | Trong ngân sách giả định |
| Canary 128 MiB | 270 ms | 1.600 ms | 3,7 GiB | Chạm memory limit của pod giả định |
| Write rollback 64 MiB | 195 ms | 600 ms | 2,3 GiB | Cần theo dõi hash canary còn tồn tại |

**Đây là số liệu minh họa**, không phải kết quả benchmark, khuyến nghị tham số hay SLO phổ quát. Sau rollback, p99 có thể **không quay về baseline hoàn toàn** nếu người dùng vẫn đăng nhập bằng verifier canary tốn 128 MiB.

## 13. Tính ngân sách bộ nhớ khi còn hash cost cao

Với Argon2id `m=131072` KiB, bộ nhớ thuật toán cấu hình tương đương **128 MiB cho một KDF**. Nếu cho phép 16 phép xác minh cost này chạy đồng thời:

\[
16 \times 128\ \mathrm{MiB}=2048\ \mathrm{MiB}=2\ \mathrm{GiB}.
\]

Đây chỉ là bộ nhớ theo tham số cho các phép KDF, **chưa gồm runtime, stack, request buffers, memory allocator, CSDL client, cache và telemetry**. Nếu container có memory limit khoảng 2 GiB, cấu hình concurrency này có thể gây OOM.

Một mức admission control an toàn hơn được xác định bằng **benchmark tải thực**, ví dụ giới hạn số phép KDF 128 MiB đồng thời thấp hơn và dành thêm headroom cho hoạt động khác. Không chọn đúng 2 GiB / 128 MiB = 16 rồi cho rằng mức 16 luôn an toàn.

### `p` không phải tổng số request

Argon2id `p` điều khiển số **lanes của một phép tính**, trong khi số lượt verify đồng thời là một chiều khác. Nếu đổi `p`, cách chia công việc và hiệu năng có thể thay đổi theo implementation, phần cứng và scheduler; không nên tự coi tăng `p` đồng nghĩa tăng độ khó ngoại tuyến theo một hệ số cố định.

Với scrypt, các tham số `N/r/p` và memory cap của thư viện cũng ảnh hưởng peak RSS. Với bcrypt/PBKDF2, cost CPU và mức concurrency vẫn có thể gây nghẽn ngay cả khi mỗi tác vụ không cần nhiều RAM như Argon2id/scrypt.

## 14. Khi không thể xác minh hash cost canary

Trường hợp nghiêm trọng: hash 128 MiB đã được ghi nhưng môi trường sau rollback chỉ có khả năng chạy an toàn tối đa 64 MiB cho mỗi tác vụ.

**Không có phép biến đổi đơn giản từ digest 128 MiB thành digest 64 MiB tương đương mà không có mật khẩu gốc.** Các lựa chọn phải trung thực với ràng buộc này:

| Lựa chọn | Điều kiện | Đánh đổi |
| --- | --- | --- |
| **Tuyến verify có RAM phù hợp** | Có worker/instance đủ tài nguyên và giới hạn tải | Duy trì hash mạnh hơn, cần vận hành/phân phối request |
| **Tăng capacity có kiểm soát** | Có thể nâng RAM/quota cho KDF tier | Chi phí hạ tầng, cần theo dõi memory pressure |
| **Giảm concurrency riêng nhóm high-cost** | Mỗi node vẫn đủ RAM cho ít nhất một KDF | Latency tăng và queue có thể dài |
| **Yêu cầu khôi phục/đặt mật khẩu mới** | Xác minh được quyền account qua recovery an toàn | Gián đoạn UX, rủi ro của luồng reset cần bảo vệ |
| **Trả tạm unavailable** | Không thể verify an toàn ngay lúc đó | Không cho phép đăng nhập cho tới khi có đường hỗ trợ |

**Không chấp nhận password chỉ vì hash nằm trong nhóm canary** hoặc dùng so sánh SHA-256 nhanh làm đường phụ. Không “chuyển” bằng cách sửa `m` trong PHC. Nếu recovery được dùng, phải có token ngẫu nhiên đủ entropy, TTL ngắn, một lần dùng, bảo vệ link và chống account enumeration.

Đối với hash 128 MiB, nếu đủ tài nguyên để **verify** rồi muốn tạo lại hash 64 MiB sau khi password đúng thì về mặt kỹ thuật có thể; tuy nhiên đây là **downgrade có chủ đích**, cần quyết định rủi ro và ghi nhận, không nên là hành vi mặc định. Với tài khoản có mức bảo vệ đặc biệt hoặc chứng cứ xâm phạm, có thể cần giữ cost cao hoặc yêu cầu reset theo policy thay vì giảm độ khó.

## 15. Rollback cấu hình khác rollback thuật toán

| Thay đổi | Có thể làm bằng feature flag? | Thử nghiệm bắt buộc |
| --- | --- | --- |
| Argon2id 128 MiB → 64 MiB cho hash mới | Thường có nếu write policy tách độc lập | Reader vẫn verify 128 MiB, guardrail RAM và không downgrade |
| PBKDF2 iterations mới → cũ cho hash mới | Có thể nếu policy cho phép | Verify đúng record với iterations đã lưu |
| bcrypt cost mới → cũ cho hash mới | Có thể nhưng cần phê duyệt bảo mật | Chi phí CPU, behavior bcrypt version/72 byte |
| scrypt `N/r/p` mới → cũ cho hash mới | Có thể với policy rõ | Memory cap, salt/record format và resource queue |
| Argon2id → bcrypt vì thư viện Argon2id lỗi | **Không coi là rollback đơn giản** | Migration thuật toán, tuân thủ, format và security review riêng |
| Tắt verifier có format mới | Không thể chỉ đổi flag nếu đã có account dùng format đó | Recovery hoặc hỗ trợ verify trước khi tắt đường cũ |

Rollback **tham số** không mặc nhiên đồng nghĩa rollback **thuật toán**. Nếu phải quay từ Argon2id sang một thuật toán khác, đó là thay đổi lớn hơn: khả năng verify/rehash, encoding, pepper, format và quản lý tài khoản legacy phải được phân tích theo bài toán migration.

## 16. Xử lý legacy, Unicode và pepper khi rollback

### Hash legacy không dùng chi phí hiện tại

Nếu một account đã được tạo bằng PBKDF2 200.000 iterations, verify phải lấy **200.000 iterations từ record**. Khi write policy hiện tại là PBKDF2 500.000 iterations hoặc Argon2id, đừng tự thay iteration count cũ trước khi verify. Tương tự, Argon2id/scrypt/bcrypt đều cần dùng **tham số đã tạo verifier**.

### Unicode và bcrypt 72 byte

Một số phiên bản bcrypt có hành vi **giới hạn đầu vào ở 72 byte**, có thể âm thầm cắt hoặc từ chối theo library. Mật khẩu Unicode tiếng Việt có thể vượt 72 byte trước khi đạt 72 ký tự. Nếu rollback binary khiến hành vi thư viện thay đổi, người dùng có thể mất khả năng xác minh mật khẩu đã tạo trước đó.

Đừng dùng lý do rollback để tự `trim`, `lowercase`, bỏ dấu hoặc cắt password mới. **Input policy** phải được quản lý theo phiên bản và áp dụng đúng cho hash legacy khi verify, có đường nâng cấp/đặt lại mật khẩu an toàn.

### Pepper/key version

Nếu hệ thống thêm pepper hoặc luân chuyển pepper cùng lúc với nâng tham số, **rollback work factor không giải quyết được phụ thuộc pepper**. Verifier có thể cần key version riêng; nếu secret manager không cung cấp được khóa cần thiết, trả **AUTH_UNAVAILABLE**, không bỏ pepper hoặc đếm là sai mật khẩu.

Một rollback có thể cần giữ nhiều phiên bản khóa **đã được phê duyệt** và một kế hoạch rotation/retirement riêng. Không ghi pepper vào password DB để “đảm bảo rollback dễ”.

## 17. Phân biệt lỗi xác minh và phản hồi đăng nhập

| Kết quả nội bộ | Khi nào xảy ra | Hành động |
| --- | --- | --- |
| `PASSWORD_MISMATCH` | Password candidate không khớp verifier đã kiểm tra | Phản hồi chung, đếm lỗi password theo chính sách |
| `FORMAT_UNSUPPORTED` | Bản ghi có thuật toán/version không trong allowlist | Không fail-open; điều tra hoặc recovery |
| `COST_OUT_OF_BOUNDS` | Tham số yêu cầu không được phê duyệt | Từ chối KDF trước cấp phát, xử lý kỹ thuật |
| `KDF_RESOURCE_UNAVAILABLE` | Không đủ CPU/RAM, queue hoặc KDF lỗi | 503/unavailable, không tính thành sai password |
| `PEPPER_UNAVAILABLE` | Không có khóa cần để verify | Fail-closed, hỗ trợ khắc phục |
| `RATE_LIMITED` | Chính sách không cho nhận thêm attempt | 429 khi phù hợp và không tiết lộ account |
| `PASSWORD_MATCH_PENDING_MFA` | Password đúng nhưng còn yếu tố khác | Tiếp tục MFA, chưa cấp session đầy đủ |
| `CREDENTIAL_VERSION_STALE` | Credential đổi/reset trong lúc verify hoặc CAS | Không cấp phiên dựa trên bản ghi cũ |

**Không trả mọi lỗi KDF là “mật khẩu sai”**, vì có thể khóa tài khoản hàng loạt trong lúc rollback lỗi cấu hình. Ngược lại, **không trả TRUE khi không thể verify**. API công khai cần hạn chế tiết lộ sự tồn tại của tài khoản qua mã lỗi, header hoặc timing; trong log nội bộ chỉ dùng mã kỹ thuật và metadata tổng hợp không chứa bí mật.

### Không nhầm 401, 429 và 503

- `401` thường biểu thị thông tin xác thực không được chấp nhận theo hợp đồng API.
- `429` là hạn chế theo policy, ví dụ quá nhiều lần thử từ nguồn phù hợp.
- `503` là dịch vụ chưa thể xác minh an toàn vì lỗi tài nguyên, phụ thuộc hoặc tuyến KDF.

Chúng có ý nghĩa vận hành khác nhau. Trong môi trường cần chống account enumeration, cách hiển thị mã lỗi và thời gian phải được thiết kế nhất quán giữa account tồn tại/không tồn tại; không thể chỉ dựa vào bảng trên để đảm bảo chống dò tài khoản.

## 18. Tác động với tài khoản và verifier đã được nâng cấp

Một báo cáo rollback cần trả lời:

- Trong thời gian canary, **bao nhiêu credential** đã được ghi bằng `canary-v3`?
- Những account ấy thuộc nhóm hoạt động, tài khoản đặc quyền hay cần recovery đặc biệt?
- Mỗi replica có đủ năng lực verify các hash ấy không, hay chỉ một nhóm node?
- Có những hash legacy cần upgrade tiếp nhưng bị hạn chế bởi rollback không?
- Tỷ lệ rehash bị trì hoãn có được đo và xử lý sau sự cố không?
- Các bản ghi đã được ghi bởi image mới có tương thích với bản rollback không?

**Không đếm tỷ lệ request rồi suy thành tỷ lệ tài khoản.** Một người có thể đăng nhập nhiều lần, nhưng một tài khoản chỉ giữ một verifier hiện hành; cần metric theo **credential record thực tế** và tách tài khoản SSO/passwordless không có local password.

Ví dụ SQL thống kê **không cần đọc mật khẩu hoặc digest ra báo cáo**:

```sql
-- Ví dụ khi bảng đã có policy_version do server quản lý.
SELECT password_policy_version, COUNT(*) AS account_count
FROM users
WHERE password_hash IS NOT NULL
GROUP BY password_policy_version
ORDER BY password_policy_version;
```

**Không tin nhãn `password_policy_version` tự động chứng minh tham số thực tế** nếu schema cho phép nhãn và PHC hash không nhất quán. Cần đảm bảo metadata được ghi nguyên tử cùng verifier, kiểm tra định dạng bằng quy trình được phép và tránh xuất full hash vào analytics.

## 19. Kế hoạch kiểm thử trước khi bật và khi rollback

| Ca kiểm thử | Điều cần chứng minh |
| --- | --- |
| Baseline hash 64 MiB được tạo mới | Chứa tham số baseline đúng policy |
| Canary hash 128 MiB được tạo mới | Chứa tham số canary đúng khi flag bật |
| Chuyển flag write về baseline | Hash mới quay về baseline; **hash cũ không đổi** |
| Verify hash legacy sau rollback | Vẫn dùng cost legacy trong record |
| Verify hash canary sau rollback | Thành công với đúng mật khẩu nếu năng lực KDF phù hợp |
| Password sai đối với hash canary | Mismatch thực, không bypass verify |
| `check_needs_rehash` gặp hash cost cao hơn | **Không tự downgrade** hash canary xuống baseline |
| Hash yếu hơn baseline sau verify đúng | Rehash lên baseline nếu policy cho phép |
| PHC hash có `m` khổng lồ | Parser/allowlist từ chối trước KDF |
| Node không đủ RAM cho canary | Trả unavailable/route an toàn, không OOM hoặc fail-open |
| Nhiều request canary đồng thời | Đạt concurrency limit, queue hữu hạn, p95/p99 được đo |
| Service version cũ làm rollback | Verify được mọi hash đã ghi hoặc có tuyến tương thích |
| Reset/đổi mật khẩu trùng với rehash | CAS không ghi đè mật khẩu mới |
| CAS thất bại | Không phát session dựa trên credential version cũ |
| bcrypt/PBKDF2/scrypt legacy khác tham số | Verify đúng record, không gán cost hiện hành |
| Unicode và bcrypt input dài | Giữ semantics theo phiên bản đã tạo verifier |
| Pepper/KMS unavailable | Không bỏ pepper, không tính là password mismatch |
| MFA chưa hoàn tất | Password đúng không cấp phiên đầy đủ |
| Logging/metrics | Không lộ password, pepper, token, full verifier |
| Canary vượt guardrail | Kill switch chỉ dừng write canary, read path vẫn hỗ trợ |
| Khởi động lại node/rollback image | Cấu hình read/write/resource nhất quán giữa replica |

### Kiểm thử tích hợp phải dùng tài khoản tổng hợp

Không tải hash/mật khẩu của khách hàng thật ra laptop để benchmark hoặc đưa vào ticket. Dùng fixture tổng hợp tạo verifier ở **cả baseline và canary**; thử khôi phục version cũ có khả năng verify mọi format sẽ được ghi. Đo KDF, peak RSS và p99 **dưới tải có giới hạn** thay vì chỉ kiểm thử một request đơn lẻ.

Không ép thử canary memory cost vượt RAM của máy kiểm thử chỉ để “xem có OOM không”. Thiết lập môi trường đại diện, giới hạn tải và quan sát theo quy trình đã được phê duyệt.

## 20. Lỗi triển khai rollback phổ biến

| Sai lầm | Tác động | Cách làm đúng |
| --- | --- | --- |
| Đổi `m` trong chuỗi hash từ 128 MiB thành 64 MiB | Digest và metadata không khớp, login thất bại | Không sửa record; đổi write policy nếu cần |
| Coi rollback write policy là rollback dữ liệu | Những account canary vẫn có hash cost cao | Duy trì read support và ngân sách tài nguyên |
| Dùng `check_needs_rehash` không có policy riêng | Auto downgrade hash mạnh khi current writer yếu hơn | Tách quyết định đổi khác tham số và nâng cấp thực sự |
| Rollback về binary không đọc được format/cost canary | Người dùng đã nâng cấp mất quyền login | Verify-before-write; chỉ rollback về bản tương thích |
| Allowlist cost nhận mọi giá trị tùy ý | Metadata hỏng hoặc độc hại có thể gây DoS | Validate bounds và profile trước KDF |
| Chỉ tăng read allowlist nhưng không cấp RAM | Pod vẫn OOM khi verify hash cao | Routing/admission và concurrency cap |
| Coi KDF OOM là password sai | Khóa nhầm account và che hỏng hạ tầng | Phân loại unavailable, không tăng failure count |
| Cứ không có RAM là cho qua verify | Lỗ hổng xác thực nghiêm trọng | Fail-closed, tuyến verify phù hợp hoặc recovery |
| Chuyển Argon2id sang SHA-256 nhanh khi tải cao | Mất lớp chống đoán ngoại tuyến | Quản lý công suất hoặc policy rollback đã phê duyệt |
| Hạ mọi hash đã nâng bằng rehash tự động | Giảm bảo vệ offline không cần thiết | Giữ hash mạnh trừ khi có quyết định rủi ro riêng |
| Đổi Argon2id `p` và tự coi thứ tự mạnh/yếu hiển nhiên | So sánh cost sai, thay đổi performance | Benchmark và review profile riêng |
| Kết thúc rollback ngay khi số 503 giảm | Có thể còn nhiều hash canary không verify được | Đo số account/cost bucket và khả năng đọc |
| Không dùng CAS trong rehash | Ghi đè reset password đồng thời | Atomic update có version và xử lý stale |
| Ghi plaintext password vào queue để sửa hash sau | Tạo nơi lưu bí mật mới | Chỉ rehash khi password còn hợp lệ trong request được bảo vệ |
| Tắt pepper/MFA khi rollback | Tạo bypass xác thực | Giữ fail-closed và recovery riêng |
| Dựa vào số login để đo tỷ lệ nâng cấp | Tài khoản ít dùng bị bỏ sót | Đếm credential record thực tế |
| Log toàn verifier khi đo cost | Tăng nguy cơ rò rỉ dữ liệu xác thực | Chỉ log metadata/cost bucket tổng hợp |

## 21. Bài tập tình huống

### Tình huống A — Đổi cấu hình rồi tưởng dữ liệu đã giảm cost

Ứng dụng tăng Argon2id từ 64 MiB lên 128 MiB cho password mới. Sau một lỗi RAM, đội kỹ thuật đổi `memory_cost` trong config về 64 MiB và tuyên bố mọi verifier hiện tại sẽ verify bằng 64 MiB.

**Câu hỏi:** Giả định nào sai?

**Gợi ý trả lời:** Verifier đã ghi chứa `m=131072`, verify phải dùng đúng tham số ấy. Đổi write policy không biến hash cũ thành hash 64 MiB. Cần read support và đủ tài nguyên hoặc recovery an toàn.

### Tình huống B — `needs_rehash` hạ tham số

Một account dùng Argon2id 128 MiB, t=3. Sau rollback writer 64 MiB, t=3, thư viện báo `check_needs_rehash=True` và code lập tức tạo hash mới 64 MiB.

**Câu hỏi:** Vì sao nên thay đổi logic?

**Gợi ý trả lời:** API có thể báo “khác policy” thay vì “hash yếu”. Không tự downgrade hash cao hơn chỉ vì write policy rollback; dùng upgrade policy độc lập, đánh giá các tham số cùng nhau.

### Tình huống C — Cũ không đọc được hash mới

Image A không hỗ trợ Argon2id v=19; image B đã ghi hàng nghìn PHC hash Argon2id. Sau sự cố, đội rollback toàn bộ traffic về A.

**Câu hỏi:** Phải thiết kế rollout từ đầu thế nào?

**Gợi ý trả lời:** Triển khai khả năng đọc verifier mới trước khi bật ghi, xác nhận cả rollback image hoặc tuyến xác minh tương thích. Không hạ cấp định dạng của tài khoản đã ghi chỉ để code cũ chạy được.

### Tình huống D — OOM khi verify hash đã lưu

Sau rollback, chỉ một số account từng đăng ký trong canary nhận 503. Hash của họ yêu cầu 128 MiB, trong khi pod mới được giới hạn RAM rất thấp.

**Câu hỏi:** Có nên trả login thành công nếu password “trông hợp lệ”?

**Gợi ý trả lời:** Tuyệt đối không. Cần worker đủ RAM hoặc routing/admission an toàn, giới hạn KDF concurrency; nếu không thể verify, trả unavailable hoặc dùng recovery có xác thực.

### Tình huống E — Rehash xung đột reset

Request đăng nhập A verify xong, chuẩn bị ghi hash theo baseline. Request reset B đã đặt mật khẩu khác. A ghi hash sau B không có điều kiện.

**Câu hỏi:** Hậu quả và biện pháp?

**Gợi ý trả lời:** A có thể vô hiệu hóa mật khẩu mới và khôi phục password cũ. Dùng CAS trên credential version/verifier và không cấp phiên dựa trên trạng thái stale.

### Tình huống F — “Giảm `p` là chắc chắn tăng bảo mật”

Nhóm vận hành thay Argon2id `m=65536,t=3,p=2` thành `m=65536,t=4,p=1` và suy ra cấu hình nào mạnh hơn chỉ bằng so sánh số `t`.

**Câu hỏi:** Có đủ cơ sở chưa?

**Gợi ý trả lời:** Chưa. `p` thay đổi lanes, `t` thay đổi passes và hiệu quả thực phụ thuộc cách triển khai/tài nguyên. Cần threat model, benchmark và review profile, không dùng phép so sánh đơn giản.

### Tình huống G — Hash yếu cũ và hash mạnh mới cùng tồn tại

Sau rollback write policy, CSDL có Argon2id 32 MiB/2 passes, 64 MiB/3 passes và 128 MiB/3 passes.

**Câu hỏi:** Tài khoản nào có thể nâng cấp tự động khi login?

**Gợi ý trả lời:** Theo profile minh họa cùng `p=1`, hash 32 MiB/2 passes có thể rehash **lên** baseline 64 MiB/3 sau password đúng. Hash 128 MiB/3 không nên bị tự động hạ về baseline; hash baseline giữ nguyên. Mọi update phải CAS.

### Tình huống H — Báo cáo rollback chỉ nhìn p99

Đội SRE thấy p99 login đã giảm và đóng sự cố. Tuy nhiên, một lượng nhỏ account có hash canary vẫn không đăng nhập được do một replica không đủ RAM.

**Câu hỏi:** Thiếu kiểm soát gì?

**Gợi ý trả lời:** Cần đo khả năng đọc **theo credential cost bucket và theo replica**, theo dõi lỗi 503/unsupported, thử login bằng fixture canary trên mọi tuyến, không chỉ p99 trung bình.

## 22. Checklist rollback tham số trước khi phát hành

1. **Phân biệt write/read/rehash/resource policy:** một flag rollback không được coi là thay đổi dữ liệu đã lưu.
2. **Bảo vệ verifier một chiều:** không sửa `m/t/p`, `iterations` hoặc bcrypt cost trong hash cũ để “đổi cấu hình”.
3. **Verify-before-write:** mọi phiên bản/tuyến rollback có thể xác minh các profile sẽ được ghi.
4. **Khai báo profile được phê duyệt:** algorithm/variant/version, salt/hash length, cost và input policy rõ ràng.
5. **Giới hạn tài nguyên:** parser/allowlist trước KDF, concurrency cap, bounded queue và RAM headroom.
6. **Tách needs_rehash khỏi upgrade decision:** khác tham số không đồng nghĩa cần thay; tránh tự downgrade sau rollback.
7. **Giữ hash canary còn hợp lệ:** reader vẫn phải hỗ trợ hoặc có tuyến xác minh/recovery an toàn.
8. **Không fail-open:** thiếu RAM, KDF lỗi, hash sai định dạng hay pepper unavailable không được cấp quyền.
9. **Không đếm lỗi hạ tầng là password sai:** phân loại 401/429/503 theo policy và chống account enumeration.
10. **Giữ salt và verifier đúng:** Argon2id/scrypt/bcrypt/PBKDF2 với tham số của bản ghi; không so chuỗi hash tạo lại.
11. **Tính cả legacy:** Unicode, bcrypt 72 byte, PBKDF2 iterations, scrypt N/r/p và pepper version.
12. **CAS credential updates:** reset/đổi mật khẩu và rehash cùng tăng credential_version, xử lý conflict.
13. **Không bypass MFA/session controls:** bước password khớp không tự cấp phiên, kiểm tra credential epoch khi cần.
14. **Canary có guardrail:** p50/p95/p99, RSS, OOM, CPU, queue, 429/503 và lỗi verify theo policy.
15. **Kill switch đúng tầng:** dừng write canary nhưng không tắt read format đã tồn tại.
16. **Đo theo account:** đếm số verifier canary, baseline và legacy, không chỉ lượt login.
17. **Test lỗi và rollback thật:** dùng fixture tổng hợp cho mọi profile, nhiều replica, restart, parser sai và RAM thiếu.
18. **Bảo vệ secret:** không đưa password, pepper, token, verifier đầy đủ vào log, telemetry hoặc crash dump.
19. **Kế hoạch tài khoản không thể verify:** có công suất/tuyến riêng hoặc recovery có xác thực, không ép sửa hash bằng SQL.
20. **Review và roll-forward:** sau khi ổn định, điều tra nguyên nhân, benchmark lại và chọn thời điểm nâng tham số mới có kiểm soát.

**Rollback tham số password hashing an toàn không phải là “đổi số cost trong cấu hình rồi quay về như cũ”.** Hệ thống phải giữ **khả năng đọc các verifier đã tồn tại**, kể cả hash được ghi trong canary; phân biệt **cấu hình tạo mới** với **chi phí xác minh từng bản ghi**; dùng **policy nâng cấp riêng để không tự hạ sức chống dò đoán ngoại tuyến** và kiểm soát CPU/RAM trước khi chạy KDF. Khi kết hợp rollback tương thích, CAS, giới hạn tải, MFA, chính sách khôi phục và giám sát theo từng nhóm hash, đội vận hành có thể khôi phục dịch vụ mà không làm hỏng mật khẩu hoặc âm thầm làm yếu những account đã được nâng cấp.
