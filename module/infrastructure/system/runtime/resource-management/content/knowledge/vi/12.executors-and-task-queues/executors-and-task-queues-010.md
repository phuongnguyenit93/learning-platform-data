# Xóa tác vụ đã hủy khỏi hàng đợi theo chính sách executor

Trong Java, hủy một Future và gỡ tác vụ khỏi hàng đợi của executor là hai thao tác khác nhau. Gọi cancel() có thể đánh dấu kết quả là đã hủy và yêu cầu interrupt nếu tác vụ đang chạy, nhưng với nhiều executor, đối tượng tác vụ vẫn có thể nằm trong queue cho tới khi worker lấy nó ra hoặc một thao tác cleanup loại bỏ nó. Trong thời gian đó, tác vụ vẫn giữ tham chiếu tới payload, request context, buffer và các object khác.

Với queue có giới hạn, các tác vụ đã hủy nhưng còn nằm trong queue vẫn chiếm slot và có thể khiến tác vụ mới bị từ chối. Với ScheduledThreadPoolExecutor, một tác vụ bị hủy có thể còn nằm trong hàng đợi delay cho tới khi thời điểm thực thi đến, trừ khi bật chính sách remove-on-cancel. Vì vậy, cần chọn cơ chế dọn queue theo loại executor, loại queue và semantics của tác vụ.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là giải phóng tham chiếu của tác vụ đã hủy đúng lúc, tránh queue giữ bộ nhớ không cần thiết, giữ thông lượng khi có nhiều cancellation và bảo toàn hành vi đúng khi task đã bắt đầu chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trạng thái Future bị hủy với việc Runnable đã được gỡ khỏi queue.
- Giải thích vì sao tác vụ đã hủy vẫn có thể giữ bộ nhớ.
- Dùng ThreadPoolExecutor.remove() khi có tham chiếu tới đúng task đang được queue giữ.
- Dùng ThreadPoolExecutor.purge() để dọn các Future đã hủy.
- Bật ScheduledThreadPoolExecutor.setRemoveOnCancelPolicy(true) khi phù hợp.
- Hiểu giới hạn của cancellation khi task đã được worker lấy ra hoặc đang chạy.
- Chọn thời điểm cleanup phù hợp để tránh quét queue quá thường xuyên.
- Xử lý wrapper/decorator, task định kỳ và shutdown policy.
- Kiểm thử queue retention, cancellation race và tác động lên memory/latency.

## 1. Hủy tác vụ và gỡ tác vụ khỏi queue

Một executor thường quản lý hai nhóm công việc:

- Tác vụ đang được worker thực thi.
- Tác vụ đang chờ trong work queue.

Khi caller nhận một Future từ submit(), caller có thể gọi cancel(). Future biểu diễn trạng thái và kết quả của công việc; queue giữ đối tượng Runnable mà worker sẽ lấy ra để chạy. Hai đối tượng này thường có liên hệ, nhưng hợp đồng Future không yêu cầu mọi executor phải gỡ task khỏi queue ngay khi cancel.

### 1.1. Future.cancel() làm gì?

Future.cancel(mayInterruptIfRunning) cố gắng hủy công việc:

- Nếu công việc chưa hoàn tất và cancellation thành công, Future chuyển sang trạng thái cancelled.
- Nếu mayInterruptIfRunning là true và task đang chạy, implementation có thể gửi interrupt tới thread thực thi.
- Nếu task đã hoàn tất hoặc đã bị hủy, cancel() thường trả về false.
- Sau khi bị hủy, isCancelled() trả về true và isDone() cũng trả về true.

Cancellation không phải lệnh buộc JVM dừng một đoạn code ngay lập tức. Interrupt là tín hiệu hợp tác. Task đang chạy phải kiểm tra interrupt, dùng API có thể bị interrupt hoặc chủ động kết thúc. Nếu code bỏ qua interrupt, nó có thể tiếp tục chạy dù Future đã báo cancelled.

### 1.2. Vì sao Future cancelled vẫn nằm trong queue?

Với ThreadPoolExecutor, submit() thường bọc Runnable hoặc Callable trong một RunnableFuture, phổ biến là FutureTask, rồi đưa đối tượng đó vào work queue. Khi FutureTask bị cancel trước lúc worker lấy ra, trạng thái Future đã đổi nhưng queue không nhất thiết tự xóa đối tượng.

Worker sau đó có thể lấy FutureTask đã hủy ra và gọi run(); FutureTask thấy trạng thái không còn NEW nên không gọi Callable nữa. Tác vụ không thực hiện logic nghiệp vụ, nhưng object vẫn chiếm queue slot và giữ các tham chiếu cho tới khi bị gỡ hoặc được lấy ra.

Sơ đồ vòng đời khái quát:

~~~mermaid
flowchart TD
    A["Submit task"] --> B["Task nằm trong queue"]
    B --> C{"Worker đã lấy task?"}
    C -->|Chưa| D["Future.cancel()"]
    D --> E["Future ở trạng thái cancelled"]
    E --> F{"Executor có cleanup queue?"}
    F -->|Có| G["Task được gỡ khỏi queue"]
    F -->|Không| H["Task còn giữ slot và tham chiếu"]
    H --> I["Worker lấy task hoặc purge/remove sau đó"]
    C -->|Rồi| J["Task đang chạy"]
    J --> K["cancel(true) có thể gửi interrupt"]
    K --> L["Task phải hợp tác để dừng"]
~~~

Sơ đồ mô tả hai đường đi khác nhau: hủy trạng thái Future và dọn phần tử queue. Khi worker đã lấy task, remove() không còn gỡ được nó khỏi queue vì nó không còn ở đó.

### 1.3. Tác động lên bộ nhớ và năng lực xử lý

Một task trong queue có thể giữ:

- Payload hoặc danh sách bản ghi.
- Request context, security context hoặc tracing context.
- Buffer, byte array và object đã parse.
- Tham chiếu tới service, callback hoặc object graph lớn.
- Future, promise và dữ liệu phục vụ hoàn tất kết quả.

Nếu cancellation tăng trong lúc queue dài, các task đã hủy có thể giữ bộ nhớ lâu hơn vòng đời nghiệp vụ. Với queue bounded, chúng cũng chiếm slot khiến task hợp lệ bị từ chối dù worker có thể xử lý được công việc mới.

## 2. ThreadPoolExecutor: remove() và purge()

ThreadPoolExecutor cung cấp hai cơ chế chính để loại bỏ task khỏi work queue:

- remove(Runnable): thử gỡ một task cụ thể nếu task đó còn trong queue.
- purge(): cố gắng gỡ tất cả Future đã bị hủy khỏi queue.

Hai phương thức này thuộc ThreadPoolExecutor, không thuộc interface Executor hoặc ExecutorService nói chung. Nếu code chỉ giữ kiểu ExecutorService, cần biết implementation thực tế và thiết kế quyền quản lý queue ở đúng tầng.

### 2.1. remove(Runnable)

remove(task) tìm đúng đối tượng Runnable được truyền vào và gỡ nó nếu hiện diện trong queue. Phương thức trả về true nếu gỡ thành công; trả về false nếu không tìm thấy task trong queue.

Một quy trình thường dùng:

1. Giữ tham chiếu tới đúng RunnableFuture được executor enqueue.
2. Gọi cancel() để cập nhật trạng thái Future.
3. Gọi remove() với chính đối tượng RunnableFuture đó.
4. Nếu remove() trả false, kiểm tra task có thể đã được worker lấy ra, đã hoàn tất hoặc đối tượng truyền vào không phải wrapper thực sự trong queue.

Ví dụ:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256));

FutureTask<Void> queuedTask = new FutureTask<>(() -> {
    processBatch();
    return null;
});

executor.execute(queuedTask);

boolean cancelled = queuedTask.cancel(true);
boolean removed = cancelled && executor.remove(queuedTask);
~~~

Ví dụ giữ chính FutureTask được đưa vào executor nên remove() nhận đúng đối tượng queue đang giữ. cancel(true) yêu cầu interrupt nếu task đã chạy; nó không bảo đảm code nghiệp vụ lập tức dừng. Nếu task vẫn đang chờ trong queue, remove() có thể giải phóng queue slot ngay.

### 2.2. Vì sao phải remove đúng object?

ThreadPoolExecutor.submit(runnable) thường không enqueue trực tiếp runnable ban đầu. Nó tạo một RunnableFuture wrapper rồi enqueue wrapper đó. Vì vậy, gọi executor.remove(runnable) với object gốc có thể trả false dù task tương ứng vẫn đang nằm trong queue.

Nếu dùng submit(), Future trả về thường là chính RunnableFuture được enqueue trong implementation chuẩn, nhưng kiểu khai báo Future không phải Runnable. Khi cần remove một task cụ thể, có thể chủ động tạo FutureTask rồi gọi execute(task), như ví dụ trên, hoặc thiết kế một abstraction lưu giữ cả Future và handle Runnable thực tế.

Nếu executor/decorator tùy biến bọc task thêm một lớp khác, cần gỡ đúng wrapper được enqueue. Không giả định task gốc và task queue là cùng một object.

### 2.3. purge()

purge() cố gắng loại bỏ các phần tử trong work queue là Future đã bị hủy. Phương thức hữu ích khi:

- Một đợt cancellation lớn đã xảy ra.
- Caller không giữ handle cho từng RunnableFuture để remove riêng.
- Muốn dọn các Future cancelled còn sót lại trong queue của ThreadPoolExecutor.

Ví dụ:

~~~java
Future<?> first = executor.submit(this::processFirst);
Future<?> second = executor.submit(this::processSecond);
Future<?> third = executor.submit(this::processThird);

first.cancel(false);
second.cancel(false);

executor.purge();
~~~

purge() không hủy các task đang chạy và không phải cơ chế dừng thread. Nó chỉ tìm các Future đã cancelled còn ở queue. Nó cũng không thể nhận biết một Runnable tùy biến có cờ cancelled riêng nếu object đó không triển khai Future.

### 2.4. Chi phí của purge()

purge() cần duyệt queue và loại bỏ các Future cancelled. Với queue lớn, thao tác có thể tốn CPU và cạnh tranh với worker hoặc producer khi queue phải đồng bộ việc remove.

Không nên gọi purge() sau mỗi lần cancel nếu cancellation xảy ra thường xuyên và queue lớn. Các cách cân nhắc:

- Dùng remove() khi đã có handle tới task cụ thể và cần giải phóng slot ngay.
- Gom nhiều cancellation rồi gọi purge() một lần.
- Chạy cleanup định kỳ với tần suất vừa phải nếu số task cancelled tích lũy đáng kể.
- Dùng cơ chế remove-on-cancel của ScheduledThreadPoolExecutor cho scheduled task.
- Theo dõi queue size, cancelled task count và thời gian purge để quyết định.

Queue có thể thay đổi đồng thời trong lúc purge chạy. Không coi một lần purge là giao dịch nguyên tử đóng băng mọi producer; task bị hủy hoặc được thêm đồng thời có thể cần được xử lý ở lượt cleanup tiếp theo.

## 3. ScheduledThreadPoolExecutor và remove-on-cancel

ScheduledThreadPoolExecutor dùng delayed work queue để quản lý tác vụ chạy sau một khoảng delay hoặc chạy định kỳ. Task chưa tới hạn có thể nằm trong queue khá lâu.

Theo mặc định, khi một scheduled task bị cancel trước khi chạy, nó có thể vẫn nằm trong queue cho tới khi delay của nó hết hạn. Task sẽ không thực thi nếu đã cancelled, nhưng vẫn có thể giữ tham chiếu tới Runnable, payload và context.

### 3.1. setRemoveOnCancelPolicy(true)

ScheduledThreadPoolExecutor cung cấp chính sách remove-on-cancel:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);

ScheduledFuture<?> future = scheduler.schedule(
        this::refreshCache,
        1,
        TimeUnit.HOURS);

future.cancel(false);
~~~

Khi chính sách được bật, task bị hủy trước khi chạy sẽ được gỡ khỏi work queue ngay. Điều này đặc biệt hữu ích cho task có delay dài, task định kỳ bị hủy thường xuyên hoặc scheduler quản lý nhiều lịch theo người dùng.

Mặc định của remove-on-cancel policy là false. Nên đặt chính sách lúc khởi tạo scheduler trước khi đưa nhiều scheduled task vào queue.

### 3.2. Task đã bắt đầu chạy

Nếu scheduled task đã được worker lấy ra và đang thực thi:

- Nó không còn là phần tử chờ trong queue để remove.
- cancel(false) ngăn các lần chạy tiếp theo nhưng không gửi interrupt cho lần đang chạy.
- cancel(true) yêu cầu interrupt thread nếu đang chạy.
- Code tác vụ phải hợp tác với interrupt hoặc timeout để kết thúc.

Remove-on-cancel chỉ giải quyết việc giữ task còn nằm trong queue. Nó không dừng được native call, I/O không hỗ trợ interrupt hoặc đoạn code đang bỏ qua tín hiệu hủy.

### 3.3. Tác vụ định kỳ

ScheduledFuture của scheduleAtFixedRate() hoặc scheduleWithFixedDelay() được đưa lại vào queue sau mỗi lần chạy nếu chưa bị hủy và scheduler tiếp tục cho phép. Khi cancel thành công, các lần chạy tiếp theo sẽ không được lập lịch. Nếu task còn đang chạy, hành vi dừng lần chạy hiện tại vẫn phụ thuộc interrupt và code tác vụ.

Ví dụ:

~~~java
ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
        this::sendHeartbeat,
        0,
        10,
        TimeUnit.SECONDS);

heartbeat.cancel(true);
~~~

Nếu scheduler bật remove-on-cancel, scheduled future được hủy khi còn ở queue sẽ được gỡ ngay. Nếu lần chạy hiện tại đã bắt đầu, cancel(true) chỉ gửi tín hiệu interrupt; sendHeartbeat() cần có timeout hoặc xử lý interruption đúng cách.

### 3.4. Shutdown policies của scheduler

ScheduledThreadPoolExecutor có các chính sách riêng khi gọi shutdown():

- setExecuteExistingDelayedTasksAfterShutdownPolicy(false) ngăn các delayed task đã lên lịch tiếp tục chạy sau shutdown. Mặc định là true.
- setContinueExistingPeriodicTasksAfterShutdownPolicy(false) ngăn periodic task tiếp tục chạy sau shutdown. Mặc định là false.
- remove-on-cancel kiểm soát việc gỡ task khi task bị cancel; nó là chính sách khác với chính sách shutdown.

Ví dụ cấu hình:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

Các chính sách shutdown quyết định task nào được tiếp tục sau khi executor đóng nhận công việc mới. Chúng không thay thế việc cancel những công việc nghiệp vụ cần hủy, cũng không thay thế kiểm tra termination và xử lý task đang chạy.

## 4. Chọn cơ chế cleanup theo loại executor và queue

| Executor/queue | Hành vi cancellation và cleanup | Cơ chế phù hợp |
|---|---|---|
| ThreadPoolExecutor + ArrayBlockingQueue | Future cancelled có thể còn chiếm slot | remove(task) hoặc purge() |
| ThreadPoolExecutor + LinkedBlockingQueue | Future cancelled có thể giữ tham chiếu đến khi worker lấy ra | purge() sau đợt cancel hoặc remove() theo handle |
| ThreadPoolExecutor + SynchronousQueue | Không giữ hàng đợi phần tử chờ theo cách queue lưu trữ thông thường | Tập trung vào interrupt, timeout và cancellation hợp tác |
| ScheduledThreadPoolExecutor | Delayed task cancelled có thể nằm lại tới khi delay hết hạn | setRemoveOnCancelPolicy(true), hoặc purge() khi cần |
| Custom executor/queue | Semantics phụ thuộc implementation | Đọc hợp đồng và dùng API cleanup được hỗ trợ |

### 4.1. Queue bounded

Với ArrayBlockingQueue hoặc queue bounded khác, task cancelled còn nằm trong queue vẫn chiếm capacity. Điều này có thể gây RejectedExecutionException dù nhiều phần tử trong queue không còn thực hiện công việc hữu ích.

Nếu hệ thống có tỷ lệ cancellation cao, cần đo:

- Queue size hiện tại và capacity.
- Số task bị hủy nhưng chưa được remove.
- Số lần task mới bị từ chối.
- Thời gian từ cancel tới lúc task được lấy khỏi queue hoặc bị gỡ.
- Thời gian và tần suất purge.

Không tăng queue capacity để che vấn đề task cancelled giữ slot. Cách đó có thể làm tăng bộ nhớ và queueing latency.

### 4.2. Queue unbounded

LinkedBlockingQueue mặc định có capacity rất lớn nếu không chỉ định. Task cancelled vẫn giữ tham chiếu cho tới khi được dọn, nên queue size có thể giảm chậm khi worker bận hoặc task có delay.

Queue unbounded còn cho phép backlog tăng khi arrival rate vượt throughput. Cleanup task cancelled không thay thế giới hạn admission, backpressure và queue capacity.

### 4.3. Scheduled delay queue

ScheduledThreadPoolExecutor dùng delayed queue có thứ tự theo thời điểm sẵn sàng. Một task có delay nhiều giờ bị hủy vẫn có thể chiếm một phần queue trong thời gian dài nếu remove-on-cancel chưa bật.

Nếu ứng dụng tạo lịch tạm thời theo từng request hoặc người dùng, cancellation thường xuyên có thể tạo nhiều delayed task không còn hữu ích. Bật remove-on-cancel giúp tránh tích lũy này.

## 5. Race giữa cancel, dequeue và execution

Cancellation và worker dequeue có thể xảy ra gần như đồng thời. Kết quả của remove() phải được diễn giải cùng trạng thái task.

### 5.1. Cancel trước khi worker lấy task

Nếu FutureTask được cancel khi còn ở queue:

- Future chuyển sang cancelled.
- Worker nếu lấy task sau đó sẽ không gọi Callable.
- remove(task) có thể gỡ nó ngay.
- purge() có thể gỡ nó trong lượt quét tiếp theo.

Đây là trường hợp queue cleanup giải phóng slot và tham chiếu rõ nhất.

### 5.2. Worker lấy task trước khi cancel

Nếu worker đã dequeue task:

- remove(task) thường trả false vì task không còn trong queue.
- cancel(false) đánh dấu Future cancelled nhưng không yêu cầu interrupt.
- cancel(true) có thể interrupt worker.
- Tác vụ thực tế có thể vẫn chạy nếu không kiểm tra interrupt hoặc đang ở đoạn không phản hồi interrupt.

Không diễn giải remove() trả false là task chắc chắn bị leak. Nó có thể đang chạy hoặc đã hoàn tất. Hãy kiểm tra Future state, thread state và log tác vụ.

### 5.3. Cancel thành công không chứng minh tác vụ đã dừng

Future có thể báo isDone() và isCancelled() trong khi code nghiệp vụ vẫn đang chạy sau một cancel(false), hoặc đang xử lý cleanup sau interrupt. Nếu cần bảo đảm tác vụ đã dừng trước khi giải phóng tài nguyên dùng chung, cần một giao thức dừng và xác nhận hoàn tất riêng.

Ví dụ, một task đang ghi file không nên để caller xóa file hoặc đóng buffer dùng chung ngay khi Future chuyển sang cancelled nếu task vẫn có thể truy cập các tài nguyên đó. Hãy chờ task thực sự kết thúc hoặc dùng ownership/lease để bảo vệ vòng đời.

## 6. Cancellation với wrapper và CompletableFuture

### 6.1. Task decorator

Framework có thể bọc task bằng decorator để thêm tracing, logging, security context hoặc metrics. Queue sẽ giữ wrapper, không nhất thiết giữ Runnable ban đầu. Khi gọi remove(originalTask), executor có thể không tìm thấy.

Thiết kế nên cung cấp handle quản lý chứa:

- Future để caller yêu cầu cancellation.
- RunnableFuture hoặc queue handle thực tế nếu cần remove trực tiếp.
- Metadata phục vụ quan sát mà không giữ payload lớn hơn cần thiết.

Không truy cập hoặc cast vào lớp nội bộ của framework nếu API công khai không bảo đảm điều đó.

### 6.2. CompletableFuture

CompletableFuture là abstraction hoàn tất bất đồng bộ. cancel() trên CompletableFuture biểu diễn exceptional completion với CancellationException; nó không mặc nhiên có quyền điều khiển computation nền hoặc gỡ Runnable khỏi executor queue.

Nếu tác vụ được gửi qua executor và cần hủy thật sự, giữ handle Future của tác vụ nền hoặc dùng một lớp điều phối cancellation để truyền tín hiệu tới computation. Đừng giả định gọi CompletableFuture.cancel() sẽ giải phóng queue slot.

### 6.3. Task tự quản lý cancellation

Một Runnable có cờ cancelled riêng không tự động được ThreadPoolExecutor.purge() nhận biết. purge() tìm các phần tử là Future đã cancelled. Nếu dùng custom task, hãy cung cấp API remove riêng, triển khai Future đúng hợp đồng hoặc quản lý queue bằng abstraction có chính sách cleanup rõ.

## 7. shutdown(), shutdownNow() và task đang chờ

### 7.1. shutdown()

shutdown() ngừng nhận task mới nhưng cho phép task đã được submit tiếp tục chạy theo chính sách của executor. Với ThreadPoolExecutor, các task đã xếp hàng vẫn có thể được thực thi. Vì vậy, shutdown() không có nghĩa queue lập tức rỗng.

### 7.2. shutdownNow()

shutdownNow() cố gắng dừng task đang chạy bằng interrupt, ngừng xử lý các task đang chờ và trả về danh sách Runnable chưa bắt đầu. Đây là best-effort; nó không chờ mọi task đang chạy kết thúc và không buộc code bỏ qua interrupt phải dừng.

Các task được trả về có thể là FutureTask hoặc wrapper. Nếu cần hoàn tất trạng thái Future cho caller, hãy kiểm tra và cancel các Future trong danh sách trả về theo hợp đồng ứng dụng. Không giả định mọi Runnable được trả về đã tự chuyển sang cancelled.

### 7.3. awaitTermination()

Sau shutdown hoặc shutdownNow, có thể dùng awaitTermination(timeout, unit) để chờ executor kết thúc trong một khoảng thời gian. Nếu hết timeout mà executor chưa kết thúc, cần ghi nhận thread/task còn chạy và xử lý theo chính sách shutdown của service.

Không gọi purge() thay cho shutdown; purge chỉ dọn Future cancelled, không đóng executor hoặc chờ worker kết thúc.

## 8. Quan sát queue và cancellation

Để biết chính sách cleanup có hiệu quả, cần theo dõi cả số lượng task và bộ nhớ giữ lại.

### 8.1. Metric gợi ý

- Queue size hiện tại và capacity.
- Active worker count, pool size và completed task count.
- Số task submit, cancel, remove và purge.
- Số lần remove() trả false.
- Thời gian từ cancel tới queue removal hoặc dequeue.
- Số lần task bị reject.
- Thời gian purge và queue size trước/sau purge.
- Heap/RSS hoặc retained heap liên quan tới queue payload.
- Scheduled task count và số delayed task đã hủy.

ThreadPoolExecutor.getQueue() có thể dùng để quan sát/debug, nhưng API tài liệu khuyến cáo không dùng queue trực tiếp để submit hoặc điều khiển task ngoài các thao tác được hỗ trợ như remove() và purge(). Tránh sửa queue trực tiếp vì có thể phá vỡ invariant của executor.

### 8.2. Phân biệt backlog với cancelled retention

Queue size cao có thể do:

- Arrival rate lớn hơn throughput.
- Worker count hoặc dependency capacity quá thấp.
- Task block lâu.
- Task cancelled còn lưu trong queue.
- Delayed task có thời gian chờ dài.

Đếm riêng Future cancelled trong queue nếu có thể, hoặc đối chiếu số cancellation với queue size trước/sau purge. Không kết luận mọi queue backlog là cancellation leak.

## 9. Ví dụ triển khai một chính sách cleanup

### 9.1. ThreadPoolExecutor: cancel và remove theo handle

~~~java
public final class ManagedTask {
    private final ThreadPoolExecutor executor;
    private final FutureTask<Void> queuedTask;

    public ManagedTask(ThreadPoolExecutor executor, Runnable work) {
        this.executor = executor;
        this.queuedTask = new FutureTask<>(work, null);
    }

    public void start() {
        executor.execute(queuedTask);
    }

    public boolean cancel(boolean mayInterruptIfRunning) {
        boolean cancelled = queuedTask.cancel(mayInterruptIfRunning);
        if (cancelled) {
            executor.remove(queuedTask);
        }
        return cancelled;
    }

    public boolean isDone() {
        return queuedTask.isDone();
    }
}
~~~

Lớp này lưu đúng FutureTask được enqueue. Nếu task còn chờ, remove() có thể gỡ ngay. Nếu worker đã lấy task, remove() trả false và cancellation phụ thuộc interrupt/cooperation. Code production có thể cần thêm xử lý exception, ownership và lifecycle để tránh gọi start nhiều lần.

### 9.2. ThreadPoolExecutor: gom cleanup

~~~java
void cancelBatch(
        List<? extends Future<?>> futures,
        ThreadPoolExecutor executor) {

    for (Future<?> future : futures) {
        future.cancel(false);
    }

    executor.purge();
}
~~~

Đoạn mã phù hợp khi nhiều Future được quản lý cùng một đợt và việc dọn queue có thể thực hiện sau vòng cancel. Nó giả định Future được submit vào chính executor này và implementation queue giữ các FutureTask tương ứng. purge() chỉ dọn những Future cancelled còn ở queue.

### 9.3. ScheduledThreadPoolExecutor: cấu hình ngay khi tạo

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

Cấu hình này phù hợp với service muốn task đã hủy được gỡ khỏi delay queue và không muốn delayed/periodic work tiếp tục sau shutdown. Chọn shutdown policy theo nghiệp vụ: một số tác vụ cần chạy nốt sau shutdown, ví dụ flush hoặc hoàn tất công việc đã cam kết.

## 10. Kiểm thử chính sách xóa task đã hủy

Kiểm thử cần xác nhận cả trạng thái Future và trạng thái queue. Chỉ kiểm tra isCancelled() là chưa đủ.

### 10.1. Kiểm thử ThreadPoolExecutor

Với một worker đang bị block có kiểm soát và một task thứ hai đang nằm trong queue:

1. Submit task đầu để chiếm worker.
2. Submit task thứ hai và xác nhận queue có phần tử.
3. Cancel task thứ hai.
4. Gọi remove(task) hoặc purge().
5. Xác nhận queue slot được giải phóng.
6. Xác nhận task thứ hai không thực thi logic nghiệp vụ.
7. Giải phóng task đầu và shutdown executor.

Kiểm thử riêng trường hợp worker lấy task thứ hai trước khi cancellation xảy ra; remove() có thể trả false và task phải phản hồi interrupt theo thiết kế.

### 10.2. Kiểm thử purge

- Tạo nhiều FutureTask trong queue.
- Hủy một tập con.
- Gọi purge().
- Xác nhận Future cancelled không còn trong queue.
- Xác nhận Future chưa hủy vẫn còn.
- Chạy đồng thời submit/cancel để xác nhận code ứng dụng không phụ thuộc queue snapshot nguyên tử.

### 10.3. Kiểm thử ScheduledThreadPoolExecutor

- Lên lịch task với delay dài.
- Xác nhận task nằm trong delay queue.
- Hủy task khi remove-on-cancel đang tắt và quan sát hành vi giữ queue theo JDK.
- Bật remove-on-cancel, tạo task mới và hủy trước khi chạy.
- Xác nhận task bị hủy được gỡ khỏi queue.
- Kiểm tra periodic task khi đang chờ và khi đang thực thi.
- Kiểm tra shutdown policy và awaitTermination.

### 10.4. Kiểm thử memory retention

Tạo task giữ một payload lớn có thể nhận diện được. Hủy task khi còn trong queue, sau đó remove/purge. Dùng heap histogram hoặc heap dump để kiểm tra queue không còn giữ task/payload qua đường tham chiếu đó. Không dựa vào việc RSS phải giảm ngay; GC và allocator có thể giữ lại vùng memory đã được giải phóng ở cấp object.

## 11. Các lỗi thường gặp

- **Cho rằng cancel() tự gỡ task khỏi mọi queue:** Future state và queue membership là hai việc khác nhau.
- **Gọi remove() với Runnable gốc sau submit():** queue có thể giữ FutureTask wrapper.
- **Gọi remove() trước cancel():** Future có thể bị loại khỏi queue nhưng vẫn chưa hoàn tất trạng thái, khiến caller chờ vô hạn.
- **Cho rằng remove() trả false là leak:** task có thể đã được worker dequeue hoặc object truyền vào không đúng wrapper.
- **Gọi purge() sau từng cancellation:** tạo overhead và contention không cần thiết.
- **Chờ delay hết hạn mới dọn scheduled task:** task đã hủy có thể giữ payload trong thời gian dài.
- **Quên bật remove-on-cancel:** ScheduledThreadPoolExecutor mặc định không gỡ ngay task bị hủy.
- **Cho rằng cancel(true) buộc code dừng:** interrupt cần được task hợp tác.
- **Dùng getQueue() để sửa trực tiếp queue:** có thể phá vỡ invariant của executor.
- **Bỏ qua wrapper/decorator:** remove không tìm thấy task thực tế.
- **Nhầm CompletableFuture.cancel() với executor task removal:** computation nền có thể vẫn tiếp tục.
- **Không đo queue capacity và memory:** cancellation retention có thể gây reject hoặc tăng heap mà không rõ nguyên nhân.

## 12. Quy trình chọn chính sách cleanup

**1. Xác định executor.** Ghi implementation thực tế: ThreadPoolExecutor, ScheduledThreadPoolExecutor hay custom executor.

**2. Xác định queue.** Ghi queue type, bounded/unbounded, capacity và thời gian task có thể nằm chờ.

**3. Xác định task handle.** Biết object nào thực sự được enqueue: Runnable gốc, FutureTask hay wrapper/decorator.

**4. Xác định cancellation semantics.** Task có thể đang chờ, đang chạy, định kỳ hay đã hoàn tất; interrupt có được hỗ trợ không.

**5. Chọn cleanup.** Dùng remove() cho một task cụ thể, purge() cho nhiều Future cancelled trong ThreadPoolExecutor, remove-on-cancel cho scheduled task.

**6. Chọn tần suất.** Ưu tiên cleanup ngay khi cần giải phóng slot; gom purge khi cancellation theo đợt; tránh quét queue quá thường xuyên.

**7. Xác nhận lifecycle.** Sau cancellation, bảo đảm tài nguyên dùng chung không bị giải phóng trước khi task thực sự dừng.

**8. Đo và kiểm thử.** Theo dõi queue size, cancellation, removal, rejection, memory retention và latency.

## 13. Checklist vận hành

- [ ] Đã phân biệt Future cancellation với queue removal.
- [ ] Đã xác định đúng Runnable/FutureTask wrapper nằm trong queue.
- [ ] Đã biết task còn chờ hay đã được worker lấy ra.
- [ ] Đã dùng remove() cho task cụ thể khi có đúng handle.
- [ ] Đã dùng purge() để dọn các Future cancelled còn lại khi phù hợp.
- [ ] Đã đánh giá chi phí purge trên queue lớn.
- [ ] Đã bật remove-on-cancel cho ScheduledThreadPoolExecutor nếu workload cần.
- [ ] Đã chọn shutdown policies phù hợp với delayed và periodic task.
- [ ] Đã xác nhận interrupt và timeout được task xử lý hợp tác.
- [ ] Đã không sửa trực tiếp queue ngoài API được hỗ trợ.
- [ ] Đã theo dõi queue size, cancellation, rejection và memory retention.
- [ ] Đã kiểm thử race giữa cancel, dequeue và execution.
- [ ] Đã kiểm thử shutdown và termination của executor.

Hủy Future cập nhật trạng thái công việc và có thể gửi interrupt; remove/purge giải phóng phần tử còn nằm trong queue. ScheduledThreadPoolExecutor có chính sách remove-on-cancel để dọn delayed task ngay khi hủy. Chọn đúng cơ chế theo executor, queue và vòng đời task giúp tránh giữ payload không cần thiết, giải phóng queue capacity và bảo đảm cancellation không làm hỏng tài nguyên mà task đang sử dụng.
