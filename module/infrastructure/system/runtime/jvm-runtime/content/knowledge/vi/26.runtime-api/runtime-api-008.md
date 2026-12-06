# Shutdown hook và phối hợp với cơ chế đóng tài nguyên

Khi một JVM process kết thúc, ứng dụng thường cần đóng server socket, flush dữ liệu, dừng worker, đóng thread pool, giải phóng native handle và hoàn tất các thao tác đang chạy. Nếu chỉ dựa vào việc process biến mất, tài nguyên bên ngoài như file, database transaction, message lease hoặc remote session có thể không được đóng theo đúng giao thức.

Java cung cấp shutdown hook để chạy một đoạn cleanup khi JVM đi vào quá trình shutdown bình thường. Tuy nhiên, hook không phải cơ chế đảm bảo cleanup trong mọi tình huống. Hook có thể không chạy khi process bị kill cưỡng bức, JVM gặp crash nghiêm trọng hoặc máy bị tắt đột ngột. Các hook cũng được khởi chạy đồng thời và không có thứ tự xác định giữa chúng. Vì vậy, ứng dụng cần thiết kế lifecycle rõ ràng: đóng tài nguyên theo thứ tự phụ thuộc, thực hiện cleanup bình thường bằng AutoCloseable/try-with-resources, và dùng shutdown hook như lớp bảo vệ cuối ở cấp process.

Bài học thuộc chương API runtime của module RUNTIME_JVM_RUNTIME. Nội dung giải thích vòng đời shutdown của JVM, Runtime.addShutdownHook/removeShutdownHook, cách phối hợp resource ownership, thứ tự đóng, graceful shutdown của executor, giới hạn thời gian, xử lý lỗi và cách kiểm thử hook trong process riêng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích khi nào JVM bắt đầu shutdown và khi nào shutdown hook được chạy.
- Đăng ký và gỡ shutdown hook đúng cách.
- Hiểu rằng nhiều hook chạy đồng thời và không có thứ tự xác định.
- Phân biệt shutdown hook với finally, try-with-resources và lifecycle callback.
- Thiết kế cleanup idempotent, có timeout và có thứ tự phụ thuộc rõ ràng.
- Dừng ExecutorService theo quy trình graceful shutdown rồi force shutdown có giới hạn.
- Phối hợp đóng server, worker, queue, database và native resources.
- Nhận diện các trường hợp hook không chạy hoặc không hoàn tất.
- Tránh deadlock, gọi System.exit trong hook và chờ vô hạn.
- Kiểm thử shutdown bằng child JVM, exit code, log và process timeout.

## 1. Shutdown của JVM là gì?

Shutdown là quá trình JVM kết thúc process sau khi bắt đầu đóng runtime. Trong quá trình này, JVM có thể chạy shutdown hooks đã đăng ký, chờ các hook hoàn tất rồi thực hiện các bước kết thúc runtime.

Các nguyên nhân phổ biến khiến JVM bắt đầu shutdown bình thường:

- Tất cả non-daemon threads đã kết thúc.
- Ứng dụng gọi System.exit(status).
- Một số thành phần runtime hoặc launcher yêu cầu kết thúc theo cơ chế exit thông thường.

Không phải mọi cách process kết thúc đều đi qua shutdown sequence. Ví dụ Runtime.halt(status) dừng JVM mà không chạy shutdown hooks.

### 1.1. Mô hình shutdown

~~~text
JVM đang chạy
     |
     +-- main và worker threads
     |
     v
Shutdown được khởi tạo
     |
     v
JVM bắt đầu shutdown sequence
     |
     v
Khởi chạy các shutdown hooks đã đăng ký
     |
     +--------+---------+
     |        |         |
   Hook A   Hook B    Hook C
     |        |         |
     +--------+---------+
              |
              v
      Chờ hooks hoàn tất
              |
              v
      Runtime termination
              |
              v
        Process kết thúc
~~~

Sơ đồ mô tả khái niệm. Các hook có thể chạy song song; không có bảo đảm Hook A chạy trước Hook B. JVM chờ các hook kết thúc trước khi hoàn tất shutdown thông thường, nên một hook bị treo có thể giữ process sống lâu.

### 1.2. Shutdown không đồng nghĩa mọi thread bị dừng ngay

Khi shutdown bắt đầu, JVM khởi chạy các hook. Những thread đang chạy có thể vẫn tồn tại trong thời gian này. Ứng dụng phải tự phối hợp dừng worker và đóng tài nguyên.

Không dựa vào giả định rằng JVM sẽ tự động ngắt mọi thread theo cách an toàn hoặc gọi mọi phương thức close của thư viện.

## 2. Đăng ký shutdown hook

Shutdown hook là một Thread được đăng ký với Runtime:

~~~java
Thread hook = new Thread(
        () -> System.out.println("JVM is shutting down"),
        "application-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

Hook không được start thủ công. JVM sẽ start thread này khi shutdown sequence bắt đầu.

### 2.1. Yêu cầu đối với hook thread

- Hook phải là Thread chưa được start.
- Không đăng ký cùng một Thread instance nhiều lần.
- Không đăng ký hook sau khi shutdown đã bắt đầu.
- Không gọi hook.start() để thay JVM điều phối.
- Không giả định thứ tự chạy giữa nhiều hook.

Nếu đăng ký không hợp lệ hoặc shutdown đã bắt đầu, API có thể ném IllegalArgumentException, IllegalStateException hoặc SecurityException tùy trường hợp và môi trường.

### 2.2. Một hook đơn giản

~~~java
public final class HookDemo {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("cleanup started");
                    System.out.println("cleanup finished");
                }, "cleanup-hook"));

        System.out.println("application started");
    }
}
~~~

Khi main kết thúc và không còn non-daemon thread nào giữ process sống, JVM bắt đầu shutdown và chạy hook. Có thể thử gọi System.exit(0) để kích hoạt shutdown ngay trong lab.

### 2.3. Hook không phải callback có thể hủy shutdown

Shutdown hook dùng để thực hiện cleanup trong lúc JVM kết thúc. Hook không được thiết kế để phủ quyết yêu cầu shutdown hoặc giữ JVM chạy mãi để tiếp tục phục vụ request.

Nếu cần từ chối shutdown vì ứng dụng chưa sẵn sàng, hãy xử lý ở tầng orchestration/lifecycle trước khi gọi System.exit hoặc trước khi process nhận tín hiệu dừng.

## 3. Thứ tự chạy giữa nhiều hook không xác định

JVM có thể khởi chạy nhiều shutdown hooks đồng thời. Đặc tả không bảo đảm thứ tự giữa các hook.

Ví dụ không an toàn:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(database::close, "close-database"));

Runtime.getRuntime().addShutdownHook(
        new Thread(() -> auditWriter.flush(), "flush-audit"));
~~~

Nếu auditWriter cần database còn hoạt động, hai hook có thể chạy đồng thời và database bị đóng trước khi flush hoàn tất.

### 3.1. Gom thứ tự cleanup vào một coordinator

Nếu tài nguyên có quan hệ phụ thuộc, nên dùng một shutdown coordinator duy nhất để kiểm soát thứ tự:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(() -> {
            stopAcceptingRequests();
            drainRequests();
            flushAudit();
            closeDatabase();
        }, "application-shutdown"));
~~~

Trong thực tế, mỗi bước cần xử lý lỗi độc lập và giới hạn thời gian. Không để một bước lỗi làm các bước cleanup còn lại bị bỏ qua.

### 3.2. Thứ tự phụ thuộc

Một service có thể cần đóng theo thứ tự:

1. Ngừng nhận công việc mới.
2. Đánh dấu ứng dụng đang shutdown để request mới bị từ chối.
3. Chờ request đang chạy hoàn tất trong grace period.
4. Dừng worker và scheduler.
5. Flush queue, audit và telemetry.
6. Commit/rollback transaction đang sở hữu.
7. Đóng connection pool và client.
8. Đóng file, socket và native handles.

Thứ tự thực tế phụ thuộc kiến trúc. Nguyên tắc là đóng consumer trước producer, dừng việc tạo công việc mới trước khi drain, và chỉ đóng dependency sau khi các thành phần phụ thuộc đã kết thúc.

## 4. Shutdown hook khác try-with-resources

Shutdown hook và try-with-resources giải quyết hai phạm vi khác nhau.

| Cơ chế | Phạm vi | Thời điểm |
|---|---|---|
| try-with-resources | Một scope hoặc operation | Khi thoát scope, kể cả do exception |
| finally | Một khối điều khiển | Khi rời try/catch theo semantics của Java |
| AutoCloseable.close() | Lifecycle của một resource | Khi caller đóng resource |
| Framework lifecycle callback | Application/component lifecycle | Theo container/framework |
| Shutdown hook | Toàn JVM process | Khi JVM bắt đầu shutdown bình thường |

### 4.1. Ưu tiên đóng tài nguyên tại nơi sở hữu

~~~java
try (var input = Files.newInputStream(path)) {
    process(input);
}
~~~

try-with-resources đóng stream ngay khi operation hoàn tất hoặc ném exception. Không cần chờ toàn JVM shutdown.

### 4.2. Hook là lớp bảo vệ ở cấp process

Hook hữu ích cho tài nguyên sống suốt vòng đời process:

- Server listener.
- Worker pool dùng chung.
- Telemetry exporter.
- Background scheduler.
- Một số native runtime handles.

Hook không thay thế việc đóng từng request stream, transaction hoặc file handle trong code sở hữu chúng.

### 4.3. Không dựa vào finalizer hoặc Cleaner để shutdown service

Finalization không bảo đảm thời điểm chạy. Cleaner hữu ích cho cleanup dự phòng một số tài nguyên, nhưng cũng không thay thế close tường minh và shutdown coordination. Tài nguyên có thứ tự phụ thuộc hoặc cần flush phải được đóng qua lifecycle rõ ràng.

## 5. Thiết kế cleanup idempotent

Shutdown có thể được kích hoạt đồng thời bởi đường đóng bình thường và hook. Ví dụ ứng dụng gọi close() trong finally, trong khi tín hiệu shutdown làm hook cũng gọi close().

Do đó, cleanup nên idempotent: gọi nhiều lần không gây double close nguy hiểm hoặc làm hỏng trạng thái.

### 5.1. Atomic guard

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ManagedResource implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        releaseUnderlyingResource();
    }

    private void releaseUnderlyingResource() {
        System.out.println("resource released");
    }
}
~~~

AtomicBoolean đảm bảo chỉ một caller đi vào đoạn cleanup trong ví dụ. Nếu close có thể thất bại giữa chừng, thiết kế trạng thái cần chi tiết hơn: OPEN, CLOSING, CLOSED hoặc FAILED; không đánh dấu CLOSED trước khi biết resource đã được xử lý theo policy.

### 5.2. Xử lý exception từng bước

~~~java
static void closeSafely(String name, AutoCloseable resource) {
    try {
        resource.close();
    } catch (Exception ex) {
        System.err.println("Could not close " + name + ": " + ex);
    }
}
~~~

Một resource close lỗi không nên tự động ngăn việc đóng các resource độc lập còn lại. Ghi log có context và tiếp tục theo policy. Với lỗi nghiêm trọng, quyết định rõ có dừng chuỗi cleanup hay tiếp tục best-effort.

### 5.3. Không bắt rồi bỏ qua mọi Throwable một cách mù quáng

Hook chạy ở giai đoạn process đang kết thúc, nên thường cần best-effort cleanup. Tuy nhiên, bắt Throwable rồi im lặng có thể che giấu lỗi nghiêm trọng. Nếu cần bảo đảm các bước tiếp theo vẫn chạy, hãy ghi nhận lỗi, tiếp tục các bước độc lập và tổng hợp kết quả.

## 6. Dừng ExecutorService đúng cách

ExecutorService là ví dụ điển hình của tài nguyên có lifecycle. Khi shutdown:

- Ngừng nhận task mới.
- Cho task đã submit tiếp tục hoàn tất.
- Chờ trong một khoảng thời gian.
- Nếu quá hạn, yêu cầu interrupt các task còn chạy.
- Chờ thêm một khoảng thời gian có giới hạn.

### 6.1. Mẫu graceful shutdown

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(
        ExecutorService executor,
        long graceSeconds,
        long forceSeconds) {

    executor.shutdown();

    try {
        if (!executor.awaitTermination(
                graceSeconds, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(
                    forceSeconds, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

shutdown() không đợi task hoàn tất; nó chỉ từ chối task mới và cho task đã nhận chạy tiếp. awaitTermination() mới chờ. shutdownNow() yêu cầu interrupt các task đang chạy và trả về danh sách task chưa bắt đầu; nó không thể cưỡng bức dừng an toàn mọi code Java.

### 6.2. Task phải hợp tác với interruption

Task nên:

- Kiểm tra Thread.currentThread().isInterrupted() khi phù hợp.
- Tôn trọng InterruptedException.
- Đóng resource riêng trong finally/try-with-resources.
- Dừng vòng lặp khi có tín hiệu hủy.

Không bắt InterruptedException rồi tiếp tục chạy vô hạn. Nếu không thể xử lý tại chỗ, khôi phục interrupt status bằng Thread.currentThread().interrupt().

### 6.3. Không chờ vô hạn trong hook

Một hook bị block trong awaitTermination không giới hạn có thể giữ JVM process sống mãi. Luôn đặt timeout cho drain, flush, close và worker termination. Tổng thời gian cleanup cần tương thích với grace period của orchestrator hoặc service manager.

## 7. Phối hợp shutdown với resource dependencies

Tài nguyên thường hình thành đồ thị phụ thuộc:

~~~text
Request Listener
      |
      v
Request Workers
      |
      +------> Database Pool
      |
      +------> Message Producer
      |
      +------> Audit Writer
                    |
                    v
               File Storage
~~~

Khi shutdown, cần ngừng listener trước để không nhận request mới. Sau đó drain workers khi database và producer còn mở. Flush audit trước khi đóng file storage. Cuối cùng mới đóng các dependency nền.

### 7.1. Shutdown theo thứ tự đảo dependency

Nếu A phụ thuộc B, thường phải dừng A trước khi đóng B. Từ sơ đồ:

1. Dừng Request Listener.
2. Drain Request Workers.
3. Flush/close Message Producer và Audit Writer sau khi workers không còn gửi dữ liệu.
4. Đóng Database Pool và File Storage khi không còn consumer.

Đây là nguyên tắc tổng quát. Thứ tự chính xác phải theo contract của từng thư viện.

### 7.2. Dùng lifecycle manager

Với ứng dụng lớn, tránh để nhiều class tự đăng ký hook riêng. Tạo một lifecycle manager sở hữu thứ tự:

~~~java
public interface ShutdownStep {
    String name();
    void stop() throws Exception;
}
~~~

Coordinator có thể lưu danh sách các step theo thứ tự, chạy từng step với timeout riêng, log duration và tiếp tục khi một bước độc lập thất bại.

### 7.3. Tránh gọi ngược vào thành phần đã đóng

Trong shutdown, một worker có thể phát hiện lỗi rồi gửi log qua telemetry exporter. Nếu exporter đã đóng trước worker, cleanup tạo thêm lỗi. Vì vậy, dừng producer/consumer đúng thứ tự và giữ logging tối thiểu hoạt động đến cuối.

## 8. Đăng ký và gỡ hook

### 8.1. addShutdownHook

~~~java
Thread hook = new Thread(this::shutdown, "service-shutdown");
Runtime.getRuntime().addShutdownHook(hook);
~~~

Đăng ký sớm sau khi lifecycle manager được tạo và trước khi ứng dụng bắt đầu nhận công việc. Nếu đăng ký quá muộn, shutdown có thể đã bắt đầu.

### 8.2. removeShutdownHook

~~~java
boolean removed =
        Runtime.getRuntime().removeShutdownHook(hook);
~~~

removeShutdownHook trả true nếu hook được gỡ thành công, false nếu hook không được đăng ký hoặc đã được gỡ. Nếu shutdown đã bắt đầu, lời gọi có thể ném IllegalStateException. Security policy cũng có thể hạn chế thao tác trong các runtime cũ hoặc môi trường đặc thù.

### 8.3. Khi nào gỡ hook?

Nếu ứng dụng đã hoàn tất shutdown bình thường và resource đã được đóng, có thể gỡ hook để tránh cleanup chạy lại khi JVM thoát sau đó. Vì đường shutdown có thể đua với removeShutdownHook, cleanup vẫn phải idempotent.

Ví dụ:

~~~java
try {
    application.run();
} finally {
    application.close();

    try {
        Runtime.getRuntime().removeShutdownHook(hook);
    } catch (IllegalStateException shutdownAlreadyStarted) {
        // Hook có thể đang chạy; close() phải idempotent.
    }
}
~~~

Trong thực tế, cần xử lý cả exception từ application.close() và removeShutdownHook theo policy của ứng dụng.

## 9. Các trường hợp shutdown hook không chạy

Shutdown hook chỉ áp dụng cho shutdown sequence bình thường của JVM. Không dựa vào hook để bảo đảm cleanup khi:

- Process bị kết thúc bằng SIGKILL trên Unix-like systems.
- Runtime.halt(status) được gọi.
- JVM gặp fatal native crash hoặc process bị access violation.
- Hệ điều hành bị crash hoặc máy mất điện.
- Container/runtime bị kill sau khi grace period hết.
- Process bị terminate theo cách không cho JVM chạy shutdown sequence.

SIGTERM thường cho process cơ hội xử lý shutdown trên Unix-like systems, nhưng hành vi thực tế còn phụ thuộc launcher, container runtime, OS và cách tín hiệu được chuyển đến JVM. Không thể dùng một giả định chung cho mọi nền tảng.

### 9.1. Shutdown hook không phải durability mechanism

Không chỉ dựa vào hook để bảo đảm message được lưu bền vững hoặc transaction không mất dữ liệu. Dùng:

- Transaction commit semantics.
- Write-ahead log hoặc durable queue.
- Idempotent processing.
- Checkpoint và recovery.
- Lease/visibility timeout.
- External supervisor và health checks.

Hook chỉ là cơ hội cleanup tốt nhất trong shutdown bình thường.

### 9.2. Grace period của orchestrator

Trong container orchestration, process có thể nhận tín hiệu dừng và có một khoảng grace period trước khi bị kill. Tổng thời gian:

\[
\text{shutdown time} =
\text{stop accepting}
+ \text{drain}
+ \text{close resources}
\]

phải nhỏ hơn grace period với một khoảng dự phòng. Nếu hook vượt quá giới hạn, orchestrator có thể kill process và các bước cleanup còn lại không chạy.

## 10. Những việc không nên làm trong shutdown hook

- Không gọi System.exit() từ hook để yêu cầu JVM thoát lần nữa.
- Không gọi Runtime.halt() trừ trường hợp khẩn cấp được thiết kế riêng.
- Không chờ vô hạn một thread hoặc remote service.
- Không khởi tạo subsystem lớn mới trong lúc shutdown.
- Không phụ thuộc thứ tự giữa nhiều hook độc lập.
- Không giữ lock có thể đang được thread khác cần để hoàn tất cleanup.
- Không gọi callback vào thành phần đã đóng.
- Không ghi log qua logger có thể đã shutdown mà không có fallback.
- Không thực hiện migration hoặc công việc dài không có timeout.
- Không dùng hook thay thế try-with-resources cho tài nguyên cục bộ.

### 10.1. Vì sao không gọi System.exit trong hook?

Khi hook đang chạy, JVM đã ở trạng thái shutdown. Gọi System.exit từ hook có thể ném IllegalStateException vì shutdown đã được khởi tạo. Nó không phải cách để kết thúc hook hoặc tăng tốc shutdown.

### 10.2. Tránh deadlock

Ví dụ nguy hiểm:

1. Thread A giữ lock của resource manager rồi chờ worker.
2. Shutdown hook cần cùng lock để đóng resource.
3. Worker cần lock đó để kết thúc.
4. Hook chờ worker, worker chờ lock, shutdown không hoàn tất.

Thiết kế cleanup không giữ lock qua thao tác blocking dài. Tách bước chuyển state khỏi bước chờ thread; đặt timeout và xác định thứ tự lock.

## 11. Lab: phối hợp AutoCloseable với shutdown hook

Lab mô phỏng một ứng dụng có worker pool và một resource được đóng theo lifecycle. Đường chạy bình thường gọi close tường minh; shutdown hook là fallback ở cấp process.

### 11.1. Mã nguồn

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShutdownLifecycleLab implements AutoCloseable {
    private final ExecutorService workers =
            Executors.newFixedThreadPool(2);
    private final AtomicBoolean closed = new AtomicBoolean();

    public void start() {
        workers.submit(() -> {
            while (!Thread.currentThread().isInterrupted()) {
                try {
                    Thread.sleep(250);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
            System.out.println("worker stopped");
        });
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        System.out.println("shutdown started");
        workers.shutdown();

        try {
            if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                System.out.println("forcing worker shutdown");
                workers.shutdownNow();

                if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("worker pool did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }

        System.out.println("shutdown finished");
    }

    public static void main(String[] args) throws Exception {
        ShutdownLifecycleLab app = new ShutdownLifecycleLab();
        Thread hook = new Thread(app::close, "application-shutdown");
        Runtime.getRuntime().addShutdownHook(hook);

        app.start();

        if (args.length > 0 && args[0].equals("exit")) {
            System.exit(0);
        }

        try {
            Thread.sleep(1000);
        } finally {
            app.close();
            try {
                Runtime.getRuntime().removeShutdownHook(hook);
            } catch (IllegalStateException shutdownStarted) {
                // Shutdown đã bắt đầu; hook và close() dùng chung idempotent guard.
            }
        }
    }
}
~~~

### 11.2. Biên dịch và chạy

~~~bash
javac ShutdownLifecycleLab.java
java ShutdownLifecycleLab
java ShutdownLifecycleLab exit
~~~

Lần chạy không có argument sẽ đi qua finally, đóng worker pool và gỡ hook nếu JVM chưa bắt đầu shutdown. Lần chạy với argument exit gọi System.exit(0), làm JVM bắt đầu shutdown và chạy hook.

### 11.3. Điều cần quan sát

- Hook được đăng ký trước khi ứng dụng bắt đầu công việc.
- Worker là non-daemon thread do executor tạo, nên có thể giữ process sống.
- Đường đóng bình thường gọi close().
- Shutdown hook cũng gọi cùng close().
- AtomicBoolean làm cleanup idempotent.
- Executor có graceful timeout và force timeout.
- Hook hoàn tất trước khi JVM kết thúc shutdown bình thường.

Nếu thử gọi Runtime.halt(0) trong lab, hook sẽ không chạy. Chỉ thực hiện thí nghiệm đó trong process lab riêng vì halt kết thúc JVM ngay.

## 12. Lab: quan sát thứ tự giữa nhiều hook

Đăng ký hai hook:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("hook A start");
    sleep(500);
    System.out.println("hook A end");
}, "hook-A"));

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("hook B start");
    sleep(500);
    System.out.println("hook B end");
}, "hook-B"));
~~~

Kết quả có thể cho thấy hai hook bắt đầu gần nhau và phần output xen kẽ. Không dùng kết quả một lần chạy để suy ra thứ tự cố định. Đặc tả không bảo đảm thứ tự hook.

Nếu B cần A hoàn tất, không dựa vào việc đăng ký A trước B. Hãy gom hai thao tác vào một coordinator hoặc dùng một synchronization protocol có timeout rõ ràng.

## 13. Kiểm thử shutdown bằng child process

Để kiểm thử hook, nên chạy ứng dụng trong một JVM process riêng. Process test bên ngoài có thể:

1. Khởi chạy child JVM.
2. Đọc stdout/stderr.
3. Gửi yêu cầu shutdown bình thường hoặc gọi System.exit qua test mode.
4. Chờ child exit trong timeout.
5. Kiểm tra exit code và cleanup markers.
6. Chạy thêm trường hợp timeout/force để xác minh giới hạn.

Không dùng chính JVM test runner để gọi Runtime.halt vì thao tác đó có thể kết thúc toàn bộ test process.

### 13.1. Kiểm tra hook chạy

Child process ghi marker vào file hoặc stdout trong hook. Parent test đợi exit và xác nhận marker xuất hiện. Dùng file marker trong thư mục tạm và dọn sau test.

### 13.2. Kiểm tra hook không chạy khi halt

Trong một child process khác, gọi Runtime.halt. Parent xác nhận marker không xuất hiện. Đây là test minh họa giới hạn của hook, không phải đường shutdown bình thường.

### 13.3. Kiểm tra timeout

Tạo một hook cố ý chờ lâu trong lab. Parent test dùng Process.waitFor(timeout, unit) để xác minh child chưa thoát trong giới hạn. Sau đó test harness có thể terminate child để tránh treo suite.

Không đưa hook cố ý treo vào ứng dụng production.

## 14. Tích hợp với framework lifecycle

Các framework và application server thường có lifecycle callback riêng như stop, destroy, preDestroy hoặc context close. Những callback này thường hiểu dependency graph của container tốt hơn một shutdown hook tự viết.

### 14.1. Ưu tiên lifecycle của framework

Nếu framework đã quản lý bean/resource, hãy đăng ký cleanup qua cơ chế của framework. Framework có thể:

- Đóng component theo dependency order.
- Chờ request đang xử lý.
- Dừng listener.
- Flush telemetry.
- Đóng connection pool.

Không đăng ký thêm một hook độc lập để đóng cùng resource nếu không phối hợp rõ, vì hai đường cleanup có thể đua nhau.

### 14.2. Hook ở lớp ứng dụng

Một hook cấp process có thể yêu cầu application context bắt đầu shutdown, sau đó chờ framework hoàn tất trong timeout. Không nên tự đóng từng bean bên ngoài container nếu framework đã sở hữu lifecycle.

### 14.3. Container orchestrator

Trong Kubernetes hoặc service manager, ứng dụng có thể nhận tín hiệu termination và framework bắt đầu graceful shutdown. Cần xác minh:

- Tín hiệu nào được gửi.
- JVM launcher có chuyển tín hiệu đúng không.
- Readiness/liveness thay đổi khi shutdown bắt đầu.
- Thời gian drain request.
- Grace period của container.
- Hook có hoàn tất trước khi process bị kill không.

## 15. Quan sát shutdown và chẩn đoán hook bị treo

Nếu JVM không thoát sau yêu cầu shutdown:

- Kiểm tra hook nào đang chạy.
- Lấy thread dump.
- Xác định hook đang chờ lock, I/O, network hoặc executor.
- Kiểm tra worker còn non-daemon thread hay không.
- Kiểm tra timeout và thứ tự cleanup.

### 15.1. Thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Tìm thread có tên hook như application-shutdown hoặc shutdown-hook. Stack trace cho biết hook đang ở close(), awaitTermination(), flush(), socket I/O hay lock acquisition.

### 15.2. Log thời lượng từng bước

Mỗi cleanup step nên ghi:

- Tên resource/step.
- Thời điểm bắt đầu và kết thúc.
- Duration.
- Thành công/thất bại/timeout.
- Exception cause.

Không log secrets hoặc payload nhạy cảm trong quá trình shutdown.

### 15.3. JFR

JFR có thể bổ sung thread states, monitor contention, socket/file I/O và CPU samples trong giai đoạn shutdown nếu recording còn hoạt động. Event có sẵn phụ thuộc JDK và recording settings.

Đừng phụ thuộc hoàn toàn vào JFR shutdown hook để tạo recording cuối nếu JVM không có thời gian hoàn tất; cấu hình dump-on-exit và lưu recording trong thời gian chạy khi cần evidence.

## 16. Thiết kế timeout tổng thể

Giả sử orchestrator cho process 30 giây để dừng. Ứng dụng có thể phân bổ:

| Bước | Budget minh họa |
|---|---:|
| Stop accepting requests | 2 giây |
| Drain in-flight requests | 12 giây |
| Stop workers | 6 giây |
| Flush audit/telemetry | 4 giây |
| Close dependencies | 3 giây |
| Dự phòng | 3 giây |
| Tổng | 30 giây |

Đây chỉ là ví dụ. Budget thật phải dựa trên latency, workload và grace period của môi trường. Các bước có thể chạy song song nếu dependency cho phép, nhưng thứ tự và deadline phải được mô tả rõ.

### 16.1. Deadline chung

Thay vì cấp timeout đầy đủ cho từng bước độc lập, coordinator có thể tính deadline monotonic chung. Mỗi bước chỉ dùng phần thời gian còn lại. Điều này tránh tổng thời gian thực tế vượt grace period vì mỗi bước đều chờ hết timeout riêng.

### 16.2. Ưu tiên công việc

Khi gần hết deadline:

- Ưu tiên hoàn tất thao tác cần thiết để không mất dữ liệu.
- Dừng nhận công việc mới.
- Bỏ qua cleanup best-effort không quan trọng sau khi ghi nhận timeout.
- Không bắt đầu công việc mới dài hạn.

Policy phải phù hợp yêu cầu durability và nhất quán dữ liệu của ứng dụng.

## 17. Những lỗi và nhầm lẫn thường gặp

1. **“Shutdown hook luôn chạy khi process kết thúc.”** Không đúng. halt, SIGKILL, crash và mất điện có thể bỏ qua hook.
2. **“Hook được đăng ký trước sẽ chạy trước.”** Không đúng. Thứ tự giữa hooks không được bảo đảm.
3. **“JVM tự đóng mọi resource Java.”** Không đúng. Ứng dụng phải quản lý lifecycle tài nguyên.
4. **“Hook thay thế try-with-resources.”** Không đúng. Tài nguyên scope-local phải được đóng tại nơi sở hữu.
5. **“shutdown() của ExecutorService chờ task xong.”** Không đúng. Nó ngừng nhận task mới; awaitTermination mới chờ.
6. **“shutdownNow() chắc chắn dừng mọi task ngay.”** Không đúng. Nó gửi interrupt request; task phải hợp tác.
7. **“Hook có thể chờ vô hạn.”** Không nên. Hook treo có thể giữ JVM process sống.
8. **“System.exit() trong hook giúp kết thúc nhanh.”** Không đúng. Shutdown đã bắt đầu; lời gọi có thể ném IllegalStateException.
9. **“Một hook riêng cho mỗi resource luôn tốt.”** Không đúng khi resource có dependency order; dùng coordinator nếu cần thứ tự.
10. **“Close được gọi một lần là đủ.”** Không chắc. Đường normal close và hook có thể chạy đua; thiết kế idempotent.
11. **“finally luôn chạy dù process bị kill.”** Không đúng. Kết thúc cưỡng bức có thể bỏ qua finally và shutdown hook.
12. **“Hook bảo đảm message đã được lưu bền vững.”** Không đúng. Durability cần transaction, log hoặc queue semantics.
13. **“SIGTERM và SIGKILL giống nhau.”** Không đúng. SIGTERM thường cho cơ hội xử lý; SIGKILL không thể bị process bắt hoặc xử lý.
14. **“Process thoát nghĩa là mọi remote operation đã hoàn tất.”** Không đúng. Cần protocol acknowledgement, timeout và recovery.

## 18. Mẫu báo cáo shutdown

~~~text
Application / build:
JDK vendor/version/build:
Runtime environment:
Shutdown trigger:
Orchestrator grace period:

Lifecycle:
  Stop accepting started:
  Request drain completed:
  Worker shutdown completed:
  Audit/telemetry flush completed:
  Dependency close completed:
  Hook completion:
  Process exit:

Resources:
  Resource owner:
  Close order:
  Idempotent:
  Timeout:
  Failure handling:

Evidence:
  Shutdown logs:
  Exit code:
  Thread dump if timeout:
  JFR if available:

Result:
  Completed within deadline:
  Timed out steps:
  Remaining risks:
  Follow-up:
~~~

Ghi thời gian bằng timestamp và duration, dùng cùng timezone khi ghép log. Nếu không có một bằng chứng, ghi N/A thay vì suy đoán.

## 19. Checklist triển khai

- Đã xác định resource owner và lifecycle của từng resource.
- Đã dùng try-with-resources/AutoCloseable cho resource theo scope.
- Đã có application lifecycle coordinator nếu nhiều resource phụ thuộc nhau.
- Đã đăng ký hook sớm và chỉ đăng ký một lần.
- Hook không phụ thuộc thứ tự với hook khác.
- Cleanup có tính idempotent.
- Mỗi bước có timeout hoặc dùng deadline chung.
- Executor được shutdown, awaitTermination và shutdownNow theo policy.
- Worker hợp tác với interruption.
- Request listener dừng trước khi drain worker.
- Producer/consumer và dependency được đóng đúng thứ tự.
- Lỗi ở một bước không âm thầm bỏ qua các bước độc lập.
- Không gọi System.exit hoặc chờ vô hạn trong hook.
- Command/log shutdown không làm lộ dữ liệu nhạy cảm.
- Đã kiểm thử normal exit, System.exit, timeout và force termination trong process riêng.
- Đã xác minh grace period của orchestrator đủ cho shutdown.
- Có durability/recovery mechanism không phụ thuộc shutdown hook.

## Kết luận

Shutdown hook cung cấp cơ hội cleanup khi JVM bắt đầu shutdown bình thường. Hook được đăng ký bằng Runtime.addShutdownHook và có thể gỡ trước khi shutdown bằng removeShutdownHook. Nhiều hook chạy đồng thời, không có thứ tự xác định; hook bị treo có thể giữ process sống, còn halt, SIGKILL, crash hoặc mất điện có thể khiến hook không chạy.

Thiết kế đáng tin cậy bắt đầu từ ownership và lifecycle tường minh. Đóng resource scope-local bằng try-with-resources, dùng framework lifecycle cho component do container quản lý, và gom cleanup cấp process vào một coordinator nếu có dependency order. Cleanup cần idempotent, có timeout, dừng worker theo graceful shutdown rồi force theo policy, và ghi nhận lỗi từng bước. Kiểm thử bằng child JVM riêng để xác minh normal shutdown, timeout và các giới hạn của hook; dữ liệu quan trọng vẫn cần transaction, durable log hoặc recovery protocol thay vì phụ thuộc vào hook.
