# Password generator: sinh mật khẩu ngẫu nhiên an toàn

## 1. Vì sao cần password generator?

Trong chương **Mật khẩu ngẫu nhiên**, bài **“Password generator”** giải thích cách tạo một mật khẩu có tính khó đoán **từ nguồn ngẫu nhiên mật mã**, thay vì yêu cầu con người tự nghĩ một chuỗi “trông có vẻ phức tạp”.

Người dùng thường chọn mật khẩu dựa trên từ quen thuộc, tên riêng, ngày tháng, mẫu trên bàn phím hoặc một chuỗi cũ thêm vài ký tự. Những mẫu ấy có thể xuất hiện trong từ điển đoán mật khẩu của đối thủ ngay cả khi đáp ứng yêu cầu chữ hoa, số và ký hiệu. Một password generator có thiết kế tốt tạo các ký tự hoặc từ ngẫu nhiên **theo phân bố rõ ràng**, từ một tập đủ lớn, không phụ thuộc vào tên tài khoản hay thói quen người dùng.

Chủ đề thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: học cách lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

**Giới hạn quan trọng:** generator giúp **chọn mật khẩu có entropy phù hợp**. Nó **không thay** password KDF, salt, MFA, rate limiting hay bảo vệ phiên. Mật khẩu ngẫu nhiên vẫn có thể bị lộ do phishing, phần mềm độc hại, log, trình quản lý mật khẩu bị chiếm hoặc người dùng tái sử dụng ở nhiều dịch vụ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bộ sinh số giả ngẫu nhiên thông thường (PRNG) và **CSPRNG**.
2. Tính entropy lý thuyết của chuỗi ký tự hoặc passphrase được chọn đều, độc lập.
3. Giải thích lỗi **modulo bias** và cách lấy mẫu không thiên lệch.
4. Viết password generator với Python `secrets` và JavaScript Web Crypto/Node.js Crypto.
5. Hiểu vì sao quy tắc bắt buộc nhiều nhóm ký tự có thể làm **sai phân bố** nếu triển khai thiếu cẩn thận.
6. Thiết kế generator tương thích password manager, passphrase, Unicode và các giới hạn KDF legacy.
7. Tách **mật khẩu tài khoản**, **mật khẩu tạm thời**, **reset token** và **session token**.
8. Bảo vệ vòng đời mật khẩu được sinh: tạo, hiển thị, điền biểu mẫu, gửi TLS, hash và lưu.
9. Kiểm thử generator đúng chức năng mà không nhầm một vài bài kiểm tra thống kê với chứng minh bảo mật.
10. Thiết kế lộ trình sử dụng password manager, MFA/passkey và password hashing phù hợp.

## 2. Mật khẩu ngẫu nhiên mạnh khác mật khẩu “có vẻ phức tạp”

So sánh những cách chọn mật khẩu sau:

| Cách tạo | Ví dụ minh họa, tuyệt đối không dùng làm mật khẩu thật | Nhận định |
|---|---|---|
| Người dùng tự nghĩ theo tên và năm | `Minh@2026!` | Có mẫu dễ đoán, dù đủ nhóm ký tự |
| Chuỗi bàn phím thay ký hiệu | `Qwerty!2345` | Có thể nằm trong từ điển phổ biến |
| Đổi mật khẩu cũ bằng hậu tố | `OldPattern!02` | Nếu mật khẩu cũ lộ, biến thể mới dễ dự đoán |
| Generator dùng CSPRNG và alphabet cố định | Một chuỗi ký tự tạo mới không phụ thuộc người dùng | Có thể định lượng entropy dựa trên thuật toán chọn |
| Generator chọn từ độc lập từ wordlist lớn | Nhiều từ ngẫu nhiên ghép lại thành passphrase | Dễ nhập/ghi nhớ hơn trong một số bối cảnh; cần chọn từ đều |
| Copy một password ngẫu nhiên cho nhiều website | Một chuỗi được tạo bằng CSPRNG nhưng dùng lại | Vẫn dễ bị credential stuffing khi một site lộ |

**Nguyên tắc:** độ ngẫu nhiên không phải tính chất của **hình thức bên ngoài**. Mật khẩu nhìn lộn xộn chưa chắc khó đoán nếu nó được tạo từ một cấu trúc xác định, seed yếu hoặc một danh sách nhỏ.

Ví dụ, việc luôn tạo `TênViếtHoa + @ + năm hiện tại` tạo ra không gian tìm kiếm nhỏ theo thông tin cá nhân, bất kể password trông phức tạp đến đâu.

### 2.1. Thế nào là generator đáng tin?

Một password generator phải có tối thiểu:

- Nguồn random là **CSPRNG của hệ điều hành hoặc thư viện mật mã được kiểm thử**.
- Các lần lấy mẫu **không dự đoán được** từ timestamp, process ID, user ID hoặc trạng thái có thể biết.
- Phân bố ký tự/từ theo thiết kế, không có thiên lệch không mong muốn do `random % alphabet_size`.
- Alphabet và độ dài được xác định, minh bạch với người dùng/chính sách.
- Giới hạn kích thước đầu vào và thao tác tạo hợp lý để tránh treo hoặc tốn tài nguyên.
- Không gửi password vừa sinh tới analytics, mạng ngoài hoặc log.
- Được tích hợp với quản lý mật khẩu và kênh lưu trữ/điền phù hợp.

Một generator cần **khó đoán từ phía đối thủ**. Việc mọi người đều biết thuật toán và alphabet không làm nó yếu nếu entropy thật đến từ CSPRNG và số lựa chọn đủ lớn.

## 3. CSPRNG: thành phần quyết định tính khó đoán

### 3.1. PRNG thông thường không mặc nhiên bảo mật

Một PRNG dùng cho mô phỏng hoặc trò chơi có thể tạo chuỗi có phân bố thống kê tương đối tốt, nhưng vẫn dễ dự đoán nếu seed hoặc trạng thái bị biết. Những API như:

```python
# MÃ GIẢ SAI CHO PASSWORD GENERATION
import random
import time

random.seed(int(time.time()))
password = "".join(
    random.choice("abcdefghijklmnopqrstuvwxyz0123456789")
    for _ in range(16)
)
```

không phù hợp tạo bí mật xác thực. `random` của Python được thiết kế chủ yếu cho mô phỏng/statistics, **không phải bảo mật**. Seed theo timestamp làm rủi ro dễ hiểu hơn, nhưng chỉ bỏ `seed(...)` cũng **không biến** module này thành CSPRNG.

JavaScript `Math.random()`, các trình tạo số cho mô phỏng và seed từ thời gian tương tự **không nên dùng** để sinh password, reset token hoặc recovery code.

### 3.2. Những API cần ưu tiên

| Môi trường | API phù hợp | Lưu ý |
|---|---|---|
| **Python** | `secrets.choice`, `secrets.randbelow`, `secrets.token_urlsafe` | `token_urlsafe` phù hợp token URL; `choice` phù hợp chọn ký tự/từ |
| **Browser JavaScript** | `crypto.getRandomValues` | Tạo bytes ngẫu nhiên, sau đó map vào alphabet **không bias** |
| **Node.js** | `node:crypto.randomInt`, `randomBytes` | `randomInt` dùng cho chỉ số trong khoảng, tránh tự lấy modulo |
| **Java/Kotlin** | `java.security.SecureRandom` | Dùng instance và API phù hợp; không thay bằng `java.util.Random` |
| **Go** | `crypto/rand` | Khác `math/rand` dành cho tác vụ không cần bảo mật |
| **.NET** | `RandomNumberGenerator.GetInt32` | Chọn chỉ số không thiên lệch; không dùng `System.Random` |

Tên API có thể khác tùy runtime hoặc version, vì vậy khi triển khai cần đối chiếu tài liệu thư viện chính thức. Không tự viết PRNG, seed mixer hoặc hàm băm timestamp để thay cho nguồn entropy mật mã.

### 3.3. Seed và nguồn entropy

CSPRNG được khởi tạo bằng entropy từ cơ chế an toàn của môi trường. Ứng dụng **không nên** tự đưa timestamp, MAC address, username hoặc PID vào làm seed thay vì dùng nguồn của hệ điều hành.

Nếu hệ thống có đặc thù như thiết bị nhúng, boot sớm, môi trường ảo hóa hoặc container đặc biệt, cần xác minh nguồn entropy của nền tảng đã sẵn sàng. Một test thống kê đơn giản không chứng minh seed là bí mật.

**Không tái tạo cùng mật khẩu từ một seed dự đoán được.** Nếu sản phẩm cần mật khẩu có thể được người dùng khôi phục, cách an toàn là lưu mật khẩu trong password manager được bảo vệ hoặc có recovery riêng; không tự xây generator deterministic từ email và ngày đăng ký.

## 4. Entropy lý thuyết và không gian đoán

### 4.1. Công thức cho password ký tự ngẫu nhiên

Giả sử generator chọn **độc lập, đều nhau** mỗi ký tự từ một alphabet có `A` phần tử khác nhau, và password có chiều dài `L` cố định:

```text
Số chuỗi khả dĩ = A^L

Entropy Shannon / min-entropy trong mô hình đều độc lập:
H = log2(A^L) = L × log2(A) bit
```

Với alphabet gồm `a-z`, `A-Z`, `0-9`, ta có `A=26+26+10=62`. Ví dụ:

| Độ dài L | Không gian tạo | Entropy lý thuyết xấp xỉ |
|---|---|---:|
| 8 ký tự | `62^8` | 47,63 bit |
| 12 ký tự | `62^12` | 71,45 bit |
| 16 ký tự | `62^16` | 95,27 bit |
| 20 ký tự | `62^20` | 119,08 bit |
| 24 ký tự | `62^24` | 142,90 bit |

Đây là các số **theo giả định thuật toán thực sự tạo đều và độc lập**. Một generator dùng 62 ký tự nhưng lựa chọn có bias, seed chỉ có 32 bit hoặc tạo từ một danh sách 10.000 mẫu **không có entropy như bảng**.

**Không có ngưỡng bit duy nhất** bảo đảm an toàn mọi bối cảnh. Mức phù hợp phụ thuộc tấn công online/offline, hash KDF, tính nhạy cảm tài khoản, khả năng nhập lại và yếu tố bảo vệ khác.

### 4.2. Tại sao độ dài thường quan trọng hơn mẹo ký tự?

Nếu tăng alphabet từ 62 lên 94 ký tự, entropy mỗi ký tự tăng từ khoảng `log2(62)≈5,95` lên `log2(94)≈6,55` bit.

Nếu giữ alphabet 62 và tăng **từ 12 lên 16 ký tự**, entropy tăng khoảng `4×5,95≈23,8` bit, tương ứng không gian tăng `62^4` lần. Đây là lý do chính sách hỗ trợ **chuỗi dài do generator tạo** thường hiệu quả hơn ép nhiều mẫu ký tự trong mật khẩu ngắn.

Nhưng phải xem **giới hạn tương thích**: nếu backend âm thầm cắt bớt đầu vào thì entropy ở phần bị cắt **không còn tác dụng** đối với verifier đó.

### 4.3. Password có độ dài ngẫu nhiên thì tính thế nào?

Khi generator chọn cả độ dài ngẫu nhiên trong một khoảng, không thể tùy tiện lấy `độ dài trung bình × log2(A)` rồi nói đó là entropy bảo đảm của mọi password. Đối thủ có thể biết hoặc suy ra độ dài qua giao diện, thông báo hoặc dữ liệu đã lộ.

Đối với một password **cụ thể có độ dài đã biết**, hãy phân tích theo độ dài đó. Trong nhiều sản phẩm, dùng **độ dài cố định đủ mạnh** đơn giản hơn việc cố dùng “random length” để tăng bảo mật.

### 4.4. Sự khác biệt giữa entropy và chi phí dò đoán thực tế

`H` mô tả độ khó đoán ở **nguồn tạo chuỗi** dưới giả định xác suất. Nó không tự nói server mất bao nhiêu mili-giây để verify, hay đối thủ có thể chạy bao nhiêu phép KDF trên GPU.

- Khi **DB hash bị lộ**, Argon2id/scrypt/bcrypt/PBKDF2 với cost phù hợp làm mỗi lần thử mật khẩu tốn tài nguyên hơn.
- Khi **đoán online**, rate limiting, MFA và phát hiện hành vi lạm dụng giới hạn số lần thử.
- Khi **password bị phishing hoặc log ra ngoài**, đối thủ có thể biết nguyên văn password; entropy lớn **không cứu được** bản sao đã lộ.

Không nhân đơn giản “entropy bit × số milliseconds KDF” để tuyên bố thời gian phá mật khẩu chính xác; phần cứng, công cụ và chiến lược đối thủ biến đổi rất lớn.

## 5. Chọn alphabet: đủ mạnh nhưng tương thích

Một alphabet nên được định nghĩa rõ, không chứa ký tự trùng và phù hợp luồng nhập/lưu của dịch vụ.

| Alphabet | Kích thước minh họa | Ưu điểm | Đánh đổi |
|---|---:|---|---|
| Chữ thường `a-z` | 26 | Dễ nhập, ít vấn đề encoding | Cần độ dài lớn hơn cho cùng entropy |
| Chữ hoa, thường và số `A-Z a-z 0-9` | 62 | Tương thích rộng, dễ tính toán | Có ký tự dễ nhầm `0/O`, `1/l/I` |
| ASCII in được không có khoảng trắng | Khoảng 94 | Nhiều lựa chọn mỗi ký tự | Một số website, terminal hoặc người dùng gặp vấn đề với ký hiệu |
| Alphabet tránh ký tự dễ nhầm | Tùy danh sách | Thích hợp nhập tay | Không gian nhỏ hơn; tính entropy theo kích thước thật |
| Từ trong wordlist chuẩn hóa | Ví dụ 7.776 từ | Dễ đọc và ghi nhớ nếu chọn đều | Cần nhiều từ, danh sách đáng tin và kiểm soát Unicode |

**Không mặc định ký hiệu đặc biệt luôn làm mật khẩu mạnh hơn.** Một chuỗi 24 ký tự chữ/số ngẫu nhiên có thể có không gian đoán lớn hơn mật khẩu 10 ký tự đủ mọi nhóm nhưng do người dùng tự nghĩ.

### 5.1. Ký tự trùng gây sai công thức

Nếu alphabet string là `"AABC"`, việc dùng `secrets.choice` trên 4 vị trí sẽ chọn ký tự `A` với xác suất 2/4, không phải 1/3. Khi tính `log2(A)`, `A` phải là **số lựa chọn thực sự đồng xác suất**, không đơn thuần là độ dài string chứa ký tự lặp.

**Quy tắc:** loại ký tự trùng; ghi rõ tập ký tự; dùng cách lấy mẫu đều trước khi áp dụng công thức entropy.

### 5.2. Tránh lỗi Unicode và cắt byte

Generator thường dùng ASCII để tăng khả năng tương thích, nhưng ứng dụng cần hỗ trợ **passphrase và mật khẩu Unicode** theo chính sách nhất quán. Phải phân biệt:

- Số Unicode code point.
- Số ký tự người dùng nhìn thấy (grapheme clusters).
- Số **byte UTF-8** đưa vào password KDF.

Đây không phải các đơn vị giống nhau. Một ký tự có dấu hoặc emoji có thể dùng nhiều byte.

Với **bcrypt**, nhiều triển khai lịch sử xử lý tối đa **72 byte** của password; một số thư viện cắt âm thầm, số khác từ chối. Generator không được tạo chuỗi vượt ngưỡng rồi giả định mọi byte đều được verify. Nếu dịch vụ dùng bcrypt legacy, cần xác định chính xác policy/phiên bản, không tự động cắt hoặc làm mất dữ liệu.

Không tự động `trim()`, chuyển chữ thường, chuẩn hóa Unicode hoặc bỏ ký tự trong đường verify nếu đường tạo hash trước đó không làm vậy. Thay đổi preprocessing cần version/migration rõ ràng.

## 6. Modulo bias: lỗi tinh vi của password generator

### 6.1. Vì sao `randomByte % N` không luôn đều?

Một byte ngẫu nhiên đều có `256` giá trị từ 0 đến 255. Nếu alphabet có `N=62` ký tự, phép:

```text
index = randomByte % 62
```

không phân bố đều vì `256 = 62 × 4 + 8`:

- 8 chỉ số đầu nhận **5** giá trị byte.
- 54 chỉ số còn lại nhận **4** giá trị byte.

Tức một số ký tự xuất hiện thường hơn 25% tính theo số trường hợp ánh xạ (5 so với 4), dù byte đầu vào có ngẫu nhiên hoàn hảo. Điều này làm entropy thực tế lệch giả định “mỗi ký tự có xác suất 1/62”.

Trong nhiều trường hợp bias nhỏ so với tổng entropy vẫn không tạo điểm yếu dễ khai thác, nhưng một generator mật mã nên dùng **thuật toán đúng**, không chấp nhận bias có thể tránh.

### 6.2. Rejection sampling

Với `N=62`, chọn `limit = floor(256/62)×62 = 248`:

1. Sinh một byte ngẫu nhiên.
2. Nếu byte từ 248 đến 255, **bỏ và sinh lại**.
3. Nếu byte từ 0 đến 247, lấy `byte % 62`.

Lúc này mỗi chỉ số 0–61 tương ứng **chính xác 4 giá trị byte được chấp nhận**, nên việc chọn đều.

```text
CSPRNG byte 0..255
       |
       v
  byte < 248? ---- KHÔNG ----> bỏ byte, lấy lại
       |
      CÓ
       |
       v
    byte % 62
       |
       v
  chọn ký tự tại index
```

Thư viện chuẩn như Python `secrets.choice`, `secrets.randbelow` hoặc Node.js `crypto.randomInt` giúp tránh việc mỗi nhóm dự án phải tự viết logic này.

### 6.3. Đừng tự giới hạn số lần quá nhỏ rồi fallback sang PRNG yếu

Rejection sampling có thể cần lấy mẫu lại. Không nên khi bị reject vài lần thì “cho nhanh” chuyển sang `Math.random`, lấy modulo trực tiếp hoặc dùng byte cũ.

Với alphabet có kích thước hợp lý và thuật toán chuẩn, tỉ lệ loại bỏ thấp. Nếu API random lỗi, hệ thống phải **fail closed** trong việc sinh credential, không âm thầm sinh một password có tính khó đoán thấp hơn.

## 7. Python: generator sử dụng `secrets.choice`

Ví dụ dưới đây chỉ dùng thư viện chuẩn Python, một alphabet **duy nhất** không chứa ký tự trùng và `secrets.choice`, không dùng `random`.

```python
import math
import secrets
import string

ALPHABET = string.ascii_letters + string.digits
MIN_LENGTH = 16
MAX_LENGTH = 128

def generate_password(length: int = 24) -> str:
    if type(length) is not int:
        raise TypeError("length phải là số nguyên")
    if length < MIN_LENGTH or length > MAX_LENGTH:
        raise ValueError("length nằm ngoài policy được phê duyệt")

    # secrets.choice dùng nguồn ngẫu nhiên mật mã.
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def theoretical_entropy_bits(length: int) -> float:
    return length * math.log2(len(ALPHABET))

password = generate_password(24)
assert len(password) == 24
assert set(password).issubset(set(ALPHABET))
assert theoretical_entropy_bits(24) > 140

# Trong sản phẩm thật, chuyển password đến password manager/biểu mẫu
# an toàn. KHÔNG print, log hoặc đưa password vào telemetry.
```

**Tại sao code đúng ở phạm vi generator?**

- Không dùng timestamp, user ID hoặc PRNG cho mô phỏng.
- Mỗi lần chọn một ký tự từ 62 ký tự với xác suất như nhau bằng API bảo mật.
- Có kiểm tra loại dữ liệu, độ dài và giới hạn tài nguyên.
- Không tự ép cấu trúc chữ hoa/chữ thường/số theo vị trí.
- Entropy công bố phù hợp giả định **đồng xác suất, độc lập**.

**Tại sao code này chưa phải hệ thống xác thực hoàn chỉnh?**

Nó chưa mã hóa lưu trữ password manager, chưa tích hợp UI, không kiểm tra breached-password corpus, không thực hiện password KDF, không quản lý session hoặc chống phishing. Các bước đó cần thiết ở thành phần phù hợp. Generator tạo **bí mật mới**, chứ không xác minh hoặc lưu bí mật đó.

### 7.1. Có nên đưa dấu câu vào alphabet?

Nếu trang đích hỗ trợ đúng, có thể thêm một tập dấu câu đã thử nghiệm. Ví dụ:

```python
PUNCTUATION = "!@#$%_-"
ALPHABET_WITH_SYMBOLS = (
    string.ascii_letters + string.digits + PUNCTUATION
)
assert len(set(ALPHABET_WITH_SYMBOLS)) == len(ALPHABET_WITH_SYMBOLS)
```

Không có lý do chung phải cấm `'"`, khoảng trắng hoặc `&` ở backend mật khẩu đúng chuẩn; tuy nhiên khi generator cung cấp lựa chọn để copy vào ứng dụng cũ, khả năng tương thích cần được kiểm thử. **Không dùng blacklist ký tự để chữa lỗi SQL/HTML injection**: backend phải dùng query parameter và xử lý dữ liệu theo ngữ cảnh.

Chọn alphabet dễ nhập/ít nhầm có thể tốt hơn nếu người dùng buộc phải gõ tay, miễn là **độ dài được điều chỉnh tương ứng** và không giảm entropy quá mức.

## 8. Python: quy tắc “mỗi nhóm ít nhất một ký tự” không tạo bias như thế nào?

Một số hệ thống legacy yêu cầu tối thiểu một chữ thường, một chữ hoa, một số và một ký hiệu. Quy tắc ấy không phải phương án bảo mật tối ưu cho mọi sản phẩm, nhưng generator có thể cần tương thích.

**Cách dễ sai** là luôn đặt số ở cuối, chữ hoa ở đầu, ký hiệu vị trí thứ hai. Nó tạo ra **mẫu vị trí cố định** và làm không gian thực tế nhỏ hơn so với công bố cho toàn alphabet.

Một cách minh họa khi phải tuân thủ chính sách đó là **chọn đều toàn bộ chuỗi** từ alphabet hợp lệ, sau đó **chỉ chấp nhận** chuỗi có đủ nhóm. Phân bố của các chuỗi được chấp nhận là đều **trong tập hợp thỏa điều kiện**, nếu mỗi đề xuất ban đầu đều được chọn đồng đều.

```python
import secrets
import string

LOWER = string.ascii_lowercase
UPPER = string.ascii_uppercase
DIGITS = string.digits
SYMBOLS = "!@#$%_-"

ALL = LOWER + UPPER + DIGITS + SYMBOLS
assert len(set(ALL)) == len(ALL)

def meets_legacy_composition(password: str) -> bool:
    return (
        any(char in LOWER for char in password)
        and any(char in UPPER for char in password)
        and any(char in DIGITS for char in password)
        and any(char in SYMBOLS for char in password)
    )

def generate_for_legacy(length: int = 24) -> str:
    if type(length) is not int or not (16 <= length <= 128):
        raise ValueError("Độ dài không phù hợp")
    for _ in range(1000):
        candidate = "".join(
            secrets.choice(ALL) for _ in range(length)
        )
        if meets_legacy_composition(candidate):
            return candidate
    raise RuntimeError("Không sinh được password đúng policy")

result = generate_for_legacy()
assert len(result) == 24
assert meets_legacy_composition(result)
```

Đây là **rejection sampling trên chuỗi**, khác với rejection sampling chỉ số ký tự trong phần trước. Mỗi chuỗi ứng viên độc lập và đồng xác suất; việc chỉ chấp nhận chuỗi đạt điều kiện không tạo thiên lệch giữa **các chuỗi hợp lệ**, dù số chuỗi hợp lệ thấp hơn `len(ALL)^length`.

**Không được công bố entropy là `L × log2(len(ALL))` chính xác** khi đã giới hạn tập chấp nhận. Nếu cần chứng minh mức entropy của policy cưỡng bức, phải xét số chuỗi hợp lệ hoặc một cận dưới có cơ sở. Với độ dài lớn và các nhóm đủ nhiều, mức khác biệt có thể nhỏ, nhưng **không tự mặc định bằng 0**.

Vòng lặp có giới hạn rõ ràng để tránh treo vì cấu hình sai. Nếu không thể tạo password hợp lệ, chương trình **báo lỗi**, không quay lại nguồn random yếu.

## 9. Browser JavaScript: dùng Web Crypto và rejection sampling

Nếu password được tạo **trên thiết bị người dùng**, ứng dụng browser có thể dùng Web Crypto `crypto.getRandomValues`. Không dùng `Math.random()`.

Ví dụ này chọn alphabet **62 ký tự ASCII** bằng byte ngẫu nhiên không thiên lệch:

```javascript
const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";

// Cho n trong khoảng [1, 256], dùng 1 byte và rejection sampling.
function unbiasedIndex(n) {
  if (!Number.isInteger(n) || n < 1 || n > 256) {
    throw new RangeError("Invalid alphabet size");
  }
  const limit = Math.floor(256 / n) * n;
  const buffer = new Uint8Array(1);

  for (;;) {
    crypto.getRandomValues(buffer);
    const value = buffer[0];
    if (value < limit) {
      return value % n;
    }
  }
}

function generatePassword(length = 24) {
  if (
    !Number.isInteger(length) ||
    length < 16 ||
    length > 128
  ) {
    throw new RangeError("Invalid password length");
  }

  let result = "";
  for (let i = 0; i < length; i++) {
    result += ALPHABET[unbiasedIndex(ALPHABET.length)];
  }
  return result;
}

const generated = generatePassword(24);
if (generated.length !== 24) {
  throw new Error("Unexpected generator output");
}
// Không console.log(generated) trong ứng dụng thật.
```

**Các chi tiết cần nhớ:**

- `crypto.getRandomValues` cung cấp byte ngẫu nhiên mật mã trong môi trường browser được hỗ trợ.
- Với `n=62`, giá trị từ 248 đến 255 bị bỏ; chỉ số còn lại phân bố đều.
- Ví dụ này cấp phát buffer mới mỗi lần chọn để dễ đọc; có thể tối ưu theo batch với cách giữ nguyên thuật toán rejection sampling.
- Browser script từ bên thứ ba chạy trên cùng trang có thể đọc ô input/giá trị JS. Generator an toàn ở **lớp random** không thay kiểm soát XSS, CSP và supply chain.
- Khi browser không cung cấp API crypto phù hợp, **không fallback** sang `Math.random()`.
- Không nhầm việc password sinh ở client với một giao thức đăng nhập không cần gửi password: nếu tạo tài khoản theo phương thức mật khẩu truyền thống, client vẫn cần gửi password mới qua TLS tới Auth backend để tạo password hash.

### 9.1. Node.js: API chỉ số an toàn đã có sẵn

Nếu tạo password ở Node.js, có thể dùng `randomInt` của module `node:crypto`, tránh tự tính `randomByte % n`:

```javascript
const { randomInt } = require("node:crypto");

const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";

function generateServerPassword(length = 24) {
  if (
    !Number.isInteger(length) ||
    length < 16 ||
    length > 128
  ) {
    throw new RangeError("Invalid length");
  }

  let value = "";
  for (let i = 0; i < length; i++) {
    value += ALPHABET[randomInt(ALPHABET.length)];
  }
  return value;
}

// Chỉ dùng trong một luồng được ủy quyền;
// không gửi kết quả vào log, email hay telemetry.
```

Nếu backend sinh password tạm thời cho tài khoản, phải có **chính sách phát hành an toàn**. Việc Node.js có CSPRNG không có nghĩa là an toàn để email chuỗi plaintext đến người dùng hoặc ghi vào ticket hỗ trợ.

## 10. Passphrase generator: từ ngẫu nhiên thay vì ký tự ngẫu nhiên

Một password manager có thể tạo chuỗi ký tự dài rất phù hợp để dùng với autofill. Nhưng khi người dùng phải **đọc, ghi hoặc nhập tay**, một passphrase gồm các từ chọn ngẫu nhiên có thể dễ dùng hơn.

### 10.1. Entropy khi chọn từ độc lập

Giả sử có một wordlist **7.776 từ khác nhau** (có thể đánh chỉ số bằng năm lần tung xúc xắc sáu mặt, vì `6^5=7776`). Nếu generator chọn các từ độc lập, đều nhau:

```text
N = 7776 từ
Entropy mỗi từ = log2(7776) ≈ 12,925 bit

5 từ ≈ 64,62 bit
6 từ ≈ 77,55 bit
7 từ ≈ 90,47 bit
```

Các con số chỉ đúng nếu:

- Danh sách đủ `N` mục **khác nhau**.
- Từng từ được chọn đều và độc lập.
- Không thay đổi thuật toán bằng cách ưu tiên từ dễ nhớ hơn, cùng chủ đề hoặc theo ngữ pháp.
- Không “sửa” passphrase theo mẫu cá nhân sau khi chọn.
- Không chọn ngẫu nhiên từ một nguồn chỉ có vài nghìn kết quả hoặc seed yếu.

**Không cần giữ bí mật wordlist.** Chính thứ tự chọn từ bằng CSPRNG mới tạo ra entropy. Tập từ công khai còn giúp dễ kiểm tra chất lượng và tránh bias không mong muốn.

### 10.2. Ví dụ Python với một wordlist đã thẩm định

Ví dụ **nhận danh sách từ từ bên gọi**, không tự tuyên bố bất kỳ danh sách nhỏ nào là đủ mạnh:

```python
import math
import secrets

def generate_passphrase(
    words: list[str],
    word_count: int = 6,
    separator: str = "-"
) -> tuple[str, float]:
    if not isinstance(words, list) or len(words) < 2048:
        raise ValueError("Wordlist chưa đủ lớn theo policy ví dụ")
    if len(set(words)) != len(words):
        raise ValueError("Wordlist chứa từ trùng")
    if any(not isinstance(w, str) or not w for w in words):
        raise ValueError("Wordlist có mục không hợp lệ")
    if type(word_count) is not int or not (5 <= word_count <= 10):
        raise ValueError("Số từ không được phép")
    if not isinstance(separator, str):
        raise TypeError("separator phải là chuỗi")

    chosen = [secrets.choice(words) for _ in range(word_count)]
    phrase = separator.join(chosen)
    entropy = word_count * math.log2(len(words))
    return phrase, entropy

# Production: truyền vào wordlist công khai, đã đánh giá và có version.
# Không đưa các từ do người dùng tự chọn để thay nguồn ngẫu nhiên.
```

Đây là thiết kế minh họa **API chọn từ**, chưa cung cấp wordlist thật vì chất lượng danh sách là một phần của mô hình bảo mật. Trong sản phẩm, danh sách phải được kiểm tra số phần tử, tính duy nhất, khả năng nhập/hiển thị, encoding và chính sách locale.

**Separator cố định** như dấu gạch ngang không tự cộng thêm entropy. Nếu separator cũng được chọn ngẫu nhiên từ một tập, có thể xuất hiện lựa chọn bổ sung, nhưng không nên dùng nó để bù cho một wordlist nghèo entropy.

### 10.3. Passphrase do người dùng tự nghĩ khác passphrase ngẫu nhiên

Một câu nổi tiếng, lời bài hát, tên nhân vật hoặc câu thơ dù dài vẫn có thể bị thử bằng từ điển. Tương tự, `ten-meo-cua-toi-o-ha-noi` có tính cá nhân và cấu trúc ngữ pháp nên khó gán entropy theo công thức wordlist ngẫu nhiên.

**Không lấy số lượng từ làm bằng chứng đủ mạnh** nếu người dùng tự chọn từ. Công thức `k × log2(N)` chỉ áp dụng khi **thuật toán lựa chọn thật** khớp giả định đồng đều.

## 11. Sinh password cho password manager: trải nghiệm đi kèm an toàn

Password generator hữu ích nhất khi người dùng có cách **giữ một password riêng cho từng tài khoản** và không phải ghi nhớ từng chuỗi ký tự dài.

### 11.1. Luồng khuyến nghị

```mermaid
flowchart TD
    A["Người dùng mở đăng ký/đổi mật khẩu"]
    B["Password manager hoặc generator tạo password bằng CSPRNG"]
    C["Hiển thị tùy chọn chiều dài/alphabet phù hợp"]
    D["Lưu password vào vault được bảo vệ"]
    E["Autofill/điền password vào form"]
    F["Gửi TLS tới Auth backend tin cậy"]
    G["Kiểm tra policy và breached-password screening"]
    H["Hash bằng Argon2id/scrypt/bcrypt/PBKDF2 + salt mới"]
    I["Lưu chỉ encoded hash + metadata"]
    J["Dùng MFA/passkey và quản lý phiên khi đăng nhập"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Tùy password manager, thứ tự **lưu vào vault** và **hoàn tất đăng ký** có thể khác. Cần đảm bảo người dùng không bị mất password nếu signup thất bại hoặc chưa lưu xong. Trong một số sản phẩm, generator tạo và lưu trực tiếp ngay trong trình quản lý mật khẩu; không cần ứng dụng website phát minh vault riêng.

### 11.2. Clipboard, autofill và hiển thị password

- Ưu tiên **autofill theo đúng website/origin** thay vì buộc người dùng copy qua clipboard.
- Nếu có nút copy, thông báo rõ trạng thái; biết rằng clipboard có thể bị ứng dụng khác đọc hoặc đồng bộ.
- Tính năng xóa clipboard sau thời gian chờ chỉ là **biện pháp hỗ trợ**, không bảo đảm mọi nơi đã xóa bản sao.
- Có thể cho người dùng tạm hiển thị password để kiểm tra, nhưng phải tránh screen capture/session replay không được phép.
- Không tự đưa password vào URL, query string, logs, analytics, crash reports hoặc HTTP headers.
- Không khóa quyền paste vào form password; làm vậy có thể gây khó cho password manager và người dùng cần hỗ trợ tiếp cận.
- Cân nhắc trường hợp password được tạo nhưng người dùng không lưu: có nút “Tạo lại” và cảnh báo phù hợp trước khi rời màn hình.

**Không ép người dùng đọc lại một chuỗi 24 ký tự ngẫu nhiên trên thiết bị không hỗ trợ quản lý mật khẩu** nếu sản phẩm còn phương án recovery mạnh, passkey hoặc cách nhập phù hợp hơn.

### 11.3. Password manager không loại bỏ mọi rủi ro

Vault bị mở bởi mã độc, thiết bị đã bị chiếm, tài khoản đồng bộ bị mất hoặc master password yếu vẫn là những nguy cơ cần quản lý. Một chiến lược tốt còn bao gồm khóa thiết bị, xác thực mạnh cho vault, cập nhật phần mềm và bản sao khôi phục khi được thiết kế phù hợp.

Không truyền nội dung vault cho website hoặc nhà cung cấp “đánh giá mật khẩu” nếu dịch vụ ấy không cần và chưa được thẩm định.

## 12. Server-generated password: khi nào nên sinh phía backend?

Có trường hợp server cần tạo một credential ban đầu hoặc dùng một password ngẫu nhiên cho hệ thống kế thừa. Tuy nhiên, **không nên coi email một mật khẩu tạm thời bằng plaintext là mặc định tốt**.

### 12.1. Khởi tạo tài khoản mới

Thay vì server sinh password rồi gửi thẳng qua email, thường nên cân nhắc:

1. Tạo tài khoản ở trạng thái **chưa kích hoạt** hoặc chưa có password verifier có thể đăng nhập.
2. Gửi **activation/reset token ngẫu nhiên đủ entropy, TTL ngắn, single-use** tới kênh đã xác minh.
3. Cho người dùng chọn password qua generator/password manager hoặc đăng ký passkey.
4. Hash password với salt mới bằng KDF được phê duyệt rồi mới kích hoạt đăng nhập.
5. Tiêu thụ activation token nguyên tử và áp dụng account/session policy.

Nếu một hệ thống bắt buộc cấp password ban đầu, cần kênh phân phối đủ tin cậy, hạn sử dụng, yêu cầu đổi ngay khi cần, chống lộ qua ticket/email/log, và kiểm soát abuse. Không lưu bản rõ “để hỗ trợ có thể đọc lại”.

### 12.2. Generated password dùng cho máy móc có thích hợp không?

Với **service-to-service authentication**, có thể phù hợp hơn khi dùng **mTLS, workload identity, API key/token ngẫu nhiên hoặc cơ chế quản lý secret** thay vì một password người dùng.

Nếu buộc phải sinh secret dài hạn cho máy:

- Dùng CSPRNG và số bit đủ theo threat model.
- Lưu trong secret manager/vault, có ACL, audit và vòng đời rotation.
- Không đặt secret trong source code, Docker image, URL hay pipeline log.
- Đảm bảo client/server xử lý chính xác byte/encoding.
- Không giả định giá trị đó nên lưu bằng **cùng chính sách hash** với mật khẩu người dùng nếu giao thức cần dùng secret theo cách khác.

**Một chuỗi ngẫu nhiên có thể là password hoặc token** tùy cách sử dụng. Tính chất mật mã và quy trình cấp phát/thu hồi phải theo **vai trò credential**, không chỉ hình dạng chuỗi.

## 13. Password, reset token và recovery code khác nhau thế nào?

| Bí mật | Ai sử dụng? | Cơ chế tạo | Cách lưu thường gặp | Vòng đời |
|---|---|---|---|---|
| **Mật khẩu tài khoản** | Người dùng/manager đăng nhập | Người dùng chọn hoặc CSPRNG generator | **Password KDF** như Argon2id, bcrypt, scrypt, PBKDF2 + salt | Dùng lâu hơn, có đổi/reset/rehash |
| **Reset/activation token** | Người sở hữu kênh recovery được chỉ định | CSPRNG, entropy cao | Digest/HMAC của token ngẫu nhiên và metadata | TTL ngắn, một lần, scope cụ thể |
| **Session ID/refresh token** | Client đã đăng nhập | CSPRNG hoặc giao thức token được kiểm chứng | Hash/token state, expire/revoke theo thiết kế | TTL, rotation, revocation |
| **Recovery code** | Người dùng khi mất yếu tố xác thực | CSPRNG, có thể mã dễ nhập | Verifier an toàn tùy entropy, trạng thái used | Một lần; giới hạn thử và thu hồi |
| **API key** | Máy/tích hợp tự động | CSPRNG | Hash hoặc secret manager tùy cách kiểm tra/sử dụng | Phân quyền, hết hạn, rotation |

**Không nhầm `secrets.token_urlsafe(32)` với password generator ký tự.** Nó rất phù hợp tạo một bearer token ngẫu nhiên để đưa qua URL khi được thiết kế an toàn, nhưng không phải lúc nào cũng là lựa chọn phù hợp cho password phải nhập tay. Ngược lại, một password sinh ngẫu nhiên nhưng gửi qua email dưới dạng “mật khẩu mới của bạn” có thể bị lộ mặc dù quá trình random hoàn hảo.

### 13.1. Vì sao password vẫn cần KDF nếu đã ngẫu nhiên?

Khi password người dùng được tạo bởi generator mạnh, entropy có thể cao. Nhưng hệ thống xác thực quản lý **nhiều tài khoản**, gồm người dùng tự đặt password, credential legacy và những thay đổi về chính sách trong tương lai.

Áp dụng một cơ chế KDF phù hợp cho password verifier giúp:

- Không cần đoán password nào mạnh trước khi quyết định mức bảo vệ khi lưu.
- Duy trì định dạng credential có salt, cost, version và quy trình verify nhất quán.
- Chống rủi ro khi có người dùng chọn password yếu hoặc khi cơ chế generator sai.
- Hỗ trợ migration/rehash có kiểm soát.

Không hạ cấp sang `SHA256(password)` hoặc lưu plaintext chỉ vì một password cụ thể được tạo bằng CSPRNG.

### 13.2. Vì sao reset token có thể lưu SHA-256 digest?

Với **token ngẫu nhiên 256 bit** được CSPRNG tạo, mô hình dò đoán từ hash khác hẳn password do người dùng nghĩ ra. Lưu fingerprint/digest SHA-256 của token có entropy cao có thể phù hợp để tra cứu/so khớp, nếu có TTL, scope, single-use, quyền truy cập và rate limiting.

Không suy rộng điều này thành “SHA-256 thuần đủ để lưu mọi password”. **Entropy đầu vào và vòng đời credential** là hai thông số thiết kế khác nhau.

## 14. Đặt password generator đúng vị trí trong vòng đời đăng nhập

```mermaid
sequenceDiagram
    participant U as Người dùng/Password manager
    participant A as Auth service
    participant P as Password policy
    participant K as Password KDF
    participant DB as Credential DB
    U->>U: Tạo password mới bằng CSPRNG
    U->>A: Gửi password mới qua TLS
    A->>P: Kiểm tra độ dài/blocklist/breached
    P-->>A: Đạt policy
    A->>K: Tạo hash với salt mới + cost hiện hành
    K-->>A: Encoded password hash
    A->>DB: Lưu hash và credential version
    U->>A: Login password qua TLS
    A->>DB: Lấy stored hash
    DB-->>A: Scheme, salt, cost, digest
    A->>K: Verify candidate với salt/cost đã lưu
    K-->>A: Khớp/không khớp
    A->>A: Account policy, MFA, session management
    A-->>U: Kết quả đăng nhập
```

### 14.1. Khi tạo hash mới

- Generator sinh password trong vùng tin cậy của người dùng hoặc backend phù hợp.
- Policy có thể kiểm tra kích thước, blocklist và mật khẩu bị lộ.
- KDF tạo **salt ngẫu nhiên riêng** cho mỗi password hash mới.
- Lưu `scheme/version/cost/salt/digest` hoặc chuỗi tự mô tả.
- Không lưu password trong log, message queue hoặc hệ thống phân tích.

### 14.2. Khi xác minh password đã lưu

- **Không gọi generator để sinh password “thử” hoặc salt mới khi verify.**
- Lấy hash tương ứng tài khoản được nhận dạng, kiểm tra metadata/scheme/cost.
- Dùng API `verify` của thư viện theo salt/cost đã lưu.
- Hạn chế KDF concurrency để chống DoS, có account policy, MFA và quản lý phiên.
- Không tự viết so sánh dừng sớm cho digest/MAC nếu phải đối chiếu ở mức primitive.

### 14.3. Khi đổi password

Password manager tạo password **mới, độc lập** với password cũ. Backend xác minh quyền đổi (mật khẩu hiện tại hoặc step-up), kiểm tra password mới, tạo KDF hash với salt mới rồi cập nhật có điều kiện.

Cần cân nhắc thu hồi session và refresh token đã cấp trước đó, đồng bộ trạng thái credential version/auth epoch và thông báo bảo mật. Password generator **không tự thu hồi phiên cũ**.

## 15. Chống mật khẩu bị lộ và tái sử dụng

Một password ngẫu nhiên mạnh có thể giảm nguy cơ trùng với những chuỗi đã lộ, nhưng trong thiết kế tổng thể vẫn cần chính sách sàng lọc ở nơi phù hợp.

### 15.1. Breached-password screening

Khi người dùng tạo hoặc đổi password:

- Có thể kiểm tra password ứng viên bằng **danh sách nội bộ**.
- Nếu dùng dịch vụ range lookup theo prefix hash, chỉ gửi **prefix đã xác định**, đối chiếu suffix trong vùng tin cậy và đánh giá quyền riêng tư.
- **Không gửi password nguyên văn** hay toàn bộ digest nhanh không salt cho API ngoài.
- Phân biệt **FOUND**, **NOT_FOUND** và **UNKNOWN** (dịch vụ không thể trả kết quả).
- Không xem NOT_FOUND là chứng nhận rằng password không bao giờ bị lộ.

### 15.2. Dùng riêng một password cho mỗi dịch vụ

Dù password có entropy rất lớn, **tái sử dụng** vẫn nguy hiểm. Nếu một dịch vụ bị phishing hoặc để lộ password nguyên văn qua log, đối thủ có thể thử chính password đó ở những dịch vụ khác.

Password manager giúp có **password khác nhau cho từng tài khoản**. Nếu dùng passkey ở những website hỗ trợ, cơ chế WebAuthn/phishing-resistant có thể giảm phụ thuộc bí mật dùng chung.

### 15.3. Không cố kiểm tra mật khẩu dùng lại bằng cách thu thập password của mọi website

Ứng dụng không có quyền yêu cầu người dùng gửi mật khẩu của dịch vụ khác để kiểm tra reuse. Những phương pháp cross-site screening có thể gây rủi ro nghiêm trọng về quyền riêng tư và tạo kho bí mật mới.

Hướng an toàn hơn là giáo dục sử dụng password manager, chặn mật khẩu đã biết bị lộ, cung cấp passkey/MFA và bảo vệ login trước credential stuffing.

## 16. An toàn thực thi: bộ nhớ, log, timeout và thiết bị

### 16.1. Không thể coi string đã “xóa khỏi biến” là biến mất khỏi RAM

Trong ngôn ngữ quản lý bộ nhớ tự động như Python/JavaScript, password có thể tồn tại ở nhiều bản sao của string, heap, runtime snapshot hoặc công cụ debug. Gán biến bằng `None` hoặc chuỗi rỗng **không bảo đảm xóa sạch mọi bản sao khỏi bộ nhớ**.

Một thiết kế giảm rủi ro:

- Giảm số bản sao không cần thiết.
- Tránh gửi password qua message queue, crash report hoặc analytics.
- Giới hạn thời gian giữ secret trong bộ nhớ khi có thể.
- Không chụp heap dump production có credential nếu không có kiểm soát nghiêm ngặt.
- Bảo vệ endpoint và thiết bị: mã độc hoặc extension độc hại có thể đọc password trước khi hash.

Nếu có yêu cầu zeroization hoặc bộ nhớ chuyên dụng, cần chọn API/runtime phù hợp và đánh giá giới hạn thực tế. Không tự khẳng định “xóa password an toàn” chỉ vì một phép gán.

### 16.2. Không gửi password qua kênh tùy tiện

- Không đặt password trong GET query, fragment, redirect URL hoặc HTTP header tùy ý.
- Không gửi qua email/chat/ticket hoặc gửi tới support “để xác minh”.
- Không ghi `console.log(password)`, log body POST hoặc telemetry.
- Không cho nhà cung cấp breached-password screening nhận plaintext.
- Không lưu password chưa hash trong DB, localStorage hoặc file tạm thiếu bảo vệ.
- Không tạo ảnh/screenshot password cho tài liệu triển khai.
- Không để password trường form được ghi bởi session replay và script bên thứ ba.

HTTPS/TLS bảo vệ password **trên đường truyền tới backend được tin cậy**, không bảo đảm endpoint đích hoặc các script cùng trang sẽ giữ bí mật nếu thiết kế sai.

### 16.3. Có cần giới hạn số lần generate?

Generator CSPRNG thường rẻ, nhưng UI/API vẫn cần:

- Hạn chế độ dài lớn bất thường gây CPU/memory/DOM DoS.
- Không cho người chưa xác thực kích hoạt vô hạn công việc KDF hoặc gửi email thông qua chức năng “generate password”.
- Rate limit những endpoint có tác dụng phụ như đăng ký, reset, cấp credential mới.
- Không đưa từng lần generate vào analytics kèm nội dung password.
- Tránh “tự động tạo lại liên tục” khi người dùng chưa lưu được password.

Một generator tốt **không cần chậm có chủ ý**; việc tính toán chậm là trách nhiệm của password KDF trong lưu/xác minh credential, không phải một yêu cầu mật mã của thao tác chọn ngẫu nhiên.

## 17. Kiểm thử password generator đúng cách

### 17.1. Những kiểm thử có ý nghĩa

| Kiểm thử | Kỳ vọng |
|---|---|
| Sinh nhiều password với độ dài hợp lệ | Mỗi kết quả đúng độ dài được yêu cầu |
| Đầu vào độ dài quá nhỏ/quá lớn | Bị từ chối theo policy, không treo |
| Đầu vào boolean/float/string thay integer | Không tự ép kiểu nguy hiểm |
| Alphabet có ký tự trùng | Bị từ chối hoặc được chuẩn hóa có kiểm soát |
| CSPRNG API không sẵn sàng | Fail closed, **không fallback sang PRNG yếu** |
| Alphabet 62 ký tự | Chỉ số sinh bằng `secrets.choice`/rejection sampling, không có modulo bias |
| Điều kiện có nhiều nhóm ký tự | Chuỗi thỏa yêu cầu, không ấn định vị trí nhóm |
| Wordlist có từ trùng hoặc quá nhỏ | Không tự công bố entropy theo kích thước sai |
| Password ASCII 24 ký tự với bcrypt legacy | Kiểm tra byte length và tương thích verifier thực tế |
| Unicode/passphrase | Create/verify nhất quán; không `trim` hoặc normalize ngầm |
| Generator trong browser | Không dùng `Math.random`; không lộ qua console/session replay |
| Gọi từ Auth backend | Không ghi password vào log/APM/message queue |
| Lưu password mới | KDF sinh salt mới, chỉ lưu encoded hash |
| Đổi password | Có step-up/chính sách session revocation, không ghi đè credential đồng thời |
| API bị gọi với hàng loạt request | Có rate limit và giới hạn tác vụ phù hợp |

### 17.2. Unit test giả lập không được thay bằng CSPRNG giả trong production

Trong unit test, có thể tiêm một **nguồn random giả** để xác minh việc bỏ byte không hợp lệ và chọn đúng alphabet. Đây là cách kiểm thử thuật toán mapping.

**Nhưng** nguồn deterministic dùng trong test không được trở thành cấu hình thực tế hoặc fallback trên môi trường production. Nếu test dùng seed cố định để tái hiện dữ liệu, chỉ được sử dụng cho fixture không phải credential thật.

### 17.3. Kiểm thử thống kê không chứng minh bảo mật mật mã

Đếm tần suất ký tự trên một tập kết quả có thể phát hiện lỗi cực đoan: ví dụ một ký tự không bao giờ xuất hiện. Nhưng:

- Một PRNG dự đoán được có thể cho phân bố ký tự rất đẹp.
- Một CSPRNG đúng có thể cho mẫu ngắn lệch tần suất do ngẫu nhiên.
- Kiểm thử chi-square đơn giản không chứng minh không thể suy ra trạng thái seed.
- Không dùng thống kê để “chứng nhận 128-bit security” nếu chưa đánh giá thuật toán, nguồn random và toàn bộ implementation.

Cần kết hợp **review thuật toán**, sử dụng API mật mã chuẩn, kiểm thử biên và kiểm tra cấu hình production. Test phải tập trung vào những điều thật sự có thể quan sát và chứng minh.

## 18. Case study: generator nhìn phức tạp nhưng dự đoán được

Một ứng dụng nội bộ có nút “Tạo mật khẩu mạnh” và dùng logic sau:

```javascript
// MÃ GIẢ SAI — TUYỆT ĐỐI KHÔNG DÙNG ĐỂ CẤP PASSWORD
function insecurePassword(userId) {
  const prefix = "Welcome!";
  const suffix = new Date().getFullYear().toString();
  return prefix + userId.toString().slice(-3) + suffix;
}
```

Chuỗi tạo ra có chữ hoa, chữ thường, dấu chấm than, chữ số và có thể dài hơn yêu cầu tối thiểu. Dashboard ghi nhận “100% mật khẩu tạo tự động đạt complexity policy”.

Nhưng đối thủ có thể biết `userId`, năm và mẫu chung. Số lượng chuỗi thực tế quá nhỏ, **không liên quan** tới entropy được công bố của một alphabet lớn.

### 18.1. Các lỗi cần nhận diện

1. Không dùng CSPRNG.
2. Thành phần quyết định chủ yếu là dữ liệu dự đoán được.
3. Password của các tài khoản có mẫu giống nhau.
4. Có nguy cơ tái sử dụng khi nhân viên tạo tài khoản mỗi năm.
5. Đánh giá chỉ dựa trên regex, không dựa trên khả năng đoán.
6. Nếu gửi password qua email onboarding, còn có nguy cơ rò rỉ kênh phân phối.
7. Nếu backend lưu SHA-256 thuần, DB leak làm dò offline rất nhanh.
8. Nếu sau khi đổi password không thu hồi session, người đã đăng nhập vẫn có thể giữ quyền.

### 18.2. Thiết kế thay thế

- Với **tài khoản nhân viên**, cân nhắc cấp một **activation link ngắn hạn, ngẫu nhiên, một lần** hoặc dùng IdP/passkey để enrollment.
- Nếu thực sự cần password mới, tạo bằng `secrets.choice`, `SecureRandom` hoặc API bảo mật tương đương, có entropy phù hợp.
- Cho người dùng lưu password riêng cho account bằng password manager thay vì gửi plaintext qua email.
- Backend chỉ lưu password hash có salt/cost phù hợp, ví dụ Argon2id khi chính sách/hạ tầng hỗ trợ.
- Không log password, không cho support đọc lại password.
- Cung cấp MFA/passkey, reset an toàn và quản lý session/revocation.
- Đo bằng test và threat model, không chỉ bằng tỷ lệ thỏa regex.

**Bài học:** khả năng **khó đoán của thuật toán tạo** quan trọng hơn việc chuỗi nhìn lạ hay chứa nhiều loại ký tự.

## 19. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Thay thế phù hợp |
|---|---|---|
| Dùng `random` Python hoặc `Math.random()` | Có thể dự đoán output từ seed/state | CSPRNG API của nền tảng |
| Seed bằng timestamp/user ID | Thu hẹp không gian bí mật | Nguồn entropy hệ điều hành |
| Lấy `randomByte % 62` | Có modulo bias | `secrets.choice`, `randomInt`, rejection sampling |
| Alphabet có ký tự trùng | Xác suất không đều | Kiểm tra tính duy nhất và tính lại entropy |
| Ép ký hiệu vào vị trí cố định | Tạo mẫu vị trí dễ dự đoán | Chọn đều trong tập hợp hợp lệ |
| Công bố `L×log2(A)` dù generator có bias | Phóng đại entropy | Tính theo phân bố/không gian sinh thực tế |
| Dùng mật khẩu dễ nhớ do người nghĩ rồi gọi là random | Không có bảo đảm lấy mẫu đều | Chọn ký tự/từ độc lập bằng CSPRNG |
| Dùng danh sách từ quá nhỏ | Số khả năng thấp | Wordlist đủ lớn, riêng biệt, kiểm toán |
| Dùng chung password cho nhiều website | Credential stuffing khi một site bị lộ | Một password riêng cho từng account |
| Email plaintext password tạm thời | Rò rỉ qua mailbox/support/log | Activation/reset token one-time khi phù hợp |
| Lưu password ngẫu nhiên bằng SHA-256 thuần | Không có chính sách KDF nhất quán, rủi ro với password yếu khác | Password KDF chuyên dụng + salt |
| Chỉ tăng entropy mà không chặn phishing | Password vẫn có thể bị đánh cắp nguyên văn | MFA/passkey, bảo vệ phiên |
| Không xem giới hạn bcrypt 72 byte | Có thể mất một phần password | Xác nhận byte length/legacy behavior, di trú phù hợp |
| Chặn paste/autofill | Gây khó cho password manager | Hỗ trợ nhập/điền mật khẩu thuận tiện |
| Ghi password vào `console.log`/trace | Tạo bản sao secret mới | Redaction và data minimization |
| Tin một biểu đồ tần suất là chứng chỉ CSPRNG | Không chứng minh khó dự đoán | Review nguồn RNG và primitive chuẩn |
| Ẩn nút password khi dùng passkey nhưng để fallback yếu | Đường yếu nhất vẫn bị khai thác | Enforce auth policy server-side và recovery phù hợp |

## 20. Checklist trước khi đưa password generator vào sản phẩm

**Thiết kế generator:**

- [ ] Dùng **CSPRNG** của nền tảng, không dùng PRNG mô phỏng hoặc timestamp seed.
- [ ] Alphabet được định nghĩa rõ và không có ký tự trùng.
- [ ] Độ dài đủ theo threat model và hỗ trợ password manager.
- [ ] Chọn ký tự/từ đều, độc lập, không có modulo bias.
- [ ] Nếu có điều kiện nhiều nhóm ký tự, phân tích không gian được chấp nhận và tránh vị trí cố định.
- [ ] Wordlist passphrase được thẩm định, đủ từ độc nhất và chọn bằng CSPRNG.
- [ ] Cấu hình không hợp lệ hoặc CSPRNG lỗi thì fail closed.
- [ ] Không tự động cắt password, mất suffix hoặc thay Unicode ngoài chính sách.

**Bảo vệ vòng đời:**

- [ ] Không log password, full hash, token hoặc password ứng viên trong telemetry.
- [ ] Password sinh ở client được lưu/điền qua password manager hoặc UI được bảo vệ.
- [ ] Đường gửi tới Auth backend dùng TLS và body phù hợp; không gửi bí mật tới bên thứ ba.
- [ ] Breached-password screening có chính sách quyền riêng tư, không gửi plaintext cho API ngoài.
- [ ] Backend dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt với salt/cost đúng.
- [ ] Password mới được hash với salt mới; verify hash cũ dùng salt/cost đã lưu.
- [ ] KDF concurrency, RAM/CPU budget và backpressure được kiểm soát.
- [ ] Đổi/reset password có reauthentication/recovery phù hợp và thu hồi session/token theo rủi ro.
- [ ] Password manager, autofill, paste, Unicode và truy cập hỗ trợ được kiểm thử.
- [ ] Nếu tạo credential tạm thời, có kênh phát hành, TTL/rotation và không gửi plaintext email theo mặc định.

**Kiểm chứng:**

- [ ] Kiểm tra chức năng/biên/khả năng tương thích bằng password **giả lập**.
- [ ] Đo không có bí mật trong request egress, access logs, APM, session replay hoặc crash dump.
- [ ] Kiểm tra alphabet/mapping và rejection sampling bằng unit test.
- [ ] Không coi tần suất ký tự đẹp là chứng minh CSPRNG an toàn.
- [ ] Kiểm tra account đã tạo có thể đăng nhập, đổi/reset và khôi phục khi mất thiết bị.
- [ ] Có hướng xử lý sự cố nếu generator từng dùng PRNG yếu hoặc làm lộ password.

## 21. Câu hỏi tự kiểm tra

1. Vì sao một mật khẩu có chữ hoa, số và ký hiệu vẫn có thể dự đoán được?
2. CSPRNG khác gì PRNG dùng cho mô phỏng? Tại sao `Math.random()` không phù hợp tạo password?
3. Với alphabet 62 ký tự và độ dài 20, entropy lý thuyết khoảng bao nhiêu bit?
4. Công thức `L×log2(A)` dựa trên những giả định nào?
5. Vì sao một alphabet chứa ký tự trùng khiến entropy không khớp độ dài string?
6. Với byte từ 0 đến 255 và alphabet 62 ký tự, phép modulo tạo bias như thế nào?
7. Rejection sampling loại những byte nào khi tính chỉ số cho 62 ký tự?
8. Python API nào nên dùng để chọn ký tự ngẫu nhiên? Node.js và browser có API nào tương ứng?
9. Vì sao không nên luôn đặt số ở cuối và ký hiệu ở đầu password do generator tạo?
10. Có thể dùng một wordlist 7.776 từ chọn đều để tính entropy của 6 từ như thế nào?
11. Vì sao passphrase dài do người dùng tự nghĩ không thể được gán entropy như passphrase chọn ngẫu nhiên?
12. Lợi ích của password manager là gì ngoài việc lưu bí mật?
13. Vì sao một password có entropy cao vẫn nguy hiểm nếu dùng lại ở nhiều dịch vụ?
14. Vì sao một password generator tạo ra chuỗi ngẫu nhiên không thay password KDF và salt?
15. Với bcrypt legacy, vì sao cần kiểm tra **72 byte** thay vì 72 ký tự?
16. Vì sao reset token có thể lưu bằng digest của token ngẫu nhiên nhưng mật khẩu người dùng vẫn phải dùng password KDF?
17. Khi nào nên dùng activation link một lần thay vì gửi mật khẩu tạm thời bằng email?
18. Tại sao `password = None` không bảo đảm password đã biến mất khỏi bộ nhớ runtime?
19. Khi kiểm thử một generator, vì sao biểu đồ tần suất ký tự không chứng minh rằng output khó dự đoán?
20. Nếu generator mạnh nhưng login không có MFA/rate limiting và support có thể đọc mật khẩu, hệ thống còn rủi ro gì?

**Ghi nhớ:** **Password generator an toàn phải dùng CSPRNG, cách lấy mẫu không thiên lệch và không gian lựa chọn đủ lớn**. Entropy không đến từ bề ngoài phức tạp hay regex; nó đến từ quá trình tạo ký tự/từ độc lập và khó dự đoán. Sau khi tạo, password cần được quản lý như một bí mật: không log, không gửi ra bên thứ ba, không dùng lại, lưu bằng password manager khi phù hợp và **chỉ lưu verifier phía server bằng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt/work factor đúng**. Các lớp phòng vệ khác như breached-password screening, MFA/passkey, rate limiting và recovery vẫn cần thiết.
