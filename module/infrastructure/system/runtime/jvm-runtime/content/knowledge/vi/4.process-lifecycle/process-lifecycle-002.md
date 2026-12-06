# Vai trò luồng chính, luồng nền ứng dụng và daemon thread

## Mục tiêu bài học

Một ứng dụng Java bắt đầu thực thi trên luồng gọi phương thức `main`. Trong quá trình chạy, ứng dụng thường tạo thêm luồng để xử lý request, gửi dữ liệu, ghi log, làm tác vụ định kỳ hoặc thực hiện công việc song song. Một số luồng cần giữ tiến trình sống cho đến khi hoàn tất; một số luồng chỉ cung cấp dịch vụ phụ trợ và có thể kết thúc khi ứng dụng không còn công việc chính.

Java biểu diễn sự khác biệt về ảnh hưởng đến vòng đời JVM bằng thuộc tính **daemon** của `Thread`. Thuộc tính này thường bị nhầm với khái niệm “luồng nền” trong thiết kế ứng dụng. Hiểu rõ hai khái niệm giúp bạn tránh trường hợp ứng dụng thoát trước khi ghi xong dữ liệu, hoặc ngược lại không thoát vì một worker thread bị bỏ quên.

Sau bài học, bạn có thể:

- Giải thích vai trò của luồng chính và các luồng do ứng dụng tạo.
- Phân biệt công việc chạy nền với thuộc tính daemon/non-daemon.
- Dự đoán khi nào JVM tiếp tục chạy và khi nào bắt đầu shutdown.
- Tạo, đặt tên, chờ và dừng luồng theo cách có kiểm soát.
- Quản lý worker thread, thread pool và virtual thread phù hợp với vòng đời ứng dụng.
- Dùng thread dump và Java API để điều tra luồng còn sống hoặc làm tiến trình không thoát.

## 1. Luồng chính là điểm bắt đầu của ứng dụng

Khi launcher khởi chạy một lớp có điểm vào, JVM gọi phương thức `main` trên luồng ban đầu của ứng dụng. Luồng này thường có tên `main`, là một **platform thread** và mặc định không phải daemon.

Ví dụ:

```java
public class MainThreadDemo {
    public static void main(String[] args) {
        Thread current = Thread.currentThread();

        System.out.println("Thread name: " + current.getName());
        System.out.println("Is daemon: " + current.isDaemon());
        System.out.println("State: " + current.getState());
    }
}
```

Kết quả thường cho thấy tên luồng là `main` và `isDaemon()` là `false`. Trạng thái được in khi phương thức đang chạy thường là `RUNNABLE`.

Luồng chính có thể thực hiện toàn bộ chương trình đơn giản, hoặc đóng vai trò điều phối:

1. Đọc tham số và cấu hình khởi động.
2. Khởi tạo các thành phần dùng chung như kết nối, server hoặc executor.
3. Tạo worker thread hay gửi tác vụ vào thread pool.
4. Chờ kết quả, tiếp tục điều phối hoặc trả khỏi `main`.
5. Thực hiện công việc kết thúc và giải phóng tài nguyên khi ứng dụng dừng.

Khi phương thức `main` trả về, chỉ luồng chính kết thúc. JVM không mặc định dừng ngay tại thời điểm đó. Những luồng non-daemon khác vẫn có thể tiếp tục chạy và giữ tiến trình sống.

## 2. Luồng nền ứng dụng và daemon là hai khái niệm khác nhau

Trong thiết kế ứng dụng, **luồng nền** thường chỉ một luồng làm việc phụ trợ so với luồng điều phối hoặc luồng xử lý chính. Ví dụ: worker xử lý hàng đợi, luồng đồng bộ cache, luồng ghi log hoặc tác vụ kiểm tra sức khỏe. Đây là cách gọi theo vai trò công việc, không phải một loại `Thread` riêng trong Java.

**Daemon thread** là một luồng có thuộc tính daemon được JVM dùng để quyết định thời điểm tiến trình có thể kết thúc. Một luồng nền ứng dụng có thể là daemon hoặc non-daemon tùy yêu cầu vòng đời.

| Loại luồng | Vai trò | Ảnh hưởng đến vòng đời JVM |
|---|---|---|
| Main thread | Điểm bắt đầu, điều phối ứng dụng | Mặc định non-daemon; khi kết thúc, JVM vẫn xét các luồng non-daemon khác |
| Worker nền non-daemon | Hoàn thành tác vụ ứng dụng như xử lý hàng đợi hoặc lưu dữ liệu | Giữ JVM sống khi còn chạy |
| Worker nền daemon | Công việc phụ trợ có thể bị bỏ lại khi ứng dụng đã kết thúc | Không tự giữ JVM sống |
| Luồng nội bộ của JVM | GC, JIT, service thread và các công việc runtime | Do JVM quản lý; không nên suy luận vòng đời ứng dụng chỉ từ tên luồng |

Daemon không có nghĩa là luồng có độ ưu tiên thấp, chạy chậm, chỉ chạy khi rảnh CPU hoặc là một tiến trình dịch vụ của hệ điều hành. Đây là một thuộc tính của Java thread có tác động đến shutdown của JVM.

### 2.1. Ví dụ: worker non-daemon tiếp tục giữ JVM sống

```java
public class NonDaemonWorkerDemo {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            System.out.println("Worker started");
            try {
                Thread.sleep(1500);
                System.out.println("Worker finished its task");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Worker was interrupted");
            }
        }, "report-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main is returning");
    }
}
```

Luồng `main` có thể in `main is returning` và kết thúc trước worker. Vì `report-worker` là non-daemon, JVM tiếp tục chạy cho đến khi worker kết thúc. Thứ tự chính xác giữa các dòng log phụ thuộc lịch lập lịch của hệ điều hành, nhưng worker non-daemon vẫn giữ JVM sống trong thời gian nó còn hoạt động.

### 2.2. Ví dụ: daemon không giữ JVM sống

```java
import java.util.concurrent.CountDownLatch;

public class DaemonWorkerDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch firstPulse = new CountDownLatch(1);

        Thread heartbeat = new Thread(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    System.out.println("background heartbeat");
                    firstPulse.countDown();
                    Thread.sleep(1000);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "heartbeat");

        heartbeat.setDaemon(true);
        heartbeat.start();

        firstPulse.await();
        System.out.println("main is returning");
    }
}
```

`main` chờ cho heartbeat phát tín hiệu đầu tiên, sau đó trả về. Khi không còn luồng non-daemon nào đang chạy, JVM có thể bắt đầu shutdown dù `heartbeat` vẫn đang ngủ hoặc chuẩn bị lặp tiếp. Không có bảo đảm daemon sẽ hoàn thành vòng lặp, chạy `finally`, flush dữ liệu hoặc đóng tài nguyên trước khi tiến trình kết thúc.

## 3. JVM quyết định kết thúc tiến trình như thế nào?

Trong điều kiện shutdown thông thường, JVM bắt đầu quá trình kết thúc khi không còn luồng non-daemon đang sống. Những luồng daemon còn lại không ngăn JVM kết thúc.

```mermaid
flowchart TD
    A["Ứng dụng bắt đầu: main chạy"] --> B["main tạo worker và daemon thread"]
    B --> C["main kết thúc"]
    C --> D{"Còn non-daemon thread đang sống?"}
    D -->|"Có"| E["JVM tiếp tục chạy"]
    E --> D
    D -->|"Không"| F["Bắt đầu JVM shutdown"]
    F --> G["Chạy shutdown hooks"]
    G --> H["Hoàn tất shutdown và kết thúc tiến trình"]
```

Các điểm cần nhớ:

- Luồng mới tạo nhưng chưa gọi `start()` không giữ JVM sống.
- Luồng non-daemon còn hoạt động có thể giữ JVM sống ngay cả khi `main` đã kết thúc.
- Khi chỉ còn daemon thread, JVM có thể bắt đầu shutdown.
- `System.exit(status)` yêu cầu JVM thực hiện quá trình shutdown có trật tự, bất kể còn worker non-daemon hay không.
- `Runtime.getRuntime().halt(status)` dừng JVM ngay lập tức và bỏ qua shutdown hooks.
- Việc hệ điều hành buộc kết thúc tiến trình, máy mất điện hoặc container bị kill cũng có thể bỏ qua các bước cleanup của ứng dụng.

### 3.1. Shutdown hooks

Ứng dụng có thể đăng ký shutdown hook để thực hiện một số công việc trong quá trình shutdown có trật tự:

```java
public class ShutdownHookDemo {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("Closing application resources");
                }, "application-shutdown-hook")
        );

        System.out.println("Application is running");
    }
}
```

Khi JVM bắt đầu shutdown theo cách có trật tự, các hook đã đăng ký được khởi chạy. Chúng có thể chạy đồng thời và thứ tự giữa các hook không được bảo đảm. JVM chờ các hook hoàn tất trước khi kết thúc quá trình shutdown.

Shutdown hook phù hợp cho việc điều phối đóng tài nguyên hoặc phát tín hiệu dừng đến thành phần ứng dụng. Hook nên hoàn thành nhanh, có giới hạn thời gian và tránh chờ vô hạn. Không nên xem hook là cơ chế bảo đảm dữ liệu luôn được lưu: hook không chạy khi dùng `halt`, khi tiến trình bị OS cưỡng chế kết thúc hoặc trong một số tình huống lỗi nghiêm trọng.

Đối với tài nguyên cụ thể, hãy đóng chúng tại nơi sở hữu vòng đời bằng `try-with-resources`, `close()` hoặc API shutdown tương ứng. Shutdown hook chỉ là lớp dự phòng cho quá trình kết thúc toàn ứng dụng.

## 4. Tạo và quản lý luồng ứng dụng

### 4.1. Tạo luồng bằng Thread và Runnable

Một cách phổ biến là truyền `Runnable` vào constructor của `Thread`:

```java
Runnable task = () -> {
    System.out.println("Running on " + Thread.currentThread().getName());
};

Thread worker = new Thread(task, "email-worker");
worker.start();
```

`start()` yêu cầu JVM khởi chạy luồng mới và sau đó gọi `run()` trên luồng đó. Gọi trực tiếp `worker.run()` chỉ thực thi thân phương thức trên luồng đang gọi, không tạo luồng mới. Một đối tượng `Thread` chỉ có thể được start một lần; gọi `start()` lần thứ hai sẽ gây `IllegalThreadStateException`.

Đặt tên luồng có ích khi đọc log và thread dump. Tên nên mô tả nhiệm vụ hoặc nhóm worker, ví dụ `payment-worker-1`, `metrics-publisher` hoặc `file-indexer`.

### 4.2. Chờ luồng hoàn thành bằng join

Nếu luồng chính cần đợi worker hoàn tất, dùng `join()`:

```java
Thread worker = new Thread(() -> doWork(), "import-worker");
worker.start();

try {
    worker.join();
    System.out.println("Import completed");
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    System.out.println("Main thread was interrupted while waiting");
}
```

`join()` không tự làm worker kết thúc; nó chỉ khiến luồng gọi chờ worker. Có thể dùng `join(timeout)` nếu cần giới hạn thời gian chờ. Sau timeout, hãy kiểm tra `worker.isAlive()` để biết worker còn chạy hay không.

### 4.3. Dừng luồng bằng interrupt

Không nên dùng `Thread.stop()` để dừng công việc thông thường. API này không an toàn vì có thể dừng luồng khi dữ liệu dùng chung đang ở trạng thái không nhất quán. Cách thông dụng là yêu cầu dừng bằng interrupt hoặc cờ điều khiển có đồng bộ.

```java
Thread worker = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
    releaseWorkerResources();
}, "queue-worker");

worker.start();

// Khi ứng dụng cần dừng worker:
worker.interrupt();
```

Nếu worker đang ở phương thức blocking có thể ném `InterruptedException`, hãy xử lý tín hiệu này. Khi bắt ngoại lệ và không thể truyền nó lên caller, thường cần khôi phục interrupt status bằng `Thread.currentThread().interrupt()` rồi thoát hoặc chuyển tín hiệu dừng đến tầng trên.

Interrupt là một yêu cầu hợp tác. Nó không buộc mọi đoạn mã tùy ý dừng ngay. Worker cần kiểm tra trạng thái interrupt và dùng API có hành vi phản hồi interrupt. Nếu một thư viện native hoặc đoạn mã không kiểm tra interrupt bị chặn lâu, việc dừng có thể cần cơ chế riêng.

## 5. Thuộc tính daemon và quy tắc kế thừa

### 5.1. Đặt daemon trước khi start

Có thể kiểm tra và thiết lập daemon bằng `isDaemon()` và `setDaemon(boolean)`:

```java
Thread worker = new Thread(() -> refreshCache(), "cache-refresh");
worker.setDaemon(true);
worker.start();
```

Phải đặt daemon status trước khi thread bắt đầu chạy. Gọi `setDaemon()` sau khi thread đã sống sẽ gây `IllegalThreadStateException`. Giá trị mặc định của một thread mới kế thừa daemon status từ thread tạo ra nó. Vì `main` thường là non-daemon, thread tạo trực tiếp từ `main` mặc định cũng là non-daemon.

Điều này có ý nghĩa khi một daemon thread tạo thêm worker: thread con có thể mặc định trở thành daemon dù mã tạo thread con không gọi `setDaemon(true)`. Nếu vòng đời của thread con quan trọng, hãy đặt thuộc tính một cách tường minh trước `start()`.

### 5.2. Chọn daemon hay non-daemon theo nhiệm vụ

| Công việc | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Xử lý giao dịch cần hoàn tất hoặc rollback | Non-daemon, có quy trình shutdown | Ứng dụng cần thời gian hoàn thành hoặc hủy an toàn |
| Ghi dữ liệu quan trọng vào kho bền vững | Non-daemon hoặc executor được quản lý vòng đời | Không muốn tiến trình kết thúc giữa lúc ghi |
| Worker xử lý hàng đợi là chức năng chính của service | Non-daemon | Worker là một phần hoạt động chính của service |
| Tác vụ refresh cache có thể chạy lại khi khởi động | Có thể daemon nếu không cần chờ kết quả | Mất một lần refresh không làm hỏng dữ liệu bền vững |
| Công việc telemetry best-effort | Có thể daemon | Có thể bỏ qua phần dữ liệu cuối khi tiến trình kết thúc |
| Tác vụ định kỳ quan trọng như gia hạn lease hoặc lưu checkpoint | Non-daemon hoặc lifecycle-managed scheduler | Bỏ tác vụ có thể ảnh hưởng tính đúng đắn của hệ thống |

Không có quy tắc rằng thread chạy nền thì phải daemon. Hãy hỏi: nếu JVM kết thúc ngay lúc công việc đang chạy, hậu quả có chấp nhận được không? Nếu câu trả lời là không, cần giữ công việc trong vòng đời non-daemon và thiết kế shutdown có kiểm soát.

## 6. Thread pool và vòng đời worker

Tạo một thread mới cho mỗi tác vụ có thể gây tốn tài nguyên khi số lượng tác vụ tăng. Thread pool tái sử dụng worker, giới hạn mức đồng thời và cung cấp cơ chế quản lý hàng đợi.

Ví dụ với `ExecutorService`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class WorkerPoolDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            pool.submit(() -> process("order-101"));
            pool.submit(() -> process("order-102"));
        } finally {
            pool.shutdown();

            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }

    private static void process(String orderId) {
        System.out.println("Processing " + orderId
                + " on " + Thread.currentThread().getName());
    }
}
```

Thread factory mặc định của các executor phổ biến tạo worker non-daemon. Vì vậy, nếu quên gọi `shutdown()` hoặc quên đóng executor, các worker đang chờ tác vụ có thể tiếp tục giữ JVM sống. `shutdown()` ngừng nhận tác vụ mới và cho phép tác vụ đã gửi hoàn thành; `shutdownNow()` yêu cầu các worker đang chạy dừng bằng interrupt và trả về các tác vụ chưa bắt đầu theo khả năng implementation.

Hãy thiết kế task để phản hồi interrupt và đặt timeout phù hợp cho shutdown. Không nên chuyển toàn bộ pool thành daemon chỉ để che giấu việc quên đóng executor; cách đó có thể khiến tác vụ quan trọng bị cắt khi JVM thoát.

Trong các JDK hiện đại, `ExecutorService` có thể được quản lý như tài nguyên có thể đóng trong môi trường hỗ trợ `AutoCloseable`. Dù dùng cú pháp nào, cần hiểu rõ thời điểm chờ tác vụ hoàn tất và giới hạn thời gian dừng.

## 7. Virtual thread và daemon thread

Từ Java 21, virtual thread là luồng nhẹ được JVM lập lịch trên các carrier platform thread. Virtual thread hữu ích cho ứng dụng có nhiều tác vụ đồng thời chủ yếu chờ I/O. Chúng có API `Thread` tương tự platform thread ở nhiều điểm, nhưng cách triển khai và chi phí tài nguyên khác nhau.

Virtual thread luôn là daemon thread. Vì vậy, virtual thread không tự giữ JVM sống khi tất cả non-daemon thread đã kết thúc. Nếu ứng dụng khởi chạy tác vụ bằng virtual thread rồi để `main` trả về ngay, JVM có thể kết thúc trước khi tác vụ hoàn thành.

Ví dụ khởi chạy một virtual thread:

```java
Thread task = Thread.startVirtualThread(() -> {
    System.out.println("Running in virtual thread: "
            + Thread.currentThread());
    performRequest();
});
```

Nếu kết quả của tác vụ cần thiết cho ứng dụng, hãy chờ hoặc điều phối nó bằng `join`, `Future`, structured concurrency khi phù hợp với phiên bản JDK, hoặc một cơ chế quản lý vòng đời rõ ràng. Không dựa vào daemon status để quyết định tác vụ quan trọng có được hoàn tất hay không.

Có thể dùng executor tạo virtual thread theo từng tác vụ trên JDK 21 trở lên:

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> performRequest());
    executor.submit(() -> performAnotherRequest());
}
```

Khi đóng executor, chương trình chờ các tác vụ đã gửi hoàn tất theo hợp đồng của `ExecutorService`. Cách này cho thấy việc quản lý vòng đời vẫn cần thiết dù virtual thread nhẹ và là daemon.

## 8. Trạng thái vòng đời của Thread

Java API cung cấp `Thread.State` với sáu trạng thái. Chúng giúp đọc thread dump và kết quả `getState()`:

| Trạng thái | Ý nghĩa |
|---|---|
| `NEW` | Đã tạo đối tượng `Thread` nhưng chưa gọi `start()` |
| `RUNNABLE` | Đang thực thi trong JVM hoặc sẵn sàng/chờ được OS cấp CPU; trạng thái Java không tách riêng RUNNING |
| `BLOCKED` | Đang chờ lấy monitor lock để vào hoặc tiếp tục một khối/phương thức `synchronized` |
| `WAITING` | Chờ vô thời hạn một hành động khác, ví dụ `Object.wait()`, `Thread.join()` không timeout hoặc `LockSupport.park()` |
| `TIMED_WAITING` | Chờ trong thời gian giới hạn, ví dụ `Thread.sleep()`, `wait(timeout)` hoặc `join(timeout)` |
| `TERMINATED` | `run()` đã kết thúc hoặc kết thúc do ngoại lệ không được xử lý |

Luồng thường chuyển từ `NEW` sang `RUNNABLE` khi `start()` được gọi, rồi có thể qua lại giữa `RUNNABLE`, `BLOCKED`, `WAITING` và `TIMED_WAITING`. Khi `run()` kết thúc, trạng thái là `TERMINATED`.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNABLE: start()
    RUNNABLE --> BLOCKED: chờ monitor lock
    BLOCKED --> RUNNABLE: lấy được lock
    RUNNABLE --> WAITING: wait / join / park
    RUNNABLE --> TIMED_WAITING: sleep / wait(timeout) / join(timeout)
    WAITING --> RUNNABLE: được notify / unpark / thread kết thúc
    TIMED_WAITING --> RUNNABLE: timeout hoặc được đánh thức
    RUNNABLE --> TERMINATED: run() kết thúc
    TERMINATED --> [*]
```

`RUNNABLE` không đồng nghĩa chắc chắn đang chiếm CPU. Một thread có thể ở trạng thái Java `RUNNABLE` trong khi chờ một hoạt động ở tầng hệ điều hành. Khi chẩn đoán, hãy đọc stack trace và thông tin lock/wait cùng trạng thái, không chỉ dựa vào một nhãn.

## 9. Chẩn đoán ứng dụng không thoát hoặc dừng giữa chừng

### 9.1. Ứng dụng không thoát sau khi main kết thúc

Nguyên nhân thường gặp là một worker non-daemon vẫn đang chạy hoặc một executor chưa được shutdown. Hãy kiểm tra:

1. Thread nào vẫn ở trạng thái sống sau khi `main` kết thúc?
2. Thread đó được tạo ở đâu và có daemon status nào?
3. Nó đang chạy công việc, chờ hàng đợi, ngủ hay chờ lock?
4. Executor hoặc scheduler sở hữu nó đã được đóng chưa?
5. Có shutdown hook nào bị chặn hoặc chờ vô hạn không?

Có thể liệt kê các thread từ mã ứng dụng trong một chương trình thử nghiệm:

```java
Thread.getAllStackTraces().keySet().forEach(thread ->
        System.out.printf("name=%s daemon=%s state=%s alive=%s%n",
                thread.getName(), thread.isDaemon(),
                thread.getState(), thread.isAlive())
);
```

API này hữu ích để quan sát nhưng không thay thế thread dump đầy đủ trong môi trường production. Việc thu thập có thể tốn chi phí và kết quả là ảnh chụp tại một thời điểm; trạng thái thread có thể thay đổi ngay sau đó.

### 9.2. Dùng jcmd để lấy thread dump

Với tiến trình Java có thể quan sát, chạy:

```bash
jcmd
jcmd <pid> Thread.print
```

Thread dump thường hiển thị tên luồng, trạng thái, stack trace và một số thông tin monitor/lock. Tìm các thread có tên worker, scheduler, pool hoặc tên do ứng dụng đặt. Một worker ở `WAITING` có thể đang chờ hàng đợi bình thường; một nhóm thread `BLOCKED` trên cùng monitor có thể cho thấy contention.

Trên một số môi trường, có thể dùng `jstack <pid>` để lấy thread dump. Hãy chọn công cụ có trong JDK và quyền truy cập phù hợp với tiến trình đích.

### 9.3. Phân biệt ứng dụng bị treo với ứng dụng đang chờ hợp lệ

Một thread đang `WAITING` không nhất thiết là lỗi. Ví dụ, worker pool rỗng có thể chờ task mới; scheduler có thể ngủ đến chu kỳ kế tiếp; main có thể chờ `join()` một worker. Cần đối chiếu stack, thời gian chờ, mức sử dụng CPU và trạng thái công việc.

Nếu tiến trình vẫn sống nhưng không xử lý request, hãy xem xét deadlock, lock contention, queue không có consumer, I/O bị chặn hoặc worker đã chết do exception. Nếu tiến trình thoát quá sớm, hãy kiểm tra tác vụ có chạy trên daemon/virtual thread mà không có luồng non-daemon hoặc cơ chế điều phối giữ ứng dụng sống hay không.

## 10. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Cách hiểu đúng |
|---|---|
| `main` kết thúc thì JVM luôn thoát | JVM vẫn chạy khi còn non-daemon thread sống |
| Mọi worker nền đều nên là daemon | Worker quan trọng cần có vòng đời non-daemon và shutdown rõ ràng |
| Daemon có độ ưu tiên thấp | Daemon status không thay thế thread priority và không quyết định mức ưu tiên CPU |
| Gọi `run()` tạo luồng mới | Chỉ `start()` khởi chạy luồng mới; gọi `run()` trực tiếp chạy trên thread hiện tại |
| Có thể đổi daemon status bất cứ lúc nào | Phải đặt trước khi thread được start |
| `interrupt()` giết thread ngay lập tức | Interrupt là tín hiệu hợp tác; task phải phản hồi |
| JVM sẽ đợi daemon flush log trước khi thoát | Không có bảo đảm daemon hoàn tất cleanup khi JVM shutdown |
| Đổi thread pool thành daemon giải quyết rò rỉ worker | Cần shutdown executor và quản lý tác vụ đúng vòng đời |
| Virtual thread không cần quản lý vì rất nhẹ | Virtual thread vẫn cần điều phối, chờ kết quả và xử lý lỗi; chúng luôn là daemon |

## 11. Bài thực hành

Tạo chương trình có một luồng chính, một worker non-daemon và một heartbeat daemon. Quan sát thời điểm từng luồng bắt đầu và kết thúc.

1. Chạy `NonDaemonWorkerDemo` ở phần 2.1. Ghi nhận rằng `main` có thể trả về trước, nhưng tiến trình chỉ kết thúc sau worker.
2. Chạy `DaemonWorkerDemo` ở phần 2.2. Quan sát heartbeat có thể dừng ngay khi luồng non-daemon cuối cùng kết thúc.
3. Bỏ lời gọi `worker.setDaemon(false)` và in `worker.isDaemon()` trước `start()`. Giải thích giá trị mặc định được kế thừa từ thread tạo ra nó.
4. Thử gọi `setDaemon(true)` sau `start()` trong một chương trình riêng. Quan sát `IllegalThreadStateException`.
5. Tạo một thread pool, gửi một tác vụ ngủ có thời hạn rồi thử bỏ `shutdown()`. Quan sát JVM còn sống vì worker mặc định là non-daemon. Sau đó thêm `shutdown()` và `awaitTermination()`.
6. Lấy `jcmd <pid> Thread.print` khi worker đang chờ. Xác định tên thread, trạng thái và stack trace.

Khi thực hành, không dùng `System.exit()` để ép chương trình kết thúc trước khi quan sát vòng đời tự nhiên. Mục tiêu là giải thích được luồng nào đang giữ JVM sống và cơ chế nào kết thúc nó.

## Ghi nhớ

Luồng chính chạy phương thức `main`, nhưng việc `main` kết thúc không đồng nghĩa JVM dừng. JVM tiếp tục khi còn non-daemon thread sống. Luồng nền ứng dụng mô tả vai trò công việc; daemon là thuộc tính ảnh hưởng đến quyết định shutdown của JVM. Worker quan trọng nên được quản lý bằng vòng đời rõ ràng, interrupt hợp tác, join hoặc executor shutdown. Daemon và virtual thread phù hợp với công việc có thể bỏ lại khi ứng dụng kết thúc; không giao cho chúng trách nhiệm lưu dữ liệu quan trọng nếu chưa có cơ chế chờ và hoàn tất riêng.
