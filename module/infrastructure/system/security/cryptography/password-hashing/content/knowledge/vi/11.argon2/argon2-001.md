# Argon2 là gì?

## 1. Tổng quan: vì sao có Argon2?

**Argon2** là một họ thuật toán **dẫn xuất khóa dựa trên mật khẩu** (*password-based key derivation function*, password KDF), được thiết kế để việc thử đoán mật khẩu tiêu tốn **thời gian và bộ nhớ**. Argon2 ra đời từ cuộc thi *Password Hashing Competition* (PHC), nơi nó được chọn là thuật toán thắng cuộc năm 2015; đặc tả Argon2 được công bố trong **RFC 9106**. Trong hệ thống đăng nhập hiện đại, **Argon2id** là biến thể thường được lựa chọn để lưu và xác minh mật khẩu.

Trong chương **Argon2** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta nghiên cứu cách lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id với bcrypt, scrypt và PBKDF2, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Vấn đề cốt lõi: người dùng vẫn có thể chọn mật khẩu dễ đoán. Khi cơ sở dữ liệu chứa hash bị đánh cắp, kẻ tấn công có thể tự thử hàng triệu ứng viên mà **không phải gửi request tới API đăng nhập**. Một hàm hash nhanh như SHA-256 rất hữu ích cho kiểm tra tính toàn vẹn nhưng quá rẻ để làm cơ chế lưu mật khẩu trực tiếp. Argon2 cố tình làm từng lần thử tốn tài nguyên hơn.

Sau bài này, bạn có thể:

1. Giải thích Argon2 làm gì, **không làm gì**, và vì sao cần thuật toán password hashing chuyên dụng.
2. Phân biệt các biến thể **Argon2d**, **Argon2i** và **Argon2id**, biết chọn biến thể theo bối cảnh.
3. Hiểu vai trò của **salt**, **bộ nhớ**, **số lượt xử lý**, **mức song song**, cùng cách chúng xuất hiện trong bản hash.
4. Hash và verify mật khẩu bằng thư viện tin cậy, không tự xây thuật toán.
5. Thiết kế quy trình benchmark, giới hạn tài nguyên, nâng cấp hash và bảo vệ luồng đăng nhập.

> **Ý chính:** Argon2 làm cho mỗi phép đoán mật khẩu tốn chi phí hơn; nó **không tự làm mật khẩu yếu thành khó đoán** và không thay thế MFA, giới hạn thử trực tuyến hay bảo vệ dữ liệu.

## 2. Password hashing không phải mã hóa và không phải hash nhanh

Đừng đặt chung ba cơ chế khác mục tiêu:

| Cơ chế | Mục tiêu chính | Có thể lấy lại đầu vào bằng khóa? | Phù hợp lưu mật khẩu đăng nhập? |
| --- | --- | --- | --- |
| **Mã hóa đối xứng** (ví dụ AES-GCM) | Giữ bí mật dữ liệu và giải mã khi cần khóa | **Có** | **Không** nên dùng làm cách lưu mật khẩu để verify |
| **Hash mật mã nhanh** (ví dụ SHA-256) | Tính dấu vân tay, kiểm tra toàn vẹn, thành phần của giao thức | Không có thao tác giải mã | **Không** khi dùng trực tiếp một lượt trên mật khẩu |
| **Password KDF** (Argon2id, scrypt, bcrypt, PBKDF2) | Làm mỗi lần kiểm tra ứng viên mật khẩu tốn tài nguyên có thể điều chỉnh | Không; xác minh bằng tính toán lại theo tham số đã lưu | **Có**, nếu dùng đúng cấu hình và thư viện |

Ví dụ **không phù hợp**:

```text
stored_hash = SHA256(password)
stored_hash = SHA256(password || public_salt)
```

Thêm salt vào SHA-256 giúp chống dùng chung bảng tính sẵn nhưng **không khắc phục** việc SHA-256 quá nhanh. Thiết kế đúng là dùng thư viện triển khai một password KDF chuyên dụng, salt ngẫu nhiên riêng cho từng lần hash và bộ tham số đã được đo trên hạ tầng triển khai.

Argon2 cũng không phải hệ thống “giải mã để xem mật khẩu gốc”. Khi người dùng quên mật khẩu, dịch vụ phải có **luồng đặt lại mật khẩu an toàn**, không tìm cách khôi phục mật khẩu rõ từ hash.

## 3. Mô hình đe dọa: vì sao dùng bộ nhớ lại quan trọng?

### 3.1. Đoán trực tuyến và đoán ngoại tuyến

```mermaid
flowchart TD
    A["Kẻ tấn công muốn biết mật khẩu"] --> B{"Có bản sao hash?"}
    B -- "Không" --> C["Đoán trực tuyến qua endpoint login"]
    C --> D["Rate limit, chống credential stuffing, MFA, giám sát"]
    B -- "Có" --> E["Đoán ngoại tuyến: chạy KDF trên phần cứng riêng"]
    E --> F["Argon2id làm mỗi ứng viên tốn CPU và RAM"]
    F --> G["Độ khó đoán của mật khẩu vẫn quyết định khả năng thử trúng"]
```

**Trực tuyến:** request phải đi qua hệ thống, nên có thể giới hạn lượt thử theo tài khoản, nguồn và tín hiệu rủi ro. Argon2 không thay thế những giới hạn này. Mật khẩu đã bị lộ qua phishing hoặc dùng lại ở dịch vụ khác có thể bị khai thác mà không cần đoán.

**Ngoại tuyến:** kẻ tấn công có hash, salt và tham số đã lưu; họ tính thử ứng viên tại máy của mình, ngoài sự kiểm soát của rate limiter. Lúc này tốc độ đoán phụ thuộc KDF, cấu hình, phần cứng và cách phân phối mật khẩu của người dùng.

### 3.2. “Memory-hard” có nghĩa là gì?

Một thuật toán **memory-hard** yêu cầu lượng bộ nhớ đáng kể khi tính toán và được thiết kế để việc giảm bộ nhớ sử dụng phải trả giá bằng thêm công việc tính toán (*time–memory trade-off*). Đây là đặc điểm có ích trước phần cứng thử song song hàng loạt như GPU hoặc phần cứng chuyên dụng.

- Hash nhanh có thể cho phép rất nhiều phép thử mật khẩu trên mỗi đơn vị tài nguyên.
- Argon2 dùng các khối bộ nhớ và chuỗi phụ thuộc tính toán để tăng chi phí mỗi phép thử.
- Khi tăng bộ nhớ trên **mỗi lượt hash**, kẻ tấn công muốn chạy nhiều lượt song song phải có nhiều RAM/băng thông bộ nhớ hơn, hoặc chấp nhận đánh đổi hiệu năng.

**Không có bảo đảm “GPU/ASIC không chạy được Argon2”.** Khả năng kháng tăng tốc là **mục tiêu kinh tế**: làm cuộc dò đoán ngoại tuyến đắt hơn, không phải tạo một thuật toán miễn nhiễm với phần cứng mạnh. Cũng không thể tuyên bố một cấu hình cụ thể cung cấp số bit an toàn cố định mà không xét nguồn sinh mật khẩu và mô hình tấn công.

## 4. Ba biến thể: Argon2d, Argon2i và Argon2id

Argon2 là **một họ thuật toán**, không chỉ một tên duy nhất:

| Biến thể | Cách truy cập bộ nhớ ở mức khái niệm | Đặc điểm | Định hướng sử dụng |
| --- | --- | --- | --- |
| **Argon2d** | Truy cập bộ nhớ phụ thuộc vào dữ liệu đang xử lý (*data-dependent*) | Hướng đến tăng chi phí tấn công trên phần cứng song song; dễ phải xét rò rỉ qua kênh phụ do mẫu truy cập | Không phải lựa chọn mặc định cho password hashing trong dịch vụ trực tuyến |
| **Argon2i** | Mẫu truy cập bộ nhớ không phụ thuộc dữ liệu bí mật (*data-independent*) | Được thiết kế để giảm một số nguy cơ kênh phụ theo mẫu truy cập; có đặc tính đánh đổi khác | Dùng khi bối cảnh đòi hỏi thuộc tính này và được đánh giá phù hợp |
| **Argon2id** | Kết hợp hai cách: giai đoạn đầu theo hướng Argon2i, phần sau theo hướng Argon2d | Cân bằng tính chất bảo vệ trước một số kênh phụ và chi phí tấn công ngoại tuyến | **Lựa chọn thường được khuyến nghị cho lưu mật khẩu** |

**Argon2id** không đồng nghĩa “Argon2i cộng Argon2d hai lần” và cũng không bảo đảm loại bỏ mọi tấn công kênh phụ. Đây là biến thể có quy tắc xử lý được quy định trong đặc tả. Trong ứng dụng mới, hãy ưu tiên API Argon2id của thư viện đáng tin cậy, trừ khi có yêu cầu cụ thể và đánh giá an toàn cho lựa chọn khác.

Nếu đọc chuỗi hash có tiền tố `$argon2i$` hoặc `$argon2d$`, **đừng tự đổi ký tự i/d thành id**. Mỗi biến thể có cách tính khác nhau; cần **xác minh bằng thuật toán gốc**, sau đó tạo hash Argon2id mới từ mật khẩu vừa được xác minh nếu chính sách yêu cầu nâng cấp.

## 5. Các tham số quan trọng của Argon2

Argon2 cho phép điều chỉnh chi phí theo nhiều trục. Trong API của những thư viện phổ biến:

| Tham số | Trong PHC string | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Memory cost** | `m` | Lượng bộ nhớ sử dụng cho một lần chạy; thường tính bằng **KiB** | Giới hạn RAM thực tế, số lần hash đồng thời, nguy cơ DoS |
| **Time cost** | `t` | Số lượt xử lý (*passes/iterations* trong bối cảnh Argon2) | Độ trễ verify và công việc tính toán |
| **Parallelism** | `p` | Số **lane** xử lý nội bộ được chỉ định | Không nhầm với số request đồng thời; cách dùng luồng phụ thuộc thư viện |
| **Salt length** | Nằm trong phần salt | Số byte ngẫu nhiên cho mỗi lần hash, thường dùng khoảng 16 byte | Sinh bằng CSPRNG, riêng cho mỗi hash |
| **Hash length** | Nằm trong phần hash | Độ dài đầu ra dẫn xuất, thường ở mức phù hợp thư viện và chính sách | Không đánh đồng độ dài đầu ra với độ mạnh mật khẩu |

**Ví dụ tham số minh họa:**

```text
algorithm   = Argon2id
memory_cost = 65536 KiB = 64 MiB
time_cost   = 3
parallelism = 1 lane
salt_len    = 16 byte
hash_len    = 32 byte
```

Đây **không phải bộ thông số tối ưu chung**. Tham số cần được lựa chọn từ hướng dẫn uy tín hiện hành, thử nghiệm trên hạ tầng triển khai và xét yêu cầu hiệu năng. RFC 9106 và OWASP nêu những lựa chọn cấu hình trong các điều kiện khác nhau; không nên bê nguyên bộ tham số nặng của một bối cảnh sang mọi hệ thống.

### 5.1. Các chi phí không tách rời nhau

Tăng `m` có thể buộc các phép hash đồng thời cần nhiều RAM hơn. Tăng `t` làm thêm lượt xử lý. Tăng `p` thay đổi số lane và cách tổ chức xử lý; **không có quy tắc đơn giản** “p gấp đôi thì độ an toàn gấp đôi” hoặc “độ trễ giảm một nửa”.

Ví dụ, node cho phép **50 tác vụ Argon2id đồng thời** với `m = 65536 KiB`. Chỉ tính lượng bộ nhớ công việc tối thiểu theo cấu hình đã có:

```text
50 × 64 MiB = 3200 MiB ≈ 3,125 GiB
```

Đó chưa bao gồm phần mềm ứng dụng, runtime, bộ đệm, network stack và các tác vụ khác. Nên giới hạn concurrency và đo p95/p99 thay vì chỉ chạy benchmark một lần trên máy phát triển.

### 5.2. Salt không phải pepper

**Salt** được sinh ngẫu nhiên riêng cho mỗi hash và lưu công khai trong chuỗi hash. Nếu hai tài khoản có cùng mật khẩu, salt khác nhau sẽ khiến hash thường khác nhau, giảm hiệu quả bảng hash tính trước và phép tính dùng chung giữa các tài khoản.

**Pepper** là bí mật bổ sung *tùy chọn*, cần được giữ ngoài DB (chẳng hạn secret manager/HSM) và quản lý vòng đời khóa. Pepper không thay thế salt và không sửa được mật khẩu dễ đoán. Mất pepper có thể làm các hash không thể xác minh; phải cân nhắc trước khi triển khai.

Điểm quan trọng: **128 bit salt không biến mật khẩu yếu thành mật khẩu có thêm 128 bit entropy bí mật**. Salt thường được kẻ tấn công biết khi DB bị lộ. Nó vẫn có tác dụng nhờ tính riêng biệt, còn việc thử từng ứng viên trên một hash cụ thể vẫn khả thi.

## 6. Hash được lưu như thế nào? PHC string

Thay vì tự thiết kế format, thư viện thường xuất một chuỗi *PHC string* bao gồm thuật toán, phiên bản, tham số, salt và hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

| Phần | Nội dung |
| --- | --- |
| `argon2id` | Biến thể thuật toán |
| `v=19` | Phiên bản thuật toán trong biểu diễn PHC, **không phải** số phiên bản ứng dụng |
| `m=65536,t=3,p=1` | Tham số dùng tại thời điểm tạo hash |
| `salt-encoded` | Salt ngẫu nhiên đã được mã hóa biểu diễn (không phải mã hóa bí mật) |
| `hash-encoded` | Đầu ra hash dẫn xuất |

Chuỗi hash **không chứa mật khẩu rõ**, nhưng cũng **không nên công khai**. Một kẻ tấn công có nó cùng salt/param có thể tự tính Argon2id cho các ứng viên mật khẩu ngoại tuyến. Bảo vệ DB và backup bằng kiểm soát truy cập, giám sát và phân tách quyền.

Chuỗi đã lưu chứa tham số **cũ**, vì thế thư viện có thể dùng chúng để verify ngay cả sau khi hệ thống cập nhật cấu hình mặc định cho hash mới. Đừng tự tạo salt mới khi verify hoặc giả định mọi hash trong DB đều có cost hiện tại. Đừng tự ghép PHC string bằng thao tác cắt/nối chuỗi nếu thư viện đã cung cấp API.

### Mô hình đăng ký và đăng nhập

```mermaid
flowchart TD
    A["Đăng ký / đổi mật khẩu"] --> B["Kiểm tra chính sách và blocklist"]
    B --> C["Argon2id.hash(password): sinh salt mới"]
    C --> D["Lưu PHC string vào DB"]
    E["Đăng nhập"] --> F["Đọc PHC string"]
    D -. "Bản ghi đã lưu" .-> F
    F --> G["Argon2id.verify(PHC, password nhập)"]
    G --> H{"Hợp lệ?"}
    H -- "Không" --> I["Từ chối, throttling và ghi sự kiện không chứa mật khẩu"]
    H -- "Có" --> J{"Hash cần nâng cấp?"}
    J -- "Có" --> K["Tạo PHC mới với salt/cost mới; cập nhật có điều kiện"]
    J -- "Không" --> L["Tiếp tục xác thực bổ sung và tạo phiên"]
    K --> L
```

Sơ đồ là mô hình đơn giản; dịch vụ thật vẫn phải kiểm tra trạng thái tài khoản, giới hạn request và số tác vụ KDF, xử lý lỗi, MFA hoặc yếu tố khác, bảo vệ session và tránh cấp phiên khi có thay đổi thông tin xác thực đồng thời.

## 7. Thực hành Python với `argon2-cffi`

Ví dụ sau sử dụng thư viện **`argon2-cffi`**, vốn triển khai Argon2 và cung cấp API ở mức cao. Chọn phiên bản thư viện được bảo trì, cố định dependency phù hợp và kiểm tra tài liệu đúng phiên bản trong dự án.

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Chỉ là cấu hình mẫu; cần benchmark và rà soát chính sách thực tế.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    # Thư viện sinh salt ngẫu nhiên và đóng gói PHC string.
    return hasher.hash(password)


def verify_password(stored_phc: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_and_upgrade(stored_phc: str, candidate: str):
    if not verify_password(stored_phc, candidate):
        return False, None

    # So sánh với cấu hình hiện tại; chỉ sau khi verify thành công.
    if hasher.check_needs_rehash(stored_phc):
        return True, hasher.hash(candidate)
    return True, None
```

Thư viện quyết định cách tạo salt và mã hóa định dạng. **Không in mật khẩu hoặc hash thật ra console/log**, không gửi dữ liệu bí mật tới telemetry, không tự viết hàm so sánh hash bằng chuỗi đã bị biến đổi. Với hệ thống có nhiều thuật toán legacy, tầng xác minh cần định tuyến an toàn sang verifier đúng loại trước khi quyết định rehash.

### 7.1. Kiểm tra tính chất quan trọng

```python
password = "mat-khau-vi-du-khong-su-dung-that"
phc_a = hash_password(password)
phc_b = hash_password(password)

assert phc_a != phc_b             # Mỗi lần hash có salt mới (gần như chắc chắn)
assert verify_password(phc_a, password)
assert verify_password(phc_b, password)
assert not verify_password(phc_a, "mat-khau-sai")
```

Hai giá trị PHC thường khác nhau vì salt ngẫu nhiên, nhưng đều xác minh đúng cùng mật khẩu. Khác biệt đó **không có nghĩa** mật khẩu đã được thay đổi hay “mạnh lên”. Xác suất salt trùng không bằng 0 về mặt toán học, nên kiểm thử trên là minh họa hành vi thực tế chứ không phải chứng minh tuyệt đối.

### 7.2. Cập nhật hash khi nâng cấp phải chống ghi đè

Khi đăng nhập thành công và cần rehash, chỉ cập nhật DB nếu hash cũ **vẫn đúng với bản ghi đang lưu**:

```sql
UPDATE users
SET password_hash = :new_phc
WHERE id = :user_id
  AND password_hash = :old_phc;
```

Đây là một dạng *compare-and-swap* đơn giản. Nếu số hàng cập nhật bằng 0, có thể request khác đã đổi mật khẩu hoặc đã rehash trước; không ghi đè mù quáng. Tùy hệ thống cần kiểm tra lại trạng thái phiên/xác thực sau xung đột để tránh chấp nhận mật khẩu cũ đã bị thay đổi đồng thời.

### 7.3. Không tự chạy KDF trên mọi đầu vào không kiểm soát

Vì Argon2 dùng nhiều CPU/RAM, API phải giới hạn kích thước request, độ dài đầu vào, số tác vụ xác minh đồng thời và tần suất login. Dữ liệu PHC hỏng hoặc thông số không nằm trong giới hạn cho phép phải được xử lý an toàn; không để kẻ tấn công ép server cấp phát bộ nhớ bất thường thông qua hash không tin cậy. Trong DB application quản lý, cần có chính sách parser/allowlist theo thư viện và ngưỡng chi phí được hỗ trợ.

Đặc biệt, lỗi “tài khoản không tồn tại” và “mật khẩu sai” không nên khác biệt một cách dễ khai thác qua thông điệp hoặc độ trễ. Có thể dùng hash giả hợp lệ đã chuẩn bị sẵn ở nhánh không tồn tại để giảm chênh lệch, nhưng phải benchmark để không biến cơ chế đó thành điểm DoS.

## 8. Argon2id so với bcrypt, scrypt và PBKDF2

| KDF | Loại chi phí chính | Điểm cần chú ý | Khi nào cân nhắc |
| --- | --- | --- | --- |
| **Argon2id** | Bộ nhớ + thời gian, tham số linh hoạt | Cần cấp RAM cho phép tính, benchmark đồng thời và chọn thư viện phù hợp | Ưu tiên trong nhiều hệ thống lưu mật khẩu mới |
| **bcrypt** | CPU, hệ số chi phí tăng theo cấp số mũ | Các triển khai phổ biến có **giới hạn 72 byte** đầu vào; phải tránh cắt ngầm, bảo đảm kiểm chứng đúng | Duy trì hoặc di trú hệ thống legacy đã dùng bcrypt |
| **scrypt** | Bộ nhớ + CPU theo các tham số riêng | Cũng memory-hard; tính toán tham số và giới hạn tài nguyên khác Argon2 | Phương án tốt khi Argon2id chưa sẵn hoặc có ràng buộc thư viện |
| **PBKDF2-HMAC** | Số lượt HMAC, chủ yếu CPU | Rộng rãi, có lịch sử tiêu chuẩn và môi trường tuân thủ phù hợp; không memory-hard như Argon2id/scrypt | Khi ràng buộc tương thích hoặc tuân thủ yêu cầu |

**Không so “một vòng Argon2 bằng bao nhiêu vòng PBKDF2” bằng cách chia số lần lặp.** Các thuật toán có cấu trúc khác nhau, và tốc độ phụ thuộc phần cứng, bộ nhớ, phiên bản thư viện, cách thiết lập tham số. Hãy benchmark công bằng theo mục tiêu bảo mật/độ trễ của hệ thống.

Nếu DB đang lưu bcrypt hoặc PBKDF2, không thể lấy **hash cũ** rồi trực tiếp tạo **Argon2id của mật khẩu gốc** mà không biết mật khẩu. Cần xác minh mật khẩu người dùng vừa nhập bằng thuật toán cũ, sau đó hash chính giá trị đó bằng Argon2id và salt mới; hoặc đặt lại mật khẩu qua luồng recovery an toàn.

## 9. Thiết kế cấu hình Argon2id cho sản xuất

### 9.1. Benchmark đúng đường đăng nhập

Quy trình ra quyết định có thể thực hiện tuần tự:

1. **Định nghĩa mục tiêu:** độ trễ tối đa cho xác minh, RAM khả dụng mỗi pod/VM, tỷ lệ đăng nhập cao điểm, SLA và ngân sách CPU.
2. **Chọn tham số khởi điểm:** dựa trên hướng dẫn hiện hành và thư viện được duyệt; ghi rõ `m` theo KiB, `t`, `p`, salt length, hash length.
3. **Đo trên hạ tầng thật hoặc tương đương:** lặp nhiều phép hash và verify; đo p50, p95, p99, CPU, RSS/bộ nhớ, throughput và queue length.
4. **Tải đồng thời:** mô phỏng lượng request login cao điểm, các đợt tấn công thử đoán và tình huống một node mất; đặt giới hạn worker pool hoặc semaphore.
5. **So sánh chi phí phòng vệ:** tăng memory/time khi có headroom mà không làm người dùng hợp lệ chịu độ trễ hoặc timeout bất hợp lý.
6. **Ghi lại cấu hình và thời điểm rà soát:** khi phần cứng, phần mềm, số user hoặc threat model thay đổi, benchmark lại và nâng cấp hash khi cần.

Một yêu cầu “mỗi hash tốn ít nhất X mili giây” **không đủ** để phản ánh khả năng kháng dò ngoại tuyến. Phải xét **bộ nhớ, băng thông, phần cứng song song**, và chi phí phía server. Đặt `m` quá cao có thể làm hệ thống dễ bị từ chối dịch vụ; đặt quá thấp sẽ giảm lợi thế memory-hard.

### 9.2. Mẫu cấu hình không tự tạo ra bảo đảm an toàn

Giả sử chọn `m=65536`, `t=3`, `p=1`. Đây là một **điểm thử**, không phải “đủ an toàn mãi mãi”. Nếu một pod có RAM 2 GiB, đừng giả sử nó chạy được 32 lượt Argon2id song song chỉ vì phép nhân bằng 2 GiB; cần chừa bộ nhớ hệ điều hành, ứng dụng, buffer và hệ số an toàn.

Nếu dùng giới hạn API, tránh cơ chế khóa tài khoản cứng dễ bị kẻ tấn công lợi dụng gây DoS. Phối hợp throttling theo tài khoản, nguồn, tín hiệu rủi ro, phát hiện credential stuffing và MFA/passkeys khi phù hợp.

### 9.3. Bảo vệ dữ liệu và quyền truy cập

Hash Argon2id vẫn là **dữ liệu nhạy cảm** vì nó cho phép dò ngoại tuyến sau khi lộ. Cần phân quyền truy cập DB và backup, giám sát truy xuất hàng loạt, mã hóa kết nối, chống lộ qua log/trace và kiểm soát nhân bản dữ liệu. Salt trong PHC có thể công khai về mặt thuật toán, nhưng không có lý do gì để công khai toàn bộ tập hash tài khoản.

Nếu bổ sung pepper, nó phải được bảo vệ ngoài DB; quy trình mất/đổi pepper và khả năng nhiều node cùng verify phải được thiết kế rõ ràng. Pepper không phải bước bắt buộc để dùng Argon2id đúng.

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Giải thích |
| --- | --- |
| “Argon2 là mã hóa mật khẩu.” | Không; đây là password KDF dùng để xác minh chứ không giải mã lại mật khẩu. |
| “Argon2id đảm bảo mật khẩu yếu cũng an toàn.” | Không; mật khẩu phổ biến vẫn là ứng viên được thử sớm nhất. |
| “Argon2id không bị GPU/ASIC tấn công được.” | Không đúng; nó tăng chi phí, không loại bỏ khả năng tăng tốc phần cứng. |
| “Tăng `p` là luôn tăng độ mạnh theo tỷ lệ tương ứng.” | `p` là số lane; độ mạnh và hiệu năng phụ thuộc nhiều tham số, cấu hình và thư viện. |
| “Salt phải được giấu bí mật.” | Salt có thể lưu công khai cùng hash; pepper (nếu có) mới cần bí mật. |
| “Mỗi lần login tạo salt mới rồi so hai hash.” | Phải verify bằng salt đã lưu; salt mới chỉ dành cho tạo hash mới. |
| “Hash output 64 byte thì mật khẩu được thêm 512 bit entropy.” | Kích thước output không làm nguồn sinh mật khẩu khó đoán hơn. |
| “Có Argon2 rồi không cần rate limiting.” | Rate limiting bảo vệ API trực tuyến; Argon2 chủ yếu tăng chi phí thử ngoại tuyến. |
| “Đổi cost là đổi mật khẩu của người dùng.” | Nâng cost/rehash có thể làm sau khi xác minh thành công mà không yêu cầu người dùng chọn mật khẩu mới. |
| “Cứ lưu hash cũ rồi đổi tiền tố thành `argon2id`.” | Không; phải xác minh bằng thuật toán cũ và hash lại từ mật khẩu thực. |
| “Bản hash bị lộ vô hại vì không giải mã được.” | Kẻ tấn công vẫn có thể thử từ điển ngoại tuyến với salt và tham số đã lưu. |

## 11. Bài tập và lời giải định hướng

### Bài 1 — Nhận diện thuật toán đúng mục đích

**Đề:** Một nhóm đề xuất `SHA256(password + salt)` để tiết kiệm CPU. Hệ thống có 100.000 người dùng và sợ rò rỉ DB. Đề xuất này có phù hợp không?

**Gợi ý lời giải:** Không. Salt giúp phân tách các hash giữa tài khoản nhưng SHA-256 vẫn rẻ trên phần cứng dò đoán. Cần password KDF chuyên dụng (Argon2id được ưu tiên trong nhiều hệ thống mới) và cost được benchmark; đồng thời bảo vệ DB và mật khẩu người dùng.

### Bài 2 — Giải thích PHC string

**Đề:** Đọc cấu trúc `$argon2id$v=19$m=65536,t=3,p=1$...$...`. Cho biết biến thể, memory cost, time cost, parallelism, salt nằm ở đâu và tại sao vẫn xác minh được nếu cấu hình mặc định của server đổi.

**Gợi ý lời giải:** `argon2id` là biến thể; `m=65536` KiB, `t=3`, `p=1`. Salt nằm trong trường giữa tham số và kết quả hash. Chuỗi đã lưu chứa tham số cũ, nên thư viện dùng đúng thông tin ấy để verify rồi mới quyết định có cần rehash.

### Bài 3 — Tính ngân sách RAM

**Đề:** Mỗi lượt Argon2id dùng cấu hình `m=65536 KiB`, hệ thống cho phép 80 lượt verify đồng thời trên một node. Chỉ riêng vùng nhớ Argon2id có thể cần khoảng bao nhiêu?

**Gợi ý lời giải:**

```text
80 × 64 MiB = 5120 MiB = 5 GiB
```

Chưa gồm bộ nhớ runtime/hệ thống và các cấu trúc khác. Cần giới hạn concurrency hoặc điều chỉnh cấu hình/kiến trúc, không khẳng định pod 5 GiB RAM là đủ chỉ từ phép nhân này.

### Bài 4 — Nâng cấp bcrypt

**Đề:** Một tài khoản có hash bcrypt cũ. Người dùng nhập đúng mật khẩu trên phiên bản ứng dụng mới dùng Argon2id. Cần làm gì? Nếu người dùng không đăng nhập trong 12 tháng, có thể tự chuyển hash cũ sang Argon2id không?

**Gợi ý lời giải:** Verify bằng bcrypt với hash và quy tắc đầu vào cũ, sau đó hash mật khẩu vừa nhập bằng Argon2id với salt mới, lưu bằng cập nhật có điều kiện. Không thể chuyển hash bcrypt thành hash Argon2id của mật khẩu gốc mà không có mật khẩu. Với tài khoản không đăng nhập, duy trì verifier cũ có kiểm soát hoặc dùng quy trình reset khi cần.

### Bài 5 — Một mật khẩu, hai hash

**Đề:** Người dùng cùng nhập mật khẩu `ViDu-2026!` hai lần vào hàm `hasher.hash`. Hai PHC string khác nhau. Có phải thư viện lỗi?

**Gợi ý lời giải:** Không. Thư viện dùng salt ngẫu nhiên mới cho mỗi lần tạo hash; hai chuỗi có thể khác nhau nhưng cả hai verify đúng cùng mật khẩu. Đó là tính chất mong muốn, không có nghĩa mỗi lần hash tự sinh mật khẩu mới.

### Bài 6 — Đánh giá cấu hình “thật nặng”

**Đề:** Nhóm kỹ thuật muốn đặt `m=1 GiB` và cho phép 100 request xác minh đồng thời để “chống GPU tối đa”. Hãy chỉ ra ít nhất ba rủi ro hoặc bước cần làm trước.

**Gợi ý lời giải:** Tải RAM có thể lên khoảng 100 GiB chỉ cho KDF, gây cạn tài nguyên; CPU/băng thông bộ nhớ và độ trễ tăng, dẫn đến DoS và login timeout. Cần benchmark trên hạ tầng thật, đặt concurrency limit, tính lưu lượng cao điểm, chọn tham số theo hướng dẫn uy tín và xem xét chống thử đoán trực tuyến thay vì chỉ tăng cost.

## 12. Checklist triển khai Argon2id

- [ ] Dùng **Argon2id** từ thư viện bảo trì tốt, không tự cài đặt thuật toán mật mã.
- [ ] Lưu **PHC string** hoặc format đủ thông tin biến thể, phiên bản, salt, cost và hash.
- [ ] Salt ngẫu nhiên riêng cho mỗi lần hash, thường do thư viện tự sinh; không dùng salt cố định.
- [ ] Chọn `m`, `t`, `p` bằng hướng dẫn hiện hành và benchmark trên hạ tầng thật.
- [ ] Có giới hạn số tác vụ hash/verify đồng thời và kích thước request để giảm nguy cơ DoS.
- [ ] Verify bằng thư viện; không tự sinh salt mới lúc verify, không tự cắt hoặc đổi mật khẩu.
- [ ] Kiểm tra mật khẩu phổ biến/bị rò rỉ, hỗ trợ độ dài phù hợp, paste và trình quản lý mật khẩu.
- [ ] Có rate limiting/throttling, MFA hoặc passkeys theo rủi ro và bảo vệ phiên đăng nhập.
- [ ] Phân quyền DB, bảo vệ backup, không ghi mật khẩu/hash thật vào log/trace.
- [ ] Hỗ trợ đọc hash legacy và rehash sau đăng nhập hợp lệ; cập nhật DB có điều kiện.
- [ ] Có giám sát độ trễ, RAM, CPU, lỗi KDF và chính sách xử lý hash không hợp lệ.

**Tiêu chí hoàn thành:** Bạn có thể giải thích sự khác nhau giữa **Argon2, Argon2id và các KDF khác**, mô tả tại sao memory-hard làm đoán mật khẩu ngoại tuyến tốn kém, đọc PHC string, hash/verify đúng bằng thư viện, chọn tham số qua benchmark và thiết kế nâng cấp hash mà không làm mất khả năng đăng nhập.

### Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): đặc tả Argon2, biến thể Argon2d/i/id và tham số.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn Argon2id, salt, pepper và tham số phòng vệ.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): API `PasswordHasher`, `verify`, `check_needs_rehash` và lưu ý cấu hình.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu và thực hành xác thực/password verifiers; đối chiếu phiên bản áp dụng trong tổ chức.
