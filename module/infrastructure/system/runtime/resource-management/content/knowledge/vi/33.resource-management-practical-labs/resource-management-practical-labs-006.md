# Sửa thread leak và backlog trong executor

## Mục tiêu thực hành

Lab này tái hiện hai lỗi thường đi cùng nhau trong service Java:

1. Thread hoặc executor được tạo nhưng không có owner quản lý lifecycle, khiến số thread sống tăng theo thời gian.
2. Executor dùng queue không giới hạn. Khi tốc độ submit lớn hơn tốc độ hoàn thành, backlog tăng liên tục, giữ task và payload trong heap, kéo dài thời gian chờ và có thể dẫn tới OOM.

Người học sẽ tái hiện lỗi, thu thập bằng chứng, xác định thread owner và queue pressure, sửa cấu hình executor, thêm backpressure, xử lý cancellation/shutdown và kiểm thử để chứng minh tài nguyên trở về baseline.

Sau lab, người học có thể:

- Phân biệt thread leak, thread growth hợp lệ và executor backlog.
- Dùng thread dump, JFR và thread metrics để tìm nguồn tạo thread.
- Đo pool size, active workers, queue depth, queue age và rejection.
- Giải thích vì sao fixed thread pool mặc định có thể giữ queue không giới hạn.
- Thiết kế executor dùng chung theo lifecycle của service.
- Đặt worker cap và queue capacity dựa trên latency/memory budget.
- Chọn rejection/backpressure phù hợp với caller.
- Xử lý interrupt, Future cancellation và graceful shutdown.
- Phát hiện ThreadLocal retention và scheduled task không được cleanup.
- Viết kiểm thử tải, soak test và acceptance criteria cho resource recovery.

Lab dùng Java 17+ và ThreadPoolExecutor. Virtual threads được đề cập riêng vì có từ Java 21 và có mô hình giới hạn concurrency khác platform-thread pool.

## 1. Kiến trúc lab

~~~text
HTTP request
    |
    v
Admission / validation
    |
    v
Executor.submit(task)
    |
    +------> Worker threads
    |             |
    |             v
    |        Downstream I/O
    |             |
    |             v
    |        Task completion
    |
    +------> Work queue
                  |
                  v
             Queue backlog

Metrics:
pool size / active / queue / oldest age
task wait / run time / rejection
JVM thread count / heap / GC
~~~

Hai loại tài nguyên cần được quan sát cùng lúc:

- Thread là worker đang thực thi hoặc đang chờ.
- Queue là công việc đã được nhận nhưng chưa bắt đầu.

Khi worker bị block lâu, queue có thể tăng dù CPU thấp. Khi tạo thread vô hạn để né queue, thread stack và native memory có thể tăng tới khi process hoặc container cạn tài nguyên.

## 2. Chuẩn bị môi trường

Tạo một service thử nghiệm có:

- Endpoint nhận workload và submit task.
- Một executor xử lý công việc.
- Dependency giả lập có thời gian xử lý điều khiển được.
- Metrics endpoint hoặc log định kỳ.
- Cơ chế dừng service có graceful shutdown.

Chạy trong local hoặc test namespace riêng. Không tạo tải lên database, API hoặc queue production.

Ghi lại trước khi chạy:

| Thông số | Giá trị cần ghi |
| --- | --- |
| JDK | Vendor và version |
| CPU | CPU khả dụng và container quota |
| Memory | Container limit và JVM heap max |
| Executor | Core/max workers và queue type |
| Workload | Arrival rate, task duration, payload size |
| Dependency | Latency giả lập và concurrency cap |
| SLO | Queue wait, task completion và request latency |

## 3. Tạo phiên bản lỗi: thread-per-task

Đoạn code sau tạo một platform thread cho mỗi task và không có giới hạn concurrency:

~~~java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
~~~

Khi arrival rate tăng hoặc process chờ I/O lâu, số thread sống tăng theo số công việc đang tồn tại. Mỗi platform thread có stack/native overhead và tham gia scheduling.

Nếu task giữ request body, buffer, trace context hoặc connection trong lúc chờ, memory footprint còn tăng theo concurrency.

Không dùng cách này cho request path có tải không giới hạn. Nó chỉ phù hợp ví dụ rất nhỏ, hữu hạn và có lifecycle rõ.

## 4. Tạo phiên bản lỗi: executor mới cho từng request

Một lỗi khác là tạo executor trong handler rồi không shutdown:

~~~java
void handle(Request request) {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(() -> process(request));
}
~~~

Mỗi request tạo một pool mới. Worker có thể tiếp tục sống sau khi task hoàn tất vì executor chưa shutdown. Với traffic tăng, số pool và thread tăng theo thời gian.

Đặc điểm:

- Mỗi executor có queue và lifecycle riêng.
- Không có một nơi quản lý tổng worker count.
- Thread factory mặc định không tự kết thúc pool sau mỗi task.
- Không có shutdown/awaitTermination.
- Metrics bị phân tán và khó quan sát.

Sửa đúng là quản lý executor ở application/service scope và đóng nó khi service shutdown.

## 5. Tạo phiên bản lỗi: fixed thread pool với queue không giới hạn

Executors.newFixedThreadPool(n) dùng số worker cố định và một queue không giới hạn. Nếu submit nhanh hơn tốc độ xử lý, queue có thể tăng rất lớn:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);

void handle(Request request) {
    executor.submit(() -> process(request));
}
~~~

Số worker không tăng vô hạn, nhưng số task chờ có thể tăng vô hạn. Mỗi queued task có thể giữ:

- Callable/Runnable object.
- Captured request hoặc response.
- Byte array/direct buffer reference.
- Trace/log context.
- Future và callback.
- Reference tới object graph lớn.

Queue không giới hạn biến overload thành memory retention và latency kéo dài.

## 6. Mô hình backlog

Gọi:

- lambda: tốc độ task được submit.
- mu: tốc độ task hoàn thành.
- Q: số task đang chờ.

Trong khoảng ngắn:

\[
\frac{dQ}{dt} \approx \lambda - \mu
\]

Nếu lambda lớn hơn mu kéo dài, backlog tăng. Ví dụ submit 120 task/s nhưng executor chỉ hoàn thành 90 task/s:

\[
\Delta Q \approx (120 - 90) \times 60 = 1800
\]

Sau một phút, queue có thể tăng thêm khoảng 1.800 task nếu các rate ổn định và không có rejection.

Queue lớn không làm service xử lý nhanh hơn; nó chỉ trì hoãn thời điểm caller thấy overload và giữ thêm tài nguyên.

## 7. Dựng kịch bản backlog có kiểm soát

Giả lập task mất 200 ms và executor có 8 worker. Trong điều kiện lý tưởng, mỗi worker hoàn thành khoảng 5 task/s; tổng service rate xấp xỉ 40 task/s trước khi tính overhead và downstream variation.

Nếu generator submit 70 task/s:

- Worker nhanh chóng đạt active count 8.
- Queue bắt đầu tăng.
- Queue wait tăng theo thời gian.
- Task cũ có thể hết deadline trước khi bắt đầu.
- Payload bị giữ trong queue lâu hơn.

Đây là overload có thể dự đoán từ arrival/service rate, không phải thread leak.

## 8. Phân biệt thread leak và executor backlog

| Dấu hiệu | Thread leak | Executor backlog |
| --- | --- | --- |
| Live thread count | Tăng và không giảm hợp lý | Có thể ổn định ở pool size |
| Pool active | Không nhất thiết chạm max | Thường gần max |
| Queue depth | Có thể thấp hoặc không liên quan | Tăng theo thời gian |
| Thread dump | Nhiều thread không mong muốn hoặc cùng loại bị giữ | Worker chờ I/O/lock hoặc đang xử lý |
| Memory | Stack/native và ThreadLocal retention tăng | Queued task/payload retention tăng |
| Sau khi giảm tải | Thread leak vẫn còn | Queue có thể drain về baseline |

Hai vấn đề có thể đồng thời xảy ra. Ví dụ pool bị tạo mới liên tục và mỗi pool có queue riêng.

## 9. Thu thập baseline thread count

JVM có thể cung cấp thread count qua ThreadMXBean:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

int live = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long started = bean.getTotalStartedThreadCount();
int daemon = bean.getDaemonThreadCount();
~~~

Theo dõi:

- Live thread count.
- Peak thread count.
- Total started thread count.
- Daemon/non-daemon count.
- Thread count theo tên/prefix.
- Thread state distribution.

TotalStartedThreadCount tăng là bình thường khi worker được tạo và tái sử dụng; điều đáng lo là live count tiếp tục tăng ngoài dự kiến hoặc thread không kết thúc sau khi workload giảm.

## 10. Đếm thread theo tên

Đặt tên thread theo executor/service để dễ phân loại:

~~~java
ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable);
    thread.setName("orders-worker-" + sequence.incrementAndGet());
    return thread;
};
~~~

Trong production, dùng AtomicInteger hoặc cơ chế đặt tên an toàn đồng thời. Tên thread nên có prefix ổn định và index; tránh nhúng user ID, request ID hoặc dữ liệu nhạy cảm.

Tên thread giúp lọc dump và metrics. Không dùng tên động có cardinality vô hạn làm metric label.

## 11. Lấy thread dump

Trong lúc sự cố đang diễn ra:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc:

~~~bash
jstack <pid>
~~~

Thu thập ít nhất hai dump cách nhau vài giây. So sánh:

- Thread nào xuất hiện ở cả hai dump?
- Stack có tiến triển không?
- Worker nào đang chờ socket, JDBC, lock hoặc Future?
- Có thread name prefix bất thường không?
- Có nhiều executor worker group giống nhau không?
- Thread nào giữ monitor lock?

Một thread tồn tại lâu không tự động là leak; worker pool hợp lệ thường sống suốt đời service. Cần biết owner và lifecycle mong đợi.

## 12. Đọc thread state đúng cách

Java thread states:

- NEW: đã tạo nhưng chưa start.
- RUNNABLE: đang chạy hoặc sẵn sàng chạy; có thể bao gồm native I/O.
- BLOCKED: chờ monitor lock.
- WAITING: chờ vô thời hạn một điều kiện/sự kiện.
- TIMED_WAITING: chờ có timeout.
- TERMINATED: đã kết thúc.

Không coi RUNNABLE đồng nghĩa CPU-bound. Không coi WAITING đồng nghĩa thread leak. Kết hợp stack trace, CPU samples, lock owner và I/O metrics.

## 13. Dùng JFR để xem thread lifecycle

Java Flight Recorder có thể thu thập event liên quan thread start/end, execution sample, park, monitor contention và socket/file I/O tùy JDK/settings.

Ví dụ recording có thời hạn:

~~~bash
jcmd <pid> JFR.start name=executor-lab settings=profile duration=120s filename=/tmp/executor-lab.jfr
~~~

Trong recording, xem:

- Thread start/end frequency.
- Thread names và stack lúc tạo nếu event có.
- Execution samples của worker.
- Thread park và monitor contention.
- Socket/file I/O duration.
- Allocation trong task submission và queueing.

JFR settings và event availability khác nhau theo JDK. Xác minh recording configuration trước khi diễn giải việc thiếu event.

## 14. Xem executor metrics

Với ThreadPoolExecutor, các số cơ bản:

~~~java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int largest = executor.getLargestPoolSize();
long completed = executor.getCompletedTaskCount();
long taskCount = executor.getTaskCount();
int queueSize = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();
~~~

Đây là snapshot gần đúng, có thể thay đổi ngay sau khi đọc. Không coi nhiều getter riêng lẻ là một snapshot transactionally consistent.

Theo dõi thêm:

- Submitted count.
- Started count.
- Rejected count.
- Queue wait histogram.
- Task execution histogram.
- Oldest queued task age.
- Cancellation count.
- Shutdown/termination state.

## 15. Đo queue wait và task duration

Ghi timestamp khi submit và khi worker bắt đầu:

~~~java
final class TimedTask implements Runnable {
    private final Runnable delegate;
    private final long submittedNanos = System.nanoTime();

    TimedTask(Runnable delegate) {
        this.delegate = delegate;
    }

    @Override
    public void run() {
        long startedNanos = System.nanoTime();
        recordQueueWait(startedNanos - submittedNanos);
        try {
            delegate.run();
        } finally {
            recordExecutionTime(System.nanoTime() - startedNanos);
        }
    }
}
~~~

System.nanoTime() phù hợp đo elapsed duration trong cùng process; không dùng nó làm timestamp wall-clock hoặc so sánh giữa process khác nhau.

Nếu dùng submit, executor bọc task trong FutureTask. Có thể dùng beforeExecute/afterExecute hoặc wrapper riêng, nhưng phải bảo đảm cancellation và exception được ghi nhận đúng.

## 16. Đo oldest queue age

Queue depth không cho biết task cũ nhất đã chờ bao lâu. Có thể gắn enqueue timestamp vào task và cập nhật oldest age khi quan sát queue head.

Metric gợi ý:

- executor_queue_depth
- executor_queue_capacity
- executor_queue_wait_seconds
- executor_queue_oldest_age_seconds
- executor_active_workers
- executor_pool_size
- executor_completed_total
- executor_rejected_total

Không iterate queue quá thường xuyên nếu queue lớn vì việc đo cũng tốn CPU. Dùng sampling hoặc queue implementation có instrumentation phù hợp.

## 17. Xác định nguồn tạo thread

Khi live thread count tăng:

1. Group thread theo name prefix.
2. So sánh các thread dump theo thời gian.
3. Tìm stack tạo thread trong JFR hoặc profiler.
4. Tìm nơi gọi new Thread, Executors.new*, new ThreadPoolExecutor và new ScheduledThreadPoolExecutor.
5. Kiểm tra executor có được lưu ở application scope hay tạo trong request/task.
6. Kiểm tra Timer, scheduler, client library và framework background worker.
7. Kiểm tra thread-local hoặc classloader giữ thread sau redeploy.

Tập trung vào owner và creation path, không chỉ thread name.

## 18. ThreadLocal retention trong pooled thread

ThreadLocal value gắn với thread. Trong pool, worker có thể sống lâu và giữ value qua nhiều task nếu không cleanup.

Ví dụ lỗi:

~~~java
static final ThreadLocal<byte[]> REQUEST_BUFFER =
    ThreadLocal.withInitial(() -> new byte[4 * 1024 * 1024]);

void process() {
    byte[] buffer = REQUEST_BUFFER.get();
    use(buffer);
}
~~~

Mỗi worker có thể giữ buffer 4 MiB trong suốt lifetime của thread. Nếu value chứa request context hoặc object từ classloader cũ, memory retention còn khó phát hiện hơn.

## 19. Cleanup ThreadLocal đúng cách

~~~java
void process() {
    try {
        RequestContext.set(currentContext());
        handleRequest();
    } finally {
        RequestContext.remove();
    }
}
~~~

Dùng remove() khi task hoàn tất, kể cả exception hoặc cancellation. Nếu dùng context propagation library, theo contract của library để restore context cũ và cleanup đúng thứ tự.

Không gọi set(null) như một thay thế tổng quát cho remove(): entry có thể vẫn tồn tại trong ThreadLocalMap.

## 20. Scheduled executor bị bỏ quên

Một ScheduledExecutorService tạo cho từng component nhưng không shutdown có thể giữ thread sống sau khi component dừng.

Các nguồn thường gặp:

- Retry scheduler.
- Periodic metrics reporter.
- Cache refresh task.
- Timeout wheel.
- Background poller.

Quản lý scheduler trong lifecycle component. Hủy scheduled future khi không còn cần; shutdown scheduler khi component/service đóng.

Với ScheduledThreadPoolExecutor, cân nhắc:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2, threadFactory);
scheduler.setRemoveOnCancelPolicy(true);
~~~

Policy này giúp loại bỏ canceled delayed task khỏi queue theo semantics của implementation. Nó không thay thế shutdown và cleanup resource.

## 21. Thiết kế executor dùng chung theo lifecycle

Executor nên được tạo một lần ở application/service scope, inject vào component cần dùng và đóng trong shutdown lifecycle:

~~~text
Application start
      |
      v
Create bounded executor
      |
      v
Inject into handlers/services
      |
      v
Submit tasks during service life
      |
      v
Stop admission on shutdown
      |
      v
Drain / cancel / shutdown
      |
      v
Await termination
~~~

Không để từng request tự tạo executor. Không để component tự shutdown executor dùng chung nếu nó không sở hữu lifecycle của executor.

## 22. Chọn corePoolSize và maximumPoolSize

Với ThreadPoolExecutor:

- corePoolSize: số worker lõi được duy trì theo policy.
- maximumPoolSize: số worker tối đa.
- keepAliveTime: thời gian worker vượt core có thể idle trước khi kết thúc.
- workQueue: queue nhận task trước hoặc trong quá trình tạo worker theo executor semantics.

Với unbounded queue, maximumPoolSize thường không giúp tăng worker sau core size vì task sẽ tiếp tục được queue. Để maximumPoolSize có tác dụng khi core đã bận, queue phải có capacity hữu hạn hoặc dùng SynchronousQueue.

Không tăng maximumPoolSize một cách tùy tiện; worker bổ sung có thể tăng concurrency tới dependency và memory.

### Ghi chú về virtual threads (Java 21+)

Virtual threads giảm chi phí tạo thread cho workload blocking I/O, nhưng không tạo thêm capacity cho database, HTTP provider, file descriptor hoặc memory. Executors.newVirtualThreadPerTaskExecutor() tạo một virtual thread cho mỗi task và không cung cấp bounded work queue.

Nếu mỗi task gọi một dependency chỉ cho phép 50 operation đồng thời, vẫn cần admission limit:

~~~java
Semaphore downstreamPermits = new Semaphore(50);

if (!downstreamPermits.tryAcquire()) {
    throw new ServiceOverloadedException();
}

try {
    virtualExecutor.submit(() -> {
        try {
            callDownstream();
        } finally {
            downstreamPermits.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    downstreamPermits.release();
    throw rejected;
}
~~~

Đây là minh họa cho task chạy tới completion. Nếu executor bị shutdown hoặc task bị cancel trước khi bắt đầu, cần một lease idempotent gắn với task để trả permit đúng một lần. Virtual threads không nên được pool như platform threads; giới hạn tài nguyên đắt tiền bằng semaphore, rate limit và bounded admission.

Virtual threads cũng có thể giữ ThreadLocal values và object graph. Không xem chi phí stack thấp hơn là lý do để nhận số lượng task không giới hạn.

## 23. Tạo bounded ThreadPoolExecutor

Ví dụ cấu hình có giới hạn:

~~~java
int workers = 8;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    namedThreadFactory("orders-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Trong ví dụ này:

- Tối đa 8 worker.
- Queue tối đa 200 task.
- Khi worker và queue đều đầy, submit bị reject.
- Thread name có prefix để quan sát.

Giá trị chỉ minh họa. Cần tính theo task duration, arrival rate, payload retention, downstream cap và latency budget.

## 24. Vì sao ArrayBlockingQueue?

ArrayBlockingQueue có capacity hữu hạn và giữ tối đa số phần tử đã cấu hình. Nó giúp đặt hard bound cho số task chờ.

Các lựa chọn khác:

- LinkedBlockingQueue(capacity): bounded nếu truyền capacity; constructor không tham số có capacity rất lớn theo semantics API.
- SynchronousQueue: không lưu task; submit cần worker nhận trực tiếp hoặc tạo worker theo executor policy.
- PriorityBlockingQueue: không bounded theo mặc định; phải tự xây giới hạn nếu cần.

Chọn queue theo thứ tự xử lý, fairness, memory budget và rejection semantics. Bounded queue không tự bảo đảm latency tốt nếu capacity quá lớn.

## 25. Ước lượng queue capacity theo latency budget

Nếu queue có Q task và worker service rate tổng là mu, thời gian chờ xấp xỉ trong trường hợp đơn giản:

\[
W_q \approx \frac{Q}{\mu}
\]

Đây chỉ là ước lượng thô khi task cost tương đối đồng đều và worker hoạt động ổn định.

Ví dụ tổng service rate 40 task/s, queue 200 task:

\[
W_q \approx \frac{200}{40}=5s
\]

Nếu deadline cho phép queue wait tối đa 500 ms, queue 200 có thể quá lớn dù memory còn đủ.

Chọn queue capacity theo cả memory cap và queue wait SLO; giới hạn nào chặt hơn sẽ quyết định.

## 26. Ước lượng queue capacity theo memory budget

Nếu task giữ trung bình S bytes và queue cap là Q:

\[
B_{\text{queue}} \approx Q \times S
\]

Ví dụ 200 task, mỗi task giữ trung bình 256 KiB:

\[
B_{\text{queue}} \approx 50\text{ MiB}
\]

Đây là payload estimate; object headers, wrapper, captured references và shared object graph có thể làm retained heap khác. Dùng heap profiling để hiệu chỉnh.

Nếu payload size có tail lớn, dùng percentile bảo thủ hoặc byte-weighted admission thay vì chỉ dùng average.

## 27. Rejection policy là một phần của API

Khi executor đầy, service phải quyết định:

- Reject ngay.
- Chạy task ở caller thread.
- Drop task theo semantics cho phép.
- Block caller có timeout.
- Trả overload response.
- Đẩy vào durable queue khác nếu business semantics cho phép.

Không có policy nào đúng cho mọi workload. Rejection phải được tính vào contract của endpoint và observability.

## 28. AbortPolicy và xử lý rejection

AbortPolicy ném RejectedExecutionException. Caller phải xử lý:

~~~java
try {
    executor.execute(task);
} catch (RejectedExecutionException rejected) {
    rejectedCounter.increment();
    throw new ServiceOverloadedException();
}
~~~

Với HTTP service, có thể map overload sang 429 hoặc 503 tùy semantics, retry guidance và ownership. Không trả thành công nếu task chưa được nhận hoặc lưu bền vững.

Không log stack trace cho mọi rejection ở tốc độ cao; dùng counter, sampling và log có rate limit.

## 29. CallerRunsPolicy có thể gây deadlock hoặc latency lan truyền

CallerRunsPolicy chạy task trên thread gọi execute. Nó tạo backpressure tự nhiên trong một số ứng dụng đồng bộ, nhưng nguy hiểm nếu caller là:

- HTTP event loop.
- UI/event dispatch thread.
- Thread giữ lock.
- Scheduler thread.
- Thread đang quản lý transaction hoặc scarce resource.

Nếu task blocking, caller có thể bị block và làm nhiều request khác chậm theo. Chỉ dùng khi caller được phép thực thi task và không vi phạm thread-affinity.

Khi executor đã shutdown, CallerRunsPolicy không chạy task và cũng không ném RejectedExecutionException; task có thể bị bỏ qua. Nếu công việc không được phép mất, cần kiểm tra lifecycle và dùng policy/caller contract không âm thầm drop.

## 30. Không block event loop để chờ queue slot

Một cách backpressure có thể là semaphore/permit với timeout trước khi submit. Tuy nhiên, nếu chờ permit trên event loop, chính event loop bị block.

Trong reactive/non-blocking server:

- Reject nhanh hoặc trả tín hiệu overload.
- Dùng async admission mechanism.
- Offload blocking work sang bounded executor.
- Không gọi blocking Semaphore.acquire() trên event loop.

Trong servlet/platform-thread request model, có thể chờ có timeout nếu thread budget cho phép và request deadline còn đủ.

## 31. Admission control bằng semaphore

Semaphore có thể giới hạn tổng công việc đang được nhận, bao gồm queue và in-flight:

~~~java
if (!admission.tryAcquire()) {
    throw new ServiceOverloadedException();
}

try {
    executor.execute(() -> {
        try {
            process();
        } finally {
            admission.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    admission.release();
    throw new ServiceOverloadedException();
}
~~~

Ví dụ minh họa cho task synchronous ownership. Nếu executor có thể hủy task trước khi bắt đầu, phải bảo đảm permit cũng được release đúng một lần. Cách chắc chắn hơn là gắn permit vào task wrapper có atomic completion/release state và xử lý task trả về từ shutdownNow().

Lưu ý thêm: FutureTask bị cancel trước khi run có thể không gọi finally của Runnable delegate. Vì vậy, nếu permit được release chỉ trong finally của delegate, cancellation khi còn nằm trong queue có thể làm permit bị giữ mãi. Cancellation path phải remove task và đóng lease, hoặc dùng task envelope có trạng thái ownership nguyên tử để phân biệt queued, running và completed.

## 32. Cancellation không đồng nghĩa task đã dừng

Future.cancel(true) yêu cầu interrupt thread đang chạy nếu có thể. Nó không buộc task dừng nếu code bỏ qua interrupt hoặc đang trong native call không phản hồi.

Task phải:

- Kiểm tra interrupt ở điểm an toàn.
- Dùng blocking API có timeout.
- Propagate cancellation xuống child operation.
- Đóng resource trong finally.
- Không release buffer/permit khi worker vẫn còn sử dụng.

Cancellation là protocol giữa caller, task và resource owner.

## 33. Xử lý InterruptedException

~~~java
try {
    doBlockingWork();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} finally {
    cleanup();
}
~~~

Nếu method có thể khai báo throws InterruptedException, thường nên propagate exception để caller xử lý. Nếu catch và không propagate, restore interrupt flag sau khi cleanup cần thiết.

Không tiếp tục vòng lặp vô hạn sau khi nhận interrupt trong shutdown.

## 34. Future timeout và task vẫn chạy

~~~java
Future<Result> future = executor.submit(task);
try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

Timeout của get chỉ giới hạn thời gian caller chờ. Sau cancel(true), task có thể vẫn chạy nếu không cooperative. Không coi resource đã được giải phóng ngay khi cancel trả về.

Đặt timeout cho từng I/O call và deadline end-to-end; theo dõi task vẫn active sau cancellation request.

## 35. ThreadLocal và context propagation

Trong pool, thread được tái sử dụng cho nhiều request. Context phải được set/restore/remove đúng:

~~~java
Context previous = ContextHolder.get();
try {
    ContextHolder.set(requestContext);
    delegate.run();
} finally {
    if (previous == null) {
        ContextHolder.remove();
    } else {
        ContextHolder.set(previous);
    }
}
~~~

Nếu framework cung cấp context propagation wrapper, dùng cơ chế chính thức của framework. Tránh tự copy toàn bộ request object vào ThreadLocal.

## 36. Thread leak do classloader retention

Trong môi trường application server hoặc plugin reload:

- Thread được tạo bởi classloader của ứng dụng.
- Thread context class loader giữ reference tới classloader.
- Thread sống lâu sau khi ứng dụng undeploy.
- Classloader cũ không được GC.

Khi stop component:

- Shutdown executor/scheduler do component sở hữu.
- Dừng thread do component tạo.
- Xóa ThreadLocal.
- Clear context class loader nếu lifecycle/API yêu cầu và ownership rõ.
- Unregister MBeans/listeners.

Không tự ý thay context class loader của thread dùng chung; chỉ cleanup thread mà component sở hữu.

## 37. Scheduled task và delayed queue retention

Periodic task không kết thúc có thể giữ component và object graph. Canceled delayed task có thể còn nằm trong scheduler queue tùy implementation/policy.

Kiểm tra:

- Scheduled future có bị cancel không?
- Scheduler có shutdown khi owner đóng không?
- Remove-on-cancel policy có phù hợp không?
- Task có bắt exception để không dừng periodic execution ngoài ý muốn không?
- Task có overlap nếu lần chạy trước chưa xong không?

Không tạo scheduler mới cho mỗi lần refresh.

## 38. Graceful shutdown của executor

Trình tự cơ bản:

1. Ngừng nhận task mới.
2. Gọi shutdown().
3. Chờ task hiện tại hoàn tất trong grace period.
4. Nếu quá hạn, gọi shutdownNow().
5. Xử lý các task chưa bắt đầu được trả về.
6. Đóng dependency/client/resource.
7. Ghi trạng thái incomplete nếu task cần recovery.

Ví dụ:

~~~java
executor.shutdown();
try {
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordNotStarted(neverStarted);
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            log.warn("Executor did not terminate");
        }
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordNotStarted(neverStarted);
    Thread.currentThread().interrupt();
}
~~~

Các khoảng thời gian chỉ minh họa. Chúng phải nhỏ hơn termination deadline của platform và phù hợp với task contract.

## 39. Xử lý task trả về từ shutdownNow

shutdownNow() cố gắng interrupt task đang chạy và trả về danh sách task chưa bắt đầu. Nó không bảo đảm task đang chạy đã dừng.

Nếu task wrapper giữ semaphore permit, byte lease hoặc resource reservation, cần release reservation của task chưa bắt đầu đúng một lần. Task đang chạy chỉ release khi thực sự hoàn tất cleanup.

Nếu task đã được persist trong durable queue/job store, đánh dấu retryable/recoverable theo semantics. Không âm thầm drop task chưa bắt đầu nếu business yêu cầu xử lý.

## 40. Đóng executor đúng owner

Một executor dùng chung cần một owner lifecycle rõ:

- Application/container tạo executor và shutdown khi app dừng.
- Component nhận executor qua dependency injection nhưng không tự shutdown nếu không sở hữu.
- Component tạo executor riêng thì phải đóng khi component dừng.
- Không shutdown executor dùng chung từ một request handler.

Đặt ownership rõ tránh cả leak lẫn shutdown nhầm tài nguyên của component khác.

## 41. Lab A: tái hiện thread leak

Thực hiện:

1. Chạy phiên bản thread-per-task hoặc executor-per-request.
2. Phát tải nhỏ trong một khoảng thời gian.
3. Ghi live thread count mỗi 5 giây.
4. Giảm tải về 0.
5. Chờ thêm một khoảng đủ dài.
6. Lấy hai thread dump.
7. Group thread theo name và stack.

Kỳ vọng:

- Live thread count tăng theo request/pool creation.
- Một số thread vẫn sống sau khi tải giảm.
- Thread dump cho thấy nhiều worker group hoặc thread không có owner shutdown.
- Thread count không trở về baseline.

Lưu ý: nếu task hoàn tất và thread kết thúc nhanh, leak có thể không tái hiện. Dùng task chờ có giới hạn trong lab để làm lifecycle dễ quan sát.

## 42. Lab B: tái hiện executor backlog

Thực hiện:

1. Dùng fixed thread pool 8 worker với unbounded queue.
2. Mỗi task giả lập downstream mất 200 ms.
3. Phát 70 task/s trong 60 giây.
4. Đo active workers, queue depth, queue age, completed rate và heap.
5. Dừng generator.
6. Quan sát queue drain time.

Kỳ vọng:

- Active workers nhanh chóng đạt 8.
- Completed rate gần giới hạn service rate.
- Queue depth tăng khi submit rate lớn hơn completion rate.
- Queue age tăng.
- Heap giữ nhiều task/payload.
- Sau khi dừng generator, queue giảm dần nếu task có thể hoàn tất.

Không dùng queue hàng triệu task trong môi trường memory nhỏ; đặt abort guardrail trước khi chạy.

## 43. Lab C: quan sát hai vấn đề cùng lúc

Kết hợp:

- Tạo executor-per-request ở một đường code.
- Dùng unbounded queue ở đường code khác.
- Một task gọi dependency giả lập chậm.

Theo dõi:

- JVM live thread count.
- Thread count theo prefix.
- Pool active/queue depth.
- Queue wait và execution time.
- Heap used/retained task bytes.
- CPU và runnable threads.

Kết quả có thể cho thấy thread count tăng đồng thời queue backlog tăng. Phải phân loại từng executor/thread group; không quy mọi dấu hiệu về một nguyên nhân.

## 44. Sửa lỗi 1: chuyển executor về application scope

Thay executor-per-request bằng một instance được tạo trong service lifecycle:

~~~java
final class OrderService implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    OrderService(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    void submit(Order order) {
        executor.execute(() -> process(order));
    }

    @Override
    public void close() {
        executor.shutdown();
    }
}
~~~

Trong ứng dụng thực tế, framework/container nên quản lý shutdown hook và await termination. Nếu executor được inject từ owner bên ngoài, OrderService không nên shutdown nó; ví dụ này chỉ đúng khi service sở hữu executor.

## 45. Sửa lỗi 2: bounded queue và rejection

Thay unbounded queue bằng bounded queue:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi worker và queue đều đầy, service từ chối admission. Caller nhận lỗi overload rõ ràng, thay vì giữ task vô hạn.

Queue capacity cần được xác định từ:

- Queue wait SLO.
- Task service time distribution.
- Payload retained bytes.
- Memory headroom.
- Downstream concurrency.
- Burst duration cần hấp thụ.

## 46. Sửa lỗi 3: timeout và deadline

Mỗi task nên nhận deadline hoặc timeout budget. Trước khi bắt đầu, nếu deadline đã hết thì bỏ task theo contract:

~~~java
if (deadline.isExpired()) {
    expiredBeforeStartCounter.increment();
    return;
}
~~~

Với I/O, đặt connect/read/response timeout phù hợp. Không chỉ đặt timeout cho caller trong khi task nền vẫn tiếp tục giữ worker và connection.

Task hết hạn trong queue nên được loại bỏ hoặc đánh dấu canceled theo cơ chế an toàn; không để backlog chứa công việc chắc chắn không còn giá trị.

## 47. Hủy queued task và loại bỏ khỏi queue

Future.cancel(false) có thể hủy task chưa chạy, nhưng FutureTask canceled có thể vẫn nằm trong queue tùy cách submit/queue. Có thể gọi ThreadPoolExecutor.remove(task) khi có reference tới Runnable đã enqueue, hoặc dùng purge() để loại bỏ canceled Future task.

Các thao tác remove/purge có chi phí; không gọi purge liên tục trên queue lớn. Thiết kế task wrapper/queue và cancellation path để cleanup có kiểm soát.

Nếu task đã chạy, removal khỏi queue không áp dụng; task phải tự xử lý cancellation và resource cleanup.

## 48. Đo backlog theo thời gian và byte

Ngoài queue count, đo:

- Queue bytes.
- Oldest task age.
- Queue wait p95/p99.
- Expired-before-start count.
- In-flight task count/bytes.
- Rejected task count.
- Completed throughput.

Một queue 100 task có thể giữ 1 MiB hoặc 1 GiB. Với payload không đồng đều, có thể dùng byte budget/admission permit bên cạnh queue count.

Khi task chuyển từ queue sang worker, nó vẫn giữ memory. Chỉ giảm total outstanding bytes khi task hoàn tất hoặc thực sự thả payload.

## 49. Kiểm thử sau khi sửa

Chạy lại cùng workload và cùng duration:

1. Bắt đầu từ baseline.
2. Tăng tải qua mức service rate.
3. Xác nhận queue không vượt capacity.
4. Xác nhận rejection tăng khi overload.
5. Xác nhận thread count không tăng ngoài pool cap và thread nền hợp lệ.
6. Giảm tải.
7. Xác nhận queue drain và queue age trở về baseline.
8. Xác nhận active worker giảm về mức idle hợp lý.
9. Kiểm tra heap/ThreadLocal/resource retention.
10. Shutdown service và xác nhận executor terminated.

Kết quả mong muốn không phải là không bao giờ reject. Kết quả đúng là overload được biểu hiện có kiểm soát, tài nguyên có giới hạn và hệ thống phục hồi sau khi tải giảm.

## 50. Soak test để tìm leak chậm

Chạy workload ổn định trong thời gian dài hơn để phát hiện:

- Live thread count tăng theo giờ.
- Thread group mới xuất hiện sau mỗi deploy/reload.
- Queue không về baseline sau burst.
- ThreadLocal giữ object lớn.
- Scheduled task hoặc timer vẫn chạy sau component stop.
- Connection/FD không được trả lại.
- Heap retained set tăng dù throughput và workload không đổi.

Ghi baseline, giữa test và cuối test. So sánh cả live thread count, total started count, executor count và thread names.

## 51. Acceptance criteria

Lab được xem là hoàn thành khi:

- Thread count không tăng tuyến tính theo số request.
- Executor instance có owner và lifecycle rõ.
- Pool size không vượt maximum.
- Queue depth không vượt configured capacity.
- Overload được reject/backpressure theo policy.
- Queue wait và oldest age có metric.
- Task timeout/cancel không làm resource bị release sớm khi worker còn dùng.
- ThreadLocal được cleanup.
- Graceful shutdown kết thúc executor trong deadline.
- Sau ramp-down, queue và in-flight work drain.
- Không còn worker do service sở hữu sống sau termination.
- Kết quả được xác nhận bằng thread dump/metrics, không chỉ bằng log.

## 52. Troubleshooting khi thread count vẫn tăng

1. Group live threads theo name prefix.
2. Kiểm tra thread start rate trong JFR.
3. Tìm executor/scheduler được tạo nhiều lần.
4. Kiểm tra client library tạo background thread riêng.
5. Xem thread dump để tìm stack giữ thread.
6. Kiểm tra shutdown hook và component lifecycle.
7. Kiểm tra ThreadLocal và context classloader.
8. Kiểm tra scheduled future và timer.
9. Xác minh thread thuộc application hay runtime/container.
10. Lặp lại test sau khi sửa owner lifecycle.

Không cố kill thread bằng deprecated Thread.stop(). Dừng qua cancellation, interrupt và API lifecycle của resource owner.

## 53. Troubleshooting khi queue vẫn tăng

1. So sánh submit rate với completed rate.
2. Xem active worker có chạm max không.
3. Đo task execution duration và queue wait.
4. Kiểm tra downstream latency và connection acquisition.
5. Kiểm tra lock contention và blocking call.
6. Xem task cost/payload distribution.
7. Kiểm tra retry hoặc duplicate submission.
8. Kiểm tra worker có bị CPU throttling không.
9. Giảm admission hoặc tăng capacity chỉ khi downstream còn headroom.
10. Xác nhận queue drain sau khi tải giảm.

Không tăng queue capacity để che service rate thấp. Điều đó thường làm queue wait và retained memory lớn hơn.

## 54. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo thread cho mỗi request | Thread/native memory tăng theo tải | Executor dùng chung có giới hạn |
| Tạo pool trong handler | Pool/thread leak | Application-scoped lifecycle |
| Fixed pool với unbounded queue | Backlog giữ heap vô hạn | Bounded queue và rejection |
| Chỉ theo dõi thread count | Bỏ lỡ queue saturation | Theo dõi active, queue, age, wait |
| Chỉ theo dõi queue count | Bỏ lỡ payload lớn | Queue bytes và byte budget |
| Tăng worker khi downstream chậm | Tăng concurrent calls và waiter | Bulkhead/dependency cap |
| Dùng CallerRuns trên event loop | Block event loop | Reject hoặc async admission |
| Nuốt InterruptedException | Task không dừng khi shutdown | Propagate/restore interrupt |
| Nghĩ cancel nghĩa là task đã dừng | Release resource quá sớm | Cooperative cancellation |
| Không remove ThreadLocal | Worker giữ request object | Cleanup trong finally |
| Không shutdown scheduler | Thread và delayed task còn sống | Lifecycle owner đóng scheduler |
| Shutdown executor dùng chung từ component con | Làm hỏng component khác | Xác định ownership |
| Queue lớn hơn để tránh reject | Latency/memory tăng | Chọn cap theo SLO và budget |

## 55. Checklist sửa thread leak và executor backlog

- [ ] Đã ghi baseline live/peak/started thread count.
- [ ] Thread có name prefix xác định owner.
- [ ] Đã lấy nhiều thread dump khi có sự cố.
- [ ] Đã phân biệt worker hợp lệ với thread không có lifecycle owner.
- [ ] Không tạo thread/executor trong request path.
- [ ] Executor được quản lý ở application/component scope.
- [ ] Pool có core/max size phù hợp.
- [ ] Queue có capacity hữu hạn.
- [ ] Queue capacity dựa trên latency và memory budget.
- [ ] Có rejection/backpressure policy rõ.
- [ ] Không block event loop để chờ queue slot.
- [ ] Đo submitted/started/completed/rejected.
- [ ] Đo queue wait, execution time và oldest queue age.
- [ ] Task có timeout/deadline và cancellation cooperative.
- [ ] InterruptedException được xử lý đúng.
- [ ] ThreadLocal/context được cleanup.
- [ ] Scheduled task và scheduler có lifecycle rõ.
- [ ] shutdownNow task chưa chạy được xử lý.
- [ ] Graceful shutdown có deadline và await termination.
- [ ] Queue/in-flight resource chỉ release sau khi owner thực sự kết thúc.
- [ ] Load test xác nhận bounded behavior khi overload.
- [ ] Ramp-down xác nhận queue drain và thread count ổn định.
- [ ] Soak test không cho thấy thread/retained memory tăng dần.

Sửa thread leak và executor backlog đòi hỏi kiểm soát cả lifecycle lẫn admission. Executor phải có owner sống cùng service, số worker và queue đều có giới hạn, còn overload phải được biểu hiện bằng rejection hoặc backpressure có chủ đích. Thread dump/JFR giúp tìm thread không có owner, trong khi queue wait, oldest age và completed rate cho thấy backlog có đang tăng hay không. Task phải tôn trọng interrupt/deadline, cleanup ThreadLocal và resource trong đúng lifecycle; shutdown chỉ hoàn tất khi executor đã drain hoặc phần việc còn lại được chuyển sang recovery. Xác nhận kết quả bằng cùng workload trước/sau, ramp-down và soak test.
