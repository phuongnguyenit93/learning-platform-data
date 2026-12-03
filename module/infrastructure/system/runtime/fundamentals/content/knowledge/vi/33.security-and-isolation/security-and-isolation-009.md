# Giới hạn bảo vệ của runtime khi gọi mã native hoặc dịch vụ ngoài

## 1. Vì sao runtime không tự bảo vệ được mọi lời gọi ra bên ngoài?

Runtime thường cung cấp nhiều cơ chế bảo vệ: kiểm tra kiểu dữ liệu, quản lý object, garbage collection, kiểm tra quyền truy cập, giới hạn API hoặc sandbox. Những cơ chế này giúp giảm lỗi và giới hạn một số hành vi, nhưng phạm vi bảo vệ của chúng có ranh giới.

Khi chương trình gọi **mã native** trong cùng process, mã đó thường chạy với quyền của process và có thể truy cập cùng không gian địa chỉ. Nếu native code ghi hỏng bộ nhớ, gọi API hệ điều hành nguy hiểm hoặc làm hỏng heap, runtime có thể không ngăn được và toàn bộ process có thể bị ảnh hưởng.

Khi chương trình gọi **dịch vụ ngoài** qua IPC, RPC hoặc mạng, dữ liệu và quyền điều khiển đi qua một ranh giới khác. Hai phía không chia sẻ trực tiếp cùng heap, nhưng vẫn phải đối mặt với xác thực, phân quyền, dữ liệu không tin cậy, giả mạo, replay, timeout, resource exhaustion và lỗi dependency.

Vì vậy, cần phân biệt ba điều:

- Runtime có thể kiểm soát các thao tác trong phạm vi mà nó quản lý.
- Hệ điều hành hoặc sandbox có thể tạo ranh giới cô lập mạnh hơn giữa process.
- Giao tiếp với dịch vụ ngoài cần một hợp đồng và mô hình tin cậy riêng.

Bài thuộc chương **Bảo mật và cô lập** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Nội dung áp dụng cho interpreter, JIT/AOT runtime, VM, native application, plugin, process, container và dịch vụ phân tán; ví dụ theo nền tảng chỉ minh họa những cơ chế có semantics khác nhau.

Sau bài này, người học có thể:

- Phân biệt runtime boundary, process boundary và service/network boundary.
- Hiểu giới hạn của managed memory, exception và API permission checks khi gọi native code.
- Đánh giá native extension chạy cùng process và native worker chạy process riêng.
- Hiểu sandbox, capability, OS policy, container và VM bảo vệ ở những lớp nào.
- Thiết kế xác thực, phân quyền và bảo vệ dữ liệu khi gọi dịch vụ ngoài.
- Hạn chế input độc hại, resource exhaustion, secret leakage và lỗi dependency.
- Dùng timeout, quota, cancellation và circuit breaker theo hợp đồng rõ.
- Xây dựng defense in depth và kiểm thử ranh giới tin cậy.

## 2. Runtime boundary, process boundary và service boundary

Ba ranh giới này không tương đương:

| Ranh giới | Hai phía chia sẻ gì? | Rủi ro chính |
| --- | --- | --- |
| **Runtime boundary** | Có thể là các vùng quản lý khác nhau trong cùng process hoặc cùng runtime host. | Sai lệch hợp đồng API, type/lifetime, quyền runtime. |
| **Process boundary** | Không gian địa chỉ riêng; giao tiếp qua OS object, pipe, socket, shared memory hoặc IPC. | Quyền process, kernel attack surface, IPC validation. |
| **Service/network boundary** | Thường qua protocol và transport; có thể nằm trên cùng máy hoặc máy khác. | Authentication, authorization, network trust, replay, availability và data validation. |

Native library được load vào process không tạo ra process boundary chỉ vì nó được viết bằng ngôn ngữ khác hoặc được đóng gói thành file riêng. Ngược lại, hai process trên cùng máy vẫn có process boundary dù chúng dùng cùng một runtime.

~~~mermaid
flowchart TD
    A["Ứng dụng"]
    B["Runtime-managed code"]
    C["Native module trong cùng process"]
    D["Process riêng / sandbox"]
    E["Dịch vụ ngoài"]
    A --> B
    B --> C
    B --> D
    B --> E
    C -.-> F["Chia sẻ address space và quyền process"]
    D -.-> G["OS kiểm soát process boundary"]
    E -.-> H["Protocol, identity và network policy"]
~~~

Sơ đồ nhấn mạnh rằng kiểu đóng gói không quyết định mức cô lập. Cần xem code thực thi ở đâu, có chia sẻ address space không, quyền được cấp ra sao và dữ liệu đi qua ranh giới nào.

## 3. Xác định threat model trước khi chọn cơ chế bảo vệ

Một threat model tối thiểu cần xác định:

- **Assets:** dữ liệu, secret, token, file, socket, memory, tài khoản và tính sẵn sàng của dịch vụ.
- **Actors:** người dùng, plugin, thư viện bên thứ ba, process con, dịch vụ từ xa và operator.
- **Trust assumptions:** thành phần nào được tin cậy, thành phần nào chỉ được xem là có thể sai hoặc độc hại.
- **Entry points:** API native, callback, file, environment, IPC endpoint, RPC method và plugin loader.
- **Security goals:** confidentiality, integrity, availability, isolation và auditability.
- **Failure impact:** một lỗi ảnh hưởng một request, một worker, toàn process hay toàn host?

Không nên gắn nhãn một thành phần là “nội bộ” rồi mặc định nó đáng tin. Một thư viện nội bộ vẫn có thể có bug; một dịch vụ cùng mạng vẫn có thể bị xâm nhập; một plugin do bên thứ ba cung cấp có thể chạy mã tùy ý trong process host nếu được load trực tiếp.

## 4. Native code trong cùng process có thể làm gì?

Native code được load vào cùng process thường có quyền thực thi ở mức tương đương các phần code khác của process. Tùy OS và cấu hình, nó có thể:

- Đọc hoặc ghi vùng nhớ process nếu có địa chỉ và quyền truy cập.
- Làm hỏng heap hoặc metadata của allocator.
- Gọi API hệ điều hành theo credentials/token của process.
- Mở file, socket hoặc thiết bị trong phạm vi quyền process.
- Tạo thread, signal hoặc callback.
- Gọi lại runtime hoặc sửa trạng thái mà runtime đang quản lý.
- Làm crash hoặc treo toàn process.

Runtime có thể cung cấp wrapper kiểm tra tham số trước khi gọi, nhưng sau khi chuyển quyền điều khiển sang native code, wrapper không tự tạo ra một sandbox. Native code có thể không tuân thủ quy tắc mà managed code đang tuân theo.

### 4.1. Cùng process nghĩa là cùng miền lỗi lớn

Nếu native library ghi vượt buffer, gọi function pointer sai hoặc giải phóng nhầm allocation, tác động có thể lan sang toàn process. VM, thread khác, object managed và các request không liên quan có thể bị ảnh hưởng.

Một exception managed có thể được bắt theo semantics của runtime; segmentation fault, access violation hoặc heap corruption thường không thể được phục hồi an toàn chỉ bằng một try/catch ở tầng ứng dụng.

## 5. Managed runtime bảo vệ được gì?

Managed runtime có thể giảm một số nhóm lỗi:

- Type checking và kiểm tra truy cập object theo mô hình runtime.
- Bounds checking cho các cấu trúc được runtime quản lý.
- Garbage collection quản lý lifetime của managed object.
- Kiểm tra trạng thái object/handle theo API.
- Permission hoặc capability check ở các API mà runtime kiểm soát.
- Sandbox hoặc verifier đối với một số loại module/code.

Những bảo vệ này chỉ áp dụng trong phạm vi implementation và hợp đồng của runtime. Chúng không tự động áp dụng cho raw pointer, native heap, OS handle hoặc dịch vụ bên ngoài.

### 5.1. Garbage collection không quản lý mọi bộ nhớ

GC chỉ quản lý các object và reference mà collector nhận biết. Native allocation, memory mapping, device buffer hoặc pointer được giữ bên ngoài có thể cần cleanup riêng. Một raw pointer không nhất thiết giữ object managed sống; object có thể bị di chuyển hoặc thu hồi nếu không dùng handle/pinning đúng cách.

### 5.2. Exception không phải cơ chế cô lập lỗi native

Exception giúp biểu diễn lỗi theo control flow của runtime. Nó không bảo đảm bắt được process crash, memory corruption, native abort hoặc lỗi kernel. Nếu native code làm hỏng trạng thái process, tiếp tục thực thi có thể nguy hiểm ngay cả khi một signal/exception handler đã chạy.

## 6. Runtime permission check không thay thế OS authorization

Một runtime có thể cung cấp API kiểm tra “module này có quyền đọc file không?”. Nhưng nếu native code có thể gọi thẳng OS API trong cùng process, runtime-level check chỉ bảo vệ những đường đi đi qua runtime.

OS authorization thường dựa trên credentials, token, ACL, capability, sandbox policy và quyền của handle. Đây là lớp cần thiết để giới hạn hành động ngay cả khi code trong process không tuân theo wrapper.

Một kiểm tra ở ứng dụng cũng có thể gặp TOCTOU (time-of-check to time-of-use): trạng thái tài nguyên thay đổi sau lúc kiểm tra nhưng trước khi sử dụng. Với thao tác nhạy cảm, hãy dùng API nguyên tử hoặc handle được mở với quyền phù hợp thay vì chỉ kiểm tra đường dẫn trước.

## 7. Native extension, plugin và thư viện bên thứ ba

Plugin native thường được load để mở rộng chức năng mà không cần sửa executable chính. Nhưng nếu plugin chạy trong cùng process, nó thường có thể ảnh hưởng toàn bộ host.

Rủi ro gồm:

- Plugin có lỗi memory safety hoặc data race.
- Plugin gọi API ngoài phạm vi chức năng dự kiến.
- Plugin đọc secret hoặc dữ liệu của host.
- Plugin giữ callback/handle sau khi host nghĩ rằng đã unload.
- Plugin có dependency binary độc hại hoặc bị thay thế.
- Plugin gây crash, deadlock hoặc resource exhaustion.

Một giao diện plugin ổn định và kiểm tra version giúp tương thích; nó không phải security boundary. Nếu plugin không đáng tin, cân nhắc chạy plugin trong process riêng với IPC/capability được giới hạn.

## 8. Khi nào nên chuyển native code sang process riêng?

Process riêng phù hợp khi:

- Code đến từ nguồn không hoàn toàn tin cậy.
- Lỗi native có thể làm hỏng toàn host.
- Cần giới hạn quyền filesystem/network.
- Cần restart worker độc lập.
- Cần giới hạn CPU, memory hoặc số process.
- Muốn cập nhật/unload component mà không ảnh hưởng runtime chính.

~~~mermaid
flowchart TD
    A["Native component"]
    B{"Mức tin cậy và tác động lỗi?"}
    C["Cùng process"]
    D["Process riêng"]
    E["Chỉ dùng khi code đáng tin<br/>và chấp nhận chung miền lỗi"]
    F["IPC với protocol hẹp<br/>OS sandbox và resource limits"]
    A --> B
    B -->|"Tin cậy cao / chi phí thấp"| C --> E
    B -->|"Không tin cậy / lỗi nghiêm trọng"| D --> F
~~~

Process riêng tăng chi phí IPC, serialization và vận hành. Nhưng nó tạo một ranh giới address space và cho phép OS áp dụng identity, resource limit, filesystem/network policy riêng.

## 9. Process isolation có giới hạn

Process boundary ngăn code trực tiếp đọc/ghi address space của process khác theo cơ chế thông thường, nhưng không làm các process hoàn toàn độc lập:

- Chúng vẫn chia sẻ kernel và có thể cùng dùng CPU, memory, disk hoặc network.
- IPC có thể mang dữ liệu độc hại hoặc authority.
- Một process có quyền cao có thể tác động process khác.
- Kernel vulnerability có thể phá vỡ cô lập.
- Shared memory hoặc inherited handles có thể mở lại một đường truy cập chung.
- Cấu hình user/group/capability sai có thể làm ranh giới yếu đi.

Vì vậy, process isolation cần đi kèm least privilege, IPC validation, resource limits và OS hardening phù hợp.

## 10. OS sandbox và capability

Sandbox là tập cơ chế hạn chế những gì code/process được phép làm. Sandbox có thể giới hạn:

- Filesystem path hoặc object được truy cập.
- Network endpoint và loại socket.
- System call hoặc kernel operation.
- Device, IPC endpoint và shared memory.
- CPU, memory, process/thread và I/O.
- Quyền thực hiện thao tác quản trị.

**Capability-based design** cấp cho thành phần các capability cụ thể thay vì quyền truy cập tổng quát. Ví dụ, worker chỉ nhận một file handle read-only và một pipe output; nó không được cấp quyền đọc toàn bộ thư mục hoặc mở kết nối mạng tùy ý.

Capability cần được quản lý như tài nguyên có lifetime: ai tạo, ai nhận, quyền gì, có thể duplicate không và khi nào đóng.

## 11. Ví dụ cơ chế cô lập trên Linux và POSIX

Các hệ Unix-like có nhiều cơ chế khác nhau:

- **UID/GID và supplementary groups:** xác định user/group credentials.
- **Linux capabilities:** tách một số quyền đặc biệt thành tập quyền nhỏ.
- **Namespaces:** tạo góc nhìn riêng về PID, mount, network, user và các tài nguyên khác.
- **cgroups:** giới hạn và thống kê tài nguyên process group.
- **seccomp:** lọc system call mà process có thể thực hiện.
- **Filesystem permissions/ACL:** giới hạn truy cập file và directory.
- **SELinux/AppArmor:** áp dụng mandatory access control theo policy.
- **rlimit:** đặt giới hạn cho một số tài nguyên process.

Không phải tất cả đều là sandbox hoàn chỉnh khi dùng riêng lẻ. Ví dụ, seccomp lọc system call nhưng không tự xác thực dữ liệu IPC; namespace tách một số góc nhìn nhưng không tự giới hạn mọi syscall hoặc mọi tài nguyên. Cần kết hợp theo threat model.

## 12. Ví dụ cơ chế cô lập trên Windows

Windows có các cơ chế có thể kết hợp:

- **Access token/restricted token:** giới hạn identity, group và privilege.
- **Integrity level:** áp dụng một số quy tắc mandatory integrity.
- **AppContainer:** tạo môi trường ứng dụng với capability và giới hạn truy cập theo policy.
- **Job Objects:** quản lý process group và áp dụng một số giới hạn tài nguyên.
- **Handle list/inheritance control:** chỉ truyền những handle được chọn.
- **Windows Filtering Platform/firewall policy:** giới hạn network theo cấu hình hệ thống.

Tên API và mức bảo vệ phụ thuộc phiên bản Windows, loại ứng dụng và policy. Không nên coi việc chạy dưới một tài khoản thường là đủ nếu process vẫn nhận handle hoặc token có quyền cao.

## 13. Container và virtual machine không giống nhau

| Cơ chế | Cách cô lập chính | Giới hạn cần nhớ |
| --- | --- | --- |
| **Process sandbox** | OS policy giới hạn một process. | Chia sẻ kernel với host. |
| **Container** | Namespace, cgroup, capability và filesystem view. | Thường chia sẻ kernel host. |
| **Virtual machine** | Hypervisor cung cấp môi trường máy ảo và kernel guest riêng. | Vẫn phụ thuộc hypervisor, device emulation và cấu hình. |
| **Process riêng không sandbox** | Address space riêng. | Có thể vẫn chạy cùng user và quyền rộng. |

Container hữu ích cho packaging và resource isolation nhưng không mặc nhiên là ranh giới mạnh như VM. VM cung cấp kernel guest riêng, nhưng cũng không phải cách ly tuyệt đối: hypervisor, virtual device, shared folder, clipboard, guest agent và network vẫn tạo attack surface.

Chọn mức cô lập theo mức độ tin cậy, impact, chi phí và khả năng vận hành; không chọn chỉ dựa trên tên công nghệ.

## 14. WebAssembly và host capability

Một WebAssembly runtime thường cung cấp memory model và execution sandbox riêng. Module chỉ có thể gọi các chức năng bên ngoài thông qua imports/host functions mà host cung cấp.

Điều này hỗ trợ capability-oriented design:

- Host chỉ import hàm mà module cần.
- File/network access có thể được giới hạn theo capability.
- Module có memory riêng theo mô hình runtime.
- Host kiểm tra tham số, length và quyền trước khi thực hiện thao tác.

Nhưng sandbox WebAssembly không tự làm host function an toàn. Nếu host function nhận path tùy ý, không giới hạn kích thước hoặc cấp quyền rộng, module vẫn có thể gây tác động lớn thông qua capability đó. Runtime implementation và host cũng cần được cập nhật, cấu hình đúng.

## 15. Gọi dịch vụ ngoài: một ranh giới tin cậy khác

Khi gọi dịch vụ ngoài, chương trình gửi request qua một protocol. Dịch vụ có thể:

- Nằm trong cùng host nhưng process khác.
- Nằm trong mạng nội bộ.
- Được cung cấp bởi cloud hoặc vendor.
- Nằm trên một máy do tổ chức khác quản lý.

Không nên coi dịch vụ đáng tin chỉ vì nó nằm trong private network hoặc cùng cluster. Network location không thay thế authentication và authorization. Một service có thể bị cấu hình sai, bị xâm nhập hoặc trả dữ liệu không đúng hợp đồng.

## 16. Authentication và authorization giữa các service

Hai phía cần phân biệt:

- **Authentication:** xác minh service/client nào đang kết nối.
- **Authorization:** xác định principal đó được gọi method nào và truy cập resource nào.

Các mô hình thường gặp:

- Service identity hoặc workload identity.
- Mutual TLS (mTLS) để xác thực cả client và server ở tầng transport.
- Token có audience, scope và expiration phù hợp.
- Policy theo tenant, resource và operation.
- Credential ngắn hạn thay vì secret dài hạn dùng chung.

mTLS chứng minh danh tính certificate theo trust configuration; nó không tự quyết định client được phép đọc mọi dữ liệu. Authorization vẫn cần kiểm tra ở service nhận request.

## 17. TLS bảo vệ kênh, không thay thế logic ứng dụng

TLS có thể bảo vệ confidentiality và integrity dữ liệu trên đường truyền, đồng thời xác thực server theo cách triển khai. mTLS bổ sung xác thực client bằng certificate.

TLS không tự bảo vệ:

- Secret bị ghi vào log ở hai đầu.
- Dữ liệu sai hoặc độc hại do client đã xác thực gửi.
- Quyền truy cập quá rộng sau khi kết nối thành công.
- Replay ở tầng ứng dụng nếu protocol không có biện pháp phù hợp.
- Service bị xâm nhập hoặc endpoint giả mạo do trust store/certificate validation sai.

Phải xác minh certificate đúng cách, quản lý trust roots và rotation, đồng thời thiết kế authorization và input validation ở tầng ứng dụng.

## 18. Validate request và response

Mọi dữ liệu qua boundary cần được xem là input có thể sai, kể cả dữ liệu từ service nội bộ:

- Kiểm tra schema và version.
- Giới hạn độ dài string, array, nesting depth và payload size.
- Kiểm tra enum, numeric range và overflow.
- Kiểm tra nullability và trường bắt buộc.
- Chuẩn hóa encoding.
- Kiểm tra identifier và resource ownership.
- Xử lý unknown field theo policy tương thích.
- Không deserialize object tùy ý hoặc kích hoạt type construction ngoài dự kiến.

Response cũng cần được validate. Service được xác thực vẫn có thể có bug, version mismatch hoặc bị xâm nhập.

## 19. Secret và credential khi gọi dịch vụ ngoài

Secret có thể là API key, token, private key, certificate material hoặc credential truy cập database. Một số lỗi phổ biến:

- Hard-code secret trong source hoặc image.
- Đưa secret vào command line hoặc environment rồi truyền cho child không cần.
- Ghi token vào log, trace hoặc exception message.
- Dùng một credential chung cho nhiều service.
- Không rotation khi nhân sự hoặc workload thay đổi.
- Cấp scope quá rộng hoặc lifetime quá dài.

Ưu tiên workload identity hoặc secret manager nếu môi trường hỗ trợ. Cấp credential ngắn hạn, scope tối thiểu, có rotation và audit. Không trả secret trong response hoặc error message cho caller không có quyền.

## 20. Giới hạn filesystem và network

Một runtime có thể cung cấp wrapper cho filesystem/network, nhưng native code trong cùng process có thể gọi API OS trực tiếp nếu process có quyền. Muốn giới hạn chắc hơn, cần policy ở OS hoặc chuyển code sang process riêng.

Với dịch vụ ngoài, cần giới hạn endpoint mà client có thể gọi. Một service nhận URL do người dùng cung cấp có thể bị lợi dụng để truy cập metadata endpoint, localhost hoặc mạng nội bộ (SSRF). Cần allowlist scheme/host/port, kiểm tra DNS/IP sau resolve, xử lý redirect và giới hạn egress theo policy.

Không nên chỉ kiểm tra chuỗi URL một lần rồi giả định đích mạng không thay đổi; DNS rebinding, redirect hoặc proxy configuration có thể thay đổi endpoint thực tế.

## 21. Resource exhaustion và quota

Code native hoặc service ngoài có thể tiêu thụ tài nguyên vượt dự kiến:

- CPU loop hoặc request compute nặng.
- Payload lớn làm tăng memory allocation.
- Nhiều connection hoặc file descriptor.
- Queue không giới hạn.
- Decompression bomb hoặc dữ liệu lồng sâu.
- Retry storm khi dependency chậm.
- Callback/task không kết thúc.

Giới hạn nên được đặt ở nhiều lớp:

| Tài nguyên | Biện pháp |
| --- | --- |
| CPU | CPU quota, worker limit, execution budget. |
| Memory | Memory limit, payload cap, bounded buffer. |
| Concurrency | Semaphore, connection pool, per-tenant quota. |
| Queue | Bounded queue, backpressure, reject policy. |
| Network | Egress policy, rate limit, connection timeout. |
| File/handle | Descriptor limit, handle accounting, cleanup. |
| Time | Deadline, timeout và cancellation. |

Quota cần có phạm vi: per request, per user, per tenant, per process hoặc toàn service. Một giới hạn toàn cục duy nhất có thể để một tenant tiêu thụ hết tài nguyên của các tenant khác.

## 22. Timeout, deadline và cancellation

Timeout giới hạn thời gian chờ của caller. Deadline biểu diễn mốc cuối mà operation còn được phép tiếp tục. Cancellation yêu cầu operation dừng, nhưng không đảm bảo nó đã dừng ngay.

Với một request đi qua nhiều service, nên truyền ngân sách thời gian end-to-end hoặc deadline theo protocol đã định nghĩa. Mỗi service tính phần thời gian còn lại theo clock phù hợp và không cấp lại toàn bộ timeout mới cho từng hop.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant A as Service A
    participant B as Service B
    participant D as Dependency
    C->>A: Request + deadline/budget
    A->>B: Request + remaining budget
    B->>D: Call + remaining budget
    D-->>B: Result hoặc timeout
    B-->>A: Result / error
    A-->>C: Response / timeout
    Note over A,D: Cancellation có thể đến sau khi work đã bắt đầu
~~~

Khi timeout, cần quyết định operation nền sẽ được hủy, tiếp tục và lưu kết quả, hay chuyển ownership sang một manager khác. Không được giả định caller ngừng chờ nghĩa là server đã ngừng thực hiện công việc.

## 23. Retry, idempotency và circuit breaker

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không kiểm soát có thể khuếch đại sự cố:

- Nhiều client retry cùng lúc tạo retry storm.
- Operation đã thành công nhưng response bị mất, client retry và tạo side effect lần hai.
- Retry làm tăng queue khi service vốn đã quá tải.
- Timeout bị hiểu nhầm là operation chưa chạy.

Chỉ retry khi lỗi và operation cho phép. Dùng backoff có jitter, giới hạn số lần retry và deadline tổng. Với operation tạo side effect, cần idempotency key hoặc cơ chế deduplication.

**Circuit breaker** tạm ngừng gửi request tới dependency đang lỗi để tránh làm tình trạng quá tải nặng hơn. Nó cần trạng thái đóng/mở/half-open và policy phục hồi phù hợp; không thay thế timeout hoặc retry budget.

## 24. Error handling và thông tin rò rỉ

Lỗi native hoặc remote service có thể chứa path, query, SQL, hostname, token, stack trace hoặc chi tiết hạ tầng. Không nên đưa toàn bộ lỗi nội bộ vào response cho người dùng.

Một hợp đồng lỗi nên phân biệt:

- Lỗi input của caller.
- Lỗi xác thực/phân quyền.
- Lỗi dependency.
- Timeout/cancellation.
- Lỗi nội bộ không dự kiến.
- Lỗi tạm thời có thể retry.

Log nội bộ có thể giữ correlation ID và chi tiết đã được kiểm soát; response bên ngoài nên chứa mã lỗi và thông tin đủ để caller xử lý mà không lộ secret hoặc cấu trúc nội bộ.

## 25. Integrity và serialization boundary

Serialization không tự làm dữ liệu an toàn. Parser có thể bị tấn công bởi payload quá sâu, số lượng object quá lớn, integer overflow hoặc cấu trúc tham chiếu vòng.

Các nguyên tắc:

- Ưu tiên format có schema rõ và parser được duy trì.
- Giới hạn payload, nesting, collection count và string length.
- Kiểm tra version và required field.
- Không cho phép deserialize arbitrary class/type nếu không cần.
- Kiểm tra chữ ký/MAC khi protocol cần xác minh nguồn và tính toàn vẹn.
- Phân biệt integrity của transport với integrity của object lưu trữ lâu dài.

Nếu request tạo side effect, cần kiểm tra authorization tại resource/action cụ thể; chữ ký hợp lệ chỉ chứng minh dữ liệu đến từ key tương ứng, không chứng minh hành động được phép.

## 26. Logging, tracing và audit

Để điều tra lỗi ở boundary, log nên ghi:

- Caller/service identity đã được xác minh.
- Operation và resource category.
- Correlation/request ID.
- Kết quả authorization ở mức phù hợp.
- Timeout, retry, cancellation và quota event.
- Phiên bản protocol và dependency.
- Lỗi đã được phân loại.

Tránh ghi raw token, password, private key, payload nhạy cảm hoặc toàn bộ environment. Dùng redaction, structured logging, access control cho log và retention phù hợp.

Audit log cần đủ để tái dựng hành động quan trọng nhưng không biến log thành kho secret thứ hai.

## 27. Native code và remote service có miền lỗi khác nhau

| Thuộc tính | Native code cùng process | Dịch vụ ngoài |
| --- | --- | --- |
| Address space | Thường chia sẻ với host. | Riêng process/máy. |
| Crash | Có thể làm sập host process. | Thường làm lỗi call/dependency; caller có thể còn sống. |
| Memory safety | Có thể làm hỏng heap host. | Dữ liệu qua protocol, không chia sẻ heap trực tiếp. |
| Authentication | Thường dựa vào trust/load policy và OS context của process. | Cần xác thực peer/service theo protocol. |
| Authorization | Quyền process/OS và API contract. | Policy theo principal, method và resource. |
| Timeout | Có thể cần thread/process isolation nếu native call không thể dừng. | Có timeout ở transport/caller nhưng server work có thể tiếp tục. |
| Isolation | Thấp nếu cùng process. | Process/network boundary; mức bảo vệ phụ thuộc OS và deployment. |

Không nên kết luận remote service luôn an toàn hơn. Nó giảm rủi ro chia sẻ heap nhưng tạo thêm attack surface về network, credentials, protocol và dependency availability.

## 28. Defense in depth

Một kiến trúc an toàn thường dùng nhiều lớp:

1. Xác định threat model và dữ liệu cần bảo vệ.
2. Giảm số lượng native entry point và API được expose.
3. Validate kiểu, kích thước, range và ownership ở bridge.
4. Dùng least privilege cho process và service identity.
5. Chạy code ít tin cậy trong process/sandbox riêng.
6. Giới hạn filesystem, network, syscall và resource.
7. Xác thực service, phân quyền method/resource và bảo vệ transport.
8. Áp dụng timeout, quota, bounded queue và cancellation.
9. Ghi log/audit có kiểm soát và cập nhật dependency.
10. Kiểm thử boundary, failure mode và khả năng phục hồi.

~~~mermaid
flowchart TD
    A["Threat model"]
    B["API / input validation"]
    C["Least privilege"]
    D["Process / sandbox isolation"]
    E["Authenticated protocol"]
    F["Quota / timeout / backpressure"]
    G["Monitoring / audit / updates"]
    H["Reduced impact"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Không có một lớp nào bảo đảm mọi thứ. Defense in depth giúp một lỗi ở lớp này không lập tức biến thành compromise toàn hệ thống.

## 29. Vòng đời và thu hồi quyền

Isolation không chỉ là trạng thái lúc process khởi động. Trong suốt vòng đời cần quản lý:

- Handle và descriptor được mở hoặc truyền.
- Credential và token được cấp/rotate/revoke.
- Callback và subscription còn active.
- Worker/task đang chạy.
- Sandbox policy và resource quota.
- Plugin/library version.
- Session hoặc connection của dịch vụ ngoài.

Khi shutdown hoặc unload, phải ngừng nhận work mới, drain/cancel work đang chạy, chờ callback quiescent rồi mới đóng handle hoặc giải phóng context. Nếu chỉ hạ quyền nhưng giữ descriptor đặc quyền, process vẫn có thể giữ authority qua descriptor đó.

## 30. Supply chain và cập nhật thành phần

Native library, runtime, container image và remote service đều phụ thuộc vào chuỗi cung ứng phần mềm:

- Binary có đúng nguồn và chữ ký không?
- Dependency có phiên bản được hỗ trợ không?
- Có thư viện trùng tên trong search path không?
- Build có reproducible hoặc provenance rõ không?
- Có lỗ hổng đã biết cần cập nhật không?
- Plugin có được review và ký trước khi load không?

Không nên coi package manager hoặc registry nội bộ là bằng chứng tuyệt đối về độ an toàn. Hãy kiểm tra provenance, pin version phù hợp, cập nhật có kiểm soát và giảm quyền của thành phần ngay cả khi nó đến từ nguồn được tin cậy.

## 31. Kiểm thử ranh giới bảo mật

Kiểm thử nên bao gồm cả đường bình thường và tình huống lỗi:

- Input null, rỗng, quá lớn, sai encoding hoặc sai schema.
- Native function trả lỗi, crash hoặc không phản hồi.
- Plugin giữ pointer/callback sau thời hạn hợp đồng.
- Process con nhận environment/handle ngoài allowlist.
- Service trả response sai version hoặc sai dữ liệu.
- Token hết hạn, sai audience hoặc thiếu scope.
- Timeout xảy ra trong khi server vẫn đang xử lý.
- Retry sau khi side effect đã xảy ra.
- Queue đầy, quota cạn và dependency quá tải.
- Sandbox từ chối filesystem/network/syscall ngoài policy.
- Process worker bị kill và host phục hồi.

Fuzzing, fault injection, process kill test, permission test và load test có thể phát hiện lỗi mà unit test thông thường bỏ qua. Thực hiện trong môi trường kiểm thử được kiểm soát, không thử phá sandbox trên hệ thống production.

## 32. Bảng chọn mức cô lập

| Tình huống | Lựa chọn có thể phù hợp | Lý do |
| --- | --- | --- |
| Thư viện nội bộ, được kiểm soát, hiệu năng call cao | Native module cùng process | Chi phí thấp, chấp nhận chung miền lỗi. |
| Plugin của bên thứ ba | Process riêng hoặc sandbox chuyên dụng | Hạn chế quyền và cô lập crash. |
| Parser xử lý file không tin cậy | Worker process ít quyền | Giảm tác động memory corruption và resource abuse. |
| Công cụ cần quyền hệ thống nhỏ, rõ | Process với capability/handle cụ thể | Cấp đúng authority cần thiết. |
| Dịch vụ nội bộ qua mạng | Authenticated RPC + authorization + quota | Mạng nội bộ vẫn là trust boundary. |
| Code chạy từ user hoặc tenant | Sandbox mạnh hoặc process/VM riêng | Hạn chế truy cập chéo tenant. |
| Thành phần có yêu cầu isolation rất cao | VM/hypervisor hoặc môi trường chuyên dụng | Kernel guest riêng và policy độc lập hơn, với chi phí cao hơn. |

Đây là hướng lựa chọn, không phải chứng nhận an toàn. Cần kiểm tra implementation, cấu hình và threat model thực tế.

## 33. Chẩn đoán lỗi bảo vệ và cô lập

Khi một component truy cập ngoài phạm vi hoặc làm ảnh hưởng host, hãy hỏi:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Code chạy ở đâu? | Cùng process, process riêng, container hay VM? |
| Ai kiểm soát identity? | User, token, service account và group nào? |
| Quyền nào được cấp? | Capability, ACL, handle access mask và network policy. |
| Native boundary có gì? | Pointer, buffer, callback, exception và ownership contract. |
| Input có giới hạn không? | Payload, nesting, path, URL và numeric range. |
| Service đã xác thực chưa? | Certificate, token, audience, scope và expiry. |
| Queue/resource có bounded không? | CPU, memory, connection, worker và backlog. |
| Timeout có dừng operation không? | Server/native work có thể tiếp tục sau caller timeout không? |
| Secret có bị truyền/log không? | Environment, child process, trace và error output. |
| Shutdown có quiescent không? | Callback, worker và handle còn active không? |

### 33.1. Triệu chứng thường gặp

- **Native bug làm sập VM:** native code cùng process, không có process isolation.
- **Runtime permission check bị bỏ qua:** native code gọi trực tiếp OS API.
- **Child có quyền quá rộng:** kế thừa handle, environment, token hoặc credentials không cần thiết.
- **Service nội bộ bị gọi trái phép:** nhầm network location với authentication/authorization.
- **Request timeout nhưng server tiếp tục tốn CPU:** timeout ở caller không tự hủy operation phía server.
- **Retry làm side effect lặp:** thiếu idempotency hoặc deduplication.
- **Worker làm cạn tài nguyên host:** thiếu quota, bounded queue hoặc cgroup/job limit.
- **Sandbox vẫn đọc được file ngoài dự kiến:** policy mount/path/handle hoặc capability quá rộng.
- **Secret xuất hiện trong log:** logging/redaction không được áp dụng tại boundary.
- **Unload plugin gây crash:** code pointer/callback/thread chưa đạt quiescence.

## 34. Những nhầm lẫn thường gặp

**“Managed runtime nghĩa là mọi code chạy trong process đều an toàn.”** Không. Native code có thể bỏ qua managed memory checks và làm hỏng process.

**“Try/catch bắt được mọi lỗi native.”** Không. Crash, access violation và heap corruption không phải exception managed thông thường.

**“Load plugin vào module riêng là đã cô lập.”** Không nếu module đó vẫn nằm trong cùng process/address space.

**“Process riêng là sandbox hoàn chỉnh.”** Không. Process vẫn chia sẻ kernel và có thể được cấp quyền/handle quá rộng.

**“Container tương đương VM.”** Không. Container thường chia sẻ kernel host; VM có kernel guest riêng nhưng vẫn phụ thuộc hypervisor và cấu hình.

**“Private network có thể tin mọi service.”** Không. Vẫn cần authentication, authorization và validation.

**“TLS nghĩa là request an toàn.”** Không. TLS bảo vệ transport; dữ liệu vẫn có thể sai, độc hại hoặc không được phép.

**“Timeout nghĩa là operation đã dừng.”** Không. Operation phía native/server có thể tiếp tục cho tới khi cancellation được xử lý.

**“Runtime sandbox tự giới hạn mọi host function.”** Không. Host function có thể cấp capability quá rộng hoặc thiếu validation.

**“Chạy dưới user ít quyền là đủ.”** Không nếu process giữ handle/token/descriptor có quyền cao hoặc được cấp capability khác.

**“Remote service không thể làm crash caller.”** Không trực tiếp ghi vào heap caller, nhưng response parser, native transport library hoặc client binding vẫn có thể gây crash.

## 35. Tình huống tự kiểm tra

**Tình huống A — Native plugin.** Plugin được load vào cùng process VM. Nó ghi sai địa chỉ và làm hỏng heap. Runtime có bảo đảm bảo vệ các object managed khác không? **Không.** Native code cùng process có thể phá hỏng trạng thái process; cần process isolation nếu phải cô lập lỗi.

**Tình huống B — Runtime permission.** Wrapper cấm module đọc file, nhưng native extension gọi trực tiếp OS API. Điều gì quyết định quyền? **Credentials, handle và OS policy của process**, không chỉ wrapper runtime.

**Tình huống C — Process sandbox.** Worker chạy process riêng nhưng cùng user với host và nhận toàn bộ file handle. Mức cô lập đã đủ chưa? **Chưa chắc.** Cần giới hạn identity, handle, filesystem/network policy và resource.

**Tình huống D — Service nội bộ.** Một API chỉ kiểm tra client nằm trong subnet private. Có đủ xác thực không? **Không.** Network location không chứng minh danh tính; cần authentication và authorization.

**Tình huống E — mTLS.** Client certificate hợp lệ gọi method xóa dữ liệu của tenant khác. Vì sao vẫn có thể sai? **mTLS xác thực peer, không tự cấp quyền cho resource; service phải authorize tenant và operation.**

**Tình huống F — Input validation.** Một response từ service nội bộ chứa collection lồng sâu và payload rất lớn. Có nên tin vì service nội bộ không? **Không.** Cần schema, depth, size và resource limit.

**Tình huống G — Timeout.** Caller timeout sau 2 giây nhưng server đã ghi dữ liệu xong ở giây thứ 2,5. Caller retry và ghi lần nữa. Cần cơ chế gì? **Idempotency key/deduplication và deadline/cancellation contract.**

**Tình huống H — WebAssembly.** Module chỉ được import một host function `read_file(path)`, nhưng host cho phép mọi path. Sandbox đã giới hạn quyền đủ chưa? **Không.** Host capability quá rộng; cần giới hạn path/resource theo policy.

**Tình huống I — Resource exhaustion.** Worker không có quyền đọc secret nhưng có thể tạo vô hạn task và allocation. Nó còn có thể gây hại không? **Có.** Availability cần CPU/memory/concurrency/queue quotas.

**Tình huống J — Plugin unload.** Host đã gỡ plugin khỏi registry nhưng callback native vẫn có thể chạy. Có thể unload binary không? **Không.** Cần unregister, drain và quiescence barrier trước khi unload.

**Tình huống K — Container.** Một container chạy root và có quyền truy cập host device cùng capability rộng. Có thể coi nó là sandbox an toàn không? **Không.** Cần xem xét user namespace, capability, mount, device, syscall và kernel attack surface.

**Tình huống L — Error response.** Native dependency trả stack trace chứa path nội bộ và token. Có nên chuyển nguyên văn cho caller? **Không.** Phân loại lỗi, redaction và chỉ trả thông tin phù hợp.

## 36. Ghi nhớ

Runtime có thể bảo vệ các object, type và API mà nó quản lý, nhưng không tự tạo ranh giới bảo mật cho native code chạy trong cùng process. Native module thường chia sẻ address space và quyền process; lỗi memory safety có thể làm sập hoặc chiếm quyền kiểm soát toàn host process. Nếu cần cô lập plugin hoặc parser không tin cậy, cân nhắc process riêng với identity, capability, filesystem/network policy và resource limit phù hợp.

Process, container, VM và WebAssembly sandbox có các phạm vi bảo vệ khác nhau; không cơ chế nào tự động thay thế threat model và cấu hình đúng. Khi gọi dịch vụ ngoài, hãy xác thực peer, authorize từng operation/resource, bảo vệ transport, validate cả request lẫn response, giới hạn secret, quota, queue và thời gian. Timeout không tự dừng công việc phía kia; retry cần idempotency; shutdown cần quiescence. Defense in depth kết hợp runtime checks, OS isolation, protocol security, resource controls, monitoring và cập nhật dependency để giảm tác động khi một lớp bảo vệ thất bại.
