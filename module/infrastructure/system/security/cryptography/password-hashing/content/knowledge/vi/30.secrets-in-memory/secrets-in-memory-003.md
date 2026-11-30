# Byte array: quản lý mật khẩu và secret trong bộ nhớ ứng dụng

## 1. Một mật khẩu xuất hiện ở đâu trước khi thành password hash?

Khi người dùng đăng nhập, mật khẩu được nhập ở trình duyệt, đi qua kết nối TLS tới ứng dụng, được framework phân tích thành dữ liệu đầu vào, được chuyển thành byte cho thuật toán password hashing và cuối cùng được dùng để **verify** với password hash đã lưu. Dù database không bao giờ chứa mật khẩu rõ, **mật khẩu vẫn phải xuất hiện tạm thời trong bộ nhớ** ở phía client và phía dịch vụ xác thực.

Ví dụ:

```text
Người dùng nhập passphrase
    |
    v
Trình duyệt / password manager
    |
    | POST /login qua TLS
    v
HTTP server / framework: body buffer, parsed string
    |
    v
Input policy: Unicode / UTF-8 / giới hạn độ dài
    |
    v
Password hashing library: password bytes + salt + cost
    |
    v
Kết quả verify đúng/sai; sau đó MFA, session, risk policy
```

Nếu một đoạn code vô tình ghi request body vào log, giữ mật khẩu trong một object sống hàng giờ, sao chép nó vào hàng đợi bất đồng bộ hoặc để lộ heap dump, việc lưu hash đúng cách **không xóa được rủi ro lộ secret khi ứng dụng đang chạy**.

Trong chương **Secret và bộ nhớ**, bài **“Byte array”** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** giải thích cách sử dụng vùng byte có thể sửa được để quản lý dữ liệu nhạy cảm trong thời gian ngắn. Đây là phần bổ trợ cho mục tiêu của mô-đun: lưu/xác minh mật khẩu bằng Argon2id, scrypt, bcrypt, PBKDF2 với salt và work factor, phòng chống dò đoán ngoại tuyến và bảo vệ luồng đăng nhập.

Sau bài này, bạn cần:

1. Phân biệt kiểu **string**, `bytes` bất biến, `bytearray` có thể sửa, `memoryview` và bản sao dữ liệu.
2. Hiểu **zeroization** (ghi đè vùng nhớ) làm được gì và **không bảo đảm được gì** trong runtime có garbage collector.
3. Biết cách giới hạn **thời gian sống, số bản sao và phạm vi truy cập** tới mật khẩu, token, pepper và khóa.
4. Viết code minh họa cho Python, nhận diện khác biệt với Java `byte[]`/`char[]` và Node.js `Buffer`.
5. Phân biệt bảo vệ secret **trong RAM** với password hashing **trong database**, cùng cách kiểm thử và vận hành thực tế.

**Nguyên tắc then chốt:** **byte array là công cụ quản lý dữ liệu nhạy cảm, không phải một két bảo mật tự động**. Có thể ghi đè một buffer do mình sở hữu, nhưng không nên hứa rằng mọi bản sao của mật khẩu trong hệ điều hành, runtime hoặc thư viện đều đã biến mất.

## 2. Mô hình đe dọa: khi nào RAM trở thành nơi lộ bí mật?

Một ứng dụng có thể bị tấn công qua nhiều lớp:

| Bề mặt | Ví dụ | Vai trò của byte array |
| --- | --- | --- |
| **Log và tracing** | Middleware ghi toàn bộ `POST /login` hoặc exception chứa input | Chỉ sử dụng byte array không ngăn log; cần redaction và loại bỏ secret từ pipeline |
| **Memory dump/heap dump** | Crash dump, debugger hoặc công cụ chẩn đoán truy cập vùng nhớ tiến trình | Giảm thời gian lưu secret và bản sao có thể giảm cửa sổ lộ, nhưng không thể đảm bảo bí mật không còn |
| **Swap/hibernation** | Trang RAM từng chứa dữ liệu bị ghi xuống đĩa | Ghi đè buffer không thu hồi chắc chắn bản sao đã tồn tại ở swap |
| **Core dump và snapshot VM** | Ảnh bộ nhớ được thu thập trong sự cố/vận hành | Cần chính sách hạ tầng và quyền truy cập, không chỉ code |
| **Thư viện tạo bản sao** | KDF nhận `bytes`, native code/FFI sao chép đầu vào | Chỉ wipe bytearray của ứng dụng không wipe bản sao của thư viện |
| **Queue/cache/closure** | Truyền password string vào task nền hoặc giữ reference lâu dài | Tránh lưu/truyền secret khi không cần; thiết kế luồng sống ngắn |
| **RCE hoặc quyền đọc tiến trình** | Kẻ tấn công chạy code trong cùng quyền với dịch vụ | Zeroization chỉ giảm một phần cơ hội; không đủ chống kẻ đang kiểm soát tiến trình |
| **Lộ database** | Kẻ tấn công lấy hash/salt/cost | Cần password hashing mạnh; wipe RAM không làm hash đã lưu khó đoán hơn |

### 2.1. Tập trung vào rủi ro thực tế

Điều quan trọng nhất thường là **không ghi mật khẩu ra hệ thống thứ ba** và **không lưu mật khẩu rõ lâu hơn cần thiết**. Cố xóa từng byte trong Python nhưng vẫn cấu hình reverse proxy log body hoặc gửi mật khẩu qua telemetry thì không giải quyết được lỗ hổng chính.

Mặt khác, nếu thiết kế có yêu cầu chống phân tích bộ nhớ ở mức cao (ví dụ quy trình xử lý khóa mật mã dài hạn), có thể cần API native quản lý bộ nhớ, khóa trang RAM, cơ chế bảo vệ crash dump hoặc HSM/KMS. Một `bytearray` thông thường không cung cấp những cam kết đó.

## 3. So sánh string, bytes, bytearray và memoryview trong Python

Python cung cấp các kiểu dữ liệu có tính chất khác nhau:

| Kiểu | Có thể sửa nội dung tại chỗ? | Dễ tạo bản sao? | Phù hợp sử dụng nào? |
| --- | --- | --- | --- |
| `str` | **Không** | Có thể tồn tại nhiều chuỗi từ parse, nối, chuẩn hóa và encode | API thường trả mật khẩu ở dạng chuỗi Unicode; khó kiểm soát zeroization |
| `bytes` | **Không** | `bytes(buffer)` thường tạo bản sao dữ liệu từ mutable buffer | Salt công khai, digest, dữ liệu bất biến; với secret chỉ dùng khi API buộc |
| `bytearray` | **Có** | Chuyển đổi từ `str`/`bytes` có thể tạo thêm bản sao | Buffer nhạy cảm mà ứng dụng sở hữu và muốn ghi đè sau khi dùng |
| `memoryview` | View chia sẻ vùng nhớ của đối tượng gốc, nếu writable | Slice thường **không sao chép byte nội dung** | Truyền phần dữ liệu không cần tạo bản sao khi API hỗ trợ buffer protocol |

Điều cần nắm:

- `str` trong Python là immutable. `del password` chỉ giảm tham chiếu; **không đảm bảo byte nội dung được ghi đè**.
- `bytes` cũng immutable. `bytes(bytearray_secret)` thường tạo một bản sao **không wipe được bằng API Python thông thường**.
- `bytearray` thay đổi được nội dung; ứng dụng có thể viết lại các byte bằng 0 **trong buffer đó**.
- `memoryview` là **cửa sổ nhìn vào vùng nhớ**, không phải vùng nhớ bí mật độc lập. Thả view bằng `release()` không xóa buffer gốc.
- Bộ cấp phát, GC, native extensions, trình biên dịch và các thư viện có thể giữ **bản sao ngoài tầm kiểm soát** của ứng dụng.

### 3.1. Ví dụ: copy khác với view

```python
secret = bytearray(b"demo-password")
copy_as_bytes = bytes(secret)     # Bản sao bất biến.
view = memoryview(secret)         # Cùng vùng nhớ với secret.

secret[0] = ord("X")
assert view[0] == ord("X")
assert copy_as_bytes[0] == ord("d")  # Bản sao không đổi.

view.release()  # Không wipe vùng nhớ.
```

Đây là **dữ liệu mô phỏng**. Trong code sản phẩm, không in hoặc log một biến chứa mật khẩu thật, kể cả để debug sự khác biệt giữa copy và view.

### 3.2. Byte array cũng có alias

```python
buf = bytearray(b"temporary-secret")
alias = buf
view = memoryview(buf)

assert alias is buf
assert view.obj is buf
```

`alias` và `view` cùng trỏ vào dữ liệu gốc: nếu wipe `buf`, chúng cũng thấy byte bị thay. Nhưng một `copy = bytes(buf)` **không bị wipe theo**, vì nó có vùng nhớ khác.

Đừng coi số biến Python là số bản sao thật; điều cần xem xét là **vùng nhớ có bị nhân bản không** và **ai còn giữ quyền truy cập**.

## 4. Zeroization: ghi đè byte array sau khi xử lý

**Zeroization** là hành động thay nội dung một vùng nhớ nhạy cảm bằng giá trị không còn chứa secret, thường là byte 0. Ý tưởng đơn giản: sau khi sử dụng xong, chương trình ghi đè buffer càng sớm càng tốt.

Một hàm Python minh họa:

```python
def wipe_owned_buffer(secret: bytearray) -> None:
    """Best-effort wipe vùng bytearray mà caller giao quyền sở hữu."""
    if not isinstance(secret, bytearray):
        raise TypeError("Expected an owned bytearray")
    for index in range(len(secret)):
        secret[index] = 0
```

Ví dụ:

```python
password_buf = bytearray(b"dummy-password-only-for-test")
wipe_owned_buffer(password_buf)
assert all(value == 0 for value in password_buf)
```

Hàm này chứng minh **nội dung logic của bytearray đã được thay**, nhưng **không chứng minh** không còn secret ở vùng nhớ khác. Runtime có thể có bản sao tạm, process dump có thể được tạo trước khi wipe, và CPU/cache/native library có thể giữ dữ liệu ngoài vùng quan sát của Python.

### 4.1. Dùng try/finally để wipe cả khi có lỗi

Đừng chỉ đặt `wipe()` ở cuối đường thành công:

```python
def process_owned_secret(owned_buf: bytearray) -> None:
    try:
        # Xử lý secret tại đây.
        if not owned_buf:
            raise ValueError("Empty secret")
        # Call KDF hoặc crypto API có thể ném exception.
    finally:
        wipe_owned_buffer(owned_buf)
```

`finally` chạy khi hàm hoàn tất bình thường hoặc phát sinh exception trong cùng luồng. Tuy nhiên, nó **không bảo đảm được chạy** khi tiến trình bị kill, mất điện, runtime crash hoặc kẻ tấn công chụp bộ nhớ giữa lúc hàm đang xử lý.

### 4.2. Wipe buffer mình sở hữu, không wipe dữ liệu dùng chung

Một thư viện có thể nhận buffer do caller quản lý; việc tự ý zeroize có thể làm hỏng dữ liệu mà caller còn cần. Hãy ghi rõ **ownership contract**:

```text
verify_password_with_owned_buffer(stored_hash, owned_password_buffer)

Hợp đồng:
  - Caller chuyển quyền sở hữu buffer cho hàm.
  - Hàm có thể sửa/ghi đè buffer.
  - Sau khi gọi, caller KHÔNG được tái sử dụng nội dung cũ.
  - Không chia sẻ buffer đồng thời giữa nhiều request/task.
```

Nếu một hàm nhận `bytes` hoặc `str` bất biến do framework cung cấp, **không thể hứa xóa vùng nhớ ban đầu**. Tốt hơn nên mô tả trung thực: có thể **giảm vòng đời và số bản sao**, không bảo đảm “xóa sạch khỏi RAM”.

## 5. Không phải thao tác nào cũng xóa dữ liệu gốc

| Thao tác | Điều thường xảy ra | Rủi ro hiểu nhầm |
| --- | --- | --- |
| `del secret` | Xóa một tham chiếu Python | Không ghi đè nội dung secret |
| `secret = None` | Gán lại biến | Secret có thể còn trong object khác hoặc vùng nhớ chưa tái sử dụng |
| `gc.collect()` | Yêu cầu garbage collector xử lý các đối tượng đủ điều kiện | Không phải lệnh zeroize, không bảo đảm mọi byte bị xóa |
| `bytes(bytearray_secret)` | Tạo bản sao bất biến | Bản sao không chịu tác động khi wipe bytearray |
| `str(secret)` / `repr(secret)` | Có thể tạo chuỗi mới chứa dữ liệu | Có thể rò qua log/exception/UI |
| `secret.decode("utf-8")` | Tạo `str` mới | Vùng string mới không wipe được bằng API chuẩn |
| `secret.hex()` / Base64 encoding | Sinh chuỗi/bytes biểu diễn mới | Nhân bản thông tin bí mật và có thể bị ghi log |
| `memoryview(secret)` | View chia sẻ storage nếu hỗ trợ | Release view không xóa storage; view còn tồn tại có thể giữ vùng nhớ |
| `bytearray.clear()` | Thay đổi kích thước còn 0 | Không nên dùng như cam kết ghi đè dữ liệu cũ; ưu tiên overwrite trước |
| `secret[:] = b"\\x00" * len(secret)` | Ghi các byte 0 vào buffer nếu cú pháp được dùng đúng | Cũng chỉ wipe **buffer này**, không các bản sao khác |

**Quan trọng:** bảng dùng chuỗi `b"\\x00"` để minh họa ký pháp byte 0. Trong code Python thực, `b"\x00"` là literal một byte 0; còn `b"\\x00"` chứa các ký tự backslash và chữ số, **không phải byte 0**. Tránh nhầm giữa hiển thị Markdown, JSON escape và dữ liệu binary.

## 6. Quy trình xác minh password bằng bytearray: ví dụ PBKDF2

Ví dụ sau minh họa việc **nhận một buffer có thể sửa do caller chuyển quyền sở hữu**, sử dụng nó để xác minh PBKDF2, rồi wipe buffer trong `finally`. PBKDF2 không phải lựa chọn mặc định tốt nhất cho mọi hệ thống; nếu có thể, ưu tiên **Argon2id** phù hợp yêu cầu và benchmark. PBKDF2 hữu ích để thấy rõ bước xử lý byte và lưu metadata.

### 6.1. Mẫu verify PBKDF2-HMAC-SHA256

```python
import hashlib
import hmac

ALLOWED_MIN_ITERATIONS = 100_000
ALLOWED_MAX_ITERATIONS = 2_000_000
EXPECTED_DIGEST_BYTES = 32


def wipe_owned_buffer(secret: bytearray) -> None:
    if not isinstance(secret, bytearray):
        raise TypeError("Expected an owned bytearray")
    for i in range(len(secret)):
        secret[i] = 0


def verify_pbkdf2_with_owned_buffer(
    password_buffer: bytearray,
    *,
    salt: bytes,
    iterations: int,
    stored_digest: bytes,
) -> bool:
    """
    XÁC MINH mật khẩu bằng tham số lịch sử.
    Hàm tiêu thụ và wipe password_buffer của caller trong mọi nhánh.
    """
    try:
        if not isinstance(password_buffer, bytearray):
            raise TypeError("Caller must transfer an owned bytearray")
        if not isinstance(iterations, int):
            return False
        if not ALLOWED_MIN_ITERATIONS <= iterations <= ALLOWED_MAX_ITERATIONS:
            return False
        if len(salt) != 16 or len(stored_digest) != EXPECTED_DIGEST_BYTES:
            return False

        # hashlib nhận đối tượng hỗ trợ buffer protocol.
        # Có thể tạo bản sao NATIVE bên trong thư viện; Python không quản lý.
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password_buffer,
            salt,
            iterations,
            dklen=EXPECTED_DIGEST_BYTES,
        )
        return hmac.compare_digest(candidate_digest, stored_digest)
    finally:
        if isinstance(password_buffer, bytearray):
            wipe_owned_buffer(password_buffer)
```

### 6.2. Tạo bản ghi kiểm thử và round-trip

```python
import secrets

salt = secrets.token_bytes(16)
iterations = 600_000  # Ví dụ giáo dục; cần chính sách và benchmark thực tế.
demo_password = b"demo-passphrase-for-test-only!"

expected_digest = hashlib.pbkdf2_hmac(
    "sha256", demo_password, salt, iterations, dklen=32
)

candidate_buf = bytearray(demo_password)
assert verify_pbkdf2_with_owned_buffer(
    candidate_buf,
    salt=salt,
    iterations=iterations,
    stored_digest=expected_digest,
)
assert all(x == 0 for x in candidate_buf)

wrong_buf = bytearray(b"wrong-password")
assert not verify_pbkdf2_with_owned_buffer(
    wrong_buf,
    salt=salt,
    iterations=iterations,
    stored_digest=expected_digest,
)
assert all(x == 0 for x in wrong_buf)
```

**Giới hạn trung thực của ví dụ:** `demo_password` là `bytes` bất biến chứa mật khẩu mô phỏng và vẫn tồn tại. `candidate_digest` cũng là một đối tượng `bytes` bất biến; phần triển khai OpenSSL/native có thể tạo bản sao của `password_buffer`. Bài kiểm thử **chỉ xác nhận bytearray do caller sở hữu đã bị ghi đè**, chứ không chứng minh mật khẩu đã biến mất hoàn toàn khỏi RAM.

Trong sản phẩm thật, cần giới hạn kích thước mật khẩu, rate limiting, concurrency và tham số iterations lấy từ metadata đáng tin. Đừng cho client tự khai iterations cực lớn để làm cạn CPU. Đừng so secret bằng vòng lặp dừng ở byte đầu khác; `hmac.compare_digest` giúp giảm rò rỉ theo nội dung ở bước so verifier, **không làm toàn bộ endpoint constant-time**.

## 7. Argon2id, bcrypt, scrypt và byte array: chú ý ranh giới thư viện

### 7.1. Argon2id thường là lựa chọn phù hợp cho password hashing mới

Một API như `argon2-cffi PasswordHasher` thường nhận `str` hoặc `bytes`. Nếu bạn đang giữ mật khẩu trong `bytearray` mà API chỉ hỗ trợ `bytes`, việc gọi `bytes(buffer)` **tạo một bản sao bất biến**. Wipe bytearray sau đó **không xóa bản sao**, vì vậy không được quảng bá một lớp bọc `bytearray` quanh API `verify()` là “secure memory tuyệt đối”.

Ví dụ **minh họa điểm hạn chế**, không phải giải pháp xóa sạch mọi dấu vết:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

argon2_hasher = PasswordHasher()


def verify_argon2id_with_owned_buffer(
    stored_hash: str,
    password_buffer: bytearray,
) -> bool:
    try:
        # API thường cần bytes: tạo bản sao bất biến, không wipe được
        # bằng các thao tác bytearray Python thông thường.
        immutable_copy = bytes(password_buffer)
        try:
            return argon2_hasher.verify(stored_hash, immutable_copy)
        except (InvalidHashError, VerificationError):
            return False
    finally:
        wipe_owned_buffer(password_buffer)
```

Đoạn mã vẫn có lợi ở mức **wiping buffer do ứng dụng quản lý**, nhưng **chưa bảo đảm xóa `immutable_copy` hoặc bản sao ở native code**. Ngay cả khi hàm trả về, heap/string/request-body buffer có thể còn tồn tại. Nếu threat model đòi hỏi cam kết xóa vùng nhớ, cần giải pháp chuyên biệt có API và kiểm toán bảo mật phù hợp.

Các điểm đúng về password hashing:

- `stored_hash` Argon2id chứa metadata thuật toán, salt và cost (`m, t, p`) dưới dạng định dạng được thư viện hỗ trợ; không cần giữ mật khẩu rõ trong database.
- **Salt không phải secret**, có thể được lưu công khai cùng password verifier; không cần zeroize salt vì mục tiêu bảo mật.
- `verify()` phải dùng **salt và tham số lịch sử** đã lưu, không tự tạo salt mới.
- Nếu cần nâng cấp, chỉ `hash(password)` lại với **salt mới/cost mới sau verify thành công**, cập nhật database có điều kiện.
- Không giảm work factor chỉ để giảm thời gian password tồn tại trong RAM: việc đó làm suy yếu khả năng chống dò đoán offline.

### 7.2. bcrypt và giới hạn byte

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte đầu vào**, không phải 72 ký tự Unicode. Đối với passphrase có emoji hoặc dấu tiếng Việt, 72 byte có thể đạt đến khá nhanh.

```python
password_text = "🔒" * 19
encoded = password_text.encode("utf-8")

assert len(password_text) == 19
assert len(encoded) == 76
```

Mỗi lần gọi `encode()` có thể tạo `bytes` mới không wipe được; nếu đầu vào đang là `str`, bản thân chuỗi đó cũng tồn tại. Không cố giải quyết bằng cách **cắt byte im lặng**, vì hai mật khẩu khác nhau có thể bị xem là giống nhau. Với bcrypt mới, kiểm tra giới hạn đầu vào theo phiên bản thư viện, hoặc chọn Argon2id phù hợp nhu cầu. Với bcrypt legacy, cần xử lý tương thích 72-byte theo quy tắc đã dùng khi tạo.

### 7.3. scrypt và PBKDF2

`hashlib.scrypt` và `hashlib.pbkdf2_hmac` nhận dữ liệu kiểu bytes-like nên có thể giúp ứng dụng hạn chế một số chuyển đổi `str`/`bytes` không cần thiết. Tuy nhiên không nên suy ra rằng thư viện **không sao chép ở tầng native** hoặc luôn zeroize bộ nhớ bên trong.

Với cả hai:

1. Sinh **salt mới** bằng CSPRNG khi **tạo password hash**.
2. Lưu salt, thuật toán, work factor/`N,r,p` hoặc iterations cùng verifier.
3. Khi verify, dùng **salt và tham số lịch sử**, không sinh salt mới.
4. Giới hạn số task KDF đồng thời và chi phí CPU/RAM theo benchmark.
5. Wipe buffer mật khẩu do ứng dụng sở hữu trong `finally`, hiểu rằng các bản sao khác vẫn có thể tồn tại.

### 7.4. Pepper nằm ngoài password database

Nếu kiến trúc có **pepper**, đó là secret được bảo vệ riêng, thường trong secret manager/KMS/HSM. Salt công khai và pepper bí mật có vai trò khác nhau.

Đừng tải pepper về rồi lưu vô hạn trong một biến global dạng string chỉ vì tiện. Cân nhắc các API KMS/HSM thực hiện thao tác mật mã mà không xuất khóa bí mật, phiên bản khóa, phân quyền và thời gian sống cache có kiểm soát. Không vô hiệu bước pepper khi KMS lỗi. Đồng thời, đừng wipe **buffer dùng chung của KMS client** một cách không có hợp đồng sở hữu, khiến request khác sử dụng secret bị hỏng.

## 8. Java: byte[] và char[] có thể được ghi đè, String thì không

Trong Java, `String` bất biến; password xuất hiện dưới dạng `String` có thể tồn tại lâu ngoài khả năng ghi đè trực tiếp. Một số API có thể nhận `char[]` để ứng dụng xóa sau khi dùng; nếu thuật toán cần UTF-8, sẽ phát sinh bước chuyển sang `byte[]` cần quản lý riêng.

### 8.1. Ví dụ xóa vùng byte do mình sở hữu

```java
import java.util.Arrays;

public final class SecretBufferDemo {
    static void consumeOwnedSecret(byte[] passwordBytes) {
        try {
            // Truyền tới API crypto phù hợp, tránh tạo String ở đây.
            // verifyPassword(passwordBytes);
        } finally {
            Arrays.fill(passwordBytes, (byte) 0);
        }
    }
}
```

`Arrays.fill` thay nội dung mảng hiện tại; **không xóa các bản sao** được tạo trước đó hoặc bên trong API khác. `byte[]` phải được caller chuyển giao quyền sở hữu rõ ràng để không vô tình sửa một buffer dùng chung.

### 8.2. Khi dùng char[] và PBKDF2

```java
import java.util.Arrays;
import javax.crypto.spec.PBEKeySpec;

char[] password = new char[] {'d','e','m','o','-','1','2','3'};
PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, 256);
try {
    // SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
    //     .generateSecret(spec).getEncoded();
} finally {
    spec.clearPassword();
    Arrays.fill(password, '\0');
}
```

Trong ví dụ này, `salt` và `iterations` là metadata được quản lý bên ngoài; snippet mô tả vòng đời mảng, **không phải một chương trình đầy đủ**. `PBEKeySpec` có thể lưu bản sao nội bộ và `clearPassword()` làm sạch password trong spec theo hợp đồng API. Tuy vậy, provider có thể sinh key/digest ở các mảng khác cần xử lý riêng; một lời gọi `clearPassword()` không chứng minh toàn JVM đã không còn secret.

Với Unicode, `char[]` chứa **UTF-16 code units**, không tự đồng nghĩa với `byte[]` UTF-8. Đừng tự ép mỗi `char` thành một `byte` vì sẽ hỏng emoji và ký tự ngoài ASCII. Sử dụng API mã hóa/chuẩn hóa thống nhất, kiểm thử dữ liệu đa ngôn ngữ và các đường lỗi.

## 9. Node.js: Buffer có thể wipe, nhưng String và bản sao vẫn là vấn đề

Node.js cung cấp `Buffer` như một vùng byte có thể sửa. Nếu Buffer chứa secret và không còn được cần đến, có thể gọi `fill(0)`. Tuy nhiên nhiều API JavaScript, JSON parser và framework biểu diễn password dưới dạng **string bất biến** trước khi chuyển sang Buffer.

```javascript
function handleOwnedPasswordBuffer(passwordBuffer) {
  if (!Buffer.isBuffer(passwordBuffer)) {
    throw new TypeError("Expected Buffer");
  }
  try {
    // Pass Buffer to a supported crypto API.
    // Avoid console.log(passwordBuffer) or .toString().
  } finally {
    passwordBuffer.fill(0);
  }
}

const testPassword = Buffer.from("demo-only", "utf8");
handleOwnedPasswordBuffer(testPassword);
console.assert(testPassword.every((b) => b === 0));
```

Lưu ý:

- `Buffer.alloc(size)` tạo buffer được khởi tạo bằng byte 0; đừng dùng `Buffer.allocUnsafe(size)` rồi vô tình xuất nội dung chưa được ghi đè đầy đủ. `allocUnsafe` có thể chứa dữ liệu cũ; chỉ dùng khi hiểu và kiểm soát khởi tạo toàn bộ buffer.
- `buffer.subarray(...)` và `buffer.slice(...)` trong Node Buffer thường tạo **view chia sẻ vùng nhớ**; wipe vùng gốc ảnh hưởng view đang trỏ tới cùng byte. Cần kiểm tra semantics của API/phiên bản.
- `Buffer.from(otherBuffer)` tạo một buffer riêng; wipe nguồn **không wipe bản sao**.
- `buffer.toString("utf8")` tạo string bất biến; không dùng cho secret trừ khi giao diện bắt buộc và hiểu bản sao phát sinh.
- Runtime GC và các native addons có thể giữ những vùng nhớ mà `fill(0)` không bao phủ.

## 10. Giảm số bản sao và thời gian sống của secret

Một chính sách an toàn không bắt đầu bằng “dùng bytearray ở mọi nơi”, mà bằng câu hỏi: **secret có được đưa vào tiến trình/tầng này một cách cần thiết không?**

### 10.1. Tại biên HTTP

- Dùng **TLS/HTTPS**; không gửi mật khẩu ở URL, header analytics hay query string.
- Tắt hoặc redact **request-body logging** trên endpoint login, register, change password và password reset.
- Giới hạn kích thước body và độ dài password trước khi chạy KDF.
- Không ghi password vào middleware trace, exception context, error telemetry, request replay tool hoặc hệ thống support.
- Tránh tạo nhiều bản sao từ `json.dumps(request)`, `repr(form)`, debug snapshots hoặc việc nối chuỗi để “kiểm tra input”.

### 10.2. Trong logic ứng dụng

- Giữ mật khẩu trong phạm vi hàm **ngắn nhất có thể**; không để trong object singleton, cache lâu dài, queue message, cơ sở dữ liệu, event bus hoặc biến global.
- Không lưu password trong closure, task async hoặc callback sau khi việc verify hoàn tất.
- Nếu API cho phép truyền bytes-like/memoryview mà không sao chép, có thể giảm bản sao; **không đánh đổi việc dùng thư viện mật mã đúng cách chỉ để tránh một copy**.
- Wipe những buffer có quyền sở hữu rõ ràng trong `finally`; không trả buffer gốc sang nhiều caller rồi kỳ vọng một hàm có thể xóa tất cả.
- Ghi event tối thiểu: `login_failed`, `auth_method`, `duration`, `account_key` (đã bảo vệ) — **không ghi secret**.

### 10.3. Trong tiến trình và hạ tầng

- Giới hạn quyền đọc bộ nhớ tiến trình, debugger và công cụ dump; phân quyền production nghiêm ngặt.
- Quản lý core dump/heap dump, thời hạn lưu, mã hóa và quyền truy cập; loại bỏ hoặc vô hiệu khi không cần.
- Cân nhắc giải pháp bảo vệ swap, hibernation và snapshot theo mô hình đe dọa.
- Không dùng secret environment variable hay file tạm một cách tùy tiện khi đã có KMS/secret manager phù hợp. Secret ở biến môi trường cũng có thể bị lộ qua crash/report/debug.
- Với khóa dài hạn có yêu cầu cao, xem xét vùng nhớ khóa trang, allocator bảo mật hoặc HSM **sau khi đánh giá tính khả thi và cam kết cụ thể của nền tảng**.

**Giới hạn lớn:** khi kẻ tấn công có quyền thực thi code trong chính tiến trình xác minh, họ có thể chặn secret **trước khi wipe**. Bảo vệ bytearray không thay thế sandboxing, vá lỗ hổng RCE, phân quyền dịch vụ và giám sát.

## 11. Byte array và Unicode: đừng làm thay đổi mật khẩu khi encode

Một password được người dùng chọn là chuỗi ký tự có thể chứa dấu tiếng Việt, emoji, whitespace và ký tự tổ hợp. KDF thực tế xử lý bytes, nên ứng dụng cần định nghĩa **input policy**.

```text
Client input (Unicode)
    -> parse theo encoding xác định
    -> nếu có normalization, áp chính sách rõ ràng (ví dụ NFC)
    -> encode UTF-8 strict
    -> password bytes
    -> KDF verify/hash
```

Chú ý:

- Không tự `trim()`, `lower()`, `casefold()` hoặc xóa dấu trước khi hash: điều này làm các mật khẩu khác nhau trở thành giống nhau.
- `"é"` có thể biểu diễn bằng U+00E9 hoặc U+0065 U+0301. Nếu hệ thống chọn NFC, phải áp **nhất quán** khi tạo và verify hash.
- Với **hash legacy**, giữ đúng input policy lịch sử; không tự thử hàng loạt biến thể normalization đến khi một cách verify đúng, vì có thể tăng acceptance và tải KDF.
- Giới hạn theo **byte UTF-8** khi liên quan chi phí hay giới hạn thuật toán; số code point, code unit và ký tự hiển thị không đồng nghĩa.
- Không dùng `errors="ignore"` hoặc `errors="replace"` khi encode mật khẩu: chúng có thể **âm thầm biến đổi secret**.

Ví dụ:

```python
import unicodedata

def encode_password_under_policy(password: str) -> bytearray:
    # Chỉ minh họa encoding; tạo thêm bytes tạm mà Python không wipe được.
    normalized = unicodedata.normalize("NFC", password)
    return bytearray(normalized.encode("utf-8", "strict"))

owned = encode_password_under_policy("Cà phê 🔒")
try:
    # Chỉ dùng với crypto API chấp nhận buffer protocol.
    pass
finally:
    wipe_owned_buffer(owned)
```

Mặc dù bytearray cuối đã được wipe, `password` gốc, `normalized` và `bytes` trung gian có thể còn tồn tại. Đây là minh chứng rõ ràng vì sao **bọc một chuỗi đã được tạo sẵn vào bytearray không thể xóa lịch sử bản sao**.

## 12. Secret nào cần wipe? Phân biệt password, salt, verifier, pepper và token

| Dữ liệu | Có phải bí mật không? | Lưu trữ điển hình | Cách quản lý bộ nhớ |
| --- | --- | --- | --- |
| **Password ứng viên** | Có | Chỉ tồn tại tạm khi tạo/verify hash | Tránh log/copy, phạm vi sống ngắn, wipe owned buffer best-effort |
| **Salt** | Không | Lưu cùng hash hoặc metadata | CSPRNG cho mỗi hash mới; không cần giấu/wipe vì mục tiêu bảo mật |
| **Password hash/verifier** | Không là mật khẩu rõ, nhưng dữ liệu nhạy cảm | Database, có cost/salt | Bảo vệ truy cập và backup; không đưa vào log tùy tiện, tránh lộ giúp offline guessing |
| **Pepper** | Có | Secret manager/KMS/HSM ngoài database | Giới hạn quyền và thời gian sống, tránh bản sao, dùng API bảo vệ khóa |
| **Reset token** | Có, bearer secret có hạn | Gửi cho chủ tài khoản, server lưu digest của token mạnh | Tránh log/URL leak, TTL, dùng một lần, wipe buffer nếu có thể |
| **Recovery code MFA** | Có, thường một lần | Hiển thị cho chủ tài khoản; server lưu digest/HMAC của code entropy cao | Không hiển thị lại, chống replay, bảo vệ buffer và luồng |
| **Session token/cookie** | Có | Cookie an toàn / kho phiên | Không log, hạn sống/thu hồi, tránh lộ trong client storage |
| **KDF output/digest trong RAM** | Có thể hữu ích cho kẻ tấn công | Dữ liệu tạm của verify hoặc lưu verifier | Tránh log/copy; wipe nếu API cho phép, nhưng không nhầm với password gốc |

### 12.1. Vì sao salt không cần bí mật?

Kẻ tấn công có bản sao database có thể biết salt và tham số cost, nhưng vẫn phải thử từng mật khẩu ứng viên qua Argon2id, bcrypt, scrypt hoặc PBKDF2. Salt riêng giúp tránh so khớp hash trùng và bảng tính trước dùng chung; **work factor** mới làm mỗi phép thử tốn chi phí.

Không nên coi việc “giấu salt trong bytearray” là mục tiêu chính. Nếu cần thêm bí mật ngoài database, đó là **pepper**, có chính sách quản lý khóa khác.

### 12.2. Vì sao không dùng SHA-256 trực tiếp cho password?

`SHA256(password)` tạo hash rất nhanh. Dù code có wipe password buffer, kẻ tấn công lấy database vẫn có thể đoán nhiều ứng viên nhanh. Wipe RAM không thay thế **password hashing chuyên dụng**.

Ngược lại, với **reset token 256 bit từ CSPRNG**, lưu `SHA256(token)` có thể phù hợp vì token nguồn đã có entropy cao, miễn là có TTL, một lần sử dụng và bảo vệ kênh phân phối. Không suy từ đó rằng mật khẩu do con người chọn có entropy tương tự.

## 13. Kiểm thử zeroization: kiểm tra đúng thứ có thể kiểm tra

Một unit test có thể xác minh buffer được ghi đè sau khi hàm kết thúc, kể cả khi xảy ra exception. Nhưng unit test đó **không thể chứng minh** không còn bản sao trong heap, swap, native code hay bản chụp bộ nhớ.

### 13.1. Test nội dung bytearray và memoryview

```python
def test_wipe_overwrites_owned_buffer_and_view():
    secret = bytearray(b"test-secret")
    view = memoryview(secret)
    try:
        wipe_owned_buffer(secret)
        assert all(value == 0 for value in secret)
        assert all(value == 0 for value in view)
    finally:
        view.release()
```

### 13.2. Test wipe khi xử lý lỗi

```python
import pytest


def wipe_even_on_failure(secret: bytearray) -> None:
    try:
        raise RuntimeError("Test failure - no secret in message")
    finally:
        wipe_owned_buffer(secret)


def test_wipe_runs_on_exception():
    owned = bytearray(b"not-a-real-password")
    with pytest.raises(RuntimeError):
        wipe_even_on_failure(owned)
    assert all(value == 0 for value in owned)
```

### 13.3. Test bản sao không bị wipe theo

```python
def test_wiping_one_buffer_does_not_wipe_a_copy():
    original = bytearray(b"dummy-secret")
    copied = bytes(original)

    wipe_owned_buffer(original)
    assert all(x == 0 for x in original)
    assert copied == b"dummy-secret"  # Bản sao vẫn còn.
```

Đây là **một test cảnh báo**, không phải một cách thao tác với mật khẩu người dùng thật. Nó cố tình chứng minh giới hạn thiết kế thay vì đánh lừa người đọc rằng zeroization đã hoàn tất.

### 13.4. Các test khác đáng chạy

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| MEM-01 | Verify đúng với buffer do caller sở hữu | Verify theo KDF/salt/cost lịch sử, owned buffer bị wipe trong `finally` |
| MEM-02 | Verify sai | Không cấp session, buffer bị wipe |
| MEM-03 | KDF ném exception | Không log secret; best-effort wipe vẫn chạy |
| MEM-04 | `memoryview` đang tham chiếu buffer | View thấy byte đã thay khi buffer được ghi đè |
| MEM-05 | `bytes(buf)` được tạo trước wipe | Bản sao **không** biến mất theo; test phải ghi nhận giới hạn |
| MEM-06 | Input Unicode có dấu/emoji | Xử lý nhất quán UTF-8 policy, không cắt/truncate vô ý |
| MEM-07 | bcrypt input vượt 72 byte | Xử lý theo phiên bản/chính sách, không âm thầm cắt trong đăng ký mới |
| MEM-08 | Legacy hash dùng policy UTF-8 cũ | Verify theo quy tắc lịch sử, không tự chuẩn hóa khác |
| MEM-09 | Đăng nhập từ hai request đồng thời | Không chia sẻ/wipe một buffer giữa hai request |
| MEM-10 | Password reset/đổi mật khẩu | Hash mới với salt/cost hiện tại, không gửi secret vào log |
| MEM-11 | Middleware ghi request | Các trường password/OTP/token bị loại/redact đúng |
| MEM-12 | Error handler và telemetry | Không lộ chuỗi, bytes, hex hoặc `repr` của secret |
| MEM-13 | Rate limiter/KDF quota đầy | Không tiếp tục KDF vô hạn; buffer của request bị từ chối được giải phóng phù hợp |
| MEM-14 | Core dump/heap dump ở môi trường kiểm thử | Chính sách chặn/giới hạn và bảo vệ artifact chẩn đoán được thực thi |
| MEM-15 | Pepper/KMS lỗi | Không bỏ qua bước bảo vệ; secret local không bị giữ quá hạn |
| MEM-16 | Đăng nhập có MFA chưa hoàn tất | Không cấp session đầy đủ dù password verify đã đúng |
| MEM-17 | Rehash chạy đồng thời với password change | Không ghi đè mật khẩu mới; KDF vẫn kiểm soát tài nguyên |
| MEM-18 | Thêm tracing ở production | Không vô tình mở ghi body/password ở log |

**Không dùng mật khẩu thật để tạo heap dump hay tìm chuỗi trong memory**. Nếu tổ chức phải kiểm thử khả năng lộ memory theo threat model, thực hiện trên môi trường được phép, dữ liệu mô phỏng và quy trình bảo vệ/chấm dứt bản dump.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm/sai | Sửa như thế nào |
| --- | --- | --- |
| “`bytearray` là secure memory nên password đã biến mất” | Runtime, framework và native code có thể giữ bản sao | Nêu rõ best-effort zeroization; giảm lifetime/copies và bảo vệ hạ tầng |
| Chỉ gọi `del` hoặc `gc.collect()` | Không ghi đè dữ liệu | Wipe buffer thuộc quyền sở hữu, không hứa wipe toàn heap |
| Dùng `bytes(buf)` rồi tưởng wipe `buf` đã wipe tất cả | Bản sao immutable vẫn còn | Giảm chuyển đổi, nhận diện ranh giới API |
| Wipe buffer trước khi KDF xong | KDF đọc input đã bị thay hoặc dữ liệu race | Giao quyền sở hữu rõ, chỉ wipe sau use trong `finally` |
| Chia sẻ một bytearray secret giữa nhiều request | Request A có thể wipe khi B đang dùng | Buffer riêng từng request, không dùng global mutable secret |
| Chuyển buffer thành `str` để log/debug | Tạo bản sao immutable và lộ mật khẩu | Không log secret, log mã lỗi/sự kiện tối thiểu |
| Lưu password trong cache/queue/event bus | Secret sống lâu và tăng bề mặt lộ | Chỉ truyền outcome/ID hoặc claim đã xác minh |
| Tắt TLS vì “server dùng bytearray an toàn” | Secret lộ trên đường truyền | Bắt buộc HTTPS/TLS |
| Lưu `SHA256(password)` và wipe RAM | Dễ bị đoán từ dump ngoại tuyến | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost |
| Dùng salt cố định rồi “giấu” trong mảng byte | Hash trùng và giảm lợi ích salt | Salt CSPRNG riêng mỗi hash, lưu công khai |
| Dùng `Buffer.allocUnsafe` rồi gửi ra ngoài | Có thể lộ dữ liệu RAM chưa khởi tạo | Khởi tạo đầy đủ, ưu tiên `Buffer.alloc` |
| Bỏ MFA khi verify password đúng | Mất lớp xác thực bổ sung | Chỉ cấp full session sau MFA/chính sách |
| Bỏ qua pepper nếu KMS không sẵn | Hạ bảo vệ xác thực | Xử lý lỗi an toàn, không fallback yếu hơn |
| Heap dump được upload vào ticket không kiểm soát | Có thể chứa secret/session/token | Giới hạn thu thập, phân quyền và xóa artifact theo policy |

## 15. Case study: ứng dụng đã dùng bytearray nhưng vẫn làm lộ mật khẩu

Một dịch vụ xác thực xử lý:

```python
# PHẢN VÍ DỤ: không dùng cho password thật.
def login(request):
    password = request.json["password"]      # str do framework tạo.
    logger.debug("Login request: %r", request.json)

    password_buffer = bytearray(password.encode("utf-8"))
    success = verify_password(bytes(password_buffer))
    wipe_owned_buffer(password_buffer)

    if success:
        return create_full_session()
    return unauthorized()
```

Nhóm phát triển nói: “Mật khẩu được đưa vào bytearray và đã xóa; vậy không còn rủi ro secret trong RAM”.

### Phân tích từng vấn đề

1. `logger.debug(request.json)` có thể lưu **toàn bộ mật khẩu rõ**, đặc biệt nếu log collector hoặc tracing đưa sự kiện ra hạ tầng khác.
2. `password` là `str` bất biến do framework tạo; application-level wipe không thể xóa nội dung của string theo API Python chuẩn.
3. `password.encode("utf-8")` tạo `bytes` tạm; `bytearray(...)` tạo buffer riêng; `bytes(password_buffer)` lại tạo thêm **bản sao immutable**.
4. Nếu `verify_password` ném exception, `wipe_owned_buffer` **không được chạy** vì thiếu `try/finally`.
5. Không có giới hạn request, rate limit hoặc concurrency KDF: bot có thể khiến máy chủ tốn tài nguyên.
6. `create_full_session()` ngay sau password verify có thể là bypass nếu tài khoản yêu cầu MFA.
7. Không thấy cơ chế chọn salt/cost lịch sử hay cách chuyển password policy Unicode; việc tự encode không chứng minh verify đúng mọi trường hợp.

### Hướng sửa

- Loại bỏ việc ghi request body/password khỏi log và telemetry; bổ sung bộ lọc redaction theo endpoint.
- Giới hạn body, mật khẩu và số tác vụ KDF trước khi bắt đầu verify.
- Tránh bản sao không cần thiết, nhưng không đánh đổi API Argon2id đáng tin chỉ để giảm một `bytes` copy.
- Nếu có owned mutable buffer, wipe trong `finally` và ghi nhận giới hạn của runtime.
- Gọi verify với hash/salt/cost đã lưu; xử lý thuật toán legacy và Unicode policy rõ ràng.
- Chỉ tạo session đầy đủ **sau khi MFA và chính sách tài khoản hoàn tất**, dùng error message chung tránh liệt kê tài khoản.
- Kiểm tra chính sách crash dump, heap dump và tracing ở production.

### Câu hỏi thảo luận

1. Vì sao wipe một bytearray không xóa được `password` dạng `str` đã có từ framework?
2. Khi gọi `bytes(password_buffer)`, vùng nhớ nào còn giữ secret sau khi wipe buffer gốc?
3. Vì sao `del`, `gc.collect()` và `view.release()` không tương đương zeroization?
4. Khi runtime có native extension, ai có trách nhiệm bảo vệ bản sao nằm ngoài Python heap?
5. Tại sao log request body có thể nghiêm trọng hơn việc giữ một buffer vài mili giây?
6. Secret nào nên quản lý trong KMS/HSM thay vì đưa vào biến global?
7. Vì sao mã có thể dùng Argon2id đúng nhưng vẫn dễ bị tấn công credential stuffing qua API?
8. Khi nào cần rehash hash cũ và vì sao việc đó không đòi giải mã password hash?

## 16. Checklist triển khai

- [ ] Xác định các điểm nhập/xuất của password, pepper, token và khóa; vẽ luồng dữ liệu bộ nhớ.
- [ ] Tránh lưu password rõ, password-equivalent secret trong database, cache, message queue, log hoặc analytics.
- [ ] Giảm lifetime và số bản sao; không chuyển `str`/`bytes`/hex/Base64 một cách không cần thiết.
- [ ] Phân biệt vùng byte mutable mình sở hữu với reference/view/bản sao bất biến.
- [ ] Dùng `try/finally` để ghi đè owned bytearray/Buffer/byte[] trong những đường có thể.
- [ ] Không hứa zeroization xóa mọi bản sao do GC, runtime, native library, swap hoặc dump.
- [ ] Có chính sách quyền truy cập/chẩn đoán cho heap dump, core dump, debugger và snapshot.
- [ ] Không truyền secret qua URL, HTTP không TLS, log, lỗi hoặc exception message.
- [ ] Input Unicode/UTF-8 và độ dài byte được xử lý nhất quán theo policy, không tự cắt bí mật.
- [ ] Password hash dùng Argon2id/bcrypt/scrypt/PBKDF2 phù hợp, salt mới mỗi hash và work factor đã benchmark.
- [ ] Xác minh dùng salt/cost lịch sử, không tự sinh salt mới; rehash chỉ sau verify thành công.
- [ ] Pepper và khóa dài hạn được bảo vệ theo chính sách quản lý secret ngoài database.
- [ ] Có rate limiting, slot KDF, thông báo chung, MFA/step-up và session revocation.
- [ ] Test wipe khi thành công/lỗi, copy vs view, Unicode, legacy, concurrency và log redaction.
- [ ] Không dùng real passwords trong dump/test và không tuyên bố bảo mật cao hơn bằng chứng có được.

### Câu hỏi tự kiểm tra

1. Vì sao `str` và `bytes` trong Python không dễ zeroize?
2. Một `memoryview` khác gì với bản sao `bytes(buffer)` khi buffer gốc bị wipe?
3. `try/finally` giúp gì, và vì sao vẫn không đảm bảo wipe khi process bị kill?
4. Vì sao secret có thể tồn tại trong RAM ngay cả khi tất cả các biến Python được `del`?
5. `char[]` của Java chứa UTF-16 hay UTF-8? Điều đó liên quan gì đến password emoji?
6. Vì sao không dùng `Buffer.allocUnsafe` cho dữ liệu có thể xuất ra client?
7. Salt và pepper khác nhau ra sao về tính bí mật và quản lý bộ nhớ?
8. Có nên dùng SHA-256 trực tiếp để lưu password nếu đã wipe RAM cẩn thận không?
9. Tại sao giới hạn byte của bcrypt cần được xem xét trước khi hash Unicode?
10. Vì sao zeroization không thay thế TLS, MFA, rate limit và kiểm soát quyền đọc process memory?

**Điểm cần nhớ:** **byte array cho phép ứng dụng ghi đè một vùng nhớ mà nó sở hữu**, giúp giảm thời gian secret tồn tại trong vùng đó. Nhưng `bytearray`, `byte[]` hay Node `Buffer` **không cam kết xóa mọi bản sao** trong string bất biến, thư viện native, GC, swap hoặc heap dump. Bảo vệ tốt cần giảm bản sao và log, giữ dữ liệu sống ngắn, dùng TLS/quyền hệ thống, quản lý KMS/pepper, đồng thời tiếp tục lưu mật khẩu bằng **Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor phù hợp**, rate limiting, MFA và quản lý phiên.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing, salt, pepper, work factor và quản lý verifier.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời secret, hạn chế truy cập, xử lý sự cố và bảo vệ bộ nhớ theo mô hình rủi ro.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — không ghi secret vào log, bảo vệ sự kiện xác thực.
- Python, [Built-in Types: bytearray, bytes, memoryview](https://docs.python.org/3/library/stdtypes.html#binary-sequence-types-bytes-bytearray-memoryview) — tính mutable và buffer semantics.
- Python, [hashlib.pbkdf2_hmac() và scrypt()](https://docs.python.org/3/library/hashlib.html) — KDF sử dụng salt/cost và dữ liệu bytes-like.
- Python, [hmac.compare_digest()](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — so verifier giảm rò rỉ timing theo nội dung.
- Oracle Java, [Arrays.fill](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html) và [PBEKeySpec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html) — xóa nội dung mảng và quản lý bản sao password ở Java.
- Node.js, [Buffer](https://nodejs.org/api/buffer.html) — mutable byte buffers, `fill`, `subarray` và `allocUnsafe`.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — bộ nhớ/chi phí Argon2id và tham số mật mã.
