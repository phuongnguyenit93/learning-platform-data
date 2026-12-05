# Công bố đối tượng an toàn bằng các cơ chế đồng bộ

## 1. Công bố đối tượng an toàn là gì?

Trong chương trình đa luồng, một đối tượng có thể được tạo ở luồng này rồi được chuyển cho luồng khác sử dụng. **Công bố đối tượng (object publication)** là hành động làm cho tham chiếu đến đối tượng có thể được luồng khác truy cập, chẳng hạn gán vào trường dùng chung, đưa vào collection dùng chung hoặc truyền cho một tác vụ trong executor.

**Công bố đối tượng an toàn (safe publication)** bảo đảm luồng nhận không chỉ nhìn thấy tham chiếu mà còn nhìn thấy trạng thái đã được khởi tạo trước khi công bố theo đúng các quy tắc của Java Memory Model (JMM).

Java 5 đưa ra các nền tảng quan trọng cho JMM hiện đại, bao gồm `volatile`, `synchronized`, `Lock`, `AtomicReference` và các API đồng thời. Những cơ chế này vẫn là nền tảng để thiết kế ứng dụng Java hiện nay.

Ví dụ một đối tượng cấu hình:

```java
final class AppConfig {
    final String endpoint;
    final int timeoutMillis;

    AppConfig(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}
```

Luồng khởi tạo tạo `AppConfig`, sau đó công bố tham chiếu để luồng khác sử dụng. Nếu việc công bố không tạo ra quan hệ đồng bộ phù hợp, luồng đọc có thể quan sát tham chiếu theo cách không được bảo đảm bởi JMM; với đối tượng mutable, nó còn có thể quan sát trạng thái chưa được nhìn thấy đầy đủ.

Cần phân biệt ba câu hỏi:

1. **Đối tượng đã được tạo chưa?** Constructor đã chạy xong hay chưa?
2. **Luồng khác đã nhìn thấy tham chiếu chưa?** Việc truyền tham chiếu có quan hệ bộ nhớ phù hợp không?
3. **Luồng khác có được phép sửa đồng thời không?** Safe publication không tự làm đối tượng mutable trở thành thread-safe.

Mục tiêu của bài là hiểu và chọn đúng cơ chế đồng bộ để công bố đối tượng, đồng thời nhận diện các trường hợp công bố không an toàn.

## 2. Nền tảng: happens-before trong Java Memory Model

JMM định nghĩa **happens-before** (xảy ra trước theo quan hệ bộ nhớ) để xác định khi nào các thao tác ghi của một luồng được bảo đảm có thể được luồng khác quan sát theo thứ tự phù hợp.

Nếu hành động A happens-before hành động B, các hiệu ứng bộ nhớ của A được bảo đảm hiển thị cho B theo quy tắc JMM. Quan hệ này không đơn thuần là thứ tự thời gian trên đồng hồ; nó được tạo bởi các quy tắc đồng bộ của ngôn ngữ và thư viện.

Một số quan hệ quan trọng:

| Cơ chế | Quan hệ happens-before liên quan đến công bố |
| --- | --- |
| Monitor `synchronized` | Mở khóa một monitor happens-before lần khóa tiếp theo trên cùng monitor |
| `volatile` | Ghi vào một trường volatile happens-before lần đọc tiếp theo trường đó |
| `Lock` | `unlock()` happens-before lần `lock()` thành công tiếp theo trên cùng lock |
| Khởi tạo lớp | Việc khởi tạo lớp hoàn tất happens-before các lần sử dụng lớp được đồng bộ hóa theo quy tắc khởi tạo lớp |
| `Thread.start()` | Mọi hành động trước `start()` happens-before hành động trong luồng mới |
| `Thread.join()` | Các hành động trong luồng kết thúc happens-before luồng khác phát hiện luồng đó đã kết thúc qua `join()` |
| Executor/Future | Hành động trước khi submit task happens-before task bắt đầu; hành động trong task happens-before kết quả được lấy qua `Future.get()` |
| Concurrent collection | Hành động trước khi đưa đối tượng vào cấu trúc đồng thời happens-before hành động truy cập/lấy đối tượng tương ứng theo hợp đồng API |

Có thể hình dung một lần công bố an toàn như sau:

```text
Luồng tạo                         Luồng sử dụng
-----------                       -------------
Tạo đối tượng
Gán các trường
Hoàn tất khởi tạo
      |
      |  Cơ chế đồng bộ
      |  tạo happens-before
      v
Công bố tham chiếu  ------------> Đọc tham chiếu
                                  Đọc trạng thái đã khởi tạo
```

**Điểm mấu chốt:** phải có một đường đồng bộ từ các thao tác khởi tạo đến thao tác đọc tham chiếu hoặc trạng thái ở luồng nhận. Chỉ vì luồng ghi đã chạy trước theo cảm nhận của lập trình viên không có nghĩa luồng khác được JMM bảo đảm nhìn thấy mọi ghi đó.

## 3. Công bố an toàn bằng `synchronized`

Một cách trực tiếp là dùng cùng một monitor cho cả thao tác ghi tham chiếu và thao tác đọc tham chiếu. Khi luồng tạo mở khóa monitor, luồng khác khóa chính monitor đó sau này sẽ nhìn thấy các thao tác trước lần mở khóa.

```java
final class ConfigRegistry {
    private AppConfig config;

    public synchronized void publish(AppConfig newConfig) {
        config = newConfig;
    }

    public synchronized AppConfig get() {
        return config;
    }
}
```

Sử dụng:

```java
ConfigRegistry registry = new ConfigRegistry();

// Luồng tạo
registry.publish(new AppConfig("https://api.example", 3000));

// Luồng đọc
AppConfig config = registry.get();
if (config != null) {
    System.out.println(config.endpoint);
}
```

Trong ứng dụng đa luồng, các lời gọi `publish` và `get` có thể xảy ra ở các luồng khác nhau. Hai phương thức đồng bộ trên **cùng đối tượng `registry`**, nên việc ghi tham chiếu trong `publish` được công bố qua monitor cho lần đọc trong `get`.

Các lưu ý:

- Cả thao tác ghi lẫn thao tác đọc phải sử dụng cùng monitor. Chỉ đồng bộ setter nhưng getter đọc trường trực tiếp không tạo cùng bảo đảm.
- `synchronized` bảo vệ đoạn mã và tạo quan hệ bộ nhớ; nó không tự làm một đối tượng được trả về bất biến.
- Nếu `AppConfig` mutable và luồng khác sửa các trường của nó sau khi lấy tham chiếu, những lần sửa đó cần có chính sách đồng bộ riêng.
- Có thể dùng một khối `synchronized (lock)` thay cho phương thức synchronized, miễn các luồng dùng cùng đối tượng khóa và không để lộ khóa cho mã ngoài tùy tiện sử dụng.

### 3.1. Sai lầm: chỉ đồng bộ lúc ghi

```java
final class UnsafeRegistry {
    private AppConfig config;

    public synchronized void publish(AppConfig value) {
        config = value;
    }

    public AppConfig get() {
        return config; // Đọc không dùng cùng monitor
    }
}
```

Getter trên không có quan hệ monitor unlock/lock tương ứng với setter. Việc trường được gán trong một phương thức synchronized không tự biến trường thành volatile và không làm mọi lần đọc không đồng bộ trở nên an toàn.

Sửa bằng cách đồng bộ getter trên cùng monitor, hoặc chọn một cơ chế công bố phù hợp khác như volatile reference hay `AtomicReference`.

## 4. Công bố bằng trường `volatile`

Một trường `volatile` tạo quan hệ bộ nhớ giữa thao tác ghi và lần đọc tiếp theo của chính trường đó. Đây là cách gọn khi cần công bố một tham chiếu, đặc biệt nếu đối tượng sau khi công bố không còn thay đổi trạng thái.

```java
final class VolatileConfigHolder {
    private volatile AppConfig current;

    public void publish(AppConfig config) {
        current = config;
    }

    public AppConfig current() {
        return current;
    }
}
```

Nếu luồng tạo xây dựng đầy đủ `AppConfig` trước khi gán vào `current`, và luồng đọc lấy tham chiếu qua lần đọc volatile, các thao tác khởi tạo trước lần ghi volatile được công bố theo quan hệ happens-before.

Mô hình:

```text
Luồng ghi                         Luồng đọc
-----------                       -----------
config.endpoint = ...
config.timeout = ...
current = config;  -- volatile --> observed = current;
                                  đọc config.endpoint
                                  đọc config.timeout
```

`volatile` phù hợp với **tham chiếu thay thế theo từng lần công bố**:

```java
holder.publish(new AppConfig("https://new.example", 5000));
AppConfig snapshot = holder.current();
```

Mỗi lần đọc trường volatile có thể thấy tham chiếu mới nhất theo quy tắc volatile. Nếu tham chiếu vẫn trỏ tới đối tượng cũ, luồng đọc tiếp tục sử dụng đối tượng cũ; việc công bố phiên bản mới không tự cập nhật biến cục bộ đã đọc trước đó.

### 4.1. `volatile` không làm các trường bên trong tự volatile

Giả sử:

```java
final class MutableConfig {
    String endpoint;
    int timeoutMillis;
}

private volatile MutableConfig current;
```

Ghi tham chiếu `current = config` công bố các thao tác khởi tạo xảy ra trước lần ghi volatile. Nhưng nếu sau đó một luồng sửa `config.timeoutMillis` và luồng khác đọc trường này đồng thời, trường mutable đó vẫn cần quy tắc đồng bộ thích hợp.

**Safe publication bảo đảm trạng thái ban đầu được công bố; nó không giải quyết mọi truy cập mutable trong tương lai.**

Nếu dữ liệu chỉ thay đổi theo từng phiên bản, một thiết kế dễ kiểm soát là tạo đối tượng cấu hình bất biến mới rồi thay thế tham chiếu volatile, thay vì sửa từng trường của đối tượng đang được nhiều luồng sử dụng.

## 5. Công bố bằng `Lock` và `ReentrantLock`

API `java.util.concurrent.locks.Lock` cung cấp cơ chế khóa tường minh. Về bảo đảm bộ nhớ, một lần `unlock()` thành công happens-before lần `lock()` thành công tiếp theo trên cùng lock.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedConfigRegistry {
    private final Lock lock = new ReentrantLock();
    private AppConfig config;

    public void publish(AppConfig value) {
        lock.lock();
        try {
            config = value;
        } finally {
            lock.unlock();
        }
    }

    public AppConfig get() {
        lock.lock();
        try {
            return config;
        } finally {
            lock.unlock();
        }
    }
}
```

`finally` là thiết yếu để bảo đảm lock được mở ngay cả khi có ngoại lệ trong đoạn mã. Không gọi `unlock()` nếu luồng chưa giữ lock.

Khi sử dụng `Lock`:

- Dùng cùng một instance lock cho các thao tác cần phối hợp.
- Khóa và mở khóa đúng cặp; đặt `unlock()` trong `finally`.
- Nếu dùng `tryLock()`, chỉ truy cập vùng dữ liệu được bảo vệ khi đã lấy lock thành công.
- Không giả định một `Lock` bất kỳ tự đồng bộ mọi trường khác; bảo đảm gắn với các thao tác lock/unlock theo hợp đồng.

`synchronized` thường đơn giản hơn khi chỉ cần vùng tới hạn nhỏ. `Lock` phù hợp khi cần khả năng thử lấy khóa, chờ có timeout, điều kiện `Condition` hoặc nhiều tùy chọn điều phối khác.

## 6. Khởi tạo lớp và holder pattern

JVM đồng bộ hóa quá trình khởi tạo lớp. Việc khởi tạo một lớp hoàn tất happens-before lần sử dụng lớp đó được quy tắc khởi tạo lớp bảo đảm. Vì vậy, **static initialization** là một cơ chế công bố an toàn tự nhiên cho đối tượng dùng chung được tạo trong initializer tĩnh.

```java
public final class GlobalConfig {
    private static final AppConfig INSTANCE =
            new AppConfig("https://api.example", 3000);

    private GlobalConfig() {
    }

    public static AppConfig instance() {
        return INSTANCE;
    }
}
```

Nếu lớp chỉ cần tạo một instance dùng chung và không cần cấu hình khởi tạo động, cách này đơn giản và an toàn. JVM chịu trách nhiệm đồng bộ hóa khởi tạo lớp.

Một biến thể là **initialization-on-demand holder**:

```java
public final class ConfigProvider {
    private ConfigProvider() {
    }

    private static class Holder {
        static final AppConfig INSTANCE =
                new AppConfig("https://api.example", 3000);
    }

    public static AppConfig instance() {
        return Holder.INSTANCE;
    }
}
```

Lớp lồng `Holder` chỉ được khởi tạo khi được tham chiếu lần đầu; cơ chế khởi tạo lớp bảo đảm việc tạo và công bố `INSTANCE` an toàn mà không cần tự viết khóa.

Các mẫu này phù hợp cho đối tượng dùng chung có vòng đời toàn ứng dụng. Nếu cần thay cấu hình trong runtime, nhiều instance theo tenant hoặc phụ thuộc được quản lý bởi container, hãy dùng cơ chế quản lý vòng đời và công bố phù hợp thay vì cố ép mọi trường hợp vào singleton.

## 7. Ngữ nghĩa của trường `final`: hữu ích nhưng không thay thế mọi cơ chế công bố

Java Memory Model dành cho **final fields** một bảo đảm đặc biệt. Nếu một đối tượng được khởi tạo đúng cách và `this` không thoát ra ngoài trước khi constructor hoàn tất, các luồng nhìn thấy đối tượng có thể dựa vào bảo đảm khởi tạo đối với các trường `final` của nó.

```java
final class ImmutableEndpoint {
    private final String host;
    private final int port;

    ImmutableEndpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
```

Thiết kế trường `final` có các lợi ích:

- Trạng thái được gán một lần trong constructor.
- Đối tượng dễ hiểu và ít có nguy cơ bị sửa ngoài ý muốn.
- Ngữ nghĩa final-field của JMM giúp bảo vệ việc quan sát giá trị đã khởi tạo đúng cách, ngay cả trong một số tình huống tham chiếu được truyền mà không có quan hệ đồng bộ thông thường.

Tuy nhiên, **không nên dùng final-field semantics như một thay thế tổng quát cho safe publication**:

- Nó không biến các trường không final thành trạng thái được công bố an toàn.
- Nó không làm các thao tác sửa đối tượng sau constructor trở nên thread-safe.
- Nó không bảo đảm các thao tác khác của chương trình có thứ tự như khi dùng volatile, monitor hoặc lock.
- Đối tượng không được để `this` thoát khỏi constructor trước khi hoàn tất khởi tạo.

Nguyên tắc thực hành: ưu tiên đối tượng bất biến với trường `final`, không để lộ `this` khi constructor đang chạy, và vẫn dùng một cơ chế công bố rõ ràng khi chia sẻ tham chiếu giữa các luồng.

## 8. Công bố qua `AtomicReference`

`AtomicReference<T>` cung cấp thao tác nguyên tử trên một tham chiếu và các bảo đảm bộ nhớ tương ứng. Nó phù hợp khi cần công bố hoặc thay thế một tham chiếu mà không khóa tường minh.

```java
import java.util.concurrent.atomic.AtomicReference;

final class AtomicConfigRegistry {
    private final AtomicReference<AppConfig> current =
            new AtomicReference<>();

    public void publish(AppConfig config) {
        current.set(config);
    }

    public AppConfig get() {
        return current.get();
    }

    public boolean publishIfAbsent(AppConfig config) {
        return current.compareAndSet(null, config);
    }
}
```

`set` và `get` có hiệu ứng bộ nhớ phù hợp để công bố tham chiếu; `compareAndSet` cho phép cập nhật có điều kiện theo thao tác nguyên tử.

Lưu ý:

- `AtomicReference` bảo vệ **tham chiếu** và thao tác cập nhật trên tham chiếu.
- Nó không làm các trường mutable của đối tượng trở thành atomic hoặc thread-safe.
- Nếu nhiều luồng cùng cập nhật cấu hình, cần xác định chính sách thắng/thua và tránh ghi đè phiên bản mới hơn ngoài ý muốn.
- Khi không cần compare-and-set hoặc thao tác nguyên tử khác, trường volatile có thể đơn giản hơn.

Ví dụ tạo snapshot bất biến rồi công bố:

```java
AppConfig next = new AppConfig("https://v2.example", 4000);
registry.publish(next);
```

Mỗi lần tạo phiên bản mới, đối tượng hoàn tất khởi tạo trước khi được đưa vào `AtomicReference`; luồng đọc lấy tham chiếu qua `get()` theo cơ chế bộ nhớ của atomic variable.

## 9. Công bố qua Executor và Future

Java 5 bổ sung `ExecutorService`, `Callable` và `Future` để tổ chức thực thi tác vụ. Các API này không chỉ điều phối luồng; chúng còn định nghĩa quan hệ bộ nhớ quan trọng:

- Các hành động trong luồng gửi tác vụ **trước khi submit** happens-before các hành động của tác vụ.
- Các hành động thực hiện trong tác vụ happens-before luồng khác lấy kết quả thành công qua `Future.get()`.

Ví dụ:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FuturePublicationDemo {
    public static void main(String[] args) throws Exception {
        AppConfig config = new AppConfig("https://api.example", 3000);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Callable<String> task = () ->
                    config.endpoint + ":" + config.timeoutMillis;

            Future<String> future = executor.submit(task);

            // get() chờ kết quả và nhận kết quả sau khi task hoàn tất.
            System.out.println(future.get());
        } finally {
            executor.shutdown();
        }
    }
}
```

Đối tượng `config` được tạo trước khi submit. Hành động trước `submit` được công bố cho task theo hợp đồng memory consistency của ExecutorService.

Nếu tác vụ trả về một đối tượng thay vì chuỗi, các hành động trong task trước khi hoàn tất cũng được công bố cho luồng nhận kết quả qua `Future.get()`. Dù vậy, nếu sau `get()` một luồng tiếp tục sửa đối tượng mutable trong khi luồng khác đọc, cần đồng bộ riêng cho các lần truy cập tiếp theo.

**Không nhầm `Future.get()` với một thao tác đọc tham chiếu đơn thuần:** nó là điểm đồng bộ chờ kết quả hoàn tất và có bảo đảm bộ nhớ theo API.

## 10. Công bố qua concurrent collections và BlockingQueue

Các cấu trúc dữ liệu đồng thời của `java.util.concurrent` cung cấp hợp đồng bộ nhớ cho việc chuyển đối tượng giữa các luồng. Ví dụ, hành động trước khi đặt một đối tượng vào concurrent collection happens-before hành động truy cập hoặc lấy đối tượng đó ở luồng khác theo hợp đồng của collection.

### 10.1. `ConcurrentHashMap`

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapPublicationDemo {
    public static void main(String[] args) {
        ConcurrentMap<String, AppConfig> configs =
                new ConcurrentHashMap<>();

        AppConfig config =
                new AppConfig("https://service.example", 2500);

        configs.put("service-A", config);

        AppConfig received = configs.get("service-A");
        System.out.println(received.endpoint);
    }
}
```

`put` công bố đối tượng thông qua map đồng thời; một lần `get` quan sát mapping tương ứng theo hợp đồng của `ConcurrentMap`.

Điều đó không cho phép sửa `config` tùy ý sau khi đưa vào map mà không đồng bộ. Concurrent collection bảo vệ thao tác trên cấu trúc map và tạo quan hệ bộ nhớ cho đối tượng được truyền qua nó; nó không tự biến giá trị thành bất biến.

### 10.2. `BlockingQueue`

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueuePublicationDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<AppConfig> queue = new ArrayBlockingQueue<>(10);

        AppConfig config = new AppConfig("https://worker.example", 1500);
        queue.put(config);

        AppConfig received = queue.take();
        System.out.println(received.endpoint);
    }
}
```

`BlockingQueue` phù hợp với mô hình producer-consumer: producer tạo và đưa đối tượng vào queue, consumer lấy đối tượng ra. Hợp đồng memory consistency bảo đảm hành động trước khi đưa đối tượng vào queue happens-before hành động sau khi luồng khác truy cập/lấy đối tượng đó.

Nếu producer tiếp tục sửa đối tượng sau `put`, consumer có thể đồng thời đọc cùng đối tượng. Hãy chuyển giao quyền sở hữu, dùng đối tượng bất biến hoặc đồng bộ hóa những thay đổi tiếp theo.

## 11. Constructor escape: lỗi làm hỏng cả thiết kế công bố

Ngay cả khi dùng volatile hoặc synchronized ở nơi lưu tham chiếu, việc để `this` thoát ra ngoài **trước khi constructor hoàn tất** có thể khiến luồng khác quan sát đối tượng trong lúc khởi tạo.

Ví dụ không an toàn:

```java
import java.util.function.Consumer;

class EscapingService {
    private final String name;

    EscapingService(Consumer<EscapingService> registrar) {
        registrar.accept(this); // this thoát ra khi constructor chưa xong
        name = "worker";
    }

    String name() {
        return name;
    }
}
```

Nếu `registrar` lưu và công bố tham chiếu cho luồng khác, luồng đó có thể gọi `name()` trước khi constructor gán `name`. Việc registry có đồng bộ tham chiếu cũng không thể biến thao tác đăng ký xảy ra **trước lần gán cuối constructor** thành hành động đã hoàn tất.

Các dạng `this` escape thường gặp:

- Đăng ký listener hoặc callback truyền `this` ngay trong constructor.
- Khởi chạy thread hoặc submit task dùng `this` trước khi constructor hoàn tất.
- Gán `this` vào trường static hoặc collection dùng chung trong constructor.
- Gọi phương thức có thể override từ constructor, khiến lớp con được sử dụng trước khi khởi tạo xong.

Cách khắc phục: hoàn tất khởi tạo trước, sau đó mới đăng ký hoặc công bố đối tượng:

```java
final class Service {
    private final String name;

    Service() {
        name = "worker";
    }

    void register(Consumer<Service> registrar) {
        registrar.accept(this); // Gọi sau khi constructor đã hoàn tất
    }
}
```

Ở ví dụ sửa, caller chỉ có thể gọi `register` sau khi đã nhận được một instance được tạo xong. Vẫn cần bảo đảm registrar công bố tham chiếu qua một cơ chế đồng bộ nếu callback được dùng ở luồng khác.

## 12. Double-checked locking trong Java hiện đại

Một ví dụ thường được nhắc tới khi học công bố đối tượng là **double-checked locking** (DCL). Cách viết DCL cũ không có `volatile` là không an toàn. Từ Java 5, JMM đã quy định lại ngữ nghĩa volatile để DCL có thể được triển khai đúng khi tham chiếu được khai báo volatile.

Ví dụ hợp lệ:

```java
public final class LazyConfig {
    private static volatile AppConfig instance;

    private LazyConfig() {
    }

    public static AppConfig getInstance() {
        AppConfig result = instance;

        if (result == null) {
            synchronized (LazyConfig.class) {
                result = instance;

                if (result == null) {
                    result = new AppConfig("https://api.example", 3000);
                    instance = result;
                }
            }
        }

        return result;
    }
}
```

Vai trò của `volatile`:

- Ngăn các lần đọc/ghi tham chiếu bị tối ưu theo cách phá vỡ quan hệ công bố mà DCL cần.
- Ghi tham chiếu sau khi đối tượng được khởi tạo công bố các thao tác khởi tạo trước đó.
- Luồng đọc volatile nhìn thấy tham chiếu đã công bố và trạng thái khởi tạo được bảo đảm.

DCL vẫn làm mã phức tạp hơn. Nếu không cần khởi tạo lazy theo điều kiện đặc biệt, **initialization-on-demand holder** ở phần 6 thường ngắn và ít rủi ro hơn. Không sao chép mẫu DCL không có volatile từ tài liệu cũ.

## 13. Chọn cơ chế công bố theo tình huống

| Tình huống | Cơ chế nên cân nhắc | Điều cần bảo đảm |
| --- | --- | --- |
| Cấu hình được tạo một lần, dùng chung toàn ứng dụng | Static initialization hoặc holder pattern | Để JVM bảo đảm khởi tạo lớp |
| Tham chiếu cấu hình có thể được thay thế | Trường `volatile` | Ghi trước, đọc qua cùng trường volatile |
| Cần cập nhật tham chiếu có điều kiện | `AtomicReference` | Dùng `set/get/compareAndSet` theo chính sách cập nhật |
| Nhiều thao tác đọc/ghi phải cùng bảo vệ một invariant | `synchronized` hoặc `Lock` | Mọi truy cập liên quan đi qua cùng khóa |
| Gửi đối tượng cho một tác vụ nền | `ExecutorService.submit` và `Future.get` | Hoàn tất khởi tạo trước khi submit; dùng kết quả qua Future |
| Chuyển đối tượng giữa producer và consumer | `BlockingQueue` | Đưa vào và lấy ra qua cùng queue |
| Lưu giá trị theo khóa cho nhiều luồng | `ConcurrentHashMap` | Truy cập mapping qua concurrent map |
| Đối tượng cấu hình không thay đổi sau tạo | Trường `final` kết hợp công bố rõ ràng | Constructor không để `this` thoát sớm |

Không có một cơ chế duy nhất phù hợp mọi trường hợp. Hãy bắt đầu từ **quyền sở hữu và vòng đời của đối tượng**:

- Ai tạo đối tượng?
- Ai được quyền thay đổi?
- Luồng nào nhận tham chiếu?
- Có cần nhìn thấy phiên bản mới không?
- Có cần một nhóm thao tác phải nguyên tử không?

Nếu đối tượng bất biến và chỉ công bố một lần, thiết kế thường đơn giản hơn. Nếu đối tượng mutable và nhiều luồng cùng sửa, cần một giao thức đồng bộ đầy đủ cho toàn bộ trạng thái, không chỉ cho tham chiếu.

## 14. Những lỗi thường gặp

| Sai lầm | Vì sao không an toàn hoặc không đúng ý định? | Hướng xử lý |
| --- | --- | --- |
| Gán vào trường thường rồi đọc từ luồng khác | Không có quan hệ happens-before cho lần đọc/ghi đó | Dùng volatile, cùng monitor, lock hoặc cơ chế đồng thời |
| Chỉ synchronized setter, getter không đồng bộ | Getter không khóa cùng monitor nên thiếu quan hệ đồng bộ tương ứng | Đồng bộ cả hai phía hoặc dùng volatile |
| Dùng volatile reference rồi sửa trường object tùy ý | Volatile công bố tham chiếu, không tự đồng bộ các lần sửa sau đó | Dùng object bất biến hoặc đồng bộ trạng thái mutable |
| Nghĩ final field làm toàn bộ object thread-safe | Ngữ nghĩa final bảo vệ khởi tạo trường final theo điều kiện, không bảo vệ mọi trạng thái | Kết hợp thiết kế bất biến và công bố phù hợp |
| Đưa `this` ra ngoài từ constructor | Luồng khác có thể thấy object trước khi khởi tạo hoàn tất | Hoàn tất constructor rồi mới đăng ký/công bố |
| Dùng DCL nhưng quên volatile | Không có bảo đảm cần thiết cho mẫu DCL | Dùng volatile đúng hoặc holder pattern |
| Dùng concurrent map nhưng sửa value mutable không đồng bộ | Map bảo vệ mapping, không bảo vệ nội dung object sau khi lấy ra | Dùng value immutable hoặc khóa riêng |
| Kiểm tra rồi mới lấy queue bằng hai thao tác rời | Trạng thái có thể thay đổi giữa kiểm tra và lấy | Dùng thao tác nguyên tử phù hợp như poll/take |
| Cho rằng submit task đồng nghĩa mọi sửa đổi sau submit cũng được công bố | Quan hệ chỉ bao phủ các hành động trước submit | Hoàn tất dữ liệu trước submit hoặc dùng đồng bộ khác |
| Nghĩ unmodifiable collection là cơ chế công bố an toàn | Lớp bọc chỉ chặn sửa qua view, không tạo happens-before | Dùng cơ chế đồng bộ cho việc truyền tham chiếu |

## 15. Bài tập thực hành

**Bài tập 1 — Nhận diện publication không an toàn.** Tạo lớp có trường `AppConfig config` thường, một phương thức gán ở luồng A và một phương thức đọc ở luồng B. Giải thích vì sao không có bảo đảm visibility chỉ từ thứ tự chạy mà bạn mong đợi. Sửa bằng `volatile`.

**Bài tập 2 — Đồng bộ cùng monitor.** Viết registry có `publish` và `get` dùng `synchronized` trên cùng đối tượng. Sau đó bỏ synchronized ở getter và giải thích quan hệ happens-before nào bị mất.

**Bài tập 3 — Thay thế cấu hình.** Dùng `AtomicReference<AppConfig>` để công bố phiên bản mới. Thử `compareAndSet` nhằm chỉ cho phép khởi tạo lần đầu. So sánh với trường volatile nếu chỉ cần thay thế tham chiếu.

**Bài tập 4 — Future.** Tạo đối tượng cấu hình, submit một `Callable` đọc nó, lấy kết quả bằng `Future.get()`. Xác định hành động nào xảy ra trước submit và hành động nào được công bố khi get trả kết quả.

**Bài tập 5 — Constructor escape.** Tạo một lớp đăng ký `this` vào callback ngay trong constructor. Chuyển việc đăng ký sang phương thức được gọi sau khi tạo instance. Giải thích vì sao dùng volatile trong registry không sửa được thứ tự khởi tạo sai.

**Bài tập 6 — Chọn cơ chế.** Với bốn tình huống: cấu hình singleton, cấu hình có thể thay thế, registry nhiều thao tác cần invariant, và hàng đợi producer-consumer; chọn lần lượt holder pattern, volatile/AtomicReference, synchronized/Lock và BlockingQueue. Giải thích giới hạn của từng lựa chọn.

## 16. Ghi nhớ

- **Safe publication** bảo đảm luồng nhận nhìn thấy tham chiếu cùng trạng thái khởi tạo đã được công bố theo JMM; cốt lõi là tạo được quan hệ **happens-before**.
- Dùng cùng monitor với `synchronized`, cùng `Lock`, hoặc ghi/đọc cùng trường `volatile` để công bố tham chiếu theo đúng hợp đồng bộ nhớ.
- Static initialization, holder pattern, `AtomicReference`, Executor/Future, concurrent collections và BlockingQueue đều cung cấp các cơ chế công bố có quy tắc bộ nhớ rõ ràng.
- Thiết kế đối tượng bất biến với trường `final`, constructor hoàn tất trước khi công bố và **không để `this` escape** trong quá trình khởi tạo.
- Công bố an toàn trạng thái ban đầu **không đồng nghĩa** đối tượng mutable trở thành thread-safe; các lần sửa/đọc sau đó vẫn cần giao thức đồng bộ.
- Chọn cơ chế theo vòng đời, quyền sở hữu và kiểu truy cập; không dùng volatile, atomic hay concurrent collection như một giải pháp chung cho mọi race condition.

