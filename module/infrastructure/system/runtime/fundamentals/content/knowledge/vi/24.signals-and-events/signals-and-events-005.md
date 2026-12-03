# Sự kiện đồng bộ với thao tác và thông báo đến bất kỳ thời điểm nào

## 1. Hai thời điểm một chương trình có thể nhận thông báo

Một runtime thường phải phản ứng với những điều xảy ra trong lúc chương trình đang thực hiện công việc: thao tác hoàn tất, dữ liệu sẵn sàng, timer hết hạn, kết nối bị đóng, một thiết bị phát tín hiệu hoặc một thành phần khác thay đổi trạng thái. Có thông báo được xử lý ngay trong luồng gọi hiện tại; cũng có thông báo được đưa tới chương trình vào một thời điểm độc lập với thao tác đang chạy.

**Sự kiện đồng bộ (synchronous event)** thường được phát và xử lý ngay trong luồng thực thi của thao tác gây ra sự kiện. Ví dụ, hàm `emit` gọi handler trực tiếp trước khi trả về; thao tác cập nhật object phát callback cho observer ngay trong call stack hiện tại.

**Thông báo bất đồng bộ (asynchronous notification)** được chuyển tới chương trình sau đó, qua event queue, event loop, worker thread, signal delivery hoặc cơ chế callback của hệ điều hành. Nó có thể tới khi chương trình đang làm việc khác, và thời điểm xử lý không nhất thiết trùng với thời điểm sự kiện xảy ra.

Bài học thuộc chương **Tín hiệu và sự kiện** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt xử lý đồng bộ với thông báo đến bất kỳ thời điểm nào, hiểu execution context, reentrancy, event queue, thứ tự giao nhận và cách thiết kế handler an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Event (sự kiện)** | Mô tả một việc đã xảy ra hoặc một trạng thái cần được quan tâm |
| **Notification (thông báo)** | Cơ chế báo cho thành phần khác biết sự kiện/trạng thái |
| **Synchronous dispatch** | Gọi handler ngay trong luồng/call stack phát sự kiện |
| **Asynchronous delivery** | Gửi thông báo để xử lý ở một thời điểm hoặc execution context khác |
| **Signal** | Tín hiệu thông báo; nghĩa cụ thể phụ thuộc runtime, OS hoặc framework |
| **Event loop** | Vòng lặp lấy sự kiện từ nguồn/queue và dispatch handler |
| **Event queue** | Hàng đợi lưu thông báo đang chờ xử lý |
| **Reentrancy** | Một thành phần bị gọi lại trước khi lần gọi trước hoàn tất |
| **Execution context** | Thread, task, callback hoặc ngữ cảnh mà handler thực sự chạy |
| **Delivery semantics** | Quy tắc về mất, lặp, gộp, thứ tự và xác nhận thông báo |

**Đồng bộ/bất đồng bộ ở đây nói về thời điểm dispatch và quan hệ với luồng gọi.** Nó không đồng nghĩa với có/không có thread khác. Một callback bất đồng bộ có thể chạy trên cùng thread ở lượt event loop sau; một event đồng bộ có thể được phát từ một thread bất kỳ và handler chạy ngay trên thread đó.

## 2. Sự kiện đồng bộ: handler chạy ngay trong thao tác phát

### 2.1. Mô hình gọi trực tiếp

Trong synchronous dispatch, thành phần phát sự kiện gọi từng handler ngay tại vị trí phát:

~~~text
perform_operation():
    update_state()
    emit("state_changed")
    continue_operation()

emit(event):
    for handler in subscribers:
        handler(event)
~~~

Thứ tự thực thi khái quát:

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Operation
    participant H as Handler
    C->>O: perform_operation()
    O->>O: update_state()
    O->>H: emit(event)
    H->>H: xử lý ngay trong call stack
    H-->>O: handler returns
    O->>O: continue_operation()
    O-->>C: return
~~~

Khi `perform_operation()` trả về, các handler đồng bộ đã được gọi xong theo contract của dispatcher. Điều này tạo quan hệ thời gian rõ ràng, dễ đọc và thuận tiện khi handler cần tham gia vào kết quả của thao tác.

### 2.2. Ví dụ observer đồng bộ

Một object có thể phát sự kiện sau khi giá trị thay đổi:

~~~text
set_temperature(value):
    old = temperature
    temperature = value
    emit_sync(TemperatureChanged(old, value))
    return
~~~

Observer được gọi ngay trong `set_temperature`. Nếu observer cập nhật UI state, ghi audit record hoặc kiểm tra invariant, tác động của nó xảy ra trước khi hàm setter trả về.

### 2.3. Ưu điểm

- Thứ tự dễ hiểu: thao tác phát, handler chạy, rồi caller tiếp tục.
- Không cần queue hoặc event loop để dispatch.
- Có thể trả kết quả hoặc báo lỗi handler trực tiếp cho caller theo contract.
- Dễ kiểm thử đơn vị vì lời gọi handler diễn ra ngay.
- Phù hợp với hook, validation, observer nội bộ và lifecycle callback cần chạy trong cùng thao tác.

### 2.4. Chi phí và rủi ro

- Handler chậm kéo dài thời gian của thao tác phát.
- Handler có thể gọi ngược vào object đang phát sự kiện.
- Handler có thể thay đổi danh sách subscriber khi dispatcher đang duyệt.
- Exception/error từ handler có thể lan ngược lên caller nếu API cho phép.
- Một handler block trên I/O hoặc lock có thể làm toàn bộ call stack bị giữ.

Synchronous dispatch đơn giản về trình tự, nhưng caller phải chịu toàn bộ latency và side effect của handler.

## 3. Thông báo bất đồng bộ: sự kiện được xử lý sau

### 3.1. Queue rồi dispatch

Trong asynchronous delivery, nguồn sự kiện tạo notification và đưa nó vào queue hoặc gửi tới một scheduler. Handler chạy sau khi consumer/event loop lấy được thông báo:

~~~text
perform_operation():
    update_state()
    post(event)
    continue_operation()
    return

event_loop:
    while running:
        event = queue.take()
        dispatch(event)
~~~

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Event queue
    participant L as Event loop
    participant H as Handler
    P->>P: update state
    P->>Q: post(event)
    P->>P: tiếp tục công việc
    P-->>P: return
    L->>Q: dequeue(event)
    Q-->>L: event
    L->>H: dispatch(event)
    H->>H: xử lý sau đó
~~~

Lời gọi `post` thường chỉ xác nhận thông báo đã được chấp nhận vào queue hoặc scheduler theo API. Nó không có nghĩa handler đã chạy xong.

### 3.2. “Bất kỳ thời điểm nào” có giới hạn bởi execution context

Thông báo có thể phát sinh bất cứ lúc nào so với logic nghiệp vụ, nhưng handler thường chỉ được chạy tại một điểm mà runtime cho phép:

- Event loop lấy event ở lượt kế tiếp.
- Worker thread nhận item khi có slot.
- Runtime dispatch callback sau khi operation I/O hoàn tất.
- OS chuyển signal tới thread được chọn theo quy tắc hệ thống.
- Interrupt handler chạy trong ngữ cảnh interrupt, còn phần việc nặng được defer.

Do đó, “đến bất kỳ thời điểm nào” không có nghĩa mọi callback có thể chen vào giữa bất kỳ instruction nào. Runtime, scheduler, OS và protocol quy định nơi thông báo được nhận và nơi handler được thực thi.

### 3.3. Ưu điểm

- Caller không phải đợi handler hoàn tất.
- Có thể tách producer khỏi consumer.
- Có thể gom, ưu tiên, giới hạn hoặc phân phối event qua nhiều worker.
- Phù hợp với I/O completion, timer, UI event, message queue và telemetry.
- Handler có thể chạy trên thread/task phù hợp thay vì giữ call stack của producer.

### 3.4. Chi phí và rủi ro

- Có độ trễ từ lúc phát tới lúc xử lý.
- Event có thể bị mất, trùng, gộp hoặc xử lý sai thứ tự tùy queue/protocol.
- Shared state có thể thay đổi trước khi handler chạy.
- Cần quản lý queue capacity, backpressure và shutdown.
- Lỗi handler không thể tự động trả ngược về caller đã phát event.

## 4. So sánh synchronous event và asynchronous notification

| Tiêu chí | Synchronous dispatch | Asynchronous delivery |
|---|---|---|
| Thời điểm handler chạy | Ngay trong call stack phát | Sau đó qua queue/scheduler/runtime |
| Caller trả về | Thường sau khi handler hoàn tất | Thường không đợi handler |
| Execution context | Thường là thread phát event | Có thể là cùng thread ở lượt sau hoặc thread khác |
| Latency của caller | Bao gồm thời gian handler | Chủ yếu gồm chi phí enqueue/post |
| Error propagation | Có thể trả/lây lỗi trực tiếp | Cần error channel, logging hoặc callback riêng |
| Ordering | Theo thứ tự gọi handler trong dispatcher | Theo queue, source và scheduling policy |
| Reentrancy | Dễ xảy ra ngay trong call stack | Vẫn có thể xảy ra nếu handler post/dispatch lồng nhau |
| Backpressure | Caller bị chậm trực tiếp | Cần queue bound hoặc flow control |
| Phù hợp | Hook, validation, observer nội bộ | Timer, I/O, UI, signal, message và background work |

Không thể kết luận synchronous luôn nhanh hơn hay asynchronous luôn mở rộng tốt hơn. Synchronous tránh queue overhead nhưng giữ caller; asynchronous tách thời gian nhưng thêm queueing, scheduling và quản lý lifetime.

## 5. Event, signal và state: thông báo không phải trạng thái

### 5.1. Event mô tả điều đã xảy ra

Ví dụ:

- `FileReady`: dữ liệu file đã sẵn sàng.
- `ConnectionClosed`: kết nối đã đóng.
- `TimerExpired`: timer đã tới hạn.
- `ConfigurationChanged`: cấu hình vừa thay đổi.

Event thường mang thông tin về một lần xảy ra, như timestamp, source ID, version hoặc payload.

### 5.2. State mô tả điều đang đúng

Ví dụ:

- `connection.is_open == false`.
- `queue.size == 0`.
- `service.is_shutting_down == true`.
- `cache.version == 42`.

Một notification `ConnectionClosed` có thể bị bỏ lỡ hoặc đến trễ; state `is_open == false` vẫn mô tả trạng thái hiện tại nếu được đọc đồng bộ đúng cách.

### 5.3. Edge-triggered và level-triggered

Có hai cách tư duy phổ biến:

- **Edge-triggered:** thông báo về một lần chuyển trạng thái, ví dụ “queue vừa chuyển từ rỗng sang không rỗng”.
- **Level-triggered:** thông báo hoặc điều kiện tiếp tục đúng khi trạng thái vẫn còn, ví dụ “queue hiện không rỗng”.

Nếu consumer chỉ xử lý một item sau edge notification rồi không kiểm tra lại queue, các item còn lại có thể bị bỏ quên nếu không có edge mới. Với level-triggered, consumer có thể tiếp tục được báo khi điều kiện vẫn đúng. Semantics cụ thể tùy API event/notification.

### 5.4. Notification không nên là nguồn sự thật duy nhất

Nếu việc bỏ lỡ một notification làm mất trạng thái quan trọng, hãy lưu state hoặc event bền vững ở nơi phù hợp. Handler nhận thông báo rồi đọc lại state/version để xác nhận điều gì đang đúng. Đây là cách giảm lỗi do thông báo trễ, trùng hoặc bị gộp.

## 6. Callback đồng bộ có thể tạo reentrancy

### 6.1. Reentrancy xảy ra như thế nào?

Một handler đồng bộ có thể gọi lại object đang phát event:

~~~text
object.update():
    state = UPDATING
    emit_sync("changing")
    state = UPDATED

handler("changing"):
    object.update()   // gọi lồng vào thao tác đang chạy
~~~

Object có thể bị gọi lại khi state mới chỉ cập nhật một phần. Nếu invariant tạm thời bị phá vỡ, lần gọi lồng có thể đọc dữ liệu chưa hoàn chỉnh hoặc gây đệ quy vô hạn.

### 6.2. Reentrancy không nhất thiết cần nhiều thread

Chỉ một thread cũng có thể re-enter thông qua callback, event handler, destructor/finalizer, hook hoặc message dispatch lồng nhau. Vì vậy mutex không tự giải quyết mọi vấn đề reentrancy; cùng thread có thể gọi lại logic trong lúc thao tác trước chưa hoàn tất.

### 6.3. Cách thiết kế giảm rủi ro

- Cập nhật state về invariant hợp lệ trước khi phát event.
- Không gọi external handler khi object đang ở trạng thái nửa hoàn tất.
- Dùng state machine có trạng thái chuyển tiếp rõ ràng.
- Hoãn dispatch tới sau khi thao tác kết thúc nếu semantics cho phép.
- Ngăn hoặc phát hiện reentrant call trong vùng không an toàn.
- Sao chép subscriber list hoặc xác định quy tắc subscribe/unsubscribe khi đang dispatch.

## 7. Asynchronous delivery không loại bỏ reentrancy

Event queue thường giúp tách handler khỏi call stack hiện tại, nhưng reentrancy vẫn có thể xuất hiện:

- Handler phát một event khác và event loop dispatch lồng ngay.
- Framework cho phép nested event loop hoặc modal loop.
- Callback đồng bộ được gọi từ handler bất đồng bộ.
- Worker xử lý event A rồi gọi code làm event B được dispatch ngay trên cùng context.

Một event loop thông thường có thể tránh dispatch lồng bằng cách chỉ xử lý event mới sau khi handler hiện tại trả về. Tuy nhiên, không phải framework nào cũng bảo đảm điều đó. Cần đọc contract về nested dispatch, microtask/macrotask hoặc callback scheduling.

## 8. Execution context: handler chạy ở đâu?

Thông báo có thể được phát từ một context nhưng handler chạy ở context khác. Đây là thông tin quan trọng để xác định quyền truy cập state, thread affinity và khả năng block.

| Nguồn thông báo | Context xử lý thường gặp | Lưu ý |
|---|---|---|
| Synchronous observer | Thread phát event | Handler giữ call stack và có thể kéo dài thao tác |
| Event loop callback | Thread sở hữu event loop | Handler dài có thể chặn các event khác |
| Worker queue | Một worker trong pool | Thứ tự giữa nhiều worker có thể khác thứ tự enqueue |
| I/O completion | Event loop hoặc completion worker | Cần hiểu buffer/handle lifetime |
| UI event | UI/main thread | Handler dài làm giao diện không phản hồi |
| OS signal | Thread được OS chọn theo signal mask/rules | Handler có giới hạn nghiêm ngặt về thao tác an toàn |
| Hardware interrupt | Interrupt context | Không phải ngữ cảnh thích hợp cho xử lý nặng hoặc blocking |

### 8.1. Thread affinity

Một số object chỉ được phép truy cập từ một thread, ví dụ UI object gắn với main thread. Event có thể đến từ worker thread nhưng handler cần marshal/post về UI event loop trước khi chạm vào object đó.

### 8.2. Shared state

Nếu handler chạy trên thread khác, state dùng chung cần synchronization phù hợp: mutex, atomic, message passing hoặc ownership transfer. Việc “được gọi bởi event” không tự làm dữ liệu thread-safe.

### 8.3. Không block event loop

Nếu handler trên event-loop thread thực hiện I/O blocking hoặc tính toán dài, event loop không thể xử lý event tiếp theo trên thread đó. Có thể tách công việc nặng sang worker pool rồi post kết quả về event loop.

## 9. Event queue và event loop

### 9.1. Vai trò của queue

Event queue lưu thông báo đã phát nhưng chưa được xử lý. Nó tách thời điểm producer tạo event khỏi thời điểm consumer dispatch:

~~~mermaid
flowchart LR
    A["Timer / I/O / Producer"] --> Q["Event queue"]
    B["External notification"] --> Q
    C["Application event"] --> Q
    Q --> L["Event loop"]
    L --> H1["Handler A"]
    L --> H2["Handler B"]
~~~

Queue có thể FIFO, priority-based, partitioned hoặc có nhiều hàng đợi cho loại event khác nhau. Không nên giả định mọi event từ mọi source có một thứ tự toàn cục.

### 9.2. Event loop

Event loop thường lặp:

1. Chờ event hoặc completion.
2. Lấy event phù hợp.
3. Dispatch handler.
4. Xử lý timer, I/O completion hoặc task continuation.
5. Tiếp tục vòng lặp.

Một event loop có thể dùng một thread hoặc nhiều thread. Với event loop đơn thread, handler dài sẽ chặn event khác; với loop đa thread, cần xử lý concurrency và ordering.

### 9.3. Queue đầy

Nếu producer nhanh hơn event loop, queue tăng. Runtime cần một chính sách:

- Giới hạn capacity và áp dụng backpressure.
- Từ chối event mới.
- Drop event không quan trọng.
- Gộp nhiều event cùng loại.
- Ưu tiên event quan trọng.
- Chuyển một phần công việc sang worker pool.

Không giới hạn queue có thể làm memory tăng và event cũ mất giá trị trước khi được xử lý.

## 10. Thứ tự, duplicate, coalescing và mất thông báo

### 10.1. Ordering

Một FIFO queue có thể giữ thứ tự enqueue trong cùng queue. Nhưng nếu nhiều producer enqueue đồng thời, thứ tự giữa chúng phụ thuộc điểm đồng bộ hóa. Nếu nhiều worker xử lý song song, completion order có thể khác enqueue order.

Nếu nghiệp vụ yêu cầu thứ tự theo entity/key, có thể partition queue theo key hoặc serialize các event của cùng entity.

### 10.2. Duplicate delivery

Một notification có thể được gửi lại do retry, reconnect hoặc broker redelivery. Handler nên xác định event có thể xử lý idempotently hay cần event ID/deduplication.

### 10.3. Coalescing

Một số event có thể gộp, ví dụ nhiều thông báo `window_resized` liên tiếp chỉ cần xử lý kích thước mới nhất. Nhưng event như `payment_received` hoặc `increment_counter` không thể tùy tiện gộp nếu mỗi lần xảy ra mang ý nghĩa riêng.

### 10.4. Lost notification

Event queue trong memory có thể mất event khi process crash. Một signal không được lưu thành trạng thái có thể xảy ra trước khi listener đăng ký. Nếu event quan trọng, cần lưu state/version, durable queue hoặc protocol replay.

### 10.5. Delivery semantics

| Semantics | Ý nghĩa |
|---|---|
| **At-most-once** | Không giao lại; có thể mất event |
| **At-least-once** | Retry để tăng khả năng giao; có thể duplicate |
| **Coalesced/latest-state** | Nhiều update được gộp thành trạng thái mới nhất |
| **Durable/replayable** | Event được lưu để consumer có thể đọc lại theo retention/offset |

Đây là semantics của hệ thống dispatch/broker, không phải thuộc tính mặc định của mọi event API.

## 11. Signal của hệ điều hành và callback thông thường

Từ “signal” được dùng ở nhiều tầng. Cần phân biệt signal của framework với signal do OS cung cấp.

### 11.1. OS signal

Trên các hệ Unix-like, signal là cơ chế thông báo tới process hoặc thread về một sự kiện như yêu cầu dừng, lỗi phần cứng được phát hiện hoặc child process thay đổi trạng thái. Signal có thể được gửi từ process khác, kernel hoặc chính process.

Signal delivery có quy tắc riêng về mask, disposition, thread đích và thời điểm kernel chuyển điều khiển tới signal handler. Nó không giống callback event loop thông thường.

### 11.2. Signal handler có giới hạn nghiêm ngặt

Signal handler có thể chạy ở thời điểm bất ngờ so với luồng chương trình. Trong POSIX, chỉ một tập thao tác được quy định là async-signal-safe. Không nên gọi tùy tiện:

- Hàm cấp phát bộ nhớ hoặc thao tác heap.
- Logging phức tạp hoặc stdio có lock nội bộ.
- Mutex, condition variable hoặc API không async-signal-safe.
- Code có thể re-enter thư viện đang bị ngắt giữa thao tác.

Handler thường nên làm rất ít: đặt một cờ an toàn theo quy tắc nền tảng, ghi vào self-pipe/eventfd nếu được hỗ trợ, hoặc đánh thức event loop bằng cơ chế chuyên dụng. Phần xử lý nặng được defer sang context bình thường.

### 11.3. Không phải mọi notification đều là OS signal

Callback của framework, event của GUI, message broker event, I/O completion và hardware interrupt có semantics khác nhau. Chỉ vì API đặt tên `signal` hoặc `event` không có nghĩa nó chịu quy tắc POSIX signal.

## 12. Hardware interrupt và deferred work

Thiết bị có thể phát interrupt để báo CPU rằng một sự kiện phần cứng đã xảy ra, chẳng hạn dữ liệu mạng tới hoặc thao tác I/O hoàn tất. Interrupt handler chạy trong context đặc biệt, thường cần xử lý nhanh và tránh thao tác có thể block.

Kernel có thể defer phần xử lý còn lại sang bottom half, tasklet, work queue hoặc thread tùy hệ điều hành. Mô hình khái quát:

~~~mermaid
flowchart TD
    A["Device raises interrupt"] --> B["Interrupt handler"]
    B --> C["Acknowledge / capture minimal state"]
    C --> D["Schedule deferred work"]
    D --> E["Worker / kernel thread"]
    E --> F["Complete heavier processing"]
    F --> G["Notify application if needed"]
~~~

Điều này tương tự ý tưởng asynchronous notification: xử lý tối thiểu ở context nhạy cảm, rồi chuyển phần việc nặng tới context phù hợp. Tuy nhiên, interrupt là cơ chế phần cứng/kernel, không phải event callback thông thường của ứng dụng.

## 13. Đồng bộ event với thao tác và notification đến sau

Một thao tác có thể phát event đồng bộ để báo state đã thay đổi, đồng thời post notification bất đồng bộ cho thành phần khác:

~~~text
update_configuration(new_value):
    validate(new_value)
    lock(config_mutex)
    config = new_value
    version += 1
    unlock(config_mutex)

    emit_sync("configuration_committed", version)
    post_async("configuration_changed", version)
~~~

Hai thông báo có thể phục vụ mục đích khác nhau:

- Event đồng bộ cho observer nội bộ cần chạy ngay trước khi thao tác trả về.
- Notification bất đồng bộ cho cache refresh, telemetry hoặc component khác không cần giữ call stack của caller.

Nếu cả hai cùng đại diện một state transition, cần định nghĩa thứ tự và semantics. Không nên để hai handler cùng sửa một state theo hai đường không đồng bộ mà không có version hoặc quy tắc idempotency.

### 13.1. Version number giúp phát hiện event cũ

Nếu event bất đồng bộ có thể đến trễ hoặc đảo thứ tự, gắn version/sequence number cho state transition. Consumer chỉ áp dụng event mới hơn version đã xử lý, hoặc phát hiện gap để đọc lại state.

### 13.2. Không dựa vào notification thay cho state query

Notification có thể chỉ là lời nhắc “hãy kiểm tra lại”. Khi handler chạy, state đã có thể thay đổi thêm. Nếu cần trạng thái hiện tại, hãy đọc state có synchronization; nếu cần mọi transition, cần event log/queue có delivery semantics phù hợp.

## 14. Đăng ký, hủy đăng ký và lifetime của handler

### 14.1. Subscription lifecycle

Một listener thường có vòng đời:

1. Đăng ký handler.
2. Nhận event.
3. Có thể tạm pause hoặc thay đổi subscription.
4. Hủy đăng ký.
5. Giải phóng object/closure được handler tham chiếu.

Nếu publisher giữ reference tới handler sau khi object đã bị hủy, event tiếp theo có thể gọi vào vùng nhớ không còn hợp lệ hoặc giữ object sống lâu hơn dự kiến.

### 14.2. Unsubscribe trong lúc dispatch

Một handler có thể tự unsubscribe hoặc hủy một listener khác trong khi dispatcher đang duyệt subscriber list. API cần quy định:

- Danh sách subscriber được snapshot trước khi dispatch hay duyệt trực tiếp?
- Unsubscribe có hiệu lực ngay hay từ event kế tiếp?
- Handler đã được chọn có vẫn chạy nếu bị unsubscribe giữa lúc dispatch?
- Có thể đăng ký listener mới và nhận event hiện tại không?

Nếu không có contract rõ, có thể xảy ra iterator invalidation, bỏ sót listener hoặc gọi handler đã hết lifetime.

### 14.3. Weak reference và subscription token

Một số framework dùng weak reference để publisher không giữ listener sống mãi; framework khác trả subscription token để caller chủ động dispose/unsubscribe. Cần chọn mô hình ownership rõ ràng và đảm bảo unsubscribe trước khi giải phóng state mà handler truy cập.

### 14.4. Pending asynchronous event

Hủy subscription không nhất thiết loại bỏ event đã nằm trong queue. Nếu handler không còn hợp lệ, dispatcher cần kiểm tra token/generation hoặc lifetime khi dequeue. Với event quan trọng, cần xác định việc unsubscribe có hủy pending delivery hay chỉ ngăn event mới.

## 15. Cancellation và shutdown

Một hệ thống event cần dừng có trật tự:

- Ngăn producer tạo event mới.
- Đánh dấu state shutdown.
- Đánh thức event loop/worker đang chờ.
- Chọn drain pending event hay drop theo policy.
- Hủy subscription hoặc ngăn handler mới bắt đầu.
- Chờ handler đang chạy hoàn tất nếu cần.
- Giải phóng queue, timer, handle và callback state sau khi không còn consumer sử dụng.

### 15.1. Drain hay discard?

**Drain** xử lý hết event đang chờ trước khi dừng. Phù hợp với công việc quan trọng cần hoàn tất, nhưng shutdown có thể kéo dài nếu queue lớn hoặc handler bị treo.

**Discard** bỏ event chưa xử lý và dừng nhanh. Chỉ phù hợp khi event có thể tái tạo từ state khác hoặc không quan trọng.

### 15.2. Race giữa shutdown và post

Producer có thể post event cùng lúc consumer bắt đầu shutdown. Cần đồng bộ state và queue để xác định event được chấp nhận trước shutdown hay bị từ chối sau shutdown. Nếu chỉ kiểm tra cờ shutdown rồi enqueue bằng hai thao tác riêng, event có thể lọt vào queue sau khi consumer đã thoát.

### 15.3. Handler đang chạy

Shutdown có thể chờ handler hiện tại, yêu cầu cancellation cooperative hoặc cho phép handler hoàn tất sau khi resource khác đã đóng. Phương án cuối nguy hiểm nếu handler vẫn truy cập resource đã giải phóng. Cần xác định thứ tự dừng và ownership của dependency.

## 16. Lỗi và exception trong handler

### 16.1. Synchronous handler

Trong synchronous dispatch, API có thể:

- Cho exception lan ngược về caller.
- Bắt lỗi, ghi log rồi tiếp tục handler tiếp theo.
- Dừng dispatch ngay tại handler lỗi.
- Trả danh sách kết quả/lỗi cho caller.

Semantics phải rõ vì handler lỗi có thể làm thao tác phát event thất bại dù state đã được cập nhật trước đó.

### 16.2. Asynchronous handler

Trong asynchronous delivery, caller thường đã trả về trước khi handler chạy. Lỗi cần đi qua error callback, failed task, dead-letter queue, logging hoặc telemetry. Nếu không có error channel, exception có thể bị bỏ qua hoặc chỉ xuất hiện ở nơi khó quan sát.

### 16.3. Retry handler

Retry chỉ an toàn nếu handler idempotent hoặc có cơ chế deduplicate. Nếu handler gửi email, trừ tiền hoặc tạo tài nguyên bên ngoài rồi lỗi trước ACK, retry có thể lặp side effect. Cần transaction/outbox/idempotency key tùy nghiệp vụ.

## 17. Timer và notification theo thời gian

Timer là một nguồn event thường gặp:

- One-shot timer phát một lần sau deadline.
- Periodic timer phát theo chu kỳ.
- Timeout báo một thao tác đã chờ quá lâu.
- Watchdog báo một tiến trình không tiến triển như kỳ vọng.

Thời điểm timer được xử lý có thể trễ so với deadline vì scheduler, event loop bận hoặc hệ thống quá tải. Timer event thường biểu thị “deadline đã đến hoặc đã qua”, không bảo đảm handler bắt đầu đúng chính xác thời điểm đó.

### 17.1. Fixed-rate và fixed-delay

- **Fixed-rate:** lịch dự kiến dựa trên mốc thời gian định kỳ; nếu handler chậm, event có thể dồn hoặc bỏ qua tùy API.
- **Fixed-delay:** lần kế tiếp được lên lịch sau khi lần xử lý trước hoàn tất cộng thêm delay.

Hai cách tạo hành vi khác nhau khi handler mất nhiều thời gian hơn chu kỳ. Cần chọn theo semantics workload.

### 17.2. Coalescing timer events

Nếu event loop bận, nhiều tick có thể được gộp thành một notification “timer đã trễ” thay vì phát đủ từng tick. Điều này phù hợp với refresh UI hoặc kiểm tra trạng thái hiện tại; không phù hợp nếu mỗi tick đại diện một đơn vị nghiệp vụ phải đếm chính xác.

## 18. Ví dụ: I/O completion và event loop

Một runtime bất đồng bộ có thể gửi yêu cầu đọc file hoặc socket rồi tiếp tục xử lý công việc khác. Khi I/O hoàn tất, OS/runtime post completion event:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime
    participant OS as OS I/O subsystem
    participant L as Event loop
    A->>R: start_async_read()
    R->>OS: submit I/O request
    R-->>A: return pending task
    A->>A: làm công việc khác
    OS-->>R: I/O completion
    R->>L: enqueue completion event
    L->>A: resume continuation/handler
    A->>A: xử lý dữ liệu
~~~

Completion event báo I/O đã đạt một mốc được API định nghĩa. Caller vẫn cần kiểm tra số byte thực tế, EOF, lỗi và lifetime của buffer. Một completion không nhất thiết có nghĩa toàn bộ protocol message đã nhận đủ nếu ứng dụng đang đọc byte stream.

## 19. Đo lường và chẩn đoán hệ thống event

| Chỉ số | Ý nghĩa |
|---|---|
| **Events produced** | Số event được phát |
| **Events enqueued/delivered** | Số event được queue chấp nhận và dispatch |
| **Queue depth** | Số event đang chờ |
| **Queue age** | Event cũ nhất đã chờ bao lâu |
| **Dispatch latency** | Thời gian từ phát tới bắt đầu handler |
| **Handler duration** | Thời gian xử lý handler |
| **Dropped/coalesced count** | Số event bị bỏ hoặc gộp |
| **Duplicate count** | Số event được giao lặp |
| **Handler failures** | Lỗi trong callback/handler |
| **Reentrant invocation count** | Số lần một handler/object bị gọi lồng |
| **Shutdown drain time** | Thời gian xử lý hết event khi dừng |

### 19.1. Một số dấu hiệu

- Event queue tăng liên tục: producer nhanh hơn consumer hoặc handler quá chậm.
- Event phát đúng nhưng handler chạy muộn: event loop bận hoặc worker pool thiếu capacity.
- UI không phản hồi: handler đồng bộ trên UI thread chạy quá lâu.
- Handler chạy hai lần: retry/redelivery hoặc đăng ký trùng subscription.
- Event bị xử lý trên thread lạ: thiếu marshal về thread có affinity.
- Crash ngẫu nhiên sau unsubscribe: pending event gọi handler đã hết lifetime.
- State mới bị ghi đè bởi event cũ: thiếu version/sequence check.

### 19.2. Trace event lifecycle

Với event quan trọng, có thể gắn event ID và ghi các mốc:

1. Event created.
2. Event enqueued.
3. Event dequeued.
4. Handler started.
5. Handler completed hoặc failed.
6. ACK/retry/discard.

Không nên log payload nhạy cảm. Có thể ghi source ID, event type, version, timestamp và correlation ID để theo dõi luồng.

## 20. Chọn synchronous hay asynchronous dispatch

| Nhu cầu | Cách cân nhắc |
|---|---|
| Caller cần kết quả handler ngay | Synchronous dispatch hoặc API trả kết quả rõ ràng |
| Handler rất ngắn và nội bộ | Synchronous có thể đơn giản hơn |
| Handler có I/O hoặc công việc dài | Asynchronous queue/worker |
| Cần giữ thread affinity | Post về event loop/thread sở hữu object |
| Event có thể phát dồn | Bounded queue, coalescing hoặc backpressure |
| Mỗi event phải được lưu và replay | Durable event log/broker |
| Notification có thể đến từ OS/interrupt | Defer sang execution context an toàn |
| Cần giảm coupling giữa producer/consumer | Asynchronous message/event channel |

Không nên chuyển tất cả callback thành async một cách máy móc. Thay đổi dispatch timing có thể làm đổi semantics: caller có thể không còn quan sát được lỗi handler, state có thể thay đổi trước lúc handler chạy và thứ tự hoàn tất có thể khác.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Synchronous nghĩa là chạy trên main thread.” | Nó nói handler chạy ngay trong call stack hiện tại; thread có thể là bất kỳ thread nào phát event. |
| “Asynchronous nghĩa là luôn có thread khác.” | Event loop có thể dispatch callback bất đồng bộ trên cùng một thread ở lượt sau. |
| “Post event thành công nghĩa handler đã chạy.” | Thường chỉ có nghĩa event được chấp nhận vào queue/scheduler. |
| “Notification chính là state.” | Notification báo có thay đổi; state là dữ liệu mô tả điều đang đúng. |
| “Mỗi event được giao đúng một lần.” | Có thể mất, duplicate, retry hoặc coalesce tùy delivery semantics. |
| “FIFO queue bảo đảm completion order.” | Nhiều worker có thể hoàn tất khác thứ tự enqueue. |
| “Async loại bỏ reentrancy.” | Nested dispatch hoặc callback lồng vẫn có thể tạo reentrancy. |
| “Callback đồng bộ luôn an toàn vì chỉ có một thread.” | Reentrancy và shared state tạm thời vẫn có thể gây lỗi. |
| “OS signal giống event callback framework.” | Signal có execution rules và giới hạn async-signal-safe riêng. |
| “Interrupt handler có thể làm mọi việc như thread bình thường.” | Interrupt context cần xử lý tối thiểu; công việc nặng thường được defer. |
| “Unsubscribe nghĩa không còn callback nào đang chờ.” | Pending event có thể vẫn giữ reference hoặc dispatch theo contract API. |
| “Timer chạy đúng chính xác deadline.” | Scheduler/event loop có thể xử lý trễ. |
| “Notify có thể thay thế state hoặc durable log.” | Event quan trọng cần state/version hoặc storage/replay phù hợp. |

## 22. Cách tư duy về sự kiện đồng bộ và thông báo bất kỳ thời điểm nào

~~~text
                 EVENT OCCURS
                      |
              CHỌN DISPATCH SEMANTICS
                  /         \
             SYNCHRONOUS   ASYNCHRONOUS
                 |             |
          CALL HANDLER      ENQUEUE / SIGNAL
                 |             |
          SAME CALL STACK   EVENT LOOP / WORKER
                 |             |
          HANDLER RETURNS   HANDLER RUNS LATER
                 |             |
          CALLER CONTINUES  CHECK STATE / VERSION
                  \           /
              ERROR / ORDER / LIFETIME
                      |
            SHUTDOWN / CANCEL / OBSERVE
~~~

Synchronous event được dispatch ngay trong thao tác phát, nên handler nằm trong call stack và ảnh hưởng trực tiếp tới latency/kết quả của caller. Asynchronous notification được chuyển qua queue, event loop, worker hoặc cơ chế OS; nó có thể được xử lý sau khi state đã thay đổi thêm và cần quy tắc về thứ tự, duplicate, cancellation cùng lifetime.

Khi thiết kế hệ thống event, hãy xác định **ai phát thông báo, handler chạy trong execution context nào, caller có đợi handler không, notification có lưu trạng thái hay chỉ là lời nhắc, event có thể mất/lặp/gộp không, state được bảo vệ ra sao và shutdown xử lý pending event thế nào**. Phân biệt rõ thời điểm sự kiện xảy ra với thời điểm handler chạy giúp tránh reentrancy, race condition, xử lý sai thứ tự và nghẽn event loop trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
