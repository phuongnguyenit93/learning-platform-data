# Rehash khi đăng nhập: nâng cấp password hash an toàn theo từng tài khoản

## 1. Rehash khi đăng nhập là gì?

**Rehash khi đăng nhập** (*rehash on login*, *opportunistic rehash*) là chiến lược **nâng cấp password hash record ngay khi ứng dụng vừa xác minh thành công mật khẩu gốc do người dùng nhập**. Thay vì yêu cầu mọi người đổi mật khẩu đồng loạt để thay thuật toán, hệ thống dùng một lần xác thực hợp lệ để tính **hash mới từ chính mật khẩu rõ vừa nhận**, với thuật toán, salt và tham số chi phí hiện hành.

Ví dụ: tài khoản có record bcrypt từ nhiều năm trước. Khi người dùng nhập đúng mật khẩu, server xác minh bằng **bcrypt và cost/salt của record cũ**. Sau đó server có thể tạo một record **Argon2id với salt ngẫu nhiên mới** và thay record bcrypt bằng thao tác cập nhật có điều kiện. Những lần đăng nhập sau dùng Argon2id; mật khẩu người dùng **không thay đổi**.

Bài **“Rehash khi đăng nhập”** thuộc chương **Migration thuật toán** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Rehash khi đăng nhập là cách biến các kiến thức đó thành **kế hoạch chuyển đổi từng bước có kiểm soát**, không bắt người dùng cung cấp mật khẩu cho tác vụ batch.

### Sau bài học, bạn có thể

- Giải thích **khi nào cần rehash**, khi nào chỉ cần verify và vì sao không thể nâng cấp hash khi không có mật khẩu gốc.
- Thiết kế **verifier đọc nhiều định dạng** nhưng **writer chỉ tạo định dạng hiện hành**, không fallback sang thuật toán yếu.
- Phân biệt nâng **thuật toán**, nâng **work factor**, đổi **salt**, đổi **pepper** và **đổi mật khẩu**.
- Dùng **CAS/optimistic locking** để rehash không ghi đè lần đổi/reset mật khẩu đồng thời.
- Quyết định thời điểm rehash so với **MFA** mà không lưu plaintext password trong pending session.
- Xây dựng kế hoạch reader-first rollout, canary, rollback, xử lý tài khoản không hoạt động và metric.
- Kiểm thử lỗi định dạng, đầu vào Unicode, tải KDF, credential race, sự cố KMS và phiên đăng nhập.

## 2. Vì sao không dùng một lệnh batch để đổi tất cả hash?

Trong hệ thống được thiết kế đúng, database **không chứa mật khẩu dạng rõ**. Nó chứa những bản ghi như:

```text
Argon2id: algorithm + version + m,t,p + salt + tag
bcrypt:   variant + cost + salt + digest
PBKDF2:  PRF + iterations + salt + derived key
scrypt:  N,r,p + salt + derived key
```

Password KDF là **hàm một chiều**: từ record cũ không thể suy ngược mật khẩu gốc để tính hash mới theo thuật toán khác. Vì vậy:

```text
Sai:   new_hash = Argon2id(old_bcrypt_hash, new_salt)
Đúng:  verify(old_record, candidate_password) == MATCH
       new_hash = Argon2id(candidate_password, fresh_salt, new_profile)
```

Ở cách sai, `Argon2id(old_bcrypt_hash)` là hash của **chuỗi hash cũ**, không phải hash của mật khẩu người dùng. Nó không thể được verify bằng mật khẩu ban đầu theo giao thức mới, trừ khi triển khai một cơ chế xếp lớp phức tạp, riêng biệt và không phải migration thông thường.

### So sánh các chiến lược migration

| Chiến lược | Cần mật khẩu rõ? | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Rehash lúc đăng nhập thành công** | Có, từ chính request hợp lệ. | Chuyển đổi dần, thường không bắt người dùng đổi bí mật. | Người lâu không đăng nhập vẫn giữ hash cũ. |
| **Rehash khi đổi/reset mật khẩu** | Có, mật khẩu **mới** người dùng đặt. | Áp dụng chính sách mới ngay, salt mới, không cần giữ thuật toán cũ cho record sau reset. | Cần luồng thay mật khẩu/recovery hợp lệ. |
| **Buộc reset cho nhóm legacy** | Có, khi người dùng đặt mật khẩu mới. | Loại bỏ được record không thể/không nên verify. | Ma sát người dùng, tăng tải helpdesk và rủi ro recovery. |
| **Batch tính KDF trên hash cũ** | Không có plaintext. | Có thể làm phức tạp thêm việc bảo vệ một verifier cũ trong một số kiến trúc chuyên biệt. | **Không phải** rehash trực tiếp mật khẩu; không được coi đã chuyển đổi theo nghĩa chuẩn. |
| **Chờ tự động vô thời hạn** | Không. | Ít thay đổi hệ thống trước mắt. | Duy trì nợ bảo mật, record yếu có thể tồn tại mãi. |

Đối với đa số ứng dụng, giải pháp khả thi là kết hợp **rehash theo đăng nhập**, **writer chỉ tạo hash mới**, **reset có kiểm soát cho tài khoản không hoạt động** và một mốc **ngừng hỗ trợ thuật toán cũ** đã được phê duyệt.

## 3. Khi nào một record cần rehash?

Một hash không phải cứ “đã lâu” là cần cập nhật; cần so với **chính sách writer được phê duyệt** và khả năng bảo vệ thực tế.

| Tín hiệu | Ví dụ | Quyết định |
| --- | --- | --- |
| **Thuật toán cũ** | bcrypt/scrypt/PBKDF2 legacy trong khi writer hiện hành là Argon2id. | Rehash sau khi verifier legacy khớp. |
| **Work factor thấp hơn chuẩn hiện hành** | Argon2id `m,t,p` cũ hoặc bcrypt cost thấp. | Tạo record mới theo profile hiện hành sau khi xác minh. |
| **Phiên bản định dạng/thuật toán cũ** | PHC Argon2id version/profile không còn muốn ghi mới. | Verify có kiểm soát, sau đó chuyển sang writer mới. |
| **Salt hoặc format lịch sử** | Format thiếu metadata hoặc salt quá ngắn nhưng vẫn xác minh an toàn. | Nếu còn được phép verify, rehash với salt mới; nếu không, reset. |
| **Pepper/key version thay đổi** | Record gắn key ID cũ. | Tùy kiến trúc, cần password gốc hoặc quy trình rotation riêng. |
| **Hash đã theo đúng writer profile** | Argon2id v19 với tham số đã phê duyệt. | Không rehash chỉ vì có login mới. |
| **Record hỏng/không nhận diện** | Thiếu salt, cost bất thường hoặc scheme lạ. | **Fail closed**, không đoán thuật toán rồi rehash. |

**Rehash khác đổi mật khẩu:** người dùng tiếp tục dùng cùng bí mật. Chỉ khi có bằng chứng mật khẩu bị lộ, không đạt chính sách hiện hành hoặc tài khoản bị xâm phạm mới cần cân nhắc **buộc chọn mật khẩu khác**. Rehash không biến mật khẩu dễ đoán/đã lộ thành mạnh hơn; nó chỉ làm **tăng chi phí dò đoán ngoại tuyến từ record mới**, nếu secret không bị lộ ở nơi khác.

## 4. Chuẩn hóa định dạng và tách reader khỏi writer

Một hệ thống migration an toàn có **hai vai trò**:

- **Reader/verifier**: hỗ trợ các record hiện có, mỗi record được gắn đúng scheme/version/salt/cost và giới hạn tài nguyên.
- **Writer**: chỉ tạo record mới bằng **một profile hiện hành được phê duyệt**. Không tự hạ xuống hash cũ khi gặp lỗi hoặc thiếu thư viện.

### Format tự mô tả

Một chuỗi Argon2id theo định dạng PHC có thể trông như:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
```

Phần `<...>` chỉ là chỗ giữ chỗ; record thật được thư viện mật mã tạo. Cần lưu đủ thuật toán, version, tham số, salt và digest để verifier đọc được. Với bcrypt thường có format mang prefix/cost, còn PBKDF2/scrypt tùy ứng dụng có thể cần schema rõ ràng riêng.

| Trường record | Dùng để làm gì? | Kiểm tra trước verify |
| --- | --- | --- |
| `scheme` / `version` | Chọn đúng verifier và quy tắc encoding. | Chỉ nhận allowlist, không tin trường do client gửi. |
| `salt` | Phục hồi đầu vào KDF đã dùng để tạo record. | Kiểm tra format và độ dài hợp lệ theo profile lịch sử. |
| `cost` / `m,t,p` / `N,r,p` | Dùng đúng chi phí đã lưu. | Giới hạn profile để tránh tham số quá lớn/không hợp lệ gây DoS. |
| `hash/tag` | So kết quả xác minh. | Độ dài/encoding đúng, không xuất lên API/log. |
| `password_version` | Kiểm soát thay đổi song song. | Số phiên bản tin cậy do server cập nhật. |
| `pepper_key_id` (nếu có) | Chọn khóa xác minh còn trong thời gian chuyển đổi. | Bị giới hạn theo policy; thiếu khóa phải fail closed. |

**Lỗi cần tránh:** nếu Argon2id verify không khớp thì thử bcrypt/PBKDF2/MD5 “cho chắc”. Mỗi account/record phải được định danh scheme bằng **metadata phía server**; một thất bại xác minh không phải tín hiệu để chọn thuật toán yếu hơn.

## 5. Luồng rehash on login chuẩn

```mermaid
flowchart TD
    A["POST login: account + password qua TLS"] --> B["Rate limit, body limit, tải credential"]
    B --> C["Validate scheme/cost/format trong allowlist"]
    C --> D["Verify candidate với hash record cũ"]
    D --> E{"Password khớp?"}
    E -- "Không" --> F["Lỗi đăng nhập chung, ghi metadata an toàn"]
    E -- "Có" --> G{"Record cần nâng cấp?"}
    G -- "Không" --> H["Hoàn tất MFA/chính sách account"]
    G -- "Có" --> I["Tạo hash mới bằng password vừa verify, salt mới"]
    I --> J["CAS old record + password_version"]
    J --> K{"CAS thành công?"}
    K -- "Có" --> L["Ghi nhận migration, không chứa secret"]
    K -- "Không" --> M["Không overwrite; đọc lại state nếu cần"]
    L --> H
    M --> H
    H --> N["Chỉ cấp session sau đủ yếu tố"]
```

**Thứ tự xử lý cần được quyết định theo chính sách MFA:** sơ đồ minh họa rehash **ngay sau khi password khớp**, trong scope đang giữ mật khẩu rõ. Việc **rehash credential record không đồng nghĩa cấp quyền đăng nhập**. Nếu MFA bắt buộc, hệ thống vẫn chỉ cấp **pending challenge quyền tối thiểu** cho đến khi MFA hợp lệ.

### Tại sao có thể rehash trước khi hoàn tất MFA?

Mật khẩu rõ chỉ sẵn có khi người dùng vừa nhập. Nếu chờ đến khi MFA hoàn tất rồi mới rehash, ứng dụng dễ mắc sai lầm **lưu password trong pending MFA, session, Redis, queue hoặc cookie** trong vài phút. Cách này kéo dài thời gian lộ bí mật và tạo thêm bản sao.

Một phương án thực dụng, cần được policy chấp nhận:

1. **Verify password** theo record đang lưu.
2. Nếu hash lỗi thời, **tính Argon2id mới ngay khi còn password trong bộ nhớ** và CAS cập nhật record.
3. **Xóa/giảm thời gian tồn tại** của các buffer password mà ứng dụng kiểm soát được.
4. Bắt đầu/tiếp tục luồng MFA; **không** cấp session đầy đủ cho đến khi đủ yếu tố.

Kẻ tấn công có mật khẩu đúng nhưng thiếu MFA có thể kích hoạt một lần nâng cấp hash, nhưng **không tự được quyền truy cập**. Điều này có thể chấp nhận với một số hệ thống; cần audit, chống DoS và thiết kế ứng phó khi tài khoản bị khóa/đổi mật khẩu trong lúc chờ MFA.

**Nếu chính sách bắt buộc chỉ thay credential sau full MFA:** không giữ plaintext dài hạn để chờ. Có thể **yêu cầu người dùng nhập lại mật khẩu** sau khi hoàn tất MFA, hoặc chỉ chuyển đổi trong luồng đổi mật khẩu đã được xác thực; chấp nhận rằng một số phiên chưa migration. Không mặc định giữ password rõ trong pending state.

### Không nên làm gì sau khi password khớp?

- Không ghi password vào `pending_mfa`, session, job queue hoặc telemetry “để rehash sau”.
- Không coi password khớp là đủ để cấp JWT/session có quyền dữ liệu khi MFA chưa xong.
- Không buộc rehash thành công mới cho phép đăng nhập nếu lỗi chỉ là **sự cố ghi migration**, trừ khi chính sách yêu cầu; phân biệt rõ lỗi xác minh, lỗi KMS và lỗi CAS.
- Không phát event chứa plaintext hoặc hash record đầy đủ.
- Không tự động xác nhận rehash chỉ vì hàm tạo digest không ném exception; phải xác nhận cập nhật DB **thành công**.

## 6. Ví dụ Python: verifier legacy và writer Argon2id

Đoạn mã sau minh họa **logic chọn verifier và xác định cần rehash**. Ví dụ có một scheme hiện hành `argon2id-current` và một record lịch sử PBKDF2-HMAC-SHA256 theo **format giả định đã biết**. Những tham số PBKDF2 cũ trong ví dụ **không phải khuyến nghị cho mật khẩu mới**.

```python
from dataclasses import dataclass
import hashlib
import hmac
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type


@dataclass(frozen=True)
class Credential:
    account_id: str
    scheme: str
    password_hash_record: str
    password_version: int
    legacy_eligible: bool


@dataclass(frozen=True)
class VerifyOutcome:
    matched: bool
    needs_rehash: bool


class UnsupportedCredential(ValueError):
    pass


class CredentialVerifierUnavailable(RuntimeError):
    pass


writer = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # 64 MiB; profile minh họa.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Hai profile Argon2id cụ thể đã được giả định tồn tại.
# Production phải duyệt allowlist theo kiểm kê dữ liệu thật.
ARGON2_PROFILES = {(65536, 3, 1), (32768, 3, 1)}
ARGON2_PHC = re.compile(
    r"\A\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]{16,64}\$[A-Za-z0-9+/]{20,128}\Z"
)

# Format giả định: pbkdf2-sha256-v0$100000$<32 hex salt>$<64 hex dk>
PBKDF2_RECORD = re.compile(
    r"\Apbkdf2-sha256-v0\$(\d{1,7})\$([0-9a-f]{32})"
    r"\$([0-9a-f]{64})\Z"
)
LEGACY_PBKDF2_ITERATIONS = {100_000}  # Chỉ để verify record cũ.


def check_argon2_profile(record: str) -> None:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedCredential("malformed_argon2_record")
    match = ARGON2_PHC.fullmatch(record)
    if match is None:
        raise UnsupportedCredential("unsupported_argon2_format")
    profile = tuple(map(int, match.groups()[:3]))
    if profile not in ARGON2_PROFILES:
        raise UnsupportedCredential("disallowed_argon2_cost")


def verify_legacy_pbkdf2(candidate: str, record: str) -> bool:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedCredential("malformed_legacy_record")
    match = PBKDF2_RECORD.fullmatch(record)
    if match is None:
        raise UnsupportedCredential("unsupported_legacy_format")
    iterations = int(match.group(1))
    if iterations not in LEGACY_PBKDF2_ITERATIONS:
        raise UnsupportedCredential("disallowed_legacy_cost")

    salt = bytes.fromhex(match.group(2))
    expected = bytes.fromhex(match.group(3))
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8", "strict"),
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected)


def verify_existing(credential: Credential, candidate: str) -> VerifyOutcome:
    if type(candidate) is not str:
        raise ValueError("invalid_candidate_type")
    candidate_bytes = candidate.encode("utf-8", "strict")
    if len(candidate_bytes) > 1024:  # Giới hạn minh họa, không truncate.
        raise ValueError("candidate_too_large")

    if credential.scheme == "argon2id-current":
        check_argon2_profile(credential.password_hash_record)
        try:
            ok = writer.verify(credential.password_hash_record, candidate)
        except exceptions.VerifyMismatchError:
            return VerifyOutcome(False, False)
        except (exceptions.InvalidHashError, exceptions.VerificationError) as exc:
            raise CredentialVerifierUnavailable("argon2_verify_error") from exc
        return VerifyOutcome(ok, ok and writer.check_needs_rehash(
            credential.password_hash_record
        ))

    if credential.scheme == "pbkdf2-sha256-v0":
        if not credential.legacy_eligible:
            raise UnsupportedCredential("legacy_not_allowed")
        ok = verify_legacy_pbkdf2(candidate, credential.password_hash_record)
        return VerifyOutcome(ok, ok)

    raise UnsupportedCredential("unknown_password_scheme")


def create_new_argon2_record(verified_password: str) -> str:
    # Chỉ gọi với password đã verify hoặc password mới qua policy.
    # argon2-cffi tự sinh salt bằng nguồn ngẫu nhiên an toàn.
    return writer.hash(verified_password)
```

### Giới hạn của mã minh họa

- Mã cần cài `argon2-cffi`; **không phải endpoint production hoàn chỉnh**. Không có database, TLS, MFA, rate limit, đồng bộ resource, CAS, logging policy hoặc migration deadline.
- `ARGON2_PROFILES` chỉ thể hiện allowlist ví dụ; production cần kiểm tra độ dài/giải mã salt và tag, PHC version, chính sách thư viện và **profile được phê duyệt thực tế**. Regex không thay thế parser/verifier đầy đủ của thư viện.
- `legacy_eligible` phải là metadata **từ quá trình kiểm kê/migration tin cậy**; client không được tự gửi cờ bật legacy.
- Tham số `100_000` là **một profile cũ giả định**, không phải số vòng PBKDF2 khuyến nghị cho hệ thống mới.
- Không tự thử nhiều encoding/normalization chỉ vì một lần verify không khớp. Rule input của record legacy phải được xác định từ cách hệ thống cũ tạo hash.
- Trong implementation thực, verifier phải có kiểm soát thời hạn legacy; khi hết hạn hoặc không đủ tin cậy, dùng reset/recovery được bảo vệ.
- Phải giới hạn số phép KDF song song, tránh các profile quá tốn RAM/CPU và không log candidate password, pepper hoặc hash record.

### Vì sao check_needs_rehash không kiểm tra được mọi trường hợp?

`PasswordHasher.check_needs_rehash(record)` của `argon2-cffi` so record Argon2 với profile hiện hành của đối tượng hasher. Nó **không tự chuyển đổi** record PBKDF2/bcrypt/scrypt của ứng dụng; cần **phân nhánh scheme** và policy riêng.

Với record đã từng dùng pepper/prehash/encoding đặc biệt, chỉ kiểm tra `m,t,p` chưa đủ. Khi key ID, normalization rule hoặc phương thức xử lý đầu vào thay đổi, metadata và logic migration phải xét chúng. Ngược lại, đừng rehash lặp lại mỗi login vì so nhầm chuỗi salt ngẫu nhiên với một “chuỗi chuẩn”.

## 7. Cập nhật record bằng CAS để chống race

Giả sử:

```text
Request A: Login đúng password cũ -> chuẩn bị Argon2id rehash
Request B: Reset password hợp lệ -> lưu hash của password mới
Request A: UPDATE không có điều kiện -> ghi đè password mới
```

Đây là lỗi nghiêm trọng: người dùng vừa đổi/reset mật khẩu có thể bị khôi phục về mật khẩu cũ, dù application không bao giờ lưu plaintext. Cần **compare-and-swap (CAS)** hoặc optimistic locking theo phiên bản và bản ghi hiện tại.

### Schema gợi ý

```sql
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_scheme     TEXT NOT NULL,
    password_hash_record TEXT NOT NULL,
    password_version    BIGINT NOT NULL DEFAULT 1,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đây chỉ là **khung schema**, chưa có foreign key, constraints của scheme, auditing hay encryption at rest; ứng dụng cần thêm những kiểm soát đó theo kiến trúc thực tế.

### UPDATE có điều kiện

```sql
-- :... phải là tham số bind; chỉ sau khi đã verify đúng old record
-- và tạo new_hash theo writer hiện hành.
UPDATE account_credentials
SET password_scheme = 'argon2id-current',
    password_hash_record = :new_hash,
    password_version = password_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_old_scheme
  AND password_hash_record = :expected_old_record
  AND password_version = :expected_old_version;

-- 1 row: migration đã commit thành công.
-- 0 row: record đổi giữa chừng, tuyệt đối không UPDATE mù.
```

**Không mở transaction rồi giữ row lock suốt thời gian chạy Argon2id** nếu có thể tránh. Tính hash mới bên ngoài lock dài, rồi CAS ngắn. Nếu ứng dụng lưu password history, event audit hoặc trạng thái migration khác, cập nhật những thành phần cần nhất quán trong **cùng transaction** hoặc một workflow có ràng buộc.

### Khi CAS trả về 0 hàng

Có thể do một login khác đã rehash trước, hoặc một thao tác đổi/reset mật khẩu đã thay credential. Phải:

1. **Không ghi đè** record mới.
2. Đọc lại trạng thái và phân biệt trường hợp đã migration với trường hợp password bị thay đổi/khóa tài khoản.
3. Đánh giá liệu login đang xử lý có còn đủ điều kiện được cấp session không. Nếu password đã bị reset hoặc account vừa bị khóa, không nên cấp phiên dựa trên snapshot cũ.
4. Không tự verify lại với một KDF khác hoặc dùng mật khẩu cũ để đảo ngược reset.
5. Ghi metric `rehash_cas_conflict` không chứa plaintext/digest.

**Không xem CAS conflict là “password sai”** nếu password thực sự đã verify trước đó; nhưng cũng không xem nó là bằng chứng có thể tiếp tục login bất kể credential hiện tại đã thay đổi.

## 8. Tạo hash mới cần salt mới và profile hiện hành

Rehash phải dùng mật khẩu gốc **vừa được xác minh**, không phải digest cũ. API `PasswordHasher.hash` của Argon2 thường tạo salt ngẫu nhiên; nếu dùng thư viện khác, phải kiểm tra quy tắc sinh salt. Không lấy salt của record cũ chỉ để “giữ nguyên hash”.

| Thuật toán mục tiêu | Tham số quan trọng | Điểm vận hành |
| --- | --- | --- |
| **Argon2id** | Memory `m`, time `t`, parallelism `p`, salt/tag length, version. | Kiểm soát peak RAM và số tác vụ đồng thời. |
| **scrypt** | `N,r,p`, salt và dkLen. | Memory-hard, cần giới hạn `N,r,p` để tránh DoS. |
| **bcrypt** | Cost, prefix/version, salt; giới hạn đầu vào tùy thư viện. | Nhiều triển khai chỉ xét **72 byte** đầu; kiểm tra migration đặc biệt. |
| **PBKDF2-HMAC** | PRF, iteration count, salt, derived-key length. | CPU cost và yêu cầu tương thích/tuân thủ; cần benchmark và policy. |

**Không có một con số cost bất biến** được xem là đúng cho mọi production. Chọn profile theo hướng dẫn bảo mật được phê duyệt, thư viện đang dùng, phần cứng và benchmark. Khi nâng cost định kỳ, có thể thực hiện rehash on login ngay cả khi **không đổi thuật toán** (ví dụ Argon2id m/t/p cũ sang profile cao hơn).

### Phân biệt salting, pepper và migration

- **Salt:** giá trị ngẫu nhiên **không bí mật**, khác nhau ở mỗi hash record mới; lưu cùng record.
- **Pepper:** bí mật của dịch vụ nếu kiến trúc dùng, thường nằm ngoài credential database; có thể có key ID/version và cần quản lý xoay khóa.
- **Hash record:** dữ liệu nhạy cảm, không phải plaintext; không nên xuất đầy đủ ra log/tracing.
- **Password mới:** khi người dùng đổi password, không phải rehash; phải áp chính sách mật khẩu mới và tạo hash mới.

Đổi pepper có thể yêu cầu **password gốc** để tái tạo verifier, tùy thiết kế pre-hash/post-hash; một số cấu trúc HMAC bổ sung có thể xoay khóa theo quy trình riêng nếu giữ được vật liệu cần thiết. **Không được mặc nhiên** coi `rehash on login` là cơ chế rotation đủ cho mọi pepper design.

## 9. Bài toán hiệu năng: verify + rehash trong cùng request

Thông thường một lần đăng nhập chỉ phải **verify** bằng KDF. Khi cần nâng cấp, ứng dụng tính thêm **KDF mới**; trong một số giai đoạn còn phải kiểm tra password history hoặc hoàn tất MFA. Vì vậy migration có thể làm tăng CPU/RAM và độ trễ.

### Ví dụ ngân sách RAM

Giả sử writer dùng Argon2id với `m=65536 KiB` (64 MiB). Nếu có **8** rehash chạy đồng thời, riêng bộ nhớ làm việc chủ đạo có thể là:

\[
8 \times 64\ \mathrm{MiB} = 512\ \mathrm{MiB}.
\]

Chưa kể verify KDF cũ, heap ứng dụng, TLS, thread stacks, GC, DB drivers và overhead của native runtime. Nếu container có RAM limit gần mức trên, có nguy cơ OOM.

### Các điều khiển cần có

1. **Rate limit trước KDF** theo tài khoản, nguồn mạng và tín hiệu rủi ro để chống online guessing và việc cố kích hoạt rehash hàng loạt.
2. **KDF concurrency budget dùng chung** cho login, đăng ký, đổi/reset và rehash; không để từng endpoint có semaphore riêng khiến tổng cộng vượt RAM.
3. **Hàng đợi có giới hạn** với timeout/load shedding; không xếp plaintext password vào queue phân tán không bảo vệ.
4. Benchmark **verify legacy + Argon2id writer**, không chỉ benchmark Argon2id riêng lẻ.
5. Theo dõi p50/p95/p99 latency, CPU, RSS, số job chờ, CAS conflict và ảnh hưởng đến database.
6. Triển khai **canary/feature flag rehash** hoặc rate limiting cho việc nâng cấp, với policy rõ khi không còn ngân sách.
7. Không giảm cost **đích** một cách âm thầm để “tăng tỷ lệ migrated”; điều đó làm record mới vẫn yếu.

### Nếu verify đúng nhưng không đủ tài nguyên để rehash?

Một chính sách có thể cho phép **tiếp tục login theo yêu cầu MFA và trì hoãn migration** nếu lỗi chỉ là không thể cấp tài nguyên cho thao tác nâng cấp, đồng thời ghi sự kiện để xử lý ở lần sau. **Không** trì hoãn việc xác minh password hoặc MFA, và không cấp session khi trạng thái account/credential không còn hợp lệ.

Nếu KDF writer hoặc KMS/pepper đang lỗi có thể ảnh hưởng đến **toàn bộ khả năng xác minh**, phải phân loại riêng và **fail closed** khi không đủ điều kiện xác thực. Chính sách cần được phê duyệt trước khi có sự cố, không tùy tiện catch lỗi rồi trả thành công.

## 10. Trường hợp đặc biệt: bcrypt, Unicode, prehash và legacy

### Bcrypt và giới hạn đầu vào

Trong nhiều phiên bản bcrypt, tối đa **72 byte** đầu vào được xử lý; một số thư viện có thể **từ chối** password dài hơn thay vì tự cắt. Nếu record được tạo bởi thư viện có quy tắc cắt, **không thể đơn giản dùng password dài vừa verify bằng bcrypt rồi tuyên bố mọi byte đều đã được chứng minh**: các byte sau giới hạn có thể không tham gia phép verify cũ.

Đối với tài khoản có rủi ro này, cần một **quy trình migration đặc biệt**. Chẳng hạn yêu cầu người dùng **thiết lập mật khẩu mới** sau xác thực thích hợp, thay vì tự động coi toàn bộ ứng viên password dài là bí mật đã được record cũ xác thực. Chính sách phải ghi rõ cách xử lý password trên giới hạn, Unicode và thông báo đến người dùng.

### Unicode và biểu diễn mật khẩu

Hai chuỗi hiển thị giống nhau có thể có dãy code point/byte khác nhau. Hệ thống cũ có thể áp dụng NFC, NFKC, trim hoặc encoding khác, trong khi hệ thống mới dùng UTF-8 giữ nguyên. Một cuộc migration an toàn cần:

- Biết **chính xác rule cũ** khi verify record cũ, không thử mọi normalization để tăng xác suất khớp.
- Có quy tắc đầu vào **được công bố và nhất quán** cho writer mới.
- Không làm `trim()`/lowercase/truncate một cách im lặng trước hashing.
- Test với password có dấu tiếng Việt, ký tự kết hợp, khoảng trắng đầu/cuối, NUL theo giới hạn thư viện và độ dài tính bằng byte.
- Cân nhắc buộc **đặt lại mật khẩu** khi không thể chứng minh tương đương giữa rule cũ và mới.

### Legacy hash quá yếu hoặc metadata không còn

Với MD5/SHA-1 không salt hoặc record thiếu metadata, rủi ro dò đoán ngoại tuyến có thể không thể bù bằng MFA hay rate limit. Hệ thống cần đánh giá có cho phép xác minh trong **một ngoại lệ rất ngắn** hay buộc reset ngay. Không tự “đoán” salt/encoding/PRF rồi cho qua.

**Password KDF mạnh không tự bảo vệ trước credential stuffing** nếu đối thủ đã biết plaintext từ dịch vụ khác. Trong quá trình rehash nên giữ MFA, rate limit và phát hiện hành vi bất thường, không coi migration như giải pháp thay thế.

## 11. Triển khai nhiều phiên bản: reader-first rồi mới writer

Rehash on login có thể tạo **record với định dạng mới ngay trong request**. Nếu một nhóm app server vẫn chạy code chỉ hiểu định dạng cũ, người dùng sẽ đăng nhập **lúc được, lúc không** tùy node nhận request.

```mermaid
flowchart LR
    A["Thống kê record/scheme hiện tại"] --> B["Triển khai reader hỗ trợ cũ + mới"]
    B --> C["Xác nhận mọi node/worker/region đã tương thích"]
    C --> D["Bật writer mới + rehash canary"]
    D --> E["Theo dõi verify errors, migrations, RSS"]
    E --> F{"Ổn định?"}
    F -- "Có" --> G["Mở rộng dần tỷ lệ rehash"]
    F -- "Không" --> H["Tắt writer/rehash, giữ reader tương thích"]
    G --> I["Xử lý account chưa migrate"]
    I --> J["Tắt legacy verifier sau khi đủ điều kiện"]
```

### Phương án rollout

1. **Inventory:** đếm account theo scheme/profile, số active/inactive, phiên bản writer và thông số cần lưu.
2. **Reader-first:** phát hành verifier biết đọc cả legacy và Argon2id mới, nhưng **chưa viết record mới** cho đến khi toàn bộ consumer liên quan được nâng cấp.
3. **Canary:** bật rehash cho một phạm vi nhỏ, kiểm tra KDF cost, CAS, MFA, API lỗi, cơ sở dữ liệu và logging.
4. **Gradual rollout:** tăng dần tỷ lệ ở từng region/instance, không để config writer lệch ngoài policy.
5. **Catch-up:** theo dõi tài khoản ít đăng nhập; chuẩn bị chiến dịch reset/recovery có kiểm soát trước deadline.
6. **Decommission:** khi chỉ còn ít hoặc không còn record legacy, tắt các verifier cũ và bỏ config/khóa phụ thuộc theo quy trình phê duyệt.

### Rollback không chỉ là quay lại binary cũ

Khi bản mới đã ghi hash Argon2id, rollback sang binary chỉ nhận bcrypt sẽ **không đọc được credential mới**. Vì vậy:

- Giữ **reader tương thích hai định dạng** trong giai đoạn rollback.
- Có thể tắt **tạo hash mới/rehash** bằng feature flag được bảo vệ mà không tắt khả năng verify hash đã tạo.
- Tránh “rollback database về bản backup” vì có thể làm mất những lần đổi/reset password hợp lệ sau snapshot.
- Nếu cần thay đổi schema, phải thiết kế tương thích nhiều phiên bản hoặc migration có kế hoạch rõ; không xóa metadata salt/cost cũ sớm.
- Diễn tập rollback với tài khoản thử **đã rehash** và tài khoản **chưa rehash**.

## 12. Tài khoản không đăng nhập: giới hạn không thể né tránh

Chiến lược rehash on login chỉ nâng cấp những account **thực sự cung cấp mật khẩu đúng**. Với người không đăng nhập nhiều tháng/năm, record cũ sẽ còn nguyên.

| Nhóm tài khoản | Biện pháp thích hợp | Rủi ro cần tránh |
| --- | --- | --- |
| Đăng nhập thường xuyên | Rehash sau verify hợp lệ và CAS. | Tải KDF/rehash tăng đột ngột. |
| Không đăng nhập lâu | Thông báo, nhắc khôi phục/đặt lại trước mốc dừng legacy. | Email lừa đảo giả thông báo reset. |
| Account admin/quyền cao | Ưu tiên MFA chống phishing, đánh giá reset sớm và risk review. | Cho phép hash cực yếu tồn tại vì ít dùng. |
| Account service/không tương tác | Xem lại loại credential và chuyển sang token/key/mTLS/managed identity phù hợp. | Giả định bot sẽ “đăng nhập” để tự rehash. |
| Account nghi bị xâm phạm | Quy trình incident response, thu hồi phiên và reset credential khi cần. | Chỉ rehash mật khẩu đã lộ rồi coi sự cố kết thúc. |

Không cần ép người dùng **đổi mật khẩu theo lịch vô cớ** chỉ vì thời gian; nhưng khi thuật toán cũ không còn được phép hoặc có bằng chứng rủi ro cao, **migration hoặc reset có mục đích** là hợp lý. Cần kênh recovery đã được bảo vệ, tránh việc bỏ MFA cho account dormant bằng câu hỏi cá nhân dễ tra cứu.

## 13. Kết hợp với phát hiện mật khẩu đã lộ

Rehash xử lý **cách lưu mật khẩu**, còn kiểm tra breach list xử lý **mức độ dễ bị đoán/đã lộ của chính mật khẩu**.

- Khi người dùng **đăng ký/đổi/reset** password, kiểm tra ứng viên mới với nguồn breached/common passwords theo chính sách.
- Nếu password đã được xác minh khi login nhưng cũng nằm trong danh sách lộ, có thể yêu cầu đổi password theo quy trình an toàn, **không chỉ rehash cùng secret đã lộ**.
- Không thể quét toàn bộ record Argon2id/bcrypt trong database bằng cách so chuỗi với SHA-1 corpus; cần **plaintext ứng viên tại thời điểm hợp lệ** để đối chiếu, hoặc dùng tín hiệu sự cố khác.
- Không lưu thêm `SHA256(password)`/SHA-1 unsalted gắn account chỉ để tra cứu định kỳ; điều này tạo thêm kho verifier nhanh dễ bị dò ngoại tuyến.
- Nếu breach API lỗi, phân biệt `MATCH`, `NO_MATCH` và `UNAVAILABLE`; không tự coi source failure là “mật khẩu an toàn”.

### Rehash có bảo vệ trước việc mật khẩu bị lộ không?

Không. Nếu kẻ tấn công đã có plaintext do phishing, log hoặc breach khác, việc nâng bcrypt lên Argon2id **không khiến password ấy trở lại bí mật**. Lúc đó cần đổi mật khẩu, quản lý phiên, MFA, rate limit và xử lý sự cố.

## 14. Phiên đăng nhập, MFA và thay đổi credential đồng thời

Một sơ đồ ứng dụng thực cần tách **ba sự kiện**:

```text
password verified
    |
    +--> optional rehash record with CAS (không cấp quyền)
    |
    v
pending MFA / risk checks
    |
    v
fully authenticated session
```

Ở bước hoàn tất MFA, server phải kiểm tra **account vẫn có quyền đăng nhập**, challenge thuộc đúng account và credential version/điều kiện phiên vẫn phù hợp. Nếu password vừa bị reset, account bị khóa hoặc factor MFA bị thu hồi, không cấp phiên dựa vào pending state cũ mà không đánh giá lại.

### Các trường hợp đồng thời cần xét

| Sự kiện song song | Rủi ro | Biện pháp |
| --- | --- | --- |
| Hai login cùng rehash một record | Tốn KDF kép, một CAS trả 0 hàng. | CAS, idempotent outcome, rate limit và tránh báo thành công sai. |
| Login rehash và đổi password | Rehash ghi đè mật khẩu mới. | CAS theo old hash + version, kiểm tra trạng thái trước cấp phiên. |
| Login rehash và reset/recovery | Pending MFA từ password cũ tiếp tục cấp quyền sau reset. | Credential version/session policy, thu hồi pending và recheck account. |
| Login rehash và khóa account | Rehash thành công nhưng session không được cấp. | Rehash không tạo quyền; auth policy kiểm tra trạng thái ở bước cuối. |
| Nhiều instance có profile writer khác nhau | Hash liên tục bị nâng/hạ hoặc không thống nhất. | Policy version chung, startup validation và config drift alerts. |
| Rehash và pepper rotation | Không biết dùng key ID nào để verify/ghi mới. | Phiên bản hóa verifier, kế hoạch rotate và giữ key hợp lệ trong thời gian chuyển đổi. |

**Đừng dùng password_version làm quyền phiên theo cách máy móc.** Một lần rehash tăng version nhưng **không thay mật khẩu**; nếu hệ thống tự coi mọi tăng version là password reset và thu hồi mọi session, có thể gây logout hàng loạt không cần thiết. Nên phân biệt **credential material version**, **secret-changed/authentication epoch**, và **hash-migration version** theo kiến trúc, rồi định nghĩa rõ cái nào hủy pending/session.

## 15. Logging, giám sát và kế hoạch đóng migration

Metrics nên giúp đo tiến độ và phát hiện sự cố mà **không thu bí mật**:

| Metric / event | Ý nghĩa | Không được ghi |
| --- | --- | --- |
| `credential_count_by_scheme` | Tỷ lệ record Argon2id/bcrypt/scrypt/PBKDF2 còn lại. | Full password hash record, salt, user password. |
| `rehash_attempted` | Số lần quyết định tạo record mới. | Plaintext candidate, OTP, pepper. |
| `rehash_committed` | Số lần CAS thành công, có version/profile metadata. | New PHC string đầy đủ. |
| `rehash_cas_conflict` | Tải/cạnh tranh với login/change/reset khác. | Old/new hash hoặc thông tin bí mật. |
| `legacy_verify_error` | Record không được hỗ trợ, malformed, cost bất thường. | Full record, account enumeration ở public response. |
| `kdf_latency_p95/p99` | Độ trễ xác minh/rehash theo profile. | Mật khẩu hoặc request body. |
| `kdf_peak_rss` / `jobs_inflight` | Giám sát memory/concurrency trên instance. | Bí mật trong heap dump/diagnostics. |
| `migration_deadline_remaining` | Còn bao nhiêu thời gian trước khi tắt legacy. | Email hoặc danh sách account ở metric label. |

### Đánh giá và thu hồi legacy verifier

Một kế hoạch migration có thể chia làm các mốc:

1. **Bắt đầu:** kiểm kê record, chủ sở hữu, risk assessment, profile writer, các profile legacy cho phép.
2. **Ổn định reader:** mọi node đọc được record cũ và mới, không có fallback ngoài allowlist.
3. **Nâng cấp:** bật rehash on login, theo dõi tỷ lệ chuyển đổi và ngân sách KDF.
4. **Xử lý tồn đọng:** thông báo nhóm dormant, hỗ trợ reset/recovery và xử lý tài khoản đặc quyền.
5. **Tắt legacy:** dừng verify scheme yếu khi đã đạt điều kiện phê duyệt; không giữ mã cũ mãi chỉ vì một vài account ít hoạt động.
6. **Đóng kiểm toán:** chứng minh writer chỉ tạo record mới, reader legacy đã được tắt, key/config cũ thu hồi đúng cách, rollback đã được cập nhật.

**Không có một tỷ lệ hoàn thành mặc định** (ví dụ 99%) phù hợp mọi hệ thống. Một account quản trị quan trọng chưa được chuyển đổi có thể đáng lo hơn nhiều account khách hàng không hoạt động. Tiêu chí đóng cần dựa trên **risk owner và mức độ nhạy cảm**, không chỉ số đếm.

## 16. Lỗi phổ biến khi triển khai rehash on login

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Hash lại chuỗi hash cũ thay vì mật khẩu. | Record mới không verify đúng mật khẩu gốc theo cơ chế mới. | Chỉ rehash từ ứng viên đã verify. |
| Dùng writer profile hiện hành để verify trực tiếp record legacy mà bỏ cost/salt cũ. | Người dùng hợp lệ bị từ chối hoặc parser lỗi. | Chọn đúng verifier, profile và salt từ record. |
| Nếu Argon2id verify không khớp thì thử MD5/bcrypt. | Tạo downgrade và logic mơ hồ. | Chọn scheme từ metadata đáng tin, không fallback theo lỗi. |
| Rehash bất kể `needs_rehash`. | Tăng tải và ghi DB mỗi lần login. | So policy profile/version, chỉ nâng khi cần. |
| Giữ password rõ trong pending MFA nhiều phút. | Rò bí mật qua session/cache/dump/log. | Rehash ngay trong password scope hoặc yêu cầu nhập lại sau MFA. |
| Cấp session đầy đủ sau password stage vì rehash đã commit. | Bypass MFA. | Rehash record không đồng nghĩa hoàn thành xác thực. |
| Rehash UPDATE không kiểm tra version. | Ghi đè mật khẩu vừa đổi/reset. | CAS old record + version, xử lý conflict. |
| Coi CAS conflict là lỗi password rồi khóa tài khoản. | Lockout sai và tải helpdesk. | Đọc lại state, phân biệt race với mismatch. |
| Rollback binary chỉ hỗ trợ thuật toán cũ. | Không verify được hash mới đã ghi. | Reader-first, rollback giữ hỗ trợ format mới. |
| Lưu lại cả hash cũ mãi mãi “cho an toàn”. | Tăng diện tích dữ liệu verifier yếu bị lộ. | Retention có kiểm soát, chỉ giữ dữ liệu theo yêu cầu cụ thể. |
| Dùng cùng salt cũ để tạo hash mới. | Mất lợi ích salt mới, khó quản lý format. | CSPRNG sinh salt mới khi hash lại. |
| Chấp nhận cost từ record bất kỳ rồi chạy KDF. | Có thể bị DoS khi tham số quá lớn. | Validate profile/size trước KDF. |
| Di chuyển bcrypt dài nhưng không đánh giá 72-byte rule. | Vô tình chấp nhận suffix chưa được record cũ xác minh. | Kiểm tra encoding/byte behavior, có thể yêu cầu password mới. |
| Gọi “migration xong” dù còn account dormant. | Legacy verifier tồn tại vô hạn. | Có deadline, reset/recovery cho tồn đọng. |
| Giảm KDF cost mục tiêu khi tải migration tăng. | Password hash mới vẫn yếu. | Giới hạn concurrency, rollout chậm hơn hoặc tăng capacity. |
| Log PHC string/pepper/password để debug migration. | Tạo thêm dữ liệu nhạy cảm, tăng rủi ro leak. | Chỉ log profile ID, trạng thái và metric an toàn. |

## 17. Tình huống thực hành

**Tình huống A — Từ PBKDF2 cũ sang Argon2id.** Một account có record `pbkdf2-sha256-v0` với cost lịch sử. Khi người dùng login đúng, ứng dụng quyết định nâng cấp.

*Phân tích:* Verifier PBKDF2 chỉ dùng salt/iterations của record cũ, sau khi khớp dùng password vừa nhập để tạo Argon2id với salt mới. CAS cập nhật scheme + hash + version, giữ MFA và hạn chế KDF đồng thời.

**Tình huống B — Dùng `argon2.hash(stored_bcrypt_hash)`.** Developer nghĩ đây là cách tránh xử lý password rõ.

*Phân tích:* Argon2id nhận digest cũ chứ không phải password, nên không thể dùng mật khẩu gốc verify như Argon2id bình thường. Cần password gốc tại login/đổi/reset, hoặc xây cơ chế xếp lớp riêng đã được phân tích, không gọi nó là migration trực tiếp.

**Tình huống C — Người dùng reset mật khẩu khi login khác đang rehash.** Rehash chạy xong sau reset và muốn ghi record cũ.

*Phân tích:* UPDATE không điều kiện sẽ ghi đè reset. Dùng CAS và kiểm tra credential version; khi conflict không retry mù và không cấp session dựa vào credential vừa bị thay đổi.

**Tình huống D — TOTP MFA chưa xong, rehash đã commit.** Người dùng nhập đúng password nhưng không nhập OTP.

*Phân tích:* Hash có thể đã được nâng theo policy, nhưng **không có session đầy đủ**. Không giữ plaintext trong pending MFA, không coi `rehash_committed` là `login_success`.

**Tình huống E — Hệ thống muốn chỉ rehash sau MFA.** Developer đề xuất lưu password rõ trong Redis chờ OTP 10 phút.

*Phân tích:* Đây là mở rộng nguy cơ lộ bí mật. Nếu yêu cầu full MFA mới đổi credential, có thể yêu cầu **nhập lại password** ở phiên được xác thực hoặc chấp nhận rehash ở lần khác; không lưu plaintext trong pending state.

**Tình huống F — Phát hành Argon2id rồi rollback sang bản chỉ hiểu bcrypt.** Một phần account đã được rehash; các account đó bắt đầu lỗi login.

*Phân tích:* Tính tương thích reader phải xuất hiện **trước** writer mới; khi rollback vẫn phải giữ verifier cho record Argon2id đã tạo. Không sửa prefix hash để ép verifier cũ đọc.

**Tình huống G — Bcrypt và password dài có Unicode.** Thư viện cũ có giới hạn 72 byte, thư viện mới dùng toàn bộ byte khi tạo Argon2id.

*Phân tích:* Việc verify bcrypt cũ có thể không xác thực toàn bộ suffix dài. Cần migration policy riêng, có thể yêu cầu chọn mật khẩu mới sau xác thực phù hợp; không mặc nhiên đánh đồng các chuỗi có chung 72 byte đầu.

**Tình huống H — Nâng cost Argon2id trong lúc bị bot nhắm.** Các lần verify thành công hợp lệ kích hoạt thêm rehash; latency p99 và RSS tăng mạnh.

*Phân tích:* Hạn KDF concurrency và rate limit trước KDF, canary và benchmark. Nếu thiếu capacity, áp dụng chính sách trì hoãn migration có kiểm soát thay vì hạ work factor không được phê duyệt.

**Tình huống I — Vẫn còn 3% tài khoản không hoạt động sau nhiều tháng.** Nhóm đề xuất giữ verifier PBKDF2-v0 mãi mãi.

*Phân tích:* Cần đánh giá mức nhạy cảm, thông báo và đường reset/recovery có kiểm soát, deadline và chủ sở hữu rủi ro. Rehash on login không thể chuyển đổi account không bao giờ cung cấp password; số liệu tồn đọng phải được xử lý trực tiếp.

## 18. Ma trận kiểm thử migration

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Record Argon2id đúng profile, password đúng | Verify thành công, **không** rehash/ghi DB. |
| Record Argon2id profile cũ, password đúng | Rehash sang profile hiện hành với salt mới. |
| Record PBKDF2/bcrypt legacy đã được phép, password đúng | Verify theo profile cũ, tạo record mới và CAS. |
| Password sai trên bất kỳ scheme nào | Không rehash, không cấp session, rate limit phù hợp. |
| Scheme không nhận diện hoặc legacy hết hạn | Fail closed hoặc hướng recovery theo policy, không fallback. |
| Record cost cực lớn/không hợp lệ | Từ chối trước khi gọi KDF tốn tài nguyên. |
| Hai login cùng record cũ | Tối đa một CAS thành công; không ghi đè. |
| Rehash và đổi password đồng thời | CAS rehash trả 0, password mới không bị ghi đè. |
| Password bị reset trong pending MFA | Không cấp session dựa trên credential version cũ. |
| Password đúng, MFA sai/hết hạn | Có thể rehash theo policy nhưng **không** có session đầy đủ. |
| Lỗi DB lúc ghi hash mới | Phân loại migration failure, không đánh đồng với sai password. |
| KMS/pepper key không tồn tại | Không verify bằng đường thiếu pepper; fail closed. |
| Unicode/NUL/whitespace/bcrypt >72 byte | Rule tương thích được kiểm thử; không cắt/normalize tùy ý. |
| Password hash mới tạo hai lần cùng plaintext | Salt ngẫu nhiên, hai record khác nhau và đều verify được. |
| Deploy mixed-version/readers | Mọi node đang phục vụ hiểu record do writer tạo. |
| Rollback sau canary | Bản rollback đọc được cả hash mới và cũ đã tồn tại. |
| Load nhiều login và rehash đồng thời | RSS/CPU/latency trong giới hạn đo, KDF limit hoạt động. |
| Account không hoạt động đến deadline | Có phương án reset/recovery, không giữ legacy vô hạn. |
| Logs/APM/proxy/error tracker | Không chứa password rõ, full hash, pepper, cookie hoặc OTP. |

### Ví dụ kiểm thử mức ứng dụng

```python
# Pseudocode mô tả mong đợi, không chạy độc lập:
legacy = fixture_pbkdf2_record_for_test_user()
outcome = verify_existing(legacy, "TEST-ONLY-CORRECT-PASSWORD")
assert outcome.matched and outcome.needs_rehash

candidate_new_hash = create_new_argon2_record(
    "TEST-ONLY-CORRECT-PASSWORD"
)
assert writer.verify(candidate_new_hash, "TEST-ONLY-CORRECT-PASSWORD")

# Repo giả lập transaction/CAS.
assert repository.cas_update(
    account_id=legacy.account_id,
    expected_version=legacy.password_version,
    expected_hash=legacy.password_hash_record,
    new_hash=candidate_new_hash,
) is True

# Nếu một password reset đã đổi version, rehash cũ không ghi đè được.
assert repository.cas_update(
    account_id=legacy.account_id,
    expected_version=legacy.password_version,
    expected_hash=legacy.password_hash_record,
    new_hash=create_new_argon2_record("TEST-ONLY-CORRECT-PASSWORD"),
) is False
```

Các hàm `fixture_pbkdf2_record_for_test_user` và `repository.cas_update` chỉ là **interface minh họa**. Test thật cần dùng database và thư viện KDF phù hợp, mô phỏng transaction cạnh tranh, MFA, session revocation, trạng thái KMS và feature flag, không dùng password người dùng thật.

## 19. Checklist triển khai rehash khi đăng nhập

- [ ] Có **inventory** record theo scheme/profile và risk owner cho mỗi ngoại lệ legacy.
- [ ] Writer hiện hành chỉ tạo hash bằng KDF/cost được phê duyệt; không tạo MD5/SHA-1/SHA-256 nhanh cho password.
- [ ] Reader chọn verifier theo metadata đáng tin, validate profile trước KDF và không fallback khi mismatch.
- [ ] Kiểm thử Argon2id, bcrypt, scrypt, PBKDF2 và encoding legacy đúng với record thực sự tồn tại.
- [ ] Chỉ rehash sau **password verify khớp**; không hash hash cũ và không nâng khi password sai.
- [ ] Dùng password gốc trong scope ngắn, salt mới từ CSPRNG, tham số writer hiện hành.
- [ ] Có quyết định policy về thời điểm rehash so với MFA; không giữ plaintext trong pending MFA/session/queue.
- [ ] Cấp phiên đầy đủ **chỉ sau khi** MFA/chính sách account hoàn tất.
- [ ] CAS theo old record + password_version; kiểm tra CAS conflict và trạng thái account trước cấp phiên.
- [ ] Không lưu vô hạn credential hash cũ; nếu lưu password history, có retention và policy riêng.
- [ ] KDF concurrency, rate limit, CPU/RAM budget và benchmark đã kiểm tra với cả verify + rehash.
- [ ] Pepper/key ID, KMS outage và rotation được xử lý theo thiết kế, không bỏ secret khi lỗi.
- [ ] Reader-first rollout, canary và rollback đã diễn tập với hash mới được ghi.
- [ ] Có chiến lược account ít hoạt động, deadline và đường reset/recovery được bảo vệ.
- [ ] Theo dõi tỷ lệ migration, verify error, CAS conflict, KDF latency/RSS mà không log bí mật.
- [ ] Với bcrypt >72 byte/Unicode/normalization đặc biệt, có policy xác thực tương thích hoặc buộc chọn mật khẩu mới.
- [ ] Phân biệt nâng thuật toán với xử lý mật khẩu đã lộ: có thể cần **đổi mật khẩu**, MFA và session revocation.
- [ ] Đã kiểm thử race với password change/reset, MFA, account lock, multi-region và rollback.

## 20. Ghi nhớ

**Rehash khi đăng nhập** là phương pháp nâng cấp password hash khi ứng dụng vừa biết một mật khẩu **đã được xác minh đúng**. Quy trình phải **verify bằng record cũ trước**, kiểm tra có thực sự cần nâng cấp, sau đó **hash lại mật khẩu gốc với salt mới và profile hiện hành**, cuối cùng ghi bằng **CAS** để không ghi đè các thay đổi khác.

Trong hệ thống có MFA, **rehash thành công không phải đăng nhập thành công**. Có thể rehash ngay ở password stage để tránh lưu plaintext qua thời gian chờ MFA, nhưng quyền truy cập chỉ được cấp sau khi đầy đủ yếu tố và kiểm tra trạng thái account. Muốn kết thúc migration phải xử lý cả **tài khoản không hoạt động, chi phí KDF dưới tải, tương thích reader/rollback, pepper và nguy cơ mật khẩu đã lộ**.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — nâng cấp thuật toán/work factor, Argon2id, bcrypt, scrypt, PBKDF2, salt và pepper.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication và xử lý kết quả xác thực.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, bước xác thực và quản lý factor.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset password, recovery token và kiểm soát phiên.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — lưu và xác minh memorized secrets, bảo đảm xác thực.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cơ chế, tham số và định dạng Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify`, `hash` và `check_needs_rehash`.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý pepper, khóa và vòng đời bí mật.
