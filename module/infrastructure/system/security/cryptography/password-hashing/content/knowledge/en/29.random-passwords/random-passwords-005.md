# Temporary password

Một nhân viên mới được tạo tài khoản. Người quản trị cấp một mật khẩu tạm để họ đăng nhập lần đầu rồi tự đặt mật khẩu mới. Vài ngày sau, người dùng khác quên mật khẩu và được bộ phận hỗ trợ gửi “mật khẩu tạm” qua email. Hai tình huống có vẻ giống nhau, nhưng rủi ro rất khác nhau: **ai nhận được bí mật tạm có thể thử sử dụng nó, kể cả khi người đó không phải chủ tài khoản**. Nếu hệ thống coi mật khẩu tạm như mật khẩu bình thường, không giới hạn thời gian, không kiểm soát quyền truy cập và không thu hồi phiên, một cơ chế hỗ trợ có thể trở thành đường chiếm quyền tài khoản.

**Temporary password (mật khẩu tạm thời)** là một bí mật được cấp cho mục đích đăng nhập hoặc thiết lập lại quyền truy cập trong **một giai đoạn ngắn, có điều kiện**. Nó phải được tạo bằng bộ sinh số ngẫu nhiên mật mã, bảo vệ trên đường chuyển giao và khi lưu, chỉ cho phép phạm vi thao tác thích hợp, rồi được thay thế hoặc vô hiệu hóa một cách kiểm chứng được. **Trong nhiều hệ thống, liên kết kích hoạt hoặc token reset dùng một lần là lựa chọn tốt hơn cấp một mật khẩu tạm.**

Bài **“Temporary password”** thuộc chương **Mật khẩu ngẫu nhiên**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ đăng nhập. Bài này tập trung vào **tạo, cấp phát, xác minh, sử dụng một lần, thay thế và thu hồi mật khẩu tạm**, trong mối liên hệ với mật mã lưu trữ và thiết kế account recovery.

## 1. Phân biệt mật khẩu tạm với token reset, OTP và recovery code

Những bí mật dưới đây **không có cùng mục đích hoặc cùng cơ chế lưu trữ**:

| Loại bí mật | Mục đích điển hình | Cách sử dụng và hết hiệu lực | Cách lưu nên cân nhắc |
| --- | --- | --- | --- |
| **Mật khẩu người dùng tự chọn hoặc do password manager tạo** | Xác thực bằng password lâu dài, cho đến khi được thay/thu hồi | Có thể dùng lặp lại, kết hợp MFA và rate limiting | Password KDF chuyên dụng với salt và cost |
| **Temporary password** | Kích hoạt tài khoản hoặc phục hồi có kiểm soát | Thời hạn ngắn; chỉ dùng để thực hiện bước thiết lập/đổi password theo policy | **Password verifier với KDF**, cộng trạng thái, expiry, version |
| **Reset/enrollment token ngẫu nhiên dài** | Chứng minh quyền dùng một giao dịch đặt mật khẩu mới | Scope hẹp, TTL, **dùng một lần**, thường không phải yếu tố đăng nhập đầy đủ | Digest hoặc HMAC, gắn account/purpose; không lưu token rõ |
| **OTP ngắn** | Xác thực một bước hoặc giao dịch ngắn | Thời gian rất ngắn, số lần thử hữu hạn, chống replay | Trạng thái challenge; rate limiting nghiêm ngặt; cơ chế hash/HMAC theo thiết kế |
| **Recovery code dự phòng** | Khôi phục khi mất factor thông thường | Được cấp từ trước; mỗi mã tiêu thụ một lần | HMAC/digest hoặc cơ chế an toàn phù hợp entropy |

**Phân biệt quan trọng:** một *token ngẫu nhiên đủ entropy* có thể lưu HMAC/digest nhanh mà vẫn khó đoán nếu bản sao DB bị lộ. Một *mật khẩu con người chọn* thường entropy thấp nên phải lưu bằng Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC được cấu hình phù hợp. Mật khẩu tạm do CSPRNG sinh có thể có entropy cao, nhưng nếu được sử dụng như **password credential**, việc thống nhất nó với mô hình password verifier, salt và KDF hiện hành giúp tránh đường xác minh đặc biệt yếu hoặc không được kiểm thử.

Việc ghi một cột tên `temporary_password` không tự khiến bí mật an toàn, ngắn hạn hay một lần. **Các thuộc tính này phải được thực thi ở phía máy chủ**, không chỉ ở giao diện.

## 2. Khi nào nên dùng và khi nào nên tránh?

| Trường hợp | Lựa chọn thường phù hợp hơn | Lý do |
| --- | --- | --- |
| Tạo tài khoản nhân viên mới, có email công ty đã xác minh | **Invitation/enrollment link** một lần + bước tạo password/passkey | Không cần phát tán password rõ, dễ gắn TTL và purpose |
| Người dùng quên password của tài khoản hiện có | **Reset token** hoặc quy trình recovery đã phê duyệt | Không thay credential dựa trên yêu cầu nặc danh |
| Hệ thống cũ chỉ cho phép first-login bằng password | Temporary password đủ ngẫu nhiên, được cấp qua kênh kiểm soát, **bắt thay ngay** | Duy trì tương thích có điều kiện và kế hoạch chuyển đổi |
| Hỗ trợ tại quầy với thủ tục xác thực danh tính đáng tin | Có thể dùng temporary credential nếu yêu cầu nghiệp vụ rõ | Vẫn phải giới hạn quyền, ghi audit, không để nhân viên biết lâu dài |
| Quản trị viên muốn “gửi password mới qua email cho tiện” | **Không nên**; dùng reset/enrollment flow | Email, bản sao thư, bộ phận hỗ trợ có thể trở thành nơi lộ password |
| Mất MFA nhưng vẫn còn password | Luồng **MFA recovery** riêng có proof phù hợp | Biết password không tự đủ quyền tắt/bỏ MFA |
| Tài khoản passkey-only | Khôi phục passkey/authenticator theo policy | Không tự thêm password credential chỉ vì recovery |
| Bí mật bootstrap cho service/máy chủ | Secret provisioning chuyên dụng | Không dùng password tạm của người dùng như API secret |

**Không dùng mật khẩu tạm làm “lối tắt” né MFA, bypass kiểm tra quyền sở hữu tài khoản hoặc bỏ qua quy trình reset.** Với một tài khoản đang hoạt động, việc phát một password mới cho người yêu cầu phải được chứng minh là người đó có quyền thay credential; chỉ biết email/username không đủ.

## 3. Mô hình đe dọa đối với mật khẩu tạm

Một temporary password có thể bị lấy ở **trước khi cấp**, **trên đường gửi**, **khi lưu**, **trong quá trình đăng nhập**, hoặc **sau khi đáng lẽ phải hết hiệu lực**.

| Nguy cơ | Ví dụ | Phòng vệ chủ chốt |
| --- | --- | --- |
| **RNG yếu hoặc dễ đoán** | Tạo mật khẩu từ thời gian, ID, `random.random()` | CSPRNG, đủ entropy, không dùng quy luật |
| **Lộ qua kênh giao** | Email/chat/SMS chứa password rõ, chuyển tiếp đến người khác | Ưu tiên token một lần; nếu buộc phát password, kênh bảo mật và xác minh người nhận |
| **Lộ ở log và hệ thống phụ** | Request body, queue, APM, helpdesk ticket có password | Redact tại nguồn; không persist plaintext ngoài verifier |
| **Dùng sau khi hết hạn** | Chỉ UI báo “hết hạn” nhưng API vẫn verify | Server kiểm tra expiry và trạng thái trước khi cấp quyền |
| **Dùng nhiều lần** | Hai request cùng temp password tạo hai phiên | CAS/transaction và grant hạn chế, ràng buộc version |
| **Tự đổi password bằng bí mật bị lộ** | Ai có email chứa temp password đặt password mới trước chủ tài khoản | Proof độc lập, onboarding/recovery binding và MFA/step-up khi cần |
| **Account enumeration** | Trả “tài khoản này có password tạm” cho email thật | Phản hồi chung trước xác thực, không lộ trạng thái |
| **Targeted lockout** | Kẻ xấu spam yêu cầu cấp lại và vô hiệu hóa password hợp lệ | Xác minh quyền trước khi rotate, rate limit và quy trình cấp lại |
| **CPU/RAM exhaustion** | Bot cố verify hàng loạt Argon2id | Admission trước KDF, queue và worker pool giới hạn |
| **Session cũ còn quyền** | Phát temp password nhưng phiên bị đánh cắp vẫn dùng được | Chính sách revoke/auth epoch, giám sát phiên |

**Temporary không phải một thuật toán mật mã.** Độ an toàn phụ thuộc vào **toàn bộ vòng đời** và các lớp kiểm soát ngoài việc tạo ra một chuỗi ngẫu nhiên.

## 4. Vòng đời đề xuất và bất biến an toàn

Một thiết kế có thể sử dụng các trạng thái:

| Trạng thái | Ý nghĩa | Những thao tác được phép |
| --- | --- | --- |
| `NOT_ISSUED` | Chưa có temporary credential | Khởi tạo khi đã được phê duyệt |
| `TEMPORARY_ACTIVE` | Password tạm đã sinh, verifier lưu, TTL chưa hết | Xác minh và chỉ thực hiện luồng thiết lập mật khẩu với proof bổ sung theo policy |
| `TEMPORARY_CLAIMED` (tùy thiết kế) | Một giao dịch đã giữ quyền thiết lập password | Chỉ giao dịch hạn chế, TTL ngắn; không full session |
| `PERMANENT_ACTIVE` | Password mới được lưu thành công | Xác thực thông thường theo MFA/chính sách |
| `TEMPORARY_EXPIRED` | Đã quá hạn | Không xác minh/không cấp grant |
| `TEMPORARY_REVOKED` | Bị thu hồi do cấp lại, sự cố hoặc hoàn tất | Không dùng lại; xử lý recovery nếu cần |

```mermaid
flowchart TD
    A[Đăng ký hoặc recovery đã được phê duyệt] --> B[Sinh bí mật ngẫu nhiên bằng CSPRNG]
    B --> C[Hash + salt, lưu trạng thái và hạn dùng]
    C --> D[Chuyển giao qua kênh đã kiểm soát]
    D --> E{Nhận yêu cầu dùng temporary password}
    E --> F[Rate limit + kiểm tra TTL/trạng thái]
    F --> G{Còn hợp lệ?}
    G -->|Không| X[Từ chối; cấp lại qua quy trình có kiểm chứng]
    G -->|Có| H[Verify password KDF]
    H --> I{Khớp và đủ bằng chứng bổ sung?}
    I -->|Không| X
    I -->|Có| J[Grant hạn chế hoặc thao tác thay password]
    J --> K[Kiểm tra password mới + blocklist]
    K --> L[Hash mới bằng salt mới]
    L --> M[Atomic commit: thay verifier, tiêu thụ grant, tăng version]
    M --> N[Thu hồi phiên/token rủi ro, thông báo, audit]
```

Các **bất biến** cần kiểm tra bằng code và test:

1. **Không có mật khẩu tạm dạng rõ trong cơ sở dữ liệu, log, queue, backup**; nơi duy nhất cần nhận plaintext là luồng chuyển giao an toàn do chính sách cho phép.
2. **Không xác thực temp password vô thời hạn**. Expiry được kiểm tra **trên server**, bao gồm thời điểm commit.
3. **Không cấp toàn quyền chỉ từ password tạm**. Bước setup hoặc recovery phải có scope và quyền độc lập phù hợp.
4. **Không “đổi thành công” nếu password verifier mới chưa commit**; cờ tạm và grant phải thay đổi nhất quán với verifier.
5. **Không mở lại temp credential cũ khi request retry, node bị lỗi hoặc account đã được đổi password**.
6. **Không xem password tạm là bằng chứng độc lập về chủ tài khoản**, đặc biệt khi kênh phân phối có khả năng bị chiếm đoạt.

## 5. Sinh temporary password bằng CSPRNG

**CSPRNG** (*cryptographically secure pseudorandom number generator*) là nguồn ngẫu nhiên phù hợp cho bí mật bảo mật. Trong Python, thư viện chuẩn `secrets` được thiết kế để tạo token và mật khẩu, thay vì `random` dùng cho mô phỏng/thống kê.

### Tính entropy của mật khẩu ngẫu nhiên đều

Với bộ chữ cái `A` có `|A|` ký tự và sinh **độc lập, đều xác suất** từng vị trí, một password có `L` ký tự có số khả năng:

```text
Số khả năng = |A|^L
Entropy (bit) = L × log2(|A|)
```

Ví dụ dùng 64 ký tự gồm chữ hoa, chữ thường, số và hai ký tự `-`, `_`:

```text
26 chữ hoa + 26 chữ thường + 10 chữ số + 2 ký tự = 64
L = 20 ký tự

Entropy = 20 × log2(64) = 20 × 6 = 120 bit
Không gian = 64^20 = 2^120 giá trị
```

**Đây là entropy do thuật toán sinh đều, không phải entropy của một mật khẩu 20 ký tự do con người tự nghĩ.** Mật khẩu kiểu `Summer2026!!...` có quy luật và không nhận được 120 bit chỉ vì dài bằng 20 ký tự.

Để sinh đều, dùng `secrets.choice(alphabet)` hoặc `secrets.randbelow(n)` thay vì tự lấy byte ngẫu nhiên rồi `byte % n` với bảng ký tự có kích thước không chia hết 256, vì cách chia dư đó có thể tạo *modulo bias*. Với alphabet đúng 64 ký tự, phép chia dư trên byte 8-bit có thể không bị thiên lệch trong trường hợp đơn giản ấy, nhưng **không nên tự triển khai sampling mật mã** khi API chuẩn có sẵn.

## 6. Python: tạo password tạm đúng cách, không ghi plaintext

```python
import math
import secrets
import string
from dataclasses import dataclass


TEMP_ALPHABET = string.ascii_letters + string.digits + "-_"
TEMP_LENGTH = 20


def generate_temporary_password() -> str:
    # 64 ký tự x 20 vị trí = 120 bit nếu chọn đều bằng CSPRNG.
    assert len(TEMP_ALPHABET) == 64
    return "".join(
        secrets.choice(TEMP_ALPHABET) for _ in range(TEMP_LENGTH)
    )


def theoretical_entropy_bits(alphabet_size: int, length: int) -> float:
    return length * math.log2(alphabet_size)


@dataclass(frozen=True, repr=False)
class TemporaryPasswordDelivery:
    # Dạng rõ chỉ giữ trong bộ nhớ để giao an toàn MỘT LẦN.
    # Không log, không serialize vào analytics hoặc DB.
    plaintext: str


def issue_for_approved_delivery() -> TemporaryPasswordDelivery:
    return TemporaryPasswordDelivery(
        plaintext=generate_temporary_password()
    )


assert theoretical_entropy_bits(64, 20) == 120.0
# Không print(return_value.plaintext) trong production.
# Lớp cấp phát phải kiểm tra quyền và tránh tạo bản sao không cần thiết.
```

**Lưu ý cho production:**

- Đây là generator minh họa. `TEMP_LENGTH` và alphabet cần đáp ứng UX và yêu cầu nền tảng tiếp nhận; **không có một cấu hình bắt buộc áp cho mọi hệ thống**. Một mật khẩu ngẫu nhiên dài 20 ký tự từ alphabet này thường đủ khó đoán, nhưng chính sách vẫn cần xem thời hạn và kênh phân phối.
- Không sửa “cho dễ nhớ” thành chuỗi có timestamp, employee ID hoặc những đoạn cố định. Nếu buộc thỏa quy tắc bắt buộc mỗi lớp ký tự, phải thiết kế thuật toán chọn đều từ tập đầu ra được phép hoặc kiểm thử entropy, không nhét một ký tự cố định vào vị trí luôn giống nhau rồi tuyên bố nguyên vẹn 120 bit.
- `repr=False` chỉ giảm rủi ro in đối tượng; **không ngăn** debugger, crash dump hoặc code khác đọc plaintext. Giữ lifetime ngắn, không truyền qua log/context, không lưu vào queue lâu dài.
- Python `str` là kiểu bất biến; không thể cam kết xóa ngay mọi bản sao bí mật khỏi bộ nhớ bằng cách đặt biến thành `None`. Tối thiểu hóa bản sao và thời gian tồn tại, kết hợp kiểm soát dump/memory theo môi trường.
- Kết quả ngẫu nhiên phải được **tạo tại nơi thực thi đáng tin**, không để browser tự sinh một password dùng để bypass chính sách của server hoặc để helpdesk tự chọn password dễ đoán.

Một lựa chọn khác là `secrets.token_urlsafe(24)`, tạo chuỗi base64url từ **24 byte ngẫu nhiên (192 bit)**. Nó phù hợp làm token dài, nhưng nếu là enrollment/reset flow, tốt hơn nên thiết kế **token một lần theo purpose** thay vì tự đưa token đó vào trường password thông thường.

## 7. Tạo verifier trước khi lưu: Argon2id và salt mới

Dù bí mật ban đầu do CSPRNG tạo ra, khi nó được dùng như password credential, một thiết kế nhất quán sẽ **tạo verifier từ password tạm trước khi ghi DB**. Thư viện `argon2-cffi` cung cấp `PasswordHasher` để tự sinh salt, hash bằng Argon2id và trả về chuỗi verifier PHC.

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,   # KiB (64 MiB), chỉ minh họa.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


temporary = generate_temporary_password()
stored_verifier = password_hasher.hash(temporary)
# Lưu CHỈ stored_verifier cùng status, expiry, issuance_id, version.
# Không insert plaintext temporary vào bất kỳ bảng tạm nào.
# Giao temporary qua kênh được phép; không log hoặc in ra màn hình.
```

Một verifier thường có cấu trúc:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Các thành phần `<...>` là **chỗ giữ chỗ minh họa**, không phải hash thật. `m=65536` là memory cost tính bằng KiB; cần **benchmark trên máy chủ thực**, kiểm soát concurrent KDF và theo hướng dẫn an ninh áp dụng. Không tự thay Argon2id thành SHA-256 một vòng để “login lần đầu nhanh hơn”.

### Password hashing và mã hóa có gì khác?

| Cách lưu | Rủi ro |
| --- | --- |
| `plaintext_temp_password` | Ai đọc DB/backup có thể đăng nhập trực tiếp |
| AES-encrypted temporary password | Nếu khóa giải mã hoặc ứng dụng bị chiếm, có thể lấy lại password; thường không cần giải mã để verify |
| `SHA-256(temp_password)` | Không nhất quán với chính sách password hashing và dễ tạo đường verify yếu |
| **Argon2id verifier + salt/cost/metadata** | Bảo vệ theo chính sách verifier; vẫn phải kiểm soát TTL, quyền và kênh gửi |

Một password CSPRNG 120 bit vốn khó đoán hơn mật khẩu người dùng chọn. Nhưng **không vì thế mà bỏ rate limiting, salt hoặc chính sách xử lý dữ liệu**, đặc biệt khi hệ thống cũng hỗ trợ password bình thường/legacy và có nguy cơ lộ bí mật qua kênh giao.

## 8. Metadata đi kèm quan trọng không kém verifier

Chuỗi PHC chỉ cho biết thuật toán/salt/cost/hash. **Nó không biết đây là mật khẩu tạm**, không biết thời gian cấp, ai phê duyệt, account nào và có được sử dụng sau lần đầu hay không.

Một cấu trúc logic có thể gồm:

| Trường | Ví dụ minh họa | Cần làm gì? |
| --- | --- | --- |
| `account_id` | ID nội bộ | Chỉ lấy từ tài khoản đã được xác định/ủy quyền |
| `password_verifier` | Chuỗi PHC | Không trả ra client hoặc ghi log |
| `credential_kind` | `TEMPORARY` / `PERMANENT` | Server kiểm tra trong mỗi luồng |
| `issued_at` | Timestamp DB | Phục vụ audit/TTL |
| `expires_at` | Timestamp DB | Từ chối sau hạn; không phụ thuộc đồng hồ browser |
| `issuance_id` | Opaque ID | Phân biệt đợt cấp lại và ngăn request cũ ghi đè |
| `credential_version` | Số tăng đơn điệu | CAS cho rotate/change/login rehash |
| `auth_epoch` | Số phiên bản | Thu hồi phiên cũ nếu backend thực sự kiểm tra |
| `last_transition_reason` | Mã sự kiện nội bộ | Kiểm toán không chứa plaintext |

**Không đưa trạng thái “tạm” vào một chuỗi plaintext có tiền tố** kiểu `TEMP:password123` rồi chỉ bóc prefix khi verify. Đó là metadata của tài khoản và phải được kiểm soát phía server.

Nếu temporary password đã hết hạn, một người nhập đúng nó vẫn **không được cấp quyền**. Nếu `credential_kind=PERMANENT`, không được tiếp tục cho phép fallback sang verifier tạm từ lần cấp trước.

## 9. Chuyển giao password tạm: phần dễ trở thành mắt xích yếu nhất

Một password cực mạnh về entropy vẫn vô dụng nếu nó nằm trong email bị chuyển tiếp, ticket hỗ trợ hoặc log gửi SMS. Vì vậy **ưu tiên không gửi password dạng rõ**: dùng invitation/reset link ngẫu nhiên đủ entropy, scope hẹp, dùng một lần, cho người dùng tự chọn password.

Nếu hệ thống legacy **bắt buộc phát password tạm**:

1. **Chỉ cấp sau khi xác minh người nhận/quyền sở hữu** theo onboarding hoặc recovery policy; không cho bất kỳ request nặc danh nào tạo password rồi gửi đi.
2. **Sử dụng kênh đã được tổ chức đánh giá bảo mật**, có xác minh người nhận; tránh gửi trực tiếp qua email/SMS/chat thông thường khi có lựa chọn an toàn hơn.
3. **Gắn thời hạn ngắn và trạng thái hạn chế**; người nhận nhập trên ứng dụng/website chính thức qua HTTPS/TLS.
4. **Không gửi cùng trong một thông điệp tất cả yếu tố cần thiết** để khôi phục tài khoản nhạy cảm; việc dùng hai kênh chỉ có ích nếu thực sự độc lập trước rủi ro chung.
5. **Không hiển thị password trong URL** hoặc query parameters; trình duyệt, proxy và referrer có thể ghi lại. Không nhúng vào QR code không được bảo vệ.
6. **Không gửi lại password tạm đã lưu**: server chỉ giữ verifier, không thể và không nên “đọc ngược”. Nếu mất bí mật, thu hồi và **cấp một bí mật mới** sau kiểm tra quyền.
7. **Không đưa plaintext vào helpdesk ticket, CRM, analytics, email outbox hoặc message queue persistent**. Nếu không thể đảm bảo kênh giao theo yêu cầu bảo mật, **chọn token reset thay vì temporary password**.

### Tại sao gửi password tạm trong email thường là lựa chọn kém?

Email có thể được lưu lâu dài, chuyển tiếp, đồng bộ trên nhiều thiết bị, xuất hiện trong backup hoặc bị lộ khi mailbox bị chiếm. Một email đã gửi **không thể bảo đảm thu hồi toàn bộ bản sao**. Việc đặt TTL giúp giảm thời gian password có thể được dùng, nhưng **không làm email trở thành kênh bí mật**.

Thư “Hệ thống đã cấp lại password thành công, mật khẩu mới của bạn là…” còn dạy người dùng chấp nhận thư chứa credential, làm tăng rủi ro phishing. Cách tốt hơn là hướng dẫn họ **tự mở website/ứng dụng chính thức** để thực hiện quy trình đã được xác minh, không yêu cầu trả lời thư bằng password hoặc mã MFA.

## 10. Lần đầu nhập password tạm không phải một login bình thường

Khi người dùng nhập temporary password, server nên:

- **Kiểm tra rate limit trước KDF**, bao gồm nguồn IP/prefix đáng tin, account/attempted identifier và ngân sách toàn dịch vụ.
- Đọc record credential, kiểm tra `TEMPORARY` và hạn dùng; không chạy hash cho record sai trạng thái hay cost nguy hiểm.
- Gọi API `verify(stored_verifier, submitted_password)` với salt và cost đã lưu.
- **Không coi password tạm là đủ quyền độc lập** để thay credential của một account có thể bị chiếm; yêu cầu chứng cứ onboarding/recovery hoặc step-up phù hợp.
- Chỉ cho phép **đặt password mới** hoặc hoàn tất bước enrollment được phê duyệt, thông qua grant scope hẹp, TTL ngắn.
- Sau khi thành công, **vô hiệu hóa temp verifier** và các grant tạm; chuyển sang xác thực bình thường theo MFA/chính sách.

```mermaid
flowchart TD
    A[POST temporary credential qua TLS] --> B[Rate limit + kiểm tra trạng thái/expiry]
    B --> C{TEMPORARY và chưa hết hạn?}
    C -->|Không| X[Từ chối chung và hướng dẫn cấp lại]
    C -->|Có| D[Verify bằng KDF phù hợp]
    D --> E{Mật khẩu tạm khớp?}
    E -->|Không| X
    E -->|Có| F{Đủ proof onboarding/recovery độc lập?}
    F -->|Không| G[Step-up/recovery; không cấp full session]
    F -->|Có| H[Grant chỉ dùng thay password]
    H --> I[Password mới khác tạm + blocklist + policy]
    I --> J[Hash password mới, salt mới]
    J --> K[Transaction + CAS: TEMPORARY -> PERMANENT]
    K --> L[Thu hồi grant/token/phiên rủi ro]
    L --> M[MFA/đăng nhập lại theo chính sách]
```

**Quan trọng:** trạng thái “đăng nhập bước một bằng password tạm thành công” không được tạo session full-access. Client không được tự quyết định scope; **backend** phải kiểm tra trạng thái credential và mức xác thực ở từng endpoint có quyền.

### Khi nào nên tính là “đã dùng một lần”?

Có hai mô hình:

- **Cấp grant khi xác minh lần đầu:** chuyển TEMPORARY_ACTIVE sang CLAIMED **nguyên tử**, cấp grant scope hẹp có TTL. Mật khẩu tạm không thể xin thêm grant; nếu quy trình dang dở, cần cấp lại/khôi phục có kiểm tra quyền.
- **Tiêu thụ ở thời điểm đổi password commit:** không phát grant rộng; request xác minh temp password và đặt password mới là một giao dịch logic, cập nhật có điều kiện trong DB. Khi một request commit thành công, mọi request dùng bản credential cũ phải bị từ chối.

Cả hai đều cần xử lý **request đồng thời** và retry. Không được kiểm tra `used=false` ở đầu luồng rồi để nhiều request cùng tạo phiên và thay password bất kỳ.

## 11. SQL: thay password tạm nguyên tử, chống ghi đè

Giả sử account được lưu với `credential_kind=TEMPORARY`, `expires_at`, `issuance_id` và `credential_version`. Khi đã có bằng chứng hợp lệ cho việc đổi password và password mới đã được hash, transaction phải **kiểm tra lại trạng thái tại thời điểm commit**.

```sql
-- Ví dụ cấu trúc và cú pháp PostgreSQL; chưa đủ để tự chạy sản phẩm.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    verifier TEXT NOT NULL,
    credential_kind TEXT NOT NULL
        CHECK (credential_kind IN ('TEMPORARY', 'PERMANENT')),
    expires_at TIMESTAMPTZ NULL,
    issuance_id TEXT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Nằm TRONG transaction đã xác minh grant/proof từ server:
UPDATE password_credentials
SET verifier = :fresh_permanent_verifier,
    credential_kind = 'PERMANENT',
    expires_at = NULL,
    issuance_id = NULL,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :authorized_account_id
  AND credential_kind = 'TEMPORARY'
  AND expires_at > CURRENT_TIMESTAMP
  AND credential_version = :expected_credential_version
  AND issuance_id = :expected_issuance_id
RETURNING credential_version, auth_epoch;
```

Đây là **minh họa một UPDATE có điều kiện**, chưa chứa thao tác **tiêu thụ grant một lần**, audit/outbox hoặc kiểm tra trạng thái account khác. Những bước đó phải nằm **trong cùng transaction hoặc cơ chế bảo đảm nhất quán tương đương**. Chỉ khi kết quả có đúng **một dòng được cập nhật** và transaction commit mới được trả “đổi thành công”.

### Hai yêu cầu dùng cùng password tạm

```text
T0: verifier H_temp, kind TEMPORARY, version = 7, issuance = X.

Request A đọc version 7, verify H_temp và có proof hợp lệ.
Request B cũng đọc version 7, verify H_temp và có proof hợp lệ.

A hash password mới PA -> HA.
B hash password mới PB -> HB.

A UPDATE ... WHERE version=7 AND issuance=X -> 1 dòng,
  kind thành PERMANENT, version=8.
B UPDATE ... WHERE version=7 AND issuance=X -> 0 dòng.

Kết quả: chỉ password PA được commit; B không ghi đè HA.
```

Nếu một nhân viên vừa **cấp lại** password tạm trong khi người dùng đang hoàn tất đổi, `issuance_id` và `credential_version` phải thay đổi theo cùng cơ chế để grant cũ không dùng được. Không có bước “tạm dùng lại mật khẩu lần trước” sau khi một đợt cấp mới đã có hiệu lực.

## 12. Python: minh họa verify rồi thay temporary credential

Ví dụ sau ghép ba mục tiêu: **phân loại lỗi xác minh đúng**, **không cấp quyền khi thiếu proof độc lập**, và **chỉ báo thành công sau commit có điều kiện**. Các interface `auth`, `repo`, `limiter`, `policy` là thành phần giả định; mã này **không phải endpoint production có thể chạy ngay**.

```python
from enum import Enum

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class CompleteOutcome(str, Enum):
    CHANGED = "changed"
    DENIED = "denied"
    STEP_UP_REQUIRED = "step_up_required"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"


def complete_temporary_password(
    onboarding_context,
    submitted_temporary_password: str,
    new_password: str,
    *,
    auth,
    repo,
    limiter,
    password_policy,
) -> CompleteOutcome:
    # Server phải xác định account từ một onboarding/recovery context
    # đã được kiểm tra. Không nhận account_id tùy ý làm quyền đổi.
    account_id = auth.resolved_account_id(onboarding_context)
    if account_id is None:
        return CompleteOutcome.DENIED

    # Giới hạn trước khi tiêu tốn KDF.
    if not limiter.allow_temporary_password_attempt(
        onboarding_context, account_id
    ):
        return CompleteOutcome.DENIED

    credential = repo.read_password_credential(account_id)
    if credential is None or credential.kind != "TEMPORARY":
        return CompleteOutcome.DENIED

    # DB/server time authoritative; repo phải kiểm tra lại ở COMMIT.
    if not repo.is_current_unexpired_temporary(credential):
        return CompleteOutcome.DENIED
    if not repo.is_approved_argon2id_verifier(credential.verifier):
        # Kiểm tra format + giới hạn m/t/p trước KDF.
        return CompleteOutcome.UNAVAILABLE

    try:
        password_hasher.verify(
            credential.verifier, submitted_temporary_password
        )
    except VerifyMismatchError:
        return CompleteOutcome.DENIED
    except (InvalidHashError, VerificationError):
        # Lỗi verifier/thư viện được log theo mã nội bộ an toàn.
        # Không coi là sai password và không fallback hash nhanh.
        return CompleteOutcome.UNAVAILABLE

    # Mật khẩu tạm đã khớp nhưng chưa đủ quyền gỡ trạng thái tạm.
    if not auth.has_required_independent_proof(
        onboarding_context, account_id, purpose="set_permanent_password"
    ):
        return CompleteOutcome.STEP_UP_REQUIRED

    # Kiểm tra policy trước khi hash mới: độ dài, blocklist, encoding.
    if not password_policy.accepts(new_password):
        return CompleteOutcome.DENIED
    if new_password == submitted_temporary_password:
        return CompleteOutcome.DENIED

    fresh = password_hasher.hash(new_password)  # Salt mới CSPRNG.

    # Repo phải commit nguyên tử:
    # - proof/grant đúng account/purpose, chưa dùng, TTL còn hiệu lực;
    # - credential vẫn TEMPORARY, đúng version/issuance, chưa hết hạn;
    # - thay verifier, set PERMANENT, clear expiry/issuance;
    # - consume grant, tăng credential_version/auth_epoch;
    # - ghi audit/outbox, rollback nếu bất kỳ bước nào lỗi.
    changed = repo.atomic_complete_temporary_change(
        account_id=account_id,
        expected_version=credential.credential_version,
        expected_issuance_id=credential.issuance_id,
        proof_id=auth.proof_id(onboarding_context),
        fresh_verifier=fresh,
    )
    return CompleteOutcome.CHANGED if changed else CompleteOutcome.CONFLICT
```

**Những điều cần kiểm tra khi áp dụng:**

- `password_hasher` dùng cấu hình `PasswordHasher` Argon2id đã tạo ở ví dụ trước; đây là **mã minh họa ghép phần**, không tự đầy đủ nếu tách riêng.
- `VerifyMismatchError` là trường hợp cụ thể của `VerificationError`. Phải bắt mismatch **trước** ngoại lệ tổng quát; không xử lý hash sai định dạng như mật khẩu sai trong telemetry nội bộ.
- Bộ lọc `repo.is_approved_argon2id_verifier` phải kiểm tra **thuật toán, version, độ dài, salt/hash và giới hạn tài nguyên** trước khi gọi KDF. Với bcrypt/scrypt/PBKDF2 legacy, cần dispatcher và chính sách riêng.
- `auth.has_required_independent_proof` phải thực sự có **bằng chứng độc lập** mà temp password một mình không cung cấp, ví dụ onboarding invitation chưa bị chiếm hoặc một authenticator đã liên kết phù hợp. Không tự tin `account_id` do client nhập.
- Nếu password input có Unicode normalization policy, phải dùng **cùng chính sách** lúc tạo và verify. Password mới nên được kiểm tra blocklist theo giá trị thực sự đưa vào KDF.
- So sánh `new_password == submitted_temporary_password` chỉ kiểm tra hai giá trị người dùng vừa gửi trong request; policy thật có thể cần xử lý input normalization nhất quán. Không so sánh **chuỗi PHC** cũ và mới, vì salt khác.
- `atomic_complete_temporary_change` phải kiểm tra grant/proof ở thời điểm commit, không chỉ dựa trên kết quả precheck. Các trạng thái ràng buộc, quota và audit không được cập nhật rời rạc.
- `CHANGED` chỉ chứng minh transaction credential đã commit; thu hồi session/token và thông báo cần được triển khai bằng auth epoch/outbox/retry an toàn.

## 13. Expiry, một lần dùng và sai lầm về “chỉ đăng nhập được một lần”

Cụm từ “dùng một lần” có thể chỉ hai điều khác nhau:

1. **Một lần nhập đúng temp password để nhận grant setup**: chỉ một lần cấp grant, không tiếp tục nhận grant mới; grant có scope/TTL và không phải full session.
2. **Một lần chuyển credential sang PERMANENT**: chỉ một transaction được thay verifier thành công; mọi request khác thất bại vì state/version đã đổi.

Trong một workflow có nhiều màn hình, người dùng có thể nhấn Back/Refresh, mất mạng hoặc mở nhiều tab. Không nên xây một code chỉ có biến `used = true` trong bộ nhớ của một node. Cần trạng thái DB hoặc store nhất quán, cùng cơ chế:

- **Kiểm tra expiry bằng thời gian server** lúc truy cập và tại thời điểm commit. Không cho phép hết hạn rồi “tạm chạy tiếp” vì frontend còn mở form.
- **Grant ngắn hạn và scope hẹp** nếu tách thành nhiều bước; không dùng cookie chứa temp password để truy cập API chung.
- **Idempotency có giới hạn** đối với thao tác đã commit: không tái thực thi việc đổi từ temp credential cũ khi response bị mất.
- **Không đánh dấu permanent password từ trước khi hash/cập nhật thành công**; nếu KDF, DB hoặc policy lỗi, người dùng cần đường cấp lại an toàn.
- **Quy trình cấp lại không khôi phục nguyên password tạm cũ**; phát bí mật mới và tăng issuance/version sau khi xác minh quyền.

### Có nên đặt TTL cụ thể bao lâu?

Một TTL giả định như **15 phút, 30 phút hoặc một vài giờ** chỉ là **ví dụ**; không có giá trị áp dụng chung. Chọn theo độ nhạy của account, độ tin cậy kênh phát, rủi ro bị chuyển tiếp, thời gian onboarding thực tế và khả năng cấp lại. Với liên kết reset có entropy cao, TTL và one-time restriction thường dễ quản lý hơn một password tạm có thể được gõ thủ công.

## 14. Tạo lại mật khẩu tạm: không gây targeted lockout

**Reissue** là hành động cấp một bí mật mới và vô hiệu hóa bí mật tạm trước đó. Nếu mỗi yêu cầu nặc danh “gửi lại password” đều đổi hash hiện hành, kẻ tấn công chỉ cần biết email của nạn nhân là có thể **liên tục làm vô hiệu hóa mật khẩu họ đang dùng**.

Quy trình cấp lại phải:

1. **Xác minh quyền sở hữu hoặc điều kiện onboarding/recovery** trước khi thay credential, không chỉ dựa trên email/username.
2. **Phân biệt tài khoản đã có password PERMANENT** với tài khoản chưa hoàn tất onboarding; không tự thay password bình thường bằng temp password do request nặc danh.
3. **Kiểm soát tần suất** theo nguồn, account, kênh phân phối và toàn dịch vụ; tránh spam email/SMS và phí nhà cung cấp.
4. **Tạo bí mật mới từ CSPRNG và verifier mới với salt mới**; tăng `issuance_id` và `credential_version` trong transaction.
5. **Vô hiệu hóa các temp secret/grant cũ** và cập nhật session/token policy.
6. **Thông báo qua kênh đã tin cậy**, audit và có đường xử lý khi yêu cầu cấp lại không xuất phát từ chủ tài khoản.

Trường hợp người dùng mất password tạm trước khi nhập lần đầu, helpdesk **không nên đọc lại mật khẩu cũ từ DB**. DB chỉ có verifier; phát lại có kiểm chứng là thiết kế đúng hơn tạo cột reversible password.

## 15. MFA, account recovery và session revocation

**Temporary password thường xuất hiện đúng lúc tài khoản đang ở trạng thái nhạy cảm**, nên mối quan hệ với MFA phải được thiết kế:

| Trạng thái | Quy tắc cần cân nhắc |
| --- | --- |
| Account mới chưa từng đăng ký MFA | Enrollment flow chỉ cấp quyền đặt password và đăng ký authenticator theo policy; chưa cho truy cập tài sản nhạy cảm |
| Account cũ có MFA, bị reset password | Không cho temp password một mình tắt MFA; yêu cầu factor dự phòng/recovery đủ assurance |
| Người dùng mất MFA nhưng password vẫn an toàn | Dùng MFA recovery riêng; không tự cấp temp password để bypass |
| Account có dấu hiệu bị chiếm | Xem xét thu hồi tất cả phiên/tokens đáng ngờ, tăng `auth_epoch` và thông báo |
| Account passkey-only | Không tự tạo password credential; dùng quy trình authenticator recovery tương ứng |
| Admin hoặc account đặc quyền | Có thể cần phê duyệt nhiều người, phương thức độc lập và thời gian kiểm tra theo policy |

**Mật khẩu tạm và MFA là những yếu tố khác nhau nhưng không phải lúc nào cũng độc lập**. Nếu cùng một email bị chiếm vừa chứa password tạm vừa chứa link tắt MFA, người có quyền email có thể đã nắm cả hai. Đừng gọi đó là “hai yếu tố” chỉ vì có hai chuỗi.

Sau khi hoàn tất thiết lập password mới, hệ thống nên đánh giá:

- Thu hồi phiên/token nào được tạo trước khi reset hoặc trong quá trình onboarding?
- Có cần đăng nhập lại qua MFA hoặc passkey trước khi cấp full session không?
- Refresh token hoặc JWT stateless cũ có bị chặn thực sự không? **Đổi password không tự động hủy JWT chưa hết hạn** nếu API không kiểm tra revocation/epoch.
- Recovery code hoặc kênh liên hệ nào có thể bị lộ và cần thu hồi riêng?
- Ai được nhận thông báo đổi password, và có cách báo cáo hành động không mong muốn không?

Nếu sử dụng `auth_epoch`, các API cần thực sự xác minh epoch tại mỗi điểm chấp nhận phiên hoặc bằng cơ chế trạng thái đáng tin tương đương; chỉ cập nhật DB mà không kiểm tra ở gateway sẽ không thu hồi token cũ.

## 16. Lỗi password tạm không được làm lộ thông tin tài khoản

Đối tượng tấn công có thể dùng endpoint nhập password tạm để kiểm tra xem tài khoản nào đang onboarding hoặc đã yêu cầu reset.

Ví dụ về thiết kế sai:

```text
Email không tồn tại           -> "Không có tài khoản"
Email đang onboarding         -> "Temporary password hết hạn"
Email đã đổi thành công       -> "Mật khẩu tạm đã dùng"
Email có MFA                  -> "Cần tắt MFA trước"
```

Các phản hồi trên tiết lộ trạng thái account. Với endpoint **trước xác thực**, nên dùng thông điệp chung về thất bại và kiểm soát thời gian đáp ứng khi hợp lý. Chỉ sau khi có một giao dịch/phiên recovery **đủ tin cậy** mới nên hiển thị chi tiết cần thiết cho người dùng thực.

**Phân biệt nội bộ, không tiết lộ ra bên ngoài**:

| Mã nội bộ minh họa | Xử lý |
| --- | --- |
| `TEMP_MISMATCH` | Từ chối, cập nhật risk signal/rate limit |
| `TEMP_EXPIRED` | Từ chối, hướng dẫn cấp lại qua luồng hợp lệ |
| `TEMP_REVOKED` | Từ chối, không cho replay hoặc dùng đợt cấp cũ |
| `TEMP_NOT_PRESENT` | Không tự tạo mới do request đăng nhập |
| `TEMP_PROOF_INSUFFICIENT` | Yêu cầu proof bổ sung; không cấp full session |
| `VERIFIER_INVALID` | Fail closed; cảnh báo kỹ thuật, không sửa hash bằng đoán |
| `TEMP_CONFLICT` | CAS thất bại; không ghi đè password mới |
| `DEPENDENCY_UNAVAILABLE` | Lỗi DB/HSM/secret manager/limiter; không bypass bảo mật |

**Không log** password tạm, password mới, pepper, reset token, toàn bộ verifier hoặc OTP. Ngay cả salt và cost không phải bí mật riêng lẻ, việc log **nguyên verifier** tạo thêm kho dữ liệu có thể dùng để dò đoán offline. Chỉ lưu mã lỗi, thời gian, opaque correlation ID và account ID đã được kiểm soát quyền.

## 17. Rate limiting và ngân sách KDF

Temp password do CSPRNG sinh khó đoán nếu không lộ; nhưng endpoint vẫn có thể bị **spam request** để tiêu CPU/RAM. Một lần verify Argon2id hoặc scrypt có thể dùng bộ nhớ lớn; bcrypt/PBKDF2 có thể tốn CPU.

Một phép tính minh họa với `memory_cost=65536 KiB` (64 MiB):

```text
100 lần Argon2id chạy đồng thời × 64 MiB
    = 6.400 MiB ≈ 6,25 GiB vùng nhớ làm việc
```

Số trên chưa tính application heap, DB connections và overhead thư viện, **không phải benchmark hiệu năng thực tế**. Vì một lần hoàn tất temp password có thể vừa verify password tạm vừa hash password mới, cần đo cả **tổng số phép KDF và số phép chạy đồng thời**.

Kiểm soát vận hành:

1. Giới hạn request theo nguồn IP/prefix **do proxy tin cậy xác định**, attempted identifier, account/issuance và toàn hệ thống.
2. Áp admission trước KDF; kiểm tra kích thước input, trạng thái và expiry trước khi tiêu RAM.
3. Giới hạn worker KDF bằng semaphore/queue có hạn; không để hàng đợi chứa plaintext lâu dài hoặc được persist vào job store.
4. Kiểm tra format, algorithm/version và cost của verifier trước khi chạy thư viện để tránh giá trị gây resource exhaustion.
5. Benchmark trên môi trường giống production, đo p50/p95/p99, peak RAM, CPU, OOM, timeout, backlog và false positive.
6. Khi limiter phân tán lỗi, dùng chính sách suy giảm có kiểm soát; không tự mở cho request vô hạn.
7. Không hạ work factor hoặc dùng SHA-256 nhanh để giảm tải khi bot tấn công; tăng hiệu quả kiểm soát request/hạ tầng thay vì làm yếu password verifier.

**Rate limiting làm giảm tấn công online; Argon2id/scrypt/bcrypt/PBKDF2 làm tăng chi phí dò đoán offline nếu password DB bị sao chép.** Hai lớp bảo vệ không thay thế nhau.

## 18. Sự cố và các tình huống thực tế

### Tình huống A — Email onboarding chứa password tạm

Nhân viên nhận email có password tạm. Mailbox bị chuyển tiếp sang một địa chỉ khác mà họ không biết.

**Phân tích:** password ngẫu nhiên 120 bit không ngăn người nhận bản sao biết chính xác bí mật. Ưu tiên thay thiết kế bằng invitation link một lần có binding/TTL; nếu buộc dùng temporary password, không cho secret đó một mình cấp full access hoặc thay MFA, và kiểm soát kênh giao.

### Tình huống B — Support chọn password theo mẫu dễ nhớ

Nhân viên hỗ trợ đặt `Welcome2026!` cho mọi tài khoản mới trong một tuần.

**Phân tích:** đây không phải password được sinh đều, có nguy cơ nhiều account dùng chung bí mật dễ đoán. Thay bằng CSPRNG riêng cho mỗi lần cấp và verifier với salt riêng; tốt nhất là gửi luồng enrollment để người dùng tự thiết lập.

### Tình huống C — Expiry chỉ nằm trên frontend

UI báo “password tạm hết hạn sau 30 phút”, nhưng backend vẫn gọi verify và cấp session sau 31 phút.

**Phân tích:** expiry phải được kiểm tra **trên server** trước verify và một lần nữa ở thời điểm commit/claim. Không dựa trên đồng hồ trình duyệt.

### Tình huống D — Người dùng mất password tạm

Một người yêu cầu hỗ trợ “đọc lại mật khẩu tạm đã cấp hôm qua”.

**Phân tích:** server chỉ có password verifier, không thể lấy ngược bí mật gốc. Thực hiện quy trình xác minh rồi **thu hồi và cấp lại** thay vì lưu encrypted plaintext cho việc gửi lại.

### Tình huống E — Hai request cùng thay password

Hai tab nhập đúng password tạm, chọn hai password mới và gửi gần đồng thời.

**Phân tích:** dùng `credential_version`/`issuance_id` với CAS/transaction. Chỉ một request commit; request còn lại không ghi đè verifier mới hoặc nhận full session.

### Tình huống F — Reset mật khẩu tài khoản có MFA

Kẻ tấn công chiếm email, nhận được password tạm rồi yêu cầu tắt MFA.

**Phân tích:** possession của mailbox không đồng nghĩa đầy đủ quyền thay MFA. Kiểm tra factor/recovery độc lập, hoạt động thay đổi email gần đây, thu hồi token/session và thông báo; không cho temp password một mình bỏ MFA.

### Tình huống G — Cấp lại password tạm làm nạn nhân bị khóa

Ai đó liên tục gửi “Forgot password” vào email của nạn nhân, mỗi lần server tự thay password hiện hành bằng một temp password khác.

**Phân tích:** đây là **targeted denial of service**. Không tự đổi credential của tài khoản bình thường từ một request nặc danh. Gửi **recovery token** qua kênh phù hợp, chỉ thay verifier sau khi đã có chứng cứ reset hợp lệ.

### Tình huống H — Sự cố Redis rate limiter

Rate limiter chia sẻ không hoạt động, dịch vụ quyết định bỏ mọi hạn mức để temp login “không bị gián đoạn”.

**Phân tích:** có thể tạo cơn bão KDF, email reset và thử đoán online. Cần fallback/deny theo policy đã đánh giá, bảo vệ worker KDF và cảnh báo vận hành.

### Tình huống I — Temp password đã đổi, JWT cũ còn sống

User đổi sang password mới, nhưng JWT phát trước sự cố vẫn gọi được API nhạy cảm.

**Phân tích:** cập nhật verifier không đủ để thu hồi phiên. Backend phải kiểm tra `auth_epoch`/revocation hoặc thiết kế thời hạn token phù hợp; không hứa “mọi phiên đã đăng xuất” nếu chưa kiểm chứng.

### Tình huống J — Account passkey-only bị ép cấp password tạm

Một công cụ hỗ trợ viết cho hệ thống password truyền thống tự tạo temporary password cho mọi tài khoản, kể cả tài khoản passkey-only.

**Phân tích:** vô tình thêm phương thức đăng nhập mới có thể làm yếu account. Cần phân biệt loại credential và đi theo authenticator recovery phù hợp; không tự thêm password.

### Tình huống K — Mật khẩu mới trùng mật khẩu tạm

Người dùng nhận password tạm 20 ký tự và định giữ nguyên cho tiện. Ứng dụng tạo salt mới nên chuỗi PHC khác, rồi xem như đã đổi.

**Phân tích:** tạo hash mới không đồng nghĩa đổi bí mật. Kiểm tra giá trị ứng viên tương ứng với mật khẩu tạm, blocklist và chính sách password mới. Không dọn cờ bắt đổi nếu password vẫn là bí mật tạm đã đi qua kênh giao.

## 19. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `random.choice` hoặc timestamp | Password có thể dự đoán | `secrets.choice` / CSPRNG |
| Cố định hậu tố hoặc pattern chung | Giảm entropy thực tế | Sinh đều theo policy, không dùng mẫu |
| Ghi password rõ rồi batch-hash sau | Plaintext lọt DB/WAL/backup | Hash trước mọi lần ghi bền vững |
| Lưu AES password tạm để gửi lại | Tạo đường giải mã có rủi ro | Chỉ lưu verifier; cấp lại bí mật nếu cần |
| Gửi password rõ qua email thông thường | Bí mật có thể bị chuyển tiếp/lưu lâu | Ưu tiên link reset/invitation một lần |
| Không ràng buộc issuance và account | Dùng secret sai phiên/cấp phát | Metadata, version, purpose và state |
| Chỉ frontend kiểm tra expiry | Bí mật vẫn dùng được sau hạn | Server check lúc verify và commit |
| Cho password tạm full session ngay | Bypass MFA hoặc chiếm account từ email bị lộ | Restricted context, independent proof |
| Đánh dấu “used” sau khi tạo full session riêng | Có thể replay hoặc race | Atomic claim/commit |
| Thay verifier không điều kiện | Request cũ ghi đè password mới | CAS theo version, issuance và event |
| Reset nặc danh tự đổi password account cũ | Targeted lockout | Token reset có proof, không đổi trước xác minh |
| Dùng password mới bằng temp password cũ | Không thay bí mật đã bị chuyển giao | Chính sách bắt đổi thực sự |
| Log password, full PHC verifier, reset token | Tạo bề mặt lộ mới | Redaction tại nguồn, phân quyền audit |
| Bỏ rate limit vì secret entropy cao | KDF vẫn bị quá tải | Admission, concurrency, rate limit nhiều lớp |
| Hạ Argon2id sang SHA-256 để “tăng tốc” | Mất bảo vệ offline cho mật khẩu | Điều chỉnh năng lực hệ thống, không hạ KDF tùy tiện |
| Đổi password xong vẫn cho JWT cũ | Phiên bị chiếm tiếp tục truy cập | Auth epoch/revocation thực sự |
| Tạo password cho account passkey-only | Thêm đường đăng nhập yếu không mong muốn | Recovery đúng loại authenticator |

## 20. Bảng kiểm triển khai và kiểm thử

| Câu hỏi | Điều kiện đạt |
| --- | --- |
| Có lý do chính đáng để dùng temp password thay vì reset token không? | Đã đánh giá alternative và threat model |
| Bí mật được tạo bằng CSPRNG không? | Không dựa ID, thời gian, PRNG thường |
| Có giải thích entropy từ alphabet và chiều dài không? | Con số đoán dựa trên phân phối đầu ra thật |
| Có cấp bí mật riêng mỗi lần phát không? | Không dùng chung/default password |
| Có hash trước khi lưu bằng password hasher không? | Argon2id hoặc KDF phù hợp, salt mới |
| Có trạng thái, expiry, issuance ID, credential version không? | Có kiểm tra server-side trước KDF và lúc commit |
| Có kênh chuyển giao an toàn và binding người nhận không? | Không gửi password rõ qua email/ticket khi có lựa chọn tốt hơn |
| Có ngăn plaintext vào log, queue, APM và backup không? | Redaction và đường dữ liệu được kiểm tra |
| Có rate limit trước KDF và giới hạn concurrency không? | Không thể ép tính vô hạn phép hash |
| Có phân loại mismatch, malformed verifier và dependency error không? | Fail closed, telemetry nội bộ an toàn |
| Có cấp restricted grant thay vì full session không? | Scope/TTL/purpose phía server |
| Có proof độc lập khi tài khoản có rủi ro không? | Temp password không tự đủ quyền bỏ MFA |
| Có yêu cầu password mới khác temp và qua blocklist không? | Không chỉ rehash bí mật cũ |
| Có CAS/transaction khi thay temp -> permanent không? | Chỉ một request/issuance được commit |
| Có cách xử lý khi response bị mất sau commit không? | Không replay hoặc tự ghi đè |
| Có cơ chế cấp lại không phải đọc ngược password không? | Thu hồi đợt cũ, sinh bí mật mới sau xác minh |
| Có tránh targeted lockout từ reset request nặc danh không? | Không đổi verifier khi chưa chứng minh quyền |
| Có xử lý session/token sau commit không? | Auth epoch/thu hồi thực sự và audit |
| Có hỗ trợ account passkey-only hoặc không có password không? | Không tạo credential không mong muốn |
| Có chuẩn bị phương án khi email, KMS, DB, limiter lỗi không? | Không fail-open, không lưu plaintext để retry |

### Bộ kiểm thử gợi ý

```text
01. Generator tạo chuỗi đúng alphabet/length, nguồn CSPRNG -> PASS
02. Mỗi lần cấp có verifier mới + salt mới              -> PASS
03. Đảm bảo không lưu plaintext trong DB/log/queue      -> PASS
04. Temporary password đúng, chưa hết hạn               -> VERIFY_MATCH
05. Temporary password sai                              -> DENIED
06. Temporary password hết hạn                          -> DENIED cả khi password đúng
07. Kind không phải TEMPORARY                           -> không vào luồng temp
08. PHC/cost/algorithm bị hỏng                          -> FAIL_CLOSED trước KDF
09. Có password temp nhưng thiếu proof độc lập          -> không cấp full access
10. Grant sai account/purpose hoặc đã dùng              -> DENIED
11. Password mới giống password tạm                     -> REJECTED
12. Password mới thuộc blocklist                        -> REJECTED
13. Commit hợp lệ                                      -> PERMANENT, version tăng
14. Hai request cùng issuance/version                   -> chỉ một transaction thành công
15. Cấp lại thay đổi issuance_id                        -> grant/secret cũ không dùng
16. DB transaction rollback                             -> không báo changed
17. Commit thành công nhưng mất response                -> retry không overwrite
18. Reset request nặc danh nhắm account bình thường      -> không đổi credential
19. KDF concurrency spike                               -> bounded queue/throttle
20. Account tồn tại/không tồn tại                        -> không lộ qua pre-auth response
21. Mất MFA, có temp password đúng                       -> vẫn cần recovery/step-up
22. Account passkey-only                                -> không tự tạo temp password
23. Session/token phát trước reset                      -> chính sách revoke hiệu lực
24. KMS/Redis/email delivery gặp lỗi                     -> không fail-open/bỏ proof
25. Helpdesk yêu cầu đọc lại temp password              -> không thể đọc ngược; reissue
```

## 21. Ghi nhớ

- **Temporary password là bí mật có vòng đời ngắn, không phải thuật toán riêng**. Nó cần entropy cao, thời hạn, trạng thái, quyền hạn và cơ chế vô hiệu hóa.
- **Ưu tiên invitation/reset token một lần** cho onboarding và khôi phục khi có thể; không gửi password rõ qua email/chat/ticket chỉ vì thuận tiện.
- **Sinh bằng CSPRNG và tính entropy theo không gian thật**. Ví dụ 20 ký tự chọn đều từ alphabet 64 ký tự cho 120 bit; một password do con người tự đặt không tự có entropy ấy.
- **Khi dùng như password credential, vẫn hash trước khi lưu** bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt ngẫu nhiên và work factor được benchmark. KDF không thay expiry hoặc proof.
- **Mật khẩu tạm đúng không tự đủ quyền truy cập tài khoản hoặc tắt MFA**. Dùng restricted grant, bằng chứng độc lập và password mới không tái sử dụng bí mật tạm.
- **Kiểm tra expiry/trạng thái tại server và cập nhật nguyên tử với CAS** để chống replay, race, cấp lại hoặc request stale ghi đè password mới.
- **Sau khi đổi, kiểm soát session/token và thông báo**, không để JWT hoặc refresh token cũ tiếp tục quyền ngoài chính sách.
- **Chống online abuse và offline guessing ở các lớp khác nhau**: rate limiting/worker budget cho API, password KDF + salt/work factor cho verifier và bảo vệ mọi đường lộ plaintext.

### Tài liệu tham khảo

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token reset, link một lần, xử lý password mới, phản hồi chung và giới hạn số lần thử.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, scrypt, bcrypt, PBKDF2, salt, work factor, migration và bảo vệ verifier.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, MFA, chống brute force và quản lý luồng đăng nhập.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): giới hạn đường khôi phục MFA và kiểm soát thay authenticator.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu password/authenticator, recovery và biện pháp hạn chế thử đoán.
- [Python — secrets: Generate secure random numbers](https://docs.python.org/3/library/secrets.html): CSPRNG cho token, password và `choice`/`token_urlsafe`.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): API `hash()`, `verify()`, quản lý salt/cost và kiểm tra rehash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): cơ sở thuật toán và tham số memory-hard của Argon2id.
