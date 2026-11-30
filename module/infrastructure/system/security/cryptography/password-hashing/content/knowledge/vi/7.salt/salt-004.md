# Salt ngẫu nhiên trong password hashing

## 1. Salt giải quyết vấn đề gì?

**Salt** là một giá trị được tạo ngẫu nhiên, gắn riêng với từng lần tạo password hash. Salt được đưa vào hàm dẫn xuất mật khẩu (*password-based key derivation function*, viết tắt **password KDF**) để ngay cả khi hai người dùng chọn cùng một mật khẩu, hệ thống vẫn lưu hai giá trị hash khác nhau với xác suất rất cao.

Chủ đề **Salt ngẫu nhiên** thuộc chương **Salt** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng tới lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2 và thực hành điều chỉnh chi phí, nâng cấp hash, bảo vệ luồng đăng nhập. Salt là một thành phần quan trọng trong thiết kế đó, nhưng **salt không thay thế thuật toán password hashing đủ chậm**.

Sau bài học này, bạn có thể:

- Giải thích tại sao salt phải được tạo ngẫu nhiên và riêng cho mỗi bản hash; phân biệt salt với mật khẩu và pepper.
- Mô tả salt ngăn việc so sánh trực tiếp các hash giống nhau và làm giảm lợi thế của các bảng hash tính sẵn.
- Dùng bộ sinh số ngẫu nhiên mật mã (CSPRNG) để tạo salt có độ dài phù hợp.
- Lưu và sử dụng lại đúng salt khi xác minh mật khẩu, đổi mật khẩu hoặc nâng cấp thuật toán.
- Nhận biết các lỗi như dùng chung salt, lấy thời gian/tên người dùng làm salt hoặc sinh salt mới khi xác minh.

## 2. Vì sao hash không salt gây rủi ro?

Xét hai tài khoản có cùng mật khẩu là `example-password`. Nếu hệ thống lưu:

```text
stored_hash = SHA256(password)
```

thì cùng đầu vào sẽ cho cùng SHA-256 digest. Người có được bảng người dùng có thể nhận ra các tài khoản dùng chung mật khẩu mà chưa cần biết mật khẩu cụ thể. Họ còn có thể thử một danh sách các mật khẩu phổ biến, tính trước hash rồi đối chiếu với nhiều tài khoản.

Một thiết kế có salt được biểu diễn khái quát như sau:

```text
salt_A  = CSPRNG(16 byte)
hash_A  = PasswordKDF(password_A, salt_A, cost)

salt_B  = CSPRNG(16 byte)
hash_B  = PasswordKDF(password_B, salt_B, cost)

record_A = (algorithm, cost, salt_A, hash_A)
record_B = (algorithm, cost, salt_B, hash_B)
```

Nếu `password_A = password_B` nhưng `salt_A` và `salt_B` khác nhau, hai kết quả KDF thông thường sẽ khác nhau. Hệ thống lưu salt kèm hash để sau này xác minh. **Salt không cần là bí mật**: kẻ tấn công có thể biết salt và vẫn bị buộc thực hiện phép KDF cho mỗi mật khẩu ứng viên ứng với salt tương ứng.

| Tình huống | Không có salt riêng | Có salt ngẫu nhiên riêng |
| --- | --- | --- |
| Hai tài khoản dùng cùng mật khẩu | Hash thường giống nhau nếu cùng thuật toán và tham số. | Hash thông thường khác nhau vì mỗi lần dùng salt khác. |
| Dùng bảng kết quả đã tính trước | Có thể đối chiếu trực tiếp nhiều hash cùng dạng. | Kết quả tính sẵn với salt khác không áp dụng trực tiếp cho salt mới. |
| Thử một ứng viên trên nhiều tài khoản | Có thể tận dụng lại digest của ứng viên đó. | Phải tính KDF với salt tương ứng cho mỗi hash mục tiêu. |
| Tấn công một tài khoản cụ thể sau khi lộ DB | Vẫn thử được các mật khẩu ứng viên. | **Vẫn thử được** vì salt được lưu cùng hash; độ tốn kém đến từ KDF và độ khó đoán của mật khẩu. |

Điểm mấu chốt: **salt ngăn tái sử dụng kết quả băm trên nhiều bản ghi**, nhưng không làm tăng entropy vốn có của mật khẩu. Một mật khẩu quá phổ biến vẫn có thể bị tìm ra trong vài lần thử, dù salt được tạo đúng.

### Mối liên hệ với tấn công dò đoán ngoại tuyến

```mermaid
flowchart TD
    A["Bảng xác thực bị đánh cắp"] --> B["Đối thủ đọc hash, salt và chi phí KDF"]
    B --> C["Chọn một mật khẩu ứng viên"]
    C --> D["Tính KDF với salt của bản ghi mục tiêu"]
    D --> E{"Digest khớp?"}
    E -- "Không" --> C
    E -- "Có" --> F["Tìm được ứng viên mật khẩu cho bản ghi đó"]
```

Vì đối thủ không phải gửi yêu cầu đến máy chủ ứng dụng, CAPTCHA và giới hạn đăng nhập **không trực tiếp làm chậm** các phép thử này. Phải kết hợp salt với Argon2id hoặc password KDF thích hợp để mỗi lần thử tốn tài nguyên hơn; vẫn cần rate limit và MFA để bảo vệ luồng đăng nhập trực tuyến.

## 3. “Ngẫu nhiên” nghĩa là gì khi tạo salt?

Salt cần được tạo bằng **CSPRNG**: bộ sinh số ngẫu nhiên mật mã dựa trên nguồn ngẫu nhiên được hệ điều hành cung cấp hoặc thư viện mật mã đáng tin cậy. Đầu ra phải khó dự đoán và có xác suất trùng cực thấp khi tạo nhiều bản hash. Khi dùng thư viện password hashing phổ biến, hãy ưu tiên để thư viện tạo salt thay vì tự triển khai.

Đối với các thiết kế cần ứng dụng tự cung cấp salt, lựa chọn thực tế thường là **ít nhất 16 byte (128 bit) ngẫu nhiên** cho mỗi lần băm. Đây là độ dài salt, không phải độ dài mật khẩu và cũng không phải kích thước đầu ra KDF. Cần tuân theo giới hạn và khuyến nghị cụ thể của thuật toán/thư viện đang dùng.

Ví dụ Python:

```python
import secrets

salt = secrets.token_bytes(16)  # 16 byte = 128 bit
assert len(salt) == 16

# Đây là dữ liệu nhị phân; có thể mã hóa Base64 để lưu/chuyển.
# Không dùng random.random() hoặc seed bằng thời gian hệ thống.
```

Không dùng `random.random()`, `randint()` thuộc bộ sinh ngẫu nhiên thông thường, thời gian hiện tại, ID người dùng hoặc một hàm hash của tên đăng nhập để làm salt. Các giá trị đó có thể dự đoán, trùng lặp hoặc được tính lại từ dữ liệu công khai; chúng không đáp ứng mục đích của salt ngẫu nhiên.

### Salt có cần dài hơn nhiều không?

Salt không phải một khóa bí mật. Độ dài salt chủ yếu giúp các bản ghi có **giá trị salt riêng**, tránh va chạm khi phát sinh số lượng lớn. Nếu một CSPRNG chọn độc lập và đều trong không gian `2^b` salt khác nhau, xác suất có **ít nhất một cặp trùng salt** trong `q` lần sinh (khi xác suất còn nhỏ) được xấp xỉ bởi:

\[
P(\text{có va chạm}) \approx \frac{q(q-1)}{2^{b+1}}.
\]

Ví dụ, với **một tỷ (10⁹) lần sinh salt 128 bit** độc lập, xác suất trùng salt xấp xỉ `1,5 × 10^-21`, rất nhỏ. Đây là ví dụ toán học theo giả định nguồn ngẫu nhiên tốt, không phải chứng minh CSPRNG thực tế không bao giờ lỗi. Mở rộng salt thành hàng nghìn byte không tự làm password KDF an toàn hơn tương ứng, mà có thể tăng chi phí lưu trữ và xử lý đầu vào.

**Phân biệt:**

- **Không dự đoán được**: đối thủ không thể đoán chính xác salt *trước khi được tạo* bằng cách nhìn thời gian, ID hoặc quy luật sinh. Điều này giúp tránh việc chuẩn bị trước kết quả dùng cho những salt sắp được sinh.
- **Duy nhất trong thực tế**: các lần băm có salt khác nhau với xác suất rất cao. Điều này hạn chế tận dụng chung phép thử giữa các bản ghi.
- **Không cần giữ bí mật**: một khi đã lưu, salt có thể được đọc cùng hash mà không làm mất mục đích chính của nó. KDF phải vẫn đủ tốn kém nếu đối thủ biết cả hai.

Không phải nhiệm vụ của salt là giúp một mật khẩu có entropy thấp trở thành một mật khẩu có entropy cao. Một salt công khai dù chứa 128 bit ngẫu nhiên vẫn không cộng thêm 128 bit vào độ khó đoán **mật khẩu của người dùng** khi đối thủ đã lấy được bản ghi.

## 4. Salt xuất hiện ở đâu trong bản ghi password hash?

Các thư viện hiện đại thường lưu thuật toán, phiên bản, tham số chi phí, salt và đầu ra trong **một chuỗi hash tự mô tả**. Ví dụ cấu trúc PHC cho Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<derived_hash_base64>
```

Trong đó:

| Trường | Ý nghĩa |
| --- | --- |
| `argon2id` | Thuật toán password KDF. |
| `v=19` | Phiên bản thuật toán Argon2 được mã hóa theo định dạng. |
| `m=65536,t=3,p=1` | Ví dụ memory cost, số lượt và mức song song; cần điều chỉnh theo tải thực tế. |
| `<salt_base64>` | Salt đã được mã hóa để lưu ở dạng văn bản. |
| `<derived_hash_base64>` | Kết quả KDF đã mã hóa, **không phải mật khẩu gốc**. |

Các phần trong ngoặc nhọn chỉ để minh họa, không tạo thành một hash hợp lệ. Khi sử dụng API `hash` và `verify` của thư viện, ứng dụng thường lưu **nguyên chuỗi trả về**; không cần tách salt thành cột riêng trừ khi định dạng và quy trình vận hành yêu cầu.

Với bcrypt, salt và work factor cũng thường nằm ngay trong chuỗi hash chuẩn. Với scrypt hoặc PBKDF2-HMAC, nhiều thư viện cung cấp một định dạng tương tự; nếu API chỉ trả byte dẫn xuất, ứng dụng phải định nghĩa định dạng lưu trữ bao gồm **thuật toán + tham số + salt + hash** một cách nhất quán, có phiên bản và không nhập nhằng.

Salt có thể được lưu công khai cùng hash, nhưng **quyền đọc bảng xác thực vẫn phải được hạn chế**: người đánh cắp được hash có thể tấn công ngoại tuyến và khai thác thêm định danh tài khoản.

## 5. Thực hành: để Argon2id tự sinh salt

Với hệ thống mới, Argon2id là lựa chọn ưu tiên khi môi trường hỗ trợ. Thư viện Python `argon2-cffi` sẽ tạo salt mới cho mỗi lần gọi `hash` và nhúng salt vào chuỗi kết quả. Cấu hình ở đây chỉ nhằm minh họa; cần benchmark theo tài nguyên và lưu lượng thật trước khi dùng production.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # KiB, tương đương 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,            # Salt ngẫu nhiên 16 byte
)


def create_password_hash(password: str) -> str:
    # Mỗi lần gọi, thư viện tự tạo salt mới.
    return hasher.hash(password)


def check_password(password: str, stored_hash: str) -> bool:
    try:
        # Thư viện đọc salt và tham số ngay trong stored_hash.
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        # Log nội bộ theo loại lỗi, không ghi password/hash vào log.
        return False


sample_a = create_password_hash("demo-only-password")
sample_b = create_password_hash("demo-only-password")

assert sample_a != sample_b                   # Khác salt, khác chuỗi hash
assert check_password("demo-only-password", sample_a)
assert check_password("demo-only-password", sample_b)
assert not check_password("wrong-password", sample_a)
```

`demo-only-password` chỉ là dữ liệu minh họa và không nên dùng làm mật khẩu thật. Hai bản hash khác nhau **không phải lỗi**; đó chính là hệ quả mong muốn khi sinh salt mới.

Ở bước đăng nhập, **không gọi `create_password_hash(password_vua_nhap)` rồi so chuỗi mới với hash đã lưu**. Làm vậy sẽ sinh salt mới, khiến hai chuỗi hash thường khác nhau ngay cả khi mật khẩu đúng. Thay vào đó, gọi API `verify` với **hash đã lưu**, để thư viện dùng lại salt và tham số từ bản ghi cũ.

### Nếu phải tự truyền salt cho KDF

Ví dụ PBKDF2-HMAC trong thư viện chuẩn Python cho thấy rõ nơi salt được dùng; trong sản phẩm thực tế nên ưu tiên thư viện password hashing và định dạng lưu trữ chuẩn đã được kiểm chứng. Số vòng trong ví dụ là **giá trị minh họa**, không phải ngưỡng bắt buộc hay khuyến nghị vĩnh viễn.

```python
import base64
import hashlib
import hmac
import secrets

ITERATIONS = 600_000  # Cần đối chiếu hướng dẫn hiện hành và benchmark


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(data: str) -> bytes:
    return base64.b64decode(data, validate=True)


def create_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=32
    )
    return {
        "algorithm": "pbkdf2-sha256",
        "iterations": ITERATIONS,
        "salt_b64": b64encode(salt),
        "hash_b64": b64encode(derived),
    }


def verify_pbkdf2_record(password: str, record: dict) -> bool:
    # Chỉ xử lý các định dạng/chi phí đã được hệ thống cho phép.
    if record["algorithm"] != "pbkdf2-sha256":
        return False
    iterations = record["iterations"]
    if type(iterations) is not int or not 1 <= iterations <= 2_000_000:
        return False
    try:
        salt = b64decode(record["salt_b64"])
        expected = b64decode(record["hash_b64"])
    except (ValueError, TypeError):
        return False
    if len(salt) != 16 or len(expected) != 32:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)
```

Trong ví dụ, salt được sinh **một lần khi tạo record** rồi lưu bằng Base64. Khi verify, code **giải mã salt cũ từ record** chứ không tạo salt mới. Giới hạn thuật toán, số vòng và độ dài dữ liệu giúp tránh việc một bản ghi lỗi hoặc bị sửa ép hệ thống thực hiện phép KDF ngoài khả năng tài nguyên. Ứng dụng thực tế còn phải xử lý thiếu trường, kiểu dữ liệu không đúng, độ dài đầu vào và cơ chế phát hiện lỗi nội bộ; đừng dùng ví dụ này như một thư viện xác thực hoàn chỉnh.

## 6. Vòng đời của salt: tạo, dùng lại, thay mới

Salt gắn với **một bản hash cụ thể**, không chỉ với một người dùng. Vì vậy, khi mật khẩu hoặc chính bản hash được tạo lại, thông thường phải sinh salt mới.

| Sự kiện | Phải làm gì với salt? | Lý do |
| --- | --- | --- |
| Đăng ký tài khoản | Sinh salt mới khi tạo hash ban đầu. | Mỗi bản ghi có ngữ cảnh hash độc lập. |
| Đăng nhập và xác minh | **Dùng lại salt đã lưu** trong hash; không sinh salt. | Chỉ như vậy mới so được kết quả với hash đã lưu. |
| Đổi mật khẩu | Sinh salt mới cùng hash mới. | Tạo một bản ghi xác minh độc lập với bản trước. |
| Đặt lại mật khẩu qua quy trình khôi phục | Sinh salt mới cùng hash của mật khẩu mới. | Không được tiếp tục dựa vào salt/hash của mật khẩu cũ. |
| Nâng cấp tham số KDF khi đăng nhập đúng | Xác minh hash cũ bằng salt cũ; sau đó tạo hash mới với **salt mới**. | Cho phép tăng chi phí và đổi format mà không giữ lại phụ thuộc cũ. |
| Di chuyển từ bcrypt/PBKDF2 sang Argon2id | Xác minh đúng theo thuật toán cũ, rồi tạo hash Argon2id với salt mới. | Không chuyển đổi trực tiếp hash cũ thành hash mới khi không biết mật khẩu. |
| Khôi phục từ bản sao lưu | Giữ nguyên salt tương ứng với hash trong bản sao. | Thay riêng salt sẽ khiến mật khẩu hiện tại không xác minh được. |

Ví dụ quy trình nâng cấp an toàn:

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Lấy bản hash cũ, gồm salt và chi phí cũ"]
    B --> C["Verify bằng đúng dữ liệu hash cũ"]
    C --> D{"Mật khẩu đúng?"}
    D -- "Không" --> E["Từ chối xác thực"]
    D -- "Có" --> F{"Cần rehash?"}
    F -- "Không" --> G["Tiếp tục các bước MFA/chính sách đăng nhập"]
    F -- "Có" --> H["Sinh salt mới và tính KDF bằng chi phí mới"]
    H --> I["Cập nhật hash có điều kiện dựa trên giá trị cũ"]
    I --> G
```

Để tránh ghi đè một lần đổi mật khẩu diễn ra đồng thời, ứng dụng có thể cập nhật hash bằng thao tác **compare-and-swap**, ví dụ `UPDATE ... WHERE user_id = ? AND password_hash = ?` với hash cũ đã đọc. Nếu không còn khớp thì không ghi đè dữ liệu mới. Quá trình nâng cấp hash không được vượt qua MFA hoặc trạng thái khóa tài khoản: xác minh mật khẩu là một bước trong xác thực, không phải toàn bộ quyền truy cập.

### Salt và pepper: hai vai trò khác nhau

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Có cần bí mật? | **Không**. | **Có**; phải quản lý như bí mật mật mã. |
| Nơi lưu điển hình | Cùng chuỗi hash hoặc cùng record xác thực. | Ngoài cơ sở dữ liệu hash, ví dụ kho quản lý khóa/HSM. |
| Phạm vi | Tạo riêng cho từng bản hash. | Có thể được quản lý ở mức dịch vụ/nhóm theo thiết kế. |
| Mục tiêu chính | Làm khác biệt các hash và ngăn tái sử dụng phép tính giữa các bản ghi. | Tăng trở ngại nếu bản hash bị lộ mà pepper còn bí mật. |
| Có thay password KDF không? | Không. | Không. |

Pepper không phải “salt được giấu kín”. Việc dùng pepper cần chọn một thiết kế có phân tích bảo mật và kế hoạch xoay vòng/khôi phục phù hợp; không tự chế cách ghép chuỗi hoặc mã hóa nhiều lần. Nếu pepper bị mất, xác minh các bản ghi cũ có thể không thực hiện được và phải dùng quy trình đặt lại mật khẩu.

## 7. Salt và các password KDF thông dụng

| Thuật toán | Xử lý salt | Điều cần chú ý khi xác minh |
| --- | --- | --- |
| **Argon2id** | Nhiều thư viện tạo salt ngẫu nhiên và đóng gói vào chuỗi PHC. | Dùng API `verify(encoded_hash, password)` để đọc lại tham số và salt cũ. |
| **bcrypt** | Các thư viện thường tạo salt riêng khi gọi `gensalt` hoặc hàm tạo hash cao cấp; salt và cost nằm trong chuỗi kết quả. | Không tạo salt mới để so chuỗi hash; lưu ý một số triển khai chỉ xử lý 72 byte đầu vào. |
| **scrypt** | Thường nhận salt dạng byte và các tham số `N, r, p`. | Lưu salt và các tham số; kiểm soát tài nguyên vì scrypt dùng bộ nhớ. |
| **PBKDF2-HMAC** | Nhận salt và số vòng lặp; có thể cần ứng dụng tự lưu metadata. | Lưu đúng PRF, số vòng, salt và chiều dài kết quả; sử dụng so sánh an toàn. |

Salt phải dùng với **KDF có chi phí phù hợp**. `SHA256(salt || password)` vẫn là phép băm quá nhanh để lưu mật khẩu do người dùng tự chọn. Argon2id và scrypt có tham số bộ nhớ; bcrypt và PBKDF2 tăng chi phí tính toán theo cách khác. Cấu hình chi phí cần được đo trên máy chủ và dưới tải đăng nhập đồng thời để giảm tốc độ dò đoán ngoại tuyến nhưng vẫn hạn chế nguy cơ từ chối dịch vụ.

Ví dụ, hai người dùng có cùng mật khẩu yếu `123456`, mỗi người dùng salt 128 bit khác nhau. Đối thủ có hash và salt vẫn có thể thử `123456` cho **từng record**. Nếu phép thử đầu tiên khớp, salt không giúp mật khẩu yếu đó trở nên khó đoán; password KDF chỉ làm phép thử ấy đắt hơn. Vì vậy cần kiểm tra mật khẩu yếu/đã lộ, hỗ trợ trình quản lý mật khẩu, rate limit, MFA và giám sát đăng nhập.

## 8. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Dùng một salt cố định cho cả hệ thống | Những người dùng cùng mật khẩu có thể vẫn có cùng hash; phép tính có thể được dùng lại giữa các bản ghi. | Tạo salt mới độc lập cho từng lần băm. |
| Dùng tên tài khoản, email, ngày sinh hoặc ID làm salt | Salt có tính dự đoán và không bảo đảm ngẫu nhiên/riêng biệt trong mọi trường hợp. | Dùng CSPRNG hoặc API tạo salt của thư viện password hashing. |
| Dùng thời gian hiện tại hoặc bộ sinh ngẫu nhiên thông thường | Salt có thể trùng hoặc bị dự đoán theo nguồn tạo. | Lấy byte ngẫu nhiên từ nguồn mật mã được hệ điều hành cung cấp. |
| Băm lần hai với salt mới khi đăng nhập rồi so chuỗi hash | Mật khẩu đúng thường bị từ chối vì salt khác dẫn đến kết quả khác. | Gọi API `verify` trên hash cũ để dùng lại salt đã lưu. |
| Sinh salt một lần cho người dùng rồi tái sử dụng qua các lần đổi mật khẩu | Những bản hash khác thế hệ không có tính độc lập mong muốn. | Sinh salt mới với mỗi bản hash mới. |
| Giữ salt trong biến môi trường bí mật và không lưu cùng hash | Phức tạp hóa xác minh, nhầm với pepper; mất salt làm bản hash không thể kiểm tra. | Lưu salt công khai kèm hash; nếu dùng pepper, bảo vệ và quản lý pepper riêng. |
| Coi salt 128 bit là “cộng 128 bit entropy cho mật khẩu” | Đánh giá sai khả năng đoán mật khẩu yếu sau khi bản hash và salt bị lộ. | Đánh giá độ khó đoán của **mật khẩu** và giá mỗi lần thử KDF riêng biệt. |
| Dùng SHA-256 nhanh vì đã có salt | Thử đoán ngoại tuyến vẫn rẻ trên phần cứng song song. | Dùng Argon2id hoặc password KDF thích hợp với chi phí được hiệu chỉnh. |
| Tự tạo format hash không lưu phiên bản/tham số | Về sau khó verify bản ghi cũ hoặc di chuyển thuật toán. | Dùng format chuẩn hoặc bản ghi có phiên bản đầy đủ, kiểm tra dữ liệu đầu vào. |

## 9. Bài tập tình huống

**Tình huống A — Hai tài khoản có cùng hash.** Bảng người dùng lưu `SHA256(password)`. Bạn quan sát hai hash trùng nhau.

*Phân tích:* Với cùng SHA-256, hai tài khoản có thể có cùng mật khẩu, dù về mặt toán học vẫn có khả năng va chạm hash. Nếu hệ thống dùng salt ngẫu nhiên riêng và password KDF, việc hai người chọn cùng mật khẩu sẽ không còn trực tiếp tạo chuỗi hash giống nhau. Cần lên kế hoạch nâng cấp sang KDF phù hợp sau khi người dùng xác minh đúng mật khẩu hoặc qua quy trình đặt lại.

**Tình huống B — Đăng nhập thất bại sau thay đổi code.** Đội phát triển chuyển từ salt lưu trong cột DB sang tự sinh salt ở mỗi request xác minh.

*Phân tích:* Đây là lỗi vòng đời: mật khẩu phải được xác minh với **salt của bản hash đã lưu**. Cần phục hồi cách đọc salt tương ứng với hash cũ; không ghi đè hash cũ theo mật khẩu người dùng nhập nếu chưa xác minh đúng.

**Tình huống C — Một tỷ hash được tạo trong thời gian dài.** Hệ thống chọn salt ngẫu nhiên 16 byte cho mỗi hash.

*Phân tích:* Nếu CSPRNG tốt và độc lập, xác suất có một cặp trùng salt vẫn cực nhỏ theo birthday bound. Phải bảo đảm thư viện sinh salt thực sự ngẫu nhiên, không có tình huống clone bộ sinh với trạng thái trùng hoặc dùng một salt mặc định. Không cần phóng đại độ dài salt để bù cho password KDF quá nhanh.

**Tình huống D — Lộ cơ sở dữ liệu.** Mọi record đều có Argon2id hash và salt đúng, nhưng nhiều mật khẩu thuộc nhóm phổ biến.

*Phân tích:* Salt làm tăng khó khăn khi thử cùng một ứng viên trên nhiều bản ghi, Argon2id làm tăng chi phí cho từng phép thử, nhưng không loại bỏ nguy cơ tìm được mật khẩu phổ biến sớm. Phải đánh giá phạm vi lộ dữ liệu, chính sách đổi mật khẩu, MFA, thu hồi phiên và cảnh báo người dùng khi thích hợp.

### Checklist triển khai

- [ ] Mỗi lần tạo password hash đều sử dụng salt ngẫu nhiên mới từ CSPRNG hoặc API chuẩn của thư viện.
- [ ] Salt có độ dài phù hợp với thuật toán, thường tối thiểu 16 byte nếu hệ thống tự truyền salt.
- [ ] Salt được lưu cùng hash và các tham số thuật toán; không bị nhầm với pepper bí mật.
- [ ] Khi đăng nhập, verifier luôn dùng salt **đã lưu**, không sinh salt mới.
- [ ] Khi đổi mật khẩu hoặc rehash, tạo **salt mới** cùng hash mới; ghi cập nhật có điều kiện nếu có thể xảy ra xung đột.
- [ ] Dùng Argon2id/scrypt/bcrypt/PBKDF2 theo nhu cầu hệ thống; hiệu chỉnh chi phí dựa trên benchmark và tải thật.
- [ ] API xác minh kiểm soát dữ liệu hash lỗi, giới hạn tài nguyên và không tiết lộ mật khẩu/hash qua log.
- [ ] Luồng đăng nhập có rate limit, kiểm tra bất thường và MFA khi thích hợp.
- [ ] Có kế hoạch nâng cấp hash và ứng phó nếu cơ sở dữ liệu xác thực bị lộ.

## 10. Ghi nhớ

**Salt ngẫu nhiên là dữ liệu công khai, riêng biệt cho từng bản hash.** Nó làm cho các password hash không thể được đối chiếu hay tái sử dụng phép tính hàng loạt theo cách đơn giản như khi không có salt. Muốn thực hiện đúng, hãy để thư viện password hashing sinh salt bằng CSPRNG, lưu salt cùng hash và dùng lại chính salt đó khi verify; chỉ sinh salt mới khi tạo một **hash mới**. Salt phải được kết hợp với password KDF có chi phí phù hợp, mật khẩu khó đoán, bảo vệ dữ liệu xác thực và các lớp kiểm soát đăng nhập.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — nguyên tắc dùng salt, pepper, KDF và nâng cấp hash.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — thuật toán Argon2 và cách dùng tham số salt.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — lưu trữ và xác minh bí mật xác thực.
- Python Documentation, [`secrets` — Generate secure random numbers](https://docs.python.org/3/library/secrets.html) — tạo byte ngẫu nhiên từ nguồn mật mã.
