# Nhận diện tiến trình không thoát do luồng hoặc tác vụ còn tồn tại

## 1. Vì sao chương trình đã chạy xong mà tiến trình Java vẫn còn?

Một ứng dụng Java có thể in xong kết quả, trả về khỏi phương thức `main` nhưng tiến trình vẫn tiếp tục tồn tại. Nguyên nhân phổ biến là JVM còn ít nhất một **luồng không daemon** đang sống. Luồng đó có thể đang thực thi, chờ dữ liệu, bị khóa, ngủ, hoặc nằm trong một worker thread của executor đang đợi tác vụ mới.

Điểm quan trọng là JVM không kết thúc chỉ vì luồng `main` đã hoàn tất. JVM bắt đầu quá trình shutdown tự nhiên khi không còn luồng không daemon nào đang sống. Luồng daemon không giữ JVM hoạt động; chúng có thể bị dừng khi JVM kết thúc.

Ví dụ đơn giản:

```java
public class ProcessDoesNotExit {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }, "background-worker");

        worker.start();
        System.out.println("main finished");
    }
}
```

Sau khi in `main finished`, luồng `background-worker` vẫn chạy và là luồng không daemon theo mặc định. Vì vậy JVM tiếp tục tồn tại. Nếu luồng được thiết kế để chạy mãi, tiến trình cũng sẽ tiếp tục chạy cho đến khi luồng được dừng hoặc một cơ chế shutdown khác được kích hoạt.

## 2. Quy tắc kết thúc của JVM

### 2.1. Luồng không daemon và luồng daemon

Java phân loại luồng thành hai nhóm:

- **Non-daemon thread (luồng không daemon):** luồng giữ JVM tiếp tục hoạt động. JVM không bắt đầu shutdown tự nhiên khi vẫn còn ít nhất một luồng không daemon đang sống.
- **Daemon thread (luồng daemon):** luồng nền không giữ JVM tiếp tục hoạt động. Khi không còn luồng không daemon, JVM có thể đi vào shutdown dù daemon thread vẫn đang làm việc.

Luồng `main` thường là non-daemon. Một luồng mới kế thừa trạng thái daemon từ luồng tạo ra nó. Vì vậy, luồng được tạo từ `main` thường là non-daemon; luồng được tạo từ một daemon thread thường cũng là daemon, trừ khi ứng dụng thay đổi trạng thái trước khi gọi `start()`.

Có thể kiểm tra và cấu hình bằng API `Thread`:

```java
Thread worker = new Thread(() -> doBackgroundWork(), "metrics-worker");

worker.setDaemon(true); // Phải gọi trước start().
worker.start();

System.out.println("daemon=" + worker.isDaemon());
```

`setDaemon()` phải được gọi trước khi luồng bắt đầu. Gọi sau `start()` sẽ ném `IllegalThreadStateException`. Luồng daemon vẫn được lập lịch và thực thi bình thường khi JVM đang chạy; khác biệt là nó không ngăn JVM kết thúc.

**Không dùng daemon thread cho công việc bắt buộc phải hoàn tất**, chẳng hạn ghi dữ liệu quan trọng, xác nhận giao dịch hoặc flush nội dung cần lưu. Khi JVM shutdown, ứng dụng không được bảo đảm daemon thread có đủ thời gian hoàn thành hoặc giải phóng tài nguyên theo ý muốn.

### 2.2. Điều gì xảy ra khi luồng `main` kết thúc?

```mermaid
flowchart TD
    A[main bat dau] --> B[Tao va chay cac luong]
    B --> C[main ket thuc]
    C --> D{Con luong non-daemon song?}
    D -->|Co| E[JVM tiep tuc hoat dong]
    E --> F[Cho cac luong non-daemon ket thuc]
    F --> D
    D -->|Khong| G[Khoi dong qua trinh shutdown]
    G --> H[Chay shutdown hooks]
    H --> I[Hoan tat shutdown va ket thuc process]
```

JVM bắt đầu shutdown tự nhiên khi các luồng không daemon đã kết thúc. Trước khi tiến trình kết thúc bình thường, JVM chạy các **shutdown hook** đã đăng ký. Những hook này thường dùng để đóng kết nối, dừng server, flush log hoặc giải phóng tài nguyên.

Shutdown hook không phải một luồng nền để giữ ứng dụng chạy mãi. Hook được chạy sau khi quá trình shutdown đã bắt đầu. JVM chờ các hook kết thúc trong shutdown bình thường; thứ tự chạy giữa nhiều hook không được bảo đảm. Vì vậy, không nên để các hook phụ thuộc vào thứ tự ngầm định hoặc chờ vô hạn một tài nguyên mà hook khác mới giải phóng.

`System.exit(status)` chủ động yêu cầu JVM bắt đầu shutdown và chạy shutdown hook. Đây không phải cách thay thế cho việc quản lý vòng đời executor, server hay kết nối trong thư viện dùng chung. `Runtime.halt(status)` dừng JVM ngay mà không chạy shutdown hook; đây là cơ chế cưỡng bức, không phù hợp với quy trình đóng ứng dụng thông thường.

## 3. Những nguồn thường giữ tiến trình sống

### 3.1. ExecutorService chưa được shutdown

Đây là nguyên nhân rất thường gặp:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorLeak {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        pool.submit(() -> System.out.println("task completed"));
        System.out.println("main finished");
        // Thiếu pool.shutdown(): các worker có thể tiếp tục chờ tác vụ.
    }
}
```

`Executors.newFixedThreadPool()` sử dụng worker thread không daemon theo mặc định. Sau khi tác vụ ngắn hoàn tất, worker không nhất thiết kết thúc; nó có thể nằm chờ trong hàng đợi để nhận tác vụ tiếp theo. Nếu ứng dụng không gọi `shutdown()` hoặc một cơ chế đóng tương đương, các worker này tiếp tục giữ JVM sống.

Các executor thường gặp cần được quản lý vòng đời:

| Thành phần | Vì sao có thể giữ tiến trình sống? | Hành động cần xem xét |
|---|---|---|
| `newFixedThreadPool()` | Worker không daemon chờ tác vụ mới; pool được giữ mở | Gọi `shutdown()` khi không còn nhận việc |
| `newSingleThreadExecutor()` | Một worker sống để xử lý hàng đợi | Đóng executor khi thành phần sở hữu kết thúc |
| `newCachedThreadPool()` | Worker nhàn rỗi có thể tồn tại trong khoảng keep-alive trước khi timeout | Shutdown rõ ràng; không dựa vào timeout để quản lý vòng đời |
| `newScheduledThreadPool()` | Worker chờ lịch chạy tiếp theo hoặc tác vụ định kỳ | Hủy lịch phù hợp và shutdown scheduler |
| `ThreadPoolExecutor` tự cấu hình | ThreadFactory có thể tạo worker non-daemon và pool vẫn mở | Kiểm tra ThreadFactory, timeout và trạng thái executor |

Một pool đang rảnh không có nghĩa là pool đã đóng. Trạng thái chờ của worker thường là hoạt động bình thường; điều cần xác định là ai sở hữu pool và khi nào thành phần đó phải kết thúc.

### 3.2. Tác vụ định kỳ và timer

Một tác vụ được lên lịch lặp lại có thể tiếp tục chạy sau khi phần việc chính đã xong:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleAtFixedRate(
        () -> refreshCache(),
        0,
        30,
        TimeUnit.SECONDS
);
```

Scheduler cần được shutdown khi ứng dụng hoặc thành phần sở hữu nó dừng. Nếu không, worker thread có thể tiếp tục chờ lần chạy kế tiếp.

`java.util.Timer` cũng tạo một luồng nền. `new Timer()` tạo luồng không daemon; timer có thể tiếp tục chờ lịch mới ngay cả khi hàng đợi hiện tại tạm trống. Gọi `cancel()` để kết thúc Timer và loại bỏ các tác vụ chưa chạy. Constructor `new Timer(true)` tạo daemon thread, nhưng dùng daemon không thay thế việc hủy lịch và đóng tài nguyên đúng cách.

### 3.3. Server, client và thư viện nền

Một số thành phần có chủ đích giữ tiến trình sống để tiếp tục phục vụ:

- HTTP server, socket listener hoặc message consumer vẫn đang nhận kết nối.
- Client có background thread cho heartbeat, reconnect hoặc xử lý callback.
- Driver, thư viện logging bất đồng bộ hoặc telemetry agent có worker riêng.
- GUI event dispatch thread của ứng dụng desktop vẫn còn hoạt động.
- Framework hoặc container có scheduler, pool hoặc thread quản lý vòng đời.

Trong các trường hợp này, tiến trình chưa thoát có thể là hành vi đúng. Cần kiểm tra thành phần nào được thiết kế để giữ ứng dụng hoạt động và gọi đúng API stop/close của thành phần đó.

### 3.4. Tác vụ đang chạy hoặc bị kẹt

Một luồng không daemon cũng giữ JVM sống nếu nó:

- Chạy vòng lặp không có điều kiện dừng.
- Chờ vô hạn trên `wait()`, `join()`, `CountDownLatch.await()` hoặc semaphore.
- Bị deadlock khi chờ khóa.
- Chờ I/O hoặc một phản hồi mạng không có timeout.
- Đang thực thi mã native hoặc thư viện bên ngoài chưa trả quyền điều khiển.
- Bỏ qua interrupt nên không phản hồi yêu cầu dừng.

Phải phân biệt **worker còn sống vì pool chưa đóng** với **tác vụ thực sự không kết thúc**. Hai trường hợp có thể trông giống nhau ở mức tiến trình, nhưng cách khắc phục khác nhau.

## 4. Cách đóng ExecutorService đúng cách

`shutdown()` và `shutdownNow()` có ý nghĩa khác nhau:

- `shutdown()` ngừng nhận tác vụ mới và cho các tác vụ đã gửi tiếp tục hoàn thành.
- `shutdownNow()` yêu cầu dừng ngay bằng cách gửi interrupt đến các worker đang chạy và trả về những tác vụ đang chờ chưa bắt đầu. Đây là yêu cầu best-effort, không phải lệnh cưỡng bức giết luồng.
- `awaitTermination()` chờ executor kết thúc trong thời gian giới hạn và trả về `true` nếu đã kết thúc.

Ví dụ đóng pool theo cách có thời hạn:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycle {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            pool.submit(() -> processBatch());
            pool.submit(() -> refreshMetrics());
        } finally {
            pool.shutdown();
            try {
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                    if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor did not terminate");
                    }
                }
            } catch (InterruptedException e) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Trong ví dụ, ứng dụng ngừng nhận công việc mới, chờ tối đa 10 giây cho tác vụ đang chạy, sau đó yêu cầu interrupt và chờ thêm. Nếu tác vụ không phản hồi interrupt, executor vẫn có thể chưa kết thúc; ứng dụng cần ghi nhận và điều tra thay vì giả định `shutdownNow()` đã dừng được mọi luồng.

### 4.1. Tác vụ phải hợp tác khi bị interrupt

`shutdownNow()` thường dùng interrupt để báo cho tác vụ biết nó nên dừng. Tác vụ cần:

- Dùng các API interruptible như `sleep`, `wait`, `join` hoặc thao tác blocking hỗ trợ interrupt.
- Kiểm tra `Thread.currentThread().isInterrupted()` trong vòng lặp dài.
- Khi bắt `InterruptedException`, dừng công việc hoặc khôi phục trạng thái interrupt nếu không thể xử lý ngay.
- Đóng socket, file và tài nguyên trong `finally` hoặc `try-with-resources`.

Ví dụ:

```java
public class InterruptibleWorker {
    static void doOneUnitOfWork() throws InterruptedException {
        Thread.sleep(100); // Minh họa một bước công việc có thể bị interrupt.
    }

    static void releaseResources() {
        // Đóng tài nguyên thuộc quyền sở hữu của worker.
    }

    public static void main(String[] args) {
        Runnable worker = () -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneUnitOfWork();
                }
            } catch (InterruptedException e) {
                // Đang ở điểm chờ interruptible: ghi nhận yêu cầu dừng.
                Thread.currentThread().interrupt();
            } finally {
                releaseResources();
            }
        };

        Thread thread = new Thread(worker, "interruptible-worker");
        thread.start();
    }
}
```

Trong ví dụ, `doOneUnitOfWork()` dùng `Thread.sleep()` để minh họa một thao tác có thể bị interrupt. Với API không ném `InterruptedException`, hãy kiểm tra `isInterrupted()` hoặc dùng cơ chế hủy riêng của API đó. Không nên bắt rồi bỏ qua interrupt một cách im lặng vì điều đó có thể khiến worker tiếp tục sống ngoài dự kiến.

### 4.2. Ai chịu trách nhiệm shutdown?

Thành phần tạo executor thường là chủ sở hữu vòng đời và phải đóng nó. Nếu một thư viện nhận executor từ bên ngoài, thư viện đó thường không nên tự ý shutdown executor vì executor có thể được chia sẻ với thành phần khác. Hãy xác định rõ:

- Ai tạo executor hoặc scheduler?
- Ai được quyền gửi tác vụ?
- Thành phần nào chịu trách nhiệm đóng?
- Khi ứng dụng shutdown, các tác vụ đang chạy được hoàn tất, hủy hay bỏ qua?

Thiết kế quyền sở hữu rõ ràng giúp tránh cả lỗi tiến trình không thoát lẫn lỗi đóng pool quá sớm khiến thành phần khác không thể gửi việc.

## 5. Daemon thread: dùng đúng mục đích

Daemon thread phù hợp với công việc nền có thể bỏ qua khi JVM kết thúc, chẳng hạn một số hoạt động giám sát hoặc cập nhật cache có thể tái tạo. Nó không phù hợp với công việc phải hoàn tất để bảo toàn dữ liệu.

Ví dụ tạo daemon thread:

```java
Thread monitor = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        collectMetrics();
        try {
            Thread.sleep(5_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}, "metrics-monitor");

monitor.setDaemon(true);
monitor.start();
```

Nếu `main` và mọi non-daemon thread khác kết thúc, JVM có thể kết thúc dù `metrics-monitor` vẫn đang ngủ hoặc đang thu thập dữ liệu. Vì vậy, hãy bảo đảm mất một lần cập nhật nền không làm hỏng trạng thái nghiệp vụ.

Thread factory cũng có thể quyết định daemon status. Khi đọc code, không chỉ tìm `new Thread`; hãy kiểm tra `ThreadFactory`, thư viện tạo executor và trạng thái `isDaemon()` của worker thực tế.

## 6. Virtual thread và tác động đến vòng đời tiến trình

Từ Java 21, virtual thread là luồng nhẹ được runtime Java lập lịch trên các platform thread. Một điểm quan trọng: **virtual thread luôn là daemon thread**. Chúng không giữ JVM tiếp tục hoạt động sau khi mọi non-daemon thread kết thúc.

Điều này có thể tạo ra một lỗi tinh vi: chương trình khởi chạy một virtual thread để xử lý việc quan trọng rồi để `main` kết thúc ngay. Nếu không còn non-daemon thread nào, JVM có thể shutdown trước khi virtual thread hoàn thành.

Ví dụ cần chờ kết quả:

```java
public class VirtualThreadLifecycle {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.startVirtualThread(() -> {
            saveImportantResult();
        });

        task.join(); // main chờ virtual thread hoàn thành.
    }
}
```

`join()` giữ luồng `main` chờ đến khi tác vụ kết thúc. Trong ứng dụng có nhiều tác vụ, hãy quản lý chúng qua `Future`, `ExecutorService` hoặc cơ chế phối hợp phù hợp và chờ kết quả trước khi rời khỏi phạm vi sở hữu. Không nên dựa vào việc virtual thread tự giữ JVM sống.

## 7. Đọc thread dump để tìm luồng giữ JVM sống

Khi tiến trình không thoát, thread dump cho biết các luồng Java đang tồn tại, trạng thái và stack trace của chúng tại thời điểm lấy mẫu.

Với JDK hỗ trợ `jcmd`:

```bash
jcmd -l
jcmd 24680 Thread.print -l
```

Thay `24680` bằng PID thực tế. Có thể dùng `jstack -l 24680` nếu công cụ đó có trong JDK đang cài và phù hợp với tiến trình.

Trong thread dump HotSpot, một thread thường có tên, trạng thái, thông tin ID và stack trace. Luồng daemon thường được đánh dấu `daemon`; định dạng chính xác phụ thuộc phiên bản và implementation. Để xác nhận trong code, có thể liệt kê các luồng Java:

```java
public static void printLiveThreads() {
    for (Thread thread : Thread.getAllStackTraces().keySet()) {
        System.out.printf(
                "name=%s daemon=%s state=%s%n",
                thread.getName(),
                thread.isDaemon(),
                thread.getState()
        );
    }
}
```

Đây là ảnh chụp tại một thời điểm. Luồng có thể kết thúc hoặc thay đổi trạng thái ngay sau khi lấy danh sách.

### 7.1. Những dấu hiệu thường gặp trong stack trace

| Dấu hiệu trong thread dump | Có thể đang xảy ra | Điều cần xác minh |
|---|---|---|
| `ThreadPoolExecutor.getTask()` hoặc `LinkedBlockingQueue.take()` | Worker nhàn rỗi chờ tác vụ mới | Executor có còn mở và ai phải shutdown nó? |
| `ScheduledThreadPoolExecutor$DelayedWorkQueue.take()` | Scheduler đang chờ lần chạy tiếp theo | Có lịch định kỳ nào còn hoạt động? |
| `LockSupport.park()` | Luồng đang park, thường để chờ tín hiệu hoặc công việc | Stack frame phía trên cho biết pool, lock hay cơ chế nào đang chờ |
| `Object.wait()` hoặc `CountDownLatch.await()` | Luồng chờ điều kiện hoặc tín hiệu | Điều kiện có được phát ra không? Có timeout hoặc đường dừng không? |
| `Thread.sleep()` | Luồng đang ngủ | Đây có phải vòng lặp vô hạn hoặc lịch chạy nền có chủ đích? |
| `SocketInputStream.read()` hoặc API I/O tương tự | Luồng đang chờ dữ liệu | Có timeout, đóng socket và hủy request đúng cách không? |
| Stack trace lặp lại tại cùng vị trí qua nhiều lần dump | Luồng có thể bị kẹt hoặc chờ lâu | Kiểm tra deadlock, khóa, I/O, interrupt và tiến triển của tác vụ |

Một thread ở trạng thái `WAITING` hoặc `TIMED_WAITING` không tự động là lỗi. Worker pool nhàn rỗi thường chờ trên hàng đợi; nếu pool còn mở và worker là non-daemon, chính trạng thái chờ đó vẫn có thể giữ tiến trình sống.

### 7.2. Lấy nhiều thread dump để so sánh

Một dump đơn lẻ cho biết luồng đang ở đâu tại một thời điểm, nhưng chưa luôn cho biết nó có tiến triển hay không. Khi nghi ngờ tác vụ bị treo, hãy lấy một vài thread dump cách nhau một khoảng ngắn rồi so sánh:

1. Thread nào vẫn còn xuất hiện?
2. Stack trace có thay đổi hay luôn dừng ở cùng một lời gọi?
3. Thread đang chờ queue bình thường hay chờ một điều kiện không bao giờ được đáp ứng?
4. Có chuỗi khóa tạo thành deadlock không?
5. Thread có phải worker của executor, scheduler, timer hoặc thư viện nền không?

Nếu dump báo deadlock, lần theo các khóa và thread sở hữu khóa. Nếu không có deadlock nhưng worker cứ chờ queue, kiểm tra vòng đời executor. Nếu luồng mắc ở I/O, kiểm tra timeout và cơ chế đóng kết nối.

## 8. Kết hợp JFR và log vòng đời

Java Flight Recorder (JFR) có thể bổ sung thông tin theo thời gian như thread start/end, CPU sample, park, monitor contention và một số sự kiện runtime. JFR đặc biệt hữu ích khi cần biết một worker được tạo từ đâu, hoạt động trong bao lâu hoặc thường xuyên chờ ở cơ chế nào. Các sự kiện và mức chi tiết phụ thuộc phiên bản JDK, cấu hình recording và implementation.

Trên HotSpot hỗ trợ JFR, có thể bắt đầu một recording ngắn bằng `jcmd`:

```bash
jcmd 24680 JFR.start name=process-exit-check settings=profile duration=60s filename=process-exit-check.jfr
```

Thay PID và đường dẫn file theo môi trường thực tế. Mở file `.jfr` bằng Java Mission Control hoặc công cụ tương thích để xem sự kiện thread. JFR không thay thế thread dump: dump cho ảnh chụp stack hiện tại, còn recording giúp xem diễn biến trong một khoảng thời gian.

Ứng dụng cũng có thể ghi log tại điểm tạo và đóng các thành phần có vòng đời dài:

- Tên executor/scheduler và nơi tạo.
- ThreadFactory và tên worker.
- Thời điểm gọi `shutdown()` hoặc `shutdownNow()`.
- Số tác vụ đang chạy, số tác vụ trong queue và kết quả `awaitTermination()`.
- Thời điểm server/client bắt đầu và kết thúc.

Không ghi dữ liệu nhạy cảm của tác vụ hoặc thông tin xác thực vào log chẩn đoán. Mục tiêu là nhận diện chủ sở hữu và trạng thái vòng đời của luồng.

## 9. Shutdown hook và đóng ứng dụng có trật tự

Ứng dụng server thường có nhiều thành phần cần đóng theo thứ tự: ngừng nhận request mới, chờ request đang xử lý, dừng scheduler, shutdown executor, đóng client/database connection pool và cuối cùng flush log.

Ví dụ đăng ký hook ở mức ứng dụng:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("Stopping application...");
    httpServer.stop(5);
    workerPool.shutdown();
    closeDatabasePool();
}, "application-shutdown"));
```

Đây là minh họa về vị trí tích hợp; các lời gọi `stop`, `shutdown` và `close` cần được triển khai theo API thực tế của server và pool. Hook nên có thời hạn chờ, xử lý lỗi khi đóng từng thành phần và tránh phụ thuộc vào thứ tự của hook khác.

Một thiết kế tốt thường có phương thức `close()` hoặc `stop()` rõ ràng cho thành phần sở hữu luồng. Shutdown hook ở cấp ứng dụng chỉ gọi các phương thức vòng đời đó như lớp bảo vệ cuối cùng. Không nên dùng hook làm nơi duy nhất để quản lý trạng thái bình thường của ứng dụng.

## 10. Quy trình điều tra tiến trình không thoát

Khi tiến trình Java vẫn tồn tại sau khi công việc chính đã hoàn thành, thực hiện theo thứ tự:

1. **Xác nhận PID và thời điểm:** chắc chắn tiến trình còn sống là tiến trình ứng dụng cần điều tra, không phải một tiến trình Java khác.
2. **Lấy thread dump:** dùng `jcmd PID Thread.print -l` hoặc `jstack -l PID`.
3. **Tìm non-daemon thread:** nhận diện các thread được đánh dấu daemon và các thread người dùng còn sống; xác nhận bằng `Thread.isDaemon()` khi có thể.
4. **Nhóm theo tên và stack:** tìm worker pool, scheduler, timer, server listener, logging, telemetry hoặc tác vụ ứng dụng.
5. **Xác định trạng thái:** phân biệt RUNNABLE, BLOCKED, WAITING, TIMED_WAITING và luồng đang ở native/I/O.
6. **Tìm chủ sở hữu:** truy ngược thành phần tạo thread hoặc executor; tìm API `shutdown`, `cancel`, `stop` hoặc `close` tương ứng.
7. **Kiểm tra tiến triển:** lấy thêm dump hoặc dùng JFR để xác định tác vụ đang tiến triển, chờ hợp lệ hay bị kẹt.
8. **Sửa vòng đời:** dừng nhận việc mới, hoàn tất hoặc hủy tác vụ theo chính sách, shutdown executor và chờ kết thúc trong thời hạn rõ ràng.
9. **Xác nhận:** chạy lại tình huống, kiểm tra thread dump sau shutdown và bảo đảm tiến trình kết thúc đúng lúc.

Không nên chỉ đổi tất cả worker thành daemon để làm tiến trình thoát. Cách đó có thể che dấu lỗi sở hữu tài nguyên và làm mất công việc đang chạy khi JVM kết thúc.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `main` kết thúc thì JVM phải thoát | JVM vẫn tiếp tục khi còn non-daemon thread |
| Thread ở `WAITING` chắc chắn bị treo | Worker nhàn rỗi có thể chờ queue hợp lệ; cần xem stack và chủ sở hữu |
| Tác vụ trong executor đã xong thì executor tự đóng | Worker có thể tiếp tục chờ tác vụ mới cho đến khi executor được shutdown hoặc worker timeout theo cấu hình |
| `shutdownNow()` giết mọi worker ngay lập tức | Nó gửi interrupt và yêu cầu dừng; tác vụ phải hợp tác, một số thao tác có thể không phản hồi |
| Đặt daemon cho mọi thread là cách sửa đúng | Daemon không giữ JVM sống nhưng có thể làm công việc quan trọng bị dừng giữa chừng |
| Shutdown hook giữ ứng dụng chạy | Hook chỉ chạy khi shutdown đã bắt đầu; hook cần hoàn tất đóng tài nguyên |
| Virtual thread giữ JVM sống giống platform thread | Virtual thread luôn là daemon; phải chờ hoặc quản lý tác vụ rõ ràng |
| `System.exit()` thay thế shutdown executor | Exit bắt đầu shutdown toàn JVM; vẫn cần thiết kế vòng đời và đóng tài nguyên có trật tự |

## 12. Tự kiểm tra kiến thức

1. Vì sao JVM không kết thúc ngay khi phương thức `main` trả về?
2. Luồng daemon khác non-daemon ở điểm nào? Một thread mới kế thừa daemon status ra sao?
3. Vì sao một fixed thread pool có thể giữ JVM sống ngay cả khi không còn tác vụ đang chạy?
4. Phân biệt `shutdown()`, `shutdownNow()` và `awaitTermination()`.
5. Tại sao interrupt là cơ chế yêu cầu hợp tác thay vì lệnh buộc dừng một luồng?
6. Một `ScheduledExecutorService` hoặc `Timer` có thể giữ tiến trình sống như thế nào?
7. Virtual thread có ảnh hưởng gì đến quy tắc kết thúc JVM từ Java 21?
8. Khi thread dump cho thấy worker ở `LinkedBlockingQueue.take()`, cần kiểm tra điều gì?
9. Vì sao cần lấy nhiều thread dump khi nghi ngờ một tác vụ bị treo?
10. Shutdown hook nên đảm nhiệm công việc gì và có giới hạn nào?

## 13. Ghi nhớ

JVM kết thúc tự nhiên khi không còn luồng không daemon đang sống. Vì vậy, tiến trình còn tồn tại sau khi `main` kết thúc thường do executor chưa shutdown, tác vụ định kỳ, timer, server/client thread hoặc một tác vụ đang chờ hay bị kẹt. Hãy dùng thread dump để xác định thread và stack, dùng JFR khi cần xem diễn biến theo thời gian, rồi lần về thành phần sở hữu để đóng nó đúng cách. Daemon thread và virtual thread không giữ JVM sống, nhưng không nên dùng chúng để che đi một vòng đời tài nguyên chưa được quản lý.
