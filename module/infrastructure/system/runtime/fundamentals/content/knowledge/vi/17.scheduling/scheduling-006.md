# Đánh thức công việc sau khi có dữ liệu, tín hiệu hoặc tài nguyên

Một đơn vị công việc không phải lúc nào cũng có thể chạy ngay khi được tạo. Nó có thể phải chờ dữ liệu đến, chờ một sự kiện, chờ khóa được nhả, chờ buffer trống hoặc chờ một thao tác I/O hoàn tất. Khi điều kiện chờ thay đổi, runtime cần làm cho công việc có thể tiếp tục và scheduler cần đưa nó trở lại trạng thái runnable.

Quá trình này thường được gọi là **đánh thức (wake-up)**. Đánh thức không có nghĩa công việc lập tức chạy trên CPU; nó thường chỉ có nghĩa điều kiện chờ có thể đã thay đổi và công việc cần được kiểm tra hoặc đưa vào hàng đợi sẵn sàng. Scheduler quyết định khi nào và trên worker/CPU nào công việc được thực thi.

Bài học thuộc chương **Lập lịch** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ bao gồm luồng hệ điều hành, user-level task, event loop, worker pool, tiến trình và thiết bị; API cụ thể tùy nền tảng.

## 1. Vì sao công việc phải chờ?

Một công việc có thể chưa đủ điều kiện để tiếp tục:

- Một socket chưa có dữ liệu để đọc.
- Một queue đang rỗng và consumer cần đợi thông điệp.
- Một buffer đầy, producer phải đợi consumer lấy bớt dữ liệu.
- Một mutex đang được luồng khác giữ.
- Một thao tác đọc tệp hoặc yêu cầu thiết bị chưa hoàn tất.
- Một timer chưa tới hạn.
- Một worker đang bận và tác vụ phải đợi tài nguyên thực thi.
- Một tiến trình đang chờ tín hiệu hoặc trạng thái từ tiến trình khác.

Nếu công việc không thể tiến triển, runtime có thể đưa nó vào trạng thái **waiting/blocked** thay vì để nó liên tục chiếm CPU. Khi điều kiện thay đổi, cơ chế notification hoặc wake-up báo cho runtime biết cần xem xét công việc đó.

### 1.1. Chờ khác với vòng lặp kiểm tra liên tục

Một cách đơn giản nhưng thường tốn CPU là polling:

```text
while queue_is_empty():
    kiểm_tra_lại()
process_next_item()
```

Khi không có dữ liệu, CPU vẫn liên tục thực hiện kiểm tra. Cách này có thể gây busy waiting, tiêu thụ CPU và làm tăng tranh chấp bộ nhớ.

Với cơ chế chờ có notification:

```text
while queue_is_empty():
    wait_for_notification()
process_next_item()
```

Runtime có thể cho worker khác chạy trong lúc consumer chờ. Khi producer công bố dữ liệu và phát notification, consumer được đánh thức để kiểm tra lại điều kiện.

Polling vẫn có thể phù hợp trong một số hệ thống độ trễ cực thấp hoặc khi thời gian chờ rất ngắn, nhưng cần đo và cân nhắc CPU, điện năng, fairness và contention.

## 2. Trạng thái của công việc trong vòng đời chờ

Một mô hình đơn giản:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Created | Công việc đã được tạo nhưng chưa sẵn sàng chạy |
| Runnable/Ready | Có thể chạy nếu scheduler cấp CPU/worker |
| Running | Đang được thực thi |
| Waiting/Blocked | Đang chờ dữ liệu, sự kiện, khóa hoặc tài nguyên |
| Completed | Đã hoàn tất |
| Cancelled | Đã bị hủy theo giao thức |
| Failed | Đã kết thúc do lỗi |

Một chuyển trạng thái phổ biến:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Runnable: Có thể bắt đầu
    Runnable --> Running: Scheduler dispatch
    Running --> Waiting: Chờ dữ liệu/tín hiệu/tài nguyên
    Waiting --> Runnable: Điều kiện có thể đã thay đổi
    Running --> Runnable: Preempt / yield
    Running --> Completed: Hoàn tất
    Running --> Failed: Lỗi không phục hồi
    Waiting --> Cancelled: Hủy được chấp nhận
    Runnable --> Cancelled: Hủy trước khi chạy
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Đánh thức thường chuyển công việc từ **Waiting** sang **Runnable**. Scheduler dispatch mới chuyển từ Runnable sang Running. Hai bước này có thể cách nhau một khoảng thời gian vì CPU đang chạy công việc khác, độ ưu tiên, affinity hoặc giới hạn worker.

## 3. Điều gì có thể đánh thức một công việc?

Ba nhóm nguồn thường gặp:

### 3.1. Dữ liệu xuất hiện

- Producer thêm message vào queue.
- Socket nhận được byte mới.
- Một pipe có dữ liệu để đọc.
- Buffer được điền đủ một record.
- Một vùng shared memory được cập nhật và công bố trạng thái READY.

### 3.2. Tín hiệu hoặc sự kiện xảy ra

- Timer hết hạn.
- Thiết bị phát interrupt.
- Một thao tác I/O báo hoàn tất.
- Một tiến trình gửi signal/notification.
- Một future/promise chuyển sang trạng thái fulfilled hoặc failed.
- Một sự kiện hủy hoặc shutdown được phát.

### 3.3. Tài nguyên trở nên khả dụng

- Mutex được nhả.
- Semaphore có thêm permit.
- Queue có chỗ trống.
- Connection pool có connection được trả lại.
- Worker pool có worker rảnh.
- Bộ nhớ hoặc slot trong ring buffer được giải phóng.

Nguồn đánh thức chỉ nói rằng một điều kiện có thể đã thay đổi. Công việc vẫn cần xác minh điều kiện thực tế trước khi sử dụng dữ liệu hoặc tài nguyên.

## 4. Điều kiện chờ là nguồn sự thật

Một nguyên tắc quan trọng là **notification không thay thế trạng thái hoặc điều kiện cần chờ**.

Ví dụ consumer cần chờ queue không rỗng. Điều kiện thật là queue có ít nhất một item. Notification chỉ báo rằng producer có thể vừa thêm dữ liệu. Nó không đảm bảo dữ liệu vẫn còn khi consumer được chạy, chỉ có một consumer đang chờ, hay queue chỉ chứa đúng một item.

Một consumer khác có thể lấy item trước; queue có thể trở lại rỗng. Vì vậy, sau khi được đánh thức, consumer phải kiểm tra lại predicate — biểu thức mô tả điều kiện cần để tiếp tục.

### 4.1. Predicate-based waiting

Mẫu khái niệm:

```text
lock(queue_mutex)
while queue_is_empty():
    condition_wait(queue_changed, queue_mutex)
item = queue_pop()
unlock(queue_mutex)
process(item)
```

Vòng lặp `while` là có chủ đích. Khi wait kết thúc, consumer kiểm tra lại điều kiện dưới cùng cơ chế đồng bộ bảo vệ queue. Nếu queue vẫn rỗng, nó tiếp tục chờ.

Không nên viết logic như thể mỗi lần wake-up chắc chắn tương ứng với một item. Notification có thể bị gộp, nhiều consumer có thể tranh cùng dữ liệu, và một số primitive cho phép wake-up không gắn với điều kiện đã mong đợi.

## 5. Condition variable: chờ một predicate thay đổi

**Condition variable** là primitive đồng bộ cho phép một hoặc nhiều luồng chờ đến khi một điều kiện có thể đã thay đổi. Nó thường được dùng cùng mutex bảo vệ trạng thái.

Các thao tác khái niệm:

- **wait:** đăng ký chờ và nhả mutex theo thao tác nguyên tử của primitive; khi được đánh thức, lấy lại mutex trước khi trả quyền điều khiển cho caller.
- **signal/notify_one:** đánh thức một waiter phù hợp.
- **broadcast/notify_all:** đánh thức tất cả waiter đang chờ trên condition.

### 5.1. Vì sao wait phải phối hợp nguyên tử với việc nhả khóa?

Nếu chương trình nhả mutex trước rồi mới đăng ký chờ, có thể xuất hiện lost wake-up:

1. Consumer kiểm tra queue rỗng.
2. Consumer nhả mutex.
3. Producer thêm dữ liệu và phát notification.
4. Chưa có waiter nào được đăng ký nên notification không được ghi nhớ.
5. Consumer mới bắt đầu chờ và có thể ngủ dù queue đã có dữ liệu.

Condition variable chuẩn giải quyết cửa sổ cạnh tranh này bằng cách phối hợp thao tác nhả mutex và đi vào trạng thái chờ theo hợp đồng của primitive. Caller vẫn phải kiểm tra predicate trong vòng lặp.

### 5.2. Pseudocode producer-consumer

```text
Shared:
    queue
    mutex
    not_empty

Producer:
    item = create_item()
    lock(mutex)
    queue.push(item)
    signal(not_empty)
    unlock(mutex)

Consumer:
    lock(mutex)
    while queue.empty():
        wait(not_empty, mutex)
    item = queue.pop()
    unlock(mutex)
    process(item)
```

Pseudocode mô tả mô hình cơ bản. Cần tuân thủ hợp đồng của condition variable trên nền tảng, nhất là thứ tự cập nhật predicate, khóa và notify.

### 5.3. Vì sao phải dùng while thay vì if?

Một waiter có thể thức dậy nhưng predicate không còn đúng:

- Một consumer khác đã lấy dữ liệu trước.
- Primitive cho phép spurious wake-up.
- Notification chỉ báo trạng thái có thể thay đổi, không bảo đảm điều kiện vẫn đúng.
- Một sự kiện khác làm thay đổi predicate trước khi waiter lấy lại mutex.

Do đó, waiter cần kiểm tra lại predicate sau khi lấy khóa.

## 6. Lost wake-up và spurious wake-up

Hai tình huống này thường bị nhầm:

### 6.1. Lost wake-up

**Lost wake-up** xảy ra khi sự kiện đánh thức xuất hiện trong khoảng thời gian không có waiter hợp lệ nào nhận hoặc ghi nhớ nó, khiến công việc có thể ngủ trong khi điều kiện đã thỏa mãn.

Nguyên nhân điển hình là kiểm tra predicate, nhả khóa và đăng ký chờ không được phối hợp đúng cách.

### 6.2. Spurious wake-up

**Spurious wake-up** là waiter thức dậy dù không có notification tương ứng hoặc dù predicate vẫn chưa đúng, theo ngữ nghĩa primitive/nền tảng.

Spurious wake-up không phải lỗi của chương trình nếu caller tuân thủ hợp đồng bằng cách kiểm tra lại predicate. Vòng lặp chờ là cách bảo vệ logic.

### 6.3. Bảng phân biệt

| Hiện tượng | Điều gì xảy ra? | Cách phòng tránh/xử lý |
| --- | --- | --- |
| Lost wake-up | Notification xảy ra trước khi waiter đăng ký chờ và không được ghi nhớ | Dùng primitive chờ có phối hợp nguyên tử với khóa/predicate; thiết kế trạng thái bền vững |
| Spurious wake-up | Waiter thức dậy dù điều kiện chưa đúng | Luôn kiểm tra lại predicate trong vòng lặp |
| Wake-up dư | Nhiều waiter được đánh thức nhưng ít tài nguyên hơn số waiter | Mỗi waiter kiểm tra lại điều kiện; chọn notify_one/all phù hợp |
| Notification bị gộp | Nhiều thay đổi được biểu diễn bằng một tín hiệu | Đọc trạng thái/queue/counter để xử lý toàn bộ công việc còn lại |

## 7. Semaphore: đánh thức dựa trên số lượng permit

**Semaphore** duy trì một bộ đếm permit. Một thao tác wait/acquire lấy một permit; nếu không có permit, caller phải chờ. Một thao tác post/release thêm permit và có thể đánh thức waiter.

Semaphore phù hợp khi điều kiện cần biểu diễn là số lượng tài nguyên hoặc sự kiện:

- Số slot còn trống trong buffer.
- Số item có thể lấy khỏi queue.
- Số connection khả dụng trong pool.
- Số tác vụ đã hoàn tất cần được xử lý.

Ví dụ bounded queue có N slot:

```text
Producer:
    empty_slots.acquire()
    lock(queue_mutex)
    queue.push(item)
    unlock(queue_mutex)
    full_slots.release()

Consumer:
    full_slots.acquire()
    lock(queue_mutex)
    item = queue.pop()
    unlock(queue_mutex)
    empty_slots.release()
    process(item)
```

Semaphore và condition variable không giống nhau:

- Semaphore có bộ đếm permit; một release có thể được ghi nhận ngay cả khi chưa có waiter.
- Condition variable không phải bộ đếm sự kiện; notification thường không được tích lũy thành permit nếu chưa có waiter.
- Condition variable thường dùng với predicate được bảo vệ bởi mutex.
- Semaphore có thể biểu diễn trực tiếp số lượng tài nguyên, nhưng vẫn cần bảo vệ cấu trúc dữ liệu nếu nhiều thao tác liên quan.

Chọn primitive theo ý nghĩa trạng thái cần biểu diễn, không chỉ theo việc primitive nào có tên “signal”.

## 8. Event loop và đánh thức qua sự kiện I/O

Một **event loop** thường chờ nhiều nguồn sự kiện thay vì dành một luồng riêng cho mỗi kết nối. Khi hệ điều hành báo một socket hoặc handle đã sẵn sàng, event loop đưa handler tương ứng vào hàng đợi để xử lý.

Luồng khái quát:

```mermaid
flowchart TD
    A["Event loop chờ event source"] --> B["OS/runtime báo sự kiện"]
    B --> C["Xác định handle và loại sự kiện"]
    C --> D["Đưa handler/task vào ready queue"]
    D --> E["Scheduler chọn handler"]
    E --> F["Đọc/ghi hoặc xử lý trạng thái"]
    F --> G{"Còn việc có thể làm ngay?"}
    G -->|Có| F
    G -->|Không, cần chờ tiếp| A
```

### 8.1. Readiness notification

Readiness notification báo rằng thao tác trên handle có thể tiến triển mà không chờ lâu, ví dụ socket có dữ liệu để đọc hoặc có khả năng ghi thêm byte. Nó không nhất thiết báo rằng toàn bộ thông điệp đã đến.

Sau khi được báo ready, handler cần thực hiện I/O theo đúng chế độ non-blocking và kiểm tra kết quả. Dữ liệu có thể chỉ đến một phần; thao tác có thể trả về would-block nếu trạng thái thay đổi trước khi handler chạy.

### 8.2. Completion notification

Completion notification báo rằng một thao tác bất đồng bộ đã hoàn tất hoặc có kết quả. Ví dụ, một yêu cầu đọc đã được submit trước đó có thể hoàn tất và trả số byte đọc được hoặc lỗi.

Readiness và completion khác nhau:

| Mô hình | Notification nói điều gì? | Việc tiếp theo |
| --- | --- | --- |
| Readiness | Handle có thể sẵn sàng cho thao tác I/O | Handler thực hiện thao tác và xử lý kết quả |
| Completion | Thao tác I/O đã được thực hiện và có kết quả | Handler lấy completion result và tiếp tục |

Không nên xử lý completion như readiness hoặc ngược lại. Mô hình API quyết định ai thực hiện I/O và lúc nào buffer có thể được tái sử dụng.

### 8.3. Level-triggered và edge-triggered

Một số event API có hai cách báo:

- **Level-triggered:** sự kiện tiếp tục được báo khi điều kiện ready vẫn còn đúng. Nếu handler chưa đọc hết dữ liệu, lần chờ tiếp theo có thể tiếp tục nhận thông báo.
- **Edge-triggered:** thông báo tập trung vào lúc trạng thái chuyển từ chưa ready sang ready. Handler thường phải xử lý đến khi thao tác trả về trạng thái không còn sẵn sàng (ví dụ would-block) để không bỏ sót dữ liệu còn lại.

Edge-triggered có thể giảm số lần notification nhưng đòi hỏi handler tuân thủ giao thức chặt chẽ hơn. Chi tiết phụ thuộc API; không phải mọi nền tảng dùng cùng thuật ngữ hoặc ngữ nghĩa.

## 9. Interrupt và deferred work

Trong hệ thống phần cứng, thiết bị có thể phát **interrupt** để báo sự kiện như dữ liệu đã đến, thao tác DMA hoàn tất hoặc timer hết hạn.

Interrupt handler thường cần xử lý nhanh:

1. Xác nhận nguồn interrupt.
2. Lấy thông tin tối thiểu cần thiết hoặc ghi nhận trạng thái.
3. Xóa/acknowledge điều kiện interrupt theo quy tắc thiết bị.
4. Lên lịch deferred work hoặc đánh thức worker để xử lý phần việc nặng.

Không nên thực hiện công việc dài, chờ khóa có thể block hoặc I/O chậm ngay trong ngữ cảnh interrupt nếu nền tảng không cho phép. Một số hệ thống dùng bottom half, tasklet, work queue, deferred procedure call hoặc worker thread để xử lý phần còn lại.

Luồng điều khiển khái quát:

```text
Thiết bị phát interrupt
        |
        v
Interrupt handler ghi nhận sự kiện
        |
        v
Đánh dấu công việc cần xử lý / đánh thức worker
        |
        v
Worker được scheduler đưa vào chạy
        |
        v
Xử lý dữ liệu và cập nhật trạng thái
```

Interrupt là nguồn sự kiện; nó không tự quyết định worker nào sẽ chạy tiếp. Việc đánh thức và lập lịch vẫn phải tuân theo cơ chế của hệ thống.

## 10. Đánh thức khi tài nguyên được trả lại

Một công việc có thể chờ không phải dữ liệu mà là quyền sử dụng tài nguyên.

Ví dụ connection pool có giới hạn 20 connection. Khi cả 20 connection đều đang được mượn, request mới phải chờ. Khi một request trả connection, pool có thể đánh thức một waiter.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Connection pool
    participant B as Request B đang chờ
    A->>P: Trả connection
    P->>P: Đánh dấu connection khả dụng
    P-->>B: Đánh thức waiter
    B->>P: Kiểm tra và nhận connection
    P-->>B: Cấp tài nguyên nếu còn khả dụng
```

Việc đánh thức không nhất thiết chuyển quyền sở hữu tài nguyên ngay. Một waiter khác có thể nhận connection trước; tài nguyên có thể bị thu hồi hoặc không còn phù hợp. Vì vậy, thao tác acquire vẫn phải xác nhận quyền sở hữu một cách nguyên tử.

### 10.1. Không đánh thức trước khi công bố trạng thái

Thứ tự an toàn về ý tưởng:

1. Cập nhật trạng thái tài nguyên thành available hoặc đưa item vào queue.
2. Công bố cập nhật bằng cơ chế đồng bộ phù hợp.
3. Phát notification/đánh thức waiter.

Nếu đánh thức trước khi trạng thái được công bố, waiter có thể chạy, kiểm tra và vẫn thấy tài nguyên chưa sẵn sàng. Sau đó nó có thể ngủ lại và bỏ lỡ cập nhật nếu giao thức không đúng.

### 10.2. Reservation và fairness

Một số pool có thể đánh dấu tài nguyên đã được dành cho một waiter cụ thể trước khi đánh thức. Cách này giảm tranh chấp nhưng cần xử lý trường hợp waiter bị hủy hoặc không nhận tài nguyên.

Nếu chỉ đánh thức mọi waiter cùng lúc, các waiter sẽ tranh nhau tài nguyên. Điều đó có thể tạo contention và khiến một số waiter liên tục thua. Pool cần chính sách fairness, hàng đợi FIFO, ưu tiên hoặc reservation phù hợp với mục tiêu hệ thống.

## 11. Notify one, notify all và thundering herd

Khi một điều kiện thay đổi, runtime cần quyết định đánh thức bao nhiêu waiter.

- **Notify one:** đánh thức một waiter. Phù hợp khi một item hoặc một permit mới chỉ đủ cho một công việc.
- **Notify all:** đánh thức tất cả waiter. Phù hợp khi một thay đổi có thể làm điều kiện của nhiều waiter cùng thỏa mãn hoặc khi cần phát trạng thái shutdown.

Nếu đánh thức quá nhiều waiter trong khi chỉ có ít tài nguyên, tất cả có thể chạy, tranh khóa, kiểm tra predicate rồi quay lại chờ. Đây là **thundering herd**.

Hệ quả:

- Tăng context switch.
- Tăng contention trên mutex/queue.
- Tăng CPU do nhiều waiter thức dậy nhưng không làm được việc.
- Làm tăng latency của công việc thực sự có thể tiến triển.

Biện pháp:

- Dùng notify_one khi một tài nguyên chỉ đáp ứng một waiter.
- Chia waiter theo loại sự kiện hoặc tài nguyên.
- Dùng reservation/queue để cấp quyền có trật tự.
- Batch notification khi nhiều item được đưa vào queue.
- Tránh broadcast trên mỗi cập nhật nhỏ nếu không cần.
- Vẫn phải để waiter kiểm tra predicate vì notify_one cũng không bảo đảm điều kiện còn đúng khi waiter chạy.

## 12. Gộp notification và xử lý nhiều sự kiện

Một số hệ thống cố ý gộp nhiều thay đổi thành một notification để giảm chi phí đánh thức. Ví dụ, producer thêm 100 item vào queue nhưng chỉ gửi một tín hiệu “queue không rỗng”.

Điều này hiệu quả nếu consumer sau khi thức dậy sẽ xử lý tất cả item có thể lấy được, hoặc tiếp tục drain queue đến khi rỗng/would-block.

Không nên giả định một notification tương ứng một đơn vị công việc. Cần phân biệt:

- **Event counter:** số lần sự kiện được ghi nhận.
- **State notification:** báo trạng thái đã thay đổi; người nhận đọc trạng thái mới.
- **Message queue:** mỗi message là một đơn vị dữ liệu riêng theo hợp đồng queue.
- **Completion queue:** mỗi entry tương ứng một completion record.

Nếu số lượng sự kiện có ý nghĩa, dùng counter/queue có khả năng lưu số lượng hoặc record. Nếu notification chỉ là tín hiệu đánh thức, trạng thái/queue mới là nguồn sự thật.

## 13. Timer, timeout và deadline

Timer có thể đánh thức công việc khi tới hạn:

- Retry sau khoảng backoff.
- Hết thời gian chờ socket hoặc lock.
- Flush buffer theo chu kỳ.
- Kích hoạt heartbeat.
- Thực hiện deadline của request.

Một timeout không nhất thiết có nghĩa thao tác nền đã dừng. Ví dụ caller timeout khi đợi I/O; thao tác có thể vẫn đang chạy và hoàn tất sau đó. Cần định nghĩa rõ timeout chỉ kết thúc việc chờ hay đồng thời hủy công việc.

### 13.1. Timeout trong vòng chờ

```text
deadline = monotonic_now() + timeout
lock(mutex)
while not predicate():
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        unlock(mutex)
        return TIMEOUT
    condition_wait_for(condition, mutex, remaining)
unlock(mutex)
return READY
```

Dùng đồng hồ monotonic cho khoảng thời gian tương đối nếu nền tảng hỗ trợ; đồng hồ lịch có thể bị chỉnh lùi/tiến. Sau mỗi lần wake-up, tính lại thời gian còn lại và kiểm tra predicate.

### 13.2. Deadline và ưu tiên

Nếu công việc có deadline, scheduler có thể dùng deadline để sắp xếp hoặc ưu tiên. Nhưng wake-up đúng lúc không đảm bảo công việc hoàn tất trước deadline: còn phụ thuộc thời gian chờ run queue, CPU contention, I/O, lock và thời gian xử lý.

## 14. Cancellation và shutdown khi đang chờ

Một công việc có thể bị hủy trong khi đang chờ dữ liệu hoặc tài nguyên. Runtime cần bảo đảm waiter có cách nhận biết yêu cầu hủy:

- Đánh thức waiter khi cancellation flag thay đổi.
- Kết hợp cancellation token với event/condition.
- Dùng timeout hoặc cơ chế đóng handle để giải phóng thao tác chờ.
- Khi shutdown, đánh thức tất cả worker đang chờ để chúng thoát vòng lặp.

Pseudocode:

```text
while not shutdown_requested:
    lock(mutex)
    while queue.empty() and not shutdown_requested:
        wait(queue_changed, mutex)
    if shutdown_requested:
        unlock(mutex)
        break
    item = queue.pop()
    unlock(mutex)
    process(item)
cleanup()
```

Shutdown cần cập nhật predicate dưới cơ chế đồng bộ và đánh thức các waiter. Nếu chỉ đặt cờ dừng mà không đánh thức worker đang ngủ vô hạn, worker có thể không bao giờ kiểm tra thấy cờ.

Nếu một thao tác đã được submit tới hệ điều hành hoặc thiết bị, cancellation có thể chỉ là yêu cầu hủy; kết quả hoàn tất/hủy có thể đến sau. Cần quản lý buffer và object lifetime cho đến khi không còn bên nào sử dụng.

## 15. Scheduler làm gì sau khi công việc được đánh thức?

Sau wake-up, công việc thường được đưa vào một run queue hoặc ready queue. Scheduler có thể:

1. Chọn worker/CPU đích.
2. Đưa công việc vào hàng đợi runnable.
3. Cân nhắc ưu tiên, deadline, affinity và fairness.
4. Có thể preempt công việc đang chạy nếu chính sách cho phép.
5. Dispatch công việc khi worker/CPU phù hợp rảnh.

### 15.1. Wake-up không đồng nghĩa chạy ngay

Một công việc có thể đã runnable nhưng chưa chạy vì:

- CPU đang bận.
- Worker pool đã đạt giới hạn.
- Có công việc ưu tiên cao hơn.
- Affinity hạn chế CPU được phép chạy.
- Scheduler đang cân bằng tải hoặc thực hiện work stealing.
- Runtime có giới hạn số tác vụ đồng thời.

Vì vậy, cần đo riêng **wake-up latency** và **run-queue delay** nếu muốn tìm nguyên nhân phản hồi chậm.

### 15.2. Local queue và work stealing

Một runtime có nhiều worker có thể giữ run queue riêng cho từng worker. Khi một worker rảnh, nó có thể lấy việc từ queue chung hoặc steal công việc từ worker khác.

Đánh thức có thể nhắm tới worker đang ngủ. Nếu đánh thức sai worker hoặc quá nhiều worker, hệ thống có thể tạo migration và contention không cần thiết. Một số runtime cố gắng đánh thức worker gần dữ liệu hoặc worker có khả năng nhận việc nhanh nhất.

### 15.3. Priority inversion

Nếu waiter có ưu tiên cao nhưng tài nguyên đang được giữ bởi công việc ưu tiên thấp, việc đánh thức không giải quyết được nút thắt. Tình huống này có thể dẫn tới **priority inversion**. Một số hệ thống dùng priority inheritance hoặc ceiling protocol để giảm vấn đề, nhưng cần primitive và chính sách phù hợp.

## 16. Ví dụ: consumer chờ dữ liệu trong dịch vụ xử lý đơn hàng

Giả sử API đưa yêu cầu tạo đơn vào queue, còn worker xử lý đơn lấy dữ liệu từ queue.

### 16.1. Khi queue rỗng

Worker kiểm tra predicate queue không có item, đăng ký chờ trên condition/semaphore và nhường CPU. Nó không cần liên tục kiểm tra queue.

### 16.2. Khi API đưa yêu cầu mới

API ghi message vào queue dưới khóa hoặc qua queue primitive có đồng bộ. Sau khi dữ liệu được công bố, API phát notification. Một worker đang chờ được đánh thức và đưa vào ready queue.

### 16.3. Khi worker được chạy

Worker lấy khóa hoặc acquire permit, kiểm tra queue và lấy item. Nếu có nhiều item, worker có thể drain một lô trước khi chờ lại. Nếu consumer khác đã lấy item trước, worker kiểm tra predicate và tiếp tục chờ.

### 16.4. Khi shutdown

Service đặt trạng thái shutdown, phát broadcast/notification để đánh thức worker. Worker kiểm tra trạng thái, hoàn tất hoặc từ chối công việc còn lại theo chính sách, giải phóng tài nguyên và thoát.

```mermaid
sequenceDiagram
    participant API as API producer
    participant Q as Work queue
    participant W as Worker
    participant S as Scheduler
    W->>Q: Kiểm tra queue
    Q-->>W: Rỗng
    W->>W: Đăng ký chờ và block
    API->>Q: Ghi message
    API->>Q: Công bố trạng thái / notify
    Q-->>S: Worker có thể runnable
    S-->>W: Dispatch khi có worker/CPU
    W->>Q: Kiểm tra predicate và lấy item
    W->>W: Xử lý đơn hàng
```

## 17. Đo lường và chẩn đoán wake-up

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Wait duration | Thời gian công việc nằm ở trạng thái chờ |
| Wake-up count | Số lần công việc được đánh thức |
| Ineffective wake-up | Số lần thức dậy nhưng predicate không thỏa, nếu đo được |
| Wake-up-to-run latency | Thời gian từ notification tới lúc công việc thực sự chạy |
| Run-queue delay | Thời gian runnable nhưng chưa được dispatch |
| Queue depth | Số công việc đang chờ xử lý |
| Resource contention | Số lần chờ khóa, permit, connection hoặc slot |
| Context switch rate | Tần suất chuyển đơn vị thực thi |
| Thundering-herd activity | Số waiter thức dậy nhưng không nhận được tài nguyên/công việc |
| Timeout/cancellation count | Số lần chờ kết thúc do timeout hoặc hủy |

### 17.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Worker ngủ dù queue có dữ liệu | Lost wake-up hoặc predicate/notify không đồng bộ | Kiểm tra thứ tự cập nhật, khóa và đăng ký chờ |
| Worker thức dậy liên tục nhưng không có việc | Spurious wake-up, notify dư hoặc predicate sai | Đếm ineffective wake-up và kiểm tra vòng lặp predicate |
| CPU tăng dù workload thấp | Busy polling hoặc thundering herd | Kiểm tra wait primitive, notify_all và số worker |
| Dữ liệu đến nhưng xử lý chậm | Run queue dài hoặc worker thiếu | Đo wake-up-to-run latency, queue depth, CPU saturation |
| Một số waiter chờ quá lâu | Starvation, fairness hoặc priority policy | Kiểm tra thứ tự queue, priority inversion và reservation |
| Shutdown không kết thúc | Worker đang chờ nhưng không được đánh thức | Kiểm tra shutdown predicate và broadcast |
| Tài nguyên bị cấp hai lần | Acquire không nguyên tử hoặc kiểm tra trước khi reserve | Kiểm tra ownership transition và lock/atomic |
| I/O event bị bỏ sót | Sai readiness/completion contract hoặc edge-trigger handling | Kiểm tra drain-to-would-block, completion lifecycle và re-arm |

### 17.2. Quy trình điều tra

1. Xác định điều kiện thật mà công việc đang chờ.
2. Xác định ai thay đổi điều kiện và ai phát notification.
3. Kiểm tra thứ tự: cập nhật trạng thái, công bố, notify và đăng ký chờ.
4. Xác nhận waiter luôn kiểm tra lại predicate sau wake-up.
5. Đo thời gian từ điều kiện thay đổi tới notification.
6. Đo thời gian từ notification tới runnable và từ runnable tới running.
7. Kiểm tra số waiter được đánh thức so với số công việc/tài nguyên thực có.
8. Thử tải đồng thời, timeout, cancellation và shutdown.

## 18. Các nguyên tắc thiết kế an toàn

- **Trạng thái là nguồn sự thật:** notification chỉ báo cần kiểm tra lại trạng thái.
- **Công bố trước khi đánh thức:** cập nhật dữ liệu và predicate theo cơ chế đồng bộ rồi mới notify.
- **Chờ theo predicate:** luôn kiểm tra điều kiện trong vòng lặp.
- **Đăng ký chờ không có cửa sổ mất sự kiện:** dùng primitive phối hợp đúng giữa kiểm tra, nhả khóa và wait.
- **Chọn số waiter hợp lý:** notify_one khi một item/permit chỉ đáp ứng một công việc; notify_all khi mọi waiter cần quan sát một thay đổi chung.
- **Acquire phải nguyên tử:** đánh thức không tự cấp quyền sở hữu tài nguyên.
- **Có timeout và cancellation:** tránh waiter bị mắc kẹt vô hạn khi điều kiện không bao giờ tới.
- **Shutdown đánh thức waiter:** bảo đảm worker đang ngủ có thể quan sát yêu cầu dừng.
- **Phân biệt readiness và completion:** xử lý I/O theo đúng hợp đồng API.
- **Đo wake-up latency và run-queue delay riêng:** tìm đúng tầng gây chậm.

## 19. Những nhầm lẫn thường gặp

**“Notify nghĩa là công việc lập tức chạy.”** Không đúng. Notify thường chỉ làm công việc runnable; scheduler quyết định thời điểm dispatch.

**“Một notify tương ứng một item.”** Không nhất thiết. Notification có thể bị gộp hoặc chỉ báo trạng thái thay đổi; queue/counter mới cho biết số lượng công việc.

**“Condition variable nhớ notification nếu chưa có waiter.”** Thông thường không. Condition variable không phải semaphore; predicate phải được giữ trong trạng thái chia sẻ và wait phải phối hợp với mutex.

**“Wait trả về nghĩa là điều kiện chắc chắn đúng.”** Không đúng. Có thể có spurious wake-up hoặc waiter khác đã lấy tài nguyên trước.

**“Notify all luôn an toàn hơn notify one.”** Không đúng. Nó có thể gây thundering herd và contention nếu chỉ có ít công việc mới.

**“Wake-up bị mất có thể sửa bằng cách notify thêm lần nữa.”** Không phải giải pháp bền vững. Cần sửa giao thức giữa predicate, đăng ký chờ và notification.

**“Interrupt handler nên xử lý toàn bộ công việc.”** Không nhất thiết. Công việc nặng thường được chuyển sang deferred work/worker để giữ thời gian xử lý interrupt ngắn.

**“Timeout nghĩa là thao tác nền đã bị hủy.”** Không đúng. Timeout có thể chỉ kết thúc việc chờ của caller; thao tác nền cần giao thức cancellation riêng.

## 20. Tự kiểm tra

**Câu 1.** Một worker đang chờ queue rỗng. Producer thêm một item rồi notify. Worker được đánh thức có thể giả định chắc chắn queue còn item không?

**Trả lời:** Không. Consumer khác có thể lấy item trước hoặc trạng thái có thể thay đổi. Worker phải kiểm tra lại predicate dưới cơ chế đồng bộ phù hợp.

**Câu 2.** Vì sao condition variable thường được dùng cùng mutex và vòng lặp while?

**Trả lời:** Mutex bảo vệ predicate và phối hợp nguyên tử việc nhả khóa/đăng ký chờ; vòng lặp while xử lý spurious wake-up và việc điều kiện không còn đúng khi waiter chạy.

**Câu 3.** Điểm khác nhau chính giữa semaphore và condition variable là gì?

**Trả lời:** Semaphore có bộ đếm permit có thể tích lũy; condition variable chỉ thông báo khả năng predicate đã thay đổi và thường không lưu notification khi chưa có waiter.

**Câu 4.** Wake-up latency thấp nhưng request vẫn chậm. Cần kiểm tra thêm điều gì?

**Trả lời:** Run-queue delay, worker availability, CPU saturation, priority, lock contention và thời gian xử lý sau khi được dispatch.

**Câu 5.** Khi queue nhận 100 item, có nhất thiết phải gửi 100 notification không?

**Trả lời:** Không nhất thiết. Có thể gộp notification nếu consumer sau khi thức dậy sẽ kiểm tra/drain queue theo giao thức; nếu cần đếm sự kiện chính xác thì dùng queue hoặc counter.

**Câu 6.** Vì sao shutdown cần đánh thức worker đang chờ vô hạn?

**Trả lời:** Nếu worker chỉ kiểm tra cờ shutdown sau khi wait trả về, nó có thể ngủ mãi. Cần cập nhật predicate và phát notification để worker thức dậy, kiểm tra rồi thoát.

**Câu 7.** Readiness notification có giống completion notification không?

**Trả lời:** Không. Readiness báo thao tác có thể tiến triển; completion báo thao tác đã hoàn tất và có kết quả. Cách handler tiếp tục phụ thuộc hợp đồng API.

**Ghi nhớ:** Khi dữ liệu, tín hiệu hoặc tài nguyên thay đổi, runtime dùng notification để đưa công việc đang chờ trở lại trạng thái có thể chạy. **Predicate mới là nguồn sự thật; wake-up chỉ yêu cầu kiểm tra lại.** Cần phối hợp đúng thứ tự công bố trạng thái và đăng ký chờ, xử lý lost/spurious wake-up, chọn notify_one/all hợp lý và phân biệt wake-up với scheduler dispatch. Những nguyên tắc này giúp event loop, worker pool, luồng và tiến trình phối hợp an toàn trong runtime của chương trình/phần mềm nói chung.
