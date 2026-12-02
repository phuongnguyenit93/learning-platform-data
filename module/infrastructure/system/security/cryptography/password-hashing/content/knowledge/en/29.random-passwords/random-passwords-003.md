# Entropy source: chọn nguồn ngẫu nhiên an toàn để sinh mật khẩu

Khi ứng dụng hoặc password manager tạo mật khẩu mới cho người dùng, câu hỏi quan trọng không chỉ là “chuỗi này dài bao nhiêu?” mà còn là **“các lựa chọn ký tự hoặc từ được tạo ra từ nguồn nào, và đối thủ có dự đoán được chúng không?”** Một mật khẩu dài 24 ký tự vẫn có thể yếu nếu được xây từ một seed cố định, đồng hồ hệ thống hay bộ sinh số ngẫu nhiên phục vụ mô phỏng.

Trong bảo mật, **entropy source** là nguồn dữ liệu khó dự đoán được hệ thống thu thập, xử lý và dùng để khởi tạo hoặc làm mới trạng thái của **bộ sinh số ngẫu nhiên mật mã** (*cryptographically secure pseudorandom number generator* — CSPRNG). Ứng dụng thông thường không cần tự thu thập nhiễu phần cứng: nó nên gọi **API tạo byte ngẫu nhiên an toàn của hệ điều hành hoặc nền tảng**, vốn quản lý nguồn entropy và trạng thái nội bộ.

Bài học này thuộc chương **Mật khẩu ngẫu nhiên**, trong phạm vi bảo vệ mật khẩu khi đăng ký, lưu và xác minh. Chúng ta sẽ phân biệt entropy với độ dài chuỗi, chọn API an toàn, tránh lệch phân phối, xây mật khẩu và passphrase ngẫu nhiên, đánh giá đặc thù máy ảo/container, kiểm thử đúng cách và kết nối với **Argon2id, bcrypt, scrypt, PBKDF2** khi lưu password verifier.

## 1. Mô hình đe dọa: đối thủ biết gì về bộ sinh?

Một mật khẩu được sinh tự động cần chống lại người có thể biết **thuật toán tạo mật khẩu**, bảng ký tự và thời điểm người dùng đăng ký, nhưng **không được biết trạng thái bí mật của CSPRNG**.

Hãy xét bốn tình huống:

| Cách sinh | Ví dụ | Rủi ro |
| --- | --- | --- |
| Lấy timestamp làm seed | `seed = current_time` rồi gọi PRNG thường | Có thể thử các seed quanh thời điểm đăng ký |
| Dùng generator dành cho mô phỏng | `random.choice(alphabet)` trong Python | Thuật toán không được thiết kế để chống dự đoán |
| Dùng nguồn ngẫu nhiên mật mã của OS | Python `secrets`, OS CSPRNG | Phù hợp để sinh bí mật nếu hệ điều hành và runtime hoạt động an toàn |
| Dùng CSPRNG nhưng để lộ kết quả | Ghi mật khẩu sinh ra vào log hoặc URL | Mật khẩu có thể bị đánh cắp dù được sinh rất tốt |

**Nguyên tắc Kerckhoffs:** không dựa vào việc giấu thuật toán hoặc bảng ký tự. Ngay cả khi đối thủ biết thuật toán, những byte ngẫu nhiên bí mật dùng làm nguồn tạo mật khẩu vẫn phải khiến việc dự đoán mật khẩu không khả thi.

Điều này là **mô hình an toàn**, không phải bảo đảm chống mọi tấn công: mã độc, trình duyệt bị kiểm soát, clipboard bị đọc hoặc một password manager bị xâm nhập có thể làm lộ kết quả mà không cần dự đoán bộ sinh.

## 2. Phân biệt entropy source, seed, CSPRNG và mật khẩu đầu ra

Các từ sau thường bị dùng lẫn nhau:

| Thuật ngữ | Định nghĩa thực dụng | Điều cần ghi nhớ |
| --- | --- | --- |
| **Nguồn entropy** | Những hiện tượng có thành phần khó dự đoán, được OS/hệ thống chuyên dụng thu thập | Không phải mỗi sự kiện đều đem lại số bit entropy bằng kích thước dữ liệu |
| **Entropy estimate** | Ước lượng lượng bất định trong dữ liệu nguồn theo mô hình và phép kiểm tra | Không thể suy đơn giản từ “bao nhiêu byte đã thu thập” |
| **Seed material** | Dữ liệu dùng để khởi tạo trạng thái bộ sinh mật mã | Phải đủ bất định và được xử lý an toàn |
| **CSPRNG/DRBG** | Bộ sinh mở rộng trạng thái bí mật thành nhiều byte khó dự đoán | Đầu ra có thể là pseudorandom, nhưng vẫn thích hợp cho bí mật khi đúng thiết kế |
| **Reseed** | Làm mới trạng thái bộ sinh bằng entropy được hệ thống quản lý | Giúp duy trì an toàn dài hạn theo thiết kế |
| **Mật khẩu đầu ra** | Chuỗi được sinh từ byte ngẫu nhiên bằng ánh xạ có kiểm soát | Chất lượng còn phụ thuộc phân phối, độ dài và cách lưu/truyền |

```mermaid
flowchart TD
    A[Nguồn nhiễu và cơ chế ngẫu nhiên của nền tảng] --> B[Thu thập, đánh giá và trộn entropy]
    B --> C[OS CSPRNG / DRBG có trạng thái bí mật]
    C --> D[API byte ngẫu nhiên an toàn]
    D --> E[Lấy mẫu ký tự hoặc từ không thiên lệch]
    E --> F[Mật khẩu/passphrase ngẫu nhiên]
    F --> G[Đặt mật khẩu trong password manager hoặc luồng đăng ký]
    G --> H[Password hashing với salt riêng, ví dụ Argon2id]
    H --> I[(Lưu verifier, không lưu mật khẩu bản rõ)]
```

**CSPRNG không “sáng tạo” entropy vô hạn từ một seed yếu.** Nếu toàn bộ trạng thái ban đầu có thể đoán được, việc tạo ra hàng triệu ký tự trông hỗn loạn không làm bí mật trở nên an toàn. Ở chiều ngược lại, không cần thu một byte entropy phần cứng cho mỗi byte đầu ra: bộ sinh mật mã có thể mở rộng một trạng thái được khởi tạo an toàn thành lượng đầu ra lớn theo giới hạn thiết kế.

### Ngẫu nhiên thống kê khác với khó dự đoán về mật mã

Một chuỗi có tần suất ký tự gần đều hoặc vượt qua nhiều bài kiểm thử thống kê **không chứng minh** nó được tạo bởi CSPRNG. Một PRNG có seed công khai cũng có thể cho biểu đồ rất “đẹp” nhưng vẫn có thể tái tạo toàn bộ chuỗi.

Vì vậy, chọn **API và kiến trúc đáng tin** quan trọng hơn việc tạo một histogram rồi kết luận bộ sinh an toàn.

## 3. Hệ điều hành thường lấy entropy từ đâu?

Những hệ điều hành hiện đại có thể sử dụng nhiều loại tín hiệu được nền tảng đánh giá và kết hợp, ví dụ:

- Nhiễu và dao động thời gian có thành phần khó dự đoán, được lấy mẫu qua các cơ chế được thiết kế cho mục đích này.
- Sự kiện thiết bị, bộ đếm, ngắt và thay đổi thời gian ở những môi trường cho phép; **không mặc định** mọi sự kiện đều chứa entropy đáng kể.
- Nguồn ngẫu nhiên phần cứng hoặc CPU khi hệ điều hành chọn tin cậy và kiểm tra.
- Entropy được duy trì, trộn và làm mới qua các giai đoạn hoạt động của hệ thống.

Chi tiết khác nhau giữa Linux, Windows, macOS, hệ nhúng và các phiên bản hệ điều hành. Một ứng dụng web **không nên tự gom thời gian gõ phím hoặc jitter mạng rồi coi đó là entropy mạnh**; làm vậy vừa dễ đánh giá sai, vừa có thể thu thập dữ liệu người dùng không cần thiết.

### Mọi nguồn “trông ngẫu nhiên” đều dùng được chứ?

Không. Các ví dụ nên tránh làm nguồn mật mã độc lập:

| Nguồn | Vì sao không đủ |
| --- | --- |
| Đồng hồ hiện tại | Thời điểm có thể quan sát hoặc suy đoán trong một khoảng hẹp |
| PID/process ID | Có thể có không gian nhỏ, quan sát được hoặc tái diễn |
| UUID dựa trên thông tin thời gian | Không bảo đảm mật khẩu khó dự đoán chỉ từ cách định dạng |
| Địa chỉ IP, MAC hoặc hostname | Chủ yếu là dữ liệu định danh, thường đoán được |
| `Math.random()` | Không được thiết kế để sinh bí mật |
| Python `random.Random` | Dành cho mô phỏng và ứng dụng thống kê, không phải bảo mật |
| “Trộn vài thứ dễ đoán rồi hash SHA-256” | Hash không thể tạo ra entropy bí mật đã thiếu trong dữ liệu đầu vào |
| Đọc trực tiếp số từ một thiết bị phần cứng không rõ trạng thái | Có thể có lỗi nguồn, bias hoặc phụ thuộc driver/hệ điều hành |

**Hash một seed yếu không làm seed thành mạnh.** Nếu đối thủ chỉ phải thử một triệu timestamp khả dĩ, họ có thể hash một triệu timestamp ấy; đầu ra dài 256 bit không có nghĩa có 256 bit bất định thực tế.

## 4. API nên dùng: để nền tảng quản lý entropy

Trong phần lớn sản phẩm, quy tắc triển khai là **dùng API mật mã của hệ điều hành hoặc runtime**, không tự xây entropy collector/PRNG.

| Môi trường | API thường dùng | Không nên thay bằng |
| --- | --- | --- |
| Python | `secrets.choice`, `secrets.randbelow`, `secrets.token_bytes` | `random.choice`, `random.randint` có seed thông thường |
| JavaScript trong trình duyệt | Web Crypto `crypto.getRandomValues` | `Math.random` |
| JavaScript trên Node.js | `node:crypto.randomBytes`, `randomInt` hoặc API Web Crypto phù hợp | Một PRNG tự viết với `Date.now()` |
| Java | `java.security.SecureRandom` với provider phù hợp | `java.util.Random` |
| .NET | `RandomNumberGenerator` | `System.Random` dùng một mình |
| Go | `crypto/rand` | `math/rand` cho mục đích sinh mật khẩu |
| Rust | Một CSPRNG đã được kiểm chứng, lấy entropy từ nguồn OS qua thư viện phù hợp | Seed hằng hoặc PRNG mô phỏng dùng cho production |

Các API trên cần được dùng **đúng phiên bản, đúng môi trường và không bị thay thế bởi mock/test hook khi triển khai**. Đối với hệ nhúng, thiết bị mới khởi động hoặc ứng dụng có yêu cầu tuân thủ đặc biệt, cần kiểm tra tài liệu nền tảng và cơ chế tự kiểm tra nguồn ngẫu nhiên.

### Linux `getrandom`, Windows và môi trường di động

Trên các nền tảng hiện đại, runtime thường tự gọi API hệ điều hành phù hợp và xử lý việc khởi tạo trạng thái ngẫu nhiên. Không cần tự đọc một file nguồn entropy, chọn thủ công phần cứng ngẫu nhiên hay thêm seed bằng timestamp. Nếu API ngẫu nhiên an toàn **chưa sẵn sàng hoặc báo lỗi**, không được âm thầm chuyển sang một nguồn không an toàn để tiếp tục tạo mật khẩu.

Trong ứng dụng quản lý mật khẩu, cách **fail closed** khi CSPRNG không hoạt động thường an toàn hơn việc tạo một mật khẩu có thể dự đoán. Đội vận hành cần phát hiện sự cố hạ tầng; giao diện có thể thông báo “Hiện chưa thể tạo mật khẩu an toàn, vui lòng thử lại”, không tiết lộ dữ liệu nội bộ.

## 5. Công thức entropy cho mật khẩu sinh đều

Giả sử mỗi ký tự được chọn **độc lập, đồng xác suất** từ một bảng ký tự có `A` phần tử, và mật khẩu có độ dài `L`. Khi đó số chuỗi có thể sinh là:

\[
N=A^L.
\]

Entropy lý tưởng theo số bit cho phép đoán đều là:

\[
H=\log_2(N)=L\log_2(A).
\]

Ví dụ:

| Cấu hình sinh độc lập và đồng đều | Số lựa chọn | Entropy lý tưởng xấp xỉ |
| --- | ---: | ---: |
| 12 chữ số, bảng 10 ký tự | `10^12` | **39,9 bit** |
| 16 ký tự, bảng 62 ký tự chữ và số | `62^16` | **95,3 bit** |
| 20 ký tự, bảng 64 ký tự | `64^20` | **120 bit** |
| 24 ký tự, bảng 64 ký tự | `64^24` | **144 bit** |
| 6 từ chọn đều từ danh sách 7.776 từ | `7776^6` | **77,5 bit** |

Các số này chỉ hợp lệ khi **cách chọn thực sự đều và độc lập**, danh sách không chứa giá trị trùng gây đổi phân phối và không có nguồn seed yếu. Đây **không phải ước lượng entropy cho mật khẩu tự nghĩ ra** của con người.

### Mật khẩu rất dài nhưng seed dự đoán được

Một bộ sinh tạo 30 ký tự từ bảng 64 ký tự có không gian chuỗi lý tưởng `64^30`, tức 180 bit. Nhưng nếu nó dùng một seed chỉ có 20 bit bất định và mọi đầu ra là hàm xác định của seed đó, **số khả năng đầu ra do seed tạo không vượt quá `2^20`** theo mô hình ấy. Đối thủ có thể thử seed thay vì thử mọi chuỗi 30 ký tự.

Đây là khác biệt giữa **độ dài/không gian biểu diễn đầu ra** và **entropy của nguồn tạo ra đầu ra**.

## 6. Shannon entropy, min-entropy và khả năng đoán

Khi phân phối không đều, công thức `L × log2(A)` không còn phản ánh đầy đủ mức khó đoán.

**Shannon entropy** mô tả mức bất định trung bình của biến ngẫu nhiên `X`:

\[
H(X)=-\sum_x p(x)\log_2 p(x).
\]

**Min-entropy** tập trung vào khả năng của giá trị dễ xảy ra nhất:

\[
H_{\infty}(X)=-\log_2\left(\max_x p(x)\right).
\]

Ví dụ, bộ sinh chọn `A` với xác suất 50%, còn 9 chữ cái khác chia nhau 50%. Bảng chữ cái có 10 ký tự nhưng **ký tự `A` quá dễ đoán**. Min-entropy của một lần chọn là `-\log_2(0,5)=1` bit, thay vì `\log_2(10)≈3,32` bit theo giả định đồng đều.

Không nên suy rằng 20 ký tự độc lập từ bảng 10 luôn có 66,4 bit entropy. Nếu cơ chế chọn thiên lệch, độ khó đoán giảm.

### Bất định của mật khẩu do người dùng nghĩ ra

Mật khẩu do con người chọn thường không tuân theo phân phối đều. Các mẫu ngôn ngữ, tên riêng, ngày tháng, mật khẩu tái sử dụng và các biến đổi như thêm `2026!` khiến nhiều ứng viên có xác suất cao hơn số chuỗi lý thuyết.

Đối với mật khẩu **do con người chọn**, chỉ biết chiều dài và bảng ký tự không đủ để tính entropy thực tế. Một password manager dùng CSPRNG để **sinh mật khẩu ngẫu nhiên và riêng biệt cho từng dịch vụ** thường loại bỏ được nhiều cấu trúc dễ đoán ấy.

## 7. Tránh modulo bias khi ánh xạ byte sang ký tự

Ngay cả khi đầu vào là byte đều từ CSPRNG, **ánh xạ sai** có thể làm ký tự đầu ra không còn đồng xác suất.

Ví dụ, một byte có 256 khả năng (`0..255`). Nếu chọn ký tự từ bảng 10 phần tử bằng:

```text
index = random_byte % 10
```

thì 256 không chia hết cho 10. Sáu giá trị index đầu nhận **26** byte đầu vào mỗi giá trị, bốn giá trị sau nhận **25** byte đầu vào mỗi giá trị. Sai lệch nhỏ ở ví dụ này nhưng là **lỗi phân phối có hệ thống**.

### Rejection sampling

Cách tổng quát là chỉ dùng những giá trị byte trong một miền có kích thước **chia hết cho số ký tự**:

\[
B=\left\lfloor \frac{256}{A}\right\rfloor \times A.
\]

Nếu `A=10`, có `B=250`. Chấp nhận byte trong `0..249` và từ chối `250..255`; sau đó `byte % 10` cho phân phối đều. Nếu `A=64`, 256 chia hết cho 64, nên có thể dùng mọi byte mà không gây modulo bias.

**Không tự triển khai rejection sampling nếu thư viện đã có `secrets.randbelow(A)` hoặc `crypto.randomInt(A)`.** Các API chuyên dụng thường giúp tránh lỗi ánh xạ và trường hợp giới hạn đầu vào. Khi buộc phải triển khai, cần kiểm tra cẩn thận bảng ký tự, các byte bị loại, giới hạn tài nguyên và tính nhất quán.

## 8. Python: sinh mật khẩu từ CSPRNG bằng `secrets`

Python `secrets` cung cấp lựa chọn phù hợp cho token và mật khẩu. Ví dụ sau sinh mật khẩu từ bảng **64 ký tự**, mỗi ký tự được chọn bằng `secrets.choice`:

```python
import math
import secrets

ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789-_"
)


def generate_password(length: int = 20) -> str:
    if not isinstance(length, int) or isinstance(length, bool):
        raise TypeError("Length must be an integer")
    if not 12 <= length <= 128:
        raise ValueError("Length is outside the supported range")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def ideal_entropy_bits(length: int, alphabet_size: int) -> float:
    if length < 0 or alphabet_size < 2:
        raise ValueError("Invalid entropy parameters")
    return length * math.log2(alphabet_size)


assert len(ALPHABET) == 64
assert ideal_entropy_bits(20, len(ALPHABET)) == 120

password = generate_password(20)
assert len(password) == 20
assert all(char in ALPHABET for char in password)

# Không print, log, ghi analytics hoặc gửi password ra ngoài.
```

Với giả định `secrets.choice` chọn đều và độc lập từ bảng 64 ký tự, chuỗi 20 ký tự có **120 bit entropy lý tưởng**. Trong sản phẩm thật, cần xác nhận bảng ký tự **được dịch vụ đích chấp nhận**; một số hệ thống có giới hạn ký tự hoặc độ dài không phù hợp.

**Không dùng `random.seed()` để “tạo độ ngẫu nhiên ổn định” cho mật khẩu.** Đầu ra mật khẩu không nên tái tạo từ seed dễ biết. Đối với unit test, có thể kiểm tra độ dài, bảng ký tự và logic một cách riêng biệt mà không thay `secrets` bằng PRNG không an toàn trong build production.

### Chọn ký tự theo nhóm mà không làm thiên lệch

Một số dịch vụ bắt buộc có chữ hoa, chữ thường và số. Có thể:

1. Tạo toàn chuỗi bằng CSPRNG trên bảng ký tự được chấp nhận.
2. Kiểm tra điều kiện thành phần ký tự.
3. **Nếu chưa thỏa, bỏ chuỗi đó và tạo lại** với số lượt thử hữu hạn và cách báo lỗi rõ ràng.

Đây là **rejection sampling trên không gian mật khẩu**: nếu mỗi chuỗi ban đầu được chọn đều, phân phối trên những chuỗi được chấp nhận cũng đồng đều. Tuy nhiên số chuỗi hợp lệ có thể **ít hơn `A^L`**, nên entropy chính xác của tập hợp đã lọc phải dựa trên **số chuỗi thỏa điều kiện**, không giữ nguyên công thức ban đầu một cách máy móc.

Không “đảm bảo có số” bằng cách chèn một ký tự cố định vào vị trí cuối, hoặc dùng vị trí đầu tiên cố định cho chữ hoa. Những cách đó làm giảm số vị trí có thể xảy ra và tạo mẫu dễ đoán.

## 9. Python: generator có ràng buộc chính sách nhưng vẫn ngẫu nhiên

Ví dụ chỉ minh họa cách lọc chuỗi; không khuyến khích bắt buộc các nhóm ký tự nếu điều đó làm giảm khả năng sử dụng password manager hoặc dẫn đến quy tắc có thể dự đoán.

```python
import secrets

UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
DIGITS = "0123456789"
SYMBOLS = "-_"
POLICY_ALPHABET = UPPER + LOWER + DIGITS + SYMBOLS


def meets_policy(password: str) -> bool:
    return (
        any(c in UPPER for c in password)
        and any(c in LOWER for c in password)
        and any(c in DIGITS for c in password)
    )


def generate_with_policy(length: int = 20) -> str:
    if not 12 <= length <= 128:
        raise ValueError("Unsupported password length")

    for _ in range(1000):
        candidate = "".join(
            secrets.choice(POLICY_ALPHABET) for _ in range(length)
        )
        if meets_policy(candidate):
            return candidate

    # Không chuyển sang bộ sinh kém an toàn khi lọc thất bại.
    raise RuntimeError("Cannot satisfy password policy")


result = generate_with_policy()
assert meets_policy(result)
assert len(result) == 20
```

Đoạn code **không cố định vị trí ký tự đặc biệt hoặc chữ số**. Mọi chuỗi thoả điều kiện từ bảng ký tự cơ sở đều có cùng xác suất trong những ứng viên được chấp nhận. Nhưng nếu sản phẩm có quy tắc phức tạp, lượng chuỗi hợp lệ và xác suất thành công phải được phân tích riêng; không chọn ngưỡng thử lại tùy ý rồi tạo vòng lặp không giới hạn.

**Ưu tiên chính sách cho phép mật khẩu dài, dán từ password manager và kiểm tra blocklist mật khẩu bị lộ**, hơn là yêu cầu thành phần ký tự quá rườm rà. Một mật khẩu ngẫu nhiên được sinh đúng cách vẫn phải là **duy nhất cho từng dịch vụ**.

## 10. JavaScript: Web Crypto thay vì `Math.random()`

Trong trình duyệt có Web Crypto, có thể dùng `crypto.getRandomValues` để lấy byte ngẫu nhiên. Ví dụ sau dùng rejection sampling để tránh modulo bias khi bảng ký tự không chia đều 256:

```javascript
const alphabet =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZ" +
  "abcdefghijklmnopqrstuvwxyz" +
  "0123456789-_";

function generateRandomPassword(length = 20) {
  if (!Number.isInteger(length) || length < 12 || length > 128) {
    throw new RangeError("Unsupported length");
  }
  if (alphabet.length < 2 || alphabet.length > 256) {
    throw new Error("Alphabet must contain 2..256 characters");
  }
  if (new Set(alphabet).size !== alphabet.length) {
    throw new Error("Alphabet contains duplicates");
  }

  const maxExclusive =
    Math.floor(256 / alphabet.length) * alphabet.length;
  let output = "";

  while (output.length < length) {
    const batch = new Uint8Array(64);
    crypto.getRandomValues(batch);
    for (const value of batch) {
      if (value >= maxExclusive) continue;
      output += alphabet[value % alphabet.length];
      if (output.length === length) break;
    }
  }

  return output;
}

const password = generateRandomPassword(20);
if (password.length !== 20) {
  throw new Error("Generation failed");
}
// Không gửi password tới analytics, console hoặc telemetry.
```

Ở bảng 64 ký tự trên, `maxExclusive=256` nên byte không bị từ chối; code vẫn phù hợp cho những bảng ASCII có kích thước khác trong giới hạn. Với bảng Unicode gồm emoji hoặc ký tự nhiều code unit, `alphabet[index]` không còn là cách chọn ký tự Unicode độc lập phù hợp; hãy lưu **mảng các phần tử cho phép** và chọn index bằng API an toàn.

**Về quyền tin cậy:** mật khẩu sinh tại client giúp tránh việc server cần tự tạo và truyền mật khẩu đó, nhưng JavaScript trên trang vẫn có thể bị mã độc, tiện ích trình duyệt hoặc script bên thứ ba quan sát. Bảo vệ nguồn script, CSP, dependency, analytics và quyền truy cập dữ liệu. **Backend vẫn chịu trách nhiệm kiểm tra chính sách và hash mật khẩu khi nhận đăng ký qua TLS**, không tin client tự tuyên bố “mật khẩu đã đủ mạnh”.

Nếu môi trường không có API mật mã an toàn, hãy báo lỗi; **không tự fallback sang `Math.random()`**.

## 11. Passphrase ngẫu nhiên: chọn từ trong wordlist

Một passphrase có thể dễ nhập và dễ ghi nhớ hơn chuỗi ký tự ngẫu nhiên, nếu **các từ được chọn độc lập và đồng đều từ một danh sách phù hợp**. Điều quan trọng không phải “6 từ nghe có vẻ ngẫu nhiên”, mà là **danh sách có bao nhiêu mục và mỗi mục được chọn thế nào**.

Giả sử có một wordlist **7.776 từ phân biệt**, mỗi từ được chọn đều bằng CSPRNG. Mỗi từ cung cấp:

\[
\log_2(7776)\approx 12{,}92\ \text{bit}.
\]

Sáu từ độc lập tương ứng:

\[
6\log_2(7776)\approx 77{,}55\ \text{bit}.
\]

Đây là số **lý tưởng theo quy trình sinh**, không áp dụng cho sáu từ do người dùng tự nghĩ ra theo câu có nghĩa, lời bài hát, tên phim hay cụm phổ biến. Một danh sách có từ trùng, phân phối chọn thiên lệch hoặc bộ sinh seed yếu sẽ làm giảm entropy thực.

### Python: chọn từ không thiên lệch bằng `secrets.randbelow`

```python
import secrets
from collections.abc import Sequence


def generate_passphrase(
    words: Sequence[str],
    word_count: int = 6,
) -> str:
    # Ví dụ yêu cầu đúng một danh sách 7.776 từ phân biệt
    # đã được tải và kiểm tra từ nguồn được phê duyệt.
    if len(words) != 7776 or len(set(words)) != 7776:
        raise ValueError("Expected 7,776 distinct words")
    if not 4 <= word_count <= 12:
        raise ValueError("Unsupported word count")
    if any(not word or " " in word for word in words):
        raise ValueError("Unexpected wordlist item")

    chosen = [
        words[secrets.randbelow(len(words))]
        for _ in range(word_count)
    ]
    return " ".join(chosen)


# Nạp wordlist tin cậy ở tầng ứng dụng; không dùng
# danh sách chỉ vài từ mẫu để tạo passphrase production.
```

Trong phạm vi bài học, **không cung cấp một wordlist thật**; hàm chỉ minh họa cách chọn độc lập từ danh sách đã được xác thực. Khi dùng trong sản phẩm, cần kiểm tra tính phân biệt, nguồn, encoding Unicode và độ dài của từng từ. Đừng tự lấy “6 từ đầu tiên đọc thấy trong văn bản” làm wordlist ngẫu nhiên.

**Dấu cách hoặc dấu nối** là định dạng hiển thị. Nếu passphrase có Unicode, chính sách ứng dụng phải xác định rõ cách chuyển thành byte (ví dụ UTF-8 nguyên bản hoặc NFC rồi UTF-8) và áp dụng nhất quán khi đăng ký/xác minh. Không tự loại dấu, trim hoặc thay khoảng trắng sau khi đã lưu verifier.

## 12. Dùng xúc xắc vật lý và thiết bị phần cứng có cần thiết không?

Trong mô hình không tin cậy máy tính sinh mật khẩu, người dùng có thể sử dụng **xúc xắc vật lý thật sự ngẫu nhiên** và bảng từ có quy tắc chọn rõ ràng. Ví dụ một wordlist 7.776 mục có thể được ánh xạ tới kết quả của năm xúc xắc sáu mặt:

\[
6^5=7776.
\]

Điều kiện là xúc xắc được tung **độc lập, đủ công bằng**, bảng từ không trùng và không bỏ qua/đổi kết quả theo ý thích. Xúc xắc có bias, lối chọn từ “nghe hay hơn” hoặc bản ghi kết quả bị người khác nhìn thấy đều ảnh hưởng bảo mật thực tế.

**Không bắt buộc người dùng phải tự tung xúc xắc** để có mật khẩu tốt. Một password manager đáng tin cậy dùng OS CSPRNG là giải pháp phổ biến và thuận tiện. Phương pháp vật lý là một lựa chọn đặc biệt khi đánh giá mô hình đe dọa phù hợp, không phải bằng chứng CSPRNG mặc định của hệ điều hành “không ngẫu nhiên”.

## 13. Máy ảo, container, snapshot và thời điểm khởi động

Ứng dụng thường được chạy trong cloud, container hoặc VM được tạo nhanh. Đây là nơi phải hiểu **trạng thái bí mật của bộ sinh** không thể bị sao chép tùy tiện.

### Những rủi ro cần xét

- **Khởi động sớm:** thiết bị nhúng hoặc hệ điều hành cũ có thể chưa khởi tạo nguồn ngẫu nhiên đầy đủ. Dùng API OS có cơ chế chờ/báo lỗi phù hợp, không tự fallback sang timestamp.
- **Clone/snapshot VM:** nếu sao chép toàn bộ trạng thái CSPRNG hoặc bộ sinh tự viết mà không có cơ chế reseed phù hợp, nhiều bản sao có thể tạo đầu ra trùng/dự đoán. Cần tuân thủ hướng dẫn hypervisor/OS và kiểm thử quy trình snapshot/restore.
- **Container:** container thường dùng kernel của host, nhưng trạng thái runtime, cấu hình và việc dùng seed cố định trong ứng dụng vẫn có thể gây lỗi. Container hóa **không tự thêm entropy mới**, cũng không mặc định làm OS CSPRNG mất an toàn.
- **Fork và multi-process:** tự xây PRNG trong bộ nhớ rồi fork có thể khiến tiến trình con cùng trạng thái. Sử dụng API OS/runtime có cơ chế phù hợp thay vì lưu seed/stream tự quản lý không được reseed.
- **Kết nối thiết bị RNG/hardware:** phần cứng có thể lỗi hoặc bị cấu hình sai; hệ điều hành có thể trộn nhiều nguồn và áp dụng health checks tùy nền tảng.
- **Môi trường thử nghiệm:** CI có thể dùng seed cố định cho test; không để cách khởi tạo này đi vào image hoặc cấu hình production.

Không thể kết luận “máy ảo luôn sinh mật khẩu trùng nhau” hoặc “container luôn có entropy tốt”. Đánh giá phải dựa trên **OS, runtime, phiên bản, cách clone và nguồn ngẫu nhiên cụ thể**.

### Có nên tự thêm seed vào CSPRNG sau mỗi request?

Thông thường **không**. Runtime hiện đại đã quản lý việc khởi tạo và làm mới trạng thái qua OS. Việc tự chèn timestamp hoặc dữ liệu người dùng vào generator tùy tiện có thể không cải thiện an toàn và gây sai lệch về cơ chế. Nếu cần đánh giá tuân thủ DRBG, reseed hoặc HSM chuyên dụng, làm theo tài liệu nền tảng và quy trình kiểm định của tổ chức.

## 14. Kiểm thử nguồn ngẫu nhiên: kiểm điều gì và không chứng minh điều gì?

Kiểm thử bộ sinh mật khẩu có hai cấp:

| Cấp kiểm tra | Điều có thể kiểm chứng | Điều không thể chứng minh chỉ bằng test này |
| --- | --- | --- |
| **Unit test logic** | Đúng độ dài, bảng ký tự, chính sách, xử lý lỗi, rejection sampling | Nguồn entropy của OS đủ mạnh hay không |
| **Integration test API** | Dùng `secrets` hoặc Web Crypto đúng cách, không dùng fallback yếu | Không có mã độc hoặc lỗi của toàn bộ nền tảng |
| **Test phân phối** | Phát hiện bias lớn hay lỗi ánh xạ ký tự | Khả năng chống dự đoán của CSPRNG |
| **Test môi trường** | Khởi động sau clone, API báo lỗi đúng, không sử dụng seed cố định | Bảo đảm tuyệt đối không trùng chuỗi trên toàn thế giới |
| **Review luồng dữ liệu** | Không log, không gửi analytics, không lưu plaintext trái phép | Không thể có rò rỉ qua mọi lớp khác trong tương lai |

**Lặp lại kết quả là lỗi đáng chú ý nhưng không tự động chứng minh bộ sinh yếu.** Với mẫu từ một không gian hữu hạn, xác suất trùng không bằng 0. Ngược lại, việc không nhìn thấy một chuỗi trùng trong một triệu mẫu **không chứng minh bộ sinh khó dự đoán**.

### Không đo “entropy production” bằng cách đếm ký tự khác nhau

Một chuỗi ngẫu nhiên có thể có ký tự lặp. Nếu chương trình cố tránh mọi ký tự trùng để “trông ngẫu nhiên hơn”, nó đang thay đổi phân phối và giảm không gian khả năng. Mật khẩu có hai chữ giống nhau liên tiếp **không tự động yếu** khi hai lần chọn đều độc lập và an toàn.

Một bài test tần suất ký tự có thể phát hiện lỗi modulo bias hoặc việc chọn nhầm bảng ký tự, nhưng không thể thay thế review API CSPRNG và threat model. Đặc biệt, không lưu các mật khẩu sản phẩm đã sinh trong kho metrics chỉ để kiểm tra ngẫu nhiên.

## 15. Mối quan hệ với salt, pepper và password hashing

Nguồn entropy xuất hiện ở nhiều nơi trong hệ thống xác thực, nhưng **các bí mật có vai trò khác nhau**:

| Dữ liệu | Cách tạo/nguồn | Bí mật không? | Nơi sử dụng |
| --- | --- | --- | --- |
| **Mật khẩu ngẫu nhiên** | CSPRNG + chọn ký tự/từ đồng đều | **Có** | Người dùng hoặc password manager; đưa vào KDF khi đăng ký |
| **Salt mật khẩu** | CSPRNG, thường tối thiểu 16 byte ngẫu nhiên theo chính sách | **Không cần giữ bí mật** | Lưu cạnh verifier, giúp chống tái sử dụng hash/tiền tính |
| **Pepper** (nếu dùng) | Khóa bí mật được sinh/quản lý phù hợp trong secret manager/HSM | **Có, tách khỏi CSDL hash** | Bảo vệ bổ sung có quản lý vòng đời và khả năng rotation |
| **Reset token** | CSPRNG, entropy cao, ngắn hạn | **Có** | Chứng minh quyền sử dụng luồng reset một lần |
| **Password verifier** | Argon2id/bcrypt/scrypt/PBKDF2 trên mật khẩu + salt, tham số cost | Dữ liệu xác thực nhạy cảm | Lưu trong CSDL, dùng `verify` khi đăng nhập |

**Salt ngẫu nhiên không làm mật khẩu yếu trở thành mật khẩu mạnh.** Nếu người dùng chọn `password123`, salt làm các bản ghi hash khác nhau, nhưng đối thủ có dump CSDL vẫn có thể thử ứng viên phổ biến. Nên kiểm tra blocklist mật khẩu đã bị lộ và khuyến khích dùng mật khẩu riêng sinh từ CSPRNG.

**Pepper không phải salt.** Pepper được giữ bí mật ở nơi khác; nếu mất secret manager, không được bỏ pepper để xác minh “tạm”. Cơ chế quản lý pepper có quy trình phân quyền, backup, rotation và ứng phó sự cố riêng.

## 16. Python: kết hợp mật khẩu sinh ngẫu nhiên với Argon2id

Đoạn mã sau minh họa: sinh mật khẩu bằng CSPRNG, hash với **Argon2id** và xác minh bằng API của thư viện. Nó dùng lại `generate_password` ở mục 8, yêu cầu cài đặt thư viện `argon2-cffi` và **không xây tự tạo salt**.

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, chỉ minh họa
    time_cost=3,
    parallelism=1,
)

# Dùng lại generate_password() ở mục 8.
new_password = generate_password(20)
stored_hash = hasher.hash(new_password)

assert stored_hash.startswith("$argon2id$")
assert hasher.verify(stored_hash, new_password)

try:
    hasher.verify(stored_hash, "wrong-password")
except VerifyMismatchError:
    pass
else:
    raise AssertionError("Wrong password unexpectedly verified")

# Ứng dụng chỉ lưu stored_hash trong CSDL; không ghi new_password
# vào log, queue, email hoặc dữ liệu phân tích sản phẩm.
```

Argon2id tự sinh salt khi gọi `hash` và lưu thuật toán/tham số/salt trong chuỗi verifier tự mô tả. Các giá trị chi phí trên là **ví dụ để đo thử**, không phải cấu hình tối ưu hoặc yêu cầu chung. Trong production phải benchmark thời gian verify p50/p95/p99, nhu cầu RAM và tải đồng thời, bảo vệ luồng login bằng rate limiting/MFA.

**Không gửi mật khẩu được sinh qua email bản rõ theo mặc định.** Khi cần thiết lập mật khẩu cho người dùng mới, ưu tiên để họ đặt mật khẩu qua luồng kích hoạt an toàn hoặc password manager, với token ngẫu nhiên giới hạn thời hạn và chỉ dùng một lần. Khi password manager tạo mật khẩu ở client, ứng dụng backend nhận mật khẩu qua TLS và chỉ lưu verifier.

## 17. Cách phân phối, lưu và sử dụng mật khẩu ngẫu nhiên an toàn

Entropy tốt là điều kiện cần, không phải điều kiện đủ. Một mật khẩu 120 bit được sinh đúng cách nhưng bị copy vào log hoặc lưu trong ghi chú công khai sẽ bị lộ như một mật khẩu yếu.

### Thực hành cho password manager

- Tạo **mật khẩu duy nhất cho từng dịch vụ** bằng CSPRNG.
- Chọn độ dài và ký tự phù hợp với hệ thống đích; ưu tiên sinh đủ dài thay vì dựa vào quy tắc thành phần ký tự mơ hồ.
- Không lặp lại mật khẩu đã dùng, kể cả mật khẩu được sinh ngẫu nhiên.
- Bảo vệ vault bằng phương thức xác thực mạnh, MFA khi phù hợp và cơ chế khôi phục an toàn.
- Tránh đưa mật khẩu vào clipboard quá lâu, screenshot, log đồng bộ, chat công khai hoặc email.
- Khi cần chia sẻ quyền truy cập, dùng cơ chế chia sẻ của password manager hoặc cấp danh tính riêng, không gửi mật khẩu qua kênh không kiểm soát.

### Thực hành cho ứng dụng nhận mật khẩu

- **Cho phép dán mật khẩu** và tích hợp trình quản lý mật khẩu; đừng làm người dùng phải gõ lại chuỗi dài.
- Dùng TLS, hạn chế script/analytics nhạy cảm trong biểu mẫu mật khẩu, bảo vệ nội dung request khỏi access log.
- Tôn trọng Unicode/UTF-8 với một chính sách ổn định; không tự `trim`, `lowercase` hoặc cắt thầm mật khẩu.
- Kiểm tra mật khẩu quá phổ biến/đã bị lộ ở bước đặt mật khẩu theo chính sách.
- Lưu verifier bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng, cost phù hợp và khả năng rehash.
- Không xem mật khẩu ngẫu nhiên là lý do bỏ MFA, giới hạn thử đăng nhập hoặc bảo vệ reset token.

Nếu mật khẩu sinh ra bị lộ trong một vụ xâm phạm, **rehash cùng mật khẩu với cost mới không làm bí mật đó hết bị lộ**. Cần thay bằng một mật khẩu mới được sinh độc lập, thu hồi phiên khi cần và áp dụng quy trình ứng phó phù hợp.

## 18. Những lỗi triển khai entropy source thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `random.choice` hoặc `Math.random()` để sinh mật khẩu | Đầu ra không được thiết kế chống dự đoán mật mã | Dùng `secrets`, Web Crypto hoặc OS CSPRNG |
| Seed PRNG bằng timestamp, PID hoặc user ID | Đối thủ có thể thử không gian seed nhỏ | Để OS/runtime quản lý nguồn entropy |
| Dùng seed cố định để tái tạo mật khẩu trong production | Nhiều lần sinh có thể tái tạo cùng chuỗi | Giữ deterministic seed chỉ cho test mô phỏng tách biệt |
| Hash timestamp yếu bằng SHA-256 rồi coi là 256 bit entropy | Không tăng bất định của nguồn gốc | Dùng CSPRNG từ OS; không suy entropy theo độ dài hash |
| Chọn `byte % alphabet_size` khi 256 không chia hết | Modulo bias | Dùng `secrets.randbelow`, `randomInt` hoặc rejection sampling |
| Dùng bảng ký tự chứa phần tử trùng | Xác suất đầu ra không đều | Đảm bảo bảng ký tự hoặc danh sách từ là duy nhất |
| Chèn chữ số vào vị trí cuối cố định | Giảm không gian khả năng và lộ cấu trúc | Chọn cả chuỗi ngẫu nhiên rồi lọc theo policy nếu cần |
| Đo entropy bằng chiều dài mật khẩu do người dùng tự nghĩ | Đánh giá quá cao khả năng chống đoán | Phân biệt entropy lý tưởng của generator và mật khẩu người chọn |
| Xem chuỗi nhiều ký tự lặp là “không ngẫu nhiên” | Thay đổi đầu ra và tạo bias không cần thiết | Đánh giá generator và phân phối, cho phép lặp |
| Sau lỗi CSPRNG tự chuyển sang PRNG thường | Tạo mật khẩu có thể dự đoán đúng lúc hệ thống lỗi | Fail closed và giám sát sự cố |
| Tự chia seed giữa các VM/replica | Có thể tạo cùng chuỗi sau clone/fork | Dùng API nền tảng và quy trình reseed an toàn |
| Đọc trực tiếp raw hardware RNG không đánh giá | Phụ thuộc vào nguồn và driver có thể lỗi | Để nền tảng trộn/kiểm tra hoặc dùng thiết bị đã đánh giá |
| Dùng hash nhanh để lưu mật khẩu sinh được | Nếu DB bị lộ và mật khẩu yếu hoặc lộ, khó quản lý rủi ro | Luôn dùng password hashing có salt/work factor |
| Lưu mật khẩu đầu ra trong log để thống kê | Tạo kho rò rỉ bí mật | Chỉ ghi metric tổng hợp về generator, không ghi giá trị |
| Khẳng định “100% an toàn” vì entropy lý tưởng cao | Bỏ qua malware, phishing, reuse, reset và lưu trữ | Bảo vệ toàn bộ vòng đời mật khẩu |

## 19. Ma trận kiểm thử

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Generator Python có độ dài hợp lệ | Trả đúng số ký tự thuộc bảng cho phép |
| Độ dài âm, quá ngắn, quá lớn hoặc không phải số nguyên | Từ chối có kiểm soát, không cấp phát vô hạn |
| Dùng bảng 64 ký tự | `L=20` tương ứng `120 bit` lý tưởng nếu chọn đều |
| Bảng ký tự bị trùng | Parser/generator tổng quát không coi đây là phân phối đều |
| Bảng có kích thước không chia hết 256 | Rejection sampling tránh modulo bias |
| Chính sách bắt buộc có nhóm ký tự | Không cố định vị trí; rejection sampling trên chuỗi hợp lệ |
| Nguồn ngẫu nhiên an toàn không sẵn sàng | Không fallback sang `random`/`Math.random()` |
| VM snapshot/restore theo quy trình được phép | Không có cấu hình seed cố định hoặc trạng thái generator tự viết bị clone |
| Nhiều process/replica sinh mật khẩu | Mỗi lần gọi dùng API entropy được nền tảng hỗ trợ |
| Password manager tạo nhiều tài khoản | Không chủ ý tái dùng cùng mật khẩu |
| Generator passphrase dùng wordlist | Đếm đúng số từ phân biệt, chọn bằng CSPRNG |
| Mật khẩu Unicode được nhập lại | Cùng chính sách chuẩn hóa/UTF-8 khi hash và verify |
| Lưu tài khoản bằng Argon2id | Salt mới và verifier đúng định dạng, không lưu plaintext |
| Đăng nhập đúng/sai | Thư viện verify đúng; kết quả sai không bypass MFA |
| Mật khẩu xuất hiện trong danh sách bị lộ | Bị từ chối theo chính sách đăng ký/đổi/reset |
| Log, telemetry và crash report | Không chứa password, token, salt/pepper hoặc verifier đầy đủ |
| Môi trường kiểm thử có seed cố định | Không có code path đó trong production |
| Load đăng ký và xác minh | Work factor và KDF concurrency nằm trong ngân sách đã benchmark |

**Lưu ý kiểm thử:** không thể “chứng minh CSPRNG an toàn” chỉ bằng 10.000 mẫu, biểu đồ tần suất hoặc kiểm tra không trùng. Test logic của ứng dụng phải đi cùng tin cậy vào nguồn ngẫu nhiên của OS/runtime, review cấu hình và bảo vệ luồng dữ liệu.

## 20. Tình huống tự đánh giá

### Tình huống A — Mật khẩu dài từ timestamp

Một dịch vụ tính `SHA256(timestamp + user_id)` rồi lấy 24 ký tự đầu làm mật khẩu. Nhóm phát triển nói: “24 ký tự, hàng trăm bit entropy”.

**Câu hỏi:** Kết luận có đúng không?

**Gợi ý trả lời:** Không. SHA-256 không tạo entropy mới từ seed dễ đoán. Đối thủ có thể thử timestamp/user ID trong khoảng hợp lý. Mật khẩu phải được sinh từ OS CSPRNG và ánh xạ không thiên lệch.

### Tình huống B — Dùng `Math.random()` trong trình duyệt

Frontend có nút “Tạo mật khẩu mạnh”, dùng `Math.random` chọn chữ hoa, chữ thường và số.

**Câu hỏi:** Vì sao cần sửa dù bảng ký tự lớn?

**Gợi ý trả lời:** `Math.random` không được thiết kế để tạo bí mật khó dự đoán. Dùng `crypto.getRandomValues` và ánh xạ không thiên lệch; bảo vệ JavaScript/analytics vì mật khẩu vẫn có thể bị lộ sau khi sinh.

### Tình huống C — Lặp ký tự bị coi là lỗi

Generator từ `secrets.choice` tạo một chuỗi có hai ký tự giống nhau liên tiếp. Bộ kiểm tra quyết định sửa bằng cách lấy lại ký tự khác.

**Câu hỏi:** Có cần làm vậy để tăng entropy không?

**Gợi ý trả lời:** Không. Nếu mỗi lựa chọn đều độc lập, ký tự lặp là bình thường. Tự ép không lặp đổi phân phối và làm giảm hoặc thay đổi không gian đầu ra; cần đánh giá mô hình chọn, không đánh giá cảm giác “trông ngẫu nhiên”.

### Tình huống D — Modulo bias

Ứng dụng chọn ngẫu nhiên một byte và lấy `byte % 10` để chọn chữ số.

**Câu hỏi:** Có đều không?

**Gợi ý trả lời:** Không, vì 256 không chia hết cho 10. Sáu chữ số có nhiều byte đầu vào hơn bốn chữ số còn lại. Dùng `secrets.randbelow(10)` hoặc rejection sampling.

### Tình huống E — Clone máy ảo với seed tự viết

Một dịch vụ tự tạo PRNG từ seed lưu trong RAM. Hệ thống snapshot VM rồi nhân bản thành 20 instance, không reseed. Các instance tạo cùng chuỗi mật khẩu.

**Câu hỏi:** Lỗi nằm ở mật khẩu hay nguồn?

**Gợi ý trả lời:** Nguồn/thiết kế bộ sinh đã sao chép cùng trạng thái. Không tự duy trì PRNG có seed cố định trong ứng dụng; dùng OS CSPRNG phù hợp và đánh giá vòng đời snapshot/restore.

### Tình huống F — Passphrase 6 từ tự nghĩ

Người dùng chọn 6 từ từ một câu quen thuộc, rồi tính entropy bằng công thức `6 × log2(7776)`.

**Câu hỏi:** Có được dùng công thức đó không?

**Gợi ý trả lời:** Không. Công thức chỉ đúng với **6 lựa chọn độc lập, đồng đều** từ wordlist 7.776 từ. Một câu có nghĩa hoặc lời bài hát có phân phối khác, dễ đoán hơn.

### Tình huống G — Password manager bị lộ clipboard

Password manager dùng CSPRNG sinh 20 ký tự từ bảng 64 ký tự, nhưng ứng dụng ghi mật khẩu đã copy vào analytics.

**Câu hỏi:** Bộ sinh có bị lỗi không?

**Gợi ý trả lời:** Không nhất thiết; lỗi là **vòng đời bảo vệ bí mật sau khi sinh**. Phải loại mật khẩu khỏi analytics/log, bảo vệ client và thay mật khẩu đã bị lộ.

### Tình huống H — Dùng SHA-256 lưu mật khẩu vì đã sinh mạnh

Một hệ thống tạo mật khẩu ngẫu nhiên 120 bit rồi quyết định lưu `SHA256(password)` thay Argon2id để tối ưu tốc độ.

**Câu hỏi:** Vì sao vẫn nên dùng password hashing chuẩn?

**Gợi ý trả lời:** Kiến trúc cần xử lý cả mật khẩu do người dùng tự đặt, bản ghi cũ, mật khẩu có thể tái sử dụng/lộ, chính sách thay đổi và rủi ro dump CSDL. Dùng Argon2id/scrypt/bcrypt/PBKDF2 có salt và cost để bảo vệ nhất quán; không phụ thuộc vào giả định mọi mật khẩu luôn có 120 bit entropy.

## 21. Checklist cho code review và triển khai

1. **Nguồn ngẫu nhiên:** gọi OS/runtime CSPRNG; không dùng PRNG thống kê hoặc seed timestamp.
2. **Bảo vệ khi nguồn lỗi:** thất bại an toàn, không tự chuyển sang nguồn yếu.
3. **Entropy giả định rõ:** chỉ dùng `L log2(A)` khi chọn đều, độc lập và bảng ký tự không trùng.
4. **Tránh modulo bias:** dùng `secrets.choice/randbelow`, `crypto.randomInt` hoặc rejection sampling đúng.
5. **Độ dài và bảng ký tự:** hỗ trợ hệ thống đích, kiểm tra giới hạn, không ép mẫu vị trí cố định.
6. **Chính sách hợp lý:** ưu tiên mật khẩu dài, độc lập cho từng dịch vụ, password manager và blocklist mật khẩu bị lộ.
7. **Passphrase:** nguồn wordlist được xác thực, phần tử phân biệt, chọn từng từ bằng CSPRNG.
8. **VM/container:** kiểm tra snapshot/clone/fork, boot-time và seed test không lọt vào production.
9. **Không tin test thống kê là đủ:** kiểm thử logic, review API, cấu hình và luồng dữ liệu.
10. **Không log mật khẩu:** không đưa đầu ra vào analytics, telemetry, URL, crash dump hoặc queue lưu bền.
11. **Lưu verifier đúng cách:** Argon2id hoặc password KDF phù hợp, salt ngẫu nhiên riêng và work factor đã benchmark.
12. **Tách vai trò các bí mật:** salt công khai, pepper lưu ở secret manager, reset token có vòng đời riêng.
13. **Xử lý Unicode nhất quán:** phiên bản chính sách UTF-8/normalization, không cắt hoặc sửa bí mật tùy ý.
14. **Kiểm soát online abuse:** rate limiting, giới hạn KDF concurrency, MFA, bảo vệ phiên và khôi phục.
15. **Bảo vệ sau sinh:** password manager, TLS, kiểm soát clipboard/chia sẻ, không tái dùng và có quy trình thay bí mật bị lộ.
16. **Đánh giá định kỳ:** xem xét nền tảng entropy, thư viện, mật khẩu bị lộ, tham số hash và trải nghiệm người dùng.

**Nguồn entropy là nền móng của mật khẩu ngẫu nhiên, nhưng không thể đánh giá nó bằng vẻ ngoài hỗn loạn của một chuỗi.** Dùng CSPRNG được nền tảng quản lý, chọn ký tự hoặc từ không thiên lệch, phân biệt entropy lý tưởng với mật khẩu do con người nghĩ ra và bảo vệ kết quả sau khi sinh. Khi mật khẩu được dùng để đăng ký tài khoản, **vẫn cần hash bằng Argon2id hoặc thuật toán password hashing chuyên dụng có salt riêng và work factor phù hợp**, đồng thời bảo vệ luồng đăng nhập, reset và phiên. Chính sự kết hợp này mới tạo thành quy trình quản lý mật khẩu an toàn từ lúc sinh ra đến lúc được xác minh.
