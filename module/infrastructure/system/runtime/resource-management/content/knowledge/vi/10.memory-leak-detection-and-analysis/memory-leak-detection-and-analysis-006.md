# Phân tích ThreadLocal, listener và callback không được tháo bỏ

## Mục tiêu

Một object chỉ được garbage collector thu hồi khi nó không còn reachable từ bất kỳ GC root nào. Vì vậy, một request đã kết thúc hoặc một component đã ngừng hoạt động vẫn có thể chiếm heap nếu một thread, event source, executor, scheduler hoặc callback còn giữ tham chiếu tới nó.

Ba nguồn giữ tham chiếu thường gặp trong ứng dụng Java là:

- **ThreadLocal** giữ dữ liệu theo thread, đặc biệt đáng chú ý khi thread được tái sử dụng trong thread pool.
- **Listener** được đăng ký với event source nhưng không được gỡ khi component kết thúc.
- **Callback** hoặc closure được giữ trong future, queue, scheduler hay một đối tượng sống lâu hơn công việc mà nó phục vụ.

Trong module quản lý tài nguyên runtime, việc quản lý heap không chỉ là giảm số object được tạo. Cần kiểm soát cả nơi giữ tham chiếu và thời điểm kết thúc vòng đời của chúng. Sau bài học, người học có thể:

- Lần theo đường tham chiếu từ thread, listener registry và callback queue tới object bị giữ.
- Giải thích vì sao ThreadLocal có thể giữ value dù key đã bị garbage collector thu hồi.
- Thiết kế cặp đăng ký/hủy đăng ký listener theo lifecycle của component.
- Nhận diện closure giữ outer object, request context hoặc buffer ngoài thời gian cần thiết.
- Phân tích heap dump bằng Histogram, Dominator Tree và Paths to GC Roots.
- Sửa nguyên nhân và kiểm chứng object được giải phóng sau khi request, session hoặc component kết thúc.

## 1. Memory leak là vấn đề về reachability và lifetime

Trong Java, garbage collector không biết object còn có ý nghĩa nghiệp vụ hay không. Nó chỉ xác định object có còn reachable từ GC roots theo quy tắc của JVM hay không. Nếu một object không còn cần thiết nhưng vẫn có đường tham chiếu từ root, GC phải xem nó là object còn sống.

Ví dụ, một request tạo RequestContext chứa thông tin người dùng, dữ liệu parse và một buffer. Request hoàn tất, nhưng một listener hoặc task nền vẫn giữ context. Dù request không còn hoạt động, toàn bộ object graph phía sau context vẫn có thể ở lại heap.

~~~text
GC Root
  |
  v
Long-lived component
  |
  v
Registry / Thread / Queue
  |
  v
RequestContext
  |
  +----> UserData
  +----> ParsedPayload
  +----> byte[]
~~~

Một object được giữ lâu không tự động là leak. Cache, session hoặc subscription có thể cần sống lâu theo thiết kế. Cần xác định:

- Object còn được nghiệp vụ sử dụng hay đã hết hạn?
- Thành phần nào đang giữ tham chiếu?
- Thành phần đó có trách nhiệm gỡ tham chiếu khi lifecycle kết thúc không?
- Số object hoặc retained heap có ổn định khi tải ổn định không?

Leak thường biểu hiện qua xu hướng object không cần thiết tiếp tục tích lũy hoặc không được giải phóng sau khi công việc kết thúc. Một snapshot duy nhất có thể chỉ cho thấy object đang sống hợp lệ tại thời điểm chụp.

## 2. ThreadLocal giữ dữ liệu như thế nào?

ThreadLocal<T> cho phép mỗi thread có một giá trị riêng gắn với cùng một đối tượng ThreadLocal. Thay vì truyền dữ liệu qua tham số của mọi lời gọi, code có thể gọi get() hoặc set() để truy cập giá trị thuộc thread hiện tại.

Ví dụ:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<String>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    processRequest();
}
~~~

Trong ví dụ, REQUEST_ID là một key dùng chung; mỗi thread có value riêng trong ThreadLocalMap nội bộ của thread đó. Cơ chế này có thể hữu ích cho context theo thread, nhưng cần đặc biệt cẩn trọng khi thread được tái sử dụng.

### ThreadLocalMap nằm trên thread

Mỗi thread có thể giữ một ThreadLocalMap. Map chứa các entry liên kết key ThreadLocal với value tương ứng. Về khái quát:

~~~text
Thread
  |
  v
ThreadLocalMap
  |
  +----> Entry
           |
           +----> weak reference tới ThreadLocal key
           |
           +----> strong reference tới value
~~~

Trong triển khai OpenJDK/HotSpot thông dụng, key của entry là weak reference tới đối tượng ThreadLocal, còn value được giữ bằng strong reference. Điều này có một hệ quả quan trọng: nếu đối tượng ThreadLocal key không còn strong reference ở nơi khác, key có thể bị GC thu hồi, nhưng value không nhất thiết được giải phóng ngay.

Entry có key đã bị thu hồi trở thành stale entry. ThreadLocalMap thường dọn stale entry trong một số thao tác map tiếp theo; không có cam kết rằng mọi stale entry sẽ được dọn ngay khi key bị GC. Nếu thread là worker sống lâu và map không được truy cập theo cách kích hoạt cleanup, value có thể tiếp tục bị giữ.

### Vì sao thread pool làm vấn đề nghiêm trọng hơn?

Thread trong pool thường sống lâu hơn request. Một worker có thể xử lý request A, sau đó request B, C và nhiều request khác. Nếu request A đặt dữ liệu vào ThreadLocal nhưng không xóa, value có thể còn tồn tại khi worker bắt đầu xử lý request B.

~~~text
Worker thread (sống lâu)
  |
  +-- Request A: set(context A)
  |       |
  |       +-- Request kết thúc nhưng không remove()
  |
  +-- Request B: dùng lại cùng worker
  |       |
  |       +-- Có thể nhìn thấy context A nếu không ghi đè
  |
  +-- Request C ...
~~~

Hậu quả không chỉ là tăng heap. Dữ liệu request trước có thể rò sang request sau, gây sai context, lẫn tenant hoặc lộ thông tin giữa các request. Đây là lỗi correctness và isolation, bên cạnh nguy cơ memory leak.

### ThreadLocal key bị mất không giải phóng value ngay

Một lỗi phổ biến là tạo ThreadLocal bên trong phương thức:

~~~java
public void handleRequest() {
    ThreadLocal<byte[]> local = new ThreadLocal<byte[]>();
    local.set(new byte[10 * 1024 * 1024]);
    process();
}
~~~

Sau khi phương thức kết thúc, biến local không còn strong reference. Key ThreadLocal có thể bị GC thu hồi, nhưng value byte array vẫn được giữ trong entry của ThreadLocalMap cho tới khi stale entry được dọn. Nếu worker thread sống lâu, bộ nhớ có thể bị giữ lâu hơn dự kiến.

Việc dùng static final ThreadLocal giúp key ổn định và tránh tạo key mới liên tục, nhưng không tự giải quyết lifetime của value. Vẫn phải xóa value sau khi công việc kết thúc.

## 3. Dùng ThreadLocal an toàn với try/finally

Với dữ liệu chỉ có ý nghĩa trong một thao tác hoặc request, hãy đặt value ở đầu scope và gọi remove() trong finally:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<RequestContext>();

public Response handle(Request request) {
    RequestContext context = createContext(request);
    CURRENT.set(context);
    try {
        return process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

finally chạy cả khi phương thức trả về bình thường lẫn khi phát sinh exception. remove() xóa entry của thread hiện tại, giúp worker có thể được tái sử dụng mà không giữ context của request trước.

### Vì sao set(null) không thay thế remove()?

~~~java
CURRENT.set(null);
~~~

Lệnh trên đặt value thành null nhưng không xóa entry khỏi ThreadLocalMap. Value cũ không còn được entry giữ, nhưng entry và key vẫn có thể còn trong map. Nếu mục tiêu là kết thúc association giữa thread và ThreadLocal, hãy gọi remove().

### Khôi phục giá trị cũ khi scope lồng nhau

Một số ứng dụng cho phép context lồng nhau. Khi đó, scope con cần khôi phục giá trị trước đó thay vì luôn xóa:

~~~java
RequestContext previous = CURRENT.get();
CURRENT.set(childContext);
try {
    processChild();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
~~~

Đoạn mã minh họa chính sách save/restore. Chỉ dùng khi hợp đồng của context cho phép lồng nhau và việc khôi phục đúng giá trị trước đó là cần thiết. Với request độc lập chạy trên thread pool, remove() ở ranh giới request thường rõ ràng hơn.

### Đóng gói cleanup thành scope

Có thể tạo helper để tránh quên cleanup:

~~~java
public final class RequestContextScope implements AutoCloseable {
    private final RequestContext previous;

    public RequestContextScope(RequestContext current) {
        previous = CURRENT.get();
        CURRENT.set(current);
    }

    @Override
    public void close() {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
~~~

Sử dụng:

~~~java
try (RequestContextScope scope =
         new RequestContextScope(context)) {
    process(request);
}
~~~

Ví dụ giả định CURRENT là ThreadLocal được khai báo trong cùng lớp và scope được đóng trên đúng thread đã tạo nó. Không chuyển scope sang thread khác vì ThreadLocal gắn với thread hiện tại. Trong code thực tế, có thể bổ sung kiểm tra thread owner và xử lý lồng nhau theo hợp đồng của ứng dụng.

## 4. InheritableThreadLocal và context propagation

InheritableThreadLocal cho phép thread con nhận giá trị được kế thừa từ thread tạo nó. Cơ chế này có thể hữu ích khi tạo thread con theo mô hình truyền thống, nhưng dễ gây bất ngờ khi kết hợp thread pool.

Worker thread của pool thường được tạo một lần rồi tái sử dụng. Giá trị được kế thừa tại thời điểm tạo worker, không phải tự động cập nhật theo từng task được submit. Vì vậy, context của thread khởi tạo pool có thể bị giữ trong worker lâu dài, trong khi context của request submit task sau đó không được truyền đúng như mong đợi.

Các rủi ro:

- Worker giữ context cũ từ thread tạo pool.
- Value được kế thừa là object dùng chung nếu childValue() không tạo bản sao phù hợp.
- Context chứa request, security principal hoặc classloader có thể sống lâu hơn dự kiến.
- Task bất đồng bộ chạy trên worker không nhận context của request hiện tại hoặc nhận context sai.

Không dùng InheritableThreadLocal như một cơ chế truyền context tổng quát cho executor. Hãy dùng cơ chế context propagation rõ ràng của framework hoặc truyền context qua tham số/wrapper task.

### Capture và restore context cho task

Một wrapper có thể capture context khi submit và khôi phục trong lúc chạy:

~~~java
RequestContext captured = CURRENT.get();

executor.submit(() -> {
    RequestContext previous = CURRENT.get();
    if (captured == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(captured);
    }
    try {
        processAsync();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
});
~~~

Đây là mẫu minh họa. Cần cân nhắc liệu task có nên giữ context gốc lâu tới lúc chạy hay không. Nếu queue bị backlog, context đã capture có thể giữ dữ liệu request lâu hơn đáng kể. Với dữ liệu lớn hoặc nhạy cảm, chỉ capture các giá trị nhỏ thực sự cần thiết, đặt timeout cho task và xử lý cancellation.

## 5. Listener và event source giữ tham chiếu

Listener là đối tượng hoặc callback được đăng ký để nhận sự kiện từ một publisher, event source hoặc registry. Thông thường, event source giữ tham chiếu tới listener để có thể gọi nó khi sự kiện xảy ra.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  v
EventBus / EventSource
  |
  v
ListenerRegistry
  |
  v
Listener
  |
  v
Controller / View / RequestContext
~~~

Nếu component được đóng hoặc màn hình đã rời khỏi hệ thống nhưng listener chưa được gỡ, event source vẫn giữ listener. Listener có thể giữ ngược component, view model, cache hoặc context lớn. Một listener nhỏ có thể khiến cả object graph lớn không được thu hồi.

### Vòng đời đăng ký và hủy đăng ký

Mỗi thao tác đăng ký cần có thao tác hủy tương ứng:

| Khi nào | Hành động |
| --- | --- |
| Component khởi tạo hoặc bắt đầu hoạt động | Đăng ký listener |
| Component tạm dừng nhưng vẫn có thể hoạt động lại | Tạm dừng nhận event nếu API hỗ trợ |
| Component đóng hoặc bị dispose | Hủy đăng ký listener |
| Đăng ký thất bại một phần | Gỡ các listener đã đăng ký trước đó |
| Component khởi động lại | Bảo đảm không đăng ký trùng |

Hãy gắn unregister vào lifecycle hook đáng tin cậy như close(), dispose(), stop() hoặc callback kết thúc session. Không phụ thuộc vào finalizer hoặc Cleaner để gỡ listener vì thời điểm GC không xác định và cleanup có thể quá muộn.

### Ví dụ add/remove listener

~~~java
public final class Dashboard implements AutoCloseable {
    private final EventBus eventBus;
    private final Consumer<Event> listener = this::onEvent;

    public Dashboard(EventBus eventBus) {
        this.eventBus = eventBus;
        eventBus.addListener(listener);
    }

    private void onEvent(Event event) {
        updateDashboard(event);
    }

    @Override
    public void close() {
        eventBus.removeListener(listener);
    }
}
~~~

EventBus ở đây là API minh họa. Dashboard giữ đúng instance listener đã đăng ký và gỡ chính instance đó khi đóng. Cần đảm bảo close có thể được gọi an toàn theo hợp đồng lifecycle và không đăng ký lại nhiều lần ngoài ý muốn.

### Bẫy tạo lambda hoặc method reference mới khi unregister

Một số API dùng object identity để xóa listener. Đoạn mã sau có thể không gỡ đúng listener:

~~~java
eventBus.addListener(this::onEvent);
eventBus.removeListener(this::onEvent);
~~~

Hai lần tạo method reference không được đảm bảo trả về cùng một object listener. Hãy lưu callback vào field hoặc lưu subscription handle được trả về từ API:

~~~java
private final Consumer<Event> listener = this::onEvent;

public void start() {
    eventBus.addListener(listener);
}

public void stop() {
    eventBus.removeListener(listener);
}
~~~

Không giả định equals() hoặc identity semantics của registry nếu chưa đọc hợp đồng API. Với thư viện trả về registration token, subscription hoặc handle, hãy giữ handle và đóng đúng handle đó.

## 6. Subscription handle giúp quản lý listener theo scope

Một API tốt có thể trả về handle đại diện cho đăng ký:

~~~java
try (Subscription subscription =
         eventBus.subscribe(this::onEvent)) {
    runWhileSubscribed();
}
~~~

Khi scope kết thúc, subscription.close() hủy đăng ký. Subscription trong ví dụ là abstraction giả định triển khai AutoCloseable; không phải mọi event bus đều cung cấp API này.

Nếu listener phải sống cùng component, giữ handle trong field và đóng khi component bị dispose:

~~~java
public final class OrderPanel implements AutoCloseable {
    private final Subscription subscription;

    public OrderPanel(EventBus bus) {
        subscription = bus.subscribe(this::onOrderChanged);
    }

    private void onOrderChanged(OrderChanged event) {
        refresh(event);
    }

    @Override
    public void close() {
        subscription.close();
    }
}
~~~

Subscription handle làm ownership rõ ràng hơn: component sở hữu đăng ký và chịu trách nhiệm kết thúc nó. Nếu có nhiều subscription, có thể gom vào một lifecycle container hoặc danh sách tài nguyên cần đóng.

### Đăng ký nhiều listener một cách an toàn

Nếu quá trình khởi tạo đăng ký nhiều listener rồi thất bại ở giữa, các listener đã đăng ký cần được gỡ. Có thể giữ các handle và đóng trong close() hoặc rollback quá trình khởi tạo khi có exception.

Không đăng ký listener trong constructor nếu quá trình khởi tạo có thể thất bại sau khi đăng ký mà không có cơ chế rollback. Một phương thức start() rõ ràng hoặc factory quản lý lifecycle có thể giúp việc cleanup dễ kiểm soát hơn.

### Weak listener không phải giải pháp mặc định

Một số event bus hỗ trợ weak listener để publisher không giữ listener sống. Tuy nhiên, weak listener có thể bị GC thu hồi sớm nếu ứng dụng không giữ strong reference ở nơi khác. Khi đó listener ngừng nhận event dù component vẫn cần nó.

Weak reference cũng không thay thế cleanup registration trong mọi API. Nếu registry còn metadata, wrapper hoặc subscription handle, các đối tượng đó vẫn có thể được giữ. Ưu tiên cặp đăng ký/hủy đăng ký tường minh; chỉ dùng weak listener khi semantics của thư viện và lifetime mong muốn đã rõ.

## 7. Callback, closure và object bị capture

Callback là hành vi được truyền cho thành phần khác để thực thi sau này. Trong Java, callback có thể là lambda, method reference, anonymous class hoặc một object triển khai interface.

Callback thường được lưu trong:

- Executor queue hoặc work queue.
- Scheduled executor và lịch chạy định kỳ.
- Future hoặc completion stage.
- Event bus, listener registry và reactive subscription.
- Timer, retry registry hoặc connection callback.
- Framework giữ hook cho tới khi component kết thúc.

Callback có thể giữ object qua các biến được capture. Một lambda truy cập field instance thường giữ tham chiếu tới this, trực tiếp hoặc qua object cần thiết để thực thi. Nếu this là controller lớn, callback nhỏ có thể giữ toàn bộ controller và graph của nó.

### Ví dụ closure giữ outer object

~~~java
public final class ReportController {
    private final byte[] cachedReport = new byte[20 * 1024 * 1024];
    private final Executor executor;

    public void schedule() {
        executor.execute(() -> sendReport(cachedReport));
    }

    private void sendReport(byte[] data) {
        // Gửi báo cáo.
    }
}
~~~

Task trong queue giữ callback; callback cần truy cập cachedReport và vì vậy giữ ReportController hoặc dữ liệu liên quan. Nếu executor bị backlog, object có thể sống lâu hơn thời gian request hoặc component dự kiến.

### Capture đúng dữ liệu cần thiết

Nếu callback chỉ cần một identifier nhỏ, hãy capture identifier thay vì toàn bộ request context hoặc component:

~~~java
String reportId = request.reportId();
executor.execute(() -> sendReportById(reportId));
~~~

Ví dụ này chỉ giảm phạm vi capture nếu reportId là giá trị nhỏ và sendReportById không cần giữ object khác. Nếu callback vẫn là instance method của một object sống lâu, nó có thể tiếp tục giữ this; hãy kiểm tra thực tế bằng heap dump.

Không copy một object lớn chỉ để tránh tham chiếu nếu việc copy làm tăng allocation và không giải quyết lifecycle. Mục tiêu là giữ đúng dữ liệu cần thiết trong đúng thời hạn.

## 8. Future, queue và scheduled callback

### Executor queue

Khi submit task, executor có thể giữ Runnable hoặc Callable trong queue cho tới khi worker thực thi. Nếu queue không giới hạn và producer nhanh hơn consumer, nhiều callback cùng context có thể tích lũy.

Các biện pháp:

- Dùng bounded queue.
- Đặt giới hạn concurrency và chính sách từ chối khi đầy.
- Đặt deadline hoặc timeout cho task.
- Tránh đưa object graph lớn vào closure nếu chỉ cần một phần dữ liệu.
- Theo dõi queue depth, tuổi task và số task bị từ chối.
- Bảo đảm task hoàn tất hoặc được loại khỏi queue khi hết hạn.

### ScheduledExecutorService

Task chạy định kỳ có thể được giữ bởi scheduler trong thời gian dài. Hủy task là cần thiết khi component không còn hoạt động:

~~~java
ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::refresh,
        0,
        1,
        TimeUnit.MINUTES
    );

// Khi component kết thúc:
future.cancel(false);
~~~

cancel(false) ngăn lần chạy tiếp theo nhưng không ngắt một lần chạy đang thực thi. Nếu task đang dùng tài nguyên, cần có cơ chế dừng hợp tác và cleanup sau khi nó kết thúc.

Với ScheduledThreadPoolExecutor, tùy chọn setRemoveOnCancelPolicy(true) có thể giúp task đã cancel được loại khỏi queue thay vì tiếp tục nằm chờ tới thời điểm thực thi dự kiến:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

Đây là chính sách phù hợp khi ứng dụng thường xuyên cancel task có delay dài. Cần kiểm tra phiên bản JDK và loại executor đang sử dụng; không phải mọi ScheduledExecutorService đều công khai tùy chọn này.

### Future và completion callback

Một future chưa hoàn tất có thể giữ các completion callback và dữ liệu mà callback capture. Nếu tác vụ downstream bị treo hoặc không bao giờ hoàn tất, callback và context liên quan có thể sống lâu.

Hãy:

- Đặt timeout cho thao tác phụ thuộc.
- Propagate cancellation theo hợp đồng của chuỗi task.
- Không giữ danh sách future đã hoàn tất vô hạn.
- Xóa entry khỏi registry khi kết quả hoàn tất hoặc task bị hủy.
- Tránh capture request/response lớn trong callback chỉ cần kết quả nhỏ.

Hủy một CompletableFuture không tự động bảo đảm mọi thao tác upstream hoặc I/O đã dừng. Cần hiểu quan hệ phụ thuộc và thiết kế cancellation xuyên suốt.

### Callback của retry và timeout

Retry scheduler có thể giữ callback cùng request context trong nhiều lần thử. Nếu retry không có giới hạn hoặc deadline, callback và payload có thể tồn tại lâu hơn request ban đầu.

Giới hạn số lần retry, thời gian retry tổng, queue size và payload được giữ. Khi request hết deadline, loại bỏ retry còn chờ và giải phóng context không còn cần thiết.

## 9. Những đường tham chiếu thường gặp trong heap dump

Khi phân tích leak, hãy bắt đầu từ object có retained heap lớn hoặc class tăng liên tục, sau đó lần tới GC roots.

### ThreadLocal path

~~~text
GC Root
  |
  v
Thread
  |
  v
threadLocals
  |
  v
ThreadLocalMap.table
  |
  v
Entry.value
  |
  v
RequestContext / byte[] / UserData
~~~

Key ThreadLocal có thể đã bị clear vì chỉ là weak reference, nhưng Entry.value vẫn là strong reference cho tới khi entry được dọn. Trong MAT, kiểm tra đường đi từ thread tới value và xem worker thread có thuộc pool sống lâu không.

### Listener path

~~~text
GC Root
  |
  v
Application / EventSource
  |
  v
ListenerRegistry
  |
  v
Listener / lambda
  |
  v
Component / Controller / ViewModel
  |
  v
Large object graph
~~~

Tìm publisher hoặc registry đang giữ listener. Xác định component đã đóng chưa và thao tác remove/unsubscribe có chạy không.

### Callback và queue path

~~~text
GC Root
  |
  v
Executor / Scheduler / Future
  |
  v
Queue / Completion node
  |
  v
Runnable / Callable / Lambda
  |
  v
Captured request / outer object
  |
  v
Payload / Buffer / Cache
~~~

Kiểm tra task đang chờ, task đã cancel nhưng còn trong queue, task định kỳ và future chưa hoàn tất. Xem callback capture những field nào và queue có bị backlog không.

## 10. Phân tích bằng heap dump và Eclipse MAT

Heap dump cho biết object nào còn reachable tại thời điểm thu thập. Eclipse Memory Analyzer (MAT) giúp tìm class có nhiều instance, object dominate nhiều heap và đường dẫn tới GC roots.

Quy trình:

1. Thu heap dump khi triệu chứng đã xuất hiện và tải ở trạng thái có thể so sánh.
2. Mở Histogram để tìm class như RequestContext, listener implementation, lambda, ThreadLocalMap entry, byte[] hoặc collection có số lượng tăng.
3. Mở Dominator Tree, sắp xếp theo Retained Heap để tìm object giữ nhiều bộ nhớ.
4. Chọn một object hoặc nhóm object đáng ngờ.
5. Dùng Paths to GC Roots để lần ngược tới Thread, event source, executor, static field hoặc root khác.
6. Kiểm tra đường tham chiếu có phù hợp với lifecycle dự kiến không.
7. Đối chiếu source code tại nơi set/register/submit và nơi remove/unregister/cancel.
8. Sửa cleanup và tạo snapshot mới trong workload tương đương để xác minh.

### Tìm ThreadLocal trong MAT

Tìm các instance của ThreadLocalMap$Entry hoặc các lớp nội bộ tương ứng với JDK. Xem value mà entry giữ và thread sở hữu map. Tên class nội bộ có thể khác giữa JDK; không viết logic ứng dụng phụ thuộc vào tên hoặc cấu trúc nội bộ này.

Nếu value lớn nhưng key là null/cleared, đó là dấu hiệu stale entry có thể đang giữ value. Kiểm tra thread đó có còn sống lâu không và code có gọi remove() trên đúng thread sau mỗi tác vụ không.

### Tìm listener leak

Tìm listener class hoặc lambda class có số instance lớn bất thường. Mở Paths to GC Roots để tìm registry giữ chúng. Xem publisher có sống lâu hơn component không và component có đường dispose/unsubscribe được gọi không.

Một listener vẫn reachable có thể là hợp lệ nếu component vẫn hoạt động. Cần xác nhận component đã kết thúc lifecycle trước khi coi đó là leak.

### Tìm callback leak

Tìm Runnable, Callable, FutureTask, scheduled task hoặc các node nội bộ của framework/executor. Lần theo queue hoặc scheduler tới callback rồi xem field capture.

Tên class lambda do JVM sinh ra không ổn định giữa các lần build hoặc phiên bản JDK. Hãy xem fields và đường tham chiếu, không dựa chỉ vào tên generated class.

### So sánh nhiều snapshot

Một heap dump không cho biết tốc độ tích lũy. Chụp snapshot sau các chu kỳ tải tương đương, sau khi request đã hoàn tất và hệ thống có thời gian drain queue. So sánh:

- Số lượng instance của ThreadLocal value, listener và callback.
- Retained heap của các nhóm object.
- Số worker thread, queue depth và số subscription đang hoạt động.
- Số object còn sống sau các chu kỳ tải lặp lại.

Chỉ trigger Full GC trong môi trường kiểm thử hoặc cửa sổ vận hành đã đánh giá vì nó có thể gây pause lớn. Không dùng ép GC như thao tác định kỳ để che triệu chứng.

## 11. Dùng JFR và metric để tìm nguồn tạo object

JFR có thể thu thập allocation samples và stack trace liên quan tới việc tạo object. Điều này giúp tìm code path tạo nhiều RequestContext, listener wrapper, lambda hoặc buffer.

Allocation profile trả lời câu hỏi object được tạo ở đâu và với tần suất tương đối. Nó không tự chứng minh object bị leak. Muốn biết vì sao object còn sống, cần kết hợp heap dump và paths to GC roots.

Các metric hữu ích ở cấp ứng dụng:

| Metric | Dấu hiệu cần điều tra |
| --- | --- |
| Số ThreadLocal context đang được gắn theo request | Không trở về 0 sau khi request hoàn tất |
| Số listener/subscription đang đăng ký | Tăng sau mỗi lần tạo/đóng component |
| Số callback hoặc task đang chờ | Queue tăng liên tục hoặc task quá hạn |
| Số future chưa hoàn tất | Tích lũy dù downstream đã ngừng hoạt động |
| Queue depth và task age | Backlog giữ closure và payload lâu |
| Heap live set / old generation | Tăng qua các chu kỳ tải tương đương |
| Retained heap theo class/owner | Một registry hoặc thread giữ graph lớn |

Không xuất user ID, token hoặc dữ liệu nhạy cảm làm metric label. Dùng số lượng, tuổi, kích thước và loại component để quan sát mà không làm tăng cardinality hoặc lộ dữ liệu.

## 12. Thiết kế lifecycle cleanup thống nhất

ThreadLocal, listener và callback có cùng một yêu cầu thiết kế: nơi bắt đầu giữ tham chiếu phải có nơi kết thúc giữ tham chiếu.

Một lifecycle có thể được mô tả:

~~~text
Create / start
    |
    v
Acquire / register / submit
    |
    v
Use while scope is active
    |
    v
Complete / stop / dispose / cancel
    |
    v
Remove / unregister / cancel and drain
    |
    v
Release captured references
~~~

### Checklist theo loại tài nguyên

| Loại | Khi bắt đầu | Khi kết thúc |
| --- | --- | --- |
| ThreadLocal request context | set context trên worker hiện tại | remove hoặc restore context trước khi trả worker |
| Listener | add/subscribe và giữ handle | remove/unsubscribe khi component dispose |
| Scheduled callback | schedule và lưu ScheduledFuture | cancel, loại khỏi queue nếu phù hợp, dừng task đang chạy an toàn |
| Executor task | submit vào bounded queue | complete/cancel, loại bỏ task hết hạn và giải phóng captured data |
| Future callback | gắn callback vào stage | bảo đảm stage hoàn tất/cancel và bỏ registry reference |
| Retry callback | tạo retry trong deadline | xóa retry khi thành công, hết hạn hoặc bị hủy |

### Dùng lifecycle container

Một component có thể quản lý các subscription và tài nguyên có thể đóng trong một danh sách. Khi component dừng, đóng toàn bộ theo thứ tự phù hợp. Cách này giảm nguy cơ một listener được đăng ký ở nhiều nhánh nhưng chỉ một nhánh được cleanup.

Nếu có nhiều tài nguyên phụ thuộc nhau, đóng tài nguyên con trước tài nguyên nền. Cleanup nên an toàn khi gọi lặp theo hợp đồng; nếu close có thể phát sinh lỗi, ghi nhận lỗi mà vẫn thử đóng các tài nguyên còn lại.

## 13. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi ThreadLocal.set() nhưng không remove() | Worker giữ value qua nhiều request | Đặt remove() trong finally tại ranh giới task |
| Tạo ThreadLocal mới cho mỗi request | Stale entries có thể giữ value trên thread sống lâu | Dùng key ổn định và cleanup value |
| Dùng InheritableThreadLocal với thread pool mà không hiểu lifecycle | Context cũ được kế thừa lúc tạo worker | Truyền context rõ ràng hoặc dùng wrapper propagation |
| Chỉ set(null) | Entry vẫn còn trong ThreadLocalMap | Dùng remove() khi kết thúc association |
| Đăng ký listener nhưng không unsubscribe | Publisher giữ component đã dispose | Lưu listener/handle và đóng trong lifecycle hook |
| Tạo method reference mới khi remove | Không gỡ đúng listener đã đăng ký với API identity-based | Lưu callback instance hoặc subscription handle |
| Dùng weak listener mà không giữ strong reference | Listener bị GC khi component vẫn cần nó | Hiểu semantics; giữ listener hoặc dùng registration rõ ràng |
| Callback capture toàn bộ outer object | Một closure nhỏ giữ graph lớn | Capture dữ liệu tối thiểu hoặc thiết kế task không phụ thuộc component lớn |
| Future/task không hoàn tất hoặc queue không giới hạn | Callback và context tích lũy | Timeout, cancellation, bounded queue và backpressure |
| Cancel scheduled task nhưng giữ queue lâu | Task/callback vẫn nằm trong scheduler queue | Cấu hình remove-on-cancel khi phù hợp và kiểm tra executor |
| Retry không có deadline | Payload và callback sống quá lâu | Giới hạn retry, thời gian và số task đang chờ |

Không sửa leak bằng cách chuyển mọi tham chiếu sang weak reference hoặc gọi System.gc(). Hãy sửa đúng owner, lifecycle và đường tham chiếu giữ object.

## 14. Quy trình điều tra một leak thực tế

Giả sử heap tăng sau mỗi lần người dùng mở rồi đóng màn hình Dashboard. Sau vài giờ, heap dump cho thấy nhiều Dashboard và ViewModel vẫn còn sống.

Quy trình:

1. Ghi số component được tạo và số component đã dispose.
2. Kiểm tra số listener đang đăng ký trước và sau khi đóng Dashboard.
3. Tạo heap dump sau khi đóng màn hình và chờ event queue xử lý xong.
4. Trong MAT, tìm Dashboard/ViewModel và xem Dominator Tree.
5. Mở Paths to GC Roots; nếu đường đi qua EventBus và ListenerRegistry, xác định listener nào chưa được gỡ.
6. Kiểm tra code đăng ký callback và lifecycle close()/dispose().
7. Lưu listener instance hoặc subscription handle và hủy đăng ký khi Dashboard đóng.
8. Chạy lại chu kỳ mở/đóng nhiều lần; số listener và retained heap cần trở về mức nền.

Một ví dụ khác: heap tăng khi xử lý request trên worker pool. MAT cho thấy đường tham chiếu từ Thread qua threadLocals tới RequestContext, rồi tới byte array lớn. Kiểm tra mọi đường xử lý bình thường và exception để bảo đảm ThreadLocal.remove() luôn được gọi trong finally trên đúng worker.

Nếu callback nằm trong queue, kiểm tra task age, queue depth và cancellation. Một task đã cancel nhưng vẫn nằm trong queue có thể tiếp tục giữ payload cho tới khi queue loại bỏ nó. Sau khi sửa, cần xác minh task được loại hoặc hoàn tất và object graph không còn reachable.

## 15. Kiểm chứng sau khi sửa

Một bản sửa chỉ có thể xem là hiệu quả khi object không còn bị giữ sau khi lifecycle kết thúc và hệ thống vẫn hoạt động đúng.

Thực hiện:

1. Chọn workload có thể lặp lại, ví dụ gửi nhiều request hoặc mở/đóng component theo chu kỳ.
2. Ghi baseline về heap, số listener, queue depth, số task và số worker.
3. Chạy nhiều chu kỳ tạo rồi kết thúc đối tượng.
4. Chờ request, task và event queue hoàn tất.
5. Thu snapshot hoặc histogram trong điều kiện tương đương.
6. So sánh instance count và retained heap của nhóm object liên quan.
7. Kiểm tra dữ liệu request không bị rò sang task hoặc request khác.
8. Đo lại latency, throughput và lỗi để bảo đảm cleanup không làm hỏng luồng xử lý.

Nếu heap không giảm ngay, đừng vội kết luận bản sửa thất bại. Object có thể đã mất reachable nhưng chưa được thu hồi trong chu kỳ GC tiếp theo; pool hoặc cache cũng có thể giữ memory để tái sử dụng. Hãy xem live set sau các chu kỳ thu gom thích hợp và đường tham chiếu thực tế.

## 16. Checklist phân tích ThreadLocal, listener và callback

- [ ] Mỗi ThreadLocal có owner và scope sử dụng rõ ràng.
- [ ] ThreadLocal value được remove hoặc restore trong finally trên đúng thread.
- [ ] Không dựa vào weak key của ThreadLocal để tự giải phóng value.
- [ ] Đã xem xét InheritableThreadLocal khi dùng executor/thread pool.
- [ ] Mỗi listener registration có unregister tương ứng.
- [ ] Listener instance hoặc subscription handle được giữ để gỡ đúng đăng ký.
- [ ] Lifecycle dispose/close chạy cả khi khởi tạo hoặc xử lý thất bại.
- [ ] Weak listener chỉ được dùng khi semantics và strong-reference ownership đã rõ.
- [ ] Callback chỉ capture dữ liệu cần thiết và không giữ request graph quá lâu.
- [ ] Executor queue có giới hạn, task có timeout/deadline và cancellation phù hợp.
- [ ] Scheduled task được cancel và loại khỏi queue khi chính sách yêu cầu.
- [ ] Future/retry registry được dọn khi hoàn tất hoặc hết hạn.
- [ ] Heap dump đã được phân tích bằng Dominator Tree và Paths to GC Roots.
- [ ] JFR allocation profile được dùng để tìm nơi tạo object, không thay thế retained analysis.
- [ ] Đã so sánh snapshot sau nhiều chu kỳ workload tương đương.
- [ ] Đã xác minh object count/retained heap trở về mức nền sau cleanup.

ThreadLocal, listener và callback đều có thể giữ object graph qua những thành phần sống lâu hơn request hoặc component. Khi mỗi lần set/register/submit có một điểm remove/unregister/complete/cancel rõ ràng, ứng dụng giảm được nguy cơ giữ context, payload và component ngoài thời gian cần thiết. Heap dump và đường dẫn tới GC roots giúp xác định chính xác thành phần đang giữ object; phép đo sau nhiều chu kỳ xác nhận việc sửa lifecycle có hiệu quả.
