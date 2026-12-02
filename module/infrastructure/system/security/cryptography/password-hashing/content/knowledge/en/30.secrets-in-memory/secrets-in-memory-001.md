# Password trong memory: bảo vệ mật khẩu gốc trong bộ nhớ ứng dụng

## 1. Vì sao lưu mật khẩu an toàn vẫn phải quan tâm tới RAM?

Một ứng dụng đã lưu password hash bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2** với salt riêng và work factor phù hợp **vẫn cần nhận mật khẩu gốc** trong những lúc nhất định: đăng nhập, đăng ký, đổi hoặc đặt lại mật khẩu. Ở các thời điểm đó, chuỗi bí mật thường đi qua bàn phím, bộ nhớ client, kết nối HTTPS đã được giải mã, bộ nhớ ứng dụng và thư viện password hashing.

**Password trong memory** là cách gọi vấn đề bảo vệ **mật khẩu chưa băm** và những bản sao của nó trong RAM hoặc các vùng lưu tạm phát sinh khi xử lý. Đây là một phần khác với **password hashing at rest**:

- **At rest:** database lưu password verifier thay vì mật khẩu gốc; KDF làm tăng chi phí dò đoán ngoại tuyến nếu hash bị lộ.
- **In transit:** TLS bảo vệ mật khẩu khỏi bị đọc trên đường truyền giữa các điểm kết thúc bảo mật thích hợp.
- **In use / in memory:** khi một tiến trình cần xử lý mật khẩu gốc, bí mật có thể tồn tại trong object, buffer, request body, bản sao tạm, bộ nhớ thư viện, crash dump hoặc công cụ quan sát.

Ví dụ, một dịch vụ có thể dùng Argon2id đúng cách nhưng vô tình ghi toàn bộ JSON body của request đăng nhập vào hệ thống APM. Khi đó password gốc có thể xuất hiện trong dữ liệu giám sát dù database credential chỉ có hash an toàn.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; sử dụng salt, cost, nâng cấp hash và bảo vệ luồng đăng nhập. Kiểm soát mật khẩu trong RAM giúp hoàn thiện bức tranh đó: **không để bí mật xuất hiện ở các bản sao ngoài mục đích xác minh cần thiết**.

> **Nguyên tắc:** Chỉ đưa mật khẩu gốc qua những thành phần thật sự cần nó, **giữ trong bộ nhớ càng ngắn càng hợp lý**, không log/queue/cache/persist plaintext, xóa buffer có thể kiểm soát theo mức đảm bảo thực tế và hiểu rõ giới hạn của runtime. **Không thể hứa zeroization tuyệt đối chỉ bằng một dòng code trong ngôn ngữ có garbage collector.**

## 2. Mô hình đe dọa: RAM có thể bị lộ theo những cách nào?

Không phải kẻ tấn công từ Internet có thể tự do đọc RAM của server chỉ vì họ biết một email. **Quyền đọc bộ nhớ phụ thuộc vào mô hình đe dọa**, hệ điều hành, cấu hình, lỗ hổng và mức truy cập của đối phương.

| Tình huống | Đối phương có thể thấy gì? | Ý nghĩa phòng thủ |
| --- | --- | --- |
| **Lỗi ghi log/request body** | Plaintext trong log, trace, APM hoặc công cụ hỗ trợ | Đường lộ phổ biến dù không có quyền đọc RAM trực tiếp |
| **Crash dump / core dump** | Một phần hoặc toàn bộ bộ nhớ tại thời điểm tiến trình lỗi | Không nên mặc định dump chỉ chứa thông tin vô hại |
| **Heap snapshot / profiler** | Các object, chuỗi, buffer còn tồn tại | Quyền debug và quyền tải snapshot phải được kiểm soát |
| **Lỗ hổng đọc bộ nhớ trong process** | Vùng RAM được khai thác có thể bao gồm plaintext | Giảm số bản sao và thời gian sống giúp thu hẹp bề mặt, không loại bỏ mọi nguy cơ |
| **Malware hoặc quyền admin/root** | Có thể quan sát RAM, input, file hoán đổi và nhiều kênh khác | Zeroization đơn thuần không chống được đối phương kiểm soát host |
| **Swap, hibernation, snapshot VM/container** | Trang nhớ hoặc image có thể được ghi ra storage | Cần chính sách OS, encryption, retention và quyền truy cập |
| **Client bị XSS/mã độc** | Giá trị input và request trước khi mã hóa | TLS và hash phía server không tự ngăn được việc đọc plaintext trên client đã bị chiếm |
| **Bản sao bất đồng bộ** | Message queue, retry payload hoặc job có chứa password | Cần thiết kế luồng không đưa plaintext sang thành phần không cần thiết |

### Biện pháp nào thuộc phạm vi này?

- **Giảm bề mặt lộ do ứng dụng**: tránh log, tránh giữ password trong session/cache, hạn chế object sống lâu.
- **Tăng cứng hệ thống**: hạn chế debug/ptrace, core dump, snapshot, swap và quyền truy cập vận hành theo môi trường.
- **Bảo vệ client**: hạn chế XSS và code bên thứ ba, không lưu password vào localStorage hay analytics.
- **Kiến trúc mật mã đúng**: KDF/password verifier vẫn bắt buộc, kể cả khi xử lý RAM tốt.

Nếu attacker đã có quyền chạy mã tùy ý trong cùng tiến trình **đúng lúc người dùng nhập mật khẩu**, việc xóa một buffer sau khi xử lý **không thể bảo đảm** attacker không quan sát được bí mật trước đó. Phải kết hợp kiểm soát truy cập, cô lập tiến trình và khắc phục lỗ hổng.

## 3. Vòng đời mật khẩu trong bộ nhớ

Mật khẩu thường đi qua nhiều điểm và mỗi điểm có thể tạo bản sao:

~~~mermaid
flowchart TD
    A["Bàn phím / password manager"] --> B["Password input trên client"]
    B --> C["Serialize request / TLS"]
    C --> D["TLS termination / gateway"]
    D --> E["HTTP request body trong ứng dụng"]
    E --> F["Unicode policy + validation + denylist"]
    F --> G["Password KDF verify hoặc hash"]
    G --> H["Kết quả: đúng/sai hoặc verifier có salt/cost"]
    H --> I["Database lưu verifier, không lưu password"]
    D -. "Rủi ro: access log/body capture" .-> X["Log / trace / crash dump"]
    E -. "Rủi ro: bản sao object" .-> X
    F -. "Rủi ro: analytics / job payload" .-> X
~~~

### Bí mật tồn tại ở giai đoạn nào?

| Giai đoạn | Dữ liệu trong memory | Thiết kế nên hướng tới |
| --- | --- | --- |
| **Nhập trên client** | Plaintext ở DOM/native widget, password manager và bản sao do runtime tạo | Không ghi ra storage/console; tránh XSS và script thu thập dữ liệu |
| **HTTP/TLS** | Byte request đã mã hóa trên mạng, plaintext tại điểm kết thúc TLS | TLS đúng cấu hình; gateway không log request body nhạy cảm |
| **Parse/validation** | Chuỗi Unicode và byte UTF-8, có thể thêm bản copy normalized | Hạn chế copy và thời gian tồn tại; giới hạn kích thước |
| **Denylist / policy** | Plaintext hoặc giá trị sau quy tắc Unicode | Kiểm tra trong phạm vi request; không gửi plaintext đến dịch vụ ngoài |
| **KDF** | Byte password, salt, workspace của thuật toán | Thư viện đáng tin cậy, cost/giới hạn tài nguyên phù hợp |
| **Verify xong** | Kết quả xác minh, record, các buffer tạm có thể còn tham chiếu | Không đưa password vào session, event, queue hoặc response |
| **Đổi/reset** | Password cũ (nếu yêu cầu) và password mới | Xử lý độc lập; lưu verifier mới, thu hồi session/token theo chính sách |

**Không đặt mục tiêu bất khả thi:** “Plaintext chưa bao giờ ở RAM”. Password-based login **bắt buộc** xử lý dữ liệu do người dùng gửi ở một số thành phần. Mục tiêu thực tế là giới hạn **số nơi, số bản sao, thời gian sống và quyền có thể đọc** nó.

## 4. String và buffer khác nhau về khả năng kiểm soát dữ liệu

Ở nhiều ngôn ngữ, `String` là một đối tượng **bất biến** (*immutable*). Khi tạo ra nó, ứng dụng thường không thể ghi đè trực tiếp dữ liệu bên trong theo một cam kết công khai của runtime.

| Môi trường | Kiểu phổ biến | Điều cần hiểu |
| --- | --- | --- |
| **Python** | `str` và `bytes` bất biến; `bytearray` thay đổi được | Không thể bảo đảm xóa các bản sao `str`/`bytes` hoặc bản copy trong C extension |
| **Java** | `String` bất biến; `char[]`/`byte[]` sửa được | `Arrays.fill()` xóa mảng do code sở hữu, không xóa các bản sao hay vùng VM khác |
| **JavaScript browser** | `string` bất biến; `Uint8Array` sửa được | Giá trị còn trong DOM, JS string, request serializer và browser internals |
| **Node.js** | `string` bất biến; `Buffer` sửa được | `buffer.fill(0)` chỉ tác động lên buffer cụ thể; thư viện và I/O có thể copy |
| **Go** | `string` bất biến; `[]byte` sửa được | Chuyển đổi giữa `string` và `[]byte` có thể tạo bản sao; GC và runtime vẫn ảnh hưởng |
| **Rust** | `String`/`Vec<u8>` có vùng nhớ do ứng dụng quản lý | Các công cụ như zeroization giảm rủi ro nhưng không xóa những bản sao trước đó hay vùng thiết bị |
| **C/C++** | Buffer do ứng dụng quản lý, có thể xóa tường minh | Compiler tối ưu có thể bỏ các lệnh memset thông thường khi coi dữ liệu không còn dùng |

### Vì sao `password = None` không đủ?

Ví dụ Python:

~~~python
password = get_password_from_request()  # Giả sử trả về str.
# ... xác minh ...
password = None
~~~

Gán `None` chỉ làm biến `password` không còn tham chiếu trực tiếp đến object cũ. Nó **không ghi số 0 lên vùng RAM chứa object**, không loại bỏ các bản sao trong request parser và không bảo đảm hệ điều hành chưa đưa trang nhớ vào snapshot/swap.

Trong ngôn ngữ có garbage collector, thời điểm và cách thu hồi bộ nhớ còn phụ thuộc runtime. Ngay cả khi object được giải phóng, nội dung trước đó có thể tồn tại trong trang nhớ cho tới khi bị ghi đè. **Giảm tham chiếu là hữu ích cho vòng đời object, nhưng không đồng nghĩa zeroization.**

### Bản sao xuất hiện khi nào?

- Ghép chuỗi hoặc `format` mật khẩu vào thông điệp lỗi.
- Gọi `encode("utf-8")` trên `str` tạo `bytes` mới.
- Gọi `decode()` trên `bytes` tạo `str` mới.
- `normalize("NFC")` hoặc thao tác Unicode có thể sinh chuỗi mới.
- Thư viện KDF nhận dữ liệu theo FFI hoặc xử lý bên trong C/Rust/native code.
- Serialize JSON, retry HTTP request, middleware copy body hoặc lưu debug context.
- Chuyển đổi về `String` để gọi API chỉ nhận chuỗi bất biến.

Tối ưu chỉ một buffer **không có nghĩa** các bước khác không còn chứa plaintext.

## 5. Một mô hình phòng thủ theo bề mặt rò rỉ

| Bề mặt | Lỗi thường gặp | Kiểm soát cần ưu tiên |
| --- | --- | --- |
| **Access log** | Ghi toàn bộ `POST /login` JSON | Tắt body logging ở đường nhạy cảm, không whitelist field password |
| **Exception** | Exception message chứa `password=...` | Trả reason code; lọc/redact secret trước khi ghi |
| **APM/tracing** | Tự động capture request attributes/body | Bộ lọc ở agent trước khi gửi; test cấu hình khi nâng phiên bản |
| **Heap profiler** | Snapshot chứa `str`/`byte[]` mật khẩu | Bảo vệ quyền debug, thời hạn lưu và nơi xuất snapshot |
| **Crash/core dump** | Dump lưu plaintext đang được xử lý | Hạn chế hoặc vô hiệu dump phù hợp môi trường; bảo vệ storage/retention |
| **Swap/VM snapshot** | Trang RAM được ghi ra đĩa hoặc ảnh VM | Mã hóa storage, giới hạn quyền snapshot, cân nhắc mlock khi hợp lý |
| **Session/cache** | Lưu plaintext để re-auth không cần hỏi user | Chỉ lưu session ID/token và trạng thái, không lưu password |
| **Job/queue** | Đưa password vào worker để hash sau | Hash trong luồng được kiểm soát; queue chỉ metadata không chứa plaintext |
| **Crash reporter client** | Gửi form state hoặc screenshot chứa password | Redact trường bí mật, không thu raw event/screenshot nhạy cảm |
| **Clipboard** | Copy password và giữ lâu ngoài ý muốn | Hỗ trợ password manager, tránh thao tác clipboard không cần thiết |

### Ưu tiên thực tế

Trong nhiều hệ thống web, **ngăn ghi log, trace và job payload** có thể giảm rủi ro rõ rệt hơn cố đưa mọi chuỗi JavaScript/Python thành buffer có thể xóa. Cả hai lớp đều có ích nhưng phải sắp theo **mô hình đe dọa và nguồn lực**:

1. Loại bỏ **plaintext ở nơi không cần thiết**.
2. Hạn chế **phạm vi xử lý** và số component nhận password.
3. Giảm thời gian sống và số bản copy có thể kiểm soát.
4. Bổ sung hardening OS/runtime và đo hiệu quả bằng test.

Không dùng khả năng zeroization như cái cớ để cho phép log password trong vài giây rồi xóa log sau.

## 6. Các nguyên tắc xử lý password tạm thời

Một quy trình được quản trị tốt có thể đặt ra các quy tắc:

1. **Nhận password chỉ ở các endpoint cần nó**, qua HTTPS và trong body thích hợp; không đưa vào URL/query string.
2. **Kiểm tra kích thước và loại input sớm**, để tránh request khổng lồ và lỗi decode.
3. **Không lưu plaintext vào database**, file tạm, cookie, cache, message queue hoặc telemetry.
4. **Không trả password trong response** kể cả khi xác minh thất bại.
5. **Không truyền sang service khác** nếu service hiện tại có thể thực hiện KDF đúng cách trong một trust boundary đã xác định.
6. Dùng **thư viện password hashing đáng tin cậy**; không tự thiết kế password KDF hoặc tạo vòng lặp SHA-256.
7. Áp dụng **Unicode policy nhất quán** trước khi hash và verify; không tự trim/casefold/lowercase mật khẩu.
8. Hạn chế **số bản sao**, đặc biệt tránh chuyển qua lại `str`/`bytes` nhiều lần không cần thiết.
9. **Giải phóng tham chiếu và xóa buffer có thể sở hữu** sau khi xử lý; không hứa xóa được mọi bản sao.
10. Giám sát việc **không xuất hiện mật khẩu trong log/trace/dump** bằng test an toàn thay vì dựa vào tuyên bố thiết kế.

**Vòng đời ngắn** không có nghĩa chỉ tối ưu thời gian CPU của KDF. Một request cần chạy password KDF vài trăm mili giây có thể giữ plaintext trong RAM suốt khoảng đó. Điều quan trọng là không giữ nó **sau khi đã hoàn thành**, hoặc chuyển nó sang nơi không cần.

## 7. Best-effort zeroization: làm được gì và không làm được gì?

**Zeroization** là ghi đè dữ liệu bí mật trong một vùng nhớ có thể ghi, thường bằng số 0, khi không còn cần thiết.

Một phép xóa có thể hữu ích nếu:

- Code **sở hữu chính xác buffer** đang chứa bí mật.
- Buffer **thay đổi được** và vùng nhớ không bị bộ tối ưu bỏ qua thao tác xóa.
- Xóa sau khi thao tác dùng bí mật đã hoàn tất.
- Không dựa vào kết quả xóa đó để khẳng định mọi copy trong runtime/thư viện/OS cũng đã biến mất.

### Các giới hạn thường bị bỏ qua

- **Garbage collector:** không bảo đảm object bất biến bị ghi đè ngay khi không còn tham chiếu.
- **Compiler/JIT optimization:** một phép `memset()` thông thường ở C có thể bị tối ưu bỏ nếu trình biên dịch chứng minh buffer không còn dùng. Cần primitive xóa bảo mật phù hợp platform/thư viện đã được đánh giá.
- **FFI/native library:** dữ liệu có thể được copy sang native memory, stack hoặc workspace của KDF; xóa buffer gốc không xóa tất cả copy.
- **CPU register/cache:** code cấp cao không cung cấp khả năng đảm bảo xóa mọi dấu vết microarchitectural.
- **Swap/core dump trước lúc xóa:** bản sao đã được ghi ra storage không biến mất khi xóa RAM hiện tại.
- **Runtime strings:** `str`, `String` và JS `string` không có hợp đồng zeroize portable.
- **Async operations:** xóa buffer trước khi KDF hoặc mạng dùng xong sẽ làm hỏng dữ liệu; phải xác định vòng đời hoàn tất.

**Không xem `gc.collect()`, `del password`, `password = ""`, hoặc `buffer.fill(0)` là bằng chứng mật khẩu đã bị xóa khỏi toàn hệ thống.**

Một hệ thống có thể không có khả năng zeroization mạnh ở tầng ứng dụng web. Khi đó hãy ưu tiên **không tạo bản sao không cần**, không giữ secrets lâu và ngăn các kênh lộ thực tế, đồng thời ghi rõ giới hạn đảm bảo.

## 8. Ví dụ Python: quản lý một buffer mật khẩu có thể sửa

Trong Python, `str` và `bytes` là bất biến; `bytearray` có thể ghi đè. Ví dụ minh họa cách **thu hẹp vòng đời của một buffer cụ thể**, còn password KDF vẫn chạy bằng thư viện `argon2-cffi`.

**Đây là ví dụ giảng dạy, không phải cam kết xóa sạch mật khẩu khỏi RAM.** Đầu vào `password_buffer` được giả định là một buffer UTF-8 đã được tạo trong lớp nhận request; việc parser tạo buffer đó **có thể đã sinh bản sao khác**. Trong đoạn code, `bytes(password_buffer)` cũng tạo một bản sao bất biến tạm thời mà Python không cho xóa chắc chắn.

~~~python
# Cài đặt: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; phải benchmark trên hạ tầng thật.
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_transient_password(
    stored_phc: str, password_buffer: bytearray
) -> bool:
    """Tiêu thụ và ghi đè buffer thuộc quyền sở hữu của hàm."""
    if not isinstance(password_buffer, bytearray):
        raise TypeError("Expected a mutable bytearray")

    try:
        # Giới hạn byte phòng DoS; ở production phải phù hợp policy.
        if not (1 <= len(password_buffer) <= 4096):
            return False

        # Tạo bản copy bytes cho API thư viện. Bản copy này không
        # được Python bảo đảm xóa, kể cả sau khi hàm kết thúc.
        supplied_copy = bytes(password_buffer)
        try:
            return bool(hasher.verify(stored_phc, supplied_copy))
        except (VerificationError, InvalidHashError):
            return False
    finally:
        # Best effort: chỉ ghi đè bytearray ĐƯỢC TRUYỀN VÀO.
        password_buffer[:] = b"\x00" * len(password_buffer)


# Code tích hợp thật cần nhận input từ request body và không log giá trị.
# Không tạo mật khẩu production bằng literal trong source code.
~~~

**Khi dùng đoạn mã:**

- Hàm **thay đổi buffer của caller** — đây phải là một hợp đồng ownership rõ ràng. Sau khi gọi, không dùng `password_buffer` để làm tác vụ khác.
- Xóa trong `finally` để bao gồm cả trường hợp verify trả sai hoặc ném lỗi đã dự kiến.
- `PasswordHasher.verify()` được dùng để xử lý verifier/salt/cost; không tự so `password == hash`.
- Nếu framework trước đó tạo `str` từ JSON, **chuỗi đó vẫn có thể tồn tại** ngay cả khi bytearray sao chép của nó đã được xóa.
- Phép xóa bằng cách gán `bytearray[:]` là **best effort** trong Python, không phải primitive bảo đảm chống compiler/runtime/OS snapshots.
- Phải xác định policy UTF-8/Unicode khi tạo hash và verify; code minh họa giả định byte password đã được mã hóa theo cùng chính sách.

Trong sản phẩm thật, ưu tiên **API cấp cao của thư viện mật mã** và một thiết kế an toàn có thể kiểm chứng. Không hạ xuống API native tự chế chỉ để tuyên bố “đã zeroize”.

## 9. Ví dụ Java: vì sao `char[]` thường được dùng thay `String`?

Ở Java, `char[]` là mảng có thể sửa; một đối tượng `String` thì không cung cấp phương thức ghi đè nội dung. Với một UI Swing, `JPasswordField.getPassword()` cung cấp một mảng ký tự để ứng dụng xử lý và xóa.

~~~java
import java.util.Arrays;
import javax.swing.JPasswordField;

public final class PasswordBufferExample {
    public static boolean checkPassword(
            JPasswordField field,
            PasswordVerifier verifier) {
        char[] supplied = field.getPassword();
        try {
            // PasswordVerifier ở đây là interface của ứng dụng,
            // phải dùng thư viện KDF đáng tin cậy và đúng encoding.
            return verifier.verify(supplied);
        } finally {
            Arrays.fill(supplied, '\0');
            field.setText("");
        }
    }

    public interface PasswordVerifier {
        boolean verify(char[] password);
    }
}
~~~

Đoạn mã thể hiện **một hợp đồng code sử dụng mảng có thể xóa**, không phải triển khai password KDF. `verifier.verify()` phải được viết bằng thư viện phù hợp với dữ liệu hash đã lưu và chính sách Unicode/byte.

**Giới hạn:**

- `Arrays.fill()` chỉ xóa **mảng được trả về** từ `getPassword()`, không chứng minh mọi copy trong widget, thư viện hoặc JVM đã bị xóa.
- `field.setText("")` dọn giá trị hiển thị/biểu mẫu, không có nghĩa mọi dấu vết UI và heap đã biến mất.
- Nếu `verifier` chuyển `char[]` thành `String`, việc dùng mảng ban đầu không loại trừ bí mật tồn tại ở `String`.
- Java `char` là đơn vị **UTF-16 code unit**, không phải một code point Unicode cho mọi ký tự. KDF thường cần byte với encoding nhất quán.

Mục tiêu thực tế là **giảm số bản sao có thể tránh và xóa những buffer do ứng dụng sở hữu** — không coi một kỹ thuật UI là bằng chứng host hoàn toàn chống memory disclosure.

## 10. JavaScript và browser: không có nút “xóa mọi string trong RAM”

Trình duyệt thường lưu giá trị mật khẩu từ `<input type="password">` thành **JavaScript string** nếu ứng dụng đọc `input.value`. String đó là bất biến, và browser có thể có các bản sao khác trong form state, renderer, autofill hoặc request serialization.

Ví dụ với một buffer UTF-8 tạm:

~~~javascript
const encoder = new TextEncoder();

async function consumePasswordForOperation(passwordString, operation) {
  const buffer = encoder.encode(passwordString);
  try {
    // operation là API đã được thẩm định.
    // Có thể copy buffer hoặc dữ liệu từ các bước khác.
    return await operation(buffer);
  } finally {
    buffer.fill(0); // Chỉ xóa Uint8Array này, sau khi operation kết thúc.
  }
}
~~~

Hàm này **không zeroize** `passwordString` hoặc giá trị của input DOM. Nó cũng không xóa bản sao do `operation` hoặc Web API tạo ra. Hãy phân biệt **dọn một buffer do ứng dụng sở hữu** với **bảo đảm mật khẩu không còn trên máy người dùng**.

### Bảo vệ phía client cần gì hơn?

1. Không lưu mật khẩu vào `localStorage`, `sessionStorage`, IndexedDB, service worker cache hoặc state persistence.
2. Không gửi password vào URL/query string, analytics, error-reporting, console hoặc event của third-party script.
3. Giảm **XSS** và các script không đáng tin có quyền truy cập form; áp dụng CSP và các biện pháp hardening thích hợp.
4. Hỗ trợ password manager/autofill; không bắt buộc ghi mật khẩu vào state toàn cục nếu form có thể xử lý trực tiếp khi submit.
5. Xóa giá trị input khỏi UI khi rời luồng/hoàn tất nếu phù hợp UX, nhưng **không tuyên bố** thao tác đó xóa mọi bản sao RAM.
6. Dùng HTTPS và chống CSRF cho các thao tác nhạy cảm dựa trên cookie; client-side encryption tùy ý không thay TLS hoặc KDF ở server.

**Một password được băm ở browser rồi gửi digest lên server để đăng nhập có thể biến digest thành “password tương đương” (pass-the-hash)** nếu server chấp nhận trực tiếp digest như credential. Đừng tự triển khai cơ chế này chỉ vì muốn tránh gửi plaintext tới backend; nó cần giao thức xác thực được thẩm định riêng.

## 11. Memory-hard KDF không đồng nghĩa plaintext được bảo vệ trong RAM

**Argon2id** và **scrypt** được thiết kế để việc thử đoán mật khẩu cần tài nguyên bộ nhớ/CPU đáng kể. Đây là lợi thế trước một attacker có **bản sao hash** và muốn thử rất nhiều ứng viên ngoại tuyến.

Nhưng cơ chế **memory-hard** không tự giải quyết:

- Một bản sao password trong JSON body log.
- Chuỗi password còn nằm trong heap snapshot của API.
- Malware đọc giá trị input trong browser.
- Worker queue giữ plaintext trong nhiều giờ.
- Crash dump được upload vào hệ thống hỗ trợ bên thứ ba.

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Memory-hard KDF** | Tăng chi phí thử một ứng viên mật khẩu ngoại tuyến | Argon2id có `m`, `t`, `p` |
| **Memory safety** | Giảm lỗi truy cập bộ nhớ trái phép hoặc tràn bộ nhớ | Kiểm soát bounds, runtime an toàn bộ nhớ |
| **Secret lifetime minimization** | Giảm thời gian tồn tại của plaintext và các bản sao | Không queue password, dọn buffer, tránh log |
| **Memory isolation/hardening** | Hạn chế thành phần hoặc quyền có thể đọc RAM | Quyền debug/ptrace, cô lập process, chính sách dump |
| **Zeroization** | Ghi đè vùng nhớ cụ thể khi không còn dùng | Xóa buffer mutable bằng primitive phù hợp |

Không dùng các từ này thay thế cho nhau. **Một password được hash bằng Argon2id vẫn từng hiện diện trong RAM** khi server nhận request.

## 12. KDF parameters và ngân sách RAM trong luồng đăng nhập

Xử lý mật khẩu tạm thời phải đi cùng capacity planning. Một bot có thể gửi nhiều request login, khiến server chạy đồng thời nhiều phép tính Argon2id/scrypt tốn bộ nhớ.

Ví dụ giả định:

| Cấu hình minh họa | Số KDF đồng thời | RAM KDF danh nghĩa |
| --- | ---: | ---: |
| Argon2id dùng 64 MiB | 5 | 320 MiB |
| Argon2id dùng 64 MiB | 16 | 1.024 MiB |
| Argon2id dùng 128 MiB | 16 | 2.048 MiB |

Đây chỉ là phép tính `memory_per_KDF × concurrency`, chưa tính overhead, allocator, web worker, DB, runtime hoặc các bước xử lý khác. **Không có nghĩa hệ thống chắc chắn dùng đúng các con số RAM đó**; cần benchmark trên hạ tầng và thư viện thực.

### Các biện pháp cần kết hợp

- Áp dụng **rate limit nhiều chiều trước KDF**: IP đáng tin, định danh, cặp, tenant/global.
- Giới hạn số phép KDF đang chạy bằng **semaphore hoặc worker pool hữu hạn**.
- Không tạo hàng đợi vô hạn chứa plaintext password: khi quá tải, từ chối có kiểm soát hoặc thiết kế queue chỉ giữ thông tin không nhạy cảm.
- Giới hạn kích thước request/password phù hợp để tránh tiêu thụ bộ nhớ không cần thiết.
- Từ chối hash format hoặc cost bất thường theo allowlist; không cấp phát vô hạn RAM chỉ vì chuỗi verifier tuyên bố `m` rất lớn.
- Giám sát p95/p99, RAM peak, queue wait, timeout và tỷ lệ bị throttle.

**Không giảm password hashing xuống SHA-256 trực tiếp để giảm chi phí RAM**. Đây là đánh đổi nguy hiểm cho bảo vệ hash ngoại tuyến; phải giải quyết bằng kiểm soát tải và tham số KDF được benchmark.

## 13. Salt, pepper và các secret khác trong bộ nhớ

Không phải mọi dữ liệu đi qua KDF đều có mức bí mật giống nhau:

| Dữ liệu | Có bí mật không? | Chính sách xử lý |
| --- | --- | --- |
| **Password plaintext** | Có | Giữ ngắn hạn trong request, không log/persist |
| **Salt ngẫu nhiên** | Thông thường **không** | Lưu cùng verifier, mỗi lần tạo hash sinh mới |
| **Password verifier** | Không phải plaintext nhưng vẫn là dữ liệu nhạy cảm có thể bị dò đoán | Bảo vệ DB/backup, giới hạn truy cập, không log tùy tiện |
| **Pepper** | Có, nếu hệ thống dùng | Lưu ngoài DB, secret manager/HSM, giới hạn thời gian lưu plaintext key trong process |
| **Reset token** | Có, khi còn hiệu lực | Token CSPRNG một lần, TTL, chỉ lưu digest/metadata phù hợp |
| **Session/refresh token** | Có, vì mang quyền truy cập | Không log, bảo vệ cookie/storage, rotate/revoke |
| **HMAC key/khóa ký** | Có | Quản lý khóa, phân quyền, rotation và không nhúng source code |

### Pepper trong RAM có đặc biệt không?

Nếu ứng dụng tải pepper vào một biến global và giữ mãi trong bộ nhớ, attacker có quyền đọc RAM của process có thể lấy pepper, dù pepper nằm ngoài database. Vì vậy:

- Xác định **threat model**: pepper bảo vệ trước **DB-only compromise** tốt hơn khi host và secret manager không bị lộ; nó không tự bảo vệ nếu attacker đã đọc được RAM nơi pepper được dùng.
- Giới hạn quyền lấy pepper và cách ứng dụng quản lý phiên bản khóa.
- Nếu dùng HSM/secret manager để thực hiện một thao tác thay vì xuất khóa raw, đánh giá chi phí, giao thức và khả năng hoạt động của dịch vụ đó.
- Không lưu pepper trong environment dump, debug endpoints hoặc crash report nếu có thể tránh.
- Không xem pepper là thay thế salt hoặc password KDF chuyên dụng.

**Salt không phải bí mật cần zeroize**, nhưng password, reset token và pepper phải được bảo vệ theo vòng đời phù hợp.

## 14. Architecture: password nên dừng ở đâu?

Một ứng dụng microservice có thể có gateway, auth service, profile service, analytics, notification và queue. Nếu gửi nguyên password tới tất cả thành phần “để tiện xử lý”, số điểm có thể bị lộ tăng mạnh.

~~~mermaid
flowchart LR
    U["Người dùng"] --> G["HTTPS Gateway"]
    G --> A["Identity / Auth Service"]
    A --> K["Password KDF library"]
    K --> A
    A --> D["Credential DB: verifier"]
    A --> S["Session/token service"]
    A --> N["Notification: sự kiện đã ẩn bí mật"]
    G -. "Không capture password body" .-> L["Log / APM"]
    A -. "Không đưa plaintext vào event" .-> Q["Queue / Event bus"]
~~~

Thiết kế nên đặt **trust boundary rõ ràng**:

1. Gateway nhận và chuyển tiếp đúng request nhưng không ghi lại body nhạy cảm.
2. Identity service là nơi **duy nhất hoặc số nơi tối thiểu** cần xử lý plaintext password.
3. KDF chạy tại thành phần đã được cấp quyền, nhận đúng byte theo Unicode policy và trả verifier hoặc kết quả verify.
4. DB lưu hash có salt/cost và thông tin cần xác minh, không lưu password hoặc một bản copy tạm.
5. Notification service chỉ cần sự kiện “mật khẩu đã đổi”/“reset hoàn tất”, không cần plaintext, hash hay reset token.
6. Session service cấp token sau khi auth policy thành công, **không cần biết password người dùng**.

### Lưu ý TLS termination

Mật khẩu được bảo vệ **trên đường truyền bằng TLS** cho tới điểm termination. Sau điểm đó, reverse proxy/gateway có thể nhìn thấy plaintext request body. Vì vậy phải bảo vệ:

- TLS giữa các service nếu kiến trúc yêu cầu.
- Quyền đọc memory/debug của gateway.
- Logging ở proxy và WAF, kể cả chế độ “debug capture” tạm.
- Các công cụ replay request và tracing middleware.

Đừng chỉ kiểm tra code auth service rồi bỏ qua nơi kết thúc TLS hoặc công cụ thu thập request trước nó.

## 15. Vì sao không đưa password vào background job?

Giả sử đội phát triển muốn giảm độ trễ đăng ký bằng cách đưa job vào queue:

~~~text
POST /register
  -> ghi { email, raw_password } vào queue
  -> worker đọc queue sau vài phút
  -> tạo Argon2id hash và lưu DB
~~~

Cách này tạo một bản sao plaintext có thể được lưu trên đĩa, sao chép giữa broker, giữ trong retry queue/dead-letter queue, backup và log vận hành. Nó cũng kéo dài tuổi thọ của password vượt quá request ban đầu.

**Hướng phù hợp hơn:**

~~~text
POST /register
  -> validate + denylist + password KDF trong vùng xử lý được kiểm soát
  -> lưu password verifier vào DB
  -> queue { user_id, registration_event_id } để gửi thông báo
~~~

KDF vẫn cần tài nguyên; hãy **giới hạn đồng thời và backpressure** thay vì đẩy password plaintext qua queue. Nếu hệ thống cần một pipeline tác vụ có bảo mật đặc biệt, phải có threat model, mã hóa payload, retention và kiểm soát quyền rõ ràng; **không coi encrypt queue password là phương án mặc định thay việc tránh giữ plaintext**.

### Rehash sau đăng nhập thành công

Để nâng từ bcrypt/PBKDF2/scrypt cũ lên Argon2id, ứng dụng thường **rehash ngay trong request đăng nhập** sau khi xác minh mật khẩu đúng, bởi đây là lúc plaintext có sẵn hợp lệ. Nếu defer công việc sang background job bằng cách truyền plaintext, nó kéo dài vòng đời bí mật.

Nếu không thể rehash ngay theo SLO, có thể hoãn tới lần xác minh hợp lệ tiếp theo hoặc yêu cầu đặt lại theo chính sách. Không lưu plaintext “để rehash sau”.

## 16. Unicode và các bản sao phát sinh khi chuẩn hóa

Mật khẩu có thể chứa Unicode tiếng Việt, emoji, dấu kết hợp hoặc khoảng trắng. Khi xử lý:

- JavaScript `string.length` thường đếm UTF-16 code unit, Python `len(str)` đếm Unicode code point; thư viện KDF xử lý byte đầu vào.
- Hai chuỗi nhìn giống nhau (ví dụ `é` dựng sẵn và `e + dấu sắc kết hợp`) có thể có byte UTF-8 khác nhau.
- Nếu hệ thống dùng NFC, normalization có thể sinh **một chuỗi mới trong RAM**, tạo thêm bản sao plaintext.
- Nếu hệ thống **không** dùng normalization, phải verify đúng chuỗi/byte đã được dùng khi tạo verifier.
- Không tự lower/trim/strip dấu để “giảm lỗi gõ”; điều này thay đổi bí mật và có thể giảm số chuỗi phân biệt được.
- Khi di chuyển Unicode policy, lưu version và xác minh theo quy tắc cũ rồi cập nhật có điều kiện.

### Thiết kế pipeline thực tế

~~~text
Raw UTF-8 request bytes
  -> strict decode + giới hạn kích thước
  -> Unicode policy có version (nếu có)
  -> denylist cho mật khẩu mới
  -> encode UTF-8
  -> password KDF
  -> chỉ lưu verifier, bỏ các tham chiếu input không cần
~~~

Không thể tránh **mọi** bản copy ở pipeline high-level, nhưng có thể tránh lưu password ở nhiều định dạng lâu dài hoặc log từng giai đoạn. Kiểm tra kích thước cả trước và sau normalization để giảm nguy cơ quá tải.

## 17. Tạo verifier và xác minh đúng cách

Kiểm soát RAM phải đi cùng cách sử dụng password KDF đúng:

| Tác vụ | Nên làm | Không nên làm |
| --- | --- | --- |
| **Tạo mật khẩu mới** | Kiểm tra policy/denylist; Argon2id/scrypt/bcrypt/PBKDF2 có salt mới; lưu metadata | Lưu plaintext rồi băm sau; SHA-256(password) trực tiếp |
| **Đăng nhập** | Rate limit trước KDF; thư viện `verify()` dùng salt/cost của record | Tự so chuỗi password với hash; log input để debug |
| **Đổi mật khẩu** | Re-auth/step-up, tạo verifier mới, CAS và revoke session | Lưu password cũ/mới vào audit payload |
| **Đặt lại** | Token random, TTL, dùng một lần; KDF mật khẩu mới; revoke phiên cũ | Gửi mật khẩu qua email; giữ raw password trong queue |
| **Nâng cost** | Sau verify thành công, rehash từ password vừa nhập và cập nhật có điều kiện | Hash lại chuỗi encoded hash cũ và coi là password |
| **So sánh token/digest bí mật** | Hàm so sánh phù hợp, ví dụ `hmac.compare_digest()` khi dùng Python với tag/digest | Tự so byte dừng sớm hoặc dùng hàm này thay KDF verify |

**Argon2id memory-hard** và **zeroization** giải quyết hai bài toán khác nhau. Dùng cả hai khi phù hợp nhưng không để một biện pháp tạo cảm giác có thể bỏ biện pháp kia.

### Timing-safe comparison có liên quan không?

Có, nhưng `hmac.compare_digest()` thường dành cho **tag, MAC, digest hoặc token verifier** có định dạng được kiểm soát. Mật khẩu đăng nhập cần **API verify** của password hashing library, vì verifier có thể lưu salt, version, cost và các tham số khác.

Một phép so sánh timing-safe cũng không ngăn password bị ghi vào log hoặc được đọc trong heap snapshot. Không trộn ba chủ đề: **so sánh bí mật**, **vòng đời RAM** và **chống dò đoán ngoại tuyến**.

## 18. Vận hành: core dump, swap, memory lock và container

Ứng dụng có thể làm tốt phần logic nhưng môi trường chạy vẫn tạo bản sao RAM ngoài dự kiến.

| Thành phần | Biện pháp đánh giá | Giới hạn cần hiểu |
| --- | --- | --- |
| **Core/crash dump** | Vô hiệu hoặc kiểm soát theo chính sách; mã hóa, hạn chế quyền truy cập và retention | Có thể cần dump để điều tra sự cố; cần quy trình thu thập an toàn |
| **Swap/hibernation** | Đánh giá mã hóa swap, tính cần thiết và chế độ snapshot | Tắt swap đơn thuần không loại bỏ hết bản sao trên storage/VM |
| **mlock/VirtualLock** | Có thể giữ một số trang nhớ khỏi bị swap trong môi trường hỗ trợ | Cần quyền/giới hạn OS, có thể làm giảm khả năng phục vụ, không chặn dump/đọc process |
| **ptrace/debugger/profiler** | Giới hạn quyền attach và tài khoản vận hành | Admin/root hoặc tiến trình bị chiếm có thể có nhiều đường đọc |
| **Container/VM snapshots** | Hạn chế người có quyền tạo/đọc snapshot, mã hóa storage | Container không tự tạo ranh giới chống đọc RAM bởi host có đặc quyền |
| **Secret manager/HSM** | Hạn chế quyền lấy key; dùng API thực hiện phép tính khi phù hợp | Password người dùng vẫn phải được xử lý tại một điểm; KDF không tự chuyển hết vào HSM |
| **Memory limits** | Quota và concurrency hợp lý cho Argon2id/scrypt | Giới hạn quá thấp có thể gây OOM và crash dump/khả dụng kém |
| **Telemetry agent** | Redact và test behavior của agent, kể cả khi nâng phiên bản | Auto-instrumentation có thể capture body/headers ngoài dự kiến |

### Có cần `mlock()` mọi vùng RAM chứa password không?

Không phải lúc nào cũng khả thi hoặc mang lại lợi ích tương xứng. Với request web ngắn, GC/runtime có thể di chuyển hoặc copy object, khiến khóa một buffer cụ thể **không bảo đảm** mọi bản sao đều nằm trong vùng bị khóa. Quản lý memory lock còn có giới hạn hệ điều hành và tác động tài nguyên.

Khi tổ chức có threat model cần bảo vệ bí mật mức cao, có thể dùng thư viện chuyên biệt quản lý secure memory và cơ chế OS phù hợp. Nhưng phải chứng minh **vùng nào được bảo vệ**, ai còn quyền đọc, dữ liệu đi vào/ra ở đâu và cách vận hành khi lỗi. Không coi `mlock` là phép màu.

## 19. Logging, audit và telemetry: kiểm tra điều không được ghi

Một trong những control có giá trị cao nhất là **thiết kế telemetry không bao giờ cần biết mật khẩu người dùng**.

Ví dụ sự kiện audit có thể là:

~~~json
{
  "event": "password_verify_failed",
  "request_id": "test-req-482",
  "password_scheme": "argon2id",
  "policy_revision": "demo-r2",
  "failure_group": "invalid_credentials"
}
~~~

Không có trường `password`, `password_bytes`, `normalized_password`, `request_body` hoặc `secret_dump`. Với hệ thống có tính riêng tư cao, ngay cả việc ghi thuật toán/cost theo từng account cũng nên cân nhắc quyền truy cập và mức cần thiết.

### Đặt quy tắc redaction ở đâu?

- **Ứng dụng:** không tạo log containing password ngay từ đầu.
- **Framework:** cấu hình middleware và exception handler không serialize credential.
- **Gateway/WAF:** không capture raw body của endpoint auth hoặc chỉ capture metadata đã được kiểm soát.
- **APM/tracing:** redaction trước khi đẩy dữ liệu đến collector, kiểm tra cả header/cookie/URL.
- **Crash reporting:** không đính kèm request body hoặc heap snapshot thô vào ticket support.
- **Nhà cung cấp bên thứ ba:** giới hạn dữ liệu gửi, retention và quyền xem.

**Redaction sau khi dữ liệu đã tới log sink là quá muộn** nếu nhiều bản sao hoặc backup của log đã tồn tại. Ưu tiên chặn secret **tại nguồn**.

### Không ghi plaintext để hỗ trợ người dùng

Nếu một người dùng không đăng nhập được, nhân viên hỗ trợ **không cần biết mật khẩu**. Quy trình nên cung cấp đặt lại mật khẩu an toàn, hỗ trợ kiểm tra trạng thái/chính sách và hướng dẫn dùng password manager, thay vì yêu cầu người dùng đọc password qua chat/email.

## 20. Kiểm thử an toàn cho secret trong memory

Không nên kiểm tra bằng cách cố thu thập mật khẩu thật hoặc quét bừa RAM của production. Dùng **dữ liệu giả có marker dễ nhận biết** trong môi trường kiểm thử được kiểm soát, rồi xác nhận marker không xuất hiện ở những nơi không được phép.

| Kiểm thử | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| **Request logging** | Gửi password giả qua login/register | Log/trace/APM không chứa plaintext hoặc request body |
| **Exception path** | Buộc KDF/DB trả lỗi trong test | Lỗi không echo password, token hoặc normalized input |
| **Validation failure** | Gửi password quá dài, Unicode lỗi, denylist match | Response có mã lỗi an toàn, không nhắc lại password |
| **Async queue** | Đăng ký/đổi/reset trong môi trường test | Message chỉ chứa ID/metadata, không chứa raw password |
| **Session state** | Đăng nhập thành công rồi xem session record | Chỉ có session token digest/metadata, không có password |
| **Buffer ownership** | Gọi hàm verify với `bytearray` thử | Buffer cụ thể bị ghi đè khi hoàn tất, kể cả nhánh lỗi |
| **Runtime copy** | Xem code path `str`/`bytes`/FFI trong review | Giới hạn bảo đảm zeroization được tài liệu hóa |
| **Browser state** | Autofill, submit, client-side error | Không lưu mật khẩu vào storage/analytics/console |
| **Gateway/WAF** | Kiểm tra config capture request body | Body nhạy cảm không rơi vào công cụ vận hành |
| **Crash dump policy** | Kiểm tra cấu hình và quyền dump, không dùng dữ liệu thật | Dump được hạn chế/bảo vệ theo policy |
| **KDF load** | Nhiều request giả, cost đã chọn | RAM/CPU/concurrency trong ngân sách; backpressure hoạt động |
| **Unicode** | NFC/NFD, emoji, trailing spaces | Cùng policy ở register/login/change/reset, không truncate |
| **Incident rehearsal** | Giả lập lộ log/dump có dữ liệu thử | Có playbook xóa/thu hồi/đánh giá ảnh hưởng và thông báo |

### Test zeroization cần kết luận đúng mức

Có thể kiểm tra rằng một **buffer mutable xác định** đã bị ghi số 0 sau khi hàm kết thúc. Nhưng không thể từ kết quả đó suy ra:

- Không còn bản sao nào trong bộ nhớ runtime.
- Password chưa từng được ghi vào swap/core dump.
- Native library không giữ vùng nhớ tạm.
- Attacker có quyền đọc memory trong lúc xử lý không quan sát được giá trị.

**Một test PASS chứng minh control cụ thể đã hoạt động trong điều kiện test**, không phải chứng minh toàn bộ hệ thống không còn dấu vết của secret.

## 21. Quy trình ứng phó khi phát hiện mật khẩu bị lộ qua RAM/log/dump

Nếu có bằng chứng mật khẩu gốc từng được thu thập vào log, trace, snapshot hoặc queue, cần đánh giá đây là **sự cố rò rỉ credential**, không chỉ lỗi quan sát.

1. **Ngăn nguồn lộ tiếp tục**: tắt body capture hoặc đường log sai, giới hạn quyền truy cập công cụ thu thập; tránh làm mất bằng chứng cần thiết một cách tùy tiện.
2. **Xác định phạm vi**: thời gian, endpoint, tập user có khả năng bị ảnh hưởng, nơi dữ liệu đã được nhân bản, backup/replica và bên có quyền truy cập.
3. **Đánh giá rủi ro** theo việc dữ liệu là plaintext password, token còn hạn, password verifier hay secret khác; phạm vi mỗi loại khác nhau.
4. **Bảo vệ tài khoản**: buộc đổi/đặt lại mật khẩu nếu cần, thu hồi session/refresh token, đánh giá MFA và các credential phụ thuộc.
5. **Xử lý dữ liệu đã lộ** theo quy trình pháp lý/chính sách: cô lập, giới hạn quyền, xóa an toàn khi được phép và bảo toàn chứng cứ điều tra.
6. **Thông báo và phối hợp** với an ninh, vận hành, hỗ trợ và bộ phận liên quan theo mức độ sự cố.
7. **Đánh giá lại control**: test redaction, thay đổi cấu hình APM, kiểm soát crash dump, quy trình code review và hồi quy sau phát hành.

**Quan trọng:** Tăng work factor Argon2id hoặc rehash lại password **không vô hiệu hóa mật khẩu plaintext đã bị lộ**. Nếu attacker biết bí mật đó, cần đổi bí mật và xử lý phiên liên quan.

## 22. Sai lầm thường gặp

**“Đã dùng Argon2id nên mật khẩu không bao giờ xuất hiện trong RAM.”** Sai. Ứng dụng vẫn phải nhận plaintext để tạo/verify verifier.

**“Password hash lưu trong DB nghĩa là có thể log raw request body để debug.”** Sai. Log có thể trở thành kho plaintext password ngoài ý muốn.

**“`password = None` hoặc `del password` sẽ xóa hết RAM.”** Sai. Đây là thao tác thay đổi tham chiếu, không có bảo đảm ghi đè mọi bản sao.

**“Dùng `buffer[:] = b"\x00" * len(buffer)` là Python đã zeroize tuyệt đối.”** Sai. Python `bytearray` có thể bị ghi đè qua slice hoặc loop, nhưng không xóa các object `str`/`bytes` và copy bên ngoài.

**“Dùng `char[]` trong Java thì password không còn ở heap.”** Không. Mảng có thể xóa là một bước có ích, nhưng thư viện/UI/JVM có thể tạo bản sao.

**“Memory-hard của scrypt/Argon2id là memory encryption.”** Sai. Đó là đặc tính về **chi phí thử đoán**, không phải mã hóa RAM.

**“Chỉ cần tắt swap là không thể đọc bí mật từ memory.”** Sai. Còn crash dump, process memory, VM snapshot, malware và nhiều kênh khác.

**“Đưa plaintext password vào queue vài giây sẽ không sao.”** Rủi ro. Queue thường bền vững, có retry, backup và quyền truy cập của nhiều thành phần.

**“Nếu bật TLS thì gateway không đọc được password.”** Sai. Tại điểm kết thúc TLS, gateway có thể thấy plaintext.

**“Băm password trên browser rồi gửi digest thay cho mật khẩu luôn an toàn hơn.”** Không mặc nhiên. Digest có thể trở thành bearer secret để bị replay nếu giao thức thiết kế không đúng.

**“Có thể xóa password sau khi log rồi coi như không lộ.”** Không. Dữ liệu có thể đã qua collector, replica, backup và hệ thống hỗ trợ.

**“So sánh bằng constant-time đã bảo vệ toàn bộ vòng đời mật khẩu.”** Sai. Constant-time comparison giảm một kiểu timing leak; nó không ngăn plaintext ở log, RAM hay queue.

**“Password trong RAM cần bảo vệ nên phải disable mọi công cụ debug.”** Không nhất thiết. Có thể dùng công cụ được kiểm soát, dữ liệu test, quyền hạn, retention và redaction phù hợp; cần cân bằng vận hành.

**“Chỉ cần xóa một buffer là đã có bằng chứng không còn mật khẩu trong process.”** Sai. Phải hiểu điểm tạo bản sao, FFI, GC, OS và giới hạn kiểm thử.

## 23. Checklist bảo vệ mật khẩu trong memory

- [ ] Xác định rõ các điểm **plaintext password** đi qua client, gateway, API, thư viện KDF và service khác.
- [ ] Không lưu password plaintext trong database, cache, localStorage, session, job/queue hoặc log.
- [ ] TLS cho đường truyền và bảo vệ thành phần kết thúc TLS; không ghi request body nhạy cảm ở gateway/WAF.
- [ ] Chặn capture mật khẩu từ logging, APM, exception, support tooling và crash-reporting ngay từ nguồn.
- [ ] Giới hạn quyền debug/heap dump/core dump, mã hóa storage và đặt retention phù hợp.
- [ ] Không tự tạo bản sao password khi serialize/format/normalize nếu không cần; giữ vòng đời object ngắn.
- [ ] Dùng buffer mutable và best-effort zeroization ở nơi có hợp đồng ownership rõ, không hứa xóa hết runtime/OS.
- [ ] Xử lý cleanup trong `finally` hoặc cơ chế tương đương khi cần, kể cả nhánh thất bại.
- [ ] Hiểu giới hạn của Java `String`, Python `str/bytes`, JS `string`, Go `string` và các native library.
- [ ] Duy trì Unicode policy và byte encoding nhất quán khi tạo và xác minh password.
- [ ] Dùng password KDF chuyên dụng với salt ngẫu nhiên riêng và work factor benchmark; không lưu `SHA256(password)` trực tiếp.
- [ ] Không truyền plaintext tới worker để rehash sau; rehash khi password vừa được xác minh hợp lệ nếu phù hợp.
- [ ] Giới hạn kích thước input, rate limit trước KDF, giới hạn concurrent Argon2id/scrypt và queue.
- [ ] Bảo vệ pepper nếu có, session/refresh token, reset token theo các vòng đời secret riêng.
- [ ] Đảm bảo cập nhật credential có điều kiện và revoke session khi đổi/reset theo chính sách.
- [ ] Test log/APM/queue/browser bằng password giả; không dùng mật khẩu thật để gỡ lỗi.
- [ ] Thử nghiệm cấu hình dump/snapshot và quyền truy cập trong môi trường kiểm soát.
- [ ] Có playbook xử lý trường hợp phát hiện password plaintext trong log/dump/queue hoặc sự cố memory disclosure.

## 24. Câu hỏi tự kiểm tra

1. **Password hashing bảo vệ gì mà zeroization không thay thế được?** KDF có salt và work factor tăng chi phí dò hash ngoại tuyến khi database verifier bị lộ.
2. **Vì sao plaintext vẫn có trong memory dù database chỉ lưu Argon2id?** Server cần nhận password do người dùng nhập để tạo hoặc xác minh verifier.
3. **Tại sao `password = None` không phải bằng chứng RAM đã được xóa?** Nó chỉ bỏ một tham chiếu, không ghi đè mọi bản sao hay bộ nhớ của runtime.
4. **`bytearray[:] = b"\x00" * n` giải quyết được phần nào?** Ghi đè một buffer mutable cụ thể; không xóa copy `bytes` hoặc chuỗi bất biến.
5. **Memory-hard KDF có ngăn log request body chứa password không?** Không. Đây là hai rủi ro riêng.
6. **Vì sao không nên đưa raw password vào background job để hash?** Queue có thể lưu bền, retry, backup và kéo dài tuổi thọ plaintext.
7. **Tại sao xử lý `getPassword()` bằng `char[]` trong Java có ích nhưng chưa đủ?** Mảng có thể được ghi đè; các bản sao trong UI/JVM/thư viện có thể vẫn tồn tại.
8. **Browser có thể xóa toàn bộ password string trong RAM bằng `Uint8Array.fill(0)` không?** Không; chỉ ghi đè mảng cụ thể, không xóa DOM/JS string hoặc bản sao trong browser.
9. **Tại sao cần quan tâm cả TLS termination?** Gateway tại điểm giải mã có thể nhìn request plaintext và vô tình log nó.
10. **Nếu có pepper ở secret manager, nó có thể lộ khi ứng dụng dùng không?** Có thể, tùy cách xuất khóa và quyền đọc memory của process; secret manager không tự bảo vệ RAM ứng dụng.
11. **Vì sao giới hạn KDF concurrency liên quan đến bảo vệ secret trong memory?** Nó hạn chế số request và vùng nhớ chứa dữ liệu xử lý đồng thời, đồng thời giảm rủi ro DoS/OOM.
12. **Một test bytearray đã bị ghi 0 chứng minh điều gì?** Chỉ chứng minh buffer đó được ghi đè trong điều kiện thử; không chứng minh mọi bản sao của password biến mất.
13. **Nếu mật khẩu plaintext đã lộ trong log, chỉ rehash cùng mật khẩu có đủ không?** Không. Phải đánh giá buộc đổi bí mật, revoke session và xử lý sự cố phù hợp.

**Ghi nhớ:** Bảo vệ **password trong memory** nghĩa là giảm tối đa **thời gian sống, số bản sao và số thành phần có thể truy cập plaintext**, đồng thời ngăn các đường lộ như **log, APM, queue, heap snapshot, core dump và client-side XSS**. Xóa buffer là một biện pháp **best effort**, không phải bảo đảm tuyệt đối trong mọi runtime. Sau khi sử dụng bí mật, chỉ nên lưu **password verifier** được tạo bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2 có salt và work factor phù hợp**, với rate limit, quản lý phiên, quyền truy cập và quy trình ứng phó sự cố tương ứng.
