# Đo độ lớn hàng đợi và thời gian chờ

Trong chương **Hiệu năng** của module **DATA_PROCESSING**, một pipeline thường thực hiện nhiều bước: đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Java Collections và Stream API giúp diễn đạt các phép biến đổi; `ExecutorService`, công cụ batch hoặc hệ thống streaming/phân tán cho phép nhiều công việc chạy đồng thời. Khi tốc độ đưa dữ liệu vào cao hơn tốc độ xử lý, công việc bắt đầu **xếp hàng**. Dù CPU chưa đạt 100%, người dùng vẫn có thể gặp độ trễ lớn hoặc timeout vì tác vụ phải chờ đến lượt.

Để điều chỉnh hiệu năng, không chỉ đo tổng thời gian chạy một tác vụ. Ta cần biết **bao nhiêu công việc đang chờ**, **chờ bao lâu**, **đang được thực thi bao nhiêu**, **hoàn tất với tốc độ nào** và **có bao nhiêu việc bị từ chối hoặc thất bại**. Những số đo này giúp chọn kích thước thread pool, kích thước batch, giới hạn truy cập DB/API và cơ chế điều tiết tải (*backpressure*) phù hợp.

Sau bài này, bạn có thể:

- Phân biệt `queue depth`, `queue wait`, thời gian thực thi và độ trễ từ đầu đến cuối.
- Đo các chỉ số cơ bản của `ThreadPoolExecutor` và thời gian chờ của từng tác vụ bằng `System.nanoTime()`.
- Đánh giá average, p95/p99, độ lớn queue theo thời gian, throughput và rejection.
- Giải thích mối quan hệ giữa thông lượng, thời gian chờ và số công việc đang xếp hàng bằng Little's Law.
- Dùng bounded queue, backpressure và giới hạn đồng thời để bảo vệ pipeline.
- Thiết kế phép đo đáng tin cậy cho batch, streaming và các worker phân tán mà vẫn kiểm chứng tính đúng của dữ liệu.

## 1. Hàng đợi hình thành ở đâu?

Giả sử pipeline nhận các giao dịch để chuẩn hóa rồi làm giàu thông tin khách hàng từ một API. Có thể tồn tại **nhiều hàng đợi khác nhau**:

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Queue đầu vào"]
    B --> C["Worker pool"]
    C --> D["Chờ permit/API quota"]
    D --> E["API / DB"]
    E --> F["Chờ ghi output"]
    F --> G["Writer / báo cáo"]
```

| Vị trí | Công việc đang chờ gì? | Ví dụ phép đo |
| --- | --- | --- |
| Queue đầu vào | Được worker nhận | `executor.getQueue().size()`, độ dài broker queue |
| Hàng đợi lấy permit | Được phép gọi DB/API | Thời gian `Semaphore.acquire()`, số waiter |
| Connection pool | Có connection trống | Pending connections, connection acquisition time |
| DB/API | Truy vấn hoặc request hoàn tất | Query duration, request latency, timeout |
| Writer/output | Ghi được batch hoặc flush | Pending writes, writer batch duration |
| Streaming source | Consumer đọc kịp sự kiện | Consumer lag, tuổi sự kiện chưa xử lý |

Chỉ quan sát hàng đợi của Java executor có thể bỏ qua thời gian chờ DB pool hoặc quota API. Vì vậy hãy vẽ rõ các ranh giới **enqueue → dequeue → xử lý → ghi** trước khi chọn metric.

### Một công việc đi qua những mốc nào?

```text
t0: nhận dữ liệu / tạo tác vụ
t1: gửi vào executor (submit/execute)
t2: worker bắt đầu chạy
t3: hoàn tất tính toán / I/O của tác vụ
t4: kết quả được ghi thành công / phát hành
```

Các khoảng thời gian:

- **Thời gian chờ executor**: `t2 - t1`, là độ trễ từ lúc gửi tác vụ đến khi bắt đầu chạy. Nếu đo ngay trước `execute`, phép đo còn gồm một phần overhead gọi `execute`, nên có thể xem là *submit-to-start latency* gần đúng.
- **Thời gian chạy tác vụ**: `t3 - t2`, có thể bao gồm chờ DB connection, chờ API response, I/O và cả thời gian CPU.
- **Thời gian chờ writer**: `t4 - t3`, nếu việc ghi xảy ra ở giai đoạn riêng.
- **Độ trễ đầu-cuối**: `t4 - t0`, phản ánh thời gian dữ liệu thực sự đi đến đầu ra.

Một tác vụ có `queue wait = 800 ms` và `run time = 50 ms` không thể được coi là nhanh chỉ vì thời gian chạy là 50 ms. Ngược lại, tác vụ có `queue wait = 0` nhưng chờ API 4 giây cần được điều tra ở tầng I/O.

## 2. Định nghĩa các chỉ số trước khi đo

| Metric | Định nghĩa | Đơn vị |
| --- | --- | --- |
| `queue_depth` | Số công việc đang **chờ** trong queue ở thời điểm lấy mẫu | Task |
| `queue_capacity` | Sức chứa được cấu hình của queue hữu hạn | Task |
| `queue_utilization` | `queue_depth / queue_capacity` nếu capacity cố định và hữu hạn | Tỷ lệ % |
| `active_workers` | Số worker ước tính đang chạy tác vụ | Thread |
| `submitted_total` | Số lần gửi tác vụ vào executor | Lượt |
| `accepted_total` / `rejected_total` | Số tác vụ nhận vào / từ chối | Lượt |
| `started_total` / `finished_total` | Số tác vụ đã bắt đầu / kết thúc | Lượt |
| `queue_wait` | Khoảng từ gửi đến bắt đầu chạy | ms hoặc ns |
| `run_duration` | Khoảng từ bắt đầu đến kết thúc tác vụ | ms hoặc ns |
| `end_to_end_latency` | Khoảng từ nhận dữ liệu đến đầu ra hoàn tất | ms |
| `throughput` | Số item hoặc batch hoàn tất mỗi giây | Item/s hoặc batch/s |
| `failure_total` / `timeout_total` | Số công việc lỗi / hết hạn | Lượt |

**Chú ý khác biệt giữa task và item:** Một tác vụ có thể xử lý một item hoặc một chunk gồm 500 item. Khi thay chunk size, `tasks/s` có thể giảm trong khi `items/s` lại tăng. Báo cáo cần chỉ rõ đơn vị đo.

`queue_depth` là một **gauge** tại một thời điểm. `accepted_total`, `rejected_total` là **counter** tích lũy. `queue_wait` và `run_duration` cần được ghi thành **phân phối thời gian** để tính average, median, p95 và p99. Đừng vẽ số queue depth trung bình như thể đó là thời gian chờ.

### Vì sao p95/p99 quan trọng?

Nếu 95% tác vụ chờ dưới 10 ms nhưng 5% tác vụ còn lại chờ vài giây, average có thể trông chấp nhận được trong khi nhiều batch vi phạm SLA. Các chỉ số phân vị giúp nhìn ra đuôi phân phối:

- **p50**: khoảng 50% quan sát không vượt giá trị này.
- **p95**: khoảng 95% quan sát không vượt giá trị này.
- **p99**: khoảng 99% quan sát không vượt giá trị này.

Phân vị cần đủ số mẫu và cửa sổ thời gian có ý nghĩa. Tránh tính "p99 của các p99" từ nhiều instance rồi coi đó là p99 toàn hệ thống; muốn gộp đúng phải dùng histogram hoặc phân phối có khả năng merge.

## 3. `ThreadPoolExecutor` cung cấp những gì?

Java standard library có các phương thức quan sát cơ bản:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(32),
    new ThreadPoolExecutor.AbortPolicy()
);

int waiting = pool.getQueue().size();
int active = pool.getActiveCount();
int workers = pool.getPoolSize();
long completed = pool.getCompletedTaskCount();
long totalScheduled = pool.getTaskCount();
```

Đoạn mã giả định đã import `java.util.concurrent.*` và sẽ gọi `pool.shutdown()` ở cuối vòng đời service.

Các giá trị `getActiveCount()`, `getCompletedTaskCount()` và `getTaskCount()` là **ước lượng/trạng thái chụp nhanh**, không phải một phép đọc nguyên tử nhất quán của mọi luồng. `getQueue().size()` cũng thay đổi ngay khi worker lấy task hoặc producer gửi task mới.

Với queue hữu hạn kiểu `ArrayBlockingQueue`, có thể đọc `remainingCapacity()` cùng `size()` để ước tính độ đầy. Tuy nhiên, hai lần đọc đó cũng không phải snapshot đồng bộ hoàn hảo. Với `LinkedBlockingQueue` của `Executors.newFixedThreadPool(n)` mặc định, hàng đợi không có giới hạn dung lượng hữu ích cho điều tiết tải (ngoài giới hạn rất lớn của cấu trúc), nên không có một tỷ lệ `queue_utilization` thực tế để cảnh báo.

**Quan trọng:** API executor cho biết gần đúng *có bao nhiêu task đang chờ*, nhưng **không tự cung cấp thời gian chờ của từng task**. Muốn biết cần instrument tại lúc gửi và lúc bắt đầu thực thi, hoặc dùng cơ chế instrumentation của framework/observability library phù hợp.

## 4. Ví dụ hoàn chỉnh Java 17: đo queue depth và queue wait

Ví dụ dưới đây dùng:

- **3 worker** và queue hữu hạn **8 task**.
- **40 task**, mỗi task giả lập mất khoảng **120 ms**.
- `AbortPolicy` để quan sát số task bị từ chối khi pool và queue đã đầy.
- Wrapper `Runnable` lưu thời điểm gửi và thời điểm thực thi, cập nhật các metric bằng cấu trúc an toàn giữa nhiều luồng.
- Phép đo thời gian bằng `System.nanoTime()`.

Đây là chương trình độc lập, không cần database hoặc thư viện ngoài.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class QueueWaitMeasurement {

    static class Metrics {
        final LongAdder accepted = new LongAdder();
        final LongAdder rejected = new LongAdder();
        final LongAdder started = new LongAdder();
        final LongAdder succeeded = new LongAdder();
        final LongAdder failed = new LongAdder();
        final LongAdder finished = new LongAdder();
        final LongAdder queueWaitNanos = new LongAdder();
        final LongAdder runNanos = new LongAdder();
        final LongAdder submitToFinishNanos = new LongAdder();
        final LongAccumulator maxQueueWaitNanos =
            new LongAccumulator(Long::max, 0L);
        final LongAccumulator peakQueuedSample =
            new LongAccumulator(Long::max, 0L);

        static double millis(long nanos) {
            return nanos / 1_000_000.0;
        }

        void report(ThreadPoolExecutor executor) {
            long n = finished.sum();
            System.out.printf(
                "accepted=%d rejected=%d started=%d finished=%d%n",
                accepted.sum(), rejected.sum(), started.sum(), n
            );
            System.out.printf(
                "succeeded=%d failed=%d peakQueueSample=%d%n",
                succeeded.sum(), failed.sum(), peakQueuedSample.get()
            );
            if (n > 0L) {
                System.out.printf(
                    "avgQueueWait=%.2f ms, maxQueueWait=%.2f ms%n",
                    millis(queueWaitNanos.sum()) / n,
                    millis(maxQueueWaitNanos.get())
                );
                System.out.printf(
                    "avgRun=%.2f ms, avgSubmitToFinish=%.2f ms%n",
                    millis(runNanos.sum()) / n,
                    millis(submitToFinishNanos.sum()) / n
                );
            }
            System.out.printf(
                "finalQueue=%d, finalActive=%d%n",
                executor.getQueue().size(), executor.getActiveCount()
            );
        }
    }

    // Đo từ trước execute() đến lúc worker bắt đầu và kết thúc.
    static Runnable measured(Runnable job, Metrics metrics) {
        long submittedAt = System.nanoTime();
        return () -> {
            long startedAt = System.nanoTime();
            long wait = Math.max(0L, startedAt - submittedAt);
            metrics.started.increment();
            metrics.queueWaitNanos.add(wait);
            metrics.maxQueueWaitNanos.accumulate(wait);
            try {
                job.run();
                metrics.succeeded.increment();
            } catch (RuntimeException | Error failure) {
                metrics.failed.increment();
                throw failure;
            } finally {
                long finishedAt = System.nanoTime();
                metrics.runNanos.add(
                    Math.max(0L, finishedAt - startedAt)
                );
                metrics.submitToFinishNanos.add(
                    Math.max(0L, finishedAt - submittedAt)
                );
                metrics.finished.increment();
            }
        };
    }

    public static void main(String[] args) {
        Metrics metrics = new Metrics();
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            3, 3,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(8),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int id = 0; id < 40; id++) {
                final int taskId = id;
                Runnable job = () -> {
                    try {
                        TimeUnit.MILLISECONDS.sleep(120);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                            "Task bị ngắt: " + taskId, e
                        );
                    }
                };

                try {
                    executor.execute(measured(job, metrics));
                    metrics.accepted.increment();
                } catch (RejectedExecutionException e) {
                    metrics.rejected.increment();
                }
                metrics.peakQueuedSample.accumulate(
                    executor.getQueue().size()
                );
            }
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                    System.err.println("Executor vượt thời hạn đóng");
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }

        metrics.report(executor);
    }
}
```

Trong một lượt chạy bình thường, bạn sẽ thấy `accepted` nhỏ hơn `40`, có một số tác vụ bị `rejected`, `peakQueueSample` không vượt `8` và các tác vụ phải chờ lâu hơn khi queue bắt đầu đầy. **Không khẳng định số accepted/rejected hoặc thời gian chính xác**: chúng phụ thuộc lịch thực thi, tốc độ máy và việc worker có kịp rút task khỏi queue trong lúc vòng gửi chạy hay không.

Lưu ý khi đọc kết quả:

1. Wrapper lưu timestamp trước `execute()`, đo được **submit-to-start delay** gần đúng, không tách hoàn toàn thời gian ở trong chính lời gọi `execute()`.
2. `LongAdder` và `LongAccumulator` an toàn cho nhiều worker cập nhật. Sau khi executor kết thúc, đọc counter để tránh nhầm lẫn do snapshot giữa chừng.
3. `peakQueuedSample` là **đỉnh trong các lần lấy mẫu khi gửi**, không phải đỉnh tuyệt đối; queue có thể tăng/giảm giữa các mẫu.
4. `finished` đếm cả tác vụ kết thúc thành công lẫn tác vụ ném `RuntimeException`/`Error`. Do đó phải dùng thêm `succeeded` và `failed`.
5. Task bị từ chối không bắt đầu chạy nên không tạo mẫu thời gian chờ. Không đưa các task bị từ chối vào mẫu trung bình của các task đã hoàn tất.
6. Ví dụ dùng `AbortPolicy` để phản ánh rõ quá tải. Nếu chuyển sang `CallerRunsPolicy`, một tác vụ có thể **chạy ngay trên luồng gửi** khi pool bão hòa; độ trễ của producer sẽ thay đổi và phép đo cần tách riêng các tác vụ chạy tại caller.
7. `shutdownNow()` chỉ yêu cầu interrupt worker và trả danh sách task chưa chạy; không bảo đảm tác vụ đang chạy dừng tức thì. Nếu executor không kết thúc trong thời gian quy định, báo cáo đã đọc tại thời điểm đó là một ảnh chụp chưa hoàn chỉnh.

Ví dụ dùng `sleep` để tạo I/O giả. Khi xử lý DB/API thật, hãy đo riêng thời gian lấy connection, thời gian chờ permit, thời gian network và thời gian writer, nếu không `runDuration` chỉ cho biết tổng thời gian bên trong task mà không chỉ ra nút thắt.

## 5. Đo time-in-queue đúng cách

### Chọn đồng hồ phù hợp

Trong cùng tiến trình JVM, dùng:

```java
long startNanos = System.nanoTime();
doWork();
long durationNanos = System.nanoTime() - startNanos;
```

`System.nanoTime()` là nguồn thời gian **đơn điệu dành cho đo khoảng thời gian**, không đại diện cho một timestamp lịch như UTC. Không lấy giá trị `nanoTime()` từ hai JVM khác nhau rồi trừ nhau: chúng không có chung mốc chuẩn. Với truy vết qua nhiều service, dùng các timestamp lịch đồng bộ gần đúng, trace span và metadata gửi nhận; cần tính đến clock skew.

`Instant.now()` hữu ích để gắn thời điểm vào log/audit, nhưng đồng hồ hệ thống có thể được điều chỉnh nên không thích hợp bằng `nanoTime()` khi đo thời lượng ngắn.

### Phân biệt chờ trong executor với chờ phụ thuộc

Một tác vụ có thể chờ nhiều tầng liên tiếp:

```text
submit
  └── [executor queue: 50 ms]
       └── start worker
            ├── [wait semaphore: 30 ms]
            ├── [get DB connection: 80 ms]
            ├── [query: 20 ms]
            └── [process: 5 ms]
                 └── write / publish
```

Nếu chỉ đo `execute-to-start`, ta thấy 50 ms; nếu chỉ đo `runDuration`, ta thấy khoảng 135 ms mà không biết phần lớn thời gian nằm ở chờ kết nối. Tổng độ trễ quan sát được còn phụ thuộc cách các giai đoạn được lồng ghép và thời điểm writer hoàn tất.

Có thể instrument riêng thời gian chờ permit:

```java
long waitStart = System.nanoTime();
semaphore.acquire();
long acquireWaitNanos = System.nanoTime() - waitStart;
try {
    // Thực hiện thao tác đang được giới hạn.
} finally {
    semaphore.release();
}
```

Chỉ gọi `release()` sau khi `acquire()` thành công; trong ví dụ, nếu `acquire` ném `InterruptedException`, chương trình chưa vào khối `try/finally` nên không trả nhầm permit. Đặt đoạn này trong phương thức xử lý hoặc khai báo `InterruptedException`. Khi dùng `tryAcquire(timeout, unit)`, phải ghi thêm số lần thất bại do hết hạn và chỉ trả permit khi thật sự đã lấy được.

### Đo theo phân phối, không chỉ trung bình

Trong sản xuất, một counter tổng và average như ví dụ Java chưa đủ để thấy **p95/p99**. Nên dùng thư viện đo metric có histogram/timer (ví dụ Micrometer với hệ thống quan sát tương ứng), đặt tên và đơn vị nhất quán:

```text
data_pipeline_queue_wait_seconds
data_pipeline_run_seconds
data_pipeline_end_to_end_seconds
data_pipeline_queue_depth
data_pipeline_in_flight
data_pipeline_tasks_accepted_total
data_pipeline_tasks_rejected_total
data_pipeline_tasks_failed_total
```

Đây là **đề xuất tên metric**, không phải những metric Java tự xuất sẵn. Nếu xuất qua Prometheus, các metric phân phối có thể dùng histogram buckets với hậu tố `_bucket`, `_sum` và `_count` theo quy ước backend; lựa chọn cấu hình cụ thể phụ thuộc hệ thống observability.

Nên gắn các nhãn có số giá trị hữu hạn như `pipeline`, `stage`, `result` và `worker_pool`. Không gắn trực tiếp `recordId`, `orderId`, `requestId` hoặc `batchId` làm label của metric có cardinality cao; dùng structured logs/traces để truy nguyên từng bản ghi.

## 6. Little's Law và mức sử dụng hệ thống

Trong một hệ thống tương đối ổn định:

\[
L_q \approx \lambda \times W_q
\]

Trong đó:

- \(L_q\): số công việc **trung bình đang chờ trong queue**.
- \(\lambda\): tốc độ **công việc được nhận vào và cuối cùng đi qua queue**, đơn vị task/giây.
- \(W_q\): thời gian **trung bình một công việc chờ trong queue**, đơn vị giây.

Ví dụ một worker pool nhận và xử lý ổn định 30 task/giây, thời gian chờ trung bình khoảng 0,2 giây:

\[
L_q \approx 30 \times 0{,}2 = 6 \text{ task}
\]

Nếu quan sát thực tế có khoảng 6 task đang chờ trung bình, số liệu tương đối phù hợp. Nếu queue tăng liên tục trong khi thời gian chờ đo được cũng tăng, hệ thống có thể không đang ở trạng thái ổn định, nên không áp dụng công thức như một bảo đảm công suất.

**Little's Law chỉ có ý nghĩa với cùng phạm vi đo.** Không lấy tốc độ `items/s` nhân với thời gian chờ của `batch/task`; không dùng tổng rate của toàn cluster để suy queue của một instance nếu số công việc được chia không đều. Khi có rejection, cần tách tốc độ *gửi* và tốc độ *được chấp nhận*.

### Sức phục vụ của worker pool

Với `c` worker và thời gian xử lý trung bình mỗi task là `S` giây, năng lực lý thuyết gần đúng khi các task đồng nhất và không có nghẽn ngoài:

\[
\mu_{\text{pool}} \approx \frac{c}{S}
\]

Ví dụ 4 worker, mỗi task chạy 0,1 giây, khả năng hoàn tất gần đúng 40 task/giây. Nếu producer liên tục gửi 55 task/giây, phần chênh **15 task/giây** sẽ tích tụ vào queue (khi chưa từ chối/bóp tốc độ). Với queue có 300 chỗ trống và tốc độ không đổi, thời gian lấp đầy lý thuyết khoảng `300 / 15 = 20 giây`.

Đây chỉ là phép ước lượng: I/O không đều, contention DB, GC, việc tạo thread, retry, kích thước task khác nhau và phân bố ngẫu nhiên làm tốc độ thực tế biến động. Hãy dựa vào throughput đo được và tải downstream để quyết định tăng hay giảm số worker.

## 7. Đọc biểu đồ queue theo thời gian

Ba kiểu diễn biến thường gặp:

| Dạng biểu đồ | Dấu hiệu | Cách hiểu ban đầu |
| --- | --- | --- |
| Queue tăng ngắn rồi giảm về mức cũ | Có đợt dữ liệu vào tăng đột biến | Burst được hấp thụ nếu p95 chờ và memory vẫn trong giới hạn |
| Queue tăng đều trong thời gian dài | Tốc độ nhận lớn hơn tốc độ xử lý | Nghẽn bền vững; sẽ chạm capacity hoặc SLA |
| Queue thấp nhưng latency rất cao | Task đang chạy/chờ DB/API, hoặc độ trễ nằm ở tầng khác | Kiểm tra active workers, connection/acquire wait, I/O latency |
| Queue gần đầy kèm rejection | Hệ thống đang từ chối công việc mới | Kiểm tra chính sách bảo vệ và upstream/backpressure |
| Queue thường rỗng, worker phần lớn nhàn rỗi | Tải thấp hoặc nghẽn ở producer | Tăng thread có thể không mang lại lợi ích |

Đo `queue_depth` cùng `active_workers` và throughput để tránh kết luận sai. Queue dài chưa chắc do cần thêm worker: có thể tăng worker sẽ làm DB/API chậm hơn vì tranh chấp connection và quota. Nếu `active_workers` luôn gần tối đa, `run_duration` tăng và DB pool pending cao, ưu tiên giải quyết downstream trước.

Một cửa sổ chỉ có 1 phút dữ liệu cũng có thể che chu kỳ tải theo giờ. Với batch, hãy xem queue từ lúc bắt đầu nạp đến khi drain hết; với streaming, theo dõi cả xu hướng consumer lag và tuổi sự kiện chưa xử lý.

## 8. Bounded queue, rejection và backpressure

`Executors.newFixedThreadPool(n)` thường dùng `LinkedBlockingQueue` không giới hạn hữu dụng theo cấu hình mặc định. Nếu producer gửi công việc liên tục nhanh hơn tốc độ hoàn tất, queue có thể phình to và gây áp lực heap/GC hoặc hết bộ nhớ.

`ThreadPoolExecutor` có queue hữu hạn như ví dụ sẽ buộc hệ thống chọn chính sách khi đã có đủ worker bận và queue đầy:

| Chính sách | Khi bão hòa | Điều cần lưu ý |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Upstream phải nhận lỗi và quyết định thử lại/buffer |
| `CallerRunsPolicy` | Luồng gửi tự chạy task nếu executor chưa đóng | Tạo backpressure nhưng có thể làm chậm request thread/event loop |
| `DiscardPolicy` | Bỏ task, thường không ném lỗi | Nguy hiểm khi mất dữ liệu không được phép; khó phát hiện nếu không audit |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử gửi lại | Có thể làm mất dữ liệu cũ và ảnh hưởng thứ tự; cần chính sách rõ |

Đối với pipeline xử lý dữ liệu có yêu cầu không mất bản ghi, việc bỏ task chỉ hợp lệ khi đã có cơ chế ghi lại bền vững, retry và đối soát tương ứng. Không chọn `DiscardPolicy` chỉ để giảm biểu đồ queue depth.

**Backpressure** là cơ chế khiến producer giảm tốc độ khi consumer không theo kịp. Có thể thực hiện bằng bounded queue, số chunk đang xử lý giới hạn, pause nguồn đọc, điều chỉnh poll/batch size hoặc trả tín hiệu quá tải. Trong hệ thống event stream, việc giảm tốc độ đọc có thể làm broker lag tăng; cần đánh giá tuổi sự kiện, retention và SLO thay vì chỉ cố làm đẹp queue nội bộ.

### Giới hạn số việc đang chờ và đang chạy

Một queue có 100 slot và pool có 10 worker không có nghĩa pipeline có thể an toàn tạo vô hạn `Future` và giữ reference tới tất cả. Nơi sinh tác vụ cũng cần giới hạn số công việc chưa hoàn tất (in-flight), ví dụ gửi từng cửa sổ N chunk, xử lý xong rồi gửi tiếp.

Khi downstream là API 20 request/giây và tối đa 5 request đồng thời, cần **rate limiter** và **semaphore/connection limit** riêng. Thread pool 20 worker không tự bảo đảm hai quota đó.

## 9. Đo và tối ưu theo từng loại công việc

### Công việc CPU-bound

Chuẩn hóa chuỗi, parse dữ liệu, tính thống kê hoặc aggregation có thể dùng nhiều CPU. Nếu queue dài, CPU đạt gần khả năng máy và mỗi worker bận xử lý tính toán, tăng số worker quá số lõi thường không giúp nhiều, thậm chí tăng context switching. Hãy đo `process_duration`, CPU, allocation và GC, đồng thời kiểm tra có thể lọc, tổng hợp cục bộ hoặc dùng cấu trúc dữ liệu hiệu quả hơn không.

### Công việc I/O-bound

Nếu tác vụ chủ yếu chờ DB/API, nhiều worker có thể giúp che thời gian I/O nhưng chỉ khi downstream có đủ năng lực. Đo riêng:

- `db_connection_acquire_wait` và số connection active/pending.
- `db_query_duration` hoặc `http_request_duration`.
- Số lỗi `429`/`503`, timeout và retry.
- `semaphore_wait_duration` và số permit đang sử dụng.

Một thread pool có 50 worker chờ connection của pool DB chỉ có 10 kết nối thường làm tăng độ trễ và memory; tăng worker không tạo thêm năng lực DB.

### Pipeline có nhiều stage

Nếu pipeline chạy `read → normalize → join → aggregate → write`, hãy đo queue/wait riêng của từng stage. Chỉ đo chung thời gian batch không cho biết nghẽn nằm ở phép join, API tra cứu hay writer. Tối ưu stage chậm nhất còn liên quan đến **tỷ lệ rút gọn dữ liệu**: nếu lọc sớm giảm 90% item, queue ở downstream sẽ nhẹ hơn đáng kể.

Với bước aggregation, một task có thể đợi đủ các partition rồi mới xuất kết quả. Ngoài queue depth, cần đo thời gian chờ **partition chậm nhất**, skew giữa các nhóm, thời gian merge và tần suất checkpoint.

## 10. Batch, streaming và phân tán cần đo khác nhau

| Môi trường | Queue hoặc backlog cần đo | Chỉ số thời gian quan trọng |
| --- | --- | --- |
| Batch trong JVM | Executor queue, chunk pending, writer buffer | Submit-to-start, chunk duration, tổng thời gian job |
| Spring Batch | Các task/chunk đang chờ, số lần commit, skip/retry | Read/process/write time, transaction duration, restart time |
| Streaming | Consumer lag, mailbox/operator queue, pending sink requests | Event ingestion-to-output, processing latency, watermark lag |
| Phân tán nhiều worker | Task queue theo node/partition, shuffle buffer | Scheduling delay, straggler delay, network/shuffle wait |

### Batch

Khi job xử lý một tập hữu hạn, throughput quan trọng nhưng **thời gian hoàn tất toàn job** và trạng thái đã commit cũng quan trọng. Nếu queue rỗng vì job đã hoàn thành, đó là bình thường; không nên lấy average queue depth của cả ngày rồi kết luận executor ít tải.

Đo khoảng đang chạy và kết thúc job, số chunk đã nhận, số chunk đã commit, số chunk lỗi và số item được xử lý. Một chunk bị retry có thể làm `tasks_started` tăng nhưng số item **commit duy nhất** không tăng tương ứng.

### Streaming

Với sự kiện liên tục, `queue_depth` của executor chỉ phản ánh một khâu. Broker có thể tích tụ hàng triệu message mà queue trong JVM vẫn rỗng vì consumer đọc chậm. Cần theo dõi:

- **Consumer lag:** số message/offset chưa được consumer xử lý theo phạm vi phù hợp.
- **Event age:** thời gian từ lúc sự kiện phát sinh hoặc nhận ở broker tới lúc được xử lý.
- **Watermark lag:** mức chậm của watermark so với event time hoặc thời gian thực tùy định nghĩa engine.
- **Window completion delay:** thời gian một cửa sổ được công bố sau thời điểm dự kiến.

Không dùng chung một metric "lag" cho mọi thứ. Sự kiện đến trễ theo event time không có nghĩa executor queue đang dài, và queue rỗng cũng không chứng minh dữ liệu streaming đã cập nhật đúng.

### Phân tán

Trung bình queue depth của 10 worker có thể bình thường dù một worker bị **skew** và giữ phần lớn công việc. Cần xem per-worker/per-partition, đặc biệt p95/p99 của wait time, những partition chưa hoàn thành, retries và tốc độ xử lý. Giới hạn cardinality của metric label; khóa partition có số lượng rất lớn nên đưa vào logs/traces hoặc nhóm top-N theo chính sách phù hợp.

## 11. Lập kế hoạch quan sát và cảnh báo

Một dashboard tối thiểu cho pipeline có thể hiển thị:

1. **Input rate** và **completed rate** trên cùng khoảng thời gian, tách task và item.
2. **Queue depth** trung bình, lớn nhất theo mẫu và **queue capacity**.
3. **Queue wait p50/p95/p99**, cùng `run_duration` và `end_to_end_latency`.
4. **Active workers**, số connection/permit đang dùng và thời gian chờ downstream.
5. **Rejected, failed, retried, timed out**, cùng trạng thái commit và chất lượng output.

Các ngưỡng khởi đầu sau chỉ là **ví dụ để thảo luận**, phải hiệu chỉnh theo SLA và số liệu thực tế:

| Điều kiện mẫu | Hướng hành động |
| --- | --- |
| Queue trên 80% capacity trong 5 phút | Kiểm tra input rate, worker utilization, downstream |
| Queue wait p95 vượt 200 ms trong 5 phút | Xác định stage nào đang chờ và độ trễ đầu-cuối |
| Rejection xuất hiện trong pipeline không được phép mất item | Kiểm tra đường retry/buffer và audit missing IDs |
| Queue thấp nhưng run duration tăng mạnh | Xem DB/API latency, GC, contention, khóa |
| Streaming event age/consumer lag tăng liên tục | Kiểm tra năng lực consumer, sink và retention |

Không nên tự động tăng worker ngay khi gặp mọi cảnh báo: nếu giới hạn nằm ở DB/API, tăng concurrency có thể làm outage nặng hơn. Khi thay đổi cấu hình, đo lại **cả thời gian chờ và tính đúng của output**.

## 12. Kiểm thử tính đúng của phép đo

Metrics cũng là một phần của phần mềm và cần kiểm chứng. Một số tình huống thử có chủ đích:

| Tình huống | Kỳ vọng |
| --- | --- |
| Không có task | Queue rỗng, không chia cho 0 khi tính trung bình |
| Ít task hơn số worker | Queue wait thường nhỏ; không tự giả định bằng đúng 0 |
| Nhiều task vượt capacity | Có rejection theo policy, queue không vượt sức chứa cấu hình |
| Task ném ngoại lệ | `failed` tăng, `finished` vẫn tăng, không mất metric duration |
| Task bị interrupt khi shutdown | Có trạng thái kết thúc phù hợp; không tự coi là thành công |
| Producer rất nhanh, consumer chậm | Queue depth/wait tăng; sau khi ngừng nhận, queue có thể drain |
| API/DB chậm nhưng executor queue nhỏ | Thời gian chờ xuống tầng phụ thuộc tăng, metric tổng phản ánh được |
| Chạy lại batch sau lỗi | Đối soát số ID commit, không đếm retry thành output nghiệp vụ mới |
| Nhiều instance | Đơn vị và tag nhất quán, tổng counter được gộp đúng |

**Không kiểm thử bằng cách chờ một số mili-giây cố định rồi assert queue size bằng một giá trị duy nhất.** Lịch thực thi thread có thể thay đổi giữa các máy. Thay vào đó, dùng rào đồng bộ như `CountDownLatch` để chủ động giữ worker bận, đưa task vào queue rồi assert các giới hạn/bất biến khi trạng thái được kiểm soát. Các phép đo nano giây không cần giống hệt giữa hai lần chạy.

Một bất biến hữu ích sau khi hệ thống đã **kết thúc hoàn toàn**, với chính sách `AbortPolicy` và không có hủy/xóa task khỏi queue:

\[
\text{submitted} = \text{accepted} + \text{rejected}
\]

\[
\text{accepted} = \text{succeeded} + \text{failed}
\]

Đây là hai bất biến áp dụng cho cách đặt counter của ví dụ khi **mọi task đã bắt đầu và hoàn tất**, không có task bị hủy trước khi chạy hay bị ngừng trong queue. Nếu có cancellation, `shutdownNow()` trả về tác vụ chưa chạy, hoặc dùng rejection policy khác, cần thêm trạng thái `cancelled`/`dropped`/`callerExecuted` để đối soát đầy đủ.

Đối với pipeline dữ liệu, thêm bất biến nghiệp vụ: `inputItems = committedItems + rejectedItems + pendingItems` sau khi phân loại rõ từng item và tránh đếm retry hai lần. Queue metrics chỉ cho biết hoạt động điều phối; chúng không thể chứng minh kết quả join, dedup hay aggregate đã đúng.

## 13. Những sai lầm phổ biến

1. **Chỉ đo `runDuration`:** Bỏ sót queue wait và thời gian chờ writer/commit.
2. **Lấy queue size như một giá trị chính xác tuyệt đối:** `size()` là ảnh chụp biến động, cần đo theo chuỗi thời gian.
3. **Dùng queue vô hạn để tránh rejection:** Đổi lỗi từ chối thành nguy cơ tràn bộ nhớ và tăng latency.
4. **Tăng thread pool vô điều kiện:** Có thể làm DB/API nghẽn hơn và tăng thời gian chờ.
5. **Chỉ xem average:** Che các đợt p95/p99 tăng cao hoặc một worker bị skew.
6. **Đánh đồng task/s với item/s:** Thay chunk size sẽ làm metric thay đổi dù thông lượng item không đổi.
7. **Đo time bằng `currentTimeMillis()` rồi trừ:** Có thể bị ảnh hưởng bởi điều chỉnh đồng hồ; dùng `nanoTime()` cho thời lượng trong JVM.
8. **Cộng trực tiếp timestamp từ nhiều máy:** `nanoTime()` của hai JVM không cùng mốc, phải dùng hệ thống tracing/clock được thiết kế phù hợp.
9. **Coi queue rỗng là hết backlog:** Có thể backlog còn nằm ở Kafka, DB connection pool hoặc API gateway.
10. **Không theo dõi dropped/rejected:** Số liệu queue "đẹp" có thể đi kèm việc mất item.
11. **Metric label chứa ID từng bản ghi:** Tạo cardinality cao, làm hệ thống quan sát bị quá tải.
12. **Tối ưu chỉ theo throughput:** Bỏ qua p99 latency, SLA, thất bại, retry và đối soát output.

## 14. Bài tập tự thực hành

**Bài 1 — Quan sát pool nhỏ.** Chạy chương trình Java 17 ở mục 4, thay `workers` thành 1, 3 và 6 trong cùng một máy, giữ queue capacity bằng 8. Ghi lại `accepted`, `rejected`, đỉnh queue được lấy mẫu, average/max queue wait và tổng thời gian. Giải thích vì sao số liệu có thể khác nhau giữa các lượt chạy.

**Bài 2 — So sánh bounded và unbounded queue.** Cho producer gửi 10.000 task ngắn, so `ArrayBlockingQueue(100)` với queue mặc định của `newFixedThreadPool`. Đo peak heap, queue depth và thời gian chờ; tránh dùng dữ liệu quá lớn khiến máy thực hành hết bộ nhớ. Xác định chính sách backpressure phù hợp.

**Bài 3 — Instrument chờ DB/API.** Mô phỏng một dịch vụ chỉ cho tối đa 3 yêu cầu đồng thời bằng `Semaphore(3)`. Đo riêng submit-to-start, semaphore-acquire wait và service duration. Thay đổi số worker để tìm điểm mà tăng worker không còn cải thiện throughput.

**Bài 4 — Thực nghiệm Little's Law.** Tạo tải đủ đều để giữ khoảng 20–30 task/giây trong một giai đoạn ổn định. Từ thông lượng được chấp nhận và average queue wait, tính \(L_q \approx \lambda W_q\); so với average queue depth lấy mẫu trong đúng giai đoạn đó. Nêu các lý do khiến hai số không khớp.

**Bài 5 — Pipeline nhiều stage.** Thiết kế `read → normalize → join → write`, mỗi stage có queue hoặc trạng thái pending được đo riêng. Mô phỏng writer chậm đột ngột, quan sát queue hình thành tại đâu và backpressure lan ngược về nguồn như thế nào.

**Bài 6 — Batch restart và dữ liệu đúng.** Tạo batch gồm 500 item, chia chunk 50; cho một chunk thất bại rồi retry. Đo queue depth/wait và đối soát ID đã commit, ID thất bại, ID còn chờ. Chứng minh rằng throughput/chỉ số queue tốt vẫn chưa đủ để kết luận không ghi trùng.

**Bài 7 — Streaming và worker skew.** Giả lập 4 partition có tốc độ vào khác nhau. Quan sát tổng queue depth và queue depth theo partition, event age và p95 wait. Đề xuất cách phát hiện một partition bị nghẽn mà average toàn hệ thống không thấy rõ.

## Ghi nhớ

**Độ lớn hàng đợi** cho biết bao nhiêu công việc đang chờ tại một thời điểm; **thời gian chờ** cho biết mỗi công việc bị trì hoãn bao lâu trước khi được phục vụ. Đo cả hai cùng throughput, thời gian chạy, p95/p99, rejection và tải của DB/API sẽ giúp tìm đúng điểm nghẽn. Hãy dùng `System.nanoTime()` để đo thời lượng trong JVM, bounded queue và backpressure để giữ tải trong khả năng xử lý, rồi theo dõi dữ liệu đầu ra sau commit để bảo đảm tối ưu hiệu năng không làm sai kết quả.

Với **DATA_PROCESSING**, tư duy này áp dụng xuyên suốt các bước chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp và cả khi mở rộng từ batch sang streaming/phân tán. Hiệu năng tốt phải đi cùng **độ trễ có kiểm soát, sử dụng tài nguyên bền vững, khả năng khôi phục và kết quả dữ liệu có thể kiểm chứng**.
