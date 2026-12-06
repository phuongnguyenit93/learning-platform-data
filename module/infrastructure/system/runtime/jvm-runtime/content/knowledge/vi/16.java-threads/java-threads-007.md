# ThreadLocal, phạm vi dữ liệu và nguy cơ giữ tham chiếu lâu

## Mục tiêu bài học

Trong ứng dụng Java, một số dữ liệu chỉ cần tồn tại trong suốt quá trình xử lý của một thread, chẳng hạn request context, mã tương quan log, thông tin tenant hoặc bộ định dạng tạm. Thay vì truyền dữ liệu qua mọi lời gọi phương thức, ứng dụng có thể dùng **ThreadLocal** để mỗi thread có một giá trị riêng.

Cách làm này hữu ích khi dữ liệu gắn tự nhiên với thread, nhưng dễ gây lỗi khi thread được tái sử dụng trong thread pool. Một worker có thể xử lý request A, sau đó xử lý request B. Nếu giá trị của request A không được xóa hoặc khôi phục, request B có thể nhìn thấy dữ liệu cũ. Giá trị đó cũng có thể giữ cả một object graph lớn hoặc class loader của ứng dụng đã được undeploy.

Bài học này tập trung vào phạm vi dữ liệu theo thread, cách ThreadLocal hoạt động, các tình huống giữ tham chiếu lâu và quy trình cleanup.

Sau bài học, bạn có thể:

- Giải thích cách ThreadLocal lưu một giá trị riêng cho từng thread.
- Dùng get, set, remove và withInitial đúng vòng đời.
- Phân biệt phạm vi thread với phạm vi request hoặc task.
- Quản lý ThreadLocal an toàn trong thread pool và executor.
- Giải thích rủi ro của ThreadLocalMap, weak key và strong value.
- Phân biệt ThreadLocal với InheritableThreadLocal và cơ chế truyền context bất đồng bộ.
- Nhận diện nguy cơ giữ object lớn, dữ liệu người dùng và class loader.
- Cân nhắc ThreadLocal, virtual thread và ScopedValue theo phiên bản JDK.
- Điều tra tham chiếu bị giữ bằng heap dump, JFR và thread dump.

## 1. ThreadLocal giải quyết vấn đề gì?

Thông thường, dữ liệu được truyền tường minh qua tham số phương thức:

~~~java
void handle(Request request, RequestContext context) {
    validate(request, context);
    process(request, context);
    writeResponse(request, context);
}
~~~

Cách này làm rõ dependency và thường dễ kiểm thử. Tuy nhiên, trong một call chain sâu, một giá trị context có thể phải đi qua nhiều phương thức trung gian dù chỉ một vài tầng thực sự cần dùng nó.

ThreadLocal cung cấp một vùng lưu trữ gắn với thread hiện tại:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}

void processRequest() {
    System.out.println("request=" + REQUEST_ID.get());
}
~~~

Mỗi thread có giá trị riêng cho cùng một đối tượng ThreadLocal. Nếu thread A đặt giá trị "A" và thread B đặt giá trị "B", mỗi thread đọc được giá trị của chính nó.

ThreadLocal không tạo một biến toàn cục có một giá trị chung. Đối tượng ThreadLocal đóng vai trò khóa để truy cập vùng dữ liệu riêng của từng thread.

### 1.1. Mô hình dữ liệu

Có thể hình dung như sau:

~~~mermaid
flowchart TD
    K["Một ThreadLocal key"] --> A["Thread A: ThreadLocalMap"]
    K --> B["Thread B: ThreadLocalMap"]
    K --> C["Thread C: ThreadLocalMap"]
    A --> VA["Value A"]
    B --> VB["Value B"]
    C --> VC["Value C"]
~~~

Cùng một key ThreadLocal được dùng để tìm value trong map của thread đang gọi. Các value không được chia sẻ tự động giữa các thread.

### 1.2. ThreadLocal không đồng nghĩa request-local

ThreadLocal gắn với **thread**, không gắn với request, transaction hoặc task. Nếu một thread chỉ xử lý một request rồi kết thúc, vòng đời thread có thể gần trùng với vòng đời request. Nhưng trong server hiện đại, worker thường được tái sử dụng để xử lý hàng nghìn request.

Vì vậy, không được giả định rằng khi request kết thúc thì giá trị ThreadLocal tự biến mất. Ứng dụng phải xóa hoặc khôi phục giá trị trước khi trả worker về pool.

## 2. API cơ bản của ThreadLocal

ThreadLocal cung cấp các thao tác chính:

| API | Ý nghĩa |
|---|---|
| new ThreadLocal<>() | Tạo một key để lưu value riêng theo thread |
| get() | Lấy value của thread hiện tại; nếu chưa có, gọi initialValue() |
| set(value) | Đặt value cho thread hiện tại |
| remove() | Xóa entry của key trên thread hiện tại |
| withInitial(supplier) | Tạo ThreadLocal có hàm khởi tạo value khi get lần đầu |

### 2.1. Giá trị ban đầu

Nếu không ghi đè initialValue, lần get đầu tiên khi thread chưa có value sẽ trả về null.

~~~java
private static final ThreadLocal<Integer> COUNTER =
        ThreadLocal.withInitial(() -> 0);

void increment() {
    int current = COUNTER.get();
    COUNTER.set(current + 1);
}
~~~

Mỗi thread bắt đầu với counter riêng bằng 0. Việc thread A tăng counter không thay đổi counter của thread B.

Khi gọi remove(), entry hiện tại bị xóa. Lần get tiếp theo sẽ khởi tạo lại value bằng supplier của withInitial.

~~~java
COUNTER.set(5);
System.out.println(COUNTER.get()); // 5

COUNTER.remove();
System.out.println(COUNTER.get()); // 0
~~~

### 2.2. remove() và set(null) khác nhau

~~~java
ThreadLocal<String> local = new ThreadLocal<>();

local.set(null);
~~~

Lệnh set(null) giữ một entry có value null. Lệnh remove() xóa entry khỏi map của thread. Nếu ThreadLocal có initialValue hoặc withInitial, lần get sau remove sẽ khởi tạo lại giá trị.

Để kết thúc vòng đời dữ liệu, ưu tiên remove() vì nó diễn đạt rõ ý định xóa entry và cho phép map dọn tham chiếu đến value.

### 2.3. remove() chỉ tác động thread hiện tại

Đây là điểm quan trọng khi dùng executor. Nếu thread A đã set một value, gọi remove() trên thread B không xóa value đang nằm trong map của A.

Cleanup phải được chạy trên đúng thread đã cài đặt context. Vì thế, cách phổ biến là đặt value, thực thi task và remove trong cùng một Runnable/Callable bằng try-finally.

## 3. ThreadLocalMap bên trong Thread

Đặc tả Java mô tả hành vi của ThreadLocal, nhưng không bắt buộc một cấu trúc nội bộ cụ thể. Trong OpenJDK/HotSpot, mỗi Thread có thể giữ một ThreadLocalMap riêng. Map này lưu các entry liên kết key ThreadLocal với value của thread.

Trong implementation phổ biến:

- Key của entry là weak reference đến đối tượng ThreadLocal.
- Value được giữ bằng strong reference.
- Khi key bị thu hồi, entry có thể trở thành stale entry.
- Stale entry không nhất thiết bị dọn ngay tại thời điểm GC thu hồi key; việc dọn thường diễn ra khi ThreadLocalMap thực hiện các thao tác phù hợp.

Đây là chi tiết implementation của OpenJDK, không phải cam kết về cấu trúc của mọi JVM.

~~~mermaid
flowchart TD
    T["GC root: thread còn sống"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E -. "weak reference" .-> K["ThreadLocal key"]
    E --> V["Value: RequestContext"]
    V --> C["Các object được context tham chiếu"]
~~~

### 3.1. Vì sao weak key không tự giải quyết memory leak?

Weak key chỉ cho phép key ThreadLocal được thu hồi nếu không còn strong reference nào khác đến key. Value vẫn là strong reference. Nếu key biến mất, value vẫn có thể bị giữ bởi entry stale cho đến khi map dọn entry đó.

Ví dụ nguy hiểm:

~~~java
void process() {
    ThreadLocal<byte[]> temporary = new ThreadLocal<>();
    temporary.set(new byte[10 * 1024 * 1024]);

    // Không gọi temporary.remove().
    // Sau khi method kết thúc, key có thể bị GC,
    // nhưng value có thể còn trong ThreadLocalMap của worker.
}
~~~

Nếu worker thread sống lâu trong pool, value lớn có thể tiếp tục bị giữ. Khi thread thực hiện các thao tác ThreadLocal tiếp theo, map có thể dọn stale entry; nhưng không nên dựa vào việc cleanup cơ hội này để quản lý tài nguyên.

### 3.2. ThreadLocal key static vẫn cần cleanup value

Mẫu thường gặp là:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();
~~~

Vì key được giữ trong static field, nó thường tồn tại lâu cùng class. Weak-key cleanup không xảy ra vì key vẫn reachable. Value của từng worker sẽ tiếp tục được giữ cho đến khi ứng dụng gọi remove trên thread đó hoặc thread kết thúc.

Do đó, static final ThreadLocal không tự gây leak; việc giữ value quá lâu trên thread sống lâu mới là vấn đề. Dùng static final key là pattern thông thường, nhưng vẫn cần quản lý value theo task.

## 4. Thread pool làm thay đổi cách nghĩ về vòng đời

Trong ứng dụng server, worker thread thường được tạo một lần rồi tái sử dụng. ThreadLocal value không tự reset khi task kết thúc.

~~~mermaid
sequenceDiagram
    participant Pool as Worker thread
    participant A as Request A
    participant B as Request B
    Pool->>A: Chạy task A
    A->>Pool: ThreadLocal.set(context A)
    Pool->>A: Hoàn tất task A
    Note over Pool: Worker vẫn sống
    Pool->>B: Chạy task B
    B->>Pool: ThreadLocal.get()
    Note over Pool: Nếu không remove, có thể đọc context A
~~~

Ví dụ minh họa rò rỉ context:

~~~java
private static final ThreadLocal<String> USER =
        new ThreadLocal<>();

void handleRequest(String user) {
    USER.set(user);
    process();
    // Lỗi: không xóa USER khi task hoàn tất.
}
~~~

Nếu request tiếp theo chạy trên cùng worker và không set USER trước khi đọc, nó có thể nhận dữ liệu của request trước.

Hệ quả có thể nghiêm trọng:

- Log gắn nhầm request ID hoặc user ID.
- Tenant A vô tình được dùng khi xử lý request của tenant B.
- Transaction hoặc security context cũ bị tái sử dụng.
- Dữ liệu nhạy cảm tồn tại trong worker lâu hơn cần thiết.
- Object graph lớn làm heap tăng.
- Value giữ class loader cũ sau khi ứng dụng/plugin được triển khai lại.

### 4.1. Cleanup bằng try-finally

Mẫu cơ bản:

~~~java
void handleRequest(String user) {
    USER.set(user);
    try {
        process();
    } finally {
        USER.remove();
    }
}
~~~

Cleanup vẫn chạy nếu process trả về sớm hoặc ném exception. Không đặt remove sau lời gọi process mà không có finally, vì mọi đường exception có thể bỏ qua cleanup.

### 4.2. Khôi phục giá trị cũ khi có scope lồng nhau

Đôi khi code cần tạm thay context trong khi đang xử lý một context bên ngoài. Gọi remove vô điều kiện có thể xóa giá trị của scope ngoài. Khi đó, lưu giá trị trước và khôi phục nó:

~~~java
private static final ThreadLocal<String> TENANT =
        new ThreadLocal<>();

static void runForTenant(String tenant, Runnable action) {
    String previous = TENANT.get();
    TENANT.set(tenant);
    try {
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
~~~

Mẫu này hỗ trợ lồng scope. Khi scope trong kết thúc, giá trị của scope ngoài được khôi phục.

Nếu null là một giá trị nghiệp vụ hợp lệ và cần phân biệt với trạng thái chưa có entry, hãy dùng một sentinel hoặc một kiểu holder riêng thay vì dựa vào null để biểu diễn cả hai trạng thái.

## 5. Đóng gói context thành scope có thể đóng

Có thể tạo một API scope để người gọi khó quên cleanup:

~~~java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static Scope install(RequestContext next) {
        RequestContext previous = CURRENT.get();
        CURRENT.set(next);
        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
~~~

Sử dụng:

~~~java
RequestContext context = new RequestContext("req-42", "tenant-a");

try (RequestContextHolder.Scope ignored =
             RequestContextHolder.install(context)) {
    processRequest();
}
~~~

Khi rời khỏi try block, close tự động khôi phục context trước đó. Đây là cách quản lý lexical scope rõ ràng hơn việc set/remove rải rác trong nhiều phương thức.

Một kiểu RequestContext minh họa:

~~~java
public record RequestContext(String requestId, String tenantId) {
}
~~~

Nên ưu tiên context bất biến và chỉ chứa dữ liệu cần thiết. Tránh giữ toàn bộ HttpServletRequest, session, entity graph hoặc object có vòng đời dài nếu chỉ cần vài giá trị nhỏ.

## 6. InheritableThreadLocal không phải cơ chế truyền context cho task

InheritableThreadLocal mở rộng ThreadLocal. Khi tạo thread con, value của thread cha có thể được truyền sang thread con.

~~~java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();
~~~

Theo mặc định, child thread nhận value từ parent tại thời điểm thread con được tạo. Phương thức childValue có thể được override để điều chỉnh cách truyền giá trị. Mặc định, value object được truyền cùng reference; nó không tự động deep-copy object graph.

### 6.1. Thread được tạo lúc nào mới quan trọng

InheritableThreadLocal truyền value khi thread con được tạo, không phải mỗi lần submit task vào executor.

Với thread pool:

1. Request A đặt context trên thread request.
2. Executor tạo worker mới trong lúc submit task A.
3. Worker có thể kế thừa context tại thời điểm tạo.
4. Worker được tái sử dụng cho task B.
5. Context đã kế thừa có thể vẫn tồn tại khi chạy task B.

Điều này có thể gây giữ dữ liệu hoặc dùng nhầm context. Nếu worker đã tồn tại từ trước khi request đặt value, task mới không tự nhận context chỉ vì executor được gọi từ request thread.

### 6.2. Ví dụ minh họa thời điểm kế thừa

~~~java
private static final InheritableThreadLocal<String> CONTEXT =
        new InheritableThreadLocal<>();

public static void main(String[] args) throws Exception {
    CONTEXT.set("created-from-main");

    Thread child = new Thread(() ->
            System.out.println(CONTEXT.get()));

    child.start();
    child.join();

    CONTEXT.remove();
}
~~~

Thread con được tạo khi parent đang có value, vì vậy nó nhận context đó. Nếu đổi value của parent sau khi child đã được tạo, value trong child không tự cập nhật.

### 6.3. Vì sao không nên lạm dụng InheritableThreadLocal?

- Thread pool có vòng đời worker dài hơn request.
- Giá trị mặc định có thể là cùng một mutable object được chia sẻ giữa parent và child.
- Dữ liệu lớn hoặc nhạy cảm có thể bị giữ lâu ngoài dự kiến.
- Tạo thread bất đồng bộ không phải lúc nào cũng diễn ra ngay tại nơi submit task.
- Khó kiểm soát propagation qua nhiều tầng executor và callback.

Nếu cần truyền context qua task, hãy capture một context nhỏ, bất biến và truyền tường minh bằng wrapper hoặc cơ chế context propagation của framework.

## 7. Truyền context qua Executor và CompletableFuture

ThreadLocal không tự động truyền giá trị sang thread khác. Ví dụ:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void submitWork(Executor executor) {
    REQUEST_ID.set("req-100");

    executor.execute(() ->
            System.out.println(REQUEST_ID.get()));
}
~~~

Task có thể chạy trên worker không có REQUEST_ID. Nếu worker đã có một value cũ do task khác để lại, task thậm chí có thể đọc nhầm value đó.

### 7.1. Capture và cài context quanh task

~~~java
static void executeWithRequestId(
        Executor executor, String requestId, Runnable task) {

    executor.execute(() -> {
        String previous = REQUEST_ID.get();
        REQUEST_ID.set(requestId);
        try {
            task.run();
        } finally {
            if (previous == null) {
                REQUEST_ID.remove();
            } else {
                REQUEST_ID.set(previous);
            }
        }
    });
}
~~~

Wrapper cài context trên chính worker thread thực thi task và khôi phục trạng thái sau khi task kết thúc. Cách này không dựa vào thời điểm worker được tạo.

Nếu có nhiều context như request ID, tenant ID và security principal, hãy gom chúng vào một immutable context object thay vì tạo quá nhiều ThreadLocal độc lập.

### 7.2. CompletableFuture

Các stage bất đồng bộ của CompletableFuture có thể chạy trên thread khác, thường là common ForkJoinPool nếu không chỉ định executor. Không giả định ThreadLocal của thread gọi sẽ xuất hiện ở stage bất đồng bộ.

~~~java
String requestId = "req-101";

CompletableFuture.supplyAsync(() -> {
    // Không được giả định ThreadLocal của caller có mặt ở đây.
    return loadData(requestId);
}, executor);
~~~

Truyền dữ liệu cần thiết qua tham số hoặc capture một immutable context. Nếu framework cung cấp TaskDecorator hoặc context propagation API, hãy dùng đúng cơ chế của framework và kiểm tra rằng cleanup được thực hiện trên worker.

### 7.3. Không chia sẻ mutable context một cách vô ý

Capture context bằng lambda không làm dữ liệu trở nên thread-safe. Nếu object context có thể bị sửa từ nhiều thread, cần immutable object, bản sao phù hợp hoặc cơ chế đồng bộ. ThreadLocal chỉ tách nơi lưu value; nó không tự bảo vệ một object được chia sẻ từ nhiều thread.

## 8. Virtual thread và ThreadLocal

Từ Java 21, virtual thread là thread nhẹ do JVM lập lịch trên carrier platform thread. Virtual thread có API ThreadLocal tương tự platform thread: mỗi virtual thread có giá trị riêng.

Điểm khác biệt quan trọng là vòng đời:

- Platform thread trong pool có thể sống hàng giờ và xử lý nhiều task.
- Virtual thread thường được tạo cho một task và kết thúc khi task hoàn tất.
- Khi virtual thread kết thúc, các value gắn với thread đó có thể được thu hồi cùng thread nếu không có reference khác giữ chúng.
- Một virtual thread sống lâu vẫn có thể giữ ThreadLocal value lâu.
- Hàng triệu virtual thread cùng giữ context lớn có thể tiêu thụ đáng kể heap.

Không cần chuyển tất cả ThreadLocal sang một cơ chế khác chỉ vì dùng virtual thread. Nhưng hãy đánh giá kích thước value, số lượng virtual thread đồng thời và phạm vi sử dụng.

### 8.1. ScopedValue

ScopedValue cung cấp cách truyền dữ liệu bất biến theo phạm vi thực thi có giới hạn. Nó phù hợp với context được bind trong một scope và chỉ đọc trong scope đó, đặc biệt khi dùng với structured concurrency.

ScopedValue được hoàn thiện trong Java 25. Trên các phiên bản JDK trước đó, API này từng ở dạng preview và cần bật preview theo đúng phiên bản.

Ví dụ với API đã hoàn thiện trên Java 25:

~~~java
private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

void handle(RequestContext context) {
    ScopedValue.where(CONTEXT, context).run(() -> {
        processRequest();
    });
}

void processRequest() {
    RequestContext current = CONTEXT.get();
    System.out.println(current.requestId());
}
~~~

Khi scope kết thúc, binding không tiếp tục tồn tại trên worker như một giá trị ThreadLocal cần được remove thủ công. ScopedValue là immutable binding theo scope; không dùng nó như nơi lưu trạng thái mutable tùy ý.

Khi hỗ trợ nhiều JDK, kiểm tra phiên bản API và trạng thái preview/final trước khi chọn ScopedValue.

## 9. ThreadLocal và nguy cơ giữ tham chiếu lâu

ThreadLocal có thể giữ bất kỳ object nào. Nếu value tham chiếu đến object graph lớn, worker thread có thể gián tiếp giữ hàng nghìn object.

Ví dụ một RequestContext giữ:

- HTTP request và response.
- Session hoặc security principal.
- Entity graph được tải từ database.
- Buffer lớn hoặc payload.
- Class được định nghĩa bởi plugin/application loader.
- Callback, lambda hoặc service object.

Nếu worker sống lâu và không remove value, toàn bộ graph có thể tiếp tục reachable.

### 9.1. Đường tham chiếu giữ object

~~~mermaid
flowchart TD
    R["GC root: worker thread trong pool"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E --> V["RequestContext value"]
    V --> Q["Request / session / entity graph"]
    V --> C["Class của ứng dụng hoặc plugin"]
    C --> L["Class loader"]
~~~

Nếu value được giữ bởi ThreadLocalMap của một worker sống lâu, GC không thể thu hồi object graph chỉ vì request đã hoàn tất.

### 9.2. Class loader leak

Trong application server hoặc môi trường plugin, một thread thuộc container có thể sống lâu hơn web application. Nếu ThreadLocal value là instance do application class loader định nghĩa, đường tham chiếu có thể giữ loader cũ:

~~~text
Container worker thread
  -> ThreadLocalMap
    -> Entry.value
      -> Web application object
        -> Class
          -> Application class loader
~~~

Sau khi undeploy, class loader cũ vẫn reachable. Hậu quả có thể là Metaspace tăng qua nhiều lần redeploy hoặc cảnh báo class loader leak.

Giải pháp là xóa value trên đúng worker thread trong quá trình xử lý task và dừng/cleanup các thread thuộc ứng dụng khi undeploy. Không chỉ xóa static ThreadLocal field; cần xóa value khỏi map của từng thread đã sử dụng nó.

### 9.3. Rủi ro dữ liệu giữa các request

Nếu một worker không xóa context, request tiếp theo có thể nhìn thấy user, tenant hoặc security context trước đó. Đây không chỉ là lỗi log mà có thể trở thành lỗi phân quyền hoặc rò rỉ dữ liệu giữa người dùng.

Các biện pháp cần có:

- Luôn cài context mới trước khi xử lý task.
- Luôn remove hoặc restore trong finally.
- Không giả định worker mới cho mỗi request.
- Không dùng InheritableThreadLocal để truyền context qua pool.
- Chỉ lưu dữ liệu tối thiểu, ưu tiên immutable value.
- Không giữ request/response/session lâu hơn thời gian xử lý.
- Kiểm thử trường hợp task ném exception và task bị cancel.

## 10. Mẫu quản lý ThreadLocal an toàn

Một holder nên giới hạn quyền truy cập và cung cấp API scope thay vì để nhiều nơi tự set/remove.

~~~java
public final class RequestContexts {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContexts() {
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static Scope open(RequestContext next) {
        RequestContext previous = CURRENT.get();
        CURRENT.set(next);

        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    public static void clear() {
        CURRENT.remove();
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
~~~

Sử dụng trong request handler:

~~~java
void handle(Request request) {
    RequestContext context =
            new RequestContext(request.id(), request.tenantId());

    try (RequestContexts.Scope ignored =
                 RequestContexts.open(context)) {
        service.process(request);
    }
}
~~~

Nếu process ném exception, scope vẫn được đóng. Nếu có scope lồng nhau, context trước đó được khôi phục.

Một số lưu ý thiết kế:

- Không expose trực tiếp ThreadLocal để caller tự thao tác.
- Không dùng ThreadLocal làm nơi truyền mọi dependency.
- Không lưu object lớn nếu chỉ cần một vài trường nhỏ.
- Không lưu mutable object được chia sẻ giữa thread nếu chưa có đồng bộ.
- Cung cấp cleanup ở boundary của task, request hoặc transaction.
- Với context propagation, capture giá trị và cài lại trên thread đích.

## 11. Chẩn đoán ThreadLocal giữ tham chiếu

### 11.1. Heap dump và Path to GC Roots

Khi nghi ngờ object hoặc class loader bị giữ bởi ThreadLocal, tạo heap dump trên HotSpot:

~~~bash
jcmd <pid> GC.heap_dump heap.hprof
~~~

Mở dump bằng Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

1. Tìm object nghi ngờ, chẳng hạn RequestContext, session hoặc class loader.
2. Chọn Path to GC Roots để tìm đường tham chiếu mạnh.
3. Kiểm tra đường đi qua Thread, ThreadLocalMap, Entry và value.
4. Xác định worker thread nào còn giữ object.
5. Kiểm tra object value có giữ thêm request, class hoặc loader nào không.
6. So sánh nhiều heap dump nếu cần xác định object có tồn tại qua nhiều chu kỳ xử lý hay không.

Heap dump cho biết object còn sống tại thời điểm dump. Nó không ghi lại mọi object đã được tạo rồi thu hồi trước đó.

### 11.2. Thread dump

Lấy thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dump giúp xác định worker nào đang sống, đang chạy task gì, đang chờ hay bị block. Tuy nhiên, thread dump thông thường không liệt kê đầy đủ value bên trong từng ThreadLocalMap. Dùng heap dump để xác định retention path cụ thể.

### 11.3. JFR và allocation profile

JFR có thể cho biết class nào được cấp phát nhiều và call path tạo object. Ví dụ:

~~~bash
jcmd <pid> JFR.start name=threadlocal-study settings=profile duration=60s filename=threadlocal-study.jfr
jfr summary threadlocal-study.jfr
~~~

Nếu recording có allocation events, xem các class và stack trace liên quan đến context object. JFR allocation sampling hỗ trợ tìm nguồn tạo object; nó không tự chứng minh object đang bị giữ bởi ThreadLocal. Dùng heap dump để kiểm tra retention path.

### 11.4. Quan sát bằng mã ứng dụng

Có thể log việc cài và dọn context tại boundary:

~~~java
try {
    CURRENT.set(context);
    process();
} finally {
    CURRENT.remove();
    logger.debug("Request context cleared on {}",
            Thread.currentThread().getName());
}
~~~

Không log toàn bộ context nếu nó chứa thông tin nhạy cảm. Chỉ ghi request ID đã được xử lý theo chính sách log và tên worker khi cần chẩn đoán.

## 12. Bài thực hành: tái hiện và sửa lỗi trên thread pool

Mục tiêu là chứng minh thread pool tái sử dụng worker và ThreadLocal value không tự gắn với task.

### Bước 1: Tạo một executor chỉ có một worker

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
~~~

Một worker duy nhất giúp hai task chắc chắn chạy lần lượt trên cùng worker thread.

### Bước 2: Tạo ThreadLocal và task đầu tiên

~~~java
private static final ThreadLocal<String> CONTEXT =
        new ThreadLocal<>();

executor.submit(() -> {
    CONTEXT.set("request-A");
    System.out.println("Task A: " + CONTEXT.get());
}).get();
~~~

Task A đặt context nhưng cố ý không remove.

### Bước 3: Chạy task thứ hai

~~~java
executor.submit(() -> {
    System.out.println("Task B before set: " + CONTEXT.get());
}).get();
~~~

Vì executor có một worker được tái sử dụng, task B có thể đọc được "request-A". Đây là lỗi phạm vi dữ liệu: value gắn với worker chứ không tự kết thúc cùng task A.

### Bước 4: Sửa bằng finally

~~~java
executor.submit(() -> {
    CONTEXT.set("request-C");
    try {
        System.out.println("Task C: " + CONTEXT.get());
    } finally {
        CONTEXT.remove();
    }
}).get();
~~~

Chạy task tiếp theo và xác nhận get trả null nếu không có initialValue.

### Bước 5: Kiểm thử đường exception

Cho task ném exception sau khi set context. Đảm bảo remove nằm trong finally và task tiếp theo không đọc được value cũ.

### Bước 6: Kiểm thử scope lồng nhau

Cài context ngoài, mở scope trong với context khác, đóng scope trong và xác nhận context ngoài được khôi phục. Sau khi đóng scope ngoài, xác nhận ThreadLocal không còn value.

### Bước 7: Đóng executor

~~~java
executor.shutdown();
if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

Trong chương trình thực tế, xử lý InterruptedException và khôi phục interrupt status. Không để executor test tiếp tục sống sau khi bài thực hành kết thúc.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| ThreadLocal là biến local của method | Value gắn với thread và có thể tồn tại qua nhiều method/task |
| Request kết thúc thì ThreadLocal tự xóa | Worker trong pool vẫn sống; ứng dụng phải remove hoặc restore |
| Weak key nghĩa là value cũng yếu | Entry thường giữ value bằng strong reference |
| remove trên thread bất kỳ xóa được value | remove chỉ xóa entry trên thread hiện tại |
| InheritableThreadLocal truyền context mỗi lần submit task | Nó truyền value khi tạo thread con |
| ThreadLocal tự truyền sang CompletableFuture | Async stage có thể chạy trên thread khác; phải truyền context có chủ đích |
| set(null) tương đương remove | remove xóa entry; set(null) vẫn có thể để lại entry |
| ThreadLocal làm object thread-safe | Nó tách nơi lưu value, không bảo vệ object bị chia sẻ |
| Virtual thread không thể giữ memory leak | Virtual thread sống lâu vẫn giữ value; nhiều thread có thể cùng giữ context lớn |
| Heap dump cho biết mọi allocation đã xảy ra | Heap dump chỉ thể hiện object còn sống tại thời điểm dump |

## 14. Checklist trước khi dùng ThreadLocal

- Dữ liệu có thật sự gắn với thread hay có thể truyền tường minh bằng tham số?
- Ai sở hữu ThreadLocal key và ai chịu trách nhiệm cleanup value?
- Value có được remove/restore trong finally trên đúng thread không?
- Có scope lồng nhau cần khôi phục context trước đó không?
- Worker có được tái sử dụng bởi thread pool không?
- Có task bất đồng bộ hoặc CompletableFuture chạy trên thread khác không?
- Có dùng InheritableThreadLocal trong executor hoặc server không?
- Value có giữ request, session, entity graph, buffer hoặc class loader không?
- Dữ liệu có nhạy cảm và có nguy cơ rò rỉ giữa các request không?
- Với virtual thread, số lượng thread đồng thời và kích thước context có phù hợp không?
- Có thể dùng ScopedValue cho context bất biến có phạm vi rõ ràng không?
- Có heap dump/JFR hoặc test tái hiện nếu nghi ngờ tham chiếu bị giữ lâu không?

## Ghi nhớ

ThreadLocal lưu value riêng theo thread, không theo request hoặc task. Điều này phù hợp với context có phạm vi thread rõ ràng nhưng nguy hiểm khi worker được tái sử dụng. Hãy set context ở boundary của task và remove hoặc restore trong finally trên chính worker đã sử dụng nó. ThreadLocalMap trong OpenJDK dùng weak key nhưng value vẫn được giữ mạnh, nên stale entry có thể giữ object graph lâu hơn mong muốn. InheritableThreadLocal truyền dữ liệu khi tạo thread, không phải mỗi lần submit task; nó cần được cân nhắc kỹ với thread pool. ThreadLocal không tự truyền qua executor hoặc CompletableFuture. Với context bất biến có phạm vi giới hạn, cân nhắc ScopedValue trên JDK hỗ trợ. Khi điều tra leak, dùng heap dump và Path to GC Roots để tìm đường từ worker thread qua ThreadLocalMap đến value; kết hợp thread dump và JFR để xác định worker và call path liên quan.

