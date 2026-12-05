# Nhận diện thread leak và lỗi không tạo được native thread

Platform thread trong Java gắn với một thread thực của hệ điều hành. Khi ứng dụng tạo quá nhiều platform thread, mỗi thread có thể tiêu thụ stack, native bookkeeping, kernel task resources và các object quản lý trên heap. Số thread tăng không kiểm soát làm tăng context switching, cạnh tranh CPU, memory usage và cuối cùng có thể khiến JVM không tạo thêm được thread.

Một lỗi thường gặp là `java.lang.OutOfMemoryError: unable to create native thread`. Thông báo này không nhất thiết có nghĩa Java heap đã đầy. JVM có thể không tạo được native thread vì tiến trình/container chạm giới hạn PID hoặc task của hệ điều hành, hết native memory/stack capacity, thiếu địa chỉ không gian ảo hoặc bị giới hạn bởi tài nguyên hệ thống khác.

Muốn xử lý đúng, cần phân biệt thread leak với thread pool đang giữ worker nhàn rỗi đúng thiết kế, thread starvation và deadlock. Sau đó kết hợp số liệu `ThreadMXBean`, thread dump, JFR, NMT, process/thread count, giới hạn PID của container và native memory để xác định nguồn tạo thread cũng như nguyên nhân không thể tạo thêm.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, timeout và giới hạn tải; theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Trọng tâm ở đây là quản lý vòng đời platform thread, đặt ngân sách thread và điều tra lỗi tạo native thread.

## 1. Platform thread tiêu thụ những tài nguyên nào?

Platform thread là thread Java được ánh xạ với thread của hệ điều hành. Trên các hệ thống hiện đại, việc tạo platform thread thường cần kernel task/thread tương ứng và các cấu trúc runtime/native đi kèm.

Mỗi platform thread có thể tiêu thụ:

- **Stack:** vùng nhớ phục vụ call frame, biến cục bộ và lời gọi hàm. Kích thước mặc định phụ thuộc JVM, OS và cấu hình như `-Xss`.
- **Native thread resources:** cấu trúc quản lý thread, scheduler state, thread-local storage và các tài nguyên do runtime/hệ điều hành cấp.
- **Heap objects:** đối tượng `Thread`, task, context, `ThreadLocal`, queue entry và các object ứng dụng được thread giữ tham chiếu.
- **Kernel resources:** task/PID slot, stack/kernel bookkeeping, scheduling metadata và một số tài nguyên hệ điều hành.
- **Tài nguyên gián tiếp:** socket, connection, buffer, request payload hoặc lock mà thread giữ trong khi chạy/chờ.

Không phải toàn bộ stack được commit thành RAM ngay khi tạo thread. Một phần có thể được reserve trước và chỉ trở thành resident khi được sử dụng. Vì vậy, phép nhân số thread với `-Xss` chỉ là ước lượng ngân sách stack/capacity, không phải phép đo chính xác RSS.

Một thread chờ I/O vẫn tiêu thụ stack và các tài nguyên gắn với nó. Nếu ứng dụng tạo hàng chục nghìn platform thread để chờ một dịch vụ chậm, CPU có thể chưa cao nhưng native memory và số task hệ điều hành vẫn tăng mạnh.

## 2. Thread leak là gì?

Thread leak xảy ra khi ứng dụng tạo thread mới nhưng không kết thúc hoặc không giải phóng vòng đời thread sau khi công việc hay thành phần sở hữu đã hoàn tất. Số thread sống tăng theo request, lần khởi tạo component, lần reload hoặc thời gian chạy mà không đạt mức ổn định hợp lý.

Ví dụ thường gặp:

- Tạo `new Thread(...)` cho mỗi request nhưng thread chờ vô hạn hoặc vòng lặp không có điều kiện dừng.
- Tạo `ExecutorService` hoặc scheduler theo request/component nhưng không shutdown khi component kết thúc.
- Tạo thread nền mới mỗi lần reconnect hoặc retry.
- Thread consumer bị kẹt khi chờ queue, socket hoặc dependency không có timeout.
- Thread bị giữ trong vòng lặp polling hoặc retry không có backoff và cơ chế hủy.
- Một thư viện tạo thread nền nhưng ứng dụng không gọi API close/stop tương ứng.

Thread leak không nhất thiết làm số thread tăng nhanh ngay lập tức. Một thread tạo theo mỗi lần reload có thể khiến số thread tăng chậm nhưng liên tục. Điều quan trọng là so sánh thread count với số thành phần/workload dự kiến và quan sát liệu số thread có giảm hoặc đạt plateau sau khi tải giảm.

### 2.1. Thread leak khác thread pool nhàn rỗi

Thread pool được thiết kế để giữ một số worker sống lâu và tái sử dụng chúng. Worker ở trạng thái `WAITING` hoặc `TIMED_WAITING` để chờ task mới không tự động là leak.

Một pool hoạt động đúng thường có:

- Số worker không vượt maximum đã cấu hình.
- Số thread ổn định sau giai đoạn warm-up.
- Queue có capacity và chính sách khi đầy.
- Task hoàn tất hoặc bị hủy theo timeout.
- Pool được shutdown khi component sở hữu kết thúc.

Một dấu hiệu leak rõ hơn là mỗi lần tạo một client, scheduler hoặc component lại có thêm nhóm thread mới, nhưng sau khi đóng component số thread không giảm hoặc không có nhóm nào kết thúc.

### 2.2. Thread leak khác thread starvation

Thread starvation xảy ra khi các worker còn sống nhưng không thể tiến hành công việc hữu ích vì đang chờ một điều kiện, lock hoặc task khác. Ví dụ, tất cả worker trong pool đều gọi `Future.get()` để chờ task con được submit vào chính pool đó; task con nằm trong queue nhưng không còn worker rảnh để chạy.

Thread starvation có thể làm hệ thống ngừng xử lý dù số thread không tăng. Thread leak chủ yếu là vấn đề vòng đời/số lượng thread; starvation là vấn đề capacity và dependency giữa công việc. Hai vấn đề có thể cùng xuất hiện.

### 2.3. Thread leak khác deadlock

Deadlock là chu trình chờ tài nguyên mà các thread trong chu trình không thể tự tiến triển. Thread leak không cần có chu trình lock; thread có thể bị bỏ quên, chờ socket vô hạn hoặc chạy vòng lặp mãi.

Thread dump và `ThreadMXBean.findDeadlockedThreads()` hữu ích để phát hiện một số deadlock. Kết quả không phát hiện deadlock không chứng minh không có thread leak hoặc starvation.

## 3. Nguyên nhân phổ biến theo nguồn tạo thread

| Nguồn tạo thread | Lỗi thường gặp | Cách kiểm soát |
|---|---|---|
| `new Thread()` | Tạo theo request và không dừng | Dùng executor có giới hạn, quản lý lifecycle |
| `newCachedThreadPool()` | Có thể mở rộng số worker rất lớn khi task đến nhanh hoặc bị chặn | Dùng pool có maximum rõ ràng và bounded queue |
| `newFixedThreadPool()` | Worker count cố định nhưng queue mặc định không giới hạn | Đặt `ThreadPoolExecutor` với bounded queue |
| `newSingleThreadExecutor()` | Một worker nhưng queue mặc định không giới hạn | Giới hạn backlog và xử lý overload |
| `newScheduledThreadPool()` | Tạo lặp scheduler hoặc giữ scheduled task không còn cần | Dùng một scheduler sở hữu rõ ràng, cancel task và shutdown |
| HTTP/database client | Tạo client/pool mới theo request hoặc không đóng client | Tái sử dụng client, đóng khi component dừng |
| Message consumer | Consumer thread bị giữ khi shutdown hoặc reconnect | Dùng timeout, interrupt/cancel và lifecycle hook |
| Retry/polling loop | Thread chạy vô hạn, không có backoff hoặc điều kiện dừng | Dùng scheduler/queue, deadline và cancellation |
| Framework/agent | Thread nền được tạo theo mỗi lần khởi tạo | Kiểm tra API close và số thread theo tên |

`Executors.newFixedThreadPool(n)` giới hạn số worker nhưng dùng queue không giới hạn theo triển khai chuẩn. Vì vậy, nó không tạo vô hạn worker nhưng vẫn có thể làm heap tăng do task chờ tích tụ. `newCachedThreadPool()` dùng cơ chế có thể tạo thêm worker khi cần và không có maximum nhỏ được ứng dụng chỉ định; nếu task bị chặn lâu, số thread có thể tăng rất cao.

Không phải mọi thread được tạo bởi thư viện đều là leak. Cần xác định component sở hữu, số lượng dự kiến, chính sách idle timeout và hành vi khi shutdown.

## 4. Quản lý vòng đời ExecutorService

Executor là chủ sở hữu của worker thread. Component tạo executor cần chịu trách nhiệm đóng nó khi component không còn sử dụng.

Ví dụ tạo pool có số worker và queue hữu hạn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class WorkerPool implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    WorkerPool(int workers, int queueCapacity) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task -> {
            Thread thread = new Thread(
                    task, "report-worker-" + sequence.incrementAndGet());
            thread.setDaemon(false);
            return thread;
        };

        this.executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                factory,
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    void submit(Runnable task) {
        executor.execute(task);
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool chưa dừng hoàn toàn");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Pool trên có số worker cố định, queue bounded và tên thread dễ nhận diện trong thread dump. Khi queue đầy, `AbortPolicy` từ chối task bằng `RejectedExecutionException`; caller phải xử lý lỗi này theo nghiệp vụ, ví dụ trả lỗi quá tải hoặc áp dụng backpressure.

`shutdown()` ngừng nhận task mới nhưng cho phép task đã submit hoàn tất. `shutdownNow()` yêu cầu các worker đang chạy dừng bằng interrupt và trả về task chưa bắt đầu; nó không thể buộc một task bỏ qua interrupt phải dừng. Vì vậy, task cần có timeout và phải hợp tác với interrupt/cancellation.

Ví dụ này dùng `AutoCloseable` để component sở hữu pool có thể được quản lý bằng `try-with-resources` hoặc lifecycle framework. Trong server lâu dài, gọi `close()` ở hook dừng component/application, không đóng pool sau từng request.

### 4.1. Không tạo executor theo từng request

Mẫu nguy hiểm:

~~~java
void handleRequest(Request request) {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    executor.submit(() -> process(request));
    // Không shutdown executor.
}
~~~

Mỗi request tạo một executor và worker thread mới. Nếu không shutdown, worker có thể sống lâu hơn request; thread count và tài nguyên native tăng theo traffic.

Hãy tạo executor ở phạm vi application/component, đặt tên và giới hạn rõ ràng, sau đó tái sử dụng. Nếu công việc cần cô lập theo tenant hoặc loại tác vụ, dùng pool/permit có quota phù hợp thay vì tạo pool không giới hạn cho mỗi tenant.

### 4.2. ThreadFactory và khả năng truy vết

ThreadFactory tùy chỉnh giúp đặt tên thread theo component và sequence. Tên như `http-client-3`, `report-worker-2`, `scheduler-cleanup-1` giúp nhóm thread trong dump và nhận ra pool nào tạo chúng.

Không đặt tên chứa user ID, request ID hoặc dữ liệu nhạy cảm. Tên thread cần ổn định và có cardinality thấp để hỗ trợ vận hành.

Daemon thread không phải cách sửa thread leak. JVM có thể thoát khi chỉ còn daemon thread, nhưng daemon vẫn tiêu thụ tài nguyên trong lúc JVM chạy và có thể bị dừng khi tiến trình kết thúc mà không hoàn tất cleanup.

## 5. Quản lý ScheduledExecutorService

Scheduler thường chạy lâu dài để thực hiện tác vụ định kỳ. Không tạo một scheduler mới mỗi lần đăng ký công việc hoặc mỗi lần request đến.

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

`setRemoveOnCancelPolicy(true)` giúp loại bỏ task đã cancel khỏi delayed-work queue thay vì giữ chúng đến thời điểm deadline. Các chính sách shutdown cần được chọn theo nghiệp vụ để task định kỳ không tiếp tục chạy ngoài vòng đời component.

Khi đóng scheduler, gọi `shutdown()` và chờ có giới hạn; nếu task không kết thúc, gửi interrupt qua `shutdownNow()` và xử lý task bị hủy. Task định kỳ cần có timeout, xử lý exception và không được tự tạo scheduler mới ở mỗi lần chạy.

## 6. Các mẫu giữ thread ngoài ý muốn

### 6.1. Chờ I/O không có timeout

Thread có thể không kết thúc vì đang chờ socket, HTTP response hoặc database connection vô thời hạn. Số thread tăng khi dependency chậm và request mới tiếp tục tạo worker.

Đặt timeout ở các lớp phù hợp:

- Connect timeout khi thiết lập kết nối.
- Read/response timeout khi chờ dữ liệu.
- Connection/request acquire timeout khi chờ slot trong pool.
- Deadline tổng thể cho toàn bộ thao tác.
- Timeout shutdown để worker không giữ ứng dụng dừng vô hạn.

Timeout phải được áp dụng cả ở client lẫn tầng quản lý công việc. Chỉ đặt timeout cho socket nhưng để task chờ trong queue vô hạn vẫn có thể giữ backlog và heap.

### 6.2. Vòng lặp không có điều kiện dừng

Thread chạy vòng lặp polling hoặc consumer cần có tín hiệu shutdown:

~~~java
final class Poller implements Runnable {
    private volatile boolean running = true;

    @Override
    public void run() {
        while (running && !Thread.currentThread().isInterrupted()) {
            pollOnce();
        }
    }

    void stop() {
        running = false;
    }
}
~~~

Nếu `pollOnce()` có thể chờ lâu, nó cần timeout hoặc API có thể interrupt. Chỉ đổi cờ `running` không đánh thức thread đang block vô thời hạn. Khi component dừng, gọi `stop()`, gửi interrupt nếu phù hợp và chờ thread kết thúc trong thời gian giới hạn.

### 6.3. ThreadLocal trên worker dùng chung

`ThreadLocal` giữ giá trị gắn với thread. Trong pool, worker được tái sử dụng nên giá trị có thể tồn tại qua nhiều task. Nếu giá trị giữ object lớn, request context hoặc classloader, nó có thể làm heap tăng và giữ tài nguyên lâu hơn dự kiến.

Đặt cleanup trong `finally`:

~~~java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
~~~

Đây chủ yếu là rủi ro heap/object retention và classloader retention, không nhất thiết làm tăng số thread. Tuy nhiên, thread pool sống lâu kết hợp với ThreadLocal không được remove có thể tạo cảm giác leak bộ nhớ hoặc giữ context của request cũ.

## 7. Lập ngân sách platform thread

Không nên chọn số thread chỉ dựa trên số CPU core. Platform thread còn chịu giới hạn native memory, OS task limit, cgroup PID limit, số connection và số công việc đang chờ.

Một ngân sách cần xem:

1. Thread nền của JVM: GC, JIT, signal, service và các thread nội bộ khác.
2. Thread framework/agent: HTTP server, telemetry, logging, metrics và thư viện.
3. Worker pool ứng dụng: request, consumer, scheduler, batch và background job.
4. Thread client: HTTP, database, broker, DNS hoặc thư viện networking.
5. Phần dự phòng cho burst, shutdown và hoạt động vận hành.

Có thể mô tả giới hạn tổng theo các ràng buộc:

\[
\text{Platform thread cap}
\le
\min(
\text{OS/cgroup task capacity},
\text{native memory capacity},
\text{application concurrency budget}
)
\]

Đây là mô hình lập kế hoạch, không phải công thức dự đoán chính xác số thread tối đa. OS/cgroup capacity còn bị chia sẻ với tiến trình và thread khác; memory per thread thay đổi theo stack usage, native allocator và workload.

### 7.1. Ước lượng stack budget

Một ước lượng sơ bộ:

\[
\text{Stack reservation budget}
\approx
\text{Platform thread count}
\times
\text{Configured stack size}
\]

Ví dụ, 300 platform thread với stack size 1 MiB tạo ra khoảng 300 MiB stack reservation danh nghĩa. Lượng resident/committed thực tế có thể thấp hơn hoặc thay đổi theo cách sử dụng stack và OS.

Tùy chọn `-Xss` đặt stack size cho platform thread trên HotSpot:

~~~bash
java -Xss1m -jar service.jar
~~~

Giảm `-Xss` có thể giúp giảm mức stack reservation cho mỗi thread nhưng tăng nguy cơ `StackOverflowError`. Không dùng cách này để che thread leak hoặc bỏ qua OS task limit. Trước tiên phải giới hạn số thread và tìm nguồn tạo thread.

### 7.2. Dự trữ thread cho hoạt động thiết yếu

Không để toàn bộ ngân sách platform thread bị consumer hoặc tác vụ nền chiếm hết. Dành capacity cho:

- Request quan trọng và health/management endpoint.
- GC/JVM service thread và các hoạt động runtime.
- Shutdown hook, telemetry và tác vụ phục hồi.
- Kết nối/worker cần thiết để hệ thống có thể giảm tải hoặc thoát khỏi trạng thái nghẽn.

Các thread JVM nội bộ không phải tất cả đều nằm trong pool do ứng dụng quản lý. Vì vậy, ngân sách ứng dụng phải thấp hơn giới hạn OS/container một khoảng dự phòng.

## 8. Lỗi unable to create native thread

Thông báo thường gặp:

~~~text
java.lang.OutOfMemoryError: unable to create native thread:
possibly out of memory or process/resource limits reached
~~~

Thông báo cho biết JVM không tạo được native thread mới. Nguyên nhân có thể gồm:

- Native memory không đủ để cấp phát stack hoặc cấu trúc thread.
- Container chạm `pids.max` hoặc giới hạn task.
- User/process chạm `RLIMIT_NPROC` trên Linux.
- Hệ thống chạm `kernel.threads-max` hoặc giới hạn PID/task liên quan.
- Không gian địa chỉ ảo hoặc memory commit bị giới hạn.
- Quá nhiều thread hiện hữu, kể cả thread do tiến trình khác cùng user/container tạo.
- Cấu hình stack quá lớn so với memory budget.

Heap có thể còn nhiều chỗ trống khi lỗi xảy ra. Tăng Xmx trong tình huống native memory hoặc PID limit đã cạn có thể làm tình hình tệ hơn vì giảm phần memory còn lại cho thread và native resource.

### 8.1. Giới hạn PID/task trong container

Trên Linux, cgroup PID controller giới hạn số task thuộc cgroup. `pids.max` là trần task; `pids.current` cho biết số task hiện tại. Một thread được tính là task trong cgroup, nên container có thể chạm giới hạn PID dù chỉ có một process Java nhưng process đó tạo quá nhiều thread.

Ví dụ kiểm tra cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Đường dẫn thực tế có thể khác nếu process nằm trong cgroup con hoặc môi trường mount cgroup khác. Cần xác định cgroup của container thay vì giả định luôn dùng đường dẫn gốc.

Nếu `pids.current` gần `pids.max`, kiểm tra thread count của JVM và các process khác trong cùng cgroup. `pids.events` có thể ghi nhận số lần bị từ chối do PID limit tùy kernel/cgroup version.

### 8.2. Giới hạn process/thread của user và kernel

Trên Linux, kiểm tra giới hạn của user chạy JVM:

~~~bash
ulimit -u
cat /proc/<pid>/limits
~~~

`ulimit -u` phản ánh giới hạn số process/task mà user có thể tạo theo `RLIMIT_NPROC` trong shell hiện tại; giới hạn thực tế của tiến trình có thể cần đọc từ `/proc/<pid>/limits`. Cách áp dụng có ngoại lệ theo quyền user/capability và cấu hình hệ thống.

Kiểm tra giới hạn toàn hệ thống:

~~~bash
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
~~~

`threads-max` liên quan đến số thread tối đa của hệ thống; `pid_max` là không gian PID có thể cấp. Đây là giới hạn cấp host, không thay thế cgroup limit. Không tự ý tăng các sysctl này trên production khi chưa xác định phạm vi và tác động đến host.

### 8.3. Memory và stack

Tạo thread cần native resources và stack. Nếu container memory gần limit, JVM có thể không cấp phát được stack dù PID còn chỗ. Ngược lại, hệ thống có thể từ chối thread vì PID limit dù memory vẫn còn.

Đối chiếu:

- RSS và container memory current/limit.
- NMT category Thread.
- Số platform thread và cấu hình `-Xss`.
- Native memory, direct buffer, metaspace và code cache.
- OS/cgroup PID counters và process limits.

Không chỉ nhìn heap used. Heap có thể ổn định trong khi stack/native memory tăng theo thread count.

## 9. Chẩn đoán bằng ThreadMXBean

`ThreadMXBean` cung cấp số thread hiện tại, số thread peak, tổng số thread đã được tạo và số daemon thread. Các bộ đếm này giúp nhận ra xu hướng tăng theo thời gian.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("startedTotal=" + bean.getTotalStartedThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
~~~

Ý nghĩa:

- `getThreadCount()`: số thread đang sống tại thời điểm lấy mẫu.
- `getPeakThreadCount()`: số thread sống cao nhất kể từ khi JVM bắt đầu hoặc lần reset peak gần nhất.
- `getTotalStartedThreadCount()`: tổng số thread đã được tạo kể từ khi JVM khởi động.
- `getDaemonThreadCount()`: số daemon thread đang sống.

Nếu `startedTotal` tăng nhanh nhưng `live` ổn định, ứng dụng có thể đang tạo và kết thúc thread thường xuyên; đây chưa chắc là leak nhưng có thể gây overhead. Nếu cả `live` và peak tăng qua các lần tải tương đương, cần tìm nguồn thread không kết thúc.

`ThreadMXBean` là API quản lý platform thread của JVM. Với ứng dụng dùng virtual thread, không được xem số liệu này như tổng số virtual thread; virtual thread không tương ứng một native thread riêng. Hãy dùng thêm công cụ quan sát virtual thread/JFR và metric của scheduler phù hợp với JDK đang chạy.

Có thể reset peak để đo một giai đoạn:

~~~java
bean.resetPeakThreadCount();
~~~

Chỉ reset khi có lý do vận hành rõ ràng vì nó thay đổi mốc peak mà công cụ giám sát khác có thể đang dùng.

## 10. Đọc thread dump và nhóm thread theo tên

Lấy thread dump bằng:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Trong dump, nhóm thread theo:

- Prefix tên thread do ThreadFactory hoặc framework đặt.
- Thread group nếu được sử dụng.
- Stack trace và thư viện đang gọi.
- Trạng thái RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Lock owner và synchronizer khi công cụ cung cấp.

Thread dump đơn lẻ cho biết snapshot, không cho biết thread đã tồn tại bao lâu hoặc có được tạo lại sau mỗi request hay không. Chụp nhiều snapshot cách nhau một khoảng hợp lý, so sánh tên, ID, stack và trạng thái.

Một số pattern:

| Pattern trong dump | Khả năng cần kiểm tra |
|---|---|
| Nhiều thread có cùng prefix, số lượng tăng dần | Pool/scheduler/client bị tạo lặp |
| Nhiều thread cùng stack chờ socket read | Dependency chậm hoặc timeout thiếu |
| Worker pool có đủ worker nhưng tất cả chờ Future | Starvation hoặc dependency task lồng nhau |
| Thread RUNNABLE lặp lại ở vòng lặp ứng dụng | Polling/busy loop hoặc task không kết thúc |
| Nhiều thread chờ cùng monitor | Lock contention; xác định owner |
| Thread từ thư viện cũ còn tồn tại sau reload | Component/classloader không đóng đúng lifecycle |

Không kết luận leak chỉ từ số lượng thread WAITING. Worker pool nhàn rỗi thường chờ trong queue. Hãy đối chiếu số thread với cấu hình pool, queue depth, active worker và component lifecycle.

## 11. Quan sát thread ở cấp hệ điều hành

Trên Linux, số thread của process có thể xem trong:

~~~bash
grep Threads /proc/<pid>/status
ls /proc/<pid>/task
ps -o pid,nlwp,comm -p <pid>
ps -eLf
~~~

`NLWP` thường biểu thị số lightweight process/thread của process. `/proc/<pid>/task` liệt kê task/thread thuộc process. Lệnh `ps -eLf` có thể hiển thị thread trên toàn hệ thống và giúp tìm process khác đang tiêu thụ task.

Trong container, PID nhìn từ namespace có thể khác PID host. Khi đối chiếu công cụ host và container, xác nhận đúng process và namespace.

Trên Windows, dùng Process Explorer hoặc Performance Monitor để xem số thread của process và mức sử dụng memory/handle. Cách đo và giới hạn khác Linux; không áp dụng trực tiếp các lệnh ulimit, /proc hoặc cgroup cho Windows.

## 12. JFR để tìm nguồn tạo thread

Java Flight Recorder (JFR) có thể ghi nhận sự kiện thread start/end cùng thông tin runtime khác. Khi cần tìm thành phần nào tạo thread, ghi một khoảng thời gian có kiểm soát:

~~~bash
jcmd <pid> JFR.start name=thread-investigation settings=profile duration=2m filename=/tmp/thread-investigation.jfr
~~~

Sau khi recording kết thúc, đọc các event liên quan nếu recording settings đã bật chúng:

~~~bash
jfr print --events jdk.ThreadStart,jdk.ThreadEnd /tmp/thread-investigation.jfr
~~~

Tên event, mức thông tin và cấu hình có thể phụ thuộc JDK/JFR settings. Kiểm tra recording thực tế có chứa event mong muốn hay không; không giả định mọi profile đều ghi mọi event với stack trace đầy đủ.

JFR giúp liên hệ thời điểm thread được tạo/kết thúc với stack trace hoặc component khi event cung cấp thông tin đó. Nếu thread tồn tại từ trước khi recording bắt đầu, recording không thể tái tạo đầy đủ lịch sử tạo thread cũ.

## 13. Native Memory Tracking và ngân sách thread

HotSpot NMT có category Thread, hữu ích để xem reserved/committed native memory liên quan đến thread. Cần bật từ lúc JVM khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
~~~

Sau một giai đoạn:

~~~bash
jcmd <pid> VM.native_memory summary.diff
~~~

Nếu category Thread tăng cùng thread count, đây là dấu hiệu hỗ trợ giả thuyết thread growth. NMT có overhead và không phải phép đo đầy đủ mọi memory của OS hoặc thư viện bên thứ ba. Đối chiếu thêm RSS, cgroup memory và số task thực tế.

## 14. Thiết lập giới hạn và chính sách quá tải

Một thread budget hữu ích phải được thực thi ở nơi nhận công việc:

- Bounded executor với maximum worker rõ ràng.
- Bounded queue, có giới hạn số phần tử và nếu cần tổng byte.
- Semaphore để giới hạn số thao tác đồng thời tới dependency.
- Rate limit/admission control ở đầu vào.
- Timeout và cancellation cho I/O/task.
- Rejection hoặc backpressure khi capacity hết.
- Một owner quản lý việc shutdown executor/client/scheduler.

Không dùng `CallerRunsPolicy` một cách máy móc. Chính sách này có thể tạo backpressure bằng cách chạy task trên thread gọi submit, nhưng nếu thread gọi là event-loop hoặc request thread nhạy latency, nó có thể làm nghẽn luồng đó. Chọn rejection policy theo kiến trúc.

Khi capacity hết, từ chối sớm hoặc giảm tốc producer tốt hơn tạo thêm platform thread không giới hạn. Retry phải có backoff và giới hạn; retry liên tục có thể tạo thêm task/thread trong lúc dependency đang quá tải.

## 15. Xử lý sự cố unable to create native thread

Khi lỗi xảy ra, cần bảo vệ tiến trình và thu thập bằng chứng trước khi thay đổi cấu hình:

1. **Ghi nhận phạm vi:** thời điểm, PID/container, JDK, JVM flags, memory limit và số replica.
2. **Lấy số thread:** ThreadMXBean, /proc/<pid>/status, process explorer hoặc metric tương ứng.
3. **Kiểm tra PID/task limit:** pids.current, pids.max, pids.events, RLIMIT_NPROC, threads-max và giới hạn host phù hợp.
4. **Kiểm tra memory:** RSS, cgroup memory, NMT Thread, metaspace, direct buffer và native usage.
5. **Lấy thread dump:** nhóm theo tên, stack, trạng thái và xác định component tạo nhiều thread.
6. **Kiểm tra executor/client lifecycle:** pool được tạo ở đâu, ai sở hữu, có shutdown không, worker có chờ I/O vô hạn không.
7. **Kiểm tra task và queue:** active count, queue depth, rejected count, task duration và dependency latency.
8. **Giảm tải có kiểm soát:** ngừng nhận tác vụ nền ít ưu tiên, giới hạn concurrency hoặc giảm replica load theo chính sách vận hành.
9. **Sửa nguyên nhân:** tái sử dụng executor, đóng component, đặt timeout, bounded queue, giới hạn thread và xử lý interrupt.
10. **Xác minh sau sửa:** chạy workload tương đương, quan sát thread count plateau, task throughput, RSS và PID usage.

Không chỉ tăng pids.max, ulimit -u hoặc memory limit để làm lỗi biến mất. Nếu code vẫn tạo thread không giới hạn, việc tăng trần chỉ kéo dài thời gian trước khi sự cố lặp lại và có thể ảnh hưởng các workload khác trên host.

## 16. Ví dụ phân tích một tình huống

Một dịch vụ nhận request import. Mỗi request tạo một newCachedThreadPool() và submit nhiều task gọi HTTP ngoài. Dịch vụ đích chậm, các lời gọi giữ thread trong thời gian dài. Sau vài phút, thread count tăng liên tục, RSS tăng, heap used sau GC chỉ thay đổi nhẹ và container gần chạm PID limit.

Các bằng chứng:

- ThreadMXBean.getThreadCount() tăng theo request rate.
- Thread dump cho thấy nhiều thread cùng prefix và stack đang chờ HTTP response.
- pids.current tiến gần pids.max.
- Heap live set không tăng tương ứng; NMT Thread tăng.
- Queue/task count và thời gian HTTP response tăng.

Nguyên nhân chính là executor được tạo theo request, có khả năng mở rộng thread lớn và không có giới hạn phù hợp; dependency chậm làm worker không kết thúc kịp.

Hướng sửa:

- Tạo một executor ở phạm vi application với maximum worker và bounded queue.
- Dùng HTTP client/pool tái sử dụng, đặt connect/read/request timeout.
- Giới hạn số import đồng thời bằng semaphore/admission control.
- Từ chối hoặc xếp hàng hữu hạn khi capacity hết.
- Shutdown executor/client trong lifecycle của application.
- Theo dõi thread count theo pool, queue depth, timeout và PID usage.

Sau sửa, số thread nên đạt plateau gần mức cấu hình cộng thread nền JVM/framework; khi tải giảm, queue và active worker giảm. Không yêu cầu số thread về zero vì pool có thể giữ worker nhàn rỗi theo thiết kế.

## 17. Metrics và cảnh báo nên có

| Nhóm | Metric |
|---|---|
| JVM threads | Live count, peak count, total started, daemon count |
| Executor | Pool size, active count, largest pool size, queue depth, completed task, rejected task |
| Task | Duration, timeout, cancellation, retry và task đang chạy |
| OS/process | NLWP/thread count, process limits, native thread creation failures |
| Container | pids.current, pids.max, pids.events, memory current/limit |
| Memory | RSS, NMT Thread, stack budget, direct buffer, metaspace |
| Dependency | Connection pool active/pending, acquire wait, HTTP/database latency |

Đặt cảnh báo khi thread count tăng liên tục qua các cửa sổ tải tương đương, pool size tiến sát maximum kéo dài, queue age tăng, rejection/timeout tăng hoặc pids.current tiến gần pids.max.

Nên gắn metric với tên pool/component ổn định. Không dùng thread ID hoặc tên thread có request ID làm label metric vì cardinality sẽ tăng nhanh. Dùng thread dump/JFR để tra chi tiết từng thread khi cần.

## 18. Những sai lầm thường gặp

1. **Coi unable to create native thread là heap OOM:** nguyên nhân có thể là PID limit hoặc native memory.
2. **Chỉ tăng Xmx:** có thể làm giảm memory còn lại cho stack/native thread.
3. **Tạo executor theo request:** làm số worker và tài nguyên tăng theo traffic.
4. **Dùng cached thread pool không giới hạn:** task bị chặn có thể khiến thread count tăng mạnh.
5. **Dùng fixed pool với queue vô hạn:** worker có giới hạn nhưng backlog có thể làm heap tăng.
6. **Không shutdown scheduler/client:** thread nền tiếp tục sống sau khi component không còn dùng.
7. **Coi daemon thread là đã cleanup:** daemon vẫn tiêu thụ tài nguyên trong lúc JVM chạy.
8. **Không đặt timeout I/O:** thread có thể chờ vô hạn và giữ stack/context.
9. **Giảm Xss để chữa leak:** chỉ thay đổi chi phí stack mỗi thread, không sửa nguồn tạo thread.
10. **Kết luận leak từ worker WAITING:** pool idle thường là hành vi bình thường.
11. **Chỉ chụp một thread dump:** không thấy lịch sử tạo thread hoặc xu hướng.
12. **Tăng OS/cgroup limit mà không tìm nguyên nhân:** có thể trì hoãn và khuếch đại sự cố.

## 19. Checklist hoàn tất điều tra

- Đã xác định JDK, OS, container/cgroup version và JVM flags.
- Đã phân biệt thread leak, pool idle, starvation và deadlock.
- Đã đo live/peak/total-started thread qua nhiều thời điểm.
- Đã nhóm thread dump theo tên, stack và component sở hữu.
- Đã xác định executor, scheduler, client hoặc thư viện tạo thread.
- Đã kiểm tra lifecycle, shutdown, timeout, cancellation và interrupt handling.
- Đã kiểm tra queue capacity, active worker, task duration và dependency latency.
- Đã đối chiếu pids.current/max/events, process limits và system task limits.
- Đã đối chiếu RSS, NMT Thread, Xss và native memory.
- Đã sửa nguồn tạo thread hoặc đặt giới hạn/backpressure phù hợp.
- Đã chạy lại tải tương đương và xác nhận thread count đạt plateau.
- Đã thêm metric/alert để phát hiện thread growth và PID pressure.

Thread leak và lỗi không tạo được native thread là vấn đề quản lý vòng đời và ngân sách tài nguyên ở cả JVM lẫn hệ điều hành. Khi mỗi executor/client có owner và shutdown rõ ràng, số worker và queue được giới hạn, I/O có timeout, đồng thời thread count được đối chiếu với PID limit và native memory, ứng dụng có thể tránh tăng thread không kiểm soát và phát hiện sớm nguy cơ cạn tài nguyên.
