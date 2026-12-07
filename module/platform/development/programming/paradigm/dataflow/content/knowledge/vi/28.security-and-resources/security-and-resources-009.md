# Cô lập mã biến đổi hoặc plugin không đáng tin cậy

## 1. Vì sao dataflow cần cô lập mã mở rộng?

Một hệ thống dataflow thường cho phép bổ sung bước xử lý bằng plugin, script, user-defined function hoặc mã biến đổi do đội khác cung cấp. Những extension này có thể giúp pipeline thích nghi với định dạng mới, quy tắc nghiệp vụ riêng hoặc hệ thống tích hợp đặc thù.

Nhưng khi extension không hoàn toàn đáng tin cậy, nó trở thành một ranh giới bảo mật. Mã đó có thể đọc payload nhạy cảm, truy cập file, mở kết nối mạng, tiêu thụ CPU hoặc memory không giới hạn, tạo thread vô hạn, làm treo worker hoặc cố tình khai thác lỗi của runtime.

Nếu chạy plugin ngay trong process của engine, plugin thường thừa hưởng phần lớn quyền của process đó. Một lỗi hoặc hành vi độc hại có thể ảnh hưởng tới nhiều flow, tenant và dữ liệu đang xử lý cùng lúc.

**Cô lập mã không đáng tin cậy** là thiết kế ranh giới thực thi sao cho extension chỉ nhìn thấy dữ liệu và capability cần thiết, chỉ tiêu thụ lượng tài nguyên được cấp, và không thể tự do tác động tới host hoặc workload khác.

Bài này thuộc chương **Bảo mật và tài nguyên** của module **DATAFLOW_PROGRAMMING**. Ta tập trung vào threat model, ranh giới process/runtime, container và WebAssembly, hợp đồng giao tiếp, giới hạn tài nguyên, bảo vệ dữ liệu và vận hành worker sandbox.

Sau bài học, bạn có thể:

1. Xác định tài sản, ranh giới tin cậy và mối đe dọa khi chạy plugin.
2. Phân biệt interface, classloader, process, container và sandbox runtime.
3. Chọn mô hình cô lập phù hợp với mức độ tin cậy và chi phí vận hành.
4. Áp dụng least privilege và capability-based access.
5. Giới hạn CPU, memory, thời gian, thread, file và network.
6. Thiết kế IPC contract có schema, giới hạn kích thước và kiểm tra output.
7. Xử lý timeout, crash, retry và worker recycle an toàn.
8. Kiểm thử sandbox, quan sát hành vi và quản lý phiên bản plugin.

## 2. Xác định ranh giới tin cậy

Trước khi chọn công nghệ sandbox, hãy xác định ai kiểm soát từng thành phần.

Một pipeline có thể có:
- Engine dataflow do nền tảng vận hành.
- Plugin do đội nội bộ khác phát triển.
- Script hoặc transformation do khách hàng cung cấp.
- Dependency và thư viện bên thứ ba.
- Dữ liệu đầu vào từ nhiều nguồn.
- Sink có quyền ghi dữ liệu nghiệp vụ.

Mã do đội khác cung cấp vẫn có thể không đáng tin cậy nếu nó chạy với quyền rộng, có dependency không được kiểm soát hoặc có thể bị thay đổi sau khi review. Mức tin cậy phải dựa trên nguồn gốc, quy trình build, quyền được cấp và khả năng tác động của mã.

### 2.1. Tài sản cần bảo vệ

| Tài sản | Rủi ro khi plugin vượt quyền |
|---|---|
| Payload và metadata | Đọc, sao chép hoặc làm rò rỉ dữ liệu |
| Credential/token | Truy cập database, broker hoặc API ngoài phạm vi |
| Filesystem | Đọc cấu hình, ghi đè file hoặc làm đầy disk |
| Network | Gọi endpoint nội bộ, gửi dữ liệu ra ngoài |
| CPU và memory | Vòng lặp vô hạn, cấp phát quá mức, OOM |
| Worker và scheduler | Tạo thread, block hoặc làm cạn pool |
| Flow state | Làm sai thứ tự, tạo output giả hoặc phá invariant |
| Tenant khác | Truy cập chéo dữ liệu hoặc gây noisy-neighbor |
| Host/runtime | Khai thác lỗ hổng thư viện, native code hoặc sandbox escape |

### 2.2. Mô hình đe dọa

Hãy giả định plugin có thể:
- Cố ý xử lý đầu vào đặc biệt để khai thác parser.
- Truy cập mọi API mà runtime vô tình để lộ.
- Gọi mạng tới địa chỉ không mong muốn.
- Đọc biến môi trường hoặc file cấu hình.
- Chạy lâu hơn timeout hoặc không phản hồi.
- Tạo nhiều thread, task, file hoặc kết nối.
- Trả output sai schema hoặc có kích thước rất lớn.
- Ném exception, làm process crash hoặc liên tục restart.
- Thực hiện hành vi khác nhau theo tenant, thời gian hoặc dữ liệu.

Threat model này giúp xác định ranh giới cần kiểm soát. Nếu plugin được chạy bởi người dùng bên ngoài, hãy coi nó là mã đối kháng. Review code và chữ ký artifact giúp quản lý nguồn gốc nhưng không thay thế cô lập runtime.

## 3. Các mức cô lập và giới hạn của chúng

Không phải cơ chế nào được gọi là plugin isolation cũng là security boundary.

| Cơ chế | Cô lập được gì? | Giới hạn chính |
|---|---|---|
| Interface/API contract | Cấu trúc đầu vào và đầu ra | Không hạn chế quyền process |
| Package/module boundary | Tổ chức và đóng gói mã | Không ngăn mã gọi API mà process có quyền |
| ClassLoader riêng | Namespace và vòng đời class | Không phải sandbox bảo mật |
| JVM process riêng | Heap, thread và crash boundary | Vẫn chia sẻ OS user, filesystem và network nếu không khóa quyền |
| Container | Namespace và resource controls của OS | Thường vẫn chia sẻ kernel host |
| WebAssembly runtime | Memory và capability import theo runtime | Phụ thuộc host functions, runtime và cấu hình |
| VM/microVM hoặc sandbox runtime chuyên dụng | Ranh giới kernel/guest mạnh hơn tùy triển khai | Chi phí khởi động và vận hành cao hơn |

### 3.1. Interface không phải ranh giới bảo mật

Interface Java mô tả phương thức mà host gọi. Plugin vẫn có thể gọi các API hệ thống, reflection, filesystem, network hoặc thư viện khác nếu chạy cùng process và các API đó khả dụng.

Dùng interface để giữ API nhỏ và ổn định là tốt, nhưng không được xem đó là biện pháp ngăn plugin truy cập tài nguyên host.

### 3.2. ClassLoader không phải sandbox

ClassLoader riêng hữu ích để:
- Tránh xung đột phiên bản dependency.
- Nạp và unload plugin theo vòng đời.
- Tách namespace class.
- Quản lý dependency của extension.

Nó không tách heap, process identity, quyền filesystem hoặc quyền network. Plugin có thể gọi API Java công khai mà host process có quyền. Không dùng ClassLoader, module layer hoặc lọc tên class làm ranh giới chống mã độc.

### 3.3. Không dựa vào bytecode denylist

Quét bytecode để từ chối một số class hoặc method có thể phát hiện lỗi cấu hình và API không được khuyến nghị. Tuy nhiên, denylist dễ bỏ sót đường gọi gián tiếp, reflection, dependency mới hoặc native code. Đây là lớp kiểm tra bổ sung, không phải sandbox.

Cũng không nên coi Java SecurityManager là giải pháp sandbox cho triển khai JVM hiện đại. Cơ chế này không còn là ranh giới bảo mật khả dụng trong các JDK mới; hãy dựa vào process và OS isolation được hỗ trợ.

## 4. Kiến trúc khuyến nghị: chạy plugin ngoài process

Với plugin không đáng tin cậy, kiến trúc thường dễ kiểm soát hơn khi engine gửi request qua IPC tới worker sandbox riêng. Worker chỉ nhận payload và context đã được cho phép; nó không nhận object nội bộ, connection pool hay credential của engine.

```mermaid
flowchart LR
    S["Source"] --> V["Validate input"]
    V --> E["Dataflow engine"]
    E --> G["Sandbox gateway"]
    G --> Q["Bounded worker queue"]
    Q --> W["Isolated worker"]
    W --> O["Validate output"]
    O --> D["Next dataflow stage"]
    W -.-> M["Metrics and audit"]
    G -.-> P["Policy and quotas"]
```

Các thành phần có trách nhiệm:

- **Dataflow engine:** quản lý topology, queue, checkpoint và trạng thái flow.
- **Sandbox gateway:** xác thực plugin identity/version, kiểm tra request, áp policy và quota.
- **Bounded worker queue:** giới hạn số request chờ; không dùng queue vô hạn.
- **Isolated worker:** chạy plugin với OS identity, filesystem, network và resource limit riêng.
- **Output validator:** xác minh schema, kích thước và semantics trước khi đưa output trở lại graph.
- **Policy/metrics:** quản lý quyền, ghi audit và theo dõi resource usage.

### 4.1. Tách control plane và data plane

Control plane quản lý plugin đã được phê duyệt, version, policy, resource profile và trạng thái worker. Data plane truyền request/response và thực thi transformation.

Không để plugin tự thay đổi policy, tự cấp quyền hoặc tự tải một binary khác vào worker đang chạy. Việc cài đặt và nâng version phải đi qua quy trình quản lý artifact riêng.

### 4.2. Cô lập theo mức rủi ro

- Plugin nội bộ đã review, quyền hạn hẹp: có thể dùng worker process riêng với OS user và quota.
- Plugin do nhiều đội cung cấp: dùng process/container riêng, network policy và filesystem hạn chế.
- Plugin do khách hàng hoặc bên ngoài cung cấp: cân nhắc sandbox runtime mạnh hơn, microVM hoặc dịch vụ thực thi chuyên dụng, cùng kiểm soát egress và quota chặt.
- Plugin có native code: coi rủi ro cao hơn vì có thể bỏ qua các giới hạn ở mức ngôn ngữ.

Không có một mức cô lập phù hợp cho mọi môi trường. Chọn theo khả năng đối kháng, độ nhạy dữ liệu, mức chia sẻ host và hậu quả khi sandbox bị phá vỡ.

## 5. Process isolation: ranh giới tối thiểu cần thiết

Process riêng tạo boundary rõ hơn so với plugin chạy trong cùng JVM. Mỗi worker có thể có:
- OS user riêng, không phải root hoặc administrator.
- Working directory riêng, chỉ ghi trong thư mục tạm được cấp.
- Filesystem view giới hạn.
- Environment variables đã lọc.
- Network namespace hoặc egress policy.
- CPU, memory, process/thread và file descriptor limits.
- Timeout và cơ chế kill/restart từ supervisor.

Nếu worker crash hoặc bị kill do vượt quota, engine vẫn có thể tiếp tục xử lý các flow khác.

### 5.1. Process riêng nhưng cùng quyền vẫn chưa đủ

Nếu tất cả worker chạy cùng OS user với engine, plugin có thể đọc file mà user đó đọc được. Nếu worker được mount thư mục host hoặc socket quản trị, process boundary không ngăn truy cập đó.

Hãy dùng identity riêng và chỉ cấp các đường dẫn, device, socket và capability thật sự cần thiết. Không mount Docker/container runtime socket vào worker plugin.

### 5.2. Supervisor quản lý vòng đời worker

Supervisor chịu trách nhiệm:
- Khởi tạo worker từ artifact đã xác minh.
- Cấp request ID và giới hạn thời gian.
- Theo dõi CPU, memory, process và heartbeat.
- Ngắt worker khi timeout hoặc vi phạm policy.
- Thu hồi temp files và IPC resources.
- Restart theo circuit breaker và retry budget.
- Đánh dấu worker/plugin unhealthy sau lỗi lặp lại.

Worker không được tự quyết định kéo dài deadline hoặc tự tạo worker con ngoài quota.

## 6. Container, microVM và WebAssembly

### 6.1. Container

Container có thể cung cấp các lớp kiểm soát hữu ích:
- Namespace để tách process, network, mount và một số tài nguyên.
- Cgroups để giới hạn CPU, memory và số process.
- Linux capabilities để bỏ các quyền kernel không cần thiết.
- Seccomp để giới hạn syscall.
- Read-only root filesystem và mount tối thiểu.
- User namespace hoặc tài khoản người dùng không có quyền quản trị.
- Network policy để kiểm soát egress.

Container không tự động là một ranh giới tuyệt đối. Container thông thường vẫn chia sẻ kernel host; cấu hình privileged, mount host path, capability dư thừa hoặc runtime socket có thể làm mất ý nghĩa cô lập.

Một cấu hình worker nên bắt đầu từ quyền tối thiểu: tài khoản không có quyền quản trị, bỏ capability không cần, cấm nâng quyền, filesystem chỉ đọc, scratch directory riêng, giới hạn CPU/memory/PID và network deny-by-default. Cấu hình thực tế phải được xác minh trên runtime và hệ điều hành đang triển khai.

### 6.2. MicroVM và sandbox runtime chuyên dụng

MicroVM hoặc sandbox runtime chuyên dụng tạo ranh giới mạnh hơn trong một số threat model bằng cách thêm lớp cô lập kernel/guest hoặc syscall mediation. Chúng phù hợp khi chạy mã từ tenant không tin cậy hoặc khi hậu quả của sandbox escape cao.

Đổi lại, cần cân nhắc thời gian khởi động, memory overhead, image management, patching, orchestration và mật độ worker. Có thể dùng pool đã khởi động sẵn, nhưng phải tránh chia sẻ trạng thái hoặc quyền giữa các tenant.

### 6.3. WebAssembly

WebAssembly (Wasm) có mô hình module chạy trong runtime với linear memory riêng. Module chỉ truy cập host capability được runtime import và cấp. Với WASI hoặc host API giới hạn, có thể cung cấp một tập thao tác như đọc input, ghi output hoặc truy cập một thư mục được cấp.

Ưu điểm:
- ABI và artifact tương đối nhỏ gọn.
- Memory của module được giới hạn theo runtime.
- Không mặc định có quyền filesystem/network tùy ý như native process.
- Có thể giới hạn instruction/fuel hoặc thời gian thực thi nếu runtime hỗ trợ.
- Hỗ trợ nhiều ngôn ngữ biên dịch sang Wasm.

Nhưng Wasm không tự bảo vệ khỏi host function nguy hiểm. Nếu host import một hàm đọc file tùy ý, gọi URL tùy ý hoặc trả credential, module vẫn có thể lạm dụng quyền đó. Cần giới hạn import, memory, table, stack, fuel, thời gian và quyền truy cập theo từng invocation.

### 6.4. Chọn runtime theo threat model

| Trường hợp | Lựa chọn có thể cân nhắc |
|---|---|
| Code nội bộ đã review, không có dữ liệu nhạy cảm | Process riêng với quyền và quota hẹp |
| Plugin nhiều đội, dependency độc lập | Container/process riêng và policy network/filesystem |
| Transformation do khách hàng gửi | Wasm runtime hạn chế capability hoặc microVM |
| Plugin chứa native code hoặc cần OS API rộng | VM/microVM hoặc sandbox chuyên dụng, đánh giá bảo mật riêng |
| Transformation thuần dữ liệu, ABI nhỏ | Wasm hoặc worker process với IPC schema cố định |

Đây là hướng chọn kiến trúc, không phải chứng nhận rằng một công nghệ mặc định an toàn. Cần đánh giá runtime version, cấu hình host, lỗ hổng đã biết và quy trình cập nhật.

## 7. Least privilege và capability-based access

Nguyên tắc least privilege yêu cầu plugin chỉ có đúng quyền cần để thực hiện transformation. Cách hiệu quả là không trao cho plugin quyền truy cập trực tiếp vào các hệ thống; host giữ quyền đó và cung cấp capability hẹp khi thật sự cần.

Ví dụ, plugin cần tra cứu mã quốc gia có thể nhận một API tra cứu chỉ đọc với giới hạn request. Nó không cần database password, quyền truy cập toàn database hoặc quyền mở socket tùy ý.

### 7.1. Capability hẹp

Một capability nên xác định:
- Hành động được phép.
- Resource hoặc dataset được phép truy cập.
- Phạm vi tenant.
- Giới hạn số lần gọi hoặc tốc độ.
- Thời hạn hiệu lực.
- Điều kiện audit.

Không đưa một object host có nhiều method hoặc credential tổng quát vào plugin. Mỗi capability là một quyền cụ thể và có thể thu hồi.

### 7.2. Không truyền secret của host

Không đặt credential nền tảng vào:
- Environment variables của plugin.
- System properties hoặc JVM arguments.
- File cấu hình được mount.
- FlowFile attributes.
- Request context không giới hạn.
- Log, exception hoặc provenance.

Nếu plugin cần gọi một dịch vụ, host có thể cung cấp một broker/proxy thực hiện thao tác được cho phép. Broker xác thực request, kiểm tra tenant và resource, rồi dùng credential của chính nó ở phía server. Plugin chỉ nhận kết quả cần thiết.

### 7.3. Quyền truy cập dữ liệu

Chỉ gửi field cần cho transformation. Nếu plugin chỉ cần country code và amount, không gửi toàn bộ customer profile, token, địa chỉ hoặc lịch sử giao dịch.

Áp dụng data minimization, masking hoặc tokenization trước khi gửi payload vào sandbox. Output cũng phải qua policy kiểm tra phân loại dữ liệu trước khi chuyển sang stage tiếp theo.

## 8. Giới hạn tài nguyên và chống cạn kiệt

Mã không đáng tin cậy có thể tiêu thụ tài nguyên quá mức dù không truy cập được dữ liệu nhạy cảm. Vì vậy, sandbox phải có quota hữu hạn.

| Tài nguyên | Giới hạn cần cân nhắc | Hành vi khi vượt |
|---|---|---|
| CPU | CPU quota hoặc execution fuel | Throttle hoặc terminate |
| Memory | Memory limit/linear memory limit | Trap hoặc kill worker |
| Wall-clock time | Deadline cho mỗi invocation | Cancel và terminate |
| Threads/processes | PID/thread limit | Từ chối tạo thêm |
| File descriptors | Giới hạn open files | Lỗi có kiểm soát |
| Temporary storage | Scratch quota | Reject hoặc terminate |
| Request size | Max input bytes/records | Reject trước khi chạy |
| Response size | Max output bytes/records | Ngắt response và đánh dấu failure |
| Network | Egress allowlist, rate và byte quota | Block hoặc throttle |
| Concurrency | Max active invocation | Queue bounded hoặc reject |

### 8.1. Giới hạn theo nhiều tầng

Có thể đặt quota:
- Per invocation để một request không chiếm quá nhiều tài nguyên.
- Per worker để process không tăng vô hạn.
- Per plugin version để một plugin lỗi không ảnh hưởng toàn hệ thống.
- Per tenant để ngăn noisy-neighbor.
- Toàn cluster để bảo vệ capacity tổng.

Quota per invocation không thay thế quota per tenant. Một tenant có thể gửi hàng nghìn invocation hợp lệ cùng lúc và vẫn làm cạn worker pool.

### 8.2. Bounded queue và admission control

Sandbox gateway cần giới hạn số request đang chờ và số request đang chạy. Khi hết capacity, gateway phải:
- Tạo backpressure về upstream nếu source hỗ trợ.
- Từ chối có kiểm soát để upstream retry theo policy.
- Chuyển dữ liệu sang durable queue nếu semantics yêu cầu.
- Phát metric và cảnh báo khi admission bị từ chối.

Không dùng queue vô hạn trước worker sandbox. Queue không giới hạn chỉ chuyển resource exhaustion thành latency và memory growth.

### 8.3. Fairness

Nếu nhiều plugin hoặc tenant dùng chung worker pool, dùng quota và scheduling công bằng. Một plugin không được chiếm toàn bộ worker chỉ vì gửi request liên tục. Có thể giới hạn concurrent invocation theo plugin/tenant, dùng queue riêng hoặc weighted scheduling.

## 9. Filesystem và network containment

### 9.1. Filesystem

Mặc định plugin không cần truy cập filesystem host. Nếu cần file tạm hoặc tài nguyên đầu vào, chỉ cấp:
- Một scratch directory riêng cho invocation hoặc worker.
- Dung lượng tối đa và thời gian lưu.
- Quyền ghi trong thư mục đó; các đường dẫn khác chỉ đọc nếu thật sự cần.
- Một tập file đầu vào đã được host kiểm tra và cấp rõ ràng.

Không mount thư mục home, thư mục cấu hình, thư mục chứa credential, socket quản trị hoặc toàn bộ workspace vào sandbox. Không dựa vào kiểm tra chuỗi path đơn giản để chống path traversal; cần canonicalize path, kiểm soát symlink và giữ filesystem root trong sandbox.

Dọn scratch directory khi invocation kết thúc hoặc worker bị recycle. Dọn dẹp phải xử lý cả file ẩn, symlink và process con còn sống trong phạm vi worker.

### 9.2. Network egress

Mặc định deny outbound network nếu transformation không cần gọi dịch vụ ngoài. Nếu cần, chỉ cho phép qua egress proxy hoặc broker với:
- Hostname và port allowlist.
- Giao thức và method được phép.
- Giới hạn request/response bytes và rate.
- TLS verification.
- Kiểm tra lại đích sau DNS resolution và mỗi redirect.
- Chặn loopback, link-local, private/internal range và metadata endpoint nếu không được cấp rõ.

Kiểm tra hostname ở lớp ứng dụng nhưng để worker tự mở socket tùy ý vẫn có thể bị lách qua DNS rebinding, redirect hoặc địa chỉ IP thay thế. Enforcement nên nằm ở network namespace, firewall hoặc egress proxy có policy.

Không cho plugin tự chọn URL database, broker hoặc control plane. Nếu plugin cần truy cập dữ liệu, host nên cung cấp capability cụ thể thay vì quyền network tổng quát.

### 9.3. Không để plugin tự tạo đường vòng

Một sandbox không có egress nhưng lại có quyền ghi file vào thư mục được host theo dõi, hoặc gửi dữ liệu qua log, metric label hay error message, vẫn có thể tạo kênh rò rỉ. Xem xét mọi output channel: stdout/stderr, file, IPC, metrics, tracing và crash dump.

## 10. IPC contract giữa engine và plugin

Khi plugin chạy ngoài process, engine và worker cần một giao thức rõ ràng. Giao thức này là ranh giới dữ liệu và quyền giữa hai phía.

Một request nên mang:
- Request ID duy nhất.
- Plugin ID và version đã được pin.
- Tenant/context đã được host xác thực.
- Schema version.
- Payload đã được giới hạn kích thước.
- Chỉ các attribute được phép.
- Deadline hoặc budget thực thi.
- Correlation ID để trace.

Response nên có:
- Request ID để ghép đúng request.
- Schema version.
- Payload và metadata output.
- Trạng thái success/failure theo enum cố định.
- Error code đã chuẩn hóa.
- Usage summary nếu worker hỗ trợ báo cáo resource.

### 10.1. Chọn serialization có schema

Dùng giao thức có schema như Protocol Buffers, Avro hoặc JSON với schema validation. Chọn theo yêu cầu tương thích, kích thước, tốc độ và khả năng kiểm soát.

Không dùng Java native serialization để nhận object tùy ý từ plugin. Việc deserialize object không đáng tin cậy có thể kích hoạt gadget chain trong dependency và tạo đường thực thi mã ngoài ý muốn.

### 10.2. Giới hạn frame và payload

Trước khi parse message:
- Giới hạn kích thước frame.
- Giới hạn số field, độ sâu lồng nhau và số phần tử.
- Giới hạn string length và binary length.
- Từ chối schema version không hỗ trợ.
- Có deadline đọc/ghi và giới hạn số request in-flight.
- Xử lý message bị cắt, malformed hoặc gửi liên tục.

Đừng chỉ kiểm tra kích thước sau khi đã đọc toàn bộ payload vào memory. IPC layer cần kiểm tra frame length trước khi cấp phát buffer lớn.

### 10.3. Xác thực peer và bảo vệ transport

Nếu dùng Unix domain socket, đặt socket trong thư mục có quyền truy cập hạn chế và xác thực OS identity. Nếu dùng TCP, dùng mTLS hoặc cơ chế xác thực tương đương, giới hạn network path và kiểm tra identity của worker.

Không để worker bất kỳ kết nối được vào gateway chỉ vì biết port. Mỗi request phải được liên kết với plugin identity, version, tenant và policy đã được xác thực ở host.

## 11. Kiểm tra output như dữ liệu không đáng tin cậy

Plugin có thể trả payload sai, metadata độc hại hoặc output có kích thước lớn. Không chuyển response trực tiếp sang sink.

Output validator cần:
- Xác minh request ID và plugin version khớp invocation đang chờ.
- Kiểm tra schema và kiểu dữ liệu.
- Giới hạn payload bytes, record count và attribute count.
- Allowlist attribute name và giới hạn độ dài value.
- Kiểm tra routing key và destination theo policy.
- Từ chối path, URL, command hoặc header tùy ý nếu contract không cho phép.
- Kiểm tra classification và quy tắc dữ liệu nhạy cảm.
- Kiểm tra invariant nghiệp vụ cần thiết trước khi commit.

Nếu plugin chỉ được phép biến đổi payload, không cho nó tự quyết định processor tiếp theo, topic tùy ý, database table hoặc filesystem path. Host giữ quyền định tuyến và thực hiện side effect.

### 11.1. Không tin error message

Error message từ plugin có thể chứa payload, token, stack trace hoặc dữ liệu cá nhân. Chuẩn hóa error code, giới hạn độ dài và redaction trước khi ghi log hoặc gửi về caller.

### 11.2. Không tin metric label

Plugin không được tự tạo metric label tùy ý bằng record ID, customer ID hoặc chuỗi không giới hạn. Gateway chỉ export label đã allowlist như plugin ID/version, stage và outcome; cần kiểm soát cardinality.

### 11.3. Kiểm tra output trước khi ghi checkpoint

Nếu output validator thất bại, không commit trạng thái như thể transformation thành công. Chuyển record sang error route hoặc dead-letter theo policy, giữ request ID và nguyên nhân đã làm sạch để điều tra.

## 12. Ví dụ hợp đồng worker trong Java

Ví dụ sau minh họa API host dùng để gửi request tới sandbox worker. Interface này là contract IPC ở phía host; nó không phải cơ chế cô lập. Việc thực thi plugin vẫn diễn ra trong process/runtime riêng với policy OS đã cấu hình.

```java
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.CompletionStage;

record TransformRequest(
    String requestId,
    String pluginId,
    String pluginVersion,
    int schemaVersion,
    Map<String, String> attributes,
    byte[] payload
) {}

record TransformResult(
    String requestId,
    int schemaVersion,
    Map<String, String> attributes,
    byte[] payload,
    String outcome,
    String errorCode
) {}

interface SandboxClient {
    CompletionStage<TransformResult> transform(
        String workerId,
        TransformRequest request,
        Duration deadline
    );

    void terminateInvocation(String workerId, String requestId);
}

final class TransformGateway {
    private static final int MAX_INPUT_BYTES = 1_048_576;
    private static final int MAX_OUTPUT_BYTES = 1_048_576;

    private final SandboxClient client;

    TransformGateway(SandboxClient client) {
        this.client = client;
    }

    CompletionStage<TransformResult> invoke(
        String workerId,
        TransformRequest request,
        Duration deadline
    ) {
        validateRequest(request);

        return client.transform(workerId, request, deadline)
            .thenApply(result -> validateResult(request, result));
    }

    private void validateRequest(TransformRequest request) {
        if (request == null || request.payload() == null || request.attributes() == null) {
            throw new IllegalArgumentException("Incomplete request");
        }
        if (request.payload().length > MAX_INPUT_BYTES) {
            throw new IllegalArgumentException("Input too large");
        }
        if (request.attributes().size() > 32) {
            throw new IllegalArgumentException("Too many attributes");
        }
        if (request.requestId() == null || request.requestId().isBlank()) {
            throw new IllegalArgumentException("Missing request ID");
        }
    }

    private TransformResult validateResult(
        TransformRequest request,
        TransformResult result
    ) {
        if (result == null || result.payload() == null || result.attributes() == null) {
            throw new SecurityException("Incomplete worker response");
        }
        if (!request.requestId().equals(result.requestId())) {
            throw new SecurityException("Response correlation mismatch");
        }
        if (result.payload().length > MAX_OUTPUT_BYTES) {
            throw new SecurityException("Output too large");
        }
        if (result.schemaVersion() != request.schemaVersion()) {
            throw new SecurityException("Unsupported output schema");
        }
        if (!"SUCCESS".equals(result.outcome())) {
            throw new IllegalStateException("Worker transformation failed");
        }
        return result;
    }
}
```

Đây là ví dụ contract tối giản, chưa thay thế schema validator, allowlist attribute, xác thực peer hoặc supervisor. Trong triển khai thực tế, cần xử lý cả response malformed, worker crash, deadline và cancellation.

Deadline phải được enforce ở supervisor/runtime. Chỉ timeout một CompletableFuture ở host không bảo đảm process plugin đã dừng. Khi hết hạn, supervisor phải hủy invocation và terminate worker nếu cần, sau đó xác nhận tài nguyên đã được thu hồi.

## 13. Timeout, crash, retry và worker lifecycle

Plugin không đáng tin cậy có thể treo, crash hoặc trả lời không đúng deadline. Engine cần quản lý các tình huống đó như failure của một stage độc lập.

### 13.1. Deadline end-to-end

Deadline nên được truyền từ flow context đến gateway và worker. Mỗi stage không được tự đặt timeout dài hơn deadline còn lại.

Tách các mốc:
- Queue wait trước khi worker nhận request.
- Startup hoặc warm-up của worker.
- Execution time của plugin.
- IPC read/write time.
- Output validation time.

Nếu queue wait đã tiêu thụ hết deadline, không nên khởi chạy plugin chỉ để nó tiếp tục làm việc sau khi caller đã hết hạn. Có thể từ chối sớm hoặc trả trạng thái timeout theo contract.

### 13.2. Cancel không đồng nghĩa terminate

Hủy future hoặc gửi interrupt chỉ là tín hiệu hợp tác. Plugin có thể bỏ qua interrupt, block trong native call hoặc không trả lời IPC.

Supervisor phải có hard deadline và khả năng terminate toàn bộ process group/cgroup hoặc sandbox instance liên quan. Sau khi terminate, xác minh worker và process con đã dừng, file/IPC handle đã được thu hồi và request không còn giữ slot concurrency.

### 13.3. Retry và idempotency

Retry chỉ phù hợp khi lỗi có thể phục hồi và semantics cho phép chạy lại. Trước khi retry, xác định:
- Plugin đã thực hiện side effect bên ngoài chưa?
- Worker đã trả response nhưng gateway mất kết nối chưa?
- Sink đã commit output chưa?
- Request ID và idempotency key có được giữ ổn định?
- Retry budget và backoff có giới hạn?

Tốt nhất transformation sandbox là hàm thuần: cùng input và version cho output tương đương, không tự ghi database hoặc gọi side effect. Host thực hiện side effect sau khi output đã được xác thực và dùng idempotency key tại sink.

Nếu plugin cần side effect, đưa thao tác qua host broker có idempotency và audit. Không retry mù một request có thể đã thực hiện side effect.

### 13.4. Worker pool và rò rỉ trạng thái

Pool worker giảm chi phí startup nhưng tạo nguy cơ plugin giữ state giữa các invocation. Plugin có thể lưu dữ liệu trong static field, cache, file tạm, thread local hoặc background thread.

Các lựa chọn:
- Một process cho mỗi invocation: cô lập state tốt hơn nhưng startup overhead cao.
- Một process cho mỗi plugin version: tiết kiệm tài nguyên hơn nhưng phải ngăn state leak giữa tenant.
- Pool riêng theo plugin và tenant: cân bằng hiệu năng và isolation, đổi lại nhiều worker hơn.
- Recycle sau số request hoặc thời gian nhất định: giảm tích tụ state và memory leak.

Nếu dùng worker pool, không chia sẻ worker giữa tenant không cùng trust boundary. Xóa context sau mỗi request, giới hạn số invocation trên worker và recycle khi có dấu hiệu bất thường.

### 13.5. Circuit breaker và poison request

Nếu một plugin liên tục timeout hoặc crash, tạm ngừng dispatch và đánh dấu version unhealthy. Không restart vô hạn tạo restart storm.

Nếu một input cụ thể luôn làm plugin crash, định danh nó bằng request ID và payload hash đã bảo vệ, đưa vào quarantine/dead-letter và yêu cầu xử lý riêng. Không lặp lại vô hạn cùng một poison record.

## 14. Quản lý plugin và chuỗi cung ứng phần mềm

Cô lập runtime giảm tác động khi plugin có hành vi xấu, nhưng không thay thế kiểm soát nguồn gốc artifact.

Một quy trình quản lý plugin nên có:
- Plugin ID và version bất biến.
- Artifact checksum và chữ ký nếu phù hợp.
- Nguồn build, dependency lock và provenance.
- Quét dependency và lỗ hổng trước khi publish.
- Review quyền và capability được yêu cầu.
- Test trong sandbox trước khi promote.
- Pin version trong flow definition hoặc deployment config.
- Quy trình revoke/disable nhanh khi phát hiện sự cố.
- Kế hoạch rollback sang version đã xác minh.

Không tự động tải plugin mới nhất mỗi lần worker khởi động. Nếu artifact bị thay thế nhưng version không đổi, khả năng tái tạo sự cố và audit sẽ mất.

### 14.1. Dependency và native library

Plugin có thể mang dependency dễ bị khai thác hoặc native library có quyền truy cập bộ nhớ process. Khóa dependency version, tạo SBOM nếu quy trình hỗ trợ và cập nhật runtime theo lịch bảo mật.

Đối với native code, process/container boundary đặc biệt quan trọng vì kiểm soát ở mức language runtime có thể không còn hiệu lực.

### 14.2. Phê duyệt quyền trước khi chạy

Mỗi plugin version nên khai báo capability cần dùng, ví dụ:
- Chỉ nhận payload và trả output.
- Đọc một dataset đã được host cấp.
- Gọi một API qua broker cụ thể.
- Ghi vào một vùng output riêng đã được cấp.

Policy engine đối chiếu capability khai báo với quyền được duyệt. Nếu plugin yêu cầu thêm quyền ở version mới, phải review lại trước khi triển khai.

## 15. Logging, metrics và audit

Cần quan sát sandbox đủ để điều tra sự cố mà không biến telemetry thành kênh rò rỉ dữ liệu.

Metrics nên gồm:
- Invocation count theo outcome.
- Execution duration histogram.
- Queue wait và worker startup duration.
- CPU time và peak memory.
- Timeout, crash, trap và forced termination count.
- Input/output bytes.
- Active worker và queue depth.
- Retry, reject và quarantine count.
- Worker recycle và unhealthy duration.

Audit event nên ghi:
- Plugin ID/version và artifact digest.
- Tenant hoặc security principal đã được host xác thực.
- Request ID và correlation ID.
- Capability/policy được áp dụng.
- Thời điểm bắt đầu/kết thúc và outcome.
- Lý do terminate hoặc reject.
- Worker identity và sandbox profile.

Không ghi raw payload, secret, toàn bộ environment hoặc stack trace chứa dữ liệu nhạy cảm vào log mặc định. Dùng redaction, retention và access control. Giới hạn cardinality của metric label; định danh invocation chi tiết nên nằm trong trace/log có quyền truy cập phù hợp.

### 15.1. Alert có ý nghĩa vận hành

Tạo alert cho:
- Timeout/crash rate vượt ngưỡng.
- Forced termination tăng đột biến.
- CPU hoặc memory quota thường xuyên bị chạm.
- Queue wait hoặc oldest request age tăng.
- Rejection/admission failure kéo dài.
- Một plugin version gây lỗi trên nhiều tenant.
- Worker pool không còn capacity dự phòng.

Alert nên gắn plugin version và worker pool để người vận hành có thể disable hoặc rollback đúng thành phần.

## 16. Kiểm thử sandbox và ranh giới bảo mật

Sandbox phải được kiểm thử như một thành phần bảo mật độc lập. Unit test của transformation chỉ xác minh logic; nó không chứng minh process, container hoặc runtime đã chặn quyền ngoài phạm vi.

### 16.1. Kiểm thử quyền filesystem

Trong môi trường test cô lập, xác minh:
- Plugin đọc được đúng input đã cấp.
- Plugin chỉ ghi được scratch directory.
- Plugin không đọc được file cấu hình, credential hoặc thư mục host.
- Path traversal và symlink không thoát khỏi root được cấp.
- File tạm được dọn sau success, failure, timeout và worker crash.
- Quota disk được áp dụng khi plugin ghi liên tục.

### 16.2. Kiểm thử network

Xác minh:
- Egress bị chặn khi plugin không có capability network.
- Chỉ hostname/port được allowlist mới được truy cập.
- Loopback, link-local, private/internal và metadata endpoint bị chặn theo policy.
- Redirect và DNS resolution không vượt allowlist.
- Rate limit và byte quota được thực thi.
- Plugin không thể truy cập control plane hoặc worker khác.

### 16.3. Kiểm thử resource exhaustion

Dùng plugin test có hành vi cố ý:
- Vòng lặp CPU kéo dài.
- Cấp phát memory liên tục.
- Tạo thread/process.
- Mở file descriptor liên tục.
- Ghi file cho đến khi chạm quota.
- Không trả response.
- Gửi output quá lớn.

Xác minh supervisor terminate đúng worker, tài nguyên được thu hồi, queue không tăng vô hạn và các flow/tenant khác vẫn hoạt động.

### 16.4. Kiểm thử IPC và output validation

Fuzz hoặc tạo request/response:
- Sai schema version.
- Frame bị cắt hoặc khai báo length bất thường.
- Payload lồng nhau quá sâu.
- Attribute trùng hoặc ngoài allowlist.
- Request ID không khớp.
- Output bytes vượt giới hạn.
- Error message quá dài hoặc chứa secret.
- Worker gửi nhiều response cho một request.

Gateway phải reject có kiểm soát, không crash engine và không commit output không hợp lệ.

### 16.5. Kiểm thử tenant isolation

Chạy hai tenant với plugin hoặc request riêng. Xác minh:
- Không đọc được payload, file tạm hoặc state của tenant kia.
- Quota của một tenant không làm cạn toàn bộ worker pool.
- Worker recycle không để lại cache hoặc thread local từ tenant trước.
- Log, trace và metric không tiết lộ dữ liệu chéo tenant.
- Plugin bị disable ở một tenant không làm thay đổi policy tenant khác.

### 16.6. Kiểm thử crash và recovery

Kill worker khi request đang chạy, làm gateway mất kết nối hoặc restart sandbox runtime. Xác minh:
- Request đang chạy có outcome rõ ràng.
- Record đã accepted không bị mất âm thầm.
- Retry tuân thủ idempotency.
- Worker mới dùng đúng artifact digest và policy.
- Process con, socket và scratch files cũ được thu hồi.
- Circuit breaker ngăn restart storm.

Không chỉ kiểm tra rằng worker có thể restart. Phải xác minh trạng thái dataflow, checkpoint và side effect sau recovery.

## 17. Bài thực hành: cô lập plugin chuẩn hóa record

### Bối cảnh

Một nền tảng nhận JSON event từ nhiều khách hàng và cho phép khách hàng cung cấp transformation để chuẩn hóa field trước khi đưa vào graph chính. Một plugin lỗi có thể đọc dữ liệu của tenant khác, gọi endpoint nội bộ hoặc tiêu thụ tài nguyên vô hạn.

### Yêu cầu thiết kế

Tạo một worker sandbox có thể:
- Nhận payload JSON đã được host giới hạn kích thước.
- Nhận plugin ID/version và schema version đã xác thực.
- Chỉ đọc các field được cấp.
- Chạy với CPU, memory và deadline hữu hạn.
- Không có network egress mặc định.
- Chỉ trả payload và attributes theo schema.
- Không truy cập trực tiếp database, broker hoặc credential của engine.

### Các bước thực hiện

1. Vẽ graph source → input validator → sandbox gateway → bounded queue → isolated worker → output validator → next stage.
2. Định nghĩa request/response schema và versioning.
3. Tạo OS identity hoặc runtime profile riêng cho worker.
4. Cấu hình filesystem read-only và scratch directory riêng.
5. Cấu hình network deny-by-default; nếu cần API, đi qua broker allowlist.
6. Đặt CPU, memory, PID, file descriptor, payload, output và concurrency quota.
7. Truyền deadline và request ID qua IPC.
8. Xác minh plugin chỉ thấy field cần thiết; loại secret trước khi dispatch.
9. Kiểm tra output schema, attribute allowlist và routing policy.
10. Thử plugin chạy vô hạn, cấp phát memory, đọc path ngoài sandbox và gọi URL không được phép.
11. Thử kill worker giữa invocation rồi quan sát retry, checkpoint và duplicate.
12. Thử hai tenant đồng thời và kiểm tra isolation.
13. Ghi metrics, audit event và alert cho timeout, crash, quota breach và reject.

### Tiêu chí nghiệm thu

- Plugin chạy ngoài process engine hoặc trong sandbox runtime đã được đánh giá.
- Plugin không có credential host hoặc quyền truy cập database/broker trực tiếp.
- Filesystem và network chỉ có capability đã cấp.
- CPU, memory, time, PID, disk, payload và concurrency đều có giới hạn.
- IPC có schema version, frame limit và peer authentication.
- Output được validate trước khi đưa vào graph.
- Timeout dẫn đến terminate worker thật sự, không chỉ timeout future ở host.
- Retry không tạo side effect trùng.
- Một tenant không đọc hoặc làm cạn tài nguyên tenant khác.
- Plugin artifact được pin version, có digest và có thể disable/rollback.
- Metrics và audit không làm rò rỉ payload hoặc secret.

## 18. Checklist trước khi đưa plugin vào production

1. **Trust boundary:** nguồn gốc plugin và mức độ đối kháng đã được xác định?
2. **Execution boundary:** plugin chạy ngoài process engine hoặc trong sandbox đã được đánh giá?
3. **ClassLoader:** có tránh coi classloader hoặc interface là security boundary?
4. **Identity:** worker dùng OS identity riêng, không có quyền quản trị?
5. **Capabilities:** chỉ cấp đúng hành động, resource và tenant cần thiết?
6. **Secrets:** không truyền credential host vào plugin?
7. **Data minimization:** payload chỉ chứa field cần cho transformation?
8. **Filesystem:** root filesystem chỉ đọc, scratch riêng và quota rõ?
9. **Network:** egress deny-by-default, allowlist được enforce ở network layer?
10. **Container:** không privileged, không mount host socket hoặc thư mục nhạy cảm?
11. **Wasm/runtime:** host imports, memory, fuel và thời gian được giới hạn?
12. **Resources:** CPU, memory, PID, file descriptor, disk và concurrency có quota?
13. **Admission:** worker queue bounded và có backpressure/reject policy?
14. **IPC:** schema, frame limit, peer identity và deadline được kiểm tra?
15. **Output:** response được validate trước khi routing hoặc commit?
16. **Timeout:** supervisor có thể terminate process thật sự?
17. **Retry:** retry budget, idempotency và poison record policy rõ?
18. **Worker reuse:** pool không chia sẻ state giữa tenant khác trust boundary?
19. **Supply chain:** artifact digest, version, dependency và quyền đã được review?
20. **Observability:** metrics, audit và alert đủ dùng nhưng không lộ payload/secret?
21. **Isolation test:** filesystem, network, resource exhaustion và tenant isolation đã được thử?
22. **Recovery:** crash/restart không làm mất dữ liệu accepted hoặc tạo side effect trùng?
23. **Operations:** có quy trình disable, revoke và rollback plugin version?

Cô lập mã biến đổi hoặc plugin không đáng tin cậy là một phần của thiết kế dataflow, vì plugin nằm ngay trên đường đi của dữ liệu và có thể ảnh hưởng tới worker, tenant, checkpoint và sink. Interface hay classloader giúp quản lý cấu trúc mã; ranh giới bảo mật cần được thực thi ở process/runtime và quyền của hệ điều hành. Worker chỉ nên nhận dữ liệu đã được tối thiểu hóa, chạy trong quota hữu hạn, không có credential host và chỉ có capability được duyệt. IPC và output phải được xác thực như dữ liệu không đáng tin cậy. Timeout, retry, worker recycle, audit và kiểm thử sandbox hoàn thiện vòng đời an toàn từ lúc plugin được nạp đến khi nó bị disable hoặc thay version.
