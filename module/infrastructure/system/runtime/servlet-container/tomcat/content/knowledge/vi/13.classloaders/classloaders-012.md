# Classloader leak qua luồng, ThreadLocal, driver và thư viện dùng chung

Khi một ứng dụng Java được triển khai dưới dạng WAR trên Apache Tomcat, container thường cấp cho ứng dụng một Web Application ClassLoader riêng. Nhờ đó, hai ứng dụng có thể sử dụng những phiên bản thư viện khác nhau, và khi một Context được reload hoặc undeploy, Tomcat có thể bỏ classloader cũ để các class và object liên quan được thu gom bởi garbage collector (GC).

Tuy nhiên, classloader cũ chỉ biến mất khi không còn đường tham chiếu mạnh nào từ các GC root đến nó. Một thread tự tạo, giá trị còn nằm trong `ThreadLocal` của worker Tomcat, JDBC driver đăng ký vào `DriverManager`, hoặc cache trong thư viện dùng chung có thể giữ lại classloader sau khi ứng dụng đã dừng. Qua nhiều lần redeploy, các thế hệ classloader cũ tích lũy, làm tăng heap, Metaspace, số thread hoặc lượng tài nguyên bị giữ lại.

Bài học này tập trung vào cách nhận diện các đường giữ tham chiếu, cleanup đúng theo vòng đời Context, sử dụng các cơ chế hỗ trợ của Tomcat và chẩn đoán leak bằng log, thread dump và heap dump. Các ví dụ dùng Jakarta Servlet trên Tomcat 10.1; với Tomcat 9, thay namespace `jakarta.servlet` bằng `javax.servlet` và đối chiếu tài liệu đúng phiên bản.

## 1. Hiểu classloader leak từ góc độ GC

### 1.1. Một class được gắn với classloader đã định nghĩa nó

Trong JVM, danh tính của một class không chỉ là tên đầy đủ mà còn liên quan đến classloader định nghĩa class đó. Hai class có cùng tên `com.example.Order` được nạp bởi hai Web Application ClassLoader khác nhau là hai class khác nhau trong JVM.

Khi Tomcat reload ứng dụng, phiên bản mới thường được tạo bởi một Web Application ClassLoader mới. Classloader cũ cùng các class đã nạp bởi nó đáng lẽ trở thành đối tượng có thể GC khi tất cả object và resource của lần triển khai cũ không còn được tham chiếu.

Điều kiện cốt lõi là: **không có đường tham chiếu mạnh từ GC root đến classloader cũ hoặc đối tượng/class do nó nạp**.

~~~mermaid
flowchart TD
    A["GC root: thread, static registry hoặc singleton"] --> B["Object còn được giữ lại"]
    B --> C["Class của Webapp cũ"]
    C --> D["WebappClassLoader cũ"]
    D --> E["Class metadata, JAR và object liên quan"]
    F["Tomcat reload Context"] --> G["WebappClassLoader mới"]
    G --> H["Ứng dụng phiên bản mới"]
    D -. "Chưa thu gom nếu GC root vẫn giữ đường tham chiếu" .-> A
~~~

Sơ đồ minh họa quan hệ giữ tham chiếu. GC không thể thu gom đối tượng còn reachable; việc Tomcat đã gọi `destroy()` hoặc in log “Context stopped” không tự đảm bảo mọi tham chiếu đã được giải phóng.

### 1.2. Dấu hiệu quan sát

Classloader leak thường lộ ra sau nhiều lần reload/redeploy:

- Heap used sau GC tăng dần qua các lần deploy.
- Metaspace tăng vì class metadata của các thế hệ classloader cũ chưa được giải phóng.
- Số thread tăng, đặc biệt những thread có tên của ứng dụng cũ.
- Tomcat log cảnh báo web application đã khởi tạo thread hoặc đăng ký JDBC driver nhưng chưa cleanup.
- File JAR của bản deploy cũ bị giữ lại hoặc khó thay trên hệ thống có file locking.
- Cuối cùng xuất hiện `OutOfMemoryError: Metaspace`, heap pressure hoặc ứng dụng chậm do GC.

Một lần Metaspace tăng chưa đủ kết luận leak. JVM có thể tăng vùng nhớ khi warm-up, JIT hoặc nạp thêm class hợp lệ. Cần so sánh qua nhiều chu kỳ deploy và kiểm tra các đường tham chiếu trong heap dump.

## 2. Ranh giới classloader của Tomcat và vòng đời

Tomcat có hệ phân cấp classloader. Ở cấu hình mặc định thường thấy:

~~~text
Bootstrap (Java runtime)
    |
System
    |
Common
    |
    +-- Webapp A
    |
    +-- Webapp B
~~~

`Common` thường nạp thư viện được cấu hình bởi `common.loader`, bao gồm các vị trí như `$CATALINA_HOME/lib` và `$CATALINA_BASE/lib`. Mỗi web application có classloader riêng để nạp class và JAR từ `WEB-INF/classes`, `WEB-INF/lib`.

Tomcat cũng hỗ trợ cấu hình `Server` và `Shared` classloader thông qua `server.loader` và `shared.loader`, nhưng hai classloader này thường không được bật trong cấu hình đơn giản.

| Classloader / vị trí | Vòng đời điển hình | Hệ quả khi giữ reference |
|---|---|---|
| JVM / Bootstrap | Vòng đời JVM | Một object hoặc static registry có thể tồn tại suốt JVM |
| System / Common | Vòng đời instance Tomcat | Reference đến webapp cũ có thể tồn tại qua nhiều lần reload |
| Shared, nếu được cấu hình | Vòng đời Tomcat | Các ứng dụng dùng chung code; cache cần tách biệt và cleanup theo Context |
| Webapp A | Vòng đời Context A | Có thể được thu gom sau Context A unload nếu không bị giữ |
| Webapp B | Vòng đời Context B | Độc lập về classloader với A khi cấu hình chuẩn |

Webapp có thể dùng API do Common cung cấp nhưng điều ngược lại không tự an toàn: một singleton trong Common giữ object thuộc Webapp sẽ tạo đường tham chiếu từ phần sống lâu sang phần đáng lẽ chết sau reload.

### 2.1. Classloader leak khác với việc “đã load quá nhiều class”

Ứng dụng lớn có thể nạp hàng nghìn class hợp lệ. Classloader leak xảy ra khi **thế hệ classloader không còn cần thiết vẫn bị giữ sau khi Context đã unload**. Cần tìm những thế hệ classloader cũ, không chỉ đếm số class đang sống.

### 2.2. Điểm dễ nhầm ở cơ chế delegation

Tomcat Web Application ClassLoader thường ưu tiên tìm class trong `WEB-INF/classes` và `WEB-INF/lib` trước một số lớp cha, với các ngoại lệ bắt buộc cho lớp nền của Java và API Jakarta do container triển khai. Vì vậy, một thư viện dùng chung có thể xuất hiện ở Common trong khi ứng dụng cũng đóng gói thư viện riêng.

Nếu cả hai bên giữ cùng một tên class nhưng đến từ classloader khác nhau, còn có thể gặp `ClassCastException` hoặc `LinkageError`. Đây là lỗi classloading/versioning; nó khác classloader leak, mặc dù cả hai có thể cùng xuất hiện trong hệ thống quản lý thư viện kém rõ ràng.

## 3. Những đường giữ classloader phổ biến

| Nguồn reference | Ví dụ cụ thể | Đường giữ tham chiếu |
|---|---|---|
| Thread ứng dụng tự tạo | `new Thread(...)`, `Timer`, scheduled executor | JVM thread → Runnable/TCCL → class webapp |
| Thread Context ClassLoader | Thread nền dùng `setContextClassLoader(webappLoader)` | JVM thread → TCCL → WebappClassLoader |
| `ThreadLocal` của thread sống lâu | Giá trị trace/security/request context | Thread → ThreadLocalMap → value của webapp |
| JDBC driver | Driver nạp trong `WEB-INF/lib` được đăng ký vào `DriverManager` | Registry sống lâu → driver instance → classloader |
| Thư viện Common/Shared | Static cache, callback registry, singleton | Static field ở loader cha → object/class của webapp |
| JMX/RMI/listener | MBean hoặc listener chưa unregister | Registry hệ thống → listener/webapp object |
| Logging và cache provider | Appender, shutdown hook, ServiceLoader cache | Thành phần sống lâu → class hoặc object ứng dụng |

Những đường này đều có chung một quy tắc: **thành phần sống lâu không được giữ object thuộc vòng đời ngắn hơn sau khi Context dừng**.

## 4. Leak qua thread do ứng dụng tự tạo

### 4.1. Thread tồn tại lâu hơn Context

Một Servlet hoặc Listener có thể khởi tạo thread để chạy tác vụ định kỳ:

~~~java
// Ví dụ lỗi: không có cơ chế dừng.
Thread worker = new Thread(() -> {
    while (true) {
        refreshCache();
    }
}, "orders-background-worker");

worker.start();
~~~

Nếu `refreshCache()` được khai báo trong code của WAR hoặc Runnable giữ object của WAR, thread còn sống có thể giữ classloader cũ sau reload. Thread có thể còn giữ TCCL là WebappClassLoader ngay cả khi Runnable ít tham chiếu tới object ứng dụng.

Thread không phải daemon cũng có thể ngăn JVM kết thúc khi ứng dụng cố dừng. Thread daemon có thể không giữ JVM sống lúc shutdown, nhưng vẫn có thể giữ classloader nếu nó còn chạy trong JVM đang hoạt động. Đổi thread thành daemon không phải biện pháp sửa leak.

### 4.2. Thread Context ClassLoader (TCCL)

Mỗi thread có một Context ClassLoader có thể truy cập bằng:

~~~java
ClassLoader loader =
    Thread.currentThread().getContextClassLoader();
~~~

Nhiều API Java và framework dùng TCCL để nạp class hoặc tìm service provider. Thread được tạo trong lúc ứng dụng xử lý request có thể kế thừa TCCL của thread cha. Nếu worker mới tiếp tục sống sau undeploy, TCCL có thể giữ WebappClassLoader cũ.

Nếu ứng dụng thực sự thay TCCL khi cần gọi thư viện, phải khôi phục trong `finally`:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(targetLoader);
    invokeLibraryThatUsesTccl();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

Không được mặc định thay TCCL thành `null` hoặc platform loader cho mọi task: thư viện có thể cần TCCL để truy cập class của ứng dụng. Điều cần tránh là để TCCL bị thay đổi và rò sang tác vụ khác hoặc thread sống lâu.

### 4.3. Executor và scheduler

Các nguồn tạo thread phổ biến:

- `Executors.newSingleThreadExecutor()`.
- `Executors.newScheduledThreadPool()`.
- `new Timer(...)`.
- Worker nội bộ của HTTP client, message consumer hoặc thư viện giám sát.
- Executor do code trong Servlet tự tạo.
- Thread pool không gắn vòng đời với Context.

Gọi `shutdown()` hoặc `shutdownNow()` lên executor **không tự bảo đảm** tác vụ đang chờ I/O hoặc bỏ qua interrupt sẽ dừng. Task cần giới hạn thời gian, phản ứng với cancel và giải phóng tài nguyên.

## 5. Ví dụ quản lý executor theo ServletContext lifecycle

Giải pháp thông thường là gắn ownership của tài nguyên vào một `ServletContextListener`, không tạo thread rời rạc trong mỗi request.

Ví dụ Tomcat 10.1 dùng Jakarta Servlet:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public final class OrdersBackgroundLifecycle
        implements ServletContextListener {

    private final AtomicBoolean stopping = new AtomicBoolean();
    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        stopping.set(false);

        scheduler = Executors.newSingleThreadScheduledExecutor(task ->
            new Thread(task, "orders-maintenance")
        );

        scheduler.scheduleWithFixedDelay(
            this::runCycle,
            0,
            30,
            TimeUnit.SECONDS
        );
    }

    private void runCycle() {
        if (stopping.get()) {
            return;
        }

        try {
            // Một vòng xử lý hữu hạn, có timeout cho mọi I/O.
            performBoundedMaintenance();
        } catch (Exception ex) {
            // Ghi log lỗi, không giữ reference vào Context cũ.
        }
    }

    private void performBoundedMaintenance() {
        // Thay bằng xử lý có giới hạn thời gian và có thể dừng.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopping.set(true);

        ScheduledExecutorService pool = scheduler;
        scheduler = null;

        if (pool == null) {
            return;
        }

        pool.shutdown();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "orders-maintenance still running during stop"
                    );
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Ví dụ làm rõ ownership và timeout cleanup. Trong ứng dụng thực tế, cần logging, metrics, thread naming và giải phóng mọi client/resource riêng. Nếu tác vụ đang gọi HTTP hoặc JDBC, bản thân client/query cần timeout; interrupt không ép mọi I/O kết thúc.

**Với scheduler thuộc framework hoặc Tomcat, hãy dùng API lifecycle của chính framework/container.** Tạo thêm executor chỉ để né việc cấu hình lifecycle thường làm tăng số thread khó quản lý.

### 5.1. Cleanup cần được thực hiện cả khi init thất bại

Nếu bước khởi tạo thứ ba lỗi sau khi hai tài nguyên trước đã được tạo, ứng dụng phải dọn hai tài nguyên đó. Không dựa hoàn toàn vào `contextDestroyed()`, vì một quá trình startup lỗi có thể có đường lifecycle khác so với shutdown bình thường.

### 5.2. WebSocket và công việc không đồng bộ

WebSocket session, async request, scheduled job và message consumer có thể sống lâu hơn request HTTP. Trước khi Context dừng, cần:

1. Ngừng nhận công việc mới.
2. Hủy hoặc hoàn tất task đang chạy có giới hạn.
3. Đóng socket, consumer, timer và pool.
4. Hủy đăng ký listener/callback.
5. Kiểm tra thread đã kết thúc trong thời hạn đã định.

## 6. Leak qua ThreadLocal của thread sống lâu

`ThreadLocal<T>` giúp mỗi thread giữ giá trị riêng. Nó có ích cho trace ID, security context hoặc dữ liệu phục vụ request, nhưng dễ tạo leak trong Tomcat vì worker thread có thể được dùng lại qua nhiều request và nhiều lần redeploy.

### 6.1. Đường giữ tham chiếu

~~~mermaid
flowchart LR
    A["Tomcat worker thread đang sống"] --> B["ThreadLocalMap"]
    B --> C["Entry value"]
    C --> D["Webapp object / Class"]
    D --> E["WebappClassLoader cũ"]
    F["Context reload"] --> G["WebappClassLoader mới"]
    E -. "Vẫn reachable" .-> A
~~~

Trong `ThreadLocalMap` của Java, key `ThreadLocal` được tham chiếu yếu, còn value thường được giữ bằng tham chiếu mạnh. Key biến mất không đồng nghĩa value được xóa ngay; value có thể ở lại cho đến lúc ThreadLocalMap xử lý entry cũ hoặc thread kết thúc. Nếu value thuộc WebappClassLoader cũ, nó có thể ngăn GC.

Một tình huống khác: static `ThreadLocal` nằm trong thư viện Common nhưng giá trị là object do webapp tạo. Khi Common sống lâu và worker thread được tái sử dụng, giá trị webapp cũ cũng có thể bị giữ.

### 6.2. Code lỗi: set nhưng không remove

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

public void processRequest(String traceId) {
    CURRENT.set(new RequestContext(traceId));
    executeBusinessLogic();
    // Thiếu CURRENT.remove() nếu executeBusinessLogic ném lỗi.
}
~~~

Sau request, value vẫn nằm trong thread. Request tiếp theo có thể thấy context cũ, tạo lỗi trộn dữ liệu, đồng thời giữ classloader cũ khi ứng dụng unload.

### 6.3. Code đúng: remove trong finally

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

public void processRequest(String traceId) {
    CURRENT.set(new RequestContext(traceId));

    try {
        executeBusinessLogic();
    } finally {
        CURRENT.remove();
    }
}
~~~

`remove()` phải chạy trên **chính thread đã gọi set**. Gọi `remove()` từ một thread khác không xóa value của worker cũ.

### 6.4. Áp dụng trong Servlet Filter

Với request đồng bộ, Filter có thể bảo đảm cleanup sau chuỗi Servlet:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;

import java.io.IOException;

@WebFilter(urlPatterns = "/*")
public final class RequestContextFilter implements Filter {

    private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        TRACE_ID.set(createTraceId());

        try {
            chain.doFilter(request, response);
        } finally {
            TRACE_ID.remove();
        }
    }

    private String createTraceId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Lưu ý: một request có thể dùng Servlet async, dispatch sang thread khác hoặc dùng `CompletableFuture`. `ThreadLocal` không tự truyền đúng qua các thread; cleanup trong Filter đồng bộ chỉ xử lý thread hiện tại. Với async, cần thiết kế context propagation và cleanup trên từng task/thread, đồng thời xử lý `AsyncListener` khi request complete, timeout hoặc lỗi.

### 6.5. Không lấy ThreadLocal làm kho session

ThreadLocal không gắn với một người dùng hay một HTTP session. Worker thread được dùng lại giữa nhiều người dùng; giữ thông tin authentication/session trong ThreadLocal mà thiếu cleanup có thể vừa rò rỉ dữ liệu giữa request vừa rò classloader. Dữ liệu session phải được quản lý qua cơ chế phù hợp, không lưu dài hạn vào ThreadLocal của container.

## 7. Leak qua JDBC DriverManager

### 7.1. Vì sao JDBC driver dễ giữ classloader?

`java.sql.DriverManager` quản lý registry driver ở phạm vi JVM. Nếu một JDBC driver được nạp bởi WebappClassLoader (ví dụ JAR đặt trong `WEB-INF/lib`) và đăng ký với `DriverManager`, registry này có thể giữ driver instance và class của nó sau khi Context dừng.

Tomcat có cơ chế hỗ trợ phát hiện và deregister driver do WebappClassLoader tải, nhưng ứng dụng vẫn nên tự cleanup driver mà nó đăng ký. Cách này làm ownership rõ ràng và giảm phụ thuộc vào biện pháp khắc phục của container.

### 7.2. Cơ chế tìm driver theo Service Provider

`DriverManager` hỗ trợ service provider qua `META-INF/services/java.sql.Driver`, nhưng có điểm cần lưu ý trong servlet container: quá trình scan driver chỉ kích hoạt trong những điều kiện khởi tạo nhất định. Tomcat thường khởi tạo DriverManager sớm bằng `JreMemoryLeakPreventionListener`, lúc classloader hiện hành là Common.

Do đó, driver đóng gói riêng trong `WEB-INF/lib` không nên mặc định dựa vào lần scan SPI toàn JVM để tự đăng ký. Nếu ứng dụng tự quản lý JDBC driver, hãy kiểm tra rõ cách driver được đăng ký. Với JNDI DataSource do Tomcat quản lý, đặt driver ở vị trí nhìn thấy bởi Common theo hướng dẫn DataSource của Tomcat có thể phù hợp hơn.

### 7.3. Đăng ký và deregister đúng quyền sở hữu

Nếu driver được ứng dụng đăng ký, chỉ deregister driver nạp bằng classloader của chính ứng dụng khi ứng dụng unload:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

@WebListener
public final class JdbcDriverCleanupListener
        implements ServletContextListener {

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ClassLoader webappLoader = getClass().getClassLoader();

        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();

            if (driver.getClass().getClassLoader() != webappLoader) {
                continue;
            }

            try {
                DriverManager.deregisterDriver(driver);
                event.getServletContext().log(
                    "Deregistered application JDBC driver: "
                        + driver.getClass().getName()
                );
            } catch (SQLException ex) {
                event.getServletContext().log(
                    "Failed to deregister JDBC driver", ex
                );
            }
        }
    }
}
~~~

Ví dụ chỉ xét driver mà `DriverManager.getDrivers()` trả về cho caller của ứng dụng. API này có cơ chế lọc theo khả năng nhìn thấy classloader; vì vậy nó không thay thế bước kiểm tra log/heap khi có driver đặc biệt hoặc driver được đăng ký từ một loader khác.

Không deregister driver được Tomcat/Common quản lý thay cho các ứng dụng khác. Nếu driver sống ở `$CATALINA_BASE/lib` và được DataSource dùng chung sử dụng, vòng đời của nó có thể thuộc container.

### 7.4. Connection pool cũng phải đóng

Deregister JDBC driver không tự đóng connection pool, connection hoặc background cleanup thread do thư viện pool tạo. Hãy gọi `close()` hoặc lifecycle stop của pool đúng owner trước khi cleanup driver.

Nếu DataSource do JNDI Resource của Tomcat tạo, đừng tự đóng một pool dùng chung sai phạm vi. Phải biết tài nguyên thuộc Context hay phạm vi server/global và cleanup theo tài liệu của pool/Context.

## 8. Leak qua thư viện trong Common hoặc Shared

### 8.1. Static cache giữ object thuộc webapp

Một thư viện nằm ở `$CATALINA_BASE/lib` có vòng đời dài hơn WebappClassLoader. Ví dụ thư viện này có một cache tĩnh:

~~~java
// Class được nạp bởi Common ClassLoader.
public final class GlobalRegistry {

    private static final java.util.Map<String, Object> HANDLERS =
        new java.util.concurrent.ConcurrentHashMap<>();

    public static void register(String name, Object handler) {
        HANDLERS.put(name, handler);
    }

    public static void unregister(String name) {
        HANDLERS.remove(name);
    }
}
~~~

Nếu webapp đăng ký một object `OrdersHandler` mà không unregister khi stop, `HANDLERS` giữ object của webapp:

~~~text
Common ClassLoader
  -> GlobalRegistry.HANDLERS
    -> OrdersHandler (WebappClassLoader đời cũ)
      -> class OrdersHandler
        -> WebappClassLoader đời cũ
~~~

Khi ứng dụng redeploy, registry có thể có thêm handler mới trong khi handler cũ vẫn giữ lại. Với key không đổi, `put` có thể thay value cũ và giải phóng nó, nhưng không nên dựa vào điều đó: key/version khác, callback list hoặc cache phụ vẫn có thể giữ reference.

### 8.2. Dùng registration handle và unregister

Thiết kế registry tốt nên trả về một handle có thể đóng:

~~~java
public interface Registration extends AutoCloseable {
    @Override
    void close();
}
~~~

Ứng dụng giữ `Registration` và gọi `close()` khi Context dừng. Điều này giúp loại bỏ callback, listener hoặc cache entry theo đúng ownership. Đối tượng do thư viện Common giữ không được sống lâu hơn Context nếu nó tham chiếu webapp class.

### 8.3. ServiceLoader và TCCL

Thư viện dùng chung đôi khi gọi `ServiceLoader.load(MyService.class)` và dùng TCCL để tìm implementation trong webapp. Nếu ServiceLoader hoặc provider được cache ở singleton của Common, cache này có thể giữ các provider do webapp tạo.

Cần:

- Xác định classloader dùng để tìm provider.
- Không lưu provider webapp vào cache toàn JVM mà thiếu cơ chế hủy.
- Gỡ provider/registration khi Context dừng.
- Khôi phục TCCL sau khi gọi thư viện.
- Tránh dùng một static map keyed bằng `ClassLoader` nếu không có cleanup rõ ràng.

`WeakHashMap<ClassLoader, Value>` không tự giải quyết leak khi chính `Value` giữ tham chiếu mạnh ngược đến key/classloader. Hãy dùng cách quản lý vòng đời rõ ràng thay vì chỉ thay loại map.

## 9. Các registry khác dễ bị bỏ quên

Một ứng dụng hoặc thư viện có thể đăng ký resource trong registry sống lâu:

| Registry/tài nguyên | Đường giữ reference | Cleanup cần làm |
|---|---|---|
| `MBeanServer` | MBean instance thuộc webapp | `unregisterMBean` với đúng ObjectName |
| Listener toàn JVM | Callback giữ object webapp | Unregister listener khi Context stop |
| Logging backend | Appender hoặc async logging worker | Stop appender/context theo framework |
| Timer, scheduler | Thread và task giữ Runnable | Cancel và shutdown executor |
| RMI/JMX service | Exported object hoặc callback | Unexport/unregister theo API |
| Shutdown hook | JVM giữ hook thread | Remove hook nếu ứng dụng tự đăng ký và vẫn hợp lệ |
| Cache trong thư viện dùng chung | Static map giữ class/object | Evict đúng entry của Context |
| HTTP client, messaging client | Pool, callback và worker riêng | Close client và ngừng worker |

Không gọi cleanup của tài nguyên do container sở hữu chỉ vì ứng dụng từng truy cập nó. Nguyên tắc là **thành phần tạo và đăng ký resource chịu trách nhiệm tháo bỏ nó**, trừ khi hợp đồng framework quy định khác.

## 10. Tomcat hỗ trợ phát hiện và giảm classloader leak

Tomcat có một số cơ chế bảo vệ, nhưng chúng không thay thế cleanup trong ứng dụng.

### 10.1. JreMemoryLeakPreventionListener

`org.apache.catalina.core.JreMemoryLeakPreventionListener` khởi tạo trước một số singleton của Java Runtime khi TCCL là Common, giúp tránh trường hợp lần đầu khởi tạo singleton xảy ra dưới TCCL của webapp.

Một ví dụ liên quan là `driverManagerProtection`, mặc định được bật trong Tomcat 10.1, giúp chủ động khởi tạo DriverManager. Listener này đặt ở cấp `Server`.

Nhiều bản phân phối Tomcat đã có listener trong `server.xml`. Hãy kiểm tra cấu hình thực tế trước khi thêm để tránh khai báo thừa.

### 10.2. ThreadLocalLeakPreventionListener

`org.apache.catalina.core.ThreadLocalLeakPreventionListener` giúp đổi mới thread trong các Tomcat Executor pool khi Context dừng. Thread đang bận được thay thế sau khi hoàn tất task và quay về pool.

Ví dụ cấu hình ở cấp Server:

~~~xml
<Server port="-1">
    <Listener
        className="org.apache.catalina.core.ThreadLocalLeakPreventionListener" />

    <!-- Các Listener, Service, Connector và Engine khác -->
</Server>
~~~

Đây là đoạn minh họa vị trí khai báo, không phải `server.xml` hoàn chỉnh để thay trực tiếp. Listener chỉ có hiệu lực với các Context cho phép `renewThreadsWhenStoppingContext` và các executor phù hợp. Nó không quản lý mọi thread tự tạo bởi ứng dụng.

### 10.3. Các thuộc tính bảo vệ ở Context

Một số thuộc tính của Context trong Tomcat 10.1 liên quan leak:

~~~xml
<Context
    renewThreadsWhenStoppingContext="true"
    clearReferencesThreadLocals="true"
    clearReferencesStopThreads="false" />
~~~

Ý nghĩa:

- `renewThreadsWhenStoppingContext`: cho phép cơ chế renew thread của Executor liên quan khi Context dừng, nếu listener thích hợp được cấu hình.
- `clearReferencesThreadLocals`: yêu cầu Tomcat thử dọn tham chiếu ThreadLocal liên quan webapp. Trong Tomcat 10.1, mặc định là `true`.
- `clearReferencesStopThreads`: nếu bật, Tomcat có thể cố dừng thread webapp bằng phương pháp `Thread.stop()` đã bị deprecated và có nguy cơ gây bất ổn. Mặc định là `false`, không khuyến nghị bật trong production.

**Không bật `clearReferencesStopThreads=true` như cách sửa leak thường ngày.** Hãy sửa lifecycle của task và executor. Hãy xác minh tên thuộc tính, giá trị mặc định và giới hạn trên đúng phiên bản Tomcat đang vận hành.

### 10.4. Giới hạn của cơ chế tự động

Tomcat có thể log hoặc thử loại bỏ một số tham chiếu đã biết, ví dụ JDBC driver hoặc ThreadLocal. Tuy nhiên:

- Không thể buộc mọi task bị kẹt I/O chấm dứt một cách an toàn.
- Không thể biết mọi singleton hoặc static cache của thư viện bên thứ ba.
- Không thể tự đóng mọi resource thuộc framework.
- Có thể không phát hiện một đường tham chiếu gián tiếp qua nhiều object.
- Kỹ thuật dọn reference bằng reflection phụ thuộc khả năng truy cập của JVM/module và phiên bản Tomcat.

Sau khi thấy cảnh báo leak, cần tìm nguyên nhân và sửa trong ứng dụng hoặc thư viện, không chỉ tắt log.

## 11. Log Tomcat thường báo gì?

Một số kiểu thông báo điển hình khi webapp stop/reload:

| Dấu hiệu log | Ý nghĩa có thể |
|---|---|
| Web application registered JDBC driver but failed to unregister | Driver của ứng dụng chưa deregister |
| Web application appears to have started a thread but failed to stop it | Thread ứng dụng vẫn sống sau Context stop |
| ThreadLocal key/value created by web application | Tomcat phát hiện tham chiếu ThreadLocal có khả năng giữ classloader |
| Illegal access to stopped web application | Một thread/callback cũ cố nạp class hoặc resource sau khi Context đã dừng |
| Metaspace tăng sau nhiều lần reload | Có thể còn classloader cũ, cần kiểm tra heap dump và GC roots |

Thông báo cảnh báo là bằng chứng quan trọng nhưng chưa phải kết luận cuối. Có trường hợp Tomcat đã cleanup được một phần; cũng có trường hợp leak chưa được Tomcat phát hiện. Hãy đối chiếu timestamp, tên Context, thread name và phiên bản ứng dụng.

### 11.1. Không che giấu lỗi bằng restart liên tục

Restart toàn JVM thường làm biến mất classloader cũ vì toàn bộ process dừng. Điều này có thể khôi phục dịch vụ tạm thời nhưng không sửa nguyên nhân. Khi ứng dụng tiếp tục reload/deploy thường xuyên, leak sẽ trở lại.

## 12. Chẩn đoán bằng thread dump

### 12.1. Lấy thread dump khi nghi ngờ thread còn sống

Trên server có JDK tools, chọn đúng PID Tomcat:

~~~bash
jcmd <PID> Thread.print -l
~~~

Có thể thay bằng:

~~~bash
jstack -l <PID>
~~~

Ghi lại thread dump trước khi redeploy và sau khi redeploy. So sánh thread name, state, stack trace và class thuộc phiên bản ứng dụng cũ.

Cần chú ý:

- Thread có tên ứng dụng cũ.
- Thread đang chạy code của `WEB-INF/classes` hoặc JAR trong `WEB-INF/lib`.
- Thread scheduler, HTTP client hoặc database cleanup worker chưa dừng.
- Thread đang WAITING trong queue của executor đã không còn chủ sở hữu.
- Thread cố gọi class của Context đã stop.

Thread dump thông thường hiển thị stack/state nhưng không phải lúc nào cũng hiện TCCL hoặc toàn bộ `ThreadLocalMap`. Muốn chứng minh đường giữ tham chiếu, thường cần heap dump hoặc công cụ chuyên dụng.

### 12.2. Phân biệt thread hợp lệ và thread leak

Tomcat worker có thể ở trạng thái WAITING khi rảnh. Không coi mọi thread WAITING là bị treo. Hãy kết hợp:

- Vòng đời Context đã dừng hay chưa.
- Thread có được tạo bởi app hay container.
- Stack trace đang chạy code phiên bản cũ hay không.
- TCCL và đường reference đến WebappClassLoader cũ.
- Thread còn tồn tại sau nhiều chu kỳ redeploy hay không.

## 13. Chẩn đoán bằng heap dump và Metaspace

### 13.1. Lấy số liệu trước/sau deploy

Ghi nhận tại cùng các mốc:

1. Sau khi JVM warm-up và ổn định.
2. Sau lần deploy/reload đầu.
3. Sau nhiều lần redeploy.
4. Sau chu kỳ GC phù hợp.

Theo dõi heap, Metaspace, số loaded class và thread count. Số đo tăng liên tục đáng nghi hơn một snapshot đơn lẻ.

Các lệnh chẩn đoán phổ biến:

~~~bash
jcmd <PID> VM.classloaders
jcmd <PID> VM.metaspace
jcmd <PID> Thread.print -l
~~~

Tùy phiên bản JDK, command và option có thể khác. Dùng `jcmd <PID> help` để xác nhận lệnh hỗ trợ trên JVM thực tế.

### 13.2. Heap dump và Path to GC Roots

Khi đủ quyền và dung lượng, có thể lấy heap dump:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-leak.hprof
~~~

Heap dump có thể chứa dữ liệu nhạy cảm, credential và object của người dùng. Hãy lưu ở nơi được bảo vệ, hạn chế truy cập và xóa theo chính sách. Thao tác dump có thể ảnh hưởng hiệu năng hoặc gây pause; lên kế hoạch phù hợp với môi trường.

Mở dump bằng công cụ như Eclipse Memory Analyzer (MAT):

1. Tìm `org.apache.catalina.loader.ParallelWebappClassLoader` hoặc `WebappClassLoaderBase`.
2. Kiểm tra có nhiều instance loader thuộc cùng Context đã stop không.
3. Xem các class/object được nạp bởi loader cũ.
4. Chạy `Path to GC Roots`, thường loại weak/soft/phantom references để tìm strong reference đáng nghi.
5. Phân loại root là Thread, static field, DriverManager, MBeanServer hay cache.
6. Truy ngược đến code hoặc thư viện đã tạo reference.

Không kết luận classloader leak chỉ vì thấy nhiều classloader trong một heap dump khi vẫn có nhiều Context hoạt động hợp lệ. Mỗi Context hoạt động có classloader riêng và có thể tồn tại song song với parallel deployment.

### 13.3. Manager find leaks

Tomcat Manager có chức năng tìm web application đã stop/reload nhưng classloader cũ vẫn hiện diện. Chức năng này có thể yêu cầu GC đầy đủ và ảnh hưởng hệ thống. Chỉ chạy trong môi trường test hoặc maintenance window được kiểm soát, và xác nhận kết quả bằng profiler/heap dump.

Không mở public Tomcat Manager hoặc JMX để dùng công cụ chẩn đoán. Chỉ cho phép người vận hành trong mạng quản trị có xác thực.

## 14. Phương pháp xác định nguyên nhân theo GC root

| GC root/đường tham chiếu trong dump | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `Thread.contextClassLoader` → webapp loader cũ | Thread sống lâu mang TCCL cũ | Dừng thread, khôi phục TCCL nếu thay tạm |
| `Thread.target` / Runnable → class webapp | Executor/timer chưa shutdown | Gắn lifecycle với Context, giới hạn và hủy task |
| `Thread.threadLocals` → value webapp | Không gọi `ThreadLocal.remove()` | Cleanup trong `finally` trên đúng thread |
| `DriverManager` registry → JDBC Driver | Driver không được deregister | Dùng listener cleanup driver của webapp |
| Static map của Common → object webapp | Cache/callback giữ object từ ứng dụng | Unregister/evict đúng registration |
| `MBeanServer` → MBean webapp | MBean không unregister | Hủy đăng ký khi Context stop |
| Logger/Appender/scheduler → webapp | Backend logging hoặc client chưa đóng | Stop context/appender/pool theo framework |
| Registry → `ServiceLoader`/provider | Provider bị cache ở loader sống lâu | Clear cache và gỡ provider theo lifecycle |

Ưu tiên sửa **đường giữ tham chiếu đầu tiên** từ thành phần sống lâu đến object webapp. Chỉ đặt value bằng `null` ở một field ngẫu nhiên sẽ không giải quyết được nếu registry hoặc thread khác vẫn giữ object.

## 15. Quy trình xử lý sự cố classloader leak ở production

### Bước 1: Ghi nhận sự kiện

Xác định Context path, WAR version, thời điểm reload/undeploy, PID JVM, phiên bản Java/Tomcat và mức tăng heap/Metaspace. Thu thập log warnings cùng khoảng thời gian.

### Bước 2: Khoanh vùng nguồn tham chiếu

Bắt đầu từ dấu hiệu dễ thấy:

- Log cảnh báo thread → thread dump.
- Log cảnh báo JDBC → kiểm tra driver registration và pool lifecycle.
- Log ThreadLocal → rà soát Filter, interceptor, tracing/security context.
- Không có log rõ ràng → heap dump, old classloader và Path to GC Roots.
- Static reference từ Common → rà soát cache/registry/JMX ở phạm vi server.

### Bước 3: Tìm chủ sở hữu resource

Với mỗi object/registry:

- Ai tạo nó?
- Nó được đăng ký khi nào?
- Nó thuộc Context, framework, Tomcat hay JVM?
- Ai phải đóng/unregister?
- Callback cleanup có được gọi khi Context dừng không?
- Có giới hạn thời gian để task dừng không?

### Bước 4: Sửa và kiểm tra tại staging

Tạo test redeploy nhiều lần với cùng workload; theo dõi thread count, Metaspace và số old classloader sau GC. Nếu đường giữ tham chiếu cũ vẫn còn, tiếp tục tìm GC root khác.

### Bước 5: Rollout và xác minh

Triển khai dần, xác minh warning không tái xuất hiện, throughput/latency ổn định, không làm hỏng việc cleanup của ứng dụng khác và không deregister nhầm tài nguyên dùng chung.

Không khởi động lại toàn cluster chỉ để “xóa Metaspace” nếu có thể bảo đảm tính sẵn sàng bằng rolling restart sau khi đã có bản sửa.

## 16. Bài lab: tạo và sửa leak có kiểm soát

Mục tiêu là quan sát một WebappClassLoader cũ bị giữ lại sau redeploy rồi chứng minh nguyên nhân đã được sửa.

### 16.1. Chuẩn bị

Dùng Tomcat 10.1 + Java 17/21 trong môi trường lab. Tạo ứng dụng WAR `leak-lab.war` có endpoint health và Listener theo dõi init/destroy. Tạo thư mục riêng để lưu log và heap dump.

### 16.2. Kịch bản A: background thread leak

1. Thêm một thread chạy vô hạn trong listener, không có cleanup.
2. Deploy WAR và gọi endpoint để khởi động tác vụ.
3. Reload Context vài lần bằng Tomcat Manager hoặc quy trình deploy lab.
4. Kiểm tra log cảnh báo và thread dump; có thể thấy nhiều thread ứng dụng cũ.
5. Lấy heap dump, tìm đường GC root từ thread đến WebappClassLoader cũ.
6. Sửa listener để có cờ dừng, cancel, `shutdown()` và `awaitTermination()` hữu hạn.
7. Lặp lại chu kỳ redeploy, so sánh thread count và old loader.

Chỉ chạy kịch bản lỗi trong JVM lab. Nếu phải kết thúc cưỡng bức tiến trình thử nghiệm, không dùng dữ liệu thật hoặc dịch vụ dùng chung.

### 16.3. Kịch bản B: ThreadLocal leak

1. Tạo Filter lưu một object webapp vào `ThreadLocal` nhưng cố ý không gọi `remove()`.
2. Gửi nhiều request qua các worker Tomcat.
3. Redeploy và quan sát log cùng heap dump.
4. Thêm `try/finally` với `remove()`.
5. Kiểm tra lại dưới cùng tải và cùng số chu kỳ redeploy.

Nếu không thấy leak ngay, không có nghĩa code an toàn: ThreadLocalMap có thể đã dọn entry cũ hoặc Tomcat đã renew thread. Hãy dựa vào đường tham chiếu và behavior của code thay vì chỉ kỳ vọng một cảnh báo cụ thể xuất hiện.

### 16.4. Kịch bản C: JDBC driver hoặc thư viện dùng chung

Với một driver giả lập hoặc registry Common trong lab:

1. Đăng ký object thuộc webapp vào một registry có vòng đời JVM.
2. Redeploy và tìm object cũ trong heap dump.
3. Bổ sung unregister ở `contextDestroyed()`.
4. Lặp lại kiểm tra và xác minh registry không còn giữ object cũ.

Ưu tiên registry giả lập hơn việc tác động vào driver thật của database đang dùng chung.

### 16.5. Bảng thu thập bằng chứng

| Chỉ số | Trước sửa | Sau sửa |
|---|---|---|
| Số thread của ứng dụng cũ sau redeploy | Ghi số đo | Ghi số đo |
| Số WebappClassLoader cũ còn reachable | Ghi số đo | Ghi số đo |
| Metaspace sau các chu kỳ tương đương | Ghi số đo | Ghi số đo |
| Cảnh báo JDBC/ThreadLocal/thread trong log | Ghi log | Ghi log |
| Đường GC root tới loader cũ | Ghi đường tham chiếu | Không còn đường giữ ngoài ý muốn |
| Context stop hoàn tất đúng timeout | PASS/FAIL | PASS/FAIL |

## 17. Checklist phòng ngừa trước khi phát hành WAR

- [ ] Mọi executor, scheduler, Timer và message consumer do ứng dụng tạo có owner rõ ràng.
- [ ] Listener/Bean lifecycle thực hiện stop/close với deadline hữu hạn.
- [ ] Mọi task dài có timeout/cancellation và phản ứng với interrupt.
- [ ] TCCL thay đổi tạm được khôi phục trong `finally`.
- [ ] Mọi `ThreadLocal.set()` có đường `remove()` trên cùng thread, kể cả khi exception xảy ra.
- [ ] Async task và callback có cleanup ở chính worker/dispatch tương ứng.
- [ ] JDBC driver do webapp đăng ký được deregister khi Context dừng.
- [ ] DataSource/pool được đóng bởi đúng thành phần tạo ra nó.
- [ ] Cache và registry trong Common/Shared không giữ callback/object webapp sau unload.
- [ ] MBean, listener, logging appender, shutdown hook và SPI registration được hủy đúng lifecycle.
- [ ] Tomcat memory-leak prevention listener và Context options đã được kiểm tra theo phiên bản.
- [ ] Không bật `clearReferencesStopThreads=true` như biện pháp chính trong production.
- [ ] Đã kiểm thử redeploy nhiều lần và quan sát Metaspace, thread count, log cùng old classloader.
- [ ] Có phương án thu thập heap/thread dump an toàn khi cần điều tra.

## 18. Những điều cần ghi nhớ

1. **Classloader leak là vấn đề reachability:** classloader cũ còn bị GC root giữ sau khi webapp unload.
2. **Vòng đời phải rõ ràng:** resource do Context tạo phải dừng hoặc unregister khi Context dừng.
3. **Thread và TCCL là nguồn leak phổ biến:** task không dừng hoặc context loader cũ được giữ trên thread sống lâu.
4. **ThreadLocal cần remove trên đúng thread:** đặc biệt với worker Tomcat tái sử dụng, async và thread pool.
5. **DriverManager tồn tại ở JVM:** driver do webapp đăng ký cần được deregister đúng quyền sở hữu.
6. **Common/Shared sống lâu hơn Webapp:** static cache và callback trong thư viện dùng chung không được giữ object của lần deploy cũ.
7. **Tomcat hỗ trợ nhưng không thể sửa mọi lỗi:** listener và tùy chọn clear references chỉ giảm một số kiểu leak.
8. **Cần bằng chứng:** so sánh nhiều lần redeploy và dùng Path to GC Roots để tìm đúng đường tham chiếu.

Sau bài học, người học cần phân biệt classloader leak với tải heap/Metaspace bình thường, nhận diện nguồn leak qua thread, ThreadLocal, JDBC và thư viện dùng chung, viết cleanup đúng vòng đời Servlet Context, sử dụng cơ chế phòng ngừa của Tomcat một cách thận trọng và thiết lập bài lab chứng minh bản sửa bằng thread dump, heap dump cùng metric.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): hệ phân cấp classloader, Common/Shared và Webapp.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): các thuộc tính `renewThreadsWhenStoppingContext`, `clearReferencesThreadLocals`, `clearReferencesStopThreads`.
- [Apache Tomcat 10.1 — Lifecycle Listener Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): `JreMemoryLeakPreventionListener` và `ThreadLocalLeakPreventionListener`.
- [Apache Tomcat 10.1 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): `DriverManager`, service provider, JDBC driver và memory leak.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): reload, undeploy và chức năng chẩn đoán leak.
- [Apache Tomcat 10.1 — Loader Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html): WebappLoader và phạm vi nạp class/resource.

