# Plugin cùng tiến trình và thành phần chạy trong tiến trình riêng

Một phần mềm có thể mở rộng bằng cách nạp thêm module vào chính tiến trình đang chạy, hoặc giao công việc cho một thành phần chạy trong tiến trình độc lập. Cả hai cách đều giúp chia hệ thống thành các phần có trách nhiệm riêng, nhưng tạo ra ranh giới thực thi rất khác nhau.

**In-process plugin (plugin cùng tiến trình)** chạy trong không gian địa chỉ và quyền của tiến trình host. Plugin thường được nạp như một thư viện động, nhận các dịch vụ do host cung cấp và có thể gọi qua lại bằng hàm trực tiếp. **Out-of-process component (thành phần chạy trong tiến trình riêng)** có address space, vòng đời và thường cả quyền hệ điều hành riêng; host giao tiếp với nó qua IPC, RPC, socket, pipe, message queue hoặc một giao thức khác.

Lựa chọn này ảnh hưởng tới hiệu năng, độ tin cậy, bảo mật, triển khai, quản lý phiên bản và cách phục hồi khi lỗi. Bài học thuộc chương **Thư viện và phụ thuộc** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Plugin cùng tiến trình và thành phần tiến trình riêng có thể được xây dựng bằng nhiều ngôn ngữ, compiler và runtime khác nhau; điều quan trọng là hợp đồng giao tiếp và quyền sở hữu tài nguyên giữa các thành phần.

## 1. Vì sao cần chia phần mềm thành thành phần?

Một ứng dụng lớn thường cần chức năng được phát triển, cập nhật hoặc vận hành độc lập:
 
- Bộ lọc hoặc bộ chuyển đổi định dạng.
- Module xác thực, mã hóa hoặc phân tích dữ liệu.
- Plugin mở rộng giao diện.
- Engine xử lý công việc nền.
- Thành phần giao tiếp với thiết bị.
- Worker xử lý tác vụ nặng.
- Dịch vụ tìm kiếm, lưu trữ hoặc xử lý ảnh.
- Adapter tích hợp hệ thống bên ngoài.

Đưa tất cả vào một khối duy nhất khiến việc thay đổi, kiểm thử và quản lý phụ thuộc trở nên khó khăn. Chia thành phần tạo ra các ranh giới để xác định:
 
- Thành phần nào cung cấp chức năng.
- Thành phần nào gọi hoặc sử dụng chức năng đó.
- Dữ liệu nào được trao đổi.
- Ai sở hữu tài nguyên.
- Thành phần có thể được thay thế hoặc khởi động lại độc lập không.
- Lỗi của một phần có thể ảnh hưởng tới phần còn lại tới mức nào.

Hai cách triển khai thường gặp là nạp module vào process hiện tại hoặc chạy thành phần như một process/service riêng.

## 2. Plugin không nhất thiết luôn chạy cùng tiến trình

Từ plugin thường mô tả một thành phần mở rộng chức năng của host. Nó không tự xác định plugin phải chạy ở đâu.

Có thể phân biệt:
 
- **In-process plugin:** host nạp module vào cùng tiến trình. Lời gọi thường đi qua function pointer hoặc interface nhị phân trong cùng address space.
- **Out-of-process plugin:** host quản lý plugin như một process riêng và trao đổi qua IPC hoặc RPC.
- **Hybrid plugin:** một phần chạy trong host để tích hợp nhanh, phần xử lý rủi ro hoặc nặng được chuyển sang worker process.

Trong bài học này, hai mô hình chính được so sánh là plugin cùng tiến trình và thành phần chạy trong tiến trình riêng. Từ plugin được dùng theo nghĩa extension module; một thành phần tiến trình riêng cũng có thể được gọi là plugin nếu kiến trúc sản phẩm định nghĩa như vậy.

## 3. In-process plugin hoạt động như thế nào?

Host thường định nghĩa một điểm mở rộng (extension point) và một hợp đồng mà plugin phải triển khai. Khi khởi động hoặc khi người dùng yêu cầu, host tìm module, nạp mã vào process, tìm entry point, kiểm tra phiên bản interface rồi khởi tạo plugin.

Mô hình khái quát:

~~~mermaid
flowchart TD
    H["Host application"] --> L["Module loader"]
    L --> P["Plugin code trong cùng process"]
    H --> A["Host API / service table"]
    P --> A
    P --> D["Shared process memory"]
    H --> D
    P --> R["Đăng ký extension / callback"]
    R --> H
~~~

Host và plugin chia sẻ:
 
- Cùng không gian địa chỉ ảo của process.
- Cùng quyền hệ điều hành của process, trừ khi có cơ chế đặc biệt khác.
- Cùng giới hạn tài nguyên process.
- Cùng trạng thái process như file descriptor table, signal disposition hoặc môi trường runtime ở mức nền tảng có liên quan.
- Khả năng truy cập bộ nhớ qua pointer trực tiếp nếu ABI và ownership cho phép.

Lời gọi plugin có thể gần như lời gọi hàm thông thường sau khi module được nạp. Không cần serialize dữ liệu hoặc gửi request qua IPC cho mỗi lần gọi.

### 3.1. Module loader

Module loader là thành phần của hệ điều hành hoặc runtime có nhiệm vụ nạp thư viện/module động. Nó có thể:
 
1. Mở file module.
2. Đọc metadata và object format.
3. Ánh xạ các section cần thiết vào address space.
4. Giải quyết symbol và relocation.
5. Liên kết dependency.
6. Thiết lập trạng thái khởi tạo theo nền tảng.
7. Trả về handle hoặc địa chỉ entry point cho host.

Tên API và chi tiết loader phụ thuộc hệ điều hành. Host không nên giả định mọi module đều có thể nạp nếu thiếu dependency hoặc không tương thích kiến trúc.

### 3.2. Plugin entry point

Host và plugin cần thống nhất entry point hoặc cơ chế đăng ký. Một interface đơn giản có thể có:
 
- Hàm khởi tạo plugin.
- Hàm trả metadata và phiên bản.
- Hàm đăng ký chức năng.
- Hàm xử lý yêu cầu.
- Hàm dừng hoặc giải phóng tài nguyên.

Ví dụ pseudocode:

~~~c
struct PluginApi {
    unsigned int api_version;
    int (*initialize)(const struct HostApi *host);
    int (*execute)(const unsigned char *input, size_t length);
    void (*shutdown)(void);
};

const struct PluginApi *plugin_get_api(unsigned int host_api_version);
~~~

Đây chỉ là hình minh họa. ABI thực tế phải xác định calling convention, kiểu dữ liệu, ownership, lỗi, thread safety và lifetime. Chỉ có function pointer đúng địa chỉ chưa đủ để bảo đảm hai phía tương thích.

## 4. Out-of-process component hoạt động như thế nào?

Một thành phần chạy trong process riêng có thể được khởi động bởi host, service manager, supervisor hoặc hệ thống điều phối. Host gửi yêu cầu qua một kênh giao tiếp và nhận phản hồi hoặc event.

~~~mermaid
flowchart LR
    H["Host process"] --> C["IPC / RPC channel"]
    C --> W["Worker process"]
    W --> E["Worker runtime / libraries"]
    W --> C
    C --> H
    S["Supervisor"] -. "start / stop / restart" .-> W
~~~

Hai process có:
 
- Address space riêng.
- Bảng handle hoặc file descriptor riêng.
- Heap và runtime state riêng.
- Vòng đời độc lập.
- Có thể chạy với user, group, capability hoặc sandbox khác nhau.
- Có thể được build và triển khai độc lập nếu giao thức tương thích.

Dữ liệu không thể được chia sẻ bằng raw pointer thông thường. Hai phía phải trao đổi qua một cơ chế IPC, dùng shared memory được thiết lập rõ hoặc serialize dữ liệu thành message.

### 4.1. IPC là gì?

**IPC (Inter-process communication)** là nhóm cơ chế cho phép các process trao đổi dữ liệu và đồng bộ với nhau.

Một số lựa chọn:
 
| Cơ chế | Cách hoạt động | Trường hợp thường gặp |
| --- | --- | --- |
| Pipe | Dòng byte một chiều hoặc hai chiều tùy loại | Parent giao dữ liệu cho child process |
| Unix domain socket | Kênh socket cục bộ | Giao tiếp giữa process trên cùng máy |
| TCP socket | Giao tiếp qua network stack | Service cục bộ hoặc từ xa |
| Named pipe | Kênh có tên theo cơ chế OS | Giao tiếp process trên cùng máy |
| Message queue | Trao đổi message theo đơn vị | Worker nhận job hoặc event |
| Shared memory | Hai process cùng map một vùng nhớ | Dữ liệu lớn, cần throughput cao |
| Memory-mapped file | Nhiều process map cùng vùng dữ liệu | Trao đổi hoặc chia sẻ dữ liệu có cấu trúc |
| RPC framework | Gọi thao tác từ xa qua protocol | Service API và worker process |

Mỗi cơ chế có đặc điểm khác nhau về buffering, ordering, backpressure, quyền truy cập, độ bền dữ liệu và cách phát hiện peer đã kết thúc.

### 4.2. IPC không nhất thiết là mạng

Hai process trên cùng máy có thể giao tiếp qua pipe, socket cục bộ hoặc shared memory. RPC có thể chạy trên transport cục bộ hoặc network. Ranh giới process là ranh giới bảo vệ bộ nhớ; nó không đồng nghĩa với ranh giới máy tính.

## 5. So sánh hai mô hình

| Tiêu chí | In-process plugin | Out-of-process component |
| --- | --- | --- |
| Address space | Dùng chung với host | Riêng |
| Gọi chức năng | Function call hoặc callback | IPC/RPC/message |
| Truyền dữ liệu | Pointer hoặc dữ liệu trực tiếp theo ABI | Message, serialization hoặc shared memory |
| Chi phí giao tiếp | Thường thấp | Có chi phí IPC, encode/decode và scheduling |
| Cách ly lỗi | Thấp; crash có thể kéo host chết | Tốt hơn; process có thể crash riêng |
| Cách ly bộ nhớ | Không có ranh giới process | Có ranh giới address space |
| Quyền hệ điều hành | Thường dùng quyền của host | Có thể chạy với identity/quyền riêng |
| Quản lý lifetime | Cần phối hợp chặt trong process | Có process lifecycle và protocol riêng |
| Nâng cấp | Có thể phải restart host hoặc unload an toàn | Có thể restart/upgrade riêng nếu contract tương thích |
| Debugging | Dễ xem call stack chung nhưng khó tách trách nhiệm | Cần trace qua IPC và correlation ID |
| Triển khai | Module và dependency trong cùng môi trường | Có thể có binary, config và service deployment riêng |
| Khả năng đa ngôn ngữ | Cần ABI/FFI tương thích | Có thể khác ngôn ngữ qua protocol |
| Bảo mật | Plugin thường có quyền gần như host | Có thể sandbox và cấp quyền tối thiểu |

Không có mô hình nào luôn tốt hơn. Chọn theo yêu cầu về trust, fault isolation, latency, throughput, khả năng cập nhật và chi phí vận hành.

## 6. Ranh giới bộ nhớ và độ tin cậy

Điểm khác biệt quan trọng nhất là process boundary.

### 6.1. Plugin cùng process

Plugin có thể đọc hoặc ghi vùng nhớ mà host có thể truy cập nếu có pointer và quyền tương ứng. Một bug như ghi vượt buffer, use-after-free hoặc ghi sai con trỏ có thể làm hỏng trạng thái của host.

Plugin cũng có thể:
 
- Ghi đè dữ liệu của thành phần khác.
- Làm hỏng heap allocator.
- Gây deadlock bằng cách giữ lock không đúng.
- Gọi hàm host trong trạng thái không hợp lệ.
- Làm process crash do lỗi native.
- Tiêu thụ quá nhiều CPU hoặc memory của process.

Process boundary không tồn tại giữa host và plugin, nên không thể xem plugin là sandbox chỉ vì nó nằm trong thư viện riêng.

### 6.2. Process riêng

Một process thông thường không thể đọc/ghi tùy ý address space của process khác. Lỗi memory corruption trong worker thường bị giới hạn trong worker đó, trừ khi worker có quyền đặc biệt hoặc khai thác được lỗ hổng ở kernel hay thành phần khác.

Process isolation giúp:
 
- Giảm ảnh hưởng của crash.
- Tách heap và runtime state.
- Giới hạn quyền bằng user/capability/sandbox.
- Có thể giới hạn CPU, memory và số process.
- Khởi động lại worker mà không restart host.

Tuy nhiên, process isolation không tự giải quyết mọi rủi ro. Worker vẫn có thể gửi dữ liệu sai, làm cạn queue, tiêu thụ tài nguyên ngoài hoặc thực hiện side effect qua quyền được cấp.

## 7. Trust boundary và mô hình đe dọa

Trước khi chọn mô hình, cần xác định plugin/component đáng tin cậy tới mức nào.

Một số câu hỏi:
 
- Code do cùng nhóm phát triển hay bên thứ ba cung cấp?
- Có được phép thực thi mã tùy ý không?
- Component có được truy cập file hệ thống hoặc network không?
- Có chứa dữ liệu nhạy cảm trong memory của host không?
- Lỗi trong component có thể làm gián đoạn toàn bộ dịch vụ không?
- Có cần giới hạn tài nguyên theo tenant hoặc plugin không?
- Có cần audit hành động của component không?

Nếu plugin không đáng tin cậy, nạp trực tiếp vào host process thường tạo ranh giới bảo mật quá yếu. Có thể cần worker process với sandbox, container hoặc một môi trường thực thi bị giới hạn.

### 7.1. Least privilege

**Least privilege (đặc quyền tối thiểu)** là nguyên tắc cấp cho component chỉ những quyền cần thiết để thực hiện chức năng.

Ví dụ:
 
- Plugin in-process thường thừa hưởng quyền của host; cần cân nhắc rất kỹ trước khi nạp code bên thứ ba.
- Worker xử lý ảnh có thể chỉ cần đọc một input file và ghi một output directory.
- Thành phần gửi thông báo chỉ cần quyền gọi một endpoint, không cần truy cập database trực tiếp.
- Worker phân tích tài liệu không nên có quyền truy cập toàn bộ thư mục người dùng nếu chỉ cần một file được gửi qua IPC.

Process riêng tạo cơ hội áp dụng identity và policy riêng, nhưng cần cấu hình thực sự. Chạy process riêng dưới cùng user với host và cấp toàn quyền filesystem có thể giảm đáng kể lợi ích cách ly.

### 7.2. Validate dữ liệu ở mọi boundary

Dù giao tiếp trong process hay qua IPC, dữ liệu đến từ component khác cần được kiểm tra:
 
- Kiểu và kích thước.
- Trạng thái object/handle.
- Giá trị enum và flags.
- Encoding.
- Giới hạn buffer.
- Quyền và capability.
- Phiên bản protocol/API.
- Trạng thái request và correlation ID.

Không nên tin dữ liệu chỉ vì nó đến từ plugin đã được nạp hoặc worker do chính host khởi chạy. Lỗi logic, bug và phiên bản không tương thích đều có thể tạo input sai.

## 8. Giao tiếp giữa host và in-process plugin

Vì cùng address space, host và plugin có thể trao đổi trực tiếp qua interface nhị phân. Hợp đồng cần mô tả:
 
- Symbol và entry point.
- ABI/calling convention.
- Cấu trúc dữ liệu và layout.
- Ownership và allocator.
- Error code và exception boundary.
- Callback và thread context.
- Initialization/shutdown.
- Versioning và capability.

### 8.1. Host API

Host thường cung cấp một tập dịch vụ cho plugin:
 
- Logging.
- Cấp phát buffer qua allocator của host.
- Truy cập cấu hình.
- Đăng ký callback.
- Scheduling hoặc task submission.
- Truy cập tài nguyên qua handle đã kiểm soát.
- Gửi event hoặc thông báo tới host.

Thay vì cho plugin tự tìm và gọi các hàm nội bộ không ổn định, host có thể truyền một bảng function pointer hoặc interface object. Bảng API cần có version/size và quy tắc lifetime.

### 8.2. Không chia sẻ cấu trúc nội bộ của host

Nếu plugin phụ thuộc trực tiếp vào layout private của host, một thay đổi implementation có thể phá plugin. Nên cung cấp opaque handle và accessor API:

~~~c
typedef struct HostContext HostContext;

int host_log(HostContext *context, int level,
             const unsigned char *message, size_t length);
~~~

Plugin chỉ dùng contract công khai. Host có thể thay đổi cấu trúc nội bộ mà không làm thay đổi ABI nếu contract được giữ ổn định.

### 8.3. Không để exception tùy tiện vượt qua ranh giới

Nếu plugin và host dùng runtime hoặc compiler khác nhau, exception mechanism có thể không tương thích. Một interface bền vững thường chuyển lỗi thành status code hoặc error object theo contract chung, đồng thời bắt exception tại phía tạo ra nó.

### 8.4. Thread safety

Host cần nói rõ:
 
- Có thể gọi plugin đồng thời từ nhiều thread không?
- Plugin có được tạo thread riêng không?
- Callback được gọi trên thread nào?
- Host API có thread-safe không?
- Plugin có phải marshal về một thread cụ thể không?
- Shutdown có đợi callback đang chạy không?

Nếu không có contract, hai phía có thể tự giả định khác nhau và tạo data race hoặc deadlock.

## 9. Giao tiếp giữa host và process riêng

Với process riêng, interface thường được biểu diễn thành protocol. Thay vì gọi function trực tiếp, host gửi request message và nhận response hoặc event.

Ví dụ request-response:
 
~~~text
Host -> Worker:
    request_id: 42
    operation: "convert"
    input: ...
    output_format: "pdf"

Worker -> Host:
    request_id: 42
    status: "success"
    output_reference: ...
~~~

Protocol phải xác định:
 
- Message framing: ranh giới giữa các message.
- Encoding: JSON, binary, protobuf hoặc định dạng khác.
- Schema: field, type và required/optional.
- Request ID và correlation ID.
- Error representation.
- Timeout và cancellation.
- Version negotiation.
- Authentication/authorization nếu qua ranh giới tin cậy.
- Backpressure và giới hạn message size.

### 9.1. Message framing

Pipe và TCP socket thường cung cấp dòng byte, không tự bảo đảm mỗi lần read tương ứng một message hoàn chỉnh. Ứng dụng phải quy định framing, chẳng hạn:
 
- Prefix độ dài.
- Delimiter có escaping.
- Fixed-size record.
- Frame header gồm type và payload length.

Không nên giả định một lần send tương ứng một lần receive hoặc một lần read sẽ lấy đủ message. Có thể cần đọc lặp cho tới khi frame đầy đủ hoặc peer đóng kết nối.

### 9.2. Serialization

Serialization chuyển dữ liệu logic thành byte để trao đổi. Format có thể là JSON, CBOR, Protocol Buffers hoặc một binary schema riêng.

Protocol nên quy định:
 
- Field name/number.
- Kiểu dữ liệu và giới hạn.
- Encoding string.
- Optional/default field.
- Unknown field behavior.
- Versioning.
- Maximum payload size.
- Cách biểu diễn error và null.
 
Serialization tạo ranh giới rõ giữa hai runtime, nhưng có chi phí encode/decode và copy dữ liệu.

## 10. Request-response và asynchronous messaging

Không phải mọi giao tiếp giữa process đều là gọi hàm đồng bộ.

### 10.1. Request-response

Host gửi request và chờ response tương ứng. Mô hình này dễ hiểu khi thao tác có kết quả trực tiếp.

Đánh đổi:
 
- Caller có thể block hoặc giữ task chờ.
- Timeout cần được xử lý.
- Nếu response mất, caller không biết operation đã thực hiện hay chưa.
- Nhiều request đồng thời cần correlation ID để ghép response đúng.

### 10.2. Asynchronous message/event

Host gửi message vào queue rồi tiếp tục công việc khác. Worker xử lý và gửi completion event hoặc kết quả sau.

~~~mermaid
sequenceDiagram
    participant H as Host
    participant Q as Message queue
    participant W as Worker process
    H->>Q: Submit job + request ID
    Q->>W: Deliver job
    W->>W: Process asynchronously
    W-->>Q: Publish completion
    Q-->>H: Deliver result event
    H->>H: Match request ID and update state
~~~

Mô hình bất đồng bộ hữu ích khi:
 
- Công việc kéo dài.
- Có thể retry hoặc phân phối qua nhiều worker.
- Host không cần giữ một request thread chờ.
- Cần buffer công việc khi worker tạm thời bận.

Nhưng nó cần quản lý trạng thái job, duplicate delivery, timeout, cancellation và kết quả đến muộn.

### 10.3. At-most-once, at-least-once và exactly-once

Delivery guarantee cần được mô tả rõ:
 
- **At-most-once:** message có thể bị mất nhưng không được giao lặp theo contract.
- **At-least-once:** message sẽ được retry cho tới khi xác nhận theo policy, nên có thể giao nhiều lần.
- **Exactly-once processing:** mục tiêu mỗi operation có hiệu lực một lần; thường cần idempotency, deduplication và transaction phối hợp, không chỉ dựa vào queue.

Nếu worker nhận request, thực hiện side effect rồi crash trước khi gửi response, host có thể retry mà không biết lần trước đã thành công. Dùng request ID/idempotency key và lưu trạng thái operation giúp tránh tác động trùng.

## 11. Timeout, cancellation và kết quả không xác định

Trong process riêng, host có thể mất kết nối hoặc timeout trong lúc worker vẫn đang chạy.

Timeout chỉ cho biết host chưa nhận được kết quả trong khoảng thời gian cho phép. Nó không chứng minh worker đã dừng hoặc thao tác thất bại.

Các trạng thái hữu ích:
 
- **QUEUED:** request đã được nhận vào queue.
- **RUNNING:** worker đã bắt đầu xử lý.
- **CANCEL_REQUESTED:** host đã yêu cầu hủy.
- **COMPLETED:** thao tác hoàn tất.
- **CANCELLED:** worker xác nhận đã hủy.
- **FAILED:** thao tác thất bại.
- **UNKNOWN:** host không xác định được kết quả.

### 11.1. Cancellation protocol

Một protocol hủy có thể:
 
1. Host gửi cancel request kèm request ID.
2. Worker kiểm tra trạng thái job.
3. Nếu còn có thể dừng, worker đi tới điểm cancellation an toàn.
4. Worker cleanup tài nguyên cục bộ.
5. Worker trả cancellation acknowledgment.
6. Host chỉ giải phóng state liên quan khi đã biết request không còn sử dụng nó.

Nếu operation đã hoàn tất trước khi cancel đến, worker có thể trả completed thay vì cancelled. Host phải xử lý race này theo contract.

### 11.2. Không kill worker cho mọi timeout

Kill process có thể giải phóng address space và handle cục bộ khi OS thu hồi, nhưng side effect bên ngoài có thể đã xảy ra. Trước khi retry, host cần biết thao tác có thể đã commit hay không.

Với worker không đáng tin cậy hoặc bị treo, supervisor có thể chấm dứt process sau deadline; sau đó job cần được đánh dấu failed hoặc unknown và đưa qua recovery/reconciliation.

## 12. Fault isolation và recovery

Một lý do lớn để dùng process riêng là giới hạn ảnh hưởng của lỗi.

### 12.1. Plugin cùng process

Nếu plugin gây segmentation fault, heap corruption hoặc deadlock nghiêm trọng, host có thể crash hoặc treo cùng. Một exception có thể được catch nếu contract cho phép, nhưng native memory corruption không thể luôn được phục hồi an toàn.

Có thể giảm rủi ro bằng:
 
- Chỉ nạp plugin đáng tin cậy.
- Giới hạn API được cấp.
- Kiểm thử plugin.
- Dùng watchdog cho tác vụ dài.
- Chạy công việc rủi ro trong worker process.
- Giữ state host nhất quán trước khi gọi plugin.

### 12.2. Worker process riêng

Nếu worker crash:
 
- OS thu hồi phần lớn tài nguyên cục bộ của worker.
- Host có thể phát hiện pipe/socket đóng hoặc heartbeat mất.
- Supervisor có thể restart worker.
- Job đang xử lý cần được phân loại lại.
- Host tiếp tục chạy nếu không phụ thuộc đồng bộ vào worker đã chết.

~~~mermaid
flowchart TD
    A["Host gửi job"] --> B["Worker process"]
    B --> C{"Worker còn khỏe?"}
    C -- "Có" --> D["Xử lý và trả kết quả"]
    C -- "Không" --> E["Host phát hiện crash / timeout"]
    E --> F["Đánh dấu job UNKNOWN hoặc FAILED"]
    F --> G["Restart worker theo policy"]
    G --> H["Retry / reconcile job nếu an toàn"]
~~~

Process riêng tạo khả năng phục hồi độc lập, nhưng không bảo đảm hệ thống tự phục hồi đúng. Cần supervisor, health check, job state và retry policy.

### 12.3. Crash-only design

Một số kiến trúc xem process worker có thể được khởi động lại thường xuyên, với state bền vững nằm ngoài process. Khi worker lỗi, supervisor dừng và tạo worker mới thay vì cố khôi phục heap nội bộ đã hỏng.

Mô hình này đòi hỏi:
 
- Startup nhanh và có thể lặp.
- State quan trọng được lưu bền vững hoặc tái dựng.
- Request có ID và semantics retry.
- Shutdown có timeout.
- Không phụ thuộc vào state chỉ tồn tại trong RAM của worker.

## 13. Quản lý vòng đời plugin và worker

### 13.1. In-process plugin lifecycle

Một lifecycle điển hình:
 
1. Discover module.
2. Load module.
3. Resolve entry point và dependencies.
4. Kiểm tra API/ABI version.
5. Initialize plugin.
6. Register extension points.
7. Activate và xử lý request.
8. Stop nhận request mới.
9. Unregister callback/subscription.
10. Chờ call đang chạy hoàn tất.
11. Shutdown plugin.
12. Unload module nếu runtime/OS và contract cho phép.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> LOADED
    LOADED --> VALIDATED
    VALIDATED --> INITIALIZED
    INITIALIZED --> ACTIVE
    ACTIVE --> STOPPING
    STOPPING --> QUIESCENT
    QUIESCENT --> SHUTDOWN
    SHUTDOWN --> UNLOADED
    LOADED --> FAILED
    VALIDATED --> FAILED
    INITIALIZED --> FAILED
~~~

Không phải module nào cũng unload an toàn. Nếu còn function pointer, callback, thread, object vtable hoặc code address tham chiếu tới module, unload có thể làm process crash. Một số runtime không hỗ trợ unload từng module sau khi đã nạp.

### 13.2. Worker process lifecycle

Worker process có lifecycle riêng:
 
1. Host hoặc supervisor tạo process.
2. Thiết lập IPC channel và identity.
3. Worker khởi tạo runtime và dependency.
4. Worker báo READY.
5. Host gửi job.
6. Worker gửi heartbeat/health nếu cần.
7. Host yêu cầu graceful shutdown.
8. Worker ngừng nhận job, drain/cancel job đang chạy.
9. Worker đóng tài nguyên và thoát.
10. Supervisor thu hồi process hoặc restart theo policy.

Trạng thái RUNNING không nhất thiết nghĩa worker đã sẵn sàng nhận request. Nên phân biệt process đã được tạo với service đã hoàn thành initialization.

### 13.3. Graceful shutdown

Một host không nên đóng IPC channel ngay khi yêu cầu worker dừng nếu còn job đang chạy. Protocol có thể hỗ trợ:
 
- Stop accepting new jobs.
- Drain queue.
- Cancel job sau deadline.
- Trả completion cuối cùng.
- Gửi shutdown acknowledgment.
- Close channel và exit.

Nếu worker không phản hồi, supervisor có thể force terminate theo policy và đánh dấu job chưa rõ kết quả.

## 14. Dependency và runtime compatibility

In-process plugin thường phụ thuộc trực tiếp vào:
 
- Host API/ABI.
- Shared library versions.
- Runtime library.
- Compiler ABI.
- Global state hoặc service do host cung cấp.
- Các module khác trong cùng process.

Một dependency conflict có thể ảnh hưởng toàn bộ host. Ví dụ hai plugin yêu cầu hai phiên bản không tương thích của cùng một shared library; loader có thể không đáp ứng cả hai trong cùng process tùy symbol namespace và runtime.

Out-of-process component có thể đóng gói dependency riêng và chạy runtime khác. Điều này giảm xung đột thư viện trong address space của host, nhưng tạo thêm yêu cầu:
 
- Protocol compatibility.
- Process deployment.
- Runtime startup.
- IPC availability.
- Version negotiation.
- Configuration và secret management.

### 14.1. Một ngôn ngữ không quyết định ranh giới

Plugin cùng process có thể được viết bằng ngôn ngữ khác nếu có FFI/ABI tương thích và runtime có thể cùng tồn tại an toàn. Tuy nhiên, việc tích hợp có thể phức tạp do GC, exception, thread model hoặc allocator.

Process riêng cho phép host và worker dùng ngôn ngữ/runtime khác nhau mà không cần chia sẻ heap hay native ABI trực tiếp. Hai phía vẫn cần một protocol ổn định để hiểu message.

## 15. Versioning và compatibility

### 15.1. In-process API versioning

Host có thể cung cấp version hoặc size của API table. Plugin kiểm tra khả năng tương thích trước khi initialize:
 
~~~text
plugin_api = get_plugin_api(host_api_version)

if plugin_api.version is unsupported:
    reject_plugin()

initialize_plugin(plugin_api)
~~~

Một interface bền vững nên:
 
- Giữ ABI ổn định trong phạm vi version đã cam kết.
- Thêm hàm mới thay vì đổi semantics hàm cũ khi có thể.
- Có capability detection.
- Tránh expose struct nội bộ.
- Quy định ownership và callback lifetime.
- Từ chối version không tương thích một cách rõ ràng.

### 15.2. Out-of-process protocol versioning

Protocol giữa host và worker có thể dùng:
 
- Protocol version trong handshake.
- Schema version.
- Feature/capability negotiation.
- Field optional và default.
- Unknown field handling.
- Compatibility window giữa host và worker cũ/mới.

Một worker mới nên có thể xử lý message từ host cũ nếu contract yêu cầu backward compatibility; host mới có thể cần hỗ trợ worker cũ trong giai đoạn rolling deployment.

### 15.3. Expand-contract deployment

Một cách triển khai an toàn:
 
1. Mở rộng protocol để host và worker mới hiểu cả format cũ lẫn mới.
2. Triển khai worker mới.
3. Xác nhận worker mới hoạt động.
4. Triển khai host bắt đầu gửi field hoặc operation mới.
5. Sau khi mọi thành phần đã nâng cấp, mới loại bỏ format cũ ở một phiên bản tương lai.

Không nên triển khai thay đổi breaking ở một phía khi phía còn lại chưa được nâng cấp nếu không có version negotiation.

## 16. Performance và latency

### 16.1. In-process call

Lời gọi trong process thường tránh:
 
- Context switch giữa process.
- IPC framing.
- Serialization/deserialization.
- Copy dữ liệu qua transport.
- Queueing và network stack.

Vì vậy, in-process thường phù hợp với thao tác nhỏ, tần suất cao và latency thấp. Tuy nhiên, chi phí vẫn có thể đáng kể nếu plugin thực hiện cấp phát, lock contention, cache miss hoặc xử lý nặng.

### 16.2. Out-of-process call

Một lần IPC/RPC có thể cần:
 
- Đóng gói message.
- Copy hoặc map buffer.
- Gửi qua kernel IPC.
- Wakeup peer.
- Schedule process khác.
- Decode message.
- Thực hiện operation.
- Gửi response.
- Decode response.

Chi phí tăng so với function call trực tiếp, nhưng có thể được bù bởi:
 
- Batch nhiều operation vào một request.
- Xử lý bất đồng bộ.
- Worker pool.
- Shared memory cho dữ liệu lớn.
- Tách workload để tận dụng nhiều core.
- Cache ở phía worker.

### 16.3. Throughput không chỉ phụ thuộc IPC

Một worker process có thể tăng throughput nếu host trước đó bị giới hạn bởi lock hoặc một runtime. Ngược lại, nhiều process tạo context switch, memory overhead và contention ở IPC queue.

Cần đo:
 
- End-to-end latency p50/p95/p99.
- Throughput.
- Queue wait time.
- Serialization time.
- CPU và memory của từng process.
- IPC bytes/messages.
- Restart frequency.
- Error và timeout rate.

### 16.4. Batch và coarse-grained interface

Nếu mỗi record cần một IPC round trip, overhead có thể lớn. Có thể thiết kế API theo lô:
 
~~~text
process_batch(records[0..N])
~~~

Batch giảm số lần giao tiếp nhưng có thể tăng latency cho record đầu, memory usage và độ phức tạp khi báo lỗi từng phần. Kích thước batch cần được đo và giới hạn.

## 17. Shared memory giữa các process

Shared memory cho phép nhiều process map cùng một vùng vật lý hoặc vùng được hệ điều hành quản lý vào address space riêng. Hai phía có thể đọc/ghi dữ liệu mà không phải copy toàn bộ qua socket.

Ưu điểm:
 
- Throughput cao cho payload lớn.
- Giảm copy giữa process.
- Có thể chia sẻ buffer pool.
- Phù hợp multimedia, data processing hoặc IPC hiệu năng cao.

Đánh đổi:
 
- Cần đồng bộ giữa process.
- Cần quy tắc ownership và lifetime.
- Pointer nội bộ vẫn không nhất thiết hợp lệ ở process khác nếu mapping base khác nhau.
- Cần quản lý layout, version và alignment.
- Crash có thể để lại trạng thái shared memory dở dang.
- Cần kiểm soát quyền map và kích thước vùng nhớ.

~~~mermaid
flowchart TD
    H["Host address space"] --> M["Shared memory region"]
    W["Worker address space"] --> M
    M --> D["Shared data / ring buffer"]
    H --> S["IPC control channel"]
    W --> S
    S --> N["Notify / synchronize"]
~~~

Một thiết kế thường dùng socket hoặc pipe cho control messages và shared memory cho payload lớn. Không nên xem shared memory là cách tự động an toàn; nó cần protocol đồng bộ và recovery riêng.

## 18. Backpressure và giới hạn tài nguyên

Nếu host gửi job nhanh hơn worker xử lý, queue tăng. Nếu không giới hạn, hệ thống có thể cạn memory hoặc tạo latency ngày càng lớn.

Backpressure có thể được thực hiện bằng:
 
- Giới hạn queue length.
- Giới hạn số request in-flight.
- Từ chối request khi quá tải.
- Block hoặc làm chậm producer.
- Giảm tốc độ nhận dữ liệu.
- Ưu tiên hoặc loại bỏ job theo policy.
- Dùng deadline và expiration cho job đã lỗi thời.

### 18.1. Giới hạn worker

Một supervisor có thể giới hạn:
 
- Số worker process.
- CPU quota.
- Memory limit.
- Số file/socket handle.
- Thời gian xử lý một job.
- Kích thước input/output.
- Số lần restart trong một khoảng thời gian.

Giới hạn giúp ngăn một worker hoặc một tenant chiếm hết tài nguyên. Nhưng quota quá thấp có thể làm worker liên tục bị kill hoặc job timeout.

### 18.2. Retry storm

Nếu nhiều worker cùng crash, host có thể restart đồng loạt và retry mọi job. Điều này có thể làm dependency downstream quá tải hơn.

Nên dùng:
 
- Exponential backoff.
- Jitter.
- Restart rate limit.
- Circuit breaker.
- Bounded retry.
- Dead-letter queue hoặc trạng thái cần can thiệp.
- Health check trước khi đưa worker trở lại pool.

## 19. Security của IPC và process riêng

Process riêng chỉ có lợi về bảo mật khi ranh giới được cấu hình và protocol được kiểm tra.

Các lớp bảo vệ:
 
- Xác thực peer hoặc xác định identity qua OS.
- Phân quyền operation và resource.
- Chỉ bind socket/pipe ở phạm vi cần thiết.
- Không expose IPC endpoint rộng hơn nhu cầu.
- Validate message size, type và field.
- Giới hạn số request và tốc độ gửi.
- Chạy worker bằng user/capability tối thiểu.
- Dùng sandbox hoặc namespace nếu phù hợp.
- Không gửi secret nếu worker không cần.
- Bảo vệ dữ liệu trên transport khi qua network.

### 19.1. IPC endpoint là một API bảo mật

Một local socket vẫn có thể bị process khác trên máy kết nối nếu quyền và namespace cho phép. Không nên xem "chỉ chạy local" là bằng chứng endpoint an toàn.

Cần xác định:
 
- Ai có thể mở kết nối?
- Có xác thực client không?
- Operation nào được phép?
- Request có thể truy cập file nào?
- Có giới hạn payload và concurrency không?
- Có audit được caller không?

### 19.2. Worker process không nên nhận đường dẫn tùy ý

Nếu host gửi một path do người dùng cung cấp, worker có thể vô tình đọc file ngoài vùng dự kiến. Có thể thay path bằng handle được cấp có kiểm soát, input stream hoặc file nằm trong sandbox directory. Nếu buộc phải nhận path, cần validate namespace và quyền theo contract đáng tin cậy.

## 20. Deployment và discovery

### 20.1. In-process plugin deployment

Plugin có thể được triển khai như:
 
- Shared library đi kèm ứng dụng.
- Module được cài thêm.
- Plugin package có manifest.
- Extension được tải từ thư mục được cấu hình.

Host cần biết:
 
- Module path và nguồn tin cậy.
- Architecture và object format.
- Dependency.
- API/ABI version.
- Chữ ký hoặc integrity nếu yêu cầu.
- Quyền và policy được cấp.
- Cách disable hoặc rollback plugin.

### 20.2. Out-of-process deployment

Worker/service riêng cần thêm:
 
- Binary hoặc container image.
- Runtime và dependency.
- Cấu hình endpoint.
- Identity và secret.
- Startup order.
- Health/readiness check.
- Restart policy.
- Upgrade/rollback.
- Log, metric và trace.
 
Worker có thể được cài trên cùng máy, một container riêng hoặc một host khác. Khi đi qua network, cần tính thêm latency, network partition, TLS, service discovery và compatibility.

### 20.3. Discovery và health

Host có thể tìm worker qua:
 
- Đường dẫn executable đã cấu hình.
- Service manager.
- Registry hoặc service discovery.
- Container orchestration.
- IPC endpoint đã đăng ký.

Một process tồn tại chưa chắc service đã sẵn sàng. Health check cần phân biệt:
 
- **Started:** process đã khởi chạy.
- **Ready:** đã khởi tạo dependency và có thể nhận việc.
- **Healthy:** đang đáp ứng điều kiện vận hành.
- **Degraded:** vẫn chạy nhưng một phần chức năng bị suy giảm.
- **Unhealthy:** cần restart hoặc loại khỏi pool.

## 21. Observability qua ranh giới thành phần

In-process plugin và process riêng đều cần observability, nhưng process riêng yêu cầu liên kết trace qua IPC.

Nên theo dõi:
 
- Plugin/component name và version.
- Host version và protocol/API version.
- Process ID hoặc instance ID.
- Request ID/correlation ID.
- Job state và attempt number.
- Queue depth và in-flight count.
- Latency theo từng giai đoạn.
- Worker restart/crash count.
- Plugin load/initialize/unload failure.
- Resource usage theo component.
- Error code và cleanup outcome.

### 21.1. Correlation ID

Host tạo một correlation ID cho request và gửi nó qua mọi message, log và trace liên quan. Worker ghi cùng ID để người vận hành nối được:
 
~~~text
Host:
    request_id = 7f...
    send to worker

Worker:
    receive request_id = 7f...
    process
    log completion request_id = 7f...

Host:
    receive result request_id = 7f...
~~~

Nếu worker gọi tiếp service khác, correlation context nên được truyền tiếp theo protocol để trace end-to-end.

### 21.2. Không log toàn bộ payload theo mặc định

Message có thể chứa dữ liệu cá nhân, token hoặc tài liệu nhạy cảm. Nên log metadata, request ID, kích thước, trạng thái và error class; chỉ ghi payload khi có chính sách rõ và đã loại bỏ dữ liệu nhạy cảm.

## 22. Ví dụ: bộ xử lý ảnh

Giả sử ứng dụng cần hỗ trợ nhiều định dạng ảnh.

### 22.1. In-process plugin

Host nạp plugin JPEG/PNG vào process. Plugin cung cấp hàm decode/encode và dùng buffer do host cấp.

Ưu điểm:
 
- Gọi trực tiếp, latency thấp.
- Dễ trao đổi buffer lớn qua pointer.
- Không cần IPC cho từng ảnh.
- Triển khai đơn giản nếu dependency tương thích.

Rủi ro:
 
- Lỗi decoder có thể crash host.
- Plugin có thể đọc/ghi nhầm memory.
- Dependency native có thể xung đột.
- Input độc hại có thể khai thác bug trong plugin với quyền host.
- Unload khó nếu còn callback hoặc thread.

### 22.2. Worker process riêng

Host gửi ảnh tới worker qua IPC hoặc truyền handle tới file input. Worker decode và trả output hoặc output reference.

Ưu điểm:
 
- Crash decoder không nhất thiết làm host chết.
- Có thể chạy worker sandbox.
- Có thể giới hạn memory và CPU.
- Có thể restart worker.
- Có thể dùng runtime hoặc thư viện khác với host.

Đánh đổi:
 
- IPC và serialization có chi phí.
- Cần timeout, cancellation và job tracking.
- Cần quản lý file/buffer lifetime.
- Phải xử lý worker crash giữa lúc ghi output.
- Cần triển khai và giám sát worker.

### 22.3. Chọn theo rủi ro và workload

Nếu plugin rất tin cậy, xử lý dữ liệu nhỏ và cần latency thấp, in-process có thể phù hợp. Nếu parser/decoder xử lý dữ liệu không đáng tin cậy, tiêu thụ nhiều memory hoặc có thể crash, worker riêng thường tạo fault isolation tốt hơn. Một kiến trúc hybrid có thể giữ API integration trong host nhưng chuyển phần decode thực tế sang worker sandbox.

## 23. Ví dụ: plugin và worker cùng dùng một contract

Host có thể định nghĩa một logical contract:
 
~~~text
Operation:
    AnalyzeDocument

Input:
    document bytes or input handle
    options
    request ID

Output:
    status
    extracted metadata
    warnings
    output reference
~~~

In-process plugin có thể triển khai contract bằng function call. Out-of-process worker có thể triển khai cùng contract bằng message protocol.

Điều này cho phép host thay cách triển khai mà ít thay đổi logic nghiệp vụ, nếu contract không để lộ chi tiết của transport hoặc memory layout.

Tuy nhiên, không thể giả định cùng một struct native được dùng nguyên trạng qua cả hai boundary. Có thể cần:
 
- Native ABI struct cho in-process adapter.
- Serialized message schema cho process riêng.
- Adapter chuyển đổi giữa logical model và từng representation.

## 24. Kiến trúc hybrid

Một số hệ thống dùng nhiều ranh giới:
 
- Host process quản lý plugin tin cậy và extension nhỏ.
- Worker process chạy parser hoặc decoder rủi ro.
- Sidecar process xử lý logging, proxy hoặc telemetry.
- Remote service xử lý công việc cần scale độc lập.

~~~mermaid
flowchart TD
    U["Application host"] --> P["Trusted in-process plugins"]
    U --> G["Worker manager"]
    G --> W1["Sandboxed parser worker"]
    G --> W2["Image worker"]
    U --> S["Remote service"]
    W1 --> IPC["IPC / RPC"]
    W2 --> IPC
    IPC --> G
~~~

Hybrid cho phép đặt boundary theo trust và workload thay vì buộc mọi thành phần dùng một mô hình. Đổi lại, kiến trúc có nhiều lifecycle, protocol và đường quan sát cần quản lý.

## 25. Khi nào nên chọn in-process plugin?

In-process thường phù hợp khi:
 
- Plugin do cùng tổ chức kiểm soát và được tin cậy.
- Cần latency rất thấp và gọi thường xuyên.
- Dữ liệu lớn cần chia sẻ trực tiếp.
- Plugin cần tích hợp sâu với object model của host.
- ABI/API có thể được duy trì ổn định.
- Plugin không cần triển khai hoặc scale độc lập.
- Host chấp nhận rủi ro crash chung.

Cần tránh hoặc cân nhắc kỹ khi:
 
- Plugin từ bên thứ ba không đáng tin.
- Xử lý input có thể độc hại.
- Plugin có dependency native xung đột.
- Cần restart riêng.
- Cần giới hạn quyền hoặc tài nguyên độc lập.
- Plugin có thể chạy lâu hoặc block host thread.

## 26. Khi nào nên chọn process riêng?

Out-of-process thường phù hợp khi:
 
- Cần fault isolation.
- Component không hoàn toàn đáng tin cậy.
- Cần sandbox hoặc quyền khác host.
- Component có dependency/runtime riêng.
- Có thể triển khai hoặc restart độc lập.
- Workload nặng cần scale worker pool.
- Có thể chấp nhận latency và chi phí IPC.
- Cần bảo vệ host khỏi memory corruption trong native code.

Cần cân nhắc chi phí:
 
- Protocol và serialization.
- Process supervision.
- Health checks.
- Timeout/cancellation.
- Retry và idempotency.
- Deployment và configuration.
- Observability qua boundary.
- Failure mode do IPC/network.

## 27. Quy trình ra quyết định

Khi thiết kế extension point, hãy lần lượt trả lời:

1. **Trust:** thành phần có đáng tin như code của host không?
2. **Fault impact:** nếu component crash hoặc treo, host có được phép dừng theo không?
3. **Security:** component cần quyền gì và có thể bị giới hạn riêng không?
4. **Latency:** mỗi lần gọi cần nhanh tới mức nào?
5. **Data volume:** payload nhỏ hay lớn, có thể batch hoặc dùng shared memory không?
6. **Runtime compatibility:** hai phía có thể chia sẻ ABI/allocator/GC/thread model không?
7. **Deployment:** có cần nâng cấp hoặc rollback độc lập không?
8. **Scaling:** cần scale component riêng hay scale cả host?
9. **Lifecycle:** ai start, stop, restart, drain và cleanup?
10. **Failure semantics:** timeout, crash và kết quả không rõ được xử lý ra sao?
11. **Observability:** có correlation ID, metrics và health state không?
12. **Operational cost:** tổ chức có khả năng vận hành process/service riêng không?

Nếu trust và fault isolation quan trọng hơn chi phí IPC, process riêng thường là lựa chọn đáng cân nhắc. Nếu latency và chia sẻ dữ liệu trực tiếp là trọng tâm, plugin in-process có thể phù hợp khi trust và ABI được kiểm soát.

## 28. Những ngộ nhận thường gặp

**“Plugin luôn chạy trong process của host.”** Không. Plugin có thể được host quản lý nhưng chạy trong worker process riêng.

**“Nạp thư viện riêng nghĩa là đã sandbox.”** Không. In-process plugin thường có quyền và address space của host.

**“Process riêng tự động an toàn.”** Không. Cần identity, sandbox, authorization, input validation và resource limits.

**“IPC chỉ là gửi một struct qua socket.”** Không. Cần framing, serialization, versioning, error handling, timeout và message lifecycle.

**“Một lần send tương ứng một lần receive.”** Không. Stream transport có thể chia hoặc gộp dữ liệu; protocol phải định nghĩa framing.

**“Timeout nghĩa worker đã dừng.”** Không. Worker có thể tiếp tục chạy và tạo side effect sau khi host timeout.

**“Restart worker là có thể retry mọi job.”** Không. Job có thể đã commit side effect trước khi crash; cần idempotency hoặc reconciliation.

**“Shared memory không cần synchronization.”** Không. Các process vẫn có thể race trên vùng dữ liệu dùng chung.

**“Process boundary loại bỏ mọi lỗi.”** Không. Nó giới hạn một số lỗi bộ nhớ và crash, nhưng không loại bỏ lỗi protocol, dữ liệu sai, resource exhaustion hoặc side effect nghiệp vụ.

**“In-process luôn nhanh hơn toàn hệ thống.”** Không. Lời gọi trực tiếp có overhead thấp, nhưng contention, lock, GC và workload có thể chi phối hiệu năng tổng thể.

**“Out-of-process luôn cần network.”** Không. IPC cục bộ có thể dùng pipe, socket, queue hoặc shared memory.

**“Cùng contract nghĩa có thể dùng cùng representation.”** Không. Logical contract có thể giống nhau trong khi ABI struct và wire message là hai representation khác nhau.

## 29. Câu hỏi tự kiểm tra

**Tình huống 1.** Một plugin in-process ghi vượt giới hạn buffer của host. Vì sao process isolation không bảo vệ host?

Vì plugin và host dùng chung address space. Plugin có thể ghi vào memory của host nếu lỗi cho phép; ranh giới module không phải ranh giới bảo vệ bộ nhớ.

**Tình huống 2.** Worker process crash trong lúc xử lý job. Host có thể tiếp tục chạy không?

Có thể, nếu host phát hiện worker mất kết nối, cô lập job đang xử lý và có supervisor. Nhưng trạng thái job có thể là unknown nếu worker đã thực hiện side effect trước khi crash.

**Tình huống 3.** Hai thành phần dùng hai runtime khác nhau. Vì sao process riêng thường dễ tích hợp hơn?

Chúng không cần chia sẻ heap, allocator, GC hoặc exception ABI trực tiếp. Chúng trao đổi qua protocol có schema. Tuy vậy, protocol vẫn cần versioning, ownership của dữ liệu và error semantics.

**Tình huống 4.** Host timeout một RPC rồi gửi lại cùng request. Rủi ro là gì?

Worker có thể đã hoàn tất request đầu nhưng response bị mất. Retry có thể thực hiện side effect lần hai. Cần request ID, idempotency key hoặc tra cứu trạng thái.

**Tình huống 5.** Vì sao process riêng không tự động tạo security boundary đủ mạnh?

Worker có thể chạy cùng user, có toàn quyền filesystem hoặc nhận IPC không được xác thực. Cần cấu hình quyền tối thiểu, sandbox và kiểm tra request.

**Tình huống 6.** Một plugin cần unload nhưng callback của nó vẫn được host giữ. Điều gì có thể xảy ra?

Host có thể gọi function pointer trỏ tới code đã unload, gây crash. Phải unregister callback, chờ call đang chạy và xác nhận không còn reference tới module trước khi unload.

**Tình huống 7.** Một worker nhận message qua TCP socket. Có thể giả định mỗi lần read nhận đúng một message không?

Không. TCP cung cấp byte stream. Protocol cần framing và logic đọc đủ frame, đồng thời xử lý partial read/write và peer disconnect.

**Tình huống 8.** Một worker dùng shared memory để xử lý payload lớn. Cần thêm những gì ngoài vùng memory chung?

Cần synchronization, ownership, layout/version contract, giới hạn kích thước, lifetime và cách phục hồi khi một process crash giữa lúc cập nhật buffer.

## Tổng kết

In-process plugin và out-of-process component là hai cách triển khai một ranh giới mở rộng. Plugin cùng tiến trình cho phép gọi trực tiếp và chia sẻ dữ liệu với chi phí thấp, nhưng plugin thường có cùng quyền và có thể làm hỏng hoặc dừng host. Thành phần chạy trong process riêng có address space và lifecycle độc lập, tạo cơ hội cách ly lỗi, giới hạn quyền và triển khai riêng; đổi lại, host cần quản lý IPC/RPC, protocol, timeout, cancellation, retry và observability.

Một contract logic có thể được triển khai bằng function call trong process hoặc message qua IPC, nhưng representation và failure semantics phải được định nghĩa riêng. **Ranh giới process là một quyết định về trust, fault isolation và vận hành, không chỉ là quyết định về cách gọi hàm.** Hãy chọn ranh giới dựa trên mức độ tin cậy, tác động khi lỗi, nhu cầu hiệu năng, ownership, khả năng triển khai và năng lực giám sát của toàn hệ thống.
