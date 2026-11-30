# Độ dài tối đa của mật khẩu và passphrase

**Chương:** Mật khẩu và passphrase  
**Chủ đề:** Độ dài tối đa  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa; lựa chọn Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao ứng dụng cần **chấp nhận mật khẩu và passphrase đủ dài** nhưng vẫn phải có giới hạn tài nguyên hợp lý.
2. Phân biệt giới hạn theo **ký tự người dùng nhìn thấy**, **Unicode code point**, **UTF-8 byte** và giới hạn nội tại của thư viện hash.
3. Nhận diện rủi ro **bcrypt thường chỉ xử lý tối đa 72 byte đầu vào**, đặc biệt với mật khẩu Unicode và việc âm thầm cắt chuỗi.
4. Thiết kế chính sách độ dài đồng nhất từ giao diện, API, khâu chuẩn hóa, password hashing đến kiểm tra lúc đăng nhập.
5. Áp dụng giới hạn đầu vào để giảm nguy cơ cạn tài nguyên mà không làm yếu khả năng chống đoán mật khẩu trực tuyến hoặc ngoại tuyến.

## 1. “Độ dài tối đa” giải quyết vấn đề gì?

Một mật khẩu là chuỗi bí mật do người dùng cung cấp để chứng minh danh tính. **Passphrase** thường là mật khẩu gồm nhiều từ hoặc một cụm dài, được chọn để dễ nhớ hơn chuỗi ký tự ngẫu nhiên. Trong cả hai trường hợp, ứng dụng không nên đặt trần độ dài quá thấp khiến người dùng không thể dùng trình quản lý mật khẩu, chuỗi bí mật được sinh ngẫu nhiên hoặc passphrase đủ dài.

Giới hạn tối đa phục vụ **hai mục tiêu cần cân bằng**:

- **Trải nghiệm và an toàn tài khoản:** không vô cớ từ chối mật khẩu dài. Một giới hạn như 12, 16 hoặc 20 ký tự có thể khiến người dùng phải rút ngắn passphrase hoặc thay đổi mật khẩu do trình quản lý sinh ra.
- **An toàn vận hành:** không cho phép yêu cầu đăng ký, đăng nhập hoặc đổi mật khẩu chứa chuỗi dài hàng megabyte làm tốn bộ nhớ, CPU, băng thông, tài nguyên chuẩn hóa Unicode, ghi log hoặc thực hiện password KDF.

Điều này khác với **độ dài tối thiểu**, dùng để ngăn mật khẩu quá ngắn. Một hệ thống có thể yêu cầu tối thiểu phù hợp với phương thức đăng nhập và đồng thời chấp nhận mật khẩu có độ dài tới hàng trăm ký tự. Không nên nhầm câu “chấp nhận tối đa 256 ký tự” với “người dùng nên đặt mật khẩu dài 256 ký tự”.

**Mốc tham khảo:** NIST SP 800-63B quy định hệ thống xác minh mật khẩu phải cho phép độ dài tối đa được hỗ trợ **ít nhất 64 ký tự**. Đây là yêu cầu về *khả năng chấp nhận* mật khẩu dài, không phải yêu cầu mọi mật khẩu phải dài 64 ký tự. Trong thực tế có thể chọn giới hạn rộng hơn, ví dụ **256 Unicode code point**, sau khi kiểm tra khả năng đáp ứng của các lớp hệ thống. Số 256 ở đây chỉ là một ví dụ chính sách triển khai, không phải giới hạn bắt buộc của NIST hay của Argon2id.

## 2. Vì sao giới hạn quá ngắn làm giảm bảo mật?

Giả sử sản phẩm A chỉ chấp nhận tối đa 16 ký tự, còn sản phẩm B chấp nhận 256 ký tự. Một người dùng muốn dùng passphrase gồm nhiều từ ngẫu nhiên và ký tự phân cách có thể bị buộc phải rút ngắn hoặc đặt lại theo một mẫu kém an toàn ở sản phẩm A.

Kẻ tấn công dò đoán ngoại tuyến không cần biết mật khẩu gốc: sau khi có bảng hash, họ có thể thử các mật khẩu ứng viên và đối chiếu bằng cùng thuật toán, salt và tham số. Password hashing bằng **Argon2id, scrypt, bcrypt hoặc PBKDF2** làm mỗi phép thử tốn chi phí, nhưng không bảo đảm rằng một mật khẩu dễ đoán sẽ không bị tìm ra. Mật khẩu dài và được tạo ngẫu nhiên giúp tăng số lượng ứng viên cần thử nếu kẻ tấn công không có cách suy đoán tốt hơn.

Tuy vậy, **độ dài không đồng nghĩa độ ngẫu nhiên**:

| Mật khẩu/passphrase minh họa | Vấn đề hoặc lợi thế | Nhận xét |
| --- | --- | --- |
| `1234567890123456` | 16 chữ số có quy luật dễ đoán | Đủ dài theo một số chính sách nhưng có thể nằm trong danh sách thử phổ biến |
| `MatKhauCongTy2026!` | Có cấu trúc theo tên/ngữ cảnh và năm | Dài hơn không đồng nghĩa có entropy cao |
| Cụm nổi tiếng từ bài hát, câu trích dẫn | Có thể xuất hiện nguyên văn trong từ điển dò đoán | Không nên dùng làm passphrase chỉ vì dễ nhớ |
| Nhiều từ **được chọn ngẫu nhiên và độc lập** | Khó dự đoán hơn khi chọn từ tập đủ lớn | Phù hợp cho passphrase nếu quy trình sinh thực sự ngẫu nhiên |
| Chuỗi ngẫu nhiên từ trình quản lý mật khẩu | Khó đoán và dễ dùng mật khẩu riêng cho mỗi dịch vụ | Không nên giới hạn khiến người dùng phải cắt chuỗi |

Ví dụ, passphrase `bongden-maytroi-caugiay-lathom` chỉ là **chuỗi minh họa**, không phải mật khẩu khuyến nghị sử dụng thật. Sức mạnh phụ thuộc vào cách các từ được chọn và khả năng dự đoán của kẻ tấn công, không chỉ phụ thuộc vào số từ hoặc số ký tự.

## 3. “Một ký tự” nghĩa là gì?

Độ dài mật khẩu dễ sai khi ứng dụng chấp nhận Unicode. Ít nhất có bốn cách đếm khác nhau:

| Đơn vị | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Ký tự người dùng nhìn thấy (grapheme cluster)** | Một đơn vị hiển thị như một chữ có dấu hoặc một emoji kết hợp | Có thể gồm nhiều Unicode code point |
| **Unicode code point** | Đơn vị mã Unicode, ví dụ `U+1F512` | Python `len(str)` thường đếm theo code point; một grapheme có thể nhiều code point |
| **UTF-16 code unit** | Đơn vị của chuỗi JavaScript và thuộc tính HTML `maxlength` | Một emoji ngoài BMP thường chiếm hai code unit |
| **UTF-8 byte** | Số byte thực tế khi mã hóa chuỗi trước khi đưa vào thư viện | ASCII thường 1 byte; nhiều chữ có dấu/emoji dùng nhiều byte |

Ví dụ giả định đầu vào được biểu diễn theo Unicode chuẩn:

| Giá trị | Code point | UTF-8 byte | Ghi chú |
| --- | ---: | ---: | --- |
| `A` | 1 | 1 | Ký tự ASCII |
| `á` ở dạng dựng sẵn (NFC) | 1 | 2 | Một chữ nhìn thấy |
| `a` + dấu sắc kết hợp (NFD) | 2 | 3 | Nhìn giống `á` nhưng dữ liệu khác nếu chưa chuẩn hóa |
| `🔒` | 1 | 4 | Thường được JavaScript biểu diễn bằng hai UTF-16 code unit |
| `🔒🔒🔒` | 3 | 12 | Ba ký hiệu hiển thị |

Đây là lý do giới hạn **72 byte** của một số cách triển khai bcrypt không tương đương với **72 ký tự**. Một mật khẩu có thể chỉ khoảng 20–30 ký tự Unicode nhưng đã vượt 72 byte. Ngược lại, chuỗi 72 ký tự ASCII thường có đúng 72 byte nếu không bị biến đổi.

**Quy tắc triển khai:** ghi rõ chính sách theo đơn vị nào; dùng cùng một cách giải thích khi đăng ký, đổi mật khẩu, đăng nhập và ở mọi client. Nếu dùng giới hạn Unicode code point, tránh chỉ dựa vào `String.length` trong JavaScript vì giá trị đó đếm UTF-16 code unit.

## 4. Chọn giới hạn tối đa như thế nào?

Một chính sách thực tiễn có thể được xây dựng theo các bước:

1. **Chấp nhận ít nhất 64 ký tự** theo yêu cầu tham khảo của NIST đối với password verifier. Nếu có thể, chọn mức cao hơn như 128 hoặc 256 Unicode code point để hỗ trợ passphrase dài và mật khẩu do trình quản lý sinh.
2. **Định nghĩa đơn vị đếm rõ ràng.** Chẳng hạn: “Tối đa 256 Unicode code point sau chuẩn hóa NFC”; đồng thời thiết kế thông báo lỗi đơn giản cho người dùng.
3. **Xác định kích thước byte thực tế.** UTF-8 có thể cần tối đa 4 byte cho một Unicode code point hợp lệ; nếu chấp nhận 256 code point, giới hạn 1.024 byte sau mã hóa đủ bao phủ mọi giá trị hợp lệ của độ dài đó.
4. **Giới hạn kích thước request** ở gateway/API để tránh nhận body khổng lồ, nhưng bảo đảm không vô tình từ chối các mật khẩu hợp lệ do JSON encoding và metadata của request.
5. **Kiểm tra giới hạn thư viện KDF** trước khi áp dụng chính sách. Đặc biệt, quy tắc “chấp nhận 256 ký tự” sẽ không an toàn nếu thư viện bcrypt âm thầm chỉ dùng 72 byte đầu.
6. **Đo tải với input ở ranh giới chính sách** và giới hạn concurrency của password hashing để giảm rủi ro từ các request được gửi đồng thời.

Ví dụ chính sách nội bộ dưới đây có thể dùng làm điểm xuất phát để thảo luận:

```text
Password/passphrase input
  - tối đa 256 Unicode code point (sau NFC, nếu có NFC)
  - tối đa 1.024 UTF-8 byte (sau NFC)
  - từ chối rõ ràng nếu vượt ngưỡng
  - không tự cắt, trim hoặc chuyển chữ hoa/thường
  - hỗ trợ copy/paste và password manager
  - hạn mức HTTP request riêng ở gateway/API
  - KDF mặc định: Argon2id, điều chỉnh chi phí theo benchmark thực tế
```

Giới hạn byte trong ví dụ nhất quán với giới hạn 256 code point, do một code point Unicode hợp lệ mã hóa UTF-8 tối đa 4 byte. Nếu tổ chức chọn mức byte **thấp hơn**, cần giải thích rằng một số mật khẩu Unicode có thể bị từ chối dù vẫn nằm trong giới hạn số ký tự. Không để giao diện quảng bá “256 ký tự” trong khi server thực tế chỉ chấp nhận một phần đáng kể của các chuỗi Unicode dài như vậy.

## 5. Bcrypt và giới hạn 72 byte: rủi ro âm thầm cắt mật khẩu

Nhiều triển khai bcrypt truyền thống **chỉ xem xét tối đa 72 byte đầu của mật khẩu**. Tùy thư viện và phiên bản, đầu vào dài hơn có thể bị từ chối bằng lỗi hoặc bị cắt âm thầm. Không được giả định mọi thư viện bcrypt xử lý đầu vào dài giống nhau.

Hậu quả nghiêm trọng của việc cắt âm thầm:

- Khi hai chuỗi chỉ khác nhau ở **phần sau byte thứ 72**, chúng có thể được coi là cùng mật khẩu trong một triển khai bị cắt ở byte 72.
- Giao diện có thể hiển thị thông báo “Mật khẩu dài 100 ký tự đã lưu thành công” trong khi thực tế phần cuối không tham gia xác minh.
- Người dùng tưởng bổ sung phần cuối sẽ tăng độ khó đoán, nhưng hệ thống không dùng phần đó.
- Cắt theo byte có thể rơi vào giữa chuỗi UTF-8 nhiều byte; hành vi phụ thuộc cách thư viện nhận và xử lý dữ liệu.

Ví dụ minh họa rủi ro, **không phải mật khẩu để sử dụng thực tế**:

```text
P1 = "A" lặp 72 lần + "alpha"
P2 = "A" lặp 72 lần + "beta"

Nếu thư viện chỉ xét 72 byte đầu của input:
  effective_input(P1) == effective_input(P2)

Nếu thư viện kiểm tra độ dài và từ chối >72 byte:
  cả hai input phải bị từ chối rõ ràng, không được cho là đã lưu toàn bộ.
```

Tương tự, 20 ký hiệu `🔒` sẽ chiếm khoảng **80 byte UTF-8** dù có 20 Unicode code point. Một chính sách “cho phép 64 ký tự Unicode” có thể đã vượt ngưỡng bcrypt nếu không tính tới byte thực tế.

### Nên làm gì?

**Với hệ thống mới:** ưu tiên Argon2id khi nền tảng và thư viện hỗ trợ; scrypt là lựa chọn memory-hard khác. Các thuật toán này vẫn cần giới hạn input và benchmark phù hợp, nhưng tránh ngưỡng đầu vào 72 byte đặc trưng của nhiều triển khai bcrypt.

**Với hệ thống đang dùng bcrypt:** đánh giá phiên bản thư viện và dữ liệu hiện có, kiểm thử đầu vào dài hơn 72 byte. Có thể cần một trong các chiến lược sau:

- Chuyển sang Argon2id bằng cơ chế xác minh hash cũ và **rehash sau lần đăng nhập thành công** khi có mật khẩu gốc.
- Nếu vẫn phải dùng bcrypt, chỉ áp dụng **phương án tiền xử lý được thiết kế và đánh giá phù hợp** với hệ thống, có định dạng hash versioned, xác minh tương thích, xử lý an toàn mọi trường hợp byte/NUL và quản lý bí mật nếu có pepper. Không tùy tiện gọi `bcrypt(SHA256(password))` bằng dữ liệu nhị phân hoặc tự nghĩ ra một công thức.
- Nếu chưa hỗ trợ được mật khẩu dài theo yêu cầu, coi đó là **giới hạn cần khắc phục**, không tuyên bố hỗ trợ độ dài mà hệ thống thực tế không xác minh đầy đủ.

Đặc biệt, không “sửa” bằng cách cắt mật khẩu xuống 72 byte trong UI hoặc backend mà vẫn báo đăng ký thành công. Hành vi này khiến người dùng hiểu sai về bí mật đang bảo vệ tài khoản.

## 6. Password hashing, salt và chi phí tính toán có quan hệ gì với độ dài?

Password hashing khác với mã hóa hai chiều:

- **Mã hóa** cho phép khôi phục bản rõ khi có khóa thích hợp.
- **Password hashing** dùng hàm dẫn xuất chuyên dụng tạo bộ xác minh một chiều, thường lưu kèm **salt ngẫu nhiên riêng cho từng mật khẩu** và thông tin thuật toán/chi phí.

Khi xác minh, máy chủ chạy ứng viên qua đúng KDF với các tham số và salt liên quan rồi kiểm tra kết quả bằng API của thư viện. Bản ghi hash có thể có độ dài được xác định bởi thuật toán và định dạng lưu, **không phải bằng số ký tự mật khẩu người dùng nhập**.

Ví dụ, mã lưu Argon2id thường chứa tên thuật toán, phiên bản, tham số bộ nhớ/thời gian/song song, salt và giá trị dẫn xuất. Một passphrase 100 ký tự **không bắt buộc** dẫn đến chuỗi hash dài hơn 10 lần so với mật khẩu 10 ký tự. Do đó không nên đặt một giới hạn tối đa thấp chỉ vì nhầm tưởng phải lưu toàn bộ mật khẩu trong một cột DB.

| Thành phần | Tác động tới brute force | Tác động tới độ dài tối đa |
| --- | --- | --- |
| Mật khẩu/passphrase khó đoán | Tăng số ứng viên phải thử trong mô hình phù hợp | Chính sách phải cho phép người dùng nhập chuỗi đủ dài |
| Salt riêng cho mỗi bản ghi | Chống tái sử dụng tính toán trước và làm lộ mật khẩu trùng nhau | Salt không quyết định số ký tự tối đa có thể chấp nhận |
| Argon2id/scrypt | Tạo chi phí thời gian và bộ nhớ mỗi lần thử | Cần giới hạn tài nguyên, nhưng không có lý do đặt trần thấp như 16 ký tự |
| bcrypt | Làm chậm mỗi lần thử nhờ work factor | Nhiều triển khai có ngưỡng 72 **byte**, phải xử lý rõ ràng |
| PBKDF2 | Tăng chi phí theo số vòng lặp | Kiểm tra giới hạn của API, mã hóa đầu vào và thư viện cụ thể |
| Rate limit/MFA/passkey | Giảm hiệu quả tấn công qua endpoint online | Không thay thế kiểm tra đầy đủ chuỗi mật khẩu và KDF an toàn |

**Lưu ý hiệu năng:** thuật toán KDF có chi phí cấu hình tương đối ổn định theo tham số, nhưng tiếp nhận và xử lý chuỗi đầu vào khổng lồ vẫn có thể tốn tài nguyên ở bước giải mã JSON, chuyển Unicode, chuẩn hóa, cấp phát bộ nhớ hoặc truyền qua các lớp hệ thống. Đây là lý do cần **một giới hạn tối đa rộng nhưng hữu hạn** cùng kiểm soát số yêu cầu đồng thời.

## 7. Chuẩn hóa Unicode: chính sách phải ổn định giữa đăng ký và đăng nhập

Hai chuỗi nhìn giống nhau trên màn hình có thể có biểu diễn Unicode khác nhau. Ví dụ `á` có thể là ký tự dựng sẵn hoặc kết hợp chữ `a` với dấu sắc. Nếu ứng dụng hash chuỗi ở dạng này lúc đăng ký nhưng gửi dạng khác khi đăng nhập, kết quả verify có thể thất bại.

Một phương án là sử dụng **chuẩn hóa NFC** nhất quán trước khi hash và verify. Tuy nhiên, quy tắc này phải được thiết kế theo yêu cầu của sản phẩm và áp dụng **ngay từ đầu** hoặc có kế hoạch tương thích cho credential đã lưu. Không tự ý thay đổi chính sách chuẩn hóa giữa hai phiên bản mà không tính tới người dùng cũ.

Đặc biệt:

- Không tự `trim()` khoảng trắng ở đầu/cuối. Khoảng trắng có thể là phần hợp lệ của mật khẩu.
- Không tự chuyển mọi ký tự về chữ thường hoặc bỏ dấu.
- Không tự thay đổi Unicode theo kiểu “đơn giản hóa cho tiện”; các phép chuẩn hóa như NFKC có thể làm một số ký tự tương đương theo cách người dùng không mong muốn.
- Nếu áp dụng NFC, thực hiện **giống hệt** ở các luồng tạo mật khẩu, đổi mật khẩu, đăng nhập, nâng cấp hash và reset mật khẩu.
- Nếu đang chuyển chính sách cũ sang mới, có thể cần lưu **phiên bản quy tắc xử lý đầu vào** cho từng bộ xác minh, xác minh theo chính sách cũ rồi tạo hash mới sau khi xác minh thành công.

Cách đếm độ dài cũng cần được thực hiện trên **giá trị đầu vào đã được xác định sẽ đưa vào password KDF**, vì đó mới là chuỗi mà hệ thống thực sự kiểm tra.

## 8. Ví dụ Python: kiểm tra độ dài trước Argon2id

Đoạn mã sau minh họa một chính sách **tối đa 256 Unicode code point và 1.024 byte UTF-8 sau chuẩn hóa NFC**. Đây là chính sách ví dụ để hiểu cách bảo vệ đầu vào; giá trị chính thức cần thống nhất với sản phẩm và kiểm thử hiệu năng.

```python
# Cài thư viện trong môi trường dự án:
# python -m pip install argon2-cffi

import unicodedata

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MAX_CODEPOINTS = 256
MAX_UTF8_BYTES = 1024

# Các tham số minh họa; benchmark và chọn theo hướng dẫn hiện hành.
password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def prepare_password(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Mật khẩu không hợp lệ.")

    # Giữ nguyên khoảng trắng đầu/cuối; không tự đổi chữ hoa/thường.
    normalized = unicodedata.normalize("NFC", value)
    utf8_length = len(normalized.encode("utf-8"))

    if len(normalized) > MAX_CODEPOINTS:
        raise ValueError("Mật khẩu vượt quá độ dài cho phép.")

    if utf8_length > MAX_UTF8_BYTES:
        raise ValueError("Mật khẩu vượt quá kích thước cho phép.")

    return normalized

def create_password_hash(raw_password: str) -> str:
    password = prepare_password(raw_password)
    # Thư viện tạo salt ngẫu nhiên và nhúng tham số vào chuỗi hash.
    return password_hasher.hash(password)

def verify_password(raw_password: str, stored_hash: str) -> bool:
    try:
        password = prepare_password(raw_password)
        return password_hasher.verify(stored_hash, password)
    except (ValueError, VerificationError, InvalidHashError):
        return False
```

Các điểm cần xem xét khi đưa ví dụ vào sản phẩm:

1. **Kiểm tra độ dài tối thiểu** theo chính sách xác thực thực tế trong luồng tạo/đổi mật khẩu; ví dụ chỉ tập trung vào giới hạn tối đa.
2. **Hạn chế kích thước HTTP body** và giải mã JSON ở gateway/server trước khi cấp phát quá nhiều tài nguyên; hàm trên chỉ kiểm tra khi đã có đối tượng `str`.
3. **Giới hạn tốc độ và số phép KDF đồng thời** ở endpoint đăng nhập để tránh kẻ tấn công gửi nhiều request hợp lệ nhưng tốn CPU/bộ nhớ.
4. **Không ghi mật khẩu vào log** kể cả khi bị từ chối vì quá dài.
5. **Không dùng hàm này nguyên xi để xác minh hash cũ** nếu tài khoản được tạo bằng quy tắc chuẩn hóa hoặc giới hạn độ dài khác; phải có logic tương thích theo phiên bản.
6. **Dùng API verify của thư viện**, không tự so sánh hai chuỗi hash hoặc cố giải mã hash thành mật khẩu gốc.

Ví dụ có giới hạn 256 code point nên kiểm soát bộ nhớ/chi phí đầu vào ở mức hữu hạn, trong khi vẫn chấp nhận những passphrase dài vượt đáng kể mốc 64 ký tự.

## 9. Giao diện, API, thư viện và DB phải thống nhất

Lỗi độ dài tối đa thường xuất hiện do các tầng áp đặt **giới hạn khác nhau**. Ví dụ UI cho nhập 256 ký tự, API chỉ cho 128 byte, thư viện bcrypt cắt tại 72 byte, còn client mobile chỉ gửi 64 ký tự do một component cũ. Kết quả là mật khẩu có thể được lưu và kiểm tra theo những chuỗi khác nhau.

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu hoặc passphrase"] --> B["UI hỗ trợ paste/autofill; hiển thị chính sách chính xác"]
    B --> C["Gateway giới hạn request body"]
    C --> D["API giải mã, chuẩn hóa Unicode nhất quán"]
    D --> E{"Input nằm trong giới hạn đã công bố?"}
    E -->|Không| F["Từ chối rõ ràng; không cắt; không ghi secret vào log"]
    E -->|Có| G["KDF hỗ trợ đầy đủ độ dài này"]
    G --> H["Lưu hash + salt + tham số; không lưu plaintext"]
    H --> I["Verify cùng chính sách khi đăng nhập"]
```

| Tầng | Việc cần kiểm tra | Lỗi thường gặp |
| --- | --- | --- |
| UI web | Thông điệp độ dài, copy/paste, password manager, Unicode | `maxlength` trong HTML giới hạn theo UTF-16 code unit và có thể từ chối emoji sớm hơn dự kiến |
| Mobile | Thuộc tính input, giới hạn ký tự/byte và hành vi xử lý bàn phím | Client âm thầm cắt mật khẩu trước khi gọi API |
| Gateway | Giới hạn body phù hợp định dạng JSON, TLS, kích thước request | Body bị chặn dù mật khẩu nằm trong chính sách vì escape/metadata làm tăng số byte |
| Backend | Chuẩn hóa, đếm đúng đơn vị, reject rõ ràng, kiểm tra cùng chính sách | Đăng ký nhận chuỗi dài nhưng đăng nhập cắt khác |
| KDF | Giới hạn input, chi phí, mã hóa byte, phiên bản thư viện | bcrypt bỏ qua phần sau 72 byte |
| DB | Độ dài cột chứa **chuỗi hash đã mã hóa** và các tham số | Dùng `VARCHAR(64)` không đủ cho chuỗi hash có metadata, hoặc lưu plaintext |
| Migration | Kiểm tra hash cũ theo đúng thuật toán/chính sách cũ | Đổi quy tắc mới làm nhiều người dùng không thể đăng nhập |

Lưu ý với giao diện web: `<input type="password" maxlength="256">` có thể giới hạn theo **UTF-16 code unit**, khác với chính sách 256 Unicode code point. Nếu cần thực thi chính xác quy tắc code point, hãy kiểm tra bằng phương thức phù hợp ở client để hỗ trợ người dùng, và coi **kiểm tra ở backend** là nguồn quyết định cuối cùng.

## 10. Tại sao không chấp nhận độ dài vô hạn?

“Không hạn chế độ dài mật khẩu” nghe có vẻ thân thiện nhưng có thể tạo bề mặt từ chối dịch vụ khi một endpoint thực hiện hash mật khẩu tốn CPU/bộ nhớ.

Một request đăng nhập có thể gây chi phí ở nhiều nơi:

- Nhận dữ liệu qua mạng, giữ body trong bộ nhớ, parse JSON và tạo chuỗi.
- Chuẩn hóa Unicode, mã hóa UTF-8, sao chép buffer.
- Tra DB, gọi password KDF và quản lý hàng đợi xác minh.
- Tạo log/trace sai cách khiến hệ thống quan sát bị ngập dữ liệu.

Nếu endpoint xác minh mật khẩu Argon2id sử dụng khoảng 64 MiB trong một phép gọi, chỉ riêng **50 phép xác minh đồng thời** đã có thể tiêu thụ khoảng **3,2 GiB** bộ nhớ cho KDF, chưa tính overhead. Chi phí chủ yếu đến từ cấu hình và concurrency; input hàng megabyte có thể cộng thêm chi phí xử lý dữ liệu. Do vậy cần **giới hạn đầu vào và quản lý concurrency**, không chỉ một trong hai.

Một thiết kế tốt có thể:

- Chặn request body vượt ngưỡng hợp lý trước khi parse.
- Chặn độ dài/kích thước mật khẩu trước khi vào password KDF.
- Giới hạn tốc độ theo tài khoản, nguồn và dấu hiệu rủi ro; áp dụng MFA hoặc passkey nếu phù hợp.
- Giới hạn số tác vụ hash/verify đang chạy, thiết lập timeout và hàng đợi có giới hạn.
- Đo p95/p99 độ trễ khi nhiều request xác minh xảy ra cùng lúc.

Không nên dùng “bắt đầu hash chuỗi rất dài rồi xem có lỗi không” làm cách duy nhất để kiểm tra giới hạn. Việc phòng brute force online là nhiệm vụ của **luồng đăng nhập**, còn khả năng chống dò đoán offline phụ thuộc chủ yếu vào **password KDF và chất lượng mật khẩu** sau khi bảng hash bị lộ.

## 11. Ví dụ JavaScript: phân biệt code point và UTF-16 length

Đoạn ví dụ này minh họa vì sao kiểm tra `password.length` có thể không tương đương số Unicode code point:

```javascript
const password = "🔒".repeat(30);

console.log(password.length);         // 60 UTF-16 code unit
console.log([...password].length);    // 30 Unicode code point
console.log(new TextEncoder().encode(password).length); // 120 byte UTF-8
```

Nếu ứng dụng dùng chính sách 256 Unicode code point, frontend có thể dùng bộ đếm phù hợp để **hiển thị thông tin**; backend vẫn phải kiểm tra lại. Việc sử dụng `[...password]` tiện trong ví dụ nhỏ nhưng sẽ cấp phát thêm bộ nhớ theo đầu vào; với dữ liệu có nguy cơ rất lớn, nên giới hạn kích thước ở tầng giao nhận trước rồi mới xử lý chuỗi.

Đừng dựa vào đếm ký tự để bảo đảm người dùng đang nhập bí mật đủ mạnh. Một chuỗi lặp lại 100 emoji vẫn có thể dễ đoán; một passphrase gồm các từ được chọn độc lập ngẫu nhiên có thể tốt hơn dù ngắn hơn.

## 12. Những quyết định sai và cách sửa

| Thiết kế sai | Rủi ro | Hướng sửa |
| --- | --- | --- |
| Giới hạn 16 ký tự vì “DB không đủ chỗ” | Người dùng không sử dụng được passphrase dài; hiểu sai cách lưu password hash | Lưu chuỗi hash đúng định dạng và nâng giới hạn input phù hợp |
| Chấp nhận 100 ký tự nhưng âm thầm lấy 72 byte đầu cho bcrypt | Phần cuối không tham gia xác thực | Kiểm tra thư viện, chuyển sang KDF phù hợp hoặc migration có kiểm soát |
| Đếm `String.length` trên web, đếm UTF-8 byte trên server mà không giải thích | Mật khẩu Unicode bị từ chối không nhất quán | Công bố đơn vị đếm và thống nhất kiểm tra trên mọi tầng |
| Tự `trim()` passphrase vì cho rằng khoảng trắng là thừa | Biến đổi mật khẩu bí mật mà người dùng không biết | Giữ nguyên khoảng trắng; chỉ chuẩn hóa theo chính sách đã thiết kế |
| Cho phép body không giới hạn vì hash có độ dài cố định | Rủi ro cạn CPU/bộ nhớ/băng thông ở lớp trước KDF | Giới hạn body, độ dài input, tốc độ và concurrency |
| Thay đổi normalization mà không versioning | Hash cũ có thể không xác minh được | Giữ phiên bản xử lý cũ cho verify và migrate sau xác thực thành công |
| Đăng nhập từ chối mật khẩu dài hơn lúc đăng ký | Người dùng bị khóa khỏi tài khoản | Dùng chung quy tắc xử lý/giới hạn và kiểm thử hồi quy |
| Đăng ký thành công dù input đã bị cắt | Người dùng tưởng toàn bộ mật khẩu được lưu | Từ chối rõ ràng nếu vượt giới hạn; không cắt âm thầm |

## 13. Kiểm thử ranh giới và tính tương thích

Giả định chính sách minh họa hỗ trợ tối đa **256 Unicode code point sau NFC** và **1.024 UTF-8 byte**. Các tình huống nên kiểm thử:

| Input hoặc tình huống | Kỳ vọng |
| --- | --- |
| 64 ký tự ASCII hợp lệ | Chấp nhận nếu thỏa các quy tắc khác |
| 256 ký tự ASCII hợp lệ | Chấp nhận |
| 257 ký tự ASCII | Từ chối rõ ràng ở đăng ký/đổi mật khẩu |
| 256 emoji đơn (mỗi emoji 1 code point, 4 byte) | Chấp nhận về **độ dài** nếu giới hạn là 256 code point và 1.024 byte |
| 257 emoji đơn | Từ chối vì vượt 256 code point |
| Một chữ có dấu dạng NFC và dạng kết hợp NFD | Xác minh nhất quán theo chính sách chuẩn hóa đã công bố |
| Chuỗi có khoảng trắng ở đầu, cuối hoặc giữa | Không bị `trim` âm thầm |
| 72 byte và 73 byte khi còn dùng bcrypt | Có kiểm thử rõ hành vi thư viện, không để âm thầm mất dữ liệu |
| Mật khẩu chứa ký tự đa byte, dài 100 byte nhưng ít hơn 64 code point | Chấp nhận nếu chính sách cho phép và KDF xử lý đầy đủ |
| Request body hàng megabyte | Chặn theo hạn mức tài nguyên trước các thao tác tốn kém |
| Hai mật khẩu chỉ khác sau byte 72 | Với KDF/cấu hình hỗ trợ mật khẩu dài, phải được phân biệt |
| Đăng ký qua web, đăng nhập qua mobile | Cùng mật khẩu được xử lý giống nhau |
| Tài khoản có hash và policy phiên bản cũ | Verify theo đúng quy tắc cũ, migration an toàn khi đăng nhập |
| Nhiều request hợp lệ đồng thời ở độ dài tối đa | Độ trễ và bộ nhớ trong ngân sách, không dễ gây DoS |

Các phép thử nên dùng **chuỗi giả lập** hoặc giá trị tạo ngẫu nhiên trong môi trường kiểm thử. Không đưa mật khẩu thực vào log, báo cáo lỗi hoặc dữ liệu kiểm thử chia sẻ rộng rãi.

### Kiểm thử riêng cho bcrypt legacy

Một kiểm thử hồi quy quan trọng là tạo hai mật khẩu khác nhau ở phần sau 72 byte đầu và xác định thư viện hiện tại có từ chối hay nhầm là một mật khẩu hay không. Kết quả phụ thuộc phiên bản bcrypt; **không giả định** thư viện luôn âm thầm cắt. Với môi trường có dữ liệu legacy, việc đổi chính sách không được vô tình làm người dùng hiện tại mất khả năng đăng nhập. Khi nâng cấp, cần lưu định dạng hash cũ và xử lý xác minh theo thông tin đã thực sự dùng lúc tạo bản ghi.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** “NIST yêu cầu độ dài tối đa ít nhất 64 ký tự” có nghĩa người dùng phải tạo mật khẩu dài tối thiểu 64 ký tự không?

**Trả lời:** Không. Đó là khả năng mà hệ thống xác minh phải **cho phép chấp nhận**, không phải quy định mọi người dùng phải nhập đủ 64 ký tự. Độ dài tối thiểu là chính sách khác.

**Câu 2.** Vì sao 30 emoji có thể vượt 72 byte nhưng vẫn ít hơn 72 ký tự theo Unicode code point?

**Trả lời:** Một emoji đơn thường mã hóa thành 4 byte UTF-8, nên 30 emoji chiếm khoảng 120 byte dù có 30 Unicode code point.

**Câu 3.** Tại sao không cắt mật khẩu dài xuống 72 byte trước khi gọi bcrypt để “tránh lỗi”?

**Trả lời:** Việc cắt làm phần còn lại không tham gia xác minh và có thể khiến hai mật khẩu khác nhau được coi như nhau. Cần quy tắc minh bạch hoặc chuyển sang KDF hỗ trợ đầy đủ độ dài đã công bố.

**Câu 4.** Argon2id tạo hash có độ dài tương đối ổn định có nghĩa API nên cho phép người dùng gửi mật khẩu 100 MB không?

**Trả lời:** Không. Input quá lớn vẫn gây chi phí mạng, cấp phát, giải mã, chuẩn hóa và bộ nhớ; request dài còn tạo điều kiện gây cạn tài nguyên. Cần giới hạn hợp lý và quản lý KDF concurrency.

**Câu 5.** Vì sao chuẩn hóa NFC chỉ ở luồng đăng ký mà không ở đăng nhập là sai?

**Trả lời:** Hai cách biểu diễn Unicode nhìn giống nhau có thể tạo chuỗi byte khác nhau, khiến verify thất bại. Chính sách xử lý đầu vào phải nhất quán và có chiến lược tương thích cho hash cũ.

**Câu 6.** Một passphrase dài được ghép từ câu nói nổi tiếng có chắc an toàn hơn mật khẩu ngẫu nhiên ngắn hơn không?

**Trả lời:** Không. Kẻ tấn công có thể thử câu nói nổi tiếng sớm nhờ từ điển và quy luật. Độ dài nên đi cùng tính khó đoán, tính duy nhất và password hashing thích hợp.

## Kết luận

Một hệ thống password hashing an toàn nên **cho phép mật khẩu và passphrase đủ dài**, đồng thời **từ chối có chủ đích các đầu vào vượt giới hạn tài nguyên**. Hãy tách bạch Unicode code point với UTF-8 byte, xử lý rõ giới hạn 72 byte thường gặp ở bcrypt, tuyệt đối tránh cắt mật khẩu âm thầm và bảo đảm frontend, backend, KDF và các luồng xác thực áp dụng cùng chính sách. Kết hợp mật khẩu khó đoán, salt riêng, Argon2id hoặc KDF phù hợp, tham số chi phí đã đo tải và cơ chế phòng brute force ở luồng đăng nhập.

## Tài liệu tham khảo

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách mật khẩu, độ dài và cách xử lý đầu vào.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — hướng dẫn xác thực, password length, kiểm soát brute force.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt và tham số chi phí.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — đặc tính kỹ thuật và tham số Argon2.
