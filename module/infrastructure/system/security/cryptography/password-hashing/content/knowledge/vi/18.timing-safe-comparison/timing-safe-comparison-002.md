# So sánh chuỗi không an toàn: timing leak và cách phòng tránh

> **Chương:** Timing và constant-time
>
> **Phạm vi học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Nhận diện phép so sánh chuỗi bí mật có thời gian phụ thuộc dữ liệu, hiểu cơ chế rò rỉ thông tin qua thời gian, biết sử dụng API so sánh an toàn cho MAC/token, đồng thời **không nhầm** việc so sánh constant-time với quy trình xác minh password hash đầy đủ.

## 1. Vì sao một phép so sánh chuỗi lại liên quan đến bảo mật?

Ứng dụng xác thực thường cần kiểm tra một giá trị do client gửi so với một giá trị đã lưu hoặc vừa tính toán: mật khẩu, mã xác thực thông điệp (**MAC**), chữ ký HMAC, API token, token đặt lại mật khẩu, nonce hay một mã dùng một lần.

Một phép so sánh thông thường có thể **trả kết quả ngay khi tìm thấy ký tự khác nhau đầu tiên**. Nếu kẻ tấn công được phép gửi nhiều giá trị thử và quan sát thời gian xử lý, chúng có thể suy luận gián tiếp **bao nhiêu byte đầu đã khớp**. Đây là một dạng *timing side channel* — kênh rò rỉ thông tin qua thời gian.

Ví dụ khái niệm, giả sử bí mật server giữ là một chuỗi và hàm kiểm tra chạy từ trái sang phải:

~~~text
Bí mật đúng:     7FQ8M2...
Giá trị thử A:   XXXXXX...     -> sai ngay ký tự đầu
Giá trị thử B:   7XXXXX...     -> phải kiểm tra thêm một ký tự
Giá trị thử C:   7FXXXX...     -> phải kiểm tra thêm hai ký tự
Giá trị thử D:   7FQXXX...     -> phải kiểm tra thêm ba ký tự
~~~

Đây là **ví dụ giải thích nguy cơ**, không phải khẳng định mọi phép so sánh trong mọi ngôn ngữ thực hiện từng ký tự như vậy. Trình biên dịch, runtime, CPU và cách triển khai hàm so sánh quyết định chi tiết thời gian thực tế. Tuy nhiên, khi bảo mật phụ thuộc vào việc không tiết lộ byte của bí mật, **không được giả định toán tử so sánh chuỗi thông thường là constant-time**.

### Mô hình tấn công

Kịch bản có rủi ro khi hội đủ các yếu tố:

1. Server giữ một giá trị bí mật, chẳng hạn MAC hoặc token.
2. Đối thủ có thể gửi nhiều ứng viên và nhận phản hồi.
3. Đường kiểm tra có thời gian phụ thuộc vào dữ liệu đang được so sánh.
4. Đối thủ có thể thu thập và phân tích đủ mẫu để giảm nhiễu từ mạng hoặc tải máy chủ.

Tấn công đo thời gian từ xa thường khó hơn đo trong cùng tiến trình vì có độ trễ mạng, hàng đợi và nhiễu hệ thống; **khó không có nghĩa là bất khả thi**. Không nên xem nhiễu mạng là một cơ chế bảo vệ mật mã.

## 2. So sánh không an toàn hoạt động như thế nào?

### 2.1. Vòng lặp thoát sớm

Một triển khai **cố ý dễ hiểu nhưng không an toàn**:

~~~python
def insecure_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    for i in range(len(a)):
        if a[i] != b[i]:
            return False  # Thoát sớm ở byte đầu tiên sai.

    return True
~~~

Với các chuỗi cùng độ dài, số vòng lặp trong mã này phụ thuộc vào vị trí của byte khác nhau đầu tiên. Đây là sai sót hiển nhiên nếu **a** hoặc **b** chứa giá trị nhạy cảm phải được kiểm tra mà không được để lộ tiền tố.

Trong dạng rất đơn giản này, thời gian thực hiện có thể được diễn giải gần đúng bằng:

\[
T \approx T_0 + k \cdot T_{\mathrm{step}},
\]

trong đó **k** là số byte đầu cần kiểm tra trước khi phát hiện khác biệt. Đây là mô hình định tính: không phải công thức đo thời gian chính xác trên mọi CPU hoặc ngôn ngữ.

### 2.2. Toán tử so sánh thông thường

Các biểu thức sau **không nên được coi là có bảo đảm constant-time**:

~~~python
# Không dùng toán tử == nếu tính bảo mật yêu cầu timing-safe comparison.
if provided_tag == expected_tag:
    accept_request()
~~~

~~~javascript
// Cũng không có bảo đảm constant-time cho secret comparison.
if (providedToken === storedToken) {
  allowAccess();
}
~~~

Điều này **không có nghĩa mọi phép == hay === đều luôn lộ tiền tố theo cùng một quy tắc**. Vấn đề là các toán tử đó không cung cấp hợp đồng mật mã bảo đảm thời gian không phụ thuộc nội dung bí mật. Các tối ưu runtime, độ dài và cách biểu diễn chuỗi còn có thể tạo các dạng biến thiên khác.

### 2.3. So sánh độ dài cũng có thể tiết lộ thông tin

Hàm thường kiểm tra độ dài trước khi so từng byte. Nếu **độ dài của bí mật là thông tin cần giấu**, nhánh thoát sớm khi độ dài không bằng nhau cũng có thể là side channel.

Trong nhiều giao thức MAC, độ dài tag là **cố định và công khai** (ví dụ HMAC-SHA256 cho đầu ra 32 byte), nên từ chối đầu vào sai độ dài không tiết lộ bí mật mới. Nhưng khi kiểm tra một chuỗi bí mật có độ dài không công khai, cần thiết kế **toàn bộ giao thức** để không vô ý làm lộ độ dài.

## 3. Timing-safe và constant-time nghĩa là gì?

Một phép so sánh **timing-safe** được thiết kế để thời gian xử lý **không phụ thuộc vào vị trí byte khác nhau** đối với đầu vào thuộc miền được hỗ trợ, thường là **hai buffer cùng độ dài**. Nó không tìm cách giấu độ dài của buffer nếu API công khai yêu cầu chúng có cùng kích thước.

Một thiết kế minh họa về việc kiểm tra mọi byte:

~~~text
Chỉ khi độ dài đầu vào đã bằng nhau:
    diff = 0
    với mỗi vị trí i:
        diff = diff OR (a[i] XOR b[i])
    kết quả khớp khi diff == 0
~~~

Vòng lặp trên thể hiện ý tưởng: không trả về khi vừa thấy một byte sai, mà duyệt tất cả vị trí. **Đừng tự hiện thực ví dụ này trong production**: trình biên dịch có thể tối ưu, runtime có thể có nhánh/tra cứu phụ thuộc dữ liệu, và việc chứng minh constant-time ở mức máy không đơn giản. Dùng API được xây dựng, kiểm thử và duy trì cho mục đích mật mã.

**Hai giới hạn quan trọng:**

- “Constant-time” thường mang nghĩa **không phụ thuộc nội dung bí mật trong một phép toán cụ thể**, không phải mọi yêu cầu luôn có cùng thời gian thực tế đến từng nano giây. Scheduling, cache, CPU và mạng vẫn gây biến thiên.
- Một API timing-safe chỉ bảo vệ **bước so sánh**. Nếu code trước hoặc sau bước đó phân nhánh theo bí mật, trả lỗi khác nhau hoặc sử dụng thời gian khác nhau, cả luồng vẫn có thể rò rỉ.

## 4. Python: dùng hmac.compare_digest cho MAC hoặc token

Trong Python, **hmac.compare_digest()** được thiết kế để so sánh an toàn hơn trước việc lộ tiền tố qua thời gian. Khi có thể, hãy làm việc với **byte**, không tự so chuỗi Unicode hay viết vòng lặp so từng ký tự.

Ví dụ kiểm tra tag HMAC-SHA256 của một thông điệp (giả định khóa bí mật được cấp từ secret manager của ứng dụng):

~~~python
import hmac


def verify_hmac_sha256(
    message: bytes,
    received_tag_hex: str,
    secret_key: bytes,
) -> bool:
    # HMAC-SHA256 đầy đủ có 32 byte = 64 ký tự hex.
    # Độ dài tag là thông số công khai của giao thức này.
    if not isinstance(received_tag_hex, str) or len(received_tag_hex) != 64:
        return False

    try:
        received_tag = bytes.fromhex(received_tag_hex)
    except ValueError:
        return False

    expected_tag = hmac.digest(secret_key, message, "sha256")
    return hmac.compare_digest(expected_tag, received_tag)
~~~

Trong đoạn mã:

1. **HMAC** dùng một khóa bí mật để xác thực tính toàn vẹn/nguồn gốc của thông điệp. Khóa phải lấy từ hệ thống quản lý bí mật, không hard-code hoặc ghi log.
2. Độ dài tag là **một phần của giao thức**, không phải điều cần suy ra từ dữ liệu bí mật.
3. Sau khi parse, hai đầu vào của compare_digest là **byte** và có cùng độ dài mong đợi.
4. Không dùng toán tử == để so tag và không in nội dung tag hoặc khóa ra log.

**Lưu ý:** compare_digest() có thể để lộ thông tin về **kiểu hoặc độ dài** khi chúng không phù hợp; bảo đảm của nó không bao gồm việc che giấu độ dài đầu vào. Từ chối tag sai kiểu/độ dài là hợp lý trong giao thức HMAC-SHA256 với độ dài tag công khai.

### Token có entropy cao khác mật khẩu con người

Một reset token được tạo ngẫu nhiên với entropy cao có mô hình đe dọa khác mật khẩu người dùng chọn. Khi chỉ cần lưu token để xác minh, hệ thống có thể lưu **digest của token ngẫu nhiên đủ mạnh** và dùng compare_digest ở bước so khớp byte, đồng thời bảo vệ thời hạn, sử dụng một lần và quyền truy cập:

~~~python
import hashlib
import hmac
import secrets


def issue_reset_token() -> tuple[str, bytes]:
    raw_token = secrets.token_urlsafe(32)  # Token ngẫu nhiên, entropy cao.
    stored_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    return raw_token, stored_digest


def token_matches(presented_token: str, stored_digest: bytes) -> bool:
    if not isinstance(presented_token, str):
        return False
    candidate_digest = hashlib.sha256(
        presented_token.encode("utf-8")
    ).digest()
    return hmac.compare_digest(candidate_digest, stored_digest)
~~~

Đây chỉ là **ví dụ lưu và so khớp token**, chưa có logic gắn token vào tài khoản, lưu database, hạn sử dụng, thu hồi/sử dụng một lần hay giới hạn tốc độ. Các phần đó bắt buộc phải có trong hệ thống thật. SHA-256 thích hợp cho **token ngẫu nhiên có entropy cao** trong một thiết kế phù hợp; **không được áp dụng cách làm đó cho mật khẩu do người dùng lựa chọn**, vì SHA-256 là hàm băm quá nhanh trước dò đoán ngoại tuyến.

## 5. Node.js: dùng crypto.timingSafeEqual đúng điều kiện

Trong Node.js, thư viện chuẩn **node:crypto** cung cấp **timingSafeEqual()** để so sánh các vùng dữ liệu byte có cùng độ dài.

~~~javascript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhookHmac(messageBuffer, providedHex, secretKey) {
  // HMAC-SHA256: 32 byte tương ứng 64 ký tự hex công khai.
  if (
    typeof providedHex !== "string" ||
    !/^[0-9a-fA-F]{64}$/.test(providedHex)
  ) {
    return false;
  }

  const received = Buffer.from(providedHex, "hex");
  const expected = createHmac("sha256", secretKey)
    .update(messageBuffer)
    .digest();

  // timingSafeEqual cần hai vùng dữ liệu bằng nhau về độ dài.
  return timingSafeEqual(expected, received);
}
~~~

**Các điều cần nhớ với timingSafeEqual:**

- Đây là API so sánh buffer/byte, **không dùng toán tử === để so chữ ký HMAC**.
- Hai đầu vào phải **bằng độ dài**; nếu khác, API sẽ báo lỗi. Ví dụ kiểm tra định dạng tag trước, vì độ dài của HMAC-SHA256 đã được quy định công khai.
- Sử dụng **đúng bytes của thông điệp đã được ký**, không tùy tiện parse JSON rồi serialize theo thứ tự mới; nếu thay đổi bytes thì HMAC khác và xác minh không còn chính xác.
- Tên hàm không bảo đảm **mã bao quanh** là constant-time. Việc tra cứu người dùng, phân quyền, trả lỗi hoặc xử lý nhánh khác vẫn phải được đánh giá riêng.
- Không cố “sửa” tag sai độ dài bằng cách tự cắt hoặc thêm zero rồi xem như hợp lệ. Giao thức nên quy định rõ độ dài và từ chối input không đúng định dạng.

## 6. Với password hashing, không so sánh chuỗi hash theo cách thủ công

Đây là điểm đặc biệt quan trọng trong học phần password hashing.

### Sai: hash mật khẩu ứng viên rồi so hai chuỗi

~~~python
# SAI: PasswordHasher tự tạo salt ngẫu nhiên cho từng lần hash,
# do đó hai lần hash cùng mật khẩu thường tạo encoded hash khác nhau.
candidate_hash = hasher.hash(candidate_password)

if candidate_hash == stored_password_hash:
    allow_login()
~~~

Đoạn mã trên sai **ngay cả trước khi xét tới timing leak**: vì salt mới khác salt lưu trong hash cũ, hai chuỗi Argon2id không thể được so trực tiếp theo cách đó.

### Đúng: gọi API verify của thư viện password hashing

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, tham số minh họa.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def password_matches(candidate_password: str, stored_hash: str) -> bool:
    try:
        # Thư viện đọc salt và m/t/p từ stored_hash, rồi verify.
        return hasher.verify(stored_hash, candidate_password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Lỗi record/cấu hình cần được cảnh báo nội bộ, không log bí mật.
        raise RuntimeError("Stored password hash cannot be verified") from exc
~~~

**Vì sao API verify đúng hơn?**

1. Nó dùng **salt đã lưu**, không tạo salt mới để đối chiếu hai chuỗi đã mã hóa.
2. Nó đọc **thuật toán và work factor** từ dữ liệu hash, giúp xác minh bản ghi cũ theo đúng tham số tạo ra nó.
3. Thư viện mật mã được thiết kế để kiểm tra digest theo cơ chế phù hợp, thay vì ứng dụng tự so sánh chuỗi biểu diễn.
4. Nó cho phép dùng hàm kiểm tra cần rehash sau khi mật khẩu đúng, nâng hash từ thuật toán/cost cũ sang cấu hình hiện hành.

Điều này áp dụng tương tự về **nguyên tắc** với bcrypt, scrypt và PBKDF2:

| Thuật toán | Cách làm đúng | Không nên làm |
| --- | --- | --- |
| **Argon2id** | Dùng API verify theo encoded hash có salt/m/t/p. | Gọi hash(password) với salt mới rồi dùng == để so PHC. |
| **bcrypt** | Dùng API checkpw/verify của thư viện theo hash đã lưu. | Tự cắt mật khẩu hoặc so chuỗi encode; nhiều triển khai bcrypt có giới hạn 72 byte. |
| **scrypt** | Verify bằng tham số N/r/p và salt đã lưu, so **digest byte** bằng API timing-safe hoặc thư viện cấp cao. | Tự so digest bằng vòng lặp thoát sớm, bỏ qua metadata. |
| **PBKDF2-HMAC** | Dùng đúng PRF, iterations, salt, output length đã lưu và so digest bằng API an toàn. | Tính PBKDF2 với iterations mới để verify bản ghi cũ rồi so chuỗi text. |

**Constant-time comparison không thay thế KDF.** Chỉ thay phép == thành hmac.compare_digest() trên **SHA256(password)** vẫn không làm thiết kế lưu mật khẩu an toàn: kẻ tấn công có bản sao DB sẽ thử SHA-256 rất nhanh ở chế độ ngoại tuyến. Cần **salt riêng + thuật toán password hashing chuyên dụng + chi phí phù hợp**, đồng thời bảo vệ luồng đăng nhập.

## 7. Timing leak còn xuất hiện ở đâu trong luồng xác thực?

Ngay cả khi so MAC bằng một API timing-safe, những bước khác vẫn có thể làm lộ thông tin.

| Vị trí | Biểu hiện | Hướng phòng vệ |
| --- | --- | --- |
| **Tài khoản tồn tại/không tồn tại** | Tài khoản tồn tại phải chạy Argon2id, còn tài khoản không tồn tại bị từ chối ngay. | Giảm chênh lệch xử lý, cân nhắc dummy password hash phù hợp và kiểm tra độ trễ toàn luồng. |
| **Sai mật khẩu/khóa tài khoản** | Trả thông báo, mã HTTP hoặc thời gian xử lý rất khác nhau. | Trả lỗi xác thực chung; quản lý chính sách khóa/rate limit không tiết lộ thông tin nhạy cảm. |
| **Kiểm tra các token** | So token bằng == hoặc vòng lặp thoát sớm. | Dùng so sánh timing-safe sau khi parse đúng định dạng byte. |
| **Thiếu pepper hoặc version khóa** | Đường lỗi bỏ qua password hashing và trả ngay. | Fail closed, theo dõi vận hành, thiết kế phản hồi không làm lộ metadata tài khoản. |
| **Hash cũ/hash mới** | Argon2id, bcrypt hoặc PBKDF2 có thời gian xử lý khác nhau. | Có kế hoạch migration, theo dõi nguy cơ quan sát timing và nâng cấp hash có kiểm soát. |
| **MFA, reset password, tạo phiên** | Một số nhánh trả kết quả hoặc dùng database khác biệt. | Phân tích thời gian và nội dung phản hồi **của cả giao thức**, không chỉ so sánh cuối. |
| **Kiểm tra quyền** | Có nhánh quyết định sớm dựa vào thông tin không nên lộ. | Rà soát tính nhất quán của lỗi và timing trong API nhạy cảm. |

### Ví dụ account enumeration qua thời gian

Một ứng dụng có mã logic:

~~~text
Nếu không tìm thấy tài khoản:
    trả về "Sai thông tin đăng nhập" ngay
Nếu tìm thấy tài khoản:
    chạy Argon2id verify rồi trả về "Sai thông tin đăng nhập"
~~~

Dù **hai phản hồi văn bản giống hệt nhau**, chênh lệch chi phí chạy Argon2id có thể cho phép đoán tài khoản tồn tại. Một cách giảm rò rỉ là chuẩn bị **một hash giả hợp lệ** với chi phí tương đương chính sách hiện hành và thực hiện verify giả khi không tìm thấy tài khoản.

~~~text
user = find_user(identifier)
hash_to_verify = user.password_hash nếu có user,
                 nếu không thì dùng dummy_hash tạo sẵn theo chính sách
ok = password_hasher.verify(hash_to_verify, password_input)

chỉ thành công nếu user tồn tại, ok == true
và MFA/chính sách tài khoản được đáp ứng
~~~

Dummy hash phải được tạo **trước**, không hash ngẫu nhiên mới cho mỗi request; mọi trường hợp đều phải tuân thủ giới hạn tài nguyên. Đây chỉ là một biện pháp **giảm chênh lệch**, không chứng minh toàn bộ đường xử lý là constant-time: truy vấn DB, thông số hash legacy, cache, rate limiting và trạng thái tài khoản vẫn có thể tạo khác biệt.

### Không “vá” timing bằng giấc ngủ ngẫu nhiên

Thêm một khoảng sleep ngẫu nhiên ở mọi phản hồi có thể làm phép đo khó hơn, nhưng không khắc phục nguyên nhân: khi thu thập đủ mẫu, sự khác biệt trung bình vẫn có thể lộ ra. Điều quan trọng là **loại bỏ nhánh phụ thuộc bí mật ở điểm kiểm tra**, giảm khác biệt của giao thức và dùng rate limiting để hạn chế số phép đo đối thủ có thể thực hiện.

## 8. Phân biệt rò rỉ timing trực tuyến và dò đoán mật khẩu ngoại tuyến

Hai loại tấn công có liên quan đến authentication nhưng có mục tiêu và biện pháp khác nhau:

| Tiêu chí | Timing attack qua API | Offline password guessing |
| --- | --- | --- |
| **Đối thủ cần gì?** | Gửi nhiều yêu cầu, quan sát thời gian/đầu ra. | Có bản sao password hash và salt (thường do lộ DB). |
| **Thông tin lợi dụng** | Thời gian phụ thuộc dữ liệu ở phép so sánh hoặc đường xử lý. | Mật khẩu đoán được và chi phí mỗi phép hash quá thấp. |
| **Biện pháp chính** | So sánh timing-safe, giảm lỗi/timing khác biệt, kiểm soát số yêu cầu. | Argon2id/scrypt hoặc thuật toán chuyên dụng, salt riêng, work factor mạnh, mật khẩu khó đoán. |
| **Rate limiting của server?** | Giúp giảm số phép đo và tốc độ thử trực tuyến. | **Không** ngăn thử đoán trên phần cứng ngoài server. |
| **Một bước bảo vệ đủ chưa?** | Không; API timing-safe không bảo đảm toàn bộ request an toàn. | Không; salt và KDF vẫn cần mật khẩu đủ mạnh, bảo vệ DB và ứng phó sự cố. |

Nói cách khác, **hmac.compare_digest() không làm SHA-1(password) trở thành password hash tốt**, và **Argon2id mạnh không tự làm token comparison bằng == thành timing-safe**. Mỗi cơ chế giải quyết một vấn đề khác nhau.

## 9. Kiểm thử an toàn và đánh giá hiệu quả

### Kiểm thử chức năng trước

Không nên dùng kết quả đo thời gian vài lần như tiêu chí duy nhất. Trước hết kiểm tra đúng/sai về **ngữ nghĩa xác minh**:

~~~python
import hmac


def tags_match(tag_a: bytes, tag_b: bytes) -> bool:
    if len(tag_a) != 32 or len(tag_b) != 32:
        return False  # 32 byte là chiều dài công khai của HMAC-SHA256.
    return hmac.compare_digest(tag_a, tag_b)


reference = bytes.fromhex("ab" * 32)
assert tags_match(reference, reference)
assert not tags_match(bytes.fromhex("00" + "ab" * 31), reference)
assert not tags_match(bytes.fromhex("ab" * 31 + "00"), reference)
assert not tags_match(reference[:-1], reference)
~~~

Bộ test trên kiểm tra **hàm trả kết quả chính xác** với tag bằng nhau, khác byte đầu, khác byte cuối và sai độ dài. **Nó không chứng minh thời gian thực thi constant-time**. Bảo đảm timing cần dựa vào API được tài liệu hóa, kiểm toán thư viện và kiểm thử chuyên biệt có đủ mẫu nếu hệ thống có yêu cầu side-channel cao.

### Thực hành review code

Khi rà soát hệ thống xác thực, đặt các câu hỏi:

1. Có nơi nào so token/MAC/chữ ký bằng ==, ===, equals() hoặc vòng lặp tự viết không?
2. Có kiểm tra byte đầu tiên khớp rồi thoát sớm, hoặc báo vị trí khác nhau không?
3. API timing-safe được gọi với **đúng kiểu byte và độ dài theo giao thức** chưa?
4. Kết quả parse/lỗi trước bước so sánh có làm lộ **bí mật** hay chỉ làm lộ định dạng công khai?
5. Password hashing đang dùng verify của **Argon2id/bcrypt/scrypt/PBKDF2** thay vì tự so chuỗi PHC hoặc SHA-256(password) không?
6. Các bước account lookup, xử lý thiếu user, tài khoản bị khóa, MFA và trả lỗi có chênh lệch dễ khai thác không?
7. Có rate limiting, hạn mức hash concurrency, TLS và giám sát các lần xác thực thất bại không?

### Vì sao đo timing khó hơn nhìn code?

Độ trễ API bao gồm thời gian mạng, database, hàng đợi, lịch CPU, garbage collection và caching. Tấn công side channel có thể dựa vào **thống kê của nhiều mẫu**, không chỉ một lần yêu cầu. Thử nghiệm hiệu năng trên máy phát triển hay một phép đo p50 không đủ để kết luận không thể rò rỉ.

Ngược lại, chỉ thấy một nhánh trong mã cũng không khẳng định có thể khai thác từ xa với điều kiện thực tế. Cách đánh giá tốt là **nêu rõ mô hình đe dọa**, loại bỏ các phép so sánh bí mật không có bảo đảm timing-safe, và kiểm tra toàn bộ giao thức trên hạ tầng tương ứng.

## 10. Những sai lầm thường gặp

| Sai lầm | Tại sao sai | Cách làm đúng |
| --- | --- | --- |
| So token/MAC bằng == hoặc === vì “chuỗi ngắn”. | Không có bảo đảm thời gian không phụ thuộc byte bí mật. | Dùng compare_digest()/timingSafeEqual() theo định dạng byte. |
| Viết vòng for và return false ngay khi khác byte. | Thời gian có thể phụ thuộc vị trí byte đầu tiên sai. | Dùng API so sánh mật mã đã được duy trì. |
| Tự viết vòng XOR rồi khẳng định “đã constant-time”. | Trình biên dịch/runtime có thể tối ưu gây biến thiên; khó kiểm chứng. | Dùng thư viện đáng tin cậy, kiểm toán toàn hệ thống. |
| Dùng timing-safeEqual với hai Buffer khác chiều dài. | Node.js ném lỗi; nếu không xử lý, có thể lộ lỗi/trạng thái. | Quy định chiều dài tag công khai, kiểm tra format và buffer trước. |
| Coi compare_digest() che giấu mọi thông tin, kể cả độ dài. | API không bảo đảm giấu kiểu/độ dài đầu vào. | Thiết kế giao thức với độ dài cố định hoặc chính sách rõ ràng. |
| Hash Argon2id với salt mới rồi so chuỗi hash với hash cũ. | Salt khác làm hai chuỗi khác nhau ngay cả khi mật khẩu đúng. | Dùng thư viện password_hasher.verify(). |
| Lưu SHA-256(password) rồi so bằng compare_digest. | So sánh timing-safe không ngăn dò đoán offline bằng hash nhanh. | Dùng password hashing chuyên dụng có salt và cost. |
| Từ chối user không tồn tại ngay, còn user tồn tại chạy KDF. | Có thể rò rỉ trạng thái tài khoản qua timing. | Xem xét dummy hash, thông báo chung, rate limiting và đánh giá toàn luồng. |
| Thêm sleep ngẫu nhiên rồi xem là khắc phục. | Không loại bỏ khác biệt do nhánh phụ thuộc bí mật. | Sửa phép so sánh/logic gốc, giảm khác biệt từ đầu. |
| Ghi secret/token/password vào log để đo timing. | Tạo một lỗ hổng lộ dữ liệu mới. | Chỉ ghi thống kê tổng hợp, mã lỗi và thời gian không kèm bí mật. |

## 11. Tình huống thực tế và checklist

Một dịch vụ nhận webhook có chữ ký HMAC-SHA256 dưới dạng 64 ký tự hex, đồng thời có API đăng nhập dùng Argon2id. Trong code cũ, webhook đối chiếu chữ ký bằng so sánh chuỗi thông thường, còn API đăng nhập gọi hasher.hash(password) rồi so chuỗi PHC với hash đã lưu.

**Hai lỗi này phải được sửa theo hai cách khác nhau:**

1. **Webhook:** parse tag hex đúng độ dài, tính HMAC trên **đúng bytes thông điệp** với khóa bí mật do server quản lý, sau đó dùng hmac.compare_digest() hoặc timingSafeEqual() để so **hai digest byte** cùng chiều dài. Từ chối chữ ký sai, không log khóa/tag.
2. **Đăng nhập:** bỏ việc hash với salt mới để so chuỗi. Dùng **Argon2id verify()** với hash đã lưu để thư viện đọc đúng salt và m/t/p. Sau khi xác minh thành công, nếu cost đã cũ thì rehash mật khẩu vừa nhập bằng salt mới và cập nhật có điều kiện.
3. **Luồng API:** rà soát xử lý tài khoản không tồn tại, thông báo lỗi, MFA, rate limiting và giới hạn số tác vụ KDF đồng thời. Timing-safe comparison không thay thế những lớp này.

### Checklist hoàn thành

- Các MAC/token bí mật được so bằng API **timing-safe** trên byte có định dạng đúng.
- Không sử dụng vòng lặp so sánh thoát sớm ở những nơi kết quả timing có thể tiết lộ bí mật.
- Xác định rõ **độ dài tag** có công khai hay không; không giả định API giấu cả độ dài.
- Password hash được **verify bằng thư viện chuyên dụng**, không tự so chuỗi đã encode.
- Salt ngẫu nhiên riêng cho mỗi hash, work factor được benchmark theo tải, có kế hoạch nâng cấp hash.
- Xử lý đồng nhất thông báo và giảm chênh lệch đường chạy cho login thất bại; không tuyên bố toàn bộ giao thức constant-time nếu chưa kiểm chứng.
- Dùng TLS, rate limiting, MFA khi phù hợp, bảo vệ phiên và kiểm soát tác vụ hashing để chống quá tải.
- Kiểm thử đúng chức năng và đánh giá nguy cơ timing theo **mô hình đe dọa thực tế**; không đưa bí mật vào log.

**Ghi nhớ:** So sánh chuỗi không an toàn có thể tiết lộ thông tin qua thời gian phản hồi khi phép kiểm tra phụ thuộc vào vị trí khác biệt đầu tiên. Dùng API timing-safe cho MAC/token thay vì phép so sánh thông thường. Riêng mật khẩu, dùng **Argon2id/bcrypt/scrypt/PBKDF2 với salt, cost phù hợp và API verify**; timing-safe comparison chỉ là một thành phần của hệ thống xác thực an toàn.

**Tài liệu tham khảo:** [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest), [Node.js crypto.timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). Khi triển khai, đối chiếu tài liệu phiên bản thư viện đang sử dụng và các yêu cầu bảo mật thực tế.
