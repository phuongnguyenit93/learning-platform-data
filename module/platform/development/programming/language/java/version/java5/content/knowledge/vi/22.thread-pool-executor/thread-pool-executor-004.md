# Hàng đợi có giới hạn, không giới hạn và SynchronousQueue

## 1. Vì sao lựa chọn hàng đợi quyết định hành vi của ThreadPoolExecutor?

`ThreadPoolExecutor` quản lý một nhóm worker thread để thực thi các tác vụ. Khi ứng dụng gọi `execute(task)` hoặc `submit(task)`, executor cần quyết định:

- Có tạo worker mới để chạy task ngay không?
- Nếu số worker đã đạt `corePoolSize`, task sẽ được giữ chờ ở đâu?
- Khi hàng đợi đầy hoặc không thể nhận task, executor sẽ mở rộng worker hay từ chối?
- Nếu tải đến nhanh hơn tốc độ xử lý, hệ thống kiểm soát backlog và áp lực lên bộ nhớ thế nào?

**Loại hàng đợi ảnh hưởng trực tiếp đến cách ThreadPoolExecutor sử dụng `corePoolSize` và `maximumPoolSize`.** Cùng một cấu hình số worker nhưng thay hàng đợi có thể tạo ra hành vi hoàn toàn khác: ưu tiên xếp chờ, tăng worker hoặc chuyển giao task trực tiếp.

Ba lựa chọn quan trọng:

1. **Bounded queue:** hàng đợi có dung lượng tối đa xác định, ví dụ `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)`.
2. **Unbounded queue:** hàng đợi không có giới hạn dung lượng hữu ích do ứng dụng cấu hình, thường là `LinkedBlockingQueue` mặc định.
3. **SynchronousQueue:** hàng đợi chuyển giao trực tiếp, không lưu phần tử để chờ.

Các API này vẫn là thành phần chuẩn của Java hiện đại. Mục tiêu là chọn cấu hình phù hợp với tải, độ trễ và giới hạn tài nguyên của ứng dụng; không dựa vào một con số pool size đơn lẻ.

Sau bài học, bạn có thể:

- Mô tả chính xác thứ tự quyết định trong `ThreadPoolExecutor.execute()`.
- Giải thích tại sao unbounded queue khiến `maximumPoolSize` thường không phát huy tác dụng.
- Chọn bounded queue để giới hạn backlog và tạo backpressure.
- Hiểu `SynchronousQueue` chuyển giao task trực tiếp và ảnh hưởng đến việc mở rộng worker.
- Thiết kế rejection policy, shutdown và giám sát queue.
- Tránh các cấu hình có thể gây cạn bộ nhớ, tạo quá nhiều thread hoặc làm tăng latency không kiểm soát.

## 2. Thuật toán nhận task của ThreadPoolExecutor

Để chọn queue đúng, trước tiên cần hiểu `execute(Runnable)`. Quy tắc cốt lõi của `ThreadPoolExecutor` là:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, thử tạo worker mới và giao task trực tiếp cho worker đó.
2. Nếu đã đạt core size và executor vẫn đang chạy, thử đưa task vào `workQueue` bằng `offer()`.
3. Nếu đưa vào queue thành công, kiểm tra lại trạng thái executor vì nó có thể đã shutdown trong lúc enqueue. Nếu không còn running, thử gỡ task và từ chối; nếu không có worker nào, tạo worker để xử lý queue.
4. Nếu queue không nhận task, thử tạo worker mới cho task, miễn số worker chưa vượt `maximumPoolSize`.
5. Nếu không thể tạo worker, gọi `RejectedExecutionHandler`.

Sơ đồ:

```mermaid
flowchart TD
    A["execute(task)"] --> B{"workerCount < corePoolSize?"}
    B -->|Có| C["Thử tạo core worker chạy task"]
    C -->|Thành công| Z["Task được nhận"]
    C -->|Thất bại| D["Thử enqueue"]
    B -->|Không| D
    D --> E{"Executor đang chạy và queue.offer thành công?"}
    E -->|Có| F["Recheck trạng thái executor"]
    F --> G{"Vẫn RUNNING?"}
    G -->|Có| H{"Có worker không?"}
    H -->|Không| I["Tạo worker rỗng để lấy task từ queue"]
    H -->|Có| Z
    I --> Z
    G -->|Không| J["Gỡ task nếu có thể và reject"]
    E -->|Không| K["Thử tạo non-core worker đến maximumPoolSize"]
    K -->|Thành công| Z
    K -->|Thất bại| L["RejectedExecutionHandler"]
```

**Ý nghĩa quan trọng:** ThreadPoolExecutor không mặc định tăng worker lên `maximumPoolSize` ngay khi core worker bận. Nó ưu tiên thử enqueue trước. Chỉ khi queue không nhận task, executor mới thử tạo non-core worker.

Điều này giải thích sự khác biệt lớn giữa bounded, unbounded và synchronous queue.

### 2.1. Ví dụ cấu hình chung

Constructor thường dùng:

```java
new ThreadPoolExecutor(
        corePoolSize,
        maximumPoolSize,
        keepAliveTime,
        timeUnit,
        workQueue,
        threadFactory,
        rejectedExecutionHandler
);
```

| Tham số | Vai trò |
| --- | --- |
| `corePoolSize` | Mức worker lõi mà executor cố duy trì theo chính sách |
| `maximumPoolSize` | Số worker tối đa được phép tồn tại |
| `keepAliveTime` | Thời gian worker vượt core có thể chờ task trước khi kết thúc |
| `workQueue` | Nơi giữ task chờ hoặc chuyển giao trực tiếp |
| `threadFactory` | Tạo worker thread |
| `RejectedExecutionHandler` | Xử lý task không được nhận |

`keepAliveTime` chủ yếu áp dụng cho worker vượt core; có thể cho worker lõi timeout bằng `allowCoreThreadTimeOut(true)` khi chính sách và cấu hình thời gian phù hợp. Hàng đợi không quyết định cleanup của task hoặc việc shutdown executor; đó là các phần riêng của lifecycle.

## 3. Bounded queue: giới hạn backlog

Bounded queue có dung lượng tối đa xác định. Khi đầy, `offer(task)` trả `false`; ThreadPoolExecutor sẽ thử tạo worker vượt core. Nếu đã đạt maximum pool size, task bị chuyển tới rejection handler.

Các lựa chọn thường dùng:

| Queue | Đặc điểm |
| --- | --- |
| `ArrayBlockingQueue<E>` | Mảng cố định, dung lượng phải khai báo, có tùy chọn fairness |
| `LinkedBlockingQueue<E>` | Queue liên kết; có thể truyền capacity để giới hạn số phần tử |
| `ArrayBlockingQueue<>(capacity, true)` | Có fairness cho thứ tự chờ truy cập queue; không đồng nghĩa task hoàn thành theo FIFO tuyệt đối |

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Diễn giải:

- Tối đa bốn worker lõi được tạo khi có nhu cầu.
- Khi bốn worker đã được tạo, task mới được đưa vào queue tối đa 200 phần tử.
- Khi queue đầy, executor có thể tạo worker thứ năm đến thứ tám.
- Khi tám worker đều đã tồn tại và queue vẫn đầy, task mới bị từ chối bằng `RejectedExecutionException` theo `AbortPolicy`.

Số lượng 4, 8 và 200 chỉ là ví dụ. Cần đo thời gian xử lý, tốc độ đến, dung lượng bộ nhớ mỗi task và giới hạn downstream để chọn số phù hợp.

### 3.1. Dung lượng bounded queue ảnh hưởng điều gì?

Queue capacity là giới hạn số **task đang chờ**, không phải số worker và cũng không phải tổng số task được xử lý trong suốt vòng đời ứng dụng.

Nếu capacity quá nhỏ:

- Task bị từ chối thường xuyên trong các đợt tăng tải ngắn.
- Worker có thể được mở rộng nhanh đến maximum.
- Latency của producer tăng nếu rejection policy chạy task ngay trong caller.

Nếu capacity quá lớn:

- Nhiều task chờ lâu trước khi được chạy.
- Bộ nhớ bị giữ bởi task object, payload và các tham chiếu liên quan.
- Hệ thống có thể tiếp tục nhận việc dù thời gian chờ đã vượt SLA.
- Khi downstream chậm, backlog che giấu vấn đề quá tải thay vì giải quyết nó.

Dung lượng cần dựa trên **độ trễ chờ cho phép**, kích thước trung bình của task, burst dự kiến và tốc độ worker có thể xử lý.

### 3.2. Ví dụ kiểm soát admission bằng queue có giới hạn

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        20,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(50),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::processRequest);
} catch (RejectedExecutionException overloaded) {
    // Trả HTTP 429/503, ghi nhận metric hoặc chuyển sang cơ chế retry.
}
```

Ví dụ cho thấy tầng gọi biết rõ khi executor không nhận được task. Ứng dụng có thể trả trạng thái quá tải, giới hạn tốc độ gửi hoặc dùng một kênh bền vững khác theo yêu cầu nghiệp vụ.

**Bounded queue không tự tạo backpressure hoàn chỉnh.** Nó cung cấp một điểm để hệ thống phát hiện quá tải. Producer phải quyết định chờ, giảm tốc độ, từ chối hoặc lưu việc ở nơi khác.

## 4. Unbounded queue: ưu tiên xếp chờ

Một unbounded queue không có capacity hữu hạn hữu ích do ứng dụng cấu hình. Ví dụ:

```java
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        20,
        30,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);
```

Constructor không truyền capacity tạo `LinkedBlockingQueue` với capacity mặc định rất lớn (giới hạn biểu diễn là `Integer.MAX_VALUE`), không phải bộ nhớ vô hạn theo nghĩa vật lý.

### 4.1. Vì sao maximumPoolSize thường không có tác dụng?

Với queue unbounded, khi số worker đạt `corePoolSize`, `offer(task)` thông thường vẫn thành công. Vì queue không đầy, bước tạo non-core worker gần như không được kích hoạt.

Do đó, cấu hình:

```java
new ThreadPoolExecutor(
        4,
        20,
        30,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);
```

thường hoạt động với khoảng bốn worker xử lý task, dù `maximumPoolSize` là 20. Executor xếp thêm việc vào queue thay vì mở rộng đến 20 worker.

Đây không phải lỗi của ThreadPoolExecutor; đó là hệ quả trực tiếp của thuật toán nhận task.

### 4.2. Rủi ro backlog và cạn bộ nhớ

Nếu tốc độ task đến lớn hơn tốc độ xử lý trong một khoảng thời gian dài, queue tiếp tục tăng. Mỗi phần tử có thể giữ:

- Runnable/Callable hoặc FutureTask.
- Payload, object graph, buffer và tham chiếu tới request.
- Context, callback hoặc dữ liệu cần thiết để chạy sau.

Khi backlog tăng quá lớn, ứng dụng có thể chịu GC pressure, latency cao và cuối cùng `OutOfMemoryError`.

Unbounded queue có thể phù hợp khi tải đã được kiểm soát từ upstream, số task chờ có giới hạn thực tế theo workload và chấp nhận latency chờ. Không nên chọn chỉ vì muốn tránh rejection.

### 4.3. Executors.newFixedThreadPool cũng dùng unbounded queue

Factory method:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
```

vẫn là API chuẩn và có thể phù hợp cho workload nhỏ hoặc được kiểm soát. Tuy nhiên, fixed thread pool tiện ích sử dụng queue không giới hạn; số worker cố định không có nghĩa backlog được giới hạn.

Nếu hệ thống cần giới hạn số task chờ và có rejection policy rõ ràng, hãy cấu hình `ThreadPoolExecutor` trực tiếp với bounded queue.

## 5. SynchronousQueue: chuyển giao trực tiếp, không lưu backlog

`SynchronousQueue<E>` là một hàng đợi đặc biệt có **dung lượng bằng không**. Nó không giữ task để consumer lấy sau. Mỗi thao tác đưa phần tử vào cần được ghép với một thao tác nhận tương ứng.

Trong ThreadPoolExecutor, điều này có nghĩa:

- Nếu worker đang chờ nhận task, queue có thể chuyển giao trực tiếp task cho worker đó.
- Nếu không có worker chờ nhận, `offer(task)` không thể giữ task lại và trả `false`.
- ThreadPoolExecutor sau đó thử tạo worker mới nếu chưa đạt `maximumPoolSize`.
- Nếu đã đạt maximum, task bị từ chối theo rejection handler.

Ví dụ:

```java
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        50,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>()
);
```

Cấu hình kiểu này thường được dùng cho mô hình direct handoff và có thể mở rộng số worker mạnh khi task đến liên tục. Cần đặt maximum hợp lý để tránh tạo quá nhiều platform thread.

### 5.1. SynchronousQueue không phải queue có một slot

Không nên hiểu `SynchronousQueue` là queue capacity 1. Nó không giữ một phần tử chờ. Producer và consumer phải gặp nhau để chuyển giao.

Ví dụ thao tác độc lập:

```java
SynchronousQueue<String> handoff = new SynchronousQueue<>();

boolean accepted = handoff.offer("job");
System.out.println(accepted); // false nếu không có consumer đang chờ phù hợp.
```

`offer` không chờ để consumer xuất hiện sau đó. Ngược lại, `put` có thể chờ cho đến khi consumer nhận phần tử hoặc thread bị interrupt.

### 5.2. Tùy chọn fairness

`SynchronousQueue` có constructor nhận boolean:

```java
SynchronousQueue<Runnable> fairHandoff =
        new SynchronousQueue<>(true);
```

`true` yêu cầu chính sách truy cập công bằng theo thứ tự FIFO giữa các thread producer/consumer đang chờ ghép cặp theo hợp đồng của queue. Nó không có nghĩa task được thực thi hoặc hoàn thành theo FIFO tuyệt đối: worker có thể khác nhau về tốc độ và task có thời gian chạy khác nhau.

Chỉ bật fairness khi chính sách công bằng là yêu cầu có ý nghĩa và chi phí hiệu năng đã được đánh giá.

## 6. So sánh ba loại queue trong cùng thuật toán

| Đặc điểm | Bounded queue | Unbounded queue | SynchronousQueue |
| --- | --- | --- | --- |
| Lưu task chờ | Có, đến capacity | Có, cho đến giới hạn tài nguyên | Không |
| Khi core worker bận | Thử enqueue | Thường enqueue thành công | Handoff nếu có worker chờ; nếu không thì offer thất bại |
| Khi queue không nhận task | Tạo worker đến maximum | Thường chỉ khi lỗi/không thể enqueue | Tạo worker đến maximum |
| Khi maximum đã đạt | Queue đầy thì reject | Thường ít gặp do queue còn nhận | Không có worker nhận trực tiếp thì reject |
| Backlog có giới hạn rõ | Có | Không | Không lưu backlog trong queue |
| Rủi ro nổi bật | Rejection khi đầy, queue wait | Tăng bộ nhớ/latency | Tăng worker nhanh hoặc rejection khi hết worker |
| Hợp với | Tải có giới hạn và cần kiểm soát quá tải | Tải upstream đã kiểm soát, chấp nhận chờ | Direct handoff, task đến không muốn xếp backlog |

Sơ đồ ý tưởng:

```text
Bounded:
core workers -> queue (capacity N) -> extra workers -> reject

Unbounded:
core workers -> queue (rất lớn) -> backlog tăng
               maximumPoolSize thường không được dùng

SynchronousQueue:
core workers -> direct handoff
             -> nếu không có receiver: extra worker đến maximum
             -> nếu hết worker: reject
```

## 7. Ví dụ quan sát thứ tự mở rộng worker

Giả sử cấu hình:

```java
new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(2),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Giả sử bốn task đầu đang chạy lâu và worker đã bận:

| Task gửi | Worker/queue ở trạng thái giả định | Kết quả |
| --- | --- | --- |
| Task 1 | Chưa có worker | Tạo worker 1 (core) |
| Task 2 | Worker count dưới core | Tạo worker 2 (core) |
| Task 3 | Đã đạt core | Vào queue vị trí 1 |
| Task 4 | Queue còn chỗ | Vào queue vị trí 2 |
| Task 5 | Queue đầy | Tạo worker 3 (non-core) |
| Task 6 | Queue vẫn đầy | Tạo worker 4 (non-core) |
| Task 7 | Đã đạt maximum, queue đầy | Rejected |

Bảng mô tả trường hợp worker đang bận và queue đầy dần. Trong thực tế, nếu worker hoàn thành nhanh và lấy task khỏi queue giữa các lần submit, trạng thái có thể khác.

Với `SynchronousQueue`, khi worker 1 và 2 đều đang bận và không có worker chờ nhận, task 3 không thể vào queue; executor thử tạo worker 3 ngay. Các task tiếp theo tiếp tục tạo worker đến maximum. Với unbounded `LinkedBlockingQueue`, task 3 và các task tiếp theo được enqueue nên executor không cần mở worker vượt core.

Đây là lý do không thể đánh giá cấu hình executor chỉ bằng hai số `corePoolSize` và `maximumPoolSize` mà bỏ qua queue.

## 8. Rejection policy khi không thể nhận task

Khi queue không nhận task và executor không thể tạo worker thêm, `RejectedExecutionHandler` được gọi. Bốn policy chuẩn:

| Policy | Hành vi | Rủi ro/ứng dụng |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Báo lỗi rõ; caller có thể trả lỗi hoặc retry có kiểm soát |
| `CallerRunsPolicy` | Chạy task trong thread gọi `execute` nếu executor chưa shutdown | Tạo áp lực ngược lên producer; có thể làm chậm request thread |
| `DiscardPolicy` | Bỏ task mới mà không báo lỗi | Có thể mất việc âm thầm |
| `DiscardOldestPolicy` | Bỏ phần tử ở đầu queue rồi thử submit task mới lại | Có thể bỏ task quan trọng; cần hiểu chính xác head theo queue |

### 8.1. AbortPolicy: lựa chọn rõ ràng

`AbortPolicy` là mặc định của constructor `ThreadPoolExecutor`. Caller nhận `RejectedExecutionException` và có thể:

- Trả mã quá tải phù hợp ở API.
- Ghi metric và log có giới hạn.
- Retry sau backoff nếu nghiệp vụ cho phép.
- Chuyển task sang một hệ thống lưu trữ/queue bền vững khác.
- Từ chối request sớm thay vì giữ một backlog vô hạn.

Đây thường là lựa chọn dễ quan sát và kiểm soát.

### 8.2. CallerRunsPolicy: backpressure bằng tốc độ producer

`CallerRunsPolicy` chạy task trong thread gọi `execute()` khi executor chưa shutdown. Producer phải tự thực thi công việc, do đó tốc độ gửi việc giảm theo thời gian task.

Điều này có thể tạo backpressure đơn giản nhưng cần cẩn trọng:

- Nếu caller là event loop hoặc thread xử lý HTTP, nó có thể bị block lâu.
- Nếu task gọi ngược vào chính executor hoặc giữ lock mà task cần, có thể gây deadlock hoặc tăng latency.
- Khi executor đã shutdown, policy không chạy task và cũng không ném rejection theo hành vi chuẩn; task có thể bị bỏ qua.

Không dùng CallerRuns một cách mù quáng cho mọi loại producer.

### 8.3. DiscardPolicy và DiscardOldestPolicy

Hai policy này có thể làm mất task mà caller không nhận được tín hiệu rõ ràng. Chỉ sử dụng nếu nghiệp vụ chấp nhận mất task và có cơ chế quan sát khác.

`DiscardOldestPolicy` lấy phần tử ở đầu queue bằng `poll()` rồi thử submit task mới. Với FIFO queue, phần tử đầu thường là task chờ lâu nhất; với queue có thứ tự ưu tiên, phần tử đầu có thể là task quan trọng nhất theo comparator. Vì thế, không dùng policy này mà không hiểu queue đang sắp xếp theo tiêu chí nào.

### 8.4. Rejection handler tùy chỉnh

Có thể ghi nhận số lần reject và thông báo cho tầng gọi:

```java
RejectedExecutionHandler handler = (task, executor) -> {
    metrics.incrementRejectedTasks();

    throw new RejectedExecutionException(
            "Worker pool is saturated or shut down");
};
```

Tên `metrics` là thành phần do ứng dụng cung cấp. Handler cần nhanh, không block lâu và không tạo vòng submit lặp vô hạn. Nếu muốn lưu task vào một hệ thống khác, phải xác định idempotency, thứ tự và xử lý lỗi của đường dự phòng.

## 9. submit(), Future và task bị bỏ âm thầm

`ExecutorService.submit(...)` thường tạo một `FutureTask` rồi gọi `execute(futureTask)`. Với `AbortPolicy`, nếu bị reject thì caller nhận exception. Nhưng với policy bỏ task như `DiscardPolicy` hoặc một handler tùy chỉnh âm thầm bỏ, Future có thể không bao giờ được hoàn tất.

Ví dụ nguy hiểm:

```java
Future<Result> future = executor.submit(this::calculate);

// Nếu rejection handler âm thầm bỏ FutureTask,
// future.get() có thể chờ vô hạn.
Result result = future.get();
```

Đây là lý do các policy discard cần đặc biệt thận trọng khi dùng `submit()`. Nếu task bị bỏ, phải có một cơ chế hoàn tất/cancel Future hoặc thông báo lỗi cho caller; nếu không, code chờ kết quả có thể bị treo.

Nếu cần kiểm soát rõ, ưu tiên `AbortPolicy` hoặc handler tùy chỉnh ném rejection. Khi retry, không submit vô hạn trong chính rejection handler; hãy chuyển quyết định retry tới một tầng điều phối có giới hạn và backoff.

## 10. Chọn queue theo đặc điểm workload

Không có một queue tốt nhất cho mọi hệ thống. Hãy bắt đầu từ hành vi workload:

| Đặc điểm workload | Hướng cân nhắc |
| --- | --- |
| Task có thời gian xử lý ngắn, tải ổn định, cần backlog giới hạn | Bounded queue |
| Task tốn bộ nhớ, latency chờ phải kiểm soát | Bounded queue nhỏ hơn, admission control rõ |
| Upstream đã giới hạn số task và chấp nhận backlog | Unbounded queue có giám sát |
| Muốn chuyển giao trực tiếp, không giữ task chờ | SynchronousQueue |
| Task blocking lâu và cần nhiều worker platform | Cân nhắc SynchronousQueue với maximum/giới hạn tài nguyên hợp lý hoặc thiết kế worker theo nhóm |
| Task CPU-bound | Số worker thường gắn với năng lực CPU; queue không thay thế sizing |
| Task gọi DB/API có giới hạn connection | Pool và admission phải tôn trọng giới hạn downstream |

### 10.1. Không chọn capacity chỉ bằng số worker

Một cách ước lượng ban đầu có thể dùng tốc độ task đến `λ`, tốc độ hoàn tất `μ` và thời gian chờ chấp nhận được. Nếu tốc độ đến trung bình lớn hơn tốc độ xử lý trong thời gian dài, mọi queue hữu hạn cuối cùng sẽ đầy; unbounded queue chỉ trì hoãn thời điểm biểu hiện quá tải.

Định luật Little (`L = λW`) có thể giúp liên hệ số lượng công việc trung bình trong hệ thống với throughput và thời gian ở trong hệ thống, nhưng không tự đưa ra một capacity an toàn khi tải biến động hoặc có burst. Hãy đo phân phối thời gian xử lý, p95/p99 latency, kích thước task, burst và giới hạn bộ nhớ.

Cần đo riêng:

- Queue wait time: từ lúc submit đến lúc worker bắt đầu.
- Execution time: từ lúc bắt đầu đến lúc kết thúc.
- Rejection rate: tỷ lệ task bị từ chối.
- Queue depth và tuổi của task chờ lâu nhất.
- Active worker, pool size, completed task count.
- Mức sử dụng CPU, heap/GC và tài nguyên downstream.

### 10.2. Queue dài không có nghĩa throughput cao

Nếu task chờ lâu, queue lớn chỉ khiến caller có cảm giác request đã được nhận. Người dùng vẫn nhận kết quả trễ và hệ thống giữ nhiều object hơn.

Với công việc tương tác, đôi khi từ chối sớm tốt hơn nhận một task rồi để nó chờ quá deadline. Với batch bền vững, có thể lưu task vào hệ thống queue/database rồi xử lý theo tốc độ cho phép.

## 11. Vòng đời worker và queue khi shutdown

Hàng đợi là nơi chứa task chưa bắt đầu, nên shutdown phải tính đến chúng.

- `shutdown()` ngừng nhận task mới và cho task đã nhận có cơ hội chạy hết.
- `shutdownNow()` nỗ lực interrupt worker đang chạy và trả về danh sách task chưa bắt đầu theo hợp đồng API.
- Task đã nằm trong queue có thể được trả về từ `shutdownNow()`; ứng dụng phải quyết định lưu lại, retry hoặc đánh dấu hủy.
- Task đang chạy cần hợp tác với interrupt; executor không cưỡng bức kết thúc mã Java tùy ý.

Ví dụ:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        persistForRetry(neverStarted);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    persistForRetry(neverStarted);
    Thread.currentThread().interrupt();
}
```

`persistForRetry` là logic ứng dụng minh họa; không được giả định mọi Runnable trả về đều có thể serialize hoặc chạy lại an toàn. Cần có định danh task, payload bền vững và idempotency nếu phải phục hồi.

Khi queue unbounded, số task chưa chạy trả về có thể rất lớn. Khi queue bounded, backlog có giới hạn nhưng rejection có thể đã xảy ra trước shutdown. Với SynchronousQueue, không có backlog task được lưu bên trong queue; task được giao trực tiếp cho worker hoặc bị từ chối.

## 12. Giám sát và vận hành ThreadPoolExecutor

`ThreadPoolExecutor` cung cấp một số chỉ số hữu ích:

```java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int queued = executor.getQueue().size();
long completed = executor.getCompletedTaskCount();
long taskCount = executor.getTaskCount();
```

Đây là các giá trị phục vụ quan sát và thường chỉ là ước lượng trong môi trường concurrent; không dùng một lần đọc metric để đưa ra quyết định đồng bộ chính xác về trạng thái task.

Một bộ cảnh báo thực tế có thể gồm:

- Queue depth vượt ngưỡng trong một khoảng thời gian.
- Rejection rate tăng.
- Thời gian chờ queue p95/p99 vượt SLA.
- Pool liên tục chạm maximum.
- Task đang chạy quá lâu hoặc không phản hồi cancellation.
- Heap/GC tăng song song với queue depth.
- Downstream connection pool cạn trong khi worker active cao.

Với queue unbounded, cảnh báo queue depth và queue age đặc biệt quan trọng vì không có một ngưỡng capacity tự động chặn việc nhận thêm task.

Với SynchronousQueue, `getQueue().size()` không thể dùng để quan sát backlog như queue thông thường; cần theo dõi số worker active, số thread được tạo, rejection và thời gian chờ handoff.

## 13. Ví dụ so sánh ba cấu hình

### 13.1. Bounded queue

```java
ThreadPoolExecutor bounded = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Phù hợp khi cần giới hạn backlog. Khi queue đầy, executor mở rộng đến tám worker rồi reject.

### 13.2. Unbounded queue

```java
ThreadPoolExecutor unbounded = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new LinkedBlockingQueue<>(),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Phù hợp khi upstream đã kiểm soát tải và chấp nhận chờ. Queue thường nhận task liên tục nên pool chủ yếu chạy bốn worker; `maximumPoolSize` thường không được sử dụng.

### 13.3. SynchronousQueue

```java
ThreadPoolExecutor directHandoff = new ThreadPoolExecutor(
        4, 16,
        60, TimeUnit.SECONDS,
        new SynchronousQueue<>(),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Phù hợp khi muốn direct handoff. Nếu không có worker chờ nhận task, executor mở worker đến 16; nếu đã hết khả năng, task bị reject. Cần đặt maximum dựa trên tài nguyên thực tế, vì task blocking có thể làm pool mở rộng nhanh.

Ba cấu hình đều hợp lệ, nhưng đại diện cho ba chính sách admission rất khác nhau. Chọn theo workload và mục tiêu vận hành, không sao chép nguyên các con số ví dụ.

## 14. ThreadPoolExecutor và virtual threads trong Java hiện đại

Virtual threads (Java 21+) thay đổi cách nghĩ về việc tạo thread cho từng task, nhưng không làm biến mất nhu cầu kiểm soát tài nguyên.

Một mô hình virtual thread-per-task:

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(this::callRemoteService);
}
```

Executor này tạo virtual thread mới cho mỗi task; nó không dùng một pool platform worker có bounded/unbounded/SynchronousQueue theo cùng cách của `ThreadPoolExecutor`.

Nếu có hàng nghìn tác vụ I/O-bound, virtual threads có thể đơn giản hóa code blocking. Nhưng vẫn phải giới hạn tài nguyên downstream như connection database, API quota, file descriptor và số request đồng thời. Có thể dùng `Semaphore` hoặc admission control để giới hạn tài nguyên cụ thể.

Không nên dùng số lượng virtual thread như thước đo số kết nối hoặc số truy vấn đồng thời an toàn. Queue của ThreadPoolExecutor và giới hạn tài nguyên của ứng dụng giải quyết những vấn đề liên quan nhưng khác nhau.

## 15. Những lỗi cấu hình thường gặp

| Cấu hình/ngộ nhận | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng unbounded queue rồi tăng maximumPoolSize | Pool thường không vượt core vì queue luôn nhận task | Dùng bounded queue hoặc SynchronousQueue nếu cần mở rộng |
| Nghĩ fixed thread pool có queue giới hạn | Backlog có thể tăng rất lớn | Tạo ThreadPoolExecutor với bounded queue |
| Đặt capacity quá lớn để không reject | Queue wait và memory usage tăng | Đặt giới hạn theo SLA, đo queue age |
| Đặt capacity quá nhỏ mà không xử lý rejection | Request lỗi đột ngột hoặc bị bỏ | Thiết kế rejection/backpressure |
| Dùng SynchronousQueue như queue capacity 1 | Không hiểu được direct handoff | Nhớ queue không lưu phần tử chờ |
| Dùng SynchronousQueue với maximum rất lớn | Có thể tạo quá nhiều platform thread | Đặt maximum và giới hạn downstream hợp lý |
| Dùng CallerRuns trên event-loop thread | Event loop bị block, tăng latency | Chọn policy phù hợp với loại producer |
| Dùng DiscardPolicy với submit() | Future có thể chờ mãi nếu task bị bỏ | Dùng AbortPolicy hoặc hoàn tất Future rõ ràng |
| Dùng DiscardOldest với priority queue | Có thể bỏ task ưu tiên cao ở head | Hiểu comparator và chính sách mất việc |
| Dùng queue depth làm metric duy nhất | Không thấy task đang chạy hoặc queue age | Theo dõi active, queue age, rejection và execution time |
| Nghĩ shutdownNow đảm bảo task dừng | Task bỏ qua interrupt vẫn chạy | Thiết kế cooperative cancellation và chờ termination |
| Không xử lý task trả về từ shutdownNow | Công việc chưa chạy có thể mất | Persist/retry/cancel theo hợp đồng nghiệp vụ |

## 16. Bài tập tự đánh giá

### Bài 1. Chọn queue và dự đoán worker

Một executor có `corePoolSize = 2`, `maximumPoolSize = 5`, queue là `ArrayBlockingQueue<>(3)`. Hai worker đang bận và queue trống. Ba task tiếp theo được gửi liên tục trong khi worker chưa hoàn tất. Chúng được xử lý thế nào?

**Đáp án:** Ba task vào queue. Queue chưa đầy nên executor không tạo worker vượt core trong ba lần gửi này.

### Bài 2. Queue đầy

Tiếp tục bài 1, gửi task thứ sáu khi hai worker vẫn bận và queue đã đầy. Điều gì xảy ra?

**Đáp án:** Executor thử tạo non-core worker thứ ba. Các task tiếp theo khi queue vẫn đầy có thể tạo worker thứ tư và thứ năm. Khi đã đạt maximum và queue vẫn đầy, task tiếp theo bị từ chối.

### Bài 3. Unbounded queue

Executor có core 3, maximum 12 và `new LinkedBlockingQueue<>()`. Vì sao pool thường chỉ chạy ba worker?

**Đáp án:** Sau khi đạt core, `offer()` vào unbounded queue tiếp tục thành công. Executor không đi tới bước tạo non-core worker; maximum 12 thường không có tác dụng trong tình huống bình thường.

### Bài 4. SynchronousQueue

Vì sao `SynchronousQueue` làm executor thử tạo worker mới sớm hơn so với unbounded queue?

**Đáp án:** SynchronousQueue không giữ task chờ. Nếu không có worker đang chờ nhận trực tiếp, `offer()` thất bại; ThreadPoolExecutor thử tạo worker đến maximum hoặc reject.

### Bài 5. Rejection policy

Một API HTTP dùng CallerRunsPolicy. Khi pool đầy, thread xử lý HTTP có thể phải làm gì? Điều gì có thể xảy ra?

**Đáp án:** Thread caller có thể tự chạy task thay vì trả ngay. Đây là backpressure nhưng có thể block request/event-loop thread, kéo dài latency hoặc gây deadlock nếu task phụ thuộc tài nguyên mà caller đang giữ.

### Bài 6. Future không hoàn tất

Một executor dùng `submit()` và `DiscardPolicy`. Task bị discard. Vì sao `Future.get()` có thể chờ vô hạn?

**Đáp án:** FutureTask đã được tạo nhưng không được chạy, cũng không được đánh dấu cancelled/failed. Không có thành phần nào hoàn tất Future nên get có thể chờ mãi. Cần policy thông báo rejection hoặc hoàn tất Future rõ ràng.

### Bài 7. Tải tăng kéo dài

Producer gửi 10.000 task/giây, worker chỉ hoàn tất 6.000 task/giây trong thời gian dài. Điều gì xảy ra với bounded và unbounded queue?

**Đáp án:** Unbounded queue tăng backlog và có nguy cơ cạn bộ nhớ/latency cao. Bounded queue cuối cùng đầy và tạo rejection/backpressure. Cần giảm tốc độ producer, tăng năng lực xử lý trong giới hạn tài nguyên hoặc chuyển tải sang hệ thống bền vững phù hợp.

## 17. Checklist lựa chọn queue

Trước khi đưa executor vào production:

1. Xác định task là CPU-bound, I/O-bound hay hỗn hợp.
2. Đo tốc độ task đến và thời gian xử lý, gồm p95/p99.
3. Quyết định backlog tối đa và queue wait SLA.
4. Chọn bounded queue nếu cần giới hạn task chờ rõ ràng.
5. Chỉ chọn unbounded queue khi upstream/load đã được kiểm soát và có cảnh báo backlog.
6. Chọn SynchronousQueue khi cần direct handoff và có giới hạn worker hợp lý.
7. Kiểm tra cách queue ảnh hưởng đến core/max pool size theo thuật toán execute().
8. Chọn rejection policy phù hợp với producer và mức độ quan trọng của task.
9. Kiểm thử saturation, rejection, shutdown race và task bị hủy.
10. Quan sát queue depth, queue age, active worker, rejection, memory và downstream.
11. Không giả định queue bounded đồng nghĩa task có deadline.
12. Khi dùng virtual threads, giới hạn tài nguyên downstream theo đúng tài nguyên cần bảo vệ.

## 18. Tài liệu tham khảo

- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): thuật toán nhận task, core/maximum pool size, queue và rejection handler.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng queue blocking và các thao tác offer/put.
- [Java SE 25 API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded FIFO queue dựa trên array và fairness option.
- [Java SE 25 API — `LinkedBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked queue có capacity tùy chọn và capacity mặc định.
- [Java SE 25 API — `SynchronousQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): queue không lưu phần tử và direct handoff.
- [Java SE 25 API — `RejectedExecutionHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): hợp đồng xử lý task bị từ chối.
- [Java SE 25 API — `Executors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): các executor factory và virtual thread-per-task executor.

**Ghi nhớ:** ThreadPoolExecutor ưu tiên **enqueue sau khi đạt core size**, rồi chỉ mở rộng worker vượt core khi queue không nhận task. Bounded queue tạo giới hạn backlog và điểm phát hiện quá tải; unbounded queue ưu tiên chờ và thường khiến maximumPoolSize không được dùng; SynchronousQueue chuyển giao trực tiếp và có thể làm pool mở rộng nhanh. Hãy chọn queue cùng rejection policy, giới hạn tài nguyên và giám sát dựa trên workload thực tế.
