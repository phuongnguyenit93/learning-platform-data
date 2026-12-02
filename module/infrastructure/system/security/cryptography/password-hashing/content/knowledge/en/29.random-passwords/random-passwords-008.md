# Xóa mật khẩu khỏi bộ nhớ

**Xóa mật khẩu khỏi bộ nhớ** (*password memory clearing*, *zeroization*) là việc chủ động ghi đè vùng nhớ từng chứa **mật khẩu dạng rõ** hoặc bí mật xác thực nhạy cảm khi chương trình **không còn cần** chúng. Mục tiêu là **giảm thời gian và phạm vi** mà mật khẩu tồn tại ở dạng có thể đọc được trong RAM, từ đó giảm rủi ro khi xảy ra lỗi đọc bộ nhớ, heap dump, crash dump, truy cập trái phép vào tiến trình hoặc rò rỉ dữ liệu qua thao tác vận hành.

Đây là bài thuộc chương **Mật khẩu ngẫu nhiên** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Với mật khẩu được tạo bởi **CSPRNG** hoặc do người dùng nhập, hệ thống cần xử lý vòng đời bí mật từ lúc tạo/nhận đến khi xác minh bằng **Argon2id, bcrypt, scrypt, PBKDF2**, đổi mật khẩu, đặt lại mật khẩu và kết thúc request. Password hashing dùng salt riêng và chi phí phù hợp giúp giảm nguy cơ **dò đoán ngoại tuyến khi bản hash lưu trữ bị lộ**. Xóa dữ liệu khỏi RAM giải quyết **một kiểu rủi ro khác**: giảm dấu vết của **mật khẩu dạng rõ trong tiến trình**. Hai lớp bảo vệ này bổ sung cho nhau; password hashing không phải mã hóa có thể giải mã để lấy lại mật khẩu gốc.

> **Nguyên tắc quan trọng:** hãy giữ mật khẩu dạng rõ trong bộ nhớ **ít nơi, ít bản sao và trong thời gian ngắn nhất có thể**. Nếu có quyền sở hữu một buffer khả biến, dùng **primitive xóa bộ nhớ được thiết kế cho bảo mật** khi kết thúc sử dụng. Nhưng **không tuyên bố “đã xóa sạch mọi bản sao trong RAM”** nếu mật khẩu đã đi qua immutable string, runtime có garbage collector, thư viện bên thứ ba, clipboard, hệ điều hành hoặc các tầng truyền dữ liệu không kiểm soát được.

## 1. Vì sao cần xóa mật khẩu khỏi RAM nếu đã dùng password hashing?

Một hệ thống lưu password hash đúng cách thường **không lưu plaintext trong cơ sở dữ liệu**. Nhưng trong quá trình thực hiện một request đăng ký/đăng nhập, server vẫn cần tiếp nhận mật khẩu ứng viên ở dạng rõ trong một khoảng thời gian để:

- Chuyển Unicode sang byte UTF-8 theo chính sách nhất quán.
- Gọi password KDF để tạo bản ghi mới hoặc xác minh một bản ghi đã lưu.
- Thực hiện các bước được phép liên quan đến chính sách mật khẩu, ví dụ kiểm tra độ dài hoặc trạng thái bị lộ theo một giao thức an toàn.
- Đổi hoặc đặt lại mật khẩu, trong đó phải tạo **hash mới từ mật khẩu mới** với salt ngẫu nhiên mới.

Như vậy, **không lưu plaintext** là yêu cầu về **trạng thái lưu trữ lâu dài**, còn **xóa buffer** là biện pháp giảm rủi ro ở **trạng thái xử lý tạm thời**.

| Lớp bảo vệ | Bảo vệ trước nguy cơ nào? | Không giải quyết |
| --- | --- | --- |
| **Password KDF có salt/cost** | Bản dump database chứa password hash bị dò đoán ngoại tuyến | Mật khẩu dạng rõ bị đọc trực tiếp từ RAM lúc xử lý |
| **Xóa buffer đúng cách** | Giảm thời gian byte mật khẩu còn lưu trong vùng nhớ do ứng dụng kiểm soát | Bản sao không biết tới, mật khẩu đã bị log, attacker đang đọc lúc secret còn sống |
| **Cấm log plaintext/secret** | Tránh rò qua log, trace, APM, crash report, support ticket | Bộ nhớ còn chứa secret trước khi bị log |
| **Giới hạn quyền tiến trình và OS hardening** | Giảm khả năng đọc RAM/dump/swap trái phép | Phishing, người dùng tái sử dụng mật khẩu |
| **MFA/passkey, rate limiting** | Bảo vệ đăng nhập trực tuyến, giảm chiếm quyền bằng mật khẩu bị biết | Không xóa secret khỏi RAM và không thay password KDF |

**Ví dụ:** ứng dụng sinh một mật khẩu ngẫu nhiên mạnh, tạo hash Argon2id với salt riêng rồi chỉ lưu encoded hash. Điều này là đúng về lưu trữ. Tuy nhiên, nếu plaintext vừa sinh vẫn nằm trong một đối tượng `String` được giữ bởi cache, job queue hoặc log debug, cơ sở dữ liệu hash mạnh **không làm biến mất** giá trị plaintext đó.

## 2. Những dữ liệu cần được coi là bí mật trong bộ nhớ

Từ “mật khẩu” trong thực hành không chỉ bao gồm password đăng nhập:

| Dữ liệu | Mức nhạy cảm | Xử lý bộ nhớ khi kết thúc sử dụng |
| --- | --- | --- |
| **Mật khẩu người dùng nhập** | Bí mật xác thực, có thể tái sử dụng ở nơi khác | Giới hạn tuổi thọ, không log, xóa buffer sở hữu khi khả thi |
| **Mật khẩu ngẫu nhiên vừa tạo** | Bí mật mới trước khi giao cho người dùng/lưu hash | Chỉ hiển thị qua kênh an toàn cần thiết; không giữ bản sao lâu dài |
| **Mật khẩu mới khi reset** | Bí mật xác thực tương lai | Hash theo KDF/salt mới rồi xóa buffer sở hữu |
| **Reset token/recovery code** | Có thể cho quyền thay đổi credential | TTL, dùng một lần, không log, xóa bản tạm khi khả thi |
| **TOTP seed/secret key** | Bí mật dài hạn của authenticator | Ưu tiên kho khóa riêng; giới hạn bản sao và vòng đời |
| **Pepper hoặc khóa HMAC** | Bí mật phía server, có thể ảnh hưởng nhiều tài khoản | Secret manager/HSM, phân quyền chặt, tránh nạp vào RAM nếu không cần |
| **Salt** | Thường là **không bí mật** | Không cần xóa như plaintext; vẫn quản lý record đúng |
| **Encoded password hash** | Dữ liệu xác thực nhạy cảm nhưng không phải plaintext | Kiểm soát truy cập/không log; xóa không thay thế việc bảo vệ database |

**Phân biệt salt và password:** salt ngẫu nhiên riêng từ **CSPRNG** giúp hai người dùng có cùng mật khẩu không tạo cùng password hash khi dùng cùng KDF. Salt thường được lưu **công khai cùng bản hash** để verifier tái tạo phép dẫn xuất. Không cần “xóa salt để bảo vệ hash”; thứ cần ưu tiên xóa là **plaintext và các secret mang quyền**.

**Phân biệt mật khẩu ngẫu nhiên và reset token:** mật khẩu ngẫu nhiên cần đủ khó đoán và có thể trở thành credential dài hạn; reset token cũng cần entropy cao nhưng thường có **mục đích hẹp, thời hạn ngắn và chỉ dùng một lần**. Cả hai đều có thể gây chiếm quyền nếu bị lộ trong RAM, log hoặc clipboard.

## 3. Mô hình đe dọa: ai có thể đọc bộ nhớ?

Việc xóa buffer có ý nghĩa khi có một **kịch bản rò rỉ bộ nhớ** đáng quan tâm. Ví dụ:

1. **Lỗi đọc vượt giới hạn/use-after-free:** một lỗ hổng trong ứng dụng native hoặc thư viện có thể đọc vùng nhớ không còn được dùng đúng cách.
2. **Heap dump/crash dump:** tiến trình bị dump khi lỗi hoặc lúc hỗ trợ kỹ thuật; dump có thể chứa secret từng được tạo/nhập.
3. **Quan sát tiến trình có quyền cao:** công cụ debugging, profiler, agent vận hành hoặc kẻ đã có đặc quyền phù hợp có thể đọc memory.
4. **Swap/hibernation:** trang RAM chứa secret có thể được hệ điều hành đưa ra storage hoặc ảnh ngủ đông, tùy nền tảng/cấu hình.
5. **Bản sao do runtime/thư viện:** GC, immutable string, serialization, FFI, logging hoặc chuyển mã Unicode có thể tạo nhiều bản sao không nhìn thấy trực tiếp.
6. **Chia sẻ không chủ ý:** secret đi qua job queue, task bất đồng bộ, cache, telemetry hoặc exception object rồi còn sống sau request.
7. **Client side:** mật khẩu ngẫu nhiên được hiển thị trong browser, trường input, clipboard, password manager hoặc ảnh chụp màn hình.

| Điều kiện tấn công | Zeroization giúp đến đâu? |
| --- | --- |
| Attacker chỉ đọc vùng nhớ **sau** khi buffer sở hữu đã được xóa đúng | Có thể không còn giá trị plaintext trong chính buffer đó |
| Attacker đọc vùng nhớ **trước hoặc trong lúc** secret được dùng | Zeroization sau đó **không thu hồi** thông tin đã bị lấy |
| Secret bị copy sang vùng nhớ khác | Xóa buffer gốc **không xóa bản sao** |
| Secret đã xuất hiện trong log/file/backup/email | Xóa RAM **không xóa bản lưu khác** |
| Attacker kiểm soát tiến trình với đặc quyền cao | Có thể quan sát đầu vào ở thời điểm nó còn sống; cần nhiều lớp bảo vệ khác |

**Không coi memory clearing là phương pháp chống mọi kiểu memory disclosure.** Một kẻ tấn công đủ quyền có thể đặt hook ngay tại đầu vào của hàm hash hoặc chặn mật khẩu trước khi ứng dụng xóa. Zeroization là **defense in depth**, không phải cơ sở duy nhất cho quyết định bảo mật.

## 4. Vòng đời mật khẩu: dữ liệu đi qua những đâu?

Một password string hiếm khi chỉ tồn tại trong một chỗ:

```mermaid
flowchart TD
    A["Nguồn: nhập mật khẩu hoặc CSPRNG tạo ngẫu nhiên"] --> B["UI / HTTP parser / runtime string"]
    B --> C["Unicode normalization / UTF-8 encoding"]
    C --> D["Mutable byte buffer sở hữu rõ"]
    D --> E["Password KDF: Argon2id / bcrypt / scrypt / PBKDF2"]
    E --> F["Kết quả verify hoặc encoded hash"]
    D --> G["Wipe buffer sau khi không dùng"]
    E --> H["Thư viện quản lý bộ nhớ tạm của chính nó"]
    F --> I["Lưu hash mới hoặc quyết định xác thực"]
    B -.-> J["Rủi ro bản sao: logs / traces / queues / immutable strings"]
    C -.-> J
```

Từ sơ đồ này rút ra hai việc:

- **Giảm bản sao ngay từ thiết kế:** tránh chuyển qua nhiều kiểu dữ liệu và tầng không cần thiết. Một lần `password.encode()` thường tạo một vùng byte mới; một lần `str()`, `substring()`, serialization hoặc gửi queue có thể tạo bản sao khác.
- **Xóa có quyền sở hữu:** buffer nào do thành phần nào sở hữu và tại thời điểm nào không còn cần? Một module không thể xóa an toàn vùng nhớ của module khác nếu không có hợp đồng sở hữu rõ ràng.

### Điểm kết thúc sử dụng (*last use*)

Ví dụ với đăng nhập:

```text
Nhận password candidate
   -> xác định encoding/profile
   -> verify password KDF với hash đã lưu
   -> xóa buffer candidate trong finally/Drop
   -> quyết định trạng thái tài khoản, MFA, phiên
```

Sau khi verifier đã trả kết quả, chương trình **không cần giữ plaintext** để tạo session hoặc gọi MFA. Nếu cần **rehash sau verify đúng** vì thuật toán/cost cũ, phải giữ mật khẩu ứng viên đến khi **tạo được hash thay thế**; chỉ xóa sau **lần sử dụng cuối** này. Không xóa trước một tác vụ bất đồng bộ hoặc trước khi lời gọi KDF thật sự hoàn tất.

## 5. “Xóa bộ nhớ” thực sự có nghĩa gì?

Với một vùng byte khả biến mà ứng dụng sở hữu, zeroization thường là **ghi đè tất cả byte trong vùng có thể chứa secret bằng một giá trị đã biết, thường là 0**, trước khi giải phóng hoặc tái sử dụng vùng đó.

```text
Trước:
  buffer[0..n] = [0x53, 0x65, 0x63, 0x72, 0x65, 0x74, ...]

Sau:
  buffer[0..n] = [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, ...]
```

**Cần hiểu chính xác phạm vi:**

1. Ghi đè **vùng nhớ hiện tại mà ta có quyền ghi**. Không chứng minh mọi vùng chứa bản sao được xóa.
2. Cần bảo đảm compiler/runtime **không tối ưu bỏ thao tác ghi đè** vì cho rằng dữ liệu không còn được đọc; trong ngôn ngữ native nên dùng **hàm xóa chuyên dụng**.
3. Xóa trước khi giải phóng; gọi `free()` hoặc để garbage collector thu gom **không có nghĩa vùng nhớ tự được ghi đè ngay**.
4. Không ghi đè buffer mà thư viện hoặc một tác vụ song song **vẫn đang đọc**; có thể làm sai phép verify hoặc gây race.
5. Việc ghi đè byte trong RAM **không xóa dữ liệu đã được nhân bản vào swap, crash dump hoặc storage trước đó**.
6. Xóa buffer **không làm password hash mạnh hơn**; độ khó đoán ngoại tuyến vẫn phụ thuộc KDF, salt, cost và mật khẩu.

Một đặc tính quan trọng của zeroization là **mức bảo đảm**. Trong C/Rust với buffer owned và API được thiết kế thích hợp, có thể có cơ chế đáng tin cậy hơn. Với Python, JavaScript hay Java, việc xóa một mảng khả biến thường chỉ là **best effort** vì runtime có thể giữ thêm bản sao hoặc làm việc với immutable string.

## 6. Đừng chỉ dùng `memset` rồi mặc định an toàn

Ở C/C++, đoạn code trông hợp lý:

```c
/* ANTI-PATTERN: compiler có thể loại bỏ thao tác xóa "dead store". */
void handle_secret(char *password, size_t length) {
    verify_password(password, length);
    memset(password, 0, length);
    free(password);
}
```

Nếu optimizer thấy vùng nhớ **không còn được đọc sau `memset`**, một số phép tối ưu (*dead-store elimination*) có thể loại bỏ lệnh ghi đè, vì theo mô hình ngôn ngữ nó không ảnh hưởng kết quả quan sát thông thường. Cơ chế bảo mật cần thao tác xóa **không bị compiler loại bỏ theo cách đó**.

Những API được thiết kế cho mục đích này gồm:

| Môi trường | Ví dụ primitive | Lưu ý |
| --- | --- | --- |
| C với libsodium | `sodium_memzero(ptr, len)` | Phải bảo đảm pointer hợp lệ, vùng writable và khởi tạo thư viện theo hướng dẫn |
| Hệ Unix/BSD hoặc libc có hỗ trợ | `explicit_bzero(ptr, len)` | **Không phổ quát** trên mọi nền tảng/phiên bản |
| C11 Annex K nơi được hỗ trợ | `memset_s(...)` | Annex K là tùy chọn; kiểm tra compiler/runtime thật |
| Windows native | `SecureZeroMemory(...)` | Phụ thuộc API và phạm vi buffer; không tự xóa bản sao |
| Rust | Crate `zeroize` với `Zeroize`/`Zeroizing` | Quản lý quyền sở hữu và vòng đời bằng type/Drop; vẫn có giới hạn cấp hệ thống |

**Không tự viết một vòng lặp `volatile` rồi tuyên bố “chống mọi tối ưu”** nếu chưa đánh giá nền tảng, compiler và bảo đảm API. Ưu tiên primitive được tài liệu hóa, thử nghiệm với build thực tế và kiểm tra thay đổi compiler/toolchain.

### Ví dụ C với libsodium

```c
#include <sodium.h>
#include <stddef.h>

/*
 * password là buffer ghi được có capacity byte do caller sở hữu.
 * Caller phải thống nhất rằng hàm này SẼ XÓA buffer trước khi trả.
 * Ở startup: sodium_init() phải thành công.
 */
int verify_and_clear(unsigned char *password,
                     size_t capacity,
                     size_t password_len,
                     const char *stored_hash) {
    if (password == NULL) {
        return -1;
    }

    int result = -1;
    if (stored_hash != NULL && password_len <= capacity) {
        result = crypto_pwhash_str_verify(
            stored_hash,
            (const char *) password,
            (unsigned long long) password_len
        );
    }

    /* Xóa toàn bộ vùng buffer do caller cho phép sửa, trước khi trả. */
    sodium_memzero(password, capacity);
    return result; /* 0 khớp, -1 sai hoặc lỗi; cần xử lý ngoài. */
}
```

**Điểm cần đọc đúng trong ví dụ:**

- `crypto_pwhash_str_verify()` là verifier password-hashing của libsodium, sử dụng **metadata trong encoded hash đã lưu**. Nó không giải mã plaintext. Thuật toán/định dạng hỗ trợ tùy phiên bản thư viện; đừng gán cứng nghĩa của API mà không kiểm tra version đang triển khai.
- `password_len` là số **byte có nghĩa**; `capacity` là số byte thực sự được cấp phát và quyền ghi thuộc caller. Không ghi vượt vùng memory.
- Caller phải biết rằng buffer sẽ bị xóa sau lời gọi. Nếu caller còn cần password để rehash sau verify, phải thiết kế lại thời điểm xóa, **không gọi hàm này rồi tiếp tục dùng password**.
- `sodium_memzero()` áp dụng cho **buffer đã truyền vào**; nếu caller đã tạo một bản sao `String`, một buffer khác hoặc thư viện giữ bản sao nội bộ, hàm này **không tự xóa chúng**.
- `result=-1` có thể bao gồm không khớp và lỗi định dạng/vận hành; hệ thống cần phân loại lỗi kỹ thuật an toàn, **không chấp nhận đăng nhập khi verifier báo lỗi**.
- Không tạo password thử nghiệm trong **string literal của binary production** để kiểm tra zeroization; literal có thể nằm cố định trong executable và không bị xóa cùng buffer.

Việc dùng libsodium trong code C chỉ là **một ví dụ** cho mối quan hệ giữa xác minh KDF và secure wipe. Không bắt buộc mọi ứng dụng phải dùng C hoặc một thư viện cụ thể để triển khai password hashing.

## 7. Rust: quản lý vùng nhớ sở hữu bằng `zeroize`

Trong Rust, crate `zeroize` cung cấp trait `Zeroize` và wrapper `Zeroizing<T>` để xóa dữ liệu hỗ trợ zeroize khi wrapper được drop. Đây là cách thể hiện **vòng đời secret bằng quyền sở hữu**, nhưng vẫn không có quyền xóa những bản sao mà hệ thống/runtime khác đang giữ.

```rust
use zeroize::{Zeroize, Zeroizing};

// PSEUDOCODE giao diện: read_password_bytes() chỉ trả Vec<u8> owned.
// verify_stored_hash() là verifier chuyên dụng, không tự so chuỗi hash.
fn handle_login(stored_hash: &str) -> Result<bool, AuthError> {
    let password = Zeroizing::new(read_password_bytes()?);
    // Không clone, format hoặc log password.
    let result = verify_stored_hash(&password[..], stored_hash)?;

    // Khi password ra khỏi scope, Zeroizing<Vec<u8>> được Drop
    // và ghi đè vùng bộ nhớ thuộc Vec theo cơ chế của crate.
    Ok(result)
}

// Khi cần xóa sớm một buffer khả biến đang sở hữu:
fn clear_early(mut secret: Vec<u8>) {
    secret.zeroize();
}
```

Các hàm `read_password_bytes`, `verify_stored_hash` và kiểu `AuthError` là **giao diện giả định**, không phải một chương trình Rust chạy độc lập. Trong production, cần chọn verifier Argon2id/bcrypt/scrypt/PBKDF2 đúng thư viện và record, có quy tắc lỗi và giới hạn tài nguyên phù hợp.

### Vì sao `Drop` có ích nhưng không phải phép bảo đảm tuyệt đối?

**Có ích:** quyền sở hữu và scope làm rõ thời điểm buffer không còn được sử dụng. Wrapper RAII giúp code không quên xóa ở nhánh lỗi thông thường, khi hàm trả sớm hoặc `?` truyền lỗi.

**Giới hạn:** nếu mật khẩu đã xuất hiện trong immutable `String`, bản sao `clone()`, bộ nhớ của thư viện C, tham số FFI hoặc một task khác, việc drop **một wrapper** không chứng minh **mọi bản sao** đã được xóa. Không nên dựa vào memory clearing để thay thế việc giảm copy và chống ghi log.

### Kiểu secret cần chọn từ đầu

Với một ứng dụng có thể kiểm soát từ khâu nhận, sử dụng **owned mutable bytes** cho phần cần xóa có thể hợp lý. Nếu đọc password bằng API trả `String` trước rồi mới chuyển sang `Vec<u8>`, đã có một bước trung gian cần đánh giá. Không nhầm “Rust đảm bảo memory safety trong nhiều trường hợp” với “mọi secret trong ứng dụng Rust đều đã được zeroize”.

## 8. Python: `bytearray` giúp xóa buffer nhưng chỉ ở mức best effort

Python thường dùng `str` cho mật khẩu. `str` là immutable: ứng dụng không thể bảo đảm xóa nội dung của đối tượng chuỗi đã tạo, và runtime có thể giữ các bản sao tạm trong quá trình mã hóa/normalization. `bytes` cũng immutable; biến về `None` hoặc gọi `del` **không có nghĩa byte cũ lập tức bị ghi đè**.

Với một `bytearray` **do ứng dụng sở hữu**, có thể chủ động ghi đè vùng byte đang nhìn thấy. Ví dụ học tập:

```python
import hashlib
import hmac


def verify_pbkdf2_and_clear(
    password_buffer: bytearray,
    *,
    salt: bytes,
    expected: bytes,
    iterations: int,
) -> bool:
    """
    Sở hữu password_buffer trong thời gian lời gọi này và xóa sau.
    Mọi giá trị salt/iterations/expected phải được validate trước.
    Chỉ minh họa memory hygiene; không bảo đảm secure wipe toàn runtime.
    """
    try:
        actual = hashlib.pbkdf2_hmac(
            "sha256", password_buffer, salt,
            iterations, dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    finally:
        password_buffer[:] = b"\x00" * len(password_buffer)


# Dữ liệu mẫu công khai, KHÔNG phải mật khẩu thật.
salt_demo = b"example-demo-salt"  # 17 byte, chỉ phục vụ ví dụ.
original = bytearray(b"test-only-password")
expected_demo = hashlib.pbkdf2_hmac(
    "sha256", original, salt_demo, 600_000, dklen=32
)

assert verify_pbkdf2_and_clear(
    original, salt=salt_demo,
    expected=expected_demo, iterations=600_000,
)
assert original == bytearray(len(original))
```

**Những giới hạn bắt buộc hiểu:**

1. `finally` chạy kể cả khi KDF báo exception, giúp xóa **buffer mà hàm đang sở hữu**. Tuy nhiên, điều này không làm sạch mọi bản sao trong runtime.
2. Python interpreter có thể cấp phát vùng nhớ mới, thư viện native có thể tạo **bản sao nội bộ**; không thể xác nhận chúng được xóa chỉ bằng cách nhìn `bytearray` chuyển thành số 0.
3. `password_buffer[:] = ...` là thao tác ghi đè bytearray, **không phải API secure-zero có bảo đảm từ compiler/runtime**. Dùng nó như **best effort** cộng với giảm vòng đời/giảm copy.
4. Nếu password ban đầu đã được tạo thành một `str`, lệnh `password.encode("utf-8")` có thể tạo **bytes mới**. Ghi đè bản `bytearray(bytes)` **không xóa str hoặc bytes ban đầu**.
5. `expected_demo` và `actual` là **derived key**, không phải plaintext; tránh giữ chúng lâu, đặc biệt nếu cần bảo vệ trước memory disclosure. Trong hệ thống thật, nên ưu tiên **verifier của framework** thay vì tự ráp quy trình PBKDF2 nếu có sẵn.
6. Các giá trị `600_000` vòng, salt và độ dài đầu ra trong ví dụ **không phải cấu hình khuyến nghị mặc định**. Chính sách production cần theo chuẩn/khả năng hạ tầng và record có đủ metadata.

### Vì sao không nên sửa trực tiếp nội bộ của `str`?

Các mẹo dùng `ctypes`, truy cập địa chỉ bộ nhớ hoặc sửa cấu trúc nội bộ đối tượng immutable có thể gây **hỏng tiến trình, vi phạm giả định của interpreter, sai khi thay phiên bản Python**. Không dùng chúng như cơ chế zeroization. Với Python, cách tốt hơn là **hạn chế giữ secret, không log, giới hạn đặc quyền và dùng API chuyên dụng ở ranh giới có thể kiểm soát**.

## 9. Node.js: Buffer có thể ghi đè, JavaScript String thì không

Trong Node.js, `Buffer` là vùng byte khả biến; `Buffer.fill(0)` có thể ghi đè nội dung **Buffer cụ thể**. Nhưng `String` trong JavaScript là immutable và runtime garbage collected, nên không thể bảo đảm xóa toàn bộ bản sao của một password từng được biểu diễn bằng String.

Ví dụ chỉ minh họa **sử dụng Buffer có quyền sở hữu** với KDF bất đồng bộ:

```javascript
const { scrypt: scryptCallback, timingSafeEqual } = require("node:crypto");
const { promisify } = require("node:util");

const scrypt = promisify(scryptCallback);

async function verifyAndClear(passwordBuffer, salt, expectedKey) {
  // Caller chuyển quyền sử dụng passwordBuffer cho hàm này.
  if (!Buffer.isBuffer(passwordBuffer)) {
    throw new TypeError("Expected an owned Buffer");
  }
  let actualKey;

  try {
    // Validate schema/size/params trước khi gọi KDF ở production.
    if (!Buffer.isBuffer(expectedKey) || expectedKey.length !== 32) {
      return false;
    }
    actualKey = await scrypt(passwordBuffer, salt, 32, {
      N: 16384, r: 8, p: 1,
    });
    return timingSafeEqual(actualKey, expectedKey);
  } finally {
    if (actualKey) actualKey.fill(0);
    passwordBuffer.fill(0);
  }
}
```

**Điểm cần chú ý:**

- `await` đảm bảo lời gọi `scrypt` đã hoàn tất trước khi xóa passwordBuffer. Nếu xóa **trước khi tác vụ bất đồng bộ đọc xong**, có thể gây kết quả xác minh sai hoặc race.
- `actualKey` cũng được ghi đè như một hygiene practice; `timingSafeEqual` yêu cầu buffer có cùng độ dài, và chỉ giảm rò rỉ theo **nội dung byte so sánh**, không làm toàn request constant-time.
- `Buffer.from(passwordString, "utf8")` tạo byte buffer mới nhưng **passwordString cũ vẫn có thể nằm trong heap**. Không tuyên bố xóa Buffer là xóa sạch String.
- Không dùng `Buffer.allocUnsafe()` rồi giả định nó chứa dữ liệu zeroed; cần khởi tạo và không bao giờ gửi byte chưa khởi tạo ra ngoài.
- `Buffer.fill(0)` chỉ có hiệu lực với vùng buffer liên quan; với `slice`/`subarray` có thể chia sẻ bộ nhớ, còn `Buffer.from(buffer)` tạo bản sao. Phải hiểu ownership và aliasing để tránh xóa nhầm buffer đang được dùng hoặc bỏ sót copy.
- Cần xử lý lỗi, thời gian timeout, giới hạn request/KDF concurrency và retry ở cấp ứng dụng. Ví dụ chưa bao gồm các kiểm soát này.

### Trong browser thì sao?

Một form `<input type="password">` chỉ **che ký tự hiển thị**, không bảo đảm RAM được zeroize. Một giá trị đọc qua `input.value` là JavaScript String immutable; `input.value = ""` giúp **xóa giá trị trong DOM/UI**, nhưng không bảo đảm bản sao String trước đó không còn ở heap hay memory dump. `TextEncoder` tạo `Uint8Array` có thể `fill(0)`, song không xóa String ban đầu hoặc các copy khác.

Thiết kế tốt không nên giữ password trong **global state, Redux store, analytics event, URL, localStorage hoặc queue**. Xử lý mật khẩu ở phần code ngắn gọn, tránh truyền qua nhiều component và dọn UI sau thao tác theo trải nghiệm an toàn, nhưng phải mô tả đây là **giảm phơi lộ**, không phải bảo đảm xóa toàn bộ bộ nhớ browser.

## 10. Java/JVM và .NET: hiểu giới hạn của GC và chuỗi immutable

Trong Java, `String` là immutable và JVM quản lý bộ nhớ. Người lập trình không có cách tổng quát, đáng tin cậy để yêu cầu JVM ghi đè **mọi bản sao của một String** chứa mật khẩu tại thời điểm cụ thể. Vì thế nhiều API nhập secret hoặc xử lý credential dùng `char[]` hay `byte[]` thay vì giữ String lâu dài.

```java
import java.util.Arrays;

// PSEUDOCODE: các helper đọc/encode/verify cần được định nghĩa riêng.
char[] chars = readPasswordChars();
byte[] utf8 = null;

try {
    utf8 = encodeUtf8Strict(chars); // Bước có thể tạo byte buffer riêng.
    boolean valid = verifyPasswordKdf(utf8, storedHash);
    // Tiếp tục xử lý kết quả, không log chars hoặc utf8.
} finally {
    Arrays.fill(chars, '\0');
    if (utf8 != null) {
        Arrays.fill(utf8, (byte) 0);
    }
}
```

**Các hạn chế:**

- `Arrays.fill` ghi đè **mảng cụ thể**, nhưng JVM, compiler/JIT, codec hoặc thư viện có thể tạo bản sao khác. Không khẳng định `char[]` đã được xóa thì toàn bộ dữ liệu biến mất.
- Java `char` là **UTF-16 code unit**, không phải byte UTF-8. Khi KDF yêu cầu byte, cần chọn **UTF-8 encoding**, chuẩn hóa Unicode nếu policy có yêu cầu, xử lý surrogate không hợp lệ và **xóa cả mảng byte** đã tạo.
- Một số API như `PBEKeySpec` có `clearPassword()` giúp giảm vòng đời bản sao được quản lý trong object đó; vẫn cần hiểu quy tắc copy khi lấy password ra và các bản sao do caller giữ.
- Nếu password đã được lưu dưới dạng String từ JSON parser, việc chuyển thành `char[]` hay `byte[]` sau đó **không xóa String gốc**.

Trong .NET và các runtime managed khác cũng có đánh đổi tương tự: **buffer khả biến có thể xóa một vùng cụ thể**, nhưng garbage collection, JIT, marshaling và bản sao của String làm khó tuyên bố “zeroize hoàn toàn”. Không dùng một kiểu dữ liệu có tên “secure” như bằng chứng tự động rằng secret không bao giờ nằm trong RAM.

## 11. Sinh mật khẩu ngẫu nhiên: đừng tạo thêm bản sao không cần thiết

Mật khẩu do password manager hoặc server sinh phải sử dụng **CSPRNG** và tập ký tự/chính sách được xác định, tránh tạo mật khẩu dự đoán được từ timestamp, username, `Math.random()` hoặc PRNG không được thiết kế cho mật mã.

```text
CSPRNG -> random bytes -> chọn ký tự hợp lệ -> mật khẩu mới
                                             |
                           +-----------------+------------------+
                           |                                    |
                     Người dùng nhận                      Server nhận để hash
                     qua kênh an toàn                      và không lưu plaintext
                                                                |
                                               Argon2id / bcrypt / scrypt / PBKDF2
                                                + salt CSPRNG + cost phù hợp
                                                                |
                                              Lưu encoded password hash
```

### Rủi ro riêng khi tạo mật khẩu ngẫu nhiên

1. **String immutable:** hàm generator trả một String có thể được giữ trong heap cho tới GC; chuyển String sang Buffer rồi wipe **không xóa String trước đó**.
2. **Nhiều lần nối chuỗi:** tạo mật khẩu bằng `result += char` có thể tạo các String trung gian. Một generator được thiết kế cho secret có thể dùng mutable buffer và quyền sở hữu rõ, nhưng không phải runtime nào cũng bảo đảm không copy.
3. **Hiển thị/chia sẻ:** mật khẩu cần được đưa đến người dùng hoặc password manager trong một khoảng thời gian. Khi đang hiển thị, nó **đương nhiên vẫn có mặt** trong UI/process.
4. **Clipboard:** sao chép mật khẩu tạo thêm bản sao ở clipboard manager/OS/ứng dụng khác. Ứng dụng có thể đề xuất tự xóa clipboard sau một thời gian **nếu kiểm soát được và không phá dữ liệu mới của người dùng**, nhưng không thể xóa chắc chắn clipboard history, máy khác hoặc nội dung đã được dán.
5. **Email/chat và log:** tránh gửi mật khẩu plaintext qua email hoặc đưa vào ticket/support transcript. Với onboarding, nên ưu tiên liên kết thiết lập credential có TTL và chống lạm dụng thay vì cấp mật khẩu cố định qua email.
6. **Password manager:** password manager lưu secret **có chủ đích** để người dùng đăng nhập về sau, thường bằng cơ chế bảo vệ kho riêng. Không áp chính sách “xóa mọi bản sao password khỏi mọi nơi” lên bản lưu được thiết kế để giữ credential.

**Đừng gộp “mật khẩu ngẫu nhiên” với “mật khẩu không cần hashing”.** Dù entropy của mật khẩu CSPRNG lớn hơn mật khẩu do con người đoán được, server vẫn nên lưu **password hash chuyên dụng với salt/cost phù hợp** cho cơ chế xác thực bằng mật khẩu. Không tạo ngoại lệ lưu plaintext chỉ vì “mật khẩu quá mạnh”.

## 12. Zeroization trong luồng đăng nhập và verify

Một luồng đăng nhập đúng cần phân biệt **xác minh mật khẩu** và **cấp quyền**:

```mermaid
flowchart TD
    A["Request chứa password ứng viên"] --> B["Validate kích thước và hạn mức"]
    B --> C["Chuẩn hóa/encode theo profile đã lưu"]
    C --> D["Verify KDF bằng salt + cost của record"]
    D --> E["Xóa buffer ứng viên owned sau lần sử dụng cuối"]
    E --> F{"Password hợp lệ?"}
    F -->|Không| G["Lỗi công khai không lộ tài khoản"]
    F -->|Có| H["Kiểm tra MFA/passkey, trạng thái, rủi ro"]
    H --> I["Cấp phiên hoặc yêu cầu step-up"]
```

**Lưu ý thứ tự:** nếu có cơ chế **rehash sau verify thành công**, bước dùng lại ứng viên cần nằm **trước wipe**, và được thực hiện chỉ với mật khẩu đã được verifier cũ chấp nhận. Cập nhật hash có điều kiện để không ghi đè password reset/đổi mật khẩu đồng thời.

### Salt và cost ở đâu?

Ở bước verify, ứng dụng không dùng một salt mới rồi so hai hash. **Thuật toán, salt và tham số cost phải lấy từ password record đã lưu**, thường được nhúng trong định dạng của thư viện như chuỗi PHC Argon2id hoặc encoded hash bcrypt. Không log record đầy đủ hoặc input plaintext chỉ để debug một lỗi xác minh.

### Xóa buffer không cho phép bỏ MFA

Sau khi mật khẩu khớp, **không nên giữ plaintext** để “đợi” người dùng hoàn thành MFA. Thay vào đó, tạo **trạng thái xác thực tạm** được ràng buộc tài khoản, mục đích, thời hạn và giới hạn quyền. Nếu MFA thất bại, request không cần quay lại lấy password từ một cache plaintext; người dùng có thể phải bắt đầu lại theo chính sách.

### Xử lý exception và đường lỗi

Dùng `finally`, `defer` hoặc `Drop` phù hợp ngôn ngữ để dọn buffer cả khi verifier báo lỗi, timeout hoặc trả sớm. Tuy vậy, lỗi KDF hoặc database **không được trở thành đăng nhập thành công**; ứng dụng phải **fail closed**, log mã lỗi kỹ thuật an toàn và không tiết lộ secret/thuật toán chi tiết ra phản hồi HTTP.

## 13. Xóa secret trong đổi mật khẩu, reset và nâng cấp hash

Ba luồng có điểm chung là có plaintext trong RAM, nhưng mục đích khác nhau:

| Luồng | Secret tạm thời cần xử lý | Thời điểm có thể xóa |
| --- | --- | --- |
| **Đổi mật khẩu khi đã đăng nhập** | Mật khẩu hiện tại (nếu cần reauthentication) và mật khẩu mới | Mật khẩu hiện tại sau verify; mật khẩu mới sau khi đã tạo hash mới và không còn cần |
| **Quên mật khẩu/đặt lại qua token** | Raw reset token, mật khẩu mới | Token sau khi xác minh/tiêu thụ; mật khẩu mới sau khi tạo encoded hash |
| **Rehash sau login** | Mật khẩu ứng viên vừa verify đúng | Sau khi tạo hash thay thế (nếu có) với salt mới |
| **Phát mật khẩu tạm/ngẫu nhiên** | Mật khẩu vừa tạo | Sau khi kênh giao cho người dùng đã hoàn tất và bản hash đã được tạo, không còn bên nhận đang sử dụng |

**Không dùng password hash cũ để “nâng cấp” bằng cách hash tiếp** rồi coi là cùng mật khẩu: KDF mới cần được tạo từ **mật khẩu gốc đã xác minh**, với salt mới và tham số hiện hành. Nếu không có plaintext hợp lệ hoặc profile legacy không cho xác minh đáng tin, nên yêu cầu **đặt lại mật khẩu an toàn**.

### Reset token và mật khẩu mới là hai secret khác nhau

Reset token thường là giá trị ngẫu nhiên entropy cao với TTL và quy tắc dùng một lần; có thể lưu **digest SHA-256/HMAC** của token để kiểm tra mà không giữ raw token trong DB. **Không dùng SHA-256 nhanh để lưu password người dùng**: password có thể yếu, bị thử bằng từ điển; cần password KDF. Việc xóa raw token trong RAM sau khi xử lý **không thay thế** one-time consume nguyên tử hoặc TTL.

### Không để secret qua transaction lâu hơn cần thiết

Phép KDF có thể tốn CPU/RAM và thực hiện trước transaction cập nhật DB nếu thiết kế cho phép; sau khi có encoded hash, thường không cần giữ plaintext trong bước commit/outbox/email. Điều này giúp:

- Giảm thời gian secret ở trong bộ nhớ xử lý.
- Tránh truyền plaintext vào transaction logger, audit event hoặc queue.
- Giảm phạm vi code có quyền xem password.
- Giảm rủi ro một lỗi retry/rollback giữ plaintext ngoài ý muốn.

**Nếu có bước cần giữ secret lâu hơn**, phải xác định rõ ai sở hữu vùng nhớ, khi nào hết nhu cầu, và tránh tự động sao chép nó vào retry job hay distributed queue.

## 14. Memory-hardness không giống memory clearing

Argon2id và scrypt có thiết kế **memory-hard**, cố ý dùng lượng bộ nhớ đáng kể để làm phép thử mật khẩu đắt hơn trên một số cấu hình phần cứng. Nhưng việc KDF sử dụng 64 MiB RAM **không có nghĩa** nó tự xóa mọi bản sao password trước, trong và sau phép tính.

| Khái niệm | Câu hỏi chính |
| --- | --- |
| **Memory-hard KDF** | Kẻ thử hash ngoại tuyến phải tốn bao nhiêu CPU/RAM cho mỗi ứng viên? |
| **Zeroization** | Sau khi dùng, byte mật khẩu còn nằm trong buffer thuộc quyền kiểm soát bao lâu? |
| **Memory locking** | OS có thể swap những trang chứa secret ra storage hay không? |
| **Constant-time comparison** | Thời gian so byte có phụ thuộc vào vị trí/giá trị byte bí mật không? |
| **Input validation và rate limit** | Attacker có thể ép server chạy bao nhiêu KDF tốn tài nguyên? |

**Phân biệt bốn password KDF:**

- **Argon2id:** cho phép cấu hình bộ nhớ, số pass và lane; thường được ưu tiên cho hệ thống mới khi phù hợp, nhưng phải benchmark latency/RAM/concurrency.
- **scrypt:** memory-hard theo `N, r, p`; cần giới hạn tham số và tài nguyên.
- **bcrypt:** chủ yếu tăng chi phí CPU bằng cost, có đặc thù giới hạn đầu vào **72 byte** trong nhiều triển khai; phải nhất quán UTF-8 và chính sách legacy.
- **PBKDF2:** lặp HMAC/PRF theo số vòng; chủ yếu tăng công việc CPU và vẫn cần salt/cost đủ mạnh.

Các verifier chuyên dụng có thể quản lý bộ nhớ nội bộ theo thiết kế và phiên bản riêng. Không mặc định tất cả thư viện **zeroize mọi vùng làm việc**, và cũng không tự ghi đè bộ nhớ của thư viện khi phép KDF còn chạy. Khi yêu cầu zeroization là một thuộc tính bắt buộc, cần **đọc tài liệu API cụ thể, mô hình sở hữu và hành vi runtime phiên bản đang triển khai**.

### Pepper có cần xóa không?

Nếu sơ đồ password hashing dùng **pepper** (bí mật chung được quản lý phía server), nguy cơ một bản sao pepper bị lộ có thể ảnh hưởng nhiều tài khoản. Nên quản lý pepper trong secret manager/KMS/HSM theo một thiết kế được đánh giá, giảm số dịch vụ có quyền truy cập và **tránh đưa khóa dạng rõ vào RAM** nếu có thể dùng một thao tác mật mã từ dịch vụ giữ khóa. Nếu bắt buộc nạp secret vào bộ nhớ, xóa buffer sở hữu khi không cần, song vẫn phải có **rotation, phân quyền, audit và ứng phó khi lộ khóa**.

## 15. Các bản sao vô hình: chuẩn hóa Unicode, serialization và FFI

Ngay cả khi code chỉ thấy một biến `password`, secret có thể được tạo thành nhiều dạng:

```text
"café" (String từ input)
   |
   +--> normalize("NFC") -> String mới hoặc reuse tùy runtime
   +--> UTF-8 encode -> byte array/buffer mới
   +--> gọi FFI -> bản sao native hoặc pointer borrowed tùy API
   +--> KDF -> vùng làm việc/temporary state của thư viện
   +--> error message/debug -> rủi ro copy vào log
```

### Unicode và giới hạn 72 byte của bcrypt

UTF-8 có độ dài biến thiên: một ký tự tiếng Việt có thể cần 2–3 byte, một emoji thường 4 byte. Vì vậy, **72 ký tự không đồng nghĩa 72 byte**. Nếu có bước chuẩn hóa Unicode (ví dụ NFC), cần thực hiện theo profile nhất quán trước khi encode UTF-8 và áp đúng giới hạn byte của KDF. **Không âm thầm cắt** byte mật khẩu để dễ xóa hoặc phù hợp giới hạn, nhất là với tài khoản bcrypt legacy từng cắt 72 byte.

### Ranh giới FFI/native

Khi gọi một thư viện C/C++ từ Python, Rust hoặc JVM, API có thể:

- Mượn pointer tới buffer hiện tại trong thời gian gọi.
- Tạo bản sao tạm để chuyển từ UTF-16/UTF-8.
- Giữ tham chiếu để xử lý bất đồng bộ.
- Trả secret trong một bộ nhớ mới thuộc thư viện.

Ứng dụng **phải biết hợp đồng ownership**. Không xóa buffer khi thư viện vẫn đang đọc; không giả định thư viện không copy nếu tài liệu không nói rõ. Sau khi hoàn thành, chỉ thực hiện wipe ở vùng có quyền và có biết kích thước.

### Không dùng retry/job queue làm kho plaintext

Trong dịch vụ phân tán, một request login có thể đi qua gateway, auth API, worker và event bus. Không gửi **mật khẩu người dùng** qua queue tổng quát để có thể retry về sau; một message tồn tại trong broker, DLQ, trace và backup có thể kéo dài thời gian sống của secret từ mili-giây thành nhiều ngày. Nếu cần công việc KDF tốn CPU, ưu tiên cơ chế xử lý có kiểm soát, với giao thức bảo vệ đầu vào và không bền vững hóa plaintext.

## 16. Memory locking, swap và crash dump

Ngay cả một buffer được zeroize đúng **sau khi dùng** cũng có thể đã bị sao chép ở lớp hệ điều hành:

| Rủi ro hệ thống | Biện pháp có thể cân nhắc | Giới hạn |
| --- | --- | --- |
| **Swap/pagefile** | `mlock`/`VirtualLock` hoặc memory allocator chuyên dụng | Có quota, có thể thất bại; không nhất thiết bao phủ mọi bản sao |
| **Core dump/crash dump** | Hạn chế/disable dump cho process xử lý secret, bảo vệ artifact dump | Ảnh hưởng điều tra lỗi; chính sách khác theo OS/container |
| **Hibernation** | Full-disk encryption, chính sách thiết bị và sleep | Không phải tính năng của password KDF |
| **Debugger/profiler** | Giới hạn quyền attach, audit truy cập, tách môi trường production | Người có đủ đặc quyền vẫn có thể quan sát secret lúc còn sống |
| **Container snapshots/checkpoint** | Hạn chế snapshot chứa RAM, bảo vệ nơi lưu | Runtime/orchestrator có thể có cơ chế riêng |
| **Process memory reuse** | Zeroize buffer trước free/drop bằng primitive phù hợp | Không chứng minh heap/allocator đã xóa mọi vùng copy |

### Memory locking không tự bảo đảm an toàn

Một số thư viện có `sodium_mlock()` hoặc allocator dành cho secret có thể yêu cầu OS **không swap** trang bộ nhớ liên quan. Nhưng lock có thể thất bại do quyền/quota, không ngăn một debugger có quyền cao và không bảo vệ trước swap/copy đã xảy ra **trước khi lock**. Cần kiểm tra kết quả, có fallback/fail policy phù hợp và tránh khóa lượng RAM lớn làm dịch vụ không ổn định.

**Đừng mlock toàn bộ vùng làm việc Argon2id hàng gigabyte chỉ vì “memory-hard”**, nếu chưa có đánh giá tài nguyên. Việc khóa nhiều RAM có thể tự gây DoS. Ưu tiên bảo vệ những **buffer secret nhỏ** theo threat model và giới hạn số KDF chạy đồng thời.

### Core dump là một lớp vận hành

Một crash dump có thể chứa **mật khẩu ứng viên, token reset, khóa API hoặc pepper**, dù ứng dụng không log chúng. Cấu hình quyền truy cập dump, chính sách thu thập, mã hóa, retention và thao tác hỗ trợ phải phù hợp dữ liệu nhạy cảm. Nếu cần dump để debug sự cố, tránh chuyển nguyên bản sang ticket hoặc đối tác không có quyền; không tự nhận việc “đã disable log” là đủ.

## 17. Xóa password ở frontend và clipboard: giới hạn thực tế

Với password được người dùng nhập hoặc password manager autofill:

- Trường input nên dùng **`type="password"`** để tránh lộ trực quan, nhưng nó không mã hóa hoặc tự zeroize dữ liệu trong JavaScript heap.
- Sau khi yêu cầu kết thúc, xóa trường hiển thị nếu phù hợp trải nghiệm, tránh giữ password trong state toàn cục hoặc log console.
- Không truyền password qua URL query, route parameter hoặc telemetry; dùng HTTPS cho truyền tải, validate và bảo vệ server.
- Với mật khẩu ngẫu nhiên hiển thị cho người dùng, nên có cách **sao chép an toàn** hoặc gửi thẳng tới password manager; cảnh báo rằng **clipboard có thể được ứng dụng khác đọc**.
- Nếu ứng dụng tự xóa clipboard, phải tránh xóa dữ liệu mới mà người dùng đã copy sau đó; hành vi xóa clipboard tùy OS, quyền API và lịch sử clipboard.
- Trên mobile, nên tránh lưu password trong state persisted, backup, screenshot nội dung nhạy cảm, analytics hoặc view debug; xem xét biện pháp hạn chế screenshot ở luồng phù hợp với UX và OS.

**Không có “xóa từ xa” đáng tin cậy đối với mật khẩu đã được hiển thị cho người dùng.** Người dùng có thể lưu trong password manager, clipboard history, ghi lại hoặc chụp ảnh. Đó là lý do giao diện/luồng phân phối credential phải được thiết kế an toàn ngay từ đầu, chứ không chỉ gọi `clear()` sau vài giây.

## 18. Quan sát và kiểm thử xóa mật khẩu mà không làm lộ bí mật

Memory clearing không nên chỉ được đánh giá bằng một lời hứa trong code review. Cần kiểm tra **mức bảo đảm mà nền tảng thực sự có thể hỗ trợ**, đồng thời không tạo kênh lộ mới khi kiểm thử.

### Kiểm thử unit cho buffer do mình sở hữu

Với ngôn ngữ có mutable bytes, tạo một **mẫu giả** rồi xác minh buffer đã bị ghi đè sau các đường đi:

```text
Test A: verify đúng           -> owned buffer đã zero
Test B: verify sai            -> owned buffer đã zero
Test C: KDF ném exception     -> owned buffer đã zero
Test D: input quá dài         -> xử lý/trả lỗi và xóa theo ownership
Test E: timeout/cancel        -> không để secret sống lâu ngoài dự kiến
Test F: async verify          -> chỉ wipe SAU khi tác vụ hoàn tất
Test G: rehash sau login      -> giữ đến last use rồi wipe
```

**Quan sát buffer chuyển thành số 0 không chứng minh mọi copy đã biến mất.** Nó chỉ xác nhận hành vi của **một vùng nhớ** trong bài test. Với C/C++, có thể xem xét assembly/build tối ưu hoặc kiểm tra API zeroization đang dùng không bị tối ưu bỏ; với managed runtime, phải chấp nhận giới hạn về GC và hidden copies.

### Kiểm thử ở ranh giới request

| Câu hỏi kiểm thử | Kết quả mong muốn |
| --- | --- |
| Login sai/KDF lỗi có đưa password vào JSON/stack trace không? | Không |
| Cổng API, proxy, APM, log collector có ghi raw body? | Không đối với đường xác thực nhạy cảm |
| Rehash sau verify có dùng lại password khi buffer đã xóa? | Không, kiểm soát đúng last use |
| MFA flow có giữ password plaintext đến khi người dùng nhập OTP? | Không; dùng trạng thái xác thực tạm |
| Async KDF bị cancel có còn buffer secret trong job/callback? | Có cleanup và lifetime rõ |
| Reset token hết hạn/đã dùng có bị log đầy đủ không? | Không; chỉ event code/correlation ID |
| Thư viện/native boundary có copy password không? | Hiểu và ghi nhận hạn chế; không tuyên bố bảo đảm vượt API |
| Crash dump/swap được phép lưu ở đâu, ai đọc được? | Quyền và retention được kiểm soát |
| Token/clipboard/browser state được dọn thế nào? | Tránh lưu lâu, có giao diện phù hợp, nêu giới hạn |

### Không dùng mật khẩu thật làm test vector

Khi kiểm thử encoding/zeroization, dùng chuỗi giả rõ ràng như `TEST_ONLY_NOT_A_REAL_SECRET`, không lấy password thật từ log hoặc database. Không chụp screenshot, heap dump hoặc core dump chứa dữ liệu production chỉ để “xác nhận đã wipe”. Nếu cần kiểm tra bộ nhớ trong môi trường kiểm thử, phải có kiểm soát truy cập và quy trình xóa artifact sau đó.

## 19. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| `password = null` hoặc `del password` rồi coi là zeroized | Vùng nhớ cũ có thể còn dữ liệu tới khi tái sử dụng/GC | Wipe vùng mutable sở hữu bằng API thích hợp; hạn chế String |
| Gọi `free()` trước rồi mới xóa | Use-after-free, hành vi không xác định trong native code | Xóa **trước** khi giải phóng |
| Dùng `memset` thường cuối hàm C | Compiler có thể tối ưu bỏ | `sodium_memzero`/`explicit_bzero`/primitive được hỗ trợ |
| Dùng `String` immutable rồi chỉ wipe một bản `byte[]` | Bản String vẫn có thể tồn tại | Giảm việc tạo String; hiểu giới hạn GC/runtime |
| Xóa buffer khi KDF bất đồng bộ chưa chạy xong | Verify sai hoặc data race | Await/callback xác nhận last use trước wipe |
| Clone password để gửi nhiều service | Tăng bản sao và bề mặt rò | Thu gọn pipeline, chỉ truyền dữ liệu khi cần |
| Giữ plaintext trong cache/job queue để retry | Secret có thể tồn tại lâu và bị backup/log | Không bền vững hóa plaintext; thiết kế retry khác |
| Ghi hex/base64/hash nhanh của password vào debug | Tạo thêm dữ liệu phục vụ tấn công | Log event code không chứa secret |
| Dùng `Buffer.fill(0)` rồi nói đã xóa cả password String | Hiểu sai phạm vi | Chỉ khẳng định buffer đó được ghi đè |
| Bỏ qua swap/core dump vì đã xóa sau request | Secret có thể đã được copy trước khi xóa | OS hardening, kiểm soát dump/swap/retention |
| Tin rằng memory-hard KDF tự xóa mọi bản sao plaintext | Rủi ro bộ nhớ vẫn còn | Đánh giá API KDF và vòng đời input riêng |
| Cắt password UTF-8 để dễ xử lý byte | Thay đổi bí mật, lỗi bcrypt legacy | Định nghĩa encoding, validate byte length và migration |
| Giữ plaintext đến khi MFA hoàn tất | Kéo dài thời gian secret còn sống | Tách verified password step khỏi MFA state |
| Xóa buffer từ nhiều task cùng lúc | Race, lỗi hoặc làm hỏng xử lý | Quyền sở hữu một nơi, lifetime rõ |
| Zeroize nhưng log reset token, session token | Vẫn có đường chiếm tài khoản | Redaction toàn bộ stack và TTL/one-time token |
| Tự viết wipe phức tạp bằng `ctypes`/pointer trick | Dễ phá runtime hoặc bỏ sót copy | Primitive được hỗ trợ, code đơn giản, kiểm thử |

## 20. Tình huống thực hành: generator tạo password ngẫu nhiên nhưng heap vẫn giữ bản sao

**Bối cảnh giả định:** dịch vụ cấp tài khoản tự tạo password 24 ký tự bằng CSPRNG, lưu Argon2id hash và hiển thị password một lần cho quản trị viên. Đội phát triển thực hiện:

```javascript
// PSEUDOCODE: anti-pattern minh họa, KHÔNG dùng nguyên vào production.
const generatedPassword = generatePasswordCSPRNG(); // trả String
const passwordBytes = Buffer.from(generatedPassword, "utf8");
const encodedHash = await argon2.hash(passwordBytes);

await database.saveHash(userId, encodedHash);
logger.info("New account password", { userId, generatedPassword });
passwordBytes.fill(0);
return { generatedPassword };
```

Đội phát triển kết luận: **“Đã xóa buffer nên mật khẩu không còn trong RAM.”**

### Phân tích các đường rò

1. **String gốc vẫn tồn tại:** `generatedPassword` là JavaScript String immutable, có thể còn trong heap sau khi `passwordBytes` được ghi đè.
2. **Logger tạo bản sao nguy hiểm:** log chứa password plaintext; retention của log có thể lâu hơn thời gian tồn tại trong RAM rất nhiều.
3. **Phản hồi chứa plaintext:** gửi cho quản trị viên có thể là yêu cầu nghiệp vụ, nhưng payload, reverse proxy, APM, browser, screenshot và clipboard có thể lưu secret. Cần đánh giá mô hình giao credential.
4. **Thư viện Argon2 có thể xử lý bản sao nội bộ:** việc `passwordBytes.fill(0)` chỉ xóa **buffer cụ thể** sau khi promise hoàn tất, không chứng minh thư viện không có bản sao.
5. **Không có chính sách vòng đời bên nhận:** quản trị viên có thể chia sẻ password qua email, lưu ở clipboard history hoặc dùng lại cho nhiều tài khoản.
6. **Chưa kiểm tra sự cố:** nếu `argon2.hash` hoặc `database.saveHash` ném lỗi, code không đi đến `passwordBytes.fill(0)` vì không có `finally`.

### Hướng sửa có kiểm soát

**Bước 1 — Ưu tiên không phát plaintext nếu không cần:** với onboarding, cân nhắc gửi một **liên kết thiết lập mật khẩu** có reset token CSPRNG, TTL, chỉ dùng một lần, được lưu digest và không lộ qua log. Người dùng tự đặt mật khẩu, server lưu KDF/salt phù hợp. Cách này tránh phải phát hành một password ngẫu nhiên qua quản trị viên.

**Bước 2 — Nếu bắt buộc phát password ngẫu nhiên:** dùng generator CSPRNG, xác định kênh phân phối an toàn, không ghi vào log/analytics/email tùy tiện, tránh String và copy không cần thiết trong runtime cho phép. Người nhận nên lưu trong password manager và thay mật khẩu theo policy khi cần.

**Bước 3 — Wipe sau lần sử dụng cuối, kể cả khi có lỗi:** dùng `try/finally` hoặc RAII/Drop với buffer sở hữu. Nếu code phải trả password dạng rõ cho người nhận, cần hiểu rằng **không thể xóa bản được trả về trước khi người nhận sử dụng**.

**Bước 4 — Giới hạn quyền và thời gian sống:** không giữ password trong job queue, worker retry, cache, biến global hoặc session state. Nếu phải đi qua nhiều dịch vụ, rà soát bản sao và vùng lưu.

**Bước 5 — Bảo vệ toàn stack:** HTTPS, response `Cache-Control: no-store` khi phù hợp, lọc log/trace/request body, giới hạn crash dump/swap và kiểm soát quyền hỗ trợ/giám sát.

**Bước 6 — Đo đúng kết quả:** kiểm thử buffer đã wipe trên success/error/cancel, quét log test và đánh giá clipboard/UI; không tuyên bố đảm bảo xóa toàn bộ RAM của máy hoặc thiết bị khách hàng.

### Câu hỏi rút ra

- Dùng Argon2id với salt mạnh có làm an toàn việc ghi password gốc vào log không?
- Có thể xóa `generatedPassword` String của Node.js bằng cách `passwordBytes.fill(0)` không?
- Tại sao `finally` và ownership của buffer quan trọng khi hàm hash/database có thể thất bại?
- Khi nào nên dùng reset/setup token thay vì gửi password ngẫu nhiên qua email?
- Biện pháp nào xử lý rủi ro **sau khi secret đã đi tới clipboard hoặc trình duyệt của người nhận**?

## 21. Checklist thiết kế và câu hỏi tự kiểm tra

### Checklist xử lý password trong bộ nhớ

- [ ] Đã xác định nơi mật khẩu dạng rõ xuất hiện từ **UI/HTTP parser → UTF-8 → KDF → kết thúc request**?
- [ ] Có phân biệt vùng **owned mutable bytes** có thể xóa với immutable String và bản sao do runtime/library tạo?
- [ ] Tránh giữ plaintext ở global state, cache, retry/job queue, tracing, analytics, exception và hỗ trợ khách hàng?
- [ ] Khi khả thi, dùng primitive zeroization phù hợp nền tảng, không dựa vào `free`, `del`, GC hoặc `memset` có thể bị tối ưu bỏ?
- [ ] Dùng `finally`, RAII/Drop hoặc cơ chế tương đương để xóa buffer cả trên đường lỗi/cancel?
- [ ] Chỉ wipe **sau last use**, không xóa khi KDF/FFI/async task còn đọc?
- [ ] Nếu phải chuyển Unicode sang byte, dùng **UTF-8 và normalization profile nhất quán**, xóa những buffer sở hữu mà không cắt âm thầm?
- [ ] Password hash mới dùng **Argon2id/scrypt/bcrypt/PBKDF2** với salt CSPRNG riêng và cost phù hợp, không lưu plaintext/ciphertext có thể giải mã?
- [ ] Verify dùng **salt/cost đã lưu**, không sinh salt mới rồi so hash trực tiếp?
- [ ] Nếu rehash sau login, giữ candidate đến khi tạo hash thay thế rồi wipe; tránh race với reset/đổi mật khẩu?
- [ ] Session/MFA dùng trạng thái xác thực tạm, không giữ plaintext password suốt các bước tiếp theo?
- [ ] Reset token/recovery code có TTL, phạm vi và one-time; không log raw token và có memory hygiene phù hợp?
- [ ] Đã đánh giá pepper/khóa HMAC ở secret manager/HSM, kiểm soát bản sao và rotation?
- [ ] Có chính sách OS cho swap, core dump, profiler/debugger, container snapshot và quyền truy cập?
- [ ] Browser/mobile/password manager/clipboard có thiết kế bảo vệ phù hợp; không hứa xóa sạch dữ liệu trên thiết bị người dùng?
- [ ] Có test đường success/failure/exception/async, rà soát log toàn stack và chấp nhận giới hạn GC/hidden copies?

### Câu hỏi tự kiểm tra

1. Tại sao password hashing bằng Argon2id với salt riêng không thay thế việc quản lý plaintext trong RAM?
2. Zeroization giảm nguy cơ nào, và vì sao không thu hồi được một bản password đã bị đọc lúc nó còn sống?
3. Gọi `free()`, `del` hoặc đặt biến bằng `null` có chắc xóa byte password không?
4. Tại sao `memset` thông thường ở cuối hàm C có thể bị compiler tối ưu bỏ? Nên ưu tiên những loại primitive nào?
5. `Zeroizing<Vec<u8>>` trong Rust giúp ích ở khía cạnh nào của ownership và cleanup? Nó có xóa String/bản sao FFI không?
6. Với Python, vì sao xóa `bytearray` chỉ có thể xem là best effort nếu password từng nằm trong `str`?
7. Với Node.js, vì sao `Buffer.fill(0)` không xóa được một JavaScript String đã tạo trước đó?
8. Tại sao không được wipe password buffer trước khi một KDF bất đồng bộ hoàn tất?
9. Nếu cần rehash password record sau login, khi nào mới là lần dùng plaintext cuối cùng?
10. Memory-hardness và memory locking trả lời hai câu hỏi bảo mật khác nhau nào?
11. Một crash dump/swap chứa password có thể bị lộ dù request đã dùng `finally` wipe buffer không? Vì sao?
12. Những bước nào có thể tạo thêm bản sao password khi chuyển Unicode string sang UTF-8 và gọi thư viện native?
13. Tại sao 72 **byte** của bcrypt không được kiểm tra bằng số ký tự Unicode hiển thị?
14. Khi ứng dụng sinh password ngẫu nhiên cho người dùng, điều gì xảy ra nếu log chứa password đó dù bộ nhớ đã zeroize?
15. Vì sao nên cân nhắc setup/reset token một lần có TTL thay vì gửi mật khẩu ngẫu nhiên dạng rõ qua email?
16. Khi kiểm thử zeroization, điều gì có thể xác minh chắc chắn ở **owned buffer**, và điều gì không nên tuyên bố về toàn bộ runtime/OS?

**Ghi nhớ:** **xóa mật khẩu khỏi bộ nhớ là giảm thời gian và phạm vi plaintext còn tồn tại**, không phải một phép bảo đảm rằng mọi bản sao đã biến mất. Hãy giảm copy và lifetime, dùng buffer có ownership rõ, xóa bằng primitive phù hợp **sau lần sử dụng cuối**, không ghi secret vào log/queue/dump và hiểu giới hạn của GC, compiler, OS, browser và clipboard. Kết hợp với **password KDF có salt CSPRNG và cost thích hợp**, MFA/passkey, rate limiting, reset token một lần, kiểm soát phiên và quyền truy cập để bảo vệ toàn bộ vòng đời mật khẩu.
