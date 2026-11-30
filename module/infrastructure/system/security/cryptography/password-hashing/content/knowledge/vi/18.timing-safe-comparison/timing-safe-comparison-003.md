# Constant-time comparison: so sánh an toàn về thời gian khi xác minh mật khẩu

**Constant-time comparison** (so sánh theo thời gian không phụ thuộc nội dung bí mật) là kỹ thuật so sánh các giá trị nhạy cảm, ví dụ giá trị dẫn xuất từ mật khẩu hoặc mã xác thực HMAC, sao cho đường thực thi của **phép so sánh** không dừng sớm chỉ vì hai giá trị khác nhau ở byte đầu, giữa hay cuối. Đây là một biện pháp giảm rò rỉ thông tin qua **timing side-channel** — kênh phụ dựa trên thời gian chạy.

Một đoạn mã so sánh thông thường có thể trả kết quả ngay tại byte khác đầu tiên. Nếu đối thủ có thể yêu cầu máy chủ kiểm tra nhiều giá trị và thu thập thời gian phản hồi trong điều kiện đủ thuận lợi, những chênh lệch nhỏ có thể góp phần làm lộ thông tin về giá trị được so sánh. Tuy nhiên, **dùng hàm constant-time không đồng nghĩa toàn bộ API đăng nhập sẽ có thời gian cố định**: tra cứu tài khoản, đọc KMS/pepper, chạy password KDF, kiểm tra MFA và tạo phiên đều có thể tạo ra khác biệt riêng.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, không sử dụng mã hóa có thể giải mã thay cho password hashing; hiểu salt và work factor của Argon2id, bcrypt, scrypt, PBKDF2; đồng thời bảo vệ luồng đăng nhập và nâng cấp hash. Bài thuộc chương **Timing và constant-time**, đi sâu vào **phép so sánh an toàn về thời gian** và ranh giới của biện pháp này trong hệ thống xác thực thật.

## 1. Timing side-channel xuất hiện từ đâu?

Xét cách so sánh hai mảng byte:

~~~text
function equals(a, b):
    if length(a) != length(b):
        return false

    for i from 0 to length(a) - 1:
        if a[i] != b[i]:
            return false       # Dừng ngay tại vị trí đầu tiên khác nhau

    return true
~~~

Khi các byte đầu khác nhau, vòng lặp có thể dừng sớm. Khi nhiều byte đầu giống nhau, nó có thể chạy lâu hơn. Đây gọi là **early-exit comparison**. Trong trường hợp phép so sánh thực hiện trên giá trị bí mật và đối thủ có thể lựa chọn đầu vào để thử, thời gian chạy có thể phụ thuộc vào **độ dài tiền tố trùng** (*matching prefix*).

~~~text
Giá trị bí mật:  A7 52 9C 31 4F ...
Ứng viên 1:     00 11 22 33 44 ...  -> khác tại byte 1
Ứng viên 2:     A7 00 22 33 44 ...  -> khác tại byte 2
Ứng viên 3:     A7 52 00 33 44 ...  -> khác tại byte 3
~~~

Những ví dụ byte trên chỉ minh họa nguyên tắc; không có bảo đảm rằng khác biệt sẽ đo được qua Internet trong mọi ứng dụng. Trên thực tế, nhiễu mạng, cache, hệ điều hành, trình biên dịch, runtime và giới hạn truy vấn có thể che lấp hoặc thay đổi tín hiệu. **Không nên coi nhiễu mạng là một kiểm soát bảo mật**: một ứng dụng đúng nên tránh tạo kênh rò rỉ không cần thiết ngay từ đầu.

Một số toán tử so sánh thông dụng, ví dụ so sánh chuỗi văn bản hoặc mảng byte bằng `==`, `===`, `memcmp`, không có hợp đồng rằng thời gian chạy độc lập với nội dung. Ngoài ra, việc tối ưu hóa compiler/JIT có thể làm thay đổi mã máy giữa các môi trường. Vì vậy, **không tự viết phép so sánh và tự tuyên bố constant-time chỉ dựa vào số vòng lặp nhìn thấy trong source**.

## 2. Constant-time có nghĩa chính xác là gì?

Trong ngữ cảnh so sánh digest hoặc authentication tag, một hàm được gọi là **timing-safe** khi thời gian hoặc luồng thao tác quan sát được của phép so sánh được thiết kế **không phụ thuộc vào giá trị các byte bí mật**, với các điều kiện đầu vào và mô hình thực thi đã xác định.

Khái niệm này cần phát biểu cẩn thận:

- **Không có nghĩa mất đúng cùng số nanosecond ở mọi lần gọi.** Scheduling, cache, CPU frequency và môi trường thực thi có thể làm thời gian dao động.
- **Không có nghĩa bất biến với độ dài đầu vào.** Nhiều API chỉ đảm bảo hành vi đối với hai chuỗi **cùng độ dài**; kiểm tra độ dài hoặc định dạng có thể từ chối sớm.
- **Không có nghĩa toàn bộ hàm xác thực/HTTP request là constant-time.** Nó chỉ giảm rò rỉ trong phạm vi thao tác so sánh.
- **Không có nghĩa giá trị bí mật không thể bị lộ qua kênh khác.** Bộ nhớ, log, thông báo lỗi, trạng thái tài khoản và luồng MFA vẫn cần bảo vệ.
- **Không biến password hashing thành mã hóa.** Verify là tính/đối chiếu một giá trị từ mật khẩu ứng viên, không phải giải mã hash để lấy mật khẩu gốc.

Trong thiết kế hàm so sánh dữ liệu nhạy cảm dài cố định, một cấu trúc khái niệm thường là tích lũy sự khác biệt của mọi byte rồi chỉ quyết định đúng/sai ở cuối:

~~~text
function compareFixedLengthConceptually(a, b, PUBLIC_LENGTH):
    differences = 0
    for i from 0 to PUBLIC_LENGTH - 1:
        differences = differences OR (a[i] XOR b[i])
    return differences == 0
~~~

Không có nhánh “khác tại byte `i` thì thoát” bên trong vòng lặp. Tuy nhiên, đoạn này **chỉ để hiểu thuật toán, không được sao chép thành primitive mật mã tự viết**. Ngôn ngữ, compiler/JIT, kiểu dữ liệu, ngoại lệ truy cập và mô hình runtime có thể phá giả định constant-time. Hãy dùng API được thư viện mật mã cung cấp và được đánh giá cho công việc này.

### Hai tiêu chí riêng biệt

| Tiêu chí | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Bảo vệ nội dung bí mật trong phép so sánh** | Thời gian có thay đổi theo byte đầu tiên khác nhau không? | `hmac.compare_digest`, `crypto.timingSafeEqual` với đầu vào hợp lệ |
| **Bảo vệ hành vi xác thực ở cấp hệ thống** | Có nhánh nào tiết lộ tài khoản tồn tại, hash cũ/mới hoặc kết quả MFA không? | Kiểm soát error response, rate limit, dummy verification và kiểm thử timing |

Một hệ thống cần cả hai, nhưng cách khắc phục và mức đảm bảo của chúng không giống nhau.

## 3. So sánh những dữ liệu nào cần timing-safe?

Không phải mọi phép so sánh trong chương trình đều mang cùng rủi ro. Sự phù hợp phụ thuộc vào giá trị có cần giữ bí mật hay không và liệu đối thủ có thể tạo truy vấn kiểm tra nhiều ứng viên.

| Giá trị được so sánh | Rủi ro nếu so sánh dừng sớm | Cách dùng phù hợp |
|---|---|---|
| **Digest dẫn xuất từ mật khẩu** ở tầng verify | Có thể tạo kênh rò rỉ về digest trong một số thiết kế tự so sánh | Ưu tiên API verify của password-hashing library; nếu buộc tự so sánh KDF output, dùng API constant-time đúng cách |
| **HMAC authentication tag** | Có nguy cơ rò tiền tố tag khi đối thủ chủ động gửi tag thử | Dùng API verify MAC/timing-safe comparison |
| **Token ngẫu nhiên hoặc giá trị dẫn xuất từ token bí mật** | Có thể tiết lộ tiền tố nếu so sánh trực tiếp token bí mật | Tùy giao thức, dùng so sánh timing-safe hoặc API xác minh token chuyên dụng |
| **Chữ ký số** | Tự so sánh bytes không thay thế việc xác minh chữ ký | Dùng API `verify signature` với thuật toán, khóa và định dạng đúng |
| **Mã OTP/MFA** | Một số cách so sánh có thể tạo kênh rò, nhưng kiểm soát thử đoán vẫn quan trọng | Dùng thư viện MFA phù hợp, hạn mức thử, chống dùng lại mã và so sánh an toàn |
| **Tên thuật toán, mã trạng thái hoặc identifier công khai** | Thường không cần giấu từng byte theo mô hình bí mật | Kiểm tra tính hợp lệ và quyền truy cập; không bắt mọi so sánh dữ liệu công khai phải constant-time |

**Trọng tâm của password verification:** nhà phát triển không nên lấy hai chuỗi hash rồi dùng so sánh chuỗi thông thường. Với bcrypt, Argon2id, scrypt hoặc PBKDF2, trước hết cần đảm bảo **đúng phép xác minh theo salt và tham số đã lưu**. Việc tối ưu so sánh cuối chỉ có ý nghĩa nếu toàn bộ phép dẫn xuất được thực hiện đúng.

## 4. API verify của password KDF và constant-time comparison

Trong cơ chế lưu mật khẩu, có hai bước logic:

~~~text
1. Dẫn xuất kết quả từ mật khẩu ứng viên
   candidateDigest = PasswordKDF(
       password = submittedPassword,
       salt = storedSalt,
       params = storedParams
   )

2. Quyết định có khớp hay không
   valid = secureCompare(candidateDigest, storedDigest)
~~~

Với thư viện cấp cao, hai bước thường được gói trong một API:

~~~text
valid = passwordHasher.verify(storedEncodedHash, submittedPassword)
~~~

**Nên dùng API verify/compare được thư viện cung cấp**, thay vì tự parse chuỗi, chạy lại KDF và so sánh digest nếu không thật sự cần. Thư viện phải được lựa chọn, phiên bản hóa và kiểm thử; không nên tự động cho rằng tất cả thư viện có tên `verify` đều đã được kiểm chứng về constant-time trên mọi nền tảng.

### Ví dụ bcrypt

Một chuỗi bcrypt thường chứa prefix, cost, salt và kết quả trong cùng định dạng, chẳng hạn:

~~~text
$2b$12$<22-ký-tự-salt><31-ký-tự-kết-quả>
~~~

Khi đăng nhập, `bcrypt.compare(password, storedHash)` (hoặc API tương đương) đọc salt/cost **của bản ghi cũ**. Nếu gọi `bcrypt.hash(password, cost)` lần nữa để tạo hash với salt mới rồi so chuỗi, kết quả thường khác dù mật khẩu đúng. Đó là **lỗi phép xác minh**, không chỉ là lỗi timing.

bcrypt còn có giới hạn **72 byte** đầu vào ở nhiều triển khai; Unicode có thể chiếm nhiều byte mỗi ký tự. Cần chính sách mã hóa và tương thích rõ ràng, tránh việc cắt mật khẩu âm thầm.

### Ví dụ Argon2id, scrypt và PBKDF2

Argon2id thường dùng chuỗi PHC chứa m/t/p, salt và digest. scrypt lưu N/r/p; PBKDF2-HMAC lưu PRF, iterations, salt và độ dài kết quả. Việc verify phải dùng **tham số trong bản ghi đã lưu**, sau khi kiểm tra chúng thuộc giới hạn an toàn, chứ không tự thay bằng tham số của hash mới nhất.

Nếu dùng API dẫn xuất mức thấp với PBKDF2, hệ thống phải tính lại đúng derived key và so sánh kết quả bằng primitive timing-safe. Lý do này **không** cho phép lưu `SHA256(password)` thay vì PBKDF2: SHA-256 quá nhanh để bảo vệ mật khẩu con người trước dò đoán ngoại tuyến, cho dù phép so sánh digest cuối đã timing-safe.

| Thành phần | Bảo vệ điều gì? | Không giải quyết điều gì? |
|---|---|---|
| Salt riêng | Giảm lợi thế tái dùng phép tính giữa hash | Không giấu mật khẩu, không tăng entropy của mật khẩu |
| Work factor / memory hardness | Làm mỗi phép đoán ngoại tuyến tốn công việc/tài nguyên | Không chặn trực tiếp mọi request thử mật khẩu qua API |
| Timing-safe comparison | Giảm phụ thuộc thời gian vào **byte bí mật trong bước so sánh** | Không che tổng thời gian tra DB, KDF, KMS, MFA |
| Rate limiting và giám sát | Giảm số lần thử online, kiểm soát abuse/DoS | Không giới hạn đối thủ dò trên bản sao database |
| MFA và kiểm soát phiên | Giảm rủi ro chiếm quyền sau khi mật khẩu bị biết | Không thay thế password KDF hoặc xử lý timing ở bước so sánh |

## 5. Kiểm tra độ dài và định dạng: tình huống dễ hiểu sai

Nhiều API comparison timing-safe nhận hai chuỗi byte **cùng độ dài**. Ví dụ Node.js `crypto.timingSafeEqual` ném lỗi nếu độ dài hai buffer khác nhau; Python `hmac.compare_digest` được thiết kế để tránh so sánh nội dung theo nhánh dừng sớm, nhưng sự khác biệt kiểu dữ liệu hoặc độ dài có thể ảnh hưởng timing.

Với một authentication tag hoặc password-KDF digest có độ dài **công khai và cố định**, có thể kiểm tra độ dài/định dạng **trước** khi gọi primitive so sánh:

~~~text
if publicFormatInvalid(input) or
   length(input) != REQUIRED_PUBLIC_TAG_LENGTH:
    reject

valid = timingSafeCompare(
    decodedSuppliedTag,
    recomputedExpectedTag
)
~~~

Điều này không phải là bảo đảm “mọi trường hợp đầu vào chạy cùng thời gian”. Đường định dạng sai có thể bị từ chối sớm; chấp nhận được nếu độ dài/định dạng ấy **không phải thông tin bí mật cần che giấu** theo giao thức. Nếu chính độ dài bí mật cần được bảo vệ, bài toán phức tạp hơn: cần giao thức và cấu trúc so sánh được thiết kế riêng, không thể chỉ thêm một lời gọi `timingSafeEqual`.

### Sai lầm với hai loại đầu vào

Nếu một bên là string UTF-8, bên kia là bytes decoded từ Base64, cần chuẩn hóa **đúng một quy tắc byte** trước khi so sánh. Không được dùng `str(a) == str(b)`, chuyển số sang chuỗi, `lowercase` hoặc `trim` trên digest/tag để “cho tiện”.

Với hex hoặc Base64, cần giới hạn kích thước chuỗi, xác nhận ký tự hợp lệ, decode đúng định dạng, kiểm tra độ dài byte rồi mới so sánh. Một số bộ giải mã mặc định chấp nhận biểu diễn không chính tắc; nếu giao thức yêu cầu canonical encoding, cần kiểm tra riêng. Nhưng không nên cung cấp lỗi khác nhau tiết lộ **trạng thái tài khoản** cho cùng một endpoint xác thực.

## 6. Thực hành Python: PBKDF2-HMAC và compare_digest

Ví dụ sau minh họa trường hợp ứng dụng **phải sử dụng API PBKDF2 ở mức thấp** vì định dạng lưu trữ do hệ thống quản lý. Nó dùng `hashlib.pbkdf2_hmac` để dẫn xuất và `hmac.compare_digest` để đối chiếu bytes cùng độ dài.

~~~python
import hashlib
import hmac

# Chỉ dùng để minh họa cấu hình phiên bản trong bài học.
# Chọn giá trị production theo chính sách hiện hành và benchmark.
ALLOWED_ITERATIONS = {600_000, 900_000}
DK_LENGTH = 32
SALT_LENGTH = 16

def verify_pbkdf2_sha256(password: str, record: dict) -> bool:
    if not isinstance(password, str):
        return False

    if record.get("algorithm") != "pbkdf2-hmac-sha256":
        raise ValueError("Unsupported stored credential format")

    iterations = record.get("iterations")
    salt = record.get("salt_bytes")
    expected = record.get("digest_bytes")

    if type(iterations) is not int or iterations not in ALLOWED_ITERATIONS:
        raise ValueError("Stored cost is not allowed")
    if not isinstance(salt, bytes) or len(salt) != SALT_LENGTH:
        raise ValueError("Invalid stored salt")
    if not isinstance(expected, bytes) or len(expected) != DK_LENGTH:
        raise ValueError("Invalid stored digest")

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=DK_LENGTH,
    )
    return hmac.compare_digest(candidate, expected)
~~~

Các giá trị `600_000`, `900_000` là **ví dụ cấu hình**, không phải khuyến nghị thời điểm hiện tại. Ứng dụng có nhiều thế hệ hash cần allowlist và chính sách tương thích được kiểm thử, đồng thời giới hạn số phép KDF đồng thời. Trường `salt_bytes` và `digest_bytes` trong ví dụ giả định **đã được decode an toàn** từ bản ghi; code đọc JSON/Base64 và kiểm tra tài khoản không được thể hiện ở đây.

Những điều ví dụ **không** tự giải quyết:

- Lỗi hash trong database phải được xử lý an toàn, log dạng metric không chứa bí mật và không tạo đường đăng nhập thành công.
- `compare_digest` giảm rò rỉ theo **nội dung bytes trong lần so sánh**, nhưng không làm `pbkdf2_hmac` hoặc việc truy cập database mất đúng cùng thời gian ở mọi request.
- Nếu tài khoản không tồn tại, hoặc có hash cũ với iteration thấp, cần chiến lược thống nhất phản hồi và đánh giá timing riêng.
- Nên ưu tiên password-hashing library cấp cao có API hash/verify/rehash khi nó đáp ứng yêu cầu hệ thống.

## 7. Thực hành Node.js: timingSafeEqual đúng điều kiện

Đối với mã xác thực HMAC/tag có độ dài cố định 32 byte, Node.js cung cấp `crypto.timingSafeEqual(a, b)`. API này yêu cầu hai vùng byte cùng độ dài; nếu khác, nó sẽ ném lỗi. Ví dụ:

~~~javascript
import { timingSafeEqual } from "node:crypto";

// Chỉ minh họa đối chiếu một tag SHA-256 32 byte do giao thức xác định.
// 'expectedTag' phải được tính lại bằng cơ chế xác thực có khóa tin cậy.
function verifyFixedLengthTag(suppliedHex, expectedTag) {
  if (!Buffer.isBuffer(expectedTag) || expectedTag.length !== 32) {
    throw new Error("Invalid internal tag configuration");
  }

  if (typeof suppliedHex !== "string" ||
      !/^[0-9a-fA-F]{64}$/.test(suppliedHex)) {
    return false;             // Format/tag length công khai không hợp lệ.
  }

  const supplied = Buffer.from(suppliedHex, "hex");
  if (supplied.length !== expectedTag.length) {
    return false;             // Kiểm tra phòng thủ, tránh exception của API.
  }

  return timingSafeEqual(supplied, expectedTag);
}
~~~

Ở đây tag được xử lý như một giá trị **có kích thước giao thức cố định**, và việc giải mã `hex` thực hiện sau khi xác nhận 64 ký tự hợp lệ. Không nên dùng ví dụ này để thay password-KDF verification bằng `timingSafeEqual(Buffer.from(password), Buffer.from(storedPassword))`: **mật khẩu không được lưu plaintext**, và hai chuỗi mật khẩu không phải hai digest đã được dẫn xuất đúng quy trình.

Node.js cũng nêu rõ rằng việc dùng `timingSafeEqual` không tự biến **mã xung quanh** thành timing-safe. Chẳng hạn một nhánh `if(accountNotFound) return false` trước khi chạy KDF, hay gọi KMS chỉ cho tài khoản tồn tại, vẫn có thể tạo khác biệt thời gian quan sát được.

### Vì sao không nên tự viết “so sánh constant-time” trong JavaScript?

Ngay cả một vòng lặp XOR đi qua mọi byte cũng có thể bị biến đổi bởi trình tối ưu JIT, tạo khác biệt trong cấp phát, kiểm tra biên, chuyển kiểu hoặc thu gom rác. Các library native/cryptographic primitive chuyên dụng có thể cung cấp hợp đồng phù hợp hơn. **Hãy ưu tiên API đã được đánh giá**, không dựa vào benchmark vài lần để tự chứng minh đoạn JavaScript tự viết là bảo mật về thời gian.

## 8. Trường hợp tài khoản không tồn tại: constant-time compare chưa đủ

Giả sử hệ thống:

~~~text
if account does not exist:
    return "Thông tin đăng nhập không đúng"

valid = argon2id.verify(account.passwordHash, submittedPassword)
if not valid:
    return "Thông tin đăng nhập không đúng"
~~~

Thông báo giống nhau, nhưng nhánh không tồn tại **không chạy Argon2id**. Nếu chênh lệch thời gian đủ rõ, đối thủ có thể thu thập tín hiệu về sự tồn tại tài khoản (*account enumeration*). Phép so sánh digest cuối cùng có thể hoàn toàn timing-safe mà **toàn bộ endpoint vẫn rò rỉ**.

### Một mô hình giảm chênh lệch

Một chiến lược là dùng **dummy credential** có định dạng và chi phí hợp lệ cho nhánh không tìm thấy tài khoản:

~~~text
account = loadAccount(identifier)

if account exists:
    hashForVerification = account.passwordHash
else:
    hashForVerification = approvedDummyHash

valid = passwordHasher.verify(
    hashForVerification,
    submittedPassword
)

if not account exists or not valid:
    return genericAuthenticationFailure()
~~~

Sử dụng dummy credential phải tuân theo giới hạn tài nguyên:

1. Dummy hash được tạo và quản lý an toàn, có cấu hình/chi phí thuộc policy cho phép; không được là hash do client cung cấp.
2. Tốc độ gọi verify vẫn phải được giới hạn; nếu kẻ tấn công gửi email không tồn tại hàng loạt, họ có thể khiến server chạy KDF đắt đỏ.
3. Khi database có nhiều phiên bản hash với cost khác nhau, một dummy hash **không làm mọi nhánh giống nhau**. Cần đánh giá chính sách migration và kết quả timing thực tế.
4. Thông báo, HTTP status, redirect, cookie, email thông báo và những bước kiểm tra khác cũng phải được xem xét, không chỉ latency.
5. Nếu account tồn tại nhưng bị khóa hoặc chưa kích hoạt, đường phản hồi cũng có thể tiết lộ thông tin; cần mô hình rủi ro và UX phù hợp.

Giảm account enumeration là mục tiêu về hành vi hệ thống, không phải một tuyên bố **constant-time tuyệt đối** cho mọi request.

## 9. Thời gian của KDF và sự khác nhau giữa bản ghi cũ/mới

Một hệ thống có thể chứa:

~~~text
Tài khoản A: bcrypt cost = 10
Tài khoản B: bcrypt cost = 13
Tài khoản C: Argon2id m=..., t=..., p=...
Tài khoản D: PBKDF2-HMAC iterations = ...
~~~

Việc xác minh đúng **phải dùng tham số của bản ghi đã lưu**. Nếu tăng cost mới và cố verify hash cũ bằng cost mới, mật khẩu đúng sẽ thất bại. Nhưng điều đó cũng có nghĩa latency có thể khác đáng kể giữa các bản ghi, ngay cả khi compare cuối đều timing-safe.

Hệ thống nên:

- Có định dạng phiên bản rõ ràng và allowlist thuật toán/chi phí để tránh bản ghi bất thường gây DoS.
- Chấp nhận việc các thuật toán có chi phí khác nhau trong giai đoạn chuyển đổi, nhưng đánh giá rủi ro enumeration theo mô hình đe dọa.
- Rehash từ **mật khẩu vừa xác minh đúng**, với salt mới và policy hiện hành, khi điều kiện xác thực đã được đáp ứng.
- Cập nhật có điều kiện để rehash không ghi đè mật khẩu mới được đổi ở request khác.
- Với tài khoản không đăng nhập, có chính sách chuyển tiếp hoặc đặt lại mật khẩu; không “giải mã” hash để chuyển đổi hàng loạt.

### So sánh thời gian không thay thế work factor

Một hàm timing-safe có thể trả kết quả đúng/sai mà không lộ tiền tố digest, nhưng nếu hệ thống lưu `SHA256(password)` không salt, đối thủ có bản sao database vẫn có thể đoán mật khẩu bằng lượng lớn phép SHA-256 nhanh. **Constant-time comparison không làm password hash chậm hơn và không sửa được một cơ chế lưu mật khẩu yếu.**

Argon2id, bcrypt, scrypt và PBKDF2-HMAC với salt/cost thích hợp phục vụ **độ khó dò đoán ngoại tuyến**. Timing-safe comparison phục vụ một loại **rò rỉ qua phép so sánh**. Đây là những yêu cầu độc lập và bổ sung nhau.

## 10. Những timing leak không nằm trong phép compare

Các nhánh xử lý sau đây thường nằm **ngoài** phạm vi mà hàm `compare_digest` hoặc `timingSafeEqual` có thể bảo vệ:

| Nguồn khác biệt | Tín hiệu có thể lộ | Hướng xem xét |
|---|---|---|
| Tra cứu account theo email/username | Có/không có tài khoản; đường cache khác nhau | Phản hồi chung, kiểm tra query timing, rate limit |
| Kiểm tra account bị khóa trước verify | Trạng thái tài khoản hoặc việc bị khóa | Thiết kế phản hồi an toàn và kiểm tra tính sẵn sàng |
| Hash legacy SHA-256 so với Argon2id | Loại/độ tuổi credential, có thể suy ra account | Lộ trình rehash, mô hình dummy và đo nhiều nhánh |
| Lấy pepper từ KMS chỉ cho một số account | Khác biệt I/O và lỗi vận hành | Quản lý bí mật theo policy và đánh giá latency |
| MFA chỉ kích hoạt cho account cụ thể | Sự tồn tại tài khoản, chính sách MFA hoặc trạng thái đăng nhập | Trạng thái challenge an toàn, không cấp phiên trước đủ yếu tố |
| Log hoặc thông báo gửi email khi login lỗi | Nhánh lỗi khác nhau, khác biệt tác vụ phụ | Xử lý bất đồng bộ có kiểm soát và không tiết lộ chi tiết |
| Đầu vào dài hoặc encoding Unicode khác nhau | Thời gian parse/validate và chuyển byte | Quy tắc giới hạn/canonicalization rõ ràng |
| Cạnh tranh CPU/RAM cho KDF | Latency cao, timeout, memory pressure | Giới hạn đồng thời, queue hữu hạn và benchmark |
| Lỗi hash hỏng hoặc tham số không được phép | Response khác biệt, exception, resource abuse | Validate format/cost, fail closed, không log bí mật |

Không nên giải quyết các nguồn này bằng cách **sleep một thời gian cố định** rồi kết luận API constant-time. Sleep thường không tạo ra thời gian thực sự đồng nhất, có thể bị lợi dụng để DoS và không loại bỏ chênh lệch bên dưới. Biện pháp hiệu quả hơn là **chuẩn hóa hành vi cần thiết, giới hạn thử đoán, giảm thông tin trả cho client và kiểm thử trên hệ thống thật**.

## 11. Tác động của tấn công online và offline

Hai mô hình phải được đánh giá riêng:

### Tấn công trực tuyến

Kẻ tấn công gửi nhiều request vào API xác minh. Họ có thể nhìn thấy mã phản hồi, thời gian, các trạng thái MFA và dấu hiệu khóa tài khoản. Tính toán KDF diễn ra trên **máy chủ**.

Biện pháp gồm rate limit theo tài khoản và rủi ro nguồn, quản lý số phép KDF đồng thời, thông báo lỗi nhất quán, MFA và so sánh digest/tag an toàn. Nếu dùng dummy verify, phải tính nó vào ngân sách CPU/RAM.

### Tấn công ngoại tuyến

Kẻ tấn công đã lấy được hash và salt từ database, có thể thử ứng viên trên phần cứng riêng. Họ **không cần đo thời gian endpoint** để thử nhiều mật khẩu. Dùng constant-time compare ở API không làm họ chậm lại đáng kể.

Biện pháp cốt lõi là **mật khẩu khó đoán, salt ngẫu nhiên riêng, work factor phù hợp**, ưu tiên memory-hard KDF như Argon2id khi nền tảng cho phép. Pepper có thể bổ sung lớp phụ thuộc bí mật phía máy chủ nếu được quản lý tách biệt; không thay salt hay KDF.

### Tình huống đặc biệt: bí mật có entropy cao

Đối với token ngẫu nhiên đủ entropy, có thể có thiết kế lưu digest hoặc HMAC để xác minh mà không lưu token plaintext. Mô hình này khác mật khẩu do con người tự chọn; không thể lấy lý do hash nhanh phù hợp cho một **token ngẫu nhiên mạnh** để áp dụng SHA-256 trực tiếp cho mật khẩu con người.

## 12. Cách kiểm thử timing-safe một cách thực tế

Kiểm thử nên chia thành hai phần:

**Phần 1 — Kiểm tra thiết kế và API được dùng**

- Bảo đảm code production thực sự dùng `verify` của thư viện password KDF, hoặc primitive so sánh timing-safe khi làm việc với tag/digest ở mức thấp.
- Xác nhận đầu vào đúng loại, đúng encoding, độ dài, phạm vi thuật toán và cost.
- Không có `return false` dựa vào **tiền tố trùng của digest bí mật** trong code tự viết.
- Xem tài liệu của runtime/thư viện về mức bảo đảm và giới hạn; kiểm soát phiên bản phụ thuộc.

**Phần 2 — Kiểm tra hành vi của toàn bộ endpoint**

- Đo nhánh đúng mật khẩu, sai mật khẩu, account không tồn tại, account bị khóa, hash cũ/mới, hash lỗi và MFA đang chờ.
- Ghi phân vị p50/p95/p99, số phép KDF, CPU/RAM, thông lượng và giới hạn tải; không chỉ một lần đo millisecond.
- So sánh phản hồi bên ngoài: HTTP status, body, header, cookie, redirect và thông báo lỗi.
- Dùng môi trường gần production để tránh kết luận từ laptop hoặc môi trường debug. Nhiễu và tải nền phải được nhận diện.
- Không công bố “đã chứng minh constant-time” chỉ vì hai histogram trông giống nhau; kiểm thử đo đạc có giới hạn thống kê và không thay thế phân tích source/primitive.

### Ma trận kiểm thử đề xuất

| Ca kiểm thử | Điều cần chứng minh |
|---|---|
| Digest/tag đúng và sai cùng độ dài | API so sánh hoạt động đúng; không dùng early-exit tự viết trên dữ liệu nhạy cảm |
| Sai tại byte đầu, giữa và cuối | Không có nhánh dừng sớm theo nội dung trong code do ứng dụng kiểm soát |
| Tag sai độ dài hoặc encoding | Bị từ chối an toàn, không ném exception chưa xử lý; format công khai được đánh giá |
| Hash password bị hỏng | Không cấp phiên, không cho giá trị cost bất thường gây quá tải |
| Mật khẩu đúng/sai với Argon2id/bcrypt/scrypt/PBKDF2 | Dùng đúng salt và tham số đã lưu; không sinh salt mới khi verify |
| Account không tồn tại và account có mật khẩu sai | Nội dung lỗi không liệt kê account; timing được đo theo mô hình đe dọa |
| Bản ghi cũ cost thấp và bản ghi mới cost cao | Có chính sách chuyển đổi và kiểm soát khác biệt thời gian |
| KMS/pepper không khả dụng | Fail closed, không bỏ lớp bí mật để login |
| Đăng nhập chưa hoàn tất MFA | Không được cấp phiên có đầy đủ quyền dù password đúng |
| Request đồng thời và tải cao | Rate limit/queue KDF giới hạn được CPU/RAM; không hạ cost âm thầm |
| Đổi mật khẩu trùng với rehash | Không ghi đè credential mới hơn, xử lý CAS/version đúng |
| Kiểm tra log và telemetry | Không chứa plaintext password, pepper, token hoặc full digest nhạy cảm không cần thiết |

**Lưu ý kiểm thử vi mô:** Kết quả benchmark một hàm compare trên máy phát triển không chứng minh bảo đảm ở mọi CPU/JIT/compiler. Khi yêu cầu bảo mật cao, cần đánh giá primitive và chuỗi biên dịch được sử dụng, có thể phối hợp công cụ phân tích side-channel và kiểm thử thống kê trong môi trường phù hợp.

## 13. Bài tập tình huống

### Tình huống A — Cùng thông báo lỗi, nhưng timing khác

Ứng dụng trả `"Thông tin đăng nhập không hợp lệ"` cho cả email không tồn tại và mật khẩu sai. Tuy nhiên, tài khoản không tồn tại được từ chối ngay, còn tài khoản có thật phải chạy Argon2id.

**Phân tích:** Phép compare ở cuối có thể timing-safe, nhưng tổng thời gian endpoint vẫn khác. Cần rate limit, kiểm tra khả năng enumeration và cân nhắc dummy credential hợp lệ với giới hạn tài nguyên. Thông báo giống nhau là cần thiết nhưng chưa đủ.

### Tình huống B — Dùng `timingSafeEqual` với hai Buffer khác độ dài

Nhà phát triển gọi `timingSafeEqual(Buffer.from(userTag, "hex"), expectedTag)` mà không xác nhận định dạng tag. Một số request có độ dài khác gây exception.

**Phân tích:** Kiểm tra kiểu dữ liệu, encoding và độ dài công khai trước phép so sánh; chỉ gọi `timingSafeEqual` với hai Buffer hợp lệ cùng độ dài. Xử lý lỗi không làm lộ dữ liệu nội bộ. Đây không phải lý do để tự viết vòng lặp compare.

### Tình huống C — Dùng `===` để so hai bcrypt hash strings

Trong đăng nhập, server băm lại mật khẩu được nhập bằng bcrypt với salt mới, rồi dùng `===` để so với hash đã lưu.

**Phân tích:** Lỗi trước tiên là **sai phép xác minh**: hai hash sử dụng salt khác thường không trùng. Phải gọi `bcrypt.compare(password, storedHash)`; thư viện lấy salt/cost cũ, đồng thời xử lý việc đối chiếu theo cách được thiết kế.

### Tình huống D — Đổi compare để bảo vệ database không salt

Ứng dụng lưu `SHA256(password)` không salt. Đội phát triển thay `==` bằng `compare_digest` rồi kết luận hệ thống đã chống được dò mật khẩu offline.

**Phân tích:** Timing-safe comparison không thay đổi độ rẻ của các phép SHA-256 ngoại tuyến. Cần chuyển sang KDF chuyên dụng (thường Argon2id nếu phù hợp) với salt riêng và chi phí được benchmark, đồng thời có kế hoạch rehash/đặt lại mật khẩu.

### Tình huống E — Bảo vệ timing bằng một lệnh sleep

Nhóm thêm `sleep(200ms)` cho mọi lần đăng nhập thất bại.

**Phân tích:** Sleep không loại bỏ khác biệt từ DB/KDF/pepper hoặc mã trạng thái, và có thể làm tăng số request chờ, gây DoS. Nên giảm các nhánh tiết lộ thông tin, giới hạn yêu cầu và kiểm thử; nếu dùng điều tiết độ trễ theo rủi ro thì phải là một phần của chính sách chống lạm dụng, không được quảng bá thành constant-time của toàn bộ hệ thống.

### Tình huống F — Nâng cost tạo chênh lệch mới

Một nhóm tăng Argon2id cost cho tài khoản mới; tài khoản cũ vẫn cần verify theo cost cũ, khiến latency lệch nhau.

**Phân tích:** Không thể verify bản ghi cũ bằng tham số mới nếu chưa rehash. Cần hỗ trợ legacy có kiểm soát, rehash từ mật khẩu đã xác minh đúng với salt mới, và xem xét tín hiệu timing cùng kế hoạch loại bỏ hash cũ.

## 14. Checklist trước khi triển khai

- [ ] Phân biệt **constant-time comparison của một giá trị nhạy cảm** với **thời gian của toàn bộ API xác thực**.
- [ ] Không dùng so sánh dừng sớm hoặc so sánh string thông thường cho authentication tag/digest cần bảo mật; ưu tiên API timing-safe.
- [ ] Password verification dùng API `verify/compare` của KDF được kiểm chứng, không hash lại bằng salt mới hoặc giải mã hash.
- [ ] Khi dùng primitive mức thấp, kiểm tra loại và độ dài byte công khai trước so sánh; không bỏ qua exception/format lỗi.
- [ ] Hiểu giới hạn của Python `hmac.compare_digest` và Node.js `crypto.timingSafeEqual` trong ngôn ngữ/runtime thực tế.
- [ ] Có salt riêng, chi phí Argon2id/bcrypt/scrypt/PBKDF2 đã benchmark, chính sách encoding và giới hạn đầu vào phù hợp.
- [ ] Kiểm tra allowlist thuật toán/phiên bản và giới hạn cost trước khi xử lý hash đã lưu.
- [ ] Đã đánh giá nhánh tài khoản không tồn tại, locked/disabled, legacy hash và khác biệt từ KMS/MFA.
- [ ] Có thông báo lỗi chung, rate limit, giới hạn KDF đồng thời và chính sách chống account enumeration/DoS.
- [ ] Không cấp phiên có đầy đủ quyền trước khi hoàn tất MFA và kiểm tra trạng thái tài khoản.
- [ ] Có rehash sau xác minh thành công, salt mới, CAS/credential version và lộ trình xử lý hash lỗi thời.
- [ ] Có unit test và integration/load test cho nội dung lỗi, timing, concurrency, Unicode, bản ghi hỏng, và log không chứa bí mật.

**Kết luận:** Constant-time comparison giúp hạn chế việc **thời gian so sánh phụ thuộc vào byte bí mật giống nhau tới đâu**, nhưng phạm vi bảo vệ chủ yếu nằm ở thao tác đối chiếu. Trong password hashing, nên dùng API xác minh của Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC theo salt và work factor của hash đã lưu, thay vì tự so sánh chuỗi. Muốn an toàn trước cả dò đoán ngoại tuyến và khai thác timing trực tuyến, hệ thống còn cần **KDF có chi phí phù hợp, salt riêng, phản hồi đăng nhập không dễ liệt kê tài khoản, rate limit, MFA, kiểm soát CPU/RAM và kế hoạch nâng cấp hash**. Một phép so sánh tốt là cần thiết ở đúng nơi, nhưng không thay thế thiết kế xác thực an toàn ở cấp hệ thống.
