# Rủi ro làm lộ this trong quá trình khởi tạo

## 1. Vì sao không nên để đối tượng thoát ra ngoài khi constructor chưa kết thúc?

Khi tạo một đối tượng Java, bộ nhớ cho đối tượng được cấp phát, các trường nhận giá trị mặc định, rồi quá trình khởi tạo chạy theo thứ tự constructor của lớp cha, initializer của lớp con và thân constructor tương ứng. Chỉ sau khi chuỗi khởi tạo hoàn tất, đối tượng mới ở trạng thái mà mã bên ngoài thường kỳ vọng là đã sẵn sàng sử dụng.

Một lỗi đồng thời phổ biến là **this-escape**: tham chiếu `this` bị đưa ra ngoài đối tượng trước khi quá trình khởi tạo hoàn tất. Một luồng khác, callback hoặc thành phần bên ngoài có thể quan sát đối tượng khi một số trường vẫn mang giá trị mặc định hoặc khi các bất biến của lớp chưa được thiết lập.

Ví dụ đơn giản:

```java
public final class UnsafeConfig {
    static volatile UnsafeConfig published;

    int timeoutSeconds;

    UnsafeConfig() {
        published = this;       // Để lộ đối tượng quá sớm.
        timeoutSeconds = 30;    // Khởi tạo vẫn còn tiếp tục.
    }
}
```

Luồng đọc có thể thấy `published != null` nhưng chưa có bảo đảm rằng nó nhìn thấy `timeoutSeconds == 30`. Việc trường tham chiếu `published` là `volatile` chỉ tạo quan hệ đồng bộ cho những hành động xảy ra **trước lần ghi volatile đó**; phép gán `timeoutSeconds = 30` diễn ra sau lần công bố nên không được bảo đảm hiển thị thông qua lần đọc `published` ấy.

Đây là vấn đề thuộc **Java Memory Model (JMM)**, không chỉ là quy ước đặt tên hoặc phong cách viết constructor. Nó vẫn quan trọng trong Java hiện đại, nhất là với listener, callback, executor, thread, registry và các thành phần có vòng đời động.

Bài thuộc chương **Mô hình bộ nhớ** của module `JAVA_VERSION_JAVA5`. Trọng tâm là nhận diện nơi `this` có thể thoát ra, hiểu tác động tới trường thường và trường `final`, tránh gọi phương thức có thể override từ constructor, rồi công bố đối tượng an toàn sau khi khởi tạo hoàn tất.

## 2. this-escape là gì?

`this` là tham chiếu tới đối tượng hiện tại. Trong constructor, tham chiếu này có thể được sử dụng nội bộ để đọc/ghi trường hoặc gọi phương thức. Rủi ro xuất hiện khi tham chiếu tới đối tượng được truyền cho một nơi có thể **lưu giữ, công bố, gọi lại hoặc chuyển nó sang luồng khác** trước khi constructor kết thúc.

Một số đường thoát thường gặp:

| Cách làm | Vì sao có rủi ro |
| --- | --- |
| Gán `this` vào trường `static` | Bất kỳ mã nào đọc trường đó có thể lấy được đối tượng chưa hoàn chỉnh |
| Thêm `this` vào registry hoặc collection dùng chung | Thành phần khác có thể lấy đối tượng và gọi phương thức ngay |
| Đăng ký `this` làm listener/callback | Hệ thống sự kiện có thể gọi callback trước khi constructor hoàn tất |
| Truyền `this` vào constructor của đối tượng khác | Đối tượng được tạo có thể lưu hoặc sử dụng tham chiếu ngay |
| Tạo và khởi chạy `Thread` với tác vụ dùng `this` | Luồng mới có thể chạy trước khi constructor kết thúc |
| Gửi tác vụ chứa `this` vào executor | Worker có thể thực thi tác vụ trước khi đối tượng sẵn sàng |
| Lưu lambda/anonymous inner class có capture `this` vào nơi dùng chung | Callback gián tiếp giữ tham chiếu tới đối tượng đang khởi tạo |

Không phải mọi lần xuất hiện của `this` đều là this-escape. Dùng `this.field` trong constructor, gọi một helper `private` chỉ thao tác trên trạng thái chưa công bố, hoặc truyền tham chiếu cho một helper được kiểm soát và chắc chắn không lưu giữ/không gọi lại đối tượng có thể an toàn. Tuy nhiên, khi truyền `this` cho mã bên ngoài, phải hiểu rõ hợp đồng của mã nhận.

**Câu hỏi thực tế:** liệu bên nhận có thể giữ tham chiếu, gọi phương thức, kích hoạt callback hoặc chuyển tham chiếu sang luồng khác trước khi constructor trả về hay không? Nếu có hoặc không kiểm soát được, hãy coi đó là điểm có nguy cơ this-escape.

## 3. Các trường hợp this-escape phổ biến

### 3.1. Công bố qua trường static

```java
final class ServiceConfig {
    static ServiceConfig current;

    int retryLimit;

    ServiceConfig() {
        current = this;
        retryLimit = 5;
    }
}
```

Đối tượng trở nên có thể truy cập qua `ServiceConfig.current` ngay trong constructor. Nếu luồng khác đọc trường này đồng thời, nó có thể quan sát trạng thái chưa hoàn chỉnh. Trường `current` còn không có `volatile` hoặc khóa, nên bản thân việc đọc/ghi tham chiếu cũng không được phối hợp đúng theo JMM.

Đổi `current` thành `volatile` vẫn **không sửa được thứ tự công bố sai**:

```java
static volatile ServiceConfig current;

ServiceConfig() {
    current = this;
    retryLimit = 5;
}
```

Ghi volatile xảy ra trước khi `retryLimit` được gán. Một luồng đọc volatile không nhận được bảo đảm happens-before cho phép ghi trường diễn ra sau lần công bố.

### 3.2. Đăng ký listener trong constructor

Một hệ thống sự kiện thường giữ listener để gọi lại khi có sự kiện:

```java
interface EventListener {
    void onEvent();
}

final class EventBus {
    static final java.util.List<EventListener> LISTENERS =
            new java.util.concurrent.CopyOnWriteArrayList<EventListener>();

    static void register(EventListener listener) {
        LISTENERS.add(listener);
    }

    static void fire() {
        for (EventListener listener : LISTENERS) {
            listener.onEvent();
        }
    }
}

final class PaymentListener implements EventListener {
    private final String account;

    PaymentListener() {
        EventBus.register(this);       // this thoát ra ngoài.
        account = "merchant-01";       // Chưa khởi tạo xong.
    }

    @Override
    public void onEvent() {
        System.out.println(account.length());
    }
}
```

`CopyOnWriteArrayList` là collection an toàn luồng, nhưng điều đó không khiến việc đăng ký đối tượng **trước khi khởi tạo hoàn tất** trở nên an toàn. Một luồng gọi `fire()` có thể lấy listener sau khi nó được thêm vào và gọi `onEvent()` trong lúc constructor vẫn đang chạy. Khi đó `account` có thể vẫn là `null` và `account.length()` ném `NullPointerException`.

Collection đồng thời có thể công bố an toàn các thao tác xảy ra **trước khi thêm phần tử** theo hợp đồng memory-consistency của nó. Nó không thể công bố thay cho những phép ghi trường xảy ra **sau khi phần tử đã được thêm**.

### 3.3. Khởi chạy thread hoặc gửi tác vụ trong constructor

```java
final class WorkerState {
    private int result;

    WorkerState() {
        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(result);
            }
        });

        worker.start(); // Tác vụ có thể chạy ngay.
        result = 42;    // Constructor vẫn còn thực hiện.
    }
}
```

Anonymous inner class tham chiếu tới `result` của đối tượng bên ngoài, vì vậy nó giữ tham chiếu tới `WorkerState.this`. Khi `start()` được gọi, luồng mới có thể chạy trước phép gán `result = 42`.

Quy tắc `Thread.start()` tạo quan hệ happens-before từ các hành động trước khi gọi `start()` sang hành động trong luồng mới. Nhưng phép gán `result = 42` trong ví dụ xảy ra **sau `start()`**, nên không được bảo đảm hiển thị qua quan hệ đó.

Gửi `Runnable`/`Callable` chứa `this` vào `ExecutorService` trong constructor có rủi ro tương tự: worker có thể bắt đầu thực hiện trước khi constructor kết thúc. Việc executor quản lý thread an toàn không sửa được thứ tự công bố đối tượng.

### 3.4. Truyền this cho đối tượng bên ngoài

```java
final class Registration {
    Registration(Object target) {
        GlobalRegistry.store(target);
    }
}

final class Client {
    private String endpoint;

    Client() {
        new Registration(this);
        endpoint = "https://service.example";
    }
}
```

Nếu `GlobalRegistry.store` lưu tham chiếu vào cấu trúc dùng chung hoặc kích hoạt logic trên `target`, `Client` đã thoát ra trước khi `endpoint` được thiết lập.

Không thể kết luận an toàn chỉ từ chữ ký `store(Object)`. Cần biết phương thức thực sự làm gì. Khi không kiểm soát implementation của bên nhận, hãy tránh truyền `this` trong constructor.

## 4. Hậu quả đối với Java Memory Model

### 4.1. Giá trị mặc định có thể bị quan sát

Trước khi initializer hoặc constructor gán giá trị, trường instance nhận giá trị mặc định:

| Kiểu trường | Giá trị mặc định |
| --- | --- |
| `boolean` | `false` |
| Kiểu số nguyên (`byte`, `short`, `int`, `long`) | `0` |
| Kiểu số thực (`float`, `double`) | `0.0` |
| `char` | `'\u0000'` |
| Kiểu tham chiếu | `null` |

Nếu tham chiếu đối tượng thoát ra trong khi constructor còn tiếp tục, mã bên ngoài có thể đọc các giá trị mặc định này thay vì giá trị mà lớp dự định thiết lập. Các bất biến như “endpoint luôn khác null” hoặc “retryLimit luôn dương” có thể bị vi phạm tạm thời.

Điều này đặc biệt nguy hiểm khi phương thức công khai giả định constructor đã thiết lập mọi trường:

```java
final class ConnectionInfo {
    private String host;
    private int port;

    ConnectionInfo() {
        Registry.publish(this);
        host = "db.internal";
        port = 5432;
    }

    String address() {
        return host + ":" + port;
    }
}
```

Một luồng khác gọi `address()` trong lúc khởi tạo có thể nhận kết quả chứa `null` hoặc `0`. Ngay cả khi phương thức không ném exception, kết quả vẫn vi phạm hợp đồng mà người dùng lớp kỳ vọng.

### 4.2. Không có happens-before chỉ vì constructor đã bắt đầu

JMM không coi “một luồng đã bắt đầu constructor” là một cơ chế công bố dữ liệu cho luồng khác. Cần một quan hệ đồng bộ phù hợp, chẳng hạn:

- Ghi một trường `volatile` rồi luồng khác đọc cùng trường đó.
- Thả một monitor bằng `synchronized` rồi luồng khác khóa cùng monitor.
- Đặt đối tượng vào concurrent collection rồi luồng khác lấy/đọc theo hợp đồng memory-consistency của collection.
- Hoàn tất khởi tạo trước khi truyền tham chiếu qua cơ chế công bố an toàn.

Điểm mấu chốt là **thứ tự các phép ghi**. Nếu công bố tham chiếu trước khi ghi các trường, cơ chế đồng bộ ở thao tác công bố không thể làm những phép ghi sau đó trở thành hành động xảy ra trước nó.

Ví dụ đúng thứ tự:

```java
final class SafeConfig {
    private static volatile SafeConfig current;

    final int retryLimit;
    final String endpoint;

    private SafeConfig(int retryLimit, String endpoint) {
        this.retryLimit = retryLimit;
        this.endpoint = endpoint;
    }

    static SafeConfig createAndPublish() {
        SafeConfig config = new SafeConfig(5, "https://service.example");
        current = config; // Công bố sau khi constructor hoàn tất.
        return config;
    }

    static SafeConfig current() {
        return current;
    }
}
```

Các phép ghi trong constructor hoàn tất trước phép ghi volatile `current`. Khi luồng khác đọc `current` và nhận được tham chiếu đã công bố, phép đọc volatile có quan hệ đồng bộ với phép ghi volatile đó; các phép ghi trước công bố được nhìn thấy theo quan hệ happens-before.

### 4.3. Tác động đặc biệt tới trường final

Java có quy tắc đặc biệt trong JMM cho `final field`. Khi constructor kết thúc bình thường sau khi gán trường `final`, một freeze action được áp dụng cho trường đó. Nếu đối tượng không bị quan sát trước khi constructor hoàn tất, luồng đọc có thể nhận được bảo đảm đặc biệt về giá trị trường final ngay cả khi tham chiếu được truyền mà không có cơ chế đồng bộ thông thường.

Nhưng **để lộ this trước khi constructor kết thúc có thể làm mất bảo đảm final-field semantics** đối với luồng đã quan sát đối tượng quá sớm. Vì vậy, không nên nghĩ rằng chỉ cần khai báo mọi trường là `final` thì this-escape sẽ an toàn.

Ví dụ:

```java
final class ImmutableToken {
    static volatile ImmutableToken published;

    final String value;

    ImmutableToken() {
        published = this; // Để lộ trước freeze của final field.
        value = "ready";
    }
}
```

`value` là final nhưng tham chiếu đã được công bố trước khi constructor hoàn tất. Luồng khác có thể quan sát đối tượng quá sớm; không nên dựa vào final-field guarantee để biện minh cho cách viết này.

**Thiết kế đúng:** gán đầy đủ trường final trong constructor, không để lộ `this` trong constructor, rồi công bố tham chiếu sau khi constructor trả về bằng cơ chế phù hợp. Trường final bảo vệ tính ổn định của trạng thái đã xây dựng; safe publication vẫn cần được hiểu đúng cho toàn bộ đối tượng và các trạng thái mutable khác.

## 5. Gọi phương thức có thể override trong constructor

Một dạng nguy hiểm khác không cần lưu `this` vào biến static hay collection: constructor lớp cha gọi một phương thức instance có thể override.

```java
class BaseView {
    BaseView() {
        initialize();
    }

    void initialize() {
    }
}

final class UserView extends BaseView {
    private String title = "Dashboard";

    @Override
    void initialize() {
        System.out.println(title.length());
    }
}
```

Khi tạo `new UserView()`:

1. Bộ nhớ đối tượng được cấp phát và `title` ban đầu nhận `null`.
2. Constructor `BaseView` chạy trước.
3. `BaseView` gọi `initialize()`; Java dùng dynamic dispatch và gọi override trong `UserView`.
4. Initializer `title = "Dashboard"` của `UserView` chưa chạy vì constructor lớp cha chưa kết thúc.
5. `title.length()` ném `NullPointerException`.

Đây là vấn đề khởi tạo do phương thức con chạy trước khi phần trạng thái của lớp con được thiết lập. Dù không nhất thiết là công bố tham chiếu sang một luồng khác, nó cùng xuất phát từ việc cho mã bên ngoài/được override quan sát đối tượng khi chưa hoàn chỉnh.

### 5.1. Vì sao field initializer của lớp con chưa chạy?

Thứ tự khởi tạo instance trong trường hợp kế thừa, ở mức khái quát:

```text
Cấp phát đối tượng
       |
       v
Gán giá trị mặc định cho tất cả trường
       |
       v
Constructor lớp cha
       |
       v
Initializer / field initializer lớp con
       |
       v
Thân constructor lớp con
       |
       v
Đối tượng hoàn tất khởi tạo
```

Do đó, ngay cả trường được viết `private String title = "Dashboard";` vẫn là `null` khi constructor lớp cha gọi một phương thức override đọc nó.

### 5.2. Cách khắc phục

- Không gọi phương thức instance có thể override từ constructor.
- Nếu cần bước tùy biến, cung cấp phương thức khởi động riêng sau khi đối tượng đã được tạo hoàn chỉnh.
- Dùng `private` hoặc `final` cho helper nội bộ nếu phù hợp, để tránh dispatch tới override của lớp con.
- Thiết kế constructor tập trung vào xác thực đầu vào và thiết lập trạng thái nội bộ; không gọi callback, listener hoặc mã có thể gọi ngược vào đối tượng.

Ví dụ tốt hơn:

```java
class BaseView {
    BaseView() {
        // Chỉ thiết lập trạng thái của BaseView.
    }

    protected void initializeAfterConstruction() {
        // Hook được gọi rõ ràng sau khi đối tượng con đã được tạo.
    }
}

final class UserView extends BaseView {
    private final String title;

    UserView() {
        title = "Dashboard";
    }

    @Override
    protected void initializeAfterConstruction() {
        System.out.println(title.length());
    }
}
```

Caller phải gọi `initializeAfterConstruction()` sau `new UserView()`. Với hệ thống lớn, một factory hoặc container quản lý lifecycle có thể đảm nhận bước này, nhưng phải bảo đảm hook chỉ chạy sau khi quá trình xây dựng hoàn tất.

## 6. Mẫu thiết kế an toàn: tạo xong rồi mới đăng ký

Thay vì đăng ký `this` trong constructor, hãy tách **khởi tạo** và **công bố** thành hai giai đoạn.

### 6.1. Constructor chỉ thiết lập trạng thái

```java
import java.util.Objects;

final class SafePaymentListener implements EventListener {
    private final String account;

    private SafePaymentListener(String account) {
        this.account = Objects.requireNonNull(account, "account");
    }

    static SafePaymentListener createAndRegister(String account) {
        SafePaymentListener listener =
                new SafePaymentListener(account); // Constructor đã kết thúc.
        EventBus.register(listener);              // Sau đó mới công bố.
        return listener;
    }

    @Override
    public void onEvent() {
        System.out.println(account.length());
    }
}
```

Ở đây, tham chiếu `listener` chỉ được đưa vào `EventBus` sau khi constructor trả về. Nếu registry dùng một cơ chế công bố an toàn, các phép ghi hoàn tất trước khi đăng ký có thể được nhìn thấy bởi luồng đọc theo hợp đồng của cơ chế đó.

`Objects.requireNonNull` có từ Java 7. Nếu cần mã nguồn tương thích Java 5, có thể thay bằng kiểm tra `if (account == null) throw new NullPointerException("account");` mà không thay đổi nguyên tắc this-escape.

### 6.2. Ví dụ đầy đủ với registry đồng thời

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

interface Listener {
    void onEvent();
}

final class ListenerRegistry {
    private final List<Listener> listeners =
            new CopyOnWriteArrayList<Listener>();

    void register(Listener listener) {
        listeners.add(listener);
    }

    void fire() {
        for (Listener listener : listeners) {
            listener.onEvent();
        }
    }
}

final class AccountListener implements Listener {
    private final String account;

    private AccountListener(String account) {
        if (account == null) {
            throw new NullPointerException("account");
        }
        this.account = account;
    }

    static AccountListener create(
            String account,
            ListenerRegistry registry) {

        AccountListener listener = new AccountListener(account);
        registry.register(listener);
        return listener;
    }

    @Override
    public void onEvent() {
        System.out.println("account=" + account);
    }
}

public class SafeConstructionDemo {
    public static void main(String[] args) {
        ListenerRegistry registry = new ListenerRegistry();

        AccountListener.create("merchant-01", registry);
        registry.fire();
    }
}
```

Kết quả:

```text
account=merchant-01
```

Điểm cần hiểu:

1. Constructor là `private`, nên bên ngoài phải dùng factory `create`.
2. `account` là `final` và được gán trước khi constructor kết thúc.
3. Factory nhận lại đối tượng đã khởi tạo hoàn tất rồi mới gọi `registry.register`.
4. `CopyOnWriteArrayList` hỗ trợ truy cập đồng thời và có memory-consistency guarantee khi đưa phần tử vào collection.
5. Registry không làm cho mọi thao tác nghiệp vụ của listener tự thread-safe; nếu listener có trạng thái mutable, trạng thái đó vẫn cần thiết kế đồng bộ riêng.

Không bắt buộc phải dùng factory cho mọi lớp. Nếu constructor đơn giản và không công bố `this`, cách tạo đối tượng bình thường vẫn tốt. Factory đặc biệt hữu ích khi việc đăng ký, khởi chạy hoặc tích hợp vào thành phần khác là một phần của lifecycle.

## 7. Công bố đối tượng an toàn sau constructor

Sau khi đối tượng được khởi tạo hoàn tất, cần truyền tham chiếu sang luồng khác qua một cơ chế có quan hệ happens-before.

### 7.1. Dùng volatile

```java
final class ServiceHolder {
    private static volatile Service service;

    static void publish(Service value) {
        service = value;
    }

    static Service get() {
        return service;
    }
}
```

Khi constructor của `Service` đã hoàn tất, gọi `publish(service)` để ghi volatile. Luồng đọc gọi `get()` và nhận đúng tham chiếu đã công bố. Các phép ghi xảy ra trước lần ghi volatile được nhìn thấy bởi luồng thực hiện lần đọc volatile tương ứng.

### 7.2. Dùng synchronized

```java
final class SynchronizedHolder {
    private Service service;

    synchronized void publish(Service value) {
        service = value;
    }

    synchronized Service get() {
        return service;
    }
}
```

Việc unlock monitor sau `publish` happens-before lần lock monitor tiếp theo trong `get` trên cùng đối tượng holder. Cần dùng cùng monitor cho cả đường ghi và đọc.

### 7.3. Dùng concurrent collection

Có thể đưa đối tượng đã tạo xong vào `ConcurrentHashMap`, `CopyOnWriteArrayList` hoặc một concurrent collection phù hợp. Các API concurrent collection có quy tắc memory consistency để truyền các hành động xảy ra trước khi thêm phần tử tới luồng truy cập phần tử sau đó.

Ví dụ:

```java
ConcurrentMap<String, Service> services =
        new ConcurrentHashMap<String, Service>();

Service service = new Service("orders");
services.put("orders", service); // Sau constructor.

Service observed = services.get("orders");
```

Đảm bảo công bố chỉ áp dụng cho trạng thái đã thiết lập trước thao tác `put`. Nếu tiếp tục thay đổi trường mutable của `service` sau khi thêm vào map, cần một cơ chế đồng bộ riêng cho các thay đổi đó.

### 7.4. Dùng static initialization khi phù hợp

```java
final class GlobalService {
    static final Service INSTANCE = new Service("global");
}
```

Khởi tạo lớp được JVM đồng bộ theo quy tắc initialization-on-demand của Java. Một trường `static final` được gán trong quá trình khởi tạo lớp là cách đơn giản để cung cấp singleton an toàn khi việc khởi tạo không cần lifecycle phức tạp hoặc cấu hình động.

Đừng biến mọi đối tượng thành singleton chỉ để giải quyết công bố. Chọn cơ chế theo vòng đời và phạm vi sở hữu thật sự.

## 8. Trường final không thay thế safe publication

Trường `final` rất hữu ích để xây dựng đối tượng bất biến:

```java
final class EndpointConfig {
    private final String host;
    private final int port;

    EndpointConfig(String host, int port) {
        if (host == null || host.length() == 0) {
            throw new IllegalArgumentException("host is required");
        }
        if (port <= 0 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
        this.host = host;
        this.port = port;
    }

    String address() {
        return host + ":" + port;
    }
}
```

Các lợi ích:

- Không thể gán lại `host` và `port` sau constructor.
- Constructor có thể kiểm tra và bảo đảm bất biến trước khi đối tượng được trả ra.
- JMM có final-field semantics khi constructor kết thúc đúng và `this` không thoát sớm.
- Người dùng không cần khóa riêng cho việc đọc các trường final bất biến.

Tuy nhiên, cần phân biệt:

| Khái niệm | Bảo đảm |
| --- | --- |
| Trường `final` | Giá trị được gán đúng trong constructor không bị gán lại sau đó; có quy tắc đọc đặc biệt của JMM |
| Safe publication | Luồng nhận tham chiếu có quan hệ đồng bộ thích hợp với các phép ghi trước công bố |
| Đối tượng bất biến | Trạng thái quan sát được không thay đổi sau xây dựng, kể cả các đối tượng được tham chiếu nếu chúng cũng được bảo vệ đúng |
| Thread-safe | Các thao tác đồng thời tuân thủ hợp đồng; không chỉ dựa vào việc một số trường là final |

Một trường final tham chiếu tới collection mutable không làm collection đó bất biến:

```java
final class Roles {
    final List<String> values = new ArrayList<String>();
}
```

`values` không thể trỏ sang list khác sau constructor, nhưng phần tử bên trong vẫn có thể được thêm/xóa. Nếu cần trạng thái bất biến, hãy sao chép đầu vào và cung cấp view không sửa đổi hoặc một cấu trúc bất biến thích hợp.

## 9. Lambda và anonymous inner class cũng có thể làm lộ this

Từ Java 8, lambda có thể capture `this` của đối tượng chứa nó. Nếu lambda được đăng ký vào executor hoặc event bus trong constructor, đối tượng bên ngoài có thể bị giữ và gọi lại trước khi khởi tạo hoàn tất.

Ví dụ:

```java
final class UnsafeTaskOwner {
    private final String name;

    UnsafeTaskOwner(Executor executor) {
        executor.execute(() -> System.out.println(name));
        name = "worker";
    }
}
```

Tác vụ có thể chạy trước khi phép gán `name = "worker"` hoàn tất. Vấn đề không nằm ở cú pháp lambda; anonymous inner class hoặc một `Runnable` riêng cũng có thể giữ tham chiếu tới đối tượng.

Cách sửa vẫn giống nhau: thiết lập đầy đủ trạng thái trước, rồi mới gửi tác vụ:

```java
final class SafeTaskOwner {
    private final String name;

    private SafeTaskOwner(String name) {
        this.name = name;
    }

    static SafeTaskOwner createAndStart(
            String name,
            Executor executor) {

        SafeTaskOwner owner = new SafeTaskOwner(name);
        executor.execute(() -> System.out.println(owner.name));
        return owner;
    }
}
```

Nếu tác vụ có thể chạy ngay sau khi submit, factory vẫn bảo đảm constructor đã hoàn tất trước khi gửi. Tuy nhiên, nếu factory còn cập nhật trạng thái khác sau `execute`, những cập nhật đó cần được xem xét riêng theo quan hệ đồng bộ.

## 10. Kiểm tra và xử lý this-escape trong code review

Khi review một constructor hoặc factory, hãy tìm các điểm sau:

| Dấu hiệu | Câu hỏi cần đặt ra |
| --- | --- |
| Gán `this` vào trường hoặc biến static | Tham chiếu có thể được luồng khác đọc ngay không? |
| Gọi `register(this)`, `subscribe(this)` | Registry có gọi callback ngay hoặc chuyển sang luồng khác không? |
| Gọi `executor.execute(...)` / `thread.start()` | Tác vụ có thể chạy trước khi constructor trả về không? |
| Gọi phương thức instance không final trong constructor | Override của lớp con có chạy khi field initializer lớp con chưa chạy không? |
| Truyền `this` vào constructor khác | Bên nhận có lưu hoặc gọi phương thức trên đối tượng không? |
| Tạo lambda/inner class capture `this` | Callback có được giữ hoặc thực thi trước khi hoàn tất khởi tạo không? |
| Gọi mã mở rộng/plugin từ constructor | Có thể gọi ngược vào đối tượng chưa hoàn chỉnh không? |

Một checklist ngắn:

1. Constructor có gọi mã bên ngoài hoặc mã có thể override không?
2. Có tham chiếu `this` nào đi vào static field, registry, collection, callback, thread hay executor không?
3. Mọi trường cần thiết đã được gán và xác thực trước khi công bố chưa?
4. Nếu đối tượng được chia sẻ, thao tác công bố có tạo quan hệ happens-before phù hợp không?
5. Các trường mutable sau công bố có được bảo vệ riêng không?
6. Có cần tách constructor và bước lifecycle `start/register` không?
7. Nếu có kế thừa, constructor lớp cha có gọi phương thức có thể override không?

Không nên cố “chứng minh” an toàn bằng việc chạy thử nhiều lần mà không thấy lỗi. Race condition phụ thuộc lịch chạy, JIT, CPU và tải; một lần chạy thành công không chứng minh chương trình tuân thủ JMM.

## 11. Những ngộ nhận thường gặp

### 11.1. Thêm volatile cho tham chiếu là đủ

Không đúng nếu ghi volatile xảy ra trước các phép gán trường cần công bố. Volatile chỉ tạo thứ tự đồng bộ quanh chính lần đọc/ghi đó; hãy công bố **sau khi constructor hoàn tất**.

### 11.2. Dùng synchronized ở nơi đọc là đủ

Một luồng khóa monitor khi đọc không tự đồng bộ với luồng ghi nếu luồng ghi không sử dụng cùng monitor. Cần một cặp unlock/lock phù hợp hoặc một cơ chế công bố khác.

### 11.3. Tất cả trường đều final thì không cần quan tâm this-escape

Không đúng. Để lộ đối tượng trước khi constructor hoàn tất có thể làm luồng khác quan sát nó trước freeze action của final fields. Ngoài ra, trường final có thể trỏ tới đối tượng mutable.

### 11.4. Constructor đã gán xong trường quan trọng là có thể đăng ký

Chỉ nên công bố khi **toàn bộ quá trình khởi tạo** đã hoàn tất và mọi bất biến của lớp đã được thiết lập. Một lớp con có thể còn initializer hoặc constructor body chưa chạy.

### 11.5. Concurrent collection làm đối tượng được thêm vào tự thread-safe

Concurrent collection bảo vệ cấu trúc và cung cấp quy tắc memory consistency cho việc truyền phần tử. Nó không bảo vệ mọi trường mutable bên trong đối tượng sau khi phần tử đã được thêm.

### 11.6. Gọi phương thức final trong constructor luôn an toàn

`final` ngăn lớp con override phương thức đó, nhưng phương thức vẫn có thể gọi callback, lưu `this` hoặc chuyển tham chiếu ra ngoài. An toàn phụ thuộc hành vi của toàn bộ call chain, không chỉ modifier.

### 11.7. Thread.start công bố mọi phép ghi trong constructor

Chỉ các hành động xảy ra **trước lời gọi `start()`** được bảo đảm happens-before hành động trong thread mới. Các phép ghi sau `start()` không được công bố qua quan hệ đó.

## 12. Bài tập tự kiểm tra

Cho lớp sau:

```java
final class JobConfig {
    static volatile JobConfig current;

    final String name;
    int retries;

    JobConfig() {
        current = this;
        name = "billing";
        retries = 3;
    }
}
```

Hãy trả lời trước khi xem đáp án:

1. Vì sao việc khai báo `current` là `volatile` chưa làm cách khởi tạo này an toàn?
2. Luồng đọc thấy `current != null` có thể quan sát giá trị mặc định của `name` hoặc `retries` không?
3. Việc `name` là `final` có tự bảo đảm luồng đọc luôn thấy `"billing"` trong trường hợp tham chiếu đã thoát trước khi constructor hoàn tất không?
4. Nếu đổi thứ tự thành gán `name` và `retries` trước, rồi mới `current = this` sau khi constructor kết thúc, quan hệ JMM nào được tạo?
5. Nếu constructor lớp cha gọi một phương thức có thể override, vì sao lớp con có thể thấy field initializer chưa chạy?
6. `CopyOnWriteArrayList.add(this)` trong constructor có tự làm an toàn các phép ghi trường diễn ra sau lệnh add không?
7. Vì sao gọi `executor.execute(task)` trước khi constructor hoàn tất có thể tạo lỗi tương tự `Thread.start()`?
8. Nêu một cách thiết kế để đăng ký listener mà không để `this` thoát sớm.

**Đáp án:**

1. Phép ghi volatile `current = this` xảy ra trước các phép gán `name` và `retries`. Lần đọc volatile chỉ đồng bộ với lần ghi đó, không công bố các phép ghi diễn ra sau.
2. **Có thể.** Tham chiếu đã được thấy nhưng trạng thái chưa hoàn tất; không có quan hệ happens-before bảo đảm cho các phép ghi sau lần công bố.
3. **Không nên dựa vào bảo đảm đó.** Final-field semantics gắn với freeze khi constructor kết thúc; nếu đối tượng bị quan sát trước khi freeze, bảo đảm đặc biệt có thể không áp dụng như trường hợp khởi tạo an toàn.
4. Phép ghi volatile sau các phép gán tạo quan hệ synchronizes-with khi luồng khác đọc cùng trường volatile; các phép ghi trước công bố happens-before các hành động sau lần đọc.
5. Constructor lớp cha chạy trước initializer và thân constructor lớp con; dynamic dispatch vẫn gọi override của lớp con, nên override có thể đọc trường còn mang giá trị mặc định.
6. **Không.** Collection công bố các hành động trước thao tác thêm theo hợp đồng của nó; các phép ghi sau add không được bao phủ bởi lần công bố đó.
7. Worker có thể chạy ngay sau khi executor nhận tác vụ, trong khi constructor vẫn còn tiếp tục. Việc gửi tác vụ trước khi hoàn tất khởi tạo đưa tham chiếu tới đối tượng ra ngoài quá sớm.
8. Tạo listener bằng constructor/factory trước; sau khi constructor trả về, factory mới gọi `registry.register(listener)`. Registry cần có cơ chế công bố an toàn phù hợp.

## 13. Tài liệu tham khảo

- [Java Language Specification `17.4 — Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): quan hệ synchronizes-with và happens-before.
- [Java Language Specification `17.5 — final Field Semantics](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.5): freeze action và các bảo đảm đặc biệt của trường final.
- [Java Language Specification `12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): thứ tự khởi tạo instance và constructor.
- [Java SE API — Thread.start()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#start()): hợp đồng khởi chạy luồng và memory consistency.
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): collection đồng thời và memory-consistency effects khi đưa phần tử vào.

**Ghi nhớ:** this-escape xảy ra khi tham chiếu tới đối tượng rời khỏi constructor trước khi trạng thái của đối tượng hoàn chỉnh. Tránh công bố `this` qua static field, registry, callback, thread hoặc executor trong constructor; tránh gọi phương thức có thể override từ constructor lớp cha. Hãy xây dựng và xác thực đối tượng trước, rồi mới công bố qua `volatile`, cùng monitor, concurrent collection hoặc cơ chế an toàn phù hợp. Trường `final` rất hữu ích nhưng không phải giấy phép để làm lộ đối tượng chưa khởi tạo.
