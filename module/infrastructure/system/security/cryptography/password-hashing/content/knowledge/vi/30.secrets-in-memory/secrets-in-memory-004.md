# Memory clearing: giảm thời gian tồn tại của secret trong bộ nhớ

## 1. Memory clearing là gì và giải quyết vấn đề nào?

**Memory clearing** là quá trình chủ động làm mất hiệu lực hoặc ghi đè **nội dung bộ nhớ có chứa bí mật** khi ứng dụng không còn cần dùng chúng. Trong bảo mật, thao tác ghi đè có chủ đích thường được gọi là **zeroization**, **secure wipe** hoặc **explicit memory clearing**. Ví dụ: ghi các byte `0x00` vào vùng RAM chứa mật khẩu vừa nhận trước khi trả buffer ấy về cho bộ cấp phát bộ nhớ.

Mục tiêu là **giảm thời gian và số vị trí mà secret còn có thể bị đọc**, từ đó giảm một phần nguy cơ khi đối thủ thu được heap dump, crash dump, vùng nhớ tái sử dụng, hoặc một lỗ hổng đọc bộ nhớ. Đây là **biện pháp giảm thiểu**, không phải phép bảo đảm mọi bản sao bí mật đều biến mất.

Bài **“Memory clearing”** thuộc chương **Secret và bộ nhớ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing và mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Trong ngữ cảnh đó, memory clearing giúp giới hạn thời gian tồn tại của **mật khẩu rõ, pepper, khóa HMAC, seed TOTP và recovery token** khi chúng đi qua bộ nhớ chương trình.

Sau bài này, bạn có thể:

- Phân biệt **giải phóng bộ nhớ, bỏ tham chiếu, garbage collection** và **ghi đè secret có chủ đích**.
- Giải thích threat model, điều zeroization làm được và những bản sao nó **không** kiểm soát được.
- Tránh để compiler loại bỏ lệnh xóa; chọn primitive phù hợp như `sodium_memzero`, `explicit_bzero` hoặc API tương đương.
- Hiểu các giới hạn khi làm việc với Python, Java, JavaScript, Rust và thư viện mật mã.
- Thiết kế luồng nhận mật khẩu → KDF verify → xóa buffer tạm → quyết định phiên với giới hạn sống ngắn.
- Kiểm thử hành vi xóa trên đường thành công, thất bại, exception và xử lý nhiều request đồng thời.

## 2. Những loại secret nào xuất hiện trong RAM?

Một ứng dụng xác thực không chỉ giữ mật khẩu đang được gõ. Có nhiều loại bí mật và thời hạn tồn tại khác nhau:

| Dữ liệu | Ví dụ nơi xuất hiện | Mục đích | Đặc điểm xử lý |
| --- | --- | --- | --- |
| **Mật khẩu dạng rõ** | Request body, form handler, buffer trước KDF. | Kiểm tra password hash hoặc tạo hash mới. | Giảm thời gian tồn tại; tránh lưu/log/copy; wipe buffer kiểm soát được sau khi dùng. |
| **Password KDF input trung gian** | Bytes UTF-8, buffer native, wrapper FFI. | Đầu vào của Argon2id/bcrypt/scrypt/PBKDF2. | Xác định thư viện có tạo bản sao và dọn vùng nhớ hay không. |
| **Pepper / khóa HMAC** | Bộ nhớ của worker sau khi lấy từ KMS/secret manager. | Bảo vệ thêm verifier hoặc tạo token digest. | Quản lý vòng đời khóa, hạn quyền, rotation; không thể xóa khi còn cần xử lý request. |
| **TOTP seed / authenticator secret** | Service MFA và cơ sở dữ liệu đã giải mã vào RAM. | Xác minh mã OTP. | Chỉ giải mã khi cần, giới hạn quyền và wipe các buffer điều khiển được. |
| **Recovery/reset token** | Link reset, request body, transaction recovery. | Cho phép hành động khôi phục có giới hạn. | Scope/TTL/single-use, không ghi log, giảm số bản sao. |
| **Session/access/refresh token** | Cookie parser, token signer, cache. | Duy trì phiên xác thực. | Không xem memory clearing là thay thế cho TTL, rotation và thu hồi token. |
| **Salt và password hash record** | Record lưu trong database, verifier. | Xác minh mật khẩu bằng thông số đã lưu. | Salt **không cần bí mật**; hash record vẫn là dữ liệu nhạy cảm phải bảo vệ. |

**Một nguyên tắc phân loại:** không phải mọi byte xuất hiện gần password đều cần xử lý như nhau. Salt là giá trị công khai trong password hash record, nhưng **mật khẩu rõ và pepper** là bí mật. Việc “wipe mọi thứ” có thể làm phức tạp ứng dụng mà không cải thiện nhiều nếu đường log vẫn thu toàn bộ request.

## 3. Mô hình đe dọa và phạm vi bảo vệ

Giả sử một dịch vụ vừa nhận password từ người dùng, thực hiện Argon2id verify rồi trả kết quả. Đối thủ có thể:

1. Khai thác lỗi **đọc vùng nhớ của một tiến trình** đang chạy.
2. Tiếp cận **core dump hoặc heap snapshot** do một sự cố/đợt debug tạo ra.
3. Lấy dữ liệu từ **swap, hibernation, crash-report infrastructure** hoặc môi trường ảo hóa được cấu hình không phù hợp.
4. Lạm dụng **logging, tracing, serialization hoặc thông báo exception** để đọc secret trước cả khi memory clearing diễn ra.
5. Có đặc quyền tương đương tài khoản dịch vụ và đọc **bộ nhớ đang sống**, kể cả khi ứng dụng chỉ giữ secret trong thời gian ngắn.

Đối với một số tình huống, giảm thời gian secret còn nằm trong bộ nhớ là hữu ích. Nhưng nếu đối thủ đã có quyền điều khiển tiến trình **đúng lúc mật khẩu đang được dùng**, zeroization sau đó **không thể làm kẻ tấn công quên những byte đã đọc được**.

```mermaid
flowchart TD
    A["TLS / request chứa password"] --> B["Framework parse body, tạo biến và buffer"]
    B --> C["Application kiểm tra đầu vào"]
    C --> D["KDF verifier sử dụng password"]
    D --> E["Wipe buffer do application kiểm soát"]
    E --> F["Giải phóng buffer / kết thúc request"]
    B --> G["Có thể có copy ở string, parser, proxy"]
    D --> H["Có thể có copy ở native library, FFI, registers"]
    G --> I["Không được bảo đảm xóa bởi wipe tại E"]
    H --> I
    B --> J["Log, trace, dump, swap nếu cấu hình không an toàn"]
    J --> I
```

**Ranh giới quan trọng:** xóa một buffer **chỉ** xóa những byte cụ thể trong buffer ấy, tại thời điểm xóa và theo ngữ nghĩa bộ nhớ của môi trường. Nó không tự tìm được mọi bản sao trong process khác, RAM của proxy, register CPU, bộ đệm của runtime hoặc snapshot đã được ghi ra đĩa.

### Memory clearing giúp gì?

- Giảm khả năng password còn trong vùng nhớ đã không còn sử dụng nhưng chưa bị ghi đè.
- Hạn chế một số kiểu lộ thông tin qua vùng heap/stack tái sử dụng, core dump được tạo **sau** khi wipe.
- Thể hiện một hợp đồng vòng đời rõ ràng: bí mật chỉ có mặt trong một scope có kiểm soát.
- Bổ sung cho bảo vệ process, quản lý dump, hạn quyền và bảo mật thư viện.

### Memory clearing không giải quyết gì?

- Không loại bỏ một secret đã bị **in ra log, gửi telemetry hoặc gửi cho đối thủ**.
- Không xóa được **bản sao immutable** ở nơi khác chỉ bằng wipe buffer hiện tại.
- Không làm password hash trong database khó đoán hơn khi bị lộ; đó là vai trò của KDF, salt và work factor.
- Không bảo vệ trước kẻ tấn công có khả năng đọc bộ nhớ **đúng lúc secret đang được xử lý**.
- Không mặc nhiên xóa được dữ liệu đã xuất hiện trong swap, backup, core dump, snapshot hoặc thiết bị khác.

## 4. Bốn thao tác rất dễ bị nhầm

| Thao tác | Điều thường xảy ra | Có chứng minh secret đã bị ghi đè? |
| --- | --- | --- |
| `reference = null`, `del variable` | Bỏ tham chiếu; đối tượng có thể được giải phóng sau đó. | **Không**. Nội dung cũ có thể vẫn nằm trong vùng nhớ. |
| `free(pointer)` / `delete object` | Trả quyền sở hữu bộ nhớ cho allocator hoặc runtime. | **Không** theo mặc định; buffer có thể được cấp lại. |
| Garbage collection (GC) | Thu hồi đối tượng không còn truy cập được khi runtime quyết định. | **Không**; thời điểm không xác định, đôi khi tạo thêm bản sao khi di chuyển đối tượng. |
| `memset(ptr, 0, n)` thông thường | Có ý định ghi zero vào buffer. | **Không chắc** nếu compiler thấy việc ghi không có tác dụng quan sát và tối ưu loại bỏ. |
| **Explicit secure wipe** | Dùng primitive được thiết kế để không bị compiler loại bỏ thao tác ghi. | Có thể bảo đảm tốt hơn cho **vùng nhớ được chỉ định**, không cho mọi bản sao ngoài vùng đó. |

Ví dụ C dễ gặp:

```c
/* VÍ DỤ KHÔNG ĐÚNG ĐỂ BẢO ĐẢM ZEROIZATION */
void handle_secret(void) {
    char secret[64];
    /* ... điền và sử dụng secret ... */
    memset(secret, 0, sizeof secret);
    /* không còn đọc secret */
}
```

Nếu compiler xác định `secret` không được đọc sau lệnh `memset`, nó có thể coi thao tác ghi chỉ để xóa là **dead store** và bỏ đi. Đó là lý do không thể chỉ nhìn source code thấy `memset` rồi kết luận dữ liệu chắc chắn đã bị ghi đè.

**Không dùng `volatile` tùy tiện rồi tự tin đã giải quyết vấn đề.** Compiler/ABI/platform có nhiều quy tắc khác nhau; nên chọn API wipe chuyên dụng đã được kiểm tra, thay vì tự chế mẹo bitwise, inline assembly hay một hàm băm của buffer.

## 5. Xóa secret trong ngôn ngữ native: C/C++

### Chọn primitive được thiết kế để không bị loại bỏ

| API / thư viện | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `sodium_memzero(ptr, len)` của libsodium | Xóa buffer có mục đích bảo mật, hạn chế compiler tối ưu bỏ. | Chỉ dùng với con trỏ hợp lệ và đúng số byte; kiểm tra cách cấp phát/ownership. |
| `explicit_bzero(ptr, len)` | API ghi zero có chủ đích trên một số hệ POSIX/BSD/Linux. | **Không** phải chuẩn C phổ quát; kiểm tra nền tảng/libc. |
| `SecureZeroMemory(ptr, len)` (Windows) | Primitive xóa vùng nhớ được thiết kế tránh một số tối ưu loại bỏ. | Chỉ áp dụng vùng nhớ được chỉ định; không xử lý bản sao ngoài buffer. |
| `memset_s` (nếu nền tảng hỗ trợ) | Hàm của tùy chọn Annex K, có ngữ nghĩa liên quan đến việc xóa bộ nhớ. | **Không** mặc định có ở mọi compiler/libc; kiểm tra kích thước và giá trị trả về. |
| API quản lý secret của thư viện mật mã | Có thể kết hợp cấp phát vùng nhớ bảo vệ và xóa khi giải phóng. | Đọc tài liệu của đúng phiên bản thư viện; không suy đoán mọi hàm KDF đều tự wipe input. |

**Lưu ý:** ngay cả các API wipe có bảo đảm chống tối ưu compiler vẫn không bảo đảm xóa **register**, bản sao trên stack khác, dữ liệu từng được swap, hay bản copy do thư viện khác tạo. Đây là giới hạn quan trọng được các tài liệu về `explicit_bzero` nêu rõ.

### Ví dụ C với libsodium

Đoạn mã minh họa buffer nhạy cảm do **caller** sở hữu. Nó không lấy password từ nguồn thực và không triển khai đăng nhập:

```c
#include <sodium.h>
#include <stddef.h>
#include <stdbool.h>

/* Hàm ứng dụng giả định; không có triển khai trong ví dụ này. */
extern bool load_secret_into(unsigned char *dst, size_t capacity);
extern bool use_secret_safely(const unsigned char *src, size_t length);

bool run_one_sensitive_operation(void) {
    if (sodium_init() < 0) {
        return false;
    }

    unsigned char secret[64] = {0};
    bool ok = false;

    /* Nếu nạp thất bại, vẫn đi qua đường wipe. */
    if (load_secret_into(secret, sizeof secret)) {
        ok = use_secret_safely(secret, sizeof secret);
    }

    sodium_memzero(secret, sizeof secret);
    return ok;
}
```

Ý tưởng cần nhớ:

1. Buffer phải có **quyền ghi** và `length` phải biểu thị đúng số byte đã cấp phát.
2. Dù thao tác sử dụng secret thành công hay thất bại, đường kết thúc vẫn gọi `sodium_memzero`.
3. Không có `return` sớm bỏ qua wipe; C++ có thể dùng RAII để dọn dẹp khi exception.
4. `load_secret_into` và `use_secret_safely` là **interface giả định**, không phải hàm của libsodium. Trong production phải xác định secret được lấy từ đâu, có bản sao ở đâu và chiều dài secret thực sự.
5. Ví dụ này dùng stack buffer, **không** bảo đảm những bản sao trong input source, callee, thư viện KDF hoặc register đã biến mất.

### Bộ cấp phát và vùng nhớ có bảo vệ

Một số thư viện cung cấp **guarded/secure memory allocation**, như `sodium_malloc`/`sodium_free`. Các vùng nhớ bảo vệ có thể dùng guard page/canary và cố gắng giảm rủi ro lộ qua swap. Tuy nhiên:

- `mlock`/`VirtualLock` có thể thất bại do quyền, giới hạn bộ nhớ khóa và cấu hình OS.
- Không phải mọi môi trường đều khóa trang thành công; kiểm tra **giá trị trả về** và quyết định rõ policy khi không thể khóa.
- Khóa trang không ngăn đọc bởi tiến trình có đủ quyền hoặc lỗ hổng đọc memory cùng process.
- Bộ cấp phát an toàn chỉ bảo vệ **buffer mà nó quản lý**; nếu ứng dụng gọi `strdup`, `std::string` hoặc copy sang thư viện khác, có thể tạo bản sao không được bảo vệ.
- Một số API cấp phát bảo vệ sẽ wipe khi free theo hợp đồng thư viện, nhưng **không được suy rộng** rằng `free` thông thường có cùng tính chất.

Mục tiêu là hạn chế **tập bản sao và thời gian sống**, không phải gắn một nhãn “secure memory” rồi bỏ kiểm soát khác.

## 6. Rust: ownership và zeroize

Rust giúp quản lý quyền sở hữu vùng nhớ tốt hơn một số mô hình C/C++, nhưng **ownership không đồng nghĩa với secure erase**. Khi một `Vec<u8>` rời scope, bộ nhớ được giải phóng; nếu không có thao tác zeroization, các byte cũ không nhất thiết đã bị ghi đè.

Crate `zeroize` cung cấp trait để xóa giá trị nhạy cảm. Kiểu `Zeroizing<T>` có thể áp dụng xóa khi rời scope theo cơ chế Drop.

```rust
use zeroize::Zeroizing;

// Hai hàm bên dưới là interface giả định của ứng dụng.
fn acquire_secret_bytes() -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    todo!("read through a controlled sensitive-input path")
}

fn consume_secret(_secret: &[u8]) -> Result<(), Box<dyn std::error::Error>> {
    todo!("call the audited cryptographic operation")
}

fn handle_secret() -> Result<(), Box<dyn std::error::Error>> {
    let secret = Zeroizing::new(acquire_secret_bytes()?);
    consume_secret(secret.as_slice())?;
    Ok(()) // Zeroizing<T> thực hiện zeroization khi Drop.
}
```

**Đây là đoạn minh họa cơ chế scope/Drop**, không có implementation cho đầu vào/cryptographic operation. Trong ứng dụng thực:

- Đánh giá chính xác kiểu nào hỗ trợ `Zeroize`, cách Drop hoạt động khi panic và các giới hạn trong trường hợp process bị terminate đột ngột.
- Tránh vô tình tạo `String`/bản sao `Vec` không được wrap; các bản sao ấy không được `Zeroizing<T>` bên ngoài xóa.
- Nếu thư viện nhận `&str`/FFI hoặc tạo copy ở phía native, wrapper không có quyền xóa vùng nhớ nội bộ.
- Khi compiler có thể đưa dữ liệu vào register, `zeroize` vẫn không có nghĩa xóa mọi bản sao trong CPU/hệ điều hành.
- Không để sensitive data xuất hiện trong `Debug`/`Display`, panic message, trace và log.

Crate/library cụ thể phải được kiểm tra theo **phiên bản đang dùng**, thay vì tuyên bố tất cả trường hợp có bảo đảm xóa tuyệt đối.

## 7. Python: bytearray chỉ là giảm thiểu mức tốt nhất có thể

Trong Python, `str` và `bytes` là **immutable**. Một chuỗi password tạo bởi HTTP parser, `input()` hay thư viện web thường tồn tại trong bộ nhớ runtime mà ứng dụng **không thể ghi đè trực tiếp bằng cách sửa một biến**.

Ví dụ sai:

```python
password = "sensitive-demo-only"
password = None   # Chỉ bỏ tham chiếu, không bảo đảm RAM được xóa.

raw = b"sensitive-demo-only"
del raw           # Không bảo đảm byte cũ biến mất khỏi heap.
```

Nếu bí mật thực sự được giữ **trong một buffer mutable** do code quản lý, có thể ghi đè buffer đó ở `finally`:

```python
import secrets


def best_effort_clear(buffer: bytearray) -> None:
    if type(buffer) is not bytearray:
        raise TypeError("expected_bytearray")
    buffer[:] = b"\x00" * len(buffer)


def demonstrate_limited_wipe() -> None:
    # 32 byte giả lập secret sinh cho demo, không phải password của người dùng.
    # secrets.token_bytes() tạo một immutable bytes tạm thời: đây là một
    # ví dụ cho thấy wrapper Python KHÔNG kiểm soát tất cả bản sao.
    secret = bytearray(secrets.token_bytes(32))
    try:
        view = memoryview(secret)
        # Trong ứng dụng thật, chuyển view tới một API đã được đánh giá
        # và bảo đảm hành vi không giữ hoặc sao chép dữ liệu vượt scope.
        assert len(view) == 32
        view.release()
    finally:
        best_effort_clear(secret)
        assert all(value == 0 for value in secret)  # Chỉ kiểm tra buffer này.
```

**Điểm quan trọng:**

- `bytearray` cho phép ghi đè **vùng byte mà nó sở hữu**, nhưng Python và thư viện native có thể đã tạo bản sao tạm, object headers, vùng nhớ copy khi chuyển đổi kiểu hoặc giá trị trong register.
- `bytes(secret)`, `secret.decode()`, `str(secret)`, `repr(secret)` có thể tạo bản sao immutable hoặc chuỗi chứa thông tin; tránh khi không cần thiết.
- `memoryview` có thể cho phép truy cập vào cùng buffer mà không copy tại bước tạo view, nhưng thư viện nhận view vẫn có thể copy; cần đọc API contract.
- Lệnh `assert` trong ví dụ chỉ kiểm tra **buffer do ứng dụng kiểm soát**. Nó không chứng minh không còn bản sao nào ở nơi khác.
- Nếu cần bảo đảm mạnh về xóa vùng nhớ, cân nhắc thư viện native có API secure buffer và đánh giá FFI thực tế; bản thân Python không cung cấp một cam kết zeroization end-to-end cho mọi `str`/KDF input.

### Với password KDF viết bằng Python

Đa số API KDF (ví dụ `argon2-cffi`, `hashlib.scrypt` hay wrapper PBKDF2) nhận `str` hoặc `bytes` và có thể phải chuyển dữ liệu qua biên Python/native. Vì vậy đừng tuyên bố:

> “Gọi `del password` sau `verify()` nghĩa là password đã bị xóa khỏi RAM.”

Điều có thể cam kết hợp lý hơn là **giảm scope**, không log/password caching, hạn chế bản sao trước khi gọi verifier, wipe những mutable buffers mà mình sở hữu và dựa vào tài liệu/đánh giá của thư viện cho phần bộ nhớ nội bộ.

## 8. Java, JavaScript và Node.js: hiểu phạm vi xóa

### Java: `char[]` so với `String`

Một mật khẩu trong Java nếu được giữ dưới dạng `char[]` có thể được xóa bằng `Arrays.fill`. Ví dụ:

```java
import java.util.Arrays;

class SecretScopeDemo {
    static void usePassword(char[] password) {
        // Pseudocode: gọi verifier/encoder đã được đánh giá.
        // Không tạo String(password) chỉ để tiện logging.
    }

    static void handle(char[] password) {
        try {
            usePassword(password);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

`String` là immutable và có thể được runtime giữ/copy theo cơ chế quản lý bộ nhớ. Nếu secret đã được chuyển sang `String`, **xóa `char[]` gốc không xóa `String`**. Tương tự, encoder, `ByteBuffer`, JNI hoặc thư viện hash có thể tạo thêm byte array tạm. `char[]` chỉ là **một cách giảm rủi ro** khi API cho phép kiểm soát buffer, không phải bảo đảm toàn hệ thống.

### Browser: `Uint8Array.fill(0)`

```javascript
const secretBytes = crypto.getRandomValues(new Uint8Array(32));
try {
  // Dùng với Web Crypto hoặc một API có hợp đồng xử lý bí mật rõ ràng.
  // Không chuyển secretBytes thành chuỗi, log hay telemetry.
} finally {
  secretBytes.fill(0);
}
```

Lệnh `fill(0)` ghi vào chính `Uint8Array` đó; **không xóa** chuỗi mật khẩu đã nằm trong input field, state của framework, clipboard, Web Crypto internal buffers, extension hoặc các bản sao `ArrayBuffer` đã tạo. Trong web app, chống XSS, hạn third-party scripts và không ghi form vào session replay có thể **quan trọng hơn** việc xóa một mảng sau khi dùng.

### Node.js: `Buffer.fill(0)`

```javascript
import { randomBytes } from "node:crypto";

const secret = randomBytes(32); // Token demo, không phải password thực.
try {
  // Xử lý bằng một API có quyền sở hữu và copy semantics đã được kiểm tra.
} finally {
  secret.fill(0); // Ghi zero vào Buffer này.
}
```

Đừng dùng `Buffer.allocUnsafe` để chứa secret trừ khi hiểu và kiểm soát rõ việc **khởi tạo toàn bộ vùng nhớ** trước khi sử dụng; vùng chưa khởi tạo có thể chứa dữ liệu cũ. `Buffer.from(...)`, `toString()`, chuyển sang JSON hoặc một số thao tác cắt/copy có thể tạo bản sao. Tính chất chia sẻ bộ nhớ của `slice`/`subarray` tùy kiểu/API và phiên bản, nên phải **kiểm tra thực tế**, không suy đoán rằng mọi view là một bản copy hoặc ngược lại.

**GC không phải công cụ xóa bí mật.** Với Java/JS/Python, coi wipe của mutable buffer là biện pháp best-effort, còn bảo vệ chính vẫn là **giữ dữ liệu ngắn, không tạo copy và không để đối thủ đọc được process**.

## 9. Bộ nhớ được khóa, swap, dump và snapshot

Nhiều sự cố không xảy ra trực tiếp trong heap khi request còn sống:

| Bề mặt | Secret có thể đi vào bằng cách nào? | Biện pháp giảm rủi ro |
| --- | --- | --- |
| **Swap/pagefile** | Trang bộ nhớ bị chuyển từ RAM sang đĩa. | Đánh giá memory locking, mã hóa swap, cấu hình OS; không coi `mlock` luôn thành công. |
| **Hibernation** | Hệ điều hành lưu trạng thái RAM xuống lưu trữ. | Đánh giá chính sách mã hóa đĩa/hibernate, môi trường triển khai và threat model. |
| **Core dump/crash dump** | Runtime/OS tạo bản chụp khi lỗi. | Hạn quyền, tắt hoặc giới hạn dump ở process nhạy cảm khi phù hợp, bảo vệ retention. |
| **Heap profiler/APM** | Công cụ quan sát thu object/stack/biến cục bộ. | Hạn chế capture payload/locals, phân quyền và lọc dữ liệu nhạy cảm. |
| **VM/container snapshot** | Hạ tầng sao chép trạng thái máy. | Bảo vệ snapshot và khóa, giới hạn quyền quản trị, xóa đúng quy trình. |
| **Clipboard/autofill** | Password được sao chép khỏi UI sang bộ nhớ ứng dụng khác. | Hướng dẫn password manager và xử lý clipboard phù hợp; không hứa clipboard luôn bị xóa. |
| **Proxy/WAF/TLS termination** | Hệ thống trung gian xử lý plaintext sau giải mã TLS. | Giới hạn logging/body capture và quyền process ở mỗi điểm kết thúc TLS. |

### Memory locking là gì?

`mlock` (POSIX) hoặc `VirtualLock` (Windows) có thể yêu cầu hệ điều hành **giữ một vùng trang bộ nhớ trong RAM** thay vì swap trong những điều kiện nhất định. Điều này hữu ích khi một khóa dài hạn cần được giữ trong bộ nhớ.

Nhưng:

- Không phải dịch vụ nào cũng có quyền hoặc memory-lock quota đủ lớn.
- Khóa **quá nhiều bộ nhớ** có thể ảnh hưởng vận hành và tạo nguy cơ cạn RAM.
- Không ngăn root/debugger có đủ quyền đọc process, cũng không thay thế bảo vệ core dumps.
- Page locking không đồng nghĩa các bản sao trên stack, trong thư viện hoặc shared buffer cũng được khóa.
- Khi unlock/free cần kiểm tra hợp đồng wipe của thư viện, không mặc định hệ điều hành sẽ xóa nội dung cho mình.

**Chính sách phù hợp là phân tầng:** đối với mật khẩu ngắn hạn của từng request, ưu tiên scope ngắn và không log; đối với pepper/private key giữ lâu hơn, có thể dùng secure allocation, cơ chế cô lập quy trình, memory lock và secret manager theo đánh giá rủi ro.

## 10. Thiết kế vòng đời mật khẩu trong luồng đăng nhập

Quy trình mật khẩu thường là nơi memory clearing dễ bị làm sai vì framework nhận **request body** trước khi ứng dụng kiểm soát biến:

```text
Browser/Client (password)
      |
      v
TLS endpoint, request parser, middleware
      |
      v
Validate type + bytes + rate limit
      |
      v
Find account + read password hash record
      |
      v
Password KDF verify (Argon2id / scrypt / bcrypt / PBKDF2)
      |
      +--> Wipe temporary input buffers under application ownership
      |
      v
Password matched? -> MFA / account policy -> session decision
```

### Các quyết định quan trọng

1. **Không lưu hoặc log request body** tại API gateway, reverse proxy, framework exception handler, APM hoặc error tracker.
2. **Kiểm tra độ dài/định dạng trước KDF** để tránh dữ liệu cực lớn làm tăng tài nguyên; nhưng không tùy tiện `trim` hay sửa password, vì làm thay đổi bí mật.
3. **Giới hạn số lượt KDF đang chạy** để giảm tải CPU/RAM. Argon2id và scrypt có memory cost cao; việc yêu cầu wipe không khiến KDF rẻ hơn.
4. **Verify** với salt/algorithm/cost của password hash record; **không** tạo hash mới với salt mới để so trực tiếp.
5. Nếu cần **rehash**, cần dùng password gốc vừa được xác minh **trước khi xóa** và tạo record có salt mới; cập nhật có điều kiện/CAS để tránh ghi đè thay đổi đồng thời.
6. Trong mọi nhánh **password sai, đúng, record lỗi hoặc exception**, giải phóng/wipe các buffer ứng dụng sở hữu càng sớm càng phù hợp.
7. **Mật khẩu đúng chưa phải phiên đầy đủ** khi MFA được yêu cầu. Không giữ plaintext password trong pending MFA hoặc session để dùng lại sau.

### Một phương án quản lý vòng đời

```mermaid
flowchart TD
    A["Nhận password vào vùng ứng dụng kiểm soát"] --> B["Validate + chống capture/log"]
    B --> C["KDF verify với record đã lưu"]
    C --> D{"Password khớp?"}
    D -- "Sai" --> E["Ghi metadata thất bại, không chứa secret"]
    D -- "Đúng" --> F{"Cần rehash ngay theo policy?"}
    F -- "Có" --> G["Tạo hash mới từ plaintext đang có, salt mới"]
    F -- "Không" --> H["Không cần plaintext nữa"]
    G --> H
    E --> I["Wipe buffer do app sở hữu"]
    H --> I
    I --> J["Kết thúc password stage; MFA và quyết định cấp phiên"]
```

Sơ đồ chỉ minh họa **ý định vòng đời**. Trong thực tế, biến kiểu `str` immutable, framework parser hoặc thư viện KDF có thể đã tạo bản sao, nên không thể tuyên bố sơ đồ bảo đảm xóa hết plaintext khỏi máy.

### KDF, salt và vùng nhớ nhạy cảm

- **Argon2id** sử dụng lượng bộ nhớ làm việc theo `m`, số vòng `t`, độ song song `p`. Dữ liệu ở vùng scratch có thể phụ thuộc password; việc thư viện xử lý và wipe vùng nhớ nội bộ phải được đánh giá theo implementation/version, không suy từ việc dùng “memory-hard”.
- **scrypt** cũng dùng bộ nhớ làm việc và tham số `N,r,p`; quản lý tài nguyên và vùng nhớ được tách khỏi memory clearing của password input.
- **bcrypt** và **PBKDF2** có những buffer/encoding và hành vi thư viện riêng. Không tự sửa binary/string input khi cố xóa password.
- **Salt** là giá trị độc lập, thường lưu cùng hash; không cần che giấu như plaintext password. **Pepper** là secret và cần vòng đời riêng, thường quản lý qua KMS/secret manager.
- Work factor càng cao không có nghĩa mọi secret được giữ trong RAM lâu hơn một cách an toàn; cần **benchmark tải và ngân sách bộ nhớ** cùng với threat model.

## 11. Memory clearing trong luồng đổi mật khẩu, recovery và MFA

### Khi đổi mật khẩu

Một request có thể chứa **mật khẩu hiện tại, mật khẩu mới, ô xác nhận**. Hệ thống có nguy cơ tạo **nhiều bản sao** khi validation:

1. Chỉ nhận những trường thật sự cần thiết và giới hạn request body; không log DTO.
2. Xác minh quyền đổi mật khẩu (reauthentication/MFA) theo chính sách.
3. Kiểm tra password mới với blocklist/history bằng verifier phù hợp; tránh lưu lại ứng viên và không dùng SHA-256 nhanh phụ trợ gắn với user.
4. Tạo password hash mới với KDF/cost hiện hành và salt mới.
5. Commit phiên bản có điều kiện, áp dụng chính sách phiên, thông báo an toàn.
6. Xóa các **mutable buffers kiểm soát được** của cả password cũ, password mới và confirmation trong đường `finally`; không hứa dọn hết những string immutable do framework tạo.

Đặc biệt: nếu password mới được dùng cho **history check** và **hash mới**, đừng wipe **trước** khi cả hai thao tác hoàn tất; tránh phải lấy lại mật khẩu, copy thêm hoặc cache tạm trong session.

### Khi khôi phục tài khoản

Recovery code, reset token và OTP là **bí mật xác thực**, cũng cần hạn chế bản sao. Nhưng khả năng chống chiếm tài khoản còn cần **entropy đủ, scope, TTL, tiêu thụ một lần và rate limit**. Wipe mã trong bộ nhớ không thể vô hiệu hóa một token bị lộ trong log hoặc bản chụp gửi cho bên thứ ba.

### Khi xử lý MFA

TOTP seed hoặc khóa HMAC có thể phải được đưa vào RAM để verify. Với ứng dụng hỗ trợ FIDO2/WebAuthn, private key của authenticator **không nên xuất hiện trên server**; server chủ yếu giữ public key và xác minh assertion theo giao thức. Phân biệt rõ hai kiến trúc để tránh áp dụng sai phương án lưu/wipe một shared secret không tồn tại.

## 12. Điều gì xảy ra khi exception, timeout hoặc process chết?

Tình huống thường gặp:

```text
receive secret -> call crypto library -> exception -> return 500
```

Nếu wipe chỉ nằm sau dòng gọi thư viện, exception có thể bỏ qua thao tác xóa. Thiết kế cần dọn dẹp qua `finally`/defer/RAII/Drop:

| Cơ chế | Ví dụ | Cần nhớ |
| --- | --- | --- |
| **C/C++** | Cleanup label, RAII/destructor dùng primitive secure wipe. | Tránh return sớm; xác định exception/longjmp và ownership. |
| **Rust** | `Zeroizing<T>`/Drop theo hợp đồng crate. | Không tự bảo đảm khi process terminate hoặc secret đã bị copy. |
| **Python** | `try ... finally` trên `bytearray`. | Không thể zeroize mọi `str`/immutable bytes do runtime giữ. |
| **Java** | `try ... finally` + `Arrays.fill(char[], '\0')`. | Thư viện có thể tạo String/byte[] copy; GC không bảo đảm xóa. |
| **JS/Node** | `try ... finally` + `Uint8Array.fill(0)`/`Buffer.fill(0)`. | Copy, string, engine heap và browser extension nằm ngoài buffer ấy. |

**Không có cleanup handler nào chắc chắn chạy** nếu process bị kill đột ngột, máy mất điện, kernel panic hoặc cơ chế terminate không unwind stack. Vì thế bảo vệ OS dump/swap, phân quyền và thời gian giữ secret thấp vẫn cần thiết.

### Async và worker pool

Trong xử lý bất đồng bộ, một secret có thể vô tình bị giữ lại qua:

- Closure/callback bắt giữ biến password.
- Hàng đợi job chứa payload password dạng rõ.
- Future/promise tồn tại lâu hơn request.
- Retry middleware lưu toàn bộ request body.
- Trace span, profiler hoặc công cụ hỗ trợ thu tham số hàm.

**Ưu tiên dùng secret trong scope hẹp** và tránh truyền qua hàng đợi phân tán; nếu bắt buộc, cần một thiết kế vận chuyển/lưu bí mật riêng với mã hóa, TTL, quyền truy cập và thu hồi, không coi memory clearing ở worker là đủ.

## 13. Kiểm thử và bằng chứng xác minh

Memory clearing khó kiểm thử hơn một phép biến đổi thông thường vì mục tiêu là **giảm hiện diện của dữ liệu nhạy cảm**, trong khi test chỉ quan sát được một phần bộ nhớ.

### Unit test: kiểm tra đúng buffer đã được xóa

Với `bytearray` Python trong ví dụ:

```python
import pytest


def test_best_effort_clear_overwrites_owned_buffer():
    owned = bytearray(b"DEMO-NOT-A-REAL-SECRET")
    best_effort_clear(owned)
    assert len(owned) == len(b"DEMO-NOT-A-REAL-SECRET")
    assert all(byte == 0 for byte in owned)


def test_best_effort_clear_rejects_immutable():
    with pytest.raises(TypeError):
        best_effort_clear(b"DEMO-IMMUTABLE-INPUT")
```

Các test này **không chứng minh** Python đã xóa mọi bản copy. Dòng `b"DEMO-NOT-A-REAL-SECRET"` trong source chỉ là canary giả phục vụ kiểm tra và bản literal ấy vẫn nằm trong chương trình; **không dùng dữ liệu người dùng thật** để tạo test vector.

### Test tích hợp theo đường lỗi

| Kịch bản | Điều cần kiểm tra |
| --- | --- |
| Password verify thành công | Buffer do ứng dụng sở hữu bị xóa sau lần sử dụng cuối. |
| Password sai | Wipe diễn ra cả khi trả lỗi chung và cập nhật rate limit. |
| KDF ném exception | `finally`/RAII/Drop vẫn dọn buffer có thể kiểm soát. |
| Rehash được kích hoạt | Password còn đủ lâu cho rehash hợp lệ, sau đó bị wipe; không cache vào pending MFA. |
| Request bị hủy/timeout | Không để coroutine/job giữ secret vô hạn; cleanup khi môi trường có hỗ trợ. |
| Hai request đồng thời | Không dùng chung writable buffer khiến request này xóa secret của request kia. |
| Debug logging/APM bật trên môi trường test | Không có canary secret trong log, trace, event payload hoặc crash report được phép kiểm tra. |
| Dịch vụ tạo core/heap dump trong thử nghiệm kiểm soát | Tài liệu hóa dữ liệu có thể còn; kiểm tra quyền truy cập/dump policy. |
| Token/pepper rotation | Những buffer/key cũ do process sở hữu được thu hồi/xóa theo khả năng; hệ thống không tiếp tục dùng khóa đã mất hiệu lực. |

**Đừng thực hiện tìm kiếm password người dùng thật trong heap dump production** chỉ để chứng minh zeroization. Nếu buộc phải kiểm thử dump, hãy làm trên môi trường cô lập với secret giả, giới hạn người được truy cập và xử lý artifact như dữ liệu nhạy cảm.

### Những tuyên bố cần tránh khi báo cáo kiểm thử

- “Đã gọi `free()` nên secret không còn trong RAM.”
- “`del password` chứng minh Python xóa mật khẩu.”
- “`sodium_memzero` bảo đảm mọi bản sao trên máy đã biến mất.”
- “Không tìm thấy canary trong một heap dump nghĩa là không có bản sao nào khác.”
- “Dùng Argon2id nên không cần quan tâm bộ nhớ chứa plaintext.”

Mô tả đúng hơn: **“Đã ghi đè thành công buffer X do ứng dụng kiểm soát theo API Y; đã hạn chế log/dump; các bản sao trong runtime, OS và thư viện khác vẫn thuộc phạm vi rủi ro còn lại.”**

## 14. Sai lầm phổ biến

| Sai lầm | Tác hại | Cách làm phù hợp |
| --- | --- | --- |
| Chỉ `del`/`free` đối tượng chứa password. | Nội dung có thể vẫn ở heap/stack. | Dùng secure wipe trên mutable buffer kiểm soát được trước khi free. |
| Chỉ dùng `memset` rồi tin compiler sẽ giữ lệnh. | Lệnh có thể bị dead-store elimination. | Dùng API xóa có chủ đích, được kiểm tra cho compiler/platform. |
| Dùng `volatile` tự chế như “đảm bảo tuyệt đối”. | Có thể không giải quyết register/copies và khác ABI. | Ưu tiên primitive của thư viện/nền tảng đã được đánh giá. |
| Xóa một `bytearray`, nhưng trước đó tạo nhiều `str` và `bytes`. | Bản sao immutable vẫn tồn tại. | Giảm copy ngay từ input parser/API, hiểu giới hạn runtime. |
| Wipe buffer **trước** khi thư viện KDF xong. | KDF đọc dữ liệu đã đổi; có thể verify sai hoặc race. | Ràng buộc lifetime, cleanup sau lần dùng cuối, không chia sẻ mutable buffer tùy tiện. |
| Không wipe khi exception hoặc timeout. | Secret tồn tại lâu hơn dự kiến. | `finally`, RAII hoặc Drop, kiểm thử nhánh lỗi. |
| Nghĩ GC là secure erase. | GC không có cam kết ghi đè và có thể tạo copy. | Dùng phạm vi sống ngắn, mutable buffers và primitive phù hợp khi có thể. |
| Bật heap dump/APM ghi locals ở production không kiểm soát. | Secret có thể đi vào hệ thống lưu trữ lâu dài. | Giới hạn dump/payload capture, quyền truy cập và retention. |
| Coi `mlock` là chặn được root hoặc attacker đã vào process. | Memory locking chủ yếu nhắm swap, không chống đọc trực tiếp. | Bảo vệ OS/process, phân quyền, tách vai trò và giảm thời gian sống. |
| Quên kiểm tra lỗi `mlock`/`VirtualLock`. | Hệ thống tưởng secret đã được khóa trang trong khi không phải. | Xử lý return code và policy fail/degrade rõ ràng. |
| Dùng chung buffer cho hai request để giảm copy. | Race, data corruption và lộ chéo tài khoản. | Ownership rõ, không chia sẻ secret mutable giữa request. |
| Lưu pepper lâu trong biến global và nghĩ wipe password là đủ. | Khóa dài hạn có blast radius lớn khi process bị chiếm. | Secret manager, phân quyền, secure memory theo mức rủi ro và rotation. |
| Ghi password mới vào session để rehash sau MFA. | Kéo dài plaintext, dễ lộ qua store/dump. | Rehash trong scope phù hợp hoặc thiết kế flow không giữ plaintext dài hạn. |
| Cho rằng salt cần wipe như password. | Tốn công vào dữ liệu không bí mật, bỏ sót log chứa password. | Phân loại secret đúng; ưu tiên mật khẩu rõ, pepper, token và seed. |
| Chỉ kiểm tra “buffer đã toàn zero” rồi kết luận không lộ. | Test không bao quát parser, thư viện, dump, swap. | Kết hợp kiểm thử API, threat model và kiểm soát vận hành. |

## 15. Tình huống thực hành

**Tình huống A — Dịch vụ C dùng `memset` sau Argon2id verify.** Nhóm phát triển cho rằng RAM chắc chắn đã được xóa vì code có dòng `memset(password, 0, len)`.

*Phân tích:* Compiler có thể loại thao tác ghi không còn được đọc. Dùng primitive như `sodium_memzero`, `explicit_bzero` hoặc API tương đương được hỗ trợ, và vẫn đánh giá bản sao trong framework/KDF.

**Tình huống B — Python lưu password trong `str`, rồi gán `None`.** Code xử lý xong request và ghi “đã xóa mật khẩu”.

*Phân tích:* Gán lại biến chỉ bỏ tham chiếu; `str` immutable và GC không có cam kết secure wipe. Giảm thời gian sống, tránh copy, không log, wipe buffer mutable nào do ứng dụng thực sự kiểm soát và ghi nhận rủi ro còn lại.

**Tình huống C — Node.js dùng `Buffer.fill(0)` nhưng đã gọi `toString()`.** Mật khẩu được convert thành chuỗi để đưa vào thư viện hashing rồi buffer gốc bị wipe.

*Phân tích:* Chuỗi có thể còn trong bộ nhớ JS engine. `Buffer.fill(0)` không xóa chuỗi. Cần đánh giá API hashing nhận dữ liệu kiểu nào, tránh chuyển đổi không cần thiết và không tuyên bố xóa tuyệt đối.

**Tình huống D — Rehash chạy sau MFA bất đồng bộ.** Ứng dụng lưu mật khẩu rõ vào `pending_mfa` trong cache 10 phút để chờ MFA rồi mới rehash.

*Phân tích:* Điều này kéo dài và nhân bản bí mật, có nguy cơ lộ qua cache hoặc dump. Thiết kế lại vị trí rehash hoặc chỉ lưu trạng thái không nhạy cảm; không biến memory clearing tại request đầu thành giải pháp nếu plaintext còn trong cache.

**Tình huống E — Cố mlock toàn bộ vùng Argon2id.** Dịch vụ khóa trang vài GiB RAM của nhiều request đồng thời và bắt đầu thiếu bộ nhớ.

*Phân tích:* Memory-hardness của Argon2id và bảo vệ bí mật trong RAM là hai bài toán khác nhau. Không khóa toàn bộ bộ nhớ làm việc nếu không có cơ sở và ngân sách. Ưu tiên KDF concurrency limit, bảo vệ process/dump và chính sách secure memory cho secret thực sự cần thiết.

**Tình huống F — Heap profiler trên production thu local variables.** Một snapshot APM có chứa trường `password` từ request handler dù ứng dụng có `finally` wipe buffer.

*Phân tích:* Snapshot được tạo **trước** khi wipe hoặc thu bản copy khác. Cần giới hạn payload/locals capture, quyền truy cập và thời hạn lưu; xem snapshot đã lộ như sự cố bí mật, không chỉ sửa code xóa RAM.

**Tình huống G — Pepper được giải mã vào global string.** Mọi worker giữ pepper trong biến chuỗi suốt vòng đời process; hệ thống chỉ tập trung xóa password ứng viên.

*Phân tích:* Pepper là bí mật dài hạn, cần hạn chế quyền truy cập, secret manager/KMS, kế hoạch rotation và xem xét secure allocation/process isolation. Không thể đơn giản wipe pepper giữa mọi request nếu còn cần dùng, nhưng có thể quản lý phiên bản khóa, giảm số process giữ bí mật và xóa khi hết hiệu lực.

**Tình huống H — Recovery token được tạo an toàn nhưng log đầy đủ URL.** Nhóm kỹ thuật xóa biến token ngay sau khi gửi email, trong khi reverse proxy đã log URL reset.

*Phân tích:* Xóa buffer không có tác dụng với bản sao đã vào log. Cần loại token khỏi query/access logs, giảm referrer leakage, giới hạn token TTL/single-use và ứng phó bằng thu hồi token đã lộ.

### Checklist triển khai memory clearing

- [ ] Xác định secret nào **thực sự nhạy cảm**: password rõ, pepper, private key, OTP seed, reset token và session token.
- [ ] Vẽ luồng secret đi qua frontend, gateway, framework, ứng dụng, KDF/FFI và telemetry.
- [ ] Giữ thời gian sống của secret ngắn nhất có thể; không cache password trong session, queue hoặc pending MFA.
- [ ] Dùng writable buffer có ownership rõ ở nơi có thể; tránh tạo string/byte copy không cần thiết.
- [ ] Với C/C++, dùng primitive explicit wipe được hỗ trợ, không chỉ `memset` thông thường.
- [ ] Với Rust, dùng kiểu có zeroization khi Drop và kiểm tra bản sao/FFI.
- [ ] Với Python/Java/JS, hiểu rằng wipe buffer mutable chỉ **giảm thiểu**, không bảo đảm xóa mọi bản sao immutable/GC.
- [ ] Đảm bảo cleanup trên thành công, lỗi, timeout và exception khi runtime có thể chạy cleanup.
- [ ] Không wipe trước lần dùng cuối, không dùng chung mutable secret buffer giữa các request.
- [ ] Đánh giá mlock/VirtualLock, memory allocator, pagefile/swap, hibernation và giới hạn của chúng.
- [ ] Kiểm soát core/heap dumps, debugger, APM, error tracker, logs và snapshot hạ tầng.
- [ ] Đối với password KDF, verify theo hash/salt/cost cũ; rehash từ plaintext vừa xác minh trước khi xóa với salt mới.
- [ ] Không coi zeroization là thay thế Argon2id/scrypt/bcrypt/PBKDF2, MFA, rate limit và bảo vệ cơ sở dữ liệu.
- [ ] Kiểm thử buffer wipe, nhánh exception, FFI/copy semantics và canary secret trong log trên môi trường cô lập.
- [ ] Báo cáo phạm vi bảo đảm trung thực: **đã xóa buffer nào, chưa kiểm soát bản sao nào, rủi ro còn lại là gì**.

## 16. Ghi nhớ

**Memory clearing không phải là “gán biến bằng null” và cũng không bảo đảm mọi dấu vết của bí mật biến mất.** Zeroization đáng tin cậy hơn đòi hỏi **vùng nhớ có thể ghi, primitive không bị tối ưu compiler loại bỏ, ownership rõ ràng và cleanup ở mọi nhánh có thể kiểm soát**. Ngay cả khi đạt các điều kiện đó, bản sao trong string immutable, thư viện native, register, dump, swap hoặc process khác vẫn cần được đánh giá riêng.

Trong hệ thống mật khẩu, cách phòng thủ hiệu quả là **kết hợp nhiều lớp**: dùng password KDF phù hợp (Argon2id, scrypt, bcrypt, PBKDF2) với salt và chi phí đã benchmark; giữ plaintext password chỉ trong scope xác minh cần thiết; hạn chế copy, log và dump; wipe những buffer ứng dụng sở hữu; bảo vệ pepper/token/MFA secret theo vòng đời riêng; và duy trì rate limit, MFA, session security cùng quy trình khôi phục an toàn.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDF, salt, pepper và nâng cấp hash.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời bí mật, hạn chế truy cập, logging và rotation.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu nhạy cảm không nên đưa vào log.
- MITRE, [CWE-14: Compiler Removal of Code to Clear Buffers](https://cwe.mitre.org/data/definitions/14.html) — compiler tối ưu loại bỏ lệnh xóa.
- MITRE, [CWE-244: Improper Clearing of Heap Memory Before Release](https://cwe.mitre.org/data/definitions/244.html) — nguy cơ khi giải phóng heap chứa bí mật.
- Libsodium, [Secure memory](https://doc.libsodium.org/memory_management) — `sodium_memzero`, guarded allocation và memory locking.
- Linux man-pages, [explicit_bzero(3)](https://man7.org/linux/man-pages/man3/bzero.3.html) — xóa buffer và những giới hạn đối với register/copy.
- Rust, [zeroize crate](https://docs.rs/zeroize/latest/zeroize/) — zeroization và `Zeroizing<T>` theo scope.
- Microsoft, [SecureZeroMemory](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/legacy/aa366877(v=vs.85)) — ghi đè vùng nhớ trên Windows.
- Python, [Memory management / Data model](https://docs.python.org/3/reference/datamodel.html) — ngữ nghĩa đối tượng và giới hạn kiểm soát vòng đời.
