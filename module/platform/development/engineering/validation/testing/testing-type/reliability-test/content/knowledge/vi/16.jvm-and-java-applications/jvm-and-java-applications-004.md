# Thread leak, deadlock và tác vụ không kết thúc

Ứng dụng Java có thể vẫn nhận request nhưng dần mất khả năng phục vụ vì số thread tăng liên tục, một nhóm thread bị kẹt chờ khóa, hoặc tác vụ nền không bao giờ kết thúc. Những lỗi này thường không làm tiến trình dừng ngay. Chúng làm cạn thread pool, giữ connection và bộ nhớ, tăng latency, tạo hàng đợi ngày càng dài rồi lan thành sự cố availability.

Kiểm thử độ tin cậy cần phát hiện được các vấn đề về vòng đời thread và tác vụ trong điều kiện tải bình thường, tải kéo dài và khi dependency gặp lỗi. Bài học này tập trung vào thread leak, deadlock, starvation, tác vụ bị treo hoặc không phản hồi cancellation, cách quan sát JVM và cách chứng minh hệ thống phục hồi. Nội dung gắn với mục tiêu SLI/SLO, fault injection, kiểm thử chạy dài hạn và bằng chứng RTO/RPO của module kiểm thử độ tin cậy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thread leak, deadlock, livelock, starvation và tác vụ bị treo.
- Nhận diện các nguyên nhân thường gặp trong thread pool, executor, lock và mã xử lý bất đồng bộ.
- Thiết kế vòng đời task có timeout, cancellation và shutdown rõ ràng.
- Thu thập thread dump, JFR và metric JVM để xác định thread bị kẹt hoặc tăng bất thường.
- Tạo kịch bản fault injection và soak test để phát hiện lỗi chỉ xuất hiện sau thời gian dài.
- Xác minh việc phục hồi sau khi dependency chậm, worker bị kẹt hoặc một nhóm thread không còn tiến triển.
- Đo SLI/SLO, thời gian phát hiện, thời gian giải phóng tài nguyên và RTO/RPO bằng bằng chứng có thể truy vết.

## 1. Phân biệt các dạng lỗi thread và task

Các triệu chứng có thể giống nhau: request chậm, queue tăng và CPU hoặc memory thay đổi. Cần phân loại đúng để chọn phép đo và cách khắc phục.

| Vấn đề | Ý nghĩa | Dấu hiệu thường gặp |
|---|---|---|
| Thread leak | Thread được tạo hoặc giữ lại mà không được kết thúc theo vòng đời dự kiến | Số thread tăng theo thời gian hoặc sau mỗi đợt tải không trở về baseline |
| Deadlock | Hai hay nhiều thread chờ tài nguyên do nhau giữ, tạo chu trình chờ | Các thread đứng yên ở trạng thái BLOCKED hoặc WAITING; không có tiến triển |
| Starvation | Một thread hoặc nhóm task liên tục không được cấp CPU, lock hoặc slot thực thi | Một số task chờ rất lâu dù hệ thống vẫn xử lý task khác |
| Livelock | Các thread vẫn hoạt động nhưng liên tục phản ứng qua lại mà không hoàn tất công việc | CPU có thể cao, log lặp, số thao tác tăng nhưng trạng thái không tiến triển |
| Hung/stuck task | Task bị chặn ở I/O, lock, dependency hoặc vòng lặp không có điều kiện thoát | Một số task có thời gian chạy vượt xa giới hạn và giữ tài nguyên |
| Thread pool exhaustion | Pool không còn thread rảnh để nhận công việc mới | Queue tăng, request bị từ chối hoặc chờ lâu dù số thread không tăng |
| Resource leak gắn với thread | Thread giữ ThreadLocal, context, classloader hoặc resource sau khi công việc xong | Heap tăng, connection/file descriptor không được giải phóng, redeploy gặp lỗi |

Thread leak không nhất thiết là một thread mới được tạo trong mọi request. Một executor không được shutdown, một scheduled task giữ tham chiếu lâu dài hoặc ThreadLocal không được xóa trong thread pool cũng có thể giữ tài nguyên qua nhiều vòng xử lý. Ngược lại, số thread cao nhưng ổn định có thể là thiết kế hợp lệ; cần so sánh với baseline, cấu hình pool và mức tải.

## 2. Thread leak trong ứng dụng Java

### 2.1. Tạo thread không có giới hạn

Một anti-pattern là tạo thread mới cho mỗi request hoặc mỗi tác vụ mà không giới hạn concurrency. Khi tải tăng, số thread có thể tăng nhanh hơn khả năng xử lý. Mỗi platform thread tiêu thụ stack và tài nguyên native; quá nhiều thread làm tăng chi phí context switch, bộ nhớ và áp lực lên scheduler.

Ví dụ không an toàn:

```java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
```

Đoạn mã này không quản lý số lượng thread, backpressure, timeout hay shutdown. Nếu dependency chậm, các thread tích lũy và giữ request cùng tài nguyên liên quan.

Nên dùng executor có giới hạn, queue có dung lượng phù hợp và chính sách từ chối rõ ràng. Ví dụ minh họa:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Các con số chỉ là ví dụ. Kích thước pool và queue phải dựa trên thời gian xử lý, concurrency, tài nguyên downstream và SLO. Chính sách từ chối phải được chuyển thành phản hồi có thể quan sát; không được âm thầm bỏ task.

### 2.2. Executor không được đóng

Executor tạo thread có thể giữ các thread sống sau khi phần nghiệp vụ đã kết thúc. Tình huống thường gặp là tạo executor trong method hoặc theo từng request nhưng không gọi shutdown, hoặc khởi động scheduler mà không quản lý vòng đời.

```java
void startWork() {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(this::runBackgroundWork);
    // Không có shutdown hoặc chủ sở hữu vòng đời rõ ràng.
}
```

Hãy xác định ai sở hữu executor, khi nào nó được tạo, khi nào dừng nhận task mới và ai chờ task đang chạy hoàn tất. Executor dùng chung ở cấp ứng dụng thường cần được quản lý bởi lifecycle của application/container.

### 2.3. ThreadLocal và context bị giữ lại

ThreadLocal hữu ích để lưu context theo thread, nhưng thread pool tái sử dụng thread giữa nhiều request. Nếu không gọi `remove()` trong `finally`, dữ liệu của request trước có thể tồn tại khi thread xử lý request sau. Giá trị lớn hoặc tham chiếu tới classloader có thể làm tăng heap và gây lỗi khi redeploy.

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

Kiểm thử cần xác minh context được xóa cả khi xử lý thành công, exception, timeout và cancellation. Không chỉ kiểm tra số thread; cần quan sát heap, retained object và context có bị rò rỉ giữa request hay không.

### 2.4. Tác vụ định kỳ và listener

Scheduled executor, listener, callback hoặc consumer có thể giữ thread sống lâu hơn dự kiến. Cần có cơ chế unregister/close khi component dừng. Với tác vụ định kỳ, xác định hành vi khi một lần chạy lâu hơn chu kỳ tiếp theo, khi task ném exception và khi shutdown xảy ra giữa một lần chạy.

Một scheduled task bị lỗi có thể ngừng chạy các lần tiếp theo tùy API và cách bọc exception. Ngược lại, một task không bao giờ kết thúc có thể khiến lịch chạy bị trễ kéo dài. Cả hai trường hợp cần metric cho last-success time, duration, failure và số lần chạy bị bỏ lỡ.

## 3. Deadlock, starvation và livelock

### 3.1. Deadlock do thứ tự khóa

Deadlock thường xuất hiện khi các thread lấy nhiều lock theo thứ tự khác nhau.

```text
Thread A: giữ Lock 1 -> chờ Lock 2
Thread B: giữ Lock 2 -> chờ Lock 1
```

Không thread nào có thể tiếp tục vì mỗi thread chờ tài nguyên do thread kia giữ. Một deadlock có thể chỉ ảnh hưởng một phần request hoặc một luồng xử lý nền, khiến hệ thống có vẻ vẫn sống.

Biện pháp thiết kế:

- Quy định thứ tự lấy lock thống nhất trong toàn bộ codebase.
- Giữ critical section ngắn và tránh gọi dependency bên ngoài khi đang giữ lock.
- Dùng `tryLock` với timeout khi phù hợp, sau đó xử lý thất bại rõ ràng.
- Giảm số lock cần giữ đồng thời hoặc thay bằng cấu trúc dữ liệu concurrent phù hợp.
- Không gọi callback không kiểm soát hoặc thực thi mã tùy biến trong khi giữ lock.

Ví dụ dùng timeout với `ReentrantLock`:

```java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    recordLockContention();
    throw new LockUnavailableException();
}
```

Timeout tránh chờ vô hạn nhưng không tự sửa nguyên nhân tranh chấp. Cần đo tỷ lệ timeout và bảo đảm nhánh thất bại không làm mất cập nhật hoặc tạo trạng thái nghiệp vụ không hợp lệ.

### 3.2. Deadlock qua resource khác

Deadlock không chỉ liên quan đến `synchronized` hoặc `Lock`. Có thể xảy ra khi thread giữ connection database rồi chờ một task khác trong cùng pool; task đó lại cần connection hoặc slot pool đang bị giữ. Một thread có thể chờ `Future.get()` trong khi task được submit vào chính executor đã hết thread rảnh.

Ví dụ: tất cả thread của pool cha đều submit task con vào cùng pool rồi chờ kết quả. Không còn thread nào để chạy task con. Đây là thread starvation deadlock. Hãy tránh blocking wait trong cùng pool khi task con cần slot từ pool đó; cân nhắc tách executor, dùng composition bất đồng bộ hoặc tăng giới hạn theo phân tích tài nguyên.

### 3.3. Starvation

Starvation xảy ra khi một task liên tục không được cấp tài nguyên cần thiết. Nguyên nhân có thể là:

- Một số task dài chiếm toàn bộ thread pool.
- Task ưu tiên thấp không bao giờ được chọn khi tải ưu tiên cao liên tục đến.
- Một thread giữ lock quá lâu hoặc lock không công bằng.
- Blocking I/O chiếm worker vốn được thiết kế cho tác vụ ngắn.
- Queue không có phân vùng hoặc cơ chế công bằng giữa các loại công việc.

Kiểm thử nên đo queue wait time và tuổi task lâu nhất, không chỉ đo task duration. Một hệ thống có throughput cao vẫn có thể vi phạm SLO nếu một nhóm request bị chờ vô hạn.

### 3.4. Livelock

Trong livelock, các thread vẫn chạy nhưng liên tục nhường, retry hoặc thay đổi trạng thái theo cách không tạo tiến triển. Ví dụ, hai tiến trình liên tục phát hiện xung đột rồi cùng rollback và thử lại gần như đồng thời. CPU có thể cao nhưng số giao dịch hoàn tất thấp.

Jitter trong backoff, giới hạn retry, arbitration hoặc một bên chịu nhường theo quy tắc ổn định có thể giúp phá vòng lặp. Kiểm thử cần quan sát tiến triển nghiệp vụ, không chỉ kiểm tra thread còn RUNNABLE.

## 4. Tác vụ không kết thúc và cancellation

### 4.1. Vì sao task không dừng?

Một task có thể không kết thúc vì:

- Chờ I/O không có timeout.
- Chờ lock hoặc semaphore vô thời hạn.
- Vòng lặp không kiểm tra điều kiện dừng.
- Bỏ qua interrupt hoặc nuốt `InterruptedException`.
- Chờ Future/CountDownLatch/BlockingQueue vô hạn.
- Gọi dependency đang treo mà client không hỗ trợ cancellation.
- Chờ task con nhưng task con không có thread để chạy.

Mỗi thao tác blocking cần có chính sách timeout hoặc cancellation. Với vòng lặp dài, kiểm tra interruption hoặc cancellation token tại các điểm an toàn.

### 4.2. Interrupt là tín hiệu hợp tác

`Thread.interrupt()` không cưỡng bức dừng thread. Nó đặt trạng thái interrupt hoặc làm một số thao tác blocking ném `InterruptedException`. Code cần phản ứng đúng, giải phóng tài nguyên và kết thúc hoặc chuyển interruption lên caller.

```java
void pollUntilDone() throws InterruptedException {
    while (!isComplete()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        pollOnce();
        Thread.sleep(100);
    }
}
```

Nếu bắt `InterruptedException` mà không thể ném tiếp, thường cần khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()` sau khi xử lý cleanup. Không nên nuốt interruption rồi tiếp tục chạy như không có gì xảy ra.

### 4.3. Future.cancel và giới hạn của cancellation

`Future.cancel(true)` yêu cầu interrupt task nếu task đang chạy. Nó không bảo đảm task dừng ngay. Nếu task đang ở thư viện không phản hồi interrupt hoặc đang thực hiện native call, task có thể tiếp tục. Vì vậy, kiểm thử phải xác minh hành vi thực tế của dependency và driver, không chỉ kiểm tra `cancel()` trả về `true`.

Với mỗi task, ghi nhận:

- Thời điểm yêu cầu cancellation.
- Thời điểm task thực sự kết thúc.
- Thời gian giải phóng connection, lock và tài nguyên.
- Side effect đã commit hay chưa.
- Trạng thái cuối của operation và khả năng retry an toàn.

### 4.4. Shutdown executor

Một quy trình shutdown có kiểm soát thường gồm:

1. Ngừng nhận task mới.
2. Chờ task hiện tại hoàn tất trong thời hạn hữu hạn.
3. Nếu hết thời gian, yêu cầu cancellation hoặc interrupt theo chính sách.
4. Chờ thêm một khoảng giới hạn để task giải phóng tài nguyên.
5. Ghi nhận task còn chạy và quyết định xử lý theo lifecycle của ứng dụng.

Ví dụ:

```java
executor.shutdown();
if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    List<Runnable> pending = executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        log.warn("Executor did not terminate");
    }
}
```

Các khoảng chờ phải phù hợp với workload và thời hạn dừng ứng dụng. `shutdownNow()` chỉ cố gắng interrupt thread và trả về task chưa bắt đầu; nó không cưỡng bức kết thúc mã không hợp tác. Nếu task không thể dừng an toàn, cần có biện pháp cô lập hoặc giới hạn tác động ở cấp process/container.

## 5. Thread pool, queue và backpressure

Thread pool là cơ chế giới hạn concurrency và tái sử dụng thread. Cấu hình pool không phù hợp có thể tạo starvation hoặc che giấu sự cố bằng queue không giới hạn.

### 5.1. Pool quá nhỏ hoặc quá lớn

Pool quá nhỏ khiến task chờ lâu, đặc biệt khi thread bị block bởi I/O. Pool quá lớn có thể gây context switching, tăng stack memory và làm downstream quá tải. Với CPU-bound task, số thread thường cần gần với số core hữu dụng; với I/O-bound task, cần dựa trên thời gian chờ, throughput mục tiêu và giới hạn dependency.

Không áp dụng một công thức duy nhất cho mọi pool. Đo queue wait, active thread, task duration, CPU utilization, blocking time và downstream concurrency để điều chỉnh.

### 5.2. Queue không giới hạn

Một executor dùng unbounded queue có thể không tạo thêm thread sau core size và tiếp tục nhận task. Khi tốc độ đến lớn hơn tốc độ xử lý, queue tăng vô hạn, làm tăng memory và latency. Hệ thống có thể trông như không từ chối request nhưng thực tế không còn khả năng hoàn tất chúng trong SLO.

Queue nên có giới hạn phù hợp và chính sách khi đầy: reject, caller-runs (nếu an toàn), shed load hoặc đưa vào durable queue. Ghi nhận rejection và queue age như SLI.

### 5.3. Blocking và tách pool

Không nên để một pool phục vụ đồng thời các task ngắn, task blocking lâu và tác vụ nền quan trọng nếu chúng có thể làm nghẽn lẫn nhau. Dùng bulkhead hoặc executor riêng theo loại workload và dependency. Đặt giới hạn concurrency cho từng provider để tránh một sự cố downstream chiếm toàn bộ thread của ứng dụng.

### 5.4. Virtual threads

Virtual threads giúp giảm chi phí tạo và quản lý nhiều tác vụ chờ I/O trong các ứng dụng phù hợp. Tuy nhiên, chúng không loại bỏ giới hạn của database connection, file descriptor, API quota hoặc CPU. Một triệu virtual thread vẫn có thể tạo quá nhiều request đồng thời tới dependency.

Khi dùng virtual threads, cần kiểm thử concurrency thực tế, giới hạn bằng semaphore hoặc bulkhead ở tài nguyên hữu hạn, và quan sát pinning/blocking theo phiên bản JDK. Không xem việc chuyển sang virtual threads là cách tự động khắc phục deadlock, starvation hoặc task không phản hồi cancellation.

## 6. Quan sát và chẩn đoán trong JVM

### 6.1. Thread dump

Thread dump cho biết trạng thái thread, stack trace, monitor/lock đang chờ và quan hệ giữa các thread tại một thời điểm. Có thể dùng `jcmd` hoặc `jstack` trong môi trường được phép.

Ví dụ lệnh chẩn đoán:

```text
jcmd <pid> Thread.print
jstack <pid>
```

Thu thập nhiều thread dump cách nhau một khoảng thời gian khi nghi ngờ task bị treo. Một dump đơn lẻ chỉ cho biết snapshot; nhiều snapshot giúp xác định thread có tiến triển hay đứng ở cùng stack frame.

Khi đọc dump, chú ý:

- Thread ở trạng thái `BLOCKED`, `WAITING`, `TIMED_WAITING` hoặc `RUNNABLE`.
- Stack frame lặp lại ở cùng vị trí qua nhiều dump.
- Lock owner và các thread đang chờ lock đó.
- Thread pool worker đang chờ queue hay bị block trong dependency.
- Thread có tên bất thường hoặc số lượng tăng theo pattern.
- Deadlock report nếu JVM phát hiện chu trình monitor/ownable synchronizer.

Không kết luận mọi thread `RUNNABLE` đều đang dùng CPU; trạng thái này có thể bao gồm thread đang chờ ở native I/O tùy cách JVM hiển thị. Đối chiếu CPU sample và JFR để hiểu chính xác.

### 6.2. ThreadMXBean

`ThreadMXBean` cung cấp số thread hiện tại, peak thread count, daemon thread count và khả năng phát hiện deadlock. Ví dụ:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int live = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long[] deadlocked = bean.findDeadlockedThreads();

if (deadlocked != null && deadlocked.length > 0) {
    ThreadInfo[] info = bean.getThreadInfo(deadlocked, true, true);
    // Gửi thông tin đã lọc tới hệ thống chẩn đoán.
}
```

Không gửi toàn bộ dữ liệu nhạy cảm hoặc stack trace không giới hạn vào metric. Có thể lưu dump trong hệ thống log/diagnostic có quyền truy cập kiểm soát và dùng metric tổng hợp để cảnh báo.

### 6.3. Java Flight Recorder (JFR)

JFR giúp quan sát thread scheduling, contention, monitor wait, park, socket I/O, allocation và các sự kiện JVM khác với overhead thường thấp khi cấu hình phù hợp. Dùng JFR để đối chiếu thời điểm thread bắt đầu chờ, lock contention tăng và request latency xấu đi.

Trong kiểm thử chạy dài hạn, có thể dùng recording theo thời gian hoặc cấu hình continuous recording phù hợp. Lưu ý dung lượng, retention và thông tin nhạy cảm có thể xuất hiện trong event. Xác định quyền truy cập và thời gian lưu trước khi bật ở môi trường production.

### 6.4. Metric vận hành

Các metric nên theo dõi:

| Nhóm | Metric | Dấu hiệu cần điều tra |
|---|---|---|
| JVM thread | Live, peak, daemon, started thread count | Tăng liên tục hoặc không trở về baseline sau tải |
| Executor | Pool size, active count, completed task, rejected task | Active chạm max, completion giảm, rejection tăng |
| Queue | Queue depth, oldest task age, wait time | Queue tăng liên tục hoặc task già vượt ngưỡng |
| Lock | Contention count/time, blocked thread | Thời gian chờ lock tăng hoặc một lock chi phối |
| Task | Duration, timeout, cancellation, task still running | Task vượt deadline hoặc không kết thúc sau cancel |
| CPU | Process CPU, thread CPU, run queue | Livelock hoặc vòng lặp tiêu tốn CPU |
| Memory | Heap, native memory, thread stack, GC | Tăng theo số thread hoặc context bị giữ |
| Resource | DB connection, file descriptor, socket | Thread giữ resource quá lâu hoặc leak liên quan |
| Nghiệp vụ | Request success, throughput, queue age, operation completion | Thread vẫn sống nhưng công việc không hoàn tất |

Metric cần được gắn với service, pool name và workload class. Không dùng thread ID hoặc request ID làm label có cardinality cao.

## 7. Thiết kế kiểm thử fault injection và soak test

Một số lỗi chỉ xuất hiện khi nhiều yếu tố kết hợp hoặc sau thời gian dài. Vì vậy cần cả kiểm thử ngắn có mục tiêu và kiểm thử chạy dài hạn.

### 7.1. Thread leak theo tải lặp

Tạo workload lặp lại theo chu kỳ: tăng tải, giữ ổn định, giảm tải và chờ hệ thống idle. Sau mỗi chu kỳ, đo live thread, peak, pool size, queue depth và heap. Nếu số thread tăng sau mỗi chu kỳ dù tải đã giảm, điều tra executor, scheduler, listener và task không kết thúc.

Tiêu chí không nên là số thread bằng 0 sau khi tải kết thúc. Pool có thể giữ thread để tái sử dụng. Tiêu chí đúng là số thread trở về hoặc ổn định quanh baseline đã định nghĩa, không tăng tuyến tính theo số request hoặc số chu kỳ.

### 7.2. Deadlock có kiểm soát

Trong môi trường test, tạo hai task lấy hai lock theo thứ tự ngược nhau để xác minh công cụ phát hiện deadlock và cảnh báo hoạt động. Thử thêm trường hợp lock contention cao nhưng không deadlock để tránh cảnh báo nhầm. Sau thử nghiệm, dừng tiến trình test hoặc giải phóng fixture; không tiêm deadlock vào workload production không được cô lập.

### 7.3. Dependency chậm làm task bị treo

Làm chậm một dependency hoặc giữ socket không phản hồi trong môi trường thử nghiệm. Xác minh timeout ở client, task kết thúc trong thời hạn, thread được trả về pool và connection được đóng hoặc tái sử dụng an toàn. Thử cả trường hợp dependency phục hồi sau timeout và response đến muộn.

### 7.4. Interrupt và cancellation

Gửi yêu cầu cancel trong khi task đang:

- Chờ `sleep`, `wait` hoặc `BlockingQueue`.
- Chờ lock bằng API có timeout.
- Đọc socket hoặc gọi HTTP/database.
- Chạy vòng lặp CPU-bound.
- Chờ Future hoặc semaphore.

Xác minh từng loại task phản hồi theo hợp đồng. Một số API không thể hủy tức thời; phải ghi nhận giới hạn và bảo đảm resource cap không bị vượt.

### 7.5. Executor saturation và starvation

Chiếm toàn bộ thread bằng task blocking dài, sau đó gửi task ngắn cần thiết cho health check hoặc request quan trọng. Xác minh bulkhead, executor tách biệt, queue limit và rejection policy bảo vệ chức năng quan trọng. Đo queue wait của từng workload class để phát hiện starvation.

### 7.6. Ma trận tình huống

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh |
|---|---|---|
| Tạo thread theo request | Tăng tải theo bậc và lặp nhiều chu kỳ | Thread count không tăng vô hạn; admission control hoạt động |
| Executor không shutdown | Tạo component lifecycle lặp trong test | Thread được kết thúc khi component dừng |
| ThreadLocal không cleanup | Gắn context lớn rồi tái sử dụng pool | Context không rò rỉ giữa request; heap không tăng bất thường |
| Deadlock hai lock | Hai task lấy lock theo thứ tự ngược | Thread dump/alert phát hiện chu trình; runbook thu thập bằng chứng |
| Thread starvation | Chiếm hết pool bằng task blocking | Task quan trọng không bị đói tài nguyên hoặc có timeout/reject rõ |
| Livelock | Tạo xung đột retry/nhường liên tục | CPU và attempt tăng nhưng progress thấp được phát hiện |
| Dependency treo | Giữ response hoặc I/O không hoàn tất | Timeout và cancellation giải phóng thread/resource |
| Bỏ qua interrupt | Dùng task thử nghiệm không kiểm tra interrupt | Giới hạn tài nguyên và shutdown timeout được xác minh |
| Queue tăng | Tạo tốc độ đến lớn hơn tốc độ xử lý | Queue có giới hạn, oldest age và rejection được cảnh báo |
| Shutdown giữa task | Dừng ứng dụng khi task đang chạy | Task hoàn tất hoặc bị hủy theo thời hạn; không mất trạng thái không rõ |
| Scheduled task lỗi | Làm task định kỳ ném exception | Lần chạy tiếp theo và cảnh báo tuân theo chính sách |
| Virtual thread concurrency cao | Tạo nhiều task chờ I/O trong test | Giới hạn downstream vẫn được giữ; không quá tải connection/quota |

## 8. Ví dụ chiến dịch kiểm thử: thread pool của dịch vụ thanh toán

Giả sử dịch vụ thanh toán dùng executor 16 thread để gọi provider. Khi provider chậm, các task giữ thread lâu hơn và queue tăng. Nếu task không phản hồi cancellation, một đợt lỗi ngắn có thể làm dịch vụ không nhận được giao dịch mới ngay cả sau khi provider phục hồi.

Quy trình kiểm thử:

1. Ghi baseline live/peak thread, pool active count, queue depth, queue wait, task duration, connection count, p95/p99 và success rate.
2. Chạy tải ổn định trong một khoảng đủ dài để xác định biến thiên bình thường.
3. Tiêm độ trễ vào provider theo từng mức; quan sát active thread, queue age và timeout.
4. Giữ một phần request quá thời hạn; xác minh cancellation và việc trả thread/connection về pool.
5. Tạo một nhóm task blocking để chiếm pool; gửi health check và giao dịch ưu tiên để kiểm tra bulkhead hoặc pool tách biệt.
6. Chạy chu kỳ tăng tải/giảm tải nhiều lần; so sánh thread count và heap sau mỗi chu kỳ.
7. Thu thread dump và JFR khi queue bắt đầu tăng; đối chiếu stack trace với task duration và provider latency.
8. Gỡ fault, xác minh queue drain, active thread trở về mức ổn định và request success phục hồi.
9. Đối soát giao dịch có timeout để xác định provider đã xử lý hay chưa; retry phải dùng idempotency key.

Tiêu chí đạt gồm: thread count ổn định quanh baseline; task không giữ thread vô hạn; queue không vượt giới hạn; task quan trọng không bị starvation; cancellation có hiệu lực trong thời gian mục tiêu; và giao dịch không bị nhân đôi khi response bị mất.

## 9. Kiểm thử chạy dài hạn

Soak test cần chạy đủ lâu để quan sát xu hướng, không chỉ một điểm đo. Thời lượng phụ thuộc chu kỳ workload, lịch job và tốc độ tích lũy tài nguyên. Nếu lỗi xuất hiện theo lịch hàng giờ hoặc mỗi lần redeploy, một bài test vài phút sẽ không phát hiện được.

Trong soak test:

- Giữ workload đại diện và bao gồm các chu kỳ cao điểm/thấp điểm.
- Lặp thao tác khởi tạo/dừng component nếu ứng dụng có lifecycle động.
- Bao gồm job định kỳ, retry, reconnect và rotation nếu chúng thuộc phạm vi.
- Theo dõi thread count, pool, queue, heap, native memory và file descriptor theo thời gian.
- Đo task completion rate, oldest task age và thời gian chờ lock.
- Lưu thread dump/JFR tại baseline, khi có dấu hiệu bất thường và sau khi phục hồi.
- So sánh xu hướng sau mỗi chu kỳ thay vì chỉ so sánh giá trị trung bình toàn bài.

Một hệ thống có thể có thread count ổn định nhưng queue age tăng, nghĩa là pool không leak nhưng throughput không theo kịp tải. Ngược lại, thread count tăng nhưng queue ổn định có thể do pool được scale theo chính sách. Phải đọc metric theo mối quan hệ và cấu hình thực tế.

## 10. SLI/SLO cho thread và task

Độ tin cậy không chỉ được đo bằng số thread. Cần đo khả năng hoàn tất công việc đúng hạn và duy trì tài nguyên trong giới hạn.

Các SLI hữu ích:

- Tỷ lệ task hoàn tất trong deadline theo workload class.
- Tỷ lệ task timeout, cancellation và cancellation không hoàn tất trong thời hạn.
- Thread count, peak thread và tốc độ tạo thread theo thời gian.
- Pool utilization, queue depth, queue wait và oldest task age.
- Rejected task rate và số task bị bỏ lỡ của scheduler.
- Lock contention time, số thread blocked và deadlock được phát hiện.
- Tỷ lệ task hoàn tất so với task nhận vào (progress/completion rate).
- Thời gian từ cancellation đến khi thread/resource được giải phóng.
- Tỷ lệ request nghiệp vụ thành công trong khi một pool hoặc dependency bị suy giảm.

Ví dụ SLO có thể yêu cầu 99% tác vụ request hoàn tất trong deadline; queue age không vượt ngưỡng đã thống nhất; không có deadlock trong chu kỳ kiểm thử; và thread count sau tải trở về vùng baseline. Giá trị cụ thể phải dựa trên yêu cầu dịch vụ, baseline và giới hạn JVM/container.

Không cảnh báo chỉ dựa trên một ngưỡng thread cố định nếu pool được phép scale. Dùng cả xu hướng, tốc độ tăng, active/idle ratio, queue age và task progress. Với deadlock, cảnh báo theo sự kiện và số thread liên quan; với starvation, cảnh báo khi task wait time vượt SLO dù throughput tổng vẫn cao.

## 11. RTO, RPO và bằng chứng phục hồi

Khi deadlock hoặc thread leak xảy ra, phục hồi có thể cần restart process, drain traffic, chuyển sang instance khác hoặc khởi động lại worker. RTO cần được đo từ lúc phát hiện/kích hoạt quy trình đến khi dịch vụ đạt lại mức hoạt động đã định nghĩa, bao gồm kiểm tra request và tác vụ nền.

RPO liên quan đến công việc đã được chấp nhận nhưng chưa có kết quả chắc chắn. Nếu process bị restart, task đang chạy có thể đã tạo side effect ở dependency. Cần biết operation nào đã commit, operation nào chưa bắt đầu và operation nào chưa rõ kết quả. Dùng durable queue, operation ID, idempotency và reconciliation để tránh mất hoặc nhân đôi công việc.

Bằng chứng cần lưu:

- Thread dump có timestamp trước, trong và sau sự cố.
- JFR hoặc CPU/lock profile phù hợp để giải thích thread behavior.
- Thread count, pool/queue metric, task duration và cancellation latency.
- Request ID, operation ID, trạng thái job và log side effect ở dependency.
- Thời điểm phát hiện, drain/restart/failover và lúc dịch vụ phục hồi.
- Kết quả đối soát task đang chạy, message chưa ack và giao dịch chưa rõ.
- RTO/RPO thực tế, sai lệch so với mục tiêu và quyết định xử lý thủ công.

Một bài kiểm thử đạt khi dịch vụ phục hồi trong RTO, công việc đã được xác nhận không mất vượt RPO, task không tạo side effect trùng, thread/queue trở lại trạng thái ổn định và các bằng chứng đủ để giải thích nguyên nhân cũng như xác minh kết quả.

## 12. Lỗi thường gặp khi kiểm thử

- **Chỉ nhìn số thread:** bỏ qua queue age, task progress, lock contention và tài nguyên được giữ.
- **Coi thread WAITING là lỗi:** thread pool worker chờ queue có thể là trạng thái bình thường.
- **Chỉ lấy một thread dump:** không phân biệt được thread đang chờ hợp lệ với thread bị treo lâu dài.
- **Cho rằng interrupt cưỡng bức dừng thread:** task có thể bỏ qua interrupt hoặc đang ở thư viện không hợp tác.
- **Dùng queue không giới hạn:** che saturation cho đến khi memory hoặc latency vượt giới hạn.
- **Không test shutdown:** executor và scheduler còn sống sau khi component dừng.
- **Không test tải lặp:** leak chỉ xuất hiện sau nhiều chu kỳ hoặc sau redeploy.
- **Không đối soát side effect:** task timeout có thể đã commit ở dependency.
- **Chỉ đo throughput:** task ưu tiên thấp có thể bị starvation dù throughput tổng vẫn tốt.
- **Cho rằng virtual thread loại bỏ giới hạn concurrency:** database và provider vẫn có capacity hữu hạn.

## 13. Quy trình thực hành tổng hợp

Trước kiểm thử:

1. Liệt kê thread pool, executor, scheduler, listener và loại task quan trọng.
2. Ghi baseline thread count, pool, queue, task duration, lock wait và tài nguyên liên quan.
3. Xác định deadline, cancellation, interruption, shutdown và rejection policy.
4. Xác định side effect, idempotency và cách đối soát task chưa rõ kết quả.
5. Đặt SLI/SLO, điều kiện dừng và tiêu chí phục hồi.

Trong kiểm thử:

1. Chạy workload ổn định rồi tăng tải theo bậc.
2. Tiêm dependency latency, blocking task, lock contention và cancellation.
3. Lặp chu kỳ tải/idle để phát hiện thread hoặc resource tích lũy.
4. Thu nhiều thread dump và JFR ở các thời điểm có ý nghĩa.
5. Đo queue age, task progress, cancellation latency và side effect.

Sau kiểm thử:

1. Gỡ fault, dừng task test và xác minh executor shutdown đúng.
2. Đối chiếu thread/pool/queue với baseline; xác minh không còn task test chạy sót.
3. Reconcile giao dịch hoặc job có kết quả chưa rõ.
4. So sánh SLI/SLO, RTO/RPO thực tế với mục tiêu.
5. Lưu dump, recording, cấu hình, experiment ID và runbook cập nhật.

Một ứng dụng Java đáng tin cậy không chỉ giữ số thread trong giới hạn. Nó phải bảo đảm task có vòng đời rõ ràng, lock không tạo chu trình chờ, pool có backpressure, cancellation được tôn trọng và công việc đã nhận có thể truy vết sau sự cố. Kiểm thử chạy dài hạn cùng thread dump, JFR và đối soát nghiệp vụ cung cấp bằng chứng rằng dịch vụ có thể tiếp tục hoặc phục hồi an toàn khi thread và task gặp vấn đề.
