# Debugger access: bảo vệ secret khi tiến trình đang chạy

## 1. Debugger access là gì và vì sao ảnh hưởng đến mật khẩu?

**Debugger access** là khả năng gắn công cụ gỡ lỗi vào một tiến trình đang chạy hoặc khởi động tiến trình dưới quyền điều khiển của debugger để quan sát trạng thái thực thi. Tùy runtime, hệ điều hành và đặc quyền, người có quyền debug có thể **dừng chương trình, xem stack frame, đọc biến trong heap/bộ nhớ native, tạo snapshot**, thậm chí thay đổi dữ liệu hoặc điều khiển luồng thực thi. Đây là năng lực chẩn đoán hữu ích nhưng cũng là một **quyền truy cập rất nhạy cảm** đối với dịch vụ xác thực.

Trong chương **Secret và bộ nhớ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là học cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh chi phí và nâng cấp hash, đồng thời bảo vệ luồng đăng nhập. Debugger access là một phần của **mô hình đe dọa khi hệ thống đang hoạt động**: dù database chỉ lưu Argon2id PHC string, **mật khẩu rõ vẫn cần xuất hiện trong bộ nhớ** đủ lâu để ứng dụng nhận đầu vào và gọi verifier.

Ví dụ, đội phát triển phát hiện đăng nhập chậm và bật một debugger cho service production. Khi chương trình tạm dừng tại lệnh gọi `verify_password(candidate, stored_hash)`, giá trị `candidate` có thể nằm trong biến cục bộ, buffer HTTP, string do runtime quản lý hoặc vùng nhớ của thư viện KDF. Người có quyền đọc trạng thái đó có thể thấy một **bí mật thực của người dùng** mà không cần phá Argon2id.

> **Nguyên tắc:** Mã hóa khi truyền, mã hóa khi lưu, salt và password KDF **không bảo đảm bí mật vẫn an toàn trước người đã có quyền đọc bộ nhớ của tiến trình đang xử lý plaintext**. Quyền debug cần được quản lý gần với quyền đọc secret và, ở một số runtime, gần với quyền thực thi mã trong tiến trình.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả khả năng và giới hạn của **debugger attach**, breakpoint, debugger từ xa, heap dump, core dump và profiler.
2. Xác định các điểm mật khẩu, token, pepper và dữ liệu xác thực có thể xuất hiện trong RAM trước, trong và sau một lần verify.
3. Phân biệt **password verifier**, **salt**, **pepper**, **session/reset token** và khóa mật mã theo mức độ nhạy cảm khi lộ qua memory inspection.
4. Thiết kế chính sách **không mở debugger tùy tiện ở production**, áp dụng quyền tối thiểu, xác thực mạnh, cấp quyền có thời hạn và kiểm toán.
5. Đề xuất biện pháp bảo vệ theo Linux/Windows/macOS, container/Kubernetes và Java/Node.js/Python ở mức phù hợp với nền tảng.
6. Hiểu vì sao **zeroization trong ngôn ngữ có garbage collector không có bảo đảm tuyệt đối**, và những lớp giảm thời gian lưu bí mật trong bộ nhớ.
7. Xây runbook xử lý sự cố, bài kiểm tra cấu hình và quy trình chẩn đoán **không thu thập bí mật người dùng**.

## 2. Đặt đúng ranh giới tin cậy: ai có thể quan sát tiến trình?

Debugger không tự sinh ra đặc quyền. Nó hoạt động trong phạm vi quyền của tài khoản, kernel, runtime, cơ chế bảo vệ tiến trình và cấu hình triển khai. Nhưng **khi quyền debug đã được cấp**, chương trình thường không còn có thể xem dữ liệu trong bộ nhớ của chính nó là bí mật với người đó.

| Tác nhân | Khả năng điển hình | Ý nghĩa đối với secret |
| --- | --- | --- |
| Người dùng ứng dụng không đăng nhập | Chỉ tương tác qua HTTP/API công khai | Không nên có quyền debug process server |
| Nhân viên hỗ trợ có quyền xem log | Xem audit/metrics đã lọc | Không nên tự động có quyền xem heap hoặc raw request |
| Developer với quyền debug môi trường **dev/test** | Đặt breakpoint, xem dữ liệu giả | Không được dùng mật khẩu/token thật của production |
| Operator có đặc quyền attach vào **production** | Có thể xem memory/stack/heap tùy OS và policy | Quyền rất nhạy cảm, cần kiểm soát độc lập |
| Tài khoản service cùng UID, sidecar hoặc container đặc quyền | Có thể tiếp cận process khác nếu cơ chế cách ly cho phép | Cần giới hạn UID, capabilities, namespace, container privileges |
| Chủ máy, kernel hoặc kẻ đã chiếm quyền quản trị | Có thể có năng lực quan sát bộ nhớ rộng hơn | Giải pháp trong ứng dụng không thể bảo đảm chống lại mọi truy cập đặc quyền |
| Người có quyền dùng debugger **từ xa** qua cổng inspector/JDWP | Có thể điều khiển/quan sát runtime nếu endpoint không được bảo vệ | Có thể nghiêm trọng hơn “chỉ xem log”: tùy giao thức có nguy cơ thực thi mã |

**Khả năng truy cập phụ thuộc ngữ cảnh.** Ví dụ trên Linux, cùng UID không luôn đồng nghĩa attach được mọi tiến trình: quyền `ptrace`, dumpable flag, chính sách Yama/LSM, namespace và cấu hình hệ thống có thể hạn chế. Ngược lại, chỉ “khác container” không tự chứng minh hai tiến trình được cách ly tuyệt đối nếu dùng chung namespace, host PID, đặc quyền host hoặc cùng user trên một số cấu hình.

### 2.1. Phân loại bề mặt debug

- **Debugger gắn trực tiếp:** debugger của hệ điều hành hoặc runtime quan sát/điều khiển một PID.
- **Remote debugging endpoint:** runtime mở giao thức để một client kết nối; sai cấu hình network/auth có thể biến điểm gỡ lỗi thành cổng truy cập đặc quyền.
- **Memory/heap snapshot:** tệp chứa nhiều đối tượng, chuỗi, buffer hoặc vùng nhớ tại một thời điểm.
- **Core/crash dump:** dữ liệu bộ nhớ và trạng thái tiến trình khi xảy ra lỗi; có thể được OS, service manager hoặc công cụ crash reporting thu thập.
- **Profiler, APM, dynamic instrumentation:** công cụ hiệu năng hoặc quan sát có khả năng lấy stack, heap, tham số và đôi khi chèn mã; không phải profiler nào cũng có cùng quyền.
- **Trình duyệt và ứng dụng khách:** DevTools/client inspector có thể thấy mật khẩu trong DOM hoặc JavaScript memory ở client; không nên đặt bí mật server-side tại đây.

Từng loại có cơ chế cấp quyền và mức rủi ro riêng. **Tắt một cổng debugger không đồng nghĩa tắt mọi con đường lấy dump hoặc attach**.

## 3. Những secret nào có thể xuất hiện trong bộ nhớ?

Một ứng dụng xác thực xử lý nhiều loại dữ liệu với vòng đời khác nhau. Không phải mọi dữ liệu là bí mật như nhau, nhưng đều cần giới hạn mục đích truy cập.

| Loại dữ liệu | Vì sao có thể nằm trong memory | Hậu quả nếu bị đọc |
| --- | --- | --- |
| **Mật khẩu đang nhập** | Buffer HTTP, framework parser, biến `candidate`, buffer KDF | Có thể đăng nhập nếu mật khẩu còn hiệu lực, hoặc thử ở nơi người dùng tái sử dụng |
| **Mật khẩu mới khi đổi/reset** | Form, validation, breached-password check, KDF tạo verifier | Có thể chiếm tài khoản ngay sau khi đổi nếu còn đủ điều kiện đăng nhập |
| **Encoded password verifier** | Query DB trả Argon2id/bcrypt/scrypt/PBKDF2 hash | Cung cấp vật liệu để **dò đoán ngoại tuyến** nếu bị lấy cắp |
| **Salt** | Một phần của verifier hoặc tham số KDF | Salt thường **không phải secret**, nhưng vẫn là metadata có liên hệ tài khoản |
| **Pepper hoặc khóa HMAC** | Process lấy khóa từ secret manager, KMS hoặc env/config | Nếu lộ, có thể làm mất lớp bảo vệ bổ sung cho nhiều verifier/token |
| **Session/access/refresh token** | Tạo, giải mã, xác minh hoặc lưu vào cache | Có thể bị dùng như **bearer credential** khi còn hiệu lực |
| **Reset token và OTP** | Tiếp nhận/kiểm tra token khôi phục hoặc MFA | Có thể bị lợi dụng trước TTL/điều kiện single-use |
| **TLS private key hoặc khóa ứng dụng** | Termination, signing/verification hoặc thư viện crypto | Có thể ảnh hưởng nhiều kết nối hoặc phiên, tùy kiến trúc |
| **DB/KMS/service credential** | Connection pool, client SDK, env hoặc cache | Có thể mở rộng quyền đọc/ghi và dẫn tới mất nhiều dữ liệu |

**Salt công khai không có nghĩa password hash được phép công khai.** Một password verifier chứa salt, cost và digest là dữ liệu nhạy cảm vì có thể được sao chép để thử ứng viên offline. Ngược lại, việc lộ **mật khẩu rõ** qua debugger có thể bỏ qua hoàn toàn chi phí KDF vì đối phương không cần đoán nữa.

### 3.1. Secret trong memory khác secret tại rest

| Trạng thái | Ví dụ bảo vệ | Điều biện pháp đó không bảo đảm |
| --- | --- | --- |
| **Trên đường truyền** | TLS giữa client và service | Sau giải mã, request có thể hiện trong bộ nhớ server/proxy |
| **Lưu ở DB** | Password KDF + salt, mã hóa storage, phân quyền | Khi verify, service vẫn cần xử lý mật khẩu ứng viên rõ |
| **Đang sử dụng (in use)** | Giảm thời gian tồn tại, tách quyền debug, dùng KMS/HSM khi phù hợp | Không có bảo đảm mọi byte plaintext không thể đọc bởi admin/kernel |
| **Trong dump/log/traces** | Hạn chế thu thập, redaction, encryption, retention | Dump đầy đủ có thể chứa nhiều bản sao mà filter log thông thường bỏ sót |

Không coi tính năng **encryption at rest** của đĩa là biện pháp chống người có quyền đọc bộ nhớ của tiến trình đã mở khóa dữ liệu. Tương tự, **constant-time comparison** giảm một số kênh rò rỉ thời gian, không che giá trị trước debugger có quyền đọc memory.

## 4. Một mật khẩu đi qua những vùng nhớ nào?

Một lần đăng nhập điển hình có thể giữ nhiều bản sao tạm của mật khẩu, tùy framework và runtime:

```mermaid
flowchart LR
    A["Client nhập mật khẩu"] --> B["TLS endpoint / proxy"]
    B --> C["HTTP body buffer"]
    C --> D["Framework request parser"]
    D --> E["Ứng dụng: candidate"]
    E --> F["Password KDF native/library"]
    G["DB: encoded verifier"] --> F
    F --> H["Kết quả verify; MFA và policy"]
    H --> I["Tạo phiên nếu hợp lệ"]
    J["Debugger / snapshot có quyền"] -. "Đọc vùng nhớ" .-> C
    J -. "Xem biến/stack" .-> E
    J -. "Xem buffer" .-> F
```

**Cùng một mật khẩu có thể có nhiều biểu diễn hoặc bản sao**: bytes từ network, chuỗi `str` trong Python, `String` trong Java, `string` trong JavaScript, một `byte[]` dùng để encode UTF-8, buffer native của KDF, stack/heap hoặc vùng nhớ do thư viện C quản lý.

Nếu debugger đặt breakpoint ngay trước khi `Argon2id.verify()` chạy, ứng dụng có thể đang giữ `candidate` và `stored_hash` cùng lúc. Tối ưu hóa garbage collector hoặc xóa reference sau verify **không có nghĩa bytes biến mất tức thì khỏi RAM**; runtime và thư viện có thể tạo bản sao, giữ vùng nhớ chưa bị ghi đè hoặc tạo crash dump.

### 4.1. Các thời điểm secret có nguy cơ bị quan sát

1. **Nhận request:** mật khẩu đã được TLS giải mã ở tầng endpoint, có thể trong buffer HTTP hoặc request object.
2. **Chuẩn hóa/validate:** nếu ứng dụng tạo nhiều chuỗi đã cắt/normalize, secret có thể tồn tại ở nhiều vùng nhớ.
3. **Verify password:** KDF cần đọc byte ứng viên; khi tạo hash mới có thể cấp thêm RAM/CPU và buffer.
4. **Sinh session/refresh token:** token mới tồn tại trong memory trước khi gửi về client hoặc lưu digest/trạng thái.
5. **Xử lý lỗi:** exception formatter, request recorder, debugger hoặc APM có thể vô tình giữ tham chiếu tới dữ liệu nhạy cảm.
6. **Sau request:** garbage collection, memory allocator, swap, crash dump hoặc bản sao native có thể giữ dấu vết cho đến khi được ghi đè; không mặc định bytes đã mất.

Điều này không đồng nghĩa mọi hệ thống luôn lưu secret vô thời hạn. **Thời lượng và số bản sao thay đổi theo ngôn ngữ, thư viện, OS, áp lực GC và đường thực thi**; cần thử nghiệm trên kiến trúc thực mà không dùng mật khẩu người dùng thật để quan sát.

## 5. Debugger thực sự làm được gì?

### 5.1. Breakpoint, stack frame và heap inspection

Debugger có quyền phù hợp có thể:

- Dừng tiến trình tại một dòng hoặc một sự kiện (breakpoint/exception).
- Xem biến local, tham số hàm, closure, nội dung object hoặc buffer.
- Duyệt stack trace để hiểu đường gọi tới KDF hay hệ thống phiên.
- Tạo snapshot/heap dump chứa các object đang được runtime giữ.
- Tùy loại debugger, thay đổi giá trị biến, gọi hàm hoặc sửa control flow.

Vì thế **“chỉ cấp quyền debug để xem lỗi” không nhất thiết là quyền chỉ đọc**. Với nhiều debugger hoặc giao thức điều khiển runtime, khả năng gỡ lỗi có thể đi kèm khả năng **thực thi lệnh trong ngữ cảnh tiến trình**. Cần đánh giá chính xác primitive được bật, không tự giả định quyền read-only.

### 5.2. Debugger có cần biết mật khẩu trước không?

Không. Nếu biết thời điểm hệ thống xử lý một request thật, một debugger có quyền có thể quan sát giá trị **đang được sử dụng**, thay vì đoán và kiểm tra password hash. Trong tình huống này, tăng Argon2id memory cost hoặc bcrypt work factor **không ngăn lộ plaintext**.

Tuy nhiên, không phải cứ mở debugger bất kỳ là truy cập được mọi process trên host: cần quyền attach, namespace/OS policy và thường có hạn chế giữa user hoặc protected process. **Kiểm soát quyền debug ở host/runtime là lớp phòng vệ quan trọng**.

### 5.3. Breakpoint và performance

Breakpoint có thể dừng cả thread hoặc nhiều thread, tùy debugger; điều này gây **tăng độ trễ đăng nhập, timeout, lock contention, bỏ lỡ health check** hoặc tạo hiệu ứng DoS. Một thao tác chẩn đoán tưởng như vô hại có thể làm hết hạn reset token/MFA challenge hoặc giữ tài nguyên KDF đang chạy.

Trong production, phải cân nhắc **ảnh hưởng vận hành cùng rủi ro bí mật**, không chỉ yêu cầu “chụp giá trị nhanh rồi gỡ”.

## 6. Remote debugger: bề mặt đặc biệt nhạy cảm

Một số runtime hỗ trợ remote debugging. Khi bật, một endpoint chờ kết nối điều khiển chương trình, thường đi qua TCP/WebSocket hoặc cơ chế transport của VM. Nếu port này bị lộ ra mạng, bị forward thiếu kiểm soát hoặc được mở trên môi trường chung, rủi ro lớn hơn một log debug thông thường.

| Runtime/công cụ | Bề mặt cần chú ý | Chính sách production |
| --- | --- | --- |
| **Node.js Inspector** | `--inspect`, `--inspect-brk`, inspector endpoint | Không bật tùy tiện; không public endpoint; giới hạn khả năng bật và kết nối |
| **JVM JDWP** | Java Debug Wire Protocol qua agent/debug transport | Không khởi chạy JVM production với remote debug agent trừ thủ tục có kiểm soát |
| **Python pdb/debugpy và debug console framework** | Interactive debugger/REPL hoặc remote debug transport | Không dùng debug console/remote attach mở cho người ngoài; tách khỏi production |
| **Native gdb/lldb hoặc process debugger** | Attach trực tiếp theo quyền OS | Bảo vệ `ptrace`, user privileges và quyền host |
| **Heap dump/profiler Java, .NET, Node.js** | Dump memory/obj graph hoặc runtime diagnostic endpoint | Quản lý quyền thu thập, vị trí lưu và retention như dữ liệu mật |

**Tên cờ/config khác nhau theo framework và phiên bản.** Không lấy một snippet bật debug trên blog rồi triển khai vào production chỉ để truy vết lỗi. Đặc biệt, một giao thức debug không có cơ chế xác thực mạnh hoặc chỉ dựa vào mạng nội bộ **không nên được xem là an toàn** nếu không có biện pháp cách ly đúng mức.

### 6.1. Đừng xem `localhost` là lá chắn tuyệt đối

Bind debugger ở loopback chỉ giảm phạm vi kết nối trực tiếp từ mạng, **không loại bỏ** nguy cơ từ một người hoặc tiến trình đã có quyền cục bộ, port forwarding, sidecar, môi trường chia sẻ namespace hoặc quy tắc proxy cấu hình sai. Với các giao thức cho phép đánh giá biểu thức hoặc điều khiển runtime, cần coi quyền kết nối **rất nhạy cảm**, ngay cả trên máy phát triển.

Nguyên tắc an toàn hơn ở production là **không bật giao thức debugger nếu không có nhu cầu được phê duyệt**, thay vì phụ thuộc hoàn toàn vào một firewall rule.

### 6.2. Debugger không phải chức năng hỗ trợ khách hàng

Nhân viên hỗ trợ cần truy vết một sự kiện login nên được cấp dashboard/audit có trường an toàn: `flow_id`, mã lỗi, latency KDF, outcome MFA và trạng thái session. Họ **không cần** thấy local variable `candidate_password`, cookie, reset token hoặc pepper.

Chức năng “Xem request đầy đủ” trong admin panel hoặc hệ thống APM có thể vô tình tương đương một **debugger từ xa về mặt dữ liệu**, dù không mang tên debugger. Cần áp dụng nguyên tắc giảm thiểu dữ liệu tại nguồn.

## 7. Core dump, heap dump và profiler: bản sao lâu dài của RAM

Debugger attach là hành vi lúc runtime; **memory dump** là kết quả có thể tồn tại hàng ngày hoặc hàng tháng nếu pipeline thu thập không được kiểm soát.

| Nguồn dữ liệu | Nội dung có thể chứa | Biện pháp phòng vệ |
| --- | --- | --- |
| **OS core dump** | Vùng nhớ tiến trình, stack và trạng thái khi crash theo cấu hình | Tắt dump không cần thiết, giới hạn quyền/vị trí lưu, retention ngắn |
| **JVM/Node heap snapshot** | Chuỗi, đối tượng, closure và dữ liệu runtime đang giữ | Không thu heap dump production mặc định; bảo vệ artifact nếu thật sự cần |
| **Crash reporter** | Stack, minidump, environment và đôi khi request context | Chọn mức thu thập ít nhất, không gửi raw secrets cho bên thứ ba |
| **APM profiler** | Stack traces, thread state, metadata và đôi khi tham số | Tắt capture tham số/request body nhạy cảm, kiểm soát sampling/quyền |
| **Container snapshot, VM snapshot, hibernation/swap** | Dấu vết disk/memory tùy tính năng | Mã hóa/giới hạn quyền, áp dụng chính sách backup và xóa |
| **Debugger session recording** | Dữ liệu quan sát hoặc bản ghi tương tác của phiên debug | Chỉ ghi metadata cần audit, không lưu màn hình/biến có secret nếu tránh được |

**Redact application log không tự redact core dump**. Heap dump thường không có schema field allowlist như log JSON; công cụ chụp dump có thể thu được các object ở nhiều vùng không được dự kiến.

### 7.1. Linux và core dumps

Ở Linux, giới hạn tài nguyên hoặc cấu hình service manager có thể được dùng để giảm core dump:

```text
Ví dụ nguyên tắc cấu hình (không áp dụng máy móc cho mọi môi trường):

- Không cho service authentication tạo core dump mặc định.
- Kiểm soát chính sách core-pattern/systemd-coredump và nơi dump được lưu.
- Giới hạn quyền truy cập vào dump và thời hạn retention nếu phải thu thập.
- Không tự động upload dump chứa RAM sang công cụ hỗ trợ thiếu kiểm soát.
```

Một thiết lập `ulimit -c 0` trong shell **không nhất thiết điều khiển** tiến trình do service manager/container runtime khởi chạy ở ngữ cảnh khác. Tùy OS, cơ chế crash capture có thể tạo artifact theo chính sách riêng. Cần kiểm thử cấu hình thực tế.

### 7.2. Đừng xem heap dump là “chỉ metadata”

Một heap dump có thể chứa mật khẩu `str`/String, chuỗi SQL với tham số nhạy cảm, object request, token, JWT, nội dung header, byte buffer, khóa đã giải mã hoặc dữ liệu hỗ trợ khách hàng. Vì vậy:

1. Chỉ thu dump khi có **chấp thuận, mục đích cụ thể và giới hạn thời gian**.
2. Ưu tiên bản tái hiện trên **dữ liệu giả** hoặc môi trường staging.
3. Nếu phải giữ dump production, coi đó là **tài liệu mật**, mã hóa, giới hạn tải xuống, ghi audit của việc xem/xuất, có lịch xóa và cách ứng phó khi lộ.
4. Không đính dump vào issue tracker/email/chat theo lối tiện tay.
5. Xem xét ảnh hưởng tới người dùng, hợp đồng dữ liệu và quy trình bảo vệ chứng cứ theo chính sách.

## 8. Lớp phòng vệ theo hệ điều hành và container

### 8.1. Linux: `ptrace`, capabilities và phân tách user

Trên Linux, khả năng gắn debugger native thường liên quan đến quyền `ptrace` và các điều kiện an ninh bổ sung của kernel:

- Chạy service xác thực bằng **user riêng với quyền tối thiểu**, không chạy root nếu không cần.
- Tránh chia sẻ UID, PID namespace hoặc quyền debug giữa các workload có mức tin cậy khác nhau.
- Không cấp **`CAP_SYS_PTRACE`** cho container/service nếu không thực sự cần.
- Xem xét giới hạn `ptrace` theo policy OS và LSM/Yama, các cờ dumpable và quyền truy cập `/proc` khi phù hợp.
- Hạn chế khả năng chạy lệnh trên host/pod production; đánh giá quyền `exec`, ephemeral containers và host access.
- Quan sát những công cụ khác cũng đọc bộ nhớ hoặc thu snapshot; khóa một cơ chế không bảo vệ khỏi host admin/kernel đã bị chiếm.

**Cảnh báo:** `ptrace_scope`, quyền `/proc`, seccomp và capability behavior phụ thuộc kernel, runtime/container configuration và distribution. Không áp dụng một giá trị ở mức toàn host mà không kiểm tra hệ quả tới giám sát, hỗ trợ sự cố và workload hợp lệ.

### 8.2. Windows/macOS và các runtime khác

Trên **Windows**, debugging có liên quan đến quyền process handle và các đặc quyền như `SeDebugPrivilege`, đồng thời còn có cơ chế bảo vệ tiến trình tùy loại ứng dụng. Trên **macOS**, quyền attach có thể chịu kiểm soát của code signing, hardened runtime, task-for-pid và chính sách hệ thống.

Khuyến nghị chung: **giới hạn đặc quyền của operator**, tách user chạy service khỏi tài khoản tương tác, kiểm soát các công cụ tạo dump và kiểm toán quyền truy cập. **Không giả định** rằng mọi OS cung cấp đúng một cơ chế hay một flag “cấm mọi debugger”.

### 8.3. Kubernetes: hardening giảm quyền nhưng không xóa mọi rủi ro

Ví dụ cấu hình **minh họa** cho một container dịch vụ xác thực, dùng image không chạy root:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: auth-service-example
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: auth-service
      image: registry.example.invalid/auth-service:approved-version
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      ports:
        - containerPort: 8443
```

**Không áp dụng nguyên mẫu này như manifest production**: image, UID, writable directories, probes, admission policy, seccomp và yêu cầu runtime của tổ chức phải được kiểm thử. Mục đích của ví dụ là thể hiện các lớp **không privileged**, giảm capabilities, ngăn privilege escalation và seccomp phù hợp.

Những điều cấu hình trên **chưa bảo đảm**:

- RBAC có thể vẫn cho phép một người thêm **ephemeral debug container** hoặc `exec` vào Pod; cần kiểm soát và audit riêng.
- Host administrator hoặc người có quyền ở node có thể có năng lực quan sát rộng hơn container user.
- Runtime inspector vẫn có thể bị bật qua biến môi trường/cờ command hoặc port-forward nếu deployment cho phép.
- Crash dump, telemetry và secret trong env vẫn có thể bị lộ qua những đường khác.

Cần kết hợp **Kubernetes RBAC, Pod Security Admission/Standards, network policy, image admission, secret controls, audit log và quyền debug có thời hạn**. Không chỉ đặt `privileged: false` rồi tuyên bố bí mật không thể bị đọc.

## 9. Giảm thời gian secret tồn tại trong bộ nhớ

Đây là phòng vệ **giảm thiểu**, không thay thế việc giới hạn quyền debugger. Nguyên tắc là: **ít bản sao hơn, giữ ngắn hơn, không lưu tùy tiện và không chuyển sang telemetry**.

### 9.1. Hạn chế bản sao và phạm vi tồn tại

- Chỉ xử lý mật khẩu trong **luồng xác thực cần thiết**; tránh lưu vào singleton/global, session cache, message queue hay object sống lâu.
- Không copy request body đầy đủ sang nhiều middleware, audit hoặc error reporter.
- Không lưu plaintext trong DB, file tạm, Redis, crash report hoặc log; DB chỉ lưu **verifier KDF có salt và tham số phù hợp**.
- Sau khi verify/hash xong, **loại reference không còn cần** và tránh đưa mật khẩu vào closure/callback bất đồng bộ kéo dài.
- Không dùng mật khẩu người dùng làm correlation ID, cache key, metric label hoặc exception message.
- Không giữ token, password và pepper cùng nhau trong một object “diagnostic context” để tiện debug.

Việc giải phóng reference **không đồng nghĩa xóa an toàn từng byte trong memory**. Mục tiêu là giảm cơ hội giữ secret không cần thiết, chứ không phải hứa rằng debugger có quyền sẽ không thể tìm thấy byte nào.

### 9.2. Zeroization và giới hạn trong ngôn ngữ quản lý bộ nhớ

**Zeroization** là ghi đè vùng nhớ có chứa secret (thường bằng zero) sau khi sử dụng. Khi được thực hiện đúng với vùng nhớ **mutable** dưới quyền kiểm soát của chương trình, kỹ thuật có thể giảm thời gian secret xuất hiện ở vùng đó.

Ví dụ Python minh họa vùng nhớ mutable:

```python
def clear_mutable_buffer(buffer: bytearray) -> None:
    """Best-effort overwrite CHÍNH buffer có thể ghi đè này."""
    if not isinstance(buffer, bytearray):
        raise TypeError("Cần bytearray có thể thay đổi")
    for index in range(len(buffer)):
        buffer[index] = 0


demo = bytearray(b"DEMO_ONLY_NOT_A_REAL_SECRET")
try:
    # Trong ứng dụng thật, xử lý byte buffer trong phạm vi cần thiết.
    assert len(demo) > 0
finally:
    clear_mutable_buffer(demo)

assert all(value == 0 for value in demo)
```

**Không được hiểu quá khả năng của ví dụ:**

1. Nó chỉ ghi đè **một `bytearray` cụ thể**; string literal chứa dữ liệu mẫu trong bytecode có thể vẫn tồn tại.
2. Đầu vào thực tế có thể đã có bản sao trong HTTP parser, Python `str`/`bytes` **immutable**, heap allocator, buffer native hoặc snapshot.
3. Python/runtime không cam kết mọi bản sao đã bị xóa, kể cả sau khi dùng `del` hoặc gọi garbage collector.
4. Một debugger **đang có quyền attach trong lúc secret còn cần để xử lý** vẫn có thể quan sát secret.
5. Với hệ thống yêu cầu secret handling mạnh ở native memory, xem xét API/library chuyên dụng có cơ chế **secure memory** và thao tác ghi đè được thiết kế để không bị compiler tối ưu loại bỏ, kèm đánh giá OS/runtime.

Trong C/C++ hoặc thư viện native có thể dùng primitive được thiết kế cho **explicit zeroization**; phải chọn đúng API trên nền tảng, kiểm tra bản sao và hành vi compiler. Không tự viết `memset` rồi mặc định compiler chắc chắn giữ thao tác khi dữ liệu không còn được dùng.

### 9.3. Memory locking, swap và hibernation

Một số hệ thống cung cấp API **lock trang nhớ** để giảm nguy cơ swap ra đĩa. Đây là lớp giảm thiểu nếu có nhu cầu và quyền phù hợp, nhưng:

- Memory lock có giới hạn tài nguyên và tác động vận hành.
- Không ngăn người có quyền đọc process memory đang hoạt động.
- Không bảo vệ khỏi mọi bản sao trong runtime, crash dump hoặc snapshot.
- Không tự động áp dụng cho tất cả buffer KDF, HTTP parser và thư viện bên thứ ba.

Vì vậy, **không dùng `mlock` hoặc zeroization như lý do cấp quyền attach rộng rãi**.

## 10. Pepper/KMS: debug ảnh hưởng tới khóa như thế nào?

Pepper là một **secret toàn hệ thống hoặc theo phiên bản khóa**, khác với salt công khai của từng verifier. Nếu app lấy pepper từ environment/Kubernetes Secret và giữ nó trong memory để xử lý mọi login, debugger có quyền đọc memory có thể nhìn thấy pepper đang hiện diện.

### 10.1. Lựa chọn thiết kế và trade-off

| Cách dùng pepper/khóa | Điều có lợi | Rủi ro còn lại khi debugger có quyền |
| --- | --- | --- |
| Pepper load vào RAM lúc startup, giữ lâu | Hiệu năng đơn giản | Key tồn tại lâu; memory dump có thể lấy được |
| Pepper đọc theo yêu cầu từ secret manager | Giảm một số đường phát tán và kiểm soát quyền cấp phát | Key vẫn có thể hiện trong RAM khi nhận hoặc sử dụng |
| KMS/HSM thực hiện **một thao tác mật mã bên trong dịch vụ quản lý khóa** | Một số private key có thể không cần xuất vào app RAM | Debugger vẫn thấy input/output, có thể gọi API theo quyền service và ảnh hưởng flow |
| Không dùng pepper, chỉ KDF được phê duyệt | Giảm quản lý khóa bổ sung | DB hash lộ vẫn bị thử offline theo cost KDF |

**Không phải mọi cơ chế pepper đều thực hiện được hoàn toàn trong KMS/HSM**: Argon2id/bcrypt/scrypt/PBKDF2 và thiết kế HMAC pre-/post-hash có giao diện khác nhau. Phải phân tích kiến trúc thực tế thay vì nói “dùng KMS là pepper chắc chắn không thể bị lộ”.

Nếu pepper/key từng có thể bị debugger hoặc dump thu thập, cần đánh giá **phạm vi ảnh hưởng, dữ liệu bị truy cập, phiên bản khóa và cách rotation**. Không thể thay password hash của hàng triệu tài khoản sang pepper mới chỉ bằng sửa một config flag nếu verifier phụ thuộc pepper cũ; phải có phương án tương thích/rehash khi mật khẩu đúng được cung cấp hoặc reset theo chính sách.

### 10.2. Không dùng env var làm “vùng nhớ bí mật”

Secret trong biến môi trường có thể xuất hiện trong trạng thái tiến trình, cơ chế chẩn đoán, metadata triển khai hoặc công cụ có quyền thích hợp. Secret manager và quyền truy cập tối thiểu giúp quản lý vòng đời, nhưng **khi một secret được materialize trong process memory, nó vẫn thuộc threat model của debugger**.

Tránh đặt password, token hoặc key vào **tham số dòng lệnh**, vì nhiều hệ thống và công cụ giám sát có thể hiển thị command line rộng hơn phần memory riêng của process.

## 11. Chẩn đoán đăng nhập an toàn không cần đọc password

Lỗi đăng nhập cần được phân tích nhưng thường **không yêu cầu** thấy plaintext password. Thay vì dừng production process ngay tại `password_verify`, có thể bắt đầu từ dữ liệu đã được thiết kế cho vận hành:

| Câu hỏi điều tra | Dữ liệu an toàn hơn | Không cần xem |
| --- | --- | --- |
| KDF verify chậm ở node nào? | `service`, `instance`, latency histogram, queue depth | Mật khẩu, hash đầy đủ, salt/pepper |
| Hash format lỗi tăng sau deploy? | Mã định dạng/nhóm thuật toán, policy version, error category | PHC/bcrypt string của tài khoản thật |
| Có lỗi tạo session sau MFA? | Flow ID, outcome theo bước, exception category đã lọc | OTP, cookie, refresh token |
| Có brute force/credential stuffing? | Số lần thất bại, throttle, risk flags đã giảm thiểu | Candidate password hay raw request body |
| Pepper KMS bị gián đoạn? | KMS error class, latency, key version không bí mật | Key material hoặc secret configuration |
| Rehash bị conflict? | Credential version, CAS outcome, mã lỗi | Mật khẩu mới/cũ hoặc verifier từ DB |

Khi cần tái hiện, tạo **dữ liệu giả**, một verifier Argon2id giả và một service staging có cấu hình/độ tải tương đương. Với lỗi timing, queue, memory pressure hoặc format, dữ liệu tổng hợp thường giúp điều tra mà không cần thu bí mật của người dùng.

### 11.1. Ví dụ Python: audit sự kiện xác minh mà không đưa secret vào schema

Đây là **ví dụ tạo event có trường allowlist**, không triển khai đầy đủ API login. Việc thực thi password KDF phải nằm ở tầng riêng, với cơ chế giới hạn tải, xử lý account enumeration và quản lý session phù hợp.

```python
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


class VerifyOutcome(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    VERIFIER_ERROR = "verifier_error"


@dataclass(frozen=True)
class AuthDiagnosticEvent:
    event_id: str
    occurred_at: str
    flow_id: str
    event_type: str
    outcome: str
    algorithm_family: str
    latency_bucket_ms: str


def make_verification_event(
    flow_id: str,
    outcome: VerifyOutcome,
    algorithm_family: str,
    latency_bucket_ms: str,
) -> dict:
    if algorithm_family not in {"argon2id", "bcrypt", "scrypt", "pbkdf2"}:
        raise ValueError("invalid_algorithm_family")
    if latency_bucket_ms not in {"0-50", "50-100", "100-250", "250+"}:
        raise ValueError("invalid_latency_bucket")
    if not isinstance(outcome, VerifyOutcome):
        raise ValueError("invalid_outcome")
    if not isinstance(flow_id, str) or len(flow_id) > 80:
        raise ValueError("invalid_flow_id")

    event = AuthDiagnosticEvent(
        event_id=str(uuid4()),
        occurred_at=datetime.now(timezone.utc).isoformat(),
        flow_id=flow_id,
        event_type="auth.password.verify_completed",
        outcome=outcome.value,
        algorithm_family=algorithm_family,
        latency_bucket_ms=latency_bucket_ms,
    )
    return asdict(event)


# Chỉ dùng flow ID giả, không sử dụng mật khẩu thật trong test.
sample_event = make_verification_event(
    flow_id="demo-flow-123",
    outcome=VerifyOutcome.MISMATCH,
    algorithm_family="argon2id",
    latency_bucket_ms="50-100",
)
assert "password" not in sample_event
assert "password_hash" not in sample_event
assert "pepper" not in sample_event
assert "token" not in sample_event
```

Điểm cốt lõi là **hàm nhận những trường đã được phép**, không nhận `password`, `stored_hash`, exception raw hoặc request body rồi hy vọng logger sẽ tự lọc. Trong production, `flow_id` phải được server phát hành/kiểm tra và quyền đọc audit phải được giới hạn.

**Hạn chế của ví dụ:** một event an toàn **không tự bảo vệ cả ứng dụng** nếu web framework, APM, debugger hoặc crash reporter vẫn đang ghi raw request. Cần kiểm tra mọi nơi dữ liệu bí mật có thể chảy qua.

### 11.2. Quy ước không log secret khi gọi KDF

```text
PSEUDOCODE — không phải endpoint đăng nhập hoàn chỉnh:

credential = read_password_from_request()
stored = load_self_describing_verifier(account)
try:
    verify_using_stored_algorithm_salt_cost(stored, credential)
    emit_safe_event(outcome="match", flow_id=server_flow_id)
except PasswordMismatch:
    emit_safe_event(outcome="mismatch", flow_id=server_flow_id)
except VerifierUnavailableOrMalformed:
    emit_safe_event(outcome="verifier_error", flow_id=server_flow_id)
finally:
    release_unneeded_references_and_clear_controllable_mutable_buffers()

# Không in credential/stored hay toàn exception/request body.
# Không coi release/clear là bảo đảm zeroization toàn bộ memory.
# Chỉ sau KDF verify mới xử lý MFA, policy và việc cấp session.
```

Với Argon2id/bcrypt/scrypt/PBKDF2, thư viện verify thường tạo hoặc sử dụng bộ nhớ native. Giới hạn độ dài input và **cost metadata** trước khi thực thi để phòng KDF DoS, nhưng không giảm cost chỉ vì debug chậm.

## 12. Quy trình “break-glass” khi thật sự phải debug production

**Break-glass** là quy trình cấp quyền đặc biệt, có giám sát và thời hạn rõ ràng khi cách chẩn đoán thông thường không đủ. Đây không phải quyền vĩnh viễn cho toàn đội.

```mermaid
flowchart TD
    A["Phát hiện sự cố production"] --> B["Thử metric, trace đã lọc, logs an toàn"]
    B --> C{"Có thể tái hiện bằng dữ liệu giả?"}
    C -- "Có" --> D["Debug trên staging/test, không dùng secret thật"]
    C -- "Không" --> E["Đánh giá mức cần thiết và phạm vi bí mật"]
    E --> F["Phê duyệt break-glass, MFA, quyền ít nhất và TTL"]
    F --> G["Chỉ dùng kênh chẩn đoán được kiểm soát"]
    G --> H["Audit truy cập, theo dõi lệnh/thao tác ở mức an toàn"]
    H --> I["Thu hồi quyền, đóng endpoint và xác minh đóng"]
    I --> J["Đánh giá dữ liệu đã quan sát; xử lý incident và retention"]
```

### 12.1. Checklist phê duyệt trước phiên debug

1. Có **ticket/incident ID**, mục đích cụ thể và lý do phương án metric/trace/staging không đủ.
2. Xác định ai là người **đề nghị, phê duyệt, thực hiện và giám sát**; áp dụng phân tách vai trò khi mức rủi ro đòi hỏi.
3. Dùng **SSO/MFA**, access just-in-time và thời gian hết hạn; không cấp root/cluster-admin mặc định.
4. Hạn chế **workload, namespace, host, container, phiên**, không mở port debug công khai.
5. Xác định **dữ liệu nào được phép quan sát/thu**: ưu tiên metric, state tổng hợp và giả danh; không xem/copy password, token, pepper.
6. Có kế hoạch rollback và giới hạn ảnh hưởng vận hành khi breakpoint tạm dừng thread.
7. Kiểm soát nơi lưu tệp chẩn đoán, quyền tải xuống, chính sách xóa và quy trình incident nếu lộ bí mật.
8. Ghi audit việc **cấp, sử dụng và thu hồi quyền**, không ghi nội dung mật khẩu/biến nhạy cảm vào chính audit.

### 12.2. Sau phiên debug

- Thu hồi quyền debug/exec, token tạm, port-forward và cấu hình inspector; kiểm tra rằng môi trường production **đã trở về trạng thái không bật debug**.
- Xác định liệu có dump, screenshot, trace hay bản copy nào chứa bí mật; áp dụng retention/xóa theo chính sách.
- Nếu có khả năng password/token/key đã lộ, đánh giá **rotation/revocation** thích hợp, ảnh hưởng tới user/session và nghĩa vụ thông báo.
- Không tự động reset mọi mật khẩu chỉ vì một người được cấp debug; phải đánh giá **bằng chứng, phạm vi và rủi ro**. Nhưng cũng không coi “không thấy log bị sao chép” là chứng minh không có truy cập memory.
- Cập nhật runbook để lần sau có thể chẩn đoán qua **telemetry an toàn hơn**, giảm nhu cầu debugger.

## 13. Khi nghi ngờ debugger bị lạm dụng: phản ứng sự cố

Một endpoint debugger bất ngờ xuất hiện, Pod được cấp `SYS_PTRACE` không đúng chính sách, tiến trình phát sinh core dump không rõ lý do hoặc có phiên admin attach ngoài lịch phê duyệt đều là tín hiệu cần điều tra.

### 13.1. Các bước ứng phó ở mức phòng thủ

1. **Kích hoạt quy trình incident** với đội có thẩm quyền; khoanh vùng hệ thống/workload có nguy cơ.
2. **Hạn chế truy cập mới** tới debugger/diagnostic channel theo cách không xóa bằng chứng không cần thiết.
3. Bảo toàn audit về thay đổi cấu hình, quyền RBAC, identity của người vận hành, thời điểm kết nối/attach và artifact đã tạo; **không công khai dữ liệu bí mật**.
4. Xác định loại secret có thể xuất hiện trong memory và **cửa sổ thời gian phơi lộ**: password đang verify, session token, reset token, pepper, service credentials.
5. Thu hồi hoặc xoay vòng **token/khóa thực sự có nguy cơ**, theo plan không làm đứt xác thực toàn hệ thống một cách tùy tiện; password reset/rehash theo chính sách và đánh giá.
6. Kiểm tra mở rộng: quyền host/container, remote debug flag, coredump, APM, backup và các bản sao khác.
7. Cập nhật preventive/detective controls và báo cáo sự cố theo chính sách tổ chức/pháp luật áp dụng.

### 13.2. Các hậu quả không nên gộp chung

| Secret nghi bị lộ | Hướng xem xét |
| --- | --- |
| Một **mật khẩu rõ** trong flow | Đánh giá phạm vi user/flow, yêu cầu reset khi phù hợp, cảnh báo và kiểm tra session |
| Một số **password verifier** | Đánh giá khả năng dò offline, thuật toán/cost, DB/backup exposure và phản ứng credential incident |
| **Pepper toàn hệ thống** | Xem xét phiên bản khóa, rotation và kế hoạch rehash/migration; có thể ảnh hưởng nhiều account |
| **Session/refresh token** | Thu hồi/rotate token và session liên quan, kiểm tra dấu hiệu sử dụng bất thường |
| **KMS/service credential** | Thu hồi/rotate credential, kiểm tra quyền truy cập và audit các thao tác hậu lộ |
| **Salt** | Thường không phải secret; cần xét liệu lộ salt đi kèm verifier hay dữ liệu account khác |

**Không khẳng định debugger chắc chắn đã đọc bí mật chỉ vì có quyền attach.** Nhưng nếu có bằng chứng dump hoặc access, cũng không thể dựa vào password KDF để phủ nhận nguy cơ plaintext exposure.

## 14. Kiểm thử và đánh giá cấu hình

Không cần truy cập mật khẩu production để kiểm thử bảo vệ memory. Nên dùng **dữ liệu tổng hợp**, cấu hình production-like và bài kiểm tra có phạm vi được phê duyệt.

### 14.1. Ma trận kiểm thử

| Kịch bản | Kiểm tra cần đạt | Dấu hiệu thất bại |
| --- | --- | --- |
| Production image khởi chạy bình thường | Không bật remote inspector/JDWP/debug console | Cổng debug/flag vẫn xuất hiện |
| Operator không có quyền debug | Bị từ chối attach/exec/heap dump theo policy | Có thể truy cập process memory hoặc tạo dump trái phép |
| Quy trình break-glass được phê duyệt | Quyền chỉ cấp đúng scope/TTL, có audit | Quyền không tự hết hạn hoặc thiếu phê duyệt |
| Pod service không privileged | Không có `CAP_SYS_PTRACE` hoặc host PID tùy policy | Debug capability được cấp ngoài yêu cầu |
| Gặp crash trong auth service | Không tự xuất core dump chứa secret sang kho rộng | Dump tự gửi vào bucket/ticket công khai |
| KDF verify trong môi trường test | Dùng mật khẩu giả; không log raw input/verifier | Password hoặc PHC string xuất hiện trong logs/traces |
| Thực hiện reset thành công | Token đã dùng, password mới chỉ tồn tại khi cần, thông báo sau commit | Reset token/password xuất hiện trong dump/telemetry |
| Mở APM/profiler | Chỉ thu field được phép và không capture request body | Tool ghi password/OTP/token/header nhạy cảm |
| Credential/pepper KMS rotate | Key version và đường di trú được kiểm soát | Phải tắt kiểm tra password hoặc ghi key vào log |
| Disable debugger rồi redeploy | Kiểm tra cấu hình đã được áp trên mọi instance | Một instance cũ tiếp tục bật debug |
| User/session đồng thời, KDF tải cao | Giới hạn tài nguyên và timeout hợp lý | Breakpoint gây treo pool hoặc bypass rate limiting |
| Thu hồi quyền tạm sau incident | Thông tin cấp quyền/audit còn, quyền thực thi bị thu hồi | Token/role debug vẫn còn hiệu lực |

### 14.2. Test phát hiện secret đi qua log/telemetry

Trong môi trường **sandbox đã cấp phép**, dùng một chuỗi **canary giả** để kiểm tra đường đi:

```text
CANARY_VALUE = "DEMO_ONLY_NOT_A_REAL_PASSWORD"

1. Gửi một request thử nghiệm chứa canary tới service test.
2. Kiểm tra access logs, app logs, error tracker và traces.
3. Kiểm tra diagnostic events chỉ có flow_id/outcome/latency bucket.
4. Giả lập timeout, exception và retry trong KDF/provider/DB.
5. Nếu canary xuất hiện ở bất kỳ sink nào không được phép:
   đánh dấu rò rỉ dữ liệu, sửa tại nguồn trước khi triển khai.
```

**Không chạy phép thử này với mật khẩu thật hoặc trên production khi chưa được phê duyệt.** Mục tiêu chính là phát hiện thiết kế tự sao chép bí mật sang telemetry; không phải chứng minh một debugger đặc quyền không thể đọc memory.

### 14.3. Kiểm thử zeroization đúng mức

Với mã native có secure buffers, có thể kiểm thử rằng vùng nhớ **được quản lý cụ thể** đã được ghi đè sau thao tác và không bị compiler loại bỏ. Với Python/JavaScript/Java, không kết luận “không còn secret trong RAM” chỉ vì một object không còn reference hoặc một `bytearray` đã thành zero.

Nếu mục tiêu threat model là chống memory forensic sau crash hoặc máy chủ bị chiếm, hãy đánh giá **native secure memory, protected execution environment, KMS/HSM, isolation, swap/dump policy** và giới hạn của mỗi biện pháp, không dựa vào một unit test GC.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Mật khẩu đã hash bằng Argon2id nên debugger không thể thấy plaintext.” | Mật khẩu rõ vẫn cần có mặt khi ứng dụng nhận và verify. |
| “TLS bảo vệ mật khẩu kể cả sau khi request được giải mã.” | TLS bảo vệ đường truyền; plaintext có thể có trong memory endpoint. |
| “Chỉ có read-only debugger, không có nguy cơ điều khiển.” | Nhiều debugger/inspector có thể thay đổi trạng thái hoặc thực thi mã. |
| “Tắt Node inspector nghĩa là không thể dump memory.” | Còn quyền OS/heap diagnostic/crash dump và đường khác. |
| “Bind debug endpoint ở localhost là đủ.” | Local users, port forwarding và namespace/config vẫn thuộc threat model. |
| “Pod không privileged thì host admin không đọc được gì.” | Container hardening giúp giảm rủi ro, không vượt được mọi quyền kernel/host. |
| “Chỉ user root mới có thể attach process.” | Quyền tùy UID, OS policy, capabilities, protected process và namespaces. |
| “Salt là secret nên chỉ cần giấu salt.” | Salt thường public; password/pepper/token mới cần bảo vệ bí mật, verifier cũng nhạy cảm. |
| “Password hash trong dump tương đương password rõ.” | Hash hỗ trợ thử offline; plaintext có thể cho phép dùng ngay. |
| “Pepper ở env nên không nằm trong RAM.” | Environment/config secret có thể nằm trong process memory/diagnostics. |
| “Dùng KMS nghĩa là memory debugger không còn rủi ro.” | KMS có thể bảo vệ key không xuất ra, nhưng app vẫn xử lý input/output và có quyền gọi service. |
| “Xóa biến Python bằng `del` đã xóa mật khẩu khỏi RAM.” | Chỉ xóa reference; GC và các bản sao có thể còn. |
| “Ghi zero vào một `bytearray` xóa mọi bản sao.” | Chỉ ghi đè buffer đó; có thể có immutable/native copies và dump trước đó. |
| “Chặn core dump bằng `ulimit` ở terminal là đủ cho mọi service.” | Service manager/runtime có thể dùng cấu hình khác; phải kiểm tra thực tế. |
| “Heap dump chỉ để debug performance, không có PII.” | Có thể chứa chuỗi, tokens và object nhạy cảm. |
| “APM chỉ thu metrics, không thể làm lộ mật khẩu.” | Một số cấu hình thu request body, exception locals hoặc memory snapshots. |
| “Debugger trong production chỉ cần xin phép một lần.” | Cần scope, thời hạn, phê duyệt, audit và thu hồi sau mỗi lần. |
| “Không có log đọc secret nghĩa là không thể đã bị đọc.” | Truy cập memory có thể không được ghi chi tiết; cần điều tra và đánh giá rủi ro. |
| “Tăng bcrypt/Argon2id cost sẽ bảo vệ khỏi admin đọc process memory.” | KDF chống đoán offline; không làm plaintext vô hình trước debugger. |
| “Không bao giờ cần debug để vận hành an toàn.” | Có thể cần trong incident hiếm gặp; phải ưu tiên phương án ít nhạy cảm và break-glass có kiểm soát. |

## 16. Bài tập tình huống có hướng giải

### Bài 1 — Argon2id và breakpoint

**Đề:** DB chỉ lưu Argon2id PHC string, nhưng developer có quyền đặt breakpoint trước `verify(candidate, stored_hash)` trên production. Vì sao vẫn có rủi ro lộ mật khẩu?

**Hướng giải:** `candidate` là mật khẩu người dùng vừa nhập và có thể nằm trong biến local/buffer. Argon2id chỉ làm chậm **đoán mật khẩu từ verifier**, không che plaintext khỏi người đã có quyền đọc memory của service.

### Bài 2 — Debugger chỉ đọc?

**Đề:** Một đề xuất cấp remote debugger cho support với mô tả “chỉ xem biến, không có quyền admin”. Điều gì cần xác minh trước?

**Hướng giải:** Xem giao thức/runtime có thể **evaluate expression, gọi hàm, sửa biến hoặc thực thi mã** không; cơ chế authentication, mạng, thời hạn, audit, đặc quyền host và quy định không xem secret. Nên ưu tiên dashboard có allowlist field thay vì cấp debugger cho support.

### Bài 3 — Heap dump gửi qua ticket

**Đề:** Khi login bị lỗi, một JVM auth service tạo heap dump và tự đính kèm vào ticket hỗ trợ có quyền đọc rộng. Hãy nêu rủi ro và sửa.

**Hướng giải:** Dump có thể chứa password, verifier, token, pepper và request body. Cần ngừng tự động gửi, dùng metrics/staging, phê duyệt riêng khi cần dump, mã hóa và giới hạn quyền/retention, đánh giá những artifact đã bị chia sẻ.

### Bài 4 — Một `bytearray` đã zero

**Đề:** Python code xóa sạch `bytearray` sau verify và tuyên bố “mọi bản sao password đều đã biến mất”. Kết luận đúng không?

**Hướng giải:** Không. Hàm chỉ ghi đè **buffer cụ thể**. Python `str`/`bytes`, HTTP framework, thư viện native hoặc snapshot có thể giữ bản sao. Zeroization là best effort, không thay quyền debug tối thiểu.

### Bài 5 — `CAP_SYS_PTRACE` trong container

**Đề:** Một đội bật quyền `CAP_SYS_PTRACE` cho mọi Pod để debugger dễ attach khi có sự cố. Vì sao đây là cấu hình rủi ro?

**Hướng giải:** Tăng đặc quyền truy cập process memory theo phạm vi kernel/runtime cho phép. Chỉ cấp trong tình huống được phê duyệt với thời hạn và scope nhỏ; bình thường drop capability, tách workload/namespace và kiểm soát RBAC/debug containers.

### Bài 6 — Pepper lưu trong KMS

**Đề:** Service gọi KMS lấy pepper rồi cache ở biến global để tăng tốc. Có thể kết luận pepper không bao giờ nằm trong RAM của service không?

**Hướng giải:** Không. Nếu KMS trả **key material** cho ứng dụng, pepper có thể tồn tại trong RAM, thậm chí rất lâu vì cache. Một thiết kế để KMS/HSM thực hiện thao tác bên trong có thể giảm key export nhưng vẫn cần đánh giá dữ liệu đầu vào, quyền gọi API và failure modes.

### Bài 7 — Node inspector trên production

**Đề:** Một microservice Node.js được triển khai với `--inspect` và được port-forward khi cần debug. Biện pháp nào nên đặt trước?

**Hướng giải:** Ưu tiên **không bật inspector mặc định ở production**; dùng telemetry an toàn/staging. Nếu incident thật sự cần, phê duyệt break-glass, giới hạn scope/TTL/người có quyền, xác minh bind/forward/network và audit; tắt endpoint/thu hồi quyền sau phiên.

### Bài 8 — Mật khẩu hay password verifier nhạy cảm hơn?

**Đề:** Dump chứa một password rõ và một Argon2id verifier của người khác. Có nên xem hai dữ liệu này có cùng hậu quả?

**Hướng giải:** Không. Password rõ có thể được thử sử dụng trực tiếp, trong khi verifier thường cần **đoán offline** dựa trên KDF/cost. Cả hai là dữ liệu nhạy cảm nhưng mức tác động, phạm vi ứng phó và khả năng lợi dụng khác nhau.

### Bài 9 — Debugger không mở, nhưng core dump vẫn có

**Đề:** Team xác nhận không có port JDWP/inspector mở, nhưng hệ thống vẫn tự tạo core dump khi auth process crash. Việc tắt remote debugger đã giải quyết toàn bộ memory exposure chưa?

**Hướng giải:** Chưa. Core dump có thể sao chép memory ra file. Cần kiểm tra policy của OS/service manager/crash reporter, nơi lưu/retention và quyền đọc dump. Không đồng nhất remote debugger với mọi cơ chế lấy memory.

### Bài 10 — Tạo audit cho KDF latency

**Đề:** Muốn đo p95 latency Argon2id nhưng kỹ sư định log cả `candidate_password` và PHC hash để biết account nào chậm. Có cách an toàn hơn?

**Hướng giải:** Ghi `flow_id`, nhóm thuật toán/cost hoặc policy version, latency bucket, outcome và instance ID theo allowlist; dùng aggregate metrics và test trên dữ liệu giả. Không log password, verifier, pepper, token hay full request.

### Bài 11 — Breakpoint gây timeout MFA

**Đề:** Debugger dừng nhiều thread trong production, khiến OTP hết hạn và request login bị treo. Điều gì bị bỏ sót trong quy trình cấp quyền?

**Hướng giải:** Chỉ đánh giá khả năng đọc dữ liệu mà bỏ qua **tác động vận hành**. Cần xác định concurrency, timeout, số user bị ảnh hưởng, hướng rollback, maintenance/traffic isolation và ưu tiên debug staging hoặc trace đã lọc.

### Bài 12 — Ứng phó sau memory snapshot

**Đề:** Một snapshot có thể đã được một người không có thẩm quyền tải xuống. Trong đó có session token, pepper và password hash. Có nên chỉ thay password hashing cost rồi đóng sự cố?

**Hướng giải:** Không. Cần điều tra phạm vi và bảo toàn bằng chứng; **thu hồi session/token** liên quan, đánh giá key/pepper rotation, KDF/cost và password rehash/reset strategy; kiểm soát quyền snapshot/dump, audit và quy trình thông báo theo chính sách. Tăng cost không vô hiệu hóa token/pepper đã lộ.

## 17. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã lập bản đồ các nơi password, token, pepper, verifier và KMS credentials có thể xuất hiện trong memory.
- [ ] Phân biệt rủi ro **plaintext đang xử lý** với rủi ro **verifier bị đánh cắp để đoán offline**.
- [ ] Production không bật Node inspector, JDWP, debugpy/interactive console hoặc remote debug endpoint nếu không có phê duyệt.
- [ ] Người dùng support/operator bình thường chỉ có quyền **metrics, logs và audit đã giảm dữ liệu**, không có debugger quyền rộng.
- [ ] Quyền debug/heap dump được cấp theo **least privilege, MFA, phê duyệt, scope, TTL và audit**.
- [ ] Đã hạn chế OS process attach theo nền tảng: user isolation, `ptrace`/capabilities/dumpable policy hoặc cơ chế tương đương.
- [ ] Kubernetes/containers không chạy privileged tùy tiện, không cấp `SYS_PTRACE`; RBAC kiểm soát `exec`, ephemeral containers và host access.
- [ ] Core dump/heap dump/crash reporter được tắt hoặc kiểm soát chặt trên dịch vụ xử lý secret; nơi lưu có encryption/quyền/retention phù hợp.
- [ ] Không chứa mật khẩu, verifier, reset/session token hoặc pepper trong logs/traces/APM/request body dumps.
- [ ] Mật khẩu tồn tại trong luồng xử lý ngắn nhất khả thi, tránh sao chép vào globals, caches và closures lâu dài.
- [ ] Nếu dùng zeroization, chỉ công bố **phạm vi vùng nhớ được bảo vệ**, không hứa GC xóa mọi bản sao.
- [ ] KMS/HSM và pepper được triển khai theo threat model, không khẳng định mọi key đều không thể xuất vào RAM.
- [ ] Giới hạn mật khẩu đầu vào, chi phí và số lượng KDF đồng thời; debugger không làm giảm salt/cost hoặc bỏ MFA.
- [ ] Có phương án chẩn đoán bằng staging/dữ liệu giả, histogram, status enum và flow ID trước khi cần debugger.
- [ ] Khi phải debug production, có **break-glass runbook** và kế hoạch thu hồi quyền/đóng endpoint.
- [ ] Có kiểm thử production-like cho debug flags, OS/container policies, dump retention, log leakage và truy cập trái phép.
- [ ] Có kế hoạch incident response nếu memory snapshot/secret bị lộ: xác định phạm vi, revoke/rotate đúng loại dữ liệu, kiểm soát bản sao.
- [ ] Đã đánh giá pháp lý/quyền riêng tư và retention cho những artifact chẩn đoán có thể chứa dữ liệu cá nhân.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao **debugger access là một đặc quyền nhạy cảm** đối với hệ thống password hashing: mật khẩu/token/pepper có thể hiện diện trong RAM ngay cả khi DB chỉ lưu KDF verifier, heap/core dump tạo bản sao lâu dài, zeroization trong GC chỉ giảm thiểu được một phần. Bạn cũng thiết kế được các lớp phòng vệ thực tế — không mở remote debugging mặc định, giới hạn quyền OS/container, dùng telemetry đã làm sạch, break-glass có thời hạn và ứng phó khi phát hiện memory exposure — **mà không nhầm lẫn bảo vệ secret trong memory với chống dò đoán offline**.

### Tài liệu tham khảo

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý vòng đời secret, phân quyền, luân chuyển và hạn chế lộ dữ liệu.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id/bcrypt/scrypt/PBKDF2, salt, cost và pepper.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên ghi log, kiểm soát quyền và bảo vệ audit.
- [Linux `ptrace(2)` manual](https://man7.org/linux/man-pages/man2/ptrace.2.html): cơ chế quan sát/điều khiển tiến trình và các kiểm tra quyền.
- [Linux `core(5)` manual](https://man7.org/linux/man-pages/man5/core.5.html): cấu hình core dump và các điều kiện tạo dump.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): kiểm soát đặc quyền, capabilities và cấu hình container.
- [Kubernetes Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): các khả năng debug Pod và ephemeral container cần được quản lý quyền.
- [Node.js — Debugging](https://nodejs.org/en/learn/command-line/debugging): hướng dẫn/debugging và các lưu ý khi sử dụng Inspector.
- [Python `pdb` documentation](https://docs.python.org/3/library/pdb.html): debugger tương tác và những khả năng chẩn đoán của runtime.
