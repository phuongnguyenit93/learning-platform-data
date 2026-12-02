# Timing attack

## 1. Timing attack là gì và vì sao liên quan đến password hashing?

**Timing attack** là một dạng **tấn công kênh phụ** (*side-channel attack*): thay vì phá thuật toán mật mã bằng toán học, đối phương quan sát **thời gian** mà hệ thống cần để xử lý các đầu vào khác nhau, từ đó cố suy ra thông tin không nên bị tiết lộ. Trong xác thực, thông tin rò rỉ có thể là một đoạn tiền tố của token bí mật, sự tồn tại của tài khoản hoặc trạng thái xử lý nội bộ.

Trong chương **Timing và constant-time** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu chung là **lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Timing attack nhắc chúng ta rằng **dùng đúng KDF là cần thiết nhưng chưa đủ**: cách so sánh kết quả, phân nhánh và phản hồi của API cũng cần được thiết kế an toàn.

Ví dụ dễ hình dung:

- Một hàm so sánh token dừng **ngay tại byte đầu tiên không khớp**. Đầu vào khớp nhiều byte đầu hơn có thể mất nhiều thời gian hơn, để lộ tín hiệu về tiền tố.
- Endpoint đăng nhập trả kết quả gần như tức thời nếu email không có trong DB, nhưng luôn chạy Argon2id nếu email tồn tại và mật khẩu sai. Đối phương có thể quan sát chênh lệch thời gian để **suy đoán tài khoản tồn tại**, dù thông báo lỗi giống nhau.
- Các tài khoản cũ dùng cost thấp và tài khoản mới dùng cost cao. Nếu timing bị quan sát, sự khác biệt có thể tiết lộ **nhóm cấu hình hoặc giai đoạn di trú** của tài khoản.

**Timing attack không đồng nghĩa với việc chỉ cần bấm giờ là lấy được mật khẩu.** Khả năng khai thác tùy mức chênh lệch, độ nhiễu của mạng/hệ điều hành, mức kiểm soát đầu vào, số lần đo, rate limiting và loại bí mật. Ta cần giảm **rò rỉ có thể kiểm soát**, không hứa rằng toàn bộ hệ thống có thể chạy đúng một thời lượng tuyệt đối trong mọi điều kiện.

### Mục tiêu học tập

Sau bài học, bạn sẽ:

1. Giải thích được mô hình quan sát và điều kiện khiến **timing discrepancy** trở thành kênh phụ.
2. Phân biệt **early-exit comparison** với **timing-safe/constant-time comparison** và hiểu giới hạn của mỗi cách.
3. Nhận diện rò rỉ ở phép so sánh token/MAC, tra cứu tài khoản, kiểm tra mật khẩu và nâng cấp hash.
4. Dùng API chuyên dụng như `hmac.compare_digest` và các hàm verify của thư viện Argon2id/bcrypt.
5. Thiết kế kiểm thử, giám sát và các lớp bảo vệ đăng nhập mà không ngộ nhận “constant-time ở một hàm” thành “constant-time cho toàn bộ API”.

## 2. Mô hình đe dọa: đối phương thực sự nhìn thấy gì?

Một kẻ tấn công từ xa thường không đọc được biến nội bộ của server. Họ chỉ gửi đầu vào rồi quan sát **thời gian hoàn thành request**, mã phản hồi, nội dung, kích thước response hoặc các tín hiệu khác. Trong mô hình có quyền thực thi code cùng máy/tiến trình, độ chính xác của phép đo và loại kênh phụ có thể khác hẳn.

```mermaid
flowchart TD
    A["Đối phương chọn đầu vào"] --> B["Gửi request hoặc gọi API"]
    B --> C["Hệ thống kiểm tra format / lookup / KDF / compare"]
    C --> D["Phản hồi và thời gian quan sát được"]
    D --> E{"Thời gian tương quan với dữ liệu bí mật?"}
    E -- "Có thể" --> F["Rò rỉ thông tin qua timing"]
    E -- "Không rõ" --> G["Nhiễu, tải hệ thống và giới hạn đo"]
    F --> H["Cần đánh giá khả năng khai thác thực tế"]
```

Thời gian quan sát thường là tổng của nhiều thành phần:

```text
T_observed =
    T_network
  + T_routing
  + T_database
  + T_KDF
  + T_comparison
  + T_policy_and_session
  + T_queue_and_scheduling
```

Không phải thành phần nào cũng do ứng dụng kiểm soát hoàn toàn. Mạng, CPU, garbage collection, cache, scheduler và các request khác có thể làm phép đo biến động. Tuy vậy, **nhiễu không phải một biện pháp bảo mật đáng tin cậy**: khi có thể lấy nhiều mẫu hoặc đo ở vị trí gần server, một chênh lệch có hệ thống vẫn có khả năng bị phát hiện.

### 2.1. Những điều kiện thường làm rủi ro tăng

- Có **đầu vào do đối phương kiểm soát** được đem so với dữ liệu bí mật hoặc kích hoạt các đường xử lý khác nhau.
- Thời gian xử lý phụ thuộc vào **số byte khớp**, một bit bí mật, trạng thái tài khoản hoặc các thuộc tính không nên lộ.
- Đối phương gửi được nhiều thử nghiệm hoặc đứng ở vị trí có độ nhiễu thấp.
- Hệ thống không giới hạn tần suất, không phát hiện thử nghiệm bất thường hoặc cho phép chọn chi phí KDF không kiểm soát.
- Khác biệt timing đủ lớn so với nhiễu, ví dụ nhánh **không chạy KDF** so với nhánh chạy KDF tốn hàng chục hoặc hàng trăm mili giây.

**Phân biệt mục tiêu:** trong password hashing, việc một phép so sánh **digest đã dẫn xuất** có thời gian hơi khác không tự tạo đường đoán từng ký tự mật khẩu. KDF trộn toàn bộ mật khẩu nên người tấn công không dễ điều khiển “byte thứ i của digest trùng” bằng cách chỉnh một ký tự mật khẩu. Mối nguy trực tiếp hơn thường là so sánh **token/MAC** theo tiền tố hoặc **phân biệt tài khoản tồn tại** qua thời gian. Dù vậy, phép so sánh verifier vẫn phải dùng primitive an toàn để tránh tạo kênh phụ không cần thiết.

## 3. Sai lầm kinh điển: so sánh dừng ở byte đầu tiên sai

Xét mã giả dưới đây: mỗi lần phát hiện hai byte khác nhau, hàm trả về ngay.

```python
def insecure_compare(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    for i in range(len(expected)):
        if expected[i] != supplied[i]:
            return False   # Early exit: số byte đã khớp có thể ảnh hưởng thời gian.
    return True
```

Nếu một token được so với bí mật bằng cơ chế này, thời gian xử lý có thể khác nhau khi đầu vào khớp 0, 1, 2, ... byte đầu. Ví dụ minh họa khái niệm:

| Đầu vào so với bí mật `ABCD...` | Số byte đầu trùng | Hành vi hàm trên |
| --- | ---: | --- |
| `X...` | 0 | Trả về sau lần so sánh đầu |
| `AX...` | 1 | Trả về sau lần so sánh thứ hai |
| `ABX...` | 2 | Trả về sau lần so sánh thứ ba |
| `ABCX...` | 3 | Trả về sau lần so sánh thứ tư |

**Bảng chỉ mô tả số bước logic**, không cung cấp số nanosecond hay bảo đảm các trường hợp luôn đo được khác nhau. Compiler, interpreter, CPU và môi trường mạng có thể khiến đo thực tế phức tạp hơn.

### 3.1. Đừng tự viết vòng lặp “không return sớm” rồi tự nhận an toàn

Một người có thể cố sửa thành “luôn duyệt hết byte”:

```python
def looks_constant_time(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0
```

Hàm này tránh early return trong vòng lặp, nhưng **không phải primitive constant-time đã được kiểm chứng**. Ngôn ngữ runtime, vòng lặp, thao tác với đối tượng, tối ưu hóa và kiểm tra độ dài vẫn ảnh hưởng hành vi. Với bí mật mật mã, nên gọi API đã được thiết kế cho so sánh timing-safe thay vì tự xây.

**Điểm cốt yếu:** không dựa vào phép `==` hoặc so sánh chuỗi thông thường như một **bảo đảm** constant-time khi đối chiếu MAC, token bí mật hoặc digest xác thực. Mỗi ngôn ngữ/thư viện có hành vi và cam kết khác nhau.

## 4. Timing-safe comparison và constant-time nghĩa là gì?

Trong mật mã học, một routine **constant-time đối với dữ liệu bí mật** được thiết kế để tránh các nhánh điều khiển, truy cập bộ nhớ hoặc thời lượng xử lý **phụ thuộc vào giá trị bí mật** trong phạm vi được xác định.

Điều đó **không có nghĩa**:

- Mọi request có cùng thời gian đến từng nanosecond.
- Hàm luôn mất thời gian như nhau với **mọi độ dài đầu vào**, thuật toán hay cấu hình.
- Toàn bộ endpoint login trở thành constant-time nếu chỉ dùng một hàm so sánh an toàn.
- Một thư viện được viết bằng C/Rust tự động khiến mọi wrapper, parser và database lookup an toàn thời gian.

### 4.1. Phạm vi lời hứa rất quan trọng

Ví dụ với hàm so sánh hai **digest có cùng độ dài đã biết**, mục tiêu là không tiết lộ vị trí byte đầu tiên không khớp. Hành vi với **kiểu dữ liệu khác hoặc độ dài khác** có thể được kiểm tra trước và làm lộ thông tin công khai như độ dài. Vì vậy, với MAC cố định 32 byte, hãy kiểm tra định dạng/chiều dài theo protocol **trước**, rồi so sánh hai giá trị byte 32 byte bằng primitive timing-safe.

Trong Python, `hmac.compare_digest(a, b)` được thiết kế để tránh so sánh ngắn mạch theo nội dung. Theo tài liệu Python, tham số phải tương thích về kiểu; chênh lệch độ dài/kiểu có thể làm lộ thông tin về loại hoặc độ dài, **không nhằm lộ giá trị byte**. Điều này lý giải vì sao nên xác định **loại byte và chiều dài cố định** theo format ngay từ đầu.

### 4.2. Thời gian và nhánh xử lý vẫn có thể khác nhau ở nơi khác

Một API có thể dùng `compare_digest` đúng cách nhưng vẫn:

1. Không tìm thấy tài khoản ⇒ trả lỗi trước KDF.
2. Tìm thấy tài khoản ⇒ chạy Argon2id rồi gọi `compare_digest`.

Nhánh đầu nhanh hơn đáng kể, khiến **sự tồn tại tài khoản** có thể bị suy ra. Đây là vấn đề của **control flow toàn endpoint**, không phải lỗi của `compare_digest`. Giải pháp cần đặt trong threat model của luồng xác thực, thay vì chỉ thay một phép so sánh.

## 5. Các vị trí dễ tạo timing side-channel trong hệ thống đăng nhập

| Vị trí | Nguồn khác biệt thời gian | Thông tin có thể lộ | Cách giảm rủi ro |
| --- | --- | --- | --- |
| So sánh token/MAC | Dừng ở byte đầu sai | Độ dài tiền tố trùng với bí mật | Primitive timing-safe, độ dài cố định, xác minh MAC theo thư viện |
| So sánh mật khẩu rõ | So sánh byte/chuỗi trực tiếp | Tín hiệu liên quan cấu trúc đầu vào bí mật | **Không lưu mật khẩu rõ**; dùng password KDF và verify API |
| Lookup tài khoản | Không có user thì bỏ qua KDF | Khả năng tài khoản tồn tại | Thông điệp chung, cân nhắc **dummy verifier** và giới hạn tải |
| Kiểm tra trạng thái tài khoản | Bị khóa/chưa xác minh/bị xóa đi đường khác | Trạng thái tài khoản | Thiết kế phản hồi, thứ tự kiểm tra và giám sát theo chính sách |
| Hash dùng cost khác nhau | bcrypt cost 10 so với 13, hoặc Argon2id memory/time khác | Thế hệ hash hoặc chính sách tài khoản | Rà soát timing, di trú hash, không tiết lộ metadata không cần thiết |
| Parser hash/token | Dữ liệu hỏng bị từ chối rất sớm | Khác biệt **định dạng hợp lệ/không hợp lệ**; đôi khi hỗ trợ suy đoán trạng thái | Validation, giới hạn tài nguyên, phản hồi thống nhất theo mục tiêu |
| Pepper/KMS/HSM | Nhánh gọi kho bí mật khác độ trễ | Phiên bản/kiểu xử lý hoặc trạng thái hệ thống | Quy trình fail-closed, timeout/metric, bảo vệ ranh giới khóa |
| MFA và cấp phiên | Nhánh thành công chạy thêm công việc | Đăng nhập đã thành công hay chưa | Không kỳ vọng che giấu thành công; bảo vệ phiên và bí mật đúng cách |

Không nhất thiết phải “xóa sạch mọi khác biệt” trong bảng: ví dụ đăng nhập thành công cần xử lý phiên và MFA, còn đăng nhập thất bại không làm điều đó. Mục tiêu là **tránh để thông tin chưa được phép lộ qua các đường nhánh**, đặc biệt là có/không có tài khoản hoặc giá trị của bí mật.

## 6. Ví dụ Python: so sánh MAC/digest theo cách timing-safe

Một MAC như HMAC-SHA-256 có đầu ra 32 byte. Khi ứng dụng cần so sánh **hai kết quả MAC đã được tính bởi thiết kế đúng**, hãy dùng `hmac.compare_digest` thay vì tự lặp byte.

```python
import hashlib
import hmac


def calculate_mac(key: bytes, message: bytes) -> bytes:
    return hmac.new(key, message, hashlib.sha256).digest()


def verify_mac(key: bytes, message: bytes, supplied_mac: bytes) -> bool:
    # Chiều dài MAC cố định theo giao thức; lỗi độ dài bị từ chối.
    if not isinstance(supplied_mac, bytes) or len(supplied_mac) != 32:
        return False
    expected_mac = calculate_mac(key, message)
    return hmac.compare_digest(expected_mac, supplied_mac)


# Chỉ dùng khóa và dữ liệu giả để minh họa.
key = b"demo-key-not-for-production"
payload = b"message"
tag = calculate_mac(key, payload)

assert verify_mac(key, payload, tag)
assert not verify_mac(key, b"other-message", tag)
```

**Ý nghĩa bảo mật:** phép so sánh của hai MAC 32 byte không cố tình dừng sớm khi byte đầu khác nhau. Việc từ chối độ dài sai trước khi so sánh **có thể tiết lộ chiều dài dự kiến 32 byte**, nhưng ở đây đó là **thông tin công khai thuộc giao thức**, không phải bí mật cần che giấu.

Không dùng ví dụ trên để **thay thế xác minh password hash** bằng HMAC-SHA-256 trực tiếp của mật khẩu. HMAC là primitive phù hợp cho MAC với khóa bí mật; lưu mật khẩu vẫn cần KDF như Argon2id, scrypt, bcrypt hoặc PBKDF2 theo chính sách đã duyệt.

### 6.1. Khi nào vẫn có thể sai dù dùng compare_digest?

- Một bên đưa vào chuỗi hex 64 ký tự, bên kia đưa vào byte digest 32 byte: **khác kiểu/biểu diễn**, không phải phép so sánh hai digest tương đương.
- Parser base64/hex không giới hạn kích thước hoặc cho dữ liệu nhập nhằng: có thể gây lỗi sớm, tăng tải hoặc rò rỉ trạng thái parser.
- Sau khi so sánh, code trả response rất khác nhau tùy kết quả có thể phù hợp hay không tùy giao thức; không nên giả định timing-safe comparator che giấu toàn bộ quyết định xác thực.
- Khóa MAC hoặc pepper bị lộ thì comparison timing-safe **không sửa được sự cố lộ bí mật**.

### 6.2. Ví dụ Node.js cho digest có độ dài cố định

Node.js có API `crypto.timingSafeEqual` để so sánh Buffer hoặc typed-array phù hợp. API yêu cầu hai đầu vào có cùng độ dài và có thể phát sinh lỗi nếu không đáp ứng; kiểm tra định dạng trước khi gọi.

```javascript
import { timingSafeEqual } from "node:crypto";

function compareFixedSha256Digest(a, b) {
  if (!Buffer.isBuffer(a) || !Buffer.isBuffer(b)) return false;
  if (a.length !== 32 || b.length !== 32) return false;
  return timingSafeEqual(a, b);
}
```

Đây vẫn chỉ là **đoạn so sánh**. Tài liệu Node.js lưu ý sử dụng `timingSafeEqual` không tự làm đoạn code **bao quanh nó** timing-safe. Cần kiểm soát parser, lookup, đường lỗi, cost KDF và quy trình xác thực toàn cục.

## 7. Password hash: dùng API verify thay vì tự đối chiếu chuỗi

Đối với mật khẩu, trình tự đúng là:

```text
stored verifier (algorithm + version + cost + salt + hash)
      + candidate password
      -> password KDF verify API
      -> kết quả hợp lệ/không hợp lệ
```

Không làm cách này:

```text
new_hash = password_hash(candidate, NEW_RANDOM_SALT)
return new_hash == stored_hash
```

**Lý do thứ nhất:** salt mới khiến hash mới khác bản lưu ngay cả khi mật khẩu đúng. **Lý do thứ hai:** so sánh chuỗi tùy ý không thay thế được thư viện verify và không nên dựa vào `==` để có lời hứa timing-safe.

### 7.1. Argon2id qua `argon2-cffi`

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB; tham số minh họa.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def make_password_verifier(password: str) -> str:
    return hasher.hash(password)


def verify_password(stored_phc: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
```

`verify` là API dành cho password hash, biết đọc salt/cost từ PHC string và thực hiện kiểm chứng theo triển khai thư viện. **Không cần và không nên tự tách hai trường digest rồi dùng một chuỗi so sánh khác để định nghĩa kết quả**. Nếu hash hỏng hoặc cost bất thường, hệ thống cần lớp kiểm soát format/tài nguyên và chính sách xử lý lỗi, tránh để một bản ghi sai yêu cầu cấp phát RAM vô hạn.

**Lưu ý:** Đoạn code minh họa xử lý kết quả xác minh; nó **không chứng minh mọi hoạt động bên trong Argon2id hoặc toàn endpoint có thời gian cố định**. Bảo vệ side-channel phải dựa vào thuật toán/triển khai được đánh giá, cấu hình và mô hình đe dọa thực tế.

### 7.2. bcrypt qua thư viện

```python
import bcrypt


def verify_bcrypt(stored_bcrypt_ascii: str, candidate: str) -> bool:
    try:
        password_bytes = candidate.encode("utf-8")
        encoded_hash = stored_bcrypt_ascii.encode("ascii")
        return bool(bcrypt.checkpw(password_bytes, encoded_hash))
    except (TypeError, UnicodeError, ValueError):
        return False
```

Lưu ý giới hạn **72 byte đầu vào** của nhiều triển khai bcrypt. Một số thư viện cũ cắt phần vượt giới hạn, thư viện mới có thể từ chối. Việc di trú verifier bcrypt legacy cần kiểm thử đúng quy tắc mã hóa/độ dài từng được sử dụng; không “chuẩn hóa” mật khẩu đầu vào tùy ý hoặc âm thầm cắt byte rồi tuyên bố tương thích.

### 7.3. PBKDF2-HMAC: tạo digest rồi so sánh byte cố định

Với PBKDF2, nếu format không có API verify mức cao, có thể dùng thư viện dẫn xuất chuẩn và `hmac.compare_digest` để so sánh byte:

```python
import hashlib
import hmac


def verify_pbkdf2_sha256(
    candidate: str,
    salt: bytes,
    iterations: int,
    expected_derived_key: bytes,
) -> bool:
    # Tham số đến từ bản ghi do server quản lý và phải được kiểm tra
    # bởi lớp parser/policy trước khi gọi hàm này.
    if not (isinstance(salt, bytes) and len(salt) == 16):
        return False
    if not (isinstance(expected_derived_key, bytes) and
            len(expected_derived_key) == 32):
        return False
    if not (isinstance(iterations, int) and
            100_000 <= iterations <= 2_000_000):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected_derived_key)
```

Ở đây giới hạn `iterations` và độ dài salt/derived key là **ví dụ policy**, không phải ngưỡng phù hợp cho mọi hệ thống. Với DB có bản ghi cũ dưới ngưỡng minh họa, cần có kế hoạch hỗ trợ/di trú thay vì đột ngột từ chối người dùng. Cost được lưu phải bị **giới hạn** vì metadata hỏng hoặc bị sửa có thể gây DoS.

Đối chiếu digest bằng `compare_digest` là một biện pháp chống rò rỉ ở **bước so sánh**. Nó không thể che giấu sự khác nhau giữa một lần PBKDF2 100.000 vòng và một lần 1.000.000 vòng.

## 8. Tài khoản không tồn tại: vì sao “lỗi chung” chưa đủ?

Xét một hệ thống xử lý như sau:

```text
login = query_user(email)
if login is None:
    return "Thông tin đăng nhập không đúng"

if not verify_password(login.hash, candidate):
    return "Thông tin đăng nhập không đúng"
```

Hai nhánh trả **cùng thông báo**, nhưng nhánh “tài khoản tồn tại” thường chạy KDF tốn thời gian; nhánh “không tồn tại” bỏ qua. Thời gian phản hồi có thể cung cấp tín hiệu **user enumeration**.

### 8.1. Dummy verifier: một phương án giảm khác biệt

Một biện pháp thường được cân nhắc là giữ một **dummy password hash hợp lệ đã tạo trước**, có thuật toán/cost tương đương chính sách phổ biến. Nếu không tìm thấy tài khoản, hệ thống vẫn gọi verifier trên dummy hash rồi mới trả lỗi.

```python
# Mã giả mức kiến trúc: DUMMY_PHC được tạo sẵn, dùng cùng
# thuật toán/cost được duyệt. Không tạo mới mỗi request.
def check_login(user_record, candidate_password):
    phc_to_verify = (
        user_record.password_hash
        if user_record is not None
        else DUMMY_PHC
    )
    matches = verify_password(phc_to_verify, candidate_password)
    return user_record is not None and matches
```

**Điều giải pháp này đạt được:** cả đường “không tìm thấy” và “tìm thấy” đều thực hiện một phép password KDF ở mức ý tưởng. Nó có thể **giảm** khác biệt lớn do thiếu KDF.

**Điều nó không bảo đảm:**

- DB lookup và cache vẫn có thể chênh thời gian.
- Tài khoản cũ dùng bcrypt, PBKDF2 hoặc Argon2id với cost khác dummy hash; timing vẫn có thể khác.
- Các nhánh kiểm tra account lock, MFA, pepper/KMS, rehash hoặc lỗi format có thời gian riêng.
- Nếu tải rất lớn, làm KDF cho mọi username không tồn tại có thể tăng CPU/RAM và tạo điểm DoS.

Vì vậy dummy verifier là **một lựa chọn thiết kế có trade-off**, không phải thủ thuật khiến API đạt constant-time hoàn hảo. Cần phối hợp chống enumeration bằng thông điệp chung, giới hạn thử, kiểm soát concurrency và cảnh báo truy cập bất thường.

### 8.2. Không dùng sleep tùy ý để “cân bằng tuyệt đối”

```text
KHÔNG coi đây là biện pháp đủ:
  if not user_exists:
      sleep(100 milliseconds)
```

Một khoảng ngủ cố định không tái tạo công việc CPU/RAM của KDF, không bù được biến động do tải/queue/DB và có thể tự gây nghẽn tài nguyên. Thêm jitter ngẫu nhiên cũng không bảo đảm chống việc tổng hợp nhiều mẫu đo. Nếu có điều tiết thời gian ở lớp phản hồi, nó chỉ là **lớp phụ** sau thiết kế luồng xác thực và kiểm soát tải đúng, cần có kiểm thử thực tế.

### 8.3. Kết quả đăng nhập không nhất thiết cần cùng thời lượng

Đăng nhập thành công sẽ cần tạo phiên, lưu audit và có thể chuyển sang MFA; đăng nhập thất bại không làm việc đó. Việc thời gian khác nhau giữa **thành công và thất bại** không tự động là lỗ hổng, vì phía client thường đã biết kết quả. Mục tiêu là không tiết lộ **các trạng thái không được phép quan sát**, như tài khoản tồn tại, tiền tố MAC hoặc cấu hình bí mật.

## 9. Tác động của salt, cost, pepper và di trú thuật toán

### 9.1. Salt không gây ra lỗi timing nếu được xử lý đúng

Salt là giá trị ngẫu nhiên riêng cho từng bản hash và có thể công khai. Verifier cần dùng lại **đúng salt đã lưu**. Salt không có nhiệm vụ che giấu thời gian xử lý; một thuật toán KDF có thể dùng các thao tác nội bộ phụ thuộc dữ liệu theo đặc tả, nên đánh giá side-channel phải dựa trên **thuật toán và thư viện**, không chỉ việc “có salt”.

### 9.2. Cost khác nhau sẽ tạo khác biệt lớn hơn phép so sánh vài byte

Ví dụ một tài khoản cũ dùng bcrypt cost 10, tài khoản mới dùng bcrypt cost 13. Chi phí mở rộng khóa của bcrypt tăng theo số mũ `2^cost`, do đó phần công việc chủ đạo của cost 13 lớn hơn khoảng **8 lần** cost 10, dù thời gian thực tế không nhất thiết đúng hệ số đó. Tương tự, Argon2id `m/t/p` và PBKDF2 iteration count thay đổi độ trễ.

Việc duy trì nhiều cost khác nhau là **cần thiết cho di trú có tương thích**. Không thể buộc verifier chạy cost mới để kiểm tra bản hash cũ mà không thay đổi kết quả tính toán. Vì vậy:

1. Chấp nhận rằng một số khác biệt theo **metadata lịch sử** có thể tồn tại.
2. Không tiết lộ cost của tài khoản tùy tiện qua API.
3. Nâng cấp hash **sau khi người dùng chứng minh biết mật khẩu đúng**.
4. Xem xét rủi ro enumeration theo từng thế hệ tài khoản, thiết kế rate limiting và giám sát.
5. Cập nhật DB có điều kiện khi rehash để tránh ghi đè đổi mật khẩu đồng thời.

### 9.3. Pepper và KMS/HSM

Pepper là bí mật bổ sung nằm ngoài DB, nếu dùng phải có cơ chế quản lý khóa và phiên bản. Một lệnh gọi KMS/HSM từ xa có thể làm độ trễ xác minh tăng hoặc khác nhau khi lỗi/thu hồi khóa. **Không** bỏ pepper để làm nhánh đăng nhập nhanh hơn khi kho bí mật lỗi. Thiết kế đúng là **fail closed**, quản lý timeout, giám sát và xử lý lỗi phụ thuộc phù hợp; tránh đưa mật khẩu hoặc pepper vào log.

## 10. Đánh giá timing attack trong môi trường kiểm thử

**Không thể chứng minh một hàm constant-time chỉ vì thử vài lần và thấy thời gian gần bằng nhau.** Ngược lại, một mẫu đo chênh lệch ở endpoint chưa đủ chứng minh có thể khai thác thành công. Cần tách **kiểm tra thiết kế**, **kiểm thử chức năng** và **đánh giá thống kê/kênh phụ**.

### 10.1. Kiểm tra thiết kế trước

- Có đoạn code nào so sánh MAC/token bí mật bằng vòng lặp dừng sớm hoặc dựa vào `==` như cam kết timing-safe không?
- Có nhánh **không tồn tại tài khoản** bỏ hẳn KDF trong khi nhánh sai mật khẩu chạy KDF không?
- Có trả trạng thái account disabled/reset/unknown quá khác biệt mà chính sách không cho phép biết không?
- Có cho client chọn cost, thuật toán, `m/t/p` hoặc iteration count để gây DoS không?
- Có code hash sai kiểu “tạo salt mới rồi so sánh hai chuỗi hash” không?
- Có dùng đúng API verify của thư viện Argon2id/bcrypt, `compare_digest` cho derived key cố định không?
- Có trường hợp legacy, pepper/KMS hoặc logic rehash tạo nhánh xử lý khác biệt đáng kể không?

### 10.2. Kiểm thử chức năng và lỗi

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| MAC đúng, độ dài đúng | Chấp nhận nếu các điều kiện khác đạt |
| MAC sai ở byte đầu hoặc cuối | Đều bị từ chối, không dựa vào early-exit tự viết |
| MAC sai độ dài/loại | Từ chối đúng protocol, không crash hoặc lộ stack trace |
| Mật khẩu đúng với hash hợp lệ | Verify thành công, tiếp tục chính sách MFA/phiên |
| Mật khẩu sai với hash hợp lệ | Verify thất bại, áp dụng giới hạn thử |
| Tài khoản không tồn tại | Thông điệp không làm lộ rõ tồn tại; đường dummy/KDF theo thiết kế |
| Hash hỏng hoặc cost vượt ngưỡng | Fail closed, kiểm soát CPU/RAM, ghi metric không có bí mật |
| Argon2id/bcrypt/PBKDF2 cost cũ | Verify đúng tham số lưu, rehash chỉ khi xác minh thành công |
| Pepper/KMS bị lỗi | Không downgrade sang verifier thiếu pepper, phản hồi an toàn |
| Tải login lớn hoặc request bất thường | Không hết RAM/CPU vì concurrency không được kiểm soát |

### 10.3. Đo timing một cách có trách nhiệm

Trong môi trường **được phép kiểm thử**, có thể so sánh **phân phối độ trễ** của các nhóm đầu vào giả định với cùng điều kiện tải, xem p50, p95, p99 và độ biến thiên. Cần nhiều mẫu, kiểm soát nhiễu, phân loại theo backend node/cost và xem xét các yếu tố ngoài mật mã như cache/DB. Không dùng mật khẩu thật hoặc token thật trong thử nghiệm, không gửi lượng request gây gián đoạn tới production.

Các công cụ đánh giá constant-time ở mức primitive có thể hỗ trợ rà soát mã nguồn/thư viện, nhưng cần chuyên môn và **không thay thế threat modeling**. Phát hiện khác biệt thống kê cần được kiểm tra nguồn gốc; **không phát hiện** khác biệt trong phép đo không phải bằng chứng hoàn toàn không có kênh phụ.

## 11. Biện pháp phòng vệ theo nhiều lớp

Một thiết kế chắc chắn kết hợp:

| Lớp | Việc cần làm | Mục tiêu |
| --- | --- | --- |
| **Primitive** | Dùng `compare_digest`, `timingSafeEqual`, API verify của thư viện KDF | Tránh so sánh bí mật dừng sớm |
| **Dữ liệu** | Dùng đúng salt/cost lưu, format có version và allowlist thuật toán | Không tạo đường lỗi/downgrade không kiểm soát |
| **Luồng xác thực** | Giảm khác biệt user-exists/user-not-found, dùng dummy verifier khi phù hợp | Hạn chế account enumeration |
| **Quản lý tài nguyên** | Giới hạn kích thước request, cost và số tác vụ KDF đồng thời | Chống DoS và giới hạn số phép đo |
| **Bảo vệ tài khoản** | Rate limiting, phát hiện credential stuffing, MFA/passkeys theo rủi ro | Chặn thử đoán trực tuyến và mật khẩu bị tái sử dụng |
| **Vận hành** | Giám sát latency/errors, kiểm thử regression, nâng cấp hash an toàn | Giảm rò rỉ khi triển khai phiên bản mới |
| **Bí mật** | Bảo vệ DB/backup, pepper nếu có, token và log | Giảm hậu quả khi một thành phần bị chiếm |

Điểm quan trọng: **timing-safe comparison là một lớp**, không phải toàn bộ chiến lược bảo vệ mật khẩu. Khi DB bị đánh cắp, kẻ tấn công có thể thử mật khẩu **ngoại tuyến** với salt/cost đã lưu, nên lựa chọn Argon2id hoặc KDF phù hợp và mật khẩu khó đoán vẫn là yêu cầu cốt lõi.

## 12. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Dùng `==` luôn là constant-time.” | Không có cam kết chung; dùng primitive chuyên dụng cho MAC/digest bí mật. |
| “Duyệt đủ byte bằng vòng `for` tự viết là chắc chắn constant-time.” | Runtime, compiler, truy cập bộ nhớ và độ dài vẫn quan trọng; cần thư viện được thiết kế và đánh giá. |
| “`compare_digest` khiến cả endpoint login constant-time.” | Nó chỉ xử lý một bước; lookup, KDF, DB, KMS và control flow vẫn khác nhau. |
| “Mọi chênh lệch timing đều đủ để lấy lại mật khẩu.” | Cần xét dữ liệu có thể kiểm soát, số mẫu, độ nhiễu và khả năng khai thác; không suy diễn từ một phép đo. |
| “Mạng có nhiễu thì timing attack không thể xảy ra.” | Nhiễu không phải biện pháp bảo mật; chênh lệch hệ thống có thể lộ qua nhiều mẫu. |
| “Nếu account không tồn tại, trả lỗi chung là đủ.” | Nếu bỏ qua KDF, timing vẫn có thể tiết lộ trạng thái tồn tại. |
| “Thêm `sleep` 100 ms là giải quyết hoàn toàn.” | Chờ cố định không bù được biến thiên KDF/DB và có thể gây DoS. |
| “Cứ làm KDF cho mọi request là không cần rate limiting.” | KDF là tài nguyên tốn kém; cần giới hạn thử và concurrency. |
| “Token có độ dài bí mật nên phải che giấu bằng compare_digest.” | Nhiều giao thức công bố độ dài token/MAC; điều cần che giấu là **giá trị**, với định dạng đã xác định. |
| “Hash đúng salt rồi so chuỗi bằng `==` là API verify chuẩn.” | Ưu tiên API verify của thư viện; nếu tự dẫn xuất PBKDF2, so byte bằng primitive an toàn. |
| “Pepper/KMS lỗi thì xác minh thiếu pepper cho nhanh.” | Downgrade nguy hiểm; phải fail closed. |
| “Đo vài request thấy bằng nhau nghĩa là đã chứng minh constant-time.” | Phép đo chưa đủ chứng minh; cần đánh giá thiết kế và kiểm thử có phương pháp. |

## 13. Bài tập tình huống và lời giải định hướng

### Bài 1 — Phép so sánh dừng sớm

**Đề:** Một API xác minh HMAC 32 byte bằng vòng `for`: gặp byte khác là `return False`. Vấn đề ở đâu? Thay bằng gì?

**Hướng giải:** Thời gian có thể phụ thuộc số byte đầu khớp và lộ thông tin về MAC. Dùng `hmac.compare_digest` cho hai kết quả byte có cùng độ dài theo protocol hoặc API kiểm chứng MAC của thư viện. Kiểm tra định dạng/độ dài riêng và không tự viết comparator.

### Bài 2 — Không có tài khoản thì bỏ qua KDF

**Đề:** Endpoint trả cùng thông điệp “Thông tin đăng nhập không đúng” cho hai trường hợp, nhưng account không tồn tại thì trả ngay, account tồn tại thì chạy Argon2id 100 ms. Còn nguy cơ nào?

**Hướng giải:** Timing có thể làm lộ **sự tồn tại tài khoản**. Cân nhắc dummy verifier đã tạo sẵn ở nhánh unknown-user để giảm chênh lệch KDF, cùng phản hồi chung, rate limiting, giới hạn concurrency và đo thực tế. Không hứa dùng dummy là hoàn toàn bằng thời gian.

### Bài 3 — compare_digest đã đủ chưa?

**Đề:** Một ứng dụng dùng `hmac.compare_digest` để so hai derived key PBKDF2 nhưng có tài khoản 100.000 vòng và tài khoản 900.000 vòng. Hai request sai mật khẩu có thể khác thời gian không?

**Hướng giải:** **Có.** So sánh byte đã an toàn hơn ở bước comparator, nhưng phần PBKDF2 trước đó có công việc khác nhau. Duy trì khả năng verify legacy, nâng cost sau xác minh thành công, giảm enumeration và giám sát rủi ro timing theo từng nhóm.

### Bài 4 — Byte digest và chuỗi hex

**Đề:** HMAC-SHA-256 sinh digest 32 byte, nhưng token được nhận dưới dạng hex 64 ký tự. Lập trình viên đưa một bên byte, một bên chuỗi hex vào `compare_digest`. Có đúng không?

**Hướng giải:** Không. Phải validate chuỗi hex theo format, decode sang **byte 32 byte**, sau đó so sánh với digest 32 byte. Chênh lệch kiểu/độ dài phải được xử lý rõ ràng; không trông chờ comparator tự hiểu hai cách biểu diễn khác nhau.

### Bài 5 — Chèn delay cố định

**Đề:** Nhóm muốn thêm `sleep(0.1)` khi user không tồn tại và kết luận API đã constant-time. Nhận xét?

**Hướng giải:** Không đủ. Độ trễ Argon2id thay đổi theo cost/tải và còn có DB, queue, KMS; sleep cố định không tương đương công việc KDF. Cần phân tích từng nhánh, cân nhắc dummy verifier, giới hạn thử và thử nghiệm phân phối thời gian. Chờ tùy ý có thể giảm năng lực phục vụ.

### Bài 6 — Có nên tự so hash Argon2id?

**Đề:** Ứng dụng lấy PHC Argon2id đã lưu, rồi gọi `hasher.hash(candidate)` tạo chuỗi mới và so với hash cũ bằng `==`. Tại sao thường thất bại dù mật khẩu đúng?

**Hướng giải:** Lời gọi `hash` mới tạo **salt mới**, nên hai chuỗi sẽ khác. Phải dùng `PasswordHasher.verify(stored_phc, candidate)` để thư viện đọc đúng salt/param đã lưu; chỉ sau xác minh thành công mới cân nhắc rehash với cost/salt mới.

### Bài 7 — Phát hiện sai khác bằng vài mẫu

**Đề:** Hai nhóm request trên hệ thống thử nghiệm cho thời gian trung bình hơi khác, nhưng mỗi nhóm chỉ có ba mẫu. Có thể kết luận đã có timing attack khai thác được không?

**Hướng giải:** Chưa. Cần threat model, kiểm tra code và dữ liệu bí mật liên quan, phép đo nhiều mẫu trong điều kiện kiểm soát, phân tích p50/p95/p99 và độ nhiễu. Chênh lệch có thể đến từ DB/cache/queue; ngược lại không phát hiện qua ba mẫu không chứng minh an toàn.

### Bài 8 — Đổi cost khi có nhiều node

**Đề:** Node A và B cùng phục vụ login. A vẫn dùng mật khẩu hash legacy với cost thấp, B bắt đầu ghi hash mới với cost cao. Cần điều kiện nào để tránh khóa người dùng và hạn chế rò rỉ không cần thiết?

**Hướng giải:** Deploy **reader tương thích thuật toán/format mới trên mọi node** trước khi đổi writer. Verify theo cost/salt trong hash cũ, rehash sau khi mật khẩu đúng và cập nhật có điều kiện. Bảo vệ API khỏi enumeration, kiểm soát KDF concurrency, theo dõi chênh lệch timing và xác định chính sách rollback tương thích.

## 14. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã xác định dữ liệu bí mật nào có thể bị suy ra từ timing và đối phương quan sát được đến đâu.
- [ ] Không so sánh MAC/token/digest bằng vòng lặp early-exit tự viết; dùng primitive timing-safe phù hợp.
- [ ] Đầu vào so sánh có kiểu, encoding và chiều dài đã được xác định theo giao thức.
- [ ] Dùng API verify Argon2id/bcrypt/scrypt của thư viện; PBKDF2 do thư viện dẫn xuất và so byte bằng primitive phù hợp.
- [ ] Salt ngẫu nhiên riêng cho từng hash; kiểm tra bằng salt/param đã lưu, không tự sinh salt mới lúc verify.
- [ ] Không lưu mật khẩu rõ, không log mật khẩu, pepper, token hoặc toàn bộ password hash.
- [ ] Đã phân tích luồng **user-not-found** và **wrong-password** để giảm khả năng account enumeration.
- [ ] Nếu dùng dummy verifier, đã benchmark và giới hạn tải KDF; không tuyên bố toàn bộ endpoint constant-time.
- [ ] Không bỏ qua cost/pepper khi lỗi hạ tầng; có giới hạn tài nguyên và chính sách fail-closed.
- [ ] Đã lập quy trình nâng cấp hash legacy sau verify thành công và cập nhật DB có điều kiện.
- [ ] Có rate limiting, chống credential stuffing, MFA/passkeys phù hợp và bảo vệ phiên.
- [ ] Có kiểm thử regression về nhánh xử lý, log an toàn và đo timing có phương pháp trên dữ liệu giả.
- [ ] Đã rà soát cả parser/DB/KMS/queue thay vì chỉ kiểm tra một lời gọi `compare_digest`.

**Tiêu chí hoàn thành:** Bạn giải thích được **timing attack là kênh phụ quan sát thời gian**, vì sao phép so sánh dừng sớm có thể lộ tiền tố bí mật, lúc nào nên dùng `hmac.compare_digest`/`timingSafeEqual` và API verify của KDF, cùng cách đánh giá **account enumeration, cost khác nhau, DoS và giới hạn của constant-time** trong một hệ thống đăng nhập thực tế.

### Tài liệu tham khảo

- [CWE-208 — Observable Timing Discrepancy](https://cwe.mitre.org/data/definitions/208.html): khái niệm và rủi ro rò rỉ qua thời gian.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): phản hồi lỗi xác thực, giảm user enumeration, bảo vệ luồng đăng nhập.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn KDF, salt, cost, pepper và di trú.
- [Python hmac — compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): phạm vi và giới hạn so sánh giảm nguy cơ timing attack.
- [Node.js crypto — timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b): yêu cầu độ dài và cảnh báo về code bao quanh.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): API `PasswordHasher.verify`, cấu hình và nâng cấp hash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): mô hình Argon2, biến thể và tham số.
