# Rò rỉ bộ nạp lớp do static, ThreadLocal, luồng và bộ nhớ đệm

## Mục tiêu bài học

Trong ứng dụng có plugin, ứng dụng web được triển khai lại hoặc framework nạp module động, mỗi lần khởi tạo thành phần có thể tạo một class loader mới. Khi thành phần dừng, class loader cũ cần trở nên không còn được tham chiếu để JVM có thể thu hồi các lớp và metadata mà loader đã định nghĩa. Nếu một cache, thread, `ThreadLocal` hoặc registry dùng chung vẫn giữ một đối tượng của thành phần cũ, loader có thể tiếp tục sống dù plugin đã được đóng.

Hiện tượng này được gọi là **class loader leak**. Nó thường biểu hiện qua số class loader hoặc số lớp tăng dần sau mỗi lần reload, Metaspace tăng, và heap vẫn giữ các instance hoặc metadata của module đã dừng. Bài học này tập trung vào các đường tham chiếu phổ biến, cách giải phóng chúng và cách chứng minh việc sửa lỗi bằng dữ liệu runtime.

Sau bài học, bạn có thể:

- Giải thích vì sao một tham chiếu từ thành phần sống lâu có thể giữ class loader cũ.
- Phân biệt cache static bên trong plugin với cache static toàn cục ở loader cha.
- Nhận diện đường giữ tham chiếu qua `ThreadLocal`, `InheritableThreadLocal`, TCCL, thread và executor.
- Quản lý listener, registry, reflection metadata và cache theo vòng đời plugin.
- Thiết kế API `close()`/`stop()` để tháo đăng ký và dừng công việc có thứ tự.
- Dùng heap dump, thread dump, class loader statistics, GC log và JFR để điều tra leak.
- Xác nhận bản sửa qua nhiều chu kỳ deploy/reload thay vì dựa vào một lần gọi `System.gc()`.

## 1. Class loader leak là gì?

Một class loader có thể được thu hồi khi nó không còn reachable từ GC roots và JVM thực hiện chu kỳ thu hồi có hỗ trợ class unloading. Các lớp do loader định nghĩa gắn với vòng đời của loader đó. Nếu một đối tượng sống lâu giữ tham chiếu đến một lớp, instance hoặc chính loader, cả cụm lớp và metadata liên quan có thể tiếp tục tồn tại.

Ví dụ, host application loader có một cache static. Cache lưu instance của plugin. Instance có kiểu được định nghĩa bởi plugin loader. Chuỗi tham chiếu có thể là:

```mermaid
flowchart TD
    R["GC root: application class / static field"] --> C["Global cache của host"]
    C --> I["Plugin instance"]
    I --> K["Class object của plugin"]
    K --> L["Plugin class loader"]
    L --> M["Các class metadata và runtime data"]
```

Host cache vẫn reachable trong suốt vòng đời tiến trình, nên plugin instance và loader cũ cũng vẫn reachable. Đóng JAR hoặc gọi phương thức `stop()` không tự xóa đường tham chiếu này.

### 1.1. Hệ quả thường thấy

- Số class loader tăng sau mỗi lần deploy/reload.
- Số lớp đang được nạp tăng dù số plugin đang hoạt động không đổi.
- Số lớp được unload thấp hơn đáng kể số lớp đã nạp qua nhiều chu kỳ.
- Metaspace tăng dần và không ổn định lại sau khi các module cũ đã dừng.
- Heap giữ nhiều instance, `Class`, `Method`, `MethodHandle`, callback hoặc metadata của module cũ.
- Tiến trình cuối cùng có thể gặp `OutOfMemoryError: Metaspace`, hoặc tăng native memory đến mức vượt giới hạn container.

Class loader leak thường vừa là vấn đề heap vừa là vấn đề metadata ngoài heap. Đối tượng giữ loader nằm trong heap; class metadata của các lớp do loader định nghĩa thường được HotSpot quản lý trong Metaspace. Vì vậy, heap có thể không tăng mạnh trong khi Metaspace vẫn tăng.

## 2. Phân biệt cache static của plugin và cache static toàn cục

Không phải mọi static field đều tự tạo ra class loader leak. Điểm quyết định là **đường tham chiếu có bắt đầu từ một GC root sống lâu hay không**.

### 2.1. Static cache nằm trong chính plugin

Giả sử lớp `PluginCache` được định nghĩa bởi plugin loader và static field của nó giữ các instance cũng do cùng loader định nghĩa:

```java
public final class PluginCache {
    private static final java.util.Map<String, Object> CACHE =
            new java.util.HashMap<>();

    public static void put(String key, Object value) {
        CACHE.put(key, value);
    }
}
```

Đồ thị tham chiếu nội bộ có dạng:

```text
Plugin class loader -> PluginCache class -> static CACHE -> plugin objects
```

Nếu không có tham chiếu từ bên ngoài giữ plugin loader, cả cụm này có thể không còn reachable từ GC roots và được thu hồi cùng nhau. Chu trình tham chiếu giữa loader, class và object không tự nó ngăn garbage collection.

Tuy nhiên, nếu host giữ một instance, `Class<?>`, callback hoặc cache entry của plugin, đồ thị trở thành reachable từ bên ngoài và loader không thể được thu hồi. Vì thế, câu hỏi cần đặt ra không phải “plugin có static field không?” mà là “có đường tham chiếu từ một root sống lâu đến static state hoặc object của plugin không?”.

### 2.2. Static cache ở host hoặc thư viện dùng chung

Đây là tình huống nguy hiểm hơn. Ví dụ, một thư viện được nạp bởi application loader giữ cache toàn cục:

```java
public final class GlobalRegistry {
    private static final java.util.Map<String, Object> COMPONENTS =
            new java.util.concurrent.ConcurrentHashMap<>();

    public static void register(String name, Object component) {
        COMPONENTS.put(name, component);
    }

    public static void unregister(String name) {
        COMPONENTS.remove(name);
    }
}
```

Nếu plugin đăng ký instance của nó vào `GlobalRegistry` nhưng không gọi `unregister`, cache thuộc loader sống lâu sẽ giữ instance plugin. Instance giữ `Class`; `Class` gắn với defining loader; loader cũ tiếp tục sống.

**Cách xử lý:** mọi thao tác đăng ký cần có thao tác hủy đăng ký tương ứng. Nên trả về một handle đăng ký có thể đóng, để caller sở hữu rõ ràng vòng đời đăng ký.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public interface Registration extends AutoCloseable {
    @Override
    void close();
}

public final class GlobalRegistry {
    private static final Map<String, Object> COMPONENTS =
            new ConcurrentHashMap<>();

    public static Registration register(String name, Object component) {
        COMPONENTS.put(name, component);
        return () -> COMPONENTS.remove(name, component);
    }
}
```

Plugin lưu các `Registration` mà nó tạo và đóng tất cả trong `stop()` hoặc `close()`. Cần bảo đảm handle không giữ tài nguyên sau khi đóng và thao tác hủy đăng ký có tính idempotent nếu có thể được gọi nhiều lần.

## 3. Static registry, listener và callback

Framework và thư viện thường có registry toàn cục cho listener, callback, converter, serializer, driver, MBean hoặc hook. Nếu registry sống lâu giữ đối tượng do plugin loader định nghĩa, loader có thể bị giữ lại.

### 3.1. Listener không được gỡ

Ví dụ plugin đăng ký listener vào event bus của host:

```java
public final class PluginListener implements EventListener {
    @Override
    public void onEvent(Event event) {
        // Xử lý sự kiện của plugin.
    }
}

public final class Plugin {
    private final EventBus eventBus;
    private final PluginListener listener = new PluginListener();

    public Plugin(EventBus eventBus) {
        this.eventBus = eventBus;
        eventBus.addListener(listener);
    }

    public void close() {
        eventBus.removeListener(listener);
    }
}
```

Nếu `close()` không gỡ listener, event bus của host tiếp tục giữ `PluginListener`. Listener giữ lớp plugin và defining loader của nó. Mỗi lần reload có thể để lại một listener cũ.

Thiết kế tốt là lưu subscription/registration handle ngay lúc đăng ký:

```java
public final class Plugin implements AutoCloseable {
    private final Registration subscription;

    public Plugin(EventBus eventBus) {
        this.subscription = eventBus.subscribe(this::onEvent);
    }

    private void onEvent(Event event) {
        // Xử lý sự kiện.
    }

    @Override
    public void close() {
        subscription.close();
    }
}
```

Handle làm rõ quyền sở hữu và giảm nguy cơ quên gỡ callback. Nếu một plugin tạo nhiều đăng ký, có thể gom các handle vào một lifecycle container và đóng chúng theo thứ tự ngược với thứ tự tạo.

### 3.2. Registry hệ thống cần được dọn

Ngoài listener, hãy kiểm tra những nơi giữ tham chiếu toàn cục:

| Registry/cache | Rủi ro | Hành động khi dừng plugin |
|---|---|---|
| Event bus và observer list | Listener giữ plugin instance hoặc lambda | Hủy subscription |
| MBean server | MBean implementation được định nghĩa bởi plugin | Gọi `unregisterMBean` với tên đã đăng ký |
| Logging framework | Handler, appender, filter hoặc callback giữ plugin class | Gỡ handler/filter và đóng appender thuộc plugin |
| JDBC `DriverManager` | Driver do plugin loader định nghĩa được đăng ký toàn cục | Deregister driver do plugin sở hữu theo đúng quyền và vòng đời |
| Serializer/converter registry | Metadata hoặc callback giữ `Class` và instance | Xóa entry và metadata tương ứng |
| Shutdown hook | Hook giữ đối tượng plugin cho đến khi JVM dừng | Gỡ hook khi plugin dừng, nếu hook chưa chạy |
| Service/provider cache | `ServiceLoader` hoặc registry giữ provider | Bỏ tham chiếu đến loader, provider và cache của lần nạp cũ |

Một số registry thuộc JDK hoặc framework có cache nội bộ. Chỉ gọi API xóa cache tương ứng khi đã xác định cache đó giữ lớp của plugin. Ví dụ, `ResourceBundle.clearCache(loader)` xóa cache resource bundle gắn với loader được chỉ định; `Introspector.flushCaches()` hoặc `Introspector.flushFromCaches(type)` có thể cần thiết nếu ứng dụng dùng JavaBeans introspection. Không gọi thao tác flush toàn cục tùy tiện nếu có thể ảnh hưởng các thành phần khác.

## 4. ThreadLocal và InheritableThreadLocal

`ThreadLocal` gắn một giá trị riêng với từng thread. Cơ chế này tiện cho request context, formatter hoặc dữ liệu tạm theo luồng. Nhưng worker thread trong thread pool thường sống lâu hơn request hoặc plugin đã tạo giá trị. Nếu không xóa giá trị, thread có thể giữ object của plugin qua nhiều request.

### 4.1. Đường tham chiếu qua ThreadLocal

Một thread có `ThreadLocalMap`. Trong implementation OpenJDK, key là weak reference đến `ThreadLocal`, còn value được giữ bằng strong reference. Nếu key bị GC nhưng value chưa được dọn khỏi map, value có thể tiếp tục tồn tại cho đến khi map xử lý entry stale. Nếu value là instance do plugin loader định nghĩa, nó có thể giữ loader cũ.

```mermaid
flowchart TD
    R["GC root: worker thread còn sống"] --> T["ThreadLocalMap của thread"]
    T --> V["Value: PluginRequestContext"]
    V --> C["Class do plugin loader định nghĩa"]
    C --> L["Plugin class loader cũ"]
    T -. "Key có thể là weak reference" .-> K["ThreadLocal key"]
```

Điểm quan trọng là key yếu không đồng nghĩa value yếu. Không nên trông chờ việc key bị thu hồi sẽ lập tức giải phóng value.

### 4.2. Luôn gọi remove trong finally

Mẫu dễ gây giữ tham chiếu:

```java
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

void handle(RequestContext context) {
    CURRENT.set(context);
    processRequest();
    // Nếu không xóa, worker có thể giữ context sau request.
}
```

Mẫu an toàn hơn:

```java
void handle(RequestContext context) {
    CURRENT.set(context);
    try {
        processRequest();
    } finally {
        CURRENT.remove();
    }
}
```

`remove()` xóa entry của thread hiện tại. `set(null)` chỉ thay value thành `null`; nó không thể hiện rõ ý định xóa entry và không phải lựa chọn tốt nhất để kết thúc vòng đời context.

Nếu plugin tự khai báo `ThreadLocal`, cần gọi `remove()` trên đúng thread đã `set()`. Gọi `remove()` trên thread khác không xóa giá trị của worker đang giữ context. Vì vậy, cleanup thường phải diễn ra trong chính task hoặc một callback được thực thi trên worker tương ứng.

### 4.3. InheritableThreadLocal có thể lan truyền tham chiếu

`InheritableThreadLocal` sao chép giá trị từ thread cha sang thread con khi thread con được tạo. Nếu thread con sống lâu hoặc được đưa vào pool, nó có thể giữ context và class loader của plugin lâu hơn dự kiến.

Hãy tránh dùng `InheritableThreadLocal` để truyền request context qua các thread pool hoặc executor dùng chung. Nếu cần truyền context qua tác vụ bất đồng bộ, dùng cơ chế context propagation có kiểm soát, sao chép đúng dữ liệu cần thiết và luôn dọn context ở phía nhận.

Virtual thread thường có vòng đời ngắn hơn platform worker trong pool, nên giá trị thread-local thường được thu hồi cùng thread khi task kết thúc. Tuy nhiên, một virtual thread chạy lâu vẫn có thể giữ giá trị; thread-local cũng có thể làm tăng mức tiêu thụ bộ nhớ khi tạo rất nhiều virtual thread. Vẫn cần quản lý vòng đời và không giữ đối tượng plugin lâu hơn phạm vi tác vụ.

## 5. Thread, context class loader và stack frame

Thread sống lâu có thể giữ class loader qua nhiều đường khác nhau:

- Thread context class loader (TCCL) trỏ trực tiếp đến plugin loader.
- Runnable/Callable hoặc task đang chạy được định nghĩa bởi plugin.
- Stack frame đang thực thi mã plugin hoặc đang giữ local reference đến instance/plugin class.
- ThreadLocal hoặc InheritableThreadLocal giữ context/plugin object.
- Thread được tạo bởi plugin có target, uncaught exception handler hoặc context liên quan đến plugin.

### 5.1. Khôi phục TCCL sau khi sử dụng

Một số framework tạm đổi TCCL để `ServiceLoader`, logging hoặc thư viện resource tìm lớp trong plugin. Nếu dùng thread pool, phải khôi phục TCCL trước khi trả worker về pool:

```java
static void runWithContextLoader(
        ClassLoader pluginLoader, Runnable action) {
    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(pluginLoader);
        action.run();
    } finally {
        thread.setContextClassLoader(previous);
    }
}
```

Nếu không khôi phục, worker của host có thể giữ plugin loader ngay cả khi task đã kết thúc. Hãy kiểm tra cả đường exception; `finally` bảo đảm việc khôi phục được thực hiện khi `action.run()` ném lỗi.

### 5.2. Dừng thread do plugin tạo

Nếu plugin tạo thread riêng, plugin cần có cách yêu cầu thread dừng và chờ nó kết thúc. Không dùng `Thread.stop()`; dùng interrupt và cờ điều khiển hợp tác:

```java
public final class PluginWorker implements AutoCloseable {
    private final Thread thread;
    private volatile boolean stopping;

    public PluginWorker() {
        thread = new Thread(this::runLoop, "plugin-worker");
        thread.setContextClassLoader(getClass().getClassLoader());
        thread.start();
    }

    private void runLoop() {
        try {
            while (!stopping && !Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }

    private void doOneUnitOfWork() throws InterruptedException {
        // Lấy và xử lý một đơn vị công việc; thao tác chờ phải phản hồi interrupt.
    }

    private void releaseWorkerResources() {
        // Đóng tài nguyên chỉ thuộc worker này.
    }

    @Override
    public void close() {
        stopping = true;
        thread.interrupt();
        try {
            thread.join(5000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        if (thread.isAlive()) {
            throw new IllegalStateException("Plugin worker did not stop");
        }
    }
}
```

Đây là mẫu minh họa; `doOneUnitOfWork()` cần phản hồi interrupt hoặc có timeout. Nếu thread không dừng, nó có thể tiếp tục giữ loader. Trong hệ thống thật, `close()` cần báo lỗi hoặc metric khi quá hạn thay vì giả định thread đã kết thúc.

Thread do plugin tạo thường kế thừa TCCL từ thread tạo nó nếu không đặt tường minh. Khi dùng executor của host, thread factory cũng có thể giữ TCCL được kế thừa từ lúc pool khởi tạo. Hãy xác định rõ TCCL mong muốn và khôi phục sau mỗi tác vụ.

## 6. Executor, scheduler và hàng đợi tác vụ

Thread pool sống lâu có thể giữ plugin loader qua task đang chạy, task đang chờ hoặc thread factory. Dừng plugin mà không hủy task định kỳ có thể khiến callback cũ tiếp tục chạy hoặc giữ loader mãi.

### 6.1. Đóng executor thuộc plugin

Nếu plugin sở hữu executor, plugin phải dừng nó trong `close()`:

```java
public final class PluginTasks implements AutoCloseable {
    private final java.util.concurrent.ExecutorService executor =
            java.util.concurrent.Executors.newFixedThreadPool(2);

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5,
                    java.util.concurrent.TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5,
                        java.util.concurrent.TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Plugin executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdownNow()` gửi interrupt đến worker và trả về các task chưa bắt đầu; nó không cưỡng chế dừng mã Java. Task cần hợp tác với interrupt. Nếu executor được host chia sẻ, plugin không được gọi `shutdown()` trên toàn pool; thay vào đó phải hủy các `Future` hoặc subscription mà plugin đã tạo và bảo đảm queue không còn task giữ plugin.

### 6.2. Scheduled task đặc biệt dễ bị bỏ quên

`ScheduledExecutorService.scheduleAtFixedRate()` hoặc `scheduleWithFixedDelay()` có thể giữ task đến khi hủy hoặc executor dừng. Nếu task là lambda/inner class tham chiếu đến plugin instance, scheduler sống lâu sẽ giữ toàn bộ plugin graph.

```java
ScheduledFuture<?> refreshTask = scheduler.scheduleWithFixedDelay(
        this::refreshPluginState,
        0, 30, TimeUnit.SECONDS);

// Khi plugin dừng:
refreshTask.cancel(true);
```

Hủy future là cần thiết nhưng chưa chắc đủ nếu task đang chạy. Hãy chờ task kết thúc và xóa tham chiếu đến future/scheduler nếu chúng thuộc vòng đời plugin. Nếu scheduler do plugin sở hữu, đóng scheduler; nếu dùng chung, chỉ hủy các task của plugin.

### 6.3. Hàng đợi bất đồng bộ cũng là một root giữ tham chiếu

Một queue của host có thể giữ `Runnable`, `Callable`, callback hoặc message object do plugin tạo. Dù chưa có thread đang chạy task, queue vẫn reachable từ executor sống lâu. Khi plugin dừng, cần hủy task đang chờ, rút message theo khóa/plugin ID hoặc đóng consumer. Không chỉ kiểm tra thread dump; cần xem cả queue và object retention trong heap dump.

## 7. Reflection metadata và cache theo Class

Framework thường phân tích annotation, field, method, constructor, proxy, serializer hoặc bean metadata rồi lưu cache để tăng tốc. Nếu cache sống trong class loader cha và key/value giữ `Class` hoặc `Method` của plugin, loader plugin sẽ bị giữ lại.

Ví dụ:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class MetadataCache {
    private static final Map<Class<?>, Object> CACHE =
            new ConcurrentHashMap<>();

    public static Object metadataFor(Class<?> type) {
        return CACHE.computeIfAbsent(type, MetadataCache::inspect);
    }
}
```

Nếu `MetadataCache` thuộc application loader, map static là một GC root path. Key `Class<?>` do plugin loader định nghĩa giữ loader; value có thể còn giữ thêm `Method`, `Field`, `MethodHandle`, annotation proxy hoặc instance. Khi plugin dừng, cache phải xóa entry của tất cả kiểu thuộc plugin.

### 7.1. WeakHashMap không phải giải pháp tự động

Một số người đổi cache sang `WeakHashMap<Class<?>, Metadata>` và nghĩ key yếu sẽ giải phóng lớp. Nhưng nếu value giữ lại key hoặc giữ một đối tượng có đường tham chiếu ngược đến class, loader vẫn có thể được giữ sống:

```text
Global cache -> WeakHashMap entry -> value -> Method -> declaring Class -> loader
```

Key yếu không giúp ích nếu value tạo đường strong-reference quay lại key. Hãy phân tích toàn bộ retention path, không chỉ loại reference của key.

### 7.2. Chọn cache theo vòng đời

- Cache metadata thuộc một plugin nên được sở hữu bởi plugin container và xóa khi container đóng.
- Cache dùng chung cần có thao tác invalidate/remove theo `Class`, loader hoặc plugin ID.
- `ClassValue` phù hợp với metadata gắn tự nhiên với vòng đời một `Class`; giá trị gắn với class và được quản lý theo vòng đời của class. Tuy nhiên, không dùng nó nếu value được sao chép sang một registry toàn cục khác vẫn giữ loader.
- Weak/soft reference cần được dùng với hiểu biết về đường tham chiếu trong cả key và value; chúng không thay thế thiết kế lifecycle.
- Tránh cache reflection không giới hạn trong static map của application loader.

Ví dụ `ClassValue` cho metadata gắn với từng lớp:

```java
private static final ClassValue<Metadata> METADATA =
        new ClassValue<>() {
            @Override
            protected Metadata computeValue(Class<?> type) {
                return inspect(type);
            }
        };
```

`ClassValue` giúp gắn metadata với lớp thay vì duy trì một map static mạnh có key là `Class`. Nhưng nếu `Metadata` hoặc kết quả inspect được lưu thêm vào cache toàn cục, đường giữ loader vẫn có thể xuất hiện ở nơi khác.

## 8. Một quy trình close cho plugin

Một plugin thường có nhiều loại tài nguyên và đăng ký. Hãy gom chúng vào một lifecycle owner để việc dừng không phụ thuộc vào trí nhớ của từng developer.

Thứ tự tham khảo:

1. Đánh dấu plugin ở trạng thái stopping và từ chối request/tác vụ mới.
2. Hủy listener, subscription và đăng ký toàn cục để host không gửi việc mới đến plugin.
3. Hủy scheduled task và task đang chờ; chờ các tác vụ đang chạy hoàn tất trong deadline.
4. Dừng thread và executor do plugin sở hữu; khôi phục TCCL trên worker dùng chung.
5. Xóa ThreadLocal/InheritableThreadLocal trên các thread đã sử dụng context của plugin.
6. Gỡ MBean, JDBC driver, logging handler, service/provider và registry entry thuộc plugin.
7. Xóa cache reflection, serializer, resource bundle hoặc metadata của plugin trong framework dùng chung.
8. Đóng socket, connection, stream, file và tài nguyên native của plugin.
9. Xóa các reference cuối cùng đến instance, `Class`, method handle và loader; đóng `URLClassLoader` nếu plugin dùng loader đó.

```mermaid
flowchart TD
    A["Plugin nhận yêu cầu stop"] --> B["Ngừng nhận request và task mới"]
    B --> C["Gỡ listener / subscription / registry"]
    C --> D["Cancel task và dừng scheduler"]
    D --> E["Drain hoặc interrupt worker trong deadline"]
    E --> F["Dọn ThreadLocal và khôi phục TCCL"]
    F --> G["Xóa cache reflection và metadata"]
    G --> H["Đóng DB, socket, file và tài nguyên native"]
    H --> I["Bỏ reference đến instance, Class và loader"]
    I --> J["Loader đủ điều kiện GC/class unloading"]
```

Đây là thứ tự khái quát. Với hệ thống cụ thể, hãy dựa vào đồ thị phụ thuộc: worker cần database để hoàn tất request thì không đóng database trước khi worker dừng; log cần hoạt động đến cuối để ghi nhận lỗi cleanup thì đóng log sau cùng.

### 8.1. Dùng danh sách handle để tránh quên cleanup

Plugin có thể giữ các handle đóng được:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class PluginLifecycle implements AutoCloseable {
    private final List<AutoCloseable> registrations = new ArrayList<>();
    private final ExecutorService executor =
            Executors.newFixedThreadPool(2);
    private boolean closed;

    public synchronized void addRegistration(AutoCloseable registration) {
        if (closed) {
            throw new IllegalStateException("Plugin is closed");
        }
        registrations.add(registration);
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }

        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Plugin executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new Exception("Interrupted while stopping plugin executor", e);
        }

        Exception failure = null;
        List<AutoCloseable> remaining = new ArrayList<>();
        for (int i = registrations.size() - 1; i >= 0; i--) {
            try {
                registrations.get(i).close();
            } catch (Exception e) {
                remaining.add(registrations.get(i));
                if (failure == null) {
                    failure = e;
                } else {
                    failure.addSuppressed(e);
                }
            }
        }
        registrations.clear();
        for (int i = remaining.size() - 1; i >= 0; i--) {
            registrations.add(remaining.get(i));
        }
        closed = registrations.isEmpty();

        if (failure != null) {
            throw failure;
        }
    }
}
```

Đây là khung minh họa, cần bổ sung xử lý timeout, interrupt và đóng các tài nguyên cụ thể của ứng dụng. Điểm chính là mọi đăng ký được lưu lại ngay lúc tạo, cleanup theo thứ tự ngược và chỉ xóa handle đã đóng thành công. Nếu một handle đóng thất bại, nó được giữ lại để caller có thể thử cleanup lại; `close()` chỉ đánh dấu hoàn tất khi không còn handle cần đóng. Nếu executor không dừng sau timeout, ví dụ ném lỗi trước khi đóng các đăng ký mà worker có thể vẫn cần. Không unload plugin trong khi worker còn chạy.

## 9. Chẩn đoán bằng heap dump và đường tham chiếu

### 9.1. Tìm loader cũ trong heap dump

Heap dump giúp xác định object nào đang giữ class loader. Trên HotSpot, có thể tạo dump bằng:

```bash
jcmd <pid> GC.heap_dump filename=heap-after-reload.hprof
```

Heap dump có thể lớn và việc tạo dump có thể gây pause hoặc tạo tải I/O; hãy chọn thời điểm và nơi lưu phù hợp. Dùng công cụ phân tích như Eclipse MAT hoặc công cụ tương đương để:

1. Tìm các đối tượng `ClassLoader` hoặc implementation loader của framework.
2. Xác định loader cũ theo tên, ID hoặc URL/JAR mà nó quản lý.
3. Mở *Path to GC Roots* để tìm đường tham chiếu mạnh từ GC root đến loader.
4. Xem dominator tree để biết object/cache nào giữ phần lớn graph của plugin.
5. Kiểm tra `Thread`, `ThreadLocalMap`, `Executor`, queue, static field, listener registry, MBean hoặc reflection cache trong đường giữ.
6. So sánh loader đang hoạt động với loader thuộc lần deploy trước.

Không chỉ tìm đối tượng `ClassLoader` rồi kết luận leak. Cần chứng minh loader đáng lẽ đã dừng nhưng vẫn reachable qua một root không còn cần thiết.

### 9.2. Heap dump không cho biết toàn bộ Metaspace

Class metadata thường nằm trong Metaspace của HotSpot, không phải tất cả đều là object heap thông thường. Heap dump giúp tìm object graph giữ loader; cần ghép với số liệu Metaspace và class unloading để xác nhận tác động đến metadata.

Một số lệnh hữu ích:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
```

`VM.native_memory` cần Native Memory Tracking (NMT) được bật khi JVM khởi động, ví dụ `-XX:NativeMemoryTracking=summary`. Nếu NMT không bật, lệnh có thể không cung cấp dữ liệu chi tiết cần thiết. Lệnh và output phụ thuộc phiên bản HotSpot; dùng `jcmd <pid> help` để kiểm tra.

## 10. Kết hợp class loading log, JFR và thread dump

### 10.1. Theo dõi class load/unload

Trên JDK 9 trở lên:

```bash
java -Xlog:class+load=info,class+unload=info,gc+metaspace=info \
     -jar app.jar
```

Log giúp theo dõi lớp nào được nạp/dỡ và biến động Metaspace trong cùng thời gian. Trên JDK 8, có thể dùng `-verbose:class` và các cờ HotSpot tương ứng như `-XX:+TraceClassLoading`/`-XX:+TraceClassUnloading` nếu runtime hỗ trợ.

### 10.2. Đo số lớp qua ClassLoadingMXBean

```java
ClassLoadingMXBean bean =
        ManagementFactory.getClassLoadingMXBean();

System.out.println("loaded=" + bean.getLoadedClassCount());
System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
System.out.println("unloaded=" + bean.getUnloadedClassCount());
```

Lấy mẫu trước và sau mỗi chu kỳ reload. Tổng số đã nạp tăng là bình thường; cần xem số lớp hiện tại, số đã unload, số loader và Metaspace có ổn định sau khi các plugin cũ dừng hay không.

### 10.3. Thread dump tìm thread giữ loader

```bash
jcmd <pid> Thread.print -l
```

Tìm:

- Thread có tên thuộc plugin cũ.
- Worker còn sống trong executor của host.
- Thread đang chạy hoặc chờ trong mã plugin.
- Thread có stack chứa plugin class.
- TCCL không phải loader mặc định dự kiến (có thể cần in TCCL bằng diagnostic code nếu thread dump không hiển thị đủ).
- Thread bị block trong I/O hoặc chờ lock khiến shutdown không hoàn tất.

Thread dump là ảnh chụp tại một thời điểm. Một thread đang `WAITING` có thể hoàn toàn bình thường; hãy xác định ai sở hữu thread và vì sao nó còn sống sau khi plugin dừng.

### 10.4. JFR quan sát hoạt động theo thời gian

Với JDK hỗ trợ JFR:

```bash
jcmd <pid> JFR.start name=loader-leak settings=profile duration=120s filename=loader-leak.jfr
jfr summary loader-leak.jfr
```

JFR giúp tương quan class load/unload, GC, thread và allocation events theo thời gian. Tên event và mức ghi phụ thuộc JDK, recording settings và JVM implementation. JFR không tự chứng minh retention path; dùng heap dump để tìm root giữ loader.

## 11. Phân biệt leak với class loading bình thường

Một ứng dụng có thể nạp thêm lớp khi:

- Framework khởi tạo proxy, serializer hoặc class được generate động.
- Người dùng truy cập chức năng mới khiến lazy loading diễn ra.
- Plugin mới được triển khai và vẫn đang hoạt động.
- JIT, reflection hoặc instrumentation làm phát sinh cấu trúc runtime bổ sung.

Vì vậy, số lớp tăng trong một khoảng thời gian không đủ để kết luận leak. Hãy tạo một phép đo có kiểm soát:

| Thời điểm | Dữ liệu cần ghi |
|---|---|
| Trước khi nạp plugin | Loaded count, unloaded count, Metaspace, số loader đang hoạt động |
| Sau khi nạp plugin | Số lớp tăng, loader mới, thread/task/cache được tạo |
| Sau khi dừng plugin | Đã gỡ listener, task, ThreadLocal, TCCL và cache chưa? |
| Sau khi chờ GC/unloading phù hợp | Số loader/lớp cũ có giảm không, Metaspace có ổn định không? |
| Sau nhiều chu kỳ reload | Có xu hướng tăng tuyến tính theo số lần reload không? |

Không dùng `System.gc()` như một điều kiện kiểm thử bắt buộc. Nó chỉ là yêu cầu/hint và JVM có thể bỏ qua. Có thể dùng nó trong một thử nghiệm cô lập để hỗ trợ quan sát, nhưng kết luận cần dựa vào nhiều chu kỳ và công cụ runtime.

Một dấu hiệu mạnh của leak là sau mỗi lần reload, số loader cũ còn sống tăng đều dù số plugin hoạt động giữ nguyên; heap dump cho thấy các loader đó có đường tham chiếu từ cache/thread/registry của host; sau khi gỡ đúng tham chiếu, số loader và Metaspace ổn định qua các chu kỳ tiếp theo.

## 12. Quy trình điều tra và sửa lỗi

Khi nghi ngờ class loader leak, làm theo thứ tự:

1. **Xác định nhịp phát sinh.** Ghi số lần deploy/reload, plugin đang hoạt động và thời điểm Metaspace bắt đầu tăng.
2. **Đo class loading.** Thu `ClassLoadingMXBean`, class loader statistics và log class unload qua nhiều chu kỳ.
3. **Xác định loader cũ.** Tìm loader của plugin đã dừng nhưng vẫn xuất hiện trong thống kê.
4. **Chụp heap dump.** Dùng Path to GC Roots và dominator tree để tìm object giữ loader.
5. **Kiểm tra thread.** Lấy thread dump, kiểm tra worker, TCCL, ThreadLocal, executor, scheduler và task queue.
6. **Kiểm tra registry/cache.** Tìm static cache của host, listener, MBean, JDBC driver, reflection metadata và provider registry.
7. **Sửa tại nơi sở hữu.** Hủy đăng ký, remove ThreadLocal trên đúng thread, khôi phục TCCL, cancel task, dừng worker, clear cache và đóng tài nguyên.
8. **Tái hiện nhiều lần.** Chạy lại cùng số chu kỳ reload và thu cùng bộ metric.
9. **Xác nhận kết quả.** Loader cũ đủ điều kiện unload; số loader và Metaspace không tăng không giới hạn; chức năng plugin mới vẫn hoạt động.

Tránh sửa triệu chứng bằng cách tăng `-XX:MaxMetaspaceSize` hoặc tăng RAM trước khi xác định retention path. Tăng giới hạn có thể trì hoãn lỗi nhưng không loại bỏ nguyên nhân giữ loader.

## 13. Bài thực hành: tạo và sửa một class loader leak

Thực hành trên ứng dụng thử nghiệm với host loader sống lâu và plugin loader được tạo lại nhiều lần.

### Bước 1: Tạo API và plugin

Đặt một interface `Plugin` trong host classpath. Plugin JAR chứa implementation `ExamplePlugin` và một listener. Host nạp plugin bằng một `URLClassLoader` riêng.

### Bước 2: Cố ý tạo đường tham chiếu giữ loader

Cho host đăng ký plugin instance vào static registry của host và lưu listener vào event bus. Sau đó đóng `URLClassLoader` nhưng cố ý không unregister instance/listener.

### Bước 3: Reload nhiều lần

Tạo một loader mới ở mỗi vòng, nạp plugin rồi dừng. Ghi `ClassLoadingMXBean`, `VM.classloader_stats` và Metaspace sau mỗi vòng. Quan sát các loader cũ vẫn tồn tại.

### Bước 4: Tìm retention path

Tạo heap dump. Dùng công cụ phân tích tìm loader cũ và đường tham chiếu từ static registry hoặc event bus của host. Xác định instance/listener nào đang giữ loader.

### Bước 5: Sửa cleanup

Thêm `close()` cho plugin để hủy subscription, unregister instance, hủy task, remove ThreadLocal và khôi phục TCCL. Nếu plugin sở hữu executor, shutdown và chờ worker kết thúc.

### Bước 6: Xác nhận

Lặp lại cùng số chu kỳ reload. So sánh số loader, số lớp đã unload, Metaspace và heap retention path. Kết quả tốt là loader cũ không còn bị giữ bởi host, số liệu ổn định sau các chu kỳ thu hồi phù hợp và plugin mới vẫn khởi động/dừng bình thường.

## 14. Những ngộ nhận cần tránh

- **“Có static field là chắc chắn leak.”** Static state nằm trong graph không còn reachable vẫn có thể được thu hồi; cần tìm đường từ GC root.
- **“WeakHashMap luôn ngăn class loader leak.”** Value có thể giữ key/class/loader bằng tham chiếu mạnh.
- **“ThreadLocal key yếu nên value tự biến mất ngay.”** Value là strong reference và entry stale có thể tồn tại cho đến khi map dọn.
- **“Đóng URLClassLoader là đủ.”** `close()` đóng tài nguyên JAR/URL; không tự xóa cache, thread hoặc object đang giữ loader.
- **“Thread pool đã rảnh thì không giữ plugin.”** Worker còn sống có thể giữ TCCL; queue có thể còn task của plugin.
- **“Hủy Future luôn dừng task.”** Task đang chạy cần phản hồi interrupt và được chờ kết thúc.
- **“Gọi System.gc() sẽ unload lớp.”** GC và class unloading không có thời điểm được bảo đảm bởi lời gọi này.
- **“Metaspace tăng đồng nghĩa class loader leak.”** Có thể do tải lớp hợp lệ; cần đối chiếu loader, unload count và retention path.
- **“Tăng MaxMetaspaceSize là sửa lỗi.”** Nó chỉ tăng giới hạn, không xóa tham chiếu đang giữ loader.

## Ghi nhớ

Class loader leak xảy ra khi một tham chiếu từ GC root sống lâu giữ loader của thành phần đã dừng. Những nguồn thường gặp là static registry/cache của host, listener, MBean, JDBC driver, `ThreadLocal`, TCCL, thread, executor, task queue và reflection metadata. Static graph nằm hoàn toàn trong plugin không tự ngăn loader bị thu hồi; cần tìm đường tham chiếu ra ngoài. Khi dừng plugin, hủy đăng ký, remove ThreadLocal trên đúng thread, khôi phục TCCL, cancel task, dừng worker, xóa cache và đóng tài nguyên. Dùng heap dump để tìm Path to GC Roots, thread dump để kiểm tra worker, class loader statistics và JFR/GC log để theo dõi xu hướng qua nhiều chu kỳ reload.
