# Bất đồng bộ không tự bảo đảm song song hoặc hiệu năng cao hơn

Bất đồng bộ (asynchronous execution) cho phép một operation tạm nhường quyền điều khiển trong khi chờ một sự kiện hoặc kết quả, để runtime có thể thực hiện công việc khác. Cách tổ chức này hữu ích khi chương trình phải quản lý nhiều thao tác đang chờ I/O, timer, message hoặc dependency bên ngoài. Tuy nhiên, **bất đồng bộ không tự có nghĩa là nhiều công việc đang chạy cùng một thời điểm trên nhiều CPU core**, và cũng không bảo đảm một operation riêng lẻ hoàn tất nhanh hơn.

Cần phân biệt ba khái niệm: **asynchronous** mô tả cách operation chờ và tiếp tục; **concurrency** mô tả nhiều operation có thời gian thực thi chồng lấn hoặc cùng tiến triển; **parallelism** mô tả nhiều phần việc thực sự được thực thi đồng thời trên các đơn vị xử lý khác nhau. Một runtime có thể xử lý nhiều task bất đồng bộ trên một thread duy nhất; cũng có thể dùng thread pool hoặc nhiều process để thực thi song song. Mỗi mô hình có chi phí và giới hạn riêng.

Bài học thuộc chương **Ngộ nhận thường gặp** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho event loop, thread pool, I/O completion, worker, process, service và hệ thống phân tán; cú pháp và API cụ thể phụ thuộc nền tảng.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Asynchronous | Operation có thể nhường quyền điều khiển khi chờ và tiếp tục sau khi có kết quả/sự kiện | Gửi request, đăng ký completion rồi xử lý khi response về |
| Concurrency | Nhiều operation có khoảng thời gian hoạt động chồng lấn, có thể luân phiên tiến triển | Một event loop quản lý nhiều request đang chờ network |
| Parallelism | Nhiều phần việc thực sự chạy cùng lúc trên các execution unit khác nhau | Hai worker trên hai CPU core xử lý hai job độc lập |

Các khái niệm có liên quan nhưng không đồng nghĩa:

- Có thể có concurrency mà không có parallelism.
- Có thể dùng asynchronous API nhưng chỉ có một operation đang hoạt động.
- Có thể có parallelism trong chương trình dùng API đồng bộ, ví dụ nhiều process chạy đồng thời.
- Một hệ thống có thể kết hợp asynchronous coordination với parallel workers.

### 1.1. Asynchronous là thuộc tính của cách chờ

Một operation bất đồng bộ thường tách việc khởi tạo công việc khỏi việc nhận kết quả. Caller không phải giữ thread chỉ để chờ; runtime hoặc hệ điều hành có thể báo completion sau.

Điều đó không nói lên công việc được thực thi ở đâu. Nó có thể:

- Được thiết bị hoặc kernel xử lý.
- Được một thread khác thực hiện.
- Được một process khác thực hiện.
- Được event loop tiếp tục trên cùng thread.
- Chỉ đơn giản là chờ một timer hoặc message.

### 1.2. Concurrency không nhất thiết là simultaneous execution

Trên một CPU core, runtime có thể luân phiên giữa các task. Tại mỗi thời điểm chỉ một task thực sự chạy trên core đó, nhưng nhiều task có thể cùng tồn tại và tiến triển trong những khoảng thời gian khác nhau.

### 1.3. Parallelism cần execution capacity thực tế

Để chạy song song, hệ thống cần nhiều execution unit khả dụng: CPU core, processor, worker thread hoặc process. Số worker lớn hơn số core không tự tạo thêm năng lực tính toán; nó có thể chỉ làm tăng số công việc tranh CPU.

## 2. Sơ đồ phân biệt async, concurrency và parallelism

~~~mermaid
flowchart TD
    A["Một operation được khởi tạo"] --> B{"Có phải chờ sự kiện/kết quả?"}
    B -->|"Có"| C["Có thể dùng asynchronous coordination"]
    B -->|"Không"| D["Có thể tiếp tục đồng bộ"]
    C --> E{"Có nhiều operation hoạt động chồng lấn?"}
    D --> E
    E -->|"Có"| F["Concurrency"]
    E -->|"Không"| G["Chưa có concurrency đáng kể"]
    F --> H{"Có nhiều execution unit chạy cùng lúc?"}
    H -->|"Có"| I["Parallelism"]
    H -->|"Không"| J["Concurrency nhưng không parallel"]
~~~

Sơ đồ mô tả các câu hỏi độc lập. Một operation có thể dùng asynchronous coordination mà chưa có nhiều operation đồng thời; concurrency cũng không tự chứng minh có parallelism.

## 3. Event loop: nhiều task, một luồng thực thi

Một event loop thường chạy trên một thread và luân phiên xử lý các task/callback sẵn sàng. Khi một task bắt đầu I/O bất đồng bộ, nó đăng ký yêu cầu và nhường quyền điều khiển. Trong lúc I/O đang chờ, event loop có thể xử lý task khác. Khi completion được báo, task được đưa trở lại hàng đợi để tiếp tục.

~~~text
while event_loop_is_running:
    event = wait_for_ready_event()
    task = dispatch(event)
    run_task_until_it_yields_or_completes()
~~~

Mô hình này có thể quản lý nhiều connection với ít thread hơn so với cách mỗi connection giữ một thread chờ. Nhưng phần code chạy trực tiếp trên event-loop thread vẫn thực thi tuần tự.

### 3.1. Một task CPU-bound có thể chặn event loop

Nếu task chạy một vòng tính toán dài mà không yield, event loop không thể xử lý callback, timer hoặc I/O completion khác trên cùng thread.

Triệu chứng có thể gồm:

- Nhiều request cùng tăng latency.
- Timer chạy trễ.
- Network response đã sẵn sàng nhưng callback được xử lý muộn.
- Event-loop lag tăng.

Đưa công việc CPU-heavy sang worker pool hoặc process riêng có thể giúp event loop tiếp tục phục vụ I/O, nhưng cần cân nhắc chi phí chuyển dữ liệu và giới hạn worker.

### 3.2. Yield không đồng nghĩa chuyển sang CPU khác

Khi task yield, nó nhường quyền cho scheduler/event loop. Task tiếp tục có thể chạy trên cùng thread và cùng core. Yield tạo cơ hội cho task khác tiến triển, không tự tạo parallelism.

## 4. I/O bất đồng bộ không có nghĩa I/O chạy trên thread khác

Một API I/O bất đồng bộ có thể dùng nhiều cơ chế:

- Kernel báo completion qua completion port hoặc event notification.
- Thiết bị thực hiện DMA và phát interrupt/completion.
- Runtime dùng non-blocking I/O rồi theo dõi readiness.
- Runtime chuyển một lời gọi blocking sang thread pool.
- Một thư viện dùng worker riêng để thực hiện I/O.

Vì vậy, tên gọi async không đủ để suy ra có thread riêng. Cần biết implementation và contract của API.

### 4.1. Readiness và completion

Hai kiểu thông báo thường gặp:

- **Readiness notification:** thông báo resource có thể đọc/ghi mà không block theo điều kiện hiện tại; ứng dụng vẫn thực hiện thao tác I/O.
- **Completion notification:** thông báo operation đã hoàn tất hoặc có kết quả; runtime nhận kết quả rồi tiếp tục xử lý.

Đây là hai mô hình khác nhau. Cả hai đều có thể hỗ trợ asynchronous programming mà không yêu cầu một thread riêng cho mỗi operation.

### 4.2. Async wrapper quanh blocking I/O

Một số runtime cung cấp API bất đồng bộ bằng cách đưa lời gọi blocking vào thread pool. Caller không bị block, nhưng một worker thread vẫn bị giữ trong lúc chờ I/O.

Nếu quá nhiều operation như vậy cùng chờ, thread pool có thể cạn worker. Vì thế cần biết API dùng I/O native asynchronous hay dùng worker để bọc lời gọi blocking.

## 5. Thread pool không phải tài nguyên vô hạn

Thread pool dùng một nhóm worker hữu hạn để thực hiện công việc. Nó có thể tách CPU-heavy hoặc blocking work khỏi event loop và giới hạn số thread được tạo.

Tuy nhiên:

- Pool có thể hết worker.
- Queue có thể tăng không giới hạn nếu không được kiểm soát.
- Worker có thể bị giữ bởi blocking I/O hoặc synchronous wait.
- Tăng pool size có thể làm tăng memory, context switching và contention.
- Nhiều pool độc lập có thể cùng tranh một CPU hoặc dependency.

### 5.1. Pool starvation

Nếu mọi worker đều block chờ task con cũng được xếp vào cùng pool, task con không có worker để chạy. Đây là một dạng thread-pool starvation và có thể trông giống deadlock.

### 5.2. Blocking trong worker

Một worker bị giữ trong synchronous wait không thể nhận công việc khác. Nếu workload có nhiều thao tác chờ, số worker cần thiết có thể tăng nhanh.

Nên tránh synchronous wait trên kết quả của task khác trong cùng pool nếu cấu trúc scheduler không bảo đảm có worker để thực thi task đó.

## 6. Async không làm một phép tính CPU chạy nhanh hơn

Một phép tính CPU-bound cần thực hiện cùng số lượng instruction và truy cập dữ liệu dù được gọi qua API đồng bộ hay bất đồng bộ. Chuyển nó thành task async không làm giảm lượng công việc.

Ví dụ:

~~~text
async calculate_report():
    result = perform_large_cpu_calculation()
    return result
~~~

Nếu hàm tính toán chạy liên tục trên event-loop thread, nó vẫn chiếm thread đó cho tới khi hoàn tất hoặc chủ động yield. Khai báo operation là async không tự đưa phép tính sang worker khác.

### 6.1. Khi nào parallelism có thể giúp CPU-bound work?

Nếu công việc có thể chia thành phần độc lập, dữ liệu và chi phí điều phối hợp lý, nhiều worker trên nhiều core có thể giảm thời gian hoàn tất hoặc tăng throughput.

Nhưng lợi ích phụ thuộc:

- Có bao nhiêu core thực sự khả dụng.
- Workload có chia được thành phần độc lập không.
- Có shared state hoặc lock contention không.
- Chi phí tạo task, copy dữ liệu và tổng hợp kết quả.
- CPU quota và các workload khác trên host.
- Memory bandwidth và cache locality.

### 6.2. Amdahl's Law

Nếu một phần công việc bắt buộc chạy tuần tự, phần đó giới hạn mức tăng tốc tối đa khi tăng số worker.

[
Speedup(N) = rac{1}{S + rac{1-S}{N}}
]

Trong đó S là tỷ lệ công việc tuần tự và N là số execution unit song song lý tưởng. Công thức là mô hình lý tưởng; overhead, contention và giới hạn tài nguyên thực tế có thể làm kết quả thấp hơn.

## 7. Async thường hữu ích với I/O-bound workload

Với workload chờ network, database, disk hoặc timer, thời gian chờ có thể lớn hơn thời gian CPU thực thi. Nếu API cho phép thread nhường quyền khi chờ, runtime có thể dùng ít thread hơn để quản lý nhiều operation đang chờ.

Lợi ích có thể gồm:

- Tăng số connection/task có thể quản lý với cùng số thread.
- Giảm số thread bị giữ chỉ để chờ I/O.
- Giảm memory cho stack của nhiều thread nếu so với mô hình thread-per-operation.
- Giúp event loop tiếp tục xử lý công việc khác trong lúc I/O chờ.

Đây là lợi ích về khả năng quản lý concurrency và resource utilization; nó không bảo đảm database, disk hoặc remote service phản hồi nhanh hơn.

### 7.1. Async có thể cải thiện throughput tổng thể

Nếu trước đây mỗi request giữ một thread trong lúc chờ I/O, mô hình async có thể giải phóng thread để xử lý request khác. Với số lượng lớn I/O operation đang chờ, service có thể phục vụ nhiều request hơn trong cùng resource budget.

Điều này chỉ đúng khi bottleneck nằm ở chi phí giữ thread hoặc khả năng quản lý waiter, không phải khi downstream đã bão hòa.

### 7.2. Async không loại bỏ latency của dependency

Một query mất 300 ms ở database vẫn cần thời gian đó để hoàn tất. Async có thể giúp thread làm việc khác trong khoảng chờ, nhưng không biến query thành query 10 ms.

## 8. Async có overhead riêng

Asynchronous coordination cũng tiêu thụ tài nguyên:

- Tạo và quản lý task/state machine.
- Lưu continuation hoặc callback.
- Enqueue/dequeue task.
- Chuyển context logic.
- Allocate future/promise hoặc object đại diện operation.
- Đồng bộ completion và cancellation.
- Copy hoặc giữ dữ liệu cho tới khi operation hoàn tất.

Với operation rất ngắn, overhead này có thể lớn hơn phần công việc hữu ích. Một vòng lặp tính toán nhỏ chạy đồng bộ có thể nhanh hơn việc tạo task cho từng item.

### 8.1. Granularity của task

Task quá nhỏ làm chi phí scheduling, queue và allocation tăng. Task quá lớn làm giảm cơ hội cân bằng tải và phản hồi cancellation.

Nên chọn kích thước task sao cho công việc hữu ích đủ lớn so với overhead, nhưng vẫn có checkpoint và khả năng phân phối phù hợp.

### 8.2. Chuyển context và cache locality

Chuyển task giữa thread/worker có thể làm mất locality của cache CPU hoặc tăng chi phí đồng bộ. Một scheduler tốt có thể giảm chi phí này, nhưng không thể loại bỏ mọi overhead.

## 9. Async có thể làm latency tăng

Một operation bất đồng bộ có thể trải qua nhiều bước:

1. Tạo task và continuation.
2. Đưa operation vào queue.
3. Chờ scheduler chọn task.
4. Chờ I/O hoặc dependency.
5. Đưa completion vào queue.
6. Chờ worker/event loop tiếp tục.
7. Thực hiện phần xử lý còn lại.

Nếu queue dài hoặc scheduler bận, thời gian chờ thêm có thể làm latency tăng.

### 9.1. Queueing delay

Async giúp nhiều operation tồn tại cùng lúc, nhưng nếu arrival rate lớn hơn service rate, queue vẫn tăng. Một hệ thống có thể quản lý hàng nghìn waiter nhưng không thể hoàn tất chúng nhanh hơn capacity của dependency.

### 9.2. Tail latency

Một số request có thể chờ lâu do queue, pool saturation, event-loop lag hoặc downstream tail latency. Average latency có thể che giấu hiện tượng này; cần xem p95/p99 và queue age.

## 10. Concurrency cao không có nghĩa throughput cao

Concurrency là số operation có thời gian hoạt động chồng lấn. Nếu tăng concurrency vượt capacity, hệ thống có thể:

- Tăng queue depth.
- Tăng memory giữ cho operation đang chờ.
- Tăng số connection.
- Tăng lock contention.
- Làm downstream bị quá tải.
- Tăng timeout và retry.

Throughput thường chỉ tăng tới khi tài nguyên hoặc dependency trở thành giới hạn. Sau điểm đó, thêm concurrency có thể chỉ làm latency và error rate xấu hơn.

### 10.1. Giới hạn concurrency

Nên đặt giới hạn phù hợp cho:

- Request đang xử lý.
- Job đang chạy.
- Connection đang mở.
- Query đang hoạt động.
- Task trong worker pool.
- Queue item và tổng byte.

Giới hạn này bảo vệ cả process và dependency.

### 10.2. Backpressure

Backpressure làm producer chậm lại hoặc từ chối thêm work khi consumer không theo kịp. Nó ngăn queue vô hạn biến overload ngắn thành memory exhaustion kéo dài.

Async API không tự cung cấp backpressure đúng cho mọi ứng dụng; cần xác định queue capacity, admission policy và hành vi khi đầy.

## 11. Thứ tự hoàn tất và ordering

Khi nhiều operation bất đồng bộ chạy đồng thời, thứ tự hoàn tất có thể khác thứ tự khởi tạo.

Ví dụ:

~~~text
start request A
start request B
complete request B
complete request A
~~~

Nếu ứng dụng cần ordering, phải thiết kế rõ:

- Xử lý tuần tự theo key hoặc partition.
- Sequence number và kiểm tra thứ tự.
- Serialize cập nhật shared state.
- Reorder buffer khi cần phát kết quả theo thứ tự đầu vào.

Không nên giả định async completion giữ nguyên thứ tự request.

### 11.1. Ordering có thể làm giảm concurrency

Nếu mọi operation phải hoàn tất theo thứ tự, một operation chậm có thể giữ các kết quả sau nó lại. Đây là head-of-line blocking. Cần cân nhắc semantics nghiệp vụ trước khi áp đặt ordering toàn cục.

## 12. Concurrency làm lộ race condition

Khi nhiều operation có thể xen kẽ hoặc chạy song song, chúng có thể cùng đọc/ghi shared state.

Ví dụ:

~~~text
if balance >= amount:
    balance = balance - amount
~~~

Hai operation cùng đọc một balance trước khi operation nào cập nhật có thể cùng quyết định rằng đủ tiền, rồi tạo kết quả sai nếu thao tác không được đồng bộ.

### 12.1. Async không miễn nhiễm race

Ngay cả event loop một thread cũng có thể có race logic nếu task yield giữa các bước và task khác thay đổi state trước khi task đầu tiếp tục.

Parallel threads còn có thêm data race và memory visibility concerns.

### 12.2. Các cách bảo vệ state

- Lock hoặc transaction.
- Atomic operation.
- Immutable snapshot.
- Single-owner/message passing.
- Partition state theo key.
- Kiểm tra version hoặc compare-and-swap.

Chọn cơ chế theo invariant và memory model. Không nên thêm lock tùy tiện vì lock cũng có thể tạo contention hoặc deadlock.

## 13. Error handling trong async workflow

Lỗi có thể xảy ra trước khi operation bắt đầu, trong lúc chờ, khi xử lý completion hoặc trong callback/continuation.

Một workflow bất đồng bộ cần định nghĩa:

- Lỗi được trả về cho caller bằng cách nào.
- Child task lỗi có hủy sibling không.
- Lỗi có được retry không.
- Completion callback có thể chạy trên thread nào.
- Lỗi trong cleanup được ghi nhận ra sao.
- Operation nào chịu trách nhiệm tổng hợp lỗi.

### 13.1. Fire-and-forget

Khởi chạy task rồi bỏ reference có thể khiến lỗi không được quan sát, task chạy sau khi owner kết thúc hoặc resource không được cleanup đúng lúc.

Chỉ dùng fire-and-forget khi có owner/supervisor rõ ràng, error reporting, lifetime và shutdown policy.

### 13.2. Cancellation và timeout

Caller timeout không tự dừng operation nền. Cancellation cần được truyền xuống task và dependency; operation cần đi tới terminal state trước khi resource được release.

Nếu không, async có thể tạo orphan task tiếp tục tiêu thụ tài nguyên sau khi caller đã bỏ chờ.

## 14. Sync-over-async và async-over-sync

Hai kiểu kết hợp này có thể tạo vấn đề:

- **Sync-over-async:** gọi operation async nhưng block thread để chờ kết quả.
- **Async-over-sync:** bọc lời gọi blocking trong task/worker để caller không block.

### 14.1. Sync-over-async

Block thread chờ task có thể:

- Giữ worker không cần thiết.
- Làm thread pool starvation.
- Deadlock nếu continuation cần chạy trên context/thread đang bị block.
- Làm mất lợi ích của asynchronous coordination.

Nếu có thể, nên giữ luồng async xuyên suốt thay vì block ở giữa.

### 14.2. Async-over-sync

Đưa blocking call vào worker pool có thể bảo vệ event loop, nhưng worker vẫn bị giữ trong lúc chờ. Nếu có quá nhiều blocking operation, pool cạn.

Cần giới hạn concurrency, timeout và queue; ưu tiên API I/O thực sự hỗ trợ asynchronous khi nền tảng có.

## 15. Async và resource consumption

Async có thể giảm số thread nhưng không có nghĩa dùng ít mọi loại tài nguyên hơn.

Một task đang chờ có thể vẫn giữ:

- Request body hoặc response buffer.
- Closure/context và object graph.
- Connection hoặc session.
- Timer và cancellation registration.
- Queue slot hoặc metadata.
- File handle hoặc transaction state.

Nếu hàng triệu task cùng chờ, memory và connection vẫn có thể cạn.

### 15.1. Giữ tài nguyên qua await/yield

Nếu operation giữ lock, connection hoặc transaction trong lúc chờ lâu, tài nguyên đó không thể được dùng bởi operation khác. Cần cân nhắc chỉ giữ resource trong phạm vi thực sự cần.

Ví dụ, không nên giữ database transaction mở trong khi chờ một dịch vụ ngoài nếu có thể tách các bước mà vẫn bảo toàn consistency.

### 15.2. Async cần resource budget

Theo dõi:

- Số task đang active và số task đang chờ.
- Tổng bytes trong queue.
- Số connection/handle.
- Worker utilization.
- Cancellation và orphan task.
- Task age và deadline.

Async không thay thế giới hạn tài nguyên hoặc admission control.

## 16. Async và fairness

Một task có thể liên tục tạo thêm task hoặc chiếm phần lớn thời gian event loop. Nếu scheduler không có fairness hoặc task không yield hợp lý, task khác có thể bị trì hoãn.

Các biện pháp:

- Giới hạn số bước chạy liên tục trước khi yield.
- Chia công việc lớn thành chunk.
- Dùng scheduler/worker pool có policy phù hợp.
- Đặt quota theo tenant hoặc loại workload.
- Giới hạn queue và task creation.
- Tách workload latency-sensitive khỏi batch work.

Fairness là thuộc tính của scheduler và policy tổng thể, không tự xuất hiện chỉ vì dùng async API.

## 17. Khi nào nên dùng asynchronous execution?

Async thường phù hợp khi:

- Có nhiều I/O operation đang chờ.
- Muốn quản lý nhiều connection với số thread hữu hạn.
- Runtime cung cấp I/O completion hoặc readiness hiệu quả.
- Có thể để task yield thay vì giữ thread trong lúc chờ.
- Cần cancellation/deadline và composition của nhiều operation.
- Công việc có thể được mô hình hóa thành state machine hoặc continuation rõ ràng.

Không nhất thiết có lợi khi:

- Công việc rất nhỏ và overhead lớn hơn phần hữu ích.
- Workload CPU-bound chạy trên một event loop duy nhất.
- API async thực chất bọc blocking operation bằng pool đã bão hòa.
- Code cần tuần tự hóa toàn bộ state và không có nhiều wait overlap.
- Dependency đã là bottleneck và không thể tăng capacity.

## 18. Khi nào nên dùng parallel execution?

Parallelism có thể phù hợp khi:

- Công việc CPU-bound có thể chia thành phần độc lập.
- Có nhiều core hoặc execution unit khả dụng.
- Chi phí chia task và tổng hợp kết quả nhỏ hơn lợi ích.
- Shared state được giảm thiểu hoặc đồng bộ đúng.
- Resource quota và memory bandwidth còn capacity.

Không nên tăng parallelism mù quáng khi:

- Công việc chủ yếu chờ một dependency tuần tự.
- Có lock contention lớn.
- Memory bandwidth đã bão hòa.
- Task quá nhỏ.
- CPU quota giới hạn workload ở mức thấp.
- Host đang tranh chấp với workload khác.

## 19. Mô hình kết hợp async và parallel workers

Nhiều hệ thống dùng event loop để nhận và điều phối I/O, rồi gửi CPU-heavy work sang worker pool hoặc process riêng.

~~~mermaid
flowchart TD
    A["Incoming request"] --> B["Event loop / async coordinator"]
    B --> C["Start asynchronous I/O"]
    C --> D["I/O completion event"]
    D --> E{"CPU-heavy processing?"}
    E -->|"No"| F["Continue on event loop"]
    E -->|"Yes"| G["Bounded worker pool"]
    G --> H["Parallel work if cores are available"]
    H --> I["Return result / completion"]
    F --> I
    I --> J["Send response"]
~~~

Mô hình kết hợp cần giới hạn worker pool, queue và lượng dữ liệu chuyển giữa event loop với worker. Nếu worker pool bão hòa, event loop có thể tiếp tục nhận request và tạo backlog nếu không có backpressure.

## 20. Ví dụ so sánh ba cách xử lý request I/O

Giả sử mỗi request cần chờ remote service khoảng 200 ms và chỉ dùng một ít CPU.

### 20.1. Một thread chờ đồng bộ cho mỗi request

Mỗi request giữ một thread trong phần lớn thời gian chờ. Cách này đơn giản nhưng số thread, stack memory và scheduler overhead có thể tăng theo số connection đồng thời.

### 20.2. Một event loop với asynchronous I/O

Event loop khởi tạo I/O rồi tiếp tục xử lý request khác. Khi response về, completion được đưa vào queue để tiếp tục. Nhiều request có thể chờ cùng lúc mà không cần một thread riêng cho mỗi request, nếu I/O stack hỗ trợ mô hình đó.

### 20.3. Một thread pool bọc blocking I/O

Caller có thể không block, nhưng mỗi blocking I/O chiếm một worker cho tới khi hoàn tất. Nếu pool nhỏ, task phải chờ queue; nếu pool quá lớn, thread overhead và downstream concurrency có thể tăng.

Không có mô hình nào luôn tốt nhất. Cần xét số connection, thời gian chờ, API của nền tảng, resource budget và khả năng quan sát.

## 21. Đo lường async và parallelism

Không nên kết luận hiệu quả chỉ từ số task hoặc số thread. Hãy đo:

| Nhóm | Chỉ số |
| --- | --- |
| Latency | p50, p95, p99, timeout và queue wait |
| Throughput | Operation hoàn tất mỗi giây |
| Event loop | Loop lag, callback delay, task scheduling delay |
| Task | Active, pending, completed, cancelled và task age |
| Thread pool | Active/idle worker, queue depth, worker starvation |
| CPU | Per-core usage, run queue, throttling và CPU time |
| Memory | RSS, task/context memory, buffer và allocation rate |
| I/O | In-flight operation, completion latency, connection wait |
| Downstream | Service time, pool wait, rate limit và error |
| Fairness | Queue age và latency theo tenant/priority |

### 21.1. Đo CPU time và wall-clock time riêng

Wall-clock time đo thời gian từ lúc bắt đầu tới khi hoàn tất, bao gồm cả chờ. CPU time đo thời gian processor thực sự thực thi công việc của process/thread theo semantics công cụ.

Một operation có wall-clock 500 ms nhưng CPU time chỉ 5 ms có thể chủ yếu đang chờ. Một operation có hai đại lượng gần nhau có thể chủ yếu tính toán hoặc chạy bận.

### 21.2. Đo event-loop lag

Có thể lên lịch một timer định kỳ và đo độ trễ giữa thời điểm dự kiến với thời điểm callback thực sự chạy. Lag tăng có thể gợi ý event loop bị chặn, CPU contention hoặc callback backlog.

Metric này là tín hiệu, không tự chỉ ra nguyên nhân; cần kết hợp profile và queue metrics.

## 22. Benchmark đúng cách

Khi so sánh synchronous, asynchronous và parallel execution, cần giữ workload tương đương:

- Cùng input và request mix.
- Cùng số instance và resource limit.
- Cùng dependency hoặc mô phỏng dependency có latency tương đương.
- Cùng cache/warm-up condition.
- Cùng mức concurrency/arrival rate.
- Cùng tiêu chí correctness và timeout.

### 22.1. Không chỉ benchmark một request

Một operation đơn lẻ có thể nhanh hơn ở cách đồng bộ vì ít overhead. Nhưng dưới tải nhiều request đang chờ I/O, async có thể sử dụng thread và memory hiệu quả hơn.

Ngược lại, benchmark throughput cao có thể che tail latency hoặc error rate. Cần xem cả latency distribution và tài nguyên.

### 22.2. Closed-loop và open-loop load

Closed-loop load generator gửi request tiếp theo sau khi request trước hoàn tất; khi hệ thống chậm, tốc độ gửi tự giảm. Open-loop generator gửi theo lịch arrival độc lập với response, giúp bộc lộ queue growth và overload.

Cần bảo đảm load generator không trở thành bottleneck và ghi rõ phương pháp đo.

### 22.3. Warm-up và steady state

Runtime có thể có JIT, cache, connection pool hoặc lazy initialization. Đo quá sớm có thể phản ánh startup/warm-up thay vì steady state. Tuy nhiên, startup latency cũng quan trọng nếu workload thực tế thường xuyên tạo process mới.

## 23. Những ngộ nhận thường gặp

**“Async nghĩa là chạy song song.”** Không đúng. Một event loop đơn thread có thể quản lý nhiều operation chờ bằng cách luân phiên xử lý chúng.

**“Async làm CPU-bound function nhanh hơn.”** Không đúng. Nếu không chia công việc sang nhiều execution unit, lượng CPU work vẫn như cũ; async có thể chỉ thêm overhead.

**“Mỗi async operation có một thread riêng.”** Không đúng. Nhiều runtime dùng event loop, kernel completion hoặc readiness notification; một số API bọc blocking call bằng thread pool.

**“Async I/O làm database hoặc network nhanh hơn.”** Không tự động. Nó có thể giải phóng thread trong lúc chờ, nhưng latency của dependency vẫn còn.

**“Nhiều concurrency hơn luôn tăng throughput.”** Không đúng. Queue, memory, lock contention và downstream saturation có thể làm hệ thống chậm hơn.

**“Thread pool càng lớn càng tốt.”** Không đúng. Pool lớn có thể tăng context switching, memory, contention và áp lực lên dependency.

**“Event loop không cần quan tâm CPU.”** Không đúng. Một callback CPU-bound dài có thể chặn mọi task khác trên event-loop thread.

**“Async không có race vì chỉ có một thread.”** Không đúng. Task có thể xen kẽ qua yield/await và cùng thay đổi shared state.

**“Caller timeout nghĩa là operation nền đã dừng.”** Không đúng. Cancellation cần được truyền và xác nhận; nếu không task có thể tiếp tục giữ tài nguyên.

**“Async luôn dùng ít memory hơn.”** Không đúng. Task đang chờ vẫn giữ context, buffer, connection và object graph.

**“Parallelism luôn cải thiện latency.”** Không đúng. Overhead, serialization, contention, quota và phần tuần tự có thể giới hạn hoặc làm chậm hệ thống.

## 24. Bảng chọn cách thực thi

| Workload | Cách tiếp cận có thể phù hợp | Điều cần theo dõi |
| --- | --- | --- |
| Nhiều I/O operation độc lập | Async I/O/event loop | Event-loop lag, in-flight I/O, queue và connection |
| CPU-heavy có thể chia nhỏ | Bounded parallel workers/processes | CPU utilization, speedup, contention và memory |
| Công việc nhỏ, tuần tự | Synchronous execution | Overhead và latency cơ bản |
| Blocking library không có async API | Dedicated/bounded worker pool | Pool queue, worker occupancy và timeout |
| Nhiều request cùng chờ downstream | Async coordination + admission/backpressure | Downstream latency, in-flight count và queue age |
| Workflow cần thứ tự | Sequential per key/partition hoặc ordered commit | Head-of-line blocking và ordering correctness |

Bảng đưa ra hướng cân nhắc, không phải quy tắc cứng. Workload thực tế có thể cần kết hợp nhiều mô hình.

## 25. Tự kiểm tra

**Câu 1.** Asynchronous khác concurrency thế nào?

**Trả lời:** Asynchronous mô tả cách operation chờ và tiếp tục; concurrency mô tả nhiều operation có thời gian hoạt động chồng lấn.

**Câu 2.** Concurrency khác parallelism thế nào?

**Trả lời:** Concurrency cho phép nhiều operation cùng tiến triển theo thời gian; parallelism là thực thi thực sự đồng thời trên nhiều execution unit.

**Câu 3.** Vì sao event loop có thể xử lý nhiều request mà không chạy song song?

**Trả lời:** Khi một task chờ I/O, nó yield; event loop dùng cùng thread xử lý task khác rồi quay lại khi completion đến.

**Câu 4.** Async có làm CPU-bound calculation nhanh hơn không?

**Trả lời:** Không tự động. Muốn tăng tốc tính toán thường cần chia việc và dùng nhiều execution unit, đồng thời tính overhead và contention.

**Câu 5.** Vì sao async-over-sync vẫn có thể làm cạn thread pool?

**Trả lời:** Blocking call vẫn giữ worker trong lúc chờ; quá nhiều operation có thể chiếm hết worker.

**Câu 6.** Vì sao thêm concurrency có thể làm throughput giảm?

**Trả lời:** Nó có thể tăng queue, memory, lock contention và tải lên dependency đã bão hòa.

**Câu 7.** Vì sao event loop cần tránh callback CPU-bound dài?

**Trả lời:** Callback chiếm event-loop thread khiến task, timer và I/O completion khác không được xử lý kịp.

**Câu 8.** Async một thread có thể có race condition không?

**Trả lời:** Có. Task có thể yield giữa các bước, cho phép task khác thay đổi shared state trước khi task đầu tiếp tục.

**Câu 9.** Nên đo gì khi benchmark async và synchronous?

**Trả lời:** Latency percentile, throughput, CPU/wall-clock time, queue, memory, worker usage, downstream wait, error và timeout trong workload tương đương.

**Câu 10.** Async có tự cung cấp backpressure không?

**Trả lời:** Không. Cần giới hạn queue, concurrency và admission policy để kiểm soát lượng công việc đang chờ.

**Ghi nhớ:** Asynchronous mô tả cách chờ và tiếp tục; concurrency mô tả nhiều operation cùng tiến triển; parallelism cần nhiều execution unit thực sự chạy đồng thời. Event loop có thể quản lý nhiều I/O waiter trên một thread, nhưng CPU-bound callback dài sẽ chặn loop. Thread pool có thể thực hiện blocking work hoặc parallel work nhưng có capacity hữu hạn. Async có thể tăng khả năng quản lý I/O concurrency, song không tự làm dependency nhanh hơn, giảm CPU work hay bảo đảm throughput/latency tốt hơn. Đo workload thực tế, queue, wait time, resource usage và tail latency; đặt backpressure, giới hạn concurrency và kiểm tra correctness trước khi chọn mô hình cho runtime của chương trình và phần mềm nói chung.
