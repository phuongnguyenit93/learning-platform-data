# Luồng phục vụ nền và ảnh hưởng đến vòng đời chương trình

Một chương trình thường có nhiều công việc cần thực hiện bên cạnh công việc chính: ghi log, lưu dữ liệu, nhận sự kiện, xử lý tác vụ định kỳ, làm mới cache, gửi telemetry, theo dõi kết nối hoặc dọn dẹp tài nguyên. Những công việc này có thể chạy trên **luồng phục vụ nền (background thread)** hoặc một cơ chế thực thi nền khác.

Luồng nền giúp chương trình tiếp tục đáp ứng công việc chính trong khi các tác vụ phụ được xử lý ở nơi khác. Tuy nhiên, nó cũng ảnh hưởng trực tiếp đến **vòng đời chương trình**: một luồng còn hoạt động có thể giữ tài nguyên, tiếp tục truy cập dữ liệu, trì hoãn shutdown hoặc bị dừng khi process kết thúc. Vì vậy, tạo được luồng nền mới chỉ là một phần; chương trình còn phải xác định ai sở hữu luồng, khi nào nó dừng, dữ liệu nào nó được phép sử dụng và điều gì xảy ra nếu nó lỗi.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho ứng dụng native, runtime có máy ảo, dịch vụ server, ứng dụng desktop, worker, trình duyệt và hệ thống nhúng.

## 1. Luồng nền là gì?

**Luồng (thread)** là một luồng điều khiển có thể được lập lịch thực thi. Trong mô hình hệ điều hành phổ biến, các luồng thuộc cùng process chia sẻ phần lớn không gian địa chỉ và tài nguyên process, nhưng mỗi luồng có trạng thái thực thi riêng như program counter, thanh ghi và stack.

**Luồng nền** là luồng được dùng để thực hiện công việc không trực tiếp nằm trên đường tương tác chính mà chương trình muốn ưu tiên. Ví dụ:

- Ghi log hoặc ghi dữ liệu đã đệm ra bộ lưu trữ.
- Theo dõi heartbeat và tình trạng kết nối.
- Làm mới cache hoặc cập nhật dữ liệu nền.
- Xử lý hàng đợi công việc.
- Thực hiện tác vụ định kỳ hoặc retry có giới hạn.
- Dọn dẹp tài nguyên và giải phóng đối tượng.
- Gửi metrics, trace hoặc telemetry.

Từ “nền” mô tả **vai trò của công việc trong thiết kế**, không tự xác định một thuộc tính giống nhau trên mọi hệ điều hành. Một luồng nền vẫn có thể tiêu thụ CPU, giữ khóa, truy cập mạng và làm chậm luồng chính. Nó không mặc nhiên có mức ưu tiên thấp, cũng không mặc nhiên được phép bị bỏ dở.

## 2. Phân biệt process, thread, task và background service

| Khái niệm | Đơn vị hoặc phạm vi | Quan hệ với công việc nền |
| --- | --- | --- |
| **Process** | Thực thể chương trình do OS quản lý, có định danh và ranh giới tài nguyên. | Vòng đời process thường là ranh giới lớn nhất quyết định các thread bên trong còn tồn tại hay không. |
| **OS thread** | Luồng điều khiển được OS lập lịch trên CPU. | Có thể thực hiện công việc chính hoặc công việc nền. |
| **Runtime task / job** | Đơn vị công việc do runtime hoặc scheduler quản lý. | Có thể được chạy trên thread pool, event loop hoặc executor. |
| **Coroutine / fiber** | Đơn vị thực thi có thể tạm dừng và tiếp tục theo cơ chế của runtime. | Có thể chạy nền mà không cần một OS thread riêng cho mỗi đơn vị. |
| **Background service / worker process** | Thành phần hoặc process riêng phục vụ công việc nền. | Có thể có vòng đời độc lập, được supervisor quản lý. |

Một task nền không nhất thiết là một thread nền. Nhiều task có thể được luân phiên trên một thread event loop hoặc trên một nhóm worker thread. Ngược lại, một OS thread nền có thể chạy nhiều công việc nối tiếp.

~~~mermaid
flowchart TD
    P["Process"]
    P --> M["Luồng chính / main thread"]
    P --> W["Worker thread"]
    P --> S["Scheduler / thread pool"]
    S --> T1["Task nền A"]
    S --> T2["Task nền B"]
    S --> T3["Task nền C"]
    P -.->|"Có thể tách thành process riêng"| X["Worker process"]
~~~

Sơ đồ chỉ mô tả các lựa chọn kiến trúc. Một runtime có thể không có scheduler riêng; một ứng dụng có thể dùng một process phụ thay vì thread; hoặc host cung cấp executor để runtime gửi task vào.

## 3. “Background” có nhiều nghĩa khác nhau

Cần phân biệt ít nhất ba cách dùng từ:

1. **Công việc nền theo vai trò:** công việc phụ được thực hiện bên ngoài đường tương tác chính, như ghi log hoặc xử lý hàng đợi.
2. **Thread background/daemon theo quy tắc runtime:** một số runtime có thuộc tính cho biết luồng đó có giữ process tiếp tục sống khi các luồng chính đã kết thúc hay không.
3. **Mức ưu tiên hoặc chính sách lập lịch nền:** OS hoặc runtime có thể cung cấp mức ưu tiên, QoS hay chính sách tài nguyên thấp hơn cho một luồng hoặc tác vụ.

Ba ý này không đồng nghĩa. Một thread làm việc phụ vẫn có thể là thread thông thường và giữ process sống. Một thread được đánh dấu daemon/background trong runtime có thể không giữ runtime chờ khi các luồng foreground kết thúc, nhưng nó vẫn có thể tiêu thụ CPU khi process còn hoạt động. Một thread có priority thấp vẫn có thể là thành phần thiết yếu.

**Không có một thuộc tính background phổ quát giống nhau trên mọi OS.** Nhiều hệ thống chỉ có thread và các chính sách lập lịch; khái niệm daemon/background thread là ngữ nghĩa do một số runtime hoặc framework định nghĩa. Trên một nền tảng, “background” có thể chỉ liên quan tới vòng đời; trên nền tảng khác, nó có thể chỉ liên quan tới QoS hoặc hoạt động khi ứng dụng bị đưa xuống nền.

## 4. Foreground và background ảnh hưởng tới vòng đời thế nào?

Trong một số runtime, luồng được phân loại foreground và background/daemon. Theo ngữ nghĩa đó, runtime có thể tiếp tục giữ process hoạt động khi còn foreground thread; khi không còn foreground thread, runtime có thể kết thúc mà không đợi background thread hoàn tất.

Đây là **quy tắc của runtime cụ thể**, không phải định luật chung của OS. Trong mô hình process native thông thường, process kết thúc thường làm các thread thuộc process chấm dứt; OS không nhất thiết có khái niệm “daemon thread” như runtime quản lý.

| Tình huống | Điều có thể xảy ra | Điều cần kiểm tra |
| --- | --- | --- |
| Main thread kết thúc, worker thường vẫn chạy. | Process có thể còn sống nếu worker hoặc cơ chế khác giữ process tồn tại. | Quy tắc vòng đời của OS/runtime và các thread còn hoạt động. |
| Main/foreground threads kết thúc, daemon/background threads còn chạy. | Một số runtime có thể kết thúc process mà không chờ các thread này. | Ngữ nghĩa foreground/background của runtime cụ thể. |
| Process bị terminate. | Các thread bên trong process thường bị dừng cùng process. | Tài nguyên bên ngoài, ghi dữ liệu chưa flush và side effect có thể còn dang dở. |
| Ứng dụng bị hệ điều hành đình chỉ hoặc giới hạn chạy nền. | Công việc nền có thể bị tạm ngưng, trì hoãn hoặc chấm dứt theo policy. | Chính sách nền tảng, quyền, quota và loại ứng dụng. |
| Worker chạy trong process riêng. | Worker có thể sống lâu hơn process khởi chạy nó nếu supervisor cho phép. | Parent-child policy, supervisor, IPC và cleanup. |

Do đó, khi thiết kế, hãy viết rõ **luồng nền có được phép giữ process sống không** và **điều gì được bảo đảm nếu process kết thúc trước khi công việc nền hoàn tất**.

## 5. Vì sao tách công việc sang luồng nền?

Tách công việc nền có thể cải thiện khả năng phản hồi, nhưng lợi ích phụ thuộc loại công việc và tài nguyên.

### 5.1. Giảm thời gian chờ trên đường tương tác

Một giao diện có thể đưa thao tác đọc dữ liệu lớn sang worker để main thread tiếp tục xử lý sự kiện. Một API service có thể chuyển công việc phụ như gửi email hoặc tạo báo cáo sang queue worker để trả phản hồi nhanh hơn.

### 5.2. Tách công việc định kỳ

Heartbeat, refresh token, kiểm tra trạng thái và cleanup có thể chạy theo chu kỳ mà không cần trộn vào mỗi request. Tuy nhiên, tác vụ định kỳ vẫn cần timeout, giới hạn thời gian chạy và chính sách khi một lượt chưa hoàn tất mà lượt tiếp theo đã đến.

### 5.3. Tận dụng tài nguyên có kiểm soát

Nhiều công việc độc lập có thể được thực hiện đồng thời trên nhiều CPU core. Nhưng thêm thread không đảm bảo tăng throughput: tranh chấp khóa, chuyển ngữ cảnh, cache contention và giới hạn I/O có thể khiến hiệu năng giảm.

### 5.4. Cô lập vòng đời công việc

Một worker process riêng có thể được restart hoặc giới hạn độc lập với ứng dụng chính. Đổi lại, giao tiếp IPC, serialization, triển khai và giám sát phức tạp hơn.

## 6. Công việc nền không đồng nghĩa với công việc ưu tiên thấp

Một tác vụ ghi log có thể là công việc nền nhưng rất quan trọng đối với khả năng điều tra sự cố. Một tác vụ đồng bộ dữ liệu có thể không trực tiếp phục vụ giao diện nhưng cần hoàn tất trước deadline nghiệp vụ. Một worker tạo thumbnail có thể tiêu thụ nhiều CPU và cạnh tranh với request thật.

Khi thiết kế, nên phân loại theo **mức quan trọng, deadline và khả năng mất dữ liệu**, không chỉ theo tên “background”.

| Loại công việc | Ví dụ | Chính sách có thể phù hợp |
| --- | --- | --- |
| **Best-effort** | Telemetry không thiết yếu, cập nhật thống kê phụ. | Có thể bỏ hoặc lấy mẫu khi quá tải. |
| **Có thể trì hoãn** | Làm mới cache, tạo preview, đồng bộ dữ liệu không khẩn cấp. | Queue có giới hạn, retry và backoff. |
| **Cần hoàn tất có kiểm soát** | Ghi dữ liệu quan trọng, xác nhận công việc, cập nhật trạng thái nghiệp vụ. | Persist queue hoặc cơ chế đảm bảo giao nhận; drain khi shutdown. |
| **Giám sát thiết yếu** | Heartbeat, theo dõi sức khỏe worker, watchdog. | Chu kỳ và timeout rõ; không để chính worker giám sát bị kẹt mà không phát hiện. |
| **Cleanup** | Đóng kết nối, flush buffer, giải phóng tài nguyên. | Có thời hạn và thứ tự; hỗ trợ dừng an toàn. |

Không nên để công việc best-effort chặn shutdown lâu. Ngược lại, không nên xem dữ liệu quan trọng như telemetry có thể bỏ khi process sắp kết thúc.

## 7. Tạo và đăng ký luồng nền

Một luồng nền cần được tạo trong bối cảnh runtime đã chuẩn bị các dịch vụ cần thiết: allocator, primitive đồng bộ, scheduler hoặc API thread của OS. Trình tự tổng quát:

1. Xác định công việc và quyền tài nguyên mà worker cần.
2. Tạo trạng thái chia sẻ, queue hoặc tín hiệu dừng.
3. Tạo thread hoặc đăng ký task với executor.
4. Truyền dữ liệu khởi tạo và cơ chế hủy.
5. Đăng ký worker với supervisor/registry để theo dõi.
6. Bảo đảm worker đã vào trạng thái chờ hoặc sẵn sàng trước khi công bố service ready.
7. Khi shutdown, ngừng cấp công việc mới và thu nhận kết quả dừng.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime / executor
    participant W as Background worker
    participant Q as Work queue
    A->>R: Tạo worker và cấu hình
    R->>W: Khởi chạy thread/task
    W->>Q: Chờ công việc
    A->>R: Đăng ký worker sẵn sàng
    loop Khi có công việc
        A->>Q: Đưa job vào queue
        Q-->>W: Worker nhận job
        W->>W: Xử lý và ghi kết quả
    end
    A->>R: Yêu cầu dừng
    R->>W: Phát tín hiệu cancellation
    W-->>R: Xác nhận đã dừng
~~~

Tạo thread thành công không có nghĩa worker đã sẵn sàng xử lý công việc. Nó có thể chưa được OS lập lịch, đang khởi tạo thread-local state hoặc chưa kết nối tới phụ thuộc. Nếu readiness phụ thuộc worker, cần một tín hiệu sẵn sàng riêng.

## 8. Worker thread, thread pool và task scheduler

Có ba cách tổ chức thường gặp:

### 8.1. Một thread chuyên trách

Một worker chuyên trách có vòng lặp chờ queue hoặc sự kiện. Cách này phù hợp với một luồng công việc dài hạn, tuần tự hoặc có trạng thái riêng. Cần tránh để worker bị chặn vô hạn mà không có cơ chế đánh thức và dừng.

### 8.2. Thread pool

Thread pool tạo trước một số worker rồi phân phối nhiều job lên chúng. Lợi ích là giảm chi phí tạo/hủy thread liên tục và kiểm soát số lượng luồng. Pool cần giới hạn queue, số worker, thời gian chờ và cách xử lý job lỗi.

### 8.3. Task scheduler hoặc event loop

Runtime có thể dùng một hoặc một số thread để luân phiên nhiều task. Task có thể nhường quyền khi chờ I/O hoặc timer. Cách này không cần một OS thread cho mỗi task, nhưng một tác vụ chặn lâu trên event loop có thể làm trì hoãn các tác vụ khác.

| Cơ chế | Phù hợp | Rủi ro chính |
| --- | --- | --- |
| Thread chuyên trách | Worker có vòng đời hoặc trạng thái riêng, cần chờ sự kiện liên tục. | Tốn stack/tài nguyên; shutdown cần đánh thức và join. |
| Thread pool | Nhiều job ngắn hoặc vừa, có thể xử lý song song. | Queue tăng không giới hạn, starvation, tranh chấp. |
| Event loop/task scheduler | Nhiều tác vụ I/O hoặc tác vụ có thể nhường quyền. | Blocking call làm nghẽn loop; lỗi task cần được quan sát. |
| Worker process | Cần cô lập crash, quyền hoặc tài nguyên. | IPC, serialization và giám sát vòng đời phức tạp. |

Không nên chọn thread pool chỉ vì “nhiều thread nhanh hơn”. Cần đo tỷ lệ CPU/I/O, độ dài job, mức đồng thời và tài nguyên thực tế.

## 9. Tài nguyên và dữ liệu được chia sẻ với luồng nền

Các thread trong cùng process thường truy cập cùng heap và tài nguyên process. Điều này thuận tiện nhưng tạo ra vấn đề đồng bộ và lifetime.

Những tài nguyên cần quản lý:

- **Dữ liệu chia sẻ:** cấu trúc, cache, trạng thái cấu hình và đối tượng.
- **Queue và buffer:** quyền sở hữu phần tử, giới hạn kích thước, cách backpressure.
- **Handle và kết nối:** ai đóng, ai được phép dùng, có thể dùng đồng thời hay không.
- **Thread-local state:** allocator cache, context, tracing span và trạng thái riêng worker.
- **Lock và condition:** thứ tự khóa, timeout, tín hiệu và điều kiện thoát.
- **Tài nguyên ngoài process:** file, database transaction, message broker và side effect từ xa.

Một lỗi phổ biến là main thread giải phóng đối tượng trong khi worker vẫn giữ tham chiếu. Khi đó, worker có thể truy cập vùng nhớ không còn hợp lệ hoặc làm việc với trạng thái đã bị thay thế.

### 9.1. Ownership rõ ràng

Mỗi công việc nên có quy ước:

- Ai tạo dữ liệu?
- Ai sở hữu dữ liệu trong khi job chờ?
- Khi worker nhận job, quyền sở hữu có chuyển sang worker không?
- Nếu job bị hủy, ai giải phóng buffer?
- Nếu worker lỗi giữa chừng, kết quả một phần được xử lý thế nào?
- Khi shutdown, ai bảo đảm không còn tham chiếu tới tài nguyên sẽ bị thu hồi?

Có thể dùng immutable data, message passing, ownership transfer, reference counting hoặc khóa. Không có một cách duy nhất phù hợp mọi runtime; điều quan trọng là quy tắc phải rõ và được thực thi nhất quán.

## 10. Cancellation: yêu cầu dừng không có nghĩa thread tự biến mất

Một worker thường cần cơ chế dừng có kiểm soát. **Cancellation** có thể là yêu cầu hợp tác: supervisor đặt cờ, phát tín hiệu, hủy token hoặc đánh thức worker để nó tự kết thúc tại điểm an toàn.

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: worker ready
    Running --> StopRequested: nhận yêu cầu dừng
    StopRequested --> Draining: ngừng nhận job mới
    Draining --> Cleaning: hoàn tất hoặc hủy job đang xử lý
    Cleaning --> Stopped: giải phóng tài nguyên
    Running --> Failed: lỗi không xử lý được
    Failed --> Stopped: supervisor thu hồi
    Stopped --> [*]
~~~

Một số nguyên tắc:

1. **Dừng nhận việc mới:** tránh queue tiếp tục tăng khi worker chuẩn bị thoát.
2. **Đánh thức worker đang chờ:** nếu worker đang block trên queue hoặc condition, gửi tín hiệu phù hợp để nó kiểm tra cancellation.
3. **Xác định chính sách job đang chạy:** hoàn tất, checkpoint, hủy hoặc để timeout.
4. **Dọn tài nguyên:** đóng handle, flush dữ liệu cần thiết, giải phóng buffer và bỏ đăng ký.
5. **Xác nhận kết thúc:** supervisor chờ worker dừng trong thời hạn quy định.

Không phải runtime nào cũng hỗ trợ cưỡng bức dừng thread an toàn. Dừng thread tại một lệnh bất kỳ có thể để khóa bị giữ, dữ liệu dở dang hoặc invariant bị phá vỡ. Vì vậy, cancellation hợp tác thường dễ kiểm soát hơn.

## 11. Graceful shutdown: thứ tự dừng quan trọng

Một quy trình shutdown thường gồm:

1. Chuyển ứng dụng sang trạng thái ngừng nhận công việc mới.
2. Ngừng timer, scheduler hoặc nguồn phát job mới.
3. Báo cancellation cho worker.
4. Drain queue hoặc áp dụng chính sách bỏ/hoãn job.
5. Chờ worker hoàn tất trong giới hạn thời gian.
6. Đóng tài nguyên dùng chung sau khi worker không còn truy cập.
7. Flush dữ liệu cần thiết, ghi trạng thái cuối và kết thúc process.

~~~mermaid
flowchart TD
    A["Shutdown requested"]
    B["Ngừng nhận request/job mới"]
    C["Dừng timer và producer"]
    D["Phát cancellation"]
    E["Drain hoặc hủy job theo policy"]
    F["Join / wait worker có timeout"]
    G["Đóng queue, pool và handle"]
    H["Flush dữ liệu cần thiết"]
    I["Process exit"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

Thứ tự có thể khác nếu một dịch vụ cần hoạt động để worker hoàn tất. Ví dụ, logger phải còn sẵn sàng trong khi worker ghi log cuối; kết nối database cần được giữ tới khi transaction được commit hoặc rollback. Vì vậy, shutdown nên đi theo **đồ thị phụ thuộc ngược** của các dịch vụ, không chỉ gọi mọi hàm stop tùy ý.

### 11.1. Drain hay cancel?

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| **Drain** | Không nhận job mới, tiếp tục xử lý job đã nhận/đang chờ tới khi hết hoặc hết deadline. | Công việc quan trọng cần hoàn tất và có giới hạn thời gian. |
| **Cancel pending** | Hủy các job chưa bắt đầu; xử lý job đang chạy theo quy tắc riêng. | Queue lớn, job cũ không còn giá trị hoặc có thể tạo lại. |
| **Cancel all cooperatively** | Yêu cầu cả job đang chạy dừng ở điểm an toàn. | Shutdown cần nhanh, job có thể checkpoint/rollback. |
| **Persist and resume** | Lưu trạng thái job để worker khác tiếp tục sau restart. | Công việc dài, có giá trị và cần chịu lỗi process. |
| **Best-effort stop** | Dừng nhanh, chấp nhận mất công việc phụ. | Telemetry hoặc tác vụ không thiết yếu, đã được phép bỏ. |

Không nên drain vô hạn. Nếu queue có tốc độ nhận cao hơn tốc độ xử lý, hoặc job bị kẹt, shutdown có thể không bao giờ kết thúc. Cần deadline, giới hạn queue và báo cáo số job còn lại.

## 12. Background thread có thể giữ process sống như thế nào?

Vòng đời process chịu ảnh hưởng bởi các quy tắc của OS, runtime và host. Một số runtime có khái niệm foreground/background thread; một số không. Một process native thường tồn tại cho tới khi thread/process termination theo cơ chế của OS hoặc ứng dụng gọi exit/terminate.

Hãy phân biệt các câu hỏi:

- **Thread còn chạy không?** Đây là trạng thái của luồng.
- **Process còn tồn tại không?** Đây là trạng thái process theo OS.
- **Runtime có chờ thread đó khi kết thúc không?** Đây là quy tắc của runtime/host.
- **Ứng dụng có chủ động chờ worker không?** Đây là logic shutdown.
- **Worker có thể tiếp tục sau khi parent process kết thúc không?** Chỉ có thể nếu nó là process riêng và chính sách hệ thống cho phép.

### 12.1. Một tình huống minh họa

Giả sử main thread hoàn thành công việc và trả về, nhưng worker thread đang ghi buffer:

- Trong runtime có foreground/background semantics, nếu worker được đánh dấu background thì runtime có thể không chờ nó; dữ liệu chưa flush có thể mất.
- Nếu worker là thread thông thường trong một ứng dụng native, process có thể vẫn còn sống khi thread đó chạy, tùy cách chương trình kết thúc.
- Nếu ứng dụng gọi hàm kết thúc process ngay lập tức, các thread trong process có thể bị dừng và cleanup của worker không chạy.
- Nếu worker chạy trong process riêng do supervisor quản lý, worker có thể tiếp tục hoặc bị dừng theo chính sách supervisor.

Vì thế, **đừng dùng cờ background như cơ chế bảo đảm lưu dữ liệu hoặc shutdown**. Nếu công việc cần hoàn tất, phải có giao thức chờ, flush hoặc persist rõ ràng.

## 13. Lỗi của worker và cách giám sát

Luồng nền có thể lỗi trong khi luồng chính vẫn hoạt động. Nếu không có cơ chế giám sát, ứng dụng có thể ở trạng thái tưởng như khỏe nhưng một dịch vụ thiết yếu đã ngừng.

Một worker cần xác định:

- Những lỗi nào được xử lý ngay tại job?
- Lỗi nào làm worker dừng?
- Worker có được restart không?
- Job lỗi có retry không, và có giới hạn/backoff không?
- Có cần đưa job vào dead-letter queue?
- Supervisor báo trạng thái DEGRADED hay process phải dừng?
- Có nguy cơ nhiều worker cùng restart liên tục không?

### 13.1. Worker supervisor

Một supervisor có thể theo dõi trạng thái worker và quyết định restart:

~~~mermaid
flowchart TD
    S["Supervisor"]
    W["Worker"]
    Q["Job queue"]
    S -->|"start / monitor"| W
    Q --> W
    W -->|"healthy / heartbeat"| S
    W -->|"failure / exit"| S
    S --> D{"Restart policy cho phép?"}
    D -->|"Có"| R["Backoff rồi tạo worker mới"]
    R --> W
    D -->|"Không"| X["Báo degraded hoặc dừng service"]
~~~

Restart worker không tự động khôi phục job đang xử lý. Cần xác định job có được retry, có idempotent không, transaction đã commit chưa và side effect bên ngoài đã xảy ra tới đâu. Nếu không có mã định danh và cơ chế chống lặp, retry có thể tạo giao dịch trùng.

### 13.2. Heartbeat không chứng minh worker đang làm việc đúng

Heartbeat chỉ chứng minh worker còn có thể gửi tín hiệu ở một mức nào đó. Nó không đảm bảo queue được xử lý, job không bị treo, hoặc kết quả chính xác. Cần kết hợp heartbeat với:

- Thời điểm job gần nhất hoàn thành.
- Queue depth và tuổi của job cũ nhất.
- Tỷ lệ job thành công/thất bại.
- Thời gian xử lý và timeout.
- Số worker active, idle, blocked hoặc restarting.

## 14. Đồng bộ, race condition và deadlock

Vì thread nền có thể chạy đồng thời với thread chính, việc chia sẻ dữ liệu cần có quy tắc đồng bộ.

### 14.1. Race condition

Hai luồng cùng đọc/ghi một trạng thái mà không có đồng bộ phù hợp có thể tạo kết quả phụ thuộc thời điểm. Ví dụ, main thread đặt cờ shutdown trong khi worker kiểm tra cờ và lấy job mới. Nếu thao tác không được đồng bộ theo mô hình bộ nhớ của runtime/OS, worker có thể không quan sát được cập nhật đúng lúc hoặc trạng thái bị đọc dở dang.

### 14.2. Deadlock

Worker giữ khóa A và chờ khóa B, trong khi main thread giữ B và chờ A. Cả hai không thể tiến triển. Shutdown cũng có thể deadlock nếu main thread giữ khóa rồi join worker, trong khi worker cần khóa đó để kết thúc.

**Không join worker khi đang giữ khóa mà worker cần để hoàn tất.** Nên thiết kế thứ tự khóa nhất quán và tránh gọi callback không kiểm soát khi giữ lock.

### 14.3. Dữ liệu có vòng đời ngắn

Main thread có thể giải phóng queue hoặc context trước khi worker xử lý xong. Dùng ownership transfer, reference counting, immutable snapshot hoặc join trước khi giải phóng là những cách có thể áp dụng.

### 14.4. Callback sau shutdown

Một timer hoặc I/O callback có thể đến sau khi ứng dụng bắt đầu shutdown. Cần hủy đăng ký, dùng generation/token để bỏ callback cũ hoặc bảo đảm đối tượng đích còn tồn tại tới khi callback được drain.

## 15. Tác động hiệu năng của luồng nền

Luồng nền không miễn phí. Nó có thể làm tăng:

- **CPU usage:** worker tính toán cạnh tranh với request hoặc giao diện chính.
- **Memory footprint:** mỗi OS thread thường cần stack và trạng thái; task/queue cũng giữ dữ liệu.
- **Context switching:** quá nhiều thread gây chi phí chuyển đổi và cache disruption.
- **Lock contention:** nhiều worker tranh cùng dữ liệu hoặc allocator.
- **I/O pressure:** tác vụ nền đọc/ghi có thể làm chậm công việc tương tác.
- **Latency tail:** worker chiếm CPU hoặc khóa đúng lúc request cần tài nguyên.
- **Power usage:** tác vụ định kỳ quá thường xuyên ngăn hệ thống vào trạng thái tiết kiệm năng lượng.

Cần đo cả hệ thống thay vì chỉ đo thời gian job nền. Một worker làm xong nhanh hơn nhưng khiến p99 của request chính tăng mạnh có thể là thiết kế kém.

| Chỉ số | Câu hỏi |
| --- | --- |
| CPU theo thread/process | Worker có cạnh tranh CPU với luồng chính không? |
| Queue depth và queue age | Công việc có tích tụ nhanh hơn khả năng xử lý không? |
| Job duration / throughput | Worker xử lý được bao nhiêu việc và mất bao lâu? |
| Lock wait / blocked time | Worker có bị tranh chấp hoặc chặn lâu không? |
| Memory / stack / buffer | Số worker và queue có vượt ngân sách không? |
| Shutdown duration | Worker có làm trì hoãn kết thúc process không? |
| Error/retry/restart rate | Worker có đang thất bại lặp lại hoặc tạo tải retry không? |

## 16. Ví dụ theo bối cảnh ứng dụng

### 16.1. Dịch vụ server

Một API service dùng worker pool để gửi email và tạo báo cáo sau khi request được xác nhận. Request chính ghi job vào queue bền vững rồi trả về; worker lấy job và thực hiện. Khi shutdown, service ngừng nhận request mới, ngừng producer, drain queue trong deadline, sau đó dừng worker.

Điểm cần chú ý: nếu queue chỉ nằm trong RAM, process crash có thể làm mất job. Nếu job được persist, worker có thể tiếp tục sau restart nhưng phải xử lý giao nhận ít nhất một lần và idempotency.

### 16.2. Ứng dụng desktop

Main/UI thread xử lý input và vẽ giao diện. Worker thread đọc tệp lớn hoặc lập chỉ mục. Kết quả được gửi về UI qua message queue; worker không nên sửa trực tiếp widget nếu framework yêu cầu thao tác UI trên main thread.

Khi người dùng đóng ứng dụng, UI gửi cancellation, worker dừng hoặc checkpoint, rồi ứng dụng chờ trong giới hạn hợp lý. Nếu worker không thể dừng, giao diện cần có chính sách rõ thay vì treo vô hạn.

### 16.3. Công cụ dòng lệnh

CLI có một worker nền để ghi log hoặc tải dữ liệu. Khi lệnh chính hoàn thành, nếu log cần được bảo toàn, chương trình phải flush và chờ worker. Nếu log chỉ là best-effort, có thể bỏ một phần khi shutdown nhanh, nhưng điều đó cần được chấp nhận rõ.

### 16.4. Trình duyệt hoặc runtime nhúng

Host có thể có thread riêng cho rendering, I/O, garbage collection, compilation hoặc task dispatch. Plugin/extension gửi task tới host executor thay vì tự tạo thread không giới hạn. Host kiểm soát quyền và vòng đời; khi tab, document hoặc plugin bị hủy, task cần được cancel hoặc bỏ kết quả nếu context đã hết hiệu lực.

### 16.5. Hệ thống nhúng

Một thiết bị có thể có task nền đọc cảm biến, ghi dữ liệu và giám sát watchdog. Không nhất thiết mọi task là OS thread; chúng có thể là task của RTOS hoặc vòng lặp sự kiện. Khi shutdown hoặc chuyển chế độ nguồn, cần dừng producer, hoàn tất thao tác lưu trữ quan trọng và đặt phần cứng về trạng thái an toàn.

## 17. Mẫu thiết kế worker có vòng đời rõ ràng

Giả mã sau mô tả một worker nền có queue, tín hiệu dừng và quy tắc cleanup:

~~~text
function worker_loop(context):
    register_worker(context)
    signal_worker_ready()

    while true:
        item = wait_for_item_or_stop(context.queue, context.stop_signal)

        if item indicates stop:
            break

        try:
            result = process_item(item)
            record_success(item, result)
        catch error:
            record_failure(item, error)
            apply_retry_or_dead_letter_policy(item, error)

    stop_accepting_worker_local_tasks()
    flush_required_output(context)
    release_worker_resources(context)
    signal_worker_stopped()
~~~

Supervisor tương ứng:

~~~text
function shutdown_worker_system(system, deadline):
    system.stop_accepting_new_jobs()
    system.stop_periodic_producers()
    system.request_worker_cancellation()

    while system.has_pending_required_work():
        if deadline_expired(deadline):
            persist_remaining_work_if_supported()
            break
        wait_for_progress()

    for worker in system.workers:
        wait_until_stopped(worker, deadline)

    close_shared_resources_after_workers_stop()
    publish_shutdown_result()
~~~

Đây là giả mã trung lập, không quy định API của ngôn ngữ hoặc OS. Trong triển khai thực tế, cần bảo đảm wait có thể được đánh thức, lỗi không làm mất tín hiệu dừng, deadline dùng monotonic clock và cleanup không giải phóng tài nguyên worker vẫn sử dụng.

## 18. Các anti-pattern cần tránh

- **Fire-and-forget cho công việc quan trọng:** tạo task rồi bỏ tham chiếu, không theo dõi lỗi hoặc kết quả.
- **Thread không có chủ sở hữu:** không ai biết ai dừng, join hoặc giải phóng dữ liệu worker dùng.
- **Queue không giới hạn:** khi producer nhanh hơn consumer, bộ nhớ tăng cho tới khi process gặp sự cố.
- **Dùng sleep để điều phối:** chờ một khoảng thời gian cố định thay vì dùng event, condition hoặc completion signal.
- **Kill thread tùy tiện:** dừng tại thời điểm bất kỳ làm hỏng invariant hoặc để khóa bị giữ.
- **Shutdown bằng cách kết thúc process ngay:** bỏ qua flush, transaction và cleanup cần thiết.
- **Retry không giới hạn:** tạo vòng lặp tải khi downstream đang lỗi.
- **Worker giữ khóa trong lúc chờ I/O:** làm các luồng khác bị chặn không cần thiết.
- **Một thread cho mỗi job không giới hạn:** dễ cạn stack, handle và scheduler capacity.
- **Nhầm background với low priority:** hạ ưu tiên không giải quyết ownership, cancellation hoặc resource limits.

## 19. Ghi nhớ

Luồng phục vụ nền cho phép chương trình thực hiện công việc phụ hoặc công việc dài hạn mà không buộc đường tương tác chính phải chờ. Nhưng một worker vẫn là thành phần có vòng đời, trạng thái và tài nguyên. Nó có thể giữ process sống, cạnh tranh CPU, giữ khóa, truy cập dữ liệu sau khi main thread bắt đầu shutdown hoặc bị dừng đột ngột khi process kết thúc.

Khi thiết kế luồng nền, hãy trả lời rõ:

1. **Ai sở hữu worker?** Thread, task hay process riêng; ai tạo và giám sát?
2. **Điều gì giữ chương trình sống?** Ngữ nghĩa foreground/background của runtime, thread còn chạy hay supervisor?
3. **Worker được dùng tài nguyên nào?** Queue, buffer, handle, kết nối, lock và dữ liệu chia sẻ.
4. **Dừng như thế nào?** Ngừng nhận việc, cancellation, drain, timeout, join và cleanup.
5. **Nếu worker lỗi thì sao?** Retry, restart, dead-letter, degraded state hay dừng process?
6. **Đo tác động ở đâu?** Queue, latency, CPU, RAM, lock wait, lỗi và thời gian shutdown.

Nguyên tắc cốt lõi là **công việc nền phải có chính sách vòng đời tường minh**. Tên “background” không thay thế cho quyền sở hữu, đồng bộ, giám sát và shutdown an toàn. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
