# Schema lưu password hash: thiết kế database để xác minh và nâng cấp mật khẩu an toàn

## 1. Vì sao schema lưu mật khẩu là một quyết định bảo mật?

Một nền tảng học tập triển khai Argon2id cho tài khoản mới nhưng vẫn có người dùng cũ với bcrypt, scrypt và PBKDF2. Nếu database chỉ có cột `password_hash VARCHAR(60)`, việc ghi chuỗi Argon2id dài hơn có thể thất bại hoặc bị cắt. Nếu cột chỉ lưu digest mà thiếu salt, cost hoặc thuật toán, ứng dụng không biết xác minh những bản ghi lịch sử. Nếu lúc nâng cost một tác vụ rehash ghi đè mật khẩu vừa được reset, người dùng có thể bị khóa hoặc mật khẩu cũ bất ngờ hợp lệ trở lại.

Đây là các lỗi **thiết kế schema và vòng đời dữ liệu**, không thể sửa chỉ bằng chọn thư viện mật mã mạnh. Một database phù hợp phải:

1. Lưu **password verifier một chiều**, không lưu mật khẩu rõ hoặc bí mật có thể giải mã để “gửi lại mật khẩu”.
2. Lưu hoặc suy ra từ định dạng chuẩn **thuật toán, phiên bản, salt, work factor và kết quả** đủ để verify về sau.
3. Tách **metadata mật mã** khỏi **trạng thái tài khoản, xác thực nhiều yếu tố, token khôi phục và session**.
4. Hỗ trợ **hash mới với salt/cost mới**, **verify hash lịch sử**, **rehash-on-login** và đổi/reset mật khẩu.
5. Có **ràng buộc dữ liệu, phân quyền, audit, backup và cập nhật nguyên tử** để chống sửa hoặc đọc dữ liệu trái phép.
6. Cho phép thay đổi schema, thư viện và thuật toán mà không gây downtime hoặc mất khả năng đăng nhập.

Bài **“Schema lưu password hash”** thuộc chương **Database**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Nội dung gắn với mục tiêu của mô-đun: lưu và xác minh mật khẩu trước tấn công dò đoán **ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

**Thông điệp cốt lõi:** **schema không cần biết mật khẩu gốc; nó cần giữ đúng verifier và đủ ngữ cảnh để hệ thống xác minh, chuyển đổi và thu hồi credential một cách an toàn.**

## 2. Threat model: khi database bị đọc trộm hoặc bị sửa

| Tình huống | Điều kẻ tấn công có | Yêu cầu đặt ra cho schema và kiến trúc |
| --- | --- | --- |
| **Dump database chỉ đọc** | Verifier, salt, cost, metadata và có thể dữ liệu tài khoản | Dùng KDF chuyên dụng, salt độc lập, work factor phù hợp; tránh password rõ |
| **Lộ backup/replica** | Bản sao password verifiers có thể tồn tại lâu | Phân quyền, mã hóa backup, thời hạn giữ và hủy dữ liệu |
| **Lộ log truy vấn/ORM** | Có thể có verifier hoặc giá trị input nếu log sai | Không log password, token, pepper; hạn chế xuất verifier |
| **SQL injection chỉ đọc** | Có thể trích xuất bảng credential | Query tham số hóa, phân quyền DB tối thiểu, không trao quyền `SELECT` bừa bãi |
| **Kẻ tấn công ghi DB** | Có thể đổi hash, profile, cờ reset, trạng thái account | Kiểm soát quyền ghi, audit, tách trách nhiệm và phát hiện toàn vẹn bất thường |
| **Chiếm ứng dụng auth** | Có thể thấy password lúc request và truy vấn database | Bảo vệ runtime, secret handling, logging, KMS và phân quyền; schema không tự ngăn RCE |
| **Lộ pepper/KMS key** | Bổ sung khả năng kiểm tra verifier nếu có bản dump | Giữ pepper ngoài database, quản lý quyền truy cập/rotation và ứng phó sự cố |
| **Thử mật khẩu trực tuyến** | Gửi nhiều request login, có thể gây cạn RAM KDF | Rate limit, MFA và giới hạn số tác vụ KDF; không phải chức năng riêng của schema |

**Salt không phải bí mật.** Salt riêng thường nằm ngay trong chuỗi password hash cùng các tham số. Kẻ có database có thể thấy nó; lợi ích salt là loại bỏ một số tối ưu dùng chung giữa các hash, không phải che giấu thuật toán.

**Hash không phải encryption.** Mã hóa ổ đĩa/database-at-rest và TLS bảo vệ các kênh/bề mặt khác; chúng **không thay** password hashing có work factor. Nếu một bản dump verifier bị lộ, kẻ tấn công có thể thử mật khẩu ứng viên trên phần cứng riêng, không chịu rate limit API.

## 3. Dữ liệu tối thiểu của một password verifier

Thông tin cần để xác minh một password hash gồm:

| Thuộc tính | Vai trò | Có phải bí mật? |
| --- | --- | --- |
| **Algorithm / variant** | Phân biệt Argon2id, bcrypt, scrypt, PBKDF2-HMAC-SHA256… | Không |
| **Format / algorithm version** | Giải mã đúng cấu trúc legacy và variant được hỗ trợ | Không |
| **Salt** | Giá trị ngẫu nhiên riêng mỗi hash, dùng lại khi verify | Không |
| **Work factor** | Argon2id `m,t,p`; bcrypt cost; scrypt `N,r,p`; PBKDF2 iterations | Không |
| **Digest / verifier output** | Kết quả dẫn xuất để xác minh ứng viên | Không phải password rõ, nhưng **nhạy cảm** |
| **Input policy version** | Quy tắc Unicode/UTF-8/legacy preprocessing | Không, nhưng quan trọng để xác minh đúng |
| **Pepper key ID**, nếu dùng | Chọn đúng phiên bản secret ngoài DB | Key ID không phải pepper; phải kiểm soát |
| **Credential state/version** | Phát hiện thay/reset hoặc thu hồi trong lúc request đang xử lý | Không phải bí mật, nhưng cần bảo vệ tính toàn vẹn |

Một số format như **PHC string của Argon2id** hoặc chuỗi bcrypt đã chứa thuật toán, cost, salt và digest. **Không cần lặp từng trường** `argon2_memory`, `argon2_salt`, `argon2_hash` nếu parser chính thức của thư viện đọc được tất cả từ một chuỗi chuẩn. Nhưng ứng dụng vẫn có thể cần metadata **riêng về chính sách đầu vào, trạng thái tài khoản và version phục vụ concurrency**.

### 3.1. Hai lựa chọn lưu trữ

**Lựa chọn A — verifier tự mô tả:** một cột `verifier` chứa PHC Argon2id hoặc bcrypt MCF, cộng với `scheme_id`/`input_policy_version` do server quản lý. Phù hợp khi thư viện xuất chuỗi định dạng được hỗ trợ lâu dài.

**Lựa chọn B — metadata tách trường:** dùng khi PBKDF2/scrypt hoặc hệ thống legacy **không có chuỗi tự mô tả chuẩn được lựa chọn**. Lưu `algorithm`, `format_version`, `salt`, `iterations/N/r/p`, `digest` và input policy. Cần parser/adapter tương ứng và constraint chặt.

Không có một chuỗi `$scrypt$...` hoặc PBKDF2 nào được mọi thư viện hiểu giống nhau. Nếu tự thiết kế **envelope serialize**, đó là định dạng dữ liệu có version, không phải lý do tự viết thuật toán KDF.

## 4. Chuỗi Argon2id và bcrypt: dữ liệu nằm trong format như thế nào?

### 4.1. Argon2id PHC

Một chuỗi minh họa về **cấu trúc**, không phải hash thực:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Trong đó `m` thường là bộ nhớ tính bằng KiB, `t` là số passes, `p` là parallelism. Salt và digest được mã hóa theo định dạng PHC. Thư viện có thể lưu tham số khác tùy phiên bản; ứng dụng nên dùng parser/`verify()` chính thức thay vì tự tách bằng `split("$")` rồi triển khai thuật toán.

Khi tạo hash mới bằng `PasswordHasher.hash()`, thư viện thường tự sinh salt CSPRNG và gói cost vào verifier. Khi đăng nhập, `PasswordHasher.verify(stored_hash, candidate)` dùng **salt/cost lịch sử từ chuỗi đã lưu**, không tự tạo salt mới.

### 4.2. Bcrypt MCF

Một dạng cấu trúc minh họa:

```text
$2b$12$<bcrypt-salt-and-digest-encoded>
```

Prefix như `$2a$`, `$2b$`, `$2y$` phản ánh variant/lịch sử thư viện; cost là tham số logarithmic. Nhiều định dạng bcrypt dài **60 ký tự ASCII**. **Không dùng `VARCHAR(60)` làm kích thước chuẩn cho mọi thuật toán**: Argon2id/PBKDF2 hoặc các envelope khác có thể dài hơn.

Lưu ý **giới hạn 72 byte** của nhiều triển khai bcrypt: 72 byte **không phải 72 ký tự Unicode**; một số phiên bản cũ cắt đầu vào trong khi bản mới có thể từ chối. Schema không sửa được vấn đề này; phải có `input_policy_version` và verifier legacy phù hợp.

### 4.3. Đừng xác định thuật toán chỉ từ độ dài

32 ký tự hex có thể là MD5 nhưng cũng có thể là ID hoặc token. 64 ký tự hex có thể là digest SHA-256 trực tiếp hoặc dữ liệu khác. **Không được nhận diện “hash cũ” rồi tự thử nhiều công thức MD5/SHA-1/SHA-256** khi thiếu nguồn gốc đáng tin. Với bản ghi không xác định, yêu cầu reset/recovery có xác minh hoặc điều tra lịch sử hệ thống.

## 5. Thiết kế schema PostgreSQL cơ sở: một credential mật khẩu hiện hành

Ví dụ sau dùng **PostgreSQL** và một số giả định rõ ràng:

- Mỗi tài khoản có tối đa **một password credential đang hoạt động**. MFA/passkey và session lưu ở bảng khác.
- Mọi verifier được biểu diễn bằng **một chuỗi có cấu trúc mà registry của ứng dụng hiểu**. Với PBKDF2/scrypt legacy có thể dùng adapter mã hóa format có version hoặc bảng metadata riêng.
- `scheme_id` là tên profile của **server**, không được client tự gửi.
- Password hash chưa chắc là dữ liệu công khai; chỉ code xác thực có quyền đọc.

### 5.1. DDL minh họa

```sql
-- PostgreSQL: schema giáo dục, không áp trực tiếp vào production
-- mà không cân nhắc migrations/permissions/workload.

CREATE TABLE accounts (
    account_id UUID PRIMARY KEY,
    login_identifier TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE password_credentials (
    account_id UUID PRIMARY KEY
        REFERENCES accounts(account_id) ON DELETE CASCADE,

    -- Chuỗi verifier tự mô tả hoặc format nội bộ có version.
    -- COLLATE "C" tránh so/chuẩn hóa locale vô tình ở cột này;
    -- KHÔNG dùng so sánh SQL thay cho KDF.verify().
    verifier TEXT COLLATE "C" NOT NULL,
    scheme_id TEXT NOT NULL,
    input_policy_version TEXT NOT NULL,
    pepper_key_id TEXT NULL, -- Chỉ key ID, tuyệt đối không có pepper.

    -- Tăng khi người dùng đổi/reset bí mật hoặc credential bị thay.
    password_secret_version BIGINT NOT NULL DEFAULT 1,
    -- Tăng khi record verifier thay đổi, kể cả rehash cùng password.
    hash_revision BIGINT NOT NULL DEFAULT 1,

    password_changed_at TIMESTAMPTZ NOT NULL,
    hash_updated_at TIMESTAMPTZ NOT NULL,
    must_reset_password BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT pc_verifier_size
        CHECK (octet_length(verifier) BETWEEN 32 AND 1024),
    CONSTRAINT pc_scheme_nonempty
        CHECK (length(scheme_id) BETWEEN 1 AND 80),
    CONSTRAINT pc_input_policy_nonempty
        CHECK (length(input_policy_version) BETWEEN 1 AND 80),
    CONSTRAINT pc_password_secret_version_positive
        CHECK (password_secret_version >= 1),
    CONSTRAINT pc_hash_revision_positive
        CHECK (hash_revision >= 1),
    CONSTRAINT pc_hash_not_before_password
        CHECK (hash_updated_at >= password_changed_at)
);
```

Các giới hạn **32–1024 byte** và **80 ký tự** chỉ minh họa **trần kỹ thuật**; phải đo định dạng thật và legacy trước khi quyết định. Constraint thời gian `hash_updated_at >= password_changed_at` là một giả định đơn giản phù hợp nếu timestamp được ghi nhất quán trong cùng hệ thống; **dữ liệu import hoặc clock lệch có thể cần migration/kiểm tra trước** thay vì áp một cách máy móc.

Nếu ứng dụng hỗ trợ người dùng chỉ có SSO/passkey, có thể không có hàng trong `password_credentials`. **Không tự sinh mật khẩu mặc định** chỉ để lấp bảng. Quan hệ 1–1 ở đây không yêu cầu mọi tài khoản bắt buộc có mật khẩu.

### 5.2. Vì sao dùng `TEXT` thay vì cột chiều dài cố định?

| Kiểu cột | Ưu/nhược điểm với password verifier |
| --- | --- |
| `CHAR(60)` | Có padding và giả định cố định không phù hợp khi chuyển Argon2id/PBKDF2 |
| `VARCHAR(60)` | Tương thích một số bcrypt nhưng không đủ cho PHC hoặc envelope khác |
| `VARCHAR(255)` | Có thể phù hợp một số định dạng, nhưng dễ phải thay schema khi thêm metadata |
| `TEXT` + constraint kích thước được kiểm tra | Linh hoạt, có thể đặt trần kỹ thuật và version format; phù hợp ví dụ |
| `BYTEA` | Hữu ích khi lưu output dạng binary với metadata riêng; cần đảm bảo parser/type rõ |

Trong PostgreSQL, `TEXT` không tự có giới hạn dài tùy ý; vì vậy dùng **validation ứng dụng và constraint tương xứng** để ngăn dữ liệu bất thường. Không chọn trần 1024 nếu định dạng thật trong hệ thống hợp lệ dài hơn.

### 5.3. Collation của verifier và định danh khác nhau

Verifier cần giữ **đúng byte/chuỗi serialization**. Không được dùng database collation case-insensitive hoặc gọi `LOWER(verifier)`. Các ký tự Base64 phân biệt hoa/thường; đổi một ký tự có thể làm hỏng hash.

Ngược lại, `login_identifier` có thể có quy tắc chuẩn hóa và unique key riêng (email/username); **không dùng chính quy tắc normalization của định danh để biến đổi password**. Không cho khóa chính của credential là email có thể thay đổi: liên kết bằng `account_id` ổn định giúp quá trình đổi email không phải di chuyển hash.

## 6. Với PBKDF2 hoặc scrypt: khi nào lưu metadata riêng?

Nếu một hệ thống tự gọi API `hashlib.pbkdf2_hmac` hoặc `hashlib.scrypt`, thư viện có thể trả về **bytes digest**, không kèm một chuỗi định dạng chung. Khi ấy một schema với metadata riêng sẽ dễ kiểm toán.

### 6.1. Bảng minh họa dành cho legacy tách trường

```sql
-- Dùng khi legacy thật sự có thông số KDF tách rời.
-- Không cần tạo bảng này nếu định dạng tự mô tả hiện tại
-- đã đủ và có parser chính thức được duyệt.
CREATE TABLE legacy_password_verifiers (
    account_id UUID PRIMARY KEY
        REFERENCES accounts(account_id) ON DELETE CASCADE,
    algorithm_id TEXT NOT NULL,
    format_version SMALLINT NOT NULL,
    salt BYTEA NOT NULL,
    derived_key BYTEA NOT NULL,
    pbkdf2_iterations INTEGER NULL,
    scrypt_n INTEGER NULL,
    scrypt_r INTEGER NULL,
    scrypt_p INTEGER NULL,
    input_policy_version TEXT NOT NULL,
    pepper_key_id TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (octet_length(salt) BETWEEN 8 AND 64),
    CHECK (octet_length(derived_key) BETWEEN 16 AND 128),
    CHECK (format_version > 0),
    CHECK (
        (algorithm_id = 'pbkdf2_hmac_sha256'
         AND pbkdf2_iterations > 0
         AND scrypt_n IS NULL AND scrypt_r IS NULL AND scrypt_p IS NULL)
        OR
        (algorithm_id = 'scrypt'
         AND pbkdf2_iterations IS NULL
         AND scrypt_n > 1 AND scrypt_r > 0 AND scrypt_p > 0)
    )
);
```

Đây là **mô hình chuyển đổi**, không phải yêu cầu tạo hai bảng chứa đồng thời hai verifier hoạt động của cùng tài khoản. Nếu ứng dụng có cả bảng legacy và bảng hiện hành, phải **quy định rõ nguồn dữ liệu xác thực duy nhất, trạng thái chuyển đổi và thứ tự đọc** để không vô tình chấp nhận mật khẩu cũ sau khi đã migrate.

**Constraint `iterations > 0` không đủ bảo vệ DoS.** Ứng dụng vẫn phải có **allowlist các profile lịch sử được phép** và trần CPU/RAM trước khi thực hiện KDF. Với scrypt, tham số `N` còn phải thỏa các ràng buộc thuật toán (ví dụ dạng lũy thừa hai) và memory cap; CHECK SQL đơn giản chỉ ngăn dữ liệu quá vô lý.

### 6.2. Không “tự chế password hashing”

Thiết kế envelope hoặc bảng metadata chỉ quyết định **cách lưu và đọc verifier**, không phải việc tự phát minh công thức như `SHA256(salt || password)` hoặc `SHA256(SHA256(password))`. Mật khẩu do con người chọn có entropy không đều, nên hash nhanh thông thường không phù hợp chống dò đoán ngoại tuyến.

Nếu cần chọn KDF mới, cân nhắc Argon2id khi phù hợp; scrypt, bcrypt và PBKDF2 theo môi trường, lịch sử và yêu cầu tuân thủ. Dùng **thư viện được bảo trì**, salt độc lập, work factor được benchmark, không dựa vào “thuật toán nào cho digest dài hơn”.

## 7. Phiên bản hóa format, thuật toán, input policy và pepper

Một bản ghi có thể mang:

```text
account_id             = UUID nội bộ
scheme_id              = argon2id_phc_v19
verifier               = $argon2id$v=19$m=...$...
input_policy_version   = nfc_utf8_v1
pepper_key_id          = NULL  (nếu không dùng pepper)
password_secret_version = 3
hash_revision          = 8
password_changed_at    = thời điểm chọn secret hiện tại
hash_updated_at        = thời điểm rehash gần nhất
```

**`scheme_id` và prefix/format bên trong verifier phải nhất quán.** Nếu `scheme_id=argon2id_phc_v19` nhưng payload có `$2b$`, đó là dữ liệu mâu thuẫn; không thử fallback ngẫu nhiên. Parser/adapter được chọn theo registry của server và phải kiểm tra shape, version, chi phí và giới hạn input trước khi verify.

### 7.1. Phân biệt hai loại version

- **`password_secret_version`:** thể hiện thời điểm bí mật dùng để chứng minh danh tính được **đổi, reset hoặc thu hồi**; dùng khi quyết định session hiện tại còn có hiệu lực không.
- **`hash_revision`:** thể hiện lần thay đổi **bản ghi verifier**, kể cả khi chỉ rehash cùng mật khẩu để tăng cost; dùng cho CAS và đồng bộ dữ liệu.

Nếu gộp cả hai thành một trường, mỗi lần bảo trì rehash có thể làm **vô hiệu phiên không cần thiết** hoặc khiến logic stale-auth phức tạp. Nếu dùng một trường duy nhất, phải tài liệu hóa chính sách và kiểm tra rõ ảnh hưởng đến phiên; hai trường giúp mô hình sắc nét hơn.

### 7.2. Input policy không được thay âm thầm

Giữa Unicode raw UTF-8 và NFC có khác biệt:

```python
import unicodedata

a = "\u00e9"     # U+00E9
b = "e\u0301"    # U+0065 U+0301

assert a != b
assert a.encode("utf-8") != b.encode("utf-8")
assert unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b)
```

Nếu một legacy hash được tạo từ input raw, việc bật NFC cho tất cả tài khoản có thể làm **thay đổi tập mật khẩu được chấp nhận**. Lưu `input_policy_version` và chỉ đổi nó theo kế hoạch đã đánh giá. Không tự `trim()`, `lower()` hay xóa dấu password như với email.

### 7.3. Pepper key ID không phải pepper secret

Nếu có pepper, **giá trị secret phải nằm ngoài database password hashes**, ví dụ KMS/HSM/secret manager, không lưu trong `pepper_key_id` hay một cột `pepper_value`. Key ID chỉ giúp chọn phiên bản đã được phép. Khi KMS lỗi, không được bỏ pepper hoặc rơi về verify bằng công thức yếu.

## 8. Tạo mật khẩu mới: đường ghi database cần bảo đảm điều gì?

Một luồng đăng ký hoặc đổi/reset mật khẩu hợp lệ thường:

1. Xác thực quyền thực hiện thao tác và trạng thái account, MFA/step-up hoặc recovery token theo bối cảnh.
2. Nhận **mật khẩu mới** qua TLS, kiểm tra kích thước, chính sách độ dài, blocklist mật khẩu yếu/đã lộ và quy tắc Unicode được công bố.
3. Chọn **profile đích đã duyệt** (ví dụ Argon2id với `m,t,p` được benchmark), không để client tự chọn cost.
4. Gọi thư viện hash để sinh **salt CSPRNG mới** và verifier mới.
5. Ghi verifier + metadata + các version/time liên quan **nguyên tử**, xử lý xung đột và session.
6. Không ghi mật khẩu, OTP, recovery token hay pepper vào log/queue/job.

### 8.1. Ví dụ Python dùng `argon2-cffi`

```python
from argon2 import PasswordHasher

# Profile ví dụ, KHÔNG là tham số chung cho mọi môi trường.
# Cần benchmark CPU/RAM/latency/concurrency và đánh giá security policy.
PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: khoảng 64 MiB cho mỗi lần hash.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

CURRENT_SCHEME = "argon2id_phc_v19"
CURRENT_INPUT_POLICY = "nfc_utf8_v1"


def prepare_new_password(password: str) -> bytes:
    # Validation/password blocklist/trần input đã chạy trước.
    # Áp cùng quy tắc UTF-8/NFC khi tạo và verify verifier này.
    import unicodedata
    normalized = unicodedata.normalize("NFC", password)
    return normalized.encode("utf-8", "strict")


def make_password_verifier(new_password: str) -> dict[str, str]:
    prepared = prepare_new_password(new_password)
    return {
        "verifier": PASSWORD_HASHER.hash(prepared),  # Salt mới mỗi lần.
        "scheme_id": CURRENT_SCHEME,
        "input_policy_version": CURRENT_INPUT_POLICY,
    }
```

Ví dụ trên **chưa chứng minh người dùng có quyền tạo/đổi mật khẩu**, cũng chưa kiểm tra độ mạnh đầy đủ. Phải dùng password policy cụ thể và **không đưa secret vào database bằng cách lưu thêm cột `password_plaintext`** để hỗ trợ migration.

### 8.2. Không cần cột `salt` riêng với PHC chuẩn

`PasswordHasher.hash()` tự sinh salt và đưa nó vào chuỗi PHC. Việc thêm một cột `salt` sao chép từ verifier thường **không cần thiết**, thậm chí gây lệch dữ liệu nếu hai bản sao không cùng thay đổi.

Nếu dùng KDF API không tự mô tả (PBKDF2/scrypt raw), **cần** lưu salt/cost riêng hoặc gói trong envelope có version; đó là trường hợp khác. Quyết định lưu một nơi hay nhiều nơi phải có **nguồn dữ liệu duy nhất** và parser nhất quán.

## 9. Xác minh mật khẩu: schema giúp chọn đúng verifier lịch sử

Luồng đăng nhập nên đọc đúng **record credential của account**, sau đó chọn adapter theo metadata đáng tin cậy.

```mermaid
flowchart TD
    A["POST /login + password qua TLS"] --> B["Rate limit, kiểm tra kích thước, KDF budget"]
    B --> C["Tra cứu account_id và password_credentials"]
    C --> D{"scheme/input policy hợp lệ?"}
    D -->|Không| E["Lỗi chung; recovery/điều tra theo policy"]
    D -->|Có| F["Verify bằng format, salt, cost và input policy lịch sử"]
    F --> G{"Khớp password?"}
    G -->|Không| H["Lỗi xác thực chung; không cấp session"]
    G -->|Có| I["Đánh giá must_reset, compromise, MFA và account state"]
    I --> J{"Có cần rehash và đủ ngân sách?"}
    J -->|Có| K["Hash lại với profile đích, salt mới"]
    K --> L["CAS update, không ghi đè reset/change"]
    J -->|Không| M["Xác minh version còn hiệu lực"]
    L --> M
    M --> N["Chỉ tạo session sau khi hoàn tất chính sách xác thực"]
```

### 9.1. Vì sao không viết `WHERE password_hash = :candidate`?

Candidate là **mật khẩu rõ** do người dùng nhập; password verifier không phải mật khẩu để so trực tiếp trong SQL. Không gửi candidate vào câu lệnh truy vấn hoặc nhờ database tính `MD5(candidate)`.

**Sai:**

```sql
-- PHẢN VÍ DỤ, không dùng:
SELECT account_id
FROM accounts
WHERE login_identifier = :login
  AND password_hash = MD5(:candidate_password);
```

**Đúng về ranh giới:**

```sql
-- Query lấy metadata bằng account_id/định danh, không đưa password vào SQL.
SELECT account_id, verifier, scheme_id, input_policy_version,
       pepper_key_id, password_secret_version, hash_revision,
       must_reset_password
FROM password_credentials
WHERE account_id = :account_id;
```

Password ứng viên chỉ đi vào **thư viện KDF verify** ở dịch vụ xác thực. Chú ý query phải dùng parameter binding thật của driver/ORM, không nối chuỗi SQL từ input.

### 9.2. Lỗi phản hồi và account enumeration

Nếu account chưa tồn tại trả lỗi nhanh trong khi account tồn tại chạy Argon2id, thời gian phản hồi có thể khác nhau. Với những hệ thống cần giảm rò thông tin này, có thể cân nhắc **dummy verify với hash hợp lệ được chuẩn bị sẵn**, nhưng nó tiêu CPU/RAM thật. Rate limit và KDF concurrency phải đặt **trước** cả nhánh dummy verify.

Không trả ra ngoài thông tin `scheme_id=legacy_bcrypt`, `must_reset_password=true` hoặc số lần sai mật khẩu cho request chưa xác thực. Chi tiết lỗi phục vụ vận hành nên nằm trong audit nội bộ có kiểm soát.

## 10. Rehash-on-login: cần transaction và hai loại version

Rehash là việc dùng **mật khẩu vừa verify đúng** để tạo hash mới với salt/cost mới. Nó không có nghĩa người dùng đã đổi mật khẩu, vì secret họ nhớ vẫn như cũ.

### 10.1. Race nguy hiểm

```text
T1: Request A đọc verifier cũ và verify password cũ thành công.
T2: Request A bắt đầu rehash Argon2id.
T3: Request B reset password; ghi verifier mới, tăng secret version.
T4: Request A rehash xong và ghi verifier của password cũ.

Nếu UPDATE chỉ theo account_id:
    Password cũ lại có thể được chấp nhận sau reset.
```

Đây là lý do **`account_id` là khóa chính chưa đủ cho câu lệnh ghi rehash**. Cần compare-and-swap (CAS) theo dữ liệu và revision đã đọc.

### 10.2. SQL cập nhật có điều kiện

```sql
-- Chỉ sau khi verify thành công trên record đã đọc.
-- :new_verifier phải có salt CSPRNG mới và target profile được duyệt.

UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :new_scheme_id,
    input_policy_version = :target_input_policy_version,
    pepper_key_id = :new_pepper_key_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND verifier = :previous_verifier
  AND scheme_id = :previous_scheme_id
  AND hash_revision = :previous_revision
  AND password_secret_version = :observed_secret_version
  AND must_reset_password = FALSE
RETURNING hash_revision;
```

Nếu **không trả về hàng nào**, đã có thay đổi hoặc record không còn đủ điều kiện; bỏ kết quả rehash, không retry bằng `UPDATE account_id` trống điều kiện. Với pepper, các trường verifier/profile/key ID phải cập nhật **cùng một câu lệnh/transaction**.

**Không tự thay `input_policy_version`** khi chỉ tăng cost nếu điều đó làm thay đổi cách hiểu mật khẩu. Chỉ chuyển normalization sau khi đã đánh giá compatibility. Cũng không sửa `password_changed_at` hoặc xóa trạng thái compromise/forced reset trong luồng rehash.

### 10.3. CAS xong chưa đủ để cấp session

Ngay cả khi CAS thất bại đúng cách, **request A đã verify password cũ trước khi request B reset**. Nếu A vẫn cấp session đầy đủ mà không kiểm tra lại `password_secret_version`, nó có thể dùng bằng chứng xác thực đã lỗi thời.

Trước khi hoàn tất đăng nhập, kiểm tra version bí mật đã đọc còn hiệu lực, trạng thái account và MFA; nếu secret đã đổi/reset, yêu cầu xác thực lại theo policy. Việc kiểm tra và phát hành phiên cũng cần thiết kế chống race, chẳng hạn gắn phiên với secret version và từ chối phiên có version cũ khi truy cập các thao tác nhạy cảm.

## 11. Đổi/reset mật khẩu phải là giao dịch riêng, không phải rehash

Khác với rehash, **password change/reset thật** tạo secret mới và cần:

- Xác minh quyền đổi qua password hiện tại + step-up, hoặc token reset có entropy cao, đúng mục đích, hạn ngắn và dùng một lần.
- Tạo verifier mới với **salt mới** và profile hiện hành.
- Cập nhật `password_secret_version`, `hash_revision`, `password_changed_at` và `hash_updated_at`.
- Xử lý trạng thái forced reset/compromise **chỉ sau khi đã xác minh** quy trình theo chính sách.
- Thu hồi hoặc vô hiệu hóa session/refresh token/risk grant thích hợp.
- Ghi audit và thông báo qua kênh phù hợp, không chứa password mới.

Ví dụ SQL **được thực hiện trong transaction sau khi quyền đổi được xác minh**:

```sql
BEGIN;

UPDATE password_credentials
SET verifier = :new_password_verifier,
    scheme_id = :current_scheme,
    input_policy_version = :current_input_policy,
    pepper_key_id = :pepper_key_id,
    password_secret_version = password_secret_version + 1,
    hash_revision = hash_revision + 1,
    password_changed_at = :now,
    hash_updated_at = :now,
    must_reset_password = FALSE
WHERE account_id = :account_id
  AND password_secret_version = :expected_secret_version
RETURNING password_secret_version;

-- Nếu không có hàng: ROLLBACK, xử lý xung đột.
-- Các tác động liên quan session và reset-token consumption cần
-- atomic hoặc phối hợp qua outbox/transaction đáng tin.

COMMIT;
```

**Điều kiện `expected_secret_version` không thay thế xác minh token/reauthentication**. Token reset đã dùng/hết hạn, yêu cầu thiếu MFA hoặc account không có quyền phải bị từ chối **trước khi cập nhật**. Đối với token một lần, việc đánh dấu đã dùng và đổi mật khẩu nên diễn ra trong một transaction hoặc cơ chế tương đương ngăn replay.

### 11.1. Outbox thay vì “đã đổi password nhưng quên revoke session”

Nếu hệ thống có nhiều dịch vụ xử lý session/notifications, cập nhật password và phát event riêng lẻ có thể xảy ra tình huống: commit DB thành công, message bus lỗi, các phiên cũ vẫn tồn tại. Một **transactional outbox** giúp ghi sự kiện cùng transaction, worker gửi ra sau. Tuy nhiên **không nên chỉ dựa vào xử lý bất đồng bộ** để chặn ngay phiên đã bị thu hồi; có thể cần kiểm tra `password_secret_version` trong authorization/session middleware.

## 12. MFA, passkey, reset token và session không nằm chung cột password hash

Một schema sạch tách những **đối tượng có vòng đời và nghĩa bảo mật khác nhau**.

| Đối tượng | Nơi lưu gợi ý | Lưu ý |
| --- | --- | --- |
| Password credential | `password_credentials` | Verifier một chiều, salt/cost/format, trạng thái/version |
| Passkey/WebAuthn | `webauthn_credentials` | Public key, credential ID, counter/flags/metadata; không lưu private key của người dùng |
| TOTP authenticator | `mfa_authenticators` với secret được mã hóa bảo vệ | TOTP seed là bí mật **cần sử dụng để tính mã**, khác password hash |
| Recovery codes | `recovery_codes` | Digest/HMAC của code entropy cao, một lần, theo account |
| Reset tokens | `password_reset_tokens` | Chỉ lưu digest của token đủ entropy, expiry và used/revoked |
| Session/refresh tokens | `sessions` hoặc token store | Token bí mật, TTL, revoke/version/session policy |
| Audit events | `auth_events` | Lý do/trạng thái không chứa password, OTP, pepper, token |

TOTP seed không thể được xác minh theo cùng mô hình password hash khi hệ thống cần tạo/kiểm tra mã TOTP; nó thường cần được bảo vệ bằng mã hóa/secret-management phù hợp. Ngược lại, **password của người dùng không nên được lưu dưới dạng mã hóa có thể giải mã**.

### 12.1. Bảng reset token minh họa

```sql
CREATE TABLE password_reset_tokens (
    token_id UUID PRIMARY KEY,
    account_id UUID NOT NULL
        REFERENCES accounts(account_id) ON DELETE CASCADE,
    token_digest BYTEA NOT NULL UNIQUE,
    purpose TEXT NOT NULL DEFAULT 'password_reset',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL,
    CHECK (octet_length(token_digest) = 32),
    CHECK (expires_at > created_at)
);
```

Ví dụ này giả định reset token được tạo từ **CSPRNG với entropy cao**, server chỉ lưu **SHA-256 digest** của token và kiểm tra one-time/expiry. Không được suy ra rằng **SHA-256 trực tiếp là đủ để lưu mật khẩu do con người đặt**: password thường có entropy thấp hơn nhiều. Việc sử dụng token cũng phải ràng buộc `account_id` và `purpose`, được tiêu thụ nguyên tử trong luồng reset.

### 12.2. Tách version auth khỏi session lifetime

Cookie có thể được refresh mà không có xác thực mới. Đừng xem thời điểm refresh phiên là `password_changed_at` hoặc `auth_time`. Khi password đổi, một session đang hoạt động phải được xử lý theo chính sách; session lưu secret/version giúp middleware nhận biết phiên được tạo trước lần đổi mật khẩu.

## 13. Truy vấn, index và khả năng mở rộng

Không tối ưu bảng password hash như bảng analytics thông thường. Phần lớn request cần:

1. Tra cứu `accounts` theo định danh đã chuẩn hóa (có index/unique đúng chính sách).
2. Tra cứu một `password_credentials` theo `account_id` qua **primary key**.
3. Verify ở **dịch vụ ứng dụng**, không phải làm phép KDF trong SQL.
4. Khi cần, CAS update một bản ghi credential.

Không tạo index trên toàn bộ `verifier` chỉ để “tăng tốc tìm mật khẩu”. Không có truy vấn nghiệp vụ hợp lệ “tìm mọi người cùng password hash”: salt ngẫu nhiên khiến hai người có cùng password thường có verifier khác nhau.

### 13.1. Inventory theo thuật toán

Để lên kế hoạch migration, có thể cần thống kê:

```sql
-- Chạy bằng vai trò vận hành được phân quyền,
-- chỉ trả về số lượng tổng hợp, không trả verifier.
SELECT scheme_id, input_policy_version, COUNT(*) AS credential_count
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY credential_count DESC;
```

Những metadata này vẫn cần kiểm soát công bố vì có thể phản ánh trạng thái bảo mật của hệ thống. Với nhóm nhỏ có khả năng tiết lộ tài khoản, áp chính sách giới hạn/suppression phù hợp.

### 13.2. Có nên lưu thuật toán thành enum?

`ENUM` hoặc `CHECK scheme_id IN (...)` giúp tránh giá trị sai, nhưng mỗi thuật toán/profile mới đòi schema migration. Với hệ thống chuyển đổi nhiều phiên bản, một **registry do ứng dụng kiểm soát** và constraint dữ liệu tối thiểu có thể linh hoạt hơn. Nếu dùng enum/checklist ở DB, phải triển khai **schema tương thích trước khi code mới ghi giá trị mới**. Không chọn giải pháp dựa trên “càng nhiều cột constraint càng an toàn” mà bỏ qua khả năng vận hành.

### 13.3. Không phân vùng hoặc lưu lịch sử password verifier bừa bãi

Một bảng `password_hash_history` chứa tất cả verifier cũ giúp kẻ lấy dump có **nhiều mục tiêu dò đoán hơn**. Nếu chính sách buộc ngăn tái sử dụng mật khẩu, cần phân tích cách lưu bằng chứng phù hợp, retention, phạm vi hash và rủi ro riêng; không mặc định giữ mọi verifier cũ vô hạn.

**Không xóa lịch sử audit bắt buộc chỉ để giảm rủi ro**, nhưng audit nên lưu **sự kiện/metadata tối thiểu** chứ không phải password hoặc toàn verifier khi không có lý do rõ.

## 14. Phân quyền database, bảo vệ backup và logging

### 14.1. Nguyên tắc quyền tối thiểu

| Actor | Quyền cần thiết điển hình | Quyền cần tránh |
| --- | --- | --- |
| Auth service | Đọc/ghi verifier theo phạm vi account đã được xác thực ở service; CAS | `DROP TABLE`, superuser hoặc đọc hàng loạt không kiểm soát |
| API không liên quan tới auth | Có thể chỉ cần `account_id`/profile không nhạy cảm | Đọc toàn bộ `verifier`/pepper key ID |
| Analytics | Tổng hợp đã cho phép | Dump mọi hash ra data lake hoặc log |
| Support | Trạng thái hỗ trợ và audit đã giới hạn | Xem password, hash đầy đủ, reset token |
| DBA/backup | Quyền vận hành cần thiết, audit và cơ chế truy cập có kiểm soát | Dùng backup chưa mã hóa/chia sẻ qua ticket |
| Migration job | Quyền có thời hạn, theo kế hoạch, kiểm tra version | Bypass authorization/recovery hoặc truy xuất password rõ |

Tách credential trong bảng riêng giúp **cấp quyền cột/bảng hợp lý** và hạn chế ORM `SELECT *` vô tình đưa hash sang API hồ sơ người dùng. Trong hệ thống lớn, có thể dùng service sở hữu credential, tách network, KMS và audit.

### 14.2. Backup và replica là bản sao nhạy cảm

Một database dump cũ vẫn chứa hash với cost lịch sử kể cả sau khi production đã nâng cấp. Cần:

- Mã hóa backup, kiểm soát người được tải/khôi phục, ghi audit và giới hạn retention.
- Có chính sách với backup production đem sang staging: **không copy password hashes của người dùng thật** khi có thể dùng dữ liệu synthetic.
- Bảo vệ replica, snapshot, disaster recovery, export và công cụ BI.
- Kiểm thử restore có kiểm soát; phương án dừng quyền và xóa bản backup theo chính sách.
- Phân tích khả năng phải reset mật khẩu nếu có bằng chứng bản backup hash yếu bị lộ.

### 14.3. Đừng ghi verifier hoặc password vào log

Không ghi request body chứa mật khẩu, `repr()` object credential, SQL bind values có verifier, exception chứa input, pepper, TOTP seed, token reset hay session cookie. Khi debug lỗi verifier, log **event ID, scheme/profile ID, loại lỗi, app version, thời gian và rule ID tối thiểu**; không đưa secret vào logging/tracing/metrics.

## 15. Chuyển đổi schema trong môi trường đang chạy

Một hệ thống cũ có thể chỉ có `accounts.password_hash`. Chuyển sang `password_credentials` nên tránh lỗi mất dữ liệu hoặc ép người dùng reset hàng loạt.

### 15.1. Trình tự expand–migrate–contract

1. **Inventory:** thống kê thuật toán/format cũ từ nguồn đáng tin, kiểm tra salt/cost/input policy; không đoán 32/40/64 hex là thuật toán cụ thể.
2. **Expand:** thêm bảng/cột mới, constraint và code đọc có fallback legacy **theo metadata đã được xác nhận**, không xóa cột cũ ngay.
3. **Backfill metadata:** di chuyển verifier **nguyên vẹn**, gắn profile ID đã có căn cứ; record unknown cần theo dõi riêng.
4. **Dual-read có kiểm soát:** trong giai đoạn chuyển tiếp, xác định nguồn chân lý và ưu tiên. **Không cho phép hai hash khác nhau cùng có hiệu lực** ngoài chính sách đã tài liệu hóa.
5. **Reader trước writer:** mọi node phải verify format mới trước khi bật tạo hash Argon2id/rehash.
6. **Feature flag migration:** bật dần ghi ở schema mới, dùng CAS, giám sát và khả năng rollback.
7. **Contract:** chỉ xóa cột/bảng legacy khi không còn tài khoản phụ thuộc hoặc đã có đường reset/recovery đã được xác minh.

### 15.2. Đừng gán cost mới vào hash cũ

Nếu một digest PBKDF2 được tạo với 200.000 iterations, ghi lại `iterations=600000` mà **không tính lại** sẽ làm verify sai. Cũng không thể thêm `m=65536` vào một bcrypt hash rồi gọi đó là Argon2id.

Để rehash, phải **verify mật khẩu ứng viên thật với salt/cost cũ**, tạo hash mới với salt/cost mới và CAS. Nếu chỉ có verifier cũ mà không có password, không thể chuyển đổi mật mã sang Argon2id; cần rehash-on-login hoặc reset đã xác minh.

### 15.3. Rollback code phải đọc được dữ liệu mới

Nếu node mới đã tạo Argon2id hash mà bản rollback chỉ biết bcrypt, quay code về bản cũ có thể khiến người dùng vừa đăng ký/rehash không đăng nhập được. Schema mới có thể tương thích nhưng **định dạng verifier đã ghi không tương thích**.

Chuẩn bị ma trận **old-reader/new-reader × old-hash/new-hash** trước rollout. Có thể giữ writer cũ đến khi mọi reader hỗ trợ format mới, sau đó bật writer bằng feature flag. Không hạ hash về thuật toán yếu chỉ để rollback nhanh.

## 16. Các lỗi schema phổ biến

| Anti-pattern | Vì sao nguy hiểm? | Thay thế |
| --- | --- | --- |
| `password VARCHAR(255)` lưu plaintext | Database bị lộ là lộ mật khẩu | Password KDF với salt/cost |
| `encrypted_password` giải mã được để gửi lại | Lộ khóa dẫn đến lộ hàng loạt password | Verifier một chiều; reset an toàn |
| `SHA256(password)` trong SQL | Hash quá nhanh, dễ dò đoán offline | Argon2id/scrypt/bcrypt/PBKDF2 đúng cấu hình |
| Salt toàn dịch vụ hoặc cố định | Mất lợi ích salt riêng mỗi hash | Salt CSPRNG mới cho mỗi verifier |
| `VARCHAR(60)` dành cho tất cả hash | Không đủ cho Argon2id/format khác | `TEXT` với validation thích hợp |
| Lưu hash theo collation case-insensitive | Có thể thay/so chuỗi verifier sai | Bảo toàn byte/serialization; verify bằng thư viện |
| Không lưu cost/format | Không biết verify legacy | PHC/MCF hoặc metadata có version |
| Ghi pepper cạnh hash | Dump DB lấy cả verifier và secret bảo vệ | Pepper trong KMS/HSM riêng |
| Một cột `is_mfa_verified` vĩnh viễn trên user | Trộn trạng thái phiên/MFA với credential | MFA event/session/step-up policy có hạn |
| Lưu reset token rõ | DB leak có thể dùng token chưa hết hạn | Digest của token entropy cao, TTL, một lần |
| `SELECT *` trả hash trong API profile | Lộ verifier không cần thiết | Bảng/role riêng, DTO rõ trường |
| Cập nhật hash chỉ theo `account_id` | Rehash có thể ghi đè password mới | CAS theo version/revision/hash cũ |
| Rehash sửa `password_changed_at` | Gây sai expiration/audit | Phân biệt `hash_updated_at` |
| Cùng lúc chấp nhận password hash ở bảng cũ và mới tùy tiện | Có thể giữ password đã thu hồi còn hợp lệ | Một nguồn chân lý; migration có state |
| Xóa cột legacy trước khi mọi account migrate | Lockout người dùng | Reader-first/writer-later, recovery |
| Tăng cost bằng cách sửa số trong hash | Verifier không còn khớp | Rehash từ password đã verify |
| Chỉ dựa `CHECK` DB để chống KDF DoS | Cost cao vẫn có thể được parse/executed | Allowlist profile + KDF quota trước verify |

## 17. Bộ kiểm thử cho schema password hash

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| DB-01 | Tạo tài khoản/password mới | Không lưu plaintext; verifier Argon2id có salt/cost phù hợp |
| DB-02 | Hai tài khoản dùng cùng password | Hash thường khác nhau do salt độc lập |
| DB-03 | Verify mật khẩu đúng | Sử dụng salt/cost lịch sử, không sinh salt mới ở verify |
| DB-04 | Verify mật khẩu sai | Không cấp session/không rehash |
| DB-05 | Hash dài hơn 60 ký tự | Schema chứa trọn, không cắt |
| DB-06 | PHC/bcrypt format legacy | Đọc đúng format và profile được duyệt |
| DB-07 | PBKDF2 iterations hoặc scrypt `N/r/p` cũ | Adapter verify theo metadata lịch sử |
| DB-08 | Metadata algorithm mâu thuẫn payload | Từ chối an toàn, không fallback yếu |
| DB-09 | Hash malformed hoặc quá dài | Validation thất bại, không gây DoS KDF |
| DB-10 | Argon2id cost bất thường cực lớn | Không gọi KDF trước khi kiểm tra profile/trần |
| DB-11 | Bcrypt password Unicode vượt 72 byte | Theo chính sách/phiên bản legacy, không cắt ngầm cho hash mới |
| DB-12 | Password với NFC/decomposed/dấu cách | Theo `input_policy_version` đúng |
| DB-13 | Pepper version có KMS hoạt động | Chọn key đúng từ metadata, không lưu secret trong DB |
| DB-14 | KMS không khả dụng | Không bypass pepper hoặc cấp login |
| DB-15 | Rehash thành công | `hash_revision` tăng, `password_changed_at` giữ nguyên |
| DB-16 | Rehash chạy đồng thời password reset | CAS không ghi đè hash mới |
| DB-17 | Password reset hoàn tất trước khi session được cấp | Session không dựa trên secret version đã cũ |
| DB-18 | Password change hợp lệ | Tăng secret version và hash revision; thu hồi session phù hợp |
| DB-19 | Token reset được dùng hai lần đồng thời | Tối đa một lần được chấp nhận |
| DB-20 | Reset token hết hạn/khác purpose | Không đổi password |
| DB-21 | Tài khoản SSO/passkey-only | Không cần hàng password credential giả |
| DB-22 | Mất MFA và reset password | Không tự gỡ MFA, recovery riêng |
| DB-23 | API hồ sơ người dùng | Không trả password hash/pepper metadata không cần |
| DB-24 | Support/analytics role | Không đọc hàng loạt verifier khi không có quyền |
| DB-25 | Query log và exception | Không ghi password, OTP, verifier, pepper, token |
| DB-26 | Backup/restore | Mã hóa/kiểm soát quyền và vẫn verify được legacy hash theo policy |
| DB-27 | Migration dual-read | Không chấp nhận đồng thời password cũ đã thu hồi |
| DB-28 | Reader cũ nhận hash mới trong rolling deploy | Reader đã tương thích hoặc writer mới còn tắt |
| DB-29 | Rollback sau rehash | Bản rollback vẫn đọc được format đã ghi |
| DB-30 | Truy vấn inventory | Chỉ trả thống kê, không xuất verifier cá nhân |
| DB-31 | Bot gửi nhiều request login | Rate limit và giới hạn KDF concurrency có hiệu lực |
| DB-32 | Tài khoản không tồn tại | Phản hồi không tiết lộ trạng thái qua body/status/timing rõ rệt |
| DB-33 | Hai lệnh tạo/đổi mật khẩu đồng thời | Version/transaction giữ một secret hợp lệ duy nhất |
| DB-34 | Schema CHECK không phù hợp dữ liệu import cũ | Migration phát hiện, không bỏ dữ liệu hoặc cắt hash âm thầm |
| DB-35 | Password weak đã bị lộ nhưng được rehash | Không coi rehash là xử lý compromise; forced change/recovery theo policy |

### 17.1. Test round-trip Argon2id và salt

```python
def test_schema_verifier_roundtrip():
    password = "Synthetic-passphrase-not-used-anywhere!🔒"
    first = make_password_verifier(password)
    second = make_password_verifier(password)

    assert first["scheme_id"] == "argon2id_phc_v19"
    assert first["verifier"] != second["verifier"]

    prepared = prepare_new_password(password)
    assert PASSWORD_HASHER.verify(first["verifier"], prepared)
    assert PASSWORD_HASHER.verify(second["verifier"], prepared)
```

Test trên kiểm tra **đúng hàm KDF minh họa**, chưa chứng minh DDL, transaction và phân quyền hoạt động. Bộ tích hợp cần chạy với DB giả lập/staging, user role hạn chế, các phiên bản ứng dụng khác nhau và fixtures **mật khẩu tổng hợp** được tạo từ những thư viện lịch sử.

### 17.2. Test CAS và stale authentication

```text
Given:
  account_id = A
  password_secret_version = 7
  hash_revision = 20

Request X đọc record revision 20, verify password CŨ.
Request Y reset password, tăng secret_version = 8,
  revision = 21, lưu verifier MỚI.
Request X gửi CAS với version 7, revision 20.

Expected:
  CAS của X cập nhật 0 hàng.
  Password mới vẫn hợp lệ, password cũ không được khôi phục.
  Request X không được cấp session từ bằng chứng version 7.
```

### 17.3. Kiểm tra nguyên tắc phân quyền

Thực hiện thử nghiệm bằng **role riêng trên dữ liệu synthetic**, xác nhận role hỗ trợ/analytics không thể `SELECT verifier`, trong khi auth service chỉ được quyền cần thiết; thử tình huống sao lưu/khôi phục và kiểm tra log không chứa giá trị nhạy cảm. Không dùng password/hash người dùng thật trong file fixture hoặc CI log.

## 18. Case study: cột VARCHAR(60) và rehash làm hỏng tài khoản

Một dịch vụ cũ có schema:

```sql
-- PHẢN VÍ DỤ:
CREATE TABLE users (
    id UUID PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash VARCHAR(60) NOT NULL,
    password_changed_at TIMESTAMPTZ
);
```

Đội phát triển muốn nâng từ bcrypt sang Argon2id bằng đoạn mã:

```python
# PHẢN VÍ DỤ — không dùng trong sản phẩm.
if bcrypt_verify(account.password_hash, candidate_password):
    new_hash = argon2_hasher.hash(candidate_password)
    save_user_password_hash(account.id, new_hash)
    account.password_changed_at = now
    return create_full_session(account)
```

Hệ thống gặp bốn vấn đề:

1. **Schema chỉ chứa tối đa 60 ký tự**, không đủ lưu đầy đủ nhiều chuỗi Argon2id; DB có thể từ chối ghi hoặc một lớp phía ứng dụng gây cắt/hỏng dữ liệu.
2. **Không có thuật toán/input policy/version**, vì vậy không thể phân biệt verifier mới và cũ đáng tin nếu chỉ đoán bằng độ dài.
3. **Không CAS:** request rehash có thể ghi đè mật khẩu mới do reset đồng thời.
4. **Ghi `password_changed_at` khi rehash** làm sai lịch sử người dùng chọn mật khẩu; còn `create_full_session` có thể bỏ qua MFA và trạng thái tài khoản.

### 18.1. Phương án sửa có thứ tự

**Bước A — Expand schema:** thêm bảng `password_credentials` với `verifier TEXT`, profile/input policy, secret version và hash revision; kiểm thử migration và đọc tương thích từ cột bcrypt cũ.

**Bước B — Reader trước writer:** triển khai code xác minh bcrypt legacy và Argon2id profile mới bằng registry đã kiểm soát; chưa bật ghi Argon2id nếu node cũ vẫn không đọc được.

**Bước C — Rehash an toàn:** sau bcrypt verify đúng và account policy phù hợp, dùng Argon2id hash với salt mới, CAS theo version và giữ nguyên `password_changed_at`.

**Bước D — Chặn stale session:** nếu password secret version thay trong lúc verify, kết quả đăng nhập cũ không được dùng để tạo phiên. MFA/step-up vẫn bắt buộc.

**Bước E — Vận hành:** đo lỗi login, cost, CPU/RAM, rehash conflicts và số account legacy; đảm bảo backup/rollback có thể đọc format đã ghi; sau cùng mới loại cột cũ.

### Câu hỏi phân tích

1. Vì sao một verifier bcrypt dài 60 ký tự không cho phép dùng `VARCHAR(60)` cho tất cả thuật toán?
2. Tại sao `scheme_id` phải nhất quán với prefix của hash và không được client tự chọn?
3. Vì sao salt không cần lưu bí mật, còn pepper không nên nằm trong database?
4. Khác biệt giữa `password_secret_version` và `hash_revision` là gì?
5. CAS ngăn việc rehash ghi đè password reset nhưng vì sao vẫn cần kiểm tra lại version trước khi cấp session?
6. Rehash cùng mật khẩu có nên cập nhật `password_changed_at` không?
7. Nếu hệ thống có PBKDF2/scrypt legacy, dữ liệu nào cần giữ để verify đúng?
8. Vì sao không lưu reset token rõ và không dùng SHA-256 nhanh trực tiếp để lưu password?
9. Một bản backup cũ có thể tiếp tục gây rủi ro nào dù production đã nâng Argon2id?
10. Khi rolling deployment, tại sao cần “reader trước, writer sau”?

## 19. Checklist triển khai và tổng kết

- [ ] Database **không lưu password rõ hoặc mã hóa có thể giải mã** để phục vụ đăng nhập thông thường.
- [ ] Password verifier sử dụng Argon2id/scrypt/bcrypt/PBKDF2 theo profile được duyệt, với salt CSPRNG riêng và work factor được benchmark.
- [ ] Schema lưu đủ format/algorithm, salt, cost, output hoặc chuỗi tự mô tả; không gán cost mới vào verifier cũ.
- [ ] Cột hash không bị giới hạn tùy tiện ở 60 ký tự, không dùng collation làm thay đổi chuỗi.
- [ ] Có `input_policy_version` để xử lý Unicode/UTF-8 và legacy một cách nhất quán.
- [ ] Pepper secret nằm ngoài DB; DB chỉ giữ key ID/version khi cần.
- [ ] Phân biệt `password_changed_at` và `hash_updated_at`.
- [ ] Phân biệt secret version (đổi/reset) và record revision (rehash/CAS).
- [ ] Không để client chọn verifier, cost, normalization hoặc thay cờ forced reset.
- [ ] Rehash chỉ từ password **đã verify**, salt mới, target profile được duyệt và cập nhật CAS.
- [ ] Đổi/reset password xử lý transaction, token một lần, credential version và session theo policy.
- [ ] MFA, WebAuthn, recovery token và session có schema/vòng đời riêng, không gộp thành cờ chung thiếu thời hạn.
- [ ] Query login bằng account ID, thực hiện KDF verify trong auth service, không so plaintext hay MD5 trong SQL.
- [ ] Có rate limiting, kiểm soát chi phí KDF và thông báo lỗi tránh account enumeration.
- [ ] Phân quyền auth service/analytics/support theo nguyên tắc tối thiểu; không log verifier hoặc secret.
- [ ] Backup/replica/snapshot được mã hóa, hạn chế truy cập và có retention.
- [ ] Migration theo expand–migrate–contract; reader trước writer; có rollback đọc được format đã ghi.
- [ ] Có fixture tổng hợp, test PBKDF2/scrypt/bcrypt/Argon2id legacy, Unicode, CAS và lỗi hệ thống.
- [ ] Thống kê migration từ metadata tổng hợp, không xuất hash/mật khẩu cá nhân.
- [ ] Khi có bằng chứng mật khẩu đã lộ, thực hiện đổi/reset và xử lý phiên; **rehash cùng secret không đủ**.

**Điểm cần nhớ:** một **schema lưu password hash tốt** lưu verifier một chiều và đủ metadata để xác minh hash lịch sử mà không cần biết mật khẩu gốc; tách secret/version/revision để hỗ trợ **rehash và password reset không tranh chấp**; giữ MFA, session và token khôi phục ở những bảng có đúng vòng đời; bảo vệ dữ liệu bằng quyền tối thiểu, backup/log an toàn và migration có kiểm thử. Schema chỉ là nền tảng: hiệu quả chống dò đoán ngoại tuyến vẫn phụ thuộc **password policy, Argon2id/scrypt/bcrypt/PBKDF2, salt độc lập và work factor**, trong khi chống tấn công trực tuyến cần rate limiting, MFA và quản lý phiên.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — thuật toán, salt, work factor, pepper và nâng cấp hash.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — verify mật khẩu, error messages, MFA và rate limiting.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token reset, one-time semantics và quy trình recovery.
- OWASP, [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) — phân quyền, bảo vệ truy cập dữ liệu và quản lý thông tin nhạy cảm.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý pepper/KMS/HSM và secret lifecycle.
- PostgreSQL, [Data Types](https://www.postgresql.org/docs/current/datatype.html), [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) và [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — kiểu cột, ràng buộc và cập nhật đồng thời.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify, salt/cost và rehash.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id, tham số và mô hình chi phí.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và metadata `N,r,p`.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu memorized secrets và xác thực theo phiên bản áp dụng.
