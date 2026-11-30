# Preimage resistance: khả năng chống tìm tiền ảnh của hàm băm

## 1. Định nghĩa và ý nghĩa

**Preimage resistance** (tính kháng tìm tiền ảnh) là thuộc tính bảo mật của hàm băm mật mã (*cryptographic hash function*): khi chỉ biết giá trị băm đích **y**, kẻ tấn công phải rất khó tìm **bất kỳ** thông điệp **x** nào thỏa mãn:

\[
H(x)=y
\]

Trong đó **H** là hàm băm và **x** là *preimage* (tiền ảnh) của **y**. “Khó” nói về **chi phí tính toán** trong một mô hình tấn công cụ thể, chứ không phải khẳng định không có đầu vào như vậy hay không ai có thể thử đoán thành công.

Hàm băm mật mã biến thông điệp có độ dài thay đổi thành một chuỗi bit có độ dài cố định. Ví dụ, SHA-256 trả về **256 bit**. Tính thuận từ đầu vào sang hash hiệu quả; không có thao tác giải mã ngược hash như khi giải mã dữ liệu AES bằng khóa.

~~~text
Đầu vào x  -- hàm băm H -->  Giá trị băm y
Biết x: tính H(x) dễ.
Chỉ biết y: khó tìm x bất kỳ để H(x) = y.
~~~

**Không thể giải mã trực tiếp** khác với **không thể đoán đầu vào**. Nếu nghi ngờ đầu vào là một mật khẩu phổ biến, kẻ tấn công có thể thử ngay chuỗi đó, băm lại và so sánh. Đây là điểm kết nối giữa preimage resistance và chủ đề lưu mật khẩu trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**.

> **Mục tiêu học tập:** Phân biệt khả năng chống tìm tiền ảnh của hàm băm với khả năng bảo vệ mật khẩu trước dò đoán ngoại tuyến, từ đó hiểu vì sao cần salt, tham số chi phí và thuật toán password hashing chuyên dụng như Argon2id.

## 2. Vì sao hàm băm không có phép đảo ngược tổng quát?

Một hàm băm có đầu ra cố định **n bit** chỉ có tối đa \(2^n\) giá trị đầu ra, trong khi có vô số thông điệp đầu vào dài tùy ý. Theo nguyên lý Dirichlet, nhiều thông điệp sẽ có chung kết quả băm. Vì thế không thể xây dựng một phép đảo ngược duy nhất, chính xác cho tất cả đầu vào.

Tuy nhiên, **không có phép đảo ngược duy nhất không tự động đồng nghĩa với an toàn mật mã**. Một hàm có thể không khả nghịch nhưng vẫn rất dễ tìm một tiền ảnh. Ví dụ giả định hàm chỉ trả về byte đầu tiên của thông điệp: nó mất thông tin, song việc dựng một đầu vào phù hợp cực kỳ dễ.

Với hàm băm lý tưởng có đầu ra n bit, nếu chỉ biết một digest ngẫu nhiên và không tận dụng được cấu trúc đặc biệt, tấn công tìm tiền ảnh tổng quát có độ phức tạp tham chiếu **bậc \(2^n\)** phép thử để có xác suất thành công đáng kể. Đây là đánh giá theo mô hình lý tưởng; thời gian thực tế còn tùy hàm, tài nguyên và điều kiện đầu vào.

Với SHA-256, mức tham chiếu cho *generic preimage attack* là khoảng \(2^{256}\), một không gian tính toán cực lớn. Nhưng không nên suy ra rằng việc tìm **mật khẩu** của một người sau khi biết hash SHA-256 cũng luôn cần từng ấy phép tính: mật khẩu con người thường chỉ nằm trong một tập ứng viên nhỏ và phân bố không đều.

## 3. Preimage, second-preimage và collision resistance

Ba thuộc tính bảo mật này có điểm khởi đầu và mục tiêu khác nhau:

| Thuộc tính | Thông tin kẻ tấn công có | Mục tiêu | Mức công việc tổng quát tham chiếu |
| --- | --- | --- | --- |
| **Preimage resistance** | Một hash đích **y** | Tìm **x** sao cho \(H(x)=y\) | Bậc \(2^n\) |
| **Second-preimage resistance** | Một thông điệp cụ thể **x** | Tìm **x' khác x** với \(H(x')=H(x)\) | Thường bậc \(2^n\) trong mô hình lý tưởng |
| **Collision resistance** | Chỉ biết thuật toán H | Tìm **bất kỳ cặp** **x khác x'** có cùng hash | Bậc \(2^{n/2}\) theo hiệu ứng sinh nhật |

Ở đây **n** là độ dài đầu ra tính theo bit. Với second-preimage, có những phân tích chuyên biệt cho thông điệp dài hoặc cấu trúc hàm băm cụ thể, vì vậy con số trong bảng là ước lượng tổng quát, không phải bảo đảm cho mọi trường hợp.

~~~text
Preimage:
  Biết y                  -> Tìm x sao cho H(x) = y.

Second preimage:
  Biết trước x            -> Tìm x' != x sao cho H(x') = H(x).

Collision:
  Tự chọn cả x và x'      -> Tìm x != x' nhưng H(x) = H(x').
~~~

Vì collision cho phép tự chọn **cả hai** thông điệp, bài toán này dễ hơn về nguyên lý so với tìm một tiền ảnh cho hash đích cố định. **Tìm được một collision không tự động có nghĩa là có thể tìm preimage cho mọi digest.**

~~~mermaid
flowchart TD
    A["Muốn đánh giá thuộc tính nào?"] --> B{"Attacker được biết gì?"}
    B -->|"Chỉ có digest y"| C["Preimage: tìm x với H(x) = y"]
    B -->|"Đã biết thông điệp x"| D["Second-preimage: tìm x' khác x"]
    B -->|"Tự chọn cả hai thông điệp"| E["Collision: tìm cặp x và x'"]
~~~

### Tính khuếch tán (avalanche effect) có đủ chưa?

Khi thay đổi một bit đầu vào khiến nhiều bit đầu ra đổi theo, ta nói hash có tính *avalanche*. Đây là đặc tính hữu ích nhưng **không phải bằng chứng đầy đủ của preimage resistance**. Việc hash trông ngẫu nhiên không chứng minh rằng mật khẩu đầu vào khó bị đoán.

## 4. Vì sao SHA-256 không thích hợp để lưu mật khẩu trực tiếp?

Giả sử hệ thống lưu:

~~~text
password_hash = SHA256(password)
~~~

Kẻ tấn công đánh cắp cơ sở dữ liệu và biết thuật toán. Họ không cần giải ngược SHA-256. Thay vào đó, họ thử những mật khẩu phổ biến:

~~~text
Hash mục tiêu = SHA256("123456")

Ứng viên      So với hash mục tiêu
"password"    Không khớp
"qwerty"      Không khớp
"123456"      Khớp
~~~

SHA-256 không “bị phá” trong tình huống này. Điểm yếu là mật khẩu **123456** rất dễ đoán, và SHA-256 được thiết kế để tính **nhanh**, giúp việc thử hàng loạt ứng viên rẻ.

Ba khái niệm cần tách riêng:

- **Độ dài digest:** SHA-256 trả về 256 bit; SHA-512 trả về 512 bit.
- **Entropy mật khẩu:** độ bất ngờ của mật khẩu trước kiến thức và phương pháp đoán của kẻ tấn công.
- **Chi phí thử một ứng viên:** CPU, bộ nhớ và thời gian cần để kiểm tra một mật khẩu đoán thử.

Nếu một bí mật được chọn đều trong một triệu khả năng, entropy lý thuyết của nó chỉ vào khoảng:

\[
H_{\mathrm{pw}}=\log_2(10^6)\approx19{,}9\text{ bit}.
\]

Việc băm bằng SHA-256 **không biến entropy khoảng 19,9 bit thành 256 bit**. Với mật khẩu con người tự chọn, giả định chọn ngẫu nhiên đều thường còn sai: tên người thân, mẫu bàn phím, từ phổ biến, năm sinh và mật khẩu từng bị lộ xuất hiện với tần suất cao.

**Kết luận kỹ thuật:** Preimage resistance của SHA-256 với đầu vào không đoán được vẫn có ý nghĩa mật mã; nhưng nó không đáp ứng yêu cầu **chống dò mật khẩu ngoại tuyến** nếu được sử dụng trực tiếp trên mật khẩu do con người chọn.

## 5. Mô hình tấn công ngoại tuyến

Một tình huống quan trọng trong bảo vệ dữ liệu xác thực:

1. Kẻ tấn công có bản sao bảng người dùng chứa password hash, có thể kèm salt và tham số.
2. Họ biết hoặc suy ra thuật toán băm; thiết kế an toàn không được dựa vào việc giấu tên thuật toán.
3. Họ tạo danh sách mật khẩu ứng viên từ dữ liệu phổ biến, từ điển, mẫu và các vụ lộ mật khẩu trước.
4. Họ tính giá trị xác minh tương ứng cho từng ứng viên và so với bản ghi đã đánh cắp.
5. Nếu tìm được ứng viên khớp, họ có thể thử đăng nhập vào hệ thống hoặc những nơi khác mà người dùng tái sử dụng mật khẩu.

~~~mermaid
flowchart LR
    A["Bản ghi hash bị lộ"] --> B["Đọc hash, salt, cost"]
    C["Ứng viên mật khẩu"] --> D["Tính bằng hàm / KDF tương ứng"]
    B --> D
    D --> E{"Kết quả có khớp?"}
    E -->|"Không"| F["Thử ứng viên khác"]
    F --> D
    E -->|"Có"| G["Ứng viên mật khẩu được chấp nhận"]
~~~

Đây là **offline password cracking**: mỗi lần thử diễn ra trên tài nguyên của kẻ tấn công. Rate limit, CAPTCHA và khóa tạm thời tài khoản bảo vệ **đăng nhập trực tuyến**, nhưng không thể giới hạn số phép hash được tính ngoại tuyến sau khi dữ liệu đã rò rỉ.

Về lý thuyết, một giá trị hash có thể có nhiều tiền ảnh khác nhau. Với password verifier, nếu một ứng viên khác được hàm xác minh chấp nhận, nó có thể đủ để giả mạo thông tin xác thực. Tuy nhiên, trong bối cảnh mật khẩu yếu và hash hiện đại có đầu ra dài, trường hợp thực tế thường là **tìm ra chính mật khẩu người dùng đã chọn**, thay vì tấn công collision tùy ý.

## 6. Salt giúp gì và không giúp gì?

**Salt** là giá trị ngẫu nhiên, riêng cho mỗi lần tạo password hash. Bản ghi được tạo theo mô hình:

\[
\text{verifier}=\operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost}).
\]

~~~text
An:   KDF("cung-mat-khau", salt_A, cost) -> verifier_A
Bình: KDF("cung-mat-khau", salt_B, cost) -> verifier_B

salt_A != salt_B  =>  verifier_A thường khác verifier_B
~~~

Salt ngăn việc sử dụng cùng một bảng tính sẵn trên nhiều tài khoản. Nếu hash không có salt, attacker có thể lập danh sách hash hoặc **rainbow table** rồi tái sử dụng trên nhiều cơ sở dữ liệu dùng cùng công thức. Khi mỗi bản ghi có salt ngẫu nhiên đủ dài, một bảng cho salt này không tra cứu trực tiếp được bản ghi có salt khác.

Tuy nhiên:

- Salt **không phải bí mật**; thường được lưu chung với hash.
- Salt **không làm tăng entropy của mật khẩu** và không ngăn thử đoán riêng một bản ghi khi kẻ tấn công biết salt.
- Salt **không tự biến SHA-256 thành thuật toán chậm** hay tạo ra mức cost phù hợp.
- Salt không thay đổi định nghĩa của preimage resistance đối với bản thân SHA-256.

Hãy để thư viện password hashing sinh salt ngẫu nhiên, độc lập cho mỗi hash, thường tối thiểu khoảng 128 bit theo thiết kế thư viện. Không dùng timestamp, tên tài khoản, số thứ tự hay một hằng số chung thay salt. Khi đổi hoặc đặt lại mật khẩu, tạo salt mới; khi xác minh, dùng lại **salt đã lưu**.

## 7. Password KDF bổ sung điều gì so với hash thông thường?

**Key derivation function** (KDF) là hàm dẫn xuất khóa. Các **password-based KDF** xử lý đầu vào có entropy thấp như mật khẩu với salt và tham số chi phí, nhằm tăng công sức cần thiết cho mỗi lần thử đoán.

| Thuật toán | Ý nghĩa trong bài toán lưu mật khẩu | Lưu ý vận hành |
| --- | --- | --- |
| **SHA-256 / SHA-3 trực tiếp** | Là hàm băm mật mã có mục tiêu chống tìm tiền ảnh, nhưng chạy nhanh nên không phù hợp để kiểm tra hàng loạt mật khẩu đoán thử | **Không dùng trực tiếp** làm password hash |
| **Argon2id** | Password KDF dùng bộ nhớ và thời gian, cho phép điều chỉnh tài nguyên mỗi phép thử | Thường ưu tiên cho hệ thống mới; cần đo bộ nhớ, số lượt, song song |
| **scrypt** | KDF tốn bộ nhớ, làm giảm lợi thế thử đồng thời nhiều ứng viên | Cần cấu hình các tham số chi phí phù hợp |
| **bcrypt** | Password hashing có tham số cost tăng lượng tính toán | Phổ biến trong hệ thống cũ; chú ý giới hạn đầu vào khoảng 72 **byte** ở nhiều triển khai |
| **PBKDF2** | KDF dùng nhiều vòng HMAC/PRF để tăng chi phí CPU | Có ích khi yêu cầu tương thích hoặc tuân thủ; cần cập nhật số vòng lặp |

Không nên nói “SHA-256 không có preimage resistance, còn Argon2id thì có”. SHA-256 có thiết kế chống tìm tiền ảnh rất mạnh trong trường hợp phù hợp. **Khác biệt khi lưu mật khẩu** nằm ở chi phí thử ứng viên, khả năng buộc tiêu thụ tài nguyên và cách kết hợp salt cùng tham số.

Khi chọn **cost**, phải cân bằng giữa:

- Tăng chi phí dò đoán ngoại tuyến cho kẻ tấn công.
- Độ trễ hợp lý cho người dùng đăng nhập hợp lệ.
- Dung lượng RAM/CPU ở mức tải cao, tránh tự tạo rủi ro cạn tài nguyên trước các yêu cầu đăng nhập ồ ạt.
- Khả năng nâng cấp cấu hình qua thời gian và xác minh hash cũ có tham số khác.

Không có một con số cost tối ưu cho tất cả hệ thống; cần benchmark hạ tầng thực, giới hạn tài nguyên thích hợp và sử dụng thư viện đã được phân tích bảo mật.

## 8. Ví dụ Python: vì sao mật khẩu yếu dễ đoán

Đoạn mã chỉ minh họa một tập bốn ứng viên cố định. Nó cho thấy các phép tính **SHA-256 trực tiếp** có thể xác minh một mật khẩu phổ biến mà không cần thao tác “giải mã hash”. Đây là bài học về **đầu vào dễ đoán**, không phải cách lưu mật khẩu an toàn.

~~~python
import hashlib

weak_password = "123456"  # Ví dụ giả lập; không dùng làm bí mật thật.
target_hash = hashlib.sha256(weak_password.encode("utf-8")).hexdigest()

for candidate in ["qwerty", "password", "123456", "hello"]:
    candidate_hash = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
    if candidate_hash == target_hash:
        print("Ứng viên khớp:", candidate)
        break
~~~

Kết quả:

~~~text
Ứng viên khớp: 123456
~~~

Đoạn mã không đo tốc độ phá mật mã, cũng không cho thấy SHA-256 có lỗ hổng preimage. Nó chỉ xác nhận tính chất: **khi kẻ tấn công đoán được bí mật, họ có thể kiểm tra ngay ứng viên**. Lưu trữ bằng SHA-256 không thiết lập chi phí password hashing chuyên dụng.

## 9. Ví dụ lưu và xác minh bằng Argon2id

Python có thể dùng thư viện **argon2-cffi**, nơi hàm `hash()` tự sinh salt và lưu thuật toán, tham số, salt, kết quả trong một chuỗi. Hàm `verify()` phân tích chuỗi đã lưu và xác minh mật khẩu người dùng gửi lên.

~~~python
# Cài đặt: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()  # Chọn cấu hình cụ thể sau benchmark.


def create_password_record(password: str) -> str:
    # Chỉ lưu chuỗi hash trả về, không lưu mật khẩu gốc.
    return hasher.hash(password)


def verify_password(
    submitted_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, submitted_password)
    except (InvalidHashError, VerificationError):
        return False, None

    # Sau xác minh thành công, nâng cấp hash nếu cấu hình thay đổi.
    upgraded = (
        hasher.hash(submitted_password)
        if hasher.check_needs_rehash(stored_hash)
        else None
    )
    return True, upgraded
~~~

Một luồng ứng dụng thực tế sẽ:

1. **Đăng ký hoặc đổi mật khẩu:** gọi `create_password_record()`, lưu chuỗi kết quả. Thư viện tạo salt ngẫu nhiên mới.
2. **Đăng nhập:** lấy hash đang hiệu lực, dùng `verify_password()`. Nếu không khớp, trả lỗi chung và không cấp phiên.
3. **Nâng cấp cấu hình:** nếu nhận được hash mới, cập nhật bản ghi có kiểm tra phiên bản để tránh ghi đè một lần đổi mật khẩu khác xảy ra đồng thời.
4. **Bảo vệ luồng đăng nhập:** triển khai TLS, giới hạn tốc độ, MFA khi phù hợp, phát hiện bất thường và không bao giờ ghi mật khẩu vào log.

`check_needs_rehash()` chỉ so với cấu hình **hiện tại** của đối tượng thư viện; nó không biết thế nào là “mạnh nhất”. Cần quản lý cấu hình và benchmark có chủ đích, tránh việc nâng cấp thư viện vô tình làm thay đổi cost theo hướng không mong muốn.

## 10. Những khái niệm dễ nhầm với preimage resistance

| Khái niệm | Vai trò | Điều không được suy diễn |
| --- | --- | --- |
| **Preimage resistance** | Khó tìm đầu vào từ một digest được cho trước | Không bảo đảm mật khẩu phổ biến không bị đoán |
| **Collision resistance** | Khó tìm hai đầu vào bất kỳ có cùng hash | Một collision không đồng nghĩa giải ngược mọi digest |
| **Avalanche effect** | Thay đổi nhỏ ở đầu vào thường làm nhiều bit đầu ra đổi | Không tự chứng minh mức khó tìm tiền ảnh |
| **Salt** | Hạn chế tái sử dụng dữ liệu tính trước giữa các bản ghi | Không cần giấu; không làm tăng entropy mật khẩu |
| **Pepper** | Bí mật bổ sung được quản lý tách khỏi cơ sở dữ liệu | Không thay thế salt, cost hay mật khẩu mạnh |
| **Mã hóa đối xứng** | Cho bên giữ khóa khả năng giải mã dữ liệu | Không phải cơ chế mặc định để lưu verifier mật khẩu |
| **Password hashing / KDF** | Xác minh mật khẩu bằng cách làm mỗi lần đoán tốn tài nguyên | Không biến mật khẩu quá dễ đoán thành bí mật mạnh |

Pepper có thể giúp giảm thiệt hại nếu chỉ dữ liệu hash bị lộ mà bí mật cấp hệ thống vẫn an toàn. Nhưng pepper cần quản lý khóa, xoay vòng và khôi phục riêng; không nên tự ghép một thuật toán tùy biến khi chưa có thiết kế được thẩm định.

### Tình huống phân tích

| Hệ thống | Đánh giá |
| --- | --- |
| Lưu `SHA256(password)` và chỉ yêu cầu 8 ký tự | Dễ bị dò từ điển; output 256 bit không sửa được entropy thấp |
| Lưu `SHA256(salt + password)` với salt riêng | Chống dùng chung bảng tính sẵn tốt hơn, nhưng phép thử vẫn quá nhanh |
| Dùng Argon2id và salt riêng nhưng cho phép `123456` | Cost tăng chi phí thử, song ứng viên phổ biến vẫn có xác suất khớp rất cao |
| Rehash cùng mật khẩu đã bị lộ bằng cost cao hơn | Không vô hiệu hóa mật khẩu bị lộ; phải đổi hoặc thu hồi bí mật |
| Mật khẩu sinh ngẫu nhiên dài + Argon2id có cost phù hợp | Kết hợp độ khó đoán của đầu vào với chi phí tính thử |

## 11. Kiểm tra trước khi triển khai

- [ ] Phân biệt preimage, second-preimage và collision resistance khi đọc tài liệu mật mã.
- [ ] Không suy “mật khẩu có 256 bit entropy” chỉ vì SHA-256 trả về digest 256 bit.
- [ ] Không dùng SHA-256, SHA-3, MD5 hoặc SHA-1 trực tiếp để lưu mật khẩu.
- [ ] Ưu tiên password KDF đáng tin cậy như Argon2id; đánh giá scrypt, bcrypt và PBKDF2 theo điều kiện cụ thể.
- [ ] Để thư viện sinh salt ngẫu nhiên riêng cho mỗi hash và lưu đủ metadata để xác minh sau này.
- [ ] Benchmark chi phí tính toán và mức RAM/CPU tại tải đăng nhập dự kiến; có kế hoạch tăng cost dần.
- [ ] Hỗ trợ mật khẩu/passphrase dài, từ chối mật khẩu bị lộ hoặc phổ biến, không chỉ dựa vào công thức ký tự hình thức.
- [ ] Xác minh hash bằng API thư viện và xử lý lỗi an toàn, không tự tạo salt mới cho mỗi lần verify.
- [ ] Bảo vệ đăng nhập trực tuyến bằng giới hạn tốc độ, TLS và MFA khi phù hợp.
- [ ] Chuẩn bị quy trình đổi mật khẩu, nâng cấp hash và xử lý sự cố khi dữ liệu hash đã bị đánh cắp.

## 12. Tự kiểm tra kiến thức

1. **Preimage resistance yêu cầu gì?** Khi chỉ có digest đích, phải khó tìm bất kỳ đầu vào nào tạo ra digest đó.
2. **Preimage khác second-preimage ở đâu?** Second-preimage bắt đầu với một thông điệp cụ thể và tìm thông điệp khác có cùng hash; preimage chỉ bắt đầu với digest.
3. **Tại sao collision có mức tổng quát bậc \(2^{n/2}\)?** Vì kẻ tấn công tự chọn cả hai thông điệp và tận dụng hiệu ứng sinh nhật.
4. **Vì sao `SHA256("123456")` vẫn dễ bị dò?** Mật khẩu có thể đoán trước từ danh sách phổ biến và SHA-256 tính nhanh.
5. **Salt có làm mật khẩu thêm entropy không?** Không; nó làm kết quả mỗi bản ghi khác nhau, khiến bảng tính trước khó tái sử dụng.
6. **Argon2id thêm điều gì khi lưu mật khẩu so với SHA-256?** Cơ chế password KDF với salt và chi phí thời gian/bộ nhớ có thể điều chỉnh.
7. **Nếu mật khẩu đã bị kẻ tấn công biết, nâng cost và rehash có đủ không?** Không; phải đổi hoặc thu hồi mật khẩu đó và xử lý các phiên có nguy cơ.

**Ghi nhớ:** Preimage resistance là tính chất quan trọng của **hàm băm mật mã**, nhưng **khả năng chống dò đoán mật khẩu** còn phụ thuộc độ khó đoán của bí mật và chi phí mỗi phép thử. Salt làm giảm lợi thế tính trước; Argon2id và các password KDF khác làm phép thử tốn tài nguyên; kiểm soát đăng nhập và quản lý vòng đời mật khẩu hoàn thiện các lớp bảo vệ.
