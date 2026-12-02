# Rò rỉ bộ nhớ sau nhiều lần redeploy

Một ứng dụng Java trên Apache Tomcat có thể ổn định sau khi khởi động, nhưng bộ nhớ JVM lại tăng sau mỗi lần **reload, redeploy, undeploy rồi deploy lại WAR**. Sau vài chục vòng, Metaspace tăng, GC hoạt động nhiều, số thread bất thường, request latency xấu đi hoặc container bị OOMKilled. Restart toàn bộ Tomcat có thể đưa tài nguyên về bình thường, song nếu nguồn rò rỉ chưa sửa thì các lần redeploy sau vẫn tái diễn.

Trong chương **Bộ nhớ và JVM** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, bài học này giải thích **classloader leak** — một `WebappClassLoader` thuộc phiên bản WAR đã dừng vẫn bị giữ bởi một đường tham chiếu mạnh, khiến JVM không thể thu hồi các đối tượng và class metadata tương ứng. Ta sẽ phân biệt heap leak với Metaspace/native memory, truy tìm những nguồn giữ tham chiếu như thread, `ThreadLocal`, JDBC, JMX, scheduler, logging, HTTP client, WebSocket và caches; thực hành cleanup qua Jakarta Servlet lifecycle; sử dụng những bảo vệ có sẵn của Tomcat; cuối cùng xác minh bằng JMX, GC logs, `jcmd`, JFR, heap dump và GC roots.

**Mục tiêu:** sau khi Context cũ dừng hẳn, không còn tài nguyên do nó sở hữu hoạt động, và classloader cũ có thể được GC khi không còn strong reference. “Có thể được GC” khác với “GC phải thu ngay sau khi undeploy”; class unloading phụ thuộc thời điểm và trạng thái JVM.

Các ví dụ dựa trên **Tomcat 11.0.29** (Jakarta Servlet 6.1) và JDK hỗ trợ. Tùy Tomcat/JDK/GC và framework, tên class, thuộc tính và hành vi có thể khác. Các tác vụ heap dump, forced GC hay fault injection chỉ nên chạy trong staging hoặc trong cửa sổ production được phê duyệt sau khi đánh giá latency, disk, bảo mật và rollback.

## 1. Tại sao redeploy có thể để lại bộ nhớ?

### 1.1. Classloader theo từng ứng dụng web

Tomcat tách classloader của container và các WAR:

```text
                   Bootstrap / Platform / System
                               |
                             Common
                       +-------+-------+
                       |               |
           WebappClassLoader A   WebappClassLoader B
              /orders              /billing
```

`WEB-INF/classes` và `WEB-INF/lib` của một WAR được nạp trong classloader ứng dụng phù hợp. Khi Context `/orders` stop rồi deploy WAR mới, một instance classloader khác có thể được tạo:

```text
Before: /orders release 001 -> WebappClassLoader @A
Stop:   Context release 001 is stopped
After:  /orders release 002 -> WebappClassLoader @B

Expected: old @A unreachable -> GC can reclaim
Leak:     external strong reference -> old @A remains reachable
```

Các classloader cũ nếu vẫn còn reachable sẽ giữ class metadata và những object graphs liên quan. Mỗi redeploy có thể tạo thêm một thế hệ bị giữ lại ngay cả khi người dùng chỉ thấy phiên bản WAR mới.

### 1.2. Một GC root đủ giữ cả classloader

```mermaid
flowchart LR
    G[GC root: live Thread] --> C[Thread.contextClassLoader]
    C --> W[Old WebappClassLoader]
    W --> K[Classes and metadata]
    W --> O[Resources and linked objects]
```

Hoặc:

```text
GC Root: Tomcat worker Thread
  -> Thread.threadLocals
  -> Value loaded by old WAR
  -> Class -> defining WebappClassLoader @old
```

Đối tượng trực tiếp giữ tham chiếu có thể rất nhỏ, nhưng nó chặn việc thu gom một đồ thị bộ nhớ lớn. Vì vậy không chỉ tìm đối tượng chiếm nhiều bytes; cần tìm **retaining path đến GC root**.

### 1.3. Không phải classloader cũ nào cũng là leak

- Webapp có request hoặc Servlet async chưa hoàn tất.
- Pool đang trong grace period đóng resource.
- GC chưa có cơ hội unload classes.
- Parallel deployment giữ phiên bản cũ có chủ đích cho HttpSessions.
- Framework có warm-up caches tồn tại hợp lệ trong Context hiện hành.

Kết luận leak cần **Context đã stop**, thời gian quan sát hợp lý, số vòng redeploy có kiểm soát và bằng chứng đường tham chiếu giữ classloader cũ.

## 2. Phân biệt heap, Metaspace và native memory

### 2.1. Java heap

Heap chứa object thường: cache, collections, ThreadLocal values, session state, request/response data, thư viện application. Dấu hiệu rò rỉ heap: retained objects hoặc used heap **sau những GC có ý nghĩa tương đương** tăng đều qua các lần stop/deploy trong cùng workload.

Heap tăng nhanh lúc nạp classes và khởi tạo pool rồi ổn định không tự là leak. Đánh giá slope sau warm-up và sau GC, không chỉ nhìn heap committed.

### 2.2. Metaspace và class metadata

HotSpot thường lưu metadata của class ở **Metaspace** thuộc native memory, cùng các vùng liên quan như Compressed Class Space tùy JVM. Classloader còn giữ sống có thể ngăn classes được unload:

```text
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
```

Chỉ tăng `-Xmx` không chữa Metaspace leak. Tăng `-XX:MaxMetaspaceSize` có thể trì hoãn sự cố nhưng không loại bỏ root giữ loader.

### 2.3. Native memory, thread stacks và RSS

Một Webapp leak qua thread hoặc HTTP client còn có thể làm tăng:

- Stack/native state của threads và timers.
- Direct buffers, native allocators, SSL state.
- JIT code cache hoặc mapped files.
- OS socket buffers và file descriptors.
- RSS/cgroup memory usage.

Vì vậy heap sau GC ổn định nhưng RSS tăng không tự chứng minh không leak. Quan sát heap, metaspace, direct/native, thread counts và OS/container metrics cùng lúc.

### 2.4. Bảng gợi ý

| Dấu hiệu | Nghi ngờ đầu tiên | Kiểm tra |
|---|---|---|
| Old WebappClassLoaders tăng mỗi redeploy | Loader retention | Heap roots/dominator |
| Metaspace tăng bậc thang | Loader/classes chưa unload | Classloader stats + GC |
| Thread count tăng theo vòng deploy | Executor/Timer không shutdown | Thread dump, owner, TCCL |
| Heap-after-GC tăng theo traffic | Cache/session/queue leak | Heap histogram và retained sizes |
| RSS tăng, heap ổn | Direct/native/threads/mmap | NMT + OS/cgroup |
| FD tăng | Socket/file/resource leak | OS FD và pool metrics |
| Usage tăng rồi giảm sau warm-up | Có thể bình thường | Repeat cycles và GC baseline |

## 3. Vì sao restart JVM chữa triệu chứng nhưng redeploy không?

Restart toàn tiến trình sẽ kết thúc tất cả threads và classloaders trong process; OS thu hồi resources của process. Redeploy một Context phải cleanup **trong JVM còn chạy**. Một singleton thuộc Common classloader, global JMX registry hay thread chưa dừng không biến mất chỉ vì WAR bị thay.

Ví dụ một WAR nạp nhiều classes và tạo một scheduler thread mỗi lần init nhưng không dừng khi destroy:

```text
Cycle 0: current loader only
Cycle 1: current loader + 1 old loader
Cycle 2: current loader + 2 old loaders
Cycle 3: current loader + 3 old loaders
...
Cycle N: current loader + N old loaders
```

Đây là mô hình giả định, không phải lượng memory mặc định của Tomcat. Trong thực tế có thể có nhiều roots cùng giữ một loader; sửa một nguyên nhân chưa chắc đủ.

**Parallel deployment lưu ý:** Tomcat có thể giữ hai versions hợp lệ của cùng context path (ví dụ `orders##001.war` và `orders##002.war`). Chỉ đánh giá leak sau khi bản cũ thật sự stop/undeploy, không chỉ khi file WAR mới xuất hiện.

## 4. Bản đồ những nguồn giữ classloader cũ

| Source | Vì sao giữ old WAR | Hướng sửa |
|---|---|---|
| Application-created Thread | Live Thread → TCCL/Runnable/stack | Stop, interrupt/join trong giới hạn |
| Executor/ScheduledExecutor | Worker + queued tasks | Cancel, shutdown, await |
| Java Timer | TimerThread + TimerTask | `cancel()` và purge khi thích hợp |
| ThreadLocal trên Tomcat worker | ThreadLocalMap → webapp value/class | `remove()` ở finally mỗi task |
| Static registry ở Common | Parent singleton → webapp callback | Unregister trong teardown |
| JDBC DriverManager | JVM-wide driver registration | Deregister app-owned driver |
| App-owned JDBC pool | Maintenance thread/connections/MBeans | `close()` pool, stop clients |
| JMX MBeanServer | Registered MBean class loaded by WAR | Unregister app-owned ObjectName |
| Logback/Log4j async | Appender threads, context, MDC | Stop logger context và clear MDC |
| HTTP client | Connection cleanup thread/executor | Close client/connection manager |
| Broker consumer/listener | Callback registered in shared bus | Unsubscribe/stop consumer |
| Metrics/tracing callbacks | Registry/agent retains app object | Unregister and shutdown |
| WebSocket/Servlet async | Long-lived sessions/tasks/callbacks | Close/complete and cleanup |
| Reflection/SPI caches | Parent/shared cache holds Class<?> | Official cache cleanup APIs |
| Native/JNI resources | JVM-global native state | Design lifecycle; often process isolation |

Bảng dùng để đặt giả thuyết, không khẳng định mọi thư viện tự động bị leak. Xác định **owner** và **đường giữ tham chiếu thật** trước khi can thiệp.

## 5. Thread Context ClassLoader (TCCL) là nguồn leak phổ biến

### 5.1. Thread kế thừa context classloader

Khi Tomcat thực thi mã WAR, worker thread thường có TCCL ứng với webapp để tải resources/SPI. Thread được tạo từ mã đó có thể **kế thừa TCCL**. Nếu ứng dụng tự tạo thread rồi không dừng:

```java
Thread worker = new Thread(() -> {
    while (true) {
        performBackgroundWork();
    }
}, "orders-background-worker");
worker.start();
```

Thread còn sống sau Context stop; nó có thể giữ `WebappClassLoader` cũ qua TCCL, Runnable, stack hoặc callback.

### 5.2. Đổi TCCL không thay stop thread

```java
worker.setContextClassLoader(ClassLoader.getSystemClassLoader());
```

Không được coi là “fix” tổng quát. Nếu Runnable và thread state vẫn thuộc WAR, strong references vẫn tồn tại. Việc đổi TCCL tùy tiện còn có thể phá SPI lookup, resource loading.

**Fix:** dừng task, stop thread/executor, chờ có deadline và giải phóng object graph. Không dùng `Thread.stop()` hoặc ép cắt thread không an toàn.

### 5.3. Daemon thread vẫn giữ classloader

`thread.setDaemon(true)` chỉ thay điều kiện kết thúc JVM; nó không tự chấm dứt thread lúc redeploy. Một daemon thread sống nhiều giờ có thể giữ các phiên bản classloader cũ như thread thường.

### 5.4. Thread dump và giới hạn chứng cứ

Nếu sau mỗi redeploy số thread tên `orders-worker-*` tăng, nghi ngờ worker leak; nhưng thread dump chủ yếu cho stack và state, không luôn hiển thị TCCL. Cần heap roots/JFR/diagnostic phù hợp để chứng minh thread giữ loader nào.

## 6. ThreadLocal trên Tomcat worker threads

### 6.1. Cơ chế

ThreadLocal values gắn với **Thread** đang chạy, không tự động gắn với HTTP request. Worker thread có thể được Tomcat tái sử dụng qua nhiều request và nhiều đời Context.

```mermaid
flowchart TD
    T[GC Root: Tomcat worker thread] --> M[Thread.threadLocals]
    M --> V[Value: old OrderRequestContext]
    V --> K[Class loaded by old WAR]
    K --> L[Old WebappClassLoader]
```

Điều này cũng có thể xảy ra khi `ThreadLocal` key nằm trong Common library nhưng value thuộc WebappClassLoader, hoặc thông qua value gián tiếp.

### 6.2. Ví dụ sai

```java
final class TenantHolder {
    static final ThreadLocal<TenantContext> CURRENT = new ThreadLocal<>();

    static void enter(TenantContext tenant) {
        CURRENT.set(tenant);
    }

    // BUG: không có remove.
}
```

Nếu request làm `enter()` rồi kết thúc mà không cleanup, value vẫn gắn với thread.

### 6.3. Cách đúng: finally và remove

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public final class TenantFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        try {
            TenantHolder.enter(resolveTenant(request));
            chain.doFilter(request, response);
        } finally {
            TenantHolder.CURRENT.remove();
        }
    }

    // resolveTenant là phương thức ứng dụng cần triển khai.
}
```

`set(null)` không tương đương `remove()` về cấu trúc ThreadLocalMap. Với async dispatch, callback hoặc executor khác thread, phải quản lý context **theo từng thread/task**; không giả định Filter finally sẽ dọn tất cả threads khác.

### 6.4. MDC, security context và ORM ThreadLocal

Framework logging MDC, tenant context, transaction/session holders, security context có thể dùng ThreadLocal. Nên gọi API cleanup được framework công bố ở cuối request/task, kể cả khi xảy ra exception. Không dùng `InheritableThreadLocal` để tự truyền context qua thread pools nếu không có cleanup/propagation contract.

## 7. Jakarta Servlet lifecycle là nơi quản lý tài nguyên

### 7.1. Listener tiêu chuẩn

Với Tomcat 11:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class AppLifecycle implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Khởi tạo resources theo ownership của ứng dụng.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Ngừng nhận công việc mới, hủy task, đóng pool, unregister.
    }
}
```

`contextDestroyed()` là lifecycle callback khi Context stop theo container. **Không bảo đảm được chạy** khi process crash hoặc bị `SIGKILL`; external leases/locks/consumers cần có thời hạn hoặc cơ chế recovery riêng.

### 7.2. Ví dụ ScheduledExecutorService có cleanup

```java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

@WebListener
public final class OrdersScheduler implements ServletContextListener {
    private ScheduledExecutorService executor;
    private ScheduledFuture<?> future;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        future = executor.scheduleWithFixedDelay(
            this::checkQueue, 5, 30, TimeUnit.SECONDS);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (future != null) future.cancel(true);
        if (executor == null) return;

        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Scheduler did not stop before deadline");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void checkQueue() {
        // Logic mẫu; network calls phải có timeout/cancellation.
    }
}
```

Đây là ví dụ lifecycle, không phải scheduler production đầy đủ. `shutdownNow()` gửi interrupt và trả về các tasks chưa chạy; nó không thể bảo đảm thread chấm dứt nếu task cố tình bỏ qua interrupt hoặc đang kẹt I/O không có timeout.

### 7.3. Thứ tự teardown có ý nghĩa

Với một WAR có scheduler, consumers, HTTP client, pool và tracing:

1. Chuyển sang trạng thái draining, từ chối công việc mới.
2. Hủy lịch sinh task mới; ngừng subscriptions/consumers.
3. Cho request/task in-flight kết thúc trong deadline.
4. Đóng clients, connection pools, app-owned databases/resource handles.
5. Unregister callbacks, listeners, MBeans, metric observers.
6. Flush/stop app-owned logging/tracing theo API của framework.
7. Kiểm tra threads/ThreadLocals được dọn hoặc dừng.

Đừng đóng DB pool trước khi các giao dịch đang chạy có cơ hội hoàn tất/rollback; thứ tự cụ thể phải phản ánh dependency graph.

## 8. JDBC DriverManager, JNDI và connection pools

### 8.1. DriverManager là registry cấp JVM

JDBC driver loaded từ WAR có thể đăng ký vào `java.sql.DriverManager`. Nếu global registry giữ driver instance thuộc classloader cũ sau stop, loader không được unload.

Tomcat có kiểm tra và dọn một số JDBC registrations do webapp tạo lúc stop, nhưng phải xem là **phòng vệ bổ sung**; không thay trách nhiệm cleanup app-owned resources.

### 8.2. App-owned pool phải tự đóng

Một pool do WAR khởi tạo (ví dụ HikariCP) có thể có maintenance thread, background tasks, JMX registration và database sockets. Nếu WAR sở hữu pool, gọi `close()`/shutdown trong lifecycle sau khi ngừng các consumers sử dụng pool.

Nếu Tomcat JNDI DataSource là container-managed hoặc shared, phải tôn trọng **resource owner**: ứng dụng không được đóng global pool đang phục vụ Context khác.

### 8.3. Cảnh báo JDBC là đầu mối chứ không phải toàn bộ nguyên nhân

Một cảnh báo kiểu:

```text
The web application registered the JDBC driver but failed
to unregister it when the web application was stopped.
```

giúp nhận diện vấn đề. Nhưng classloader cũ có thể vẫn bị giữ bởi housekeeper thread, MBean hay callback sau khi DriverManager đã được cleanup. Xem tất cả GC root paths.

### 8.4. Deregister đúng scope

Trong trường hợp đặc biệt phải dọn driver do WAR trực tiếp đăng ký, xác định chính xác driver instances thuộc classloader của WAR và deregister chúng theo contract. **Không xóa toàn bộ JDBC drivers toàn JVM**, vì có thể làm hỏng WAR khác hoặc resource được Common classloader quản lý.

## 9. Logging, JMX và global registries

### 9.1. Logging cũng có background resources

Một WAR có thể dùng Logback, Log4j 2, SLF4J bridges, JUL handlers và async appenders. Các log workers, appenders hoặc MDC ThreadLocal còn sống có thể giữ callbacks/classes thuộc WAR đã dừng.

Tomcat JULI `ClassLoaderLogManager` hỗ trợ quản lý JUL loggers/handlers theo webapp classloader, nhưng **không** tự shutdown mọi logging framework mà WAR mang riêng.

### 9.2. Dọn MDC

```java
try {
    MDC.put("requestId", safeRequestId);
    processRequest();
} finally {
    MDC.remove("requestId");
}
```

Ví dụ dùng API MDC của framework tương ứng; phải import/khởi tạo backend thật trong ứng dụng. Nếu dùng nhiều context keys, cần cleanup tất cả keys do task thêm, không xóa vô điều kiện MDC của một shared operation khác.

### 9.3. JMX MBeanServer có thể giữ class thuộc WAR

```java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
server.registerMBean(bean, objectName);
```

Nếu `bean` được định nghĩa bởi WebappClassLoader, registration tồn tại sau Context stop có thể giữ classloader.

Khi destroy:

```java
if (server.isRegistered(objectName)) {
    server.unregisterMBean(objectName);
}
```

Cần lưu đúng ObjectName và ownership; không unregister Tomcat/platform MBeans hay những MBeans do WAR khác đăng ký.

### 9.4. Observer, metrics và SPI registries

Cùng quy tắc áp dụng cho:

```text
registerListener(listener)  -> unregisterListener(listener)
addObserver(observer)       -> removeObserver(observer)
subscribe(topic, handler)   -> unsubscribe(topic, handler)
registerGauge(callback)     -> unregisterGauge(callback)
registerMBean(bean)         -> unregisterMBean(objectName)
```

Nếu registry thuộc **parent/Common** còn callback thuộc child WAR, tham chiếu từ parent xuống child có thể giữ old classloader. Dọn ở contextDestroyed hoặc lifecycle của framework, không dùng reflection xóa fields nội bộ JVM khi có API chuẩn.


## 10. HTTP clients, Timer, WebSocket và Servlet async

### 10.1. HTTP client được tạo trong WAR

HTTP clients hoặc connection managers có thể tạo threads quét idle connections, DNS refresh, scheduler, callbacks và tracing hooks. Nếu WAR sở hữu client, **đóng client và connection manager** theo API đúng phiên bản sau khi các task đang dùng nó đã dừng.

Không chỉ set `httpClient=null` rồi kỳ vọng pool biến mất. Nếu background thread vẫn giữ reference tới object đó, classloader cũ vẫn bị giữ.

### 10.2. `java.util.Timer` có thread riêng

Timer có `TimerThread` và các `TimerTask`. Cần `cancel()` ở shutdown để không còn scheduled tasks thuộc WAR. Nên cân nhắc `ScheduledExecutorService` có owner và shutdown rõ ràng hơn.

### 10.3. Message consumers và broker listeners

Kafka clients, JMS consumers, MQTT listeners và các SDK khác có thể có poll loop/executor. Context stop cần ngừng subscriptions, stop consumers và chờ in-flight handlers trong deadline.

Trong cluster, nếu một consumer cũ tiếp tục hoạt động sau redeploy, lỗi không chỉ ở memory: nó có thể **xử lý sự kiện trùng**, gửi notification từ logic cũ hoặc giữ database connections ngoài dự kiến.

### 10.4. WebSocket sessions

`jakarta.websocket.Session` và endpoint callbacks thuộc WAR/JVM đang giữ socket. Tomcat dừng Context sẽ cố đóng connections theo lifecycle; ứng dụng vẫn phải giải phóng room subscriptions, send queues, scheduled heartbeats, broker callbacks và state liên quan.

HTTP session replication **không** có nghĩa live WebSocket connection được copy sang JVM khác.

### 10.5. Servlet async

Nếu request gọi `startAsync()` và task không `complete()` hoặc thiếu xử lý timeout/error, application có thể giữ request, response, Context và callbacks lâu hơn mong muốn. Dùng async listener và cancellation policy rõ ràng, tránh lưu `AsyncContext` vào static map không có eviction.

### 10.6. Shutdown hook không thay thế Context teardown

`Runtime.addShutdownHook()` chỉ chạy khi **JVM shutdown** phù hợp. Redeploy một WAR khi JVM vẫn chạy **không kích hoạt JVM shutdown hooks**. Nếu WAR đăng ký một hook thuộc webapp, JVM còn giữ hook Thread object và có thể giữ classloader.

Dừng tài nguyên trong `contextDestroyed()`; chỉ dùng JVM shutdown hooks ở component có ownership JVM-wide hoặc khi hiểu toàn bộ lifecycle và tháo hook khi phù hợp.

## 11. Tomcat phát hiện và hạn chế một số classloader leaks

### 11.1. Những gì xảy ra khi Context stop?

Tomcat `WebappClassLoaderBase` và các lifecycle components có cơ chế kiểm tra/cleanup một số references liên quan:

- Threads tự tạo bởi WAR.
- ThreadLocal key/value thuộc webapp.
- JDBC drivers do webapp nạp.
- Một số JRE caches / resource registries.
- Những objects/callbacks mà container biết ownership.
- Thread renewal để giảm ThreadLocal retention trên container-managed pools.

Tùy loại, Tomcat có thể log WARNING/SEVERE, dọn được một phần references hoặc chỉ phát hiện. **Không có bảo đảm Tomcat sửa được mọi retaining root** do ứng dụng/thư viện tạo ra.

### 11.2. Cảnh báo trong Catalina logs

Ví dụ giản lược, không phải nguyên văn bắt buộc ở mọi release:

```text
The web application [orders] appears to have started a thread
named [orders-scheduler] but has failed to stop it.
This is very likely to create a memory leak.

The web application [orders] registered a JDBC driver
but failed to unregister it when the web application was stopped.

The web application [orders] created a ThreadLocal but failed
to remove it when the web application was stopped.
```

Một cảnh báo giúp **định hướng**, không tự chứng minh leak còn tồn tại mãi. Nếu Tomcat dọn một root nhưng còn root khác, old loader vẫn không unload.

### 11.3. Vì sao không dùng `clearReferencesStopThreads=true`?

Một số thuộc tính Context/classloader có thể yêu cầu Tomcat thử dừng các threads mà webapp không dừng, ví dụ `clearReferencesStopThreads` và `clearReferencesStopTimerThreads`.

**Cưỡng bức stop thread có thể không an toàn**, làm đứt transaction, bỏ lại lock/state dở dang và phá thành phần chung. Tomcat 11 không bật các tùy chọn cưỡng bức stop này mặc định. Giải pháp ưu tiên là sửa ứng dụng để thread tự kết thúc theo cancellation contract.

### 11.4. Không copy tất cả `clearReferences*` từ tài liệu cũ

Một số tài liệu về memory leak protection của Apache Wiki mô tả Tomcat 6/7 lịch sử. Các workaround, defaults và giới hạn JDK internals đã thay đổi. Trên JDK hiện đại, reflective access vào private structures của JDK còn bị module encapsulation hạn chế.

Chỉ bật thuộc tính được tài liệu hóa cho đúng Tomcat version sau khi hiểu đánh đổi. Không dùng `--add-opens` rộng khắp như “biện pháp chữa leak” khi chưa có retaining path rõ.

## 12. Hai listener chống leak trong Tomcat 11

### 12.1. `JreMemoryLeakPreventionListener`

Một số JRE singleton được khởi tạo lần đầu có thể giữ TCCL của thread tại thời điểm khởi tạo. Nếu lần đầu bị trigger từ request thread đang mang WebappClassLoader, singleton sống suốt JVM có thể giữ loader của WAR.

Tomcat `org.apache.catalina.core.JreMemoryLeakPreventionListener` khởi tạo sớm những singleton được biết đến khi TCCL là Common, giảm nguy cơ first-use leak.

Các thuộc tính của Tomcat 11.0.29:

| Thuộc tính | Mục đích | Default |
|---|---|---|
| `driverManagerProtection` | Kích hoạt DriverManager sớm | `true` |
| `urlCacheProtection` | Ngăn một số trường hợp khóa resource/JAR qua URL cache | `true` |
| `appContextProtection` | Workaround liên quan AWT AppContext | `false` |
| `initSeedGenerator` | Khởi tạo seed generator sớm nếu cần | `false` |
| `classesToInitialize` | Danh sách classes được initialize sớm | Rỗng |

Không thêm classes tùy tiện vào `classesToInitialize`; static initializer có side effects và chi phí.

### 12.2. `ThreadLocalLeakPreventionListener`

`org.apache.catalina.core.ThreadLocalLeakPreventionListener` kích hoạt cơ chế **renew threads trong Executor pools** khi một Context stop, nhằm giảm ThreadLocal-related retention. Các active threads được thay lần lượt **khi hoàn thành task và quay lại pool**, không phải bị kill ngay.

Điều kiện theo tài liệu:

- Listener được cấu hình dưới `Server`.
- Context có `renewThreadsWhenStoppingContext="true"` (default Tomcat 11 là true).
- `threadRenewalDelay` của Executor hỗ trợ renewal (không âm).
- Phạm vi pool/threads cần được Tomcat quản lý tương ứng.

Không giả định Listener sẽ dọn ThreadLocal của những Executor do ứng dụng tự tạo ngoài Tomcat pool.

### 12.3. Cấu hình fragment an toàn để tham khảo

```xml
<Server port="-1">
    <Listener className="org.apache.catalina.core.JreMemoryLeakPreventionListener"/>
    <Listener className="org.apache.catalina.core.ThreadLocalLeakPreventionListener"/>

    <!-- Giữ nguyên những Listener, Service và GlobalNamingResources khác. -->
</Server>
```

Đây **không phải** toàn bộ server.xml. `port="-1"` minh họa vô hiệu hóa shutdown TCP port; chính sách thực tế tùy tổ chức. Không chép đè file hiện có hoặc thêm listener trùng.

Nếu Context cần cài tường minh:

```xml
<Context renewThreadsWhenStoppingContext="true"/>
```

Không dùng Context flag để thay `ThreadLocal.remove()` trong code. Dùng listener như **defense in depth**.

### 12.4. Tính năng renewal có chi phí

Nếu shared Executor phục vụ nhiều Context, đổi threads có thể tạo cold-start cost, tăng allocation và tạm làm giảm capacity. Nên kiểm chứng với workload thực, nhất là khi redeploy rất thường xuyên.

## 13. Manager `findleaks`: phát hiện old Context classloaders

### 13.1. Endpoint chính thức

Tomcat Manager hỗ trợ:

```text
GET /manager/text/findleaks
GET /manager/text/findleaks?statusLine=true
```

Lệnh tìm những webapps đã stop/reload/undeploy mà classes của phiên bản cũ vẫn còn được loaded. Nếu `/orders` leak qua nhiều vòng, kết quả có thể lặp lại context path.

### 13.2. Cảnh báo quan trọng từ Tomcat docs

- Diagnostic có thể kích hoạt **full garbage collection**.
- Explicit GC có thể bị tắt bằng JVM options như `-XX:+DisableExplicitGC` hoặc có behavior khác theo collector.
- Kết quả chỉ định hướng, cần xác nhận với heap profiler.
- Yêu cầu Host triển khai `StandardHost` hoặc subclass có hỗ trợ.
- Tomcat Manager là bề mặt quản trị nhạy cảm, phải dùng role và network ACL phù hợp.

**Không gọi `findleaks` trong health check, trong mỗi CI request hay lặp định kỳ trên production**. Chỉ dùng staging hoặc cửa sổ chẩn đoán đã được phê duyệt.

### 13.3. Ví dụ gọi trong lab

```bash
# Chỉ trong môi trường nội bộ được phép.
# Credentials được quản lý qua secret manager, không lưu trong Git.
curl --silent --show-error \
  --user "$MANAGER_USER:$MANAGER_PASSWORD" \
  'http://127.0.0.1:8080/manager/text/findleaks?statusLine=true'
```

Nếu dùng shell variables, kiểm soát khả năng lộ credential trong process list, environment, command history và logs. Với production, ưu tiên kênh quản trị TLS/loopback/bastion và chính sách cấp quyền ngắn hạn.

Ví dụ response minh họa:

```text
OK - Found memory leaks in:
 /orders
 /orders
```

Hai dòng không cho biết chính xác số byte leak hay nguyên nhân; cần heap dump/GC roots. Không có dòng cũng **không** chứng minh không có native memory leak.

## 14. Nhìn GC và class unloading trước khi tạo heap dump

### 14.1. Biểu đồ cần đặt cạnh nhau

- Used heap sau GC và old-generation occupancy.
- Metaspace used/committed, compressed class space nếu có.
- Loaded/unloaded classes.
- GC pause duration, frequency, CPU.
- Thread count, daemon threads và open FDs.
- Process RSS/cgroup memory.
- Number of redeploys và release ID.
- Public latency, 5xx và heap/Metaspace OOMs.

### 14.2. Sawtooth và staircase

Heap sawtooth tăng khi allocation rồi giảm sau GC có thể bình thường. Nếu **đáy sau GC** tăng theo từng redeploy cùng với old loader count và Metaspace, nghi classloader retention.

```text
Normal:
Heap used      /\/\   /\/\   /\/\
Post-GC floor  -------------------

Suspect leak:
Heap used      /\/\    /\/\     /\/\
Post-GC floor  ___/-----/-------/----
Redeploy          ^        ^
```

Sơ đồ mang tính khái niệm. Heap có thể có warm-up caches, session growth, GC timing khác nhau; không kết luận chỉ từ một đường biểu đồ.

### 14.3. Class unloading không diễn ra tức thì

JVM/collector có thể trì hoãn class unloading. Sau Context stop, một snapshot trước lần GC thích hợp có thể còn thấy classes mà không có retaining root lâu dài. Cần repeat measurement, tốt nhất **cùng cấu hình, workload và thời điểm đo**.

Không gọi `System.gc()` thường xuyên trong production để “chắc chắn sạch” — gây pause và không làm mất strong refs.

### 14.4. GC logging trên HotSpot hiện đại

Ví dụ JVM option trong staging:

```text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Đây là cấu hình HotSpot unified logging minh họa. Đảm bảo directory được ghi, log rotation phù hợp, JDK version đúng và không bật chi tiết quá mức kéo dài làm tăng I/O/disk.

## 15. Chẩn đoán `jcmd` từ nhẹ tới nặng

### 15.1. Xác định process

Chạy bằng quyền vận hành hợp lệ và xác định **đúng Tomcat PID**:

```bash
jcmd -l
jcmd <PID> VM.command_line
```

Ký hiệu `<PID>` cần thay bằng PID thực. Đầu ra command line có thể chứa secret/JVM properties nhạy cảm; redact trước khi chia sẻ.

### 15.2. Classloader statistics

```bash
jcmd <PID> VM.classloader_stats
```

Trên HotSpot JVM có hỗ trợ command này, đầu ra giúp phân tích số classes/metadata theo loader. Các instances `WebappClassLoader` có identity khác nhau dù class name giống nhau.

Không kết luận “một loader vẫn tồn tại” là leak ngay sau reload: cần phân biệt Context hiện hành, parallel deployment, GC delay và old Context đã stop.

### 15.3. Thread dump

```bash
jcmd <PID> Thread.print -l
```

Tìm tên threads, stacks có liên quan WAR hoặc thư viện:

```text
orders-metrics
orders-housekeeper
orders-kafka-consumer
orders-async-logger
```

Đây chỉ là tên minh họa. Thread dump giúp thấy thread sống, nhưng TCCL không nhất thiết xuất hiện trong stack; cần heap retaining path để chứng minh thread giữ loader.

### 15.4. Class histogram

```bash
jcmd <PID> GC.class_histogram
```

Command có thể tạo safepoint/GC hoặc overhead lớn tùy heap/JDK. Histogram chủ yếu cho số lượng/bytes theo class, không tự cho GC root. Nó không thay heap analyzer khi cần phân biệt hai class cùng tên nhưng loader khác.

### 15.5. Heap dump

```bash
jcmd <PID> GC.heap_dump /secure/dumps/orders-after-6-redeploys.hprof
```

**Thận trọng:** heap dump có thể chứa password, JWT, session data, PII, payload nghiệp vụ; file có thể vài GB và command có thể gây pause/đánh giá live set. Không thu trên production nếu chưa phê duyệt, không ghi vào filesystem đang gần đầy, bảo vệ file bằng ACL/encryption/retention và xóa theo quy trình.

Để so tiến triển, thu hai mẫu với metadata (release, cycle, GC state, traffic) thay vì chỉ một dump vô danh.

### 15.6. Java Flight Recorder

```bash
jcmd <PID> JFR.start \
  name=redeployCheck \
  settings=profile \
  duration=2m \
  filename=/secure/recordings/redeploy-check.jfr
```

JFR có thể giúp điều tra allocation pressure, thread behavior, GC hoặc class loading events khi cấu hình event đúng. Nó không tự cho một dominator tree chi tiết tương đương heap dump.

### 15.7. Native Memory Tracking

Nếu nghi RSS/native memory, bật NMT từ lúc JVM startup (cần đánh giá overhead):

```text
-XX:NativeMemoryTracking=summary
```

Sau đó có thể sử dụng:

```bash
jcmd <PID> VM.native_memory summary
jcmd <PID> VM.native_memory baseline
# Sau vòng redeploy đã được phép:
jcmd <PID> VM.native_memory summary.diff
```

NMT **không phải toàn bộ RSS/kernel/cgroup memory**. Không thể bật đầy đủ NMT cho JVM đang chạy mà trước đó không cấu hình chỉ bằng `jcmd`.

## 16. Heap dump và Path to GC Roots

### 16.1. Quy trình trong heap analyzer

Dùng Eclipse Memory Analyzer (MAT) hoặc profiler tương đương:

1. Mở dump trong môi trường kiểm soát quyền.
2. Tìm `org.apache.catalina.loader.WebappClassLoaderBase` và subclass như `ParallelWebappClassLoader`.
3. Phân biệt loader của Context hiện tại và old loaders.
4. Xem dominator tree và retained heap.
5. Xem “Path to GC Roots” với reference exclusions phù hợp.
6. Kiểm tra root có thật mạnh: Thread, ThreadLocalMap, MBeanServer, global singleton, JNI.
7. Đi từ root tới **class/field do ứng dụng hoặc thư viện nào sở hữu**.
8. Lập kế hoạch cleanup tại lifecycle đúng owner.

Không hardcode chỉ một class implementation; Tomcat version và custom Loader có thể dùng subclass khác.

### 16.2. Shallow vs retained heap

- **Shallow heap**: số bytes trực tiếp của object.
- **Retained heap**: phần heap có thể được thu nếu bỏ object theo dominator graph.

Old WebappClassLoader có thể có shallow heap nhỏ nhưng giữ object graph lớn. Retained heap **không tự đại diện Metaspace/native memory**; không cộng số đó trực tiếp vào RSS.

### 16.3. Hai retaining paths thường gặp

```text
GC Root: Thread "orders-metrics"
  -> contextClassLoader
  -> WebappClassLoader @old
```

Sửa: stop scheduler thread đúng cách.

```text
GC Root: Platform MBeanServer
  -> RegisteredMBean
  -> OrdersIndicator from old WAR
  -> defining WebappClassLoader @old
```

Sửa: unregister app-owned MBean.

### 16.4. Chú ý reference strength

Weak/soft/phantom references không tương đương strong references. Nếu tool hiển thị đường đi qua weak reference, chưa chắc đó là root ngăn classloader được GC. Tập trung **strong-retaining paths** với tùy chọn tool phù hợp.

## 17. Thiết kế thử nghiệm redeploy lặp lại

### 17.1. Khung thí nghiệm staging

Dùng một Tomcat instance **riêng** với:

- Cùng JDK, GC, Tomcat patch, WAR artifact.
- Cùng memory limits và startup flags.
- Cùng traffic mix, số users/sessions và resource dependencies.
- Cùng số vòng redeploy, cùng thời gian warm-up.
- Cùng phương pháp đo GC và old loaders.
- Không có việc khác thay đổi trạng thái JVM giữa các vòng.

### 17.2. Mẫu quy trình

```text
Baseline:
  Start JVM and WAR
  Warm up representative traffic
  Collect heap-after-GC, Metaspace, threads, RSS

For cycle 1..10:
  Deploy replacement / stop old Context correctly
  Exercise bounded traffic
  Confirm old Context is stopped
  Wait for intended observation/GC window
  Record old loader count, class count, threads, heap, RSS
Compare trends and inspect GC roots if anything grows
```

Với parallel deployment, phải phân biệt old Context còn live vì HttpSessions với old Context đã stop; nếu không, phép thử không đo cùng một thứ.

### 17.3. Bảng số liệu giả lập leak

| Redeploy cycle | Old loaders còn reachable | Threads | Heap-after-GC MiB | Metaspace used MiB |
|---:|---:|---:|---:|---:|
| 0 | 0 | 70 | 220 | 145 |
| 1 | 1 | 71 | 232 | 158 |
| 2 | 2 | 72 | 242 | 170 |
| 3 | 3 | 73 | 255 | 183 |
| 5 | 5 | 75 | 280 | 206 |
| 10 | 10 | 80 | 338 | 267 |

Đây là **dữ liệu giả định để nhận diện xu hướng**, không phải benchmark Tomcat. Một old loader + một thread theo vòng gợi ý lifecycle bug; vẫn cần retaining paths để xác minh.

### 17.4. Tiêu chí pass sau sửa

- Old stopped loaders không tăng không giới hạn theo số vòng.
- Các threads/FD/pool connections do Context sở hữu được dừng/đóng.
- Heap-after-GC, Metaspace, RSS ổn định ở plateau có lý do.
- Catalina không còn cảnh báo thread/JDBC/ThreadLocal tương ứng.
- Ứng dụng vẫn phục vụ đúng business flows sau deploy.
- Không còn duplicate consumers, scheduled jobs hoặc log appenders.

Không yêu cầu count classes phải bằng **đúng** baseline từng byte: JIT, class loading và shared caches có thể warm-up.

## 18. Lab tạo rồi sửa một thread leak

### 18.1. Mẫu sai cố ý — chỉ chạy trên staging riêng

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class LeakyListener implements ServletContextListener {
    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        worker = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException ignored) {
                    // BUG: không dừng khi bị interrupt.
                }
            }
        }, "leaky-orders-worker");
        worker.setDaemon(true);
        worker.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // BUG: không interrupt/join thread.
    }
}
```

**Không đưa vào production.** Bản cố ý leak để minh họa tại sao daemon thread vẫn giữ loader dù Context đã stop.

### 18.2. Bản sửa có dừng và join

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class FixedListener implements ServletContextListener {
    private volatile boolean running;
    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        running = true;
        worker = new Thread(() -> {
            while (running && !Thread.currentThread().isInterrupted()) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "orders-worker");
        worker.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        running = false;
        if (worker == null) return;
        worker.interrupt();
        try {
            worker.join(5_000);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
        if (worker.isAlive()) {
            event.getServletContext().log(
                "Worker did not stop within deadline");
        }
    }
}
```

Trong production nên ưu tiên Executor/managed lifecycle, đồng thời bảo đảm mọi blocking I/O có timeout. `join(5000)` không ép dừng một thread không hợp tác; nếu vẫn sống, cần điều tra source.

### 18.3. Kiểm chứng lab

1. Deploy bản lỗi và thực hiện ba vòng redeploy có kiểm soát.
2. Xem thread names, classloader stats, warnings.
3. Khi cần, dùng staging-only Manager `findleaks` hoặc heap analyzer.
4. Thay bằng bản sửa và lặp lại cùng workload.
5. Kiểm tra old loaders được GC sau điều kiện phù hợp và threads không còn tăng.
6. Xác nhận không còn retaining root khác.

Đừng dựa vào một heap graph duy nhất để khẳng định đã chữa mọi leak.

## 19. Parent classloader, static caches và dependency placement

### 19.1. Static singleton thuộc Common có thể giữ WAR

```text
Common classloader
    -> GlobalRegistry.INSTANCE
    -> old OrdersListener object
    -> Class<OrdersListener>
    -> old WebappClassLoader
```

Một registration cần đi kèm unregister. Chuyển thư viện từ `WEB-INF/lib` lên `$CATALINA_BASE/lib` không luôn chữa leak; đôi khi tạo root sống lâu hơn.

### 19.2. Static fields nội bộ WAR không đủ chứng minh leak

Một đồ thị chỉ gồm object instances và static fields của old WAR **có thể bị GC cả cụm** nếu không còn root ngoài giữ chúng. Static cache lớn chỉ thật sự là classloader leak sau Context stop khi còn external strong reference.

Phân biệt **cache đang dùng của app hiện hành** với **cache của app đã stop bị root giữ**.

### 19.3. Identity của class gồm defining loader

Hai `com.example.OrderService` loaded bởi hai WebappClassLoaders khác nhau là **hai Class objects khác nhau**, dù fully-qualified name giống nhau. Khi phân tích dump hãy nhìn loader identity/context version, không chỉ class name.

### 19.4. JDK internal caches và module encapsulation

Một số Java/JRE caches, reflection/serialization/SPI caches có thể giữ refs. Ưu tiên API cleanup của framework/JDK hoặc các listener Tomcat được tài liệu hóa. Không dùng reflection sửa private JDK internals hay mở `--add-opens` rộng như workaround mặc định.


## 20. Phân biệt warm-up bình thường và classloader leak

### 20.1. Khi JVM mới phục vụ traffic

Các lần đầu dùng JSP compilation, JSON serializers, ORM proxies, reflection, JIT, expression language và library service providers có thể nạp thêm class và tăng Metaspace. Nhiều loại cache chỉ được tạo khi endpoint cụ thể được gọi.

Nếu bản baseline chưa warm-up nhưng bản sau đã xử lý nhiều endpoint hơn, so sánh số classes giữa chúng sẽ bị lệch. Giữ workload tương đương và đợi hệ thống ổn định.

### 20.2. Committed memory có thể không trả về OS ngay

Sau khi objects đã được GC, JVM/allocator có thể giữ heap/Metaspace committed để sử dụng lại; RSS không nhất thiết giảm ngay. Vì vậy:

```text
RSS still high after GC
```

**không đủ** chứng minh classloader leak. Cần xem old WebappClassLoader instances, strong roots, used/committed breakdown và xu hướng qua nhiều cycles.

### 20.3. Gốc tăng trưởng có thể nằm ngoài redeploy

- HTTP session/tenant cache chưa eviction.
- Message queue/backpressure buffer không giới hạn.
- JDBC pool tăng do load.
- Request objects bị giữ trong static current-app cache.
- Thread count tăng vì traffic.
- TLS/native buffers và OS socket state.
- Observability agent hoặc profiler ghi nhiều metadata.
- OS page cache/cgroup accounting.

Dùng deployment timeline và memory composition để phân loại. “OOM sau redeploy” không đồng nghĩa “do redeploy gây classloader leak”.

## 21. Runbook: Metaspace tăng sau mỗi release

### 21.1. Ví dụ timeline

```text
Monday 09:00: Fresh Tomcat process, Metaspace used 145 MiB
Monday 15:00: After 3 redeploys, used 205 MiB
Tuesday:      After 6 redeploys, used 278 MiB
Wednesday:    After full JVM restart, used 150 MiB
```

Đây là ví dụ giả định. Mẫu này đáng nghi nhưng phải xác minh old loaders và roots.

### 21.2. Bước 1 — bảo vệ dịch vụ trước

Nếu Metaspace gần limit, GC/latency xấu, có 5xx hoặc nguy cơ JVM crash:

- Kiểm tra SLO/error budget và headroom.
- Tạm dừng việc redeploy tự động nếu an toàn và được phép.
- Cho traffic sang các nodes khỏe, lên kế hoạch rolling JVM restart như **mitigation**.
- Giữ bằng chứng thiết yếu trước khi restart **nếu không làm tăng nguy cơ outage**.
- Đừng chụp heap dump trên node sắp OOM với disk gần đầy.

Restart giải phóng root của process cũ nhưng không sửa code lifecycle — ghi rõ đây là workaround tạm.

### 21.3. Bước 2 — xác định phạm vi

- Một WAR hay tất cả WAR?
- Một node hay cả cluster?
- Chỉ sau reload/redeploy hay tăng cả khi không deploy?
- Có parallel deployment/active sessions không?
- Có thay JVM flags, libraries, JDBC driver, logging config không?
- Cảnh báo Catalina chỉ ra threads/JDBC/ThreadLocals nào?
- Old classloader count tăng theo số vòng không?

Ghi lại version WAR, Tomcat, JDK và timestamp để đối chiếu.

### 21.4. Bước 3 — lấy bằng chứng ít tác động trước

Ưu tiên dashboard heap/Metaspace, GC logs, class count, thread count, JMX và log cảnh báo. Nếu được phép, dùng `jcmd VM.classloader_stats` và `Thread.print` trên node canary để có thông tin chi tiết.

Chỉ tạo heap dump khi lợi ích chẩn đoán vượt chi phí pause, disk và dữ liệu nhạy cảm.

### 21.5. Bước 4 — tìm root, không chữa triệu chứng

Trong heap analyzer, xác định old loader đã stop:

- Nếu Thread → TCCL: dừng executor/timer.
- Nếu ThreadLocalMap → value: remove đúng task lifecycle.
- Nếu MBeanServer: unregister app MBean.
- Nếu DriverManager/pool: deregister đúng scope, close app pool.
- Nếu logging/metrics global registry: remove callbacks và close logger context.
- Nếu native/JNI: kiểm tra ownership và cân nhắc tách JVM.

Một classloader có thể có **nhiều root độc lập**. Sửa một root chưa bảo đảm loader được GC.

### 21.6. Bước 5 — xác minh sửa lỗi

Sửa code ở nguồn tạo resource, chạy lại ít nhất vài vòng redeploy với workload đại diện; đo old loaders, Metaspace, threads, FDs và 5xx. Chỉ rollout khi không có regression về chức năng/saturation.

Để giải phóng leaks đã tồn tại từ bản cũ trong JVM, có thể cần full JVM restart đúng quy trình sau khi triển khai code sửa; code mới không thể luôn reach những threads/leaks do bản cũ tạo ra.

## 22. Runbook: RSS tăng nhưng heap vẫn ổn

### 22.1. Ví dụ

```text
Heap used after GC = 260 MiB (stable)
Metaspace used     = 150 MiB (stable)
Process RSS        = 650 MiB -> 1.5 GiB after redeploys
```

Đây có thể là native/thread/direct memory leak chứ không phải old classloader heap retention.

### 22.2. Thu thêm những gì?

| Nguồn | Dữ liệu |
|---|---|
| OS/container | RSS, cgroup memory, limits, OOMKilled reason |
| JVM NMT | Java Heap, Class, Thread, Code, Internal, Arena categories |
| Thread dump | Thread counts, stack traces và owners |
| Buffer pools | Direct/mapped buffer counts/bytes nếu JVM expose |
| OS FDs/sockets | Open descriptors, ESTABLISHED sockets, mapped files |
| TLS/native libraries | Contexts, allocations và phiên bản thư viện |
| App resources | Open JDBC connections, broker consumers, async pools |

NMT không bao quát mọi allocation ngoài JVM và kernel; chênh lệch RSS/NMT cần được điều tra, không tự gọi là leak.

### 22.3. Tìm mối liên hệ với redeploy

Nếu số background threads của WAR tăng theo vòng và NMT Thread category cũng tăng, sửa thread teardown. Nếu số direct buffers/socket connections tăng theo deployment, xem HTTP clients, TLS pools, websocket subscriptions và connection close.

Đừng tự sửa OS sysctl hoặc giảm `-Xmx` để ép RSS khi chưa xác định nguồn.

## 23. Giám sát phòng ngừa trên cluster Tomcat

### 23.1. Những metric và log hữu ích

| Tín hiệu | Ý nghĩa | Lưu ý |
|---|---|---|
| Metaspace used/committed | Class metadata growth | So cùng release/workload |
| Total loaded/unloaded classes | Có class unloading diễn ra không | GC timing ảnh hưởng |
| Heap-after-GC/old gen | Retained heap growth | Không chỉ xem max heap |
| Live/daemon threads | Resource leak qua threads | Tên/owner cần được xác minh |
| Process RSS/cgroup usage | Total footprint và OOM risk | Không đồng nhất JVM heap |
| Open FDs/socket count | Resource leaks | So với limits |
| App JDBC pool count/connections | App-owned pool còn tồn tại | Phân biệt shared pool |
| JMX registered MBeans | Callback/context tồn tại | Có thể có shared MBeans hợp lệ |
| Deployment count/release ID | Trục thời gian leak | Gắn với event timeline |
| Catalina leak warnings | Dấu hiệu tại Context stop | Không đủ chứng minh root |
| p95 latency/5xx/GC pause | Ảnh hưởng lên khách hàng | Page theo SLO, không chỉ slope |

Metric names và exporter có thể khác; Tomcat không mặc định phát ra một Prometheus metric cho mọi GC root hoặc old classloader.

### 23.2. Alert hữu ích hơn threshold tuyệt đối

Một alert “Metaspace > 500 MiB” có thể sai nếu WAR vốn cần 650 MiB hợp lệ. Kết hợp:

- Tốc độ tăng sau từng redeploy.
- Khả năng class unloading.
- Headroom so với MaxMetaspaceSize/container limit.
- Live threads/FDs theo release.
- GC pressure và latency/error impact.

Dùng cửa sổ dài đủ phân biệt warm-up với tăng không giới hạn.

### 23.3. Bảo vệ telemetry khỏi cardinality và PII

Không đặt instance ID của từng classloader object, raw session ID, user ID hoặc full exception message vào metric labels. Dùng labels ổn định như service, node, release, environment, Context template. Khi cần đối chiếu root, dữ liệu chi tiết ở log/dump phải được bảo vệ và retention phù hợp.

### 23.4. Health check không thể chứng minh leak-free

Một `/health/ready` trả HTTP 200 không cho biết old loaders có được GC. Không gọi full GC/findleaks từ readiness. Phân biệt **dịch vụ đang phục vụ được request mới** với **ứng dụng đã cleanup resources đúng sau redeploy**.

## 24. An toàn khi thu thập và chia sẻ bằng chứng

### 24.1. Heap dump là dữ liệu nhạy cảm

Trong HPROF có thể chứa:

- JWT, access token, password/cookie trong strings.
- User sessions và form data.
- SQL queries và database connection credentials.
- API client headers, HTTP payload buffers.
- Tài liệu nghiệp vụ và thông tin cá nhân.

Heap dump cần được phân loại như một snapshot dữ liệu nhạy cảm, với encryption, ACL, log truy cập, retention và xóa an toàn. Không upload vào issue public, gist hoặc công cụ web chưa được tổ chức duyệt.

### 24.2. Performance impact

Lấy heap dump có thể chiếm nhiều dung lượng và gây safepoint/pause; class histogram và explicit GC cũng có thể tạo đột biến latency. JFR/NMT có overhead khác nhau. Nếu production cần bằng chứng:

1. Phê duyệt thời điểm và tác động.
2. Xác minh disk/headroom/monitoring.
3. Chọn node canary/đã rút traffic nếu phù hợp.
4. Giới hạn thời gian và kích thước bằng chứng.
5. Theo dõi error/latency sau diagnostics.
6. Lưu file trong secure location theo retention.

### 24.3. Không dùng forced stop để dọn memory bằng mọi giá

Force-kill một thread giữa transaction có thể gây lỗi nghiệp vụ. Full JVM restart trong emergency cần có readiness/draining và failover plan để tránh mất traffic, sessions hoặc background jobs. Mục tiêu lâu dài vẫn là **lifecycle cleanup đúng**.

## 25. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ tăng `-Xmx` | Metaspace/native leak vẫn tăng | Xác định vùng memory và root |
| Chỉ full restart sau mỗi release | Che bug lifecycle trong WAR | Sửa source và redeploy regression test |
| Gọi `System.gc()` sau mọi deploy | GC pause; không phá strong refs | Cleanup owners |
| Thấy một old loader ngay sau stop rồi kết luận | Chưa unload hoặc parallel Context | Stable window + GC roots |
| Dựa vào RSS sau GC | RSS không phải retained heap | Heap, NMT, Metaspace, cgroup |
| Đặt thread daemon rồi không stop | Thread vẫn giữ old WAR | Cancel/shutdown/join |
| Bỏ qua interrupt | Background thread không thoát | Tôn trọng cancellation |
| Chỉ `executor=null` | Worker threads vẫn sống | Cancel tasks + shutdown/await |
| Đổi TCCL sang system nhưng giữ Runnable | Old classes vẫn referenced | Dừng thread thực sự |
| `ThreadLocal.set(null)` thay remove | Entry có thể còn | `remove()` trong finally |
| Cleanup ThreadLocal chỉ ở request thread | Async worker còn giữ values | Cleanup mỗi task |
| Thêm listener nhưng không dọn app-owned executor | Listener không tác động mọi threads | Lifecycle teardown rõ |
| Bật `clearReferencesStopThreads=true` | Có thể để lock/transaction lỗi | Không cưỡng bức stop |
| Deregister tất cả JDBC drivers | Phá những ứng dụng khác | Theo owner |
| Close shared JNDI pool từ WAR | Làm mất dịch vụ khác | Theo ownership contract |
| Unregister mọi MBeans | Xóa MBeans của Tomcat | Theo ObjectName app sở hữu |
| Giữ logging/tracing callback trong global static | Parent root giữ old WAR | Unregister, close |
| Chuyển tất cả JAR lên Tomcat lib | Có thể tạo Common static roots | Thiết kế classloader boundary |
| Dựa duy nhất vào Manager findleaks | Không cho root, có full GC | Profiler và repeat measurement |
| Histogram là GC root graph | Chỉ số lượng/bytes theo class | Dominator/Path to GC Roots |
| Dump heap trực tiếp trên node sắp OOM | Pause, disk full, outage và lộ secret | Secure staging/canary, approval |
| Test bằng thread leak cố ý trên production | Gây tài nguyên leak thật | Staging cô lập |
| Không tôn trọng phiên bản JDK/Tomcat | Flags/defaults không tương ứng | Tài liệu đúng version |
| Chỉ đếm class name | Bỏ qua defining loader identity | Class + loader pair |
| Không phân biệt active parallel deployment | Báo leak giả | Chỉ phân tích stopped Context |
| Dừng background consumer không đợi commit | Mất/trùng business events | Drain, await, idempotency |

## 26. Checklist release: không để rò rỉ sau redeploy

### Ownership và lifecycle

- [ ] Mọi thread, executor, scheduler, client, pool và subscription có owner rõ ràng.
- [ ] `contextDestroyed()` hoặc framework disposal dừng công việc mới và cleanup đúng.
- [ ] Cancellation có deadline; blocking I/O có timeout.
- [ ] Không còn orphan timers hoặc daemon worker threads.
- [ ] ThreadLocal/MDC/SecurityContext được clear trong finally từng task.
- [ ] Async Servlet, WebSocket và broker consumers có đóng và unsubscribe.
- [ ] JDBC app-owned pools được close; container-owned DataSource không bị đóng nhầm.
- [ ] JDBC registrations, MBeans, metrics/listeners được dọn theo owner.
- [ ] Logging/tracing async appenders được shutdown khi phù hợp.
- [ ] Không dùng JVM shutdown hook thay cho Context teardown.
- [ ] Không để parent/static registry giữ callback của WAR đã stop.

### Tomcat/JVM

- [ ] Biết Tomcat/JDK/GC/Context/parallel deployment mode.
- [ ] `JreMemoryLeakPreventionListener` được review đúng vai trò.
- [ ] `ThreadLocalLeakPreventionListener` được xem xét với Executor/Context.
- [ ] Không bật các tùy chọn stop thread cưỡng bức mặc định.
- [ ] Có monitoring heap, Metaspace, threads, RSS, FDs.
- [ ] Classloader stats và GC logs có thể thu theo quy trình.
- [ ] Manager/JMX chỉ accessible qua admin network, role phù hợp.
- [ ] Heap dumps và JFR recordings được lưu trữ như dữ liệu nhạy cảm.
- [ ] Không dùng explicit GC như health check.

### Verification

- [ ] Chạy lặp nhiều vòng stop/deploy trong staging với traffic đại diện.
- [ ] Đánh giá old loaders sau khi old Context thật sự stop.
- [ ] Old loader count không tăng tuyến tính vô hạn.
- [ ] Thread count, FD, app-owned pool conns ổn định giữa các vòng.
- [ ] Heap-after-GC, Metaspace used và RSS có plateau hợp lý.
- [ ] Không còn warnings Tomcat liên quan resources đã fix.
- [ ] Heap GC root paths chứng minh không còn retention bất thường.
- [ ] Application workflows, health, auth và database behavior vẫn đúng.
- [ ] Đã kiểm tra không sinh duplicate scheduled tasks hoặc broker consumers.
- [ ] Có canary/rollback/full JVM restart mitigation khi khẩn cấp.

## 27. Những điểm cần nhớ

- Redeploy Context thường tạo **WebappClassLoader mới**; old loader cần hết strong references mới đủ điều kiện class unloading.
- **Classloader leak** có thể làm tăng Heap, Metaspace, số live threads và native memory qua nhiều vòng.
- Thread tự tạo, ThreadLocal trên worker thread, JDBC/global registries, JMX MBeans, logging, schedulers, HTTP clients và callbacks là các root phổ biến.
- Static field bên trong WAR **không tự gây classloader leak** nếu toàn bộ graph không còn được GC root giữ.
- Daemon thread không tự dừng lúc undeploy; `shutdown/cancel/await` và cancellation contract mới quan trọng.
- Dùng `ThreadLocal.remove()` trong finally ở **mỗi task/thread**, kể cả async execution.
- `ServletContextListener.contextDestroyed()` quản lý teardown cho WAR, nhưng crash/SIGKILL vẫn cần external recovery.
- `JreMemoryLeakPreventionListener` và `ThreadLocalLeakPreventionListener` hỗ trợ, không thay cleanup app-owned resources.
- Không bật `clearReferencesStopThreads=true` để chữa leak một cách mù quáng.
- `/manager/text/findleaks` có full GC và hạn chế; dùng staging/approved diagnostics, không là health probe.
- Metrics giúp nhận diện xu hướng; `jcmd`, heap dump và **Path to GC Roots** giúp xác định nguyên nhân.
- Class unloading không tức thời; warm-up/parallel deployment có thể làm tăng classes hợp lệ.
- Heap dump chứa dữ liệu nhạy cảm, có thể pause và tốn disk; quản lý như secret-bearing artifact.
- Restart JVM có thể giải phóng process-held leaks cũ, nhưng **chỉ sửa lifecycle trong code** mới ngăn lặp lại.
- Quy trình tốt là sở hữu resource rõ ràng, teardown có thời hạn, test redeploy nhiều vòng và đối chiếu telemetry.

## Tài liệu tham chiếu chính thức

Bài học tham chiếu tài liệu **Apache Tomcat 11.0.29 (09/11/2026)**, Jakarta Servlet, HotSpot/JDK và Apache Wiki; đối chiếu ngày **28/11/2026**. Wiki *MemoryLeakProtection* mô tả nhiều workaround lịch sử Tomcat 6/7, hữu ích để hiểu GC roots nhưng không được sao chép defaults cho Tomcat 11.

- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Context Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Lifecycle Listener Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Apache Tomcat 11 — Manager App / Finding memory leaks](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html#Finding_memory_leaks)
- [Apache Tomcat 11 — WebappClassLoaderBase API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/loader/WebappClassLoaderBase.html)
- [Apache Tomcat 11 — ThreadLocalLeakPreventionListener API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/core/ThreadLocalLeakPreventionListener.html)
- [Apache Tomcat 11 — JreMemoryLeakPreventionListener API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/core/JreMemoryLeakPreventionListener.html)
- [Apache Tomcat — Memory Leak Protection (historical wiki)](https://cwiki.apache.org/confluence/display/TOMCAT/MemoryLeakProtection)
- [Apache Tomcat 11 — Logging How-To](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Jakarta Servlet 6.1 — ServletContextListener API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContextListener.html)
- [Oracle JDK 21 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [Oracle JDK 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/)
