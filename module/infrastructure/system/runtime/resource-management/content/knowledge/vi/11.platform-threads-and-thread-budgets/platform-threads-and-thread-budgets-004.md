# Thread daemon, thread không daemon và kết thúc tiến trình

## Mục tiêu

Một ứng dụng Java có thể đã hoàn tất công việc ở thread main nhưng tiến trình vẫn chưa kết thúc. Nguyên nhân thường là còn thread không daemon đang chạy, chờ queue, giữ socket hoặc nằm trong một thread pool chưa được đóng. Ngược lại, một tác vụ nền chạy trên daemon thread có thể bị dừng khi JVM bắt đầu thoát, dù tác vụ chưa hoàn thành.

Hiểu đúng daemon và non-daemon là một phần của quản lý platform thread và ngân sách thread. Trạng thái daemon ảnh hưởng đến điều kiện JVM kết thúc; nó không tự quản lý tài nguyên, không thay thế shutdown và không làm thread tiêu thụ ít CPU hay bộ nhớ hơn.

Sau bài học, người học có thể:

- Phân biệt platform thread daemon và non-daemon.
- Giải thích điều kiện JVM bắt đầu shutdown khi các non-daemon thread kết thúc.
- Thiết lập daemon status đúng thời điểm và hiểu quy tắc kế thừa từ thread tạo.
- Nhận diện thread pool hoặc worker đang giữ tiến trình sống.
- Thiết kế graceful shutdown cho executor và tác vụ nền.
- Dùng shutdown hook đúng phạm vi và hiểu giới hạn của nó.
- Điều tra tiến trình không thoát bằng thread dump và metric thread.

## 1. Platform thread và trạng thái daemon

Platform thread là thread Java được ánh xạ tới thread do hệ điều hành lập lịch. Nó có stack và trạng thái thực thi riêng. Trên JVM, mỗi Thread có một thuộc tính daemon:

- **Non-daemon thread** là thread thông thường. JVM phải chờ các non-daemon thread kết thúc trước khi tự thoát theo cơ chế shutdown bình thường.
- **Daemon thread** là thread nền không giữ JVM sống. Khi chỉ còn daemon thread đang chạy, JVM có thể bắt đầu quá trình shutdown.

Thread main của ứng dụng thông thường là non-daemon. Các thread do ứng dụng hoặc thư viện tạo có thể là daemon hoặc non-daemon tùy thread tạo, ThreadFactory và cấu hình cụ thể.

### Daemon không phải là mức ưu tiên thấp

Daemon status không quyết định thread được cấp CPU ít hơn, không giảm kích thước stack và không làm thread tự động bị giới hạn tài nguyên. Một daemon thread chạy vòng lặp CPU vô hạn vẫn có thể tiêu thụ CPU như thread khác khi JVM còn hoạt động.

Daemon chỉ ảnh hưởng tới điều kiện JVM chờ thread trước khi kết thúc. Vì vậy, không dùng daemon như một cách tối ưu CPU hoặc bộ nhớ.

### Sơ đồ điều kiện kết thúc JVM

~~~text
JVM đang chạy
    |
    v
Còn ít nhất một non-daemon thread?
    |
    +-- Có --> JVM tiếp tục chạy
    |
    +-- Không --> Bắt đầu shutdown sequence
                    |
                    v
              Chạy shutdown hooks
                    |
                    v
              Hoàn tất shutdown
~~~

Sơ đồ mô tả đường thoát bình thường khi không có yêu cầu shutdown tường minh. System.exit() hoặc sự kiện shutdown từ môi trường có thể bắt đầu shutdown ngay cả khi vẫn còn non-daemon thread.

## 2. Khi nào JVM kết thúc?

Theo quy tắc thông thường, JVM tiếp tục chạy trong khi còn ít nhất một non-daemon thread đang hoạt động. Khi tất cả non-daemon thread đã kết thúc, JVM bắt đầu shutdown. Daemon thread còn lại không ngăn quá trình này.

Ví dụ:

~~~java
public class NonDaemonExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(5000);
                System.out.println("Worker completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "important-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main completed");
    }
}
~~~

Khi main kết thúc, important-worker vẫn là non-daemon và còn chạy. Vì vậy JVM tiếp tục sống cho tới khi worker hoàn tất hoặc một cơ chế shutdown khác được kích hoạt.

Nếu worker bị treo vô thời hạn, tiến trình cũng có thể tiếp tục tồn tại vô thời hạn. Thread.join() có thể được dùng để một thread chờ thread khác kết thúc, nhưng join không thay đổi daemon status và cũng không tự dừng thread.

### Daemon thread không giữ JVM sống

Ví dụ:

~~~java
public class DaemonExample {
    public static void main(String[] args) {
        Thread background = new Thread(() -> {
            while (true) {
                doBackgroundWork();
            }
        }, "best-effort-background");

        background.setDaemon(true);
        background.start();

        System.out.println("main completed");
    }

    private static void doBackgroundWork() {
        // Công việc nền minh họa.
    }
}
~~~

Sau khi main kết thúc, nếu không còn non-daemon thread nào khác, JVM có thể bắt đầu shutdown mà không chờ vòng lặp daemon hoàn tất. Không thể dựa vào việc daemon thread sẽ chạy thêm một khoảng thời gian nhất định.

Khi JVM thoát, daemon thread có thể bị dừng đột ngột. Không có bảo đảm rằng finally của tác vụ đang chạy sẽ được thực thi hoặc dữ liệu đang ghi sẽ được flush hoàn chỉnh. Vì vậy, daemon phù hợp với công việc nền có thể bỏ dở và có thể tái tạo, chẳng hạn một số hoạt động giám sát best-effort. Nó không phù hợp với giao dịch, ghi dữ liệu quan trọng hoặc tác vụ phải hoàn tất.

## 3. Thiết lập daemon status đúng thời điểm

Có thể kiểm tra trạng thái bằng isDaemon() và thiết lập bằng setDaemon(boolean):

~~~java
Thread worker = new Thread(task, "report-worker");
worker.setDaemon(false);
System.out.println(worker.isDaemon());
worker.start();
~~~

setDaemon() phải được gọi trước start(). Nếu gọi sau khi thread đã bắt đầu, JVM ném IllegalThreadStateException.

### Daemon status được kế thừa

Khi tạo một platform thread mới, daemon status mặc định được kế thừa từ thread đang tạo nó. Vì vậy:

- Thread được tạo từ non-daemon thread mặc định là non-daemon.
- Thread được tạo từ daemon thread mặc định là daemon.
- Ứng dụng có thể ghi đè mặc định bằng setDaemon() trước khi gọi start().

Việc kế thừa có thể khiến một thread mới trở thành daemon ngoài dự định nếu nó được tạo bên trong một daemon worker. Đối với thread quan trọng, nên đặt trạng thái rõ ràng hoặc dùng ThreadFactory có chính sách xác định.

### Không dùng daemon status như hợp đồng lifecycle

Một thư viện có thể tạo thread nội bộ với daemon status khác nhau giữa phiên bản hoặc cấu hình. Đừng suy luận rằng mọi thread do thư viện tạo đều là daemon. Khi điều tra tiến trình không thoát, hãy kiểm tra thread thực tế bằng thread dump hoặc ThreadMXBean.

## 4. ThreadFactory và chính sách daemon cho worker

ThreadFactory cho phép kiểm soát cách executor tạo thread. Có thể đặt tên, daemon status và uncaught exception handler tại một nơi:

~~~java
ThreadFactory workerFactory = task -> {
    Thread thread = new Thread(task, "image-worker");
    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) -> {
        System.err.println(
            "Uncaught failure in " + t.getName() + ": " + error
        );
    });
    return thread;
};
~~~

Trong ứng dụng thực tế, nên tạo tên có chỉ số hoặc định danh pool để dễ đọc thread dump, ví dụ image-worker-1, image-worker-2. Tránh dùng cùng một tên cho nhiều loại worker vì khó nhận diện nguồn giữ tiến trình sống.

### Mặc định của Executors

Các factory phổ biến như Executors.newFixedThreadPool() và Executors.newSingleThreadExecutor() sử dụng thread factory mặc định của JDK. Thread được tạo bởi Executors.defaultThreadFactory() là non-daemon và có priority thông thường.

Điều đó có nghĩa một executor chưa shutdown có thể giữ JVM sống ngay cả khi ứng dụng đã hoàn tất phần main. Với fixed thread pool, worker core thường tồn tại cho tới khi executor được shutdown.

Một số pool có idle timeout, nhưng timeout không thay thế việc đóng executor. Không dựa vào việc chờ worker tự hết hạn để kết thúc tiến trình đúng hạn.

### ThreadFactory daemon cho tác vụ best-effort

Ví dụ dưới đây tạo daemon worker:

~~~java
ThreadFactory daemonFactory = task -> {
    Thread thread = new Thread(task, "telemetry-worker");
    thread.setDaemon(true);
    return thread;
};
~~~

Chỉ dùng chính sách này khi tác vụ có thể bị dừng mà không làm mất dữ liệu quan trọng hoặc phá vỡ tính nhất quán. Nếu telemetry cần được gửi trước khi process thoát, hãy cung cấp một bước flush/shutdown tường minh và chờ có giới hạn.

## 5. ExecutorService có thể giữ JVM sống

Executor quản lý một hoặc nhiều worker thread. Việc tạo executor không đồng nghĩa nó tự kết thúc khi không còn task. Worker có thể tiếp tục chờ queue và giữ JVM sống nếu chúng là non-daemon.

Ví dụ:

~~~java
ExecutorService executor =
    Executors.newFixedThreadPool(4);

executor.submit(() -> processOrder());

// Nếu không gọi shutdown(), các worker có thể tiếp tục sống.
~~~

Trong ví dụ, main có thể kết thúc nhưng các worker của pool vẫn chờ task mới. Đây là một nguyên nhân phổ biến khiến chương trình command-line hoặc test suite không thoát.

### Hai phương thức shutdown khác nhau

| Phương thức | Hành vi |
| --- | --- |
| shutdown() | Ngừng nhận task mới; các task đã submit được phép hoàn tất |
| shutdownNow() | Yêu cầu dừng ngay bằng cách interrupt worker và trả về các task đang chờ chưa bắt đầu |

shutdownNow() là yêu cầu best-effort. Nó không cưỡng bức dừng một thread đang chạy nếu task bỏ qua interrupt hoặc bị chặn trong thao tác không phản hồi interrupt.

### Graceful shutdown có thời hạn

Một quy trình thường dùng:

1. Gọi shutdown() để không nhận task mới.
2. Chờ awaitTermination() trong một khoảng thời gian xác định.
3. Nếu hết hạn, gọi shutdownNow() để yêu cầu hủy các task còn lại.
4. Chờ thêm một khoảng ngắn để worker phản hồi interrupt.
5. Nếu thread vẫn chưa dừng, ghi nhận tình trạng và điều tra task không hợp tác.

Ví dụ:

~~~java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> notStarted = executor.shutdownNow();
            System.err.println(
                "Tasks not started: " + notStarted.size()
            );

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Các thời hạn 30 và 10 giây chỉ là ví dụ. Chọn deadline theo SLA và thời gian tối đa mà ứng dụng có thể dành cho shutdown.

### Task phải hợp tác với interrupt

Code chạy lâu nên kiểm tra interrupt hoặc dùng API có thể phản hồi interrupt:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WorkItem item = queue.take();
    process(item);
}
~~~

queue.take() có thể ném InterruptedException; code thực tế cần xử lý theo chính sách dừng của worker và khôi phục interrupt khi cần. Không nuốt InterruptedException rồi tiếp tục vòng lặp như chưa có gì xảy ra.

Nếu task đang ghi dữ liệu hoặc xử lý giao dịch, cần xác định điểm dừng an toàn, rollback hoặc commit theo hợp đồng nghiệp vụ. Interrupt không tự bảo đảm tài nguyên đã được đóng đúng cách.

## 6. Shutdown hook và quá trình JVM thoát

Ứng dụng có thể đăng ký shutdown hook để thực hiện cleanup khi JVM bắt đầu shutdown:

~~~java
Thread hook = new Thread(() -> {
    stopAcceptingRequests();
    shutdownWorkers();
}, "application-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

Shutdown hook là một thread được JVM khởi chạy trong shutdown sequence. Các hook đã đăng ký được khởi chạy theo thứ tự không xác định và có thể chạy đồng thời. Vì vậy, không thiết kế hook phụ thuộc vào thứ tự thực thi của hook khác.

### Khi nào shutdown hook chạy?

Shutdown hook thường được gọi khi:

- Tất cả non-daemon thread kết thúc và JVM bắt đầu shutdown bình thường.
- Ứng dụng gọi System.exit() hoặc Runtime.exit().
- JVM nhận một số tín hiệu kết thúc có thể xử lý bằng shutdown sequence, chẳng hạn SIGTERM trên môi trường Unix-like.

Hành vi cụ thể phụ thuộc hệ điều hành và cách JVM được dừng. Tín hiệu cưỡng bức như SIGKILL (kill -9) không cho JVM cơ hội chạy shutdown hook.

### Giới hạn của shutdown hook

- Không có bảo đảm thứ tự giữa nhiều hook.
- Hook có thể chạy đồng thời và tranh chấp tài nguyên.
- JVM chờ các hook kết thúc; một hook bị treo có thể kéo dài shutdown.
- Không có bảo đảm hook chạy khi process bị kill cưỡng bức hoặc máy mất điện.
- Không dùng hook làm cơ chế duy nhất để bảo vệ dữ liệu quan trọng.

Giữ hook ngắn, có timeout và có thể chạy lặp an toàn theo thiết kế. Tránh phụ thuộc vào service đã bị đóng, tránh deadlock và không gọi System.exit() bên trong hook.

### Shutdown hook không thay thế lifecycle cleanup

File, socket, transaction, buffer và subscription nên được đóng ngay tại nơi sở hữu chúng khi công việc kết thúc. Shutdown hook chỉ là lớp cleanup cuối cùng ở cấp process, hữu ích để dừng server, từ chối request mới và yêu cầu executor hoàn tất.

Không giữ mọi tài nguyên tới lúc JVM shutdown chỉ vì đã có hook. Nếu ứng dụng chạy lâu, tài nguyên sẽ bị giữ trong toàn bộ thời gian hoạt động.

## 7. Phân biệt shutdown, exit và halt

| Cơ chế | Ý nghĩa |
| --- | --- |
| Non-daemon thread kết thúc hết | JVM bắt đầu shutdown bình thường |
| System.exit(status) | Yêu cầu JVM bắt đầu shutdown sequence với exit status |
| Runtime.getRuntime().exit(status) | Tương đương cơ chế exit của Runtime |
| Runtime.getRuntime().halt(status) | Dừng JVM ngay, bỏ qua shutdown hooks và cleanup thông thường |
| SIGTERM hoặc yêu cầu dừng có thể xử lý | JVM thường bắt đầu shutdown sequence |
| SIGKILL / kill -9 | Hệ điều hành dừng process cưỡng bức; hook không chạy |

System.exit() không đơn giản là kết thúc thread gọi nó. Nó bắt đầu shutdown cho toàn JVM. Các shutdown hook có cơ hội chạy trước khi JVM dừng hoàn toàn.

Runtime.halt() bỏ qua shutdown hooks. Chỉ dùng trong tình huống đặc biệt khi cần dừng cưỡng bức và chấp nhận mất các bước cleanup.

Trong container, nền tảng điều phối thường gửi tín hiệu dừng rồi chờ grace period trước khi kill cưỡng bức. Ứng dụng cần dừng nhận request, drain task và đóng tài nguyên trong khoảng thời gian được cấp. Nếu hook hoặc shutdown sequence chạy lâu hơn grace period, process có thể bị kill trước khi cleanup hoàn tất.

## 8. Virtual thread khác platform thread ở điểm daemon

Virtual thread là thread do JVM quản lý và được lập lịch lên một số platform thread. Theo đặc tả Java hiện đại, virtual thread luôn là daemon thread. Vì vậy, virtual thread không giữ JVM sống khi tất cả non-daemon thread đã kết thúc.

Điểm này rất quan trọng khi chuyển một tác vụ từ platform thread sang virtual thread. Một tác vụ có thể đang chạy trên virtual thread nhưng JVM vẫn có thể bắt đầu shutdown nếu không còn non-daemon thread hoặc cơ chế điều phối nào giữ ứng dụng sống.

Ví dụ với JDK 21 trở lên:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> performTask());
}
~~~

ExecutorService trong ví dụ được đóng khi thoát khỏi try-with-resources; thao tác close chờ các task đã submit hoàn tất theo hợp đồng của executor. Cách dùng này yêu cầu JDK hỗ trợ virtual threads và ExecutorService AutoCloseable, chẳng hạn JDK 21.

Không dựa vào daemon status của virtual thread để quản lý completion. Hãy join, chờ future, đóng executor hoặc dùng cơ chế structured concurrency phù hợp với phiên bản JDK.

## 9. Thread daemon vẫn tiêu thụ ngân sách tài nguyên

Daemon thread vẫn cần stack, cấu trúc quản lý và thời gian CPU khi chạy. Một ứng dụng có quá nhiều daemon thread vẫn có thể:

- Tăng native memory do thread stack.
- Tăng chi phí scheduling và context switching.
- Tạo contention trên lock hoặc tài nguyên dùng chung.
- Tăng số lượng thread cần theo dõi và điều tra.
- Gây áp lực lên giới hạn thread/process của hệ điều hành hoặc container.

Do đó, ngân sách thread phải tính cả daemon và non-daemon. Daemon status không phải cách thay thế giới hạn concurrency hoặc thread pool.

### Các thành phần của thread budget

Khi lập ngân sách platform thread, xem xét:

- Thread của server, acceptor và event loop.
- Worker pool xử lý request hoặc tác vụ nền.
- Scheduler và timer.
- Thread của client, database driver và thư viện.
- GC, JIT compiler và các thread nội bộ JVM.
- Thread do JNI hoặc native library tạo nếu có.

Mỗi platform thread có thể cần stack native. Tùy chọn -Xss điều chỉnh kích thước stack Java cho các platform thread theo cách triển khai JVM, nhưng giảm quá thấp có thể gây StackOverflowError; tăng quá cao làm ngân sách native tăng theo số thread.

### Đặt giới hạn thay vì tạo thread vô hạn

Tránh tạo một platform thread mới cho mỗi request nếu tải có thể tăng không giới hạn. Dùng executor có giới hạn worker và queue, hoặc cơ chế concurrency phù hợp. Đặt queue capacity, timeout, rejection policy và backpressure để hệ thống không tích lũy công việc vô hạn.

Một thread pool có quá ít worker có thể làm queue tăng và latency cao; quá nhiều worker có thể làm CPU contention, native memory và context switching tăng. Cần đo throughput, latency, CPU, thread count và queue depth khi điều chỉnh.

## 10. Chẩn đoán tiến trình không kết thúc

Nếu ứng dụng đã in thông báo hoàn tất nhưng process vẫn sống, hãy kiểm tra thread còn tồn tại thay vì đoán rằng JVM bị treo.

### Thread dump bằng jcmd

Liệt kê JVM:

~~~bash
jcmd -l
~~~

In thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng jstack nếu có trong JDK phù hợp:

~~~bash
jstack <pid>
~~~

Thread dump cho biết tên thread, daemon status, trạng thái và stack trace. Tìm các thread ứng dụng có tên như pool-*, worker-*, scheduler-*, Timer-* hoặc tên do thư viện tạo.

### Đọc trạng thái thread

| Trạng thái | Ý nghĩa thường gặp | Câu hỏi điều tra |
| --- | --- | --- |
| RUNNABLE | Có thể đang chạy hoặc sẵn sàng chạy | Có vòng lặp CPU hoặc native call kéo dài không? |
| BLOCKED | Đang chờ monitor lock | Thread nào giữ lock và critical section có quá dài không? |
| WAITING | Chờ vô thời hạn một điều kiện | Có worker chờ queue hoặc latch mà không được đánh thức không? |
| TIMED_WAITING | Chờ có thời hạn | Có timer, sleep hoặc pool worker đang chờ không? |
| TERMINATED | Thread đã kết thúc | Không còn giữ process sống |

Trạng thái không tự cho biết thread là daemon hay non-daemon. Hãy xem daemon flag trong thread dump hoặc truy vấn ThreadMXBean.

### Theo dõi bằng ThreadMXBean

Java Management API cung cấp các chỉ số thread:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean =
    ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("started=" + bean.getTotalStartedThreadCount());
~~~

Các chỉ số này giúp theo dõi số thread hiện tại, số daemon thread, số thread đỉnh và tổng số thread đã được tạo. Chúng không thay thế thread dump vì không cho biết stack của từng thread đang giữ tiến trình sống.

### Quy trình tìm thread giữ JVM

1. Xác nhận process vẫn còn tồn tại sau khi ứng dụng báo hoàn tất.
2. Lấy thread dump và tìm các thread còn sống thuộc ứng dụng hoặc thư viện.
3. Kiểm tra daemon status và stack trace.
4. Nếu thread thuộc executor, tìm nơi tạo executor và kiểm tra shutdown().
5. Nếu thread chờ queue hoặc latch, tìm điều kiện dừng và cơ chế đánh thức.
6. Nếu thread chạy vô hạn, kiểm tra interrupt handling và cancellation.
7. Nếu thread thuộc server/client, gọi lifecycle stop/close đúng cách.
8. Đo lại thời gian shutdown và xác nhận process thoát trong deadline.

Không kill process ngay khi thấy thread còn sống. Trước tiên xác định thread đang làm việc hợp lệ, bị treo hay bị quên shutdown.

## 11. Thiết kế shutdown cho ứng dụng server

Một server thường có nhiều thành phần sống lâu: listener socket, acceptor, worker pool, scheduler, client pool và background consumer. Shutdown cần diễn ra theo thứ tự để không nhận thêm công việc trong lúc các thành phần nền đã bị đóng.

Một trình tự khái quát:

~~~text
Nhận tín hiệu dừng
       |
       v
Ngừng nhận request mới
       |
       v
Drain request/task đang chạy
       |
       v
Đóng scheduler và background producer
       |
       v
Shutdown worker executors
       |
       v
Đóng connection, socket và tài nguyên nền
       |
       v
JVM thoát
~~~

Trình tự thực tế phụ thuộc quan hệ producer/consumer. Ví dụ, cần dừng producer trước khi drain consumer queue; nếu đóng consumer quá sớm, producer vẫn có thể gửi task mới vào thành phần đã dừng.

### Ví dụ shutdown hook có giới hạn

~~~java
Thread hook = new Thread(() -> {
    server.stopAcceptingRequests();
    shutdownExecutor(requestWorkers);
    shutdownExecutor(backgroundWorkers);
    closeConnections();
}, "server-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

Các phương thức server, shutdownExecutor và closeConnections là abstraction của ứng dụng. Cần bảo đảm:

- Hook không phụ thuộc vào thứ tự của hook khác.
- Mỗi bước có timeout hoặc deadline.
- Cleanup tiếp tục với tài nguyên còn lại nếu một bước thất bại.
- Task được interrupt có thể dừng hợp tác.
- Thời gian tổng nằm trong grace period của nền tảng triển khai.
- Log đủ thông tin nhưng không ghi dữ liệu nhạy cảm.

### Không để hook chờ chính nó

Một hook không nên chờ vô hạn một executor hoặc service chỉ có thể kết thúc nhờ một hook khác. Vì các hook chạy đồng thời và thứ tự không xác định, dependency giữa chúng có thể gây deadlock hoặc timeout. Hãy điều phối shutdown tập trung trong một lifecycle owner khi có thể.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đánh dấu worker quan trọng là daemon | JVM có thể thoát khi công việc chưa hoàn tất | Dùng non-daemon và quản lý shutdown |
| Cho rằng daemon thread ít tốn CPU | Thread vẫn có thể bão hòa CPU | Giới hạn concurrency và đo CPU |
| Quên shutdown executor | Worker non-daemon giữ process sống | Gọi shutdown và awaitTermination |
| Dùng shutdownNow như kill cưỡng bức | Task bỏ qua interrupt vẫn tiếp tục chạy | Thiết kế cancellation hợp tác và deadline |
| Gọi setDaemon sau start | IllegalThreadStateException | Đặt daemon status trước start |
| Không biết daemon status được kế thừa | Thread mới có trạng thái ngoài dự kiến | Đặt rõ trong ThreadFactory |
| Dùng daemon cho ghi dữ liệu quan trọng | Tác vụ có thể bị dừng khi JVM thoát | Flush và chờ hoàn tất trong lifecycle |
| Dùng shutdown hook làm cleanup duy nhất | Không cleanup khi SIGKILL hoặc mất điện | Đóng tài nguyên ngay khi scope kết thúc |
| Hook phụ thuộc thứ tự hook khác | Race condition hoặc deadlock | Gom điều phối vào một owner và tránh dependency ẩn |
| Tạo quá nhiều platform thread | Tăng native memory và scheduling overhead | Thread budget, bounded executor và backpressure |
| Không đặt tên thread | Khó tìm thread giữ process | Dùng ThreadFactory với tên có ý nghĩa |

## 13. Ví dụ lựa chọn daemon hay non-daemon

| Công việc | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Worker xử lý giao dịch đã nhận | Non-daemon | Cần hoàn tất hoặc shutdown có kiểm soát |
| Consumer ghi dữ liệu bền vững | Non-daemon | Không nên mất task chỉ vì main kết thúc |
| Thread phục vụ server | Non-daemon | Phải giữ server hoạt động cho tới khi nhận shutdown |
| Tác vụ telemetry best-effort | Có thể daemon | Có thể bỏ dở khi process kết thúc nếu đã chấp nhận rõ |
| Cache refresh có thể chạy lại | Tùy lifecycle | Cần quyết định có phải chờ lần refresh cuối hay không |
| Công việc bắt buộc hoàn tất trước khi trả kết quả | Non-daemon hoặc được join/chờ tường minh | Phải quản lý completion rõ ràng |
| Virtual thread | Daemon theo đặc tả | Caller phải chờ hoặc quản lý executor nếu công việc phải hoàn tất |

Không có lựa chọn daemon/non-daemon đúng cho mọi ứng dụng. Quyết định dựa trên yêu cầu durability, completion, shutdown deadline và owner của công việc.

## 14. Checklist quản lý daemon và kết thúc tiến trình

- [ ] Đã xác định thread nào phải giữ JVM sống và thread nào là best-effort.
- [ ] Đã đặt daemon status trước khi gọi start().
- [ ] Đã hiểu daemon status mặc định được kế thừa từ thread tạo.
- [ ] Đã kiểm tra ThreadFactory của executor và thư viện.
- [ ] Đã tính daemon và non-daemon vào thread budget.
- [ ] Mọi ExecutorService đều có owner và lifecycle shutdown rõ ràng.
- [ ] Đã dùng shutdown/awaitTermination với deadline phù hợp.
- [ ] Task dài có xử lý interrupt và điểm dừng an toàn.
- [ ] Shutdown hook ngắn, bounded và không phụ thuộc thứ tự hook khác.
- [ ] Không dựa vào shutdown hook cho cleanup bắt buộc khi process có thể bị kill cưỡng bức.
- [ ] Đã phân biệt System.exit, Runtime.exit và Runtime.halt.
- [ ] Đã xem xét grace period khi chạy trong container/orchestrator.
- [ ] Đã dùng thread dump hoặc ThreadMXBean khi process không thoát.
- [ ] Đã đặt tên thread để việc điều tra dễ dàng.
- [ ] Đã xác minh process kết thúc đúng deadline và dữ liệu quan trọng được hoàn tất.

Daemon thread không giữ JVM sống, còn non-daemon thread giữ tiến trình hoạt động cho tới khi kết thúc hoặc shutdown được yêu cầu tường minh. Quyết định daemon phải dựa trên yêu cầu hoàn tất công việc; việc giải phóng executor, socket, buffer và các tài nguyên khác vẫn cần lifecycle cleanup riêng. Thread dump, ThreadMXBean và shutdown có deadline giúp xác định chính xác thành phần đang giữ tiến trình và kết thúc ứng dụng có kiểm soát.
