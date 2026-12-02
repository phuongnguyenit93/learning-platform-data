# So sánh hash

Trong xác minh mật khẩu, **so sánh hash** không đơn giản là “băm mật khẩu vừa nhập rồi kiểm tra hai chuỗi có giống nhau không”. Một bản ghi password hash an toàn thường bao gồm **thuật toán, tham số chi phí, salt riêng và đầu ra dẫn xuất**. Để xác minh đúng, ứng dụng phải sử dụng **chính thuật toán, salt và tham số đã tạo ra bản ghi đó**, rồi so sánh kết quả bằng cơ chế phù hợp. Thực tế, với các thư viện password hashing được bảo trì, nên gọi **API xác minh chuyên dụng** thay vì tự hiện thực lại quy trình.

Bài thuộc chương **Xác minh mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là hiểu so sánh hash trong luồng đăng nhập, phân biệt password hashing một chiều với mã hóa có thể giải mã, thấy vai trò của salt và chi phí KDF trong phòng chống dò đoán ngoại tuyến, thực hành so sánh an toàn với **Argon2id, bcrypt, scrypt, PBKDF2**, và biết khi nào có thể nâng cấp hash mà không làm hỏng dữ liệu hoặc mở ra lỗ hổng đăng nhập.

> **Nguyên tắc quan trọng:** **Không lưu hay so sánh mật khẩu plaintext**, không tạo salt mới để kiểm tra hash cũ, không so sánh đầu ra bảo mật bằng một hàm so chuỗi ngây thơ nếu phải tự xử lý byte dẫn xuất. Ưu tiên thư viện có `verify()` hoặc `checkpw()`; chỉ dùng hàm so sánh thời gian gần như cố định như `hmac.compare_digest()` khi giao thức và thư viện yêu cầu ứng dụng tự so sánh các byte đầu ra.

## 1. “So sánh hash” thực sự kiểm tra điều gì?

Giả sử người dùng đặt mật khẩu gốc `P`, và hệ thống lưu:

\[
H_{\mathrm{saved}}=\mathrm{KDF}(P,S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

Trong đó:

- `KDF` là thuật toán chuyên dụng như Argon2id, bcrypt, scrypt hoặc PBKDF2.
- `S_saved` là salt **riêng cho bản ghi**, được sinh ngẫu nhiên khi tạo bản ghi đó.
- `C_saved` bao gồm các tham số chi phí, phiên bản thuật toán, biến thể hoặc hàm PRF cần thiết.
- `H_saved` là giá trị dẫn xuất được lưu. Một chuỗi lưu trữ thực tế có thể mã hóa tất cả thông tin trên vào cùng một trường.

Khi đăng nhập, người dùng gửi mật khẩu ứng viên `P'`. Hệ thống cần đánh giá:

\[
H_{\mathrm{candidate}}=\mathrm{KDF}
(P',S_{\mathrm{saved}},C_{\mathrm{saved}})
\]

\[
\mathrm{valid}=
\mathrm{SecureEqual}(H_{\mathrm{candidate}},H_{\mathrm{saved}})
\]

Nếu ứng viên đúng, kết quả dẫn xuất tương ứng sẽ khớp theo cơ chế của thư viện. **Không có bước “giải mã hash để lấy lại mật khẩu gốc”**.

```mermaid
flowchart TD
    A["Người dùng gửi mật khẩu ứng viên"] --> B["Tìm bản ghi xác thực"]
    B --> C["Đọc thuật toán, phiên bản, salt và cost đã lưu"]
    C --> D["KDF / verify ứng viên với metadata đã lưu"]
    D --> E{"Kết quả xác minh?"}
    E -->|Sai| F["Lỗi đăng nhập chung + kiểm soát lạm dụng"]
    E -->|Đúng| G["Kiểm tra MFA, trạng thái tài khoản, chính sách phiên"]
    G --> H["Nâng cấp hash nếu cần; cấp phiên theo chính sách"]
```

**Phân biệt hai mức kết luận:** “mật khẩu nhập đúng” chỉ là **một điều kiện** để xác thực. Nó không có nghĩa tài khoản được phép đăng nhập ngay: tài khoản có thể bị vô hiệu hóa, yêu cầu MFA, có rủi ro đăng nhập bất thường hoặc cần đặt lại mật khẩu.

## 2. Vì sao không thể tạo hash mới rồi so chuỗi?

Một sai lầm thường gặp:

```python
# PSEUDOCODE SAI: hash() thường tạo salt ngẫu nhiên mới.
def wrong_verify(candidate, stored_hash):
    newly_generated_hash = password_hasher.hash(candidate)
    return newly_generated_hash == stored_hash
```

Với một KDF có salt riêng, hai lần `hash()` trên **cùng mật khẩu** thường cho ra **hai chuỗi khác nhau**, vì thư viện lấy salt ngẫu nhiên mới:

```text
Lúc đăng ký: hash("secret", salt_A, params) -> H_A
Lúc đăng nhập sai cách: hash("secret", salt_B, params) -> H_B

salt_A != salt_B => H_A thường khác H_B
```

Đây **không phải lỗi** của hash: nó là thuộc tính mong muốn để cùng một mật khẩu trên hai bản ghi không tạo cùng một kết quả, qua đó hạn chế việc dùng chung bảng tiền tính hoặc một phép đoán giữa nhiều tài khoản.

| Hoạt động | Dùng salt nào? | Ghi chú |
| --- | --- | --- |
| Đăng ký tài khoản | **Salt mới** từ CSPRNG | Lưu cùng bản ghi hash |
| Đổi/đặt lại mật khẩu | **Salt mới** | Tạo bản ghi xác thực mới |
| Đăng nhập với bản ghi đang lưu | **Salt đã lưu** | Không tự gọi `hash()` để tạo salt khác |
| Rehash sau xác minh thành công | **Salt mới** | Đổi sang chính sách cost/KDF hiện hành |
| Kiểm tra hai tài khoản có dùng chung mật khẩu không | **Không so trực tiếp hai hash** | Hash khác có thể do salt khác; không nên thu thập mật khẩu ngoài mục đích xác thực |

Vì vậy, phương án đúng thường là:

```python
# PSEUDOCODE ĐÚNG Ở MỨC API: thư viện biết cách đọc metadata.
is_valid = password_hasher.verify(stored_hash, candidate_password)
```

**Không phải thư viện nào cũng dùng cùng thứ tự tham số**. Ví dụ, `argon2-cffi` thường nhận `verify(encoded_hash, password)`, trong khi `bcrypt.checkpw(password_bytes, stored_hash_bytes)` nhận mật khẩu trước. Phải theo đúng tài liệu phiên bản thư viện đang dùng.

## 3. Hash lưu trữ thường chứa đủ thông tin để verify

Không nên lưu một dãy byte đầu ra trần rồi giả định về sau vẫn biết chính xác cách tạo nó. Thông tin cần thiết thường gồm:

| Thông tin | Vì sao cần khi so sánh hash? | Ví dụ |
| --- | --- | --- |
| **Thuật toán** | Chọn đúng bộ xác minh | Argon2id, bcrypt, PBKDF2-HMAC-SHA256, scrypt |
| **Biến thể/phiên bản** | Giữ hành vi xác minh đúng với dữ liệu lịch sử | Argon2id `v=19`; bcrypt prefix lịch sử |
| **Salt** | Tái tạo phép dẫn xuất ứng với bản ghi | 16 byte ngẫu nhiên mã hóa trong chuỗi |
| **Chi phí** | Đúng số vòng, RAM, số lane hoặc tham số KDF | Argon2id `m,t,p`; bcrypt cost; PBKDF2 iterations |
| **Độ dài đầu ra/PRF** | Tránh so nhầm dữ liệu khác sơ đồ | PBKDF2 `dkLen`, HMAC-SHA256 |
| **Đầu ra hash** | Giá trị tham chiếu để so sánh | Tag/derived key lưu trữ |
| **Key ID nếu dùng pepper** | Chọn đúng bí mật bảo vệ của sơ đồ xác thực | Phiên bản pepper trong secret manager/KMS |

Ví dụ, Argon2id thường được biểu diễn bằng chuỗi định dạng PHC có cấu trúc:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<tag-encoded>
```

Chuỗi trên chỉ là **khuôn mẫu**, không phải hash thật có thể kiểm tra. Trong đó `m` thường tính bằng **KiB**; `t` là số pass; `p` là số lane logic. Thư viện `verify()` phân tích chuỗi đã lưu để dùng đúng tham số. Không tự cắt chuỗi theo dấu `$` và viết lại thuật toán nếu API sẵn có đã xử lý đầy đủ định dạng này.

Một hash bcrypt thường bắt đầu bằng tiền tố như `$2b$12$...`. Chuỗi chứa thông tin cost và salt; bcrypt có những khác biệt tương thích lịch sử giữa các prefix. PBKDF2 và scrypt có thể được framework lưu theo định dạng riêng; nếu tự định nghĩa record, **phải định nghĩa schema rõ, kiểm tra chặt và lưu đầy đủ thuật toán/chi phí/salt**.

**Quy tắc khi nâng chính sách:** hash được tạo với tham số cũ vẫn cần được xác minh **theo tham số cũ đã lưu**. Không được lấy `m,t,p` hoặc iteration hiện tại rồi áp vào bản ghi cũ và kết luận mật khẩu sai.

## 4. So sánh thời gian gần như cố định: tránh rò rỉ theo nội dung

Sau khi đã tạo đúng các byte dẫn xuất, một cách so sánh ngây thơ có thể dừng ngay khi gặp byte không khớp:

```python
# Minh họa anti-pattern; không dùng cho dữ liệu xác thực.
def insecure_equal(a: bytes, b: bytes) -> bool:
    for x, y in zip(a, b):
        if x != y:
            return False
    return len(a) == len(b)
```

Trong một số môi trường, thời gian chạy có thể phụ thuộc vào **vị trí byte khác nhau đầu tiên**. Nếu đối tượng tấn công có thể đo khác biệt ổn định và đủ chính xác qua nhiều lần, việc rò rỉ thời gian theo nội dung so sánh có thể tạo thông tin hữu ích.

Với byte dẫn xuất có **kiểu và độ dài đã được kiểm tra**, nếu ứng dụng phải tự thực hiện bước so sánh, Python cung cấp:

```python
import hmac

expected: bytes = b"...fixed-length-derived-key..."
actual: bytes = b"...candidate-derived-key..."

# Ví dụ API; các giá trị bytes phía trên chỉ là dữ liệu mẫu.
is_equal = hmac.compare_digest(actual, expected)
```

`hmac.compare_digest()` được thiết kế để giảm rò rỉ thời gian **theo nội dung của các byte** so với so sánh ngây thơ; một số thông tin như kiểu và độ dài đầu vào vẫn có thể ảnh hưởng hành vi/thời gian. Do đó, cần validate định dạng và độ dài trước. Đừng diễn giải “constant-time compare” thành “toàn bộ HTTP request đăng nhập có thời gian hoàn toàn không đổi”.

### Khi nào không cần tự gọi `compare_digest`?

Khi sử dụng **Argon2id `PasswordHasher.verify()`**, **bcrypt `checkpw()`** hoặc API `verify_password` của framework đáng tin cậy, **hãy dùng API đó**. Các thư viện sẽ thực hiện công đoạn tính toán và so sánh phù hợp với định dạng hash, bao gồm salt và tham số. Tự băm lại rồi so chuỗi, hoặc tự cố “constant-time hóa” một thuật toán đã có verifier, thường làm tăng nguy cơ lỗi.

### Constant-time compare không tự chống dò tài khoản

Ngay cả khi so sánh byte an toàn, luồng đăng nhập vẫn có thể chạy khác nhau khi:

- Username không tồn tại, nên không có KDF để verify.
- Tài khoản có hash cũ hoặc hash sai định dạng cần xử lý ngoại lệ.
- Người dùng cần MFA, tài khoản bị khóa hoặc đang trong trạng thái reset.
- Các bản ghi sử dụng cost khác nhau nên thời gian chạy KDF khác nhau.

Sự khác biệt này có thể làm **lộ sự tồn tại của tài khoản hoặc trạng thái ứng dụng**. Cần kết hợp phản hồi lỗi chung, rate limiting, giám sát và xử lý đường đi hợp lý; một số hệ thống dùng **dummy hash hợp lệ** cho tài khoản không tồn tại để giảm chênh lệch, nhưng phải đánh giá tải DoS và không hứa bảo đảm constant-time tuyệt đối trên mạng.

## 5. Thực hành Argon2id: để thư viện xác minh hash đã lưu

Ví dụ sử dụng `argon2-cffi` trong Python. Các giá trị chi phí là **minh họa cách dùng API**, không phải cấu hình mặc định chắc chắn phù hợp cho mọi máy chủ:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,        # Argon2id
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,        # Số pass, KHÔNG phải số giây
    parallelism=1,      # Số lane logic
)


def create_record(password: str) -> str:
    # Salt ngẫu nhiên mới được thư viện tạo cho bản ghi.
    return hasher.hash(password)


def password_matches(record: str, candidate: str) -> bool:
    try:
        # Đọc thuật toán, salt và tham số của CHÍNH record này.
        return hasher.verify(record, candidate)
    except (InvalidHashError, VerificationError):
        # Không chuyển lỗi chi tiết của bản ghi ra cho người dùng đăng nhập.
        return False


record = create_record("demo-only-not-a-real-password")
assert password_matches(record, "demo-only-not-a-real-password")
assert not password_matches(record, "wrong-password")

new_record = create_record("demo-only-not-a-real-password")
assert record != new_record  # Salt mỗi bản ghi mới thường khác nhau.
assert password_matches(new_record, "demo-only-not-a-real-password")
```

**Điểm cần hiểu:**

1. `hash()` tạo một bản ghi **mới** có salt mới. `verify()` không so chuỗi mới tạo với chuỗi cũ, mà đọc thông tin trong chuỗi hash đã lưu.
2. Với bản ghi sai định dạng hoặc mật khẩu sai, thư viện có thể **ném ngoại lệ**. Code cần xử lý theo tài liệu phiên bản thư viện, không để stack trace hoặc hash xuất hiện trong phản hồi HTTP.
3. Cần phân biệt **sai mật khẩu** với **hỏng dữ liệu hoặc lỗi hạ tầng** trong log kỹ thuật an toàn. Không vì exception mà tự động chấp nhận đăng nhập, chuyển sang KDF yếu hoặc làm lộ trạng thái nội bộ.
4. Độ trễ và RAM mỗi lần verify chịu ảnh hưởng của `m,t,p` **trong bản ghi**. Với nhiều yêu cầu đồng thời, phải kiểm soát CPU/RAM và khả năng bị lạm dụng để gây DoS.
5. Ứng dụng thật phải kiểm tra thêm trạng thái tài khoản, MFA, chống bot, phiên đăng nhập, log an toàn và quản lý mật khẩu đã lộ.

Nếu ứng dụng dùng thư viện Argon2id khác, tên hàm và quy tắc xử lý lỗi có thể khác. Không mặc định các ví dụ Python có thể áp nguyên sang ngôn ngữ hoặc runtime khác.

## 6. Thực hành bcrypt: gọi `checkpw`, không so chuỗi hash

Trong bcrypt, phần salt và cost được lưu cùng chuỗi hash theo định dạng của thư viện. Cách xác minh điển hình:

```python
import bcrypt


def make_bcrypt_record(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("Input exceeds bcrypt's 72-byte limit")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))


def verify_bcrypt(password: str, stored_hash: bytes) -> bool:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        # Minh họa cho chính sách bcrypt mới. Dữ liệu legacy phải
        # được xử lý riêng; xem giới hạn 72 byte bên dưới.
        return False
    try:
        return bcrypt.checkpw(password_bytes, stored_hash)
    except ValueError:
        return False


stored = make_bcrypt_record("demo-only-password")
assert verify_bcrypt("demo-only-password", stored)
assert not verify_bcrypt("wrong-password", stored)
```

**Giới hạn quan trọng của bcrypt:** nhiều triển khai lịch sử xử lý **tối đa 72 byte đầu vào**, có thể âm thầm bỏ qua phần sau; một số phiên bản mới báo lỗi khi quá giới hạn. 72 **byte** không phải 72 **ký tự**: ký tự Unicode có thể chiếm nhiều byte UTF-8.

Khi chuyển dữ liệu bcrypt cũ, **không áp dụng cứng đoạn từ chối trên 72 byte ở mọi tài khoản** nếu trước đây hệ thống đã chấp nhận và cắt ngầm đầu vào: người dùng legacy có thể mất quyền đăng nhập. Cũng không nên tự động rehash **toàn bộ** mật khẩu ứng viên trên 72 byte sang Argon2id chỉ vì bcrypt cũ xác minh đúng **phần tiền tố**; phần đuôi có thể chưa từng được xác thực. Cần đánh giá sơ đồ legacy, xác minh tương thích hoặc yêu cầu người dùng đặt mật khẩu mới qua quy trình an toàn.

## 7. PBKDF2: khi phải tự so sánh byte dẫn xuất

Không phải thư viện nào cũng cung cấp một hàm `verify()` cấp cao. Nếu dùng `hashlib.pbkdf2_hmac()` của Python, ứng dụng phải dẫn xuất với **salt, số vòng, PRF và độ dài đầu ra đúng của bản ghi**, rồi sử dụng `hmac.compare_digest()`.

Ví dụ học tập dưới đây sử dụng PBKDF2-HMAC-SHA256. Cấu hình số vòng chỉ là **giá trị minh họa**, cần dựa vào hướng dẫn đang áp dụng và benchmark trước khi dùng production.

```python
import base64
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha256"
ITERATIONS = 600_000
SALT_LEN = 16
DK_LEN = 32


def make_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERATIONS,
        dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "iterations": ITERATIONS,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "dk_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_pbkdf2_record(candidate: str, record: dict) -> bool:
    # Chỉ nhận record đã lấy từ nguồn lưu trữ được kiểm soát.
    # Trong production: validate schema, kiểu, giới hạn chi phí trước.
    if record.get("scheme") != SCHEME:
        return False

    try:
        iterations = record["iterations"]
        if type(iterations) is not int:
            return False
        # Giới hạn minh họa để tránh record không hợp lệ gây quá tải.
        if not (100_000 <= iterations <= 2_000_000):
            return False
        salt = base64.b64decode(record["salt_b64"], validate=True)
        expected = base64.b64decode(record["dk_b64"], validate=True)
    except (KeyError, TypeError, ValueError):
        return False

    if len(salt) != SALT_LEN or len(expected) != DK_LEN:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8"), salt,
        iterations, dklen=DK_LEN
    )
    return hmac.compare_digest(actual, expected)


stored = make_pbkdf2_record("demo-only-not-for-production")
assert verify_pbkdf2_record("demo-only-not-for-production", stored)
assert not verify_pbkdf2_record("invalid-candidate", stored)
```

**Điều cần phân biệt ở ví dụ:**

- `secrets.token_bytes(SALT_LEN)` chỉ chạy khi **tạo bản ghi mới**. Khi verify, salt được **đọc từ `salt_b64`** của bản ghi.
- Các byte `actual` và `expected` có cùng độ dài sau kiểm tra; `compare_digest()` tránh so sánh nội dung theo kiểu dừng ở byte sai đầu tiên.
- Số vòng `iterations` được đọc từ **record**, vì một số tài khoản có thể còn cấu hình cũ. Khoảng chấp nhận trong ví dụ là **chính sách minh họa**, không thể áp nguyên cho mọi database legacy.
- Record sai định dạng phải được từ chối an toàn. Ứng dụng sản xuất cần validate thêm kích thước chuỗi đầu vào, độ dài mật khẩu, kiểu dữ liệu và giới hạn CPU trước khi decode hoặc chạy KDF.
- Không lấy `iterations`, `salt` hay `dkLen` tùy ý từ request của client. Nếu server chấp nhận metadata với `iterations` khổng lồ hoặc bị thao túng, endpoint có thể bị ép tiêu tốn tài nguyên.

**So sánh đúng không giải quyết cấu hình KDF yếu.** PBKDF2 có salt riêng và `compare_digest` vẫn có thể bị thử mật khẩu ngoại tuyến với chi phí thấp nếu số vòng quá nhỏ. PBKDF2 chủ yếu tăng công việc CPU; Argon2id và scrypt bổ sung cấu hình chi phí bộ nhớ.

## 8. scrypt: cùng quy tắc xác minh, khác cấu hình chi phí

Với `scrypt`, record cần chứa ít nhất `salt`, các tham số `N`, `r`, `p`, độ dài đầu ra và giá trị dẫn xuất. Khi verify, dùng đúng các tham số từ **record đang lưu** và so byte dẫn xuất bằng API phù hợp; không chọn lại salt hoặc tham số dựa trên cấu hình mới.

```python
import hashlib
import hmac


def verify_scrypt(candidate: bytes, salt: bytes,
                  stored_key: bytes, n: int, r: int, p: int) -> bool:
    # Giả định dữ liệu đã được validate và giới hạn tài nguyên.
    actual = hashlib.scrypt(
        candidate, salt=salt, n=n, r=r, p=p,
        dklen=len(stored_key)
    )
    return hmac.compare_digest(actual, stored_key)
```

Ví dụ này chỉ minh họa phép so sánh và **không** phải một endpoint an toàn hoàn chỉnh. Trong ứng dụng thật, phải kiểm tra `n` là giá trị hợp lệ, giới hạn `r,p` và bộ nhớ/CPU, độ dài salt và đầu ra, lỗi thư viện, tổng mức đồng thời và giới hạn vận hành. Nếu hash được lưu theo định dạng của framework, ưu tiên **verifier** do framework cung cấp.

### So sánh nhanh bốn họ thuật toán

| Thuật toán | Cách xác minh nên ưu tiên | Những dữ liệu nhất định phải nhất quán |
| --- | --- | --- |
| **Argon2id** | API `verify(encoded_hash, password)` của thư viện | Biến thể, phiên bản, `m,t,p`, salt, tag |
| **bcrypt** | API `checkpw(password, stored_hash)` | Prefix, cost, salt, quy tắc mã hóa đầu vào và giới hạn 72 byte |
| **scrypt** | API verify của framework, hoặc tự dẫn xuất đúng tham số rồi `compare_digest` | `N,r,p`, salt, độ dài, encoding và giới hạn RAM |
| **PBKDF2** | API verify của framework, hoặc `pbkdf2_hmac` rồi `compare_digest` | PRF/HMAC, iterations, salt, `dkLen` và encoding |

## 9. Vì sao việc so sánh hai password hash của hai tài khoản thường vô nghĩa?

Giả sử tài khoản A và B **cùng mật khẩu gốc** nhưng mỗi bản ghi có salt ngẫu nhiên riêng:

```text
Password P -- KDF(P, salt_A, params_A) --> hash_A
Password P -- KDF(P, salt_B, params_B) --> hash_B
```

`hash_A` thường khác `hash_B` dù cùng một mật khẩu. Vì vậy:

- **Hash khác nhau không chứng minh mật khẩu khác nhau**.
- **Hash giống nhau** có thể gợi ý salt, tham số hoặc dữ liệu đã được dùng lại; cần điều tra tùy thiết kế, không suy ra ngay người dùng có cùng mật khẩu nếu chưa kiểm tra metadata.
- So sánh các hash trực tiếp để phát hiện **tái sử dụng mật khẩu giữa các tài khoản** không phải mục tiêu hoặc phương pháp đáng tin cậy khi mỗi bản ghi có salt riêng.
- Việc ứng dụng dùng thuật toán/salt khác nhau cũng không ngăn credential stuffing nếu **plaintext mật khẩu** đã lộ từ nơi khác.

Mục tiêu `verify` là trả lời: **mật khẩu ứng viên này có khớp bản ghi của tài khoản đang xác minh hay không?** Không phải đo “độ tương đồng” giữa hash hay tính toán số ký tự mật khẩu giống nhau.

## 10. Khi xác minh thành công: rehash nếu bản ghi đã lỗi thời

Chi phí và thuật toán nên được nâng cấp theo thời gian. Một tài khoản có thể còn hash bcrypt cũ, PBKDF2 với ít vòng hoặc Argon2id với `m,t,p` thấp. Không nên làm người dùng mất khả năng đăng nhập chỉ vì hệ thống chuyển chính sách sang tham số mới.

Luồng hợp lý:

```text
Đọc record của tài khoản
    |
    v
Xác minh ứng viên bằng đúng thuật toán/salt/chi phí trong record
    |
    +-- Sai --> Không thay record; áp dụng kiểm soát lạm dụng
    |
    +-- Đúng --> Kiểm tra record có cần nâng cấp không?
                    |
                    +-- Không --> Tiếp tục xác thực
                    |
                    +-- Có --> Hash lại chính mật khẩu ứng viên hợp lệ
                                  với thuật toán/cost chính sách mới
                                  và SALT MỚI
                              --> Cập nhật record có điều kiện
                              --> Tiếp tục xác thực
```

Ví dụ điều phối với `argon2-cffi`:

```python
def verify_then_maybe_upgrade(user, candidate):
    saved_record = user.password_hash

    if not password_matches(saved_record, candidate):
        return False

    if hasher.check_needs_rehash(saved_record):
        replacement = hasher.hash(candidate)  # Sinh salt mới.
        password_records.replace_if_unchanged(
            user_id=user.id,
            old_record=saved_record,
            new_record=replacement,
        )

    return True
```

Ở đây `password_records.replace_if_unchanged` là **giao diện giả định** của hệ thống, không phải API có sẵn từ `argon2-cffi`. Cần cập nhật có điều kiện/nguyên tử để không ghi đè lần **đổi mật khẩu đồng thời**. Việc `check_needs_rehash()` chỉ kiểm tra **chính sách của một record Argon2**; khi chuyển từ bcrypt/PBKDF2 sang Argon2id, ứng dụng cần dispatcher xác minh thuật toán cũ tương ứng trước khi tạo bản ghi mới.

**Không thể tạo hash mới của mật khẩu gốc chỉ từ hash cũ** bằng cách băm tiếp `old_hash` rồi coi như hoàn tất nâng cấp. Khi không có mật khẩu người dùng đã được xác minh hoặc không thể xử lý sơ đồ legacy tin cậy, cần **quy trình đặt lại mật khẩu an toàn**.

Nếu bản dump hash cũ đã bị đánh cắp, rehash bản ghi hiện tại **không thể thu hồi** bản sao cũ trong tay đối tượng tấn công. Đánh giá yêu cầu reset, thu hồi phiên và thông báo theo mức độ sự cố.

## 11. So sánh hash là một bước trong luồng đăng nhập an toàn

Một thiết kế tốt không chỉ có hàm `verify()` đúng mà còn kiểm soát các nhánh lỗi, tài nguyên và phiên.

### 11.1. Phân loại kết quả nội bộ nhưng dùng thông báo bên ngoài phù hợp

Các tình huống nội bộ khác nhau:

| Trường hợp | Xử lý bảo mật | Phản hồi cho người dùng |
| --- | --- | --- |
| Tài khoản không tồn tại | Chống dò tên tài khoản; hạn chế thử đăng nhập và giám sát | Lỗi thông tin xác thực chung |
| Mật khẩu ứng viên sai | Tăng bộ đếm/rate limit, không cấp phiên | Lỗi thông tin xác thực chung |
| Hash hỏng/sai định dạng | Từ chối xác minh, ghi sự cố kỹ thuật an toàn, có phương án reset | Không tiết lộ hash/thuật toán hoặc chi tiết lỗi |
| Lỗi tài nguyên KDF | Từ chối hoặc xử lý lỗi dịch vụ có kiểm soát; giám sát CPU/RAM | Phản hồi an toàn, không tự động chấp nhận |
| Mật khẩu đúng nhưng chưa qua MFA | Tiếp tục bước MFA, chưa cấp quyền đầy đủ | Yêu cầu bước xác thực bổ sung |
| Mật khẩu đúng nhưng tài khoản bị vô hiệu hóa | Tuân theo chính sách truy cập, không bỏ qua khóa | Phản hồi phù hợp và hạn chế dò trạng thái nhạy cảm |
| Mật khẩu đúng và hash cần nâng cấp | Rehash từ ứng viên hợp lệ; ghi metadata mới | Thông thường không cần hiển thị thay đổi kỹ thuật |

Thông báo lỗi chung không bắt buộc mọi nhánh trả về cùng HTTP status trong mọi giao thức, nhưng phải hạn chế **lộ danh tính/trạng thái tài khoản** ngoài nhu cầu sản phẩm và chính sách.

### 11.2. Bảo vệ KDF trước bị lạm dụng để gây từ chối dịch vụ

Hash mật khẩu được cố tình làm **tốn CPU và/hoặc RAM**, đặc biệt với Argon2id/scrypt. Nếu endpoint không có kiểm soát, bot có thể gửi nhiều ứng viên khiến máy chủ phải thực hiện hàng loạt phép tính đắt đỏ.

Nên có:

- **Rate limiting** và phát hiện bất thường theo nhiều tín hiệu, không chỉ một IP hoặc một username.
- **Giới hạn tổng số phép KDF chạy đồng thời**, hàng đợi có trần và phương án từ chối an toàn khi quá tải.
- Kiểm tra **định dạng và giới hạn chi phí** của record trước khi thực hiện KDF. Không tin cậy tham số không kiểm soát, không để yêu cầu từ client chỉ định iteration hoặc memory cost.
- Giám sát p50/p95/p99, RAM, CPU, băng thông, OOM, hàng đợi và tỉ lệ verify lỗi.
- Kiểm tra **độ dài đầu vào** phù hợp chính sách mà không âm thầm cắt mật khẩu. Với bcrypt cần xử lý tương thích 72 byte ở dữ liệu legacy.

### 11.3. Vì sao cần MFA, passkey và bảo vệ phiên?

Nếu kẻ tấn công đã biết mật khẩu đúng do **phishing**, mã độc hoặc **credential stuffing**, `verify()` sẽ trả về **đúng**. Thuật toán password hash mạnh không thể nhận biết người gửi plaintext đúng có phải chủ tài khoản hay không.

Do đó, những tài khoản quan trọng nên hỗ trợ **MFA**, ưu tiên cơ chế chống phishing như **passkey/WebAuthn** khi phù hợp. Sau xác minh, cần bảo vệ token, cookie, quyền truy cập, khôi phục tài khoản và khả năng thu hồi phiên. Xác minh mật khẩu chỉ là một phần của toàn bộ quyết định xác thực.

## 12. Những lỗi triển khai so sánh hash thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi `hash(candidate)` rồi so với hash đã lưu | Tạo salt mới, thường **không khớp** dù mật khẩu đúng | Gọi API `verify` hoặc dùng salt/tham số đã lưu |
| So `candidate` plaintext với `stored_hash` | Không đúng giao thức xác minh; có thể dẫn tới workaround không an toàn | Luôn dẫn xuất/xác minh bằng KDF |
| Dùng hàm so sánh byte dừng sớm khi tự triển khai KDF | Có thể rò thời gian theo nội dung | Dùng verifier thư viện hoặc `compare_digest` trên đầu ra cùng loại/độ dài |
| Tưởng `compare_digest` đảm bảo toàn bộ luồng HTTP constant-time | Vẫn có khác biệt ở lookup, KDF cost và nhánh tài khoản | Xử lý enumeration, chính sách lỗi và tải |
| Sinh salt mới ở bước verify | Mật khẩu hợp lệ thất bại | Lấy salt từ password record |
| Dùng cost hiện tại để verify bản ghi cũ | Kết quả khác hoặc báo lỗi | Đọc cost/thuật toán từ metadata cũ |
| Không validate record/PRF/iterations | Có thể nhận tham số độc hại, gây lỗi/DoS | Allowlist, kiểm tra schema và giới hạn CPU/RAM |
| Lưu thiếu salt hoặc thuật toán | Không đủ dữ liệu để xác minh sau khi đổi cấu hình | Lưu chuỗi hash chuẩn hoặc metadata đầy đủ |
| Dùng `==` cho đầu ra dẫn xuất trong mã tự viết | Không bảo đảm đặc tính so sánh chống rò rỉ thời gian | Dùng `compare_digest` với byte đã kiểm tra |
| Chấp nhận lỗi parse/KDF là “mật khẩu đúng” | **Bypass xác thực** nghiêm trọng | Fail closed, phân loại và giám sát lỗi |
| Ghi mật khẩu hoặc hash đầy đủ vào log debug | Lộ bí mật hoặc dữ liệu hữu ích cho dò đoán | Chỉ ghi ID tương quan và mã lỗi kỹ thuật an toàn |
| Rehash trước khi verify hoặc băm tiếp old hash | Không chứng minh người dùng biết mật khẩu gốc | Rehash chỉ từ plaintext đã xác minh hợp lệ |
| Cấp phiên ngay khi password match mà bỏ qua MFA/trạng thái | Bỏ qua yêu cầu xác thực và kiểm soát truy cập | Phân tách verify thành một bước của auth flow |
| Không kiểm soát KDF đồng thời | Bot có thể làm cạn CPU/RAM | Rate limit, quota, giới hạn concurrency |

## 13. Tình huống thực hành: ba lỗi trong một endpoint

**Bối cảnh:** dịch vụ A dùng Argon2id với salt ngẫu nhiên riêng từng bản ghi. Lập trình viên thấy tài khoản hợp lệ đăng nhập thất bại nên thay `verify` bằng:

```python
# PSEUDOCODE: ba sai lầm về xác minh và an toàn.
def login_bad(username, candidate):
    record = db.find(username)
    new_hash = password_hasher.hash(candidate)
    if new_hash == record.password_hash:
        return issue_session(username)
    return "user not found or password incorrect"
```

**Hãy tìm các vấn đề:**

1. `hash(candidate)` có thể sinh salt mới; vì sao so chuỗi mới với chuỗi cũ thường thất bại?
2. Nếu `db.find` không trả về record, điều gì xảy ra và phản hồi/thời gian có thể tiết lộ thông tin nào?
3. Nếu `issue_session` chạy ngay khi mật khẩu khớp, ứng dụng có thể vô tình bỏ qua những yêu cầu gì?

**Phân tích:**

- **Lỗi 1:** dùng hàm tạo hash thay cho hàm xác minh. Để kiểm tra, cần `hasher.verify(record.password_hash, candidate)`. Verifier sẽ dùng salt và `m,t,p` đúng của record.
- **Lỗi 2:** `record` có thể là `None`; truy cập `record.password_hash` gây exception, có thể thành lỗi 500 khác biệt cho tài khoản không tồn tại. Cần kiểm soát account enumeration, phản hồi lỗi chung, giới hạn số lần thử và không lộ stack trace.
- **Lỗi 3:** kiểm tra mật khẩu đúng **không tự hoàn thành đăng nhập**. Cần áp dụng MFA nếu được yêu cầu, trạng thái khóa/quyền, chính sách rủi ro, bảo vệ phiên và theo dõi bất thường.

**Một luồng cải thiện ở mức kiến trúc:**

```text
Giới hạn lưu lượng / kiểm tra yêu cầu
             |
             v
Lookup tài khoản theo định danh chuẩn hóa
             |
             v
Nếu có record hợp lệ -> verifier đúng thuật toán và metadata
Nếu không có record -> xử lý đường đi giảm enumeration phù hợp
             |
             v
Nếu sai -> trả lỗi chung, log sự kiện không chứa bí mật
Nếu đúng -> kiểm tra trạng thái tài khoản và MFA/risk
             |
             v
Nếu cần -> rehash với salt mới và cập nhật có điều kiện
             |
             v
Cấp phiên an toàn theo chính sách
```

Phương án xử lý thời gian cho tài khoản không tồn tại cần được **đo và đánh giá tải**, không được cài một phép hash cực đắt cho mọi username ngẫu nhiên rồi khiến hệ thống dễ bị DoS.

## 14. Checklist và câu hỏi tự kiểm tra

### Checklist cho người triển khai

- [ ] Bản ghi có đủ **thuật toán, phiên bản, salt, cost, hash** để xác minh về sau?
- [ ] Luồng đăng nhập dùng **API verify/checkpw** của thư viện có bảo trì nếu có, không tạo hash mới để so chuỗi?
- [ ] Khi dùng PBKDF2/scrypt cấp thấp, ứng dụng tạo byte dẫn xuất với **salt/tham số đã lưu**, rồi so bằng `compare_digest` với kiểu và độ dài hợp lệ?
- [ ] Có chính sách mã hóa mật khẩu đầu vào (ví dụ UTF-8) nhất quán, không âm thầm trim/cắt/chuẩn hóa?
- [ ] bcrypt legacy đã được kiểm tra **giới hạn 72 byte**, prefix và khả năng cắt ngầm?
- [ ] Các trường metadata của record đều được kiểm tra định dạng và giới hạn chi phí trước khi tính KDF?
- [ ] Lỗi sai mật khẩu, tài khoản không tồn tại, hash hỏng và lỗi hạ tầng đều **không tạo đường bypass** hoặc làm lộ thông tin nhạy cảm?
- [ ] Có rate limit, giới hạn số phép KDF đồng thời, chống enumeration, telemetry và log an toàn?
- [ ] Sau khi mật khẩu đúng, ứng dụng vẫn kiểm tra MFA, trạng thái tài khoản, quyền truy cập, cấp phiên và quản lý phiên?
- [ ] Rehash chỉ xảy ra **sau xác minh hợp lệ**, tạo salt mới, lưu chính sách mới bằng ghi có điều kiện?
- [ ] Có kiểm thử đăng ký/đăng nhập với mật khẩu đúng, sai, Unicode, salt khác nhau, hash cũ, hash hỏng, quá tải và cập nhật đồng thời?

### Câu hỏi tự kiểm tra

1. Vì sao gọi `hash("abc")` hai lần rồi so chuỗi có thể trả sai dù cùng mật khẩu?
2. Khi verify, phải dùng **salt mới** hay **salt đã lưu**? Khi đổi mật khẩu hoặc rehash thì sao?
3. `hmac.compare_digest()` cải thiện điều gì so với vòng lặp byte `return False` ngay khi gặp khác biệt? Nó có đảm bảo mọi nhánh đăng nhập constant-time không?
4. Vì sao `hasher.verify(record, candidate)` của Argon2id thường phù hợp hơn việc tự dẫn xuất, tự tách chuỗi PHC và so byte?
5. Dữ liệu nào của bản ghi PBKDF2 phải được giữ nguyên để tính đúng `derived_key` khi đăng nhập?
6. Nếu thư viện bcrypt legacy cắt mật khẩu ở 72 byte, nguy cơ nào xuất hiện khi tự chuyển tất cả ứng viên dài sang Argon2id?
7. Nếu một bản ghi hash có số vòng lặp rất lớn do dữ liệu bị chỉnh sửa, hệ thống nên xử lý ra sao trước khi chạy KDF?
8. Vì sao hash khác nhau không chứng minh hai tài khoản có mật khẩu khác nhau?
9. Vì sao một mật khẩu đúng vẫn chưa đủ để cấp phiên nếu tài khoản yêu cầu MFA?
10. Khi nâng cấp KDF, có thể lấy hash cũ làm đầu vào để tạo “hash mới của cùng mật khẩu” mà không biết mật khẩu gốc không?

**Ghi nhớ:** **so sánh hash trong password verification** nghĩa là **xác minh ứng viên với thuật toán, salt và tham số của bản ghi đang lưu**, không phải tạo một hash ngẫu nhiên mới rồi so hai chuỗi. Hãy ưu tiên `verify()`/`checkpw()` của thư viện, dùng `compare_digest()` đúng cách khi tự xử lý các byte dẫn xuất, kiểm tra metadata và giới hạn tài nguyên, và rehash **chỉ sau khi xác minh thành công**. Một bước so sánh chính xác cần được đặt trong luồng đăng nhập có kiểm soát chống dò đoán, MFA/passkey, quản lý phiên và phương án nâng cấp hash an toàn.
