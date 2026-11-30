# API kiểm tra version: xác định khi nào password hash cần nâng cấp

**Chương:** Thư viện và API  
**Chủ đề:** API kiểm tra version  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phiên bản thư viện**, **phiên bản thuật toán**, **phiên bản format**, **tham số chi phí**, **phiên bản input profile** và **phiên bản credential**.
2. Giải thích nhiệm vụ của API **check_needs_rehash / password_needs_rehash / upgradeEncoding** và vì sao nó không giống hàm **verify password**.
3. Đọc metadata đáng tin từ password verifier để nhận diện Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC, đồng thời **giới hạn chi phí trước khi KDF chạy**.
4. Sử dụng API của thư viện thay vì tự viết lại crypto; đánh giá những gì API hỗ trợ và những gì chính sách ứng dụng vẫn phải quyết định.
5. Thực hiện nâng cấp password verifier **sau khi xác minh thành công**, với salt mới, KDF policy hiện hành và **compare-and-swap (CAS)** chống ghi đè concurrent password change.
6. Thiết kế triển khai nhiều phiên bản ứng dụng, migration từ legacy hash, chính sách pepper và Unicode, monitoring, rollback và kiểm thử.
7. Nhận diện các lỗi **downgrade, algorithm confusion, rehash loop, enumeration, timing difference và resource exhaustion**.

## 1. Vì sao ứng dụng cần một API kiểm tra version?

Một dịch vụ có thể vận hành nhiều năm. Tham số KDF được coi là phù hợp ở giai đoạn đầu có thể trở nên không đủ mạnh theo thời gian, hoặc hệ thống đã chuyển từ một scheme cũ sang lựa chọn hiện hành.

Ví dụ:

~~~text
Năm trước:
  bcrypt cost=10 cho người dùng cũ

Hiện nay:
  Argon2id được chọn để tạo hash mới
  với m/t/p đã benchmark theo năng lực máy chủ

Tài khoản A: hash bcrypt cũ
Tài khoản B: hash Argon2id cấu hình cũ
Tài khoản C: hash Argon2id cấu hình hiện hành
~~~

Một hệ thống muốn **xác minh được dữ liệu cũ** mà **chỉ tạo dữ liệu mới theo chính sách hiện hành**. Từ đó phát sinh câu hỏi:

> Sau khi xác minh mật khẩu hiện có, làm sao biết verifier này có cần tạo lại theo cấu hình mới?

Nhiều thư viện cung cấp API có tên gần nghĩa như:

- **check_needs_rehash(encoded_hash)**.
- **password_needs_rehash(encoded_hash, algorithm, options)**.
- **upgradeEncoding(encodedPassword)**.
- Các chức năng kiểm tra policy version / target scheme của authentication framework.

Các API này **kiểm tra cấu hình verifier so với chính sách mục tiêu**, chứ không tự biết password người dùng có đúng hay không.

### Ba việc cần tách

| Thao tác | Đầu vào | Kết quả | Có cần plaintext password? |
| --- | --- | --- | --- |
| **Identify/parse** | Stored record | Scheme, format, cost metadata hoặc lỗi | Không |
| **Verify** | Stored verifier + password ứng viên | Khớp/không khớp hoặc lỗi | **Có** |
| **Needs upgrade** | Stored verifier + policy mới | Có cần tạo verifier mới? | Thường **không** |
| **Rehash** | Password đã được xác minh + policy mới | Verifier mới với salt/cost mới | **Có** |

API kiểm tra version thường thực hiện bước **needs upgrade**, không thay thế bước **verify** và cũng không tự thực hiện thao tác **rehash**.

## 2. “Version” có nhiều nghĩa: đừng nhầm lẫn

Một lỗi cơ bản là thấy số phiên bản nào đó trong hash rồi coi đó là version của thư viện hoặc version của chính sách bảo mật.

| Loại version | Ví dụ | Nó biểu thị gì? | Có dùng trực tiếp để quyết định rehash không? |
| --- | --- | --- | --- |
| **Library/package version** | argon2-cffi phiên bản X, runtime PHP phiên bản Y | Bản phát hành phần mềm | Không trực tiếp |
| **Algorithm version** | Argon2 PHC v=19 | Phiên bản nội bộ của thuật toán/format | Có thể là một điều kiện |
| **Algorithm variant** | argon2id, argon2i, bcrypt | Biến thể thuật toán được dùng | Có, theo allowlist |
| **Hash parameters** | Argon2id m/t/p; bcrypt cost | Chi phí của verifier cụ thể | Có, so với policy |
| **Record/schema version** | password-record-v2 | Cách ứng dụng lưu metadata | Có thể, khi migration định dạng |
| **Unicode input profile** | utf8-nfc-v1 | Quy tắc từ text thành bytes trước KDF | Có thể, không nằm mặc định trong PHC |
| **Pepper key version** | pepper-key-2026-q4 | Khóa bí mật phụ trợ cần dùng | Có thể, với quy trình rotation riêng |
| **Credential version** | account credential_version=17 | Thứ tự thay đổi credential trong DB | Dùng chống race, **không** phải cost KDF |
| **Authentication policy version** | password-policy-v5 | Tập điều kiện cho hash mới và verify legacy | Là mốc so sánh có thẩm quyền |

### Ví dụ Argon2id

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
          └──┘ └──────────────┘
         version  parameters
~~~

Trong ví dụ:

- **argon2id** là variant.
- **v=19** (số thập phân, tương ứng 0x13) là phiên bản Argon2 ghi trong PHC string.
- **m=65536** thông thường biểu diễn số KiB bộ nhớ trong format Argon2; khoảng 64 MiB.
- **t=3** là time cost; **p=1** là parallelism.
- Salt và digest được encode trong các trường tiếp theo.

Không thể nhìn v=19 và kết luận tham số đang đủ mạnh. Hai hash cùng v=19 có thể có **m/t/p khác nhau đáng kể**. Tương tự, không thể suy rằng password đã được NFC-normalize từ v=19.

### Ví dụ bcrypt

~~~text
$2b$12$<encoded-salt-and-hash>
│   │
│   └── cost
└────── variant/prefix
~~~

Bcrypt có các prefix lịch sử như 2a, 2b và 2y tùy provider/hệ sinh thái. Việc một prefix được thư viện hỗ trợ không tự động có nghĩa nó được **chính sách ứng dụng cho phép**. Chi phí **cost=12** cũng không phải phiên bản package.

### Ví dụ PBKDF2 và scrypt

Không có một PHC representation được mọi framework PBKDF2 hoặc scrypt sử dụng giống nhau. Record có thể gồm:

~~~text
PBKDF2-HMAC:
  scheme = pbkdf2-hmac-sha256
  iterations = [số vòng theo record]
  salt = [random bytes]
  dk_length = [derived-key length]

scrypt:
  scheme = scrypt
  N = [CPU/memory cost]
  r = [block-size parameter]
  p = [parallelization parameter]
  salt = [random bytes]
  dk_length = [derived-key length]
~~~

Lúc kiểm tra version, ứng dụng cần hiểu **định dạng thực sự của chính framework**. Không nên giả định tất cả hash đều có prefix bắt đầu bằng ký hiệu dollar, hoặc tự đoán từ độ dài digest.

## 3. API kiểm tra version không có khả năng “xem tuổi mật khẩu”

Có những nhầm lẫn cần loại bỏ:

**Nhầm lẫn A:** hash tạo năm 2020 thì nhất định yếu; hash tạo năm 2026 thì nhất định mạnh.

Thời gian tạo chỉ là thông tin quản trị. Mức bảo vệ phụ thuộc vào scheme/cost, chất lượng mật khẩu, salt, dữ liệu bị lộ và khả năng tấn công. Một hash cũ **có thể** vẫn đáp ứng policy, một hash mới tạo sai cách **có thể** rất yếu.

**Nhầm lẫn B:** nếu check_needs_rehash trả false thì tài khoản chắc chắn an toàn.

Hàm này thường chỉ so khớp **một số cấu hình**. Nó không biết mật khẩu có bị lộ, database có bị lấy cắp, MFA có bị bỏ qua, salt có bị sinh sai ở một thư viện lỗi hay pepper có bị lộ hay không.

**Nhầm lẫn C:** nếu hash thiếu v=19 thì hệ thống có thể tự chỉnh text trong DB thành v=19.

Không. Version có thể làm thay đổi cách thuật toán tính toán; **sửa text metadata không tạo lại digest hợp lệ**. Để rehash cần password ứng viên đã được xác minh hoặc một quy trình đặt mật khẩu mới.

**Nhầm lẫn D:** chỉ cần nâng package dependency là password hash của mọi tài khoản tự mạnh lên.

Không. Existing verifiers vẫn mang scheme/salt/cost cũ. Thư viện mới có thể **verify** chúng, nhưng sẽ không tự thay chúng thành hash mới nếu ứng dụng không có luồng rehash phù hợp.

## 4. Các trạng thái khi so verifier với chính sách

Một API bool **needs_rehash** rất hữu ích, nhưng ở tầng hệ thống có thể cần mô hình giàu hơn:

| Trạng thái | Ý nghĩa | Hành vi |
| --- | --- | --- |
| **CURRENT** | Record đáp ứng chính sách tạo verifier hiện hành | Verify bình thường; không cần rehash |
| **LEGACY_ALLOWED** | Scheme/cost cũ được cho verify có kiểm soát | Verify đúng rồi xét nâng cấp |
| **UPGRADE_REQUIRED** | Có thể xác minh nhưng cấu hình dưới target | Rehash sau khi password được xác minh |
| **FORMAT_INVALID** | Record sai cú pháp/metadata bất nhất | Fail closed, alert; không thử mù |
| **SCHEME_FORBIDDEN** | Scheme không nằm trong allowlist | Không verify; quy trình recovery/migration riêng |
| **COST_TOO_EXPENSIVE** | Metadata đòi RAM/CPU vượt mức an toàn | Từ chối trước KDF và xử lý record |
| **NEWER_OR_STRONGER** | Record có chính sách khác/newer hoặc chi phí cao hơn | Không tự hạ cấp xuống cấu hình cũ |
| **INPUT_PROFILE_UNSUPPORTED** | Version Unicode hoặc tiền xử lý không xác định | Fail closed; không thử mọi cách nhập |
| **PEPPER_VERSION_UNAVAILABLE** | Cần khóa cũ nhưng không có | Không bỏ pepper hoặc tự đổi sang scheme yếu |
| **REHASH_DEFERRED** | Password đúng, nhưng chưa thể ghi hoặc chưa đủ điều kiện | Giữ trạng thái, retry có kiểm soát trong một lần thích hợp |

Khi API chỉ trả true/false, ứng dụng cần thêm **policy engine** hoặc adapter bao quanh để phân biệt **cần nâng cấp**, **không được phép verify** và **không được downgrade**.

### Chính sách nhận hash cũ và chính sách tạo hash mới là hai tập khác nhau

~~~text
Allowed for VERIFY:
  argon2id v=19 trong ngưỡng tài nguyên được phê duyệt
  bcrypt legacy thuộc prefix/cost được thẩm định
  PBKDF2-HMAC legacy có metadata hợp lệ

Allowed for CREATE:
  argon2id v=19 với m/t/p hiện hành, salt mới
~~~

Điều này cho phép migration từng bước. Không tạo bcrypt hash mới chỉ vì hệ thống vẫn phải verify bcrypt hash cũ; và cũng không xóa hỗ trợ verify legacy trước khi có kế hoạch account recovery.

## 5. Một luồng login có API kiểm tra version

~~~mermaid
flowchart TD
    A["POST login: identifier + password"] --> B["Validate size, source/global budget"]
    B --> C["Lookup account / resolve aliases"]
    C --> D["Account rate limit trước KDF"]
    D --> E["Identify scheme và validate format/cost/input profile"]
    E --> F{"Record được phép verify?"}
    F -->|Không| X["Fail closed và telemetry nội bộ"]
    F -->|Có| G["Library verify bằng stored verifier"]
    G --> H{"Password khớp?"}
    H -->|Không| Y["Generic auth failure"]
    H -->|Có| I["MFA, account status, risk policy"]
    I --> J{"Đủ điều kiện xác thực?"}
    J -->|Không| Z["Pre-auth hoặc từ chối theo policy"]
    J -->|Có| K["Kiểm tra needs-upgrade theo target policy"]
    K --> L{"Nên nâng cấp?"}
    L -->|Không| M["Giữ verifier hiện tại"]
    L -->|Có| N["Hash lại password đã verify, salt mới"]
    N --> O["CAS update theo credential version"]
    O --> P{"CAS thành công?"}
    P -->|Không| Q["Không ghi đè thay đổi concurrent"]
    P -->|Có| R["Ghi audit event rehash (khác password change)"]
    M --> S["Cấp phiên nếu trạng thái còn hợp lệ"]
    Q --> S
    R --> S
~~~

Sơ đồ nêu logic tổng thể; thứ tự chính xác giữa việc phát hành phiên, ghi event và rehash phải phù hợp **transaction và session policy** của hệ thống. Quan trọng nhất: **không rehash khi chưa verify thành công**; không ghi đè credential mới từ request khác.

### Vì sao nên kiểm tra version sau khi verify?

Bản thân kiểm tra needs-upgrade có thể **không cần password** và có thể chạy trước trong một bước đọc metadata. Nhưng **hành động tạo và ghi hash mới chỉ an toàn sau khi đã xác minh mật khẩu**.

Nếu app rehash trước verify, đối phương có thể gửi password sai rồi khiến hệ thống cập nhật credential thành mật khẩu do họ chọn. Đây là **account takeover** nghiêm trọng.

Ở môi trường có MFA, có thể chỉ cho phép ghi rehash sau khi toàn bộ điều kiện xác thực được đáp ứng, hoặc sau bước password verification với transaction/session semantics phù hợp. Phải tránh để rehash trở thành một cách thay password khi tài khoản đang bị khóa.

## 6. Argon2id: check_needs_rehash() của argon2-cffi

Thư viện **argon2-cffi** cho Python cung cấp lớp **PasswordHasher** cùng các API:

- **hash(password)**: tạo encoded verifier mới, gồm salt ngẫu nhiên.
- **verify(encoded_hash, candidate)**: kiểm tra password theo verifier được lưu.
- **check_needs_rehash(encoded_hash)**: so encoded hash với tham số của PasswordHasher hiện tại.

Một ví dụ đơn giản:

~~~python
# Ví dụ: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Các giá trị m/t/p minh họa, không phải config bắt buộc.
target = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,    # KiB (khoảng 64 MiB)
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_hash(password: str) -> str:
    # Sử dụng chính sách Unicode/password input riêng.
    # PasswordHasher tự tạo salt.
    return target.hash(password)

def verify_and_check(stored_hash: str, candidate: str) -> tuple[bool, bool]:
    # Production: scheme allowlist và cost bounds phải được kiểm tra
    # trước bước verify có thể tiêu thụ nhiều RAM/CPU.
    try:
        matched = target.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, False
    except (InvalidHashError, VerificationError) as exc:
        # Record sai format hoặc backend lỗi phải xử lý nội bộ.
        raise RuntimeError("Stored verifier invalid/unavailable") from exc

    if not matched:
        return False, False

    # Hàm này so các tham số đã lưu với cấu hình target.
    # Nó KHÔNG cập nhật DB hoặc chứng minh có thể downgrade an toàn.
    should_review_upgrade = target.check_needs_rehash(stored_hash)
    return True, should_review_upgrade


fixture_password = "test-only-unicode-café"
stored = create_hash(fixture_password)

ok, check = verify_and_check(stored, fixture_password)
assert ok
assert not check

bad, check_bad = verify_and_check(stored, "wrong-value")
assert not bad
assert not check_bad
~~~

### API kiểm tra điều gì?

check_needs_rehash() của PasswordHasher được thiết kế để phát hiện khi **tham số của encoded Argon2 hash khác cấu hình của PasswordHasher mục tiêu**. Ví dụ hash được tạo với memory/time thấp hơn sẽ cần rehash theo cấu hình mới.

Tuy nhiên, chính sách ứng dụng vẫn cần xét:

- Record có đúng **variant Argon2id** được cho phép không?
- Có **metadata bất thường hoặc cost vượt ngưỡng tài nguyên** trước verify không?
- Nếu record đã có cost cao hơn target, có nên **giữ nguyên** thay vì hạ xuống?
- Có thay đổi **Unicode input profile** hay pepper scheme mà API này không biết không?
- Khi nhiều máy đang dùng policy khác nhau, API nào được phép **ghi** hash mới?

**Quan trọng:** check_needs_rehash trả true có thể có nghĩa “các tham số không giống target”, không đồng nghĩa “hash cũ yếu hơn target ở mọi khía cạnh”. Đừng dùng kết quả bool như mệnh lệnh tự động hạ cấp.

### Tại sao không tự parse m/t/p trong mỗi controller?

Một PHC string có cú pháp cụ thể và giới hạn tài nguyên phức tạp. Ứng dụng nên tập trung logic ở **password verifier adapter**, dựa trên thư viện/format parser được review, thay vì mỗi controller có một regex riêng.

Nếu phải đọc m/t/p trước KDF để chặn DoS, xây một lớp validation tối thiểu, kiểm thử/fuzz đầy đủ và dùng allowlist version/variant. **API verify của thư viện không có nghĩa luôn tự chặn mọi metadata cost do DB bị sửa.**

## 7. PHP: password_needs_rehash() và password_verify()

PHP cung cấp các API password hashing cấp cao:

- **password_hash()** để tạo verifier.
- **password_verify()** để verify password candidate.
- **password_needs_rehash()** để hỏi encoded verifier có khớp algorithm/options mục tiêu không.
- **password_get_info()** để đọc thông tin thuật toán/options do PHP nhận diện.

Ví dụ sử dụng **Argon2id nếu môi trường PHP hỗ trợ**:

~~~php
<?php
// Production cần kiểm tra provider/extension, version, options,
// và benchmark; các giá trị sau chỉ minh họa.
$options = [
    'memory_cost' => 65536, // KiB theo PHP Argon2 options
    'time_cost' => 3,
    'threads' => 1,
];

$targetAlgo = PASSWORD_ARGON2ID;
$plainCandidate = 'test-only-password';

// Tạo verifier với salt do password_hash tự sinh.
$storedHash = password_hash($plainCandidate, $targetAlgo, $options);

// Luôn xác minh trước khi có quyền rehash.
if (!password_verify($plainCandidate, $storedHash)) {
    throw new RuntimeException('Authentication rejected');
}

$needsRehash = password_needs_rehash(
    $storedHash,
    $targetAlgo,
    $options
);

if ($needsRehash) {
    $replacement = password_hash($plainCandidate, $targetAlgo, $options);
    // Ghi $replacement bằng CAS theo credential version.
    // Không UPDATE mù và không log password/hash.
}
~~~

**PHP đã cung cấp phần việc rất quan trọng**: password_verify biết cách đọc encoded hash được PHP hỗ trợ, không cần tự hash candidate bằng salt mới để so chuỗi.

Nhưng **password_needs_rehash() không biết policy cấp tài khoản** như trạng thái MFA, phiên bị thu hồi, mục đích reset hoặc dữ liệu input profile ngoài format PHP. Nó cũng không thay thế việc kiểm tra xem một stored record có bất thường về chi phí hay đến từ scheme bị cấm hay không.

### Về PASSWORD_DEFAULT

PASSWORD_DEFAULT là một lựa chọn có thể thay đổi trong tương lai theo PHP. Điều này hữu ích cho một số ứng dụng nhưng cũng có nghĩa:

- Cấu hình tạo hash mới có thể thay đổi khi nâng runtime.
- Một bản PHP cũ trong hệ thống nhiều instance có thể không verify được format mới được tạo bởi bản runtime khác.
- Cost defaults cũng có thể thay đổi theo phiên bản.

Nếu dùng PASSWORD_DEFAULT, cần **kế hoạch triển khai tương thích và capacity**, thay vì coi version package là vô hại. Nếu dùng algorithm/options tường minh, vẫn phải cập nhật theo chính sách an ninh và benchmark.

### Nếu dùng bcrypt trong PHP

Có thể chọn PASSWORD_BCRYPT với cost tường minh, nhưng cần xét **72 byte** ở legacy bcrypt và hành vi thư viện theo version. Không tự truncate password hoặc rehash suffix chưa được chứng minh là đã tham gia phép verify.

## 8. Java/Spring Security: upgradeEncoding()

Trong Spring Security, **PasswordEncoder** có các thao tác phổ biến:

- **encode(rawPassword)**: tạo encoded password mới.
- **matches(rawPassword, encodedPassword)**: verify.
- **upgradeEncoding(encodedPassword)**: cho biết encoded password có cần nâng cấp theo encoder hay không.

Ví dụ **minh họa kiến trúc**, không phải service Spring hoàn chỉnh:

~~~java
import org.springframework.security.crypto.password.PasswordEncoder;

public final class PasswordLoginService {
    private final PasswordEncoder encoder;
    private final CredentialRepository credentials;

    public PasswordLoginService(
            PasswordEncoder encoder,
            CredentialRepository credentials) {
        this.encoder = encoder;
        this.credentials = credentials;
    }

    public boolean verifyAndConsiderUpgrade(
            String accountId,
            CharSequence candidate) {

        CredentialSnapshot snapshot = credentials.read(accountId);

        // Production còn cần format/scheme/cost allowlist,
        // rate limit, MFA, session policy và input profile.
        if (!encoder.matches(candidate, snapshot.encodedPassword())) {
            return false;
        }

        if (encoder.upgradeEncoding(snapshot.encodedPassword())) {
            String updated = encoder.encode(candidate);
            credentials.compareAndSwap(
                accountId,
                snapshot.credentialVersion(),
                snapshot.encodedPassword(),
                updated
            );
        }
        return true;
    }
}
~~~

**Các loại CredentialRepository/CredentialSnapshot là pseudocode**, không phải Spring class có sẵn. Cần cài đặt DB transaction, kiểm tra trạng thái account, xác thực đa yếu tố, khóa đồng thời và chính sách session trước khi dùng thực tế.

### DelegatingPasswordEncoder

Một framework có thể hỗ trợ encoded format kèm ID, ví dụ:

~~~text
{bcrypt}$2a$...
{argon2}...
{pbkdf2}...
~~~

Những prefix dạng ngoặc nhọn là **cơ chế dispatch của framework**, không phải tiêu chuẩn chung của mọi provider. Chúng chỉ có ý nghĩa trong configuration encoder map cụ thể.

Một lựa chọn phổ biến là:

- **matches()** định tuyến sang encoder được phép theo ID trong record.
- **upgradeEncoding()** xác định mã đang không còn ở encoding target hoặc cost cần nâng.
- **encode()** tạo verifier mới bằng encoder hiện hành.

Không tự đặt một default fallback “no-op encoder” hoặc “plaintext encoder” cho record không rõ ID để tương thích. Điều đó tạo một đường **password authentication downgrade**.

### Chú ý về API mặc định

Các phương thức kiểm tra upgrade có thể có default implementation khác nhau giữa interface/provider/version. Vì vậy không được giả định **mọi PasswordEncoder đều thực sự kiểm tra cost**. Phải kiểm thử encoder cụ thể đang được cài trong dự án.

## 9. Các API framework khác: so semantics, không chỉ tên gọi

Ngoài Python/PHP/Java, framework có thể dùng tên như:

- **needsRehash** trong facade hash của một số framework.
- **must_update** hoặc cơ chế setter khi check_password trong một số hệ thống password hashers.
- **isOutdated**, **requiresUpgrade**, hoặc một chức năng tương đương do adapter cung cấp.

Tên hàm khác nhau không đảm bảo semantics giống nhau.

| Câu hỏi khi đọc API docs | Vì sao quan trọng? |
| --- | --- |
| Hàm có cần password ứng viên không? | Needs-upgrade thường chỉ dựa metadata; verify thì cần password |
| Nếu record hỏng, hàm trả true/false hay ném lỗi? | Tránh coi format lỗi là yêu cầu rehash có thể thực hiện |
| Có so **algorithm** hay chỉ **parameters**? | Có thể bỏ sót migration bcrypt → Argon2id |
| Có coi tham số **cao hơn target** là “outdated” không? | Tránh downgrade cost |
| Có parse hash cũ khi phiên bản library mới không? | Tương thích migration |
| Có bao gồm pepper, Unicode profile, record schema không? | Thường không |
| Có rehash tự động khi verify đúng không? | Cần biết side effect, transaction và race |
| Có thay đổi defaults giữa các release không? | Tránh rehash loop và triển khai không tương thích |

**Không đồng nhất “check version” với “kiểm tra CVE của package”.** Kiểm tra package version và security advisory thuộc quản trị supply chain; kiểm tra password verifier cần upgrade là một quyết định **per-record** theo policy.

## 10. Policy version: nên mô hình hóa ở tầng ứng dụng

Một hệ thống có nhiều loại verifier nên lưu **password policy hiện hành** một cách có cấu trúc.

~~~text
CURRENT_PASSWORD_POLICY:
  id: auth-password-policy-2026-v3
  create_scheme: argon2id
  argon2_variant: id
  argon2_version: 19
  memory_cost_kib: [giá trị đã benchmark]
  time_cost: [giá trị đã benchmark]
  parallelism: [giá trị đã benchmark]
  salt_length: [theo policy]
  hash_length: [theo policy]
  unicode_input_profile: utf8-nfc-v1
  pepper_scheme: [nếu sử dụng]
  pepper_key_version: [nếu sử dụng]

VERIFY_ALLOWLIST:
  argon2id legacy dưới tài nguyên tối đa
  bcrypt legacy được thẩm định
  scrypt/PBKDF2 legacy nếu hệ thống thực sự có
~~~

Mỗi trường là một quyết định khác nhau:

- **Policy ID** phục vụ audit/rollout và so sánh khi nhiều service phát hành hash.
- **Scheme/variant/version** quyết định verifier nào được phép.
- **Cost/salt/hash length** quyết định cấu hình mới cần tạo.
- **Input profile** định nghĩa cách chuyển Unicode text thành bytes.
- **Pepper scheme/key ID** định nghĩa bí mật hệ thống dùng trong xác minh.

Không cần bắt mọi thư viện lưu trọn policy ID vào encoded hash. Có thể lưu nó ở **cột metadata** bên ngoài; quan trọng là không để metadata và encoded verifier mâu thuẫn.

### Đừng chỉ so chuỗi policy ID

Một record ghi policy ID mới nhưng thực tế chứa bcrypt cost quá thấp **không được coi an toàn**. Phải kiểm tra **metadata cụ thể** và tính toàn vẹn record.

Ngược lại, một record không có policy ID do hệ thống cũ tạo có thể vẫn có scheme/cost hợp lệ. Cần kế hoạch xác định legacy dựa trên provenance/format đáng tin, không tự gắn policy mới cho mọi record.

## 11. Cẩn trọng với downgrade: cost thấp hơn và cost cao hơn

Giả sử target Argon2id của một deployment có memory cost 64 MiB; một record cũ có memory cost 128 MiB. Nếu hàm library chỉ so **khác cấu hình target**, nó có thể nói “needs rehash”.

Điều đó **không phải bằng chứng record cũ yếu hơn**. Một record sử dụng nhiều bộ nhớ hơn có thể tốn chi phí brute force cao hơn ở một chiều, dù còn phụ thuộc time cost, parallelism, phiên bản và môi trường.

~~~text
Hash record:
  Argon2id v19, m=131072 KiB, t=3, p=1

Target mới trên instance A:
  Argon2id v19, m=65536 KiB, t=3, p=1

Kết quả API "parameters differ" có thể là true.
Không tự suy ra phải thay hash sang m=65536.
~~~

### Chính sách nâng cấp cần có thứ tự rõ

- Nếu hash thuộc **scheme bị cấm**, không để nguyên chỉ vì cost cao.
- Nếu target được phê duyệt **mạnh hơn** legacy theo chính sách, nâng cấp sau khi verify.
- Nếu record có cấu hình **khác nhưng không xác định mạnh/yếu**, giữ hoặc chuyển vào policy review, tránh chuyển đổi mù.
- Nếu record cần quá nhiều RAM để verify an toàn, không chạy KDF chỉ vì cost cao; có thể yêu cầu reset/step-up được bảo vệ.
- Nếu application instances dùng policy mục tiêu khác nhau, **không để chúng rehash qua lại** mỗi lần đăng nhập.

**Argon2id m/t/p không có một thứ tự mạnh/yếu đơn giản dựa trên từng số riêng lẻ.** Tham số phải được đánh giá như một cấu hình đã benchmark và phê duyệt, không dùng phép so từng field tùy tiện để khẳng định an ninh.

## 12. Giới hạn chi phí trước khi gọi API verify

Một trong những rủi ro khi hỗ trợ nhiều version là **stored metadata điều khiển tài nguyên KDF**.

Ví dụ record bất thường:

~~~text
$argon2id$v=19$m=999999999,t=999,p=8$...
~~~

Nếu ứng dụng đưa ngay vào verify, thư viện có thể cố cấp phát lượng RAM/CPU vượt ngân sách.

Thiết kế cần:

1. Giới hạn **độ dài tổng record** trước khi parse.
2. Chỉ chấp nhận **algorithm/variant/version** đã được allowlist.
3. Kiểm tra cú pháp và encoding metadata bằng parser đã được review.
4. Kiểm tra **min/max cost hoặc set cấu hình legacy cho phép**; không nhận một tuple m/t/p bất kỳ.
5. Giới hạn **KDF concurrency** toàn dịch vụ.
6. Áp dụng account/source/global admission limits trước KDF.
7. Khi record vượt resource cap, **fail closed** và kích hoạt recovery/ops xử lý; không sửa text m/t/p rồi verify.
8. Phân biệt format error với password mismatch trong telemetry nội bộ, nhưng dùng phản hồi không tiết lộ account.

Không biến bài toán này thành việc tự viết lại parser và thuật toán. Nếu API thư viện không có chức năng đọc metadata an toàn **trước verify**, adapter có thể cần một parser tối thiểu, được test/fuzz và review theo format chính thức.

### Vì sao không chỉ tin database?

DB được bảo vệ bằng quyền truy cập nhưng vẫn có thể chứa dữ liệu lỗi sau migration, corruption hoặc một sự cố integrity. Password hash cũng là **dữ liệu có ảnh hưởng trực tiếp đến CPU/RAM khi verify**. Vì vậy input validation vẫn cần thiết ở trust boundary của verifier.

## 13. Rehash sau verify: salt mới, không mutate metadata

Một quy trình đúng:

~~~text
stored = bcrypt hash cũ
candidate = password người dùng vừa nhập

verify_bcrypt(stored, candidate) → true
policy_check(stored) → NEEDS_UPGRADE
argon2id_hash(candidate, fresh_random_salt, target_params) → new_hash
CAS update DB → success hoặc conflict
~~~

**Không tự chỉnh** encoded record theo cách:

~~~text
SAI:
  bcrypt cost "$2b$10$..." → sửa text thành "$2b$12$..."
  Argon2id m=32768 → sửa text thành m=65536
  PBKDF2 iterations=100000 → đổi metadata thành 600000
~~~

KDF output phụ thuộc parameters và salt. Thay metadata không tính lại digest sẽ làm hash không còn verify đúng.

**Mỗi lần rehash phải dùng salt mới** do CSPRNG/thư viện tạo. Không tái sử dụng salt cũ chỉ để có vẻ “cùng mật khẩu”; mục tiêu là tạo verifier mới theo scheme/cost hiện hành.

### Rehash không phải đổi mật khẩu

Nếu người dùng dùng **cùng password**, chỉ đổi thuật toán từ bcrypt sang Argon2id hoặc cost từ thấp lên cao, đó là **password verifier rehash**. Không mặc định gửi thông báo “mật khẩu đã được thay đổi” như khi họ chọn bí mật mới.

Có thể ghi **security audit event** cho rehash và metrics về migration. Nếu một chính sách riêng yêu cầu thông báo nâng cấp bảo mật, nội dung phải nói đúng bản chất hành động.

## 14. CAS và credential version: không ghi đè lần đổi mật khẩu mới

Hai yêu cầu có thể chạy song song:

~~~text
T0  Login A đọc bcrypt hash cũ, credential_version=10
T1  Password change B tạo Argon2id hash của password mới
T2  B commit credential_version=11
T3  A verify xong password cũ và muốn rehash
T4  Nếu A UPDATE mù → ghi đè password mới của B
~~~

Cách an toàn là **compare-and-swap**:

~~~sql
-- SQL minh họa.
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = :target_scheme,
    input_profile = :new_input_profile,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
~~~

Chỉ coi rehash đã ghi thành công nếu cập nhật **đúng một record**. Nếu cập nhật 0 record:

- Không retry UPDATE mù.
- Không dùng mật khẩu cũ để ghi đè record mới.
- Kiểm tra trạng thái credential/session mới nhất trước khi cấp session.
- Có thể hoãn rehash cho một lần login hợp lệ sau, hoặc theo quy trình khôi phục được phê duyệt.

**CAS dùng credential_version** là bảo vệ tính nhất quán khi ghi DB. Nó khác hoàn toàn với Argon2 PHC v=19 và khác với password-policy-v3.

### Rehash có làm tăng credential_version và vô hiệu hóa phiên không?

Đây là **quyết định riêng** của ứng dụng. Một số hệ thống muốn version mọi lần ghi verifier; hệ thống khác tách **verifier_revision** khỏi **password_secret_changed_version** để rehash không vô tình thu hồi toàn bộ session hoặc gửi thông báo thay mật khẩu.

Nếu một hệ thống dùng cùng một version cho revocation, rehash sẽ có side effect. Phải thiết kế rõ, tránh tăng số phiên bị thu hồi không có chủ đích. Dù thiết kế nào, cập nhật vẫn phải có **ràng buộc chống concurrent password reset/change**.

## 15. Unicode input profile là một version riêng

Password hashing library làm việc trên text hoặc bytes theo API. Với Unicode, **cùng ký tự hiển thị** có thể có nhiều biểu diễn code point.

Ví dụ:

~~~text
Composed:
  "é"         → U+00E9      → UTF-8 C3 A9

Decomposed:
  "e" + U+0301           → UTF-8 65 CC 81

Nếu dùng NFC nhất quán:
  hai biểu diễn thành cùng bytes trước KDF.
~~~

Một profile như **utf8-nfc-v1** có thể là chính sách hiện hành, trong khi các record cũ từng dùng **utf8-raw-v0**.

**check_needs_rehash() của Argon2id không tự biết Unicode profile** nếu nó được lưu ở cột metadata ngoài PHC. Muốn nâng profile:

1. Verify theo **profile đã lưu của hash cũ**.
2. Sau khi xác minh hợp lệ, chuẩn hóa candidate theo **profile mới**.
3. Tạo KDF verifier mới với salt mới.
4. Cập nhật **hash + profile ID** cùng transaction CAS.
5. Không thử đồng thời raw, NFC, NFKC, lowercase và bỏ dấu chỉ để tìm một nhánh khớp.

### Bcrypt legacy 72 byte

Nhiều triển khai bcrypt cũ chỉ sử dụng **72 byte đầu** của password. Một ứng viên dài hơn 72 byte có thể báo verify đúng dù suffix không tham gia tính hash.

Vì vậy, ngay cả khi **needs-upgrade = true**, không được tự động chuyển toàn bộ ứng viên dài thành Argon2id như thể đã chứng minh suffix. Hãy xác định chính xác hành vi legacy, yêu cầu step-up hoặc đặt lại mật khẩu có kiểm soát khi cần.

**Version check không sửa được lịch sử truncate.** Nó chỉ là tín hiệu về cấu hình; logic migration phải biết giới hạn của verifier cũ.

## 16. Pepper version và secret manager: không chỉ là hash cost

Một số hệ thống có **pepper**: bí mật bổ sung được quản lý ngoài password DB, ví dụ trong secret manager/KMS/HSM.

Record có thể lưu **pepper_key_id** nhưng không lưu secret. Khi tổ chức rotate pepper, password verifier có thể cần tạo lại theo scheme/key mới.

~~~text
Stored record:
  algorithm = argon2id
  KDF params = current
  input_profile = current
  pepper_key_id = pepper-v1

Current policy:
  pepper_key_id = pepper-v2

KDF parameters có thể không đổi,
nhưng policy rotation vẫn cần xử lý.
~~~

API check_needs_rehash mặc định của thư viện Argon2id **không tự biết** tất cả mô hình pepper ở tầng ứng dụng.

### Quy trình đúng

- Xác định **scheme dùng pepper** trước và sau KDF, có version rõ và được review.
- Verify record cũ bằng **đúng khóa cũ** từ secret manager khi còn được phép.
- Chỉ sau khi password được xác minh mới tạo verifier theo key/scheme mới.
- Có kế hoạch duy trì khóa cũ trong giai đoạn migration, cùng khả năng revoke khi có sự cố.
- Nếu KMS thiếu khóa, **fail closed**; không bỏ pepper rồi verify bằng hash yếu hơn.
- Khi dùng HSM có API thực hiện phép toán mà không lộ raw key, cân nhắc phạm vi phù hợp.

Không tự nối pepper + password bằng một công thức không có domain separation hoặc không có versioning; điều đó dễ tạo lỗi encoding và scheme confusion.

## 17. Tại sao không tự thử mọi thuật toán nếu check version lỗi?

Một anti-pattern thường gặp:

~~~python
# VÍ DỤ SAI: không dùng cho authentication.
def insecure_verify(candidate, stored):
    if try_argon2(candidate, stored):
        return True
    if try_bcrypt(candidate, stored):
        return True
    if try_pbkdf2(candidate, stored):
        return True
    if try_sha256(candidate, stored):
        return True
    return False
~~~

Vấn đề:

- Một record hỏng có thể vô tình được xử lý bằng verifier không được phép.
- Nhánh SHA-256 nhanh một vòng tạo **downgrade**.
- Mỗi request sai có thể chạy nhiều KDF đắt, tạo **CPU/RAM DoS**.
- Khác biệt timing làm lộ thông tin record/scheme.
- Hành vi verify trở nên không xác định, khó audit và migration.
- Client có thể cố ảnh hưởng thuật toán qua một trường do họ gửi.

Đúng hơn:

~~~text
stored metadata đã được server xác thực
    ↓
validate scheme/version/format/cost
    ↓
allowlist dispatch tới đúng một verifier
    ↓
verify candidate một lần theo profile đã lưu
    ↓
mismatch hoặc success hoặc lỗi dữ liệu cụ thể
~~~

Nếu record không thuộc một scheme hợp lệ, hệ thống **không được invent fallback để cứu login**. Cần quy trình khôi phục/điều tra dữ liệu.

## 18. Trạng thái thư viện thay đổi và rehash loop

Một nguy cơ vận hành tinh vi xuất hiện khi nhiều application instances có **target config khác nhau**:

~~~text
Instance A:
  argon2id m=65536, t=3, p=1

Instance B:
  argon2id m=32768, t=4, p=1

Account login qua A:
  A thấy hash từ B "khác target" → rehash A

Lần sau qua B:
  B thấy hash từ A "khác target" → rehash B

Lặp lại qua lại, tốn CPU/RAM và ghi DB vô ích.
~~~

Cách phòng:

1. Có **password policy duy nhất**, version rõ, được cấu hình tập trung và triển khai có kiểm soát.
2. Kiểm tra policy target ở mỗi instance; alert khi drift.
3. Không cho một instance cũ **ghi hash mới theo policy cũ** sau khi target đã được nâng chính thức.
4. Tách **allowed for verify** và **allowed for create**.
5. Nếu cần triển khai từng phần, dùng **write gate/feature flag do server kiểm soát** để chỉ bật tạo format mới sau khi mọi node cần thiết đã verify được.
6. Không tự hạ tham số chỉ vì check_needs_rehash trả true khi config khác.
7. Theo dõi rehash rate và số lần account bị rehash lặp trong khoảng ngắn.

### Library defaults cũng có thể tạo drift

Một thư viện có thể thay đổi **tham số mặc định** giữa các bản phát hành. Nếu application dùng default trong mọi instance nhưng nâng package không đồng thời, chính sách target thay đổi không kiểm soát.

Với password hashing, nên cấu hình explicit parameters phù hợp benchmark hoặc ràng buộc vào một policy profile được review, không dựa vào việc mặc định của runtime luôn cố định.

## 19. Rollout nhiều phiên bản: verify trước, create sau

Khi muốn chuyển hash format/scheme, có thể triển khai theo hai pha:

**Pha A — Khả năng đọc/verify:**

- Các phiên bản auth service cần thiết đều biết format mới.
- Thư viện/provider tương ứng đã được triển khai.
- Cost validation, rate limit và concurrency guard sẵn sàng.
- Test fixtures kiểm tra hash cũ và hash mới.
- Chưa bật tạo hash mới đại trà.

**Pha B — Tạo hash theo target mới:**

- Bật hash mới cho signup/password change/reset.
- Bật rehash after successful verification nếu an toàn.
- Monitoring tỉ lệ lỗi verify, cost, độ trễ, RAM và CAS conflicts.
- Kế hoạch rollback hiểu rằng một record **đã ghi format mới** có thể không được phiên bản app cũ hỗ trợ.

### Rollback không được làm dữ liệu mất tương thích

Giả sử chỉ 10% instance được nâng để hỗ trợ Argon2id; nếu chúng bắt đầu tạo Argon2id hash nhưng 90% instance chỉ biết bcrypt, người dùng có thể **login thất bại ngẫu nhiên** theo load balancer.

Vì vậy compatibility test phải bao gồm:

- Node cũ đọc hash mới?
- Có thể giữ node cũ chỉ ở chế độ verify hoặc không cho tạo hash?
- Có cần nâng toàn bộ provider trước khi migrate?
- Có cần chuyển traffic/sticky routing tạm thời không?
- Khi rollback, hash mới đã commit sẽ được xử lý thế nào?

Không sửa PHC string hoặc đổi prefix nhằm lừa provider cũ. Đó không phải giải pháp migration.

## 20. Kiểm tra version trong hệ thống nhiều dịch vụ

Một tổ chức có thể có:

- Auth API.
- Password service/identity provider.
- Mobile backend.
- Admin service.
- Background worker xử lý password reset.
- Service hỗ trợ customer support.

Nếu tất cả có khả năng **tạo password verifier**, chúng phải cùng tôn trọng chính sách target. Lý tưởng nhất, giảm số nơi được phép tạo verifier, đặt **central password service** hoặc adapter thống nhất, có hợp đồng API rõ.

Ví dụ contract:

~~~text
create_password_verifier(password, input_profile_context)
  → encoded_hash, scheme, policy_id, credential_metadata

verify_password(stored_record, candidate)
  → verified | mismatch | invalid_record | backend_failure

assess_password_verifier(stored_record, target_policy)
  → current | upgrade_required | forbidden | invalid | resource_blocked

rehash_after_verified_password(candidate, observed_record, policy)
  → new_record (chưa được ghi)

compare_and_swap_credential(observed_version, new_record)
  → updated | conflict
~~~

Các kết quả nên được thể hiện bằng **enum có ý nghĩa**, không phải một boolean duy nhất cho mọi tình huống.

### Ai được gọi API kiểm tra version?

Bất kỳ tiến trình đáng tin nào có quyền đọc metadata có thể **đánh giá cần nâng cấp** mà không cần password gốc. Nhưng việc **thực hiện rehash** cần password ứng viên đã được xác minh hoặc một luồng đặt mật khẩu mới có quyền hợp lệ.

Không đưa endpoint công khai dạng:

~~~text
POST /rehash-account
{"account_id":"victim","new_password":"attacker-value"}
~~~

mà bỏ xác thực lại. Đó là endpoint thay password trái phép, không phải “maintenance API”.

## 21. Observability: đo migration mà không lộ secrets

Một chiến dịch nâng cấp hash cần biết tiến độ mà **không lưu plaintext password hoặc hash đầy đủ** vào telemetry.

| Metric/event | Công dụng |
| --- | --- |
| **password_verifier_scheme_total** | Phân bố record theo scheme/variant |
| **password_verifier_policy_status_total** | Bao nhiêu record current, legacy, forbidden, invalid |
| **password_rehash_attempt_total** | Số lần định nâng cấp sau verify |
| **password_rehash_success_total** | Số CAS update thành công |
| **password_rehash_conflict_total** | Số lần bị concurrent credential change |
| **password_rehash_deferred_total** | Số lần phải hoãn theo policy hoặc outage |
| **password_kdf_verify_duration_seconds** | p50/p95/p99 thời gian verify theo nhóm scheme |
| **password_kdf_inflight** | Số KDF đang chạy, giám sát áp lực RAM |
| **password_kdf_resource_denied_total** | Record cost bất thường hoặc vượt ngân sách |
| **password_policy_drift_detected_total** | Node dùng target policy khác phiên bản |
| **password_verifier_invalid_total** | Record hỏng/không được phép |
| **password_legacy_remaining_estimate** | Ước lượng tiến độ migration ở mức tổng hợp |

Không gắn **password, hash, pepper, token, raw email hoặc account ID** làm metric label. Có thể dùng nhãn hữu hạn như scheme, outcome, policy version, region, nhóm tenant được phê duyệt.

Security audit nội bộ có thể cần account ID/correlation ID để điều tra, nhưng phải có quyền truy cập, retention và bảo vệ dữ liệu riêng.

### Khi nào nên cảnh báo?

- Tỉ lệ login thất bại tăng sau triển khai library mới.
- Rehash một account lặp lại bất thường.
- Chi phí Argon2id tăng làm KDF pool bị nghẽn.
- Record scheme bị cấm/invalid xuất hiện nhiều.
- CAS conflicts tăng đột biến do logic race.
- Một node có target policy cũ vẫn đang ghi verifier mới.
- KMS/pepper key version không khả dụng.
- Tỉ lệ bcrypt/PBKDF2 legacy không giảm dù có nhiều login hợp lệ.

Ngưỡng cảnh báo phải dựa trên quy mô và mục tiêu vận hành của tổ chức; không có một SLA rehash chung cho mọi ứng dụng.

## 22. Kiểm thử API kiểm tra version và migration

Bộ kiểm thử cần gồm **bốn lớp**: API library, policy adapter, ghi DB và end-to-end authentication.

### Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Hash Argon2id vừa tạo bằng target | check_needs_rehash trả false |
| Hash Argon2id có tham số cũ được phép | Nhận diện cần nâng cấp, sau verify thành công |
| Password sai với hash cần nâng cấp | Không rehash và không ghi DB |
| Hash tham số khác nhưng mạnh hơn/khó phân loại | Không tự hạ cấp chỉ vì bool true |
| Record Argon2id v=19 hợp lệ | Parse/verify theo policy |
| Record Argon2i hoặc Argon2d | Chỉ verify nếu legacy allowlist cho phép |
| PHC sai cú pháp/truncated | Fail closed, lỗi nội bộ riêng |
| PHC m/t/p cực lớn | Bị chặn trước KDF |
| Bcrypt prefix/cost hợp lệ legacy | Verify đúng provider rồi rehash khi policy cho phép |
| Bcrypt legacy password >72 byte | Không rehash suffix chưa được xác minh |
| scrypt N/r/p vượt resource cap | Từ chối theo policy |
| PBKDF2 PRF/iterations ngoài allowlist | Không thử mù scheme khác |
| Hash scheme cột DB khác encoded verifier | Phân loại conflict, không fallback |
| Cùng password hash mới hai lần | Salt mới tạo hai encoded verifiers khác nhau |
| Unicode composed/decomposed theo profile NFC | Dùng đúng policy đã lưu |
| Legacy raw UTF-8 hash | Verify bằng legacy profile, migration có kiểm soát |
| Pepper key version cũ còn được cho phép | Verify qua đúng key và xét rotation |
| Pepper key mất/KMS outage | Fail closed, không bỏ pepper |
| Rehash đồng thời password change | CAS không ghi đè mật khẩu mới |
| Rehash đồng thời reset password | CAS không ghi đè reset |
| Rehash sau verify nhưng MFA chưa xong | Không tự cấp full session |
| Hai instances target policy khác nhau | Phát hiện drift, không rehash loop |
| Node cũ nhận format do node mới tạo | Kiểm thử tương thích trước rollout |
| Rollback library sau khi tạo hash mới | Có kế hoạch verify hoặc cách phục hồi |
| Login account không tồn tại | Không rõ account enumeration qua timing/throttling |
| Nhiều KDF chạy đồng thời | Concurrency/RAM budget được giữ |
| Metrics và logs | Không chứa password/hash nguyên dạng/pepper |
| Library check API ném lỗi | Không nuốt thành verify success hoặc auto-rehash |
| Đổi library version nhưng giữ policy | Không tự thay cost/config không kiểm soát |
| Rehash completed | Có audit riêng, không giả là password changed |

### Fixture cần có

Một bộ fixture nên chứa **hash giả được tạo có chủ đích**:

1. Argon2id hiện hành.
2. Argon2id legacy cost thấp.
3. Argon2id có cost cao hơn target để kiểm tra downgrade policy.
4. Bcrypt legacy với password ASCII ngắn.
5. Bcrypt legacy với chuỗi Unicode gần/vượt 72 byte để phát hiện truncation.
6. PBKDF2-HMAC hoặc scrypt legacy nếu hệ thống thực sự hỗ trợ.
7. Hash malformed, unknown scheme, unsupported Argon2 variant.
8. Record đổi profile Unicode.
9. Record có pepper key ID cũ/hỏng.
10. Hai credential versions để kiểm thử CAS.

**Không dùng password người dùng thật** hoặc dump production làm fixture. Cũng không cần lưu raw pepper/key trong test repository; dùng khóa và tài khoản giả được kiểm soát.

## 23. Thực hành: thiết kế UpgradeDecision thay vì một bool

Bài tập kiến trúc Python-like sau là **pseudocode**, tập trung vào cách mô hình hóa quyết định, không tự cài đặt thuật toán mật mã.

~~~python
from dataclasses import dataclass
from enum import Enum

class UpgradeStatus(Enum):
    CURRENT = "current"
    UPGRADE_REQUIRED = "upgrade_required"
    LEGACY_ALLOWED = "legacy_allowed"
    FORBIDDEN = "forbidden"
    INVALID = "invalid"
    RESOURCE_BLOCKED = "resource_blocked"
    MANUAL_REVIEW = "manual_review"

@dataclass(frozen=True)
class Policy:
    policy_id: str
    create_scheme: str
    input_profile: str
    target_argon2_params: tuple[int, int, int]
    pepper_key_id: str | None

@dataclass(frozen=True)
class StoredCredential:
    scheme: str
    encoded_hash: str
    input_profile: str
    pepper_key_id: str | None
    credential_version: int

def assess_version(record: StoredCredential, policy: Policy, validators):
    # validators là adapter của thư viện/formats đã được review.
    parsed = validators.identify_and_validate(record)

    if parsed.invalid:
        return UpgradeStatus.INVALID

    if not validators.within_resource_bounds(parsed):
        return UpgradeStatus.RESOURCE_BLOCKED

    if not validators.is_allowed_for_verify(parsed):
        return UpgradeStatus.FORBIDDEN

    if parsed.scheme != policy.create_scheme:
        return UpgradeStatus.LEGACY_ALLOWED

    if record.input_profile != policy.input_profile:
        return UpgradeStatus.UPGRADE_REQUIRED

    if record.pepper_key_id != policy.pepper_key_id:
        return UpgradeStatus.UPGRADE_REQUIRED

    comparison = validators.compare_against_target(parsed, policy)

    if comparison == "equal":
        return UpgradeStatus.CURRENT
    if comparison == "approved_upgrade":
        return UpgradeStatus.UPGRADE_REQUIRED
    if comparison == "ambiguous_or_stronger":
        return UpgradeStatus.MANUAL_REVIEW

    return UpgradeStatus.INVALID
~~~

### Vì sao trả một enum?

- **CURRENT:** không phải làm gì thêm.
- **UPGRADE_REQUIRED:** khi password được verify và policy cho phép, tạo hash mới.
- **LEGACY_ALLOWED:** verify được nhưng cần kế hoạch migration theo scheme cũ (có thể cần bước bổ sung).
- **FORBIDDEN/INVALID:** không thử fallback tùy tiện.
- **RESOURCE_BLOCKED:** không chạy KDF đắt không kiểm soát.
- **MANUAL_REVIEW:** không tự suy thứ tự mạnh/yếu của các bộ tham số khác nhau.

Ví dụ cũng minh họa **đường biên giữa metadata và crypto**. Object validators là thành phần do thư viện/framework/adapter được thẩm định cung cấp, không phải các phép regex tự chế nằm trong hàm này.

### Phần còn thiếu để thành code production

- Implement parser/validator/allowlist theo đúng định dạng.
- Rate limit, KDF semaphore, error handling và audit.
- Cơ chế verify password và MFA.
- Compare-and-swap database, transaction, session state.
- Unicode profile và pepper scheme hợp lệ cho từng record.
- Chính sách tránh account enumeration và timing leaks.
- Khả năng xử lý library/KMS outage.

**Không copy pseudocode rồi coi là API bảo mật hoàn chỉnh.**

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm Argon2 v=19 với version argon2-cffi | Kết luận sai về security posture | Phân biệt algorithm/library |
| Chỉ kiểm tra có prefix argon2id | Bỏ qua cost quá thấp hoặc quá lớn | Validate variant/version/cost/format |
| Cho needs_rehash true nghĩa là password đúng | Rehash sai password hoặc takeover | Verify trước, upgrade sau |
| So hash mới với hash cũ bằng chuỗi equality | Salt mới làm mismatch ngay cả với password đúng | Dùng API verify |
| Thay text m/t/p/iterations trong DB | Digest không tương ứng, hỏng login | Tạo verifier mới từ password đã verify |
| Coi cost cao hơn target là phải hạ xuống | Downgrade không có chủ đích | Policy xác định upgrade direction |
| Dùng library defaults không cố định | Drift khi deploy nhiều version | Explicit policy/profile |
| Mỗi controller tự parse PHC | Tăng lỗi format, bypass và DoS | Adapter tập trung, parser được review |
| Cho client chọn algorithm/profile | Algorithm confusion/downgrade | Dispatch theo stored record |
| Unknown record thì thử MD5/SHA256 | Mở nhánh xác thực yếu | Fail closed và recovery riêng |
| Rehash ngay khi đọc record cũ | Chưa có password đã verify | Không rehash trước xác thực |
| UPDATE rehash không có CAS | Ghi đè password change/reset mới | Compare-and-swap theo credential revision |
| Không version Unicode input | Login cũ có thể thất bại | Profile riêng gắn với record |
| Tự nâng bcrypt >72 byte lên Argon2id | Chốt suffix chưa verify | Step-up/đặt mới theo policy |
| Bỏ pepper khi KMS lỗi | Hạ cấp xác thực | Fail closed, xử lý outage |
| Bật tạo hash mới trước khi mọi node verify được | Login lỗi ngẫu nhiên | Verify-first, write-later rollout |
| Đánh dấu rehash là password changed | Gửi cảnh báo giả, phiên bị thu hồi không chủ đích | Audit event và version semantics riêng |
| Không giới hạn KDF concurrency | Cạn CPU/RAM qua nhiều account | Admission + semaphore |
| Ghi full encoded hash vào metrics | Lộ dữ liệu xác thực/PII | Metrics tổng hợp và audit hạn quyền |
| Coi check API false là đủ an toàn | Không biết password reuse, breach, MFA | Defense-in-depth |

## 25. Bài tập tình huống

Một hệ thống đang chuyển từ bcrypt sang Argon2id. Password verifier cũ có thể thuộc một trong ba nhóm:

- **Nhóm A:** bcrypt cost=10, được lưu từ nhiều năm.
- **Nhóm B:** Argon2id v=19 với m=32768 KiB, t=3, p=1.
- **Nhóm C:** Argon2id v=19 với m=131072 KiB, t=3, p=1.

Target mới được benchmark cho một cụm máy: Argon2id v=19, m=65536 KiB, t=3, p=1. Có hai phiên bản application đang chạy song song; phiên bản cũ dùng target khác.

### Câu hỏi 1. Nhóm nào chắc chắn có cùng algorithm version với target?

**Gợi ý:** B và C đều mang Argon2id v=19 theo ví dụ. Tuy nhiên tham số **m** khác target. Không dùng v=19 một mình để kết luận cần hay không cần rehash.

### Câu hỏi 2. A có được tạo Argon2id hash mới ngay khi ứng dụng đọc DB không?

**Gợi ý:** Không. Ứng dụng không có mật khẩu gốc để tính verifier mới. Phải verify password ứng viên thành công hoặc thực hiện một luồng đặt lại mật khẩu được xác thực.

### Câu hỏi 3. Vì sao B có thể được nâng lên target?

**Gợi ý:** Nếu B nằm trong legacy allowlist, có format/resource bounds hợp lệ và password được verify, app có thể tạo Argon2id hash mới theo target với salt mới, cập nhật CAS.

### Câu hỏi 4. Với C, check_needs_rehash có thể báo true không? Có nên tự hạ m xuống 65536 không?

**Gợi ý:** API so khác cấu hình có thể báo true. Nhưng không được tự suy rằng C yếu hơn. Policy phải đánh giá và tránh downgrade tự động.

### Câu hỏi 5. Nếu phiên bản application cũ không hỗ trợ hash mới, điều gì sẽ xảy ra?

**Gợi ý:** Người dùng có thể login qua node mới thành công, rehash, rồi login vào node cũ thất bại. Cần verify-first rollout trước khi bật create/rehash.

### Câu hỏi 6. Nếu người dùng đổi mật khẩu đồng thời request login đang rehash, CAS có tác dụng gì?

**Gợi ý:** Tránh request login ghi đè password verifier mới. Khi version thay đổi, rehash cũ không được commit.

### Câu hỏi 7. Nếu record có m=999999999, nên gọi verify rồi bắt lỗi không?

**Gợi ý:** Không. Cần chặn theo resource bounds **trước KDF**, vì chỉ một request cũng có thể gây exhaustion.

### Câu hỏi 8. Nếu library check báo false nhưng pepper key đã đổi, record có cần xử lý nữa không?

**Gợi ý:** Có thể có. API KDF không tự biết pepper version; ứng dụng phải đánh giá scheme/rotation ngoài hash metadata.

### Câu hỏi 9. Vì sao ghi sự kiện rehash khác password changed?

**Gợi ý:** Rehash chỉ thay password verifier của **cùng bí mật đã xác minh**. Người dùng không tự chọn một password khác, nên không nên báo “mật khẩu đã đổi” sai sự thật.

### Câu hỏi 10. Nếu nhiều lần đăng nhập liên tiếp đều rehash cùng tài khoản, cần điều tra gì?

**Gợi ý:** Policy drift giữa instances, library defaults khác, encoder format mismatch, CAS thất bại liên tục hoặc logic check-needs-rehash sai.

## 26. Câu hỏi tự kiểm tra

**1. API kiểm tra version có xác minh password đúng không?**  
Không. Nó thường chỉ so stored metadata với target policy. Verify password là bước riêng.

**2. Argon2 PHC v=19 có nghĩa hash đã dùng cost hiện đại nhất không?**  
Không. Cost m/t/p phải được kiểm tra riêng.

**3. Phiên bản thư viện có giống phiên bản hash không?**  
Không. Package có thể thay đổi mà existing hashes vẫn giữ version/cost cũ.

**4. Nếu check_needs_rehash trả true, có thể rehash từ encoded hash cũ không?**  
Không. Cần password ứng viên đã được xác minh hoặc reset hợp lệ.

**5. Tại sao hash mới thường khác hash cũ dù cùng password và tham số?**  
Vì tạo **salt mới** bằng CSPRNG.

**6. Tại sao API needs-upgrade không nên tự động downgrade hash có cost khác target?**  
Vì “khác” không có nghĩa “yếu hơn”; phải có policy xác định hướng nâng cấp.

**7. Khi bcrypt legacy và Argon2id cùng tồn tại, chọn verifier thế nào?**  
Theo scheme/format metadata đáng tin và server allowlist; không theo algorithm do client gửi.

**8. Vì sao phải giới hạn cost metadata trước verify?**  
Để tránh record hỏng/bị chỉnh sửa ép KDF dùng quá nhiều CPU/RAM.

**9. Tại sao cần CAS khi rehash?**  
Để không ghi đè thay đổi/reset password xảy ra đồng thời.

**10. Khi nào bật tạo hash mới trong rollout nhiều node?**  
Sau khi các node cần thiết đã hỗ trợ verify format mới và đã kiểm thử compatibility.

**11. Check-needs-rehash của Argon2id có tự nhận diện thay đổi Unicode profile không?**  
Không nếu profile nằm ngoài encoded hash; ứng dụng phải đánh giá version đó riêng.

**12. Khi pepper KMS không khả dụng, có nên fallback sang hash không pepper không?**  
Không. Fail closed và xử lý outage theo chính sách, không mở đường xác thực yếu.

## Ghi nhớ cốt lõi

**API kiểm tra version trả lời câu hỏi “password verifier này có còn phù hợp với cấu hình mục tiêu không?”, không trả lời “password vừa nhập có đúng không?” và không tự nâng cấp hash.** Hãy phân biệt library version, algorithm/PHC version, variant, work factor, Unicode input profile, pepper version và credential version. Đọc record bằng parser/adapter đã review, chỉ nhận **allowlisted schemes** và chặn cost bất thường **trước KDF**. Khi cần nâng cấp, **verify mật khẩu thành công → đánh giá chính sách không downgrade → tạo hash mới với salt mới → CAS update**. Triển khai **verify-first, create-later** trên nhiều instance để không tạo rehash loop và lỗi tương thích. Duy trì Argon2id/scrypt/bcrypt/PBKDF2, rate limit, KDF concurrency, MFA và quản lý phiên: một API check version chỉ là một mắt xích trong hệ thống authentication an toàn.

## Tài liệu tham khảo

- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify và check_needs_rehash.
- [PHP — password_needs_rehash](https://www.php.net/manual/en/function.password-needs-rehash.php) — so algorithm/options của encoded hash với cấu hình mục tiêu.
- [PHP — password_verify](https://www.php.net/manual/en/function.password-verify.php) — xác minh password với hash đã lưu.
- [PHP — password_get_info](https://www.php.net/manual/en/function.password-get-info.php) — nhận diện thuật toán/options trong hash do PHP hỗ trợ.
- [Spring Security PasswordEncoder Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/crypto/password/PasswordEncoder.html) — encode, matches và upgradeEncoding.
- [Spring Security Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html) — DelegatingPasswordEncoder, schemes và migration.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper, work factor và nâng cấp verifier.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác minh đăng nhập, throttling, MFA và giảm enumeration.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý và rotation bí mật hệ thống.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thuật toán Argon2, version, parameters và độ khó memory-hard.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — N/r/p và đặc tính scrypt.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC và metadata.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, quản lý authenticator và yêu cầu chống tấn công online.
