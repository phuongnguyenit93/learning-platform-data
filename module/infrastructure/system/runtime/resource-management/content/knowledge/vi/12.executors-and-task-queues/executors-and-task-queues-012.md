# Đo active thread, queue depth, task age và rejection

Một thread pool có thể vẫn hoạt động nhưng đã bắt đầu quá tải. Worker đều bận, hàng đợi tăng dần, tác vụ phải chờ lâu trước khi được chạy và một số yêu cầu mới bị từ chối. Nếu dashboard chỉ hiển thị CPU hoặc tổng số thread, đội vận hành khó phân biệt pool đang xử lý hiệu quả, đang chờ I/O hay đã mất khả năng theo kịp tốc độ gửi task.

Đo **active thread, queue depth, task age và rejection** giúp nhìn thấy trạng thái của executor theo cả công suất lẫn độ trễ. Đây là các tín hiệu quan trọng trong module **RUNTIME_RESOURCE_MANAGEMENT**, nơi người học quản lý thread, CPU, heap, file, socket, connection pool và bộ đệm; đặt giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ.

## 1. Bốn nhóm chỉ số trả lời bốn câu hỏi

Khi vận hành executor, cần trả lời:

1. **Active thread:** Có bao nhiêu worker đang thực thi task, và bao nhiêu worker có thể chạy tối đa?
2. **Queue depth:** Có bao nhiêu task đang chờ được worker lấy ra?
3. **Task age:** Task đã chờ bao lâu, hoặc đã tồn tại bao lâu kể từ lúc được gửi?
4. **Rejection:** Có bao nhiêu lần executor không thể nhận task theo chính sách đã cấu hình?

Bốn nhóm chỉ số bổ sung cho nhau. Active worker cao chưa đủ để kết luận quá tải; queue depth cao nhưng giảm nhanh có thể chỉ là một đợt burst ngắn. Ngược lại, queue depth trung bình thấp vẫn có thể che giấu một vài task bị kẹt lâu. Rejection tăng cho biết giới hạn tiếp nhận đã bị chạm, nhưng cần biết policy đã từ chối, chạy task trên caller hay âm thầm bỏ task.

| Nhóm | Metric cốt lõi | Câu hỏi vận hành |
|---|---|---|
| Worker | active, pool size, maximum pool size | Pool đang dùng bao nhiêu năng lực thực thi? |
| Queue | depth, capacity, remaining capacity | Backlog có đang tích lũy không? |
| Task age | queue wait, oldest queued age, execution time | Task phải chờ bao lâu và có task bị kẹt không? |
| Admission | rejected, caller-runs, dropped/discarded | Khi quá tải, hệ thống đang xử lý task mới thế nào? |

Không nên gộp các metric thành một chỉ số "pool health" duy nhất. Cần giữ từng tín hiệu để tìm nguyên nhân và đánh giá tác động.

## 2. Active thread trong ThreadPoolExecutor

Với ThreadPoolExecutor, có một số số liệu trực tiếp:

- **getActiveCount():** ước lượng số worker đang thực thi task.
- **getPoolSize():** số worker hiện tại trong pool.
- **getCorePoolSize():** số worker core được cấu hình.
- **getMaximumPoolSize():** giới hạn worker tối đa.
- **getLargestPoolSize():** số worker lớn nhất pool từng đạt được.
- **getTaskCount():** ước lượng tổng số task đã được lên lịch thực thi.
- **getCompletedTaskCount():** ước lượng tổng số task đã hoàn tất.

Ví dụ lấy snapshot:

~~~java
static void logExecutorSnapshot(ThreadPoolExecutor executor) {
    int active = executor.getActiveCount();
    int poolSize = executor.getPoolSize();
    int core = executor.getCorePoolSize();
    int max = executor.getMaximumPoolSize();

    int queueDepth = executor.getQueue().size();
    int remaining = executor.getQueue().remainingCapacity();

    long taskCount = executor.getTaskCount();
    long completed = executor.getCompletedTaskCount();

    logger.info(
            "pool active={}, poolSize={}, core={}, max={}, "
                    + "queueDepth={}, queueRemaining={}, "
                    + "taskCount~={}, completed~={}",
            active,
            poolSize,
            core,
            max,
            queueDepth,
            remaining,
            taskCount,
            completed
    );
}
~~~

Các phương thức đếm của ThreadPoolExecutor chủ yếu cung cấp snapshot ước lượng tại thời điểm gọi. Trạng thái có thể thay đổi ngay sau khi đọc; không dùng chúng làm cơ chế đồng bộ hoặc điều kiện đúng tuyệt đối cho logic nghiệp vụ.

### Active không có nghĩa là đang dùng CPU

Một worker được tính là active khi đang thực thi task trong executor. Task có thể đang:

- Tính toán và sử dụng CPU.
- Chờ database hoặc HTTP.
- Chờ lock.
- Chờ I/O file hoặc socket.
- Thực hiện một thao tác blocking khác.

Do đó, activeCount cao không đồng nghĩa CPU usage cao. Nếu active gần maximum nhưng CPU thấp, cần xem thread state, stack trace, thời gian chờ connection pool, lock và dependency. Nếu active cao cùng CPU gần quota, runnable thread tăng và throughput không tăng, khả năng pool đang bão hòa CPU cao hơn.

### Tỷ lệ active

Có thể tạo tỷ lệ tham khảo:

~~~text
active_ratio = active_threads / maximum_pool_size
~~~

Ví dụ pool có maximum 8 worker, active là 6 thì active ratio khoảng 75%. Tỷ lệ này giúp quan sát mức sử dụng pool, nhưng không phải tỷ lệ CPU và cũng không phải bằng chứng độc lập về nghẽn. Với pool có maximum thay đổi, cần ghi nhận cấu hình tại cùng thời điểm.

Nếu maximum bằng 0 hoặc pool đã shutdown, phải xử lý riêng để tránh chia cho 0 hoặc diễn giải sai.

## 3. Phân biệt worker đang chạy với tổng thread của JVM

getPoolSize() chỉ đếm worker của executor đó. Nó không phải tổng số platform thread trong JVM.

Một JVM có thể có thread từ:

- HTTP server và framework.
- Garbage collector và JIT compiler.
- Scheduler và executor khác.
- JDBC driver, HTTP client và thư viện.
- Thread tạo trực tiếp bởi ứng dụng.
- Các dịch vụ nền của runtime.

Dùng ThreadMXBean hoặc thread dump để xem tổng thread, trạng thái RUNNABLE, BLOCKED, WAITING và stack trace. Dùng metric executor để hiểu pool cụ thể. Hai góc nhìn cần được ghép lại khi chẩn đoán.

Một worker ở trạng thái RUNNABLE cũng chưa chắc đang tiêu thụ CPU tại đúng thời điểm lấy mẫu; trạng thái Java thread không thay thế CPU profiling. Nếu cần xác định thread nào dùng CPU, dùng JFR, profiler hoặc số liệu CPU theo thread của hệ điều hành/JVM phù hợp.

## 4. Queue depth và queue capacity

Queue depth là số task đang chờ trong hàng đợi của executor. Với BlockingQueue, thường lấy bằng:

~~~java
int depth = executor.getQueue().size();
int remaining = executor.getQueue().remainingCapacity();
~~~

Queue depth cần được diễn giải cùng capacity:

- **Bounded queue:** có giới hạn rõ ràng; khi gần đầy, hệ thống tiến gần điểm từ chối hoặc áp dụng rejection policy.
- **Unbounded queue:** không có giới hạn dung lượng hữu hạn theo cấu hình queue; backlog có thể tiếp tục tăng nếu producer nhanh hơn consumer.
- **SynchronousQueue:** không lưu task chờ theo cách queue thông thường; handoff chỉ thành công khi có worker nhận task. Queue depth thường bằng 0 nhưng điều đó không chứng minh pool không quá tải.

Với queue hữu hạn, có thể theo dõi:

~~~text
queue_utilization = queue_depth / queue_capacity
~~~

Chỉ tính khi capacity là số hữu hạn và lớn hơn 0. Với queue không giới hạn hoặc SynchronousQueue, không nên tạo tỷ lệ này bằng một mẫu số giả định.

### Queue depth tăng nói lên điều gì?

Nếu tốc độ task đến cao hơn tốc độ worker hoàn tất, queue có xu hướng tăng. Tuy nhiên, một đợt tăng ngắn có thể được xử lý sau đó. Điều đáng quan tâm là:

- Queue depth có tăng liên tục qua nhiều cửa sổ hay không.
- Queue có giảm khi traffic hạ hay không.
- Queue wait time có tăng cùng queue depth hay không.
- Remaining capacity còn bao nhiêu.
- Rejection có bắt đầu xuất hiện hay không.
- Worker active và CPU có đang ở giới hạn hay không.

Một queue depth thấp không bảo đảm task không chờ lâu. Ví dụ một task duy nhất bị kẹt trong worker có thể làm queue nhỏ nhưng latency của task đó rất lớn.

### Vì sao unbounded queue nguy hiểm?

Executors.newFixedThreadPool(n) dùng số worker cố định và hàng đợi không giới hạn. Khi producer gửi nhanh hơn năng lực xử lý, queue giữ thêm task và các object được task tham chiếu. Điều này có thể làm:

- Heap tăng do task, payload, closure và context đang chờ.
- Task age và thời gian phản hồi tăng.
- Công việc hết deadline trước khi được chạy.
- Các tài nguyên đã được task acquire trước khi enqueue bị giữ lâu.
- Ứng dụng không phát rejection sớm để tạo backpressure.

Queue không tạo thêm công suất. Nó chỉ trì hoãn thời điểm hệ thống phải xử lý chênh lệch giữa tốc độ đến và tốc độ hoàn tất.

## 5. Task age: không chỉ đếm số task

Task age mô tả thời gian task đã tồn tại hoặc chờ trong hệ thống. Cần định nghĩa rõ mốc bắt đầu và kết thúc để tránh các dashboard dùng cùng tên nhưng đo những đại lượng khác nhau.

Có ít nhất bốn khoảng thời gian hữu ích:

| Đại lượng | Cách tính | Ý nghĩa |
|---|---|---|
| Queue wait | start time − enqueue time | Task chờ worker bao lâu trước khi bắt đầu |
| Execution time | finish time − start time | Worker mất bao lâu để thực thi |
| End-to-end task time | finish time − enqueue time | Tổng thời gian task ở trong executor |
| Oldest queued age | now − enqueue time của task chờ lâu nhất | Task đang chờ lâu nhất đã tồn tại bao lâu |

Queue wait và execution time cần được đo riêng. Nếu chỉ đo end-to-end time, khó biết chậm do backlog hay do chính logic task.

### Đo bằng đồng hồ đơn điệu

Trong Java, dùng System.nanoTime() để đo khoảng thời gian. Không dùng System.currentTimeMillis() cho duration vì đồng hồ lịch có thể bị điều chỉnh.

Ví dụ wrapper đo queue wait và execution time:

~~~java
final class TimedRunnable implements Runnable {
    private final Runnable delegate;
    private final long enqueuedNanos = System.nanoTime();
    private final Timer queueWait;
    private final Timer executionTime;
    private final Counter taskFailures;

    TimedRunnable(
            Runnable delegate,
            Timer queueWait,
            Timer executionTime,
            Counter taskFailures) {
        this.delegate = delegate;
        this.queueWait = queueWait;
        this.executionTime = executionTime;
        this.taskFailures = taskFailures;
    }

    @Override
    public void run() {
        long startedNanos = System.nanoTime();
        queueWait.record(
                startedNanos - enqueuedNanos,
                TimeUnit.NANOSECONDS
        );

        try {
            delegate.run();
        } catch (RuntimeException | Error failure) {
            taskFailures.increment();
            throw failure;
        } finally {
            executionTime.record(
                    System.nanoTime() - startedNanos,
                    TimeUnit.NANOSECONDS
            );
        }
    }
}
~~~

Ví dụ dùng Timer và Counter của Micrometer (các kiểu thuộc package io.micrometer.core.instrument); import và cấu hình registry được lược bỏ. Tạo wrapper ngay trước khi gọi execute() hoặc submit() để thời điểm enqueuedNanos gần với thời điểm gửi task. Nếu tạo wrapper rồi giữ trong một cấu trúc khác lâu trước khi submit, queue wait sẽ tính cả thời gian chờ trước enqueue và không còn chính xác.

Khi dùng submit(), executor bọc Runnable/Callable trong FutureTask. Wrapper ở bên trong vẫn đo được thời điểm task thực sự bắt đầu và kết thúc, nhưng lỗi có thể được FutureTask giữ lại thay vì thoát khỏi worker. Nếu cần đo thời gian task bị hủy trước khi chạy, phải instrument thêm đường cancellation/removal; run() sẽ không được gọi trong trường hợp task chưa bắt đầu.

### Đo oldest queued age

Để biết task chờ lâu nhất, cần lưu enqueue timestamp cùng task và quan sát timestamp của task cũ nhất còn trong queue. Với queue FIFO, phần tử đầu queue thường là task chờ lâu nhất, nhưng chỉ đúng khi thứ tự queue và wrapper cho phép truy cập timestamp đó.

Không nên quét toàn bộ queue ở tần suất scrape cao nếu queue có thể rất lớn. Iterator có thể cần duyệt nhiều phần tử và làm tăng chi phí quan sát. Có thể dùng queue/task tracker riêng để cập nhật thời điểm enqueue/dequeue, hoặc lấy mẫu có giới hạn. Phải tính cả task bị hủy và bị loại bỏ để timestamp cũ không tồn tại mãi trong tracker.

## 6. Phân biệt task age với deadline

Task age là thời gian đã trôi qua. Deadline là thời điểm cuối cùng task còn có giá trị nghiệp vụ. Hai đại lượng có liên quan nhưng không giống nhau.

Ví dụ một task export có deadline 30 giây:

- Queue wait 2 giây, execution 5 giây: hoàn thành trong deadline.
- Queue wait 28 giây, execution 5 giây: task hoàn tất sau deadline.
- Queue wait 35 giây: task đã hết hạn trước khi worker bắt đầu.

Một queue có task age cao có thể chứa công việc đã hết hạn và không còn hữu ích. Khi task có deadline, nên kiểm tra deadline trước khi bắt đầu xử lý và quyết định bỏ hoặc hủy theo hợp đồng nghiệp vụ. Không giữ task quá hạn chỉ để tăng completed count.

Có thể theo dõi:

- Số task hết hạn trước khi bắt đầu.
- Số task hoàn tất sau deadline.
- Deadline slack tại thời điểm bắt đầu.
- Queue wait p50/p95/p99 so với phần ngân sách thời gian dành cho executor.

## 7. Đo rejection và chính sách khi queue đầy

Rejection xảy ra khi executor không thể nhận task theo trạng thái và cấu hình hiện tại, ví dụ executor đã shutdown hoặc không thể thêm task mới và không thể tạo thêm worker.

ThreadPoolExecutor nhận một RejectedExecutionHandler. Các policy mặc định có hành vi khác nhau:

| Policy | Hành vi | Metric nên ghi |
|---|---|---|
| AbortPolicy | Ném RejectedExecutionException | Rejection count và nguyên nhân |
| CallerRunsPolicy | Chạy task trên thread gọi nếu executor chưa shutdown | Caller-runs count; đây là backpressure/fallback |
| DiscardPolicy | Bỏ task mới mà không báo lỗi | Discarded task count |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Evicted task count và retry/submit result |

Không nên coi mọi policy là cùng một loại rejection. Với AbortPolicy, task bị từ chối và caller nhận exception. Với CallerRunsPolicy, task có thể được chạy trên caller, làm chậm producer. Với DiscardPolicy, task bị bỏ im lặng. Với DiscardOldestPolicy, task cũ trong queue bị loại bỏ để nhường chỗ cho task mới.

### Đếm rejection với AbortPolicy

Có thể bọc handler để tăng counter trước khi chuyển tiếp:

~~~java
LongAdder rejectedTasks = new LongAdder();

RejectedExecutionHandler countingAbortPolicy = (task, pool) -> {
    rejectedTasks.increment();
    new ThreadPoolExecutor.AbortPolicy()
            .rejectedExecution(task, pool);
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        threadFactory,
        countingAbortPolicy
);
~~~

Counter chỉ tăng khi executor gọi handler từ chối. AbortPolicy tiếp tục ném RejectedExecutionException để caller xử lý. Caller vẫn cần quyết định trả lỗi, retry có giới hạn hoặc chuyển công việc sang một cơ chế khác.

Ví dụ lược bỏ import cho LongAdder, RejectedExecutionHandler, ArrayBlockingQueue và phần khai báo threadFactory. Trong ứng dụng, counter nên được đăng ký với hệ thống metrics thay vì chỉ giữ trong biến cục bộ.

### Đo CallerRunsPolicy

Nếu dùng CallerRunsPolicy, nên có metric riêng cho số task được thực thi trên caller thread. Đây là tín hiệu pool đã yêu cầu producer tự gánh một phần công việc. Nếu executor đã shutdown, CallerRunsPolicy mặc định không chạy task; task bị bỏ qua. Cần phân biệt trường hợp shutdown với fallback do saturation.

### Đo Discard và DiscardOldest

Các policy bỏ task cần counter riêng. Với DiscardOldestPolicy, phải ghi nhận task cũ bị evict chứ không chỉ đếm lần handler được gọi; task mới có thể được submit lại thành công. Nếu task giữ buffer, file hoặc resource lease, đường discard cần cleanup đúng ownership. Không dùng policy bỏ task cho công việc bắt buộc hoàn tất nếu không có cơ chế lưu lại hoặc báo thất bại.

## 8. Phân biệt rejection, caller-runs và task failure

Các chỉ số sau không thể thay thế nhau:

- **Rejected:** executor không nhận task theo admission policy.
- **Caller-runs:** task được thực thi trên thread gửi thay vì worker pool.
- **Discarded/evicted:** một task bị bỏ khỏi hệ thống hoặc queue.
- **Task failure:** task đã chạy nhưng kết thúc với lỗi.
- **Cancelled:** task bị yêu cầu hủy hoặc không còn cần thực hiện.

Nếu dashboard chỉ đếm RejectedExecutionException, sẽ bỏ sót task bị discard và caller-runs fallback. Nếu chỉ đếm task failure, sẽ bỏ sót công việc chưa từng được chạy.

Nên có metric riêng cho từng outcome và ghi rõ policy đang sử dụng. Nếu thay policy, cách diễn giải rejection dashboard cũng phải được cập nhật.

## 9. Ghép các metric để nhận diện tình trạng pool

Một metric đơn lẻ thường không đủ. Bảng dưới đây mô tả các mẫu thường gặp:

| Active | Queue depth/age | Rejection | Diễn giải có thể có |
|---|---|---|---|
| Thấp | Thấp | Không | Pool còn dư năng lực hoặc tải thấp |
| Cao | Thấp | Không | Worker đang bận; chưa chắc quá tải nếu latency và throughput tốt |
| Cao | Tăng liên tục | Không hoặc tăng | Producer gửi nhanh hơn công suất; backlog đang tích lũy |
| Cao | Gần capacity, oldest age tăng | Tăng | Pool đã chạm giới hạn tiếp nhận |
| Thấp | Cao và task age cao | Không | Task có thể bị kẹt do worker không tiến triển, lock hoặc dependency; hoặc cấu hình pool không phù hợp |
| Cao | Thấp | Caller-runs tăng | Producer đang tự chạy task vì pool không nhận thêm |
| Thấp | Thấp | Rejection tăng | Kiểm tra executor shutdown, policy, task handoff hoặc metric sai |
| Cao | Queue thấp, execution time tăng | Không | Task xử lý chậm hơn, dependency chậm hoặc chi phí công việc tăng |

Khi đọc mẫu, hãy đối chiếu thêm CPU, thread state, GC, downstream latency, connection pool và request rate. Ví dụ active cao, CPU thấp, execution time cao có thể là worker đang chờ database. Tăng số worker trong trường hợp đó có thể làm connection pool hoặc database quá tải hơn.

## 10. Dashboard nên có những biểu đồ nào?

Một dashboard vận hành executor có thể chia thành bốn nhóm:

**Worker capacity**

- Active workers.
- Current pool size và maximum pool size.
- Active ratio.
- Worker created/replaced nếu có instrument.
- Tổng JVM thread và thread state để có bối cảnh.

**Queue và độ trễ**

- Queue depth và capacity.
- Queue utilization với bounded queue.
- Remaining capacity.
- Queue wait p50/p95/p99.
- Oldest queued age.
- Execution time p50/p95/p99.

**Admission và outcome**

- Rejection rate.
- Caller-runs count/rate.
- Discarded/evicted task count.
- Task failure và cancellation.
- Task completed rate.

**Tác động runtime**

- Process/container CPU và CPU throttling.
- Heap used, post-GC occupancy và allocation rate.
- GC pause/overhead.
- Connection pool active/pending.
- Downstream latency và timeout.

Đặt các biểu đồ theo cùng trục thời gian để thấy chuỗi sự kiện. Ví dụ, queue wait tăng trước rejection; CPU throttling tăng cùng execution time; hoặc connection pool pending tăng trước khi worker active đạt cực đại.

## 11. Thiết kế metric có tên và nhãn nhất quán

Có thể tổ chức metric theo dạng tên khái niệm như:

| Metric | Loại | Đơn vị |
|---|---|---|
| executor_active_threads | Gauge | thread |
| executor_pool_size | Gauge | thread |
| executor_max_pool_size | Gauge | thread |
| executor_queue_depth | Gauge | task |
| executor_queue_capacity | Gauge | task |
| executor_queue_wait_seconds | Histogram/Timer | giây |
| executor_task_execution_seconds | Histogram/Timer | giây |
| executor_oldest_queued_age_seconds | Gauge | giây |
| executor_rejected_total | Counter | task |
| executor_caller_runs_total | Counter | task |
| executor_discarded_total | Counter | task |
| executor_task_failed_total | Counter | task |
| executor_task_completed_total | Counter | task |

Đây là tên metric gợi ý, không phải tên bắt buộc của một thư viện. Hãy dùng naming convention của hệ thống giám sát đang triển khai.

Nhãn (label/tag) nên có cardinality thấp, ví dụ:

- service
- executor_name
- workload_type
- outcome
- rejection_policy

Tránh dùng request ID, user ID, task ID, URL đầy đủ hoặc exception message làm label vì số lượng giá trị có thể tăng không giới hạn và làm hệ thống metrics tốn bộ nhớ. Các giá trị chi tiết nên nằm trong log hoặc trace có kiểm soát.

Counter nên tăng đơn điệu và dashboard tính rate theo cửa sổ. Gauge thể hiện snapshot hiện tại. Histogram/Timer phù hợp với queue wait và execution time vì cần phân vị và phân phối, không chỉ giá trị trung bình.

## 12. Chọn ngưỡng cảnh báo theo hành vi, không chỉ theo một con số

Không có một ngưỡng active ratio hoặc queue utilization phù hợp cho mọi executor. Ngưỡng cần dựa trên SLO, capacity, độ biến động workload và thời gian phục hồi.

Một số điều kiện cảnh báo có ích:

- Queue depth tăng liên tục trong nhiều cửa sổ và queue wait p95 vượt ngân sách.
- Oldest queued age tiến gần deadline của loại task.
- Rejection rate khác 0 trong workload vốn không chấp nhận từ chối.
- Caller-runs tăng đột ngột và request latency tăng.
- Discarded task count khác 0 đối với loại công việc bắt buộc.
- Active workers luôn ở mức tối đa cùng với queue age tăng.
- Completed rate thấp hơn arrival rate kéo dài.
- Worker count giảm bất thường hoặc executor shutdown ngoài dự kiến.

Có thể tách mức cảnh báo:

- **Warning:** queue age hoặc queue utilization tăng nhưng còn trong thời gian phục hồi.
- **Critical:** rejection/discard xảy ra, deadline bị vi phạm hoặc queue không thể drain.
- **Incident:** backlog tăng kéo dài, task quan trọng mất hoặc downstream/runtime bị ảnh hưởng.

Cần thêm thời gian duy trì điều kiện (for duration) để tránh alert nhấp nháy do một burst ngắn. Tuy nhiên, với task có deadline ngắn hoặc policy discard, có thể cần cảnh báo ngay khi sự kiện xảy ra.

## 13. Ví dụ tính backlog và thời gian drain

Giả sử một executor hoàn tất trung bình 400 task/giây nhưng producer gửi 520 task/giây trong 2 phút.

Tốc độ backlog tăng xấp xỉ:

~~~text
520 - 400 = 120 task/giây
~~~

Sau 120 giây, backlog có thể tăng thêm:

~~~text
120 x 120 = 14.400 task
~~~

Đây là ước lượng khi tốc độ đến và công suất xử lý không đổi, mọi task đều được giữ trong queue và không có task bị từ chối/hủy.

Sau burst, giả sử producer giảm xuống 300 task/giây, executor vẫn xử lý được 400 task/giây. Công suất dư để drain queue là:

~~~text
400 - 300 = 100 task/giây
~~~

Thời gian drain lý tưởng:

~~~text
14.400 / 100 = 144 giây
~~~

Vì vậy, traffic đầu vào giảm không có nghĩa pool đã phục hồi ngay. Queue depth và oldest queued age cần tiếp tục được theo dõi cho đến khi backlog được xử lý. Nếu task hết deadline trước khi chạy, nên áp dụng chính sách expire/cancel có kiểm soát thay vì tiếp tục giữ backlog vô ích.

## 14. Các lỗi quan sát thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ theo dõi active thread | Không thấy task đang chờ và tuổi backlog | Ghép active với queue depth và queue wait |
| Coi active là CPU utilization | Worker có thể đang block I/O hoặc chờ lock | Theo dõi CPU và thread state riêng |
| Chỉ xem queue depth | Một task có thể chờ rất lâu dù queue nhỏ | Đo queue wait và oldest queued age |
| Dùng queue depth/capacity cho unbounded queue | Không có capacity hữu hạn để tính tỷ lệ | Ghi rõ queue type và bỏ utilization ratio khi không xác định |
| Chỉ đếm RejectedExecutionException | Bỏ sót caller-runs và silent discard | Instrument từng policy và outcome |
| Dùng task count làm số task đang chờ | Task count là số tích lũy/ước lượng | Dùng queue size cho backlog snapshot |
| Đo thời gian bằng currentTimeMillis | Wall clock có thể bị điều chỉnh | Dùng nanoTime cho duration |
| Quét toàn bộ queue ở mỗi lần scrape | Có thể tăng overhead khi queue lớn | Dùng tracker hoặc sampling có giới hạn |
| Dùng task ID làm metric label | Cardinality tăng không giới hạn | Đưa ID vào log/trace, giữ label tổng quát |
| Chỉ cảnh báo khi CPU cao | Pool có thể nghẽn do I/O, lock hoặc downstream | Ghép queue age, pool wait và dependency metrics |

## 15. Quy trình triển khai đo lường

1. **Đặt tên executor:** mỗi pool có tên ổn định theo chức năng để metric và log phân biệt được.
2. **Lấy snapshot worker:** active, pool size, core/max và completed task count.
3. **Đo queue:** depth, capacity, remaining capacity và loại queue.
4. **Instrument task:** ghi enqueue, start và finish bằng đồng hồ đơn điệu.
5. **Instrument rejection policy:** đếm reject, caller-runs, discard và evict theo đúng hành vi.
6. **Xuất metric:** dùng gauge cho snapshot, counter cho sự kiện tích lũy, histogram cho thời gian.
7. **Ghép runtime metrics:** CPU, GC, heap, thread state, connection pool và downstream latency.
8. **Thiết lập cảnh báo:** dựa trên SLO, deadline, capacity và xu hướng kéo dài.
9. **Kiểm thử quá tải:** gửi task nhanh hơn công suất để xác minh queue tăng, task age và policy hoạt động đúng.
10. **Kiểm thử phục hồi:** giảm tải và đo thời gian drain backlog, đồng thời kiểm tra task hết hạn và task bị bỏ.

Khi thêm instrumentation, cần kiểm soát overhead. Metric recording nên nhẹ, không gọi network đồng bộ trong worker và không tạo object lớn cho mỗi lần scrape. Nếu wrapper task có chi phí đáng kể, benchmark nó dưới tải đại diện.

## 16. Checklist review

- [ ] Active worker được phân biệt với tổng JVM thread và CPU utilization.
- [ ] Có pool size, core size, maximum size và active count.
- [ ] Queue depth được đọc cùng queue type và capacity.
- [ ] Không tính queue utilization khi capacity không hữu hạn hoặc không xác định.
- [ ] Có queue wait và execution time riêng biệt.
- [ ] Có oldest queued age hoặc cách phát hiện task chờ quá lâu.
- [ ] Duration dùng System.nanoTime().
- [ ] Rejection được đếm theo policy thực tế.
- [ ] Caller-runs, discard và evict được đo riêng.
- [ ] Task failure, cancellation và rejection không bị gộp chung.
- [ ] Metric label có cardinality thấp.
- [ ] Dashboard ghép executor với CPU, GC, heap và dependency.
- [ ] Cảnh báo dựa trên SLO, deadline và xu hướng backlog.
- [ ] Đã thử burst, saturation, rejection và recovery.

Đo active thread cho biết worker đang bận đến đâu; queue depth cho biết backlog hiện tại; task age cho biết công việc phải chờ bao lâu; rejection cho biết hệ thống phản ứng thế nào khi không thể nhận thêm việc. Khi các số liệu được định nghĩa rõ, đo cùng một trục thời gian và ghép với CPU, GC cùng dependency metrics, đội vận hành có thể phát hiện pool bão hòa sớm, xác định điểm nghẽn và chọn cách giới hạn tải phù hợp.

