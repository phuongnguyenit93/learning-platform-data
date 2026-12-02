# Hash một vòng: vì sao không đủ an toàn để lưu mật khẩu?

**Chương:** Thuật toán lỗi thời  
**Chủ đề:** Hash một vòng  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, chọn tham số chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện việc lưu mật khẩu bằng **một lần hash nhanh** như `SHA256(password)`, `SHA512(password)`, `MD5(password)` hoặc `SHA256(salt || password)`.
2. Giải thích vì sao tính **chống tìm tiền ảnh** của hàm hash thông dụng không đồng nghĩa an toàn trước **dò đoán mật khẩu ngoại tuyến**.
3. Phân biệt vai trò của **salt**, **pepper**, **work factor** và **memory-hardness**; hiểu tại sao chỉ thêm salt không sửa được nhược điểm của một vòng hash.
4. Chọn **Argon2id**, hoặc scrypt/bcrypt/PBKDF2 khi có lý do phù hợp, thay vì tự ghép nhiều hàm hash không có thiết kế được thẩm định.
5. Lập kế hoạch chuyển password verifier legacy một vòng sang thuật toán hiện hành mà không làm gián đoạn truy cập hoặc tạo đường đăng nhập yếu.
6. Thiết kế kiểm thử và giám sát để phát hiện cả lưu trữ hash yếu lẫn các đường xác thực bỏ qua cơ chế mới.

## 1. “Hash một vòng” nghĩa là gì?

Một **hàm hash mật mã thông dụng** như SHA-256 nhận dữ liệu có độ dài bất kỳ rồi tạo ra một digest có độ dài cố định. Nó hữu ích để tạo dấu vân tay dữ liệu, phát hiện thay đổi và làm thành phần của nhiều giao thức mật mã.

Trong ngữ cảnh mật khẩu, **hash một vòng** là cách ứng dụng tính digest nhanh một lần trên mật khẩu, có thể có thêm một số dữ liệu bên cạnh:

```text
Cách 1 — không salt:
  verifier = SHA256(password)

Cách 2 — có salt nhưng vẫn chỉ một vòng SHA-256:
  verifier = SHA256(salt || password)

Cách 3 — dùng digest dài hơn:
  verifier = SHA512(password)

Cách 4 — thuật toán hash cũ:
  verifier = MD5(password)
```

Bốn cách trên **không phải password hashing được khuyến nghị** cho bộ xác minh mật khẩu. Một số hệ thống có thể dùng các biến thể `SHA1`, `SHA256` hay `SHA512` với cách nối salt và mật khẩu khác nhau; cần nhận diện **đúng định dạng thực tế** trước khi kiểm thử hoặc nâng cấp.

**Vì sao dùng chữ “một vòng”?** Trọng tâm không phải SHA-256 thực hiện chính xác bao nhiêu bước xử lý nội bộ, mà là **ứng dụng gọi một hàm hash tổng quát một lần** và không sử dụng cơ chế password KDF có **chi phí điều chỉnh được**. “Một lần gọi SHA-256” không tương đương một “vòng” của PBKDF2, bcrypt hoặc Argon2id.

### Hash mật khẩu khác mã hóa dữ liệu

- **Mã hóa hai chiều** cho phép giải mã bản rõ nếu có khóa tương ứng.
- **Hash mật mã thông dụng** tạo digest một chiều nhưng thường được tối ưu để xử lý dữ liệu **rất nhanh**.
- **Password KDF** tạo bộ xác minh một chiều và cố ý tiêu tốn tài nguyên cho mỗi mật khẩu ứng viên, thường có salt và tham số chi phí.

Hash một vòng có thể vẫn là phép biến đổi một chiều theo nghĩa mật mã, nhưng **không thích hợp làm bộ xác minh cho bí mật do con người chọn**.

## 2. Vấn đề cốt lõi: mật khẩu là tập ứng viên dễ dự đoán

Đối với dữ liệu ngẫu nhiên đủ dài, việc tìm một thông điệp bất kỳ khớp một digest SHA-256 có thể cực kỳ khó. Nhưng mật khẩu người dùng **không được lấy ngẫu nhiên đồng đều từ toàn bộ không gian đầu vào của SHA-256**.

Người dùng thường chọn một trong các nhóm sau:

- Chuỗi phổ biến, từ điển hoặc biến thể có thêm chữ số/dấu câu.
- Tên riêng, năm, ngôn ngữ, tên dịch vụ hoặc thông tin dễ suy đoán.
- Một mật khẩu đã bị lộ ở dịch vụ khác.
- Passphrase nhiều từ nhưng có quy luật hoặc lấy từ một câu trích dẫn dễ tìm.

Kẻ tấn công **không cố giải ngược SHA-256 bằng một thuật toán thần kỳ**. Họ lựa chọn các mật khẩu ứng viên có khả năng xuất hiện cao rồi tính hash và so sánh. Số ứng viên thường cần thử có thể nhỏ hơn cực nhiều so với không gian (2^{256}) giá trị digest.

Ví dụ minh họa, không dùng làm mật khẩu thật:

```text
Bản ghi bị lộ:
  verifier = SHA256(mật_khẩu_gốc)

Kẻ tấn công:
  for candidate in danh_sách_ứng_viên:
      if SHA256(candidate) == verifier:
          tìm_thấy_mật_khẩu(candidate)
          break
```

Không cần biết cách “giải mã” SHA-256; chỉ cần **thử ứng viên**. Đây là lý do dùng một vòng SHA-256/512 để lưu mật khẩu là sai, kể cả khi bản thân SHA-256 chưa bị phá vỡ theo nghĩa tìm tiền ảnh chung.

## 3. Kịch bản lộ database và dò đoán ngoại tuyến

Giả sử bảng tài khoản chứa `username` và `SHA256(password)`. Kẻ tấn công lấy được bản sao database bằng SQL injection, quyền DB bị đánh cắp, backup cấu hình sai hoặc một sự cố khác.

Khi đã có bản sao bảng, đối phương có thể:

1. Tải danh sách các mật khẩu phổ biến hoặc được điều chỉnh theo ngữ cảnh.
2. Tính SHA-256 ứng với từng ứng viên trên **phần cứng riêng**.
3. Đối chiếu với digest trong bản sao DB.
4. Nếu trùng, dùng mật khẩu được đoán trong luồng đăng nhập hoặc thử ở dịch vụ khác nếu người dùng tái sử dụng.

```mermaid
flowchart TD
    A["Ứng dụng lưu SHA-256 một vòng"] --> B["DB chứa password digest"]
    B --> C["Bản sao DB bị lộ"]
    C --> D["Kẻ tấn công thử ứng viên offline"]
    D --> E["Hàm hash nhanh: chi phí mỗi ứng viên thấp"]
    E --> F["Mật khẩu dễ đoán có nguy cơ bị tìm ra"]
    F --> G["Thử đăng nhập / credential stuffing"]
    G --> H["Cần phản ứng sự cố, MFA và thay credential"]
```

**Rate limit của API không áp dụng cho phần thử đoán offline.** Giới hạn “5 lần đăng nhập sai/phút”, CAPTCHA, chờ 30 giây hay khóa theo IP chỉ tác động các request đi qua máy chủ. Những biện pháp này vẫn cần để chống **brute force trực tuyến**, nhưng không sửa được thiết kế lưu mật khẩu quá nhanh sau lộ DB.

### Chi phí tính nhanh khác gì chi phí tính chậm?

Giả sử hoàn toàn **giả định** hai cách lưu khác nhau:

| Thông số minh họa | Hash nhanh một vòng | Password KDF có work factor |
| --- | --- | --- |
| Mỗi ứng viên | Ít thao tác, tận dụng phần cứng song song tốt | Nhiều thao tác; có thể yêu cầu bộ nhớ đáng kể |
| Tốc độ thử trên thiết bị của kẻ tấn công | Có thể rất cao | Giảm xuống tùy KDF, tham số và phần cứng |
| Salt riêng | Có thể thêm nhưng không làm phép thử đắt đáng kể | Thường được hỗ trợ/lưu trong định dạng |
| Khả năng nâng chi phí theo thời gian | Không có tham số chuẩn của SHA-256 trực tiếp | Có work factor hoặc m/t/p |
| Chặn offline bằng rate limit máy chủ | Không | Không; KDF làm **từng phép thử** đắt hơn, chứ không áp đặt hạn mức từ xa |

Không nên gán một tốc độ cụ thể cho toàn bộ GPU, ASIC hoặc CPU chỉ từ bảng này. **Hiệu năng phụ thuộc phần cứng, bản triển khai và thuật toán**. Mục tiêu thiết kế là tạo độ khó cho mỗi ứng viên theo cơ chế được đánh giá, không dựa vào việc giấu tên hàm hash.

## 4. Vì sao SHA-256, SHA-512, SHA-1 và MD5 một vòng đều không phù hợp?

| Hàm hash dùng một vòng | Độ dài digest thường gặp | Vấn đề khi lưu mật khẩu |
| --- | --- | --- |
| **MD5** | 128 bit | Hash nhanh; còn có các điểm yếu mật mã khác. Không dùng làm password verifier |
| **SHA-1** | 160 bit | Hash nhanh; có các điểm yếu va chạm đã biết. Không dùng làm password verifier |
| **SHA-256** | 256 bit | Hash hiện đại và hữu ích trong nhiều bối cảnh, nhưng **quá nhanh** để lưu trực tiếp mật khẩu |
| **SHA-512** | 512 bit | Digest dài hơn không tạo work factor hoặc entropy cho mật khẩu; vẫn không phù hợp nếu chỉ hash một vòng |

Cần phân biệt **hai loại vấn đề**:

1. **Va chạm của hàm hash** (*collision*): tìm hai thông điệp khác nhau có cùng digest. Đây là một nhóm thuộc tính mật mã quan trọng của MD5/SHA-1.
2. **Đoán mật khẩu từ các ứng viên**: kẻ tấn công thử các mật khẩu có khả năng cao và tính digest của từng ứng viên. Tấn công này không cần khai thác va chạm.

Ngay cả khi dùng SHA-256 có đặc tính chống va chạm và tìm tiền ảnh phù hợp với nhiều ứng dụng, tính nhanh của nó **vẫn làm người dùng có mật khẩu dễ đoán gặp nguy hiểm**. Do đó câu “SHA-256 an toàn nên dùng SHA-256 một vòng lưu password cũng an toàn” là kết luận sai về **mô hình đe dọa**.

### Thay SHA-256 bằng SHA-512 có cải thiện vấn đề không?

Không giải quyết được cốt lõi. Tăng độ dài digest không làm một mật khẩu phổ biến trở thành bí mật ngẫu nhiên mạnh và không tạo ra cơ chế điều chỉnh chi phí xác minh. Kẻ tấn công vẫn có thể thử ứng viên với hàm hash được tối ưu để chạy nhanh.

### Tự lặp SHA-256 nhiều lần có trở thành PBKDF2 không?

Không. Một cấu trúc tùy tiện kiểu:

```text
x = SHA256(password)
lặp N lần: x = SHA256(x)
```

không tương đương PBKDF2-HMAC hoặc Argon2id. Cấu trúc này có thể có hành vi tốn CPU, nhưng thiếu thiết kế, định dạng, đánh giá, bảo vệ salt và quản lý tham số của password KDF chuẩn. Nếu cần KDF theo số vòng, hãy dùng **PBKDF2-HMAC được thư viện hỗ trợ**, không tự tạo “SHA-256 của SHA-256 ...”.

## 5. Salt một vòng: tốt hơn không salt nhưng vẫn chưa đủ

Salt là dữ liệu ngẫu nhiên **riêng cho từng mật khẩu**. Khi dùng salt, hai tài khoản trùng mật khẩu có thể tạo digest khác nhau, và kẻ tấn công không còn dễ áp dụng nguyên một bảng tính trước chung cho tất cả bản ghi.

```text
Không salt:
  A.password = "example123" -> SHA256("example123")
  B.password = "example123" -> SHA256("example123")
  => hai digest giống nhau

Có salt:
  A.salt = random_A -> SHA256(random_A || "example123")
  B.salt = random_B -> SHA256(random_B || "example123")
  => thông thường hai digest khác nhau
```

Salt tạo ra lợi ích thực sự, nhưng **không làm mỗi phép SHA-256 của ứng viên trở thành một phép tính đắt đỏ**. Kẻ tấn công sở hữu DB có cả salt thường chỉ phải tính:

```text
SHA256(salt_của_tài_khoản || candidate)
```

cho các ứng viên của tài khoản đó. Tốc độ một phép thử vẫn phụ thuộc một lời gọi hash nhanh.

| Phương án lưu | Chống việc so sánh trực tiếp hash trùng? | Có work factor phù hợp để chống offline? |
| --- | --- | --- |
| `SHA256(password)` | Không | Không |
| `SHA256(salt || password)` với salt riêng | Có, nếu salt đúng | **Không** |
| `PBKDF2-HMAC(password, salt, iterations)` | Có | Có chi phí CPU điều chỉnh được |
| `Argon2id(password, salt, m, t, p)` | Có | Có chi phí bộ nhớ và thời gian |
| `scrypt(password, salt, N, r, p)` | Có | Có chi phí bộ nhớ và CPU |
| `bcrypt(password, cost, salt)` | Có | Có work factor CPU; phải xử lý giới hạn 72 byte |

Nếu cơ sở dữ liệu đã có salt nhưng hash vẫn chỉ một vòng, **đừng đánh dấu hệ thống là “đã xử lý hoàn toàn lỗ hổng password hashing”**.

## 6. Pepper có sửa được hash một vòng không?

**Pepper** là một bí mật hệ thống được giữ **ngoài DB**, có thể kết hợp với thuật toán password hashing. Ví dụ một hệ thống dùng HMAC với khóa pepper có thể khiến bản sao DB đơn thuần không đủ để kiểm tra ứng viên offline.

Tuy nhiên:

- Nếu pepper bị lộ cùng DB, hệ thống dùng một lần SHA-256/HMAC vẫn **thử mật khẩu rất nhanh**.
- Nếu ứng dụng có thể gọi phép xử lý pepper không giới hạn, kẻ tấn công chiếm ứng dụng hoặc quyền gọi có thể lợi dụng dịch vụ như một công cụ thử đoán.
- Pepper có vòng đời, phân quyền, rotation và rủi ro mất khóa riêng; không được lưu cạnh password hash trong cùng database.
- Pepper **không thay thế salt** riêng cho từng bản ghi và **không thay thế work factor** của password KDF.

Một thiết kế có pepper hợp lý thường đặt pepper **bên ngoài DB** và dùng một sơ đồ phối hợp đã được đánh giá với Argon2id, scrypt, bcrypt hoặc PBKDF2. Không giải quyết vấn đề hash một vòng bằng cách nối chuỗi bí mật vào SHA-256 rồi tuyên bố thuật toán có cùng đặc tính chống brute force như KDF hiện đại.

## 7. Các thuật toán thay thế cần hiểu đúng

### 7.1. Argon2id: thường ưu tiên cho hệ thống mới

Argon2id là password KDF **memory-hard**, có ba tham số chính:

- `m` / `memory_cost`: lượng bộ nhớ làm việc.
- `t` / `time_cost`: số lượt xử lý.
- `p` / `parallelism`: mức song song trong một phép KDF.

Một cấu hình minh họa `m=65536 KiB`, `t=3`, `p=1` sử dụng khoảng **64 MiB vùng nhớ chính mỗi phép tính**, trước khi tính overhead. Đây **không phải** bộ tham số bắt buộc; cần đối chiếu hướng dẫn hiện hành và benchmark trong môi trường thực.

Argon2id khiến đối phương phải đối mặt với chi phí CPU và bộ nhớ thay vì chỉ một phép SHA-256 nhanh, đồng thời máy chủ phải kiểm soát số phép hash/verify đồng thời để tránh cạn RAM.

### 7.2. scrypt: password KDF memory-hard khác

scrypt có tham số `N`, `r`, `p`, thiết kế nhằm tăng chi phí dùng bộ nhớ và tính toán. Nó là phương án hợp lý trong nhiều môi trường khi Argon2id không khả dụng. Không lấy tham số Argon2id áp dụng trực tiếp cho scrypt; cần dùng tài liệu và benchmark của thư viện cụ thể.

### 7.3. bcrypt: có work factor, nhưng lưu ý dữ liệu đầu vào

bcrypt cung cấp cost thường tăng theo thang gần `2^cost`, làm mỗi phép thử tốn CPU. Bcrypt thường xuất hiện trong hệ thống cũ và vẫn có thể được dùng đúng cách để **xác minh hash legacy**.

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte đầu vào**; một số phiên bản thư viện từ chối đầu vào dài thay vì cắt âm thầm. Vì thế bcrypt cần thiết kế kiểm soát Unicode, độ dài và migration cẩn thận, nhất là khi người dùng có passphrase dài.

### 7.4. PBKDF2-HMAC: có vòng lặp, nhưng không memory-hard

PBKDF2 dùng HMAC (ví dụ HMAC-SHA256) lặp theo tham số `iterations` và salt riêng. Nó tạo chi phí CPU điều chỉnh được và có hệ sinh thái chuẩn hóa lâu đời. Tuy nhiên PBKDF2 **không dùng lượng bộ nhớ lớn theo thiết kế** như Argon2id/scrypt, nên phải đánh giá khả năng thử đoán song song của đối phương.

PBKDF2 có thể phù hợp trong môi trường bị ràng buộc bởi tiêu chuẩn, thư viện hoặc khả năng tương thích. Không suy ra “PBKDF2 600.000 vòng mạnh hơn Argon2id t=3” bằng việc so hai con số; đơn vị và cơ chế khác nhau.

### Bảng quyết định tóm tắt

| Nhu cầu | Lựa chọn nên đánh giá |
| --- | --- |
| Dự án mới, thư viện và RAM phù hợp | **Argon2id** |
| Không thể dùng Argon2id nhưng hỗ trợ password KDF memory-hard | **scrypt** |
| Dịch vụ đang có dữ liệu bcrypt cũ | Giữ nhánh **bcrypt verify** và lên kế hoạch nâng cấp |
| Ràng buộc tiêu chuẩn/khả năng tương thích cụ thể | **PBKDF2-HMAC** với tham số và bản triển khai đáp ứng yêu cầu |
| Một vòng SHA-256/512/MD5 hoặc SHA-1 để lưu password | **Không tiếp tục tạo verifier mới**; lên kế hoạch migration |

## 8. Ví dụ Python: một vòng SHA-256 so với Argon2id

Đoạn mã **không an toàn** sau chỉ để nhận diện một anti-pattern. **Không sử dụng để tạo password verifier trong hệ thống mới.**

```python
import hashlib

def insecure_password_hash(password: str) -> str:
    # SAI cho lưu mật khẩu: chỉ một lần SHA-256, không salt, không cost.
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

# Ví dụ minh họa với dữ liệu giả:
print(insecure_password_hash("synthetic-password-only"))
```

Thêm salt vào mã trên có thể ngăn kết quả trùng giữa các bản ghi, nhưng **mỗi ứng viên vẫn chỉ cần một lần SHA-256**:

```python
import hashlib
import secrets

def still_insecure_password_hash(password: str) -> tuple[bytes, bytes]:
    salt = secrets.token_bytes(16)  # Salt ngẫu nhiên riêng.
    digest = hashlib.sha256(salt + password.encode("utf-8")).digest()
    return salt, digest

# VẪN SAI để lưu mật khẩu: không có password work factor.
```

### Mẫu tạo và xác minh bằng Argon2id

Dùng thư viện `argon2-cffi`, để thư viện tạo salt riêng, định dạng hash gồm thuật toán, version, tham số và dữ liệu cần xác minh:

```python
# python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, chỉ để minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def create_password_verifier(password: str) -> str:
    # Trước bước này: kiểm tra chính sách mật khẩu, kích thước input,
    # chuẩn hóa Unicode (nếu có), mật khẩu bị lộ và chống lạm dụng.
    return hasher.hash(password)

def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        # API verify đọc salt/tham số từ encoded_hash.
        return hasher.verify(encoded_hash, password)
    except (InvalidHashError, VerificationError):
        return False
```

Một chuỗi Argon2id thường có cấu trúc minh họa:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

`<salt-encoded>` và `<hash-encoded>` là chỗ giữ chỗ, **không phải hash có thể dùng thật**. Không tự “giải mã” chuỗi hash hoặc so sánh hai chuỗi hash mới tạo bằng `==`: salt riêng làm hai lần hash cùng mật khẩu thường cho kết quả khác nhau.

**Giới hạn của ví dụ:** chưa bao gồm HTTP body limit, rate limit, MFA, reset mật khẩu, quản lý phiên, pepper và cập nhật DB tranh chấp. Các phần đó phải được xử lý ở kiến trúc ứng dụng. Giá trị `64 MiB, t=3` là ví dụ học tập; không dùng làm cấu hình production trước khi benchmark và đánh giá yêu cầu bảo mật.

## 9. Dùng một vòng SHA-256 ở đâu vẫn hợp lý?

Kết luận “không dùng hash một vòng lưu password” **không có nghĩa mọi ứng dụng của SHA-256/512 đều sai**.

### Trường hợp A — Kiểm tra tính toàn vẹn

SHA-256 có thể dùng để tạo digest nhằm phát hiện thay đổi dữ liệu khi mô hình tin cậy và yêu cầu tính toàn vẹn phù hợp. Nếu cần chống việc đối phương **chủ động sửa** cả dữ liệu lẫn digest, một hash không khóa đơn thuần không đủ; cần MAC hoặc chữ ký số tùy mô hình.

### Trường hợp B — Reset token ngẫu nhiên có entropy cao

Một reset token được sinh từ **32 byte ngẫu nhiên bằng CSPRNG** có 256 bit entropy trước khi mã hóa. Khác với mật khẩu người dùng, nó không có từ điển ứng viên cấu trúc dễ đoán. Với token đúng nghĩa này, lưu **SHA-256 digest** để tra cứu/xác minh có thể phù hợp, cùng các điều kiện:

- Token có hạn dùng ngắn, mục đích rõ, dùng một lần và liên kết với tài khoản/luồng.
- Không ghi token gốc vào log, analytics, email template debug hoặc đường referrer bị lộ.
- Giới hạn yêu cầu phát hành và số lần thử; xử lý race/tiêu thụ token nguyên tử.
- Không áp dụng cách này một cách máy móc cho **OTP sáu chữ số** hoặc mã khôi phục có entropy thấp; chúng cần thêm cơ chế bảo vệ phù hợp với không gian mã.

```python
import hashlib
import secrets

def create_high_entropy_reset_token() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    stored_digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, stored_digest

# Đây chỉ là ví dụ sinh token ngẫu nhiên và digest.
# Hệ thống thực cần TTL, giới hạn thử, tiêu thụ nguyên tử và kênh gửi an toàn.
```

### Trường hợp C — Là thành phần bên trong password KDF

PBKDF2-HMAC-SHA256 **có sử dụng SHA-256 bên trong HMAC**, nhưng toàn bộ cấu trúc PBKDF2 có salt và nhiều vòng lặp. Điều đó **không tương đương** `SHA256(password)`.

Tương tự, có thuật toán dùng các primitive mật mã thông dụng làm khối xây dựng. Sự an toàn phải được đánh giá dựa trên **cả sơ đồ KDF**, không phải chỉ từ việc tên SHA-256 xuất hiện trong mã.

## 10. Phát hiện password hash một vòng trong hệ thống cũ

Trước khi sửa, nhóm kỹ thuật cần kiểm kê nơi password verifier được tạo và xác minh. Các dấu hiệu gợi ý (không phải bằng chứng duy nhất):

| Dấu hiệu | Cần kiểm tra |
| --- | --- |
| Trong code có `hashlib.sha256(password.encode()).hexdigest()` | Có đang tạo verifier để lưu DB hay chỉ dùng hash cho mục đích khác? |
| Cột `password_hash` luôn chứa 64 ký tự hex | Có thể là SHA-256; **không kết luận chỉ từ độ dài** |
| Cột chứa 32 ký tự hex hoặc 40 ký tự hex | Có thể liên quan MD5/SHA-1; xác nhận bằng luồng tạo/verify thực tế |
| Có trường `salt` nhưng không có work factor | Có thể đang lưu `SHA256(salt || password)` một vòng |
| Code gọi SHA-256 nhiều lần trong một vòng lặp tự viết | Cần đánh giá sơ đồ tự thiết kế, không coi là password KDF chuẩn |
| Một endpoint dùng bcrypt, endpoint khác vẫn tạo SHA-256 | Có rủi ro **đường tạo password yếu** còn tồn tại |
| Verify dùng cùng một SHA-256 hex ở nhiều service | Cần kiểm kê chính sách/định dạng xuyên ứng dụng |

**Không dựa duy nhất vào độ dài hash để phân loại thuật toán.** 64 ký tự hex có thể là kết quả của các cách mã hóa khác nhau. Phải căn cứ định dạng có version, mã tạo/verifier và dữ liệu legacy đã được xác nhận.

Nguồn cần kiểm tra trong phạm vi kiểm toán được phép: đăng ký, đăng nhập, đổi mật khẩu, quên mật khẩu, reset token, tài khoản được tạo bởi admin, SSO bridge, job import và service mobile/API cũ. Một đường yếu bị bỏ sót vẫn có thể sinh ra verifier dễ đoán.

## 11. Chuyển đổi hash một vòng sang password KDF

### Vì sao không thể “nâng cấp toàn bộ hash” chỉ bằng SQL?

Với mật khẩu người dùng `P`, database cũ có `H = SHA256(P)`. Để tạo `Argon2id(P, salt, m, t, p)`, hệ thống cần **P**, không thể giải mã `H` để lấy lại P.

Một cách xử lý sai thường gặp:

```text
new_verifier = Argon2id(old_sha256_digest, new_salt)
```

Điều này không tương đương `Argon2id(P, new_salt)`. Nếu kẻ tấn công đã có bản sao database cũ gồm `old_sha256_digest`, giá trị đó có thể đóng vai trò **bí mật thay thế** cho sơ đồ bọc mới; cách làm này không xóa được hậu quả lộ hash nhanh cũ và khiến tương thích/kiểm tra trở nên phức tạp.

### Phương án khuyến nghị: verify cũ, rehash đúng mật khẩu

Một luồng chuyển đổi thường dùng:

1. **Ngừng tạo hash một vòng** trong đăng ký, đổi mật khẩu, reset và các endpoint khác; bộ xác minh mới dùng KDF hiện hành.
2. Gắn hoặc xác định **`scheme_version`** cho dữ liệu cũ, chẳng hạn `legacy_sha256_unsalted_v1` hoặc `legacy_sha256_salted_v1`; không tự suy đoán từ mọi chuỗi dài 64 ký tự.
3. Khi người dùng đăng nhập, xác minh mật khẩu ứng viên bằng **đúng quy tắc legacy** đã tạo bản ghi: byte encoding, vị trí salt, chuẩn hóa Unicode, prefix và biến thể thuật toán.
4. **Chỉ sau verify thành công**, tạo hash Argon2id từ **mật khẩu ứng viên gốc vừa được chứng minh**, với salt ngẫu nhiên mới và tham số hiện hành.
5. Cập nhật password verifier có điều kiện để không ghi đè mật khẩu được đổi/reset trong lúc rehash đang chạy.
6. Ghi lại việc chuyển đổi, nhưng không ghi mật khẩu gốc, salt/hash vào log theo cách không cần thiết.
7. Đối với tài khoản không còn đăng nhập, cân nhắc **bắt buộc đặt lại mật khẩu** qua quy trình khôi phục an toàn. Nếu từng có lộ DB, đánh giá biện pháp ứng phó riêng thay vì chờ migration tự nhiên.

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Đọc scheme/version của verifier"]
    B --> C{"Loại verifier?"}
    C -->|Hash một vòng legacy| D["Verify bằng đúng quy tắc cũ"]
    C -->|Argon2id hiện hành| E["Verify Argon2id"]
    C -->|Không hỗ trợ| F["Từ chối/khôi phục có kiểm soát"]
    D --> G{"Mật khẩu đúng?"}
    E --> G
    G -->|Không| H["Từ chối chung, rate limit"]
    G -->|Có| I{"Cần nâng cấp?"}
    I -->|Có| J["Argon2id từ mật khẩu vừa verify + salt mới"]
    J --> K["Cập nhật DB có điều kiện"]
    K --> L["Tiếp tục MFA / kiểm tra phiên"]
    I -->|Không| L
```

### Pseudocode nâng cấp có kiểm soát

```text
login(account_id, candidate_password):
    record = load_verifier(account_id)

    if record.scheme == "legacy_sha256_v1":
        # Chỉ cho phép scheme legacy đã biết rõ; không tự thử mọi kiểu hash.
        ok = verify_exact_legacy_sha256(candidate_password, record)
    elif record.scheme == "argon2id_v1":
        ok = argon2id_verify(candidate_password, record.password_hash)
    else:
        reject_unsupported_scheme()

    if not ok:
        record_failure_and_apply_rate_limit()
        reject_login()

    if needs_rehash(record):
        new_hash = argon2id_hash(
            candidate_password,
            fresh_random_salt,
            current_m_t_p,
        )
        compare_and_swap_password_hash(
            account_id,
            expected_old_record=record,
            replacement=new_hash,
        )

    complete_mfa_and_session_checks()
```

Đây là **pseudocode**, không phải mã chạy trực tiếp. Các hệ thống thực tế có thể dùng trường scheme riêng hoặc định dạng hash chứa metadata. Khi đồng thời có yêu cầu reset mật khẩu, đổi mật khẩu hoặc thu hồi tài khoản, phải kiểm tra phiên bản bản ghi để tránh **ghi đè trạng thái mới bằng kết quả của đăng nhập cũ**.

### Có nên bắt buộc đặt lại ngay cho mọi tài khoản?

Tùy mức độ rủi ro. Nếu **đã có sự cố lộ DB chứa hash một vòng**, nguy cơ mật khẩu bị đoán có thể lớn; chỉ rehash khi lần đăng nhập tiếp theo không thu hồi các mật khẩu gốc mà kẻ tấn công đã đoán được. Có thể cần đặt lại mật khẩu hàng loạt, thu hồi phiên/refresh token và tăng MFA, theo phương án ứng phó sự cố.

Nếu chưa có dấu hiệu lộ DB nhưng cần cải thiện hệ thống, có thể lập kế hoạch migration dần, ưu tiên tài khoản đặc quyền và chủ động xử lý tài khoản ít hoạt động. Dù theo hướng nào, ngừng tạo **hash yếu mới** là bước bắt buộc.

## 12. Vì sao không chỉ đổi metadata hoặc công bố đã sửa?

| “Cách sửa” sai | Vấn đề |
| --- | --- |
| Đổi tên cột từ `sha256_hash` thành `password_hash` | Chỉ đổi tên, không đổi bộ xác minh |
| Đổi `scheme` thành `argon2id` nhưng giữ digest SHA-256 | Thuật toán verify mới sẽ không khớp |
| Thêm salt vào trường DB mà không tính lại verifier | Hash cũ không có thành phần salt đúng cách |
| Lặp lại `SHA256(old_hash)` 100 lần | Không tương đương hash KDF từ mật khẩu gốc và vẫn phụ thuộc dữ liệu yếu cũ |
| Giữ cả SHA-256 cũ và Argon2id mới trong DB để dự phòng mãi | Một bộ xác minh yếu còn tồn tại tạo đường đoán offline dễ hơn |
| Thêm rate limit sau khi DB đã lộ | Không chặn hoạt động thử ứng viên offline |
| Dùng pepper nhưng lưu pepper cùng DB | Đánh mất ranh giới bí mật bổ sung |
| Tắt cảnh báo “hash yếu” mà không sửa luồng tạo password | Rủi ro vẫn tiếp diễn |

Khi migration, có thể cần tạm giữ nhánh verify legacy **cho các bản ghi chưa chuyển đổi**, nhưng không nên duy trì **hai verifier độc lập cho cùng một mật khẩu** lâu hơn cần thiết. Sau khi chuyển đổi thành công, xóa verifier legacy và không để bản sao raw hash yếu còn có thể truy cập tùy tiện trong cache, export, log hoặc hệ thống phụ trợ.

## 13. Phòng đoán mật khẩu qua API vẫn cần thiết

Dùng Argon2id/scrypt/bcrypt/PBKDF2 làm mỗi lần verify tốn tài nguyên, nhưng kẻ tấn công cũng có thể dùng chính API để tiêu hao CPU/RAM nếu không có bảo vệ.

Nên phối hợp:

- **Rate limit đa chiều** theo tài khoản, nguồn truy cập, hành vi bất thường và mức rủi ro; tránh chỉ chặn IP hoặc khóa tài khoản vĩnh viễn sau vài lần sai.
- **Giới hạn kích thước input** và HTTP body; không cắt mật khẩu âm thầm, vẫn cần chấp nhận passphrase đủ dài theo chính sách.
- **Giới hạn số password KDF đồng thời**, hàng đợi hữu hạn, timeout và backpressure để không bị DoS khi nhiều login sai.
- **MFA/passkey** để giảm rủi ro khi mật khẩu bị đoán hoặc tái sử dụng; bảo vệ luồng khôi phục và reset riêng.
- **Tránh lộ thông tin tài khoản** qua thông báo lỗi; thiết kế biện pháp giảm chênh lệch thời gian có cân nhắc nguy cơ DoS.
- **Quản lý phiên/refresh token** và thu hồi quyền truy cập sau sự cố, đổi/reset mật khẩu.
- **Giám sát** số hash yếu còn lại, số bản ghi được rehash, thời gian verify p95/p99, tỷ lệ lỗi và lưu lượng bất thường.

Lưu ý về tài nguyên: nếu Argon2id dùng **64 MiB** bộ nhớ chính cho mỗi verify, **40 phép cùng chạy** có thể cần khoảng **2.560 MiB (2,5 GiB)** riêng cho KDF, trước overhead. Work factor cần được chọn theo **mô hình đe dọa và benchmark**, không phải cứ tăng vô hạn là càng tốt.

## 14. Kiểm thử phát hiện hash một vòng và migration

| Kịch bản | Kỳ vọng |
| --- | --- |
| Tạo tài khoản mới | Không còn sinh `SHA256(password)`, MD5 hoặc SHA-1 một vòng; dùng KDF hiện hành |
| Đổi mật khẩu/reset mật khẩu | Không tạo verifier legacy, dùng salt mới và tham số KDF hiện hành |
| Mật khẩu đúng với hash SHA-256 legacy đã biết | Verify thành công theo đúng policy cũ, sau đó tạo KDF hash mới |
| Mật khẩu sai với hash legacy | Verify thất bại; **không** nâng cấp hash |
| Hash legacy có salt theo quy tắc cũ | Verify đúng vị trí nối, encoding và quy tắc chuẩn hóa cũ |
| Hash không rõ scheme | Không tự đoán định dạng hay mở nhiều đường verify “thử hết” |
| Đăng nhập sau khi rehash | Chỉ xác minh bằng KDF mới, không còn nhánh SHA-256 cho bản ghi đó |
| Hash đã chuyển nhưng còn cột `legacy_hash` | Xóa hoặc loại bỏ bộ xác minh yếu theo kế hoạch migration |
| Hai request login cùng muốn rehash | CAS/transaction tránh ghi đè và không làm hỏng dữ liệu |
| Một request reset đang thay mật khẩu | Rehash từ login cũ không ghi đè mật khẩu mới |
| DB/hash bị lộ trong tình huống giả định | Ứng phó sự cố xét đến offline guessing, không chỉ bật CAPTCHA |
| Mật khẩu Unicode, dấu cách, chuỗi dài | Chính sách xử lý input nhất quán, không trim hoặc cắt âm thầm |
| Lượng login sai tăng nhanh | Rate limit/concurrency limit ngăn cạn CPU/RAM |
| Hash legacy còn trên backup | Có chính sách retention, hạn chế truy cập và cách khôi phục không tái kích hoạt scheme cũ |
| Log/trace/analytics | Không chứa mật khẩu gốc, prehash, pepper, reset token hoặc bộ xác minh không cần thiết |

Ngoài test code, nên có kiểm tra định kỳ trong CI/review để phát hiện **các lời gọi hash nhanh được dùng làm password verifier**. Tuy nhiên, việc tìm chuỗi `sha256` trong code **không đủ để kết luận lỗi**: SHA-256 cũng có ứng dụng hợp lệ như digest token entropy cao. Phải đánh giá **mục đích sử dụng**.

## 15. Bài tập tình huống

Một dịch vụ lâu năm có 150.000 tài khoản. Bản ghi lưu `username`, `salt` 16 byte và `SHA256(salt || UTF8(password))`. Nhóm kỹ thuật đề xuất ba phương án:

- **A:** giữ nguyên SHA-256 và tăng độ dài salt từ 16 lên 32 byte.
- **B:** dùng SHA-512 một vòng vì digest dài hơn.
- **C:** xác minh bản ghi cũ bằng quy tắc cũ; khi người dùng nhập mật khẩu đúng, tạo Argon2id hash mới với salt và tham số hiện hành; dừng tạo hash legacy ở mọi đường.

**Câu hỏi 1.** Phương án nào xử lý đúng điểm yếu gốc?

**Gợi ý:** **C**. Salt dài hơn không làm một phép SHA-256 đắt hơn đáng kể; SHA-512 một vòng vẫn nhanh. Password KDF với work factor phù hợp làm tăng chi phí thử mỗi ứng viên.

**Câu hỏi 2.** Nếu DB bị lộ và kẻ tấn công sở hữu cả salt, phương án A có chặn họ thử một mật khẩu ứng viên bằng SHA-256 không?

**Gợi ý:** Không. Họ tính `SHA256(salt_của_tài_khoản || candidate)` rất nhanh, dù salt là 16 hay 32 byte. Salt giúp phân tách bản ghi, không thay work factor.

**Câu hỏi 3.** Có thể lấy `SHA256(salt || password)` đã lưu làm đầu vào Argon2id để chuyển toàn bộ tài khoản mà không chờ người dùng đăng nhập không?

**Gợi ý:** Không nên coi đó là chuyển đổi sang `Argon2id(password)`. Nó tạo một scheme khác dùng digest legacy làm bí mật đầu vào và không giải quyết hậu quả nếu digest legacy từng bị lộ.

**Câu hỏi 4.** Vì sao hệ thống cần giữ scheme version trong giai đoạn chuyển đổi?

**Gợi ý:** Để biết bản ghi nào cần verify theo quy tắc SHA-256 cũ và bản ghi nào đã dùng Argon2id; tránh sai encoding/salt và tránh nhầm định dạng gây hỏng đăng nhập.

**Câu hỏi 5.** Nếu có bằng chứng backup DB với hash một vòng đã bị sao chép, có đủ để chỉ âm thầm rehash khi người dùng đăng nhập không?

**Gợi ý:** Không nhất thiết. Cần đánh giá rủi ro mất mật khẩu, có thể yêu cầu reset, tăng MFA và thu hồi phiên, đồng thời bảo vệ dữ liệu và theo dõi sự cố. Rehash không thu hồi mật khẩu mà đối phương đã đoán từ bản dump.

**Câu hỏi 6.** Nếu người dùng có mật khẩu rất dễ đoán, Argon2id có bảo đảm đối phương không tìm ra không?

**Gợi ý:** Không. Argon2id tăng chi phí mỗi ứng viên nhưng nếu mật khẩu nằm trong số thử đầu, vẫn có thể bị tìm thấy. Cần chính sách mật khẩu tốt, kiểm tra mật khẩu bị lộ và MFA/passkey.

## 16. Câu hỏi tự kiểm tra

**1. “Hash một vòng” có nghĩa thuật toán SHA-256 bên trong chỉ có một bước xử lý?**  
Không. Thuật ngữ ở đây mô tả việc ứng dụng dùng **một lời gọi hash nhanh tổng quát** thay vì password KDF có work factor điều chỉnh được.

**2. SHA-256 có an toàn cho kiểm tra tính toàn vẹn nhưng không phù hợp lưu mật khẩu không?**  
Có. Một primitive có thể phù hợp cho mục tiêu này nhưng không phù hợp cho mục tiêu khác. Password guessing dùng ứng viên có cấu trúc, không yêu cầu phá tính chống tiền ảnh chung của SHA-256.

**3. SHA-512 có giải quyết được nguy cơ đoán offline chỉ nhờ digest 512 bit?**  
Không. Digest dài hơn không tăng entropy của mật khẩu và vẫn không có chi phí password KDF có thể điều chỉnh.

**4. Có salt riêng rồi thì SHA-256 một vòng đã đủ an toàn?**  
Không. Salt ngăn tái sử dụng kết quả tính trước giữa bản ghi, nhưng mỗi ứng viên vẫn có chi phí hash thấp.

**5. PBKDF2-HMAC-SHA256 có giống `SHA256(password)` một vòng không?**  
Không. PBKDF2 có salt, PRF HMAC và số vòng lặp, tạo work factor; cần dùng thư viện và tham số phù hợp.

**6. Argon2id giúp chống brute force bằng cơ chế nào?**  
Tạo chi phí tính toán và sử dụng bộ nhớ có kiểm soát cho mỗi mật khẩu ứng viên; sức chống chịu phụ thuộc cấu hình, mật khẩu và mô hình tấn công.

**7. Có thể đổi `scheme` trong DB từ SHA-256 sang Argon2id mà không tính lại hash không?**  
Không. Phải tạo verifier mới từ mật khẩu đúng hoặc từ mật khẩu mới trong quy trình reset đáng tin cậy.

**8. Tại sao giới hạn 5 lần đăng nhập/phút không cứu được bảng SHA-256 bị lộ?**  
Kẻ tấn công có thể kiểm tra ứng viên offline mà không gọi API đăng nhập.

**9. Một lần SHA-256 có bao giờ được phép dùng trong quy trình reset mật khẩu không?**  
Có thể dùng để lưu digest của **reset token đủ ngẫu nhiên** như token 256 bit, cùng TTL/một lần dùng và giới hạn thử. Không áp dụng kết luận đó cho mật khẩu con người hay mã OTP ngắn.

**10. Vì sao phải xóa bộ xác minh SHA-256 cũ sau khi đã chuyển sang Argon2id?**  
Nếu raw verifier yếu vẫn còn trong DB/cache/log/export, nó vẫn cung cấp mục tiêu offline dễ đoán nếu nguồn đó bị lộ về sau.

## Kết luận

**Hash một vòng là cách lưu mật khẩu lỗi thời, ngay cả khi dùng SHA-256 hoặc SHA-512.** Lý do quan trọng nhất là **chi phí thử ứng viên quá thấp**, không phải chỉ vì một thuật toán có va chạm hay không. Salt riêng giúp tránh tái sử dụng kết quả tính trước nhưng không thay work factor; pepper cũng không thay thế password KDF. Hệ thống nên ngừng tạo bộ xác minh một vòng, chọn **Argon2id** hoặc password KDF phù hợp khác, benchmark tham số, bảo vệ đường đăng nhập và thực hiện migration từ hash legacy bằng việc **xác minh mật khẩu đúng rồi rehash với salt mới**. Nếu hash yếu đã bị lộ, cần ứng phó sự cố chứ không chỉ nâng cấp thuật toán trong DB.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — không lưu password bằng hàm hash nhanh một vòng; lựa chọn Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chống brute force online, credential stuffing, MFA và bảo vệ luồng đăng nhập.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — định hướng về verifier mật khẩu, thuật toán dẫn xuất và chính sách xác thực.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cấu trúc và tham số của Argon2id.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 và tham số dẫn xuất khóa từ mật khẩu.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — các hàm hash tổng quát và API PBKDF2-HMAC trong thư viện chuẩn.
