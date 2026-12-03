# Truyền thông điệp, channel và chuyển giao quyền sở hữu dữ liệu

Khi nhiều task, thread, process hoặc service cần phối hợp, chúng phải trao đổi dữ liệu và tín hiệu điều khiển. Một cách là cùng truy cập trạng thái dùng chung rồi đồng bộ bằng lock hoặc atomic operation. Một cách khác là **gửi thông điệp (message passing)**: bên gửi chuyển dữ liệu hoặc yêu cầu tới bên nhận qua một cơ chế giao tiếp có hợp đồng rõ ràng.

**Channel** là một cơ chế phổ biến để truyền thông điệp giữa các đơn vị thực thi. Nó cung cấp điểm gửi và nhận, đồng thời có thể quy định buffering, thứ tự, blocking, đóng kênh và cách xử lý khi không còn bên nhận. Channel có thể nằm trong một process, nối các thread/task, hoặc là một phần của IPC và hệ thống phân tán.

Khi gửi dữ liệu, hệ thống cũng cần làm rõ **quyền sở hữu (ownership)**: bên gửi còn được sử dụng dữ liệu không, bên nhận có quyền sửa hay giải phóng không, dữ liệu được copy hay chuyển quyền, và nếu nhiều bên cùng đọc thì lifetime được bảo đảm thế nào.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Message passing và channel có thể được triển khai bởi runtime, thư viện, hệ điều hành, middleware hoặc giao thức mạng; tên API và semantics cụ thể phụ thuộc môi trường thực thi.

## 1. Message passing là gì?

Message passing là cách các đơn vị thực thi trao đổi thông tin bằng cách gửi và nhận message qua một ranh giới giao tiếp. Bên gửi tạo message hoặc tham chiếu tới dữ liệu, sau đó chuyển nó cho cơ chế truyền tải. Bên nhận lấy message và xử lý theo hợp đồng.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant C as Channel / transport
    participant R as Receiver
    S->>C: Send(message)
    C->>C: Buffer / queue / route
    C-->>R: Message available
    R->>R: Validate và xử lý
    R-->>S: Result / acknowledgement nếu có
~~~

Message có thể mang dữ liệu cần xử lý, command yêu cầu thực hiện hành động, event thông báo điều gì đã xảy ra, tín hiệu điều khiển như cancel/stop/flush, hoặc metadata như định danh, version, deadline và correlation ID.

Điểm cốt lõi là bên gửi và bên nhận phối hợp qua một giao thức. Chúng không nhất thiết phải biết cấu trúc bộ nhớ nội bộ của nhau.

## 2. Message passing khác shared memory thế nào?

Với shared memory, nhiều đơn vị thực thi truy cập cùng một vùng trạng thái. Với message passing, các bên trao đổi thông tin qua một điểm giao tiếp; bên nhận thường xử lý message theo ownership của nó.

| Tiêu chí | Shared memory | Message passing |
| --- | --- | --- |
| Cách trao đổi | Đọc/ghi cùng vùng nhớ hoặc object. | Gửi message qua channel, queue hoặc transport. |
| Đồng bộ | Lock, atomic, transaction hoặc protocol riêng. | Semantics của send/receive, mailbox và giao thức message. |
| Quyền sở hữu | Có thể có nhiều reader/writer cùng truy cập. | Có thể chuyển quyền, copy hoặc chia sẻ dữ liệu bất biến. |
| Chi phí | Có thể tránh copy nhưng dễ có contention. | Có thể phát sinh copy, encode/decode và queueing. |
| Ranh giới | Thường thuận tiện trong cùng process hoặc shared-memory setup. | Có thể nối task, thread, process, máy hoặc service. |
| Lỗi thường gặp | Data race, lost update, lock contention. | Message trùng/mất, backlog, timeout, ordering và ownership sai. |

Message passing không tự động an toàn. Queue có thể thread-safe nhưng payload vẫn bị sửa từ bên ngoài; message có thể đến trùng; consumer có thể crash sau side effect nhưng trước acknowledgement. Cần xác định semantics ở cả channel lẫn dữ liệu.

## 3. Channel là gì?

Channel là một abstraction cung cấp một đường giao tiếp có kiểu dữ liệu hoặc hợp đồng message nhất định. Một bên gửi message; một hoặc nhiều bên nhận message. Channel có thể duy trì hàng đợi, đánh thức receiver đang chờ hoặc áp dụng backpressure khi không thể nhận thêm.

~~~mermaid
flowchart LR
    A["Producer A"] --> C["Channel"]
    B["Producer B"] --> C
    C --> X["Consumer X"]
    C --> Y["Consumer Y"]
~~~

Channel có thể có capacity, blocking behavior, ordering, số producer/consumer được hỗ trợ, close semantics, failure semantics và ownership semantics. Không phải channel nào cũng có đủ mọi tính năng. Một channel trong-memory có thể chỉ hỗ trợ một process; một broker phân tán có thể có durability, acknowledgement và retry.

## 4. Đồng bộ và bất đồng bộ trong gửi/nhận

**Synchronous send/receive** thường có nghĩa thao tác gọi chờ một điều kiện cụ thể trước khi trả về, ví dụ chờ receiver nhận message hoặc chờ có chỗ trong buffer. **Asynchronous send/receive** cho phép caller tiếp tục và nhận kết quả sau qua future, callback, event hoặc một thao tác receive riêng.

Cần phân biệt hai câu hỏi:

1. Thao tác gửi có chặn caller không?
2. Việc xử lý message có hoàn tất trước khi thao tác gửi trả về không?

Một send có thể trả về ngay khi message được đưa vào buffer, trong khi consumer chưa xử lý. Một API async có thể chỉ hoàn tất khi channel nhận message, nhưng không có nghĩa nghiệp vụ phía receiver đã commit.

| Hành vi | Điều kiện hoàn tất thường gặp | Điều không thể tự suy ra |
| --- | --- | --- |
| Blocking send vào buffer | Message được chấp nhận vào buffer hoặc có receiver nhận. | Receiver đã xử lý xong. |
| Async send | Promise/future báo message đã được nhận hoặc chấp nhận theo API. | Side effect đã commit. |
| Rendezvous send | Receiver đã bắt tay/nhận message. | Công việc xử lý phía receiver đã hoàn tất. |
| Request/reply | Có response theo protocol. | Mọi side effect ngoài hệ thống đã hoàn tất nếu response không cam kết điều đó. |

Luôn đọc rõ hợp đồng: send trả về khi message được xếp hàng, khi được nhận, hay khi được xử lý/commit.

## 5. Unbuffered channel và rendezvous

**Unbuffered channel** không giữ message trong hàng đợi có capacity dương. Send và receive phải gặp nhau để trao đổi; đây thường được gọi là **rendezvous** hoặc handoff.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant C as Unbuffered channel
    participant R as Receiver
    S->>C: Send(message)
    Note over S,C: Sender chờ receiver
    R->>C: Receive()
    C-->>R: Message được chuyển
    C-->>S: Send hoàn tất theo semantics handoff
~~~

Ưu điểm là không tích lũy backlog trong channel, handoff tạo điểm phối hợp rõ và có thể tạo backpressure tự nhiên. Đánh đổi là sender phải chờ receiver sẵn sàng; throughput phụ thuộc tốc độ gặp nhau; nếu receiver không chạy hoặc không nhận, sender có thể chờ lâu. Rendezvous chỉ nói về việc bàn giao message, không nhất thiết có nghĩa receiver đã hoàn tất logic xử lý.

## 6. Buffered channel: tách thời điểm gửi và nhận

Buffered channel có capacity hữu hạn lớn hơn 0. Sender có thể gửi trước khi receiver sẵn sàng, miễn là buffer còn chỗ. Receiver lấy message từ buffer khi cần.

~~~mermaid
flowchart LR
    P["Producer"] -->|"send"| Q["Buffer<br/>capacity = N"]
    Q -->|"receive"| C["Consumer"]
    Q --> F["Khi đầy: sender chờ hoặc send thất bại"]
~~~

Buffer hấp thụ dao động ngắn hạn giữa tốc độ producer và consumer, giảm việc sender phải chờ receiver ở từng message và có thể tăng throughput trong pipeline.

Nhưng buffer đầy thì phải block, reject, drop hoặc áp dụng chính sách khác. Buffer quá lớn có thể che giấu consumer chậm và làm tăng memory footprint, message age và latency. Capacity là một phần của hợp đồng tải và backpressure, không chỉ là tham số tối ưu hiệu năng.

## 7. Bounded và unbounded channel

| Loại | Hành vi khi producer nhanh hơn consumer | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Bounded** | Khi đầy, send phải chờ, reject hoặc áp dụng policy. | Giới hạn bộ nhớ và tạo backpressure. | Producer có thể bị block hoặc lỗi nếu không xử lý đầy. |
| **Unbounded** | Queue tiếp tục tăng theo message được gửi. | Send ít bị chặn bởi capacity. | Backlog có thể tăng không giới hạn, gây memory exhaustion và latency cao. |
| **Rendezvous** | Không buffer; sender và receiver phải gặp nhau. | Handoff rõ, không tích lũy queue. | Tăng phụ thuộc thời điểm và có thể làm sender chờ. |

Unbounded không có nghĩa hệ thống có khả năng xử lý vô hạn. Bộ nhớ, disk, connection, CPU và giới hạn vận hành vẫn hữu hạn. Nếu producer duy trì tốc độ cao hơn consumer, backlog sẽ tiếp tục tăng cho tới khi một giới hạn khác bị chạm.

## 8. Backpressure: điều tiết tốc độ giữa producer và consumer

**Backpressure** là cơ chế phản hồi để producer giảm tốc, chờ hoặc từ chối tạo thêm công việc khi downstream không xử lý kịp.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -->|"Tốc độ xử lý / capacity"| Q
    Q -->|"Backpressure khi gần đầy"| P
~~~

Các chính sách thường gặp:

- **Block:** sender chờ tới khi có chỗ.
- **Reject:** từ chối message và yêu cầu caller thử lại hoặc báo lỗi.
- **Drop newest:** bỏ message mới khi buffer đầy.
- **Drop oldest:** bỏ message cũ để giữ dữ liệu mới hơn.
- **Coalesce:** gộp nhiều cập nhật thành một message mới nhất.
- **Throttle:** giới hạn tốc độ producer.
- **Load shedding:** từ chối một phần công việc khi hệ thống quá tải.

Chính sách phải phù hợp với ý nghĩa message. Có thể drop một số telemetry sample, nhưng không nên tùy tiện drop lệnh thanh toán hoặc sự kiện nghiệp vụ cần ghi nhận.

Nếu pipeline có nhiều queue, backpressure nên được truyền ngược từ thành phần chậm về producer. Nếu mỗi tầng chỉ đẩy message sang tầng tiếp theo bằng queue unbounded, backlog có thể dịch chuyển thay vì được giải quyết. Cần theo dõi queue depth, tuổi message, tốc độ enqueue/dequeue và tỷ lệ reject/drop.

## 9. Một producer, nhiều consumer và phân phối message

Channel có thể hỗ trợ nhiều producer hoặc consumer. Nhưng khi nhiều consumer nhận từ cùng một queue, semantics phổ biến là mỗi message được một consumer lấy để xử lý, chứ không tự động broadcast tới tất cả.

Các mô hình cần phân biệt:

- **Work queue / competing consumers:** mỗi message được một consumer trong nhóm nhận.
- **Broadcast:** mỗi subscriber phù hợp nhận một bản hoặc một thông báo.
- **Publish/subscribe:** publisher gửi event tới một topic; broker/channel phân phối theo subscription.
- **Fan-out:** một đầu vào được phân phối thành nhiều nhánh xử lý.
- **Fan-in:** nhiều nguồn gửi vào một đầu nhận hoặc một luồng tổng hợp.

~~~mermaid
flowchart TD
    P["Producer"]
    P --> Q["Work queue"]
    Q --> A["Consumer A"]
    Q --> B["Consumer B"]
    P --> T["Publish / topic"]
    T --> X["Subscriber X"]
    T --> Y["Subscriber Y"]
~~~

Work queue giúp chia tải nhưng không bảo đảm thứ tự hoàn thành giữa các consumer. Broadcast giữ nhiều bản phân phối hơn nhưng có chi phí và semantics riêng khi subscriber chậm hoặc offline.

## 10. Ordering: thứ tự message được bảo đảm tới đâu?

Một channel có thể bảo đảm FIFO (first-in, first-out), nhưng cần xác định FIFO theo phạm vi nào: theo thứ tự một producer gửi, toàn cục giữa nhiều producer, theo partition/key, theo thứ tự broker nhận, consumer bắt đầu xử lý hay consumer hoàn tất xử lý.

Những thứ tự này không giống nhau. Một queue có thể giao message theo FIFO nhưng hai consumer xử lý song song và hoàn tất ngược thứ tự.

~~~text
Queue order:       M1 -> M2 -> M3
Consumer start:    A(M1)  B(M2)  C(M3)
Completion order:  M2 -> M3 -> M1
~~~

Nếu nghiệp vụ yêu cầu cập nhật tuần tự theo một entity, có thể partition theo key, dùng single-writer hoặc version check. Đừng dựa vào FIFO toàn cục nếu transport chỉ cam kết FIFO trong từng partition.

## 11. Delivery semantics: message có thể được giao bao nhiêu lần?

Các hệ thống message thường mô tả delivery guarantee:

- **At-most-once:** message được giao tối đa một lần; có thể mất nếu lỗi xảy ra ở thời điểm không thuận lợi.
- **At-least-once:** hệ thống retry cho tới khi có acknowledgement hoặc đạt chính sách dừng; message có thể được giao nhiều lần.
- **Effectively-once:** ứng dụng thiết kế idempotency, deduplication hoặc transaction để kết quả nghiệp vụ tương đương một lần xử lý trong phạm vi xác định.
- **Exactly-once:** thuật ngữ chỉ guarantee rất cụ thể trong một phạm vi giao thức/hệ thống; không nên hiểu là mọi side effect ở mọi hệ thống ngoài chỉ xảy ra đúng một lần.

~~~mermaid
sequenceDiagram
    participant B as Broker / queue
    participant C as Consumer
    participant D as Durable store
    B->>C: Deliver message M
    C->>D: Commit side effect
    D-->>C: Commit thành công
    C--xB: Ack bị mất trên đường truyền
    B->>C: Deliver lại M
    Note over C,D: Consumer cần idempotency hoặc deduplication
~~~

Nếu consumer commit side effect rồi crash trước acknowledgement, broker có thể giao lại message. Consumer phải xử lý duplicate an toàn hoặc phối hợp commit và acknowledgement bằng một giao thức có bảo đảm phù hợp.

### 11.1. Idempotency

Một thao tác idempotent có thể được thực hiện lặp lại mà kết quả nghiệp vụ cuối vẫn tương đương thực hiện một lần, trong phạm vi được định nghĩa.

Ví dụ, thay vì cộng thêm 100 điểm mỗi lần nhận message, hệ thống có thể lưu operation ID và chỉ áp dụng một lần cho mỗi ID. Idempotency key cần có phạm vi, thời hạn lưu và cách xử lý xung đột rõ ràng.

## 12. Send accepted, received, processed và committed

Một nguồn gây hiểu nhầm là coi tất cả trạng thái này như nhau:

1. **Created:** message được tạo ở phía gửi.
2. **Accepted/enqueued:** channel hoặc broker chấp nhận message.
3. **Delivered/received:** consumer nhận message.
4. **Processed:** consumer chạy logic xử lý.
5. **Committed:** kết quả được lưu bền vững hoặc side effect được xác nhận theo hợp đồng.
6. **Acknowledged:** consumer/broker ghi nhận hoàn tất theo giao thức.

Send thành công thường chỉ chứng minh một trong các bước đầu, tùy API. Nó không tự chứng minh business operation đã commit. Khi thiết kế API, hãy đặt tên kết quả rõ ràng: accepted, received, completed hoặc committed, tránh một cờ success mơ hồ.

## 13. Request/reply và correlation ID

Một message có thể là command không cần trả lời ngay, event thông báo một sự kiện, hoặc request cần response. Với request/reply, bên gửi tạo một định danh tương quan (correlation ID) để ghép response với request ban đầu.

~~~mermaid
sequenceDiagram
    participant A as Requester
    participant C as Channel / broker
    participant B as Responder
    A->>C: Request(id=R-17)
    C->>B: Deliver request
    B->>B: Xử lý
    B->>C: Reply(correlation_id=R-17)
    C->>A: Response tương ứng
~~~

Request/reply cần xác định timeout, điều gì xảy ra khi response đến muộn, cách hủy request đang chờ, cách phân biệt response trùng, phạm vi duy nhất của correlation ID và liệu retry request có tạo side effect trùng không.

Timeout không có nghĩa request chắc chắn chưa được xử lý. Caller có thể hết thời gian chờ trong khi responder vẫn tiếp tục và commit. Vì vậy, retry cần idempotency hoặc cơ chế tra cứu trạng thái.

## 14. Ownership khi gửi message

Gửi một message không chỉ chuyển nội dung; nó còn liên quan đến quyền sử dụng và vòng đời dữ liệu được gửi. Có một số mô hình phổ biến.

### 14.1. Copy

Bên gửi tạo một bản sao độc lập cho channel hoặc bên nhận. Sau khi gửi, bên gửi có thể tiếp tục sửa bản gốc mà không làm thay đổi bản copy, nếu copy thực sự độc lập theo hợp đồng.

Ưu điểm là ranh giới ownership dễ hiểu. Đánh đổi là chi phí CPU và memory, đặc biệt với payload lớn hoặc tần suất cao.

### 14.2. Move / transfer ownership

Bên gửi chuyển quyền sở hữu dữ liệu sang channel hoặc bên nhận. Sau khi chuyển, bên gửi không còn quyền sử dụng dữ liệu theo hợp đồng, trừ khi runtime quy định rõ một dạng handle/borrow khác.

~~~mermaid
flowchart LR
    A["Sender owns buffer"] -->|"transfer / move"| C["Channel owns message"]
    C -->|"deliver"| B["Receiver owns buffer"]
    B --> D["Process rồi release"]
~~~

Move có thể tránh copy lớn và làm rõ single-owner lifetime. Cần xác định điều gì xảy ra nếu send thất bại: ownership có quay lại sender, message vẫn thuộc sender, hay API trả về handle chứa dữ liệu chưa gửi?

### 14.3. Borrow / reference

Channel có thể gửi một reference hoặc borrow tới dữ liệu do bên khác sở hữu. Khi đó, bên nhận chỉ được dùng trong thời hạn và quyền truy cập đã quy định. Owner phải bảo đảm dữ liệu còn sống và không bị sửa xung đột trong lúc borrow tồn tại.

Borrow qua thread/process/network thường khó hơn borrow trong một scope đồng bộ, vì lifetime và cancellation có thể kéo dài. Không được giữ reference tới buffer tạm rồi gửi async nếu buffer có thể bị giải phóng trước khi receiver dùng.

### 14.4. Shared immutable

Nhiều bên có thể cùng đọc một object bất biến. Cơ chế có thể dùng reference-counted object, shared memory read-only, immutable snapshot hoặc buffer có lifetime được quản lý.

Cách này tránh copy nhưng cần bảo đảm object thật sự không bị sửa và còn sống trong toàn bộ thời gian đọc.

### 14.5. Shared mutable

Nhiều bên cùng giữ reference tới dữ liệu mutable. Khi đó, việc gửi qua channel không loại bỏ data race. Cần lock, atomic protocol, transaction hoặc một quy tắc single-writer rõ ràng.

| Mô hình | Bên gửi dùng tiếp được? | Bên nhận có thể sửa? | Điều cần bảo đảm |
| --- | --- | --- | --- |
| Copy độc lập | Có | Có, trên bản riêng | Copy đủ sâu hoặc semantics copy rõ |
| Move/transfer | Thường không | Có nếu nhận ownership | Quy tắc chuyển quyền và xử lý send failure |
| Borrow/reference | Theo giới hạn borrow | Theo quyền borrow | Lifetime và không có truy cập xung đột |
| Shared immutable | Có | Không | Immutability và lifetime |
| Shared mutable | Có thể | Có | Synchronization, ownership và invariant |

## 15. Ownership transfer trong cùng process và qua ranh giới process

Trong cùng process, runtime hoặc thư viện có thể chuyển một object/buffer mà không copy payload, ví dụ chuyển handle, đổi owner hoặc gửi tham chiếu được quản lý.

Qua process boundary hoặc network, địa chỉ và pointer của process gửi không thể được process nhận dùng trực tiếp. Dữ liệu thường phải được copy, serialize, ánh xạ shared memory theo protocol hoặc chuyển một định danh để bên nhận tải dữ liệu.

Các lựa chọn:

- **Serialize/copy:** dễ cô lập, có chi phí encode/decode và memory.
- **Shared memory:** tránh một số copy, nhưng cần layout, synchronization, ownership và crash recovery.
- **File/object reference:** gửi ID hoặc URI; bên nhận tải dữ liệu khi cần.
- **Zero-copy transport:** dùng buffer/descriptor được chia sẻ theo API; lifetime và quyền truy cập phải tuân thủ chặt.

Không được gửi raw pointer qua socket rồi giả định nó hợp lệ ở máy nhận. Pointer chỉ có ý nghĩa trong không gian địa chỉ tương ứng.

## 16. Channel close, end-of-stream và drain

Channel cần một giao thức kết thúc. Một thao tác close thường báo rằng sẽ không có message mới được gửi vào; receiver có thể tiếp tục lấy những message đã được buffer rồi nhận tín hiệu end-of-stream khi queue rỗng.

Các câu hỏi cần làm rõ:

- Ai có quyền close channel?
- Một sender đóng hay toàn bộ sender phải đóng?
- Receiver nhận end-of-stream ngay hay sau khi drain buffer?
- Send sau close trả lỗi, bị reject hay có hành vi khác?
- Có thể reopen channel không?
- Nếu producer crash mà không close, consumer phát hiện thế nào?

~~~mermaid
flowchart TD
    A["Channel open"]
    A --> B["Nhận message mới"]
    B --> A
    A --> C["Close: từ chối send mới"]
    C --> D["Drain message đã buffer"]
    D --> E["Queue rỗng"]
    E --> F["End-of-stream / receiver hoàn tất"]
~~~

**Close** và **drain** là hai hành động khác nhau. Close ngừng nhận thêm message; drain xử lý hoặc loại bỏ những message đã nhận trước đó theo policy. Shutdown an toàn thường cần cả hai.

## 17. Cancellation và timeout

Một sender có thể hủy thao tác gửi đang chờ; receiver có thể hủy việc chờ message; hoặc toàn bộ pipeline có thể được yêu cầu dừng.

Cancellation cần quy định:

- Message đã được enqueue có bị xóa không?
- Receiver đã lấy message có phải dừng xử lý không?
- Side effect đang thực hiện có thể rollback không?
- Ack đã gửi nhưng caller timeout thì trạng thái được tra cứu thế nào?
- Cancellation có truyền sang tác vụ con không?
- Ai chịu trách nhiệm release buffer hoặc resource đã chuyển ownership?

Không phải mọi cancellation đều có thể hoàn tác. Nếu consumer đã gửi một yêu cầu thanh toán tới hệ thống ngoài, việc cancel task cục bộ không bảo đảm thanh toán bị hủy. Có thể cần compensation hoặc query trạng thái.

Timeout cũng chỉ giới hạn thời gian chờ của một bên. Nó không nhất thiết dừng công việc ở bên kia.

## 18. Failure handling và phục hồi

Message passing đưa ra nhiều điểm có thể lỗi:

- Send thất bại vì channel đóng hoặc đầy.
- Receiver biến mất trước khi nhận.
- Consumer crash sau khi nhận nhưng trước commit.
- Consumer commit rồi crash trước ack.
- Broker/transport restart.
- Message hỏng schema hoặc payload.
- Message đến trùng hoặc sai thứ tự.
- Retry tạo tải lớn hơn và làm hệ thống quá tải thêm.

Một message workflow bền vững thường cần message ID duy nhất trong phạm vi xác định, retry policy có giới hạn/delay/backoff, idempotency hoặc deduplication, dead-letter queue hoặc nơi cách ly message lỗi, acknowledgement sau mốc xử lý được xác định, durable storage nếu message phải sống qua restart, và observability để biết message đang ở trạng thái nào.

Không phải mọi channel in-memory đều cần durability. Nhưng nếu nghiệp vụ yêu cầu không mất message khi process restart, channel RAM đơn thuần không đủ.

## 19. Message ordering, retry và duplicate

Retry có thể làm thay đổi thứ tự quan sát. Ví dụ M1 thất bại và được đưa lại queue trong khi M2 đã xử lý thành công. Nếu hệ thống không giữ thứ tự theo key, consumer có thể xử lý M2 trước M1.

Một số kỹ thuật:

- Partition theo entity/key để giữ thứ tự trong từng nhóm.
- Sequence number để phát hiện message cũ hoặc thiếu.
- Version check để từ chối cập nhật từ trạng thái lỗi thời.
- Idempotency key để xử lý duplicate.
- Retry queue riêng hoặc delayed retry.
- Dead-letter để tách message không thể xử lý.
- Consumer serialization cho những key cần xử lý tuần tự.

Không nên giả định retry chỉ là gửi lại cùng message. Retry có thể chạy sau khi state đã thay đổi, nên handler phải kiểm tra version và trạng thái hiện tại.

## 20. Schema và version của message

Message có thể tồn tại lâu hơn phiên bản chương trình tạo ra nó. Consumer có thể chạy phiên bản khác producer, hoặc message nằm trong broker qua một lần deploy.

Một envelope thường có thể gồm:

~~~text
message_id:
message_type:
schema_version:
correlation_id:
causation_id:
created_at:
deadline:
partition_key:
payload:
headers:
~~~

Schema cần xác định field bắt buộc và tùy chọn, cách phân biệt absent/null/default, kiểu và miền giá trị, quy tắc unknown field, versioning và migration, giới hạn kích thước/độ sâu, cùng cách xử lý message không hợp lệ.

Không nên để thay đổi class/struct nội bộ tự động làm thay đổi message contract. Hãy coi message format là hợp đồng giữa các thành phần.

## 21. Channel và mailbox trong actor model

Trong actor model, mỗi actor sở hữu state riêng và nhận message qua mailbox. Actor xử lý message theo quy tắc tuần tự hoặc theo scheduler của runtime; các actor khác không sửa trực tiếp state nội bộ.

Mailbox thường là một loại queue, nhưng semantics có thể khác channel tổng quát: có thể chỉ actor sở hữu mailbox mới nhận; message có thể được phân loại hoặc ưu tiên; runtime có thể giám sát actor và xử lý restart; mailbox có thể có capacity hoặc policy overflow; actor có thể xử lý một message rồi nhường scheduler.

Actor không tự bảo đảm mailbox bounded, message durable hoặc side effect exactly-once. Những thuộc tính đó phải được cấu hình hoặc xây dựng theo runtime và middleware.

## 22. Pipeline xử lý bằng channel

Một pipeline có thể chia công việc thành nhiều stage. Mỗi stage nhận message từ channel, xử lý rồi gửi kết quả sang stage tiếp theo.

~~~mermaid
flowchart LR
    I["Input producer"] --> Q1["Channel 1"]
    Q1 --> V["Validate"]
    V --> Q2["Channel 2"]
    Q2 --> T["Transform"]
    T --> Q3["Channel 3"]
    Q3 --> W["Write / persist"]
    W --> O["Output"]
~~~

Mỗi channel có thể đặt capacity riêng. Nếu stage Write chậm, Q3 tăng; khi đầy, backpressure có thể truyền ngược tới Transform, Validate và Input producer.

Cần thiết kế capacity từng stage, số worker mỗi stage, thứ tự cần giữ hay có thể xử lý song song, message lỗi đi đâu, cancellation truyền qua các stage thế nào, close/drain khi input kết thúc, và cách thu thập kết quả cùng lỗi cuối pipeline.

Nếu mỗi stage có thể scale độc lập, channel giúp tách tải. Nhưng queue quá lớn có thể che giấu bottleneck và làm tăng latency tổng.

## 23. Chẩn đoán vấn đề trong hệ thống message passing

| Triệu chứng | Nguyên nhân có thể | Dữ liệu cần xem |
| --- | --- | --- |
| Send bị block lâu | Buffer đầy hoặc consumer chậm | Capacity, queue depth, consumer rate |
| Queue tăng liên tục | Producer nhanh hơn consumer | Enqueue/dequeue rate, message age |
| Message bị xử lý hai lần | Redelivery, ack mất hoặc retry | Message ID, delivery count, idempotency |
| Message mất sau restart | Channel chỉ ở RAM hoặc ack sai thời điểm | Durability, commit/ack sequence |
| Kết quả về sai request | Correlation ID hoặc routing sai | Request ID, correlation ID, partition key |
| Thứ tự cập nhật sai | Nhiều consumer, retry hoặc partition không phù hợp | Sequence, partition, completion order |
| Consumer dùng dữ liệu đã bị sửa | Borrow/shared mutable payload không an toàn | Ownership contract, buffer lifetime |
| Memory tăng mạnh | Unbounded queue hoặc payload giữ lâu | Queue capacity, payload size, age |
| Shutdown bị treo | Sender còn mở, consumer không drain hoặc handler không cancel | Active senders, queue depth, task state |
| Retry làm hệ thống quá tải | Backoff thiếu hoặc retry storm | Retry rate, error class, concurrency |

Log nên có message ID, correlation ID, type, schema version, producer/consumer, attempt, enqueue time, delivery time, processing duration và commit/ack outcome. Tránh ghi toàn bộ payload nhạy cảm.

## 24. Chọn channel hoặc cơ chế truyền phù hợp

| Nhu cầu | Cơ chế có thể phù hợp | Điểm cần xác minh |
| --- | --- | --- |
| Handoff trực tiếp, không buffer | Rendezvous/unbuffered channel | Blocking, cancellation và deadlock |
| Hấp thụ burst ngắn | Bounded buffered channel | Capacity, overflow và backpressure |
| Queue công việc trong process | Work queue | Consumer count, ordering, shutdown |
| Phát event tới nhiều subscriber | Pub/sub hoặc broadcast | Subscriber chậm, replay và durability |
| Phối hợp actor | Mailbox | Ordering, supervision và mailbox limit |
| Trao đổi giữa process | IPC channel, pipe, socket hoặc shared memory | Serialization, permission, process crash |
| Trao đổi giữa service | Message broker hoặc network protocol | Delivery, retry, schema và idempotency |
| Truyền payload lớn | Shared buffer, file/object reference hoặc streaming | Ownership, lifetime, memory và flow control |

Không có một loại channel phù hợp cho mọi trường hợp. Chọn dựa trên semantics cần có, không chỉ dựa trên API ngắn nhất.

## 25. Checklist thiết kế message và ownership

- [ ] Message có mục đích rõ: command, event, data hay control signal.
- [ ] Có schema, message ID và version khi cần.
- [ ] Xác định send hoàn tất ở mốc accepted, received hay processed.
- [ ] Đã chọn channel bounded, unbounded hay rendezvous có chủ đích.
- [ ] Đã xác định FIFO và phạm vi ordering.
- [ ] Có policy cho full queue, backpressure và load shedding.
- [ ] Có quy tắc copy, move, borrow hoặc shared immutable.
- [ ] Payload mutable có owner và synchronization rõ ràng.
- [ ] Có timeout, cancellation và close semantics.
- [ ] Có drain hoặc discard policy khi shutdown.
- [ ] Có delivery guarantee và acknowledgement point rõ.
- [ ] Retry có backoff, giới hạn và idempotency/deduplication.
- [ ] Có xử lý message lỗi, dead-letter hoặc quarantine.
- [ ] Có giới hạn payload size và validation.
- [ ] Có metric queue depth, message age, retry và processing latency.
- [ ] Có test cho duplicate, crash, timeout, overload và shutdown.

## 26. Những nhầm lẫn cần tránh

**“Send trả về thành công nghĩa là receiver đã xử lý xong.”** Không. Send có thể chỉ có nghĩa message đã được chấp nhận hoặc enqueue.

**“Channel thread-safe nghĩa payload cũng thread-safe.”** Không. Channel bảo vệ cơ chế truyền; ownership và truy cập payload vẫn cần quy tắc riêng.

**“Buffered channel giải quyết overload.”** Không. Nó chỉ hấp thụ burst tới capacity; producer vẫn cần backpressure hoặc policy khi đầy.

**“Unbounded queue tránh mất message.”** Không. Nó có thể tăng tới khi cạn bộ nhớ; durability và delivery guarantee là vấn đề khác.

**“FIFO nghĩa consumer hoàn tất theo đúng thứ tự.”** Không. Nhiều consumer có thể xử lý song song và hoàn tất khác thứ tự.

**“At-least-once là không có duplicate.”** Không. Retry có thể giao lại message; consumer cần idempotency hoặc deduplication.

**“Exactly-once nghĩa mọi side effect chỉ xảy ra đúng một lần.”** Không. Guarantee luôn có phạm vi; side effect ngoài transaction cần giao thức phối hợp riêng.

**“Move và copy là một.”** Không. Move chuyển quyền sử dụng/ownership theo hợp đồng; copy tạo dữ liệu độc lập nếu semantics copy bảo đảm điều đó.

**“Gửi pointer qua process là đủ.”** Không. Pointer chỉ có ý nghĩa trong address space của process tương ứng; IPC/network cần serialization, shared memory hoặc handle được thiết kế riêng.

**“Cancel caller sẽ hủy chắc chắn công việc bên nhận.”** Không. Consumer có thể đã nhận hoặc commit; cancellation cần protocol và compensation khi cần.

## 27. Ghi nhớ

**Message passing** cho phép các đơn vị thực thi phối hợp qua message thay vì cùng sửa trực tiếp một vùng state. **Channel** cung cấp cơ chế gửi/nhận với những semantics như capacity, blocking, ordering, close và failure handling.

Khi thiết kế, cần trả lời bốn nhóm câu hỏi:

1. **Giao tiếp:** Ai gửi, ai nhận, message là command/event/data, send hoàn tất ở mốc nào?
2. **Điều tiết:** Channel có buffer không, bounded hay unbounded, backpressure và overflow được xử lý ra sao?
3. **Ownership:** Dữ liệu được copy, move, borrow hay chia sẻ bất biến; ai giữ lifetime và ai được sửa?
4. **Độ tin cậy:** Ordering, retry, duplicate, acknowledgement, durability, cancellation và shutdown có semantics nào?

Message passing không tự loại bỏ mọi race hoặc lỗi. Nó chuyển trọng tâm từ đồng bộ truy cập bộ nhớ sang hợp đồng giao tiếp, quyền sở hữu, delivery và xử lý lỗi. Khi các hợp đồng đó rõ ràng, channel có thể giúp chia tách công việc và xây dựng hệ thống đồng thời dễ kiểm soát hơn, áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
