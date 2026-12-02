# Tài nguyên ứng dụng cần giải phóng khi destroy

Khi Tomcat dừng một web application, redeploy WAR hoặc gỡ một Context, ứng dụng phải giải phóng những tài nguyên mà nó đã tạo và sở hữu. Các tài nguyên thường gặp gồm thread pool, scheduler, message consumer, file watcher, socket, client tới hệ thống bên ngoài, cache, listener đăng ký toàn JVM và MBean. Nếu không đóng đúng cách, tài nguyên có thể tiếp tục chạy sau khi ứng dụng đã dừng, giữ classloader cũ trong heap, làm tăng số thread hoặc khiến lần redeploy tiếp theo gặp lỗi.

Servlet có lifecycle rõ ràng: container khởi tạo instance, gọi `service()` để xử lý request và gọi `destroy()` khi loại instance khỏi hoạt động. Với tài nguyên dùng chung toàn web application, `ServletContextListener` cung cấp điểm khởi tạo và giải phóng ở phạm vi Context. Cần chọn đúng điểm lifecycle, xác định ai sở hữu tài nguyên và đặt giới hạn thời gian cleanup để quá trình dừng không bị treo.

## 1. Hiểu đúng lifecycle trước khi cleanup

### 1.1. Vòng đời của một servlet

Với một servlet instance thông thường, container quản lý các giai đoạn chính:

1. Nạp class và tạo instance servlet.
2. Gọi `init()` đúng một lần cho instance sau khi khởi tạo thành công.
3. Gọi `service()` cho các request; nhiều request có thể được xử lý đồng thời trên cùng instance.
4. Khi container loại instance khỏi hoạt động, gọi `destroy()` để servlet giải phóng tài nguyên.
5. Sau khi `destroy()` hoàn tất, instance không còn được dùng để xử lý request.

Ví dụ, servlet được khai báo `loadOnStartup` có thể được khởi tạo trong lúc ứng dụng khởi động. Servlet khởi tạo lazy có thể chỉ được tạo khi request đầu tiên tới mapping của nó. Dù thời điểm `init()` khác nhau, `destroy()` vẫn là callback để dọn tài nguyên thuộc instance servlet.

```mermaid
stateDiagram-v2
    [*] --> NotLoaded
    NotLoaded --> Initializing: Container tạo instance
    Initializing --> Ready: init() thành công
    Initializing --> Failed: init() thất bại
    Ready --> Servicing: Request được dispatch
    Servicing --> Ready: service() kết thúc
    Ready --> Destroying: Container gỡ instance
    Destroying --> Destroyed: destroy() hoàn tất
    Destroyed --> [*]
    Failed --> [*]
```

`service()` có thể được gọi đồng thời từ nhiều thread. Vì vậy, resource được lưu trong field của servlet phải hỗ trợ concurrency hoặc được bảo vệ đúng cách. `destroy()` không nên giả định rằng các thao tác của ứng dụng đã tự động dừng chỉ vì container bắt đầu undeploy; cần phối hợp công việc đang chạy, đặc biệt với async request và task nền.

### 1.2. `Servlet.destroy()` và `ServletContextListener.contextDestroyed()` khác nhau

Hai callback này có phạm vi khác nhau:

| Callback | Phạm vi | Nên giải phóng |
|---|---|---|
| `Servlet.destroy()` | Một servlet instance | Executor, cache, client hoặc resource chỉ servlet đó tạo và sở hữu |
| `Filter.destroy()` | Một filter instance | Resource riêng của filter, ví dụ client hoặc buffer do filter tạo |
| `ServletContextListener.contextDestroyed()` | Toàn bộ web application/Context | Resource dùng chung giữa nhiều servlet/filter, scheduler và dịch vụ cấp ứng dụng |
| Lifecycle callback của framework | Bean hoặc application context do framework quản lý | Resource đã được framework đăng ký và quản lý vòng đời |

Theo Servlet specification, các listener nhận sự kiện context initialization trước khi filter/servlet được khởi tạo; sự kiện context destruction được gửi sau khi các filter và servlet của ứng dụng đã được destroy. Vì vậy, nếu một resource dùng chung cần tồn tại trong `Servlet.destroy()`, hãy tổ chức quyền sở hữu sao cho listener không đóng resource đó quá sớm. Một cách đơn giản là listener sở hữu resource dùng chung và chỉ đóng nó trong `contextDestroyed()`; servlet chỉ sử dụng resource, không tự đóng resource mà nó không sở hữu.

Các ví dụ mã Servlet trong bài dùng namespace `jakarta.servlet`, phù hợp Tomcat 10 trở lên. Với Tomcat 9, thay import Servlet API tương ứng bằng `javax.servlet`; các API Java SE như `java.sql`, `java.util.concurrent` và `java.io` vẫn giữ nguyên package.

### 1.3. Redeploy Context không đồng nghĩa JVM shutdown

Khi Tomcat redeploy một WAR, JVM thường vẫn tiếp tục chạy để phục vụ các ứng dụng khác. Shutdown hook của JVM không được gọi chỉ vì một Context bị dừng. Do đó, không đặt cleanup của web application vào `Runtime.addShutdownHook()` với kỳ vọng nó sẽ chạy khi redeploy.

Cleanup cần gắn với lifecycle của Servlet, Filter, Context hoặc framework. Shutdown hook của JVM phù hợp hơn với chương trình Java độc lập hoặc thành phần cấp tiến trình có vòng đời tương ứng. Nếu thư viện bên thứ ba đăng ký JVM shutdown hook, cần kiểm tra nó có API deregister/unregister khi web application dừng hay không.

## 2. Xác định quyền sở hữu tài nguyên

### 2.1. Ba loại tài nguyên

Trước khi gọi `close()`, `shutdown()` hoặc `unregister()`, cần xác định ứng dụng có thực sự sở hữu tài nguyên đó không.

| Loại | Ví dụ | Trách nhiệm khi Context dừng |
|---|---|---|
| Application-owned | Executor tự tạo, scheduler, HTTP client tự quản lý, file watcher, consumer tự tạo | Ứng dụng phải dừng và giải phóng |
| Container-managed | JNDI DataSource do Tomcat cấu hình, Tomcat Executor, resource do container cấp | Container quản lý lifecycle; ứng dụng không tự shutdown resource dùng chung |
| Borrowed/per-operation | JDBC `Connection`, `Statement`, `ResultSet`, stream mở trong một request | Đóng ngay khi thao tác kết thúc, thường bằng try-with-resources; không đợi tới `destroy()` |

Đóng nhầm một resource container-managed có thể làm hỏng các ứng dụng khác đang dùng chung resource. Ngược lại, không đóng resource application-owned có thể gây rò rỉ thread, socket hoặc classloader.

### 2.2. Nguyên tắc ownership

Áp dụng các nguyên tắc sau:

- Thành phần tạo resource chịu trách nhiệm xác định cách đóng resource.
- Thành phần mượn resource chỉ giải phóng phần nó mượn theo hợp đồng API.
- Resource dùng chung phải có một chủ sở hữu lifecycle rõ ràng.
- Không để hai component cùng nghĩ mình là chủ sở hữu và cùng đóng một resource.
- Nếu resource được inject từ framework/container, đọc hợp đồng quản lý vòng đời trước khi gọi `close()`.
- Khi chuyển quyền sở hữu, phải ghi rõ bên nào sẽ đóng và bên nào chỉ sử dụng.

Ví dụ: ứng dụng lấy `DataSource` từ JNDI do Tomcat quản lý. Ứng dụng đóng từng `Connection` sau khi dùng, nhưng không gọi `close()` trên DataSource container-managed khi servlet destroy. Nếu ứng dụng tự tạo pool HikariCP trong code, ứng dụng sở hữu pool và phải đóng pool đó khi Context dừng.

### 2.3. Thứ tự đóng resource

Nếu resource A phụ thuộc resource B, hãy đóng A trước B. Ví dụ, dừng consumer trước khi đóng connection mà consumer dùng; dừng scheduler trước khi đóng client mà các scheduled task gọi; chờ task kết thúc trước khi đóng pool.

Một trình tự thường dùng:

1. Đánh dấu ứng dụng đang shutdown để từ chối công việc mới.
2. Ngừng nhận message, lịch chạy và task mới.
3. Yêu cầu các task đang chạy hoàn tất hoặc hủy theo chính sách.
4. Đóng consumer, subscription và client phụ thuộc.
5. Đóng pool hoặc resource gốc do ứng dụng sở hữu.
6. Gỡ listener, MBean, hook và reference đăng ký ở phạm vi JVM.
7. Xóa context attribute hoặc cache giữ object không còn cần thiết.

Không đóng connection pool trong khi consumer hoặc worker vẫn có thể lấy connection mới từ pool đó.

## 3. Những tài nguyên cần được giải phóng

### 3.1. Thread, Executor và Scheduler

Thread do ứng dụng tạo là nguồn classloader leak phổ biến. Một thread có thể giữ reference tới class của WAR qua Runnable, context classloader, ThreadLocal hoặc static field. Nếu Context bị undeploy mà thread vẫn chạy, classloader cũ có thể không được garbage collector thu hồi.

Các tài nguyên cần rà soát:

- `ExecutorService` và `ScheduledExecutorService` do ứng dụng tạo.
- `Thread` hoặc `Timer` tự tạo.
- Scheduled task chạy định kỳ.
- Consumer loop dùng `while (running)`.
- Thread đang chờ queue, socket hoặc future.
- ThreadFactory đặt context classloader tới web application.

Với executor do ứng dụng sở hữu, gọi `shutdown()` để ngừng nhận task mới, chờ có giới hạn bằng `awaitTermination()`, rồi mới cân nhắc `shutdownNow()`. `shutdownNow()` chỉ gửi interrupt; task cần hợp tác với interrupt thì mới dừng được.

Không gọi `shutdown()` trên Executor do Tomcat hoặc một framework quản lý chung nếu ứng dụng chỉ được cấp quyền sử dụng. Hãy xác định resource được tạo ở đâu và lifecycle owner là ai.

### 3.2. JDBC Connection và DataSource

Đối với JDBC:

- Đóng `ResultSet`, `Statement` và `Connection` sau mỗi thao tác.
- Dùng try-with-resources để tránh bỏ quên connection khi exception xảy ra.
- Nếu DataSource/pool do ứng dụng tạo, đóng pool khi Context dừng.
- Nếu DataSource lấy từ JNDI và do Tomcat quản lý, không tự đóng pool container-managed.
- Không giữ một JDBC Connection trong static field hoặc dùng chung connection giữa nhiều request.

Ví dụ đóng tài nguyên theo request:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "select status from orders where id = ?")) {

    statement.setString(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            String status = resultSet.getString("status");
            // Xử lý kết quả
        }
    }
}
```

Với pooled DataSource, `Connection.close()` thường trả connection về pool; nó không nhất thiết đóng physical database socket. Đây vẫn là thao tác bắt buộc sau mỗi lần mượn connection.

### 3.3. HTTP client, socket và kết nối bên ngoài

Ứng dụng có thể tạo HTTP client, WebSocket client, LDAP context, SMTP transport, Redis client, message broker client hoặc socket trực tiếp. Tùy thư viện, cần gọi `close()`, `shutdown()`, `stop()` hoặc `disconnect()` theo đúng API.

Không suy đoán rằng mọi class có tên `Client` đều tự giải phóng khi không còn reference. Một client có thể sở hữu connection pool, selector thread, timer hoặc connection manager riêng. Đọc tài liệu thư viện để biết:

- Client có thread nền hay không.
- Client có thể được dùng chung giữa các request hay không.
- API đóng có đồng bộ chờ thread kết thúc không.
- Có timeout cho quá trình đóng hay không.
- Sau `close()`, có thể mở lại hay phải tạo instance mới.

Nếu client được tạo một lần cho toàn Context, đóng nó ở lifecycle Context. Nếu client được tạo cho từng request, đóng ngay sau request bằng try-with-resources khi API hỗ trợ.

### 3.4. Message consumer và subscription

Consumer của Kafka, JMS, AMQP hoặc message broker thường có thread nền và giữ kết nối mạng. Khi Context dừng:

1. Ngừng nhận message mới hoặc pause consumer.
2. Cho message đang xử lý hoàn tất trong thời gian giới hạn.
3. Commit/ack theo semantics của broker và nghiệp vụ.
4. Hủy polling loop hoặc worker.
5. Đóng consumer/client và giải phóng subscription.

Không ack message trước khi nghiệp vụ hoàn tất nếu điều đó có thể làm mất message khi process dừng. Ngược lại, nếu không ack và broker gửi lại, handler phải idempotent hoặc có cơ chế chống xử lý trùng.

Nếu một consumer được framework quản lý, dùng lifecycle của framework. Không đồng thời gọi close từ cả listener và framework bean nếu không có hợp đồng rõ ràng.

### 3.5. File watcher, scheduler và tài nguyên hệ điều hành

Các đối tượng như `WatchService`, file channel, stream, memory-mapped file, native handle và timer đều có thể giữ tài nguyên ngoài heap. Cần đóng chúng khi hoàn thành công việc hoặc khi Context dừng.

File watcher thường có một thread gọi `take()` hoặc `poll()`. Khi shutdown, đóng WatchService hoặc gửi tín hiệu dừng để thread thoát khỏi vòng lặp. Đừng chỉ đặt một boolean `running=false` nếu thread đang bị block trong thao tác không kiểm tra flag.

### 3.6. Listener, MBean, hook và ThreadLocal

Các đăng ký có phạm vi rộng hơn Context cần được gỡ bỏ:

- JMX MBean do ứng dụng đăng ký vào `MBeanServer`.
- JDBC driver do web application tự đăng ký.
- Logging appender/handler hoặc listener đăng ký toàn cục.
- JVM shutdown hook do thư viện đăng ký.
- Listener trên event bus, cache provider hoặc registry dùng chung.
- `ThreadLocal` lưu dữ liệu ứng dụng trên thread có vòng đời dài.

Với ThreadLocal trên request thread của Tomcat, phải gọi `remove()` trong `finally` của request xử lý. Không thể dựa vào `Servlet.destroy()` để xóa ThreadLocal trên mọi worker thread của Tomcat, vì các thread đó thuộc container và có thể được dùng cho ứng dụng khác sau đó.

## 4. Chọn đúng callback để giải phóng tài nguyên

### 4.1. Resource riêng của một servlet: `destroy()`

Nếu một resource chỉ phục vụ một servlet instance, servlet có thể tạo trong `init()` và đóng trong `destroy()`.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebServlet(urlPatterns = "/reports", loadOnStartup = 1)
public class ReportsServlet extends HttpServlet {
    private ExecutorService reportExecutor;

    @Override
    public void init() throws ServletException {
        reportExecutor = Executors.newFixedThreadPool(2);
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Xử lý request; nếu dùng executor thì phải giới hạn queue,
        // timeout và quản lý trạng thái request async phù hợp.
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Reports endpoint");
    }

    @Override
    public void destroy() {
        if (reportExecutor != null) {
            reportExecutor.shutdown();
            try {
                if (!reportExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                    reportExecutor.shutdownNow();
                }
            } catch (InterruptedException ex) {
                reportExecutor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
        super.destroy();
    }
}
```

Executor trong ví dụ thuộc riêng servlet này nên servlet có quyền shutdown. Nếu executor được chia sẻ cho nhiều servlet, chuyển ownership sang một thành phần cấp Context thay vì để từng servlet tự đóng cùng một pool.

### 4.2. Resource dùng chung: `ServletContextListener`

Một service dùng chung giữa nhiều servlet có thể được tạo trong `contextInitialized()` và đóng trong `contextDestroyed()`.

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationLifecycle implements ServletContextListener {
    private ApplicationResources resources;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        resources = ApplicationResources.create();
        context.setAttribute(ApplicationResources.class.getName(), resources);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (resources != null) {
            resources.close();
            event.getServletContext().removeAttribute(
                    ApplicationResources.class.getName());
            resources = null;
        }
    }
}
```

`ApplicationResources` là lớp do ứng dụng định nghĩa, sở hữu các resource dùng chung và cung cấp `close()` an toàn khi gọi lặp. Servlet lấy object này từ ServletContext để sử dụng nhưng không tự đóng nó. Nếu khởi tạo thất bại giữa chừng, factory `create()` cần tự đóng những resource đã tạo trước khi ném exception.

### 4.3. Ví dụ lớp quản lý resource có giới hạn thời gian

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ApplicationResources implements AutoCloseable {
    private final ExecutorService workers = Executors.newFixedThreadPool(4);
    private final ExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean closing = new AtomicBoolean(false);

    public static ApplicationResources create() {
        ApplicationResources resources = new ApplicationResources();
        try {
            // Khởi tạo các client, consumer hoặc scheduled task cần thiết.
            return resources;
        } catch (RuntimeException ex) {
            resources.close();
            throw ex;
        }
    }

    public boolean isClosing() {
        return closing.get();
    }

    @Override
    public void close() {
        if (!closing.compareAndSet(false, true)) {
            return;
        }

        // Ngừng scheduler trước để không phát sinh công việc mới.
        scheduler.shutdown();
        workers.shutdown();

        awaitOrInterrupt(scheduler, 5);
        awaitOrInterrupt(workers, 10);

        // Đóng các client/resource phụ thuộc sau khi worker đã dừng.
    }

    private static void awaitOrInterrupt(ExecutorService executor,
                                         long timeoutSeconds) {
        try {
            if (!executor.awaitTermination(timeoutSeconds, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    // Ghi nhận rằng executor chưa dừng; không chờ vô hạn.
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ minh họa một chủ sở hữu lifecycle. Trong ứng dụng thực tế, cần bổ sung việc từ chối task mới khi `isClosing()` là `true`, đóng consumer/client theo đúng thứ tự dependency và ghi log nếu executor không kết thúc. `shutdownNow()` không thể ép một đoạn code bỏ qua interrupt dừng lại; timeout cuối cùng chỉ giúp lifecycle không chờ vô hạn.

### 4.4. Khởi tạo thất bại cũng phải cleanup

Nếu `init()` hoặc `contextInitialized()` tạo được một số resource rồi bước tiếp theo thất bại, các resource đã tạo phải được đóng. Không chờ `destroy()` hoặc `contextDestroyed()` chạy để xử lý một quá trình khởi tạo chưa hoàn tất.

Một pattern an toàn là:

1. Tạo resource vào biến local.
2. Nếu bước tiếp theo thành công, chuyển resource vào field/owner.
3. Nếu có exception, đóng các resource local đã tạo theo thứ tự ngược.
4. Ném lỗi khởi tạo để container biết ứng dụng/servlet không sẵn sàng.

Không nuốt exception khởi tạo rồi để ứng dụng ở trạng thái nửa hoạt động. Nếu cleanup cũng lỗi, ghi nhận cả lỗi gốc và lỗi cleanup mà không làm lộ secret.

## 5. Cleanup khi request, async request và Context kết thúc

### 5.1. Tài nguyên theo request phải đóng ngay

Không giữ resource chỉ dùng cho một request tới tận `destroy()`. Những tài nguyên như JDBC connection, statement, result set, input stream và output stream nên được đóng ngay khi thao tác kết thúc.

```java
try (InputStream input = request.getInputStream()) {
    // Đọc request body và xử lý trong request hiện tại.
}
```

Với stream lấy từ Servlet API, hãy theo đúng hợp đồng của container và framework; không đóng response stream trước khi response hoàn tất. Với file hoặc stream do ứng dụng tự mở, dùng try-with-resources để bảo đảm đóng khi có exception.

### 5.2. Async request cần được theo dõi riêng

Khi Servlet gọi `startAsync()`, phương thức `service()` có thể trả về trong khi request vẫn còn ở trạng thái async. Task chạy trên executor riêng có thể tiếp tục tồn tại sau khi thread request ban đầu đã được giải phóng.

Vì vậy, khi Context dừng cần xem xét:

- Các `AsyncContext` còn hoạt động.
- Task tương ứng đang chạy hoặc đang nằm trong queue.
- `AsyncListener` để xử lý `onComplete`, `onTimeout`, `onError` và `onStartAsync`.
- Cách hủy task và ngăn worker ghi response sau khi request đã complete.
- Thời gian tối đa cho request async hoàn tất trước khi Context dừng.

Không giả định gọi `Servlet.destroy()` sẽ tự động hủy mọi task đã được submit. Ứng dụng cần có registry/cơ chế quản lý task nếu task sống lâu hơn phương thức Servlet ban đầu.

### 5.3. Không đóng resource khi vẫn còn request sử dụng

Nếu một resource dùng chung đang được request xử lý, đóng nó quá sớm có thể làm request thất bại. Thiết kế shutdown nên có trạng thái:

- `RUNNING`: nhận request và công việc mới.
- `DRAINING`: từ chối hoặc chuyển hướng công việc mới, chờ request/task hiện có hoàn tất trong thời gian giới hạn.
- `CLOSING`: đóng resource theo thứ tự dependency.
- `CLOSED`: không còn nhận công việc.

Các trạng thái này là mô hình ứng dụng, không phải enum bắt buộc của Servlet API. Với Tomcat, container quản lý lifecycle của request/servlet; ứng dụng vẫn cần phối hợp background task và tài nguyên do mình tạo.

### 5.4. Context shutdown không phải JVM shutdown

Khi Context bị dừng, ứng dụng cần hoàn tất cleanup dù JVM vẫn hoạt động. Vì thế:

- Không đợi JVM shutdown hook để đóng resource của WAR.
- Không gọi `System.exit()` từ servlet hoặc listener.
- Không kết thúc process Tomcat chỉ để dừng một ứng dụng.
- Không tạo thread không daemon mới trong lúc cleanup.
- Không dùng `Thread.sleep()` dài để hy vọng các task tự kết thúc.

## 6. Tránh classloader leak và thread leak

### 6.1. Vì sao resource có thể giữ classloader cũ?

Tomcat thường tạo web application classloader riêng cho mỗi Context. Khi redeploy, classloader cũ chỉ có thể được garbage collector thu hồi khi không còn reference tới class/object do classloader đó nạp.

Các reference có thể thoát khỏi phạm vi Context:

- Thread nền còn chạy và có context classloader trỏ tới WAR cũ.
- `ThreadLocal` trên thread của container còn giữ object của WAR.
- Static registry của thư viện chung giữ callback/listener từ WAR.
- JVM shutdown hook giữ Runnable/class của WAR.
- MBean đăng ký toàn cục giữ instance của ứng dụng.
- JDBC driver do webapp classloader nạp vẫn được DriverManager giữ.
- Timer, scheduler, cache hoặc event bus giữ task/subscriber của WAR.

### 6.2. Dừng thread đúng cách

Không dùng `Thread.stop()` để ép thread kết thúc. Phương pháp này không an toàn vì có thể dừng thread giữa lúc cập nhật trạng thái dùng chung.

Nên dùng:

- `ExecutorService.shutdown()` để ngừng nhận task mới.
- `Future.cancel(true)` hoặc interrupt khi task hỗ trợ cancellation.
- Cờ trạng thái `volatile`/atomic để vòng lặp nền nhận biết shutdown.
- Timeout cho blocking call và API close để đánh thức thread đang chờ.
- `awaitTermination()` có giới hạn.
- Đóng resource làm thread thoát khỏi blocking operation khi API quy định.

Ví dụ vòng lặp consumer:

```java
private final AtomicBoolean running = new AtomicBoolean(true);

public void runConsumer() {
    while (running.get() && !Thread.currentThread().isInterrupted()) {
        Message message = consumer.poll(Duration.ofMillis(500));
        if (message != null) {
            process(message);
        }
    }
}

public void stopConsumer() {
    running.set(false);
    consumer.wakeup(); // Chỉ dùng nếu API consumer hỗ trợ wakeup.
}
```

`consumer.wakeup()` là ví dụ phụ thuộc API cụ thể, không phải phương thức chung của mọi message client. Hãy dùng API dừng/interrupt phù hợp với thư viện thực tế.

### 6.3. ThreadLocal phải được xóa theo request

Thread của Tomcat được tái sử dụng cho request khác và có thể sống lâu hơn web application. Nếu ứng dụng đặt object vào ThreadLocal nhưng không gọi `remove()`, thread pool có thể giữ object và classloader của WAR sau redeploy.

```java
private static final ThreadLocal<UserContext> CURRENT_USER =
        new ThreadLocal<>();

public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {
    try {
        CURRENT_USER.set(resolveUser(request));
        chain.doFilter(request, response);
    } finally {
        CURRENT_USER.remove();
    }
}
```

Việc xóa trong `finally` bảo đảm cleanup ngay cả khi Filter hoặc Servlet ném exception. Không dùng `destroy()` để cố truy cập và xóa ThreadLocal trên tất cả thread của Tomcat; ứng dụng không sở hữu thread pool của container.

### 6.4. JDBC driver và MBean

Nếu ứng dụng tự đăng ký JDBC driver, cần gỡ đăng ký driver do chính ứng dụng đăng ký khi Context dừng. Không deregister driver dùng chung do container hoặc một ứng dụng khác sở hữu.

Tương tự, nếu ứng dụng đăng ký MBean vào `MBeanServer` cấp JVM, cần unregister đúng ObjectName trong lifecycle cleanup. Đặt tên MBean có namespace theo ứng dụng/context để tránh xung đột giữa các lần redeploy.

Tomcat có các biện pháp phát hiện một số memory leak phổ biến khi ứng dụng bị stop/reload, nhưng warning của container không thay thế cleanup đúng trong code. Cần xem log redeploy và theo dõi số classloader, thread và heap sau nhiều lần deploy liên tiếp.

## 7. Resource do Tomcat hoặc framework quản lý

### 7.1. Không shutdown tài nguyên của container

Một số tài nguyên được Tomcat cung cấp qua JNDI hoặc cấu hình cấp server. Ứng dụng chỉ được quyền sử dụng, không sở hữu lifecycle. Ví dụ:

- JNDI DataSource được khai báo trong Context hoặc GlobalNamingResources.
- Executor được khai báo trong `server.xml` và gắn vào Connector.
- Realm hoặc resource do container quản lý.
- Logger/handler do Tomcat quản lý.

Ứng dụng cần giải phóng handle được mượn, chẳng hạn JDBC Connection, nhưng không dừng pool dùng chung. Nếu nhiều Context dùng chung một resource, việc một Context tự đóng resource có thể làm ứng dụng khác lỗi.

### 7.2. Framework quản lý lifecycle bean

Với Spring hoặc framework tương tự, bean có thể được tạo và destroy theo application context. Nếu một bean sở hữu executor hoặc client, khai báo lifecycle destroy method hoặc implement interface lifecycle phù hợp với framework.

Không đóng cùng một bean ở cả `ServletContextListener` và framework callback nếu không có cơ chế idempotent và phân định owner. Chọn một nơi duy nhất chịu trách nhiệm đóng resource; các thành phần khác chỉ gọi service.

Ví dụ với Spring, một bean có thể dùng `@PreDestroy` để đóng resource do bean sở hữu. Cách dùng cụ thể phụ thuộc phiên bản Spring và cấu hình Jakarta/Javax annotation API. Không giả định mọi annotation lifecycle đều có sẵn nếu dependency chưa được khai báo.

### 7.3. Tách resource theo phạm vi

Một hệ thống có thể có nhiều phạm vi:

| Phạm vi | Ví dụ | Lifecycle phù hợp |
|---|---|---|
| Mỗi request | JDBC Connection, file stream | `try-with-resources`, `finally` |
| Một servlet | Bộ đệm hoặc executor chỉ phục vụ servlet đó | `init()` / `destroy()` |
| Một web application | Shared service, scheduler, consumer | `ServletContextListener` hoặc framework context |
| Toàn Tomcat instance | Executor dùng chung, JNDI resource cấp server | Cấu hình và lifecycle của Tomcat/service manager |
| Toàn JVM hoặc process | MBean server, hook, registry dùng chung | Chủ sở hữu cấp process; webapp phải deregister phần nó đăng ký |

## 8. Thiết kế cleanup an toàn

### 8.1. Cleanup phải idempotent

Một phương thức `close()` nên an toàn nếu được gọi nhiều lần, đặc biệt khi có nhiều đường dừng: lỗi khởi tạo, undeploy, timeout và framework callback.

Có thể dùng `AtomicBoolean` để bảo đảm chỉ một thread thực hiện cleanup. Không dùng boolean không đồng bộ nếu nhiều thread có thể cùng gọi `close()`.

### 8.2. Cleanup phải có giới hạn thời gian

Không chờ vô hạn trong `destroy()` hoặc `contextDestroyed()`. Một resource bên ngoài có thể không phản hồi; nếu callback cleanup treo, redeploy hoặc shutdown Tomcat cũng có thể bị chậm.

Nên:

- Đặt timeout cho từng bước chờ.
- Ghi log resource nào chưa dừng và thời gian đã chờ.
- Yêu cầu interrupt/cancel khi hết hạn nếu API hỗ trợ.
- Không tiếp tục đóng dependency nền khi worker vẫn còn sử dụng nó, trừ khi có chính sách cưỡng bức rõ ràng.
- Đảm bảo cleanup không chờ chính thread đang gọi cleanup.

### 8.3. Xử lý exception khi đóng nhiều resource

Nếu có nhiều resource, một lỗi đóng không nên ngăn các resource còn lại được đóng. Có thể đóng từng resource trong `try/catch`, ghi nhận lỗi và tiếp tục. Nếu dùng try-with-resources, Java hỗ trợ suppressed exceptions để giữ lỗi phát sinh trong quá trình close.

Ví dụ:

```java
List<AutoCloseable> resources = List.of(
        messageConsumer,
        externalClient,
        localCache);

for (AutoCloseable resource : resources) {
    try {
        resource.close();
    } catch (Exception ex) {
        logger.warn("Could not close application resource: {}",
                resource.getClass().getName(), ex);
    }
}
```

Danh sách cần được sắp xếp theo thứ tự dependency: consumer/worker trước client hoặc pool mà nó sử dụng. Ví dụ trên chỉ minh họa cách tiếp tục cleanup; trong code thực tế cần dùng logger phù hợp và không log dữ liệu nhạy cảm.

### 8.4. Không làm những việc sau trong destroy

- Không gọi `System.exit()` hoặc `Runtime.halt()`.
- Không dùng `Thread.stop()`.
- Không chờ vô hạn bằng `join()` hoặc `awaitTermination()`.
- Không tạo thêm thread không daemon để tiếp tục công việc sau khi Context dừng.
- Không gọi network API không có timeout.
- Không đóng resource container-managed hoặc resource do ứng dụng khác sở hữu.
- Không log token, password, session cookie hoặc private key.
- Không giả định request async và background task đã tự dừng khi `destroy()` được gọi.

## 9. Chẩn đoán khi redeploy bị treo hoặc rò rỉ tài nguyên

### 9.1. Dấu hiệu nhận biết

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| Tomcat cảnh báo thread của web application chưa dừng | Thread do ứng dụng hoặc thư viện tạo vẫn chạy |
| Heap tăng sau mỗi lần redeploy | Classloader cũ còn reference từ static cache, ThreadLocal, MBean hoặc hook |
| Số thread tăng liên tục | Executor/scheduler không shutdown hoặc tạo thread mới sau mỗi lần khởi tạo |
| Port vẫn bị chiếm sau redeploy | Socket/server do ứng dụng tự tạo chưa đóng |
| JDBC driver cảnh báo memory leak | Driver do webapp đăng ký chưa deregister |
| Context stop lâu | `destroy()` hoặc listener chờ network/task không có timeout |
| Request lỗi sau khi stop/redeploy | Resource dùng chung bị đóng khi request khác còn sử dụng |
| Task tiếp tục ghi log sau khi ứng dụng đã undeploy | Background worker chưa dừng hoặc callback còn được đăng ký |

### 9.2. Đọc log Tomcat

Khi Context dừng, kiểm tra log để tìm:

- Thông báo gọi `destroy()` và `contextDestroyed()`.
- Warning về thread không dừng.
- Warning về JDBC driver hoặc MBean còn đăng ký.
- Exception trong `close()`, `shutdown()` hoặc framework lifecycle callback.
- Log cho biết Context dừng thành công hay vẫn còn trạng thái hoạt động.

Không chỉ kiểm tra log ngay sau một lần redeploy. Một leak có thể chỉ lộ ra sau nhiều chu kỳ deploy/undeploy.

### 9.3. Kiểm tra thread dump

Khi Tomcat không dừng hoặc số thread tăng bất thường, lấy thread dump:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Tìm thread có tên của ứng dụng, executor, scheduler, consumer hoặc thư viện ngoài. Xem stack trace để xác định thread đang chờ queue, socket, JDBC, lock hay `Thread.sleep()`.

Kiểm tra context classloader của thread nếu có công cụ quan sát phù hợp. Thread có tên của WAR cũ hoặc stack trace trỏ tới classloader cũ sau redeploy là dấu hiệu cần điều tra.

### 9.4. Kiểm tra heap và classloader

Nếu nghi ngờ classloader leak:

1. Chụp heap dump ở thời điểm có nhiều classloader cũ.
2. Tìm instance `WebappClassLoader` hoặc classloader tương ứng với Context cũ.
3. Xem path tới GC root đang giữ classloader.
4. Kiểm tra thread, ThreadLocal, static map, MBean, JDBC driver, shutdown hook và cache.
5. Sửa lifecycle cleanup và lặp lại nhiều lần redeploy để xác nhận số classloader cũ không tiếp tục tăng.

Heap dump có thể chứa dữ liệu người dùng, token hoặc thông tin nhạy cảm. Bảo vệ file dump, giới hạn quyền truy cập và xóa theo chính sách dữ liệu của tổ chức.

## 10. Thực hành: quản lý resource của một web application

Giả sử ứng dụng `orders` có các thành phần:

- Một `ScheduledExecutorService` chạy công việc đồng bộ cache.
- Một consumer nhận sự kiện từ message broker.
- Một JNDI DataSource do Tomcat quản lý.
- Một HTTP client dùng chung cho các request.
- Một MBean cung cấp số liệu ứng dụng.

**Bước 1 — Lập inventory và ownership.** Ghi rõ scheduler, consumer, HTTP client và MBean do ứng dụng sở hữu; DataSource là container-managed. Xác định ai tạo, ai sử dụng và API đóng tương ứng.

**Bước 2 — Chọn lifecycle owner.** Dùng `ServletContextListener` hoặc framework application context để sở hữu scheduler, consumer, HTTP client và MBean. Servlet chỉ nhận service từ context và không tự đóng resource dùng chung.

**Bước 3 — Khởi tạo có rollback.** Tạo resource theo thứ tự dependency. Nếu khởi tạo consumer hoặc MBean thất bại, đóng những resource đã tạo trước đó và báo lỗi khởi tạo rõ ràng.

**Bước 4 — Xử lý request.** Mỗi request lấy JDBC Connection từ JNDI DataSource, dùng try-with-resources để đóng connection/statement/result set. Không đóng DataSource.

**Bước 5 — Bắt đầu shutdown.** Đánh dấu Context đang dừng, ngừng scheduler phát task mới, pause consumer và từ chối task mới.

**Bước 6 — Chờ công việc đang chạy.** Cho consumer hoàn tất message đang xử lý trong giới hạn. Dừng executor có timeout; nếu quá hạn, yêu cầu interrupt/cancel theo API của resource.

**Bước 7 — Đóng resource.** Đóng consumer trước, chờ worker dừng, đóng HTTP client và các resource do ứng dụng sở hữu; unregister MBean và listener. Không shutdown JNDI DataSource của Tomcat.

**Bước 8 — Kiểm tra sau redeploy.** Redeploy ứng dụng nhiều lần trên môi trường thử nghiệm. Theo dõi thread count, warning trong log, số MBean, số classloader và heap để xác nhận không tăng bất thường.

## 11. Checklist trước khi phát hành ứng dụng

Trước khi đưa WAR vào production, hãy xác minh:

- Mỗi resource có owner rõ ràng.
- Resource theo request được đóng ngay trong request.
- Resource riêng servlet được đóng trong `destroy()`.
- Resource dùng chung được đóng ở lifecycle cấp Context/framework.
- Executor và scheduler có bounded queue, shutdown và timeout.
- Background worker có cơ chế stop/cancel và không giữ classloader cũ.
- AsyncContext/task đang chạy được theo dõi và kết thúc có kiểm soát.
- JDBC Connection được đóng; DataSource container-managed không bị ứng dụng shutdown.
- HTTP client, consumer, socket, file watcher và subscription được đóng theo API.
- ThreadLocal được remove trong `finally` của request.
- MBean, JDBC driver, hook và listener do ứng dụng đăng ký được deregister.
- Cleanup idempotent, tiếp tục xử lý khi một resource đóng lỗi và không chờ vô hạn.
- Log cleanup không chứa secret hoặc dữ liệu nhạy cảm.
- Thử nghiệm stop/redeploy nhiều lần không làm thread count, heap hoặc classloader tăng bất thường.

## 12. Những điểm cần nhớ

- `Servlet.destroy()` dành cho resource do servlet instance sở hữu; `ServletContextListener.contextDestroyed()` dành cho resource dùng chung của web application.
- Tomcat redeploy Context không làm JVM shutdown; không dùng JVM shutdown hook làm cơ chế cleanup chính cho WAR.
- Phân biệt application-owned, container-managed và borrowed resource trước khi gọi `close()` hoặc `shutdown()`.
- Đóng JDBC Connection/Statement/ResultSet theo từng thao tác; không đóng JNDI DataSource do Tomcat quản lý.
- Dừng executor, scheduler, consumer, watcher, socket và client theo thứ tự dependency, với timeout hữu hạn.
- Async request và background task có thể còn sống sau khi phương thức Servlet ban đầu trả về; cần quản lý chúng riêng.
- ThreadLocal trên request thread phải được remove trong `finally`; không đợi `destroy()` để xóa ThreadLocal của thread container.
- Gỡ MBean, JDBC driver, listener và shutdown hook do ứng dụng đăng ký để tránh giữ classloader cũ.
- Cleanup phải idempotent, có timeout, xử lý exception và không làm lộ dữ liệu nhạy cảm.
- Kiểm tra log, thread dump và heap sau nhiều lần redeploy để phát hiện leak.

## Tài liệu tham chiếu chính thức

- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Jakarta Servlet API — Servlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servlet)
- [Jakarta Servlet API — ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener)
- [Jakarta Servlet API — AsyncListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynclistener)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — JMX Remote Lifecycle and Monitoring](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Java SE — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE — ThreadLocal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html)
