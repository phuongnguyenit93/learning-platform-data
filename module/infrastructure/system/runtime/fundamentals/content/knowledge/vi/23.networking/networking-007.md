# I/O mạng chặn, không chặn và tích hợp với bộ lập lịch

Một chương trình mạng thường phải chờ socket có dữ liệu, chờ buffer gửi có chỗ trống, chờ kết nối được thiết lập hoặc chờ thao tác I/O hoàn tất. Với **blocking I/O**, đơn vị thực thi gọi thao tác có thể bị giữ lại trong lúc chờ. Với **non-blocking I/O**, lời gọi trả về khi hiện tại chưa thể tiến triển; runtime có thể đăng ký chờ sự kiện rồi tiếp tục khi socket sẵn sàng. Cách tổ chức này ảnh hưởng tới số kết nối có thể phục vụ, mức sử dụng worker, độ trễ và cách scheduler phân phối công việc.

Non-blocking I/O không tự động làm chương trình nhanh hơn. Runtime vẫn phải quản lý trạng thái kết nối, buffer, partial read/write, timeout, lỗi và thứ tự xử lý. Một event loop bị chặn bởi lời gọi đồng bộ khác vẫn có thể làm mọi kết nối trên loop đó chậm đi; một worker pool quá nhỏ cũng có thể bị cạn nếu worker bị giữ trong các lời gọi blocking.

Bài học thuộc chương **Mạng** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho socket, server, client, event loop, worker pool, tác vụ hệ điều hành và user-level task; API cụ thể phụ thuộc nền tảng.

## 1. Vì sao I/O mạng cần phối hợp với scheduler?

Một request mạng có thể phải chờ:

- Socket có dữ liệu để đọc.
- Buffer gửi có thể nhận thêm byte.
- Kết nối TCP hoàn tất.
- DNS phân giải tên máy chủ.
- TLS handshake hoặc xác thực.
- Dịch vụ phía xa phản hồi.

Trong thời gian chờ, CPU thường không có công việc hữu ích để làm cho chính thao tác đó. Runtime có thể để OS thread bị block, suspend một user-level task, đăng ký socket với cơ chế theo dõi sự kiện của hệ điều hành hoặc submit operation để nhận completion sau.

Scheduler cần biết công việc nào đang runnable, công việc nào đang chờ I/O và điều kiện nào sẽ làm công việc đó sẵn sàng trở lại.

## 2. Blocking I/O

Với **blocking I/O**, lời gọi read/recv/accept/connect hoặc write/send có thể chờ cho tới khi có tiến triển, hoàn tất hoặc gặp lỗi/timeout theo cấu hình.

```text
connection = accept(server_socket)  // có thể chờ client
data = recv(connection, buffer)     // có thể chờ dữ liệu
send(connection, response)          // có thể chờ buffer gửi
```

Trong mô hình OS thread truyền thống, thread gọi có thể bị block. Scheduler hệ điều hành không chạy tiếp đoạn code của thread đó cho tới khi nó được đánh thức.

### 2.1. Ưu điểm

- Luồng điều khiển tuần tự, dễ đọc và theo dõi.
- Phù hợp với công cụ, client nhỏ, tác vụ ít kết nối hoặc worker chuyên dụng.
- Dễ tích hợp thư viện chỉ cung cấp API blocking.
- Có thể đơn giản hóa quản lý state machine của từng request.

### 2.2. Đánh đổi

- Mỗi kết nối hoặc thao tác đang chờ có thể giữ một OS thread.
- Thread stack, scheduler bookkeeping và context switch tạo overhead.
- Nhiều kết nối idle có thể giữ nhiều thread dù không có công việc.
- Worker pool có thể hết chỗ nếu nhiều worker cùng block.
- Giữ lock trong lúc I/O block có thể chặn các công việc không liên quan.

Blocking I/O không phải lựa chọn sai. Với số kết nối vừa phải hoặc tác vụ nền ít, nó có thể đơn giản và hiệu quả. Vấn đề xuất hiện khi số đơn vị chờ vượt khả năng duy trì thread hoặc khi một thread bị block làm tắc các công việc khác.

## 3. Non-blocking I/O

Với **non-blocking I/O**, thao tác không chờ vô hạn khi hiện tại chưa thể tiến triển. Nếu socket chưa có dữ liệu, read có thể trả would-block/try-again. Nếu send buffer chưa có chỗ, write có thể trả trạng thái tương tự.

```text
result = recv_nonblocking(socket, buffer)

if result.bytes_read > 0:
    process_received_bytes(buffer, result.bytes_read)
else if result.would_block:
    register_read_interest(socket)
else if result.eof:
    close_or_finish_connection()
else:
    handle_network_error(result.error)
```

Caller không nên lặp liên tục khi nhận would-block. Nó cần đăng ký chờ readiness hoặc dùng cơ chế chờ phù hợp, rồi tiếp tục khi có khả năng tiến triển.

### 3.1. Non-blocking không có nghĩa thao tác luôn thành công ngay

Kết quả vẫn có thể là partial read/write, would-block, EOF, lỗi kết nối, interrupted operation hoặc trạng thái timeout/cancellation. Caller phải quản lý dữ liệu chưa chuyển và trạng thái operation.

### 3.2. Polling liên tục không phải event-driven I/O

Gọi recv non-blocking liên tục cho tới khi có dữ liệu là busy polling. Nó tránh block thread nhưng có thể chiếm CPU gần như toàn thời gian.

Event-driven I/O đăng ký interest với hệ điều hành/runtime rồi chờ hoặc làm việc khác cho tới khi có notification. Cách này thường phù hợp hơn khi nhiều kết nối phần lớn đang idle.

## 4. Blocking, non-blocking và asynchronous

Các thuật ngữ có liên quan nhưng không đồng nghĩa:

| Khái niệm | Hành vi của caller | Cách nhận biết tiến triển |
| --- | --- | --- |
| Blocking I/O | Lời gọi có thể giữ thread cho tới khi có kết quả/tiến triển | Lời gọi trả về khi có trạng thái |
| Non-blocking I/O | Lời gọi trả ngay nếu chưa thể tiến triển | Caller nhận would-block rồi chờ readiness |
| Asynchronous I/O | Caller submit operation và nhận kết quả sau | Completion callback, queue, event hoặc future |
| Event-driven I/O | Runtime nhận notification khi điều kiện thay đổi | Handler được đưa vào hàng đợi runnable |

Non-blocking socket thường kết hợp với readiness notification. Một số API bất đồng bộ dùng completion notification, trong đó hệ điều hành thực hiện operation đã submit và báo kết quả sau.

Một event loop đơn luồng có thể quản lý nhiều thao tác bất đồng bộ; callback được chạy lần lượt chứ không nhất thiết song song. Asynchronous nói về việc tách submit khỏi completion, concurrency nói về các công việc có vòng đời chồng lấn, còn parallelism nói về thực thi đồng thời trên nhiều đơn vị xử lý.

## 5. Readiness và completion: hai mô hình notification

### 5.1. Readiness notification

Readiness báo rằng một thao tác trên socket có thể tiến triển mà không block ngay tại thời điểm kiểm tra:

- Socket readable: có thể có byte để đọc, EOF hoặc trạng thái lỗi cần xử lý.
- Socket writable: có thể gửi thêm byte hoặc trạng thái kết nối đã thay đổi.
- Listening socket readable: có thể có kết nối đang chờ accept.

Readiness không nói toàn bộ message đã tới hoặc toàn bộ payload có thể gửi trong một lần.

### 5.2. Completion notification

Completion báo operation đã submit trước đó đã hoàn tất hoặc có kết quả. Completion record có thể chứa số byte, trạng thái và mã lỗi.

```text
submit_receive(socket, buffer, operation_id)
... runtime làm công việc khác ...
completion:
    operation_id
    bytes_received
    status
```

Với completion I/O, caller xử lý kết quả của operation đã submit và quyết định có đăng ký operation tiếp theo không.

### 5.3. So sánh

| Thuộc tính | Readiness | Completion |
| --- | --- | --- |
| Notification báo gì? | Có thể thử thao tác | Operation đã có kết quả |
| Ai thực hiện read/write? | Thường là handler sau notification | OS/runtime thực hiện operation đã submit |
| Caller cần làm gì? | Thử I/O, xử lý partial/would-block | Lấy completion result và xử lý byte/error |
| Ví dụ cơ chế | select, poll, epoll, kqueue | Completion port/queue hoặc async I/O API |

Không được trộn hai mô hình. Nếu API báo readiness, vẫn cần thực hiện I/O. Nếu API báo completion, cần tiêu thụ đúng completion record và tuân thủ vòng đời buffer.

## 6. Event loop và ready queue

Một **event loop** quản lý nhiều handle và chờ sự kiện từ hệ điều hành. Khi có sự kiện, nó xác định connection/handler tương ứng và đưa công việc vào hàng đợi để xử lý.

```mermaid
flowchart TD
    A["Event loop chờ socket events"] --> B["OS báo readable/writable/error"]
    B --> C["Xác định connection và trạng thái"]
    C --> D["Đưa handler/task vào ready queue"]
    D --> E["Scheduler chọn công việc"]
    E --> F["Handler thực hiện I/O non-blocking"]
    F --> G{"Có thể tiến triển tiếp?"}
    G -->|Có| F
    G -->|Would-block| H["Đăng ký interest và chờ"]
    H --> A
    G -->|Hoàn tất/lỗi/EOF| I["Cập nhật state và cleanup"]
```

Event loop có thể chạy trên một thread hoặc được phân vùng qua nhiều loop. Trong một loop đơn luồng, handler cần trả quyền điều khiển nhanh để loop tiếp tục nhận event và dispatch công việc khác.

### 6.1. Handler dài làm nghẽn event loop

Nếu handler thực hiện tính toán CPU lâu hoặc gọi API blocking, event loop không thể xử lý event khác trong lúc đó:

- Socket khác đã readable nhưng handler chưa được chạy.
- Timer và timeout bị xử lý trễ.
- Completion queue tích tụ.
- Tail latency tăng dù mạng phía dưới đã có dữ liệu.

Có thể chia nhỏ công việc, yield về loop hoặc chuyển phần CPU/blocking sang executor phù hợp.

## 7. Cơ chế theo dõi socket của hệ điều hành

| Cơ chế/API | Mô hình khái quát | Ghi chú |
| --- | --- | --- |
| select | Read/write/exception sets | Có giới hạn và chi phí kiểm tra tập handle tùy nền tảng |
| poll | Danh sách handle và event interest | Không dùng fixed bitset như select |
| epoll | Theo dõi tập handle trên Linux | Có level-triggered và edge-triggered |
| kqueue | Event notification trên BSD/macOS và hệ liên quan | Theo dõi socket và nhiều loại event khác |
| IOCP | Completion notification trên Windows | Worker lấy completion packet từ port |
| Async I/O API khác | Readiness hoặc completion tùy API | Cần đọc semantics và yêu cầu buffer/lifetime |

Runtime thường che giấu khác biệt qua abstraction chung, nhưng abstraction không loại bỏ mọi khác biệt về semantics, giới hạn handle và cancellation.

### 7.1. Level-triggered và edge-triggered

- **Level-triggered:** điều kiện ready còn đúng thì event mechanism có thể tiếp tục báo. Handler có thể xử lý một phần rồi chờ event tiếp theo, tùy API.
- **Edge-triggered:** thông báo tập trung vào lúc trạng thái chuyển sang ready. Handler thường phải drain dữ liệu tới khi would-block để không bỏ sót phần còn lại.

Với edge-triggered, nếu handler chỉ đọc một chunk rồi quay lại chờ mà không drain, có thể không nhận thêm edge mới dù dữ liệu vẫn còn trong socket.

## 8. Scheduler tích hợp với I/O như thế nào?

Khi một task chờ mạng:

1. Task bắt đầu thao tác I/O hoặc đăng ký interest.
2. Runtime lưu continuation/state cần thiết.
3. Task chuyển sang Waiting/Suspended.
4. Worker được giải phóng để chạy task khác.
5. Khi event/completion đến, runtime xác định task liên quan.
6. Task được đưa lại vào runnable queue.
7. Scheduler dispatch task khi worker/CPU phù hợp rảnh.

```mermaid
sequenceDiagram
    participant T as Network task
    participant R as Runtime
    participant OS as OS I/O subsystem
    participant S as Scheduler
    participant W as Worker
    T->>R: Đăng ký receive
    R->>OS: Register socket / submit I/O
    R->>S: Suspend task
    S->>W: Chạy task khác
    OS-->>R: Readiness hoặc completion
    R->>S: Đưa task vào runnable queue
    S->>W: Dispatch khi worker rảnh
    W->>T: Tiếp tục xử lý
```

### 8.1. OS thread và user-level task

Nếu một OS thread gọi blocking recv, thread đó bị block. Nếu một user-level task gọi API async và suspend đúng cách, runtime có thể giữ trạng thái task nhưng giải phóng worker để chạy task khác.

Một số runtime cung cấp API trông giống blocking nhưng bên dưới được triển khai bằng coroutine/fiber và non-blocking I/O. Khi đó task có thể suspend mà không block OS thread. Cần phân biệt semantics ở tầng task với hành vi thực tế ở tầng thread.

### 8.2. Không block event loop thread

Một lời gọi blocking trong event loop có thể làm đứng toàn bộ loop. Nếu thư viện chỉ có API blocking, có thể offload sang worker pool riêng. Pool đó cũng cần giới hạn kích thước và hàng đợi để tránh cạn thread hoặc tăng memory.

## 9. Thread-per-connection và event-driven server

### 9.1. Thread-per-connection

Mỗi connection hoặc nhóm connection được gán cho một OS thread. Code có thể dùng blocking read/write tuần tự.

Ưu điểm là mô hình đơn giản, stack và trạng thái call tự nhiên, dễ tích hợp thư viện blocking. Đánh đổi là nhiều connection idle vẫn giữ nhiều thread, làm tăng memory và scheduler overhead; mô hình khó mở rộng khi số kết nối rất lớn.

### 9.2. Event-driven server

Một số event loop quản lý nhiều connection bằng non-blocking I/O. Chỉ connection có event mới được xử lý; task chờ không cần giữ một OS thread riêng.

Ưu điểm là phục vụ nhiều connection idle với ít worker hơn. Đánh đổi là phải quản lý state machine và buffer rõ ràng, tránh block loop, xử lý partial I/O và cancellation cẩn thận.

### 9.3. Mô hình lai

Một hệ thống có thể dùng event loop cho network I/O, worker pool cho CPU-bound work và pool riêng cho thư viện blocking. Mô hình lai thường thực tế hơn việc ép mọi công việc vào một loại executor.

## 10. Accept, connect, DNS và TLS

### 10.1. Non-blocking accept

Listening socket có thể được đăng ký readable. Khi có connection chờ, event loop nhận notification và gọi accept non-blocking để lấy connection mới. Một notification có thể tương ứng nhiều connection đang chờ; handler có thể accept nhiều lần tới khi API báo would-block, tùy event model và chính sách fairness.

Nếu accept thất bại do lỗi tạm thời, cần phân loại lỗi và quyết định retry/backoff. Không để một lỗi lặp lại nóng làm chiếm event loop.

### 10.2. Non-blocking connect

Connect non-blocking có thể trả trạng thái đang tiến hành thay vì chờ handshake hoàn tất. Runtime đăng ký writable/error interest hoặc completion phù hợp, rồi kiểm tra kết quả cuối của connect bằng API được nền tảng quy định.

Socket writable sau khi bắt đầu connect không nhất thiết có nghĩa kết nối thành công; có thể cần truy vấn socket error/status để xác định kết quả.

### 10.3. DNS và TLS cũng có thể chặn

Một server dùng non-blocking socket nhưng gọi DNS resolver đồng bộ vẫn có thể block worker/event loop. TLS handshake cũng có thể cần nhiều lần đọc/ghi và có trạng thái chờ.

Để tránh chặn, dùng resolver bất đồng bộ hoặc executor riêng cho DNS; dùng TLS API hỗ trợ non-blocking/async; theo dõi trạng thái handshake và readiness cần thiết; đặt deadline xuyên suốt connect, DNS và TLS.

## 11. Partial read/write và state machine của connection

Non-blocking I/O thường chuyển dữ liệu theo từng phần. Một connection cần giữ trạng thái như socket, read buffer, write queue, offset đọc/ghi, protocol state, deadline và trạng thái đóng.

### 11.1. Read path

Khi readable:

1. Đọc tới khi would-block, EOF hoặc lỗi, theo API/event mode.
2. Cập nhật số byte thực tế vào read buffer.
3. Parse frame hoàn chỉnh.
4. Giữ lại phần frame chưa đủ.
5. Chuyển message hoàn chỉnh tới tầng xử lý.

### 11.2. Write path

Khi writable:

1. Lấy payload đầu write queue.
2. Gửi từ offset chưa chuyển.
3. Tăng offset theo số byte thực tế.
4. Khi payload đã gửi hết, bỏ khỏi queue.
5. Nếu queue rỗng, có thể bỏ writable interest để tránh nhận event liên tục.
6. Nếu would-block, giữ queue và chờ writable tiếp.

**Writable interest:** nhiều socket thường luôn có thể ghi ít nhất một lượng dữ liệu nhỏ. Nếu event loop luôn đăng ký writable dù không có dữ liệu chờ gửi, nó có thể nhận event liên tục và tiêu thụ CPU. Chỉ bật writable interest khi write queue có dữ liệu cần gửi.

## 12. Backpressure và giới hạn tài nguyên mạng

Non-blocking I/O cho phép nhiều connection chờ, nhưng mỗi connection vẫn có thể giữ socket/kernel buffers, read/write buffers, parser state, request context, timer và queue payload chưa gửi.

Nếu producer tạo dữ liệu nhanh hơn tốc độ gửi, write queue tăng liên tục. Nếu client gửi nhanh hơn server xử lý, read buffer hoặc request queue có thể tăng. Đây là áp lực ngược (backpressure).

Biện pháp:

- Giới hạn số connection và pending request.
- Đặt high-water/low-water mark cho read/write buffer.
- Tạm dừng đọc khi tầng xử lý phía sau quá tải.
- Giảm tốc hoặc từ chối producer khi queue đầy.
- Dùng semaphore để giới hạn tác vụ đang sử dụng downstream.
- Đặt idle timeout và request deadline.
- Giải phóng buffer sau khi dữ liệu đã được tiêu thụ hoặc gửi xong.

Backpressure giúp hệ thống không chuyển quá tải từ tầng này sang tầng khác.

## 13. Timeout, cancellation và đóng socket

Một thao tác mạng có thể chờ lâu do peer không phản hồi hoặc kết nối bị treo. Runtime thường cần connect timeout, read/write idle timeout, request deadline, cancellation khi client đóng kết nối và shutdown deadline cho server.

Timeout của caller không tự động hủy operation ở tầng OS. Nếu task đã submit async I/O, cancellation cần tuân theo API và completion cuối cùng vẫn có thể đến.

### 13.1. Đóng socket khi còn operation đang chạy

Đóng socket có thể làm operation chờ kết thúc hoặc trả lỗi, nhưng chi tiết phụ thuộc nền tảng và API. Tránh tái sử dụng operation context trước khi completion cũ được tiêu thụ; giải phóng buffer khi kernel vẫn có thể truy cập; hoặc để callback close và completion cùng cleanup một tài nguyên.

### 13.2. Graceful shutdown

Một server có thể ngừng accept connection mới, ngừng nhận request mới theo chính sách, cho request đang chạy hoàn tất trong grace period, drain write queue, hủy operation còn lại khi hết deadline, thu nhận completion cuối và cleanup handle/buffer.

## 14. Fairness và tránh một connection chiếm event loop

Một connection có thể liên tục readable hoặc có hàng đợi dữ liệu lớn. Nếu handler drain toàn bộ dữ liệu trong một lần, nó có thể chiếm event loop quá lâu và làm connection khác bị đói.

Một số runtime đặt budget:

- Tối đa số byte đọc trong một lượt.
- Tối đa số message xử lý mỗi lần dispatch.
- Tối đa thời gian CPU cho một handler.
- Sau budget, đưa task về ready queue để công việc khác có cơ hội chạy.

Với edge-triggered API, việc chia nhỏ cần được phối hợp với cách re-arm hoặc tự đưa connection vào runnable queue để không bỏ sót dữ liệu còn sẵn. Fairness không được đánh đổi bằng việc mất readiness state.

## 15. Lỗi mạng và retry

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Tạm thời/chưa sẵn sàng | Would-block, resource temporarily unavailable | Chờ readiness hoặc retry theo API |
| Kết nối | Reset, refused, unreachable | Phân loại retry, reconnect hoặc fail |
| Đóng có trật tự | EOF/peer half-close | Kết thúc hướng đọc; hướng ghi tùy giao thức |
| Timeout | Connect/read/write deadline | Hủy hoặc kết thúc request theo policy |
| Protocol | Frame sai, length vượt giới hạn | Từ chối, đóng hoặc báo lỗi giao thức |
| Resource exhaustion | Quá nhiều socket hoặc buffer | Backpressure, giảm tải, cleanup |

Retry không phải lúc nào cũng an toàn. Nếu request đã tới server và side effect đã xảy ra nhưng response bị mất, gửi lại có thể tạo tác vụ trùng. Dùng idempotency key, sequence number hoặc query trạng thái trước khi retry thao tác có side effect.

## 16. Ví dụ: server xử lý nhiều kết nối

Giả sử server có hàng chục nghìn client, phần lớn thời gian chờ dữ liệu. Mỗi request khi có dữ liệu cần parse, xác thực và gọi một dịch vụ backend.

### 16.1. Thread-per-connection

Mỗi client có thể giữ một thread đang chờ recv. Cách này đơn giản nhưng số thread và memory tăng theo connection count. Nếu backend call cũng blocking, thread tiếp tục bị giữ trong thời gian chờ backend.

### 16.2. Event loop và worker pool

Một hoặc nhiều event loop theo dõi socket bằng non-blocking I/O. Khi frame hoàn chỉnh:

1. Event loop parse đủ dữ liệu.
2. Đưa validation CPU-heavy hoặc blocking backend call sang worker pool phù hợp.
3. Worker hoàn tất và công bố kết quả.
4. Connection task được đưa lại vào runnable queue.
5. Event loop gửi response theo write queue, xử lý partial write.

```mermaid
flowchart TD
    A["Client sockets"] --> B["Non-blocking event loop"]
    B --> C["Readiness / parse frame"]
    C --> D["CPU worker pool"]
    C --> E["Blocking I/O pool nếu cần"]
    D --> F["Kết quả / continuation"]
    E --> F
    F --> G["Runnable connection task"]
    G --> B
    B --> H["Non-blocking write queue"]
    H --> A
```

### 16.3. Vì sao cần tách pool?

Nếu worker xử lý CPU bị giữ bởi blocking database call, task CPU khác phải chờ. Nếu event loop làm CPU-heavy parsing, mọi connection trên loop có thể chậm. Tách executor theo loại công việc giúp kiểm soát giới hạn và quan sát bottleneck.

## 17. Đo lường và chẩn đoán

| Chỉ số | Ý nghĩa |
| --- | --- |
| Active connections | Số connection đang mở |
| Pending I/O operations | Số thao tác đã đăng ký nhưng chưa terminal |
| Read/write readiness events | Số notification readable/writable |
| Bytes read/written | Lưu lượng thực tế |
| Partial I/O count | Số lần thao tác chuyển ít hơn yêu cầu |
| Would-block count | Số lần socket chưa thể tiến triển |
| Event-loop lag | Độ trễ event loop không xử lý event đúng lúc |
| Handler duration | Thời gian một handler chiếm loop/worker |
| Worker queue depth | Số công việc chờ worker |
| Worker utilization | Mức sử dụng worker |
| I/O wait duration | Thời gian chờ dữ liệu hoặc completion |
| Wake-up-to-run latency | Thời gian từ event tới lúc task thực sự chạy |
| Connection/handshake latency | Thời gian connect, DNS và TLS |
| Timeout/reset/error rate | Tỷ lệ timeout, reset và lỗi mạng |
| Read/write buffer bytes | Bộ nhớ đang giữ cho dữ liệu nhận/gửi |

### 17.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Nhiều connection nhưng throughput thấp | Worker pool cạn hoặc event loop bị block | Event-loop lag, worker queue, blocking calls |
| CPU cao khi không có dữ liệu | Busy polling hoặc writable interest luôn bật | Would-block loop và event registration |
| Dữ liệu đã tới nhưng xử lý trễ | Ready queue dài hoặc handler khác chiếm loop | Wake-up-to-run latency, handler duration |
| Một client làm client khác chậm | Handler drain quá nhiều hoặc giữ lock lâu | Per-handler budget, fairness và lock contention |
| Memory tăng theo connection | Buffer/queue không giới hạn hoặc cleanup thiếu | Per-connection memory, write backlog, pending operations |
| Request timeout dù socket ready | Scheduler delay, worker starvation hoặc backend chậm | Event-loop lag, worker utilization, downstream latency |
| Connect báo writable nhưng thất bại | Chưa kiểm tra kết quả connect cuối | Socket error/status theo API |
| Server treo khi shutdown | I/O/task chưa cancel hoặc completion chưa drain | Pending operations và shutdown state |

### 17.2. Quy trình điều tra

1. Xác định API dùng blocking, non-blocking readiness hay completion I/O.
2. Xác định thao tác nào chạy trên event loop thread và thao tác nào chạy trên worker.
3. Đo event-loop lag, handler duration và worker queue depth.
4. Kiểm tra partial I/O, would-block và cách đăng ký readiness.
5. Kiểm tra DNS, TLS, connect và backend call có vô tình block không.
6. Đo buffer, pending operation và connection count.
7. Kiểm tra timeout, cancellation và completion muộn.
8. Thử tải với nhiều connection idle, burst dữ liệu và peer chậm.

## 18. Những nhầm lẫn thường gặp

**“Non-blocking nghĩa là không phải chờ.”** Không đúng. Lời gọi không block thread; công việc vẫn có thể chuyển sang trạng thái waiting và chờ readiness.

**“Non-blocking tự động nhanh hơn blocking.”** Không nhất thiết. Event loop, state management và queue cũng có overhead; blocking có thể phù hợp với workload nhỏ.

**“Readiness nghĩa là toàn bộ message đã tới.”** Không đúng. Nó chỉ báo thao tác có thể tiến triển; cần xử lý partial read và framing.

**“Writable nghĩa là connect thành công.”** Không nhất thiết. Cần kiểm tra kết quả connect cuối theo API.

**“Event loop có thể gọi thư viện blocking vì chỉ có một thread.”** Điều này có thể block toàn bộ loop và làm chậm mọi connection.

**“Async I/O luôn dùng thread riêng.”** Không đúng. Event loop có thể quản lý nhiều operation trên một thread; completion có thể được dispatch trên pool.

**“Worker pool lớn hơn luôn giải quyết được nghẽn.”** Không đúng. Pool lớn có thể tăng memory, contention và tải downstream; cần xác định tầng block.

**“Gửi đủ byte nghĩa là server đã xử lý request.”** Không đúng. Send completion không thay thế acknowledgement nghiệp vụ.

**“Timeout tự hủy operation.”** Không nhất thiết. Caller có thể timeout trong khi I/O hoặc task nền vẫn chạy.

## 19. Tự kiểm tra

**Câu 1.** Blocking recv chưa có dữ liệu thường làm gì với OS thread gọi?

**Trả lời:** Thread có thể bị block cho tới khi dữ liệu, EOF, lỗi hoặc timeout xuất hiện.

**Câu 2.** Non-blocking recv trả would-block. Có nên gọi lại liên tục ngay không?

**Trả lời:** Không nên nếu không có lý do polling rõ ràng. Thường đăng ký readable interest và để runtime chờ event.

**Câu 3.** Readiness notification có nghĩa thao tác read đã hoàn tất không?

**Trả lời:** Không. Nó chỉ báo socket có thể có tiến triển; handler vẫn phải gọi read và xử lý kết quả.

**Câu 4.** Vì sao blocking API trong event loop nguy hiểm?

**Trả lời:** Nó giữ event loop thread, làm loop không xử lý được event và timer của các connection khác.

**Câu 5.** Một socket writable sau non-blocking connect có chắc kết nối thành công không?

**Trả lời:** Không. Cần kiểm tra kết quả connect cuối theo API, vì writable cũng có thể đi kèm lỗi kết nối.

**Câu 6.** Vì sao phải giới hạn write queue?

**Trả lời:** Nếu producer tạo dữ liệu nhanh hơn tốc độ gửi, queue và buffer sẽ tăng không giới hạn, gây memory pressure và latency.

**Câu 7.** Khi nào cần worker pool bên cạnh event loop?

**Trả lời:** Khi có công việc CPU-heavy hoặc thư viện blocking không phù hợp chạy trên event loop; cần tách để loop tiếp tục xử lý I/O.

**Ghi nhớ:** Blocking I/O có thể giữ OS thread trong lúc chờ; non-blocking I/O trả về khi chưa thể tiến triển để runtime đăng ký chờ và làm việc khác. Readiness báo có thể thử I/O, còn completion báo operation đã có kết quả. Event loop đưa handler/task trở lại runnable queue, nhưng scheduler mới quyết định lúc chạy. Để mở rộng an toàn, cần tránh blocking event loop, quản lý partial read/write, giới hạn queue/buffer, xử lý timeout/cancellation và tách CPU/blocking work sang executor phù hợp. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
