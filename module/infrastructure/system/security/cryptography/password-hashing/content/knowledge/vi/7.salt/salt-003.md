# Salt công khai

## 1. Salt được công khai có còn bảo vệ mật khẩu không?

**Có. Salt của password hashing được thiết kế để có thể công khai.** Salt là dữ liệu ngẫu nhiên, riêng cho mỗi lần tạo hash, được đưa vào hàm dẫn xuất khóa dành cho mật khẩu (*password-based key derivation function*, KDF). Khi xác minh đăng nhập, máy chủ cần sử dụng lại chính salt đã tạo cùng bản hash; vì vậy salt thường được **lưu ngay trong chuỗi hash** tại cơ sở dữ liệu.

Đây là điểm dễ gây hiểu nhầm của chương **Salt** trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng đến lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến (offline guessing)**, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành lựa chọn salt, điều chỉnh chi phí tính toán, nâng cấp hash, bảo vệ luồng đăng nhập. Trong bức tranh đó:

- **Mật khẩu** là bí mật người dùng biết; không được lưu dưới dạng rõ.
- **Salt** là giá trị ngẫu nhiên **không cần giữ bí mật**; mục đích chính là làm cho từng bản hash khác nhau và chống tái sử dụng tính toán giữa các tài khoản.
- **Password hash** là dữ liệu kiểm chứng cần được bảo vệ khỏi lộ lọt, bởi kẻ tấn công có thể dùng nó để kiểm tra mật khẩu đoán thử.
- **Pepper** (nếu có) là bí mật bổ sung **phải được giữ ngoài cơ sở dữ liệu** và cần chính sách quản lý riêng.

Sau bài này, bạn sẽ có thể giải thích được tại sao salt vẫn hữu ích khi kẻ tấn công đã biết salt, thiết kế cách sinh và lưu salt đúng, phân tích điều gì xảy ra khi cơ sở dữ liệu hash bị lộ, và xác minh tính đúng đắn qua ví dụ Argon2id.

> **Thông điệp trọng tâm:** Salt không được dựa vào tính bí mật để bảo vệ mật khẩu. Giá trị bảo vệ của salt đến từ tính **riêng biệt, đủ khó trùng và cách kết hợp với KDF chuyên dụng**.

## 2. Salt tham gia quy trình hash và xác minh như thế nào?

Giả sử người dùng chọn mật khẩu `P`, hệ thống sinh salt `S` bằng bộ sinh số ngẫu nhiên an toàn mật mã (CSPRNG), chọn thuật toán và các tham số chi phí `C`. Mô hình khái niệm là:

```text
H = PasswordKDF(password=P, salt=S, cost=C)
Lưu: algorithm + parameters + S + H
```

Khi đăng nhập, máy chủ đọc salt và tham số đã lưu, chạy thao tác kiểm chứng do thư viện cung cấp với mật khẩu người dùng vừa nhập, rồi quyết định khớp hay không. Hệ thống **không cần giải mã** để lấy lại `P`, và cũng không cần salt là bí mật.

```mermaid
flowchart TD
    A["Đăng ký: nhận mật khẩu qua TLS"] --> B["CSPRNG tạo salt mới"]
    B --> C["KDF chuyên dụng với salt và cost"]
    C --> D["Lưu chuỗi hash có thuật toán, tham số, salt, kết quả"]
    E["Đăng nhập: nhận mật khẩu người dùng nhập"] --> F["Lấy chuỗi hash đã lưu"]
    D -. "Dữ liệu lưu" .-> F
    F --> G["Thư viện đọc salt và tham số"]
    G --> H["Thư viện xác minh mật khẩu"]
    H --> I{"Khớp?"}
    I -- "Không" --> J["Từ chối và ghi sự kiện an toàn"]
    I -- "Có" --> K["Kiểm tra yếu tố khác, cấp phiên theo chính sách"]
```

**Ví dụ định dạng lưu:** Các thư viện Argon2 thường tạo chuỗi theo chuẩn mã hóa dạng **PHC string**, minh họa bằng cấu trúc rút gọn:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Trong chuỗi này, định danh `argon2id`, phiên bản, bộ tham số `m`, `t`, `p`, salt và kết quả hash đều có thể đọc hoặc giải mã định dạng. Mục tiêu không phải che các thành phần này: **chi phí dò đoán phải vẫn cao khi kẻ tấn công biết toàn bộ định dạng, salt và cost**. Đây là cách thiết kế mật mã có thể được kiểm chứng độc lập.

Không tự tách, sửa hoặc ghép các thành phần bằng một công thức ngẫu hứng nếu thư viện đã cung cấp API `hash` và `verify`. Bản hash phải giữ lại đủ thuật toán và tham số để xác minh cả các tài khoản sử dụng cấu hình cũ.

## 3. Vì sao salt công khai vẫn có tác dụng?

### 3.1. Hai người có cùng mật khẩu không có cùng hash

Không dùng salt hoặc dùng **cùng salt cố định** có thể khiến hai người chọn cùng `P` tạo kết quả kiểm chứng giống nhau với cùng thuật toán và tham số:

```text
KDF(P, fixed_salt, C) == KDF(P, fixed_salt, C)
```

Nếu tạo hai salt ngẫu nhiên khác nhau `S1` và `S2`, thông thường:

```text
KDF(P, S1, C) != KDF(P, S2, C)  (khi S1 khác S2)
```

| Tài khoản | Mật khẩu ví dụ (không được lưu) | Salt | Giá trị hash |
| --- | --- | --- | --- |
| A | `ViDu-DungChung!` | `S_A` ngẫu nhiên | `H_A = KDF(P, S_A, C)` |
| B | `ViDu-DungChung!` | `S_B` ngẫu nhiên | `H_B = KDF(P, S_B, C)` |
| C | `MatKhauKhac!` | `S_C` ngẫu nhiên | `H_C = KDF(P_C, S_C, C)` |

Kết quả thường là `H_A != H_B`, dù A và B có cùng mật khẩu. Người chỉ nhìn bảng hash không thể đơn giản so sánh bằng nhau để nhận diện những tài khoản có cùng mật khẩu. Đây là **tính tách biệt giữa các bản hash** (*per-hash uniqueness*), không phải khả năng che giấu tuyệt đối các mật khẩu yếu.

### 3.2. Giảm lợi ích của bảng tính sẵn và rainbow table

Nếu hàng triệu tài khoản dùng cùng một hàm hash nhanh **không salt**, kẻ tấn công có thể tính trước `Hash(candidate)` cho một danh sách mật khẩu rồi so kết quả với nhiều bản ghi. Một tập phép tính có thể được tái sử dụng rộng rãi.

Khi mỗi tài khoản có salt ngẫu nhiên riêng, phép tính cho ứng viên `candidate` phải xét salt tương ứng:

```text
HashCandidateForA = KDF(candidate, S_A, C)
HashCandidateForB = KDF(candidate, S_B, C)
```

Kết quả dùng với `S_A` không thể đem so trực tiếp như kết quả dùng với `S_B`. Vì có rất nhiều salt khả dĩ, việc tính sẵn một bảng bao phủ mọi salt trở nên không thực tế. Salt ngẫu nhiên hạn chế tính hữu ích của **rainbow table** và các bảng hash tính sẵn dùng chung.

**Lưu ý:** Salt **không** ngăn kẻ tấn công tính thử một mật khẩu rất phổ biến cho từng tài khoản đã bị lộ hash. Kẻ tấn công vẫn biết `S_A`, `S_B` và có thể thử `123456` cho cả A lẫn B. Salt chỉ làm khó việc **tái sử dụng cùng phép tính** và tiền tính; nó không làm một mật khẩu yếu bỗng trở nên khó đoán.

### 3.3. Minh họa chi phí khi nhắm nhiều tài khoản

Giả sử có `U` tài khoản và danh sách `D` ứng viên mật khẩu. Nếu tất cả dùng cùng một hàm và cùng salt, người tấn công có thể tính hash cho mỗi ứng viên một lần rồi so với nhiều tài khoản. Nếu mỗi tài khoản có salt khác nhau, để **kiểm tra mọi ứng viên cho mọi tài khoản**, về mặt khái niệm phải chạy tối đa khoảng `U × D` phép tính KDF riêng:

```text
Salt dùng chung:       D phép KDF cho tập ứng viên, rồi so nhiều hash
Salt riêng từng hash:  U × D phép KDF để thử đủ mọi ứng viên trên U hash
```

Đây là mô hình minh họa chi phí **bao phủ toàn bộ tài khoản**, không phải cam kết tỷ lệ hiệu năng chính xác. Kẻ tấn công thực tế có thể thử ít ứng viên hơn, ưu tiên tài khoản có giá trị, xử lý song song trên GPU/CPU, hoặc dừng sớm khi đoán trúng. **Một bản hash riêng lẻ** vẫn có thể bị tấn công ngoại tuyến theo từ điển ngay cả với salt đúng.

Salt phát huy tác dụng tốt nhất khi kết hợp với **KDF được thiết kế cố ý tốn tài nguyên** và người dùng chọn mật khẩu khó đoán.

## 4. Nếu salt đã công khai, tại sao phải sinh ngẫu nhiên?

Tính ngẫu nhiên và tính bí mật là **hai thuộc tính khác nhau**. Salt không cần bí mật nhưng cần tránh việc các tài khoản hoặc lần đổi mật khẩu dùng cùng giá trị, đồng thời không tạo điều kiện thuận lợi để chuẩn bị trước phép tính cho những salt có thể dự đoán.

Một salt đúng nên có các đặc điểm:

1. **Sinh bằng CSPRNG** trên máy chủ hoặc thư viện mật mã đáng tin cậy; không dùng bộ sinh giả ngẫu nhiên thông thường cho dữ liệu bảo mật.
2. **Mới cho mỗi lần hash:** đăng ký tài khoản, đổi mật khẩu, đặt lại mật khẩu và rehash khi thay đổi tham số đều có thể tạo salt mới.
3. **Độ dài đủ để xác suất trùng cực thấp:** 16 byte (**128 bit**) ngẫu nhiên là mốc thực hành phổ biến. Thư viện có thể có mặc định bảo mật khác; ưu tiên API chính thức và kiểm tra cấu hình đang dùng.
4. **Có thể lưu công khai cùng hash** trong định dạng chuẩn; phải giữ nguyên salt khi xác minh hash đã tồn tại.
5. **Không lấy từ thông tin người dùng:** tránh dùng tên đăng nhập, email, thời gian hiện tại, ID tuần tự hoặc một chuỗi cố định làm salt.

### 4.1. Tính ngẫu nhiên giúp chống va chạm salt

Với `b` bit salt ngẫu nhiên được lấy đều và độc lập, số giá trị salt có thể có là `2^b`. Với `n` lần tạo salt, khi xác suất trùng còn nhỏ, xác suất có ít nhất một cặp trùng xấp xỉ:

```text
P(salt_collision) ≈ n × (n - 1) / (2 × 2^b)
```

Ví dụ giả định tạo một tỷ salt độc lập 128 bit, xác suất có cặp salt trùng vào khoảng `1,5 × 10^-21`. Vì vậy, salt ngẫu nhiên 128 bit thường đủ thực tế để tránh trùng ngay cả ở quy mô lớn; mỗi giá trị vẫn **không cần được giữ bí mật**.

**Đừng nhầm:** 128 bit ngẫu nhiên của salt **không cộng thêm 128 bit entropy bí mật cho mật khẩu**. Khi hash bị lộ, salt cũng được biết. Nếu người dùng chọn PIN sáu chữ số ngẫu nhiên đều, entropy của **PIN** vẫn khoảng `log2(10^6) ≈ 19,93 bit`.

### 4.2. Vì sao không dùng email, user ID hoặc timestamp?

Một ID có thể khác nhau giữa người dùng, nhưng thường đoán được, dễ trùng trong một số ngữ cảnh, tồn tại quá lâu và không tự động thay đổi khi rehash. Một timestamp có độ phân giải thấp còn có thể bị chia sẻ giữa nhiều bản ghi. Giá trị định danh công khai **không đáp ứng đầy đủ mục tiêu của salt ngẫu nhiên riêng cho từng lần hash**.

Nếu muốn lưu định danh tài khoản, hãy lưu nó riêng với mục đích định danh. Salt nên do thư viện password hashing tự sinh; không cần tự “sáng tạo” salt từ dữ liệu kinh doanh.

## 5. Phân biệt salt công khai với pepper bí mật

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Có cần giữ bí mật? | **Không** | **Có** |
| Phạm vi điển hình | Ngẫu nhiên riêng cho mỗi hash | Bí mật được quản lý theo hệ thống/phiên bản khóa |
| Lưu ở đâu? | Cùng chuỗi hash, thường trong DB | Kho bí mật, HSM hoặc môi trường quản lý khóa **tách khỏi DB** |
| Mục tiêu | Tách các hash, hạn chế bảng tính sẵn/tái sử dụng phép tính | Thêm trở ngại khi DB hash lộ nhưng kho pepper vẫn an toàn |
| Khi đổi mật khẩu/rehash | Sinh salt mới | Xử lý theo phiên bản pepper/chính sách luân chuyển |
| Nếu bị biết | Không làm salt “mất tác dụng”; bảo vệ còn phụ thuộc mật khẩu và KDF | Mất lớp bí mật bổ sung, cần đánh giá luân chuyển/ứng phó |
| Có bắt buộc cho mọi hệ thống? | **Có salt đúng** là nền tảng cho password hashing hiện đại | Tùy kiến trúc và khả năng quản lý bí mật |

Pepper **không thay thế salt**. Dùng một pepper bí mật chung mà bỏ salt riêng vẫn cho phép các tài khoản cùng mật khẩu tạo cùng giá trị kiểm chứng trong một số thiết kế, và làm phức tạp việc xử lý khóa.

Pepper cũng không nên được ghép tùy ý theo mẹo như nối chuỗi rồi tự hash SHA-256. Nếu triển khai lớp pepper, dùng sơ đồ đã phân tích, ví dụ một bước HMAC với khóa bí mật được quản lý riêng theo hướng dẫn của thư viện hoặc tiêu chuẩn áp dụng, và hoạch định luân chuyển, mất khóa, rollback, khôi phục tài khoản. Pepper bị mất có thể khiến hash không thể xác minh; pepper bị lộ cần được xử lý như sự cố khóa.

**Tình huống:** Kẻ tấn công đánh cắp bản sao cơ sở dữ liệu chứa hash Argon2id và salt. Đây vẫn là sự cố nghiêm trọng vì có dữ liệu để thử mật khẩu ngoại tuyến. Nếu hệ thống còn có pepper an toàn nằm ngoài DB, lớp đó *có thể* tăng chi phí tấn công khi pepper chưa bị lấy được. Nhưng chỉ có salt thì kẻ tấn công đã biết nó ngay từ bản ghi; điều đó đúng với mô hình thiết kế, không phải “salt bị lộ bí mật”.

## 6. Thực hành Argon2id: salt tự động sinh và nằm trong chuỗi hash

Ví dụ Python dùng **`argon2-cffi`** để minh họa quy trình. Đây là phần lõi tạo hash và verify, **chưa** bao gồm toàn bộ API đăng nhập production.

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

# Tham số dùng để minh họa; phải benchmark trên môi trường triển khai.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_for_storage(password: str) -> str:
    # hash() tự tạo salt ngẫu nhiên mới cho mỗi lần gọi.
    # Chuỗi trả về đã chứa salt, thuật toán và tham số.
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        # verify() đọc salt và cost từ stored_hash.
        return bool(hasher.verify(stored_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def upgrade_after_successful_login(password: str, stored_hash: str):
    if not verify_password(password, stored_hash):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # Đây là hash mới, có salt mới.
        return True, hasher.hash(password)
    return True, None
```

Trong luồng thật, sau khi xác minh thành công và được yêu cầu nâng cấp, cần lưu hash mới bằng **cập nhật có điều kiện** (so với hash đang lưu) để không ghi đè một thay đổi mật khẩu đồng thời. Thao tác xác minh cần giới hạn tần suất, tải CPU/RAM và kiểm tra chính sách tài khoản. Không ghi mật khẩu, hash đầy đủ hoặc token vào log.

### 6.1. Thử nghiệm quan trọng: cùng mật khẩu, hai salt

```python
password = "mat-khau-vi-du-khong-dung-that"

hash_a = hash_for_storage(password)
hash_b = hash_for_storage(password)

assert hash_a != hash_b
assert verify_password(password, hash_a)
assert verify_password(password, hash_b)
assert not verify_password("mat-khau-sai", hash_a)
```

Vì thư viện sinh salt ngẫu nhiên cho mỗi lần gọi, hai hash thường khác nhau nhưng cả hai vẫn xác minh thành công với cùng mật khẩu. Đây là cách kiểm tra đúng tác dụng của salt; **không cần in hai hash ra console hoặc log**.

Lưu ý xác suất va chạm ngẫu nhiên không đúng bằng 0; test không nên được diễn giải như một chứng minh toán học tuyệt đối. Trong điều kiện tạo salt an toàn, xác suất trùng ở hai lần gọi là cực nhỏ.

### 6.2. Tại sao không tự truyền salt cố định?

Đoạn mã giả sau là **phản ví dụ**:

```text
GLOBAL_SALT = "myapp-salt-2026"  # SAI: cố định cho mọi tài khoản

function register(password):
    return PasswordKDF(password, GLOBAL_SALT, cost)
```

Khi tất cả tài khoản dùng một salt, nhiều mật khẩu giống nhau sẽ cho kết quả giống nhau và kết quả tính thử có thể được dùng chung. Đổi chuỗi cố định từ `"myapp-salt-2026"` thành một chuỗi “khó đoán hơn” vẫn không khắc phục vấn đề **salt bị chia sẻ**. Cần sinh salt ngẫu nhiên mới cho mỗi bản hash.

Tương tự, không biến mã hóa salt bằng Base64/hex thành một “cơ chế che giấu”: Base64 và hex chỉ là **mã hóa biểu diễn**, không phải bảo mật hay mã hóa có khóa.

## 7. Khi cơ sở dữ liệu hash bị lộ: điều gì bị lộ và điều gì không?

Giả sử bảng `users` chứa `user_id` và `password_hash` với chuỗi Argon2id có salt. Nếu bảng bị sao chép, kẻ tấn công có thể thấy:

- Định dạng thuật toán và có thể xác định một phần lịch sử nâng cấp hash của tài khoản.
- Salt, tham số chi phí và kết quả hash của từng bản ghi.
- Có đủ dữ liệu để thử mật khẩu ứng viên ngoại tuyến đối với những bản hash đã có, nếu không có lớp bí mật khác như pepper được quản lý tách biệt.

Nhưng kẻ tấn công **không nhận được mật khẩu rõ từ phép giải mã hash**, bởi password hashing không phải dạng mã hóa có thể đảo bằng khóa. Họ phải thử các ứng viên, ưu tiên mật khẩu phổ biến/bị lộ trong tập dữ liệu khác, và tính KDF theo salt/cost của bản ghi.

### Tác động của các biện pháp

| Thành phần bảo vệ | Khi DB hash bị lộ |
| --- | --- |
| Salt ngẫu nhiên riêng | Ngăn dùng chung kết quả hash giữa các salt và làm kém hữu ích các bảng tính sẵn |
| Argon2id hoặc KDF chuyên dụng phù hợp | Khiến mỗi lần thử tốn CPU, bộ nhớ và/hoặc nhiều phép tính |
| Mật khẩu đủ khó đoán và duy nhất | Giảm khả năng ứng viên đầu tiên của kẻ tấn công trùng mật khẩu thật |
| Pepper giữ ở hệ thống quản lý bí mật riêng | Có thể thêm rào cản nếu kẻ tấn công không lấy được pepper |
| Rate limiting trên API | Chủ yếu giảm đoán **trực tuyến**, **không** giới hạn vòng thử trên bản hash đã bị sao chép |
| MFA/passkeys | Giảm rủi ro đăng nhập bằng mật khẩu đã biết, tùy mô hình xác thực |

**Vì vậy, “salt công khai” không đồng nghĩa “hash có thể công khai vô hại”.** Salt được thiết kế để công khai về mặt mật mã, còn bảng hash vẫn phải được bảo vệ bằng phân quyền, hạn chế xuất dữ liệu, bảo vệ bản sao lưu, phát hiện truy cập bất thường và quy trình ứng phó sự cố.

Nếu chỉ có **salt** bị nhìn thấy mà không có hash hoặc dữ liệu bí mật khác, bản thân salt thường không cho phép xác minh hoặc đoán mật khẩu. Ngược lại, khi **salt và hash cùng bị lộ**, phải coi đó là sự cố rò rỉ thông tin xác thực, đánh giá mức độ ảnh hưởng và hành động theo kế hoạch bảo mật.

## 8. Thiết kế lưu trữ và nâng cấp hash có salt

### 8.1. Cấu trúc lưu trữ

Ví dụ bảng tài khoản tối thiểu:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

Một chuỗi PHC đầy đủ thường chứa **thuật toán, phiên bản, cost, salt và hash**, nên trong trường hợp này không bắt buộc có cột `salt` riêng. Với thư viện lưu theo định dạng khác, phải bảo đảm cách lưu giữ đủ dữ liệu cần thiết cho việc xác minh và nâng cấp phiên bản. Không lưu `password_plaintext`, không giữ mật khẩu đã giải mã để “phục vụ reset”.

### 8.2. Đăng ký, đổi mật khẩu, đặt lại mật khẩu và rehash

| Sự kiện | Cách xử lý salt |
| --- | --- |
| Đăng ký mới | KDF tạo **salt mới**, lưu cùng hash và tham số |
| Xác minh đăng nhập | Dùng **đúng salt đã lưu**, không sinh salt mới để so khớp |
| Người dùng đổi mật khẩu | Hash mật khẩu mới bằng **salt mới** |
| Đặt lại mật khẩu | Sau xác minh luồng reset, hash mật khẩu mới bằng **salt mới** |
| Nâng cost sau đăng nhập thành công | Tạo hash mới từ mật khẩu vừa được xác minh và **salt mới**, lưu cập nhật có điều kiện |
| Kiểm tra hash cũ sau deploy phiên bản mới | Dùng thuật toán, tham số và salt ghi trong hash cũ; không tự diễn giải theo cost mặc định hiện tại |

Đặc biệt, **không thể lấy hash bcrypt cũ và chuyển trực tiếp thành hash Argon2id của mật khẩu gốc** khi không biết mật khẩu đó. Cần xác minh khi người dùng đăng nhập, rồi hash chính mật khẩu vừa cung cấp bằng Argon2id và salt mới; nếu người dùng không đăng nhập được, sử dụng quy trình đặt lại mật khẩu an toàn.

**Giới hạn triển khai:** Không tin tưởng mù quáng vào định dạng/chi phí lấy từ một bản ghi không hợp lệ hoặc bị sửa đổi. Các chuỗi hash hỏng hoặc không được hỗ trợ cần bị từ chối an toàn. Cấu hình và parser nên tránh cho phép giá trị cost bất thường gây cạn tài nguyên khi xử lý. Các chi tiết này phụ thuộc thư viện và cần kiểm thử riêng.

## 9. Những nhầm lẫn về salt công khai

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Salt bị lộ thì toàn bộ bảo vệ mất tác dụng.” | Salt vốn được thiết kế công khai. Nó vẫn ngăn tái sử dụng kết quả tiền tính giữa các salt khác nhau. |
| “Salt cần được mã hóa trước khi lưu DB.” | Không cần để đạt mục đích của salt; mã hóa salt không thay thế salt ngẫu nhiên và KDF đúng. |
| “Salt 128 bit cộng thêm 128 bit sức mạnh cho mật khẩu.” | Không; salt công khai không làm tăng entropy bí mật của mật khẩu. |
| “Dùng một salt dài cố định cho ứng dụng là đủ.” | Không; mỗi bản hash cần salt riêng. |
| “User ID là duy nhất nên thay được salt.” | Không nên; salt chuẩn nên ngẫu nhiên, sinh mới cho mỗi lần tạo hash. |
| “Dùng salt rồi có thể hash bằng SHA-256 trực tiếp.” | Không; SHA-256 vẫn quá nhanh để lưu mật khẩu, kể cả có salt. |
| “Salt chống được brute force trên API.” | Salt chủ yếu hỗ trợ bảo vệ khi hash bị lộ; API vẫn cần kiểm soát thử đoán, MFA và quản lý phiên. |
| “Có salt rồi thì không cần benchmark Argon2id.” | Không; salt không làm KDF tự nhiên đủ tốn tài nguyên, cost vẫn phải được chọn phù hợp. |
| “Muốn xác minh đăng nhập thì tạo salt mới.” | Sai; phải dùng salt đã lưu để kiểm tra hash cũ. Salt mới dành cho lần **tạo hash mới**. |
| “Salt và pepper khác tên nhưng cùng một khái niệm.” | Salt công khai, riêng từng bản hash; pepper bí mật và cần quy trình quản lý khóa riêng. |

## 10. Bài tập thực hành có hướng dẫn

### Bài 1 — Hai người dùng cùng mật khẩu

**Đề:** A và B đều chọn mật khẩu `MộtVíDụ!`. Hệ thống dùng cùng phiên bản Argon2id và cùng cost, nhưng tạo `S_A` và `S_B` ngẫu nhiên riêng. Dự đoán hai hash có bằng nhau không; cần dùng salt nào để xác minh A?

**Gợi ý đáp án:** Hai hash gần như chắc chắn khác nhau nếu hai salt khác nhau. Để xác minh A phải dùng `S_A` được lưu trong hash của A; không dùng salt của B và không tạo salt mới khi so khớp.

### Bài 2 — Salt bị đọc cùng hash

**Đề:** Một quản trị viên phát hiện bản sao bảng `users` (gồm các chuỗi PHC) bị tải xuống trái phép. Vì salt nằm trong chuỗi nên có phải đã “mất khóa salt” không?

**Gợi ý đáp án:** Salt không phải khóa bí mật; không có thao tác “thu hồi khóa salt” theo nghĩa pepper. Tuy nhiên hash đã lộ và có thể bị tấn công ngoại tuyến. Phải kích hoạt quy trình xử lý sự cố, xác định tài khoản và các hash/cost chịu ảnh hưởng, xem xét đặt lại mật khẩu hoặc các biện pháp bảo vệ khác, giám sát lạm dụng và xử lý nguyên nhân lộ dữ liệu.

### Bài 3 — Tự chọn salt bằng timestamp

**Đề:** Đề xuất dùng `salt = user.created_at` vì giá trị đó “khác nhau theo người dùng” và được lưu sẵn. Đánh giá đề xuất.

**Gợi ý đáp án:** Timestamp có thể trùng nhau, dự đoán được và không tự đổi khi người dùng cập nhật hash. Nó không tương đương một salt ngẫu nhiên mới cho mỗi lần hash. Hãy dùng CSPRNG hoặc API `hash` của thư viện để tạo salt riêng.

### Bài 4 — Nâng cấp từ bcrypt sang Argon2id

**Đề:** Ứng dụng lưu bcrypt có salt đúng, nay chuyển sang Argon2id. Có nên giữ nguyên salt bcrypt khi tạo Argon2id mới?

**Gợi ý đáp án:** Khi mật khẩu đã xác minh thành công, nên để thư viện Argon2id **sinh salt mới** theo định dạng và yêu cầu riêng của nó; lưu nguyên chuỗi hash mới. Giữ đường xác minh bcrypt cho các hash chưa chuyển trong giai đoạn di trú. Không có phép chuyển đổi an toàn hàng loạt từ hash bcrypt sang hash Argon2id của mật khẩu gốc khi không biết mật khẩu.

### Bài 5 — Vì sao salt không thay thế cost?

**Đề:** Hệ thống sử dụng salt ngẫu nhiên 128 bit nhưng hash bằng `SHA256(password || salt)`. Có thể coi an toàn trước GPU vì đã có salt?

**Gợi ý đáp án:** Không. Salt ngăn chia sẻ kết quả tiền tính giữa các salt, nhưng mỗi lần thử SHA-256 vẫn rất nhanh trên phần cứng mạnh. Cần KDF chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2-HMAC theo ràng buộc kỹ thuật, cost được benchmark và mật khẩu khó đoán.

## 11. Checklist triển khai và tự đánh giá

- [ ] Salt được tạo bằng CSPRNG, riêng cho mỗi bản hash, thường dài khoảng 16 byte nếu cấu hình được.
- [ ] Salt được lưu đủ để xác minh hash, tốt nhất trong định dạng chuỗi hash chuẩn của thư viện.
- [ ] Không dùng salt cố định toàn hệ thống, email, ID tuần tự hoặc timestamp làm salt.
- [ ] Lúc xác minh lấy salt cũ từ bản hash; chỉ lúc tạo hash mới mới sinh salt mới.
- [ ] Không nhầm salt với pepper hoặc coi số bit của salt là entropy bí mật của mật khẩu.
- [ ] Dùng KDF chuyên dụng và tham số cost phù hợp; không thay bằng SHA-256 trực tiếp có salt.
- [ ] Hash, salt và tham số được xử lý theo định dạng có phiên bản, hỗ trợ xác minh và nâng cấp hash cũ.
- [ ] Bảo vệ bảng hash và backup khỏi truy cập trái phép; không ghi mật khẩu hoặc hash đầy đủ vào log.
- [ ] API đăng nhập có giới hạn thử, kiểm soát tải KDF, MFA khi thích hợp và quản lý phiên an toàn.
- [ ] Đã kiểm thử cùng mật khẩu sinh hai hash khác nhau, verify vẫn đúng, mật khẩu sai bị từ chối và rehash có salt mới.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao salt **công khai nhưng vẫn hữu ích**, phân biệt nó với pepper, chứng minh tác dụng chống hash trùng và tiền tính, thực hành hash/verify đúng với Argon2id, và đánh giá được những giới hạn của salt khi mật khẩu yếu hoặc cơ sở dữ liệu hash bị lộ.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): cách sử dụng salt, pepper, lựa chọn KDF và nâng cấp hash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): cấu trúc Argon2, salt, tham số và định dạng liên quan.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn xác thực, xử lý mật khẩu và cơ chế lưu bí mật xác thực.
- Tài liệu **đúng phiên bản** của thư viện KDF đang sử dụng: kiểm tra hành vi tự sinh salt, hỗ trợ định dạng hash, giới hạn tham số và cơ chế xác minh legacy.
