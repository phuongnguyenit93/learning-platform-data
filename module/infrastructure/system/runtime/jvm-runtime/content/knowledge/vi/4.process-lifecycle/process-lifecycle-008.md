# Giải phóng kết nối, luồng và tệp trước khi JVM thoát

## Mục tiêu bài học

Một ứng dụng Java có thể hoàn thành phần xử lý nghiệp vụ nhưng vẫn để lại kết nối cơ sở dữ liệu, socket, file hoặc worker thread chưa được đóng. Hậu quả có thể là dữ liệu chưa được ghi hết, giao dịch chưa được kết thúc, cổng dịch vụ vẫn bận, tiến trình không thoát hoặc tài nguyên bị giữ lâu hơn dự kiến.

JVM có cơ chế garbage collection và shutdown, nhưng hai cơ chế này không thay thế việc quản lý vòng đời tài nguyên của ứng dụng. Tài nguyên cần được giải phóng tại nơi sở hữu nó, theo thứ tự phù hợp với các phụ thuộc và trong một khoảng thời gian có giới hạn.

Sau bài học, bạn có thể:

- Phân biệt vòng đời đối tượng Java với vòng đời file, socket, kết nối và luồng.
- Dùng `try-with-resources` để đóng tài nguyên xác định.
- Quản lý transaction, JDBC connection, stream, socket và executor.
- Thiết kế quy trình shutdown có thứ tự: ngừng nhận việc, hoàn tất hoặc hủy công việc đang chạy, rồi đóng tài nguyên.
- Dùng shutdown hook như một cơ chế dự phòng và hiểu giới hạn của nó.
- Điều tra tiến trình không thoát hoặc thoát trước khi công việc hoàn tất bằng thread dump và công cụ JDK.

## 1. Vì sao phải giải phóng tài nguyên tường minh?

Đối tượng Java có thể được garbage collector thu hồi khi không còn reachable. Tuy nhiên, một đối tượng có thể đại diện cho tài nguyên nằm ngoài heap, chẳng hạn file descriptor, socket, native buffer hoặc phiên làm việc với database. Việc thu hồi vùng nhớ của đối tượng không đồng nghĩa tài nguyên bên ngoài được đóng đúng thời điểm.

Ví dụ, một `FileInputStream` giữ file descriptor do hệ điều hành cấp. Một `Socket` giữ tài nguyên kết nối mạng. Một JDBC `Connection` có thể giữ phiên hoặc lease từ connection pool. Một `ExecutorService` sở hữu worker thread và hàng đợi tác vụ. Nếu chỉ bỏ tham chiếu Java rồi chờ GC, thời điểm đóng tài nguyên không xác định.

| Tài nguyên | Điều cần giải phóng | Rủi ro nếu bỏ quên |
|---|---|---|
| File input/output stream, reader, writer | File handle và buffer liên quan | Cạn file descriptor, dữ liệu chưa flush, file bị khóa hoặc chưa hoàn tất |
| Socket và network stream | Socket handle, kết nối và buffer | Kết nối treo, cạn cổng/handle, peer không nhận được tín hiệu kết thúc |
| JDBC connection | Connection hoặc lease từ pool | Cạn pool, request khác phải chờ, transaction còn mở |
| Statement và ResultSet | Cursor và tài nguyên truy vấn | Giữ cursor, bộ nhớ hoặc tài nguyên phía database |
| Executor và scheduler | Worker thread, queue và tác vụ định kỳ | JVM không thoát, tác vụ tiếp tục chạy hoặc hàng đợi tăng |
| Server socket / server | Cổng lắng nghe và luồng nhận request | Không thể bind lại cổng hoặc vẫn nhận request khi đang dừng |

**Nguyên tắc:** thành phần tạo hoặc nhận quyền sở hữu tài nguyên phải xác định ai chịu trách nhiệm đóng nó, khi nào đóng và điều gì xảy ra nếu đóng thất bại.

## 2. Quản lý tài nguyên bằng try-with-resources

### 2.1. AutoCloseable và Closeable

Java định nghĩa `AutoCloseable` với phương thức `close()`. Các lớp triển khai giao diện này có thể được dùng trong câu lệnh `try-with-resources`. `Closeable` mở rộng `AutoCloseable` và thường được dùng cho tài nguyên I/O; phương thức `close()` của `Closeable` khai báo `IOException`.

Một số lớp thường gặp hỗ trợ `AutoCloseable`:

- `InputStream`, `OutputStream`, `Reader`, `Writer` và các lớp dẫn xuất.
- `Socket` và `ServerSocket`.
- JDBC `Connection`, `Statement` và `ResultSet`.
- `Scanner` và một số API khác có tài nguyên cần đóng.

### 2.2. Cú pháp try-with-resources

Ví dụ đọc file:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadFile {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("config.txt");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
```

Khi rời khỏi block, `reader.close()` được gọi tự động, kể cả khi thân `try` kết thúc do ngoại lệ hoặc `return`. Điều này giúp tránh nhiều lỗi thường gặp khi tự viết `close()` trong `finally`.

Từ Java 9, một biến tài nguyên đã được khởi tạo trước đó và là final hoặc effectively final cũng có thể được tham chiếu trong phần resource:

```java
var reader = Files.newBufferedReader(Path.of("config.txt"));
try (reader) {
    System.out.println(reader.readLine());
}
```

Sau khi `try-with-resources` kết thúc, tài nguyên đã đóng. Không tiếp tục dùng biến đó như một stream đang mở.

### 2.3. Đóng nhiều tài nguyên theo thứ tự ngược

Có thể khai báo nhiều tài nguyên trong cùng một câu lệnh. Java đóng chúng theo thứ tự ngược với thứ tự khởi tạo:

```java
try (var input = Files.newInputStream(Path.of("input.txt"));
     var reader = new java.io.BufferedReader(
             new java.io.InputStreamReader(input))) {
    System.out.println(reader.readLine());
}
```

Trong ví dụ này, `reader` được đóng trước, sau đó `input`. Đây là thứ tự hợp lý vì reader phụ thuộc vào stream bên dưới. Khi thiết kế nhiều tài nguyên lồng nhau, hãy khai báo tài nguyên nền trước và wrapper/phụ thuộc sau để thứ tự đóng diễn ra đúng.

Nếu thân `try` ném một ngoại lệ và `close()` cũng ném ngoại lệ, ngoại lệ từ thân `try` thường được giữ làm ngoại lệ chính; ngoại lệ phát sinh khi đóng được lưu dưới dạng *suppressed exception*. Có thể đọc chúng bằng `Throwable.getSuppressed()`.

```java
try (var resource = openResource()) {
    performWork(resource);
} catch (Exception e) {
    System.err.println("Operation failed: " + e);
    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("Close also failed: " + suppressed);
    }
}
```

Điều này quan trọng khi chẩn đoán lỗi I/O: hãy kiểm tra cả nguyên nhân chính lẫn các lỗi đóng tài nguyên bị suppressed.

## 3. Đóng file và stream đúng cách

### 3.1. Writer cần được flush và close

Writer có thể đệm dữ liệu trong bộ nhớ trước khi ghi xuống file. `flush()` yêu cầu đẩy dữ liệu đang đệm xuống tầng bên dưới; `close()` giải phóng tài nguyên và thường thực hiện flush trước khi đóng.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class WriteFile {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("result.txt");

        try (var writer = Files.newBufferedWriter(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            writer.write("Runtime report");
            writer.newLine();
            writer.write("Completed");
        }
    }
}
```

Khi block kết thúc bình thường, writer được đóng và buffer được flush. Nếu cần bảo đảm dữ liệu bền vững ở mức lưu trữ, việc flush ở cấp Java không nhất thiết đồng nghĩa dữ liệu đã được ghi vật lý xuống thiết bị. Yêu cầu durability cần được xem xét theo API, filesystem và giao thức lưu trữ.

### 3.2. Không dùng finalize hoặc GC làm cơ chế đóng file

Không nên dựa vào `finalize()` hoặc garbage collection để đóng stream. Thời điểm GC chạy không xác định; finalization đã bị deprecated và có thể bị loại bỏ trong tương lai. `Cleaner` cũng không phải công cụ đóng tài nguyên theo thời hạn xác định: hành động cleanup có thể chạy muộn và không bảo đảm chạy trước khi tiến trình kết thúc.

Hãy dùng `try-with-resources` cho tài nguyên có vòng đời gắn với một thao tác hoặc một block. Với tài nguyên sống lâu hơn, hãy đặt một thành phần quản lý vòng đời rõ ràng và gọi `close()` khi thành phần đó dừng.

## 4. Giải phóng JDBC connection và transaction

### 4.1. Đóng ResultSet, Statement và Connection

JDBC cung cấp các lớp hỗ trợ `AutoCloseable`. Khi một truy vấn kết thúc, nên đóng `ResultSet`, `Statement` và `Connection` bằng `try-with-resources`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class JdbcReadExample {
    public static void main(String[] args) throws Exception {
        String url = "jdbc:postgresql://localhost:5432/app";
        String sql = "select id, email from customer where active = ?";

        try (Connection connection = DriverManager.getConnection(
                     url, "app_user", "replace-with-secret-from-config");
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setBoolean(1, true);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id")
                            + " " + rows.getString("email"));
                }
            }
        }
    }
}
```

Thông tin kết nối trong ví dụ chỉ minh họa vị trí tham số; ứng dụng thực tế nên lấy credential từ secret manager hoặc cấu hình bảo mật, không ghi mật khẩu vào source code.

`ResultSet` được đóng trước `PreparedStatement`, rồi đến `Connection`. Khi dùng connection pool, gọi `Connection.close()` thường trả connection về pool để tái sử dụng, không nhất thiết đóng kết nối vật lý đến database. Vì vậy, vẫn phải đóng connection trong mọi đường đi để trả lease về pool.

### 4.2. Transaction phải có kết quả rõ ràng

Đóng connection không thay thế quyết định commit hoặc rollback. Với transaction do ứng dụng quản lý, cần commit khi công việc thành công và rollback khi thất bại:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        updateAccount(connection, fromId, -amount);
        updateAccount(connection, toId, amount);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (Exception rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
```

Trong hệ thống có transaction manager hoặc framework quản lý transaction, hãy để đúng thành phần đó quyết định commit/rollback. Không tự ý thay đổi `autoCommit` hoặc đóng connection đang do transaction manager sở hữu.

Khi connection được trả về pool, trạng thái transaction và session cần được reset theo hợp đồng của pool/driver. Đóng đúng nơi sở hữu giúp pool tái sử dụng connection an toàn và tránh cạn pool.

## 5. Đóng socket và kết nối mạng

Socket đại diện cho kết nối mạng có trạng thái. Khi hoàn thành giao tiếp, cần kết thúc giao thức ở mức ứng dụng nếu có, sau đó đóng stream và socket.

Ví dụ server xử lý một kết nối:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class OneClientServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(9090)) {
            try (Socket client = server.accept();
                 var reader = new BufferedReader(new InputStreamReader(
                         client.getInputStream(), StandardCharsets.UTF_8))) {
                System.out.println("Received: " + reader.readLine());
            }
        }
    }
}
```

Khi client block kết thúc, reader và socket được đóng; sau đó server socket được đóng. Đóng socket thường giải phóng tài nguyên mạng do OS quản lý và khiến các thao tác I/O liên quan kết thúc theo quy tắc của API.

Trong giao thức có phân biệt kết thúc gửi và đóng hoàn toàn, có thể dùng `shutdownOutput()` để báo rằng ứng dụng không gửi thêm dữ liệu nhưng vẫn tiếp tục nhận phản hồi. Chỉ dùng half-close khi giao thức yêu cầu; cuối cùng vẫn phải đóng socket.

Với server thật, không nên chỉ dựa vào `ServerSocket.close()` để hoàn tất mọi request đang xử lý. Cần ngừng nhận kết nối mới, quyết định xử lý hoặc từ chối request đang đến, chờ request đang chạy trong giới hạn thời gian và đóng socket của các client theo chính sách shutdown. Đặt read timeout hoặc deadline phù hợp để worker không bị chặn vô hạn khi peer không gửi dữ liệu.

## 6. Dừng thread và executor có kiểm soát

### 6.1. Đừng bỏ worker đang chạy

Worker non-daemon có thể giữ JVM sống sau khi `main` kết thúc. Nếu worker chờ hàng đợi hoặc chạy scheduler mãi mãi, tiến trình sẽ không tự thoát. Worker cần có tín hiệu dừng, xử lý interrupt và điểm kết thúc rõ ràng.

```java
Runnable workerTask = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Job job = queue.take();
            process(job);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerState();
    }
};
```

`BlockingQueue.take()` phản hồi interrupt bằng `InterruptedException`. Khi bắt ngoại lệ, worker khôi phục interrupt status rồi rời vòng lặp. `finally` là nơi giải phóng trạng thái thuộc worker, nhưng tài nguyên dùng chung nên do thành phần sở hữu chung đóng sau khi worker kết thúc.

### 6.2. Shutdown executor theo hai giai đoạn

Với `ExecutorService`, quy trình phổ biến là:

1. Gọi `shutdown()` để từ chối task mới và cho task đã nhận tiếp tục hoàn thành.
2. Chờ bằng `awaitTermination(timeout, unit)` trong khoảng thời gian hữu hạn.
3. Nếu quá hạn, gọi `shutdownNow()` để yêu cầu worker đang chạy dừng bằng interrupt và lấy các task chưa bắt đầu.
4. Chờ thêm một khoảng thời gian ngắn nếu cần và ghi nhận task không dừng được.

Ví dụ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` không cưỡng chế dừng mã Java. Nó chủ yếu gửi interrupt cho worker và trả lại các task chưa được bắt đầu. Nếu task bỏ qua interrupt hoặc đang mắc trong một thao tác không phản hồi, executor có thể không kết thúc đúng hạn. Thiết kế task cần có timeout cho I/O và kiểm tra interrupt tại các ranh giới công việc.

Trên JDK 21, `ExecutorService` có thể được dùng trong `try-with-resources`; khi block kết thúc, `close()` thực hiện shutdown và chờ các task hoàn tất theo hợp đồng API. Nếu cần giới hạn thời gian shutdown theo chính sách ứng dụng, cách quản lý tường minh như ví dụ trên cho phép đặt timeout và xử lý khi task không dừng.

## 7. Thứ tự shutdown của một ứng dụng

Khi nhiều thành phần phụ thuộc nhau, thứ tự đóng quan trọng. Ví dụ, worker cần database để hoàn tất request; nếu đóng database pool trước, các worker có thể thất bại giữa chừng. Một quy trình shutdown có trật tự thường đi theo hướng:

1. Chuyển ứng dụng sang trạng thái **stopping** để không nhận công việc mới.
2. Ngừng listener hoặc server socket để chặn kết nối mới.
3. Chờ request đang xử lý hoặc tác vụ đang chạy hoàn tất trong thời hạn cho phép.
4. Hủy hoặc interrupt phần việc chưa hoàn tất theo chính sách.
5. Dừng scheduler, consumer và executor.
6. Đóng client, connection pool, database session, socket và các tài nguyên dùng chung sau khi worker không còn cần chúng.
7. Flush/đóng writer, log appender và file; ghi lại trạng thái kết thúc.
8. Trả khỏi luồng điều phối để JVM hoàn tất shutdown.

```mermaid
flowchart TD
    A["Nhận yêu cầu shutdown"] --> B["Đánh dấu stopping / từ chối request mới"]
    B --> C["Ngừng listener và accept kết nối"]
    C --> D["Drain request và task đang chạy"]
    D --> E{"Hoàn tất trong deadline?"}
    E -->|"Không"| F["Hủy task / interrupt worker"]
    E -->|"Có"| G["Dừng scheduler và executor"]
    F --> G
    G --> H["Đóng DB pool, socket, client và tài nguyên dùng chung"]
    H --> I["Flush và đóng file / log"]
    I --> J["Ứng dụng kết thúc"]
```

Đây là trình tự tham khảo, không phải một thứ tự cứng cho mọi ứng dụng. Hãy dựa vào đồ thị phụ thuộc thực tế. Ví dụ, log cần còn hoạt động trong lúc đóng database để ghi lỗi; do đó log appender thường được đóng ở cuối. Một worker cần gửi kết quả cuối lên queue thì queue client phải còn mở cho đến khi worker kết thúc.

### 7.1. Một bộ điều phối shutdown đơn giản

Ví dụ dưới đây minh họa thành phần quản lý executor. Ứng dụng thực tế sẽ bổ sung server, database pool và client vào cùng một quy trình, theo thứ tự phụ thuộc của chúng.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class Application implements AutoCloseable {
    private final ExecutorService workers = Executors.newFixedThreadPool(4);
    private volatile boolean stopping;

    public void start() {
        workers.submit(this::runBackgroundWork);
    }

    private void runBackgroundWork() {
        while (!stopping && !Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    }

    @Override
    public void close() {
        stopping = true;
        workers.shutdown();
        try {
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                workers.shutdownNow();
            }
        } catch (InterruptedException e) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void doOneUnitOfWork() {
        // Lấy và xử lý một đơn vị công việc.
    }
}
```

Sử dụng:

```java
public class Main {
    public static void main(String[] args) {
        try (Application app = new Application()) {
            app.start();
            runApplicationUntilStopRequested();
        }
    }
}
```

Khi block kết thúc, `close()` được gọi trước khi `main` trả về. Trong ứng dụng server, `runApplicationUntilStopRequested()` thường chờ tín hiệu dừng, còn `close()` sẽ lần lượt ngừng nhận request, drain công việc và đóng các tài nguyên dùng chung.

Phương thức `close()` nên idempotent nếu có khả năng được gọi từ nhiều đường kết thúc. Idempotent nghĩa là gọi nhiều lần vẫn an toàn và không làm hỏng trạng thái. Khi nhiều thành phần có thể đóng cùng lúc, cần đồng bộ hóa hoặc dùng một trạng thái vòng đời rõ ràng để tránh đóng trùng và race condition.

## 8. Shutdown hook: cơ chế dự phòng, không phải nơi quản lý chính

JVM cho phép đăng ký shutdown hook bằng `Runtime.addShutdownHook()`. Hook chạy khi JVM bắt đầu shutdown theo cách có trật tự, ví dụ do tất cả non-daemon thread kết thúc hoặc ứng dụng gọi `System.exit()`.

```java
public class HookExample {
    public static void main(String[] args) {
        Application app = new Application();
        app.start();

        Runtime.getRuntime().addShutdownHook(
                new Thread(app::close, "application-shutdown")
        );

        runApplicationUntilStopRequested();
        app.close();
    }
}
```

Ví dụ cho thấy hook có thể gọi cùng phương thức `close()` như đường shutdown bình thường. Vì `close()` cần idempotent, gọi từ đường chính và hook không làm đóng tài nguyên sai trạng thái. Với ứng dụng thực tế, cần tránh để hook và đường shutdown bình thường tranh chấp khi đang đóng cùng các thành phần.

Các giới hạn cần biết:

- Nhiều shutdown hook có thể chạy đồng thời; thứ tự giữa chúng không được bảo đảm.
- Một hook bị chặn vô hạn có thể khiến JVM không hoàn tất shutdown.
- Hook không chạy khi gọi `Runtime.halt()`.
- Hook không bảo đảm chạy khi tiến trình bị OS cưỡng chế kết thúc, máy mất điện hoặc container bị kill ngay lập tức.
- Không nên dựa vào hook để hoàn tất một giao dịch nghiệp vụ dài hoặc thay thế checkpoint bền vững.

Với dịch vụ chạy trong container hoặc process manager, ứng dụng thường nhận tín hiệu dừng như `SIGTERM` trên Unix-like OS. Runtime hoặc framework có thể chuyển tín hiệu đó thành quy trình shutdown của ứng dụng. Nếu hết thời gian grace period mà tiến trình chưa dừng, hệ thống có thể gửi tín hiệu cưỡng chế như `SIGKILL`; lúc đó không có cơ hội chạy cleanup Java.

## 9. Deadline và graceful shutdown

Shutdown cần có thời hạn tổng thể. Nếu mỗi thành phần tự chờ 30 giây, một ứng dụng có 8 thành phần tuần tự có thể mất nhiều phút mới dừng. Hãy xác định một deadline chung và chia ngân sách thời gian cho từng giai đoạn.

Ví dụ, với thời gian dừng cho phép 30 giây:

| Giai đoạn | Ngân sách tham khảo |
|---|---:|
| Ngừng nhận request mới | 2 giây |
| Drain request đang xử lý | 15 giây |
| Dừng worker và scheduler | 5 giây |
| Đóng connection pool, client và file | 5 giây |
| Dự phòng ghi log và hoàn tất | 3 giây |

Đây chỉ là ví dụ phân bổ. Hệ thống cần chọn thời gian theo SLA, thời gian xử lý request, giới hạn của orchestrator và đặc tính dependency. Khi gần deadline, chuyển từ graceful drain sang cancel/interrupt theo chính sách; tránh để một thành phần chờ vô hạn.

Graceful shutdown có nghĩa là ứng dụng chủ động từ chối công việc mới, hoàn thành phần việc đang xử lý trong thời hạn, rồi đóng tài nguyên. Nó không đồng nghĩa mọi tác vụ đều phải chạy đến cùng bằng mọi giá. Với request vượt deadline, hệ thống cần quyết định hủy, rollback hoặc lưu checkpoint để có thể tiếp tục sau.

## 10. Chẩn đoán tài nguyên bị rò rỉ hoặc JVM không thoát

### 10.1. JVM vẫn chạy sau khi ứng dụng tưởng đã kết thúc

Các nguyên nhân phổ biến:

- Worker non-daemon còn sống.
- Executor hoặc scheduled executor chưa được shutdown.
- Server accept loop vẫn chạy.
- Một task đang chờ I/O, queue hoặc lock vô thời hạn.
- Shutdown hook bị chặn hoặc chờ thành phần khác theo thứ tự sai.

Lấy thread dump:

```bash
jcmd <pid> Thread.print
```

Tìm các thread có tên pool, worker, scheduler, acceptor hoặc tên do ứng dụng đặt. Đọc stack trace để xác định chúng đang xử lý, chờ queue, chờ socket hay bị block trên monitor. Trạng thái `WAITING` hoặc `TIMED_WAITING` có thể là bình thường; cần hiểu task và chủ sở hữu của thread.

### 10.2. Cạn connection pool hoặc file descriptor

Nếu request bắt đầu chờ lấy database connection, hãy kiểm tra connection có được đóng trên mọi nhánh không, transaction có kéo dài không và ResultSet/Statement có bị giữ không. Với pool, số connection đang active, idle và thời gian chờ mượn là các chỉ số hữu ích.

Nếu OS báo cạn file descriptor hoặc socket, hãy kiểm tra số file/socket đang mở, các stream chưa đóng, kết nối ở trạng thái chờ và vòng đời server/client. Một heap dump có thể giúp tìm đối tượng Java đang giữ tham chiếu đến socket hoặc stream, nhưng dữ liệu OS và metric của pool cũng rất quan trọng.

### 10.3. Dùng công cụ quan sát

| Công cụ | Mục đích |
|---|---|
| `jcmd <pid> Thread.print` | Xem thread, stack và trạng thái khi JVM không thoát |
| `jcmd <pid> VM.command_line` | Xem lệnh khởi chạy và tùy chọn JVM |
| `jcmd <pid> GC.heap_info` | Kiểm tra tình trạng heap khi nghi ngờ giữ đối tượng |
| Heap dump và analyzer | Tìm đối tượng giữ tham chiếu đến stream, socket hoặc thành phần pool |
| Java Flight Recorder | Quan sát thread, lock, allocation, I/O và sự kiện runtime theo thời gian |
| Metric của connection pool | Phát hiện connection bị mượn quá lâu hoặc không được trả về |
| Công cụ OS như `lsof` trên Linux/macOS | Quan sát file descriptor và socket mà tiến trình đang giữ |

Chọn công cụ theo triệu chứng. Thread dump trả lời câu hỏi luồng nào đang giữ tiến trình; heap dump giúp tìm object retention; metric pool cho biết tình trạng connection; công cụ OS xác nhận tài nguyên hệ thống đang mở. Không có một loại dump nào thay thế tất cả loại còn lại.

## 11. Các ngộ nhận cần tránh

- **“GC sẽ đóng file và socket ngay khi không còn dùng.”** GC không cung cấp thời điểm giải phóng tài nguyên xác định; hãy gọi `close()`.
- **“`System.exit()` bảo đảm mọi dữ liệu được lưu.”** Nó bắt đầu shutdown có trật tự và chạy hooks, nhưng không bảo đảm mọi công việc nghiệp vụ hoàn tất.
- **“Shutdown hook luôn chạy.”** Hook không chạy trong mọi kiểu kết thúc tiến trình và có thể bị treo.
- **“Đóng JDBC connection luôn đóng kết nối vật lý.”** Với pool, `close()` thường trả lease về pool.
- **“`shutdownNow()` giết worker ngay lập tức.”** Nó yêu cầu dừng bằng interrupt; task phải hợp tác.
- **“Đóng server socket là đủ để dừng server.”** Còn phải xử lý request đang chạy, worker và socket client.
- **“Flush đồng nghĩa dữ liệu đã bền vững trên thiết bị.”** Flush ở tầng Java không nhất thiết bảo đảm durability ở tầng storage.
- **“Daemon thread tự cleanup trước khi JVM thoát.”** JVM không chờ daemon hoàn thành cleanup.

## 12. Bài thực hành: kiểm soát vòng đời tài nguyên

Tạo một chương trình thử nghiệm dùng file, executor và socket hoặc JDBC test database. Có thể bắt đầu với file và executor để không cần dịch vụ ngoài.

1. Mở file bằng `Files.newBufferedReader()` trong `try-with-resources`. Thử ném ngoại lệ trong block và quan sát tài nguyên vẫn được đóng.
2. Ghi file bằng `Files.newBufferedWriter()`. So sánh kết quả khi dùng `try-with-resources` với trường hợp bỏ quên `close()` trong chương trình thử nghiệm.
3. Tạo `ExecutorService`, gửi một worker chờ queue và quan sát JVM chưa thoát khi worker non-daemon còn sống.
4. Gọi `shutdown()`, chờ bằng `awaitTermination()`, sau đó kiểm tra tiến trình kết thúc.
5. Thay worker để phản hồi interrupt. Thử timeout ngắn và gọi `shutdownNow()`; xác nhận task có thoát hay không.
6. Đăng ký shutdown hook gọi cùng phương thức `close()` của ứng dụng. Thử đường kết thúc bình thường và quan sát thứ tự log.
7. Trong một ứng dụng server thử nghiệm, ngừng accept request mới trước, chờ request hiện tại hoàn tất rồi mới đóng database pool và log.

Ghi lại thời gian từng giai đoạn, số worker còn sống và tài nguyên còn mở. Một shutdown tốt cần có thể giải thích được: thành phần nào nhận lệnh dừng, thành phần nào chờ, tài nguyên nào được đóng và điều gì xảy ra khi hết deadline.

## Ghi nhớ

Đóng file, socket, database connection và executor là trách nhiệm tường minh của ứng dụng. Dùng `try-with-resources` cho tài nguyên có phạm vi rõ ràng; dùng một lifecycle owner cho tài nguyên sống lâu. Khi shutdown, ngừng nhận việc mới, drain hoặc hủy task trong deadline, dừng worker rồi đóng dependency theo thứ tự. Shutdown hook chỉ là lớp dự phòng. GC và daemon thread không bảo đảm tài nguyên được flush hoặc đóng đúng lúc. Khi JVM không thoát, hãy tìm non-daemon thread và executor còn sống; khi tài nguyên bị cạn, kết hợp thread dump, heap dump, metric pool và dữ liệu hệ điều hành để xác định chủ sở hữu chưa giải phóng chúng.
