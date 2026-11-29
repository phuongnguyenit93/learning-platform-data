# Luồng nền, ThreadLocal và thư viện không dọn tài nguyên

Một ứng dụng web Java chạy trong **Apache Tomcat** có thể được redeploy mà không cần khởi động lại toàn bộ JVM. Tomcat ngừng Context cũ, rồi tạo một WebappClassLoader mới cho WAR vừa triển khai. Về lý thuyết, khi không còn tham chiếu tới code, object và tài nguyên của WAR cũ, garbage collector (GC) có thể thu hồi chúng. Trong thực tế, một **background thread** chưa dừng, giá trị **ThreadLocal** trên worker thread, một **JDBC driver**, MBean hoặc một callback trong thư viện dùng chung có thể giữ tham chiếu tới **WebappClassLoader cũ**.

Sau vài lần redeploy, dịch vụ vẫn trả HTTP 200 nhưng Metaspace, heap, native memory, số thread, file descriptors hoặc DB connections tăng dần. Đáng lo hơn, một job thuộc bản WAR cũ có thể vẫn chạy và tiếp tục ghi dữ liệu bằng logic đã lỗi thời. Đây là loại sự cố mà chỉ tăng `-Xmx` hoặc restart JVM định kỳ thường không giải quyết tận gốc.

Bài này tập trung vào ba nguồn gây giữ tài nguyên phổ biến trong vòng đời servlet container: **luồng nền và Executor**, **ThreadLocal/MDC/TCCL**, và **thư viện đăng ký hoặc tạo resource mà không cleanup**. Mục tiêu là hiểu **GC root nào đang giữ object**, xác định **ai sở hữu resource**, cài đặt đúng **startup/shutdown lifecycle**, và kiểm chứng rằng một WAR có thể dừng, redeploy mà không để lại code hoặc dữ liệu của phiên bản cũ.

> Các ví dụ Servlet dùng `jakarta.servlet.*` (phù hợp Tomcat 10+). Với Tomcat 9 dùng `javax.servlet.*`. Chi tiết leak detection/cleanup của Tomcat và API đóng tài nguyên có thể thay đổi theo Tomcat, JDK và thư viện; luôn đối chiếu phiên bản đang chạy khi áp dụng production.

## 1. GC hoạt động đúng nhưng classloader vẫn bị giữ

Java GC thu hồi object **không còn reachable từ GC roots**. Nếu một object không còn được ứng dụng cần đến nhưng vẫn reachable qua một live thread, static registry ở classloader cha, JNI reference hay cấu trúc quản lý của JVM, GC không thể tùy ý giải phóng object đó.

Với Tomcat, tình huống điển hình:

1. WAR bản A được deploy với WebappClassLoader A.
2. Khi khởi tạo, A tạo scheduler, listener hoặc đăng ký callback vào một registry sống cùng JVM.
3. A bị undeploy; Tomcat cố stop Context A rồi deploy bản B.
4. Thread/callback chưa dừng vẫn giữ object/class do WebappClassLoader A nạp.
5. GC nhìn thấy A vẫn reachable từ GC root và không thu hồi loader đó.
6. Qua nhiều lần redeploy, B, C, D… xuất hiện nhưng một số loader cũ vẫn còn.

~~~mermaid
flowchart TD
    ROOT[GC root: live Thread hoặc registry JVM] --> REF[Reference còn sống]
    REF --> OBJ[Object từ WAR A]
    OBJ --> CLS[Class do WebappClassLoader A nạp]
    CLS --> OLD[Old WebappClassLoader A]
    OLD --> META[Classes, metadata và object graph]
    NEW[New WebappClassLoader B] -.-> |Không tự xoá được reference A| OLD
~~~

**Static field trong một class của WAR không tự nó gây leak vĩnh viễn**: nếu cả WebappClassLoader lẫn các class của nó đều không còn reachable, graph tương ứng có thể được thu hồi. Rò rỉ thường xảy ra khi **một đối tượng có vòng đời dài hơn WAR** giữ reference quay ngược vào class/object của WAR.

### 1.1. Phân biệt các triệu chứng

| Dạng | Ví dụ | Dấu hiệu |
|---|---|---|
| Heap object retention | `ThreadLocal` giữ request object, cache không xoá entry | Heap live set tăng sau GC |
| Classloader/Metaspace retention | Background thread giữ class của WAR cũ | Nhiều old WebappClassLoader, Metaspace tăng |
| Native/thread leak | Threads, direct buffers, socket handles không được đóng | Thread count, RSS, file descriptors tăng |
| External resource leak | JDBC pool, HTTP client, queue consumer vẫn kết nối | DB sessions hoặc external connections không giảm |
| Logical stale worker | Job bản cũ vẫn chạy sau redeploy | Trùng nhiệm vụ, data bị ghi bởi code lỗi thời |

Một sự cố có thể đồng thời gồm nhiều dạng. Ví dụ một scheduler không dừng vừa giữ loader A, vừa giữ HTTP client với connection manager và queue of scheduled tasks.

## 2. Vòng đời Context và thời điểm cleanup

Mốc hoạt động đơn giản:

~~~mermaid
sequenceDiagram
    participant T as Tomcat JVM
    participant A as Webapp Context A
    participant R as App-owned Scheduler/SDK
    participant B as Webapp Context B
    T->>A: Deploy WAR A
    A->>R: Create and register resources
    T->>A: Stop/undeploy
    A->>R: Cancel, close, unregister, await
    Note over R: Nếu chưa cleanup, reference A còn sống
    T->>B: Deploy WAR B
    B->>R: Resource mới có thể trùng với A
~~~

Tomcat gọi các lifecycle hooks theo quy tắc Servlet/Context, bao gồm `ServletContextListener.contextDestroyed()` khi Context dừng. Ngoài ra, framework như Spring có bean destroy hooks riêng. Không thể phó mặc mọi cleanup cho container: Tomcat không biết semantics của một custom job, SDK cloud, message consumer hoặc file watcher do ứng dụng khởi tạo.

| Resource | Owner thường gặp | Cách kết thúc |
|---|---|---|
| `ScheduledExecutorService` do WAR tạo | Webapp | Cancel future, shutdown, await termination |
| `ThreadLocal` cho request | Code đặt giá trị/Filter/Callback | `remove()` trong `finally` trên chính thread |
| JNDI `DataSource` do Tomcat quản lý | Tomcat Context/factory | Container stop resource; app vẫn phải trả `Connection` |
| Connection pool do WAR tự tạo | Application/DI container | Close pool ở bean destroy/Context stop |
| SDK HTTP/gRPC/queue consumer | Component tạo SDK | Close/dispose/shutdown theo API library |
| WatchService/Timer/metrics exporter | Application | Dừng task, close resource, unregister |
| MBean/listener trong JVM registry | Component đăng ký | Unregister chính registration đã tạo |
| Tomcat Connector hoặc shared Executor | Server/Tomcat | Không được WAR tự shutdown tài nguyên dùng chung |

Nguyên tắc: **ai tạo hoặc đăng ký resource phải có cách đóng/unregister tương ứng và phải chứng minh cleanup hoạt động**. Không gọi shutdown trên resource của WAR khác hoặc của Tomcat toàn server.

### 2.1. Cleanup cũng là hành vi nghiệp vụ

Ngừng một job có thể ảnh hưởng task đang xử lý: queue message chưa ack, thanh toán đang gửi tới provider, transaction chưa commit hoặc file chưa upload xong. Vì vậy, shutdown cần có **quiesce** (ngừng nhận việc mới), cancellation/deadline, cơ chế hoàn tất/khôi phục và idempotency. Không dừng đột ngột mọi thread rồi giả định dữ liệu vẫn nhất quán.

## 3. Vì sao một background thread giữ WebappClassLoader?

Một live `Thread` có thể giữ loader cũ qua nhiều đường:

- `Thread.contextClassLoader` (TCCL) được kế thừa hoặc đặt thành WebappClassLoader A.
- `Runnable`/`Callable` target là object có class nằm trong WAR A.
- Delayed task queue giữ lambda/method reference capture bean hoặc service của A.
- `ThreadLocalMap` giữ value là object từ WAR A.
- Thread đang chạy stack frames chứa code của A hoặc callbacks vào thư viện A.

~~~text
GC Root
  -> Live Thread "orders-refresh-1"
       -> contextClassLoader: WebappClassLoader(A)
       -> Runnable target: OrdersRefreshJob (loaded by A)
       -> OrdersService -> HTTP client -> active sockets
       -> ThreadLocalMap -> RequestContext from A
~~~

**Chỉ đổi TCCL về system classloader không đủ** nếu `Runnable` hoặc thread-local value vẫn giữ class của A. Ngược lại, đổi TCCL tùy tiện có thể khiến ServiceLoader, JDBC, JNDI hoặc provider discovery không tìm được class/resource của ứng dụng.

### 3.1. Thread Context ClassLoader

Nhiều Java framework dùng TCCL để tìm SPI provider và resource:

~~~java
ClassLoader current =
    Thread.currentThread().getContextClassLoader();
System.out.println(current);
~~~

Nếu một thread được tạo khi thread cha đang có TCCL của WAR, nó có thể kế thừa context classloader đó theo cơ chế Thread/ThreadFactory. Một thread vẫn chạy sau undeploy có thể giữ old loader, kể cả khi business logic không còn gửi request.

**TCCL không phải cơ chế ownership.** Giải pháp bền vững là kết thúc task, giải phóng callback/resource và đợi thread dừng. Chỉ điều chỉnh TCCL nếu có lý do rõ, kèm kiểm thử chức năng discovery của thư viện.

## 4. Các kiểu background task dễ rò rỉ

### 4.1. Tạo `Thread` không có điểm dừng

Ví dụ không nên sử dụng:

~~~java
new Thread(() -> {
    while (true) {
        pollQueue();            // Có thể block vô hạn.
        refreshCache();
    }
}, "orders-background").start();
~~~

Đoạn này không có reference để stop, không có deadline, vòng lặp không kiểm tra interrupt và có thể giữ bean của WAR. Sau mỗi redeploy có thể xuất hiện thêm một worker cũ. Nếu `pollQueue()` throw exception rồi code retry liên tục, nó còn có thể đẩy CPU/log rate tăng cao.

`setDaemon(true)` **không** khiến thread tự kết thúc khi Context undeploy; daemon chỉ tác động quy tắc JVM có thể thoát khi không còn non-daemon threads. Cả daemon lẫn non-daemon thread đều có thể giữ classloader và resource.

### 4.2. `Timer`, `ScheduledExecutorService` và task queue

Một `Timer` có thread riêng; nếu không gọi `cancel()`, timer vẫn có thể chạy sau deploy. Với `ScheduledExecutorService`:

- Giữ reference tới `ScheduledFuture<?>` để hủy.
- Không để scheduled task dùng vô hạn tài nguyên hoặc chạy chồng nhau ngoài ý muốn.
- Khi stop, ngừng nhận việc mới, cancel task và shutdown executor.
- Đợi kết thúc trong thời gian **hữu hạn**; ghi lỗi nếu task không dừng.
- Đảm bảo I/O trong task có timeout và hỗ trợ đóng/cancel.
- Với `ScheduledThreadPoolExecutor`, `setRemoveOnCancelPolicy(true)` có thể giúp loại cancelled delayed tasks khỏi queue sớm hơn.

Gọi `shutdownNow()` chỉ gửi interrupt và trả queued tasks; **không bảo đảm** một task đang block trong driver, socket, native code hoặc lock sẽ ngừng. Lập trình phải hợp tác với cancellation.

### 4.3. `CompletableFuture` và common pool

~~~java
CompletableFuture.runAsync(() -> performBackgroundWork());
~~~

Nếu không truyền Executor, các thao tác async tương ứng thường chạy qua `ForkJoinPool.commonPool()` theo quy tắc JDK; pool này sống cùng JVM, không thuộc lifecycle của WAR. Một task/callback giữ bean, TCCL hoặc object của deployment cũ cho tới khi hoàn tất có thể giữ loader cũ.

Với công việc của webapp, dùng Executor có owner, giới hạn queue/concurrency và shutdown rõ. Nếu job phải tồn tại sau redeploy, nên chuyển thành durable job/queue ở một service có lifecycle độc lập, thay vì dựa vào common pool vô hạn.

### 4.4. Thư viện tự tạo threads

Một ứng dụng có thể rò thread dù không tự gọi `new Thread()`. Ví dụ:

- HTTP client connection pool/reaper, Netty/gRPC event loops.
- Kafka/RabbitMQ consumers, scheduler, cache refresher.
- File watcher, async logging appenders.
- Metrics/tracing SDK exporters và background flush.
- JDBC driver cleanup/housekeeping.

Cách đóng có thể là `close()`, `shutdown()`, `dispose()` hoặc dừng một container riêng tùy **phiên bản thư viện**. Không giả định mọi SDK có API cleanup giống nhau.

## 5. ThreadLocal: khi dữ liệu request sống lâu hơn request

`ThreadLocal<T>` lưu giá trị riêng cho từng **thread**, không tự gắn với vòng đời của một HTTP request. Tomcat dùng lại worker threads cho nhiều request; nếu một request gọi `set()` nhưng không `remove()`, value có thể còn tồn tại khi worker được tái sử dụng.

Ví dụ sai:

~~~java
public final class CurrentUser {
    public static final ThreadLocal<String> ID = new ThreadLocal<>();
}

// Request A chạy trên worker 7:
CurrentUser.ID.set("alice");
processOrder();
// Thiếu CurrentUser.ID.remove() trước khi worker xử lý request B.
~~~

Hậu quả gồm:

1. Request B có thể lấy nhầm ngữ cảnh user/tenant A, dẫn tới sai audit hoặc lộ dữ liệu.
2. Large object/session/context vẫn reachable trong map của thread, làm heap không được giải phóng sớm.
3. Nếu Tomcat worker sống qua redeploy và value thuộc WAR cũ, nó có thể giữ WebappClassLoader cũ.

### 5.1. Weak key không có nghĩa weak value

Ở HotSpot implementation, `ThreadLocalMap.Entry` dùng weak reference tới key `ThreadLocal`, nhưng value được giữ bằng **strong reference** cho tới khi entry được dọn theo cơ chế của map.

~~~mermaid
flowchart TD
    T[GC Root: Tomcat worker Thread] --> M[Thread.threadLocals]
    M --> E[ThreadLocalMap.Entry]
    E -.->|Weak| K[ThreadLocal key]
    E -->|Strong| V[Context object loaded by WAR A]
    V --> L[Old WebappClassLoader A]
~~~

Ngay cả khi key đã bị GC và trở thành stale, value có thể chưa được thu hồi ngay nếu map chưa quét/expunge entry. Đánh dấu key `static final` cũng không phải biện pháp thay cleanup. `remove()` tác động **chỉ tới thread đang gọi nó**, không phải toàn bộ threads trong JVM.

### 5.2. Dùng `try/finally` đúng cách

~~~java
public final class RequestActor {
    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    public static void withActor(String actorId, Runnable work) {
        String previous = CURRENT.get();
        try {
            CURRENT.set(actorId);
            work.run();
        } finally {
            // Bảo toàn scope lồng nhau nếu có.
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }

    private RequestActor() {}
}
~~~

Trong Filter và callback thông thường, áp dụng `set()` trước xử lý rồi `remove()` trong `finally`. Với scope lồng nhau, cần cân nhắc khôi phục previous value như ví dụ. Đừng lưu `HttpServletRequest`, `HttpSession`, JDBC `Connection`, nguyên security principal graph hoặc input body trong ThreadLocal nếu chỉ cần một correlation ID nhỏ.

### 5.3. `InheritableThreadLocal` không phải công cụ truyền request context

`InheritableThreadLocal` có thể truyền một giá trị lúc **child thread được tạo**; nó không tự cập nhật an toàn theo request khi dùng thread pool. Thread được tạo dưới request A rồi xử lý request B vẫn có thể mang data cũ. Đây là rủi ro bảo mật với MDC, tenant ID và security context.

Đừng bật InheritableThreadLocal chỉ để “chữa mất request ID trong async”. Hãy truyền context có chủ đích sang task và dọn nó tại thread thực thi.

## 6. MDC, logging context và security context

SLF4J MDC, Log4j ThreadContext và một số security framework context có tính chất gắn với thread. Nếu không cleanup, log request sau có thể mang request ID/tenant của người khác.

Ví dụ Filter Jakarta Servlet dùng SLF4J:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.slf4j.MDC;
import java.io.IOException;

public final class CorrelationFilter implements Filter {
    @Override
    public void doFilter(ServletRequest req, ServletResponse resp,
                         FilterChain chain)
            throws IOException, ServletException {
        // Thực tế lấy ID do trusted edge tạo/chuẩn hóa.
        String requestId = resolveRequestId(req);
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(req, resp);
        }
    }

    private String resolveRequestId(ServletRequest req) {
        // Chỉ minh họa cleanup, không phải logic trust boundary hoàn chỉnh.
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Khi dùng Tomcat 9, imports thuộc `javax.servlet.*`. `MDC.putCloseable` dọn key tương ứng khi rời scope nhưng không tự kiểm soát các ThreadLocal của thư viện khác.

**Không đợi tới `contextDestroyed()` mới gọi remove.** Listener destroy có thể chạy trên một thread khác; `remove()` lúc đó chỉ dọn map của lifecycle thread, không dọn các worker threads từng xử lý request. Cleanup phải nằm ở đúng code path dùng value.

## 7. Async và Executor: đặt/dọn context tại thread thực thi

MDC và ThreadLocal không tự truyền đáng tin khi request tạo `CompletableFuture`, executor task, timer callback, async Servlet hoặc HTTP client callback.

~~~text
Tomcat worker A:
  Filter set requestId=R1
  Service submit async task
  Filter finally -> remove MDC trên worker A

Executor worker B:
  Chạy task và không mặc nhiên có requestId R1
~~~

Một pattern là capture dữ liệu immutable **cần thiết**, không capture cả Servlet request:

~~~java
String correlationId = obtainRequestId(request);
executor.execute(() -> {
    try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", correlationId)) {
        handleAsyncOperation();
    }
});
~~~

Với nested tasks hoặc MDC nhiều key, cần chính sách copy/restore context phù hợp, không để lại stale values trên worker của executor. `DispatcherType.ASYNC` cho Servlet Filter chỉ bao phủ **async dispatch tương ứng**, không tự bọc mọi callback chạy từ executor.

Đối với Servlet async:

- Có thể dùng `AsyncListener` để quan sát complete/timeout/error.
- Giữ context tối thiểu trong request attribute khi phù hợp, không giữ toàn bộ request trong long-lived Runnable.
- Xử lý cancellation và cleanup khi client ngắt hoặc Context ngừng.
- Không để task của deployment trước tiếp tục ghi dữ liệu vô thời hạn sau redeploy.

## 8. Một scheduler có lifecycle rõ trong ServletContextListener

Ví dụ mỗi Context tạo một scheduler bounded, hủy task và đợi thread kết thúc ở `contextDestroyed()`:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebListener
public final class RefreshSchedulerListener implements ServletContextListener {
    private static final Logger LOG =
            Logger.getLogger(RefreshSchedulerListener.class.getName());

    private ScheduledThreadPoolExecutor scheduler;
    private ScheduledFuture<?> refreshTask;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = runnable -> {
            Thread t = new Thread(
                runnable, "orders-refresh-" + sequence.incrementAndGet());
            // Daemon không phải cách khắc phục memory leak.
            t.setDaemon(false);
            return t;
        };

        scheduler = new ScheduledThreadPoolExecutor(1, factory);
        scheduler.setRemoveOnCancelPolicy(true);
        refreshTask = scheduler.scheduleWithFixedDelay(
            this::refreshSafely, 5, 60, TimeUnit.SECONDS);
    }

    private void refreshSafely() {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }
        try {
            // Demo ngắn; thay bằng logic có timeout cho DB/HTTP.
            Thread.sleep(200);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Exception e) {
            LOG.log(Level.WARNING, "Refresh failed", e);
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (refreshTask != null) {
            refreshTask.cancel(true);
        }
        if (scheduler == null) {
            return;
        }
        scheduler.shutdownNow();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                LOG.severe("Refresh thread did not stop before deadline");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            LOG.warning("Interrupted during scheduler shutdown");
        }
    }
}
~~~

Đây là **mã minh họa lifecycle**, không phải production scheduler đầy đủ. Lưu ý:

- `shutdownNow()` chỉ yêu cầu interrupt; nếu tác vụ block ở I/O không hỗ trợ cancellation, nó có thể không dừng.
- Cấu hình connect/read/query timeouts và cơ chế đóng SDK/socket để unblock.
- `awaitTermination` có deadline hữu hạn; nếu không thành công, ghi log/alert, không giả vờ shutdown sạch.
- `scheduleWithFixedDelay` có thể ngừng các lần chạy tiếp nếu callback throw unchecked exception ra ngoài; cần chính sách ghi nhận/retry phù hợp, không nuốt những `Error` nghiêm trọng.
- Một scheduler cho mỗi webapp/instance **không bảo đảm một job duy nhất trong cluster**; cần distributed leader election/job scheduler nếu nhiệm vụ phải chạy một lần toàn cụm.
- ThreadFactory có thể kế thừa TCCL từ bối cảnh khởi tạo; dừng thread là giải pháp chính, không trông chờ chỉ đổi TCCL.

### 8.1. Thứ tự shutdown có thể cần tùy biến

Trình tự điển hình: đánh dấu stopping → ngừng nhận task mới → cancel timers/subscriptions → đóng dependencies khiến I/O unblock → shutdown executor và await → unregister registries. Một SDK có thể cần đóng connection **trước khi** đợi thread vì thread đang block trên socket đó. Các điểm stop phải **idempotent**: vẫn xử lý được khi khởi tạo thất bại giữa chừng hoặc tài nguyên đã đóng.

Đừng giữ database transaction mở khi chờ scheduler ngừng. Nếu job có tác dụng nghiệp vụ, thiết kế ack, idempotency và khả năng phục hồi để không tạo duplicate work sau redeploy.

## 9. ThreadLocal không phải classloader leak duy nhất

Các registry có vòng đời JVM có thể giữ callback được webapp đăng ký:

~~~text
GC Root
  -> Global registry ở classloader cha
     -> listener / MBean / callback từ WAR A
        -> app service
           -> WebappClassLoader A
~~~

Các ví dụ:

- MBeanServer giữ một MBean của app chưa unregister.
- Static map trong thư viện Common classloader giữ callback/bean từ WAR.
- Logging async appender hoặc metrics exporter có worker của app.
- Cache manager/file watcher đăng ký listener và không tháo khi stop.
- JDBC DriverManager giữ một Driver do webapp classloader nạp.

Sửa đúng bằng **unregister/close trên chính resource do webapp đăng ký**. Không sử dụng reflection để xóa private `Thread.threadLocals` trên mọi JVM threads, không shutdown tài nguyên toàn Tomcat và không xoá registrations của WAR khác.

## 10. JDBC driver, JNDI pool và DriverManager registry

Một JDBC connection pool có thể giữ physical connections, housekeeping task, driver references và callbacks. Khi kiểm tra leak, **phân biệt nguồn tạo pool**:

- **Tomcat-managed JNDI `DataSource`:** Resource được container tạo qua factory trong Context. Container chịu trách nhiệm stop resource; ứng dụng vẫn phải đóng từng `Connection` mượn từ pool.
- **Application-managed pool:** Ví dụ HikariCP hoặc một thư viện pool được WAR tạo trong framework DI. Chính ứng dụng có trách nhiệm close pool trong lifecycle hook của framework hoặc `ServletContextListener`.
- **Shared/global resource:** Một DataSource hoặc driver do cấu hình Common classloader tạo cho nhiều Context. Không được một WAR tùy tiện đóng/deregister khi ứng dụng khác còn dùng.

Ví dụ JNDI Resource trong Tomcat:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="DB_USER_FROM_MANAGED_CONFIG"
              password="DB_SECRET_FROM_MANAGED_CONFIG"
              maxTotal="20" />
</Context>
~~~

Ví dụ dùng DBCP 2 và chỉ minh họa. Các giá trị user/secret ở đây là **placeholder**, không đưa mật khẩu thật vào file. Triển khai phải có cơ chế property replacement/secret management thật. `javax.sql.DataSource` là Java SE API, **không đổi thành `jakarta.sql.DataSource`** khi Servlet chuyển sang Jakarta.

### 10.1. DriverManager có vòng đời lớn hơn WAR

`java.sql.DriverManager` là API của JDK và có registry JDBC drivers. Nếu driver được **WebappClassLoader A** nạp rồi đăng ký với DriverManager, registry có thể giữ reference tới driver/class của WAR cũ khi Context ngừng.

Một số phiên bản Tomcat có cơ chế cảnh báo và cố deregister driver được webapp đăng ký khi stop. Đây là **hỗ trợ phòng ngừa**, không thay cho đóng app-owned pools/driver-specific background threads.

Nếu ứng dụng tự đăng ký JDBC driver, theo dõi driver do chính webapp sở hữu và deregister đúng lúc. Đoạn code sau minh họa ý tưởng lọc theo loader:

~~~java
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

public final class WebappDriverCleanup {
    public static void deregisterOwned(ClassLoader appLoader)
            throws SQLException {
        Enumeration<Driver> drivers = DriverManager.getDrivers();
        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();
            if (driver.getClass().getClassLoader() == appLoader) {
                DriverManager.deregisterDriver(driver);
            }
        }
    }
}
~~~

**Giới hạn:** `DriverManager.getDrivers()` có quy tắc hiển thị phụ thuộc classloader của caller, nên đoạn code không có nghĩa nó có quyền hoặc nhìn thấy toàn bộ drivers trong JVM. Chạy trong đúng application context và chỉ cleanup driver thật sự thuộc app. Không deregister driver ở `$CATALINA_BASE/lib`/Common classloader chỉ vì app không còn dùng; các WAR khác có thể phụ thuộc driver đó.

Một số driver có cleanup thread hoặc API kết thúc riêng tùy phiên bản. Cần đối chiếu hướng dẫn của JDBC driver thực tế, không dùng một lệnh `shutdown()` đoán tên cho mọi loại.

### 10.2. `Connection.close()` không nhất thiết đóng TCP socket

Khi dùng pooled DataSource, `connection.close()` thường **trả logical connection về pool**. Nó không phải cách đóng toàn bộ pool/driver. Vì thế có hai lớp cleanup:

1. **Mỗi request/transaction:** dùng `try-with-resources` để trả `Connection`, Statement, ResultSet đúng hạn.
2. **Khi Context stop:** resource owner đóng pool, ngừng housekeeping threads và giải phóng sockets theo contract.

Đừng giữ connection trong `HttpSession`, thread-local hoặc scheduled task lâu hơn transaction. Việc bỏ quên `Connection.close()` có thể làm pool cạn ngay cả khi classloader không rò qua redeploy.

## 11. HTTP SDK, message consumers, cache và file watchers

Một số thư viện tạo threads sau lần gọi API đầu tiên, không phải lúc object được khởi tạo. Inventory phải ghi **class/version, thời điểm tạo, thread/connection owner và API close**.

| Resource | Dấu hiệu bị giữ sau redeploy | Cách thu hồi |
|---|---|---|
| Apache HttpClient/OkHttp hoặc client SDK | Connection manager/reaper, open sockets | Đóng client/dispatcher/pool theo tài liệu version |
| Netty/gRPC | EventLoopGroup threads, channels, direct memory | Graceful shutdown event loops/channels |
| Kafka/RabbitMQ consumer | Consumer/poll thread, subscriptions, broker sessions | Stop poll/receive, close consumer/connection, xử lý ack |
| File `WatchService` | Watcher thread, file descriptors | `close()` service, cancel task và await |
| Cache refresh | Timer/scheduled callbacks và cache manager | Cancel refresh, close cache/manager |
| OpenTelemetry/metrics exporter | Batch/flush threads, queue, SDK state | Flush/shutdown app-owned exporter/provider |
| Async logging appender | Queue/worker/file/socket resource | Stop app-owned logging context/appender |
| Quartz hoặc scheduler khác | Job threads, trigger store/session | Shutdown scheduler theo contract |
| JMX MBean/listener | Registry giữ object từ WAR cũ | Unregister đúng `ObjectName` hoặc listener |

### 11.1. HTTP client lifecycle khác nhau theo version

Không giả định `java.net.http.HttpClient` ở mọi JDK đều có API `close()` giống nhau; API lifecycle có khác biệt giữa các JDK versions. Cũng không giả định `Apache HttpClient`, `OkHttp` và `Netty` đóng giống nhau. Xác nhận loại client do app tạo, có shared thread pool hay không, rồi viết cleanup đúng API và được test trên version triển khai.

### 11.2. Job cũ còn chạy là vấn đề dữ liệu, không chỉ bộ nhớ

Một consumer thuộc WAR A nếu chưa dừng có thể tiếp tục đọc queue sau khi WAR B lên. Khi cả hai cùng xử lý, có thể xảy ra:

- Trùng thông báo cho người dùng.
- Hai phiên bản code xử lý một event với business rules khác nhau.
- Retry/ack không đúng làm mất hoặc nhân đôi message.
- Callback ghi vào data store với schema đã migration sang bản mới.

Giải pháp phải kết hợp stop lifecycle, queue consumer semantics, **idempotency** và khả năng chuyển quyền xử lý. Không chỉ nhìn thread count rồi kết luận nghiệp vụ đã an toàn.

## 12. JMX, shared static registries và logging context

Không phải mọi classloader leak đều xuất phát từ thread do WAR tạo. Một registry ở **classloader cha/JVM-level** có thể giữ object do WAR cũ cung cấp:

~~~mermaid
flowchart TD
    ROOT[GC Root] --> REG[Global registry / MBeanServer / shared cache]
    REG --> LISTENER[Listener, MBean hoặc callback do WAR A tạo]
    LISTENER --> APP[Application service, logger hoặc manager]
    APP --> OLD[WebappClassLoader A]
    STOP[Context A đã stop] -.->|Chưa unregister| REG
~~~

### 12.1. JMX MBean

Khi app đăng ký MBean bằng `MBeanServer.registerMBean(...)`, phải ghi lại `ObjectName` và unregister nếu resource do app sở hữu. Với MBean listeners cũng phải remove đúng callback. Không unregister MBeans của Tomcat Connector, JVM hoặc các WAR khác.

### 12.2. Shared static map

Nếu một library ở Common classloader giữ `static Map<ContextId, Callback>`, việc callback là lambda do WAR A tạo khiến Common library sống lâu hơn WAR và giữ object của A. Khi Context stop, phải gọi API `unregister`/`removeListener`. Một `static Map` nằm hoàn toàn trong WebappClassLoader A thì khác: nếu loader A không còn GC roots tham chiếu, nó cùng map có thể được thu hồi.

### 12.3. Logging JULI và application logger

Tomcat dùng JULI/container logging, trong khi một webapp có thể dùng Logback hoặc Log4j 2 với async appenders. Chỉ shutdown **logging context do app tạo**, tránh tắt logging backend chung của Tomcat. Nếu app-owned async logger có worker thread, queue hoặc socket appender, phải stop và flush theo chính sách trước khi classloader được giải phóng.

### 12.4. Không truy cập `Thread.threadLocals` bằng reflection để “dọn hộ”

Một số lời khuyên cũ đề xuất reflection vào `ThreadLocalMap` của mọi thread rồi xóa entries. Cách đó dễ lỗi với module boundaries của JDK, phá trạng thái thư viện khác và che bug scope. Cách đúng là cleanup ở **nơi set context** và dùng lifecycle/registration APIs chính thức của các thư viện.

## 13. Tomcat phát hiện leak và hỗ trợ giảm thiểu như thế nào?

Tomcat có những cơ chế cảnh báo khi WebappClassLoader ngừng, giúp nhận biết threads, ThreadLocals và JDBC registrations chưa được dọn. Log có thể mang tên class/method như `WebappClassLoaderBase.clearReferencesThreads` hoặc thông báo gần dạng:

~~~text
The web application [orders] appears to have started a thread
named [orders-refresh-1] but has failed to stop it.
This is very likely to create a memory leak.
~~~

~~~text
The web application [orders] created a ThreadLocal with a key of type
[...] and a value of type [...] but failed to remove it when the
web application was stopped.
~~~

Câu chữ chính xác tùy phiên bản. **Warning không chứng minh Tomcat đã tự cleanup được**, cũng không chứng minh mọi leak đều được phát hiện. Nếu worker cũ còn chạy sau stop, có thể thấy thông báo dạng:

~~~text
Illegal access: this web application instance has been stopped already.
Could not load [...].
~~~

Đó thường là dấu hiệu một callback/thread vẫn cố load resource của Context đã stop; cần đọc stack trace và xác định resource owner thật.

### 13.1. `ThreadLocalLeakPreventionListener`

Tomcat có listener hỗ trợ thay mới worker threads theo sự kiện stop Context trong những điều kiện và Executor được hỗ trợ:

~~~xml
<!-- Minh họa vị trí dưới <Server>, đối chiếu cấu hình bản Tomcat thật. -->
<Listener className="org.apache.catalina.core.ThreadLocalLeakPreventionListener" />
~~~

Nó có thể giảm rủi ro ThreadLocal retention trên **Tomcat-managed executor threads** bằng cơ chế renewal. Nhưng nó:

- Không làm sạch mọi `ThreadLocal` trên các thread của thư viện/app.
- Không tự dừng `new Thread()`, `Timer` hay scheduler thuộc WAR.
- Không thay `ThreadLocal.remove()` trong code xử lý request/task.
- Không sửa callback trong registry, JDBC/HTTP clients hoặc other external resources.
- Cần kiểm tra vị trí cấu hình và version/Executor thực tế trước khi bật.

### 13.2. `JreMemoryLeakPreventionListener`

`org.apache.catalina.core.JreMemoryLeakPreventionListener` giúp hạn chế một số tình huống **JRE/JDK lazy initialization** xảy ra trong bối cảnh TCCL của webapp rồi giữ loader không mong muốn. Nó không dọn third-party SDK hoặc app threads. Hãy xem nó là một phần của biện pháp phòng ngừa, không phải phương án thay sửa lỗi.

### 13.3. Cảnh giác với cưỡng bức stop thread

Không dùng `Thread.stop()` hoặc những setting force-stop thread bừa bãi: thread có thể giữ lock, JDBC transaction hoặc dữ liệu đang ghi dở. Khi stop không thành công, phải xác định I/O nào đang block, bổ sung deadline và dùng API close/cancel của resource. Nếu JVM đã ở trạng thái rò nặng, có thể cần **rolling replace/restart** node sau khi lưu bằng chứng theo quy trình incident; nhưng root cause vẫn phải được sửa.

## 14. `Runtime.addShutdownHook()` không xử lý WAR redeploy

Một anti-pattern khác là:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> stopApplicationResources())
);
~~~

JVM shutdown hook chạy khi **JVM đang shutdown** theo các trường hợp được JDK hỗ trợ, **không** tự được gọi khi chỉ một WAR Context bị undeploy/redeploy. Hơn nữa, hook lưu callback từ WAR có thể trở thành một GC root khác giữ classloader tới khi process dừng.

Nếu ứng dụng tự đăng ký shutdown hook, nó phải biết lúc nào cần remove hook đúng cách, nhưng với lifecycle WAR nên ưu tiên `ServletContextListener.contextDestroyed()` hoặc framework destroy callbacks. Không sử dụng JVM-level hook thay cho Context-level cleanup.

## 15. Phân biệt heap, Metaspace, native memory và leak signal

Không nên nhìn một đồ thị heap rồi kết luận mọi classloader đã được thu hồi. Những loại resource có nguồn phát sinh và cách đo khác nhau:

| Dấu hiệu | Khả năng cần điều tra | Lưu ý |
|---|---|---|
| Heap live set sau GC tăng | Object graph/cache/ThreadLocal value giữ object | Phải tìm GC root, không chỉ đối chiếu heap max |
| Metaspace tăng sau các lần redeploy | Nhiều classes/old WebappClassLoader bị giữ | Cần classloader evidence; Metaspace có thể tăng hợp lệ |
| Thread count tăng theo mỗi deploy | Background thread/timer/SDK không stop | Xem tên thread và stack tại stop |
| RSS/native memory tăng, heap ổn | Thread stacks, direct buffers, native pools, JNI | Có thể gặp container OOMKill mà heap chưa đầy |
| File descriptors tăng | Socket, file watcher, log appenders, SDK leaks | Kiểm tra OS/proxy/dependency |
| DB sessions tăng | App-owned pool/Connection không close | Phân biệt JNDI pool lifecycle và request-level connection |
| Metaspace ổn nhưng data sai sau deploy | Job/consumer cũ chạy | Logical resource leak vẫn có thể tồn tại |
| Requests lỗi sau redeploy | Callback tải class đã stop, stale SDK | Đối chiếu Context stop warnings và stack |

**Metaspace tăng không tự động chứng minh memory leak.** Framework có thể tạo nhiều classes/proxies hợp lệ; class unloading có thời điểm riêng theo GC. Để kết luận cần bằng chứng **old stopped loader vẫn reachable từ GC root** sau các chu kỳ quan sát phù hợp.

### 15.1. Restart Tomcat là mitigation, không phải root-cause fix

Restart toàn JVM có thể giải phóng tất cả thread/registry/resources của process, làm memory trở về baseline. Nhưng nếu WAR lại tạo scheduler không dọn, những lần redeploy tiếp theo sẽ lặp lại. Restart còn ảnh hưởng nhiều WAR, active sessions, WebSocket, queue consumers và request đang chạy; phải dùng rolling/draining nếu production cần availability.

## 16. Runbook chẩn đoán WebappClassLoader leak

### Bước 1 — Xác minh version, Context và thời điểm

Ghi rõ:

- Tomcat/JDK version, Context path, WAR build ID và cách deploy.
- Số lần redeploy khi JVM không restart.
- Thời điểm log Context stop, các warnings về thread/ThreadLocal/JDBC.
- Thread count, heap sau GC, Metaspace used, RSS, file descriptors.
- Kết nối DB/HTTP, queue consumers, scheduler tasks và MBeans.
- Phân biệt instance lỗi, canary và các instance khỏe.

Đừng kết luận chỉ từ dashboard của Tomcat instance khác trên cùng host. Nếu WAR mới chạy ổn nhưng old thread vẫn tác động dữ liệu, incident cần xử lý cả ảnh hưởng nghiệp vụ.

### Bước 2 — Thread dump để tìm owner

Trên host có JDK tools và quyền phù hợp:

~~~bash
# PID minh họa: thay bằng PID JVM Tomcat đã xác minh.
jcmd 24680 Thread.print
~~~

Tìm `orders-refresh-1`, `pool-...-thread-...`, SDK HTTP/Netty events, JDBC cleanup threads và `Timer-*`. So sánh stack, tên, số lượng và phiên bản application. Trạng thái `WAITING`/`TIMED_WAITING` không có nghĩa thread vô hại — thread idle vẫn giữ TCCL/Runnable. `RUNNABLE` cũng không đồng nghĩa đang tiêu thụ CPU vì một số native I/O có thể hiển thị RUNNABLE.

### Bước 3 — Xác định retained classloader/GC root

Tùy JDK/HotSpot, `jcmd` có công cụ phân tích classloaders/classes. Kiểm tra danh sách hỗ trợ thực tế:

~~~bash
jcmd 24680 help
jcmd 24680 VM.classloader_stats
jcmd 24680 GC.class_histogram
~~~

Lệnh có thể không được hỗ trợ hoặc gây pause/GC và dùng tài nguyên đáng kể; không chạy trên production mà chưa đánh giá. Khi cần heap dump:

~~~bash
# Có thể trigger Full GC; file lớn, chứa secret/session/user data.
jcmd 24680 GC.heap_dump /secure/diagnostics/tomcat-heap.hprof
~~~

Heap dump phải được lưu vào vùng có đủ disk và quyền truy cập hạn chế; không chia sẻ ra public hoặc giữ vô thời hạn. Trong heap analyzer, tìm `WebappClassLoaderBase`/old loader của đúng Context, rồi **Path to GC Roots**: live Thread → TCCL, ThreadLocalMap → value, MBeanServer/registry → callback, driver/pool/executor → app service.

### Bước 4 — NMT và JFR nếu phù hợp

Với HotSpot Native Memory Tracking đã bật từ startup bằng flag phù hợp, có thể xem:

~~~bash
jcmd 24680 VM.native_memory summary
~~~

Nếu NMT không được bật, không giả định command có đầy đủ dữ liệu. NMT có overhead. Với JFR được JDK hỗ trợ, một recording giới hạn thời gian có thể giúp quan sát thread/allocation/I/O:

~~~bash
# Đường dẫn bảo vệ; tùy JDK mà option được hỗ trợ khác nhau.
jcmd 24680 JFR.start name=redeploy_check settings=profile duration=120s filename=/secure/diagnostics/redeploy.jfr
~~~

JFR cũng có overhead và có thể chứa dữ liệu nhạy cảm. Không thu thập liên tục vô hạn và không coi JFR tự chỉ ra resource owner; vẫn cần phân tích stack/lifecycle.

### Bước 5 — Gắn evidence với một hành động

~~~mermaid
flowchart TD
    A[Thread/Metaspace/resources tăng sau redeploy] --> B{Old WebappClassLoader còn reachable?}
    B -->|Chưa biết| C[Heap/Classloader evidence + GC roots]
    B -->|Có| D{Ai giữ reference?}
    D -->|Live Thread/TCCL| E[Cancel, timeouts, close, await]
    D -->|ThreadLocalMap value| F[Remove trong finally trên worker]
    D -->|JMX/Driver/Registry| G[Unregister/close đúng owner]
    D -->|SDK/Pool| H[Shutdown theo thư viện và version]
    C --> D
    E --> I[Staging redeploy lặp lại]
    F --> I
    G --> I
    H --> I
    I --> J[Không còn old loaders/threads/job và SLI ổn định]
~~~

Nếu bằng chứng không đủ, ghi rõ **đang điều tra** thay vì đoán rằng mọi JVM memory tăng đều là classloader leak.

## 17. Kiểm thử redeploy đúng cách

Một test đáng tin cần **dừng Context mà giữ JVM sống**, không phải restart Tomcat từ đầu mỗi vòng:

1. Deploy WAR bản A; ghi baseline của thread count, Metaspace, heap live set, open sockets/FDs và external registrations.
2. Kích hoạt đường code tạo resources: HTTP request, authentication, JDBC, HTTP SDK, scheduled task, queue consumer và async callback.
3. Undeploy/redeploy WAR theo cách gần production; không restart JVM.
4. Đọc Tomcat stop logs, xác nhận task được cancel và library resources được close.
5. Lặp lại 5–10 vòng hoặc mức đủ quan sát xu hướng; không thực hiện vô kiểm soát trên production.
6. Kiểm tra thread names và old loader retention/GC roots trên cùng JVM.
7. Đảm bảo job của WAR cũ không tiếp tục chạy, không có duplicate queue consumer hoặc stale callback.
8. Chạy smoke/load tests và so sánh startup, request latency, errors, DB connections, heap/Metaspace.

### 17.1. PASS/FAIL nên dựa trên nhiều bằng chứng

| Hạng mục | PASS | FAIL |
|---|---|---|
| App-owned threads | Dừng trong deadline | Thread của version cũ còn sống |
| Scheduled tasks | Không còn job của Context đã stop | Old/new jobs chạy song song |
| ThreadLocal/MDC | Không còn context sai trên thread tái sử dụng | User/tenant/request ID rò sang request khác |
| JDBC/HTTP SDK | Các pool/client app-owned được đóng | DB sessions/sockets tăng theo redeploy |
| Registries | MBean/listener/cache callbacks app-owned được unregister | Registry giữ object thuộc old WAR |
| WebappClassLoader | Old loaders có thể được thu hồi khi hết reference hợp lệ | Old loader retained do GC root xác định được |
| JVM resources | Threads/Metaspace/FDs không có xu hướng tăng vô hạn | Tăng tuyến tính qua nhiều lần redeploy |
| User-facing SLI | Đăng nhập/API/queue nghiệp vụ vẫn đạt yêu cầu | Cleanup gây lỗi 5xx hoặc mất message |

Không lấy tiêu chí “Metaspace phải giảm ngay sau một lần stop” làm điều kiện PASS duy nhất; class unloading/GC timing có thể khác. Cần chứng minh **không còn retention leak** và ứng dụng vẫn vận hành an toàn.

## 18. Tình huống production: mỗi redeploy có thêm refresh worker

Giả sử dịch vụ `orders` có ba Tomcat instances. Sau mỗi lần cập nhật WAR nóng, một node cho thấy:

~~~text
Trước redeploy: threads=170, Metaspace used≈180 MiB
Sau redeploy 1: threads=174, Metaspace≈196 MiB
Sau redeploy 2: threads=178, Metaspace≈212 MiB
Sau redeploy 3: threads=182, Metaspace≈227 MiB

Tomcat: web application [orders] appears to have started thread
[orders-refresh-1] but failed to stop it.
~~~

Đây là số liệu giả định, dùng để phân tích. Thread dump cho thấy những worker `orders-refresh-*` còn giữ TCCL của các phiên bản WAR cũ; một số vẫn gọi external API.

Hướng xử lý:

1. **Mitigation:** ngừng redeploy thêm trên node lỗi; bảo vệ evidence; cân nhắc rolling replace node nếu memory sắp hết và SLO có nguy cơ vi phạm.
2. **Tìm owner:** lần theo `ThreadFactory`, `ScheduledExecutorService` hoặc SDK tạo thread.
3. **Fix:** giữ reference scheduler/future; cancel, shutdown, await; bổ sung I/O timeouts và close SDK; tránh callback tiếp tục chạy sau Context stop.
4. **Nghiệp vụ:** kiểm tra các job cũ có gửi request trùng/ghi dữ liệu không; dùng idempotency khi cần.
5. **Validation:** thử redeploy nhiều vòng trong staging, thread count ổn định và old loader không còn retained từ root.
6. **Rollout:** triển khai canary, theo dõi stop logs/ready state, GC/Metaspace, JVM resources và trải nghiệm người dùng.

**Chỉ tăng MaxMetaspaceSize hoặc setDaemon(true) không sửa lỗi này.** Restart JVM có thể giúp phục hồi tạm thời, nhưng bài test redeploy mới chứng minh root cause đã hết.

## 19. Tình huống production: threads không tăng nhưng ThreadLocal làm giữ loader

Một Servlet Filter dùng `ThreadLocal<SecurityContext>` để lưu principal/tenant. Một nhánh error return hoặc async callback đặt value nhưng không `remove()`. Thread pool của Tomcat vẫn sống qua redeploy, giữ object từ WAR A trong `ThreadLocalMap`.

Triệu chứng:

- Thread count tương đối ổn định.
- Metaspace có xu hướng tăng qua nhiều lần deploy.
- Heap analysis thấy `Thread → ThreadLocalMap → value → class của WAR cũ`.
- Có nguy cơ request sau đọc nhầm tenant/security context.

Giải pháp:

1. Đưa cleanup vào `finally` trên **chính thread đã set value**.
2. Kiểm tra exception path, error dispatch, timeout và async executor tasks.
3. Chỉ lưu context tối thiểu, không giữ nguyên Servlet request/session.
4. Test nhiều request song song và reuse worker threads.
5. Redeploy trong cùng JVM rồi kiểm tra old loader reachability.
6. Dù Tomcat có listener renew threads để giảm retention, code vẫn phải sửa vì lỗi sai ngữ cảnh **có thể xảy ra trước redeploy**.

## 20. Sai lầm thường gặp

| Sai lầm | Tại sao sai | Cách xử lý |
|---|---|---|
| Đổi tất cả app threads thành daemon | Thread vẫn tồn tại qua Context stop | Quản lý stop/close/await |
| Chỉ gọi `shutdownNow()` rồi bỏ qua kết quả | Task chờ socket không hỗ trợ interrupt vẫn sống | Timeout, close dependency, await và alert |
| Dùng `Thread.stop()` | Dễ phá trạng thái lock/transaction | Cooperative cancellation |
| Gọi `ThreadLocal.remove()` một lần ở `contextDestroyed()` | Chỉ tác động lifecycle thread | Dọn ngay trên request/worker thread |
| Dùng `InheritableThreadLocal` cho pooled tasks | Dữ liệu có thể stale/cross-tenant | Truyền context rõ và cleanup |
| Dùng common pool cho task không giới hạn | Không thuộc lifecycle WAR | Bounded app-owned executor |
| Capture `HttpServletRequest` trong callback dài | Giữ graph lớn ngoài request scope | Capture immutable data tối thiểu |
| Deregister tất cả JDBC drivers toàn JVM | Phá resource của WAR khác | Chỉ deregister app-owned drivers |
| Shutdown shared Tomcat Executor | Gây lỗi cho mọi WAR dùng chung | Chỉ stop resource do WAR tạo |
| Giả định Tomcat tự sửa mọi leak | Chỉ phát hiện/giảm thiểu một số trường hợp | Dùng lifecycle APIs của app/library |
| Dựa vào restart thường xuyên | Leak tái xuất hiện khi hot redeploy | Test repeated redeploy trong cùng JVM |
| Tắt warning ở container logs | Mất bằng chứng | Tìm thread/ThreadLocal/registry owner |
| Chỉ xem heap, bỏ RSS/Metaspace/FD | Bỏ sót native/resource leaks | Giám sát nhiều loại tài nguyên |
| Dump heap ra nơi công khai | Có thể lộ cookie, secret, PII | Secure diagnostics và retention |
| Bỏ qua duplicate consumer jobs | Gây side effects nghiệp vụ | Shutdown và idempotency |

## 21. Checklist trước production

### A. Ownership và lifecycle

- [ ] Có inventory app-owned resources: scheduler, executor, HTTP SDK, JDBC pool, queue consumer, watcher, metrics, JMX và logging.
- [ ] Mỗi resource có owner và shutdown action cụ thể, tương thích library version.
- [ ] Shutdown ngừng nhận việc mới trước khi cancel/close; task có deadline và bounded queue.
- [ ] Có `awaitTermination` hoặc kiểm chứng tương đương trong thời gian hữu hạn.
- [ ] Không dùng daemon flag, TCCL override hoặc `Thread.stop()` thay cleanup.
- [ ] Công việc cần sống qua redeploy đã có durable scheduler/worker độc lập.
- [ ] Không đóng nhầm shared resources của Tomcat hoặc các WAR khác.

### B. ThreadLocal/MDC và async

- [ ] Mọi `ThreadLocal.set()` trên worker có `remove()/restore` trong `finally`.
- [ ] Không giữ `HttpServletRequest`, `HttpSession`, JDBC Connection hay dữ liệu lớn trong ThreadLocal dài hạn.
- [ ] MDC/security context được dọn trên success/error/early return.
- [ ] Executor/async callbacks truyền context tối thiểu rồi cleanup tại worker thực thi.
- [ ] Không dùng InheritableThreadLocal để lan truyền request scope qua thread pool.
- [ ] Đã thử cross-request/cross-tenant context contamination và async timeout.

### C. Thư viện và registries

- [ ] App-owned DataSource/HTTP clients/SDKs được close; DriverManager được quản lý theo đúng loader.
- [ ] Queue consumers, Netty/gRPC event loops, watchers và scheduled jobs thực sự dừng.
- [ ] Metrics exporters, MBeans, listeners, logging appenders app-owned được unregister/stop.
- [ ] Không còn job cũ ghi dữ liệu sau Context stop; có idempotency nếu cần.
- [ ] Không cố xóa ThreadLocalMap private fields bằng reflection/hacks.

### D. Xác minh và incident response

- [ ] Đã kiểm tra Tomcat stop warnings về threads, ThreadLocal, JDBC và classloader.
- [ ] Có metrics thread count, Metaspace, heap sau GC, RSS/native, file descriptors, DB sessions và SDK connections.
- [ ] Đã thử ít nhất nhiều vòng redeploy cùng JVM, không chỉ restart sạch.
- [ ] Có bằng chứng old WebappClassLoader không bị giữ ngoài ý muốn, không chỉ nhìn một biểu đồ heap.
- [ ] Thread dumps/JFR/heap dumps được thu thập có quyền, dung lượng và retention phù hợp.
- [ ] Có runbook mitigation qua rolling replace node khi leak đã đe dọa availability.
- [ ] Sau fix, xác nhận user-facing SLI và hành vi nghiệp vụ, không chỉ memory/thread count.

## Kết luận

Trong Tomcat, **memory leak sau redeploy thường là vấn đề reference và lifecycle, không phải GC “quên giải phóng”**. Những live threads, ThreadLocal values trên pooled workers, TCCL, JDBC DriverManager, JMX registries và third-party SDK callbacks có thể giữ object/class của WAR cũ, khiến cả WebappClassLoader lẫn heap/Metaspace liên quan còn reachable.

Giải pháp là xác định **ai tạo resource, ai đóng nó và lúc nào**: cancel/shutdown/await background jobs có timeout; `ThreadLocal.remove()` tại đúng thread trong `finally`; close các pool/SDK do app sở hữu; unregister callbacks, logging và JMX resources khi Context stop. Tomcat có cơ chế cảnh báo và giảm thiểu hữu ích nhưng không thay trách nhiệm của ứng dụng. Chỉ coi lỗi đã được sửa khi **redeploy lặp lại trong cùng JVM không còn old classloaders, workers hoặc side effects ngoài ý muốn**, đồng thời dịch vụ vẫn đáp ứng SLO của người dùng.



