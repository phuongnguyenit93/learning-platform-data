# Giới hạn hàng đợi hoặc số luồng khi chọn cấu hình Executor

## 1. Bài toán: giới hạn tài nguyên ở đâu?

Một dịch vụ Java nhận request và gửi các tác vụ nền vào `ExecutorService`. Nếu tốc độ nhận việc cao hơn tốc độ xử lý, tác vụ chờ sẽ tích tụ. Nếu tạo quá nhiều thread, chương trình phải trả chi phí stack, lập lịch, chuyển ngữ cảnh và tài nguyên hệ điều hành. Nếu đặt hàng đợi quá nhỏ hoặc giới hạn thread quá thấp, tác vụ bị từ chối sớm.

Vì vậy, khi cấu hình executor cần trả lời hai câu hỏi khác nhau:

- **Giới hạn số worker thread:** tối đa bao nhiêu tác vụ có thể được thực thi đồng thời trong pool?
- **Giới hạn số tác vụ chờ:** hệ thống cho phép bao nhiêu việc chưa được worker xử lý tích lũy trong hàng đợi?

Hai giới hạn này tương tác với nhau. Chọn queue lớn không tự làm tăng năng lực xử lý; nó thường kéo dài thời gian chờ và trì hoãn thời điểm pool tạo thêm worker. Chọn maximum pool size lớn cũng không bảo đảm pool sẽ dùng hết số thread đó nếu queue luôn nhận được tác vụ.

Trong Java hiện đại, `ThreadPoolExecutor` vẫn là API quan trọng để kiểm soát pool thread nền tảng. Bài này tập trung vào cách chọn `corePoolSize`, `maximumPoolSize`, loại queue, chính sách từ chối và vòng đời executor; cuối bài phân biệt mô hình pool này với virtual thread.

## 2. Những thành phần cấu hình chính của ThreadPoolExecutor

Constructor cơ bản:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue
)
```

Các tham số:

| Thành phần | Ý nghĩa |
|---|---|
| `corePoolSize` | Số worker cốt lõi mà pool cố duy trì theo chính sách hoạt động |
| `maximumPoolSize` | Giới hạn trên số worker thread |
| `keepAliveTime` | Thời gian worker vượt mức core có thể nhàn rỗi trước khi bị thu hồi |
| `unit` | Đơn vị của keep-alive time |
| `workQueue` | Nơi giữ tác vụ đã nhận nhưng chưa được worker thực thi |

Có constructor mở rộng cho phép cung cấp thêm `ThreadFactory` và `RejectedExecutionHandler`:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue,
    ThreadFactory threadFactory,
    RejectedExecutionHandler handler
)
```

Hai tham số bổ sung rất quan trọng trong ứng dụng thực tế:

- `ThreadFactory` kiểm soát cách tạo thread, ví dụ đặt tên, daemon status hoặc `UncaughtExceptionHandler`.
- `RejectedExecutionHandler` xác định cách xử lý khi executor không thể nhận thêm task.

Các giá trị phải hợp lệ: `corePoolSize >= 0`, `maximumPoolSize > 0` và `maximumPoolSize >= corePoolSize`; keep-alive không âm. Queue cũng phải là một đối tượng hợp lệ và không null.

## 3. Thuật toán nhận task: vì sao queue ảnh hưởng số worker?

Để chọn cấu hình đúng, cần hiểu trình tự `ThreadPoolExecutor.execute(task)`. Ở mức khái niệm, khi executor đang chạy:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, executor cố tạo worker mới để chạy task vừa nhận.
2. Nếu đã đạt core size, executor thử đưa task vào `workQueue`.
3. Nếu queue không nhận được task (thường do queue đã đầy hoặc là `SynchronousQueue` không có worker nhận ngay), executor thử tạo worker mới cho đến `maximumPoolSize`.
4. Nếu không thể đưa task vào queue và cũng không thể tạo worker vượt mức maximum, task bị từ chối qua `RejectedExecutionHandler`.

Khi task được queue nhận thành công, executor kiểm tra lại trạng thái chạy để xử lý tình huống shutdown xảy ra đồng thời. Vì vậy, thuật toán thực tế có thêm các bước kiểm tra trạng thái và đảm bảo có worker xử lý queue; sơ đồ sau mô tả đường đi chính khi executor đang hoạt động.

Executor cũng từ chối task khi đã shutdown, kể cả khi queue còn chỗ. Nếu queue nhận task đúng lúc shutdown xảy ra, bước kiểm tra lại trạng thái có thể gỡ task đó khỏi queue và chuyển sang rejection handler. Vì vậy, “queue còn capacity” không đồng nghĩa executor chắc chắn nhận task.

```mermaid
flowchart TD
    A["execute(task)"] --> B{"worker count < core?"}
    B -->|"Có"| C["Tạo worker chạy task"]
    B -->|"Không"| D{"Queue nhận task?"}
    D -->|"Có"| E["Task chờ trong queue"]
    D -->|"Không"| F{"worker count < max?"}
    F -->|"Có"| G["Tạo worker vượt core"]
    F -->|"Không"| H["RejectedExecutionHandler"]
```

Đây là điểm quyết định:

> Với queue có sức chứa, ThreadPoolExecutor thường ưu tiên **đưa task vào queue sau khi đã đạt core size**, rồi chỉ tăng số worker vượt core khi queue không nhận thêm.

Vì thế, một queue không giới hạn có thể khiến pool không bao giờ cần tăng từ core lên maximum trong điều kiện thông thường.

## 4. Bounded queue và unbounded queue tạo hành vi rất khác

### 4.1. Bounded queue: có giới hạn số task chờ

Ví dụ `ArrayBlockingQueue` có capacity cố định:

```java
BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(500);

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30,
        TimeUnit.SECONDS,
        queue
);
```

Với cấu hình trên:

- Pool ưu tiên tạo tối đa 8 worker cốt lõi.
- Khi đủ 8 worker, task mới được xếp vào queue tối đa 500 phần tử.
- Khi queue đầy, executor có thể tạo thêm worker từ 9 đến 16.
- Khi đủ 16 worker và queue vẫn đầy, task tiếp theo bị từ chối.

Bounded queue giúp đặt giới hạn cho **backlog**. Đây là một cách bảo vệ bộ nhớ và tạo tín hiệu quá tải rõ ràng.

### 4.2. Unbounded queue: backlog có thể tiếp tục tăng

`LinkedBlockingQueue` khi tạo không truyền capacity có sức chứa lý thuyết rất lớn (`Integer.MAX_VALUE`):

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<>();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        32,
        30,
        TimeUnit.SECONDS,
        queue
);
```

Mặc dù `maximumPoolSize` là 32, trong điều kiện bình thường pool thường chỉ tăng đến 8 worker. Khi 8 worker bận, task mới tiếp tục vào queue; queue không đầy nên pool không có lý do tăng worker vượt core.

Hệ quả:

- `maximumPoolSize = 32` không tạo ra 32 worker tự động.
- Task chờ có thể tích lũy rất lớn khi producer nhanh hơn consumer.
- Bộ nhớ có thể tăng dần và cuối cùng gây áp lực GC hoặc `OutOfMemoryError`.
- Độ trễ chờ có thể tăng rất cao dù số thread không đổi.

**Tên “unbounded” không có nghĩa bộ nhớ máy tính là vô hạn.** Nó chỉ có nghĩa queue không áp dụng một capacity hữu ích nhỏ để từ chối task sớm.

### 4.3. BlockingQueue không có nghĩa execute() sẽ chờ khi queue đầy

Mặc dù constructor nhận một `BlockingQueue<Runnable>`, `ThreadPoolExecutor.execute(task)` dùng thao tác đưa task vào queue theo cách **không chờ capacity được giải phóng**. Nếu queue bounded không nhận được task, executor thử tạo worker vượt core; nếu đã đạt maximum thì gọi rejection handler.

Do đó, bounded queue tự nó **giới hạn backlog**, nhưng không tự động làm thread submit chờ như lời gọi `put()`. Muốn tạo backpressure, phải chọn handler phù hợp (ví dụ `CallerRunsPolicy`), chặn/giới hạn ở tầng submit hoặc dùng cơ chế admission control riêng.

### 4.4. SynchronousQueue: không lưu task để chờ

`SynchronousQueue` không có vùng lưu trữ chứa phần tử. Một lần `offer` chỉ thành công khi có một worker đang sẵn sàng nhận trực tiếp hoặc có cơ chế trao đổi phù hợp.

```java
BlockingQueue<Runnable> queue = new SynchronousQueue<>();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        100,
        60,
        TimeUnit.SECONDS,
        queue
);
```

Mô hình này ưu tiên handoff trực tiếp:

- Không tích lũy backlog trong queue.
- Nếu chưa có worker nhận task, executor có thể tạo worker mới cho tới giới hạn maximum.
- Khi đã đạt maximum và không có worker nhận trực tiếp, task bị từ chối.
- Nếu maximum quá lớn, tải tăng đột biến có thể tạo rất nhiều platform thread.

`SynchronousQueue` phù hợp với một số mô hình chuyển giao trực tiếp và pool cần mở rộng nhanh, nhưng không phải cách mặc định để giải quyết mọi bài toán backlog.

## 5. So sánh các loại queue thường dùng

| Queue | Giới hạn chờ | Đặc điểm | Tình huống |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Bounded, cố định | Mảng vòng, capacity rõ ràng | Muốn giới hạn backlog và có mức bộ nhớ dễ dự tính |
| `LinkedBlockingQueue(capacity)` | Bounded nếu truyền capacity | Danh sách liên kết; mặc định gần như unbounded | Cần queue có capacity điều chỉnh được |
| `SynchronousQueue` | Không lưu phần tử | Handoff trực tiếp, capacity bằng 0 | Muốn task được giao trực tiếp cho worker hoặc mở rộng worker |
| `PriorityBlockingQueue` | Unbounded | Lấy theo priority, không giới hạn backlog | Cần thứ tự ưu tiên; phải tự kiểm soát lượng task |
| `LinkedTransferQueue` | Không có capacity cố định | Queue concurrent hỗ trợ transfer | Mô hình producer/consumer chuyên biệt, không thay thế trực tiếp cấu hình bounded pool |

Đừng chọn queue chỉ dựa trên tên. Cần xét cả **capacity, thứ tự, chi phí đồng bộ, fairness và semantics khi quá tải**.

Đối với `ThreadPoolExecutor` thông thường, queue phải triển khai `BlockingQueue<Runnable>`. Một queue ưu tiên cần phần tử có comparator phù hợp; `PriorityBlockingQueue` không tự giới hạn số task.

## 6. Ma trận hành vi của core, queue và maximum

Giả sử cấu hình `core = 4`, `max = 10`:

| Loại queue | Khi 4 worker đều bận | Khi tải tiếp tục tăng | Khi đạt giới hạn |
|---|---|---|---|
| `ArrayBlockingQueue(100)` | Xếp tối đa 100 task chờ | Queue đầy thì tạo worker 5 đến 10 | Queue đầy và đủ 10 worker: reject |
| `LinkedBlockingQueue()` | Xếp task vào queue | Queue thường không đầy trong điều kiện thực tế | Thường không tăng worker vượt 4; backlog tăng |
| `SynchronousQueue` | Không có chỗ lưu task | Tạo worker mới cho tới 10 nếu không có receiver | Đủ 10 worker và không handoff được: reject |

Sơ đồ theo thời gian với bounded queue:

```text
Tải tăng
   |
   v
worker: 1 -> 2 -> 3 -> 4       queue: 0
   |                           |
   | core đạt 4                |
   v                           v
worker: 4                      queue: 1 -> ... -> 100
   |                           |
   | queue đầy                 |
   v                           v
worker: 5 -> ... -> 10          queue vẫn đầy
   |
   | max đạt 10, queue đầy
   v
RejectedExecutionHandler
```

Vì vậy, nếu muốn pool có thể mở rộng tới maximum trong tải cao, queue phải có capacity hữu hạn hoặc dùng mô hình handoff phù hợp. Một unbounded queue thường làm cho maximum size mất nhiều ý nghĩa.

Với queue bounded có capacity `Q`, số task đang chạy cộng số task đang chờ thường bị chặn trên bởi khoảng `maximumPoolSize + Q` (không tính các task đã hoàn tất). Đây là giới hạn số task được giữ đồng thời trong pool theo cấu hình; nó không bao gồm các request/task vẫn đang nằm ở tầng gọi trước khi submit.

## 7. FixedThreadPool: tiện lợi nhưng queue mặc định không giới hạn

`Executors.newFixedThreadPool(n)` tạo pool có số worker cố định và dùng queue không giới hạn để giữ task chờ.

```java
ExecutorService executor = Executors.newFixedThreadPool(8);

for (int i = 0; i < 100_000; i++) {
    final int taskId = i;
    executor.submit(() -> process(taskId));
}
```

Pool không tạo thêm worker vượt quá 8, nhưng nếu producer gửi task nhanh hơn tốc độ xử lý, queue có thể phình to. Đây là một cấu hình đơn giản, phù hợp khi lượng task được kiểm soát hoặc backlog được giới hạn ở tầng khác; nó **không tự cung cấp backpressure**.

Nếu cần giới hạn số task chờ, hãy tạo `ThreadPoolExecutor` trực tiếp với bounded queue và chính sách từ chối rõ ràng.

## 8. SingleThreadExecutor: tuần tự hóa nhưng vẫn có thể backlog lớn

`Executors.newSingleThreadExecutor()` bảo đảm các task được thực thi tuần tự bởi một worker. Nó hữu ích khi cần một luồng xử lý sự kiện hoặc cập nhật trạng thái tuần tự.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.submit(() -> updateIndex());
executor.submit(() -> publishEvent());
executor.submit(() -> persistCheckpoint());
```

Tuy nhiên, executor này cũng dùng queue không giới hạn. Nếu task đến liên tục trong khi một task mất nhiều thời gian, các task sau sẽ chờ dài và queue tăng.

Một worker duy nhất giới hạn concurrency xuống 1; nó **không giới hạn số task được nhận**. Nếu cần giới hạn backlog, dùng `ThreadPoolExecutor(1, 1, ..., boundedQueue, ...)` với rejection policy phù hợp.

## 9. CachedThreadPool: handoff trực tiếp và khả năng tạo nhiều thread

`Executors.newCachedThreadPool()` sử dụng mô hình gần với:

- `corePoolSize = 0`
- `maximumPoolSize = Integer.MAX_VALUE`
- `SynchronousQueue`
- Keep-alive khoảng 60 giây

Vì không có queue lưu task chờ, khi không có worker nhận trực tiếp, pool có thể tạo worker mới. Thread nhàn rỗi được tái sử dụng và có thể bị thu hồi sau keep-alive.

Cấu hình này tiện trong một số workload ngắn, độc lập, nhưng **không phải một giới hạn tài nguyên an toàn** khi tải có thể tăng không kiểm soát. Số platform thread có thể tăng rất lớn, làm cạn tài nguyên hệ điều hành hoặc gây quá tải downstream.

Nếu cần giới hạn concurrency, hãy đặt maximum hữu hạn và định nghĩa queue/rejection phù hợp, thay vì mặc định chọn cached pool cho mọi tác vụ I/O.

## 10. Tác động của keepAliveTime và allowCoreThreadTimeOut

`keepAliveTime` xác định thời gian worker **vượt core** có thể ở trạng thái nhàn rỗi trước khi bị thu hồi. Mặc định, worker core thường được giữ lại ngay cả khi không có task.

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        12,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200)
);
```

Với cấu hình này:

- Bốn worker core được duy trì theo chính sách mặc định.
- Worker thứ 5 đến 12 có thể bị thu hồi sau 30 giây nhàn rỗi.
- Khi tải giảm, pool có thể trở về core size.

Có thể cho phép worker core cũng timeout:

```java
executor.allowCoreThreadTimeOut(true);
```

Khi bật, worker core có thể kết thúc sau keep-alive nếu nhàn rỗi; keep-alive phải lớn hơn 0. Khi có task mới, pool có thể tạo lại worker.

Keep-alive điều chỉnh **tài nguyên worker nhàn rỗi**, không giới hạn queue capacity và không quyết định số task được chấp nhận khi pool bận.

## 11. Backpressure và RejectedExecutionHandler

Khi queue đầy và pool đã đạt maximum, `ThreadPoolExecutor` gọi `RejectedExecutionHandler`. Chính sách mặc định là `AbortPolicy`, ném `RejectedExecutionException`.

Bốn handler tích hợp:

| Handler | Hành vi khi bị từ chối | Rủi ro/cân nhắc |
|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Rõ ràng, caller có thể trả lỗi hoặc retry có kiểm soát |
| `CallerRunsPolicy` | Nếu executor chưa shutdown, chạy task ngay trên thread gọi `execute` | Tạo backpressure tự nhiên nhưng làm chậm producer |
| `DiscardPolicy` | Bỏ task mới, không báo lỗi | Có thể mất việc âm thầm |
| `DiscardOldestPolicy` | Bỏ task ở đầu queue rồi thử submit task mới | Có thể mất task cũ; không phù hợp với mọi thứ tự ưu tiên |

### 11.1. AbortPolicy: từ chối rõ ràng

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::process);
} catch (RejectedExecutionException ex) {
    // Trả lỗi quá tải, ghi metric hoặc áp dụng retry có giới hạn.
}
```

Đây là lựa chọn tốt khi tầng gọi cần biết task không được nhận. Không nên retry ngay trong vòng lặp vô hạn vì có thể làm hệ thống quá tải hơn.

### 11.2. CallerRunsPolicy: làm chậm bên gửi

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Khi bão hòa, thread gọi `execute` tự chạy task (nếu executor chưa shutdown). Producer vì vậy bị chậm lại, giảm tốc độ gửi task mới.

Nhưng chính sách này cần cân nhắc:

- Nếu caller là thread xử lý request, request đó có thể bị kéo dài.
- Nếu caller là event loop hoặc thread giao diện, chạy tác vụ blocking trên caller có thể làm hỏng responsiveness.
- Nếu executor đã shutdown, `CallerRunsPolicy` không chạy task mà bỏ qua theo hành vi của handler.

Không dùng CallerRunsPolicy nếu thread submit có yêu cầu không được block hoặc phải giữ latency rất thấp.

### 11.3. Discard và DiscardOldest: chỉ dùng khi mất task là chấp nhận được

Các chính sách discard không phù hợp với task thanh toán, ghi dữ liệu, cập nhật trạng thái hay công việc bắt buộc hoàn tất nếu không có cơ chế bù/retry bên ngoài.

`DiscardOldestPolicy` đặc biệt cần thận trọng với queue có ưu tiên: phần tử đầu queue là phần tử được lấy trước theo comparator, nhưng đó không nhất thiết là task “cũ nhất” theo thời gian hoặc task ít quan trọng nhất.

**Quy tắc:** Chính sách từ chối là một phần hợp đồng nghiệp vụ. Phải xác định task nào có thể bỏ, caller cần biết gì và có cơ chế phục hồi nào.

## 12. Capacity của queue liên quan đến latency và bộ nhớ

Queue lớn không miễn phí. Nếu task mất trung bình `S` giây để xử lý và có `W` worker hoạt động ổn định, năng lực xử lý lý thuyết gần đúng là `W / S` task mỗi giây (giả định các task độc lập, worker bận liên tục và không bị giới hạn bởi downstream).

Nếu tốc độ đến `λ` cao hơn throughput xử lý trong thời gian dài, backlog tăng. Queue bounded sẽ dừng nhận thêm khi đạt capacity, giúp hệ thống phản ứng quá tải thay vì tích lũy vô hạn.

Có thể dùng định luật Little để liên hệ số task trong hệ thống, throughput và thời gian lưu lại:

```text
L = λ × W

L: số task trung bình trong hệ thống (đang chạy + đang chờ)
λ: throughput thực tế (task/giây)
W: thời gian trung bình task ở trong hệ thống (giây)
```

Nếu chỉ xét queue chờ, áp dụng cho thành phần queue với tốc độ đến/ra tương ứng. Công thức không cho phép chọn capacity chính xác nếu workload biến động, nhưng nhắc rằng queue tăng đồng nghĩa thời gian chờ hoặc backlog tăng khi throughput không đổi.

**Ví dụ ước lượng:** Nếu hệ thống xử lý ổn định 200 task/giây và chấp nhận tối đa khoảng 2 giây chờ, backlog mục tiêu thô khoảng 400 task. Cần kiểm chứng bằng đo latency thực tế, phân phối thời gian task, burst traffic và khả năng xử lý khi downstream chậm.

Đừng đặt queue bằng một con số rất lớn chỉ vì bộ nhớ còn trống. Một task chờ quá lâu có thể hết hạn nghiệp vụ trước khi được chạy.

## 13. Chọn số worker cho CPU-bound và I/O-bound

Không có một công thức duy nhất phù hợp cho mọi ứng dụng. Cần phân loại workload:

### 13.1. CPU-bound

Task chủ yếu tính toán, ít chờ I/O. Thêm nhiều thread hơn số CPU có thể làm tăng context switching mà không tăng throughput.

Một điểm khởi đầu thường được thử nghiệm là số worker gần số CPU khả dụng; đôi khi thêm một worker tùy workload. Đây chỉ là heuristic, không phải định luật.

```java
int processors = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        processors,
        processors,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(500)
);
```

### 13.2. I/O-bound

Task thường chờ database, HTTP, filesystem hoặc dịch vụ khác. Khi một worker chờ I/O, worker khác có thể sử dụng CPU. Pool có thể cần nhiều worker hơn số CPU, nhưng phải tôn trọng giới hạn kết nối, rate limit và năng lực downstream.

Một mô hình ước lượng truyền thống:

```text
N_threads ≈ N_cpu × (1 + W_wait / W_compute)

W_wait: thời gian chờ trung bình
W_compute: thời gian CPU trung bình
```

Công thức chỉ là điểm bắt đầu. Nếu tăng thread làm vượt giới hạn connection pool hoặc khiến dịch vụ phụ thuộc bị quá tải, throughput toàn hệ thống có thể giảm.

### 13.3. Tách pool theo loại công việc

Không nên để tác vụ CPU nặng, request I/O chậm và tác vụ ghi log dùng chung một pool nếu chúng có đặc tính thời gian và mức ưu tiên rất khác nhau. Tách executor theo workload giúp đặt giới hạn và đo lường riêng, nhưng cũng cần tránh tạo quá nhiều pool khiến tổng số thread vượt ngân sách hệ thống.

## 14. Ví dụ cấu hình bounded pool có thể vận hành

Một cấu hình minh họa cho tác vụ I/O có độ trễ tương đối ổn định:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        8,                         // core
        16,                        // maximum
        30,                        // keep alive
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        runnable -> {
            Thread thread = new Thread(runnable);
            thread.setName("io-worker-" + thread.threadId());
            return thread;
        },
        new ThreadPoolExecutor.AbortPolicy()
);
```

`Thread.threadId()` có từ Java 19. Nếu cần tương thích với các JDK cũ hơn, dùng một bộ đếm đặt tên thread riêng hoặc `Thread.getId()` (đã deprecated trong JDK hiện đại; không nên chọn cho code mới).

Ví dụ trên là một điểm khởi đầu, không phải cấu hình tối ưu chung. Các con số 8, 16 và 500 phải được xác định qua tải thực tế, độ trễ mục tiêu, memory budget và giới hạn downstream.

### 14.1. Đặt tên thread và giám sát

Trong môi trường thật, `ThreadFactory` nên đặt tên có ý nghĩa, thiết lập daemon status theo vòng đời ứng dụng và cấu hình xử lý lỗi không bắt được nếu phù hợp. Không nên dùng thread factory tùy tiện tạo thread daemon cho công việc bắt buộc hoàn tất trước khi ứng dụng thoát.

Các chỉ số hữu ích từ `ThreadPoolExecutor`:

```java
int poolSize = ioExecutor.getPoolSize();
int active = ioExecutor.getActiveCount();
int largest = ioExecutor.getLargestPoolSize();
long completed = ioExecutor.getCompletedTaskCount();
int queued = ioExecutor.getQueue().size();
int remaining = ioExecutor.getQueue().remainingCapacity();
```

Các số liệu này là **ước lượng trạng thái tại thời điểm đọc**, không phải snapshot atomic chung. Có thể theo dõi:

- Active workers / pool size.
- Queue depth và remaining capacity.
- Task completed và rejected.
- Thời gian chờ trong queue.
- Thời gian chạy task.
- Tỷ lệ timeout, lỗi và tải downstream.

Không dùng `getQueue()` để tự ý thêm/xóa task trong code nghiệp vụ. Đây là API quan sát/cấu hình nâng cao; thao tác trực tiếp có thể phá các giả định về trạng thái pool.

## 15. Shutdown: giới hạn tài nguyên phải đi cùng vòng đời

Một executor cần được đóng đúng cách để không giữ thread vô thời hạn.

```java
ioExecutor.shutdown();

try {
    if (!ioExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
        ioExecutor.shutdownNow();

        if (!ioExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException ex) {
    ioExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

- `shutdown()` ngừng nhận task mới nhưng cho task đã nhận tiếp tục hoàn tất.
- `shutdownNow()` cố gắng dừng task đang chạy bằng cách interrupt worker và trả về danh sách task đang chờ chưa được bắt đầu; không bảo đảm mọi task đang chạy dừng ngay.
- `awaitTermination` chờ executor kết thúc trong khoảng thời gian quy định.
- Task phải hợp tác với interrupt; code blocking nên xử lý `InterruptedException` đúng cách.

Không nên dùng `shutdownNow()` như một cách đảm bảo rollback công việc. Nếu task đang ghi dữ liệu hoặc gọi dịch vụ bên ngoài, cần thiết kế tính idempotent và cơ chế phục hồi riêng.

## 16. Prestart worker và kiểm soát lúc khởi động

Mặc định, worker thường được tạo khi task được gửi. Nếu muốn tạo trước worker core để giảm độ trễ khởi tạo ở request đầu tiên:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500)
);

executor.prestartAllCoreThreads();
```

`prestartAllCoreThreads()` tạo các worker core ngay cả khi queue chưa có task. Điều này có thể giúp giảm chi phí khởi động trong luồng request đầu tiên, nhưng cũng tiêu thụ tài nguyên sớm.

Chỉ dùng khi có lý do đo lường được; không phải pool nào cũng cần prestart.

## 17. ScheduledThreadPoolExecutor và các loại executor khác

Không phải mọi executor đều được cấu hình bằng `corePoolSize`/`maximumPoolSize`/bounded work queue theo cùng cách:

- `ScheduledThreadPoolExecutor` quản lý tác vụ theo thời điểm/thời hạn và dùng queue trì hoãn chuyên biệt; không nên thay queue nội bộ bằng queue tùy ý.
- `ForkJoinPool` dùng work-stealing và mô hình worker khác; các khái niệm queue task và parallelism có semantics riêng.
- `ThreadPoolExecutor` phù hợp khi cần kiểm soát rõ core/max, work queue và rejection policy.

Nếu bài toán là “chạy tác vụ sau một khoảng thời gian” hoặc “lặp định kỳ”, `ScheduledExecutorService` thường phù hợp hơn tự đưa task có timestamp vào một `PriorityQueue` rồi viết scheduler thủ công.

## 18. Virtual threads: không nhầm với giới hạn thread pool

Java 21 đưa virtual threads thành tính năng chính thức. `Executors.newVirtualThreadPerTaskExecutor()` tạo một virtual thread cho mỗi task được submit; đây **không phải** fixed-size pool có `corePoolSize` và `maximumPoolSize` để giới hạn concurrency.

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> response = executor.submit(() -> callRemoteService());
    System.out.println(response.get());
}
```

Virtual thread giúp xử lý nhiều tác vụ blocking với chi phí thấp hơn platform thread trong nhiều workload I/O. Nhưng điều đó không làm tài nguyên bên ngoài trở nên vô hạn:

- Database connection vẫn có giới hạn.
- Remote API vẫn có rate limit.
- File descriptor và bộ nhớ vẫn hữu hạn.
- Hệ thống vẫn cần giới hạn số tác vụ đang sử dụng tài nguyên quan trọng.

Nếu dùng virtual thread, hãy giới hạn **tài nguyên nghiệp vụ** bằng semaphore, connection pool, rate limiter hoặc bulkhead, thay vì cố biến virtual thread executor thành fixed thread pool.

Ví dụ giới hạn số request gọi một dịch vụ ngoài đồng thời:

```java
import java.util.concurrent.Semaphore;

Semaphore remotePermits = new Semaphore(100);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> {
        remotePermits.acquire();
        try {
            return callRemoteService();
        } finally {
            remotePermits.release();
        }
    });

    System.out.println(result.get());
}
```

Ví dụ giới hạn tối đa 100 task đang giữ permit để gọi remote service. Tuy nhiên, nếu ứng dụng submit vô hạn task, vẫn có thể tạo rất nhiều virtual thread chờ permit và tiêu tốn bộ nhớ. Muốn giới hạn cả **số task được nhận**, cần admission control ở tầng submit (ví dụ `tryAcquire` trước khi submit và nhả permit khi task hoàn tất hoặc submit thất bại), hoặc giới hạn tốc độ đầu vào.

## 19. Quy trình chọn cấu hình theo yêu cầu

Có thể đi theo thứ tự sau:

1. **Xác định workload:** CPU-bound, I/O-bound, blocking hay hỗn hợp.
2. **Đặt ngân sách worker:** xét CPU, số kết nối, downstream và giới hạn hệ điều hành.
3. **Đặt backlog tối đa:** tính từ latency mục tiêu và bộ nhớ dành cho task chờ.
4. **Chọn queue:** bounded queue nếu cần giới hạn backlog; handoff queue nếu muốn worker nhận trực tiếp; tránh unbounded queue khi producer không được kiểm soát.
5. **Định nghĩa saturation behavior:** reject, caller-runs hoặc discard có chủ đích; không để mất task âm thầm.
6. **Đo lường:** queue depth, active count, task latency, rejection và lỗi downstream.
7. **Kiểm thử quá tải:** tăng tốc độ submit vượt throughput, xác minh queue không vượt capacity, số worker không vượt max và rejection đúng chính sách.
8. **Kiểm thử shutdown:** bảo đảm task hoàn tất hoặc được hủy theo hợp đồng và interrupt được xử lý đúng.

### 19.1. Bảng quyết định nhanh

| Yêu cầu | Cấu hình/loại executor nên xem xét |
|---|---|
| Giới hạn chặt backlog và worker | `ThreadPoolExecutor` + bounded queue + rejection rõ ràng |
| CPU-bound, workload tương đối đồng đều | Pool có worker gần số CPU, queue bounded theo latency |
| I/O-bound có giới hạn kết nối | Pool có concurrency phù hợp downstream và queue bounded |
| FIFO tuần tự | Single worker với queue bounded nếu cần kiểm soát backlog |
| Handoff trực tiếp, không muốn queue chờ | `SynchronousQueue` và maximum hữu hạn |
| Nhiều I/O blocking với virtual thread | Virtual-thread-per-task + semaphore/rate limit/admission control |
| Task chạy theo lịch | `ScheduledExecutorService` |
| Tác vụ song song chia nhỏ, work-stealing | `ForkJoinPool` phù hợp workload |

## 20. Bài thực hành

**Bối cảnh:** Một dịch vụ nhận yêu cầu tạo báo cáo. Mỗi báo cáo thực hiện truy vấn dữ liệu và ghi file. Tải bình thường khoảng 20 task/giây, nhưng có thể burst lên 200 task/giây. Mục tiêu là tránh backlog vô hạn và phản hồi rõ khi quá tải.

### Bài A — Thay unbounded queue bằng bounded queue

1. Tạo `ThreadPoolExecutor` với core 4, max 8, keep-alive 30 giây và `LinkedBlockingQueue<>(100)`.
2. Gửi nhiều task blocking giả lập bằng `CountDownLatch`.
3. Quan sát số worker và queue depth khi gửi hơn 100 task.
4. Giải thích vì sao pool chỉ tạo worker vượt core sau khi queue không nhận thêm.

### Bài B — So sánh ba kiểu queue

Giữ nguyên core/max và thử lần lượt:

- `ArrayBlockingQueue<>(100)`.
- `LinkedBlockingQueue<>(100)`.
- `SynchronousQueue<>()`.

Ghi nhận số task chờ, số worker được tạo và số lần bị từ chối. Giải thích sự khác biệt giữa capacity 0, capacity hữu hạn và queue không giới hạn.

### Bài C — Chọn rejection policy

1. Dùng `AbortPolicy` và bắt `RejectedExecutionException` để trả trạng thái quá tải.
2. Dùng `CallerRunsPolicy`, đo thời gian thread submit bị kéo dài.
3. Dùng `DiscardPolicy` trong một thử nghiệm riêng, đếm task bị mất.
4. Đề xuất policy phù hợp cho báo cáo bắt buộc phải lưu.

### Bài D — Ước lượng worker và queue

Giả sử thời gian xử lý trung bình 200 ms, workload I/O-bound, latency chờ mục tiêu 2 giây. Hãy:

1. Ước lượng throughput với 8 worker nếu chúng luôn bận.
2. Ước lượng backlog ban đầu theo Little's Law.
3. Chọn capacity queue thử nghiệm.
4. Nêu metric cần đo để điều chỉnh.

Không xem kết quả tính toán thô là cấu hình sản xuất cuối cùng.

### Bài E — Virtual threads và giới hạn downstream

Tạo `newVirtualThreadPerTaskExecutor`, dùng `Semaphore` giới hạn 50 lời gọi đồng thời tới dịch vụ ngoài. Giải thích vì sao số virtual thread đang chờ vẫn có thể tăng lớn và cần admission control ở đâu.

**Tiêu chí hoàn thành:** giải thích đúng thuật toán admission của ThreadPoolExecutor, dự đoán được hành vi khi queue đầy, chọn bounded queue và rejection phù hợp, phân biệt giới hạn thread với giới hạn task, và biết virtual threads không tự tạo backpressure.

## 21. Ghi nhớ trọng tâm

- `corePoolSize` quyết định số worker cốt lõi; `maximumPoolSize` chỉ có tác dụng mở rộng khi queue không nhận thêm task.
- Với queue bounded, executor thường tạo worker tới core, sau đó xếp queue, rồi mới mở rộng worker tới maximum khi queue đầy.
- Với queue unbounded, backlog có thể tăng vô hạn về mặt cấu hình và pool thường không tăng vượt core; maximum có thể gần như không được sử dụng.
- `SynchronousQueue` không lưu task chờ; nó yêu cầu handoff trực tiếp và có thể khiến pool tạo thêm worker.
- Bounded queue giúp giới hạn bộ nhớ và độ trễ chờ, nhưng cần chọn capacity theo throughput, latency và kích thước task.
- Rejection policy là hợp đồng khi quá tải: `AbortPolicy` báo lỗi rõ, `CallerRunsPolicy` tạo backpressure nhưng có thể block caller, discard có nguy cơ mất việc.
- `keepAliveTime` quản lý worker nhàn rỗi; nó không giới hạn queue. `allowCoreThreadTimeOut` cho phép cả worker core bị thu hồi.
- `Executors.newFixedThreadPool` và `newSingleThreadExecutor` dùng queue không giới hạn; tiện lợi không đồng nghĩa có backpressure.
- Virtual-thread-per-task executor không phải fixed-size pool; hãy giới hạn tài nguyên downstream và admission rate.
- Đo queue depth, active worker, latency, rejection và shutdown behavior; cấu hình phải được kiểm thử dưới tải vượt năng lực.

### Tài liệu tham khảo chuẩn

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html)
- [Java SE API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE API — ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html)
- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html)
