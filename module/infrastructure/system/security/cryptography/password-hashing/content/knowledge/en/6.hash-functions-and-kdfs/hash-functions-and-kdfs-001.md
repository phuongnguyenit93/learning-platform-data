# Cryptographic hash function: nền tảng của hash và KDF

## 1. Cryptographic hash function là gì?

**Cryptographic hash function** (hàm băm mật mã) là hàm biến một thông điệp có độ dài bất kỳ thành một chuỗi bit có độ dài cố định, gọi là **digest** hoặc **hash value**. Khác với hàm băm phục vụ phân phối dữ liệu trong bảng băm, một hàm băm mật mã còn phải có những tính chất chống tấn công cụ thể.

Với hàm `H` có đầu ra `n` bit, mô hình toán học là:

\[
H:\{0,1\}^{*}\rightarrow\{0,1\}^{n}
\]

Ví dụ, SHA-256 tạo digest 256 bit (32 byte), thường được biểu diễn thành chuỗi 64 ký tự thập lục phân. Dù đầu vào chỉ có ba byte hay một tệp dung lượng lớn, kích thước digest vẫn là 32 byte.

Chương **Hash function và KDF** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** giúp phân biệt hàm băm mật mã thông thường với **password hashing** dùng để lưu và xác minh mật khẩu. Mục tiêu chung của module là giảm khả năng dò đoán ngoại tuyến sau khi dữ liệu xác thực bị lộ, lựa chọn Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Để hiểu vì sao một số hàm thích hợp cho toàn vẹn dữ liệu nhưng **không thích hợp để lưu mật khẩu trực tiếp**, cần bắt đầu từ các thuộc tính của cryptographic hash function.

Sau bài học, bạn có thể:

- Giải thích digest, tính xác định, hiệu ứng avalanche và ba tính chất an toàn cốt lõi: chống tìm tiền ảnh, chống tìm tiền ảnh thứ hai, chống va chạm.
- Phân biệt hash với mã hóa, HMAC, chữ ký số, KDF cho khóa có entropy cao và KDF chuyên dành cho mật khẩu.
- Chọn thuật toán băm mật mã phù hợp cho kiểm tra toàn vẹn hoặc xác thực thông điệp, tránh dùng thuật toán đã yếu.
- Nhận diện lỗi thiết kế khi lưu mật khẩu bằng SHA-256, kể cả đã thêm salt, và giải thích cách khắc phục.

## 2. Cách hàm băm hoạt động ở mức sử dụng

Một lời gọi hàm băm điển hình:

```text
Thông điệp:  "hello"
     |
     v
   SHA-256
     |
     v
Digest: 32 byte (thường in thành 64 ký tự hex)
```

Các đặc điểm quan trọng:

| Đặc điểm | Ý nghĩa | Lưu ý khi thiết kế |
| --- | --- | --- |
| **Xác định (deterministic)** | Cùng thuật toán và cùng dãy byte đầu vào cho cùng digest. | Khác biệt khoảng trắng, mã hóa UTF-8 hoặc cách tuần tự hóa dữ liệu sẽ tạo đầu vào khác. |
| **Đầu ra cố định** | Digest có độ dài không đổi với một thuật toán/biến thể cụ thể. | Độ dài digest không phản ánh độ mạnh hay độ dài của thông điệp. |
| **Tính nhanh và hiệu quả** | Phần lớn hash mật mã thông dụng được thiết kế xử lý lượng dữ liệu lớn nhanh. | Chính tốc độ này khiến SHA-256 đơn lẻ không phù hợp cho password hashing. |
| **Avalanche** | Một thay đổi nhỏ ở đầu vào thường làm nhiều bit đầu ra thay đổi khó dự đoán. | Đây là đặc tính thiết kế hữu ích, nhưng **không đủ** để chứng minh hàm chống va chạm hay chống tìm tiền ảnh. |
| **Không cần khóa bí mật** | SHA-256 và SHA-3 thông thường cho phép bất kỳ ai cũng tính digest. | Chỉ có digest không chứng minh ai tạo thông điệp; để xác thực cần HMAC hoặc chữ ký số. |

Ví dụ có thể tự chạy bằng Python:

```python
import hashlib

message = b"abc"
digest_hex = hashlib.sha256(message).hexdigest()
print(digest_hex)
# ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

print(len(hashlib.sha256(message).digest()))  # 32 byte
```

Hàm băm xử lý **byte**, không xử lý khái niệm “chữ” một cách tự động. Với văn bản Unicode, việc chuyển thành byte phải thống nhất, ví dụ `text.encode("utf-8")`. Hai chuỗi hiển thị giống nhau có thể có biểu diễn Unicode khác nhau; đừng tự động đổi Unicode hoặc cắt bỏ khoảng trắng của mật khẩu ở bước đăng nhập nếu chính sách khi tạo hash không làm như vậy.

## 3. Ba tính chất an toàn cốt lõi

Vì đầu vào có thể dài tùy ý còn đầu ra chỉ có `2^n` giá trị, **chắc chắn tồn tại nhiều thông điệp khác nhau cho cùng một digest**. Hàm băm mật mã không hứa rằng va chạm là bất khả thi về mặt toán học; nó hướng tới việc làm **khó tìm ra** những va chạm hữu dụng bằng khả năng tính toán thực tế.

### 3.1. Preimage resistance: chống tìm tiền ảnh

Khi chỉ biết digest `y = H(x)`, đối thủ khó tìm được **bất kỳ** `x'` nào thỏa `H(x') = y`. Với hàm lý tưởng có `n` bit đầu ra và mục tiêu ngẫu nhiên, việc thử vét cạn thường cần cỡ `2^n` phép thử để tìm tiền ảnh.

Tính chất này thường bị hiểu nhầm là “biết digest thì không thể tìm ra mật khẩu”. Thực tế, nếu mật khẩu nằm trong tập ứng viên nhỏ, đối thủ có thể **thử lần lượt các ứng viên và so sánh digest**. Họ không phải đảo ngược hàm băm bằng phép toán. Độ mạnh của SHA-256 không thể bù cho việc mật khẩu được chọn từ vài nghìn chuỗi phổ biến.

### 3.2. Second-preimage resistance: chống tìm tiền ảnh thứ hai

Khi đã biết một thông điệp cụ thể `x`, đối thủ khó tìm một thông điệp **khác** `x' \ne x` nhưng có `H(x') = H(x)`. Điều này quan trọng khi muốn thay nội dung của một đối tượng đã có digest hợp lệ bằng nội dung khác mà vẫn giữ nguyên digest.

Trong mô hình hàm lý tưởng `n` bit, độ khó điển hình cỡ `2^n` phép thử; các chi tiết với hàm lặp và thông điệp cực dài có thể cần phân tích riêng. Không nên coi con số lý tưởng là bảo đảm không thể bị tấn công trong mọi cấu trúc thực tế.

### 3.3. Collision resistance: chống va chạm

Đối thủ được quyền chọn **cả hai** thông điệp `x\ne x'`, rồi cố tìm `H(x)=H(x')`. Đây là bài toán khác với việc phải khớp một digest mục tiêu được chỉ định trước.

Theo hiệu ứng sinh nhật (*birthday bound*), đối với một hàm lý tưởng cho đầu ra `n` bit, việc tìm một cặp va chạm bất kỳ thường cần khoảng `2^{n/2}` phép thử, thay vì `2^n`.

| Thuộc tính của digest 256 bit lý tưởng | Độ khó khái quát | Điều gì cần tránh khi diễn giải |
| --- | --- | --- |
| Tìm tiền ảnh của digest được cho | Cỡ `2^256` phép thử | Chỉ áp dụng cho mục tiêu lý tưởng ngẫu nhiên, không phản ánh độ khó dò mật khẩu yếu. |
| Tìm tiền ảnh thứ hai của thông điệp được cho | Thông thường cỡ `2^256` | Cần xét cấu trúc và độ dài thông điệp trong phân tích chuyên sâu. |
| Tìm **một cặp va chạm bất kỳ** | Cỡ `2^128` | Không có nghĩa digest chỉ “mạnh 128 bit” cho mọi thuộc tính. |

**Phân biệt ba bài toán:** tìm hai tệp bất kỳ có cùng digest không đồng nghĩa với khả năng sửa một tệp đã được ký để khớp digest của tệp gốc. Khi nói một thuật toán đã có *collision attack*, phải hiểu kiểu tấn công và mức độ ảnh hưởng đến trường hợp sử dụng cụ thể.

## 4. Hash không phải mã hóa hay xác thực thông điệp

### 4.1. Hash và encryption có mục tiêu khác nhau

| Cơ chế | Đầu vào quan trọng | Có khôi phục nội dung ban đầu không? | Mục tiêu điển hình |
| --- | --- | --- | --- |
| **Cryptographic hash** | Thông điệp | Không có thao tác giải mã; mọi người có thể tính lại digest. | Dấu vân tay dữ liệu, kiểm tra thay đổi, thành phần trong giao thức mật mã. |
| **Mã hóa đối xứng** | Bản rõ và khóa bí mật | Có, khi sở hữu khóa giải mã hợp lệ. | Bảo mật nội dung lưu trữ hoặc truyền tải. |
| **HMAC** | Thông điệp và khóa bí mật chia sẻ | Không khôi phục thông điệp từ MAC. | Xác thực nguồn gốc và toàn vẹn thông điệp giữa các bên giữ khóa. |
| **Chữ ký số** | Thông điệp, khóa ký riêng và khóa xác minh công khai | Xác minh chữ ký không giải mã nội dung. | Xác minh thông điệp do chủ khóa riêng ký, hỗ trợ kiểm tra phân phối phần mềm. |
| **Password KDF** | Mật khẩu, salt, tham số chi phí (và đôi khi bí mật bổ sung được quản lý riêng) | Không có thao tác giải mã mật khẩu gốc. | Lưu và xác minh mật khẩu có tính chống thử đoán. |

Digest không phải “mật khẩu đã được mã hóa”. Hàm băm mật mã cũng không tự chứng minh tính xác thực, bởi kẻ tấn công sửa nội dung **có thể tính lại digest mới** rồi thay cả nội dung lẫn digest nếu cả hai cùng nằm trong phạm vi họ kiểm soát.

### 4.2. Kiểm tra toàn vẹn và nguồn tin cậy của digest

Giả sử nhà cung cấp công bố digest SHA-256 của một tệp tải xuống. Bạn có thể tính SHA-256 của tệp nhận được và so sánh; nếu khác, dữ liệu đã thay đổi hoặc không đúng bản được băm. Nhưng nếu kẻ tấn công kiểm soát cả tệp và trang công bố digest, việc khớp digest **không chứng minh tệp là chính hãng**.

Để chứng thực bản phát hành, cần nguồn cung cấp digest đáng tin cậy, manifest đã ký hoặc cơ chế chữ ký số được xác minh bằng khóa công khai đúng. Đây là lý do phải phân biệt **tính toàn vẹn dữ liệu** và **tính xác thực của nguồn dữ liệu**.

### 4.3. HMAC khác với `SHA256(secret || message)`

Khi hai hệ thống cần kiểm tra tính toàn vẹn và nguồn gốc của thông điệp bằng khóa chung, hãy dùng **HMAC-SHA-256** hoặc cơ chế MAC chuẩn. Không tự thiết kế MAC bằng cách nối khóa vào chuỗi rồi băm:

```text
KHÔNG nên tự thiết kế:
    SHA256(secret || message)
    SHA256(message || secret)

Nên dùng:
    HMAC_SHA256(secret, message)
```

Với các hàm Merkle–Damgård truyền thống như SHA-256, cấu trúc `SHA256(secret || message)` còn có thể chịu **length-extension attack** trong những giao thức không được thiết kế đúng: đối thủ có thể suy ra digest của dạng thông điệp được nối thêm mà không biết secret, nếu họ biết/đoán được chiều dài tiền tố và giao thức cho phép diễn giải thông điệp nối thêm. HMAC có cấu trúc được phân tích cho mục tiêu xác thực thông điệp nên tránh được lỗi thiết kế đó.

Ví dụ Python với HMAC:

```python
import hashlib
import hmac

def make_mac(secret_key: bytes, payload: bytes) -> bytes:
    return hmac.new(secret_key, payload, hashlib.sha256).digest()

def valid_mac(secret_key: bytes, payload: bytes, claimed_mac: bytes) -> bool:
    expected = make_mac(secret_key, payload)
    return hmac.compare_digest(expected, claimed_mac)
```

Ứng dụng cần lấy `secret_key` từ kho quản lý bí mật đáng tin cậy và xác định định dạng thông điệp rõ ràng (tránh nhập nhằng khi ghép trường). `compare_digest` giúp giảm rò rỉ thời gian so sánh trong trường hợp so sánh hai giá trị MAC; nó **không tự giải quyết** vấn đề phát lại yêu cầu, phân quyền hoặc quản lý khóa.

## 5. Các thuật toán băm mật mã thường gặp

| Thuật toán | Digest | Đánh giá sử dụng chung | Lưu ý |
| --- | --- | --- | --- |
| **MD5** | 128 bit | **Không dùng** khi cần chống va chạm mật mã. | Đã có các tấn công va chạm thực tế; vẫn có thể bắt gặp trong checksum cũ nhưng dễ gây hiểu lầm nếu coi là chứng cứ xác thực. |
| **SHA-1** | 160 bit | **Tránh dùng** cho các ứng dụng đòi hỏi collision resistance. | Đã có các tấn công va chạm thực tế; nên di chuyển hệ thống cũ sang thuật toán phù hợp. |
| **SHA-256 (SHA-2)** | 256 bit | Lựa chọn phổ biến để băm dữ liệu, kiểm tra toàn vẹn và dùng trong HMAC. | Là hàm băm nhanh; không dùng trực tiếp cho mật khẩu. |
| **SHA-512/256 (SHA-2)** | 256 bit | Biến thể SHA-2 có digest 256 bit với cấu trúc xử lý dựa trên SHA-512. | Khác với cách đơn giản lấy 256 bit đầu của SHA-512. |
| **SHA3-256 (SHA-3)** | 256 bit | Một lựa chọn chuẩn hóa khác cho hàm băm mật mã. | Có cấu trúc sponge khác với SHA-2; API và digest không tương thích với SHA-256. |
| **BLAKE2b / BLAKE2s** | Tùy cấu hình | Hàm băm mật mã hiện đại, thường hiệu quả trên nhiều nền tảng. | Có tùy chọn keyed hashing; không vì nhanh mà phù hợp lưu mật khẩu trực tiếp. |

**SHA-2 và SHA-3 đều là các họ thuật toán đang được sử dụng**; tên có số lớn hơn không tự động có nghĩa là thuật toán nhanh hơn hoặc phù hợp với mọi yêu cầu. Quyết định chọn thuật toán phải xét mục tiêu bảo mật, chuẩn tương thích, API thư viện và yêu cầu vận hành. Với hệ thống mới, đừng chọn MD5 hoặc SHA-1 chỉ vì chúng nhanh hoặc có sẵn trong một ví dụ cũ.

Không nên thay đổi thuật toán hoặc format digest một cách tùy tiện khi một giao thức, chữ ký hoặc hệ thống lưu trữ đã quy định chúng. Việc di chuyển cần hỗ trợ bản ghi cũ, cập nhật manifest/metadata và kiểm thử khả năng tương thích.

## 6. Thực hành: tính digest an toàn cho tệp

Hash phù hợp để phát hiện thay đổi của nội dung byte. Ví dụ đọc tệp theo từng khối để tránh nạp toàn bộ tệp lớn vào RAM:

```python
from pathlib import Path
import hashlib

def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as data_stream:
        for block in iter(lambda: data_stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

# Tính digest của tệp do bạn sở hữu:
# print(sha256_file("package.zip"))
```

Kết quả có thể so sánh với digest được cung cấp từ **nguồn đã xác thực**. Cần chú ý rủi ro tệp bị sửa giữa lúc đọc và lúc sử dụng (*time-of-check/time-of-use*): trong luồng yêu cầu bảo đảm chặt chẽ, hệ thống phải kiểm soát hoặc cố định đối tượng đã kiểm tra, thay vì chỉ so sánh digest rồi dùng lại một đường dẫn có thể thay đổi.

Việc dùng SHA-256 cho checksum có kiểm soát nguồn công bố là một trường hợp sử dụng phù hợp. Việc dùng SHA-256 **một lần** với mật khẩu, ngược lại, là trường hợp sử dụng không phù hợp vì mật khẩu thường có entropy thấp hơn nhiều so với một khóa ngẫu nhiên.

## 7. Vì sao SHA-256 không phải password hashing?

Giả sử cơ sở dữ liệu lưu:

```text
password_hash = SHA256(password)
```

Khi bản hash bị lộ, đối thủ có thể thử hàng loạt mật khẩu ứng viên trên thiết bị của mình mà không cần gửi một lần đăng nhập nào tới hệ thống. SHA-256 được tối ưu để **nhanh**, giúp các phép thử diễn ra với tốc độ cao trên phần cứng phù hợp. Nếu nhiều người dùng có cùng mật khẩu, cùng đầu vào còn tạo ra cùng digest.

Thêm salt riêng giải quyết được một phần nhưng không đủ:

```text
password_hash = SHA256(salt || password)
```

Salt ngẫu nhiên riêng cho từng lần băm khiến các bản hash của cùng một mật khẩu khác nhau và cản việc tận dụng chung bảng hash tính sẵn. Tuy nhiên, đối thủ có cả salt và digest sau khi đánh cắp bảng dữ liệu; họ vẫn tính lại **SHA-256 rất nhanh** cho mỗi ứng viên trên một tài khoản. Salt được phép công khai và không phải là một bí mật thay thế mật khẩu.

**Password hashing** dùng hàm dẫn xuất được thiết kế để mỗi phép thử tiêu tốn thời gian, và với nhiều thuật toán còn tiêu tốn lượng bộ nhớ đáng kể. Mỗi bản ghi nên lưu:

```text
algorithm + version + cost_parameters + random_salt + derived_hash
```

| Cơ chế | Đặc trưng chi phí | Khi dùng |
| --- | --- | --- |
| **SHA-256 / SHA3-256** | Rất nhanh, hữu ích để xử lý dữ liệu nói chung. | Digest toàn vẹn, thành phần trong giao thức; không lưu mật khẩu trực tiếp. |
| **Argon2id** | Có tham số bộ nhớ, số lượt và mức song song; memory-hard. | Ưu tiên cho password hashing trong hệ thống mới khi thư viện và hạ tầng hỗ trợ. |
| **scrypt** | Có tham số chi phí CPU/bộ nhớ; memory-hard. | Lựa chọn phù hợp khi Argon2id không sẵn có hoặc cần tương thích. |
| **bcrypt** | Tăng chi phí CPU theo work factor. | Tương thích nhiều hệ thống cũ; lưu ý nhiều phiên bản chỉ xử lý 72 byte đầu của mật khẩu. |
| **PBKDF2-HMAC** | Lặp nhiều vòng HMAC; chủ yếu tăng chi phí tính toán. | Phù hợp khi có yêu cầu chuẩn hóa hoặc tương thích cụ thể; hiệu chỉnh số vòng theo hướng dẫn và đo đạc hiện hành. |

Mức chi phí không thể chọn chỉ theo một con số trong tài liệu. Phải thử nghiệm trên phần cứng vận hành và tải đăng nhập đồng thời; cấu hình quá nặng có thể gây quá tải RAM/CPU hoặc mở đường cho từ chối dịch vụ. Đồng thời cần áp dụng rate limit, kiểm soát truy cập, MFA, quản lý phiên và chính sách mật khẩu tốt, bởi KDF mạnh **không làm cho mật khẩu dễ đoán trở thành khó đoán**.

### Phân biệt password KDF với KDF cho khóa có entropy cao

Tên gọi **KDF** bao trùm nhiều mục đích:

- **HKDF** thường dùng để trích xuất và mở rộng vật liệu khóa có entropy đủ cao thành các khóa dùng cho mục đích khác nhau; HKDF không được thiết kế để làm chậm thử đoán mật khẩu.
- **PBKDF2, scrypt và Argon2id** có thiết kế và tham số hướng tới đầu vào là mật khẩu con người, vốn thường có entropy thấp và có thể bị đoán.
- Một hàm băm mật mã như SHA-256 có thể là thành phần trong KDF hoặc HMAC, nhưng **không vì thế mà lời gọi `SHA256(password)` trở thành password KDF an toàn**.

Phải chọn đúng công cụ cho nguồn entropy và mục tiêu sử dụng; không dùng một thuật toán cho mọi loại bí mật chỉ vì cùng trả về một dãy byte trông giống nhau.

## 8. Ví dụ password hashing đúng cách bằng Argon2id

Thư viện `argon2-cffi` cung cấp API tạo và xác minh hash. Trong ví dụ này, tham số là **cấu hình để minh họa**, cần điều chỉnh theo môi trường thực tế trước khi đưa vào production:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB, đơn vị KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def store_new_password(password: str) -> str:
    # Thư viện tự tạo salt ngẫu nhiên khác nhau mỗi lần hash.
    return hasher.hash(password)

def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except exceptions.VerifyMismatchError:
        return False, None
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Lỗi bản hash phải được giám sát nội bộ; không công khai chi tiết.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

Khi đăng ký hoặc đổi mật khẩu, lưu chuỗi trả về từ `store_new_password`. Khi đăng nhập, lấy hash của tài khoản rồi dùng `verify_password`, không tự trích salt và băm lại bằng SHA-256. Nếu mật khẩu đúng và trả về `new_hash`, có thể cập nhật bản ghi bằng phép ghi **có điều kiện trên hash cũ** để không ghi đè một thay đổi mật khẩu đồng thời.

Ví dụ định dạng chuỗi Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<derived_hash_encoded>
```

Các phần giữ chỗ trong dấu `<...>` chỉ để minh họa, không phải dữ liệu hợp lệ. Thông tin algorithm, version, cost và salt giúp verifier dùng đúng phép tính khi xác minh các bản ghi khác thế hệ và quyết định lúc nào cần rehash.

**Không thể nâng cấp trực tiếp từ SHA-256, bcrypt hoặc PBKDF2 hash cũ sang Argon2id hash của cùng mật khẩu mà không biết mật khẩu gốc.** Khi hỗ trợ nhiều định dạng, hệ thống chọn verifier phù hợp với bản ghi cũ, xác minh thành công bằng mật khẩu vừa nhập, sau đó tạo hash Argon2id mới và ghi lại an toàn. Nếu thuật toán cũ không thể xác minh an toàn hoặc tài khoản không đăng nhập lâu, có thể cần quy trình đặt lại mật khẩu.

## 9. Những sai lầm thường gặp

| Thiết kế hoặc nhận định sai | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| “Hash là encryption một chiều, có thể giải mã khi có khóa.” | Hash thông thường không có thao tác giải mã hay khóa bí mật; có thể **đoán đầu vào** và tính lại hash. | Phân biệt hash, mã hóa và password KDF. |
| “SHA-256 cho digest dài, nên dùng lưu mật khẩu chắc chắn an toàn.” | SHA-256 quá nhanh đối với các mật khẩu do con người chọn. | Dùng Argon2id/scrypt/bcrypt/PBKDF2 có chi phí phù hợp và salt ngẫu nhiên riêng. |
| “Thêm salt vào SHA-256 là đủ chống brute force.” | Salt chặn nhiều phép tính dùng chung, nhưng không làm chậm mỗi phép thử SHA-256 đáng kể. | Dùng password KDF chuyên dụng; salt vẫn cần thiết. |
| “Nếu digest tệp khớp thì nhà phát hành chắc chắn đáng tin cậy.” | Đối thủ sửa được cả tệp và digest sẽ tạo cặp khớp mới. | Xác minh digest từ nguồn độc lập đáng tin, chữ ký số hoặc manifest đã ký. |
| “MD5/SHA-1 vẫn được vì chưa thấy lỗi trong ứng dụng.” | Các tấn công va chạm đã làm suy yếu chúng cho các mục đích cần collision resistance. | Di chuyển sang thuật toán phù hợp với chuẩn và giao thức. |
| “`SHA256(secret || message)` là một MAC chuẩn.” | Thiết kế tự chế có thể bị length-extension và lỗi phân định thông điệp. | Dùng HMAC hoặc AEAD được triển khai chuẩn. |
| “Chỉ cần so sánh hai chuỗi digest bằng `==`.” | Trong các giao thức xác thực, thời gian so sánh có thể là tín hiệu rò rỉ. | Dùng API xác minh chuyên dụng hoặc so sánh hằng thời gian cho MAC/secret. |
| “Cứ tăng cost KDF tối đa sẽ luôn an toàn hơn.” | Lưu lượng đăng nhập có thể làm cạn bộ nhớ/CPU, tạo điều kiện DoS. | Benchmark, giới hạn KDF đồng thời và bổ sung rate limit/MFA. |

### Checklist đánh giá một thiết kế sử dụng hash

- [ ] Xác định mục tiêu: kiểm tra thay đổi byte, xác thực thông điệp, chữ ký số, dẫn xuất khóa hay lưu mật khẩu.
- [ ] Chọn hash mật mã đang được hỗ trợ; không dùng MD5/SHA-1 cho mục tiêu yêu cầu chống va chạm.
- [ ] Định nghĩa chính xác byte đầu vào, cấu trúc dữ liệu, phiên bản và cách mã hóa/tuần tự hóa.
- [ ] Nếu cần xác thực nguồn, có HMAC với khóa được bảo vệ hoặc chữ ký số với khóa xác minh đáng tin.
- [ ] Nếu lưu mật khẩu, dùng password KDF chuyên dụng với salt riêng và tham số được benchmark; không dùng SHA-256 đơn lẻ.
- [ ] Không ghi mật khẩu, pepper, khóa MAC hoặc token phiên vào log; quản lý khóa và quyền truy cập thích hợp.
- [ ] Có cơ chế nâng cấp thuật toán/tham số và xác minh dữ liệu cũ an toàn khi di chuyển.
- [ ] Đường đăng nhập có bảo vệ chống đoán trực tuyến, MFA khi phù hợp và chính sách phiên độc lập với password hash.

## 10. Tổng kết

Một **cryptographic hash function** nhận thông điệp và tạo digest cố định, hướng tới các tính chất chống tìm tiền ảnh, chống tìm tiền ảnh thứ hai và chống va chạm. Nó là công cụ quan trọng cho kiểm tra toàn vẹn và nhiều giao thức mật mã, nhưng digest tự nó không mã hóa nội dung và cũng không chứng minh ai đã tạo nội dung.

Đối với **password hashing**, mối đe dọa quan trọng là kẻ tấn công đánh cắp bản hash rồi thử mật khẩu ngoại tuyến. SHA-256, SHA-3 hay BLAKE2 được thiết kế để băm dữ liệu nhanh, nên không trực tiếp đáp ứng yêu cầu làm chậm các phép thử đoán. Để lưu và xác minh mật khẩu, dùng KDF chuyên dụng như **Argon2id** hoặc phương án phù hợp khác, kèm salt ngẫu nhiên riêng, tham số chi phí được kiểm chứng và quy trình nâng cấp hash; kết hợp với chính sách mật khẩu, MFA và biện pháp bảo vệ đăng nhập.

### Tài liệu tham khảo

- NIST, [FIPS 180-4: Secure Hash Standard (SHS)](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — họ SHA-2, thuật toán và định nghĩa chuẩn.
- NIST, [FIPS 202: SHA-3 Standard](https://csrc.nist.gov/pubs/fips/202/final) — họ SHA-3 và các hàm dựa trên Keccak.
- RFC 2104, [HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104) — cấu trúc MAC dựa trên hàm băm.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — cách chọn KDF, salt, pepper và nâng cấp hash.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — cách hoạt động và tham số của Argon2.
