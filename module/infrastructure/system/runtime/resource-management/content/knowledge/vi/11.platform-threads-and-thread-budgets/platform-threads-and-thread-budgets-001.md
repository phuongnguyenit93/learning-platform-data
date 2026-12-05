# Vòng đời platform thread và ánh xạ sang thread hệ điều hành

Platform thread là loại thread Java được triển khai dựa trên thread do hệ điều hành cung cấp. Trong các JVM phổ biến như HotSpot, một Java platform thread thường ánh xạ một-một với một native OS thread. Vì vậy, khi ứng dụng tạo platform thread, nó không chỉ tạo một object Java trên heap mà còn yêu cầu runtime và hệ điều hành cấp phát tài nguyên native, thiết lập stack, đăng ký thread để scheduler quản lý và duy trì các trạng thái thực thi.

Hiểu vòng đời này giúp kiểm soát số thread, thời gian sống, chi phí bộ nhớ và giới hạn của process/container. Một thread được tạo nhưng không kết thúc có thể tiếp tục giữ stack, ThreadLocal, context classloader và các object khác. Nếu ứng dụng tạo thread không giới hạn hoặc không shutdown worker đúng cách, số native thread có thể tăng cho đến khi hệ điều hành từ chối tạo thêm.

Bài học tập trung vào vòng đời platform thread từ lúc tạo, start, chạy, chờ, interrupt cho đến khi kết thúc; cách JVM biểu diễn trạng thái; quan hệ giữa Java thread và OS thread; các tài nguyên native mà mỗi thread tiêu thụ; cùng cách quản lý và quan sát thread trong môi trường JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Java Thread object, platform thread và native OS thread.
- Mô tả các trạng thái vòng đời của platform thread và các chuyển trạng thái phổ biến.
- Giải thích vai trò của start(), run(), interrupt(), join() và daemon.
- Mô tả ánh xạ platform thread sang OS thread trong các JVM phổ biến và giới hạn của việc suy luận từ Thread.State.
- Nhận biết chi phí stack, native memory, kernel task và scheduler.
- Thiết kế vòng đời thread có owner, điểm start, điểm dừng và cleanup rõ ràng.
- Sử dụng ExecutorService/ThreadFactory thay cho việc tạo thread không giới hạn.
- Chẩn đoán lỗi không tạo được native thread bằng metrics JVM, OS và container.
- Theo dõi thread count, trạng thái, CPU time và thời gian shutdown.

## 1. Phân biệt Thread object, platform thread và OS thread

Trong Java, java.lang.Thread là object đại diện cho một luồng thực thi. Với platform thread, object Thread gắn với một thread được runtime triển khai bằng thread của hệ điều hành. Trên HotSpot và nhiều JVM thông dụng, quan hệ thường là một Java platform thread tương ứng với một native OS thread trong suốt thời gian thread hoạt động.

Cần phân biệt ba khái niệm:

- **Thread object:** object Java nằm trên heap, chứa tên, trạng thái, priority, daemon flag, handler và thông tin điều khiển thread.
- **Platform thread:** luồng thực thi Java được hỗ trợ bởi một thread của hệ điều hành; thread này có thể được scheduler của OS lập lịch trên CPU.
- **Native OS thread:** thực thể thread mà kernel quản lý, có thread ID của hệ điều hành, stack native và trạng thái lập lịch riêng.

Khi platform thread chạy, CPU thực thi mã Java hoặc native code trên OS thread tương ứng. Khi thread bị block hoặc park, OS thread có thể chuyển sang trạng thái chờ. Khi điều kiện được đáp ứng, nó trở lại runnable và cạnh tranh CPU.

Không nên nhầm Java Thread.getId()/threadId() với Linux TID. Đây là các định danh ở tầng Java; OS thread ID là định danh của kernel. Có thể dùng công cụ như jcmd, thread dump, jstack hoặc profiler để liên hệ thông tin Java với native thread theo cách mà JVM hỗ trợ.

### Platform thread khác virtual thread

Platform thread có chi phí gắn với native thread của OS. Virtual thread (được hỗ trợ chính thức từ JDK 21) là một thread Java nhẹ hơn, được JVM scheduler ánh xạ lên một số carrier platform thread. Khi virtual thread thực hiện thao tác blocking được runtime hỗ trợ, nó có thể nhường carrier để virtual thread khác chạy.

Hai loại thread đều có thể biểu diễn tác vụ Java đồng thời, nhưng mô hình tài nguyên khác nhau:

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Nền tảng thực thi | Gắn với native OS thread | Chạy trên carrier platform thread do JVM quản lý |
| Stack | Stack native của OS thread | Stack được quản lý theo cơ chế virtual thread, có thể mở rộng theo nhu cầu |
| Chi phí tạo nhiều tác vụ | Cao hơn; bị giới hạn bởi native thread và memory | Thấp hơn cho nhiều tác vụ blocking |
| Scheduler | Chủ yếu do OS lập lịch | JVM scheduler ánh xạ lên carrier; OS lập lịch carrier |
| Phù hợp | Worker pool hữu hạn, tác vụ CPU-bound, tích hợp native/thread-affine | Nhiều tác vụ I/O blocking, mô hình một tác vụ một thread |
| Giới hạn downstream | CPU, socket, connection, memory | Vẫn có cùng giới hạn CPU, socket, connection và dependency |

Virtual thread không làm tăng số CPU và không loại bỏ giới hạn của database, socket hoặc file descriptor. Bài học này tập trung vào platform thread vì mỗi thread loại này gắn với một native execution resource.

## 2. Vòng đời platform thread trong Java

Một Thread object đi qua các trạng thái vòng đời do Java API định nghĩa:

| Java Thread.State | Ý nghĩa | Ví dụ |
|---|---|---|
| NEW | Thread object đã được tạo nhưng chưa start | new Thread(task) |
| RUNNABLE | Thread đang chạy hoặc sẵn sàng chạy trên CPU | Đang tính toán hoặc chờ scheduler cấp CPU |
| BLOCKED | Đang chờ lấy intrinsic monitor | Chờ vào synchronized block |
| WAITING | Chờ một thread/sự kiện khác không có timeout | Object.wait(), Thread.join(), LockSupport.park() |
| TIMED_WAITING | Chờ trong khoảng thời gian có giới hạn | sleep(), wait(timeout), join(timeout) |
| TERMINATED | run() đã kết thúc hoặc thoát do exception | Task hoàn thành |

Sơ đồ trạng thái đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> NEW: new Thread
    NEW --> RUNNABLE: start
    RUNNABLE --> BLOCKED: chờ intrinsic monitor
    BLOCKED --> RUNNABLE: lấy được monitor
    RUNNABLE --> WAITING: wait/join/park
    WAITING --> RUNNABLE: notify/unpark/hoàn tất
    RUNNABLE --> TIMED_WAITING: sleep/wait timeout/join timeout
    TIMED_WAITING --> RUNNABLE: hết hạn hoặc được đánh thức
    RUNNABLE --> TERMINATED: run kết thúc
    TERMINATED --> [*]
~~~

Sơ đồ chỉ mô tả các chuyển trạng thái phổ biến. Một thread có thể chuyển qua lại nhiều lần giữa RUNNABLE, BLOCKED, WAITING và TIMED_WAITING trước khi TERMINATED.

Java Thread.State là trạng thái ở tầng JVM, không phải bản sao trực tiếp trạng thái kernel. Đặc biệt, RUNNABLE bao gồm cả thread đang thực thi và thread đã sẵn sàng chạy nhưng đang chờ CPU. Vì vậy, một thread RUNNABLE trong thread dump không chắc đang tiêu thụ CPU đúng thời điểm chụp.

## 3. Tạo thread: new khác start

Tạo Thread object chưa đồng nghĩa với việc OS thread đã chạy. Ví dụ:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");
~~~

Sau câu lệnh này, Thread object ở trạng thái NEW. Công việc chỉ bắt đầu khi gọi start():

~~~java
worker.start();
~~~

start() yêu cầu runtime khởi chạy thread thực thi riêng. Runtime thiết lập platform thread và gắn nó với native thread theo implementation. Khi thread được scheduler cấp CPU, JVM gọi phương thức run() của task.

Không gọi run() để tạo concurrency. Gọi run() trực tiếp chỉ là lời gọi phương thức bình thường trên thread hiện tại:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");

worker.run();   // Chạy trên thread hiện tại, không tạo thread mới.
worker.start(); // Bắt đầu một thread thực thi riêng.
~~~

Một Thread object chỉ được start một lần. Gọi start() lần thứ hai sẽ ném IllegalThreadStateException. Nếu cần chạy lại công việc, tạo Thread object mới hoặc submit task mới cho executor.

### Thiết lập thuộc tính trước start

Các thuộc tính như tên, daemon flag và uncaught exception handler nên được cấu hình trước khi start để tránh race với code đang chạy:

~~~java
Thread worker = new Thread(
    () -> generateReport(),
    "report-worker"
);

worker.setDaemon(false);
worker.setUncaughtExceptionHandler((thread, error) -> {
    logFailure(thread.getName(), error);
});

worker.start();
~~~

Đoạn code giả định các phương thức generateReport và logFailure đã được định nghĩa. Thread name hữu ích cho thread dump và metrics. Handler xử lý exception thoát ra khỏi run() không được bắt; exception bị giữ bên trong Future của ExecutorService thường được quan sát qua Future.get() hoặc cơ chế giám sát task thay vì uncaught handler của worker.

## 4. Platform thread được ánh xạ sang OS thread như thế nào?

Trên HotSpot, một platform thread thường được hỗ trợ bởi một native thread. Runtime yêu cầu hệ điều hành tạo thread, thiết lập stack và các cấu trúc native cần thiết. Sau khi thread được tạo, OS scheduler quyết định khi nào và trên CPU nào thread được chạy.

Có thể hình dung:

~~~mermaid
flowchart TD
    A[Java Thread object] --> B[JVM runtime]
    B --> C[Native OS thread]
    C --> D[OS scheduler]
    D --> E[CPU core]
    D --> F[Runnable queue]
    C --> G[Native stack và kernel metadata]
~~~

Các bước khái quát:

1. Ứng dụng tạo Thread object ở trạng thái NEW.
2. start() yêu cầu JVM khởi chạy platform thread.
3. JVM gọi cơ chế native để tạo OS thread.
4. OS cấp phát hoặc thiết lập các tài nguyên cần thiết như stack, kernel thread metadata và scheduling state.
5. JVM gắn execution state của Java thread với native thread.
6. OS scheduler đưa thread vào trạng thái có thể chạy và cấp CPU khi phù hợp.
7. Khi run() kết thúc, native thread kết thúc; runtime cập nhật Java state thành TERMINATED và giải phóng các tài nguyên gắn với thread theo implementation.

Chi tiết nội bộ phụ thuộc JVM, OS và phiên bản. Quan hệ một-một là mô hình phổ biến của platform thread, không nên dùng để suy ra chính xác mọi chi tiết cấp phát hay scheduling trên mọi runtime.

### Thread ID và quan sát ở OS

Trên Linux, mỗi native thread có TID và xuất hiện như một task trong /proc. Có thể xem số thread của process:

~~~bash
grep '^Threads:' /proc/<PID>/status
~~~

Liệt kê task của process:

~~~bash
ls /proc/<PID>/task
~~~

Hoặc xem thread theo process:

~~~bash
ps -L -p <PID> -o pid,tid,psr,stat,comm
~~~

Các command này là ví dụ cho Linux. Tên cột và quyền truy cập phụ thuộc hệ điều hành và môi trường container. Không phải mọi công cụ đều hiển thị Java thread name; JVM thread dump thường cung cấp tên và stack trace ở tầng Java.

## 5. Tài nguyên native mà platform thread tiêu thụ

Một platform thread không chỉ chiếm một entry trong Thread.getAllStackTraces(). Nó thường cần nhiều tài nguyên:

- **Java Thread object:** metadata và các field của object trên heap.
- **Native stack:** vùng nhớ dùng cho call frame, local native state và một phần thực thi Java/native.
- **Kernel thread metadata:** cấu trúc hệ điều hành để scheduler theo dõi thread.
- **Thread-local/native runtime state:** dữ liệu TLS, cấu trúc đồng bộ và thông tin runtime.
- **Scheduling capacity:** thread runnable cạnh tranh thời gian CPU và có thể làm tăng context switch.
- **ThreadLocal values:** object Java được giữ theo từng thread, có thể làm tăng heap retention.
- **Context classloader:** có thể giữ classloader và object graph nếu thread sống lâu hơn ứng dụng/module.

Tổng chi phí phụ thuộc JVM, OS, kiến trúc, cấu hình stack và hành vi workload. Không nên coi mỗi thread luôn tiêu thụ một lượng RAM cố định giống nhau.

### Native stack và -Xss

Tùy chọn -Xss cấu hình kích thước stack cho thread Java trong các JVM phổ biến:

~~~bash
java -Xss1m -jar application.jar
~~~

Giá trị ví dụ 1 MiB chỉ minh họa cách cấu hình; kích thước phù hợp phụ thuộc workload, JDK, OS và số thread. Stack có thể được reserve trong không gian địa chỉ và commit/resident theo cách khác nhau tùy nền tảng. Vì vậy, số thread nhân với Xss là một ước lượng ngân sách hữu ích, không phải phép tính chính xác RSS.

Giảm Xss có thể giảm phần ngân sách stack cho mỗi thread và cho phép process có nhiều thread hơn, nhưng stack quá nhỏ làm tăng nguy cơ StackOverflowError khi call depth lớn hoặc native code cần nhiều stack. Cần đo và kiểm thử trước khi thay đổi.

### Ước lượng ngân sách stack

Nếu ứng dụng có N platform thread và mỗi thread được cấu hình stack size S, có thể dùng:

**Ngân sách stack danh nghĩa ≈ N × S**

Ví dụ 300 thread với stack 1 MiB tạo ngân sách danh nghĩa khoảng 300 MiB. Đây không phải cam kết rằng RSS tăng đúng 300 MiB; một phần stack có thể chưa resident, và còn có overhead khác.

Khi lập memory budget, phải cộng thêm heap, metaspace, code cache, direct memory, native library allocation, GC structures và phần dự phòng container.

## 6. start, run và thời điểm thread kết thúc

Khi start() thành công, thread bắt đầu thực thi run(). Thread kết thúc khi:

- run() chạy đến cuối.
- run() ném exception không được xử lý và thoát.
- Công việc kết thúc do tín hiệu dừng hợp tác mà ứng dụng thiết kế.
- Một số tình huống runtime/OS đặc biệt khiến thread không thể tiếp tục.

Không có API an toàn để cưỡng bức dừng một thread Java bất kỳ ở giữa thao tác. Thread.stop() đã deprecated từ lâu vì có thể làm monitor bị nhả trong khi object đang ở trạng thái không nhất quán. Không dùng stop() để quản lý lifecycle.

Một thread kết thúc không thể được restart. Nếu cần lặp công việc, hãy dùng vòng lặp worker có điều kiện dừng hoặc ExecutorService.

## 7. Interrupt là cơ chế yêu cầu dừng hợp tác

interrupt() đặt interrupt status của thread hoặc đánh thức thread đang ở một số thao tác chờ có hỗ trợ interruption. Nó không cưỡng bức thread dừng ngay lập tức.

Ví dụ worker xử lý queue:

~~~java
final class Worker implements Runnable {
    private final BlockingQueue<Task> queue;

    Worker(BlockingQueue<Task> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Task task = queue.take();
                process(task);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }
}
~~~

Khi queue.take() bị interrupt, phương thức ném InterruptedException và thường xóa interrupt status. Ví dụ khôi phục trạng thái bằng Thread.currentThread().interrupt() rồi thoát vòng lặp. finally bảo đảm cleanup được chạy khi worker dừng.

### Quy tắc xử lý interruption

- Nếu phương thức có thể khai báo InterruptedException, thường nên truyền exception lên caller để caller quyết định.
- Nếu không thể truyền tiếp, khôi phục interrupt status sau khi xử lý cleanup.
- Không bắt InterruptedException rồi bỏ qua nếu thao tác cần có khả năng dừng.
- Không dùng interrupt làm tín hiệu duy nhất nếu task gọi native API hoặc thư viện không phản ứng với interrupt; cần hợp đồng cancellation phù hợp.
- Cleanup tài nguyên trong finally hoặc try-with-resources.
- Không release connection/buffer khi thao tác khác vẫn còn sử dụng chúng.

Một vòng lặp dài chỉ kiểm tra interrupt ở đầu nhưng bên trong có đoạn tính toán rất lâu sẽ phản hồi chậm. Hãy đặt điểm kiểm tra tại các ranh giới công việc an toàn hoặc chia tác vụ thành các phần nhỏ.

## 8. join và phối hợp kết thúc

join() cho phép một thread chờ thread khác kết thúc:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");
worker.start();

worker.join();
consumeReport();
~~~

Trong ví dụ, thread hiện tại chỉ gọi consumeReport sau khi worker kết thúc.

Có thể dùng join(timeout) để chờ có giới hạn:

~~~java
worker.join(5_000);

if (worker.isAlive()) {
    worker.interrupt();
    worker.join(1_000);
}

if (worker.isAlive()) {
    logWarning("Worker did not stop within the deadline");
}
~~~

join(timeout) hết hạn không tự dừng worker. Nó chỉ trả quyền điều khiển cho caller khi hết thời gian chờ. Nếu worker không phản ứng với interrupt, nó vẫn có thể tiếp tục chạy và giữ native resources. Ứng dụng cần chính sách rõ ràng cho task không hợp tác, ví dụ đóng dependency có thể hủy, đánh dấu instance không healthy hoặc để supervisor xử lý.

Thread.join() cũng có thể ném InterruptedException nếu thread đang chờ bị interrupt. Caller cần giữ hoặc truyền tiếp interruption theo hợp đồng.

## 9. Daemon và non-daemon thread

Một platform thread có thể được đánh dấu daemon hoặc non-daemon.

- Non-daemon thread giữ JVM process sống; JVM không kết thúc bình thường khi còn non-daemon thread đang hoạt động.
- Daemon thread không giữ JVM process sống. JVM có thể thoát khi chỉ còn daemon thread.
- Daemon flag nên được đặt trước start().
- Daemon thread không phải cơ chế cleanup xác định.

Ví dụ:

~~~java
Thread background = new Thread(
    () -> refreshMetrics(),
    "metrics-refresh"
);
background.setDaemon(true);
background.start();
~~~

Daemon phù hợp với một số tác vụ nền có thể bị bỏ dở khi JVM kết thúc, chẳng hạn công việc phụ trợ không bắt buộc hoàn tất. Không dùng daemon cho thao tác cần bảo đảm ghi dữ liệu, commit transaction, flush file hoặc release tài nguyên có thời điểm rõ ràng.

Khi JVM shutdown, daemon thread có thể bị kết thúc mà không hoàn thành cleanup. Nếu cần graceful shutdown, dùng lifecycle manager, shutdown hook có giới hạn hoặc cơ chế close tường minh; không dựa vào daemon flag.

## 10. Uncaught exception và giám sát lỗi thread

Nếu run() thoát do exception không được bắt, thread kết thúc và JVM gọi UncaughtExceptionHandler phù hợp. Có thể cấu hình handler riêng:

~~~java
Thread worker = new Thread(task, "image-worker");

worker.setUncaughtExceptionHandler((thread, error) -> {
    logger.error("Uncaught failure in " + thread.getName(), error);
});

worker.start();
~~~

Handler hữu ích để ghi nhận lỗi làm thread kết thúc ngoài dự kiến. Nó không tự restart thread hoặc khôi phục trạng thái nghiệp vụ. Nếu thread là worker của pool, executor có thể thay thế worker tùy implementation và trạng thái pool.

Với submit() của ExecutorService, exception từ task thường được lưu trong Future. Cần gọi Future.get() hoặc có cơ chế quan sát completion để không bỏ sót lỗi.

## 11. Ownership và vòng đời platform thread

Mỗi thread hoặc worker cần có owner rõ ràng. Owner chịu trách nhiệm:

- Tạo hoặc nhận thread/executor.
- Cấu hình tên, daemon flag, handler và context cần thiết.
- Start hoặc submit task đúng thời điểm.
- Theo dõi task đang chạy và lỗi.
- Yêu cầu dừng khi component shutdown.
- Chờ thread kết thúc trong giới hạn thời gian.
- Cleanup ThreadLocal, context, socket, file hoặc connection do worker sở hữu.
- Không để thread giữ tham chiếu đến component đã dừng.

Nếu một service tạo thread riêng, service thường sở hữu thread và chịu trách nhiệm dừng nó. Nếu service nhận ExecutorService từ bên ngoài, service thường chỉ mượn executor và không được shutdown executor của owner. Nó chỉ cần hủy task mà nó đã submit theo hợp đồng.

Thread có thể giữ object graph thông qua:

- Stack frame và local reference khi task đang chạy.
- ThreadLocal values.
- Context classloader.
- Runnable/Callable hoặc queue task.
- Uncaught exception handler, thread factory hoặc callback.
- Tài nguyên mà task đang giữ như connection và buffer.

Khi worker sống lâu, cần dọn ThreadLocal sau từng task và tránh giữ request context trong field của worker.

## 12. Vì sao tạo platform thread không giới hạn nguy hiểm?

Nếu mỗi request tạo một platform thread mới, số thread có thể tăng gần bằng số request đồng thời. Khi tải tăng đột biến, ứng dụng phải cấp native thread, stack và kernel metadata cho rất nhiều request.

Hậu quả có thể gồm:

- Native memory tăng do stack và runtime structures.
- Hệ điều hành từ chối tạo thread mới.
- Thread scheduler phải quản lý nhiều runnable thread.
- Context switch và run queue tăng khi có nhiều thread tranh CPU.
- Nhiều thread cùng chờ database/socket làm tăng lượng tài nguyên bị giữ.
- Thread dump trở nên lớn và khó phân tích.
- Shutdown mất lâu vì phải chờ nhiều thread.
- ThreadLocal hoặc context không được dọn có thể giữ object graph.

Lỗi thường gặp khi không tạo được thread là OutOfMemoryError với thông báo tương tự “unable to create native thread”. Đây không nhất thiết là heap đã đầy. Nguyên nhân có thể là giới hạn số task/thread của OS/container, thiếu native memory cho stack hoặc kernel resource đã cạn.

### Dùng pool và giới hạn concurrency

Thread pool tái sử dụng một số worker hữu hạn. Queue có giới hạn giúp kiểm soát số task đang chờ. Khi pool và queue đầy, ứng dụng cần từ chối, backpressure hoặc fallback theo hợp đồng.

~~~java
int workers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Ví dụ dùng số worker gần số CPU hiệu dụng làm baseline cho tác vụ CPU-bound. Queue 200 chỉ là giá trị minh họa; cần benchmark và chọn theo deadline, tốc độ đến và thời gian xử lý. Với I/O-bound, số worker có thể cao hơn CPU count nhưng phải được giới hạn bởi connection pool và năng lực dependency.

Không dùng cached thread pool hoặc thread-per-request không giới hạn cho workload có thể tăng đồng thời vô hạn mà không có admission control.

## 13. Quản lý ExecutorService như một tài nguyên có vòng đời

ExecutorService có lifecycle riêng. Component sở hữu executor cần dừng nó khi component kết thúc:

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

shutdown() ngừng nhận task mới nhưng cho phép task đã submit hoàn tất. shutdownNow() yêu cầu interrupt các task đang chạy và trả về các task đang chờ chưa bắt đầu; nó không bảo đảm mọi task lập tức kết thúc.

Trình tự shutdown thường gồm:

1. Chuyển component sang trạng thái CLOSING.
2. Ngừng nhận request/task mới.
3. Gọi shutdown() trên executor do component sở hữu.
4. Chờ task đang chạy hoàn tất trong deadline.
5. Nếu hết deadline, gọi shutdownNow() và xử lý task còn lại.
6. Chờ thêm trong giới hạn nếu cần.
7. Cleanup tài nguyên phụ thuộc sau khi worker không còn sử dụng.
8. Ghi nhận worker không dừng đúng hạn.

Nếu executor được inject từ component khác, borrower không shutdown executor. Owner của executor quyết định thời điểm kết thúc worker.

### ThreadFactory

ThreadFactory giúp thống nhất tên và thuộc tính của platform thread do executor tạo:

~~~java
AtomicInteger sequence = new AtomicInteger();

ThreadFactory factory = task -> {
    Thread thread = new Thread(
        task,
        "report-worker-" + sequence.incrementAndGet()
    );
    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) ->
        logger.error("Worker failed: " + t.getName(), error)
    );
    return thread;
};
~~~

Tên thread có tiền tố theo component giúp đọc thread dump dễ hơn. Tránh tạo thread name có cardinality quá cao trong metrics; tên có thể dùng trong log/diagnostic, còn metrics nên gắn nhãn theo pool hoặc component.

## 14. Thread limit ở hệ điều hành và container

Số platform thread tối đa không chỉ do JVM quyết định. Nó phụ thuộc nhiều giới hạn cùng lúc:

- Bộ nhớ còn lại cho native stack và cấu trúc thread.
- Giới hạn process/user của OS.
- Cgroup pids limit của container.
- Giới hạn kernel về số thread/task.
- CPU và memory quota.
- Các thread nền do JVM, GC, compiler, framework và thư viện tạo.

Trên Linux, có thể kiểm tra:

~~~bash
ulimit -u
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn cgroup phụ thuộc cgroup version và cách container mount filesystem. Trong cgroup v2, pids.current cho biết số task đang dùng và pids.max là giới hạn. Ở cgroup v1, đường dẫn và tên file có thể khác.

Một process có thể chạm pids limit dù memory còn. Ngược lại, nó có thể chạm memory limit do stack/native allocation dù pids limit còn. Cần kiểm tra cả hai.

### Thread count trong /proc

Trên Linux:

~~~bash
grep '^Threads:' /proc/<PID>/status
find /proc/<PID>/task -mindepth 1 -maxdepth 1 -type d | wc -l
~~~

Số task của process thường phản ánh native threads và có thể bao gồm thread runtime, GC, JIT, signal handling và worker. Không kỳ vọng con số này bằng đúng số thread nghiệp vụ mà ứng dụng tự tạo.

## 15. Chẩn đoán lỗi unable to create native thread

Khi JVM báo không tạo được native thread, điều tra theo thứ tự:

1. **Thread count:** kiểm tra ThreadMXBean, thread dump và /proc/PID/status.
2. **Pids limit:** kiểm tra pids.current/pids.max của container.
3. **User/process limit:** kiểm tra ulimit -u và giới hạn service manager.
4. **Native memory:** xem process RSS, container memory, NMT và stack budget.
5. **Stack size:** kiểm tra -Xss và số platform thread; không giảm stack tùy tiện.
6. **Thread leak:** tìm thread tăng theo thời gian, executor không shutdown hoặc task bị kẹt.
7. **Thread creation burst:** tìm đường code tạo thread theo request hoặc retry.
8. **Dependency wait:** nhiều worker có thể đang chờ database, network hoặc lock và không kết thúc.
9. **Runtime overhead:** tính cả thread nội bộ của JVM và thư viện.
10. **Sau khi sửa:** chạy lại tải đỉnh và xác nhận thread count đạt plateau.

Không nên chỉ tăng pids.max hoặc giảm Xss để che giấu thread leak. Trước tiên cần xác định ai tạo thread, thread nào không kết thúc và vì sao concurrency tăng.

## 16. Quan sát platform thread bằng JVM tools

### ThreadMXBean

ThreadMXBean cung cấp số thread hiện tại, số thread peak và tổng số thread đã được tạo trong JVM:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

int current = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long totalStarted = bean.getTotalStartedThreadCount();

System.out.printf(
    "current=%d, peak=%d, totalStarted=%d%n",
    current, peak, totalStarted
);
~~~

Các số liệu này hữu ích để phát hiện thread count tăng hoặc thread churn cao. Peak là mức cao nhất kể từ khi JVM khởi động hoặc lần reset peak gần nhất; totalStarted là tổng thread đã được start trong JVM, không phải số thread đang sống.

Nếu JVM hỗ trợ CPU time cho thread và quyền cho phép, có thể bật và đọc CPU time để phân biệt thread tiêu thụ CPU với thread chủ yếu chờ.

### Thread dump

Lấy thread dump bằng jcmd:

~~~bash
jcmd <PID> Thread.print -l
~~~

Thread dump cho biết tên, Java state, stack trace và một số thông tin lock. Dùng nhiều dump cách nhau vài giây để xem thread có tiến triển hay bị kẹt. Một snapshot không đủ để phân biệt thread đang chạy tác vụ lâu với thread bị treo.

### Java Flight Recorder

JFR có thể cung cấp sự kiện về thread start/end, park, monitor contention, CPU sample và scheduling tùy phiên bản/cấu hình. Nó giúp xác định thread nào được tạo nhiều, thread nào chờ lâu và stack trace tiêu thụ CPU.

Kết hợp ThreadMXBean, thread dump, JFR và OS-level metrics để hiểu cả trạng thái JVM lẫn tài nguyên native.

## 17. ThreadLocal, context classloader và vòng đời dài

Platform thread có thể sống lâu hơn một request. Nếu worker pool tái sử dụng thread, ThreadLocal values có thể còn tồn tại giữa các task nếu không remove.

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

remove() trong finally giúp tránh worker thread giữ RequestContext sau khi request kết thúc.

Context classloader của thread cũng có thể giữ classloader của ứng dụng/plugin. Nếu thread do module tạo ra tiếp tục sống sau khi module undeploy, classloader và object graph liên quan có thể không được thu hồi. Khi shutdown module, dừng thread, hủy task, unregister listener và khôi phục context classloader nếu code đã thay đổi nó.

Không nên để thread tự tạo sống vô hạn chỉ vì nó đang chờ queue. Worker cần có owner, điều kiện dừng và quy trình shutdown.

## 18. Các mẫu lỗi vòng đời platform thread

| Mẫu lỗi | Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|---|
| Thread leak | Thread count tăng qua thời gian | Tạo thread nhưng không kết thúc hoặc executor không shutdown | Xác định owner, dừng worker và giới hạn creation |
| Thread-per-request | Thread count tăng theo concurrency | Mỗi request tạo native thread | Dùng bounded executor hoặc mô hình virtual thread có giới hạn downstream |
| Worker không phản ứng interrupt | Shutdown chờ mãi | Task bỏ qua interruption hoặc native call không hủy | Thiết kế cancellation, timeout và close dependency |
| ThreadLocal retention | Heap giữ request/session sau khi request xong | Không remove ThreadLocal | try/finally và remove |
| Classloader leak | Classloader cũ còn sống sau redeploy | Thread hoặc context classloader giữ module | Dừng thread và gỡ tham chiếu |
| Thread creation failure | unable to create native thread | pids/memory/user limit hoặc quá nhiều thread | Đo giới hạn OS/container và giảm concurrency |
| Shutdown race | Task dùng resource đã đóng | Đóng pool/socket trước khi worker dừng | Dừng nhận việc, drain/cancel rồi cleanup |
| Daemon cleanup bị bỏ dở | Dữ liệu chưa flush khi JVM thoát | Dựa vào daemon thread cho công việc bắt buộc | Dùng graceful shutdown và deadline |

## 19. Ví dụ tổng hợp: worker platform thread có lifecycle rõ ràng

Một worker đơn giản có thể dùng BlockingQueue, interrupt để dừng và finally để cleanup:

~~~java
public final class QueueWorker implements AutoCloseable {
    private final BlockingQueue<Task> queue;
    private final Thread thread;
    private volatile boolean closing;

    public QueueWorker(BlockingQueue<Task> queue) {
        this.queue = queue;
        this.thread = new Thread(this::runLoop, "queue-worker");
        this.thread.setDaemon(false);
        this.thread.start();
    }

    private void runLoop() {
        try {
            while (!closing && !Thread.currentThread().isInterrupted()) {
                Task task = queue.take();
                process(task);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }

    public void submit(Task task) {
        if (closing) {
            throw new RejectedExecutionException("Worker is closing");
        }
        if (!queue.offer(task)) {
            throw new RejectedExecutionException("Worker queue is full");
        }
    }

    @Override
    public void close() {
        closing = true;
        thread.interrupt();

        try {
            thread.join(5_000);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }

        if (thread.isAlive()) {
            logWarning("Worker did not stop before deadline");
        }
    }
}
~~~

Ví dụ thể hiện một số nguyên tắc nhưng cần điều chỉnh cho hệ thống thực tế:

- Constructor start thread ngay; nếu muốn kiểm soát lifecycle chặt hơn, tách factory/start khỏi constructor để tránh publish object trước khi khởi tạo đầy đủ.
- submit() và close() có thể race; production code cần đồng bộ admission và shutdown để không nhận task sau khi đóng.
- close() interrupt worker đang chờ queue. Nếu process(task) không phản ứng với interrupt, worker có thể vẫn sống sau join timeout.
- Cần quy định xử lý task còn trong queue khi shutdown: drain, trả lại caller, persist hoặc hủy.
- releaseWorkerResources() phải đóng đúng tài nguyên do worker sở hữu.
- Nếu worker chỉ là một phần của service, ExecutorService có thể phù hợp hơn việc tự quản lý Thread.

## 20. Checklist quản lý platform thread

- [ ] Mỗi thread/worker có owner và mục đích rõ ràng.
- [ ] Không dùng run() thay cho start() khi cần concurrency.
- [ ] Thread object chỉ được start một lần.
- [ ] Thread có tên dễ nhận diện và uncaught exception được quan sát.
- [ ] Interruption được xử lý hợp tác; không nuốt InterruptedException.
- [ ] join hoặc awaitTermination có deadline phù hợp.
- [ ] Daemon chỉ dùng cho công việc có thể bỏ dở khi JVM thoát.
- [ ] ThreadLocal được remove sau từng task.
- [ ] Context classloader và listener được cleanup khi module dừng.
- [ ] Thread pool có worker count và queue giới hạn.
- [ ] Tổng số thread tính cả JVM, framework và native library.
- [ ] -Xss được tính trong memory budget và kiểm thử trước khi giảm.
- [ ] Container pids limit, memory limit và OS process limit được theo dõi.
- [ ] Có ThreadMXBean, thread dump hoặc JFR để điều tra.
- [ ] Shutdown ngừng nhận task, drain/cancel worker rồi mới đóng dependency.
- [ ] Đã kiểm tra hành vi ở tải đỉnh và khi dependency chậm.

## Kết luận

Platform thread là luồng thực thi Java gắn với native thread do hệ điều hành cung cấp. Trên các JVM phổ biến, quan hệ này thường là một-một, vì vậy mỗi platform thread tiêu thụ tài nguyên native như stack, kernel metadata và năng lực scheduling. Thread object trên heap chỉ là một phần của chi phí.

Vòng đời cần được quản lý từ NEW đến start, chạy, chờ, nhận interrupt và TERMINATED. Owner phải có cách dừng hợp tác, chờ kết thúc và cleanup ThreadLocal, context cùng tài nguyên mà worker đang giữ. Tạo thread không giới hạn có thể làm cạn native memory hoặc pids limit dù heap chưa đầy.

Dùng ThreadFactory và ExecutorService có giới hạn, đặt deadline cho shutdown, theo dõi ThreadMXBean cùng OS/container metrics và đọc thread dump/JFR khi có dấu hiệu bất thường. Hiểu ánh xạ Java-to-OS giúp lập ngân sách thread chính xác hơn và tránh lỗi không tạo được native thread trong môi trường production.

