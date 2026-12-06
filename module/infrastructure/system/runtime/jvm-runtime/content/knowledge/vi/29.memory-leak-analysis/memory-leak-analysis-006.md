# Rò rỉ do bộ nhớ đệm, collection, listener và static reference

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vì sao cache, collection, listener registry và static field có thể giữ object sống lâu hơn lifecycle dự kiến.
- Phân biệt memory leak, allocation churn, cache growth hợp lệ và backlog do hệ thống xử lý chậm.
- Lần theo reference path từ GC roots để tìm component sở hữu object graph.
- Nhận diện cache không giới hạn, key cardinality tăng, entry hết hạn nhưng chưa bị loại bỏ và value giữ ngược key.
- Phát hiện collection tích lũy dữ liệu do thiếu remove, clear, eviction hoặc giới hạn capacity.
- Phân tích listener, callback, lambda và subscription giữ enclosing object hoặc request context.
- Hiểu static field, singleton, ThreadLocal và class loader có thể kéo dài lifetime của object.
- Thiết kế cleanup rõ ràng bằng close/unregister, bounded queue, eviction và lifecycle ownership.
- Dùng heap dump, Eclipse MAT, JFR và runtime metrics để xác minh leak.
- Kiểm tra hiệu quả sửa lỗi qua workload tương đương và nhiều snapshot.

## 1. Memory leak trong Java là gì?

Trong Java, garbage collector thu hồi object không còn reachable theo quy tắc reachability của JVM. Vì vậy, memory leak thường xảy ra khi ứng dụng vẫn giữ strong reference tới object mà về mặt nghiệp vụ đã không còn cần dùng.

Một object có thể không còn được request nào sử dụng, nhưng vẫn nằm trong cache, collection, listener registry, static field hoặc task queue. GC nhìn thấy đường reference từ GC root tới object và phải giữ object sống.

Ví dụ:

```text
GC Root
  |
  v
ApplicationContext
  |
  v
GlobalCache
  |
  v
Map
  |
  +----> Entry 1 ----> Payload
  +----> Entry 2 ----> Payload
  +----> Entry 3 ----> Payload
```

Nếu các entry không bao giờ được loại bỏ, object graph tiếp tục tăng. Vấn đề nằm ở chính sách ownership/lifecycle của cache, không phải GC quên thu hồi object.

### 1.1. Leak khác allocation churn

- **Memory leak/retention:** object không còn cần thiết nhưng vẫn reachable; live set hoặc retained heap tăng theo thời gian.
- **Allocation churn:** object được tạo nhanh và cũng được thu hồi nhanh; allocation rate cao nhưng live set sau GC có thể ổn định.
- **Legitimate growth:** dữ liệu tăng theo workload hoặc cache warm-up rồi ổn định trong giới hạn thiết kế.
- **Backlog growth:** queue tích lũy task do tốc độ producer cao hơn consumer; đây có thể là vấn đề capacity/throughput và cũng có thể dẫn tới OOM.

Một heap used cao trước GC không tự chứng minh leak. Hãy xem heap after GC, retained object graph, tốc độ tăng và expected lifetime.

### 1.2. Những câu hỏi cần trả lời

Khi nghi memory leak do cache, collection, listener hoặc static reference, hãy hỏi:

1. Object nào đang chiếm heap?
2. Component nào đang giữ reference?
3. Reference path nào nối object tới GC root?
4. Object có còn được nghiệp vụ sử dụng không?
5. Lifecycle nào lẽ ra phải remove, clear, unregister hoặc close?
6. Có giới hạn size/weight/TTL/queue capacity không?
7. Sau khi cleanup, retained heap có giảm hoặc ổn định dưới workload tương đương không?

## 2. Cache có thể trở thành memory leak như thế nào?

Cache giữ object nhằm tăng tốc truy cập. Đây là hành vi có chủ đích, nhưng cache phải có ownership policy và giới hạn phù hợp.

### 2.1. Cache không giới hạn

Ví dụ đơn giản:

```java
public final class UserCache {
    private static final Map<String, UserProfile> CACHE =
            new ConcurrentHashMap<>();

    public static UserProfile getOrLoad(String userId) {
        return CACHE.computeIfAbsent(userId, UserRepository::load);
    }
}
```

Mỗi userId mới có thể tạo một entry. Nếu userId có cardinality rất lớn và không bao giờ bị remove, cache giữ tất cả UserProfile tới khi class loader hoặc process kết thúc.

Các dấu hiệu:

- Entry count tăng liên tục.
- Key cardinality tăng theo request hoặc tenant.
- Retained heap của cache tăng sau mỗi chu kỳ workload.
- Không có eviction, TTL hoặc explicit invalidation.
- Một số entry thuộc user/session đã không còn hoạt động.

ConcurrentHashMap bảo đảm concurrency cho thao tác map; nó không tự giới hạn dung lượng và không tự hết hạn entry.

### 2.2. TTL không đồng nghĩa với xóa đúng thời điểm

TTL (time to live) mô tả thời gian entry được xem là hết hạn. Cách cache thực thi expiry phụ thuộc thư viện và cấu hình.

Một số cache chỉ loại entry hết hạn khi có thao tác truy cập, maintenance hoặc cleanup định kỳ. Vì vậy, entry đã hết hạn theo thời gian có thể vẫn chiếm memory cho tới khi cleanup diễn ra.

Phân biệt:

- **Logical expiration:** entry không còn được trả về như dữ liệu hợp lệ.
- **Physical removal:** entry và reference tới value đã bị xóa khỏi cấu trúc lưu trữ.
- **Reclamation:** GC thu hồi object khi không còn reference mạnh nào khác.

Một entry có thể hết hạn logic nhưng chưa được remove vật lý. Nếu cache không có maintenance phù hợp hoặc không có access tiếp theo, retained heap có thể còn cao.

### 2.3. Expire-after-access có thể giữ entry lâu hơn dự kiến

Với chính sách hết hạn theo lần truy cập, mỗi lần đọc entry có thể làm mới thời hạn. Một entry ít được dùng có thể hết hạn; một entry liên tục được truy cập có thể tồn tại rất lâu.

Đây có thể là hành vi đúng nếu entry đang hoạt động. Nhưng nếu value chứa session/request data không còn cần thiết, access liên tục có thể che khuất lỗi lifecycle.

Hãy chọn policy theo nghiệp vụ:

- Expire-after-write nếu dữ liệu cần hết hạn sau một khoảng thời gian cố định từ lúc ghi.
- Expire-after-access nếu dữ liệu còn hữu ích khi được truy cập thường xuyên.
- Maximum size/weight để bảo đảm giới hạn memory.
- Explicit invalidation khi entity hoặc session kết thúc.

TTL đơn lẻ không thay thế maximum size khi tốc độ thêm key cao.

### 2.4. Giới hạn entry count và giới hạn weight

Maximum entry count chỉ giới hạn số entry. Nếu mỗi value có kích thước rất khác nhau, một cache 10.000 entry vẫn có thể giữ nhiều GiB.

Weight-based eviction tính trọng lượng ước lượng của entry, ví dụ payload bytes hoặc chi phí nghiệp vụ. Weight cần được tính nhất quán và cập nhật đúng khi value thay đổi.

| Chính sách | Bảo vệ điều gì | Hạn chế |
|---|---|---|
| Maximum entry count | Số entry | Không phản ánh kích thước value |
| Maximum weight | Tổng trọng lượng ước lượng | Weight function có thể không chính xác |
| TTL/expire-after-write | Tuổi entry | Key mới liên tục vẫn có thể tạo lượng lớn entry trong TTL window |
| Expire-after-access | Entry không được dùng gần đây | Truy cập thường xuyên kéo dài lifetime |
| Explicit invalidation | Lifecycle nghiệp vụ | Mọi nhánh kết thúc phải gọi invalidation |
| Admission policy | Tránh cache dữ liệu ít giá trị | Cần hiểu workload và hit ratio |

Một cache an toàn thường cần nhiều hơn một policy, ví dụ maximum weight kết hợp expiry và explicit invalidation.

### 2.5. Value có thể giữ object graph lớn

Một entry có thể chỉ có key ngắn nhưng value chứa:

- Response body hoặc byte array lớn.
- Entity graph có nhiều quan hệ.
- Request context hoặc security principal.
- Session state.
- Class metadata, reflection object hoặc callback.
- Object có reference ngược về service/container.

Hãy kiểm tra retained size của value, không chỉ số entry. Một entry lớn có thể giữ graph lớn hơn nhiều so với shallow size của cache node.

### 2.6. Cache key và value có thể tạo reference cycle

Object graph có thể có vòng tham chiếu:

```text
Cache
  |
  v
Entry
  |       ^
  v       |
Value ----+
```

Cycle không phải leak tự thân. Nếu toàn bộ cycle không còn reachable từ GC root, GC vẫn có thể thu hồi nó. Leak xuất hiện khi một root hoặc owner lâu dài vẫn giữ một đường vào cycle.

## 3. Collection tích lũy dữ liệu ngoài dự kiến

Collection là cấu trúc lưu trữ phổ biến và cũng là nơi retention dễ bị bỏ qua.

### 3.1. List dùng như lịch sử không giới hạn

```java
public final class RequestHistory {
    private final List<RequestRecord> records = new ArrayList<>();

    public void record(RequestRecord record) {
        records.add(record);
    }
}
```

Nếu records chỉ thêm mà không có giới hạn hoặc retention policy, list tăng cùng số request. Mỗi RequestRecord có thể giữ payload, headers, user context hoặc exception stack.

Cách xử lý phụ thuộc yêu cầu:

- Giới hạn số bản ghi gần nhất bằng ring buffer hoặc bounded deque.
- Lưu lịch sử lâu dài vào storage ngoài process.
- Xóa record theo thời gian hoặc theo trạng thái.
- Chỉ lưu fields cần thiết, không giữ request object gốc.

Không xóa record đang được consumer sử dụng; cần xác định concurrency và ownership.

### 3.2. Map giữ key có cardinality cao

Map có thể tăng liên tục khi key là:

- Request ID hoặc trace ID.
- User/session ID không được expire.
- URL chứa query/path biến động.
- Tenant ID do người dùng tạo.
- Cache key chứa timestamp hoặc random suffix.
- Class hoặc Method object được tạo từ class loader khác nhau.

Theo dõi cả số key mới mỗi phút, current size, removal rate và age distribution. Key cardinality tăng không nhất thiết là lỗi nếu dữ liệu có lifecycle rõ ràng; vấn đề là dữ liệu không được giới hạn hoặc cleanup.

### 3.3. Queue không giới hạn

Queue giữ reference tới mọi task đang chờ. Một Runnable có thể capture request, payload, response callback và service object.

```java
ExecutorService executor = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<>()
);
```

LinkedBlockingQueue không truyền capacity trong constructor này có capacity thực tế rất lớn. Nếu producer liên tục submit nhanh hơn consumer, queue có thể giữ hàng trăm nghìn task.

Hậu quả:

- Retained heap tăng theo backlog.
- Task cũ thực thi quá muộn, dữ liệu đã hết hạn.
- Latency tăng do queueing delay.
- OOM trước khi worker xử lý kịp.
- Shutdown khó hoàn tất vì queue còn nhiều task.

Dùng bounded queue, rejection/backpressure policy, timeout, cancellation hoặc giới hạn concurrency phù hợp. Rejection policy phải được thiết kế theo semantics nghiệp vụ; không bỏ task âm thầm nếu task bắt buộc phải chạy.

### 3.4. Collection đã clear nhưng object vẫn sống

Gọi `clear()` loại reference khỏi collection, nhưng object có thể còn reachable qua:

- Một collection khác.
- Field static hoặc singleton.
- ThreadLocal.
- Listener registry.
- Task đang chạy.
- Local variable còn sống trong stack frame.
- Cache hoặc framework registry.

Nếu retained heap không giảm sau clear, hãy kiểm tra mọi retaining path, không giả định `clear()` thất bại.

### 3.5. Sublist và view có thể giữ backing collection

Một view như `subList()` có thể giữ reference tới backing list. Giữ một phần nhỏ của list trong thời gian dài có thể khiến backing array hoặc cấu trúc lớn hơn vẫn reachable, tùy implementation/runtime.

Nếu cần giữ một phần dữ liệu độc lập, tạo bản sao phù hợp thay vì giữ view khi lifecycle của backing collection đã kết thúc. Kiểm tra memory behavior theo implementation thực tế.

### 3.6. Map key/value tham chiếu lẫn nhau

Một map giữ key và value mạnh. Nếu value trỏ ngược tới key, việc dùng weak key ở một cấu trúc khác hoặc xóa reference bên ngoài có thể không đủ nếu còn đường strong reference khác.

Khi phân tích collection, đọc cả key, value, entry node, wrapper và object graph mà chúng capture.

## 4. Listener, callback và event registry

Listener thường đăng ký vào component sống lâu hơn đối tượng đăng ký. Nếu quên unregister, registry giữ listener và listener có thể giữ toàn bộ object graph của subscriber.

### 4.1. Strong listener registry

```java
public final class EventBus {
    private final List<EventListener> listeners = new ArrayList<>();

    public void register(EventListener listener) {
        listeners.add(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

Nếu subscriber kết thúc lifecycle mà không gọi unregister, EventBus vẫn giữ listener. Listener có thể giữ enclosing service, UI model, session hoặc request state.

Một listener registry cần có API unregister và quy ước owner rõ ràng. Đăng ký và hủy đăng ký nên nằm trong cùng lifecycle.

### 4.2. Subscription handle với AutoCloseable

Một cách làm giúp cleanup dễ nhìn hơn là trả về handle:

```java
public final class EventBus {
    private final Set<EventListener> listeners =
            ConcurrentHashMap.newKeySet();

    public AutoCloseable subscribe(EventListener listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

Subscriber có thể quản lý handle:

```java
try (AutoCloseable subscription = eventBus.subscribe(this::onEvent)) {
    runComponentLifecycle();
}
```

Khi scope kết thúc, `close()` unregister listener. Trong ứng dụng dài hạn, có thể giữ handle như một field và đóng nó trong `stop()`/`close()`.

Ví dụ rút gọn cần xử lý exception theo API thực tế; nếu `close()` có thể ném checked exception, caller phải xử lý phù hợp.

### 4.3. Lambda có thể capture enclosing object

Lambda không capture mọi biến cục bộ, nhưng các biến được sử dụng và `this` có thể được capture. Ví dụ:

```java
public final class ScreenController {
    private final LargeModel model;

    public void start(EventBus bus) {
        bus.register(event -> model.handle(event));
    }
}
```

Lambda tham chiếu tới model và có thể capture instance `ScreenController`. Nếu EventBus sống toàn process, lambda có thể giữ controller cùng các field khác của nó.

Khi đăng ký callback:

- Xác định object nào được capture.
- Tránh capture request/session nếu callback sống lâu hơn request.
- Lưu subscription handle.
- Unregister trong lifecycle kết thúc.
- Kiểm tra registry có giữ callback sau khi subscriber dispose không.

### 4.4. Weak listener không phải giải pháp mặc định

Weak listener registry có thể tránh giữ subscriber bằng strong reference, nhưng có trade-off:

- Listener có thể bị GC nếu subscriber không giữ reference mạnh tới chính listener.
- Callback có thể biến mất ngoài thời điểm nghiệp vụ mong muốn.
- Cần wrapper và xử lý cleanup stale entries.
- Weak reference không thay thế lifecycle rõ ràng.
- Value/wrapper có thể vô tình giữ subscriber qua một đường strong reference khác.

Nếu dùng weak listener, subscriber thường vẫn cần giữ listener object trong field và registry cần loại bỏ wrapper đã stale. Dùng nó khi semantics cho phép listener tự biến mất theo reachability.

### 4.5. Listener registration lặp lại

Một component có thể đăng ký cùng listener nhiều lần khi reconnect, retry hoặc gọi `start()` lặp. Nếu API cho phép duplicate registration, registry có thể tích lũy nhiều entry và callback chạy nhiều lần.

Kiểm tra:

- `start()` có idempotent không?
- Registration có được deduplicate không?
- `stop()` có unregister đúng instance/wrapper không?
- Retry có tạo subscription mới trước khi đóng subscription cũ không?

## 5. Static reference và singleton

Static field có lifetime gắn với class/class loader. Một static collection hoặc singleton có thể giữ object graph trong suốt thời gian class loader còn sống.

### 5.1. Static collection

```java
public final class GlobalRegistry {
    private static final Map<String, Session> SESSIONS =
            new ConcurrentHashMap<>();

    private GlobalRegistry() {}

    public static void add(Session session) {
        SESSIONS.put(session.id(), session);
    }
}
```

Nếu không có remove khi session đóng hoặc hết hạn, static map có thể giữ Session và toàn bộ graph mà Session tham chiếu.

Static field không sai theo bản chất. Nó phù hợp cho dữ liệu process-wide có lifetime tương ứng. Vấn đề xảy ra khi dữ liệu request/session/component ngắn hạn được đặt vào owner sống lâu mà không có cleanup.

### 5.2. Singleton có thể kéo dài lifetime của dependency

Một singleton service giữ một collection, callback hoặc context có thể giữ toàn bộ object graph. Khi MAT hiển thị path qua `ApplicationContext -> Singleton -> field`, hãy xác định field nào là owner thực tế và vì sao nó còn chứa object.

Không chỉ tìm static field trực tiếp. Một static reference có thể giữ singleton, singleton giữ cache, cache giữ entry, entry giữ payload.

### 5.3. Static registry và ClassLoader leak

Trong app server, plugin system hoặc hot reload, mỗi deployment có thể tạo class loader mới. Nếu một registry sống lâu ở parent class loader giữ class, instance, callback hoặc thread context từ child loader cũ, loader cũ không thể được thu hồi.

Các retaining path thường gặp:

```text
System / Parent ClassLoader Root
  |
  v
Global Registry
  |
  v
Listener / Driver / Cache Entry
  |
  v
Class or Instance from Old Deployment
  |
  v
Old ClassLoader
```

Kiểm tra:

- Registry có deregister class/instance khi undeploy không?
- JDBC driver hoặc logging handler có được unregister không?
- Shutdown hook có bị giữ lại không?
- Thread context class loader có được khôi phục không?
- ThreadLocal có giữ object từ deployment cũ không?
- Cache/reflection metadata có giữ `Class`, `Method` hoặc `ClassLoader` không?

### 5.4. Class metadata và static fields

Static field của class có thể giữ instance; class được giữ bởi class loader. Vì thế, một object graph có thể tồn tại thông qua chuỗi class loader → class → static field → object.

Khi điều tra, cần phân biệt:

- Class loader còn sống vì deployment vẫn active.
- Class loader cũ đáng lẽ đã được unload nhưng còn reachable.
- Class metadata footprint tăng do nhiều class được load hợp lệ.
- Static application data tăng do registry không cleanup.

## 6. ThreadLocal và các reference sống theo thread

ThreadLocal không phải static collection theo nghĩa thông thường, nhưng thường xuất hiện trong leak do worker thread tồn tại lâu hơn request.

Thread giữ ThreadLocalMap; entry giữ value. Nếu pool thread tái sử dụng qua nhiều request và code không gọi remove, value có thể sống tới lần set tiếp theo hoặc tới khi thread kết thúc, tùy key/value và cleanup behavior.

Ví dụ:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

public void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    process(request);
    // Nếu không cleanup, worker thread có thể giữ context.
}
```

Cách an toàn hơn:

```java
public void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Cleanup phải chạy trên mọi nhánh, kể cả exception và cancellation. Nếu có nested scope, cần thiết kế restore previous value thay vì remove mù quáng.

## 7. WeakHashMap và các loại reference: hiểu đúng giới hạn

### 7.1. WeakHashMap chỉ weak key

WeakHashMap giữ key bằng weak reference, nhưng value vẫn là strong reference. Nếu value trực tiếp hoặc gián tiếp tham chiếu lại key, map → value → key có thể giữ key reachable, làm mục đích weak key không đạt được.

Ví dụ dễ gây vấn đề:

```java
Map<Key, Value> map = new WeakHashMap<>();
map.put(key, new Value(key));
```

Ở đây Value giữ key. Cần phân tích cả value graph và đường reference ngược, không chỉ thấy class WeakHashMap rồi kết luận entry sẽ tự biến mất.

### 7.2. SoftReference không phải bounded cache

SoftReference có thể được xử lý theo memory pressure nhưng thời điểm thu hồi không phải TTL hay maximum size có thể dự đoán. Dùng soft reference không bảo đảm cache có giới hạn ổn định hoặc hit behavior tốt.

Nếu cần cache có capacity, expiry, metrics và eviction rõ ràng, dùng cache policy tường minh.

### 7.3. WeakReference không thay thế unregister

WeakReference chỉ thay đổi reachability của referent theo semantics của reference. Nó không dọn các wrapper, queue, listener metadata hoặc external resource tự động theo mọi thiết kế.

Nếu listener phải tồn tại khi component active, owner nên giữ listener mạnh và unregister khi component kết thúc.

### 7.4. ReferenceQueue và stale wrapper

Nếu tự xây cấu trúc weak-reference, ReferenceQueue có thể giúp phát hiện referent đã được enqueue để loại wrapper khỏi registry. Nếu không drain queue, registry vẫn có thể tích lũy wrapper/stale entry dù referent đã được GC.

Tự xây weak cache phức tạp hơn việc thay một field thành WeakReference. Phải xử lý concurrency, queue cleanup, value-to-key cycle và semantics truy cập.

## 8. Xác định retaining path bằng heap dump và MAT

### 8.1. Thu heap dump

Trên HotSpot có thể dùng:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/retention-investigation.hprof
```

Xác nhận PID, disk space, quyền truy cập và ảnh hưởng pause trước khi dump. Heap dump có thể chứa dữ liệu nhạy cảm; bảo vệ file và retention policy.

### 8.2. Dùng Histogram để tìm nhóm object

Trong Eclipse MAT:

1. Mở heap dump.
2. Xem Overview.
3. Mở Histogram.
4. Sắp xếp theo số instance hoặc aggregate shallow heap.
5. Tìm các class như cache entry, session, listener wrapper, request context, byte array hoặc task.
6. Chọn nhóm class đáng ngờ và xem instances.

Histogram cho biết nhóm object đang tồn tại và tổng shallow heap; nó không tự xác định owner.

### 8.3. Dùng Dominator Tree

1. Mở Dominator Tree.
2. Sắp xếp theo retained heap giảm dần.
3. Tìm cache, map, queue, registry, thread hoặc application component.
4. Mở rộng dominator chain.
5. Xác định field nghiệp vụ đang giữ graph.
6. So sánh retained size với shallow size và instance count.

Một map có retained heap lớn có thể là container; lần tiếp về service hoặc registry sở hữu map.

### 8.4. Path to GC Roots

Với object nghi ngờ:

1. Chọn instance.
2. Xem incoming references.
3. Chọn Path to GC Roots hoặc Merge Shortest Paths to GC Roots.
4. Kiểm tra tất cả path có ý nghĩa.
5. Phân biệt strong reference với weak/soft/phantom reference.
6. Ghi lại root, field, component và lifecycle cần kiểm tra.

Ví dụ:

```text
GC Root
  -> ApplicationContext
  -> NotificationService.listeners
  -> ListenerWrapper.listener
  -> ScreenController
  -> LargeViewModel
  -> byte[]
```

Owner cần xem xét là `NotificationService.listeners` và lifecycle đăng ký/hủy đăng ký, không phải byte array cuối path.

### 8.5. So sánh nhiều dump

Một dump chỉ là snapshot. Thu nhiều dump dưới workload tương đương và so sánh:

- Instance count của class.
- Retained heap của cache/registry/queue.
- Entry count và key cardinality.
- Thread count và ThreadLocal values.
- Số listener/subscription.
- Class loader cũ còn reachable.
- Heap after GC.

Nếu retained heap tăng theo chu kỳ và không giảm sau khi entity/request kết thúc, giả thuyết retention mạnh hơn. Nếu cache tăng rồi plateau trong capacity, đó có thể là hành vi hợp lệ.

## 9. Kết hợp JFR và metrics để tìm thời điểm tăng

JFR giúp xác định object được tạo ở đâu và hoạt động nào xảy ra trước khi heap tăng. Heap dump giúp xác định object còn được giữ bởi ai.

Các event/metrics hữu ích tùy JDK và settings:

- `jdk.ObjectAllocationSample`: allocation hot path.
- `jdk.ExecutionSample`: CPU call path.
- `jdk.JavaMonitorEnter`: monitor contention.
- `jdk.ThreadPark`: thread park/wait activity.
- `jdk.SocketRead`/`jdk.SocketWrite`: I/O duration.
- GC events và heap summary: collection, pause và heap occupancy.
- Cache metrics: hit/miss, size, eviction, load count.
- Queue metrics: depth, oldest task age, enqueue/dequeue rate.
- Listener metrics: registration count, active subscriptions.
- Thread metrics: live thread count, pool worker count.

Ví dụ: JFR cho thấy allocation `SessionContext` tăng; heap dump sau đó cho thấy các instance nằm dưới static `SessionRegistry`. Điều tra lifecycle remove/expiry thay vì chỉ tối ưu constructor.

Một cache có hit ratio cao vẫn có thể leak nếu size tăng không giới hạn. Metrics hit ratio không thay thế size/eviction/retained heap.

## 10. Thiết kế ownership và cleanup rõ ràng

### 10.1. Gắn owner với lifecycle

Mọi object được lưu trong cache, registry hoặc collection dài hạn cần có câu trả lời:

- Ai thêm object?
- Ai chịu trách nhiệm remove?
- Sự kiện nào kết thúc lifetime?
- Cleanup có idempotent không?
- Cleanup có chạy khi exception, timeout, cancellation và shutdown không?
- Có giới hạn capacity không?

Nếu không xác định được owner, reference có nguy cơ sống lâu hơn dự kiến.

### 10.2. Dùng close/unregister theo scope

Với listener, subscription và resource registration, API trả về AutoCloseable giúp caller sở hữu cleanup rõ ràng. Với component dài hạn, implement `close()` để unregister tất cả callback, clear collection tạm và dừng task.

Ví dụ:

```java
public final class WorkerComponent implements AutoCloseable {
    private final List<AutoCloseable> subscriptions = new ArrayList<>();

    public void addSubscription(AutoCloseable subscription) {
        subscriptions.add(subscription);
    }

    @Override
    public void close() throws Exception {
        for (AutoCloseable subscription : subscriptions) {
            subscription.close();
        }
        subscriptions.clear();
    }
}
```

Trong production, nên xử lý lỗi khi đóng từng subscription để một lỗi không ngăn cleanup các subscription còn lại. Cũng cần bảo đảm `close()` an toàn khi gọi nhiều lần.

### 10.3. Bound mọi cấu trúc tích lũy

Xem xét giới hạn cho:

- Cache entry count/weight.
- Queue capacity.
- Retry queue và dead-letter queue.
- Session registry.
- Listener/subscription count.
- Request history và diagnostic buffer.
- In-memory batch và aggregation window.

Khi đạt giới hạn, quyết định rõ: reject, backpressure, evict, persist, shed load hoặc giảm dữ liệu. Không để cấu trúc tăng vô hạn chỉ vì `OutOfMemoryError` chưa xảy ra.

### 10.4. Không giữ object lớn khi chỉ cần identifier

Nếu một task chỉ cần user ID hoặc order ID, đừng capture toàn bộ request/session object nếu không cần. Nếu audit cần lịch sử, lưu dữ liệu tối thiểu hoặc ghi ra external store.

Ví dụ, lambda capture request có thể giữ body, headers và context. Chuyển sang capture một immutable identifier có thể giảm retained graph đáng kể.

### 10.5. Tách cache data khỏi request lifecycle

Cache thường có lifetime dài hơn request. Không đưa object request-scoped vào cache nếu nó chứa reference tới response, security context hoặc mutable session.

Cache value nên có shape nhỏ, rõ ràng và không giữ ngược container/request. Nếu cache chứa object graph lớn, xác định maximum weight và invalidation policy.

## 11. Kiểm thử để ngăn tái phát

### 11.1. Test cleanup

Viết test xác minh:

- Unregister listener làm registry size giảm.
- Close component xóa subscription.
- Session expiration remove entry.
- Request kết thúc cleanup ThreadLocal.
- Queue bounded và rejection/backpressure hoạt động.
- Cache eviction diễn ra khi vượt giới hạn.

Có thể expose package-private metrics hoặc test hook để kiểm tra registry size. Tránh dựa vào `System.gc()` và `WeakReference.get() == null` như một assertion timing tuyệt đối vì GC không bảo đảm chạy đúng thời điểm test.

### 11.2. Test tải lặp

Chạy nhiều chu kỳ cùng workload:

1. Khởi động và warm-up.
2. Ghi baseline metrics.
3. Gửi một batch request/session/task.
4. Kết thúc lifecycle.
5. Chờ hệ thống drain queue và thực hiện collection tự nhiên.
6. Ghi cache size, queue depth, listener count, thread count và heap after GC.
7. Lặp lại vài chu kỳ.
8. Xác minh các cấu trúc bounded plateau và các registry quay về baseline dự kiến.

Nếu số object tăng đều theo số chu kỳ dù workload giống nhau, kiểm tra retaining path.

### 11.3. Test lifecycle bất thường

Không chỉ test happy path. Kiểm tra:

- Client disconnect trước callback.
- Request timeout.
- Exception trong callback.
- Task bị cancel.
- Retry và reconnect.
- Component close trong lúc event đang được publish.
- Application shutdown/redeploy.
- Downstream chậm làm queue backlog.

Leak thường nằm trong nhánh cleanup bị bỏ sót.

### 11.4. Đánh giá sau khi sửa

So sánh trước/sau trên workload tương đương:

| Chỉ số | Trước sửa | Sau sửa cần quan sát |
|---|---|---|
| Cache size/weight | Tăng không giới hạn | Bị giới hạn hoặc plateau |
| Queue depth | Tăng kéo dài | Drain hoặc backpressure rõ |
| Listener count | Tăng qua lifecycle | Trở về mức dự kiến |
| Retained heap | Tăng qua snapshot | Ổn định sau warm-up |
| Heap after GC | Xu hướng tăng | Plateau hoặc theo tải |
| GC frequency/pause | Có thể tăng theo retention | Được cải thiện nếu retention là nguyên nhân |
| RSS | Có thể tăng do heap/native | Theo dõi riêng với heap |

Không chỉ nhìn heap used tức thời. GC có thể giữ committed heap để tái sử dụng, nên RSS/committed không nhất thiết giảm ngay cả khi object đã được thu hồi.

## 12. Ví dụ điều tra: listener giữ view model

Một ứng dụng server có notification service sống suốt process. Mỗi client session tạo một `ScreenController` và đăng ký callback.

### Bước 1: Quan sát triệu chứng

Sau khi client disconnect, số active session giảm nhưng heap after GC vẫn tăng. Histogram cho thấy số `ScreenController` và `LargeViewModel` còn cao.

### Bước 2: Dominator Tree

MAT cho thấy `NotificationService` dominate một listener set lớn. Mỗi listener wrapper giữ một lambda, lambda giữ controller, controller giữ view model và buffer.

### Bước 3: Path to GC Roots

```text
GC Root
  -> ApplicationContext
  -> NotificationService.listeners
  -> ListenerWrapper
  -> callback
  -> ScreenController
  -> LargeViewModel
```

Path chứng minh service sống lâu vẫn giữ callback. Cần xác minh callback được đăng ký khi nào và ai phải unregister.

### Bước 4: Kiểm tra lifecycle

Disconnect path chỉ đóng socket; nó không gọi `subscription.close()`. Vì vậy listener vẫn nằm trong service registry.

### Bước 5: Sửa và xác minh

Subscription handle được lưu trong session component và đóng trong `close()`/disconnect cleanup. Test thêm nhánh timeout và exception. Sau nhiều chu kỳ connect/disconnect, listener count trở về baseline và retained heap của controller không tăng liên tục.

Bài học: object lớn cuối path không phải nơi cần sửa. Owner giữ reference là listener registry; lifecycle unregister mới giải quyết nguyên nhân.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| ConcurrentHashMap tự quản lý dung lượng | Nó đảm bảo concurrency, không tự giới hạn size hoặc TTL |
| Entry hết TTL lập tức được GC | Logical expiry, physical removal và reclamation là ba giai đoạn khác nhau |
| Cache hit ratio cao nghĩa cache an toàn | Cần xem size, weight, eviction và retained heap |
| Maximum entry count luôn giới hạn memory | Value có kích thước khác nhau; cân nhắc maximum weight |
| Queue tăng là memory leak chắc chắn | Có thể là backlog do producer/consumer mất cân bằng; vẫn cần bound |
| Gọi clear() bảo đảm mọi value được thu hồi | Object có thể còn reference ở component khác |
| WeakHashMap làm cả key và value yếu | Key yếu, value mạnh; value có thể giữ ngược key |
| SoftReference là cache có TTL | Thời điểm xử lý không dự đoán được và không thay thế capacity policy |
| Weak listener luôn tốt hơn strong listener | Listener có thể biến mất khi còn cần; lifecycle unregister thường rõ ràng hơn |
| Lambda không giữ object bên ngoài | Lambda có thể capture this và các biến được sử dụng |
| Static field chỉ giữ object nhỏ | Static owner có thể giữ cả object graph lớn |
| Static reference luôn leak | Static lifetime phù hợp với dữ liệu process-wide có policy rõ |
| Heap used cao chứng minh leak | Cần xem after-GC trend, retained graph và expected lifetime |
| Retained heap giảm thì RSS phải giảm ngay | Committed pages và native memory có lifecycle riêng |

## 14. Quy trình điều tra tổng hợp

1. **Xác nhận tín hiệu:** heap after GC, RSS, OOM, cache size, queue depth hoặc registry count đang tăng?
2. **Chụp baseline:** JDK, collector, workload, concurrency, memory limit và runtime metrics.
3. **Thu heap dump:** đúng PID, thời điểm và storage được bảo vệ.
4. **Mở MAT:** Histogram, Dominator Tree, incoming references và Paths to GC Roots.
5. **Phân loại owner:** cache, collection, listener registry, static field, ThreadLocal hoặc class loader.
6. **Đọc lifecycle:** add/register/submit tương ứng với remove/unregister/complete/cancel/close chưa?
7. **Kiểm tra bound:** maximum size/weight, TTL, queue capacity, key cardinality và eviction.
8. **Đối chiếu JFR:** allocation hot path, thread activity, lock wait và thời điểm tăng.
9. **So sánh snapshot:** cùng workload và cùng giai đoạn lifecycle.
10. **Sửa ownership:** cleanup đúng scope, bounded storage và explicit invalidation.
11. **Kiểm thử edge cases:** timeout, exception, disconnect, retry, cancellation và shutdown.
12. **Xác minh:** retained heap và registry metrics plateau qua nhiều chu kỳ.
13. **Ghi kết luận:** root path, component owner, lifecycle thiếu, bằng chứng và giới hạn.

## 15. Tự kiểm tra sau bài học

1. Vì sao cache không giới hạn có thể giữ object graph tăng mãi?
2. Phân biệt logical expiration, physical removal và GC reclamation.
3. Vì sao TTL không thay thế maximum size?
4. Maximum entry count khác maximum weight thế nào?
5. Collection nào thường giữ task và payload khi producer nhanh hơn consumer?
6. Vì sao `clear()` không bảo đảm object được thu hồi?
7. Listener registry có thể giữ enclosing object qua lambda capture ra sao?
8. Thiết kế subscription handle bằng AutoCloseable giúp cleanup như thế nào?
9. Khi nào weak listener phù hợp và những rủi ro nào cần xử lý?
10. Vì sao WeakHashMap value có thể giữ ngược weak key?
11. Static field và singleton có thể gây class loader retention thế nào?
12. ThreadLocal trên pool thread có thể giữ request context qua các request ra sao?
13. JFR allocation sampling và MAT Paths to GC Roots trả lời hai câu hỏi nào?
14. Cần so sánh những metrics nào qua nhiều chu kỳ tải để xác minh leak?
15. Vì sao không nên dựa vào `System.gc()` trong unit test để chứng minh cleanup?
16. Làm thế nào phân biệt cache growth hợp lệ với unbounded retention?

## Tài liệu tham khảo

- [Java Collections Framework](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html)
- [WeakHashMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/WeakHashMap.html)
- [Java Reference Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/package-summary.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [MAT Documentation](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Ghi nhớ

Cache, collection, listener registry và static field đều có thể giữ object graph sống lâu hơn dự kiến nếu không có owner và lifecycle cleanup rõ ràng. Cache cần capacity/weight, expiry và invalidation phù hợp; collection và queue cần bound/backpressure; listener cần unregister hoặc subscription handle được đóng; static registry và singleton phải chỉ giữ dữ liệu có lifetime tương ứng. WeakHashMap chỉ weak key và value có thể giữ ngược key; soft/weak reference không thay thế policy cache. Dùng MAT để tìm dominator và Paths to GC Roots, JFR để tìm allocation hot path, rồi đối chiếu cache/queue/listener metrics và nhiều heap dump. Xác minh bằng workload lặp, cleanup cả timeout/exception/disconnect/cancel và kiểm tra retained heap plateau.
