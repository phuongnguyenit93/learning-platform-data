# Random password generation — Sinh mật khẩu ngẫu nhiên an toàn

## 1. Vì sao sinh mật khẩu ngẫu nhiên là một bài toán bảo mật?

**Random password generation** là quá trình tạo mật khẩu bằng một **bộ sinh số ngẫu nhiên phù hợp cho mật mã** (*cryptographically secure random number generator* — CSPRNG), thay vì dựa trên mẫu quen thuộc, thời gian hiện tại hoặc hành vi lựa chọn dễ dự đoán của con người. Mục tiêu là tạo những bí mật **khó đoán**, có **phân phối xác suất được kiểm soát** và không bị tiết lộ khi tạo, truyền, hiển thị, lưu hoặc sử dụng.

Trong chương **Mật khẩu ngẫu nhiên** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, kiến thức này liên kết trực tiếp với mục tiêu của module: nắm cách **lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Mật khẩu do CSPRNG sinh ra giúp **giảm khả năng đoán đúng một ứng viên**; password KDF đủ mạnh giúp **làm chậm kiểm tra ứng viên** khi password hash bị đánh cắp. Cả hai cần được thiết kế đúng.

Ví dụ, một người dùng tự tạo `Password2026!` vì đáp ứng chữ hoa, chữ thường, số và ký tự đặc biệt. Chuỗi này **không có entropy cao chỉ vì chứa bốn nhóm ký tự**: người tấn công có thể ưu tiên thử từ điển cộng năm và ký tự đặc biệt. Ngược lại, một mật khẩu 20 ký tự được chọn **độc lập, đồng đều** từ bảng chữ cái 62 ký tự bằng CSPRNG có không gian tìm kiếm rất lớn. Sự khác biệt đến từ **cách sinh**, không chỉ hình thức.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CSPRNG** với bộ sinh số ngẫu nhiên dùng cho mô phỏng, trò chơi hoặc kiểm thử.
2. Tính và diễn giải **entropy lý thuyết** khi mỗi ký tự/word được chọn **đều và độc lập**.
3. Sử dụng Python `secrets` và Web Crypto `crypto.getRandomValues` để sinh mật khẩu an toàn; tránh `random`, `Math.random()` và lỗi **modulo bias**.
4. Thiết kế bảng ký tự, chiều dài và quy tắc tương thích mà không tạo hạn chế gây tác dụng ngược.
5. Sinh **random passphrase** từ danh sách từ đáng tin cậy và phân biệt khả năng nhớ với an toàn.
6. Phân biệt mật khẩu người dùng với **salt, reset token, session token, pepper và API key**.
7. Tích hợp generator với password manager, đăng ký, đổi/reset mật khẩu, KDF, chính sách mật khẩu bị lộ, MFA và giới hạn đăng nhập.
8. Kiểm thử phân phối, xử lý lỗi nguồn entropy, quyền riêng tư và trường hợp vận hành thực tế.

> **Nguyên tắc:** Sinh mật khẩu bằng **CSPRNG của hệ điều hành hoặc nền tảng** với bảng ký tự và chiều dài có chủ đích; **không tự thiết kế thuật toán random, không tự seed bằng thời gian** và **không ghi kết quả sinh ra vào log**.

## 2. Threat model: kẻ tấn công muốn đoán bằng cách nào?

Cần biết mục tiêu là bảo vệ trước hình thức tấn công nào để chọn độ dài và cơ chế phù hợp.

| Tấn công | Điều đối phương kiểm soát | Biện pháp liên quan | Giới hạn |
| --- | --- | --- | --- |
| **Đoán trực tuyến** | Gửi ứng viên vào form đăng nhập | Mật khẩu ngẫu nhiên; rate limiting; MFA/passkeys; phát hiện abuse | Mật khẩu bị lộ trực tiếp thì vẫn có thể đăng nhập nếu không có MFA |
| **Dò đoán ngoại tuyến** | Có bản password hash, salt, cost từ DB bị sao chép | Mật khẩu khó đoán **và** KDF có cost/memory phù hợp | Salt không thay thế entropy của mật khẩu |
| **Credential stuffing** | Có cặp username/password từ một dịch vụ khác | Mật khẩu **riêng cho mỗi dịch vụ**, password manager, MFA | Mật khẩu rất mạnh vẫn thất bại nếu người dùng tái sử dụng và dịch vụ khác bị lộ |
| **Phishing** | Dụ người dùng nhập mật khẩu vào trang giả | Password manager gắn đúng origin, MFA chống phishing, passkeys | CSPRNG không ngăn người dùng tự cung cấp bí mật cho trang giả |
| **Client/server compromise** | Đọc được clipboard, bộ nhớ, extensions, log hoặc mã độc | Giảm thời gian hiển thị/copy, bảo vệ endpoint, quyền truy cập, audit | Không có mật khẩu dài nào bảo vệ được nếu plaintext bị đọc |
| **Weak RNG** | Khai thác seed đoán được, đầu ra thiên lệch hoặc nguồn ngẫu nhiên lỗi | CSPRNG nền tảng, kiểm thử/giám sát lỗi và không có fallback không an toàn | Có vẻ dài/ngẫu nhiên không chứng minh đã dùng CSPRNG |

**Hai trục bảo vệ phải tách biệt:**

- **Độ khó đoán mật khẩu:** phụ thuộc không gian ứng viên và cách phân bố lựa chọn thực tế.
- **Chi phí thử một ứng viên:** phụ thuộc password KDF, cost, phần cứng, giới hạn tải và có hay không quyền thử offline.

Một mật khẩu ngẫu nhiên tốt không biện minh cho việc lưu SHA-256 trực tiếp. Ngược lại, Argon2id cấu hình tốt không biến một mật khẩu phổ biến thành mật khẩu đủ mạnh.

## 3. Nguồn random: CSPRNG khác PRNG thông thường

**PRNG** là thuật toán tạo ra một chuỗi có vẻ ngẫu nhiên từ trạng thái ban đầu (*seed*). Nhiều PRNG rất tốt cho mô phỏng và thống kê, nhưng **không có cam kết chống dự đoán đầu ra** khi đối phương biết seed, trạng thái hoặc quan sát các kết quả trước đó.

**CSPRNG** được thiết kế để đầu ra khó bị phân biệt với ngẫu nhiên và khó dự đoán dù đối phương có những quan sát nhất định, trong phạm vi đặc tả và giả định hệ thống. Các API hiện đại thường dựa trên entropy và cơ chế random của hệ điều hành.

| Môi trường | Nên dùng khi sinh bí mật | Không nên dùng cho mật khẩu |
| --- | --- | --- |
| Python | `secrets.choice`, `secrets.randbelow`, `secrets.token_bytes` | `random.choice`, `random.randint` từ module `random` |
| Browser hỗ trợ Web Crypto | `crypto.getRandomValues` và chọn chỉ số không thiên lệch | `Math.random()` |
| Node.js | `crypto.randomInt`, `crypto.randomBytes` | `Math.random()`, số thứ tự và timestamp |
| Java | `java.security.SecureRandom` theo cấu hình nền tảng | `java.util.Random` cho khóa/mật khẩu |
| Go | `crypto/rand` | `math/rand` cho bí mật |
| Hệ điều hành | API secure random chuẩn của OS/runtime | Tự seed bằng PID, thời gian, MAC address |

**Không tự viết hàm** kiểu `hash(current_time + username)`, `seed = Date.now()`, `sha256(counter)` để tạo mật khẩu. Hash một nguồn **dễ đoán** không tự tạo entropy mới; người tấn công có thể thử các seed hoặc thời điểm khả dĩ.

### 3.1. Tính độc lập và khả năng đoán trước

Để tính entropy theo công thức đơn giản, mỗi lần chọn ký tự phải **độc lập, phân phối đều** trên một alphabet cố định. Một PRNG không bảo mật có thể tạo chuỗi trông hỗn loạn nhưng trạng thái dễ suy ra. Một thuật toán cố định `password = SHA256(email + timestamp)` còn có thể tạo cùng kết quả khi đầu vào trùng, và tiết lộ thông tin có thể dự đoán.

Với hệ thống sinh hàng triệu mật khẩu, không nên seed một PRNG tự tạo tại startup rồi nghĩ việc seed “chỉ một lần” là an toàn. Dùng trực tiếp API secure random của nền tảng; để hệ điều hành quản lý nguồn entropy và trạng thái.

### 3.2. Khi CSPRNG báo lỗi

Nếu API secure random không khả dụng hoặc môi trường không hỗ trợ, **dừng thao tác sinh bí mật** và báo lỗi nội bộ an toàn. **Không fallback** sang `random`, `Math.random()`, timestamp, địa chỉ máy hay chuỗi cố định để giữ UX.

Trong môi trường container, VM, thiết bị nhúng hoặc môi trường khởi động mới, cần dùng runtime/OS hỗ trợ entropy an toàn. Không suy ra chất lượng CSPRNG chỉ từ một vài mật khẩu mẫu có vẻ “ngẫu nhiên”.

## 4. Entropy: tính đúng trong điều kiện được xác định

Nếu có `A` ký tự khả dĩ, mỗi ký tự được chọn độc lập với xác suất bằng nhau và mật khẩu dài chính xác `L` ký tự, số chuỗi có thể có là:

```text
N = A^L
H = log2(N) = L × log2(A) bit
```

Đây là **entropy lý thuyết từ thuật toán sinh**, **không phải** một phép đo độ mạnh của bất kỳ chuỗi do người dùng tự nghĩ ra chỉ vì chuỗi đó có `L` ký tự.

### 4.1. Ví dụ bảng ký tự

| Bảng ký tự chọn **đều** | A | Độ dài L | Entropy lý thuyết |
| --- | ---: | ---: | ---: |
| Chữ số `0-9` | 10 | 12 | `12 × log2(10) ≈ 39,9 bit` |
| Chữ thường `a-z` | 26 | 16 | `16 × log2(26) ≈ 75,2 bit` |
| Chữ hoa + thường + số `A-Za-z0-9` | 62 | 16 | `16 × log2(62) ≈ 95,3 bit` |
| Chữ hoa + thường + số `A-Za-z0-9` | 62 | 20 | `20 × log2(62) ≈ 119,1 bit` |
| Bảng 80 ký tự khác nhau | 80 | 20 | `20 × log2(80) ≈ 126,4 bit` |

Các giá trị được làm tròn và chỉ đúng khi **mọi ký tự có cùng xác suất ở từng vị trí**. Nếu generator chọn mẫu ký tự theo quy tắc như “ký tự đầu phải là chữ” hoặc “ký tự cuối luôn là dấu chấm than”, công thức trên **không còn mô tả chính xác phân phối thực tế**.

### 4.2. Entropy không bằng xác suất bị tấn công thành công

Entropy là thước đo thông tin/không gian lựa chọn theo mô hình sinh. Nó **không trực tiếp cho biết** một mật khẩu sẽ chống được bao nhiêu năm vì:

- Đối phương có thể **biết generator hoặc alphabet** và ưu tiên các mẫu được áp đặt.
- Một mật khẩu do con người tự đặt không được chọn đều từ toàn bộ không gian.
- Kẻ tấn công có thể có **thông tin phụ**, ví dụ password pattern, token bị rò trong log hoặc password manager bị chiếm.
- Số lần thử trực tuyến bị giới hạn bởi rate limit; ngoại tuyến bị giới hạn bởi cost KDF và phần cứng.
- Một mật khẩu bị **phishing/spyware** lấy được sẽ không phải “đoán”.

Không hứa “mật khẩu 100 bit chắc chắn không bao giờ bị hack”. Hãy diễn đạt rõ giả định: *nếu được CSPRNG chọn đều từ 62 ký tự và có 20 vị trí độc lập, entropy sinh lý thuyết khoảng 119 bit*.

### 4.3. Ưu tiên chiều dài thay vì cưỡng bức nhiều nhóm ký tự

Nếu ứng dụng hỗ trợ password manager, mật khẩu ngẫu nhiên dài từ bảng ký tự tương thích thường vừa dễ sinh vừa khó đoán. Tăng độ dài thường mở rộng không gian ứng viên mạnh mẽ hơn những quy tắc khó nhớ như bắt một ký tự đặc biệt cụ thể.

Tránh đòi hỏi “phải có chữ hoa, số, ký tự đặc biệt” khi **không có lý do hợp lệ**, nhất là nếu generator đã chọn đều và mật khẩu được sử dụng qua trình quản lý. Quy tắc phức tạp có thể làm người dùng chọn mẫu dễ đoán hoặc buộc generator giới hạn không gian lựa chọn.

## 5. Chọn alphabet và chiều dài như thế nào?

### 5.1. Chọn ký tự được ứng dụng đích hỗ trợ thật

Ví dụ một alphabet cho mật khẩu do máy tạo:

```text
abcdefghijklmnopqrstuvwxyz
ABCDEFGHIJKLMNOPQRSTUVWXYZ
0123456789
!@#$%^&*()-_=+
```

Một số hệ thống có bộ ký tự bị giới hạn trong trường nhập, API legacy, kiosk hoặc tích hợp cũ. Cần xác minh **điều kiện đầu vào thực tế** thay vì cấm ký tự tùy tiện vì sợ SQL injection hoặc HTML injection. **Injection phải được phòng bằng query parameterization, escaping theo ngữ cảnh và thiết kế API**, không phải bằng cách ép mật khẩu chỉ có chữ số.

Các lưu ý:

- Alphabet phải gồm các ký tự **duy nhất** nếu bạn muốn mỗi ký tự xuất hiện với xác suất như nhau khi chọn từng vị trí. Nếu vô ý lặp `a` hai lần, `a` sẽ xuất hiện với xác suất cao hơn.
- Đối với password manager, alphabet ASCII rõ ràng thường tránh được các vấn đề với các hệ thống nhập liệu không nhất quán; **không có nghĩa mật khẩu Unicode vốn không an toàn**.
- Không tự động trim khoảng trắng, lowercase, normalize hoặc cắt phần cuối mật khẩu trước khi hash/verify nếu đó không phải contract đã công bố.
- Xác định **giới hạn chiều dài theo byte** và theo ký tự; Unicode có thể chiếm nhiều byte UTF-8 cho mỗi code point.
- Với bcrypt legacy, nhiều triển khai từng chỉ dùng **72 byte đầu** và một số phiên bản từ chối mật khẩu dài hơn. Phải kiểm tra hành vi thư viện và migration; không âm thầm cắt mật khẩu mới.
- Cho phép **paste, autofill và password manager** khi có thể; cấm paste khiến người dùng khó sử dụng mật khẩu máy sinh.

### 5.2. Độ dài mặc định nên được quyết định theo threat model

Một ứng dụng có thể dùng ví dụ **20 ký tự** từ bảng chữ hoa, chữ thường và số làm default trong tài liệu. Đây là **ví dụ triển khai**, không phải chuẩn bắt buộc hay mức “đủ cho mọi hệ thống”. Chọn độ dài dựa trên mức độ nhạy cảm, yêu cầu sản phẩm, các giới hạn hệ thống và tính thực tế khi người dùng phải nhập trên thiết bị không có password manager.

Đừng thiết kế generator có giới hạn tối đa 12 ký tự chỉ vì trường dữ liệu hoặc UI hiện tại đang nhỏ. Khả năng hiển thị UI không phải giới hạn mật mã. Nếu dịch vụ đích có giới hạn thấp và không hỗ trợ passphrase dài, đó là **hạn chế của dịch vụ** cần xử lý thay vì tuyên bố mật khẩu ngắn mặc định an toàn.

### 5.3. Cần làm gì khi chính sách có yêu cầu nhóm ký tự?

Một số sản phẩm legacy buộc mật khẩu có tối thiểu một chữ thường, một chữ hoa, một số và một ký tự đặc biệt. Nếu buộc phải hỗ trợ:

1. Tạo chuỗi từ alphabet đầy đủ bằng CSPRNG.
2. **Kiểm tra** ứng viên có thỏa chính sách không.
3. Nếu chưa đạt, **sinh lại toàn bộ** trong giới hạn số lần hợp lý.

Cách này là **rejection sampling trên không gian chuỗi hợp lệ**: khi chuỗi ban đầu được chọn đều, việc chỉ nhận những chuỗi thỏa điều kiện làm các chuỗi **hợp lệ** có xác suất bằng nhau với nhau. Tuy nhiên, entropy phải tính trên **số chuỗi hợp lệ**, không được lấy `L log2(A)` và coi như không có ảnh hưởng.

Tránh cách “cố định ký tự đầu là chữ hoa, thứ hai là số, cuối là dấu !” rồi quên rằng kẻ tấn công biết quy tắc. Nếu chủ đích sinh từng nhóm sau đó xáo trộn bằng CSPRNG, phải phân tích lại phân phối; không mặc định đồng đều trên tất cả chuỗi thỏa policy.

## 6. Python: sinh mật khẩu bằng `secrets`

Thư viện chuẩn Python cung cấp module `secrets` để tạo bí mật và chọn phần tử bằng nguồn random phù hợp mật mã. **Không dùng `random` cho mật khẩu production.**

### 6.1. Sinh từ alphabet được kiểm soát

```python
import secrets
import string

LETTERS = string.ascii_letters
DIGITS = string.digits
SYMBOLS = "!@#$%^&*()-_=+"
ALPHABET = LETTERS + DIGITS + SYMBOLS

MIN_LENGTH = 16  # Policy minh họa; không phải số áp dụng chung.
MAX_LENGTH = 128


def generate_password(length: int = 20) -> str:
    if type(length) is not int:
        raise TypeError("length phải là số nguyên")
    if not MIN_LENGTH <= length <= MAX_LENGTH:
        raise ValueError("length nằm ngoài giới hạn policy")
    if len(set(ALPHABET)) != len(ALPHABET):
        raise RuntimeError("alphabet chứa ký tự trùng lặp")

    # secrets.choice dùng nguồn ngẫu nhiên phù hợp cho bí mật.
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


sample = generate_password()
assert len(sample) == 20
assert all(char in ALPHABET for char in sample)
```

`sample` trong ví dụ **không được in ra log ở production**. Với môi trường học tập riêng tư, chỉ cần kiểm tra độ dài/kiểu và nơi lưu phù hợp thay vì ghi các mật khẩu mới vào notebook, terminal history hoặc báo cáo CI.

**Đặc tính của cách sinh:** mỗi vị trí được chọn bằng `secrets.choice` từ alphabet không trùng ký tự. Nếu môi trường `secrets` hoạt động đúng, chuỗi được chọn từ toàn bộ không gian `len(ALPHABET)^length` theo cơ chế random mật mã của nền tảng. **Không có bảo đảm tuyệt đối các mật khẩu được sinh ở những lần khác nhau không trùng nhau**, nhưng xác suất trùng rất nhỏ khi không gian lớn và lựa chọn đúng.

### 6.2. Thêm yêu cầu nhóm ký tự bằng rejection sampling

```python
import secrets

REQUIRED_GROUPS = (LETTERS[:26], LETTERS[26:], DIGITS, SYMBOLS)


def has_required_classes(candidate: str) -> bool:
    return all(
        any(char in group for char in candidate)
        for group in REQUIRED_GROUPS
    )


def generate_legacy_compatible_password(length: int = 20) -> str:
    if type(length) is not int or not 16 <= length <= 128:
        raise ValueError("length không hợp lệ")
    for _ in range(200):
        candidate = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if has_required_classes(candidate):
            return candidate
    raise RuntimeError("Không tìm được mật khẩu phù hợp; không fallback")


generated = generate_legacy_compatible_password()
assert has_required_classes(generated)
```

**Lưu ý:** Nếu có nhóm ký tự cực hiếm trong alphabet hoặc length quá ngắn, rejection sampling có thể phải thử nhiều lần. Do đó phải giới hạn lượt thử, thông báo lỗi nếu không thể đáp ứng và không âm thầm giảm chính sách/đổi sang RNG kém an toàn.

**Đây là ví dụ hỗ trợ hệ thống legacy**, không phải lời khuyên bắt mọi dịch vụ dùng quy tắc bốn nhóm. Nếu một generator biết chính xác alphabet và policy của dịch vụ đích, việc sinh trực tiếp **mật khẩu dài, đồng đều và không có ràng buộc dư thừa** thường đơn giản và dễ đánh giá hơn.

### 6.3. Đừng tạo chỉ số bằng modulo ngây thơ

Một lỗi hay gặp khi xây generator:

```python
# Không nên dùng để chọn chỉ số theo cách này:
index = random_byte % len(ALPHABET)
```

Nếu nguồn `random_byte` phân bố đều từ 0 đến 255 mà `len(ALPHABET)` **không chia hết 256**, một số chỉ số có nhiều giá trị đầu vào ánh xạ tới hơn các chỉ số khác. Đây là **modulo bias**.

Ví dụ nếu alphabet chỉ có **10 ký tự** và lấy `byte % 10`, 6 chỉ số đầu có **26** giá trị byte ánh xạ tới, 4 chỉ số còn lại chỉ có **25**. Chênh lệch nhỏ nhưng là **thiên lệch xác suất có thể tránh được**.

Giải pháp: dùng `secrets.choice` hoặc `secrets.randbelow(n)`, nơi nền tảng xử lý việc chọn một chỉ số thích hợp. Nếu tự chuyển từ byte ngẫu nhiên sang khoảng không chia hết, dùng **rejection sampling**, không chỉ lấy phần dư và tự nhận đồng đều.

```python
import secrets


def choose_index(n: int) -> int:
    if type(n) is not int or n < 1:
        raise ValueError("n phải là số nguyên dương")
    return secrets.randbelow(n)  # Chỉ số trong [0, n), không tự modulo byte.
```

**Không cần tự cài thuật toán PRNG/CSPRNG** khi môi trường đã có thư viện chuẩn phù hợp; `randbelow` và `choice` là những primitive được thiết kế đúng cho bài toán.

## 7. Browser JavaScript: Web Crypto thay cho `Math.random()`

Trong browser được hỗ trợ, Web Crypto cung cấp `crypto.getRandomValues`. Ví dụ sau tạo chỉ số trong alphabet bằng **rejection sampling trên giá trị uint32**, tránh modulo bias:

```javascript
const ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

function uniformIndex(size) {
  if (!Number.isSafeInteger(size) || size < 1 || size > 0x100000000) {
    throw new RangeError("Invalid alphabet size");
  }

  const range = 0x100000000; // 2^32
  const threshold = Math.floor(range / size) * size;
  const values = new Uint32Array(1);

  for (;;) {
    // API random bảo mật do nền tảng trình duyệt cung cấp.
    crypto.getRandomValues(values);
    const value = values[0];
    if (value < threshold) {
      return value % size; // Chỉ modulo SAU khi rejection để tránh bias.
    }
  }
}

function generatePassword(length = 20) {
  if (!Number.isSafeInteger(length) || length < 16 || length > 128) {
    throw new RangeError("Invalid password length");
  }
  const chars = [];
  for (let i = 0; i < length; i++) {
    chars.push(ALPHABET[uniformIndex(ALPHABET.length)]);
  }
  return chars.join("");
}

const generated = generatePassword();
console.assert(generated.length === 20);
// Không console.log(generated) trong ứng dụng thật.
```

**Tại sao `value % size` ở cuối vẫn đúng?** Bởi các giá trị bị loại khỏi phần “dư” của không gian 32 bit, nên mỗi chỉ số `0 .. size-1` có **đúng cùng số đại diện** trong dải được chấp nhận. Trường hợp `size=1` trả về `0` nhưng alphabet một ký tự có entropy bằng 0; vì thế chính sách phải chọn alphabet đủ rộng.

### 7.1. Không nhầm browser random với bảo mật toàn client

- `crypto.getRandomValues` chỉ xử lý **nguồn random**; nếu trang bị **XSS** hoặc script bên thứ ba độc hại, chúng có thể đọc mật khẩu ở thời điểm sinh/hiển thị.
- Dùng **HTTPS**, CSP, kiểm soát dependency/frontend build và không để password trong localStorage, analytics, query string hoặc error telemetry.
- Nếu trình duyệt hoặc API không hỗ trợ, **không fallback `Math.random()`**.
- Client-side generator không tự bảo đảm mật khẩu đạt chính sách server hoặc được lưu bằng KDF đúng. Server vẫn phải thực thi validation, storage và bảo vệ login.
- Đừng tự gửi mật khẩu vừa sinh đến endpoint “đánh giá độ mạnh” của bên thứ ba nếu không có mô hình chia sẻ dữ liệu được phê duyệt.

### 7.2. Node.js và môi trường server-side

Nếu cần sinh phía Node.js, sử dụng `node:crypto`:

```javascript
import { randomInt } from "node:crypto";

const ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

function generatePasswordNode(length = 20) {
  if (!Number.isSafeInteger(length) || length < 16 || length > 128) {
    throw new RangeError("Invalid length");
  }
  return Array.from(
    { length },
    () => ALPHABET[randomInt(ALPHABET.length)]
  ).join("");
}
```

`randomInt` được thiết kế cho việc chọn số nguyên ngẫu nhiên trong một khoảng phù hợp; không thay bằng `Math.floor(Math.random() * ALPHABET.length)`.

## 8. Sinh passphrase ngẫu nhiên từ danh sách từ

Một mật khẩu ký tự ngẫu nhiên dài có thể khó **ghi nhớ và nhập thủ công**. Nếu người dùng cần tự nhớ, **passphrase** gồm nhiều từ độc lập được chọn ngẫu nhiên từ một **wordlist đủ lớn và đáng tin cậy** có thể là lựa chọn phù hợp.

Ví dụ một danh sách có **7.776 từ khác nhau** (thường gắn với cách chọn bằng 5 lần tung xúc xắc sáu mặt). Nếu mỗi từ được chọn **đều và độc lập**, entropy của mỗi từ là:

```text
log2(7776) = log2(6^5) ≈ 12,925 bit/từ
```

Với `W` từ, entropy lý thuyết là:

```text
H ≈ W × 12,925 bit
6 từ → khoảng 77,5 bit
7 từ → khoảng 90,5 bit
```

Những số trên **chỉ đúng nếu wordlist có 7.776 từ khác nhau** và mỗi từ được chọn ngẫu nhiên đều. **Không đúng** nếu người dùng tự ghép sáu từ quen thuộc, chọn lời bài hát hoặc từ điển gồm vài chục từ.

### 8.1. Ví dụ Python không phụ thuộc vào wordlist cụ thể

```python
import secrets
from collections.abc import Sequence


def generate_passphrase(words: Sequence[str], word_count: int = 6) -> str:
    # Chính sách minh họa: wordlist thật phải được kiểm toán, đủ lớn,
    # có nguồn tin cậy, không trùng và được quản lý phiên bản.
    if type(word_count) is not int or not 4 <= word_count <= 12:
        raise ValueError("word_count không hợp lệ")
    if len(words) < 2048 or len(set(words)) != len(words):
        raise ValueError("Wordlist quá nhỏ hoặc chứa mục trùng")
    if any(not isinstance(word, str) or not word for word in words):
        raise ValueError("Wordlist có mục không hợp lệ")

    return "-".join(secrets.choice(words) for _ in range(word_count))
```

Code **không đi kèm wordlist**; không nên chạy bằng danh sách 10 từ mẫu rồi đánh giá passphrase là mạnh. Việc chọn dấu nối `-` là một **quy tắc hiển thị**, không phải nguồn entropy; nếu dấu nối luôn cố định, kẻ tấn công cũng biết nó.

Nếu từ có dấu Unicode, cần áp dụng xử lý encoding/normalization nhất quán tại thời điểm sinh, nhập, hash và verify. Khi dùng passphrase ở hệ thống legacy không hỗ trợ dấu/khoảng trắng, lựa chọn bộ từ tương thích hoặc cải thiện hệ thống đích; không tự biến đổi passphrase sau khi sinh.

### 8.2. Phân biệt mật khẩu do người nhớ và do máy quản lý

| Bối cảnh | Hướng phù hợp | Điều cần tránh |
| --- | --- | --- |
| Dùng password manager hằng ngày | Mật khẩu ký tự ngẫu nhiên riêng cho mỗi dịch vụ, tương đối dài | Tái sử dụng mật khẩu “master” làm mật khẩu website |
| Cần thuộc lòng một passphrase | Từ từ một wordlist lớn, chọn **ngẫu nhiên** và độc lập | Tự chọn câu nổi tiếng, tên người thân, bài hát |
| Mật khẩu chính của password manager | Passphrase đủ mạnh theo policy và threat model; kết hợp bảo vệ thiết bị/MFA nếu có | Lưu passphrase master trong note không bảo vệ |
| Dịch vụ legacy nhập hạn chế | Chọn alphabet và chiều dài tương thích, cải thiện backend nếu có thể | Cắt/truncate im lặng hoặc loại ký tự trong lúc verify |
| API key, reset token, session secret | **Random bytes/token** có entropy phù hợp, riêng vòng đời | Dùng passphrase do người nhớ hoặc mật khẩu ứng dụng làm token |

Không có một lựa chọn duy nhất tốt nhất cho mọi người. Khi sử dụng password manager, mật khẩu ký tự ngẫu nhiên thường rất tiện; khi phải nhớ, random passphrase có thể cân bằng an toàn và khả năng sử dụng tốt hơn.

## 9. Mật khẩu ngẫu nhiên khác salt, pepper và token như thế nào?

Các giá trị này đều liên quan đến bí mật và ngẫu nhiên nhưng có **vai trò và vòng đời khác nhau**.

| Giá trị | Có cần bí mật? | Cách sinh và lưu phù hợp | Mục đích |
| --- | --- | --- | --- |
| **Mật khẩu người dùng** | **Có** | Người dùng/manager tạo; server lưu **password verifier** bằng KDF + salt, không lưu plaintext | Xác thực một yếu tố |
| **Salt cho password hashing** | **Không**, nhưng cần random/riêng biệt | Sinh bằng CSPRNG theo KDF; lưu cạnh hash | Chống precomputed/rainbow table và làm verifier khác nhau cho mật khẩu giống |
| **Pepper** | **Có**, nằm ngoài DB verifier | Khóa bí mật từ secret manager/KMS, lifecycle/rotation riêng | Bảo vệ bổ sung theo mô hình triển khai |
| **Reset token** | **Có**, thời hạn ngắn | CSPRNG, entropy cao, TTL, một lần dùng, lưu digest/HMAC | Quyền khôi phục tạm thời |
| **Session token** | **Có**, gắn phiên và hạn dùng | CSPRNG hoặc token được ký theo protocol, bảo vệ cookie/header | Xác nhận phiên đã đăng nhập |
| **API key** | **Có**, cấp cho hệ thống/client | CSPRNG, scope/rotation, lưu verifier hoặc secret manager theo kiến trúc | Xác thực chương trình |
| **Nonce** | Thường không cần bí mật; thường phải unique | Sinh theo yêu cầu cụ thể của protocol | Tránh lặp/replay hoặc đảm bảo an toàn mã hóa |

### 9.1. Dùng API tạo token cho token, không nhầm với password storage

Python có:

```python
import secrets

reset_token = secrets.token_urlsafe(32)  # 32 byte random trước encoding.
token_bytes = secrets.token_bytes(32)    # 256 bit random cho mục đích cần bytes.
```

`token_urlsafe(32)` tạo một chuỗi URL-safe từ **32 byte ngẫu nhiên**; số ký tự kết quả phụ thuộc encoding, **không phải mặc định đúng 32 ký tự**. Với reset token, vẫn cần TTL, single-use, giới hạn thử, không log URL có token và lưu **digest** thích hợp để so khớp/tra cứu. Với session token, cần chính sách cookie/SameSite/Secure/HttpOnly và phòng chiếm phiên theo threat model.

**Mật khẩu** nên được lưu bằng password KDF như **Argon2id**, không lưu chính `token_urlsafe` đầu ra ở dạng rõ trong cột mật khẩu. Với các token **ngẫu nhiên entropy cao**, có thể lưu digest nhanh trong kho server theo một thiết kế phù hợp; đây **không phải lý do** cho phép dùng SHA-256 trực tiếp để lưu mật khẩu do người chọn.

### 9.2. Salt ngẫu nhiên không làm mật khẩu dễ đoán thành mạnh

Một bản hash được tạo từ `password="123456"` với salt tốt vẫn có thể bị dò nhanh nếu đối phương đoán được ứng viên và password KDF không đủ cost; nếu biết salt, họ thử ứng viên `123456` bằng KDF. Salt chống việc dùng lại bảng hash tiền tính và làm hai verifier khác nhau, **không tăng entropy của mật khẩu người dùng**.

Tương tự, pepper giúp tăng lớp bảo vệ trong một số sự cố DB, nhưng **không chữa được việc người dùng nhập mật khẩu bị phishing** hoặc dùng lại một mật khẩu đã lộ trên nhiều dịch vụ.

## 10. Tích hợp generator với đăng ký, đổi và reset mật khẩu

Một tính năng **“Tạo mật khẩu mạnh”** hữu ích cần được nối với một vòng đời xác thực an toàn, thay vì chỉ tạo chuỗi trông phức tạp rồi kết thúc.

```mermaid
flowchart TD
    A["Người dùng đăng ký/đổi/reset mật khẩu"] --> B["Generator dùng CSPRNG"]
    B --> C["Hiển thị an toàn, cho phép password manager/autofill"]
    C --> D["Gửi mật khẩu mới qua HTTPS tới backend"]
    D --> E["Validate kiểu, độ dài byte, policy và quyền đổi"]
    E --> F["Blocklist breached passwords / kiểm tra reuse nếu áp dụng"]
    F --> G{"Mật khẩu được chấp nhận?"}
    G -- "Không" --> H["Hướng dẫn chọn/generate lại, không log giá trị"]
    G -- "Có" --> I["Argon2id/bcrypt/scrypt/PBKDF2 với salt mới + cost được duyệt"]
    I --> J["Commit verifier và thay đổi credential atomically"]
    J --> K["Audit an toàn, session policy và thông báo sau commit"]
```

### 10.1. Đăng ký tài khoản

1. UI có thể đề xuất mật khẩu do password manager/browser tạo; **không nên buộc người dùng tự đặt theo mẫu**.
2. Server kiểm tra kiểu, kích thước/độ dài, blocklist những mật khẩu đã lộ và quy tắc được duyệt. Không nhận kết luận `strong=true` từ frontend như bằng chứng duy nhất.
3. Với mật khẩu hợp lệ, tạo **salt ngẫu nhiên mới** và hash bằng password KDF đã chọn; lưu encoded verifier chứa metadata thuật toán/cost/salt.
4. Không gửi mật khẩu do client tạo vào analytics, URL, error tracker hoặc provider CAPTCHA; mọi gửi tới server phải qua HTTPS.
5. Xác minh tài khoản và thiết lập phiên theo chính sách; sinh mật khẩu **không tự đồng nghĩa đăng ký thành công**.

### 10.2. Đổi mật khẩu đang đăng nhập

Chỉ cho đổi sau khi xác minh **quyền người dùng** bằng session/re-auth/MFA theo chính sách. Nếu có password history, kiểm tra ứng viên **với từng verifier** đã lưu bằng KDF verify, không so hai hash mới/cũ có salt ngẫu nhiên. Nếu người dùng tạo password mới nhưng không lưu vào password manager, UX cần có bước **xác nhận họ đã lưu** mà không ép sao chép vào nơi thiếu an toàn.

Sau khi thay đổi thành công, áp dụng phiên bản credential/session revocation theo policy và gửi cảnh báo. Không bao giờ ghi mật khẩu mới vào audit.

### 10.3. Reset mật khẩu bị quên

Reset token phải được bảo vệ bằng entropy cao, TTL, một lần dùng và kênh khôi phục được xác minh. **Không sinh một “mật khẩu tạm thời” rồi gửi qua email dạng rõ** khi có thể dùng quy trình token reset và cho người dùng chọn/generate mật khẩu mới. Nếu ứng viên bị từ chối do policy, không nên tiêu thụ token reset trước khi cập nhật password verifier thành công; kiểm soát số lần thử và hạn dùng vẫn phải áp dụng.

Trong giao dịch hoàn tất reset, cần phối hợp cập nhật password hash, tiêu thụ token, kiểm soát xung đột thay đổi và ý định gửi thông báo bảo mật. Email thông báo “mật khẩu đã đổi” chỉ phát sau khi sự kiện thực sự commit.

### 10.4. Mật khẩu ngẫu nhiên có cần check breached passwords?

Nếu nguồn CSPRNG đáng tin và không gian đủ lớn, xác suất trùng một mật khẩu trong corpus có thể rất nhỏ; **nhưng** nếu chính sách đã yêu cầu blocklist, ứng dụng vẫn nên áp dụng nhất quán khi chấp nhận mật khẩu mới, không tự miễn kiểm tra chỉ vì client khai “do máy sinh”.

Khi kiểm tra bằng một dịch vụ bên ngoài, không gửi mật khẩu rõ hoặc toàn bộ hash cho provider. Nếu dùng mô hình Pwned Passwords k-anonymity, tính SHA-1 của mật khẩu **cục bộ**, gửi **5 ký tự hex đầu** và so 35 ký tự còn lại tại chỗ; SHA-1 dùng **để tra cứu corpus**, **không** dùng làm password hash để lưu.

## 11. Password manager, UX và bí mật trong giao diện

### 11.1. Sinh đúng mà xử lý sai vẫn có thể lộ mật khẩu

Mật khẩu ngẫu nhiên có thể bị tiết lộ nếu:

- Generator `console.log(password)` hoặc gửi vào analytics để đo adoption.
- App ghi request body đăng ký/đổi mật khẩu trong access log, APM, crash report hoặc exception.
- Password được đưa vào query string, referrer, deep link không kiểm soát, clipboard manager hoặc ảnh chụp màn hình.
- Trang có script bên thứ ba/XSS đọc form sau khi mật khẩu được sinh.
- UI tự động gửi password qua email/chat để “giúp người dùng lưu”.
- Hệ thống gửi mật khẩu đến endpoint “password strength checker” bên thứ ba mà không có đánh giá quyền riêng tư.

**Mật khẩu không nên xuất hiện trong log, metrics labels, audit, traces, email, ticket hỗ trợ hoặc CI artifacts.** Nếu cần kiểm thử hành vi generator, dùng mật khẩu giả hoặc so độ dài/kiểu/entropy từ **thuật toán**, không dựa vào việc đăng giá trị plaintext ra dashboard.

### 11.2. Các yêu cầu UX giúp người dùng dùng mật khẩu thực sự mạnh

- Hỗ trợ **paste, autofill và password managers**; không cấm dán mật khẩu một cách tùy tiện.
- Tôn trọng `autocomplete="new-password"` cho ô tạo mật khẩu mới và `autocomplete="current-password"` cho đăng nhập theo khả năng nền tảng.
- Cho phép hiện/ẩn mật khẩu có kiểm soát để người dùng đối chiếu trước khi lưu; tránh hiển thị vĩnh viễn trên màn hình công cộng.
- Thông báo rõ yêu cầu định dạng và giới hạn độ dài trước khi sinh; không để user generate xong mới phát hiện app không chấp nhận ký tự.
- Không “làm sạch” mật khẩu bằng cách tự bỏ dấu cách cuối hoặc sửa chữ hoa/thường sau khi user đã lưu.
- Nếu có nút **Copy**, tránh tự động copy vào clipboard không cần thiết và cảnh báo rằng clipboard có thể bị ứng dụng khác truy cập/đồng bộ; cân nhắc cơ chế copy timeout theo nền tảng nhưng **không hứa xóa clipboard tuyệt đối**.
- Khi server từ chối mật khẩu do policy hoặc breached corpus, không tiết lộ toàn bộ password trong lỗi phản hồi.
- Với người dùng cần nhớ mật khẩu, có lựa chọn passphrase và khả năng tiếp cận phù hợp, không ép sử dụng bộ ký tự khó nhập.

### 11.3. Tái sử dụng mật khẩu là lỗi chính sách độc lập với random

Một password manager có thể sinh ra mật khẩu 20 ký tự hoàn toàn khó đoán, nhưng nếu người dùng **copy cùng một mật khẩu cho nhiều website**, một vụ phishing hoặc DB leak ở site yếu vẫn có thể gây credential stuffing ở site khác.

**Khuyến nghị:** mỗi tài khoản/dịch vụ có mật khẩu ngẫu nhiên **riêng biệt**, được manager lưu dưới đúng origin. Không dùng chung mật khẩu của password manager làm mật khẩu đăng nhập các website khác.

## 12. Kiểm thử generator: chức năng, phân phối và an toàn

Không nên “kiểm thử tính an toàn” bằng cách nhìn mười mật khẩu và nhận xét trông có vẻ khó đoán. Một chuỗi có nhiều ký hiệu **không chứng minh** nguồn random đạt CSPRNG. Kiểm thử cần nhiều lớp:

### 12.1. Unit test cho hợp đồng generator

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `length=20` và alphabet hợp lệ | Kết quả dài đúng 20 ký tự, mọi ký tự thuộc alphabet |
| `length` âm, 0, quá giới hạn | Từ chối với lỗi an toàn, không tự cắt/pad |
| `length=True` trong Python | Từ chối vì boolean không phải một chiều dài do policy chấp nhận |
| Alphabet chứa ký tự lặp | Phát hiện hoặc chuẩn hóa có kiểm soát **trước khi sinh** |
| Alphabet chỉ một ký tự | Tránh cho dùng làm mật khẩu vì entropy bằng 0 |
| Legacy policy yêu cầu đủ nhóm | Generator trả chuỗi hợp lệ hoặc báo lỗi, không fallback RNG yếu |
| CSPRNG không khả dụng | **Không** sinh mật khẩu, không dùng `random` thay |
| Unicode passphrase | Không hỏng encoding, normalization nhất quán |
| Frontend không có Web Crypto | Thông báo không hỗ trợ/đường thay thế được phê duyệt; không dùng `Math.random()` |
| Sinh lại nhiều lần | Mỗi lần gọi tạo ngẫu nhiên mới; không giả định tuyệt đối không trùng |

### 12.2. Những điều test thống kê có và không thể chứng minh

Trong kiểm thử có kiểm soát, có thể kiểm tra sơ bộ phân phối ký tự, trường hợp lựa chọn chỉ số và sai lệch do `byte % n`. Nhưng:

- Một bộ random **yếu nhưng được thiết kế khéo** có thể vượt nhiều kiểm tra phân phối thống kê đơn giản.
- Không phát hiện thiên lệch qua vài nghìn mẫu **không chứng minh tính không thể dự đoán**.
- Thu thập hàng triệu mật khẩu thật vào dataset test sẽ tạo kho bí mật nguy hiểm; thay bằng mock/mẫu thử không chứa dữ liệu người dùng.
- Unit test của hàm sinh phải kiểm tra **API CSPRNG được sử dụng**; kiểm toán và cập nhật runtime/OS mới là lớp quan trọng.
- Các tiêu chuẩn và phương pháp đánh giá RNG chuyên sâu có phạm vi riêng; **không suy rằng vài phép chi-square hoặc hình vẽ histogram là chứng chỉ mật mã**.

### 12.3. Test về tích hợp và rò rỉ dữ liệu

- Sinh mật khẩu, đi qua đăng ký/đổi/reset và xác minh rằng **DB chỉ lưu verifier KDF**, không có plaintext hoặc SHA-256(password) nhanh.
- Đảm bảo hash hiện tại dùng salt/cost theo policy; `verify` với mật khẩu đúng thành công, mật khẩu sai bị từ chối.
- Kiểm tra **sử dụng lại một mật khẩu**: policy lịch sử nếu có phải verify với current và history; không so hai salted hash.
- Kiểm tra password manager/autofill và hành vi paste trên browser, mobile và trình đọc màn hình.
- Xem log, access gateway, metrics, APM, trace, error tracker, DLQ và test artifact để phát hiện plaintext password/clipboard/URL bị lộ.
- Với reset, đảm bảo token chỉ tiêu thụ khi commit password hash mới thành công và gửi thông báo sau commit.
- Với account có legacy bcrypt, kiểm thử mật khẩu trên/qua giới hạn 72 byte theo phiên bản thư viện; không hủy khả năng đăng nhập của người dùng cũ.
- Thử KDF overload và rate limit để generator/password-validation endpoint không trở thành điểm DoS.

## 13. Những sai lầm phổ biến

| Hiểu lầm/sai lầm | Cách hiểu đúng |
| --- | --- |
| “`Math.random()` nhìn đều nên dùng cho mật khẩu được.” | Không có bảo đảm CSPRNG; dùng Web Crypto. |
| “`random.choice` Python đủ an toàn.” | Module `random` phục vụ mô phỏng; dùng `secrets.choice`. |
| “Băm timestamp bằng SHA-256 là có entropy cao.” | Hash không làm seed dễ đoán trở nên khó đoán. |
| “Mật khẩu có bốn loại ký tự chắc chắn mạnh.” | Quan trọng là **phân phối lựa chọn và độ dài**, không chỉ pattern. |
| “Một chuỗi được tạo có độ dài 20 thì có đúng 20 bit entropy.” | Bit entropy phụ thuộc alphabet/cách chọn; không bằng số ký tự. |
| “Chọn `byte % n` luôn đều.” | Có **modulo bias** nếu `n` không chia đều không gian byte. |
| “Gắn dấu ! ở cuối sẽ làm tăng entropy như một ký tự random.” | Dấu cố định không thêm thông tin không đoán trước. |
| “Có 7.776 từ thì 6 từ do người tự chọn đạt 77,5 bit.” | Chỉ đúng khi **mỗi từ được chọn đều/độc lập** từ list. |
| “Bắt đổi mật khẩu hằng tháng làm mọi mật khẩu mạnh hơn.” | Rotation tùy tiện có thể làm người dùng chọn mẫu dễ đoán. |
| “Salt sinh ngẫu nhiên làm mật khẩu `123456` mạnh.” | Salt bảo vệ kiểu tấn công khác; không tăng entropy mật khẩu. |
| “Sinh mật khẩu bằng CSPRNG thì lưu SHA-256 trực tiếp được.” | Password storage vẫn cần KDF được phê duyệt với salt/cost. |
| “Password manager lưu nên cứ dùng chung một mật khẩu mọi site.” | Mỗi site phải có mật khẩu riêng để tránh credential stuffing. |
| “Mật khẩu random thì không thể bị phishing hoặc lộ log.” | CSPRNG chỉ ngăn đoán, không ngăn lấy cắp plaintext. |
| “Dùng `token_urlsafe(32)` sẽ ra đúng 32 ký tự.” | Số 32 là **byte entropy đầu vào**, độ dài chuỗi thay đổi theo encoding. |
| “Không tìm thấy mật khẩu trong breached corpus tức an toàn tuyệt đối.” | Chỉ là không thấy trong corpus được tra; còn nguy cơ khác. |
| “Khi không có `secrets`, fallback sang timestamp cho nhanh.” | Phải báo lỗi; không downgrade nguồn random. |
| “Cấm paste giúp người dùng an toàn hơn.” | Có thể làm khó password manager, tăng reuse và mẫu dễ nhớ. |
| “Test 10.000 mẫu ngẫu nhiên là đủ chứng minh an toàn mật mã.” | Không; cần API chuẩn, threat model, bảo vệ runtime và code review. |

## 14. Bài tập tình huống và lời giải

### Bài 1 — Entropy 62 ký tự

**Đề:** Generator chọn độc lập 20 ký tự từ `A-Za-z0-9` bằng CSPRNG, mỗi ký tự đều. Entropy lý thuyết xấp xỉ bao nhiêu bit?

**Lời giải:** `A=62`, `L=20`; `H = 20 × log2(62) ≈ 119,1 bit`. Con số chỉ áp dụng khi lựa chọn đều/độc lập, không phải cho mật khẩu 20 ký tự do con người nghĩ ra.

### Bài 2 — Timestamp seed

**Đề:** Một dev tạo `password = SHA256(username + current_timestamp)` và lấy 20 ký tự đầu. Có phải mật khẩu ngẫu nhiên an toàn?

**Lời giải:** **Không.** Username/timestamp có thể bị biết hoặc ước lượng; hash không tạo thêm entropy. Dùng CSPRNG của nền tảng và không tự seed bằng thông tin dễ đoán.

### Bài 3 — Modulo bias

**Đề:** Đọc một byte ngẫu nhiên `0..255` và chọn một ký tự trong bảng 10 ký tự bằng `byte % 10`. Tại sao phân phối không đều?

**Lời giải:** `256 = 10×25 + 6`, nên 6 chỉ số có 26 đại diện, 4 chỉ số có 25 đại diện. Dùng `secrets.randbelow(10)` hoặc rejection sampling.

### Bài 4 — Quy tắc luôn có một dấu chấm than

**Đề:** Generator tạo 19 ký tự ngẫu nhiên rồi luôn nối `!` vào cuối. Có được tính entropy như 20 ký tự đều từ alphabet có dấu `!` không?

**Lời giải:** **Không.** Vị trí cuối cố định và kẻ tấn công có thể biết điều đó; chỉ 19 vị trí đầu mang entropy ngẫu nhiên theo alphabet đã dùng. Nếu phải thỏa ràng buộc nhóm, dùng rejection sampling và phân tích tập chuỗi hợp lệ.

### Bài 5 — Password manager và các website

**Đề:** Một người sinh được mật khẩu mạnh nhưng dùng cùng mật khẩu đó cho 8 website. Nguy cơ chính?

**Lời giải:** **Credential stuffing** khi một website bị phishing/rò rỉ dữ liệu. Dùng password manager sinh **mỗi website một mật khẩu riêng**, MFA/passkeys nếu có.

### Bài 6 — Random passphrase

**Đề:** Có wordlist **7.776 từ độc nhất**, mỗi từ được chọn đều, độc lập. Sáu từ có entropy lý thuyết bao nhiêu?

**Lời giải:** `H = 6 × log2(7776) ≈ 77,5 bit`. Nếu người dùng tự chọn sáu từ ưa thích thì không được dùng công thức này.

### Bài 7 — CSPRNG không khả dụng

**Đề:** Trình duyệt không hỗ trợ `crypto.getRandomValues`, nhóm quyết định dùng `Math.random()` tạm để không gián đoạn đăng ký.

**Lời giải:** Không an toàn. Generator phải **từ chối** hoặc dùng phương án thay thế đã được thiết kế và đánh giá, không downgrade âm thầm sang RNG không dành cho bí mật.

### Bài 8 — Mật khẩu dài với bcrypt legacy

**Đề:** Một hệ thống cũ dùng bcrypt có hành vi chỉ xử lý 72 byte đầu, nhưng UI generate chuỗi 100 byte và vẫn tuyên bố cả 100 byte được bảo vệ. Sai ở đâu?

**Lời giải:** Nếu verifier thực sự chỉ xét 72 byte đầu, phần sau không đóng góp vào xác minh; một số phiên bản còn có thể từ chối input. Cần kiểm thử behavior thật, giới hạn generator theo contract tạm thời và lên kế hoạch nâng cấp thay vì truncate âm thầm.

### Bài 9 — SHA-256 trực tiếp để lưu mật khẩu ngẫu nhiên

**Đề:** Vì generator sinh mật khẩu rất mạnh, nhóm muốn lưu `SHA256(password)` trực tiếp trong DB để login nhanh. Có nên?

**Lời giải:** Không. Độ mạnh mật khẩu không thay đổi yêu cầu password storage. Dùng Argon2id (hoặc KDF được duyệt) cùng salt mới và cost đủ phù hợp, tăng khả năng chống đoán ngoại tuyến khi người dùng chọn mật khẩu khác hoặc có lỗi nguồn sinh.

### Bài 10 — Rejection sampling

**Đề:** Policy legacy buộc đủ bốn nhóm ký tự. Generator chọn đều từ alphabet, nếu chuỗi không đạt thì sinh lại toàn bộ. Có tác dụng gì tới phân phối?

**Lời giải:** Nếu mỗi chuỗi ban đầu được chọn đều và độc lập, những chuỗi **thỏa policy** được chấp nhận với xác suất ngang nhau. Nhưng không gian hợp lệ nhỏ hơn `A^L`, nên không thể lấy entropy của tập đầy đủ như thể ràng buộc không tồn tại. Có timeout/giới hạn thử và không fallback RNG yếu.

### Bài 11 — Token và mật khẩu

**Đề:** `secrets.token_urlsafe(32)` được dùng tạo reset token. Có thể dùng nó làm password verifier lưu trực tiếp trong DB mà không cần hash nữa không?

**Lời giải:** Không nên nhầm **token entropy cao** với **password verifier**. Token reset có TTL/single-use, có thể lưu digest để kiểm tra; mật khẩu dùng lâu dài để đăng nhập vẫn phải hash bằng password KDF đã được phê duyệt với salt và cost. Đừng lưu password rõ trong DB.

### Bài 12 — Generator đúng, audit sai

**Đề:** Password manager tạo mật khẩu ngẫu nhiên bằng CSPRNG nhưng frontend `console.log` chuỗi đó để debug và gửi error report gồm form values. Rủi ro?

**Lời giải:** Bí mật có thể bị đọc từ console, log và nhà cung cấp telemetry. Xóa logging/thu thập form nhạy cảm, dùng field allowlist, hạn chế scripts, kiểm tra APM và test trên dữ liệu giả. Nguồn random mạnh không cứu được bí mật đã bị rò rỉ.

## 15. Checklist triển khai và tiêu chí hoàn thành

- [ ] Generator dùng **CSPRNG của nền tảng**, không dùng `random`, `Math.random()`, timestamp/PID hay PRNG tự seed cho bí mật.
- [ ] Khi secure random lỗi, dừng thao tác và báo lỗi an toàn; **không fallback yếu**.
- [ ] Alphabet/wordlist có kích thước, thành phần, phiên bản rõ ràng; không trùng ký tự/từ khi cần phân phối đều.
- [ ] Chọn ký tự bằng `secrets.choice`, `secrets.randbelow`, `crypto.randomInt` hoặc rejection sampling đúng; tránh modulo bias.
- [ ] Entropy được nêu theo **thuật toán sinh thực tế** và điều kiện chọn đều/độc lập, không đánh giá bằng hình thức/mẫu của mật khẩu.
- [ ] Độ dài và tập ký tự tương thích với hệ thống đích; không cắt/trim/lowercase mật khẩu âm thầm.
- [ ] Nếu phải thỏa legacy composition policy, thực hiện rejection sampling và giới hạn số lần; không tự đặt cấu trúc cố định mà không đánh giá.
- [ ] Password manager/autofill/paste được hỗ trợ, không ép người dùng ghi nhớ một chuỗi quá phức tạp.
- [ ] Passphrase dùng **wordlist đủ lớn, đáng tin, không trùng**, chọn từ bằng CSPRNG và có encoding nhất quán.
- [ ] Mỗi dịch vụ/tài khoản có mật khẩu **riêng**, không tái sử dụng một chuỗi mạnh ở nhiều nơi.
- [ ] Mật khẩu mới được kiểm tra độ dài, blocklist bị lộ và policy khác trên **server**, không chỉ tin frontend.
- [ ] Server tạo verifier bằng Argon2id hoặc KDF được phê duyệt với **salt ngẫu nhiên mới và cost phù hợp**.
- [ ] Xác minh mật khẩu cũ dùng API verify với salt/param lưu; nâng cấp hash chỉ khi điều kiện an toàn và giao dịch đúng.
- [ ] Phân biệt mật khẩu với salt, pepper, reset token, session token và API key; mỗi loại có vòng đời/chính sách lưu riêng.
- [ ] Không ghi mật khẩu/token plaintext vào request log, URL, analytics, APM, trace, crash report, clipboard telemetry hoặc email.
- [ ] Kiểm thử Unicode, giới hạn byte, bcrypt legacy, lỗi nguồn RNG, không có Web Crypto và tương thích password manager.
- [ ] Có kiểm thử rò rỉ dữ liệu qua mọi sink và test môi trường production-like với dữ liệu giả.
- [ ] Có MFA/passkeys, rate limiting, bảo vệ DB/backup và kiểm soát truy cập song song với generator.

**Tiêu chí hoàn thành:** Bạn giải thích và triển khai được **random password generation** bằng CSPRNG với chiều dài/bảng ký tự phù hợp, tính entropy **đúng theo phân phối**, tránh modulo bias, hỗ trợ passphrase và password manager, xử lý lỗi mà không downgrade; đồng thời biết rằng **mật khẩu ngẫu nhiên chỉ an toàn khi được giữ kín và được lưu bằng password KDF thích hợp** trong một hệ thống xác thực nhiều lớp.

### Tài liệu tham khảo

- [Python `secrets` — Generate secure random numbers for managing secrets](https://docs.python.org/3/library/secrets.html): `choice`, `randbelow`, `token_bytes`, `token_urlsafe`.
- [Python `random` — Warning](https://docs.python.org/3/library/random.html): cảnh báo module `random` không dùng cho mục đích mật mã.
- [MDN — Crypto.getRandomValues()](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/getRandomValues): bộ sinh số ngẫu nhiên mật mã trong browser.
- [Node.js crypto.randomInt](https://nodejs.org/api/crypto.html#cryptorandomintmin-max-callback): tạo số nguyên random trong khoảng, tránh modulo bias.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): chính sách mật khẩu, hỗ trợ password managers và xác thực.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt và chi phí KDF.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): nguyên tắc về mật khẩu, blocklist và các chính sách xác thực.
- [EFF Dice-Generated Passphrases](https://www.eff.org/dice): khái niệm tạo passphrase từ wordlist bằng lựa chọn ngẫu nhiên.
