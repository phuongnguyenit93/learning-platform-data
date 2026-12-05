# Tránh giữ tham chiếu qua static field, listener và callback

Một object Java được garbage collector thu hồi khi nó không còn reachable từ các GC root. Vì vậy, việc một object không còn được sử dụng về mặt nghiệp vụ chưa đủ để nó được thu hồi. Chỉ cần một tham chiếu còn tồn tại từ static field, listener registry, callback, executor, ThreadLocal hoặc cache, toàn bộ object graph có thể tiếp tục nằm trên heap.

Các tham chiếu này thường được tạo ra vì mục đích hợp lệ: đăng ký listener, lưu cache, chạy tác vụ nền, giữ callback để xử lý sự kiện hoặc chia sẻ cấu hình. Vấn đề xuất hiện khi vòng đời của tham chiếu dài hơn vòng đời của đối tượng mà nó giữ. Một màn hình đã đóng vẫn bị static registry giữ lại; một service đã dừng vẫn còn listener trong event bus; một callback chạy định kỳ vẫn giữ cả request context; hoặc một thread pool giữ giá trị ThreadLocal từ tác vụ trước.

Đây là nhóm lỗi thường được gọi là memory leak do giữ tham chiếu (object retention leak). Heap có thể tăng dần dù không còn nhiều công việc hữu ích. GC chạy thường xuyên hơn, thời gian pause hoặc CPU dành cho GC tăng, allocation mới khó được đáp ứng và ứng dụng có thể gặp OutOfMemoryError.

Bài học này tập trung vào ba nguồn giữ tham chiếu phổ biến là static field, listener và callback; đồng thời mở rộng sang cache, executor, ThreadLocal và classloader để người học nhận biết và quản lý vòng đời object graph một cách có chủ đích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích reachability và vì sao GC không thu hồi object còn được giữ bởi một tham chiếu sống.
- Nhận diện static field, listener registry và callback có thể giữ object graph ngoài ý muốn.
- Phân biệt object còn reachable hợp lệ với object bị giữ lại sau khi vòng đời nghiệp vụ kết thúc.
- Thiết kế API đăng ký/hủy đăng ký listener có ownership rõ ràng.
- Quản lý callback, task định kỳ, Future, executor và ThreadLocal theo vòng đời component.
- Chọn cache có giới hạn và chính sách eviction phù hợp.
- Dùng heap dump, dominator tree, path to GC roots, class histogram và JFR để tìm nguyên nhân giữ object.
- Kiểm tra việc giải phóng tham chiếu sau khi component đóng hoặc tác vụ hoàn tất.

## 1. Reachability và object graph

GC không thu hồi object chỉ vì biến cục bộ đã ra khỏi scope hoặc vì ứng dụng không còn gọi đến object đó. GC xác định object còn sống dựa trên khả năng đi tới object từ các GC root.

Các GC root thường gồm:

- Tham chiếu từ stack của thread đang hoạt động và các thanh ghi được runtime quản lý.
- Static field của class đang được nạp.
- Tham chiếu nội bộ của JVM và một số cấu trúc runtime.
- Thread đang sống, monitor, JNI handle hoặc các tham chiếu native được runtime quản lý.

Nếu một GC root trỏ đến object A, A trỏ đến B và B trỏ đến C, cả ba object có thể vẫn reachable dù ứng dụng chỉ còn quan tâm đến A hoặc thậm chí không còn quan tâm đến bất kỳ object nào trong chuỗi đó.

Một object graph có thể hình dung như sau:

~~~mermaid
flowchart TD
    A[GC root: static registry] --> B[ListenerRegistry]
    B --> C[Listener]
    C --> D[Service instance]
    D --> E[Request context]
    E --> F[Large payload]
~~~

Nếu listener không được gỡ khỏi registry, Service instance, Request context và payload có thể cùng tồn tại. GC không thể suy đoán rằng listener đã hết ý nghĩa nghiệp vụ; nó chỉ thấy một đường tham chiếu hợp lệ từ root.

Một chu trình tham chiếu đơn thuần không gây memory leak nếu toàn bộ chu trình không reachable từ GC root. Ví dụ A tham chiếu B và B tham chiếu A nhưng không object nào được root giữ, GC vẫn có thể thu hồi cả hai. Vấn đề cốt lõi là đường đi từ root, không phải việc object có tham chiếu vòng hay không.

### Reachable không đồng nghĩa đang được sử dụng

Cần phân biệt:

- **Đang được sử dụng:** nghiệp vụ hiện tại cần object.
- **Được giữ có chủ đích:** object được cache hoặc chia sẻ để tái sử dụng trong giới hạn đã định.
- **Bị giữ ngoài ý muốn:** object vẫn reachable sau khi nghiệp vụ kết thúc và không còn cần thiết.

GC chỉ quan sát reachability. Nó không biết object còn hữu ích hay không. Vì vậy, việc quản lý vòng đời tham chiếu là trách nhiệm của thiết kế ứng dụng.

## 2. Static field có thể giữ object suốt vòng đời classloader

Static field thuộc về class đã được nạp. Khi classloader còn sống và class còn được runtime sử dụng, static field có thể giữ object trong thời gian rất dài, thường gần với vòng đời ứng dụng.

Ví dụ:

~~~java
public final class GlobalRegistry {
    private static final List<Session> SESSIONS =
        new ArrayList<>();

    public static void add(Session session) {
        SESSIONS.add(session);
    }
}
~~~

Mỗi Session được thêm vào list sẽ tiếp tục reachable từ static field. Nếu session đã kết thúc nhưng không được remove, object vẫn có thể nằm trên heap. Session có thể giữ user profile, buffer, request metadata hoặc nhiều object khác.

Static field không phải lúc nào cũng sai. Một registry toàn ứng dụng có thể cần giữ các service singleton hoặc cấu hình dùng chung. Điều quan trọng là xác định:

- Object được lưu có vòng đời dài như classloader hay không?
- Có giới hạn số lượng object không?
- Khi một object hết vòng đời, ai xóa nó khỏi registry?
- Có API unregister hoặc clear khi shutdown không?
- Registry có thể vô tình giữ object thuộc một module, plugin hoặc classloader ngắn hạn không?

### 2.1. Static collection và cache không giới hạn

Một static Map thường được dùng làm cache:

~~~java
public final class UserCache {
    private static final Map<String, UserProfile> CACHE =
        new ConcurrentHashMap<>();

    public static UserProfile get(String id) {
        return CACHE.get(id);
    }

    public static void put(String id, UserProfile profile) {
        CACHE.put(id, profile);
    }
}
~~~

Nếu key không bao giờ bị xóa và số lượng user tăng liên tục, cache tăng theo thời gian. Đây có thể là retention leak do cache thiếu giới hạn, ngay cả khi mọi tham chiếu đều được tạo có chủ đích.

Cách quản lý phù hợp gồm:

- Đặt maximum size hoặc maximum weight.
- Đặt TTL hoặc expire-after-access khi phù hợp với nghiệp vụ.
- Xóa entry khi entity bị xóa hoặc dữ liệu hết hiệu lực.
- Dùng thư viện cache có eviction, statistics và concurrency control rõ ràng.
- Theo dõi số entry, tổng weight, eviction count và hit/miss.
- Tránh giữ object lớn nếu chỉ cần một phần dữ liệu hoặc một định danh nhỏ.

Không nên dùng TTL như giải pháp duy nhất nếu dữ liệu có thể được giữ mãi do lỗi logic hoặc cache có khả năng gia hạn liên tục. Cần chọn cả giới hạn dung lượng và chính sách hết hạn theo yêu cầu.

### 2.2. Static field giữ classloader khác

Một tình huống khó phát hiện xảy ra trong ứng dụng có plugin, application server hoặc hot redeploy. Classloader của ứng dụng cũ đáng lẽ có thể được thu hồi sau khi undeploy, nhưng một static registry thuộc classloader cha hoặc thư viện dùng chung vẫn giữ object của classloader cũ.

Đường tham chiếu có thể là:

~~~text
Parent classloader
  -> static registry của thư viện dùng chung
      -> listener đăng ký từ ứng dụng
          -> class instance thuộc child classloader cũ
              -> toàn bộ class metadata và object liên quan
~~~

Nếu một object thuộc child classloader vẫn reachable từ root của classloader cha, child classloader có thể không được thu hồi. Metaspace của các lần redeploy có thể tăng dần cùng heap object liên quan.

Khi undeploy hoặc dừng plugin, cần unregister listener, xóa entry registry, dừng thread/task và gỡ các tham chiếu tĩnh được tạo trong vòng đời plugin.

## 3. Listener registry và trách nhiệm unregister

Listener là object được đăng ký để nhận sự kiện từ một publisher, event bus hoặc component khác. Registry thường giữ listener trong list, set hoặc map để có thể gọi lại khi sự kiện xảy ra.

Ví dụ:

~~~java
public final class EventBus {
    private final List<EventListener> listeners =
        new CopyOnWriteArrayList<>();

    public void register(EventListener listener) {
        listeners.add(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
~~~

Khi register, EventBus giữ tham chiếu đến listener. Nếu listener là một object ngắn hạn như request handler, controller hoặc màn hình UI, nó có thể giữ toàn bộ object graph của component đó.

Nếu component kết thúc nhưng không unregister, listener vẫn được gọi hoặc vẫn bị giữ trong registry. Đây là một trong những nguyên nhân phổ biến gây retention leak trong hệ thống event-driven.

### 3.1. Đăng ký và hủy đăng ký phải thành một cặp

Một quy tắc thực hành đơn giản:

- Khi component bắt đầu, đăng ký listener.
- Khi component dừng, hủy đăng ký listener.
- Thành phần tạo registration phải biết ai sở hữu registration.
- Hủy đăng ký phải an toàn khi gọi nhiều lần nếu API công bố close idempotent.
- Không dựa vào GC để tự động suy đoán khi nào listener hết vòng đời.

Có thể trả về một handle đại diện cho registration:

~~~java
public interface Registration extends AutoCloseable {
    @Override
    void close();
}

public final class EventBus {
    private static final class Entry {
        final EventListener listener;

        Entry(EventListener listener) {
            this.listener = listener;
        }
    }

    private final CopyOnWriteArrayList<Entry> listeners =
        new CopyOnWriteArrayList<>();

    public Registration register(EventListener listener) {
        Entry entry = new Entry(listener);
        listeners.add(entry);

        AtomicBoolean closed = new AtomicBoolean();

        return () -> {
            if (closed.compareAndSet(false, true)) {
                listeners.remove(entry);
            }
        };
    }

    public void publish(Event event) {
        for (Entry entry : listeners) {
            entry.listener.onEvent(event);
        }
    }
}
~~~

Consumer quản lý registration theo scope:

~~~java
public final class OrderService implements AutoCloseable {
    private final Registration registration;

    public OrderService(EventBus eventBus) {
        this.registration = eventBus.register(this::onEvent);
    }

    private void onEvent(Event event) {
        // Xử lý sự kiện.
    }

    @Override
    public void close() {
        registration.close();
    }
}
~~~

Ở ví dụ này, OrderService sở hữu registration handle và đóng nó khi service dừng. EventBus vẫn sống lâu hơn nhưng không còn giữ listener sau khi registration được gỡ.

### 3.2. Hủy đăng ký không luôn có nghĩa callback đang chạy đã kết thúc

Với registry dùng CopyOnWriteArrayList, một publisher có thể đang duyệt snapshot tại thời điểm unregister được gọi. Vì vậy callback đã được lấy ra trước đó vẫn có thể chạy sau khi registration bị đóng.

Hợp đồng API cần xác định:

- close chỉ ngăn lần dispatch tiếp theo hay chờ callback hiện tại kết thúc?
- Callback đang chạy có thể tiếp tục truy cập component sau khi component close không?
- Nếu cần đợi callback kết thúc, có cơ chế in-flight counter, barrier hoặc executor drain không?
- close có timeout để tránh chờ vô hạn không?

Nếu callback có thể chạy đồng thời với shutdown, component cần phối hợp trạng thái để callback không truy cập tài nguyên đã đóng. Unregister và shutdown của component nên là một quy trình có thứ tự rõ ràng.

### 3.3. Đăng ký nhiều listener

Nếu một component đăng ký nhiều listener, có thể gom các registration vào một resource scope:

~~~java
public final class ScreenController implements AutoCloseable {
    private final List<Registration> registrations =
        new ArrayList<>();
    private boolean started;
    private boolean closed;

    public synchronized void start(EventBus bus, MetricsBus metricsBus) {
        if (closed) {
            throw new IllegalStateException("Controller is closed");
        }
        if (started) {
            return;
        }
        Registration eventRegistration = bus.register(this::onEvent);
        try {
            Registration metricsRegistration =
                metricsBus.register(this::onMetric);
            registrations.add(eventRegistration);
            registrations.add(metricsRegistration);
            started = true;
        } catch (RuntimeException failure) {
            eventRegistration.close();
            throw failure;
        }
    }

    private void onEvent(Event event) {
        // Xử lý event.
    }

    private void onMetric(Metric metric) {
        // Xử lý metric.
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        closed = true;
        for (int i = registrations.size() - 1; i >= 0; i--) {
            registrations.get(i).close();
        }
        registrations.clear();
    }
}
~~~

start và close cùng đồng bộ trên instance để bảo vệ list và trạng thái đăng ký. Tuy vậy, callback do EventBus gọi vẫn có thể chạy trên thread khác; nếu callback truy cập tài nguyên của controller, cần thêm cơ chế theo dõi callback đang chạy và phối hợp shutdown theo hợp đồng của EventBus.

## 4. Callback và lambda có thể giữ tham chiếu ẩn

Callback là một hàm hoặc object được truyền cho thành phần khác để gọi sau này. Lambda và anonymous inner class rất tiện, nhưng chúng có thể capture biến từ scope bên ngoài.

Ví dụ:

~~~java
public final class ReportController {
    private final LargeReportContext context;

    public ReportController(LargeReportContext context) {
        this.context = context;
    }

    public void schedule(ScheduledExecutorService scheduler) {
        scheduler.scheduleAtFixedRate(
            () -> refresh(context),
            0,
            1,
            TimeUnit.MINUTES
        );
    }
}
~~~

Lambda sử dụng context của ReportController. ScheduledExecutorService giữ task để thực thi định kỳ. Task giữ lambda; lambda giữ context hoặc this; context có thể giữ nhiều object lớn. Nếu task không được cancel khi controller dừng, toàn bộ graph có thể tồn tại cùng scheduler.

Một callback không nhất thiết giữ mọi biến trong lexical scope; compiler chỉ capture những giá trị cần thiết. Tuy nhiên, nếu callback gọi instance method hoặc truy cập field, nó thường giữ tham chiếu đến this.

### 4.1. Capture this trong listener/callback

Ví dụ:

~~~java
publisher.subscribe(event -> this.handle(event));
~~~

Lambda cần this để gọi handle, nên publisher giữ subscriber có thể giữ cả instance. Nếu instance là một request-scoped component hoặc object có vòng đời ngắn, cần hủy subscription khi scope kết thúc.

Một cách giảm retention là chỉ capture dữ liệu nhỏ, bất biến và thực sự cần thiết thay vì capture cả component lớn. Nhưng không nên chỉ thay this bằng một biến khác nếu biến đó vẫn giữ cùng object graph.

### 4.2. Anonymous inner class và tham chiếu đến outer object

Một non-static inner class thường giữ tham chiếu ngầm đến instance bao ngoài. Ví dụ:

~~~java
public final class Dashboard {
    private final LargeModel model;

    Runnable createTask() {
        return new Runnable() {
            @Override
            public void run() {
                render(model);
            }
        };
    }
}
~~~

Task giữ instance của inner class; inner class giữ Dashboard; Dashboard giữ LargeModel. Nếu task được lưu trong scheduler hoặc queue dài hạn, model vẫn sống.

Nếu không cần truy cập instance bao ngoài, có thể dùng static nested class hoặc top-level class và truyền đúng dữ liệu cần thiết qua constructor. Cách này làm rõ object graph và tránh tham chiếu ngầm đến outer instance.

### 4.3. CompletableFuture và callback chain

Một CompletableFuture chưa hoàn tất có thể giữ các dependent stage, callback và dữ liệu mà chúng capture. Nếu một future không bao giờ hoàn thành, bị bỏ quên hoặc bị giữ trong registry, callback chain có thể tiếp tục giữ request context hoặc object lớn.

Các điểm cần kiểm tra:

- Future có thể không hoàn thành khi dependency bị treo không?
- Có timeout hoặc cancellation không?
- Kết quả và callback có được lưu trong collection dài hạn không?
- Callback có capture request, session hoặc buffer lớn không?
- Khi request kết thúc, chain có thể được hủy hoặc detach không?
- Callback chạy trên executor nào và executor có được shutdown đúng vòng đời không?

Timeout giúp giới hạn thời gian chờ, nhưng không tự động bảo đảm mọi tham chiếu trong mọi implementation đều được giải phóng ngay. Cần kiểm tra hành vi của API, completion stage và executor đang sử dụng.

## 5. Scheduled task và executor là nguồn giữ callback dài hạn

Scheduler thường giữ các task đang chờ hoặc task định kỳ. Một task có thể giữ callback, và callback có thể giữ object graph lớn.

Ví dụ:

~~~java
public final class CacheRefresher implements AutoCloseable {
    private final ScheduledExecutorService scheduler;
    private final ScheduledFuture<?> future;

    public CacheRefresher(
            ScheduledExecutorService scheduler,
            Cache cache) {
        this.scheduler = scheduler;
        this.future = scheduler.scheduleAtFixedRate(
            cache::refresh,
            0,
            30,
            TimeUnit.SECONDS
        );
    }

    @Override
    public void close() {
        future.cancel(false);
    }
}
~~~

CacheRefresher hủy task khi đóng. Tuy nhiên, nếu scheduler được chia sẻ và sống lâu, cách scheduler giữ task đã cancel trong queue phụ thuộc implementation và cấu hình.

Với ScheduledThreadPoolExecutor, có thể bật remove-on-cancel policy để task đã hủy được gỡ khỏi queue:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
~~~

Nếu component sở hữu scheduler, component cần shutdown scheduler khi dừng. Nếu component chỉ mượn scheduler dùng chung, nó chỉ hủy task do mình đăng ký, không shutdown executor của owner.

Không nên tạo executor hoặc scheduler mới cho mỗi request rồi quên shutdown. Thread pool có thread sống lâu và queue task có thể giữ object graph lâu hơn request.

## 6. ThreadLocal và thread pool

ThreadLocal giữ giá trị riêng theo từng thread. Trong thread pool, worker thread thường sống lâu và được tái sử dụng cho nhiều request. Nếu một task đặt object vào ThreadLocal mà không remove, giá trị có thể còn tồn tại sau khi task hoàn tất.

Ví dụ:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    process(request);
}
~~~

Nếu không gọi remove, thread pool worker có thể giữ RequestContext của request trước. RequestContext có thể giữ user data, buffer, security context hoặc object lớn. Khi nhiều worker thực hiện nhiều request, các giá trị cũ có thể làm heap tăng và gây rò rỉ dữ liệu ngữ cảnh giữa các request nếu logic sử dụng lại không đúng.

Dùng try/finally:

~~~java
void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

Đây là quy tắc quan trọng khi dùng ThreadLocal trong thread pool. Không nên chỉ gọi set giá trị mới ở request tiếp theo vì thread có thể không nhận request mới hoặc giá trị cũ vẫn giữ object graph đến khi bị thay thế.

ThreadLocalMap dùng weak reference cho key ThreadLocal trong một số implementation, nhưng value vẫn có thể giữ object. Key bị GC không bảo đảm value được dọn ngay nếu entry stale chưa được expunge. Vì vậy, remove trong finally vẫn là cách quản lý vòng đời rõ ràng nhất.

Với framework có request context hoặc security context, ưu tiên API scope-aware của framework và bảo đảm cleanup ở điểm kết thúc request.

## 7. WeakReference và PhantomReference có giải quyết được không?

WeakReference cho phép GC thu hồi referent khi chỉ còn weak reference và không còn strong reference khác. Nó có thể hữu ích cho một số cấu trúc metadata hoặc cache không được phép giữ object sống.

Tuy nhiên, weak reference không phải giải pháp mặc định cho listener hoặc cache:

- Listener bị GC ngoài ý muốn có thể khiến subscriber ngừng nhận sự kiện mà không có thông báo rõ ràng.
- WeakHashMap có value giữ ngược key có thể tạo đường strong reference khiến key vẫn reachable.
- Weak reference không thay thế unregister, close hoặc lifecycle management.
- Việc GC xảy ra khi nào không xác định, do đó không thể dùng nó để giải phóng tài nguyên cần thời điểm chính xác.
- WeakReference không bảo đảm object được thu hồi ngay khi ứng dụng không còn sử dụng.

WeakHashMap phù hợp với một số mapping phụ trợ khi key không bị value hoặc nơi khác giữ mạnh. Cần hiểu object graph trước khi chọn.

PhantomReference và Cleaner phù hợp với một số cơ chế theo dõi hoặc cleanup dự phòng khi object không còn reachable, nhưng không nên dùng làm cơ chế chính để quản lý listener, callback hoặc tài nguyên có thể đóng tường minh. Tài nguyên cần giải phóng đúng thời điểm nên có close/unregister/cancel rõ ràng.

## 8. Thiết kế lifecycle cho listener và callback

Một component có thể có vòng đời:

1. NEW: chưa đăng ký listener hoặc tạo task.
2. ACTIVE: đã đăng ký và nhận sự kiện.
3. STOPPING: ngừng nhận đăng ký mới, hủy task và bắt đầu unregister.
4. CLOSED: registration đã được gỡ, callback/task đã được xử lý theo hợp đồng.
5. FAILED: cleanup có lỗi cần ghi nhận.

Sơ đồ tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> ACTIVE: start và register
    ACTIVE --> STOPPING: close
    STOPPING --> CLOSED: unregister/cancel hoàn tất
    STOPPING --> FAILED: cleanup thất bại
    CLOSED --> [*]
    FAILED --> [*]
~~~

Khi thiết kế lifecycle:

- Chỉ đăng ký listener một lần hoặc bảo đảm đăng ký lặp không tạo duplicate.
- Lưu registration handle để có thể unregister đúng listener.
- Khi close, chặn callback mới theo hợp đồng.
- Hủy scheduled task và future khi không còn cần.
- Chờ callback đang chạy nếu chúng có thể truy cập tài nguyên đang đóng.
- Xóa tham chiếu đến callback, listener hoặc context sau khi unregister nếu component còn sống.
- Không đóng executor dùng chung nếu component chỉ mượn executor.
- Bảo đảm close có thể gọi lặp lại an toàn hoặc báo lỗi theo hợp đồng rõ ràng.

### Quản lý registration bằng AutoCloseable

Có thể biểu diễn registration như một tài nguyên:

~~~java
try (Registration registration = eventBus.register(listener)) {
    performWork();
}
~~~

Khi thoát scope, registration được đóng và listener được gỡ. Nếu listener cần sống lâu hơn scope hiện tại, scope sở hữu registration phải được chọn tương ứng.

Mô hình này giúp code review dễ dàng hơn: nơi acquire registration và nơi release nằm gần nhau, giống cách quản lý file, socket hoặc connection.

## 9. Chẩn đoán object retention bằng heap dump

Khi nghi ngờ memory leak do static field, listener hoặc callback, heap dump là một nguồn bằng chứng quan trọng. Cần tìm object nào đang chiếm heap và đường tham chiếu nào giữ chúng sống.

Một quy trình cơ bản:

1. Ghi nhận heap used, live set sau GC, allocation rate và thời điểm tăng.
2. Chụp heap dump khi ứng dụng ở trạng thái đại diện cho vấn đề.
3. Xem class histogram để tìm loại object có số lượng hoặc retained size lớn.
4. Dùng dominator tree để tìm object giữ phần lớn object graph.
5. Xem path to GC roots để tìm strong reference chain.
6. Xác định root là static field, thread, ThreadLocal, listener registry, queue, executor hay cache.
7. Đối chiếu object với vòng đời nghiệp vụ: request đã kết thúc chưa, component đã close chưa, listener đã unregister chưa?
8. Sửa điểm giữ tham chiếu và lặp lại cùng kịch bản để xác nhận retained set giảm.

### Shallow size và retained size

- **Shallow size:** dung lượng của chính object, không tính object mà nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được thu hồi nếu object đó và phần object graph chỉ phụ thuộc vào nó được thu hồi.
- **Dominator:** object thống trị một object khác nếu mọi đường từ GC root đến object kia đều đi qua object đó.

Một listener có shallow size nhỏ nhưng retained size lớn vì nó giữ service, context và payload. Vì vậy, không nên chỉ sắp xếp heap dump theo shallow size.

### Path to GC roots

Ví dụ đường tham chiếu:

~~~text
GC Root
  -> static EventBus.INSTANCE
      -> listeners
          -> OrderListener
              -> OrderService
                  -> RequestContext
                      -> byte[] payload
~~~

Đường đi này cho biết listener registry đang giữ OrderListener và toàn bộ graph bên dưới. Nếu OrderService đã dừng, cần tìm nơi unregister listener hoặc thay đổi ownership.

Các công cụ thường dùng:

- Eclipse Memory Analyzer (MAT): dominator tree, retained set, leak suspects và path to GC roots.
- Java Mission Control: phân tích JFR, allocation và sự kiện runtime.
- jcmd GC.class_histogram: histogram class tại thời điểm lấy mẫu.
- jcmd GC.heap_dump: tạo heap dump khi cần phân tích sâu.

Heap dump có thể chứa dữ liệu nhạy cảm của ứng dụng. Lưu trữ, chia sẻ và xử lý file dump theo quy định bảo mật của môi trường.

## 10. Dùng JFR và allocation profiling

Java Flight Recorder giúp quan sát allocation theo thời gian và các hoạt động runtime. Nó có thể giúp xác định:

- Class nào được allocate nhiều.
- Allocation rate tăng tại thời điểm nào.
- Stack trace tạo object.
- Thread nào tạo object.
- Tác vụ hoặc callback nào tạo object tồn tại lâu hơn dự kiến.

Allocation rate cao không tự động có nghĩa memory leak. Một workload có thể tạo nhiều object tạm thời nhưng GC thu hồi nhanh. Cần phân biệt allocation churn với retained/live object tăng.

JFR không thay thế heap dump khi cần xác định object nào đang giữ tham chiếu. Kết hợp hai loại bằng chứng:

- JFR cho biết object được tạo ở đâu và allocation tăng khi nào.
- Heap dump cho biết object nào còn sống và đường tham chiếu nào giữ chúng.
- Metrics heap sau GC cho biết xu hướng live set theo thời gian.

Một chuỗi quan sát hữu ích là ghi JFR trong lúc tái hiện, chụp heap dump sau khi tải giảm và so sánh retained object sau khi component đã close.

## 11. Các tình huống retention thường gặp

| Nguồn giữ tham chiếu | Đối tượng bị giữ | Nguyên nhân | Biện pháp |
|---|---|---|---|
| Static list/map | Session, request context, service | Không remove entry hoặc cache không giới hạn | Unregister, eviction, giới hạn kích thước |
| Event bus | Listener, controller, plugin | Không hủy đăng ký khi component dừng | Registration handle và close |
| Callback/lambda | this, model, request context | Task sống lâu hơn object capture | Cancel/detach callback, capture dữ liệu tối thiểu |
| Scheduled executor | Runnable, cache, service | Task định kỳ không bị cancel | Cancel Future, remove-on-cancel, shutdown đúng owner |
| CompletableFuture | Callback chain, context | Future không hoàn tất hoặc bị giữ lâu | Deadline, timeout, cancellation, bỏ tham chiếu |
| ThreadLocal | RequestContext, security data | Không remove trên worker thread | try/finally và remove |
| Classloader parent registry | Class/object của child loader | Không unregister khi redeploy | Gỡ listener, dừng thread/task, xóa registry |
| Cache không giới hạn | Entity, response, byte array | Không có max size/TTL/eviction | Bounded cache, weight limit, invalidation |
| Observer/subscription | Subscriber và object graph | Subscription không close | AutoCloseable subscription |
| UI callback/timer | View, controller, model | Timer còn chạy sau khi view đóng | Hủy timer và unregister callback |

## 12. Ví dụ tổng hợp: service đăng ký listener và chạy task định kỳ

Giả sử một service theo dõi sự kiện đơn hàng và định kỳ làm mới cache. Event bus và scheduler được chia sẻ ở cấp ứng dụng; service có vòng đời ngắn hơn chúng.

Một thiết kế cần:

1. Khi start, đăng ký listener và lưu Registration handle.
2. Tạo scheduled task và lưu ScheduledFuture.
3. Khi close, chuyển trạng thái STOPPING để callback mới không bắt đầu xử lý nghiệp vụ.
4. Hủy scheduled task.
5. Unregister listener.
6. Nếu callback đang chạy, chờ nó hoàn tất hoặc yêu cầu cancellation theo hợp đồng.
7. Xóa tham chiếu đến Registration, Future và context không còn cần.
8. Không shutdown event bus hoặc scheduler vì service chỉ mượn chúng.

~~~java
public final class OrderMonitor implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private final EventBus eventBus;
    private final ScheduledExecutorService scheduler;
    private Registration registration;
    private ScheduledFuture<?> refreshTask;

    public OrderMonitor(
            EventBus eventBus,
            ScheduledExecutorService scheduler) {
        this.eventBus = eventBus;
        this.scheduler = scheduler;
    }

    public synchronized void start() {
        if (closed.get()) {
            throw new IllegalStateException("Monitor is closed");
        }
        if (registration != null) {
            return;
        }

        registration = eventBus.register(this::onEvent);
        try {
            refreshTask = scheduler.scheduleAtFixedRate(
                this::refresh,
                0,
                1,
                TimeUnit.MINUTES
            );
        } catch (RejectedExecutionException failure) {
            registration.close();
            registration = null;
            throw failure;
        }
    }

    private void onEvent(Event event) {
        if (closed.get()) {
            return;
        }
        process(event);
    }

    private void refresh() {
        if (closed.get()) {
            return;
        }
        refreshCache();
    }

    @Override
    public synchronized void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        if (refreshTask != null) {
            refreshTask.cancel(false);
            refreshTask = null;
        }
        if (registration != null) {
            registration.close();
            registration = null;
        }
    }
}
~~~

Đây là ví dụ minh họa lifecycle cơ bản. Trong hệ thống thực tế, cần xử lý trường hợp start thất bại giữa lúc đăng ký listener và tạo scheduled task: nếu schedule bị từ chối, registration đã tạo phải được đóng. Cần xác định callback đang chạy có được phép hoàn tất sau close không; nếu close phải chờ callback, bổ sung cơ chế theo dõi in-flight và timeout. Các phương thức start/close cũng cần được thiết kế phù hợp với khả năng gọi đồng thời.

Ví dụ cho thấy listener và scheduled task là các tài nguyên logic có ownership. Chúng không phải file descriptor hay native memory, nhưng vẫn có vòng đời acquire/use/release và có thể giữ object graph lớn.

## 13. Kiểm thử để phát hiện retention leak

Kiểm thử retention cần kiểm tra sau khi vòng đời kết thúc, không chỉ kiểm tra chức năng callback hoạt động.

Một số tình huống nên có:

- Đăng ký listener, phát sự kiện, close registration và xác nhận listener không còn trong registry.
- Tạo component có callback capture object lớn, hủy task và xác nhận callback không còn được giữ bởi scheduler.
- Chạy request qua thread pool có ThreadLocal, sau khi hoàn tất xác nhận remove đã được gọi.
- Tạo cache với nhiều key và xác nhận kích thước không vượt giới hạn.
- Tạo và dừng plugin/service nhiều lần, kiểm tra số classloader và retained object không tăng vô hạn.
- Gọi close lặp lại và xác nhận không tạo lỗi hoặc unregister sai.
- Gọi close trong lúc callback đang chạy và xác nhận hành vi đúng theo hợp đồng.
- Mô phỏng start thất bại sau khi đã đăng ký một số listener/task và xác nhận rollback đầy đủ.

Không nên viết unit test phụ thuộc vào việc GC chắc chắn chạy ngay. System.gc() chỉ là gợi ý và JVM không bảo đảm object sẽ được thu hồi tại thời điểm cụ thể. WeakReference có thể dùng trong kiểm thử hỗ trợ, nhưng kết quả cần chờ có giới hạn và vẫn có thể phụ thuộc runtime. Đối với retention phức tạp, heap dump và path to GC roots thường cung cấp bằng chứng đáng tin cậy hơn.

## 14. Checklist rà soát

- [ ] Static collection/cache có giới hạn kích thước, TTL hoặc eviction phù hợp.
- [ ] Mọi listener/subscription có registration handle và đường unregister rõ ràng.
- [ ] Component close không để event bus hoặc registry giữ listener đã hết vòng đời.
- [ ] Callback không capture object graph lớn hơn mức cần thiết.
- [ ] Scheduled task và Future được cancel khi component dừng.
- [ ] Executor được shutdown bởi đúng owner; borrower chỉ hủy task của mình.
- [ ] ThreadLocal được remove trong finally sau mỗi tác vụ trên thread pool.
- [ ] Plugin/redeploy có bước gỡ static registry và dừng thread/task.
- [ ] Không dùng WeakReference để thay thế lifecycle cleanup cần tính xác định.
- [ ] Heap dump được phân tích bằng retained size, dominator tree và path to GC roots.
- [ ] Allocation rate được phân biệt với live set/retained object.
- [ ] Có kiểm thử sau close, unregister, cancellation và shutdown.
- [ ] Metrics theo dõi heap sau GC, số listener, số task, cache size và thread count.

## Kết luận

Static field, listener registry và callback có thể giữ object graph lâu hơn vòng đời nghiệp vụ. GC chỉ thu hồi object không còn reachable từ GC root; nó không tự biết listener đã hết tác dụng, callback không còn cần hoặc cache đã vượt giới hạn.

Thiết kế tốt cần gắn mọi đăng ký và callback với một lifecycle cụ thể: register đi cùng unregister, schedule đi cùng cancel, ThreadLocal set đi cùng remove, cache đi cùng giới hạn và eviction. Khi heap tăng bất thường, hãy dùng heap dump, dominator tree và path to GC roots để tìm tham chiếu giữ object; kết hợp JFR và allocation profiling để hiểu nơi object được tạo. Quản lý tham chiếu có chủ đích giúp live set ổn định, giảm áp lực GC và tránh rò rỉ bộ nhớ khó phát hiện.

