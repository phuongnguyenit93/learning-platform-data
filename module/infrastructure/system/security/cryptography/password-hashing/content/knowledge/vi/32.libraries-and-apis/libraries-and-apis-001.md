# Chọn thư viện password hashing: tiêu chí, API và quy trình triển khai an toàn

Khi phát triển chức năng đăng ký, đăng nhập hoặc đặt lại mật khẩu, câu hỏi “nên dùng thư viện nào?” không thể trả lời chỉ bằng tên một thuật toán. Cùng hỗ trợ **Argon2id**, hai thư viện có thể khác nhau về **cách sinh salt, định dạng hash, cách xác minh, lỗi trả về, giới hạn tài nguyên, cập nhật bảo mật, khả năng chuyển đổi dữ liệu và cách hoạt động dưới tải**. Một lựa chọn API sai có thể khiến hệ thống lưu hash quá nhanh, mất khả năng đăng nhập sau khi nâng phiên bản, hoặc bị quá tải vì những tham số do dữ liệu không đáng tin điều khiển.

Trong module **Security Cryptography Password Hashing**, mục tiêu là **lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành salt, work factor, rehash, bảo vệ luồng đăng nhập. Bài này tập trung vào một quyết định có ảnh hưởng lâu dài: **chọn và sử dụng thư viện password hashing đúng cách**, thay vì tự viết thuật toán hoặc chỉ sao chép một ví dụ `hash()`.

Nguyên tắc định hướng: **ưu tiên API cấp cao dành riêng cho mật khẩu, thư viện được duy trì và có thể kiểm thử, định dạng verifier tự mô tả, cấu hình chi phí được đo trên hạ tầng thực**, cùng chính sách nâng cấp và xử lý lỗi rõ ràng. Không có một package hay bộ tham số tối ưu phổ quát cho mọi ngôn ngữ, nền tảng và yêu cầu tuân thủ.

## 1. Password hashing giải quyết vấn đề nào?

Khi người dùng đặt mật khẩu, ứng dụng cần lưu một **password verifier** để đối chiếu về sau, nhưng **không lưu mật khẩu bản rõ**. Đối thủ có thể đánh cắp CSDL hoặc backup rồi thử những mật khẩu ứng viên trên máy riêng; đây là **tấn công dò đoán ngoại tuyến** (*offline guessing*). Bộ đếm đăng nhập hoặc khóa tài khoản của máy chủ không giới hạn được số phép thử của đối thủ trên bản dump đó.

Một thư viện phù hợp sẽ hỗ trợ:

- **Salt riêng cho mỗi verifier:** thường do thư viện sinh ngẫu nhiên; salt không phải secret nhưng ngăn các bản ghi dùng chung chính xác một hash và làm các bảng tính trước kém hiệu quả.
- **Password KDF chuyên dụng:** tăng chi phí cho mỗi ứng viên đoán, thường bằng thời gian CPU, bộ nhớ hoặc cả hai.
- **Work factor cấu hình được:** điều chỉnh theo khả năng máy chủ, mức rủi ro và biến động phần cứng.
- **Verify an toàn:** xác minh từ chuỗi verifier đã lưu, tránh so sánh thủ công các chuỗi mật mã.
- **Định dạng/metadata rõ ràng:** đủ thông tin để kiểm tra verifier cũ và biết lúc nào cần rehash.
- **Xử lý lỗi rõ:** phân biệt mật khẩu không khớp với hash hỏng, tham số không hỗ trợ hoặc sự cố thư viện.

Mật khẩu vẫn đi qua bộ nhớ ứng dụng lúc đăng ký và xác minh; password hashing **không tự giải quyết** rò rỉ qua log, core dump, máy khách, reset token hoặc việc người dùng tái sử dụng mật khẩu.

### Password hashing không phải encryption

| Nhiệm vụ | Mục tiêu | Ví dụ primitive | Có phù hợp lưu password verifier? |
| --- | --- | --- | --- |
| **Password hashing** | Làm từng lần thử đoán mật khẩu tốn tài nguyên, với salt | Argon2id, scrypt, bcrypt, PBKDF2 cấu hình đúng | **Có** |
| **Hash thông thường** | Tạo digest nhanh, kiểm tra toàn vẹn hoặc làm chỉ mục | SHA-256, SHA-3 | **Không dùng trực tiếp** làm verifier mật khẩu |
| **Mã hóa đối xứng** | Có thể giải mã dữ liệu bằng khóa | AES-GCM, ChaCha20-Poly1305 | Không phải lựa chọn mặc định để lưu mật khẩu đăng nhập |
| **MAC/HMAC** | Xác thực tính toàn vẹn bằng khóa bí mật | HMAC-SHA-256 | Hữu ích trong cấu trúc có khóa, nhưng HMAC đơn lẻ không thay thế password KDF |
| **KDF cho khóa entropy cao** | Phân tách hoặc dẫn xuất khóa đã có entropy cao | HKDF | Không dùng HKDF trực tiếp để làm chậm đoán mật khẩu yếu |

Hash SHA-256 nhanh và không thể đảo ngược bằng một phép giải mã đơn giản, nhưng đối thủ có thể **thử rất nhiều ứng viên rồi so digest**. Vì thế, “hash không thể giải mã” không đồng nghĩa “hash phù hợp để lưu mật khẩu”.

## 2. Chọn thuật toán và chọn thư viện là hai quyết định khác nhau

**Thuật toán** xác định cách biến mật khẩu và tham số thành verifier. **Thư viện/API** quyết định cách lập trình viên thực hiện thuật toán ấy một cách an toàn, lưu metadata, xử lý phiên bản và lỗi.

```mermaid
flowchart TD
    A[Ứng dụng cần lưu và xác minh mật khẩu] --> B[Threat model và ràng buộc hệ thống]
    B --> C[Chọn thuật toán: Argon2id / scrypt / bcrypt / PBKDF2]
    C --> D[Đánh giá thư viện: API, bảo trì, supply chain, tương thích]
    D --> E[Thiết kế record và chính sách tham số]
    E --> F[Benchmark p50/p95/p99 + RAM + tải đồng thời]
    F --> G{Đạt yêu cầu bảo mật và vận hành?}
    G -->|Chưa| H[Điều chỉnh cấu hình hoặc phương án thư viện]
    H --> F
    G -->|Đạt| I[Triển khai canary, monitoring, verify và rehash]
```

Một thư viện có thể triển khai Argon2id nhưng chỉ cung cấp primitive thấp cấp, buộc đội phát triển tự sinh salt, tự encode và tự parse. Một thư viện khác có API `hash_password()`/`verify_password()` với định dạng chuẩn, nhưng không có đường nâng cấp hash. Không nên xem hai phương án là tương đương chỉ vì cả hai đều sử dụng Argon2id.

### Quy tắc chọn mặc định

Đối với hệ thống mới **không có ràng buộc đặc biệt**, nên ưu tiên một thư viện **Argon2id** có chất lượng, được bảo trì, hỗ trợ kiểm tra và nâng cấp tham số. Nếu môi trường có yêu cầu tuân thủ, tương thích legacy hoặc giới hạn tài nguyên, có thể chọn scrypt, bcrypt hoặc PBKDF2 sau khi đánh giá. **Ưu tiên Argon2id không đồng nghĩa bắt buộc chuyển mọi hệ thống legacy ngay lập tức** mà không kiểm thử.

## 3. So sánh Argon2id, scrypt, bcrypt và PBKDF2 khi chọn API

| Thuật toán | Đặc điểm cốt lõi | Tham số điển hình | Lưu ý khi đánh giá thư viện |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, kết hợp tính chất phù hợp cho password hashing | `m` (KiB), `t` (passes), `p` (lanes) | Có hỗ trợ **Argon2id** chứ không chỉ Argon2i/d? Có PHC format, `verify` và `needs_rehash`? |
| **scrypt** | Memory-hard, tăng chi phí bộ nhớ cho thử đoán | `N`, `r`, `p` | API có tự lưu salt/tham số? Có giới hạn RAM và xử lý lỗi `maxmem` đúng? |
| **bcrypt** | Password hash lâu đời, tương thích rộng, cost CPU tăng theo hệ số | Cost/log rounds | Giới hạn đầu vào thường gặp **72 byte**, biến thể `$2a$`/`$2b$`/`$2y$`; thư viện xử lý đầu vào quá dài thế nào? |
| **PBKDF2** | Dựa trên HMAC, được hỗ trợ rộng và có thể phù hợp môi trường tuân thủ | PRF/HMAC hash, iterations, salt, độ dài khóa | API có hỗ trợ HMAC-SHA-256 hoặc lựa chọn đã phê duyệt, định dạng record và constant-time compare? |

**Argon2id và scrypt** có chi phí bộ nhớ làm tăng khó khăn cho một số dạng song song hóa tấn công. **bcrypt và PBKDF2** chủ yếu cấu hình chi phí CPU. Không được so sánh các con số tham số giữa thuật toán như cùng một đơn vị: `time_cost=3` của Argon2id không bằng `cost=12` của bcrypt hay `iterations=300000` của PBKDF2.

### Argon2id

Điểm cộng khi lựa chọn thư viện: hỗ trợ variant **id**, phiên bản format rõ, quản lý salt an toàn, phân tích verifier để verify và rehash, giới hạn chi phí/memory trước khi nhận dữ liệu không tin cậy. Tham số `m` là bộ nhớ được cấu hình tính theo **KiB**, không phải mili giây; `p` là mức song song **bên trong một KDF**, khác số request chạy đồng thời.

### scrypt

Tham số `N` phải đáp ứng yêu cầu của thuật toán/implementation (thường là lũy thừa của hai). Một ước lượng cho vùng ROMix chính trong một nhánh là **`128 × N × r` byte**; bộ nhớ đỉnh của tiến trình còn phụ thuộc implementation, `p` và chi phí runtime. Thư viện có thể cung cấp primitive `scrypt(password, salt, ...)` nhưng **không cung cấp định dạng verifier có version sẵn**; khi đó cần lớp bao quản trị metadata và kiểm tra đầu vào.

### bcrypt

Nhiều implementation bcrypt theo lịch sử xử lý tối đa **72 byte đầu vào**; phiên bản thư viện có thể **từ chối** mật khẩu dài thay vì âm thầm cắt. Cần kiểm tra chính xác hành vi đang chạy, đặc biệt với mật khẩu Unicode UTF-8. Một chuỗi 40 ký tự tiếng Việt có thể vượt 72 byte dù số ký tự ít hơn 72. Không nên tự cắt chuỗi, tự áp dụng phép prehash tùy tiện hoặc lặng lẽ đổi quy tắc legacy khi nâng thư viện.

### PBKDF2

Thư viện cần cho phép lựa chọn **PRF/HMAC** và số vòng lặp theo chính sách. Việc thuật toán PBKDF2 được quy định trong tiêu chuẩn không có nghĩa **mọi cách gọi, mọi số vòng lặp hoặc mọi thư viện** đều thích hợp. Cấu hình phù hợp với tiêu chuẩn/tuân thủ phải dựa trên yêu cầu tổ chức và tài liệu phiên bản đang được dùng; **đừng ghi cứng một ngưỡng vòng lặp vĩnh viễn** rồi bỏ qua việc xem xét định kỳ.

## 4. Ưu tiên API cấp cao thay vì primitive thấp cấp

So sánh hai kiểu giao diện:

```text
API cấp thấp (cần rất nhiều việc ứng dụng tự làm):
    derive(password_bytes, salt, cost) -> raw_bytes

API cấp cao dành cho password hashing:
    create_verifier(password) -> encoded_verifier
    verify_password(encoded_verifier, candidate) -> match / mismatch
    needs_rehash(encoded_verifier, current_policy) -> bool
```

API cấp cao tốt nên:

1. Tự dùng **CSPRNG** sinh salt riêng cho mỗi lần tạo hash.
2. Trả một **encoded verifier** có thuật toán, phiên bản, cost, salt và digest.
3. Có đường verify dùng **metadata trong bản ghi đã lưu**, không giả định mọi tài khoản cùng cost hiện tại.
4. Cung cấp **phát hiện hash cần nâng cấp** hoặc đủ API để lập trình viên kiểm tra an toàn.
5. Nêu rõ các lỗi **mismatch / invalid format / unsupported variant / resource failure**.
6. Không yêu cầu so sánh digest bằng toán tử chuỗi thông thường.
7. Có kiểm tra phạm vi tham số khi hash và khi parse verifier đã lưu.
8. Có ví dụ dành riêng cho password hashing, không chỉ API KDF dùng chung.

**Không bao giờ tự sinh salt từ email, user ID hoặc timestamp** để “lúc đăng nhập tính lại cho tiện”. Salt đúng là giá trị ngẫu nhiên riêng được lưu cạnh verifier và dùng lại trong `verify`.

Một API gọi là `hash` chưa chắc an toàn cho mật khẩu: cần đọc tài liệu để biết đó là **password hashing API** hay **general-purpose fast hash API**.

## 5. Định dạng lưu trữ: yếu tố quyết định khả năng sống lâu

Một thư viện tốt phải hỗ trợ vòng đời hàng năm của tài khoản. Mật khẩu không thể được “hash lại từ hash cũ” theo cách thông thường khi chưa có mật khẩu gốc, nên định dạng lưu có vai trò rất lớn.

Ví dụ định dạng tự mô tả phổ biến của Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Đây là **mẫu cấu trúc minh họa**, không phải verifier dùng để xác minh một mật khẩu thật. Các thành phần gồm:

| Thành phần | Mục đích |
| --- | --- |
| `argon2id` | Nhận diện thuật toán/variant |
| `v=19` | Phiên bản thuật toán được biểu diễn |
| `m=65536,t=3,p=1` | Tham số tạo verifier |
| Salt | Giá trị ngẫu nhiên, không cần bảo mật, cần lưu để verify |
| Digest | Kết quả của password KDF theo tham số và input |

Trong hệ thống hỗ trợ nhiều thuật toán legacy, nên có cơ chế **định tuyến theo định dạng được nhận diện và nằm trong allowlist**. Ví dụ, một cột `password_hash` có thể chứa PHC string Argon2id hoặc một định dạng bcrypt legacy đã được phê duyệt.

**Không tin bất kỳ chuỗi hash nào cũng an toàn để parse.** Nếu CSDL bị sửa hoặc endpoint chấp nhận hash do client gửi, tham số cost/memory có thể quá lớn, gây DoS. Lớp verify cần hạn chế thuật toán, phiên bản, giá trị tham số và độ dài input/record trước khi cho phép cấp phát tài nguyên. Nếu thư viện high-level không hỗ trợ giới hạn này, cần một parser/validator đã được review hoặc ranh giới dữ liệu thích hợp.

### Có nên tự nghĩ ra format riêng?

Khi thư viện cung cấp PHC hoặc định dạng chuẩn tương thích, **ưu tiên dùng nguyên định dạng đó**. Nếu buộc phải lưu record riêng cho PBKDF2/scrypt vì API thấp cấp, cần ghi rõ **version, PRF, iterations, salt, digest length, encoding**; validate nghiêm ngặt và lưu tài liệu/fixture kiểm thử xuyên phiên bản.

Không dựa vào việc “code hiện nay biết cost” để bỏ metadata: tài khoản cũ có thể được tạo bởi một phiên bản khác.

## 6. Checklist đánh giá an toàn và vòng đời thư viện

| Tiêu chí | Câu hỏi xác minh trước khi phê duyệt |
| --- | --- |
| **Thiết kế mật mã** | Có dùng triển khai Argon2id/scrypt/bcrypt/PBKDF2 được biết đến và phù hợp, thay vì thuật toán tự sáng tạo? |
| **API cấp cao** | Có hash/verify/rehash, salt và format an toàn? |
| **Bảo trì** | Có bản phát hành, quy trình sửa lỗi, issue/security advisory và người chịu trách nhiệm rõ? |
| **Phụ thuộc native** | Có thư viện C/Rust/OpenSSL bên dưới, ABI/FFI, vùng nhớ native và bản build cho kiến trúc của mình? |
| **Hành vi lỗi** | Có phân biệt mismatch, invalid hash, unsupported parameters và lỗi tài nguyên? |
| **Độ an toàn với input** | Unicode UTF-8, byte limit, NUL, mật khẩu rỗng/quá dài được định nghĩa ra sao? |
| **Interoperability** | Có fixture để verify hash tạo từ ngôn ngữ/phiên bản khác? |
| **Supply chain** | Có nguồn phân phối đáng tin, lockfile, SBOM hoặc công cụ theo dõi CVE và quyền cập nhật? |
| **Quan sát tài nguyên** | Có cách benchmark CPU, memory, latency và concurrency trên production-like environment? |
| **Policy upgrade** | Hệ thống phát hiện cost/variant cũ và thay verifier không gián đoạn ra sao? |
| **Tuân thủ** | Yêu cầu tiêu chuẩn hoặc FIPS có áp dụng không? Có được đáp ứng ở **implementation và môi trường thực tế** không? |
| **Khôi phục sự cố** | Có rollback an toàn, lưu hash legacy, quy trình reset và theo dõi migration? |

Một package có hàng triệu lượt tải **không mặc nhiên an toàn**; một package mới có API đẹp **không mặc nhiên đã được kiểm chứng**. Đánh giá dựa trên triển khai, khả năng kiểm thử, chuỗi cung ứng và đội ngũ vận hành của chính sản phẩm.

### Quy trình phê duyệt thư viện

```mermaid
flowchart TD
    A[Liệt kê thư viện ứng viên] --> B[Kiểm tra thuật toán, variant và API]
    B --> C[Kiểm tra nguồn, bản phát hành, CVE và giấy phép]
    C --> D[Kiểm tra format và test vectors]
    D --> E[Benchmark trên hạ tầng đại diện]
    E --> F[Kiểm thử input, legacy, lỗi và abuse]
    F --> G{Đạt yêu cầu?}
    G -->|Không| H[Loại hoặc yêu cầu khắc phục]
    G -->|Có| I[Pin dependency, tài liệu policy, canary]
    I --> J[Theo dõi bảo mật và nâng cấp định kỳ]
```

Không cần tự kiểm định mật mã của một implementation từ đầu, nhưng phải biết **mình đang giao quyền bảo vệ verifier cho thành phần nào, phiên bản nào và đường build nào**.

## 7. Gợi ý hệ sinh thái theo ngôn ngữ lập trình

Bảng dưới đây là **điểm khởi đầu để tìm API**, không phải danh sách chứng nhận phiên bản hiện tại. Trước khi áp dụng cần kiểm tra tài liệu, trạng thái bảo trì, hỗ trợ thuật toán và ràng buộc cụ thể của phiên bản.

| Môi trường | Hướng API/thư viện để đánh giá | Điều cần xác minh |
| --- | --- | --- |
| **Python** | `argon2-cffi` / `PasswordHasher` cho Argon2id; `hashlib.scrypt`, `hashlib.pbkdf2_hmac` ở mức primitive; thư viện bcrypt được duy trì | API high-level, PHC format, ngoại lệ, cost và giới hạn bcrypt theo version |
| **Node.js** | Package Argon2 có bảo trì hoặc `node:crypto` cho scrypt/PBKDF2; API bcrypt nếu legacy | Native addon/ABI, async worker, salt/encoded hash, cost, giới hạn RAM |
| **PHP** | `password_hash` / `password_verify` / `password_needs_rehash` khi runtime hỗ trợ thuật toán mong muốn | `PASSWORD_ARGON2ID` có sẵn và được build phù hợp? Cost options, phiên bản PHP |
| **Java / JVM** | Framework password encoder đáng tin hoặc thư viện Argon2id chuyên dụng; JCA cho PBKDF2 khi cần | Provider, phiên bản, encoding bytes, format, legacy và compliance |
| **.NET** | Password hasher của framework phù hợp hoặc library Argon2id được đánh giá | Thuật toán đang dùng, PRF/iterations, format, memory-hard khi yêu cầu |
| **Go** | Các primitive trong `golang.org/x/crypto`, kết hợp lớp quản lý verifier được review | Salt, PHC/record format, compare, giới hạn tham số, context/concurrency |
| **Rust** | Thư viện Argon2 có hỗ trợ password-hash format và nguồn RNG thích hợp | Variant, zeroization caveat, version, feature flags, policy upgrade |

Ví dụ, `hashlib.pbkdf2_hmac` là primitive tốt để thực hiện PBKDF2 theo tham số đã chọn, **nhưng không tự trả một chuỗi verifier có salt và iteration count**. Nếu dùng trực tiếp, đội phát triển phải đảm nhiệm nhiều trách nhiệm mà một wrapper password hashing cấp cao có thể cung cấp.

**Không áp dụng lời khuyên “phải dùng thư viện X” khi chưa biết runtime và yêu cầu của sản phẩm.** Tính năng của package hoặc phiên bản được hỗ trợ có thể thay đổi, vì vậy phải xác minh ở thời điểm triển khai.

## 8. Ví dụ Python: Argon2id bằng API high-level

Ví dụ sau dùng `argon2-cffi` và một cấu hình **chỉ để minh họa**, không phải giá trị được khuyến nghị cho mọi máy chủ:

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerifyStatus(Enum):
    PASSWORD_OK = "password_ok"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    replacement_hash: str | None = None


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: ví dụ 64 MiB
    time_cost=3,       # Ví dụ 3 passes
    parallelism=1,     # Lanes trong một phép KDF
)

MAX_NEW_PASSWORD_BYTES = 1024


def create_verifier(new_password: str) -> str:
    if not isinstance(new_password, str):
        raise ValueError("Password must be Unicode text")
    if len(new_password.encode("utf-8")) > MAX_NEW_PASSWORD_BYTES:
        raise ValueError("Password exceeds input policy")

    # Trước hàm này, sản phẩm còn phải áp dụng chính sách
    # độ dài, blocklist bị lộ và các điều kiện đăng ký khác.
    # Library tự tạo salt mới và trả chuỗi encoded verifier.
    return hasher.hash(new_password)


def verify_existing(candidate: str, stored_hash: str) -> VerifyResult:
    # Minh họa chỉ hỗ trợ bản ghi Argon2id đã được kiểm soát.
    # Production phải validate cả PHC parameters, version
    # và size caps trước khi cho verifier tốn RAM/CPU.
    if not isinstance(stored_hash, str):
        return VerifyResult(VerifyStatus.UNAVAILABLE)
    if not stored_hash.startswith("$argon2id$"):
        return VerifyResult(VerifyStatus.UNAVAILABLE)

    try:
        matched = hasher.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return VerifyResult(VerifyStatus.MISMATCH)
    except (InvalidHashError, VerificationError, ValueError):
        return VerifyResult(VerifyStatus.UNAVAILABLE)

    if not matched:
        return VerifyResult(VerifyStatus.MISMATCH)

    # Chỉ rehash SAU KHI password đã được xác minh đúng.
    try:
        if hasher.check_needs_rehash(stored_hash):
            replacement = hasher.hash(candidate)
            return VerifyResult(VerifyStatus.PASSWORD_OK, replacement)
    except (InvalidHashError, VerificationError, ValueError):
        return VerifyResult(VerifyStatus.UNAVAILABLE)

    return VerifyResult(VerifyStatus.PASSWORD_OK)


test_password = "Passphrase thử nghiệm không dùng cho tài khoản thật"
record = create_verifier(test_password)
assert record.startswith("$argon2id$")
assert verify_existing(test_password, record).status is VerifyStatus.PASSWORD_OK
assert verify_existing("sai mật khẩu", record).status is VerifyStatus.MISMATCH
```

### Những lựa chọn đúng trong ví dụ

- `PasswordHasher.hash()` tự tạo **salt riêng** mỗi lần; không lưu `test_password` trong CSDL.
- `verify()` đọc thuật toán/salt/cost từ **verifier đã lưu** để kiểm tra.
- `check_needs_rehash()` giúp phát hiện một bản ghi không còn khớp cấu hình hiện hành.
- Kết quả **mismatch** được tách khỏi **unavailable**. Hash hỏng, thư viện lỗi hoặc định dạng không hỗ trợ **không** được coi là sai mật khẩu bình thường.
- `PASSWORD_OK` chỉ là kết luận của **bước password**. Ứng dụng còn phải hoàn thành MFA, trạng thái tài khoản và các chính sách phiên trước khi cấp quyền đầy đủ.

### Những việc ví dụ chưa làm

Đây là **mã giáo dục**, không phải endpoint production hoàn chỉnh. Nó chưa triển khai CSDL, rate limiting, dummy verifier chống enumeration, bảo vệ secret, transaction cập nhật hash, các input policy version của tài khoản cũ hoặc **giới hạn chặt cost khi parse PHC**. Cần bổ sung các lớp đó trước khi sử dụng trực tiếp.

**Không dùng cùng giới hạn độ dài mới để tự động từ chối mọi mật khẩu legacy ở bước verify** nếu hệ thống trước đây đã chấp nhận chúng. Chính sách encoding/normalization và biến thể bcrypt cũ phải được quản lý theo phiên bản để tránh khóa người dùng hợp lệ.

## 9. PHP: những tính năng API cao cấp nên tìm kiếm

Nhiều môi trường cung cấp API password hashing sẵn trong runtime/framework. Ví dụ minh họa PHP khi bản runtime đã có hỗ trợ Argon2id:

```php
<?php

$policy = [
    'memory_cost' => 65536, // KiB, ví dụ 64 MiB
    'time_cost' => 3,
    'threads' => 1,
];

// $newPassword và $candidate đến từ luồng HTTP đã được bảo vệ,
// kiểm soát input, blocklist và không ghi bí mật vào log.
$newPassword = "Passphrase kiểm thử";
$encoded = password_hash($newPassword, PASSWORD_ARGON2ID, $policy);

if ($encoded === false) {
    throw new RuntimeException('Unable to hash password');
}

$candidate = "Passphrase kiểm thử";
if (password_verify($candidate, $encoded)) {
    // Mật khẩu đúng; chưa cấp quyền nếu vẫn cần MFA.
    if (password_needs_rehash($encoded, PASSWORD_ARGON2ID, $policy)) {
        $newEncoded = password_hash($candidate, PASSWORD_ARGON2ID, $policy);
        // Cập nhật CSDL có điều kiện nếu $newEncoded hợp lệ.
    }
}
```

Điều đáng học không phải cú pháp PHP cụ thể, mà là **bộ ba thao tác `hash / verify / needs_rehash`**. Trước khi dùng cần kiểm tra phiên bản PHP có hỗ trợ `PASSWORD_ARGON2ID`, cách báo lỗi, cấu hình chi phí và cách framework tích hợp session/MFA.

Trong production, nếu dùng PHP hoặc nền tảng khác có thư viện cấp cao, **không tự thay bằng một hàm SHA-256 tự viết** chỉ vì ít dòng code hơn.

## 10. API thấp cấp: minh họa PBKDF2 và trách nhiệm bổ sung

Một số sản phẩm dùng PBKDF2 vì phải tương thích hệ thống cũ hoặc đáp ứng yêu cầu được phê duyệt. Trong Python, `hashlib.pbkdf2_hmac()` chỉ tạo **derived bytes** theo input. Ứng dụng cần quản lý record, iteration count, salt, digest và verify.

Ví dụ dưới đây **minh họa một record version cố định**, không đề xuất tạo định dạng mới nếu có thư viện/framework được kiểm chứng đã cung cấp sẵn:

```python
import hashlib
import hmac
import secrets

PBKDF2_PRF = "sha256"
CURRENT_ITERATIONS = 450_000  # Ví dụ minh họa; không phải chuẩn vĩnh viễn
MAX_ACCEPTED_ITERATIONS = 1_000_000
SALT_BYTES = 16
DERIVED_BYTES = 32


def make_pbkdf2_record(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac(
        PBKDF2_PRF,
        password.encode("utf-8"),
        salt,
        CURRENT_ITERATIONS,
        dklen=DERIVED_BYTES,
    )
    return (
        f"pbkdf2-sha256$"
        f"{CURRENT_ITERATIONS}$"
        f"{salt.hex()}$"
        f"{derived.hex()}"
    )


def verify_pbkdf2_record(candidate: str, record: str) -> bool:
    # Parser minh họa: giới hạn sớm trước khi tách/parse.
    if not isinstance(candidate, str) or not isinstance(record, str):
        raise ValueError("Invalid password or PBKDF2 record type")
    if len(record) > 150:
        raise ValueError("PBKDF2 record is too large")
    parts = record.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2-sha256":
        raise ValueError("Unsupported PBKDF2 record")

    iterations_text, salt_hex, derived_hex = parts[1:]
    if (
        len(iterations_text) > 7
        or not iterations_text.isascii()
        or not iterations_text.isdecimal()
    ):
        raise ValueError("Invalid iterations")
    iterations = int(iterations_text)
    if not 1 <= iterations <= MAX_ACCEPTED_ITERATIONS:
        raise ValueError("Cost is out of policy bounds")
    if len(salt_hex) != SALT_BYTES * 2:
        raise ValueError("Invalid salt length")
    if len(derived_hex) != DERIVED_BYTES * 2:
        raise ValueError("Invalid digest length")
    hex_chars = set("0123456789abcdef")
    if any(ch not in hex_chars for ch in salt_hex + derived_hex):
        raise ValueError("Non-canonical hexadecimal encoding")

    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(derived_hex)
    actual = hashlib.pbkdf2_hmac(
        PBKDF2_PRF,
        candidate.encode("utf-8"),
        salt,
        iterations,
        dklen=DERIVED_BYTES,
    )
    return hmac.compare_digest(actual, expected)


record = make_pbkdf2_record("Mật khẩu kiểm thử dài và riêng")
assert verify_pbkdf2_record("Mật khẩu kiểm thử dài và riêng", record)
assert not verify_pbkdf2_record("Sai mật khẩu", record)
```

### Bài học từ API primitive

Chỉ trong một ví dụ nhỏ đã cần **salt CSPRNG, version, PRF, iterations, encoding, giới hạn cost, decode, so sánh constant-time và lỗi record**. Một thư viện high-level được thiết kế tốt giúp giảm những nghĩa vụ này.

Ví dụ cố tình giới hạn iterations tối đa để tránh dữ liệu sai gây tính toán vô hạn, nhưng **giới hạn nào phù hợp phải theo chính sách hỗ trợ dữ liệu legacy**. Nếu đặt max quá thấp, các verifier hợp lệ với cost cao hơn có thể bị từ chối. Nếu quá cao hoặc không giới hạn, một record bị sửa có thể gây tiêu tốn CPU.

Không coi `compare_digest` là biện pháp bảo đảm **thời gian phản hồi HTTP hoàn toàn đồng đều**. Nó chỉ giúp tránh kiểu so sánh digest làm lộ sự khác biệt từng byte; account lookup, KDF cost, dummy hash, rate limiting và MFA vẫn có thể tạo timing side channel.

## 11. Xử lý mật khẩu Unicode và giới hạn đầu vào

**Một thư viện tốt nhưng chính sách byte không nhất quán vẫn gây sự cố.** Ví dụ mật khẩu chứa tiếng Việt có dấu có thể được biểu diễn bằng nhiều chuỗi Unicode tương đương về mặt hiển thị.

Các quyết định cần ghi rõ:

- Ứng dụng giữ nguyên chuỗi Unicode thành UTF-8 hay **chuẩn hóa NFC rồi UTF-8**?
- Quy tắc có áp dụng **giống nhau khi tạo và khi verify** không?
- Chính sách có giới hạn theo **số codepoint, grapheme hay byte UTF-8**? Backend phải dùng đúng cách tính đã công bố.
- Password manager có thể dán chuỗi với khoảng trắng đầu/cuối hoặc ký tự ngoài ASCII không?
- Tài khoản legacy đã dùng quy tắc khác sẽ được xác minh và nâng cấp thế nào?

**Không tự ý `trim()`, đổi chữ thường, bỏ dấu hoặc cắt byte** để “làm sạch” password, vì có thể làm nhiều mật khẩu khác nhau thành cùng một giá trị hoặc làm người dùng không đăng nhập được nữa.

Đối với bcrypt, giới hạn 72 byte và hành vi với input quá dài phụ thuộc implementation/phiên bản. Nếu phải hỗ trợ mật khẩu dài, **không tự nối thêm SHA-256 như một mẹo chung** mà chưa thiết kế/vận hành chuẩn tương thích, phân định prehash domain và xử lý legacy. Một lựa chọn dễ quản lý hơn cho hệ thống mới thường là thuật toán hỗ trợ mật khẩu dài theo chính sách, như Argon2id.

### Vấn đề nul byte và chuỗi nhị phân

Một số API native hoặc biến thể legacy có cách xử lý `\\0` khác nhau. Khi chuyển qua FFI/ngôn ngữ, cần **kiểm thử mật khẩu chứa NUL nếu input policy cho phép**, tránh trường hợp thư viện cắt sớm hoặc encoding thay đổi. Không tự tin rằng mọi wrapper bcrypt có cùng hành vi.

## 12. Pepper và thư viện password hashing

**Salt** thường được thư viện lưu cùng verifier và không phải secret. **Pepper** là khóa/bí mật bổ sung được giữ **tách khỏi CSDL**, ví dụ trong secret manager hoặc HSM, và phải có kế hoạch xoay vòng.

Khi có yêu cầu pepper, cần quyết định rõ vị trí xử lý:

| Vị trí | Ý tưởng | Rủi ro cần quản lý |
| --- | --- | --- |
| **HMAC trước password KDF** | Tạo dữ liệu trung gian từ password và khóa bí mật rồi đưa vào KDF | Encoding, domain separation, key version và tương thích khi rotation |
| **HMAC bảo vệ verifier sau KDF** | Thêm kiểm tra bằng khóa bí mật cho dữ liệu lưu | Không thể thay thế bước KDF, cần thiết kế verify và record chính xác |
| **Dùng HSM/secret manager để giữ khóa** | Tránh lưu pepper cạnh password DB | Latency, availability, IAM, audit, cache và quy trình khôi phục |

**Không gọi một chuỗi tĩnh trong code là salt.** Không lấy pepper để thay salt ngẫu nhiên riêng; cả hai phục vụ mục đích khác nhau. Nếu pepper không còn truy cập được, không “bỏ qua pepper để đăng nhập” vì sẽ tạo đường xác minh yếu hoặc không nhất quán.

Chọn thư viện còn cần xem nó có chấp nhận **dữ liệu binary**, xử lý encoding rõ ràng và cung cấp API không vô tình log/copy secret quá mức hay không. Nếu wrapper chỉ nhận chuỗi, việc nhét bytes HMAC vào chuỗi Unicode tùy tiện có thể làm hỏng dữ liệu hoặc thay đổi byte; cần thiết kế một encoding ổn định và được kiểm thử.

## 13. Benchmark work factor trước khi chốt cấu hình

Không thể chốt cost bằng cách sao chép một con số trên blog hoặc lấy tốc độ laptop của kỹ sư. Cần benchmark **trên hạ tầng đại diện production**, với cùng phiên bản thư viện, CPU quota, RAM limit và concurrency.

### Những phép đo khác nhau

| Phép đo | Câu hỏi |
| --- | --- |
| **Hash time** | Tạo verifier khi đăng ký/đổi/reset mất bao lâu? |
| **Verify time** | Đăng nhập đúng hoặc sai mất bao lâu ở tầng password KDF? |
| **p50/p95/p99 toàn API** | Người dùng chờ bao lâu, gồm queue/DB/MFA/session? |
| **Peak RSS/native memory** | Argon2id/scrypt chiếm bao nhiêu RAM thực tế? |
| **KDF concurrency** | Có bao nhiêu phép hash/verify đang chạy cùng lúc? |
| **CPU throttle/queue wait** | Hệ thống chậm do compute hay thiếu slot? |
| **Legacy verify + rehash** | Một lượt đăng nhập nâng cấp hash tốn chi phí gấp thêm bao nhiêu? |
| **Tỷ lệ 429/503 và lỗi KDF** | Admission control và khả năng sẵn sàng có ổn không? |

Ví dụ một cấu hình Argon2id có `m=65536` dùng **64 MiB** theo memory cost; nếu 12 phép verify chạy đồng thời, riêng bộ nhớ cấu hình đã khoảng:

\[
12 \times 64\ \mathrm{MiB} = 768\ \mathrm{MiB}.
\]

Đây chưa phải tổng RSS thực tế: runtime, native buffers, request và container đều dùng thêm RAM. Không lấy `p=1` của Argon2id để kết luận chỉ có một request KDF đang chạy.

### Bảng kết quả hoàn toàn giả định

| Cấu hình minh họa | p50 verify | p95 verify | Bộ nhớ cấu hình | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| Argon2id m=32 MiB, t=2, p=1 | 70 ms | 90 ms | 32 MiB/KDF | Cần đánh giá threat model |
| Argon2id m=64 MiB, t=3, p=1 | 170 ms | 220 ms | 64 MiB/KDF | Tăng CPU và RAM so với hàng trên |
| Argon2id m=128 MiB, t=3, p=1 | 310 ms | 410 ms | 128 MiB/KDF | Cần giới hạn concurrency kỹ hơn |

**Các số thời gian chỉ là giả định để học cách phân tích, không phải benchmark đo được, SLO hay khuyến nghị cấu hình.** Độ trễ thực phụ thuộc phần cứng/OS/library và tải; phải chạy đo thực tế trước quyết định.

## 14. Python: benchmark Argon2id cô lập và giới hạn kết luận

Ví dụ dùng `time.perf_counter_ns` để đo lặp lại một verifier **tổng hợp**, không lấy mật khẩu thật từ log:

```python
import math
import secrets
import statistics
import time

from argon2 import PasswordHasher, Type


def nearest_rank(samples: list[float], percentile: int) -> float:
    if not samples or not 1 <= percentile <= 100:
        raise ValueError("Invalid percentile")
    values = sorted(samples)
    index = math.ceil(len(values) * percentile / 100) - 1
    return values[index]


def benchmark_argon2_verify(
    memory_kib: int = 65536,
    passes: int = 3,
    lanes: int = 1,
    samples: int = 30,
) -> dict:
    if samples < 10:
        raise ValueError("Need more samples")
    ph = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_kib,
        time_cost=passes,
        parallelism=lanes,
    )
    password = secrets.token_urlsafe(24)
    stored = ph.hash(password)

    for _ in range(3):
        assert ph.verify(stored, password)  # warm-up

    observed_ms: list[float] = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        assert ph.verify(stored, password)
        observed_ms.append(
            (time.perf_counter_ns() - start) / 1_000_000
        )

    return {
        "m_kib": memory_kib,
        "t": passes,
        "p": lanes,
        "samples": samples,
        "mean_ms": round(statistics.mean(observed_ms), 2),
        "p50_ms": round(nearest_rank(observed_ms, 50), 2),
        "p95_ms": round(nearest_rank(observed_ms, 95), 2),
        "p99_ms": round(nearest_rank(observed_ms, 99), 2),
    }


if __name__ == "__main__":
    print(benchmark_argon2_verify())
```

**Giới hạn:** 30 mẫu không đủ kết luận p99 production; percentile nearest-rank có thể gần mẫu lớn nhất. Code chỉ đo KDF tuần tự trên một tiến trình, **không đo HTTP, DB, KDF queue, MFA hoặc tải song song**. Memory cost là thông số thuật toán, không thay cho đo peak RSS của OS/container. Cần kiểm thử tải có giới hạn và đo các cấu hình được phê duyệt.

Với bcrypt/PBKDF2/scrypt, thay bằng API phù hợp rồi đo trên cùng hạ tầng, **không kết luận thuật toán mạnh hơn chỉ vì một phép verify trên CPU hiện tại chạy chậm hơn**. Mô hình dò đoán ngoại tuyến còn phụ thuộc đặc tính song song hóa và phần cứng của đối thủ.

## 15. Chọn công suất: bảo vệ API trước KDF đắt đỏ

Một password KDF được cấu hình đúng có chi phí đáng kể. Nếu request không giới hạn, một bot có thể gửi hàng nghìn lần thử đến tài khoản tồn tại hoặc các định danh ngẫu nhiên. Dù ứng dụng dùng **dummy verifier** để giảm timing enumeration, nó vẫn có thể buộc máy chủ thực hiện KDF.

Thiết kế cần:

- **Rate limiting trước thao tác tốn kém** theo nhiều tín hiệu phù hợp, không chỉ khóa cứng theo tài khoản.
- **KDF concurrency cap** dựa trên CPU/RAM thực tế; hàng đợi có giới hạn và thời gian chờ tối đa.
- **Admission control** khi dịch vụ đã bão hòa; không cố tăng worker tới mức OOM.
- **Phân loại HTTP 401/429/503**: mismatch khác rate limit và lỗi không thể verify.
- **Giới hạn byte đầu vào**, verifier format, công suất và các tham số KDF nằm trong bản ghi.
- **Monitoring** active KDF, latency, queue, memory, số hash cần rehash và KDF errors.

**Không giảm tham số cost theo từng request khi cao điểm**, không chuyển sang SHA-256 fallback và không bỏ pepper/MFA khi phụ thuộc bị lỗi. Quá tải phải được xử lý bằng quota/công suất/phản hồi dịch vụ, không bằng việc thay đổi âm thầm độ an toàn của password verifier.

### Không nhầm “async” với miễn phí tài nguyên

Một API Node/Python bất đồng bộ có thể tránh chặn event loop, nhưng phép KDF vẫn dùng CPU/RAM ở worker hoặc native thread. Khi chọn thư viện, kiểm tra nó chạy ở đâu, giới hạn bao nhiêu tác vụ, có giữ buffer nào và có gây memory pressure khi 1.000 request đồng thời không.

## 16. Verify và rehash: nâng cấp mà không phá dữ liệu cũ

Thư viện được chọn phải hỗ trợ **vòng đời lâu dài**. Một ngày nào đó bạn cần tăng work factor hoặc chuyển bcrypt/PBKDF2 sang Argon2id, nhưng không có mật khẩu bản rõ của người dùng cũ.

Quy trình thường dùng:

1. Đọc verifier của account và **nhận diện định dạng nằm trong allowlist**.
2. Xác minh mật khẩu ứng viên với **thuật toán và tham số cũ** đã lưu.
3. Nếu không khớp, trả lỗi xác thực chung; **không rehash**.
4. Nếu khớp, kiểm tra bản ghi có cần **chuyển thuật toán/cost/encoding policy** không.
5. Tạo hash mới từ **mật khẩu vừa được nhập và xác minh đúng** bằng thuật toán/cost hiện hành, salt mới.
6. **Cập nhật có điều kiện** để không ghi đè một lần đổi mật khẩu xảy ra đồng thời.
7. Tiếp tục MFA và cấp phiên theo chính sách; việc password đúng không đồng nghĩa hoàn tất xác thực.

```mermaid
flowchart TD
    A[Đọc encoded verifier] --> B{Định dạng thuộc allowlist?}
    B -->|Không| C[AUTH_UNAVAILABLE / xử lý account]
    B -->|Có| D[Verify theo thuật toán + tham số đã lưu]
    D --> E{Mật khẩu đúng?}
    E -->|Không| F[AUTH_FAILED chung]
    E -->|Có| G{Cần rehash?}
    G -->|Không| H[Tiếp tục MFA / chính sách phiên]
    G -->|Có| I[Hash mật khẩu vừa nhập với cost hiện tại và salt mới]
    I --> J[CAS update không ghi đè thay đổi đồng thời]
    J --> H
```

### Ví dụ cập nhật có điều kiện (CAS)

```sql
-- Pseudocode SQL: chỉ ghi hash mới nếu record vẫn là hash đã verify.
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :verified_old_hash;
```

Ứng dụng phải kiểm tra số hàng bị cập nhật. Nếu bằng 0, **không ép ghi đè**: có thể password đã được đổi trên thiết bị khác. Với schema có `password_version`, có thể CAS trên version thay vì so chuỗi; cần thiết kế transaction phù hợp.

**Không hash chuỗi verifier cũ rồi coi đó là nâng cấp mật khẩu**. Không thể từ hash cũ tạo Argon2id verifier tương đương với mật khẩu gốc một cách trực tiếp. Nếu người dùng không đăng nhập và hệ thống cần bỏ thuật toán cũ, có thể yêu cầu đặt lại mật khẩu bằng luồng khôi phục an toàn.

### Đừng quên “người dùng không bao giờ đăng nhập”

Rehash-on-login chỉ nâng cấp những tài khoản có lần đăng nhập hợp lệ. Cần theo dõi tỷ lệ hash legacy còn tồn tại, thời gian giữ hỗ trợ thuật toán cũ, ràng buộc chính sách và phương án reset. Không xóa code verify legacy trước khi có kế hoạch cho người dùng còn các bản ghi ấy.

## 17. Kịch bản nhiều ngôn ngữ và di chuyển dữ liệu

Một tổ chức có thể đăng ký tài khoản bằng Node.js, xác minh bằng Java, rồi chuyển service đăng nhập sang Python. Dùng cùng tên thuật toán **không bảo đảm tự động tương thích**.

Phải kiểm tra:

| Thành phần | Câu hỏi liên thông |
| --- | --- |
| Input bytes | Cùng UTF-8/normalization? Mật khẩu chứa emoji, NUL hoặc khoảng trắng được xử lý ra sao? |
| Algorithm variant | Argon2id đúng `v`? Bcrypt `$2b$`/`$2y$` có được chấp nhận không? |
| Tham số | Salt length, digest length, cost/iterations, `m/t/p` được parse giống nhau? |
| Encoding | Base64 có padding không, sử dụng base64 variant nào, hex chữ hoa/thường? |
| Record format | PHC string hoặc định dạng riêng có cùng cú pháp và version? |
| Exception | Mismatch và error được map khác nhau thế nào? |
| Pepper | Có cùng key ID, version và prehash/encoding rule không? |
| Nâng cấp | Nếu service A ghi cost mới, service B có verify được không? |

### Bộ test vectors liên thông

Tạo **tài khoản thử nghiệm** với mật khẩu tổng hợp đại diện:

- ASCII và nhiều khoảng trắng (đầu/cuối hoặc giữa chuỗi).
- Unicode tiếng Việt với dạng NFC/combining nếu chính sách hỗ trợ.
- Mật khẩu đúng tại giới hạn byte, vượt giới hạn và rất dài.
- Với bcrypt legacy: độ dài quanh mốc 72 byte theo hành vi phiên bản đang dùng.
- Bản ghi hash Argon2id với cost cũ và cost mới.
- Hash bị hỏng, thuật toán không hỗ trợ, tham số quá lớn.

Chạy cả hai hướng: **thư viện A tạo → thư viện B verify**, rồi B tạo → A verify, khi kiến trúc cần. Đừng dùng hash và mật khẩu của khách hàng thật làm fixture. Không tự đổi chính sách Unicode ngay trong lần nâng thư viện nếu chưa có kế hoạch migration.

## 18. Xử lý lỗi: bảo mật cả khi thư viện gặp sự cố

Một ứng dụng đăng nhập phải phân biệt:

| Kết quả nội bộ | Ý nghĩa | Phản hồi công khai thường phù hợp |
| --- | --- | --- |
| `PASSWORD_MISMATCH` | Mật khẩu ứng viên không khớp verifier | 401 với thông điệp đăng nhập chung |
| `ACCOUNT_NOT_FOUND` | Không có account phù hợp | **Cùng thông điệp** nếu cần chống enumeration |
| `HASH_FORMAT_INVALID` | Bản ghi không hợp lệ/có thể hỏng | Lỗi dịch vụ, không nói “mật khẩu sai” |
| `UNSUPPORTED_ALGORITHM` | Không có verifier tương thích với allowlist | Đường phục hồi/điều tra, không fail-open |
| `KDF_RESOURCE_FAILURE` | Không đủ RAM/CPU hoặc thư viện lỗi | Lỗi dịch vụ tạm thời, giám sát và giới hạn tải |
| `PEPPER_UNAVAILABLE` | Secret manager không cấp được khóa cần dùng | Lỗi dịch vụ, **không bỏ pepper** |
| `RATE_LIMITED` | Chưa chấp nhận attempt để verify | 429 khi quy tắc không tiết lộ tài khoản |
| `PASSWORD_MATCH_BUT_MFA_PENDING` | Mật khẩu đúng nhưng xác thực chưa hoàn tất | Chuyển thử thách MFA quyền hạn giới hạn |

**Không bắt mọi exception rồi trả `False`**: điều đó khiến đội vận hành nhầm hỏng CSDL với người dùng nhập sai, có thể kích hoạt account lockout và gây thêm sự cố. Cũng không trả stack trace, verifier, salt, pepper hoặc giá trị candidate qua API.

### Chống account enumeration

Nếu tên người dùng không tồn tại được trả ngay nhưng tên có thật phải chạy Argon2id, kẻ tấn công có thể suy ra account qua độ trễ. Một kỹ thuật là chạy **dummy verifier có cost hợp lý** ở nhánh không có account, kết hợp rate limiting và đường response tương đồng.

Nhưng dummy verifier có chi phí CPU/RAM thật: không thể mở vô hạn cho bot gửi email ngẫu nhiên. Với dữ liệu legacy có cost khác nhau, kỹ thuật này không bảo đảm các phân phối thời gian giống nhau tuyệt đối. Cần thử nghiệm nhiều mẫu và bảo vệ trước tải cao.

## 19. Supply chain: thư viện tốt hôm nay có thể thay đổi ngày mai

Chọn package chỉ là bước đầu. Rủi ro có thể xuất hiện khi:

- Wrapper được cập nhật nhưng native library phía dưới chưa được nâng.
- Bản build đổi compiler, ABI, OpenSSL/provider, kiến trúc CPU hoặc bộ cờ tối ưu.
- Package có bản vá lỗi nhưng lockfile/deployment vẫn giữ bản cũ.
- Dependency bị bỏ bảo trì, thay đổi người phát hành hoặc gặp sự cố supply chain.
- Một phiên bản mới thay hành vi mật khẩu quá dài, lỗi parse hoặc mặc định work factor.
- Bản build FIPS/tuân thủ không giống môi trường phát triển.
- Container image vẫn giữ thư viện dễ tổn thương dù package manager đã cập nhật.

### Quy trình cập nhật an toàn

1. Pin/lock phiên bản dependency theo cơ chế của ngôn ngữ.
2. Lưu SBOM hoặc danh sách thành phần ở mức đủ truy vết.
3. Theo dõi security advisories, CVE và thay đổi hành vi API.
4. Kiểm thử fixture hash/verify/rehash với password Unicode, legacy và cost khác nhau.
5. Đo lại performance, peak RSS, native worker và concurrency.
6. Deploy canary với quan sát `AUTH_UNAVAILABLE`, mismatch, p95/p99 và tỷ lệ rehash.
7. Có kế hoạch rollback bảo toàn khả năng verify những hash mới đã được ghi.

**Rollback không chỉ là quay lại image cũ**: nếu phiên bản mới bắt đầu phát hành hash với thuật toán/format mà phiên bản cũ không đọc được, rollback code có thể khiến một số người dùng không đăng nhập được. Trước khi bật định dạng mới, bảo đảm toàn bộ các phiên bản có thể chạy đồng thời đều **verify được hash mới**, hoặc có cơ chế rollout tuần tự tương thích.

## 20. Tuân thủ, FIPS và ràng buộc tổ chức

Một số sản phẩm có yêu cầu pháp lý hoặc tuân thủ khiến lựa chọn thuật toán/thư viện khác mặc định. Trong một số ngữ cảnh, **PBKDF2 với HMAC được phê duyệt** có thể phù hợp hơn về đường kiểm định so với Argon2id, dù Argon2id thường được ưu tiên vì đặc tính memory-hard khi có thể triển khai.

Những câu hỏi cần xác minh:

- Yêu cầu là **thuật toán được phép dùng** hay **module mật mã đã được kiểm định trong cấu hình hoạt động cụ thể**?
- Thư viện có phụ thuộc vào provider/implementation đang thuộc phạm vi chứng nhận không?
- Phiên bản, chế độ chạy, hệ điều hành và cách build có nằm trong phạm vi kiểm định không?
- PRF, số vòng lặp, độ dài salt/digest và API được cấu hình theo chính sách hiện hành không?
- Có plan nâng cost và lưu format để tương thích dài hạn không?

**Không suy rằng “gọi PBKDF2” tự động làm toàn bộ hệ thống FIPS-compliant**, và cũng không tự động tuyên bố mọi Argon2id đều được chấp nhận ở môi trường phải dùng một module mật mã xác định. Quyết định nên được đội an ninh/tuân thủ xác nhận bằng tài liệu của implementation và môi trường triển khai.

## 21. Kế hoạch thử nghiệm thư viện trước khi đưa vào production

| Nhóm kiểm thử | Ca thử | Kỳ vọng |
| --- | --- | --- |
| **Tạo hash** | Cùng mật khẩu tạo hai verifier | Khác nhau nhờ salt ngẫu nhiên |
| **Xác minh** | Mật khẩu đúng và sai | Kết quả phân biệt đúng, không cấp phiên khi sai |
| **Định dạng** | Hash hợp lệ, malformed, algorithm lạ | Không crash/fail-open, báo lỗi kỹ thuật phù hợp |
| **Chi phí** | Cost rất lớn hoặc tham số vượt allowlist | Từ chối trước khi cấp phát tài nguyên bất hợp lý |
| **Legacy** | Hash tạo bởi phiên bản cũ | Verify thành công theo policy legacy |
| **Rehash** | Verify đúng với cost cũ | Tạo hash mới/salt mới và CAS cập nhật an toàn |
| **Cạnh tranh** | Đổi mật khẩu đồng thời với rehash | Không ghi đè mật khẩu mới |
| **Unicode** | Tiếng Việt có dấu, emoji, khoảng trắng | Chính sách byte nhất quán khi hash/verify |
| **bcrypt** | 72 byte và hơn 72 byte | Hành vi đúng theo phiên bản được phê duyệt |
| **PBKDF2** | PRF/iterations/encoding khác nhau | Không lẫn định dạng hoặc dùng default sai |
| **scrypt** | N/r/p lớn, memory cap | Lỗi có kiểm soát, không OOM tùy tiện |
| **Argon2id** | m/t/p tăng dần, nhiều request đồng thời | Đo peak RSS, CPU và latency |
| **Account không tồn tại** | Sai định danh vs sai password | Hạn chế enumeration qua response/timing |
| **Lỗi backend** | DB/KMS/pepper unavailable | Không fail-open, không coi là mismatch |
| **MFA** | Password đúng nhưng MFA chưa hoàn tất | Không cấp session đầy đủ |
| **Observability** | Kiểm tra HTTP log/APM/crash reporting | Không ghi plaintext, pepper, token hoặc full verifier |
| **Nâng dependency** | A tạo hash, B đọc; B tạo, A đọc | Dữ liệu vẫn tương thích theo kế hoạch rollout |
| **Khôi phục tài khoản** | Reset password hợp lệ | Hash mới được tạo bằng policy hiện hành |

### Không kiểm thử bằng mật khẩu sản xuất

Chỉ dùng **mật khẩu và tài khoản tổng hợp**, không trích mật khẩu từ production logs, crash dump hoặc nội dung request thật. Với test tải, đặt ngưỡng dừng và không vô tình chạy stress Argon2id trên hệ thống phục vụ người dùng.

## 22. Những sai lầm chọn thư viện thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thấy API tên `hash` rồi dùng SHA-256 trực tiếp | Dễ thử đoán ngoại tuyến khi DB lộ | Dùng password KDF chuyên dụng |
| Tự triển khai Argon2/bcrypt vì muốn kiểm soát | Dễ tạo lỗi mật mã và vận hành | Dùng implementation đã được đánh giá và duy trì |
| Dùng primitive mà quên lưu salt/cost | Không verify hoặc không nâng cấp được | Dùng encoded verifier tự mô tả |
| Dùng cùng một salt cố định cho mọi account | Hash trùng khi password trùng, tăng khả năng tiền tính | Salt CSPRNG riêng cho mỗi verifier |
| Copy cost mặc định mà không benchmark | Quá chậm/DoS hoặc quá yếu | Đo workload thật, review định kỳ |
| Không giới hạn tham số hash từ record | Record bị sửa có thể ép cấp phát RAM/CPU quá lớn | Validate allowlist và cost bounds |
| Chỉ so sánh digest bằng `==` | Có thể tạo rò rỉ timing trong mã tự viết | Ưu tiên verify API; dùng constant-time compare khi cần |
| Chỉ hỗ trợ hash policy mới khi verify | Khóa người dùng có hash legacy | Verify bằng metadata cũ, rehash sau thành công |
| Rehash khi password sai | Có thể ghi dữ liệu không tương ứng password | Chỉ rehash sau verify thành công |
| Hash lại chuỗi verifier cũ để “chuyển thuật toán” | Không tương đương với hash mật khẩu gốc | Dùng mật khẩu vừa nhập hoặc quy trình reset |
| Tự cắt mật khẩu bcrypt còn 72 byte | Có thể thay đổi bí mật và phá tương thích | Kiểm tra hành vi version và có kế hoạch migration |
| Dùng NFC lúc đăng ký, nguyên bản lúc login | Không xác minh được cùng mật khẩu về mặt hiển thị | Input policy có phiên bản, nhất quán |
| Bắt mọi exception và coi là password sai | Che sự cố thư viện/KMS, khóa tài khoản nhầm | Phân loại mismatch vs unavailable |
| Đổi package mà bỏ qua native library | Vẫn giữ lỗi, ABI hoặc memory behavior cũ | Kiểm kê phụ thuộc và build artifacts |
| Bật format mới trước khi mọi service đọc được | Rollback làm người dùng mất khả năng login | Rollout verify-before-write, fixture liên thông |
| Tắt pepper/MFA vì service chậm | Giảm bảo vệ xác thực | Fail-closed, điều tiết công suất và khôi phục an toàn |

## 23. Bài tập tình huống

### Tình huống A — Hai thư viện đều “hỗ trợ Argon2”

Nhóm A chọn một binding Argon2 chỉ trả raw bytes; nhóm B chọn thư viện có `hash/verify/check_needs_rehash` và PHC format.

**Câu hỏi:** Tại sao không thể đánh giá hai lựa chọn chỉ bằng tên thuật toán?

**Gợi ý:** API cấp thấp buộc ứng dụng tự sinh salt, encode format, lưu metadata và verify/rehash; từng bước làm tăng cơ hội sai. Cần xem thêm bảo trì, ABI/FFI, lỗi, test vectors và vận hành.

### Tình huống B — Dùng SHA-256 vì tốc độ cao

Một ứng dụng lưu `SHA256(password)` và cho rằng hash không giải mã được nên đủ an toàn.

**Câu hỏi:** Lỗ hổng nằm ở đâu?

**Gợi ý:** SHA-256 quá nhanh cho mật khẩu do con người chọn; đối thủ có thể thử nhiều ứng viên trên dump CSDL. Cần password KDF có salt riêng và cost phù hợp.

### Tình huống C — Hash mới không đọc được sau rollback

Phiên bản mới của service bắt đầu ghi PHC Argon2id. Sau một lỗi vận hành, đội quay về image cũ chỉ biết bcrypt.

**Câu hỏi:** Điều gì có thể xảy ra và phải lên kế hoạch gì?

**Gợi ý:** Image cũ không verify được account đã có hash Argon2id. Khi rollout migration, **triển khai support verify hash mới trước khi bắt đầu ghi format mới**, kiểm thử rollback và có số liệu về hash legacy.

### Tình huống D — Mật khẩu Unicode với bcrypt

Người dùng tạo mật khẩu có nhiều ký tự tiếng Việt, thư viện bcrypt phiên bản cũ âm thầm cắt 72 byte nhưng phiên bản mới từ chối input dài.

**Câu hỏi:** Tại sao nâng library có thể gây lỗi login?

**Gợi ý:** Độ dài theo byte UTF-8 và hành vi thư viện có thể khác. Cần kiểm thử bản ghi legacy/phiên bản cũ, có policy migration rõ và không tự cắt mật khẩu trong luồng mới.

### Tình huống E — Hash có memory cost cực lớn

Một record Argon2id bị sửa `m` lên một giá trị khổng lồ. Mỗi lần login thư viện cố cấp phát RAM theo metadata đó.

**Câu hỏi:** Lớp kiểm soát thiếu gì?

**Gợi ý:** Cần validate thuật toán/format/chi phí trong allowlist trước KDF, hạn chế request đồng thời và xử lý record hỏng là lỗi dịch vụ/điều tra, không cấp quyền.

### Tình huống F — Mismatch và lỗi thư viện bị gộp

Code có `try/except Exception: return False`. Secret manager mất kết nối và các login hợp lệ bị đếm như mật khẩu sai.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Che lỗi dịch vụ, có thể kích hoạt account lockout nhầm và không thể vận hành. Phân biệt `MISMATCH` với `AUTH_UNAVAILABLE`, không bỏ pepper và không fail-open.

### Tình huống G — Tăng work factor gây tăng p99

Nhóm nâng Argon2id memory cost, p50 vẫn ổn nhưng p99 API tăng mạnh khi 100 người đăng nhập cùng lúc.

**Câu hỏi:** Có nên lập tức chuyển sang SHA-256 hoặc giảm cost?

**Gợi ý:** Không. Cần đo RAM đỉnh, KDF concurrency, queue wait, worker, CPU throttling và tỷ lệ rehash; điều chỉnh công suất/giới hạn tải và đánh giá threat model trước khi thay policy.

### Tình huống H — PBKDF2 đạt chuẩn?

Một kỹ sư thấy `PBKDF2WithHmacSHA256` trong runtime rồi khẳng định mọi triển khai sử dụng nó đều tự động đạt FIPS.

**Câu hỏi:** Kết luận này thiếu điều kiện nào?

**Gợi ý:** Phải kiểm tra module cryptographic được chứng nhận, cấu hình/provider, phiên bản, môi trường vận hành và tham số đáp ứng chính sách; chỉ tên thuật toán chưa đủ.

## 24. Checklist chốt lựa chọn thư viện

1. **Mục tiêu đúng:** bảo vệ password verifier trước dò đoán ngoại tuyến; không dùng mã hóa giải ngược hoặc SHA-256 một lần.
2. **Thuật toán phù hợp:** ưu tiên Argon2id khi triển khai được; đánh giá scrypt/bcrypt/PBKDF2 theo nhu cầu và ràng buộc.
3. **Thư viện đáng tin:** implementation có uy tín, bảo trì, nguồn phát hành rõ và quy trình security advisories.
4. **API password cấp cao:** salt tự sinh, encoded verifier, verify và needs_rehash; giảm tự viết metadata.
5. **Chính sách byte rõ:** Unicode/UTF-8, normalizing có phiên bản nếu dùng, byte limit và bcrypt 72-byte caveat.
6. **Format lâu dài:** lưu thuật toán/variant, version, cost, salt, digest; test cross-language và legacy.
7. **Giới hạn dữ liệu không tin cậy:** validate record trước KDF, allowlist thuật toán/cost, giới hạn input size.
8. **Tham số benchmark:** đo p50/p95/p99, peak RSS, concurrency, CPU quota, tải cao và rehash.
9. **Phân loại lỗi:** mismatch khác malformed hash, unsupported thuật toán, DB/KMS/pepper unavailable.
10. **Nâng cấp có đường lui:** verify legacy, rehash khi đúng, CAS update, rollout verify-before-write.
11. **Bảo vệ online login:** rate limiting, dummy verifier khi thích hợp, MFA, quản lý phiên và chống DoS.
12. **Quản lý pepper độc lập:** secret manager/HSM, version/rotation, không bỏ khi lỗi.
13. **Quản lý supply chain:** lockfile, native dependencies, kiểm tra CVE, ABI, test vectors sau nâng cấp.
14. **Ràng buộc compliance:** xác minh implementation/module và môi trường, không chỉ tên primitive.
15. **Không lộ dữ liệu:** không log plaintext password, pepper, token, toàn verifier hay request body.
16. **Kiểm thử khi thay đổi:** staging/canary, malformed hash, Unicode, tải đồng thời, rollback và sự cố hạ tầng.

**Chọn thư viện password hashing là quyết định về cả bảo mật, dữ liệu và vận hành, không chỉ là chọn tên một thuật toán.** Một lựa chọn tốt cung cấp API phù hợp để tạo/xác minh password với salt riêng, định dạng tự mô tả và nâng cấp có kiểm soát; được benchmark với tải thực, có giới hạn tài nguyên và xử lý lỗi an toàn. Khi kết hợp **Argon2id hoặc password KDF phù hợp**, chính sách mật khẩu mạnh, rate limiting, MFA, bảo vệ log/secret và kế hoạch migration, ứng dụng mới có thể lưu và xác minh mật khẩu bền vững trước cả tấn công dò đoán ngoại tuyến lẫn những sự cố triển khai thường ngày.
