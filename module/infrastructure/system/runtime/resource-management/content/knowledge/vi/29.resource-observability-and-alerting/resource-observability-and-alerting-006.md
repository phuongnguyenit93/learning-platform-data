# Đo executor queue, task age và số lần từ chối tác vụ

## 1. Vì sao cần đo executor queue?

Executor nhận task từ producer và phân phối cho worker thực thi. Khi producer gửi việc nhanh hơn tốc độ worker hoàn tất, task tích lũy trong queue. Nếu queue không giới hạn, nó có thể giữ lượng lớn Runnable, callback, payload và request context, làm heap tăng. Nếu queue bounded, hệ thống cuối cùng phải từ chối task hoặc tạo backpressure.

Ba nhóm metric quan trọng trả lời ba câu hỏi:
- **Queue depth/capacity:** còn bao nhiêu task đang chờ và queue còn bao nhiêu chỗ?
- **Task age/wait time:** task đã chờ bao lâu và task mới sẽ phải đợi bao lâu?
- **Rejection count/rate:** có bao nhiêu lần executor không nhận task vì đã hết capacity hoặc executor không còn nhận việc?

Các metric này cần được xem cùng active worker, completion rate, processing time, timeout, CPU, heap và downstream pool. Queue depth thấp không chứng minh executor khỏe nếu task cũ bị kẹt; rejection cao không tự động có nghĩa cần tăng thread; queue utilization cao trong một burst ngắn cũng không giống backlog tăng liên tục.

Trong module RUNTIME_RESOURCE_MANAGEMENT, executor queue là một phần của memory và concurrency budget. Bài này tập trung vào cách định nghĩa, instrument, đọc và cảnh báo queue depth, task age và rejected task trong JVM service.

## 2. Vòng đời task trong executor

Một task thường đi qua các trạng thái:

    SUBMITTED
       |
       | accepted by executor
       v
    QUEUED
       |
       | worker takes task
       v
    RUNNING
       |
       +---- success ----> COMPLETED
       |
       +---- failure ----> FAILED
       |
       +---- timeout/cancel -> CANCELLED
       |
       +---- executor rejects before acceptance -> REJECTED

Cần phân biệt:
- Submitted: producer gọi submit/execute.
- Accepted: executor nhận task theo contract.
- Queued: task đang chờ worker.
- Running/active: worker đang thực thi.
- Completed: task đã kết thúc, có thể success hoặc failure.
- Cancelled: task bị hủy theo semantics của Future/task.
- Rejected: executor không nhận task.

Không tính một task bị reject vào queue depth. Không tính task running là queued. Không coi Future được tạo thành công là bằng chứng task đã được executor nhận hoặc hoàn tất.

### 2.1. Một task có thể rời queue mà chưa hoàn tất

Khi worker lấy task, queue depth giảm nhưng active count tăng. Nếu task sau đó block trên database connection, task không còn trong queue nhưng vẫn giữ worker và có thể giữ request context, socket hoặc buffer.

Vì vậy, queue depth một mình không cho biết tổng công việc outstanding. Theo dõi cả active count và task completion/failure.

## 3. Queue depth: số task đang chờ

Queue depth là số item hiện đang nằm trong work queue. Với Java ThreadPoolExecutor, có thể đọc:

    executor.getQueue().size()

Đây là snapshot, không phải counter tích lũy. Nó có thể thay đổi ngay sau khi đọc vì worker đang lấy task hoặc producer đang submit task.

Queue depth giúp:
- Nhận diện backlog.
- Xem burst và tốc độ tích lũy.
- Ước lượng số task đang giữ heap.
- Kiểm tra executor có theo kịp producer không.
- Kích hoạt admission control hoặc backpressure.

Không dùng một snapshot để kết luận hệ thống đang quá tải kéo dài. Ghi time series và đối chiếu arrival/completion rate, task age và rejection rate.

### 3.1. Queue depth không bằng outstanding task count

Với executor:
- Queue depth: task đang chờ.
- Active count: task đang chạy.
- Outstanding accepted: queued + running, cộng các trạng thái khác nếu implementation có.
- Completed count: số task đã hoàn tất theo counter của executor.
- Rejected count: task không được nhận.

Nếu dashboard hiển thị "pending tasks", ghi rõ nó có tính task đang chạy hay chỉ queue entries.

### 3.2. Queue size có thể không chính xác tuyệt đối

`getQueue().size()` thường là snapshot của concurrent queue. Nó hữu ích cho monitoring, nhưng không nên dùng làm cơ chế đồng bộ hoặc quyết định admission kiểu check-then-submit:

    if (executor.getQueue().size() < limit) {
        executor.execute(task);
    }

Producer khác có thể submit cùng lúc sau phép kiểm tra và vượt giới hạn. Hãy để bounded queue và executor rejection policy thực hiện admission một cách atomic theo contract.

## 4. Queue capacity và utilization

Queue capacity là số task tối đa queue có thể giữ nếu queue bounded. Queue utilization:

    queue utilization = queue depth / queue capacity

Ví dụ queue capacity 500 và depth 400 thì utilization là 80%.

Utilization giúp chuẩn hóa giữa các executor có capacity khác nhau. Tuy nhiên, với queue unbounded, capacity có thể không xác định hoặc không có ý nghĩa thực tế; không hiển thị utilization giả bằng cách chia cho một con số tùy ý.

Nên theo dõi:
- Current depth.
- Configured capacity.
- Remaining capacity.
- Utilization percentage.
- High-water mark.
- Thời gian queue ở trên ngưỡng.

### 4.1. Remaining capacity

Với queue bounded, `remainingCapacity()` cho biết số slot còn lại tại thời điểm đọc. Nó cũng là snapshot, không phải reservation cho producer tiếp theo.

Một queue có remaining capacity bằng 0 cho thấy không thể nhận thêm task ngay lúc đó, nhưng worker có thể lấy task ngay sau đó. Metric nên dùng để quan sát xu hướng và alert, không thay cho thao tác submit/rejection thật.

### 4.2. Unbounded queue

LinkedBlockingQueue mặc định có thể được tạo với capacity rất lớn nếu không truyền capacity rõ ràng. Với ThreadPoolExecutor, queue unbounded có thể khiến pool giữ số worker gần corePoolSize trong khi queue tiếp tục tăng.

Thread count ổn định không đồng nghĩa memory ổn định. Nếu mỗi task giữ object graph lớn, queue unbounded có thể gây OOM trước khi executor tạo thêm worker.

## 5. Task age và queue wait time

Task age thường được đo từ thời điểm task được enqueue tới thời điểm hiện tại:

    queued task age = now - enqueue timestamp

Queue wait time là thời gian thực tế task nằm trong queue:

    queue wait = worker start time - enqueue time

Hai metric khác nhau:
- Age của task đang chờ là thời gian đã chờ tới hiện tại.
- Queue wait là thời gian cuối cùng khi task bắt đầu chạy.

Với task đang queued, chưa biết wait cuối cùng; hãy đo current age hoặc oldest age riêng. Không ghi queue wait bằng 0 khi task chưa được worker nhận.

### 5.1. Oldest task age

Oldest task age là tuổi của task cũ nhất đang chờ. Metric này thường phát hiện queue bị kẹt tốt hơn depth.

Ví dụ:
- Executor A depth 2.000, oldest age 100 ms: có thể là burst đang được xử lý.
- Executor B depth 20, oldest age 8 phút: có thể worker bị treo, task bị starvation hoặc một queue partition không được drain.

Theo dõi cả oldest age và phân phối wait p50/p95/p99. Một task cũ bất thường có thể làm oldest age cao trong khi phần lớn task vẫn nhanh; cần phân tích theo task class/priority nếu có.

### 5.2. Đo timestamp đúng boundary

Ghi enqueue timestamp ngay trước khi task được submit vào executor, và start timestamp tại đầu run()/call() khi worker thực sự bắt đầu logic nghiệp vụ.

Không dùng thời điểm tạo request hoặc lúc broker nhận message thay cho enqueue time của executor nếu giữa hai mốc còn có queue khác. Nếu task đi qua nhiều queue, instrument từng boundary để biết wait nằm ở đâu.

### 5.3. Clock source

Trong cùng JVM, dùng monotonic clock như `System.nanoTime()` để đo duration, tránh wall clock bị điều chỉnh. Không dùng nanoTime làm timestamp xuyên process hoặc lưu bền vững.

Nếu cần log timestamp để truy vết, lưu Instant.now()/UTC riêng. Metric duration nên tính bằng monotonic elapsed time.

## 6. Processing time và end-to-end latency

Task processing time đo thời gian worker thực thi sau khi bắt đầu:

    processing time = finish time - start time

End-to-end latency có thể bao gồm:
- Producer preparation.
- Submit/enqueue overhead.
- Queue wait.
- Processing time.
- Retry/backoff.
- Result delivery hoặc ack.

Đừng gộp processing time vào queue wait. Nếu queue wait thấp nhưng processing time tăng, bottleneck nằm ở task/dependency; nếu processing time ổn định nhưng wait tăng, executor capacity hoặc producer rate có thể là nguyên nhân.

Theo dõi histogram riêng cho queue wait và processing time, theo executor/task class có cardinality kiểm soát.

## 7. Rejection count: số task bị từ chối

Rejection xảy ra khi executor không nhận task theo policy. Với ThreadPoolExecutor, rejection handler được gọi khi:
- Executor đã shutdown.
- Worker/queue capacity không thể nhận thêm task theo scheduling rules.
- Bounded queue đã đầy và pool không thể mở rộng thêm worker.

Rejection count là counter tích lũy. Rejection rate là số lần reject trên một đơn vị thời gian:

    rejection rate = rejected tasks / second

Có thể thêm rejection ratio:

    rejection ratio = rejected / (accepted + rejected)

Chỉ tính cùng một boundary và cùng đơn vị task. Nếu producer retry submit nhiều lần, một logical task có thể tạo nhiều rejection attempt; phân biệt submission attempt với unique logical operation nếu cần.

### 7.1. Rejection policy ảnh hưởng metric

Các policy chuẩn của ThreadPoolExecutor:
- AbortPolicy: ném RejectedExecutionException.
- CallerRunsPolicy: chạy task trên thread submit nếu executor chưa shutdown; tạo backpressure nhưng có thể làm block caller.
- DiscardPolicy: bỏ task mới mà không báo lỗi trực tiếp.
- DiscardOldestPolicy: bỏ task ở đầu queue rồi thử submit task mới.

Metric rejected nên tăng khi handler được gọi, kể cả policy không ném exception. Nếu chỉ đếm RejectedExecutionException, DiscardPolicy và DiscardOldestPolicy có thể làm mất task mà dashboard không ghi nhận.

### 7.2. CallerRunsPolicy không phải lúc nào cũng an toàn

Nếu submitter là event loop, CallerRunsPolicy có thể chạy blocking task ngay trên event loop. Khi đó rejection làm latency tăng trên nhiều connection.

Gắn nhãn rejection reason và caller context nếu có thể. Với event-loop producer, ưu tiên reject/pause nhanh thay vì chạy task đồng bộ trên loop.

### 7.3. Rejection không đồng nghĩa lỗi hệ thống

Một queue bounded có thể reject có chủ đích để bảo vệ memory và downstream. Nếu rejection tăng trong burst ngắn nhưng SLO vẫn đạt, đó có thể là hành vi admission control đúng.

Cần đánh giá theo loại task:
- Task bắt buộc phải xử lý: reject phải được trả lại caller hoặc lưu durable.
- Task best-effort: có thể drop theo policy.
- Task có thể coalesce: gộp trigger mới với task đang chờ.
- Task đã hết deadline: reject/expire có thể đúng hơn là nhận vào queue.

## 8. Instrument ThreadPoolExecutor

ThreadPoolExecutor cung cấp một số counter/gauge:
- `getPoolSize()`: số worker hiện tại.
- `getActiveCount()`: số worker đang thực thi gần đúng.
- `getLargestPoolSize()`: số worker lớn nhất từng có.
- `getTaskCount()`: tổng task ước lượng đã được schedule để thực thi.
- `getCompletedTaskCount()`: task đã hoàn tất.
- `getQueue().size()`: queue depth snapshot.
- `getQueue().remainingCapacity()`: slot còn lại với bounded queue.
- `isShutdown()` và `isTerminated()`: lifecycle state.

Các giá trị như active count/task count là approximate hoặc cập nhật đồng thời; dùng để monitoring, không dùng như invariant chính xác cho business logic.

### 8.1. Rejection handler tùy chỉnh để đếm

Có thể wrap handler để tăng counter rồi chuyển tiếp policy:

    class CountingRejectionHandler
            implements RejectedExecutionHandler {
        private final RejectedExecutionHandler delegate;
        private final Counter rejected;

        CountingRejectionHandler(
                RejectedExecutionHandler delegate,
                Counter rejected) {
            this.delegate = delegate;
            this.rejected = rejected;
        }

        @Override
        public void rejectedExecution(
                Runnable task, ThreadPoolExecutor executor) {
            rejected.increment();
            delegate.rejectedExecution(task, executor);
        }
    }

Đoạn code minh họa cách đếm handler invocation. Metric cần gắn với đúng executor identity và rejection reason. Nếu delegate chạy CallerRunsPolicy, việc đếm rejection vẫn đúng dù task sau đó chạy trên caller thread.

### 8.2. Đếm accepted task

Có thể instrument producer trước submit và ghi kết quả accepted/rejected dựa trên API/policy. Cẩn thận: execute() có thể return bình thường với DiscardPolicy dù task đã bị drop, nên không thể chỉ dựa vào việc method không ném exception để kết luận accepted.

Muốn đo accepted chính xác, cần executor wrapper hoặc admission API có contract trả rõ ACCEPTED/REJECTED/COALESCED. Không suy diễn acceptance từ một lời gọi void.

### 8.3. Queue wait bằng task wrapper

Có thể ghi enqueue time trong wrapper và start time khi worker chạy:

    final class TimedTask implements Runnable {
        private final long enqueuedAt = System.nanoTime();
        private final Runnable delegate;
        private final Timer queueWait;

        TimedTask(Runnable delegate, Timer queueWait) {
            this.delegate = delegate;
            this.queueWait = queueWait;
        }

        @Override
        public void run() {
            queueWait.record(
                System.nanoTime() - enqueuedAt,
                TimeUnit.NANOSECONDS
            );
            delegate.run();
        }
    }

Trong code production, cần đảm bảo wrapper hoạt động đúng với FutureTask, periodic task, cancellation và task được decorate nhiều lần. Nếu task bị cancel trước start, nó không có queue wait completion; đo cancelled-before-start riêng hoặc dùng age gauge khi còn queued.

### 8.4. Oldest age không có sẵn cho mọi queue

ThreadPoolExecutor không cung cấp timestamp enqueue của phần tử đầu queue. Có thể:
- Dùng task wrapper có enqueue timestamp và instrument queue.
- Dùng custom BlockingQueue/task registry có tracking.
- Duy trì age structure đồng bộ với enqueue/dequeue/cancel.
- Lấy snapshot queue có kiểm soát để tìm timestamp nhỏ nhất.

Không scan queue quá thường xuyên nếu queue lớn; snapshot có thể tốn CPU và tạo contention. Với task age quan trọng, instrument lifecycle tại submit/start/cancel thường đáng tin hơn.

## 9. Instrument theo từng executor

Một ứng dụng có thể có nhiều executor:
- HTTP blocking I/O pool.
- CPU computation pool.
- Scheduler.
- Database async pool.
- Background maintenance pool.
- Per-tenant worker group.

Không gộp tất cả thành một queue metric toàn ứng dụng. Một executor bị kẹt có thể bị che bởi pool khác vẫn khỏe.

Mỗi executor nên có:
- Stable executor name.
- Workload class/dependency.
- Configured max threads.
- Queue type và capacity.
- Active/idle worker.
- Queue depth/utilization.
- Queue wait và processing histograms.
- Accepted/rejected/completed/failed/cancelled counts.
- Shutdown state.

Tên executor phải ổn định, không chứa request ID, user ID hoặc tên động được tạo cho mỗi task.

## 10. Metric types: gauge, counter và histogram

| Metric | Loại | Ý nghĩa |
|---|---|---|
| executor_queue_depth | Gauge | Số task đang chờ tại thời điểm scrape |
| executor_queue_capacity | Gauge | Capacity cấu hình hoặc giới hạn |
| executor_queue_utilization | Gauge | Depth chia capacity |
| executor_active_threads | Gauge | Worker đang active |
| executor_pool_size | Gauge | Worker hiện tại |
| executor_rejected_total | Counter | Tổng rejection handler invocation |
| executor_accepted_total | Counter | Tổng task được xác nhận nhận |
| executor_completed_total | Counter | Tổng task hoàn tất |
| executor_queue_wait_seconds | Histogram | Phân phối thời gian chờ |
| executor_task_duration_seconds | Histogram | Phân phối thời gian thực thi |
| executor_oldest_task_age_seconds | Gauge | Tuổi task đang chờ lâu nhất |

Gauge có thể tăng/giảm; counter chỉ tăng và reset khi process restart; histogram tổng hợp distribution theo bucket/count/sum. Đừng tính p99 từ average hoặc chỉ từ counter.

### 10.1. Counter reset

Khi process restart, counter local thường reset. Prometheus rate()/increase() xử lý counter reset theo time series nếu metric được export đúng kiểu counter. Không tự trừ hai snapshot mà bỏ qua restart.

### 10.2. Histogram buckets

Chọn bucket bao phủ latency budget thực tế. Ví dụ queue wait mục tiêu có thể từ vài mili giây tới vài giây; bucket cần đủ chi tiết quanh SLO boundary và có bucket cao hơn để nhìn task bị kẹt lâu.

Không tạo bucket quá nhiều vì mỗi label combination nhân số time series.

## 11. Label cardinality và metric hygiene

Metric label nên có tập giá trị hữu hạn:
- executor name.
- workload class.
- dependency name.
- priority class.
- result/rejection reason.
- region/instance theo hệ thống metrics.

Tránh label có giá trị không giới hạn:
- task ID.
- request ID.
- user ID.
- email.
- raw URL có path parameter.
- exception message.
- arbitrary tenant ID nếu số tenant rất lớn.

Thông tin chi tiết theo task nên nằm trong log/trace có sampling và access control. Metrics dùng để aggregate và alert.

### 11.1. Không tạo metric cho từng task

Một gauge hoặc timer riêng cho từng task có thể làm metrics backend tăng cardinality và memory. Ghi histogram theo executor/task class; task ID chỉ là trace attribute hoặc structured log field.

### 11.2. Không dùng executor object hash làm label

Object identity thay đổi sau restart và khó đọc. Đăng ký tên ổn định từ cấu hình, ví dụ `blocking-io`, `cpu-work`, `scheduler`. Nếu nhiều instance, instance label do metrics platform quản lý.

## 12. Đọc các metric cùng nhau

Một số pattern thường gặp:

| Quan sát | Diễn giải khả dĩ | Kiểm tra tiếp |
|---|---|---|
| Depth tăng, oldest age tăng, rejection tăng | Producer vượt throughput lâu dài | Arrival/completion rate, worker/dependency |
| Depth cao nhưng age thấp và completion cao | Burst đang được drain | Net growth, capacity headroom |
| Depth thấp nhưng oldest age cao | Một task bị kẹt hoặc starvation | Task type, queue ordering, worker state |
| Active threads = max, depth tăng | Pool bão hòa | Processing time, downstream wait |
| Active thấp, depth cao | Worker không lấy task hoặc task scheduling lỗi | Executor lifecycle, pause, lock |
| Rejection tăng nhưng depth không đầy | Executor shutdown hoặc policy/custom admission reject | isShutdown, rejection reason |
| Completed rate cao nhưng business progress thấp | Task fail/retry hoặc completion metric sai boundary | Failure count, retry, ack |
| Queue wait tăng, processing ổn định | Capacity/arrival mismatch | Producer rate, pool sizing |
| Processing tăng, queue wait tăng | Task hoặc downstream chậm | DB/HTTP latency, CPU, lock |
| Queue utilization thấp, rejection cao | Reject do shutdown/custom limit/other queue | Lifecycle, handler path |

Không tăng thread count ngay khi thấy depth cao. Nếu task đang chờ database connection, tăng worker có thể làm số waiter và memory tăng mà throughput không đổi.

## 13. Queue age và fairness

Oldest task age phát hiện task bị bỏ quên, nhưng không cho biết toàn bộ phân phối. Theo dõi thêm:
- p50/p95/p99 queue wait.
- Age theo priority/task class.
- Number of tasks vượt deadline.
- Longest in-flight task duration.
- Queue age theo partition nếu executor dùng shard.

Một task priority thấp có thể bị starvation nếu high-priority luôn đến. Tổng wait p95 vẫn đẹp nếu task low-priority chiếm tỷ lệ nhỏ. Cần fairness metric theo class hoặc age threshold riêng.

Không dùng task ID làm label. Có thể log top-N task age có sampling, hoặc export histogram theo class.

## 14. Alerting theo SLO và nhiều tín hiệu

Alert hữu ích cần chỉ rõ tác động và điều kiện kéo dài. Ví dụ:
- Queue utilization trên 80% trong 5 phút.
- Oldest task age vượt deadline 30 giây trong 3 phút.
- p95 queue wait vượt 500 ms trong 10 phút.
- Rejection rate vượt 1% trong 5 phút đối với task bắt buộc.
- Rejected total tăng đột biến sau deploy.
- Active threads chạm max cùng lúc queue depth tiếp tục tăng.
- Queue depth tăng liên tục vì arrival rate lớn hơn completion rate.
- Cancelled-before-start hoặc expired task tăng bất thường.

Các ngưỡng chỉ là ví dụ; đặt theo SLO, workload và deadline. Một executor best-effort có thể chấp nhận rejection, trong khi task thanh toán hoặc cập nhật trạng thái cần alert nghiêm ngặt hơn.

### 14.1. Alert theo tỷ lệ và số tuyệt đối

Nếu traffic rất thấp, một rejection có thể tạo tỷ lệ 100% nhưng không phải incident lớn. Kết hợp:
- Minimum request volume.
- Absolute rejected count.
- Rejection ratio.
- Duration/window.
- Task criticality.

Nếu traffic cao, rejection 0,1% có thể là hàng nghìn task; tỷ lệ nhỏ không có nghĩa tác động nhỏ.

### 14.2. Alert không chỉ theo queue depth

Queue depth cao nhưng drain nhanh có thể là burst bình thường. Oldest age hoặc p95 wait vượt deadline mới cho biết user-visible delay. Dùng depth như leading indicator, age/wait như impact signal và rejection như capacity boundary.

## 15. Dashboard executor

Một dashboard hữu ích có thể chia thành:

**Capacity**
- Queue depth, capacity, utilization, remaining slots.
- Active/max threads.
- Pool size/largest pool.
- Estimated retained queue bytes.

**Latency**
- Oldest queued task age.
- Queue wait p50/p95/p99.
- Processing duration p50/p95/p99.
- Longest in-flight duration.
- Deadline-expired-before-start count.

**Flow**
- Submitted/accepted/rejected rate.
- Started/completed/failed/cancelled rate.
- Net backlog growth.
- Retry attempts và retry exhaustion.

**Lifecycle**
- Executor running/shutdown/terminated.
- Worker creation/rejection.
- Cancelled task retention.
- Queue clear/purge count nếu có.

**Dependencies**
- DB/HTTP connection pool active/idle/pending.
- Downstream latency/error rate.
- CPU, GC pause, heap/RSS và thread count.

Dùng cùng time range và overlay deploy/incident marker để thấy thay đổi trước/sau release.

## 16. Capacity planning từ queue và task age

Trong steady state, Little's Law:

    L = lambda × W

Trong đó:
- L là số task trung bình trong queue/system boundary.
- lambda là throughput tương ứng.
- W là thời gian trung bình trong boundary.

Nếu chỉ xét queue, dùng queue depth trung bình và worker start throughput để ước lượng queue wait trung bình. Phải giữ cùng boundary và dùng average, không thay bằng p95.

Ví dụ queue có trung bình 120 task chờ và worker bắt đầu 40 task/giây:

    average queue wait ≈ 120 / 40 = 3 seconds

Đây không phải p95 hay deadline guarantee.

### 16.1. Arrival và completion rate

Backlog growth gần đúng:

    backlog growth = accepted arrival rate - completion rate

Nếu accepted rate 900 task/giây và completion 750 task/giây, queue tăng 150 task/giây. Với capacity còn 30.000 slot, hệ thống có thể chạm full sau khoảng 200 giây nếu rates giữ nguyên và không có task bị drop/cancel.

Ước lượng này cần điều chỉnh theo retry, task cost, rejection, priority và worker throughput biến động.

### 16.2. Memory budget của queue

Ước lượng:

    queue retained bytes ≈ queue depth × average retained bytes per task

Nếu 5.000 task giữ trung bình 40 KiB, queue giữ khoảng 200 MiB trước overhead. Dùng p95 retained size hoặc byte-weighted limit khi payload biến động mạnh.

Task wrapper có thể giữ toàn bộ request, security context, tracing baggage hoặc ByteBuffer; chỉ giữ dữ liệu cần thiết để worker tái tạo operation.

## 17. Rejection policy và business outcome

Metric rejection cần liên kết với contract của producer:
- Reject nhanh và trả 429/503.
- Pause producer/disable auto-read.
- Persist durable task rồi ack request.
- Drop best-effort task và ghi counter.
- Coalesce task cùng logical key.
- Chuyển sang fallback có giới hạn.

Không coi mọi rejection là task đã mất. Với AbortPolicy, caller có thể nhận exception; với DiscardPolicy, task có thể bị bỏ âm thầm; với CallerRunsPolicy, task có thể chạy đồng bộ. Instrument policy để biết kết quả thực tế.

Nếu task bắt buộc, producer phải biết task được accepted hay rejected. API execute() trả void nên wrapper/admission API cần cung cấp outcome rõ khi policy có thể drop hoặc caller-run.

## 18. Chẩn đoán rejection tăng

Khi rejection tăng:
1. Xác định executor nào và policy nào.
2. Kiểm tra executor còn RUNNING hay đã shutdown.
3. Xem queue depth, capacity, remaining capacity và high-water mark.
4. Xem active/max threads và worker utilization.
5. So sánh accepted, started, completed và rejected rate.
6. Kiểm tra queue wait, oldest age và processing duration.
7. Kiểm tra CPU, GC, lock contention và thread dump.
8. Kiểm tra DB/HTTP pool pending và downstream latency.
9. Kiểm tra task size/retained bytes và heap.
10. Xác định rejection là overload có chủ đích, misconfiguration hay lifecycle bug.
11. Chọn backpressure, scale có điều kiện, shed load hoặc tăng capacity có tính toán.
12. Xác nhận task bắt buộc không bị drop âm thầm.

Không tăng queue capacity vô hạn để giảm rejection. Queue dài hơn có thể chỉ làm task chờ tới khi hết deadline và tăng heap.

## 19. Kiểm thử instrumentation và alert

Các test nên bao gồm:
- Submit burst để queue tăng và high-water mark cập nhật.
- Chặn worker để xác nhận queue depth và oldest age tăng.
- Thả worker để xác nhận age/depth giảm và completion tăng.
- Đầy bounded queue để từng rejection policy được đếm đúng.
- AbortPolicy tạo exception và rejected counter tăng một lần.
- DiscardPolicy/DiscardOldestPolicy vẫn được instrument dù không ném exception.
- CallerRunsPolicy được nhận diện và không chạy blocking work trên event loop.
- Executor shutdown rồi submit để phân biệt rejection do lifecycle.
- Cancel task trước start và xác nhận queue age/retention được xử lý.
- Process restart làm counter reset nhưng rate dashboard không âm.
- Nhiều executor có metric riêng và label ổn định.
- Kiểm tra cardinality không tăng theo task ID/user ID.
- Kiểm tra alert không kích hoạt vì một rejection đơn lẻ ở traffic thấp.
- Kiểm tra p95 wait/oldest age alert khi backlog kéo dài.
- Kiểm tra metrics không gây overhead đáng kể khi queue lớn.

Dùng controllable executor/latch và fake clock để tạo tình huống xác định. Không dựa vào Thread.sleep dài để đoán thời điểm worker lấy task.

## 20. Những lỗi thường gặp

1. Chỉ đo queue depth mà không có capacity.
2. Gộp queued và running thành một metric không định nghĩa.
3. Xem queue size snapshot là phép kiểm tra admission atomic.
4. Dùng queue unbounded rồi coi thread count ổn định là an toàn.
5. Không đo oldest task age.
6. Ghi queue wait bằng 0 cho task chưa start.
7. Đo enqueue timestamp ở sai boundary.
8. Dùng wall clock để đo duration trong process.
9. Chỉ đếm RejectedExecutionException và bỏ sót discard policy.
10. Coi execute() return bình thường là accepted.
11. Không phân biệt rejection do full queue với executor shutdown.
12. Dùng CallerRunsPolicy trên event loop.
13. Alert theo một snapshot depth hoặc tỷ lệ rejection thấp traffic.
14. Dùng task ID/user ID làm metric label.
15. Gộp mọi executor khiến pool lỗi bị che.
16. Không đo processing time và downstream wait.
17. Tăng queue capacity mà không tính retained bytes/deadline.
18. Không kiểm thử cancel, shutdown và rejection policy.

## 21. Checklist thiết kế và vận hành

Trước khi đưa executor metrics vào production, hãy xác nhận:
- Mỗi executor có tên ổn định và metric riêng.
- Queue type và bounded capacity được công bố.
- Queue depth, capacity, remaining capacity và utilization có định nghĩa rõ.
- Active threads, pool size và lifecycle state được đo.
- Queue wait histogram và oldest task age được instrument.
- Processing duration tách khỏi queue wait.
- Accepted, started, completed, failed, cancelled và rejected có semantics rõ.
- Rejection handler invocation được đếm với mọi policy.
- Discard/CallerRuns behavior không bị che khỏi metric.
- Task ID và user ID không trở thành metric label.
- Alert kết hợp age/wait, depth/utilization và rejection theo SLO.
- Memory budget tính retained bytes, không chỉ task count.
- Rejection trả kết quả rõ cho producer của task bắt buộc.
- Có dashboard theo executor và dependency.
- Có test burst, saturation, cancellation, shutdown và counter reset.
- Metrics collection không scan queue lớn quá thường xuyên.

Queue depth cho biết số task đang chờ; task age và queue wait cho biết backlog ảnh hưởng tới thời gian xử lý ra sao; rejection count cho biết executor đã chạm ranh giới nhận việc. Đo cả ba cùng capacity, active worker, completion rate và processing time giúp phân biệt burst ngắn với quá tải kéo dài. Hãy dùng bounded queue, instrument mọi rejection policy, đặt alert theo deadline/SLO và tính retained memory để executor bảo vệ tài nguyên thay vì trở thành nơi tích tụ task vô hạn.

