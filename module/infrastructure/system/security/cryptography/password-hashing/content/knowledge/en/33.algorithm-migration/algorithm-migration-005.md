# Migration không biết mật khẩu: nâng cấp password hash mà không lưu plaintext

Một hệ thống xác thực có thể đã hoạt động nhiều năm với **MD5, SHA-1, SHA-256 trực tiếp, bcrypt, PBKDF2 hoặc cấu hình scrypt cũ**. Khi đánh giá lại nguy cơ **dò đoán mật khẩu ngoại tuyến**, đội kỹ thuật muốn chuyển sang **Argon2id** với salt riêng và chi phí tính toán được benchmark. Nhưng cơ sở dữ liệu chỉ chứa **password verifier** — không có mật khẩu bản rõ. Vậy có thể chuyển hàng triệu tài khoản chỉ bằng một script chạy trên CSDL không?

**Không thể tạo trực tiếp verifier chuẩn `Argon2id(password)` từ một hash một chiều `H_old(password)` mà không biết lại mật khẩu hoặc tìm được một cách tương đương để xác minh nó.** Đây là đặc tính có chủ đích của password hashing: từ dữ liệu đã lưu không thể phục hồi mật khẩu gốc bằng một phép biến đổi mật mã thông thường. Tạo `Argon2id(H_old(password))` là một **cơ chế khác**, không phải `Argon2id(password)` và phải có quy trình verify tương ứng.

Vì vậy, **migration không biết mật khẩu** trong bài này là **chiến lược chuyển dần dữ liệu đăng nhập mà tổ chức không có sẵn mật khẩu bản rõ**: tiếp tục xác minh an toàn verifier cũ trong giai đoạn có kiểm soát, tạo hash mới khi người dùng **cung cấp mật khẩu đúng**, hoặc thực hiện **đặt lại mật khẩu** qua kênh khôi phục được bảo vệ. Đồng thời phải quản lý tài khoản không hoạt động, phiên bản hash, nhiều replica, rollback, khóa bí mật và rủi ro dữ liệu cũ đã bị lộ.

Chủ đề thuộc chương **Migration thuật toán** của module **Security Cryptography Password Hashing**. Nội dung kết nối lựa chọn Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập để không biến quá trình migration thành đường tắt cho kẻ tấn công.

## 1. Vì sao không thể “rehash cả CSDL” thành Argon2id chuẩn?

Giả sử lúc đăng ký, người dùng chọn mật khẩu `P` và hệ thống cũ lưu:

\[
V_{\text{old}} = H_{\text{old}}(P, \text{salt}_{\text{old}}, \text{cost}_{\text{old}}).
\]

Hệ thống mới muốn lưu:

\[
V_{\text{new}} = \operatorname{Argon2id}(P,\text{salt}_{\text{new}},m,t,p).
\]

Nhưng script migration chỉ biết `V_old`, salt và cost cũ, chứ **không biết `P`**. Không có phép chuyển đổi tổng quát nào từ `V_old` sang `V_new` mà không xác định lại mật khẩu gốc. Việc salt hay chi phí cũ được lưu rõ ràng **không** khiến phép đảo ngược trở nên hợp lệ.

### Những thao tác dễ bị hiểu nhầm

| Thao tác | Có tạo Argon2id verifier chuẩn của cùng password không? | Nhận xét |
| --- | --- | --- |
| Đọc bcrypt/PBKDF2 hash rồi đổi tiền tố thành `argon2id` | **Không** | Đổi nhãn không đổi thuật toán hay đặc tính bảo mật |
| Chạy Argon2id trực tiếp trên chuỗi hash cũ | **Không** | Kết quả là hash của **giá trị hash cũ** |
| Tăng trường cost trong CSDL mà không tính lại KDF | **Không** | Làm sai metadata, có thể khiến xác minh thất bại |
| Tạo salt mới rồi giữ nguyên digest cũ | **Không** | Salt và digest cũ gắn với nhau theo phép tính ban đầu |
| Có mật khẩu ứng viên sau khi đăng nhập và **verify đúng** | **Có** | Sinh verifier mới từ mật khẩu vừa được cung cấp |
| Khôi phục danh tính hợp lệ, cho người dùng **đặt mật khẩu mới** | **Có** | Không cần mật khẩu cũ; người dùng thiết lập một bí mật khác |
| Bọc/mã hóa dữ liệu hash cũ bằng một lớp bảo vệ mới | **Không, chưa phải migration chuẩn** | Có thể là lớp bổ sung tùy kiến trúc nhưng vẫn phải hiểu verifier cũ |

**Không được thử đoán mật khẩu của tất cả người dùng để “lấy plaintext cho migration”.** Việc đó tạo thêm rủi ro dữ liệu, không bảo đảm thành công và đi ngược mục tiêu bảo vệ password verifier. Đội vận hành không nên tự đặt mật khẩu mới rồi gửi bản rõ qua email để thay cho quy trình khôi phục.

## 2. Mô hình đe dọa khi chuyển thuật toán

Một dự án migration có thể gặp nhiều nguy cơ hơn việc thay một hàm trong code:

| Rủi ro | Kịch bản | Yêu cầu bảo vệ |
| --- | --- | --- |
| Dò đoán ngoại tuyến | CSDL/backup chứa verifier cũ bị lấy cắp | Giảm thời gian phụ thuộc hash yếu, bảo vệ backup và yêu cầu đặt mật khẩu mới khi cần |
| Mất khả năng đăng nhập | Service mới không verify được hash cũ | Duy trì đường verify legacy trong giai đoạn chuyển tiếp |
| Downgrade | Client/API được phép ép server dùng thuật toán yếu | Thuật toán do record và policy server quyết định, không theo client |
| Race với đổi/reset mật khẩu | Rehash từ password cũ ghi đè mật khẩu mới vừa đổi | Cập nhật có điều kiện (CAS) hoặc versioned transaction |
| Overload KDF | Một lượt login phải chạy verify cũ rồi Argon2id hash mới | Giới hạn concurrency, queue và đo p95/p99/RSS |
| Account enumeration | Hash legacy và hash mới có thời gian verify khác nhau | Phản hồi công khai thống nhất, đo timing và chống abuse |
| Lộ plaintext trong migration | Password bị lưu vào queue, log hoặc event nền | Chỉ dùng mật khẩu lúc còn trong request được bảo vệ |
| Khóa người dùng không hoạt động | Xóa support legacy trước khi tài khoản được nâng cấp | Có deadline, thông báo và reset path an toàn |
| Pepper/KMS lỗi | Không xác minh được verifier cũ | Không fail-open hoặc coi lỗi là password mismatch |
| Rollback | Code cũ không đọc được hash mới | Đảm bảo verify-before-write, rollout theo pha và rollback tương thích |

**Migration không tự sửa sự cố rò rỉ trong quá khứ.** Nếu đối thủ đã có một bản sao verifier MD5/SHA-1/bcrypt chi phí thấp từ trước khi nâng cấp, việc đổi bản ghi trong CSDL hôm nay **không xóa bản dump đang nằm trong tay họ**. Khi có bằng chứng bị lộ, phải đánh giá nhu cầu **buộc đổi mật khẩu, thu hồi phiên, tăng bảo vệ tài khoản và thông báo sự cố** thay vì chỉ ghi nhận “đã migrate 100%”.

## 3. Ba con đường thực tế khi không có mật khẩu gốc

| Con đường | Cần người dùng thực hiện gì? | Có được verifier mới chuẩn? | Khi nên dùng |
| --- | --- | --- | --- |
| **Rehash-on-login** | Đăng nhập và cung cấp mật khẩu hiện tại | **Có**, nếu verify thành công và ứng dụng hash lại từ mật khẩu ấy | Đa số tài khoản còn hoạt động |
| **Đặt lại mật khẩu có xác thực** | Hoàn tất recovery, chọn mật khẩu mới | **Có**, từ mật khẩu mới | Tài khoản lâu không hoạt động, hash quá yếu, rủi ro khẩn cấp hoặc hết hạn legacy |
| **Giữ verifier legacy trong thời gian giới hạn** | Không cần làm ngay | **Chưa** | Đảm bảo tính liên tục trước khi tài khoản được migrate hoặc reset |

Một tổ chức có thể kết hợp cả ba **theo pha**, nhưng phải đặt thời hạn và mức rủi ro phù hợp cho dữ liệu còn ở định dạng cũ.

### Rehash-on-login không có nghĩa máy chủ “biết mật khẩu trước đó”

Khi người dùng nhập `candidate` ở lần đăng nhập mới, ứng dụng tạm thời có giá trị ấy trong RAM để đối chiếu với verifier cũ. Nếu kết quả khớp, **lúc này** ứng dụng mới có đủ dữ liệu để tạo verifier Argon2id chuẩn. Không cần và không được đọc plaintext từ CSDL, vì CSDL vốn không có nó.

### Reset không phải phép đổi hash cũ thành hash mới

Khi recovery được xác minh, người dùng chọn **mật khẩu mới `P_new`**. Ứng dụng lưu `Argon2id(P_new)`; password cũ bị thay thế. Đây là **thay bí mật**, không phải biến đổi toán học trên `V_old`. Recovery phải an toàn như một đường xác thực: token CSPRNG, TTL ngắn, một lần dùng, chống account enumeration, không bỏ MFA vô điều kiện và thu hồi phiên cũ theo policy.

## 4. Rehash-on-login: luồng nâng cấp điển hình

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu qua TLS] --> B[Admission control, rate limit và kiểm tra input]
    B --> C[Đọc credential record và policy version]
    C --> D{Thuật toán/format thuộc allowlist?}
    D -->|Không| E[AUTH_UNAVAILABLE / xử lý record]
    D -->|Có| F[Verify candidate theo verifier cũ hoặc hiện hành]
    F --> G{Password khớp?}
    G -->|Không| H[AUTH_FAILED chung]
    G -->|Có| I{Cần nâng cấp?}
    I -->|Không| J[Chuyển bước MFA và session policy]
    I -->|Có| K[Argon2id.hash candidate với salt mới]
    K --> L[CAS update có điều kiện theo version]
    L --> M{Ghi thành công?}
    M -->|Có| J
    M -->|Không| N[Stale record: đọc lại và xử lý cạnh tranh]
    N --> O[Không cấp phiên dựa vào verifier cũ bị thay]
```

Thứ tự logic:

1. Chọn bản ghi xác thực bằng **account ID nội bộ** và đọc `scheme`, `verifier`, `version`.
2. Kiểm tra định dạng và **giới hạn cost, kích thước** trước khi chạy KDF.
3. Xác minh bằng **đúng thuật toán, salt, policy encoding và tham số của bản ghi cũ**.
4. Nếu mật khẩu **không khớp**, từ chối; tuyệt đối không tính verifier mới từ mật khẩu sai.
5. Nếu đúng và cần nâng cấp, tạo **Argon2id verifier mới từ chính mật khẩu vừa nhập**, với salt CSPRNG riêng.
6. Ghi bản ghi mới **có điều kiện** dựa trên `credential_version` hoặc verifier cũ để tránh ghi đè một thay đổi đồng thời.
7. Nếu có tranh chấp cập nhật, **không mặc nhiên cấp phiên** theo bản ghi cũ: làm mới trạng thái và xác minh lại hoặc xử lý như một yêu cầu phải thử lại theo policy.
8. Hoàn tất MFA và các bước cấp quyền riêng; `password verified` **không đồng nghĩa** đã đăng nhập đầy đủ.

### Nên rehash trước hay sau MFA?

Đây là một **quyết định kiến trúc**, không phải mặc định giống nhau ở mọi hệ thống:

- Rehash **ngay sau password verify hợp lệ** giúp không cần giữ mật khẩu trong một session kéo dài chờ MFA; việc đổi verifier vẫn phải được giới hạn quyền và bảo vệ CAS. Nó **không được tạo phiên đăng nhập đầy đủ**.
- Nếu policy chỉ cho phép cập nhật credential **sau khi hoàn tất toàn bộ xác thực**, cần một thiết kế phù hợp để không lưu plaintext password vào cookie, database, cache phân tán hoặc hàng đợi bền lâu chờ người dùng nhập MFA. Có thể chọn đường nâng cấp ở một bước tương tác mật khẩu mới được xác minh đầy đủ.

Lựa chọn nào cũng cần bảo đảm **không bỏ MFA**, không phát access token sớm và không đưa mật khẩu vào log hay message broker.

## 5. Định dạng hỗn hợp và policy theo phiên bản

Trong giai đoạn chuyển đổi, CSDL có thể chứa đồng thời:

```text
account A -> scheme=legacy-sha256-v0, verifier=<64 hex>
account B -> scheme=bcrypt-2b,       verifier=$2b$...
account C -> scheme=pbkdf2-sha256,   verifier=<record chứa iterations/salt>
account D -> scheme=argon2id,        verifier=$argon2id$v=19$...
```

Các dòng trên chỉ là **ví dụ về nhiều định dạng**, không phải hash thật và không được dùng để xác minh.

Một schema có thể có:

| Trường | Mục đích |
| --- | --- |
| `user_id` | Xác định account, không tin account ID từ request khi đổi mật khẩu |
| `scheme` hoặc metadata nhận diện format | Chọn đúng verifier legacy/current từ allowlist |
| `password_hash` | Lưu chuỗi verifier hoặc digest legacy theo kiểu đã định |
| `credential_version` | Phiên bản tăng khi đổi/reset/rehash; dùng chống race |
| `input_policy_version` | Quy tắc Unicode/UTF-8/prehash phù hợp với credential |
| `pepper_key_id` nếu có | Chọn đúng khóa bí mật trong giai đoạn chuyển tiếp |
| `credentials_updated_at` | Audit và chính sách vòng đời |

**Không nhất thiết phải có mọi cột nếu verifier tự mô tả đầy đủ**, nhưng phải có cách truy nguyên an toàn thuật toán và input policy của từng bản ghi. Một prefix PHC cho Argon2id có thể đủ để xác định format hiện đại; các bản ghi legacy thường cần nhãn rõ thay vì heuristic đoán.

### Không cho client chọn thuật toán khi login

Client chỉ gửi **định danh và mật khẩu ứng viên** qua kênh được bảo vệ. Nó không được gửi `scheme=legacy-sha256` để bắt máy chủ rẽ vào bộ verify yếu. Chọn thuật toán **từ record server-side đã được kiểm soát và policy allowlist**. Các thuật toán cũ không được phép dùng để **tạo verifier mới** sau khi migration policy đã có hiệu lực.

**Không sửa `scheme` từ bcrypt thành Argon2id bằng câu UPDATE không thay digest.** Điều đó chỉ làm dữ liệu hỏng, không thay đổi bảo mật.

## 6. Python: verify legacy rồi chuyển sang Argon2id

Ví dụ này cố ý dùng legacy **SHA-256 không salt** để cho thấy một đường chuyển từ dữ liệu **yếu đã tồn tại**. **Tuyệt đối không dùng SHA-256 trực tiếp để tạo tài khoản mới**. Ứng dụng thực có thể phải hỗ trợ bcrypt/PBKDF2/scrypt legacy theo đúng cách triển khai lịch sử; không thể lấy code SHA-256 dưới đây dùng thay verifier của các thuật toán ấy.

Đoạn mã sử dụng `argon2-cffi`, Python `hashlib` và `hmac`. Nó **không** tự gọi database: một callback CAS được cung cấp từ tầng lưu trữ để kiểm thử hành vi khi credential bị đổi đồng thời.

```python
import hashlib
import hmac
import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class PasswordStep(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "auth_unavailable"
    STALE = "credential_changed_retry"


@dataclass(frozen=True)
class CredentialRow:
    user_id: str
    scheme: str
    verifier: str
    version: int


@dataclass(frozen=True)
class StepResult:
    status: PasswordStep
    verified_version: int | None = None


new_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: cấu hình minh họa, phải benchmark
    time_cost=3,
    parallelism=1,
)

# CAS kiểm tra user_id, version và verifier cũ trước khi
# thay scheme/hash và tăng credential_version nguyên tử.
CasUpdate = Callable[[CredentialRow, str, str], bool]


def check_candidate(row: CredentialRow, candidate: str) -> bool:
    if row.scheme == "legacy-sha256-v0":
        # CHỈ đọc/verify legacy yếu để nâng cấp. Không tạo hash
        # SHA-256 trực tiếp cho các tài khoản mới.
        if re.fullmatch(r"[0-9a-f]{64}", row.verifier) is None:
            raise ValueError("Invalid legacy digest encoding")
        raw = candidate.encode("utf-8")
        actual_hex = hashlib.sha256(raw).hexdigest()
        return hmac.compare_digest(actual_hex, row.verifier)

    if row.scheme == "argon2id":
        # Production cần kiểm tra PHC version/cost/memory caps
        # trước khi cho thư viện cấp phát tài nguyên.
        if not row.verifier.startswith("$argon2id$"):
            raise ValueError("Invalid Argon2id record")
        try:
            return bool(new_hasher.verify(row.verifier, candidate))
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as exc:
            raise ValueError("Cannot verify Argon2id record") from exc

    raise ValueError("Unsupported credential scheme")


def verify_and_migrate(
    row: CredentialRow,
    candidate: str,
    cas_update: CasUpdate,
) -> StepResult:
    if not isinstance(candidate, str):
        return StepResult(PasswordStep.MISMATCH)

    try:
        is_match = check_candidate(row, candidate)
    except (UnicodeError, ValueError):
        # Lỗi record/encoding phải được phân loại riêng ở tầng auth,
        # không đếm là một lần password KDF mismatch.
        return StepResult(PasswordStep.UNAVAILABLE)

    if not is_match:
        return StepResult(PasswordStep.MISMATCH)

    try:
        upgrade = row.scheme == "legacy-sha256-v0"
        if row.scheme == "argon2id":
            upgrade = new_hasher.check_needs_rehash(row.verifier)

        if not upgrade:
            # Bước tạo session vẫn phải xác nhận version không
            # đổi trong lúc hoàn tất MFA/kiểm tra tài khoản.
            return StepResult(PasswordStep.MATCH, row.version)

        # Hash mới chỉ sau khi verify đúng; dùng salt CSPRNG mới.
        new_verifier = new_hasher.hash(candidate)
    except (
        HashingError, InvalidHashError, VerificationError,
        ValueError, MemoryError,
    ):
        return StepResult(PasswordStep.UNAVAILABLE)

    # Không giữ DB lock khi Argon2id đang tính; callback thực hiện
    # compare-and-swap nguyên tử ở database.
    if not cas_update(row, "argon2id", new_verifier):
        return StepResult(PasswordStep.STALE)

    # Đây chỉ là kết quả bước password, KHÔNG phải đăng nhập xong.
    return StepResult(PasswordStep.MATCH, row.version + 1)


# Fixture tổng hợp minh họa verifier SHA-256 yếu đã tồn tại.
# Dòng này CHỈ phục vụ test read/verify legacy, không phải
# đường tạo password verifier mới cho sản phẩm.
old_password = "Mật khẩu kiểm thử migration có dấu"
legacy = CredentialRow(
    user_id="account-fixture",
    scheme="legacy-sha256-v0",
    verifier=hashlib.sha256(old_password.encode("utf-8")).hexdigest(),
    version=7,
)

updated = {}


def fake_cas(row: CredentialRow, scheme: str, verifier: str) -> bool:
    updated["credential"] = CredentialRow(
        row.user_id, scheme, verifier, row.version + 1
    )
    return True


result = verify_and_migrate(legacy, old_password, fake_cas)
assert result.status is PasswordStep.MATCH
assert result.verified_version == 8
assert updated["credential"].scheme == "argon2id"
assert new_hasher.verify(updated["credential"].verifier, old_password)

# Mật khẩu sai không được chạy callback CAS hay migrate.
updated.clear()
wrong = verify_and_migrate(legacy, "password không đúng", fake_cas)
assert wrong.status is PasswordStep.MISMATCH
assert not updated

# Race giả lập: callback từ chối do credential đã đổi đồng thời.
stale = verify_and_migrate(legacy, old_password, lambda *_: False)
assert stale.status is PasswordStep.STALE
```

### Hiểu đúng giới hạn của ví dụ

- `legacy-sha256-v0` là **thuật toán yếu chỉ được đọc để migration**, không phải thiết kế hiện đại. Khi phát hiện một tập lớn hash SHA-256 trực tiếp đã tồn tại, nên đánh giá rủi ro và giảm thời gian hỗ trợ nó.
- `fake_cas` **không phải transaction thật**. Phải thay bằng câu UPDATE có điều kiện trong CSDL; callback này chỉ minh họa hợp đồng với tầng lưu trữ.
- Chưa có **policy Unicode phiên bản hóa**, byte length cap cho legacy, giới hạn cost PHC, pepper, rate limit, dummy verifier, MFA, trạng thái tài khoản hoặc phát hành session.
- Một record Argon2id bị sửa có thể khai báo memory cost rất lớn. Chỉ kiểm tra prefix **không đủ**; production phải validate allowlist/format/tham số trước khi gọi `verify`.
- Không giữ mật khẩu trong background queue hoặc session chờ MFA chỉ để rehash. Cần ranh giới RAM và chính sách cập nhật credential rõ ràng.
- Nếu thao tác CAS thất bại vì reset/đổi password xảy ra đồng thời, **không cấp phiên dựa trên verifier cũ** chỉ vì phép verify cũ từng trả đúng.

Đường verify legacy trong ví dụ vẫn tồn tại vì dữ liệu cũ chưa biến mất. Việc “đã đưa thư viện Argon2id vào service” **không đồng nghĩa tất cả tài khoản đã được migrate**.

## 7. SQL: compare-and-swap tránh ghi đè mật khẩu mới

Một lỗi nghiêm trọng có thể xảy ra:

1. Request A đọc password hash cũ, xác minh thành công và bắt đầu tính Argon2id mới.
2. Request B hoàn tất reset password bằng một mật khẩu **khác** và ghi hash mới.
3. Request A ghi đè hash của B bằng hash được tạo từ **mật khẩu cũ**.

Khi đó quá trình migration có thể **khôi phục quyền đăng nhập bằng mật khẩu đã bị thay thế**.

Để ngăn điều này, dùng **CAS (compare-and-swap)** dựa trên version hoặc giá trị verifier đã đọc:

```sql
-- Pseudocode PostgreSQL: bảng users đã có credential_version.
-- :old_version là phiên bản đã được xác minh;
-- new_verifier được tính từ candidate đã verify đúng.

UPDATE users
SET password_scheme = 'argon2id',
    password_hash = :new_verifier,
    credential_version = credential_version + 1,
    credentials_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id
  AND credential_version = :old_version
  AND password_scheme = :old_scheme
  AND password_hash = :old_verifier;
```

Nếu **0 hàng được cập nhật**, **không ghi đè cưỡng bức**; phải đọc lại trạng thái và xử lý theo chính sách. Nếu **1 hàng**, chỉ chứng minh record khớp đúng giá trị đã kiểm tra tại thời điểm UPDATE, không phải toàn bộ các bước MFA/phiên đã hoàn tất.

Tất cả đường **đổi password, reset password và migration** phải cập nhật `credential_version` nhất quán. Nếu một đường ghi mật khẩu mà không tăng version, khả năng phát hiện race sẽ suy giảm.

### Phiên đăng nhập và kiểm tra phiên bản credential

Kể cả khi không cần rehash, một request có thể vừa verify mật khẩu cũ thì request khác reset password. Khi hoàn tất MFA và phát hành session, cần có cơ chế kiểm tra trạng thái account/credential phù hợp tại thời điểm cấp quyền. Ví dụ, dịch vụ có thể ràng buộc phiên với `credential_version` hoặc `credentials_epoch` và xác minh nó không bị thay đổi trong quá trình.

**Không xem `PasswordStep.MATCH` là giấy phép cấp access token ngay.** Nó chỉ biểu thị mật khẩu ứng viên khớp với bản ghi đã kiểm tra tại một thời điểm.

## 8. Khi người dùng không đăng nhập: không thể chờ mãi

Rehash-on-login chỉ tiếp cận người dùng **còn hoạt động và cung cấp mật khẩu đúng**. Trong một hệ thống tồn tại nhiều tài khoản ngủ đông, số lượng verifier legacy có thể còn đáng kể sau nhiều tháng.

Các hướng xử lý:

| Nhóm tài khoản | Cách tiếp cận có kiểm soát |
| --- | --- |
| Hoạt động thường xuyên | Migrate ở lần verify password hợp lệ tiếp theo |
| Hiếm khi đăng nhập | Giữ verify legacy trong giới hạn rủi ro, đưa vào kế hoạch reset/upgrade |
| Không đăng nhập nhiều năm | Áp dụng policy hết hạn legacy, bắt buộc recovery khi quay lại |
| Hash legacy thuộc thuật toán quá yếu hoặc dữ liệu đã lộ | Có thể yêu cầu **reset ngay** theo mức độ sự cố, không chờ login |
| Tài khoản đặc quyền | Ưu tiên chuyển sớm, kiểm tra MFA và recovery có mức đảm bảo phù hợp |
| Tài khoản SSO/passwordless không có local password | **Không tạo password hash giả**; chỉ migrate nếu có credential local cần xử lý |
| Account có pepper cũ không còn truy cập được | Không fail-open; thực hiện recovery phù hợp |

Không suy rằng tài khoản không hoạt động là vô hại: email khôi phục có thể vẫn hoạt động, token cũ có thể còn hiệu lực hoặc credential bị tái sử dụng ở nơi khác. Mặt khác, **xóa tự động mọi tài khoản chưa migrate** có thể vi phạm yêu cầu duy trì dữ liệu hoặc làm mất quyền người dùng; cần có lộ trình có phê duyệt và hướng khôi phục.

### Mốc thời gian nên quản lý theo chính sách, không bịa ngưỡng chung

Một kế hoạch có thể đặt các cột mốc **theo quyết định rủi ro của tổ chức**:

- Bật đường verify legacy và ghi Argon2id cho tất cả mật khẩu mới.
- Migrate tự động khi người dùng đăng nhập đúng.
- Theo dõi tỷ lệ legacy còn lại trong nhóm hoạt động.
- Thông báo hợp lệ cho nhóm chưa nâng cấp trước khi hết support.
- Sau mốc đã phê duyệt, tắt verify legacy và chuyển nhóm còn lại qua recovery.

Không có con số “sau đúng 30/90 ngày phải bỏ tất cả bcrypt” phù hợp mọi tổ chức. Cần cân đối mức độ yếu của thuật toán cũ, bằng chứng xâm phạm, tác động người dùng, yêu cầu bảo mật và vận hành.

## 9. Forced password reset: migration khi không thể verify cũ

Với tài khoản hash quá yếu, credential bị xâm phạm hoặc đã đến ngày ngừng hỗ trợ, **đặt lại mật khẩu** thường là đường chuyển an toàn hơn là chờ người dùng nhập mật khẩu cũ.

Một luồng an toàn gồm:

1. Người dùng gửi yêu cầu khôi phục qua kênh chính thức.
2. Hệ thống trả **phản hồi chung** không tiết lộ account tồn tại hay đang ở loại verifier nào.
3. Phát token khôi phục **CSPRNG entropy cao**, ngắn hạn, gắn user và mục đích, lưu digest token thay vì token bản rõ.
4. Gửi link đến kênh đã xác minh theo policy; domain/route cố định, HTTPS, không dùng Host header do client tự cung cấp.
5. GET chỉ hiển thị giao diện, **không tiêu thụ token** vì email scanner có thể mở link trước.
6. POST với token hợp lệ và **mật khẩu mới**; kiểm tra blocklist bị lộ/Unicode/độ dài, hash bằng Argon2id với salt mới.
7. Trong một transaction, xác nhận token còn hạn/chưa dùng, cập nhật verifier và version, đánh dấu token đã dùng; chỉ một request có thể thành công.
8. Thu hồi phiên và reset token cũ theo policy, gửi thông báo bảo mật, không tự vô hiệu hóa MFA và yêu cầu xác thực lại.

**Đừng gửi một mật khẩu tạm thời bản rõ qua email** để “migrate nhanh”. Nếu người dùng không còn kiểm soát email khôi phục, quy trình phải có mức bảo đảm khác; đừng tự bỏ MFA chỉ vì người đó yêu cầu reset.

### Rehash-on-login và forced reset có thể song song

Trong giai đoạn chuyển tiếp, người dùng có verifier cũ còn trong allowlist có thể đăng nhập và được rehash tự động, còn nhóm đã hết support sẽ đi theo recovery. Quyết định phải dựa trên **policy server-side**, không cho client tự chọn con đường yếu hơn bằng cách gửi một tham số API.

## 10. “Hash của hash” có thể giải quyết vấn đề không?

Một đề xuất thường gặp:

```text
Đang lưu:  H_old(password)
Muốn đổi: Argon2id(H_old(password))
```

Về mặt tính toán, hệ thống **có thể** tạo hash mới từ digest cũ vì biết digest đó. Nhưng kết quả **không phải** verifier Argon2id trực tiếp của password gốc. Nếu thay hẳn bản ghi cũ bằng hash của digest, muốn verify password ứng viên phải **tính chính xác `H_old(candidate)` trước, rồi mới verify lớp Argon2id**.

### Hai khái niệm phải phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Rehash chuẩn từ mật khẩu gốc** | `Argon2id(password)`, với salt mới; không phụ thuộc đường tính legacy |
| **Bọc một verifier legacy** | `Argon2id(H_old(password))` hoặc cơ chế có khóa/mã hóa áp dụng lên record cũ; là **format và verifier mới theo cấu trúc khác** |

Bọc legacy có thể làm tăng chi phí với một số kiểu tấn công trên **bản ghi mới**, **nếu** thiết kế đúng và record gốc không bị lộ. Tuy nhiên:

- **Lớp legacy vẫn tồn tại về mặt logic**. Phải biết thuật toán cũ, salt/encoding/pepper và cách tính đầu vào cũ, kể cả sau nhiều năm.
- **Không bảo vệ một bản dump cũ đã rò rỉ** trước thời điểm bọc. Đối thủ có digest legacy vẫn thử đoán theo chi phí cũ.
- Không thể coi verifier đã bọc là PHC Argon2id(password) chuẩn; phải dùng tên scheme riêng và test vectors chính xác.
- Nếu thiết kế cho phép client nộp **digest legacy thay cho password**, có nguy cơ **pass-the-hash**: digest đánh cắp trở thành mật khẩu tương đương. API phải nhận password theo contract, không chấp nhận verifier/digest như credential.
- Có thể gây **độ phức tạp, timing, chi phí RAM và lỗi migration** mới. Một lớp wrapper không xóa được hạn chế input của thuật toán cũ như bcrypt truncation nếu tính lại theo cùng legacy semantics.
- Nếu phương án chỉ **mã hóa bản ghi ở trạng thái lưu** bằng khóa riêng, mục tiêu chủ yếu là bảo vệ dữ liệu khi có kẻ chỉ đọc CSDL; khi dịch vụ bị chiếm hoặc khóa lộ, verifier legacy vẫn có tính chất gốc.

**Không khuyến nghị tự xây “double hashing” làm giải pháp mặc định cho migration.** Đây là một cấu trúc tùy chỉnh cần thiết kế, đánh giá mật mã, kiểm thử compatibility và có lộ trình thay thế sau khi người dùng nhập mật khẩu hoặc reset. Trong đa số hệ thống, **rehash-on-login + forced reset** đơn giản và dễ kiểm toán hơn.

### Khi nào có thể cân nhắc lớp bảo vệ tạm thời?

Nếu một hệ thống có yêu cầu đặc biệt không thể tương tác ngay với người dùng và legacy verifier yếu, có thể đánh giá **mã hóa ở mức ứng dụng, HMAC có khóa tách khỏi CSDL hoặc một cấu trúc wrapping đã được review** để giảm một số nguy cơ khi chỉ CSDL bị đọc. Nhưng nó không cho phép tuyên bố “đã chuyển toàn bộ mật khẩu sang Argon2id chuẩn”.

Cần ghi rõ threat model, key management, khả năng xoay khóa, recovery, rủi ro credential dump lịch sử và **đường thoát khỏi wrapper** khi mật khẩu gốc được nhập lại.

## 11. Mật khẩu bcrypt legacy và giới hạn 72 byte

Một bài migration thực tế không thể chỉ kiểm tra Argon2id mà bỏ qua **semantics của bcrypt legacy**:

- Nhiều implementation bcrypt xử lý tối đa **72 byte** input. Một số phiên bản cũ âm thầm cắt, phiên bản mới có thể từ chối mật khẩu dài.
- Độ dài theo **byte UTF-8**, không phải số ký tự hiển thị. Một passphrase tiếng Việt có dấu có thể vượt 72 byte trước khi đạt 72 ký tự.
- Các prefix/variant `$2a$`, `$2b$`, `$2y$` có thể khác nhau về hỗ trợ theo thư viện và lịch sử triển khai.
- Một hệ thống có thể đã dùng **prehash tùy chỉnh** trước bcrypt (ví dụ HMAC với pepper hoặc SHA theo quy tắc riêng). Không được thay đổi đường tiền xử lý khi verify legacy nếu không có migration policy riêng.

**Không tự cắt mật khẩu mới xuống 72 byte** để “giống bcrypt” rồi hash Argon2id. Làm vậy giữ một hành vi yếu và có thể làm nhiều chuỗi password khác nhau trở thành một giá trị. Hệ thống mới nên có input policy phù hợp với Argon2id và hỗ trợ mật khẩu dài theo giới hạn bảo vệ tài nguyên.

Khi kiểm thử legacy, phải biết **chính xác rule input của phiên bản đã tạo verifier**. Nếu thư viện cũ từng cắt input, đường verify tạm thời có thể cần bảo toàn hành vi cũ cho account ấy; sau khi verify, Argon2id hash từ **mật khẩu người dùng thực sự vừa nhập** theo policy mới cần được quyết định cẩn thận. Nếu hai chuỗi khác nhau trước đây được bcrypt coi là tương đương do truncation, quá trình migrate có thể biến một trong chúng thành mật khẩu chính thức mới. Đó là thay đổi semantics cần được công bố/kiểm thử, hoặc yêu cầu đặt mật khẩu mới nếu nguy cơ không chấp nhận được.

## 12. Unicode, encoding và pepper khi chuyển thuật toán

**Cùng mật khẩu hiển thị** có thể trở thành chuỗi byte khác nếu chính sách Unicode không thống nhất.

| Yếu tố | Lỗi thường gặp | Cách xử lý |
| --- | --- | --- |
| Unicode normalization | Legacy dùng UTF-8 nguyên bản; service mới áp dụng NFC trước verify | Dùng **input policy version** của từng credential khi verify legacy |
| Khoảng trắng | Hệ thống mới tự `trim()` password | Không tự thay đổi bí mật; giữ semantics cũ khi verify, ghi policy mới rõ ràng |
| NUL/byte encoding | Native API legacy cắt hoặc encode khác Python/JVM | Kiểm thử cross-language với fixture tổng hợp |
| Pepper | Verifier cũ dùng key `pepper-v1`, mới dùng `pepper-v2` | Version hóa khóa và xác minh theo record cũ; không fail-open |
| bcrypt prehash | SHA/HMAC trước bcrypt khác đường mới | Giữ đúng cách verify legacy, tạo Argon2id chuẩn khi đã có candidate |
| Độ dài | Giới hạn legacy khác chính sách mới | Không cắt ngầm hoặc khóa người dùng có input legacy hợp lệ |

### Pepper rotation khác migration thuật toán

Nếu hash cũ phụ thuộc một pepper bí mật, **thiếu pepper không tương đương mật khẩu không khớp**. Không xóa pepper cũ trước khi các verifier còn phụ thuộc nó đã được xử lý. Cần plan **key version, quyền truy cập, rollback và reset**.

Không nên ghi pepper vào CSDL hash để script migration tự tính; như vậy mất mục tiêu tách khóa khỏi dữ liệu. Nếu secret manager lỗi, **trả trạng thái không thể xác minh**, không bỏ pepper rồi thử lại theo đường yếu hơn.

## 13. Lập kế hoạch rollout tương thích trên nhiều service

Một ứng dụng thực có thể có nhiều bản triển khai cùng chạy và nhiều dịch vụ đọc verifier. Nếu một version bắt đầu ghi Argon2id trước khi version cũ biết verify, rollback hoặc load balancing có thể làm người dùng không đăng nhập được.

**Quy trình an toàn điển hình:**

1. **Inventory:** thống kê algorithm/version/cost và số account legacy, không truy xuất password.
2. **Bổ sung read/verify:** triển khai code mới **đọc được cả legacy lẫn Argon2id**, trước khi bật ghi format mới.
3. **Xác minh tương thích:** chạy test vectors liên ngôn ngữ, Unicode và lỗi; cả service cũ còn trong deployment phải xử lý được các format sẽ xuất hiện.
4. **Đổi write policy:** mọi đăng ký, đổi/reset mật khẩu mới dùng Argon2id; vẫn có đường verify legacy có kiểm soát.
5. **Bật rehash-on-login:** với CAS/version, rate limit và giám sát tác động KDF.
6. **Canary:** theo dõi tỷ lệ login thành công, KDF errors, p95/p99, RAM, số CAS conflict và tỷ lệ legacy.
7. **Kế hoạch tài khoản chưa nâng cấp:** thông báo, deadline và forced reset cho nhóm phù hợp.
8. **Gỡ legacy khi an toàn:** không loại thư viện verify cũ trước khi không còn record phụ thuộc hoặc có đường recovery rõ.

```mermaid
flowchart TD
    A[Inventory verifier và threat model] --> B[Triển khai verify legacy + Argon2id]
    B --> C[Thử cross-version, canary và rollback]
    C --> D[Đổi mọi luồng ghi mới sang Argon2id]
    D --> E[Rehash-on-login + CAS]
    E --> F[Theo dõi % legacy và KDF errors]
    F --> G{Còn account legacy?}
    G -->|Có| H[Thông báo / recovery / forced reset theo policy]
    H --> F
    G -->|Không hoặc xử lý bằng recovery| I[Tắt legacy verify sau phê duyệt]
```

### Rollback phải được thiết kế trước khi triển khai

Một rollback chỉ an toàn nếu phiên bản quay về **đọc được mọi verifier đã được ghi** trong thời gian canary. Khi đã phát hành format mới, không thể đơn giản quay lại binary chỉ biết thuật toán cũ. Có thể cần:

- Giữ tính năng Argon2id verify trong mọi bản release đủ điều kiện rollback.
- Tách flag **verify algorithm** khỏi flag **write algorithm**.
- Bật khả năng đọc trước, bật khả năng ghi sau.
- Khi gặp lỗi, tắt **đường nâng cấp/ghi mới** thay vì thay record mới bằng verifier cũ không còn tồn tại.

**Không downgrade Argon2id về hash legacy chỉ để rollback**. Nếu phải xử lý sự cố, bảo toàn verifier đã được nâng cấp và sử dụng một phiên bản ứng dụng có thể verify nó.

## 14. Chi phí chuyển đổi: một login có thể chạy hai KDF

Khi người dùng đăng nhập bằng verifier cũ và được nâng cấp, hệ thống thường phải tính:

1. **Verify legacy** — chi phí của bcrypt/PBKDF2/scrypt/Argon2id cũ.
2. **Argon2id.hash(candidate)** — chi phí của thuật toán/cấu hình mới.

Nếu có MFA, tra cứu CSDL, kiểm tra rủi ro và tạo phiên, thời gian phản hồi còn dài hơn. Ví dụ giả định:

| Bước | Thời gian minh họa |
| --- | ---: |
| Tra CSDL và kiểm soát input | 12 ms |
| Verify legacy bcrypt | 110 ms |
| Tạo Argon2id verifier mới | 160 ms |
| CAS update credential | 8 ms |
| Xử lý MFA/session/HTTP | 40 ms |
| **Tổng minh họa** | **330 ms** |

**Các số trên hoàn toàn giả định**, không phải benchmark hay tiêu chuẩn. Cần đo thực tế theo loại verifier và phân bổ lưu lượng; không lấy tốc độ laptop để dự đoán p99 production.

### Bộ nhớ Argon2id và concurrency

Với cấu hình minh họa `memory_cost=65536` KiB, mỗi phép KDF Argon2id có khoảng **64 MiB chi phí bộ nhớ thuật toán**. Khi 16 tác vụ chạy đồng thời:

\[
16 \times 64\ \mathrm{MiB}=1024\ \mathrm{MiB}=1\ \mathrm{GiB}.
\]

Đây **không phải tổng RSS của service**: còn runtime, thread/native buffer, queue và các thành phần khác. Cần đo memory peak thật và giới hạn số phép KDF đồng thời.

Một **làn sóng rehash** có thể xuất hiện khi nhiều người dùng đăng nhập sau thời gian dài, sau khi nâng cost, hoặc khi một dịch vụ yêu cầu xác minh lại. Bảo vệ bằng:

- Rate limiting chống credential stuffing/brute force.
- **KDF concurrency cap** và queue hữu hạn; đo queue wait.
- Admission control trước các phép tính tốn RAM.
- Metric theo loại KDF và rehash count tổng hợp, không ghi password/verifier vào trace.
- Chính sách rollout có kiểm soát, nhưng **không giảm cost theo từng request** hoặc tạo SHA-256 fallback khi cao điểm.

### Từ chối rehash khi tải cao có an toàn không?

Nếu password đã verify đúng và policy cho phép, có thể cân nhắc **trì hoãn việc nâng verifier** trong một lượt login để ưu tiên tính sẵn sàng, giữ record cũ tới lần đăng nhập sau. Nhưng **không được đưa mật khẩu vào queue lưu bền để hash sau**. Phải ghi nhận backlog migration và có deadline, đặc biệt với thuật toán yếu nguy hiểm.

Trong một số sự cố nghiêm trọng, policy bảo mật có thể **không cho đăng nhập bằng hash legacy nữa**, buộc recovery. Quyết định này cần rõ ràng thay vì lặng lẽ chọn giữa hai mức bảo vệ tùy tải.

## 15. Điều gì cần theo dõi để biết migration thực sự tiến triển?

Không thể đo thành công chỉ bằng một lần deploy code mới. Cần chỉ số phản ánh **dữ liệu account thực sự**.

| Chỉ số | Ý nghĩa và lưu ý |
| --- | --- |
| `credential_count_by_scheme` | Số record Argon2id/bcrypt/PBKDF2/legacy còn tồn tại |
| `legacy_credential_fraction` | Tỷ lệ verifier cũ trên tổng record có local password |
| `active_legacy_accounts` | Những account còn hoạt động nhưng chưa nâng cấp |
| `successful_rehash_count` | Số CAS update tạo verifier mới thành công |
| `rehash_cas_conflict_count` | Phát hiện race với đổi/reset và các yêu cầu song song |
| `rehash_failures_by_reason` | Lỗi định dạng, cost, DB, KMS, bộ nhớ hoặc thư viện |
| `login_password_verify_ms` | p50/p95/p99 theo thuật toán/cost |
| `auth_429_rate`, `auth_503_rate` | Lỗi do rate limit và do hạ tầng không thể verify |
| `kdf_active_operations` và peak RSS | Công suất memory/CPU khi nhiều rehash |
| `forced_reset_completion_rate` | Người dùng hoàn tất recovery sau deadline |

**Không gắn mật khẩu, pepper, token hoặc chuỗi verifier đầy đủ vào metric hoặc log.** Có thể đếm theo scheme/cost bucket, policy version, cụm máy hoặc khoảng thời gian với quyền truy cập phù hợp.

### Tỷ lệ migrate có thể đánh lừa nếu chọn sai mẫu số

Ví dụ, nếu 95% **lượt login trong tuần** dùng Argon2id, điều đó không chứng minh 95% **tài khoản** đã nâng cấp. Một nhóm nhỏ người dùng hoạt động thường xuyên có thể tạo phần lớn login, trong khi nhiều tài khoản ít dùng vẫn giữ hash legacy.

Nên báo cáo song song **theo account** và **theo hoạt động**. Khi tính tổng, phân biệt tài khoản có local password với account SSO/passwordless, tài khoản đã vô hiệu hóa, tài khoản thử nghiệm và verifier cần xóa theo chính sách dữ liệu.

## 16. Kiểm thử migration: đúng mật khẩu, không mất tài khoản

| Kịch bản | Kỳ vọng |
| --- | --- |
| Legacy verifier hợp lệ, candidate đúng | Verify đúng; có thể tạo Argon2id hash mới từ candidate |
| Candidate sai | Không tạo hash mới, không ghi `scheme` mới |
| Hai lần hash Argon2id cùng password | Kết quả khác nhau nhờ salt ngẫu nhiên |
| Legacy format hỏng/không hỗ trợ | `AUTH_UNAVAILABLE` hoặc recovery phù hợp, không fail-open |
| PHC Argon2id khai báo memory cost rất lớn | Bị từ chối theo allowlist trước KDF, không OOM |
| Legacy hash sử dụng pepper cũ | Verify qua đúng key version; nếu KMS lỗi thì không coi là sai mật khẩu |
| Unicode NFC vs nguyên bản | Giữ đúng input policy của record cũ; test cross-language |
| bcrypt 72 byte / legacy truncation | Nhận diện đúng hành vi theo thư viện đã tạo record |
| Đổi mật khẩu song song với rehash | CAS ngăn hash từ mật khẩu cũ ghi đè mật khẩu mới |
| Reset hoàn tất trong lúc login cũ đang xử lý | Không phát session dựa vào credential version cũ |
| Hai login cùng rehash | Chỉ một CAS thành công; request còn lại xử lý stale an toàn |
| MFA chưa hoàn tất | Không cấp access token đầy đủ dù bước password đúng |
| Service cũ và mới cùng chạy | Mọi service verify được định dạng sẽ được ghi |
| Rollback canary | Không mất khả năng verify hash mới vừa được tạo |
| Account lâu không hoạt động | Có recovery/reset path khi tắt legacy verify |
| Sự cố Argon2id/KDF resource | Không chuyển sang hash nhanh, không báo password mismatch giả |
| Tải nhiều rehash | Đo p95/p99, RSS, queue, KDF concurrency và rate limiting |
| Kiểm tra log/APM | Không có plaintext password, pepper, token hoặc verifier toàn phần |
| Dữ liệu backup cũ vẫn tồn tại | Kế hoạch bảo vệ/retention/ứng phó không coi migration là xóa rủi ro lịch sử |

### Kiểm thử rollback với phiên bản thật

Hãy dựng staging có **dữ liệu giả**:

1. Phiên bản A chỉ ghi legacy nhưng phải verify được format mới trước pha ghi mới.
2. Phiên bản B bật rehash-on-login và ghi Argon2id cho một nhóm tài khoản thử nghiệm.
3. Quay về phiên bản A **đã hỗ trợ verify Argon2id**.
4. Kiểm tra mọi tài khoản đã migrate vẫn đăng nhập được, không phải đổi lại mật khẩu.
5. Kiểm tra truy cập đồng thời, reset password, MFA và sai format.

Đừng thử bằng mật khẩu hoặc verifier lấy từ người dùng thật nếu không có cơ sở hợp pháp và kiểm soát dữ liệu phù hợp.

## 17. Các sai lầm migration thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Đổi prefix của hash cũ thành Argon2id | Không còn verify đúng, dữ liệu bị hỏng | Sinh hash mới **từ mật khẩu đúng** |
| Dùng `Argon2id(old_hash)` rồi gọi là Argon2id(password) chuẩn | Thay đổi semantics, không tương thích và không xóa legacy | Phân biệt wrapper với migration; ưu tiên login/reset |
| Script brute force tất cả hash để tìm plaintext | Rủi ro lộ dữ liệu và không đảm bảo kết quả | Rehash-on-login/forced reset |
| Cắt password bcrypt legacy tùy tiện | Có thể đổi bí mật và khóa người dùng | Giữ semantics có phiên bản, test 72 byte |
| Không lưu version hay nhận diện scheme | Không biết cách verify bản ghi cũ | Định dạng tự mô tả hoặc metadata rõ |
| Cho client tự gửi `algorithm=weak` | Downgrade hoặc xử lý sai dữ liệu | Algorithm chỉ chọn bởi record/policy server |
| Bỏ support legacy ngay khi deploy bản mới | Tài khoản ít đăng nhập bị khóa | Theo dõi phần còn lại và có recovery |
| Bật ghi Argon2id trước khi rollback binary đọc được | Rollback làm login thất bại | Verify-before-write rollout |
| Rehash khi password sai | Có thể ghi verifier không tương ứng bí mật người dùng | Chỉ rehash sau verify đúng |
| Ghi hash mới không có CAS | Đè mật khẩu mới từ reset/đổi password đồng thời | Versioned atomic update |
| Sau CAS conflict vẫn cấp session theo dữ liệu cũ | Có thể chấp nhận mật khẩu vừa bị đổi | Re-fetch/reverify hoặc retry theo policy |
| Đưa plaintext vào queue để rehash sau | Tạo nơi lưu mật khẩu bản rõ | Chỉ dùng candidate trong request đã bảo vệ |
| Coi hash hỏng/pepper lỗi là mật khẩu sai | Lockout người dùng thật và che sự cố | Trả unavailable, giám sát |
| Dùng dummy verifier không có giới hạn KDF | Bot tạo tải RAM/CPU qua tên account giả | Admission control và KDF concurrency cap |
| Giảm cost Argon2id khi p99 tăng | Giảm chống đoán ngoại tuyến | Benchmark, tăng công suất/giảm concurrency |
| Coi “đã migrate” là xử lý xong dump cũ bị lộ | Đối thủ còn bản hash cũ để crack | Incident response, thay password khi cần |

## 18. Tình huống tự đánh giá

### Tình huống A — SQL chuyển hàng triệu hash

Đội phát triển có 2 triệu bản ghi `SHA256(password)` và muốn chạy một lệnh SQL chuyển hết sang `Argon2id(password)` mà không tương tác người dùng.

**Câu hỏi:** Có thể tạo verifier chuẩn từ dữ liệu hiện tại không?

**Gợi ý trả lời:** Không, vì CSDL không có mật khẩu gốc. Có thể cho đăng nhập và **rehash khi verify đúng**, hoặc yêu cầu người dùng chọn mật khẩu mới qua recovery được xác minh. Hash của hash chỉ là cấu trúc khác, không phải Argon2id(password).

### Tình huống B — Người dùng không quay lại

Sau 6 tháng triển khai, hầu hết lượt đăng nhập đã dùng Argon2id nhưng 40% tài khoản vẫn lưu bcrypt/PBKDF2 cũ.

**Câu hỏi:** Vì sao hai số liệu có thể cùng đúng?

**Gợi ý trả lời:** Người dùng hoạt động nhiều tạo nhiều lượt login, trong khi tài khoản ít hoạt động không có lần nhập mật khẩu để rehash. Cần báo cáo theo account và có lộ trình recovery/forced reset khi kết thúc legacy support.

### Tình huống C — Rehash ghi đè reset

Login A xác minh mật khẩu cũ rồi bắt đầu hash Argon2id. Reset B cập nhật mật khẩu mới, nhưng A ghi đè record sau đó.

**Câu hỏi:** Thiếu cơ chế nào?

**Gợi ý trả lời:** CAS/versioned update. Chỉ cập nhật khi `credential_version` và verifier vẫn khớp bản ghi A đã xác minh; nếu conflict phải đọc lại, không cấp phiên dựa trên credential đã bị thay.

### Tình huống D — Bật Argon2id rồi rollback

Một bản release mới bắt đầu ghi Argon2id. Sau khi rollback về bản cũ chỉ hiểu bcrypt, nhiều người dùng không đăng nhập được.

**Câu hỏi:** Rollout đúng phải theo thứ tự nào?

**Gợi ý trả lời:** Triển khai khả năng **verify cả legacy lẫn Argon2id** đến mọi service/bản release đủ điều kiện rollback trước, sau đó mới bật ghi Argon2id và rehash. Không chuyển verifier mới ngược lại thành bcrypt để “sửa”.

### Tình huống E — Hash cũ đã bị đánh cắp

Backup MD5/SHA-1 đã bị lấy từ ba tháng trước. Hôm nay hệ thống migrate toàn bộ người dùng đang hoạt động sang Argon2id và tuyên bố sự cố cũ không còn nguy hiểm.

**Câu hỏi:** Điều gì chưa được xử lý?

**Gợi ý trả lời:** Đối thủ vẫn có bản dump cũ và có thể thử đoán theo thuật toán cũ. Cần incident response và đánh giá đặt lại mật khẩu/thu hồi phiên, bảo vệ tài khoản liên quan; rehash hôm nay không làm mất hiệu lực bản dump đã lộ.

### Tình huống F — Hash của hash và pass-the-hash

Một wrapper mới lưu `Argon2id(SHA256(password))` nhưng API login lại chấp nhận **SHA-256 digest do client gửi** để “tiết kiệm đường truyền”.

**Câu hỏi:** Nguy cơ gì xuất hiện?

**Gợi ý trả lời:** Digest legacy có thể trở thành **credential tương đương**; ai có digest có thể dùng mà không biết mật khẩu gốc. Server phải verify theo contract nhận mật khẩu, không chấp nhận hash do client gửi như bằng chứng xác thực. Cấu trúc wrapper cần review riêng.

### Tình huống G — Pepper cũ biến mất

Verifier PBKDF2 cũ cần `pepper-v1`. Secret manager lỗi, service bỏ pepper và thử verify, rồi ghi lỗi như nhập sai mật khẩu.

**Câu hỏi:** Vì sao đây là sai lầm?

**Gợi ý trả lời:** Không thể xác minh đúng khi thiếu một thành phần bí mật. Không được fail-open hay đếm là password mismatch; trả trạng thái unavailable, phục hồi quyền truy cập pepper hoặc dùng recovery hợp lệ.

### Tình huống H — Bcrypt cắt input

Một tài khoản legacy có mật khẩu tiếng Việt vượt 72 byte; sau nâng cấp thư viện, đường bcrypt verify bị từ chối thay vì giữ hành vi cũ.

**Câu hỏi:** Migration phải chú ý điều gì?

**Gợi ý trả lời:** Phải xác định phiên bản và semantics byte/truncation của credential cũ. Kiểm thử fixture và có kế hoạch chuyển sang Argon2id hoặc đặt mật khẩu mới; không tự cắt mọi mật khẩu mới, không thay Unicode policy âm thầm.

## 19. Checklist triển khai migration không biết mật khẩu

1. **Chấp nhận giới hạn một chiều:** không thể tạo verifier chuẩn từ hash cũ nếu không có password gốc.
2. **Kiểm kê record:** scheme, cost, format, pepper/input policy version và số account chưa nâng cấp.
3. **Chọn chiến lược:** rehash-on-login cho tài khoản còn hoạt động, forced reset có xác thực khi cần, legacy verify tạm thời theo policy.
4. **Không tạo hash legacy mới:** mọi đường đăng ký/đổi/reset mới dùng password KDF được phê duyệt, salt riêng và tham số benchmark.
5. **Verify legacy chính xác:** đúng thuật toán, biến thể, salt, cost, Unicode/UTF-8, bcrypt 72 byte và pepper version.
6. **Không có downgrade qua client:** algorithm và format từ record server-side/allowlist, không theo tham số request.
7. **Giới hạn cost trước KDF:** không chạy Argon2id/scrypt/PBKDF2 với tham số bị sửa gây DoS.
8. **Rehash sau xác minh đúng:** dùng mật khẩu ứng viên vừa nhập, không lưu plaintext trong CSDL, queue, log hoặc session.
9. **CAS mọi cập nhật:** credential_version hoặc điều kiện verifier cũ, xử lý conflict và phiên phát hành an toàn.
10. **Giữ MFA độc lập:** password đúng chưa cấp quyền đầy đủ, không để migration bypass MFA.
11. **Bảo vệ lưu lượng:** rate limiting, KDF concurrency cap, hàng đợi hữu hạn và monitoring p95/p99/RSS.
12. **Rollout verify-before-write:** mọi service và rollback binary phải đọc được hash mới trước khi bật ghi.
13. **Quản lý legacy còn lại:** báo cáo theo account và theo active cohort, deadline và recovery có kiểm chứng.
14. **Không đồng nhất wrapper với migration:** hash-of-hash/envelope encryption chỉ là cấu trúc bổ sung nếu có review riêng.
15. **Giữ pepper/key lifecycle:** không bỏ bí mật cũ trước khi giải quyết verifier phụ thuộc nó; không fail-open khi KMS lỗi.
16. **Xử lý sự cố cũ:** hash dump đã lộ không biến mất nhờ rehash; đánh giá reset, thu hồi phiên và thông báo.
17. **Kiểm thử dữ liệu hỗn hợp:** cross-version, Unicode, bcrypt long input, malformed hash, reset concurrent và rollback.
18. **Dọn legacy an toàn:** chỉ tắt code cũ và loại dữ liệu/backup theo chính sách sau khi có bằng chứng migration/recovery hoàn tất.

**Migration không biết mật khẩu là vấn đề về vòng đời tài khoản và tính tương thích, không phải bài toán tìm một phép biến đổi hash thần kỳ.** Với password verifier một chiều, đường nâng cấp chuẩn là **xác minh mật khẩu khi người dùng cung cấp lại rồi hash bằng thuật toán mới**, hoặc **xác minh quyền khôi phục để đặt mật khẩu mới**. Để thực hiện an toàn, cần hỗ trợ nhiều định dạng có giới hạn, bảo toàn semantics legacy, cập nhật có điều kiện tránh race, triển khai verify-before-write, đo chi phí Argon2id và có lộ trình xử lý tài khoản không hoạt động. Những bước đó cho phép hệ thống giảm dần phụ thuộc vào hash yếu mà không lưu plaintext, không bỏ MFA và không làm mất khả năng đăng nhập của người dùng hợp lệ.
