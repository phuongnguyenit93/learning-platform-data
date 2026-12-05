# ThreadPoolExecutor và quan hệ giữa core size, max size và queue

## Vì sao cần hiểu cách ThreadPoolExecutor nhận và xếp hàng task?

`ThreadPoolExecutor` là một cơ chế phổ biến để tái sử dụng worker thread và điều phối các tác vụ bất đồng bộ trong Java. Cấu hình của nó có ba yếu tố liên quan chặt chẽ: số worker lõi (`corePoolSize`), số worker tối đa (`maximumPoolSize`) và hàng đợi chờ (`BlockingQueue`). Chỉ thay đổi một trong ba giá trị có thể làm hành vi nhận task thay đổi đáng kể.

Một cấu hình có queue không giới hạn có thể khiến pool chỉ chạy quanh `corePoolSize`, dù `maximumPoolSize` được đặt rất lớn. Một queue có giới hạn có thể khiến pool tạo thêm worker khi queue đầy, cho đến `maximumPoolSize`; sau đó task mới bị từ chối. `SynchronousQueue` không lưu task chờ nên pool có thể mở rộng worker nhanh hơn, nhưng cũng có thể tạo quá nhiều thread nếu giới hạn không hợp lý.

Hiểu chính sách này giúp kiểm soát CPU, thread stack, heap được giữ bởi task trong queue, thời gian chờ và áp lực lên các dependency như database hoặc HTTP service. Trong quản lý tài nguyên runtime, thread pool phải được thiết kế cùng queue capacity, rejection policy, timeout và shutdown lifecycle.

## 1. Các thành phần chính của ThreadPoolExecutor

`ThreadPoolExecutor` triển khai `ExecutorService`. Caller gửi `Runnable` bằng `execute()` hoặc gửi `Runnable`/`Callable` bằng `submit()`. Executor sử dụng worker thread để chạy task và một `BlockingQueue` để lưu task đang chờ.

| Thành phần | Ý nghĩa | Tác động vận hành |
|---|---|---|
| `corePoolSize` | Số worker lõi mà pool cố gắng duy trì | Xác định mức worker cơ bản khi có tải |
| `maximumPoolSize` | Số worker tối đa được phép tồn tại | Giới hạn mở rộng khi queue không nhận thêm task |
| `workQueue` | Hàng đợi task chưa được worker lấy | Quyết định task được xếp hàng hay pool phải tạo worker mới |
| `keepAliveTime` | Thời gian worker nhàn rỗi vượt mức core được giữ lại | Thu hẹp pool sau burst |
| `allowCoreThreadTimeOut` | Cho phép worker lõi timeout khi nhàn rỗi | Có thể giảm thread khi tải thấp; cần cấu hình keep-alive dương |
| `ThreadFactory` | Tạo worker thread | Đặt tên, daemon, priority và xử lý uncaught exception theo chính sách |
| `RejectedExecutionHandler` | Xử lý task khi executor không thể nhận | Tạo backpressure, báo lỗi hoặc loại bỏ task theo semantics |

`corePoolSize` không có nghĩa là tất cả worker lõi luôn được tạo ngay khi khởi tạo executor. Mặc định, worker thường được tạo lười khi có task đến. Có thể gọi `prestartCoreThread()` hoặc `prestartAllCoreThreads()` để khởi động trước.

### 1.1. Ví dụ khởi tạo pool có giới hạn

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final ThreadFactory delegate = java.util.concurrent.Executors.defaultThreadFactory();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = delegate.newThread(task);
        thread.setName("report-worker-" + sequence.getAndIncrement());
        return thread;
    }
}

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                              // corePoolSize
        8,                              // maximumPoolSize
        30, TimeUnit.SECONDS,           // keepAliveTime
        new ArrayBlockingQueue<>(200),  // queue có capacity hữu hạn
        new NamedThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());
```

Pool này bắt đầu với tối đa bốn worker lõi khi có tải. Khi cả bốn worker bận và queue còn chỗ, task mới được đưa vào queue. Khi queue đầy, pool mới thử tạo worker vượt mức core, tối đa tám worker. Nếu tám worker đều bận và queue vẫn đầy, task mới bị từ chối bằng `RejectedExecutionException`.

Đoạn code minh họa chính sách; số 4, 8 và 200 phải được chọn từ CPU budget, memory budget, thời gian xử lý và mục tiêu latency của dịch vụ.

## 2. Quy tắc nhận task: core, queue rồi mới max

Điểm quan trọng nhất của `ThreadPoolExecutor` là thứ tự quyết định khi `execute(task)` được gọi. Có thể mô tả ở mức khái niệm như sau:

```mermaid
flowchart TD
    A[execute task] --> B{Worker count < core?}
    B -->|Có| C[Thử tạo worker mới chạy task]
    C --> Z[Đã nhận hoặc reject]
    B -->|Không| D{Executor còn RUNNING và queue nhận task?}
    D -->|Có| E[Đưa task vào queue]
    E --> F{Kiểm tra lại trạng thái executor}
    F -->|Đã shutdown| G[Thử gỡ task và reject]
    F -->|Vẫn RUNNING| H{Worker count = 0?}
    H -->|Có| I[Tạo worker để lấy task trong queue]
    H -->|Không| J[Task chờ worker]
    D -->|Không| K{Worker count < max?}
    K -->|Có| L[Thử tạo worker vượt mức core]
    K -->|Không| M[RejectedExecutionHandler]
    L --> Z
```

Thứ tự thực tế có các bước kiểm tra trạng thái và xử lý race condition; sơ đồ trên nhấn mạnh chính sách admission:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, executor thử tạo worker mới để chạy task.
2. Nếu đã đạt core, executor thử đưa task vào queue.
3. Nếu queue không nhận được task, executor thử tạo worker mới cho đến `maximumPoolSize`.
4. Nếu không thể thêm worker, executor gọi `RejectedExecutionHandler`.

Sau khi task được enqueue, implementation kiểm tra lại trạng thái executor để xử lý trường hợp shutdown xảy ra đồng thời. Vì vậy, không nên tự viết lại logic này bằng cách chỉ kiểm tra `getActiveCount()` hoặc `getQueue().size()` rồi quyết định submit; các giá trị đó có thể thay đổi ngay sau khi đọc.

## 3. Quan hệ giữa corePoolSize và maximumPoolSize

### 3.1. Core nhỏ, max lớn

Ví dụ `corePoolSize = 4`, `maximumPoolSize = 12`:

- Khi số worker dưới 4, task đến có thể tạo worker mới.
- Khi đã có 4 worker, task mới được ưu tiên đưa vào queue.
- Chỉ khi queue không nhận thêm, pool mới mở rộng worker từ 4 lên tối đa 12.
- Khi worker vượt core nhàn rỗi lâu hơn `keepAliveTime`, worker đó có thể kết thúc.

Cấu hình này phù hợp khi muốn có mức worker cơ bản thấp hơn và cho phép burst tăng worker khi queue đầy. Nhưng nếu queue quá lớn hoặc không giới hạn, pool có thể hiếm khi đạt đến `maximumPoolSize`.

### 3.2. Core bằng max

Ví dụ `corePoolSize = 8`, `maximumPoolSize = 8` tạo pool có kích thước worker cố định khi tải đủ lớn. Sau khi có đủ worker, task mới được xếp hàng; khi queue đầy, task bị reject.

Đây là lựa chọn dễ dự đoán cho workload ổn định, nhưng queue vẫn phải có giới hạn. Một fixed-size pool với unbounded queue có thể giữ task vô hạn và làm latency/heap tăng khi producer nhanh hơn consumer.

### 3.3. Core bằng zero hoặc max rất lớn

`corePoolSize = 0` có thể dùng trong một số cấu hình handoff/idle worker, nhưng cần hiểu rõ queue và keep-alive. `maximumPoolSize` rất lớn không có nghĩa hệ thống có đủ CPU, RAM hoặc native thread để chạy số worker đó.

Nếu cho phép pool tạo hàng trăm hoặc hàng nghìn platform thread, chi phí stack, scheduler, context switching và object/task được giữ có thể vượt khả năng của process hoặc container. Luôn đặt một max thực tế và có queue/rejection policy rõ.

## 4. Queue quyết định khi nào pool mở rộng

### 4.1. ArrayBlockingQueue

`ArrayBlockingQueue` có capacity cố định và lưu phần tử trong một mảng. Đây là lựa chọn dễ kiểm soát số task chờ:

```java
new ArrayBlockingQueue<Runnable>(500)
```

Khi queue đầy, `offer()` trả về false; `ThreadPoolExecutor` có thể thử tạo worker vượt mức core. Nếu đã đạt max, task bị reject. Queue có capacity theo số phần tử, không theo byte; nếu mỗi task giữ payload rất lớn, 500 task vẫn có thể giữ quá nhiều heap.

### 4.2. LinkedBlockingQueue

`LinkedBlockingQueue` có thể được tạo với capacity giới hạn:

```java
new LinkedBlockingQueue<Runnable>(500)
```

Nếu không truyền capacity, queue mặc định có giới hạn rất lớn (`Integer.MAX_VALUE`), thường được xem như unbounded trong vận hành. Với queue unbounded, sau khi pool đạt core, task thường tiếp tục được enqueue; `maximumPoolSize` gần như không có tác dụng mở rộng trong điều kiện bình thường.

Queue linked có chi phí node và allocation riêng; queue capacity lớn có thể làm heap giữ nhiều task object, lambda capture, request context và payload.

### 4.3. SynchronousQueue

`SynchronousQueue` không lưu phần tử để chờ. Mỗi lần `put`/`offer` cần có một consumer nhận trực tiếp hoặc cơ chế handoff phù hợp:

```java
new java.util.concurrent.SynchronousQueue<Runnable>()
```

Với `ThreadPoolExecutor`, khi worker hiện tại đều bận và queue không thể handoff, pool có thể tạo worker mới đến `maximumPoolSize`; nếu không tạo được thì reject. Cấu hình này phù hợp với mô hình chuyển giao trực tiếp khi muốn tránh queue backlog, nhưng cần max thread hữu hạn và admission control để tránh tạo thread quá nhanh.

### 4.4. PriorityBlockingQueue

`PriorityBlockingQueue` lấy task theo thứ tự ưu tiên thay vì FIFO. Queue chuẩn này không có capacity cố định; nếu dùng nó với `ThreadPoolExecutor`, task thường được enqueue thay vì làm pool mở rộng vượt core. Nó cũng có nguy cơ starvation nếu task ưu tiên thấp liên tục bị task ưu tiên cao vượt lên.

Nếu cần priority queue có giới hạn, phải chọn/triển khai cơ chế phù hợp và xử lý ordering, fairness, rejection một cách rõ ràng. Không giả định `PriorityBlockingQueue` là bounded chỉ vì executor có `maximumPoolSize`.

### 4.5. So sánh hành vi queue

| Queue | Có lưu task chờ? | Bounded mặc định? | Tác động tới pool |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Có | Có | Khi đầy, pool có thể tăng worker vượt core đến max |
| `LinkedBlockingQueue(capacity)` | Có | Có nếu truyền capacity | Khi đầy, pool có thể tăng worker đến max |
| `LinkedBlockingQueue()` | Có | Không thực tế (`Integer.MAX_VALUE`) | Pool thường dừng ở core; backlog có thể tăng lớn |
| `SynchronousQueue` | Không | Handoff trực tiếp | Pool có xu hướng tăng worker khi không có worker nhận ngay |
| `PriorityBlockingQueue` | Có, theo priority | Không | Pool thường enqueue sau core; cần kiểm soát starvation riêng |

## 5. Hiểu hành vi qua các tình huống cụ thể

Giả sử pool có core 4, max 8 và queue capacity 100:

| Tình huống | Worker | Queue | Hành vi với task mới |
|---|---:|---:|---|
| Chưa có tải | 0–3 | Còn chỗ | Tạo worker đến core trước |
| 4 worker đang bận | 4 | 0 | Enqueue task |
| 4 worker bận, queue có 99 task | 4 | 99 | Enqueue task thứ 100 |
| 4 worker bận, queue đã đầy | 4 | 100 | Thử tạo worker thứ 5 |
| 8 worker đều bận, queue đầy | 8 | 100 | Reject task mới |
| 8 worker, một số worker vượt core nhàn rỗi quá keep-alive | Giảm dần về core | Có thể còn task chờ | Worker vượt core có thể kết thúc khi idle |

Lưu ý: queue đầy không đồng nghĩa worker đã đạt max. Đây chính là lúc pool thử mở rộng từ core lên max. Nếu worker mới được tạo, task vừa submit có thể được giao cho worker đó thay vì nằm trong queue.

## 6. Vì sao queue không giới hạn nguy hiểm?

Unbounded queue có vẻ giúp tránh `RejectedExecutionException`, nhưng nó chuyển quá tải thành backlog. Khi arrival rate lớn hơn tốc độ xử lý, số task chờ tăng liên tục.

Hậu quả:

- Queue giữ `Runnable`, `Callable`, lambda capture, payload và request context.
- Heap tăng và GC phải xử lý thêm object.
- Queue wait tăng, khiến request hết deadline trước khi bắt đầu chạy.
- Task cũ có thể tiếp tục chạy dù kết quả không còn hữu ích.
- Khi worker chậm vì dependency, backlog làm hệ thống phục hồi lâu sau burst.
- `maximumPoolSize` không giúp nếu queue unbounded luôn nhận task.

Ví dụ: service chỉ xử lý được 200 task/giây nhưng producer gửi 350 task/giây trong 10 phút. Queue tăng khoảng 90.000 task nếu không có backpressure hoặc reject. Nếu mỗi task giữ trung bình 20 KiB dữ liệu và context, riêng payload/task object có thể giữ gần 1,8 GiB, chưa tính object graph được capture.

Queue cần có capacity phù hợp với memory budget và thời gian chờ tối đa. Với payload lớn, cân nhắc queue chỉ lưu ID/metadata và lưu dữ liệu ở storage bên ngoài có giới hạn.

## 7. Chọn core, max và queue theo workload

### 7.1. CPU-bound workload

Với tác vụ chủ yếu tính toán và ít chờ I/O, số worker hữu ích thường gần số CPU thực sự được cấp cho container/process. Có thể bắt đầu bằng:

```java
int cpu = Runtime.getRuntime().availableProcessors();
int core = Math.max(1, cpu);
int max = core;
```

`availableProcessors()` phản ánh số processor JVM nhận diện; mức độ nhận diện container CPU quota phụ thuộc JDK, OS và cấu hình. Hãy kiểm tra CPU limit thực tế và đo CPU throttling. Đặt worker lớn hơn nhiều so với CPU khả dụng thường làm tăng context switching và contention thay vì tăng throughput.

### 7.2. I/O-bound workload

Tác vụ I/O-bound dành nhiều thời gian chờ database, network hoặc file. Có thể cần nhiều worker hơn số CPU để tận dụng khoảng thời gian chờ, nhưng số worker vẫn phải nằm trong giới hạn của connection pool, remote service, memory và thread stack.

Một heuristic thường dùng để ước lượng ban đầu là:

\[
N \approx C \times U \times \left(1+\frac{W}{S}\right)
\]

Trong đó:

- `C`: số CPU khả dụng.
- `U`: mức CPU utilization mục tiêu (0 đến 1).
- `W`: thời gian chờ trung bình của một task.
- `S`: thời gian CPU service/compute trung bình của một task.

Đây chỉ là điểm bắt đầu để thử nghiệm. Với I/O bất đồng bộ hoặc workload có phân phối thời gian đuôi dài, công thức đơn giản có thể không phù hợp. Đo queue wait, task duration, active worker và downstream latency để điều chỉnh.

### 7.3. Chọn queue capacity theo thời gian chờ

Queue capacity không nên chọn chỉ vì “RAM còn nhiều”. Hãy bắt đầu từ:

- Thời gian chờ tối đa mà caller còn chấp nhận.
- Throughput xử lý ổn định của pool.
- Burst mà hệ thống cần hấp thụ.
- Số byte trung bình và percentile cao mà mỗi queued task giữ.
- Deadline còn lại của task khi nó được lấy khỏi queue.

Nếu pool hoàn tất khoảng 100 task/giây và queue wait mục tiêu không quá 2 giây, queue cỡ vài trăm task có thể là điểm bắt đầu để kiểm thử; con số cuối phải dựa trên arrival burst, service-time distribution và memory/task. Queue lớn hơn không làm tăng capacity của hệ thống; nó chỉ cho phép chờ lâu hơn.

### 7.4. Phối hợp với các giới hạn khác

Pool không tồn tại độc lập. Một worker có thể giữ connection lease, buffer và request object. Vì vậy, concurrency phải thỏa các giới hạn:

\[
N_{safe}=\min(N_{CPU},N_{memory},N_{connections},N_{threads},N_{downstream})
\]

Các giá trị phải được quy đổi về mức concurrency tương ứng. Ví dụ, nếu pool có 32 worker nhưng database pool chỉ có 12 connection và mỗi task giữ connection trong toàn bộ thời gian chạy, hơn 12 task có thể phải chờ connection. Nếu có thể hoàn thành CPU preparation trước khi mượn connection và trả connection ngay sau query, thời gian giữ lease sẽ giảm.

## 8. Rejection policy và backpressure

Khi pool đã đạt max và queue đầy, executor gọi `RejectedExecutionHandler`. Chính sách này là một phần của hợp đồng nhận task, không nên để mặc định một cách vô thức.

### 8.1. AbortPolicy

`AbortPolicy` ném `RejectedExecutionException`:

```java
new ThreadPoolExecutor.AbortPolicy()
```

Đây là lựa chọn rõ ràng khi caller có thể xử lý overload, trả HTTP 429/503, retry có backoff hoặc ghi nhận lỗi. Caller phải quyết định task có thể retry an toàn không và tránh retry ngay lập tức tạo thêm tải.

### 8.2. CallerRunsPolicy

`CallerRunsPolicy` chạy task trên chính thread gọi `execute()` nếu executor chưa shutdown. Điều này làm chậm producer và có thể tạo backpressure tự nhiên.

Tuy nhiên, nếu caller là HTTP request thread, event loop hoặc thread xử lý callback quan trọng, chạy task CPU nặng ngay tại đó có thể làm tăng latency hoặc chặn toàn bộ event loop. Khi executor đã shutdown, policy này không chạy task và task có thể bị bỏ qua. Cần kiểm tra semantics trước khi dùng.

### 8.3. DiscardPolicy

`DiscardPolicy` bỏ task bị reject mà không ném exception. Chỉ phù hợp với tác vụ có thể mất một cách có chủ đích, ví dụ metric phụ hoặc cập nhật best-effort. Không dùng cho thanh toán, ghi dữ liệu hoặc công việc cần đảm bảo thực thi nếu không có cơ chế durable/retry khác.

### 8.4. DiscardOldestPolicy

`DiscardOldestPolicy` loại task ở đầu queue rồi thử submit task mới. Cách này có thể phù hợp với một số workload chỉ cần trạng thái mới nhất, nhưng task cũ bị loại có thể chưa được thông báo cho caller. Nó cũng không phù hợp với FIFO nghiệp vụ, task không thể mất hoặc queue ưu tiên.

### 8.5. Chính sách tùy chỉnh

Có thể viết handler riêng để:

- Tăng rejection metric và log có sampling.
- Chuyển task sang durable queue có giới hạn.
- Từ chối theo tenant quota hoặc deadline.
- Trả lỗi có thể retry cho caller.
- Đưa task vào một hàng đợi overload riêng nếu có capacity.

Không nên chặn vô hạn bên trong rejection handler để đợi queue có chỗ. Handler thường chạy trên thread submit; nếu nó block lâu, producer/request thread cũng bị giữ và có thể làm cạn một pool khác.

## 9. Ví dụ cấu hình bounded pool cho service

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class ReportWorkerService implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    ReportWorkerService(int core, int max, int queueCapacity) {
        this.executor = new ThreadPoolExecutor(
                core,
                max,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                new NamedThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());
    }

    void submit(Runnable task) {
        try {
            executor.execute(task);
        } catch (RejectedExecutionException rejected) {
            // Caller quyết định trả overload, retry có backoff hoặc lưu durable.
            throw rejected;
        }
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor chưa dừng hoàn toàn");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`NamedThreadFactory` là factory được định nghĩa ở ví dụ đầu bài. Service sở hữu executor và đóng nó trong `close()`. Caller của `submit()` phải xử lý rejection theo semantics nghiệp vụ. Trong ứng dụng thực tế, cần ghi metric, truyền deadline/cancellation, xử lý task đang giữ resource và bảo đảm shutdown theo thứ tự dependency.

## 10. Keep-alive và vòng đời worker

### 10.1. KeepAliveTime

`keepAliveTime` là thời gian worker vượt mức core có thể ở trạng thái idle trước khi kết thúc. Mặc định, worker core không timeout; worker vượt core có thể được thu hẹp khi tải giảm.

```java
executor.setKeepAliveTime(45, TimeUnit.SECONDS);
executor.allowCoreThreadTimeOut(true);
```

`allowCoreThreadTimeOut(true)` cho phép cả worker core timeout khi idle; cần keep-alive time lớn hơn zero. Điều này giảm thread khi tải thấp nhưng có thể tăng chi phí tạo worker khi tải quay lại. Với latency nhạy cảm, có thể giữ core worker hoặc prestart để tránh cold-start.

### 10.2. Prestart core workers

```java
executor.prestartAllCoreThreads();
```

Prestart hữu ích khi muốn worker sẵn sàng trước khi traffic đến. Nó làm tăng tài nguyên thread ngay từ đầu, vì vậy cần tính vào startup memory và container PID budget.

### 10.3. ThreadFactory và tên thread

Tên thread có prefix theo service/pool giúp thread dump và profiler dễ đọc. ThreadFactory cũng là nơi có thể đặt daemon/priority/uncaught exception handler nếu phù hợp. Không nên hạ priority hoặc đặt daemon chỉ để che lỗi lifecycle; executor owner vẫn phải shutdown rõ ràng.

## 11. Shutdown đúng cách

Executor là tài nguyên sống theo vòng đời component/service. Không tạo một pool mới cho mỗi request rồi bỏ quên pool cũ; cũng không để request tự shutdown pool dùng chung.

Các API chính:

- `shutdown()`: ngừng nhận task mới, tiếp tục xử lý task đã được nhận.
- `shutdownNow()`: cố gắng dừng task đang chạy bằng interrupt và trả về danh sách task đang chờ chưa bắt đầu; không bảo đảm dừng cưỡng bức task đang chạy.
- `awaitTermination(timeout, unit)`: chờ executor kết thúc trong thời hạn.

Task cần hợp tác với interrupt:

```java
void process(RunnableContext context) {
    while (!context.isComplete()) {
        if (Thread.currentThread().isInterrupted()) {
            cleanupTaskResources();
            return;
        }
        processNextChunk();
    }
}
```

Đoạn code minh họa kiểm tra interrupt ở ranh giới chunk. Nếu task block trong I/O, cần timeout hoặc API có thể bị interrupt/close phù hợp. Không nuốt `InterruptedException`; thường cần khôi phục interrupt flag hoặc kết thúc theo hợp đồng task.

Một trình tự shutdown thường là:

1. Ngừng nhận request/task mới ở tầng service.
2. Gọi `shutdown()` cho executor.
3. Chờ task đang chạy và queue được drain trong thời hạn.
4. Nếu hết hạn, gọi `shutdownNow()` và yêu cầu task dừng hợp tác.
5. Xử lý task chưa chạy được trả về từ `shutdownNow()` theo chính sách retry/durable queue.
6. Chỉ đóng dependency mà worker cần dùng sau khi worker đã kết thúc hoặc đã bị hủy theo chính sách.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Queue không giới hạn | Backlog, heap retention và latency tăng | Dùng bounded queue và rejection policy |
| Max rất lớn | Tạo quá nhiều platform thread | Sizing theo CPU, memory và downstream budget |
| Nghĩ max được dùng trước queue | Cấu hình không mở rộng như mong đợi | Hiểu thứ tự core → queue → max |
| Dùng `LinkedBlockingQueue()` mặc định | Queue gần như unbounded; max ít tác dụng | Truyền capacity rõ ràng |
| Queue capacity quá lớn | Task hết deadline khi còn chờ, giữ payload lâu | Chọn theo wait budget và bytes/task |
| CallerRuns trên event loop | Chặn event loop bằng task nặng | Chọn reject/defer hoặc pool phù hợp |
| Discard task quan trọng | Mất công việc không được báo | Abort hoặc durable queue/retry |
| Tạo executor theo request | Thread leak và chi phí tạo/hủy liên tục | Pool theo service/component lifecycle |
| Shutdown pool dùng chung từ request | Request khác bị reject | Chỉ owner cấp cao shutdown |
| Task giữ connection khi nằm trong queue | Connection pool cạn | Chỉ acquire dependency gần thời điểm sử dụng |
| Task lồng nhau rồi chờ Future trên cùng pool | Thread starvation/deadlock | Tránh blocking nested submit hoặc tách execution model |
| Nuốt interrupt | Shutdown kéo dài hoặc không kết thúc | Kiểm tra interrupt và cleanup hợp tác |
| ThreadLocal không được clear | Giữ request context/classloader trên worker lâu dài | Clear context trong `finally` sau mỗi task |

## 13. Đo lường và tinh chỉnh pool

`ThreadPoolExecutor` cung cấp một số getter hữu ích:

- `getPoolSize()`: số worker hiện tại.
- `getActiveCount()`: ước lượng số worker đang thực thi task.
- `getLargestPoolSize()`: số worker lớn nhất từng đạt.
- `getTaskCount()` và `getCompletedTaskCount()`: số task ước lượng đã nhận/hoàn tất.
- `getQueue().size()` và `remainingCapacity()`: queue depth và capacity còn lại.

Các getter này chủ yếu phục vụ quan sát và có thể thay đổi đồng thời; không dùng chúng làm điều kiện đồng bộ hoặc admission control thay cho API executor.

Metric nên bổ sung ở lớp ứng dụng:

| Metric | Ý nghĩa |
|---|---|
| Queue wait time | Thời gian từ submit đến lúc worker bắt đầu task |
| Task execution time | Thời gian worker thực thi task |
| Rejection count | Số task không được nhận |
| Queue depth và oldest task age | Mức backlog và tuổi task chờ lâu nhất |
| Active/max worker | Mức sử dụng worker và tần suất chạm max |
| Completed/failed/cancelled | Kết quả xử lý task |
| Per-tenant in-flight | Mức concurrency theo tenant nếu có phân vùng |
| CPU usage/throttling | Pool có vượt CPU budget hoặc bị quota throttle không |
| Connection acquisition wait | Worker có chờ database/HTTP pool không |

### 13.1. Cách tinh chỉnh theo dữ liệu

1. Bắt đầu với core/max và queue capacity bảo thủ.
2. Chạy tải đại diện ở nhiều mức arrival rate.
3. Theo dõi queue wait, task duration, active worker, rejection và p95/p99.
4. Nếu worker ít hoạt động nhưng queue tăng, tìm bottleneck như lock, dependency hoặc pool khác.
5. Nếu worker thường xuyên chạm max và queue đầy, xác định CPU/downstream còn capacity không trước khi tăng max.
6. Nếu queue wait vượt deadline, giảm queue hoặc tăng capacity thật; không chỉ tăng queue size.
7. Nếu CPU throttling cao, tăng worker thường làm tình hình xấu hơn; giảm concurrency hoặc điều chỉnh CPU budget.
8. Nếu memory tăng theo queue depth, giảm queue capacity hoặc giảm bytes/task.
9. Kiểm tra shutdown, cancellation và rejection path trước khi đưa cấu hình vào production.

## 14. Nested task và starvation trong thread pool

Một lỗi khó phát hiện xảy ra khi task đang chiếm worker gửi task con vào chính pool rồi chờ `Future.get()`. Nếu tất cả worker đều làm việc này, task con nằm trong queue nhưng không còn worker rảnh để chạy.

Ví dụ khái niệm với fixed pool hai worker:

```java
ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(2);

Callable<Integer> parent = () -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get(); // Có thể starvation nếu cả hai worker đều chạy parent.
};

Future<Integer> first = pool.submit(parent);
Future<Integer> second = pool.submit(parent);
int firstResult = first.get();
int secondResult = second.get();
```

Nếu hai parent chiếm cả hai worker và mỗi parent chờ child, cả hai child không thể bắt đầu. Hai lệnh `get()` ở caller cũng không giải phóng worker đang bị parent chiếm. Đây là thread-starvation deadlock. Cách xử lý là tránh blocking nested submission trên cùng pool, dùng composition bất đồng bộ, tách pool theo loại công việc hoặc thiết kế fork/join phù hợp.

Không tăng `maximumPoolSize` một cách tùy tiện để che starvation. Nếu queue unbounded, pool vẫn không mở rộng vượt core theo hành vi thông thường; và nếu queue bounded, mở rộng worker cũng không bảo đảm giải quyết được dependency cycle.

## 15. Thread pool và virtual threads

Platform thread pool giới hạn số worker OS thread và phù hợp với workload CPU-bound hoặc tác vụ blocking có concurrency hữu hạn. Virtual thread cho phép tạo nhiều task thread nhẹ hơn trong các workload I/O-bound, nhưng không thay thế admission control.

Một executor tạo virtual thread cho mỗi task có thể cho phép số task đồng thời rất lớn. Nếu mỗi task giữ connection, direct buffer, request payload hoặc gọi một downstream có giới hạn, hệ thống vẫn có thể cạn các tài nguyên đó. Cần dùng semaphore, bounded queue, rate limit hoặc bulkhead để giới hạn concurrency tới dependency.

Không dùng pool platform thread cố định chỉ để “pool virtual thread”; thông thường virtual thread được tạo theo task và JVM quản lý scheduling lên carrier thread. Hãy chọn execution model theo workload và giới hạn tài nguyên mà task giữ.

## 16. Checklist cấu hình ThreadPoolExecutor

Trước khi đưa pool vào production, hãy kiểm tra:

1. Workload là CPU-bound, I/O-bound hay hỗn hợp?
2. `corePoolSize` có phù hợp CPU quota và latency mục tiêu không?
3. `maximumPoolSize` có giới hạn thread stack, native memory và downstream concurrency không?
4. Queue là loại nào, bounded hay unbounded, capacity bao nhiêu?
5. Queue có giữ payload lớn hoặc request context lâu không?
6. Có hiểu thứ tự core → queue → max và hành vi khi queue đầy không?
7. Rejection policy có phù hợp semantics task và có backpressure không?
8. `keepAliveTime` và `allowCoreThreadTimeOut` có phù hợp burst/cold-start không?
9. ThreadFactory có đặt tên dễ quan sát và cấu hình phù hợp không?
10. Pool được tạo một lần theo component lifecycle và shutdown đúng owner không?
11. Task có timeout, cancellation và xử lý interrupt không?
12. Task có thể submit nested rồi chờ trên cùng pool không?
13. ThreadLocal/MDC/context có được clear sau mỗi task không?
14. Có metric queue wait, execution time, active worker, rejection và oldest task age không?
15. Đã load test với burst, downstream chậm, queue đầy và shutdown chưa?

## Kết luận

`ThreadPoolExecutor` quyết định nhận task theo thứ tự: tạo worker đến `corePoolSize`, sau đó ưu tiên enqueue, khi queue không nhận được mới mở rộng worker đến `maximumPoolSize`, cuối cùng gọi rejection handler. Vì vậy, queue là thành phần quyết định thời điểm pool tăng worker; queue unbounded thường khiến max size không phát huy tác dụng và có thể giữ backlog không giới hạn.

Hãy chọn queue bounded, core/max theo CPU và loại workload, keep-alive theo burst, rejection policy có backpressure và shutdown theo lifecycle của owner. Theo dõi queue wait, task duration, rejection, CPU, memory và downstream pool để điều chỉnh. Cấu hình tốt phải giới hạn được cả số worker lẫn lượng công việc đang chờ, đồng thời giữ task trong phạm vi deadline và ngân sách tài nguyên của runtime.
