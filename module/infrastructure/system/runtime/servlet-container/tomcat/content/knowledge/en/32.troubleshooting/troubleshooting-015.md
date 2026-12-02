# Chẩn đoán Tomcat không dừng được do tác vụ nền hoặc tài nguyên chưa đóng

## 1. Mục tiêu và phạm vi

Một ứng dụng Java trên **Apache Tomcat** có thể phục vụ request bình thường nhưng không dừng gọn khi redeploy WAR, dừng một web application hoặc tắt cả tiến trình Tomcat. Lệnh stop đã chạy, connector có thể đã ngừng nhận request, nhưng JVM vẫn còn sống; hoặc quá trình dừng bị treo trong callback hủy ứng dụng, khi chờ executor hay khi đóng một kết nối bên ngoài. Những nguyên nhân thường gặp gồm thread nền do ứng dụng tự tạo, tác vụ định kỳ không có cơ chế hủy, request bất đồng bộ chưa hoàn tất, pool kết nối chưa đóng, tài nguyên I/O bị giữ và tham chiếu toàn cục giữ lại classloader của webapp.

Bài học này thuộc chương **Chẩn đoán sự cố** trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Trọng tâm là phân biệt trạng thái dừng của web application với trạng thái thoát của JVM, tìm đúng tác vụ hoặc tài nguyên sở hữu, rồi sửa vòng đời để Tomcat có thể dừng và khởi động lại an toàn.

Sau bài học, người học có thể:

- Phân biệt dừng một context, dừng Tomcat và thoát JVM.
- Nhận diện thread không được quản lý, executor không shutdown và callback lifecycle bị chặn.
- Thu thập thread dump, log Catalina và chỉ số runtime để tìm nguyên nhân.
- Quản lý vòng đời executor, scheduler, JDBC, HTTP client, socket, stream, ThreadLocal và tài nguyên dùng chung.
- Xử lý async Servlet và WebSocket khi ứng dụng đang dừng.
- Thiết kế graceful shutdown, drain request, timeout hữu hạn và bài kiểm thử redeploy lặp lại.

Ví dụ dùng Tomcat 10.1, Jakarta Servlet và Java 17 trở lên. Tên log, thuộc tính cấu hình và chi tiết triển khai có thể khác theo phiên bản Tomcat, JVM, framework và cách chạy service/container. Luôn đối chiếu với phiên bản đang vận hành.

## 2. Phân biệt ba trạng thái dừng

Trước khi tìm nguyên nhân, cần xác định chính xác điều gì chưa hoàn tất:

| Trạng thái | Điều gì được dừng? | Dấu hiệu hoàn tất |
|---|---|---|
| Dừng một web application/context | Servlet, filter, listener, session và tài nguyên thuộc webapp | Context chuyển sang trạng thái stopped/undeployed; ứng dụng có thể được deploy lại |
| Dừng Tomcat Server | Các context, service, connector, executor và thành phần container | Lifecycle của Tomcat hoàn tất; server không còn nhận request |
| Thoát JVM | Toàn bộ tiến trình Java | PID/process kết thúc; hệ điều hành thu hồi tài nguyên của tiến trình |

Ba trạng thái có liên quan nhưng không đồng nhất. Ví dụ, Tomcat có thể dừng connector và undeploy context thành công, nhưng một thread không-daemon do ứng dụng tự tạo vẫn chạy. Thread đó có thể giữ classloader của webapp và giữ JVM sống sau khi Tomcat đã dừng phần lớn thành phần container.

Ngược lại, nếu callback `ServletContextListener.contextDestroyed()` đang chờ một thao tác mạng vô hạn, quá trình dừng context có thể chưa hoàn tất. Một file descriptor hoặc JDBC connection bị quên đóng không nhất thiết tự giữ JVM sống; nhưng tác vụ đang chờ trên tài nguyên đó, pool không được shutdown hoặc mã cleanup bị chặn có thể làm quá trình dừng kéo dài.

```mermaid
flowchart TD
    A["Nhận lệnh dừng"] --> B["Ngừng nhận traffic mới / drain"]
    B --> C["Tomcat dừng context"]
    C --> D["Callback destroy và cleanup ứng dụng"]
    D --> E["Dừng connector, service và container"]
    E --> F["JVM thoát"]
    D --> G{"Có tác vụ hoặc cleanup bị treo?"}
    G -- "Có" --> H["Thread dump + log + xác định owner"]
    H --> I["Hủy tác vụ / đóng tài nguyên có timeout"]
    I --> D
    G -- "Không" --> E
```

Nếu log cho thấy context và connector đã dừng nhưng process vẫn còn, tập trung tìm thread nền, shutdown hook hoặc thành phần ngoài Tomcat còn sống. Nếu log dừng giữa callback destroy hoặc component stop, tìm thao tác đang chặn lifecycle trước khi điều tra các thread còn lại.

## 3. Dấu hiệu thường gặp

### 3.1. Tomcat đã dừng nhưng process Java vẫn tồn tại

- Script stop trả về hoặc log báo các context/connector đã dừng, nhưng PID Java vẫn còn.
- Thread dump vẫn có thread do ứng dụng đặt tên như `inventory-scheduler`, `report-worker-1`, `Timer-0` hoặc `pool-4-thread-1`.
- JVM chỉ thoát sau khi thread nền hoàn thành, hoặc sau khi quản trị viên buộc dừng process.
- Redeploy nhiều lần làm tăng số thread cùng tên hoặc giữ lại classloader cũ.

Đây là dấu hiệu điển hình của thread hoặc executor không được quản lý theo vòng đời webapp. Tuy nhiên, cần đọc stack trace để phân biệt thread đang làm việc, đang chờ queue, chờ socket hay đang kẹt trong native I/O.

### 3.2. Lệnh dừng bị treo trong lúc context đang hủy

- Log có thông báo bắt đầu stop/undeploy nhưng không có thông báo hoàn tất.
- Thread thực hiện lifecycle đang chờ `awaitTermination()`, `join()`, JDBC, HTTP request, khóa hoặc file I/O.
- Callback `contextDestroyed`, `@PreDestroy`, `Servlet.destroy` hoặc hook của framework chạy lâu.
- Một tác vụ nền giữ lock mà cleanup cần lấy, tạo deadlock.

Không nên tăng timeout vô hạn để che tình trạng này. Cleanup phải có deadline, có log tiến độ và có hành vi khi không thể đóng sạch.

### 3.3. Log cảnh báo thread/classloader hoặc driver

Tomcat có thể ghi cảnh báo tương tự:

```text
The web application [...] appears to have started a thread named [...]
but has failed to stop it. This is very likely to create a memory leak.

The web application [...] registered the JDBC driver [...]
but failed to unregister it when the web application was stopped.
```

Thông điệp chính xác tùy phiên bản. Các cảnh báo này thường cho biết webapp để lại thread hoặc đăng ký JDBC driver sau khi context dừng. Chúng là bằng chứng quan trọng về nguy cơ rò rỉ classloader khi redeploy, nhưng không phải mọi cảnh báo đều chứng minh đây là nguyên nhân duy nhất khiến JVM không thoát.

Một số cảnh báo khác có thể nhắc tới `ThreadLocal` chưa được xóa, MBean chưa unregister hoặc tài nguyên toàn cục. Hãy đọc toàn bộ log quanh thời điểm stop để xác định context nào và resource nào được nhắc tới.

## 4. Tìm thread hoặc thao tác đang giữ quá trình dừng

### 4.1. Lấy nhiều thread dump

Thread dump là ảnh chụp stack của các thread tại một thời điểm. Nên lấy ít nhất hai hoặc ba bản cách nhau khoảng 5–10 giây để xem thread có tiến triển hay luôn kẹt ở cùng vị trí.

Trên Linux:

```bash
jcmd <PID> Thread.print -l > thread-dump-1.txt
sleep 10
jcmd <PID> Thread.print -l > thread-dump-2.txt
```

Trên Windows PowerShell:

```powershell
jcmd.exe <PID> Thread.print -l | Out-File -Encoding utf8 thread-dump-1.txt
Start-Sleep -Seconds 10
jcmd.exe <PID> Thread.print -l | Out-File -Encoding utf8 thread-dump-2.txt
```

Thay `<PID>` bằng PID của JVM Tomcat. Chạy lệnh dưới cùng tài khoản hoặc quyền cho phép attach JVM và dùng bộ công cụ `jcmd` tương thích với Java đang chạy. Nếu không attach được, kiểm tra quyền hệ điều hành, phiên bản JDK/JRE và cách tiến trình được khởi chạy. `jstack -l <PID>` là lựa chọn khác trong môi trường có công cụ phù hợp.

### 4.2. Tìm các thread đáng nghi

| Tên hoặc stack thường gặp | Ý nghĩa cần xác minh |
|---|---|
| `inventory-scheduler`, `report-worker-*` | Thread do ứng dụng hoặc thư viện tạo; tìm nơi khởi tạo và cơ chế dừng |
| `pool-N-thread-N` | Thread từ ExecutorService; xác định executor sở hữu và queue/task đang chạy |
| `Timer-N` | Có thể là `java.util.Timer` chưa `cancel()` |
| `ForkJoinPool.commonPool-worker-*` | Tác vụ dùng common pool; tìm CompletableFuture hoặc thư viện gửi việc không đồng bộ |
| `http-nio-8080-exec-*` | Worker thread của Tomcat; xác định request nào còn chạy hoặc đang chờ |
| Thread chờ `SocketInputStream.read` hoặc client HTTP | Có thể đang chờ mạng; kiểm tra connect/read timeout và hủy request |
| Thread chờ `CountDownLatch.await`, `Future.get` hoặc `join` | Mã đang đợi tác vụ khác; kiểm tra deadlock hoặc tác vụ không hoàn tất |
| Thread ở trạng thái `BLOCKED` | Đang đợi monitor; dùng phần monitor/lock trong dump để tìm thread giữ khóa |

Tên thread chỉ là gợi ý. Thread `http-nio-8080-exec-*` ở trạng thái chờ khi server đang chạy có thể hoàn toàn bình thường; một pool idle không tự chứng minh rò rỉ. Hãy xem stack, trạng thái, owner và thời điểm dump.

### 4.3. Đọc stack và đối chiếu log

Tìm các điểm sau trong từng dump:

- Thread đang ở method nào của ứng dụng hoặc thư viện; stack có nằm trong callback destroy không?
- Thread chờ network, database, filesystem, queue hay lock?
- Có thread khác giữ monitor mà cleanup đang chờ không?
- Thread có biến mất giữa các dump hay vẫn tồn tại ở cùng stack?
- Có nhiều thread được tạo sau mỗi lần deploy/redeploy không?

Ghép thời điểm dump với Catalina log, application log, log của connection pool và load balancer. Nếu thread đang chạy một truy vấn SQL, cần biết query có timeout hay không; nếu đang chờ HTTP client, kiểm tra deadline và cơ chế cancel. Đừng kết luận chỉ dựa vào trạng thái `WAITING` hoặc `TIMED_WAITING`.

### 4.4. Xác định thread thuộc webapp nào

Ghi tên thread khi tạo, tên executor và component sở hữu. Tomcat có thể cảnh báo thread thuộc web application khi dừng context; thread dump cơ bản không luôn hiển thị đầy đủ context classloader. Khi cần, bổ sung log tên ứng dụng, classloader identity và vòng đời component tại thời điểm tạo/dừng.

Thread được tạo bởi webapp thường có context classloader trỏ về classloader của ứng dụng. Nếu thread sống sau undeploy, nó có thể giữ classloader cũ cùng static cache, class và object của ứng dụng. Deploy lại nhiều lần sẽ tạo nhiều classloader và tăng heap sử dụng dù số request không tăng.

## 5. Nguyên nhân 1: thread nền hoặc ExecutorService không được shutdown

### 5.1. Vì sao thread tự tạo gây vấn đề?

Một thread Java mặc định là **non-daemon** nếu không được cấu hình khác. Khi thread đó còn chạy, JVM không thể thoát tự nhiên. Tác vụ có thể là scheduler gửi báo cáo, worker xử lý queue, vòng lặp polling, consumer message hoặc thread được thư viện tạo ngầm.

Đoạn code dưới đây là ví dụ có lỗi:

```java
public class BadWorker {
    public void start() {
        new Thread(() -> {
            while (true) {
                pollAndProcess();
            }
        }, "inventory-worker").start();
    }

    private void pollAndProcess() {
        // Đọc queue hoặc gọi hệ thống bên ngoài.
    }
}
```

Thread không có cờ dừng, không xử lý interrupt và không có nơi lưu reference để hủy. Khi webapp undeploy, Tomcat không thể biết cách kết thúc logic nghiệp vụ này một cách an toàn.

Không khắc phục bằng cách chỉ gọi `thread.setDaemon(true)`. Daemon thread không giữ JVM sống, nhưng vẫn có thể giữ classloader, socket, file hoặc thực hiện ghi dữ liệu dang dở khi JVM thoát. Cần quản lý vòng đời và đóng tài nguyên đúng cách.

### 5.2. Quản lý scheduler trong ServletContextListener

Một ứng dụng có thể tạo scheduler trong `contextInitialized` và dừng nó trong `contextDestroyed`. Ví dụ sau dùng timeout hữu hạn và thread name có thể nhận diện:

```java
package example;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundTaskLifecycle implements ServletContextListener {
    private ScheduledExecutorService scheduler;
    private volatile boolean stopping;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        scheduler = Executors.newSingleThreadScheduledExecutor(task -> {
            Thread thread = new Thread(task, "inventory-scheduler");
            thread.setDaemon(false);
            return thread;
        });

        scheduler.scheduleWithFixedDelay(() -> {
            if (stopping) {
                return;
            }
            try {
                runMaintenance();
            } catch (RuntimeException ex) {
                context.log("Scheduled maintenance failed", ex);
            }
        }, 10, 60, TimeUnit.SECONDS);
    }

    private void runMaintenance() {
        // Thực hiện một lượt công việc có giới hạn thời gian.
        // Các thao tác mạng/DB phải có timeout riêng.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopping = true;
        ScheduledExecutorService current = scheduler;
        if (current == null) {
            return;
        }

        current.shutdown();
        try {
            if (!current.awaitTermination(10, TimeUnit.SECONDS)) {
                current.shutdownNow();
                if (!current.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Scheduler did not terminate within shutdown deadline");
                }
            }
        } catch (InterruptedException ex) {
            current.shutdownNow();
            Thread.currentThread().interrupt();
        } finally {
            scheduler = null;
        }
    }
}
```

Đây là mẫu minh họa cho **tài nguyên do webapp sở hữu**. Trong ứng dụng thật, cần đảm bảo task không thể chạy lại sau khi bắt đầu shutdown, thao tác bên trong có timeout và có thể phản hồi interrupt. Nếu task đang gọi một API không có timeout hoặc đang giữ lock vô hạn, `shutdownNow()` chỉ gửi interrupt; nó không đảm bảo thread chấm dứt.

Không nuốt `InterruptedException`. Khi bắt exception để cleanup, hãy dừng công việc phù hợp và khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` nếu không tiếp tục ném exception.

### 5.3. Quy tắc shutdown cho ExecutorService

Chu trình thông dụng:

1. Ngừng nhận task mới bằng `shutdown()`.
2. Chờ task đang chạy hoàn thành trong một khoảng hữu hạn bằng `awaitTermination(timeout, unit)`.
3. Nếu hết hạn, gọi `shutdownNow()` để yêu cầu hủy bằng interrupt.
4. Chờ thêm một khoảng hữu hạn; nếu vẫn còn task, ghi log owner và trạng thái để điều tra.

`shutdownNow()` không cưỡng chế dừng thread. Task phải hợp tác bằng cách kiểm tra interrupt, sử dụng API có timeout và đóng tài nguyên trong `finally`. Tránh chờ vô hạn bằng `awaitTermination` không có deadline hoặc `Future.get()` không timeout trong callback destroy.

Nếu dùng `CompletableFuture`, nên truyền executor thuộc quyền sở hữu của ứng dụng thay vì vô tình gửi công việc dài hạn vào `ForkJoinPool.commonPool()`. Không shutdown common pool vì đây là pool dùng chung trong JVM. Hãy lưu các future cần quản lý, hủy công việc phù hợp và bảo đảm task có thể kết thúc.

Với `java.util.Timer`, gọi `cancel()` và cân nhắc `purge()` để loại bỏ task đã hủy khỏi queue. Với scheduler/framework, dùng lifecycle API chính thức của thư viện thay vì tạo thread phụ bên ngoài vòng đời quản lý.

## 6. Nguyên nhân 2: tài nguyên I/O, JDBC và client pool chưa đóng

### 6.1. Tài nguyên cần được đóng

| Tài nguyên | Vấn đề nếu không đóng | Cách quản lý |
|---|---|---|
| File/InputStream/OutputStream | Giữ file handle, buffer hoặc khóa file | try-with-resources, close trong mọi nhánh |
| Socket/HTTP response body | Giữ kết nối và thread chờ I/O | Đặt connect/read/call timeout, đóng response/client |
| JDBC Connection/Statement/ResultSet | Giữ connection pool, transaction hoặc cursor | try-with-resources, rollback khi lỗi |
| Executor/queue/consumer | Worker vẫn chạy hoặc chờ vô hạn | Ngừng nhận việc, drain/cancel, shutdown |
| JMS/Kafka/message client | Consumer tiếp tục poll hoặc callback | Dừng consumer và close client theo API |
| Metrics/tracing/logging SDK | Thread exporter hoặc buffer chưa flush | Gọi close/shutdown với deadline |
| MBean/driver đăng ký toàn cục | Giữ classloader hoặc object sau undeploy | Unregister đúng tài nguyên do ứng dụng đăng ký |

Một file handle đơn lẻ thường không giữ JVM sống, nhưng có thể chặn việc xóa/đổi file hoặc làm cạn giới hạn hệ điều hành. Một connection chưa đóng có thể khiến pool cạn, làm callback shutdown chờ mãi để lấy connection khác. Phải xác định quan hệ giữa resource và thread đang chờ.

### 6.2. Dùng try-with-resources cho JDBC và stream

Ví dụ:

```java
String sql = "SELECT id, name FROM product WHERE active = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            process(resultSet.getLong("id"), resultSet.getString("name"));
        }
    }
}
```

`try-with-resources` bảo đảm close được gọi khi block kết thúc bình thường hoặc có exception. Nếu thao tác DB chạy lâu, vẫn cần query timeout hoặc timeout của pool phù hợp. Đóng connection chỉ xảy ra sau khi code thoát khỏi block; một vòng lặp xử lý không có giới hạn vẫn có thể giữ connection quá lâu.

### 6.3. Phân biệt tài nguyên container-managed và application-managed

Nếu ứng dụng lấy `DataSource` từ Tomcat JNDI, pool có thể do **container quản lý**. Webapp phải đóng `Connection`, `Statement` và `ResultSet` đã mượn; không tự ý đóng toàn bộ `DataSource` hoặc deregister driver dùng chung của container.

Nếu ứng dụng tự tạo HikariCP hoặc pool khác, chính ứng dụng sở hữu pool đó và cần gọi API shutdown/close trong lifecycle của nó. Xác định rõ ai tạo, ai cấu hình và ai chịu trách nhiệm đóng trước khi thêm cleanup. Đóng nhầm tài nguyên dùng chung có thể làm hỏng ứng dụng khác.

## 7. Nguyên nhân 3: HTTP client, socket hoặc thao tác bên ngoài không có timeout

Một callback dừng có thể chờ API ngoài, database, DNS, message broker hoặc filesystem. Nếu request không có timeout, task có thể chờ lâu hơn thời gian dừng mà hệ thống cho phép.

Ví dụ về chính sách timeout cho một HTTP call:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://service.example.test/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Ví dụ dùng `java.net.http.HttpClient`; cần import các lớp `java.net.http`, `java.net.URI` và `java.time.Duration`. `connectTimeout` giới hạn thời gian thiết lập kết nối; `HttpRequest.timeout` giới hạn thời gian của request. Một timeout không thay thế timeout ở mọi tầng: DNS, proxy, TLS, response body streaming và các client thư viện khác có thể có cấu hình riêng.

Với Java 17, `HttpClient` chưa có API `close()`; cần quản lý request/future đang chạy, hủy công việc phù hợp và đọc/đóng response body theo cách dùng. API quản lý vòng đời `close()/shutdown()` của `HttpClient` được bổ sung ở các Java release mới hơn (ví dụ Java 21). Vì vậy, khi đóng client pool hoặc SDK, luôn dùng API tương ứng với phiên bản thư viện/JDK thực tế thay vì giả định mọi client đều có cùng phương thức close.

Nếu một task nền bị hủy, cần gọi API cancel/close tương ứng và kiểm tra kết quả. Không để callback destroy chờ một network call vô thời hạn. Với socket tự quản lý, đóng socket để giải phóng thread đang block read; xử lý exception đóng kết nối như một nhánh shutdown dự kiến.

## 8. Nguyên nhân 4: Async Servlet, WebSocket và tác vụ request chưa kết thúc

### 8.1. Async Servlet phải có đường kết thúc

Khi Servlet gọi `request.startAsync()`, request chuyển sang chế độ bất đồng bộ. Ứng dụng chịu trách nhiệm hoàn tất bằng `AsyncContext.complete()` hoặc xử lý timeout/error theo thiết kế. Nếu task nền không hoàn tất, không gọi complete hoặc không phản hồi timeout, request có thể tồn tại lâu và giữ trạng thái/tài nguyên.

Ví dụ cấu trúc:

```java
AsyncContext async = request.startAsync();
async.setTimeout(15_000);

executor.execute(() -> {
    try {
        String result = performBoundedWork();
        async.getResponse().getWriter().write(result);
    } catch (IOException | RuntimeException ex) {
        async.getRequest().getServletContext()
            .log("Async request failed", ex);
    } finally {
        try {
            async.complete();
        } catch (IllegalStateException alreadyCompleted) {
            // Timeout/error path có thể đã hoàn tất request.
        }
    }
});
```

Đây là cấu trúc minh họa, cần đồng bộ quyền ghi response và xử lý race giữa task, timeout, disconnect và callback. Trong code thực tế, dùng `AsyncListener` để xử lý `onTimeout`, `onError` và `onComplete`; đảm bảo complete đúng một lần, hủy task khi phù hợp và không ghi response sau khi request đã hoàn tất.

Executor phục vụ async request cũng phải có lifecycle và giới hạn queue. Không tạo một thread mới cho mỗi request mà không có giới hạn.

### 8.2. WebSocket và kết nối lâu dài

WebSocket session có thể tồn tại lâu sau khi request handshake ban đầu đã xong. Khi context dừng, ứng dụng nên:

- Ngừng nhận session hoặc message mới theo cơ chế của ứng dụng.
- Theo dõi các session đang mở và gửi close có lý do phù hợp.
- Dừng heartbeat, scheduler và listener do ứng dụng tạo.
- Chờ callback close trong giới hạn thời gian; ghi log session không đóng được.
- Giải phóng buffer, queue và reference tới session sau khi hoàn tất.

Không giữ session trong static collection vô thời hạn. Nếu có nhiều node, cần phân biệt session thuộc node nào và không dùng một node khác để đóng tài nguyên cục bộ.

## 9. Nguyên nhân 5: ThreadLocal, classloader, JDBC driver và tài nguyên toàn cục

### 9.1. Xóa ThreadLocal sau mỗi request/task

Thread pool tái sử dụng worker thread. Nếu request lưu thông tin user, tenant hoặc correlation ID vào `ThreadLocal` mà không xóa, request tiếp theo có thể nhìn thấy dữ liệu cũ; đồng thời value có thể giữ object của webapp sau redeploy.

Mẫu an toàn:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Áp dụng tương tự cho MDC của logging framework, security context, transaction context và tenant context. Cleanup phải ở `finally` để chạy cả khi exception xảy ra.

### 9.2. Classloader leak do thread và static reference

Mỗi webapp thường có classloader riêng. Nếu một thread tồn tại lâu và giữ context classloader của webapp, hoặc một thư viện toàn cục giữ object/class của webapp, classloader cũ có thể không được garbage collector thu hồi sau redeploy.

Các nguồn thường gặp:

- Thread hoặc executor tạo từ webapp chưa dừng.
- `ThreadLocal` trên thread thuộc pool dùng chung chưa remove.
- Static registry/cache/listener lưu object của webapp.
- JDBC driver do webapp đăng ký nhưng không deregister đúng ownership.
- MBean, RMI target, logging appender hoặc callback toàn cục chưa unregister.
- Shutdown hook đăng ký theo từng lần deploy và giữ classloader.

Tomcat có cơ chế phát hiện/cảnh báo và một số biện pháp giảm tác động của memory leak theo phiên bản. Không dựa vào cơ chế cưỡng chế của container để thay cho cleanup của ứng dụng. Không dùng `Thread.stop()` hoặc cấu hình ép dừng thread như giải pháp thường lệ: dừng thread giữa transaction/critical section có thể làm dữ liệu và trạng thái ứng dụng hỏng.

### 9.3. JDBC driver và MBean

Nếu webapp tự đăng ký driver, cần gỡ đăng ký đúng driver do chính webapp tạo và đúng thời điểm context dừng. Không lặp qua `DriverManager.getDrivers()` rồi deregister tất cả driver nhìn thấy: một số driver có thể thuộc container hoặc ứng dụng khác.

Tương tự, MBean do webapp đăng ký cần unregister bằng ObjectName tương ứng trong cleanup. Nếu registry toàn cục giữ object của webapp, classloader cũ có thể không giải phóng được. Ghi log khi đăng ký và gỡ đăng ký để có thể đối chiếu.

### 9.4. Cẩn trọng với shutdown hook

`Runtime.addShutdownHook()` gắn hook với **JVM shutdown**, không phải vòng đời undeploy của từng web application. Redeploy một WAR không làm JVM thoát, vì vậy hook đó không thay thế `ServletContextListener.contextDestroyed()`. Đăng ký hook mỗi lần deploy có thể tạo nhiều hook giữ tham chiếu tới classloader cũ.

Chỉ đăng ký JVM shutdown hook khi thật sự sở hữu vòng đời tiến trình và có thiết kế quản lý duy nhất. Với tài nguyên của webapp, dùng lifecycle của Servlet/framework/container. Không gọi `System.exit()` từ code webapp để ép kết thúc; điều đó có thể dừng toàn bộ Tomcat và các ứng dụng khác trên cùng JVM.

## 10. Trình tự graceful shutdown cho ứng dụng và Tomcat

Một quy trình shutdown tốt cần giới hạn thời gian ở từng bước và có khả năng quan sát:

1. **Drain traffic:** đánh dấu instance không còn ready, gỡ khỏi load balancer hoặc service discovery; chờ request đang chạy theo deadline.
2. **Ngừng công việc mới:** tạm dừng scheduler, consumer, polling loop và nhận message mới.
3. **Hoàn tất hoặc hủy task:** chờ công việc đang chạy trong thời gian hữu hạn; sau deadline yêu cầu interrupt/cancel.
4. **Đóng tài nguyên do ứng dụng sở hữu:** HTTP client, pool tự tạo, message client, stream, socket, MBean và registry.
5. **Để container dừng context và connector:** xác nhận callback lifecycle đã kết thúc, connector không còn phục vụ request.
6. **Xác nhận JVM thoát:** nếu PID vẫn tồn tại, lấy thread dump và tìm thành phần còn sống thay vì lập tức kill process.

Thứ tự chi tiết giữa connector, context và service do Tomcat quản lý theo lifecycle của container. Bước drain ở load balancer là phần vận hành bên ngoài Tomcat; callback ứng dụng cần sẵn sàng xử lý request/task còn tồn tại trong lúc stop.

### 10.1. Dừng Tomcat bằng script hoặc service manager

Với bản cài đặt Tomcat tiêu chuẩn trên Unix-like:

```bash
$CATALINA_HOME/bin/catalina.sh stop
```

Trên Windows:

```powershell
& "$env:CATALINA_HOME\bin\shutdown.bat"
```

Script shutdown tiêu chuẩn thường gửi lệnh qua shutdown port cấu hình trong `<Server>` của `server.xml`. Nếu shutdown port bị tắt (ví dụ cấu hình `port="-1"`), cơ chế gọi script qua port có thể không hoạt động; khi đó cần dùng phương thức quản lý tiến trình/service phù hợp. Đừng mở shutdown port ra mạng công cộng; bảo vệ nó theo cấu hình và topology triển khai.

Nếu Tomcat chạy dưới systemd, Windows Service, Kubernetes hoặc Docker, dừng qua đúng service manager và kiểm tra cách truyền tín hiệu tới JVM. Với Docker, ưu tiên entrypoint truyền signal đúng tới tiến trình Java (exec form) và đặt grace period đủ cho drain/cleanup. Nếu shell wrapper không forward signal, JVM có thể không nhận được tín hiệu dừng đúng lúc.

**Không mặc định dùng kill -9 hoặc force kill.** Đây là biện pháp cuối khi đã đánh giá rủi ro và chấp nhận mất cleanup; nó bỏ qua callback, không flush dữ liệu và có thể để lại trạng thái cần phục hồi ở hệ thống ngoài.

### 10.2. Grace period phải lớn hơn deadline cleanup

Nếu load balancer chờ 20 giây nhưng ứng dụng cần 45 giây để drain, request sẽ bị cắt trước khi cleanup xong. Ngược lại, cho mỗi callback chờ 10 phút sẽ làm deployment/rolling update kéo dài và có thể vượt deadline của orchestrator.

Đặt ngân sách nhất quán cho:

- Thời gian drain request đang chạy.
- Timeout của tác vụ nền và network call.
- Thời gian chờ executor.
- Thời gian đóng client pool/SDK.
- Grace period của service manager/orchestrator.

Các timeout phải có quan hệ hợp lý và được thử nghiệm trong điều kiện tải thực tế. Không đặt một con số chung cho mọi ứng dụng.

## 11. Những cấu hình và thực hành không nên dùng để che lỗi

| Cách làm | Vì sao không giải quyết gốc rễ | Cách đúng |
|---|---|---|
| Chuyển mọi thread thành daemon | JVM có thể thoát nhưng tác vụ/resource vẫn rò rỉ hoặc bị cắt giữa chừng | Dừng thread theo lifecycle, có deadline |
| Tăng shutdown timeout vô hạn | Deployment bị treo lâu hơn, không tìm được task lỗi | Timeout hữu hạn, dump và log owner |
| Gọi `Thread.stop()` | Có thể dừng giữa vùng cập nhật dữ liệu/lock | Interrupt hợp tác, API cancel và đóng resource |
| Gọi `System.exit()` từ WAR | Dừng cả JVM và ứng dụng khác | Để Tomcat/service manager quản lý process |
| Đăng ký shutdown hook mỗi lần deploy | Hook thuộc JVM, giữ classloader và không chạy khi chỉ undeploy | Dùng Servlet/framework lifecycle |
| Shutdown pool dùng chung | Có thể làm hỏng component/ứng dụng khác | Xác định ownership trước khi close |
| Nuốt interrupt | Task không phản hồi yêu cầu dừng | Dừng xử lý và giữ lại cờ interrupt |
| Dùng `awaitTermination()` vô hạn | Callback destroy có thể không bao giờ trả về | Deadline, shutdownNow và chẩn đoán task còn sống |
| Chỉ xóa log cảnh báo | Che dấu hiệu, thread/resource vẫn tồn tại | Sửa nơi tạo thread/đăng ký resource |

## 12. Kiểm thử và xác minh sau khi sửa

Không chỉ kiểm tra một lần Tomcat đã thoát. Cần xác nhận dừng context, redeploy và khởi động lại lặp lại mà không tích lũy thread, file descriptor hoặc classloader.

### 12.1. Ma trận kiểm thử

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| S01 | Dừng ứng dụng khi không có request | Context dừng trong deadline; không còn thread do app sở hữu |
| S02 | Dừng khi scheduler đang chạy task | Task hoàn tất hoặc nhận interrupt; scheduler kết thúc có log |
| S03 | Dừng khi task đang chờ HTTP/DB | Timeout/cancel hoạt động; callback destroy không chờ vô hạn |
| S04 | Dừng khi có request async | Timeout/error/complete được xử lý; không giữ request vô hạn |
| S05 | Dừng khi WebSocket đang mở | Session được đóng theo chính sách; heartbeat và worker dừng |
| S06 | Redeploy WAR nhiều lần | Số thread, classloader và resource không tăng dần |
| S07 | Dừng Tomcat cả server | Connector/context dừng và JVM thoát trong grace period |
| S08 | Dừng khi backend ngoài không phản hồi | Cleanup tuân thủ timeout; log nêu rõ thành phần không đóng được |

### 12.2. So sánh trước và sau

Ghi lại ở baseline và sau mỗi lần dừng/redeploy:

- Số thread toàn JVM và số thread theo prefix tên do ứng dụng tạo.
- Số request đang xử lý, async request, session WebSocket còn mở.
- Kích thước queue và số task active trong executor.
- Số connection JDBC/HTTP và trạng thái pool.
- File descriptor/handle đang mở và dung lượng tệp tạm nếu có.
- Heap/classloader sau nhiều lần redeploy; nếu cần, lấy heap dump và phân tích retained path.
- Thời gian từ khi bắt đầu stop đến khi context dừng và PID kết thúc.

Một số thread nền của JVM/Tomcat có thể tồn tại khi server chạy bình thường. Đánh giá dựa trên baseline, ownership và hành vi sau stop, không đòi hỏi số thread toàn JVM về 0 trước khi process thoát.

### 12.3. Kịch bản redeploy lặp

1. Khởi động Tomcat và ghi lại thread count, pool metrics và PID.
2. Deploy ứng dụng; xác nhận scheduler/consumer chỉ được tạo một lần.
3. Gửi request và tạo một số tác vụ nền có thể quan sát.
4. Undeploy/redeploy theo quy trình; ghi log lifecycle và chụp thread dump nếu còn thread cũ.
5. Lặp lại ít nhất vài lần trong môi trường kiểm thử; so sánh thread name, classloader và số lượng resource.
6. Dừng cả Tomcat; xác nhận process kết thúc trước deadline vận hành.

Nếu sau mỗi lần deploy lại xuất hiện thêm một `inventory-scheduler`, hãy tìm component khởi tạo trùng hoặc cleanup không chạy. Nếu chỉ còn một thread nhưng JVM vẫn sống, dùng stack dump để xác định nó đang chờ điều gì.

## 13. Bảng khoanh vùng nhanh

| Triệu chứng | Nguyên nhân ưu tiên | Bằng chứng cần lấy | Hướng xử lý |
|---|---|---|---|
| Context stopped nhưng PID còn | Thread non-daemon ngoài container | Thread dump, tên thread, stack | Quản lý executor/thread theo lifecycle |
| Stop đứng ở destroy callback | Cleanup chờ vô hạn hoặc deadlock | Stack callback, lock owner, timeout | Đặt deadline, hủy task, bỏ chờ vô hạn |
| Cảnh báo thread sau undeploy | Worker/scheduler chưa dừng | Catalina log và thread dump | Stop scheduler, interrupt và chờ hữu hạn |
| Cảnh báo JDBC driver | Driver đăng ký bởi webapp chưa gỡ | Log driver, ownership classloader | Deregister đúng driver do app sở hữu |
| Thread count tăng mỗi redeploy | Thread/classloader leak | Nhiều thread cùng tên, heap/classloader | Dừng thread, clear ThreadLocal/static registry |
| Chờ JDBC/HTTP khi stop | Query hoặc network call không timeout | Stack, pool metrics, client log | Query/connect/read/call timeout và cancel |
| Async request không kết thúc | Thiếu complete hoặc timeout handler | Async metrics, request trace | Hoàn tất/hủy đúng lifecycle |
| JVM chỉ thoát sau thời gian dài | Task định kỳ, shutdown hook hoặc pool còn sống | Thread dump nhiều thời điểm | Tìm owner và giới hạn thời gian cleanup |
| Shutdown script không tác dụng | Shutdown port tắt/sai hoặc service signal sai | server.xml, service log, PID | Dùng đúng cơ chế stop và signal |

## 14. Bài thực hành

**Bối cảnh:** Tomcat 10.1 chạy WAR `inventory.war`. Ứng dụng có scheduler chạy mỗi phút để kiểm tra dữ liệu và một pool dùng cho công việc nền.

Thực hiện trong môi trường lab:

1. Tạo một scheduler có tên thread `inventory-scheduler` và cố ý để thiếu cleanup. Deploy ứng dụng, sau đó undeploy; quan sát cảnh báo Tomcat và thread còn sống.
2. Lấy hai thread dump cách nhau 10 giây. Tìm thread scheduler, đọc stack và xác định code tạo thread.
3. Thêm `ServletContextListener` quản lý scheduler theo mẫu ở phần 5.2; task phải phản hồi interrupt và thao tác bên ngoài có timeout.
4. Deploy lại, chạy task rồi undeploy. Xác nhận thread kết thúc trong deadline và log có thông báo cleanup.
5. Tạo thêm một task chờ HTTP với timeout rõ ràng; kiểm thử khi endpoint ngoài không phản hồi và xác minh callback destroy vẫn kết thúc.
6. Lặp redeploy vài lần, so sánh số thread, executor queue và tài nguyên với baseline.
7. Dừng toàn bộ Tomcat qua script/service manager; xác nhận PID kết thúc và không phải force kill.

Mẫu biên bản:

| Trường | Giá trị cần ghi |
|---|---|
| Tomcat / Java | Phiên bản và cách chạy |
| Artifact | Tên WAR, build ID |
| Thao tác | Stop context, redeploy hay stop server |
| Thread nghi vấn | Tên, state, stack và owner |
| Tài nguyên | Executor, JDBC, HTTP, socket, MBean hoặc ThreadLocal |
| Cleanup | API được gọi, deadline và kết quả |
| Thời gian dừng | Từ lúc bắt đầu đến context stopped/PID exit |
| Kết quả | PASS/FAIL kèm log và dump làm bằng chứng |

Không đánh dấu PASS chỉ vì lệnh stop trả về mã thành công. Phải xác nhận context và process đạt đúng trạng thái mong muốn.

## 15. Tiêu chí hoàn thành

Một sự cố Tomcat không dừng được được xem là đã xử lý khi:

- Xác định rõ đang bị kẹt ở dừng context, dừng server hay thoát JVM.
- Tìm được thread, callback hoặc resource owner gây chậm bằng log và thread dump.
- Mọi thread/executor do ứng dụng sở hữu có điểm khởi tạo và điểm dừng rõ ràng.
- Tác vụ nền phản hồi interrupt/cancel; các lần chờ và thao tác I/O đều có deadline phù hợp.
- JDBC, HTTP client, stream, socket, async request, WebSocket, ThreadLocal và registry được cleanup theo ownership.
- Redeploy lặp không làm tăng dần thread, classloader hoặc resource.
- Graceful shutdown hoàn tất trong ngân sách vận hành và không cần cưỡng chế dừng ở tình huống bình thường.
- Có log, thread dump, metric và biên bản để người khác tái hiện và xác minh.

Khi chẩn đoán, hãy đi từ **trạng thái lifecycle → thread/callback còn sống → tài nguyên mà nó đang chờ → component sở hữu → cách hủy có deadline**. Cách tiếp cận này giúp sửa đúng vòng đời của ứng dụng, tránh để cảnh báo thread hoặc lệnh stop treo lặp lại sau mỗi lần triển khai.
