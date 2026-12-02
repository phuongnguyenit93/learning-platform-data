# Cryptographic random: tạo mật khẩu ngẫu nhiên bằng nguồn ngẫu nhiên mật mã

## 1. Cryptographic random là gì?

**Cryptographic random** là dữ liệu ngẫu nhiên được sinh bằng cơ chế được thiết kế cho mục đích mật mã, sao cho người không biết trạng thái bí mật bên trong **khó dự đoán giá trị tiếp theo**, ngay cả khi đã quan sát nhiều giá trị trước đó. Khi tạo mật khẩu, mã khôi phục, token phiên hoặc salt, hệ thống cần một **bộ sinh số ngẫu nhiên an toàn về mật mã** (*cryptographically secure random number generator*, **CSPRNG**), thay vì các hàm tiện ích chỉ phục vụ mô phỏng hoặc trò chơi.

Trong chương **Mật khẩu ngẫu nhiên**, nội dung **“Cryptographic random”** giải thích cách sinh mật khẩu có **độ khó đoán từ nguồn sinh**, cách biến byte ngẫu nhiên thành ký tự mà không tạo thiên lệch, và cách giữ bí mật được sinh ra an toàn trong toàn bộ vòng đời.

Bài thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: học cách lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Mật khẩu được tạo bằng CSPRNG **bổ sung cho** password hashing: nguồn sinh mạnh giúp mật khẩu khó đoán, còn KDF với salt và work factor phù hợp làm tốn chi phí thử đoán khi database hash bị lộ.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **CSPRNG**, bộ sinh giả ngẫu nhiên thông thường và dữ liệu chỉ **trông có vẻ ngẫu nhiên**.
- Hiểu entropy, phân phối đều, tính độc lập và ý nghĩa của các ước lượng bit an toàn.
- Sử dụng API mật mã phù hợp để sinh mật khẩu, passphrase và token.
- Tránh **modulo bias**, seed dễ đoán, shuffle không an toàn và thay đổi mật khẩu sau khi sinh làm giảm entropy.
- Thiết kế việc cấp phát/lưu mật khẩu ngẫu nhiên không ghi bí mật vào log, URL, analytics hoặc tài liệu hỗ trợ.
- Kết hợp mật khẩu ngẫu nhiên với Argon2id, bcrypt, scrypt, PBKDF2, salt, MFA và chính sách đăng nhập.

## 2. CSPRNG khác PRNG thông thường ở đâu?

Nhiều ngôn ngữ có sẵn hàm “random”. Không phải hàm nào cũng phù hợp để tạo bí mật.

| Cơ chế | Đặc tính | Dùng để tạo mật khẩu/token? |
| --- | --- | --- |
| **PRNG phục vụ mô phỏng** | Đầu ra có vẻ ngẫu nhiên nhưng trạng thái hoặc seed có thể suy đoán/tái tạo; thường tối ưu hiệu năng thống kê. | **Không.** Ví dụ: `random.random()`/Mersenne Twister, `Math.random()`. |
| **CSPRNG / DRBG được khởi tạo an toàn** | Tạo chuỗi khó dự đoán về mặt tính toán khi seed/trạng thái bí mật được bảo vệ và thuật toán phù hợp. | **Có**, qua API mật mã được nền tảng duy trì. |
| **Hàm băm mật mã** | Biến đầu vào thành digest; bản thân nó không tự tạo entropy mới. | **Không đủ** nếu đầu vào chỉ là timestamp, username hay seed dễ đoán. |
| **Nguồn entropy của hệ điều hành** | Thu thập/ước lượng dữ liệu nhiễu từ môi trường và cấp dữ liệu cho bộ sinh mật mã. | **Có**, thường nên dùng qua API chuẩn của OS/runtime. |
| **UUID hoặc timestamp** | Định danh hoặc dấu thời gian có định dạng/quy tắc riêng. | Không lấy đại một định danh bất kỳ làm mật khẩu; đánh giá đúng nguồn và số bit ngẫu nhiên nếu sử dụng. |

Điểm tinh tế: CSPRNG trong thực tế thường **cũng là bộ sinh giả ngẫu nhiên theo thuật toán xác định**, chẳng hạn *deterministic random bit generator* (DRBG). Chữ “secure” không có nghĩa máy tính tạo ra ma thuật ngẫu nhiên tuyệt đối, mà nghĩa là **đầu ra không thể bị dự đoán hiệu quả từ thông tin đối thủ có** theo giả định thuật toán, seed và trạng thái được bảo vệ.

### Mô hình đe dọa

Giả sử một dịch vụ sinh mật khẩu ban đầu cho hàng nghìn tài khoản. Kẻ tấn công có thể quan sát thời gian tạo tài khoản, biết phiên bản ứng dụng và có được vài mật khẩu mẫu (ví dụ từ tài khoản do chính mình tạo).

- Nếu ứng dụng dùng `random.seed(current_time)`, đối thủ có thể thử một khoảng seed thời gian nhỏ và tái tạo các mật khẩu.
- Nếu ứng dụng dùng `Math.random()`, không được giả định đầu ra đủ khó đoán trước một đối thủ chủ động.
- Nếu ứng dụng dùng API CSPRNG chuẩn, bảo vệ được seed/trạng thái và tạo mật khẩu đủ dài, việc dự đoán ứng viên tiếp theo khó hơn rất nhiều.
- Nếu mật khẩu ngẫu nhiên được **in ra log**, gửi email rõ hoặc để lộ qua URL, nguồn sinh tốt **không còn cứu được bí mật đã lộ**.

## 3. Entropy: không chỉ nhìn vào độ dài

**Entropy của quy trình sinh mật khẩu** mô tả độ không chắc chắn mà đối thủ phải đối mặt trước khi thấy mật khẩu. Khi mỗi ký tự được chọn **độc lập và đồng đều** từ một bảng chữ cái có `A` phần tử, chuỗi dài `L` ký tự có:

\[
N = A^L, \qquad H = \log_2(N) = L\log_2(A)\;\text{bit}.
\]

Đây là **entropy của bộ sinh theo mô hình giả định**, không phải ước lượng chắc chắn cho một mật khẩu do con người tự nghĩ ra. Nếu người dùng chọn theo thói quen hoặc bộ sinh có thiên lệch/seed dễ đoán, không được áp dụng công thức này một cách máy móc.

### Ví dụ có thể tính được

| Cách sinh | Số khả năng theo mô hình | Entropy xấp xỉ |
| --- | --- | --- |
| **16 ký tự** độc lập, đồng đều từ bảng 62 ký tự (A–Z, a–z, 0–9) | `62^16` | **95,27 bit** |
| **20 ký tự** độc lập, đồng đều từ bảng đúng 64 ký tự | `64^20` | **120 bit** |
| **16 byte** ngẫu nhiên đều, biểu diễn thành 32 ký tự hex | `2^128` | **128 bit** |
| **24 byte** ngẫu nhiên đều, biểu diễn thành 32 ký tự Base64url | `2^192` | **192 bit** |
| **6 từ** chọn độc lập từ danh sách 7.776 từ phân biệt | `7776^6` | **77,55 bit** |
| **Mã 6 chữ số** từ `000000` đến `999999` chọn đều | `10^6` | **19,93 bit** |

Với mã ngẫu nhiên dạng byte, **Base64url hoặc hex chỉ thay đổi cách biểu diễn**, không sinh thêm entropy. Chẳng hạn 16 byte ngẫu nhiên có đúng **128 bit entropy lý tưởng**, cho dù in ra 32 ký tự hex trông dài hơn 16 ký tự gốc.

Mã OTP ngắn có thể dùng trong một giao thức **có TTL, giới hạn thử và chống replay**, nhưng không nên được dùng như mật khẩu thường xuyên có thể bị thử ngoại tuyến hoặc một recovery code dài hạn mà không có kiểm soát tương xứng.

### Min-entropy và chuỗi có thiên lệch

Với một nguồn không đồng đều, số lựa chọn `A` không đủ để kết luận có `log2(A)` bit. Một đại lượng hữu ích là **min-entropy**:

\[
H_{\infty}(X) = -\log_2\left(\max_x P(X=x)\right).
\]

Nó tập trung vào xác suất của kết quả **dễ xuất hiện nhất**, phù hợp để suy nghĩ về đối thủ sẽ đoán những ứng viên có xác suất cao trước. Nếu một bộ sinh luôn ưu tiên chữ `a` hoặc chọn một trong vài mẫu có sẵn, không thể dùng bảng chữ cái lớn để tuyên bố mật khẩu mạnh.

Một bộ sinh đủ tốt cần **nguồn CSPRNG phù hợp**, **cách ánh xạ không tạo thiên lệch** và **mật khẩu được tạo đủ dài**. Ba điều kiện này liên quan nhưng không thay thế nhau.

## 4. Ngẫu nhiên về mặt mật mã được tạo như thế nào?

Nhiều hệ điều hành cung cấp nguồn sinh ngẫu nhiên mật mã thông qua API như `getrandom` hoặc bộ sinh ngẫu nhiên được hệ điều hành quản lý. Runtime tin cậy dùng các API đó để đưa ra `secrets` của Python, `crypto` của Node.js, `crypto/rand` của Go hoặc `crypto.getRandomValues()` trên trình duyệt hiện đại.

```mermaid
flowchart TD
    A["Nguồn entropy/OS randomness"] --> B["Bộ sinh mật mã/DRBG của nền tảng"]
    B --> C["API chuẩn: secrets / crypto / crypto-rand"]
    C --> D["Lấy byte hoặc số nguyên ngẫu nhiên đều"]
    D --> E["Ánh xạ không thiên lệch sang ký tự/từ"]
    E --> F["Mật khẩu ngẫu nhiên có đủ độ dài"]
    F --> G["Kênh cấp phát bí mật và password manager"]
    G --> H["Password KDF + salt mới khi lưu trên server"]
```

Hệ thống vận hành phải bảo vệ cả hai đầu:

1. **Đầu sinh:** API mật mã đúng, seed/trạng thái do nền tảng quản lý, không đưa seed từ thời gian hoặc user input dễ đoán.
2. **Đầu tiêu thụ:** không làm lộ password qua console, telemetry, request URL, crash report, email không phù hợp hoặc lưu trữ tạm ngoài kiểm soát.

### Đừng tự “tăng độ ngẫu nhiên” bằng mẹo ghép dữ liệu

Những cách như `SHA256(Date.now() + process_id)`, băm username với timestamp hoặc XOR kết quả của hai nguồn không được đánh giá **không chứng minh entropy cao**. Hàm băm mật mã có thể biến đầu vào thành digest trông ngẫu nhiên, nhưng nếu có một triệu khả năng timestamp/seed, đối thủ có thể thử đúng một triệu ứng viên.

Nếu cần nguồn ngẫu nhiên được chứng nhận hoặc yêu cầu tuân thủ cụ thể, tổ chức phải đánh giá **nền tảng, môi trường, cấu hình và tiêu chuẩn DRBG/entropy source liên quan**. Không tự viết thuật toán ngẫu nhiên mật mã chỉ để tránh dùng thư viện tiêu chuẩn.

## 5. Python: sử dụng secrets để sinh mật khẩu

Trong Python, module **`secrets`** được thiết kế cho việc tạo bí mật xác thực; `random` chủ yếu dành cho mô phỏng và các tác vụ không phải bảo mật.

### 5.1. Mật khẩu từ bảng ký tự 64 phần tử

```python
import secrets
import string

ALPHABET = string.ascii_letters + string.digits + "-_"
assert len(ALPHABET) == 64


def generate_password(length: int = 20) -> str:
    # Khoảng 16..128 chỉ là ví dụ giới hạn API cấp phát này,
    # không phải chính sách độ dài bắt buộc cho mọi tài khoản.
    if type(length) is not int or not 16 <= length <= 128:
        raise ValueError("invalid_password_length")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


# Mỗi ký tự có 64 lựa chọn được chọn đồng đều theo secrets.choice.
# 20 ký tự độc lập -> 20 * log2(64) = 120 bit theo mô hình.
generated = generate_password(20)
assert len(generated) == 20
assert all(char in ALPHABET for char in generated)
# KHÔNG print(generated), không log hoặc đưa vào analytics.
```

**Vì sao đúng?** `secrets.choice` sử dụng bộ sinh phù hợp cho mục đích mật mã và lấy mẫu một phần tử từ danh sách/chuỗi. Với bảng chữ cái 64 phần tử, mỗi ký tự có **6 bit entropy lý tưởng** nếu được chọn độc lập. Không cần tự viết seed, không dùng `random.choice`.

**Giới hạn:** đoạn mã trên chỉ sinh mật khẩu; nó **không** kiểm tra breach list, chính sách riêng của dịch vụ, khả năng nhập của người dùng, lưu hash hoặc tạo phiên. Một dịch vụ chỉ cho phép một số ký tự có thể buộc bạn dùng bảng khác; không được âm thầm biến đổi mật khẩu sau khi sinh mà vẫn giữ nguyên tuyên bố entropy.

### 5.2. Sinh token ngẫu nhiên dạng byte

Khi không cần người dùng nhớ mật khẩu, sinh một token ngẫu nhiên đủ dài thường đơn giản hơn:

```python
import secrets

raw = secrets.token_bytes(24)  # 24 byte = 192 bit ngẫu nhiên lý tưởng.
url_safe = secrets.token_urlsafe(24)  # Base64url của 24 byte.
hex_token = secrets.token_hex(16)  # 16 byte -> 32 hex chars, 128 bit.

assert len(raw) == 24
assert len(url_safe) == 32
assert len(hex_token) == 32
```

Các token được sinh **độc lập** và chỉ để minh họa. **Không xuất ba giá trị này ra log**. `token_urlsafe(24)` có thể dùng làm vật liệu bí mật trong một thiết kế recovery/token hoàn chỉnh, nhưng **độ ngẫu nhiên không tự mang lại TTL, quyền hạn, chống replay, lưu verifier hay khả năng thu hồi**. Các thuộc tính đó phải được triển khai riêng.

### 5.3. Khi dịch vụ đòi ít nhất một ký tự thuộc mỗi nhóm

Đôi khi chính sách legacy yêu cầu có chữ thường, chữ hoa, chữ số và ký hiệu. Một cách đơn giản nhưng cần thận trọng là **sinh toàn bộ mật khẩu từ phân phối đều rồi loại ứng viên không đạt**, thay vì ép nhóm ký tự ở vị trí đầu và shuffle bằng PRNG thường.

```python
import secrets
import string

ALPHABET = string.ascii_letters + string.digits + "-_"


def satisfies_legacy_rule(password: str) -> bool:
    return (
        any(c in string.ascii_lowercase for c in password)
        and any(c in string.ascii_uppercase for c in password)
        and any(c in string.digits for c in password)
        and any(c in "-_" for c in password)
    )


def generate_legacy_compliant(length: int = 20) -> str:
    if type(length) is not int or not 16 <= length <= 128:
        raise ValueError("invalid_password_length")
    for _ in range(256):  # Giới hạn vận hành cho ví dụ.
        candidate = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if satisfies_legacy_rule(candidate):
            return candidate
    raise RuntimeError("unable_to_satisfy_password_policy")
```

Nếu từng chuỗi độ dài `L` ban đầu được tạo đồng đều, **rejection sampling** giữ phân phối đồng đều trên tập các chuỗi **đạt rule**, với giả định việc lấy mẫu đủ lần và cách trả lỗi không tiết lộ bí mật. Tuy nhiên, **entropy không còn chính xác `L log2(64)`** sau khi bị giới hạn vào một tập con; phải tính theo kích thước tập hợp lệ nếu cần cam kết định lượng.

Nhiều hướng dẫn mật khẩu hiện đại **không khuyến khích ép kiểu kết hợp ký tự phức tạp tùy tiện**. Thường có lợi hơn khi hỗ trợ mật khẩu dài, password manager, dán mật khẩu và kiểm tra blocklist các mật khẩu phổ biến/đã lộ. Mẫu trên dùng để hiểu cách đáp ứng một **ràng buộc legacy**, không phải khuyến nghị chính sách mặc định.

## 6. Tránh modulo bias khi ánh xạ byte thành ký tự

Một byte ngẫu nhiên đều có **256 khả năng** (`0..255`). Nếu muốn chọn một chữ số `0..9` bằng cách lấy `byte % 10`, phép chia 256 cho 10 cho:

```text
256 = 25 * 10 + 6

byte % 10:
  kết quả 0..5: mỗi kết quả nhận 26 giá trị byte
  kết quả 6..9: mỗi kết quả nhận 25 giá trị byte
```

Vậy phân phối đầu ra **bị thiên lệch**, dù byte gốc được sinh bởi CSPRNG. Với bảng chữ cái không phải ước của (256), dùng toán tử `%` trực tiếp trên byte có thể tạo lỗi tương tự.

### Rejection sampling không thiên lệch

Ý tưởng là chỉ nhận những byte thuộc một miền có kích thước chia hết cho số lựa chọn, rồi mới dùng modulo:

```text
A = 10
limit = 256 - (256 % A) = 250

lấy byte ngẫu nhiên:
  nếu byte >= 250: bỏ, lấy lại
  nếu byte < 250: chỉ số = byte % 10

250 giá trị chấp nhận được / 10 = đúng 25 cách cho mỗi chữ số.
```

Không cần tự viết kỹ thuật này trong Python khi có `secrets.randbelow(A)` hoặc `secrets.choice`; những API này được xây dựng để chọn giá trị ngẫu nhiên an toàn trong miền cần thiết.

```python
import secrets

def secure_decimal_digit() -> str:
    return str(secrets.randbelow(10))

def secure_index(size: int) -> int:
    if type(size) is not int or size <= 0:
        raise ValueError("invalid_domain")
    return secrets.randbelow(size)
```

**Không đồng nhất “một chút modulo bias” với việc mọi password dùng modulo đều dễ bị bẻ ngay lập tức.** Mức độ ảnh hưởng phụ thuộc số lần chọn, kích thước bảng chữ cái và mô hình tấn công. Nhưng khi cần thiết kế đúng, **không có lý do dùng phép lấy mẫu thiên lệch** nếu API chuẩn đã cung cấp lựa chọn an toàn.

## 7. JavaScript: Web Crypto và Node.js thay cho Math.random

### 7.1. Trình duyệt: crypto.getRandomValues

`Math.random()` không được thiết kế làm nguồn bí mật. Với ứng dụng web cần sinh mật khẩu phía client, có thể dùng **Web Crypto**:

```javascript
// Ví dụ chạy trong trình duyệt hiện đại hỗ trợ Web Crypto.
const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

function randomIndex(size) {
  if (!Number.isSafeInteger(size) || size < 1 || size > 256) {
    throw new Error("invalid_alphabet_size");
  }

  // Từ 256 byte, chỉ nhận miền có số phần tử chia hết cho size.
  const limit = 256 - (256 % size);
  while (true) {
    const sample = new Uint8Array(1);
    crypto.getRandomValues(sample);
    if (sample[0] < limit) {
      return sample[0] % size;
    }
  }
}

function generatePassword(length = 20) {
  if (!Number.isSafeInteger(length) || length < 16 || length > 128) {
    throw new Error("invalid_password_length");
  }
  let output = "";
  for (let i = 0; i < length; i++) {
    output += ALPHABET[randomIndex(ALPHABET.length)];
  }
  return output;
}

const password = generatePassword();
// Dùng password trong luồng bảo mật, không console.log(password).
```

Với bảng 64 ký tự, `256 % 64 = 0`, nên byte nào cũng hợp lệ. Hàm `randomIndex` được viết tổng quát để minh họa **rejection sampling** khi kích thước bảng khác.

**Đây chỉ là bộ sinh**: ứng dụng thực cần bảo vệ state, clipboard, analytics/session replay, trình duyệt/extension và việc gửi mật khẩu qua TLS. Đừng để bí mật trong URL hoặc `localStorage` không có lý do. Với môi trường web, cần xem xét **secure context, threat model của JavaScript trên trang, third-party scripts và XSS**; Web Crypto không thể bảo vệ mật khẩu khỏi mã độc chạy cùng quyền trong trang.

### 7.2. Node.js: crypto.randomInt

Node.js cung cấp `crypto.randomInt` để lấy số nguyên trong miền mà không dựa vào `Math.random()`:

```javascript
import { randomInt, randomBytes } from "node:crypto";

const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

function newPassword(length = 20) {
  if (!Number.isSafeInteger(length) || length < 16 || length > 128) {
    throw new Error("invalid_password_length");
  }
  let result = "";
  for (let i = 0; i < length; i++) {
    result += ALPHABET[randomInt(ALPHABET.length)];
  }
  return result;
}

const token = randomBytes(24); // 192 bit ngẫu nhiên lý tưởng.
const candidate = newPassword();
// Không log candidate hoặc token.
```

`randomInt` của Node được thiết kế để **tránh modulo bias** cho miền số nguyên hợp lệ. `randomBytes` trả về byte, không tự gắn account, thời hạn hoặc chính sách một lần. Không dùng `randomInt(0, 999999)` mà thiếu kiểm soát để tạo token khôi phục dài hạn: miền giá trị quá nhỏ nếu đối thủ có thể thử hoặc quan sát verifier.

## 8. Passphrase ngẫu nhiên: chọn từ từ điển đã được kiểm soát

Một **passphrase** là chuỗi nhiều từ, có thể dễ nhập và nhớ hơn một chuỗi ký hiệu hoàn toàn ngẫu nhiên. Nó chỉ có entropy theo công thức đơn giản khi **mỗi từ được chọn ngẫu nhiên và độc lập từ danh sách có kích thước đã biết**.

Ví dụ bộ từ `7.776 = 6^5` từ phân biệt tương tự cách dùng năm lần tung xúc xắc sáu mặt để chọn một từ. Khi chọn **6 từ độc lập**, entropy lý tưởng:

\[
H = 6\log_2(7776) \approx 77.55\text{ bit}.
\]

Đấu nối từ bằng dấu gạch nối hoặc khoảng trắng cố định **không tăng entropy**; giá trị bảo mật đến từ sự lựa chọn từ, không phải ký tự phân cách.

```python
import secrets
from collections.abc import Sequence


def generate_passphrase(wordlist: Sequence[str], word_count: int = 6) -> str:
    if len(wordlist) != 7776 or len(set(wordlist)) != len(wordlist):
        raise ValueError("expected_7776_distinct_words")
    if type(word_count) is not int or not 5 <= word_count <= 12:
        raise ValueError("invalid_word_count")
    selected = [
        wordlist[secrets.randbelow(len(wordlist))]
        for _ in range(word_count)
    ]
    return "-".join(selected)

# Cần truyền wordlist 7.776 từ đã được kiểm tra nguồn gốc,
# khả năng nhập/hiển thị và tính độc nhất. Không có wordlist
# thực trong ví dụ này nên không chạy hàm để tạo mật khẩu thật.
```

**Lưu ý về từ điển:**

- Không dùng tùy tiện một danh sách 7.776 từ **phổ biến nhất** theo thứ tự tự suy, rồi tự biến tấu để thêm “tính ngẫu nhiên”. Bộ từ phải có số phần tử xác định, không trùng, ổn định và phù hợp khả năng nhập/đọc.
- Nếu loại từ khó nhớ hoặc sửa một phần passphrase sau khi sinh, **không thể giữ nguyên ước lượng 77,55 bit** khi không phân tích quy tắc lựa chọn/sửa.
- Không chọn những từ “có liên quan” đến sở thích, tên riêng hay câu chuyện cá nhân rồi xem là độc lập.
- Độ dài tính bằng **từ** không trực tiếp so sánh với độ dài tính bằng **ký tự**; chính sách server vẫn cần hỗ trợ nhập chuỗi đủ dài.

### Mật khẩu sinh tự động khác mật khẩu do người dùng tự đặt

Không thể suy entropy của mật khẩu người dùng từ việc nó có 20 ký tự và chứa đủ chữ hoa, số, ký hiệu. Những biến thể theo mùa/năm, tên dịch vụ hoặc mẫu bàn phím có thể có xác suất cao hơn nhiều so với chuỗi do CSPRNG tạo đồng đều.

Khuyến khích **password manager** sinh mật khẩu dài, độc nhất cho mỗi dịch vụ. Với người muốn tự nhớ, passphrase chọn từ một bộ từ chuẩn bằng CSPRNG/dice thực sự ngẫu nhiên có thể là phương án phù hợp, miễn đáp ứng chính sách ứng dụng và không bị chỉnh lại theo mẫu dễ đoán.

## 9. Tại sao “seed mạnh” và môi trường chạy quan trọng?

CSPRNG cần trạng thái khởi tạo đủ bí mật và được quản lý đúng. Trong ứng dụng thông thường, **giao việc khởi tạo và reseed cho hệ điều hành/thư viện được bảo trì** thay vì tự thiết lập seed.

### Những tình huống cần đặc biệt chú ý

| Tình huống | Rủi ro tiềm ẩn | Cách xử lý |
| --- | --- | --- |
| Dùng seed từ timestamp/PID để “tái lập kết quả” | Đối thủ đoán seed trong khoảng nhỏ. | Dùng API CSPRNG không cho ứng dụng chọn seed dễ đoán. |
| Boot trên thiết bị nhúng rất ít entropy | Trạng thái ban đầu có thể yếu nếu nền tảng không bảo đảm nguồn entropy. | Dùng OS/firmware có hỗ trợ randomness an toàn, kiểm thử nền tảng và tài liệu nhà sản xuất. |
| Clone VM/snapshot từ trạng thái bộ sinh | Hai bản sao có nguy cơ lặp trạng thái nếu OS/runtime quản lý fork/snapshot kém. | Dùng OS/runtime hiện đại với cơ chế reseed/entropy phù hợp; đánh giá snapshot và vòng đời container. |
| Tự viết DRBG trong ứng dụng | Sai seed, nonce, reseed, state compromise hoặc kiểm thử. | Dùng primitive/library đã được đánh giá, chỉ tự xây khi có yêu cầu đặc thù và review mật mã. |
| Sinh mật khẩu từ cùng một seed test cố định | Mọi tài khoản có thể nhận chuỗi dự đoán được. | Chỉ cho phép RNG deterministic trong bài test, không trong build/deploy production. |
| Chia sẻ trạng thái PRNG qua process/thread không an toàn | Race hoặc lặp kết quả theo triển khai. | Sử dụng API thread-safe theo tài liệu của nền tảng, không quản lý state tự phát. |

Không tự suy rằng **container làm RNG yếu đi** hoặc mọi VM clone đều sinh trùng mật khẩu. Các hệ điều hành hiện đại có thiết kế xử lý nhiều tình huống này; rủi ro phụ thuộc phiên bản, cấu hình và môi trường. Điểm thực hành là **dùng nguồn OS CSPRNG, cập nhật nền tảng và kiểm thử đặc thù hạ tầng** thay vì tự pha trộn seed thủ công.

## 10. Cryptographic random trong hệ thống password hashing

Một mật khẩu sinh bằng CSPRNG chỉ là **đầu vào tốt**. Khi được dùng làm thông tin đăng nhập, server vẫn phải bảo vệ:

```mermaid
flowchart TD
    A["Password manager sinh password bằng CSPRNG"] --> B["Người dùng gửi qua HTTPS"]
    B --> C["Kiểm tra chính sách/breached-password list"]
    C --> D["Sinh salt ngẫu nhiên mới bằng CSPRNG"]
    D --> E["Argon2id / scrypt / bcrypt / PBKDF2"]
    E --> F["Lưu hash record: algorithm + params + salt + digest"]
    F --> G["Lúc login: verify với salt/params từ record"]
    G --> H["Rate limit, MFA, session policy"]
```

### Mật khẩu và salt đều dùng RNG, nhưng có vai trò khác nhau

| Dữ liệu | Sinh như thế nào? | Cần giữ bí mật? | Mục đích |
| --- | --- | --- | --- |
| **Mật khẩu người dùng** | Có thể do password manager dùng CSPRNG hoặc người dùng tự chọn. | **Có**, từ đầu đến cuối. | Bí mật xác thực. |
| **Salt** | CSPRNG, riêng cho mỗi lần hash mới. | **Không**, thường lưu cùng hash. | Ngăn các record có cùng password có cùng hash; hạn chế tái sử dụng tính toán giữa tài khoản. |
| **Pepper** | Bí mật được tạo/quản lý an toàn theo kiến trúc; không đặt cùng DB hash. | **Có**. | Lớp bí mật bổ sung nếu triển khai đúng. |
| **Password hash record** | KDF(password, salt, cost), có metadata. | Không phải plaintext nhưng **rất nhạy cảm**, cần bảo vệ khỏi rò rỉ. | Xác minh mật khẩu và làm chậm offline guessing. |
| **Reset/recovery token** | CSPRNG đủ entropy, gắn tài khoản/mục đích. | **Có**; thường dùng một lần. | Cho phép một hành động recovery hạn chế. |

**Salt không phải mật khẩu**, và **không cần** dùng mật khẩu làm seed để sinh salt. Salt nên được sinh độc lập; mỗi lần thay mật khẩu hoặc rehash phải dùng salt mới theo API KDF.

### Hashing không phải mã hóa

Không nên lưu mật khẩu sinh ngẫu nhiên bằng mã hóa hai chiều chỉ vì muốn hiện lại mật khẩu cho người dùng. Thông thường, server chỉ cần **verifier**. Password manager của người dùng có thể lưu bí mật bằng cơ chế mã hóa và khóa riêng của nó; đó là bài toán khác với server-side password hashing.

### Khi đổi hoặc nâng cấp mật khẩu

- **Verify** bằng salt/thuật toán/cost của record đã lưu; không tự tạo salt mới rồi so sánh hai chuỗi hash.
- Nếu cần **rehash**, chỉ tạo hash mới khi có mật khẩu gốc vừa được xác minh, sử dụng cost và salt mới, cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời.
- Mật khẩu dài hoặc passphrase Unicode cần được xử lý nhất quán qua UTF-8; không `trim`, lowercase, normalize hay cắt ngầm nếu quy tắc lúc tạo hash không yêu cầu.
- Với **bcrypt**, một số triển khai có giới hạn **72 byte** hoặc hành vi legacy đặc biệt. Chọn chính sách và thư viện phù hợp, không để password manager sinh chuỗi dài rồi backend **âm thầm truncate**.
- CSPRNG không giúp gì nếu người dùng đặt cùng mật khẩu ở nhiều dịch vụ; cần **bí mật độc nhất cho mỗi tài khoản/dịch vụ**.

## 11. Ràng buộc sản phẩm và trải nghiệm người dùng

Ngẫu nhiên tốt phải **có thể sử dụng được**. Nếu ứng dụng cấm dán mật khẩu, giới hạn 12 ký tự hoặc không chấp nhận password manager, người dùng có thể chọn những biến thể dễ nhớ nhưng dễ đoán.

Một chính sách thân thiện với mật khẩu ngẫu nhiên nên:

- Cho phép **mật khẩu dài** (với giới hạn chống DoS được công bố và xử lý phù hợp), hỗ trợ ký tự hợp lý và **không tự cắt** đầu vào.
- Cho phép **paste/autofill** từ password manager; hỗ trợ luồng đăng nhập và đổi mật khẩu nhất quán.
- Không yêu cầu thay mật khẩu theo lịch vô cớ; khi có dấu hiệu lộ, hỗ trợ đổi mật khẩu và kiểm soát phiên/MFA.
- Kiểm tra **breached/common passwords** ở lúc đăng ký, đổi hoặc reset theo chính sách, nhưng không gửi plaintext qua dịch vụ ngoài chưa được đánh giá.
- Tránh ép ký tự đặc biệt nếu không có lý do; với hệ thống legacy còn rule phức tạp, sinh mật khẩu đáp ứng rule mà không dùng nguồn yếu.
- Không tự gửi mật khẩu đã tạo qua email, thông báo push hoặc log; nếu cấp mật khẩu tạm, phải có cơ chế hạn chế hiệu lực và buộc chuyển sang bí mật mới theo policy.

### Mật khẩu ngẫu nhiên có cần ghi lại để hỗ trợ người dùng?

**Không ghi mật khẩu dạng rõ** vào nhật ký và không gửi cho hỗ trợ viên. Nếu hệ thống sinh mật khẩu:

1. Sinh bằng CSPRNG qua API tin cậy.
2. Hiển thị cho **đúng chủ thể qua phiên/kênh được bảo vệ**, hoặc giao cho password manager lưu.
3. Tránh copy sang analytics, crash reports, session replay hay URL.
4. Server chỉ lưu hash record nếu đó là mật khẩu đăng nhập.
5. Khi người dùng làm mất mật khẩu, thực hiện **reset/recovery**, không giải mã mật khẩu từ DB.

Với tài khoản người dùng, thông thường **để người dùng/password manager tự tạo mật khẩu** tốt hơn việc server cấp rồi gửi plaintext qua kênh dễ rò rỉ.

## 12. Kiểm thử bộ sinh mật khẩu: điều gì chứng minh được?

Một vài lần chạy chương trình cho kết quả trông “rất ngẫu nhiên” **không chứng minh** bộ sinh an toàn về mặt mật mã. Cần kiểm tra nguồn API, ánh xạ đầu ra, kiểm soát mã và cấu hình production.

| Nhóm kiểm thử | Câu hỏi | Kết quả mong muốn |
| --- | --- | --- |
| **Nguồn RNG** | Có dùng `secrets`, Web Crypto, Node `crypto` hoặc OS CSPRNG được hỗ trợ? | Không có `random.random()`, `Math.random()` hay seed từ timestamp trong đường sinh bí mật. |
| **Độ dài/charset** | Output có đúng chiều dài và ký tự được phép? | Không cắt/đổi chuỗi sau sinh mà không kiểm soát. |
| **Phân phối** | Lấy mẫu index bằng phương pháp không modulo bias? | `secrets.choice`/`randbelow`/`randomInt` hoặc rejection sampling đúng. |
| **Đường lỗi** | RNG/API lỗi, length sai, rule bất khả thi? | Từ chối an toàn; không fallback sang nguồn yếu. |
| **Tương thích hệ thống** | Unicode, whitespace, giới hạn byte, bcrypt legacy có nhất quán? | Mật khẩu giữ nguyên nghĩa qua đăng ký/đăng nhập. |
| **Bí mật trong log** | Có password trong console, APM, request log, crash report? | Không chứa giá trị bí mật ở bất kỳ đường nào. |
| **Tạo và lưu hash** | Salt được sinh mới? Thuật toán/cost đúng? | Hash record có salt riêng và xác minh bằng verifier. |
| **Rate limit/recovery** | Token hoặc password mới có thể bị thử vô hạn? | Giới hạn thử, TTL/single-use khi thích hợp, MFA theo policy. |
| **Vận hành** | Container/VM/OS có RNG ổn định và được cập nhật? | Sử dụng runtime và OS đã được đánh giá; không tự seed yếu. |

### Ví dụ unit test có ích

```python
def test_password_generator_shape():
    generated = generate_password(20)
    assert len(generated) == 20
    assert set(generated) <= set(ALPHABET)


def test_invalid_length_is_rejected():
    try:
        generate_password(0)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid length should fail")
```

Các test này chỉ kiểm tra **shape/validation**, không chứng minh entropy hoặc kháng dự đoán. Việc sinh hàng nghìn mật khẩu rồi đếm tần suất có thể phát hiện lỗi thô nhưng **không thay thế** đánh giá primitive mật mã, thư viện, seed và threat model.

### Deterministic RNG trong test

Với code có nhiều nhánh cần test lặp lại, có thể **inject một RNG giả chỉ trong phạm vi test** để tạo kết quả cố định. Nhưng ứng dụng production phải được ràng buộc với CSPRNG thật, không được bật `TEST_SEED` bằng biến môi trường tùy ý trong triển khai.

Kiểm tra build/configuration để không có nhánh:

```python
# KHÔNG ĐƯỢC dùng trong production để tạo mật khẩu:
import random
random.seed(12345)
candidate = "".join(random.choice("abcdef012345") for _ in range(20))
```

Một vài output “khác nhau” sau khi đổi seed **không biến PRNG thường thành CSPRNG**.

## 13. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Dùng `Math.random()` hoặc `random.random()` cho password. | Không có bảo đảm chống dự đoán như CSPRNG. | Dùng Web Crypto/Node crypto/Python secrets. |
| Seed PRNG bằng timestamp rồi băm SHA-256. | Không tạo thêm entropy; seed có thể thử hết. | Lấy byte từ CSPRNG hệ điều hành. |
| Dùng `byte % A` với `A` không chia hết 256. | Một số ký tự xuất hiện nhiều hơn. | Dùng `randbelow`, `randomInt` hoặc rejection sampling. |
| Tin rằng chuỗi 32 ký tự hex có 32 × 8 = 256 bit. | Hex chỉ có 16 giá trị/ký tự, tối đa 4 bit mỗi ký tự. | Tính entropy từ **byte nguồn** và quy trình sinh. |
| Sinh mật khẩu dài rồi tự thêm năm/sinh nhật. | Thay đổi cấu trúc có thể tạo mẫu đoán được. | Giữ toàn bộ bí mật ngẫu nhiên hoặc đánh giá lại phân phối. |
| Sinh 6 từ bằng cách chọn những từ “liên quan” nhau. | Không độc lập/đồng đều, entropy thực thấp. | Chọn từ bằng CSPRNG từ wordlist xác định. |
| Cấm paste và chỉ cho 12 ký tự. | Khuyến khích mật khẩu ngắn, dễ nhớ/dễ đoán. | Hỗ trợ password manager và độ dài đủ dùng. |
| Dùng SHA-1/MD5(password) để lưu vì password đã ngẫu nhiên. | Tạo điểm yếu nếu password yếu hơn dự kiến hoặc nguồn bị lỗi; không hỗ trợ chuyển đổi chính sách. | Luôn dùng password KDF chuẩn và salt riêng. |
| Dùng cùng một salt cố định cho mọi người. | Các record cùng password có cùng kết quả và có thể tái sử dụng phép đoán. | CSPRNG sinh salt mới cho mỗi record. |
| Cho rằng salt phải bí mật giống password. | Nhầm vai trò, dễ xây định dạng thiếu metadata. | Lưu salt cùng hash, bảo vệ record nhạy cảm. |
| Dùng một OTP 6 chữ số như token dài hạn không giới hạn thử. | Chỉ khoảng 20 bit, rất ít so với token ngẫu nhiên dài. | Token entropy cao hoặc OTP có TTL/rate limit chặt. |
| Log mật khẩu để kiểm tra “có random không”. | Làm lộ bí mật và tạo bản sao khó xóa. | Log metadata/metric, test với dữ liệu giả. |
| Bỏ qua lỗi RNG rồi fallback về timestamp. | Biến sự cố thành mật khẩu dự đoán được. | Fail closed, xử lý lỗi vận hành. |
| Dùng `password[:72]` để tương thích bcrypt mà không xét byte. | Cắt ký tự khác cắt byte, có thể tạo trùng ngoài ý muốn. | Dùng policy/semantics thư viện rõ ràng, xử lý migration legacy. |
| Chỉ test “1000 mẫu không trùng”. | Không chứng minh CSPRNG hoặc entropy đủ. | Review API, ánh xạ, threat model và test hệ thống. |

## 14. Tình huống thực hành

**Tình huống A — Sinh password từ số mili giây hiện tại.** Dịch vụ ghép username và timestamp rồi băm SHA-256, lấy 12 ký tự đầu làm password.

*Phân tích:* Digest nhìn giống ngẫu nhiên nhưng entropy của đầu vào có thể cực thấp. Nếu username và thời gian tạo đoán được, đối thủ có thể thử các timestamp. Cần sinh từ OS CSPRNG và không giới hạn đầu ra theo một quy tắc seed yếu.

**Tình huống B — Chuỗi 20 ký tự từ bảng 64 ký tự, chọn bằng secrets.choice.** Bộ sinh sử dụng bảng độc nhất 64 ký tự, mỗi lần chọn độc lập.

*Phân tích:* Theo mô hình lý tưởng có `20 × 6 = 120 bit` entropy. Đây là entropy của **cách sinh**, không phải bảo đảm khi password bị gửi vào log hoặc người dùng dùng lại cùng chuỗi ở nhiều dịch vụ.

**Tình huống C — Sinh một ký tự bằng `os.urandom(1)[0] % 10`.** Hệ thống chọn chữ số ngẫu nhiên bằng modulo trực tiếp.

*Phân tích:* Dù byte đầu vào từ CSPRNG, kết quả 0–5 có nhiều tiền ảnh hơn 6–9, nên có bias. Dùng `secrets.randbelow(10)` hoặc rejection sampling để mọi chữ số có xác suất bằng nhau.

**Tình huống D — Người dùng cần một passphrase dễ nhớ.** Ứng dụng cho chọn 6 từ từ wordlist 7.776 từ nhưng bỏ các từ “không hợp ý” rồi chọn lại.

*Phân tích:* Nếu việc chọn lại theo sở thích phụ thuộc từ/mẫu, tập kết quả không còn phân phối đều như ban đầu. Có thể khuyến khích dùng password manager hoặc áp dụng quy trình sinh lại **toàn bộ** passphrase với quy tắc được thiết kế rõ ràng, và cần đánh giá lại entropy nếu có lọc.

**Tình huống E — Mã khôi phục 6 chữ số được lưu bằng SHA-256.** Nhóm kỹ thuật cho rằng hash dài 64 ký tự hex đủ mạnh.

*Phân tích:* Có tối đa một triệu mã đầu vào, tức khoảng 19,93 bit. Hash nhanh không tạo thêm entropy. Dùng token random dài cho recovery code cất giữ lâu dài, hoặc áp dụng một giao thức OTP ngắn với TTL, số lần thử, rate limit và single-use nghiêm ngặt.

**Tình huống F — VM dùng snapshot chứa trạng thái RNG cũ.** Đội vận hành lo rằng khởi động nhiều bản sao sẽ tạo cùng password.

*Phân tích:* Đây là một rủi ro cần đánh giá theo OS/hypervisor/runtime cụ thể, không suy đoán mọi VM đều lỗi. Dùng nguồn randomness của nền tảng hiện đại, cập nhật và kiểm thử behavior clone/fork, tránh tự triển khai PRNG có seed cố định trong image.

**Tình huống G — Password manager sinh chuỗi dài 40 ký tự, backend dùng bcrypt legacy.** Backend cũ âm thầm cắt 72 byte và lưu hash.

*Phân tích:* Với ký tự ASCII, 40 byte chưa chạm 72 byte, nhưng với Unicode một ký tự có thể chiếm nhiều byte và policy/encoding có thể gây khác biệt. Không kết luận an toàn dựa trên số ký tự; cần xem semantics thư viện, kiểm thử và di chuyển dần sang cấu hình được hỗ trợ.

**Tình huống H — Frontend dùng crypto.getRandomValues nhưng có script analytics không đáng tin.** Script có quyền đọc state form và gửi password về hệ thống khác.

*Phân tích:* Nguồn sinh vẫn có thể đúng, nhưng bí mật bị lộ **sau khi sinh**. Cần hạn chế script bên thứ ba, chính sách CSP, chống XSS, tránh form capture và kiểm tra SDK giám sát.

### Ma trận kiểm thử trước triển khai

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Bộ sinh Python dùng `secrets.choice` | Mật khẩu đạt độ dài và alphabet, không có seed tự tạo. |
| Bộ sinh JS dùng Web Crypto | Không dùng `Math.random()`; không gây bias khi alphabet thay đổi. |
| Sinh token 24 byte | Đúng 192 bit vật liệu ngẫu nhiên lý tưởng, Base64url chỉ là encoding. |
| Phát sinh lỗi RNG/độ dài | Fail closed, không fallback nguồn yếu. |
| Bảng chữ cái trùng ký tự hoặc rỗng | Phát hiện/sửa trước khi tính entropy hoặc sử dụng. |
| Ràng buộc legacy có nhiều nhóm ký tự | Không dùng shuffle PRNG yếu; rejection sampling và giới hạn retry được kiểm soát. |
| Ký tự Unicode, dấu cách, byte limit | Đăng ký và verify không sửa/truncate password khác nhau. |
| Server-side password hashing | Salt riêng, KDF/cost đúng; verifier dùng salt trong record. |
| Password manager autofill/paste | Hoạt động và không đưa password vào analytics/session replay. |
| Thử đăng nhập sai nhiều lần | Rate limit/MFA có hiệu lực; không lấy entropy cao làm lý do tắt phòng thủ khác. |
| Kiểm thử với mật khẩu canary giả | Không xuất hiện trong log, trace, error tracker, URL, email. |
| Cấp token/reset code | Có scope/TTL/single-use và giới hạn thử ngoài RNG. |

## 15. Checklist thực hành cryptographic random

- [ ] Chọn API CSPRNG được runtime/OS duy trì: `secrets`, `crypto.randomInt`, `crypto.getRandomValues` hoặc tương đương.
- [ ] Không sử dụng `Math.random()`, `random.random()`, seed timestamp hoặc hash của seed dễ đoán để tạo bí mật.
- [ ] Xác định số bit ngẫu nhiên/entropy cần thiết từ mô hình sinh; không suy từ số ký tự hiển thị.
- [ ] Với lựa chọn ký tự/từ, dùng lấy mẫu không thiên lệch: `choice`, `randbelow`, `randomInt` hoặc rejection sampling.
- [ ] Chọn độ dài phù hợp mục đích: mật khẩu, passphrase, session token và OTP ngắn **không cùng threat model**.
- [ ] Nếu dùng wordlist, kiểm tra số từ phân biệt và chọn độc lập bằng CSPRNG; không thay lựa chọn theo sở thích.
- [ ] Không tự biến đổi/truncate password sau sinh rồi giữ nguyên ước lượng entropy.
- [ ] Có giới hạn đầu vào/độ dài phù hợp, nhưng hỗ trợ mật khẩu đủ dài, password manager, paste/autofill.
- [ ] Không tạo password mới bằng hashing của username/time; không dùng UUID/timestamp tùy tiện thay token CSPRNG.
- [ ] Lưu password phía server bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp với salt ngẫu nhiên riêng và work factor đã benchmark.
- [ ] Phân biệt rõ password, salt, pepper và reset token về tính bí mật, định dạng và vòng đời.
- [ ] Khi verify, dùng đúng salt/cost record cũ; khi rehash, sinh salt mới và cập nhật có kiểm soát.
- [ ] Có rate limit, bảo vệ KDF resource và MFA phù hợp với luồng đăng nhập.
- [ ] Không in, log, gửi email rõ hoặc nhúng vào URL plaintext password/token; bảo vệ telemetry và frontend scripts.
- [ ] Kiểm thử shape, lỗi, tương thích, bí mật trong log và hành vi nền tảng; không xem thống kê output là chứng minh bảo mật.

## 16. Ghi nhớ

**Cryptographic random** là nền tảng của mật khẩu và token khó dự đoán, nhưng phải được dùng **đúng từ nguồn đến đầu ra**. Một chuỗi dài chưa chắc mạnh nếu sinh từ seed thời gian; một byte CSPRNG chưa chắc cho lựa chọn đồng đều nếu dùng modulo sai; và một mật khẩu sinh tốt có thể mất mọi giá trị bảo vệ khi bị ghi vào log.

Thiết kế an toàn cần **CSPRNG chuẩn, lấy mẫu đều, độ dài/entropy phù hợp, bảo vệ bí mật sau khi sinh**, rồi lưu mật khẩu bằng **password KDF có salt mới và cost thích hợp**. Argon2id, scrypt, bcrypt và PBKDF2 giúp hạn chế dò đoán ngoại tuyến; MFA, rate limit, quản lý phiên và khôi phục tài khoản bổ sung phòng vệ ở đường xác thực trực tuyến. Không biện pháp nào thay thế hoàn toàn biện pháp còn lại.

### Tài liệu tham khảo

- Python, [secrets — Generate secure random numbers for managing secrets](https://docs.python.org/3/library/secrets.html) — `choice`, `randbelow`, `token_bytes`, `token_hex`, `token_urlsafe`.
- MDN, [Crypto.getRandomValues()](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/getRandomValues) — nguồn ngẫu nhiên mật mã trên trình duyệt.
- Node.js, [Crypto: crypto.randomInt() và crypto.randomBytes()](https://nodejs.org/api/crypto.html) — API sinh số nguyên/byte an toàn.
- NIST, [SP 800-90A Rev. 1: Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final) — mô hình DRBG.
- NIST, [SP 800-90B: Entropy Sources Used for Random Bit Generation](https://csrc.nist.gov/pubs/sp/800/90/b/final) — nguồn entropy và đánh giá.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password policy và bí mật xác thực.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, Argon2id, bcrypt, scrypt, PBKDF2 và work factor.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — bảo vệ đường đăng nhập và xác thực.
- RFC 4086, [Randomness Requirements for Security](https://www.rfc-editor.org/rfc/rfc4086) — entropy, ngẫu nhiên và các sai lầm trong thiết kế bảo mật.
