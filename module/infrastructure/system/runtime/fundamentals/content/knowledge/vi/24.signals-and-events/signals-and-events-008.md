# Chuyển thông báo vào hàng đợi để xử lý trong ngữ cảnh phù hợp

## Mục tiêu học tập

Trong chương **Tín hiệu và sự kiện** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt tín hiệu, sự kiện, thông điệp và công việc cần thực thi.
2. Giải thích vì sao một thông báo thường được chuyển vào queue thay vì xử lý toàn bộ ngay tại nơi phát sinh.
3. Hiểu cách event loop, dispatcher, mailbox và worker nhận thông báo rồi xử lý trong execution context phù hợp.
4. Nhận biết khác biệt giữa xử lý trực tiếp, xử lý trì hoãn và xử lý bất đồng bộ.
5. Thiết kế queue có giới hạn, quy tắc ordering, coalescing, overflow và backpressure.
6. Tránh các lỗi như lost wakeup, xử lý lặp, truy cập payload hết lifetime, reentrancy và shutdown trong khi còn event.
7. Chọn chính sách phân phối sự kiện dựa trên yêu cầu latency, throughput, fairness và tính nhất quán.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Tín hiệu và sự kiện có thể đến từ phần cứng, hệ điều hành, thread khác, timer, mạng hoặc thành phần ứng dụng. Cơ chế cụ thể phụ thuộc runtime, hệ điều hành và kiến trúc phần mềm.

## 1. Vì sao cần chuyển thông báo vào queue?

Một sự kiện có thể phát sinh ở nơi không phù hợp để thực hiện toàn bộ công việc xử lý:

- Interrupt từ thiết bị cần được phản hồi nhanh.
- Callback từ hệ điều hành đang chạy trong một execution context có giới hạn.
- Một thread nhận dữ liệu mạng nhưng việc parse và xử lý nghiệp vụ khá nặng.
- Một worker phát hiện trạng thái thay đổi nhưng dữ liệu cần được xử lý bởi thread sở hữu tài nguyên.
- Một timer báo hết hạn trong khi thành phần nhận đang bận.

Nếu nơi phát sinh sự kiện xử lý tất cả ngay lập tức, nó có thể:

- Giữ execution context quan trọng quá lâu.
- Gọi các hàm không an toàn trong ngữ cảnh hiện tại.
- Tạo reentrancy hoặc deadlock.
- Làm mất khả năng phản hồi các sự kiện khác.
- Trộn lẫn trách nhiệm phát hiện sự kiện với trách nhiệm xử lý nghiệp vụ.

Một giải pháp phổ biến là **ghi nhận thông báo nhanh, đưa nó vào hàng đợi, sau đó đánh thức dispatcher hoặc consumer để xử lý ở ngữ cảnh phù hợp**.

~~~mermaid
flowchart LR
    S["Nguồn tín hiệu / sự kiện"] --> P["Ghi nhận và enqueue"]
    P --> Q["Event queue"]
    Q --> W["Wakeup / notification"]
    W --> D["Dispatcher hoặc event loop"]
    D --> H["Handler trong context phù hợp"]
    H --> C["Cập nhật trạng thái / hoàn tất công việc"]
~~~

Queue tạo ranh giới giữa thời điểm sự kiện xảy ra và thời điểm công việc được xử lý. Nó không tự làm cho handler đúng hoặc an toàn; producer và consumer vẫn cần quy tắc về ownership, ordering, concurrency và lỗi.

## 2. Phân biệt signal, event, message và task

Các từ này có thể được dùng gần nghĩa trong tài liệu, nhưng chúng nhấn mạnh những khía cạnh khác nhau:

| Khái niệm | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| **Signal** | Thông báo rằng một điều kiện hoặc sự kiện đã xảy ra; trong một số hệ điều hành còn là primitive cụ thể | Tín hiệu kết thúc process, tín hiệu đánh thức |
| **Event** | Sự kiện mô tả một thay đổi hoặc điều đã xảy ra | Socket readable, timer expired, file changed |
| **Message** | Đơn vị dữ liệu được gửi từ producer tới consumer | Message trong mailbox hoặc message broker |
| **Task / work item** | Công việc cần được thực thi | Parse payload, cập nhật state, ghi log |
| **Notification** | Cơ chế báo cho một bên biết có điều cần chú ý | Event flag, wakeup, callback |

Một event có thể chỉ mang thông tin tối thiểu và khiến consumer đọc trạng thái hiện tại. Một message thường mang payload rõ hơn. Một task là hành động cần thực hiện sau khi nhận thông báo.

Ví dụ, notification “socket readable” chỉ báo rằng có thể đọc dữ liệu. Nó không phải toàn bộ message ứng dụng, cũng không bảo đảm một lần read sẽ nhận đủ một message hoàn chỉnh.

### Event mô tả điều đã xảy ra; command yêu cầu điều cần làm

- **Event:** “Tệp đã thay đổi”, “kết nối đã đóng”, “giao dịch đã được xác nhận”.
- **Command:** “Đọc lại tệp”, “đóng kết nối”, “gửi giao dịch”.

Event thường mô tả một sự kiện đã xảy ra; command thể hiện ý định yêu cầu một hành động. Phân biệt hai loại giúp tránh hiểu nhầm rằng nhận event đồng nghĩa hành động tiếp theo đã được thực hiện.

## 3. Các nguồn phát sinh thông báo

Thông báo có thể đến từ nhiều tầng:

| Nguồn | Ví dụ | Context phát sinh |
| --- | --- | --- |
| Phần cứng | Interrupt từ thiết bị mạng, timer, storage | Interrupt context hoặc cơ chế callback của driver |
| Hệ điều hành | Process signal, I/O completion, file notification | Kernel hoặc thread được hệ điều hành gọi |
| Runtime | Timer queue, task completion, garbage collector notification | Runtime scheduler hoặc thread nội bộ |
| Thread khác | Producer gửi message, worker hoàn tất task | Thread producer |
| Network | Dữ liệu socket đến, connection đóng | I/O completion hoặc event loop |
| Ứng dụng | Người dùng bấm nút, trạng thái nghiệp vụ đổi | UI thread, event dispatcher hoặc service |
| Thiết bị ngoài | Cảm biến, controller, peripheral | Driver hoặc gateway nhận dữ liệu |

Không phải mọi nguồn đều có cùng khả năng gọi handler. Ví dụ, interrupt handler có thể bị giới hạn nghiêm ngặt về thao tác được phép; UI callback có thể bắt buộc chạy trên UI thread; một số runtime yêu cầu thao tác với object chỉ được thực hiện trên thread sở hữu nó.

## 4. Producer, queue, dispatcher và consumer

Mô hình xử lý thông báo qua queue thường có bốn thành phần:

- **Producer:** phát hiện sự kiện và tạo notification hoặc work item.
- **Queue/mailbox:** lưu các item đang chờ xử lý.
- **Dispatcher/scheduler:** chọn item và chuyển nó tới consumer hoặc handler.
- **Consumer/handler:** thực hiện công việc trong execution context phù hợp.

~~~mermaid
flowchart TD
    P1["Producer A"] --> Q["Queue"]
    P2["Producer B"] --> Q
    P3["Producer C"] --> Q
    Q --> D["Dispatcher"]
    D --> W1["Worker 1"]
    D --> W2["Worker 2"]
    D --> W3["Thread sở hữu tài nguyên"]
~~~

Một queue có thể có một hoặc nhiều producer, một hoặc nhiều consumer. Kiểu tổ chức ảnh hưởng tới locking, ordering, throughput và fairness.

### Single producer và multiple producer

- **SPSC:** một producer và một consumer; có thể dùng ring buffer đơn giản hơn.
- **MPSC:** nhiều producer cùng enqueue, một consumer xử lý.
- **SPMC:** một producer phân phối tới nhiều consumer.
- **MPMC:** nhiều producer và consumer cùng truy cập queue.

Queue càng tổng quát thường càng cần cơ chế đồng bộ và quản lý cạnh tranh phức tạp hơn. Không nên chọn MPMC nếu mô hình ứng dụng thực tế chỉ cần SPSC; nhưng cũng không được dùng queue đơn giản hơn khi có nhiều producer/consumer mà không có bảo đảm thread safety.

## 5. Vì sao handler không nên chạy ngay tại nơi phát sinh?

Việc enqueue giúp nơi phát sinh sự kiện làm công việc ngắn và có giới hạn. Điều này đặc biệt quan trọng với các context có quy tắc riêng.

### Interrupt context

Interrupt handler thường cần phản hồi nhanh để xác nhận hoặc ghi nhận trạng thái thiết bị. Tùy hệ điều hành và loại interrupt, handler có thể không được:

- Block hoặc sleep.
- Lấy một số loại lock có thể ngủ.
- Thực hiện I/O đồng bộ kéo dài.
- Gọi callback không biết rõ hành vi.
- Cấp phát bộ nhớ có thể block.
- Thực hiện công việc nghiệp vụ nặng.

Một mô hình thường gặp là **deferred work**: phần xử lý tức thời ghi nhận trạng thái, xác nhận interrupt hoặc lấy dữ liệu tối thiểu; phần xử lý còn lại được đưa sang tasklet, work queue, bottom half, worker thread hoặc cơ chế tương đương của hệ điều hành.

~~~mermaid
flowchart TD
    I["Interrupt từ thiết bị"] --> T["Phần xử lý tức thời"]
    T --> A["Ghi nhận trạng thái / enqueue"]
    A --> W["Deferred work queue"]
    W --> H["Worker trong process context"]
    H --> C["Xử lý đầy đủ và cập nhật hệ thống"]
~~~

Tên gọi và giới hạn cụ thể khác nhau giữa hệ điều hành. Điểm cốt lõi là không kéo dài context cần phản hồi nhanh bằng công việc có thể trì hoãn.

### Callback và reentrancy

Một callback được gọi ngay trong lúc một thành phần đang cập nhật trạng thái có thể gọi ngược lại chính thành phần đó. Nếu callback chạy đồng bộ, nó có thể quan sát trạng thái chưa hoàn chỉnh hoặc gây deadlock do lock đang giữ.

Đưa thông báo vào queue cho phép callback chỉ ghi nhận việc cần làm; handler chạy sau khi trạng thái hiện tại đã được hoàn tất và lock cần thiết đã được nhả.

## 6. Event loop: một context xử lý nhiều sự kiện

Event loop thường lặp qua các bước:

1. Chờ sự kiện hoặc kiểm tra queue.
2. Lấy một event hoặc batch event.
3. Tìm handler tương ứng.
4. Thực thi handler trong context của event loop.
5. Quay lại chờ sự kiện tiếp theo.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Chờ event / wakeup"]
    B --> C["Lấy event từ queue"]
    C --> D["Dispatch handler"]
    D --> E["Xử lý ngắn hoặc enqueue việc nặng"]
    E --> F{"Còn event?"}
    F -->|Có| C
    F -->|Không| B
~~~

Event loop có thể quản lý nhiều socket, timer và callback mà không cần một thread riêng cho mỗi event. Nhưng một handler chạy lâu có thể chặn toàn bộ event loop, khiến các event khác không được xử lý kịp.

### Không block event loop

Các việc thường nên tránh thực hiện trực tiếp trong handler điều phối:

- Đọc tệp đồng bộ có thể chờ lâu.
- Gọi RPC hoặc database đồng bộ.
- Tính toán CPU nặng.
- Chờ lock có contention.
- Sleep hoặc chờ một task khác hoàn tất.

Có thể chuyển công việc nặng sang worker pool, dùng async I/O hoặc chia thành các bước nhỏ để event loop tiếp tục phục vụ sự kiện khác.

## 7. Mailbox và mô hình actor

Trong mô hình actor, mỗi actor thường có mailbox chứa message gửi tới nó. Actor xử lý message trong context sở hữu state của mình, thường theo thứ tự tuần tự trong một actor.

~~~mermaid
flowchart LR
    A["Actor A"] --> MB["Mailbox của B"]
    C["Actor C"] --> MB
    MB --> B["Actor B"]
    B --> S["State riêng của B"]
~~~

Mailbox giúp:

- Tách sender khỏi thời điểm receiver xử lý.
- Giữ state của actor trong một context có quyền sở hữu rõ ràng.
- Giảm nhu cầu lock trực tiếp trên state nếu chỉ actor đó được sửa.
- Cho phép queue hóa công việc và điều tiết tốc độ.

Tuy nhiên, mailbox có thể tăng vô hạn nếu sender nhanh hơn receiver. Actor vẫn cần giới hạn queue, backpressure, giám sát và chính sách khi message không xử lý được.

## 8. Wakeup: báo cho consumer biết queue có việc

Sau khi producer enqueue một item, consumer đang ngủ cần được đánh thức. Queue và wakeup mechanism phải phối hợp để không bỏ lỡ thông báo.

Một trình tự khái niệm:

~~~text
Producer:
    enqueue(item)
    nếu consumer đang ngủ hoặc queue vừa chuyển từ rỗng sang có item:
        signal_wakeup()

Consumer:
    while queue rỗng:
        wait_for_wakeup()
    item = dequeue()
    process(item)
~~~

Đây là mã giả. Việc kiểm tra queue, đánh dấu trạng thái ngủ và đăng ký chờ phải được đồng bộ đúng cách.

### Lost wakeup

Một lỗi phổ biến:

1. Consumer kiểm tra queue và thấy rỗng.
2. Producer enqueue item và gửi wakeup trước khi consumer đăng ký ngủ.
3. Consumer sau đó park.
4. Không còn wakeup mới, dù queue đã có item.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as Queue / wait state
    participant P as Producer
    C->>Q: Kiểm tra queue rỗng
    P->>Q: Enqueue item
    P->>C: Wakeup trước khi C park
    C->>Q: Đăng ký chờ và park
    Note over C: Item nằm trong queue nhưng consumer ngủ
~~~

Cách giải quyết thường dùng:

- Dùng primitive kết hợp kiểm tra và chờ nguyên tử.
- Bảo vệ predicate queue-empty và trạng thái waiter bằng cùng cơ chế đồng bộ.
- Sau wakeup luôn kiểm tra lại queue trong vòng lặp.
- Có cơ chế sequence counter hoặc event generation nếu API phù hợp.

Không nên dựa vào giả định một signal luôn được lưu lại cho consumer đến sau. Condition variable thường không phải event counter; semaphore hoặc queue có trạng thái có thể phù hợp hơn khi cần lưu số lượng notification.

## 9. Ordering: thứ tự sự kiện được giữ tới đâu?

Khi có nhiều event, thứ tự có thể quan trọng:

- Event thay đổi trạng thái phải được xử lý trước event sử dụng trạng thái mới.
- Message của cùng một producer có thể cần giữ thứ tự gửi.
- Nhiều producer có thể enqueue đồng thời, khiến thứ tự toàn cục không xác định.
- Nhiều worker có thể dequeue theo thứ tự nhưng hoàn tất theo thứ tự khác.

Các chính sách thường gặp:

| Chính sách | Bảo đảm | Giới hạn |
| --- | --- | --- |
| FIFO queue | Lấy item theo thứ tự enqueue được queue xác định | Nhiều producer đồng thời có thể không có thứ tự nghiệp vụ mong muốn |
| Per-producer ordering | Giữ thứ tự message từ từng producer | Không tạo thứ tự tổng giữa nhiều producer |
| Partitioned queue | Giữ thứ tự trong một partition/key | Các partition khác nhau xử lý độc lập |
| Priority queue | Ưu tiên event theo mức ưu tiên | Event ưu tiên thấp có thể bị starvation |
| Concurrent handlers | Nhiều event được xử lý song song | Completion order có thể khác dequeue order |

Nếu các event cập nhật cùng một state, có thể cần xử lý tuần tự theo key, dùng version/sequence number hoặc áp dụng kiểm tra trạng thái trước khi commit.

## 10. Event có thể bị gộp hoặc bỏ qua không?

Không phải mọi notification đều cần một queue item riêng. Một số event chỉ báo rằng trạng thái đã thay đổi và consumer chỉ cần đọc trạng thái mới nhất.

### Coalescing

**Coalescing** gộp nhiều notification tương tự thành một notification đang chờ:

- Nhiều thông báo “cửa sổ cần vẽ lại” có thể chỉ cần một lần redraw.
- Nhiều thay đổi cấu hình có thể gộp thành một lần reload trạng thái mới nhất.
- Nhiều thông báo “queue có dữ liệu” có thể gộp thành một wakeup, vì consumer sẽ drain queue.

Ví dụ:

~~~text
100 lần state_changed
    -> một pending notification
    -> handler đọc state mới nhất một lần
~~~

Coalescing giảm queue pressure nhưng chỉ đúng khi ý nghĩa event cho phép bỏ qua các trạng thái trung gian.

### Khi nào không được coalesce?

- Mỗi giao dịch phải được ghi nhận riêng.
- Mỗi message chứa payload khác nhau cần xử lý.
- Event biểu thị một lần tăng/giảm mà không thể suy ra từ state hiện tại.
- Audit log cần lưu đầy đủ chuỗi sự kiện.
- Event điều khiển thiết bị yêu cầu thực hiện đúng từng lệnh.

Phải phân biệt **state notification** với **event log**. Notification có thể chỉ nói “có thay đổi”; event log thường phải giữ từng sự kiện.

## 11. Queue đầy và overflow policy

Queue có giới hạn sẽ có thời điểm đầy. Khi đó producer cần biết phải làm gì:

| Chính sách | Hành vi | Trường hợp có thể phù hợp |
| --- | --- | --- |
| Block producer | Chờ đến khi có slot | Producer có thể chờ và backpressure được chấp nhận |
| Reject | Trả lỗi hoặc báo không nhận item | Không được mất dữ liệu và caller có thể xử lý lỗi |
| Drop newest | Bỏ event mới đến | Dữ liệu mới ít quan trọng hơn hoặc chỉ là telemetry |
| Drop oldest | Bỏ event cũ nhất | Chỉ cần trạng thái mới nhất hoặc dữ liệu gần hiện tại |
| Coalesce | Gộp event cùng loại/key | Notification có thể suy ra từ state mới nhất |
| Spill to durable storage | Ghi tạm ra nơi lưu trữ khác | Cần giữ dữ liệu nhưng RAM giới hạn |
| Apply backpressure | Giảm tốc hoặc tạm ngừng producer | Producer có thể điều tiết tốc độ |

Không có policy chung cho mọi event. Nếu event là lệnh giao dịch hoặc dữ liệu cần audit, drop có thể gây mất tính đúng đắn. Nếu event chỉ báo UI cần redraw, coalescing thường hợp lý.

### Bounded queue và memory safety

Queue không giới hạn có thể khiến hệ thống tăng RAM vô hạn khi producer nhanh hơn consumer. Bounded queue giới hạn memory footprint, nhưng cần quy định rõ hành vi khi đầy và tránh block producer trong context không được phép block như interrupt handler.

## 12. Backpressure và điều tiết producer

Backpressure truyền tín hiệu ngược từ consumer tới producer khi hệ thống không xử lý kịp.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -. "queue pressure / capacity" .-> P
~~~

Các cách điều tiết:

- Producer chờ slot trống.
- Giảm tốc độ phát event.
- Giới hạn số message đang outstanding.
- Chia sẻ quota giữa các producer.
- Tạm dừng subscription hoặc đọc socket khi queue gần đầy.
- Hạ mức chi tiết của telemetry khi tải cao.

Backpressure cần được áp dụng ở ranh giới có thể điều khiển. Nếu producer là interrupt phần cứng không thể dừng, driver có thể phải dùng ring buffer đủ lớn, drop theo policy hoặc báo overflow.

## 13. Payload: copy, reference hay chuyển ownership?

Khi enqueue event, queue có thể lưu:

- **Bản sao payload:** queue sở hữu bản sao độc lập.
- **Reference/pointer:** queue lưu tham chiếu tới object do nơi khác sở hữu.
- **Handle:** queue giữ một định danh tới tài nguyên được quản lý.
- **Ownership transfer:** producer chuyển quyền sở hữu payload cho consumer.
- **Shared immutable data:** nhiều bên đọc cùng dữ liệu không thay đổi.

Mỗi cách có trade-off:

| Cách truyền | Lợi ích | Rủi ro/cần quản lý |
| --- | --- | --- |
| Copy | Lifetime độc lập, dễ hiểu | Tốn CPU và memory bandwidth |
| Reference | Tránh copy payload lớn | Cần giữ object sống và đồng bộ mutation |
| Handle | Tách định danh khỏi vùng nhớ | Handle có thể hết hiệu lực hoặc tái sử dụng |
| Ownership transfer | Rõ bên chịu trách nhiệm giải phóng | Producer không được dùng tiếp sau khi chuyển |
| Shared immutable | Nhiều consumer đọc an toàn hơn | Cần safe publication và quản lý lifetime |

Không enqueue pointer tới biến stack hoặc buffer tạm rồi để handler đọc sau khi hàm producer đã trả về. Khi consumer xử lý, vùng nhớ đó có thể đã hết lifetime hoặc được tái sử dụng.

Với DMA hoặc I/O bất đồng bộ, payload cũng phải sống tới khi thiết bị/kernel báo completion theo hợp đồng API.

## 14. Event handler cần ngắn hay có thể xử lý lâu?

Độ dài handler phụ thuộc execution context:

- Interrupt/deferred callback có thể có giới hạn nghiêm ngặt.
- UI event loop cần handler ngắn để giữ giao diện phản hồi.
- Event loop mạng cần tránh block trên I/O hoặc CPU dài.
- Worker queue có thể xử lý việc nặng hơn nhưng vẫn cần giới hạn concurrency và thời gian giữ tài nguyên.

Một mẫu thường dùng:

~~~text
on_event(event):
    validate_minimal_metadata(event)
    enqueue(work_item)
    return

worker(work_item):
    load_or_validate_payload()
    perform_business_logic()
    update_state()
    publish_result()
~~~

Không phải mọi event đều cần enqueue thêm một lần nữa. Nếu dispatcher đã chạy trong worker context phù hợp, handler có thể xử lý trực tiếp. Mục tiêu là tránh thực hiện công việc không phù hợp trong context phát sinh, không phải thêm queue một cách máy móc.

## 15. Lỗi và retry khi xử lý event

Sau khi dequeue, handler có thể:

- Thành công.
- Thất bại tạm thời.
- Thất bại vĩnh viễn.
- Bị timeout hoặc cancellation.
- Crash trước khi ghi nhận kết quả.

Queue cần quy định:

- Event có được retry không?
- Retry bao nhiêu lần và theo backoff nào?
- Event lỗi có chuyển sang dead-letter queue không?
- Khi nào đánh dấu event đã xử lý?
- Nếu handler thực hiện side effect rồi crash trước acknowledgment thì điều gì xảy ra?

### At-most-once, at-least-once và exactly-once

- **At-most-once:** event được giao tối đa một lần; có thể mất nếu consumer lỗi ở thời điểm không thuận lợi.
- **At-least-once:** event được giao lại cho tới khi được xác nhận; consumer có thể nhận trùng.
- **Exactly-once effect:** mục tiêu bảo đảm hiệu ứng nghiệp vụ chỉ xảy ra một lần, thường cần idempotency, deduplication hoặc transaction phối hợp; không nên suy ra chỉ từ việc broker nói “exactly-once delivery”.

Với at-least-once, handler thường cần idempotent hoặc lưu event ID đã xử lý. Với at-most-once, phải chấp nhận hoặc xử lý khả năng mất event.

### Poison event

Một event luôn gây lỗi có thể bị retry mãi và chiếm queue. Có thể dùng giới hạn retry, dead-letter queue, quarantine hoặc cơ chế bỏ qua có ghi nhận. Không được âm thầm drop event quan trọng mà không có chính sách và metric.

## 16. Event ordering và state consistency

Khi một đối tượng nhận nhiều event liên tiếp, thứ tự xử lý có thể quyết định trạng thái cuối:

~~~text
E1: account_created
E2: balance_deposited
E3: account_suspended
~~~

Nếu E3 được xử lý trước E2 do nhiều worker chạy song song, kết quả có thể không đúng với quy tắc nghiệp vụ. Các lựa chọn:

- Xử lý tuần tự theo account ID.
- Partition queue theo key.
- Dùng sequence number/version và từ chối event cũ.
- Kiểm tra invariant trước khi cập nhật.
- Dùng transaction để cập nhật state và event offset một cách nhất quán.

Không cần tuần tự hóa toàn bộ hệ thống nếu chỉ các event cùng key phụ thuộc nhau. Partitioning giúp giữ ordering trong phạm vi cần thiết mà vẫn cho phép xử lý song song giữa các key.

## 17. Shutdown và vòng đời queue

Khi runtime hoặc service dừng, queue có thể vẫn còn event chưa xử lý. Cần quy định shutdown:

1. Ngừng nhận event mới hoặc chuyển producer sang trạng thái đóng.
2. Xác định event đang outstanding và event đã enqueue.
3. Chờ consumer hoàn tất trong một deadline nếu cần graceful shutdown.
4. Persist hoặc chuyển event chưa xử lý nếu yêu cầu durability.
5. Hủy công việc còn lại theo chính sách.
6. Giải phóng payload, handle và tài nguyên sau khi không còn consumer sử dụng.

### Drain hay discard?

- **Drain:** tiếp tục xử lý các event đã enqueue trước khi dừng.
- **Discard:** bỏ event còn pending theo policy.
- **Persist:** lưu event để lần chạy sau tiếp tục.
- **Handoff:** chuyển queue hoặc partition sang consumer khác.

Lựa chọn phụ thuộc event có thể mất hay không, thời gian shutdown tối đa và khả năng khôi phục. Không được giải phóng queue hoặc payload trong khi worker vẫn đang đọc chúng.

## 18. Tín hiệu hệ điều hành và giới hạn của signal handler

Trong một số hệ điều hành, từ “signal” chỉ primitive cụ thể dùng để thông báo process hoặc thread về một điều kiện. Signal handler có thể chạy trong context bất ngờ và có giới hạn về thao tác an toàn.

Ví dụ, trong môi trường POSIX, một asynchronous signal handler chỉ được gọi các thao tác thuộc nhóm async-signal-safe theo quy định. Không thể tùy ý lấy mutex thông thường, cấp phát bộ nhớ, ghi log qua thư viện phức tạp hoặc gọi callback không biết rõ reentrancy.

Một pattern thường gặp là:

- Handler ghi một cờ atomic hoặc gửi notification qua primitive được phép.
- Main loop hoặc worker context đọc cờ và enqueue/dispatch công việc thật.
- Công việc phức tạp được xử lý ngoài signal handler.

Chi tiết phụ thuộc loại signal và API. Synchronous fault signal có semantics khác signal thông báo bất đồng bộ thông thường; không nên áp dụng cùng một mẫu xử lý cho mọi loại.

## 19. Quan sát và đo lường event pipeline

Để biết queue có giúp hệ thống hay trở thành nút thắt, nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Queue depth** | Số event đang chờ |
| **Queue age** | Tuổi của event lâu nhất hoặc phân bố thời gian chờ |
| **Enqueue/dequeue rate** | Tốc độ producer và consumer |
| **Handler duration** | Thời gian xử lý mỗi event |
| **End-to-end event latency** | Từ lúc event phát sinh tới lúc xử lý hoàn tất |
| **Dropped/coalesced count** | Số event bị bỏ hoặc gộp theo policy |
| **Retry/dead-letter count** | Số event thất bại và được chuyển xử lý riêng |
| **Wakeup count** | Số lần consumer được đánh thức |
| **Queue full / backpressure count** | Tần suất producer bị điều tiết hoặc từ chối |
| **Consumer utilization** | Mức sử dụng worker/dispatcher |
| **Ordering violation / duplicate count** | Dấu hiệu event sai thứ tự hoặc được xử lý lặp |

### Cách điều tra

1. Gắn event ID, correlation ID và timestamp phát sinh.
2. Đo thời gian từ phát sinh tới enqueue, từ enqueue tới dequeue và từ dequeue tới hoàn tất.
3. So sánh enqueue rate với dequeue rate.
4. Xác định event nào bị coalesce, drop, retry hoặc dead-letter.
5. Kiểm tra handler có block event loop hoặc giữ lock quá lâu không.
6. Xác minh payload lifetime và ownership.
7. Kiểm tra queue có bảo đảm ordering phù hợp với key nghiệp vụ không.
8. Kiểm tra wakeup protocol và trạng thái shutdown.

Queue depth thấp không luôn có nghĩa hệ thống khỏe: consumer có thể xử lý event rất chậm nhưng producer cũng đang phát ít. Queue depth cao cũng có thể là burst ngắn được buffer có chủ đích. Hãy xem cả queue age, throughput và end-to-end latency.

## 20. Ví dụ thực tế

### Ví dụ A — Thiết bị mạng nhận packet

Thiết bị phát interrupt khi có packet. Phần xử lý tức thời ghi nhận descriptor và lên lịch deferred work. Worker lấy packet, xử lý protocol, cập nhật socket buffer rồi đánh thức thread hoặc event loop đang chờ dữ liệu.

Nếu xử lý toàn bộ protocol trong interrupt context, thời gian interrupt có thể kéo dài và ảnh hưởng thiết bị khác. Nếu queue đầy, driver cần policy phù hợp như drop packet, flow control hoặc điều tiết nhận.

### Ví dụ B — UI cần redraw

Một loạt thay đổi state phát ra nhiều notification redraw. UI thread đang bận. Runtime có thể coalesce các notification thành một pending redraw; khi UI thread xử lý, nó đọc state mới nhất và vẽ một lần.

Điều này phù hợp vì mục tiêu là hiển thị trạng thái hiện tại. Nếu mỗi event đại diện một frame cần phát lại chính xác, coalescing có thể làm mất dữ liệu.

### Ví dụ C — Worker hoàn tất task

Worker B hoàn thành một task và enqueue completion event vào mailbox của thread A. Thread A sở hữu state chính, nhận event rồi cập nhật state và thông báo caller. Worker B không sửa trực tiếp state của A, nhờ đó giảm nhu cầu lock chia sẻ.

### Ví dụ D — Queue của service bị đầy

Producer nhận 5.000 event mỗi giây nhưng consumer chỉ xử lý 3.000 event mỗi giây. Queue tăng liên tục. Tăng dung lượng queue chỉ trì hoãn thời điểm đầy; cần thêm consumer có kiểm soát, giảm tốc producer, partition theo key hoặc áp dụng load shedding theo mức quan trọng.

### Ví dụ E — Notification có thể gộp

Một thành phần gửi “configuration_changed” nhiều lần trong lúc reload liên tiếp. Queue có thể chỉ giữ một notification pending cho key cấu hình; handler đọc phiên bản mới nhất. Nhưng nếu mỗi thay đổi phải được audit, cần lưu từng event thay vì coalesce.

## 21. Nguyên tắc thực hành

1. **Giữ context phát sinh ngắn:** chỉ ghi nhận trạng thái tối thiểu và enqueue khi cần.
2. **Chọn consumer đúng:** UI state ở UI thread, state của actor ở actor, công việc CPU nặng ở worker phù hợp.
3. **Chọn queue theo topology:** SPSC/MPSC/MPMC theo số producer và consumer thật.
4. **Quy định ordering:** FIFO, per-key ordering hoặc versioning theo yêu cầu nghiệp vụ.
5. **Giới hạn queue:** có overflow policy, backpressure và metric rõ ràng.
6. **Coalesce có điều kiện:** chỉ gộp notification khi trạng thái trung gian không cần được xử lý riêng.
7. **Quản lý payload lifetime:** không giữ pointer tới vùng nhớ đã hết hiệu lực; xác định copy, reference hay ownership transfer.
8. **Tránh lost wakeup:** phối hợp kiểm tra queue, đăng ký chờ và park bằng primitive đúng.
9. **Giữ handler có giới hạn:** chuyển việc blocking hoặc CPU nặng sang execution context phù hợp.
10. **Xử lý lỗi có chủ đích:** retry, deduplicate, dead-letter hoặc drop theo policy.
11. **Shutdown có quy trình:** drain, persist, handoff hoặc discard trước khi giải phóng queue.
12. **Đo toàn pipeline:** queue depth, queue age, handler duration, drop rate và end-to-end latency.

## 22. Bài tập tự kiểm tra

**Câu 1.** Vì sao một interrupt handler thường chỉ ghi nhận công việc rồi chuyển sang deferred work?

**Gợi ý trả lời:** Interrupt context có giới hạn và cần phản hồi nhanh. Công việc nặng hoặc có thể block nên chạy ở worker/process context phù hợp.

**Câu 2.** Event khác task ở điểm nào?

**Gợi ý trả lời:** Event mô tả điều đã xảy ra; task là công việc cần thực thi để phản ứng với event.

**Câu 3.** Vì sao event loop không nên chạy một handler CPU-bound kéo dài?

**Gợi ý trả lời:** Handler chiếm event loop, làm các event và I/O completion khác bị trì hoãn.

**Câu 4.** Khi nào coalescing notification là hợp lý?

**Gợi ý trả lời:** Khi nhiều notification chỉ báo state đã thay đổi và consumer chỉ cần đọc state mới nhất, ví dụ redraw hoặc reload cấu hình.

**Câu 5.** Vì sao queue không giới hạn nguy hiểm?

**Gợi ý trả lời:** Nếu producer lâu dài nhanh hơn consumer, pending event và payload tăng không giới hạn, gây cạn bộ nhớ và tăng latency.

**Câu 6.** Lost wakeup có thể xảy ra như thế nào?

**Gợi ý trả lời:** Producer enqueue và signal giữa lúc consumer kiểm tra queue rỗng với lúc consumer đăng ký park; consumer có thể ngủ dù queue đã có item.

**Câu 7.** Queue FIFO có bảo đảm handler hoàn tất theo thứ tự enqueue không?

**Gợi ý trả lời:** Không nếu nhiều worker xử lý song song. FIFO có thể chỉ bảo đảm thứ tự dequeue; completion order có thể khác.

**Câu 8.** Tại sao không nên enqueue pointer tới biến cục bộ của producer?

**Gợi ý trả lời:** Biến có thể hết lifetime khi handler xử lý sau đó; consumer sẽ đọc vùng nhớ không còn hợp lệ hoặc đã bị tái sử dụng.

**Câu 9.** At-least-once delivery đòi hỏi consumer chú ý điều gì?

**Gợi ý trả lời:** Event có thể được giao trùng, nên handler cần idempotency hoặc deduplication để tránh side effect lặp.

## 23. Ghi nhớ

Chuyển thông báo vào queue giúp tách **nơi phát sinh sự kiện** khỏi **ngữ cảnh xử lý**. Producer ghi nhận event nhanh; queue giữ work item; dispatcher hoặc consumer xử lý ở thread, event loop, actor hay worker phù hợp. Mô hình này đặc biệt hữu ích khi context phát sinh bị giới hạn, khi cần tránh callback reentrancy hoặc khi muốn điều tiết tốc độ xử lý.

Queue không tự bảo đảm hệ thống đúng: cần chọn topology, ordering, payload ownership, wakeup protocol, overflow policy và shutdown semantics. Coalescing chỉ phù hợp với notification có thể suy ra từ state mới nhất; event nghiệp vụ cần giữ riêng phải được lưu và xử lý theo hợp đồng. **Một event chỉ được xem là xử lý xong khi handler hoàn tất và trạng thái/acknowledgment đã được ghi nhận theo đúng chính sách của hệ thống.**
