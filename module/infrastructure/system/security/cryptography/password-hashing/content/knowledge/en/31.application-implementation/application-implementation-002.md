# Dependency của KDF khi triển khai password hashing trong ứng dụng

> **Chương:** Cài đặt ứng dụng
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Biết lựa chọn, tích hợp và quản lý **dependency (phụ thuộc phần mềm) của password KDF** từ mã nguồn đến môi trường production: xác định thư viện và native bindings, khóa phiên bản/kiểm tra chuỗi cung ứng, kiểm thử tương thích hash sau nâng cấp, thiết lập cost theo tài nguyên, bảo vệ dữ liệu bí mật và triển khai có khả năng rollback mà không làm người dùng mất quyền đăng nhập.

## 1. KDF trong hệ thống mật khẩu là gì và vì sao dependency quan trọng?

**KDF** (*Key Derivation Function*) là họ thuật toán dẫn xuất khóa từ dữ liệu đầu vào. Trong bài toán mật khẩu, ứng dụng cần loại **password hashing/password-based KDF** được thiết kế để làm cho mỗi lần đoán mật khẩu trở nên tốn tài nguyên.

Ví dụ:

- **Argon2id:** kết hợp chi phí bộ nhớ và thời gian, thường được ưu tiên cho hệ thống mới khi hạ tầng và thư viện phù hợp.
- **scrypt:** memory-hard KDF với tham số chi phí bộ nhớ/tính toán.
- **bcrypt:** password hashing có cost điều chỉnh được, nhưng có giới hạn input cần hiểu rõ.
- **PBKDF2-HMAC:** KDF dựa chủ yếu trên CPU với số vòng lặp; thường xuất hiện trong hệ thống cũ hoặc môi trường có ràng buộc tuân thủ.

Một password hasher không chỉ là một hàm trong source code. Khi ứng dụng gọi một package, đường thực thi có thể phụ thuộc **runtime, thư viện binding, mã C/Rust, libc, CPU architecture, bản vá hệ điều hành** và logic xác minh định dạng hash đã lưu.

~~~mermaid
flowchart TD
    A["Login / Register / Password Reset"] --> B["Password Hashing Adapter"]
    B --> C["KDF Library API"]
    C --> D["Runtime + dependency trực tiếp/gián tiếp"]
    D --> E["Native binding / crypto provider (nếu có)"]
    E --> F["OS, CPU, container image và ABI"]
    B --> G["Hash format + parameter policy"]
    G --> H["Database PHC / bcrypt / PBKDF2 metadata"]
    B --> I["Rate limit + KDF concurrency budget"]
~~~

**Nếu một tầng có vấn đề**, hệ thống có thể không khởi động được, xác minh sai mật khẩu đúng, bị giới hạn tốc độ quá chậm, không hỗ trợ hash cũ, hoặc tải phải một dependency có lỗ hổng bảo mật.

Vì vậy quản lý dependency của KDF là **một phần của thiết kế xác thực và quản trị rủi ro chuỗi cung ứng**, không chỉ là chạy lệnh cài gói.

### KDF lưu mật khẩu khác HKDF và hàm băm thông thường

| Nhóm | Ví dụ | Mục đích phù hợp |
| --- | --- | --- |
| Password hashing/password KDF | Argon2id, scrypt, bcrypt, PBKDF2-HMAC. | Lưu/xác minh mật khẩu với salt và cost phù hợp. |
| Fast hash | SHA-256, SHA-512. | Digest dữ liệu, MAC input, một số loại token entropy cao; **không dùng đơn thuần làm password hashing**. |
| General-purpose KDF | HKDF. | Dẫn xuất khóa từ đầu vào đã có entropy phù hợp; **không thay thế password hashing cho mật khẩu con người chọn**. |
| Mã hóa có thể giải mã | AES-GCM, ChaCha20-Poly1305. | Bảo vệ dữ liệu cần giải mã; không dùng để lưu mật khẩu mà server chỉ cần verify. |

**Mục tiêu chống đoán ngoại tuyến:** kẻ tấn công lấy được database hash phải bỏ nhiều CPU/RAM để kiểm tra từng ứng viên. **Mục tiêu chống đoán trực tuyến:** backend vẫn cần rate limiting, MFA, account throttling và giới hạn số phép KDF chạy đồng thời. Dependency đúng là điều kiện cần, không thay thế các biện pháp khác.

## 2. Chọn dependency theo tiêu chí nào?

Chọn thuật toán trước, sau đó chọn thư viện **có triển khai đáng tin cậy** tương ứng. Không lấy danh sách package phổ biến làm bằng chứng tự động rằng package an toàn.

Một quy trình đánh giá thư viện nên trả lời:

1. **Thuật toán/biến thể:** có hỗ trợ Argon2id thực sự không? Hay chỉ Argon2i/Argon2d? Có hỗ trợ bcrypt/scrypt/PBKDF2 legacy cần verify không?
2. **Nguồn và lịch sử bảo trì:** nhà duy trì, lịch sử phát hành, phản hồi security advisory, tài liệu và khả năng liên hệ khi có sự cố.
3. **API cấp cao:** có hàm hash()/verify() và cách đọc salt/cost từ encoded hash không? Có báo lỗi hash không hợp lệ rõ ràng không?
4. **Định dạng lưu trữ:** tạo/đọc được PHC string hoặc định dạng được ghi rõ và có metadata đầy đủ? Hỗ trợ nâng cấp/rehash an toàn không?
5. **Bảo mật triển khai:** binding đã được kiểm tra, không dùng randomness yếu, không tự truncate mật khẩu ngoài ý muốn, xử lý thời gian so sánh phù hợp.
6. **Tương thích hạ tầng:** Python/Node/Java/.NET/Go, Windows/Linux, glibc/musl, x86-64/ARM64, FIPS nếu là yêu cầu được áp dụng.
7. **Vận hành:** memory/CPU được giới hạn, API blocking hay async, cách phát hiện lỗi OOM và điều chỉnh concurrency.
8. **Chuỗi cung ứng:** package có nguồn phân phối rõ, lockfile/SBOM được tạo và các dependency gián tiếp được rà soát.
9. **Khả năng thay thế:** nếu package bị bỏ bảo trì hoặc provider đổi chính sách, có thể chuyển sang thư viện khác mà vẫn verify hash đã lưu không?

### Bảng so sánh lựa chọn tích hợp

| Ngôn ngữ/môi trường | Hướng tích hợp thường gặp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Python** | Thư viện cấp cao như argon2-cffi với binding tương ứng; thư viện khác cho bcrypt/legacy. | CFFI/native wheel, phiên bản Python và platform ABI; xác minh API sau nâng cấp. |
| **Node.js** | Package Argon2 được bảo trì hoặc API crypto của runtime cho scrypt/PBKDF2. | Native addon ABI, prebuilt binaries, worker pool và blocking; lockfile/phát hành nguồn gói. |
| **Java/JVM** | Thư viện password hashing uy tín hoặc provider được kiểm tra; có thể có native bridge. | JDK/provider, bản mã Argon2id, encoding, provider mode và compatibility. |
| **Go/Rust** | Package đã được review phù hợp hệ sinh thái, ưu tiên API chuẩn và source rõ. | Version/module integrity, crypto implementation, xử lý bộ nhớ/độ dài input. |
| **Môi trường tuân thủ đặc biệt** | Provider/implementation đã được **phê duyệt cho cấu hình và phạm vi áp dụng**. | Chỉ thấy “PBKDF2” trong thư viện **không tự chứng minh** tuân thủ FIPS hoặc mọi yêu cầu chứng nhận. |

Bảng mang tính định hướng. Không nên chọn package chỉ vì tên có chữ “argon2” hoặc vì số lượt tải cao. Cần **xác minh tài liệu và phiên bản hỗ trợ thực tế** trong ứng dụng.

### Ưu tiên thư viện cấp cao

Nếu thư viện có hàm an toàn:

~~~text
encoded_hash = password_hasher.hash(password)
ok = password_hasher.verify(encoded_hash, candidate)
~~~

thì hãy dùng thay vì tự tạo salt, gọi hàm lõi, tự ghép tham số và tự so byte. API cấp cao thường giảm lỗi bỏ salt, sai format, nhầm tham số và so sánh không phù hợp.

Cần bảo đảm **đọc được định dạng từ các phiên bản trước**, không chỉ tạo được hash mới.

## 3. Dependency trực tiếp, gián tiếp và native binding

**Dependency trực tiếp** là package ứng dụng khai báo dùng. **Dependency gián tiếp** là package mà dependency trực tiếp sử dụng. Với KDF, còn có **native implementation** bên dưới runtime.

Ví dụ chuỗi phụ thuộc mang tính khái niệm:

~~~text
Ứng dụng Python
  └─ argon2-cffi (API cấp cao)
       └─ argon2-cffi-bindings
            ├─ CFFI/runtime glue
            └─ native Argon2 implementation được đóng gói/phân phối

Ứng dụng Node.js
  └─ thư viện Argon2 có native addon (tùy package)
       ├─ lớp JavaScript/TypeScript
       ├─ binding .node / native binary
       └─ thư viện nền và ABI tương ứng
~~~

Không suy rằng **mọi thư viện Argon2 trong mọi phiên bản** dùng chính xác sơ đồ này; phải kiểm tra manifest, dependency tree và artifact phân phối của **bản cụ thể**.

### Những lỗi thực tế liên quan native dependency

- **Dev chạy được, container không chạy:** local dùng Windows/macOS nhưng image production dùng Linux với runtime hoặc libc khác.
- **glibc vs musl:** gói native được build cho glibc không nhất thiết chạy trên Alpine/musl.
- **x86-64 vs ARM64:** CI chỉ build một kiến trúc, trong khi production có node ARM64.
- **Runtime ABI thay đổi:** cập nhật phiên bản Node/Python hoặc native addon mà chưa rebuild tương thích.
- **Không có prebuilt wheel/binary:** package manager cố build từ source nhưng image không có compiler/header; hoặc pipeline tự tải binary ngoài nguồn được kiểm soát.
- **Link động đến thư viện hệ thống:** sau khi đổi base image, libcrypto/libc thay đổi hành vi hoặc không tìm thấy thư viện.
- **Dependency bị thay thế bởi gói giả mạo:** typo tên package, nhầm registry, dependency confusion trong private registry hoặc dependency không được pin.

**Kết luận:** Không chỉ kiểm thử logic verify trong môi trường developer. Phải kiểm thử **đúng runtime và image được triển khai**.

## 4. Pin phiên bản, lockfile và tái lập bản build

Một câu lệnh cài package mà không xác định phiên bản có thể kéo về **một bản mới bất kỳ** mỗi lần build. Với password hasher, một cập nhật bất ngờ có thể làm thay đổi API, tham số mặc định, native binary hoặc hành vi xác minh.

### Tách nhu cầu cập nhật khỏi khả năng tái lập

- **Pin/lock:** định danh chính xác phiên bản dependency và dependency gián tiếp trong artifact của bản build.
- **Integrity check:** kiểm tra digest/signature/provenance khi có thể, tránh tải nhầm artifact.
- **Reproducible build:** cùng source, lockfile và môi trường kiểm soát tạo ra artifact phù hợp có thể kiểm chứng; lockfile **một mình** chưa bảo đảm tất cả binary hệ thống giống nhau.
- **Security update:** cập nhật định kỳ theo quy trình review/test; **không có nghĩa pin mãi một phiên bản cũ**.
- **SBOM:** ghi lại phần mềm và phiên bản thực sự được đưa vào image/bản phát hành, kể cả native/system packages nếu phạm vi scan hỗ trợ.

### Ví dụ Python: khóa phụ thuộc có hash

Một manifest nguồn có thể khai báo dependency trực tiếp:

~~~text
# requirements.in — minh họa input của công cụ lock dependency.
argon2-cffi
~~~

Một quy trình **có kiểm soát** sử dụng công cụ như pip-tools:

~~~bash
python -m pip install pip-tools
pip-compile --generate-hashes --output-file requirements.txt requirements.in
python -m pip install --require-hashes -r requirements.txt
~~~

**Giải thích:**

- Công cụ lock sẽ giải quyết và ghi version cụ thể, dependency transitives và hash cho artifact mà nó hỗ trợ.
- Trong CI/production phải dùng **lockfile đã review và commit**, không tự generate lại một lockfile mới mỗi lần deploy.
- Bản thân công cụ pip-tools và môi trường build cũng cần version/policy đáng tin; ví dụ lệnh trên chỉ minh họa cơ chế.
- Hash cho package Python **không pin native libraries nằm ngoài Python package**, bản OS, compiler hoặc base image. Đó là các tầng cần được kiểm soát riêng.

Không dùng **pip install --upgrade** không kiểm soát trực tiếp trên server production. Ưu tiên build image mới, test và deploy theo pipeline có thể rollback.

### Node.js: khóa dependency tree và dùng immutable install

~~~bash
npm ci
npm ls
npm audit --omit=dev
~~~

**npm ci** cần lockfile phù hợp và cài theo dependency tree đã khóa. Cần review **package-lock.json**/lockfile tương đương, registry, integrity metadata và scripts cài đặt. **npm audit** chỉ hỗ trợ phát hiện advisory đã biết, không chứng minh mọi dependency không có lỗi hoặc không bị xâm nhập.

Với một package native có install script, việc cho phép script tự thực thi trong CI chứa credentials có thể mở rộng bề mặt tấn công. Hạn chế quyền build và secrets, kiểm soát network egress và kiểm tra nguồn binary tải về. Không tắt toàn bộ lifecycle scripts một cách mù quáng nếu package cần build thật; phải hiểu và quản lý luồng cài đặt.

## 5. Chính sách dependency và chuỗi cung ứng phần mềm

Một thư viện password hashing được sử dụng gần ranh giới bảo mật: nếu bị cài mã độc, nó có thể đọc **mật khẩu bản rõ ngay tại thời điểm hash/verify**, trước khi dữ liệu trở thành hash một chiều.

Do đó chuỗi cung ứng KDF phải được đánh giá nghiêm túc, không chỉ dựa vào CVE ở phần native.

| Rủi ro | Ví dụ | Kiểm soát phù hợp |
| --- | --- | --- |
| **Typosquatting** | Cài nhầm tên package gần giống. | Allowlist dependency và xác minh tên/namespace/source. |
| **Dependency confusion** | Public package trùng tên private package. | Cấu hình registry/scopes rõ, ưu tiên private resolution được kiểm soát. |
| **Maintainer compromise** | Phiên bản mới chứa mã độc/trình gửi credential. | Pin và review change, provenance, staged rollout, giám sát artifact. |
| **Native binary không rõ nguồn** | Install script tải file ngoài registry. | Verify checksum/signature nếu hỗ trợ, build pipeline cô lập, kiểm soát egress. |
| **Vulnerable dependency gián tiếp** | Lỗi ở binding/runtime/platform library. | Dependency tree, advisory scanner, update/test có kiểm soát. |
| **Thay đổi mặc định KDF** | Update làm khác salt length/cost/encoding. | Khai báo policy tường minh, regression tests và kiểm tra hash metadata. |
| **Bỏ bảo trì** | Không còn cập nhật security, không hỗ trợ runtime mới. | Theo dõi maintenance và chuẩn bị thay provider trước khi bắt buộc. |
| **Rò secrets trong CI** | Cài/generate package có quyền truy cập production secrets. | Least privilege, tách build khỏi deploy secrets, không chạy install script với quyền cao. |

### Checklist kiểm duyệt package mới

1. Nguồn gốc, tên package, repository chính thức và tài liệu.
2. License và điều kiện vận hành phù hợp tổ chức.
3. API hash/verify và thuật toán/biến thể thực tế.
4. Tình trạng maintenance và cách công bố lỗ hổng.
5. Danh sách dependencies, native code và install scripts.
6. Binary/wheel cho kiến trúc và base image mục tiêu.
7. Kiểm thử với hash đã lưu/legacy format.
8. Độ trễ RAM/CPU và cách giới hạn concurrency.
9. SBOM, policy update và khả năng rollback.
10. Cơ chế tránh ghi **password, pepper, hash** vào log hoặc telemetry.

Đặc biệt với một thư viện crypto, không nên viết **thay thế thủ công** bằng một vài dòng SHA-256 hoặc XOR “cho tới khi package được sửa”. Nếu dependency lỗi hoặc không đáng tin, nên fail closed đối với đường thay credential và thực hiện quy trình khắc phục có kiểm soát.

## 6. Hợp đồng dữ liệu phải độc lập với package

Ứng dụng cần định nghĩa rõ *đầu vào* và *đầu ra* của lớp password hashing, thay vì để mọi controller tự gọi thư viện theo cách khác nhau.

~~~text
PasswordHasher.hash(
    new_password,
    current_policy
) -> StoredPasswordCredential

PasswordHasher.verify(
    candidate_password,
    stored_credential
) -> VerificationResult

PasswordHasher.needs_upgrade(
    stored_credential,
    current_policy
) -> bool
~~~

Một bản ghi nên lưu:

- **scheme:** argon2id, bcrypt, scrypt hoặc pbkdf2 theo định danh được quản lý.
- **encoded_hash và metadata:** salt, cost, version/format theo định dạng hỗ trợ.
- **password_input_profile:** nếu có quy tắc Unicode/NFC/legacy hoặc encoding đặc biệt.
- **pepper_version:** chỉ khi dùng pepper, không bao giờ lưu khóa pepper.
- **credential_revision:** phục vụ cập nhật có điều kiện và xử lý race.
- **updated_at:** hỗ trợ migration/audit theo chính sách.

Ví dụ Argon2id PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Đây là **cấu trúc minh họa**, không phải encoded hash hợp lệ để copy dùng trong production.

**PHC chứa m/t/p và salt**, nên thư viện verify có thể dùng thông số **của bản ghi cũ** ngay cả khi cấu hình tạo hash mới đã đổi. Đừng sửa m/t/p trong chuỗi PHC rồi tưởng digest đã được nâng cấp.

Với bcrypt, Modular Crypt Format thường chứa phiên bản/cost/salt/digest. Với scrypt/PBKDF2, thư viện có thể dùng định dạng riêng; nếu tự lưu metadata, phải có hợp đồng **không mơ hồ** cho salt, N/r/p, PRF, iterations, digest length và encoding.

### Không nhầm version thư viện với version hash

| Loại phiên bản | Ví dụ | Vì sao cần riêng? |
| --- | --- | --- |
| Package version | Phiên bản argon2-cffi hoặc provider cụ thể. | Cho biết API/runtime/implementation khi build. |
| Algorithm version | Trường v=19 của PHC Argon2id. | Xác định thuật toán/định dạng sử dụng. |
| Password policy version | Argon2id với m/t/p hiện hành. | Quyết định thông số cho **hash mới**. |
| Input profile version | raw_utf8_v0 hoặc utf8_nfc_v1. | Quy định cách biến password Unicode thành byte. |
| Pepper version | Khóa pepper do KMS/secret manager quản lý. | Cho phép verify bản ghi dùng khóa cũ khi xoay. |

Một package update **không có nghĩa** mọi password hash cũ sẽ tự được rehash, và việc đổi thư viện cũng không nhất thiết đổi định dạng trong database.

## 7. Thực hành Python: adapter Argon2id và kiểm tra rehash

Ví dụ dùng **argon2-cffi** như một dependency ứng dụng. Các tham số là cấu hình minh họa để người học hiểu API; cần benchmark theo hạ tầng và kiểm tra hướng dẫn của thư viện/chuẩn đang sử dụng.

~~~python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class VerificationResult:
    valid: bool
    needs_rehash: bool


class StoredHashError(Exception):
    """Hash/format trong database không thể xác minh."""


class Argon2idAdapter:
    def __init__(self):
        self._hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,  # KiB = 64 MiB.
            parallelism=1,
            salt_len=16,
            hash_len=32,
            type=Type.ID,
        )

    def hash_new_password(self, password: str) -> str:
        # Cần validate input/password policy trước khi gọi.
        # Thư viện tự sinh salt CSPRNG và tạo PHC string.
        return self._hasher.hash(password)

    def verify(
        self, stored_phc: str, supplied_password: str
    ) -> VerificationResult:
        try:
            # Cẩn thận: verifier có thể hỗ trợ nhiều biến thể Argon2
            # hơn cấu hình tạo mới. Scheme/routing phải được xác minh.
            valid = self._hasher.verify(stored_phc, supplied_password)
        except VerifyMismatchError:
            return VerificationResult(False, False)
        except (InvalidHashError, VerificationError) as exc:
            raise StoredHashError(
                "Stored password hash is invalid or unsupported"
            ) from exc

        if not valid:
            return VerificationResult(False, False)

        needs_rehash = self._hasher.check_needs_rehash(stored_phc)
        return VerificationResult(True, needs_rehash)
~~~

**Nguyên tắc sử dụng:**

- **hash_new_password()** chỉ nhận mật khẩu mới và tạo salt mới. Không dùng SHA-256(password), không tự chọn salt theo user ID hoặc timestamp.
- **verify()** xử lý salt/cost trong PHC và trả kết quả. Không tạo một hash mới với salt khác rồi so hai chuỗi.
- **check_needs_rehash()** cho biết encoded hash có tương thích policy hiện hành của adapter hay không; việc check không tự sửa database.
- Nếu scheme/format cũ không tương thích, lớp cao hơn phải chọn đúng **legacy verifier** hoặc fail closed; không thử đoán hàng loạt thuật toán trên dữ liệu không tin cậy.
- Không log password, PHC hash hoặc thông tin lỗi chứa bí mật. Lỗi hash hỏng cần cảnh báo vận hành và quy trình khôi phục phù hợp.
- Đặt giới hạn input, rate limiting, MFA và KDF concurrency ở lớp điều phối. Adapter không thể tự bảo vệ khỏi mọi tấn công trên endpoint.

### Nâng cấp sau khi verify thành công

Một quy trình đăng nhập có thể:

~~~python
# Pseudocode tích hợp DB/transaction, không phải app chạy độc lập.

credential = credential_repository.load(user_id)
adapter = Argon2idAdapter()

result = adapter.verify(credential.encoded_hash, password_input)
if not result.valid:
    reject_login()

if result.needs_rehash:
    # Phải dùng chính mật khẩu vừa được verify, không phải hash cũ.
    upgraded = adapter.hash_new_password(password_input)

    updated = credential_repository.compare_and_swap_hash(
        user_id=user_id,
        expected_hash=credential.encoded_hash,
        expected_revision=credential.revision,
        new_hash=upgraded,
        scheme="argon2id",
    )
    if not updated:
        # Một thao tác đổi/reset khác đã diễn ra: không ghi đè.
        record_nonsecret_rehash_conflict()

# MFA, session policy và account state vẫn được kiểm tra đầy đủ.
continue_authentication_flow()
~~~

**Cảnh báo quan trọng:** Nếu nhiều bước khác của luồng đăng nhập thay đổi credential, cần kiểm tra lại trạng thái user/credential sau CAS conflict trước khi cấp session. Không cấp phiên dựa vào credential cũ nếu một reset/thu hồi đã vô hiệu hóa nó giữa lúc verify và tạo session.

**Không nâng cấp bằng cách hash lại encoded hash cũ**; khi không có mật khẩu ứng viên đã xác minh (ví dụ tài khoản không hoạt động), phải chờ lần đăng nhập tiếp theo hoặc dùng quy trình reset.

## 8. Ngôn ngữ khác: dependency có sẵn trong runtime vẫn phải quản lý

Một số hệ sinh thái cung cấp scrypt/PBKDF2 qua crypto API của runtime, giúp giảm **số package bên thứ ba** nhưng không làm biến mất dependency: runtime, crypto provider và OS vẫn là thành phần cần cập nhật/kiểm thử.

Ví dụ Node.js sử dụng crypto.scrypt (API async qua callback):

~~~javascript
const { randomBytes, scrypt, timingSafeEqual } = require("node:crypto");
const { promisify } = require("node:util");

const scryptAsync = promisify(scrypt);

// Tham số minh họa: cần benchmark và phù hợp policy.
const PARAMS = {
  N: 1 << 15,
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024
};
const KEY_LENGTH = 32;

async function createScryptCredential(password) {
  const salt = randomBytes(16);
  const derived = await scryptAsync(
    password, salt, KEY_LENGTH, PARAMS
  );
  // Trả metadata có cấu trúc để lớp storage encode rõ version/params.
  return {
    scheme: "scrypt",
    N: PARAMS.N,
    r: PARAMS.r,
    p: PARAMS.p,
    salt: salt.toString("base64"),
    digest: derived.toString("base64"),
  };
}

async function verifyScryptCredential(password, stored) {
  // Validate schema, type và giới hạn N/r/p/maxmem TRƯỚC khi
  // dùng metadata từ DB để tránh cấp phát tài nguyên quá mức.
  if (stored.scheme !== "scrypt") return false;
  const salt = Buffer.from(stored.salt, "base64");
  const expected = Buffer.from(stored.digest, "base64");
  if (salt.length !== 16 || expected.length !== KEY_LENGTH) {
    return false;
  }
  const params = {
    N: stored.N, r: stored.r, p: stored.p,
    maxmem: 64 * 1024 * 1024
  };
  const candidate = await scryptAsync(
    password, salt, expected.length, params
  );
  return timingSafeEqual(candidate, expected);
}
~~~

**Đây là ví dụ học thuật:** ứng dụng thật phải validate chặt **tính nguyên dạng của Base64, loại và giới hạn N/r/p, phiên bản format, encoding Unicode**, lỗi scrypt và policy tối đa RAM trước khi xử lý. Không sao chép trực tiếp mọi metadata từ DB không được kiểm tra vào lời gọi KDF, vì bản ghi lỗi/bị thay đổi có thể gây DoS. Một hệ thống đang dùng Argon2id không nên tự chuyển sang scrypt chỉ vì runtime đã có hàm này.

**Runtime chuẩn cũng là dependency.** Nếu dùng crypto.scrypt, cần kiểm tra bản Node, behavior của crypto provider, thời gian xử lý threadpool, FIPS mode nếu có và khả năng cập nhật runtime. Tương tự PBKDF2 thuộc một API crypto chuẩn vẫn cần định dạng hash, salt, iterations và test vectors rõ ràng.

## 9. KDF cost, RAM và concurrency là dependency vận hành

Password hashing được thiết kế **tốn tài nguyên**. Đổi implementation/phiên bản có thể làm thay đổi bộ nhớ đỉnh, thời gian chạy hoặc cách thư viện sử dụng threadpool.

Với cấu hình Argon2id minh họa **m = 65.536 KiB ≈ 64 MiB**, 16 phép KDF đồng thời cần ít nhất khoảng:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} \approx 1\ \text{GiB}
\]

Đây mới là ngân sách vùng nhớ hashing theo cấu hình, chưa kể runtime, heap, native overhead và các tác vụ ứng dụng khác. Các con số cần đo **trên đúng binary/image production**, không suy luận chỉ từ tài liệu.

| Thành phần | Khi thay dependency cần kiểm tra |
| --- | --- |
| **Argon2id m/t/p** | Memory cost theo KiB, time cost, parallelism và độ trễ thực tế. |
| **scrypt N/r/p** | Memory thường ước lượng từ 128 × N × r byte, cùng giới hạn maxmem. |
| **bcrypt cost** | Số vòng công việc và thời gian; cách xử lý giới hạn đầu vào 72 byte ở nhiều triển khai. |
| **PBKDF2 iterations/PRF** | Số vòng lặp, HMAC digest, độ dài kết quả và mức CPU. |
| **Threadpool/worker** | Số tác vụ chạy đồng thời, queue length và tránh block event loop. |
| **Input size** | Giới hạn request và mật khẩu trước KDF, xử lý Unicode/encoding. |
| **Fallback** | Không tự hạ cost hoặc đổi sang SHA-256 khi native provider lỗi. |

### Benchmark an toàn

1. Chọn policy theo mục tiêu bảo mật và hướng dẫn có thẩm quyền.
2. Benchmark **create hash** và **verify** trên phần cứng/VM/container thực tế, cả khi có nhiều yêu cầu.
3. Đo latency p50/p95/p99, memory peak/RSS, CPU, số worker, queue depth và timeout.
4. Đặt **giới hạn số phép KDF đồng thời** và hàng đợi có dung lượng tối đa; rate limit theo IP/tài khoản ở trước phép KDF.
5. Benchmark lại khi cập nhật dependency, runtime, base image hoặc policy cost.
6. Không giảm bảo vệ hash một cách âm thầm chỉ để đạt SLO; thay đổi cost phải có review rủi ro và kế hoạch tăng tài nguyên/khả năng chịu tải.

Một thư viện nhanh hơn 10% ở laptop developer không có nghĩa hệ thống chịu được 10% lưu lượng tăng khi production dùng kiến trúc CPU/RAM khác.

## 10. Build, đóng gói container và tương thích ABI

Nếu dùng native bindings, dependency deployment bao gồm **artifact build đã biên dịch** và các thư viện hệ thống mà nó liên kết.

Một pipeline thích hợp:

~~~mermaid
flowchart LR
    A["Source + lockfile"] --> B["Build trong image/OS được pin"]
    B --> C["Dependency scan + SBOM"]
    C --> D["Build image ứng dụng"]
    D --> E["Smoke test KDF trên image cuối"]
    E --> F["Canary/rolling deploy"]
    F --> G["Theo dõi verify failures + latency"]
    G --> H["Roll forward hoặc rollback an toàn"]
~~~

**Các kiểm tra cụ thể trước release:**

- Architecture: x86-64 và ARM64 nếu cùng được vận hành.
- Libc: glibc/musl theo base image, không dùng binary không tương thích.
- Runtime: phiên bản Python/Node/JDK và native ABI.
- **Linked libraries:** native extension có thư viện động cần có trong final image.
- Image digest và hệ điều hành: quản lý base image theo version/digest, theo dõi security updates.
- Không build native module trong image production chạy với quyền root; dùng multi-stage build khi phù hợp.
- Không đưa compiler, credential registry, build secrets hoặc cache nhạy cảm vào final image nếu không cần.
- **Smoke test với hash đã biết**, tạo hash mới và verify, bao gồm hash của phiên bản cũ trong **final runtime image**.
- Image được test phải là **cùng artifact** được phát hành; tránh rebuild sau QA bằng dependency tree khác.

### Triển khai nhiều kiến trúc

Một dependency có thể cho kết quả logic giống nhau trên x86-64 và ARM64, nhưng hiệu năng và native build khác. Hãy có **test vector thống nhất** cho format và verification, đồng thời benchmark tài nguyên cho mỗi kiến trúc. Không thay cost tự động theo loại máy mà thiếu chính sách và cách lưu metadata tương ứng.

## 11. Nâng cấp dependency mà không làm mất khả năng đăng nhập

Khi phát hành phiên bản KDF library mới, cần phân biệt:

- **Dependency update:** thay implementation nhưng không nhất thiết thay thuật toán/hash format.
- **Password policy update:** tăng cost hoặc đổi thuật toán cho **hash mới**.
- **Credential migration:** chuyển bản ghi hiện có khi có **mật khẩu ứng viên được xác minh**, không chỉ sửa metadata.
- **Input profile migration:** đổi Unicode normalization/encoding là thay đổi ngữ nghĩa mật khẩu, cần kế hoạch riêng.

Một rollout an toàn:

1. Kiểm kê tất cả **scheme, version, input profile và cost** đang có trong DB.
2. Chạy test vectors chứa hash thật đã khử định danh từ fixture an toàn (không dùng mật khẩu production) để chắc thư viện mới đọc đúng format cũ.
3. Triển khai trước bản code **có thể verify cả hash cũ và hash mới**, nhưng chưa tạo format mới nếu còn instance cũ không đọc được.
4. Sau khi mọi instance hỗ trợ đọc format mới, bật **ghi hash mới** theo policy hiện hành.
5. Rehash khi đăng nhập thành công nếu điều kiện bảo mật cho phép, hoặc khi người dùng đổi/reset mật khẩu.
6. Ghi hash mới, scheme, cost/profile/pepper version và credential_revision **atomically** bằng compare-and-swap để tránh ghi đè reset/change song song.
7. Theo dõi tỷ lệ verify error, hash malformed, rollback, KDF latency/RAM, xác thực thất bại và hiệu ứng lockout.
8. Chỉ ngừng hỗ trợ verifier cũ khi có **kế hoạch reset/khôi phục** cho những tài khoản không thể migration.

### Vì sao phải “read before write”?

Giả sử cluster có hai version ứng dụng:

~~~text
App v1: chỉ verify được định dạng X.
App v2: verify được X và Y, đồng thời có thể hash ra Y.

Nếu v2 tạo hash Y khi v1 còn phục vụ login:
    Người dùng được route tới v1 có thể bị từ chối.

Cách an toàn:
    Phase A: mọi instance đọc được X và Y, vẫn ghi X.
    Phase B: sau khi toàn bộ instance đọc được Y, bắt đầu ghi Y.
    Phase C: dần nâng cấp dữ liệu X theo điều kiện xác minh.
~~~

Nếu cập nhật **chỉ thay build của thư viện** mà format/hash semantics không đổi, vẫn phải chạy compatibility tests. Không mặc định một release patch version bảo đảm tất cả input/format behavior không đổi; hãy xem changelog và thử trên fixture.

### Rollback không được làm hỏng dữ liệu mới

Khi rollback ứng dụng, bản cũ **cũng phải đọc được hash mới đã tạo**. Nếu không, cần giữ bản tương thích đọc mới, tạm dừng ghi format mới hoặc thực hiện rollout theo nhiều pha trước đó. Không tự chuyển đổi hash mới trở về hash cũ bằng cách hash **encoded hash**; đó không phải mật khẩu gốc.

## 12. Kiểm thử dependency: API, format, security và deployment

Test nên bao gồm cả **đơn vị phần mềm** và **integration tests trên artifact thực**.

### Test vectors tối thiểu

| Test case | Kết quả mong đợi |
| --- | --- |
| Tạo hai hash cho cùng password | Encoded hash thường khác nhau nhờ salt ngẫu nhiên. |
| Verify password đúng | Trả thành công với bản ghi có format đúng. |
| Verify password sai | Trả lỗi mismatch có kiểm soát, không lộ bí mật. |
| Hash cũ do phiên bản thư viện trước tạo | Bản mới verify chính xác khi format/algorithm được hỗ trợ. |
| PHC/bcrypt format hỏng | Fail closed, không fallback sang plaintext comparison. |
| Argon2id cost/salt length khác policy hiện hành | Verify cũ được, check_needs_rehash xác định nâng cấp nếu cần. |
| Bản ghi scrypt/PBKDF2 với param vượt giới hạn | Từ chối an toàn, không cấp phát RAM/CPU tùy ý. |
| Unicode precomposed/decomposed | Theo đúng **input profile** đã định nghĩa, không thay đổi đột ngột. |
| Mật khẩu dài và bcrypt legacy | Xử lý đúng giới hạn/truncate behavior lịch sử; không im lặng biến đổi mật khẩu mới. |
| Thiếu pepper/pepper version không hỗ trợ | Fail closed hoặc đi qua quy trình recovery; không bỏ pepper. |
| Hai request rehash và password reset cùng lúc | CAS ngăn rehash cũ ghi đè credential mới. |
| Ứng dụng chạy trên final image Linux | Nạp được native binding, tạo/verify hash và dùng đúng cost. |
| Trên ARM64/glibc/musl được hỗ trợ | Không lỗi ABI và kết quả verify nhất quán. |
| KDF concurrency đạt giới hạn | Hàng đợi/timeout bảo vệ tài nguyên, không tự hạ KDF cost. |
| Rollback bản phát hành | Verifier bản rollback vẫn đọc được hash đang tồn tại hoặc rollout được chặn. |

### Ví dụ pytest theo API adapter

~~~python
# Tests minh họa: giả sử Argon2idAdapter được import từ app.
# Không chạy như mã standalone; cần fixture và module ứng dụng.

def test_same_password_uses_random_salt(adapter):
    first = adapter.hash_new_password("a long test passphrase")
    second = adapter.hash_new_password("a long test passphrase")
    assert first != second
    assert adapter.verify(first, "a long test passphrase").valid
    assert adapter.verify(second, "a long test passphrase").valid


def test_wrong_password_rejected(adapter):
    encoded = adapter.hash_new_password("correct test passphrase")
    result = adapter.verify(encoded, "incorrect test passphrase")
    assert not result.valid


def test_stored_hash_with_lower_cost_needs_rehash(
    adapter, legacy_low_cost_phc
):
    result = adapter.verify(legacy_low_cost_phc, "known test password")
    assert result.valid
    assert result.needs_rehash


def test_malformed_hash_fails_closed(adapter):
    from pytest import raises

    with raises(StoredHashError):
        adapter.verify("not-a-phc-hash", "test")
~~~

**Ghi chú:** test cần có fixture được tạo trước từ mật khẩu thử nghiệm, không dùng password production. Một package release mới cần được kiểm tra với **fixture hash từ bản cũ**, không chỉ hash và verify bằng chính bản mới (có thể cùng mắc một lỗi tương thích).

### Test bảo mật luồng

Bên cạnh unit tests, cần thử: rate limit, username enumeration, dummy hash nếu dùng, MFA, reset token một lần, đăng ký/đổi mật khẩu, concurrent login/rehash/reset, native package missing, secret manager down và incident rollback. Không log input từ test nào chứa password thật.

## 13. Kiểm tra CVE, SBOM và quy trình cập nhật

Một pipeline tối thiểu có thể gồm:

~~~text
PR nâng dependency
  -> Kiểm tra nguồn package/changelog/advisory
  -> Lockfile + integrity/provenance review
  -> Static/dependency scan + SBOM
  -> Unit/compatibility tests trên hash fixture cũ
  -> Test native runtime trên final image
  -> Performance/load tests (đặc biệt KDF cost)
  -> Canary + metric/alert
  -> Quyết định rollout/rollback
~~~

**CVE scanner không thể bảo đảm “không có lỗ hổng”.** Scanner có thể bỏ sót advisory, C code được bundle trong package, native binary tự biên dịch hoặc hành vi API nguy hiểm chưa có CVE. Cũng có false positive hoặc advisory không áp dụng bản build; cần xác minh phạm vi ảnh hưởng thực tế.

Những thành phần nên có trong **SBOM/release manifest**:

- Direct dependency và transitive dependency được đưa vào artifact.
- Version runtime/OS/base image và các thư viện hệ thống có ảnh hưởng.
- Hash/digest của image/artifact và nguồn build.
- Native binary/binding nếu công cụ inventory thu thập được.
- Phiên bản cấu hình **password policy**, lưu riêng trong hệ thống cấu hình có kiểm soát.

**Không đưa password, pepper hoặc mật khẩu kiểm thử thật** vào SBOM, build args, artifact metadata, manifest hoặc log.

### Cập nhật khẩn cấp

Nếu dependency KDF có lỗ hổng nghiêm trọng:

1. Xác minh bản đang dùng có bị ảnh hưởng, độ nghiêm trọng và điểm khai thác.
2. Nếu nghi mã độc trong chuỗi cung ứng có thể lấy **password plaintext khi verify**, xử lý như sự cố lộ credential; không chỉ đổi package rồi coi là xong.
3. Chuẩn bị bản fix hoặc provider thay thế, test compatibility và rollback safety.
4. Nếu cần tạm giới hạn một luồng, áp dụng biện pháp bảo vệ người dùng và khả năng truy cập có cân nhắc; không chuyển sang SHA-256 để “ứng cứu”.
5. Triển khai theo mức độ khẩn, giám sát verify failures, rate limit/latency và số account bị ảnh hưởng.
6. Xem xét reset credential, rotate pepper hoặc thu hồi phiên **theo kết quả điều tra**, không tự giả định mọi hash có thể được nâng cấp offline.

## 14. Những lỗi triển khai dependency thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Chọn package Argon2 không kiểm tra hỗ trợ **Argon2id**. | Dùng nhầm biến thể hoặc API không phù hợp. | Kiểm tra algorithm type và output PHC bằng test. |
| Chỉ pin package trực tiếp, không lock transitives/native build. | Build không tái lập, thay binary ngoài ý muốn. | Lockfile, digest/provenance, base image và SBOM. |
| Cài package trực tiếp vào production server. | Không có artifact được test/rollback. | Build image bất biến trong pipeline đã kiểm soát. |
| Tin mặc định salt/cost mãi mãi không kiểm tra. | Khi package đổi default, policy drift hoặc cost yếu. | Cấu hình có version và benchmark/tài liệu. |
| So sánh hash mới tạo với hash đã lưu. | Salt ngẫu nhiên khiến kết quả khác; xác minh sai. | Dùng verify của đúng scheme. |
| Thay Argon2id bằng SHA-256 vì native build lỗi. | Hạ cấp mạnh khả năng chống offline guessing. | Sửa dependency/build, fail closed ở đường nhạy cảm. |
| Gọi KDF đồng bộ tốn CPU trên event loop. | Tắc luồng phục vụ, DoS. | Dùng API async/worker phù hợp và giới hạn concurrency. |
| Đổi library rồi bỏ legacy verifier ngay. | Tài khoản cũ không đăng nhập được. | Read-old/read-new trước khi write-new, kế hoạch migration. |
| Rehash encoded hash cũ thay vì mật khẩu đã xác minh. | Không tạo credential đúng, người dùng bị khóa. | Rehash chính password vừa verify hoặc reset an toàn. |
| Cho tham số KDF từ database/client chạy không giới hạn. | KDF memory/time exhaustion qua record hỏng/tấn công. | Validate scheme và m/t/p/N/r/p/iterations trước lời gọi. |
| Đổi Unicode normalization một cách âm thầm. | Mật khẩu đã lưu có thể không verify được. | Version hóa password input profile và migration. |
| Xem dependency scanner clean là đủ. | Không phát hiện lỗi logic, binary bundle hoặc supply-chain attack. | Review, test vectors, provenance, canary và observability. |
| Chỉ test trên laptop developer. | Native binding lỗi trên production image. | Test final image và các kiến trúc được hỗ trợ. |
| Log raw input/encoded hash để debug lỗi dependency. | Rò bí mật và metadata xác thực. | Log event code, package/version và lỗi đã redact. |
| Cập nhật cost mà không giới hạn concurrency. | CPU/RAM tăng gây outage đăng nhập. | Benchmark tải và giới hạn KDF workers/queue. |

## 15. Tình huống thực hành và checklist đưa vào production

**Tình huống:** Một backend Python đang dùng thư viện Argon2id, chạy trong container Linux và có nhiều instance. Nhóm phát triển muốn nâng cấp package vì cần một bản vá bảo mật, đồng thời tăng memory cost cho mật khẩu mới. Database đã có nhiều hash Argon2id của policy cũ.

### Thiết kế triển khai an toàn

1. **Kiểm kê:** xác định package trực tiếp, bindings, CFFI/native binary, Python version, image base, architecture và hash formats đang lưu.
2. **Pin và review:** tạo lockfile mới được review; cập nhật SBOM và quét advisory, xác minh nguồn artifact.
3. **Kiểm thử tương thích:** dùng bộ fixture PHC từ các policy/phiên bản cũ. Bản mới phải verify đúng; hash sai phải từ chối. Không thay đổi format trước khi mọi instance đọc được.
4. **Chính sách:** đặt tham số tạo hash mới tường minh trong adapter, giữ API verify được salt/cost cũ và gọi check_needs_rehash nếu phù hợp.
5. **Đo tài nguyên:** benchmark m/t/p mới trên đúng final image, số instance và KDF concurrency dự kiến.
6. **Triển khai có giai đoạn:** đưa bản có khả năng **read-old/read-new** tới toàn bộ instance, sau đó bật hash mới; theo dõi lỗi ABI và kết quả login.
7. **Migration:** chỉ rehash khi đã verify mật khẩu ứng viên hợp lệ hoặc user tự đổi/reset. CAS bảo vệ khỏi ghi đè reset đồng thời.
8. **Đảm bảo rollback:** bản fallback phải tiếp tục verify được hash mới đã tạo. Nếu không, chưa mở pha ghi mới.
9. **Giám sát:** KDF p95/p99, peak RAM, số failed verify, malformed hashes, login success, rate limit 429, sự cố native binding.
10. **Không hạ cấp:** nếu build/verify lỗi, xử lý như sự cố xác thực; không fallback sang plaintext hoặc SHA-256.

### Checklist cuối bài

1. **Đã chọn đúng thuật toán và biến thể** (Argon2id ưu tiên khi phù hợp; hỗ trợ verifier bcrypt/scrypt/PBKDF2 legacy khi cần).
2. **Thư viện được review** về nguồn gốc, maintenance, bảo mật API và tương thích hash đã lưu.
3. **Dependency trực tiếp/gián tiếp và native bindings** được quản lý bằng lockfile, SBOM, image digest và quy trình update.
4. **Phiên bản và integrity** được kiểm soát; không tự tải binary không rõ nguồn trong install scripts.
5. **Input contract** quy định encoding, Unicode profile và metadata; không cho client tự quyết định scheme/cost.
6. **Stored hash contract** lưu salt, tham số và version; PHC hoặc định dạng đã định nghĩa rõ, có thể verify sau cập nhật.
7. **Hash mới** luôn dùng salt ngẫu nhiên, cost phù hợp và thuật toán được phê duyệt; **verify** dùng dữ liệu của bản ghi cũ.
8. **Các API nguy hiểm** fail closed khi hash sai định dạng, thiếu pepper, unsupported scheme hoặc KDF dependency lỗi.
9. **Không có mật khẩu bản rõ/pepper/secret** trong DB, logs, traces, SBOM, CI artifact và telemetry.
10. **Rate limiting, MFA và KDF concurrency limit** còn hiệu lực bất kể thư viện có tối ưu hơn.
11. **Test vectors từ bản cũ**, test sai mật khẩu/format hỏng, Unicode và lỗi concurrent CAS đều có trong CI.
12. **Final production image** được kiểm tra native ABI trên đúng platform hỗ trợ.
13. **Phát hành đọc được trước khi ghi mới**, kế hoạch rollback không làm mất khả năng verify các hash mới.
14. **Security advisories, provenance, package lifecycle và FIPS/compliance** được theo dõi theo yêu cầu thực tế.
15. **Rollback/incident runbook** phân biệt lỗi deploy, lỗi credential migration và nghi supply-chain compromise.

**Ghi nhớ:** Dependency của password KDF là **chuỗi phần mềm và cấu hình phục vụ việc tạo/xác minh hash**, từ package đến native binary, runtime và dữ liệu đã lưu. Sử dụng Argon2id hoặc thuật toán phù hợp chỉ thật sự bền vững khi **pin và kiểm tra nguồn dependency, khóa format/metadata, verify được hash cũ, đo RAM/CPU trên production image và triển khai theo giai đoạn có rollback**. Không thay password hashing chuyên dụng bằng hàm băm nhanh chỉ vì lỗi thư viện; xử lý dependency là nhiệm vụ vận hành bảo mật liên tục.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Software Component Verification Standard (SCVS)](https://owasp.org/www-project-software-component-verification-standard/), [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python pip secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/), [npm ci](https://docs.npmjs.com/cli/commands/npm-ci), [Node.js crypto documentation](https://nodejs.org/api/crypto.html), [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final). Đối chiếu phiên bản và tài liệu chính thức của thư viện, runtime, hệ điều hành và yêu cầu tuân thủ khi triển khai thật.
