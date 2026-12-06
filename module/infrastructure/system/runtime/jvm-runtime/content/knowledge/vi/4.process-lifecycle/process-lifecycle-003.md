# Điều kiện JVM kết thúc khi không còn luồng giữ tiến trình sống

Một ứng dụng Java có thể đã chạy xong phương thức `main` nhưng tiến trình JVM vẫn còn hoạt động. Nguyên nhân thường gặp là vẫn còn ít nhất một **luồng không phải daemon (non-daemon thread)** đang sống, chẳng hạn worker thread, luồng của một `ExecutorService` hoặc một tác vụ nền chưa kết thúc.

Quy tắc cốt lõi là: **JVM bắt đầu quá trình shutdown tự nhiên khi tất cả các luồng non-daemon đã được khởi chạy đều kết thúc.** Luồng daemon không giữ JVM sống. Ngoài điều kiện tự nhiên này, chương trình hoặc môi trường hệ điều hành có thể yêu cầu JVM kết thúc một cách tường minh. Hiểu quy tắc giúp giải thích vì sao ứng dụng không thoát, cách dừng thread pool đúng cách và giới hạn của shutdown hook.

## 1. Điều kiện giữ JVM tiếp tục chạy

JVM theo dõi vòng đời của các luồng trong tiến trình. Khi còn ít nhất một non-daemon thread đang sống, JVM vẫn tiếp tục chạy bình thường, kể cả khi luồng `main` đã kết thúc.

Một thread được xem là còn sống từ sau khi `start()` thành công cho đến khi phương thức `run()` kết thúc. Thread đang chạy, đang ngủ (`TIMED_WAITING`), đang chờ (`WAITING`) hoặc bị chặn (`BLOCKED`) vẫn là thread sống. Trạng thái chờ không làm thread mất khả năng giữ tiến trình.

| Trạng thái | Có thể giữ JVM sống? | Giải thích |
|---|---|---|
| Non-daemon thread đang chạy | Có | JVM tiếp tục hoạt động cho đến khi thread kết thúc hoặc có yêu cầu shutdown tường minh. |
| Non-daemon thread đang `WAITING`, `TIMED_WAITING` hoặc `BLOCKED` | Có | Thread vẫn sống dù tạm thời không thực thi lệnh Java. |
| Daemon thread đang chạy hoặc chờ | Không | Daemon không ngăn JVM bắt đầu shutdown khi không còn non-daemon thread. |
| Thread đã kết thúc | Không | `run()` đã trả về hoặc kết thúc do exception; thread không còn sống. |
| Thread đã tạo nhưng chưa `start()` | Không | Thread chưa tham gia hoạt động thực thi của JVM. |

JVM cũng có thể được yêu cầu kết thúc bằng `System.exit`, `Runtime.exit`, `Runtime.halt` hoặc sự kiện từ hệ điều hành. Các trường hợp này có quy trình và mức độ bảo đảm cleanup khác nhau, được trình bày ở phần sau.

## 2. Non-daemon thread và daemon thread

### 2.1 Non-daemon thread

Non-daemon là loại thread thông thường và là mặc định của thread `main`. Nếu một thread non-daemon được tạo và khởi chạy, JVM phải chờ thread đó kết thúc trước khi tự động bắt đầu shutdown.

Ví dụ:

```java
public class MainThreadExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(10_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "worker");

        worker.start();
        System.out.println("main finished");
    }
}
```

Sau khi in `main finished`, luồng `main` kết thúc. Tuy nhiên, `worker` là non-daemon theo mặc định và còn ngủ trong khoảng thời gian đã đặt. JVM vẫn sống cho đến khi `worker` kết thúc. `Thread.sleep` không làm thread mất khả năng giữ tiến trình.

### 2.2 Daemon thread

Daemon thread thường dùng cho công việc hỗ trợ nền, ví dụ một số tác vụ bảo trì hoặc theo dõi. Khi chỉ còn daemon thread đang sống và không có yêu cầu shutdown khác, JVM có thể bắt đầu shutdown. JVM không chờ daemon thread hoàn thành công việc của chúng.

```java
public class DaemonExample {
    public static void main(String[] args) {
        Thread background = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                    System.out.println("background heartbeat");
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }, "background-worker");

        background.setDaemon(true); // Phải gọi trước start().
        background.start();
        System.out.println("main finished");
    }
}
```

Trong ví dụ này, khi `main` kết thúc, nếu không còn non-daemon thread nào khác thì JVM bắt đầu shutdown. `background` có thể bị dừng khi quá trình shutdown hoàn tất; không có cam kết rằng vòng lặp sẽ chạy hết hoặc in thêm một dòng heartbeat.

### 2.3 Cách xác định daemon status

Có thể kiểm tra bằng `isDaemon()` và thiết lập bằng `setDaemon(true)`:

```java
Thread worker = new Thread(task, "worker");
worker.setDaemon(true);
System.out.println(worker.isDaemon()); // true
worker.start();
```

Một số quy tắc cần nhớ:

- `setDaemon` phải được gọi trước `start()`. Gọi sau khi thread đã khởi chạy sẽ ném `IllegalThreadStateException`.
- Thread mới mặc định kế thừa daemon status của thread tạo ra nó. Thread được tạo từ `main` thường là non-daemon; thread được tạo từ một daemon thread thường tiếp tục là daemon.
- Thread `main` do JVM khởi chạy là non-daemon trong ứng dụng Java thông thường.
- Không nên dùng daemon thread cho công việc cần bảo đảm hoàn tất, như ghi dữ liệu quan trọng, commit giao dịch hoặc đóng tài nguyên. JVM có thể kết thúc khi daemon thread chưa hoàn thành.

Daemon status không phải là cơ chế ưu tiên CPU và cũng không làm một thread chạy nhanh hơn. Nó chỉ ảnh hưởng đến điều kiện JVM tự động bắt đầu shutdown.

## 3. Vì sao `main` kết thúc mà tiến trình vẫn sống?

Kết thúc `main` chỉ kết thúc một thread. Nó không có nghĩa JVM phải kết thúc ngay. Các thread khác được tạo trong chương trình hoặc bởi thư viện vẫn có thể tiếp tục chạy.

Các nguyên nhân thường gặp:

- Một thread được tạo thủ công bằng `new Thread(...).start()` vẫn chạy hoặc chờ vô thời hạn.
- Một thread đang bị block khi chờ I/O, monitor, socket, queue hoặc điều kiện đồng bộ.
- Một executor tạo worker non-daemon và chưa được shutdown.
- Một scheduler hoặc thư viện nền giữ worker thread hoạt động.
- Một thread bị deadlock hoặc chờ một điều kiện không bao giờ xảy ra.

Điều này giải thích tình huống sau:

```java
public static void main(String[] args) {
    Thread listener = new Thread(() -> {
        while (true) {
            try {
                Thread.sleep(1_000);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }, "listener");

    listener.start();
    // main kết thúc, nhưng listener vẫn sống.
}
```

Vòng lặp này còn một vấn đề: khi bị interrupt, thread đặt lại interrupt flag nhưng không thoát khỏi vòng lặp. Một cách viết hợp tác hơn là thoát khỏi `run()` khi nhận interrupt:

```java
Thread listener = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            Thread.sleep(1_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            break;
        }
    }
}, "listener");
```

`interrupt()` là yêu cầu hợp tác, không phải lệnh cưỡng bức kết thúc thread. Nếu code bỏ qua interrupt hoặc đang mắc kẹt trong thao tác không phản hồi, thread có thể tiếp tục sống và giữ JVM hoạt động.

## 4. Executor và thread pool có thể giữ tiến trình sống

Các API trong `java.util.concurrent` thường tạo thread thay cho lập trình viên. Với `Executors.newFixedThreadPool`, `newSingleThreadExecutor` và nhiều factory mặc định khác, worker được tạo bởi default thread factory là non-daemon. Khi task đã hoàn thành, worker có thể tiếp tục chờ task mới; nó vẫn sống và giữ JVM.

Ví dụ dễ gây nhầm lẫn:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PoolExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        pool.submit(() -> System.out.println("task done"));
        // Không shutdown pool.
    }
}
```

Task có thể in `task done`, nhưng worker thread của pool vẫn đợi task tiếp theo. Do worker là non-daemon, tiến trình có thể tiếp tục sống dù `main` đã trả về.

### 4.1 Shutdown executor đúng cách

`ExecutorService.shutdown()` ngừng nhận task mới và cho phép các task đã được submit tiếp tục hoàn thành. Lệnh này không chờ tất cả task kết thúc. Nếu cần chờ, dùng `awaitTermination`.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ManagedPoolExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            pool.submit(() -> doWork());
            pool.submit(() -> doMoreWork());
        } finally {
            pool.shutdown();
        }

        try {
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    static void doWork() { /* xử lý công việc */ }
    static void doMoreWork() { /* xử lý công việc */ }
}
```

Các phương thức có ý nghĩa khác nhau:

| Phương thức | Hành vi |
|---|---|
| `shutdown()` | Ngừng nhận task mới; các task đã nhận được phép hoàn tất. Không đợi chúng kết thúc. |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc, tối đa theo thời gian chỉ định. |
| `shutdownNow()` | Yêu cầu dừng ngay bằng cách interrupt các task đang chạy và trả về các task chưa bắt đầu; đây là nỗ lực best-effort. |

Task cần tôn trọng interrupt để có thể dừng đúng cách. `shutdownNow()` không thể bảo đảm kết thúc một task đang mắc kẹt hoặc cố tình bỏ qua interrupt. Nếu worker vẫn là non-daemon và còn sống, JVM vẫn có thể chưa thoát.

Trong Java 19 trở lên, `ExecutorService` triển khai `AutoCloseable`, nên có thể dùng try-with-resources để đóng executor theo quy tắc của `close()` (chờ các task hoàn tất). Với phiên bản Java cũ hơn, hãy quản lý `shutdown` và `awaitTermination` tường minh như ví dụ trên.

## 5. Virtual thread và điều kiện kết thúc JVM

Từ Java 21, virtual thread là một lựa chọn nhẹ cho tác vụ đồng thời. Virtual thread luôn là daemon thread; API không cho phép đổi nó thành non-daemon. Vì vậy, virtual thread không tự giữ JVM sống.

```java
public class VirtualThreadExample {
    public static void main(String[] args) {
        Thread.startVirtualThread(() -> {
            try {
                Thread.sleep(5_000);
                System.out.println("virtual task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        System.out.println("main finished");
    }
}
```

Nếu `main` kết thúc và không còn non-daemon thread nào khác, JVM có thể shutdown trước khi virtual task in `virtual task completed`. Nếu chương trình cần chờ tác vụ, hãy đồng bộ rõ ràng:

```java
public class WaitForVirtualThread {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.startVirtualThread(() -> {
            System.out.println("virtual task completed");
        });

        task.join(); // main chờ virtual thread kết thúc.
    }
}
```

Ở đây, `main` vẫn là non-daemon và đang chờ `join()`. Khi virtual thread hoàn tất, `main` có thể kết thúc; nếu không còn non-daemon thread khác, JVM bắt đầu shutdown.

Điểm cần nhớ là số lượng virtual thread đang chạy không phải điều kiện giữ tiến trình. Chương trình cần một luồng non-daemon hoặc một cơ chế chờ tương đương để giữ vòng đời ứng dụng đến khi các tác vụ bắt buộc hoàn tất.

## 6. Các cách JVM bắt đầu shutdown

Có hai nhóm tình huống cần phân biệt: shutdown tự nhiên do không còn non-daemon thread, và shutdown được yêu cầu tường minh từ chương trình hoặc môi trường.

### 6.1 Shutdown tự nhiên

Khi tất cả các non-daemon thread đã khởi chạy đều kết thúc, JVM bắt đầu shutdown. Daemon thread còn sống không ngăn quá trình này. JVM sau đó chạy shutdown hook đã đăng ký và hoàn tất các bước shutdown theo triển khai.

### 6.2 `System.exit` và `Runtime.exit`

Ứng dụng có thể yêu cầu JVM bắt đầu shutdown bằng:

```java
System.exit(0); // Kết thúc với mã trạng thái 0.
```

`System.exit(status)` gọi cơ chế exit của `Runtime`. Lời gọi này khởi động quá trình shutdown ngay cả khi vẫn còn non-daemon thread. Các thread ứng dụng đang chạy không được bảo đảm có thời gian hoàn tất công việc; JVM chạy shutdown hook, sau đó kết thúc. Mã trạng thái thường dùng `0` để biểu thị thành công và giá trị khác `0` để biểu thị lỗi.

Không nên gọi `System.exit` trong thư viện dùng chung hoặc trong code xử lý một request, vì nó kết thúc toàn bộ JVM chứa ứng dụng. Quyết định dừng process nên thuộc về lớp điều phối ứng dụng.

### 6.3 `Runtime.halt`

`Runtime.getRuntime().halt(status)` kết thúc JVM ngay lập tức theo cách cưỡng bức. Nó bỏ qua shutdown hook và các bước shutdown thông thường. Chỉ dùng khi cần dừng khẩn cấp và chấp nhận không có cleanup đáng tin cậy.

```java
Runtime.getRuntime().halt(2);
```

Sau `halt`, chương trình không thể dựa vào `finally`, shutdown hook hoặc cơ chế đóng tài nguyên thông thường để hoàn tất.

### 6.4 Tín hiệu và việc kết thúc từ hệ điều hành

Trên các môi trường phổ biến, tín hiệu như `SIGINT` (ví dụ Ctrl+C trong terminal) hoặc `SIGTERM` thường yêu cầu JVM thực hiện orderly shutdown, bao gồm chạy shutdown hook. Chi tiết xử lý tín hiệu phụ thuộc hệ điều hành, JVM và cách process được khởi chạy.

Một yêu cầu kết thúc cưỡng bức như `SIGKILL` trên Unix/Linux (`kill -9`) không cho JVM cơ hội chạy shutdown hook. Tương tự, JVM crash, tiến trình bị hệ điều hành chấm dứt cưỡng bức, máy mất điện hoặc container bị kill tức thời đều có thể bỏ qua cleanup. Không được xem shutdown hook là bảo đảm lưu dữ liệu trong mọi tình huống.

## 7. Shutdown hook: công việc dọn dẹp khi JVM kết thúc

Shutdown hook là một thread được đăng ký với JVM để thực hiện công việc khi quá trình orderly shutdown bắt đầu. Có thể dùng hook để flush log, ghi metric cuối cùng hoặc yêu cầu các thành phần ứng dụng đóng tài nguyên.

```java
public class ShutdownHookExample {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("JVM is shutting down");
                flushMetrics();
                closeApplicationResources();
            }, "application-shutdown-hook")
        );

        System.out.println("Application started");
    }

    static void flushMetrics() {
        // Ghi các metric còn lại.
    }

    static void closeApplicationResources() {
        // Đóng các tài nguyên cấp ứng dụng.
    }
}
```

### 7.1 Thứ tự và tính đồng thời

Khi shutdown bắt đầu, JVM khởi chạy các hook đã đăng ký. Thứ tự khởi chạy không được bảo đảm; các hook có thể chạy đồng thời. Nếu hai hook phụ thuộc vào thứ tự, ví dụ một hook cần database còn mở trong khi hook khác đóng database, chương trình có thể gặp race condition.

Nếu cần thứ tự dọn dẹp, nên tạo một hook điều phối duy nhất gọi các bước đóng theo thứ tự rõ ràng, hoặc để lớp quản lý vòng đời ứng dụng điều phối việc dừng trước khi gọi `System.exit`.

### 7.2 Giới hạn của shutdown hook

- Hook phải được tạo nhưng chưa `start()` trước khi truyền vào `addShutdownHook`.
- Không thể đăng ký hook mới sau khi shutdown đã bắt đầu; thao tác này có thể ném `IllegalStateException`.
- Hook có thể chạy đồng thời với các hook khác. Không dựa vào thứ tự ngẫu nhiên.
- JVM chờ các hook kết thúc. Một hook bị deadlock hoặc chờ vô hạn có thể làm quá trình shutdown bị treo.
- Hook không được bảo đảm chạy khi dùng `Runtime.halt`, khi process bị kill cưỡng bức hoặc khi JVM/máy gặp sự cố nghiêm trọng.
- Không nên gọi `System.exit` bên trong hook hoặc tạo thêm chuỗi công việc không có giới hạn thời gian trong giai đoạn shutdown.

Hook phù hợp cho cleanup cấp tiến trình có giới hạn và có thể hoàn tất nhanh. Với tài nguyên thuộc một request, một transaction hoặc một tác vụ cụ thể, hãy đóng ngay trong phạm vi sở hữu bằng `try-with-resources` hoặc API lifecycle tương ứng.

## 8. Sơ đồ các đường dẫn kết thúc

```mermaid
flowchart TD
    A[JVM đang chạy] --> B{Có yêu cầu exit tường minh?}
    B -- Không --> C{Còn non-daemon thread sống?}
    C -- Có --> A
    C -- Không --> D[Khởi động orderly shutdown]
    B -- Có: System.exit hoặc tín hiệu hỗ trợ --> D
    D --> E[Khởi chạy shutdown hooks]
    E --> F[Chờ các hook kết thúc]
    F --> G[JVM hoàn tất shutdown]
    B -- Runtime.halt hoặc kill cưỡng bức --> H[Kết thúc không chạy hook]
```

Sơ đồ mô tả các đường đi phổ biến. Việc một tín hiệu hệ điều hành được chuyển thành orderly shutdown hay cưỡng bức kết thúc phụ thuộc nền tảng và loại tín hiệu.

## 9. Cách tìm thread đang giữ tiến trình sống

Khi một ứng dụng không thoát sau khi `main` kết thúc, cần xác định thread nào còn sống và thread đó đang chờ điều gì.

### 9.1 Lấy thread dump bằng `jcmd`

Tìm PID của JVM bằng công cụ hệ điều hành hoặc `jps`, sau đó lấy thread dump:

```bash
jps -lv
jcmd <pid> Thread.print
```

Trên HotSpot, thread dump thường hiển thị thông tin daemon trong header của thread. Hãy kiểm tra:

- Tên thread, ví dụ `pool-1-thread-1`, `scheduler-1` hoặc tên do ứng dụng đặt.
- Thread có được đánh dấu `daemon` hay không.
- Trạng thái `RUNNABLE`, `WAITING`, `TIMED_WAITING` hoặc `BLOCKED`.
- Stack trace để tìm nơi thread được tạo, vòng lặp đang chạy hoặc thao tác đang chờ.

Một worker `WAITING` trong thread pool mặc định vẫn có thể là non-daemon và giữ JVM sống. Đừng kết luận thread vô hại chỉ vì nó không dùng CPU.

### 9.2 Dùng `jstack`

Trên JDK có công cụ `jstack`, có thể lấy dump bằng:

```bash
jstack -l <pid>
```

Tùy phiên bản và môi trường, `jcmd <pid> Thread.print` thường là lựa chọn tích hợp thuận tiện. Nếu không thể attach vào process, kiểm tra quyền người dùng, container namespace, PID và cấu hình runtime.

### 9.3 Liệt kê thread từ trong ứng dụng

Đối với chẩn đoán tạm thời trong code, có thể in tên, daemon status và trạng thái của các thread hiện tại:

```java
Thread.getAllStackTraces().keySet().stream()
    .filter(Thread::isAlive)
    .forEach(thread -> System.out.printf(
        "name=%s daemon=%s state=%s%n",
        thread.getName(),
        thread.isDaemon(),
        thread.getState()
    ));
```

Đây là snapshot tại thời điểm gọi; thread có thể kết thúc hoặc thay đổi trạng thái ngay sau đó. Dùng thread dump khi cần xem stack trace đầy đủ và quan hệ chờ/khóa.

## 10. Các tình huống thực tế

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `main` in xong nhưng process không thoát | Worker non-daemon còn sống. | Lấy thread dump, tìm thread còn sống và thiết kế điều kiện dừng rõ ràng. |
| Chương trình dùng fixed thread pool không thoát | Executor chưa được shutdown; worker mặc định là non-daemon. | Gọi `shutdown`, chờ bằng `awaitTermination`, rồi dùng `shutdownNow` nếu cần. |
| Scheduler giữ ứng dụng chạy | Scheduler có worker non-daemon đang chờ lịch tiếp theo. | Gọi API shutdown của scheduler khi ứng dụng dừng. |
| Thread đang `WAITING` mãi | Chờ queue, latch, monitor hoặc điều kiện không được phát tín hiệu. | Kiểm tra stack trace và luồng chịu trách nhiệm phát tín hiệu; bổ sung timeout hoặc cơ chế cancel. |
| Ứng dụng kết thúc trước khi tác vụ nền hoàn tất | Tác vụ chạy bằng daemon hoặc virtual thread. | Dùng `join`, latch, future hoặc executor lifecycle để chờ công việc bắt buộc. |
| Shutdown hook không kết thúc | Hook deadlock, chờ I/O vô hạn hoặc phụ thuộc một thành phần đã đóng. | Giảm công việc trong hook, đặt timeout I/O và điều phối cleanup theo một thứ tự rõ ràng. |
| Cleanup không chạy sau khi process bị kill | Kết thúc cưỡng bức hoặc JVM crash. | Dùng transaction bền vững, ghi dữ liệu an toàn và phục hồi khi khởi động; không phụ thuộc hook làm bảo đảm duy nhất. |

## 11. Quy trình thiết kế vòng đời ứng dụng

Một ứng dụng server hoặc worker nên có quy trình dừng chủ động:

1. Ngừng nhận request hoặc task mới.
2. Báo cho scheduler và executor ngừng nhận công việc mới.
3. Cho các request đang chạy hoàn tất trong một khoảng thời gian có giới hạn.
4. Hủy hoặc interrupt các công việc còn lại khi hết thời gian chờ; code xử lý phải hợp tác với interrupt.
5. Đóng connection pool, client, file, socket và tài nguyên native theo thứ tự phụ thuộc.
6. Ghi log kết quả shutdown và để luồng điều phối chính kết thúc.

Trong ứng dụng chạy dưới service manager hoặc container, thời gian chờ graceful shutdown của nền tảng cũng cần được tính đến. Nếu ứng dụng mất quá nhiều thời gian, môi trường có thể gửi tín hiệu kết thúc cưỡng bức sau timeout. Shutdown hook nên hoàn thành trong ngân sách thời gian đó.

## 12. Những điểm cần ghi nhớ

- JVM tự động bắt đầu shutdown khi tất cả non-daemon thread đã khởi chạy kết thúc. Một thread non-daemon đang chờ hoặc bị block vẫn giữ tiến trình sống.
- `main` kết thúc không đồng nghĩa process kết thúc; worker và executor có thể tiếp tục sống.
- Daemon thread không giữ JVM sống. Không giao cho daemon công việc cần bảo đảm hoàn tất.
- Virtual thread từ Java 21 luôn là daemon; dùng `join`, future hoặc cơ chế điều phối để chờ tác vụ cần thiết.
- `ExecutorService.shutdown()` ngừng nhận task mới nhưng không chờ; dùng `awaitTermination` để chờ và `shutdownNow` để yêu cầu interrupt khi cần.
- `System.exit` bắt đầu orderly shutdown; `Runtime.halt` bỏ qua shutdown hook. Kết thúc cưỡng bức từ hệ điều hành cũng có thể bỏ qua cleanup.
- Shutdown hook chạy đồng thời, không có thứ tự bảo đảm và có thể làm shutdown bị treo nếu không kết thúc.
- Khi process không thoát, lấy thread dump và tìm non-daemon thread còn sống trước khi thay đổi cấu hình daemon một cách tùy tiện.

Muốn kiểm soát vòng đời JVM, hãy kiểm soát vòng đời của những thread và executor mà ứng dụng tạo ra: khởi chạy có chủ đích, dừng nhận việc mới, chờ công việc bắt buộc hoàn tất, đóng tài nguyên và chỉ để process kết thúc khi trạng thái ứng dụng đã an toàn.
