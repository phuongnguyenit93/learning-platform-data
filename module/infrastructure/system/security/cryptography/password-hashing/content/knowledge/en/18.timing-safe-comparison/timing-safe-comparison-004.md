# Early exit

**Early exit** là cách một thuật toán hoặc nhánh chương trình **kết thúc ngay khi đã có đủ thông tin để trả kết quả**, thay vì thực hiện toàn bộ lượng công việc dự kiến. Trong code thông thường, early exit giúp tiết kiệm CPU và giảm độ trễ. Nhưng trong xử lý dữ liệu xác thực, một số kiểu early exit có thể khiến **thời gian chạy phụ thuộc vào bí mật** hoặc khiến người ngoài suy đoán được **trạng thái tài khoản**.

Bài học thuộc chương **Timing và constant-time** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là early exit khi **so sánh hash, MAC hoặc token**, phân biệt nó với các nhánh thoát sớm của luồng đăng nhập, và áp dụng đúng API xác minh mật khẩu. Những kiến thức này bổ sung cho việc dùng **Argon2id, bcrypt, scrypt, PBKDF2**, salt riêng, tham số chi phí, nâng cấp hash và kiểm soát dò đoán ngoại tuyến/trực tuyến. Password hash là giá trị phục vụ **xác minh**, không phải mật khẩu được mã hóa để giải mã lại.

> **Ghi nhớ từ đầu:** không phải mọi lệnh `return` sớm đều là lỗi bảo mật. Vấn đề là **điều kiện thoát sớm có phụ thuộc vào dữ liệu bí mật hay trạng thái nhạy cảm**, và đối tượng tấn công có **quan sát được sự khác biệt đủ đáng tin cậy** không. Cách xử lý đúng phải dựa trên mô hình đe dọa, không phải chỉ tìm và xóa mọi câu lệnh `return`.

## 1. Early exit trong so sánh byte là gì?

Giả sử chương trình cần kiểm tra hai dãy byte dài `n` có bằng nhau không. Một cách viết đơn giản:

```python
# ANTI-PATTERN: không dùng để so sánh giá trị xác thực bí mật.
def equal_with_early_exit(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    for left, right in zip(a, b):
        if left != right:
            return False  # Thoát ngay tại byte khác đầu tiên.

    return True
```

Nếu hai dãy byte khác ngay byte đầu tiên, vòng lặp chỉ cần một lần so sánh. Nếu chúng giống nhau ở 31 byte đầu và khác tại byte cuối của một giá trị dài 32 byte, vòng lặp phải so sánh đủ 32 lần.

```text
Giá trị kỳ vọng:  [A0] [B1] [C2] [D3] [E4] ... [Z9]

Ứng viên 1:       [FF] [B1] [C2] [D3] [E4] ... [Z9]
                   ^
                   khác ở byte đầu -> có thể thoát sớm

Ứng viên 2:       [A0] [B1] [C2] [D3] [FF] ... [Z9]
                                       ^
                                       chạy lâu hơn trước khi khác
```

Các byte ở đây chỉ là ký hiệu minh họa. Điểm quan trọng là **đường thực thi** của hàm so sánh thay đổi theo **vị trí khác biệt đầu tiên**. Nếu đối tượng tấn công có thể kiểm soát ứng viên và đo thời gian đủ tốt, đây là một dạng **timing side channel** (*kênh kề thời gian*).

### Công thức trực giác

Với `k` là số byte đầu giống nhau và `n` là tổng độ dài:

\[
\text{số lượt so sánh của ví dụ}\approx\min(k+1,n).
\]

Thời gian thực tế **không đơn giản bằng số lượt nhân một hằng số cố định**: CPU, compiler, runtime, bộ nhớ đệm, quy trình chạy nền và độ phân giải phép đo đều ảnh hưởng. Tuy nhiên, nếu số công việc thay đổi **một cách có hệ thống theo dữ liệu bí mật**, đó là dấu hiệu cần đánh giá.

## 2. Khi nào early exit có thể tiết lộ thông tin?

Một kênh kề thời gian cần có cả **nguồn chênh lệch** lẫn **khả năng quan sát**. Không phải cứ có `return False` là kẻ tấn công sẽ đọc được bí mật.

| Yếu tố | Câu hỏi cần xét | Ví dụ |
| --- | --- | --- |
| **Điều kiện phụ thuộc bí mật** | Nhánh dừng có thay đổi theo byte hoặc tiền tố của giá trị cần bảo vệ không? | So MAC dự kiến với MAC do bên ngoài cung cấp |
| **Ứng viên do ai kiểm soát?** | Đối tượng tấn công có thể chọn đầu vào so sánh và thử nhiều lần không? | Token hoặc authentication tag gửi từ client |
| **Mức quan sát** | Có đo được thời gian xử lý cục bộ, cùng máy hoặc qua mạng không? | Đo latency với nhiều yêu cầu và thống kê |
| **Nhiễu đo** | KDF, mạng, lập lịch CPU, cache, hàng đợi có che khuất tín hiệu không? | Xử lý HTTP đa tầng có độ trễ dao động |
| **Giới hạn truy cập** | Rate limit, quota, kiểm soát lạm dụng có hạn chế số phép thử không? | Endpoint chỉ cho số lượt kiểm tra hữu hạn |
| **Giá trị thông tin** | Biết thêm một phần dữ liệu có giúp giả mạo hoặc chiếm quyền không? | Từng byte của authentication tag được kiểm soát bằng so sánh sai |

Đối với **MAC hoặc token do client trực tiếp cung cấp**, một so sánh byte dừng sớm có thể nguy hiểm hơn vì đối tượng tấn công có thể **lựa chọn byte ứng viên** khá trực tiếp. Với **password hash của KDF**, đầu ra để so sánh được **tính từ mật khẩu ứng viên bằng hàm mật mã**, không phải một dãy byte tùy ý mà kẻ tấn công chọn theo từng vị trí. KDF có salt và chi phí cao cũng tạo khác biệt đáng kể về thời gian so với vài byte so sánh.

Vì vậy, **không nên khẳng định một vòng lặp early exit trong so sánh KDF tự động cho phép khôi phục từng ký tự của mật khẩu qua mạng**. Khả năng khai thác phụ thuộc kiến trúc và quyền kiểm soát đầu vào. Nhưng vì có API so sánh an toàn, việc **tránh đưa quyết định bí mật vào thời gian so sánh** vẫn là nguyên tắc triển khai tốt, đồng thời giúp tránh lỗi khi cùng hàm được tái sử dụng cho MAC/token có mô hình đe dọa khác.

## 3. Constant-time comparison khắc phục được phần nào?

Một phép **constant-time comparison** trong ngữ cảnh này cố gắng để **đường thực thi và lượng công việc không phụ thuộc vào giá trị byte đang so** đối với các đầu vào có dạng hợp lệ và độ dài được kiểm soát.

Thay vì dừng ở byte khác đầu tiên, một phép so sánh có thể xử lý toàn bộ dãy byte cố định rồi tổng hợp khác biệt. Mã sau mô tả **ý tưởng**, không phải thư viện mật mã an toàn để tự dùng trong production:

```python
# CHỈ MINH HỌA Ý TƯỞNG, KHÔNG DÙNG THAY CHO API THƯ VIỆN.
def conceptual_full_scan(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False

    difference = 0
    for left, right in zip(a, b):
        difference |= left ^ right

    return difference == 0
```

Ở mức mã nguồn, vòng lặp này không `return` khi gặp byte không khớp. **Nhưng code Python tự viết không bảo đảm constant-time ở cấp máy**: interpreter, kiểu dữ liệu, phân bổ đối tượng và cơ chế tối ưu của runtime có thể gây khác biệt. Ngay cả trong ngôn ngữ biên dịch, compiler cũng có thể tối ưu code theo cách cần kiểm tra.

**Cách thực hành:** dùng primitive đã được thư viện cung cấp, chẳng hạn `hmac.compare_digest()` trong Python, hoặc API xác minh của KDF/framework được bảo trì. Không tuyên bố một đoạn code “constant-time” chỉ vì bản thân nó không chứa `break`.

### “Constant-time” không có nghĩa toàn bộ request mất đúng một thời gian

Trong thực hành, hầu hết bảo đảm của API so sánh chỉ áp dụng cho **phần so sánh** khi đầu vào có kiểu và độ dài thích hợp. Các bước còn lại có thể khác biệt:

- Truy vấn database có record hay không.
- Parse hash và kiểm tra định dạng/phiên bản.
- Chạy Argon2id, scrypt, bcrypt hay PBKDF2 với cost lịch sử khác nhau.
- Xử lý retry, cache, queue, MFA, trạng thái khóa và chính sách phiên.
- Truyền dữ liệu qua mạng và phản hồi từ dịch vụ ngoài.

Do đó, nói “chúng ta dùng `compare_digest` nên endpoint đăng nhập constant-time” là **kết luận sai phạm vi**.

## 4. Python: dùng `hmac.compare_digest()` thay cho vòng lặp early exit

Khi **thật sự cần tự so sánh byte dẫn xuất** (ví dụ ứng dụng dùng API cấp thấp `hashlib.pbkdf2_hmac` hoặc `hashlib.scrypt`), lựa chọn của Python là:

```python
import hmac


def safe_compare_derived_keys(actual: bytes, expected: bytes) -> bool:
    if not isinstance(actual, bytes) or not isinstance(expected, bytes):
        return False

    # Kiểm tra record đã được validate trước đó về định dạng và độ dài.
    return hmac.compare_digest(actual, expected)
```

`compare_digest()` được thiết kế để giảm rò rỉ thời gian **theo giá trị nội dung** so với vòng lặp dừng sớm. Tuy nhiên, tài liệu API lưu ý **kiểu và độ dài không khớp** có thể ảnh hưởng thời gian hoặc kết quả; đừng dùng nó như công cụ giấu mọi thông tin về kích thước đầu vào.

Đối với password hash, ứng dụng thường đã biết **độ dài đầu ra dự kiến** (chẳng hạn derived key 32 byte). Cần kiểm tra metadata và độ dài **trước khi cấp phát hay tính KDF**, không để client chỉ định tùy ý độ dài, số vòng hoặc dung lượng RAM:

```python
import hmac


def verify_fixed_length_key(actual: bytes, expected: bytes) -> bool:
    # Trường hợp dữ liệu có kích thước công khai cố định trong giao thức.
    if len(actual) != 32 or len(expected) != 32:
        return False
    return hmac.compare_digest(actual, expected)
```

Ở đây việc từ chối sớm giá trị **sai độ dài** không tiết lộ byte bí mật trong hai giá trị cố định độ dài, miễn là thông tin độ dài **không được xem là bí mật** trong giao thức. Đây là ví dụ cho thấy **không phải mọi early exit đều cần loại bỏ**.

Không ghi các byte `actual`/`expected`, mật khẩu ứng viên hoặc mã hash đầy đủ vào log để “xem tại sao không khớp”; những dữ liệu đó có thể trở thành nguồn rò rỉ độc lập với thời gian.

## 5. So sánh hash đúng: phải tái sử dụng salt và cost đã lưu

Trước khi nói tới timing, cần bảo đảm **đúng giao thức xác minh**. Với password KDF:

\[
H_{\mathrm{saved}}=\mathrm{KDF}(P,S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

\[
H_{\mathrm{candidate}}
=\mathrm{KDF}(P',S_{\mathrm{saved}},C_{\mathrm{saved}}).
\]

Các tham số `S_saved` và `C_saved` phải lấy từ **password record**, không tự tạo mới tại mỗi lần đăng nhập. Nếu dùng `hash(P')` và thư viện mặc định sinh salt mới, hai chuỗi hash thường khác nhau dù `P'=P`. Đó là một **lỗi logic xác minh**, hoàn toàn khác lỗi early exit.

```text
Đúng:
  record = {algorithm, version, salt_saved, params_saved, hash_saved}
  verify(candidate_password, record) -> True / False

Sai:
  new_record = hash(candidate_password)  # Tạo salt mới.
  compare(new_record, stored_record)      # Thường thất bại.
```

Vì vậy hãy **ưu tiên verifier của thư viện chuyên dụng**:

| KDF | Cách xác minh nên ưu tiên | Điểm cần lưu ý |
| --- | --- | --- |
| **Argon2id** | `PasswordHasher.verify(encoded_hash, password)` (ví dụ `argon2-cffi`) | Thư viện đọc salt, phiên bản, `m/t/p` từ chuỗi hash |
| **bcrypt** | `bcrypt.checkpw(password_bytes, hash_bytes)` | Đọc salt/cost từ bản ghi; xử lý giới hạn **72 byte** của nhiều triển khai |
| **scrypt** | Verifier framework hoặc `hashlib.scrypt` + `compare_digest` | Đúng `N/r/p`, salt, độ dài và ngân sách RAM |
| **PBKDF2** | Verifier framework hoặc `hashlib.pbkdf2_hmac` + `compare_digest` | Đúng PRF, số vòng, salt và độ dài đầu ra |

Không áp dụng một công thức tự chế như `SHA256(salt + password)` rồi so chuỗi để thay cho password KDF. Salt riêng hạn chế chia sẻ phép tính giữa bản ghi, còn Argon2id/scrypt/bcrypt/PBKDF2 với tham số phù hợp làm phép thử ngoại tuyến tốn chi phí.

Salt của bản ghi mới cần được sinh bằng **CSPRNG** (bộ sinh số giả ngẫu nhiên an toàn cho mật mã), không lấy từ timestamp, username hay một hằng số chung. Khi xác minh, luôn dùng lại salt đã lưu; đây là yêu cầu độc lập với cách so sánh byte an toàn.

## 6. Ví dụ Argon2id: verifier đã xử lý việc so sánh

Ví dụ Python dùng `argon2-cffi` với một cấu hình **minh họa**, không phải thông số production mặc định cho mọi máy chủ:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB vùng làm việc
    time_cost=3,        # Số pass, không phải số giây
    parallelism=1,
)


def register_password(password: str) -> str:
    # Thư viện tự tạo salt ngẫu nhiên mới cho bản ghi.
    return hasher.hash(password)


def check_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        # Ứng dụng phải ghi nhận lỗi kỹ thuật an toàn, không lộ hash/trace.
        return False


record = register_password("example-only-not-a-real-password")
assert check_password(record, "example-only-not-a-real-password")
assert not check_password(record, "incorrect-password")
```

Ở ví dụ này, ứng dụng **không tự so byte hash bằng `==`**. `verify()` xử lý định dạng hash, salt, cost và so sánh theo thư viện. Trách nhiệm tiếp theo vẫn thuộc ứng dụng: kiểm soát lưu lượng, trạng thái tài khoản, MFA, phiên, lỗi dữ liệu và nâng cấp hash.

Nếu dùng KDF phiên bản cũ hoặc thuật toán khác, **không ép nó qua một verifier chỉ hỗ trợ Argon2id**. Hãy phân loại bản ghi theo metadata và dùng verifier phù hợp; chỉ rehash sang chính sách mới sau khi mật khẩu được xác minh hợp lệ.

### Tại sao không tự “bảo đảm constant-time” bằng cách thêm `sleep`?

Một ý tưởng sai là đo mỗi lần kiểm tra rồi `sleep` cho tới đủ 200 ms. Cách làm này không loại bỏ mọi khác biệt:

- Thời gian xử lý có thể **vượt** ngưỡng khi máy quá tải.
- Luồng ngủ có thể tạo thêm chênh lệch theo scheduler và hàng đợi.
- Những nhánh khác trong yêu cầu có thể rò rỉ qua metadata, bộ nhớ đệm, phản hồi hoặc lỗi.
- Kẻ tấn công có thể phát nhiều request để làm cạn kết nối hoặc tài nguyên.

Không dùng delay cố định như một **thay thế** cho verifier đúng và API so sánh an toàn. Nếu có yêu cầu làm đồng đều phản hồi, đó phải là một phần được đo và đánh giá của thiết kế xác thực tổng thể.

## 7. Early exit ở cấp luồng đăng nhập: tài khoản không tồn tại

Một loại early exit khác không liên quan tới so byte hash:

```python
# ANTI-PATTERN ở mức luồng đăng nhập nếu không đánh giá enumeration.
def login_naive(username, candidate):
    account = database.find_user(username)
    if account is None:
        return False  # Không phải chạy password KDF.

    return password_verifier.verify(account.password_hash, candidate)
```

Hai nhánh có đặc tính thời gian khác nhau:

- **Tên đăng nhập không tồn tại:** chỉ truy vấn database và trả về.
- **Tên đăng nhập tồn tại, mật khẩu sai:** truy vấn database **và chạy KDF**, có thể tốn nhiều CPU/RAM.

Đối tượng tấn công không cần biết mật khẩu thật để quan sát sự khác biệt giữa hai lớp tài khoản nếu endpoint có đủ tín hiệu. Đây là nguy cơ **account enumeration** (*dò sự tồn tại tài khoản*), chứ không phải nguy cơ “so sánh byte đầu tiên”.

### Dummy hash là gì?

Một số hệ thống xử lý tài khoản không tồn tại bằng cách xác minh ứng viên với **một bản ghi hash giả cố định nhưng hợp lệ**, làm hai đường đi có công việc KDF gần nhau hơn. Đây là **một kỹ thuật giảm chênh lệch**, không phải điều kiện đủ để chứng minh toàn bộ HTTP request constant-time:

```text
Nếu account tồn tại:
    xác minh candidate với password record thật

Nếu account không tồn tại:
    xác minh candidate với dummy record có tham số phù hợp

Cả hai:
    nếu không đủ điều kiện xác thực -> lỗi chung
```

**Cảnh báo vận hành:** dummy verification cũng tiêu tốn RAM/CPU. Nếu hệ thống chạy một phép Argon2id tốn 64 MiB cho mọi username ngẫu nhiên mà không có rate limiting và giới hạn đồng thời, đối tượng tấn công có thể gây **từ chối dịch vụ**. Các bản ghi cũ có cost khác cũng khiến đường đi không hoàn toàn đều nhau.

Cần cân nhắc rủi ro dò tài khoản, dữ liệu bị lộ qua các endpoint khác, ngân sách CPU/RAM và lượng request đồng thời. Có thể phối hợp **thông báo lỗi chung, kiểm soát tốc độ, phát hiện bot và kiểm thử timing** để chọn cách giảm enumeration hợp lý. Không được biến giảm rò rỉ thời gian thành lỗ hổng tài nguyên mới.

## 8. Early exit khi kiểm tra dữ liệu đầu vào: cái gì nên giữ?

Các bước xử lý xác thực vẫn cần **từ chối dữ liệu không hợp lệ**: không nên chạy KDF với bản ghi hỏng hoặc tham số không được kiểm soát.

| Nhánh early exit | Có thể hợp lý không? | Điều kiện cần hiểu |
| --- | --- | --- |
| Request quá lớn, sai cú pháp, thiếu trường bắt buộc | **Có** | Thông tin về định dạng công khai; giảm tài nguyên và chống DoS |
| Salt/hash không đúng độ dài của schema | **Có** | Ghi lỗi nội bộ an toàn, tránh tiết lộ metadata nhạy cảm cho người ngoài |
| `iterations`, `memory_cost` hoặc `dkLen` vượt trần | **Có, nên fail closed** | Không chạy phép KDF do client/record lỗi áp chi phí tùy ý |
| So giá trị MAC bí mật, thoát khi byte đầu sai | **Không nên** | Dùng phép so sánh được thiết kế chống rò theo nội dung |
| Thoát sớm khi username không tồn tại | **Cần đánh giá** | Có thể lộ sự tồn tại tài khoản qua timing/phản hồi |
| Mật khẩu sai từ verifier thư viện, không cấp phiên | **Đúng** | Cần dừng luồng xác thực, không “chạy tiếp cho đủ thời gian” rồi cấp quyền |
| Tài khoản bị vô hiệu hóa, không cấp quyền | **Đúng về chính sách** | Nhưng chi tiết lý do/phản hồi có thể tiết lộ trạng thái tài khoản |

**“Fail closed”** nghĩa là khi gặp lỗi hoặc dữ liệu không hợp lệ, hệ thống **không cấp quyền truy cập**. Không vì muốn đồng đều thời gian mà bỏ qua điều kiện từ chối, thử fallback bằng SHA-256 nhanh, hoặc chấp nhận một record không parse được.

### Kiểm soát byte và độ dài

Trong một giao thức có **độ dài tag công khai và cố định**, từ chối đầu vào sai độ dài thường không tiết lộ giá trị bí mật của tag. Tuy vậy, nếu chính **độ dài của một bí mật** là thông tin nhạy cảm, thiết kế phải cân nhắc cả đường rò đó.

Đối với bcrypt, mật khẩu dài quá **72 byte** có thể bị cắt ngầm trong một số triển khai legacy hoặc bị từ chối ở bản mới. Chính sách từ chối sớm trước verify phải xét **tương thích các bản ghi cũ**; không được âm thầm đổi cách diễn giải mật khẩu khiến người dùng không đăng nhập được.

## 9. Thực hành PBKDF2: tách validate, dẫn xuất và so sánh

Ví dụ dùng Python để minh họa việc một record PBKDF2 cần **cùng salt, iterations, PRF và độ dài đầu ra** khi xác minh. Ở đây, early exit với bản ghi không hợp lệ được dùng để **giới hạn tài nguyên**, còn so sánh nội dung byte dùng `hmac.compare_digest()`.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha256"
SALT_LEN = 16
DK_LEN = 32
EXAMPLE_ITERATIONS = 600_000  # Minh họa; benchmark trước production.
MAX_ITERATIONS = 2_000_000    # Giới hạn minh họa, không phải chuẩn chung.
MIN_ITERATIONS = 100_000    # Ví dụ để thấy kiểm soát metadata.


def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt,
        EXAMPLE_ITERATIONS, dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "iterations": EXAMPLE_ITERATIONS,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "hash_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_record(candidate: str, record: dict) -> bool:
    # Dữ liệu từ nơi lưu trữ cần validate, kể cả khi request client
    # không được phép tự cung cấp metadata này.
    if not isinstance(record, dict) or record.get("scheme") != SCHEME:
        return False

    iterations = record.get("iterations")
    if type(iterations) is not int:
        return False
    if not (MIN_ITERATIONS <= iterations <= MAX_ITERATIONS):
        return False

    try:
        salt_text = record["salt_b64"]
        hash_text = record["hash_b64"]
        if not isinstance(salt_text, str) or not isinstance(hash_text, str):
            return False
        if len(salt_text) > 64 or len(hash_text) > 128:
            return False  # Trần kích thước trước khi giải mã.

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(hash_text, validate=True)
    except (KeyError, ValueError, binascii.Error):
        return False

    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8"),
        salt, iterations, dklen=DK_LEN
    )
    return hmac.compare_digest(actual, expected)


record = create_record("demo-only-not-a-real-password")
assert verify_record("demo-only-not-a-real-password", record)
assert not verify_record("wrong-password", record)
```

**Những chi tiết quan trọng:**

1. **Salt mới** chỉ được sinh khi `create_record()` tạo một password hash mới. Khi `verify_record()` chạy, salt được lấy từ `record`.
2. `iterations` đến từ **metadata đã lưu** và phải nằm trong **giới hạn được phép** để tránh dữ liệu bị sửa ép hệ thống tính quá lâu.
3. Kiểm tra `scheme`, kiểu dữ liệu, độ dài Base64 và độ dài byte là các **early exit có lý do hợp lệ** trong một giao thức với schema công khai.
4. So sánh **nội dung 32 byte** chỉ thực hiện khi dữ liệu đúng dạng và dùng `compare_digest`, không dùng vòng lặp dừng ở byte đầu sai.
5. Ứng dụng thật cần xử lý lỗi tài nguyên, giới hạn độ dài mật khẩu, chống enumeration, log kỹ thuật an toàn, version của nhiều PRF và các record legacy. Không sao chép trần iterations trong ví dụ để áp dụng bừa lên dữ liệu đã có.
6. Không tự xây lại cơ chế hashing của framework nếu thư viện đã có định dạng `verify_password` được kiểm chứng và khả năng nâng cấp bản ghi.

PBKDF2 chủ yếu tăng chi phí tính CPU. **Argon2id và scrypt** có thêm khả năng điều chỉnh bộ nhớ; tuy vậy cả bốn lựa chọn đều cần salt riêng, cost đủ mạnh và luồng xác minh đúng.

## 10. Early exit có thể tạo lỗi ngoài thời gian

Early exit không chỉ liên quan đến rò rỉ timing: nhánh thoát sớm còn có thể gây **bypass xác thực** hoặc **bỏ qua quy trình bảo vệ** nếu kiểm tra sai thứ tự.

### Lỗi 1: cấp phiên ngay khi password verify thành công

```python
# PSEUDOCODE SAI nếu tài khoản còn cần các kiểm tra xác thực khác.
if password_verifier.verify(record, candidate):
    return create_full_session(user)  # Bỏ qua MFA/trạng thái tài khoản.
```

Kết quả hash khớp **không đồng nghĩa** người dùng đã đáp ứng mọi yêu cầu đăng nhập. Còn có thể cần:

- Kiểm tra tài khoản bị khóa/tạm ngừng/quyền truy cập.
- Thực hiện MFA hoặc passkey theo chính sách.
- Đánh giá tín hiệu rủi ro của phiên, thiết bị và địa chỉ mạng.
- Áp dụng chính sách đổi/đặt lại mật khẩu, rehash và cấp phiên an toàn.

### Lỗi 2: lỗi parse hash hoặc KDF gây “success by default”

```python
# PSEUDOCODE RẤT NGUY HIỂM.
try:
    valid = password_verifier.verify(record, candidate)
except Exception:
    valid = True  # TUYỆT ĐỐI KHÔNG LÀM.
```

Khi hash hỏng, pepper/KMS lỗi hoặc máy chủ quá tải, phải **từ chối có kiểm soát**, phân loại và giám sát lỗi; không thể bảo vệ đăng nhập bằng cách coi ngoại lệ là hợp lệ. Phản hồi cho người dùng nên tránh rò thông tin nhạy cảm, nhưng log kỹ thuật có thể phân biệt lỗi mật khẩu sai với lỗi hạ tầng bằng **mã sự kiện không chứa bí mật**.

### Lỗi 3: “kiểm tra cho đủ” làm phát sinh thao tác sau lỗi

Đừng vì muốn tránh timing leak mà chạy tiếp các bước **có tác dụng phụ** sau khi phát hiện đầu vào không hợp lệ: cấp token, gửi mã reset, thay thông tin tài khoản hoặc ghi đè password record. Những việc này phải chỉ xảy ra sau khi đã **thỏa điều kiện an toàn cần thiết**. Cân bằng phản hồi đồng nhất và fail closed là một phần của kiến trúc xác thực.

## 11. Đo timing thế nào để không ngộ nhận?

Một phép đo đơn lẻ hiếm khi đủ để chứng minh có hoặc không có kênh kề thời gian. Nên đánh giá **có phương pháp trong môi trường kiểm thử có quyền**, với dữ liệu giả và tải được kiểm soát:

1. **Xác định giả thuyết:** muốn kiểm tra rò byte đầu tiên của MAC, khác biệt tài khoản tồn tại/không tồn tại, hay nhánh parse lỗi? Mỗi trường hợp có mô hình tấn công khác.
2. **Chuẩn hóa điều kiện:** dùng cùng máy/hạ tầng, cùng tải và lặp nhiều lượt; tách độ trễ ứng dụng khỏi mạng khi có thể.
3. **Đo phân phối thay vì một điểm:** thu median, p95/p99, độ dao động và kích thước mẫu; so sánh nhóm đầu vào không chứa bí mật thật.
4. **Kiểm soát yếu tố nhiễu:** cache, bộ nhớ đệm, kết nối cơ sở dữ liệu, JIT/runtime, CPU frequency scaling, hàng đợi và scheduler.
5. **Ưu tiên phân tích code và primitive:** một phép đo “không thấy khác biệt” qua mạng không chứng minh hàm so sánh byte bên trong đã constant-time.
6. **Kiểm tra tài nguyên đồng thời:** dummy KDF hoặc `sleep` có thể giảm một khác biệt nhưng gây nghẽn dịch vụ; phải đo CPU/RAM, lượng request và lỗi dưới tải có kiểm soát.

### Ví dụ ý tưởng phép đo cục bộ

```text
Nhóm A: hai byte array cùng độ dài, khác ở byte đầu
Nhóm B: hai byte array cùng độ dài, khác ở byte cuối
Nhóm C: hai byte array cùng độ dài, bằng nhau

Thử nhiều lượt với hàm so sánh cố ý early exit và
hàm so sánh chuyên dụng, ghi phân phối thời gian.

Mục tiêu: nhận diện khả năng phụ thuộc vào vị trí byte khác,
không suy từ một mẫu sang một kết luận khai thác thực tế.
```

Với dữ liệu ngắn và runtime hiện đại, khác biệt có thể rất nhỏ hoặc nhiễu che khuất. Điều đó không phải lý do tiếp tục dùng vòng lặp early exit cho bí mật: việc dùng primitive an toàn đáng tin cậy thường đơn giản hơn so với cố “chứng minh bằng benchmark” rằng code tự viết không thể bị khai thác.

## 12. Các ngộ nhận thường gặp

**“Bất kỳ early return nào cũng là timing vulnerability.”** Sai. Từ chối input sai cú pháp hoặc tham số KDF vượt trần là kiểm tra an toàn cần thiết. Rủi ro xảy ra khi nhánh tiết lộ **dữ liệu nhạy cảm** và đối tượng tấn công có thể quan sát.

**“Không có `break` trong source code nghĩa là constant-time.”** Không. Interpreter, compiler, cấp phát bộ nhớ và thuật toán thư viện có thể thay đổi đường thực thi. Dùng primitive đã được kiểm chứng phù hợp nền tảng.

**“`hmac.compare_digest()` khiến toàn bộ request đăng nhập constant-time.”** Sai. Nó giảm rò rỉ thời gian theo **nội dung so sánh**, không kiểm soát thời gian database lookup, KDF cost, mạng, queue hoặc MFA.

**“Có salt và Argon2id rồi thì không cần quan tâm timing.”** Sai ở mức nguyên tắc. Salt và KDF xử lý **dò đoán ngoại tuyến**, không bảo vệ mọi thao tác so MAC/token hay tài khoản có/không tồn tại. Tuy nhiên cũng không thể khẳng định rò từng byte của password hash là khai thác khả thi chỉ vì code so sánh có early exit.

**“Chỉ cần tăng cost KDF sẽ chống được account enumeration.”** Không chắc. Chi phí cao có thể khiến khác biệt thời gian giữa tài khoản có/không có càng rõ, và làm endpoint dễ bị DoS nếu thiếu giới hạn đồng thời.

**“Thêm `sleep(0.2)` khiến việc so sánh an toàn.”** Không. Một delay tùy ý không đảm bảo che mọi khác biệt và có thể làm cạn tài nguyên khi bị gọi hàng loạt.

**“So sánh hash bằng `==` luôn an toàn vì chỉ kiểm tra True/False.”** Không nên dựa vào toán tử ngôn ngữ như một primitive chống rò rỉ thời gian khi tự so sánh giá trị xác thực. Với password KDF, hãy dùng verifier thư viện hoặc `compare_digest` cho byte đầu ra được kiểm soát.

**“Tài khoản không tồn tại nên luôn chạy hash giả bằng cấu hình đắt nhất.”** Không. Dummy hash có thể giảm chênh lệch nhưng còn phải đánh giá ngân sách RAM/CPU, cost cũ, rate limit và DoS.

**“Đổi hash cũ sang Argon2id chỉ cần băm lại chuỗi hash đã lưu.”** Sai. Rehash đúng phải dùng **mật khẩu gốc vừa được xác minh hợp lệ** hoặc qua quy trình đặt lại; thay hash không thể xóa bản dump cũ đã bị đánh cắp.

## 13. Tình huống thực hành: từ “lỗi sai mật khẩu” tới ba nguồn timing

**Bối cảnh:** một ứng dụng có 200.000 tài khoản, lưu hash bcrypt cũ và Argon2id mới. Nhóm phát triển phát hiện thời gian phản hồi đăng nhập không đồng đều. Code hiện tại có ba hành vi:

1. Username không tồn tại: trả lỗi ngay sau truy vấn.
2. Username tồn tại: chạy verifier tương ứng, rồi nếu tự so derived key thì vòng lặp `return False` tại byte khác đầu tiên.
3. Sau khi password đúng: đôi khi cấp session trước khi kiểm tra MFA.

### Phân tích từng hành vi

| Hành vi | Vấn đề | Hướng khắc phục |
| --- | --- | --- |
| Không có username thì trả ngay | Có thể lộ **account enumeration** vì thiếu chi phí KDF | Thông báo lỗi chung, rate limit, cân nhắc dummy verification theo ngân sách và kiểm thử thực |
| So byte bằng vòng lặp dừng sớm | Có thể lộ thông tin về **nội dung so sánh** nếu đầu vào có thể kiểm soát và đo đủ tốt | Dùng verifier của bcrypt/Argon2id hoặc `compare_digest` khi tự dẫn xuất |
| Hash legacy có cost thấp hơn hash mới | Timing khác nhau theo **chính sách/niên đại hash** | Đánh giá rủi ro, rehash sau xác minh hợp lệ, không tự suy ra chỉ từ compare |
| Cấp session trước MFA | **Bypass quy trình xác thực**, không chỉ là timing | Tách kết quả verify mật khẩu khỏi quyết định cấp phiên đầy đủ |

### Hướng cải tiến

Ứng dụng cần phân luồng theo thuật toán đã lưu, xác minh bằng verifier tương ứng, áp dụng xử lý lỗi và giới hạn lưu lượng thống nhất, rồi **chỉ** chuyển sang bước MFA/risk/session khi mật khẩu hợp lệ. Với hash cũ, có thể chuyển sang Argon2id bằng cách **rehash mật khẩu vừa xác minh đúng với salt mới**, cập nhật bản ghi có điều kiện và không ghi đè lần đổi mật khẩu đồng thời.

Không chỉ sửa vòng lặp so byte rồi tuyên bố đã khắc phục mọi timing leak. Cần đánh giá **cả hai kênh**: so sánh nội dung bí mật và khác biệt đường đi trong hệ thống xác thực. Đồng thời, phải kiểm soát chi phí Argon2id/scrypt nếu bổ sung dummy verify hoặc tăng cost.

## 14. Checklist và câu hỏi tự kiểm tra

### Checklist triển khai

- [ ] Đã nhận diện chỗ nào có **so sánh byte bí mật hoặc giá trị xác thực**, và tránh vòng lặp return sớm theo byte đầu tiên khác?
- [ ] Đã dùng **API verifier chuyên dụng** cho Argon2id/bcrypt hoặc `compare_digest` đúng cách khi tự dùng PBKDF2/scrypt?
- [ ] Đã hiểu phạm vi của constant-time: **so sánh nội dung** chứ không phải toàn bộ xử lý HTTP tuyệt đối không đổi thời gian?
- [ ] Mỗi bản ghi KDF có salt riêng, metadata thuật toán/phiên bản/cost và được verify bằng **salt đã lưu**, không tạo hash mới rồi so chuỗi?
- [ ] Đã validate định dạng, độ dài, giới hạn `iterations/memory_cost/dkLen` trước khi chạy KDF để tránh DoS?
- [ ] Đã đánh giá sự khác biệt tài khoản tồn tại/không tồn tại, thông báo lỗi và khả năng **account enumeration**?
- [ ] Nếu dùng dummy hash, đã đo CPU/RAM, trần xác minh đồng thời và chính sách rate limit?
- [ ] Không có đường lỗi parse/KDF trả về xác minh thành công, không có bước cấp phiên bỏ qua MFA/trạng thái tài khoản?
- [ ] KDF/cost cũ được xác minh đúng trước khi rehash từ mật khẩu hợp lệ với **salt mới**, có cập nhật an toàn?
- [ ] Không đưa mật khẩu, MAC, token hoặc derived key vào log/trace trong quá trình đo và xử lý lỗi?

### Câu hỏi tự kiểm tra

1. Tại sao vòng lặp so sánh hai byte array có `return False` tại byte khác đầu tiên có thể tạo kênh kề thời gian?
2. Vì sao vấn đề này thường trực tiếp hơn khi so **MAC/token do client gửi** so với so đầu ra **password KDF**?
3. Có thể nói một hàm Python tự viết dùng XOR toàn bộ byte là “được chứng minh constant-time” không? Vì sao?
4. `hmac.compare_digest()` bảo vệ khía cạnh nào? Những yếu tố gì vẫn có thể tạo khác biệt thời gian ở cấp HTTP?
5. Nếu `hash(candidate)` tạo salt mới mỗi lần, vì sao so chuỗi đó với `stored_hash` thường thất bại?
6. Early return với input sai cú pháp hoặc `iterations` quá lớn có luôn là lỗ hổng không? Khi nào nó là kiểm soát bắt buộc?
7. Việc trả lỗi nhanh khi username không tồn tại có thể tiết lộ thông tin gì? Dummy hash giúp được đến đâu và có rủi ro nào?
8. Vì sao không thể dùng `sleep` cố định hoặc tăng cost KDF để thay cho việc dùng verifier đúng?
9. Sau khi mật khẩu đúng, tại sao vẫn phải kiểm tra MFA, trạng thái tài khoản, khả năng cấp phiên và rủi ro?
10. Nếu phát hiện hash lỗi thời, quy trình rehash nào giữ được khả năng xác minh và không cần lưu plaintext?

**Ghi nhớ:** early exit là một kỹ thuật lập trình bình thường, nhưng **thoát sớm theo byte khác đầu tiên khi so giá trị xác thực** có thể tạo kênh kề thời gian, còn **thoát sớm theo trạng thái tài khoản** có thể gây account enumeration. Hãy ưu tiên `verify()`/`checkpw()` của thư viện password KDF, dùng `compare_digest()` khi phải tự so các byte dẫn xuất, kiểm soát schema và tài nguyên trước KDF, và đánh giá **toàn bộ luồng đăng nhập** trước khi tuyên bố an toàn. Constant-time comparison không thay thế salt riêng, KDF có cost phù hợp, mật khẩu duy nhất, MFA/passkey hay quản lý phiên.
