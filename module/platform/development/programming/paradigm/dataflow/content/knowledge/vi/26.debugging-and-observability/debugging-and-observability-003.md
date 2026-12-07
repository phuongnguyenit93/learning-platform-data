# Đo độ sâu hàng đợi và số tác vụ đang xử lý

Trong một pipeline dataflow, tốc độ tạo công việc và tốc độ hoàn tất công việc hiếm khi luôn bằng nhau. Producer có thể phát dữ liệu nhanh hơn consumer xử lý; một stage có thể chờ database; worker có thể bận tính toán trong khi nhiều task khác nằm trong queue. Nếu chỉ nhìn CPU hoặc tổng số record đã xử lý, ta khó biết pipeline đang bị nghẽn ở đâu.

Hai tín hiệu quan trọng là **queue depth** và **số tác vụ đang xử lý**. Queue depth cho biết có bao nhiêu công việc đang chờ được lấy ra thực thi. Active tasks cho biết có bao nhiêu worker đang thực thi. In-flight tasks thường bao gồm cả công việc đang chờ lẫn công việc đã bắt đầu nhưng chưa hoàn tất. Khi kết hợp với queue wait time, execution time, throughput và rejection count, các số đo này giúp phân biệt thiếu worker, tác vụ chậm, downstream bị giới hạn hoặc producer phát quá nhanh.

Bài thuộc chương **Gỡ lỗi và quan sát** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào định nghĩa metric, cách đo trong Java, ThreadPoolExecutor, ForkJoinPool, CompletableFuture, Flow/Reactive Streams và hệ thống phân tán; đồng thời giải thích Little’s Law, saturation, cảnh báo, dashboard và quy trình chẩn đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt queue depth, active tasks, in-flight tasks, completed tasks và rejected tasks.
2. Chọn đúng gauge, counter và histogram cho từng loại metric.
3. Đo queue depth, active workers và queue capacity trong ThreadPoolExecutor.
4. Phân biệt queue wait time với execution time và end-to-end latency.
5. Dùng Little’s Law để liên hệ throughput, số công việc trong hệ thống và thời gian chờ.
6. Nhận diện queue growth, worker saturation, downstream bottleneck và backpressure.
7. Đo trạng thái của ForkJoinPool và common pool.
8. Theo dõi công việc trong CompletableFuture và Reactive Streams mà không đếm trùng.
9. Thiết kế metric theo stage, worker pool, partition và subscriber.
10. Xây dashboard và alert có khả năng phân biệt burst ngắn với nghẽn kéo dài.
11. Kiểm thử tính chính xác của instrumentation và xử lý task bị reject/cancel.
12. Dùng metric, thread dump và trace để xác định nguyên nhân pipeline chậm.

## 2. Những con số cần phân biệt

Một task đi qua vòng đời thường có các trạng thái:

1. Được submit.
2. Được chấp nhận.
3. Chờ trong queue.
4. Được worker lấy ra.
5. Đang thực thi.
6. Hoàn tất, thất bại hoặc bị hủy.

Các metric sau mô tả những phần khác nhau của vòng đời:

| Metric | Ý nghĩa | Loại metric thường dùng |
| --- | --- | --- |
| Submission attempts | Số lần caller gửi task | Counter |
| Accepted tasks | Số task được executor nhận | Counter |
| Queue depth | Số task đang chờ trong queue tại thời điểm đo | Gauge |
| Active tasks/workers | Số task hoặc worker đang thực thi | Gauge |
| In-flight tasks | Task đã được nhận nhưng chưa kết thúc | Gauge |
| Successful tasks | Tổng task chạy xong bình thường | Counter |
| Failed tasks | Tổng task thất bại | Counter |
| Rejected tasks | Tổng task bị từ chối | Counter |
| Cancelled tasks | Tổng task bị hủy | Counter |
| Finished executions | Task worker đã chạy tới terminal path, gồm success/failure và cancellation được quan sát | Counter |
| Queue wait time | Thời gian từ submit tới lúc bắt đầu | Histogram |
| Execution time | Thời gian từ lúc bắt đầu tới lúc kết thúc | Histogram |
| End-to-end latency | Thời gian từ lúc nhận event tới lúc có kết quả | Histogram |

Không được dùng những khái niệm này thay thế cho nhau. Queue depth bằng 0 không có nghĩa pipeline rảnh: tất cả worker có thể đang bận. Active workers bằng 0 cũng không có nghĩa không có công việc: queue có thể đang chờ vì executor chưa khởi động hoặc bị pause.

## 3. Queue depth, active và in-flight

Giả sử một executor có 8 worker và queue đang chứa 120 task:

- Queue depth: 120.
- Active workers: tối đa 8, tùy số worker đang chạy.
- In-flight estimate: queue depth cộng active workers, ở ví dụ này tối đa khoảng 128.
- Completed tasks: số task đã kết thúc từ khi executor khởi động.
- Rejected tasks: số lần task không được nhận vì queue/pool đã đạt giới hạn hoặc executor đã shutdown.

~~~mermaid
flowchart LR
    S["Task submitted"] --> Q["Queued tasks"]
    Q --> A["Active tasks"]
    A --> C["Completed"]
    A --> F["Failed"]
    S --> R["Rejected"]
    Q --> X["Cancelled or removed"]
~~~

Với một executor đơn giản không có task bị hủy hoặc bị loại khỏi queue, có thể ước lượng:

\[
InFlight \approx QueueDepth + ActiveTasks
\]

Đây thường là snapshot gần đúng vì queue và active count được đọc tại những thời điểm rất gần nhau nhưng không phải một phép đọc nguyên tử. Task có thể chuyển từ queue sang active giữa hai lần đọc.

Ở tầng nghiệp vụ, in-flight có thể khác với số task trong executor. Ví dụ một callback đã trả về nhưng đã khởi chạy HTTP request; executor không còn task đang chạy nhưng logical operation vẫn chưa hoàn tất. Vì vậy, cần định nghĩa rõ ranh giới đo.

### 3.1. Queue depth không phải backlog của toàn hệ thống

Một pipeline phân tán có thể có nhiều nơi giữ công việc:
- Queue trong executor của worker.
- Buffer của publisher.
- Message backlog trong broker.
- Bundle đang chờ xử lý.
- Request đang chờ downstream.
- Event đã nhận nhưng chưa được commit.
- State/window đang giữ dữ liệu để chờ trigger.

Một queue depth tại một worker không đại diện toàn bộ backlog. Hãy đo theo từng boundary và dùng metric tương ứng với hệ thống nguồn.

### 3.2. Active task và active worker cũng khác nhau

Một worker có thể thực thi task CPU-bound, chờ I/O hoặc đang block trên lock. Active count chỉ cho biết worker đang bận theo định nghĩa executor; nó không cho biết worker đang làm việc hữu ích.

Cần ghép active count với execution time, thread state, CPU utilization và downstream latency.

## 4. Gauge, counter và histogram

Metric phải dùng đúng loại:

- **Gauge:** giá trị có thể tăng hoặc giảm, như queue depth, active workers, in-flight tasks và remaining capacity.
- **Counter:** số tích lũy chỉ tăng, như submitted, succeeded, failed, rejected và cancelled.
- **Histogram:** phân phối thời gian hoặc kích thước, như queue wait, execution time, batch size và end-to-end latency.

Ví dụ tên metric theo một quy ước:

| Metric name | Type | Ý nghĩa |
| --- | --- | --- |
| dataflow_executor_queue_depth | Gauge | Task đang chờ |
| dataflow_executor_active_workers | Gauge | Worker đang bận |
| dataflow_executor_in_flight_estimate | Gauge | Queue + active snapshot |
| dataflow_executor_queue_capacity | Gauge | Sức chứa queue |
| dataflow_executor_submitted_total | Counter | Lượt submit |
| dataflow_executor_succeeded_total | Counter | Task chạy xong bình thường |
| dataflow_executor_failed_total | Counter | Task thất bại |
| dataflow_executor_cancelled_total | Counter | Cancellation được quan sát |
| dataflow_executor_rejected_total | Counter | Task bị từ chối |
| dataflow_executor_finished_total | Counter | Task đã đi qua execution terminal path |
| dataflow_executor_queue_wait_seconds | Histogram | Thời gian chờ |
| dataflow_executor_execution_seconds | Histogram | Thời gian thực thi |

### 4.1. Vì sao không chỉ dùng average?

Average queue wait có thể che giấu một nhóm request rất chậm. Ví dụ 99% task chờ 2 ms nhưng 1% chờ 3 giây; average vẫn có thể trông chấp nhận được.

Nên quan sát p50, p90, p95 và p99 theo SLA. Histogram cho phép tính quantile ở tầng metrics backend và so sánh giữa worker pool hoặc stage.

### 4.2. Định nghĩa counter nhất quán

Cần xác định các counter có chồng lấn hay không. Một cách định nghĩa rõ:

- succeeded_total: task chạy xong bình thường.
- failed_total: task chạy nhưng ném lỗi.
- cancelled_total: task bị hủy theo cơ chế được instrument.
- rejected_total: task không được nhận.
- submitted_total: mọi lần submit, kể cả lần bị reject.
- finished_total: task đã đi qua execution terminal path; gồm success, failure và cancellation được quan sát sau khi worker lấy task.

Trong cách định nghĩa này, failed/cancelled là các nhóm riêng và cũng nằm trong finished_total. Không được lấy submitted trừ succeeded để suy ra in-flight nếu chưa xử lý rejected, failed, cancelled và các task đã bị remove. Cần giữ semantics nhất quán giữa các metric.

## 5. Little’s Law: liên hệ số task và thời gian

Little’s Law mô tả quan hệ giữa số phần tử trung bình trong một hệ thống ổn định, throughput trung bình và thời gian trung bình:

\[
L = \lambda W
\]

Trong đó:
- L: số công việc trung bình trong hệ thống.
- \(\lambda\): throughput, số công việc hoàn tất mỗi giây.
- W: thời gian trung bình một công việc ở trong hệ thống.

Nếu chỉ xét queue:

\[
L_q = \lambda W_q
\]

Trong đó Lq là queue depth trung bình và Wq là thời gian chờ trung bình trước khi bắt đầu.

Ví dụ, hệ thống hoàn tất trung bình 200 task/giây và một task chờ trung bình 0,25 giây. Queue depth trung bình xấp xỉ:

\[
L_q = 200 \times 0.25 = 50
\]

Đây là quan hệ trung bình trong điều kiện ổn định; không dùng một snapshot queue depth tức thời để suy ra thời gian chờ chính xác.

### 5.1. Khi hệ thống không ổn định

Nếu tốc độ đến liên tục cao hơn tốc độ xử lý, queue tăng theo thời gian và hệ thống chưa ở trạng thái ổn định. Little’s Law không phải công thức dự báo backlog tăng vô hạn; khi đó cần xem arrival rate, service rate, capacity và thời gian quan sát.

### 5.2. Utilization của worker pool

Với c worker và mỗi worker có service rate trung bình \(\mu\), capacity lý thuyết gần:

\[
Capacity \approx c \mu
\]

Nếu arrival rate \(\lambda\) tiến sát capacity, queue wait thường tăng nhanh. Khi \(\lambda\) vượt capacity trong một khoảng đủ dài, backlog sẽ tăng nếu không có backpressure, scale hoặc admission control.

Utilization cao không tự động là lỗi. Một pool CPU-bound có thể hoạt động hiệu quả ở mức sử dụng cao; điều đáng lo là queue wait, latency và rejection cùng tăng.

## 6. Đo queue depth trong ThreadPoolExecutor

ThreadPoolExecutor cung cấp các phương thức quan sát hữu ích:

- getQueue().size(): số Runnable hiện đang nằm trong queue.
- getQueue().remainingCapacity(): sức chứa còn lại với bounded queue.
- getActiveCount(): ước lượng số worker đang thực thi task.
- getPoolSize(): số worker hiện tại.
- getMaximumPoolSize(): giới hạn worker.
- getLargestPoolSize(): số worker lớn nhất từng được tạo.
- getTaskCount(): ước lượng tổng task đã được schedule.
- getCompletedTaskCount(): ước lượng tổng task đã hoàn tất.

Các giá trị này phù hợp để quan sát và chẩn đoán, không phải snapshot giao dịch nguyên tử. Trong lúc đọc, worker có thể lấy task, task mới có thể được submit hoặc queue thay đổi.

### 6.1. Ví dụ snapshot

~~~java
import java.util.concurrent.ThreadPoolExecutor;

record ExecutorSnapshot(
    int poolSize,
    int activeWorkers,
    int queueDepth,
    int queueRemainingCapacity,
    int maximumPoolSize,
    long taskCountEstimate,
    long finishedTaskCountEstimate,
    long inFlightEstimate
) {}

static ExecutorSnapshot snapshot(ThreadPoolExecutor executor) {
    int queueDepth = executor.getQueue().size();
    int active = executor.getActiveCount();

    return new ExecutorSnapshot(
        executor.getPoolSize(),
        active,
        queueDepth,
        executor.getQueue().remainingCapacity(),
        executor.getMaximumPoolSize(),
        executor.getTaskCount(),
        executor.getCompletedTaskCount(),
        (long) queueDepth + active
    );
}
~~~

inFlightEstimate là queue depth cộng active count. Hãy giữ tên estimate để nhắc người đọc đây là số đo gần đúng, không phải số đếm chính xác ở mọi thời điểm.

### 6.2. Queue bounded và queue unbounded

Với bounded queue, có thể tính occupancy ratio:

\[
QueueOccupancy = \frac{QueueDepth}{QueueCapacity}
\]

Ví dụ queue có capacity 1.000 và đang chứa 800 task thì occupancy là 80%.

Với unbounded queue, remainingCapacity thường rất lớn hoặc có semantics không hữu ích để cảnh báo. Khi đó cần theo dõi queue depth, tốc độ tăng, heap usage và thời gian chờ. Fixed thread pool của Executors dùng queue không giới hạn mặc định; nó có thể tích lũy backlog và gây memory pressure.

## 7. Instrument task wait time và execution time

Queue depth cho biết số lượng; wait time và execution time cho biết task đang mất thời gian ở đâu.

- Enqueue time: thời điểm task được đưa vào executor.
- Start time: thời điểm worker bắt đầu chạy.
- Finish time: thời điểm task kết thúc.

\[
QueueWait = StartTime - EnqueueTime
\]

\[
ExecutionTime = FinishTime - StartTime
\]

Dùng System.nanoTime() để đo khoảng thời gian trong cùng JVM. Không dùng currentTimeMillis() cho duration vì wall clock có thể bị điều chỉnh.

Một task có queue wait cao nhưng execution time thấp thường cho thấy thiếu capacity hoặc burst. Queue wait thấp nhưng execution time cao thường cho thấy task chậm, blocking I/O hoặc CPU work nặng.

### 7.1. Phân biệt queue wait và end-to-end latency

End-to-end latency có thể bao gồm:
- Thời gian nhận event.
- Chờ admission.
- Chờ executor.
- Thời gian xử lý.
- Chờ downstream.
- Retry.
- Commit/ack.
- Chờ kết quả được phát ra.

Không cộng các histogram không tương thích hoặc các khoảng đo bị chồng lấn. Tốt nhất là đo end-to-end trực tiếp theo correlation ID, đồng thời đo từng stage để phân rã latency.

## 8. Java 17: executor có metric queue wait và execution time

Ví dụ sau tạo bounded ThreadPoolExecutor, bọc task để ghi thời gian chờ và thời gian chạy, đếm submit/rejection/failure và đọc snapshot. RejectionPolicy dùng AbortPolicy để caller nhận biết task không được nhận.

~~~java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

final class MeasuredThreadPool extends ThreadPoolExecutor {
    private final LongAdder submitted = new LongAdder();
    private final LongAdder rejected = new LongAdder();
    private final LongAdder succeeded = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder cancelledObserved = new LongAdder();
    private final LongAdder queueWaitNanos = new LongAdder();
    private final LongAdder executionNanos = new LongAdder();

    MeasuredThreadPool(int workers, int queueCapacity) {
        super(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            Executors.defaultThreadFactory(),
            new ThreadPoolExecutor.AbortPolicy()
        );

        if (workers < 1 || queueCapacity < 1) {
            throw new IllegalArgumentException(
                "workers and queueCapacity must be positive"
            );
        }
    }

    @Override
    public void execute(Runnable command) {
        Objects.requireNonNull(command);
        submitted.increment();

        TimedTask timed = new TimedTask(
            command,
            System.nanoTime(),
            queueWaitNanos,
            executionNanos
        );

        try {
            super.execute(timed);
        } catch (RejectedExecutionException rejectedTask) {
            rejected.increment();
            throw rejectedTask;
        }
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        Throwable failure = error;
        boolean wasCancelled = false;

        if (failure == null
                && task instanceof TimedTask timed
                && timed.delegate instanceof Future<?> future
                && future.isDone()) {
            try {
                future.get();
            } catch (ExecutionException executionFailure) {
                failure = executionFailure.getCause();
            } catch (CancellationException cancelled) {
                cancelledObserved.increment();
                wasCancelled = true;
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        if (failure != null) {
            failed.increment();
        } else if (!wasCancelled) {
            succeeded.increment();
        }

        super.afterExecute(task, error);
    }

    Snapshot snapshotMetrics() {
        int queueDepth = getQueue().size();
        int active = getActiveCount();

        return new Snapshot(
            submitted.sum(),
            rejected.sum(),
            succeeded.sum(),
            failed.sum(),
            cancelledObserved.sum(),
            queueDepth,
            active,
            getPoolSize(),
            getMaximumPoolSize(),
            getQueue().remainingCapacity(),
            (long) queueDepth + active,
            queueWaitNanos.sum(),
            executionNanos.sum(),
            getCompletedTaskCount()
        );
    }

    record Snapshot(
        long submittedAttempts,
        long rejected,
        long succeeded,
        long failed,
        long cancelledObserved,
        int queueDepth,
        int activeWorkers,
        int poolSize,
        int maximumPoolSize,
        int queueRemainingCapacity,
        long inFlightEstimate,
        long totalQueueWaitNanos,
        long totalExecutionNanos,
        long finishedTaskCountEstimate
    ) {}

    private static final class TimedTask implements Runnable {
        private final Runnable delegate;
        private final long enqueuedAt;
        private final LongAdder queueWait;
        private final LongAdder executionTime;

        private TimedTask(
                Runnable delegate,
                long enqueuedAt,
                LongAdder queueWait,
                LongAdder executionTime) {
            this.delegate = delegate;
            this.enqueuedAt = enqueuedAt;
            this.queueWait = queueWait;
            this.executionTime = executionTime;
        }

        @Override
        public void run() {
            long startedAt = System.nanoTime();
            queueWait.add(startedAt - enqueuedAt);

            try {
                delegate.run();
            } finally {
                executionTime.add(System.nanoTime() - startedAt);
            }
        }
    }
}
~~~

Sử dụng:

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

class PoolExample {
    private static void process(int taskId) {
        // Replace with the actual task body.
    }

    private static void shutdown(ThreadPoolExecutor pool)
            throws InterruptedException {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        MeasuredThreadPool pool = new MeasuredThreadPool(4, 128);
        CountDownLatch releaseWorkers = new CountDownLatch(1);

        try {
            try {
                for (int i = 0; i < 500; i++) {
                    final int taskId = i;
                    pool.execute(() -> {
                        try {
                            releaseWorkers.await();
                            process(taskId);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(interrupted);
                        }
                    });
                }
            } catch (RejectedExecutionException overloaded) {
                System.err.println("Executor capacity reached");
            }

            MeasuredThreadPool.Snapshot metrics = pool.snapshotMetrics();
            System.out.println("queueDepth=" + metrics.queueDepth());
            System.out.println("activeWorkers=" + metrics.activeWorkers());
            System.out.println("inFlightEstimate=" + metrics.inFlightEstimate());
            System.out.println("rejected=" + metrics.rejected());
        } finally {
            releaseWorkers.countDown();
            shutdown(pool);
        }
    }
}
~~~

Đây là instrumentation minh họa. Với production:
- Export queue depth, active workers, remaining capacity và các counter qua Micrometer/Prometheus hoặc hệ thống metric đang dùng.
- Dùng histogram để ghi phân phối queue wait và execution time; tổng nanoseconds trong ví dụ chỉ đủ cho tổng/average khi ghép với số mẫu.
- Nếu task bị remove hoặc cancel khi còn trong queue, cần instrument đường remove/cancel đó để cập nhật metric tương ứng.
- Nếu dùng CallerRunsPolicy, task có thể chạy trên caller mà không đi qua beforeExecute/afterExecute; cần đo riêng trường hợp này. Ví dụ chọn AbortPolicy để rejection quan sát được.
- Snapshot từ queue size và active count là gần đúng; LongAdder cũng không tạo snapshot nguyên tử.
- Future bị cancel khi còn nằm trong queue có thể chưa đi qua afterExecute; cancelledObserved trong ví dụ không đại diện mọi cancellation.
- getCompletedTaskCount() được đổi tên trong Snapshot thành finishedTaskCountEstimate vì JDK đếm task đã kết thúc thực thi, kể cả task thất bại; nó không phải bộ đếm success-only.
- finishedTaskCountEstimate có thể cập nhật sau succeeded/failed vì ThreadPoolExecutor tăng completed count sau khi afterExecute trả về; các trường trong snapshot không phải một transaction nguyên tử.

## 9. Đo active và in-flight ở tầng nghiệp vụ

Executor active count chỉ đo worker đang chạy Runnable. Một logical operation có thể sống lâu hơn một Runnable:
- Callback khởi chạy HTTP request rồi trả về.
- CompletableFuture chờ một stage từ client async.
- Reactive subscription đang có demand nhưng không có callback chạy.
- Event đang chờ ack hoặc transaction commit.

Nếu cần đo logical in-flight, đặt counter tại boundary nghiệp vụ:

~~~java
import java.util.concurrent.atomic.LongAdder;

final class OperationMetrics {
    private final LongAdder started = new LongAdder();
    private final LongAdder succeeded = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder inFlight = new LongAdder();

    void begin() {
        started.increment();
        inFlight.increment();
    }

    void success() {
        succeeded.increment();
        inFlight.decrement();
    }

    void failure() {
        failed.increment();
        inFlight.decrement();
    }

    long inFlightEstimate() {
        return inFlight.sum();
    }
}
~~~

Đoạn code chỉ minh họa lifecycle đơn giản. Mỗi operation phải gọi đúng một terminal method. Nếu có cancellation, timeout, retry hoặc callback cạnh tranh, cần bảo đảm chỉ một nhánh terminal được ghi nhận bằng atomic state/once guard. Nếu retry là attempt mới của cùng logical operation, hãy tách logical operation count và attempt count.

### 9.1. Không đếm một task nhiều lần

Nếu cùng một operation được đo ở executor, stage, HTTP client và sink, không cộng tất cả các gauge lại để ra một in-flight tổng. Mỗi metric phải có scope rõ:
- Executor task in-flight.
- HTTP request in-flight.
- Logical pipeline event in-flight.
- Sink commit in-flight.

Chúng có thể là các góc nhìn chồng lấn của cùng một công việc.

## 10. Đo ForkJoinPool và CompletableFuture

ForkJoinPool có mô hình work-stealing nên các chỉ số khác ThreadPoolExecutor:

| API | Ý nghĩa |
| --- | --- |
| getPoolSize() | Số worker hiện có |
| getActiveThreadCount() | Ước lượng worker đang hoạt động |
| getRunningThreadCount() | Ước lượng worker đang thực thi và chưa bị block |
| getQueuedTaskCount() | Ước lượng task trong các worker queue |
| getQueuedSubmissionCount() | Ước lượng submission từ bên ngoài đang chờ |
| getStealCount() | Số task được worker lấy từ queue worker khác |

Các chỉ số này là ước lượng phục vụ monitoring. Không cộng queue task và queued submission nếu semantics của hệ thống đã tính trùng hoặc không cùng phạm vi.

Với CompletableFuture không có một API chuẩn để hỏi tổng số future đang pending trong JVM. Hãy instrument tại điểm tạo và kết thúc operation, đồng thời quan sát executor thực thi các callback.

### 10.1. Common pool

Có thể lấy ForkJoinPool.commonPool() để quan sát common pool. Nếu queue hoặc queued submissions tăng, active worker chạm giới hạn và completion latency tăng, cần kiểm tra:
- Callback có blocking không?
- Có gọi join/get trong worker không?
- Có tác vụ CPU quá nặng không?
- Có nhiều thư viện dùng chung pool không?
- Có nested parallelism không?

Không suy ra queue depth bằng số future chưa hoàn tất. Một future pending có thể đang chờ network, timer hoặc một stage chưa được schedule.

## 11. Đo SubmissionPublisher và Reactive Streams

Trong Reactive Streams, queue depth có thể nằm trong buffer của publisher hoặc processor. Subscriber demand thể hiện khả năng nhận thêm dữ liệu, nhưng demand không nhất thiết bằng số item đang nằm trong buffer.

SubmissionPublisher cung cấp các quan sát ước lượng:
- estimateMaximumLag(): độ trễ backlog lớn nhất ước lượng giữa các subscriber.
- estimateMinimumDemand(): demand nhỏ nhất ước lượng của các subscriber.
- getNumberOfSubscribers(): số subscriber hiện tại.
- isClosed(): trạng thái publisher.

Các giá trị lag/demand là ước lượng, không phải API đọc chính xác từng buffer. Nếu cần metric per-subscriber hoặc per-stage, cần instrument publisher/processor riêng.

### 11.1. Queue depth và demand trả lời câu hỏi khác nhau

- Queue depth: có bao nhiêu item đang chờ được giao/được xử lý?
- Demand: subscriber đã yêu cầu nhận bao nhiêu item nữa?
- In-flight: bao nhiêu item đã được giao nhưng chưa hoàn tất xử lý theo boundary của ứng dụng?

Subscriber có thể request Long.MAX_VALUE nhưng vẫn xử lý chậm; demand lớn không có nghĩa throughput cao. Ngược lại, demand bằng 0 có thể là subscriber chủ động tạm ngừng nhận dữ liệu chứ không phải lỗi.

### 11.2. Backpressure và buffer saturation

Nếu producer liên tục nhanh hơn subscriber:
- Buffer tăng.
- Lag tăng.
- Producer có thể bị block nếu dùng submit.
- Offer có thể drop theo policy.
- Memory pressure tăng nếu buffer không được giới hạn.

Theo dõi cả lag, demand, submit duration và drop/reject count. Chỉ nhìn queue depth không cho biết publisher đang áp dụng backpressure đúng hay đang âm thầm mất dữ liệu.

## 12. Queue trong pipeline phân tán

Trong hệ thống nhiều worker, mỗi worker có queue riêng. Một metric toàn pipeline có thể che giấu một partition bị nghẽn.

Nên đo theo các cấp:
- Pipeline/job.
- Stage/operator.
- Worker hoặc worker pool.
- Partition/key group.
- Source/sink connector.
- Subscriber hoặc downstream endpoint.

~~~mermaid
flowchart TD
    P["Pipeline metrics"] --> S1["Stage A"]
    P --> S2["Stage B"]
    P --> S3["Stage C"]
    S1 --> W1["Worker 1<br/>queue + active"]
    S1 --> W2["Worker 2<br/>queue + active"]
    S2 --> W3["Worker 3<br/>queue + active"]
    S3 --> K["Sink backlog / latency"]
~~~

### 12.1. Tổng và max có ý nghĩa khác nhau

- Sum queue depth cho biết tổng backlog quan sát được.
- Max queue depth cho biết worker/partition nóng nhất.
- p95/p99 queue wait cho biết tail latency.
- Per-partition lag giúp tìm hot key hoặc phân phối lệch.

Một worker có queue depth rất cao có thể bị che bởi nhiều worker rảnh nếu chỉ xem average. Dashboard nên có max và phân phối, không chỉ mean.

### 12.2. Đừng nhầm queue local với broker lag

Consumer lag trong Kafka/Pub/Sub hoặc broker là lượng dữ liệu chưa được consumer xác nhận/đọc theo semantics của hệ thống. Nó khác queue nội bộ của worker. Một event có thể đang:
- Chờ trong broker.
- Đã được poll nhưng chờ executor.
- Đang chạy trong worker.
- Đang chờ sink.
- Đã ghi nhưng chưa ack/commit.

Nếu chỉ đo một trong các boundary, bạn có thể bỏ sót backlog nằm ở boundary khác.

## 13. Bounded queue, capacity và admission control

Queue hữu hạn bảo vệ memory và tạo điểm overload rõ ràng. Khi queue đầy, executor phải:
- Reject task.
- Chạy task trên caller nếu policy cho phép.
- Block producer nếu có cơ chế riêng.
- Drop task theo policy có chủ đích.

Mỗi lựa chọn ảnh hưởng latency và semantics.

| Chính sách | Tác động | Cần theo dõi |
| --- | --- | --- |
| Abort/reject | Caller nhận lỗi sớm | Rejected count, retry |
| Caller runs | Producer bị chậm vì tự chạy task | Caller execution time, request latency |
| Block submission | Áp dụng backpressure lên producer | Submit wait time |
| Drop newest/oldest | Mất một số task | Drop count, data loss policy |
| Unbounded queue | Ít reject nhưng backlog có thể tăng vô hạn | Queue growth, heap, queue wait |

Không chọn policy chỉ để làm metric rejected bằng 0. Nếu queue unbounded, rejected có thể bằng 0 trong khi latency và memory tăng tới khi process không còn hoạt động được.

### 13.1. Capacity không phải mục tiêu tối ưu hóa

Queue lớn giúp hấp thụ burst ngắn nhưng cũng làm task chờ lâu hơn. Queue nhỏ giúp phát hiện overload sớm nhưng có thể reject trong burst mà hệ thống vẫn có khả năng xử lý nếu được phép chờ.

Chọn capacity dựa trên:
- SLA latency.
- Kích thước task và memory footprint.
- Throughput trung bình và burst.
- Thời gian phục hồi khi downstream chậm.
- Retry policy và khả năng chịu tải của downstream.

## 14. Đọc các mẫu metric để tìm bottleneck

| Quan sát | Khả năng nguyên nhân | Bước kiểm tra |
| --- | --- | --- |
| Queue tăng, active = max, CPU cao | CPU-bound hoặc worker thiếu | Profile CPU, kiểm tra parallelism |
| Queue tăng, active = max, CPU thấp | Worker block I/O/lock | Thread dump, downstream latency |
| Queue tăng, active thấp | Worker không được schedule, pool bị pause hoặc task admission sai | Kiểm tra executor lifecycle và task state |
| Queue thấp, active cao, execution time tăng | Task xử lý chậm | Profile stage, I/O, lock |
| Queue thấp, active thấp, source lag cao | Source/consumer hoặc admission bottleneck | Kiểm tra poll, fetch và connector |
| Queue thấp, active thấp, end-to-end latency cao | Chờ network, timer, remote future hoặc stage ngoài executor | Distributed trace và dependency latency |
| Rejection tăng | Capacity hoặc queue đã đầy, executor shutdown | Kiểm tra queue occupancy và lifecycle |
| Average ổn, p99 tăng | Một nhóm task/partition bị chậm | Per-key/partition histogram |
| Queue tăng ở một worker | Hot key hoặc skew | Kiểm tra partition distribution |
| Completed tăng nhưng output không tăng | Filter/drop/retry hoặc sink semantics | Đếm accepted/emitted/filtered/failed |
| Active thấp, in-flight nghiệp vụ cao | Nhiều operation đang chờ async I/O | Theo dõi HTTP/database request |

Không kết luận chỉ từ một metric. Ví dụ active = max và CPU thấp có thể do blocking I/O, nhưng cũng có thể do worker chờ lock hoặc rate limiter. Thread dump và trace giúp xác nhận.

## 15. Dashboard nên có gì?

Một dashboard executor tối thiểu nên hiển thị:

1. Queue depth hiện tại và capacity.
2. Queue occupancy ratio.
3. Active workers và maximum workers.
4. In-flight estimate.
5. Submission rate và completion rate.
6. Rejection/failure rate.
7. Queue wait p50/p95/p99.
8. Execution time p50/p95/p99.
9. End-to-end latency.
10. CPU, heap và GC.
11. Downstream request in-flight và latency.

~~~mermaid
flowchart TD
    Q["Queue depth / occupancy"] --> D["Executor saturation"]
    A["Active workers"] --> D
    W["Queue wait p95/p99"] --> L["Latency"]
    E["Execution time"] --> L
    R["Reject / fail rate"] --> O["Overload signal"]
    D --> O
    L --> O
~~~

Đối với pipeline phân tán, thêm backlog/lag của source, shuffle bytes, worker count, per-stage throughput và sink throttling.

### 15.1. Alert theo xu hướng và thời gian duy trì

Alert hữu ích thường kết hợp:
- Queue occupancy cao trong một khoảng thời gian.
- Queue depth tăng liên tục.
- Queue wait p95/p99 vượt SLA.
- Rejection rate lớn hơn 0 hoặc tăng bất thường.
- Completion rate thấp hơn arrival rate kéo dài.
- Source lag tăng.
- Active worker saturation cùng latency tăng.

Một burst ngắn có thể được xử lý bình thường. Alert ngay khi queue depth khác 0 thường tạo noise. Dùng cửa sổ thời gian, rate và duration để phát hiện nghẽn bền vững.

## 16. Tracing và correlation

Metric cho biết mức độ và xu hướng; trace cho biết một event cụ thể đi qua stage nào và chờ ở đâu.

Gắn correlation/trace ID xuyên suốt:
- Source receive.
- Queue enqueue.
- Worker start.
- Transform execution.
- Async request start/end.
- Sink write.
- Ack/commit.

Có thể ghi queue wait và execution time thành span/event hoặc attribute. Không đưa event ID, user ID hoặc key có cardinality rất cao thành metric label; chúng phù hợp hơn với trace/log có kiểm soát.

### 16.1. Tránh high-cardinality labels

Metric label nên dùng các chiều ổn định:
- service.
- pipeline.
- stage.
- executor pool.
- region.
- worker class.

Tránh label theo taskId, orderId, customerId hoặc traceId. Mỗi giá trị mới có thể tạo thêm time series, làm hệ thống monitoring tốn bộ nhớ và khó truy vấn.

## 17. Kiểm thử instrumentation và metric

Metric cũng có thể sai. Nên kiểm thử:
- Task được submit thành công làm submitted tăng.
- Queue depth tăng khi task chờ worker.
- Active count tăng khi task bắt đầu.
- Queue depth giảm khi worker lấy task.
- Completed/failure counter tăng đúng terminal outcome.
- Rejection counter tăng khi queue đầy.
- Cancellation được ghi nhận theo đúng semantics.
- Queue wait và execution duration không âm.
- Snapshot có thể dao động nhẹ nhưng không được dùng như invariant nguyên tử.
- Shutdown không để task queued bị bỏ mà metric vẫn báo pending vô hạn.

### 17.1. Controlled executor

Dùng CountDownLatch để giữ task đầu tiên đang chạy, submit thêm task để lấp queue, sau đó đọc snapshot. Khi release latch, xác nhận queue giảm và completed tăng.

Không dùng Thread.sleep để đoán task đã vào queue. Dùng latch, barrier hoặc test hook để kiểm soát trạng thái.

### 17.2. Load test

Load test nên thay đổi:
- Arrival rate.
- Task duration.
- Worker count.
- Queue capacity.
- Downstream latency.
- Tỷ lệ lỗi/retry.
- Phân phối key.

Quan sát thời điểm queue bắt đầu tăng, p95 wait vượt SLA và rejection xuất hiện. Đây là cơ sở chọn capacity và admission policy.

## 18. Lỗi quan sát thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ đo queue depth | Không thấy worker đang block hoặc xử lý chậm | Đo active, wait và execution |
| Gọi queue + active là con số chính xác | Các snapshot không nguyên tử | Gắn nhãn estimate |
| Queue unbounded nhưng chỉ alert reject | Reject có thể không xuất hiện trước memory pressure | Alert queue growth, wait và heap |
| Đếm submit là accepted | Task có thể bị reject | Tách attempt, accepted và rejected |
| In-flight = submitted - completed | Bỏ qua reject, fail, cancel và remove | Định nghĩa lifecycle đầy đủ |
| Đếm logical event cùng executor task | Một operation có thể tạo nhiều task | Tách scope metric |
| Chỉ xem average | Che giấu tail latency và hot partition | Histogram và per-stage/per-partition |
| Cộng queue của mọi tầng | Có thể đếm cùng event nhiều lần | Đặt boundary và ownership rõ |
| Alert queue khác 0 | Burst ngắn cũng kích hoạt | Dùng duration, rate và SLA |
| Gắn taskId vào metric label | Tạo high cardinality | Dùng trace/log cho ID chi tiết |
| CPU thấp được xem là pool rảnh | Worker có thể block | Thread dump và downstream trace |
| Cancel không cập nhật in-flight | Task queued có thể bị remove trước khi chạy | Instrument cancellation/removal path |

## 19. Bài tập thực hành

Một service xử lý event đơn hàng có:
- 8 worker I/O.
- Queue capacity 500.
- Một stage CPU dùng 4 worker.
- Mỗi event gọi một API bên ngoài rồi ghi database.
- Arrival rate trung bình 300 event/giây.
- Khi API chậm, queue I/O tăng nhanh và p95 latency vượt SLA.

Hãy thực hiện:

1. Xác định các metric gauge, counter và histogram cần thu thập.
2. Định nghĩa queue depth, active tasks và in-flight ở cả executor lẫn logical event.
3. Giải thích vì sao queue depth bằng 0 không chứng minh service không bị nghẽn.
4. Tính queue occupancy khi queue chứa 375 task.
5. Dùng Little’s Law ước lượng queue wait trung bình nếu queue depth trung bình là 150 và throughput là 300 task/giây.
6. Phân biệt trường hợp active workers = 8, CPU cao và active workers = 8, CPU thấp.
7. Đề xuất metric riêng cho API in-flight, API latency và database write latency.
8. Xác định khi nào bounded queue reject và khi nào nên áp dụng backpressure lên producer.
9. Thiết kế alert cho queue growth, p95 wait, rejection và source lag.
10. Mô tả test dùng CountDownLatch để xác minh queue depth và active count.
11. Giải thích vì sao không thể suy ra chính xác in-flight bằng submitted trừ completed nếu chưa xử lý rejected/cancelled.
12. Đề xuất dashboard phân biệt bottleneck ở I/O executor, CPU stage và sink.

### Gợi ý đối chiếu

- Queue occupancy = 375/500 = 75%.
- Theo Little’s Law, Wq = Lq/λ = 150/300 = 0,5 giây, với giả định số liệu trung bình thuộc cùng một boundary và hệ thống ổn định.
- Active 8, CPU cao gợi ý CPU work hoặc worker capacity; active 8, CPU thấp gợi ý blocking I/O/lock hoặc chờ downstream.
- In-flight logical event phải theo dõi từ lúc nhận đến lúc terminal outcome, không đồng nhất với Runnable đang chạy.
- Rejected/cancelled/removed tasks phải được tách trong lifecycle counter.
- Alert cần có thời gian duy trì và liên hệ với latency/SLA, không chỉ queue snapshot.
- CountDownLatch kiểm soát worker đầu tiên để các task tiếp theo nằm trong queue có thể quan sát được.

## 20. Ghi nhớ

- Queue depth là số task đang chờ; active tasks là task đang thực thi; in-flight thường gồm cả hai nhưng phải xác định boundary.
- Queue depth và active count của ThreadPoolExecutor là snapshot gần đúng, không phải transaction nguyên tử.
- Dùng gauge cho queue/active/in-flight, counter cho submitted/completed/failed/rejected và histogram cho wait/execution/latency.
- Queue wait time giúp phân biệt task chờ lâu với task thực thi lâu.
- Little’s Law liên hệ số phần tử trung bình, throughput và thời gian trong hệ thống khi hệ thống ổn định.
- Bounded queue bảo vệ memory và tạo điểm overload rõ; unbounded queue có thể tích lũy backlog.
- ForkJoinPool, CompletableFuture và SubmissionPublisher có các chỉ số riêng; không suy ra pending future từ queue depth.
- Queue local khác broker lag, async request in-flight và state/window backlog.
- Quan sát per-stage/per-worker/per-partition để tìm hot key và bottleneck.
- Dashboard cần queue, active, throughput, wait, execution, rejection, source lag và downstream latency.
- Alert nên dựa vào xu hướng kéo dài và SLA, tránh cảnh báo chỉ vì queue khác 0.
- Metric cần định nghĩa lifecycle, scope và cardinality rõ ràng để không đếm trùng hoặc gây sai lệch.

Khi chẩn đoán một dataflow pipeline, hãy trả lời ba câu hỏi: **công việc đang chờ ở đâu, worker đang làm gì và mỗi task mất bao lâu ở từng boundary**. Queue depth, active/in-flight count, queue wait và execution time khi được đo nhất quán sẽ giúp xác định đúng bottleneck và chọn biện pháp xử lý phù hợp.
