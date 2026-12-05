# Chỉ số số luồng, số tác vụ hoạt động và hàng đợi

## 1. Vì sao cần quan sát ThreadPoolExecutor?

Một `ThreadPoolExecutor` có thể vẫn đang nhận request nhưng đã gần bão hòa: tất cả worker đều bận, queue tăng liên tục và task mới bắt đầu chờ lâu. Nếu chỉ nhìn số thread hoặc CPU, đội vận hành có thể không biết tác vụ đang bị nghẽn ở pool, ở database hay ở dịch vụ phụ thuộc.

`ThreadPoolExecutor` cung cấp các phương thức quan sát như:

- `getPoolSize()`: số worker hiện có trong pool.
- `getActiveCount()`: ước lượng số worker đang thực thi task.
- `getLargestPoolSize()`: số worker lớn nhất từng tồn tại đồng thời.
- `getTaskCount()`: ước lượng tổng số task đã được lập lịch thực thi.
- `getCompletedTaskCount()`: ước lượng tổng số task đã hoàn tất.
- `getQueue().size()`: số task đang chờ trong hàng đợi.

Các giá trị này hữu ích để giám sát và chẩn đoán, nhưng phần lớn là **ước lượng tại thời điểm đọc**, không phải một snapshot atomic của toàn bộ pool. Cần kết hợp nhiều chỉ số và metric do ứng dụng tự ghi để hiểu đúng trạng thái.

Bài này giải thích cách đọc số worker, task đang hoạt động, backlog và rejection; cách xây dựng metric; các cảnh báo phù hợp; và những sai lầm thường gặp khi diễn giải số liệu. Đây là API chuẩn có từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 2. Phân biệt worker, task đang chạy và task đang chờ

Trước khi đọc metric, cần phân biệt ba đại lượng:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Worker thread | Thread do pool quản lý | Pool có 8 worker |
| Active worker | Worker đang thực thi task tại thời điểm quan sát | 6 worker đang bận |
| Queued task | Task đã được nhận nhưng đang chờ worker lấy ra | 120 task đang chờ |

`corePoolSize` và `maximumPoolSize` giới hạn worker; `workQueue` giữ task chờ. Chúng không phải cùng một loại số liệu.

Ví dụ pool có 8 worker và queue chứa 120 task:

- Có thể cả 8 worker đang chạy task, 120 task khác đang chờ.
- Có thể chỉ 2 worker đang chạy và 6 worker đang idle, trong khi queue còn task nếu trạng thái đang thay đổi hoặc worker chưa lấy task.
- `getPoolSize()` không phải số task đã nhận.
- `getActiveCount()` không phải số task đang chờ.
- `getQueue().size()` không bao gồm task đang chạy.

Sơ đồ:

```text
Task đã được submit
        |
        v
  +-------------------+
  | ThreadPoolExecutor|
  +-------------------+
       |         |
       v         v
   Workers     Work queue
   8 threads   120 tasks
       |
       +-- active workers: 6 (ước lượng)
       +-- idle workers:   2 (ước lượng)
```

Nếu chỉ theo dõi một metric, rất dễ nhầm pool còn worker rảnh với pool có backlog, hoặc nhầm queue rỗng với hệ thống không có task đang chạy.

## 3. getPoolSize(): số worker hiện có

`getPoolSize()` trả về số worker thread hiện có trong pool. Giá trị này bao gồm worker đang bận và worker đang idle; nó không bằng `getActiveCount()`.

```java
int poolSize = executor.getPoolSize();
System.out.println("workers = " + poolSize);
```

Cần đọc cùng cấu hình:

- `corePoolSize` là ngưỡng worker cốt lõi.
- `maximumPoolSize` là giới hạn trên worker.
- `keepAliveTime` quyết định thời gian worker vượt core có thể idle trước khi bị thu hồi; nếu bật `allowCoreThreadTimeOut`, core worker cũng có thể bị thu hồi.
- Worker thường được tạo theo nhu cầu, trừ khi pool prestart core thread.

Ví dụ `core = 4`, `max = 12` không có nghĩa `getPoolSize()` luôn trả 4 hoặc 12. Giá trị có thể là 0 khi pool chưa tạo worker, tăng dần khi có task và giảm khi worker idle bị thu hồi.

**Không dùng getPoolSize() làm chỉ số concurrency thực tế.** Muốn biết mức sử dụng worker, xem thêm `getActiveCount()`.

## 4. getActiveCount(): ước lượng worker đang thực thi task

`getActiveCount()` trả về **ước lượng** số thread đang chủ động thực thi task. Nó hữu ích để theo dõi mức độ bận của pool:

```java
int active = executor.getActiveCount();
int poolSize = executor.getPoolSize();

System.out.println("active=" + active + ", pool=" + poolSize);
```

Một chỉ số tham khảo là tỷ lệ active:

```text
activeRatio = activeCount / poolSize
```

Chỉ tính khi `poolSize > 0`. Tỷ lệ gần 1 trong thời gian dài có thể cho thấy worker luôn bận; nhưng chưa đủ để kết luận pool thiếu worker. Task có thể đang chờ I/O, hoặc downstream đang chậm. Tăng worker khi database đã quá tải có thể làm tình trạng xấu hơn.

`getActiveCount()` không phải bộ đếm chính xác để điều khiển logic nghiệp vụ. Khi task bắt đầu/kết thúc đồng thời với lúc đọc, giá trị có thể thay đổi ngay; hãy xem nó như một gauge quan sát.

## 5. getLargestPoolSize(): đỉnh worker đã sử dụng

`getLargestPoolSize()` trả về số worker lớn nhất từng tồn tại đồng thời kể từ khi pool được tạo (hoặc từ lần reset thống kê nếu implementation cung cấp thao tác tương ứng; ThreadPoolExecutor chuẩn không có reset metric này).

```java
int current = executor.getPoolSize();
int peak = executor.getLargestPoolSize();

System.out.println("current workers = " + current);
System.out.println("peak workers = " + peak);
```

Ví dụ:

- `maximumPoolSize = 16`.
- Tải burst từng làm pool tăng tới 14 worker.
- Tải giảm, worker vượt core bị thu hồi và hiện chỉ còn 4.
- `getPoolSize()` có thể trả 4; `getLargestPoolSize()` vẫn cho biết đỉnh 14.

Metric này hữu ích để biết cấu hình maximum đã từng được sử dụng đến mức nào. Nếu peak luôn bằng core, có thể queue đủ lớn để pool chưa cần mở rộng; hoặc tải chưa từng vượt core. Không nên tự động tăng/giảm maximum chỉ dựa trên một con số peak mà thiếu latency, queue và rejection.

## 6. getTaskCount() và getCompletedTaskCount()

`getTaskCount()` trả về ước lượng tổng số task đã được lập lịch thực thi; `getCompletedTaskCount()` trả về ước lượng tổng số task đã hoàn tất thực thi.

```java
long scheduled = executor.getTaskCount();
long completed = executor.getCompletedTaskCount();

System.out.println("scheduled estimate = " + scheduled);
System.out.println("completed estimate = " + completed);
```

Hai số này có thể dùng để quan sát xu hướng:

- `getTaskCount()` tăng nhanh cho thấy pool nhận nhiều task.
- `getCompletedTaskCount()` tăng chậm hơn trong cùng khoảng thời gian có thể báo hiệu task xử lý chậm hoặc pool bị nghẽn.
- Hiệu số `taskCount - completedTaskCount` chỉ là **ước lượng số task chưa hoàn tất**, không phải số queue chính xác hay snapshot số task đang chạy.

Hiệu số có thể bao gồm cả task đang chạy và task đang chờ; nó còn chịu ảnh hưởng của cách executor đếm task được submit, bị hủy hoặc hoàn tất. Dùng `getQueue().size()` để quan sát backlog chờ, và `getActiveCount()` để quan sát worker bận.

Để đo throughput, nên lấy delta giữa hai lần đọc `completedTaskCount` cách nhau một khoảng thời gian:

```text
completedPerSecond ≈
    (completedCountNow - completedCountBefore) / elapsedSeconds
```

Đây là throughput hoàn tất task của pool trong khoảng đo, không phải throughput nghiệp vụ thành công. Task kết thúc bằng exception hoặc bị hủy cũng có thể được tính vào số task hoàn tất theo semantics executor; nếu cần số thành công, phải tự ghi metric kết quả.

## 7. Queue size và remaining capacity

`ThreadPoolExecutor` cung cấp queue qua `getQueue()`:

```java
int queued = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();

System.out.println("queued = " + queued);
System.out.println("remaining = " + remaining);
```

Hai giá trị này hữu ích với queue bounded như `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)`.

Với queue có capacity hữu hạn `Q`, có thể ước lượng mức sử dụng:

```text
queueUtilization = queued / (queued + remainingCapacity)
```

Ví dụ queue capacity 200, đang có 150 task và còn 50 chỗ:

```text
queueUtilization = 150 / (150 + 50) = 75%
```

Cần phân biệt:

- `size()` là số task đang chờ, không bao gồm task active.
- `remainingCapacity()` là sức chứa còn lại theo hợp đồng queue.
- Với `LinkedBlockingQueue` không truyền capacity, remaining capacity rất lớn theo cấu hình; tỷ lệ có thể không hữu ích cho vận hành.
- Với `SynchronousQueue`, size và remaining capacity thường đều bằng 0 vì queue không lưu phần tử; không tính tỷ lệ utilization bằng phép chia này.
- Các giá trị được đọc riêng rẽ nên có thể không cùng phản ánh một thời điểm chính xác nếu producer/consumer đang hoạt động.

Với queue unbounded, theo dõi queue depth tuyệt đối và tốc độ tăng backlog thường hữu ích hơn một tỷ lệ phần trăm capacity không có ý nghĩa.

## 8. Đọc các chỉ số cùng nhau

Một metric riêng lẻ thường không đủ. Hãy đọc các chỉ số theo tổ hợp:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Active gần pool size, queue tăng liên tục | Worker bận và tốc độ đến lớn hơn tốc độ xử lý |
| Active thấp, queue vẫn cao | Task có thể đang chờ worker được tạo, executor bị pause/shutdown, hoặc metric đang được đọc trong giai đoạn chuyển trạng thái |
| Pool size gần maximum, queue đầy | Pool bão hòa; cần xem rejection và thời gian chờ |
| Queue tăng nhưng completed/second ổn định | Tải vào có thể đang vượt throughput |
| Queue thấp, active thấp, latency cao | Nghẽn có thể nằm ở request trước submit, downstream hoặc phần khác của ứng dụng |
| Peak lớn nhưng current thấp | Pool từng mở rộng khi burst và đã thu hồi worker idle |
| Rejection tăng | Hệ thống đang vượt khả năng nhận task hoặc đã shutdown |

Sơ đồ chẩn đoán:

```mermaid
flowchart TD
    A["Quan sát pool metrics"] --> B{"Queue tăng liên tục?"}
    B -->|"Có"| C{"Active gần pool size?"}
    C -->|"Có"| D["Kiểm tra throughput, task duration và downstream"]
    C -->|"Không"| E["Kiểm tra lifecycle, worker creation và task blocking"]
    B -->|"Không"| F{"Rejection tăng?"}
    F -->|"Có"| G["Kiểm tra maximum, queue capacity và shutdown"]
    F -->|"Không"| H["Đối chiếu latency và tải ở các tầng khác"]
```

Đây là hướng điều tra, không phải quy tắc kết luận tự động. Cần đối chiếu metric theo cùng khoảng thời gian và theo từng executor riêng biệt.

## 9. Rejection count không có sẵn trong ThreadPoolExecutor

`ThreadPoolExecutor` không cung cấp một getter chuẩn như `getRejectedTaskCount()`. Nếu muốn đo số lần rejection, ứng dụng cần bọc `RejectedExecutionHandler` hoặc ghi nhận tại tầng gọi submit.

Ví dụ với `AbortPolicy`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

final AtomicLong rejectedCount = new AtomicLong();

RejectedExecutionHandler countingAbort = new RejectedExecutionHandler() {
    @Override
    public void rejectedExecution(
            Runnable task, ThreadPoolExecutor executor) {
        rejectedCount.incrementAndGet();
        throw new RejectedExecutionException(
                "Executor saturated or shut down");
    }
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        countingAbort
);
```

`rejectedCount` là bộ đếm số lần handler này được gọi. Với handler tự viết, cần phân biệt:

- **Rejection event:** executor gọi handler.
- **Task bị bỏ:** handler không chạy task và cũng không chuyển nó đi nơi khác.
- **Caller-runs:** handler chạy task ngay trên thread gọi; task không bị mất nhưng có thể làm chậm producer.
- **Task được retry:** tầng ứng dụng có thể gửi lại task, làm tổng số submission khác số công việc nghiệp vụ.

Nếu dùng `CallerRunsPolicy` hoặc handler discard, đừng đặt tên counter là “lost tasks” khi chưa đo đúng số task thực sự bị mất. Đặt tên theo semantics như `rejectionHandlerCalls` hoặc `callerRunsCount` để tránh hiểu nhầm.

## 10. Đo task duration bằng beforeExecute và afterExecute

`ThreadPoolExecutor` có các hook protected:

- `beforeExecute(Thread, Runnable)` chạy ngay trước khi worker gọi task.
- `afterExecute(Runnable, Throwable)` chạy sau khi task kết thúc.
- `terminated()` chạy khi executor đã kết thúc hoàn toàn.

Có thể subclass để đo thời gian thực thi:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

class MeasuredThreadPool extends ThreadPoolExecutor {
    private final ThreadLocal<Long> startedAt = new ThreadLocal<Long>();
    private final AtomicLong completedRuntimeNanos = new AtomicLong();
    private final AtomicLong measuredTasks = new AtomicLong();

    MeasuredThreadPool() {
        super(4, 8, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(100));
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        startedAt.set(System.nanoTime());
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        try {
            Long start = startedAt.get();
            if (start != null) {
                long elapsed = System.nanoTime() - start;
                completedRuntimeNanos.addAndGet(elapsed);
                measuredTasks.incrementAndGet();
            }
        } finally {
            startedAt.remove();
            super.afterExecute(task, failure);
        }
    }

    long getMeasuredTasks() {
        return measuredTasks.get();
    }

    long getCompletedRuntimeNanos() {
        return completedRuntimeNanos.get();
    }
}
```

Từ hai counter có thể tính runtime trung bình gần đúng:

```java
long count = pool.getMeasuredTasks();
long totalNanos = pool.getCompletedRuntimeNanos();

long averageNanos = count == 0 ? 0 : totalNanos / count;
```

Đây là ví dụ metric đơn giản. Trong hệ thống thật, nên ghi histogram để quan sát percentile như p50, p95, p99; average có thể che giấu một nhóm task rất chậm.

Hook chạy trên đường thực thi worker. Không thực hiện thao tác chậm như gọi HTTP, ghi log đồng bộ nặng hoặc truy vấn database trong `beforeExecute`/`afterExecute` vì chính instrumentation có thể làm giảm throughput.

## 11. Vì sao afterExecute có thể nhận failure = null dù task thất bại?

Một điểm dễ bỏ sót: `submit(task)` thường bọc task vào `FutureTask`. `FutureTask.run()` bắt exception và lưu vào Future; vì thế `afterExecute(r, t)` có thể nhận `t == null` dù computation thất bại.

Nếu muốn quan sát lỗi của task submit, có thể kiểm tra Future đã hoàn tất rồi lấy kết quả để phát hiện `ExecutionException`:

```java
@Override
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable actualFailure = failure;

    if (actualFailure == null
            && task instanceof java.util.concurrent.Future<?>) {
        java.util.concurrent.Future<?> future =
                (java.util.concurrent.Future<?>) task;

        if (future.isDone()) {
            try {
                future.get();
            } catch (java.util.concurrent.CancellationException ex) {
                // Ghi nhận cancellation riêng nếu cần.
            } catch (java.util.concurrent.ExecutionException ex) {
                actualFailure = ex.getCause();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (actualFailure != null) {
        System.err.println("Task failed: " + actualFailure);
    }
}
```

Vì `isDone()` được kiểm tra trước, `get()` không phải chờ task hoàn tất trong trường hợp này. Tuy nhiên, hook vẫn cần xử lý cancellation và interruption; không được nuốt tín hiệu interrupt.

Trong ứng dụng sản xuất, nên chuyển lỗi vào hệ thống metric/log có cấu trúc và tránh ghi thông tin nhạy cảm. Không nên giả định `Throwable failure` luôn chứa exception của mọi task được submit.

## 12. Đo thời gian chờ trong queue khác thời gian thực thi

`beforeExecute` bắt đầu khi worker sắp chạy task, vì vậy thời gian đo từ `beforeExecute` đến `afterExecute` là **execution duration**. Nó không bao gồm thời gian task đã nằm trong queue.

Hai chỉ số cần tách:

| Chỉ số | Định nghĩa | Điều nó phản ánh |
|---|---|---|
| Queue wait time | Từ lúc submit/accept đến lúc worker bắt đầu chạy | Mức backlog và độ trễ chờ worker |
| Execution time | Từ lúc worker bắt đầu chạy đến khi task kết thúc | Thời gian xử lý task |
| End-to-end latency | Từ lúc request bắt đầu đến khi kết quả trả về | Trải nghiệm tổng thể của caller |

Muốn đo queue wait, cần gắn timestamp khi submit và đọc timestamp khi task bắt đầu. Có thể dùng wrapper task hoặc instrumentation tại tầng submit. Nếu bọc task, phải bảo toàn semantics của `Future`, cancellation, identity, exception và rejection; đừng làm mất khả năng hủy hoặc quản lý task chỉ để ghi metric.

Dùng `System.nanoTime()` để đo khoảng thời gian, không dùng đồng hồ lịch `currentTimeMillis()` cho phép đo elapsed time cần ổn định.

## 13. Queue depth không phải tổng số công việc chưa hoàn tất

`getQueue().size()` chỉ đếm task đang chờ trong queue. Task đang chạy không nằm trong queue.

Ví dụ:

```text
Pool:
  8 worker
  6 active tasks
  2 idle workers
  queue size = 120

Tổng công việc được pool giữ có thể xấp xỉ:
  active + queued = 6 + 120 = 126
```

Không nên dùng riêng queue size để kết luận tổng số công việc. Ngược lại, hiệu số `getTaskCount() - getCompletedTaskCount()` chỉ là ước lượng và có thể bao gồm cả active lẫn queued; nó không thay thế queue depth.

Với bounded queue capacity `Q`, tỷ lệ sử dụng:

```text
queue utilization = queue size / Q
```

chỉ có ý nghĩa khi queue thực sự có capacity hữu hạn và các giá trị được đọc đủ gần nhau. Với `SynchronousQueue`, queue không lưu task nên queue size luôn bằng 0; metric này không phản ánh số task đang chờ ở tầng submit.

## 14. Chỉ số nào nên đưa vào dashboard?

Một dashboard tối thiểu cho mỗi executor nên có các nhóm sau:

| Nhóm | Metric | Loại |
|---|---|---|
| Worker | pool size, active count, largest pool size | Gauge |
| Queue | queue depth, remaining capacity, utilization nếu bounded | Gauge |
| Throughput | completed task delta mỗi giây | Rate/counter |
| Task latency | queue wait p50/p95/p99, execution p50/p95/p99 | Histogram |
| Quá tải | rejection handler calls, caller-runs, discard nếu có | Counter |
| Lỗi | task failures, cancellations, timeouts | Counter |
| Lifecycle | shutdown, terminating, terminated | State/gauge |

Nên gắn nhãn theo tên executor có cardinality hữu hạn như `reportExecutor`, `ioExecutor`, `cpuExecutor`. Tránh dùng request ID, user ID hoặc task ID làm metric label vì có thể tạo cardinality quá lớn.

Các metric của pool cần được đối chiếu với:

- CPU utilization và load.
- GC pause và heap usage.
- Connection pool của database.
- HTTP client connection pool.
- Latency và error rate của downstream.
- Request rate ở đầu vào.

Nếu active cao và queue tăng, nhưng database connection pool cũng cạn và query latency tăng, nguyên nhân có thể nằm ở database; tăng thread pool có thể chỉ làm thêm request chờ connection.

## 15. Cảnh báo theo xu hướng, không chỉ theo ngưỡng tức thời

Một số quy tắc cảnh báo có thể dùng làm điểm khởi đầu:

- Queue depth tăng liên tục trong vài phút.
- Queue utilization của bounded queue vượt ngưỡng cao trong thời gian đủ dài.
- Active count gần pool size và execution latency tăng.
- Rejection rate lớn hơn 0 trong khi dịch vụ kỳ vọng không từ chối.
- Queue wait p95 vượt SLA.
- Completed throughput giảm trong khi incoming request rate không giảm.
- Pool size thường xuyên chạm maximum.

Không đặt cảnh báo chỉ vì `activeCount == poolSize` tại một thời điểm ngắn; pool có thể bận hoàn toàn trong burst bình thường. Hãy dùng cửa sổ thời gian, tỷ lệ và xu hướng để giảm cảnh báo giả.

Ví dụ metric:

```text
queue_utilization > 0.85 for 2 minutes
AND active_ratio > 0.90
AND queue_wait_p95 > target
```

Đây chỉ là điều kiện minh họa. Ngưỡng thật phải dựa trên SLO, đặc điểm workload và năng lực downstream.

## 16. Instrumentation bằng ThreadPoolExecutor: một mẫu cấu hình

Có thể tạo executor có tên và rejection counter riêng:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class ReportPoolFactory {
    private final AtomicInteger threadNumber = new AtomicInteger();
    private final AtomicLong rejected = new AtomicLong();

    public ThreadPoolExecutor create() {
        ThreadFactory namedFactory = new ThreadFactory() {
            @Override
            public Thread newThread(Runnable task) {
                return new Thread(
                        task,
                        "report-worker-" + threadNumber.incrementAndGet());
            }
        };

        RejectedExecutionHandler countingAbort =
                new RejectedExecutionHandler() {
                    @Override
                    public void rejectedExecution(
                            Runnable task, ThreadPoolExecutor pool) {
                        rejected.incrementAndGet();
                        throw new RejectedExecutionException(
                                "Report pool overloaded");
                    }
                };

        return new ThreadPoolExecutor(
                4,
                8,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(200),
                namedFactory,
                countingAbort
        );
    }

    public long getRejectedCount() {
        return rejected.get();
    }
}
```

Một hàm lấy snapshot để export metric:

```java
final class PoolSnapshot {
    final int poolSize;
    final int activeCount;
    final int largestPoolSize;
    final int queueSize;
    final int remainingCapacity;
    final long taskCount;
    final long completedTaskCount;
    final long rejectedCount;

    PoolSnapshot(ThreadPoolExecutor pool, long rejected) {
        this.poolSize = pool.getPoolSize();
        this.activeCount = pool.getActiveCount();
        this.largestPoolSize = pool.getLargestPoolSize();
        this.queueSize = pool.getQueue().size();
        this.remainingCapacity = pool.getQueue().remainingCapacity();
        this.taskCount = pool.getTaskCount();
        this.completedTaskCount = pool.getCompletedTaskCount();
        this.rejectedCount = rejected;
    }
}
```

Snapshot này thuận tiện để log/debug, nhưng các field được đọc lần lượt nên **không phải trạng thái đồng nhất tại cùng một thời điểm**. Dashboard nên export từng metric độc lập và hiểu chúng là giá trị quan sát gần thời điểm lấy mẫu.

## 17. Các trạng thái lifecycle cần theo dõi

Ngoài worker và queue, cần biết executor còn nhận task hay không:

```java
boolean shutdown = executor.isShutdown();
boolean terminating = executor.isTerminating();
boolean terminated = executor.isTerminated();
```

- `isShutdown()` trả true sau khi `shutdown()` hoặc `shutdownNow()` đã được gọi.
- `isTerminating()` cho biết executor đã shutdown nhưng chưa hoàn tất termination.
- `isTerminated()` trả true khi mọi task đã hoàn tất sau shutdown.

Nếu queue còn task nhưng `isShutdown()` là true, task mới sẽ bị từ chối. Nếu hệ thống có metric queue depth cao trong lúc executor đang shutdown, cần kiểm tra quy trình drain task và thời hạn shutdown.

Không dùng `getPoolSize() == 0` để kết luận executor đã shutdown; một executor chưa từng nhận task cũng có thể có pool size bằng 0 nhưng vẫn nhận task mới.

## 18. Pitfalls khi dùng getQueue() và các getter

`getQueue()` được cung cấp chủ yếu để quan sát và gỡ lỗi. Tránh dùng queue nội bộ như API quản lý nghiệp vụ:

- Không tự thêm task vào queue để “bỏ qua” `execute`; việc đó có thể phá quy tắc tạo worker và kiểm tra trạng thái.
- Không xóa task tùy tiện nếu không phối hợp với lifecycle/Future.
- Không dùng queue size làm điều kiện check-then-act để quyết định chắc chắn còn chỗ; queue có thể thay đổi ngay sau khi đọc.
- Không giả định snapshot gồm pool size, active count và queue size là atomic.
- Không gọi getter trong vòng lặp quá dày tới mức metric collection tự tạo overhead đáng kể.

Nếu cần giới hạn số task được nhận, hãy cấu hình bounded queue và rejection policy; nếu cần hủy task, dùng Future/cancellation hoặc API quản lý task được thiết kế rõ.

## 19. Bài thực hành

**Bối cảnh:** Một dịch vụ tạo báo cáo dùng pool có core 4, maximum 8 và queue capacity 100. Cần xây dashboard để biết khi nào pool bão hòa.

### Bài A — Đọc worker và queue

1. Tạo `ThreadPoolExecutor` với cấu hình trên.
2. Dùng `CountDownLatch` giữ task đang chạy.
3. Gửi lần lượt 4, 20 rồi 120 task.
4. Quan sát `getPoolSize`, `getActiveCount`, `getLargestPoolSize` và `getQueue().size()`.
5. Giải thích vì sao pool size và active count không phải cùng một số.

### Bài B — Tính throughput và backlog

1. Lấy `getCompletedTaskCount()` ở hai thời điểm cách nhau 10 giây.
2. Tính delta/10 để ước lượng completed task mỗi giây.
3. So sánh với tốc độ submit và queue depth.
4. Giải thích vì sao completed count không đồng nghĩa số task thành công nghiệp vụ.

### Bài C — Đếm rejection

1. Dùng custom `RejectedExecutionHandler` đếm lần bị gọi.
2. Bão hòa queue và maximum worker.
3. Xác minh counter tăng.
4. Thử `CallerRunsPolicy` và giải thích vì sao handler invocation không đồng nghĩa task bị mất.

### Bài D — Đo execution duration

Subclass `ThreadPoolExecutor`, ghi timestamp trong `beforeExecute` và tính elapsed trong `afterExecute`. Xuất tổng duration và số task đo được. Nêu giới hạn của average và đề xuất histogram percentile.

### Bài E — Phân biệt queue wait và execution time

Thiết kế wrapper task ghi `submittedAt` lúc submit và `startedAt` lúc worker chạy. Tính queue wait và execution time. Giải thích vì sao `beforeExecute` đơn lẻ không thể biết chính xác thời điểm task được submit nếu không có instrumentation bổ sung.

**Tiêu chí hoàn thành:** phân biệt đúng worker/active/queued, biết metric nào là estimate, tính throughput bằng delta, đo rejection bằng handler riêng, và không sử dụng snapshot metric như trạng thái atomic.

## 20. Ghi nhớ trọng tâm

- `getPoolSize()` là số worker hiện có; bao gồm worker idle và worker active.
- `getActiveCount()` là ước lượng số worker đang thực thi task, không phải queue depth.
- `getLargestPoolSize()` cho biết đỉnh worker từng sử dụng; không phải số worker hiện tại.
- `getTaskCount()` và `getCompletedTaskCount()` là các ước lượng tổng task; hiệu số chỉ gần đúng số task chưa hoàn tất.
- `getQueue().size()` chỉ đếm task chờ; không bao gồm task đang chạy. `remainingCapacity()` hữu ích với bounded queue.
- ThreadPoolExecutor không có rejection counter chuẩn; muốn đo cần custom handler hoặc instrumentation ở tầng submit.
- `beforeExecute`/`afterExecute` giúp đo execution time; queue wait cần timestamp từ lúc submit.
- Task submit được bọc trong FutureTask nên `afterExecute` có thể nhận `Throwable == null` dù task thất bại; cần kiểm tra Future đã hoàn tất nếu muốn phát hiện lỗi.
- Getter trả về giá trị quan sát trong lúc pool có thể thay đổi; đừng coi nhiều getter liên tiếp là một snapshot atomic.
- Theo dõi queue depth, active workers, throughput, latency, rejection và downstream cùng nhau; cảnh báo theo xu hướng và SLO.
- Dùng `getQueue()` để quan sát, không tự thêm/xóa task để điều khiển nghiệp vụ.

### Tài liệu tham khảo chuẩn

- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html)
- [Java SE API — ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
