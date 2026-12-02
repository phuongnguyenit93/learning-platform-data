# Tạo salt mới khi đăng ký tài khoản

## 1. Vì sao mỗi lần tạo password hash cần một salt mới?

Giả sử An và Bình cùng chọn mật khẩu `mot-mat-khau-pho-bien`. Nếu ứng dụng lưu `SHA256(password)`, hai bản ghi sẽ có cùng hash; khi database bị lộ, kẻ tấn công có thể nhận ra mật khẩu trùng nhau và thử rất nhiều ứng viên bằng phần cứng riêng. Ngay cả khi thêm một salt cố định cho toàn dịch vụ, việc dùng lại salt vẫn cho phép các bản ghi giống mật khẩu tạo ra cùng kết quả.

**Salt** là một chuỗi byte được tạo ngẫu nhiên, độc lập cho **mỗi lần tạo password hash**. Một thuật toán password hashing chuẩn dùng salt cùng mật khẩu và tham số chi phí để tính giá trị xác minh. Hai lần tạo hash cho cùng một mật khẩu, nhưng với salt khác nhau, thông thường cho hai verifier khác nhau.

Trong chương **Đăng ký tài khoản** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, thao tác **“Tạo salt mới”** là một bước nhỏ nhưng bắt buộc của thiết kế lưu mật khẩu an toàn. Bài học tập trung vào việc sinh salt đúng lúc, đúng nguồn ngẫu nhiên, sử dụng API thư viện có trách nhiệm, lưu metadata và xác minh/nâng cấp hash mà không làm mất khả năng đăng nhập.

Sau bài này, bạn cần:

1. Phân biệt salt với **work factor** và **pepper**.
2. Biết vì sao phải dùng **CSPRNG** và vì sao **16 byte salt ngẫu nhiên** là mức thực hành phổ biến.
3. Hiểu khi nào sinh salt mới: **đăng ký, đổi/reset mật khẩu và rehash**, nhưng **không** ở mỗi lần verify.
4. Sử dụng Argon2id hoặc bcrypt qua API tự quản lý salt; biết cách sinh salt khi tự lưu verifier scrypt/PBKDF2.
5. Nhận diện lỗi dùng lại salt, salt dự đoán được, ghi đè metadata và xử lý song song trong đăng ký tài khoản.

**Điều cần nhớ ngay:** salt được phép công khai. Nó không phải mật khẩu bí mật và không thay thế thuật toán có chi phí tính toán phù hợp như **Argon2id, scrypt, bcrypt hoặc PBKDF2**.

## 2. Salt thay đổi điều gì trước nguy cơ lộ database?

Khi kẻ tấn công lấy được bảng tài khoản, họ thường thấy:

```text
user_id | algorithm | salt | cost | password_verifier
--------+-----------+------+-------+------------------
...     | Argon2id  | ...  | ...   | ...
...     | Argon2id  | ...  | ...   | ...
```

Salt và work factor **không cần được giữ bí mật**. Kẻ tấn công có thể lấy salt của tài khoản mục tiêu, chọn một mật khẩu ứng viên, chạy đúng KDF với salt/chi phí đã lưu rồi so kết quả. Salt không tự khiến phép thử đó chậm đi.

Salt có hai lợi ích quan trọng:

- **Phân tách các bản ghi:** nếu hai người cùng chọn một mật khẩu, mỗi người có salt riêng thì verifier thường khác nhau. Kẻ tấn công không dễ nhận biết các mật khẩu trùng chỉ qua việc so hai chuỗi hash.
- **Hạn chế tái sử dụng công việc tính sẵn:** một bảng kết quả hash tính trước cho salt A không thể dùng trực tiếp với salt B. Kẻ tấn công phải tính cho salt của mục tiêu, thay vì áp dụng một bảng chung cho mọi tài khoản.

Salt **không** ngăn kẻ tấn công thử ứng viên với salt đã biết, **không** tự bổ sung entropy cho mật khẩu do người dùng chọn, và **không** làm `SHA256(salt || password)` trở thành phương án lưu mật khẩu thích hợp.

### Minh họa hai lần tạo hash

```text
Lần đăng ký của An:
  salt_A = random_16_bytes()
  hash_A = Argon2id(password, salt_A, cost)

Lần đăng ký của Bình:
  salt_B = random_16_bytes()
  hash_B = Argon2id(password, salt_B, cost)

Với xác suất cực cao:
  salt_A != salt_B
  hash_A != hash_B

Nhưng cả hai vẫn xác minh được chính password ban đầu
  nếu dùng salt và cost đã lưu của từng bản ghi.
```

Không cần kiểm tra mọi salt mới có khác tất cả salt từng dùng trên toàn hệ thống hay không nếu dùng CSPRNG với đủ độ dài; xác suất trùng ngẫu nhiên là cực nhỏ. Điều quan trọng là **sinh độc lập bằng nguồn ngẫu nhiên phù hợp**, không tự xây bộ đếm hay tạo salt từ thông tin tài khoản.

## 3. Sinh salt bằng CSPRNG, không suy ra từ người dùng

### 3.1. CSPRNG là gì?

**CSPRNG** (*cryptographically secure pseudorandom number generator*) là bộ sinh số giả ngẫu nhiên có tính chất phù hợp cho ứng dụng mật mã. Hệ điều hành và thư viện mật mã cung cấp nguồn ngẫu nhiên an toàn cho việc tạo salt, token và khóa; không nên tự viết bộ sinh số giả ngẫu nhiên cho mục đích này.

Trong Python, `secrets.token_bytes(16)` tạo 16 byte từ nguồn ngẫu nhiên dùng cho mục đích bảo mật:

```python
import secrets

salt = secrets.token_bytes(16)
assert isinstance(salt, bytes)
assert len(salt) == 16
```

**16 byte = 128 bit**, có không gian giá trị đủ lớn để việc trùng salt do ngẫu nhiên trở nên cực kỳ khó xảy ra trong các hệ thống thông thường. Một số thư viện dùng salt 16 byte theo định dạng thuật toán; hãy ưu tiên API và khuyến nghị của thư viện đang dùng. Salt dài hơn không mặc nhiên tăng đáng kể khả năng chống đoán mật khẩu nếu công thức hash vẫn quá nhanh.

### 3.2. Những nguồn không nên dùng thay CSPRNG

| Cách sinh salt | Vấn đề |
| --- | --- |
| `salt = email` hoặc `salt = username` | Dễ đoán, có thể thay đổi; không phải chuỗi ngẫu nhiên riêng cho lần tạo hash |
| `salt = user_id` | Có cấu trúc, dễ dự đoán; không phải đầu ra của CSPRNG |
| `salt = timestamp` | Không bảo đảm khác biệt khi đăng ký đồng thời; dễ dự đoán |
| `salt = random.randint(...)` | API random thông thường không dành cho ứng dụng mật mã |
| `salt = "my-app-salt"` | Salt cố định, khiến mọi tài khoản dùng chung |
| `salt = SHA256(email)` | Trông như hash ngẫu nhiên nhưng vẫn quyết định từ thông tin công khai |
| Dùng salt từ tài khoản trước cho tài khoản mới | Tái sử dụng một kết quả chỉ vì tiện, bỏ lợi ích phân tách |

Salt **không cần không thể đoán trước để giữ bí mật**, nhưng tính ngẫu nhiên độc lập và không trùng trên thực tế là cần thiết để tránh các mẫu lặp và việc dùng lại công việc tính trước. CSPRNG là giải pháp đơn giản, đúng chuẩn hơn các công thức suy từ tên/email.

### 3.3. Phân biệt salt và pepper

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Có cần giữ bí mật? | Không | **Có** |
| Có riêng cho từng password hash? | **Có** | Thường dùng chung trong một phạm vi và quản lý theo phiên bản khóa |
| Thường lưu ở đâu? | Cùng bản ghi hash/chuỗi PHC | Ngoài database trong secret manager/KMS/HSM |
| Vai trò chính | Tránh hash trùng và bảng tính sẵn dùng chung | Thêm rào cản khi chỉ database bị lộ mà secret chưa bị lộ |
| Phải thay khi đăng ký/hash lại? | **Sinh mới** | Không tự tạo pepper mới cho mỗi tài khoản nếu thiết kế không yêu cầu |

Nếu một hệ thống gọi một chuỗi bí mật duy nhất là `SALT` nhưng lại hardcode trong source code, đó không phải salt riêng theo thực hành password hashing. Nếu có pepper, vẫn cần **salt ngẫu nhiên riêng** và work factor phù hợp.

## 4. Thời điểm sinh salt trong vòng đời tài khoản

Đây là điểm dễ nhầm lẫn nhất: **salt mới cho mỗi lần tạo hash**, không phải **salt mới cho mỗi lần kiểm tra mật khẩu**.

| Sự kiện | Có tạo password hash mới? | Có cần salt mới? |
| --- | --- | --- |
| Người dùng đăng ký bằng mật khẩu lần đầu | Có | **Có** |
| Người dùng nhập mật khẩu để đăng nhập | Không, chỉ verify | **Không**; dùng salt của hash đã lưu |
| Đăng nhập sai | Không | **Không**; không sửa hash hoặc salt |
| Đăng nhập đúng nhưng cost đã cũ và cần rehash | Có, sau verify thành công | **Có** |
| Đổi mật khẩu | Có | **Có** |
| Đặt lại mật khẩu qua luồng khôi phục hợp lệ | Có | **Có** |
| Chuyển bcrypt/PBKDF2 cũ sang Argon2id sau verify | Có | **Có** |
| Người dùng đổi địa chỉ email hoặc tên hiển thị | Không | **Không** |

Một sơ đồ:

```mermaid
flowchart TD
    A["Đăng ký: nhận mật khẩu mới qua HTTPS"] --> B["Kiểm tra chính sách mật khẩu"]
    B --> C["Gọi API password hashing"]
    C --> D["Salt CSPRNG mới cho lần tạo hash"]
    D --> E["Hash bằng Argon2id với cost hiện hành"]
    E --> F[("Lưu hash, salt/metadata, thông tin tài khoản")]
    G["Đăng nhập: nhập mật khẩu ứng viên"] --> H["Đọc hash đã lưu"]
    F --> H
    H --> I["Verify bằng salt/cost của hash cũ"]
    I --> J{"Mật khẩu đúng?"}
    J -->|Sai| K["Từ chối, rate limit"]
    J -->|Đúng| L{"Hash cần nâng cấp?"}
    L -->|Có| M["Tạo hash mới và salt mới, cập nhật có điều kiện"]
    L -->|Không| N["Tiếp tục MFA và chính sách phiên"]
    M --> N
```

**Sai lầm thường gặp:** đăng nhập lấy mật khẩu ứng viên, gọi hàm tạo hash mới với salt mới, sau đó so toàn bộ chuỗi với hash trong database. Hai hash thường khác nhau dù mật khẩu đúng. Phải dùng **API verify** hoặc dẫn xuất lại bằng **salt và tham số lưu từ trước**, không tự sinh salt tại bước so sánh.

## 5. Cách chuẩn nhất: để thư viện Argon2id quản lý salt

Với **Argon2id**, thư viện password hashing được duy trì có thể tự tạo salt bằng nguồn phù hợp và lưu nó trong chuỗi hash theo định dạng được hỗ trợ. Ứng dụng thường **không phải tự sinh salt hoặc tạo thêm cột salt**.

Ví dụ Python dùng `argon2-cffi`:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Tham số để minh họa; cần benchmark trên môi trường sản xuất.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: tổng ~64 MiB cho mỗi lần hash
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_on_registration(new_password: str) -> str:
    # Ứng dụng phải kiểm tra password policy trước khi gọi.
    # Mỗi lần gọi hash() tạo salt mới; chỉ lưu chuỗi trả về.
    return hasher.hash(new_password)


def verify_login(stored_hash: str, candidate_password: str) -> bool:
    try:
        # Đọc salt và tham số lịch sử từ stored_hash.
        # KHÔNG gọi hash() để tạo salt mới rồi so chuỗi hash.
        return hasher.verify(stored_hash, candidate_password)
    except (InvalidHashError, VerificationError):
        return False
```

Minh họa:

```python
password = "Mot-Passphrase-Du-Dai-Va-Rieng!"
hash_a = hash_on_registration(password)
hash_b = hash_on_registration(password)

assert hash_a != hash_b  # Hai lần tạo thường có salt khác.
assert verify_login(hash_a, password)
assert verify_login(hash_b, password)
assert not verify_login(hash_a, "mat-khau-khong-dung")
```

Chuỗi Argon2id có thể có dạng khái niệm:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
```

Đây là **mẫu cấu trúc**, không phải hash hợp lệ để kiểm tra. Giá trị salt đã nằm trong chuỗi hash (cùng phiên bản, `m`, `t`, `p` và kết quả). Không cần tách phần salt bằng cách tự phân tích chuỗi nếu API của thư viện đã xử lý.

### Những việc không nên làm với thư viện

- Không truyền salt cố định hoặc lấy từ biến môi trường chung cho mọi lời gọi `hash()`.
- Không tự cắt, chuyển chữ thường hoặc `strip()` mật khẩu trước khi tạo/verify nếu chính sách không có quy tắc tương thích rõ ràng.
- Không tự tính SHA-256 rồi đưa vào Argon2id vì nghĩ điều đó làm salt mạnh hơn.
- Không lưu `password` gốc, hash trung gian hoặc secret pepper vào log/analytics.
- Không coi một cấu hình `m/t/p` nêu trong ví dụ là chuẩn cho mọi môi trường. Phải kiểm tra khuyến nghị bảo mật đang duy trì và benchmark CPU/RAM khi nhiều lượt đăng nhập đồng thời.

## 6. bcrypt cũng sinh salt mới cho từng hash

bcrypt thường lưu phiên bản, cost, salt và verifier trong một chuỗi có cấu trúc riêng. Với thư viện Python `bcrypt`, gọi `gensalt()` **cho mỗi lần tạo hash mới**:

```python
import bcrypt


def new_bcrypt_hash(password: str, rounds: int = 12) -> str:
    raw = password.encode("utf-8")
    # Nhiều triển khai bcrypt giới hạn 72 byte; cần kiểm tra phiên bản.
    # Với hệ thống đăng ký mới, không âm thầm cắt input vượt giới hạn.
    if len(raw) > 72:
        raise ValueError("Mật khẩu vượt giới hạn byte của bcrypt đang dùng")

    fresh_salt_and_cost = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(raw, fresh_salt_and_cost).decode("ascii")


def check_bcrypt_password(stored: str, candidate: str) -> bool:
    try:
        raw = candidate.encode("utf-8")
        if len(raw) > 72:
            return False  # Phù hợp chính sách đăng ký mới của ví dụ.
        return bcrypt.checkpw(raw, stored.encode("ascii"))
    except (ValueError, TypeError, UnicodeError):
        return False
```

**Cảnh báo tương thích:** nhiều triển khai bcrypt trước đây đã **âm thầm cắt đầu vào sau 72 byte**, trong khi các phiên bản mới có thể báo lỗi. Đường verify legacy không thể tùy ý áp dụng chính sách từ chối mới nếu điều đó khiến tài khoản cũ từng đăng nhập được bị khóa. Với passphrase Unicode dài, **Argon2id** thường là hướng thiết kế thuận lợi hơn; cần đánh giá và chuyển đổi có kế hoạch.

Chỉ gọi `gensalt()` khi **tạo hash mới**. Khi verify, `checkpw()` dùng salt/cost được lưu trong hash cũ; không gọi `gensalt()` rồi so hai giá trị toàn phần.

## 7. Khi dùng PBKDF2 hoặc scrypt: tự sinh salt ở tầng ứng dụng

Không phải mọi API KDF đều trả một chuỗi password hash hoàn chỉnh có salt và metadata. Ví dụ `hashlib.pbkdf2_hmac` và `hashlib.scrypt` nhận salt làm tham số; ứng dụng phải sinh salt, lưu nó cùng thuật toán/chi phí và xác minh bằng chính salt đã lưu.

### 7.1. Ví dụ với PBKDF2-HMAC-SHA256

```python
import hashlib
import hmac
import secrets

PBKDF2_ITERATIONS = 600_000  # Minh họa, cần kiểm tra hướng dẫn hiện hành.


def create_pbkdf2_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)  # MỚI cho mỗi lần tạo hash.
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
        dklen=32,
    )
    return {
        "algorithm": "pbkdf2_hmac_sha256",
        "iterations": PBKDF2_ITERATIONS,
        "salt_hex": salt.hex(),
        "hash_hex": digest.hex(),
    }


def verify_pbkdf2_record(
    candidate: str, record: dict[str, object]
) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        # Trong sản xuất: giới hạn theo các cấu hình lịch sử được phép.
        if not (100_000 <= iterations <= 2_000_000):
            return False

        salt = bytes.fromhex(str(record["salt_hex"]))
        expected = bytes.fromhex(str(record["hash_hex"]))
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", candidate.encode("utf-8"),
            salt, iterations, dklen=32,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

Với định dạng này, salt có thể được lưu công khai ở `salt_hex`; người xác minh đọc nó, tính lại PBKDF2 bằng mật khẩu ứng viên và so verifier. Không sinh salt mới trong `verify_pbkdf2_record()`. Đoạn mã là ví dụ giáo dục; chưa bao gồm schema database, giới hạn chiều dài đầu vào, xử lý concurrency hay các thuật toán legacy khác.

### 7.2. Ví dụ với scrypt

```python
import hashlib
import secrets


def create_scrypt_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)
    n, r, p = 1 << 15, 8, 1  # Chỉ minh họa; cần benchmark.
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt, n=n, r=r, p=p, dklen=32,
        maxmem=128 * 1024 * 1024,
    )
    return {
        "algorithm": "scrypt",
        "n": n, "r": r, "p": p,
        "salt_hex": salt.hex(), "hash_hex": digest.hex(),
    }
```

Để verify scrypt, hệ thống đọc **`n, r, p` và salt lịch sử**, tính `hashlib.scrypt(candidate, salt=salt_cu, ...)` với đúng tham số rồi dùng `hmac.compare_digest()` để so kết quả. Không tin các tham số quá lớn từ request; cần giới hạn chi phí CPU/RAM khi đọc metadata và dùng bộ cấu hình được phép.

**Khác biệt:** PBKDF2 có chi phí chủ yếu tính theo số lần HMAC, còn scrypt/Argon2id tăng cả yêu cầu về bộ nhớ. Tất cả vẫn cần salt riêng, và không thuật toán nào tự thay thế MFA hay cơ chế bảo vệ đăng nhập trực tuyến.

## 8. Quy trình đăng ký tài khoản: salt nằm ở bước nào?

Password hashing nên nằm trong một quy trình đăng ký đầy đủ, không chỉ là một dòng gọi KDF.

```mermaid
flowchart TD
    A["POST /register qua TLS"] --> B["Kiểm tra payload, độ dài input, rate limit"]
    B --> C["Chuẩn hóa định danh theo chính sách tài khoản"]
    C --> D["Kiểm tra chính sách mật khẩu mới"]
    D --> E["Hash mật khẩu: sinh salt mới + KDF/cost hiện tại"]
    E --> F["Tạo bản ghi với password_hash và email chưa xác minh"]
    F --> G{"Unique constraint có cho phép tạo?"}
    G -->|Không| H["Phản hồi an toàn; không tiết lộ quá mức"]
    G -->|Có| I["Gửi yêu cầu xác minh email/token một lần"]
    I --> J["Chỉ kích hoạt quyền theo chính sách sau xác minh"]
```

### 8.1. Những bước nên diễn ra trước khi tạo salt/hash

1. **Kiểm tra kích thước request** và độ dài mật khẩu hợp lý để không cho bot cấp phát dữ liệu cực lớn trước KDF.
2. **Kiểm tra mật khẩu mới**: đủ dài, cho phép passphrase và trình quản lý mật khẩu, tránh mật khẩu thường gặp hoặc đã lộ. Không áp quy tắc làm giảm entropy như ép một chuỗi ký tự đặc biệt theo công thức đơn giản.
3. **Phân biệt cách chuẩn hóa định danh và mật khẩu**. Email có chính sách xử lý riêng; mật khẩu không nên tự động `trim()`, `lower()` hay xóa dấu. Nếu sản phẩm áp dụng Unicode normalization, quy tắc phải ổn định trong cả tạo và verify.
4. **Kiểm soát lạm dụng đăng ký** bằng rate limit và giới hạn số tác vụ KDF đồng thời; sinh hash tốn CPU/RAM có thể trở thành mục tiêu DoS.
5. **Gọi API password hashing một lần cho mật khẩu cần lưu**, để thư viện sinh salt mới hoặc ứng dụng sinh salt CSPRNG cho API có tham số salt rõ ràng.

### 8.2. Lưu bản ghi và xử lý đăng ký đồng thời

Database phải có ràng buộc duy nhất cho định danh đã chuẩn hóa theo quy tắc sản phẩm. Hai request đăng ký cùng email có thể đến cùng lúc; chỉ truy vấn «email đã tồn tại chưa?» ở tầng ứng dụng **không đủ tránh race condition**. Dùng unique constraint và xử lý lỗi tạo bản ghi phù hợp.

Nếu tạo hash trước khi insert và insert thất bại vì email đã tồn tại, salt vừa sinh và hash ứng viên **không cần được tái sử dụng** ở lần đăng ký sau. Hệ thống có thể bỏ kết quả không lưu; đăng ký thành công tiếp theo sẽ tạo hash/salt mới.

Một bản ghi có thể chứa:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `account_id` | ID nội bộ | Không dùng làm salt |
| `email_normalized` | Định danh đã chuẩn hóa theo chính sách | Unique constraint, không gắn cố định vào salt |
| `password_hash` | Chuỗi PHC Argon2id | Có salt và cost trong chuỗi, không cần cột salt bổ sung |
| `password_hash_created_at` | Thời điểm tạo hash | Hữu ích cho quản trị/rotation; **không** dùng làm salt |
| `email_verified` | `false` ban đầu | Điều khiển xác minh danh tính theo chính sách |
| `account_status` | Trạng thái kích hoạt | Không lưu mật khẩu rõ hay reversible encryption |

Nếu dùng scrypt/PBKDF2 với định dạng tự quản lý, có thể lưu salt, iterations/`N,r,p`, độ dài digest và tên thuật toán trong các cột riêng. Điều bắt buộc là **metadata và verifier nhất quán**, và không tin cấu hình do trình duyệt gửi tới.

### 8.3. Không tạo salt ở frontend

Ứng dụng nên sinh salt tại backend tin cậy hoặc để thư viện password hashing backend tự sinh. Không giao trách nhiệm sinh salt cho JavaScript trình duyệt rồi coi client là nguồn bảo đảm duy nhất. Việc tự hash mật khẩu ở frontend và gửi hash thay mật khẩu **không tự bảo vệ** đăng nhập: hash gửi đi có thể trở thành bí mật dùng lại để xác thực (*password-equivalent*) nếu giao thức không được thiết kế riêng.

Luồng đăng ký/đăng nhập vẫn cần **HTTPS/TLS**. Salt có thể công khai không có nghĩa mật khẩu được phép gửi qua kênh không mã hóa.

## 9. Xác minh, rehash và reset: khi nào thay salt?

### 9.1. Đăng nhập: dùng salt cũ

Khi người dùng đăng nhập, backend lấy password hash đã lưu. Đối với Argon2id/bcrypt, gọi API `verify()`/`checkpw()`. Với scrypt/PBKDF2, dẫn xuất lại từ mật khẩu ứng viên bằng **đúng salt và tham số của bản ghi**, rồi so bằng hàm phù hợp.

**Không đổi salt chỉ để kiểm tra.** Nếu thay salt mà không biết mật khẩu, hệ thống không thể tái tạo đúng verifier. Nếu thử salt mới mỗi lần đăng nhập, kết quả sẽ sai ngay cả với mật khẩu đúng.

### 9.2. Nâng cost và thay thuật toán: salt mới

Khi tài khoản dùng hash cũ, ví dụ bcrypt cost thấp hoặc Argon2id `m/t/p` chưa đạt cấu hình hiện tại:

1. Verify bằng **thuật toán, salt và cost lịch sử**.
2. Chỉ sau khi xác minh đúng, tạo password hash mới từ mật khẩu người dùng vừa nhập.
3. Thư viện sinh salt mới ngẫu nhiên, dùng work factor hiện tại.
4. Lưu hash mới bằng **cập nhật có điều kiện** (hash chưa bị thay từ lúc đọc) hoặc transaction phù hợp, để không ghi đè lần đổi mật khẩu đồng thời.
5. Theo dõi các tài khoản chưa được nâng cấp; với tài khoản không đăng nhập lâu, cân nhắc reset có xác minh nếu cần bỏ thuật toán cũ.

Ví dụ với `argon2-cffi`:

```python
def verify_and_upgrade(
    old_hash: str, candidate: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(old_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False, None

    if hasher.check_needs_rehash(old_hash):
        # Mỗi lời gọi hash() sinh một salt mới.
        return True, hasher.hash(candidate)
    return True, None
```

Ví dụ minh họa này dùng đối tượng `hasher` đã định nghĩa ở phần 5. Hash mới chỉ là **đề xuất cần lưu có điều kiện**, không trực tiếp thay đổi database và không cấp phiên. Luồng xác thực vẫn phải đáp ứng MFA và quản lý session.

### 9.3. Đổi/reset mật khẩu: luôn tạo hash mới

Khi người dùng chủ động đổi mật khẩu hoặc hoàn tất luồng reset đã xác thực, tạo password hash **mới với salt mới** dù người dùng chọn lại một chuỗi giống mật khẩu cũ. Không tái sử dụng salt từ bản ghi trước để “giữ ổn định hash”.

Reset cần token ngẫu nhiên một lần, thời hạn ngắn, gắn đúng tài khoản và bị vô hiệu khi sử dụng. Không gửi lại mật khẩu cũ: password hashing không phải mã hóa có thể giải mã.

Nếu mật khẩu cũ đã bị kẻ tấn công đoán hoặc lộ, chỉ tạo lại hash với salt mới **không làm mật khẩu đã lộ trở nên bí mật**. Cần yêu cầu đổi sang mật khẩu mới, đánh giá token/session, MFA và quy trình ứng phó sự cố.

## 10. Các lỗi phổ biến và cách phòng tránh

| Sai sót | Hệ quả | Phòng tránh |
| --- | --- | --- |
| Salt là một hằng số trong source hoặc config | Các tài khoản dùng cùng mật khẩu vẫn có thể cho hash giống nhau | CSPRNG riêng từng lần tạo hash |
| Sinh salt bằng email, username, ID hoặc timestamp | Không có tính ngẫu nhiên độc lập; dễ trùng/dự đoán | `secrets.token_bytes(16)` hoặc API thư viện |
| Gọi `hash()` hai lần rồi so hai chuỗi | Salt hai lần khác nhau, đăng nhập đúng có thể bị từ chối | Dùng `verify()` với hash lưu trữ |
| Sinh salt mới trong đường `verify` PBKDF2/scrypt | Không tái tạo được verifier của bản ghi | Đọc salt lịch sử từ DB |
| Dùng salt chung cho password reset và đăng ký | Làm mất tính độc lập giữa các lần tạo verifier | Reset/đổi/rehash luôn sinh salt mới |
| Salt ngẫu nhiên nhưng lưu mật khẩu bằng SHA-256 trực tiếp | Mỗi lần thử mật khẩu vẫn quá nhanh | Dùng password KDF có work factor |
| Giấu salt hoặc coi salt là pepper | Dễ thiết kế sai kho bí mật và khôi phục | Salt công khai; pepper riêng và có quản lý khóa |
| Không lưu cost/thuật toán cùng hash | Không biết dùng cấu hình lịch sử nào khi verify | Lưu metadata hoặc chuỗi định dạng chuẩn |
| Tự ghép chuỗi `password + salt` mà thiếu encoding rõ | Rủi ro nhập nhằng, lỗi Unicode và tương thích | API password hashing được duy trì |
| Để frontend gửi salt/cost tùy ý vào DB | Dữ liệu yếu hoặc cấu hình khó kiểm soát | Backend quyết định thuật toán, salt và cost |
| Quên giới hạn số lần tạo hash đồng thời | Request đăng ký hàng loạt có thể gây DoS | Rate limit, queue/concurrency và giám sát CPU/RAM |
| Ghi mật khẩu và verifier vào log | Rủi ro lộ bí mật và lộ dữ liệu tài khoản | Log sự kiện tối thiểu, không log dữ liệu nhạy cảm |

### Những hiểu nhầm cần tránh

- **“Salt dài hơn luôn làm hash mạnh hơn nhiều.”** Không đúng nếu password hashing vẫn quá nhanh hoặc mật khẩu vẫn yếu. Salt chủ yếu cần ngẫu nhiên và độc lập.
- **“Salt phải được giấu thì mới có ích.”** Không. Thiết kế phải an toàn khi salt có trong database.
- **“Mỗi lần đăng nhập phải tạo salt mới để bảo mật hơn.”** Không. Mỗi lần **tạo hash** mới cần salt mới; verify dùng salt đã lưu.
- **“Cùng mật khẩu thì phải có cùng hash để so sánh.”** Không. API verify dùng salt/cost lịch sử để kiểm tra ứng viên.
- **“Có salt rồi không cần work factor.”** Không. Argon2id/scrypt/bcrypt/PBKDF2 làm mỗi phép thử tốn tài nguyên theo cấu hình.
- **“Có MFA thì không cần hash mạnh.”** Không. MFA bảo vệ nhiều đường tấn công đăng nhập trực tuyến; password hash vẫn phải chống dò đoán ngoại tuyến khi database bị lộ.

## 11. Kiểm thử hành vi tạo salt mới

Các bài kiểm thử nên tập trung vào **hành vi quan sát được** thay vì cố đọc chuỗi salt bằng tay từ mọi định dạng hash.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| S-01 | Tạo hash hai lần cho cùng một mật khẩu | Hai verifier **thường khác nhau**; cả hai verify đúng |
| S-02 | Hai tài khoản đăng ký cùng mật khẩu | Hash độc lập, không dùng chung salt |
| S-03 | Xác minh mật khẩu đúng | Không tạo hash/salt mới trừ khi thực hiện rehash có chủ đích |
| S-04 | Xác minh mật khẩu sai | Không thay đổi password hash và salt trong DB |
| S-05 | Đổi mật khẩu hợp lệ | Hash mới với salt mới, mật khẩu cũ không còn hợp lệ |
| S-06 | Reset mật khẩu hợp lệ | Salt mới, token reset dùng một lần và bị vô hiệu sau hoàn tất |
| S-07 | Nâng Argon2id cost sau login thành công | Verify hash cũ, sau đó rehash với salt/cost hiện tại |
| S-08 | Hai request đổi mật khẩu và rehash đồng thời | Không để rehash cũ ghi đè mật khẩu mới |
| S-09 | Mật khẩu Unicode và dấu cách | Input được xử lý nhất quán, không cắt/trim bất ngờ |
| S-10 | Đăng ký hàng loạt | Rate limit, quota KDF và giới hạn tải vẫn có tác dụng |
| S-11 | Metadata salt/cost thiếu hoặc hỏng | Từ chối an toàn, không cấp phiên, ghi lỗi nội bộ phù hợp |
| S-12 | Mật khẩu quá dài đối với chính sách bcrypt mới | Phản hồi rõ ràng; không âm thầm cắt mà không thông báo |

### Ví dụ unit test ngắn

```python
def test_fresh_salt_for_new_hashes():
    password = "Passphrase-MinhHoa-Cho-KiemThu!"
    first = hash_on_registration(password)
    second = hash_on_registration(password)

    assert first != second
    assert verify_login(first, password)
    assert verify_login(second, password)
    assert not verify_login(first, "wrong-password")


def test_pbkdf2_fresh_salt():
    password = "Passphrase-Khac-Cho-KiemThu!"
    a = create_pbkdf2_record(password)
    b = create_pbkdf2_record(password)
    assert a["salt_hex"] != b["salt_hex"]
    assert verify_pbkdf2_record(password, a)
    assert verify_pbkdf2_record(password, b)
```

Các assertion hai salt khác nhau **có thể thất bại với xác suất lý thuyết cực nhỏ** do trùng ngẫu nhiên; trong kiểm thử thông thường với 128 bit ngẫu nhiên, đây là một cách phát hiện hữu ích lỗi vô tình dùng salt cố định. Không dùng việc test pass để kết luận CSPRNG của nền tảng chắc chắn an toàn; hãy dựa vào API mật mã đáng tin cậy.

## 12. Bài tập tình huống: sửa quy trình đăng ký lỗi

Một ứng dụng đang sử dụng đoạn pseudocode:

```python
# PHẢN VÍ DỤ: không dùng để lưu mật khẩu.
GLOBAL_SALT = "learning-platform-2026"

def register(email, password):
    salt = GLOBAL_SALT
    digest = sha256((salt + password).encode("utf-8")).hexdigest()
    save(email, digest, salt)

def login(email, password):
    stored_hash, old_salt = load(email)
    new_salt = random_string()
    candidate_hash = sha256((new_salt + password).encode("utf-8")).hexdigest()
    return candidate_hash == stored_hash
```

**Hãy phân tích:**

1. Vì sao `GLOBAL_SALT` không đáp ứng yêu cầu salt riêng cho từng password hash?
2. Tại sao `SHA256(salt || password)` vẫn là lựa chọn lưu mật khẩu yếu trước tấn công ngoại tuyến?
3. Ở hàm `login`, vì sao tạo `new_salt` khiến mật khẩu đúng cũng thường bị từ chối?
4. Nếu chuyển sang Argon2id, những bước nào cần thực hiện khi đăng ký và khi đăng nhập?
5. Hash legacy đã có thể chuyển toàn bộ sang Argon2id mà không biết mật khẩu người dùng không?
6. Nếu database bị lộ và mật khẩu bị đoán, việc thay salt đơn thuần có đủ ứng phó không?

**Đáp án định hướng:** dùng API tạo Argon2id hash với salt CSPRNG mới cho **mỗi lần tạo mật khẩu/hash mới**, lưu nguyên chuỗi; verify mật khẩu bằng hash lịch sử. Với hash cũ, cần bộ verify tương thích trong giai đoạn chuyển đổi, rồi rehash sau khi xác minh thành công hoặc yêu cầu reset hợp lệ. Một mật khẩu đã bị lộ phải được thay đổi; salt mới không làm kẻ tấn công quên mật khẩu.

### Câu hỏi tự kiểm tra

- Salt có cần bí mật không? Tại sao?
- Vì sao 16 byte sinh bằng CSPRNG khác với việc dùng `SHA256(email)` làm salt?
- Trong chuỗi Argon2id PHC, salt nằm ở đâu và vì sao verify không cần sinh salt mới?
- `bcrypt.gensalt()` nên được gọi khi đăng ký hay mỗi lần kiểm tra mật khẩu?
- Khi PBKDF2 được dùng trực tiếp, backend cần lưu metadata nào ngoài verifier?
- Vì sao tăng cost mà chỉ sửa metadata không nâng cấp được hash cũ?
- Pepper khác salt ra sao, và có nên lưu pepper cùng database không?
- Khi hai đăng ký đồng thời dùng cùng email, database unique constraint liên quan thế nào đến tính đúng của quy trình?
- Cần bảo vệ gì ngoài salt để chống brute force API và dò đoán offline?

**Điểm cần ghi nhớ:** **tạo salt mới bằng CSPRNG cho mỗi lần tạo password hash**: đăng ký, đổi/reset mật khẩu và rehash sau xác minh thành công. Salt không phải secret; hãy lưu nó cùng hash và tham số chi phí, hoặc dùng trực tiếp định dạng do thư viện Argon2id/bcrypt cung cấp. **Đăng nhập chỉ verify bằng salt đã lưu**, không tự sinh salt khác. Một luồng đăng ký an toàn còn cần mật khẩu khó đoán, work factor được benchmark, kiểm soát tải, xác minh email khi phù hợp, MFA và quản lý phiên.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt riêng, password hashing có cost, pepper và nâng cấp.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — thực hành đăng ký/đăng nhập an toàn, lỗi chung, MFA và phòng chống brute force.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — salt và tham số Argon2id.
- IETF, [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và các tham số.
- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2, salt và số vòng.
- Python, [`secrets` module](https://docs.python.org/3/library/secrets.html) — byte ngẫu nhiên dùng cho ứng dụng mật mã.
- Python, [`argon2-cffi PasswordHasher` documentation](https://argon2-cffi.readthedocs.io/en/stable/api.html) — API hash/verify và tự quản lý salt.
