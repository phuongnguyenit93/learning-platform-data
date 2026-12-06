# Daemon thread và ảnh hưởng tới thời điểm tiến trình kết thúc

Một chương trình Java có thể tạo thread nền để ghi log, làm mới cache, theo dõi metric hoặc xử lý công việc phụ. Khi thread chính hoàn tất, ứng dụng có thể tiếp tục chạy vì vẫn còn thread khác hoạt động. Nhưng nếu thread còn lại là daemon thread, nó không giữ JVM sống. Khi không còn thread non-daemon nào và JVM bắt đầu shutdown, các daemon thread không được bảo đảm có thời gian hoàn tất công việc.

Quy tắc này ảnh hưởng trực tiếp đến thời điểm tiến trình kết thúc, việc ghi dữ liệu cuối cùng, giải phóng tài nguyên và thiết kế các tác vụ nền. Chọn daemon hay non-daemon vì thế là quyết định về vòng đời ứng dụng, không chỉ là một thuộc tính đặt trên Thread.

Bài học thuộc chương **Luồng Java** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên. Người học thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt daemon thread và non-daemon thread.
- Giải thích điều kiện khiến JVM bắt đầu shutdown khi các thread kết thúc.
- Dự đoán ứng dụng có tiếp tục chạy sau khi main() trả về hay không.
- Cấu hình daemon status đúng thời điểm và hiểu quy tắc kế thừa từ thread tạo ra.
- Phân biệt daemon status với thread priority, trạng thái và cơ chế lập lịch.
- Giải thích vai trò và giới hạn của shutdown hook.
- Quản lý vòng đời ExecutorService, scheduled task và virtual thread.
- Thiết kế quy trình graceful shutdown để hoàn tất công việc quan trọng.
- Chẩn đoán tiến trình không thoát hoặc thoát trước khi tác vụ nền hoàn tất.

## 1. Daemon thread là gì?

Trong Java, mỗi thread có thuộc tính daemon. Một thread có thể là:

- **Non-daemon thread:** thread thông thường; khi còn hoạt động, nó giữ JVM tiếp tục chạy.
- **Daemon thread:** thread nền; sự tồn tại của nó không ngăn JVM bắt đầu shutdown khi tất cả non-daemon thread đã kết thúc.

Thread main của ứng dụng thông thường là non-daemon. Các thread được tạo từ main thường kế thừa daemon status của thread tạo ra chúng, trừ khi chương trình đặt lại thuộc tính trước khi start.

Daemon thread phù hợp với công việc nền có thể bỏ dở khi ứng dụng kết thúc, chẳng hạn một tác vụ theo dõi best-effort. Nó không phù hợp cho công việc cần bảo đảm hoàn thành như commit giao dịch, ghi dữ liệu quan trọng hoặc đóng tài nguyên theo một trình tự bắt buộc.

### Daemon không có nghĩa là thread ít ưu tiên

Daemon status chỉ tham gia quyết định JVM có cần tiếp tục sống vì thread đó hay không. Nó không tự động:

- Làm thread chạy chậm hơn.
- Hạ thread priority.
- Giới hạn CPU hoặc bộ nhớ.
- Ngăn thread truy cập object dùng chung.
- Bảo đảm thread bị tạm dừng ngay khi main() kết thúc.
- Cung cấp cơ chế dừng an toàn hoặc cleanup tự động.

Thread priority là thuộc tính riêng và cách hệ điều hành/JVM xử lý priority phụ thuộc nền tảng. Không dùng daemon status để điều khiển scheduling.

## 2. Điều kiện JVM tiếp tục chạy

JVM thông thường tiếp tục hoạt động khi còn ít nhất một non-daemon thread chưa kết thúc. Khi tất cả non-daemon thread đã kết thúc, JVM bắt đầu quá trình shutdown tự nhiên.

Ngoài kết thúc tự nhiên, shutdown cũng có thể được khởi tạo bằng các API như System.exit() hoặc Runtime.exit(), hoặc bởi tín hiệu kết thúc mà JVM xử lý theo nền tảng.

### Trường hợp main() kết thúc nhưng worker còn sống

~~~java
public class ProcessLifetime {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(5_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        worker.start();
        System.out.println("main finished");
    }
}
~~~

Thread worker mặc định kế thừa daemon status của main. Vì main là non-daemon, worker trong ví dụ cũng là non-daemon. Sau khi main() trả về, JVM vẫn phải tiếp tục chạy cho tới khi worker kết thúc.

Nếu đặt worker thành daemon trước khi start:

~~~java
worker.setDaemon(true);
worker.start();
~~~

thì worker không giữ JVM sống. Sau khi main() kết thúc và không còn non-daemon thread nào khác, JVM có thể bước vào shutdown trước khi worker ngủ xong. Dòng Worker finished có thể không xuất hiện.

Không nên dựa vào timing để khẳng định daemon thread chắc chắn bị dừng ngay sau dòng cuối của main(). JVM bắt đầu shutdown khi điều kiện liveness được thỏa mãn; shutdown hooks vẫn có thể chạy trước khi JVM hoàn tất việc dừng.

### Bảng quyết định đơn giản

| Thread còn hoạt động | JVM có bị thread đó giữ sống? |
|---|---|
| Một non-daemon thread | Có |
| Nhiều non-daemon thread | Có |
| Chỉ còn daemon thread | Không |
| Không còn thread nào | JVM có thể hoàn tất shutdown |
| Đã gọi System.exit() | Shutdown được khởi tạo dù non-daemon thread còn chạy |
| Đã gọi Runtime.halt() | JVM dừng ngay, bỏ qua shutdown hooks |

Quy tắc này nói về liveness của JVM. Tiến trình vẫn có thể kết thúc do lỗi nghiêm trọng, tín hiệu hệ điều hành hoặc cơ chế dừng bên ngoài.

## 3. Cấu hình daemon status

Java cung cấp hai phương thức chính:

~~~java
thread.setDaemon(true);
boolean daemon = thread.isDaemon();
~~~

setDaemon(true) đặt thread thành daemon; setDaemon(false) đặt thành non-daemon.

### Phải đặt trước start()

~~~java
Thread worker = new Thread(() -> doBackgroundWork());

worker.setDaemon(true);
worker.start();
~~~

Không thể đổi daemon status sau khi thread đã start. Gọi setDaemon() trên thread đã bắt đầu sẽ ném IllegalThreadStateException.

~~~java
Thread worker = new Thread(() -> doWork());
worker.start();

worker.setDaemon(true); // IllegalThreadStateException
~~~

Hãy quyết định daemon status ngay lúc tạo thread, trước khi bàn giao thread cho thành phần khác.

### Daemon status được kế thừa

Một thread mới mặc định kế thừa daemon status từ thread đang tạo nó.

~~~java
Thread parent = new Thread(() -> {
    Thread child = new Thread(() -> doChildWork());

    System.out.println(child.isDaemon());
});

parent.setDaemon(true);
parent.start();
~~~

Trong ví dụ, child mặc định là daemon vì parent là daemon.

Quy tắc kế thừa giúp các thread được tạo bên trong một nhóm công việc có cùng chính sách vòng đời. Tuy nhiên, ứng dụng vẫn có thể đặt daemon status tường minh cho child trước khi start.

### Kiểm tra daemon status

~~~java
Thread current = Thread.currentThread();

System.out.println("name = " + current.getName());
System.out.println("daemon = " + current.isDaemon());
System.out.println("state = " + current.getState());
~~~

Để hiểu liveness của tiến trình, hãy xem daemon status cùng với trạng thái và vòng đời của thread. Một thread daemon đang RUNNABLE vẫn không giữ JVM sống; một thread non-daemon đang WAITING vẫn có thể giữ JVM sống vô thời hạn.

## 4. Vòng đời của daemon thread và non-daemon thread

Daemon và non-daemon dùng chung vòng đời Thread. Daemon status không tạo ra một loại trạng thái thực thi mới.

Các trạng thái Java gồm NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING và TERMINATED.

~~~text
       new Thread()
             |
             v
            NEW
             |
       setDaemon() (nếu cần)
             |
           start()
             |
             v
          RUNNABLE
          /   |   \
         v    v    v
      BLOCKED WAITING TIMED_WAITING
          \    |    /
           \   |   /
            RUNNABLE
                |
           run() kết thúc
                |
                v
           TERMINATED
~~~

Cả daemon và non-daemon đều có thể bị block, chờ lock, sleep, chờ I/O hoặc kết thúc bình thường. Khác biệt nằm ở việc thread đó có ngăn JVM shutdown hay không.

### Thread daemon vẫn có thể giữ lock

Một daemon thread có thể giữ monitor, cập nhật object dùng chung hoặc thực hiện I/O. Nếu nó không kết thúc đúng cách, các thread khác vẫn có thể bị ảnh hưởng trong lúc JVM còn chạy.

Daemon status không thay thế synchronization, timeout, cancellation hay quản lý tài nguyên.

## 5. Ví dụ so sánh daemon và non-daemon

Có thể chạy hai chương trình độc lập để quan sát thời điểm JVM kết thúc.

### Ví dụ A: non-daemon worker giữ JVM sống

~~~java
public class NonDaemonExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(3_000);
                System.out.println("non-daemon task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "important-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main returned");
    }
}
~~~

Sau khi main() trả về, worker vẫn là non-daemon. JVM tiếp tục chạy để worker có thể hoàn tất và in thông báo.

### Ví dụ B: daemon worker không giữ JVM sống

~~~java
public class DaemonExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(3_000);
                System.out.println("daemon task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "best-effort-worker");

        worker.setDaemon(true);
        worker.start();

        System.out.println("main returned");
    }
}
~~~

Khi main() kết thúc và không còn non-daemon thread nào khác, JVM bắt đầu shutdown. Worker có thể chưa kịp thức dậy để in thông báo.

Kết quả quan sát phụ thuộc thời điểm worker được lập lịch và tốc độ kết thúc chương trình. Điều quan trọng là ứng dụng không có bảo đảm worker hoàn tất.

### Muốn main chờ daemon task thì phải chờ tường minh

Nếu một task cần hoàn tất trước khi chương trình thoát, hãy dùng join(), Future.get(), CountDownLatch hoặc cơ chế quản lý task phù hợp.

~~~java
Thread worker = new Thread(() -> generateReport());
worker.setDaemon(true);
worker.start();

worker.join();
System.out.println("report completed");
~~~

Ở đây main vẫn chờ worker. Trong thời gian join, main là non-daemon nên JVM tiếp tục sống. Việc đặt worker thành daemon không làm join() mất tác dụng.

Tuy nhiên, nếu task là công việc bắt buộc, thường nên dùng một cơ chế quản lý vòng đời rõ ràng thay vì chọn daemon rồi phải tự giữ JVM sống.

## 6. Những công việc phù hợp và không phù hợp với daemon

Daemon phù hợp với công việc có thể bỏ dở mà không làm hỏng tính đúng đắn của dữ liệu hoặc giao dịch.

| Loại công việc | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Thu thập metric best-effort | Daemon có kiểm soát | Có thể bỏ qua lần thu thập cuối khi JVM dừng |
| Theo dõi trạng thái nội bộ, không lưu dữ liệu quan trọng | Daemon có thể phù hợp | Không cần giữ tiến trình chỉ vì tác vụ phụ |
| Ghi audit log cần bảo đảm | Non-daemon hoặc executor được quản lý | Phải flush và hoàn tất trước shutdown |
| Commit giao dịch | Non-daemon hoặc quy trình quản lý giao dịch | Không được bỏ dở tùy ý |
| Ghi file kết quả quan trọng | Non-daemon hoặc quản lý lifecycle tường minh | Cần đóng stream và xác nhận hoàn tất |
| Xử lý request đang nhận | Quản lý bằng server/executor lifecycle | Cần drain hoặc từ chối request khi shutdown |
| Cache refresh có thể chạy lại | Daemon có thể phù hợp | Dữ liệu có thể được làm mới ở lần chạy sau |
| Tác vụ định kỳ có trạng thái bắt buộc | Scheduler được quản lý và shutdown có kiểm soát | Cần xử lý lần chạy đang dở và trạng thái lịch |

Không có quy tắc rằng mọi background task đều phải là daemon. Hãy quyết định dựa trên yêu cầu hoàn tất, tính bền vững của dữ liệu và quy trình shutdown của ứng dụng.

### Ví dụ: metric best-effort

~~~java
Thread metricsReporter = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        reportMetrics();

        try {
            Thread.sleep(10_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}, "metrics-reporter");

metricsReporter.setDaemon(true);
metricsReporter.start();
~~~

Nếu JVM kết thúc, việc bỏ qua một lần gửi metric cuối có thể chấp nhận được. Dù vậy, task vẫn nên xử lý interrupt và giới hạn thời gian gọi ra ngoài.

### Ví dụ: ghi dữ liệu quan trọng

Không nên dựa vào daemon thread để ghi dữ liệu cần bảo đảm:

~~~java
Thread writer = new Thread(() -> {
    writeFinalReport();
}, "report-writer");

writer.setDaemon(true);
writer.start();
~~~

Nếu main() kết thúc ngay, JVM có thể shutdown trước khi writeFinalReport() hoàn tất. Hãy dùng executor được quản lý, chờ Future hoặc join(), và đóng resource rõ ràng.

## 7. Shutdown hook là gì?

Shutdown hook là thread được đăng ký để JVM thực thi khi quá trình shutdown bắt đầu. Hook thường được dùng để thực hiện cleanup có giới hạn như:

- Ngừng nhận công việc mới.
- Yêu cầu executor shutdown.
- Flush buffer và đóng resource.
- Ghi trạng thái cuối cùng.
- Giải phóng tài nguyên của ứng dụng.

Đăng ký hook bằng Runtime:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("JVM shutdown started");
    closeApplicationResources();
}, "application-shutdown"));
~~~

Hook không được start trước khi đăng ký. JVM sẽ bắt đầu các shutdown hook khi shutdown sequence khởi động.

### Khi nào shutdown hook được gọi?

Shutdown hook thường được chạy khi:

- Chương trình kết thúc tự nhiên vì tất cả non-daemon thread đã kết thúc.
- Ứng dụng gọi System.exit() hoặc Runtime.exit().
- JVM nhận một số tín hiệu kết thúc mà runtime xử lý thành shutdown theo nền tảng.

Shutdown hook không được bảo đảm chạy trong mọi cách tiến trình bị dừng. Ví dụ:

- Runtime.halt() dừng JVM mà không chạy hook.
- SIGKILL trên hệ điều hành Unix-like không cho tiến trình cơ hội chạy cleanup.
- Máy mất điện, kernel crash hoặc process bị terminate cưỡng bức có thể bỏ qua hook.
- Lỗi nghiêm trọng của tiến trình có thể khiến cleanup không hoàn tất.

Vì vậy, shutdown hook là cơ hội cleanup khi shutdown được JVM quản lý, không phải cơ chế bảo đảm dữ liệu bền vững trước mọi sự cố.

### Thứ tự và tính đồng thời của hook

Các hook được chạy đồng thời và thứ tự khởi chạy không được bảo đảm. Nếu ứng dụng đăng ký nhiều hook, không được giả định hook A sẽ chạy trước hook B.

Nếu cleanup cần trình tự, nên tập trung điều phối trong một hook hoặc gọi một phương thức shutdown duy nhất có thứ tự rõ ràng.

Ví dụ:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    stopAcceptingRequests();
    stopBackgroundSubmitters();
    drainApplicationTasks();
    closeDatabaseResources();
}, "application-shutdown"));
~~~

Các bước trên chỉ là minh họa. Mỗi bước cần timeout và xử lý lỗi phù hợp để một thành phần bị treo không giữ toàn bộ shutdown vô thời hạn.

### Hook không phải nơi làm công việc kéo dài vô hạn

JVM chờ các hook hoàn tất trong shutdown sequence. Một hook bị deadlock hoặc chờ I/O vô thời hạn có thể khiến quá trình shutdown bị treo.

Hook nên:

- Thực hiện công việc ngắn và có giới hạn.
- Có timeout cho thao tác bên ngoài.
- Tránh phụ thuộc vào thứ tự của hook khác.
- Tránh chờ một daemon task mà không có cơ chế bảo đảm task đó còn chạy.
- Không thực hiện khối lượng xử lý mới không cần thiết.
- Có khả năng xử lý việc cleanup đã được gọi trước đó.

Không nên biến shutdown hook thành nơi xử lý toàn bộ nghiệp vụ còn tồn đọng trong hệ thống.

## 8. System.exit(), Runtime.exit() và Runtime.halt()

Các API kết thúc JVM có ngữ nghĩa khác nhau.

### System.exit(status)

~~~java
System.exit(0);
~~~

System.exit() yêu cầu JVM bắt đầu shutdown với mã thoát được cung cấp. Shutdown hooks được chạy theo quy trình của JVM. Các non-daemon thread đang hoạt động không thể ngăn yêu cầu exit này.

System.exit() thường dùng khi ứng dụng cần kết thúc tiến trình một cách có kiểm soát. Tuy nhiên, gọi nó từ thư viện hoặc code xử lý request có thể kết thúc toàn bộ ứng dụng ngoài ý muốn.

### Runtime.exit(status)

Runtime.exit(status) có cùng vai trò khởi tạo shutdown như System.exit(status).

### Runtime.halt(status)

~~~java
Runtime.getRuntime().halt(1);
~~~

halt() dừng JVM ngay lập tức. Nó không chạy shutdown hooks và không thực hiện quy trình cleanup thông thường.

Chỉ dùng halt() trong những tình huống đặc biệt mà việc dừng tức thời được chủ động chấp nhận. Đây không phải cách thay thế shutdown() của executor hoặc cleanup thông thường.

### So sánh

| Cơ chế | Khởi tạo shutdown sequence? | Chạy shutdown hooks? | Cleanup ứng dụng |
|---|---|---|---|
| Tất cả non-daemon thread kết thúc | Có | Có | Có thể chạy qua hooks |
| System.exit() | Có | Có | Có thể chạy qua hooks |
| Runtime.exit() | Có | Có | Có thể chạy qua hooks |
| Runtime.halt() | Không theo quy trình thông thường | Không | Không được bảo đảm |
| SIGKILL hoặc terminate cưỡng bức | JVM không có cơ hội xử lý | Không được bảo đảm | Không được bảo đảm |

Mã thoát 0 thường biểu thị kết thúc thành công theo quy ước ứng dụng; mã khác 0 thường biểu thị lỗi. Ý nghĩa cụ thể của mã thoát do hệ thống triển khai quy định.

## 9. Quản lý ExecutorService để JVM kết thúc đúng lúc

Các thread do executor tạo ra thường là non-daemon nếu dùng ThreadFactory mặc định của Executors. Vì vậy, một thread pool có thể giữ JVM sống ngay cả khi main() đã trả về.

Ví dụ:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> processOrder());

// Nếu không shutdown, worker thread có thể giữ JVM sống.
~~~

Các factory phổ biến như newFixedThreadPool() và newSingleThreadExecutor() sử dụng default thread factory, tạo platform thread non-daemon. Một số pool có worker chờ task trong queue; thread chờ vẫn có thể giữ tiến trình sống.

### Shutdown theo trình tự

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Ý nghĩa:

1. shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy.
2. awaitTermination() chờ executor kết thúc trong khoảng thời gian giới hạn.
3. Nếu quá hạn, shutdownNow() cố gắng interrupt task đang chạy và trả về task chưa bắt đầu.
4. Task phải hợp tác xử lý interrupt thì mới có thể dừng đúng cách.
5. Nếu thread quản lý bị interrupt, khôi phục interrupt status sau khi xử lý cleanup.

Không nên chỉ gọi shutdownNow() rồi giả định mọi task đã dừng. Một task bỏ qua interrupt hoặc mắc trong native call có thể tiếp tục chạy.

### ThreadFactory tùy chỉnh

Có thể tạo daemon worker bằng ThreadFactory:

~~~java
ThreadFactory daemonFactory = task -> {
    Thread thread = new Thread(task, "best-effort-worker");
    thread.setDaemon(true);
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(2, daemonFactory);
~~~

Cách này làm worker daemon và có nghĩa pool không giữ JVM sống khi chỉ còn các worker đó. Nhưng executor vẫn cần được shutdown để giải phóng queue, task, resource và tham chiếu. Không biến daemon thành lý do bỏ qua quản lý lifecycle.

Nếu task cần hoàn tất, hãy giữ executor non-daemon và shutdown/awaitTermination rõ ràng.

### ScheduledExecutorService

ScheduledExecutorService có thể tạo thread chạy tác vụ định kỳ. Nếu dùng thread factory mặc định, các worker thường là non-daemon và có thể giữ JVM sống ngay cả khi task chỉ chờ lần chạy tiếp theo.

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        1,
        TimeUnit.MINUTES);
~~~

Khi ứng dụng shutdown:

~~~java
future.cancel(false);
scheduler.shutdown();
~~~

Nếu cần đợi task đang chạy kết thúc, dùng awaitTermination() với timeout. Hãy xem chính sách xử lý các task delayed hoặc periodic sau shutdown theo cấu hình ScheduledThreadPoolExecutor.

## 10. Virtual thread và daemon status

Virtual thread là thread Java do JVM lập lịch trên carrier platform thread. Từ Java 21, virtual thread là tính năng chính thức.

Virtual thread luôn là daemon thread. Không thể đổi nó thành non-daemon. Vì vậy, virtual thread không tự giữ JVM sống.

### Ví dụ tạo virtual thread

~~~java
Thread task = Thread.ofVirtual().start(() -> {
    performBackgroundRequest();
});
~~~

Nếu main() kết thúc và không còn non-daemon thread nào khác, JVM có thể shutdown trước khi virtual thread hoàn tất. Điều này quan trọng khi tạo virtual thread theo kiểu fire-and-forget.

### Chờ virtual thread hoàn tất

~~~java
Thread task = Thread.ofVirtual().start(() -> {
    generateReport();
});

task.join();
~~~

join() giữ thread gọi chờ kết quả hoàn tất. Nếu thread gọi là main non-daemon, JVM tiếp tục sống trong lúc chờ.

### Virtual-thread-per-task executor

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> fetchData());
    System.out.println(result.get());
}
~~~

Virtual thread không giữ JVM sống theo daemon rule, nhưng ExecutorService được đóng theo try-with-resources sẽ chờ các task đã submit hoàn tất theo hợp đồng close(). Cách này giúp vòng đời task gắn với phạm vi quản lý.

Nếu không dùng try-with-resources, hãy gọi shutdown và chờ executor hoàn tất theo cách tương tự executor thông thường.

### Virtual thread không thay thế giới hạn tài nguyên

Virtual thread giúp giảm chi phí quản lý nhiều tác vụ chờ I/O. Nó không làm cho database, connection pool, file descriptor hoặc dịch vụ bên ngoài có khả năng xử lý vô hạn request.

Vẫn cần giới hạn concurrency downstream bằng semaphore, connection pool, rate limit hoặc admission control.

## 11. Những thread hệ thống và thread nền khác

Một tiến trình HotSpot có thể có nhiều thread nội bộ như compiler thread, GC thread, reference handler, cleaner hoặc service thread. Không nên suy luận daemon status của mọi thread nội bộ chỉ từ tên thread.

Khi quan sát thread dump, phân biệt:

- Thread do ứng dụng tạo.
- Thread do executor hoặc framework tạo.
- Thread nội bộ của JVM.
- Thread native do thư viện tạo qua JNI hoặc cơ chế khác.

Một số worker của ForkJoinPool.commonPool() là daemon thread theo implementation mặc định của Java. Tuy nhiên, không nên dựa vào daemon status của một pool cụ thể để bảo đảm công việc quan trọng được thực hiện. Hãy quản lý kết quả và vòng đời task rõ ràng.

Thread nội bộ có thể có lifecycle riêng do JVM quản lý. Không tự ý can thiệp daemon status hoặc dừng thread nội bộ của runtime.

## 12. Graceful shutdown: quy trình kết thúc ứng dụng có kiểm soát

Một ứng dụng server cần kết thúc theo trình tự để tránh nhận thêm request trong khi resource đang đóng hoặc dữ liệu chưa được ghi xong.

Một quy trình phổ biến:

~~~text
Shutdown requested
        |
        v
Stop accepting new requests
        |
        v
Stop scheduling new background work
        |
        v
Drain in-flight requests and tasks
        |
        v
Shutdown executors
        |
        v
Flush and close resources
        |
        v
Exit JVM
~~~

Các bước cụ thể phụ thuộc ứng dụng, nhưng nên xác định rõ thành phần nào sở hữu từng resource.

### Mẫu quản lý lifecycle

~~~java
public final class Application implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    public void start() {
        // Khởi động server và thành phần nền.
    }

    @Override
    public void close() {
        stopAcceptingRequests();
        executor.shutdown();

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        closeDatabase();
        flushMetrics();
    }
}
~~~

Phương thức close() nên idempotent hoặc có trạng thái để tránh đóng cùng tài nguyên nhiều lần. Trong triển khai thật, mỗi bước cleanup cần xử lý exception để một lỗi không ngăn các resource còn lại được đóng.

### Kết hợp với shutdown hook

~~~java
Application application = new Application();
application.start();

Runtime.getRuntime().addShutdownHook(
        new Thread(application::close, "application-shutdown"));
~~~

Hook là điểm vào để bắt đầu cleanup khi JVM shutdown. Nếu framework hoặc container đã quản lý lifecycle, hãy dùng cơ chế shutdown của framework để tránh đăng ký nhiều nơi cùng đóng một tài nguyên.

Không dựa vào hook để xử lý mọi tình huống terminate cưỡng bức. Dữ liệu quan trọng cần được ghi bền vững trong quá trình xử lý bình thường, không chỉ đợi đến lúc shutdown.

## 13. Các lỗi thường gặp liên quan daemon và thời điểm kết thúc

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Chương trình kết thúc trước khi tác vụ nền hoàn tất | Worker là daemon và main đã kết thúc | Kiểm tra isDaemon(), join() hoặc Future |
| Chương trình không thoát sau khi main kết thúc | Còn non-daemon worker hoặc executor chưa shutdown | Thread dump, thread name, executor lifecycle |
| Tác vụ ghi log cuối bị mất | Ghi log trên daemon thread hoặc không flush khi shutdown | Quản lý logger lifecycle và flush |
| Thread pool giữ JVM sống | Default worker thread là non-daemon | shutdown(), awaitTermination() |
| Scheduled task khiến process còn sống | Scheduler còn hoạt động hoặc periodic task chưa cancel | Cancel future và shutdown scheduler |
| setDaemon() ném IllegalThreadStateException | Gọi sau start() | Đặt daemon status trước start() |
| Shutdown hook không chạy | Runtime.halt(), SIGKILL hoặc process bị dừng cưỡng bức | Kiểm tra cách process bị terminate |
| JVM shutdown bị treo | Hook chờ vô hạn, deadlock hoặc I/O không timeout | Thread dump trong shutdown và timeout cleanup |
| Virtual thread biến mất khi main kết thúc | Virtual thread luôn daemon, không có non-daemon thread giữ JVM sống | join() hoặc đóng executor có chờ task |
| Dữ liệu chưa ghi xong khi process thoát | Không có graceful shutdown hoặc tác vụ không được drain | Quản lý task, flush và close resource |

## 14. Chẩn đoán bằng thread dump và công cụ runtime

### Kiểm tra thread đang giữ JVM sống

Lấy thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Trong output HotSpot, thread header thường hiển thị thông tin như tên, daemon status, priority và native thread ID. Cú pháp cụ thể có thể thay đổi theo phiên bản.

Tập trung tìm:

- Thread ứng dụng còn RUNNABLE.
- Thread non-daemon đang WAITING vô thời hạn.
- Worker của executor đang chờ queue.
- Scheduler đang chờ lần chạy tiếp theo.
- Thread đang giữ monitor hoặc bị BLOCKED.
- Shutdown hook đang chạy hoặc chờ resource.

Một thread WAITING không có nghĩa nó vô hại đối với process lifetime. Nếu đó là non-daemon thread, nó vẫn có thể giữ JVM sống.

### Kiểm tra bằng Java API

Có thể liệt kê thread nhìn thấy từ ứng dụng:

~~~java
Thread.getAllStackTraces().keySet().forEach(thread -> {
    System.out.printf(
            "name=%s daemon=%s state=%s%n",
            thread.getName(),
            thread.isDaemon(),
            thread.getState());
});
~~~

API này hữu ích cho chẩn đoán trong tiến trình, nhưng danh sách không phải lúc nào cũng phản ánh toàn bộ native thread do JVM hoặc thư viện quản lý. Thread dump thường cho bức tranh rộng hơn.

### Dùng Java Flight Recorder

JFR có thể ghi sự kiện thread start/end và các sự kiện runtime liên quan tùy cấu hình.

~~~bash
jcmd <pid> JFR.start name=shutdown-study settings=profile duration=60s filename=shutdown-study.jfr
~~~

Sau đó:

~~~bash
jfr summary shutdown-study.jfr
~~~

JFR giúp quan sát thread lifecycle, thời điểm tạo thread, contention và activity trước shutdown. Để xác định daemon status, đối chiếu với thread dump hoặc log từ Thread.isDaemon().

### Ghi log lifecycle có chủ đích

Khi tạo worker, có thể ghi:

~~~java
System.out.printf(
        "created thread=%s daemon=%s%n",
        worker.getName(),
        worker.isDaemon());
~~~

Khi ứng dụng shutdown, ghi lại:

- Thời điểm nhận shutdown request.
- Số task đang chạy và queue length.
- Executor nào đã shutdown.
- Thời gian chờ drain.
- Resource nào đã flush/close.
- Thread nào còn sống sau timeout.

Log lifecycle giúp phân biệt JVM không thoát vì còn non-daemon thread với ứng dụng bị treo trong shutdown hook.

## 15. Thiết kế và kiểm thử thời điểm kết thúc

Có thể kiểm thử daemon behavior bằng hai tiến trình Java độc lập.

### Kiểm thử daemon thread

Tạo chương trình khởi chạy một daemon worker ngủ vài giây, trong khi main() kết thúc ngay. Quan sát process có thể thoát trước khi worker in thông báo.

### Kiểm thử non-daemon thread

Chạy cùng chương trình nhưng đặt worker non-daemon. Process sẽ tiếp tục tồn tại cho tới khi worker kết thúc, trừ khi có một sự kiện shutdown khác.

### Kiểm thử shutdown hook

Đăng ký hook ghi một dòng log và gọi System.exit() hoặc để main kết thúc tự nhiên. Xác nhận hook chạy trong shutdown sequence.

Sau đó thử Runtime.halt() trong một chương trình thử nghiệm riêng để thấy hook không được gọi. Không dùng halt() trong ứng dụng đang phục vụ người dùng.

### Kiểm thử executor

Tạo fixed thread pool, submit task và để main kết thúc mà không shutdown. Quan sát worker non-daemon có thể giữ process sống. Chạy lại với shutdown/awaitTermination để xác nhận process kết thúc có kiểm soát.

Các thử nghiệm nên chạy trong process riêng để tránh một non-daemon worker bị treo làm giữ phiên chạy kiểm thử.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Daemon thread là thread có priority thấp. | Daemon status và thread priority là hai thuộc tính khác nhau. |
| main() kết thúc thì JVM luôn thoát. | JVM tiếp tục khi còn non-daemon thread, trừ khi shutdown được yêu cầu theo cách khác. |
| Daemon thread bị dừng ngay lập tức khi main() trả về. | JVM bắt đầu shutdown khi không còn non-daemon thread; daemon không được bảo đảm hoàn tất trong quá trình đó. |
| Mọi background task nên là daemon. | Task cần hoàn tất phải được quản lý bằng lifecycle, chờ kết quả và cleanup rõ ràng. |
| setDaemon() có thể gọi bất kỳ lúc nào. | Phải gọi trước start(). |
| Thread con luôn là non-daemon. | Thread mới mặc định kế thừa daemon status của thread tạo ra nó. |
| Shutdown hook luôn được gọi khi process dừng. | halt(), SIGKILL và terminate cưỡng bức có thể bỏ qua hook. |
| Shutdown hook chạy theo thứ tự đăng ký. | Các hook chạy đồng thời; thứ tự không được bảo đảm. |
| shutdownNow() bảo đảm mọi task lập tức dừng. | Nó chỉ cố gắng interrupt task đang chạy và trả về task chưa bắt đầu. |
| Virtual thread giữ JVM sống như platform thread. | Virtual thread luôn là daemon thread. |
| Executor không shutdown vẫn tự biến mất khi main kết thúc. | Worker non-daemon có thể giữ JVM sống. |
| Daemon thread không cần quản lý resource. | Resource vẫn cần được quản lý; chỉ là JVM không chờ daemon hoàn tất. |

## 17. Bài tập tự kiểm tra

### Bài 1: Dự đoán thời điểm JVM kết thúc

Một chương trình main() tạo một worker ngủ 10 giây, gọi start() rồi trả về. Worker không được đặt daemon status.

**Câu hỏi:** JVM có thể thoát ngay sau main() không? Vì sao?

**Gợi ý:** Thread mới kế thừa daemon status từ main thread.

### Bài 2: Chuyển worker thành daemon

Giữ nguyên ví dụ trên nhưng gọi setDaemon(true) trước start().

**Câu hỏi:** Dòng log sau 10 giây có được bảo đảm xuất hiện không? Điều gì xảy ra nếu main() kết thúc và không còn non-daemon thread?

**Gợi ý:** Daemon không giữ JVM sống và không có bảo đảm hoàn tất công việc.

### Bài 3: Thay đổi daemon status quá muộn

Một thread đã start rồi mới được gọi setDaemon(true).

**Câu hỏi:** Exception nào có thể xảy ra? Vì sao Java giới hạn thời điểm thay đổi?

**Gợi ý:** Daemon status tham gia chính sách liveness của tiến trình và phải được quyết định trước khi thread chạy.

### Bài 4: Executor giữ JVM sống

Một ứng dụng dùng Executors.newFixedThreadPool(4), submit một task rồi main() kết thúc nhưng process vẫn còn.

**Câu hỏi:** Vì sao? Hãy viết trình tự shutdown, awaitTermination và shutdownNow khi quá hạn.

**Gợi ý:** Default thread factory tạo worker platform thread non-daemon.

### Bài 5: Shutdown hook và halt

Ứng dụng đăng ký shutdown hook để flush log. Sau đó ứng dụng kết thúc bằng System.exit() trong một trường hợp và Runtime.halt() trong trường hợp khác.

**Câu hỏi:** Trường hợp nào chạy hook? Vì sao không nên dựa vào hook để bảo đảm mọi dữ liệu đều được lưu?

**Gợi ý:** halt() bỏ qua shutdown sequence; process có thể bị terminate cưỡng bức.

### Bài 6: Virtual thread và process lifetime

Main tạo một virtual thread để ghi báo cáo nhưng không join hoặc chờ executor hoàn tất.

**Câu hỏi:** Vì sao báo cáo có thể chưa hoàn tất khi JVM thoát? Hãy sửa bằng join() hoặc virtual-thread-per-task executor có lifecycle rõ ràng.

**Gợi ý:** Virtual thread luôn là daemon.

### Bài 7: Chẩn đoán process không thoát

Ứng dụng đã log main finished nhưng process không kết thúc.

**Câu hỏi:** Bạn sẽ dùng jcmd Thread.print, isDaemon() và JFR như thế nào để tìm non-daemon thread còn sống? Phân biệt worker đang chờ queue với deadlock.

**Gợi ý:** WAITING không có nghĩa thread không giữ JVM sống.

## 18. Ghi nhớ khi thiết kế daemon thread

Khi quyết định một thread có nên là daemon hay không, hãy trả lời bốn câu hỏi:

1. **Công việc có bắt buộc hoàn tất không?** Nếu có, cần quản lý task và chờ hoàn tất tường minh.
2. **Ai sở hữu vòng đời thread?** Xác định thành phần chịu trách nhiệm start, interrupt, shutdown và cleanup.
3. **Điều gì xảy ra khi JVM shutdown?** Kiểm tra non-daemon thread, shutdown hook, executor và virtual thread.
4. **Có cách kiểm chứng không?** Dùng thread dump, Thread.isDaemon(), JFR và thử nghiệm process riêng.

Daemon thread giúp JVM không bị giữ sống chỉ vì một công việc nền best-effort. Non-daemon thread giúp tiến trình tiếp tục cho tới khi công việc được quản lý kết thúc. Shutdown hook cung cấp cơ hội cleanup trong shutdown sequence do JVM quản lý, nhưng không thay thế việc ghi dữ liệu bền vững và quản lý lifecycle bình thường. Hãy chọn daemon status theo yêu cầu hoàn tất của công việc và xác nhận hành vi bằng thread dump cùng thử nghiệm runtime.

