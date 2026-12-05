# RejectedExecutionHandler và chính sách phản hồi khi quá tải

## 1. Vì sao executor phải có chính sách từ chối?

Một ứng dụng runtime thường nhận request, message hoặc công việc nền nhanh hơn khả năng xử lý tức thời của các worker. `ThreadPoolExecutor` dùng thread để thực thi task và một hàng đợi để giữ task đang chờ. Cả số worker lẫn dung lượng queue đều là tài nguyên hữu hạn cần được kiểm soát.

Khi worker đã đạt giới hạn và queue không thể nhận thêm task, executor không thể tiếp tục nhận công việc vô hạn. Nó cần một quy tắc quyết định task mới sẽ bị từ chối, chạy ở thread gửi task, bị loại bỏ hay được xử lý theo một cơ chế riêng. Quy tắc đó được triển khai qua `RejectedExecutionHandler`.

Chính sách từ chối là một phần của thiết kế quá tải (overload handling), không chỉ là chi tiết cấu hình thread pool. Nó ảnh hưởng đến:

- Độ trễ của request và thread gửi task.
- Khả năng giữ giới hạn heap, queue và thread.
- Việc có mất task hay không.
- Thời gian chờ và khả năng phục hồi khi dependency chậm.
- Cách hệ thống trả lỗi, retry hoặc tạo backpressure.
- Hành vi khi executor đang shutdown.

Một chính sách phù hợp phải phản ánh semantics của công việc. Task gửi email, cập nhật số dư, xử lý event telemetry và tính toán thumbnail không có cùng yêu cầu về mất dữ liệu, thứ tự, deadline hay retry.

## 2. Khi nào ThreadPoolExecutor từ chối task?

Một `ThreadPoolExecutor` có các tham số quan trọng:

- `corePoolSize`: số worker cốt lõi mà executor cố duy trì.
- `maximumPoolSize`: số worker tối đa có thể tạo.
- `keepAliveTime`: thời gian worker vượt mức core có thể chờ task trước khi kết thúc.
- `workQueue`: hàng đợi task chờ được thực thi.
- `RejectedExecutionHandler`: cách xử lý khi executor không thể nhận task.

Với lời gọi `execute(task)`, trình tự xử lý điển hình là:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, executor thử tạo worker mới để chạy task.
2. Nếu đã có đủ core worker, executor thử đưa task vào queue.
3. Nếu queue nhận được task, executor kiểm tra lại trạng thái chạy để xử lý race với shutdown; nếu cần, task được gỡ khỏi queue và bị từ chối.
4. Nếu queue không nhận task, executor thử tạo worker mới cho đến `maximumPoolSize`.
5. Nếu không thể tạo thêm worker hoặc executor đã shutdown, handler được gọi.

Vì vậy, rejection có thể xảy ra do hai nhóm nguyên nhân chính:

- **Quá tải:** worker đã chạm `maximumPoolSize` và queue không còn chỗ.
- **Vòng đời:** executor đã shutdown hoặc đang trong trạng thái không nhận task mới.

Không phải mọi `RejectedExecutionException` đều có nghĩa tải đang quá cao. Khi xử lý lỗi, cần kiểm tra cả trạng thái executor và các chỉ số queue/worker.

### 2.1. Ví dụ cấu hình queue hữu hạn

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Trong ví dụ, executor có tối đa 16 worker và queue chứa tối đa 200 task. Khi 8 core worker đã bận, task mới có thể được queue. Khi queue đầy, executor có thể tăng worker từ 8 lên 16. Nếu tất cả worker đều bận và queue đầy, task tiếp theo bị từ chối.

Các con số chỉ minh họa. Kích thước pool cần dựa trên loại công việc, CPU quota, thời gian phục vụ, số dependency và ngân sách bộ nhớ. Mỗi task đang nằm trong queue có thể giữ payload, closure, request context hoặc object graph đáng kể; queue capacity không chỉ là một con số về số task mà còn là ngân sách heap.

### 2.2. Vì sao queue không giới hạn làm thay đổi hành vi?

Nếu dùng queue không giới hạn như `LinkedBlockingQueue` không truyền capacity, queue thường có thể tiếp tục nhận task khi core worker đã bận. Khi đó, executor ít khi cần tạo worker vượt `corePoolSize`; `maximumPoolSize` gần như không còn tác dụng trong việc mở rộng theo tải. Rejection do queue đầy cũng khó xảy ra trước khi bộ nhớ cạn.

Nếu tốc độ đến lớn hơn tốc độ xử lý trong thời gian dài, queue có thể tích lũy task và làm heap tăng cho đến khi ứng dụng chậm hoặc gặp OOME. Queue hữu hạn giúp biến quá tải thành một tình huống có thể phát hiện và xử lý có chủ đích.

## 3. Bốn handler mặc định

`ThreadPoolExecutor` cung cấp bốn chính sách dựng sẵn. Chúng có hành vi rất khác nhau; không có handler nào phù hợp với mọi loại task.

### 3.1. AbortPolicy: từ chối bằng exception

`AbortPolicy` là chính sách mặc định. Khi executor không thể nhận task, handler ném `RejectedExecutionException`.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(task);
} catch (RejectedExecutionException rejected) {
    // Ghi nhận overload hoặc executor đã shutdown.
    respondOverloaded();
}
```

Ưu điểm:

- Caller biết task không được nhận và có thể quyết định trả lỗi, retry hoặc fallback.
- Không âm thầm mất task.
- Dễ quan sát bằng metrics và log.
- Giữ ranh giới thực thi rõ ràng giữa thread gửi và worker.

Hạn chế:

- Caller phải xử lý exception đúng cách.
- Nếu retry ngay lập tức mà không có backoff hoặc giới hạn, caller có thể tạo retry storm.
- Nếu bỏ qua exception, công việc vẫn có thể bị mất ở tầng nghiệp vụ dù handler đã báo lỗi rõ ràng.

Đây thường là lựa chọn an toàn khi task không được phép mất âm thầm và caller có khả năng phản hồi hoặc chuyển công việc sang một cơ chế bền vững khác.

### 3.2. CallerRunsPolicy: chạy task trên thread gửi

`CallerRunsPolicy` yêu cầu thread gọi `execute()` tự chạy task nếu executor chưa shutdown. Khi worker/queue quá tải, tốc độ gửi task bị giảm vì thread gửi phải dành thời gian thực thi task.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Ưu điểm:

- Tạo backpressure tự nhiên lên producer: gửi task chậm lại khi executor bận.
- Task không bị loại bỏ trong trường hợp executor còn hoạt động và handler chạy task.
- Có thể giảm tốc độ tạo backlog ở một pipeline đơn giản.

Rủi ro:

- Thread gửi task bị block bởi thời gian chạy task, làm request latency tăng.
- Nếu thread gửi là HTTP event loop, Netty event loop, UI thread hoặc thread điều phối nhạy latency, chạy task nặng trên đó có thể làm nghẽn nhiều request khác.
- Nếu task gửi thêm task vào cùng executor hoặc chờ kết quả từ task khác trong cùng pool, có thể tạo deadlock hoặc làm giảm năng lực xử lý.
- Khi executor đã shutdown, `CallerRunsPolicy` không chạy task; task bị bỏ qua mà không ném exception.

Chỉ dùng khi thread gửi có thể thực thi task an toàn, không vi phạm thread confinement và không làm hỏng latency của luồng nhận request. Nếu cần bảo đảm task được xử lý sau shutdown, phải có cơ chế lưu trữ hoặc điều phối khác.

### 3.3. DiscardPolicy: loại bỏ task mới một cách im lặng

`DiscardPolicy` bỏ task vừa bị từ chối và không ném exception.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.DiscardPolicy()
);
```

Chính sách này chỉ phù hợp khi task có thể mất mà không ảnh hưởng tính đúng đắn, chẳng hạn một số cập nhật telemetry có thể bỏ qua khi hệ thống quá tải và dữ liệu được tổng hợp lại từ nguồn khác.

Rủi ro lớn nhất là mất task mà caller không biết. Nếu dùng `submit()`, executor tạo `FutureTask` và đưa nó vào `execute()`. Khi `DiscardPolicy` loại bỏ FutureTask, `submit()` vẫn có thể trả về một `Future` chưa hoàn tất; caller gọi `get()` có thể chờ mãi nếu không có timeout hoặc cơ chế hủy riêng.

Do đó, không dùng `DiscardPolicy` cho task có kết quả được chờ qua `Future`, task cập nhật trạng thái nghiệp vụ hoặc công việc phải được xác nhận hoàn tất, trừ khi handler có cách hoàn tất/cancel kết quả một cách rõ ràng.

Nếu chấp nhận loại bỏ task, hãy phát metric đếm số task bị bỏ, ghi loại công việc và có chính sách sampling log. Không log từng task ở tải cực cao vì logging có thể trở thành nút thắt mới.

### 3.4. DiscardOldestPolicy: bỏ task cũ nhất trong queue rồi thử lại

`DiscardOldestPolicy` lấy và loại bỏ task ở đầu queue, sau đó thử gửi task mới thêm một lần nữa nếu executor chưa shutdown.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.DiscardOldestPolicy()
);
```

Chính sách này có thể phù hợp với một số luồng dữ liệu “mới nhất quan trọng hơn cũ”, ví dụ cập nhật trạng thái tạm thời mà chỉ cần giá trị mới nhất. Tuy nhiên, nó thay đổi semantics của queue FIFO bằng cách bỏ một task đã chờ.

Rủi ro:

- Task cũ bị loại bỏ mà không thông báo cho producer.
- Nếu task bị loại bỏ là `FutureTask` được tạo bởi `submit()`, Future đó có thể không bao giờ hoàn tất.
- Task mới có thể tiếp tục bị từ chối nếu nhiều producer đồng thời làm queue đầy; hành vi thử lại cần được hiểu rõ.
- Có thể phá vỡ thứ tự sự kiện hoặc làm mất bước trung gian cần thiết.
- Không phù hợp với task phải chạy đúng một lần hoặc task có side effect không thể bỏ qua.

Chỉ chọn khi bỏ task cũ là hành vi nghiệp vụ được cho phép và có thể quan sát. Nếu mục tiêu là giữ “trạng thái mới nhất”, một cấu trúc coalescing theo key hoặc mailbox chỉ giữ giá trị mới nhất thường thể hiện semantics rõ hơn việc loại bỏ tùy ý đầu queue.

## 4. So sánh handler theo semantics công việc

| Handler | Khi quá tải | Caller có biết task bị từ chối? | Rủi ro chính | Trường hợp cân nhắc |
|---|---|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Có | Caller không xử lý exception hoặc retry vô hạn | Task cần xác nhận, caller có thể trả lỗi/fallback |
| `CallerRunsPolicy` | Thread gửi tự chạy task nếu executor còn hoạt động | Không có rejection exception trong trường hợp chạy | Block event loop/request thread; task bị bỏ qua sau shutdown | Producer thread có thể chịu backpressure và chạy task an toàn |
| `DiscardPolicy` | Bỏ task mới | Không | Mất task âm thầm; Future có thể chờ mãi | Task best-effort, có thể mất và được đo đếm |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử gửi task mới | Không trực tiếp | Mất task cũ, phá thứ tự, Future cũ không hoàn tất | Dữ liệu cũ có thể bị thay thế bởi dữ liệu mới |

Trước khi chọn, hãy xác định task có thể mất không, có cần giữ thứ tự không, caller có thể chờ không, task có side effect không thể lặp không và kết quả có được đại diện bằng `Future` không.

## 5. Phân biệt `execute()` và `submit()` khi bị từ chối

`execute(Runnable)` gửi một Runnable để thực thi và không trả về kết quả. `submit()` bọc task trong một `FutureTask` và trả về `Future` để caller lấy kết quả hoặc kiểm tra trạng thái.

Với `AbortPolicy`, rejection ném exception ngay tại lời gọi `execute()`/`submit()`, nên caller có thể xử lý. Với handler loại bỏ im lặng, caller có thể không biết task đã bị bỏ. Đặc biệt, Future được trả về có thể ở trạng thái chưa hoàn tất nếu FutureTask bị discard khỏi queue.

Ví dụ tránh chờ vô hạn:

```java
Future<Result> future = executor.submit(this::calculate);
try {
    Result result = future.get(500, TimeUnit.MILLISECONDS);
    consume(result);
} catch (TimeoutException timeout) {
    future.cancel(true);
    handleTimeout();
} catch (ExecutionException failed) {
    handleTaskFailure(failed.getCause());
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    handleInterruptedWait();
}
```

Timeout ở `Future.get()` chỉ giới hạn thời gian caller chờ. Nó không tự đảm bảo task đã dừng. `cancel(true)` gửi yêu cầu interrupt; task phải hợp tác với cơ chế interrupt và giải phóng tài nguyên đúng cách.

Đối với các handler discard, cần có cách hoàn tất hoặc cancel Future tương ứng nếu task bị loại bỏ. Nếu không thể bảo đảm điều đó, dùng `AbortPolicy` hoặc custom handler có semantics rõ ràng.

## 6. Thiết kế custom RejectedExecutionHandler

Custom handler phù hợp khi chính sách mặc định không đáp ứng được nghiệp vụ, ví dụ cần ghi nhận rejection theo loại task, chuyển sang fallback, hoặc trả lỗi có cấu trúc cho tầng gọi.

### 6.1. Handler ghi nhận và từ chối rõ ràng

Đây là một mẫu đơn giản, giữ nguyên semantics fail-fast:

```java
final class ObservableAbortPolicy implements RejectedExecutionHandler {
    private final Counter rejectedCounter;

    ObservableAbortPolicy(Counter rejectedCounter) {
        this.rejectedCounter = rejectedCounter;
    }

    @Override
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        rejectedCounter.increment();
        throw new RejectedExecutionException(
                executor.isShutdown()
                        ? "Executor is shut down"
                        : "Executor capacity is exhausted");
    }
}
```

`Counter` trong ví dụ đại diện cho metric counter của ứng dụng, không phải lớp chuẩn của JDK. Trong triển khai thực tế, tránh đưa request ID hoặc dữ liệu có cardinality cao vào label metric. Có thể tách số rejection do shutdown và do saturation để chẩn đoán chính xác.

### 6.2. Fallback có giới hạn

Một handler có thể chuyển task sang một hàng đợi bền vững hoặc một dịch vụ khác. Tuy nhiên, fallback phải có giới hạn và semantics idempotent:

- Chỉ fallback cho loại task đã được cho phép.
- Giới hạn dung lượng hoặc quota của nơi nhận fallback.
- Có timeout và xử lý lỗi khi fallback không khả dụng.
- Dùng idempotency key nếu task có thể được gửi lại.
- Ghi nhận task đã được nhận, từ chối hay chuyển thành công.
- Không fallback vòng lặp trở lại cùng executor đang quá tải.

Nếu fallback là broker hoặc database, cần xem đây là một dependency mới với connection, latency, quota và failure mode riêng. Không thể coi fallback là vô hạn.

### 6.3. Tránh block vô hạn trong rejection handler

Một số hệ thống muốn chờ queue có chỗ rồi mới nhận task. Chờ có giới hạn có thể tạo backpressure, nhưng block vô hạn trong handler rất nguy hiểm:

- Thread gửi có thể là request thread hoặc event loop cần tiếp tục xử lý I/O.
- Worker đang gọi `execute()` lồng nhau có thể chờ queue trong khi chính worker đó là người cần hoàn tất task để giải phóng chỗ.
- Shutdown có thể xảy ra trong lúc handler đang chờ.
- Nhiều producer bị block đồng thời có thể giữ request context và payload trong heap.

Nếu cần admission wait, hãy thiết kế một lớp admission control riêng với semaphore hoặc quota, timeout rõ ràng và kiểm tra shutdown. Chỉ gọi `execute()` sau khi có quyền nhận task; nếu không lấy được permit trong deadline thì từ chối hoặc trả lỗi quá tải. Permit phải được trả đúng một lần khi task hoàn tất, bị hủy trước khi chạy hoặc không được nhận.

Không nên tùy tiện sửa trực tiếp `executor.getQueue()` từ handler. Queue nội bộ chủ yếu phục vụ monitoring/debugging; thao tác trực tiếp có thể bỏ qua một số kiểm tra trạng thái và làm phức tạp race với shutdown. Nếu thật sự phải tích hợp ở mức queue, cần hiểu hợp đồng của `ThreadPoolExecutor`, kiểm thử cạnh tranh và quản lý đầy đủ Future/task bị loại bỏ.

## 7. Kết hợp rejection với backpressure ở tầng ứng dụng

Handler chỉ là điểm cuối khi executor không nhận task. Một hệ thống ổn định nên điều tiết tải trước khi chạm rejection liên tục.

Các chiến lược phổ biến:

- **Giới hạn concurrency:** semaphore hoặc bulkhead giới hạn số request/tác vụ được phép vào một vùng xử lý.
- **Giới hạn tốc độ:** rate limiter giới hạn số công việc được nhận trong một đơn vị thời gian.
- **Queue hữu hạn:** giới hạn số task và lượng payload đang chờ.
- **Timeout/deadline:** không tiếp tục giữ task nếu thời gian còn lại không đủ để hoàn thành hữu ích.
- **Backpressure upstream:** yêu cầu producer giảm tốc, pause consumer hoặc giảm số message được fetch.
- **Load shedding:** từ chối sớm request ít ưu tiên hoặc công việc có thể bỏ.
- **Retry có kiểm soát:** backoff, jitter, giới hạn số lần thử và idempotency.

Ví dụ, một HTTP service có thể chuyển `RejectedExecutionException` thành phản hồi `503 Service Unavailable` hoặc `429 Too Many Requests` tùy ý nghĩa quá tải và chính sách API. Nếu biết thời điểm có thể thử lại, có thể trả `Retry-After`. Không nên trả `200 OK` khi task quan trọng chưa được nhận hoặc chưa được lưu bền vững.

Với consumer message, khi worker pool quá tải, có thể giảm số message được fetch hoặc tạm pause consumer. Nếu message đã được nhận nhưng task chưa được thực thi, cần giữ ack/nack và retry semantics nhất quán để không mất message hoặc xử lý trùng ngoài dự kiến.

## 8. Thiết kế queue và pool để rejection có ý nghĩa

### 8.1. Queue capacity phải dựa trên thời gian chờ và bộ nhớ

Queue lớn có thể hấp thụ burst ngắn nhưng cũng làm tăng thời gian chờ và giữ nhiều object trong heap. Queue nhỏ giúp phát hiện quá tải sớm nhưng có thể từ chối burst mà hệ thống có thể xử lý nếu có thêm một khoảng đệm.

Có thể ước lượng số task trung bình trong queue bằng định luật Little:

\[
L_q = \lambda \times W_q
\]

Trong đó `λ` là tốc độ task đi vào queue ổn định và `Wq` là thời gian chờ trung bình trong queue. Đây là giá trị trung bình, không phải capacity cần đặt trực tiếp. Khi chọn capacity, cần xét burst, phân bố service time, deadline và giới hạn heap.

Ví dụ, nếu queue nhận trung bình 100 task/giây và thời gian chờ trung bình là 0,2 giây, số task chờ trung bình xấp xỉ 20. Queue capacity 20 không có nghĩa đủ cho mọi tải; một burst ngắn hoặc task chậm có thể khiến queue đầy nhanh hơn.

### 8.2. Ước lượng bộ nhớ queue

Task trong queue có thể giữ payload, closure, `FutureTask`, request context và tham chiếu tới nhiều object khác. Nếu mỗi task giữ trung bình 32 KiB và queue capacity là 1.000, payload/object graph giữ lại có thể ở mức khoảng 31,25 MiB, chưa tính overhead của queue node, wrapper và biến thiên kích thước task.

Hãy đo retained heap thực tế hoặc dùng payload size/weight để lập ngân sách. Queue giới hạn theo số phần tử vẫn có thể chiếm quá nhiều bộ nhớ nếu một số task giữ object graph lớn.

### 8.3. SynchronousQueue và queue có buffer

`SynchronousQueue` không lưu task chờ theo cách thông thường; mỗi lần handoff cần có worker nhận trực tiếp. Nếu không có worker nhận, executor có thể tạo thêm worker đến `maximumPoolSize`, sau đó từ chối. Cấu hình này phù hợp với một số workload cần handoff trực tiếp nhưng phải giới hạn max thread cẩn thận.

Queue có buffer như `ArrayBlockingQueue` hoặc `LinkedBlockingQueue` có capacity hữu hạn cho phép hấp thụ burst. Khi queue đầy, executor mới thử mở rộng worker vượt core cho đến max. Lựa chọn queue vì vậy thay đổi hoàn toàn cách pool tăng worker và thời điểm rejection xuất hiện.

## 9. Phân biệt saturation với shutdown

Handler nhận cả task lẫn executor, vì vậy có thể kiểm tra `executor.isShutdown()`. Cần tách hai tình huống trong metric và log:

- **Saturation:** executor vẫn chạy nhưng worker/queue đã đạt giới hạn. Tầng gọi có thể giảm tải, trả 429/503 hoặc chuyển fallback.
- **Shutdown:** executor không còn nhận công việc mới vì lifecycle đang kết thúc. Đây thường là lỗi wiring/lifecycle nếu producer vẫn gửi task sau khi service dừng.

Không retry task liên tục khi executor đã shutdown. Retry chỉ làm tăng tải lên một thành phần sẽ không nhận task nữa. Khi shutdown, cần dừng producer trước, sau đó drain hoặc cancel công việc theo chính sách lifecycle.

Race giữa shutdown và submit là bình thường trong hệ thống đồng thời. Một task có thể được tạo khi producer nghĩ service còn hoạt động nhưng executor vừa chuyển sang shutdown. Caller phải xử lý rejection và đảm bảo tài nguyên của task được giải phóng nếu task không được nhận.

Khi dùng `shutdownNow()`, executor yêu cầu worker đang chạy dừng và trả về danh sách task còn nằm trong queue mà chưa bắt đầu. Các task này không tự động được thực thi; nếu phần tử là `FutureTask`, Future tương ứng có thể vẫn chưa hoàn tất nếu ứng dụng không cancel hoặc hoàn tất nó. Quy trình shutdown cần xử lý danh sách task chưa chạy theo semantics nghiệp vụ, giải phóng tài nguyên đã chuẩn bị và thông báo cho caller nếu công việc bị hủy.

## 10. Metrics và cảnh báo

Để hiểu rejection, cần theo dõi cả handler và trạng thái pool:

| Metric | Ý nghĩa |
|---|---|
| `pool_size` | Số worker hiện tại |
| `active_threads` | Số worker đang thực thi task |
| `core_pool_size` / `max_pool_size` | Giới hạn worker |
| `queue_depth` / `queue_remaining` | Số task đang chờ và dung lượng còn lại |
| `completed_task_count` | Số task đã hoàn tất |
| `task_duration` | Thời gian thực thi task |
| `queue_wait_time` | Thời gian từ lúc enqueue đến lúc bắt đầu chạy |
| `rejected_total` | Tổng task bị handler từ chối hoặc loại bỏ |
| `caller_runs_total` | Số task chạy trên thread gửi nếu có đo riêng |
| `fallback_total` | Số task chuyển thành công sang fallback |
| `task_cancelled_total` | Số task bị hủy |

Nên phân loại rejection theo nguyên nhân saturation/shutdown và theo loại công việc có cardinality hữu hạn. Tránh gắn user ID, request ID hoặc payload vào label metrics.

Các dấu hiệu cảnh báo:

- Queue depth duy trì gần capacity và queue wait tăng.
- Active thread chạm max trong thời gian dài.
- Rejection tăng cùng latency hoặc error rate.
- Caller-runs tăng khiến request thread chậm.
- Task hoàn tất chậm hơn tốc độ task đến.
- Heap tăng theo queue depth hoặc pending bytes.
- Executor shutdown nhưng producer vẫn tiếp tục submit.

Không đặt cảnh báo chỉ dựa trên một lần queue đầy. Một burst ngắn có thể là bình thường nếu queue nhanh chóng giảm và latency vẫn trong SLO. Cần quan sát xu hướng, thời gian kéo dài và tác động tới người dùng.

## 11. Ví dụ xử lý rejection ở tầng HTTP

Một service có thể dùng `AbortPolicy` để từ chối rõ ràng khi pool quá tải:

```java
void handleRequest(HttpRequest request, HttpResponse response) {
    RequestData data = RequestData.from(request); // DTO độc lập với request gốc.
    try {
        executor.execute(() -> process(data));
        response.accepted();
    } catch (RejectedExecutionException rejected) {
        if (executor.isShutdown()) {
            response.serviceUnavailable("Service is stopping");
        } else {
            response.serviceUnavailable("Service is overloaded");
        }
    }
}
```

Đoạn mã chỉ minh họa luồng quyết định; `RequestData` là DTO của ứng dụng. Trong ứng dụng thực tế, không nên giữ đối tượng request/response có vòng đời ngắn rồi sử dụng bất đồng bộ sau khi framework đã tái sử dụng hoặc đóng chúng. Hãy trích xuất dữ liệu cần thiết thành DTO bất biến trước khi submit, và chỉ gửi phản hồi theo đúng lifecycle của framework. Nếu `process(data)` thất bại sau khi task đã được nhận, lỗi phải được ghi nhận và xử lý qua cơ chế async result/error riêng; `202 Accepted` không đồng nghĩa công việc đã hoàn tất.

Nếu API trả `202 Accepted`, điều đó chỉ nên xảy ra sau khi task đã được executor hoặc một hệ thống lưu bền vững nhận thành công. Nếu task chỉ nằm trong bộ nhớ và sẽ mất khi process restart, API cần công bố rõ mức bảo đảm hoặc dùng broker/database/outbox phù hợp.

## 12. Kiểm thử chính sách từ chối

Không chỉ kiểm thử handler bằng cách gọi trực tiếp method `rejectedExecution()`. Hãy kiểm tra hành vi thông qua executor thật với worker và queue được kiểm soát.

Các ca kiểm thử quan trọng:

1. **Queue đầy:** block worker đầu tiên, lấp queue, vượt max worker và xác nhận task kế tiếp bị xử lý theo policy.
2. **Executor shutdown:** gọi `shutdown()` rồi submit task; xác nhận hành vi phù hợp với policy và caller.
3. **CallerRuns:** xác nhận task chạy trên đúng thread gửi và không làm hỏng event loop/thread confinement.
4. **Discard:** xác nhận mất task được đếm và caller không chờ Future vô hạn.
5. **DiscardOldest:** xác nhận task nào bị bỏ, thứ tự có đúng semantics và Future cũ được xử lý.
6. **Retry:** xác nhận retry có backoff/jitter, deadline và giới hạn số lần thử.
7. **Fallback:** xác nhận fallback có capacity, timeout và xử lý idempotency.
8. **Shutdown race:** submit đồng thời với shutdown; xác nhận task được nhận, từ chối hoặc hủy theo hợp đồng, không bị treo.
9. **Task cleanup:** task bị từ chối không để lại connection, buffer, permit hoặc request context đã mượn.
10. **Overload kéo dài:** đo queue depth, rejection, heap, latency và throughput để xác nhận hệ thống không tích lũy backlog vô hạn.

Để tạo queue đầy một cách xác định, có thể dùng task kiểm thử chờ trên `CountDownLatch`, queue nhỏ và pool có core/max cố định. Luôn giải phóng latch trong `finally` để test không treo khi assertion thất bại.

## 13. Các sai lầm thường gặp

- **Dùng queue không giới hạn để tránh rejection:** backlog có thể chiếm heap và tăng latency vô hạn. Dùng queue hữu hạn và backpressure.
- **Chọn CallerRuns cho mọi service:** request/event loop có thể phải chạy task nặng. Kiểm tra thread gửi có được phép thực thi công việc đó không.
- **Dùng Discard cho task có Future:** Future có thể không bao giờ hoàn tất. Dùng AbortPolicy hoặc hoàn tất/cancel Future rõ ràng.
- **Dùng DiscardOldest mà không xét thứ tự:** task cũ có thể là bước nghiệp vụ bắt buộc. Chỉ dùng khi semantics cho phép thay thế dữ liệu cũ.
- **Retry ngay khi bị từ chối:** producer làm executor quá tải hơn. Dùng backoff, jitter, deadline và giới hạn retry.
- **Coi rejection luôn là saturation:** executor có thể đã shutdown. Phân biệt trạng thái vòng đời.
- **Block vô hạn trong handler:** có thể giữ request thread, gây deadlock hoặc làm heap tăng. Dùng admission control có timeout.
- **Không đo rejection:** task bị bỏ hoặc caller-runs có thể diễn ra mà vận hành không biết. Thêm metric và cảnh báo phù hợp.
- **Tăng maxPoolSize để chữa mọi overload:** thêm thread có thể tăng CPU contention, stack memory và áp lực dependency. Đo bottleneck trước khi tăng.

## 14. Checklist chọn chính sách

- Task có được phép mất không? Nếu có, trường hợp mất nào được nghiệp vụ chấp nhận?
- Task có yêu cầu giữ thứ tự hoặc xử lý đúng một lần không?
- Caller có thể nhận exception và phản hồi 429/503 hoặc fallback không?
- Thread gửi có thể chạy task an toàn nếu dùng CallerRuns không?
- Task được submit có trả `Future` mà caller sẽ chờ không?
- Queue có giới hạn số task và tổng payload bytes không?
- Executor shutdown có được phân biệt với saturation không?
- Retry có backoff, jitter, deadline và idempotency không?
- Fallback có giới hạn, timeout và metrics riêng không?
- Rejection, caller-runs, discard và queue wait có được đo không?
- Task bị từ chối có giải phóng tài nguyên đã chuẩn bị trước khi submit không?
- Chính sách đã được kiểm thử khi queue đầy, shutdown và tải kéo dài chưa?

## 15. Kết luận

`RejectedExecutionHandler` quyết định cách `ThreadPoolExecutor` phản hồi khi không thể nhận task mới do saturation hoặc shutdown. `AbortPolicy` từ chối rõ ràng; `CallerRunsPolicy` tạo backpressure bằng cách chạy task trên thread gửi; `DiscardPolicy` bỏ task mới; `DiscardOldestPolicy` bỏ task đầu queue rồi thử nhận task mới. Mỗi lựa chọn thay đổi semantics về mất task, thứ tự, latency và Future.

Hãy chọn policy theo yêu cầu nghiệp vụ và đặc tính thread gửi. Queue cần hữu hạn, rejection cần được quan sát, retry và fallback cần có giới hạn, còn shutdown phải dừng producer trước khi đóng executor. Khi kết hợp handler với admission control, timeout, backpressure và metrics, ứng dụng có thể phản hồi quá tải có kiểm soát thay vì tích lũy task cho đến khi cạn heap hoặc làm toàn bộ runtime mất ổn định.
