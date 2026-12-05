# Phân biệt dữ liệu lớp được chia sẻ với trạng thái đối tượng ứng dụng

## 1. Vì sao cần phân biệt dữ liệu lớp và trạng thái đối tượng?

Trong ứng dụng Java, nhiều object có thể được tạo từ cùng một class. Một số thông tin mô tả cấu trúc và hành vi của class do JVM quản lý; một số dữ liệu thuộc về từng instance; một số object lại được nhiều instance hoặc nhiều thread cùng tham chiếu.

Nếu gộp các khái niệm này thành một loại “bộ nhớ dùng chung”, thiết kế dễ gặp lỗi:

- Đặt dữ liệu theo request hoặc người dùng vào static field khiến các request ghi đè trạng thái của nhau.
- Tưởng instance field luôn riêng tư dù nhiều thread đang giữ reference tới cùng object.
- Tưởng static final đồng nghĩa object bất biến và an toàn luồng.
- Nhầm class metadata với static application state.
- Nhầm Class Data Sharing (CDS) giữa các JVM process với việc các process dùng chung mutable static field.
- Giữ class loader trong cache toàn cục khiến class và plugin không thể được unload.

Bài thuộc chương **JVM và hiệu năng** của module **JAVA_VERSION_JAVA5**. Trọng tâm là phân biệt class metadata, static state, instance state và object được chia sẻ qua reference; hiểu class loader identity, class initialization, Java Memory Model, memory footprint và các hệ quả khi đo hiệu năng. Những nguyên tắc của Java 5 vẫn áp dụng trong Java hiện đại; chi tiết phụ thuộc HotSpot/JDK hoặc API bổ sung được ghi rõ, không coi implementation detail là cam kết của Java SE.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Phạm vi sở hữu | Ví dụ |
|---|---|---|
| Class metadata | Một định nghĩa class trong JVM | Tên lớp, method/field metadata, runtime constant pool |
| Static class state | Một runtime Class do một defining class loader tạo ra | Bộ đếm static, cấu hình cấp class, cache static |
| Instance state | Một object cụ thể | id, status, balance của một Order |
| Shared object state | Một object được nhiều reference cùng trỏ tới | Cache, registry, connection pool, singleton |

Class metadata mô tả cấu trúc và hành vi của lớp. Static field là dữ liệu cấp class, nhưng không phải toàn bộ metadata. Instance field là dữ liệu của một object. Một object có thể được nhiều nơi cùng tham chiếu nên trạng thái bên trong nó có thể trở thành shared state dù field chứa reference nằm trong một instance khác.

Ví dụ, hai OrderService instance có thể có hai bộ field riêng, nhưng nếu cả hai cùng giữ reference tới một Map static thì nội dung map là dữ liệu chia sẻ.

## 3. Mô hình bộ nhớ ở mức khái niệm

JVM Specification mô tả các vùng dữ liệu runtime với mục đích và phạm vi khác nhau:

~~~text
JVM process
|
+-- Vùng dữ liệu theo class / method area (khái niệm)
|     +-- Cấu trúc runtime của class/interface
|     +-- Runtime constant pool
|     +-- Dữ liệu method và constructor
|
+-- Heap (được chia sẻ giữa các thread trong JVM)
|     +-- Object A: instance fields
|     +-- Object B: instance fields
|     +-- Static references / Class mirror theo implementation
|     +-- Shared cache, collection, service objects
|
+-- Thread 1 stack                 Thread 2 stack
|     +-- Stack frames                   +-- Stack frames
|     +-- Local references               +-- Local references
|             |                                  |
|             +-----------+----------------------+
|                         v
|                  Shared object
~~~

Đây là mô hình khái niệm, không phải sơ đồ địa chỉ bộ nhớ bắt buộc. JVM Specification quy định các vùng dữ liệu và semantics; nó không bắt buộc mọi JVM phải lưu từng loại field ở một địa chỉ hoặc layout cụ thể.

Trong HotSpot hiện đại, class metadata thường được lưu trong Metaspace; object và array được cấp phát trên heap; java.lang.Class mirror là object trên heap. Cách bố trí static field và chi tiết nội bộ khác có thể thay đổi theo implementation/version. Không viết code dựa vào giả định rằng static field luôn nằm trong Metaspace hoặc mọi object có cùng kích thước header.

## 4. Class metadata chứa những gì?

Class metadata là thông tin JVM cần để liên kết, xác minh và thực thi class. Có thể gồm:

- Tên và modifier của class/interface.
- Quan hệ superclass và interfaces.
- Mô tả field: tên, descriptor, modifier.
- Mô tả method/constructor và bytecode liên quan.
- Runtime constant pool và symbolic references.
- Annotation metadata theo class file.
- Thông tin phục vụ verification, linking và dispatch.

Class metadata thuộc về một định nghĩa class cụ thể trong runtime. Hai class có cùng binary name nhưng do hai class loader khác nhau định nghĩa không nhất thiết là cùng một class.

Metadata không phải nơi lưu toàn bộ dữ liệu nghiệp vụ của từng instance. Ví dụ, giá trị Order.status của từng order thuộc object state; thông tin “class Order có field tên status với kiểu String” thuộc metadata của class.

## 5. Static field là class state, không phải instance state

Một static field được truy cập thông qua class và được chia sẻ giữa các instance của cùng một runtime class:

~~~java
public final class RequestCounter {

    private static long totalRequests;

    private long requestsHandledByThisInstance;

    public void recordRequest() {
        totalRequests++;
        requestsHandledByThisInstance++;
    }

    public static long getTotalRequests() {
        return totalRequests;
    }

    public long getLocalCount() {
        return requestsHandledByThisInstance;
    }
}
~~~

Nếu tạo hai instance a và b:

- Field requestsHandledByThisInstance của a và b là hai field độc lập.
- totalRequests là một static field của runtime class RequestCounter; cả hai instance cùng truy cập một biến đó.

Static field thích hợp cho dữ liệu thực sự có phạm vi class, chẳng hạn hằng số, registry có lifecycle rõ, hoặc cấu hình bất biến dùng chung. Không dùng static chỉ để tránh truyền dependency hoặc để “tiết kiệm object” khi dữ liệu thực chất thuộc từng request/user/session.

## 6. Static field được chia sẻ trong phạm vi nào?

Static field không phải biến toàn cục của mọi JVM. Nó gắn với một định nghĩa class được tạo bởi một defining class loader trong một JVM.

Giả sử hai class loader độc lập cùng định nghĩa com.example.PluginConfig:

~~~text
JVM
|
+-- Loader A
|     +-- Class com.example.PluginConfig
|            +-- static cache A
|
+-- Loader B
      +-- Class com.example.PluginConfig
             +-- static cache B
~~~

Hai class có cùng tên nhưng khác defining loader, do đó có static state riêng và class identity riêng. Một instance của class do Loader A định nghĩa không thể được coi là instance của class cùng tên do Loader B định nghĩa.

Điều này quan trọng trong plugin system, application server, hot deployment, scripting engine và môi trường có nhiều module/class loader. Không giả định “một tên class tương ứng đúng một static field trong toàn process”.

## 7. Instance field thuộc từng object

Instance field là phần trạng thái gắn với một instance cụ thể:

~~~java
public final class ShoppingCart {

    private final String ownerId;
    private int itemCount;

    public ShoppingCart(String ownerId) {
        this.ownerId = ownerId;
    }

    public void addItem() {
        itemCount++;
    }

    public String getOwnerId() {
        return ownerId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Mỗi lần gọi new ShoppingCart(...) tạo một object với trạng thái instance riêng. ownerId và itemCount của cart A không phải cùng field storage với cart B.

Tuy nhiên, “instance field” không đồng nghĩa “chỉ một thread có thể truy cập”. Nếu object bị chia sẻ qua reference, nhiều thread có thể cùng đọc hoặc ghi instance field đó. Phạm vi sở hữu theo object và quyền truy cập theo thread là hai vấn đề khác nhau.

## 8. Reference riêng không đảm bảo object đích riêng

Một field reference có thể nằm trong từng instance nhưng trỏ tới cùng object:

~~~java
public final class Service {

    private final SharedCache cache;

    public Service(SharedCache cache) {
        this.cache = cache;
    }
}
~~~

Hai Service object có thể có hai field cache riêng về mặt vị trí field, nhưng cả hai cùng trỏ tới một SharedCache.

~~~text
Service A ----+
              |
              v
          SharedCache
              ^
              |
Service B ----+
~~~

Vì vậy, khi phân tích thread safety và memory footprint, hãy xem cả object graph: field nào chứa reference, reference nào trỏ tới object dùng chung và object đó có mutable hay không.

Không kết luận một object độc lập chỉ từ việc nó được tạo bằng new ở một nơi. Sau khi truyền reference qua constructor, setter, collection hoặc message queue, object có thể được nhiều thành phần cùng sử dụng.

## 9. Static final không tự làm object bất biến

static final chỉ ngăn gán lại biến reference sau khi đã khởi tạo. Nó không tự làm object được tham chiếu trở thành immutable:

~~~java
public final class SharedSettings {

    public static final Map<String, String> VALUES =
        new HashMap<String, String>();

    private SharedSettings() {
    }
}
~~~

Code khác vẫn có thể gọi VALUES.put(...). Reference là final nhưng nội dung map mutable và được chia sẻ.

Để chia sẻ dữ liệu an toàn, ưu tiên object bất biến:

- Field private và final.
- Không cung cấp setter thay đổi trạng thái.
- Không để lộ mutable collection hoặc array nội bộ.
- Defensive copy khi nhận/trả dữ liệu mutable.
- Constructor không để this escape trước khi hoàn tất.

Collections.unmodifiableMap() tạo view không cho caller sửa qua view đó, nhưng nếu code khác vẫn giữ reference tới map nền thì map nền vẫn có thể thay đổi. Đây không phải deep immutability.

Trên Java 10+, Map.copyOf() tạo unmodifiable copy theo API hiện đại; đây là API mới hơn, không dùng trong code phải chạy trên Java 5. Dù dùng cách nào, cần nhớ copy thường là shallow: object mutable nằm trong map vẫn có thể bị thay đổi.

## 10. Hằng số compile-time và constant inlining

Một biến static final primitive hoặc String được khởi tạo bằng constant expression có thể là constant variable theo Java Language Specification. Compiler có thể nhúng giá trị vào bytecode của lớp client khi biên dịch.

Ví dụ:

~~~java
public final class ProtocolDefaults {
    public static final int DEFAULT_PORT = 8443;
    public static final String SCHEME = "https";

    private ProtocolDefaults() {
    }
}
~~~

Nếu thư viện thay đổi DEFAULT_PORT rồi phát hành phiên bản mới, client đã biên dịch trước đó có thể vẫn chứa giá trị cũ cho tới khi được biên dịch lại. Đây là khác biệt giữa constant variable và static field thông thường.

Không dùng public compile-time constant cho giá trị cấu hình cần thay đổi độc lập với việc biên dịch client. Với cấu hình runtime, dùng configuration object/service có lifecycle rõ.

Một static final SomeObject không phải constant variable theo nghĩa này chỉ vì reference là final; object đó cũng không tự trở nên immutable.

## 11. Class initialization và thời điểm static state được tạo

JVM khởi tạo class trước khi class được sử dụng lần đầu theo các điều kiện active use của Java. Static field initializer và static initializer block chạy trong quá trình class initialization.

Ví dụ:

~~~java
public final class ApplicationRegistry {

    private static final Map<String, String> SERVICES;

    static {
        Map<String, String> services =
            new HashMap<String, String>();

        services.put("catalog", "CatalogService");
        services.put("billing", "BillingService");

        SERVICES = Collections.unmodifiableMap(services);
    }

    private ApplicationRegistry() {
    }

    public static String find(String name) {
        return SERVICES.get(name);
    }
}
~~~

Class initialization được đồng bộ bởi JVM. Các thread khác không quan sát class ở trạng thái đã khởi tạo thành công trước khi quá trình khởi tạo hoàn tất. Nếu static initialization thất bại, class có thể rơi vào trạng thái erroneous và các lần sử dụng sau có thể tiếp tục thất bại.

Không thực hiện I/O mạng dài, gọi service bên ngoài hoặc chờ vô hạn trong static initializer. Việc đó có thể làm thread đầu tiên sử dụng class bị chặn và tạo dependency cycle giữa các class.

## 12. Class initialization và safe publication

Quy tắc class initialization cung cấp một điểm đồng bộ quan trọng: các giá trị static được thiết lập trong quá trình khởi tạo class được công bố an toàn cho thread sử dụng class sau khi initialization hoàn tất.

Initialization-on-demand holder idiom dùng cơ chế này để tạo singleton lazy:

~~~java
public final class MetricsRegistry {

    private MetricsRegistry() {
    }

    private static class Holder {
        private static final MetricsRegistry INSTANCE =
            new MetricsRegistry();
    }

    public static MetricsRegistry getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder class chỉ được khởi tạo khi getInstance() được gọi lần đầu. Cách này dùng được từ Java 5 và không cần double-checked locking.

Safe publication không làm mọi thao tác trên object singleton trở nên thread-safe. Nếu MetricsRegistry có mutable map hoặc counter, các thao tác cập nhật vẫn cần concurrency control phù hợp.

Không dùng từ “singleton” để suy ra “bất biến”, “không có race” hoặc “một instance trên toàn JVM”. Class loader khác có thể tạo một định nghĩa class khác và một singleton khác.

## 13. Instance state có thể được công bố an toàn hoặc không an toàn

Một object được tạo trong constructor rồi truyền cho thread khác cần được công bố đúng cách. Nếu reference escape trước khi constructor hoàn tất, thread khác có thể quan sát trạng thái chưa hoàn chỉnh.

Ví dụ không nên làm:

~~~java
public final class Listener {

    private int limit;

    public Listener(EventBus bus) {
        bus.register(this);
        limit = 100;
    }
}
~~~

Nếu register(this) làm object có thể được thread khác gọi ngay, listener đã escape trước khi limit được gán.

Cách an toàn hơn là khởi tạo đầy đủ trước rồi mới đăng ký:

~~~java
public final class Listener {

    private final int limit;

    public Listener() {
        limit = 100;
    }

    public void register(EventBus bus) {
        bus.register(this);
    }
}
~~~

Final field có semantics đặc biệt trong Java Memory Model nếu object được xây dựng đúng và this không escape trong constructor. Tuy nhiên, final field không bảo vệ mutable object được tham chiếu nếu object đó bị chia sẻ và thay đổi đồng thời.

## 14. Shared state và Java Memory Model

Static field và object được chia sẻ có thể được nhiều thread truy cập. Nếu có ghi/đọc đồng thời mà không có quan hệ happens-before phù hợp, chương trình có thể có data race.

Ví dụ:

~~~java
public final class UnsafeCounter {

    private static int count;

    public static void increment() {
        count++;
    }

    public static int get() {
        return count;
    }
}
~~~

count++ không phải một thao tác nguyên tử đơn lẻ; nó gồm đọc, cộng và ghi. Nhiều thread có thể ghi đè kết quả của nhau. Không có synchronization hoặc volatile thích hợp, thread cũng không có bảo đảm visibility theo ý định của chương trình.

Các cách xử lý phổ biến:

- Dùng synchronized để bảo vệ invariant và thao tác kết hợp.
- Dùng AtomicInteger/AtomicLong cho cập nhật nguyên tử đơn giản.
- Dùng lock từ java.util.concurrent.locks khi cần khả năng điều khiển lock cụ thể.
- Dùng immutable state và công bố an toàn.
- Dùng concurrent collections cho các thao tác mà collection đó bảo đảm.

Chọn cơ chế theo invariant cần bảo vệ. Chỉ thêm volatile không làm count++ trở thành atomic.

## 15. Static synchronized và instance synchronized khóa khác nhau

Một synchronized instance method khóa monitor của this. Một static synchronized method khóa monitor của đối tượng Class tương ứng.

~~~java
public final class Account {

    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public static synchronized void refreshSharedPolicy() {
        // Khóa Account.class
    }
}
~~~

Hai thread gọi deposit() trên cùng một Account sẽ cạnh tranh cùng monitor của instance đó. Hai thread gọi deposit() trên hai instance khác nhau không tự động khóa lẫn nhau.

refreshSharedPolicy() dùng monitor của Account.class; nó không tự động khóa các instance Account. Do đó, static synchronized và instance synchronized không phải một lock chung.

Nếu static policy và instance state cần thay đổi nhất quán cùng nhau, thiết kế một lock/invariant rõ ràng thay vì giả định hai loại synchronized phối hợp tự động.

## 16. Shared object không đồng nghĩa static object

Một object có thể được chia sẻ mà không có static field. Các đường chia sẻ thường gặp:

- Một object được truyền vào constructor của nhiều service.
- Một object được đặt trong dependency injection singleton scope.
- Một object được đưa vào concurrent collection.
- Một object được gửi qua executor task hoặc callback.
- Một object được giữ trong thread-safe registry.
- Một object được capture trong lambda/anonymous inner class rồi nhiều thread cùng dùng.

Ngược lại, một static field có thể trỏ tới object immutable không cần lock cho thao tác đọc. Vấn đề không phải từ khóa static đơn lẻ mà là object có mutable hay không, có bao nhiêu thread truy cập và có quy tắc publication/coordination nào.

Phân tích shared state bằng reference graph và ownership thường chính xác hơn chỉ tìm từ khóa static trong source.

## 17. ThreadLocal là trạng thái theo thread, không phải trạng thái theo request

ThreadLocal tạo giá trị riêng cho từng thread. Nó có thể hữu ích cho context gắn với thread, nhưng không tự động phù hợp với request lifecycle trong ứng dụng dùng thread pool.

Nếu một thread xử lý request A rồi được tái sử dụng cho request B, giá trị ThreadLocal có thể còn tồn tại nếu code không xóa. Điều đó có thể làm rò rỉ identity, tenant hoặc transaction context giữa các request.

Quy tắc:

- Chỉ dùng khi semantics thật sự là per-thread.
- Đặt giá trị trong phạm vi có kiểm soát.
- Gọi remove() trong finally khi công việc kết thúc.
- Không dùng ThreadLocal để truyền context qua asynchronous boundary sang thread khác.
- Với framework hiện đại, cân nhắc context propagation được framework hỗ trợ.

ThreadLocal không phải static state chung cho mọi thread, nhưng map nội bộ của ThreadLocal được gắn với từng thread và giá trị vẫn có thể giữ object lâu hơn mong đợi.

## 18. Class Data Sharing (CDS) không phải shared static state

HotSpot có tính năng Class Data Sharing (CDS) để lưu trữ một số dữ liệu class trong archive và cho phép JVM process khác dùng lại dữ liệu đã archive theo cơ chế của runtime. AppCDS mở rộng khả năng archive cho class ứng dụng trong các JDK phù hợp.

CDS nhằm giảm thời gian khởi động và/hoặc footprint của một số dữ liệu class. Nó không biến static mutable field của ứng dụng thành một biến được nhiều JVM process cùng cập nhật.

Cần phân biệt:

| Khái niệm | Chia sẻ cái gì? |
|---|---|
| Static field | Giá trị gắn với runtime class trong một JVM và defining class loader |
| Shared object trong heap | Object được nhiều thread/reference trong JVM truy cập |
| CDS archive | Dữ liệu class đã archive, được runtime chia sẻ theo cơ chế CDS |
| IPC/shared memory | Dữ liệu giữa các process qua cơ chế hệ điều hành hoặc dịch vụ riêng |

Một số JDK hỗ trợ archived heap objects trong CDS; chi tiết và giới hạn phụ thuộc release. Không suy luận rằng mọi static field hoặc object mutable của ứng dụng đều được chia sẻ liên process.

CDS/AppCDS là tối ưu triển khai/runtime, không phải cơ chế đồng bộ dữ liệu nghiệp vụ giữa các instance service.

## 19. Class metadata, heap và Metaspace

Trong HotSpot hiện đại, Metaspace dùng native memory để quản lý class metadata. Heap chứa object và array của ứng dụng. Tuy nhiên, tên method area trong JVM Specification là vùng logic, không phải yêu cầu implementation phải có một vùng vật lý tên như vậy.

Các lưu ý:

- Không đo Metaspace bằng heap usage.
- Không cho rằng tăng -Xmx giải quyết được mọi lỗi thiếu native memory.
- Class loader có thể giữ class metadata sống lâu hơn mong muốn.
- Static field giữ reference tới object heap có thể giữ object graph sống.
- Class unloading phụ thuộc class loader đủ điều kiện unload và runtime behavior.

PermGen là cơ chế cũ của HotSpot trước Java 8 và không nên dùng làm mô hình cho JDK hiện đại. Với JVM hiện đại, quan sát Metaspace và native memory theo công cụ/runtime đang dùng.

## 20. Static cache có thể giữ object graph và class loader sống lâu

Một static map có thể giữ reference tới hàng nghìn object. Nếu một value hoặc key trỏ tới class, callback hoặc object thuộc plugin class loader, cache đó có thể giữ cả loader sống và ngăn class unloading.

Ví dụ rủi ro:

~~~java
public final class GlobalRegistry {

    private static final Map<ClassLoader, Object> CACHE =
        new HashMap<ClassLoader, Object>();

    public static void register(
            ClassLoader loader,
            Object pluginState) {
        CACHE.put(loader, pluginState);
    }
}
~~~

Nếu không có cơ chế unregister, map static có thể giữ loader và plugin state vô thời hạn. Khi plugin undeploy, các class vẫn không đủ điều kiện unload vì còn strong reference.

Giải pháp cần theo lifecycle:

- Unregister khi plugin/service dừng.
- Xóa entry và reference tới object graph.
- Tránh cache toàn cục không có eviction hoặc giới hạn.
- Dùng weak reference khi semantics thực sự phù hợp, nhưng hiểu rõ queue/reference cleanup.
- Theo dõi class loader count và Metaspace khi redeploy lặp lại.

WeakHashMap không phải giải pháp tự động cho mọi cache; nếu value trỏ ngược về key hoặc giữ loader qua object graph, key vẫn có thể sống. Thiết kế ownership rõ ràng vẫn quan trọng hơn chọn một collection weak theo cảm tính.

## 21. Phân tích memory footprint đúng phạm vi

Khi tìm nguyên nhân tăng bộ nhớ, tách các nhóm:

| Nguồn bộ nhớ | Câu hỏi cần trả lời | Công cụ/góc nhìn |
|---|---|---|
| Instance objects | Có quá nhiều instance hoặc object graph quá lớn? | Heap dump, histogram |
| Static reachable objects | Cache/static registry giữ những object nào? | Heap dump, GC roots |
| Class metadata | Có nhiều class hoặc class loader không được unload? | Metaspace metrics, class loading metrics |
| Thread stacks | Có quá nhiều thread hoặc stack lớn? | Thread count, native memory |
| Direct/native memory | Có direct buffer hoặc native allocation tăng? | Buffer pool metrics, Native Memory Tracking khi bật |
| Code cache | JIT compiled code chiếm bao nhiêu? | JVM runtime metrics |
| Shared archive | CDS có được sử dụng và lợi ích ra sao? | Startup/runtime diagnostics của JDK |

Heap dump giúp lần theo object graph và GC roots; histogram cho biết loại object nào chiếm số lượng lớn. Class loading/unloading và Metaspace metrics giúp điều tra metadata. Không kết luận “static gây leak” chỉ từ việc heap tăng; phải tìm strong reference path giữ object sống.

## 22. Đo hiệu năng: tránh benchmark nhầm class state và instance state

So sánh static field với instance field bằng một vòng lặp đơn giản dễ dẫn tới kết luận sai vì JIT có thể inline, constant-fold, eliminate allocation hoặc tối ưu cả phép đo.

Khi benchmark:

- Dùng workload đại diện và dữ liệu không bị compiler loại bỏ.
- Đo nhiều lần, warm up JVM và xem phân phối kết quả.
- Tách chi phí allocation khỏi chi phí truy cập field.
- Kiểm tra contention nếu nhiều thread cùng cập nhật shared state.
- Đo allocation rate, GC, throughput và p95/p99 latency.
- Dùng JMH cho microbenchmark thay vì tự viết timing loop.
- Dùng profiler/JFR để xác định hot path thực tế.

Không khẳng định static field luôn nhanh hơn instance field hoặc ngược lại. Tối ưu hóa phụ thuộc object layout, access pattern, cache locality, escape analysis, JIT và contention.

## 23. Thiết kế dữ liệu theo phạm vi sở hữu

Một quy tắc thực tế:

| Loại dữ liệu | Nơi phù hợp |
|---|---|
| Hằng số bất biến của class | static final |
| Cấu hình dùng chung, bất biến | Immutable static/configuration object được công bố an toàn |
| Trạng thái của một entity/request | Instance hoặc object context riêng |
| Cache dùng chung | Component có ownership, concurrency policy và eviction rõ |
| Dữ liệu giữa các JVM process | Database, message broker, distributed cache hoặc IPC |
| Dữ liệu gắn với thread | ThreadLocal có cleanup rõ, chỉ khi semantics phù hợp |

Đặt dữ liệu gần owner thực sự của nó. Trạng thái theo request không nên đặt trong static field; dữ liệu dùng chung không nên bị nhân bản không cần thiết trong mọi instance; dữ liệu liên process không nên giả định static field có thể chia sẻ.

Nếu scope không rõ, hãy trả lời ba câu hỏi: ai sở hữu dữ liệu, ai có thể đọc/ghi, và khi nào dữ liệu phải hết hiệu lực?

## 24. Ví dụ tổng hợp: tách immutable class configuration và instance state

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public final class OrderPolicy {

    private static final Map<String, Integer> LIMITS;

    static {
        Map<String, Integer> values =
            new HashMap<String, Integer>();

        values.put("standard", Integer.valueOf(20));
        values.put("priority", Integer.valueOf(100));

        LIMITS = Collections.unmodifiableMap(values);
    }

    private final String orderId;
    private final String tier;
    private int acceptedItems;

    public OrderPolicy(String orderId, String tier) {
        if (orderId == null || tier == null) {
            throw new IllegalArgumentException("Missing order data");
        }

        this.orderId = orderId;
        this.tier = tier;
    }

    public synchronized boolean acceptItem() {
        Integer configuredLimit = LIMITS.get(tier);

        if (configuredLimit == null
                || acceptedItems >= configuredLimit.intValue()) {
            return false;
        }

        acceptedItems++;
        return true;
    }

    public String getOrderId() {
        return orderId;
    }

    public synchronized int getAcceptedItems() {
        return acceptedItems;
    }
}
~~~

Trong ví dụ:

- LIMITS là dữ liệu cấu hình cấp class, được khởi tạo một lần cho runtime class và chỉ công bố view không sửa được.
- orderId, tier và acceptedItems là trạng thái từng instance.
- acceptedItems mutable nên các thao tác đọc/ghi liên quan được đồng bộ trên cùng instance.
- Hai OrderPolicy object có bộ đếm riêng nhưng dùng chung map policy.
- Map unmodifiable không có nghĩa mọi object trong map đều immutable; ví dụ này an toàn hơn vì value là Integer immutable.

Nếu cấu hình cần reload runtime, không sửa map chia sẻ tùy tiện. Có thể thay thế một immutable snapshot qua volatile reference hoặc cơ chế quản lý cấu hình có đồng bộ, sau đó xác định rõ các request đang chạy dùng snapshot cũ hay mới.

## 25. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đưa request state vào static field | Request/user ghi đè trạng thái nhau | Dùng instance hoặc request context |
| Nghĩ static là global giữa các JVM | Sai mô hình chia sẻ | Static chỉ thuộc runtime class trong một JVM |
| Nghĩ instance field luôn riêng thread | Race khi object bị chia sẻ | Xác định owner và concurrency policy |
| Nghĩ static final làm object immutable | Mutable object vẫn bị thay đổi | Dùng immutable object/defensive copy |
| Nghĩ class metadata là static application data | Nhầm vùng dữ liệu và semantics | Tách metadata khỏi static field |
| Nhầm CDS với shared static state | Sai kỳ vọng chia sẻ liên process | Dùng IPC/distributed storage cho dữ liệu giữa process |
| Nghĩ class name quyết định class identity | Xung đột giữa class loader | Xét cả defining loader |
| Cache static không có lifecycle | Giữ object graph và class loader sống | Evict/unregister theo lifecycle |
| Dùng ThreadLocal mà không remove | Rò rỉ context qua thread pool | Cleanup trong finally |
| Dùng volatile thay cho atomic compound update | Lost update vẫn xảy ra | Atomic type, lock hoặc synchronized |
| Nghĩ singleton tự thread-safe | Mutable state vẫn race | Bảo vệ invariant bên trong singleton |
| Suy luận Metaspace từ heap usage | Bỏ sót native/class metadata growth | Theo dõi từng memory domain |
| Benchmark static và instance bằng timing loop | Kết luận bị JIT tối ưu sai lệch | Dùng JMH và profiler |

## 26. Bài tập tự kiểm tra

### Bài 1 — Class metadata

Class metadata khác instance state ở điểm nào?

**Đáp án:** Metadata mô tả cấu trúc/hành vi của một định nghĩa class; instance state là các giá trị field của một object cụ thể.

### Bài 2 — Static scope

Hai class cùng binary name do hai defining class loader khác nhau tạo ra có dùng chung static field không?

**Đáp án:** Không. Chúng là hai runtime class identity khác nhau và có static state riêng.

### Bài 3 — Reference sharing

Hai instance có field reference riêng nhưng cùng trỏ tới một cache. Cache có phải shared state không?

**Đáp án:** Có. Object đích được nhiều reference cùng truy cập, nên mutable state của cache là shared state.

### Bài 4 — static final

static final Map có tự bảo đảm map bất biến không?

**Đáp án:** Không. final ngăn gán lại reference, không ngăn sửa nội dung map.

### Bài 5 — Class initialization

Vì sao holder idiom có thể tạo singleton lazy an toàn?

**Đáp án:** JVM đồng bộ class initialization; holder class chỉ được khởi tạo khi được tham chiếu lần đầu, nên instance được công bố an toàn sau initialization.

### Bài 6 — Thread safety

volatile int count có làm count++ nguyên tử không?

**Đáp án:** Không. Tăng giá trị là thao tác đọc-cộng-ghi; dùng AtomicInteger, lock hoặc synchronized nếu cần cập nhật nguyên tử.

### Bài 7 — CDS

CDS có làm static mutable field được chia sẻ giữa hai JVM process không?

**Đáp án:** Không. CDS archive dữ liệu class theo cơ chế runtime; static mutable application state không trở thành biến dùng chung liên process.

### Bài 8 — Memory leak

Vì sao static map giữ ClassLoader có thể ngăn plugin unload?

**Đáp án:** Strong reference từ static map giữ loader và object graph còn reachable, khiến loader không đủ điều kiện garbage collection/class unloading.

## 27. Ghi nhớ khi áp dụng trong Java hiện đại

**Class metadata, static class state, instance state và shared object state là bốn khái niệm khác nhau.** Metadata mô tả class; static field thuộc một runtime class do defining loader tạo ra; instance field thuộc từng object; object mutable có thể trở thành shared state khi nhiều nơi cùng giữ reference.

Static không có nghĩa là toàn cục giữa process, instance không có nghĩa là thread-confined, và final reference không có nghĩa object bất biến. Class initialization cung cấp safe publication cho static state được khởi tạo đúng cách, nhưng không tự làm mutable singleton thread-safe. Shared mutable state cần synchronization, atomic operation, immutable snapshot hoặc ownership rõ ràng.

CDS tối ưu việc dùng lại dữ liệu class, không thay thế database, IPC hay distributed cache. Khi điều tra bộ nhớ, tách heap objects, static reachable graph, class metadata/Metaspace, thread stacks, direct/native memory và code cache. Đo bằng profiler/JFR/heap dump trên workload thực tế thay vì suy luận từ từ khóa static.

## 28. Tài liệu tham khảo

- [Java Virtual Machine Specification — Runtime Data Areas](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-2.html#jvms-2.5)
- [Java Language Specification — Class Initialization](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4)
- [Java Language Specification — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html)
- [Java Virtual Machine Specification — Loading, Linking and Initializing](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html)
- [HotSpot Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html)
